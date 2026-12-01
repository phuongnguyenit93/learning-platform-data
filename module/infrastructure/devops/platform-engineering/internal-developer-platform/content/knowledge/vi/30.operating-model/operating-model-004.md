# Tách lỗi nền tảng khỏi lỗi ứng dụng để định tuyến hỗ trợ đúng nơi

Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi một hành trình thất bại, người dùng thường chỉ thấy một biểu hiện như tạo service không thành công, deployment bị kẹt hoặc ứng dụng không truy cập được. Nguyên nhân có thể nằm ở portal, API, workflow engine, runner, policy, integration adapter, cloud provider, cấu hình của service hoặc chính mã ứng dụng.

Nếu mọi lỗi đều được chuyển cho nhóm nền tảng, nhóm này sẽ trở thành điểm nghẽn và phải điều tra cả những vấn đề nằm ngoài phạm vi kiểm soát. Nếu mọi lỗi đều được đẩy về nhóm ứng dụng, lỗi ở control plane hoặc dịch vụ dùng chung có thể kéo dài và ảnh hưởng nhiều team. Mô hình vận hành cần giúp người tiếp nhận xác định phạm vi ảnh hưởng, thu thập bằng chứng và định tuyến đến đúng owner, đồng thời giữ trách nhiệm điều phối cho đến khi có nhóm nhận xử lý rõ ràng.

Phân biệt lỗi nền tảng và lỗi ứng dụng là một quy trình dựa trên ranh giới dịch vụ, quyền kiểm soát thay đổi và bằng chứng kỹ thuật. Triệu chứng đơn lẻ không đủ để kết luận owner; một incident có thể liên quan đồng thời đến IDP, ứng dụng và nhà cung cấp bên ngoài.

## 1. Xác định ranh giới trách nhiệm vận hành

Trước khi định tuyến incident, tổ chức cần mô tả những thành phần nào do nhóm nền tảng quản lý, những thành phần nào do nhóm ứng dụng quản lý và những dependency nào được chia sẻ.

| Phạm vi | Ví dụ | Owner chính thường gặp |
|---|---|---|
| IDP control plane | Portal, self-service API, service catalog, policy engine, request orchestration | Platform engineering |
| Platform execution | Workflow engine, queue, worker pool, runner image dùng chung, controller provision | Platform engineering hoặc nhóm runtime/platform ops |
| Golden path và template | Service template, pipeline template, reusable workflow, runtime profile | Platform engineering; service team tham gia xác nhận contract |
| Shared infrastructure | Cluster, network, registry, observability, secret manager, shared database service | Nhóm nền tảng hoặc nhóm hạ tầng chuyên trách theo ownership map |
| Application workload | Mã ứng dụng, cấu hình riêng, dependency runtime, business logic, application health | Application/service team |
| Application-owned resource | Schema, query, connection pool, application-specific queue/topic và config | Application/service team trong phạm vi được cấp |
| External provider | Git hosting, cloud API, identity SaaS, CI/CD SaaS | Provider chịu trách nhiệm dịch vụ; integration owner chịu trách nhiệm tích hợp và điều phối |

Ranh giới cần gắn với service catalog và support catalog. Mỗi thành phần nên có owner, kênh liên hệ, mức độ quan trọng, dependency, runbook và escalation path. Tên nhóm chung chung như “DevOps” không đủ để định tuyến khi có nhiều nhóm cùng vận hành các lớp khác nhau.

## 2. Phân biệt lỗi nền tảng và lỗi ứng dụng

**Lỗi nền tảng** xảy ra khi một capability hoặc thành phần do platform/shared-service owner cung cấp không đáp ứng contract đã công bố. Ví dụ: portal không đăng nhập được cho nhiều team, service catalog không trả dữ liệu, workflow engine không xử lý request, runner dùng chung không khởi động hoặc policy service từ chối sai hàng loạt request hợp lệ.

**Lỗi ứng dụng** xảy ra khi mã, cấu hình hoặc dependency thuộc phạm vi một service không đáp ứng hành vi mong đợi, trong khi capability nền tảng liên quan vẫn hoạt động theo contract. Ví dụ: ứng dụng trả HTTP 500 do lỗi business logic, thiếu biến cấu hình riêng hoặc query database không hiệu quả.

Có những trường hợp nằm giữa hai phạm vi. Template IDP có thể tạo cấu hình ứng dụng sai; runtime profile có thể áp resource limit quá thấp; ứng dụng có thể dùng sai contract của secret manager; hoặc một shared cluster có thể hoạt động nhưng một namespace bị cấu hình network policy không đúng. Khi đó cần xác định ai sở hữu thay đổi gây lỗi và ai có khả năng khắc phục, không chỉ nhìn nơi lỗi biểu hiện.

## 3. Dùng bằng chứng thay vì suy đoán từ triệu chứng

Một lỗi nhìn thấy ở portal chưa chắc do portal. Ví dụ, portal hiển thị “provision failed” có thể vì cloud API trả quota exceeded, policy engine từ chối, worker hết capacity hoặc manifest do ứng dụng cung cấp không hợp lệ.

