# Reduce trust boundary crossings: giảm các điểm chuyển miền tin cậy không cần thiết

Trust boundary là ranh giới giữa hai miền có mức tin cậy, quyền quản trị, danh tính, chính sách hoặc trách nhiệm bảo vệ khác nhau. Khi dữ liệu, request, credential hoặc quyền đi qua ranh giới đó, hệ thống phải xác minh lại ai đang gửi, thành phần nhận có được phép xử lý hay không, dữ liệu có toàn vẹn không và ngữ cảnh có được giữ đúng không. Mỗi lần crossing có thể tạo thêm một điểm cần xác thực, authorization, kiểm tra schema, mã hóa, logging và xử lý lỗi.

Reduce trust boundary crossings là quá trình loại bỏ các lần chuyển miền không cần thiết, gom các luồng tương đồng vào một đường được kiểm soát, giảm dữ liệu và quyền đi qua mỗi crossing, đồng thời giữ lại các ranh giới cần thiết để cô lập tài sản có mức nhạy cảm khác nhau. Mục tiêu không phải làm mọi thành phần cùng tin cậy nhau. Mục tiêu là giảm các lần chuyển giao không có giá trị nghiệp vụ, làm rõ các crossing còn lại và bảo đảm mỗi crossing có identity, policy, data contract và owner cụ thể.

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, cần lập bản đồ trust zone và crossing theo source, destination, principal, data classification, protocol, purpose và control. Từ đó xác định các đường vòng, API chồng chéo, dữ liệu bị sao chép nhiều lần, service dùng credential quá rộng và các tích hợp không cần thiết. Kiến trúc sau khi giảm crossing cần có ít đường truy cập hơn, ít dữ liệu lan truyền hơn và dễ xác minh hơn.

## 1. Trust boundary crossing là gì?

Trust boundary crossing xảy ra khi một request, dữ liệu, credential hoặc quyền đi từ miền này sang miền khác có chính sách hoặc mức tin cậy khác nhau. Ranh giới có thể nằm giữa:

- Browser/mobile client và backend.
- Internet và private network.
- API gateway và application service.
- Service của team A và service của team B.
- Workload runtime và cloud control plane.
- Namespace hoặc cluster khác nhau.
- Tenant hoặc customer khác nhau.
- Tổ chức nội bộ và third-party provider.
- Production và development/staging.
- Data plane và management/control plane.
- Build pipeline và production deployment.

Một crossing không nhất thiết là một packet đi qua firewall. Nó có thể là một service gửi dữ liệu cho service khác, một workload assume role, một event được publish sang broker, một file được export hoặc một admin dùng credential để thao tác trên hệ thống khác.

### 1.1. Crossing và trust zone

- **Trust zone:** miền có policy, identity, owner và mức bảo vệ tương đối nhất quán.
- **Trust boundary:** ranh giới giữa hai zone hoặc hai miền trách nhiệm.
- **Crossing:** một lần dữ liệu, request, identity hoặc quyền đi qua boundary.
- **Trust relationship:** quy tắc cho phép một principal hoặc zone tin một principal/zone khác.
- **Control point:** nơi xác thực, authorization, validation, encryption, inspection hoặc audit được thực hiện.

Một hệ thống có thể có nhiều zone trong cùng một VPC hoặc cluster. Ngược lại, hai service ở hai cloud account khác nhau có thể được kết nối bằng một trust relationship rất hẹp. Không dùng network location làm bằng chứng duy nhất về trust.

## 2. Vì sao cần giảm crossing?

Mỗi crossing có thể tạo thêm:

- Một identity cần xác minh.
- Một authorization decision cần thực hiện.
- Một data contract và schema cần duy trì.
- Một bản sao dữ liệu cần bảo vệ.
- Một credential hoặc token cần quản lý.
- Một network route và firewall rule cần review.
- Một điểm log, retry, queue và cache.
- Một dependency có thể lỗi hoặc bị compromise.
- Một nơi cần kiểm tra tenant, purpose và data classification.

