# Xác định chủ sở hữu sản phẩm, khả năng và tích hợp

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) được xây dựng như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi nền tảng phát triển, số lượng capability, API, template, workflow và tích hợp tăng lên. Nếu không xác định owner cho từng sản phẩm, khả năng và tích hợp, tổ chức sẽ khó biết ai chịu trách nhiệm về kết quả, ai quyết định thay đổi, ai xử lý sự cố và ai duy trì contract với consumer.

Ownership trong IDP không chỉ là tên một team xuất hiện trong tài liệu. Một owner cần có phạm vi trách nhiệm rõ, quyền quyết định tương ứng, năng lực vận hành, thời gian dành cho công việc và nghĩa vụ duy trì vòng đời. Một capability có thể do nhiều nhóm cùng xây dựng nhưng phải có một owner chịu trách nhiệm cuối cùng về kết quả của capability. Tương tự, một tích hợp với Git provider hoặc cloud API cần một owner duy trì contract, credential, quota, lỗi và thay đổi từ phía nhà cung cấp.

Bài này tập trung vào cách xác định chủ sở hữu ở ba lớp có liên quan: sản phẩm IDP, từng capability mà developer sử dụng và từng integration kết nối IDP với hệ thống khác. Mô hình ownership này bổ sung cho việc phân định trách nhiệm giữa platform team, infrastructure team và application team: nó chỉ rõ ai sở hữu một sản phẩm hoặc năng lực cụ thể, ai quản lý dependency và cách chuyển giao khi tổ chức thay đổi.

## 1. Phân biệt product ownership, capability ownership và integration ownership

Ba loại ownership trả lời ba câu hỏi khác nhau:

- **Product ownership:** Ai chịu trách nhiệm về mục tiêu, giá trị, trải nghiệm, roadmap và kết quả tổng thể của IDP?
- **Capability ownership:** Ai chịu trách nhiệm về một năng lực cụ thể mà developer hoặc platform operator sử dụng?
- **Integration ownership:** Ai chịu trách nhiệm về kết nối, contract và vận hành khi capability phụ thuộc vào hệ thống khác?

Ví dụ, IDP là sản phẩm nội bộ. Product owner chịu trách nhiệm ưu tiên các vấn đề developer cần giải quyết và đo hiệu quả sản phẩm. Capability owner của self-service environment provisioning chịu trách nhiệm về hành trình yêu cầu, policy, workflow, trạng thái operation và chất lượng provisioning. Integration owner của cloud provider adapter chịu trách nhiệm về API contract, credential, quota, retry behavior và thay đổi từ provider.

Một người có thể giữ nhiều vai trò trong tổ chức nhỏ, nhưng phạm vi và nghĩa vụ vẫn phải được phân biệt. Không nên giả định product owner tự động sở hữu mọi integration hoặc người viết adapter tự động chịu trách nhiệm về trải nghiệm của toàn bộ capability.

| Ownership | Đối tượng | Kết quả phải chịu trách nhiệm |
|---|---|---|
| Product owner | IDP như sản phẩm | Giá trị, adoption, roadmap, developer experience và product outcomes |
| Capability owner | Một năng lực như catalog hoặc deployment | Contract, usability, reliability, policy, support và lifecycle của capability |
| Integration owner | Một kết nối như Git, cloud, registry hoặc identity | Connectivity, credentials, provider contract, quota, failure handling và compatibility |
| Technical owner | Implementation hoặc component kỹ thuật | Thiết kế, chất lượng code, vận hành kỹ thuật và thay đổi |
| Service owner | Service cụ thể trong catalog | SLO, dữ liệu, dependency, runbook và kết quả của service |
| Control owner | Một control/policy | Mục tiêu kiểm soát, assertion, evidence và remediation rule |

## 2. Xác định IDP như một sản phẩm có product owner

IDP nên có một product owner được chỉ định rõ. Vai trò này chịu trách nhiệm về kết quả sản phẩm và sự cân bằng giữa nhu cầu developer, mục tiêu tổ chức, chi phí và khả năng vận hành.

Product owner cần:

- Xác định nhóm người dùng và developer journeys trọng tâm.
- Duy trì product vision và roadmap.
- Ưu tiên vấn đề dựa trên evidence, không chỉ theo yêu cầu lớn tiếng nhất.
- Định nghĩa outcome và chỉ số thành công.
- Cân bằng đầu tư vào capability mới, reliability, security và usability.
- Phối hợp với các owner của capability và integration.
- Quản lý phạm vi sản phẩm, support model và thông tin phát hành.
- Thu thập phản hồi và quyết định thứ tự cải tiến.

