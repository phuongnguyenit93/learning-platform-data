# Kiểm tra điều kiện huy động nhóm phụ thuộc và nhà cung cấp

Một incident production có thể bắt đầu ở dịch vụ của nhóm nhưng nguyên nhân hoặc biện pháp khắc phục lại nằm trong một dependency do nhóm khác hoặc nhà cung cấp vận hành. Ví dụ, API nội bộ tăng timeout vì database dùng chung bị quá tải; đăng nhập thất bại do identity provider; thanh toán bị gián đoạn do payment gateway; hoặc nhiều service cùng mất kết nối vì lỗi DNS, network hay cloud region. Nếu nhóm chỉ có danh sách tên dependency mà không biết ai sở hữu, cách liên hệ, điều kiện hỗ trợ và thông tin cần cung cấp, thời gian điều tra sẽ kéo dài ngay lúc tác động đang tăng.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, khả năng huy động nhóm phụ thuộc và nhà cung cấp là một phần của incident readiness. Trước khi đưa dịch vụ vào production, nhóm cần biết dependency nào có thể ảnh hưởng tới hành trình nghiệp vụ, ai chịu trách nhiệm từng lớp, khi nào phải gọi nhóm nội bộ hoặc vendor, quyền hỗ trợ nào đã được mua, và cách phối hợp khi sự cố vượt khỏi quyền kiểm soát của đội trực. Operational Readiness Review (ORR) cần kiểm tra các điều kiện này bằng dependency map, contact matrix, support entitlement, runbook, incident evidence và kết quả diễn tập.

Mục tiêu là để người trực có thể huy động đúng owner đủ sớm, cung cấp ngữ cảnh kỹ thuật có thể hành động và tiếp tục điều phối dịch vụ trong khi dependency owner hoặc vendor điều tra phần của họ.

## 1. Khi nào cần huy động nhóm phụ thuộc hoặc nhà cung cấp?

Không phải mọi lỗi ứng dụng đều cần gọi dependency owner. Huy động thêm nhóm khi có bằng chứng hoặc giả thuyết hợp lý rằng thành phần nằm ngoài quyền kiểm soát của nhóm trực có thể gây ra tác động, hoặc cần quyền/chuyên môn mà nhóm hiện tại không có.

Các tình huống thường gặp:

- Nhiều service cùng gặp lỗi tới một database, cache, message broker hoặc API dùng chung.
- DNS lookup, TLS handshake, routing hoặc kết nối network lỗi ở nhiều workload.
- Identity provider không cấp token, xác thực chậm hoặc thay đổi policy ngoài dự kiến.
- Payment gateway, shipping provider hoặc SaaS integration trả lỗi, timeout hoặc quota.
- Cloud control plane, storage, load balancer hoặc managed database có dấu hiệu suy giảm.
- Consumer lag tăng do broker, partition hoặc subscription gặp vấn đề.
- Backup, replication hoặc restore phụ thuộc vào một hệ thống ngoài nhóm.
- Một vendor thông báo maintenance, security advisory hoặc incident ảnh hưởng dịch vụ.
- Khắc phục cần quyền truy cập, thay đổi cấu hình hoặc hành động chỉ dependency owner/vendor được phép thực hiện.

### Dấu hiệu cần escalation

| Dấu hiệu | Hành động gợi ý |
|---|---|
| Lỗi xuất hiện đồng thời ở nhiều service dùng chung dependency | Huy động dependency owner và kiểm tra blast radius |
| Application health tốt nhưng request tới dependency thất bại | Gọi owner của dependency với request ID và timestamp |
| Latency/error bắt đầu cùng thời điểm vendor change hoặc maintenance | Mở vendor case, đối chiếu status/maintenance notice |
| Có lỗi DNS, certificate, route hoặc network trên nhiều host | Huy động network/platform owner; vendor nếu phần hạ tầng thuộc họ |
| Provider quota/rate limit hoặc account restriction | Gọi integration owner và vendor support theo entitlement |
| Cần thay đổi IAM, account, database hoặc cloud resource ngoài quyền on-call | Huy động người có quyền phê duyệt/thực thi |
| Tác động nghiêm trọng hoặc nhiều nhóm cùng tham gia | Kích hoạt incident commander và workstream song song |

Không đợi root cause được chứng minh tuyệt đối mới gọi chuyên gia. Có thể mở một workstream điều tra dependency trong khi nhóm service tiếp tục kiểm tra ứng dụng. Ghi rõ giả thuyết và bằng chứng hiện có để tránh biến một khả năng thành kết luận.

## 2. Phân biệt dependency nội bộ, dependency dùng chung và vendor

Quyền sở hữu và cơ chế hỗ trợ khác nhau theo loại dependency. Dependency nội bộ có thể được điều phối qua service catalog và on-call schedule; vendor cần support contract, account reference, case ID và quy trình escalation riêng.

| Loại dependency | Ví dụ | Đầu mối thường cần |
|---|---|---|
| Nội bộ, cùng nhóm | Module, worker hoặc database do cùng service team quản lý | Service owner/on-call |
| Nội bộ, nhóm khác | Shared database, identity platform, network, messaging | Dependency owner và specialist on-call |
| Nền tảng dùng chung | Kubernetes, cloud landing zone, observability, secrets platform | Platform/SRE on-call |
| Nhà cung cấp managed service | Cloud database, object storage, CDN, DNS | Cloud/platform owner và vendor support |
| SaaS/API bên ngoài | Identity SaaS, payment gateway, email, fraud provider | Integration owner và vendor support |
| Đối tác nghiệp vụ | Logistics, bank, payment processor hoặc data provider | Business/domain owner và partner contact |