Khi tiếp nhận, cần thu thập tối thiểu:

- Journey hoặc operation bị ảnh hưởng: tạo service, provision resource, deploy, lấy credential hay truy cập runtime.
- `requestId`, `operationId`, `serviceId`, project, environment và resource ID liên quan.
- Thời điểm bắt đầu, thời điểm lỗi và trạng thái cuối cùng.
- Error code, reason code và bước workflow thất bại.
- Trace/correlation ID để liên kết portal, API, worker và provider call.
- Thay đổi gần nhất: release ứng dụng, template, policy, runner image hoặc cấu hình hạ tầng.
- Phạm vi ảnh hưởng: một user, một service, một team, một region hay nhiều tenant.
- Kết quả so sánh với journey/service khác trong cùng thời điểm.

Không yêu cầu người dùng gửi token, password, private key hoặc payload chứa secret. Log và trace phải dùng reference ID hoặc dữ liệu đã che phù hợp. Nếu thiếu dữ liệu, nhóm tiếp nhận nên ghi rõ bằng chứng nào cần bổ sung và chủ động truy vấn hệ thống quan sát.

## 4. Phân loại theo phạm vi ảnh hưởng

Blast radius là tín hiệu quan trọng để phân biệt lỗi cục bộ và lỗi dùng chung, nhưng không phải bằng chứng kết luận duy nhất.

| Phạm vi quan sát | Giả thuyết cần kiểm tra đầu tiên |
|---|---|
| Một request hoặc một user | Input, permission, session, cấu hình cá nhân hoặc lỗi ứng dụng cục bộ |
| Một service trong một environment | Release/configuration riêng, quota, resource hoặc dependency của service đó |
| Nhiều service trong cùng team | Project quota, shared resource trong team hoặc cấu hình team-level |
| Nhiều team dùng cùng capability | IDP component, shared service, policy rollout hoặc provider integration |
| Nhiều region/tenant cùng lúc | Control plane, identity, network, provider outage hoặc thay đổi diện rộng |
| Chỉ một loại operation | Workflow template, worker pool, provider adapter hoặc resource-specific policy |

Ví dụ, nếu nhiều service không thể tạo repository cùng lúc, Git integration hoặc credential của platform adapter đáng được kiểm tra. Nếu chỉ một repository không thể được tạo do tên đã tồn tại, nguyên nhân có thể là dữ liệu đầu vào hoặc trạng thái riêng của service.

## 5. Định tuyến theo lớp trong hành trình IDP

Hành trình tự phục vụ thường đi qua nhiều lớp. Xác định bước thất bại giúp định tuyến chính xác hơn.

```mermaid
flowchart TD
    U[Developer reports a failure] --> J[Identify journey and operation ID]
    J --> S[Check scope and blast radius]
    S --> P{Which step failed?}
    P -->|Portal / API / Catalog| C[Platform control-plane owner]
    P -->|Workflow / Queue / Runner| E[Platform execution owner]
    P -->|Shared network / identity / secret| H[Shared-service owner + platform integrator]
    P -->|App build / runtime / business logic| A[Application owner]
    P -->|External provider API| X[Integration owner coordinates provider]
    C --> V[Verify recovery and user outcome]
    E --> V
    H --> V
    A --> V
    X --> V
```

Sơ đồ là điểm khởi đầu cho triage. Nếu bằng chứng chưa đủ hoặc có nhiều lớp cùng lỗi, incident coordinator giữ trách nhiệm điều phối và mời các owner liên quan cùng điều tra. Không chuyển ticket qua lại chỉ dựa trên tên thành phần hoặc nhóm đầu tiên nhìn thấy lỗi.

## 6. Phân loại theo loại tín hiệu kỹ thuật

Các tín hiệu sau giúp xác định lớp cần điều tra:

| Tín hiệu | Có thể chỉ ra | Bằng chứng cần xem |
|---|---|---|
| Portal/API 5xx diện rộng | Control plane hoặc dependency dùng chung | API gateway logs, service health, dependency traces |
| Request được nhận nhưng queue age tăng | Workflow engine, broker hoặc worker capacity | Queue depth/age, consumer lag, worker saturation |
| Worker chạy nhưng provider trả 429 | Provider quota hoặc concurrency quá cao | Provider response, rate limit headers, retry metrics |
| Policy deny cho nhiều request hợp lệ | Policy rollout, identity mapping hoặc policy input | Policy decision log, policy version, principal claims |
| Chỉ một workload crash sau deploy | Application release hoặc runtime config riêng | Deployment revision, pod/container events, application logs |
| Nhiều workload mất kết nối cùng shared database | Shared database/network/platform dependency | Connection errors, database health, network flow |
| Image không pull được ở nhiều cluster | Registry, network hoặc image credential dùng chung | Registry status, pull error, credential validity |
| Một image cụ thể không chạy | Image/application packaging hoặc runtime compatibility | Digest, image config, runtime events |

