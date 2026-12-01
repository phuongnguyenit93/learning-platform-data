# Kiểm kê bên cung cấp dịch vụ, sản phẩm và đầu mối hỗ trợ

Một dịch vụ production thường phụ thuộc vào nhiều tổ chức và sản phẩm bên ngoài: cloud provider, DNS, CDN, identity provider, payment gateway, email/SMS, observability SaaS, managed database, thư viện thương mại, nền tảng ticketing hoặc nhà cung cấp kết nối mạng. Khi một dependency suy giảm, đội vận hành cần biết chính xác dịch vụ nào bị ảnh hưởng, hợp đồng hỗ trợ nào áp dụng, ai là owner nội bộ, liên hệ nhà cung cấp qua kênh nào và cần cung cấp mã tham chiếu gì để được hỗ trợ.

Nếu danh sách nhà cung cấp chỉ là một bảng tên công ty, nó không đủ dùng khi có sự cố. Một inventory vận hành cần nối được nhà cung cấp với sản phẩm/dịch vụ cụ thể, chức năng mà hệ thống sử dụng, integration đang chạy, mức độ quan trọng, dữ liệu được chia sẻ, hợp đồng và entitlement, owner nội bộ, đầu mối hỗ trợ, escalation path và phương án khi dependency không sẵn sàng.

Trong Operational Readiness Review (ORR), inventory này giúp xác nhận các phụ thuộc bên ngoài đã được nhận diện và có người chịu trách nhiệm. Bài học của module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS tập trung vào khả năng vận hành dịch vụ trước production: từ ownership, SLI/SLO, capacity, alert và runbook đến ứng phó sự cố và bàn giao. Việc kiểm kê nhà cung cấp cần tạo ra bằng chứng có thể kiểm tra, được duy trì và đủ chi tiết để người trực có thể hành động.

## 1. Phân biệt vendor, product, service và integration

Các khái niệm có liên quan nhưng không nên gộp vào một trường tên.

- **Vendor / supplier:** tổ chức cung cấp sản phẩm, dịch vụ, hạ tầng hoặc hỗ trợ.
- **Product:** sản phẩm hoặc nền tảng cụ thể mà tổ chức mua, thuê hoặc sử dụng.
- **Service:** khả năng mà sản phẩm cung cấp cho hệ thống, ví dụ DNS resolution, object storage, identity federation hoặc payment authorization.
- **Integration:** cách ứng dụng kết nối và trao đổi dữ liệu với service đó, ví dụ REST API, webhook, private link, agent, SDK hoặc message connector.
- **Subprocessor / subcontractor:** bên thứ ba được vendor sử dụng để xử lý dữ liệu hoặc cung cấp một phần dịch vụ.
- **Partner:** tổ chức phối hợp cung cấp một hành trình hoặc dịch vụ, có thể không phải quan hệ mua bán thông thường.

Một vendor có thể cung cấp nhiều product; một product có thể cung cấp nhiều service; một service có thể được tích hợp theo nhiều cách trong nhiều môi trường. Ngược lại, một service nội bộ có thể phụ thuộc vào nhiều vendor.

Ví dụ, một nhà cung cấp cloud có thể cung cấp compute, managed database, object storage, key management và DNS. Inventory chỉ ghi “Cloud Provider A” sẽ không cho biết database production nằm ở region nào, backup lưu ở đâu hoặc đội nào cần liên hệ khi key management lỗi.

### Mô hình quan hệ

~~~mermaid
flowchart TD
    V[Vendor / Supplier] --> P1[Product: Cloud Platform]
    V --> P2[Product: Support Plan]
    P1 --> S1[Service: Managed Database]
    P1 --> S2[Service: Object Storage]
    P1 --> S3[Service: Key Management]
    S1 --> I1[Integration: Private endpoint]
    S2 --> I2[Integration: SDK / API]
    S3 --> I3[Integration: KMS API]
    I1 --> A[Production Service]
    I2 --> A
    I3 --> A
    V --> C[Contract / Support Entitlement]
    C --> H[Support and Escalation Contacts]
~~~

Inventory nên lưu các quan hệ này bằng ID ổn định để có thể truy vấn từ service nội bộ đến vendor, hoặc từ vendor đến tất cả service bị ảnh hưởng.

## 2. Xác định phạm vi cần kiểm kê

Không chỉ kiểm kê những nhà cung cấp có hợp đồng trực tiếp. Một dependency có thể được đưa vào hệ thống thông qua team khác, marketplace, cloud account, SaaS subscription, thư viện hoặc nhà thầu phụ.

Nguồn phát hiện thường gồm:

- Procurement, vendor management và danh sách hợp đồng.
- Finance/AP, purchase order, invoice và renewal calendar.
- Cloud account, subscription, marketplace và billing export.
- CMDB, service catalog, architecture diagram và dependency map.
- Source repository, package manifest, lockfile, SDK và license scanner.
- Network egress, DNS, certificate, API gateway và firewall inventory.
- Secret manager, identity federation và service account registry.
- CI/CD pipeline, deployment manifest, Terraform/module registry và runtime agent.
- Data flow map, privacy assessment, DPA và subprocessor list.
- On-call runbook, incident record và support ticket lịch sử.
- Nhóm sản phẩm, kỹ thuật, security, legal, procurement và business owner.

### Phân loại theo quan hệ

Nên phân biệt:

1. Vendor trực tiếp có hợp đồng với tổ chức.
2. Vendor được một vendor khác thuê làm subprocessor.
3. Open-source project hoặc maintainer cung cấp dependency không có support contract.
4. Marketplace publisher hoặc reseller.
5. Partner vận hành một phần workflow.
6. Provider do một business unit khác quản lý nhưng service của bạn phụ thuộc.