Một dependency có thể có nhiều lớp sở hữu. Ví dụ, ứng dụng dùng managed database: service team sở hữu schema, query và connection pool; platform team sở hữu network và cloud configuration; cloud provider sở hữu managed control plane và phần hạ tầng theo hợp đồng. Khi incident xảy ra, cần phân chia câu hỏi và bằng chứng theo từng lớp.

### Không chuyển toàn bộ trách nhiệm cho dependency owner

Nhóm sở hữu dịch vụ vẫn chịu trách nhiệm với hành trình người dùng, SLI/SLO, workaround, status update và quyết định vận hành trong phạm vi được giao. Dependency owner hoặc vendor điều tra thành phần của họ. Việc mở support case không tự động chuyển incident ownership.

## 3. Lập dependency inventory trước production

Dependency inventory là danh sách các thành phần bên ngoài ranh giới sở hữu trực tiếp của service nhưng có thể ảnh hưởng đến hoạt động của nó. Danh sách cần phục vụ định tuyến và quyết định, không chỉ là sơ đồ kiến trúc.

Thông tin nên lưu cho từng dependency:

- Tên chuẩn và loại dependency.
- Service/function nào sử dụng.
- Owner nội bộ và nhóm on-call.
- Vendor/provider, product, account hoặc tenant reference nếu có.
- Environment, region và endpoint liên quan.
- Mức độ quan trọng đối với hành trình nghiệp vụ.
- Failure mode và dấu hiệu phát hiện.
- Timeout, retry, circuit breaker, quota và capacity assumption.
- Data classification hoặc privilege được trao.
- Support plan, support hours và escalation entitlement.
- Contact chính, contact dự phòng và kênh khẩn cấp.
- Runbook, dashboard, status page và contract link.
- Workaround, failover hoặc degraded mode đã được xác minh.
- Ngày xác minh thông tin gần nhất và người chịu trách nhiệm cập nhật.

### Xác định dependency trọng yếu

Không phải mọi thư viện hoặc API đều cần vendor escalation. Ưu tiên những dependency có một hoặc nhiều đặc điểm:

- Là điểm duy nhất để hoàn tất hành trình cốt lõi.
- Không có fallback hoặc phương án thay thế.
- Có thể làm mất, sai hoặc lộ dữ liệu.
- Có quyền cao hoặc nằm trong trust boundary quan trọng.
- Được nhiều service dùng chung nên blast radius lớn.
- Có thời gian phục hồi dài hoặc phụ thuộc support của vendor.
- Có quota, SLA hoặc maintenance window ảnh hưởng tới SLO.

### Phân biệt runtime và operational dependency

Runtime dependency tham gia trực tiếp vào xử lý request hoặc job, ví dụ database, broker, DNS và payment API. Operational dependency hỗ trợ vận hành, ví dụ identity console, CI/CD, secret manager, observability, paging provider hoặc backup control plane. Operational dependency có thể không nằm trên request path nhưng nếu hỏng, nhóm có thể mất khả năng deploy, quan sát hoặc ứng phó sự cố.

## 4. Dependency map và blast radius

Dependency map thể hiện service gọi hoặc phụ thuộc vào thành phần nào, qua giao thức nào, theo chiều nào và có phương án dự phòng không. Nó giúp IC xác định nhóm nào cần huy động và nhóm nào có thể bị ảnh hưởng khi một dependency gặp sự cố.

~~~mermaid
flowchart LR
    U[Users / Clients] --> G[API Gateway]
    G --> S[Order Service]
    S --> D[(Managed Database)]
    S --> Q[Message Broker]
    Q --> W[Fulfillment Worker]
    S --> I[Identity Provider]
    S --> P[Payment Provider]
    D --> C[Cloud Platform]
    Q --> C
    P --> V[Vendor Support]
    I --> V
    C --> CV[Cloud Provider Support]
~~~

Sơ đồ minh họa các loại quan hệ. Dependency map thực tế cần thể hiện thêm owner, region, criticality, timeout, fallback và support contact. Một sơ đồ chỉ có đường nối mà không có thông tin vận hành chưa đủ để định tuyến incident.

### Các câu hỏi về blast radius

- Nếu dependency ngừng hoàn toàn, service nào bị ảnh hưởng?
- Chỉ một region/tenant/operation hay toàn bộ traffic?
- Có dependency khác cùng provider hoặc cùng failure domain không?
- Failover có chuyển sang cùng control plane hoặc cùng network không?
- Có thể tiếp tục phục vụ read-only hoặc degraded mode không?
- Queue có thể giữ backlog trong thời gian dependency ngừng không?
- Khi dependency phục hồi, backlog hoặc retry có tạo tải đột biến không?
- Có dữ liệu nào cần đối soát sau khi kết nối trở lại?

### Shared dependency

Một dependency dùng chung có thể ảnh hưởng nhiều dịch vụ cùng lúc. Cần biết shared owner, cơ chế incident coordination và cách tránh nhiều team cùng gửi yêu cầu mâu thuẫn tới vendor. Với incident diện rộng, nên có một đầu mối nội bộ tổng hợp tác động và một workstream cho từng service.

## 5. Xác định quyền sở hữu và trách nhiệm theo lớp

Mỗi dependency cần một accountable owner nội bộ ngay cả khi vendor chịu trách nhiệm vận hành sản phẩm. Owner nội bộ chịu trách nhiệm duy trì contact, hiểu hợp đồng, biết giới hạn và điều phối khi xảy ra incident.

| Vai trò | Trách nhiệm |
|---|---|
| Service owner | Đánh giá tác động tới service, quyết định degraded mode và giữ incident ownership |
| Dependency owner | Chẩn đoán thành phần nội bộ, cung cấp trạng thái và kế hoạch khắc phục |
| Platform/cloud owner | Điều phối nền tảng, account, network, IAM và provider relationship |
| Vendor/partner manager | Quản lý hợp đồng, support entitlement, renewal và escalation contact |
| Incident commander | Điều phối nhiều workstream, severity, timeline và quyết định |
| Technical lead | Tổng hợp giả thuyết kỹ thuật, phân công điều tra và đánh giá bằng chứng |
| Business/domain owner | Đánh giá tác động nghiệp vụ, workaround và chấp nhận gián đoạn |
| Security/data owner | Đánh giá dữ liệu, quyền, privacy, integrity và nghĩa vụ liên quan |

