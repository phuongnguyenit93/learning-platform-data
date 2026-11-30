# Lựa chọn rehost, replatform hoặc refactor

Một doanh nghiệp muốn chuyển hệ thống đặt hàng **Java/Spring Boot** từ trung tâm dữ liệu hoặc một nhà cung cấp cloud khác sang Alibaba Cloud. Hệ thống hiện có máy chủ ứng dụng, MySQL, thư mục hóa đơn, hàng đợi xử lý bất đồng bộ, cron jobs và nhiều endpoint gọi qua địa chỉ IP cố định. Chỉ chép toàn bộ máy ảo sang **Elastic Compute Service (ECS)** có thể đưa ứng dụng chạy lại nhanh, nhưng vẫn giữ toàn bộ khoản nợ kỹ thuật và công việc vận hành. Đưa JAR lên **Serverless App Engine (SAE)** hoặc container lên **Container Service for Kubernetes (ACK)** giúp giảm trách nhiệm quản lý host, nhưng đòi hỏi xử lý cấu hình, session, storage, health check và networking. Viết lại thành microservices hoặc event-driven có thể tạo lợi ích dài hạn lớn hơn, đồng thời tăng chi phí và rủi ro dự án.

Vì vậy câu hỏi đúng không phải **“chiến lược nào hiện đại nhất?”**, mà là **“lựa chọn nào đáp ứng mục tiêu kinh doanh, thời gian chuyển, mức gián đoạn được phép, dữ liệu cần bảo vệ, khả năng vận hành và tổng chi phí với rủi ro chấp nhận được?”**

Bài thuộc chương **Di chuyển hệ thống lên Alibaba Cloud** của module **CLOUD_PROVIDERS_ALIBABA**. Theo phạm vi module, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản/RAM, VPC, ECS, OSS và RDS đến container, serverless, tích hợp sự kiện, bảo mật, giám sát, mở rộng và quản lý chi phí. Bài tập trung vào ba chiến lược **rehost, replatform, refactor** trong bối cảnh đó; công cụ minh họa gồm **Cloud Migration Hub (CMH), Server Migration Center (SMC), Data Transmission Service (DTS), Data Online Migration, ECS, SAE, ACK, ACR, OSS, RDS, ARMS và SLS**.

**Nguyên tắc:** Không coi “migration task Completed” là “business migration thành công”. Chỉ chấp thuận chuyển đổi khi có bằng chứng ứng dụng, dữ liệu, tích hợp, bảo mật và hiệu năng hoạt động đúng tại đích, cùng kế hoạch rollback/failback có kiểm soát.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa và so sánh rehost, replatform, refactor; phân biệt với retain, retire, repurchase và relocate trong hệ phân loại nhiều “R”.
2. Thu thập inventory, dependencies, usage, data classification, RTO/RPO, operational constraints và business criticality trước khi chọn chiến lược.
3. Dùng **CMH** để tổ chức khảo sát, nhóm tài nguyên và kế hoạch migration; hiểu CMH không thay thế công cụ truyền dữ liệu.
4. Xác định khi nào **SMC → ECS** là lựa chọn rehost phù hợp và các giới hạn OS/Region/network/driver, kể cả trường hợp Windows đã hết hỗ trợ theo phạm vi cụ thể.
5. Đánh giá **SAE và ACK** như các đích replatform cho Java/Spring Boot; không nhầm “containerized” với “refactored”.
6. Xác định phạm vi refactor thực tế: stateless services, strangler pattern, message contracts, transactional outbox, observability, decomposition by business capability.
7. Lập sơ đồ migration cho **RDS/DTS, OSS/Data Online Migration, RAM/STS, VPC/SLB, secret, logging và CI/CD**.
8. Áp dụng ma trận quyết định có trọng số, so sánh chi phí build/run/transfer/dual-run và rủi ro theo từng workload.
9. Thiết kế full load + incremental replication + quiesce writes + switchover; kiểm chứng consistency thay vì chỉ đếm số hàng.
10. Xây playbook canary/cutover/rollback, acceptance tests và kế hoạch vận hành sau migration.

## 2. Ba chiến lược khác nhau ở **mức độ thay đổi**

| Chiến lược | Thay đổi chủ yếu | Ví dụ Alibaba Cloud | Giá trị ngắn hạn | Trách nhiệm vẫn còn |
|---|---|---|---|---|
| **Rehost** (“lift and shift”) | Chuyển OS/server và workload gần như nguyên trạng | VM/physical server → ECS bằng SMC | Di chuyển nhanh, ít sửa mã | Patch OS, hardening, backup, autoscaling, dependency cũ |
| **Replatform** (“lift, tinker and shift”) | Thay runtime/managed platform, thay đổi ứng dụng vừa phải | JAR → SAE; container → ACK; self-managed MySQL → RDS | Giảm vận hành hạ tầng, tận dụng managed service | Sửa config, network, storage, CI/CD, session, tests |
| **Refactor** (“re-architect”) | Thay đổi thiết kế và cấu trúc code/data | Monolith → modular services, API/event workflows trên ACK/SAE/FC | Tăng tốc phát triển, scale độc lập, bớt coupling | Đầu tư kỹ thuật lớn, migration dài, tổ chức vận hành phức tạp |

**Không có thứ tự “tốt hơn” tuyệt đối.** Với workload có deadline hợp đồng trong 30 ngày, rehost có thể là phương án ít rủi ro nhất; với một hệ thống sống 10 năm và tăng trưởng traffic rất mạnh, replatform/refactor có thể có TCO và vận hành tốt hơn dài hạn.

Đặc biệt: **di chuyển một ứng dụng nguyên khối vào container không tự biến nó thành microservices**; **đổi MySQL tự quản sang RDS không tự thay schema hoặc xóa lỗi truy vấn**. Chiến lược được xác định bằng **phần trách nhiệm và thiết kế đã thay**, không bằng tên sản phẩm đích.

## 3. Đặt 3R trong chiến lược migration toàn danh mục

Trong các framework “6R/7R”, một số lựa chọn thường gặp khác:

- **Retain:** giữ workload ở nơi cũ vì compliance, chi phí chuyển quá cao, data residency hoặc dependency chưa thể tách.
- **Retire:** ngừng ứng dụng đã không còn cần, lưu trữ dữ liệu theo retention; tiết kiệm nhất nếu thực sự không còn giá trị.
- **Repurchase:** thay ứng dụng bằng SaaS/sản phẩm khác, kèm data migration và contract changes.
- **Relocate:** chuyển môi trường ảo hóa/cluster như một khối nếu công nghệ hỗ trợ mà không sửa app nhiều; semantics khác rehost trên VM.
- **Rebuild:** một số tổ chức tách việc viết lại hoàn toàn khỏi refactor; đây là quyết định chi phí/rủi ro lớn hơn.

Bài giới hạn trọng tâm ở **rehost, replatform, refactor**, nhưng khi khảo sát phải giữ lựa chọn **retain/retire/repurchase** trên bàn. Không nên refactor một app sẽ bị thay bằng SaaS sau sáu tháng, cũng không bắt buộc chuyển một hệ thống cần ở on-premises vì yêu cầu pháp lý.

## 4. Quyết định nên dựa trên ràng buộc nào?

| Trục đánh giá | Câu hỏi quyết định | Tín hiệu nghiêng về |
|---|---|---|
| **Deadline** | Có phải rời datacenter trong 2 tháng? | Rehost hoặc replatform nhẹ |
| **Độ ổn định chức năng** | App ít thay, ít nợ kỹ thuật? | Rehost |
| **Gánh nặng OS/runtime** | Tốn nhiều công patch VM/HA và muốn giảm? | Replatform |
| **Khả năng tương thích** | JDK, DB drivers, native libs, filesystem, sockets tương thích? | Tùy mức sửa |
| **Nhu cầu scale** | Cần scale riêng từng thành phần hay toàn monolith đủ? | Refactor khi coupling cản trở |
| **Dữ liệu** | DB rất lớn, ghi liên tục, RPO vài phút? | Đòi DTS/CDC + runbook riêng bất kể 3R |
| **Tính phụ thuộc** | Nhiều IP tĩnh, NFS, license, hardware dongle? | Cẩn trọng rehost; có thể retain |
| **Độ trưởng thành đội ngũ** | Có SRE, Kubernetes, CI/CD, domain-driven design? | Replatform/refactor cần năng lực cao hơn |
| **Bảo mật/tuân thủ** | Có thay đổi Region/cross-border, CA/KMS, data handling? | Có thể chặn bất kỳ 3R |
| **TCO** | Tổng chi phí 12–36 tháng gồm dual-run và vận hành? | Lựa chọn có lợi thực, không chỉ phí VM |
| **Reversibility** | Có thể rollback code/data/traffic hay không? | Rehost ít sửa thường dễ lùi hơn |
| **Business differentiation** | Phần này tạo lợi thế hay là hàng hóa? | Refactor cái lõi tạo giá trị, retain/replace phần khác |

Một điểm đáng chú ý: RTO 2 giờ và RPO 15 phút có thể quan trọng **hơn** mục tiêu “mọi app phải lên Kubernetes”. Nên phân tích availability/data path trước khi quyết định platform đích.

## 5. Bắt đầu bằng discovery và dependency map

Trước khi chọn 3R cần có inventory theo **business application**, không chỉ danh sách máy chủ. Một workload thường gồm nhiều đối tượng phụ thuộc.

~~~mermaid
flowchart LR
    U["Mobile / Browser / Partner API"] --> L["DNS / WAF / Load Balancer"]
    L --> J["Spring Boot monolith / Java service"]
    J --> DB["MySQL + scheduled jobs"]
    J --> FILE["NFS / file uploads / OSS"]
    J --> MQ["Message queue / callbacks"]
    J --> ID["LDAP / OIDC / Secrets"]
    J --> PAY["Payment / email / ERP external"]
    J --> LOG["Logs / Metrics / Traces"]
    DB --> BI["Reporting / ETL / batch"]
~~~

Đối với từng node, ghi:

1. Owner, criticality, maintenance window, SLA/SLO và production traffic theo giờ.
2. Hostname/IP, OS/JDK/framework versions, license, package manager, processes/systemd/cron, TLS/CA và ports.
3. CPU/memory/disk/IOPS/network p50/p95/p99, baseline/seasonality, burst và autoscaling constraints.
4. DB engine/version/size, schema, binlog/WAL, backup/PITR, replication lag, longest transaction.
5. Files/object sizes, số files nhỏ, data growth, path assumptions, metadata/ACL/encryption.
6. Các dependency **upstream/downstream**, traffic direction, payload shape, timeouts, retries và idempotency.
7. Session state/local cache, in-process scheduler, scheduled cleanup, ephemeral disk và distributed locks.
8. Business data semantics: order commit, payment callbacks, invoice upload, event publishing, reconciliation.
9. Access policies/roles, secret owners, IP allowlists, encryption keys, external partner connectivity.
10. Hạ tầng hạ nguồn cần khôi phục/di chuyển đồng bộ.

