# Phân biệt tài nguyên dành riêng với dịch vụ dùng chung giữa nhiều ứng dụng

> **Chương:** Dịch vụ phụ trợ  
> **Phạm vi module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform (IDP) như một sản phẩm nội bộ để lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua golden path; kết nối service catalog, software template, self-service API, guardrail, vận hành và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Phân biệt tài nguyên dành riêng (dedicated) và dịch vụ dùng chung (shared) giữa nhiều ứng dụng, đặc biệt với database, cache, queue/event stream và object storage; chọn cách chia sẻ dựa trên quyền, dữ liệu, độ tin cậy, chi phí, vòng đời và trách nhiệm vận hành.  
> **Quy ước:** Các kiến trúc, tài khoản, mức giá, SLO và số đo trong bài là ví dụ giả định. Không coi chúng là cam kết hoặc cấu hình mặc định của một nhà cung cấp cụ thể.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dịch vụ dùng chung do nền tảng vận hành**, **tài nguyên dùng chung bởi nhiều ứng dụng**, **tenant logic** và **tài nguyên dành riêng cho một tenant/ứng dụng**.
2. Giải thích vì sao dùng chung broker, cluster hoặc dịch vụ managed **không đồng nghĩa** chia sẻ dữ liệu hay quyền truy cập; và vì sao dedicated **không tự động** có cách ly vật lý tuyệt đối.
3. So sánh các mô hình isolation ở cấp account/project, network, cluster, instance, database/schema, queue/topic, bucket/prefix và application record.
4. Chọn kiến trúc theo data classification, compliance, isolation, workload, SLO, failure domain, hiệu năng, workload volatility và khả năng vận hành.
5. Thiết kế access profiles và service bindings đúng owner, identity, action/resource scope cho các ứng dụng cùng dùng hạ tầng.
6. Xây dựng quota, rate limiting, fairness, capacity planning và quan sát noisy-neighbor để bảo vệ các ứng dụng dùng chung.
7. Phân tích blast radius, backup/restore, incident response, nâng cấp và thay đổi cấu hình đối với shared và dedicated.
8. Tính mô hình TCO minh họa, chi phí biên và phân bổ chi phí mà không giả định shared luôn rẻ hay dedicated luôn đắt.
9. Thiết kế service offerings trong catalog, quy trình tự phục vụ, các ngưỡng buộc chọn dedicated hoặc assisted path.
10. Lập kế hoạch chuyển từ shared sang dedicated và ngược lại với kiểm soát dữ liệu, quyền, downtime và khả năng quay lui.
11. Đo độ bao phủ, hoàn tất self-service, công bằng giữa tenant, SLO theo tenant, chi phí và guardrail.
12. Thực hành ra quyết định có giải thích dựa trên trường hợp đa nhóm phát triển và nhiều dịch vụ phụ trợ.

## 1. Câu hỏi quan trọng không chỉ là “shared hay dedicated?”

Một công ty có 30 nhóm ứng dụng đã đầu tư một Internal Developer Platform. Portal cho phép tạo PostgreSQL, cache, queue và bucket. Hai đội có nhu cầu khác nhau:

- **Team A** làm service HTTP thử nghiệm, lưu dữ liệu giả, lưu lượng thấp, dùng trong hai tuần.
- **Team B** xử lý đơn hàng production, dữ liệu nhạy cảm hơn, có thời gian hoạt động nghiêm ngặt và cần kiểm soát backup/khôi phục.

Nếu mỗi request đều tạo một cluster/instance lớn hoàn toàn riêng biệt, tài nguyên có thể bị sử dụng dưới mức, chi phí và tải vận hành tăng. Nếu tất cả cùng đặt vào một instance hoặc một role admin, một sai cấu hình, truy vấn nặng hay sự cố chung có thể ảnh hưởng nhiều ứng dụng.

Bài toán sản phẩm là chọn **mức chia sẻ phù hợp cho mỗi loại workload** và cho người dùng một hợp đồng rõ ràng:

- Phần nào được chia sẻ: engine, compute, storage, network, control plane, broker, cluster hay chỉ giao diện cấp phát?
- Phần nào được cô lập: identity, dữ liệu, schema, quyền, hàng đợi, tài nguyên tính toán, backup, billing?
- Ai tạo, cấp quyền, thay đổi, khôi phục và xóa?
- Chỉ số nào chứng minh người dùng nhận được chất lượng đã hứa?
- Khi yêu cầu vượt phạm vi, có chuyển sang dedicated hoặc hỗ trợ có kiểm soát không?

**Kết luận gốc:** Shared và dedicated là các **mức thiết kế cách ly và phân chia trách nhiệm**, không phải hai nhãn có thể dùng thay nhau cho mọi kiến trúc.

### 1.1. Ví dụ dễ gây hiểu nhầm

Một managed PostgreSQL provider có thể vận hành nhiều khách hàng trên hạ tầng riêng của họ, trong khi khách hàng tạo một database instance có logical isolation dành cho một application. Với app team, đó có thể được gọi là **dedicated instance**, nhưng **không** có nghĩa họ sở hữu máy vật lý độc lập.

Một broker dùng chung có thể chứa queue riêng cho từng nhóm với ACL tách biệt, quota per-tenant và metrics riêng. Đây là **shared broker**, nhưng các nhóm **không nhất thiết chia sẻ messages**.

Ngược lại, hai microservice cùng team cố ý dùng một database schema và dùng chung bảng có thể tạo coupling chặt và rủi ro ownership ngay cả khi database instance chỉ dành cho team đó.

## 2. Bộ thuật ngữ dùng nhất quán

| Thuật ngữ | Ý nghĩa trong IDP | Ví dụ |
| --- | --- | --- |
| **Shared platform service** | Năng lực có một đội platform vận hành cho nhiều consumer | Một offering PostgreSQL được dùng bởi nhiều nhóm |
| **Shared infrastructure** | Nhiều tenant dùng chung một số thành phần nền tảng | Cùng broker cluster, database server, cache cluster |
| **Dedicated resource** | Resource logic/cấp quản trị được dành cho một scope được công bố | PostgreSQL instance riêng của order-api |
| **Tenant** | Đơn vị chịu trách nhiệm và có biên phân quyền/giám sát | Team, application, business unit hoặc customer |
| **Multi-tenancy** | Nhiều tenant cùng dùng một hạ tầng/cấp dịch vụ có cơ chế tách biệt | Nhiều queue trên broker có ACL và quota |
| **Isolation boundary** | Ranh giới được kiểm soát để ngăn truy cập/ảnh hưởng chéo | Account, instance, database, schema, bucket |
| **Failure domain** | Tập ứng dụng có thể bị tác động bởi cùng một lỗi | Broker cluster chung lỗi làm nhiều queue ngừng |
| **Noisy neighbor** | Tenant dùng tài nguyên gây suy giảm cho tenant khác | Một nhóm tạo truy vấn nặng làm tăng latency |
| **Service offering** | Lời hứa về năng lực, mức hỗ trợ và giới hạn | Cache Dev Shared, Database Production Dedicated |
| **Service instance** | Resource cụ thể có owner, lifecycle và cost | db-orders-prod-01 |
| **Binding** | Quyền/kết nối giữa consumer identity và resource | order-api được SELECT/INSERT vào DB |
| **Tier** | Mức vận hành, độ tin cậy và hỗ trợ | Dev Standard, Production Standard |
| **Preset** | Cấu hình trong phạm vi tier | small, medium, throughput class |
| **Control plane** | Chức năng quản lý/cấp phát | IDP API, IaC, provider management |
| **Data plane** | Nơi workload thực sự dùng dịch vụ | SQL connection, queue publish, object PUT/GET |

### 2.1. Câu hỏi đầu tiên: tenant là ai?

Nếu một nhóm vận hành ba ứng dụng và chủ động dùng chung một database, **tenant có thể là team**; còn quyền thực thi cần chi tiết theo **workload identity**.

Nếu một SaaS application phục vụ nhiều khách hàng bên ngoài, **tenant có thể là khách hàng**, ngay cả khi service instance được một application team sở hữu. Khi đó phải thiết kế isolation **ở tầng dữ liệu nghiệp vụ**, không chỉ ở cấp cloud resource.

Đừng nhầm **tenant của IDP** (application team) với **tenant trong sản phẩm SaaS** (khách hàng cuối). Hệ thống có thể có cả hai tầng và cần kiểm soát độc lập.

### 2.2. Dedicated ở cấp nào?

Hỏi “có dedicated không?” là chưa đủ. Cần bổ sung:

- Dedicated **database/schema** nhưng dùng chung máy chủ?
- Dedicated **instance** nhưng dùng cùng managed cluster hoặc shared storage?
- Dedicated **broker/cluster** hay chỉ queue riêng?
- Dedicated **bucket** nhưng nằm trong cùng account?
- Dedicated **cloud account/project** hay private networking?
- Dedicated **encryption key** hoặc key policy riêng?
- Dedicated **operations/support/maintenance window**?

Câu trả lời ở từng cấp ảnh hưởng isolation, giá và trách nhiệm khác nhau.

## 3. Phổ lựa chọn thay vì đối lập nhị phân

Một hệ thống thường có nhiều mức chia sẻ:

1. **Logical sharing:** nhiều ứng dụng dùng một namespace/schema/topic/bucket với phân quyền ở mức record, key hoặc prefix.
2. **Separate logical resources on shared instance:** mỗi ứng dụng có schema/database/queue/keyspace riêng, vẫn dùng chung CPU, memory, network và failure domain.
3. **Separate managed instances on shared provider infrastructure:** mỗi nhóm có resource instance riêng, vẫn phụ thuộc provider/control plane hoặc account chung.
4. **Separate clusters/planes:** cluster hoặc broker riêng, có ranh giới network/IAM/backup và lịch bảo trì độc lập hơn.
5. **Higher-level isolation:** account/project, region hoặc yêu cầu vật lý chuyên biệt khi chính sách thực sự đòi và provider hỗ trợ.

~~~mermaid
flowchart TB
    P["Internal Developer Platform: catalog + policies + APIs"]
    P --> A["Shared Offering"]
    P --> B["Dedicated Offering"]
    A --> A1["Shared cluster / broker / instance"]
    A1 --> A2["Tenant A: schema/queue/keyspace + identity + quota"]
    A1 --> A3["Tenant B: schema/queue/keyspace + identity + quota"]
    B --> B1["Instance dành cho tenant A"]
    B --> B2["Instance dành cho tenant B"]
    B1 --> C["Provider có thể vẫn dùng hạ tầng chung"]
    B2 --> C
~~~

**Không có một mức tách biệt tự động tốt nhất.** Cấp tài nguyên logic nhỏ hơn thường tăng khả năng tận dụng; cấp cô lập mạnh hơn có thể giảm một số loại ảnh hưởng chéo, nhưng tăng chi phí cố định, số lượng tài nguyên và trách nhiệm vận hành.

### 3.1. Chia sẻ control plane vẫn có thể cùng rủi ro

Hai database instance riêng có thể cùng phụ thuộc:

- Một region/availability zone hoặc control plane của provider.
- Chung network gateway, DNS, identity provider.
- Chung backup controller hoặc quota/account.
- Cùng team on-call và quá trình thay đổi phiên bản.

Do đó “hai instance riêng” không tự đảm bảo loại bỏ **common-mode failure**. Cần vẽ failure domains theo các lớp thực sự có chung phụ thuộc.

### 3.2. Đừng trộn chung quyền với độ tin cậy

Dedicated có thể giúp tránh noisy neighbor ở một lớp capacity nhất định; nhưng nếu ứng dụng có role admin quá rộng, rủi ro xóa nhầm vẫn cao. Shared có thể có cách ly dữ liệu đúng nếu IAM/ACL/RLS/network thật sự enforce được.

Chất lượng phải được đánh giá theo **từng yêu cầu bảo mật, vận hành và workload**, không suy từ nhãn marketing của tier.

## 4. Hai chiều: isolation và quyền sở hữu

Một nguồn nhầm lẫn là coi “shared” đồng nghĩa “không có chủ”.

| Mô hình | Owner resource | Consumers | Điểm cần quyết định |
| --- | --- | --- | --- |
| **Dedicated app resource** | Một application/team | Thường một app, có thể nhiều workload của app | Team xử lý dữ liệu và lifecycle ra sao? |
| **Team-shared resource** | Một team | Nhiều ứng dụng trong team | App nào có quyền nào, ai phê duyệt delete? |
| **Platform-managed shared service** | Platform/DBA/SRE vận hành hạ tầng | Nhiều team với logical resources | Tenant isolation, quota, chargeback và support |
| **Cross-team shared data resource** | Một data owner cụ thể | Nhiều team | Sharing contract, data classification, read-only scope |
| **External managed resource** | Provider vận hành phần hạ tầng | IDP/platform/app theo contract | Ranh giới support, SLA/SLO, backup, access |

Một resource có thể là **platform-operated shared cluster** nhưng bên trong có database thuộc một team. Lúc đó phải có hai cấp owner:

- **Infrastructure owner:** quyết định cluster capacity, patching, monitoring hạ tầng.
- **Data/resource owner:** quyết định nội dung dữ liệu, quyền consumer, retention và mục đích sử dụng.

### 4.1. Chia sẻ dữ liệu có chủ đích khác đồng lưu trú

Nếu analytics-service đọc dữ liệu do order-api cung cấp:

- **Co-location:** hai service có tài nguyên trên cùng cluster, nhưng không vì thế được chia sẻ bảng.
- **Data sharing:** analytics có hợp đồng quyền đọc, dữ liệu được phân loại và có owner phê duyệt.
- **Service API:** đôi khi API/sự kiện chuyên trách tốt hơn việc cho đọc trực tiếp schema của ứng dụng khác.

Một database dùng chung giữa nhiều microservice có thể gây coupling về schema/migration và ownership. Đừng chọn “một database cho tất cả” chỉ vì nó làm giảm số instance cần cấp.

## 5. Tiêu chí ra quyết định trước khi chọn mô hình

Dùng các câu hỏi có thứ tự. Một vài tiêu chí là **ràng buộc bắt buộc** chứ không phải điểm số có thể bù trừ.

| Chiều | Câu hỏi | Khi nghiêng shared | Khi nghiêng dedicated / assisted |
| --- | --- | --- | --- |
| Data classification | Có dữ liệu bị buộc cách ly hoặc khóa riêng? | Dữ liệu thử, chính sách cho phép cùng hạ tầng | Data policy yêu cầu boundary mạnh hơn |
| Trust boundary | Tenant có thuộc cùng tổ chức/độ tin cậy? | Chủ thể đã onboard và IAM kiểm soát được | Rủi ro/khác biệt trust cao |
| Performance variability | Tải có ổn định và dự đoán được? | Workload nhỏ, có quota/fairness | Spike lớn, latency nghiêm ngặt |
| Availability | Chấp nhận cùng failure domain? | Tier dev/test hoặc workload chịu lỗi | Blast radius phải giới hạn |
| Operations | Ai đủ năng lực on-call/bảo trì? | Nền tảng có đội shared ops mạnh | Chủ thể cần schedule/control độc lập |
| Data lifecycle | Backup, restore, TTL tương thích? | Cùng retention và isolation restore phù hợp | Restore/hold/migration riêng |
| Capacity utilization | Tài nguyên dùng ít, cần pooling? | Nhu cầu nhỏ/không đều | Tải liên tục đủ lớn |
| Governance | Quota và chargeback có phân biệt tenant? | Đo/giới hạn được theo tenant | Không thể enforce hoặc audit |
| Cost | Tổng chi phí vòng đời và độ bất định? | Pooling có lợi và overhead vừa phải | Chi phí shared ops/isolation lớn |
| Migration | Có thể đổi mô hình sau này? | Workload có data portability và binding | Dữ liệu/coupling lớn, cần thiết kế sớm |

### 5.1. Quy tắc ưu tiên ràng buộc cứng

Nếu chính sách yêu cầu data residency hoặc isolation ở một cấp cụ thể mà shared offering không hỗ trợ, **không chọn shared vì điểm chi phí thấp hơn**. Đó là yêu cầu phạm vi, không phải tham số để lấy trung bình.

Tương tự, không chọn dedicated nếu tổ chức **không thể vận hành an toàn**: không có backup, runbook, owner hoặc support theo tier. Cần lựa chọn khác hoặc assisted review.

### 5.2. Quyết định dựa trên workload, không dựa trên chức danh

Một startup có ít nhân sự vẫn có thể cần dedicated cho một workload nhạy cảm. Một công ty lớn có thể chọn shared cho hàng trăm môi trường test nếu quota/isolation/cleanup đủ tốt. Quy mô công ty không thay thế risk assessment.

## 6. Mô hình isolation có nhiều lớp

Muốn đánh giá shared an toàn, cần xác định lớp nào thực sự được cách ly.

| Lớp | Ví dụ boundary | Nguy cơ nếu thiếu |
| --- | --- | --- |
| **Identity** | Workload identity/ServiceAccount/role riêng | App A mạo nhận hoặc dùng quyền App B |
| **Authorization** | IAM, ACL, DB grants, row policy | Truy cập trái quyền vào dữ liệu/action |
| **Network** | Private endpoint, egress/ingress, account/VPC | Truy cập không mong muốn từ tenant khác |
| **Compute/Memory** | Resource limits, workload capacity reservation | Noisy neighbor, OOM, throttling |
| **Storage** | Volume/database/bucket/prefix isolation | Dữ liệu lẫn, quota disk bị ăn hết |
| **Data semantics** | Schema/record-level tenant filtering, encryption | Trả dữ liệu sai tenant, delete nhầm |
| **Control plane** | Scoped provisioning identity, approval | IDP cấp tài nguyên hoặc xóa chéo owner |
| **Failure domain** | Cluster/instance/zone/account separation | Một lỗi ảnh hưởng nhiều ứng dụng |
| **Observability** | Per-tenant metrics, log access boundaries | Không điều tra được hoặc lộ dữ liệu log |
| **Billing & lifecycle** | Cost tags, per-tenant usage, TTL, owner | Không ai chịu chi phí hoặc dọn tài nguyên |

### 6.1. Ranh giới bảo mật phải được thực thi ở nơi đáng tin

Một portal ẩn nút “Xem database team khác” không có giá trị nếu API vẫn cho gọi bằng ID của database đó. Một form không cho chọn size lớn không thay thế provider quota hoặc IAM policy.

Kiểm soát nên đặt ở các lớp đáng tin:

- IDP server-side authz, eligibility, quota, owner validation.
- Cloud IAM/provider ACL/DB grants và secret access control.
- Network segmentation và TLS.
- Runtime identity, application authorization và data filtering.
- Audit, policy versioning và periodic access reviews.

### 6.2. RLS không phải phép màu đa tenant

Với relational database, một ứng dụng SaaS có thể dùng Row-Level Security (RLS) hoặc tenant ID trong mọi truy vấn. Nhưng cần kiểm thử cách policy áp dụng theo role, owner privileges, đặc quyền bypass, connection pool, session context và những câu truy vấn đặc biệt.

Nếu app kết nối bằng superuser hoặc role được miễn policy, RLS có thể không bảo vệ như mong đợi. Không quảng cáo “shared schema với RLS là đủ” khi chưa có negative authorization tests và đánh giá kiểu truy cập thực.

### 6.3. Encryption và key boundary

Mã hóa at rest ở cấp provider có thể bảo vệ nhiều rủi ro nhưng không tự ngăn application đọc nhầm dữ liệu tenant khác khi app được quyền giải mã chung. Một số workload yêu cầu key riêng, key policy và audit riêng; khi đó cần đưa vào decision matrix và cost.

Dedicated encryption key có thể tăng trách nhiệm rotation, grant management và disaster recovery. Không dùng key-per-tenant như vật trang trí khi chưa có quy trình vận hành.

## 7. Đặt ranh giới sở hữu theo microservice và data contract

Có hai câu hỏi khác nhau:

1. **Một dịch vụ dữ liệu được cấp trên hạ tầng nào?**
2. **Ai sở hữu schema, dữ liệu, quyền ghi và các thay đổi phá tương thích?**

Một database server shared giữa nhiều microservice có thể có database/schema riêng cho mỗi bounded context. Điều này vẫn khác việc nhiều microservice cùng ghi một bảng chung mà không có owner.

### 7.1. Các mô hình chia sẻ dữ liệu

| Mô hình | Lợi ích | Giá phải trả |
| --- | --- | --- |
| Một application sở hữu database riêng | Biên ownership rõ, migration chủ động hơn | Nhiều instance/backup/cost nếu tách tới cấp instance |
| Nhiều application dùng schema khác nhau cùng instance | Pooling compute/storage, có ranh giới schema | Cùng failure domain, capacity và engine version |
| Nhiều application cùng schema/bảng | Dễ chia dữ liệu tức thời | Coupling schema, quyền, migration, data correctness |
| Application khác đọc qua API/event | Ranh giới domain và quyền rõ hơn | Chi phí tích hợp, eventual consistency, vận hành |
| Shared analytical data platform | Tối ưu truy vấn và mô hình dữ liệu dùng chung | Data governance, lineage, retention, cost |

**Shared compute không yêu cầu shared ownership dữ liệu.** Khi chọn mô hình nhiều schema/database trên cùng instance, nên duy trì schema owner, migration identity và cách cấp read-only access riêng.

### 7.2. Đừng dùng chia sẻ database để né contract API

Nếu order-api và billing-api đều tự sửa bảng orders, một migration có thể làm hệ còn lại hỏng dù chúng dùng dedicated instance. Cần quyết định bounded context, contract và quá trình thay đổi dữ liệu; chỉ thay instance không sửa coupling logic.

## 8. PostgreSQL và database: phổ chia sẻ thực tế

Một offering database có thể có nhiều mức:

| Mô hình | Ví dụ | Isolation | Đánh đổi |
| --- | --- | --- | --- |
| **Shared instance, shared DB/schema** | Nhiều app cùng sử dụng tập bảng | Cần app/RLS/DB grants rất chặt | Coupling dữ liệu cao |
| **Shared instance, database riêng** | orders-db và billing-db cùng server/instance | DB grants và logical separation | Cùng CPU/IO/storage/failure/upgrade |
| **Shared instance, schema riêng** | team_orders, team_billing | Schema/role grants | Cùng DB context và admin/error domain |
| **Dedicated DB instance** | Instance dành cho order-api | Capacity/config/maintenance rõ hơn | Chi phí cố định/ops lớn hơn |
| **Dedicated cluster/account** | Production critical có isolation mạnh | Giảm một số shared failure domains | Overhead, network/HA/backup cost |

Provider có thể tổ chức khác nhau về DB instance và cluster; cần kiểm tra các primitive thật, không áp bảng này như cấu hình bắt buộc.

### 8.1. Khi dùng chung instance

Phù hợp hơn nếu:

- Team/ứng dụng có data class tương thích và chính sách cho phép.
- Quyền DB/schema được enforce và có negative tests.
- Tranh chấp CPU, memory, connection, IOPS, temp storage được quan sát.
- Backup/restore có khả năng xử lý tenant riêng nếu contract yêu cầu.
- Các consumer chấp nhận lịch engine maintenance chung.
- Không có yêu cầu performance envelope hoặc failover độc lập vượt capability.
- Chi phí vận hành chung và phân bổ sử dụng có ý nghĩa.

### 8.2. Nguy cơ “một app làm đầy database chung”

Giả sử team A nhập dữ liệu test lớn, làm storage volume chung gần đầy. Team B không còn đủ dung lượng để ghi transaction dù quota logic của B chưa vượt. Do đó cần:

- Quota/limit theo schema/database nếu engine thực sự hỗ trợ, hoặc capacity reservations khác.
- Tăng alert sớm theo tổng usage và từng owner.
- Giới hạn connection/statement/concurrency phù hợp.
- Query monitoring và slow-query attribution.
- Runbook capacity incident của shared instance.
- Kế hoạch tách tenant khi sử dụng tăng.

Không hứa quota storage per-schema nếu engine/provider không có cơ chế enforce đáng tin.

### 8.3. Backup và restore tenant riêng có thể khó

Một snapshot toàn instance có thể chứa dữ liệu của nhiều tenant. Khi chỉ team A cần phục hồi:

- Restore toàn instance ghi đè dữ liệu team B có thể không được chấp nhận.
- Cần phục hồi sang instance phụ, trích dữ liệu cần thiết và đưa vào đúng tenant.
- Có thể cần logical backup/export hoặc cơ chế PITR phù hợp.
- Phải kiểm tra quyền truy cập dữ liệu team B trong môi trường restore.
- Chi phí và thời gian phục hồi có thể cao hơn thao tác trên database dedicated.
- RPO/RTO theo tenant chỉ được công bố nếu có bằng chứng drill.

Đây là lý do yêu cầu phục hồi là tiêu chí quan trọng khi chọn shared hay dedicated, không chỉ hiệu năng bình thường.

### 8.4. Mỗi application có migration identity riêng

Nếu nhiều app dùng chung DB instance:

- Migration role của app A không mặc nhiên có DDL ở schema B.
- Runtime role chỉ có DML cần thiết, không dùng SUPERUSER.
- Engine upgrade của shared instance cần compatibility review với **tất cả** consumers.
- Resource owner và schema owner phải được ghi rõ trong catalog.
- Xóa một application chỉ thu hồi schema/binding phù hợp và dữ liệu theo policy; không xóa instance chung.

## 9. Cache: shared memory hiệu quả nhưng dễ noisy neighbor

Cache thường được chọn shared để tận dụng memory, nhưng latency, eviction và hiệu năng nguồn dữ liệu có thể bị tác động chéo.

### 9.1. Ba mô hình cache

| Mô hình | Cách sử dụng | Phù hợp khi |
| --- | --- | --- |
| Cache instance chung, key namespaces | Mỗi app dùng prefix/namespace | Data ít rủi ro, ACL/tenant separation thực sự được enforce |
| Shared cluster với logical databases/users | App có user/ACL/namespace theo engine | Có cách ly quyền/quota phù hợp, chấp nhận chung capacity |
| Dedicated cache instance/cluster | Riêng app hoặc team | Workload lớn, performance hoặc security cần kiểm soát độc lập |

Một tên key có prefix team-A: **không tự tạo security boundary** nếu mọi app có cùng credential toàn quyền. Cần biết provider có ACL theo key/command hoặc instance isolation không.

### 9.2. Noisy neighbor trong cache

- Team A nạp nhiều key lớn, tăng memory pressure.
- Eviction làm hit rate của team B giảm.
- B quay lại database nguồn, tạo thêm CPU/connection load.
- Cả A và B bị latency tăng; ngay cả DB cũng có thể quá tải.
- Tăng node không phải lúc nào giải quyết nếu hot key hoặc bad cache policy vẫn tồn tại.

