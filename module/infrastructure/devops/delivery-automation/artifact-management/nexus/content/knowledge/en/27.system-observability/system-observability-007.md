# Theo dõi tác vụ dọn dữ liệu, sao lưu và bảo trì

## 1. Mục tiêu quan sát vận hành

Sonatype Nexus Repository là một thành phần quan trọng trong chuỗi build và phát hành. Khi Nexus không phục vụ được dependency, publish artifact hoặc truy xuất metadata, nhiều pipeline có thể cùng thất bại. Các tác vụ cleanup, compact, backup và repair còn có thể tiêu thụ I/O, tạm hạn chế ghi hoặc tác động đến khả năng truy cập repository.

Vận hành ổn định cần quan sát đồng thời ba mặt:

1. **Dịch vụ và request:** Nexus có truy cập được không, request có tăng độ trễ hoặc lỗi không, consumer nào bị ảnh hưởng?
2. **Tác vụ nền:** cleanup, compact, backup, repair có chạy đúng lịch, hoàn thành và không xung đột không?
3. **Khả năng khôi phục:** database, blob store, cấu hình và node identity có được backup nhất quán; bản backup có thể restore không?

Chỉ thấy trang UI mở được không chứng minh Nexus khỏe. Tương tự, task có trạng thái Completed không chứng minh mọi dữ liệu đã được bảo vệ hoặc dung lượng đã được thu hồi. Cần kết hợp request log, application log, task log, metrics, storage metrics và restore test.

Bài học thuộc chương **Quan sát hệ thống**, trong module vận hành Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build và phát hành. Trọng tâm là xây dựng dashboard và cảnh báo cho tác vụ dọn dữ liệu, backup và bảo trì; theo dõi lịch chạy; xác minh backup; và điều phối maintenance window an toàn.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Theo dõi trạng thái task, lịch chạy, kết quả và thời gian thực thi.
2. Phân biệt nexus.log, request.log và task-specific logs.
3. Thu thập Metrics API và chọn endpoint theo phiên bản Nexus.
4. Xây dashboard/alert cho cleanup, compact, backup, dung lượng và request health.
5. Xác minh database, blob store, node ID và configuration được backup đồng bộ.
6. Thiết kế restore drill cùng RPO/RTO.
7. Xử lý task thất bại, task bị trễ, storage pressure và inconsistency sau restore.
8. Lập runbook bảo trì có kiểm tra trước/sau và escalation rõ ràng.

> **Phạm vi:** Nexus Repository 3 self-hosted. Tên task, metric, API path, UI và quyền yêu cầu thay đổi theo phiên bản/edition. Kiểm tra OpenAPI, tài liệu đúng release và cấu hình thực tế. Không chạy cleanup/compact/repair trên production chỉ để thử dashboard.

## 2. Mô hình quan sát tổng thể

~~~mermaid
flowchart TD
    USERS["Maven / npm / Docker / API clients"] --> NEXUS["Nexus Repository"]
    NEXUS --> REQ["request.log"]
    NEXUS --> APP["nexus.log"]
    NEXUS --> MET["Metrics API"]
    TASKS["Cleanup / Compact / Backup / Repair tasks"] --> TASKLOG["Task logs"]
    TASKS --> APP
    TASKS --> DB["Database"]
    TASKS --> BLOBS["Blob stores"]
    REQ --> COLLECT["Log and metrics collector"]
    APP --> COLLECT
    TASKLOG --> COLLECT
    MET --> COLLECT
    DB --> BACKUP["Database backup"]
    BLOBS --> BACKUP
    CONFIG["Configuration + node ID"] --> BACKUP
    COLLECT --> DASH["Dashboards"]
    COLLECT --> ALERT["Alerts / incident routing"]
    BACKUP --> DRILL["Restore verification / DR drill"]
    DASH --> OPS["Operations team"]
    ALERT --> OPS
    DRILL --> OPS
~~~

Một hệ thống quan sát tối thiểu nên có:
- Health check của ứng dụng và kiểm tra request qua repository URL.
- Request rate, status code, bytes, latency và phân bố theo client/user-agent nếu có.
- CPU, heap, garbage collection, thread pool, disk, network và database health.
- Blob store count/size/quota và cloud provider metrics.
- Task run status, duration, last success, next run và log.
- Backup freshness, backup job result, storage integrity và restore drill result.

Có thể tách dashboard service health, storage, background tasks và backup/DR; dùng cùng timestamp và instance/node labels để liên kết điều tra.

## 3. Theo dõi Tasks trong Nexus

Nexus cung cấp bảng Tasks trong khu vực quản trị để xem và điều phối maintenance tasks. Người có quyền phù hợp, gồm privilege nx-tasks, có thể truy cập cấu hình task theo tài liệu hiện hành.

Các cột chính trong Tasks table:

| Trường | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| Name | Tên do operator đặt để nhận diện task | Task thuộc repository/blob store nào? |
| Type | Loại task | Đây là cleanup, compact, backup hay repair? |
| Status | Disabled, waiting, running hoặc tiến độ hiện tại | Task có bị treo hoặc chạy quá lâu không? |
| Schedule | Lịch chạy | Có nằm trong maintenance window không? |
| Next run | Thời điểm chạy kế tiếp | Task có bị trễ lịch? |
| Last run | Thời điểm chạy gần nhất | Có chạy theo tần suất dự kiến? |
| Last result | Kết quả lần chạy gần nhất | Có lỗi hoặc chỉ hoàn tất một phần? |