Một máy chủ có thể chứa **nhiều ứng dụng/DB/process**. Migrate một image máy nguyên vẹn sẽ giữ coupling đó. Ngược lại, tách cùng lúc nhiều thành phần tăng yêu cầu phối hợp switchover.

## 6. Cloud Migration Hub (CMH): lập kế hoạch, không phải “nút di chuyển tất cả”

**Cloud Migration Hub (CMH)** của Alibaba Cloud hỗ trợ khảo sát nguồn, nhóm tài nguyên, lập kế hoạch và theo dõi các migration tools. Tài liệu CMH 2026 định nghĩa **migration group** là nhóm tài nguyên chia sẻ đặc tính nghiệp vụ và là đơn vị quản lý tiến độ. Các task thực chuyển dữ liệu do SMC/DTS/công cụ chuyên biệt thực hiện; **CMH chủ yếu orchestration/visibility**.

Quy trình phù hợp:

1. Tạo phạm vi khảo sát được phê duyệt và xác định ai được xem hostnames/IP/topology/performance.
2. Thu thập inventory bằng chức năng CMH phù hợp hoặc nhập bảng dữ liệu đã duyệt.
3. Nhóm tài nguyên theo **business capability/dependency** thay vì chỉ theo subnet hoặc chủ cloud account.
4. Tạo migration plan theo wave; liên kết server/database/object storage tasks.
5. Ghi target architecture, owner, RPO/RTO, change window, rollback, acceptance evidence.
6. Theo dõi task statuses từ SMC/DTS, **vẫn phải làm business verification** sau mỗi task.
7. Cập nhật CMDB và inventory sau cutover, loại bỏ nguồn cũ theo quy trình riêng.

**Lưu ý tính năng đã thay đổi:** tài liệu CMH về **TCO Analysis** ghi tính năng và điểm truy cập đã bị **ngừng ngày 09/04/2026**. Không hướng dẫn người học bấm TCO Analysis như thể vẫn hoạt động. Có trang **Assessment Solution** cập nhật 2026 nhưng mô tả **đối chiếu chi phí AWS** và điều kiện research methods cụ thể; không suy ra mọi nguồn cloud đều tự tạo TCO report. Dùng **Pricing Calculator, bills và assessment procedure hiện được tài khoản hỗ trợ** cho cost model, xác minh console thực trước khi lập tài liệu triển khai.

## 7. Phân loại workload và chọn đơn vị migration

Một nhóm migration tốt cần có **boundary nghiệp vụ đủ độc lập**:

| Nhóm | Workload | Khả năng chọn | Lý do |
|---|---|---|---|
| A | Spring Boot API stateless trên VM, MySQL riêng | Rehost sớm hoặc SAE replatform | Dependency rõ, rollback dễ |
| B | Batch xuất báo cáo, chỉ đọc DB | Replatform/Spot/SAE jobs tùy edition | Có thể cắt độc lập, rủi ro thấp |
| C | Monolith có local disk, session, cron, 4 DB | Rehost trước rồi strangler dần | Khó chuyển thẳng container, blast radius lớn |
| D | Payment + fulfillment logic gắn chặt bảng chung | Refactor theo domain sau khi có outbox | Cần data consistency và contract design |
| E | Legacy Windows có COM/native libs | Phải khảo sát kỹ, có thể retain | Không mặc định SMC/Java container hỗ trợ |
| F | Công cụ báo cáo đã có SaaS tương đương | Repurchase hoặc retire | Không đáng viết lại chỉ để “cloud native” |

**Một wave migration không nhất thiết chỉ dùng một chiến lược.** Có thể rehost API, replatform database vào RDS, thay local files bằng OSS, và refactor riêng quy trình phát hóa đơn thành event-driven về sau. Đó thường là kế hoạch thực tế hơn một dự án “rewrite tất cả”.

## 8. Ma trận chấm điểm 3R có trọng số

Để tránh tranh luận cảm tính, nhóm dự án có thể chấm các phương án theo một mẫu thống nhất.

| Tiêu chí | Trọng số minh họa | Rehost | Replatform | Refactor |
|---|---:|---:|---:|---:|
| Đáp ứng deadline | 20% | 5 | 4 | 1 |
| Rủi ro migration thấp | 20% | 4 | 3 | 1 |
| Giảm công vận hành dài hạn | 20% | 2 | 4 | 5 |
| Năng lực scale/HA tương lai | 15% | 2 | 4 | 5 |
| Phù hợp năng lực đội Java/SRE | 10% | 5 | 3 | 2 |
| TCO 3 năm (lợi hơn = điểm cao) | 15% | 3 | 4 | 3 |
| **Tổng điểm có trọng số** | **100%** | **3,45** | **3,70** | **2,80** |

Các điểm số **giả định** (thang 1–5), không có tính chất khuyến nghị cho mọi dự án. Công thức:

\[
S_{\mathrm{strategy}}=\sum_i w_i\times s_i,
\quad \sum_i w_i=1
\]

Ví dụ replatform đạt 3,70 theo giả định nên được ưu tiên **để thử nghiệm**, chưa thể lập tức triển khai. Nếu compliance chặn platform, hoặc RTO không thể đáp ứng, đây là **hard gate**: phương án bị loại dù điểm cao. Nếu deadline là 30 ngày, có thể tăng trọng số deadline, lúc đó rehost vượt lên.

### 8.1. Không dùng một thang điểm để bỏ qua blockers

**Knockout constraints** (loại ngay hoặc cần biện pháp bổ sung):

- OS/CPU architecture không được target hỗ trợ.
- Windows SMC route không còn được hỗ trợ ở destination Region.
- Không có quyền hợp pháp chuyển dữ liệu sang Region mục tiêu.
- License không cho phép chạy trên cloud/virtualization mới.
- Không đạt RPO/RTO hoặc không có database restore/rollback path.
- Khóa KMS/CA/secret bị quản lý bởi bên thứ ba không thể di chuyển.
- App cần latency liên tục tới thiết bị on-premises và đường truyền không đạt.
- Cần mở inbound Internet trái chính sách bảo mật để migration tool chạy.

Hãy **giải blocker** trước, không cố nâng điểm phương án để làm bảng đẹp.

## 9. Rehost: chuyển workload gần như nguyên trạng sang ECS

Mục tiêu rehost là **thay địa điểm chạy** nhưng giữ OS image, package, service/runtime và phần lớn cấu hình ứng dụng. Alibaba Cloud **Server Migration Center (SMC)** hỗ trợ chuyển từ physical servers, VMware/Xen/KVM/Hyper-V và một số cloud khác sang **ECS image/instance** theo điều kiện sản phẩm.

~~~text
On-premises / Third-party VM
  | SMC: import source → drill → full copy → incremental copy
  v
Alibaba Cloud ECS (custom image hoặc destination instance)
  | verify boot, network, data, Java, application probes
  v
ALB / DNS cutover
~~~

### 9.1. Lợi ích rehost

- Thường là đường ngắn nhất để đáp ứng deadline **rời hạ tầng cũ**.
- Ít phải đổi code, API contracts và DB schema.
- Hỗ trợ một số ứng dụng có OS-level dependencies/legacy native libs.
- Dễ đối chiếu cùng workload trước/sau migration khi giữ platform tương tự.
- Có thể làm **bước trung gian** để đánh giá và refactor sau.

### 9.2. Chi phí và nợ kỹ thuật còn nguyên

- Người vận hành vẫn vá OS/JDK, harden SSH/RDP, quản lý cron, backup, filesystem, capacity và HA.
- Server vẫn có local state/sessions, static IP assumptions và single-point-of-failure.
- Legacy OS bị EOL không tự trở thành được hỗ trợ chỉ vì ở ECS.
- Một máy chạy nhiều app giữ coupling và khó scale từng thành phần.
- Rehost DB cùng server vào ECS có thể khiến ứng dụng **chưa hưởng lợi từ managed RDS**.

**SMC migration không tự biến Java app thành stateless hoặc container-ready.** Nếu có mục tiêu dài hạn cloud-native, đưa replatform/refactor vào backlog có owner thay vì tuyên bố dự án hoàn tất sau khi VM boot lên.

## 10. Quy trình SMC rehost có kiểm soát

Theo tài liệu SMC cập nhật 28/10/2026:

1. **Prepare:** chọn destination Region/Zone, VPC/vSwitch, SG, ECS family, disk size, operating system compatibility, backup and rights.
2. **Import source:** sử dụng activation code/SMC client hoặc phương thức import được hỗ trợ, từ host được phân quyền.
3. **Migration drill:** đánh giá prerequisites/risks và xử lý critical warnings.
4. **Full data migration:** chuyển system/data disks, khởi tạo image/instance tương ứng.
5. **Incremental migration:** đồng bộ thay đổi sau lần full theo window và khả năng mode; điều này có thể giảm thời gian final cutover.
6. **Test target:** boot, disk mount, network, application startup, systemd/crontab, JDK, ports và external dependencies.
7. **Quiesce writes:** dừng hoặc hạn chế các thao tác ghi chưa được bảo vệ bằng cơ chế đồng bộ cuối.
8. **Final sync/cutover:** chuyển ALB/DNS/tải vào ECS đích sau khi consistency và health đạt.
9. **Observe:** so SLI/error, RDS/OSS connectivity, security, cost và stability.
10. **Decommission source** chỉ sau acceptance, retention và approval.

SMC là dịch vụ **không tính phí riêng cho tác vụ migration** trong tài liệu hiện tại, nhưng có thể tạo ECS intermediate instances, snapshots, disks và network resources **phát sinh phí**. Không coi “SMC free” = migration cost zero.

### 10.1. Giới hạn Windows/Region đặc biệt quan trọng

Theo SMC docs 28/10/2026, **SMC ngừng hỗ trợ migration Windows servers tới destination instances ở Alibaba Cloud Regions ngoài Trung Quốc đại lục kể từ 23:59 UTC+8 ngày 30/11/2025**. Vì vậy tài liệu hoặc checklist cũ nói “bất kỳ Windows VM nào cũng đưa lên ECS bằng SMC tại Singapore/Vietnam-adjacent Regions” là sai. Cần đánh giá lựa chọn khác với kiến trúc sư/support/OS vendor, hoặc giữ workload phù hợp tại nguồn.

Lưu ý trên là giới hạn **đường migration cụ thể của SMC**, không phải kết luận rằng Alibaba Cloud ECS nói chung không hỗ trợ Windows ở các Region đó.

### 10.2. Network của SMC

