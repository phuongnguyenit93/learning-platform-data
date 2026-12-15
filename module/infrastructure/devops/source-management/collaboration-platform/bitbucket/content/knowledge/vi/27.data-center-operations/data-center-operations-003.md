# Đánh giá Bitbucket Mesh cho lưu trữ Git phân tán theo phiên bản

## 1. Mục tiêu bài học

Bitbucket Data Center cần lưu trữ repository Git có độ sẵn sàng cao, độ trễ thấp và khả năng phục vụ nhiều nhóm phát triển đồng thời. Trong mô hình truyền thống, các application nodes trong cụm Bitbucket dùng chung một hệ thống tệp mạng (thường là NFS) để truy cập Git repositories. Khi số lượng repository, branch, hoạt động push/pull và người dùng tăng, độ trễ I/O của hệ thống tệp mạng có thể trở thành nút thắt.

**Bitbucket Mesh** là hệ thống lưu trữ Git phân tán, sao chép và mở rộng theo chiều ngang dành cho Bitbucket Data Center. Mesh chuyển Git repository data đến các Mesh nodes có đĩa lưu trữ riêng, đưa xử lý Git gần dữ liệu và duy trì nhiều replica để tăng khả năng chịu lỗi.

Bài học thuộc chương **Vận hành Data Center** của module `COLLABORATION_BITBUCKET`. Nội dung giúp kiến trúc sư hệ thống, quản trị viên Bitbucket và kỹ sư hạ tầng đánh giá Mesh dựa trên workload, hiệu năng, tính sẵn sàng, chi phí, vận hành và khả năng phục hồi.

Sau bài, bạn có thể:

- Giải thích Mesh là gì, Mesh node, shard/partition, replication và control plane.
- So sánh lưu trữ Git trên NFS với Mesh về độ trễ I/O, hiệu năng, khả năng chịu lỗi và độ phức tạp.
- Hiểu replication factor mặc định là **3**, yêu cầu tối thiểu **3 Mesh nodes** và quy tắc write quorum.
- Đánh giá khi nào Mesh mang lại giá trị và khi nào shared filesystem hiện tại vẫn phù hợp.
- Ước lượng dung lượng, CPU, RAM, I/O, network và chi phí theo replication factor.
- Xây dựng topology có nhiều availability zones, hiểu điều kiện độ trễ mạng và các giới hạn khi thay đổi zone.
- Kiểm tra license, phiên bản tương thích, Git, hệ điều hành, home directory và NTP trước khi cài đặt.
- Cài đặt, khởi chạy, kết nối và quản lý Mesh nodes qua giao diện Bitbucket Data Center.
- Lập kế hoạch chuyển repository sang Mesh theo fork hierarchy, batch và trạng thái migration.
- Phân biệt Git LFS objects với Git repositories trong quá trình migration.
- Theo dõi replica consistency, repair operations, migration, gRPC calls và ticket utilization.
- Thiết kế backup/restore nhất quán cho database, shared home và từng Mesh node.
- Xử lý node offline, replica không nhất quán, mất quorum, lỗi kết nối và sidecar startup.
- Đánh giá rủi ro trước khi upgrade, thêm node hoặc loại bỏ node.
- Lập phương án Mesh có tiêu chí nghiệm thu và kế hoạch vận hành.

> **Phạm vi:** Bitbucket Data Center, không phải Bitbucket Cloud. Nội dung tham chiếu tài liệu Atlassian Data Center 10.5 và Mesh compatibility matrix được kiểm tra ngày **15/12/2026**. Phiên bản Bitbucket và Mesh có ma trận tương thích riêng; hãy tra đúng patch version của môi trường trước khi cài đặt hoặc nâng cấp. Không coi Mesh là dịch vụ lưu trữ độc lập có thể thay thế database, shared home hoặc quy trình backup của toàn bộ Bitbucket.

## 2. Bitbucket Mesh giải quyết vấn đề gì?

### 2.1. Mô hình lưu trữ Git truyền thống

Trong một triển khai Bitbucket Data Center dạng cluster, nhiều application nodes xử lý yêu cầu của người dùng. Git repositories thường nằm trên shared filesystem được mount từ các application nodes.

```text
Developer / CI clients
        |
   Load balancer
        |
  +-----+-----+-----+
  |           |     |
App node 1  App 2  App 3
  |           |     |
  +-----------+-----+
              |
       Shared filesystem
             (NFS)
              |
        Git repositories
```

Ưu điểm của shared filesystem là mô hình triển khai quen thuộc: các application nodes nhìn thấy cùng một repository store. Tuy nhiên, các thao tác Git có nhiều hoạt động I/O nhỏ như đọc refs, loose objects, metadata và cập nhật object. Khi dữ liệu nằm trên NFS, mỗi thao tác có thể phải đi qua mạng và chịu thêm độ trễ.

Atlassian giải thích rằng độ trễ I/O tăng đặc biệt ảnh hưởng đến Git vì Git phụ thuộc vào thao tác filesystem nhanh. Một yêu cầu liệt kê branch/tag có thể phát sinh hàng nghìn lần truy cập object/ref; tổng thời gian tăng đáng kể khi mỗi lần truy cập đi qua filesystem mạng.

### 2.2. Mô hình Mesh

Mesh đưa repository data và quá trình xử lý Git đến các Mesh nodes. Mỗi node có CPU, RAM và storage riêng. Các repository được phân phối và sao chép lên một tập node phù hợp với replication factor.

```text
Developer / CI clients
        |
   Load balancer
        |
  +-----+-----+-----+
  |           |     |
App node 1  App 2  App 3
  |           |     |
  +-----------+-----+
              |
      Mesh control plane
              |
       +------+------+------+
       |             |      |
    Mesh A         Mesh B  Mesh C
    local disk     local   local
       |             |      |
       +--- replicas-+------+
              |
       Distributed Git data
```

Các application nodes gọi Mesh qua giao tiếp RPC/gRPC. Mesh node xử lý Git trên dữ liệu ở local disk, thay vì để application node thực hiện nhiều thao tác filesystem từ xa trên NFS.

**Điểm khác biệt cốt lõi:** Mesh phân phối cả **storage và Git processing**. Chỉ thêm application nodes vào một cụm NFS không nhất thiết giải quyết được nút thắt I/O của shared filesystem.

## 3. Các thành phần trong kiến trúc Mesh

| Thành phần | Vai trò |
| --- | --- |
| Bitbucket application node | Xử lý web/API, PR, quyền truy cập, điều phối yêu cầu và logic ứng dụng |
| Mesh node | Chạy Mesh application, cung cấp RPC để đọc, ghi và quản lý Git repositories |
| Replica | Bản sao dữ liệu repository trên một Mesh node |
| Replication factor | Số replica được duy trì cho repository/partition |
| Partition | Đơn vị tổng hợp dùng để phân phối và quản lý nhóm repository replicas |
| Control plane | Thành phần trong Bitbucket application quản lý node, topology, replica placement và routing |
| Sidecar | Tiến trình Mesh cục bộ đi cùng application node để xử lý Git; không phải remote replicated Mesh node |
| Shared home | Nơi lưu các dữ liệu Bitbucket dùng chung và các thành phần không được chuyển sang Mesh |

### 3.1. Control plane và data plane

Có thể hiểu kiến trúc qua hai vai trò:

- **Control plane:** biết node nào đang hoạt động, replica nào nhất quán, repository được đặt ở đâu và yêu cầu cần định tuyến tới node nào.
- **Mesh nodes/data plane:** thực hiện các thao tác Git trên replica được phân bổ cho node.

Control plane chịu trách nhiệm phân phối cấu hình, cấp phát repository replicas, định tuyến yêu cầu tới replica nhất quán và quản lý trạng thái replica.

Nếu một Mesh node đang online nhưng replica của repository chưa được repair và đánh dấu inconsistent, control plane không coi replica đó là bản sao đủ điều kiện phục vụ mọi giao dịch.

### 3.2. Mesh sidecar không đồng nghĩa với Mesh cluster