Product owner không nhất thiết là người quản lý trực tiếp mọi kỹ sư xây dựng IDP. Đây là quyền sở hữu sản phẩm: quyết định vấn đề nào cần giải quyết, giá trị nào cần tạo ra và cách đánh giá kết quả. Engineering lead hoặc technical lead chịu trách nhiệm về thiết kế và chất lượng triển khai trong phạm vi mục tiêu đã thống nhất.

### Product outcome cần đo được

Product owner nên mô tả IDP thành các outcome có thể kiểm tra:

- Developer tạo được service mới mà không cần ticket thủ công.
- Thời gian từ tạo repository tới deployment đầu tiên giảm.
- Developer tìm được template và capability phù hợp.
- Tỷ lệ self-service operation hoàn tất tăng.
- Số bước thủ công hoặc lần handoff giảm.
- Platform SLO và độ tin cậy của golden path đạt mục tiêu.
- Developer hiểu được trạng thái, chi phí và owner của resource.
- Các policy bắt buộc được áp dụng nhất quán.

Số lượng API hoặc template được phát hành là output; nó không tự chứng minh sản phẩm tạo ra giá trị. Product owner cần liên kết roadmap với developer outcome và adoption.

## 3. Xây dựng product boundary và product scope

Product boundary mô tả điều gì thuộc IDP và điều gì được tiêu thụ từ hệ thống khác. Ranh giới rõ giúp tránh việc IDP trở thành nơi chịu trách nhiệm cho mọi công cụ kỹ thuật trong tổ chức.

Một product boundary có thể gồm:

- Portal, catalog, API và CLI do IDP cung cấp.
- Template, golden paths và capability packages.
- Self-service workflows và operation lifecycle.
- Policy integration, approval và audit.
- Developer-facing documentation và support experience.
- Tích hợp với cloud, SCM, CI/CD, registry, identity và observability.

Một số hệ thống vẫn có owner riêng bên ngoài IDP:

- Cloud provider và cloud landing zone.
- Source control platform.
- CI/CD execution service.
- Container registry.
- Secret manager và identity provider.
- Kubernetes control plane.
- Observability backend.
- Billing và FinOps data platform.

IDP sở hữu trải nghiệm và contract mà developer dùng để tiếp cận các hệ thống này. Owner của hệ thống nền tảng vẫn chịu trách nhiệm về dịch vụ gốc theo contract đã thống nhất. Nếu IDP cung cấp adapter hoặc workflow, cần chỉ rõ ownership của adapter khác với ownership của provider.

## 4. Capability là đơn vị ownership có thể quản lý

Capability là một năng lực có thể nhận diện, sử dụng và đánh giá độc lập. Trong IDP, ví dụ capability gồm:

- Service catalog và service registration.
- Project bootstrap và template generation.
- Repository creation.
- Environment provisioning.
- Build và deployment orchestration.
- Secrets và certificate lifecycle.
- Observability onboarding.
- Access request và policy enforcement.
- Cost estimation và resource lifecycle.
- Compliance evidence collection.

Mỗi capability cần một owner duy nhất chịu trách nhiệm cuối cùng về kết quả. Một capability có thể gồm nhiều component và được triển khai bởi nhiều team, nhưng consumer cần biết ai là đầu mối chịu trách nhiệm về contract, roadmap và support.

Một capability nên có:

- Tên và mô tả hướng tới người dùng.
- Nhóm người dùng và use cases.
- Owner và technical contact.
- API/UI/CLI contract.
- Input, output và state transitions.
- Dependency và integration.
- SLO, quota và support boundary.
- Policy, security classification và audit.
- Version, compatibility và lifecycle.
- Documentation, runbook và escalation.

Nếu một tính năng không có owner, nó dễ trở thành “orphan capability”: vẫn được sử dụng nhưng không có ai cập nhật dependency, xử lý lỗi hoặc quyết định khi cần thay đổi.

## 5. Capability owner chịu trách nhiệm điều gì?

Capability owner chịu trách nhiệm về toàn bộ năng lực từ góc nhìn consumer, bao gồm contract, vận hành và tiến hóa. Vai trò này không có nghĩa owner phải tự viết mọi dòng code hoặc trực tiếp xử lý mọi incident.

Nghĩa vụ thường gồm:

1. Xác định mục tiêu và phạm vi capability.
2. Duy trì consumer contract và tài liệu.
3. Quản lý backlog và roadmap của capability.
4. Xác định dependency và integration owner.
5. Định nghĩa SLI/SLO và support expectations.
6. Đảm bảo policy, authorization và audit được tích hợp.
7. Theo dõi usage, error, latency và developer feedback.
8. Quản lý versioning, deprecation và migration.
9. Điều phối incident liên quan capability.
10. Duy trì runbook, onboarding và handover.

