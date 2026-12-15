# Theo dõi nhật ký, chỉ số vận hành và tài nguyên Git

> **Mô-đun:** COLLABORATION_BITBUCKET — học tổ chức cộng tác phát triển trên Bitbucket qua workspace, repository Git, phân quyền, branch, pull request và code review; áp dụng merge checks, Bitbucket Pipelines, webhook, runner và các biện pháp bảo mật để quản lý thay đổi mã và phát hành theo nhóm.  
> **Chương:** Vận hành Data Center.  
> **Phạm vi:** Bitbucket Data Center self-managed, gồm single node, cluster, Bitbucket Mesh, shared home, Git repositories, external database, remote OpenSearch, load balancer và CI integrations. Các ví dụ log, repository ID, request ID, host và metric trong bài là dữ liệu minh họa.  
> **Mốc tài liệu:** 15/12/2026. Tên log, retention, metric và hành vi có thể khác theo release; xác minh trang docs đúng version đang chạy trước khi đổi cấu hình.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt application log, access log, audit log, diagnostics log, profiling log và Mesh log.
2. Xác định nơi lưu log trên từng Bitbucket app node, Mesh sidecar và remote Mesh node.
3. Đọc access log để phân tích HTTP/SSH, clone/fetch/push, response code, bytes, latency, user và cache behavior.
4. Dùng request ID, session ID và Mesh execution ID để ghép một hoạt động xuyên qua nhiều log.
5. Hiểu phạm vi và giới hạn của Audit log, coverage level, retention, database record cap và nguyên nhân thiếu event.
6. Theo dõi JVM, Git hosting, clone cache, back-pressure tickets, thread pools, database pool, webhook dispatch, SSH sessions và cluster locks qua JMX.
7. Bật JMX an toàn và thu thập metrics từ cả Bitbucket application process lẫn Mesh sidecar.
8. Dùng in-product diagnostics, Prometheus, Grafana và Troubleshooting and Support Tools để quan sát xu hướng và phát hiện lỗi.
9. Đo repository size, object/pack counts, storage/inodes, Git LFS, shared home và Mesh disk usage đúng lớp.
10. Hiểu Bitbucket tự quản lý Git repack/prune và vì sao không chạy lệnh git gc trực tiếp trên repository do Bitbucket quản lý.
11. Thiết kế dashboard, cảnh báo, baseline và lịch kiểm tra vận hành.
12. Thực hiện quy trình điều tra, thu thập support zip, bảo vệ dữ liệu nhạy cảm và viết báo cáo sự cố có bằng chứng.

## 1. Quan sát vận hành Bitbucket cần nhìn nhiều lớp

Một request chậm không nhất thiết do Bitbucket application. Nguyên nhân có thể nằm ở Git process, Mesh, database, search, storage, network, reverse proxy, plugin hoặc CI client. Cần kết hợp nhiều nguồn quan sát để tránh kết luận chỉ từ một log.

```mermaid
flowchart TB
    CLIENT["Developer / Git client / CI"] --> LB["Load balancer / reverse proxy"]
    LB --> APP["Bitbucket application node"]
    APP --> DB["External database"]
    APP --> SHARED["Shared home / repository storage"]
    APP --> MESH["Mesh sidecar / remote Mesh"]
    APP --> SEARCH["Remote OpenSearch"]
    APP --> HOOK["Webhook / CI integrations"]
    APP --> LOG["Application, access, audit, diagnostics logs"]
    MESH --> MLOG["Mesh application + access logs"]
    APP --> JMX["JMX / in-product diagnostics"]
    JMX --> APM["Prometheus / Grafana / APM"]
    LB --> EDGE["LB / proxy logs"]
    DB --> DBMON["DB metrics / slow query logs"]
    SHARED --> HOST["OS, filesystem, NFS, disk metrics"]
    MESH --> HOST
    SEARCH --> SMON["Search cluster metrics"]
```

| Lớp | Nguồn quan sát | Câu hỏi cần trả lời |
| --- | --- | --- |
| Client/CI | Git client logs, job logs, timestamps | Chỉ một user/job gặp lỗi hay toàn hệ thống? |
| Load balancer/proxy | Access/error logs, latency, 4xx/5xx, connection resets | Request có tới Bitbucket không? TLS, timeout hoặc routing có lỗi? |
| Bitbucket app | Application/access/audit/IPD logs, JMX | App có xử lý request, chờ thread hay database không? |
| Git/Mesh | Git hosting metrics, Mesh access/app logs, Mesh JMX | Clone/fetch/push có nghẽn ở Git process hoặc Mesh? |
| Database | Pool metrics, DB wait/slow queries, connections | App chờ connection hay query? |
| Storage | Disk free, inode, IOPS, latency, NFS | Repository hoặc shared home có chậm/hết chỗ? |
| Search | OpenSearch logs, cluster health, indexing latency | Code search/index có lỗi nhưng Git hosting vẫn hoạt động? |
| Integrations | Webhook, Jenkins/Bamboo, event queues | Build status, webhooks hoặc listeners có bị reject/lag? |

**Nguyên tắc:** đồng bộ giờ NTP giữa app nodes, Mesh nodes, DB, load balancer và log collector. Nếu timestamp lệch, request correlation và incident timeline sẽ sai.

## 2. Vị trí và mục đích của từng loại log

Trong Bitbucket Data Center, log của application thường nằm dưới:

```text
$BITBUCKET_HOME/log/
```

Mỗi app node có local logs riêng. Trong cluster, thu thập log **từ tất cả nodes**, giữ thông tin node/host để xác định request nào được node nào phục vụ.

| Log | Vị trí điển hình | Dùng để |
| --- | --- | --- |
| Application log | log/atlassian-bitbucket.log và các file đã rotate | Lỗi ứng dụng, exception, warning, plugin, DB, scheduler |
| Access log | log/atlassian-bitbucket-access.log và rotated files | Request HTTP/SSH, người dùng, repo path, response/exit code, bytes, duration |
| Audit log | log/audit/atlassian-bitbucket-audit.log và các file JSON theo retention | Ai thay đổi permission, branch restriction, repository/project settings, user/admin actions |
| In-product diagnostics | log/atlassian-bitbucket-ipd-monitoring.log | Các metric/diagnostic samples theo chu kỳ |
| Profiler log | log/atlassian-bitbucket-profiler.log khi profiling được bật | Phân tích request/operation chậm |
| Mesh sidecar logs | $BITBUCKET_HOME/mesh/logs/ | Mesh sidecar của node Bitbucket |
| Remote Mesh logs | <MESH_HOME>/logs/ trên từng Mesh node | Request, transaction, repository operations và lỗi trên Mesh node |
| Legacy search log | Có thể thấy search/bitbucket_search.log ở các triển khai search cũ | Log của search service cũ; với version dùng remote OpenSearch, kiểm tra log trên search nodes |
| OS/service logs | systemd/journald, kernel, filesystem, NFS, container runtime | Process exit, OOM killer, disk/network/filesystem errors |

Không giả định mọi file trên bảng luôn có mặt. Một số log chỉ được sinh khi feature hoặc diagnostics tương ứng bật; đường dẫn có thể thay đổi theo cấu hình triển khai.

### 2.1. Application log

atlassian-bitbucket.log thường có các trường:

- Ngày giờ.
- Log level: TRACE, DEBUG, INFO, WARN, ERROR.
- Thread name.
- Request ID nếu log line nằm trong request context.
- Logger/class name.
- Message và stack trace.

Cách đọc:

1. Bắt đầu từ thời điểm user/CI báo lỗi và timezone.
2. Tìm request ID hoặc timestamp trong access log.
3. Tìm cùng request ID trong application log của **đúng node**.
4. Đọc exception đầu tiên và root cause, không chỉ dòng cuối của stack trace.
5. Kiểm tra các warning trước đó: DB connection pool, thread starvation, filesystem, Mesh, plugin hoặc search.
6. So sánh với node khác và cùng thời điểm để phân biệt lỗi local-node với lỗi toàn cluster.

Không bật DEBUG/TRACE toàn bộ package trong thời gian dài trên production nếu chưa có lý do, phạm vi, change window và đánh giá disk/CPU. Logging quá chi tiết có thể tăng I/O, tạo dữ liệu lớn và ghi thêm thông tin nhạy cảm.

### 2.2. Access log

Access log là nguồn quan trọng để phân tích Git hosting và request performance. Một dòng hoàn chỉnh thường có các trường:

1. IP do proxy chuyển tiếp và remote IP trực tiếp kết nối.
2. Protocol: HTTP, HTTPS hoặc SSH.
3. Request ID.
4. Username (thường chỉ có ở phần kết thúc request).
5. Timestamp.
6. Action: HTTP method/URL hoặc lệnh SSH/Git.
7. Request details: referrer/user-agent hoặc client SSH version.
8. HTTP response code hoặc SSH Git process exit code.
9. Bytes read.
10. Bytes written.
11. Labels phân loại operation/cache.
12. Response time tính bằng milliseconds.
13. Session ID.

Ví dụ minh họa, không phải log thật:

```text
10.10.2.15 | https | o*NODE1x120x456x1 | alice |
2026-12-15 09:12:30,123 |
"POST /scm/commerce/checkout.git/git-upload-pack HTTP/1.1" |
"" "git/2.50.1" | 200 | 2048 | 12582912 |
clone,cache:miss | 1840 | session-abc
```

Các điểm cần chú ý:

- i là request start; o là request end. Tìm hai bản ghi cùng request ID để đọc đầy đủ thời lượng và kết quả.
- * trong request ID chỉ request trên cluster; request ID gắn với node đã xử lý.
- IP đầu tiên có thể là địa chỉ client lấy từ X-Forwarded-For; IP cuối là remote peer trực tiếp. Chỉ tin X-Forwarded-For khi proxy được cấu hình và tin cậy đúng.
- HTTP 200 là response thành công ở tầng HTTP; với SSH, exit code của Git process được ghi thay response code HTTP.
- clone, fetch, push, shallow clone, refs, archive là các labels hữu ích để phân loại workload.
- cache:hit, cache:miss, cache:bypass phản ánh hành vi cache/ref advertisement/clone cache theo operation; phải đọc đúng loại cache.
- access-token:id:<id> có thể xuất hiện trong labels khi request dùng access token. Đây là **ID**, không phải token value.
- Request bằng Access Key có thể hiện label/key identity thay vì con người thực hiện; không suy diễn tên hiển thị của key là username người dùng.

### 2.3. Phân tích access log để tìm bottleneck

| Dấu hiệu | Cách diễn giải | Nguồn cần đối chiếu |
| --- | --- | --- |
| Nhiều refs requests trong thời gian ngắn | CI đang polling để phát hiện thay đổi | Jenkins/Bamboo schedule, webhook, ref advertisement cache |
| clone/fetch duration tăng | Pack generation, network, disk, cache hoặc repo lớn | Hosting JMX, CPU, I/O, Mesh, repo size |
| cache:miss tăng đột biến | Cache không phục vụ được request | SCM cache size, node restart, repository change |
| cache:bypass tăng | Một số request bỏ qua cache | Request type/configuration và application logs |
| HTTP 5xx tăng | App/proxy/backend có lỗi | App log, LB log, DB, Mesh |
| SSH exit code khác 0 | Git operation thất bại; không phải HTTP status | Client output, Git/Mesh logs, permissions |
| Bytes written cao | Server gửi nhiều dữ liệu cho client | Clone/fetch size, repeated CI clone, binary history |
| Nhiều NO_USER | Request chưa có authenticated username hoặc hoạt động hệ thống | Endpoint, authentication flow, proxy |
| Response time cao ở một node | Có thể node-local resource/network issue | Node ID, JVM, host metrics, NFS path |

Atlassian lưu ý CI polling liên tục endpoint ref advertisement có thể làm tăng tải. Nếu đang polling, đánh giá webhook/event-driven trigger và cache phù hợp thay vì tăng tần suất polling không cần thiết.

### 2.4. Audit log

Audit log phục vụ **truy vết thay đổi và hành động quản trị**, không thay thế access log hay Git history.

Các trường thường gặp:

- IP/client và proxy chain.
- Event name.
- User responsible.
- Timestamp (thường epoch milliseconds trong format file).
- Affected entity.
- Event details.
- Request ID và session ID.

Vị trí dữ liệu có thể gồm:

- $BITBUCKET_HOME/log/audit/ chứa các file audit JSON.
- Database table AO_C77861_AUDIT_ENTITY lưu audit records.

Các lưu ý vận hành:

- Audit settings nằm trong **Administration → Audit log → Settings**; kiểm tra coverage level và retention.
- Database có giới hạn tối đa khoảng **10 triệu audit records** để tránh ảnh hưởng hiệu năng. Audit events cũng được lưu thành JSON files theo cấu hình retention.
- Không thấy event có thể do coverage level chưa bật event, file đã rotate, retention hết hạn hoặc thay đổi được thực hiện trực tiếp trên database.
- Thay đổi database trực tiếp không được ghi thành Bitbucket audit event; cần phối hợp DBA để xem database audit/query logs nếu phù hợp.
- Audit log là pipeline riêng. Thay đổi logback-spring.xml cho application/access log **không** thay đổi retention/rolling policy của Audit log.
- Không dùng Audit log làm bằng chứng đầy đủ rằng một request Git đã đọc hết source hoặc mọi hành động ở tầng OS đều được ghi nhận.

### 2.5. Mesh logs

Bitbucket 8.0+ chạy Git operations trong Mesh sidecar theo mặc định. Nếu chỉ đọc app log, có thể bỏ lỡ phần Git operation thực thi.

- Sidecar logs: $BITBUCKET_HOME/mesh/logs/.
- Remote Mesh logs: <MESH_HOME>/logs/.
- atlassian-mesh-access.log: request gRPC, request/response IDs, username, operation, RPC status, bytes, duration.
- atlassian-mesh.log: application events, transaction, repository markers và stack traces.

Mesh access log có **Mesh execution ID** và **Bitbucket request ID**. Dùng cả hai để liên kết request từ app node sang Mesh node.

Repository marker có dạng minh họa:

```text
[p/0030/h/8a2a778e2d97e278f541/r/5]
```

Marker định danh partition, hierarchy và repository ID. Dùng marker này cùng project/repository inventory để xác định repo gây lỗi; không nhầm repository ID với slug hiển thị.

## 3. Retention, rotation và tập trung log

Theo cấu hình mặc định được Atlassian công bố cho application/access logs:

| Log | Retention/rotation mặc định | Lưu ý |
| --- | --- | --- |
| atlassian-bitbucket.log | 31 ngày | Daily rotation |
| atlassian-bitbucket-access.log | 10 ngày | File được rotate khi đạt khoảng 25 MB và theo thời gian |
| Audit log | Cấu hình riêng trong Audit log settings | Không điều khiển bằng rolling policy của application log |
| IPD monitoring | Theo log rotation/configuration của app | Mặc định lấy mẫu 60 giây |
| Mesh logs | Theo cấu hình/retention của Mesh | Phải thu thập từ sidecar và remote Mesh nodes |

