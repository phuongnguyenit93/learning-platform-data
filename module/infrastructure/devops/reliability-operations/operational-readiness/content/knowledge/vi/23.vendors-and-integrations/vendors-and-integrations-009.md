# Theo dõi thông báo bảo trì, ngừng hỗ trợ và thay đổi phiên bản

Dịch vụ production thường phụ thuộc vào nhiều nhà cung cấp và nền tảng bên ngoài: cloud provider, database managed service, SaaS, payment gateway, identity provider, DNS, CDN, message broker, thư viện, API đối tác và thiết bị mạng. Các nhà cung cấp có thể thông báo bảo trì, thay đổi endpoint, nâng phiên bản, ngừng hỗ trợ một runtime hoặc loại bỏ API cũ. Nếu nhóm không nhận được thông báo, không biết thành phần nào bị ảnh hưởng hoặc không có thời gian chuẩn bị, một thay đổi bên ngoài có thể gây outage dù code của service không thay đổi.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, quản lý thông báo nhà cung cấp là một phần của quản trị dependency và readiness liên tục. Bài học này hướng dẫn cách lập inventory nhà cung cấp/tích hợp, thiết lập nguồn nhận thông báo đáng tin cậy, phân loại maintenance/EOL/deprecation/version change, đánh giá phạm vi và rủi ro, lập kế hoạch kiểm thử và migration, phối hợp với vendor, theo dõi sau thay đổi và lưu bằng chứng cho Operational Readiness Review (ORR). Mục tiêu là biến thông báo bên ngoài thành công việc có owner, deadline, quyết định và bằng chứng, để service không bị bất ngờ khi dependency thay đổi.

## 1. Vì sao cần theo dõi thông báo nhà cung cấp?

Một thông báo có thể ảnh hưởng trực tiếp đến availability, security, data compatibility, performance, chi phí hoặc khả năng hỗ trợ. Tác động có thể xảy ra vào một thời điểm cụ thể, hoặc tích lũy dần khi vendor kết thúc vòng đời của một phiên bản.

Ví dụ:

- Cloud provider bảo trì network fabric tại một availability zone; workload không có redundancy có thể mất kết nối.
- Database provider nâng engine minor version; extension hoặc query plan có thể thay đổi.
- SaaS provider loại bỏ API v1; integration tiếp tục gọi endpoint cũ sẽ nhận lỗi.
- Identity provider thay đổi certificate hoặc signing algorithm; token validation có thể thất bại.
- Vendor ngừng security support cho runtime; lỗ hổng mới sẽ không còn bản vá từ kênh hỗ trợ hiện tại.
- Payment provider đổi quota hoặc rate-limit policy; retry pattern cũ có thể tạo backlog.
- CDN/DNS provider thay đổi endpoint hoặc control plane; routing và certificate automation có thể bị ảnh hưởng.

Theo dõi thông báo giúp tổ chức:

- Phát hiện sớm thay đổi có thể phá vỡ dependency hoặc hợp đồng tích hợp.
- Chuẩn bị maintenance window, failover, migration và rollback/forward-fix.
- Đảm bảo version đang chạy còn được vendor hỗ trợ.
- Ưu tiên công việc theo criticality, exposure và thời hạn.
- Phối hợp đúng service owner, platform team, security, data owner và vendor.
- Cập nhật runbook, monitoring, support entitlement và kế hoạch continuity.
- Cung cấp evidence để reviewer đánh giá rủi ro bên thứ ba trong ORR.

### 1.1. Phạm vi thông báo cần theo dõi

Không chỉ theo dõi email có từ “maintenance”. Một notice có thể xuất hiện dưới nhiều dạng:

- Planned maintenance, emergency maintenance và service degradation.
- End of sale, end of maintenance, end of security support, end of support và end of life.
- API/SDK/runtime/database version deprecation hoặc sunset.
- Breaking change, schema change, endpoint/domain/IP change.
- Certificate, TLS, cipher, signing key hoặc authentication policy change.
- Quota, rate limit, pricing, region, capacity và service tier change.
- SLA/support contract, support channel hoặc escalation process change.
- Security advisory, vulnerability, incident hoặc compromise notification.
- Data residency, retention, privacy, compliance và terms change.
- Product acquisition, service retirement hoặc migration sang sản phẩm khác.

### 1.2. Phân biệt thông báo với quyết định nội bộ

Vendor notice là thông tin đầu vào, không tự động trở thành change approval. Tổ chức vẫn phải xác minh notice có áp dụng cho tenant/region/version đang dùng không, đánh giá impact, quyết định phương án và phê duyệt thay đổi theo quy trình nội bộ. Một thông báo “không cần hành động” cũng cần được ghi nhận khi nó đã được đánh giá và có căn cứ.

## 2. Lập inventory nhà cung cấp và tích hợp

Không thể đánh giá notice nếu không biết service đang sử dụng sản phẩm nào, ở đâu, phiên bản nào và ai chịu trách nhiệm. Inventory cần liên kết vendor, contract, integration endpoint, runtime dependency và service owner.

### 2.1. Các loại nhà cung cấp và dependency

| Loại | Ví dụ | Thành phần cần theo dõi |
|---|---|---|
| Cloud/infrastructure | IaaS, network, object storage, managed Kubernetes. | Region, zone, instance family, API, maintenance policy, quota. |
| Managed data platform | Database, cache, search, message broker. | Engine/version, extension, maintenance window, backup/PITR, replication. |
| SaaS/business platform | CRM, ticketing, ERP, analytics. | Tenant, API version, connector, webhook, data export và support tier. |
| Identity/security | IdP, KMS, secrets, PKI, WAF, endpoint protection. | Certificate, key, protocol, policy, agent version và trust chain. |
| Network/content | DNS, CDN, load balancer, transit, VPN. | Domain, IP ranges, routing, TLS, DNS TTL và peering. |
| Payment/communication | Payment gateway, email, SMS, messaging. | API/SDK, quota, idempotency, callback, settlement và delivery policy. |
| Software supply chain | Runtime, OS, library, CI runner, artifact registry. | Package/version, SBOM, support lifecycle, advisory và provenance. |
| Hardware/appliance | Firewall, storage, network appliance. | Model, firmware, support contract, replacement parts và maintenance. |
| External partner/API | Logistics, data provider, partner integration. | Contract, endpoint, schema, authentication, SLA và contact. |

### 2.2. Metadata tối thiểu cho inventory

