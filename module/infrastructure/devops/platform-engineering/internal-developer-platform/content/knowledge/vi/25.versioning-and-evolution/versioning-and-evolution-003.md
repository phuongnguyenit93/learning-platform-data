# Phân biệt cập nhật nền tảng với cập nhật ứng dụng sử dụng nền tảng

Internal Developer Platform (IDP) cung cấp các năng lực dùng chung như service catalog, project template, self-service API, pipeline, runtime baseline, policy, database/cache/queue, observability và cơ chế cấp quyền. Các nhóm ứng dụng sử dụng những năng lực này để xây dựng, triển khai và vận hành sản phẩm của mình. Khi nền tảng thay đổi, ứng dụng có thể bị ảnh hưởng; khi ứng dụng thay đổi, nền tảng có thể cần cung cấp capability mới. Nếu hai loại thay đổi bị trộn vào một release hoặc không phân định trách nhiệm, tổ chức dễ gặp tình trạng nâng cấp nền tảng làm hỏng ứng dụng, ứng dụng tự thay đổi contract dùng chung, hoặc không ai chịu trách nhiệm cho migration.

Điểm cốt lõi là phân biệt **platform change** với **consumer application change** theo đối tượng được thay đổi, chủ sở hữu quyết định, contract bị tác động và trách nhiệm kiểm chứng. Platform team quản lý sản phẩm nền tảng và contract được hỗ trợ; application team quản lý code, cấu hình và hành vi của ứng dụng. Một thay đổi có thể cần cả hai phía phối hợp, nhưng mỗi phần vẫn cần owner, version, acceptance criteria và kế hoạch rollout riêng.

Bài viết trình bày ranh giới giữa nền tảng và ứng dụng tiêu thụ, các lớp contract trong IDP, cách phân loại và version hóa thay đổi, quản lý compatibility, lập kế hoạch migration, rollout/deprecation, phân định trách nhiệm và đo lường adoption. Ví dụ xuyên suốt sử dụng một service `ledger-api` chạy trên nền tảng có service catalog, pipeline, Kubernetes runtime, shared database và observability.

## Nền tảng và ứng dụng tiêu thụ là hai sản phẩm có vòng đời riêng

Platform engineering xem nền tảng nội bộ như một sản phẩm phục vụ developer. Nền tảng có roadmap, owner, user experience, service tier, release cadence, support model và deprecation policy. Ứng dụng sử dụng nền tảng cũng là một sản phẩm có owner, release cadence, SLO, dependency và lifecycle riêng.

### Platform change là gì?

Platform change thay đổi capability, implementation hoặc contract mà platform team cung cấp cho nhiều consumer. Ví dụ:

- nâng cấp Kubernetes control plane, node image hoặc runtime baseline;
- thay đổi service catalog schema, ownership workflow hoặc service API;
- phát hành phiên bản mới của project template hoặc golden path;
- thay đổi CI/CD runner, reusable workflow, build image hoặc artifact registry;
- thay đổi policy mặc định, identity integration hoặc secret delivery;
- thay đổi database/cache/queue offering, profile, quota hoặc backup behavior;
- thay đổi observability collector, log schema, query gateway hoặc retention;
- thay đổi network, ingress, DNS, certificate authority hoặc shared service endpoint.

Platform change có thể là thay đổi implementation hoàn toàn nội bộ nếu consumer không nhìn thấy khác biệt. Khi thay đổi ảnh hưởng tới contract, behavior, limit, permission hoặc yêu cầu migration của consumer, đó là platform change có tác động bên ngoài và cần quản lý như một thay đổi sản phẩm.

### Consumer application change là gì?

Consumer application change thay đổi code, config, dependency hoặc hành vi của ứng dụng sử dụng platform capability. Ví dụ:

- nâng cấp thư viện, framework hoặc application runtime trong service;
- đổi schema database, query, index hoặc transaction behavior;
- đổi cách ứng dụng gọi self-service API hoặc platform SDK;
- cập nhật manifest, resource request, probe hoặc deployment config;
- chuyển sang template/golden path version mới;
- thay đổi cách ứng dụng lấy secret, workload identity hoặc certificate;
- thay đổi instrumentation, log field, trace propagation hoặc alert rule riêng;
- sửa ứng dụng để đáp ứng một API/policy version mới của nền tảng.

Consumer change thuộc trách nhiệm application owner, kể cả khi thay đổi được khởi tạo bởi một thông báo platform deprecation. Platform team cung cấp contract, hướng dẫn, tooling và thời gian chuyển đổi; application team kiểm tra và phát hành thay đổi của ứng dụng theo quy trình của mình.