Các con số trên là mặc định tài liệu, không thay thế chính sách lưu giữ logs của tổ chức. Nếu cần điều tra dài hạn hoặc tuân thủ, nên forward log đến hệ thống tập trung/SIEM có retention, access control, integrity và backup phù hợp.

### 3.1. Thay đổi rolling policy cần thận trọng

Atlassian hướng dẫn application/access log rolling policy thông qua:

```text
<BITBUCKET_INSTALLATION>/app/WEB-INF/classes/logback-spring.xml
```

Các thay đổi cần restart và có thể phải áp dụng lại sau upgrade vì file thuộc installation directory. Nếu thay log.dir, log có thể không được tự đưa vào support zip và Bitbucket mất một số kiểm tra/thông báo về log directory. Không thay đổi đường dẫn log chỉ để “dọn disk” mà không cập nhật collector và support procedure.

**Không áp dụng cấu hình Logback cho Audit log.** Audit logging dùng component riêng; retention của nó cần quản lý trong UI/policy tương ứng.

### 3.2. Centralized logging

Trong cluster, thiết kế collector để:

- Thu thập từ **mọi app node**, sidecar và remote Mesh node.
- Gắn host, node, service, environment, log_type, timestamp.
- Giữ nguyên request ID, session ID, Mesh execution ID và repository marker.
- Chuẩn hóa timezone UTC và đồng bộ NTP.
- Dùng TLS/mTLS và service identity khi forward logs.
- Hạn chế quyền đọc log theo least privilege.
- Thiết lập retention riêng cho audit, application, access và diagnostics.
- Có cảnh báo khi log collector ngừng nhận log hoặc disk log gần đầy.
- Redact credentials, cookies, personal data hoặc secret trước khi chia sẻ ngoài tổ chức.

Đừng mở quyền đọc toàn bộ $BITBUCKET_HOME/log cho mọi developer hoặc vendor. Logs có thể chứa username, IP, repository slug, query parameters, token IDs và nội dung cấu hình.

## 4. In-product diagnostics và System Health

Bitbucket có diagnostics để phát hiện vấn đề cấu hình, component và plugin. **Troubleshooting and Support Tools (ATST)** được cài/enabled mặc định trong các triển khai Data Center mới.

### 4.1. Diagnostics cho app và sự cố

Trong khu vực Administration/Diagnostics, người quản trị có thể:

- Xem alerts theo severity, component, app, node và thời gian.
- Xem issue/alert details và dữ liệu thu thập tại thời điểm alert.
- Phân biệt:
  - **Error:** vấn đề nghiêm trọng ảnh hưởng stability/availability.
  - **Warning:** vấn đề hiệu năng hoặc có nguy cơ trở thành sự cố lớn hơn.
  - **Info:** sự kiện đáng chú ý.
- Tìm các cảnh báo lặp theo app/plugin và node cụ thể.
- Đối chiếu alert với application log, JMX và release/plugin changes.

Tài liệu Diagnostics for third-party apps mô tả summary các alerts trong 30 ngày, được nhóm theo issue và app. Khi nhiều alert cùng loại xuất hiện trong một khoảng rất ngắn, UI có thể chỉ hiển thị một alert đại diện trong mỗi cửa sổ thời gian.

### 4.2. Log analyzer và periodic scan

ATST có thể:

- Scan logs với knowledge base để tìm known issues.
- Lập lịch periodic scans và summaries.
- Theo dõi instance health/configuration.
- Bật thread diagnostics và thu thập Java Flight Recorder khi cần.
- Tạo support zip chứa diagnostics/configuration/logs.

Cần quyền **System administrator** để xem/cấu hình ATST. Kết quả log analyzer là gợi ý chẩn đoán; luôn xác minh alert bằng log, metrics và điều kiện tái hiện.

## 5. JMX: các chỉ số quan trọng của Bitbucket Data Center

JMX (Java Management Extensions) cung cấp MBeans để giám sát JVM và Bitbucket. Atlassian có trang **Enabling JMX counters for performance monitoring** cho từng phiên bản; ở Bitbucket 11.0, các nhóm metrics bao gồm hosting, webhook, thread pools, repository/SCM, tickets, event queue, cluster locks, SSH, rate limiting, HikariCP và storage.

### 5.1. Hosting statistics và Git workload

| MBean/metric | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| SshHostingStatistics | Thống kê Git hosting qua SSH | Theo dõi SSH requests và bytes |
| HttpHostingStatistics | Thống kê Git hosting qua HTTP(S) | Theo dõi clone/fetch/push qua HTTP(S) |
| CloneRequestCount | Số clone requests | So sánh với CI concurrency và access logs |
| FetchRequestCount | Số fetch requests | Phát hiện CI polling/fetch dày |
| CloneRead, CloneWritten | Bytes đọc/ghi trong clone operations | Ước tính network và Git data throughput |
| FetchRead, FetchWritten | Bytes đọc/ghi trong fetch operations | Phát hiện fetch nặng hoặc repo history lớn |
| CloneCacheHit | Clone được phục vụ từ SCM cache | Tỷ lệ cache hit |
| CloneCacheMiss | Clone không được phục vụ từ cache | Đối chiếu cache capacity/repo pattern |
| CloneCacheBypass | Clone bypass SCM cache | Tìm operation/configuration làm cache bị bỏ qua |
| Requests, TotalBytesRead/Written | Tổng requests và byte counters | Theo dõi xu hướng workload |
| Pulls, Pushes | Số SCM pulls/pushes từ khi JVM start | Phân tích xu hướng theo thời gian |

Một số counters tăng dần từ khi JVM khởi động. Khi so sánh, dùng **delta theo khoảng thời gian** hoặc rate, không chỉ đọc tổng count.

### 5.2. Tickets và back-pressure

Bitbucket sử dụng tickets để giới hạn số SCM operations chạy đồng thời, bảo vệ instance khỏi quá tải.

- **Hosting tickets:** giới hạn các push/pull qua HTTP hoặc SSH.
- **Command tickets:** giới hạn các Git commands như git diff, git blame, git rev-list.

| Metric | Ý nghĩa |
| --- | --- |
| Available | Số tickets còn có thể nhận |
| Used | Số tickets đang được sử dụng |
| Total | Tổng mức concurrency cho phép trước back-pressure |
| LastRejection | Thời điểm request gần nhất bị từ chối (nếu có metric) |
| OldestQueuedRequest | Thời điểm request lâu nhất bắt đầu chờ |

**Cảnh báo vận hành:** Available giảm gần 0, Used thường xuyên sát Total, queue tăng hoặc rejection xuất hiện là tín hiệu workload chạm giới hạn. Đối chiếu CPU, Git processes, Mesh, storage và request durations trước khi thay ticket limits. Không tự tăng concurrency chỉ để loại bỏ queue; có thể làm app/DB/Mesh quá tải hơn.

Từ Bitbucket 8.0, Git operations chạy trong Mesh sidecar theo mặc định; một số ticket metrics phải lấy từ **Mesh sidecar JMX**, không chỉ MBeans của Bitbucket application process.

### 5.3. Event queue, cluster locks và thread pools