| Trường | Ý nghĩa |
|---|---|
| Vendor/product/service | Tên pháp nhân hoặc nhà cung cấp, sản phẩm và dịch vụ cụ thể. |
| Vendor account/tenant | Account, subscription, tenant hoặc customer ID nội bộ cần tham chiếu an toàn. |
| Service owner | Người chịu trách nhiệm nghiệp vụ và readiness của service phụ thuộc. |
| Technical owner | Nhóm vận hành tích hợp, cấu hình và migration. |
| Vendor contact | Support portal, account team, escalation contact và support entitlement. |
| Service/environment | Production, staging, development, region và account/project. |
| Integration surface | API, SDK, endpoint, protocol, webhook, agent, connector hoặc network path. |
| Current version | Version, API revision, engine, runtime, firmware hoặc contract tier đang dùng. |
| Support lifecycle | Support status, maintenance channel, EOL/EOS/deprecation date. |
| Criticality | Business criticality, data sensitivity, availability requirement và blast radius. |
| Contract/SLA | Renewal, support hours, response target, maintenance terms và exclusions. |
| Notice sources | Email list, portal, RSS/feed, status page, API/webhook và owner theo dõi. |
| Recovery option | Redundancy, fallback, migration, export/restore hoặc alternative provider. |
| Evidence | Contract reference, architecture map, version inventory, notice record và test. |

Không lưu password, API secret hoặc private key trong inventory. Dùng reference đến secret manager hoặc hệ thống quản lý hợp đồng có quyền truy cập phù hợp.

### 2.3. Liên kết vendor với service và dependency map

Một vendor có thể cung cấp nhiều sản phẩm cho nhiều service; một service có thể phụ thuộc vào nhiều vendor. Cần liên kết hai chiều để trả lời:

- Nếu vendor X thay đổi endpoint, service nào bị ảnh hưởng?
- Nếu service Y cần migration, vendor nào phải phối hợp?
- Nếu một vendor bị outage, critical journey nào bị gián đoạn?
- Nếu contract hết hạn, ai chịu trách nhiệm gia hạn hoặc thay thế?
- Nếu một integration bị loại bỏ, có đường fallback nào?

Dependency map nên thể hiện service, integration, data flow, trust boundary, region, owner và critical path. Chỉ liệt kê vendor name không đủ để xác định blast radius.

## 3. Thiết lập nguồn nhận thông báo đáng tin cậy

Thông báo có thể đến qua email, portal, status page, RSS, API, webhook, account manager hoặc security mailing list. Nên có nhiều nguồn phù hợp với mức criticality để giảm nguy cơ bỏ sót.

### 3.1. Các kênh thông báo

- **Vendor notification portal:** cấu hình subscription theo product, tenant, region và severity.
- **Email distribution list:** dùng mailbox/group do tổ chức quản lý, không phụ thuộc một nhân viên.
- **Status page:** theo dõi incident, maintenance và component status; lưu link theo service.
- **RSS/Atom/API/webhook:** tự động hóa thu thập khi vendor hỗ trợ.
- **Security advisory feed:** theo dõi CVE, patch, key rotation và security bulletin.
- **Account/customer success contact:** xác minh thay đổi có ảnh hưởng đến hợp đồng hoặc tenant cụ thể.
- **Release notes/changelog:** theo dõi API, SDK, engine, feature và behavior change.
- **Support case:** nhận xác nhận trực tiếp cho câu hỏi về scope hoặc migration.

### 3.2. Xác minh tính xác thực của notice

Thông báo về maintenance hoặc version change có thể chứa link, attachment hoặc yêu cầu thao tác nhạy cảm. Trước khi hành động:

- Kiểm tra domain và sender theo kênh vendor đã đăng ký.
- Đăng nhập portal bằng bookmark hoặc URL đã biết, không dựa vào link lạ trong email.
- Đối chiếu notice ID với portal/status page hoặc support case.
- Xác minh tenant, product, region và account scope.
- Với security advisory, kiểm tra chữ ký hoặc nguồn công bố chính thức nếu có.
- Không cung cấp credential, token hoặc thông tin nhạy cảm qua form không được xác thực.
- Ghi nguồn, thời điểm nhận và người xác minh.

Nếu notice đáng ngờ hoặc yêu cầu thay đổi credential/payment detail bất thường, chuyển security/phishing process. Không tự chạy script hoặc tải công cụ từ link chưa xác minh.

### 3.3. Subscription cần được kiểm tra định kỳ

Đừng giả định notification được bật mặc định hoặc không thay đổi sau khi tenant được tạo. Kiểm tra:

- Đúng product, tenant, region và environment đã đăng ký.
- Mailing list có thành viên hiện tại và backup.
- Email không bị bounce, quarantine hoặc filter.
- Portal có đúng role nhận notification.
- Status page component mapping khớp dependency thực tế.
- Webhook/API collector còn hoạt động và có alert khi ingest thất bại.
- Contact khi hết giờ hành chính và escalation path còn hiệu lực.

### 3.4. Nguồn tập trung và chống bỏ sót

Có thể đưa notice vào ticketing/change management system hoặc vendor event register. Mỗi notice cần ID, source, received time, due date, affected product và owner. Nếu dùng automation, giữ raw notice/reference để truy vết, đồng thời tránh tạo ticket trùng từ email và webhook cho cùng một sự kiện.

## 4. Phân loại thông báo và sự kiện vòng đời

Phân loại giúp xác định mức độ khẩn cấp, người cần tham gia và thời gian xử lý.

| Loại notice | Nội dung | Hành động ban đầu |
|---|---|---|
| Planned maintenance | Vendor bảo trì theo lịch, có thể có downtime hoặc performance impact. | Xác minh scope/window, redundancy, traffic và communication. |
| Emergency maintenance | Thay đổi khẩn cấp do security, stability hoặc infrastructure risk. | Triage ngay, kiểm tra service impact và escalation. |
| Service incident/degradation | Vendor đang gặp outage hoặc chất lượng giảm. | Kích hoạt dependency incident procedure và theo dõi status. |
| Version release | Có version mới, feature hoặc behavior change. | Đọc release notes, compatibility và test plan. |
| Deprecation | API/feature/version được khuyến cáo ngừng sử dụng trước sunset. | Xác định migration path và deadline. |
| End of support/life | Vendor ngừng một phần hoặc toàn bộ hỗ trợ. | Lập lifecycle remediation và risk exception nếu cần. |
| Breaking change | Contract/schema/protocol/behavior không tương thích ngược. | Impact analysis, migration và staged rollout. |
| Certificate/key/protocol change | Trust, TLS, signing hoặc authentication thay đổi. | Kiểm tra chain, client compatibility và rotation window. |
| Quota/pricing/region change | Giới hạn hoặc điều kiện dịch vụ thay đổi. | Capacity/cost analysis và business approval. |
| Contract/support change | SLA, support tier, contact hoặc entitlement thay đổi. | Procurement/legal/service owner review. |
| Security advisory | Vulnerability, exploit hoặc biện pháp khẩn cấp. | Security triage và patch/mitigation response. |

