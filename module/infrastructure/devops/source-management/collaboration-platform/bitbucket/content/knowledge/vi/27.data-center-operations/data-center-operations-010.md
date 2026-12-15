# Lập kế hoạch dung lượng và xử lý điểm nghẽn của cụm

Một cụm **Bitbucket Data Center** có thể chậm dù application nodes vẫn còn CPU trống. Clone Git đồng thời có thể làm CPU và bộ nhớ của Git process tăng mạnh; database có thể hết connection; shared home qua NFS có thể chậm vì latency hoặc IOPS; SCM cache có thể bị vô hiệu hóa khi thiếu disk; mạng giữa các node có thể gây timeout Hazelcast; còn CI runners có thể tạo đợt clone dồn dập vào giờ cao điểm.

Vì vậy, lập kế hoạch dung lượng phải xem **toàn bộ đường đi của một thao tác phát triển**: developer hoặc CI gọi Bitbucket qua load balancer, application node xác thực và tạo Git process, repository được đọc từ shared storage hoặc Mesh, database xử lý metadata và quyền, cache giảm công việc lặp lại, runner thực hiện build/test, rồi webhook và tích hợp nhận kết quả. Thêm application node chỉ hữu ích khi năng lực application tier thực sự là giới hạn.

Bài học hướng dẫn cách đo tải, phân loại quy mô nội dung và lưu lượng Git, dự báo tăng trưởng, xác định tài nguyên của từng thành phần, đọc JMX/Prometheus metrics, tìm nguyên nhân chậm và chọn giữa tối ưu workload, scale-up hoặc scale-out. Nội dung áp dụng cho hoạt động cộng tác trên Bitbucket: workspace/project/repository, phân quyền, branch, pull request, code review, merge checks, Bitbucket Pipelines, webhook, runner và phát hành theo nhóm.

> **Phạm vi:** Tập trung vào **Bitbucket Data Center tự quản lý**. Các ngưỡng load profile và ví dụ cấu hình là chỉ báo ban đầu, không phải cam kết sizing cho mọi phiên bản hoặc kiến trúc. Đối chiếu tài liệu đúng phiên bản, đo trên workload đại diện và thử trong staging trước khi thay đổi production. Những con số phần cứng trong bài tập là dữ liệu giả lập, không phải khuyến nghị mua máy.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt capacity planning, performance monitoring, bottleneck diagnosis và scaling.
2. Xác định workload từ số user, repository, pull request, kích thước repo và Git hosting calls.
3. Tách **content profile** khỏi **traffic profile** để nhận diện hệ thống có nội dung lớn hay lưu lượng cao.
4. Dự báo concurrency của clone/fetch/push và các đợt build song song từ CI.
5. Phân bổ CPU, RAM, JVM heap, disk IOPS, filesystem capacity, database connections và network bandwidth cho đúng thành phần.
6. Giải thích vai trò của application nodes, load balancer, database, shared home, local cache, Bitbucket Mesh và search service nếu có.
7. Theo dõi CPU, memory, garbage collection, disk, network, database pool, JMX ticket buckets và request latency.
8. Nhận biết dấu hiệu nghẽn CPU, Git process, NFS, database, Hazelcast, SCM cache, runner hoặc plugin.
9. Quyết định khi nào tối ưu CI/cache, scale-up một thành phần hoặc scale-out application nodes.
10. Thiết kế load test, N+1 test và kế hoạch tăng trưởng có ngưỡng cảnh báo, owner và lịch review.

## 2. Capacity planning khác với chỉ tăng cấu hình máy

**Capacity planning** trả lời: với workload hiện tại và dự báo, hệ thống cần bao nhiêu tài nguyên để đạt mục tiêu hiệu năng và khả năng chịu lỗi?

**Performance monitoring** trả lời: hệ thống đang sử dụng tài nguyên như thế nào theo thời gian?

**Bottleneck diagnosis** trả lời: thành phần nào đang giới hạn throughput hoặc làm tăng latency?

**Scaling** là hành động thay đổi năng lực sau khi đã xác định nguyên nhân.

Một cách làm sai thường gặp là thấy trang PR chậm rồi tăng RAM cho application node. Nhưng nếu nguyên nhân là database connection pool cạn, NFS latency cao hoặc plugin gọi REST chậm, tăng RAM không giải quyết được vấn đề.

### 2.1. Nguyên tắc ra quyết định

- Đo baseline trước khi thay đổi.
- Tách tải giờ bình thường, giờ cao điểm và burst ngắn.
- Đo theo từng lớp, không chỉ dashboard tổng thể.
- Tìm tương quan giữa latency, throughput, saturation và error rate.
- Thay đổi một nhóm yếu tố có kiểm soát để biết hiệu quả.
- Giữ headroom cho giờ cao điểm, rolling maintenance và mất một node.
- Kiểm thử sau thay đổi bằng workload giống baseline.
- Không tăng ticket limits, thread pools hoặc connection pools chỉ để làm biến mất cảnh báo.

## 3. Hiểu kiến trúc và đường đi của workload

Một triển khai Data Center có thể gồm các thành phần:

~~~mermaid
flowchart TD
    U["Developer / CI clients"]
    LB["Load balancer"]
    A1["Application node 1"]
    A2["Application node 2"]
    AN["Application node N"]
    DB["Shared external database"]
    SH["Shared home / NFS"]
    C1["Local SCM cache node 1"]
    C2["Local SCM cache node 2"]
    M["Bitbucket Mesh (nếu triển khai)"]
    ES["Remote search service (nếu triển khai)"]
    RUN["CI runners"]
    U --> LB
    LB --> A1
    LB --> A2
    LB --> AN
    A1 --> DB
    A2 --> DB
    AN --> DB
    A1 --> SH
    A2 --> SH
    AN --> SH
    A1 --> C1
    A2 --> C2
    A1 --> M
    A2 --> M
    A1 --> ES
    A2 --> ES
    RUN --> LB
~~~

### 3.1. Vai trò và loại tài nguyên

| Thành phần | Công việc | Tài nguyên thường cần theo dõi |
| --- | --- | --- |
| Load balancer | Phân phối HTTP/SSH, sticky sessions, TLS | CPU, connection count, queue, bandwidth, 4xx/5xx, latency |
| Application nodes | Web/API, permission checks, orchestration, Git processes | CPU, RAM, JVM heap/GC, thread pools, process count, local disk |
| Git processes | Tạo pack cho clone/fetch, xử lý push/diff | CPU, resident memory, process concurrency, disk reads |
| Database | User/project/PR/metadata, transaction và permission data | CPU, RAM, IOPS, query latency, locks, active connections |
| Shared home | Repository data, attachments, avatars, plugin/config data | NFS latency, throughput, IOPS, queue depth, availability |
| Local SCM cache | Lưu pack đã tạo để phục vụ clone lặp lại | Disk free, read/write latency, cache hit/eviction |
| Bitbucket Mesh | Phục vụ Git hosting từ Mesh nodes khi kiến trúc dùng Mesh | CPU, RAM/page cache, disk latency, network |
| Search service | Lập chỉ mục và truy vấn search nếu triển khai remote search | CPU, heap, index size, query latency, disk |
| CI runners | Build/test/deploy, tạo clone/fetch burst | Job concurrency, queue, CPU/RAM, network, workspace disk |
| Webhook consumers | Nhận sự kiện PR/push và xử lý automation | Delivery latency, retry, queue, downstream API limits |