| Nhóm | Metrics | Điều cần quan sát |
| --- | --- | --- |
| Event statistics | QueueLength, QueueCapacity, RemainingQueueCapacity, RejectedCount, LastRejection | Queue tăng liên tục hoặc event bị reject có thể làm chậm listeners/integrations |
| Cluster locks | LockedCount, QueuedThreadCount, TotalAcquireTimeMillis, TotalAcquireErrorCount | Threads chờ lock và thời gian acquire tăng |
| Thread pools | ActiveCount, PoolSize, MaximumPoolSize, QueueLength, CompletedTaskCount | Pool bận lâu, queue tăng hoặc task không hoàn tất |
| SSH sessions | ActiveSessionCount, MaxActiveSessionCount, SessionExceptionCount, SessionDisconnectedLimitCount | SSH concurrency, connection failures và session limit |
| Rate limiting | RejectedRequestCount, UserMapSize | Request bị rate-limit tăng đột ngột |

Đừng kết luận queue length cao là lỗi nếu chỉ quan sát một snapshot. So sánh với baseline, thời lượng, request rate và số event được xử lý.

### 5.4. Webhooks, mail và integrations

| Metric | Ý nghĩa | Dấu hiệu sự cố |
| --- | --- | --- |
| PublishCount | Event có thể trigger webhook | Số event đầu vào |
| DispatchCount | Webhook dispatches được gửi | So với publish volume |
| DispatchSuccessCount | Dispatch nhận HTTP success | Tỷ lệ thành công |
| DispatchFailureCount | Receiver trả non-2xx | Endpoint receiver hoặc contract lỗi |
| DispatchErrorCount | Lỗi trong quá trình dispatch | DNS, TLS, timeout, network |
| DispatchRejectedCount | Dispatch bị từ chối do circuit breaker hoặc queue quá tải | Back-pressure |
| DispatchInFlightCount | Dispatch đang chờ xử lý | Tồn đọng/in-flight tăng |
| Mail QueueUsage / QueuedMessagesCount | Mức sử dụng mail queue | SMTP hoặc queue backlog |

Webhook queue tăng có thể làm build status/automation cập nhật chậm dù Git push đã thành công. Phân biệt lỗi Git hosting với lỗi event delivery.

### 5.5. Database pool và license

HikariCP MBean:

- ActiveConnections: connection đang dùng.
- IdleConnections: connection rảnh.
- ThreadsAwaitingConnection: thread đang chờ connection.
- TotalConnections: tổng connections hiện có.

Nếu ThreadsAwaitingConnection tăng kéo dài, cần kiểm tra DB response time, connection pool max, DB connection limits và long-running transactions. Không tăng pool max khi DB đã bão hòa.

License MBeans có LicenseCapacity và LicensedUserCount; theo dõi để phát hiện mức sử dụng license gần giới hạn.

### 5.6. Storage metrics trong JMX

Bitbucket 11.0 cung cấp local storage metrics như:

| Metric | Đo gì |
| --- | --- |
| storage.space.local.free.value | Dung lượng trống trên filesystem local |
| storage.space.local.used.value | Dung lượng đã dùng trên filesystem local |
| storage.space.local.caches.value | Kích thước BITBUCKET_HOME/caches |
| storage.space.local.logs.value | Kích thước BITBUCKET_HOME/log |
| storage.space.local.tmp.value | Kích thước BITBUCKET_HOME/tmp |

Các metric local không đại diện cho toàn bộ shared home, external NFS, remote Mesh storage hoặc OpenSearch data. Kết hợp OS/storage monitoring cho các volume đó.

## 6. Bật JMX an toàn

JMX cho phép hệ thống monitoring đọc MBeans. Cần bảo vệ endpoint vì nó có thể tiết lộ trạng thái nội bộ và tùy cấu hình có khả năng quản trị JVM.

### 6.1. Các bước khái quát

1. Mở $BITBUCKET_HOME/shared/bitbucket.properties.
2. Bật:

```properties
jmx.enabled=true
```

3. Tạo JMX password/access file theo tài liệu Atlassian.
4. Giới hạn owner và permissions; ví dụ file chỉ đọc bởi user chạy Bitbucket, permission 600.
5. Cấu hình set-jmx-opts.sh để bật remote JMX authentication và port phù hợp.
6. Chỉ mở JMX port tới monitoring collector được phép qua firewall.
7. Dùng TLS/SSL theo chính sách bảo mật.
8. Restart node theo quy trình bảo trì và xác minh kết nối bằng JConsole/JMX client.
9. Lặp lại cho từng app node.
10. Với Bitbucket 8.0+, bật/thu thập JMX cho **Mesh sidecar** nếu muốn full Git operation/ticket metrics.

Ví dụ cấu hình biến được tài liệu Atlassian minh họa (điều chỉnh port/hostname/path cho môi trường thật):

```bash
JMX_REMOTE_AUTH=password
JMX_REMOTE_PORT=3333
RMI_SERVER_HOSTNAME=-Djava.rmi.server.hostname=<monitorable-hostname>
JMX_PASSWORD_FILE=<protected-path>/jmx.access
```

**Không** disable JMX authentication hoặc expose port JMX trực tiếp ra Internet. Password file không đọc được có thể khiến Bitbucket không khởi động. Đọc kỹ tài liệu version đang chạy trước khi chỉnh file startup; đây là thay đổi vận hành cần change approval.

## 7. In-product diagnostics và Prometheus/Grafana

### 7.1. IPD monitoring

In-product diagnostics monitoring được bật mặc định trong Bitbucket 11.0. Theo tài liệu JMX:

- Polling interval: **60 giây**.
- Quản lý tại **Administration → General configuration → Monitoring**.
- Log output: atlassian-bitbucket-ipd-monitoring.log.
- Có thể dùng concise logging mặc định; extended logging có thêm thông tin nhưng cần cân nhắc trước khi bật.
- Metrics trong JMX được xuất ở extended data format.
- Một số aggregated metrics dùng sliding window khoảng 5 phút và có thể reset sau restart hoặc sau khi bật/tắt monitoring.

Đối với counter, chú ý các rate 1 phút, 5 phút, 15 phút thay vì chỉ nhìn count. Với statistics, xem median/95th/99th percentile, max, mean và standard deviation để hiểu latency tail và outliers.

### 7.2. Prometheus JMX Exporter

Prometheus JMX Exporter chuyển JMX MBeans sang metrics endpoint để Prometheus scrape. Atlassian mô tả mô hình:

```yaml
scrape_configs:
  - job_name: "Bitbucket app metrics"
    scheme: http
    metrics_path: "/metrics"
    static_configs:
      - targets: ["<jmx-exporter-host>:<port>"]
```

Target ở đây là **JMX exporter endpoint**, không phải URL web của Bitbucket. Trong cluster, triển khai/exporter và scrape từng app node; nếu cần Git/Mesh ticket metrics, cấu hình collector cho Mesh sidecar theo tài liệu tương ứng.

- Xác minh Prometheus Status → Targets cho mọi node.
- Tạo Grafana dashboard cho JVM, hosting, tickets, database, webhook, storage và app metrics.
- Giữ endpoint metrics trong mạng nội bộ và bảo vệ bằng firewall/auth/proxy phù hợp.
- Theo dõi performance overhead sau khi bật monitoring; nếu có dấu hiệu ảnh hưởng, đánh giá cấu hình hoặc tạm disable theo hướng dẫn.

### 7.3. App metrics

Application monitoring có thể đo hiệu năng của plugin cụ thể, ví dụ:

- Database transaction/DAO duration.
- Slow web resource/fragment conditions.
- Web template rendering.
- Cache flush/remove/reset.
- REST/SAL request duration.
- Long-running tasks và queue tasks.
- Plugin enable/disable counters.

Metric tags thường chứa plugin key, không phải display name. Dùng UPM/OSGi plugin details hoặc REST summary để ánh xạ plugin key sang tên app/vendor.

## 8. Dashboard và cảnh báo vận hành