Nếu một luồng nghiệp vụ đi qua nhiều service không cần thiết, dữ liệu có thể được copy, transform hoặc log nhiều lần. Một service trung gian có thể trở thành confused deputy khi dùng quyền của chính nó để thực hiện yêu cầu của caller mà không giữ ngữ cảnh ban đầu.

Giảm crossing hợp lý giúp:

- Thu hẹp attack surface và số đường lateral movement.
- Giảm nơi phải cấp credential hoặc quyền truy cập.
- Giảm dữ liệu nhạy cảm được truyền và lưu trữ.
- Đơn giản hóa audit, incident response và ownership.
- Giảm lỗi cấu hình giữa gateway, proxy, service và data store.
- Tăng khả năng xác minh end-to-end.

Tuy nhiên, gộp mọi thành phần vào một trust zone lớn có thể làm tăng blast radius. Giảm crossing không có nghĩa xóa segmentation hoặc cho mọi service dùng chung credential.

## 3. Phân biệt crossing cần thiết và crossing dư thừa

Một crossing có thể cần thiết để thực thi separation of duties, bảo vệ dữ liệu nhạy cảm, cô lập tenant, kiểm soát third-party hoặc tách control plane khỏi data plane.

| Loại crossing | Lý do thường gặp | Hướng xử lý |
|---|---|---|
| Client → API | Người dùng yêu cầu nghiệp vụ | Giữ; chuẩn hóa entry point và authorization |
| API → service nghiệp vụ | Chia bounded context hoặc ownership | Giữ nếu có trách nhiệm riêng; giảm call không cần |
| Service → database | Đọc/ghi dữ liệu | Giữ; dùng identity riêng và quyền hẹp |
| Service → service trùng chức năng | Kiến trúc phân mảnh hoặc legacy | Hợp nhất hoặc loại bỏ nếu không có lý do |
| Service → third party | Thanh toán, email, analytics hoặc SaaS | Giữ; dùng adapter và data minimization |
| Runtime → management plane | Deploy, secret hoặc vận hành | Giới hạn chặt; tách identity và network |
| Tenant A → Tenant B | Chia sẻ hoặc quản trị liên tenant | Chỉ cho phép theo policy rõ và audit |
| Public → debug/admin | Troubleshooting hoặc cấu hình cũ | Thường loại bỏ hoặc chuyển vào management zone |

Một crossing được xem là dư thừa khi không có use case được owner xác nhận, lặp lại một chức năng đã có ở nơi khác, truyền dữ liệu nhiều hơn cần thiết hoặc tồn tại chỉ vì cấu hình cũ.

## 4. Inventory trust zone và crossing

Trước khi thay đổi kiến trúc, cần lập inventory có thể truy vết.

### 4.1. Trust zone inventory

| Trường | Nội dung |
|---|---|
| Zone ID/name | Định danh miền tin cậy |
| Owner | Team hoặc tổ chức chịu trách nhiệm |
| Assets | Service, host, database, workload, endpoint |
| Environment | Production, staging, development hoặc lab |
| Identity model | User, workload, service account, federation |
| Data classification | Public, internal, confidential, restricted |
| Network scope | VPC, subnet, namespace, cluster, private/public |
| Security policy | Authentication, authorization, encryption, logging |
| Management plane | Ai có thể thay đổi cấu hình hoặc cấp quyền |
| Dependencies | Zone/service mà miền này tin cậy |
| Evidence | Diagram, inventory, policy và owner review |

### 4.2. Crossing inventory

| Trường | Nội dung |
|---|---|
| Crossing ID | ID duy nhất |
| Source zone | Miền gửi |
| Destination zone | Miền nhận |
| Initiator | User, service, workload hoặc operator |
| Identity/token | Principal, issuer, audience, scope hoặc certificate |
| Data | Payload, field, file, event hoặc credential |
| Purpose | Lý do nghiệp vụ |
| Protocol/path | HTTP, gRPC, queue, database, file, webhook hoặc tunnel |
| Frequency | Số lần, schedule hoặc trigger |
| Trust control | Authentication, authorization, validation, encryption |
| Data handling | Transform, cache, log, retention và deletion |
| Owner | Source owner và destination owner |
| Decision | Keep, reduce, consolidate, remove hoặc exception |
| Evidence | Config, traffic, schema, test và audit |