RACI có thể được dùng để phân biệt Responsible, Accountable, Consulted và Informed. Mỗi dependency nên có một accountable owner; không để nhiều nhóm cùng được ghi là “owner” nhưng không ai chịu trách nhiệm cập nhật contact và runbook.

## 6. Chuẩn bị contact matrix cho dependency và vendor

Contact matrix phải dùng được ngoài giờ và trong incident. Một địa chỉ email chung có thể phù hợp cho support thường lệ nhưng không đủ cho SEV-1.

Thông tin tối thiểu:

- Dependency/provider name và product.
- Internal accountable owner.
- Primary specialist/on-call và backup.
- Vendor support portal và account/contract reference.
- Support tier hoặc entitlement.
- Support hours, timezone và holiday coverage.
- Severity mapping nội bộ với vendor severity.
- Emergency phone/hotline hoặc incident bridge procedure.
- Escalation manager/customer success/technical account contact nếu có.
- Thời hạn phản hồi theo hợp đồng hoặc support plan.
- Cách mở case và thông tin cần cung cấp.
- Ngày kiểm tra gần nhất và người xác minh.

### Kiểm tra contact thực tế

- Đăng nhập được support portal bằng account được ủy quyền.
- Có thể mở case test hoặc xác minh quyền mở case.
- Hotline còn hoạt động và yêu cầu xác thực phù hợp.
- Người trực biết account/tenant nào cần chọn.
- Support entitlement còn hiệu lực.
- Contact dự phòng có thể tiếp quản.
- Vendor biết service/account nào là production-critical nếu hợp đồng yêu cầu.

Không lưu password hoặc API token truy cập vendor portal trong contact matrix. Lưu link tới secret manager hoặc quy trình truy cập được kiểm soát.

## 7. Hiểu support contract, SLA và entitlement

Support contract quy định loại hỗ trợ mà tổ chức có thể yêu cầu. SLA của sản phẩm thường nói về mức độ sẵn sàng hoặc service credit; support response target nói về thời gian nhà cung cấp phản hồi case. Hai loại cam kết này khác nhau.

### Các thông tin cần xác minh

- Product/plan/tier đang được sử dụng.
- Account, subscription hoặc tenant nằm trong hợp đồng.
- 24x7 hay business-hours support.
- Severity definitions và response target.
- Kênh mở case cho từng severity.
- Điều kiện gọi emergency hotline.
- Named support contact hoặc technical account manager.
- Quy định về region, data residency và quyền chia sẻ log.
- Support cho security incident và vulnerability.
- Escalation khi vendor không phản hồi.
- Quy trình maintenance notification và incident status.
- Contract expiry, renewal và service credit process.

### Không nhầm response time với resolution time

Vendor có thể cam kết phản hồi ban đầu trong một khoảng thời gian nhưng không cam kết khôi phục hoàn toàn trong cùng khoảng đó. Nhóm cần lập kế hoạch vận hành dựa trên khả năng thực tế, workaround và recovery objective; không hứa với khách hàng rằng vendor sẽ giải quyết đúng thời gian response target.

### Mapping severity nội bộ và vendor

Vendor có thể dùng P1/P2/P3, Critical/High hoặc Business Impact. Cần có mapping đã xác nhận để người trực không chọn sai severity khi mở case.

| Severity nội bộ | Tác động điển hình | Mức vendor cần xem xét |
|---|---|---|
| SEV-1 | Production core path ngừng hoặc data/security impact nghiêm trọng | Highest/emergency support theo entitlement |
| SEV-2 | Chức năng quan trọng suy giảm, workaround hạn chế | High/urgent support |
| SEV-3 | Tác động có phạm vi, workaround khả dụng | Standard priority theo policy |
| SEV-4 | Câu hỏi hoặc vấn đề không khẩn cấp | Normal support queue |

Đây chỉ là ví dụ mapping. Phải dùng taxonomy và quyền hỗ trợ ghi trong hợp đồng của provider cụ thể.

## 8. Điều kiện kích hoạt vendor escalation

Nên định nghĩa trước trigger thay vì để người trực tự quyết định trong lúc sự cố.

Các trigger có thể gồm:

- Dependency lỗi vượt ngưỡng trong một khoảng thời gian đã định.
- Nhiều customer/service/region bị ảnh hưởng.
- Có dấu hiệu lỗi thuộc managed service hoặc control plane.
- Internal troubleshooting đã loại trừ các nguyên nhân phổ biến.
- Cần vendor kiểm tra backend telemetry hoặc hành động chỉ họ có quyền.
- Có data integrity, security hoặc privacy impact.
- Vendor status page xác nhận incident liên quan nhưng cần case riêng cho account.
- Workaround nội bộ không khả dụng hoặc sắp vượt RTO.

### Không chờ quá lâu để mở case

Với SEV-1, có thể mở case sớm song song với điều tra nội bộ khi có bằng chứng hợp lý. Không cần chờ mọi log đã thu thập xong. Bổ sung evidence theo từng vòng cập nhật. Với SEV-3/SEV-4, có thể theo quy trình support thường lệ nếu không có rủi ro lan rộng.

### Khi nào cần gọi manager hoặc executive escalation?

- Vendor không acknowledge theo support target.
- Incident vượt thời gian phục hồi nội bộ có thể chấp nhận.
- Cần quyết định từ vendor về region, data recovery hoặc security containment.
- Có nhiều khách hàng hoặc nhiều service bị ảnh hưởng.
- Case bị chuyển vòng hoặc không có technical owner.
- Có nghĩa vụ pháp lý, privacy hoặc customer commitment cần điều phối cấp cao.

