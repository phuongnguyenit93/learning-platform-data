# Thu hồi máy cũ sau khi xác minh hết kết nối và dữ liệu cần giữ

**Chương: Máy ảo và máy chủ**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY. Trong quá trình chuyển đổi hạ tầng và triển khai Recreate, Rolling Update, Blue-Green hoặc Canary trên Kubernetes/cloud, nhóm vận hành thường tạo VM hoặc server mới rồi chuyển traffic khỏi máy cũ. Máy cũ chỉ nên được thu hồi sau khi đã xác minh không còn workload, kết nối, lịch chạy, queue consumer, dữ liệu cần giữ hoặc dependency nào phụ thuộc vào nó.

Một máy không còn nhận request từ load balancer chưa chắc đã an toàn để xóa. Nó vẫn có thể giữ session dài hạn, kết nối database outbound, cron job, file upload tạm, message chưa ack, backup cục bộ, log phục vụ điều tra hoặc khóa mã hóa cần để đọc dữ liệu lưu trữ. DNS cache, static IP, firewall rule, service discovery và monitoring agent cũng có thể giữ tham chiếu đến máy cũ.

Mục tiêu của bài là xây dựng quy trình decommission có bằng chứng: kiểm kê tài sản và owner, chuyển traffic, drain connection và job, xác minh dữ liệu cần giữ, kiểm tra khả năng restore, xử lý storage và identity, xóa tài nguyên theo thứ tự, rồi lưu sign-off. **Thu hồi compute và thu hồi dữ liệu là hai quyết định khác nhau.** Có thể xóa VM nhưng giữ volume, snapshot, backup hoặc audit record theo retention policy.

## 1. Decommission là một thay đổi có kiểm soát

Decommission là quá trình đưa một máy chủ hoặc VM ra khỏi vận hành, gỡ các dependency và thu hồi tài nguyên theo policy. Nó thường diễn ra sau một lần migration, scale-down, thay phần cứng, hợp nhất cluster hoặc thay đổi kiến trúc.

Không coi việc tắt máy là hoàn tất. Một quy trình decommission cần xác định:

- Tài sản nào sẽ bị thu hồi: VM, bare-metal server, instance, node hay appliance.
- Workload và dịch vụ nào đang chạy trên máy.
- Ai là owner kỹ thuật và owner dữ liệu.
- Máy có nhận traffic, phát traffic hoặc xử lý job không.
- Storage nào được gắn hoặc được truy cập từ máy.
- Có dữ liệu, log, snapshot hoặc backup phải giữ không.
- Các hệ thống nào tham chiếu IP, hostname, identity hoặc certificate của máy.
- Điều kiện nào cho phép shutdown, detach và delete.
- Cách khôi phục nếu phát hiện dependency bị bỏ sót.

Decommission cần một ticket/change record có scope, người phê duyệt, thời điểm, kế hoạch drain, thời gian chờ, bằng chứng và rollback plan.

## 2. Lập inventory trước khi thay đổi

Bắt đầu từ inventory của cloud/hypervisor và đối chiếu với CMDB, deployment inventory, DNS, monitoring, backup catalog và cấu hình tự động hóa.

| Nhóm | Thuộc tính cần ghi |
|---|---|
| Asset identity | Hostname, instance ID, serial number, cloud account/project, region/zone |
| Ownership | Service owner, infrastructure owner, data owner, cost center |
| Runtime | OS, kernel, image, role, service/process, agent và version |
| Network | Private/public IP, NIC, subnet, security group/firewall, route, DNS |
| Traffic | Load balancer target, ingress, NAT, proxy, service discovery |
| Storage | Boot disk, data disk, ephemeral disk, mount, filesystem, object storage |
| Data | Loại dữ liệu, classification, retention, legal hold và owner |
| Workload | API, worker, cron, batch, queue consumer, scheduler |
| Identity | IAM role, service account, certificate, SSH key, machine identity |
| Recovery | Backup plan, snapshot, restore point, encryption key |
| Dependencies | Database, cache, broker, file share, license server, external API |
| Observability | Monitoring, log forwarding, tracing, alert, audit source |