Không ghi token, secret hoặc dữ liệu cá nhân đầy đủ vào inventory. Dùng reference, field path và data classification.

## 5. Mô hình hóa data flow và trust boundary

Sơ đồ data flow cần cho thấy dữ liệu đi từ đâu, qua thành phần nào, được biến đổi ở đâu và crossing nào áp dụng policy.

~~~mermaid
flowchart LR
    Client["Untrusted client"] -->|HTTPS / user identity| Edge["Public API boundary"]
    Edge -->|validated request| App["Application zone"]
    App -->|scoped query| Data["Data zone"]
    App -->|minimal event| Bus["Message zone"]
    Bus --> Worker["Worker zone"]
    Worker -->|approved fields| Partner["Third-party zone"]
    Admin["Admin identity"] -. separate management path .-> Control["Management zone"]
~~~

Sơ đồ chỉ là ví dụ. Với mỗi mũi tên, ghi source/destination, identity, data, purpose và control. Nếu một crossing không có owner hoặc purpose, cần điều tra trước khi quyết định giữ hay loại bỏ.

### 5.1. Crossing không chỉ là network call

Các loại crossing khác:

- Copy dữ liệu từ database sang data warehouse.
- Export CSV hoặc backup sang storage account khác.
- Publish event chứa customer information.
- Gửi email/webhook đến đối tác.
- Gắn secret vào environment của container.
- Token exchange giữa identity provider và service.
- Dùng CI/CD identity để cập nhật production.
- Nhân viên support tải dữ liệu về máy local.

### 5.2. Xác định dữ liệu và quyền đi qua

Với mỗi crossing, xác định:

- Dữ liệu nào được gửi?
- Có field nhạy cảm hoặc credential không?
- Ai là subject và actor?
- Destination có thực sự cần dữ liệu đó không?
- Token/certificate có audience và scope phù hợp không?
- Có transformation hoặc redaction nào?
- Có copy, cache, retry hoặc log payload không?
- Khi quyền bị thu hồi, bản sao ở destination được xử lý thế nào?

## 6. Đánh giá rủi ro của crossing

Không phải crossing nào cũng có mức rủi ro giống nhau. Đánh giá theo:

- **Data sensitivity:** dữ liệu public, internal, confidential hay restricted.
- **Privilege delta:** destination có quyền cao hơn source không?
- **Trust distance:** khác owner, tenant, organization hoặc control plane đến mức nào?
- **Exposure:** public, private, partner hoặc management network.
- **Identity assurance:** user/workload identity có xác thực mạnh không?
- **Authorization precision:** scope theo action/resource/tenant có hẹp không?
- **Data volume:** một request gửi bao nhiêu record/field?
- **Frequency:** crossing diễn ra liên tục hay theo batch?
- **Persistence:** dữ liệu/token được lưu bao lâu?
- **Detection:** có audit/correlation và alert không?
- **Failure behavior:** retry/fallback có mở đường khác không?

Một crossing gửi dữ liệu public đến CDN có thể ít rủi ro hơn crossing cho phép workload quyền thấp gọi management API bằng service identity đặc quyền. Cần đánh giá cả quyền và dữ liệu, không chỉ số lượng hop.

## 7. Nguyên tắc giảm crossing

### 7.1. Loại bỏ crossing không có purpose

- Xóa API hoặc integration không còn consumer.
- Dọn webhook, queue subscription và route cũ.
- Loại bỏ debug/admin listener khỏi public zone.
- Xóa bản sao dữ liệu và pipeline đồng bộ không còn cần.
- Thu hồi trust relationship và credential không còn owner.

### 7.2. Hợp nhất đường truy cập tương đồng

- Dùng một entry point được quản lý cho cùng một loại consumer khi phù hợp.
- Chuẩn hóa API gateway hoặc BFF để tránh client gọi trực tiếp nhiều backend.
- Dùng service adapter cho một third-party provider thay vì nhiều service tự kết nối.
- Hợp nhất schema/event contract trùng lặp.