### 4.1. Maintenance có lịch

Một maintenance notice thường nêu product/component, region, start/end time, expected impact và hành động cần làm. Cần xác minh:

- Maintenance có downtime, restart, failover hay chỉ giảm performance?
- Có ảnh hưởng control plane, data plane hoặc cả hai?
- Có thể chọn window khác không?
- Redundancy/failover có tự động và đã được thử chưa?
- Backup, replication, queue và scheduled job có bị ảnh hưởng không?
- Có thể xảy ra connection reset, DNS change hoặc certificate rotation không?
- Có cần thông báo người dùng hoặc điều chỉnh change calendar không?
- Ai theo dõi trong và sau maintenance?

### 4.2. Emergency maintenance

Emergency maintenance có thể có lead time ngắn và liên quan đến security hoặc stability. Không chờ quy trình lập kế hoạch dài như thay đổi thường kỳ; cần dùng emergency change process đã phê duyệt, đánh giá impact, chuẩn bị fallback và thông báo các owner liên quan. Sau sự kiện, xác minh trạng thái và review quyết định.

### 4.3. Deprecation và sunset

Deprecation thường là giai đoạn vendor thông báo một API/feature sẽ bị loại bỏ trong tương lai. Sunset/retirement là mốc ngừng cung cấp hoặc ngừng chấp nhận request. Hai mốc có thể cách nhau đáng kể.

Ghi rõ:

- Ngày thông báo và ngày sunset.
- Version/endpoint/feature bị ảnh hưởng.
- Có warning header, telemetry hoặc compatibility mode không.
- Target version và migration guide.
- Có giai đoạn dual support hoặc grace period không.
- Vendor có thể gia hạn hay không và điều kiện.
- Ngày cần hoàn thành migration nội bộ, có buffer trước sunset.

Không đợi đến ngày sunset mới bắt đầu migration. Vendor có thể ngừng hỗ trợ sớm hơn theo điều khoản hoặc thay đổi điều kiện gia hạn.

### 4.4. End of support và end of life

Các thuật ngữ có thể khác nhau giữa vendor. Một sản phẩm có thể ngừng bán nhưng vẫn được hỗ trợ; một version có thể ngừng security patch trước khi ngừng technical support. Phải dùng định nghĩa và mốc ngày từ lifecycle policy của vendor cho đúng edition/support tier.

| Mốc thường gặp | Ý nghĩa cần xác minh |
|---|---|
| End of sale | Không còn bán mới; existing customer có thể vẫn được hỗ trợ. |
| End of standard maintenance | Ngừng update thường kỳ hoặc bug fix thông thường. |
| End of security support | Không còn security patch theo support channel hiện tại. |
| End of support | Vendor ngừng hỗ trợ theo phạm vi đã công bố. |
| End of life | Sản phẩm kết thúc vòng đời theo chính sách vendor. |
| Extended support end | Kết thúc giai đoạn hỗ trợ mở rộng nếu có. |

### 4.5. Version và API change

Release mới có thể thay đổi behavior dù version number chỉ tăng minor/patch. Đọc release notes, migration guide, known issues, compatibility matrix và support policy. Không suy luận mức độ tương thích chỉ từ Semantic Versioning nếu vendor không cam kết tuân thủ chuẩn đó.

## 5. Tiếp nhận và xử lý notice theo một workflow chuẩn

Notice cần đi qua một quy trình từ lúc nhận đến lúc đóng, kể cả khi kết luận cuối cùng là “không ảnh hưởng”.

### 5.1. Workflow tổng quát

```mermaid
flowchart TD
    A[Nhận vendor notice] --> B[Xác minh nguồn và notice ID]
    B --> C[Ánh xạ product, tenant, region, version]
    C --> D[Đánh giá impact và deadline]
    D --> E{Có ảnh hưởng service?}
    E -->|Không| F[Ghi căn cứ và đóng notice]
    E -->|Có| G[Chỉ định owner và priority]
    G --> H[Lập change/migration/test plan]
    H --> I[Phê duyệt và triển khai theo wave]
    I --> J[Verify, update inventory/runbook]
    J --> K[Đóng notice và lưu evidence]
```

### 5.2. Các bước xử lý

1. **Intake:** lưu notice ID, source, received timestamp và deadline.
2. **Authenticity:** xác minh sender, portal, signature/reference và tenant scope.
3. **Applicability:** đối chiếu product, version, region, feature và support tier.
4. **Impact analysis:** xác định service, critical journey, data, security và operational impact.
5. **Prioritization:** chọn urgency, owner và target date theo policy.
6. **Decision:** migrate, patch, reschedule, accept risk có thời hạn hoặc không ảnh hưởng.
7. **Plan:** test, change, rollout, communication, rollback/forward-fix và vendor coordination.
8. **Execute:** thực hiện theo change process, ghi checkpoint và status.
9. **Verify:** kiểm tra version, behavior, SLI/SLO, data và support state.
10. **Close:** cập nhật inventory, runbook, lifecycle register và evidence.

### 5.3. Thông tin cần có trong notice record

- Notice ID, title, vendor, product và nguồn.
- Ngày nhận, ngày công bố, effective date và deadline.
- Loại notice và mức độ khẩn cấp do vendor gán.
- Affected version, tenant, region, endpoint hoặc component.
- Service/dependency liên quan và owner.
- Impact analysis, assumption và unknowns.
- Vendor recommended action và internal decision.
- Change/migration ticket, test evidence và rollout window.
- Vendor support case/contact và response.
- Residual risk, exception/approval nếu có.
- Verification result, closure date và follow-up.

## 6. Đánh giá mức độ ưu tiên và rủi ro

Không nên xử lý theo thứ tự email đến. Một notice có deadline xa nhưng liên quan security support hoặc critical API có thể quan trọng hơn maintenance ngắn của môi trường thử nghiệm.

### 6.1. Yếu tố đánh giá

| Yếu tố | Câu hỏi |
|---|---|
| Service criticality | Dependency hỗ trợ critical journey nào? |
| Exposure | Có internet-facing, privileged access hoặc data nhạy cảm không? |
| Change type | Downtime, breaking change, security fix hay chỉ optional feature? |
| Deadline/lead time | Còn bao lâu đến maintenance, sunset hoặc support end? |
| Blast radius | Bao nhiêu service, tenant, region và workload bị ảnh hưởng? |
| Reversibility | Có thể rollback, failover hoặc chuyển provider không? |
| Data risk | Có schema, consistency, retention hoặc export/import change không? |
| Vendor support | Có support entitlement, response target và escalation path phù hợp không? |
| Testability | Có sandbox, staging, compatibility test và migration rehearsal không? |
| Alternative | Có provider/implementation thay thế hay lock-in cao? |