Một thư viện open-source không nhất thiết có “support contact” như SaaS vendor. Inventory vẫn cần ghi maintainer/project, nguồn phát hành, phiên bản, license, security advisory channel và owner nội bộ.

### Tiêu chí đưa vào inventory

Đưa dependency vào inventory khi nó có một hoặc nhiều đặc điểm:

- Được gọi trong runtime hoặc control plane của production.
- Có thể ảnh hưởng availability, integrity, confidentiality hoặc recovery.
- Xử lý hoặc lưu dữ liệu của tổ chức/người dùng.
- Có credential, network trust hoặc quyền truy cập vào môi trường.
- Có hợp đồng, license, support entitlement hoặc nghĩa vụ gia hạn.
- Cần vendor tham gia khi điều tra hoặc phục hồi.
- Có thể gây gián đoạn khi hết hạn, thay đổi API hoặc ngừng hỗ trợ.

Không bỏ qua dependency “nhỏ” chỉ vì lưu lượng thấp. Một nhà cung cấp DNS, certificate hoặc identity có thể có blast radius rất lớn.

## 3. Xác định owner nội bộ cho từng quan hệ

Mỗi record cần một owner chịu trách nhiệm duy trì thông tin và điều phối khi có vấn đề. Vendor account có thể do Procurement quản lý, integration do một service team sở hữu và dữ liệu do Data Owner chịu trách nhiệm. Cần ghi riêng các vai trò thay vì giả định một người quản lý mọi thứ.

### Các vai trò thường cần

| Vai trò | Trách nhiệm |
|---|---|
| Business owner | Mục đích sử dụng, giá trị nghiệp vụ, ưu tiên và quyết định tiếp tục/thoát khỏi dịch vụ |
| Service owner | Ảnh hưởng đến service nội bộ, dependency mapping và readiness |
| Technical integration owner | API, SDK, cấu hình, credential, version và vận hành kết nối |
| Vendor relationship owner | Quan hệ thương mại, review định kỳ, renewal và escalation quản trị |
| Procurement / contract owner | PO, hợp đồng, điều khoản, entitlement và thời hạn |
| Security owner | Due diligence, security contact, incident notification và control review |
| Privacy / data owner | Dữ liệu chia sẻ, mục đích xử lý, DPA và subprocessor |
| Finance owner | Billing, quota chi phí, invoice và budget |
| Primary support contact | Đầu mối nội bộ tiếp nhận case từ vendor |
| Backup owner | Người thay thế khi owner chính vắng mặt |

Một cá nhân có thể giữ nhiều vai trò nếu tổ chức nhỏ, nhưng từng trách nhiệm vẫn phải được chỉ rõ. Với dependency critical, cần owner thay thế và coverage ngoài giờ.

### Owner phải có khả năng thực hiện trách nhiệm

Không ghi một nhóm chung như “Engineering” hoặc “IT” mà không có queue, role hoặc cá nhân chịu trách nhiệm. Nếu owner là role/group, ghi cách tìm người đang giữ role đó, ví dụ service catalog hoặc on-call schedule. Kiểm tra rằng người nhận nhiệm vụ có thể mở hợp đồng, portal và tài liệu cần thiết.

## 4. Xếp hạng mức độ quan trọng của vendor và dependency

Mức độ quan trọng nên phản ánh tác động đến service, không chỉ giá trị hợp đồng hoặc quy mô vendor.

Có thể phân loại:

- **Critical:** mất dependency có thể làm service cốt lõi ngừng hoạt động, mất dữ liệu hoặc không thể khôi phục.
- **High:** suy giảm dependency ảnh hưởng đáng kể đến một chức năng quan trọng hoặc nhiều tenant.
- **Medium:** có ảnh hưởng nhưng có workaround hoặc chức năng thay thế trong thời gian chấp nhận được.
- **Low:** tác động giới hạn, có thể trì hoãn xử lý mà không ảnh hưởng đáng kể đến mục tiêu vận hành.

### Các chiều đánh giá

- Service/feature nào phụ thuộc vào vendor?
- Có bao nhiêu tenant, region, transaction hoặc workflow bị ảnh hưởng?
- Dependency nằm trên critical path hay chỉ dùng cho tác vụ phụ?
- Mất dependency có làm mất khả năng xác thực, ghi dữ liệu, thanh toán hoặc phục hồi không?
- Có fallback, cache, alternate provider hoặc manual procedure không?
- Thời gian chịu gián đoạn là bao lâu?
- Có thể chuyển dữ liệu hoặc traffic sang provider khác không?
- Vendor có single region, single account hoặc single support channel không?
- Có ràng buộc hợp đồng hoặc quy định dữ liệu đặc biệt không?

### Không đánh giá chỉ theo vendor brand

Một vendor lớn vẫn có thể cung cấp một product tier không có SLA hoặc support ngoài giờ. Một provider nhỏ có thể vận hành một thành phần critical với quyền truy cập production. Đánh giá theo product/service instance, region, support plan và integration cụ thể.

## 5. Ghi nhận dịch vụ, sản phẩm và môi trường sử dụng

Mỗi record cần mô tả rõ tổ chức đang sử dụng thứ gì và ở đâu. Tên thương mại đơn thuần không đủ để người trực xác định dependency bị ảnh hưởng.

Các trường khuyến nghị:

- Vendor ID và tên pháp lý/tên giao dịch.
- Product ID, product name và edition/tier.
- Service/capability được sử dụng.
- Subscription/account/tenant reference (không lưu secret).
- Environment: production, staging, development hoặc shared.
- Region, zone, endpoint class và residency location nếu liên quan.
- Internal service/component phụ thuộc.
- Technical integration owner và business owner.
- Ngày bắt đầu sử dụng, ngày review và trạng thái lifecycle.
- Version/API version/SDK version nếu có ý nghĩa vận hành.
- Support plan, contract ID và entitlement reference.
- Criticality và dependency classification.