### 3.1. Tạo inventory task

Với mỗi task cần theo dõi, ghi:
- Task name và task type.
- Nexus instance/node.
- Repository/blob store scope.
- Enabled/disabled.
- Schedule và timezone của máy chủ.
- Next run.
- Last run/last result.
- Owner và runbook liên quan.
- Mức độ ảnh hưởng nếu task thất bại hoặc chạy trễ.

Ví dụ inventory:

| Task | Scope | Tần suất ví dụ | Owner | Kiểm tra sau chạy |
|---|---|---|---|---|
| Cleanup repositories using associated policies | Repository có cleanup policy | Hằng ngày hoặc theo retention | Repository operations | Số component soft-delete, log |
| Cleanup unused asset blobs | Các format/repository liên quan | Theo lịch task hệ thống | Repository operations | Orphan asset xử lý |
| Compact blob store | Blob store cụ thể | Theo dung lượng/maintenance window | Storage operations | Used size/count và log |
| Backup H2 Database | H2 database | Theo RPO | Platform operations | Backup file và restore test |
| Database export/backup | Database theo deployment | Theo RPO | DBA/platform | Backup completion và DB validation |
| Docker cleanup tasks | Docker repositories | Theo retention | Container platform | Pull test theo tag/digest |

Tần suất trên là ví dụ lập kế hoạch, không phải mặc định Nexus. Tần suất thật phải xuất phát từ RPO, tốc độ phát sinh artifact, dung lượng và yêu cầu retention.

### 3.2. Theo dõi lịch chạy

Dùng schedule, next run và last run để phát hiện task bị disable ngoài dự kiến, next run nằm ngoài cửa sổ thống nhất, task không chạy dù lịch đã tới, task chạy chồng hoặc bị trễ do lần trước chưa hoàn tất, nhiều task nặng tập trung cùng thời điểm và task owner không còn phụ trách.

Lịch task trong Nexus sử dụng Quartz cron expression. Ví dụ tài liệu Tasks:
- 10:15 mỗi ngày: 0 15 10 * * ?
- 10:15 từ thứ Hai đến thứ Sáu: 0 15 10 ? * MON-FRI
- 00:30 mỗi ngày: 0 30 0 * * ?

Xác nhận timezone của host và ý nghĩa lịch trên đúng instance. Không giả định cron expression của Quartz giống hoàn toàn cron Linux năm trường.

### 3.3. Cảnh báo task trễ và thất bại

Cảnh báo nên có:
- Task expected schedule.
- Last successful run.
- Current status.
- Runtime so với baseline.
- Last result và log location.
- Scope repository/blob store.
- Người nhận và runbook.

Ví dụ quy tắc:
- Task backup quá hạn so với RPO: cảnh báo mức cao.
- Cleanup/compact thất bại liên tiếp: cảnh báo storage operations.
- Task đang Running lâu hơn baseline: cảnh báo cần kiểm tra, không tự động kill.
- Task bị Disabled mà không có change record: cảnh báo cấu hình.
- Repair task bắt đầu ngoài incident/change window: cảnh báo khẩn cấp.

Đặt ngưỡng theo baseline thực tế và loại task. Không dùng cùng timeout cho compact store 10 GB và store nhiều TB.

## 4. Task logs và application logs

Task logs cung cấp chi tiết riêng cho từng lần chạy; nexus.log ghi thông tin toàn ứng dụng và một số tiến độ task. request.log ghi inbound HTTP request.

| Log | Nội dung | Dùng khi |
|---|---|---|
| nexus.log | Startup/shutdown, hoạt động ứng dụng, warning/error, một số tiến độ task | Kiểm tra lỗi chung, JVM, database, task lifecycle |
| request.log | HTTP request, client IP, user ID, user-agent, status, bytes, response time | Phân tích lỗi và latency của consumer |
| Task-specific logs | Output riêng từng task run | Xem scope, số item, lỗi và tiến độ tác vụ |
| audit.log | Sự kiện audit theo cấu hình logger | Truy vết thay đổi/hoạt động liên quan security |
| Cloud/storage audit logs | API request, denied operation, lifecycle/GC theo provider | Phân tích S3/Azure permission và storage deletion |

### 4.1. Vị trí và retention

Tài liệu Sonatype đặt log trong:

~~~text
$data-dir/log/
$data-dir/log/tasks/
~~~

Task log được lưu riêng cho từng lần chạy và tài liệu Tasks hiện hành nêu retention khoảng 30 ngày. File task log được đặt tên theo task type và thời điểm bắt đầu. Output task cũng có thể xuất hiện trong nexus.log; tác vụ dài có thể ghi tiến độ định kỳ vào nexus.log.

request.log và nexus.log thường được rotate/compress theo ngày. Tích hợp log collector nên thu thập trước khi log local bị rotate hoặc hết retention. Nếu cần audit lâu hơn, chuyển log sang hệ thống lưu trữ tập trung theo chính sách.

### 4.2. Đọc request.log

