# Đánh giá khả năng mở rộng bằng API, plugin và hợp đồng dữ liệu

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) được thiết kế như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi số lượng team, service, runtime và hệ thống tích hợp tăng lên, một giải pháp IDP cần thích nghi mà không buộc tổ chức viết lại nền tảng hoặc tạo ra nhiều đường triển khai riêng lẻ.

Khả năng mở rộng trong lựa chọn giải pháp có thể hiểu theo hai chiều liên quan. **Scalability** là khả năng đáp ứng tải, số lượng người dùng, service và operation tăng lên. **Extensibility** là khả năng bổ sung capability, tích hợp, workflow, loại resource hoặc mô hình dữ liệu mới mà không phá vỡ phần đang hoạt động. API, plugin và hợp đồng dữ liệu là ba cơ chế quan trọng để đánh giá extensibility; chúng cũng ảnh hưởng trực tiếp tới scalability, khả năng vận hành và chi phí thay đổi.

Một giải pháp có nhiều API chưa chắc dễ mở rộng nếu API thiếu contract ổn định. Một nền tảng có plugin system chưa chắc linh hoạt nếu plugin phải truy cập database nội bộ hoặc chạy với quyền quá rộng. Một data schema có thể thay đổi nhanh nhưng sẽ gây lỗi nếu producer và consumer không có quy tắc tương thích. Vì vậy, cần đánh giá các bề mặt mở rộng như những hợp đồng có owner, version, security boundary, lifecycle và khả năng kiểm thử rõ ràng.

## 1. Phân biệt scalability và extensibility

Hai khái niệm cần được đánh giá riêng vì chúng giải quyết những câu hỏi khác nhau.

- **Scalability:** Khi số lượng developer, service, request hoặc workflow tăng, hệ thống có duy trì hiệu năng và SLO không?
- **Extensibility:** Khi cần thêm provider, runtime, template, policy hoặc capability, hệ thống có thể tích hợp qua contract ổn định không?
- **Configurability:** Có thể thay đổi hành vi trong phạm vi đã thiết kế bằng cấu hình mà không sửa code không?
- **Customizability:** Có thể điều chỉnh theo nhu cầu riêng của team mà vẫn giữ được khả năng nâng cấp và hỗ trợ không?
- **Portability:** Có thể chuyển workload hoặc tích hợp sang provider/runtime khác với mức thay đổi chấp nhận được không?

Ví dụ, một API provisioning có thể xử lý 1.000 request mỗi phút nhưng chỉ hỗ trợ một cloud provider và một resource type. Hệ thống có scalability tốt ở tải đó nhưng extensibility thấp. Ngược lại, một plugin framework hỗ trợ nhiều provider nhưng mọi plugin chạy trong một process duy nhất và dùng chung database connection pool có thể mở rộng chức năng nhưng khó scale và cô lập lỗi.

Một đánh giá giải pháp cần xem cả hai chiều và xác định yêu cầu ưu tiên theo roadmap IDP.

## 2. Xác định những điểm có khả năng mở rộng của IDP

Trước khi so sánh giải pháp, cần lập danh sách những thành phần dự kiến sẽ thay đổi hoặc tăng về số lượng.

Các điểm mở rộng thường gặp:

- Portal, CLI và API cho developer.
- Service catalog và metadata schema.
- Project template và runtime profile.
- Provisioning adapter cho cloud, Kubernetes hoặc database.
- CI/CD và artifact registry integration.
- Identity, secrets và certificate integration.
- Observability onboarding.
- Policy engine và approval workflow.
- Workflow/action library.
- Event và notification integration.
- Billing, quota và cost allocation.
- Các capability package theo domain.

Mỗi điểm cần mô tả loại thay đổi có thể xảy ra: thêm một provider mới, thêm field vào API, thêm một operation, bổ sung một event, thay đổi schema, thêm plugin do team khác phát triển hay tăng số consumer.

Không nên đánh giá extensibility bằng số lượng integration có sẵn trong catalog sản phẩm. Cần xác định liệu tổ chức có thể tự bổ sung integration theo contract được hỗ trợ, hay phải chờ vendor hoặc sửa code lõi.

## 3. Xây dựng tiêu chí đánh giá trước khi xem sản phẩm

Tiêu chí nên bắt nguồn từ use case và kiến trúc mục tiêu. Có thể chia thành các nhóm:

| Nhóm tiêu chí | Câu hỏi đánh giá |
|---|---|
| API capability | API có bao phủ resource, operation và lifecycle cần thiết không? |
| API contract | Schema, error, pagination, idempotency và versioning có rõ không? |
| Plugin architecture | Có extension point được hỗ trợ và giới hạn quyền không? |
| Data contracts | Producer/consumer có schema và compatibility policy không? |
| Integration | Có thể thêm provider mà không sửa core logic không? |
| Security | API/plugin có authentication, authorization và isolation không? |
| Operability | Có metrics, logs, traces, health và audit cho extension không? |
| Performance | Thêm plugin/consumer có ảnh hưởng latency và throughput không? |
| Governance | Có owner, review, signing, lifecycle và deprecation không? |
| Portability | Có phụ thuộc sâu vào proprietary API hoặc data model không? |
| Developer experience | Team có thể tự phát triển và kiểm thử extension không? |
| Total cost | Chi phí build, vận hành, nâng cấp và support là bao nhiêu? |

