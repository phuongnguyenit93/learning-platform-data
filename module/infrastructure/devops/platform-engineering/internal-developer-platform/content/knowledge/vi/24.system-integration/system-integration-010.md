# Quản lý plugin theo vòng đời và trách nhiệm hỗ trợ rõ ràng

Internal Developer Platform (IDP) thường tích hợp với nhiều hệ thống bên ngoài và hệ thống nội bộ: Git provider, CI/CD, container registry, cloud provider, Kubernetes, secrets manager, observability, ticketing, identity provider và service catalog. Plugin hoặc integration adapter giúp IDP giao tiếp với các hệ thống này qua contract thống nhất. Tuy nhiên, một plugin chỉ thực sự hữu ích khi có owner, phạm vi hỗ trợ, cách cập nhật, cách xử lý sự cố và kế hoạch kết thúc vòng đời rõ ràng.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Plugin mở rộng năng lực của sản phẩm, nhưng cũng tạo thêm phụ thuộc, quyền truy cập và bề mặt vận hành. Bài viết trình bày cách quản lý plugin từ đề xuất, đánh giá, onboarding, phát hành, vận hành, nâng cấp đến deprecation và retirement; đồng thời phân định trách nhiệm giữa đội nền tảng, đội sở hữu plugin, nhà cung cấp và nhóm tiêu thụ.

## 1. Plugin trong IDP là gì?

Plugin là một thành phần tích hợp có contract được xác định để kết nối IDP với một hệ thống hoặc cung cấp một năng lực bổ sung. Plugin có thể là adapter gọi API, controller, webhook handler, workflow action, provider cấp phát tài nguyên hoặc extension cho giao diện catalog.

Ví dụ:

- Git provider plugin tạo repository, branch protection và pull request.
- CI/CD plugin khởi chạy pipeline và đọc trạng thái build.
- Cloud provider plugin cấp network, database hoặc compute resource.
- Kubernetes integration theo dõi workload và trạng thái runtime.
- Secrets manager plugin tạo secret reference và policy cho workload identity.
- Observability plugin đăng ký dashboard, alert và liên kết runbook.
- Ticketing plugin tạo change request hoặc incident record.

Plugin thường được quản lý như một sản phẩm kỹ thuật có phiên bản, dependency, quyền truy cập, cấu hình, tài liệu, owner và support model. Không nên xem plugin chỉ là một đoạn code cài vào hệ thống.

### 1.1. Phân biệt plugin, integration và connector

Các tổ chức có thể dùng những tên gọi này khác nhau. Trong bài viết:

| Khái niệm | Ý nghĩa |
|---|---|
| Integration | Quan hệ tích hợp giữa IDP và một hệ thống hoặc capability |
| Plugin | Gói triển khai cụ thể thực hiện một hoặc nhiều integration contract |
| Connector/adapter | Thành phần giao tiếp với API/protocol cụ thể của hệ thống đích |
| Provider | Thành phần cung cấp resource hoặc operation cho IDP, ví dụ cloud provider |
| Extension | Phần mở rộng UI, workflow hoặc metadata mà IDP có thể nạp |

Một plugin có thể chứa nhiều connector hoặc extension. Điều quan trọng là contract và ownership rõ ràng, không phải tên gọi.

### 1.2. Plugin không đồng nghĩa với quyền truy cập không giới hạn

Plugin có thể cần quyền đọc repository, tạo cloud resource hoặc đọc secret metadata. Quyền đó phải được giới hạn theo capability, tenant, project và environment. Việc cài plugin không nên tự động cấp quyền quản trị toàn bộ hệ thống đích.

## 2. Vì sao cần quản lý plugin theo vòng đời?

Plugin tạo ra giá trị khi giảm thao tác thủ công và chuẩn hóa trải nghiệm developer. Nếu thiếu quản trị, chúng có thể trở thành thành phần không rõ owner, dùng API cũ, giữ credential quá lâu hoặc ngừng hoạt động mà không ai biết cần liên hệ ai.

### 2.1. Rủi ro khi plugin không có vòng đời

- Plugin không còn tương thích sau khi API của hệ thống đích thay đổi.
- Credential hoặc token của plugin có quyền quá rộng và không được rotate.
- Plugin lỗi làm workflow tạo service hoặc deploy bị treo.
- Không rõ đội nào chịu trách nhiệm khi lỗi xuất phát từ IDP, plugin hay hệ thống đích.
- Plugin cũ tiếp tục được cài cho project mới dù đã có giải pháp thay thế.
- Nhà cung cấp dừng hỗ trợ nhưng IDP vẫn phụ thuộc vào phiên bản đó.
- Plugin có dependency dễ bị tấn công nhưng không có quy trình cập nhật.
- Consumer không biết cần migration gì khi plugin bị deprecate.

### 2.2. Mục tiêu quản lý lifecycle