Từ Bitbucket 8.0, logic Git SCM được tách khỏi tiến trình Bitbucket chính thành một tiến trình sidecar chạy trong Mesh application. Sidecar phục vụ truy cập repository theo kiến trúc tiến trình tách biệt.

Cần phân biệt:

- **Remote Mesh nodes:** lưu trữ repository replicas, hỗ trợ replication và phân phối dữ liệu.
- **Mesh sidecar:** tiến trình cục bộ đi cùng Bitbucket application node để xử lý Git; nó không có vai trò replication/partition giống remote Mesh cluster.

Vì vậy, một hệ thống có sidecar hoạt động không có nghĩa repository đã được chuyển sang remote Mesh nodes. Ngược lại, lỗi sidecar startup có thể làm Bitbucket gặp lỗi Git operations ngay cả khi bạn chưa cấu hình remote Mesh.

## 4. Replication factor và write quorum

### 4.1. Replication factor mặc định

Bitbucket Mesh đặt replication factor mặc định là **3**. Điều đó có nghĩa repository data được duy trì trên ba Mesh nodes theo topology mà hệ thống quản lý.

Yêu cầu tối thiểu **3 Mesh nodes** là điều kiện để có replication factor tối thiểu và vẫn duy trì khả năng ghi khi một node bị mất.

Ví dụ với ba nodes:

```text
Repository R
   |
   +---- Replica R1 trên Mesh A
   |
   +---- Replica R2 trên Mesh B
   |
   +---- Replica R3 trên Mesh C
```

Các replica có thể phục vụ cả đọc và ghi. Việc có nhiều replica giúp hệ thống tiếp tục hoạt động khi một node gặp sự cố, với điều kiện vẫn còn đủ replica nhất quán để đáp ứng quorum.

### 4.2. Quy tắc quorum

Với replication factor là `n`, một giao dịch ghi cần quorum:

```text
Write quorum = floor(n / 2) + 1
```

Ví dụ:

| Replication factor | Replica nhất quán tối thiểu để ghi |
| ---: | ---: |
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |
| 6 | 4 |

Với replication factor 3, hệ thống cần ít nhất **2 replica nhất quán** để hoàn tất giao dịch ghi. Một replica bị offline hoặc inconsistent không được tính vào quorum.

Đọc có quy tắc khác: một replica sẵn sàng và nhất quán là đủ để phục vụ thao tác đọc.

### 4.3. Ví dụ tình huống lỗi

Giả sử repository R có ba replica:

| Mesh node | Trạng thái | Có tham gia write quorum? |
| --- | --- | --- |
| Mesh A | Online, consistent | Có |
| Mesh B | Online, consistent | Có |
| Mesh C | Offline | Không |

Hai replica nhất quán còn lại đủ quorum để tiếp tục ghi.

Nếu Mesh C trở lại nhưng chưa đồng bộ các cập nhật bị bỏ lỡ, node có thể online nhưng replica vẫn inconsistent. Mesh cần repair replica trước khi replica đó đủ điều kiện tham gia các giao dịch liên quan.

Nếu chỉ còn một replica nhất quán, hệ thống không đạt write quorum cho replication factor 3. Quản trị viên cần xử lý sự cố node, mạng hoặc consistency; không nên tùy tiện thay đổi quorum mode để ép giao dịch ghi thành công.

### 4.4. Quorum mode

Cấu hình mặc định của `replication.quorum-mode` là `majority`:

| Mode | Cách xử lý | Đánh đổi |
| --- | --- | --- |
| `majority` | Chỉ commit khi đa số replica đồng ý; replica không đồng ý nhưng giao dịch đã commit sẽ được đánh dấu inconsistent và lên lịch repair | Cân bằng consistency và availability |
| `unanimous` | Chỉ commit khi tất cả replica đồng ý | Consistency chặt hơn nhưng dễ rollback khi một replica gặp lỗi |
| `always` | Nếu leader chuẩn bị transaction thành công thì commit kể cả khi các replica khác bỏ phiếu không | Tăng khả năng ghi nhưng có thể làm replica inconsistent thường xuyên hơn |

Không thay đổi quorum mode chỉ vì có một node thường xuyên offline. Trước tiên phải tìm nguyên nhân phần cứng, disk, network, thời gian, cấu hình và repair backlog. Đây là thiết lập ảnh hưởng trực tiếp đến cách hệ thống xử lý dữ liệu phân tán; thay đổi cần được thử nghiệm và phê duyệt.

## 5. Lợi ích và giới hạn của Mesh

### 5.1. Hiệu năng

Mesh cải thiện đường đi của thao tác Git:

- Git process chạy gần local repository data.
- Giảm số lần I/O nhỏ phải đi qua NFS.
- Mesh nodes có thể bổ sung CPU, RAM, IOPS và network capacity.
- Các replica có thể phục vụ cả read và write.
- Cache pack cho clone có thể giảm chi phí tạo pack lặp lại.

Mesh đặc biệt hữu ích cho hệ thống có nhiều repository, repository lớn/hoạt động mạnh hoặc nhiều thao tác Git đồng thời.

### 5.2. Khả năng chịu lỗi

Trong mô hình NFS, shared filesystem có thể trở thành điểm lỗi tập trung. Mesh duy trì repository replicas trên các node độc lập. Nếu một node mất, các replica còn lại có thể tiếp tục phục vụ repository khi đủ quorum/consistency.

Khi node quay lại, Mesh có thể tự repair replica bị thiếu cập nhật và đưa nó trở lại trạng thái phục vụ.

### 5.3. Mở rộng theo chiều ngang

Mesh bổ sung năng lực storage và processing bằng cách thêm node. Mỗi replica có CPU, RAM và disk riêng, do đó có thể tăng cả năng lực xử lý Git và dung lượng.

Tuy nhiên, việc thêm node không đồng nghĩa mọi repository đã chuyển sang Mesh sẽ tự động được sao chép lên node mới. Atlassian khuyến nghị cấu hình toàn bộ Mesh nodes dự kiến trước khi migration; repository đã chuyển trước đó không được tự động replicate lên các node bổ sung sau này.

### 5.4. Đánh đổi

| Lợi ích | Chi phí/rủi ro đi kèm |
| --- | --- |
| Giảm I/O latency do NFS | Cần network tốc độ cao và độ trễ thấp giữa các node |
| Có nhiều replica | Dung lượng disk tăng theo replication factor |
| Tăng capacity bằng node mới | Cần tính lại phân bố repository và kế hoạch migration |
| Có thể chịu lỗi một node với RF=3 | Cần đủ quorum, replica consistency và repair capacity |
| Hỗ trợ nhiều availability zones | Topology và vận hành phức tạp hơn |
| Git processing gần storage | Thêm một loại ứng dụng cần cài, nâng cấp, backup, monitor và troubleshoot |

Mesh không phải giải pháp mặc định cho mọi Bitbucket instance. Một hệ thống nhỏ, workload thấp, NFS có hiệu năng tốt và không có yêu cầu cao về redundancy có thể chưa thu được lợi ích đủ lớn để bù chi phí vận hành.

## 6. Đánh giá khi nào nên dùng Mesh

### 6.1. Dấu hiệu nên đánh giá Mesh

- NFS có latency cao hoặc IOPS không đáp ứng workload Git.
- Người dùng thường gặp clone/fetch/push chậm dù application nodes còn tài nguyên.
- Repository có nhiều branch/tag và thao tác đọc refs thường xuyên.
- Có một số repository rất lớn hoặc có hoạt động Git dày đặc.
- Số lượng người dùng và CI jobs tăng nhanh.
- Yêu cầu HA đòi hỏi loại bỏ shared filesystem khỏi vai trò điểm lỗi đơn.
- Hạ tầng có thể cung cấp nhiều node độc lập, disk nhanh và network latency thấp.

### 6.2. Dấu hiệu chưa cần Mesh