### Thay đổi phối hợp

Một số thay đổi cần cả hai phía. Ví dụ platform team ngừng hỗ trợ API `v1` và cung cấp `v2`; platform team phát hành API mới, migration guide và compatibility window, còn application team cập nhật client, test và deploy. Hoặc platform team nâng runtime baseline, còn từng application team phải nâng dependency hoặc sửa code không tương thích.

Không nên gọi toàn bộ hoạt động đó là “platform upgrade” rồi bỏ qua phần thay đổi consumer. Cần tách deliverable, owner và trạng thái của từng phía để biết nền tảng đã sẵn sàng nhưng consumer chưa migrate, hay consumer đã cập nhật nhưng platform rollout chưa hoàn tất.

## Phân loại thay đổi theo ranh giới tác động

Một change classification giúp xác định ai phê duyệt, cần test ở đâu và consumer phải làm gì.

| Loại thay đổi | Ví dụ | Owner chính | Tác động tới consumer |
| --- | --- | --- | --- |
| Internal platform implementation | Nâng cấp database operator nhưng giữ nguyên contract | Platform team | Có thể không cần thay đổi ứng dụng nếu behavior tương thích |
| Platform contract additive | Thêm field optional vào catalog API | Platform team | Consumer có thể dùng khi sẵn sàng; thường không bắt buộc migrate |
| Platform contract breaking | Xóa endpoint, đổi auth scope hoặc thay schema bắt buộc | Platform team quản lý migration; application team thực hiện update | Consumer cần thay đổi và xác minh trước deadline |
| Platform policy change | Bắt buộc workload identity hoặc giảm quyền mặc định | Platform/security owner | Consumer có thể cần cập nhật identity/config |
| Platform runtime baseline | Nâng phiên bản OS, Kubernetes hoặc language runtime được hỗ trợ | Platform team | Consumer phải kiểm tra compatibility, có thể cần rebuild/redeploy |
| Consumer application change | Nâng framework hoặc sửa business logic | Application team | Không nhất thiết thay đổi platform contract |
| Coordinated migration | Chuyển database endpoint, API version hoặc secret mechanism | Cả hai theo từng phần | Cần sequence, overlap và acceptance ở hai phía |
| Emergency mitigation | Thu hồi certificate bị lộ hoặc chặn API lỗi | Platform/security và service owner theo phạm vi | Có thể cần hành động khẩn cấp và exception ngắn hạn |

Một change request có thể chứa nhiều loại. Hãy chia thành work item theo owner và hệ thống thay đổi, rồi liên kết chúng bằng một migration/release record chung.

### Ma trận câu hỏi để phân loại

Khi nhận một yêu cầu, hãy hỏi:

1. Tài sản nào thay đổi: platform control plane, shared service, template, runtime hay application code?
2. Ai sở hữu tài sản và có quyền phê duyệt thay đổi?
3. Consumer contract nào có thể bị ảnh hưởng?
4. Thay đổi có backward-compatible không?
5. Consumer cần hành động gì: không cần làm gì, opt-in, config update, rebuild, code migration hay data migration?
6. Có thể rollout độc lập không, hay cần một thứ tự phối hợp?
7. Nếu thất bại, rollback thuộc về ai và có làm mất dữ liệu không?
8. Bằng chứng nào xác nhận nền tảng và consumer đã đạt trạng thái mục tiêu?

Nếu chưa xác định được owner hoặc contract bị ảnh hưởng, không nên gán change là “transparent” chỉ vì platform team dự định giữ nguyên API. Cần đánh giá behavior thực tế, giới hạn, permission và runtime dependency.

## Xác định các lớp contract giữa IDP và ứng dụng

Contract là thỏa thuận mà consumer có thể dựa vào khi sử dụng platform capability. Contract không chỉ là API schema; nó còn gồm semantics, giới hạn, bảo mật, availability, lifecycle và support.

| Lớp contract | Ví dụ | Thay đổi platform có thể ảnh hưởng |
| --- | --- | --- |
| API / SDK | Endpoint, request/response, error code, SDK behavior | API version, auth scope, pagination hoặc retry semantics |
| Service catalog | Service metadata, ownership, lifecycle và dependency schema | Required field, validation rule, ownership workflow |
| Template / golden path | File scaffold, pipeline, Dockerfile, IaC module | Template version, default runtime, build step, policy |
| Build / artifact | Builder image, package source, artifact format, provenance | Compiler, base image, signing, registry path |
| Runtime | Kubernetes version, node OS, ingress, service mesh | API deprecation, resource behavior, network policy |
| Shared services | Database, cache, queue, object storage | Endpoint, protocol, capacity, retention, backup hoặc auth |
| Identity / security | Workload identity, secret reference, certificate, RBAC | Token audience, role mapping, CA, credential delivery |
| Observability | Log schema, trace context, metric name, query API | Attribute, retention, sampling, alert routing |
| Operations / support | SLO, maintenance window, incident route, quota | Service tier, support hours, escalation hoặc limit |