Quản lý lifecycle giúp tổ chức biết plugin nào được phép dùng, ai sở hữu, đang hỗ trợ phiên bản nào, có quyền gì, sức khỏe ra sao và sẽ được thay thế thế nào. Nó cũng giúp developer chọn được integration đã được kiểm tra và có support route rõ.

### 2.3. Plugin là một sản phẩm nội bộ

Plugin nên có product owner hoặc technical owner, roadmap, tài liệu, version policy, support model và metrics. Khi plugin được dùng bởi nhiều team, thay đổi của nó có thể ảnh hưởng đến nhiều golden paths. Vì vậy, phát hành plugin cần quản lý blast radius như một thay đổi nền tảng.

## 3. Mô hình ownership và trách nhiệm

Trách nhiệm cần được phân định ở ít nhất bốn lớp: IDP core, plugin, hệ thống đích và consumer. Khi sự cố xảy ra, người dùng cần biết ai điều phối và bằng chứng nào được chuyển giữa các nhóm.

### 3.1. Các vai trò

| Vai trò | Trách nhiệm chính |
|---|---|
| IDP product/platform owner | Roadmap, tiêu chuẩn plugin, catalog, runtime plugin và trải nghiệm tích hợp |
| Plugin owner | Contract, code, version, cấu hình, tài liệu, kiểm thử và vận hành plugin |
| Integration/platform operations | Runtime, queue, network, credential plumbing, monitoring và incident coordination |
| Target system owner | Availability, API, quota, permission và thay đổi của hệ thống đích |
| Security owner | Threat review, scope quyền, secret handling, vulnerability và exception policy |
| Consumer team | Cấu hình plugin cho service/project và sử dụng capability đúng contract |
| External vendor/provider | Hỗ trợ sản phẩm hoặc API theo hợp đồng dịch vụ đã ký |

Một nhóm có thể đảm nhiệm nhiều vai trò, nhưng owner của từng trách nhiệm cần được ghi rõ trong catalog hoặc support documentation.

### 3.2. Ranh giới trách nhiệm theo tình huống

Ví dụ Git provider plugin không tạo được repository:

- IDP platform owner kiểm tra request có đến đúng plugin runtime không.
- Plugin owner kiểm tra mapping input, API client và xử lý lỗi.
- Git provider owner kiểm tra availability, quota, permission và API behavior.
- Consumer team xác nhận project metadata, namespace và entitlement.

Một incident có thể cần nhiều nhóm phối hợp. Cần một incident owner điều phối, tránh yêu cầu developer tự xác định chính xác tầng lỗi trước khi được hỗ trợ.

### 3.3. RACI tham khảo

| Hoạt động | IDP platform | Plugin owner | Target system owner | Consumer |
|---|---|---|---|---|
| Plugin contract và SDK | Accountable | Responsible | Consulted | Informed |
| Plugin implementation | Consulted | Responsible | Consulted | Informed |
| Plugin runtime | Accountable/Responsible theo mô hình | Responsible cho logic plugin | Informed | Informed |
| API availability của hệ thống đích | Informed | Consulted | Accountable/Responsible | Informed |
| Credential scope và policy | Accountable về guardrail | Responsible triển khai | Consulted | Responsible về cấu hình consumer |
| Incident phân loại ban đầu | Accountable điều phối | Responsible điều tra plugin | Consulted | Cung cấp impact/context |
| Plugin upgrade/deprecation | Accountable governance | Responsible migration | Consulted | Responsible adoption |

RACI phải được điều chỉnh theo tổ chức. Không dùng bảng này để né trách nhiệm; cần có người nhận incident và cập nhật tiến độ cho consumer.

## 4. Support contract cho plugin

Một plugin được đánh dấu supported cần có cam kết hỗ trợ cụ thể. Nhãn “được hỗ trợ” không nên chỉ có nghĩa code còn chạy hoặc repository chưa archive.

### 4.1. Thành phần support contract

- Plugin owner và nhóm trực tiếp tiếp nhận ticket.
- Kênh hỗ trợ: portal, ticket queue, chat channel hoặc on-call.
- Giờ hỗ trợ, múi giờ và ngày nghỉ.
- Severity model và response target.
- Phạm vi xử lý: plugin code, integration contract, runtime hay vendor escalation.
- Những phần phụ thuộc bên ngoài và cách chuyển tiếp.
- Runbook, dashboard và trạng thái service health.
- Phiên bản được hỗ trợ và chính sách security patch.
- Quy trình thông báo maintenance, breaking change và deprecation.
- Điều kiện support kết thúc.

### 4.2. Response target và resolution target

Response target là thời gian mục tiêu để xác nhận và bắt đầu xử lý. Resolution target là mục tiêu khôi phục hoặc giải quyết. Hai chỉ số không giống nhau. Plugin owner có thể phản hồi trong một khoảng thời gian nhưng không thể kiểm soát thời gian khắc phục nếu nguyên nhân nằm ở API vendor hoặc cloud provider.