Executive escalation không thay thế technical case. Luôn giữ case ID và technical workstream để quyết định quản lý có căn cứ.

## 9. Chuẩn bị evidence packet cho dependency owner/vendor

Thông tin gửi vendor cần đủ để họ tái hiện hoặc tìm request trong hệ thống của họ, nhưng không được tiết lộ secret hoặc dữ liệu không cần thiết.

Evidence packet nên gồm:

- Incident ID, support case ID và severity.
- Provider product, account/tenant reference và region.
- Resource ID, endpoint hoặc service identifier.
- Thời điểm bắt đầu, thời điểm phát hiện và timezone (ưu tiên UTC).
- Request/correlation ID, trace ID hoặc provider transaction reference.
- Error code, status code và thông điệp đã redaction.
- Latency/error rate, retry count, timeout và throughput.
- Expected behavior và observed behavior.
- Phạm vi ảnh hưởng: service, tenant, region, request type.
- Thay đổi gần đây: deployment, config, certificate, policy hoặc provider change.
- Kết quả kiểm tra từ nhiều network/failure domain.
- Workaround đã thử, kết quả và rủi ro.
- Câu hỏi cụ thể cần vendor xác minh.
- Contact nội bộ và lịch cập nhật tiếp theo.

### Chất lượng evidence

- Dùng timestamp UTC và đồng bộ thời gian giữa hệ thống.
- Ghi query/filter và time window để kết quả có thể tái lập.
- Giữ raw evidence trong hệ thống nội bộ có quyền phù hợp.
- Chia sẻ bản đã redaction theo kênh vendor được phê duyệt.
- Không gửi password, token, private key, session cookie hoặc payload đầy đủ nếu không cần.
- Ghi rõ metric nào là nội bộ và metric nào do provider cung cấp.
- Phân biệt sự kiện đã xác nhận với giả thuyết.

Một packet tốt có thể bắt đầu ngắn rồi được bổ sung. Không trì hoãn mở case nghiêm trọng chỉ vì chưa hoàn thành tài liệu dài.

## 10. Quy trình mở và quản lý vendor case

### Trước khi mở case

1. Xác nhận provider/product/account/region.
2. Kiểm tra status page và maintenance notice.
3. Xác định impact và severity theo mapping.
4. Kiểm tra entitlement và kênh khẩn cấp.
5. Chuẩn bị evidence packet tối thiểu.
6. Chỉ định internal case owner.

### Khi mở case

1. Chọn đúng account và support plan.
2. Chọn severity theo tác động, không phóng đại để được ưu tiên.
3. Mô tả expected/observed behavior và thời điểm.
4. Đính kèm evidence đã redaction.
5. Ghi case ID vào incident record.
6. Yêu cầu xác nhận scope, technical owner và next update.

### Trong khi vendor điều tra

- Ghi lại từng update và người cung cấp.
- Yêu cầu giả thuyết, bằng chứng và hành động tiếp theo.
- Chạy test nội bộ theo đề xuất nhưng đánh giá blast radius trước.
- Cập nhật impact và severity nếu thay đổi.
- Theo dõi response target và escalation timer.
- Duy trì workaround, SLI monitoring và stakeholder updates.
- Không thực hiện thay đổi rủi ro cao chỉ dựa trên lời khuyên miệng chưa được ghi nhận nếu policy yêu cầu phê duyệt.

### Khi vendor đề xuất workaround

Xác minh:

- Workaround ảnh hưởng endpoint, region, tenant hoặc data nào?
- Có làm thay đổi durability, consistency, security hoặc privacy không?
- Có giới hạn thời gian hoặc side effect nào?
- Có thể quay lại trạng thái trước không?
- Ai chịu trách nhiệm thực hiện và theo dõi?
- Điều kiện nào cho phép gỡ workaround?

Ghi lại quyết định và approver nội bộ. Vendor recommendation không thay thế change approval của tổ chức.

## 11. Shared responsibility và ranh giới hỗ trợ

Với managed service hoặc SaaS, nhà cung cấp chịu trách nhiệm một phần hạ tầng và dịch vụ; khách hàng vẫn chịu trách nhiệm cấu hình, identity, dữ liệu, network path, client behavior và cách tích hợp. Cần hiểu ranh giới này trước incident.

Ví dụ với managed database:

| Lớp | Owner thường gặp | Bằng chứng cần kiểm tra |
|---|---|---|
| Query, schema, transaction logic | Service/data team | Query plan, lock, application trace |
| Connection pool, retry, timeout | Service team | Pool metric, retry pattern, timeout |
| Subnet, security group, DNS, route | Platform/network team | Network flow, route, policy |
| Database parameter do khách hàng cấu hình | Platform/database owner | Parameter change, config revision |
| Managed host/control plane | Cloud provider | Provider telemetry, support case |
| Backup policy và restore test | Có thể chia sẻ giữa khách hàng và provider | Backup config, restore evidence, contract |

Không mặc định provider chịu trách nhiệm backup, encryption key hoặc restore chỉ vì database là managed. Kiểm tra hợp đồng và cấu hình thực tế.

### Ranh giới cần ghi trong runbook

- Thành phần nào do tổ chức vận hành?
- Thành phần nào do vendor vận hành?
- Ai có quyền xem log/metric ở mỗi lớp?
- Ai có thể thực hiện failover, restore hoặc revoke?
- Những hành động nào cần vendor support?
- Dữ liệu nào được phép chia sẻ ra ngoài?
- Khi vendor không thể khôi phục, tổ chức có phương án nào?

## 12. Phối hợp incident nhiều dependency