Không có tín hiệu nào tự động xác định root cause. Cần kiểm tra correlation theo thời gian, scope và thay đổi gần nhất trước khi gán incident cho một owner.

## 7. Phân biệt lỗi do platform contract và lỗi do cách sử dụng

IDP công bố contract cho API, template, runtime profile, resource offering và workflow. Triage cần so sánh request thực tế với contract.

- Nếu API tuân thủ contract nhưng client gửi thiếu field bắt buộc hoặc sai schema, đó thường là lỗi tích hợp/client hoặc cách sử dụng.
- Nếu request hợp lệ theo schema nhưng API trả kết quả trái contract, đó là lỗi nền tảng.
- Nếu template tạo cấu hình không đúng tài liệu hoặc không an toàn, owner của template/golden path cần điều tra.
- Nếu template đúng contract nhưng team sửa cấu hình sau khi tạo và gây lỗi, service team thường sở hữu phần thay đổi đó.
- Nếu tài liệu hoặc ví dụ do platform cung cấp gây hiểu nhầm và dẫn đến cấu hình sai, nhóm nền tảng cần sửa guidance và đánh giá mức ảnh hưởng.

Contract cần có version, schema, compatibility policy và trạng thái hỗ trợ. Khi không có contract rõ ràng, việc phân định trách nhiệm dễ trở thành tranh luận; đó là một khoảng trống operating model cần được khắc phục.

## 8. Xử lý lỗi ở shared dependency

Một shared dependency có thể phục vụ nhiều service nhưng do nhóm chuyên trách quản lý. Ví dụ, nhóm platform engineering tích hợp secret manager, còn nhóm security vận hành secret manager; nhóm runtime quản lý cluster, còn nhóm network quản lý routing.

Trong trường hợp này cần tách ba vai trò:

1. **Service owner:** nhóm vận hành dependency và chịu trách nhiệm availability của dịch vụ đó.
2. **Integration owner:** nhóm tích hợp dependency vào IDP, quản lý adapter, credential, retry và contract.
3. **Consumer owner:** nhóm ứng dụng sử dụng dependency theo contract.

Nếu secret manager không khả dụng, security/shared-service owner điều tra dịch vụ nguồn; platform integration owner kiểm tra adapter, authentication và hành vi fallback; application owner xác minh workload không có lỗi cấu hình riêng. Một incident coordinator thống nhất cập nhật và quyết định mitigation.

Không nên giả định lỗi của nhà cung cấp bên ngoài tự động miễn trách nhiệm cho IDP. Nếu IDP cam kết một hành trình đầu-cuối phụ thuộc provider, nhóm nền tảng vẫn cần điều phối, hiển thị trạng thái, áp dụng retry/backpressure và giúp người dùng hiểu tác động.

## 9. Sử dụng ownership map và support catalog

Support catalog là danh sách dịch vụ và thành phần có owner, phạm vi hỗ trợ và cách escalation. Nó nên liên kết với service catalog để người dùng và người trực có thể tra cứu từ service hoặc capability.

Mỗi entry nên có:

- Tên capability hoặc component và mô tả ngắn.
- Owner team và primary/secondary contact theo lịch trực.
- Service tier, criticality và giờ hỗ trợ.
- Dependencies và consumer chính.
- SLI/SLO hoặc health dashboard.
- Runbook, troubleshooting guide và known issues.
- Kênh incident/escalation và điều kiện gọi on-call.
- Change/release history và maintenance window.
- Contract version và phạm vi trách nhiệm.

Ownership map cần được cập nhật khi team, provider hoặc kiến trúc thay đổi. Nếu catalog chỉ có tên component mà không có owner hoặc runbook, quy trình định tuyến vẫn phụ thuộc vào trí nhớ của người trực.

## 10. Thiết kế quy trình triage thống nhất

Một quy trình triage nên bắt đầu từ tác động người dùng và kết thúc khi có owner nhận việc cùng bước tiếp theo rõ ràng.

1. **Ghi nhận:** lưu người báo, journey, service, environment, thời điểm và mô tả tác động.
2. **Xác định mức độ:** số team/service bị ảnh hưởng, production impact, data/security risk và workaround.
3. **Thu thập bằng chứng:** operation ID, trace, error code, deployment/change history và dependency health.
4. **Phân loại sơ bộ:** platform, application, shared dependency, external provider hoặc chưa xác định.
5. **Định tuyến:** gán owner chính và mời nhóm phối hợp nếu incident nhiều lớp.
6. **Mitigate:** khôi phục hành trình hoặc giảm tác động theo runbook.
7. **Xác minh:** chạy lại journey đại diện và kiểm tra outcome thực tế.
8. **Đóng incident:** ghi root cause, owner sửa triệt để, action item và liên kết post-incident review nếu cần.

Phân loại ban đầu có thể thay đổi khi có bằng chứng mới. Hệ thống ticket cần cho phép cập nhật component/owner mà không làm mất timeline và thông tin điều tra.