Nên công bố rõ điều nào là cam kết, điều nào là mục tiêu vận hành nội bộ và điều nào phụ thuộc nhà cung cấp bên ngoài.

### 4.3. Support tier minh họa

| Tier | Phạm vi | Hình thức hỗ trợ |
|---|---|---|
| Community/Best effort | Plugin thử nghiệm hoặc capability không critical | Tài liệu, issue tracker, phản hồi theo khả năng |
| Standard | Plugin được dùng trong golden path thông thường | Ticket queue, giờ làm việc, escalation theo severity |
| Critical integration | Plugin ảnh hưởng nhiều dịch vụ hoặc luồng production trọng yếu | On-call/escalation theo lịch, incident coordination và change communication |

Không công bố 24/7 nếu không có lịch trực, runbook và năng lực thực tế. Tier phải phản ánh khả năng vận hành đã được tổ chức chuẩn bị.

### 4.4. Phân biệt hỗ trợ plugin với hỗ trợ hệ thống đích

Plugin owner chịu trách nhiệm adapter và contract trong phạm vi của mình. Target system owner hoặc vendor chịu trách nhiệm dịch vụ gốc. Ví dụ, plugin có thể xử lý retry đúng nhưng Git provider đang outage; người dùng vẫn cần một support path duy nhất để được điều phối đến nhóm phù hợp.

## 5. Catalog plugin và metadata bắt buộc

Plugin catalog giúp platform team và consumer khám phá plugin, đánh giá khả năng tương thích và hiểu mức hỗ trợ.

### 5.1. Metadata của plugin

| Nhóm metadata | Trường gợi ý |
|---|---|
| Identity | Plugin ID, tên, mô tả, domain, version |
| Ownership | Product owner, technical owner, support team, contact route |
| Lifecycle | Draft, preview, supported, deprecated, retiring, retired, suspended |
| Compatibility | IDP version, API version, runtime, target system/version |
| Capability | Operation, resource type, event hoặc UI extension được cung cấp |
| Dependencies | Plugin dependency, SDK, target API, external service |
| Security | Permission scopes, identity type, secret references, data classification |
| Operations | Health endpoint, dashboard, logs, SLO, runbook |
| Support | Support tier, hours, response target, escalation |
| Release | Release notes, changelog, artifact digest, signature/provenance |
| Lifecycle dates | Preview date, support start, deprecation date, retirement date |

### 5.2. Plugin descriptor minh họa

```yaml
apiVersion: platform.example.io/v1
kind: Plugin
metadata:
  id: git-provider
  name: Git Provider Integration
  version: 2.4.0
  owner: team-developer-platform
  supportTeam: team-platform-integrations
  lifecycle: supported
spec:
  capability:
    - repository.create
    - repository.configure-protection
    - pull-request.create
  compatibility:
    idpApi: "v3"
    pluginRuntime: "2.x"
    targetApi: "git-provider-api-v2"
  permissions:
    - repository:write
    - pull-request:write
  dependencies:
    - platform-plugin-sdk: "^3.2"
  operations:
    healthCheck: /health/ready
    dashboardRef: plugin-git-provider
    runbookRef: git-provider-plugin-operations
  support:
    tier: standard
    channel: platform-integrations-queue
    hours: business-hours
  lifecycleDates:
    supportedSince: "2026-06-01"
```

Đây là descriptor minh họa, không phải schema bắt buộc của một sản phẩm cụ thể. Secret value không được đặt trong descriptor; chỉ lưu identity binding hoặc secret reference có scope.

### 5.3. Metadata phải có owner và thời điểm cập nhật

Compatibility matrix, support route và lifecycle dates cần được duy trì. Catalog entry không được xem là đáng tin chỉ vì tồn tại. Nên theo dõi ngày xác nhận gần nhất và yêu cầu owner review khi target API hoặc IDP runtime thay đổi.

## 6. Các trạng thái vòng đời plugin

Lifecycle state giúp xác định plugin có được cài mới, dùng trong production, nâng cấp hoặc cần migration hay không.

| Trạng thái | Ý nghĩa | Quyền sử dụng |
|---|---|---|
| `draft` | Đang phát triển hoặc đánh giá nội bộ | Chỉ nhóm owner/tester được phép |
| `preview` | Cho phép thử nghiệm có giới hạn | Chỉ project/team được chọn; không cam kết production support đầy đủ |
| `supported` | Được phê duyệt để sử dụng chính thức | Có thể dùng theo compatibility và support contract |
| `deprecated` | Không khuyến nghị cài mới; đang có phương án thay thế | Consumer hiện hữu được migration theo thời hạn |
| `retiring` | Đóng onboarding và đang di chuyển consumer | Chỉ duy trì vận hành trong phạm vi migration |
| `retired` | Đã kết thúc cung cấp | Không cài mới hoặc gọi operation; metadata lịch sử được giữ theo policy |
| `suspended` | Tạm ngừng do sự cố hoặc rủi ro | Không tạo integration mới; operation có thể bị giới hạn hoặc dừng |