Trước khi chấm điểm, phân biệt tiêu chí bắt buộc với tiêu chí mong muốn. Một giải pháp không đáp ứng security boundary hoặc không có API contract cần thiết có thể bị loại dù có nhiều tính năng khác.

## 4. Thiết kế API-first cho các capability của IDP

API-first nghĩa là contract của capability được thiết kế và quản lý như giao diện chính thức trước khi gắn với một giao diện portal cụ thể. Portal, CLI, automation và integration khác có thể dùng cùng contract.

Một API tốt cần thể hiện:

- Resource và identifier ổn định.
- Operation và side effect.
- Request/response schema.
- Validation và error model.
- Authentication và authorization.
- Pagination, filtering và sorting.
- Idempotency và retry semantics.
- Timeout, asynchronous operation và cancellation.
- Rate limit, quota và concurrency.
- Versioning, compatibility và deprecation.
- Audit và correlation ID.

Ví dụ, API tạo environment nên nhận một request có cấu trúc và trả operation ID nếu công việc bất đồng bộ:

~~~http
POST /platform/v1/environments
Content-Type: application/json
Idempotency-Key: op-request-8c12
Authorization: Bearer <access-token>
~~~

~~~json
{
  "serviceId": "orders-api",
  "environment": "development",
  "region": "region-a",
  "profile": "small"
}
~~~

Response có thể trả HTTP 202 cùng operation reference:

~~~json
{
  "operationId": "op-1042",
  "status": "accepted",
  "statusUrl": "/platform/v1/operations/op-1042"
}
~~~

Điều quan trọng là contract cho phép client theo dõi trạng thái và xử lý retry an toàn. Nếu API chỉ trả một chuỗi “started” nhưng không có operation resource, consumer sẽ phải tự suy đoán kết quả.

## 5. Đánh giá chất lượng API contract

Một API có thể tồn tại nhưng khó dùng hoặc khó tiến hóa. Khi đánh giá giải pháp, cần xem:

- Contract có được mô tả bằng OpenAPI, protobuf hoặc schema chuẩn không?
- API có semantics nhất quán giữa các capability không?
- Resource naming và identifier có ổn định không?
- Error code có phân biệt validation, authorization, conflict, throttling và dependency failure không?
- API có hỗ trợ idempotency cho thao tác tạo/cập nhật không?
- Pagination có ổn định khi dữ liệu thay đổi không?
- Filtering/sorting có giới hạn và kiểm soát cost không?
- Có correlation ID và operation status không?
- Client SDK có được generate và version riêng không?
- Contract có test tự động và compatibility check không?

Cần kiểm tra cả semantics, không chỉ schema. Ví dụ, cùng một endpoint có thể giữ nguyên kiểu dữ liệu nhưng thay đổi ý nghĩa field hoặc default behavior, khiến consumer cũ hoạt động sai.

## 6. Quản lý version và compatibility của API

API versioning cần có quy tắc rõ. Có thể dùng path versioning, media type/header versioning hoặc cách khác, nhưng phải thống nhất và được công cụ hỗ trợ.

Một chính sách tương thích nên xác định:

- Thêm field optional có được xem là additive không?
- Client có phải bỏ qua field chưa biết không?
- Enum value mới có thể làm client exhaustive switch lỗi không?
- Khi xóa field hoặc endpoint cần bao lâu để deprecate?
- Có hỗ trợ song song nhiều major version không?
- Consumer nào đang dùng version cũ?
- Có migration guide và contract test không?

Ví dụ, thêm response field optional thường ít rủi ro hơn xóa field hoặc đổi kiểu dữ liệu. Tuy nhiên, client code-generated hoặc schema strict có thể từ chối field lạ; cần test với các SDK được hỗ trợ.

Không nên phát hành API mới mà không có kế hoạch consumer migration. Một API có khả năng mở rộng cần cho phép provider và consumer tiến hóa theo nhịp riêng trong support window được công bố.

## 7. API cho synchronous và asynchronous operation

Không phải operation nào cũng phù hợp với request-response đồng bộ. Tạo repository có thể nhanh; provisioning network hoặc environment có thể mất nhiều phút.

Giải pháp cần hỗ trợ:

- API synchronous cho thao tác ngắn, có giới hạn thời gian.
- Operation resource cho tác vụ dài.
- Trạng thái rõ như accepted, queued, running, waiting, succeeded, failed và cancelled.
- Polling hoặc webhook/event notification.
- Idempotency key và deduplication.
- Deadline, timeout và retry policy.
- Reconciliation khi response bị mất sau side effect.
- Audit và operation history.