## 11. Định nghĩa severity theo tác động, không chỉ theo loại lỗi

Severity nên phản ánh ảnh hưởng đến hoạt động và mức khẩn cấp. Lỗi nền tảng không phải lúc nào cũng nghiêm trọng hơn lỗi ứng dụng; một lỗi ứng dụng production có thể gây mất dữ liệu, trong khi lỗi portal phụ trợ chỉ ảnh hưởng một tính năng ít dùng.

Một khung tham khảo:

| Mức độ | Tác động | Ví dụ |
|---|---|---|
| SEV1 | Nhiều team hoặc production-critical journey bị gián đoạn; có rủi ro dữ liệu/bảo mật nghiêm trọng | Không thể deploy/rollback production diện rộng; cấp nhầm quyền đặc quyền |
| SEV2 | Một nhóm service quan trọng bị ảnh hưởng lớn hoặc workaround rất hạn chế | Provisioning production bị lỗi cho một business unit |
| SEV3 | Một số người dùng hoặc capability bị suy giảm, có workaround | Một template không tạo được service mới nhưng template khác hoạt động |
| SEV4 | Tác động thấp, không khẩn cấp hoặc lỗi hiển thị | Metadata catalog sai ở một trường không chặn công việc |

Tổ chức cần định nghĩa thời gian phản hồi, người chỉ huy, kênh thông báo và tần suất cập nhật cho từng severity. Severity có thể được nâng/hạ khi blast radius thay đổi.

## 12. Xác định owner chính và tránh chuyển trách nhiệm vòng quanh

Mỗi incident cần một owner chính chịu trách nhiệm điều phối đến khi khôi phục hoặc bàn giao có xác nhận. Owner chính không nhất thiết là nhóm gây lỗi; đó có thể là nhóm đang sở hữu journey hoặc incident commander.

Các quy tắc vận hành:

- Nhóm đầu tiên nhận incident thực hiện triage ban đầu và không đóng ticket chỉ bằng cách đổi assignment.
- Khi chuyển cho nhóm khác, đính kèm bằng chứng, giả thuyết đã kiểm tra và hành động cần owner mới thực hiện.
- Nhóm nhận phải xác nhận tiếp nhận hoặc nêu rõ thiếu thông tin.
- Nếu có nhiều dependency, chỉ định một incident coordinator để duy trì timeline và cập nhật người dùng.
- Khi root cause chưa rõ, giữ trạng thái `investigating` và phối hợp thay vì gán trách nhiệm quá sớm.
- Sau khi khôi phục, chuyển action item khắc phục lâu dài đến đúng owner component.

Mục tiêu là giảm thời gian từ phát hiện đến đúng nhóm có khả năng hành động, không tạo cơ chế né tránh trách nhiệm.

## 13. RACI cho vận hành nền tảng và ứng dụng

RACI giúp làm rõ ai thực hiện, ai chịu trách nhiệm cuối cùng, ai cần tham vấn và ai cần được thông báo. Bảng dưới đây là mẫu cần điều chỉnh theo cơ cấu thực tế.

| Hoạt động | Platform team | Application team | Shared-service owner | Incident coordinator |
|---|---|---|---|---|
| Portal/API/catalog availability | A/R | I | C | I |
| Application code/runtime defect | C | A/R | C | I |
| Shared cluster/network outage | C | I | A/R | I |
| Platform integration adapter failure | A/R | C | C | I |
| Service-specific configuration | C | A/R | C | I |
| End-to-end incident coordination | C | C | C | A/R |
| Platform template defect | A/R | C | C | I |
| Remediation sau incident nhiều nhóm | R theo component | R theo component | R theo component | A điều phối |

`A` là Accountable, `R` là Responsible, `C` là Consulted và `I` là Informed. Mỗi hoạt động nên có một accountable owner rõ ràng. Incident coordinator không thay thế trách nhiệm sửa lỗi của component owner.

## 14. Phân biệt platform regression với application regression

Một thay đổi gần thời điểm sự cố là manh mối quan trọng. Cần xem cả thay đổi nền tảng và ứng dụng.

Platform regression có thể đến từ:

- Release portal/API hoặc workflow engine.
- Thay đổi policy, role mapping hoặc identity federation.
- Cập nhật runner image, pipeline template hoặc reusable workflow.
- Thay đổi runtime profile, network policy hoặc default resource limit.
- Thay đổi integration credential, provider API version hoặc retry behavior.

Application regression có thể đến từ:

- Release code hoặc dependency mới.
- Thay đổi application configuration, secret reference hoặc database schema.
- Thay đổi resource request/limit riêng của workload.
- Migration dữ liệu hoặc feature flag.
- Thay đổi cách ứng dụng sử dụng API/contract của platform.

Nếu nhiều service cùng bị lỗi sau một platform rollout, cần kiểm tra regression dùng chung. Nếu chỉ một service bị lỗi sau application deployment và rollback khôi phục được, khả năng cao owner ứng dụng cần điều tra. Đây vẫn là giả thuyết cần kiểm chứng bằng change correlation và telemetry.