Contract cần mô tả cả phần được bảo đảm và phần có thể thay đổi. Ví dụ platform có thể bảo đảm API endpoint ổn định trong một major version, nhưng không bảo đảm thứ tự field trong log message hoặc thời gian phản hồi của một dependency ngoài phạm vi SLO.

### Contract là hành vi, không chỉ là schema

Hai API có cùng JSON schema vẫn có thể không tương thích nếu một API thay đổi semantics: trước đây timeout trả `503`, nay trả `200` kèm trạng thái lỗi; trước đây operation idempotent, nay mỗi retry tạo resource mới; trước đây endpoint trả trạng thái sau khi rollout hoàn tất, nay chỉ trả khi controller nhận request.

Vì vậy, contract cần nêu:

- schema và type;
- meaning của field và status;
- authentication/authorization;
- error semantics và retryability;
- idempotency và consistency guarantees;
- quota, rate limit và timeout;
- lifecycle, retention và deprecation;
- SLO/support tier;
- versioning và compatibility policy.

### Phân biệt interface công khai và implementation nội bộ

Platform team có thể thay database provider, CI runner hoặc internal controller mà không yêu cầu consumer thay đổi nếu contract được giữ nguyên. Nhưng nếu consumer đang phụ thuộc vào chi tiết implementation không được hỗ trợ, thay đổi có thể làm lộ coupling ẩn.

Ví dụ, một ứng dụng tự gọi trực tiếp Kubernetes API để tìm secret do platform controller tạo, thay vì dùng secret reference contract được công bố. Dù platform không thay đổi contract chính thức, ứng dụng vẫn có thể bị ảnh hưởng khi implementation đổi. Đây là lý do cần ghi nhận unsupported dependency và giảm coupling thông qua API hoặc abstraction có owner.

## Version hóa platform capability và consumer dependency

Không phải mọi thành phần cần cùng một cách version hóa. Một IDP có thể quản lý version riêng cho API, template, runtime baseline, policy bundle, SDK và shared service offering.

### Version theo loại tài sản

| Tài sản | Cách version hóa gợi ý | Consumer cần theo dõi |
| --- | --- | --- |
| Platform API | Major/minor hoặc URL version | API version, SDK version, auth scope |
| Template/golden path | Immutable template release hoặc semantic version | Template version đã scaffold và version mới được hỗ trợ |
| SDK/CLI | Semantic version và compatibility matrix | Library/CLI version trong project |
| Runtime baseline | Supported version channel và lifecycle date | Runtime version của ứng dụng |
| Policy bundle | Policy revision và effective date | Rule áp dụng và exception |
| Shared service offering | Offering/profile version hoặc capability revision | Protocol, tier, quota, backup và endpoint |
| Build image | Immutable digest và release tag | Builder image trong pipeline |
| Deployment chart/module | Version và package digest | Chart/module reference của ứng dụng |

Version number chỉ có ý nghĩa khi có compatibility policy. Tăng minor không tự động chứng minh mọi thay đổi đều an toàn; một policy change có thể làm pipeline bị chặn dù API schema không đổi. Release notes phải mô tả behavior và consumer action.

### Tách version nền tảng khỏi version ứng dụng

Ví dụ một release có thể gồm:

```yaml
service: ledger-api
application:
  version: 2.4.1
  artifactDigest: sha256:app123...
platformDependencies:
  catalogApi: v2
  deploymentTemplate: 3.6.0
  runtimeBaseline: k8s-1.32
  observabilitySdk: 1.14.2
  databaseOffering: postgres-ha-v4
```

Application version `2.4.1` không đồng nghĩa platform version `3.6.0`. Một service có thể chạy application release mới trên platform baseline cũ nếu contract còn được hỗ trợ; ngược lại, platform có thể được nâng cấp trong khi application version giữ nguyên.

Dependency manifest nên được quản lý để platform team biết consumer nào sử dụng capability/version nào và application team biết platform contract nào đang được áp dụng. Không nên suy ra dependency chỉ từ repository name hoặc deployment label thiếu kiểm chứng.