Khi đánh giá, hãy kiểm tra liệu asynchronous behavior là một phần của API contract hay chỉ là chi tiết implementation không thể quan sát. Developer cần biết operation đang làm gì, bước nào thất bại và cách tiếp tục hoặc hủy.

## 8. API security và authorization boundary

API mở rộng bề mặt truy cập của IDP. Mỗi API cần có authentication, authorization và scope rõ ràng.

Các câu hỏi cần kiểm tra:

- Có hỗ trợ OIDC/OAuth2 hoặc cơ chế identity phù hợp không?
- Có phân biệt user identity và workload identity không?
- Có scope theo team, service, environment và resource không?
- Có RBAC, ABAC hoặc policy integration không?
- Có kiểm tra quyền ở server-side cho mọi operation không?
- Có audit actor, action, target và outcome không?
- Có rate limit theo principal hoặc tenant không?
- Có cơ chế rotate/revoke credential không?
- API token có thể bị dùng để truy cập tài nguyên ngoài scope không?

Không nên đánh giá API chỉ qua khả năng gọi thành công bằng admin token. Cần test với các role đại diện: developer, service owner, platform operator, approver và automation identity.

Một API có contract tốt nhưng authorization model quá thô có thể làm tăng blast radius khi tích hợp mới.

## 9. Plugin architecture: extension point có kiểm soát

Plugin cho phép bổ sung hành vi mà không phải sửa trực tiếp core platform. Trong IDP, plugin có thể cung cấp:

- Provider adapter.
- Catalog entity provider.
- Template action.
- Workflow step.
- Policy check.
- Notification channel.
- Observability integration.
- Resource type hoặc capability extension.

Một plugin architecture cần xác định extension point được hỗ trợ, input/output contract, lifecycle hook, execution model, permission, timeout, resource limit và cách quản lý version.

Không nên coi bất kỳ cơ chế tải module hoặc gọi script nào cũng là plugin architecture. Một extension point tốt phải có contract ổn định, kiểm soát quyền và được kiểm thử tương thích.

## 10. So sánh in-process, out-of-process và declarative plugin

Có nhiều mô hình triển khai plugin, mỗi mô hình có trade-off riêng.

| Mô hình | Cách hoạt động | Ưu điểm | Rủi ro/chi phí |
|---|---|---|---|
| In-process | Plugin chạy trong process của core | Gọi nhanh, đơn giản khi triển khai | Lỗi/crash có thể ảnh hưởng host; phụ thuộc runtime |
| Out-of-process | Plugin chạy như service hoặc worker riêng | Isolation và scale độc lập | Network latency, deployment và contract phức tạp |
| Declarative | Extension khai báo metadata/config/policy theo schema | Dễ kiểm tra và giới hạn hành vi | Không phù hợp logic tùy biến phức tạp |
| Sidecar/agent | Extension chạy cạnh component | Tách một số dependency và lifecycle | Thêm tài nguyên và vận hành |
| Hosted function | Plugin chạy trong runtime/serverless được quản lý | Scale theo event và cô lập tương đối | Cold start, quota và phụ thuộc nền tảng |

Chọn mô hình theo trust level, latency, resource needs, failure isolation và mức độ tự chủ của team phát triển plugin. Plugin do bên thứ ba cung cấp hoặc chạy code tùy ý thường cần isolation mạnh hơn extension declarative do platform team quản lý.

## 11. Plugin contract và lifecycle

Một plugin cần manifest mô tả danh tính, version, capabilities, dependency và quyền yêu cầu.

Ví dụ:

~~~yaml
apiVersion: platform.example/v1
kind: PlatformPlugin
metadata:
  name: cloud-resource-provider
  version: 2.3.0
  owner: team-platform-integrations
spec:
  entrypoint:
    type: service
    endpoint: https://cloud-adapter.internal
  provides:
    - resourceType: managed-database
      operations:
        - create
        - inspect
        - delete
  requires:
    platformApi: ">=1.8.0 <3.0.0"
  permissions:
    - resource: database
      actions:
        - create
        - inspect
  limits:
    timeoutSeconds: 30
    maxConcurrentRequests: 20
~~~

Manifest là ví dụ minh họa; schema thực tế cần định nghĩa cách xác minh endpoint, permissions và version range. Không nên để plugin tự khai báo quyền rộng rồi tự phê duyệt quyền đó.

Lifecycle plugin nên gồm:

1. Authoring và local test.
2. Package và version.
3. Security review và dependency scan.
4. Contract/compatibility test.
5. Approval và signing.
6. Publish vào registry.
7. Install hoặc enable theo scope.
8. Observe và update.
9. Deprecate và migrate.
10. Disable/uninstall và revoke access.

## 12. Plugin isolation và blast radius