Không biến gateway thành nơi có quyền truy cập mọi dữ liệu. Gateway cần route và identity context tối thiểu; service đích vẫn kiểm tra authorization.

### 7.3. Giảm dữ liệu và quyền qua crossing

- Chỉ gửi field cần thiết.
- Dùng reference ID thay payload đầy đủ.
- Token exchange/downscope cho audience đích.
- Dùng workload identity riêng cho từng service.
- Giới hạn egress destination và API scope.
- Không chuyển tiếp bearer token đến service không thuộc audience.

### 7.4. Giữ các ranh giới quan trọng

Giữ boundary khi cần:

- Tách tenant/customer.
- Tách production và development.
- Tách public data plane và privileged management plane.
- Tách signing key/secret management khỏi runtime.
- Tách third-party và internal service.
- Tách dữ liệu restricted khỏi analytics/general workload.
- Tách người tạo thay đổi và người phê duyệt.

Giảm số lần crossing nhưng vẫn duy trì policy rõ ràng tại boundary cần thiết.

## 8. Kiến trúc service và bounded context

Một hệ thống microservice có thể tạo nhiều crossing do service nhỏ, call chain dài hoặc shared responsibility không rõ. Cần xem xét:

- Service có bounded context và owner riêng không?
- Call chain có nhiều hop chỉ để chuyển tiếp dữ liệu không?
- Service trung gian có thực hiện business rule hay chỉ proxy?
- Một chức năng có thể được xử lý trong cùng domain mà không phá ownership không?
- Shared database có làm mờ boundary dữ liệu không?
- Service có gọi trực tiếp database của service khác không?

### 8.1. Khi nào nên hợp nhất?

Hợp nhất service hoặc xử lý trong cùng boundary có thể phù hợp khi:

- Hai thành phần luôn được deploy và vận hành cùng nhau.
- Không có yêu cầu isolation hoặc independent scaling rõ ràng.
- Call qua boundary chỉ chuyển tiếp payload không thay đổi.
- Ownership và business responsibility thực tế đã thuộc cùng team/domain.
- Việc hợp nhất không làm tăng quyền hoặc blast radius quá mức.

### 8.2. Khi nào không nên hợp nhất?

Không nên gộp nếu:

- Dữ liệu hoặc chức năng có mức nhạy cảm khác nhau.
- Cần separation of duties hoặc compliance boundary.
- Một service có quyền đặc biệt cần được cô lập.
- Tenant isolation cần boundary riêng.
- Third-party hoặc partner phải được giới hạn.
- Blast radius sau compromise sẽ tăng đáng kể.

Giảm crossing là tối ưu trust path, không phải giảm số service bằng mọi giá.

## 9. API gateway và Backend for Frontend

API gateway/BFF có thể giảm số public crossing bằng cách cung cấp một entry point cho client và gọi backend qua private path.

Lợi ích:

- Client không cần biết nhiều backend endpoint.
- Authentication và protocol handling được chuẩn hóa.
- Có thể giới hạn route, rate và request size.
- Có thể giảm payload và ghép dữ liệu cần thiết.
- Backend có thể không cần public exposure.

Rủi ro nếu thiết kế sai:

- Gateway trở thành confused deputy có quyền quá rộng.
- Gateway tin header identity do client gửi.
- Gateway forward token đến mọi downstream.
- Backend có thể bị gọi trực tiếp bỏ qua gateway.
- Một policy chung không đủ phân biệt resource/tenant.

Kiểm soát:

- Gateway strip header identity không tin cậy.
- Dùng workload identity cho gateway-backend.
- Token audience/scope theo service đích.
- Backend xác minh identity hoặc trusted assertion theo contract.
- Private network và policy chặn direct bypass.
- Authorization theo object/tenant vẫn được thực hiện ở nơi truy cập dữ liệu.

## 10. Service-to-service identity và token propagation

Mỗi crossing giữa service cần identity rõ ràng. Tránh dùng một service credential chung cho nhiều workload.