Không lưu API key, password, private key, refresh token hoặc nội dung hợp đồng nhạy cảm trong bảng inventory mở. Lưu ID tham chiếu và link đến kho được kiểm soát.

### Phân biệt product tier và support tier

Product edition và support plan có thể là hai thuộc tính khác nhau. Ví dụ, subscription có thể sử dụng enterprise product nhưng chỉ mua standard support; hoặc dùng product tier cơ bản nhưng có premium support. Cần ghi riêng để tránh giả định rằng một license đắt tiền đồng nghĩa với thời gian phản hồi khẩn cấp.

## 6. Kiểm kê đầu mối hỗ trợ và escalation

Đầu mối hỗ trợ phải giúp operator biết cách mở case và nâng cấp mức hỗ trợ trong điều kiện bình thường lẫn ngoài giờ.

Thông tin cần có:

- Support portal URL hoặc kênh mở case chính thức.
- Support phone/bridge hoặc emergency channel nếu hợp đồng có.
- Customer/account/contract reference cần cung cấp.
- Support plan và phạm vi hỗ trợ.
- Giờ hoạt động, timezone và ngày nghỉ áp dụng.
- Severity mapping giữa tổ chức và vendor.
- Response target theo hợp đồng/plan.
- Quy tắc escalation khi quá thời gian phản hồi.
- Technical account manager hoặc customer success contact nếu có.
- Security incident contact và privacy notification channel.
- Maintenance/status page và incident subscription.
- Quy trình cung cấp diagnostic bundle an toàn.
- Internal owner nhận và theo dõi vendor case.

### Không chỉ lưu tên và email

Một contact record hữu ích cần biết vai trò, phạm vi, kênh, giờ hoạt động, thời điểm xác minh gần nhất và người thay thế. Nếu chỉ lưu tên một nhân viên vendor, contact có thể không còn làm việc hoặc không có quyền nhận incident.

### Phân biệt các loại contact

| Loại contact | Khi sử dụng |
|---|---|
| General support | Câu hỏi sản phẩm và lỗi thông thường |
| Technical support / escalation engineer | Điều tra chuyên sâu, lỗi integration hoặc service degradation |
| Account / relationship manager | Hợp đồng, entitlement, review và phối hợp quản trị |
| Emergency support | Incident nghiêm trọng theo support plan |
| Security incident contact | Lộ dữ liệu, credential, vulnerability hoặc compromise |
| Privacy / DPO contact | Yêu cầu hoặc sự kiện liên quan dữ liệu cá nhân |
| Billing / procurement | Invoice, renewal, quota và điều khoản thương mại |
| Internal backup contact | Owner chính không sẵn sàng hoặc ngoài giờ |

Không đưa dữ liệu cá nhân của contact vào nơi công khai rộng hơn nhu cầu. Dùng role mailbox hoặc portal khi phù hợp và tuân thủ policy lưu trữ thông tin liên hệ.

## 7. Xác minh support entitlement và cam kết dịch vụ

Không thể dựa vào lời giới thiệu bán hàng hoặc một trang marketing để xác định quyền hỗ trợ. Cần kiểm tra hợp đồng, order form, support plan và điều khoản đang có hiệu lực.

### Support entitlement

Ghi nhận:

- Product/tenant/account được hỗ trợ.
- Support tier và thời hạn hiệu lực.
- Severity level được phép mở.
- Response target theo severity.
- Hỗ trợ 24x7 hay chỉ giờ hành chính.
- Khu vực/ngôn ngữ hỗ trợ.
- Kênh mở case và yêu cầu xác thực.
- Giới hạn số case hoặc phạm vi chuyên môn.
- Điều kiện escalation.
- Entitlement có bao gồm security response hoặc incident assistance không.

### SLA, SLO và response target

Cần phân biệt:

- **Vendor SLA:** cam kết trong hợp đồng, có thể gồm availability, service credit hoặc response time.
- **Vendor SLO:** mục tiêu vận hành được vendor công bố hoặc đo nội bộ; có thể không phải nghĩa vụ hợp đồng.
- **Support response target:** thời gian vendor cam kết phản hồi case, không nhất thiết là thời gian giải quyết.
- **Internal SLO:** mục tiêu của dịch vụ mà tổ chức cung cấp cho người dùng.
- **RTO/RPO:** mục tiêu thời gian phục hồi và mức mất dữ liệu chấp nhận được nếu áp dụng.

Vendor phản hồi case trong một giờ không có nghĩa service của bạn được phục hồi trong một giờ. ORR cần xác định khoảng thời gian còn lại do đội nội bộ phải triage, thực hiện workaround, chờ vendor và xác minh phục hồi.

### Kiểm tra điều khoản bằng chứng

Lưu contract ID, order form version, effective date, renewal date và link đến bản hợp đồng có quyền truy cập. Ghi chính xác điều khoản hoặc mục tham chiếu có liên quan thay vì copy toàn bộ hợp đồng vào inventory. Với cam kết critical, yêu cầu Procurement/Legal xác nhận nếu có điểm mơ hồ.

## 8. Lập bản đồ integration và dependency kỹ thuật

Inventory cần nối vendor với cách hệ thống thực sự sử dụng service. Một vendor có thể được gọi trực tiếp từ backend, qua gateway, agent, SDK hoặc service trung gian.

### Thông tin integration