Plugin có thể chứa bug hoặc mã độc. Cần giới hạn quyền và tài nguyên theo nguyên tắc least privilege.

Đánh giá các cơ chế:

- Plugin có chạy cùng process với core không?
- Có thể truy cập filesystem, network hoặc environment variables nào?
- Có nhận secret trực tiếp không?
- Có giới hạn CPU, memory, concurrency và timeout không?
- Có thể gọi plugin khác hoặc API nội bộ không?
- Có sandbox, container hoặc separate identity không?
- Có audit cho action plugin thực hiện không?
- Plugin lỗi có làm core API unavailable không?
- Có thể disable plugin nhanh khi có incident không?

Plugin nên nhận capability-scoped credential hoặc token ngắn hạn thay vì credential quản trị dùng chung. Network egress cần giới hạn. Plugin output phải được validate trước khi core platform sử dụng.

Không nên cho plugin truy cập trực tiếp database schema nội bộ của IDP. Nếu plugin cần lưu state, hãy cung cấp API hoặc storage contract có version và quyền rõ ràng.

## 13. Plugin discovery, registry và governance

Khi số plugin tăng, cần một registry để người dùng và platform operator biết plugin nào có thể sử dụng.

Registry nên lưu:

- Plugin ID và version.
- Owner và contact.
- Mô tả capability.
- Platform compatibility.
- Dependency và permission.
- Security review status.
- Signature/digest.
- Lifecycle state.
- Documentation và support tier.
- Installation scope.
- Release notes và deprecation date.

Plugin có thể được phân loại:

- Platform-managed: do platform team phát triển và vận hành.
- Organization-approved: do team khác phát triển nhưng đã qua review.
- Experimental: chỉ được dùng trong môi trường thử nghiệm.
- Deprecated: không khuyến nghị cài mới.
- Revoked: bị vô hiệu hóa do security hoặc reliability concern.

Governance cần quy định ai có thể publish, ai phê duyệt quyền, ai xử lý vulnerability và ai chịu trách nhiệm khi plugin gây incident.

## 14. Hợp đồng dữ liệu (data contract) là gì?

Data contract mô tả cấu trúc, ý nghĩa, quy tắc chất lượng, ownership và cách dữ liệu được trao đổi giữa producer và consumer.

Trong IDP, data contract có thể áp dụng cho:

- Service catalog entity.
- Provisioning request.
- Operation status event.
- Deployment event.
- Resource inventory.
- Cost/usage record.
- Compliance evidence.
- Audit event.
- Plugin input/output.
- Webhook payload.

Một data contract cần định nghĩa:

- Schema và schema version.
- Field name, type, requiredness và default.
- Semantic meaning và unit.
- Identifier và correlation fields.
- Data classification và sensitivity.
- Validation rules và quality expectations.
- Producer và consumer.
- Compatibility policy.
- Retention và access policy.
- Ownership và change process.

Schema chỉ mô tả cấu trúc; data contract còn mô tả ý nghĩa và trách nhiệm. Ví dụ, field costAmount kiểu number vẫn chưa đủ nếu không biết đơn vị tiền, thuế có bao gồm không và khoảng thời gian tính phí.

## 15. Data contract cho Service Catalog

Service catalog là một ví dụ điển hình vì nhiều hệ thống có thể ghi hoặc đọc metadata service.

Một service entity có thể gồm:

~~~json
{
  "serviceId": "orders-api",
  "displayName": "Orders API",
  "ownerTeam": "team-commerce",
  "lifecycle": "production",
  "environment": "production",
  "criticality": "high",
  "repository": {
    "provider": "git",
    "url": "https://scm.example.internal/commerce/orders-api"
  },
  "runtime": {
    "type": "container",
    "profile": "standard"
  },
  "schemaVersion": 2
}
~~~

Data contract cần xác định:

- serviceId có duy nhất và bất biến không?
- ownerTeam phải tham chiếu team tồn tại hay chỉ là chuỗi tự do?
- lifecycle có enum được quản lý không?
- repository URL có được kiểm tra theo provider allowlist không?
- criticality do service owner hay policy engine quyết định?
- runtime profile có version không?
- field nào bắt buộc khi chuyển sang production?
- consumer cũ xử lý field mới như thế nào?

Nếu catalog có nhiều producer, cần quy định field ownership. Ví dụ application team sở hữu displayName và business metadata; platform controller sở hữu lifecycle state; infrastructure integration cung cấp observed resource references. Tránh để hai producer ghi đè cùng field mà không có precedence.

## 16. Schema registry và event-driven integration

Khi capability giao tiếp qua event, schema registry có thể giúp quản lý version và compatibility. Event-driven architecture hỗ trợ tách producer khỏi consumer nhưng làm tăng yêu cầu về contract, delivery semantics và evolution.

Một event ví dụ:

~~~json
{
  "eventType": "environment.provisioned",
  "eventVersion": 1,
  "eventId": "evt-8f42",
  "occurredAt": "2026-12-01T10:00:00Z",
  "correlationId": "op-1042",
  "data": {
    "environmentId": "env-220",
    "serviceId": "orders-api",
    "region": "region-a"
  }
}
~~~

Cần xác định:

- Event là notification hay command?
- Delivery at-most-once, at-least-once hay semantics khác?
- Consumer phải deduplicate theo eventId không?
- Ordering có được đảm bảo theo key không?
- Consumer xử lý event lỗi hoặc poison message thế nào?
- Schema compatibility được kiểm tra ra sao?
- Event retention và replay policy là gì?
- Có thể phát lại event cũ với consumer mới không?

Không nên dùng event như một cách thay API mà không xác định ownership và semantics. Event có thể được giao nhiều lần hoặc trễ; consumer cần idempotent và có chiến lược xử lý out-of-order nếu hệ thống không bảo đảm thứ tự.

## 17. Schema evolution và backward compatibility

Data contract cần tiến hóa khi thêm capability hoặc thay đổi domain model.

Các thay đổi thường ít rủi ro hơn:

- Thêm field optional có default hợp lý.
- Bổ sung metadata không ảnh hưởng consumer cũ.
- Thêm event type mới mà consumer không bắt buộc xử lý.
- Mở rộng schema theo quy tắc unknown field được hỗ trợ.

Các thay đổi có thể breaking:

- Xóa hoặc đổi tên field.
- Đổi type hoặc unit.
- Thay field optional thành required.
- Thay enum value.
- Đổi ý nghĩa semantics.
- Thay identifier hoặc partition key.
- Thay đổi ordering hoặc delivery guarantee.
- Thay đổi cách tính hoặc default.

Cần có schema compatibility test và consumer inventory. Với thay đổi breaking, có thể dùng dual-write, dual-read, alias hoặc versioned event trong giai đoạn migration. Không nên đổi schema producer trước khi biết consumer nào còn phụ thuộc field cũ.

## 18. Hợp đồng dữ liệu phải bao gồm semantics và quality

Một schema hợp lệ không đảm bảo dữ liệu hữu ích. Data contract nên định nghĩa quality expectations.

Ví dụ service catalog cần:

- serviceId không rỗng và duy nhất.
- ownerTeam tồn tại trong team directory.
- environment thuộc tập giá trị được phép.
- repository URL trỏ tới provider được phê duyệt.
- production service có criticality, runbook và SLO reference.
- timestamp có timezone và semantics rõ.
- resource reference có provider/account scope.

Với cost record, cần xác định currency, billing period, unit, allocation rule và cách xử lý shared cost. Với operation event, cần định nghĩa status transition hợp lệ và correlation ID.

Validation có thể diễn ra ở producer, gateway, schema registry và consumer. Producer validation giảm dữ liệu lỗi; consumer validation bảo vệ consumer trước payload không hợp lệ; registry giúp kiểm tra schema evolution trước khi publish.

## 19. Quyền sở hữu và governance của data contract

Mỗi contract cần một owner có quyền quyết định schema và semantics. Producer không nên tự thay đổi contract mà không thông báo cho consumer.

Một data contract registry nên lưu:

- Contract ID và version.
- Business/technical owner.
- Producer và consumer list.
- Schema và semantic documentation.
- Compatibility mode.
- Data classification.
- Quality rules.
- Retention/access policy.
- Change history và deprecation.
- Test status và approval.

Khi field thay đổi, owner cần đánh giá consumer impact. Với dữ liệu nhạy cảm, security/data governance cần review classification và access. Với event được nhiều team dùng, cần thông báo và support window phù hợp.

Không nên coi schema registry là nơi tự động giải quyết mọi vấn đề dữ liệu. Registry kiểm tra một số quy tắc schema; ownership, semantic quality, privacy và consumer behavior vẫn cần được quản trị.

## 20. Kết hợp API, plugin và data contract

Ba cơ chế cần bổ trợ nhau:

- API cung cấp giao diện thao tác và truy vấn.
- Plugin bổ sung implementation hoặc tích hợp theo extension point.
- Data contract định nghĩa dữ liệu đi qua API, event, plugin và storage boundary.

Ví dụ, capability provisioning có API nhận request. Plugin cloud adapter thực hiện provider-specific operation. Data contract mô tả provisioning request, operation status và environment provisioned event.

~~~mermaid
flowchart LR
    DEV[Developer / CLI / Portal] --> API[Platform API]
    API --> CONTRACT[Request and Operation Contracts]
    API --> WF[Workflow Engine]
    WF --> PLUGIN[Provider Plugin]
    PLUGIN --> CLOUD[Cloud Provider]
    CLOUD --> PLUGIN
    PLUGIN --> WF
    WF --> EVENT[Versioned Events]
    EVENT --> CATALOG[Service Catalog]
    EVENT --> OBS[Observability]
~~~