Tài liệu SMC cho phép migration qua **Internet** hoặc **VPC/private network** theo điều kiện. Nguồn cần truy cập endpoints/ports dùng bởi SMC, và đích phải cho phép đường data transfer. Với Internet, đánh giá firewall, public IP/cost, transport security và dữ liệu nhạy cảm; với private network, cần kết nối VPC từ on-premises/third-party cloud (ví dụ Express Connect/CEN/VPN tùy thiết kế).

**Không mở 0.0.0.0/0 các ports tạm rồi quên đóng.** Xây firewall allowlist/temporary SG riêng, xác thực tool download và audit credentials. Một test ping thành công không bảo đảm SMC data channel chạy được hoặc đủ throughput.

## 11. Khi nào **không** nên rehost trực tiếp?

Một số anti-fit:

| Vấn đề | Vì sao rehost yếu | Giải pháp xem xét |
|---|---|---|
| OS EOL/unsupported, CVE nghiêm trọng | Di chuyển vẫn giữ risk | Replatform OS/runtime hoặc retain có cô lập tạm |
| DB local với dữ liệu lớn và RPO rất nhỏ | Server image copy không bảo đảm DB transaction-consistent | DTS sang RDS, kiểm soát binlog/cutover |
| JVM dùng local files như shared state | Nhiều ECS instance không share dữ liệu | OSS/NAS theo semantics, app changes |
| Service discovery dùng IP hard-code | IP VPC/ECS khác, dễ timeout | DNS/Nacos/Service discovery |
| Cron chạy trên mọi replica | Scale-out gây job chạy trùng | Scheduler/leader election/distributed lock |
| Session chỉ lưu trong memory | Load balance làm login mất | Stateless sessions/token/Redis khi phù hợp |
| License gắn MAC/hardware ID | ECS image mới không được phép chạy | Xác minh ISV license trước |
| Rất cần scale theo sự kiện | ECS 24/7 có thể tốn tiền | SAE/FC/event-driven replatform |
| Refactor cần thay schema lớn | Giữ legacy schema không giải quyết root cause | Wave refactor riêng với data strategy |

Không refactor mọi thứ cùng một đợt rehost khi **chưa có observability/rollback**. “Rehost first, optimize later” là chiến lược hợp lý nếu có **kế hoạch và deadline cho giai đoạn sau**, không phải lý do bỏ qua technical debt mãi mãi.

## 12. Replatform: thay tầng chạy, giữ phần lớn nghiệp vụ

Replatform có thể là:

1. Java JAR trên VM → **SAE** Java runtime, để managed platform xử lý deployment, scaling, monitoring.
2. Java JAR → OCI container trên **ACK**, với ACR, Kubernetes Deployment/Service/Ingress.
3. MySQL tự quản → **RDS MySQL** (managed backup, HA, patching trong phạm vi dịch vụ).
4. Thư mục upload local/NFS → **OSS** hoặc NAS; refactor path access khi cần.
5. Cron/systemd → scheduler được quản lý hoặc Kubernetes CronJob, có idempotency.
6. Config files chứa password → configuration/secret management của nền tảng.
7. Self-managed service registry/queue → Nacos/MSE/Message Queue theo yêu cầu ứng dụng.

Mức sửa **ít hơn refactor kiến trúc nghiệp vụ**, nhưng cần test khác biệt runtime/mạng/storage/capacity. “Không sửa dòng code nào” chỉ có thể xảy ra nếu workload đã thiết kế phù hợp platform đích.

### 12.1. Replatform không phải chọn nhiều dịch vụ càng tốt

Di chuyển MySQL tự quản sang RDS, app sang ACK, cache sang Tair và event bus sang RocketMQ trong một đêm làm tăng blast radius và khó xác định nguyên nhân sự cố. Ưu tiên **tách migration theo dependency waves**, ví dụ database first rồi app platform, hoặc app stateless first nếu database có thể truy cập an toàn trong giai đoạn hybrid.

## 13. Replatform Java/Spring Boot sang SAE

**Serverless App Engine (SAE)** hỗ trợ triển khai Java application qua **JAR/WAR package hoặc container image**, không cần tự quản Kubernetes cluster/nodes. Tài liệu SAE cập nhật 09/2026 mô tả runtime Java cho Spring Boot/Dubbo, cấu hình namespaces, vSwitch, security groups, environment variables, startup command và health checks.

**Khi phù hợp:**
- Spring Boot stateless REST API, background workers/microservices có cấu hình triển khai đơn giản.
- Team muốn giảm vận hành node, Kubernetes add-ons và cluster upgrades.
- Đã có pipeline build JAR, có thể externalize config/secrets và logs.
- Sẵn sàng kiểm thử scaling, cold/warm behavior, startup, network và downstream RDS/OSS.

**Cần kiểm tra trước:**
- JDK runtime/edition, memory, port binding, startup time, sidecar/extension needs.
- Service discovery: Spring Cloud Eureka/Consul/Nacos versions và compatibilities.
- Session, file uploads, local temp directories, scheduled jobs.
- VPC/vSwitch/SG/ALB/CLB integration, public ingress, NAT/egress nếu cần.
- Observability, graceful shutdown, availability constraints và phí dịch vụ.
- Không suy ra mọi tính năng SAE edition đều được cấp miễn phí.

### 13.1. Khởi chạy Spring Boot JAR

~~~bash
# Ví dụ trên CI runner; không chứa cloud credentials.
./mvnw -B -ntp clean verify
java -jar target/order-api.jar \
  --spring.profiles.active=staging
~~~

Đoạn trên chỉ kiểm tra artifact JAR phía local/CI. Trong SAE, **chọn Java runtime đúng phiên bản, upload JAR/WAR hoặc container image, cấu hình startup command, env/secret refs và health probes** bằng giao diện/API được hỗ trợ. Không copy lệnh `java -jar` vào một dịch vụ không có JDK phiên bản tương thích.

### 13.2. Spring Cloud migration có thêm rủi ro registry

Tài liệu SAE 04/2026 mô tả một cách chuyển Spring Cloud bằng **dual-registration/dual-subscription**, khi ứng dụng trước và sau migration cùng tồn tại. Cách này **phụ thuộc version/dependencies/service registry** và có prerequisites như application stateless, không gọi nhau bằng IP tĩnh và hạ tầng discovery phù hợp. Không áp một dependency migration cũ cho Spring Boot 3/Spring Cloud đời mới mà chưa kiểm tra compatibility matrix.

Khi có registry split, từng service có thể gọi nhầm instance source/target, dẫn đến double processing/latency cao. Cần trace caller/callee theo version, route và endpoint trước khi final cutover.

## 14. Replatform sang ACK: điều gì thay đổi so với VM?

Containerizing Java phục vụ **chuẩn hóa artifact/rollout**, nhưng migration thành công cần sửa các giả định về host.

~~~mermaid
flowchart LR
    SRC["Spring Boot jar + Dockerfile"] --> CI["CI: tests / SBOM / scan"]
    CI --> ACR["Alibaba Cloud Container Registry"]
    ACR --> DEP["ACK Deployment / Pod"]
    DEP --> SVC["Kubernetes Service / ALB Ingress"]
    DEP --> DB["RDS MySQL"]
    DEP --> OSS["OSS"]
    DEP --> OBS["ARMS / SLS / Prometheus"]
~~~

### 14.1. Dockerfile minh họa Java 17

~~~dockerfile
# Ví dụ học tập: base image được pin digest và scan trong production.
FROM eclipse-temurin:17-jre
WORKDIR /app

# Giả định JAR đã build ở CI và được đặt tại target/order-api.jar.
COPY target/order-api.jar /app/app.jar

USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["java", "-XX:MaxRAMPercentage=70.0", "-jar", "/app/app.jar"]
~~~

Giới hạn:
- Đây không phải toàn bộ production hardening; cần base image digest, CVE scan, read-only filesystem khi tương thích, Kubernetes securityContext, non-root file ownership, CA trust, secrets và resource limits.
- Không copy `.env`, AccessKey, keystore private key hoặc data directories vào container image.
- JDK 17 và framework/library versions phải tương thích khi thay runtime/OS libc.
- Nếu JAR cần ghi tại `/app`, chạy non-root/read-only sẽ thất bại; chuyển temp/data sang mounted writable path được quản lý.

### 14.2. Probe, resource limits và shutdown

~~~yaml
# Trích đoạn Pod template để minh họa, không phải manifest hoàn chỉnh.
containers:
  - name: order-api
    image: registry.example.invalid/shop/order-api@sha256:REPLACE_WITH_DIGEST
    ports:
      - containerPort: 8080
    resources:
      requests:
        cpu: 250m
        memory: 512Mi
      limits:
        cpu: "1"
        memory: 1Gi
    startupProbe:
      httpGet:
        path: /livez
        port: 8080
      failureThreshold: 30
      periodSeconds: 2
    readinessProbe:
      httpGet:
        path: /readyz
        port: 8080
      periodSeconds: 5
      failureThreshold: 3
~~~

Spring Boot Actuator cần hỗ trợ và expose `/livez`, `/readyz` tương ứng (ví dụ `management.endpoint.health.probes.add-additional-paths=true` ở phiên bản hỗ trợ). **Readiness pass chỉ chứng minh instance có thể nhận traffic ở mức probe**, không tự bảo đảm nghiệp vụ đặt hàng/DB/OSS chính xác.

### 14.3. SMC containerized migration không đồng nghĩa refactor

Alibaba Cloud có tính năng **SMC containerized migration**, chuyển nguồn server/application thành container images, đẩy lên **ACR** và triển khai **ACK**. Tài liệu 08/2026 mô tả cả **machine-level** và **application migration mode**. Đây là điểm khởi đầu **replatform**, không tự giải quyết các anti-pattern: mutable filesystem, session local, OS daemons, hardcoded IP, secrets trong image hoặc business transaction coupling. Phải đánh giá image tạo ra và tối ưu Dockerfile/runtime về sau.

## 15. Refactor: khi nào thay kiến trúc có ý nghĩa?

**Refactor/re-architect** thay đổi cách hệ thống phân chia domain, lưu dữ liệu và phối hợp request/event. Không nên coi “microservices” là mục tiêu tự thân.

Phù hợp khi:

- Một module nghiệp vụ cần phát hành/scale độc lập, nhưng monolith hiện gây deploy toàn hệ thống.
- Coupling DB/data khiến mỗi sửa đổi nhỏ có rủi ro regression rộng.
- Team có test, observability và ownership đủ mạnh để quản các service contracts.
- Có yêu cầu availability/security isolation/tenant separation khó thực hiện trên host chung.
- TCO dài hạn của kiến trúc mới có cơ sở, không chỉ dựa vào hình ảnh cloud native.