## Compatibility: nền tảng thay đổi mà consumer vẫn hoạt động

Compatibility là khả năng giữ cho consumer hiện tại tiếp tục hoạt động khi platform capability thay đổi. Có nhiều chiều compatibility:

- **Backward compatibility:** platform version mới vẫn hỗ trợ consumer đang dùng contract cũ.
- **Forward compatibility:** consumer mới có thể hoạt động với platform version cũ trong phạm vi được thiết kế.
- **Behavioral compatibility:** semantics, error handling và timing không thay đổi ngoài cam kết.
- **Operational compatibility:** quota, SLO, backup, maintenance và support vẫn đáp ứng contract.
- **Security compatibility:** thay đổi identity, permission hoặc encryption không làm consumer mất quyền ngoài kế hoạch.
- **Data compatibility:** schema và format dữ liệu vẫn đọc/ghi được qua migration.

### Thay đổi additive và breaking

| Thay đổi | Thường là additive? | Điều kiện cần kiểm tra |
| --- | --- | --- |
| Thêm field optional | Có thể | Consumer bỏ qua field lạ; default behavior rõ |
| Thêm endpoint mới | Có thể | Không làm thay đổi route hoặc auth hiện tại |
| Thêm enum value | Không luôn | Consumer có xử lý giá trị chưa biết không? |
| Đổi field optional thành required | Thường breaking | Consumer cũ có gửi field không? |
| Xóa/rename field hoặc endpoint | Breaking | Cần migration và deprecation window |
| Thu hẹp quyền mặc định | Có thể breaking về vận hành | Consumer có identity/permission thay thế không? |
| Giảm quota/rate limit | Có thể breaking | Consumer usage có vượt ngưỡng mới không? |
| Đổi timeout/retry semantics | Có thể breaking về behavior | Client retry có tạo side effect không? |
| Nâng runtime major version | Có thể breaking | Dependency và application runtime có tương thích không? |
| Đổi log field/metric name | Breaking với consumer analytics/alert | Có alias hoặc dual-publish không? |

Thêm enum value thường bị xem là additive nhưng có thể làm consumer fail nếu client dùng exhaustive switch hoặc schema validation nghiêm ngặt. Cần contract test thực tế thay vì chỉ phân loại theo hình thức.

### Expand-and-contract

Với schema/API/data migration, một cách giảm rủi ro là mở rộng trước, chuyển consumer, rồi mới loại bỏ cấu trúc cũ:

1. **Expand:** platform hỗ trợ field/endpoint/schema mới đồng thời vẫn giữ phần cũ.
2. **Adopt:** consumer cập nhật để đọc/ghi theo contract mới.
3. **Verify:** đo adoption và xác nhận không còn consumer quan trọng phụ thuộc đường cũ.
4. **Contract:** platform bỏ field/endpoint/schema cũ sau thời hạn và approval.

Mô hình này hữu ích với catalog schema, API, database schema và log/metric field. Nó cần thời gian duy trì hai dạng dữ liệu và có thể tăng complexity tạm thời, nhưng giảm yêu cầu mọi consumer phải deploy đồng thời.

## Lập kế hoạch migration giữa platform và consumer

Một migration nên được quản lý như một chương trình thay đổi có owner, inventory, dependency và exit criteria. Platform release có thể hoàn tất trước khi tất cả consumer migrate; trạng thái đó cần được thể hiện rõ.

### Các bước migration

1. **Discover:** xác định capability, version và consumer đang sử dụng.
2. **Classify:** phân loại thay đổi, compatibility và mức độ ảnh hưởng.
3. **Plan:** xác định target version, deadline, sequence, support và rollback.
4. **Prepare:** phát hành docs, SDK/template, migration tooling, test fixture và environment thử nghiệm.
5. **Pilot:** chọn một số consumer đại diện để thử migration.
6. **Rollout:** cho phép consumer opt-in hoặc migrate theo wave.
7. **Verify:** kiểm tra runtime, contract test, adoption telemetry và error rate.
8. **Deprecate:** thông báo ngày ngừng hỗ trợ và chặn tạo consumer mới trên contract cũ nếu phù hợp.
9. **Retire:** loại bỏ implementation/contract cũ khi điều kiện hoàn tất được đáp ứng.
10. **Close:** lưu bằng chứng, xử lý exception còn lại và cập nhật catalog.