- Internal service/component gọi vendor.
- Vendor product/service/endpoint.
- Protocol: HTTPS, gRPC, webhook, SFTP, private link, message broker hoặc agent.
- API/SDK/agent version.
- Authentication mechanism và nơi quản lý credential.
- Network path, DNS, certificate và egress dependency.
- Request/response direction và event flow.
- Timeout, retry, rate limit và circuit breaker policy.
- Quota, concurrency và throughput limit.
- Data classification và trường dữ liệu chia sẻ.
- Region/residency và encryption requirement.
- Observability signal, correlation ID và vendor request reference.
- Fallback, degradation mode và recovery procedure.

### Dependency map

Với service critical, thể hiện cả quan hệ trực tiếp và gián tiếp. Ví dụ:

Order API -> Payment Adapter -> API Gateway -> Payment Provider -> Acquirer

Nếu Payment Provider phụ thuộc vào một identity service hoặc cloud region khác, cần hiểu mức độ phụ thuộc đó nếu nó ảnh hưởng response. Không cần lập bản đồ mọi hạ tầng nội bộ của vendor; cần đủ thông tin để xác định điểm failure và escalation phù hợp.

### Phân biệt runtime và management dependency

- **Runtime dependency:** nếu không sẵn sàng có thể ảnh hưởng request, transaction hoặc background job.
- **Management/control-plane dependency:** ảnh hưởng provisioning, deployment, policy hoặc quản lý resource nhưng có thể không làm workload hiện tại dừng ngay.
- **Operational dependency:** ảnh hưởng paging, monitoring, support hoặc recovery.
- **Data processing dependency:** lưu, chuyển đổi hoặc xử lý dữ liệu.
- **Build-time dependency:** package registry, artifact repository, license server hoặc build service cần cho phát hành.

Một vendor không nằm trong request path vẫn có thể là critical khi cần deploy bản sửa lỗi hoặc restore.

## 9. Kiểm kê dữ liệu và quyền truy cập của vendor

Bên cung cấp có thể nhận, lưu, xử lý hoặc truy cập dữ liệu thông qua API, support session, diagnostic bundle, remote access hoặc telemetry. Cần ghi rõ dữ liệu nào đi qua ranh giới tổ chức.

### Data flow cần ghi

- Loại dữ liệu và mục đích chia sẻ.
- Data controller/processor role nếu áp dụng theo hợp đồng/pháp lý.
- Data classification và có chứa personal/sensitive data không.
- Nguồn và đích dữ liệu.
- Region lưu trữ/processing và cross-border transfer nếu liên quan.
- Retention/deletion policy.
- Encryption in transit/at rest.
- Subprocessor và data sharing chain.
- Access path của vendor support.
- Cơ chế xác thực, approval và audit.
- Quy trình trả/xóa dữ liệu khi chấm dứt dịch vụ.

Không ghi raw payload hoặc dữ liệu cá nhân vào inventory. Dùng data category và link đến data flow/assessment được kiểm soát.

### Vendor access

Nếu vendor có quyền truy cập môi trường hoặc dữ liệu:

- Xác định principal, role và resource scope.
- Dùng access có thời hạn và approval theo policy.
- Ưu tiên session được giám sát và credential ngắn hạn.
- Ghi audit cho hoạt động remote support.
- Có cơ chế thu hồi quyền ngay khi hết nhu cầu.
- Không dùng shared account không truy vết được.
- Xác định quy trình khẩn cấp và review sau truy cập.

Support entitlement không tự động cấp quyền truy cập production. Mỗi remote session cần tuân theo access policy nội bộ.

## 10. Đánh giá bảo mật và độ tin cậy của nhà cung cấp

Độ tin cậy của vendor không chỉ dựa vào chứng chỉ hoặc bảng hỏi due diligence. Cần xác định những control liên quan đến cách service của bạn sử dụng sản phẩm.

Các khía cạnh có thể xem xét:

- Security assurance và chứng chỉ phù hợp với phạm vi dịch vụ.
- Vulnerability disclosure và patch/notification process.
- Security incident notification window theo hợp đồng.
- Identity, MFA, privileged access và support access controls.
- Encryption, key management và data isolation.
- Logging, audit access và khả năng cung cấp evidence.
- Subprocessor governance và notification khi thay đổi.
- Backup, disaster recovery và resilience test.
- Availability history, maintenance và incident transparency.
- Data retention, deletion và exit assistance.
- Business continuity và financial/operational viability khi critical.

Ghi ngày đánh giá, nguồn bằng chứng, phạm vi và người phê duyệt. Một chứng chỉ có thể không bao phủ product tier, region hoặc subprocessor mà tổ chức đang sử dụng.

### Không coi đánh giá security là một lần duy nhất

Đánh giá lại khi vendor thay đổi ownership, sản phẩm, region, subprocessor, data processing, support tier hoặc có security incident đáng kể. Critical vendor cần review theo cadence và trigger được tổ chức định nghĩa.

## 11. Xác định maintenance, status page và thông báo thay đổi

Vendor maintenance hoặc thay đổi API có thể gây ảnh hưởng dù service không có incident. Operator cần biết nơi theo dõi và cách đánh giá tác động.

Ghi nhận:

- Status page chính thức và component subscription.
- Maintenance calendar hoặc notification channel.
- Thời hạn thông báo maintenance theo hợp đồng.
- API deprecation và end-of-life notice channel.
- Security advisory feed.
- Certificate/endpoint change notice.
- Quota/rate limit change notice.
- Planned region migration hoặc data residency change.
- Internal owner nhận thông báo và đánh giá tác động.
- Cách cập nhật integration, runbook và change calendar.

Không chỉ subscribe status page bằng tài khoản cá nhân. Dùng distribution list hoặc monitoring integration được tổ chức sở hữu để tránh mất thông báo khi nhân viên rời công ty.

## 12. Kiểm kê quota, capacity và giới hạn sử dụng

Một integration có thể hoạt động tốt khi tải thấp nhưng thất bại khi vượt quota hoặc giới hạn concurrency. Inventory nên trỏ đến thông tin capacity quan trọng.