### 6.2. Priority bands

Tổ chức có thể dùng các band như:

- **Critical:** security exposure đang bị khai thác, breaking change xảy ra trước khi có thể triển khai, hoặc maintenance đe dọa critical service mà không có redundancy.
- **High:** EOL/security support sắp kết thúc, API sunset ảnh hưởng production hoặc cần migration nhiều service.
- **Medium:** version/contract change có tác động nhưng còn thời gian và workaround được kiểm chứng.
- **Low:** notice chỉ ảnh hưởng non-production, optional feature hoặc không áp dụng đến workload hiện tại.

Các band phải gắn với SLA nội bộ và người có quyền quyết định. Vendor severity chỉ là một đầu vào; vendor có thể phân loại theo mức độ ảnh hưởng toàn nền tảng chứ không theo criticality của service riêng.

### 6.3. Lead time và buffer

Đặt target completion trước deadline của vendor để còn thời gian test, sửa lỗi và xử lý dependency. Buffer cần tính đến:

- Thời gian vendor trả lời support case.
- Change freeze và maintenance calendar.
- Procurement/license hoặc approval pháp lý.
- Migration rehearsal và data validation.
- Rollout nhiều region/tenant.
- Khả năng rollback hoặc forward-fix.
- Thời gian user/customer communication.

Không lập kế hoạch hoàn thành đúng ngày sunset nếu có thể tránh được. Nếu vendor chỉ cho grace period, xác nhận bằng văn bản và ghi expiry.

### 6.4. Khi notice không áp dụng

Có thể đóng notice với kết luận “not affected” khi đã đối chiếu đúng tenant, version, region, feature và deployment inventory. Lưu căn cứ như package manifest, configuration, vendor response hoặc architecture mapping. Không đóng chỉ dựa trên giả định “chúng ta chắc không dùng tính năng đó”.

## 7. Theo dõi maintenance window

Maintenance window cần được đưa vào lịch thay đổi và kế hoạch vận hành, không chỉ lưu trong email.

### 7.1. Chuẩn hóa thời gian

Vendor có thể công bố giờ theo UTC, local time hoặc timezone của region. Khi ghi lịch:

- Lưu nguyên timezone trong notice.
- Chuyển sang timezone nội bộ nhưng giữ timestamp gốc.
- Kiểm tra daylight saving time nếu vùng liên quan có áp dụng.
- Ghi start, expected end và buffer sau maintenance.
- Xác minh cửa sổ có thay đổi sau khi vendor cập nhật notice.

Không suy luận timezone từ tên region hoặc ngôn ngữ email.

### 7.2. Chuẩn bị trước window

- Xác nhận service/dependency và component bị ảnh hưởng.
- Kiểm tra redundancy, replica health và failover readiness.
- Kiểm tra backup/recovery point nếu data plane có thể thay đổi.
- Kiểm tra queue, scheduled job, batch và long-running transaction.
- Xác minh capacity của vùng còn lại nếu cần failover.
- Chốt on-call, vendor contact và incident bridge.
- Cập nhật maintenance notice cho support và stakeholder.
- Xác định metric, alert và stop condition.
- Kiểm tra change freeze/blackout và xung đột lịch.

### 7.3. Theo dõi trong window

Theo dõi vendor status, health của dependency, connection reset, error/latency, replication lag, queue age và user journey. Ghi lại thời điểm vendor bắt đầu/kết thúc, các lần update và tác động thực tế. Nếu vendor kéo dài window, đánh giá lại capacity và thông báo stakeholder.

### 7.4. Sau maintenance

- Xác nhận vendor status đã trở lại normal hoặc trạng thái degraded được giải thích.
- Kiểm tra version/config/endpoint nếu vendor có thay đổi.
- Chạy smoke/synthetic test và business-critical journey.
- Kiểm tra backlog, replication, job và data integrity.
- Xác nhận alert/telemetry không còn lỗi do thay đổi.
- Ghi actual impact và duration so với notice.
- Đóng change/notice khi owner chấp nhận evidence.

## 8. Quản lý thay đổi phiên bản và API

Version change có thể ảnh hưởng contract, behavior, performance và supportability. Cần xác định loại version và cách vendor định nghĩa compatibility.

### 8.1. Phân biệt version surface

- Application SDK/client library.
- Public REST/GraphQL/gRPC API.
- Database engine, extension và wire protocol.
- Runtime/OS/container base image.
- Agent, sidecar, plugin và connector.
- Firmware/appliance software.
- Authentication protocol, certificate và signing key.
- Schema/event version và webhook payload.

Một service có thể dùng nhiều version surface cùng lúc. Upgrade SDK không tự động nâng API version; API version mới cũng có thể yêu cầu runtime hoặc authentication library mới.

### 8.2. Compatibility assessment

Kiểm tra:

- Breaking/non-breaking change và deprecation note.
- Request/response schema, field required/optional, enum và error code.
- Authentication, authorization, token claim và TLS requirements.
- Pagination, ordering, timeout, retry, idempotency và rate limit.
- Webhook signature, event ordering và delivery behavior.
- Data type, precision, timezone và null semantics.
- SDK/runtime support matrix.
- Behavior thay đổi ở default configuration.
- Known issues, performance regression và rollback limitation.

Không chỉ kiểm tra compile thành công. Một client có thể compile nhưng xử lý sai enum mới, timeout, retry hoặc trạng thái business.

### 8.3. Chiến lược migration

Tùy loại thay đổi, có thể:

- Pin version và nâng cấp trong release riêng.
- Dual support hai API version trong giai đoạn chuyển tiếp.
- Dùng adapter/anti-corruption layer để cô lập contract vendor.
- Chạy consumer contract test và integration test.
- Canary một phần tenant/traffic.
- Dual-read hoặc shadow traffic nếu data/privacy policy cho phép.
- Dùng expand-and-contract cho schema/event change.
- Chuyển dần webhook/endpoint và xác minh callback.
- Tạo fallback/alternative provider nếu service critical.

Không dùng dual-write hoặc shadow request nếu chưa kiểm soát side effect, idempotency và dữ liệu nhạy cảm. Với payment, email hoặc external mutation, phải dùng sandbox hoặc cơ chế dry-run do vendor hỗ trợ.

### 8.4. Rollback và forward compatibility

Trước khi upgrade, xác định:

- Artifact/SDK/API version trước có còn được vendor hỗ trợ không?
- Data/schema đã thay đổi theo cách code cũ không đọc được chưa?
- Credential/certificate/endpoint có còn hoạt động với client cũ không?
- Có thể route về endpoint cũ hay vendor đã tắt?
- Có cần forward-fix thay vì rollback không?
- Có thể giữ adapter hoặc compatibility layer tạm thời không?

Một version bị sunset có thể không thể rollback sau khi vendor tắt endpoint. Trong trường hợp đó, cần test migration và forward recovery trước deadline; không coi deploy artifact cũ là phương án rollback hợp lệ.

## 9. Quản lý EOL/EOS và deprecation

EOL/EOS cần được theo dõi như một backlog lifecycle có deadline, không chỉ là một cảnh báo kỹ thuật.

### 9.1. Tạo lifecycle register

Mỗi component cần có:

- Product/edition/version và vendor.
- Support policy link và ngày vendor công bố.
- End of sale, maintenance, security support, support và life date.
- Asset, service, region và environment đang dùng.
- Target version/replacement và migration path.
- Compatibility, data migration và licensing impact.
- Owner, priority, target date và milestone.
- Compensating control nếu chưa thể thay thế.
- Exception approver, expiry và review trigger.

### 9.2. Lập kế hoạch trước ngày hết hỗ trợ

1. Xác nhận ngày lifecycle theo edition và support contract.
2. Lập danh sách asset/artifact/dependency bị ảnh hưởng.
3. Chọn target version hoặc replacement còn support đủ dài.
4. Kiểm tra compatibility và migration guide.
5. Đánh giá capacity, license, downtime và data conversion.
6. Lập test, rehearsal, rollout và recovery plan.
7. Hoàn thành migration trước mốc vendor với buffer.
8. Quét lại inventory để tìm instance/version còn sót.
9. Cập nhật support contract, runbook và lifecycle register.

### 9.3. Khi chưa thể migration đúng hạn

Ghi exception với lý do, affected asset, exposure, residual risk, compensating controls, approver, owner, migration milestone và expiry. Compensating control có thể là network isolation, feature disable, allowlist, enhanced monitoring hoặc hạn chế privilege; phải kiểm chứng hiệu quả.

Exception không làm sản phẩm EOL trở thành supported. Nó chỉ ghi nhận residual risk được chấp nhận trong một khoảng thời gian. Gia hạn cần đánh giá lại, không tự động kéo dài.

## 10. Phối hợp với vendor và sử dụng support entitlement

Khi notice chưa rõ hoặc migration gặp lỗi, nhóm cần biết quyền hỗ trợ đã mua và cách mở case đúng mức ưu tiên.

### 10.1. Kiểm tra support entitlement

- Product/tenant có nằm trong support contract không?
- Support tier và response target nào áp dụng?
- Có 24x7 support cho production critical incident không?
- Có giới hạn số case hoặc loại case không?
- Có named technical account manager/solution architect không?
- Có escalation path ngoài giờ hành chính không?
- Có quyền extended support hoặc grace period không?
- Ai trong tổ chức được phép mở case và chia sẻ evidence?

Response target trong hợp đồng không nhất thiết là thời gian giải quyết. Phân biệt initial response, update cadence, workaround target và resolution target nếu vendor công bố.

### 10.2. Mở vendor support case

Một case hữu ích nên có:

- Notice ID hoặc incident reference.
- Product, version, tenant/region và thời gian xảy ra (timezone).
- Impact, severity nội bộ và user/business effect.
- Reproduction steps, error code, request/correlation ID.
- Log/trace đã masking và evidence cần thiết.
- Những bước đã thử, kết quả và thay đổi gần nhất.
- Câu hỏi hoặc quyết định cần vendor xác nhận.
- Contact, support entitlement và next update time.

Không gửi credential, private key, token, dữ liệu cá nhân hoặc dump dữ liệu production không được phê duyệt. Dùng secure upload channel và masking theo policy.

### 10.3. Escalation khi vendor không phản hồi

- Xác nhận case priority và entitlement.
- Cập nhật impact, evidence và business deadline.
- Liên hệ escalation manager/account team theo hợp đồng.
- Kích hoạt internal incident/change authority nếu deadline bị đe dọa.
- Đánh giá workaround, failover hoặc alternative provider.
- Ghi lại vendor non-response như một dependency risk.

Không để migration critical phụ thuộc vào một lời hứa miệng không có reference. Với quyết định về grace period, compatibility hoặc support exception, yêu cầu xác nhận bằng văn bản hoặc qua portal có thể truy vết.

## 11. Theo dõi security advisory và thay đổi trust

Một số notice có thời hạn rất ngắn vì liên quan certificate, key, TLS, vulnerability hoặc compromise.

### 11.1. Certificate và key change

Theo dõi:

- Certificate expiration và replacement chain.
- Root/intermediate CA rotation.
- Hostname/SAN, trust store và certificate pinning.
- TLS version/cipher deprecation.
- Signing key/JWKS rotation và key overlap window.
- Token issuer/audience/claim change.
- mTLS client certificate và workload identity.

Test cả client cũ, agent, webhook consumer và integration nằm ngoài deployment pipeline chính. Một số thiết bị hoặc partner có trust store cập nhật thủ công nên cần lead time riêng.

### 11.2. Security advisory và vulnerability

Khi vendor công bố lỗ hổng:

- Xác minh affected product/version và exposure.
- Đối chiếu inventory/SBOM/deployment.
- Kiểm tra exploit evidence, security severity và business criticality.
- Xác định fixed version, mitigation và patch deadline.
- Mở security/change incident nếu cần.
- Test patch và rollout theo emergency process.
- Quét lại và xác nhận control sau remediation.

Nếu có dấu hiệu compromise, xử lý theo incident response và bảo toàn evidence. Nâng version không tự chứng minh hệ thống đã sạch.

### 11.3. Thay đổi authentication hoặc network trust

Vendor có thể thay IP range, DNS endpoint, OAuth scope, signing algorithm, webhook signature hoặc allowlist. Cần kiểm tra firewall, proxy, DNS, certificate, IAM policy và secret rotation. Không mở rộng network allowlist vô thời hạn để khắc phục tạm nếu chưa có owner và expiry.

## 12. Kiểm thử và triển khai thay đổi vendor

Mọi thay đổi có tác động production cần đi qua change management phù hợp. Mức kiểm thử phụ thuộc criticality và loại thay đổi.

### 12.1. Test strategy