Không phù hợp khi chỉ có 2 developer, ứng dụng ít thay và deadline migration cực ngắn, hoặc chưa có **test coverage, deployment automation, domain boundary**. Trong các trường hợp đó, bước **modularize monolith trước** thường an toàn hơn tách hàng chục services.

### 15.1. Refactor theo business capability

| Nhóm nghiệp vụ | Đầu vào/đầu ra | Quyền sở hữu dữ liệu | Chỉ nên tách khi |
|---|---|---|---|
| Order | Create/cancel/status order API | Orders và trạng thái vòng đời | Có API contract rõ, transaction rules |
| Billing | Invoice/payment record | Invoice/payment ledger | Idempotency và audit được chứng minh |
| Inventory | Reserve/release stock | Inventory and reservations | Race condition/consistency được giải quyết |
| Notification | Email/SMS/webhook | Delivery attempts | Chấp nhận eventual consistency, DLQ/retry |
| Reporting | Materialized views/analytics | Read replicas/data marts | Được quản lý lag và data freshness |

Tách business capability không đồng nghĩa cắt table theo một tiêu chí kỹ thuật ngẫu nhiên. Nếu hai services cùng ghi một bảng transaction lớn không có ownership, có thể tạo **distributed monolith** còn khó vận hành hơn.

## 16. Strangler pattern: refactor từng phần, không big-bang

Một cách chuyển đổi thường an toàn hơn là **strangler fig pattern**: giữ hệ thống cũ vận hành, chuyển từng endpoint/business capability qua dịch vụ mới, đo rồi mở rộng.

~~~mermaid
flowchart LR
    CLI["Clients"] --> GW["API Gateway / ALB routing"]
    GW -->|"Legacy routes"| OLD["Monolith trên ECS"]
    GW -->|"/invoices/**"| NEW["Invoice service trên SAE/ACK"]
    OLD --> DB["Legacy RDS/schema"]
    NEW --> NDB["Invoice-owned store"]
    OLD -. "Outbox / API contract" .-> NEW
    GW --> OBS["Routing telemetry"]
~~~

Quy trình:

1. Đặt API facade/routing layer trước monolith với contract rõ.
2. Chọn capability nhỏ, ít coupling nhưng có business value (ví dụ gửi thông báo).
3. Xây service mới theo API/events/authorization/observability yêu cầu.
4. Dùng anti-corruption layer để chuyển đổi model thay vì cho cả hai hệ đọc/ghi tự do cùng bảng.
5. Mirror/read-only shadow khi an toàn, kiểm tra functional equivalence và latency.
6. Canary route một tenant/cohort nhỏ, đo error/business invariants.
7. Mở rộng traffic; giữ rollback route và data compatibility.
8. Chỉ xóa legacy module sau khi không còn clients/dependencies và đã qua thời gian retention.

**Tránh shadow writes không kiểm soát:** sao chép request tạo thanh toán/order sang cả hai bên sẽ tạo giao dịch trùng. Shadow traffic chỉ an toàn khi các side effects được cô lập hoặc mô phỏng.

## 17. Thiết kế dữ liệu khi refactor: tránh distributed transaction ảo

Trong monolith, `@Transactional` có thể bao nhiều bảng trong **một RDS database**. Khi tách Order/Billing thành hai services/DB, một annotation không còn đảm bảo atomicity across services.

Một workflow thực tế:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant D as RDS Order DB
    participant Q as Message Queue
    participant B as Billing Service
    C->>O: POST /orders (idempotencyKey)
    O->>D: Transaction: order + outbox
    D-->>O: Commit
    O-->>C: Accepted/Created
    O->>Q: Outbox relay publishes OrderCreated
    Q->>B: At-least-once delivery
    B->>B: Inbox/dedup + business transaction
    B-->>Q: Ack after durable processing
~~~

Các nguyên tắc:

- **Transactional outbox** ghi order và event intent trong cùng DB transaction; producer relay gửi event có retry.
- **Idempotent consumers/inbox** bảo đảm message gửi lại không tạo payment/invoice trùng.
- **Business saga/compensation** xử lý quy trình dài không thể atomic; không tự gọi “distributed transaction” chỉ vì có message queue.
- **Schema/versioned events** giữ backward compatibility khi old/new services đồng tồn tại.
- **Ordering và exactly-once** phải được chứng minh theo semantics sản phẩm/broker và nghiệp vụ; không mặc định mọi MQ đảm bảo.
- Khi rollback code, **event schema và dữ liệu mới** có thể không tương thích với phiên bản cũ.

Refactor không tự cải thiện reliability nếu thiếu giao thức và công cụ vận hành cho các luồng bất đồng bộ.

## 18. Chọn dữ liệu đích: RDS, OSS và lưu trữ khác

| Nguồn | Đích phổ biến | Chiến lược thay đổi | Điều cần kiểm chứng |
|---|---|---|---|
| MySQL VM | **ApsaraDB RDS for MySQL** | Replatform data tier | Version, extensions, stored procedures, users, replication |
| Oracle/SQL Server | RDS tương thích hoặc PolarDB variant | Replatform hoặc refactor DB | Dialect/PLSQL, types, features, license, app queries |
| Local files | **OSS** object storage hoặc NAS | Replatform storage | POSIX semantics, rename/append, atomicity, ACL |
| Redis self-managed | Tair/Redis managed | Replatform cache/data | Persistence, eviction, TTL, command compatibility |
| VM scripts/cron | Kubernetes CronJob, SAE scheduled jobs hoặc scheduler | Replatform process | Time zone, exactly-once/idempotency, concurrency |
| Monolith DB shared tables | Database-per-service/domain stores | Refactor data ownership | Consistency, migrations, APIs/events |
| File upload web paths | OSS presigned URLs + RAM/STS policy | Replatform & selective refactor | Auth, object naming, CORS, TTL, security |
| Local logs | SLS/ARMS | Replatform observability | PII redaction, trace IDs, retention/cost |

**OSS không có POSIX filesystem semantics** như NFS. Một Java app dùng `Files.move(...)` như atomic rename hoặc mở file nhiều lần để append không thể chỉ thay NFS path bằng OSS URL. Phải xác định object model và update workflow. Với **NAS**, vẫn cần xem throughput, mount/network, IAM và file locks.

## 19. DTS: chuyển database là một dự án độc lập với chuyển máy

**Data Transmission Service (DTS)** hỗ trợ một số cặp source/destination database với các pha **schema migration, full data migration, incremental data migration**. Tài liệu chính thức 2026 cảnh báo nếu chỉ dùng full data migration trong khi source tiếp tục ghi, dữ liệu phát sinh sau snapshot không tự đến đích. Muốn downtime thấp thường cần đủ **schema + full + incremental** theo topology hỗ trợ.

~~~text
Source DB (primary)
  | Schema migration
  | Full data copy (historical rows)
  | Binlog/WAL incremental changes
  v
Target RDS / compatible DB
  | DTS precheck + lag monitoring + validation
  v
Freeze writes → wait catch-up → cutover JDBC endpoint
~~~

### 19.1. Các bước quan trọng

1. Kiểm tra engine/version/Region compatibility của cặp source/target trong **DTS migration scenarios**.
2. Tạo RDS target với storage/compute/HA/backup/TLS phù hợp, account tối thiểu.
3. Bật binlog/WAL/log retention/privileges theo prerequisite, chọn transfer network được phép.
4. Chạy **DTS precheck**, xử lý warning; không bấm Ignore với cảnh báo có thể gây mất dữ liệu.
5. Chọn schema/full/incremental theo RPO và business cutover window.
6. Theo dõi CPU/QPS/IOPS của source/target và migration throughput; throttle khi cần.
7. Kiểm tra row counts, sums, checksums, FK/business invariants và những object ngoài tables (users, procedures, events, triggers).
8. Khi incremental lag đạt ngưỡng, dừng nguồn ghi/quiesce, đợi sync cuối và đối soát.
9. Đổi JDBC endpoint/config/secret của Java; restart/refresh connection pools, probe query/transaction.
10. Khi target bắt đầu nhận writes, **ngăn DTS tiếp tục ghi đè target** theo runbook của sản phẩm, sau đó mới mở traffic hoàn toàn.

### 19.2. Không dual-write tùy tiện hai DB

DTS docs nêu writes ngoài DTS vào bảng đang sync ở đích **có thể bị ghi đè hoặc gây conflict**. Vì vậy không tự đưa 50% traffic Java ghi source, 50% ghi target trong giai đoạn incremental khi chưa thiết kế ownership và conflict resolution. Mô hình thường an toàn hơn là **một writer duy nhất**, quiesce ngắn ở cutover và kế hoạch reverse sync riêng nếu cần rollback sau khi target đã nhận writes.

### 19.3. DTS completion không đủ chứng minh DB migration

Cần xem thêm:
- Accounts, roles, grants, character set/collation, timezone.
- AUTO_INCREMENT, sequences, triggers, events, stored routines.
- SQL mode và dialect giữa engine versions.
- JDBC connector properties, TLS/CA hostname validation, Hikari pool settings.
- Query plans/indexes và p95 dưới tải thực.
- DB backup/PITR, data retention và DR policy của target.
- Source → target consistency của business nghiệp vụ, không chỉ schema.

## 20. Chuyển files/object storage bằng Data Online Migration

**Data Online Migration** hỗ trợ chuyển dữ liệu từ external object storage/file systems/inventory hoặc giữa OSS buckets về **Alibaba Cloud OSS**. Có thể tạo migration task bằng source/destination address, theo dõi progress/speed và giới hạn transmission theo tùy chọn sản phẩm.

Quy trình gợi ý:

1. Kiểm kê tổng bytes, số objects, size distribution, storage class, prefixes, checksums và metadata.
2. Tạo OSS bucket đích với Region, encryption, versioning, lifecycle và RAM/bucket policy chuẩn.
3. Tạo read-only source credentials, target role ít quyền, giới hạn egress & public exposure.
4. Chạy thử một prefix sandbox, so count/size/hash/content-type/user metadata.
5. Bật initial copy, theo dõi errors/throttling/QPS, source egress cost.
6. Xác định workflow **delta sync hoặc freeze writes** cho objects phát sinh trong lúc chuyển.
7. Tránh `overwrite existing files` nếu không muốn ghi đè object đích cùng key.
8. Đối chiếu ACL/object metadata/encryption/versions/ETag semantics và signed URL changes.
9. Chuyển app config/OSS endpoint, service RAM/STS, CORS/CDN origin và presigned URL logic.
10. Giữ nguồn một thời gian rollback/verification, xóa theo retention/approval.

**Quan trọng:** một migration task Completed không bảo đảm mọi object còn nguyên vẹn nếu source tiếp tục thay đổi hoặc overwrite policy không đúng. Tài liệu **Data Online Migration** lưu ý source provider có thể tính **Internet outbound fees** và tác vụ migration sử dụng tài nguyên nguồn/đích, ảnh hưởng performance. Không tính cost chỉ bằng giá OSS storage mới.