- NFS hiện tại có latency thấp và không phải bottleneck.
- Hệ thống ít repository, ít hoạt động Git đồng thời.
- Đội vận hành chưa có khả năng quản lý thêm loại node/ứng dụng.
- Hạ tầng không đáp ứng network low latency giữa application nodes và Mesh nodes.
- Không đủ disk để lưu nhiều replica và phục vụ repair/rebalance.
- Không có backup/restore đã thử nghiệm cho từng Mesh node.
- Tăng độ phức tạp không đem lại cải thiện có thể đo lường.

### 6.3. Bảng đánh giá trước đầu tư

| Tiêu chí | Câu hỏi cần trả lời | Bằng chứng |
| --- | --- | --- |
| NFS latency | I/O wait và latency có phải nút thắt Git? | NFS metrics, application logs, Git request latency |
| Workload | Repository nào nóng, nhiều push/pull, nhiều refs? | Access logs, repository size, request count |
| Capacity | Disk sau replication còn đủ? | Tổng Git data, replication factor, growth rate |
| Network | RTT và throughput giữa app/Mesh nodes đạt yêu cầu? | Ping, network monitoring, packet loss |
| Availability | Có yêu cầu chịu lỗi node hoặc zone? | RTO/RPO, topology, failure-domain plan |
| Vận hành | Có người quản lý Mesh, backup, upgrade, repair? | Runbooks, on-call, monitoring |
| Chi phí | Tổng TCO của Mesh so với NFS hiện tại? | Hardware/cloud cost, license, staffing |
| Migration | Fork hierarchy, LFS và repository lớn đã được đánh giá? | Preview report, staging test |

**Không ra quyết định chỉ dựa trên số lượng repository.** Một repository lớn nhưng ít truy cập có thể không phải ưu tiên; một monorepo vừa phải nhưng có nhiều CI jobs và developer truy cập liên tục có thể trở thành repository nóng.

## 7. Dự toán capacity và tài nguyên

### 7.1. Dung lượng theo replication factor

Với replication factor 3, dung lượng repository data cần được lưu trên Mesh tăng xấp xỉ ba bản sao so với một bản repository store đơn.

Công thức ước lượng ban đầu:

```text
Replicated Git capacity ≈ total repository data × replication factor

Required disk capacity ≈ replicated Git capacity
                        + cache capacity
                        + temporary/export capacity
                        + operational headroom
```

Ví dụ giả định:

- Tổng Git repository data: 2 TB.
- Replication factor: 3.
- Tổng dữ liệu replica cần phân phối: khoảng 6 TB.

Đây là tổng dung lượng logical trên toàn Mesh cluster, không phải yêu cầu mỗi node có 6 TB. Dữ liệu được phân bố theo topology và partition. Dung lượng thực tế cần cộng thêm cache, temporary files, migration/export, repair và phần trống để hệ thống tiếp tục vận hành.

Không tính disk theo kiểu dùng 100% dung lượng đã mua. Node cần còn không gian để nhận dữ liệu khi rebalancing hoặc loại bỏ node khác.

### 7.2. CPU, RAM và I/O

Mesh nodes thực hiện Git operations và replication. Khi sizing, cần đo:

- CPU peak khi nhiều clone/fetch/push đồng thời.
- RAM và JVM heap/direct memory theo workload.
- Disk latency, IOPS, throughput và queue depth.
- Cache read performance.
- Network bandwidth, RTT và packet loss.
- Repair workload khi node trở lại sau outage.

Atlassian khuyến nghị provision Mesh nodes đủ CPU, memory và I/O cho peak workload, đồng thời sizing Mesh nodes tương tự Bitbucket application instance như một điểm xuất phát.

Đừng dùng một sizing template cố định cho mọi hệ thống. Repository count, Git object size, concurrent clone/push, CI traffic, cache hit rate và repository nóng có thể tạo ra workload rất khác nhau.

### 7.3. Repository nóng và replication factor

Mesh có một giới hạn quan trọng khi mở rộng: một Mesh node chỉ phục vụ repository mà nó có replica.

Ví dụ với 20 Mesh nodes và replication factor 3, một repository nóng chỉ có thể được phục vụ bởi ba node đang giữ replica của repository đó. 17 node còn lại không thể tự động xử lý request cho repository nóng này.

Có thể tăng replication factor để repository có nhiều bản sao hơn, nhưng storage requirement tăng tương ứng.

**Không tăng replication factor cho toàn hệ thống chỉ để xử lý một monorepo nóng.** Phải phân tích access logs, repository distribution và chi phí storage để chọn replication strategy phù hợp.

## 8. Yêu cầu hạ tầng và tương thích phiên bản

### 8.1. License và nền tảng

Theo hướng dẫn cài đặt Mesh:

- Phải có Bitbucket Data Center instance được cấp license hợp lệ và cập nhật.
- Không bắt buộc Bitbucket application phải chạy nhiều nodes mới dùng được Mesh, nhưng vẫn cần license Data Center.
- Bitbucket và Mesh có phiên bản độc lập nhưng phải tương thích theo compatibility matrix.
- Các Mesh nodes cần dùng cùng platform được hỗ trợ.
- Cần Git version được hỗ trợ; tài liệu cài đặt Data Center 10.5 nêu Git tối thiểu 2.31 cho Bitbucket và Mesh nodes.

Không cài Mesh distribution chỉ vì số phiên bản gần giống Bitbucket. Luôn tra ma trận tương thích theo đúng patch version.

### 8.2. Ví dụ compatibility matrix tại thời điểm tra cứu

Ma trận Atlassian được cập nhật ngày 08/12/2026 có các cặp ví dụ:

| Bitbucket Data Center | Mesh |
| --- | --- |
| 10.5.4 | 4.6.3 |
| 10.5.3 | 4.6.2 |
| 10.5.2 | 4.6.1 |
| 10.5.1 | 4.6.0 |
| 10.5.0 | 4.6.0 |
| 11.0.0 | 5.0.0 |

Bảng này minh họa rằng patch release của Bitbucket có thể yêu cầu Mesh patch release tương ứng. Nó không thay thế compatibility matrix mới nhất tại thời điểm triển khai.

### 8.3. Home directory và filesystem

Mỗi Mesh node phải có home directory riêng:

- Không dùng chung home directory giữa hai Mesh nodes.
- Không chia sẻ Mesh home với Bitbucket Data Center shared home.
- Installation directory và home directory phải tách biệt.
- Tài khoản chạy Mesh cần quyền đầy đủ trên các thư mục được cấu hình.
- Tránh đường dẫn cài đặt có dấu cách hoặc ký tự đặc biệt theo hướng dẫn cài đặt.

Không đặt repository data của nhiều Mesh nodes lên cùng một thư mục dùng chung như thể chúng là application nodes trong cluster. Mỗi Mesh node là một đơn vị storage/processing độc lập.

### 8.4. Network và đồng bộ thời gian

- Mesh nodes cần kết nối nhanh, độ trễ thấp với nhau.
- Application nodes cần kết nối ổn định tới Mesh nodes.
- Dùng NTP để đồng bộ đồng hồ trên các node.
- Kiểm tra firewall, DNS, route và packet loss.
- Kiểm tra gRPC connection từ Bitbucket tới Mesh.
- Dùng TLS/HTTPS cho giao tiếp Bitbucket–Mesh khi yêu cầu bảo mật của môi trường cần mã hóa đường truyền.

Một Mesh node đặt ở vùng mạng xa có thể làm tăng RTT và giảm lợi ích hiệu năng. Đừng bố trí node chỉ vì muốn có thêm một bản sao ở địa điểm khác mà chưa kiểm tra latency và điều kiện availability zones.

## 9. Thiết kế availability zones

### 9.1. Vì sao cần nhiều zones?

Ba Mesh nodes cùng nằm trong một phòng máy hoặc cùng một availability zone vẫn có thể cùng bị ảnh hưởng bởi:
- Mất nguồn điện.
- Hỏng hệ thống làm mát.
- Sự cố switch/router hoặc mạng nội bộ.
- Sự cố vật lý tại trung tâm dữ liệu.
- Sự cố của cloud availability zone.