Các guardrail:

1. Memory quota/budget hoặc isolation thực được provider hỗ trợ.
2. Keyspace and command ACL, không dùng admin shared credential.
3. Per-tenant hit/miss/eviction attribution khi có.
4. Rate limits và retry/backpressure trong SDK/app.
5. Cơ chế TTL/invalidation có owner.
6. Kịch bản failover và fallback không làm sập database nguồn.

### 9.3. Cache dữ liệu bền vững không nên được xem như cache thông thường

Nếu một ứng dụng giữ session không thể mất hoặc sử dụng distributed locks, cần hiểu semantics engine, expiration, consistency và failover. Không tự động gom các use case đó vào “shared cache dev” chỉ vì đều dùng Redis-compatible protocol.

## 10. Queue, pub/sub và event stream: shared broker không đồng nghĩa shared messages

Một nền tảng có thể vận hành shared message broker cluster cho nhiều team. Tuy nhiên, consumer chỉ nên thấy những queue/topic và message mà họ được cấp quyền.

### 10.1. Các cấp chia sẻ

| Mô hình | Tài nguyên chung | Tài nguyên riêng/được phân biệt |
| --- | --- | --- |
| Shared broker, queue riêng cho app | Broker/cluster/compute | Queue, ACL, DLQ, owner/consumer |
| Shared broker, topic riêng/team | Broker, network, monitoring | Topic/partition, schema, ACL |
| Shared topic nhiều consumer groups | Topic và event log | Offset/consumer group, quyền, business contract |
| Dedicated broker/cluster | Ít thành phần dữ liệu chung hơn | Broker capacity, upgrades, monitoring theo tier |

Trong shared topic, **nhiều consumer được nhận event** có thể là mục đích nghiệp vụ, không phải lỗi isolation. Nhưng phải có data contract rõ về nội dung, data classification và consumer entitlement.

### 10.2. Nguồn noisy neighbor đặc trưng

- Một producer publish khối lượng lớn, chiếm broker throughput.
- Consumer lag làm retention/disk usage tăng.
- Retry storm hoặc poison message tạo tải quá mức.
- Một topic có hot partition gây skew.
- Một tenant tăng partitions hoặc retention gây tác động cluster capacity.
- DLQ không có owner làm backlog tồn lâu và tăng cost.

Cần quota produce/consume, size, retention, partitions và alert theo tenant khi công nghệ hỗ trợ. Nếu provider không tách usage đủ tốt, không được hứa performance isolation per-tenant.

### 10.3. Không hứa exactly-once cho mọi side effect

Queue/broker có thể hỗ trợ đặc tính xử lý một lần trong một phạm vi kỹ thuật, nhưng việc consumer gửi email, thu tiền hoặc ghi sang hệ thống khác vẫn có thể tạo side effect trùng. App phải có idempotency, retry, ack, outbox/inbox hoặc pattern thích hợp.

Một shared queue không nhất thiết khiến message bị lẫn tenant nếu ACL và routing được thiết kế đúng, nhưng **shared consumer code hoặc sai routing** vẫn có thể gây mất biên dữ liệu. Negative tests phải bao gồm quyền và đường route.

### 10.4. Đánh giá broker dedicated

Dedicated broker có thể đáng cân nhắc khi workload:

- Rất lớn, biến động mạnh, có retention/throughput riêng.
- Có dữ liệu hoặc trust domain cần cô lập.
- Cần nâng version và maintenance schedule riêng.
- Không chấp nhận chung failure domain với các tenant khác.
- Cần kiểm soát capacity độc lập và chi phí có thể biện minh.

Nhưng dedicated có thêm chi phí broker minimum size, patch, backup/recovery, monitoring, on-call. Cần xác minh đội vận hành có khả năng hỗ trợ thay vì mặc định dedicated là nâng cấp về reliability.

## 11. Object storage: bucket riêng hay prefix chung?

Object storage thường có khả năng dùng chung backend provider ở quy mô lớn. Quyết định thực tế là **bucket/account/prefix/IAM boundary**, không phải “cần một storage cluster cho mỗi app?”.

### 11.1. Các mô hình thường gặp

| Mô hình | Ví dụ | Lợi ích | Rủi ro/cần kiểm soát |
| --- | --- | --- | --- |
| Một bucket, prefix per-app | uploads/team-a, uploads/team-b | Ít bucket/policy objects, dùng chung lifecycle khi phù hợp | IAM theo prefix, listing, retention cross-tenant |
| Bucket per-app/team | orders-files, billing-files | Isolation và lifecycle/billing rõ hơn | Số bucket/policies tăng, quản lý quota |
| Account/project per team | Object storage thuộc account riêng | Ranh giới account/chargeback mạnh hơn | Cross-account IAM, networking và cost |
| Dataset/bucket nhiều consumer | Shared reports, media | Tái sử dụng dữ liệu có chủ đích | Governance, entitlement, lineage |

### 11.2. Prefix không phải mặc nhiên là ranh giới tuyệt đối

Với một bucket shared, cần kiểm tra:

- IAM policy kiểm soát chính xác object keys và action.
- Quyền list bucket có giới hạn/prefix semantics phù hợp.
- Ứng dụng không giữ credential cho toàn bộ bucket.
- Có thể quản lý retention, versioning, lifecycle độc lập theo nhu cầu không.
- Logs và cost có phân biệt owner/prefix được hay không.
- Delete một prefix có thể xóa dữ liệu tenant khác nếu key naming hoặc scope sai không.
- Data residency và encryption key requirements của các app có tương thích không.

Với một số yêu cầu, **bucket riêng** dễ định nghĩa data policy, lifecycle và trách nhiệm hơn. Tuy nhiên bucket riêng trong cùng account/provider vẫn chia sẻ một số control plane/network và provider outage.

### 11.3. Dữ liệu và URL có chữ ký

Một app cấp presigned URL để upload/download phải kiểm tra quyền người dùng nghiệp vụ trước. URL còn hiệu lực là một dạng bearer capability; nếu bị lộ có thể cho người giữ URL thực hiện action theo scope/time đã ký.

Bucket shared cần đảm bảo signer không thể tạo URL cho prefix của app khác. Không xem “bucket private” là đủ khi ứng dụng ký URL với role quá rộng.

### 11.4. Lifecycle policy có thể xung đột giữa các tenant

Nếu app A muốn xóa file test sau 7 ngày còn app B phải giữ 5 năm, một lifecycle rule ở cấp bucket không phân biệt được data class có thể gây mất dữ liệu hoặc giữ quá lâu. Tách bucket, prefix policy (nếu provider hỗ trợ chính xác) hoặc gói riêng tùy giới hạn kỹ thuật.

**Tài nguyên dùng chung chỉ an toàn khi retention, quyền và restore semantics của các tenant có thể cùng được thực hiện.**

## 12. Dedicated không đồng nghĩa không chia sẻ và shared không đồng nghĩa public

Một vài mệnh đề cần kiểm chứng:

- Dedicated DB instance vẫn có thể dùng chung network, IAM/STS, account và control plane với nhiều app.
- Shared cluster có thể có database role/queue ACL/bucket IAM đủ chặt để tenant A không đọc dữ liệu B.
- Một resource dedicated vẫn có thể được nhiều workload thuộc cùng owner sử dụng.
- Một resource shared không có nghĩa mọi workload trong tổ chức được quyền truy cập.
- Nhiều instance dedicated trong cùng region vẫn có thể gặp cùng sự cố vùng.
- Dedicated service không tự bảo vệ khỏi admin credential leak, ransomware, delete nhầm hoặc lỗi application logic.
- Shared service không tự có khả năng phân bổ usage, quota hay restore per-tenant nếu provider không hỗ trợ.

### 12.1. Ví dụ “dedicated database” không giải quyết ứng dụng dùng chung schema

order-api và billing-api dùng một database instance riêng của team-orders, nhưng cả hai có quyền ghi các bảng payment và order. Một schema migration từ billing-api có thể phá order-api.

Tách instance ra khỏi các team khác **không** giải quyết coupling giữa hai app bên trong. Cần rõ ai sở hữu dữ liệu và hợp đồng thay đổi schema.

### 12.2. Ví dụ shared broker vẫn có isolation phù hợp

Broker dev có queue riêng:

- order-api được publish vào orders-email-queue.
- email-worker được consume/ack từ đúng queue.
- team-billing có billing-email-queue và ACL riêng.
- Quota, retry/DLQ và metrics phân tách theo team.
- Một queue bị lỗi không làm lộ message của queue khác.

Vẫn cần xem chung broker capacity và failure domain. Cách ly truy cập có thể đúng, trong khi cách ly hiệu năng chưa đủ.

## 13. Service binding và IAM ở kiến trúc nhiều tenant

Service binding mô tả **consumer nào được dùng resource nào với action gì**, không chỉ chứa endpoint và password.

### 13.1. Hai lớp quyền

**Quyền control plane:** Developer có được tạo, thay đổi size, xóa một instance hoặc bind một workload mới không?

**Quyền data plane:** Workload identity có được CONNECT/SELECT/INSERT database, cache GET/SET, queue publish/consume hay object GET/PUT không?

Không dùng credential provisioning có quyền admin làm runtime credential cho mọi app.

### 13.2. Mẫu access profiles theo resource

| Resource | Consumer | Quyền tối thiểu | Không cấp mặc định |
| --- | --- | --- | --- |
| DB schema orders | order-api | CONNECT + DML trong schema được phép | SUPERUSER, DROP DATABASE |
| DB analytics view | analytics-reader | SELECT trên view được duyệt | UPDATE/INSERT |
| Shared cache | product-api | Key actions trong namespace/ACL được enforce | FLUSHALL và admin |
| Shared broker queue | order-api | PUBLISH vào queue email-jobs | CONSUME mọi queue |
| Shared broker queue | email-worker | RECEIVE/ACK của queue email-jobs | PURGE broker |
| Shared bucket | invoice-service | PUT/GET trong prefix đúng scope | LIST toàn account, đổi bucket policy |
| Dedicated bucket | export-job | READ/WRITE theo bucket và data class | Xóa encryption key hoặc account IAM |

### 13.3. Binding contract minh họa

~~~yaml
# Schema logic minh họa, không phải Kubernetes CRD có sẵn.
apiVersion: platform.example.org/v1
kind: SharedServiceBinding
metadata:
  id: order-api-cache-dev
  ownerTeam: team-orders
spec:
  consumer:
    serviceId: order-api
    environment: dev
    workloadIdentity: workload/team-orders/order-api/dev
  target:
    offeringId: cache-dev-shared
    instanceRef: cache-dev-cluster-01
    tenantNamespace: team-orders
  accessProfile:
    name: cache-read-write
    scope: tenant-namespace
  network:
    profile: private-dev
    tlsRequired: true
  credential:
    strategy: workload-identity-or-managed-secret
    reference: secrets/team-orders/cache-order-api
  lifecycle:
    revokeOnConsumerRetirement: true
    reviewPeriodDays: 90
  observability:
    ownerCostTag: team-orders
    tenantMetricKey: team-orders
~~~

Đây là mô hình dạy học. Adapter phải ánh xạ accessProfile vào ACL/role cụ thể của engine. **tenantNamespace không tự tạo isolation** nếu backend chỉ thực hiện key prefix mà không enforce quyền theo prefix.

### 13.4. Cross-team shared data cần approval rõ

Giả sử reporting-job của team-analytics cần đọc database team-orders. Khi đó:

1. Có data/resource owner được xác thực.
2. Có consumer owner và purpose.
3. Data classification cho phép sharing.
4. Quyền đọc theo schema/view và scope đúng; hạn chế DDL.
5. Access expiry hoặc periodic review.
6. Có đường revoke nếu hợp đồng chấm dứt.
7. Có observability và chi phí query/egress nếu ảnh hưởng owner.
8. Có migration/compatibility contract cho schema thay đổi.

Dùng chung hạ tầng **không cấp quyền mặc định chia sẻ dữ liệu**. Nếu việc truy cập trực tiếp làm coupling lớn, cân nhắc API hoặc event/data product có hợp đồng.

## 14. Kết nối mạng trong shared và dedicated

Hai ứng dụng có thể dùng chung broker instance nhưng vẫn phải có **kết nối và quyền theo workload**. Một resource dedicated vẫn cần private network, TLS và giới hạn ingress/egress phù hợp.

### 14.1. Các ranh giới mạng cần định nghĩa

| Cấu phần | Shared service | Dedicated service |
| --- | --- | --- |
| Endpoint | Có thể là endpoint chung, tenant identity quyết định quyền | Endpoint riêng theo resource/instance |
| DNS | Nhiều app cùng resolve một hostname | Mỗi app có resource-specific reference |
| Network segmentation | Phải tách nguồn/đích hoặc endpoint/access khi có thể | Vẫn cần network isolation và client scope |
| TLS | Verify server và encryption cho từng kết nối | Quy tắc tương tự; không tự bỏ TLS |
| Service mesh/proxy | Có thể dùng policy/identity để kiểm soát traffic | Cũng có thể dùng; thêm dependency vận hành |
| Cross-account/region | Trust/route/egress phức tạp | Có thể đơn giản hơn nếu cùng account; không luôn như vậy |
| Access review | Xác định các tenant được phép kết nối | Xác định app/consumer và các quyền còn tồn |