Không có một ngưỡng duy nhất đúng cho mọi instance. Thiết lập baseline theo giờ làm việc, peak CI, release windows và repo-size distribution. Các ngưỡng dưới đây là **điểm khởi đầu**; Atlassian Monitor application performance guide nêu ví dụ heap còn dưới 10% trong 2 phút, CPU cao trên 80% trong 2 phút, blocked threads trên 10%, database connections gần 90% trong 5 phút.

| Nhóm | Dashboard/alert | Khi nào điều tra |
| --- | --- | --- |
| Availability | HTTP 5xx, failed health checks, node restart, cluster membership | Lỗi tăng hoặc node mất khỏi cluster |
| Latency | p50/p95/p99 request duration, clone/fetch/push duration | p95/p99 lệch baseline hoặc tăng kéo dài |
| JVM | Heap used/max, GC count/time, OOM, blocked threads | Heap liên tục gần max, Full GC tăng, blocked threads > baseline |
| Git hosting | Clones/fetches/pushes, bytes, cache hit/miss/bypass | Clone concurrency/bytes tăng hoặc cache miss bất thường |
| Tickets | Hosting/command tickets available/used, oldest queued, rejection | Available gần 0, queue tăng, rejected request |
| Thread pools | ActiveCount, QueueLength, completed tasks | Queue tăng trong khi completed không theo kịp |
| Database | Active/idle connections, waiters, query latency, DB CPU | Pool gần max, thread chờ connection, slow queries |
| Mesh | Sidecar/remote node health, RPC latency, repo repair/errors, disk | RPC errors/latency tăng, node mất kết nối, disk/inodes thấp |
| Storage | Disk free, inode free, IOPS, latency, NFS errors | Disk/inode gần cạn, I/O wait/NFS latency tăng |
| OpenSearch | Cluster health, shard status, indexing/search latency | Search degraded nhưng Git operations có thể vẫn hoạt động |
| Webhooks | In-flight, rejected, error, non-2xx, failure ratio | Dispatch queue tăng hoặc endpoint lỗi |
| Audit/logging | Log ingestion lag, missing node stream, disk/retention | Collector mất log hoặc retention không đáp ứng policy |
| License | Licensed users / capacity | User count gần license capacity |

### 8.1. Alert không nên chỉ dựa trên một snapshot

Ví dụ:

- Một lần CPU đạt 85% trong build burst không nhất thiết là sự cố.
- Ticket availability chạm thấp trong vài giây có thể là burst; nhưng queue/rejections kéo dài là tín hiệu nghiêm trọng hơn.
- Heap cao ngay trước GC không giống heap cao liên tục sau GC.
- Một webhook failure có thể là receiver tạm thời; hàng nghìn dispatch failures là backlog/integration outage.
- Repository size UI tăng không đồng nghĩa Git objects tăng tương ứng; phải đối chiếu filesystem và object counts.

Ưu tiên cảnh báo theo **duration, rate of change, saturation và user impact**, có deduplication và owner rõ ràng.

## 9. Theo dõi tài nguyên Git và dung lượng repository

### 9.1. Vị trí repository data

Trong mô hình repository storage truyền thống, Git repository directories thường nằm dưới:

```text
$BITBUCKET_HOME/shared/data/repositories/<repo-id>/
```

repo-id là internal repository ID, không phải slug. Khi sử dụng Bitbucket Mesh, repository data có thể nằm trên Mesh node storage; xác định topology và mapping trước khi kiểm tra filesystem. Không sửa file trực tiếp trong các thư mục repository khi Bitbucket đang quản lý chúng.

### 9.2. Repository size trong UI chỉ là ước lượng

Trong Repository settings → **Repository Details → Retrieve Size Details**, Bitbucket hiển thị approximate repository size.

Atlassian mô tả cách tính:

1. Nếu có pack files, kích thước xấp xỉ được tính bằng tổng dung lượng các pack files.
2. Nếu không có pack files, Bitbucket duyệt loose objects và cộng kích thước từng object.
3. Việc duyệt loose objects bị giới hạn khoảng **75 ms** vì lý do hiệu năng; repo lớn hoặc volume chậm có thể cho kết quả thiếu/khác nhau.
4. **Git LFS data không được tính** trong con số đó.
5. Có known issue về repository size hiển thị không chính xác.

Vì vậy không dùng con số UI như số đo chính xác để capacity planning hoặc chargeback. Full clone trên client cũng không luôn bằng server footprint: server có thể có objects chờ GC, refs/objects phục vụ PR hoặc dữ liệu không được clone thông thường tải về.

### 9.3. Đo disk usage trên server

Trên node/volume được quản trị cho phép, với repository truyền thống:

```bash
# Disk usage của từng repository; chạy trong cửa sổ/host phù hợp.
du -sh "$BITBUCKET_HOME"/shared/data/repositories/*

# Sắp xếp để tìm repository chiếm nhiều dung lượng.
du -sh "$BITBUCKET_HOME"/shared/data/repositories/* 2>/dev/null |
  sort -rh | head -20

# Kiểm tra object/pack counts cho một repository đã xác định.
cd "$BITBUCKET_HOME/shared/data/repositories/<repo-id>"
git count-objects -vH

# Kiểm tra integrity (read-only); chỉ chạy theo quyền và runbook.
git fsck --full --no-dangling
```

Lưu ý:

- du trên shared home chỉ đo phần repository được lưu ở volume đó; không tự bao gồm Mesh remote storage, LFS object store ngoài, backups hoặc OpenSearch.
- git count-objects đo loose objects và packfiles, không thay thế tổng dung lượng filesystem.
- git fsck có thể tốn I/O trên repository lớn; cân nhắc chạy trên bản sao/maintenance window khi instance đang chịu tải.
- Không chạy các lệnh trên với repository ID chưa được xác minh hoặc thư mục đang có thay đổi bảo trì.
- Tránh quét toàn bộ hàng nghìn repos ngay trên production vào giờ cao điểm; ưu tiên lấy filesystem metrics và kiểm tra có mục tiêu.

### 9.4. Database size inventory: thận trọng

Atlassian có KB minh họa truy vấn bảng bb_repo_size trên PostgreSQL để liệt kê approximate size theo repository. Tuy nhiên schema database có thể thay đổi, query không được support trực tiếp và có thể phải chỉnh cho database engine khác. Ưu tiên REST API công khai cho dữ liệu ứng dụng và công cụ UI được hỗ trợ; chỉ dùng truy vấn DB best-effort khi DBA/Atlassian xác nhận phù hợp.

Không ghi trực tiếp vào các bảng Bitbucket để “sửa” repository size hoặc GC metadata.

## 10. Git object growth, pack files và garbage collection

Git lưu dữ liệu trong objects. Khi có push mới, objects có thể được lưu dạng loose objects trước khi được repack vào packfiles. Nhiều packfiles hoặc loose objects tích tụ có thể làm tăng disk usage và khiến clone/fetch kém hiệu quả.

### 10.1. Theo dõi object store

Các chỉ số/đường dẫn hữu ích:

- git count-objects -vH: số loose objects, dung lượng loose, số packfiles và pack size.
- objects/pack/: packfiles và index files.
- objects/17/: một thư mục fan-out dùng trong một số ngưỡng kiểm tra GC của Atlassian.
- app-info/gc.log: lịch sử/metadata về hoạt động GC của repository (nếu có).
- Repository filesystem usage và tốc độ tăng theo ngày/tuần.

Theo hướng dẫn Atlassian, các điều kiện có thể kích hoạt repack tự động gồm **hơn 50 packfiles** hoặc **hơn 6.700 loose objects**, được xấp xỉ bằng hơn 27 objects trong objects/17. Ngưỡng và thuật toán có thể thay đổi theo release; đối chiếu tài liệu đúng version trước khi đưa vào alert.