Ghi nhận:

- Request/transaction quota theo thời gian.
- Rate limit và burst limit.
- Concurrent connection/session limit.
- Storage, bandwidth hoặc message size limit.
- API pagination và batch size.
- Timeout, maximum payload và retention.
- Region/zone capacity constraints.
- Cost threshold và billing alert.
- Quy trình yêu cầu tăng quota.
- Contact để xử lý quota emergency.

Không lưu con số capacity đã hết hạn mà không có ngày xác minh. Ghi nguồn và thời điểm lấy thông tin, đặc biệt khi vendor thay đổi quota theo plan hoặc region.

### Capacity headroom

So sánh nhu cầu dự báo với quota và giới hạn đã xác nhận. Xem cả peak, retry amplification, batch/replay và incident recovery traffic. Khi dependency outage được khắc phục, backlog drain có thể tạo burst lớn hơn traffic bình thường.

## 13. Xác định phương án fallback và continuity

Với dependency critical, cần biết hệ thống sẽ hoạt động thế nào nếu vendor không sẵn sàng hoặc không thể hỗ trợ kịp thời.

Các phương án có thể gồm:

- Graceful degradation: tắt một chức năng phụ nhưng giữ luồng chính.
- Queue/buffer: lưu công việc để xử lý sau, với giới hạn và expiry.
- Cache hoặc read-only mode: phục vụ dữ liệu đã có khi provider tạm thời lỗi.
- Alternate provider: chuyển traffic hoặc dữ liệu sang vendor khác.
- Manual operation: quy trình thủ công được kiểm soát cho thời gian ngắn.
- Fail closed / fail open: quyết định theo rủi ro của chức năng.
- Recovery/restore: khôi phục từ backup hoặc export.
- Feature flag/circuit breaker: giới hạn lời gọi khi dependency suy giảm.

Inventory cần trỏ đến runbook và ghi điều kiện sử dụng fallback, owner, giới hạn và cách quay lại. Không ghi “có backup provider” nếu chưa thử chuyển đổi hoặc chưa xác minh dữ liệu/config tương thích.

### Single-vendor concentration

Nếu nhiều service critical phụ thuộc cùng một provider, outage có thể ảnh hưởng đồng thời nhiều luồng. Ghi nhận concentration risk ở cấp tổ chức, không chỉ từng service. Đánh giá khả năng độc lập của fallback: một backup provider có thể vẫn dùng cùng DNS, identity hoặc cloud region với primary.

## 14. Quy trình mở case và phối hợp với vendor

Runbook vendor support cần hướng dẫn operator từ lúc nhận diện vấn đề đến khi vendor case được liên kết với incident nội bộ.

Trước khi mở case, chuẩn bị:

- Vendor/product/service và account reference.
- Contract/support entitlement và severity mapping.
- Internal incident ID và business impact statement.
- Thời điểm, timezone, region và component bị ảnh hưởng.
- Error code, vendor request/reference ID và correlation ID an toàn.
- Các bước đã thử và kết quả.
- Evidence link đã redaction.
- Câu hỏi hoặc hành động cần vendor thực hiện.
- Người liên hệ nội bộ và next update time.

### Mở case và theo dõi

1. Xác định support channel phù hợp với severity và entitlement.
2. Mở case bằng account được tổ chức sở hữu.
3. Ghi vendor case ID vào incident record.
4. Xác nhận vendor đã nhận và severity được chấp nhận.
5. Ghi response target và mốc escalation.
6. Yêu cầu technical owner/vendor engineer khi cần.
7. Theo dõi update và quyết định nội bộ; không chờ vendor nếu có mitigation an toàn trong quyền hạn.
8. Nếu vendor không phản hồi theo target, dùng escalation path.
9. Ghi kết quả, nguyên nhân vendor cung cấp và giới hạn thông tin.
10. Đối chiếu lại service metrics và business outcome trước khi đóng.

Vendor có thể xác nhận “service operational” trong khi integration cụ thể vẫn lỗi do credential, quota, DNS hoặc cấu hình. Cần đối chiếu bằng chứng hai phía.

## 15. Quản lý thay đổi và vòng đời vendor

Vendor và product có vòng đời: evaluation, onboarding, production use, renewal, upgrade, migration và exit. Inventory cần phản ánh trạng thái hiện tại.

Các sự kiện cần cập nhật:

- Product hoặc API version thay đổi.
- Support plan/entitlement được nâng/hạ.
- Hợp đồng gia hạn, hết hạn hoặc thay đổi điều khoản.
- Vendor đổi ownership hoặc subprocessor.
- Region, endpoint, certificate hoặc network path thay đổi.
- Credential/access method thay đổi.
- Service ngừng hỗ trợ hoặc end-of-life.
- Vendor incident ảnh hưởng integration.
- Dịch vụ nội bộ chuyển sang provider khác hoặc ngừng sử dụng.

### Renewal và expiry

Đặt reminder trước các mốc renewal, certificate, license, domain, support plan và commitment. Mất entitlement có thể làm tổ chức không thể mở case severity cao hoặc tiếp tục sử dụng hợp pháp product. Ghi người quyết định renewal và người chịu trách nhiệm kiểm tra budget.

### Exit và decommission

Khi ngừng sử dụng vendor:

- Xác định service/consumer còn phụ thuộc.
- Chuyển dữ liệu hoặc export theo kế hoạch.
- Thu hồi service account, API key, certificate và remote access.
- Xóa webhook, DNS, firewall rule và integration config không còn dùng.
- Xác nhận dữ liệu được trả/xóa theo hợp đồng.
- Kiểm tra billing, license và auto-renewal.
- Cập nhật architecture/dependency map và runbook.
- Lưu bằng chứng decommission và owner xác nhận.