Availability zones cho phép phân bố Mesh nodes qua nhiều failure domains. Khi một zone bị gián đoạn, các replica nằm ở zone khác có thể duy trì khả năng truy cập repository nếu vẫn đủ quorum.

### 9.2. Điều kiện triển khai

Theo tài liệu Bitbucket Mesh 10.5:

- RTT giữa Mesh nodes và các nodes chạy core Bitbucket application nên dưới **5 ms** để gán availability zones.
- Cần nhiều hơn số lượng tối thiểu ba Mesh nodes đăng ký với Bitbucket Data Center.
- Có thể dùng availability zones của AWS, Azure hoặc các zone on-premises do tổ chức thiết kế.
- Khi phân bố application nodes qua nhiều zones, phải cân nhắc độ trễ bổ sung giữa application, Mesh và database.

### 9.3. Các giới hạn khi cấu hình zone

| Quy tắc | Ý nghĩa vận hành |
| --- | --- |
| Gán zone khi đăng ký Mesh node | Phải lên kế hoạch tên zone và topology trước khi register |
| Không khai báo zone | Bitbucket coi node như nằm trong một zone riêng |
| Zone không tự phát hiện | Bitbucket không xác minh vị trí vật lý/cloud region; tên zone do quản trị viên khai báo |
| Đổi zone sau đăng ký | Không đổi trực tiếp; cần xóa node và đăng ký lại với zone mới |
| Rebalance khi thêm zone | Có background processing để phân phối repository data |
| Đang rebalance | Không thể thêm hoặc xóa Mesh node trong khoảng thời gian xử lý này |
| Node đầu tiên trong zone mới | Có thể nhận toàn bộ Git repository data để đảm bảo HA; phải có đủ disk |

Việc khai báo sai zone có thể khiến các replica cùng nằm trong một failure domain thực tế dù hệ thống nghĩ chúng đã được phân tán. Cần dùng tên zone phản ánh đúng hạ tầng, ví dụ `dc-a`, `dc-b` hoặc `aws-ap-southeast-1a`, và lưu sơ đồ vật lý trong tài liệu vận hành.

## 10. Cài đặt và đăng ký Mesh nodes

### 10.1. Chuẩn bị

Trước khi cài đặt:

1. Xác nhận license Bitbucket Data Center.
2. Kiểm tra Bitbucket/Mesh compatibility matrix.
3. Chuẩn bị tối thiểu ba máy/VM cho Mesh nodes.
4. Cấp CPU, RAM, disk và network phù hợp.
5. Chuẩn bị Git version và platform được hỗ trợ.
6. Đồng bộ thời gian bằng NTP.
7. Tạo installation directory và home directory riêng cho từng node.
8. Chuẩn bị DNS/hostname, firewall, certificate và gRPC access.
9. Xác nhận Bitbucket application nodes có thể kết nối tới Mesh nodes.

### 10.2. Cài Mesh trên từng node

Tải Mesh distribution tương thích từ Atlassian, giải nén vào installation directory và tạo home directory riêng.

Ví dụ cấu trúc:

```text
/opt/atlassian/mesh/
  install/
    bin/
    lib/
  home/
    config/
    log/
    repositories/
```

Đường dẫn trên chỉ là ví dụ. Thư mục thực tế phụ thuộc hệ điều hành, user chạy service và quy ước hạ tầng.

Cấu hình home directory bằng file `bin/set-mesh-home.sh` trong installation directory:

```bash
# Ví dụ trên Linux:
MESH_HOME=/var/atlassian/application-data/mesh-node-a
```

Đảm bảo mỗi node có một giá trị home riêng, ví dụ:
- Mesh A: `/var/atlassian/application-data/mesh-a`.
- Mesh B: `/var/atlassian/application-data/mesh-b`.
- Mesh C: `/var/atlassian/application-data/mesh-c`.

### 10.3. Cấu hình TLS cho gRPC

Mesh và Bitbucket giao tiếp qua gRPC. Nếu network không phải một vùng tin cậy hoàn toàn, cấu hình SSL/TLS cho Mesh.

Ví dụ cấu hình trong `mesh.properties`:

```properties
grpc.server.ssl.cert-chain-path=/var/atlassian/mesh/config/ssl/cert.pem
grpc.server.ssl.private-key-path=/var/atlassian/mesh/config/ssl/key.pem
```

Certificate cần được ký bởi CA đáng tin cậy và chứa đầy đủ certificate chain cần thiết. Giữ private key với quyền truy cập tối thiểu; không đưa key vào repository hoặc log.

Sau khi thay đổi `mesh.properties`, Mesh cần được restart để áp dụng cấu hình.

### 10.4. Khởi chạy Mesh

Trên từng node:

```bash
cd /opt/atlassian/mesh/install
bin/start-mesh.sh
```

Kiểm tra log khởi động, xác nhận Mesh application và gRPC server đã sẵn sàng. Ví dụ log có thể hiển thị gRPC server started và trạng thái Ready to serve.

Cổng gRPC mặc định thường được hiển thị là **7777** trong log cài đặt. Kiểm tra cấu hình thực tế của phiên bản và firewall thay vì giả định mọi môi trường dùng cùng port.

### 10.5. Đăng ký node trong Bitbucket

Trong Bitbucket Data Center:

1. Mở **Administration → Git → Bitbucket Mesh**.
2. Chọn **Add Mesh node**.
3. Nhập Node URL của Mesh node.
4. Nếu đã cấu hình TLS, dùng URL HTTPS.
5. Đặt Node name dễ nhận diện.
6. Nếu triển khai availability zones, gán đúng zone tại thời điểm đăng ký.
7. Lưu và xác nhận node xuất hiện trong danh sách quản trị.

Lặp lại cho ít nhất ba nodes. Khi đã có tối thiểu ba Mesh nodes, hệ thống mới cho phép bắt đầu migration repository.

### 10.6. Restart node theo quy trình

Để restart một Mesh node:

1. Disable node qua UI hoặc REST API.
2. Stop Mesh process.
3. Start Mesh process.
4. Enable node lại trong Bitbucket.

Không kill process hoặc restart nhiều Mesh nodes cùng lúc khi chưa đánh giá quorum, replica state và ảnh hưởng của các repository đang được phục vụ.

## 11. Lập kế hoạch migration repository

### 11.1. Các điều kiện phải kiểm tra

Trước migration:

- Đã đăng ký tối thiểu ba Mesh nodes.
- Đã cấu hình toàn bộ Mesh nodes dự kiến sử dụng trước khi migration.
- Đã kiểm tra disk space và temporary export capacity.
- Đã thử migration trên staging.
- Đã kiểm tra fork hierarchy và repository owners.
- Đã kiểm tra Git LFS objects và shared home.
- Đã chuẩn bị backup, monitoring và escalation plan.

**Lưu ý quan trọng về Git LFS:** migration sang Mesh chuyển Git repository data; Git LFS objects không được chuyển sang Mesh theo tài liệu Atlassian hiện hành. LFS objects tiếp tục nằm trên shared home của Bitbucket ngay cả sau khi repository Git được migrate. Do đó shared home vẫn cần được duy trì và backup.

### 11.2. Fork hierarchy được chuyển cùng nhau

Nếu repository có fork, chọn một repository trong fork hierarchy sẽ chuyển toàn bộ hierarchy, bao gồm origin và personal forks liên quan.

Nếu một fork trong hierarchy migration thất bại, migration của toàn hierarchy cũng thất bại.

Vì vậy phải preview phạm vi migration và kiểm tra cả:
- Repository gốc.
- Các forks theo project.
- Personal forks.
- Repository có owner khác.
- Repository đang được dùng bởi CI hoặc automation.

### 11.3. Dung lượng trong thời gian migration

Atlassian lưu ý disk space cần trong giai đoạn export xấp xỉ dung lượng Git data đang được export. Hãy dành thêm dung lượng cho temporary files, cache và hoạt động vận hành.