## 15. Dùng change history để tăng tốc điều tra

IDP nên liên kết incident với thay đổi gần đây ở cả platform và application. Change record có thể gồm release ID, commit SHA, config revision, template version, policy version, deployment time và người phê duyệt.

Khi điều tra, so sánh:

- Thời điểm bắt đầu lỗi với thời điểm release.
- Service bị ảnh hưởng có cùng template/runtime profile không.
- Các service không bị ảnh hưởng đang dùng version nào.
- Rollback có làm symptom biến mất không.
- Có thay đổi quota, provider status hoặc identity mapping đồng thời không.
- Policy decision có thay đổi sau một lần publish không.

Không nên rollback ngay chỉ vì một release gần thời điểm lỗi. Nếu thay đổi không liên quan, rollback có thể tạo thêm rủi ro. Dùng canary, feature flag hoặc rollback có kiểm soát khi bằng chứng cho thấy thay đổi là nguyên nhân hoặc mitigation phù hợp.

## 16. Xử lý incident có nhiều owner

Một incident có thể bắt đầu từ platform và gây lỗi ứng dụng, hoặc bắt đầu từ ứng dụng làm quá tải shared platform. Ví dụ, một service phát sinh số lượng request bất thường khiến shared database đạt connection limit; nhiều service khác sau đó cũng bị ảnh hưởng.

Trong incident liên chức năng:

- Chỉ định incident commander hoặc coordinator.
- Tách symptom, contributing factor và root cause.
- Mở các workstream theo component owner nhưng duy trì một timeline chung.
- Ưu tiên mitigation giảm blast radius trước khi tranh luận ownership.
- Ghi rõ dependency và giả thuyết cần kiểm chứng.
- Xác nhận owner cho từng action item sau incident.

Không nên ép incident vào một nhãn platform/application nếu có nhiều nguyên nhân. Có thể ghi primary domain và contributing domains, sau đó phân công remediation theo từng owner.

## 17. Runbook hỗ trợ phân loại và khắc phục

Runbook cần hướng dẫn người trực kiểm tra bằng chứng và hành động an toàn. Một runbook tốt không chỉ liệt kê lệnh mà còn nêu điều kiện áp dụng, kết quả mong đợi và cách rollback.

Runbook nền tảng có thể gồm:

- Kiểm tra portal/API, catalog và identity integration.
- Kiểm tra queue age, worker saturation và workflow failure reason.
- Kiểm tra policy decision, policy version và identity claims đã được xác minh.
- Kiểm tra provider status, rate limit, quota và integration credential health.
- Kiểm tra shared cluster, network, registry, secret manager và database.
- Tạm dừng hoặc giảm concurrency nếu retry storm đang khuếch đại lỗi.
- Chạy journey synthetic hoặc request kiểm tra an toàn sau mitigation.

Runbook ứng dụng có thể gồm:

- Xác định release/deployment revision và feature flag.
- Kiểm tra application logs, traces, runtime events và health probes.
- Kiểm tra cấu hình riêng, dependency và database migration.
- So sánh workload với service baseline hoặc replica khỏe.
- Rollback/disable feature theo quy trình đã được phê duyệt.
- Xác nhận hành vi business sau khôi phục.

Không nên đưa secret, token hoặc lệnh phá hủy không có guardrail vào runbook. Hành động production cần nêu quyền yêu cầu, approval và cách xác minh hậu điều kiện.

## 18. Định tuyến hỗ trợ theo journey và service tier

Support model cần phân biệt người dùng đang gặp lỗi ở hành trình nào và service nào bị ảnh hưởng. Một service tier cao có thể cần escalation nhanh hơn, kể cả khi số lượng người dùng ít.

Thông tin định tuyến nên gồm:

- Service ID và owner team từ catalog.
- Environment và service tier.
- Journey/operation type.
- Component hoặc dependency thất bại nếu đã xác định.
- Incident severity và blast radius.
- On-call rotation của owner.
- Runbook và escalation path.

Portal có thể tự gợi ý owner dựa trên service catalog và component map, nhưng người trực cần có quyền sửa routing khi thông tin catalog cũ hoặc incident liên quan nhiều lớp. Định tuyến tự động cần có fallback khi owner không tồn tại hoặc không phản hồi.

## 19. Phân biệt yêu cầu hỗ trợ, lỗi vận hành và incident

Không phải mọi ticket đều là incident. Phân loại đúng giúp giữ khả năng phản ứng cho sự cố thực sự.

| Loại yêu cầu | Ví dụ | Luồng xử lý |
|---|---|---|
| How-to/request | Hỏi cách dùng template hoặc cấu hình service | Documentation, service desk hoặc office hours |
| Access request | Yêu cầu quyền vào project hoặc môi trường | Approval và access workflow |
| Defect | Một chức năng không đáp ứng contract nhưng chưa gây outage lớn | Product backlog/bug triage, có severity |
| Operational incident | Một journey hoặc service đang suy giảm ngoài dự kiến | Incident response, owner và timeline |
| Security incident | Credential lộ, cấp quyền sai hoặc truy cập trái phép | Security response và containment theo policy |
| Provider incident | Git/cloud/identity provider outage | Integration owner điều phối với provider, thông báo tác động |