Incident có thể liên quan nhiều dependency cùng lúc hoặc một dependency dùng chung gây ảnh hưởng dây chuyền. Cần tổ chức workstream và tránh mở nhiều case không nhất quán.

### Mô hình điều phối

- Incident commander giữ severity, timeline và quyết định tổng.
- Service technical lead giữ giả thuyết về hành vi service.
- Mỗi dependency có một liaison/owner chịu trách nhiệm kỹ thuật.
- Vendor case owner nội bộ theo dõi support case và cập nhật bridge.
- Communications lead tổng hợp tác động cho support/business.
- Scribe ghi quyết định, bằng chứng và action.

### Khi nhiều service bị ảnh hưởng

Chọn một incident coordination channel chung nếu có shared dependency. Mỗi service gửi impact summary theo cùng định dạng. Shared dependency owner hoặc platform team tổng hợp dữ liệu; tránh để từng service tự gửi thông tin trái ngược tới vendor.

### Phân biệt incident cha và incident con

Một shared provider outage có thể là incident cha, các service cụ thể có incident con hoặc workstream. Liên kết ID giữa các record để tránh mất ownership. Đóng incident con khi service đã phục hồi và đối soát xong; incident cha có thể tiếp tục tới khi provider xác nhận root cause hoặc follow-up.

## 13. Workaround, failover và degraded mode

Khi dependency bị lỗi, nhóm cần biết có thể tiếp tục phục vụ ở mức nào. Workaround có thể là failover sang region khác, queue request, tắt tính năng phụ, chuyển read-only hoặc dùng provider dự phòng.

### Đánh giá trước khi kích hoạt

- Fallback có thực sự độc lập với dependency đang lỗi không?
- Có cùng account, network, DNS, identity hoặc control plane không?
- Dữ liệu giữa primary và secondary có đủ mới và nhất quán không?
- Có nguy cơ split-brain hoặc duplicate write không?
- Quota/capacity của fallback đủ cho tải không?
- Có thể chuyển traffic và quay lại an toàn không?
- Có cần thông báo khách hàng hoặc business owner không?
- Có giới hạn chức năng hoặc dữ liệu nào cần nêu rõ?

### Failover không phải lúc nào cũng an toàn

Failover có thể làm tăng tải lên region còn lại, chuyển traffic sang bản dữ liệu stale hoặc tạo xung đột ghi. Trước khi kích hoạt, cần có runbook và điều kiện quyết định đã được kiểm tra. Không chuyển sang backup endpoint chỉ vì vendor đề xuất nếu endpoint đó chưa được xác minh trong kiến trúc và policy nội bộ.

### Degraded mode

Degraded mode là trạng thái có chủ đích khi service tạm thời giảm một số chức năng để giữ phần cốt lõi. Ví dụ:

- Cho phép đọc nhưng tạm dừng ghi.
- Nhận yêu cầu vào durable queue nhưng chưa xử lý.
- Tắt recommendation hoặc analytics không cốt lõi.
- Chuyển payment sang phương thức dự phòng đã được phê duyệt.
- Tạm dừng export/reporting nhưng giữ transaction source.

Mỗi degraded mode cần nêu hành vi khách hàng, dữ liệu được giữ ở đâu, thời hạn tối đa, điều kiện thoát và cách đối soát sau phục hồi.

## 14. Theo dõi status page và thông tin từ provider

Status page hữu ích để xác nhận incident đã được vendor công bố, nhưng không phải lúc nào cũng phản ánh ảnh hưởng của account, region hoặc feature cụ thể. Cần kết hợp provider status với telemetry và support case.

Kiểm tra:

- Product/component và region có đúng dependency đang dùng?
- Incident start time có khớp với thời điểm nội bộ?
- Vendor mô tả impact nào và workaround nào?
- Status đang investigating, identified, monitoring hay resolved?
- Có maintenance hoặc change notice liên quan?
- Account-specific notification có được gửi qua email/portal không?
- Support case có thông tin chi tiết hơn status page không?

Không kết luận dịch vụ nội bộ đã phục hồi chỉ vì status page chuyển sang resolved. Xác minh request thực tế, SLI và data integrity của service.

## 15. Bảo mật và quyền chia sẻ thông tin với vendor

Incident có thể chứa dữ liệu cá nhân, thông tin khách hàng, credential, request payload hoặc chi tiết bảo mật. Chia sẻ ra ngoài cần theo data classification và hợp đồng.

Trước khi gửi evidence:

- Xác định dữ liệu được phép chia sẻ theo hợp đồng và policy.
- Redact token, password, private key, cookie và authorization header.
- Loại bỏ PII hoặc payload không cần thiết.
- Dùng support portal/kênh được phê duyệt.
- Hạn chế quyền truy cập case và attachment.
- Ghi lại nội dung và thời điểm chia sẻ.
- Nếu nghi ngờ data breach, huy động security/privacy owner trước khi gửi thêm dữ liệu.

Không yêu cầu vendor gửi secret hoặc dữ liệu của khách hàng khác để điều tra. Nếu vendor cần sample, tạo sample đã ẩn danh hoặc synthetic khi có thể.

## 16. Vendor không phản hồi hoặc không thể khắc phục

Support case có thể chậm, bị chuyển vòng hoặc không có workaround. Nhóm cần escalation plan độc lập với kỳ vọng vendor.

Khi response target bị vượt:

1. Kiểm tra case status và thời điểm cập nhật cuối.
2. Liên hệ emergency channel theo support plan.
3. Yêu cầu escalation manager hoặc technical account manager.
4. Cập nhật impact và thời gian vượt SLA hỗ trợ.
5. Kích hoạt workaround/failover đã được phê duyệt nếu cần.
6. Thông báo business owner và incident leadership về mức độ chưa chắc chắn.
7. Đánh giá phương án vận hành trong thời gian vendor chưa có resolution.