Đừng chỉ dựa vào hostname hoặc tag. Tên có thể cũ, tag có thể thiếu và một VM có thể đang chạy nhiều workload. Kiểm tra instance ID, cloud account/project và zone trước khi thao tác để tránh thu hồi nhầm máy.

Nếu inventory không khớp với runtime thực tế, dừng bước delete và xác định owner. Một máy không có owner rõ ràng không đồng nghĩa máy không còn giá trị.

## 3. Xác định trạng thái cutover và máy thay thế

Trước khi drain máy cũ, xác minh workload đã chạy ổn định trên target mới.

Các bằng chứng cần có:

- Target mới dùng đúng image, config và secret reference đã duyệt.
- Health/readiness đạt và capacity đủ cho tải dự kiến.
- Synthetic transaction hoặc kiểm tra nghiệp vụ thành công.
- Traffic thực tế đã chuyển theo kế hoạch.
- Background worker đã được chuyển quyền xử lý.
- Data replication hoặc file synchronization đã bắt kịp.
- Dependency và firewall rule của target mới hoạt động.
- Backup và monitoring của target mới đã được kích hoạt.
- Có rollback window và người chịu trách nhiệm.

Không tắt máy cũ ngay khi target mới vừa khởi động. Theo dõi steady state qua một cửa sổ đủ bao phủ chu kỳ tải và tác vụ nền quan trọng. Với batch chạy hằng ngày hoặc hằng tuần, phải tính cả lịch chạy đó.

## 4. Drain traffic ở load balancer và service discovery

Bước đầu tiên thường là ngừng đưa request mới đến máy cũ.

Thực hiện theo cơ chế của môi trường:

- Đánh dấu target là draining hoặc deregister khỏi target group.
- Đưa weight về 0 trong proxy/service mesh/routing controller.
- Ngừng đưa hostname/IP vào service discovery cho instance mới.
- Cập nhật DNS nếu cần và chờ TTL cùng resolver cache phù hợp.
- Xác minh health check và target registration của máy mới.
- Kiểm tra sticky session, cookie affinity và client-side endpoint cache.
- Giữ máy cũ hoạt động trong thời gian connection drain.

Không chỉ sửa DNS rồi xóa máy. DNS TTL không bảo đảm mọi client lập tức bỏ địa chỉ cũ; resolver cache, connection pool và cấu hình tĩnh có thể tiếp tục dùng IP cũ.

Nếu có nhiều tầng LB/proxy, kiểm tra từng tầng. Một target có thể đã bị gỡ khỏi external LB nhưng vẫn nhận traffic từ service nội bộ hoặc batch client.

## 5. Xác minh inbound và outbound connection

Máy không nhận inbound request vẫn có thể mở outbound connection tới database, queue, cache, object storage, license server hoặc API đối tác. Cần kiểm tra cả hai chiều.

Nguồn bằng chứng nên kết hợp:

- Load balancer access log và target metrics.
- VPC/VNet flow logs hoặc firewall connection logs.
- Proxy/service mesh telemetry.
- Host socket table và process ownership.
- Application connection pool metrics.
- Database session/activity view.
- Broker consumer/producer status.
- Monitoring theo hostname/instance ID.
- DNS query và service discovery logs nếu có.

Ví dụ trên Linux:

~~~bash
ss -plant
ss -uanp
lsof -nP -i
~~~

Ví dụ trên Windows Server PowerShell:

~~~powershell
Get-NetTCPConnection
Get-NetUDPEndpoint
Get-Service
Get-ScheduledTask
~~~

Các lệnh này cung cấp snapshot tại thời điểm chạy. Chúng không chứng minh không có kết nối ở thời điểm khác, không bao phủ mọi traffic qua proxy và có thể cần quyền quản trị để thấy process ownership. UDP cũng không có trạng thái connection giống TCP; cần xem flow logs và ứng dụng.

### 5.1. Kiểm tra theo thời gian, không chỉ một snapshot

Xác minh connection count bằng 0 trong một lần chụp không đủ. Có thể máy đang ở giữa hai batch, session idle chưa gửi dữ liệu hoặc hệ thống telemetry vừa mất.