### 6.1. Promotion từ preview sang supported

Trước khi đánh dấu supported, cần có:

- Contract và compatibility được kiểm thử.
- Owner và support route xác nhận.
- Security review và permission scope được chấp thuận.
- Runbook, dashboard, health check và alert.
- Release artifact có version, provenance và rollback plan.
- Tài liệu onboarding và giới hạn sử dụng.
- Kế hoạch xử lý dependency hoặc target API outage.

### 6.2. Suspended là trạng thái vận hành khác deprecated

Deprecated là quyết định vòng đời có kế hoạch. Suspended thường là phản ứng tạm thời khi plugin có lỗ hổng, lỗi nghiêm trọng, credential compromise hoặc hành vi không an toàn. Cần nêu rõ consumer hiện hữu có thể tiếp tục đọc trạng thái hay mọi operation đã bị khóa.

## 7. Onboarding và cài đặt plugin

Onboarding cần xác minh plugin, quyền và cấu hình trước khi mở capability cho consumer.

### 7.1. Quy trình onboarding

1. Consumer tìm plugin trong catalog và xem capability, support tier, compatibility.
2. Owner xác định use case, service/project và environment.
3. IDP kiểm tra plugin đang `supported` hoặc preview được phép.
4. Security policy đánh giá permission scope và data access.
5. Credential/identity được cấp theo least privilege.
6. Plugin được cấu hình endpoint, tenant/project và secret reference.
7. Health check xác minh kết nối với target system.
8. Smoke test chạy operation ít rủi ro.
9. Catalog ghi installation ID, owner, version, configuration reference và support route.
10. Consumer nhận tài liệu, dashboard, runbook và trạng thái integration.

### 7.2. Không dùng credential của người cài làm credential runtime

Người cài plugin có thể đăng nhập bằng danh tính cá nhân để authorize setup. Plugin runtime nên dùng service principal/workload identity riêng với scope và lifecycle độc lập. Khi người cài rời tổ chức, plugin không được mất khả năng vận hành hoặc tiếp tục dùng token cá nhân của họ.

### 7.3. Cấu hình và secret

Plugin descriptor chỉ khai báo loại credential cần thiết và secret reference. Secret value lưu trong secrets manager. Không ghi token vào plugin config plaintext, log, URL hoặc deployment manifest. Cần phân tách credential theo environment và tenant.

### 7.4. Kiểm tra permission trước khi enable

Nếu plugin yêu cầu quyền rộng hơn capability được công bố, không nên tự động chấp nhận. So sánh scope thực tế với contract; nếu provider chỉ hỗ trợ token có quyền rộng, cần đánh giá compensating controls, tenant isolation và risk owner trước khi cho phép.

## 8. Compatibility và contract giữa plugin với IDP

Plugin phụ thuộc vào API, SDK, event schema và runtime của IDP. Thay đổi một phía có thể làm integration lỗi dù plugin code không đổi.

### 8.1. Compatibility matrix

Nên theo dõi ít nhất:

- IDP core version.
- Plugin SDK/runtime version.
- Plugin version.
- Target system API/version.
- Authentication mechanism và permission scope.
- Event/schema version.
- Runtime platform hoặc language version nếu có.

Một plugin có thể tương thích với IDP API v3 nhưng không tương thích target API v1. Catalog cần thể hiện các chiều này riêng.

### 8.2. API contract và backward compatibility

Contract nên xác định input/output schema, error code, timeout, retry semantics, idempotency, pagination, rate limit và authorization. Thay đổi additive thường dễ tương thích hơn breaking change, nhưng thêm field bắt buộc hoặc đổi semantics vẫn có thể phá consumer.

### 8.3. Versioning

Có thể dùng semantic versioning:

- Patch: sửa lỗi tương thích ngược, không đổi contract.
- Minor: bổ sung capability hoặc field tùy chọn tương thích ngược.
- Major: breaking change hoặc thay đổi semantics cần migration.

Không phải mọi plugin đều bắt buộc dùng SemVer, nhưng version policy phải nói rõ mức độ tương thích. Plugin cần pin dependency và ghi changelog.

### 8.4. Contract testing

Consumer-driven contract tests giúp kiểm tra plugin vẫn đáp ứng yêu cầu của IDP và target system. Có thể dùng mock server, sandbox hoặc provider test environment. Test cần bao gồm success, permission denied, timeout, rate limit, duplicate request và response schema change.

### 8.5. Deprecation của API hệ thống đích

Nếu vendor công bố API sắp hết hỗ trợ, plugin owner cần đánh giá phiên bản bị ảnh hưởng, lên kế hoạch nâng cấp và thông báo consumer. Không đợi đến khi endpoint bị tắt mới bắt đầu xử lý.

## 9. Bảo mật và ranh giới quyền của plugin

Plugin là một thành phần có thể hành động thay mặt consumer. Nó cần được bảo vệ như một workload có quyền truy cập hệ thống khác.