Ví dụ, capability owner của service catalog chịu trách nhiệm về cách service được đăng ký, tìm kiếm, cập nhật owner, biểu diễn dependency và công bố metadata. Họ phối hợp với database owner về storage, identity owner về access và các application team về dữ liệu service. Họ không mặc nhiên sở hữu mọi service được ghi trong catalog.

## 6. Xác định integration owner cho từng dependency

Integration owner chịu trách nhiệm về một kết nối cụ thể giữa IDP capability và hệ thống khác. Tích hợp có thể là adapter, API client, webhook consumer, event subscription, plugin, controller hoặc workflow connector.

Ví dụ integration:

- Git provider integration để tạo repository và cấu hình branch protection.
- Cloud provider integration để provision resource.
- Identity integration để xác thực user và workload.
- Secret manager integration để đọc hoặc rotate secret.
- Container registry integration để tra cứu image và digest.
- CI/CD integration để khởi chạy pipeline và nhận trạng thái.
- Observability integration để đăng ký dashboard, alert và telemetry.
- Billing integration để lấy usage và rate card.

Integration owner cần duy trì:

- Provider API contract và version.
- Authentication, authorization và credential lifecycle.
- Network connectivity và endpoint configuration.
- Rate limit, quota và concurrency behavior.
- Timeout, retry, idempotency và circuit breaker.
- Error mapping và operation reconciliation.
- Webhook/event schema và delivery semantics.
- Compatibility, deprecation và provider change notices.
- Monitoring, alert, runbook và incident escalation.
- Security review và data handling.

Một integration có thể được dùng bởi nhiều capability. Khi đó, integration owner quản lý phần connector dùng chung; capability owner vẫn chịu trách nhiệm về cách capability sử dụng connector và trải nghiệm consumer.

## 7. Phân biệt integration owner và provider owner

Integration owner không nhất thiết sở hữu hệ thống được tích hợp. Ví dụ, platform team có thể sở hữu Git provider adapter, còn một nhóm Developer Tools sở hữu source control service.

| Đối tượng | Owner | Trách nhiệm |
|---|---|---|
| Git provider service | Source control/platform tools owner | Availability, account, upgrade, provider administration |
| IDP Git adapter | Integration owner | API client, mapping, credentials, retry, compatibility |
| Repository creation capability | Capability owner | Developer journey, policy, workflow và outcome |
| Repository | Application/service owner | Source code, access và lifecycle của repository |

Cần ghi rõ các ranh giới này trong service catalog và support model. Khi repository creation thất bại, integration owner điều tra adapter/provider response; capability owner điều phối trải nghiệm và workflow; provider owner xử lý outage của source control service nếu nguyên nhân thuộc hệ thống gốc.

## 8. Xác định một owner cuối cùng và các contributor

Nhiều nhóm có thể đóng góp vào một capability hoặc integration, nhưng trách nhiệm cuối cùng cần rõ. Mỗi ownership record nên chỉ ra:

- **Accountable owner:** người hoặc vai trò chịu trách nhiệm cuối cùng.
- **Owning team:** nhóm duy trì năng lực.
- **Technical lead:** đầu mối kỹ thuật.
- **Operations contact:** nhóm trực hoặc xử lý vận hành.
- **Contributors:** các nhóm cung cấp component hoặc chuyên môn.
- **Escalation contact:** nơi chuyển cấp khi không giải quyết được.

Không nên chỉ ghi một mailing list hoặc tên team chung nếu không có người/role chịu trách nhiệm nhận việc. Cũng không nên gán owner cho một cá nhân mà không có team kế nhiệm, vì ownership có thể mất khi người đó nghỉ hoặc chuyển vị trí.

Một mô hình bền vững gắn trách nhiệm với role và team, đồng thời lưu contact hiện hành. Cá nhân có thể được ghi là primary contact hoặc backup, nhưng ownership không nên phụ thuộc vào một cá nhân duy nhất.

## 9. Decision rights của product, capability và integration owner

Ownership cần đi kèm quyền quyết định. Nếu owner chịu trách nhiệm nhưng không thể quyết định ưu tiên, contract hoặc release, họ không thể bảo đảm kết quả.

Ví dụ quyền quyết định:

| Quyết định | Product owner | Capability owner | Integration owner |
|---|---|---|---|
| Product vision và roadmap tổng thể | A | C | C |
| Ưu tiên backlog của capability | C | A/R | C |
| Capability contract và UX | C | A/R | C |
| Provider adapter implementation | I | C | A/R |
| Provider API version migration | I | C | A/R |
| Capability SLO | C | A/R | C |
| Integration technical SLO | I | C | A/R |
| Deprecate capability | A phối hợp | R | C |
| Deprecate provider connector behavior | I | C | A/R |
| Product-level investment tradeoff | A/R | C | C |