Một defect có thể trở thành incident nếu tác động tăng. Một access denial đúng policy không phải lỗi availability, nhưng trải nghiệm yêu cầu quyền có thể cần cải thiện nếu quy trình không rõ hoặc quá chậm.

## 20. Gắn SLI/SLO với trách nhiệm và trải nghiệm

SLI/SLO giúp xác định mức dịch vụ cần bảo vệ. Nên có cả chỉ số end-to-end của journey và chỉ số thành phần để biết lỗi phát sinh ở đâu.

Ví dụ:

| Journey/capability | SLI end-to-end | SLI thành phần hỗ trợ |
|---|---|---|
| Đăng nhập IDP | Tỷ lệ user hợp lệ hoàn tất login | IdP callback success, token exchange latency |
| Tạo service | Tỷ lệ request hợp lệ tạo service usable | Repository API success, workflow completion, provisioning latency |
| Provision database | Tỷ lệ resource đạt ready trong deadline | Cloud API error/throttle, worker queue age |
| Deploy release | Tỷ lệ rollout đúng digest và đạt health gate | CI status, deployment controller reconciliation, runtime readiness |
| Lấy credential | Tỷ lệ workload hợp lệ nhận credential đúng scope | Secret manager availability, authorization decision latency |

Nếu journey SLO suy giảm nhưng component SLO đều xanh, có thể thiếu instrumentation hoặc có vấn đề ở orchestration/contract giữa các thành phần. Nếu component SLO suy giảm nhưng journey vẫn đạt nhờ fallback, cần đánh giá khả năng dự phòng và rủi ro tích lũy.

Không nên dùng SLO để đổ lỗi cho một nhóm. Mục tiêu là làm rõ cam kết, ưu tiên đầu tư và xác định nơi cần cải thiện phối hợp.

## 21. Phân loại lỗi do quota, capacity và policy

Một request bị từ chối có thể là hành vi đúng của nền tảng hoặc lỗi cấu hình. Cần đọc reason code và policy decision.

- **Quota của tenant đã hết:** có thể là hành vi đúng; định tuyến đến owner service/project để xem xét nhu cầu và policy quota.
- **Quota toàn account/provider hết:** platform/shared-infrastructure owner điều phối tăng quota hoặc phân bổ lại capacity.
- **Worker pool bão hòa:** platform execution owner điều tra capacity, queue và backpressure.
- **Policy từ chối đúng điều kiện:** hướng dẫn requester hoặc approver xử lý theo workflow.
- **Policy từ chối sai do mapping/version:** policy/identity owner điều tra regression.
- **Application vượt resource limit do cấu hình riêng:** application owner điều chỉnh request/limit hoặc profiling.
- **Runtime profile mặc định không phù hợp hoặc bị áp sai:** platform runtime owner điều tra template/profile.

Reason code cần đủ chi tiết để người dùng biết hành động tiếp theo, nhưng không tiết lộ nội dung policy nhạy cảm hoặc thông tin nội bộ không cần thiết.

## 22. Mẫu thông tin cần có khi mở incident

Một incident report chuẩn giúp tránh hỏi đi hỏi lại và giảm thời gian định tuyến.

```text
Summary: [mô tả ngắn triệu chứng]
Service ID:
Owner team:
Environment / Region:
Journey / Operation:
Request ID / Operation ID:
Trace or Correlation ID:
First observed at:
Last known good at:
Impact / affected users or services:
Expected behavior:
Actual behavior / error code:
Recent changes:
Evidence collected:
Workaround attempted:
Security or data impact suspected:
Current owner / next action:
```

Không yêu cầu mọi trường phải có ngay khi mở incident. Nếu người báo chỉ biết triệu chứng, người trực có thể bổ sung qua telemetry. Trường thông tin nhạy cảm cần được loại bỏ hoặc che trước khi đưa vào ticket.

## 23. Ví dụ: tạo service thất bại do platform workflow

Một developer tạo service từ template chuẩn. Portal trả `202 Accepted`, nhưng operation ở trạng thái `Running` trong 15 phút rồi thất bại. Nhiều service khác cũng có queue age tăng trong cùng thời điểm.

Người trực tra `operationId`, thấy request đã qua validation và repository creation, nhưng không có worker bắt đầu bước provisioning. Queue dashboard cho thấy consumer lag tăng, worker pool đã chạm max replica và database connection pool gần đầy. Các request từ nhiều team đều bị ảnh hưởng.

Đây là dấu hiệu của lỗi platform execution/capacity. Platform owner kiểm tra worker deployment và database connection, giảm batch concurrency để ổn định state store, sau đó scale capacity theo giới hạn downstream. Incident coordinator cập nhật các team bị ảnh hưởng. Khi backlog giảm, nhóm chạy lại journey synthetic và xác nhận operation mới hoàn tất. Các operation cũ được reconcile để tránh tạo tài nguyên trùng.