### 9.1. Least privilege

- Cấp scope theo operation thực sự cần.
- Tách read/write/admin nếu target system hỗ trợ.
- Phân tách identity theo plugin và environment.
- Giới hạn tenant/project/resource.
- Không dùng token quản trị toàn cục cho workflow thông thường.
- Thu hồi credential khi plugin bị suspended hoặc retired.

### 9.2. Secret handling

Secret được lưu trong secrets manager và truy cập bằng workload identity. Plugin chỉ nhận giá trị trong runtime cần thiết. Không log request/response chứa credential; không đưa secret vào exception message hoặc telemetry attributes.

### 9.3. Isolation và execution boundary

Nếu plugin chạy code do bên thứ ba cung cấp, cần đánh giá sandbox, network egress, filesystem, process permission và runtime isolation. Plugin không nên có quyền đọc file hoặc secret của plugin khác. Có thể chạy plugin trong process/container riêng với resource limit và policy network.

### 9.4. Supply chain của plugin

Plugin artifact cần có source, build provenance, dependency inventory/SBOM, signature và vulnerability scanning theo policy. Chỉ nạp artifact từ registry hoặc publisher đã được xác minh. Việc plugin xuất hiện trong catalog không tự chứng minh artifact an toàn.

### 9.5. Review permission khi nâng cấp

Phiên bản mới có thể yêu cầu scope bổ sung. Upgrade workflow cần hiển thị permission diff và yêu cầu approval nếu quyền tăng. Không tự động cấp scope mới chỉ vì plugin version đã được nâng.

## 10. Health, SLO và quan sát plugin

Plugin có thể không hoạt động dù IDP core vẫn khỏe. Cần đo sức khỏe riêng của plugin và tách lỗi plugin khỏi lỗi target system.

### 10.1. Health checks

Có thể có ba mức:

- **Liveness:** plugin process còn hoạt động và event loop không bị kẹt.
- **Readiness:** plugin sẵn sàng nhận operation, config và dependency cần thiết đã nạp.
- **Dependency health:** target API hoặc credential provider có thể truy cập hay không.

Không nên restart plugin chỉ vì target system tạm thời outage nếu process vẫn khỏe và có thể retry. Liveness/readiness cần phản ánh đúng điều kiện của plugin.

### 10.2. Chỉ số vận hành

| Mục tiêu | Chỉ số gợi ý |
|---|---|
| Availability | Tỷ lệ operation thành công, plugin readiness và downtime |
| Latency | p50/p95/p99 theo operation |
| Reliability | Timeout, retry, rate limit, error rate và duplicate operation |
| Dependency | Target API availability, latency và quota usage |
| Capacity | Queue depth, worker saturation, concurrency và backlog age |
| Security | Authentication failure, permission denial, secret access anomaly |
| Adoption | Số installation active, service/consumer sử dụng và operation volume |
| Lifecycle | Version distribution, outdated installation, deprecation migration progress |

### 10.3. SLO theo capability

Một plugin có nhiều operation với mức quan trọng khác nhau. Ví dụ `repository.create` có thể cần availability cao hơn operation đồng bộ metadata không khẩn cấp. Nên định nghĩa SLI/SLO theo capability và measurement window, đồng thời nêu rõ lỗi target system có được tính vào plugin SLO hay được phân loại riêng.

### 10.4. Correlation và traceability

Mỗi operation nên gắn `pluginId`, plugin version, installation ID, consumer service ID, target system, operation ID và correlation ID. Log/trace giúp phân biệt lỗi ở IDP gateway, plugin handler, credential provider hay target API. Không ghi secret hoặc payload nhạy cảm.

## 11. Support workflow và xử lý sự cố

Consumer cần một điểm bắt đầu rõ ràng để báo lỗi. Sau khi nhận incident, support team điều phối theo ranh giới kỹ thuật.

### 11.1. Quy trình tiếp nhận

1. Consumer tạo ticket hoặc incident từ plugin detail page.
2. Form tự đính kèm plugin ID/version, installation ID, operation ID, service/environment và timestamp.
3. Support triage kiểm tra health, recent changes và dependency status.
4. Plugin owner xác định lỗi ở adapter/contract/config.
5. Target system owner/vendor được mời nếu có bằng chứng lỗi ở hệ thống đích.
6. Incident owner thông báo impact, workaround và ETA theo khả năng.
7. Sau khôi phục, ghi root cause, follow-up và cập nhật runbook.

### 11.2. Severity model

| Mức | Ví dụ | Phản ứng tham khảo |
|---|---|---|
| Critical | Plugin gây gián đoạn provisioning/deployment trên diện rộng hoặc có compromise | Incident coordination, escalation theo on-call |
| High | Một capability quan trọng lỗi với nhiều consumer, có workaround hạn chế | Ưu tiên cao, thông báo consumer bị ảnh hưởng |
| Medium | Một số operation lỗi hoặc degradation có workaround | Ticket theo support target |
| Low | Lỗi tài liệu, UI hoặc tính năng không critical | Backlog/maintenance release |