Bảng chỉ là mẫu. Một số quyết định security, architecture hoặc budget có thể thuộc vai trò khác. Cần công bố decision authority và escalation path thay vì để các owner tự giả định quyền hạn.

## 10. Phân tách product roadmap và capability backlog

Product roadmap thể hiện outcome và hướng đầu tư của toàn IDP. Capability backlog chứa công việc cụ thể để phát triển, vận hành và cải thiện một năng lực.

Ví dụ:

- Product outcome: giảm thời gian tạo service mới.
- Capability contribution: cải thiện project bootstrap và repository creation.
- Integration work: nâng cấp Git adapter để hỗ trợ API version mới.
- Infrastructure dependency: tăng quota hoặc cải thiện latency của source control service.

Product owner quyết định mức ưu tiên giữa các outcome. Capability owner đề xuất giải pháp và sequencing trong phạm vi capability. Integration owner đánh giá rủi ro và effort của dependency. Cần liên kết các backlog item để biết một outcome bị chặn bởi dependency nào.

Không nên có roadmap riêng biệt không liên kết giữa product, capability và integration. Điều đó dễ tạo ra tình huống capability được hứa hẹn nhưng integration chưa có owner hoặc provider chưa hỗ trợ.

## 11. Quản lý capability map và dependency map

Capability map giúp nhìn toàn bộ năng lực IDP và owner tương ứng. Dependency map cho biết capability nào dựa vào integration hoặc capability khác.

~~~mermaid
flowchart TD
    PRODUCT[IDP Product Owner] --> CATALOG[Service Catalog Capability]
    PRODUCT --> BOOTSTRAP[Project Bootstrap Capability]
    PRODUCT --> PROVISION[Environment Provisioning Capability]
    PRODUCT --> DELIVERY[Build and Deploy Capability]
    BOOTSTRAP --> GIT[Git Provider Integration]
    PROVISION --> CLOUD[Cloud Provider Integration]
    PROVISION --> IDENTITY[Workload Identity Integration]
    DELIVERY --> CI[CI/CD Integration]
    DELIVERY --> REGISTRY[Artifact Registry Integration]
    CATALOG --> IDENTITY
    CATALOG --> OBS[Observability Integration]
~~~

Mỗi node nên có owner và lifecycle; mỗi edge nên thể hiện dependency type, criticality và contract. Có thể phân loại dependency thành:

- Required: capability không thể hoạt động nếu dependency unavailable.
- Optional: một số tính năng có thể degrade.
- Conditional: chỉ cần trong một operation hoặc environment.
- Shared: được nhiều capability tiêu thụ.
- External: do provider hoặc tổ chức khác sở hữu.

Dependency map cần được cập nhật khi capability thay đổi. Nếu chỉ lưu sơ đồ tĩnh trong tài liệu, nó nhanh chóng lỗi thời. Nên liên kết map với catalog hoặc ownership registry.

## 12. Ownership registry và metadata chuẩn

Một ownership registry là nguồn dữ liệu để tra cứu ai sở hữu product, capability, integration và component. Nó có thể nằm trong service catalog hoặc một registry liên kết với catalog.

Metadata tối thiểu:

~~~yaml
kind: PlatformCapability
metadata:
  id: environment-provisioning
  name: Environment Provisioning
  lifecycle: production
  tier: critical
spec:
  owner:
    team: team-platform-provisioning
    role: capability-owner
    contact: platform-provisioning-oncall
  technicalLead:
    team: team-platform-engineering
  integrations:
    - cloud-provider-main
    - workload-identity
    - secret-manager
  contract:
    api: platform-environments-v2
    version: 2.4.0
  operations:
    slo: environment-provisioning-slo
    runbook: runbook-environment-provisioning
    support: 24x7-for-production
~~~

Đây là ví dụ minh họa. Schema thực tế cần định nghĩa contact format, reference validation, version semantics và cách liên kết tới runbook/SLO. Không lưu token, secret hoặc dữ liệu nhạy cảm trong ownership metadata.

Registry cần có validation để owner reference không trỏ tới team đã ngừng hoạt động, contact không tồn tại hoặc runbook không truy cập được. Có thể kiểm tra định kỳ và nhắc owner xác nhận thông tin.

## 13. Chọn ownership theo vòng đời capability

Capability ownership bắt đầu từ lúc ý tưởng được chấp nhận và tiếp tục tới khi capability được retire.