Các trường có giá trị:
- Timestamp.
- Client IP.
- Authenticated user ID.
- User-Agent.
- Response status.
- Bytes sent.
- Total response time.

Có thể dùng log để tìm tỷ lệ 401/403/404/5xx, request chậm theo repository path, client retry quá nhiều, download bytes tăng giảm bất thường, một user/runner tạo nhiều request lỗi và thời gian phục vụ artifact tăng sau maintenance.

Không ghi token, Authorization header hay secret vào log. Khi chia sẻ log cho vendor hoặc ticket, redact user/IP nếu dữ liệu đó nhạy cảm theo policy tổ chức.

### 4.3. Logging level

Nexus dùng Logback. Mức log thường gặp:
- ERROR: sự cố làm chức năng không hoạt động.
- WARN: tình huống bất thường có thể ảnh hưởng vận hành.
- INFO: thông tin hoạt động thông thường.
- DEBUG/TRACE: rất chi tiết, dùng điều tra có mục tiêu.

Không để ROOT logger ở DEBUG/TRACE lâu dài khi chưa đánh giá dung lượng log và độ nhạy dữ liệu. Tài liệu Sonatype lưu ý audit events được ghi ở INFO; nếu ROOT logger đặt cao hơn INFO (ví dụ WARN/ERROR), audit event có thể không được ghi vào audit.log.

Khi tăng log level:
1. Ghi rõ logger cần tăng và vấn đề đang điều tra.
2. Đặt thời hạn điều tra.
3. Theo dõi log volume và disk.
4. Thu thập đủ evidence.
5. Trả logger về mức bình thường.
6. Ghi change/incident record.

### 4.4. Log Viewer và HA

Ở deployment không phải HA, Log Viewer trong Settings → Logs cho phép xem và tải log; quyền truy cập được giới hạn theo quyền quản trị Sonatype quy định. Trong deployment HA, Log Viewer không khả dụng theo tài liệu hiện hành; log nằm riêng trên từng node. Khi đó cần thu thập từ tất cả node và gắn nhãn node ID/hostname để không bỏ sót lỗi chỉ xảy ra trên một node.

## 5. Metrics API và dashboard

Nexus cung cấp metrics endpoint trả JSON để quan sát metric của instance. Tài liệu Sonatype công bố thay đổi endpoint ở Nexus Repository 3.81.0:

| Phiên bản | Metrics endpoint |
|---|---|
| Nexus 3.81.0 trở lên | /service/rest/metrics/data |
| Trước Nexus 3.81.0 | /service/metrics/data |

Metrics endpoint yêu cầu authentication và privilege nexus:metrics:read. Không cấp nx-admin chỉ để scraper lấy metrics. Tạo service identity read-only dành riêng cho monitoring.

Ví dụ truy vấn (điều chỉnh endpoint theo version):

~~~bash
curl --fail --silent --show-error \
  --user "$NEXUS_METRICS_USER:$NEXUS_METRICS_TOKEN" \
  "https://nexus.example.com/service/rest/metrics/data"
~~~

Với Nexus cũ hơn 3.81, thay path bằng endpoint cũ. Tên metric và schema có thể thay đổi; hãy đọc JSON trả về của đúng instance và tài liệu Service Metrics Data API trước khi viết parser.

### 5.1. Thu thập metrics

Một collector có thể:
1. Gọi endpoint theo chu kỳ có kiểm soát.
2. Xác thực bằng identity có nexus:metrics:read.
3. Kiểm tra HTTP status và JSON validity.
4. Gắn nhãn instance/node/version.
5. Lưu timestamp của lần scrape.
6. Xuất metric sang Prometheus-compatible monitoring hoặc hệ thống observability của tổ chức.
7. Cảnh báo khi scrape thất bại liên tục hoặc metric biến mất.

Không giả định mọi field trong telemetry JSON là metric time-series phù hợp; có thể có các giá trị cấu hình hoặc snapshot. Giữ nguyên source timestamp và schema khi xử lý.

### 5.2. Dashboard service health

| Nhóm | Chỉ số / tín hiệu | Cách dùng |
|---|---|---|
| Availability | Health/status endpoint, successful probe | Phát hiện Nexus không phục vụ |
| Request | Request count, status class, response time | Theo dõi lỗi và latency |
| Throughput | Bytes in/out, request rate | Nhận biết tải và consumer behavior |
| JVM | Heap usage, GC pause, process memory | Phát hiện pressure/memory issue |
| Threads | Thread pool/worker utilization nếu có metric | Tìm nghẽn request/task |
| Database | Connectivity, latency, connection errors | Phát hiện metadata service bottleneck |
| Blob store | Blob count, used size, available/quota | Dự báo storage capacity |
| Background tasks | Task status, duration, last result | Phát hiện maintenance chưa chạy |
| Backup | Last successful backup, age, restore test | Kiểm soát RPO và DR readiness |

Không phải mọi chỉ số đều được cung cấp trong Metrics API. Kết hợp Nexus metrics, request/task logs, JVM monitoring và hạ tầng (OS/cloud/database) để có dashboard đầy đủ.

### 5.3. Dashboard task operations

Nên có một bảng riêng:
- Task name/type.
- Instance/node.
- Scope.
- Enabled.
- Next run.
- Last run.
- Last result.
- Runtime.
- Last successful run.
- Link tới task log.
- Ticket/change window nếu task maintenance.