Nếu API contract ổn định nhưng plugin interface thay đổi tùy tiện, capability vẫn khó mở rộng. Nếu plugin interface ổn định nhưng event schema không tương thích, consumer vẫn bị phá. Cần version và test cả ba lớp.

## 21. Đánh giá khả năng mở rộng theo các tình huống thực tế

Một giải pháp cần được thử qua những thay đổi dự kiến, không chỉ đọc tài liệu kiến trúc.

Tình huống đánh giá:

1. Thêm cloud provider thứ hai.
2. Thêm runtime profile mới.
3. Thêm một resource type có lifecycle riêng.
4. Thêm plugin do một team khác phát triển.
5. Nâng cấp API mà vẫn hỗ trợ CLI cũ.
6. Thêm field vào service catalog.
7. Thêm event consumer mới.
8. Thay đổi schema event mà consumer cũ vẫn chạy.
9. Tăng gấp nhiều lần số service và operation.
10. Một plugin lỗi hoặc provider chậm nhưng core API vẫn hoạt động.
11. Thu hồi plugin có vulnerability.
12. Chuyển dữ liệu sang schema mới mà không dừng toàn bộ platform.

Với mỗi tình huống, đo thời gian triển khai, số component phải sửa, mức downtime, số consumer cần phối hợp, mức rủi ro và effort vận hành. Đây là bằng chứng cụ thể hơn lời khẳng định “hỗ trợ plugin” trong brochure.

## 22. Đánh giá performance và resource isolation của extension

Thêm API, plugin và consumer có thể tạo overhead. Cần kiểm tra:

- API latency và throughput khi số route/resource tăng.
- Plugin startup time và execution latency.
- Network hop và serialization overhead.
- Thread/worker pool contention.
- Database query và connection growth.
- Event throughput và consumer lag.
- Memory footprint của plugin.
- Timeout, retry và circuit breaker behavior.
- Plugin crash có ảnh hưởng host không?
- Có thể scale plugin độc lập không?

Một plugin synchronous chạy trong request path có thể làm API latency phụ thuộc vào provider. Với operation dài, nên dùng workflow bất đồng bộ và giới hạn concurrency. Plugin out-of-process có isolation tốt hơn nhưng cần đo network latency và failure handling.

Không nên giả định việc tách service luôn làm hệ thống scale tốt hơn. Nhiều service nhỏ có thể tăng operational complexity, network call và failure modes. Cần đo theo workload thật.

## 23. Security review cho API, plugin và data contract

Mỗi bề mặt mở rộng có rủi ro riêng:

| Bề mặt | Rủi ro | Kiểm soát |
|---|---|---|
| API | Unauthorized operation, excessive scope, abuse | AuthN/AuthZ, policy, rate limit, audit |
| Plugin | Arbitrary code, secret exposure, lateral movement | Signing, sandbox, least privilege, egress control |
| Data contract | Sensitive field leakage, mass assignment, schema abuse | Classification, field allowlist, validation, access control |
| Event | Forged/replayed event, duplicate side effect | Producer identity, signature where needed, idempotency |
| Registry | Malicious or unreviewed extension | Publisher approval, provenance, immutable artifact |
| Webhook | SSRF, spoofing, replay | Destination allowlist, signature, timestamp, replay protection |

Cần đánh giá cả supply chain của plugin: source repository, build identity, dependencies, artifact digest, signature và release approval. Plugin có quyền tạo resource hoặc đọc secret phải được xem như một workload có identity và blast radius riêng.

## 24. Portability và vendor lock-in

API và plugin có thể giúp giảm coupling nhưng không tự động bảo đảm portability. Một API có tên chuẩn nhưng semantics riêng của vendor vẫn có thể khóa tổ chức vào một nền tảng.

Đánh giá:

- API có export/import resource hoặc state không?
- Data model có phụ thuộc proprietary object không?
- Plugin interface có public và được hỗ trợ không?
- Có thể thay adapter mà không thay consumer contract không?
- Có thể lấy dữ liệu catalog, operation history và audit ở định dạng mở không?
- Workflow có thể di chuyển hoặc tái triển khai không?
- Có thể thay schema registry/event broker không?
- License hoặc commercial tier có giới hạn API/plugin không?
- Có chi phí migration và data egress không?

Có thể áp dụng adapter layer và canonical domain model để giảm coupling. Tuy nhiên, không nên tạo abstraction quá tổng quát làm mất tính năng đặc thù hoặc tăng chi phí bảo trì. Cần xác định phần nào cần portability và phần nào chấp nhận dùng capability độc quyền vì giá trị rõ ràng.

## 25. Developer experience cho người xây extension

Extensibility chỉ có giá trị khi team khác có thể sử dụng và phát triển extension an toàn mà không cần hiểu toàn bộ codebase.

Cần đánh giá:

- API documentation và examples.
- Plugin SDK, scaffolding và local test harness.
- Contract test suite.
- Sandbox hoặc test tenant.
- Debugging, logs và trace context.
- Error messages và troubleshooting.
- Version compatibility matrix.
- Plugin publishing process.
- Review/approval workflow.
- Sample implementation và reference architecture.
- Support channel và escalation.