Migration duration không thể dự đoán chính xác chỉ từ repository size. Nó phụ thuộc data set, workload và traffic. Atlassian có ví dụ thử nghiệm 10 GB mất khoảng 10–15 phút, nhưng thời gian thực tế có thể khác đáng kể.

Nên:
- Thử trên staging.
- Chuyển repository nhỏ/ít hoạt động trước.
- Chuyển theo batch.
- Chờ garbage collection ổn định sau từng batch.
- Theo dõi disk usage trong lúc migration và sau khi hoàn thành.

### 11.4. Migration không có thao tác rollback trực tiếp

Sau khi repository đã migrate sang Mesh, Bitbucket không cung cấp thao tác thông thường để chuyển ngược lại shared filesystem. Nếu migration nhầm và cần đảo ngược, phải liên hệ Atlassian Support.

Vì vậy phải đánh giá trước, thử nghiệm trên staging, kiểm tra preview và có kế hoạch ứng phó trước khi migrate production.

## 12. Thực hiện và theo dõi migration

### 12.1. Qua giao diện quản trị

Sau khi có ít nhất ba Mesh nodes:

1. Mở **System Settings → Git → Bitbucket Mesh**.
2. Chọn **Migrate repositories**.
3. Xem danh sách repository có trạng thái READY.
4. Chọn project/repository cần migrate.
5. Chọn **Migrate**.
6. Theo dõi tiến trình trên trang Repository migrations.
7. Kiểm tra Mesh nodes chứa repository trong **Repository Settings → Repository details** sau khi hoàn thành.

Trạng thái migration:

| Trạng thái | Ý nghĩa |
| --- | --- |
| QUEUED | Đã xếp hàng chờ migration |
| MIGRATING | Đang chuyển repository |
| FAILED | Migration thất bại |
| COMPLETE | Repository đã migrate thành công |

### 12.2. Preview migration qua REST API

Có thể preview danh sách repository sẽ được migrate trước khi chạy job.

Endpoint:

```http
POST /rest/api/latest/migration/mesh/preview
Content-Type: application/json
```

Ví dụ body:

```json
{
  "projectIds": [101, 102],
  "repositoryIds": [501, 502]
}
```

Preview trả về các repository thuộc phạm vi yêu cầu, có tính đến fork hierarchy.

Không sử dụng project/repository IDs giả trong production. Hãy lấy IDs từ API hoặc giao diện quản trị của chính hệ thống.

### 12.3. Bắt đầu migration qua REST API

Endpoint:

```http
POST /rest/api/latest/migration/mesh
Content-Type: application/json
```

Body dùng cùng cấu trúc projectIds/repositoryIds như preview. Response chứa job ID để theo dõi tiến trình.

Truy vấn trạng thái job:

```http
GET /rest/api/latest/migration/mesh/<jobId>/summary
```

Hủy job:

```http
POST /rest/api/latest/migration/mesh/<jobId>/cancel
```

Dùng tài khoản quản trị được cấp quyền phù hợp, lưu credential bằng cơ chế an toàn như `.netrc` theo hướng dẫn Atlassian. Không hard-code password hoặc token vào script, shell history hay file cấu hình không bảo vệ.

### 12.4. Hủy migration có giới hạn

Cancel chỉ dừng migration của các repository chưa hoàn tất. Những fork hierarchy đã được migrate hoàn toàn vẫn nằm trên Mesh và không tự động quay về shared home.

Vì vậy Cancel không phải rollback. Trước khi bấm Cancel, phải biết repository nào đã COMPLETE và repository nào còn QUEUED/MIGRATING.

## 13. Kiểm tra sau migration

Sau mỗi batch, xác minh:

- Repository được đánh dấu COMPLETE.
- Repository details hiển thị Mesh nodes chứa replica.
- Developer có thể clone/fetch/push theo quyền bình thường.
- Branches, tags và commit history vẫn truy cập được.
- Pull requests và code review tiếp tục hoạt động.
- Pipeline và webhook không bị gián đoạn.
- Fork hierarchy được chuyển đầy đủ.
- Git LFS objects vẫn tải được từ shared home.
- Disk usage trên shared home và Mesh nodes nằm trong dự kiến.
- Replica state nhất quán; repair backlog không tăng bất thường.
- Clone/push/fetch latency đạt mục tiêu đã đặt.

Chạy thử một số thao tác đọc/ghi có kiểm soát trên repository lab hoặc repository canary. Không dùng một lần clone thành công làm bằng chứng duy nhất rằng toàn bộ Mesh topology đã sẵn sàng.

### 13.1. Bật tạo repository mới trên Mesh

Trong Mesh administration, có tùy chọn **Create new repositories on Mesh**.

- Khi bật, repository mới được tạo trên Mesh.
- Khi tắt, repository mới được tạo trong shared home.

Đội vận hành cần quyết định rõ thời điểm bật setting, dựa trên capacity và trạng thái ổn định của Mesh cluster.

## 14. Quản lý vòng đời Mesh nodes

### 14.1. Thêm node

Trước khi thêm:
- Kiểm tra version compatibility.
- Provision CPU/RAM/disk/network.
- Tạo installation/home directories riêng.
- Cấu hình NTP và TLS.
- Xác định availability zone.
- Kiểm tra dung lượng của các node hiện tại.

Nếu repository đã migrate trước khi node mới được thêm, đừng giả định repository sẽ tự động được replicate lên node mới. Hãy đánh giá topology và kế hoạch phân bố lại dữ liệu theo tài liệu phiên bản đang chạy.

### 14.2. Loại bỏ node

Theo hướng dẫn Mesh 10.5, chỉ có thể remove Mesh node khi cluster có **nhiều hơn ba nodes**.

Trước khi remove:
1. Nếu thay thế node, hãy add node mới trước.
2. Đảm bảo các Mesh nodes còn lại có đủ disk để nhận dữ liệu từ node sẽ loại bỏ.
3. Mở Administration → Git → Bitbucket Mesh.
4. Chọn node cần xóa và chọn Delete.
5. Theo dõi trạng thái deleting cho tới khi dữ liệu đã được chuyển sang các nodes còn lại.

Không tắt hoặc xóa thư mục home của node trước khi Bitbucket hoàn thành quá trình chuyển dữ liệu.

### 14.3. Thay node bị lỗi

Quy trình khái quát:

1. Xác định node lỗi và danh sách repository replicas bị ảnh hưởng.
2. Kiểm tra số replica nhất quán còn lại và quorum.
3. Đánh giá disk/network của các nodes còn hoạt động.
4. Provision node thay thế với phiên bản tương thích.
5. Đăng ký node mới và cấu hình zone phù hợp.
6. Thực hiện chuyển dữ liệu/repair theo trạng thái do Mesh quản lý.
7. Xác minh replica consistency và capacity.
8. Chỉ loại bỏ node cũ sau khi dữ liệu đã được phân phối an toàn.

Nếu node lỗi khiến mất quorum hoặc nhiều replica inconsistent, liên hệ Atlassian Support thay vì tự sao chép thư mục repository giữa các nodes bằng lệnh filesystem.

## 15. Giám sát hiệu năng và tính nhất quán

### 15.1. Nhóm metrics quan trọng

Atlassian hỗ trợ xuất Mesh metrics sang các hệ thống như Datadog, Dynatrace, InfluxDB, JMX, New Relic, SignalFX và StatsD.

Những nhóm metrics nên theo dõi:

| Nhóm | Metrics | Ý nghĩa |
| --- | --- | --- |
| gRPC calls | Failed, Running, Successful, Total | Lỗi và số RPC đang hoạt động |
| Mesh nodes | InconsistentCount, OfflineCount, TotalCount, UnavailableCount | Trạng thái node và replica |
| Partition migration | FailedMigrations, InProgressMigrations, LongRunningMigrations | Tiến trình chuyển dữ liệu |
| Repair duration | CompareReflogs, CompareRefs, FetchObjects, Total | Thời gian sửa replica |
| Repair calls | Failed, Running, Successful, Total | Tình trạng repair operations |
| Tickets | Available, Used, Total | Mức tải và giới hạn đồng thời |