### 14.2. Network access không thay thế resource authorization

Nếu tất cả Pods trong cluster dev có route tới shared PostgreSQL, ứng dụng vẫn phải có database role đúng. Ngược lại, có DB role cũng không có nghĩa một Pod production được phép vượt private network boundary để kết nối DB dev.

Cần kiểm tra cả hai:

- **Positive path:** workload A kết nối resource A theo IAM/ACL và TLS hợp lệ.
- **Negative path:** workload A không truy cập resource B hoặc vùng dữ liệu không được phép.

Không dùng truy vấn phá hoại hoặc xóa resource production để kiểm tra negative path. Có thể dùng test resource, policy simulation và probe an toàn.

### 14.3. Ví dụ luồng kiểm tra kết nối

~~~mermaid
sequenceDiagram
    participant App as Workload A
    participant ID as Workload Identity / Secret Manager
    participant DNS as Private DNS / Network
    participant Res as Shared Resource
    App->>ID: Nhận scoped credential/reference
    ID-->>App: Credential có quyền và lifetime
    App->>DNS: Resolve endpoint và thiết lập route/TLS
    DNS-->>App: Network path hợp lệ hoặc lỗi
    App->>Res: Action được phép với tenant identity
    alt Tenant, action, resource match
      Res-->>App: Success
    else Không đủ quyền
      Res-->>App: Denied + audit
    end
~~~

Trong thực tế issuer/STS, network policy và backend ACL có thể nằm ở các hệ thống khác nhau. **READY** ở cấp service binding phải được định nghĩa bằng điều kiện phù hợp với application identity, không chỉ status provider available.

## 15. Quota, rate limit và chống noisy neighbor

Một shared service thường hưởng lợi từ việc dùng chung capacity. Nhưng khi một tenant chiếm nhiều tài nguyên, những người dùng khác có thể mất trải nghiệm dù họ không thay đổi workload.

### 15.1. Các dạng tranh chấp

| Resource | Capacity dùng chung | Một tenant gây ảnh hưởng thế nào? |
| --- | --- | --- |
| PostgreSQL server | CPU, RAM, IOPS, disk, connection, locks | Query nặng làm tăng latency hoặc đầy connection |
| Cache cluster | Memory, CPU, bandwidth, eviction pool | Nạp key lớn đẩy cache của tenant khác |
| Broker | Disk, partition/queue capacity, network throughput | Publish spike, lag hoặc retention tăng |
| Object storage account | Requests, account-level quotas, network/egress | Throttling hoặc cost tăng bất ngờ |
| Shared observability | Metrics cardinality, logs ingestion, dashboard | Một service phát log quá nhiều, tăng chi phí |
| Shared identity gateway | Token requests, connection/auth rate | Retry storm làm giảm khả năng cấp credentials |

### 15.2. Các loại quota khác nhau

1. **Hard quota:** giới hạn không được vượt tại điểm thực thi.
2. **Soft quota/budget alert:** có thể cảnh báo hoặc đề xuất nâng.
3. **Rate limit:** giới hạn request/giây trong một cửa sổ.
4. **Concurrency limit:** giới hạn tác vụ đang xử lý đồng thời.
5. **Capacity reservation:** phần công suất dành cho tenant/tier khi có khả năng thực thi.
6. **Burst allowance:** cho phép dùng đột biến trong giới hạn và thời gian.
7. **Fair scheduling:** phân phối cơ hội xử lý giữa các tenant.
8. **Resource TTL:** ngăn tài nguyên thử nghiệm tồn tại không cần thiết.

Không phải provider hỗ trợ mọi primitive trên ở granularity tenant. Một **quota được mô tả trên UI nhưng không được enforce** dễ trở thành lời hứa sai về fairness.

### 15.3. Ba mức cô lập cần đo riêng

| Mức | Câu hỏi | Ví dụ phép thử |
| --- | --- | --- |
| **Security isolation** | Tenant A có thể đọc/ghi dữ liệu B không? | Cross-tenant denied tests |
| **Performance isolation** | A tăng tải có làm p95 latency B vượt mục tiêu? | Load test có workload A burst |
| **Operational isolation** | A nâng version/xóa resource có làm B gián đoạn không? | Change simulation, blast-radius test |

Một hệ thống có thể đạt security isolation nhưng thất bại performance isolation. Không cho một metric “tenant isolated=true” che cả ba lớp.

### 15.4. Thí nghiệm noisy-neighbor có kiểm soát

Giả sử cache dev shared phục vụ ba app. Khi app A tăng ghi trong sandbox:

- Ghi baseline p50/p95 latency, hit rate và eviction theo app.
- Giữ workload B/C tương đối ổn định để quan sát ảnh hưởng.
- Tăng tải A trong trần cho phép, không làm gián đoạn production.
- Đo CPU/memory/network và quota/throttling.
- Kiểm tra cảnh báo trước khi B/C vượt giới hạn đã đặt.
- Giảm tải và xác nhận phục hồi.
- Ghi quyết định: sửa quota, tuning, tách namespace/instance hoặc dùng tier khác.

Không thực hiện stress test tùy tiện trên shared production cluster mà không có kế hoạch và quyền.

### 15.5. Khi không thể enforce fairness

Nếu engine cho phép một tenant chiếm toàn bộ connection pool, không có per-tenant limit hoặc không quan sát được usage, đội platform có thể:

- Giới hạn shared offering vào dev/test hoặc trust scope nhỏ.
- Sử dụng proxy/pooler/ACL/capacity partition được kiểm thử nếu phù hợp.
- Tách workload nặng sang instance riêng.
- Đặt admission/usage quota ở điểm phía trước khi hữu ích.
- Không quảng bá SLO latency per tenant khi không có bằng chứng.

Một offering shared trung thực phải công bố giới hạn isolation, không chỉ công bố mức giá thấp.

## 16. Reliability, blast radius và SLO theo tenant

### 16.1. Một failure domain có thể ảnh hưởng nhiều ứng dụng

~~~mermaid
flowchart TD
    A["Shared broker cluster"] --> B["Queue App A"]
    A --> C["Queue App B"]
    A --> D["Stream App C"]
    E["Broker-level failure"] -.-> A
    F["Dedicated cluster App D"] --> G["Queue App D"]
    H["Provider region / identity / network dependencies"] -.-> A
    H -.-> F
~~~

Sơ đồ cho thấy:

- Lỗi shared cluster có thể ảnh hưởng A/B/C.
- Dedicated cluster D có thể không chịu một lỗi broker nội bộ của shared cluster.
- Cả shared và dedicated có thể bị cùng sự cố region, identity system hoặc networking.

Vì vậy cần ghi rõ failure domains ở cấp **instance/cluster/zone/region/account/control plane**, không chỉ dán nhãn dedicated.

### 16.2. Service SLI không tự là application SLI

| Lớp | Ví dụ SLI | Ai chủ yếu theo dõi? |
| --- | --- | --- |
| IDP provisioning | Tỷ lệ request tạo binding đúng quyền tới READY | Platform product team |
| Managed resource | Availability, error, replication, broker health | Provider/SRE/platform service owner |
| Tenant experience | Latency, throttled requests, queue lag theo consumer | App team + platform |
| Application business | Đơn hàng thành công, xử lý email đúng | Application owner |

Một shared broker có thể đạt availability mục tiêu nhưng tenant B bị throttling liên tục. Nếu chỉ xem SLI của broker, đội platform có thể bỏ sót việc offering không đáp ứng consumer.

### 16.3. Xác định SLO khi shared

Một ví dụ minh họa cho shared cache dev:

> Trong cửa sổ 28 ngày, những yêu cầu từ ứng dụng thuộc phạm vi gói và không vượt quota được xử lý theo mục tiêu availability/latency đã công bố ở cấp tenant; những lỗi do provider/broker/shared capacity được phân loại và tính theo hợp đồng thống nhất.

Điều kiện đo phải rõ:

- Có đo từng tenant hay chỉ tổng thể?
- Request nào được tính và nguồn telemetry nào đáng tin?
- Khi một tenant vượt quota, kết quả nào là throttling đúng thiết kế?
- Shared resource incident có ảnh hưởng mọi consumer trong phạm vi không?
- Có thể chỉ báo tính sẵn sàng mà bỏ qua data correctness không?
- Tài nguyên dedicated có SLO khác hay chỉ cách ly capacity mạnh hơn?

Các con số SLO cụ thể phải được chứng minh bằng hạ tầng, load test, runbook và hỗ trợ thực tế; không lấy availability marketing của provider làm lời hứa cho ứng dụng.

### 16.4. Blast radius và ưu tiên khôi phục

Khi shared resource lỗi:

1. Xác định số tenant/ứng dụng và dữ liệu bị tác động.
2. Công bố tình trạng theo sự cố chung, không để từng team mở ticket riêng lẻ mà không được liên kết.
3. Đánh giá workaround/backpressure và khả năng failover đúng hợp đồng.
4. Ưu tiên phục hồi theo mức độ ảnh hưởng và cam kết, không chỉ team nào báo trước.
5. Điều tra nguyên nhân: provider, noisy neighbor, cấu hình, tenant misuse hoặc policy.
6. Thu bằng chứng để cải thiện fairness/isolation hoặc tách tier.

Dùng shared **không có nghĩa** mọi tenant được hưởng cùng mức hỗ trợ nếu contract có tier khác; tuy nhiên các quyết định ưu tiên phải minh bạch, không tùy tiện.

## 17. Backup, restore, retention và nghĩa vụ dữ liệu

Khả năng backup/restore riêng lẻ là tiêu chí quan trọng, đôi khi quan trọng hơn giá tài nguyên.

### 17.1. Shared database và restore của một tenant

Khi snapshot bảo vệ cả instance:

- Restore toàn bộ snapshot có thể quay lui dữ liệu của các tenant khác.
- Phục hồi riêng tenant A có thể cần restore sang instance phụ rồi export/import.
- Dữ liệu các tenant khác có thể xuất hiện trong môi trường restore; phải cô lập quyền.
- Có thể khó đạt RTO cho riêng A nếu quy trình thủ công phức tạp.
- Backup retention phải phù hợp các nghĩa vụ dữ liệu khác nhau trong cùng instance.

Nếu offering hứa “restore theo tenant” mà không có công cụ và drill để làm, đó là lời hứa chưa được chứng minh.

### 17.2. Khái niệm RPO/RTO

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa chấp nhận theo thời gian khi sự cố xảy ra.
- **RTO (Recovery Time Objective):** mục tiêu thời gian khôi phục dịch vụ.
- **Backup:** cơ chế giữ bản sao/điểm có thể khôi phục.
- **Restore drill:** thao tác phục hồi và kiểm tra dữ liệu/quyền/ứng dụng trong điều kiện định nghĩa.

Replica có thể giúp failover hoặc đọc nhưng không tự bảo vệ khỏi xóa nhầm/logic corruption. Object versioning cũng không tự thay thế toàn bộ chiến lược backup và key management.

### 17.3. Retention xung đột giữa tenant

Giả sử:

- Team A giữ tài liệu thử tối đa 14 ngày.
- Team B có hồ sơ phải giữ 3 năm.
- Cả hai đặt object trong cùng bucket, cùng lifecycle rule.

Nếu bucket policy chỉ xóa tất cả object sau 14 ngày, dữ liệu của B bị xóa sai. Nếu giữ tất cả 3 năm, dữ liệu của A có thể được giữ quá lâu so với mục đích. Cần đánh giá bucket/prefix lifecycle được provider hỗ trợ, policy tagging/retention riêng, hoặc tách resource theo data class.

### 17.4. Encryption key/backup owner

Trong hệ shared:

- Ai quản lý key cho backup/snapshot chứa nhiều tenant?
- Mỗi tenant có quyền yêu cầu restore/export tới đâu?
- Ai xem được backup metadata hoặc bản phục hồi?
- Nếu team B cần legal hold, có ảnh hưởng quá mức tới team A không?
- Khi một tenant bị xoá theo yêu cầu, làm thế nào xử lý bản backup vẫn chứa dữ liệu tenant đó theo chính sách?

Không có câu trả lời chung cho mọi luật hay loại dữ liệu. IDP nên đưa trường hợp phức tạp sang data governance/security review thay vì tuyên bố shared đáp ứng tất cả.

## 18. Day-2 operations: shared làm thay đổi cách nâng cấp và bảo trì

Khi nhiều app dùng chung một resource, một thay đổi của operator có thể thành sự cố diện rộng.

### 18.1. Các hành động có tác động khác nhau

| Hành động | Shared | Dedicated |
| --- | --- | --- |
| Engine upgrade | Có thể ảnh hưởng toàn bộ tenants, cần compatibility review rộng | Phạm vi app/instance hẹp hơn nhưng vẫn có provider dependencies |
| Resize | Tenant có thể cùng hưởng lợi hoặc cùng chịu gián đoạn | Có thể quyết định theo workload riêng |
| Credential rotation | Cần tránh đổi shared admin credential làm ngắt mọi consumer | Cần rotation, nhưng owner/consumer thường rõ hơn |
| Backup/restore | Có thể liên quan dữ liệu nhiều tenant | Khôi phục phạm vi instance rõ hơn |
| Delete | Không xóa shared cluster khi một tenant retired | Có thể xóa resource riêng sau preflight |
| Monitoring | Cần phân bổ usage và cảnh báo theo tenant | Resource metrics trực tiếp hơn |
| Capacity planning | Tổng nhu cầu và fairness | Nhu cầu của một workload hoặc nhóm |
| Incident response | Nhiều stakeholder và blast radius | Thường ít stakeholder hơn ở mức instance |