Với mỗi task, hiển thị đường xu hướng runtime theo ngày/tuần. Nếu compact đột nhiên lâu gấp nhiều lần baseline, cần xem blob count, storage latency, concurrent workload và cloud throttling trước khi tăng lịch hoặc tăng concurrency.

### 5.4. Dashboard storage

Theo dõi Blob Count, Used Size, Available Space, Soft Quota, filesystem percentage/inode usage, S3 object count/bytes/request errors/replication status, Azure capacity/soft-deleted/versioned data/GC progress và growth rate/projected days until capacity threshold.

Soft quota trong Nexus là cảnh báo, không nhất thiết chặn read/write. Cảnh báo quota phải đi kèm capacity plan và hành động mở rộng storage trước khi đầy.

## 6. Alert design: cảnh báo có hành động

Một alert tốt phải chỉ rõ metric/log, phạm vi và bước xử lý. Tránh alert chỉ ghi “Nexus unhealthy”.

| Alert | Điều kiện minh họa | Mức ưu tiên | Hành động đầu tiên |
|---|---|---|---|
| Nexus unavailable | Health probe thất bại liên tục | Critical | Kiểm tra process, ingress, database và blob store |
| Request error spike | 5xx tăng bất thường so baseline | High | Đối chiếu nexus.log, request.log và dependency |
| Repository access denied spike | 401/403 tăng ở một repository | Medium/High | Kiểm tra credential, role và client config |
| Slow artifact download | p95/p99 vượt baseline | High | Kiểm tra request path, blob storage, network và JVM |
| Blob store low capacity | Free space dưới ngưỡng vận hành | High | Mở rộng storage, đánh giá cleanup/compact an toàn |
| Task failure | Last result Failed | High tùy task | Mở task log và runbook tương ứng |
| Task overdue | Không có successful run trong khoảng RPO/maintenance policy | High | Kiểm tra enabled/schedule/previous execution |
| Backup overdue | Backup age vượt RPO | Critical | Kiểm tra database/blob backup pipeline và cảnh báo owner |
| Backup verification failed | Checksum/restore test thất bại | Critical | Coi backup chưa usable; dừng thay đổi rủi ro và điều tra |
| Database/storage mismatch | Repair warning hoặc missing blob | Critical | Dừng cleanup/compact; bảo toàn evidence và escalation |
| Log disk pressure | $data-dir hoặc log filesystem gần đầy | High | Điều chỉnh log forwarding/rotation và mở rộng disk |

### 6.1. Không đặt ngưỡng tùy tiện

Các phần trăm như 70%, 85% hoặc 95% có thể dùng làm điểm khởi đầu trong tổ chức, nhưng phải xét growth rate, thời gian mua/mở rộng storage, kích thước artifact đỉnh, backup staging space, cleanup/compact duration và mức sử dụng theo mùa/release train.

Một ngưỡng 90% có thể quá muộn với volume tăng nhanh; 70% có thể gây nhiều cảnh báo không cần thiết với storage tăng chậm và có auto-expand. Đo baseline rồi đặt warning/critical theo lead time.

### 6.2. Chống alert fatigue

- Gộp nhiều task failure cùng một maintenance window thành một incident.
- Dùng inhibition: nếu Nexus unavailable, không gửi hàng loạt alert từ request scrape.
- Phân biệt warning, page và ticket.
- Chỉ page ngoài giờ cho sự cố ảnh hưởng consumer hoặc nguy cơ mất dữ liệu.
- Gắn owner/runbook vào alert.
- Tự resolve khi metric trở về ổn định nhưng vẫn lưu lịch sử.

## 7. Theo dõi cleanup, unused assets và compact

Cleanup và compact là chu trình liên quan nhưng kết quả khác nhau. Cleanup policy đánh dấu component soft-deleted; cleanup unused asset blobs xử lý asset mồ côi; compact/backend garbage collection mới hoàn tất thu hồi dung lượng vật lý tùy storage.

### 7.1. Chuỗi quan sát

Theo dõi lần lượt:
1. Cleanup policy task bắt đầu và hoàn tất.
2. Số component được chọn/đánh dấu.
3. Cleanup unused asset blobs chạy và kết quả.
4. Compact task chạy cho đúng blob store.
5. Dung lượng filesystem/object storage thay đổi.
6. Repository vẫn phục vụ artifact còn được giữ.

Không kết luận cleanup lỗi chỉ vì used size chưa giảm ngay; xem backend và cơ chế hard-delete. Với S3/Azure, provider-side retention/versioning/GC có thể làm thời điểm giảm storage chậm hơn.

### 7.2. Task log cần đọc

Mỗi lần chạy, ghi task name/type và ID, repository/blob store scope, start/end time và duration, status/result, số item xử lý nếu log cung cấp, warning/error, bytes/count trước/sau và provider request/error nếu là object storage.

Task log có retention hữu hạn. Export log và metrics quan trọng sang hệ thống tập trung trong maintenance window; đừng chờ tới lúc có incident mới tìm log cũ.

### 7.3. Compact chạy lâu