- **Compatibility test:** client, SDK, runtime, API và schema tương thích.
- **Contract test:** request/response, event, webhook và error semantics.
- **Integration test:** authentication, network, timeout, retry, idempotency và data flow.
- **Performance test:** latency, throughput, quota và saturation.
- **Resilience test:** timeout, failover, retry budget, circuit breaker và recovery.
- **Security test:** TLS, certificate, signature, permission và audit.
- **Data test:** migration, precision, consistency, export/import và reconciliation.
- **Operational test:** alert, dashboard, runbook, support case và escalation.

### 12.2. Môi trường và dữ liệu thử nghiệm

Ưu tiên sandbox hoặc staging có behavior gần production. Xác minh sandbox không khác quá nhiều về quota, feature, API version hoặc data semantics. Nếu vendor không cung cấp sandbox, dùng contract test, recorded response đã masking hoặc controlled test tenant.

Không gửi dữ liệu production nhạy cảm đến môi trường thử nghiệm nếu chưa có approval và biện pháp bảo vệ. Với payment, email, SMS và webhook, tắt hoặc sandbox hóa side effect.

### 12.3. Staged rollout

Một kế hoạch rollout có thể gồm:

1. Developer/test environment.
2. Integration/staging với dependency vendor.
3. Canary hoặc một tenant/region được chọn.
4. Mở rộng theo wave.
5. Hoàn tất và cập nhật inventory.

Ở mỗi wave, xác định success criteria, observation window, stop trigger và rollback/forward-fix. Nếu vendor tắt endpoint cũ tại một thời điểm cố định, bảo đảm rollout hoàn tất trước thời điểm đó và không phụ thuộc rollback về endpoint đã bị sunset.

### 12.4. Verify sau thay đổi

- Version/API endpoint thực tế đúng target.
- Authentication/TLS/certificate và network path hoạt động.
- Critical journey và contract test đạt.
- Error/latency/quota/timeout trong giới hạn.
- Webhook/event không mất hoặc xử lý trùng.
- Data integrity và reconciliation đạt.
- Alert/runbook/owner cập nhật.
- Vendor support xác nhận case/change hoàn tất nếu cần.

## 13. Quản lý lịch, deadline và trách nhiệm

Notice register chỉ có giá trị nếu được review thường xuyên và có người chịu trách nhiệm.

### 13.1. Lịch review

Tần suất review phụ thuộc số vendor và criticality. Có thể kết hợp:

- Intake tự động hàng ngày cho notice mới.
- Triage định kỳ hàng tuần cho notice chưa đóng.
- Review hàng tháng với vendor critical và lifecycle register.
- Quarterly review support entitlement, contact và contract.
- Review ad hoc khi vendor phát security advisory hoặc emergency maintenance.
- Review trước change freeze, peak season hoặc business-critical event.

### 13.2. Phân vai

| Vai trò | Trách nhiệm |
|---|---|
| Vendor relationship owner | Quản lý mối quan hệ, contract, entitlement và escalation. |
| Service owner | Đánh giá business impact và chấp nhận residual risk. |
| Integration/technical owner | Phân tích version, endpoint, SDK, test và migration. |
| Platform/operations | Lập maintenance calendar, monitoring và operational readiness. |
| Security | Đánh giá advisory, trust, certificate, vulnerability và data exposure. |
| Data owner | Đánh giá schema, migration, retention, export và reconciliation. |
| Procurement/legal | Review contract, support terms, privacy và compliance. |
| Change manager | Điều phối approval, window, conflict và rollout record. |

### 13.3. Deadline và escalation

Mỗi notice cần due date nội bộ sớm hơn deadline vendor khi có thể. Escalate khi:

- Không xác định được affected asset hoặc owner.
- Notice critical không có response trong SLA triage nội bộ.
- Migration lead time lớn hơn thời gian còn lại.
- Vendor chưa xác nhận grace period hoặc support entitlement.
- Test thất bại hoặc target version không tương thích.
- Maintenance trùng change freeze hoặc business peak.
- Residual risk cần vượt thẩm quyền service owner.

## 14. Monitoring và alert cho vendor lifecycle

Monitoring không chỉ là xem status page. Cần phát hiện cả ngày deadline sắp đến và thay đổi thực tế ở integration.

### 14.1. Signal cần theo dõi

- Notice mới, notice severity và deadline chưa triage.
- EOL/EOS/deprecation date theo thời gian còn lại.
- API version/endpoint đang được gọi trong runtime.
- Deprecation warning header hoặc response code.
- Certificate/key expiry và trust chain change.
- Vendor status, incident và maintenance update.
- Quota/rate-limit usage, 429/5xx và latency.
- SDK/runtime/package version và security advisory.
- Support contract renewal/expiry và entitlement.
- Open vendor case, response delay và escalation age.

### 14.2. Alert có thể hành động

Ví dụ alert:

- Notice critical chưa có owner sau thời gian triage quy định.
- API sunset còn ít ngày nhưng migration chưa qua staging.
- Certificate sẽ hết hạn trước maintenance window kế tiếp.
- Runtime đang dùng version hết security support.
- Vendor maintenance sắp bắt đầu nhưng on-call coverage chưa xác nhận.
- Support contract critical sắp hết hạn.
- Webhook collector ngừng nhận vendor notice.
- Vendor API phát deprecation warning tăng sau release.

Alert cần chỉ rõ vendor/product, affected service, deadline, owner và runbook. Không tạo page cho mọi release note; dùng severity và business impact để định tuyến.

### 14.3. Dashboard và báo cáo

Dashboard lifecycle có thể hiển thị:

- Số notice theo priority/status/owner.
- Notice quá hạn hoặc sắp đến deadline.
- EOL/EOS trong 30/60/90/180 ngày theo policy.
- Service phụ thuộc vào vendor critical.
- Maintenance calendar và xung đột change.
- Migration progress và test status.
- Open vendor case, response time và escalation.
- Support entitlement/contract renewal.
- Exception và residual risk đang hiệu lực.

## 15. Xử lý vendor incident và maintenance kéo dài

Khi vendor đang gặp incident, tổ chức cần quản lý dependency như một phần của incident response nội bộ.

### 15.1. Triage vendor incident

- Xác minh vendor status qua nguồn chính thức và support case.
- Xác định service/region/tenant/component bị ảnh hưởng.
- Kiểm tra symptom trong telemetry nội bộ.
- Đánh giá user impact, SLI/SLO và backlog.
- Kích hoạt fallback/degraded mode đã được phê duyệt nếu phù hợp.
- Ghi vendor case ID, update time và next check.
- Thông báo stakeholder theo incident cadence.

### 15.2. Vendor không có ETA hoặc thông tin mâu thuẫn