### 3.2. Điều kiện nền tảng của cluster

Trong một cluster được hỗ trợ:
- Mỗi application node chạy cùng phiên bản Bitbucket Data Center.
- Nodes có cấu hình tương tự để phân phối tải ổn định.
- Nodes giao tiếp qua high-speed LAN có bandwidth cao và latency thấp.
- Database dùng chung và khả dụng với tất cả nodes.
- Shared filesystem có hiệu năng I/O cao, được mount nhất quán theo yêu cầu.
- Load balancer hỗ trợ HTTP cho web, TCP cho SSH và session affinity.
- Đồng bộ clock/NTP và timezone trên các nodes.
- Hazelcast port chỉ cho phép cluster nodes được phép kết nối.
- Chỉ load balancer cần public URL; database, shared filesystem và nodes nội bộ không cần public trực tiếp cho developer.

Nếu triển khai Mesh hoặc remote search, hãy đưa chúng vào sơ đồ và capacity budget riêng. Không giả định thêm application node sẽ tự tăng năng lực của database, NFS, Mesh hoặc search service.

Nguồn: [Bitbucket Data Center requirements](https://confluence.atlassian.com/bitbucketserver103/bitbucket-data-center-requirements-1822722535.html).

## 4. Đo workload: content profile và traffic profile

Atlassian phân tích quy mô Bitbucket bằng hai góc nhìn:
- **Content profile:** quy mô dữ liệu và metadata mà hệ thống quản lý.
- **Traffic profile:** số lượng Git hosting operations mà hệ thống phục vụ.

Một instance có ít repository nhưng CI clone rất nhiều lần có thể có traffic profile lớn. Ngược lại, một instance có nhiều repository/PR cũ nhưng ít hoạt động hằng ngày có thể có content profile lớn và traffic profile nhỏ.

### 4.1. Content profile

Load profile guide dùng ba chỉ số: số repository, số active/licensed users và số pull requests.

Bảng dưới là ngưỡng tham khảo từ hướng dẫn Atlassian cập nhật ngày 26/01/2024:

| Profile | Repositories | Active users | Pull requests |
| --- | ---: | ---: | ---: |
| Small | Tối đa 6.200 | Tối đa 3.000 | Tối đa 118.000 |
| Medium | 6.200–21.000 | 3.000–10.000 | 118.000–350.000 |
| Large | 21.000–52.000 | 10.000–25.000 | 350.000–850.000 |
| XLarge | Trên 52.000 | Trên 25.000 | Trên 850.000 |

Các chỉ số của một instance có thể nằm ở nhiều profile khác nhau. Không ép tất cả vào một nhãn duy nhất rồi bỏ qua metric lớn nhất. Ghi lại từng dimension để thấy repository, users hay PR đang tăng nhanh nhất.

Cách thu thập:
- Repository count: **Administration → Troubleshooting and Support → System Information**.
- Licensed users: **Administration → Licensing**.
- PR count: dùng nguồn thống kê được phê duyệt, chẳng hạn API hoặc truy vấn read-only theo hướng dẫn DBA/Atlassian.

Nếu dùng database query, không chạy lệnh ghi hoặc query nặng vào giờ cao điểm. Xác nhận schema theo phiên bản đang dùng.

### 4.2. Traffic profile

Traffic profile dựa trên **Git hosting calls per hour**. Atlassian hướng dẫn bật JMX và theo dõi hai hosting statistics objects:

~~~text
com.atlassian.bitbucket:name=SshHostingStatistics
com.atlassian.bitbucket:name=HttpHostingStatistics
~~~

Cộng số hosting calls qua SSH và HTTP. Theo dõi trong một ngày làm việc, sau đó tính mức trung bình trong **8 giờ bận nhất**.

| Profile | Git hosting calls mỗi giờ |
| --- | ---: |
| Small | Tối đa 5.200 |
| Medium | 5.200–14.500 |
| Large | 14.500–32.700 |
| XLarge | Trên 32.700 |

Các ngưỡng này là cách phân loại workload, không phải giới hạn kỹ thuật hoặc sizing máy cố định.

Nguồn: [Bitbucket Data Center load profiles](https://confluence.atlassian.com/enterprise/bitbucket-data-center-load-profiles-962360410.html).

### 4.3. Đừng chỉ đếm user

Một nghìn user đăng nhập mỗi ngày không có nghĩa một nghìn request đồng thời. Hãy bổ sung:
- Số user hoạt động đồng thời trong giờ cao điểm.
- Clone/fetch/push calls theo phút và theo giờ.
- Concurrent clone/fetch operations.
- Kích thước trung bình và phân vị của repositories.
- Số repo có dung lượng nhiều GB.
- Branches/refs trên repo lớn.
- Pull requests mở đồng thời và diff size.
- Số build mỗi giờ, số stage song song và số lần checkout mỗi build.
- Git LFS traffic và artifact downloads.
- Số webhook event và tốc độ xử lý downstream.
- Các tác vụ maintenance: backup, indexing, garbage collection, migration.

## 5. Lập baseline và dự báo tăng trưởng

### 5.1. Baseline tối thiểu

Thu thập:
- CPU usage từng node và riêng tiến trình Java/Git.
- RAM available, swap, JVM heap used/max, GC pause/count.
- Disk throughput, IOPS, latency, queue depth và free space.
- NFS latency/throughput và lỗi mount.
- Network throughput, packet loss, retransmits và latency.
- Database active/idle connections, query latency, lock waits, CPU và I/O.
- Request latency p50/p95/p99 và error rate.
- JMX ticket usage/free/timeout.
- Clone/fetch/push counts và concurrent hosting operations.
- Runner queue depth, job duration và clone fan-out.
- SCM cache size, free space, cache eviction và disabled state.
- Search query/index latency nếu có remote search.

Ghi theo từng node và tổng cluster. Trung bình cluster có thể che mất một node bị nóng hoặc một node nhận phần lớn clone workload.

### 5.2. Khoảng thời gian đo

Một baseline hữu ích cần bao gồm:
1. Giờ làm việc bình thường.
2. Giờ cao điểm có nhiều developer và CI.
3. Burst như release, migration hoặc mass clone.
4. Chu kỳ maintenance/backup.
5. Ngày làm việc và ngày có hoạt động đặc biệt.

Giữ dữ liệu lịch sử theo ngày/tuần để nhìn tốc độ tăng trưởng. Chụp một thời điểm không đủ để dự báo capacity.

### 5.3. Dự báo theo kịch bản

| Kịch bản | Câu hỏi |
| --- | --- |
| Hiện tại | Hệ thống chịu tải giờ cao điểm hiện tại ra sao? |
| Tăng trưởng thường lệ | User, repo, PR và Git calls tăng bao nhiêu trong 6–12 tháng? |
| Release peak | Build/clone có tăng đột biến khi phát hành không? |
| Onboarding | Có đợt import nhiều repo hoặc thêm nhiều team không? |
| N+1 | Nếu một application node dừng, các node còn lại có xử lý tải không? |
| Maintenance | Backup, indexing và garbage collection có cạnh tranh tài nguyên với giờ làm việc không? |

Có thể dùng công thức dự báo đơn giản:

~~~text
Projected load = Current peak load × (1 + growth rate) ^ number of periods
~~~

Đây là mô hình ước lượng. Với Git, tăng trưởng repo size và concurrency có thể làm tải tăng không tuyến tính; cần xác nhận bằng load test.

### 5.4. Headroom và N+1

Không thiết kế cluster để mọi node chạy sát 100% trong ngày bình thường. Cần headroom cho:
- Peak traffic ngắn.
- Node maintenance hoặc failure.
- Rolling restart/upgrade.
- Tăng concurrency CI.
- Repo lớn hoặc tác vụ Git nặng bất thường.

Trong N+1 test, loại một node khỏi load balancer rồi chạy workload đại diện trên số node còn lại. Nếu latency tăng vượt mục tiêu hoặc database/storage chạm giới hạn, cluster chưa có đủ năng lực dự phòng.

## 6. Sizing application nodes: CPU, RAM và JVM

### 6.1. Clone/fetch thường là workload nặng nhất

Khi developer hoặc CI clone repository, server-side Git phải tạo pack file chứa objects mà client cần. Công việc này dùng CPU, memory và disk I/O. Git process chạy ngoài JVM; vì vậy chỉ nhìn JVM heap không phản ánh toàn bộ RAM cần cho clone.

Các yếu tố làm clone nặng hơn:
- Repository lớn hoặc có lịch sử dài.
- Nhiều refs/objects.
- Nhiều clone đồng thời.
- CI tạo nhiều parallel stages và mỗi stage clone lại repo.
- Cache hit thấp.
- Shared storage có latency cao.

Atlassian đưa ra các quy tắc sizing ban đầu cho clone workload:
- Ước lượng số concurrent clones thường xuyên.
- Dùng khoảng **1 CPU cho mỗi 2 concurrent clone operations** làm điểm khởi đầu.
- Ước lượng bộ nhớ bằng khoảng **1,5 × concurrent clone operations × min(average repository size, 700 MB)**.

Đây là hướng dẫn rất thô để bắt đầu phân tích, không phải cấu hình production bắt buộc. Nó không thay thế benchmark với repository, Git version, cache, topology và traffic thực tế. Đặc biệt, đừng hiểu công thức này là số RAM JVM heap; Git process và OS page cache cũng cần RAM.

### 6.2. Heap không phải toàn bộ RAM

Application node cần RAM cho:
- JVM heap.
- JVM native memory, metaspace, thread stacks.
- Forked Git processes.
- Search/plugin processes nếu chạy cùng host theo kiến trúc.
- OS page cache.
- Network buffers và filesystem cache.

**Không đặt JVM Xmx thật lớn chỉ vì node còn nhiều RAM.** Heap quá lớn có thể lấy mất bộ nhớ dành cho Git processes và page cache, làm clone chậm hơn.

### 6.3. Heap và cache sizing hints

Atlassian Scaling guide 10.2 cung cấp bảng khởi điểm khi cấu hình user cache sizing hint:

| `sizing-hint.cache.users` | Maximum JVM heap tham khảo |
| --- | ---: |
| Tối đa 5.000 | 1 GB |
| 5.000–14.999 | 2 GB |
| 15.000–24.999 | 3 GB |
| Từ 25.000 | 4 GB |

Các mức này là **starting point theo tài liệu phiên bản đó**, không phải sizing rule chung cho mọi hệ thống. Plugin, cache sizing, app version và workload có thể yêu cầu khác. Phân tích GC logs và heap metrics trước khi tăng Xmx.

Hai sizing hints được tài liệu nêu:
- `sizing-hint.cache.users`
- `sizing-hint.cache.groups`

Chúng giúp định cỡ cache cho user/group selector và permission checks, có thể giảm database queries. Nếu tăng các giá trị này, đánh giá heap và memory budget tương ứng; thay đổi properties cần restart theo tài liệu phiên bản.

### 6.4. Khi nào cần thêm CPU/RAM cho app tier?

Có cơ sở cân nhắc khi:
- CPU của app/Git processes cao kéo dài trong giờ cao điểm.
- Clone/fetch queue và ticket wait tăng cùng CPU saturation.
- Git processes cạnh tranh CPU với web/API requests.
- RAM available thấp, swap hoặc OOM xuất hiện.
- Heap/GC metrics cho thấy thiếu heap thực sự.
- N+1 test không đáp ứng latency mục tiêu.

Nếu CPU thấp nhưng request chậm, hãy kiểm tra database, NFS, lock, plugin, network và external services trước khi nâng app node.

## 7. Database capacity

Database lưu metadata, users/groups, project/repository configuration, pull request records và dữ liệu ứng dụng liên quan. **Git repository objects được lưu trên filesystem/Mesh, không phải database.** Vì vậy repo có nhiều GB không đồng nghĩa database cần tăng theo cùng số GB.

### 7.1. Thành phần cần đo

- CPU utilization và run queue.
- RAM và cache hit.
- Storage IOPS/latency.
- Active/idle connections.
- Connection pool utilization trên từng application node.
- Query latency và slow queries.
- Lock waits/deadlocks.
- Transaction duration.
- Replication lag hoặc HA failover metrics nếu có.
- Database size và growth rate.

Atlassian Scaling guide 10.2 đưa công thức rất sơ bộ:

~~~text
Estimated database size (MB)
  ≈ 100 + (total Git commits across repositories / 2500)
~~~

Ví dụ 20 repository, mỗi repository trung bình 25.000 commits:

~~~text
100 + (20 × 25,000 / 2,500) = 300 MB
~~~

Đây chỉ là heuristic cũ để hình dung database metadata sizing. Plugin data, PR history, audit records, user directories và workload thực tế có thể làm database lớn hơn. Dùng database growth thực tế, supported-platform guidance và DBA sizing cho quyết định production.

### 7.2. Connection pool

Mỗi application node tạo kết nối tới shared database. Khi thêm node, tổng số kết nối tiềm năng có thể tăng.

Kiểm tra:
- Pool active/max trên mỗi node.
- Tổng số connection từ toàn cluster.
- Database max_connections và các client khác.
- Số connection idle bị giữ lâu.
- Query chậm làm connection bị chiếm lâu.
- Connection timeout và retry.

Ví dụ cảnh báo theo tài liệu Application metrics: active connection count vượt **90% max pool trong 5 phút**. Đây là mẫu để bắt đầu, cần điều chỉnh theo database và pattern thực tế.

### 7.3. Dấu hiệu database là bottleneck

- App nodes có CPU còn trống nhưng request chờ database.
- Connection pool gần max, xuất hiện timeout.
- Slow query hoặc lock wait tăng.
- Transaction latency tăng cùng PR/permission/API requests.
- Nhiều node cùng gặp triệu chứng tại một thời điểm.
- Tăng application nodes làm database connection count tăng nhưng throughput không tăng.

Không tăng connection pool nếu database đã bão hòa CPU/IO. Làm vậy có thể tăng số query đồng thời và khiến tình trạng nặng hơn. Tìm query/lock/connection root cause và kiểm tra database sizing trước.

## 8. Shared filesystem, local disk và SCM cache

### 8.1. Shared home

Bitbucket Data Center dùng shared filesystem cho dữ liệu như:
- Git repositories theo kiến trúc lưu trữ đang dùng.
- Attachments và avatars.
- Plugin/configuration data theo layout.
- Dữ liệu cần chia sẻ giữa application nodes.

Shared filesystem cần throughput cao và latency thấp, thường được cung cấp qua NFS trong topology truyền thống. Theo requirements guide, filesystem nên ở cùng data center, trên hệ thống chuyên dụng, được các node truy cập qua high-speed LAN và cùng mount point.

Đo:
- NFS read/write latency.
- IOPS và throughput.
- Queue depth và saturation.
- Retransmits, packet loss và network latency.
- NFS server CPU/memory/disk.
- Filesystem free space và inode usage.
- Mount stability và permission consistency.

Một filesystem có throughput cao nhưng latency lớn vẫn có thể làm Git operations chậm vì Git thực hiện nhiều lần truy cập dữ liệu nhỏ/ngẫu nhiên.

### 8.2. Local home và local cache

Mỗi application node còn có dữ liệu local như:
- SCM cache.
- Application logs.
- Temporary files.
- Cache và file phục vụ node.

Không giả định local cache được chia sẻ giữa các nodes. Đo dung lượng và I/O của từng node riêng.

### 8.3. SCM clone pack cache

Bitbucket có thể cache pack files được tạo cho clone tại:

~~~text
$BITBUCKET_HOME/caches/scm
~~~

Lợi ích:
- Clone lặp lại cùng repository có thể dùng pack đã tạo.
- Giảm CPU, memory và I/O cần để tạo pack.
- Hữu ích khi CI thường xuyên clone cùng repo trong khoảng thời gian ngắn.

Giới hạn và cách vận hành:
- Cache được lưu **riêng trên từng Data Center node**, không dùng chung giữa các nodes.
- Cache sử dụng LRU eviction khi cần giải phóng dung lượng.
- Khi disk free giảm xuống dưới threshold, pack caching có thể tự tắt cho tới khi dung lượng tăng lại.
- Pack files cho **git fetch** không được cache theo hướng dẫn scaling.
- Single-branch clones có thể tạo nhiều pack khác nhau và giảm cache hit; full clones thường có cơ hội tái sử dụng pack tốt hơn nếu workload phù hợp.

Cần theo dõi cache hit/eviction, disk free và clone latency. Có thể cân nhắc volume riêng cho `$BITBUCKET_HOME/caches` để cache không chiếm hết filesystem chứa dữ liệu/log khác, nhưng phải kiểm tra layout và supported configuration của phiên bản.

### 8.4. Mesh và repository storage

Nếu triển khai Bitbucket Mesh:
- Theo dõi Mesh nodes như một tier riêng.
- Đo CPU, RAM/page cache, disk random read/write, inode và network.
- Repository data location và Git hosting traffic phải được đưa vào sơ đồ capacity.
- Kiểm tra Mesh node availability, replica/placement và health theo kiến trúc.
- Không áp dụng số CPU/RAM của một phiên bản Mesh cho phiên bản khác mà không kiểm tra supported requirements.

Requirements guide 10.3 đưa ra các gợi ý phần cứng Mesh như tối thiểu 4 CPU/vCPU và 8 GB RAM, cùng lưu ý về page cache, filesystem và inode. Xem đây là hướng dẫn cho phiên bản đó và xác nhận lại trước khi provisioning.

Nguồn: [Scaling Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver102/scaling-bitbucket-data-center-1791788601.html), [Bitbucket Data Center requirements](https://confluence.atlassian.com/bitbucketserver103/bitbucket-data-center-requirements-1822722535.html).

## 9. Network và load balancer

Network latency có thể ảnh hưởng tới:
- Application node ↔ database.
- Application node ↔ shared home/NFS.
- Application node ↔ application node (Hazelcast).
- Application node ↔ Mesh/search service.
- Load balancer ↔ application nodes.
- Runner ↔ Bitbucket Git hosting.
- Webhook consumer ↔ downstream applications.

### 9.1. Điều cần đo

- Round-trip latency giữa các node và database.
- Bandwidth và packet loss.
- Retransmits và connection resets.
- NFS network throughput.
- Hazelcast heartbeat/operation timeouts.
- Load balancer queue, connection limits và response time.
- TLS termination CPU nếu proxy không offload đủ.
- Runner network egress và artifact transfer.

### 9.2. Điều kiện cluster

- Dùng high-speed LAN, low latency giữa các thành phần trong cùng data center.
- Đồng bộ NTP/timezone trên các nodes.
- Chỉ mở Hazelcast port cho cluster nodes được phép.
- Load balancer cần HTTP mode cho web và TCP mode cho SSH.
- Bật sticky sessions theo hướng dẫn.
- Kiểm tra backend health và phân phối request.
- Không đặt database hoặc shared storage ở vị trí xa node nếu latency tăng đáng kể.

### 9.3. Dấu hiệu mạng/Hazelcast bị nghẽn

- `OperationTimeoutException` hoặc node không phản hồi.
- Hazelcast operation latency tăng.
- Packet loss hoặc retransmit giữa nodes.
- Một node liên tục rời/rejoin cluster.
- PR/web requests chậm đồng thời ở nhiều nodes.
- Database và CPU vẫn bình thường nhưng cluster coordination chậm.

Kiểm tra firewall, route, MTU, network congestion, NTP và cấu hình NIC. Không tăng timeout để che network instability nếu chưa tìm được nguyên nhân.

## 10. CI, runners và clone fan-out

CI thường tạo workload lớn hơn thao tác developer vì một commit có thể kích hoạt nhiều pipeline, mỗi pipeline có nhiều parallel stages, mỗi stage lại clone hoặc fetch repository.

Ví dụ:
- Một push kích hoạt 8 pipelines.
- Mỗi pipeline chạy 4 stages song song.
- Mỗi stage clone repository.
- Có thể tạo tới 32 clone operations trong một đợt ngắn, chưa kể các build khác.

### 10.1. Đo CI workload

Theo dõi:
- Builds per hour và peak builds per minute.
- Parallel steps per pipeline.
- Concurrent clone/fetch operations.
- Repository size được checkout.
- Full clone hay shallow/single-branch strategy.
- Runner queue depth và job duration.
- Cache hit ở runner và Bitbucket SCM cache.
- Artifact upload/download.
- Retry storm khi job thất bại.

### 10.2. Giảm clone fan-out

- Tránh để nhiều stages clone cùng một repo nếu artifact/workspace sharing có thể đáp ứng.
- Dùng cache dependency phù hợp trên runner.
- Stagger scheduled pipelines và mass rebuild.
- Điều chỉnh concurrency theo capacity đã đo.
- Dùng clone strategy phù hợp với workflow và cache behavior.
- Tránh retry vô hạn khi Bitbucket hoặc runner đã quá tải.
- Phân bổ runner và build workloads khỏi application nodes để không tranh CPU/RAM/IO với Bitbucket.
- Kiểm tra mirror farms/smart mirrors nếu kiến trúc dùng; chúng có bucket throttling riêng.

Không giảm clone depth hoặc bỏ tags một cách mù quáng nếu build/release cần full history, tags hoặc merge-base information.

### 10.3. Runner bottleneck khác Bitbucket bottleneck

Nếu job queue tăng nhưng Bitbucket clone latency bình thường:
- Kiểm tra runner capacity, labels, autoscaling và executor.
- Kiểm tra Docker daemon, disk workspace và dependency mirrors.
- Kiểm tra cloud quota, network egress và artifact storage.
- Tăng runner capacity có thể giải quyết queue, nhưng nếu làm số clone đồng thời tăng quá mức, lại tạo bottleneck ở Bitbucket.

Cần điều chỉnh **runner concurrency và Bitbucket hosting capacity cùng nhau**.

## 11. JMX, Prometheus và dashboard hiệu năng

Atlassian khuyến nghị tối thiểu theo dõi:
- CPU.
- Memory.
- Disk I/O trên các disk lưu Bitbucket data/cache.
- Free disk space.
- Network I/O.
- JMX counters.
- Ticket buckets used/free.

Giữ historical data để thấy xu hướng tăng trưởng và nhận ra thời điểm cần thêm hardware hoặc cluster node.

### 11.1. Dashboard theo từng tầng

| Dashboard | Chỉ số |
| --- | --- |
| Cluster overview | Request rate, p50/p95/p99 latency, error rate, active users |
| App node | CPU, RAM, JVM heap, GC, blocked threads, process count |
| Git hosting | HTTP/SSH hosting calls, clone/fetch/push, concurrent operations |
| Ticket buckets | Used/free tickets, wait time, timeout/rejection |
| Database | Active/max connections, query latency, lock waits, CPU, IOPS |
| Shared storage | NFS latency, throughput, IOPS, queue depth, free space |
| Local cache | SCM cache size, free disk, eviction, disabled state |
| Cluster network | Hazelcast latency/timeouts, packet loss, node membership |
| CI runners | Queue, concurrency, job duration, clone time |
| Search/Mesh | Node health, CPU, heap/page cache, storage and query latency |

### 11.2. Metrics và alert mẫu

Theo Application metrics reference 11.0, các alert mẫu có thể bắt đầu từ:
- Heap usage trên 90% trong 2 phút.
- CPU load trên 80% trong 2 phút.
- Blocked threads trên 10%.
- Database connection pool sử dụng trên 90% max trong 5 phút.
- Theo dõi sự gia tăng Full GC.

Đây là ngưỡng ví dụ của Atlassian, cần điều chỉnh theo workload và mức cảnh báo chấp nhận được. Một spike vài giây không giống saturation kéo dài.

Ví dụ Prometheus query cho heap:

~~~promql
100 * (
  jvm_memory_bytes_used{area="heap"}
  /
  jvm_memory_bytes_max{area="heap"}
) > 90
~~~

Ví dụ database connection pool:

~~~promql
100 * (
  com_atlassian_bitbucket_BasicDataSource_NumActive{
    connectionpool="connections"
  }
  /
  com_atlassian_bitbucket_BasicDataSource_MaxTotal{
    connectionpool="connections"
  }
) > 90
~~~

Metric domain/tên thực tế có thể khác theo exporter và phiên bản. Kiểm tra exposition của hệ thống trước khi triển khai alert.

### 11.3. Ticket buckets và throttling

Bitbucket sử dụng ticket-based throttling để giới hạn độc lập một số nhóm request. Các giá trị dưới đây là ví dụ từ Scaling guide 10.2; kiểm tra phiên bản hiện tại trước khi chỉnh:

| Bucket | Mục đích | Default trong guide 10.2 | Ý nghĩa khi đầy |
| --- | --- | --- | --- |
| `scm-command` | Git commands phục vụ UI/REST như diff, rev-list, merge | 50 ticket, timeout 2 giây | Diff/PR merge có thể bị từ chối nhanh |
| `scm-hosting` | Clone và fetch | Adaptive 1x–4x CPU, timeout 5 phút | Clone/fetch phải chờ hoặc bị reject |
| `scm-refs` | Ref advertisements và một số hoạt động push | 8x CPU, timeout 1 phút | Git polling/ref checks bị chậm |
| `git-lfs` | Git LFS large-object requests | 80 ticket, timeout ngay | LFS request bị reject khi hết slot |
| `mirror-hosting` | Clone/fetch từ smart mirrors | 2x CPU, timeout 1 giờ | Mirror jobs xếp hàng, user hosting có bucket riêng |

Các bucket có mục tiêu khác nhau. Ví dụ, `scm-hosting` chủ yếu giới hạn clone/fetch nặng; `scm-refs` giúp ref advertisements không bị clone dài chiếm hết ticket. `git-lfs` bảo vệ Tomcat request threads trước nhiều download đồng thời.

**Không tăng bucket limit chỉ vì thấy ticket full.** Hãy kiểm tra CPU, RAM, disk, database, network và thời gian giữ ticket. Tăng concurrency khi tài nguyên đã bão hòa có thể làm latency và error rate tăng mạnh.

### 11.4. Metrics ứng dụng và plugin

Một số metric hữu ích:
- `cluster.lock.waited.duration`: thời gian chờ database cluster lock; nhiều thread chờ cùng lock có thể làm chậm hệ thống.
- `web.resource.condition`: thời gian đánh giá điều kiện web resource; plugin chậm có thể làm trang tải chậm.
- `web.fragment.condition`: thời gian đánh giá web fragment.
- `webTemplateRenderer`: thời gian render web panel/template.
- `http.rest.request`: tần suất và latency REST requests.
- `http.sal.request`: tần suất và latency SAL HTTP requests.
- `longRunningTask`: thời gian tác vụ chạy dài.
- `task`: thời gian xử lý queue task.
- `cacheManager.flushAll`: app gọi flush toàn bộ cache; có thể gây slowdown.
- `plugin.enabled.counter`/`plugin.disabled.counter`: số lần app bật/tắt.

Nếu chỉ một endpoint/plugin chậm trong khi core Git hosting bình thường, điều tra app đó trước khi nâng toàn bộ cluster.

Nguồn: [Application metrics reference](https://confluence.atlassian.com/bitbucketserver/application-metrics-reference-1167692899.html), [Scaling Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver102/scaling-bitbucket-data-center-1791788601.html).

## 12. Nhận diện bottleneck từ triệu chứng

| Triệu chứng | Dữ liệu xác minh | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- | --- |
| Clone chậm, CPU Git cao | Git process CPU, clone concurrency, repo size | Pack generation nặng, quá nhiều clone đồng thời | Giảm fan-out, tăng CPU/RAM phù hợp, cải thiện cache |
| Clone chậm, CPU thấp, I/O wait cao | Disk/NFS latency, IOPS, queue depth | Storage chậm hoặc shared home nghẽn | Nâng storage, giảm latency, kiểm tra network NFS |
| Clone chậm, cache free thấp | SCM cache disk free, cache status/eviction | Pack cache bị disable hoặc eviction liên tục | Tăng disk cache hợp lý, theo dõi hit rate |
| UI/PR chậm, DB pool gần max | Active/max connections, query latency, locks | Database saturation hoặc query giữ connection lâu | Điều tra query/locks, DB CPU/IO, pool sizing |
| UI chậm, CPU app cao | Thread dump, heap, blocked threads, plugin metrics | App/plugin code, render condition hoặc request contention | Tìm plugin/endpoint, profiling, vendor support |
| Heap tăng liên tục, Full GC | Heap usage, GC logs | Heap pressure, cache quá lớn, leak/plugin | Phân tích GC, heap dump theo quy trình, tune có kiểm chứng |
| Một node chậm hơn các node khác | Per-node CPU, disk, network, request share | Node không đồng nhất, local cache/disk hoặc LB skew | Kiểm tra hardware, route, sticky sessions, node health |
| Nhiều node timeout cùng lúc | DB, NFS, Hazelcast, network | Shared dependency hoặc cluster network | Điều tra dependency chung trước khi thêm node |
| PR diff chậm, clone vẫn nhanh | `scm-command` tickets, Git diff latency, refs count | Diff/rev-list workload hoặc command throttling | Kiểm tra repo refs, command bucket, web/plugin |
| Push/poll chậm, clone bình thường | `scm-refs`, ref advertisement latency | Nhiều CI polling hoặc refs quá lớn | Giảm polling, điều chỉnh CI triggers và refs |
| LFS download chậm, UI bị ảnh hưởng | `git-lfs` tickets, Tomcat threads, network | Nhiều LFS download đồng thời | Tách tải, kiểm tra LFS storage/network và thread pressure |
| CI queue cao, Bitbucket ổn | Runner queue, job capacity, runner CPU | Runner tier thiếu capacity | Scale runners và kiểm soát concurrency clone |
| Runner job nhanh nhưng Bitbucket chậm | Hosting calls, clone fan-out, SCM ticket usage | CI tạo tải Git vượt năng lực server | Stagger jobs, giảm duplicate clones, capacity test |
| Hazelcast operation timeout | Node latency, packet loss, firewall, CPU/GC | Cluster network hoặc JVM pause | Kiểm tra LAN, clock, GC và firewall |
| Search chậm, Git hosting bình thường | Search node CPU/heap/index latency | Search tier/index bottleneck | Điều tra search service độc lập |
| Webhook queue tăng | Receiver latency, retries, downstream API | Consumer không xử lý kịp | Scale consumer, queue/backoff, idempotency |

### 12.1. Cách phân biệt bottleneck

Hãy kiểm tra bốn nhóm chỉ số cùng thời điểm:
1. **Latency:** người dùng đang chờ bao lâu?
2. **Throughput:** hệ thống xử lý được bao nhiêu request/Git operations?
3. **Saturation:** CPU, disk, connection pool, ticket bucket hoặc queue đã gần hết chưa?
4. **Errors:** timeout, 5xx, rejected tickets, failed clone/push có tăng không?

Latency tăng mà throughput giảm trong lúc một resource saturation tăng thường là dấu hiệu bottleneck. Nếu latency tăng nhưng tất cả resource đều thấp, tìm lock, dependency latency, DNS/TLS, plugin hoặc downstream wait.

## 13. Chọn cách mở rộng: tối ưu, scale-up hay scale-out

### 13.1. Tối ưu workload trước

Thích hợp khi bottleneck đến từ hành vi có thể kiểm soát:
- Giảm clone trùng lặp trong CI.
- Chia giờ chạy mass rebuild.
- Reuse build artifacts/workspaces hợp lý.
- Tối ưu repository quá lớn, refs dư thừa hoặc lịch sử không cần thiết theo policy.
- Kiểm tra SCM cache và dung lượng.
- Xem lại plugin gây request chậm.
- Tách runner workloads khỏi app nodes.
- Điều chỉnh webhook consumers để không retry storm.

### 13.2. Scale-up

Tăng CPU/RAM/IOPS cho một thành phần khi:
- App node CPU/Git process là giới hạn.
- Database CPU/IO/connection capacity là giới hạn.
- NFS/storage không đủ throughput/IOPS.
- Mesh/search node có tài nguyên thiếu.
- Một thành phần có thể tăng cấu hình mà không tạo thêm bottleneck ở nơi khác.

Scale-up không sửa lỗi kiến trúc như NFS latency cao, lock contention hoặc CI clone storm.

### 13.3. Scale-out application nodes

Cân nhắc thêm application node khi:
- Application tier là bottleneck rõ ràng.
- CPU/heap/thread/request load cao trên các nodes.
- Database, shared storage, network và load balancer còn headroom.
- Database connection budget đủ cho node mới.
- Shared home có thể chịu thêm I/O.
- Cluster network và Hazelcast khỏe.
- Load balancer phân phối request tốt.
- N+1 capacity vẫn đạt mục tiêu.

Atlassian cảnh báo thêm application nodes vào một hệ thống Medium không phải lúc nào cũng cải thiện hiệu năng; đôi khi có thể làm tình hình xấu hơn nếu vấn đề nằm ở shared dependencies hoặc cấu hình cluster.

### 13.4. Scale từng tầng riêng

| Nếu bottleneck ở... | Xem xét |
| --- | --- |
| Application nodes | CPU/RAM, JVM, node count, thread/request handling |
| Database | DB CPU/RAM/IOPS, query tuning, connection budget, HA |
| Shared home/NFS | Storage latency/IOPS, network, throughput, inode |
| SCM cache | Local cache volume, free space, cache behavior |
| Mesh | Mesh node count/capacity, storage and network |
| Search | Search cluster resources, index and query performance |
| CI runners | Runner count, executor capacity, queue, concurrency |
| Webhook consumers | Consumer replicas, queue throughput, retry policy |
| Load balancer | Connection capacity, CPU, queue, network and health checks |

### 13.5. Tính chi phí node mới

Thêm một application node không chỉ tốn CPU/RAM của node đó. Nó có thể làm tăng:
- Tổng database connections.
- NFS requests và shared storage throughput.
- Hazelcast traffic.
- Load balancer connections.
- Local cache capacity và disk.
- Monitoring/logging/backup volume.
- Operational complexity, upgrades và incident surface.

Tính tổng cluster resource budget, không chỉ giá máy mới.

## 14. Ví dụ lập capacity budget

### 14.1. Bối cảnh giả lập

Một tổ chức có:
- 5.800 repositories.
- 8.000 active users.
- 250.000 pull requests.
- 17.000 Git hosting calls trong giờ cao điểm.
- 30 concurrent clones trong đợt build lớn.
- Repository size trung bình 450 MB.
- Ba application nodes hiện tại.

### 14.2. Phân loại profile

| Dimension | Giá trị giả lập | Profile theo bảng tham khảo |
| --- | ---: | --- |
| Repositories | 5.800 | Small |
| Active users | 8.000 | Medium |
| Pull requests | 250.000 | Medium |
| Git hosting calls/hour | 17.000 | Large |

Không kết luận instance này là “Small” chỉ vì repository count thuộc Small. Traffic profile Large cho biết tải Git cần được kiểm thử như workload lớn; content và traffic phải được báo cáo riêng.

### 14.3. Ước lượng clone workload

Theo quy tắc khởi điểm trong Scaling guide:
- 30 concurrent clones × 1 CPU/2 clones ≈ 15 CPU-equivalents cho clone workload ở mức ước lượng ban đầu.
- Memory rough estimate: 1,5 × 30 × min(450 MB, 700 MB) = 20.250 MB.

Đây **không phải** chỉ dẫn cấp 15 CPU và 20 GB RAM cho từng node. Đây là phép ước lượng workload clone để đưa vào benchmark và capacity budget. Cần cộng nhu cầu JVM, OS page cache, database clients, plugin/search nếu chạy cùng host, network buffers và các hoạt động web/API. Sau đó xác định phân phối clone trên node thực tế và đo lại.

### 14.4. Kết luận kế hoạch

Trước khi mua thêm node:
1. Đo CPU riêng Git processes và Java trên ba node.
2. Xem `scm-hosting` ticket usage và clone p95 latency.
3. Kiểm tra cache free space/hit behavior.
4. Đo NFS latency/IOPS và database pool utilization.
5. Kiểm tra runner có tạo clone burst vượt giờ cao điểm không.
6. Chạy test với 30 concurrent clones và mức peak dự báo.
7. Chạy N+1 test khi một node ngừng nhận traffic.
8. Chỉ thêm app node nếu application tier vẫn là giới hạn và shared dependencies còn headroom.

## 15. Thiết kế load test và performance test

Load test cần tái tạo workload thực, không chỉ chạy một lệnh clone đơn lẻ.

### 15.1. Chuẩn bị dữ liệu đại diện

- Repo nhỏ, trung bình và lớn.
- Repo có nhiều refs/tags.
- Repo có Git LFS nếu dùng.
- Project có nhiều user/groups và permission checks.
- PR có diff lớn và nhiều comments/tasks.
- Pipelines có nhiều parallel stages.
- Webhook consumers và search workload thực tế.

Không chỉ test repo trống hoặc repo vài MB rồi suy rộng cho production.

### 15.2. Kịch bản

| Kịch bản | Tải giả lập | Điều cần đo |
| --- | --- | --- |
| Baseline | Hoạt động thường ngày | Latency/throughput cơ bản |
| Clone burst | Nhiều clone đồng thời | Git CPU/RAM, cache, NFS, tickets |
| CI peak | Parallel build stages | Clone fan-out, runner queue, app saturation |
| Push burst | Nhiều push/ref advertisements | `scm-refs`, database, network |
| PR review | Mở diff, comment, approve, merge | `scm-command`, web/API p95 |
| LFS load | Download large objects đồng thời | LFS tickets, bandwidth, Tomcat threads |
| Search | Truy vấn search liên tục | Search node, index, latency |
| N+1 | Dừng một app node | Failover capacity, remaining-node latency |
| Dependency stress | Tạo DB/NFS latency trên staging có kiểm soát | Xác định hệ thống phản ứng và cảnh báo |
| Soak test | Tải ổn định nhiều giờ | Memory leak, GC, cache/disk growth |

### 15.3. Tiêu chí pass

Đặt SLO nội bộ trước khi chạy:
- p95/p99 latency cho các thao tác chính.
- Throughput tối thiểu.
- Error/timeout/rejected-ticket rate tối đa.
- CPU/heap/connection pool headroom.
- Disk free và NFS latency.
- Runner queue wait.
- Thời gian hồi phục sau peak.
- N+1 behavior khi một node dừng.

Không dùng ngưỡng ví dụ của một tổ chức khác làm SLA của mình. So với baseline và yêu cầu người dùng/CI thực tế.

### 15.4. Chạy an toàn

- Dùng staging có dữ liệu và cấu hình gần production.
- Thông báo owner và change window.
- Tách test accounts/repositories.
- Không chạy stress test trực tiếp lên production nếu chưa có phê duyệt.
- Giới hạn concurrency và có stop condition.
- Không cố ý làm đầy disk hoặc cạn connection pool production.
- Thu thập metrics trước, trong và sau test.
- Ghi test tool/version, workload parameters và seed data.
- Xóa dữ liệu test theo quy trình sau khi hoàn tất.

## 16. Quy trình xử lý sự cố hiệu năng

### 16.1. Triage ban đầu

1. Xác nhận phạm vi: toàn instance, một node, một repo, Git, UI, CI hay search.
2. Ghi thời điểm bắt đầu và thay đổi gần đây: upgrade, plugin, config, traffic, network.
3. So sánh p95/p99 latency và error rate với baseline.
4. Xác định node/endpoint/operation bị ảnh hưởng.
5. Kiểm tra CPU, memory, GC, disk, network và DB.
6. Kiểm tra ticket buckets, request threads và queue.
7. Kiểm tra NFS/Hazelcast/Mesh/search nếu có.
8. Xác định workaround an toàn và owner điều phối.

### 16.2. Thu thập bằng chứng

- Application logs và support zip theo hướng dẫn Atlassian.
- Thread dumps khi có blocked/stuck threads, theo quy trình.
- GC logs và heap metrics.
- JMX/Prometheus exports.
- Database connection/query/lock metrics.
- OS process CPU và memory cho Git.
- NFS/network metrics.
- Runner logs và build IDs.
- Request IDs/timestamps từ proxy nếu cần tương quan.

Không thu thập heap dump hoặc thread dump bừa bãi trên hệ thống đang quá tải nếu thao tác có thể làm tăng tải/disk usage. Làm theo hướng dẫn Support và change procedure.

### 16.3. Xác minh sau khắc phục

- Chạy lại cùng workload hoặc một phần đại diện.
- So p95/p99 latency, throughput và errors.
- Kiểm tra CPU/heap/DB/NFS/ticket headroom.
- Kiểm tra node distribution và N+1.
- Xác nhận không tạo bottleneck mới ở database hoặc shared storage.
- Theo dõi thêm một chu kỳ peak sau khi đóng incident.

## 17. Bài tập thực hành: cụm Bitbucket tăng tải do CI

### 17.1. Bối cảnh

Công ty Acme có:
- Ba application nodes.
- Shared PostgreSQL database.
- Shared NFS home.
- Một load balancer.
- 12 self-hosted CI runners.
- 4.500 repositories, 7.500 active users và 220.000 PRs.
- Pipeline release chạy nhiều parallel stages.

Sau khi bật thêm integration tests, developer báo:
- Clone chậm trong giờ cao điểm.
- PR diff mở chậm.
- Runner queue đôi lúc tăng.
- Một số Git requests timeout.

### 17.2. Dữ liệu đo giả lập

| Metric | Baseline | Peak sau thay đổi |
| --- | ---: | ---: |
| Git hosting calls/hour | 9.000 | 18.000 |
| Concurrent clones | 8 | 28 |
| App CPU peak | 55% | 92% |
| JVM heap peak | 62% | 78% |
| Database pool active/max | 45% | 68% |
| NFS p95 latency | 4 ms | 28 ms |
| SCM cache free space | 42% | 6% |
| Runner queue p95 | 3 phút | 14 phút |
| Clone p95 | 18 giây | 95 giây |
| PR diff p95 | 2 giây | 11 giây |

### 17.3. Nhiệm vụ

1. Phân loại content profile và traffic profile.
2. Xác định những metric thay đổi đồng thời với clone p95.
3. Kiểm tra app CPU, Git process CPU và clone concurrency.
4. Kiểm tra SCM cache free space, cache disabled state và eviction.
5. Kiểm tra NFS p95 latency, IOPS, queue depth và network.
6. Kiểm tra database pool và query latency để loại trừ DB bottleneck.
7. Kiểm tra CI parallel stages có clone trùng lặp không.
8. Đề xuất tối ưu clone fan-out và runner concurrency.
9. Đề xuất cache disk/storage change nếu có bằng chứng.
10. Quyết định có cần thêm application node hay cần xử lý shared storage trước.
11. Thiết kế test 28 concurrent clones và N+1.
12. Viết report trước/sau và các rủi ro còn lại.

### 17.4. Gợi ý phân tích

Dữ liệu cho thấy app CPU tăng, nhưng đồng thời NFS latency tăng mạnh và SCM cache free chỉ còn 6%. Không thể kết luận app node là nguyên nhân duy nhất. Học viên cần:
- Xác định Git pack generation và cache behavior.
- Kiểm tra shared storage có bị saturate không.
- Giảm clone trùng lặp từ CI.
- Tăng capacity local cache theo nhu cầu và bảo đảm shared home còn headroom.
- Đo lại trước khi scale-out app nodes.

Đây là tình huống giả lập. Không áp dụng các con số thành ngưỡng cảnh báo mặc định cho hệ thống thật.

## 18. Ma trận kiểm thử nghiệm thu capacity

| ID | Kiểm thử | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| **T01** | Thu thập repository/user/PR counts | Có content profile | Snapshot System Information |
| **T02** | Thu Git hosting calls SSH + HTTP | Có traffic profile | JMX counters |
| **T03** | Đo concurrent clones giờ peak | Có concurrency baseline | Git hosting metrics |
| **T04** | Đo repo size distribution | Nhận diện repo lớn | Repository inventory |
| **T05** | Đo CPU riêng Java và Git | Xác định CPU consumer | OS process metrics |
| **T06** | Đo JVM heap/GC | Có heap pressure evidence | Prometheus/GC logs |
| **T07** | Đo disk IOPS/latency | Xác định storage saturation | Storage dashboard |
| **T08** | Đo NFS latency/throughput | Shared storage còn headroom | NFS metrics |
| **T09** | Đo SCM cache free/eviction | Cache không bị disable bất ngờ | Local disk metrics |
| **T10** | Đo database pool/query/locks | Database còn capacity | DB/APM metrics |
| **T11** | Đo Hazelcast latency/timeouts | Cluster network ổn định | Cluster logs/JMX |
| **T12** | Đo ticket buckets | Không có saturation kéo dài | JMX counters |
| **T13** | Đo runner queue/concurrency | CI capacity phù hợp | Runner metrics |
| **T14** | Clone burst test | Latency/error trong SLO | Load test report |
| **T15** | PR/diff test | UI/API latency trong SLO | Request metrics |
| **T16** | LFS load test | LFS không làm cạn Tomcat threads | LFS metrics |
| **T17** | N+1 node failure test | Remaining nodes chịu tải mục tiêu | Failover report |
| **T18** | So sánh trước/sau tuning | Cải thiện có số liệu | Dashboard comparison |
| **T19** | Kiểm tra plugin metrics | Không có app gây request chậm bất thường | App metrics |
| **T20** | Soak test | Không tăng memory/disk không kiểm soát | Long-run report |
| **T21** | Stop condition | Test dừng an toàn khi vượt ngưỡng | Test runbook |
| **T22** | Capacity forecast | Có kế hoạch 6–12 tháng và owner | Capacity plan |

## 19. Checklist lập kế hoạch dung lượng

**Workload**
- [ ] Có repository/user/PR content profile.
- [ ] Có Git hosting traffic profile theo giờ bận nhất.
- [ ] Có concurrent clone/fetch/push và repo size distribution.
- [ ] Có CI parallelism, runner queue và LFS workload.
- [ ] Có forecast 6–12 tháng và kịch bản peak.

**Infrastructure**
- [ ] App node CPU/RAM/heap được đo riêng.
- [ ] Git processes và OS page cache có đủ RAM.
- [ ] Database pool/CPU/IOPS/query latency có headroom.
- [ ] Shared home/NFS latency/IOPS/throughput đủ.
- [ ] Local SCM cache có free space và monitoring.
- [ ] Network/LB/Hazelcast ổn định.
- [ ] Mesh/search được sizing riêng nếu triển khai.
- [ ] Runner workloads không tranh tài nguyên với app nodes.

**Monitoring và scaling**
- [ ] Có p50/p95/p99 latency và error rate.
- [ ] Có JMX/Prometheus dashboard.
- [ ] Có ticket bucket metrics và alerts.
- [ ] Có heap/CPU/DB pool/disk alerts.
- [ ] Có historical trend và capacity review định kỳ.
- [ ] Chọn đúng scale-up/scale-out theo bottleneck.
- [ ] Có N+1 test và headroom.
- [ ] Có load test đại diện và stop condition.
- [ ] Có owner, change record và rollback plan.

## 20. Tài liệu Atlassian tham khảo

1. [Scaling Bitbucket Data Center — 10.2](https://confluence.atlassian.com/bitbucketserver102/scaling-bitbucket-data-center-1791788601.html) — CPU/RAM sizing, clone concurrency, database estimate, JVM/cache, monitoring, ticket throttling và SCM cache.
2. [Bitbucket Data Center load profiles](https://confluence.atlassian.com/enterprise/bitbucket-data-center-load-profiles-962360410.html) — content profile và traffic profile, cách thu repository/user/PR counts và Git hosting calls/hour.
3. [Bitbucket Data Center requirements — 10.3](https://confluence.atlassian.com/bitbucketserver103/bitbucket-data-center-requirements-1822722535.html) — application nodes, external database, shared filesystem, load balancer, network và Mesh requirements.
4. [Application metrics reference — 11.0](https://confluence.atlassian.com/bitbucketserver/application-metrics-reference-1167692899.html) — JMX/app metrics, heap, CPU, blocked threads, DB connection pool, cluster locks và plugin latency.
5. [Clustering with Bitbucket — 11.0](https://confluence.atlassian.com/bitbucketserver/clustering-with-bitbucket-776640164.html) — lợi ích và nguyên tắc cluster.
6. [Bitbucket Data Center sample deployment and monitoring strategy](https://confluence.atlassian.com/enterprise/bitbucket-data-center-sample-deployment-and-monitoring-strategy-947849845.html) — ví dụ triển khai và quan sát tải quy mô lớn của Atlassian; số liệu mang tính lịch sử, không dùng làm sizing mặc định.
7. [Bitbucket Data Center FAQ](https://confluence.atlassian.com/enterprise/bitbucket-data-center-faq-776663707.html) — lỗi database connections, Hazelcast timeouts, network và memory.

## 21. Ghi nhớ

**Lập kế hoạch dung lượng cho Bitbucket Data Center phải dựa trên workload và số liệu của từng thành phần.** Hãy đo content profile, traffic profile, clone concurrency, repository size và CI fan-out; theo dõi riêng application nodes, Git processes, database, shared home, local SCM cache, network, Mesh/search và runners. Clone/fetch đồng thời có thể tiêu thụ CPU, RAM và I/O mạnh; database pool, NFS latency, cache disk hoặc Hazelcast network cũng có thể là điểm nghẽn dù app node còn tài nguyên. Dùng JMX/Prometheus để theo dõi latency, throughput, saturation, errors và ticket buckets. Chỉ scale-up hoặc scale-out sau khi xác định bottleneck, kiểm thử workload đại diện và xác nhận N+1 capacity. **Cụm đạt yêu cầu khi đáp ứng giờ cao điểm, chịu được mất một node theo mục tiêu và còn headroom cho tăng trưởng mà không tạo nút thắt mới ở database, storage hoặc mạng.**