Khi compact kéo dài:
- So runtime với lịch sử và blob count.
- Kiểm tra disk I/O, latency, CPU và network.
- Kiểm tra provider throttling/request errors.
- Xác nhận không có migration, repair hoặc task xung đột.
- Kiểm tra task còn tiến triển hay không trong nexus.log.
- Không chạy thêm một compact task trùng scope khi task hiện tại còn hoạt động.
- Không kill process hoặc xóa blob thủ công khi chưa có runbook/support direction.

## 8. Theo dõi backup và tính nhất quán dữ liệu

Nexus lưu metadata/configuration trong database và binary content trong blob store. Database chứa tham chiếu tới blob; backup chỉ database hoặc chỉ blob store không tạo thành một backup đầy đủ.

Sonatype khuyến nghị lập lịch backup database và repository data ở thời điểm gần nhau để giảm chênh lệch trạng thái khi restore. Backup plan cần xem cả database, blob stores, application/configuration data cần thiết, node ID và secrets/certificate/configuration bên ngoài theo runbook của tổ chức.

### 8.1. Backup blob store

Với File blob store, backup directory chứa blobs. Vị trí phổ biến nằm dưới $data-dir/blobs, nhưng có thể cấu hình riêng. Nếu backup blob store riêng, tránh backup trùng thư mục khi backup data directory.

Với object storage:
- Dùng backup/replication capabilities được cloud provider hỗ trợ.
- Với S3 replication, tài liệu Sonatype nêu cả bucket nguồn và đích phải bật versioning.
- Kiểm tra IAM, encryption, retention và khả năng restore object.
- Không tự xóa object/prefix bằng lifecycle policy ngoài hướng dẫn đã xác minh.

### 8.2. Backup database

**PostgreSQL-backed deployment**
- Dùng công cụ backup native của PostgreSQL hoặc khả năng backup của infrastructure provider.
- Đồng bộ thời điểm database snapshot/export với blob store snapshot.
- Kiểm tra backup exit status, WAL/point-in-time recovery nếu kiến trúc yêu cầu.
- Thực hiện restore test trên môi trường riêng.

**H2-backed deployment**
- Có task Admin - Backup H2 Database.
- Task xuất backup database vào vị trí cấu hình.
- Trong lúc task chạy, quyền ghi database tạm bị suspend; lên lịch off-hours.
- Sonatype vẫn khuyến nghị định kỳ có offline backup khi Nexus đã dừng, theo quy trình phù hợp.
- Backup H2 task không tự backup blob store.

Không áp dụng task H2 cho deployment PostgreSQL. Xác định database backend trước khi xây dashboard backup.

### 8.3. Node ID và application/data directories

Node ID cần được bảo vệ cùng backup. Tài liệu Sonatype đặt file node ID tại:

~~~text
$data-dir/keystores/node/
~~~

Khi restore hoặc chuyển server, khôi phục đúng file node ID vào đúng path trước khi start Nexus theo hướng dẫn tương ứng. Nếu thiếu node ID, blob storage metrics và một số report như Firewall report có thể không hoạt động đúng sau restore/move.

Application directory ($install-dir) chứa ứng dụng, Java libraries và configuration files; data directory ($data-dir) chứa repositories, components và data được quản lý. Xác định chính xác data/install paths trong deployment, không giả định luôn dùng default path.

### 8.4. Backup matrix

| Thành phần | File store | S3 | Azure | Ghi chú |
|---|---|---|---|---|
| Database | Backup DB | Backup DB | Backup DB | Đồng bộ thời điểm với storage |
| Blob content | Backup directory | Backup/replication bucket | Provider backup/versioning theo thiết kế | Xác minh khả năng restore |
| Node ID | Backup keystores/node | Như nhau | Như nhau | Khôi phục đúng location |
| Application/config | Backup cần thiết | Backup cần thiết | Backup cần thiết | Lưu version và configuration |
| Certificates/secrets | Theo secret manager | Theo secret manager | Theo secret manager | Không ghi plaintext vào ticket |
| Restore validation | File checksum + smoke test | Object restore test | Provider restore test | Drill định kỳ |

## 9. Backup freshness, RPO và RTO

Hai mục tiêu cần được xác định trước:
- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa tổ chức chấp nhận mất, thể hiện khoảng thời gian giữa điểm khôi phục và thời điểm sự cố.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ tới mức đáp ứng nghiệp vụ.

Ví dụ:
- RPO 4 giờ: tổ chức cần có điểm backup nhất quán không cũ hơn mức 4 giờ theo thiết kế.
- RTO 2 giờ: runbook, compute, database và blob restore phải hoàn thành trong thời gian mục tiêu đó.

Các con số trên chỉ là ví dụ. Không chọn RPO/RTO dựa trên tốc độ cron; phải đo thời gian backup, restore database, restore blobs, khởi động Nexus, kiểm tra consistency và smoke test.

### 9.1. Backup dashboard

| Chỉ số | Ý nghĩa |
|---|---|
| Last successful DB backup | Điểm backup database mới nhất |
| Last successful blob backup | Điểm backup repository data mới nhất |
| Backup timestamp delta | Độ lệch thời điểm DB và blob backup |
| Backup age | Thời gian từ backup thành công gần nhất tới hiện tại |
| Backup bytes/objects | Quy mô dữ liệu đã bảo vệ |
| Backup job duration | Thời gian hoàn thành |
| Checksum/validation result | Bản backup có vượt kiểm tra integrity |
| Restore drill date/result | Lần kiểm thử restore thành công gần nhất |
| RPO compliance | Backup age và consistency có đáp ứng RPO |
| RTO measured | Thời gian restore thực tế gần nhất |