Nếu vendor xác nhận không thể khôi phục trong thời gian chấp nhận được, IC và service owner cần đánh giá degraded mode, failover, queueing, rollback tích hợp hoặc tạm dừng chức năng. Business owner quyết định tác động nghiệp vụ trong phạm vi thẩm quyền.

### Escalation hợp đồng và quản lý vendor

Sau incident, ghi lại response target thực tế, chất lượng cập nhật, khả năng tiếp cận chuyên gia và việc đáp ứng hợp đồng. Vendor manager có thể mở service review, yêu cầu corrective action hoặc xem xét support tier. Đây là follow-up quản lý, không thay thế remediation kỹ thuật trước mắt.

## 17. Đóng vendor case và hậu kiểm

Không đóng case chỉ vì vendor status page đã resolved hoặc support engineer nói sự cố đã hết. Cần xác minh dịch vụ nội bộ và lưu kết quả.

Điều kiện đóng:

- Dependency response/health đã phục hồi.
- Service SLI và hành trình nghiệp vụ ổn định trong cửa sổ quan sát.
- Queue/backlog đã được xử lý hoặc có kế hoạch rõ.
- Data consistency và reconciliation đã hoàn tất nếu cần.
- Workaround được gỡ hoặc chuyển thành thay đổi lâu dài có phê duyệt.
- Vendor cung cấp incident summary/RCA nếu entitlement có.
- Case ID, timeline và action được lưu trong incident record.
- Follow-up có owner và deadline.

### Hậu kiểm dependency

- Root cause thuộc lớp nào?
- Monitoring nội bộ có phát hiện đủ sớm không?
- Dependency map và contact có chính xác không?
- Support plan có đáp ứng nhu cầu 24x7 không?
- Evidence packet có đủ để vendor điều tra không?
- Workaround/failover có hoạt động như kỳ vọng không?
- Có cần thay đổi timeout, retry, circuit breaker hoặc quota?
- Có cần thêm provider redundancy hoặc giảm coupling?
- Có nghĩa vụ customer/regulatory communication không?

## 18. Diễn tập huy động dependency owner và vendor

Contact matrix trên giấy không chứng minh người trực có thể mở case hoặc gọi đúng chuyên gia. Cần diễn tập định kỳ trong phạm vi an toàn.

### Kịch bản diễn tập

| Kịch bản | Cách thử | Kết quả cần xác minh |
|---|---|---|
| Shared database latency | Giả lập metric/alert hoặc tabletop | Đúng database owner được gọi, evidence được cung cấp |
| Identity provider outage | Tabletop hoặc sandbox test | Security/identity owner và fallback login path được xác định |
| Payment provider timeout | Sandbox/synthetic failure | Vendor case, retry policy và degraded mode hoạt động |
| Cloud region degradation | Game day có giới hạn | Platform owner, provider support và failover decision được kích hoạt |
| Vendor support portal unavailable | Tabletop/controlled test | Hotline hoặc fallback channel được biết và dùng được |
| Support entitlement expired | Kiểm tra hồ sơ hợp đồng | Có phát hiện và owner khắc phục trước production |
| Nhiều service cùng bị ảnh hưởng | Incident simulation | Có incident commander và shared coordination |
| Vendor không phản hồi | Tabletop theo timer | Escalation manager và workaround được kích hoạt |
| Data integrity concern | Tabletop với data owner | Security/data owner tham gia và reconciliation được lập |
| Handoff qua ca | Bàn giao case đang mở giả lập | Người nhận nắm case ID, impact, next update và owner |

### Tiêu chí pass

- Người trực xác định đúng dependency và owner.
- Contact primary/backup hoạt động.
- Support entitlement và kênh khẩn cấp được xác minh.
- Case được mở với severity và account đúng.
- Evidence packet không chứa secret hoặc dữ liệu vượt quyền.
- Vendor/dependency workstream có owner nội bộ.
- Incident commander giữ coordination và service ownership.
- Workaround/failover có guardrail và điều kiện thoát.
- Handoff giữ được context và next action.
- Kết quả diễn tập có action, owner và deadline.

Nếu không thể diễn tập trực tiếp với vendor, dùng tabletop và xác minh quyền truy cập support portal/contact theo hợp đồng. Ghi rõ giới hạn của bài tập.

## 19. Runbook huy động dependency owner

### Khi có dấu hiệu dependency failure

1. Xác định service, environment, dependency và thời điểm bắt đầu.
2. Kiểm tra metric, trace, error code và request/correlation ID.
3. Đánh giá scope: service, region, tenant và hành trình nghiệp vụ.
4. Xác định owner nội bộ từ dependency inventory.
5. Gọi primary specialist; nếu không phản hồi, dùng secondary/escalation path.
6. Mở workstream với câu hỏi và bằng chứng cần xác minh.
7. Ghi giả thuyết, kết quả và quyết định trong incident record.

### Khi cần vendor

1. Xác nhận product, account, region và support entitlement.
2. Kiểm tra status page/maintenance notice.
3. Chọn severity theo impact và mapping đã xác nhận.
4. Chuẩn bị evidence packet đã redaction.
5. Mở case qua kênh phù hợp và ghi case ID.
6. Yêu cầu technical owner, next update và escalation contact.
7. Theo dõi response target và gọi cấp cao hơn khi quá hạn.
8. Duy trì workaround, monitoring và stakeholder update.

### Khi vendor đưa workaround

1. Đánh giá security, data, consistency và capacity impact.
2. Xác định phạm vi, thời hạn và rollback.
3. Xin approval nội bộ theo change policy.
4. Thực hiện canary/limited rollout nếu phù hợp.
5. Theo dõi SLI và dependency behavior.
6. Ghi điều kiện gỡ workaround.

### Khi kết thúc