Chọn observation window dựa trên:

- Thời gian sống tối đa của request/session.
- Keep-alive và HTTP/2/gRPC stream.
- WebSocket hoặc TCP connection dài hạn.
- Chu kỳ cron, scheduler và batch.
- Queue visibility timeout/lease và thời gian xử lý job.
- Replication/backup schedule.
- Traffic peak và lịch nghiệp vụ.

Trong cửa sổ này, theo dõi inbound và outbound connection, request count, active session, job count và log. Nếu không có traffic trong một khoảng vì hệ thống đang ở giờ thấp điểm, kéo dài quan sát đến chu kỳ tải phù hợp.

### 5.2. Không nhầm mất telemetry với không có connection

Nếu agent, flow log hoặc collector ngừng gửi dữ liệu, dashboard có thể cho thấy zero hoặc đường biểu đồ đứng yên. Đó là UNKNOWN/STALE, không phải bằng chứng sạch.

Kiểm tra source health, timestamp mới nhất, expected targets và completeness. Chỉ kết luận no active connections khi nguồn dữ liệu còn hoạt động và phạm vi quan sát đủ bao phủ.

## 6. Xử lý session và connection lâu dài

Trước khi shutdown, xử lý các kết nối có thể kéo dài sau khi traffic mới đã bị rút:

- HTTP keep-alive và connection pool service-to-service.
- HTTP/2/gRPC stream.
- WebSocket.
- SSH/RDP session quản trị.
- Database session và transaction đang mở.
- NFS/SMB file handle.
- Message broker connection.
- Replication stream.
- Agent tunnel, VPN hoặc reverse tunnel.
- License checkout hoặc distributed lock.

Ứng dụng nên có drain mode để ngừng nhận công việc mới, hoàn tất hoặc hủy có kiểm soát công việc đang chạy, flush dữ liệu và đóng connection. Không kill process khi còn transaction chưa commit hoặc file đang được ghi.

Kiểm tra session ở cả server và peer. Một kết nối hiển thị ESTABLISHED trên máy cũ có thể tương ứng với client pool ở một dịch vụ khác; cần xác định owner trước khi đóng.

## 7. Chuyển cron, scheduler và background jobs

Một nguồn phụ thuộc dễ bị bỏ sót là tác vụ nền:

- Cron/systemd timer hoặc Windows Task Scheduler.
- Batch job theo giờ/ngày/tháng.
- Worker queue và consumer group.
- Backup/restore agent.
- Log rotation, cleanup và report generation.
- Certificate renewal hoặc secret rotation job.
- Monitoring/remediation script.
- ETL, replication và data export.

Trước khi tắt máy:

1. Xác định mọi scheduler và lịch chạy.
2. Disable trigger trên máy cũ sau khi target mới sẵn sàng.
3. Kiểm tra không có job đang chạy hoặc giữ lock.
4. Chuyển ownership/lease sang target mới.
5. Kiểm tra checkpoint, offset, retry và idempotency.
6. Xác nhận job mới chạy đúng một lần theo semantics mong muốn.
7. Theo dõi queue lag, oldest message age và dead-letter queue.

Không bật đồng thời scheduler cũ và mới nếu job không idempotent; có thể tạo duplicate payment, email hoặc báo cáo. Ngược lại, tắt máy cũ trước khi scheduler mới hoạt động có thể làm mất một chu kỳ công việc.

## 8. Kiểm kê dữ liệu trên máy cũ

Phân loại dữ liệu trước khi xóa hoặc snapshot:

| Loại dữ liệu | Ví dụ | Cách xử lý cần xác định |
|---|---|---|
| Application state | Upload tạm, file local, generated report | Chuyển sang storage chuẩn hoặc xác nhận có thể xóa |
| Database/local database | SQLite, embedded DB, local transaction log | Backup nhất quán, export và verify |
| Persistent files | NFS/SMB data, mounted disk | Xác định owner, mount consumer và retention |
| Logs/audit | Application, security, access, system logs | Lưu theo retention và legal hold |
| Queue/spool | Message local, print spool, job checkpoint | Drain, replay hoặc archive |
| Cache | Local cache, compiled artifact | Xác nhận có thể tái tạo |
| Credentials | SSH key, certificate, token, kubeconfig | Revoke/rotate và xóa bản sao |
| Forensic evidence | Crash dump, disk image, incident artifacts | Bảo toàn theo incident/legal process |
| Temporary data | Temp directory, swap, ephemeral disk | Xóa an toàn theo policy sau khi xác minh |