Kiểm soát:

- Workload identity riêng cho từng service.
- Short-lived token hoặc certificate.
- Audience giới hạn theo service đích.
- Scope chỉ bao gồm action/resource cần thiết.
- Giữ actor gốc và workload thực thi riêng biệt.
- Token exchange/downscoping khi service gọi downstream.
- Không truyền bearer token đến service không liên quan.
- Audit subject, actor, client và destination.

Nếu service A gọi service B thay user, B cần biết request đến từ workload A và user/subject gốc nào. Không để service identity mạnh hơn tự động cấp quyền cho caller mà không kiểm tra policy.

## 11. Network segmentation và private connectivity

Giảm crossing có thể bao gồm thu hẹp đường mạng:

- Đưa backend không cần public vào private subnet/service network.
- Loại bỏ route trực tiếp giữa workload không liên quan.
- Dùng private endpoint cho cloud service.
- Dùng egress gateway/proxy cho third-party traffic.
- Giới hạn ingress/egress theo service identity và destination.
- Tách management network khỏi workload/data network.
- Dùng NetworkPolicy/security group cụ thể thay rule mở rộng.

Private network không đồng nghĩa trusted. Workload nội bộ có thể bị compromise; vẫn cần authentication, authorization và segmentation giữa các service.

## 12. Data minimization và event-driven crossing

Message broker có thể giảm kết nối trực tiếp giữa nhiều service, nhưng event bus cũng là một trust boundary. Một event có thể được nhiều consumer nhận và lưu lại lâu dài.

Kiểm soát:

- Chỉ publish field cần cho consumer.
- Ưu tiên event chứa reference ID thay vì payload đầy đủ.
- Version schema và kiểm tra compatibility.
- ACL theo topic/consumer identity.
- Tách topic theo data classification và tenant khi cần.
- Không đưa secret, token hoặc PII không cần vào event.
- Mã hóa và giới hạn retention.
- Kiểm tra dead-letter queue, retry store và replay.
- Audit producer, consumer và schema version.

Không dùng event bus để broadcast mọi dữ liệu cho mọi service. Publish rộng làm tăng số crossing và số bản sao dữ liệu.

## 13. Third-party và partner integration

Third-party integration thường là crossing giữa hai tổ chức có identity, logging, incident response và retention khác nhau.

Giảm crossing:

- Dùng một adapter/gateway chuyên trách cho mỗi provider hoặc nhóm provider.
- Không cho mọi internal service kết nối Internet trực tiếp.
- Chỉ gửi dữ liệu theo purpose và contract.
- Tách credential theo integration.
- Dùng egress allowlist và private connectivity nếu phù hợp.
- Xác minh webhook signature, issuer, replay protection và event ID.
- Có timeout, retry, circuit breaker và idempotency.
- Review data residency, retention và deletion.
- Có owner và quy trình revoke integration.

Adapter không nên giữ quyền đọc toàn bộ dữ liệu nếu chỉ cần một phần để thực hiện giao dịch.

## 14. Multi-tenant boundary

Trong SaaS, tenant boundary thường là ranh giới quan trọng nhất. Không giảm crossing bằng cách dùng chung một đường truy cập không có tenant context.

Kiểm soát:

- Tenant context lấy từ authenticated identity hoặc trusted claim.
- Destination xác minh tenant/resource ownership.
- Không tin tenant ID do client tự gửi.
- Cache key, queue, event và search index giữ tenant isolation.
- Service identity chỉ được truy cập tenant cần thiết.
- Cross-tenant support có purpose, approval và audit.
- Export và backup có scope/retention rõ.

Một gateway chung có thể phục vụ nhiều tenant nhưng cần giữ authorization theo từng request và không cache response giữa các tenant.

## 15. Data store, cache, backup và analytics

Một crossing không kết thúc khi API trả response. Dữ liệu có thể tiếp tục đi qua:

- Cache và CDN.
- Search index.
- Data warehouse/lake.
- Backup/snapshot.
- Log và telemetry.
- Export file và support bundle.
- Replication và disaster recovery.