```mermaid
flowchart TD
    A[Platform change proposal] --> B[Identify contract and consumers]
    B --> C[Compatibility and risk assessment]
    C --> D[Publish target version and migration guide]
    D --> E[Pilot consumers]
    E --> F{Pilot passes?}
    F -->|No| G[Fix platform or migration tooling]
    G --> E
    F -->|Yes| H[Roll out by consumer waves]
    H --> I[Measure adoption and failures]
    I --> J{All critical consumers migrated?}
    J -->|No| K[Support, exception or remediation]
    K --> H
    J -->|Yes| L[Deprecate old contract]
    L --> M[Retire old version and close migration]
```

### Consumer inventory

Để quản lý migration, catalog hoặc dependency registry cần biết:

- service ID và owner team;
- platform capability được dùng;
- version hiện tại và version mục tiêu;
- môi trường đang sử dụng;
- runtime/SDK/template/CLI dependency;
- criticality và SLO;
- migration status và blocker;
- last observed usage và source evidence;
- exception/waiver và expiry;
- người chịu trách nhiệm cùng deadline.

Không nên dựa vào việc “không thấy traffic” để kết luận consumer không còn tồn tại. Một job định kỳ hoặc disaster recovery path có thể ít chạy nhưng vẫn quan trọng. Cần kết hợp catalog, deployment inventory, access logs, dependency metadata và xác nhận của owner.

### Migration record

Một record có thể mô tả thay đổi và trạng thái của từng consumer:

```yaml
apiVersion: platform.example/v1
kind: PlatformMigration
metadata:
  id: migration-catalog-api-v1-to-v2
spec:
  capability: service-catalog-api
  fromVersion: v1
  toVersion: v2
  changeClass: breaking
  announcedAt: "2026-12-01"
  deprecationAt: "2027-03-01"
  retirementAt: "2027-06-01"
  consumers:
    - serviceId: ledger-api
      ownerTeam: payments-platform
      status: planned
      targetVersion: v2
      dueDate: "2027-02-15"
  acceptance:
    contractTestsPassed: false
    runtimeVerified: false
```

Đây là ví dụ minh họa. Mốc ngày thực tế cần dựa trên policy và thông báo chính thức. Migration record nên lưu approval, evidence, exception và lịch sử trạng thái; không được tự đánh dấu consumer đã migrate chỉ vì đã tạo ticket.

## Release cadence và thứ tự triển khai

Platform team và application team có thể phát hành độc lập, nhưng cần phối hợp khi contract hoặc runtime dependency yêu cầu thứ tự. Tổ chức không nên ép mọi application release đi cùng platform release nếu không có dependency thực sự.

### Khi platform có thể rollout độc lập

Platform có thể triển khai độc lập khi:

- contract không đổi;
- thay đổi implementation đã được kiểm thử với consumer representative;
- rollback hoặc failover có thể thực hiện ở platform layer;
- không yêu cầu consumer đổi config, permission hoặc data format;
- telemetry đủ để phát hiện tác động.

Ví dụ nâng một internal controller patch version trong khi giữ API và behavior đã công bố. Dù vậy, vẫn cần canary và theo dõi vì implementation change có thể gây regression.

### Khi cần consumer chuẩn bị trước

Consumer cần thay đổi trước hoặc trong cửa sổ phối hợp khi:

- platform bỏ protocol, API hoặc runtime cũ;
- policy mới yêu cầu workload identity hoặc permission scope khác;
- database/queue endpoint hoặc authentication mechanism đổi;
- template/pipeline mới yêu cầu cấu trúc repository khác;
- runtime baseline không còn hỗ trợ dependency hiện tại;
- observability schema đổi làm dashboard/alert consumer bị ảnh hưởng.

Thứ tự migration nên dựa trên compatibility window. Ví dụ, platform phát hành API v2 trong khi giữ v1; consumer chuyển dần sang v2; chỉ sau khi adoption đạt tiêu chí mới retire v1.

### Maintenance window và release train

Một số thay đổi hạ tầng có thể yêu cầu maintenance window hoặc coordinated release train, đặc biệt khi có downtime, database failover, network cutover hoặc CA rotation. Release train có thể gom các thay đổi phụ thuộc vào một cửa sổ, nhưng không nên trở thành yêu cầu mặc định cho mọi thay đổi.

Thông báo cần nêu thời gian, service bị ảnh hưởng, consumer action, expected behavior, support contact và rollback plan. Nếu không có downtime dự kiến, vẫn cần thông báo khi thay đổi làm đổi policy, quota hoặc behavior có thể quan sát.

## Rollout platform change có kiểm soát

Platform team chịu trách nhiệm rollout thay đổi trên capability do mình vận hành. Rollout cần giới hạn blast radius và có điều kiện dừng.

### Các chiến lược rollout