Không coi mọi file trong data disk là cache. Ứng dụng cũ có thể lưu upload hoặc transaction chưa đồng bộ. Cần owner dữ liệu xác nhận loại nào phải giữ, thời hạn và nơi lưu.

## 9. Xác minh backup có thể phục hồi

Snapshot hoặc backup thành công chỉ chứng minh thao tác tạo bản sao đã hoàn tất theo công cụ. Nó không chứng minh dữ liệu có thể restore hoặc ứng dụng đọc được.

Trước khi thu hồi máy:

- Xác nhận backup policy bao phủ tất cả disk và database cần giữ.
- Ghi thời điểm backup, restore point và retention.
- Xác nhận backup job không lỗi và có đủ log.
- Kiểm tra encryption key/KMS key còn khả dụng.
- Thực hiện restore test trên môi trường cô lập khi mức rủi ro yêu cầu.
- Kiểm tra file count, checksum, database consistency và ứng dụng đọc được.
- Xác minh RPO/RTO thực tế so với mục tiêu.
- Kiểm tra backup không phụ thuộc volume hoặc identity sắp bị xóa.

Với database đang ghi, dùng cơ chế backup nhất quán của database hoặc phối hợp quiesce/flush/checkpoint. Snapshot disk tùy tiện trong lúc ghi có thể chỉ crash-consistent, không application-consistent.

## 10. Di chuyển và đối soát dữ liệu

Nếu dữ liệu cần giữ phải chuyển sang máy/storage mới, dùng quy trình có thể kiểm chứng:

1. Xác định nguồn, đích, owner và quyền truy cập.
2. Chọn phương thức copy/replication phù hợp với dữ liệu và downtime.
3. Chạy initial sync khi máy cũ vẫn phục vụ.
4. Theo dõi replication lag hoặc file delta.
5. Quiesce writer trong cutover window nếu cần.
6. Chạy final sync và ghi watermark/checkpoint.
7. So sánh checksum, object count, row count hoặc business totals.
8. Kiểm tra permission, ownership, ACL, timestamp và encryption.
9. Chạy application read/write test trên đích.
10. Giữ nguồn ở trạng thái read-only hoặc isolated trong rollback window nếu policy cho phép.

Đối với database, so sánh row count đơn thuần chưa đủ. Cần kiểm tra constraint, referential integrity, sequence/identity, transaction boundary, replication position và các invariant nghiệp vụ.

Đối với file/object, kiểm tra checksum theo object/file, tổng dung lượng, số lượng và metadata cần giữ. Nếu dữ liệu thay đổi trong lúc copy, cần final delta hoặc replication catch-up trước khi ngừng nguồn.

## 11. Storage, volume và snapshot có vòng đời riêng

Xóa VM không nhất thiết xóa data disk; ngược lại, một số loại ephemeral/instance store có thể mất ngay khi instance bị terminate. Trước khi thu hồi compute, phân loại từng storage resource:

- Boot volume.
- Persistent data volume.
- Ephemeral/local instance storage.
- Network file share.
- Object storage bucket/container.
- Snapshot và backup copy.
- Database volume hoặc managed database storage.
- Swap, temp và crash dump.

Với mỗi resource, xác định:

- Delete-on-termination đang bật hay tắt.
- Có instance khác đang attach hoặc mount không.
- Có snapshot/backup cần giữ không.
- Encryption key có cần tồn tại lâu hơn VM không.
- Retention, legal hold và owner.
- Cách xóa an toàn hoặc tái sử dụng.
- Chi phí lưu giữ và ngày hết hạn.

Không xóa KMS key chỉ vì VM đã bị xóa. Key có thể cần để giải mã snapshot, backup hoặc log archive còn trong retention. Cryptographic erasure chỉ phù hợp khi đã xác minh không còn bản sao nào cần đọc và policy cho phép hủy key.