Giảm crossing và data duplication:

- Không copy toàn bộ database sang analytics nếu chỉ cần aggregate.
- Pseudonymize hoặc tokenize field nhận dạng.
- Chỉ replicate bảng/field được duyệt.
- Giới hạn identity của backup/analytics job.
- Tách key và storage theo classification.
- Đặt retention và deletion cho bản sao.
- Không cache response đã phân quyền cho user khác.
- Không đưa secret/PII vào log.

## 16. Management plane và control plane

Management plane có thể thay đổi service, identity, network, secret và policy. Không để traffic nghiệp vụ thông thường đi vào cùng đường quản trị nếu không cần.

Kiểm soát:

- Tách admin endpoint và management port khỏi public application route.
- Dùng identity đặc quyền riêng.
- MFA/step-up và just-in-time elevation.
- Private admin network hoặc bastion.
- Approval độc lập cho thay đổi có blast radius lớn.
- Audit thay đổi role, policy, network và logging.
- Không để workload runtime tự thay đổi trust root hoặc security guardrail.

Một control plane có thể cần truy cập nhiều service; quyền của nó phải được giới hạn, giám sát và review riêng.

## 17. CI/CD và deployment boundary

Pipeline kết nối repository, runner, artifact store, secret manager và production. Giảm crossing bằng:

- Runner ephemeral và phân vùng theo mức trust.
- Workload identity ngắn hạn, audience/scope hẹp.
- Artifact provenance/signature.
- Tách build identity khỏi deployment identity.
- Production approval độc lập.
- Không chuyển secret production sang job từ fork/untrusted branch.
- Hạn chế pipeline có thể sửa IAM, cluster role hoặc audit.
- Dùng private deployment path và allowlist target.

Không gộp build và deploy vào một identity có quyền rộng chỉ để giảm số bước. Tách identity có thể tạo thêm một crossing nhưng giảm privilege coupling và blast radius.

## 18. Logging, telemetry và audit

Một crossing cần để lại đủ metadata để điều tra:

- Source/destination zone và service.
- Actor, subject và workload identity.
- Purpose, tenant và resource reference.
- Data classification hoặc field group.
- Decision allow/deny và policy version.
- Request ID, event ID và timestamp.
- Transform/redaction và consumer.

Không log token, secret hoặc payload nhạy cảm nguyên vẹn. Audit log cũng là một data flow; cần bảo vệ nơi lưu, retention và quyền truy cập.

## 19. Failure mode, retry và fallback

Giảm crossing không được làm một service trở thành điểm lỗi không có phương án phục hồi. Ngược lại, fallback có thể mở đường thay thế nếu thiết kế không rõ.

Kiểm tra:

- Timeout và retry có tạo request trùng không?
- Circuit breaker có chuyển sang endpoint khác không?
- Fail-open có bỏ qua authorization hoặc policy không?
- Queue retry/dead-letter có giữ payload nhạy cảm không?
- Cache fallback có trả dữ liệu theo quyền cũ không?
- Service discovery có route đến endpoint legacy không?
- Backup/DR có mở lại port hoặc trust relationship đã loại bỏ không?

Fallback cần cùng security invariant với đường chính. Không giảm crossing bằng cách bỏ kiểm tra khi dependency không khả dụng.

## 20. Đánh giá lợi ích và trade-off

Một thay đổi có thể giảm số crossing nhưng làm tăng coupling, shared privilege hoặc blast radius. Đánh giá:

- Số public entry point giảm bao nhiêu?
- Số service/identity có quyền truy cập dữ liệu giảm hay tăng?
- Dữ liệu được copy ít hơn hay nhiều hơn?
- Có tăng quyền cho gateway hoặc shared service không?
- Boundary quan trọng có bị xóa không?
- Khả năng deploy/scale/incident isolation có thay đổi không?
- Có thêm single point of failure không?
- Có thể audit và revalidate dễ hơn không?

Đánh giá theo attack path và business outcome, không chỉ đếm số service call.

## 21. Quy trình giảm trust boundary crossings