Một backup job xanh không chứng minh dữ liệu restore được. Dashboard phải có restore drill result và ngày kiểm thử.

## 10. Restore drill và kiểm tra consistency

Restore test nên chạy trong môi trường tách biệt, theo đúng hướng dẫn phiên bản và database backend. Không restore đè vào production để kiểm tra.

### 10.1. Trình tự chung

1. Chọn backup database và blob store ở cùng điểm thời gian hoặc gần nhất theo chiến lược nhất quán được hỗ trợ.
2. Chuẩn bị Nexus version/JDK và cấu hình tương thích.
3. Khôi phục database theo quy trình tương ứng (PostgreSQL/H2).
4. Khôi phục blob store.
5. Khôi phục configuration và node ID.
6. Start Nexus trên mạng cô lập, tránh vô tình gửi request/notification tới hệ thống production.
7. Kiểm tra startup, repository state và log.
8. Kiểm tra component/asset và tải một tập artifact đại diện.
9. Kiểm tra metrics/blob count và consistency.
10. Ghi thời gian từng bước và so với RTO.

### 10.2. Data repair sau restore lệch thời điểm

Nếu database và blob store backup được tạo tại các thời điểm khác nhau, metadata có thể tham chiếu blob không tồn tại hoặc blob có thể tồn tại nhưng database thiếu row tương ứng.

Tài liệu Sonatype ghi từ Nexus Repository 3.84.0, task UI được đổi tên:
- Verify and Repair Data Consistency → Repair - Data Repair Plan.
- Execute Plan Data Repair → Repair - Execute Data Repair Plan.

Hai task này thay thế task cũ Reconcile Component Database From Blob Store cho các recovery scenario được tài liệu nêu. Chúng so sánh database row, blob metadata và binary để lập/thi hành kế hoạch repair.

**Không chạy data repair như routine scheduled task.** Đây là thao tác phục hồi dữ liệu. Dùng khi restore/recovery hoặc inconsistency được xác nhận, theo runbook và hướng dẫn Sonatype Support. Trước khi execute plan, review scope, backup hiện trạng và hiểu tác động.

### 10.3. Kết quả restore drill

Ghi backup IDs/timestamps, database backend và Nexus version, node ID restored, blob store restored, startup result, repository/component count, sample download checksums, repair plan/result nếu dùng, total restore time, RPO/RTO actual, findings và owner.

Nếu restore drill thất bại, backup chưa được xem là đạt. Mở incident/engineering task để sửa backup pipeline trước khi tuyên bố DR-ready.

## 11. Maintenance window và runbook

Maintenance window cần có phạm vi, owner, người phê duyệt, thời gian, điều kiện bắt đầu và điều kiện dừng. Tách cleanup/compact khỏi backup, migration và repair nếu chúng tác động cùng storage/database.

### 11.1. Trước maintenance

- Xác định Nexus version, edition, database, blob store và node.
- Xem task đang Running/Waiting/Disabled.
- Xác nhận không có task migration/repair xung đột.
- Kiểm tra dung lượng database, blob store, log filesystem.
- Xác nhận backup mới nhất và tình trạng restore test.
- Preview cleanup policy nếu có xóa dữ liệu.
- Đọc advisory/known issue của version.
- Thông báo consumer nếu có read-only/maintenance impact.
- Chuẩn bị dashboard/log view và escalation contact.

### 11.2. Trong maintenance

- Theo dõi task status và runtime.
- Theo dõi nexus.log, task log và request.log.
- Quan sát CPU, heap, DB connections, I/O và network.
- Không chạy task trùng scope khi lần trước còn Running.
- Dừng chuỗi task kế tiếp nếu prerequisite thất bại.
- Ghi timestamp và hành động của operator.
- Nếu có dấu hiệu missing blob/database inconsistency, dừng cleanup/compact và bảo toàn evidence.

### 11.3. Sau maintenance

- Kiểm tra task result/log.
- Kiểm tra blob count/used size/free space.
- Kiểm tra repository health và sample artifact download.
- Kiểm tra request error rate/latency trở về baseline.
- Kiểm tra task schedule/next run vẫn đúng.
- Xác nhận backup nếu maintenance có thay đổi storage/database.
- Cập nhật record và xử lý cảnh báo còn tồn tại.

### 11.4. Ma trận go/no-go

| Điều kiện | Go | No-go |
|---|---|---|
| Backup | Có backup phù hợp, đã xác minh | Backup quá hạn/không đọc được |
| Storage | Đủ free space và backend healthy | Storage gần đầy hoặc lỗi provider |
| Tasks | Không có task xung đột | Migration/repair/backup đang chạy cùng scope |
| Cleanup scope | Preview được owner duyệt | Chọn nhầm repository hoặc RC/release hold |
| Service | Error/latency trong ngưỡng | Đang có incident ảnh hưởng consumer |
| Restore readiness | Runbook/owner/escalation rõ | Không có phương án khôi phục |
| Advisory | Đã kiểm tra known issue | Instance nằm trong phạm vi bug chưa xử lý |