| Giai đoạn | Trách nhiệm owner |
|---|---|
| Discover | Xác định user problem, consumer và giá trị |
| Design | Định nghĩa contract, dependency, security và SLO |
| Build | Quản lý implementation, review và test |
| Launch | Chuẩn bị documentation, support, monitoring và onboarding |
| Operate | Theo dõi health, usage, incident và cost |
| Evolve | Quản lý roadmap, version, compatibility và migration |
| Deprecate | Thông báo, hỗ trợ chuyển đổi và theo dõi consumer |
| Retire | Ngừng service, thu hồi dependency và lưu audit cần thiết |

Không nên chuyển capability sang production khi chưa có owner vận hành. Một capability thử nghiệm có thể có support giới hạn, nhưng phải ghi rõ trạng thái preview, risk và cách liên hệ.

Khi capability được chuyển từ project team sang platform operations, cần có acceptance criteria và handover. Việc merge code hoặc deploy production không tự động chứng minh ownership đã được chuyển giao.

## 14. Lifecycle và support tier cho capability

Không phải mọi capability đều cần cùng mức support. Có thể định nghĩa lifecycle:

- **Proposed:** ý tưởng đang được đánh giá.
- **Experimental:** đang thử nghiệm nội bộ, không có cam kết ổn định.
- **Preview:** có consumer thử nghiệm, support giới hạn.
- **Production:** có owner, SLO, runbook và support path.
- **Deprecated:** không khuyến nghị consumer mới; có migration path.
- **Retiring:** đang dừng theo lịch.
- **Retired:** không còn được hỗ trợ hoặc sử dụng.

Support tier có thể mô tả giờ hỗ trợ, mức độ ưu tiên, thời gian phản hồi mục tiêu và escalation. Không nên gọi capability là production nếu chưa có on-call hoặc quy trình xử lý lỗi phù hợp với criticality.

Capability owner cần công bố rõ sự khác nhau giữa support của capability và support của provider. Ví dụ, IDP có thể hỗ trợ adapter trong giờ làm việc trong khi cloud provider có SLA riêng; điều này cần được thể hiện trong contract.

## 15. Thiết lập contract giữa capability và integration

Capability tiêu thụ integration thông qua một contract. Contract cần mô tả hành vi ổn định thay vì phụ thuộc vào chi tiết implementation không được công bố.

Một integration contract nên có:

- API operations và resource types.
- Authentication và authorization requirements.
- Request/response schema và error model.
- Timeout, retry, idempotency và cancellation.
- Rate limit, quota và concurrency.
- Event/webhook delivery semantics.
- Versioning và deprecation.
- Availability, latency và support expectations.
- Data classification, retention và audit.
- Maintenance window và provider escalation.

Capability owner cần xác nhận contract đáp ứng user journey. Integration owner cần đảm bảo connector thực hiện đúng contract và theo dõi thay đổi từ provider. Khi provider thay đổi API, integration owner thông báo và đưa ra migration plan; capability owner đánh giá tác động tới consumer và điều phối rollout.

## 16. Quản lý integration criticality và blast radius

Không phải mọi integration đều có mức độ quan trọng như nhau. Cần đánh giá:

- Bao nhiêu capability phụ thuộc.
- Bao nhiêu team/service bị ảnh hưởng.
- Dependency có critical trong production không.
- Có fallback hoặc alternative path không.
- Provider có quota hoặc outage history ra sao.
- Credential và data access nhạy cảm đến mức nào.
- Integration có thể degrade read-only hay phải dừng toàn bộ operation.

Một integration được nhiều capability sử dụng nên có owner và monitoring rõ, cùng kế hoạch khi provider thay đổi hoặc outage. Có thể gắn tier criticality và define SLO riêng.

Nếu một integration shared không có owner, nhiều capability owner có thể cho rằng nhóm khác đang theo dõi. Đây là khoảng trống ownership thường dẫn tới sự cố không ai nhận điều phối.

## 17. Xử lý thay đổi từ provider và dependency

Provider có thể thay đổi API version, authentication flow, quota, event schema, pricing hoặc deprecation schedule. Integration owner cần theo dõi các thay đổi này và đánh giá ảnh hưởng.

Quy trình:

1. Nhận provider notice hoặc phát hiện qua compatibility monitoring.
2. Ghi change record và thời hạn.
3. Xác định capability và consumer bị ảnh hưởng.
4. Đánh giá breaking change, security và operational impact.
5. Lập kế hoạch nâng cấp adapter và contract.
6. Kiểm thử với sandbox/canary.
7. Thông báo capability owner và consumer liên quan.
8. Rollout theo giai đoạn.
9. Theo dõi lỗi và fallback.
10. Loại bỏ phiên bản cũ khi consumer đã chuyển.