Severity phải xét impact và phạm vi, không chỉ dựa vào exception hoặc HTTP status code.

### 11.3. Phân loại lỗi

- **IDP core:** authentication, routing, queue hoặc plugin host.
- **Plugin:** mapping, retry, transformation, contract hoặc code bug.
- **Configuration:** endpoint, tenant, permission, feature flag hoặc secret reference sai.
- **Target system:** API outage, quota, provider change hoặc service degradation.
- **Consumer:** input không hợp lệ, entitlement thiếu hoặc sử dụng capability ngoài contract.
- **Security:** credential compromise, permission escalation hoặc artifact integrity failure.

Một lỗi có thể thuộc nhiều lớp. Không nên từ chối ticket chỉ vì chưa xác định được root cause; triage là trách nhiệm của support workflow.

### 11.4. Workaround và giới hạn

Workaround cần nêu rõ tác động, thời hạn và rủi ro. Ví dụ, tạm dùng API trực tiếp có thể khôi phục công việc nhưng phải giữ authorization/audit và không được trở thành đường vận hành lâu dài ngoài IDP policy.

## 12. Release, upgrade và rollback plugin

Plugin upgrade có thể thay đổi contract, dependency, permission và behavior. Cần phát hành có kiểm soát.

### 12.1. Release readiness

Trước khi release:

- Unit, integration và contract tests đạt.
- Compatibility matrix được cập nhật.
- Security scan, SBOM, provenance và signature có sẵn.
- Permission diff được review.
- Changelog và migration guide được viết.
- Dashboard, alert và runbook được cập nhật.
- Rollback/forward plan đã được kiểm tra.
- Owner và support team xác nhận lịch phát hành.

### 12.2. Rollout theo đợt

Có thể phát hành theo thứ tự internal test, preview consumers, một nhóm production nhỏ rồi mở rộng. Theo dõi operation success, latency, error code và target API behavior. Nếu lỗi vượt ngưỡng, dừng rollout hoặc rollback.

### 12.3. Rollback

Rollback plugin binary không phải lúc nào cũng đảo ngược được side effect trên hệ thống đích. Ví dụ plugin version mới đã tạo resource với schema mới hoặc cập nhật permission; quay binary về version cũ có thể không hiểu state mới.

Trước release cần biết:

- Có database/schema migration trong plugin runtime không.
- Operation đã thực hiện có thể đảo ngược không.
- Target API có thay đổi dữ liệu hoặc permission không.
- Version cũ có tương thích với state đã tạo bởi version mới không.
- Credential hoặc config schema có cần migration ngược không.

Nếu rollback không an toàn, có thể cần roll-forward fix hoặc migration có kiểm soát.

### 12.4. Pin version và upgrade policy

Consumer có thể được pin version trong một khoảng tương thích. Tuy nhiên, không nên cho phép pin vô thời hạn vì sẽ tạo plugin installation lỗi thời. Cần quy định supported version window, security patch deadline và cách nâng cấp bắt buộc khi có lỗ hổng nghiêm trọng.

## 13. Deprecation, migration và retirement

Deprecation là thông báo một plugin hoặc capability sẽ ngừng được khuyến nghị/supported trong tương lai. Retirement là kết thúc cung cấp. Hai mốc cần được quản lý và truyền đạt rõ.

### 13.1. Khi nào deprecate?

- Target API bị vendor ngừng hỗ trợ.
- Plugin có lỗ hổng hoặc dependency không thể khắc phục.
- Capability được thay bằng plugin/contract tốt hơn.
- Không còn owner hoặc năng lực support.
- Chi phí vận hành vượt giá trị sử dụng.
- Kiến trúc IDP thay đổi và plugin không còn phù hợp.

### 13.2. Nội dung thông báo deprecation

Thông báo cần nêu:

- Plugin ID và version bị ảnh hưởng.
- Lý do và rủi ro nếu tiếp tục sử dụng.
- Ngày đóng onboarding mới.
- Ngày kết thúc support và ngày retirement.
- Plugin/capability thay thế.
- Khác biệt contract, permission và behavior.
- Migration guide và cách yêu cầu hỗ trợ.
- Consumer/installation bị ảnh hưởng và owner cần hành động.

### 13.3. Migration plan

1. Liệt kê installation và consumer đang sử dụng plugin.
2. Xác định compatibility gap và thay đổi cấu hình/permission.
3. Chuẩn bị adapter hoặc plugin thay thế.
4. Test migration trên preview/staging.
5. Thông báo owner và deadline theo criticality.
6. Di chuyển theo đợt, theo dõi lỗi và adoption.
7. Xác nhận không còn consumer phụ thuộc trước retirement.

### 13.4. Giữ lại metadata lịch sử

Sau retirement, có thể cần giữ plugin ID, version, release notes, audit, incident history và resource mapping để điều tra hoặc phục vụ compliance. Giữ metadata không có nghĩa tiếp tục cho phép runtime plugin hoạt động.