### 10.2. Bitbucket quản lý GC như thế nào?

Bitbucket không đơn giản chạy Git gc trên mọi repository. Nó sử dụng các thao tác thấp hơn như:

- git pack-refs: gộp loose refs.
- git repack: gom objects vào packfiles nén.
- git prune: xóa objects không còn reachable khi đủ điều kiện.

Thông thường, **để Bitbucket tự quản lý GC**. Không chạy git gc trực tiếp trên repository do Bitbucket quản lý; thao tác này có thể xung đột với cơ chế GC nội bộ.

Với repository có forks, Bitbucket dùng Git alternates; fork có thể còn cần objects ở parent repo. Vì vậy hệ thống có thể repack nhưng **không prune** parent repo. Atlassian cũng áp dụng cooldown mặc định cho repack/prune (tài liệu hiện hành nêu 16 giờ).

### 10.3. Khi nào mới cân nhắc manual GC?

Chỉ xem xét khi:

- Repository tăng dung lượng bất thường do loose objects.
- Clone/fetch chậm do quá nhiều packfiles.
- Đã rewrite history để loại bỏ secret/binary và cần đánh giá unreachable objects.
- Có bằng chứng GC tự động không giải quyết được vấn đề.

Trước khi thực hiện:

1. Có approval của repository/platform owner.
2. Backup repository và xác minh restore.
3. Xác định forks/alternates và downstream consumers.
4. Thử trên bản copy để ước tính lợi ích và thời gian.
5. Dừng Bitbucket hoặc tạo maintenance window không có active pushes.
6. Thực hiện đúng runbook Atlassian cho version đang chạy, bằng user service Bitbucket.
7. Verify git fsck, object counts, repository clone và application health.
8. Ghi before/after metrics và rollback path.

git prune có thể xóa vĩnh viễn unreachable objects. Không tự chạy lệnh prune hoặc repack theo ví dụ trên Internet trên production. Khi có forks, không prune objects mà fork còn tham chiếu. Nếu nghi có corruption, giữ nguyên bằng chứng và liên hệ Atlassian Support.

## 11. Theo dõi Mesh, shared home, disk và Git LFS

Bitbucket 8.0+ sử dụng Mesh sidecar cho Git operations theo mặc định. Vì vậy dashboard chỉ theo dõi app JVM có thể bỏ sót tài nguyên tiêu thụ ở Mesh process.

Theo dõi riêng:

- Mesh sidecar JVM CPU, heap, GC, threads và restart.
- Remote Mesh node CPU, RAM, disk, inodes và network.
- Mesh access request duration, RPC errors, bytes read/written.
- Repository markers, transaction IDs, repair operations và GC logs.
- Shared home/NFS latency, IOPS, errors và free space.
- Local cache/log/tmp trên mỗi app node.
- Git LFS object storage/quota/endpoint nếu dùng LFS.

**Không nhầm** Git repository packfiles, LFS objects, Pipelines artifacts, package registry, backup và OpenSearch indexes. Chúng có vòng đời, quota, backup và metric khác nhau.

## 12. Runbook: điều tra một Git clone chậm

### 12.1. Tiếp nhận triệu chứng

Thu thập:

- Thời điểm bắt đầu/kết thúc và timezone.
- User/CI job, client OS và Git version.
- Protocol HTTP(S) hay SSH.
- Workspace/project/repository slug.
- Clone đầy đủ hay shallow clone, branch/ref và repo size ước lượng.
- App node/region nếu biết.
- Có phải mọi người dùng hay một client riêng gặp lỗi?

### 12.2. Ghép log

1. Tìm request trong atlassian-bitbucket-access.log trên các app nodes.
2. Ghi request ID, node ID, protocol, user, action, status/exit code, bytes và duration.
3. Tìm cùng request ID trong atlassian-bitbucket.log.
4. Nếu Git request được xử lý bởi Mesh, tìm Bitbucket request ID/Mesh execution ID trong Mesh access/application logs.
5. Đối chiếu timestamp với LB/proxy logs và CI job logs.
6. Nếu chỉ một repo bị ảnh hưởng, kiểm tra repository disk/object counts và fork status.
7. Nếu nhiều repo trên cùng node bị ảnh hưởng, kiểm tra node CPU/RAM/disk/NFS/DB.
8. Nếu mọi node đều bị ảnh hưởng, kiểm tra shared DB, shared home, network, Mesh cluster hoặc external dependency.

### 12.3. Đối chiếu metrics

- Clone request count/bytes và cache hit/miss/bypass.
- Hosting tickets available/used/queued/rejected.
- Git process CPU/RSS và node I/O wait.
- Mesh RPC latency, errors và disk.
- Database pool active/idle/waiting.
- Thread pool queue/active count.
- NFS latency và shared storage free space.
- CI concurrency và ref polling rate.

### 12.4. Hành động

| Finding | Hành động tiếp theo |
| --- | --- |
| Clone cache miss cao | Đánh giá SCM cache, cache capacity và node restart |
| Hosting tickets cạn | Xác định workload burst và bottleneck trước khi đổi concurrency |
| Mesh RPC chậm | Kiểm tra Mesh node CPU/disk/network và logs |
| NFS latency cao | Làm việc với storage/network owner, xác định volume/route |
| DB pool wait cao | DBA kiểm tra connections, waits và long queries |
| Một repo có nhiều packfiles/loose objects | Đánh giá GC theo runbook, không chạy git gc trực tiếp |
| Nhiều refs từ CI polling | Tối ưu trigger/webhook và ref advertisement caching phù hợp |
| App/plugin thread pool nghẽn | Xem JMX/IPD app diagnostics và vendor logs |

## 13. Runbook: audit event bị thiếu hoặc log không có dữ liệu

1. Xác định event và timestamp UTC, actor, resource và request/session ID.
2. Kiểm tra Audit coverage level có bật event tương ứng không.
3. Kiểm tra file audit cũ nhất còn lưu và database audit record gần nhất.
4. Xác minh retention/rotation và file collector có bỏ lỡ node nào không.
5. Nếu thay đổi được thực hiện trực tiếp ở DB, hỏi DBA về DB audit/query logs.
6. Dùng access log để xác minh request có đến Bitbucket; dùng app log để xem kết quả.
7. Nếu hoạt động Git, kết hợp Git refs/commit history, PR history và CI records.
8. Ghi rõ dữ liệu nào có thể xác minh, dữ liệu nào chưa có coverage.
9. Không kết luận “không có hoạt động” chỉ vì Audit log không có record.

## 14. Support zip và chia sẻ diagnostics

ATST có thể tạo support zip cho một node hoặc nhiều nodes trong cluster. Support zip thường chứa logs và diagnostic/configuration data hữu ích cho Atlassian Support.

Mặc định hiện hành của Support Zip app:

- Log files được chọn thường giới hạn ở những file sửa đổi trong **5 ngày gần nhất**.
- Mặc định **100 MB mỗi file**; có thể tùy chỉnh.
- Một số file như thread dumps và Tomcat access logs không nằm trong default selection; có thể chọn bổ sung.
- ATST cố gắng loại usernames/passwords trong configuration files nhưng **không loại toàn bộ username hoặc thông tin nhạy cảm trong logs**.
- Nếu chuyển log sang directory khác, support zip có thể không thu thập được chúng tự động.

Trước khi gửi ra ngoài:

1. Kiểm tra danh sách file và time range.
2. Đảm bảo lấy support zip từ các node có liên quan.
3. Redact access tokens, personal data, customer data, internal hostnames/IPs theo policy.
4. Không sửa hoặc xóa evidence gốc.
5. Giữ một bản trong secure evidence store.
6. Gửi qua Atlassian Support portal được phê duyệt, không đăng log lên public forum.

## 15. Case study: CI clone chậm và disk repository tăng nhanh

### 15.1. Tình huống giả định

Một tổ chức có Bitbucket Data Center cluster ba app nodes, hai remote Mesh nodes và Jenkins. Sau khi mở rộng pipeline parallelism:

- Clone duration p95 tăng từ 35 giây lên 140 giây.
- Bytes written tăng mạnh vào 09:00 và 14:00.
- CloneCacheMiss tăng, CloneCacheHit không tăng tương ứng.
- Hosting tickets Available thường xuyên xuống thấp.
- Một repository lớn có số packfiles tăng nhanh.
- Application log không có lỗi nghiêm trọng.

### 15.2. Điều tra

1. Lọc access log theo thời gian, operation clone, request ID, repo slug và node.
2. So sánh duration, bytes và cache labels; xác định clone đến từ Jenkins hay developer.
3. Dùng Mesh execution ID để tìm Mesh access log; kiểm tra RPC duration và bytes.
4. Đối chiếu CloneCacheHit/Miss, hosting tickets và thread pool queues.
5. Xem OS metrics: CPU, Git process RSS, disk latency, inode, NFS/remote Mesh throughput.
6. Với repository có nhiều packfiles, thu thập git count-objects -vH, du và GC log theo quy trình read-only/approved.
7. Kiểm tra Jenkins job parallelism và polling/ref advertisement frequency.
8. So sánh các node: nếu chỉ một Mesh node có latency cao, có thể là storage/network cục bộ.

### 15.3. Remediation có kiểm soát

- Giới hạn CI concurrency tạm thời theo capacity thực.
- Điều chỉnh trigger để tránh polling quá dày.
- Kiểm tra SCM cache hit/miss và cấu hình cache theo tài liệu.
- Sửa storage/network bottleneck nếu Mesh/NFS latency cao.
- Nếu repo cần repack, tạo backup, xác định forks và maintenance window; dùng Bitbucket GC runbook.
- Theo dõi lại p95/p99, cache hit ratio, ticket availability và bytes per clone.

### 15.4. Tiêu chí xác nhận đã phục hồi

- p95 clone duration gần baseline hoặc đạt mục tiêu nội bộ.
- Không có queue/rejection kéo dài ở hosting tickets.
- Mesh RPC và storage latency ổn định.
- Cache hit/miss phù hợp với workload.
- Không có lỗi Git integrity sau bảo trì.
- Không có tăng trưởng disk bất thường trong vài chu kỳ quan sát.
- CI release jobs, PR operations và developer clone/fetch hoạt động bình thường.

Các số liệu case study là giả định để luyện tập, không phải SLO của Atlassian.

## 16. Bài thực hành: lập dashboard và phân tích repository

### 16.1. Mục tiêu

Người học thiết kế dashboard cho một Bitbucket Data Center cluster và chẩn đoán một tình huống Git workload tăng đột biến.

### 16.2. Inventory giả định

```text
Deployment: Bitbucket Data Center 11.0
App nodes: bb-app-01, bb-app-02, bb-app-03
Mesh: bb-mesh-01, bb-mesh-02
Database: external PostgreSQL
Search: remote OpenSearch
CI: Jenkins
Repository: commerce/checkout-api (repo-id giả định 1842)
Peak clone concurrency: 16
Audit retention: policy nội bộ 180 ngày
Log collector: internal SIEM
```

### 16.3. Nhiệm vụ

1. Lập sơ đồ nguồn logs từ app nodes, Mesh nodes, DB, LB và CI.
2. Liệt kê log file cần thu thập cho clone/fetch/push và admin changes.
3. Tạo dashboard JMX gồm HTTP/SSH hosting, CloneCacheHit/Miss, tickets, thread pools, HikariCP, webhooks, cluster locks và SSH sessions.
4. Bổ sung OS dashboard cho CPU, heap/RSS, GC, disk free, inodes, IOPS, network và NFS.
5. Thiết kế alert khi hosting tickets cạn, DB pool chờ connection, event queue reject, webhook dispatch error hoặc disk sắp đầy.
6. Tìm một request giả định trong access log và ghép application log + Mesh access log bằng request IDs.
7. Đo repository 1842 bằng UI approximate size, filesystem usage và git count-objects -vH; giải thích vì sao các số khác nhau.
8. Kiểm tra GC log, pack count và loose object count; xác định có nên để Bitbucket tự quản lý GC hay mở change request.
9. Tạo support zip từ node liên quan trong lab và lập checklist redaction.
10. Viết incident report có timeline, evidence, root cause hypothesis, impact và action owner.

### 16.4. Dữ liệu giả lập cho dashboard

| Metric | Baseline | Sự cố giả lập | Câu hỏi |
| --- | ---: | ---: | --- |
| Clone p95 | 35 s | 140 s | Request nào chậm? |
| CloneCacheHit ratio | 78% | 24% | Vì sao cache hit giảm? |
| Hosting tickets available | 18 | 1 | Back-pressure có xảy ra? |
| Hikari threads awaiting | 0 | 12 | DB pool hay DB server? |
| Mesh RPC p95 | 120 ms | 1.8 s | Mesh/storage/network? |
| Disk free | 42% | 12% | Volume nào tăng nhanh? |
| Webhook failures | 0.3% | 8% | Receiver hay dispatch queue? |

### 16.5. Rubric đánh giá

| Tiêu chí | Bằng chứng cần có |
| --- | --- |
| Log inventory | Đúng app/access/audit/IPD/Mesh logs |
| Correlation | Dùng request ID và Mesh execution ID |
| Access log | Đọc protocol, status, bytes, duration và labels |
| Audit | Biết coverage, retention và record limit |
| JMX | Theo dõi hosting, tickets, pools, queue, locks |
| Mesh | Không bỏ sót sidecar/remote Mesh metrics/logs |
| Git storage | Phân biệt UI approximate, filesystem và clone size |
| GC | Không chạy git gc trực tiếp; có backup/maintenance gate |
| Dashboard | Có baseline, rate, percentiles và alerts |
| Support zip | Chọn node/time range và redact dữ liệu |
| Incident report | Có evidence, owner, action và verification |

## 17. Câu hỏi tự kiểm tra