### 20.1. Đừng nhầm với OSS SRR/CRR

- **Data Online Migration:** thường dành cho external provider/source khác, hoặc job chuyển dữ liệu tới OSS.
- **OSS Same-Region Replication (SRR):** replicate giữa buckets cùng Region theo hỗ trợ.
- **OSS Cross-Region Replication (CRR):** replicate objects giữa buckets khác Region theo rule/latency.
- **ossutil:** hữu ích cho copy script theo mục tiêu/quy mô phù hợp, có retry.
- **Cloud Backup:** tạo recovery points theo retention, không tự tương đương streaming object replication.

Chọn công cụ theo **nguồn, Region, cơ chế dữ liệu tăng dần, quyền, latency, rollback và chi phí**.

## 21. Mạng hybrid: migration không chỉ là copy bytes

Trong một giai đoạn chuyển dần, ứng dụng nguồn và đích có thể cần liên lạc với nhau:

~~~mermaid
flowchart LR
    DC["On-prem / Third-party cloud"] -->|"VPN / Express Connect / Interconnect"| VPC["Alibaba Cloud VPC"]
    VPC --> ECS["ECS/ACK/SAE"]
    ECS --> RDS["RDS internal endpoint"]
    ECS --> OSS["OSS internal endpoint"]
    ECS --> ALB["ALB / API Gateway"]
    USERS["Internet clients"] -->|"DNS/TLS"| ALB
~~~

Cần thiết kế:

- IP CIDR **không trùng lặp** giữa on-prem và VPC, route tables/CEN/VPN/Express Connect.
- DNS và service discovery; không assume hostname vẫn resolve như ở datacenter.
- Security groups, NACLs, Cloud Firewall, egress filters và target allowlists.
- NAT/public egress nếu app gọi SaaS/partner, static source IP nếu đối tác yêu cầu.
- Internal vs public endpoints RDS/OSS: region, TLS cert, RAM/STS, routing và chi phí.
- ALB/NLB/CLB, load balancer health, connection draining, sticky session.
- Latency, MTU, packet loss, bandwidth và data transfer charges.
- Cross-border/data residency compliance trước khi mở kết nối dữ liệu.
- Private CA/KMS/Secrets Manager; credential rotation khi thay service identity.

Nếu Java app mới ở Region A nhưng database vẫn on-prem, mỗi transaction có thể tăng RTT nhiều lần. **Một ping 20 ms không có nghĩa HTTP p95 chỉ tăng 20 ms**: request có thể gọi DB 10 lần tuần tự khiến latency tăng đáng kể. Cần trace thực.

## 22. Identity, secrets và compliance trong ba chiến lược

| Chủ đề | Rehost | Replatform | Refactor |
|---|---|---|---|
| Instance identity | ECS RAM role thay static AccessKey | Workload identity/SAE role/ACK integration | Identity per service/tenant |
| Secret management | Dời password khỏi local file/image | KMS/Secrets Manager/secure volume/env reference | Rotation per service, secret scoping |
| Network access | SG/port hardening VM | Namespace/network policy/ingress | Zero-trust service-to-service auth |
| TLS | Public HTTPS và backend encryption | TLS/mTLS per hop và managed endpoints | Per-service peer identity, authZ |
| Audit | ActionTrail/OS logs | SLS/ARMS/cluster audit | Business event and identity audit |
| Data | Backup/restore local/stateful | RDS/OSS encryption, cross-region plans | Domain data ownership, contract governance |
| Compliance | Host/OS/license checks | Region/managed service feature checks | Threat-model per new trust boundary |

Migrate không có nghĩa cấp cho bot/CI **AliyunECSFullAccess/AliyunRDSFullAccess** dài hạn rồi bỏ quên. Dùng RAM roles quyền tối thiểu, phân biệt người chạy SMC/DTS/OSS migration và người vận hành application. Không ghi source credential, DB password, KMS key hay temporary STS token vào Git/issue/chat logs.

**Dữ liệu nhạy cảm:** trước khi chuyển sang Region/nhà cung cấp mới, kiểm tra hợp đồng, data residency, retention, right-to-delete và logging policy. Thực hiện mã hóa in transit/at rest và verify restore bằng identity ở đích.

## 23. Java application readiness checklist trước replatform/refactor

Các vấn đề thường lộ ra khi bỏ máy chủ cố định:

| Hiện trạng | Tác động ở SAE/ACK | Cần thay đổi |
|---|---|---|
| App lưu sessions trong RAM | Scaling/rolling làm mất login | Token/stateless session hoặc external store |
| Ghi file tại `/opt/app/uploads` | Pod/container có thể bị thay | OSS/NAS/persistent volume theo semantics |
| Cron trong mỗi JVM | Scale replica gây chạy trùng | Dedicated job, leader election, distributed locking |
| Hardcoded DB IP | Endpoint thay khi RDS target mới | DNS/config và secret management |
| Không có readiness | Load balancer gửi request trước startup | Actuator readiness + startupProbe |
| Không graceful shutdown | In-flight orders bị cắt khi rollout | Shutdown hook, drain, retries/idempotency |
| JVM heap được set theo host cũ | Container OOMKilled hoặc GC chậm | Cgroup-aware sizing, memory limits và load test |
| App gửi email/notify khi khởi động | Canary/test tạo side effect | Feature flags và sandbox integrations |
| SQL dùng vendor-specific function | Đổi engine/major version lỗi | Test dialect, integration, migration dry run |
| File locks/append trên NFS | OSS object API không thay thế trực tiếp | Thiết kế object versioning/append workflow |
| Static AccessKey trong properties | Leak qua image/repo | RAM role/STS/Secrets Manager |
| Mọi service chung một DB user | Rights rộng, audit kém | Least privilege service accounts/roles |

**Containerizing không loại bỏ nhu cầu capacity planning.** ACK node requests/limits, RDS Hikari connection budget, ALB metrics, SLS logs và ARMS tracing có ảnh hưởng trực tiếp tới availability/cost.

### 23.1. Spring Boot profile cấu hình thông qua môi trường

~~~yaml
spring:
  datasource:
    url: "${DB_JDBC_URL}"
    username: "${DB_USERNAME}"
    password: "${DB_PASSWORD}"
  lifecycle:
    timeout-per-shutdown-phase: 30s

server:
  shutdown: graceful

management:
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
~~~

Đây là cấu hình **minh họa**; cần secret injection, TLS JDBC, pool timeout, Spring Boot version, actuator dependency, public/private endpoint và security context phù hợp. Không commit `DB_PASSWORD` giá trị thật. Một service có thể dùng RAM roles cho API cloud, nhưng RDS JDBC account/DB privileges vẫn cần cơ chế authentication phù hợp; RAM role không tự thay thế MySQL password cho mọi trường hợp.

## 24. Chất lượng migration: SLI, SLO và các điều kiện acceptance

Một migration task thành công ở hạ tầng nhưng business bị lỗi là thất bại. Thiết kế acceptance theo **nhiều tầng**:

| Tầng | Bằng chứng | Ngưỡng ví dụ |
|---|---|---|
| Infrastructure | ECS/Pod/SAE app ready, network/TLS, capacity | Không có resource Critical |
| Runtime | JVM startup/GC/heap, error logs, connection pools | OOM=0, pool pending trong budget |
| HTTP/API | 5xx, p95/p99, retries, timeouts | p95 không tăng quá 20% so baseline |
| Database | DTS lag, row count/checksum/constraints, slow SQL | Lag < 5s trước final freeze theo runbook |
| Object storage | File/object counts, checksum, metadata, URLs | 100% critical prefixes verified |
| Security | RAM least privilege, CA validation, API permissions | Không có unapproved public exposure |
| Business | Số orders thành công, unique payment, invoice và queue events | Không mất/nhân đôi giao dịch |
| Operations | Alert/backup/restore drills, on-call, cost allocation | Owner nhận alert, restore test PASS |
| Financial | Run-rate/dual-run/traffic fees | Nằm trong agreed budget |

Các ngưỡng là **ví dụ**, không phải SLO bắt buộc Alibaba Cloud. Với p95 trước 250 ms, ngưỡng “không quá 20%” nghĩa p95 đích ≤ 300 ms trong cùng route, thời điểm tải và sample size hợp lệ. Nếu production source đang lỗi chung, không thể chứng minh new release tốt chỉ bằng absolute SLO; cần so relative version và business outcomes.

### 24.1. Synthetic tests có kiểm soát

- Dùng test tenant, data giả và idempotency key riêng.
- Test đăng nhập/authorization, tạo đơn, tải invoice OSS, hủy đơn và event processing.
- Không tạo thanh toán thật hoặc gửi email/SMS khách hàng thật.
- Kiểm tra negative cases: expired token, wrong tenant, DB failover, OSS AccessDenied, queue retry.
- Test lúc baseline và sau cutover, ghi release ID/trace IDs/commit SHA.
- Cleanup dữ liệu test theo chính sách, không xóa object production.

## 25. Cutover không mất dữ liệu: một writer, snapshot và đồng bộ cuối

Một bản kế hoạch cutover an toàn phải chỉ rõ **source of truth** và điểm cuối cùng còn writes.

~~~mermaid
sequenceDiagram
    participant B as Business Clients
    participant S as Source Java/DB
    participant M as DTS/Storage Migration
    participant T as Target Java/RDS/OSS
    B->>S: Live traffic trước cutover
    S->>M: Source changes
    M->>T: Full + incremental copies
    Note over S,T: Verify lag and consistency
    B->>S: Quiesce/maintenance; stop new writes
    S->>M: Final transaction/log watermark
    M->>T: Catch up to watermark
    Note over T: Business validation
    B->>T: Redirect traffic / new JDBC / DNS
    Note over T: Target becomes primary writer
~~~

### 25.1. Cutover checklist

1. Chọn maintenance window và người có quyền **Go/No-Go**.
2. Giảm DNS TTL trước theo thời gian hợp lý, không giả định clients tuân TTL tuyệt đối.
3. Xác minh RDS target/storage/OSS ready và đủ quotas/KMS/roles.
4. Dừng/đóng băng writes ở nguồn, drain workers/cron/consumers, lưu checkpoint.
5. Đợi DTS incremental lag, object copy delta và event queues đạt tiêu chí.
6. Chạy checksum/business invariants với scope quan trọng; xử lý differences trước khi mở target.
7. Chuyển app config/Secrets/DNS/ALB routing tới target; refresh connection pools.
8. Mở writes ở target **một lần**; bảo đảm nguồn không tiếp tục nhận writes.
9. Quan sát lỗi/latency/security/business trong acceptance window.
10. Nếu không đạt, xử lý rollback theo hướng dữ liệu đã đổi; không chỉ đổi DNS.