### 18.2. Shared upgrades cần inventory consumers đáng tin

Một kế hoạch nâng broker version hoặc database engine trên shared instance cần:

1. Danh sách tenants/app/consumer bindings, owner và contact.
2. Các phiên bản client/driver/schema/extension được sử dụng.
3. Security/compatibility constraints cho mọi consumer.
4. Migration/canary hoặc test environment có đại diện workload.
5. Cửa sổ bảo trì, thông báo và escalation.
6. Backup/recovery plan phù hợp; xác định việc gì không rollback được.
7. Theo dõi tenant-level outcomes trước và sau.
8. Decision log về rủi ro còn lại.

Nếu không biết tenant nào còn dùng instance, **đó là vấn đề quản trị trước khi upgrade**, không phải lý do để bấm Upgrade và hy vọng.

### 18.3. Xóa một tenant không phải xóa shared backend

Khi team-orders retired:

- Thu hồi các service bindings của team-orders.
- Xử lý database/schema/queue/topic/bucket prefix **theo ownership và retention**.
- Cân nhắc queues còn messages, bucket old versions, backup và legal hold.
- Không xóa instance/cluster chung nếu team-billing hoặc tenant khác còn dùng.
- Xem lại capacity, quota và chargeback sau khi tenant rời.
- Giữ audit/tombstone phù hợp và đối chiếu residual cost.

Một thao tác Delete ở portal phải mô tả **đúng resource scope**. “Delete my database” có thể nghĩa xóa logical database trên shared instance, không phải xóa toàn server.

### 18.4. Decommission dedicated cần tránh orphan

Dedicated resource có thể bị bỏ lại khi app bị xóa, nhất là khi có backup hoặc network riêng. Cần inventory owner/resource, TTL, deletion approval, dependency checks, secrets/network/backup cleanup và billing review. Dedicated không miễn trách nhiệm lifecycle.

## 19. Ownership, support và mô hình vận hành

### 19.1. Ma trận trách nhiệm

| Công việc | Application team | Platform team | DBA/SRE/Data team | Provider |
| --- | --- | --- | --- | --- |
| Chọn shared/dedicated | Nêu workload, dữ liệu, SLO, cost | Cung cấp offering và hướng dẫn | Đánh giá rủi ro/khả năng hỗ trợ | Cung cấp tính năng/giới hạn |
| Tạo resource | Khai báo owner và intent | Eligibility, policy, workflow | Vận hành cấu phần chuyên trách | Provision backend |
| Tenant IAM/binding | Chọn consumer và quyền phù hợp | Enforce access profile/audit | Review quyền dữ liệu khi cần | IAM/ACL thực thi |
| Data/schema | Thiết kế và quản lý dữ liệu app | Template và catalog refs | Tư vấn/tuning theo hợp đồng | Engine semantics |
| Shared capacity | Dùng đúng quota, không tạo tải vô hạn | Quota/usage/fairness, capacity policy | Monitor, scale backend | Cung cấp capacity |
| Incident | Báo app impact, giảm retry storm | Triage IDP và thông báo | Khôi phục cluster/broker/DB | Provider support |
| Restore | Xác định dữ liệu và xác minh nghiệp vụ | Request/audit, workflow | Thực thi restore theo ownership | Backup/restore mechanism |
| Cost | Đánh giá usage/giải thích workload | Chargeback, budgets, lifecycle | Tối ưu capacity | Billing facts |
| Tenant retire | Xác nhận consumer/data | Revoke và cleanup scope đúng | Retention/decommission khi cần | Delete backend |

Với shared resource, phải có **platform/infrastructure owner** và **tenant/data owner**. Một nhóm có thể sở hữu cả hai trong môi trường nhỏ, nhưng trách nhiệm vẫn cần được ghi tách để không mập mờ về quyết định xóa hoặc restore.

### 19.2. Support contract khi nhiều tenant

Một offering shared nên nói rõ:

- Support entrypoint chung và kênh incident.
- Ai xử lý lỗi logic ứng dụng vs cluster issue.
- SLO/giờ hỗ trợ và sự khác biệt giữa dev/prod.
- Cách ưu tiên khi noisy-neighbor hoặc major outage.
- Ai phê duyệt giới hạn cao hơn, shared-to-dedicated migration.
- Ai được xem tenant-level metrics và billing.
- Khi nào chuyển ticket sang provider/DBA/SRE.
- Quy tắc truyền thông incident không lộ thông tin tenant khác.

Không phơi dữ liệu logs của team B cho team A chỉ vì cả hai nằm trên một broker.

## 20. Thiết kế offering trong service catalog

Một catalog hữu ích nên cho developer **chọn theo nhu cầu** mà không phải hiểu mọi topology provider.

### 20.1. Các offering mẫu

| Offering | Job phù hợp | Isolation được cam kết | Giới hạn rõ |
| --- | --- | --- | --- |
| **PostgreSQL Dev Shared** | Database thử nghiệm, tải nhỏ | Logical database/schema + scoped role theo engine | Chung compute/maintenance, quota, không production |
| **PostgreSQL Production Dedicated** | Transaction workload cần isolation mạnh | Instance/backup/tier theo contract | Không tự bảo đảm multi-region hoặc zero downtime |
| **Cache Dev Shared** | Dữ liệu có thể tái tạo, latency giảm | ACL/keyspace nếu enforce được | Chung eviction/capacity, không hứa durability |
| **Cache Dedicated Standard** | Cache có tải hoặc độ trễ riêng | Instance/capacity theo tier | Chi phí cao hơn, vẫn cần fallback |
| **Work Queue Shared Broker** | Background jobs, nhiều nhóm dev | Queue ACL/consumer identity | Chung broker, throughput/retention quota |
| **Event Stream Dedicated Cluster** | Tải lớn, maintenance/data controls riêng | Broker/cluster boundary theo scope | Phức tạp/TCO và owner on-call |
| **Private Object Bucket Shared Account** | File dữ liệu phù hợp với account policy | Bucket per-team/app và IAM riêng | Chung account-level quotas và control plane |
| **Object Storage High-Isolation** | Dữ liệu yêu cầu account/key boundary riêng | Account/project/key policy theo contract | Cross-account ops/cost và availability dependencies |

Các tên là ví dụ. **Chưa hỗ trợ production thì không được đặt nhãn Production Dedicated** chỉ để gói trông hấp dẫn.

### 20.2. Package card tối thiểu

Mỗi offering cần:

- ID/version, team owner, trạng thái supported/preview.
- Intended job và trường hợp không phù hợp.
- Isolation boundary: shared cái gì, dedicated cái gì.
- Scope: runtime, environment, data class, region, tenant.
- Access profiles, networking, secret strategy và key policy.
- Quota/capacity, expected behavior khi chạm giới hạn.
- SLO/reliability/failure domain và support owner.
- Backup/restore, data retention, lifecycle/TTL.
- Cost model, billing owner và usage visibility.
- Create/bind/scale/upgrade/migrate/delete actions.
- Migration path khi cần dedicated hoặc giảm chi phí.
- Exclusions và assisted route.

### 20.3. Đừng chỉ hiển thị “shared rẻ hơn”

Một developer cần biết:

1. Shared có hạn mức và độ trễ phù hợp không?
2. Dữ liệu này được phép đồng trú với tenant khác không?
3. Lịch upgrade/failure domain và backup của shared ra sao?
4. Nếu tăng tải, chuyển dedicated có cần downtime/data migration không?
5. Dedicated có on-call/SLO riêng thật không?
6. Ai chịu chi phí và có cách xem usage của mình không?

Một biểu đồ giá không đủ thay thế hợp đồng.

### 20.4. Default khuyến nghị

Có thể chọn shared dev là mặc định cho workload thử nghiệm có dữ liệu giả, công suất thấp và chấp nhận chung failure domain. Nhưng khi data classification, capacity hoặc SLO vượt scope, hệ thống nên yêu cầu chọn dedicated/assisted đúng chính sách.

**Default là hướng dẫn, không phải quy tắc bất biến.** Các ranh giới bắt buộc phải được enforce server-side.

## 21. Self-service API cho hai loại tài nguyên

Một IDP tốt có thể cung cấp cùng mô hình intent nhưng giữ sự khác biệt có ý nghĩa về isolation.

### 21.1. Request shared database logic

~~~http
POST /v1/service-instances
Idempotency-Key: orders-db-shared-dev-001
Content-Type: application/json

{
  "offeringId": "postgresql-dev-shared",
  "serviceId": "order-api",
  "ownerTeam": "team-orders",
  "environment": "dev",
  "dataClassification": "synthetic",
  "sizePreset": "small",
  "tenantIsolationProfile": "database-per-service"
}
~~~

### 21.2. Request dedicated instance

~~~http
POST /v1/service-instances
Idempotency-Key: orders-db-dedicated-prod-001
Content-Type: application/json

{
  "offeringId": "postgresql-production-dedicated",
  "serviceId": "order-api",
  "ownerTeam": "team-orders",
  "environment": "production",
  "dataClassification": "approved-production",
  "sizePreset": "production-standard",
  "isolationProfile": "dedicated-managed-instance",
  "recoveryTier": "approved-production-tier"
}
~~~

Đây là payload minh họa; các yêu cầu production có thể cần approval, quota, recovery/maintenance contract và policy bổ sung. Không nhận việc người dùng tự nhập “isolationProfile=dedicated” như bằng chứng đã có tài nguyên cách ly.

### 21.3. Accepted khác READY

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-tenant-214
Content-Type: application/json

{
  "operationId": "op-tenant-214",
  "state": "PENDING",
  "offeringId": "postgresql-dev-shared",
  "statusUrl": "/v1/operations/op-tenant-214"
}
~~~

Để báo READY cần kiểm chứng:

- Resource/logical tenant được tạo đúng isolation profile.
- Owner/catalog/usage mapping được đăng ký.
- Quota/capacity và data policy hợp lệ.
- IAM/DB grants và network/TLS đúng.
- Consumer identity kết nối được với quyền cần thiết.
- Negative access không cho chạm tenant khác theo thử nghiệm an toàn.
- Backup/lifecycle/monitoring theo contract được gắn.

Provider báo “cluster healthy” chưa phải application READY.

### 21.4. Quy trình có nhánh chọn placement

~~~mermaid
flowchart TD
    A["Developer yêu cầu resource"] --> B["Xác thực owner, workload, data class"]
    B --> C{"Mandatory isolation / recovery requirements?"}
    C -->|Shared không đáp ứng| D["Dedicated / Assisted offering"]
    C -->|Shared có thể đáp ứng| E["Đánh giá usage, quota, SLO, cost"]
    E --> F{"Shared fit và capacity đủ?"}
    F -->|Có| G["Shared logical tenant + binding"]
    F -->|Không| D
    D --> H["Provision dedicated isolation profile"]
    G --> I["Verify permission + connectivity + quota"]
    H --> I
    I --> J{"Contract READY đạt?"}
    J -->|Có| K["Register instance, metrics, owner, support"]
    J -->|Không| L["FAILED/PARTIAL + reconcile + remediation"]
~~~

**Không triển khai auto-placement bí mật** làm thay đổi nơi lưu dữ liệu hoặc trust domain ngoài ý định. Khi lựa chọn tác động data residency, chi phí và support, cần thể hiện trong request/decision log và có quyền phù hợp.

### 21.5. Idempotency, lỗi một phần và concurrency

- Retry cùng request không tạo thêm database schema, broker namespace hoặc dedicated cluster.
- Nếu shared instance cấp logical tenant thành công nhưng binding thất bại, ghi partial state và retry binding có kiểm soát.
- Nếu dedicated provider timeout, kiểm tra resource thật trước khi tạo lại.
- Nếu tenant đổi owner, policy thay đổi cần được đánh giá trước hành động.
- Khi scale một shared cluster, phải xét toàn bộ tenants và concurrency, không để một user tự bypass change process.
- Khi delete một tenant, chỉ xóa logical resources thuộc tenant và kiểm tra dependencies.
- Nếu cluster shared đang upgrade, có thể tạm khóa thay đổi không tương thích và công bố trạng thái rõ.

## 22. TCO và kinh tế học shared vs dedicated

Chi phí tính riêng compute chưa nói hết câu chuyện. Cần xét vận hành, hạ tầng dự phòng, backup, phục hồi, isolation controls, capacity buffers và cost chuyển đổi.

### 22.1. Các khoản chi phí

| Thành phần | Shared | Dedicated |
| --- | --- | --- |
| Compute/storage cố định | Pooling giúp phân bổ overhead | Mỗi instance có minimum capacity riêng |
| Spare/headroom | Cần cho nhiều tenant và burst | Dự phòng theo từng workload/tier |
| Backup/restore | Có thể phức tạp khi restore tenant riêng | Phạm vi restore rõ hơn, nhưng nhiều backup/jobs |
| IAM/policy isolation | Cần tenant ACL/quota kiểm thử và duy trì | Cần vẫn có scoped IAM/network |
| Observability | Cần đo per-tenant và fairness | Resource-level metrics thường đơn giản hơn |
| Ops/on-call | Một sự cố ảnh hưởng nhiều tenant | Nhiều instance và version cần quản lý |
| Maintenance | Shared change cần coordination rộng | Scheduling có thể riêng, nhưng tăng số change |
| Data migration | Tách tenant có thể phức tạp | Rehome/dedicated-to-shared cũng cần kiểm chứng |
| Billing/chargeback | Phải phân bổ usage/fixed cost minh bạch | Chi phí tài nguyên trực tiếp hơn |
| Support/incident impact | Noisy neighbor và common outages | Có thể giảm một số blast radius |