1. Vì sao một Bitbucket cluster cần thu thập log từ mọi app node?
2. Application log khác access log ở mục đích nào?
3. Audit log khác access log ở điểm nào?
4. Access log request ID có thể dùng để làm gì?
5. Ký tự i và o trong request ID biểu thị gì?
6. Vì sao cần đồng bộ NTP giữa app nodes và Mesh nodes?
7. Những trường nào trong access log cho biết operation clone/fetch/push?
8. HTTP status code và SSH exit code khác nhau ra sao?
9. Bytes read/written giúp phân tích clone performance thế nào?
10. cache:hit, cache:miss, cache:bypass thể hiện gì?
11. Vì sao nhiều refs requests có thể do CI polling?
12. Audit log được lưu ở đâu ngoài filesystem?
13. Audit database có giới hạn record như thế nào?
14. Vì sao một thay đổi trực tiếp trong database không xuất hiện trong Bitbucket audit log?
15. Tại sao Logback config không thay retention của Audit log?
16. Mesh sidecar logs nằm ở đâu?
17. Remote Mesh logs nằm ở đâu?
18. Mesh access log sử dụng protocol nào?
19. Mesh execution ID liên kết với Bitbucket request ID ra sao?
20. Vì sao chỉ xem app JMX không đủ để monitor Git operations từ Bitbucket 8.0?
21. CloneCacheMiss tăng có thể do nguyên nhân nào?
22. Hosting tickets và Command tickets giới hạn loại workload nào?
23. Available tickets gần 0 có ý nghĩa gì?
24. RejectedCount của EventStatistics tăng báo hiệu điều gì?
25. HikariCP ThreadsAwaitingConnection cho biết vấn đề nào?
26. DispatchRejectedCount khác DispatchFailureCount ra sao?
27. ClusterLocks QueuedThreadCount tăng cần điều tra gì?
28. JMX counters cumulative khác statistics sliding window ra sao?
29. Tại sao phải dùng delta/rate thay vì chỉ đọc tổng count?
30. In-product diagnostics polling mặc định bao nhiêu giây?
31. Log nào chứa in-product diagnostics metrics?
32. Vì sao JMX password file phải có permission chặt?
33. Tại sao không expose JMX endpoint ra Internet?
34. Prometheus JMX exporter endpoint khác Bitbucket web endpoint thế nào?
35. Repository Details Retrieve Size Details có phải số đo chính xác không?
36. Vì sao repository size UI có thể bỏ sót loose objects?
37. Git LFS data có được tính trong approximate repository size không?
38. Vì sao server repository size khác local clone size?
39. git count-objects -vH cung cấp thông tin gì?
40. Bitbucket dùng những thao tác Git nào để quản lý GC?
41. Vì sao không chạy git gc trực tiếp trên repository Bitbucket quản lý?
42. Vì sao forked repositories có thể không được prune?
43. Manual GC cần backup và maintenance window vì sao?
44. Support zip mặc định thu thập logs trong khoảng thời gian nào?
45. Vì sao phải inspect/redact support zip trước khi gửi Atlassian?
46. Một log không có request ID có nghĩa là không có request không?
47. Khi clone chậm chỉ ở một Mesh node, nên kiểm tra nguồn nào?
48. Khi ticket queue tăng và database waiters cũng tăng, nên điều tra theo thứ tự nào?
49. Tại sao không nên parse hàng GB access logs trực tiếp trên production?
50. Một incident report vận hành nên ghi những bằng chứng và hành động nào?

## 18. Tài liệu tham khảo chính thức

### Logs, Audit và support diagnostics

- [Atlassian — How to read the Bitbucket Data Center Log Formats](https://support.atlassian.com/bitbucket-data-center/kb/how-to-read-the-bitbucket-data-center-log-formats/): access/application/audit/Mesh log fields, request IDs và repository markers.
- [Atlassian — Configure Bitbucket Data Center Logging](https://support.atlassian.com/bitbucket-data-center/kb/configure-bitbucket-data-center-logging/): application/access log rotation, retention và các giới hạn của Audit log.
- [Atlassian — Entries for changes made are missing from the audit logs](https://support.atlassian.com/bitbucket-data-center/kb/entries-for-changes-made-are-missing-from-the-audit-logs-in-bitbucket-data-center/): audit coverage, rotation, DB record limit và direct DB edits.
- [Atlassian — Find user-specific repository access](https://support.atlassian.com/bitbucket-data-center/kb/find-user-specific-information-on-projects-repositories-access-in-bitbucket/): access log và audit evidence.
- [Atlassian — Troubleshooting and Support Tools](https://confluence.atlassian.com/support/troubleshooting-and-support-tools-790796813.html): instance health, log analyzer, periodic scans, thread diagnostics và JFR.
- [Atlassian — Create a Support Zip](https://confluence.atlassian.com/support/create-a-support-zip-790796819.html): nội dung, time range, file size và redaction.

### JMX, IPD và monitoring

- [Atlassian — Enabling JMX counters for performance monitoring (Bitbucket Data Center 11.0)](https://confluence.atlassian.com/bitbucketserver/enabling-jmx-counters-for-performance-monitoring-776640189.html): hosting, tickets, webhooks, threads, events, locks, SSH, HikariCP, storage và IPD metrics.
- [Atlassian — Monitor application performance](https://confluence.atlassian.com/bitbucketserver/monitor-application-performance-1167692894.html): JMX exporter và application monitoring.
- [Atlassian — Monitor Bitbucket with Prometheus and Grafana](https://confluence.atlassian.com/bitbucketserver/monitor-bitbucket-with-prometheus-and-grafana-1167692896.html): Prometheus scrape và Grafana dashboards.
- [Atlassian — Application metrics reference](https://confluence.atlassian.com/bitbucketserver/application-metrics-reference-1167692899.html): app performance metrics và ví dụ alerts.
- [Atlassian — Diagnostics for third-party apps](https://confluence.atlassian.com/bitbucketserver/diagnostics-for-third-party-apps-1822592005.html): alert severity và issue/app grouping.
- [Atlassian — Pass JVM arguments to the Mesh sidecar](https://support.atlassian.com/bitbucket-data-center/kb/how-to-pass-jvm-arguments-to-the-mesh-sidecar/): JMX, heap dump và GC logging cho sidecar.

### Git repository sizing và maintenance

- [Atlassian — Repository Sizing and Health Check Guide](https://support.atlassian.com/bitbucket-data-center/kb/bitbucket-data-center-repository-sizing-and-health-check-guide/): repository object counts, packfiles và GC conditions.
- [Atlassian — Find the size of a repository hosted on Bitbucket Data Center](https://support.atlassian.com/bitbucket-data-center/kb/how-to-find-the-size-of-a-repository-hosted-on-bitbucket-datacenter/): UI, database và filesystem sizing.
- [Atlassian — How approximate repository size is calculated](https://support.atlassian.com/bitbucket-data-center/kb/how-is-the-approximate-repository-size-calculated-in-bitbucket-data-center/): 75 ms loose-object traversal, packfiles và LFS exclusion.
- [Atlassian — Perform manual garbage collection](https://support.atlassian.com/bitbucket-data-center/kb/how-to-perform-manual-garbage-collection-on-a-repository-in-bitbucket-server/): repack/prune, forks, backups và maintenance window.
- [Atlassian — Understanding git repack and git prune options](https://support.atlassian.com/bitbucket-data-center/kb/understanding-git-repack-and-git-prune-options-in-bitbucket-data-center/): cách các lệnh low-level ảnh hưởng object retention và repository size.
- [Git — git-count-objects](https://git-scm.com/docs/git-count-objects): loose objects và packfile statistics.
- [Git — git-fsck](https://git-scm.com/docs/git-fsck): kiểm tra object integrity.
- [Git — git-repack](https://git-scm.com/docs/git-repack): pack object storage.
- [Git — git-prune](https://git-scm.com/docs/git-prune): unreachable objects và rủi ro xóa dữ liệu.

> **Ghi nhớ:** Để vận hành Bitbucket Data Center, hãy kết hợp **application/access/audit/Mesh logs**, **JMX/IPD metrics**, **OS/database/storage monitoring** và **Git object/repository measurements**. Dùng request ID và Mesh execution ID để truy vết end-to-end. Đo repository size bằng đúng lớp storage; UI chỉ là approximate và không bao gồm LFS. Để Bitbucket quản lý Git GC theo mặc định; **không chạy git gc trực tiếp** trên repository do Bitbucket quản lý. Khi cần manual repack/prune, phải có backup, kiểm tra forks, maintenance window, người phê duyệt và bước xác minh sau thao tác. Thu thập support zip có chọn lọc và redact trước khi chia sẻ.