Không nên để mỗi capability tự tích hợp provider API theo cách riêng nếu có thể dùng connector chung. Tuy nhiên, connector chung cũng cần owner và compatibility policy; nếu nó thay đổi bất ngờ, blast radius có thể rất lớn.

## 18. Ownership của dữ liệu, credential và quyền truy cập trong integration

Integration thường xử lý credential hoặc dữ liệu nhạy cảm. Cần xác định rõ ai chịu trách nhiệm với từng phần:

- Identity/security owner định nghĩa trust model và credential policy.
- Integration owner triển khai authentication, token renewal và secret reference.
- Capability owner xác định scope cần thiết cho hành động của capability.
- Provider owner quản lý credential/account ở hệ thống đích.
- Audit/control owner xác định evidence và retention.

Integration owner cần dùng workload identity hoặc credential ngắn hạn khi có thể, giới hạn scope và theo dõi expiry. Không lưu secret trong ownership registry hoặc log. Nếu credential bị lộ, incident cần xác định ai có quyền revoke, ai phát hành lại và ai xác minh consumer đã nhận giá trị mới.

## 19. SLO và operational ownership cho capability

Capability owner cần xác định SLI/SLO theo hành trình mà consumer quan tâm. Ví dụ với environment provisioning:

- Tỷ lệ request hợp lệ được tiếp nhận.
- Tỷ lệ operation hoàn tất thành công.
- Thời gian từ submit tới ready.
- Queue wait time.
- Tỷ lệ operation cần manual intervention.
- Tỷ lệ tạo resource trùng hoặc reconciliation.
- Tỷ lệ lỗi do platform so với provider.

Integration owner theo dõi SLO kỹ thuật của connector:

- Provider API availability.
- Request latency và error rate.
- Timeout, retry và throttling.
- Token renewal success.
- Webhook delivery lag.
- Circuit breaker activation.

SLO capability không thể chỉ là tổng hợp máy móc SLO của integration. Một capability có thể degrade gracefully khi integration phụ trợ lỗi. Capability owner chịu trách nhiệm về user outcome; integration owner chịu trách nhiệm về connector behavior và thông tin dependency.

## 20. Support boundary và escalation path

Khi developer báo lỗi, cần xác định đường xử lý theo symptom và ownership.

Ví dụ:

- Portal không hiển thị capability: product/platform support.
- Workflow nhận request nhưng không tạo operation: capability owner.
- Cloud adapter trả lỗi xác thực: integration owner phối hợp identity/provider owner.
- Provider API outage: provider service owner và incident channel tương ứng.
- Workload chạy nhưng business request lỗi: application service owner.
- Cluster node không đủ capacity: infrastructure owner.

Support boundary cần ghi rõ:

- Kênh tiếp nhận.
- Thông tin bắt buộc trong ticket.
- Giờ hỗ trợ và severity.
- First responder.
- Escalation path.
- Handoff criteria.
- Ai cập nhật người dùng.
- Ai quyết định workaround hoặc rollback.

Không nên yêu cầu developer tự phân loại chính xác lỗi ở lớp nào. Portal có thể thu thập service ID, operation ID, correlation ID và environment để support team tra cứu.

## 21. Ownership khi capability được chia sẻ giữa nhiều nhóm

Một capability lớn có thể có subcomponent do các nhóm khác nhau sở hữu. Ví dụ deployment capability gồm API, workflow engine, cluster adapter, policy check và application rollout health.

Có thể chia ownership theo component nhưng vẫn cần một capability owner tổng thể:

- Capability owner chịu trách nhiệm về contract và end-to-end outcome.
- Component owner chịu trách nhiệm về phần kỹ thuật cụ thể.
- Integration owner chịu trách nhiệm về connector tới hệ thống ngoài.
- Service owner chịu trách nhiệm về ứng dụng được triển khai.
- Incident commander điều phối khi sự cố vượt ranh giới.

Không nên chia capability thành quá nhiều owner ngang hàng mà không có đầu mối chịu trách nhiệm tổng thể. Khi một developer journey thất bại ở bước cuối, consumer cần một nơi nhận vấn đề và điều phối các contributor.

## 22. Quản lý thay đổi và chuyển giao ownership

Ownership có thể thay đổi khi team tái cơ cấu, capability được hợp nhất hoặc integration được chuyển sang nhóm chuyên trách. Chuyển giao cần là một quy trình có xác nhận.

Handover package nên gồm:

- Product/capability/integration scope.
- Owner hiện tại và owner tiếp nhận.
- Consumer và dependency inventory.
- API/schema/version contract.
- Architecture diagram và configuration.
- SLO, dashboard, alerts và runbook.
- Credential ownership và rotation procedure.
- Open incident, known issue và technical debt.
- Roadmap, backlog và deprecation commitments.
- Cost, quota và provider contract.
- Access control và audit requirements.

Owner mới cần xác nhận đã có quyền truy cập, hiểu support expectation và chấp nhận trách nhiệm. Sau đó registry và catalog được cập nhật, các consumer được thông báo nếu support path hoặc contract thay đổi.

Không nên chỉ thay tên team trong catalog mà không chuyển quyền, lịch trực, tài liệu và knowledge.

## 23. Quản lý capability không còn owner

Một capability hoặc integration có thể trở thành orphan khi owner rời tổ chức, team giải thể hoặc chức năng không còn được ưu tiên.

Nên có quy trình:

1. Phát hiện ownership record không còn hợp lệ.
2. Đánh dấu ownership at risk và xác định mức criticality.
3. Tìm consumer, dependency và operational impact.
4. Chỉ định interim owner để bảo đảm incident coverage.
5. Quyết định nhận ownership, hợp nhất, thay thế hoặc retire.
6. Cập nhật catalog, runbook và support path.
7. Thông báo consumer và theo dõi migration nếu cần.

Capability production hoặc integration có quyền truy cập nhạy cảm không được để trạng thái orphan kéo dài. Nếu chưa tìm được owner lâu dài, cần có người chịu trách nhiệm tạm thời và giới hạn thay đổi trong thời gian chuyển tiếp.

## 24. Governance cho ownership và review định kỳ

Ownership registry cần được review định kỳ và khi có trigger quan trọng:

- Team đổi tên, sáp nhập hoặc giải thể.
- Owner chuyển vai trò hoặc nghỉ việc.
- Capability đổi lifecycle hoặc criticality.
- Provider thay đổi contract.
- SLO hoặc support tier thay đổi.
- Một integration được dùng bởi consumer mới.
- Incident cho thấy support boundary không rõ.
- Capability bị deprecate hoặc retire.

Review có thể theo quý hoặc theo mức criticality. Capability production quan trọng có thể cần xác nhận owner thường xuyên hơn capability experimental.

Governance không nên trở thành thủ tục điền form. Mục tiêu là đảm bảo owner có năng lực và quyền hạn thực tế, consumer tìm được đầu mối và các dependency không bị bỏ quên.

## 25. Ví dụ: ownership cho capability tạo môi trường

Giả sử IDP cung cấp capability tạo môi trường development và production từ portal.

- **Product owner:** ưu tiên trải nghiệm tạo môi trường, đo time-to-ready và developer satisfaction.
- **Capability owner:** quản lý request schema, policy, workflow, operation state, quota integration, documentation và SLO của provisioning.
- **Cloud integration owner:** duy trì adapter, provider API version, credential, retry, quota mapping và error handling.
- **Workload identity integration owner:** duy trì federation và cấp identity cho worker/workload.
- **Infrastructure owner:** bảo đảm account, network, cluster, storage và capacity sẵn sàng.
- **Application service owner:** chọn profile, khai báo dependency, xác nhận ứng dụng hoạt động và chịu trách nhiệm về service SLO.
- **Security/control owner:** định nghĩa policy về scope, encryption, network và approval.

Khi cloud provider trả throttling, integration owner xác định lỗi và áp dụng provider-specific handling; capability owner cập nhật operation state và thông tin cho developer; infrastructure owner kiểm tra quota/capacity; product owner quyết định ưu tiên cải thiện trải nghiệm nếu sự cố lặp lại. Một incident commander điều phối khi phạm vi ảnh hưởng lớn.

## 26. Ví dụ: ownership cho service catalog

Service catalog là capability được nhiều nhóm dùng. Cần tách owner của catalog platform với owner của từng record:

- Capability owner sở hữu catalog schema, API, search, lifecycle và quality bar.
- Integration owner sở hữu đồng bộ từ SCM, CI/CD hoặc cloud inventory.
- Application team sở hữu metadata và owner declaration của service mình.
- Infrastructure team sở hữu metadata resource ở tầng hạ tầng.
- Security/compliance owner xác định control cần hiển thị.
- Product owner quyết định roadmap và trải nghiệm catalog.

Nếu một service hiển thị sai owner, catalog capability owner chịu trách nhiệm về quy trình dữ liệu và khả năng sửa; application team chịu trách nhiệm cung cấp owner đúng; integration owner điều tra nếu sync connector ghi đè sai. Cách phân chia này giúp tìm nguyên nhân thay vì đổ mọi lỗi cho nhóm sở hữu catalog.