## 12. Troubleshooting

| Triệu chứng | Khả năng | Hành động |
|---|---|---|
| Task không chạy đúng lịch | Disabled, cron sai, task trước còn chạy hoặc scheduler issue | Kiểm tra status, schedule, next run và nexus.log |
| Task Completed nhưng không có log | Log đã rotate/hết retention hoặc task chỉ log nexus.log | Kiểm tra $data-dir/log/tasks và nexus.log |
| Backup DB xanh nhưng restore lỗi | Blob store backup lệch thời điểm/thiếu file/node ID | Kiểm tra backup matrix và đồng bộ timestamp |
| H2 backup làm pipeline publish chậm | Database writes tạm suspend khi backup | Đặt task off-hours và theo dõi request latency |
| Metrics API trả 401/403 | Credential/permission sai | Dùng service identity có nexus:metrics:read |
| Metrics API 404 sau upgrade | Dùng endpoint cũ | Kiểm tra version; 3.81+ dùng /service/rest/metrics/data |
| Dashboard không có metric | JSON schema/collector parser thay đổi hoặc scrape lỗi | Kiểm tra raw payload và version-specific API |
| request.log tăng 5xx | Nexus, DB, blob store hoặc upstream dependency có lỗi | Correlate timestamp với nexus.log và infrastructure metrics |
| Task compact chạy lâu | Blob count lớn, I/O chậm, provider throttle hoặc task xung đột | Xem progress/log/storage metrics, không chạy chồng |
| Backup và blob size lệch nhiều | Backup DB/blob không cùng thời điểm hoặc copy thiếu | Xác minh consistency và restore drill |
| Restore có blob thiếu | DB và blob store state không khớp | Dừng cleanup, bảo toàn backup, dùng Repair plan theo runbook |
| Log filesystem đầy | Debug kéo dài, collector không thu gom, rotation sai | Hạ log level, xử lý log retention và mở rộng disk |
| HA node báo lỗi riêng lẻ | Log không tập trung hoặc một node có network/storage issue | Thu thập log từng node và so metric/node labels |

### 12.1. Metrics scrape thất bại

- Xác nhận endpoint theo version.
- Kiểm tra DNS/TLS/network.
- Kiểm tra authentication và privilege.
- Lưu response status/body đã redact.
- Kiểm tra rate/frequency không quá cao.
- Không tăng quyền service identity lên admin để khắc phục.

### 12.2. Backup có vẻ thành công nhưng không đủ dữ liệu

Kiểm tra database backup, blob store backup và node ID có được tạo ở đúng thời điểm không. Backup database không chứa blob content. Backup task H2 không thay thế blob backup. Nếu object storage dùng replication, kiểm tra cả bucket versioning và destination policy. Chạy restore drill trên bản copy.

## 13. Lab: xây dashboard và maintenance runbook

### Điều kiện

- Nexus staging hoặc instance lab.
- Quyền xem Tasks, Logs, Blob Stores và Metrics API.
- Service identity monitoring có quyền tối thiểu.
- Log collector/metrics system hoặc spreadsheet để ghi nhận.
- Backup target riêng và môi trường restore test nếu có.

### Bước 1 — Inventory tasks

Liệt kê cleanup, unused asset blob, compact, backup và Docker tasks. Ghi type, scope, enabled, schedule, next run, last run, last result và owner.

### Bước 2 — Thu thập logs

Lấy một khoảng thời gian gồm nexus.log, request.log, task-specific logs và audit.log nếu cần điều tra change. Đánh dấu một task run cụ thể và correlate timestamp với request latency/error. Xác định log rotation/retention.

### Bước 3 — Thu thập Metrics API

Chọn endpoint theo Nexus version. Dùng monitoring identity, xác minh privilege và lưu payload mẫu đã loại bỏ thông tin nhạy cảm. Ghi metric name/type/value và schema/version.

### Bước 4 — Thiết kế dashboard

Tạo các bảng:
- Service availability/request health.
- Request rate/status/latency/bytes.
- Task schedule/status/runtime.
- Blob store capacity and growth.
- Backup freshness/consistency/restore drill.
- Maintenance events and incidents.

### Bước 5 — Xây alert

Tạo một alert task overdue và một alert backup overdue trong môi trường monitoring/lab. Kiểm tra alert có owner, runbook và scope. Tránh gửi notification tới nhóm production nếu đang thử nghiệm.

### Bước 6 — Backup/restore drill

Trong môi trường tách biệt, thực hiện backup DB + blob + node ID theo backend. Restore bản copy, kiểm tra startup và download artifact. Ghi RPO/RTO thực tế và điểm sai khác.

### Bước 7 — Maintenance rehearsal

Mô phỏng một maintenance window: preview cleanup, xác nhận backup, chạy task phù hợp trên lab, theo dõi log/metrics, kiểm tra sample download và ghi nhận kết quả. Không dùng task repair để tạo lỗi giả trên production.

### Mẫu biên bản