## 12. Thu hồi identity, credential và quyền truy cập

Máy cũ thường có nhiều identity hơn một tài khoản SSH:

- Cloud instance role/managed identity.
- Service account hoặc workload identity.
- SSH authorized key và certificate.
- TLS client certificate.
- Database account.
- Registry credential.
- VPN, bastion hoặc agent token.
- Monitoring/backup agent credential.
- Secret được lưu trong file hoặc environment.

Quy trình:

- Xác định credential nào gắn riêng với máy và credential nào dùng chung.
- Chuyển workload sang identity của máy mới.
- Xác minh máy mới truy cập dependency bằng quyền tối thiểu.
- Revoke credential cũ hoặc thu hồi trust binding.
- Xóa machine certificate và SSH key theo policy.
- Xóa khỏi inventory, IAM policy và access group.
- Kiểm tra audit log sau thu hồi để phát hiện credential cũ còn được dùng.

Không revoke shared database account trước khi xác minh không còn consumer khác dùng nó. Ưu tiên identity riêng theo workload để việc thu hồi một máy không làm gián đoạn dịch vụ khác.

## 13. Gỡ network và service dependencies

Sau khi traffic và workload đã được chuyển, gỡ các tham chiếu mạng theo thứ tự có thể kiểm soát:

- Load balancer target registration.
- DNS A/AAAA/CNAME hoặc service discovery record.
- Static/floating IP và reverse DNS.
- NAT mapping, route và firewall/security group rule.
- Proxy upstream và service mesh endpoint.
- VPN/tunnel, peering hoặc private endpoint riêng.
- Monitoring check, synthetic target và alert routing.
- Backup target, patch group và configuration management.
- Autoscaling group, placement group hoặc scheduler inventory.

Giữ network policy cần thiết trong rollback window nếu máy cũ còn bật nhưng đã isolated. Khi đã xác nhận không cần rollback, gỡ rule và địa chỉ không còn dùng. Tránh xóa security group hoặc subnet rule dùng chung cho các máy khác.

## 14. Cô lập máy trước khi shutdown

Sau khi drain và kiểm tra dependency, có thể chuyển máy sang trạng thái isolated trước khi xóa:

- Ngừng nhận traffic production.
- Chặn outbound access không cần thiết nhưng giữ kênh quản trị/forensic đã duyệt.
- Dừng scheduler và worker.
- Thu hồi quyền truy cập người dùng không cần thiết.
- Giữ monitoring và audit trong giai đoạn quan sát cuối.
- Đặt tag trạng thái decommission-pending cùng ticket/owner.
- Theo dõi xem có client hoặc job nào tiếp tục cố kết nối.

Cô lập là bước thử nghiệm quan trọng: nếu dependency bị bỏ sót, alert hoặc failed connection có thể xuất hiện khi máy vẫn còn khả năng khôi phục. Không xóa máy ngay khi vừa cô lập.

## 15. Secure erase và xử lý thiết bị

Khi đã xác định dữ liệu cần giữ được chuyển/backup và retention được đáp ứng, xử lý dữ liệu còn lại theo chính sách bảo mật.

Các lựa chọn phụ thuộc loại storage:

- Revoke key hoặc cryptographic erase với volume mã hóa, sau khi xác minh không còn bản sao cần giải mã.
- Dùng cơ chế sanitization/secure erase được nhà cung cấp phần cứng hoặc cloud provider hỗ trợ.
- Xóa volume và snapshot theo retention/deletion policy.
- Với bare metal, dùng quy trình media sanitization được tổ chức phê duyệt và lưu chứng nhận nếu cần.
- Với thiết bị thuê/thuê bao, tuân theo quy trình return/disposal của nhà cung cấp.
- Xử lý TPM, HSM, boot media và removable media theo quy định.

Không giả định xóa file hoặc format filesystem là secure erase. Với SSD, thin-provisioned disk và cloud block storage, overwrite thông thường không bảo đảm xóa mọi physical copy. Dùng tính năng sanitization/crypto erase được hỗ trợ và lưu evidence từ provider hoặc quy trình nội bộ.