Không dựa vào một ETA không chắc chắn để trì hoãn phương án nội bộ. Ghi rõ unknown, cập nhật theo status page/support case, đánh giá fallback và đặt thời điểm review tiếp. Nếu vendor nói “resolved” nhưng telemetry nội bộ vẫn lỗi, giữ incident nội bộ mở và cung cấp evidence cho vendor.

### 15.3. Maintenance kéo dài

Khi window kéo dài:

- Xác nhận thời gian mới và phạm vi thay đổi.
- Kiểm tra redundancy và capacity dự phòng.
- Đánh giá queue/backlog, data lag và scheduled job.
- Xem xét chuyển degraded mode hoặc failover theo playbook.
- Cập nhật support/customer communication.
- Đặt next review time và owner.
- Sau khi hoàn tất, xác minh recovery theo service criteria.

### 15.4. Đóng vendor incident

Chỉ đóng dependency incident khi vendor status và service behavior đã được kiểm tra. Ghi actual duration, impact, workaround, data reconciliation, support case result và follow-up. Vendor đóng ticket không tự động đóng incident nội bộ.

## 16. Mẫu hồ sơ theo dõi vendor

### 16.1. Vendor inventory record

```yaml
vendor_dependency:
  vendor: example-cloud-provider
  product: managed-database
  service: order-platform
  environment: production
  regions: [region-a, region-b]
  integration:
    type: managed_database
    engine_version: "major.minor"
    endpoint_reference: secret-manager-or-service-catalog-reference
  criticality: critical
  owners:
    service: order-service-owner
    technical: data-platform-team
    vendor_relationship: platform-vendor-owner
  support:
    tier: production-24x7
    portal_reference: vendor-support-portal
    escalation_reference: internal-vendor-escalation-runbook
  notice_sources:
    - vendor_notification_portal
    - registered_email_group
    - status_page
  lifecycle:
    support_status: supported
    end_of_security_support: "2027-06-30"
  recovery:
    backup_policy_reference: database-backup-policy
    failover_runbook: runbooks/order-db-failover
```

Đây là mẫu minh họa. Không ghi endpoint bí mật, credential hoặc account identifier nhạy cảm; dùng reference nội bộ phù hợp.

### 16.2. Vendor notice record

```yaml
vendor_notice:
  notice_id: VND-2026-1042
  vendor: example-saas
  product: reporting-api
  notice_type: api_deprecation
  source: authenticated_vendor_portal
  received_at: "2026-12-01T09:00:00Z"
  effective_at: "2027-03-31T00:00:00Z"
  affected_versions: [v1]
  target_version: v2
  affected_services:
    - finance-reporting
  owner: reporting-integration-owner
  priority: high
  applicability: confirmed
  decision: migrate
  target_completion: "2027-02-15"
  change_reference: CHG-VENDOR-204
  test_status: planned
  vendor_case: CASE-88314
  residual_risk: none_identified
  status: in_progress
```

Đây là ví dụ cấu trúc. Thời gian, priority, status và affected version phải lấy từ notice thật và policy nội bộ.

### 16.3. Maintenance readiness checklist record

```yaml
vendor_maintenance:
  notice_id: VND-MAINT-2026-55
  product: managed-cache
  region: region-a
  window:
    start: "2026-12-12T02:00:00Z"
    end: "2026-12-12T03:00:00Z"
  affected_service: catalog-api
  readiness:
    owner_confirmed: true
    redundancy_checked: true
    failover_test_reference: DR-EX-091
    queue_and_job_reviewed: true
    monitoring_dashboard: dashboards/catalog-dependency
    oncall_coverage: confirmed
    stakeholder_notice: sent
  execution:
    actual_start: null
    actual_end: null
    impact_observed: pending
  closure:
    smoke_test: pending
    data_validation: pending
    owner_signoff: pending
```

Đây là mẫu minh họa. Không dùng các giá trị boolean mẫu để kết luận readiness; cần liên kết evidence thực tế cho từng mục.

## 17. Ví dụ xuyên suốt: SaaS API v1 bị sunset

Giả sử một nhà cung cấp SaaS thông báo API v1 sẽ ngừng nhận request sau một ngày cụ thể. Một service nội bộ vẫn dùng SDK cũ và gọi API v1 từ production.

### 17.1. Intake và applicability

Vendor relationship owner xác minh notice trên portal đã đăng ký, ghi notice ID và effective date. Integration owner đối chiếu dependency inventory, source code, runtime telemetry và tenant để xác nhận production có request v1.

### 17.2. Impact analysis

Nhóm xác định service nào gọi API, luồng dữ liệu nào bị ảnh hưởng, request volume, auth scope và downstream consumer. Kiểm tra v2 có thay đổi schema, pagination, error handling, rate limit hoặc webhook behavior không.

### 17.3. Migration plan

- Nâng SDK và adapter trong branch riêng.
- Viết contract test cho request/response v2.
- Dùng sandbox tenant để kiểm tra behavior.
- Kiểm tra rate-limit và retry semantics.
- Canary một nhóm request/tenant nếu vendor cho phép.
- Chuẩn bị forward-fix và cách tắt client v1 trước sunset.
- Thông báo support/business về thay đổi dữ liệu hoặc behavior.

### 17.4. Rollout và closure

Nhóm mở rộng migration theo wave, theo dõi error/latency/quota và kiểm tra kết quả nghiệp vụ. Runtime telemetry xác nhận không còn request v1. Inventory, runbook và contract test được cập nhật. Notice chỉ đóng khi evidence cho thấy production đã chuyển hoàn tất hoặc ngoại lệ có approval và expiry.

## 18. Bằng chứng cần có trong hồ sơ ORR

| Nhóm | Bằng chứng | Reviewer cần xác minh |
|---|---|---|
| Vendor inventory | Danh sách vendor/product, service, version, owner và criticality. | Dependency production được nhận diện và có owner. |
| Notice subscription | Portal/email/feed subscription và kiểm tra collector. | Tổ chức có thể nhận thông báo đáng tin cậy. |
| Notice register | Notice ID, source, date, affected scope, priority và status. | Notice được triage và truy vết. |
| Lifecycle register | Support/EOL/EOS/deprecation date và migration target. | Thành phần còn hỗ trợ hoặc có kế hoạch hợp lệ. |
| Maintenance calendar | Window, timezone, affected service và on-call. | Maintenance được phối hợp với change/operations. |
| Compatibility | Release notes, support matrix, contract/API tests. | Version change được đánh giá đầy đủ. |
| Migration/change | Plan, approval, rollout, rollback/forward-fix. | Thay đổi có kiểm soát và recovery option. |
| Vendor support | Contract entitlement, case ID và escalation contacts. | Có đường hỗ trợ đúng mức criticality. |
| Security/trust | Advisory, certificate/key/protocol assessment. | Thay đổi trust và security được kiểm soát. |
| Monitoring | Dashboard, deprecation signal, deadline alert và status source. | Có thể phát hiện rủi ro sớm. |
| Verification | Version/runtime telemetry, smoke test, SLI/SLO và data check. | Production thực sự đã chuyển hoặc maintenance hoàn tất. |
| Exceptions | Risk assessment, compensating control, approver và expiry. | Residual risk được chấp nhận đúng thẩm quyền. |