Một plugin API khó hiểu hoặc yêu cầu quyền admin rộng sẽ làm giảm adoption. Developer cần biết extension nào được phép, cần quyền gì, version nào tương thích và cách kiểm tra trước khi publish.

## 26. Quy trình proof of concept cho solution selection

Proof of concept (PoC) nên kiểm tra các rủi ro kiến trúc lớn nhất. Không nên chỉ dựng demo happy path.

Một PoC có thể thực hiện theo các bước:

1. Chọn một capability tiêu biểu, ví dụ environment provisioning.
2. Xây API contract cho create/status/delete.
3. Viết một provider plugin qua extension point công khai.
4. Tạo data contract cho request, operation và event.
5. Thêm consumer độc lập đọc event.
6. Nâng API/schema version và kiểm tra consumer cũ.
7. Mô phỏng plugin timeout, crash và provider throttling.
8. Kiểm tra auth scope, secret access và audit.
9. Đo latency, throughput, concurrency và resource use.
10. Thử disable/rollback plugin.
11. Ghi nhận số component phải sửa khi thêm provider thứ hai.
12. Đánh giá developer effort và vận hành.

PoC cần có tiêu chí pass/fail và giới hạn thời gian. Một prototype không có security, lifecycle hoặc compatibility test chỉ chứng minh khả năng demo, chưa chứng minh khả năng mở rộng.

## 27. Scorecard so sánh giải pháp

Có thể dùng scorecard có trọng số để so sánh các phương án. Trọng số cần phản ánh chiến lược IDP và rủi ro quan trọng nhất.

Ví dụ:

| Tiêu chí | Trọng số | Bằng chứng cần có |
|---|---:|---|
| API coverage và contract quality | 20% | OpenAPI/schema, error model, contract tests |
| Plugin extensibility và isolation | 20% | SDK, extension points, sandbox, lifecycle |
| Data contract và evolution | 15% | Schema registry, compatibility tests, ownership |
| Security và governance | 15% | AuthZ, signing, audit, permission model |
| Performance và resilience | 10% | Load test, timeout, bulkhead, failure test |
| Developer experience | 10% | Docs, scaffolding, local test, support |
| Portability và exit options | 5% | Export, adapter replacement, open formats |
| Total cost of ownership | 5% | Build/run/upgrade/support estimates |

Có thể chấm từng tiêu chí theo thang 1–5:

- 1: không hỗ trợ hoặc phải tự xây nhiều.
- 2: hỗ trợ hạn chế, nhiều workaround.
- 3: đáp ứng use case hiện tại với giới hạn đã biết.
- 4: có contract, tooling và quy trình được hỗ trợ.
- 5: có bằng chứng production, governance và compatibility rõ.

Điểm tổng không được phép che giấu tiêu chí bắt buộc bị fail. Nếu giải pháp không đáp ứng security hoặc data portability bắt buộc, cần ghi là disqualifier dù tổng điểm cao.

## 28. Tính tổng chi phí sở hữu của extensibility

Chi phí mở rộng không chỉ là phí license hoặc thời gian viết plugin đầu tiên.

Cần tính:

- API design, documentation và compatibility maintenance.
- Plugin SDK, registry và runtime.
- Security review, signing và vulnerability response.
- Schema registry và data migration.
- Contract testing và compatibility matrix.
- Monitoring, incident response và on-call.
- Upgrade platform và plugin.
- Support cho extension do team khác phát triển.
- Training và developer enablement.
- Vendor dependency và migration/exit cost.

Một giải pháp có plugin framework miễn phí nhưng yêu cầu team duy trì runtime, registry, security scanning và compatibility suite có thể có TCO cao. Ngược lại, một sản phẩm managed có license cao hơn nhưng giảm đáng kể operational burden có thể phù hợp hơn nếu contract và exit strategy đáp ứng yêu cầu.

## 29. Những dấu hiệu cảnh báo khi đánh giá giải pháp

Một số dấu hiệu cần điều tra sâu:

- API chỉ dùng nội bộ và không có compatibility guarantee.
- Plugin phải truy cập database trực tiếp.
- Plugin chạy với quyền admin hoặc dùng chung credential.
- Không có timeout hoặc resource limit cho extension.
- API versioning không có deprecation policy.
- Schema thay đổi mà không có compatibility test.
- Không biết producer/consumer của event.
- Không có cách disable hoặc rollback plugin.
- Registry cho phép publish artifact không review hoặc không ký.
- API và plugin chỉ hoạt động qua proprietary client không export được dữ liệu.
- Extension point thay đổi giữa các release mà không có migration guide.
- Không có metrics để phân biệt lỗi core và lỗi plugin.
- Tăng plugin/consumer làm ảnh hưởng tất cả request trong core process.
- License tier giới hạn API call hoặc plugin deployment mà không rõ trong PoC.