1. Xác minh dependency và service đã ổn định.
2. Đối soát backlog/data nếu có.
3. Gỡ hoặc chuẩn hóa workaround.
4. Ghi vendor case summary và incident timeline.
5. Giao action sau sự cố cho owner/deadline.
6. Cập nhật dependency map/contact/support record nếu thay đổi.

## 20. Ví dụ: managed database suy giảm ảnh hưởng nhiều service

Ba service production cùng tăng timeout tới một managed database cluster. API latency và error rate tăng; consumer lag cũng bắt đầu tăng. Mỗi service team có thể thấy lỗi riêng nhưng nguyên nhân có khả năng nằm ở shared dependency.

**Điều phối:** Incident commander mở incident chung và chỉ định platform/database owner làm dependency workstream lead. Mỗi service gửi impact summary gồm endpoint, thời gian, request ID đã redaction và số lượng giao dịch bị ảnh hưởng.

**Điều tra nội bộ:** Database owner kiểm tra connection count, query latency, lock và parameter change. Platform team kiểm tra network path, DNS và cloud resource events. Service teams kiểm tra connection pool, retry và deployment gần đây.

**Vendor escalation:** Vì có dấu hiệu managed database control plane hoặc host degradation, platform owner mở case khẩn cấp theo support entitlement. Case chứa account/cluster reference, region, UTC timestamps, request IDs, metric và kết quả kiểm tra nội bộ. Incident record lưu case ID và next update.

**Mitigation:** Nhóm giảm concurrency ở consumer để tránh làm database quá tải, đồng thời áp dụng backpressure cho request không cốt lõi. Failover chỉ được xem xét sau khi xác minh replica lag, write consistency và capacity vùng dự phòng.

**Phục hồi:** Vendor xác nhận một thành phần nền tảng đã phục hồi. Nhóm nội bộ kiểm tra query latency, API SLI, consumer lag và dữ liệu chưa xử lý. Backlog được drain theo tốc độ giới hạn; reconciliation xác minh các operation chưa rõ kết quả.

**Đóng:** Incident commander hạ severity khi SLI ổn định. Vendor case, internal timeline, evidence và follow-up được liên kết. Platform owner cập nhật runbook và diễn tập lại đường failover.

Ví dụ cho thấy vendor có thể sở hữu managed infrastructure nhưng service team vẫn cần kiểm soát retry, connection pool, backlog và customer impact. Mở case không thay thế việc quản lý toàn bộ dịch vụ.

## 21. Mẫu dependency record

~~~yaml
dependency:
  name: "managed-orders-database"
  type: "managed-database"
  criticality: "critical"
  services:
    - "order-api"
    - "fulfillment-worker"
  internal:
    accountable_owner: "Database Platform"
    primary_oncall: "[on-call schedule reference]"
    secondary_oncall: "[backup schedule reference]"
    runbook: "[internal runbook reference]"
  provider:
    name: "[provider]"
    product: "[product and plan]"
    account_reference: "[account/tenant ID reference]"
    region: "[region]"
    support_tier: "[support entitlement]"
    emergency_contact: "[restricted contact reference]"
    support_portal: "[approved portal reference]"
  operations:
    failure_signals:
      - "connection timeout"
      - "replication lag"
      - "query latency"
    fallback: "[verified fallback or none]"
    data_classification: "[classification]"
  validation:
    contact_last_verified: "[date]"
    entitlement_last_verified: "[date]"
    exercise_reference: "[exercise ID]"
~~~

## 22. Mẫu vendor escalation record

~~~yaml
vendor_escalation:
  incident_id: "INC-2026-118"
  case_id: "[provider case ID]"
  provider: "[provider and product]"
  account_reference: "[account/tenant reference]"
  severity:
    internal: "SEV-1"
    provider: "[provider severity]"
    mapping_reference: "[approved mapping]"
  impact:
    services:
      - "order-api"
      - "fulfillment-worker"
    regions:
      - "[affected region]"
    started_at: "[UTC timestamp]"
    summary: "[redacted impact summary]"
  evidence:
    request_ids: "[restricted reference]"
    error_samples: "[redacted report]"
    metrics: "[dashboard snapshot reference]"
    recent_changes: "[change references]"
  coordination:
    internal_case_owner: "[name or role]"
    incident_commander: "[role]"
    vendor_technical_owner: "[vendor contact]"
    next_update_due: "[UTC timestamp]"
  actions:
    workaround: "[approved action]"
    stop_conditions: "[guardrails]"
    status: "open"
~~~

Hai mẫu trên là cấu trúc minh họa. Không đưa password, token, private key, dữ liệu cá nhân hoặc payload nhạy cảm vào record dùng chung; dùng reference có kiểm soát quyền.

## 23. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh nhóm có thể xác định, huy động và phối hợp dependency owner/vendor khi sự cố xảy ra.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Dependency inventory | Danh sách dependency, service consumer, criticality và owner | Có biết service phụ thuộc vào thành phần nào không? |
| Dependency map | Sơ đồ runtime/operational dependency và failure domain | Có hiểu blast radius và điểm lỗi chung không? |
| Ownership | Accountable owner, primary/secondary và escalation manager | Ai điều phối từng dependency? |
| Contact matrix | Hotline, portal, support contact, timezone và ngày xác minh | Người trực có thể liên lạc ngoài giờ không? |
| Support entitlement | Contract, support tier, hours và response target | Có quyền nhận hỗ trợ đúng mức không? |
| Severity mapping | Internal/vendor severity matrix | Có mở case đúng mức theo tác động không? |
| Evidence packet | Template, request ID, timestamp, metric và redaction rules | Có thể cung cấp thông tin hữu ích và an toàn không? |
| Shared responsibility | Ranh giới customer/provider và quyền thực hiện | Ai chịu trách nhiệm ở từng lớp? |
| Workaround/failover | Runbook, capacity, consistency và stop condition | Có phương án đã xác minh khi vendor chưa phục hồi không? |
| Incident coordination | IC, workstream, case owner và communication plan | Nhiều nhóm có thể phối hợp mà không mất ownership không? |
| Security/privacy | Data sharing policy và restricted support channel | Evidence có được chia sẻ đúng quyền không? |
| Vendor escalation | Case workflow, emergency channel và escalation contact | Có thể huy động vendor đúng cách không? |
| Exercise | Kết quả tabletop/game day/contact test | Contact, entitlement và quy trình đã được thử chưa? |
| Closure/follow-up | Vendor summary, reconciliation, action owner | Có xác minh phục hồi và cải thiện sau incident không? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi bàn giao dịch vụ, cần chứng minh:

- Dependency trọng yếu và operational dependency được lập inventory.
- Mỗi dependency có accountable owner nội bộ.
- Dependency map thể hiện service consumer, region và failure domain.
- Primary/secondary contact và escalation path được xác minh.
- Vendor account, support tier, support hours và emergency channel còn hiệu lực.
- Internal severity được mapping sang vendor severity.
- Có evidence packet và quy tắc redaction.
- Ranh giới shared responsibility được hiểu rõ.
- Workaround/failover có điều kiện kích hoạt và đã kiểm tra phù hợp.
- Incident commander và vendor case owner được xác định.
- Có quy trình khi vendor không phản hồi hoặc không thể khắc phục.
- Security/privacy owner tham gia khi evidence hoặc dữ liệu cần chia sẻ.
- Diễn tập đã kiểm tra contact, entitlement, routing và handoff.
- Vendor case được đóng dựa trên service validation và follow-up.

Nếu dependency trọng yếu không có owner hoặc support contact ngoài giờ, chưa thể coi incident readiness đã đầy đủ. Ghi nhận khoảng trống, chỉ định owner và xác định biện pháp giảm rủi ro trước production.

## 24. Những sai lầm thường gặp

**Chỉ ghi tên vendor.** Người trực không biết account, support tier, hotline hoặc case workflow. Lưu contact matrix và xác minh định kỳ.

**Cho rằng vendor chịu trách nhiệm toàn bộ managed service.** Cấu hình, identity, network, client retry và dữ liệu thường vẫn thuộc trách nhiệm khách hàng. Ghi rõ shared responsibility.

**Chờ root cause chắc chắn mới mở case.** Với incident nghiêm trọng, mở case song song và bổ sung evidence sau.

**Mở case không có impact summary.** Vendor khó định tuyến và tái hiện vấn đề. Cung cấp account, region, timestamp, request ID và expected/observed behavior.

**Dùng severity nội bộ mà không mapping.** Vendor có thể xếp case sai mức. Dùng mapping đã xác nhận trong support plan.

**Gửi secret hoặc payload nhạy cảm cho vendor.** Điều này tạo rủi ro dữ liệu mới. Redact và dùng kênh được phê duyệt.

**Chờ vendor trong khi dịch vụ tiếp tục suy giảm.** Internal owner vẫn phải quản lý workaround, SLI, backlog và customer impact.

**Failover mà không kiểm tra consistency/capacity.** Có thể gây split-brain, stale read hoặc outage vùng dự phòng. Thử nghiệm trước và đặt guardrail.

**Không có fallback khi support portal lỗi.** Chuẩn bị hotline hoặc kênh dự phòng theo hợp đồng.

**Nhiều service tự mở case cho cùng incident.** Thông tin có thể mâu thuẫn. Dùng một coordination owner cho shared dependency.

**Đóng case theo status page.** Xác minh service SLI, data integrity và backlog trước khi đóng.

**Không cập nhật contact/entitlement.** Hợp đồng, nhân sự và account thay đổi. Đặt owner và lịch kiểm tra.

## 25. Checklist kết thúc đánh giá

Trước khi ORR xác nhận điều kiện huy động nhóm phụ thuộc và nhà cung cấp đã sẵn sàng, hãy kiểm tra:

- Dependency inventory bao gồm runtime và operational dependencies trọng yếu.
- Mỗi dependency có service consumer, criticality và accountable owner.
- Dependency map chỉ ra shared dependency và failure domain.
- Primary, secondary, specialist và escalation manager có contact hợp lệ.
- Vendor account, support tier, support hours và entitlement còn hiệu lực.
- Emergency hotline/portal và fallback channel đã được xác minh.
- Severity mapping nội bộ/vendor được tài liệu hóa.
- Evidence packet có timestamp, account, region, request ID và dữ liệu đã redaction.
- Shared responsibility và quyền thực hiện theo từng lớp được xác định.
- Workaround, degraded mode và failover có guardrail, capacity và điều kiện thoát.
- Incident commander và internal vendor case owner được chỉ định.
- Có quy trình khi vendor chậm phản hồi hoặc không thể khôi phục.
- Security/privacy controls áp dụng cho mọi evidence chia sẻ ra ngoài.
- Diễn tập contact, case opening, escalation, handoff và fallback đã đạt.
- Closure cần service validation, reconciliation và follow-up.
- Mọi khoảng trống có owner, deadline và quyết định chấp nhận rủi ro đúng thẩm quyền.

Khả năng huy động dependency owner và nhà cung cấp không chỉ nằm ở một danh sách liên hệ. Nó đòi hỏi hiểu rõ ranh giới trách nhiệm, biết khi nào cần gọi, có quyền hỗ trợ phù hợp, cung cấp bằng chứng an toàn và duy trì ownership nội bộ trong suốt incident. Khi những điều kiện đó được kiểm tra trước production và diễn tập định kỳ, nhóm có thể phối hợp nhanh hơn, giảm thời gian chờ và giữ việc phục hồi dịch vụ trong tầm kiểm soát.