Nếu có legal hold, forensic hold hoặc retention requirement, không sanitize phần dữ liệu bị giữ. Cần tách bản evidence được bảo toàn khỏi compute resource sẽ thu hồi.

## 16. Rollback window và điều kiện hủy bỏ decommission

Một số hệ thống cần giữ máy cũ tắt hoặc isolated trong một khoảng thời gian để có thể quay lại. Điều này phụ thuộc vào:

- RTO/RPO và khả năng dựng lại máy từ image/config.
- Thời gian quan sát traffic sau cutover.
- Chu kỳ batch và lịch nghiệp vụ.
- Thời hạn replication catch-up.
- Kết quả data reconciliation.
- Khả năng rollback DNS/routing và credential.
- Chi phí giữ compute/storage so với mức rủi ro.

Máy cũ chỉ nên được giữ nếu có mục đích, owner và ngày hết hạn rõ ràng. Nếu giữ VM powered-off, vẫn phải quản lý disk, credential, snapshot và quyền truy cập. Nếu giữ VM isolated để rollback, không cho phép nó tiếp tục chạy cron/worker có side effect.

Điều kiện hủy decommission: phát hiện traffic hoặc job còn phụ thuộc; dữ liệu chưa được đối soát; backup không restore được; owner chưa xác nhận retention; hoặc target mới chưa đạt SLO. Khi điều kiện này xảy ra, dừng delete và cập nhật kế hoạch.

## 17. Decommission checklist và approval gate

Một checklist có thể chia thành các gate độc lập:

| Gate | Bằng chứng bắt buộc | Kết quả nếu thiếu |
|---|---|---|
| Asset identity | Instance ID/serial/account/zone khớp | Hold |
| Ownership | Service owner và data owner xác nhận | Hold |
| Replacement readiness | Target mới healthy, capacity và SLO đạt | Pause |
| Traffic drain | LB/proxy/service discovery không còn chọn máy cũ | Pause |
| Connection drain | Không còn session/request/job cần thiết trong observation window | Inconclusive |
| Data retention | Data inventory và retention decision được duyệt | Hold |
| Backup/restore | Backup hợp lệ và restore evidence theo risk | Hold |
| Storage dependencies | Volume/snapshot/key/attachment được phân loại | Hold |
| Identity | Credential cũ đã được chuyển/revoke đúng phạm vi | Pause |
| Network cleanup | Không còn route/target/DNS dependency ngoài ý muốn | Hold |
| Secure erase | Sanitization theo policy hoặc legal hold được bảo toàn | Hold |
| Sign-off | Owner, operator và approver ký xác nhận | Không delete |

Không tổng hợp tất cả thành một checkbox “server unused”. Mỗi gate phải có owner và evidence riêng.

## 18. Quan sát sau khi cô lập và xác minh không còn phụ thuộc

Trong observation window, theo dõi:

- Inbound request và connection attempt.
- Outbound connection đến dependency.
- DNS lookup hoặc request tới hostname/IP cũ.
- Failed job, retry và scheduler event.
- Database session và broker consumer.
- File access, mount, lock và storage I/O.
- Monitoring alert và agent heartbeat.
- Client error hoặc support ticket sau cutover.

Nếu có kết nối mới, xác định caller, route và mục đích trước khi xử lý. Không mặc định mọi kết nối là rác; có thể là job theo lịch, backup agent hoặc consumer chưa được chuyển.

Kết hợp metrics với logs và flow records. Một biểu đồ connection count bằng 0 nhưng source bị down không có giá trị xác nhận. Cần có heartbeat của telemetry source và đối chiếu ít nhất một nguồn độc lập cho dependency quan trọng.

## 19. Runbook: thu hồi VM/server sau migration

**Bước 1 – Mở change record**

- Ghi asset ID, hostname, region/zone và owner.
- Ghi service/workload, target mới và lý do thu hồi.
- Xác định approver, rollback window và thời điểm thực hiện.

**Bước 2 – Kiểm tra target mới**