### 25.2. Vì sao dual-write nguy hiểm?

Ghi cùng transaction vào MySQL source và RDS target bằng hai calls không tạo atomic transaction. Một call có thể thành công, call kia timeout; retry tạo duplicate hoặc ghi đảo thứ tự. Khi vừa có DTS incremental vừa có app writes vào đích, còn có nguy cơ **DTS ghi đè dữ liệu ở target**. Chỉ sử dụng dual-write nếu đã thiết kế idempotency/conflict resolution, transactional outbox và orchestration rõ ràng.

## 26. Rollback và failback khác nhau ở trạng thái dữ liệu

| Sự cố | Cách phục hồi có thể dùng | Điểm cần lưu ý |
|---|---|---|
| Rehost ECS target không boot | Trả traffic về source nếu source còn nguyên và chưa nhận trạng thái không đồng bộ | Không xóa source sớm |
| SAE/ACK version mới lỗi nhưng DB không đổi | Deploy artifact stable/route traffic về old | Source/target config và secrets còn dùng được |
| RDS target migration trước khi mở writes | Chọn No-Go, giữ source primary | Có thể retry/cutover lại sau |
| RDS target **đã nhận writes** | Cần reverse sync/reconciliation hoặc data restore/compensation | Đổi JDBC lại source có thể mất đơn hàng mới |
| OSS target đã nhận uploads | Đồng bộ ngược/mapping object IDs/versions nếu quay lại source | Signed URL, metadata/ACL và event triggers |
| Refactor đã đổi event schema | Old consumers có thể không hiểu event mới | Contract backward compatibility và rollback plan |
| Schema migration xóa cột | Không thể undo bằng `kubectl rollout undo` | Backup/PITR/expand-contract |
| Source và target cùng active writer | Có thể split-brain/data divergence | Fencing và owner decision |

### 26.1. Chuẩn bị trước rollback

- Giữ old application artifact/image/VM và config/secrets đủ hạn.
- Giữ source DB protected/read-only sau cutover theo chính sách.
- Xác định khi nào có thể **traffic-only rollback**, khi nào bắt buộc **data failback**.
- Nếu new system đã gửi email/payment, reconciliation/compensation phải giải quyết side effects.
- Không xóa migration checkpoint/tracking tables khi DTS task đang chạy.
- Khi DTS/replication đã dừng, failback không tự bắt đầu; cần có task/procedure riêng.
- Tài liệu switchover của DTS hướng dẫn chuẩn bị một **reverse incremental migration task** trước khi chuyển workloads trong trường hợp topology hỗ trợ, nhằm giữ đường quay về nguồn nếu bản đích đã nhận writes. Việc tạo task, dừng writes và đổi writer phải theo runbook cụ thể, không tự khởi chạy hai luồng ghi ngược chiều.
- Đặt threshold abort, maximum observation time và owner/incident escalation.

## 27. Chi phí: migration project cost vs cloud run-rate

So sánh một chiến lược không thể chỉ nhìn giá ECS giờ đầu tiên. TCO hợp lý:

\[
\mathrm{TCO}_{n} =
C_{\mathrm{migration}}+
\sum_{m=1}^{n}C_{\mathrm{run},m}+
C_{\mathrm{risk}}+
C_{\mathrm{operations}}+
C_{\mathrm{exit}}
\]

Trong đó:

| Khoản mục | Rehost | Replatform | Refactor |
|---|---|---|---|
| Code change/test effort | Thường thấp | Trung bình | Cao |
| Data migration/cutover | Vẫn cần | Thường cần | Có thể phức tạp hơn |
| Compute runtime cost | ECS VM + disks/network | SAE/ACK/RDS/OSS/managed add-ons | Tùy kiến trúc, có thể tối ưu |
| OS/node/cluster operations | Cao nếu VM tự quản | SAE ít quản host; ACK còn vận hành cluster | Nhiều services/contracts cần SRE |
| Dual-run window | Theo dự án | Theo dự án | Có thể dài qua nhiều waves |
| Egress/source cloud fee | Có | Có | Có, nhất là data movement nhiều lần |
| Observability/Security | Phải thiết lập | Thường nhiều integration | Per-service logs/traces/mesh costs |
| Exit/lock-in | Ít thay architecture | Tăng tùy managed service | Có thể cao nếu dùng proprietary patterns |

### 27.1. Ví dụ so sánh giả định 3 năm

| Phương án | Migration one-time | Run-rate mỗi tháng | Ops mỗi tháng | TCO 36 tháng chưa gồm risk/exit |
|---|---:|---:|---:|---:|
| Rehost | 12.000 USD | 3.200 USD | 1.000 USD | **163.200 USD** |
| Replatform | 28.000 USD | 2.700 USD | 600 USD | **146.800 USD** |
| Refactor | 90.000 USD | 2.200 USD | 700 USD | **194.400 USD** |

**Toàn bộ số là giả định cho bài học**, không phải báo giá Alibaba Cloud. Công thức TCO = migration + 36×(run-rate + operations). Replatform là nhỏ nhất **trong giả định này** dù phí migration cao hơn rehost; refactor có thể đáng làm nếu mang giá trị kinh doanh khác (release frequency/feature delivery/scale), nhưng không chứng minh bằng chi phí compute đơn thuần.

Rủi ro TCO cần xem: delayed project, source egress fee, data transfer, RDS/OSS storage, ALB/NAT/ACK cluster, SLS/ARMS, KMS, DR, labor, license, duplicate capacity và contract termination.

### 27.2. Lời cảnh báo về CMH/TCO Analysis năm 2026

Tính năng **TCO Analysis** legacy trong CMH đã ngừng từ **09/04/2026** theo tài liệu. Có thể dùng **Assessment Solution** dành cho nguồn và phương thức còn hỗ trợ, nhưng cần kiểm tra console. Không dự toán dự án từ nút TCO Analysis cũ hoặc một trang tiếp thị không phản ánh Region/edition hiện tại.

## 28. Phân chia migration waves và các điểm kiểm soát

~~~mermaid
flowchart TD
    DISC["Discovery / CMH / Dependency mapping"] --> CLASS["Classify 3R + hard gates"]
    CLASS --> LAND["Landing zone: RAM / VPC / KMS / SLS / budgets"]
    LAND --> PILOT["Pilot low-risk app & data"]
    PILOT --> VERIFY{"Tests + rollback drill"}
    VERIFY -->|"Fail"| FIX["Fix assumptions / replan"]
    FIX --> PILOT
    VERIFY -->|"Pass"| W1["Wave 1: Stateless APIs"]
    W1 --> W2["Wave 2: RDS / OSS / integrations"]
    W2 --> W3["Wave 3: Critical services"]
    W3 --> MOD["Post-migration replatform/refactor roadmap"]
    MOD --> RET["Retire source after acceptance + retention"]
~~~

Một sequencing cụ thể phải dựa trên dependency graph, không nhất thiết luôn chuyển API trước DB. Nếu API ở Alibaba nhưng DB on-prem có RTT cao, có thể chuyển RDS trước và cho app cũ truy cập qua hybrid network trong giai đoạn ngắn. Nếu DB migration rủi ro nhất, nên làm rehearsal và schema compatibility trước khi chuyển bất kỳ traffic nào.

### 28.1. Điểm dừng bắt buộc

- **Pre-wave:** đầy đủ owner, backup, security/compliance, target topology, costs, rollback, change window.
- **Post-infrastructure:** network/TLS/identity/logs/monitoring đủ hoạt động.
- **Post-data-copy:** checksum, DTS lag, object count/metadata, DB access.
- **Pre-cutover:** quiesce, final sync, downstream partner notifications, Go/No-Go.
- **Post-cutover:** technical/business acceptance, observation window và incident response.
- **Post-retirement:** access revocation, license, snapshot retention, SLS logs, budget và asset inventory cập nhật.

## 29. Case study: hệ thống đặt hàng Java nên chọn phương án nào?

**Hiện trạng giả định:** một công ty bán hàng chạy Spring Boot 2.x monolith Java 11 trên 4 VMs; MySQL 5.7 tự quản 700 GiB; upload hóa đơn vào NFS; tích hợp payment gateway, email, cron tổng kết và 2 dịch vụ hỗ trợ. Datacenter sẽ hết hợp đồng sau 4 tháng. Mục tiêu downtime tối đa 45 phút, RPO 5 phút, SLO p95 create-order ≤ 400 ms và muốn giảm công quản lý máy chủ.

### 29.1. Phương án A — Rehost tất cả lên ECS

**Điểm cộng:** ít sửa code/DB schema, dễ rehearsal SMC, đạt deadline nếu OS/disk/network tương thích.

**Điểm trừ:** vẫn vận hành MySQL tự quản, NFS, cron, OS patch/HA; khó đáp ứng RPO 5 phút nếu chỉ copy server image. Cần tính riêng đồng bộ database và backup; chuyển cùng lúc 700 GiB qua đường hẹp có thể vượt maintenance window.

**Nhận xét:** có thể dùng làm **fallback tối thiểu** nếu deadline là ưu tiên, nhưng chưa giải quyết mục tiêu giảm vận hành dài hạn.

### 29.2. Phương án B — Replatform theo hai wave

**Wave 1:** dựng landing zone, RDS MySQL tương thích, OSS/NAS theo use case, DTS full+incremental, kiểm thử từ VMs hiện tại qua kết nối hybrid (cần latency chấp nhận). **Wave 2:** build Spring Boot container, triển khai **SAE hoặc ACK** theo năng lực vận hành, chuyển traffic bằng ALB/DNS, externalize sessions/secrets và cron.

**Điểm cộng:** giảm việc quản lý DB/OS, vẫn giữ nghiệp vụ lõi, có thể đáp ứng deadline nếu rehearsal tốt.

**Điểm trừ:** cần thay file API nếu từ NFS sang OSS, health/config/DB driver và connection pooling; DTS/OSS migration cần thời gian, phí egress và test kỹ.

**Nhận xét:** thường là ứng viên tốt để **pilot** khi đội không đủ thời gian viết lại nghiệp vụ trước ngày rời datacenter.

### 29.3. Phương án C — Refactor toàn hệ thống trước khi chuyển

Tách Order, Payment, Billing, Inventory thành nhiều services, mỗi service có DB riêng, event bus, saga, API gateway.

**Điểm cộng:** scale/deploy theo business capability, nâng khả năng phát triển dài hạn.

**Điểm trừ:** database split 700 GiB, event ordering/idempotency, payment side effects, contracts, test coverage và team operations. Deadline 4 tháng có nguy cơ lớn.

**Nhận xét:** nên **trì hoãn big-bang refactor**; bắt đầu modularize và tách từng capability sau replatform, ví dụ Notification/Reporting trước Payment.

### 29.4. Kết luận của tình huống