Service team không cần sửa application code trong trường hợp này. Nếu sau khi platform phục hồi, một service vẫn lỗi ở bước cấu hình riêng, incident đó có thể được tách thành defect thuộc application owner.

## 24. Ví dụ: deployment thành công nhưng ứng dụng trả lỗi

Một service owner triển khai release mới. IDP xác nhận artifact digest đúng, deployment controller đã rollout đủ replica và health gate hạ tầng đạt. Tuy nhiên, người dùng cuối nhận HTTP 500 khi gọi một API nghiệp vụ.

Telemetry cho thấy pod sẵn sàng, CPU/memory trong giới hạn, platform API và cluster health bình thường. Application trace cho thấy exception trong business handler sau khi schema migration không tương thích. Chỉ service này bị ảnh hưởng và lỗi bắt đầu ngay sau release.

Đây là lỗi ứng dụng. Application owner kiểm tra migration, thực hiện rollback hoặc forward-fix theo runbook và xác minh business transaction. Platform team hỗ trợ cung cấp deployment timeline, runtime events và trace correlation nếu cần. Không nên chuyển incident sang platform chỉ vì deployment được thực hiện qua IDP.

## 25. Ví dụ: shared dependency gây lỗi chéo nhiều service

Nhiều workload không thể lấy credential từ secret manager. Portal và workflow engine vẫn khỏe; request đã được authorize nhưng adapter nhận timeout khi gọi secret manager endpoint. Các service ở nhiều team và region cùng bị ảnh hưởng.

Incident coordinator mở incident liên chức năng. Secret manager owner kiểm tra availability và network; platform integration owner kiểm tra adapter, connection pool, retry và circuit breaker; application teams xác minh workload identity và scope không có thay đổi riêng. Nếu secret manager là nguồn có thẩm quyền và đang outage, nhóm nền tảng thông báo rõ capability bị ảnh hưởng, áp dụng retry/backpressure và theo dõi recovery. Sau khi provider phục hồi, các operation pending được xử lý idempotent và credential issuance được xác minh.

Incident có thể có primary owner là shared-service owner, nhưng IDP integration owner vẫn chịu trách nhiệm khôi phục contract đầu-cuối và xác nhận developer journey hoạt động lại.

## 26. Xử lý incident khi chưa xác định được owner

Đôi khi telemetry thiếu, catalog chưa cập nhật hoặc lỗi nằm ở ranh giới giữa nhiều hệ thống. Không nên để incident đứng yên vì chưa thể gán đúng nhóm.

Quy trình khi owner chưa rõ:

1. Gán tạm cho incident coordinator hoặc nhóm vận hành đầu mối đã công bố.
2. Ghi symptom, scope, thời gian và bằng chứng hiện có.
3. Chạy các kiểm tra read-only để khoanh vùng; tránh thay đổi production khi chưa hiểu tác động.
4. Mời owner của các dependency có khả năng liên quan cùng tham gia.
5. Chỉ định một người cập nhật timeline và thông tin người dùng.
6. Khi có bằng chứng, gán primary owner và giữ các nhóm khác ở vai trò hỗ trợ.
7. Sau incident, cập nhật ownership map hoặc telemetry nếu việc thiếu owner gây chậm xử lý.

Nếu incident có nguy cơ bảo mật hoặc mất dữ liệu, chuyển ngay theo security/data incident path ngay cả khi root cause chưa rõ.

## 27. Escalation và chuyển cấp hỗ trợ

Escalation cần dựa trên tác động, thời gian chưa khôi phục, thiếu năng lực xử lý hoặc rủi ro vượt quyền của nhóm hiện tại.

Các điều kiện thường gặp:

- Blast radius mở rộng sang nhiều team, region hoặc production-critical service.
- Journey SLO bị vi phạm hoặc có nguy cơ cạn error budget nhanh.
- Có dấu hiệu credential exposure, authorization bypass hoặc data loss.
- Owner không phản hồi trong thời gian quy định.
- Cần thay đổi policy, quota hoặc resource có quyền đặc biệt.
- Dependency provider outage cần liên hệ support/escalation contract.
- Mitigation hiện tại làm tăng rủi ro hoặc không có rollback rõ ràng.

Escalation path nên chỉ rõ primary/backup on-call, incident commander, security contact, provider support contact và người có quyền phê duyệt hành động khẩn cấp. Thông tin liên hệ cần được lưu ở nơi có thể truy cập khi IDP chính bị gián đoạn.

## 28. Xác minh phục hồi bằng journey, không chỉ bằng component health

Sau mitigation, component có thể chuyển sang trạng thái healthy nhưng người dùng vẫn chưa hoàn thành được công việc. Cần chạy kiểm tra đầu-cuối phù hợp với phạm vi incident.

Ví dụ:

- Sau lỗi login: xác minh user test hoàn tất SSO và nhận đúng quyền.
- Sau lỗi catalog: tìm và mở được service metadata hợp lệ.
- Sau lỗi provisioning: tạo một resource sandbox và xác nhận ready.
- Sau lỗi deploy: triển khai artifact thử nghiệm và xác minh đúng digest cùng health gate.
- Sau lỗi secret integration: workload test lấy được credential đúng scope mà không lộ giá trị.
- Sau lỗi cleanup: xác minh tài nguyên test đã bị xóa hoặc được retain có chủ đích.

Kiểm tra nên dùng account/resource test và không tạo side effect production ngoài kế hoạch. Khi có nhiều tenant/region, chọn sample đại diện theo blast radius. Chỉ đóng incident khi outcome được xác minh và trạng thái người dùng được cập nhật.

## 29. Post-incident review và cải thiện định tuyến

Sau incident đáng kể, cần xem lại không chỉ root cause mà cả thời gian định tuyến và chất lượng phối hợp.

Các câu hỏi:

- Người báo có xác định được journey và service ID không?
- Incident được gán đúng owner ở lần đầu hay phải chuyển nhiều lần?
- Bằng chứng cần thiết có sẵn trong trace, log và catalog không?
- Ownership map và support catalog có chính xác không?
- Runbook có hướng dẫn đúng thứ tự và điều kiện an toàn không?
- Platform/application/shared-service boundary có được hiểu thống nhất không?
- Workaround có giảm tác động mà không tạo rủi ro mới không?
- SLI/SLO có phản ánh trải nghiệm người dùng và phát hiện sự cố đủ sớm không?
- Có action item cho instrumentation, contract, template hoặc training không?

Review nên tập trung vào hệ thống và quy trình, không đổ lỗi cá nhân. Action item cần owner, due date và cách xác minh hoàn tất.

## 30. Đo chất lượng hỗ trợ và hiệu quả định tuyến

Một số chỉ số có thể cho biết operating model có đưa incident đến đúng nơi và khôi phục kịp thời không:

- Time to acknowledge: thời gian từ khi mở incident đến khi có người nhận.
- Time to route: thời gian từ tiếp nhận đến khi xác định owner chính.
- First assignment accuracy: tỷ lệ incident được định tuyến đúng ở lần đầu.
- Handoff count: số lần chuyển nhóm trước khi có owner xử lý.
- Time to mitigate và time to restore journey.
- Tỷ lệ incident thiếu service ID, operation ID hoặc trace correlation.
- Tỷ lệ component có owner, runbook và on-call rõ ràng.
- Tỷ lệ incident có post-incident action được hoàn tất.
- Số lỗi lặp lại do contract hoặc ownership không rõ.

Không nên tối ưu first assignment accuracy bằng cách giữ incident ở một nhóm không có khả năng sửa. Chỉ số cần kết hợp với time to restore, chất lượng điều tra và phản hồi của người dùng. Handoff count thấp cũng không tốt nếu incident bị giữ sai owner quá lâu.

## 31. Mẫu rà soát operating model và support routing

Trước khi công bố quy trình hỗ trợ cho một capability của IDP, nhóm nền tảng có thể rà soát:

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Service boundary | Thành phần, contract và dữ liệu nào thuộc platform, application hoặc shared service? |
| Ownership | Mỗi component có owner, backup owner và on-call không? |
| Support catalog | Có mô tả, dependency, tier, runbook và escalation path không? |
| Journey | Các hành trình quan trọng và điều kiện hoàn tất được định nghĩa thế nào? |
| Intake | Incident cần request ID, service ID, environment và impact nào? |
| Evidence | Trace, logs, metrics, policy decision và change history có liên kết không? |
| Blast radius | Có thể xác định một user, một service hay nhiều tenant bị ảnh hưởng không? |
| Classification | Có tiêu chí phân biệt platform, application, provider và shared dependency không? |
| Severity | Tác động và thời gian phản hồi theo SEV được định nghĩa ra sao? |
| Routing | Ai là primary owner, incident coordinator và nhóm cần tham vấn? |
| Escalation | Khi nào gọi on-call, security hoặc provider support? |
| Runbook | Có precondition, bước read-only, mitigation, rollback và verification không? |
| Recovery | Journey đầu-cuối nào xác nhận người dùng đã phục hồi? |
| Review | Handoff, time to route và action item được xem xét thế nào? |

Tách lỗi nền tảng khỏi lỗi ứng dụng để định tuyến hỗ trợ đúng nơi giúp IDP vận hành như một sản phẩm có ranh giới và cam kết rõ ràng. Khi ownership map, contract, telemetry, severity và runbook được kết nối, nhóm tiếp nhận có thể khoanh vùng bằng chứng, đưa incident đến đúng owner và giữ trách nhiệm điều phối đến khi hành trình người dùng được phục hồi. Điều này giảm thời gian chuyển ticket, tránh đổ lỗi giữa các nhóm và giúp những cải tiến sau incident tập trung vào đúng thành phần hoặc quy trình cần thay đổi.