- Xác minh image/config/identity.
- Kiểm tra health, capacity, SLI/SLO và synthetic transaction.
- Xác minh database, storage, queue và backup.
- Chuyển worker/scheduler và xác nhận job chạy đúng.

**Bước 3 – Drain traffic**

- Deregister hoặc giảm weight target cũ.
- Cập nhật service discovery/DNS theo kế hoạch.
- Theo dõi request, session và connection.
- Chờ drain window cho connection dài hạn.

**Bước 4 – Xác minh dependency**

- Kiểm tra socket/process trên máy cũ.
- Đối chiếu LB, flow log, proxy và database session.
- Kiểm tra queue, cron, batch, replication và backup agent.
- Kiểm tra inbound lẫn outbound trong observation window.

**Bước 5 – Bảo toàn dữ liệu**

- Lập inventory disk, mount, file và local database.
- Xác định retention/legal hold.
- Backup hoặc migrate dữ liệu cần giữ.
- Restore test, checksum và business reconciliation.
- Giữ encryption key cho backup còn retention.

**Bước 6 – Cô lập và quan sát**

- Ngừng scheduler/worker và cô lập network theo policy.
- Giữ monitoring/audit trong thời gian thử.
- Theo dõi client/job cố truy cập máy cũ.
- Nếu xuất hiện dependency mới, dừng decommission và tìm owner.

**Bước 7 – Thu hồi**

- Revoke machine identity và credential riêng.
- Gỡ LB target, DNS, IP, route và rule không còn dùng.
- Detach volume theo kế hoạch.
- Snapshot/archive hoặc sanitize storage theo retention.
- Shutdown/terminate VM hoặc xử lý bare metal theo provider policy.

**Bước 8 – Đối soát sau thu hồi**

- Xác nhận instance không còn trong inventory/runtime.
- Xác nhận disk/snapshot được giữ hoặc xóa đúng policy.
- Kiểm tra không còn billable resource ngoài dự kiến.
- Xác nhận alert, backup, patch và access policy đã cập nhật.
- Lưu evidence, approver và thời điểm hoàn tất.

## 20. Ví dụ phiếu decommission record

Một record cần ghi trạng thái và bằng chứng, không chỉ đánh dấu máy đã xóa:

~~~yaml
decommission:
  changeId: CHG-2026-1042
  asset:
    hostname: catalog-vm-legacy-01
    instanceId: vm-example-001
    region: ap-southeast-1
  owner:
    service: catalog-api
    infrastructure: platform-ops
    data: catalog-data-owner
  replacement:
    release: catalog-4.8.2
    target: catalog-vm-new-02
    health: PASS
  traffic:
    loadBalancerTargetRemoved: true
    observedInboundConnections: 0
    observationWindow: 24h
    telemetryFresh: true
  workloads:
    schedulersDisabled: true
    queueConsumerMoved: true
    inFlightJobs: 0
  data:
    inventoryApproved: true
    backupId: backup-example-1042
    restoreTest: PASS
    retentionDecision: archive-data-volume
  identity:
    machineCredentialRevoked: true
    workloadIdentityVerifiedOnTarget: true
  storage:
    dataVolume: retained
    bootVolume: delete-after-sanitization
    encryptionKeyRetention: keep-until-backup-expiry
  approval:
    serviceOwner: approved
    dataOwner: approved
    operations: approved
  status: DECOMMISSION_READY
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn của cloud provider. Giá trị observedInboundConnections bằng 0 chỉ có ý nghĩa khi telemetry fresh, coverage đủ và đã kiểm tra cả outbound, job và các chu kỳ tải liên quan. Status DECOMMISSION_READY vẫn cần thực hiện bước thu hồi và xác minh sau cùng.

## 21. Bài thực hành: thu hồi một VM cũ an toàn

Thực hiện trong lab/staging với VM thử nghiệm, dữ liệu giả và service target mới. Không terminate máy production trong bài thực hành.

**Bước 1 – Kiểm kê**

- Ghi instance ID, hostname, owner, IP, disk và workload.
- Liệt kê LB target, DNS, firewall, IAM, backup và monitoring.
- Xác định scheduler, queue consumer và dependency.

**Bước 2 – Chuẩn bị target**