### 13.5. Emergency suspension

Nếu plugin bị compromise hoặc gây tác động nghiêm trọng, có thể cần suspend ngay trước khi có đủ thời gian migration. Khi đó, thông báo cần nêu capability bị ảnh hưởng, operation bị khóa, workaround an toàn và cách liên hệ incident owner.

## 14. Dependency và trách nhiệm hỗ trợ của vendor

Plugin có thể phụ thuộc SDK, target API, cloud provider, identity provider và dịch vụ mạng. Cần ghi dependency và support boundary để không tạo vòng lặp chuyển ticket.

### 14.1. Dependency inventory

Theo dõi:

- SDK/library và version.
- Target API endpoint/version.
- Authentication provider và credential type.
- External service/SaaS dependency.
- Network route, DNS, proxy và certificate dependency.
- Rate limit/quota của provider.
- Runtime/container base image.
- Contract/event schema.

### 14.2. Vendor support

Nếu plugin phụ thuộc SaaS/vendor, cần ghi support plan, account owner, escalation channel, support hours và điều kiện mở case. Không chia sẻ dữ liệu nhạy cảm hoặc secret khi gửi log cho vendor; cần redaction và approval theo policy.

### 14.3. External API change management

Theo dõi release note và deprecation notice của provider. Plugin owner đánh giá tác động, tạo compatibility test và thông báo consumer nếu behavior thay đổi. Không phụ thuộc vào việc vendor luôn giữ API backward-compatible.

### 14.4. Outage ở dependency

Plugin nên có timeout, retry với backoff, circuit breaker hoặc queue phù hợp. Retry không được tạo side effect trùng; operation cần idempotency key hoặc reconciliation. Khi provider outage, IDP hiển thị trạng thái degraded và hướng dẫn consumer biết operation đang chờ, thất bại hay cần retry.

## 15. Ví dụ end-to-end: Git provider plugin trong golden path

Giả sử IDP cung cấp golden path tạo repository cho một service mới. Plugin Git provider tạo repository, áp dụng branch protection và mở pull request khởi tạo.

### 15.1. Contract và ownership

- Plugin ID: `git-provider`.
- Owner: Developer Platform Integrations.
- Capability: tạo repository, cấu hình protection, tạo pull request.
- Target dependency: Git provider API.
- Identity: service principal riêng theo organization/project.
- Support tier: Standard.
- Runbook: xử lý repository provisioning và provider API failure.

### 15.2. Provisioning flow

1. Developer chọn template và nhập service metadata.
2. IDP kiểm tra owner, namespace và entitlement.
3. Plugin nhận request có operation ID và idempotency key.
4. Plugin xác thực bằng workload identity/credential reference.
5. Plugin gọi Git provider API tạo repository.
6. Plugin cấu hình branch protection và repository metadata.
7. Plugin tạo pull request scaffold nếu workflow yêu cầu.
8. Plugin cập nhật catalog với repository URL và trạng thái provisioning.
9. IDP trả operation result và link đến tài liệu hỗ trợ.

### 15.3. Khi provider API thay đổi

Plugin owner chạy contract tests với API version mới, đánh giá permission scope và cập nhật compatibility matrix. Phát hành plugin version mới qua preview consumers, sau đó rollout theo đợt. Nếu cần scope mới, người quản lý integration phê duyệt trước khi credential được mở rộng.

### 15.4. Khi repository provisioning lỗi

IDP gắn operation ID, plugin version, provider request ID và error category vào ticket. Plugin owner kiểm tra request mapping/retry; Git provider owner kiểm tra quota/API status; consumer xác nhận namespace và entitlement. Incident owner điều phối và cập nhật trạng thái cho developer.

### 15.5. Khi plugin bị deprecate

Catalog hiển thị replacement plugin, migration guide và deadline. Installation hiện hữu được liệt kê theo owner. IDP có thể chặn cài mới, hỗ trợ migration và chỉ retire sau khi xác nhận không còn consumer.

## 16. Đo lường sức khỏe và hiệu quả quản lý plugin

Metrics cần phản ánh cả chất lượng kỹ thuật và chất lượng hỗ trợ.

| Mục tiêu | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Adoption | Active installations, số service/consumer sử dụng | Đánh giá mức sử dụng |
| Reliability | Operation success rate, error rate, timeout | Đánh giá độ tin cậy |
| Performance | p95 latency theo operation | Đánh giá trải nghiệm |
| Support | Ticket volume, first response time, time to resolution | Đánh giá support contract |
| Ownership | Plugin không có owner, ticket không có assignee | Phát hiện lỗ hổng trách nhiệm |
| Compatibility | Installation trên version unsupported, contract test failure | Đánh giá rủi ro upgrade |
| Security | Permission drift, credential age, vulnerability và audit gap | Đánh giá posture |
| Lifecycle | Deprecated installation, migration completion, overdue retirement | Đánh giá quản lý vòng đời |
| Vendor dependency | Provider error rate, quota exhaustion, outage duration | Đánh giá phụ thuộc bên ngoài |
| Developer experience | Provisioning lead time, retry rate, feedback | Đánh giá giá trị với developer |