### 15.2. Ticket và back pressure

Mesh sử dụng ticket để hạn chế số hoạt động đồng thời, giúp tránh quá tải CPU/RAM:

- **Hosting tickets:** giới hạn số push/pull/clone đang xử lý.
- **Mirror hosting tickets:** giới hạn hoạt động SCM phục vụ mirrors.
- **Command tickets:** giới hạn các lệnh như `git diff`, `git blame` và `git rev-list`.
- **Ref advertisement tickets:** giới hạn số thao tác quảng bá refs đồng thời.

Khi ticket gần hết, request có thể phải chờ. Nếu ticket bị sử dụng liên tục và queue tăng, hãy xem xét CPU, memory, disk I/O, request patterns và số operation đồng thời trước khi tăng giới hạn.

### 15.3. Bật performance monitoring

Trong `mesh.properties`, bật exporter phù hợp với backend giám sát đang sử dụng. Ví dụ cấu hình JMX:

```properties
management.jmx.metrics.export.enabled=true
metrics.tags.application=Mesh
metrics.tags.environment=production
```

Tên property exporter có thể khác theo backend và phiên bản; đối chiếu Mesh configuration properties của đúng version. Sau khi chỉnh cấu hình, restart Mesh theo quy trình.

Không đưa API keys, passwords hoặc tokens của hệ thống monitoring vào tài liệu công khai hay repository mã nguồn. Sử dụng secret manager hoặc cơ chế bảo vệ cấu hình của tổ chức.

### 15.4. Ngưỡng cảnh báo nội bộ đề xuất

Các mức dưới đây là ví dụ vận hành do tổ chức đặt, không phải giá trị cảnh báo mặc định của Atlassian:

| Tín hiệu | Cảnh báo nội bộ gợi ý | Hành động |
| --- | --- | --- |
| Mesh node offline | Bất kỳ node nào offline ngoài maintenance | Xác định ảnh hưởng replica/quorum |
| Inconsistent replicas | Count lớn hơn 0 kéo dài | Theo dõi repair, disk/network và lỗi gRPC |
| Failed repair | Có lỗi liên tiếp | Thu thập log, đánh giá source replica và Support |
| Failed migrations | Có repository migration FAILED | Kiểm tra fork hierarchy, disk và logs |
| Long-running migrations | Vượt thời gian dự kiến của batch | Điều tra tải, I/O, GC và network |
| Hosting tickets | Used gần Total liên tục | Kiểm tra request concurrency và tài nguyên |
| Disk free | Dưới headroom nội bộ | Ngăn migration/rebalance mới, mở rộng storage |
| gRPC failed | Tăng bất thường so baseline | Kiểm tra DNS, TLS, firewall và network |

Cần theo dõi trend thay vì chỉ nhìn một lần scrape. Một node có thể online nhưng đang host inconsistent replicas; dashboard cần thể hiện cả node availability và replica consistency.

## 16. Backup, restore và disaster recovery

### 16.1. Mesh không thay thế backup

Replication giúp duy trì khả năng hoạt động khi node gặp sự cố, nhưng không thay thế backup.

Ví dụ:
- Lỗi logic hoặc thao tác xóa nhầm có thể được replicate.
- Hỏng dữ liệu có thể ảnh hưởng nhiều replica nếu không có cơ chế phục hồi phù hợp.
- Sự cố toàn vùng có thể ảnh hưởng nhiều nodes cùng lúc.
- Mất database có thể khiến thông tin PR, comments, users và permissions không đồng bộ với repository state.

Do đó vẫn phải có backup và disaster recovery plan riêng.

### 16.2. Ba nguồn dữ liệu phải backup nhất quán

Với Bitbucket Data Center dùng Mesh, backup cần bao gồm:

1. **Bitbucket home/shared home:** repository data chưa chuyển, logs, plugins, configuration và các thành phần của instance.
2. **Mỗi Mesh node home directory:** repository data và Mesh logs của node đó.
3. **Database:** PRs, comments, users, groups, permissions và metadata.

Ngoài ra, bảo vệ các file mã hóa/cấu hình quan trọng trong shared home:
- `shared/keys`.
- `shared/secured`.
- `shared/secrets-config.yaml`.

Các snapshot phải nhất quán về thời điểm. Nếu database và filesystem được chụp ở các thời điểm lệch nhau, có thể phát sinh trạng thái không đồng bộ giữa repository và PR.

### 16.3. Chính sách backup thực tế

Atlassian khuyến nghị xem xét:
- Backup ít nhất hàng ngày.
- Lưu backup tối thiểu một tháng.
- Lưu một bản ở vị trí offsite.
- Thử restore định kỳ trong staging.
- Đặt RPO/RTO theo nhu cầu nghiệp vụ.
- Kiểm tra backup database, Bitbucket home và từng Mesh node home.

Đây là mốc khuyến nghị chung. Tổ chức có yêu cầu RPO/RTO nghiêm ngặt hơn phải thiết kế tần suất snapshot và replication phù hợp.

### 16.4. Integrity checks sau restore

Bitbucket Data Center có thể chạy integrity checks để tìm và xử lý mismatch giữa database và Bitbucket home, ví dụ PR đã merge giữa hai thời điểm snapshot.

Tuy nhiên integrity checks không thay thế kiểm tra nội bộ Git repository. Nếu nghi repository object bị hỏng, cần đánh giá riêng và có thể sử dụng `git fsck` theo hướng dẫn Atlassian.

Với Mesh, phải kiểm tra replica consistency sau restore và làm theo runbook đúng version. Không giả định việc restore các thư mục home tự động chứng minh mọi replica đều nhất quán.

### 16.5. Disaster recovery nhiều vùng

Nếu dùng standby Data Center instance:
- Database cần được replicate theo yêu cầu RPO.
- Shared home cần được đồng bộ nhất quán.
- Mỗi Mesh node cần có standby home tương ứng.
- Cần công nghệ filesystem replication hỗ trợ atomic snapshots.
- Khi failover, xác nhận standby Mesh nodes không nhận thêm updates từ primary trước khi promote.
- Cập nhật Mesh node URLs/availability zones trong cấu hình standby theo runbook.
- Sau khi khởi động standby, theo dõi Bitbucket logs, failed pushes và replica consistency.

Mesh availability zones trong một cluster và disaster recovery sang một Data Center instance khác là hai thiết kế riêng. Không coi multi-AZ tự động thay thế cold standby hoặc backup.

## 17. Nâng cấp Bitbucket và Mesh

Bitbucket Data Center và Mesh có vòng đời phiên bản liên quan chặt chẽ. Mỗi bản Bitbucket phải đi cùng Mesh version tương thích.

Trước upgrade:

1. Tra compatibility matrix đúng patch release.
2. Kiểm tra release notes và known issues.
3. Kiểm tra trạng thái node, replica consistency, repair và migration.
4. Xác nhận backup/restore đã thử nghiệm.
5. Thử upgrade trên staging với topology tương tự production.
6. Chuẩn bị maintenance window và thứ tự nâng cấp theo hướng dẫn của version đó.
7. Sau upgrade, xác minh Mesh nodes, sidecar, gRPC, Git operations và metrics.

Không tự ý nâng Mesh nodes trước hoặc sau Bitbucket application theo một thứ tự suy đoán. Hãy tuân thủ upgrade guide của cặp phiên bản đang triển khai.

## 18. Troubleshooting các sự cố thường gặp