Đề xuất **replatform có kiểm soát**, giữ **rehost dự phòng** cho workload đặc thù không tương thích, và đặt **refactor từng phần** trong roadmap 6–18 tháng. Quyết định này chỉ dựa trên giả định case study; nếu 4 VMs chạy Windows có SMC restriction, team không vận hành được container hoặc RPO thực không đạt, cần thay kế hoạch.

## 30. Thử tính thời gian chuyển và yêu cầu RPO

### 30.1. Full data copy qua link 300 Mbps

Giả sử MySQL + files cần chuyển tổng 700 GiB thực, bandwidth vật lý 300 Mbps, hiệu suất truyền hữu ích 65%:

\[
T_{\mathrm{transfer}}\approx
\frac{700\times 2^{30}\times8}{300\times 10^6\times0.65}
\approx 30{,}834\ \mathrm{s}
\approx 8.56\ \mathrm{giờ}
\]

Đây là **ước tính lý thuyết**, chưa bao gồm source snapshot, queries, retries, scanning, DDL, target indexes, catch-up và validation. Nếu dữ liệu nguồn có write rate 8 GiB/giờ và target incremental copy throughput 12 GiB/giờ, backlog có thể giảm khi incremental bắt kịp; nếu write rate vượt throughput, lag tăng.

**Kết luận:** maintenance 45 phút không thể là thời gian để chép full 700 GiB. Cần initial copy **trước** maintenance, incremental sync và chỉ quiesce writes trong cửa sổ cuối. Nếu SLA/RPO không đạt, tăng capacity hoặc thay migration architecture.

### 30.2. “RPO 5 phút” là điểm dữ liệu có thể phục hồi

RPO không tự đảm bảo chỉ vì DTS báo lag < 5s tại một thời điểm. Cần:
- Log/binlog continuity, checkpoint, source writes consistency.
- Target restore point và actual business record comparison.
- Nếu failback sau target nhận writes, reverse sync/backups phù hợp.
- Không coi object uploads và DB changes là một atomic unit: reconciliation giữa RDS/OSS phải được thiết kế.

## 31. Troubleshooting theo chiến lược

| Triệu chứng | Khả năng nguyên nhân | Hành động |
|---|---|---|
| SMC source import thất bại | Access/firewall/endpoints/OS unsupported | Kiểm tra version/Region/ports và supported method |
| SMC Windows ngoài mainland không thể migrate | Giới hạn sau 30/11/2025 | Thiết kế phương án khác, không cố dùng client cũ |
| ECS target boot nhưng Java không chạy | OS/lib/JDK/license/systemd mismatch | Kiểm tra logs, environment, network và secrets |
| SMC copy chậm | Disk read, network bandwidth/RTT, snapshot overhead | Đo throughput, chuyển VPC route/đổi window |
| SAE JAR deploy lỗi | JDK/runtime/command/namespace/network | Kiểm tra edition/runtime và startup logs |
| ACK Pod CrashLoop | OOM, missing env, image, incompatible base OS | Events, logs, requests/limits, health probes |
| ACK Ready nhưng API lỗi | Probe quá nông, DB/OSS/TLS/permission | E2E business tests, traces, negative cases |
| DTS full slow | Nhiều rows, no PK, source/target load | Monitoring, compatible indexes, throttling |
| DTS incremental lag tăng | Write rate lớn, bandwidth/target DB chậm | Tăng capacity/giảm load, không cutover |
| DTS target data bị thay | App ghi đích trong khi DTS sync | Khôi phục ownership, stop conflicting writes |
| OSS objects thiếu sau migration | Prefix/filter, overwrite, source mutation, metadata | Counts/hashes/version IDs, delta copy |
| API từ ACK tới on-prem chậm | RTT/route/DNS/SG, chatty DB | Trace, migrate data gần compute |
| Auth/TLS lỗi sau cutover | CA/SAN/identity/secret/IP allowlist | Đúng host/trust chain/RAM role/partner rules |
| Rollback code không sửa lỗi DB | Schema/data đã thay | Data restore/compensation/reverse sync |
| Hóa đơn tăng dù đã xóa VM cũ | Snapshots/EIP/NAT/OSS/RDS/dual-run giữ lại | Cost Analysis/asset inventory/cleanup approval |

Không chữa `PKIX path building failed` bằng `trust-all` hoặc bypass TLS verification. Không sửa một sự cố data migration bằng xóa target tables khi chưa có backup/owner permission.

## 32. Bài thực hành: phân loại và thử ba phương án trên sandbox

**Mục tiêu:** chọn chiến lược cho một Java service có HTTP API, MySQL, thư mục uploads và một tác vụ cron; thực hành trong **sandbox có quyền**, **dữ liệu giả**, không di chuyển hoặc xóa server/databases production.

### Phần A — discovery và quyết định

1. Tạo inventory: CPU/memory/disk/OS/JDK/Java version, MySQL version/size, files, dependencies, service accounts.
2. Vẽ dependency map và đánh dấu local sessions/cron/files/hardcoded IP.
3. Đặt RPO/RTO, downtime window, business SLO, data residency và budget giả định.
4. Chấm ma trận 3R theo trọng số ở phần 8, ghi lý do cho mỗi score.
5. Xác định knockout constraints và các yêu cầu phải thử trước.

### Phần B — rehost simulation

1. Dùng một VM Linux sandbox hỗ trợ, cấu hình source credentials/ports theo SMC docs.
2. Chạy SMC migration drill và lập kế hoạch full/incremental migration nếu account/Region hỗ trợ.
3. Tạo ECS target nhỏ hoặc mô phỏng runbook nếu không có quota, kiểm tra boot và Java service.
4. So filesystem mounts/JDK/systemd/cron/config/latency/logs trước–sau.
5. Ghi rõ những gì **không tự được xử lý**: DB transaction, shared storage, permissions, backup.

### Phần C — replatform sandbox

1. Build Spring Boot JAR, kiểm tra unit/integration, chọn Java runtime cho SAE hoặc build OCI image cho ACK.
2. Chuyển config/secret từ file hardcoded sang env/secret reference.
3. Tạo RDS sandbox hoặc sử dụng mock DB có kết nối an toàn; thực hành DTS precheck/dry run khi có thể.
4. Di chuyển files giả sang OSS và đổi code xử lý object download/upload đúng semantics.
5. Bật readiness, SLS structured logs, ARMS/tracing, kiểm tra authorization và resource limits.
6. Cài routing/canary và đo business outcomes; ghi hidden operational costs.

### Phần D — refactor nhỏ thay vì rewrite

1. Tách chức năng `notification` hoặc `invoice metadata` khỏi monolith theo API/async event.
2. Thiết kế owner của dữ liệu và event contract; thử duplicate/retry/out-of-order messages.
3. Tạo transactional outbox/inbox hoặc mô tả chính xác nếu lab không có broker.
4. Triển khai strangler route trên ingress/gateway, canary một cohort test.
5. Chứng minh có thể quay route về monolith **mà không ghi dữ liệu trùng**.

### Phần E — báo cáo và cleanup

Bài nộp gồm:

- Inventory, dependency graph và ba đề xuất kiến trúc.
- Ma trận trọng số, hard constraints, rationale và TCO 3 năm.
- Rehost SMC/VM drill evidence, replatform deploy smoke tests, refactor API/event contract.
- Kế hoạch DB full+incremental và OSS delta copy.
- Cutover/rollback/failback, RPO/RTO và business acceptance.
- IAM/TLS/KMS/secret/security verification, observability/cost.
- Cleanup sandbox có ID rõ; **không xóa nguồn thật khi chưa có owner/retention approval**.

**Tiêu chí đạt:** lựa chọn có lý do/định lượng, migration tools đúng phạm vi, không nhầm 3R, test data consistency và có phương án rollback phù hợp với những writes đã phát sinh.

## 33. Ma trận kiểm thử chấp nhận

| ID | Điều kiện | Bằng chứng mong đợi |
|---|---|---|
| M01 | App stateless, deadline ngắn | Rehost/replatform được cân nhắc theo risk/deadline |
| M02 | App OS EOL với critical vulnerabilities | Rehost trực tiếp không được coi đạt security gate |
| M03 | VM chạy nhiều services với dependency ngầm | Inventory/process map phát hiện |
| M04 | Windows SMC ngoài Trung Quốc đại lục | Biết giới hạn migration sau 30/11/2025 |
| M05 | SMC drill có critical warning | Không bỏ qua, sửa và thử lại |
| M06 | ECS target boot thành công nhưng DB lỗi | Migration chưa PASS |
| M07 | SMC migration task thành công nhưng systemd/cron sai | Runtime acceptance FAIL |
| M08 | Spring Boot JAR → SAE | Runtime/JDK/health/networks được xác minh |
| M09 | Container → ACK có local file state | Cần OSS/NAS/PV, không chỉ Dockerfile |
| M10 | ACK readiness PASS nhưng order API sai | Business acceptance FAIL |
| M11 | App dùng IP registry cũ | Discovery/routing được sửa trước cutover |
| M12 | Cron chạy trên nhiều replicas | Detect duplicate execution |
| M13 | DTS chỉ full copy khi source vẫn ghi | Data consistency không đạt |
| M14 | DTS schema/full/incremental | Có precheck, lag và final watermark |
| M15 | DTS target nhận app writes trong khi task đang chạy | Phát hiện conflict/overwrite risk |
| M16 | DTS lag vượt threshold | Không được cutover |
| M17 | OSS migration bỏ prefix | Object validation phát hiện thiếu |
| M18 | OSS destination trùng object key và overwrite bật | Cảnh báo trước khi chạy |
| M19 | OSS files cần atomic rename | Không coi OSS như NFS POSIX |
| M20 | Java runtime khác OS/libc/JDK | Build và integration test phát hiện incompatibility |
| M21 | New platform dùng static AccessKey admin | Security gate FAIL |
| M22 | TLS SAN/CA mismatch | Không tắt certificate verification |
| M23 | RDS endpoint mới, JDBC Hikari giữ connection cũ | Pool/reload/cutover được thử |
| M24 | Refactor tách Billing nhưng cùng table writable | Design review phát hiện data ownership conflict |
| M25 | Outbox event được gửi lại | Idempotent consumer không tạo duplicate charge |
| M26 | Canary shadow request tạo payment | Test phải cấm side effect thật |
| M27 | Target đã nhận new writes, cần rollback | Reverse sync/reconciliation chứ không chỉ DNS |
| M28 | Source và target đồng thời active writer | Fencing chống split-brain |
| M29 | Migration làm app p95 tăng 30% | Không đạt ngưỡng 20% minh họa |
| M30 | App restored từ RDS nhưng OSS invoice thiếu | Cross-service consistency FAIL |
| M31 | Thiếu image digest/secret ở DR Region | Recovery test FAIL |
| M32 | Cost model chỉ tính ECS fee | TCO incomplete vì DB/traffic/ops |
| M33 | CMH TCO Analysis legacy menu | Không dùng hướng dẫn đã bị ngừng 09/04/2026 |
| M34 | Đối chiếu CMH migration group với server list | Business/application ownership được bảo toàn |
| M35 | Cleanup source ngay khi smoke test PASS | Retention/rollback approval gate BLOCK |
| M36 | Refactor toàn hệ trước deadline 4 tháng | Phải giải trình năng lực/rủi ro, không mặc định tối ưu |