Không đánh dấu vendor inactive chỉ vì invoice đã dừng; có thể còn credential hoặc runtime call chưa được gỡ.

## 16. Thiết kế cấu trúc vendor inventory

Inventory có thể nằm trong CMDB, service catalog, vendor management platform hoặc một repository có kiểm soát phiên bản. Công cụ không quan trọng bằng tính đầy đủ, ownership, khả năng truy vấn và quy trình cập nhật.

### Các entity nên tách

- vendor: pháp nhân/nhà cung cấp và quan hệ thương mại.
- product: sản phẩm, edition và subscription.
- service: capability cụ thể được tiêu thụ.
- integration: cách một internal component kết nối đến service.
- contract: hợp đồng, entitlement và ngày hiệu lực.
- contact: role/contact channel và thời gian xác minh.
- dependency: quan hệ giữa internal service và external service.
- data_flow: loại dữ liệu và mục đích chia sẻ.
- risk: criticality, concentration và continuity concern.
- evidence: tài liệu, link, ngày kiểm tra và approver.

Tách entity giúp một vendor có nhiều integration mà không phải copy lại contract/contact trong từng record. Tuy nhiên, với hệ thống nhỏ, có thể dùng một record tổng hợp miễn là các ID và quan hệ vẫn rõ.

### Ví dụ record YAML

~~~yaml
vendor:
  id: VND-PAY-001
  name: Example Payment Provider
  legal_entity_ref: "contract-store://contracts/payments/master-agreement"
  relationship_owner: payments-vendor-owner
  status: active

product:
  id: PRD-PAY-API
  name: Payment API
  edition: enterprise
  subscription_ref: "vendor-portal://accounts/payment-prod"

service:
  id: EXT-PAY-AUTH
  capability: payment-authorization
  criticality: critical
  environments:
    - production
    - staging
  regions:
    - region-a

integration:
  id: INT-ORDER-PAYMENT
  internal_service: order-service
  technical_owner: payments-platform
  protocol: HTTPS REST
  api_version: v3
  authentication: workload-identity
  credential_ref: "secret-manager://payments/provider-prod"
  timeout_seconds: 3
  retry_policy_ref: "runbook://payment-retry-policy"

support:
  plan: premium-24x7
  portal_ref: "vendor-portal://support"
  emergency_channel_ref: "contact-registry://payment-emergency"
  internal_case_owner: payments-oncall
  entitlement_ref: "contract://support-entitlement-2026"
  last_verified: "2026-11-20"

data:
  categories:
    - payment-reference
    - transaction-status
  sensitive_data: true
  data_flow_ref: "data-catalog://payment-provider-flow"

continuity:
  fallback_mode: "queue-and-reconcile"
  runbook_ref: "runbook://payment-provider-outage"
  last_exercise: "2026-10-15"

review:
  owner: payments-service-owner
  last_reviewed: "2026-11-20"
  next_review_due: "2027-02-20"
~~~

Đây là ví dụ minh họa. Không đưa credential thật, secret, dữ liệu cá nhân hoặc URL portal chứa token vào record. Các reference cần trỏ đến kho được kiểm soát và có quyền phù hợp.

## 17. Xác minh độ chính xác và tính hiện hành của inventory

Một inventory chỉ hữu ích nếu dữ liệu chính xác và được cập nhật. Cần kiểm tra cả record và đường liên hệ thực tế.

### Quy trình xác minh

1. Chọn owner nội bộ và yêu cầu xác nhận vendor/product/service đang sử dụng.
2. Đối chiếu subscription/account với portal hoặc contract source.
3. Kiểm tra service/environment/region và integration thực tế.
4. Xác minh support tier, entitlement và response target từ hợp đồng hiện hành.
5. Thử mở support portal hoặc kiểm tra quyền truy cập bằng account tổ chức.
6. Xác minh contact role và kênh escalation qua vendor portal hoặc account owner.
7. Kiểm tra status page, maintenance subscription và security advisory channel.
8. Đối chiếu data flow, subprocessor và access model với security/privacy owner.
9. Xác nhận runbook, fallback và dependency map còn đúng.
10. Ghi ngày, nguồn, người xác minh và thay đổi phát hiện.

Không cần mở case giả mức khẩn cấp chỉ để kiểm tra contact. Có thể xác minh entitlement bằng portal, account team hoặc một test case không gây tác động theo quy trình vendor. Nếu emergency channel chưa thể thử, ghi rõ giới hạn và yêu cầu bằng chứng thay thế.

### Trạng thái dữ liệu

Có thể dùng:

- verified: đã xác minh với nguồn đáng tin cậy trong cadence.
- needs-review: đến hạn hoặc có trigger cần xác nhận.
- unverified: chưa có bằng chứng đủ.
- stale: thông tin đã quá hạn hoặc không còn khớp.
- retired: quan hệ đã ngừng và decommission được xác nhận.

Không dùng trạng thái verified vĩnh viễn. Contact, support plan và endpoint có thể thay đổi.

## 18. Bảo vệ thông tin vendor và dữ liệu inventory

Inventory có thể chứa thông tin nhạy cảm về topology, contract, support entitlement, account ID, security contact và data processing. Không phải ai cũng cần xem mọi trường.

Kiểm soát phù hợp:

- RBAC theo vai trò procurement, service owner, support, security và finance.
- Tách metadata có thể chia sẻ rộng khỏi contract và security evidence hạn chế.
- Không lưu secret hoặc credential trong inventory.
- Dùng link đến kho tài liệu được bảo vệ thay vì copy file.
- Audit thay đổi owner, support contact, entitlement và criticality.
- Giới hạn export và chia sẻ vendor contact/data flow theo mục đích.
- Có backup và version history để khôi phục thay đổi sai.
- Có retention/deletion policy cho contact và contract reference.
- Kiểm tra quyền truy cập khi nhân sự chuyển vai trò hoặc rời tổ chức.