### 22.2. Mô hình định lượng minh họa

Giả sử có **8 nhóm ứng dụng dev/test**, mỗi nhóm cần một database nhỏ trong một tháng.

**Phương án A: dedicated instance per team** (đơn vị tiền minh họa):

- Compute/storage cho mỗi instance: 50 đơn vị/kỳ.
- Operations/monitoring phân bổ cho mỗi instance: 8 đơn vị/kỳ.
- Tổng: 8 × (50 + 8) = **464 đơn vị/kỳ**.

**Phương án B: shared database server có logical DB riêng**:

- Năng lực cluster chung: 220 đơn vị/kỳ.
- Phần operations/backup/monitoring: 75 đơn vị/kỳ.
- Isolation/usage attribution và support bổ sung: 35 đơn vị/kỳ.
- Tổng: 220 + 75 + 35 = **330 đơn vị/kỳ**.

Chênh lệch giả định:

\[
464-330=134\ \text{đơn vị/kỳ}
\]

Tức phương án shared trong ví dụ có chi phí thấp hơn khoảng:

\[
\frac{134}{464}\times100\%\approx28{,}9\%
\]

**Điều kiện của ví dụ:** Cả hai phương án đều đáp ứng cùng nhu cầu dev/test và bảo vệ dữ liệu tương thích; không có incident, migration, egress hay phí phát sinh đáng kể chưa được tính. Không áp số trên vào sản phẩm/cloud thực.

### 22.3. Khi shared có thể đắt hơn

Giả sử hai workload tăng tải liên tục, shared cluster cần upgrade lên tier lớn và phải duy trì nhiều guardrail/monitoring/custom quota, làm tổng chi phí tăng từ 330 lên 560 đơn vị/kỳ. Nếu dedicated vẫn giữ được tổng 464 với các giả định ban đầu, shared hiện đắt hơn **96 đơn vị/kỳ**.

Nhưng giả định “dedicated vẫn không tăng chi phí” có thể không thực tế nếu chính hai workload đó cũng cần tăng size. Vì vậy cần **ước lượng theo tải và SLA tương đương**, không so cùng một giá cũ khi workload đã thay đổi.

### 22.4. Phân bổ chi phí shared hợp lý

Một công thức minh họa:

\[
C_i=C_{\text{variable},i}+w_i\times C_{\text{fixed shared}}
\]

Với \(w_i\) là trọng số phân bổ cố định, tổng các trọng số bằng 1 trong tập tenant liên quan. Có thể dựa trên:

- Usage đo được (CPU, storage, requests, bytes).
- Capacity reserved/quota theo tenant.
- Phần bằng nhau cho nền tảng chung khi thích hợp.
- Kết hợp phí nền tảng tối thiểu và usage variable.

Không phân bổ chi phí theo một metric thiếu liên quan, ví dụ chargeback database toàn bộ theo số API call dù lưu trữ chiếm phần lớn hóa đơn. Phải ghi rõ chi phí chung nào chưa thể đo riêng và tránh double-counting.

### 22.5. TCO nhiều kỳ và cost của thay đổi

Một shared cluster có thể rẻ tháng đầu nhưng chi phí tách tenant sau một năm lớn nếu mọi app dùng chung schema. Một dedicated instance có thể đắt hơn lúc đầu nhưng giảm rủi ro và công sức migration cho workload cần isolation.

Đánh giá trong 12–24 tháng có thể bao gồm:

- Build/integration và kiến trúc isolation.
- Capacity dự báo theo quý.
- Backup/restore drills và chi phí retained backup.
- On-call/support/incident.
- Software version EOL/migration.
- Security audit và dữ liệu nhạy cảm.
- Cost cơ hội khi phải tạm ngừng rollout.
- Chi phí chuyển từ shared sang dedicated khi tải đổi.

**TCO không chỉ là hóa đơn provider.** Tuy vậy, nếu quy đổi công sức engineer thành tiền, phải phân biệt capacity released với avoided spending thực để tránh báo ROI phóng đại.

## 23. Migration giữa shared và dedicated

Một workload có thể bắt đầu trên shared dev rồi tăng trưởng, hoặc chuyển từ dedicated sang shared để tối ưu chi phí sau khi mức tải giảm. Migration phải là một **hành trình sản phẩm có điều kiện**, không phải di chuyển endpoint tùy tiện.

### 23.1. Tín hiệu cần tách khỏi shared

- Vi phạm quota liên tục và shared cluster không thể mở rộng công bằng.
- Noisy-neighbor gây SLO miss có bằng chứng.
- Data class/retention/restore yêu cầu boundary khác.
- Lịch nâng phiên bản/maintenance độc lập trở nên quan trọng.
- Khối lượng đủ lớn khiến dedicated có TCO hợp lý hơn.
- Security policy hoặc audit yêu cầu separation.
- Một tenant là phần lớn tải và tạo rủi ro cho tenant khác.

### 23.2. Bước chuyển tenant có trạng thái

~~~mermaid
flowchart TD
    A["Đánh giá lý do và owner"] --> B["Backup/consistency, data class, RPO/RTO"]
    B --> C["Tạo target dedicated/shared theo policy"]
    C --> D["Bind identity, network, keys + monitor"]
    D --> E["Initial data copy / replay / migration"]
    E --> F["Sync/catch-up + validation"]
    F --> G["Canary/readiness + cutover approval"]
    G --> H["Chuyển endpoint/binding hoặc routing"]
    H --> I["Theo dõi app, data integrity, cost"]
    I --> J{"Đạt điều kiện?"}
    J -->|Có| K["Retire old tenant theo retention"]
    J -->|Không| L["Recovery / rollback theo khả năng thực"]
~~~

### 23.3. Các điểm cần kiểm chứng

| Chủ đề | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Data consistency | Ghi vào hai nơi và mất/thừa bản ghi | Replication/cutover strategy, validation |
| Schema/client | Engine/version/driver không tương thích | Preflight, integration tests |
| Identity | Consumer vẫn dùng credential cũ/quyền quá rộng | Rebind/rotate/revoke có kế hoạch |
| Network/TLS | Endpoint mới khác route/cert | Connectivity probe trong runtime |
| Queue | Message đang tồn, consumer offsets/DLQ | Drain/replay/idempotency theo semantics |
| Cache | Cache warm-up gây tải nguồn | Warm-up/fallback và rate controls |
| Object storage | Key/version/retention/metadata đổi | Checksum, ACL, lifecycle audit |
| Backups | Recovery point hoặc legal hold không giữ | Data owner sign-off, test restore |
| Billing | Old và new cùng chạy | Dual-run budget và decommission milestone |
| Rollback | Không thể quay về state cũ sau cutover | Công bố giới hạn và recovery plan |

### 23.4. Cutover không luôn reversible

Nếu ứng dụng bắt đầu ghi ở database mới, rollback sang database cũ mà không đồng bộ ngược sẽ mất dữ liệu. Nếu queue consumers đã ack messages ở broker mới, đơn giản đổi endpoint về broker cũ có thể làm xử lý trùng hoặc bỏ sót.

Đừng ghi “rollback: đổi DNS về cũ” như một bảo đảm chung. Cần xác định lúc nào rollback vẫn an toàn và khi nào phải chuyển sang **forward-fix/recovery**.

### 23.5. Khi hợp nhất dedicated về shared

Đặc biệt phải kiểm tra:

- Data class có cho phép đồng trú không?
- Key policy, backup retention và restore granularity có phù hợp không?
- Existing tenant naming có xung đột không?
- Tenant-level usage có đo và quota được không?
- Workload có chịu chung failure domain hoặc maintenance không?
- App owner có đồng ý thay đổi SLO/cost/operational contract không?

Không tự động đưa workload vào shared chỉ vì chạy ít CPU trong vài tuần.

## 24. Một quy trình quyết định có ràng buộc và điểm số

Có thể thiết kế **hai tầng quyết định**:

1. **Gate bắt buộc:** security/data policy, tenancy isolation, owner, backup/recovery, support capability, data residency.
2. **So sánh trade-off:** usage, SLO, capacity, cost, blast radius, vận hành và migration complexity.

### 24.1. Gate bắt buộc

~~~text
function chooseOffering(workload):
    if not hasTrustedOwner(workload):
        return "NEEDS_OWNER"

    if not dataPolicyApproved(workload):
        return "REVIEW_DATA_POLICY"

    eligible = listOfferingsSupporting(workload.environment,
                                      workload.dataClass,
                                      workload.requiredIsolation,
                                      workload.requiredRecovery)

    if eligible is empty:
        return "ASSISTED_OR_NEW_OFFERING"

    return compareOptions(eligible,
                          workload.capacity,
                          workload.sloNeeds,
                          workload.totalCost,
                          workload.operationalRisks)
~~~

Đây là pseudocode quyết định sản phẩm, không phải policy engine sản xuất. Hệ thống thật còn cần kiểm tra identity, allowed regions, quota, runtime, change controls, TTL và log quyết định.

### 24.2. Matrix có trọng số là công cụ phụ

Sau gate, có thể chấm mức phù hợp từ 1–5 theo các chiều như:

| Tiêu chí | Trọng số ví dụ | Shared option | Dedicated option |
| --- | ---: | ---: | ---: |
| Chi phí/TCO | 25% | 5 | 2 |
| Isolation/failure domain | 25% | 3 | 5 |
| Hiệu năng ổn định | 20% | 3 | 5 |
| Dễ vận hành | 15% | 4 | 3 |
| Khả năng thay đổi/migration | 15% | 3 | 4 |

Điểm minh họa:

\[
S_{\text{shared}}=0{,}25\times5+0{,}25\times3+0{,}20\times3+
0{,}15\times4+0{,}15\times3=3{,}65
\]

\[
S_{\text{dedicated}}=0{,}25\times2+0{,}25\times5+0{,}20\times5+
0{,}15\times3+0{,}15\times4=3{,}80
\]

Trong ví dụ, dedicated nhỉnh hơn **0,15 điểm**; chênh lệch nhỏ đến mức nên thử sensitivity/đánh giá bằng chứng trước khi đầu tư lớn. **Điểm số không thể ghi đè gate bắt buộc**, và các điểm 1–5 là giả định chủ quan phải được ghi rõ.

### 24.3. Thử độ nhạy thay vì tin một con số

Nếu chi phí shared tăng khi cần nâng cluster, lựa chọn có thể đổi. Nếu workload mới là dev/test chịu gián đoạn, trọng số isolation/performance có thể thấp hơn. Nếu data policy buộc account isolation, không có bảng điểm nào khiến shared account trở nên hợp lệ.

Các quyết định nên ghi:

- Evidence của yêu cầu.
- Gate/constraint đã kiểm tra.
- Các giả định chưa chắc chắn.
- Lựa chọn và phương án bị loại.
- Tiêu chí xem xét lại khi nhu cầu đổi.
- Owner và người có thẩm quyền chấp thuận.

## 25. Đo giá trị shared/dedicated theo tenant và kết quả công việc

Một offering shared có thể được rất nhiều team chọn vì giá thấp, nhưng nếu tenant nhỏ thường bị throttling hoặc restore quá chậm, **adoption cao chưa chứng minh giá trị**. Dedicated có thể có tỉ lệ tạo mới thấp hơn nhưng phục vụ đúng những workload bắt buộc cách ly mạnh.

### 25.1. Xây funnel theo điều kiện đủ dùng

| Đại lượng | Ý nghĩa | Cách đếm |
| --- | --- | --- |
| **Demand** | Nhu cầu resource/job độc lập | Loại retry trùng, phân loại resource và mục đích |
| **Eligible scope** | Nhu cầu thuộc offering và data policy | Bao gồm những nhu cầu chưa dùng IDP |
| **Adopted** | Người dùng chọn self-service | Theo journey ID, không theo clicks |
| **Verified READY** | Resource/binding/isolation đạt điều kiện | Provider + workload identity + guardrail |
| **Self-service completed** | Hoàn tất không có platform engineer thao tác thay | Có support can thiệp thì ghi riêng |
| **Out of scope** | Chưa có offering phù hợp | Không tự coi là policy violation |
| **Denied** | Request trái quy tắc bắt buộc | Đo decision correctness |
| **Migration completed** | Đã cutover và verify, source xử lý đúng | Không chỉ target instance tồn tại |
| **Decommission completed** | Đã xóa đúng phạm vi và residual xử lý | Không coi DELETE accepted là xong |

### 25.2. Ví dụ chuỗi mẫu số

Trong tháng có **240 nhu cầu cấp resource** từ các nhóm ứng dụng, sau khi loại trùng retry:

- 180 nằm trong các gói shared/dedicated đang hỗ trợ.
- 135 trong 180 chọn self-service IDP.
- 117 trong 135 đạt READY đúng isolation profile mà không có platform engineer thao tác thay.
- 18 hành trình IDP còn lỗi binding, quota hoặc provider.
- 60 nhu cầu còn ngoài scope, chẳng hạn data class hoặc regional DR chưa được hỗ trợ.