| Chiến lược | Cách dùng | Cân nhắc |
| --- | --- | --- |
| Internal canary | Triển khai lên một cluster/tenant/service nội bộ trước | Chọn consumer đại diện và có telemetry |
| Ring rollout | Mở rộng theo ring: dev, non-critical, production | Giữ tiêu chí promotion nhất quán |
| Region/wave | Rollout từng region hoặc nhóm cluster | Theo dõi khác biệt network/data residency |
| Feature flag | Bật capability mới cho nhóm consumer chọn lọc | Flag cần owner, expiry và rollback |
| Dual-run | Chạy song song đường cũ và mới để so sánh | Cần kiểm soát side effect và dữ liệu |
| Blue-green control plane | Chuyển control plane version theo cutover | Cần compatibility và rollback rõ |

Canary nên bao gồm consumer có workload và pattern khác nhau, không chỉ chọn service dễ nhất. Nếu chỉ thử trên một ứng dụng đơn giản, lỗi ở consumer có traffic lớn hoặc dependency đặc biệt có thể bị bỏ sót.

### Điều kiện dừng và rollback

Trước rollout cần định nghĩa:

- health signals và baseline;
- error/latency threshold;
- controller reconciliation failure;
- provisioning success rate;
- API error rate và saturation;
- policy denial hoặc access regression;
- consumer support tickets;
- rollback trigger và decision owner.

Rollback platform có thể không đảo ngược mọi side effect. Ví dụ, migration database schema đã commit, credential đã rotate hoặc resource đã provision không thể luôn được khôi phục bằng cách deploy binary cũ. Cần phân biệt rollback code, rollback configuration và compensating action cho dữ liệu/tài nguyên.

### Compatibility test trước rollout

Platform team nên kiểm tra với consumer representative:

- API contract test và SDK integration test;
- template generation test và build test;
- runtime compatibility test;
- policy evaluation và identity test;
- migration/restore test nếu có data change;
- performance/load test cho shared service;
- rollback/failover rehearsal;
- upgrade từ version được hỗ trợ cũ nhất.

Consumer team cần cung cấp test scenario hoặc contract fixture khi ứng dụng có behavior đặc thù. Không thể kỳ vọng platform team biết mọi assumption nằm trong code consumer.

## Trách nhiệm của platform team và application team

Ranh giới trách nhiệm cần được ghi trong service catalog, platform support model và migration record.

| Hoạt động | Platform team | Application team |
| --- | --- | --- |
| Roadmap và version platform capability | Accountable, công bố lifecycle | Cung cấp nhu cầu và feedback |
| API/template/runtime contract | Thiết kế, version hóa, tài liệu hóa | Sử dụng theo contract và báo incompatibility |
| Platform implementation upgrade | Thực hiện, test và rollout | Tham gia pilot khi được chọn |
| Application code/config migration | Cung cấp guide/tooling và hỗ trợ | Thực hiện, test và release |
| Consumer inventory | Cung cấp catalog/telemetry và trạng thái | Xác nhận owner và dependency thực tế |
| Platform SLO và incident | Vận hành capability dùng chung | Escalate qua support path |
| Application SLO và incident | Hỗ trợ platform dependency | Chịu trách nhiệm ứng dụng và business behavior |
| Deprecation policy | Thông báo, compatibility window và retirement | Lập kế hoạch adoption và hoàn tất trước deadline |
| Exception/waiver | Đánh giá platform risk và kiểm soát expiry | Nêu lý do, owner và remediation plan |
| Final acceptance | Xác nhận platform contract/rollout | Xác nhận ứng dụng đã migrate và vận hành ổn định |

Security, data owner, architecture và SRE có thể là stakeholder/approver bổ sung tùy thay đổi. Không nên đẩy toàn bộ quyết định rủi ro sang platform team nếu thay đổi thuộc business data hoặc application behavior.

### RACI mẫu cho platform deprecation

| Công việc | Platform owner | Application owner | Security/Architecture | IDP operations |
| --- | --- | --- | --- | --- |
| Đề xuất deprecation | A/R | C | C | I |
| Impact analysis | R | R | C | C |
| Phê duyệt lifecycle date | A | C | C theo rủi ro | I |
| Phát hành migration guide/tooling | A/R | C | C | R |
| Migrate application | C | A/R | C | I |
| Verify consumer adoption | R | R | I | C |
| Retire old platform contract | A/R | C | C | R |
| Close exceptions | A theo platform | A theo application | C/approve | R theo workflow |

RACI cần điều chỉnh theo tổ chức. Mỗi work item cần một accountable owner rõ; không để nhiều nhóm cùng “chịu trách nhiệm” nhưng không ai có quyền quyết định.