1. **Chốt phạm vi:** ứng dụng, tenant, cloud account, cluster, third-party và data domain.
2. **Lập trust zone inventory:** owner, asset, identity, data và security policy.
3. **Lập crossing inventory:** source, destination, principal, purpose, data và protocol.
4. **Vẽ data flow:** request, event, token, file, cache, backup và management path.
5. **Đánh giá risk:** data sensitivity, privilege delta, exposure, frequency và blast radius.
6. **Phân loại crossing:** keep, reduce, consolidate, remove hoặc exception.
7. **Thiết kế target flow:** giảm call, data, identity và network path không cần.
8. **Kiểm tra trade-off:** không xóa tenant, management, compliance hoặc separation-of-duties boundary cần thiết.
9. **Thực hiện theo change plan:** cập nhật source of truth, credential, route và policy.
10. **Kiểm thử:** positive/negative, tenant isolation, identity, data minimization và failure behavior.
11. **Giám sát:** audit crossing mới, data copy, route và permission change.
12. **Cập nhật inventory:** owner, evidence, residual risk và review date.

## 22. Ví dụ thực tế: giảm crossing trong luồng đặt hàng

Một ứng dụng mobile gọi trực tiếp Profile API, Order API và Billing API. Mỗi API có public route, tự xác minh token và tự truy cập một số field hồ sơ. Order service lại gọi Billing, Billing gọi payment provider; một event chứa thông tin khách hàng được gửi cho nhiều consumer.

### 22.1. Vấn đề

- Client biết và gọi nhiều backend endpoint.
- Public exposure lặp lại ở nhiều service.
- Token user được chuyển tiếp đến downstream không cần thiết.
- Event chứa nhiều field hơn nhu cầu consumer.
- Một số service đọc trực tiếp dữ liệu hồ sơ dùng chung.

### 22.2. Thiết kế giảm crossing

- Mobile client gọi một BFF/API entry point.
- BFF xác minh user session và chỉ gọi service cần thiết.
- Service-to-service dùng workload identity và token audience riêng.
- Order service gọi Billing qua private service path.
- Billing adapter là nơi duy nhất kết nối payment provider.
- Event chỉ chứa order reference và field cần cho consumer.
- Profile data được lấy qua API/projection có authorization, không dùng shared database access.
- Public route của service nội bộ được loại bỏ sau khi xác minh không còn consumer.

### 22.3. Kiểm tra trade-off

BFF trở thành một thành phần quan trọng nên cần availability, rate limit và audit. Nó không được có quyền đọc mọi tenant hoặc forward token tùy ý. Backend vẫn kiểm tra object/tenant policy. Payment adapter cần credential riêng và không nhận toàn bộ profile nếu chỉ cần thông tin thanh toán tối thiểu.

Sau thay đổi, kiểm tra direct backend route bị chặn, token không bị forward sai audience, event payload được giảm, tenant isolation giữ nguyên và các consumer hợp lệ vẫn hoạt động.

## 23. Inventory và baseline

### 23.1. Crossing decision record

| Trường | Nội dung |
|---|---|
| Crossing ID | Định danh |
| Source/destination | Zone, service và owner |
| Purpose | Business reason |
| Identity | Actor, subject, workload và audience |
| Data | Field, classification, volume và retention |
| Protocol | API, event, file, database hoặc network |
| Existing control | Authn, authz, encryption, audit và network |
| Risk | Privilege delta, blast radius và exposure |
| Decision | Keep, reduce, consolidate, remove, exception |
| Change | Owner, change ID, due date và rollback |
| Validation | Test và evidence |

### 23.2. Baseline khuyến nghị

| Miền | Baseline |
|---|---|
| Ownership | Mỗi zone/crossing có owner |
| Purpose | Mỗi crossing có business purpose |
| Data | Chỉ gửi field cần thiết |
| Identity | Workload identity riêng và least privilege |
| Token | Audience/scope đúng destination |
| Network | Private path, egress allowlist và segmentation |
| API | Gateway/BFF khi phù hợp; backend vẫn authorize |
| Events | Topic ACL, schema và payload tối thiểu |
| Third party | Adapter, credential riêng và retention |
| Tenant | Context được xác minh ở destination |
| Management | Tách control plane và admin identity |
| Logging | Metadata đủ điều tra, không log secret |
| Lifecycle | Review khi thêm service, integration hoặc data consumer |