Một dấu hiệu riêng lẻ không nhất thiết loại bỏ giải pháp, nhưng phải được ghi thành risk, mitigation, owner và cost estimate.

## 30. Ví dụ: đánh giá hai phương án mở rộng provisioning

Giả sử tổ chức so sánh hai phương án:

**Phương án A:** provisioning logic nằm trực tiếp trong core service. Mỗi provider mới cần thêm code vào core và phát hành lại platform.

**Phương án B:** core service cung cấp API và workflow contract; provider adapter chạy như plugin service với manifest, permission và version riêng.

Phương án A có thể đơn giản cho một provider và workload nhỏ. Nhưng khi thêm provider, runtime hoặc team contributor, release coupling tăng. Phương án B tạo boundary rõ và cho phép adapter scale/rollback độc lập, nhưng cần registry, authentication, network policy, observability và compatibility governance.

Một PoC nên kiểm tra:
- Thêm provider thứ hai cần sửa bao nhiêu component?
- Plugin có thể deploy độc lập không?
- Core API có giữ nguyên contract không?
- Provider outage có làm core API unavailable không?
- Có thể giới hạn concurrency và permission theo plugin không?
- Consumer event có tương thích khi thêm field không?
- Ai sở hữu plugin và xử lý incident?
- Chi phí vận hành registry và plugin runtime là bao nhiêu?

Không nên chọn B chỉ vì kiến trúc trông modular hơn. Chọn dựa trên số lượng integration dự kiến, khả năng của đội ngũ vận hành và lợi ích thực tế so với chi phí.

## 31. Những sai lầm cần tránh

- **Đồng nhất scalability với extensibility:** tăng tải tốt không có nghĩa thêm capability dễ.
- **Đếm số endpoint thay cho chất lượng API:** contract và semantics mới quyết định khả năng tích hợp.
- **Coi mọi script là plugin:** thiếu lifecycle, isolation và permission boundary.
- **Cho plugin truy cập database nội bộ:** tạo coupling và rủi ro migration.
- **Không version API/plugin/data contract:** consumer bị phá khi platform thay đổi.
- **Không inventory consumer:** không biết ai bị ảnh hưởng bởi schema evolution.
- **Chỉ kiểm tra schema syntax:** bỏ qua semantics, units và data quality.
- **Chạy plugin trong quyền quá rộng:** mở blast radius và secret exposure.
- **Không đo overhead của extension:** plugin có thể làm tăng latency hoặc pool contention.
- **Dùng abstraction quá mức:** tạo domain model chung khó dùng và khó bảo trì.
- **Không thử failure path:** chỉ demo happy path không chứng minh isolation.
- **Không tính TCO:** bỏ qua review, support, upgrade và incident burden.
- **Score tổng che lấp disqualifier:** giải pháp có điểm cao nhưng vi phạm yêu cầu bắt buộc.

## 32. Tiêu chí của một giải pháp IDP có khả năng mở rộng tốt

Một giải pháp đáng tin cậy thường đáp ứng:

- Có API-first contract được mô tả, version và kiểm thử.
- API bao phủ resource lifecycle, operation status, error, idempotency và authorization.
- Có extension point chính thức với SDK hoặc contract rõ.
- Plugin có manifest, owner, permission, dependency và lifecycle.
- Plugin được cô lập theo trust boundary, resource limit và network policy.
- Có registry, signing/provenance, review và cơ chế revoke.
- Data contract định nghĩa schema, semantics, quality, owner và compatibility.
- Có schema registry hoặc quy trình quản lý schema tương đương.
- Producer/consumer có inventory và contract test.
- API, plugin và data schema có version/deprecation/migration policy.
- Extension có metrics, logs, traces, audit và failure isolation.
- Có thể thêm provider hoặc consumer mà không sửa core logic ngoài contract.
- Có PoC cho provider thứ hai, consumer mới, schema evolution và failure case.
- Developer có tài liệu, scaffolding, sandbox và support để tự phát triển extension.
- Portability và vendor lock-in được đánh giá theo yêu cầu thực tế.
- TCO bao gồm build, run, secure, upgrade và support.
- Scorecard có trọng số, evidence và disqualifier rõ ràng.

Khi đánh giá khả năng mở rộng bằng API, plugin và hợp đồng dữ liệu, tổ chức có thể xác định giải pháp nào cho phép IDP phát triển theo nhu cầu mà vẫn giữ contract ổn định, quyền hạn có kiểm soát và khả năng vận hành. API giúp các consumer tích hợp nhất quán; plugin mở rộng implementation theo boundary; data contract bảo đảm producer và consumer hiểu cùng một dữ liệu. Kết hợp với versioning, governance, testing và ownership, ba cơ chế này tạo nền tảng để thêm capability và provider mà không làm tăng coupling hoặc rủi ro vượt quá khả năng quản lý.