- Tạo workload trên VM mới.
- Xác minh health, synthetic transaction và capacity.
- Đồng bộ dữ liệu thử nghiệm và kiểm tra checksum.
- Xác nhận backup/restore.

**Bước 3 – Drain**

- Gỡ VM cũ khỏi target group.
- Theo dõi request mới và active connection.
- Chuyển scheduler/worker.
- Chờ connection/job hoàn tất.

**Bước 4 – Xác minh không còn dependency**

- Chạy lệnh socket/process trên VM cũ.
- Đối chiếu flow logs, database session và broker consumer.
- Kiểm tra cron/batch, backup và monitoring.
- Xác minh telemetry không stale và observation window đủ dài.

**Bước 5 – Bảo toàn dữ liệu**

- Phân loại boot/data/ephemeral disk.
- Snapshot hoặc copy dữ liệu cần giữ.
- Restore vào môi trường test và kiểm tra checksum/record.
- Ghi retention, legal hold và encryption key dependency.

**Bước 6 – Cô lập và thu hồi**

- Isolate VM, quan sát failed connection hoặc job bị bỏ sót.
- Revoke identity riêng và cập nhật network/DNS.
- Detach/delete resource theo policy lab.
- Thực hiện sanitization mô phỏng và ghi evidence.

**Bước 7 – Đối soát**

- Kiểm tra target mới phục vụ traffic.
- Kiểm tra queue/job và data invariant.
- Xác nhận inventory và cost/resource cleanup.
- Hoàn thành approval record.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Asset | Instance ID, hostname, region, owner |
| Workload | Service, process, scheduler, worker |
| Traffic | LB target, DNS, route, request count |
| Connections | Inbound/outbound, session, observation window |
| Telemetry | Source health, freshness và coverage |
| Jobs | Cron, queue, in-flight, retry và DLQ |
| Data | Classification, owner, retention và legal hold |
| Backup | Backup ID, restore test, checksum và RPO/RTO |
| Storage | Boot/data/ephemeral disk, snapshot và key |
| Identity | IAM role, certificate, SSH key và revocation |
| Cleanup | LB, DNS, IP, firewall, monitoring và cost |
| Approval | Service owner, data owner và operations |
| Kết luận | READY / HOLD / INCONCLUSIVE / COMPLETED |

## 22. Tiêu chí hoàn thành

Một VM/server chỉ được thu hồi khi nhóm vận hành chứng minh được:

- Asset ID và owner đã được xác định chính xác.
- Workload đã chuyển sang target mới và target đạt health/SLO.
- Load balancer, proxy, DNS và service discovery không còn đưa traffic mới đến máy cũ.
- Inbound và outbound connections đã được kiểm tra bằng nguồn telemetry còn hoạt động.
- Observation window bao phủ session, batch, scheduler và workload dài hạn.
- Cron, worker, queue consumer, replication và backup job đã được chuyển hoặc dừng đúng cách.
- Dữ liệu local đã được phân loại, owner xác nhận và retention/legal hold được đáp ứng.
- Backup có thể restore hoặc dữ liệu đã được migrate và đối soát.
- Disk, snapshot, object, volume attachment và encryption key có quyết định giữ/xóa riêng.
- Identity, certificate, token và quyền truy cập riêng của máy đã được thu hồi.
- Network, DNS, IP, monitoring, patching và backup inventory đã được cập nhật.
- Secure erase/sanitization tuân thủ policy và không xóa evidence cần giữ.
- Rollback window đã kết thúc hoặc có quyết định chấp thuận thu hồi.
- Có approval, audit record và xác minh sau khi delete.

Thu hồi máy cũ là bước cuối của một quá trình chuyển đổi workload và dữ liệu. Một máy không còn nhận traffic vẫn có thể giữ connection outbound, job theo lịch, session lâu dài hoặc bản dữ liệu duy nhất. Khi inventory, drain, telemetry, data retention, restore proof, identity revocation và storage lifecycle được xác minh riêng, nhóm có thể thu hồi compute mà không làm mất dữ liệu cần giữ hoặc phá vỡ dependency còn hoạt động.