## 24. Checklist kiểm thử

| Trường hợp | Kết quả mong đợi |
|---|---|
| Crossing có owner và purpose | Có record và evidence |
| Crossing không còn consumer | Được loại bỏ hoặc có exception |
| Client gọi nhiều backend | Được review khả năng gom entry point |
| Gateway gọi backend | Identity và audience được giới hạn |
| Service chuyển token user | Chỉ forward khi audience/scope cho phép |
| Event chứa PII | Chỉ field cần thiết được publish |
| Third-party integration | Có adapter, credential riêng và egress scope |
| Tenant A gọi data tenant B | Bị từ chối ở destination |
| Cache dùng chung | Không trả response theo quyền của principal khác |
| Admin route | Không đi qua public business path |
| CI/CD deployment | Build identity tách khỏi deploy privilege |
| Backup/analytics copy | Data minimization và retention được áp dụng |
| Fallback/retry | Không bỏ qua authorization hoặc mở route khác |
| Boundary được hợp nhất | Blast radius và separation-of-duties được review |
| Crossing mới xuất hiện | Có owner, purpose và monitoring |
| Remediation | Positive/negative test và rollback được xác minh |

## 25. Sai lầm thường gặp

- **Coi mọi crossing là xấu:** một số boundary cần thiết để cô lập tenant, data và management plane.
- **Gộp mọi service vào một trust zone:** làm tăng blast radius và shared privilege.
- **Thêm gateway nhưng giữ bypass route:** crossing công khai vẫn còn.
- **Gateway có quyền quá rộng:** tạo confused deputy.
- **Forward cùng một bearer token đến mọi service:** audience và scope không còn chính xác.
- **Dùng chung database để giảm API call:** phá ownership và làm rộng quyền dữ liệu.
- **Broadcast event đầy đủ:** tăng bản sao và consumer không cần thiết.
- **Coi private network là trusted:** workload nội bộ vẫn cần identity và authorization.
- **Không kiểm tra cache/backup/log:** dữ liệu vẫn đi qua các crossing phụ.
- **Xóa boundary admin:** làm lẫn management và business traffic.
- **Không đánh giá fallback:** đường dự phòng có thể bỏ qua policy.
- **Chỉ đếm số hop:** bỏ qua privilege delta, data sensitivity và blast radius.
- **Không cập nhật inventory:** crossing cũ và mới không được theo dõi.

## 26. Tự kiểm tra

1. Trust zone, trust boundary và crossing khác nhau như thế nào?
2. Vì sao giảm crossing có thể giảm attack surface?
3. Khi nào cần giữ boundary để bảo vệ tenant hoặc management plane?
4. Crossing inventory cần ghi những trường nào?
5. Vì sao một gateway có thể trở thành confused deputy?
6. Token audience và workload identity giúp giới hạn service-to-service crossing ra sao?
7. Event bus giảm coupling nhưng có thể tạo data exposure nào?
8. Vì sao shared database có thể làm mờ trust boundary?
9. Cần kiểm tra những bản sao dữ liệu nào ngoài API response?
10. Làm thế nào giảm public entry point mà vẫn giữ backend authorization?
11. Fallback/retry có thể mở đường bypass nào?
12. Sau khi hợp nhất crossing, cần kiểm tra blast radius và tenant isolation ra sao?

Khi trả lời được các câu hỏi này, bạn có thể lập bản đồ trust zone và crossing, xác định đường chuyển giao dư thừa, giảm dữ liệu và quyền đi qua từng boundary, hợp nhất entry point khi phù hợp và giữ lại các ranh giới cần thiết. Một kiến trúc tốt có ít crossing không cần thiết, mỗi crossing còn lại có purpose và owner rõ, đồng thời có identity, policy, data contract và evidence để kiểm soát.