| Trường | Giá trị |
|---|---|
| Nexus version/edition | |
| Database backend | |
| Blob store types | |
| Node(s) | |
| Task inventory reviewed | |
| Metrics endpoint | |
| Monitoring identity privilege | |
| Log collection scope | |
| Last successful DB backup | |
| Last successful blob backup | |
| Backup timestamp delta | |
| Node ID backup verified | |
| Restore drill result | |
| Actual RPO/RTO | |
| Alert tests | |
| Maintenance window | |
| Findings / owner | |

Không ghi credential/token vào biên bản hoặc dashboard.

## 14. Checklist quan sát vận hành

### Tasks và logs
- [ ] Mọi cleanup/compact/backup task quan trọng có owner.
- [ ] Schedule, next run, last run và last result được giám sát.
- [ ] Task runtime được so với baseline.
- [ ] Task logs được thu thập trước khi hết retention.
- [ ] nexus.log và request.log được tập trung.
- [ ] Audit logging vẫn ở mức phù hợp để ghi audit event.
- [ ] HA log được thu thập từ từng node.

### Metrics và storage
- [ ] Metrics endpoint phù hợp Nexus version.
- [ ] Monitoring identity có nexus:metrics:read, không dùng admin.
- [ ] Dashboard có request error/latency/throughput.
- [ ] Blob count, used size, available space và quota được theo dõi.
- [ ] Filesystem/object storage provider metrics được liên kết.
- [ ] Alert có runbook, owner và ngưỡng theo baseline.

### Backup và maintenance
- [ ] Database và blob store backup được lập lịch gần nhau.
- [ ] Node ID và configuration cần thiết được bảo vệ.
- [ ] H2/PostgreSQL dùng quy trình backup riêng đúng backend.
- [ ] Backup freshness đáp ứng RPO.
- [ ] Restore drill được thực hiện và đo RTO.
- [ ] Không chạy compact cùng migration/repair task xung đột.
- [ ] Repair tasks chỉ chạy theo recovery procedure.
- [ ] Maintenance có go/no-go, change record và post-check.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Tasks table cung cấp những thông tin nào giúp phát hiện task trễ?

*Gợi ý:* Status, Schedule, Next run, Last run và Last result.

**Câu 2.** request.log khác task-specific log như thế nào?

*Gợi ý:* request.log ghi inbound HTTP request, client, status, bytes và response time; task log ghi kết quả thực thi một lần chạy maintenance.

**Câu 3.** Nexus 3.81 trở lên dùng Metrics API path nào và cần quyền gì?

*Gợi ý:* /service/rest/metrics/data và privilege nexus:metrics:read.

**Câu 4.** Vì sao backup database nhưng không backup blob store là chưa đủ?

*Gợi ý:* Database chứa tham chiếu đến binary trong blob store; restore DB mà thiếu blob sẽ tạo tham chiếu tới nội dung không tồn tại.

**Câu 5.** Tại sao database và blob store backup nên được tạo gần cùng thời điểm?

*Gợi ý:* Giảm chênh lệch state giữa metadata và repository content khi restore.

**Câu 6.** H2 Backup task có thể ảnh hưởng gì tới pipeline đang publish?

*Gợi ý:* Database write access bị tạm suspend khi task chạy; nên lập lịch ngoài giờ cao điểm.

**Câu 7.** Từ Nexus 3.84, tên Repair task nào thay cho Reconcile Component Database From Blob Store?

*Gợi ý:* Repair - Data Repair Plan và Repair - Execute Data Repair Plan.

**Câu 8.** Backup job hoàn tất có đồng nghĩa hệ thống DR đã sẵn sàng không?

*Gợi ý:* Không. Phải restore test, kiểm tra component/blob và đo RPO/RTO thực tế.

### Ghi nhớ cuối bài

Quan sát bảo trì Nexus cần nối liền **task state, task logs, request health, storage metrics và backup evidence**. Theo dõi lịch/last result của cleanup, compact và backup; dùng nexus.log, request.log và task-specific logs để tìm nguyên nhân; scrape Metrics API theo đúng version với quyền tối thiểu. Bảo vệ database, blob store, node ID và configuration ở thời điểm gần nhau; backup chỉ được coi là đáng tin khi restore drill thành công. Maintenance cần preview, go/no-go, tránh task xung đột và xác minh artifact còn giữ sau khi hoàn tất.

## 16. Tài liệu tham khảo

1. [Sonatype – Tasks](https://help.sonatype.com/en/tasks.html): Task status, schedule, next run, last result, task logs, retention và task types.
2. [Sonatype – Logging](https://help.sonatype.com/en/logging.html): nexus.log, request.log, audit.log, Log Viewer và logging levels.
3. [Sonatype – Nexus Repository Telemetry](https://help.sonatype.com/en/nexus-repository-telemetry.html): Metrics API endpoint theo version, permission nexus:metrics:read và metrics payload.
4. [Sonatype – Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): database, blob store, node ID, application/data directories và backup consistency.
5. [Sonatype – Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): PostgreSQL/H2 backup, restore và disaster recovery.
6. [Sonatype – Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): H2 backup task, offline backup và write suspension.
7. [Sonatype – Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): đổi tên task ở 3.84 và khôi phục consistency giữa database/blob.
8. [Sonatype – Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): database failure, recovery và HA monitoring.
9. [Sonatype – Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html): RPO, RTO, same-site recovery và restore testing.