Không đưa nội dung điều tra security, customer payload hoặc chi tiết vulnerability chưa công bố vào danh sách vendor chung. Dùng restricted incident record theo policy.

## 19. Chỉ số và cảnh báo chất lượng inventory

Có thể đo độ đầy đủ và tính hiện hành của inventory. Chỉ số nên hỗ trợ tìm khoảng thiếu, không khuyến khích điền dữ liệu hình thức.

Các chỉ số tham khảo:

- Tỷ lệ vendor/service critical có internal owner.
- Tỷ lệ dependency production có technical owner và backup.
- Tỷ lệ critical vendor có support entitlement đã xác minh.
- Tỷ lệ record có emergency contact và escalation path.
- Tỷ lệ contact đã xác minh trong cadence.
- Số contract/support plan sắp hết hạn.
- Số integration dùng API/SDK sắp end-of-life.
- Số dependency critical chưa có fallback hoặc recovery runbook.
- Tỷ lệ data flow có security/privacy review hiện hành.
- Số record stale/unverified theo criticality.
- Số vendor case chưa có internal owner hoặc chưa được liên kết incident.
- Tỷ lệ corrective action từ vendor review được đóng đúng hạn.

### Alert theo trigger

Có thể tạo reminder/alert khi:

- Contract hoặc support entitlement sắp hết hạn.
- Emergency contact không xác minh được.
- Vendor thông báo maintenance hoặc incident ở component được sử dụng.
- API/SDK sắp deprecate.
- Subprocessor hoặc data residency thay đổi.
- Certificate, domain hoặc credential integration sắp hết hạn.
- Quota gần giới hạn hoặc chi phí vượt ngưỡng.
- Vendor chưa phản hồi theo escalation target.
- Critical record quá hạn review.

Alert cần định tuyến đến owner phù hợp và tạo task có deadline. Không page on-call cho mọi nhắc nhở renewal; severity dựa trên tác động vận hành và thời gian còn lại.

## 20. Ví dụ: kiểm kê payment provider cho Order Service

Order Service sử dụng một payment provider để authorize giao dịch, nhận webhook và tra cứu trạng thái khi timeout. Trong hồ sơ hiện tại chỉ có tên vendor và một địa chỉ email của nhân viên từng triển khai. Khi payment API chậm, on-call không biết account nào có premium support, không tìm được emergency portal và không rõ webhook được gửi từ region nào.

### Khoảng thiếu phát hiện

- Không có product edition hoặc subscription reference.
- Support plan chưa được xác minh; email contact đã không còn hoạt động.
- Không có vendor case owner nội bộ.
- Webhook integration không được nối với data flow và secret reference.
- Runbook không ghi mã vendor request ID cần cung cấp.
- Không có quy tắc đối soát khi timeout có kết quả không xác định.
- Fallback queue chưa được diễn tập cùng payment reconciliation.

### Cách hoàn thiện inventory

1. Payments Service Owner xác nhận product/service và account production.
2. Procurement kiểm tra contract, support entitlement và renewal date.
3. Technical owner ghi API version, webhook endpoint, region, auth method và credential reference.
4. Security/Privacy xác nhận data categories, encryption, access và retention.
5. Vendor relationship owner xác minh support portal, emergency channel và escalation target.
6. On-call owner liên kết runbook, vendor case template và reconciliation procedure.
7. Team kiểm tra status page subscription và API deprecation notices.
8. Diễn tập một case timeout, mở vendor case bằng account tổ chức và xác minh thông tin cần thiết.
9. Ghi evidence, ngày xác minh và owner cho lần review tiếp theo.

### Kết quả mong đợi

Khi incident xảy ra, operator có thể tìm từ Order Service đến Payment API, account production, support entitlement, vendor case channel, internal owner và runbook. Người trực biết mã tham chiếu nào có thể chia sẻ, dữ liệu nào phải redaction, cách giữ giao dịch trong trạng thái an toàn và cách đối soát sau khi provider phục hồi.

## 21. Những lỗi thường gặp khi quản lý vendor inventory

- **Chỉ ghi tên công ty:** không xác định được product, service, account và integration đang dùng.
- **Một vendor có một owner chung:** không ai chịu trách nhiệm kỹ thuật cho từng integration.
- **Chỉ lưu email cá nhân:** contact có thể nghỉ việc hoặc không có quyền hỗ trợ incident.
- **Không kiểm tra support tier:** tưởng có 24x7 nhưng entitlement thực tế chỉ hỗ trợ giờ hành chính.
- **Nhầm response time với resolution time:** cam kết phản hồi không phải cam kết phục hồi.
- **Không ghi region/account:** khó xác định đúng service instance khi mở case.
- **Bỏ qua subprocessor:** thiếu hiểu biết về data processing chain.
- **Không map data flow:** không biết dữ liệu nào được chia sẻ hoặc lưu ở đâu.
- **Lưu credential trong inventory:** biến tài liệu tham chiếu thành kho secret không an toàn.
- **Không ghi API/SDK version:** bỏ lỡ deprecation và breaking change.
- **Không kiểm tra quota:** integration có thể bị throttling khi tải tăng.
- **Không có fallback:** vendor outage trực tiếp làm dừng critical path.
- **Giả định status page là đủ:** status chung có thể không phản ánh account hoặc region cụ thể.
- **Không xác minh emergency contact:** thông tin chỉ tồn tại trên giấy.
- **Không cập nhật sau renewal/migration:** record stale làm sai quyết định vận hành.
- **Không decommission quyền cũ:** integration ngừng dùng nhưng credential và network access còn tồn tại.
- **Không ghi giới hạn bằng chứng:** ORR tưởng rằng dependency đã được kiểm chứng dù chưa thử.