| Metric | Công thức | Kết quả |
| --- | --- | ---: |
| Coverage | 180 / 240 | **75%** |
| Adoption trong scope | 135 / 180 | **75%** |
| Success trong IDP starts | 117 / 135 | **86,7%** |
| Self-service completion trong scope | 117 / 180 | **65%** |
| Tỷ trọng toàn bộ nhu cầu được self-service | 117 / 240 | **48,75%** |

Không báo một mình **86,7% success** như bằng chứng rằng gần 90% mọi nhu cầu được phục vụ. Với shared và dedicated, nên phân nhóm ngay từ đầu: nếu quá ít dedicated journeys, một success rate đẹp trên shared không cho biết chất lượng gói dedicated.

### 25.3. Scorecard theo ba chiều

| Chiều | Chỉ số | Câu hỏi sản phẩm |
| --- | --- | --- |
| **Trải nghiệm** | p75 request-to-READY | Developer mất bao lâu để sử dụng được resource? |
| **Trải nghiệm** | Tỷ lệ chọn đúng offering ngay lần đầu | Catalog có giải thích isolation/giới hạn rõ? |
| **Trải nghiệm** | Tỷ lệ tự sửa lỗi policy/quota | Remediation có đủ cụ thể? |
| **Isolation** | Số cross-tenant access violations đã xác nhận | Quyền có thực sự tách tenant? |
| **Isolation** | Số policy false positives | Guardrail có cản nhu cầu hợp lệ? |
| **Isolation** | SLO misses của B khi A burst | Noisy-neighbor có được quản lý? |
| **Isolation** | Số incident có blast radius nhiều tenants | Shared failure domain có chấp nhận được? |
| **Reliability** | p95 latency, throttling/tenant, queue lag | Tenant có đạt mục tiêu dịch vụ? |
| **Reliability** | Restore drill success theo tenant | Có bảo vệ dữ liệu đúng phạm vi? |
| **Operations** | On-call toil và change-related incidents | Shared có làm tăng hỗ trợ phức tạp? |
| **Cost** | Resource utilization và cost per successful job | Pooling có mang lại giá trị? |
| **Cost** | Idle/expired resources, backup residual cost | Cleanup/lifecycle có hiệu quả? |
| **Governance** | Tenant resource có owner, quota, data class | Ownership có còn chính xác? |
| **Migration** | Tỷ lệ chuyển shared/dedicated đạt cutover và cleanup | Có lock-in vận hành không? |

### 25.4. SLI per-tenant cần một nguồn đo đáng tin

Khi provider chỉ có metric tổng cluster, cần thận trọng trước khi tuyên bố “latency của mỗi tenant được đảm bảo”. Một số hệ thống cho phép đo qua proxy, query tags, consumer groups, app spans hoặc resource-specific metrics; mỗi cách có độ chính xác và cost riêng.

Một hợp đồng metric tốt cần:

- Numerator/denominator, cửa sổ đo.
- Tenant resource identity hoặc label có quyền truy cập đúng.
- Các operation được tính/loại trừ.
- Giới hạn lấy mẫu và telemetry missing.
- Owner metric, alert và hành động khi vượt ngưỡng.
- Privacy: không phơi dữ liệu hoặc trace của tenant khác.

### 25.5. Đánh giá trải nghiệm bằng định tính

Hỏi developer:

- Vì sao họ chọn shared hoặc dedicated?
- Họ có hiểu shared phần nào và dedicated phần nào?
- Khi gặp throttling, có thể phân biệt quota với provider outage không?
- Catalog có nói đúng về backup, restore và maintenance không?
- Họ có cách chuyển sang tier khác không?
- Khi một tenant khác gây incident, họ biết kênh hỗ trợ nào không?

Số liệu từ provider không thay thế quan sát tác vụ của người dùng.

## 26. Tình huống tổng hợp: thiết kế ba lớp dịch vụ cho tổ chức nhiều nhóm

**Bối cảnh giả định:** Công ty Hải Đăng có 24 nhóm ứng dụng; nền tảng cung cấp service catalog, template, self-service API, managed database, cache, broker và object storage. Ba nhóm yêu cầu các đặc điểm khác nhau:

| Nhóm | Workload | Đặc điểm |
| --- | --- | --- |
| **team-lab** | Nhiều preview environments cho API mẫu | Dữ liệu giả, tạo/xóa thường xuyên, tải thấp |
| **team-orders** | Đặt hàng production | Giao dịch bền vững, độ tin cậy và khôi phục cao |
| **team-media** | Upload ảnh sản phẩm và xử lý ảnh nền | Object storage lớn, queue có bursts, nhiều worker |
| **team-analytics** | Báo cáo và phân tích đọc | Cần truy cập dữ liệu được duyệt; workload theo lịch |

Hợp đồng nền tảng có hai tier chính:

- **Dev Shared:** dùng chung backend trong phạm vi dev/test; quota và dữ liệu thử; hỗ trợ trong giờ làm việc theo offering.
- **Production Dedicated/High-Isolation:** dành cho workload có yêu cầu cụ thể về isolation, khôi phục và support; không mặc nhiên có multi-region DR nếu chưa được chứng minh.

Các gói phải được đưa qua security/data review, pilot và operational readiness trước khi gọi supported.

### 26.1. Quyết định riêng cho từng resource

| Nhu cầu | Phương án gợi ý | Vì sao | Guardrail |
| --- | --- | --- | --- |
| team-lab DB thử | Shared PostgreSQL server, DB/schema riêng | Nhiều môi trường nhỏ, cost pooling | Role, per-team quota, TTL, backup policy dev |
| team-orders DB production | Dedicated managed DB instance | Data/restore/capacity có yêu cầu độc lập | Private IAM, DR plan, restore drill, owner |
| team-lab cache | Shared cache với ACL được enforce | Dữ liệu tái tạo, tải nhỏ | TTL, memory/quota, fallback |
| team-media image queue | Shared broker có queue riêng nếu load tests đạt | Burst có thể được quản lý bằng quotas | Producer/consumer ACL, rate limit, DLQ |
| team-media object storage | Bucket riêng trong account hỗ trợ | Lifecycle/retention và access policy rõ | Encryption, private, scoped identity, egress budget |
| team-analytics report | Read-only data contract thay vì quyền DB admin | Dữ liệu cần được owner duyệt | Approved view/replica/API, expiry, audit |

Nếu queue team-media tạo tải quá lớn và làm các tenant khác miss SLO, lựa chọn có thể chuyển sang dedicated broker/tier cao hơn. **Quyết định không phải vĩnh viễn**, nhưng chi phí migration cần được tính từ đầu.

### 26.2. Một ngày sự cố noisy-neighbor

Giả định:

1. team-media phát hành tính năng xử lý ảnh mới, đẩy lượng message lên shared broker gấp nhiều lần bình thường.
2. Broker bị áp lực disk/network, queue dev của team-lab có latency cao.
3. team-lab liên hệ hỗ trợ vì queue của họ chậm, trong khi provider báo cluster vẫn còn hoạt động.
4. Dashboard chung không có metric theo tenant nên ban đầu không xác định được nguồn tải.
5. Platform team giảm impact bằng quota/rate control phù hợp và phối hợp giảm publish burst, không tùy tiện xóa message.
6. Sau incident, bổ sung per-tenant attribution, alert lag và review capacity.

**Bài học:** Sự cố có thể xảy ra dù ACL dữ liệu giữa các tenant hoàn toàn đúng. Security isolation và performance isolation cần được đo riêng.

### 26.3. Thay đổi thiết kế sau incident

Nhóm platform cân nhắc ba lựa chọn:

| Lựa chọn | Lợi ích | Rủi ro/chi phí |
| --- | --- | --- |
| Giữ broker shared + thêm quota/fairness | Không phải di chuyển nhiều consumers | Cần enforceable controls và load tests |
| Tách high-volume queue sang broker dedicated | Giảm ảnh hưởng shared broker nội bộ | Chi phí broker mới, migration, on-call |
| Chuyển workload sang managed queue khác đã hỗ trợ | Có thể phù hợp pattern workload | API/semantics, IAM và vận hành thay đổi |

Quyết định dựa trên đo throughput, tenant p95 latency, retry/DLQ, SLO và TCO. Không tạo broker mới ngay chỉ vì cần một phản ứng nhanh trong postmortem, cũng không phủ nhận nhu cầu tách khi bằng chứng rủi ro rõ.

### 26.4. Một migration minh họa của team-orders

team-orders đã thử nghiệm trên shared PostgreSQL dev, chuẩn bị production.

Thay vì chỉ đổi size và giữ resource shared:

1. Chọn Production Dedicated offering có backup/restore được kiểm chứng.
2. Tạo production workload identity khác dev.
3. Dùng dữ liệu migration được phê duyệt, không copy tùy tiện dữ liệu nhạy cảm từ production về dev.
4. Tạo dedicated production DB; kiểm tra schema/driver.
5. Bind order-api production bằng quyền DML đúng; migration job có quyền DDL riêng.
6. Thiết lập monitoring, backup và restore drill theo tier.
7. Test failover/connection behavior trong phạm vi quy định.
8. Chuyển traffic có kiểm soát và quan sát business outcomes.
9. Thu hồi quyền không còn cần, giữ resource cũ theo retention rồi cleanup.

**Production không chỉ là shared dev cộng thêm CPU.** Data policy, reliability, IAM, support và recovery contract đều cần được định nghĩa.

### 26.5. Product review sau một chu kỳ

Giả sử có 40 yêu cầu resource đủ điều kiện trong pilot:

- 32 được tự phục vụ đạt READY.
- 5 thất bại vì IAM/binding/network.
- 3 bị chậm vì shared capacity.
- Có 2 cuộc thử nghiệm cross-tenant access bị deny đúng.
- Có 4 instance dev expired nhưng chưa được cleanup.
- Chưa có restore drill cho một loại database production mới.

Nhóm không nên chỉ báo “80% completion, rollout production ngay”. Nên:

- Ưu tiên sửa binding failures và shared capacity.
- Hoàn tất TTL cleanup và ownership.
- Chứng minh cross-tenant deny phù hợp ở tất cả action quan trọng.
- Thực hiện restore drill trước khi tuyên bố production recovery support.
- Định nghĩa SLO theo tenant và những trường hợp vượt quota.
- Giữ pilot trong scope đến khi guardrails đạt.

**80% trong ví dụ = 32/40**, chỉ là kết quả cohort giả định, không chứng minh toàn tổ chức đạt cùng kết quả.

## 27. Incident response và runbook cho shared capacity

Khi một tenant gây sự cố cho cluster dùng chung, việc xử lý phải tránh hai sai lầm: **đổ lỗi vô căn cứ cho một nhóm** và **mở toàn bộ quyền để nhanh khôi phục**.

### 27.1. Runbook tối thiểu

1. Xác nhận incident scope: tenant nào lỗi, loại resource, operation và business impact.
2. Kiểm tra provider-level health và tenant-level indicators.
3. Nhận diện time window, workload spikes, deploys và quota violations.
4. Phân biệt capacity exhaustion, IAM failure, network disruption và application bug.
5. Thực hiện biện pháp giảm tác động trong quyền và runbook được phê duyệt.
6. Không xóa queue messages, cache keys hoặc DB data của tenant khác để “giải phóng” capacity mà chưa đánh giá dữ liệu.
7. Thông báo cho các tenant bị ảnh hưởng, không làm lộ thông tin nhạy cảm của tenant gây tải.
8. Xác minh recovery bằng SLI theo tenant/app, không chỉ cluster healthy.
9. Ghi timeline, root-cause hypotheses, contributing factors và uncertainty.
10. Đặt action owners: quotas, isolation tier, dashboards, load tests, offering scope và migration khi cần.

### 27.2. Phân loại sự cố

| Tín hiệu | Giả thuyết | Kiểm tra cần làm |
| --- | --- | --- |
| CPU shared DB cao, mọi app chậm | Query/capacity contention | Query/connection attribution theo owner |
| Broker healthy nhưng một queue lag | Consumer/downstream chậm | Consume rate, retry, DLQ, downstream limits |
| Mọi queue cùng lag | Broker capacity/network | Ingest/egress, disk, provider status |
| Cache miss tăng ở nhiều app | Eviction hoặc failover chung | Memory, key churn, source load |
| Bucket requests bị 403 theo một team | IAM/prefix/credential | Role, action, expiry, owner |
| Cluster outage ảnh hưởng cả tenants | Failure domain chung | Provider, network, DNS, shared dependencies |
| Một app bỗng xem được dữ liệu team khác | Security isolation incident | Revoke/isolate, incident process, audit |

### 27.3. Phản hồi cho người dùng

Một thông báo minh bạch có thể nêu:

> “Dịch vụ queue dev shared đang có độ trễ xử lý cao ảnh hưởng tới một số consumer. Chúng tôi đã khoanh vùng ở lớp capacity broker và đang áp dụng kiểm soát tải theo runbook. Các thông điệp có thể được giao lại theo delivery semantics của offering; ứng dụng cần giữ idempotency. Vui lòng dùng dashboard và support route liên kết để xem trạng thái theo queue.”

Không khẳng định mất dữ liệu, không mất dữ liệu hoặc thời điểm khôi phục khi chưa có bằng chứng. Không công bố danh tính/traffic nhạy cảm của tenant khác khi không cần.

## 28. Anti-patterns: những quyết định tưởng đơn giản nhưng khó sửa