## Quản lý deprecation và retirement

Deprecation thông báo một capability/version sẽ ngừng được khuyến nghị hoặc hỗ trợ sau một mốc; retirement là thời điểm capability cũ bị ngừng. Hai bước này cần phân biệt để consumer có thời gian chuyển đổi.

### Deprecation policy

Thông báo deprecation nên có:

- capability và version bị ảnh hưởng;
- lý do và rủi ro nếu tiếp tục dùng;
- version thay thế và compatibility notes;
- consumer inventory/owner được xác định;
- ngày thông báo, ngày deprecation và ngày retirement;
- migration guide, tooling và test fixture;
- support channel và office hour;
- cách xin exception, approver và expiry;
- tiêu chí xác nhận migration hoàn tất.

Thời gian chuyển đổi phụ thuộc mức độ ảnh hưởng, criticality và độ phức tạp. Không nên dùng một khoảng thời gian cố định cho mọi API, runtime và security policy. Với lỗ hổng nghiêm trọng, thời gian có thể ngắn hơn và cần emergency mitigation; với breaking API không có rủi ro khẩn cấp, cần compatibility window đủ để consumer release.

### Exception không phải trạng thái vĩnh viễn

Consumer chưa thể migrate có thể xin exception với lý do, owner, risk acceptance, compensating controls và ngày hết hạn. Exception phải được review và không nên tự động gia hạn. Nếu một service critical cần thêm thời gian, platform team có thể lập migration plan cụ thể cùng application owner.

### Khi nào được retire?

Trước retirement cần xác minh:

- consumer inventory đã đủ coverage;
- critical consumer đã migrate hoặc exception được phê duyệt;
- telemetry không còn usage hợp lệ trên version cũ trong cửa sổ quan sát;
- fallback/rollback plan đã hết nhu cầu hoặc được cập nhật;
- documentation, SDK, template và portal không còn hướng dẫn đường cũ;
- support/on-call biết thời điểm và cách xử lý;
- audit và migration evidence được lưu.

Không nên chỉ dựa trên một khoảng thời gian không thấy request để retire endpoint nếu consumer có batch job hiếm chạy, disaster recovery hoặc seasonal workload. Cần owner xác nhận và kiểm tra các path ít hoạt động.

## Ví dụ end-to-end: nâng runtime baseline của ledger-api

Platform team thông báo runtime baseline Kubernetes/node image mới. Một số API cũ sẽ bị loại bỏ và workload cần cập nhật manifest. `ledger-api` đang chạy trên baseline cũ và dùng template version `3.2.0`.

1. **Platform proposal:** platform team công bố runtime baseline mới, lý do, compatibility matrix và ngày retirement của baseline cũ.
2. **Consumer discovery:** IDP catalog liệt kê service đang chạy cluster/version cũ, owner team và criticality.
3. **Impact assessment:** platform team kiểm tra API deprecation, node/runtime behavior; application team kiểm tra Helm chart, probe, volume, sidecar và dependency.
4. **Migration tooling:** platform team phát hành template `3.6.0`, policy validation và test environment mới.
5. **Pilot:** một service non-critical nâng template, deploy staging và chạy contract/runtime tests.
6. **Application update:** `payments-platform` sửa manifest và dependency, build artifact mới nếu cần; application version được tăng riêng.
7. **Canary:** platform team nâng một cluster/ring, theo dõi provisioning, rollout, latency và error; application team kiểm tra health của `ledger-api`.
8. **Wave rollout:** các service được nâng theo criticality và dependency; migration status được cập nhật trong catalog.
9. **Deprecation:** baseline cũ chỉ còn được hỗ trợ trong thời hạn công bố; service chưa migrate có owner, exception và deadline.
10. **Retirement:** khi consumer coverage đạt tiêu chí, platform team loại bỏ baseline cũ; application team xác nhận workload đang chạy baseline mới.
11. **Close:** release record lưu platform version, application version, runtime observed state, test evidence và exception đã đóng.

Trong ví dụ này, platform team sở hữu runtime baseline và rollout cluster; application team sở hữu thay đổi manifest/dependency của `ledger-api`. Việc cluster đã nâng cấp không có nghĩa ứng dụng đã migrate, và việc ứng dụng đã build thành công không chứng minh workload production đang chạy baseline mới. Cần xác minh cả hai trạng thái.

## Đo lường hiệu quả versioning và evolution