Evidence cần ghi nguồn, timestamp/timezone, vendor/product, tenant/region scope, version, owner, reviewer và giới hạn. Không đính kèm secret, token hoặc dữ liệu khách hàng không được phép chia sẻ với vendor.

## 19. Điều kiện nghiệm thu cho vendor lifecycle monitoring

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| VND-INV-01 | Vendor/product/integration production được kiểm kê và liên kết service/owner. | Inventory và dependency map. |
| VND-SRC-02 | Nguồn notice chính thức được đăng ký và kiểm tra hoạt động. | Portal subscription, distribution list và collector test. |
| VND-AUTH-03 | Notice được xác minh authenticity và applicability. | Source/notice reference, tenant/version/region mapping. |
| VND-TRI-04 | Notice có priority, owner, deadline và decision. | Notice register và triage record. |
| VND-MAINT-05 | Maintenance window có impact, on-call, monitoring và post-check. | Maintenance plan và execution evidence. |
| VND-LIFE-06 | EOL/EOS/deprecation được theo dõi với migration buffer. | Lifecycle register và roadmap. |
| VND-VER-07 | Version/API change có compatibility assessment và test. | Release notes, support matrix, contract/integration test. |
| VND-CHG-08 | Migration được phê duyệt, rollout theo wave và có recovery plan. | Change record, canary metrics và rollback/forward-fix plan. |
| VND-SUP-09 | Support entitlement và vendor escalation path phù hợp. | Contract/support record và case exercise. |
| VND-SEC-10 | Security, certificate, key và protocol notice được xử lý theo policy. | Security assessment và verification. |
| VND-OBS-11 | Deadline, deprecation signal, status và open case được giám sát. | Dashboard, alert test và owner routing. |
| VND-ORR-12 | Evidence, exception và residual risk có reviewer/owner. | ORR evidence register và sign-off. |

Ngưỡng triage, migration buffer và response target phải theo criticality, contract, threat model và policy tổ chức. Không dùng ngày hoặc priority trong ví dụ làm SLA chung. Chỉ đánh dấu đạt khi evidence liên kết đúng tenant, region, version và workload production.

## 20. Những lỗi thường gặp

**Chỉ theo dõi email cá nhân.** Người nghỉ việc hoặc đổi vai trò khiến notice bị bỏ sót. Dùng distribution list/portal subscription do tổ chức quản lý và có backup.

**Không xác minh notice có áp dụng.** Một notice có thể chỉ dành cho region hoặc edition khác. Đối chiếu tenant, version, feature và support tier.

**Đọc status page nhưng không đối chiếu telemetry nội bộ.** Vendor có thể báo resolved trong khi integration vẫn lỗi. Xác minh service behavior.

**Bắt đầu migration sát ngày sunset.** Không còn thời gian test và xử lý compatibility. Đặt buffer và milestone nội bộ sớm hơn deadline.

**Tin version number bảo đảm compatibility.** Vendor có thể có semantics riêng. Đọc release notes, support matrix và test contract.

**Nâng SDK nhưng không kiểm tra API behavior.** Compile pass nhưng runtime có thể lỗi schema, retry hoặc auth. Test integration và business journey.

**Cho rằng vendor maintenance không ảnh hưởng vì có redundancy.** Failover có thể chưa được thử hoặc capacity không đủ. Kiểm tra readiness và rehearsal.

**Không theo dõi certificate/key change.** Client, webhook hoặc partner có thể mất trust. Kiểm tra toàn bộ consumer và trust store.

**Không biết support entitlement.** Incident critical mở case sai kênh hoặc không có escalation ngoài giờ. Review contract và case procedure.

**Đóng notice bằng lời xác nhận.** Không có bằng chứng production đã chuyển. Kiểm tra runtime version, telemetry và test result.

**Gia hạn exception tự động.** Component EOL tiếp tục tồn tại mà không review residual risk. Yêu cầu approval và expiry mới.

**Không cập nhật inventory/runbook sau migration.** Lần notice sau vẫn triage theo version/endpoint cũ. Cập nhật ngay khi change hoàn tất.

## 21. Checklist trước ORR

- [ ] Vendor inventory bao gồm product, tenant, region, version, criticality và owner.
- [ ] Dependency map liên kết vendor với service, data flow và critical journey.
- [ ] Notice source chính thức được đăng ký; distribution list có backup.
- [ ] Collector/feed/webhook được kiểm tra và có alert khi ingest thất bại.
- [ ] Quy trình xác minh authenticity và applicability đã được mô tả.
- [ ] Notice register có ID, source, received/effective date, owner, priority và deadline.
- [ ] Maintenance window được chuẩn hóa timezone và đưa vào change calendar.
- [ ] On-call, failover, monitoring và post-maintenance validation đã được chuẩn bị.
- [ ] EOL/EOS/deprecation có lifecycle register và migration buffer.
- [ ] Version/API change có release-note review, support matrix và contract test.
- [ ] Migration plan có approval, staged rollout và recovery strategy.
- [ ] Certificate, key, TLS, endpoint và authentication change được theo dõi.
- [ ] Support entitlement, portal, case priority và vendor escalation path đã được xác minh.
- [ ] Vendor non-response có internal escalation và fallback decision.
- [ ] Dashboard/alert theo dõi notice deadline, deprecation, certificate và support expiry.
- [ ] Exception có risk owner, compensating control, approval và expiry.
- [ ] Sau maintenance/migration đã xác minh runtime version, user journey, SLI/SLO và data.
- [ ] Inventory, runbook, support contact và lifecycle register đã được cập nhật.
- [ ] ORR evidence có nguồn, timestamp, scope, owner và reviewer.

Theo dõi thông báo nhà cung cấp là một quy trình vận hành liên tục: nhận đúng nguồn, xác minh đúng phạm vi, đánh giá impact, giao owner, lập kế hoạch trước deadline, kiểm thử thay đổi và xác nhận trạng thái production sau khi thực hiện. Khi inventory, notice register, lifecycle calendar, support entitlement và evidence được duy trì, nhóm có thể xử lý maintenance, deprecation và version change trước khi chúng trở thành sự cố, đồng thời chứng minh rõ mức độ sẵn sàng của các dependency bên ngoài trong ORR.