| Sai lầm | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| Shared nghĩa là tất cả app dùng chung credential | Dữ liệu/ACL không có ranh giới | Identity và permission profiles riêng |
| Dedicated nghĩa là máy chủ vật lý riêng | Mô tả isolation sai | Công bố cấp instance/cluster/account thực |
| Dùng prefix key trong cache làm security boundary | Prefix có thể không được enforce | ACL thực, negative tests hoặc instance riêng |
| Dùng shared DB schema cho mọi microservice | Coupling schema/migration và quyền ghi | Data owner rõ, schema/database/API contract |
| Tenant dùng chung DB admin role | Có thể thay đổi dữ liệu tenant khác | Least-privilege roles và migration identity |
| Coi shared broker là public topic | Lộ dữ liệu và routing sai | ACL/retention/consumer groups đúng scope |
| Tăng worker khi queue lag mà không xem downstream | Retry storm và resource waste | Backpressure, processing metrics |
| Một bucket chung nhưng retention khác biệt | Xóa sai hoặc giữ dữ liệu quá lâu | Data-class policy và isolation phù hợp |
| Chỉ đo cluster availability | Che noisy-neighbor theo tenant | SLI/quota/latency per-tenant |
| Quota chỉ có trong form | Client có thể bypass, không bảo vệ capacity | Server/provider enforcement |
| Cho shared và dedicated cùng SLO dù thực tế khác | Kỳ vọng sai | Contract theo tier có bằng chứng |
| Mọi dev app đều dedicated cluster | Underutilization, cost và ops toil | Shared gói dev có guardrails |
| Mọi production app đều shared vì rẻ | Không đáp ứng risk/availability | Hard gates và scenario review |
| Tính cost shared bằng tổng hóa đơn rồi chia đều mọi team | Chargeback không phản ánh tải/quota | Fixed + variable attribution minh bạch |
| Backup shared instance, hứa restore riêng tenant trong 10 phút | RTO giả | Drill, export/restore path hoặc dedicated |
| Không có owner cho shared resource | Không ai duyệt change/delete | Infra owner và data/tenant owner |
| Một team có thể xóa cluster chung qua self-service | Blast radius lớn | Tenant-scoped delete và approval |
| Thay shared engine mà không biết consumers | Break compatibility | Dependency inventory, phased upgrade |
| Dời tenant sang dedicated chỉ bằng đổi DNS | Data inconsistency và credential issues | Planned migration, verification, cutover |
| Shared incident bị che bởi chỉ số tổng | Không thấy cohort chịu thiệt | Segmented scorecard và incident review |
| Chọn theo scoring dù policy cấm | Vượt ràng buộc bắt buộc | Mandatory gate trước trade-off |
| Không công bố giới hạn isolation | Developer hiểu sai mức bảo đảm | Offering card: shared/dedicated ở lớp nào |
| Xóa dữ liệu dev khi hết TTL mà không kiểm tra owner | Có thể phá batch/DR/test | Confirmation, retention, lifecycle review |

## 29. Bài tập: chọn kiến trúc cho bốn workload

**Bối cảnh giả định:** Một công ty có 18 nhóm ứng dụng, managed PostgreSQL, cache, message broker và object storage. IDP có SSO, workload identity, service catalog, template, IaC, quota và telemetry nhưng **chưa có dashboard per-tenant latency** cho broker.

Các nhu cầu mới:

- **A — Sandbox API:** 10 môi trường thử mỗi tháng, dữ liệu giả, không cần HA, muốn tự xóa sau 14 ngày.
- **B — Order Production:** giao dịch có dữ liệu cần bảo vệ, yêu cầu restore riêng và maintenance không ảnh hưởng app khác.
- **C — Media Processor:** 4 ứng dụng publish vào queue theo burst, consumer xử lý ảnh và gọi API downstream có rate limit.
- **D — Analytics:** cần đọc các view được duyệt từ order domain, không được phép sửa schema.
- **E — File Archive:** dữ liệu phải giữ lâu theo data policy, trong khi bucket dùng chung hiện xóa object thử nghiệm sau 30 ngày.

Trong một kỳ có 160 nhu cầu cấp resource sau khi loại trùng retry, gồm 120 nhu cầu thuộc gói hỗ trợ, 90 trong số 120 chọn IDP và 72 trong 90 đạt READY theo đúng permission/isolation profile, không cần platform engineer thao tác thay.

### 29.1. Nhiệm vụ

1. Chọn shared hoặc dedicated cho database của A và B; định nghĩa rõ **shared/dedicated ở lớp nào**.
2. Đối với B, nêu những điều kiện **bắt buộc** về data policy, backup/restore, failure domain và hỗ trợ trước khi cân nhắc giá.
3. Thiết kế queue offering cho C: topology, producer/consumer ACL, quota, fairness, DLQ và monitoring.
4. Phân biệt việc chia sẻ **dữ liệu** của D với đồng trú database instance; đề xuất quyền/read contract.
5. Đối với E, giải thích vì sao lifecycle hiện tại không phù hợp và đề xuất boundary/retention khác.
6. Thiết kế một negative authorization test cho database, cache, queue và object storage mà không dùng thao tác xóa thật.
7. Lập bảng so sánh shared vs dedicated theo cost, SLO, isolation, blast radius, backup, migration và owner.
8. Tính coverage, adoption trong scope, success trên IDP starts, self-service completion trong scope và tỷ trọng toàn nhu cầu được tự phục vụ.
9. Nếu broker có sự cố noisy-neighbor, đặt bốn SLI/guardrails cần đo và một runbook khắc phục ngắn.
10. Thiết kế request API cho một shared queue và một dedicated database; chỉ rõ idempotency, owner và READY.
11. Đề xuất kế hoạch chuyển queue C từ shared sang dedicated nếu load tests chứng minh shared không đáp ứng.
12. Lập một TCO giả định cho 6 team dùng DB shared và dedicated, nêu fixed/variable cost và ít nhất hai giả định bất định.
13. Phân biệt việc Delete một tenant logical database với Delete shared cluster và đưa ra kiểm tra retention/dependency.
14. Nêu tiêu chí quyết định khi **không nên** tạo thêm offering mới mà chỉ cần tăng quota/preset hoặc sửa UX.

### 29.2. Gợi ý tính toán

\[
Coverage=120/160=75\%
\]

\[
Adoption_{\text{scope}}=90/120=75\%
\]

\[
Success_{\text{started}}=72/90=80\%
\]

\[
SelfService_{\text{scope}}=72/120=60\%
\]

\[
SelfService_{\text{overall}}=72/160=45\%
\]

Kết quả 80% success trên người đã chọn IDP không có nghĩa 80% toàn bộ nhu cầu của tổ chức đều được phục vụ. Nếu phần lớn nhu cầu dedicated bị từ chối vì chưa có tier hỗ trợ, cần phát hiện bằng cách phân khúc theo offering, không giấu dưới một tỷ lệ shared.

### 29.3. Gợi ý lời giải theo quyết định

**A:** Shared dev DB/schema/instance trong quota là ứng viên tốt nếu isolation được enforce, dữ liệu giả, TTL và cleanup đủ an toàn. Không bắt buộc mỗi preview environment có cluster riêng.

**B:** Dedicated production instance hoặc boundary mạnh hơn có thể phù hợp khi restore độc lập, failure-domain và governance được kiểm chứng. Tuy nhiên cần kiểm tra common dependencies và khả năng thực hiện recovery; từ “dedicated” không tự tạo SLA.

**C:** Shared broker chỉ phù hợp khi quota, per-tenant metrics, fairness và downstream rate limits được quản lý. Nếu burst của C ảnh hưởng nhiều tenant, có bằng chứng để tách hoặc dùng một gói specialized; vẫn phải xử lý consumer idempotency/DLQ.

**D:** Nên dùng read-only view/API/data sharing contract với resource owner phê duyệt, identity riêng, audit và thời hạn. Không dùng runtime DB admin credential của order-api.

**E:** Cần boundary/lifecycle riêng hoặc rule retention được enforce đúng theo data class, không thể áp rule xóa 30 ngày cho dữ liệu phải giữ dài hạn.

**TCO:** So sánh trong cùng phạm vi dịch vụ và độ tin cậy, gồm fixed capacity, variable usage, monitoring, security, backup/restore, support, migration và lifecycle. Không gọi shared rẻ hơn chỉ vì số instance thấp.

## 30. Checklist trước khi công bố shared/dedicated offering

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Tenant được định nghĩa nhất quán? | Team/app/customer identity và owner rõ |
| Phân biệt shared platform và shared dữ liệu? | Hợp đồng nêu chính xác lớp chia sẻ |
| Dedicated cấp nào? | Logical DB, instance, cluster, account hay key |
| Scope và exclusions có rõ? | Environment, data class, runtime, region, tier |
| Có mandatory isolation gates? | Policy được kiểm tra trước khi cho tạo |
| Có trust boundary và data-owner review? | Authn/Authz, approval cho cross-team |
| Service binding có identity riêng? | Consumer, resource, action và lifecycle |
| Không dùng credential admin chung? | Least privilege và secret management |
| Network/TLS/private access đúng? | Positive connectivity và negative tests |
| Shared DB có schema/role isolation? | Grants, owner và forbidden action denied |
| Shared cache có ACL/quota enforce được? | Test command/keyspace và noisy-neighbor |
| Shared broker có queue/topic/consumer entitlement? | Publish/consume ACL, DLQ và retention |
| Shared bucket có prefix/bucket IAM đúng? | Object permissions và lifecycle per data class |
| Per-tenant usage/metrics có đo được? | Latency, throughput, errors, throttling |
| Capacity và noisy-neighbor đã được kiểm thử? | Load test trong giới hạn an toàn |
| SLO và failure domain được công bố? | Theo tenant/tier, không chỉ provider SLA |
| Backup/restore isolation đã được kiểm tra? | Restore drill và retention contract |
| Có owner cho hạ tầng và dữ liệu? | Infra owner, data/tenant owner và support route |
| Có capacity headroom và quotas? | Limits và cách xin tăng được thực thi |
| TCO gồm support và migration? | Fixed, variable, backup và residual cost |
| Chargeback shared có giả định rõ? | Usage metrics và cách phân bổ |
| API có idempotency và READY verification? | Retry không tạo trùng hoặc cấp quyền sai |
| Delete tenant khác Delete cluster? | Scope, dependency, data safety và approval |
| Có lộ trình chuyển tier? | Migration/cutover/rollback limits |
| Có version/upgrade plan cho shared consumers? | Compatibility inventory và thông báo |
| Có kiểm tra cost fairness? | Noisy tenant không làm hóa đơn nhóm khác vô lý |
| Incident truyền thông đúng phạm vi? | Tenant impact và không lộ dữ liệu chéo |
| Có scorecard theo offering/cohort? | Coverage, adoption, completion, SLO, cost |
| Không coi scoring thay security policy? | Mandatory gate không được bù bằng điểm |
| Pilot và guardrails đã đạt? | Developer hoàn tất job và isolation có bằng chứng |

## 31. Ghi nhớ

- **Shared hay dedicated không phải lựa chọn nhị phân ở mọi lớp.** Cần nói rõ chia sẻ **instance, cluster, account, network, key, schema, queue, bucket** hay chỉ dùng chung nền tảng quản lý.
- **Dùng chung hạ tầng không tự động cho phép chia sẻ dữ liệu.** Identity, ACL/IAM, network, policy, owner và application authorization phải được enforce riêng.
- **Dedicated không đồng nghĩa máy vật lý riêng, security tuyệt đối hay không có common-mode failure.** Đánh giá boundary thật và phụ thuộc còn dùng chung.
- Một lựa chọn phải đi qua **ràng buộc bắt buộc về data policy, trust, isolation, recovery và support** trước khi so sánh cost/performance.
- Database shared có thể dùng DB/schema riêng nhưng vẫn chung CPU/IO/connection, upgrade và restore; cache shared cần kiểm soát eviction/fairness; broker shared cần queue/topic ACL và capacity; object storage cần bucket/prefix policy và retention tương thích.
- **Noisy neighbor** là thất bại cách ly hiệu năng, có thể xảy ra dù access isolation đúng. Dùng quota, rate limiting, per-tenant telemetry, capacity planning và kiểm thử tải.
- SLO shared nên phản ánh **trải nghiệm theo tenant**, không chỉ mức healthy của cluster. Cần biết blast radius và giới hạn phục hồi.
- Backup/restore, retention, migration và delete khác nhau giữa shared/dedicated. Không xóa backend chung chỉ vì một application ngừng dùng.
- Service catalog phải công bố **isolation profile, quyền, quota, tier, SLO/support, failure domain, chi phí và đường migration** để developer chọn đúng.
- **TCO** bao gồm fixed/variable usage, security, hỗ trợ, backup, incident, migration và lifecycle. Không tuyên bố shared luôn tiết kiệm hoặc dedicated luôn đáng tin hơn.
- Một IDP trưởng thành có đường self-service để **tạo, bind, scale, chuyển tier, vận hành và thu hồi** theo đúng owner, trong khi guardrail không bị hy sinh để tăng adoption.

**Câu hỏi tự kiểm tra:** Hai ứng dụng có quyền dữ liệu tách biệt trên một shared broker, nhưng khi một ứng dụng tăng publish gấp mười lần thì consumer của ứng dụng kia thường xuyên vượt mục tiêu độ trễ. Bạn cần thêm bằng chứng, giới hạn, SLI và quyết định kiến trúc nào trước khi kết luận nên tách dedicated broker?