| Nhóm | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Platform release | Change failure rate, rollout success, rollback rate | Đánh giá chất lượng platform change |
| Compatibility | Consumer test pass rate, breaking change incidents | Đánh giá contract stability |
| Adoption | Tỷ lệ consumer dùng version được hỗ trợ | Biết mức độ áp dụng platform release |
| Migration | Time to migrate, overdue consumer count | Đánh giá khả năng chuyển đổi |
| Deprecation | Usage trên version cũ, exception count/age | Xác định readiness để retire |
| Runtime | Desired/observed version drift | Kiểm tra trạng thái thực tế |
| Developer experience | Time to adopt, support tickets, migration effort | Đánh giá mức dễ sử dụng và thay đổi |
| Reliability | Consumer incident sau platform release | Phát hiện regression lan sang ứng dụng |
| Governance | Tỷ lệ change có owner, impact assessment và rollback plan | Đo chất lượng quy trình |

Không tối ưu riêng tốc độ platform release hoặc số consumer đã nâng version. Một platform release nhanh nhưng tạo nhiều incident sẽ làm giảm niềm tin. Một deprecation kéo dài không có deadline khiến chi phí duy trì tăng. Cần xem đồng thời compatibility, adoption, reliability và developer effort.

## Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Gộp platform version với application version | Không rõ thành phần nào thay đổi và ai chịu trách nhiệm | Version riêng cho platform capability và app release |
| Coi mọi platform change là transparent | Consumer bị ảnh hưởng bởi behavior, limit hoặc permission | Contract-level impact assessment |
| Bắt mọi ứng dụng release cùng lúc | Tăng coupling và làm chậm delivery | Compatibility window và rollout theo wave |
| Platform đổi contract nhưng không inventory consumer | Consumer cũ bị bỏ sót | Catalog/dependency inventory và owner confirmation |
| Chỉ test platform với một ứng dụng đơn giản | Không phát hiện pattern đặc thù của consumer | Consumer representative và contract test đa dạng |
| Bỏ qua application migration | Platform đã nâng nhưng workload vẫn dùng baseline cũ | Track trạng thái platform và consumer riêng |
| Deprecation không có deadline | Version cũ tồn tại vô thời hạn | Announce, deprecate, exception expiry và retirement gate |
| Retire chỉ dựa vào không thấy traffic | Batch/DR/seasonal consumer bị phá vỡ | Inventory, owner sign-off và observation window |
| Rollback chỉ nghĩ tới binary | Data/schema/credential side effect không thể đảo ngược | Compensating action và migration-specific recovery |
| Exception không có owner/expiry | Nợ kỹ thuật và rủi ro kéo dài | Risk owner, control, deadline và periodic review |
| Không ghi observed runtime version | Portal báo version mong muốn như thể đã chạy | Lấy observed state từ runtime control plane |
| Không công bố consumer action | Developer phải tự suy đoán migration | Release note, guide, example và support path |

## Checklist trước khi phát hành platform change

Platform team nên xác nhận:

- change được phân loại là implementation, additive, breaking, policy, runtime hay coordinated migration;
- owner và approver của platform capability được xác định;
- contract và consumer impact được phân tích theo field/behavior;
- consumer inventory có owner, version và criticality;
- compatibility matrix và test scenario bao phủ consumer đại diện;
- migration guide, tooling, template/SDK mới và release note sẵn sàng;
- rollout ring, canary signal, stop condition và rollback/compensating action rõ;
- deprecation/retirement date và exception policy được công bố;
- dashboard theo dõi adoption, drift, incident và consumer failure;
- support team và escalation path sẵn sàng.

Application team nên xác nhận:

- platform dependency và version đang dùng được ghi nhận;
- application code/config/data compatibility đã được đánh giá;
- migration được thực hiện trong repository và release của ứng dụng;
- contract/integration/runtime test đã đạt;
- deployment thực tế được xác minh từ observed state;
- SLO và business behavior không bị suy giảm;
- exception có owner/expiry nếu chưa migrate;
- runbook và dependency manifest được cập nhật.

Phân biệt cập nhật nền tảng với cập nhật ứng dụng giúp mỗi thay đổi có đúng owner và cách kiểm chứng. Platform team chịu trách nhiệm về capability, contract và rollout của nền tảng; application team chịu trách nhiệm áp dụng contract vào code/config và xác nhận ứng dụng vận hành đúng. Khi version được quản lý riêng, consumer được inventory, compatibility được kiểm tra và migration có lộ trình, IDP có thể tiến hóa liên tục mà không buộc mọi ứng dụng thay đổi đồng thời hoặc làm mất khả năng truy vết khi xảy ra sự cố.