### 16.1. Không chỉ tối ưu adoption

Plugin có nhiều installation nhưng support cost cao hoặc lỗi thường xuyên không nhất thiết là plugin thành công. Cần kết hợp adoption, reliability, support effort, security posture và consumer satisfaction.

### 16.2. Review định kỳ

Plugin owner và platform owner nên review version distribution, dependency, permission, support tickets, SLO và lifecycle state. Review có thể được kích hoạt khi IDP API, target API hoặc security policy thay đổi.

## 17. Những sai lầm thường gặp

- **Cài plugin mà không có owner:** khi lỗi xảy ra không ai nhận trách nhiệm. Bắt buộc owner và support route trước khi đánh dấu supported.
- **Coi plugin supported là được hỗ trợ 24/7:** nhãn không nói lên giờ và response target. Công bố support contract thực tế.
- **Dùng credential cá nhân làm runtime identity:** plugin phụ thuộc người cài và khó audit. Dùng service principal/workload identity riêng.
- **Cấp quyền admin để đơn giản tích hợp:** tăng blast radius. Giới hạn scope theo capability và environment.
- **Không có compatibility matrix:** upgrade IDP hoặc target API làm plugin hỏng. Kiểm thử và công bố version được hỗ trợ.
- **Không test failure path:** timeout hoặc retry tạo repository/resource trùng. Dùng idempotency và contract tests.
- **Rollback binary nhưng bỏ qua side effect:** version cũ không hiểu state mới. Đánh giá migration và roll-forward plan.
- **Không có runbook hoặc dashboard:** support team phải tìm hiểu lại mỗi lần incident. Đưa operations metadata vào catalog.
- **Để plugin deprecated tiếp tục được cài mới:** tạo thêm consumer phải migration. Chặn onboarding mới theo lifecycle policy.
- **Retire trước khi di chuyển consumer:** workflow hiện hữu bị gián đoạn. Inventory và theo dõi migration completion.
- **Không theo dõi vendor API deprecation:** integration chỉ hỏng khi endpoint bị tắt. Theo dõi thông báo và test sớm.
- **Gửi log nguyên bản cho vendor:** có thể lộ token hoặc dữ liệu nhạy cảm. Redact và kiểm tra trước khi chia sẻ.
- **Đo thành công chỉ bằng số installation:** bỏ qua support cost và reliability. Dùng metrics đa chiều.

## 18. Checklist quản lý plugin theo vòng đời

Trước khi công bố plugin trong IDP, hãy xác nhận:

- [ ] Plugin có ID, mô tả capability, version và lifecycle state rõ ràng.
- [ ] Có product/technical owner và support team.
- [ ] Support contract nêu kênh, giờ, severity, response target và escalation.
- [ ] Ranh giới trách nhiệm giữa IDP, plugin, target system, consumer và vendor được mô tả.
- [ ] Compatibility matrix gồm IDP API, SDK/runtime và target API version.
- [ ] Contract tests bao gồm success, timeout, rate limit, permission denied và duplicate request.
- [ ] Permission scope được review và áp dụng least privilege.
- [ ] Runtime dùng workload identity/service principal riêng, secret lưu trong secret manager.
- [ ] Plugin artifact có version, changelog, SBOM/provenance và signature theo policy.
- [ ] Có health check, dashboard, alert, log/trace correlation và runbook.
- [ ] Có SLO hoặc mục tiêu vận hành phù hợp với criticality.
- [ ] Onboarding kiểm tra entitlement, configuration và target connectivity.
- [ ] Release có rollout, migration và rollback/roll-forward plan.
- [ ] Permission diff được review khi upgrade.
- [ ] Deprecation thông báo replacement, deadline và migration guide.
- [ ] Installation hiện hữu có owner và được theo dõi đến khi migration hoàn tất.
- [ ] Suspension/retirement có quy trình revoke credential và đóng operation.
- [ ] Metadata lịch sử và audit được giữ theo retention policy.
- [ ] Metrics theo dõi adoption, reliability, support, security và lifecycle health.

Quản lý plugin theo vòng đời và trách nhiệm hỗ trợ rõ ràng giúp IDP mở rộng tích hợp mà vẫn duy trì được chất lượng vận hành. Mỗi plugin cần có capability và compatibility contract, owner chịu trách nhiệm, quyền truy cập được giới hạn, support route có thể sử dụng và lifecycle state phản ánh đúng khả năng cung cấp. Khi onboarding, upgrade, incident, deprecation và retirement đều được quản lý như những quy trình có bằng chứng, developer có thể tự phục vụ với kỳ vọng rõ ràng, còn đội nền tảng kiểm soát được phụ thuộc và rủi ro dài hạn.