## 22. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận dependency bên ngoài đã được nhận diện, có owner và có cách liên hệ/ứng phó phù hợp với mức độ quan trọng.

| Nhóm bằng chứng | Nội dung cần xem | Câu hỏi review |
|---|---|---|
| Vendor inventory | Vendor, product, service, account, environment, region và trạng thái | Có biết chính xác dịch vụ bên ngoài nào đang được sử dụng không? |
| Ownership | Business owner, service owner, technical owner và backup | Ai chịu trách nhiệm khi dependency gặp vấn đề? |
| Dependency map | Internal service, integration, endpoint và critical path | Có xác định được phạm vi ảnh hưởng không? |
| Support entitlement | Contract ID, support tier, severity, response target và expiry | Có mở được case đúng mức hỗ trợ khi cần không? |
| Contact/escalation | Portal, emergency channel, security contact, giờ hoạt động và backup | Người trực có thể liên hệ đúng đầu mối ngoài giờ không? |
| Data/access | Data flow, classification, subprocessor, remote access và audit | Vendor nhận hoặc truy cập dữ liệu nào, bằng cách nào? |
| Security assurance | Assessment, notification terms, vulnerability và continuity evidence | Các control quan trọng đã được review chưa? |
| Capacity/limits | Quota, rate limit, concurrency, cost và escalation | Dependency có đủ headroom cho tải và recovery không? |
| Resilience | Fallback, degraded mode, alternate provider và runbook | Có phương án khi vendor không sẵn sàng không? |
| Lifecycle | Renewal, maintenance, API deprecation, EOL và exit | Có trigger và owner để xử lý thay đổi không? |
| Verification | Contact test, portal access, evidence source và last verified date | Thông tin có hiện hành và đã được kiểm tra không? |
| Open risks | Gap, action, owner, due date và risk acceptance | Rủi ro còn lại có người chịu trách nhiệm không? |

Bằng chứng có thể gồm vendor register, dependency diagram, contract/support entitlement reference, contact verification record, data flow assessment, security review, quota evidence, runbook, fallback test và action register. Tài liệu thương mại hoặc bảo mật phải được liên kết qua kho có kiểm soát quyền; không đưa secret hoặc dữ liệu khách hàng vào ORR pack.

### Câu hỏi review trước go-live

- Mọi vendor/product/service trên critical path đã có trong inventory chưa?
- Có phân biệt vendor, product, service, integration và subprocessor không?
- Mỗi dependency có business owner, technical owner và backup phù hợp không?
- Có biết account, environment, region và API/SDK version đang sử dụng không?
- Criticality có dựa trên tác động thực tế và khả năng fallback không?
- Support entitlement, giờ hoạt động và severity response target có được xác minh từ nguồn hiện hành không?
- Primary/backup contact, emergency channel và escalation path có hoạt động không?
- Người trực có thể mở vendor case bằng account do tổ chức sở hữu không?
- Data flow, data classification, residency và vendor access đã được review chưa?
- Quota, rate limit, capacity và cost limit có headroom phù hợp không?
- Status page, maintenance và deprecation notice có được theo dõi bởi owner nhóm không?
- Fallback, reconciliation và exit/decommission procedure có runbook và evidence không?
- Inventory có ngày xác minh, nguồn, trạng thái và lịch review không?
- Các gap Critical/High có owner, deadline và quyết định risk acceptance hợp lệ không?

## 23. Checklist kiểm kê nhà cung cấp trước go-live

1. Đã nhận diện vendor trực tiếp, subprocessor, marketplace, SaaS, library và dependency gián tiếp chưa?
2. Mỗi record có vendor, product, service, integration và account reference rõ không?
3. Có xác định service nội bộ, environment, region và critical path phụ thuộc không?
4. Có business owner, service owner, technical owner, vendor relationship owner và backup không?
5. Criticality có xét impact, workaround, concentration và recovery dependency không?
6. Contract, support tier, entitlement, severity mapping và renewal date có được xác minh không?
7. Support portal, emergency channel, primary/backup contact và security contact có hiện hành không?
8. Giờ hoạt động, timezone, response target và escalation path có rõ không?
9. API/SDK/agent version, protocol, auth, network và credential reference có được ghi không?
10. Data flow, data categories, residency, subprocessor, retention và vendor access đã được review chưa?
11. Security assurance, incident notification và continuity evidence có nguồn và ngày đánh giá không?
12. Quota, rate limit, concurrency, storage, cost và headroom có được kiểm tra không?
13. Status page, maintenance, security advisory và deprecation notice có owner theo dõi không?
14. Fallback, degraded mode, alternate provider, reconciliation và runbook có được xác định không?
15. Contact/entitlement/portal đã được xác minh bởi người có trách nhiệm chưa?
16. Inventory có version, audit, access control và lịch review không?
17. Credential và tài liệu nhạy cảm có được giữ trong kho chuyên dụng, không nằm trong inventory mở không?
18. Exit/decommission có quy trình thu hồi access, credential, data và billing không?
19. Gap còn lại có owner, deadline, acceptance criteria và risk approver không?

Kiểm kê bên cung cấp dịch vụ, sản phẩm và đầu mối hỗ trợ giúp tổ chức hiểu rõ phụ thuộc bên ngoài và khả năng nhận trợ giúp khi production gặp sự cố. Khi từng dependency có owner, integration map, entitlement, contact đã xác minh, data/access boundary, giới hạn capacity và phương án continuity, ORR có bằng chứng để đánh giá dịch vụ có thể được vận hành và hỗ trợ an toàn sau go-live.