## 27. Đo chất lượng ownership model

Một ownership model hiệu quả cần được đánh giá bằng khả năng xử lý công việc và duy trì chất lượng, không chỉ bằng tỷ lệ record có tên owner.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Ownership coverage | Tỷ lệ product/capability/integration có owner hợp lệ | Có thành phần nào bị bỏ trống không? |
| Contact validity | Tỷ lệ contact/on-call/runbook còn truy cập được | Có thể liên hệ đúng người không? |
| Decision latency | Thời gian ra quyết định ở boundary liên nhóm | Quyền quyết định có rõ không? |
| Handoff quality | Tỷ lệ handover có checklist và acceptance | Ownership có được chuyển đầy đủ không? |
| Orphan rate | Số capability/integration không có owner hoạt động | Rủi ro ownership là bao nhiêu? |
| Incident routing | Thời gian xác định owner và số lần chuyển ticket | Support boundary có hiệu quả không? |
| Dependency coverage | Tỷ lệ dependency có integration owner và contract | Có connector nào không được quản lý không? |
| Lifecycle hygiene | Tỷ lệ capability có lifecycle, review date và support tier | Thành phần cũ có được quản lý không? |
| Consumer awareness | Tỷ lệ consumer tìm đúng support path | Ownership có dễ khám phá không? |
| Product outcomes | Adoption, self-service success, time-to-value | Ownership có cải thiện sản phẩm không? |

Nên phân tích theo criticality. Một integration critical không có owner là rủi ro lớn hơn một template thử nghiệm thiếu contact. Không nên tối ưu metric bằng cách gán tên team hình thức mà không xác nhận team có chấp nhận trách nhiệm.

## 28. Những sai lầm cần tránh

- **Chỉ định owner cho IDP tổng thể:** các capability và integration vẫn có thể bị bỏ trống.
- **Nhầm product owner với technical owner:** quyết định product và implementation là hai trách nhiệm khác nhau.
- **Cho nhiều team cùng chịu trách nhiệm cuối cùng:** khi có incident, không ai nhận quyết định.
- **Không phân biệt capability owner và integration owner:** lỗi provider và lỗi trải nghiệm capability bị trộn lẫn.
- **Coi provider owner là integration owner:** tổ chức không kiểm soát được connector do IDP xây dựng.
- **Chỉ lưu tên team:** thiếu contact, quyền quyết định, SLO và support path.
- **Gán ownership cho một cá nhân duy nhất:** trách nhiệm biến mất khi người đó rời vị trí.
- **Không gắn owner với lifecycle:** capability preview có thể bị hiểu nhầm là production-ready.
- **Không quản lý dependency map:** thay đổi một integration gây ảnh hưởng bất ngờ.
- **Không có handover acceptance:** team mới nhận tên nhưng thiếu quyền và kiến thức.
- **Không xử lý orphan capability:** thành phần quan trọng vẫn chạy nhưng không ai duy trì.
- **Để roadmap tách rời dependency:** capability được cam kết dù integration chưa sẵn sàng.
- **Không đo support routing và decision latency:** ownership có trên giấy nhưng không giúp xử lý công việc.

## 29. Tiêu chí của một ownership model IDP đáng tin cậy

Một IDP có ownership rõ ràng thường đáp ứng:

- Có product owner chịu trách nhiệm về outcome và roadmap của IDP.
- Mỗi capability có một accountable owner, consumer contract và lifecycle.
- Mỗi integration có owner chịu trách nhiệm connector, provider contract và operational behavior.
- Provider owner được phân biệt với integration owner.
- Technical owner, operations contact và escalation contact được khai báo.
- Decision rights gắn với trách nhiệm và có đường escalation.
- Capability map và dependency map được duy trì.
- Ownership registry có schema, validation và review cadence.
- SLO, support tier, runbook và documentation có owner.
- Versioning, deprecation và provider change có migration plan.
- Ownership handover có acceptance và chuyển giao quyền truy cập.
- Orphan capability được phát hiện và xử lý theo criticality.
- Product roadmap, capability backlog và integration work được liên kết.
- Metrics đo coverage, contact validity, decision latency, handoff và product outcomes.

Khi product, capability và integration đều có owner rõ ràng, IDP có thể phát triển như một sản phẩm có trách nhiệm xuyên suốt. Product owner giữ hướng đi và giá trị; capability owner bảo đảm năng lực đáp ứng nhu cầu developer; integration owner duy trì các kết nối và dependency mà năng lực đó dựa vào. Ownership registry, contract, lifecycle và cơ chế handover giúp tổ chức biết ai quyết định, ai vận hành và ai phối hợp khi thay đổi hoặc sự cố xảy ra.