## 34. Checklist trước khi Go-Live

- [ ] Có business owner, sponsor, SRE, DBA, security, finance và migration lead.
- [ ] Đã phân loại 3R cho từng workload; retain/retire/repurchase vẫn được cân nhắc.
- [ ] Đã khảo sát OS/JDK, processes, files, DB, messages, third-party callbacks và latency.
- [ ] Có dependency map theo business migration group, không chỉ VM inventory.
- [ ] Đã kiểm tra product/Region/OS restrictions cho SMC, SAE, ACK, DTS và OSS migration.
- [ ] Không dùng tính năng CMH TCO Analysis đã ngừng; cost assessment có nguồn dữ liệu hợp lệ.
- [ ] VPC/CIDR/routing/DNS/Express Connect/VPN/SG/NACL/ALB được thử.
- [ ] Secrets/RAM roles/KMS/TLS/CA/data residency được duyệt và test.
- [ ] Có backups đã restore-tested, baseline RPO/RTO và business consistency.
- [ ] DTS schema/full/incremental và source/target writer ownership được xác định.
- [ ] OSS migration đã xác minh object counts, hashes/metadata/versioning/delta.
- [ ] Không còn hardcoded local files/sessions/cron/IP blocking replatform.
- [ ] JDK/container/SAE edition/runtime và RDS/OSS SDK compatibility có evidence.
- [ ] CI/CD build artifact immutable, security scan và rollback artifact retention.
- [ ] ARMS/SLS/CloudMonitor logs/traces/SLI và alert owners hoạt động.
- [ ] Có performance baseline p95/p99, throughput, DB pool, queue lag và budget.
- [ ] Có migration wave/pilot, change window, Go/No-Go criteria và rollback decision owner.
- [ ] Không thực hiện dual-write khi chưa có consistency design.
- [ ] Có plan rollback sau target writes, không chỉ source still exists.
- [ ] Post-cutover acceptance gồm technical/business/security/cost checks.
- [ ] Source decommission chờ retention/backup/owner approval.
- [ ] Có roadmap trả nợ kỹ thuật/replatform/refactor sau rehost, nếu áp dụng.

## 35. Câu hỏi tự kiểm tra

1. Rehost khác replatform và refactor ở lớp thay đổi nào?
2. Vì sao đưa một Java monolith vào container không tự biến nó thành microservices?
3. Khi nào retain hoặc retire có lợi hơn refactor?
4. Những dữ liệu inventory nào quan trọng ngoài danh sách IP/VM?
5. CMH migration group là gì và CMH trực tiếp truyền toàn bộ database không?
6. Vì sao không nên hướng dẫn sử dụng CMH TCO Analysis như một tính năng đang hoạt động cuối 2026?
7. SMC thực hiện full/incremental migration gì, và vì sao cần application checks?
8. Giới hạn SMC cho Windows destination ngoài Trung Quốc đại lục sau 2025 là gì?
9. Rehost có thể giúp đáp ứng deadline nhưng còn giữ khoản nợ kỹ thuật nào?
10. Vì sao local sessions/cron/NFS là trở ngại của replatform lên SAE/ACK?
11. SAE và ACK khác nhau về trách nhiệm quản trị/runtime như thế nào?
12. Khi nào đội nên chọn SAE thay vì ACK?
13. SMC containerized migration có tự giải quyết data/state assumptions không?
14. Tại sao refactor nhiều services làm các giao dịch dữ liệu phức tạp hơn?
15. Transactional outbox/inbox giải quyết vấn đề gì?
16. Strangler pattern giảm rủi ro so với big-bang rewrite ra sao?
17. Vì sao shadow traffic tạo payment/order là nguy hiểm?
18. DTS schema/full/incremental khác nhau ở dữ liệu nào?
19. Khi source tiếp tục ghi mà DTS chỉ full migration, target có đủ dữ liệu không?
20. Tại sao app không nên ghi vào target DB khi DTS vẫn đồng bộ?
21. OSS object store khác POSIX filesystem và NFS ở semantic gì?
22. Data Online Migration có thể ghi đè object đích khi nào?
23. Vì sao RTO migration không bằng thời gian chuyển DNS?
24. RPO 5 phút có tự đạt chỉ vì network bandwidth cao không?
25. Vì sao một client–ALB HTTPS connection không chứng minh backend hop được mã hóa?
26. Những yếu tố cần tính vào TCO bên cạnh compute VM?
27. Vì sao xóa source RDS ngay sau cutover có thể làm mất khả năng failback?
28. Nếu target nhận writes sau cutover rồi cần rollback, cần thao tác gì?
29. Trong case study 4 VMs + 700 GiB MySQL + deadline 4 tháng, vì sao replatform theo wave có thể hợp lý hơn big-bang refactor?
30. Một migration task đã Completed nhưng order duplicates xuất hiện, bạn nên báo trạng thái nào?

## 36. Tài liệu tham khảo chính thức

Các tài liệu dưới đây được đối chiếu theo thông tin công bố năm 2026. **Luôn kiểm tra Region, edition, OS support, source/destination topology và API/console version** cho môi trường thật. Các URL được cung cấp để người học tra cứu tiêu chí và quy trình; không phải mọi tính năng đều có ở mọi tài khoản.

### CMH: khảo sát và điều phối

- [Alibaba Cloud — What is Cloud Migration Hub?](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/product-overview/what-is-cmh) — resource discovery, planning và migration management.
- [Cloud Migration Hub — Terms](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/product-overview/terms) — resource, migration group, task và công cụ được CMH liên kết.
- [Cloud Migration Hub — Create a migration plan](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/create-a-migration-plan) — grouping, source/destination scenario và tiến độ.
- [Cloud Migration Hub — Migration tools](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/migration-tools) — SMC, DTS và công cụ khác.
- [Cloud Migration Hub — TCO analysis (discontinued 09/04/2026)](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/tco-analysis) — lưu ý tính năng đã ngừng.
- [Cloud Migration Hub — Assessment solution](https://www.alibabacloud.com/help/en/cmh/cloud-migration-hub/cloud-migration-solution) — phạm vi source/method cụ thể và assessment report.

### Rehost/SMC và containerization

- [Server Migration Center — Server migration guide](https://www.alibabacloud.com/help/en/smc/user-guide/server-migration-guidelines) — import, drill, full/incremental sync, cost, limits.
- [SMC — Migrate servers to ECS](https://www.alibabacloud.com/help/en/smc/user-guide/migrate-the-source-server-to-the-ecs-instance) — prerequisites, migration mode, Windows Region limitation.
- [SMC — Preparing for server migration](https://www.alibabacloud.com/help/en/smc/user-guide/preparing-for-server-migration) — Internet/VPC connectivity, security và migration prerequisites.
- [SMC — Migration FAQ](https://www.alibabacloud.com/help/en/smc/support/faq) — pricing, snapshots/disks và troubleshooting.
- [SMC/ACK — Containerized migration for servers and applications](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/migrate-source-servers-to-container-registry) — machine/application mode → ACR/ACK.

### Replatform với SAE/ACK

- [SAE — Application hosting overview](https://www.alibabacloud.com/help/en/sae/application-deployment-overview) — JAR/WAR/image deployments và managed runtime.
- [SAE — Deploy a Java application](https://www.alibabacloud.com/help/en/sae/deploy-java-applications-by-using-a-jar-package) — Java runtime, editions, health checks, secrets/config.
- [SAE — Smoothly migrate Spring Cloud applications](https://www.alibabacloud.com/help/en/sae/smoothly-migrate-spring-cloud-applications-to-sae) — dual registration/dual subscription, compatibility prerequisites.
- [ACK — Manage applications](https://www.alibabacloud.com/help/en/ack/manage-applications) — deployment state và source Git/template.
- [Spring Boot — Actuator health / Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — liveness/readiness, graceful runtime integration.

### DTS, data migration và cutover

- [DTS — What is DTS?](https://www.alibabacloud.com/help/en/dts/product-overview/what-is-dts) — schema/full/incremental, migration/synchronization.
- [DTS — Migration scenarios](https://www.alibabacloud.com/help/en/dts/user-guide/overview-of-data-migration-scenarios) — supported engine/version pairs.
- [DTS — Data migration guide](https://www.alibabacloud.com/help/en/dts/getting-started/manage-a-data-migration-task) — precheck, progress, switchover và rollback planning.
- [DTS — Workload switchover](https://www.alibabacloud.com/help/en/dts/user-guide/switch-workloads-to-the-destination-database-1) — freeze source writes, lag validation, switchover and rollback.
- [DTS — Data migration issues](https://www.alibabacloud.com/help/en/dts/support/data-migration-issues) — target conflict/overwrite và consistency risks.
- [DTS — Data synchronization and migration share a source](https://www.alibabacloud.com/help/en/dts/support/data-synchronization-and-migration-share-the-same-source) — đừng ghi target trong lúc DTS sync.

### OSS/object storage migration

- [Data Online Migration — Background information](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/background-information-for-migration-to-oss) — external object storage/file/inventory → OSS.
- [Data Online Migration — Implementation](https://www.alibabacloud.com/help/en/data-online-migration/user-guide/migrate-data-to-oss) — bandwidth, permissions, overwrites và validation.
- [OSS — Data migration overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-migration-overview) — ossutil/SRR/CRR/online migration theo source.
- [OSS — Cross-region replication overview](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-overview/) — async object replication, latency and policy.

**Ghi nhớ:** **Rehost** là lựa chọn có thể rời máy chủ nguồn nhanh mà ít đổi code, nhưng tiếp tục mang gánh nặng legacy. **Replatform** thay tầng chạy và dữ liệu sang dịch vụ quản lý như SAE/ACK/RDS/OSS để giảm vận hành, nhưng cần sửa config/state/health và kiểm thử tích hợp. **Refactor** thay đổi domain/data contracts và có tiềm năng tăng độ linh hoạt, đổi lại thời gian và rủi ro cao hơn. Chọn phương án theo từng workload bằng **inventory, constraints, weighted matrix, TCO và acceptance tests**; chia migration thành waves, có full/incremental data copy, cutover có kiểm soát, **một writer**, và kế hoạch rollback thật khi dữ liệu đã thay đổi.