| Biểu hiện | Nguyên nhân có thể | Việc cần kiểm tra |
| --- | --- | --- |
| Repository không migrate được | Chưa đủ 3 nodes, thiếu disk hoặc fork hierarchy có lỗi | Migration preview, node status, disk và job summary |
| Migration chạy lâu | Repository lớn, workload cao, filesystem GC hoặc network | Migration metrics, disk I/O, traffic và batch size |
| Push thất bại khi một node offline | Không đủ write quorum | Số replica consistent còn lại |
| Node online nhưng replica không phục vụ ghi | Replica inconsistent | Repair operations, failed repair và source replica |
| Clone/fetch chậm | Disk latency, CPU, cache miss, ticket pressure | Hosting tickets, cache, I/O, gRPC |
| Node không kết nối được Bitbucket | DNS, firewall, TLS certificate hoặc gRPC URL sai | Node URL, port, certificate chain, network route |
| Mesh startup thất bại | Git version không được hỗ trợ, process bị kill hoặc home permissions | Mesh startup logs, supported platforms và quyền thư mục |
| Bitbucket báo “Sidecar failed to start” | Mesh sidecar không khởi động | `BITBUCKET_HOME/mesh/log/atlassian-mesh.log` |
| Remove node không hoàn tất | Dữ liệu đang được chuyển sang nodes còn lại | Disk capacity, deleting state và rebalance |
| Không thấy repository trên node mới | Node được thêm sau migration | Kế hoạch phân phối/replication topology |
| LFS file không nằm trên Mesh | LFS objects vẫn được giữ trong shared home | Shared home storage và LFS service |
| Backup restore có mismatch | Snapshot database và filesystem không nhất quán | Snapshot timestamps và integrity checks |
| Repository object corrupt | Lỗi nội bộ Git object | `git fsck`, backup và Atlassian Support |
| Availability zone mất node | Replica tập trung trong cùng failure domain hoặc không đủ quorum | Zone assignment, replica placement và RTT |
| Ticket exhaustion | Quá nhiều hosting/SCM command đồng thời | Used/Available/Total, concurrency và capacity |

### 18.1. Điều tra sidecar startup

Nếu Bitbucket application khởi động với lỗi **Sidecar failed to start**, xem log:

```text
$BITBUCKET_HOME/mesh/log/atlassian-mesh.log
```

Một số nguyên nhân thường gặp:
- Git version không được hỗ trợ.
- Sidecar process bị kill trước khi Bitbucket hoàn tất startup.
- Home directory hoặc quyền truy cập không đúng.
- Tài nguyên JVM không đủ.

Không chỉ restart Bitbucket nhiều lần mà không đọc log. Nếu root cause không rõ, thu thập logs và liên hệ Atlassian Support.

## 19. Quy trình ra quyết định Mesh cho một tổ chức

### 19.1. Ví dụ workload

Giả sử một tổ chức có:
- 2 TB Git repository data.
- 3 application nodes.
- 1 NFS shared filesystem.
- 2.000 developer accounts.
- Nhiều CI workers clone/fetch cùng lúc.
- Một repository monorepo được nhiều nhóm truy cập.
- NFS latency tăng rõ rệt trong giờ cao điểm.

Mesh có thể giúp giảm độ trễ I/O, phân phối storage và cải thiện khả năng chịu lỗi. Tuy nhiên monorepo nóng cần được đánh giá riêng vì với replication factor 3 chỉ ba Mesh nodes có replica của repository đó phục vụ requests.

### 19.2. Phương án thiết kế tham khảo

Giả định tổ chức triển khai tối thiểu ba Mesh nodes:

| Thành phần | Thiết kế giả định |
| --- | --- |
| Bitbucket application | Ba application nodes sau load balancer |
| Mesh nodes | Ba nodes ban đầu |
| Replication factor | 3 |
| Repository data | 2 TB |
| Tổng dung lượng replica ước tính | Khoảng 6 TB trước cache/temp/headroom |
| Network | LAN tốc độ cao, RTT thấp |
| Availability zones | Phân bố theo failure domain và điều kiện RTT |
| Monitoring | gRPC, nodes, migrations, repairs, tickets |
| Backup | Shared home, database, từng Mesh home |

Nếu cần ba availability zones, cần nhiều hơn ba Mesh nodes theo điều kiện tài liệu Atlassian và phải xác nhận RTT dưới 5 ms giữa Mesh nodes với application nodes. Thiết kế thực tế phải tính đến việc zone mới đầu tiên có thể nhận toàn bộ Git data để đảm bảo HA.

### 19.3. Tiêu chí nghiệm thu

Không đánh giá Mesh chỉ bằng việc node có trạng thái Online. Cần có tiêu chí định lượng:

| Nhóm | Tiêu chí nghiệm thu |
| --- | --- |
| Performance | Clone/fetch/push latency giảm hoặc đạt SLO đã thống nhất |
| Capacity | Disk headroom còn đủ khi migration, repair và rebalance |
| Resilience | Mô phỏng mất một node vẫn giữ khả năng ghi với RF=3 |
| Consistency | Replica inconsistent được phát hiện và repair thành công |
| Migration | Các repository/fork hierarchy dự kiến có trạng thái COMPLETE |
| LFS | LFS vẫn hoạt động trên shared home |
| Security | gRPC TLS, certificate và firewall được xác minh |
| Monitoring | Dashboard cảnh báo node, repair, migration và ticket saturation |
| Backup | Restore thử nghiệm có cả Mesh home, shared home và database |
| Operations | Runbook restart/add/remove/upgrade/incident được phê duyệt |

## 20. Bài thực hành: đánh giá Mesh cho hệ thống Bitbucket Data Center

### 20.1. Bối cảnh lab

Một doanh nghiệp giả định đang chạy Bitbucket Data Center với shared NFS. Nhóm vận hành ghi nhận clone chậm trong giờ cao điểm, một repository monorepo có nhiều refs và NFS server là điểm lỗi tập trung.

Số liệu giả định:

| Thuộc tính | Giá trị |
| --- | ---: |
| Tổng Git repository data | 1,5 TB |
| Application nodes | 3 |
| Mesh nodes dự kiến | 3 |
| Replication factor | 3 |
| LFS data trên shared home | 300 GB |
| Network RTT app–Mesh | 2 ms |
| NFS latency giờ cao điểm | 1,2 ms |
| Số repository | 1.200 |

### 20.2. Phần A — Tính capacity

Tính tổng Git data sau replication:

```text
1,5 TB × 3 = 4,5 TB
```

Đây là tổng dữ liệu replica cần phân phối trên toàn Mesh cluster, chưa tính cache, temporary files, export, repair và operational headroom.

LFS data 300 GB vẫn nằm trên shared home theo tài liệu migration. Vì vậy không được cộng 300 GB LFS vào Mesh capacity rồi cho rằng shared home có thể bị xóa.

Hãy lập bảng disk capacity từng node và phần trống còn lại để bảo đảm có thể remove/replace node.

### 20.3. Phần B — Kiểm tra quorum

Với replication factor 3:
- Một replica offline, hai replica consistent còn lại: có thể ghi.
- Một replica online nhưng inconsistent, hai replica còn lại consistent: replica inconsistent không được tính quorum.
- Chỉ còn một replica consistent: không đạt write quorum.

Giải thích cách hệ thống xử lý khi node quay lại và vì sao cần monitor repair metrics.

### 20.4. Phần C — Thiết kế availability zones

Với RTT 2 ms, lab đạt điều kiện RTT dưới 5 ms nêu trong tài liệu.

Hãy thiết kế:
- Ba Mesh nodes ở các failure domains độc lập.
- Application nodes có kết nối latency thấp tới Mesh.
- Zone names phản ánh vị trí hạ tầng thật.
- Disk capacity cho node đầu tiên ở mỗi zone mới.
- Kế hoạch rebalance khi thêm zone và quy tắc không add/remove node trong lúc rebalance.

### 20.5. Phần D — Lập migration plan

Viết kế hoạch theo thứ tự:

1. Kiểm tra license, version compatibility và Git version.
2. Cài Mesh trên staging.
3. Đăng ký ba nodes.
4. Preview repository IDs và fork hierarchies.
5. Chuyển repository nhỏ/ít hoạt động trước.
6. Theo dõi QUEUED/MIGRATING/COMPLETE/FAILED.
7. Chờ GC ổn định.
8. Kiểm tra LFS trên shared home.
9. Chuyển batch tiếp theo.
10. Nghiệm thu clone/fetch/push, PR và pipeline.

### 20.6. Phần E — Bài kiểm tra sự cố

Giả lập một Mesh node offline và một replica không nhất quán. Hãy trả lời:

- Repository nào bị ảnh hưởng?
- Các replica còn lại có đủ quorum không?
- Node online nhưng inconsistent có được tính vào quorum không?
- Metrics nào cần theo dõi?
- Khi nào nên repair, restart hoặc gọi Support?
- Làm thế nào xác minh repository data vẫn an toàn?

Không thực hiện thao tác xóa node hoặc can thiệp trực tiếp repository data trên production trong bài thực hành.

### 20.7. Biên bản đánh giá

```text
Bitbucket Data Center version: [version]
Compatible Mesh version: [version]
License: [valid / needs review]

Current storage:
  Git data: [TB]
  Git LFS data: [GB]
  Shared home capacity: [value]
  NFS latency/IOPS: [metrics]

Mesh topology:
  Node count: [count]
  Replication factor: [value]
  Availability zones: [zones]
  Application-to-Mesh RTT: [ms]
  Mesh-to-Mesh RTT: [ms]

Capacity:
  Replicated Git data: [value]
  Cache/temp/export: [value]
  Operational headroom: [value]
  Per-node capacity: [value]

Migration:
  Preview scope: [repositories/fork hierarchies]
  Batch plan: [small to large]
  LFS handling: [shared home]
  Status: [QUEUED/MIGRATING/FAILED/COMPLETE]

Operations:
  Monitoring backend: [name]
  Backup scope: [database/shared home/each Mesh home]
  Restore test: [date/result]
  RTO/RPO: [target]
  On-call owner: [role]

Decision:
  [adopt / pilot / defer]
  Evidence: [performance, HA, capacity]
  Risks: [list]
  Next review: [date]
```

## 21. Câu hỏi tự kiểm tra

1. Bitbucket Mesh là gì và giải quyết vấn đề nào trong Bitbucket Data Center?
2. Vì sao NFS latency có thể ảnh hưởng mạnh đến thao tác Git?
3. Mesh node khác application node như thế nào?
4. Control plane có trách nhiệm gì?
5. Mesh sidecar có phải remote replicated Mesh node không?
6. Replication factor mặc định là bao nhiêu?
7. Vì sao cần ít nhất ba Mesh nodes?
8. Với RF=3, write quorum cần bao nhiêu replica nhất quán?
9. Replica online nhưng inconsistent có được tính vào quorum không?
10. Đọc cần bao nhiêu replica nhất quán?
11. `majority`, `unanimous` và `always` khác nhau ra sao?
12. Vì sao thêm Mesh nodes không tự động tăng khả năng phục vụ một repository nóng?
13. Khi nào Mesh có thể không đáng đầu tư?
14. Vì sao Mesh cần nhiều storage hơn shared filesystem đơn?
15. Tại sao phải kiểm tra compatibility matrix theo patch version?
16. Vì sao mỗi Mesh node cần home directory riêng?
17. Git LFS objects được xử lý thế nào trong migration?
18. Khi migration một repository có forks, phạm vi chuyển đổi gồm những gì?
19. Vì sao cần preview và staging trước migration production?
20. Hủy migration có chuyển repository đã COMPLETE về shared home không?
21. Điều kiện RTT cho availability zones theo tài liệu là bao nhiêu?
22. Vì sao zone assignment cần được quyết định lúc register node?
23. Tại sao không được xóa node trước khi dữ liệu chuyển xong?
24. Những metrics nào giúp phát hiện replica inconsistent và repair backlog?
25. Vì sao ticket saturation có thể làm request chờ hoặc bị từ chối?
26. Backup Mesh cần bao gồm những nguồn dữ liệu nào?
27. Integrity checks có thay thế `git fsck` không?
28. Vì sao multi-AZ không thay thế backup và disaster recovery?
29. Những gì cần kiểm tra sau khi upgrade Bitbucket/Mesh?
30. Tiêu chí nào chứng minh Mesh mang lại giá trị thực tế cho hệ thống?

## 22. Checklist hoàn thành

- [ ] Tôi giải thích được Mesh và vai trò của các Mesh nodes.
- [ ] Tôi phân biệt control plane, replica, partition và sidecar.
- [ ] Tôi hiểu ưu/nhược điểm của NFS-based storage và Mesh.
- [ ] Tôi hiểu replication factor 3, minimum 3 nodes và write quorum.
- [ ] Tôi biết replica inconsistent không được tính vào quorum.
- [ ] Tôi đánh giá được repository nóng và trade-off khi tăng replication factor.
- [ ] Tôi tính được dung lượng Git data theo replication factor.
- [ ] Tôi biết Git LFS objects vẫn nằm trên shared home sau migration.
- [ ] Tôi kiểm tra license, Git/platform và compatibility matrix.
- [ ] Tôi biết mỗi Mesh node cần home riêng, NTP và network low latency.
- [ ] Tôi biết cấu hình gRPC TLS và kiểm tra Node URL.
- [ ] Tôi biết đăng ký tối thiểu ba Mesh nodes.
- [ ] Tôi hiểu availability zones, RTT dưới 5 ms và điều kiện nhiều hơn ba nodes.
- [ ] Tôi biết migration preview, fork hierarchy và batch migration.
- [ ] Tôi hiểu cancel migration không phải rollback.
- [ ] Tôi biết remove node cần nhiều hơn ba nodes và đủ disk cho data redistribution.
- [ ] Tôi theo dõi gRPC, replica, repair, migration và ticket metrics.
- [ ] Tôi có backup nhất quán cho database, shared home và từng Mesh home.
- [ ] Tôi có kế hoạch restore test, RTO/RPO và disaster recovery.
- [ ] Tôi có runbook troubleshooting và tiêu chí nghiệm thu sau migration.

**Kết luận:** Bitbucket Mesh giúp Bitbucket Data Center phân phối Git storage và Git processing trên nhiều nodes, giảm độ trễ I/O và tăng khả năng chịu lỗi. Giá trị của Mesh phụ thuộc vào workload thực tế, topology, replication factor, network, disk capacity và năng lực vận hành. Một triển khai tốt phải tính được quorum, phân bố repository nóng, giữ LFS trên shared home, migration theo batch, monitor replica repairs và backup từng Mesh node cùng database. Hãy quyết định dựa trên số đo hiệu năng và bài kiểm tra lỗi trong staging; không chỉ dựa vào việc có thêm nodes.

## Tài liệu tham khảo chính thức

- [Bitbucket Mesh — Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/bitbucket-mesh-1822591860.html)
- [Bitbucket Mesh whitepaper — Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/bitbucket-mesh-whitepaper-1791788448.html)
- [Set up and configure Mesh nodes — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/set-up-and-configure-mesh-nodes-1904481512.html)
- [Migrate repositories to Bitbucket Mesh — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/migrate-repositories-to-bitbucket-mesh-1904481526.html)
- [Bitbucket Mesh availability zones — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/bitbucket-mesh-availability-zones-1904481514.html)
- [Mesh configuration properties — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/mesh-configuration-properties-1904481531.html)
- [Enable performance monitoring for Bitbucket Mesh — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/enable-performance-monitoring-for-bitbucket-mesh-1904481530.html)
- [Bitbucket Mesh compatibility matrix — Atlassian Documentation](https://confluence.atlassian.com/bitbucketserver/bitbucket-mesh-compatibility-matrix-1127254859.html)
- [Bitbucket Data Center requirements — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/bitbucket-data-center-requirements-1904481863.html)
- [Supported platforms — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/supported-platforms-1904481785.html)
- [Data recovery and backups — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html)
- [Bitbucket DIY Backup — Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver/bitbucket-diy-backup-776640056.html)
- [Running integrity checks in Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserverm0930/running-integrity-checks-in-bitbucket-data-center-1431541867.html)
- [Disaster recovery guide for Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver100/disaster-recovery-guide-for-bitbucket-data-center-1680279545.html)
- [Troubleshoot sidecar startup — Bitbucket Data Center 10.0](https://confluence.atlassian.com/bitbucketserver100/troubleshoot-sidecar-startup-1680279205.html)
