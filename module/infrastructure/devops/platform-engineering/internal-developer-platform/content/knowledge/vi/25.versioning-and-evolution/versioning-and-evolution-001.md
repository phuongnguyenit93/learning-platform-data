# Quản lý phiên bản API, schema, template và gói khả năng nền tảng

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Nền tảng phát triển theo thời gian: API được bổ sung, schema dữ liệu thay đổi, project template được cải tiến và các gói khả năng như service catalog, observability, secrets, deployment hay self-service workflow được phát hành nhiều lần.

Nếu không có chiến lược versioning rõ ràng, thay đổi ở một thành phần có thể làm hỏng consumer đang sử dụng phiên bản cũ. Một API đổi tên field có thể khiến CLI ngừng hoạt động; một schema database bị xóa cột quá sớm có thể làm phiên bản ứng dụng đang rollout lỗi; một template mới có thể sinh project không tương thích với runtime platform; một gói capability cập nhật policy có thể thay đổi hành vi của nhiều workflow.

Quản lý phiên bản trong IDP cần bao quát cả contract, dữ liệu, mã sinh ra, cấu hình và dependency giữa các capability. Mỗi phiên bản phải có định danh, phạm vi tương thích, nguồn phát hành và vòng đời hỗ trợ rõ ràng. Khi thay đổi không tương thích, nền tảng cần có kế hoạch migration, deprecation và rollout để consumer chuyển đổi có kiểm soát.

## 1. Vì sao IDP cần quản lý nhiều lớp phiên bản?

IDP là một hệ sinh thái gồm nhiều thành phần phát triển độc lập nhưng có quan hệ phụ thuộc. Một thay đổi có thể đi qua nhiều lớp:

- API được portal, CLI, automation và service khác gọi.
- Schema định nghĩa cấu trúc dữ liệu trong database, message hoặc cấu hình.
- Template tạo repository, pipeline, manifest và cấu trúc dự án ban đầu.
- Capability package đóng gói một nhóm chức năng nền tảng cùng policy, workflow và tài liệu.
- Runtime component thực thi workload và cung cấp API/contract cho ứng dụng.
- Plugin hoặc provider adapter tích hợp hệ thống cloud, SCM, CI/CD, registry và secret manager.

Các lớp này có nhịp phát hành khác nhau. API có thể phát hành độc lập với portal; template có thể được cập nhật mà không thay đổi project đã sinh; schema event cần tương thích với nhiều consumer; capability package có thể yêu cầu một phiên bản tối thiểu của platform API.

Vì vậy, không nên dùng một con số phiên bản duy nhất cho toàn bộ IDP. Cần version từng artifact và định nghĩa quan hệ tương thích giữa chúng.

| Lớp | Đối tượng được version | Consumer điển hình |
|---|---|---|
| API | Endpoint contract, request/response và semantics | Portal, CLI, automation, service |
| Data schema | Database schema, event schema, config schema | Service, worker, integration |
| Template | Template source, parameter schema và generator | Developer, project bootstrap workflow |
| Capability package | Bộ API, template, policy, workflow, docs và dependency | Platform operator, team sử dụng IDP |
| Runtime/provider | API version, controller, adapter và resource behavior | Workflow engine, workload |
| CLI/SDK | Command contract và client behavior | Developer, pipeline |

Quản lý nhiều lớp giúp biết chính xác thành phần nào đã thay đổi, consumer nào cần nâng cấp và có thể rollback hoặc migration ở phạm vi nào.

## 2. Phân biệt version, revision, build và release

Các thuật ngữ này thường bị dùng thay thế nhau nhưng có ý nghĩa khác nhau:

- **Version:** định danh mức tương thích hoặc dòng phát triển của một artifact.
- **Revision:** một lần thay đổi cụ thể trong cùng dòng version, ví dụ Git commit hoặc schema revision.
- **Build:** kết quả tạo ra từ source, dependency và build configuration cụ thể.
- **Release:** artifact đã được chọn để phát hành cho consumer hoặc môi trường.
- **Digest:** định danh nội dung bất biến, thường là hash của artifact hoặc image.
- **Channel:** kênh phát hành như preview, beta, stable hoặc long-term support.

Ví dụ, template `web-service` có version `2.4.0`; một release cụ thể có source commit `a1b2c3d`; package được đóng gói thành artifact digest; tổ chức đưa release đó vào stable channel sau khi kiểm thử. Version giúp consumer hiểu compatibility, commit và digest giúp truy xuất chính xác nội dung đã sử dụng.

Không nên dùng timestamp hoặc tên branch thay cho version contract. Branch có thể thay đổi và timestamp không diễn tả được mức tương thích. Với artifact đã phát hành, cần có định danh bất biến để tái lập và điều tra.

## 3. Áp dụng Semantic Versioning phù hợp

Semantic Versioning (SemVer) thường biểu diễn phiên bản dạng:

`MAJOR.MINOR.PATCH`

- **MAJOR:** thay đổi không tương thích với contract trước đó.
- **MINOR:** bổ sung chức năng tương thích ngược.
- **PATCH:** sửa lỗi tương thích với contract hiện tại.

Ví dụ:

| Thay đổi | Phiên bản minh họa | Lý do |
|---|---|---|
| Sửa lỗi xử lý response nhưng giữ contract | 2.3.1 | Patch |
| Thêm endpoint hoặc field optional | 2.4.0 | Minor |
| Xóa endpoint hoặc đổi semantics | 3.0.0 | Major |

SemVer chỉ có ý nghĩa khi tổ chức định nghĩa rõ contract và compatibility. Không phải mọi thay đổi nội bộ đều cần tăng version công khai; ngược lại, một thay đổi tưởng nhỏ như đổi default timeout hoặc siết validation có thể phá consumer.

Cần xem xét tác động thực tế:

- Thêm enum value có thể phá client dùng exhaustive switch.
- Thay đổi thứ tự hoặc semantics của pagination có thể làm consumer sai dữ liệu.
- Thay default behavior có thể thay đổi kết quả dù schema không đổi.
- Tăng giới hạn tối thiểu hoặc làm validation nghiêm hơn có thể phá request hợp lệ trước đây.
- Thay đổi error code hoặc retry behavior có thể phá automation.

Vì vậy, quyết định MAJOR/MINOR/PATCH cần dựa trên contract tests và chính sách tương thích được công bố, không chỉ dựa vào số dòng code thay đổi.

## 4. Versioning API và contract công khai

API là hợp đồng giữa platform service và consumer. Một API version cần xác định:

- Endpoint và HTTP method.
- Request schema và validation.
- Response schema và error model.
- Authentication và authorization requirements.
- Pagination, filtering và sorting behavior.
- Idempotency và retry semantics.
- Rate limit và quota.
- Side effect và consistency behavior.
- Deprecation và support policy.

Có nhiều cách thể hiện API version:

- **Path versioning:** `/v1/services`, `/v2/services`.
- **Header/media type versioning:** client gửi version qua header hoặc media type.
- **Query parameter:** truyền version trong query string; thường cần cân nhắc cache và tính nhất quán.

Path versioning dễ quan sát và thuận tiện cho nhiều consumer. Header versioning có thể phù hợp khi muốn giữ URI ổn định nhưng đòi hỏi công cụ và cache xử lý đúng. Tổ chức nên chọn một quy ước nhất quán cho API công khai của platform.

Không cần tạo major version mới cho mọi thay đổi. Nếu contract cho phép bổ sung field optional mà consumer cũ bỏ qua được, có thể phát triển trong cùng major version. Khi xóa hoặc đổi nghĩa một field, đổi authentication model hoặc thay đổi semantics quan trọng, cần đánh giá breaking change và có thể phát hành major version mới.

### Ví dụ API version

~~~http
GET /platform/v1/services/orders-api
Accept: application/json
Authorization: Bearer <token>
~~~

Response:

~~~json
{
  "id": "orders-api",
  "displayName": "Orders API",
  "ownerTeam": "team-commerce",
  "lifecycle": "active",
  "links": {
    "repository": "https://scm.example.internal/commerce/orders-api"
  }
}
~~~

Nếu phiên bản mới bổ sung field `supportTier` mà consumer cũ có thể bỏ qua, đây thường là thay đổi additive. Nếu đổi `ownerTeam` từ string sang object bắt buộc và loại bỏ field cũ ngay, consumer cũ có thể hỏng; cần migration hoặc version mới.

## 5. Quy tắc thay đổi tương thích API

Một thay đổi được xem là tương thích khi consumer hợp lệ theo contract cũ vẫn hoạt động đúng với phiên bản mới trong phạm vi cam kết.

Thường có thể tương thích nếu:

- Thêm endpoint mới mà không thay đổi endpoint cũ.
- Thêm response field optional mà consumer cũ bỏ qua field chưa biết.
- Thêm request field optional có default tương thích.
- Thêm operation mới không làm thay đổi quyền hoặc hành vi cũ.
- Bổ sung metadata không làm thay đổi semantics hiện tại.

Có thể phá tương thích nếu:

- Xóa hoặc đổi tên field, endpoint hay enum value.
- Đổi kiểu dữ liệu hoặc định dạng.
- Làm field optional trở thành required.
- Thay đổi ý nghĩa hoặc default behavior.
- Siết validation khiến request hợp lệ trước đó bị từ chối.
- Thay đổi error semantics hoặc idempotency behavior.
- Thay đổi quyền cần thiết mà không có migration.
- Thay đổi thứ tự hoặc tính nhất quán của kết quả.

| Thay đổi | Rủi ro với consumer cũ | Hướng xử lý |
|---|---|---|
| Thêm response field optional | Thấp nếu client bỏ qua field lạ | Kiểm thử contract |
| Thêm request field optional | Thấp nếu có default phù hợp | Tài liệu hóa default |
| Xóa field response | Cao | Deprecate trước, major version |
| Đổi field type | Cao | Field mới và migration |
| Thêm enum value | Trung bình đến cao | Kiểm tra client exhaustive |
| Siết validation | Có thể cao | Phân tích request hiện có |
| Đổi default behavior | Có thể cao | Flag hoặc versioned behavior |
| Thay auth scope | Cao | Migration quyền và thông báo |

Cần chú ý cả consumer được viết bằng ngôn ngữ có kiểu chặt. Một response field mới có thể tương thích với client JavaScript linh hoạt nhưng làm code generation hoặc deserialization của client khác thất bại nếu client không cho phép unknown field.

## 6. Quản lý OpenAPI và client SDK

Với REST API, OpenAPI document nên là contract có version và được phát hành cùng API. Nó mô tả endpoint, schema, authentication, response và error model.

Một quy trình phù hợp:

1. Cập nhật OpenAPI source cùng thay đổi API.
2. Kiểm tra schema và lint theo quy ước.
3. So sánh contract mới với release trước.
4. Phát hiện breaking change bằng công cụ hoặc rule.
5. Tạo client SDK từ contract đã duyệt nếu tổ chức có hỗ trợ.
6. Chạy contract/integration test với consumer quan trọng.
7. Phát hành tài liệu và version cùng API release.

SDK cũng cần version riêng và ghi rõ API version mà nó hỗ trợ. Không nên giả định SDK version luôn bằng API version. Một SDK release có thể hỗ trợ nhiều API version hoặc nhiều minor release.

Client cần có chiến lược xử lý unknown field, error code mới, pagination và retry. Khi API thay đổi authentication hoặc scope, SDK cần cập nhật rõ cách lấy credential và không tự mở rộng quyền.

## 7. Versioning schema dữ liệu

Schema xác định cấu trúc và quy tắc dữ liệu. Trong IDP, schema có thể tồn tại ở nhiều nơi:

- Database table, column, index và constraint.
- Event/message payload.
- API request/response.
- Configuration file và manifest.
- Service catalog metadata.
- Template parameter schema.
- Workflow/job record.

Schema version cần được quản lý độc lập khi nó có vòng đời và consumer riêng. API v2 không nhất thiết phải dùng database schema v2; một schema database có thể phục vụ nhiều API version. Ngược lại, event schema có thể tiến hóa mà API bên ngoài không thay đổi.

Khi thay đổi schema, cần xét:

- Producer nào ghi dữ liệu?
- Consumer nào đọc dữ liệu?
- Có phiên bản ứng dụng cũ đang chạy song song không?
- Có dữ liệu lịch sử cần migrate không?
- Thay đổi có thể thực hiện online không?
- Có thể rollback hay cần forward-fix?
- Có cần giữ field cũ trong thời gian chuyển tiếp?

Không nên coi migration schema là một bước phụ nhỏ trong deployment. Schema là contract giữa các phiên bản ứng dụng và dữ liệu đã tồn tại.

## 8. Thay đổi database theo chiến lược Expand-Migrate-Contract

Một chiến lược phổ biến để thay đổi database mà vẫn hỗ trợ ứng dụng cũ và mới là expand-migrate-contract.

~~~mermaid
flowchart LR
    A[Expand: add compatible schema] --> B[Deploy code supporting old and new]
    B --> C[Backfill or migrate data]
    C --> D[Switch reads and writes]
    D --> E[Verify old usage has stopped]
    E --> F[Contract: remove old schema]
~~~

Các giai đoạn:

1. **Expand:** thêm cột, bảng hoặc index mới theo cách tương thích; tránh xóa cấu trúc cũ.
2. **Deploy compatible code:** ứng dụng mới có thể đọc/ghi cả cấu trúc cũ và mới hoặc chỉ dùng cấu trúc mới khi dữ liệu đã sẵn sàng.
3. **Migrate/backfill:** chuyển dữ liệu cũ theo batch, có checkpoint và khả năng chạy lại.
4. **Switch:** chuyển consumer sang cấu trúc mới và theo dõi lỗi.
5. **Verify:** xác nhận không còn phiên bản cũ hoặc query cũ sử dụng cấu trúc cần loại bỏ.
6. **Contract:** xóa cột, bảng hoặc constraint cũ trong một release riêng khi an toàn.

Ví dụ đổi cột `owner` thành `owner_team_id`: trước tiên thêm cột mới, ghi song song hoặc đồng bộ; backfill dữ liệu; chuyển ứng dụng đọc cột mới; quan sát các consumer; sau đó mới ngừng ghi và xóa cột cũ.

Migration cần idempotent hoặc có trạng thái/checkpoint rõ ràng. Với dữ liệu lớn, nên chạy theo batch, giới hạn lock và theo dõi replication lag. Không nên thực hiện migration phá hủy ngay trước khi biết mọi instance cũ đã dừng.

## 9. Versioning event schema và message contract

Event-driven architecture có producer và consumer phát hành độc lập. Một producer có thể gửi event tới nhiều consumer đang ở phiên bản khác nhau. Schema event cần có compatibility policy rõ ràng.

Ví dụ event:

~~~json
{
  "eventType": "order.created",
  "eventVersion": 2,
  "eventId": "evt-8f42",
  "occurredAt": "2026-12-01T10:00:00Z",
  "data": {
    "orderId": "ord-123",
    "customerRef": "cust-456",
    "currency": "VND"
  }
}
~~~

Có thể dùng schema registry và các định dạng như JSON Schema, Avro hoặc Protocol Buffers. Schema registry giúp kiểm tra schema mới có tương thích với policy của subject/topic hay không trước khi producer phát hành.

Các khái niệm compatibility thường gặp:

- **Backward compatibility:** consumer mới có thể đọc dữ liệu được ghi theo schema cũ.
- **Forward compatibility:** consumer cũ có thể đọc dữ liệu theo schema mới trong giới hạn quy tắc.
- **Full compatibility:** đáp ứng cả backward và forward theo định nghĩa của registry.
- **Transitive compatibility:** kiểm tra với nhiều phiên bản trước đó thay vì chỉ phiên bản liền kề.

Khả năng tương thích thực tế phụ thuộc format và cấu hình. Với Protobuf, không nên tái sử dụng field number đã xóa; nên reserve field number/name khi loại bỏ. Với JSON Schema, cần định nghĩa rõ unknown properties và required fields. Với Avro, default value và writer/reader schema resolution ảnh hưởng khả năng đọc dữ liệu cũ.

### Không chỉ version schema, cần giữ semantics

Một event giữ nguyên cấu trúc nhưng đổi ý nghĩa field vẫn là thay đổi contract. Ví dụ `amount` trước là tổng tiền trước thuế, sau lại được hiểu là tổng sau thuế. Schema registry có thể không phát hiện sự thay đổi semantics này. Cần tài liệu hóa đơn vị, ý nghĩa, thời điểm phát sinh và quy tắc xử lý duplicate/order.

## 10. Quản lý version template

Project template là điểm khởi đầu cho repository, service, pipeline và cấu hình runtime. Template cần có version riêng vì nội dung sinh ra ảnh hưởng tới cấu trúc project và khả năng tương thích với platform.

Một template release có thể bao gồm:

- Template ID và version.
- Parameter schema.
- Source revision hoặc artifact digest.
- Runtime/framework version.
- Pipeline và policy mặc định.
- Tài liệu và ví dụ.
- Capability package dependencies.
- Compatibility range với IDP/runtime.
- Ngày phát hành, trạng thái và owner.

Template đã phát hành nên bất biến. Nếu thay đổi nội dung, phát hành version mới thay vì sửa trực tiếp artifact cũ. Điều này giúp người dùng tái tạo project, điều tra sự cố và biết chính xác template nào đã được dùng.

### Template version không phải version của project đã sinh

Khi template `web-service@2.4.0` tạo repository, project đó không tự động trở thành một template version. Repository có lifecycle và version riêng. Cần ghi metadata nguồn gốc như template ID, template version, source commit và thời điểm bootstrap vào project để hỗ trợ cập nhật sau này.

Cập nhật template không nên âm thầm ghi đè mã nguồn của mọi repository đã sinh. Nền tảng có thể cung cấp:

- Thông báo có template release mới.
- Báo cáo khác biệt giữa template version cũ và mới.
- PR đề xuất cập nhật dependency hoặc pipeline.
- Migration script có kiểm soát.
- Hướng dẫn thủ công khi thay đổi không thể tự động hóa.

Owner repository cần review và merge thay đổi theo quy trình của nhóm.

## 11. Versioning parameter schema của template

Parameter schema cũng là contract. Khi template thay đổi, cần xét các project bootstrap workflow hoặc portal đang gửi tham số theo schema cũ.

Ví dụ:

- Thêm parameter optional có default tương thích thường là additive.
- Xóa parameter cũ có thể phá automation.
- Đổi tên parameter cần có giai đoạn alias hoặc migration.
- Đổi kiểu string sang object là breaking change.
- Thay default có thể làm project mới được sinh với hành vi khác dù người dùng không đổi lựa chọn.
- Thay enum values có thể làm form hoặc automation cũ gửi giá trị không còn hợp lệ.

Template cần có schema version hoặc parameter contract được kiểm thử. Có thể hỗ trợ alias trong thời gian chuyển tiếp, nhưng cần ghi ngày loại bỏ và telemetry về việc sử dụng parameter cũ.

Ví dụ metadata:

~~~yaml
template:
  id: web-service
  version: 2.4.0
  parameterSchemaVersion: 3
  compatibility:
    platformApi: ">=1.8 <3.0"
    runtimeProfile: "node-lts"
  parameters:
    serviceName:
      type: string
      required: true
    environment:
      type: enum
      values: [development, staging]
      default: development
~~~

Đây là ví dụ minh họa. Compatibility range cần dùng cú pháp được tooling của tổ chức hỗ trợ; không nên để các thành phần tự diễn giải semver range khác nhau.

## 12. Định nghĩa gói khả năng nền tảng

Gói khả năng nền tảng (platform capability package) là đơn vị phát hành một nhóm năng lực có liên quan mà team có thể cài đặt, bật, nâng cấp hoặc sử dụng như một bộ contract thống nhất.

Ví dụ một package `service-observability` có thể gồm:

- API hoặc adapter đăng ký telemetry.
- Project template fragment và instrumentation defaults.
- Collector configuration hoặc deployment resource.
- Policy về metadata, retention và data protection.
- Dashboard và alert template.
- Workflow bootstrap và validation.
- Documentation, runbook và sample.
- Dependency với platform API, runtime và secret service.

Một package `environment-provisioning` có thể đóng gói API request, workflow, provider adapters, policy quota, template parameter, audit integration và catalog metadata.

Gói capability giúp phát hành và nâng cấp một năng lực theo đơn vị có owner, version và dependency rõ ràng. Nó cũng cho phép tổ chức quản lý những capability optional theo nhu cầu mà không buộc mọi team sử dụng mọi thành phần.

### Package cần có ranh giới rõ

Không nên gom mọi thành phần không liên quan vào một package lớn khiến một thay đổi nhỏ buộc tất cả consumer nâng cấp. Ngược lại, chia quá nhỏ làm dependency phức tạp và khó đảm bảo contract đồng bộ.

Một package nên có:

- Một mục đích hoặc capability rõ ràng.
- Owner chịu trách nhiệm.
- API và contract được công bố.
- Dependency và compatibility range.
- Cấu hình mặc định và policy.
- Lifecycle và support window.
- Hướng dẫn cài đặt, nâng cấp và gỡ bỏ.
- Kiểm thử tích hợp và provenance.

## 13. Version manifest và dependency của capability package

Mỗi capability package nên có manifest mô tả nội dung, phiên bản, dependency và khả năng tương thích.

Ví dụ:

~~~yaml
apiVersion: platform.example/v1
kind: CapabilityPackage
metadata:
  name: service-observability
  version: 2.3.0
  owner: team-platform-observability
spec:
  description: Standard logs, metrics and traces for platform services
  provides:
    - capability: structured-logging
      version: 1
    - capability: distributed-tracing
      version: 2
    - capability: service-dashboards
      version: 1
  requires:
    platformApi: ">=1.8.0 <3.0.0"
    runtime: ">=4.2.0"
    dependencies:
      - name: telemetry-collector
        version: ">=2.1.0 <3.0.0"
  artifacts:
    template: web-service-observability@2.4.0
    policyBundle: observability-policy@1.6.0
    workflow: telemetry-bootstrap@3.1.0
~~~

Manifest minh họa cần được chuẩn hóa bằng schema và parser cụ thể của nền tảng. Trường version phải có semantics nhất quán; dependency range không nên phụ thuộc cách so sánh chuỗi đơn giản.

Cần xác định:

- Dependency bắt buộc và optional.
- Version range được hỗ trợ.
- Conflict với package khác.
- Capability được cung cấp và capability bị thay thế.
- Platform API/runtime tối thiểu và tối đa.
- Migration khi nâng cấp.
- Điều kiện enable/disable.
- Cách xử lý khi dependency bị thu hồi.

### Dependency resolution

Trước khi cài hoặc nâng cấp package, resolver cần tính một tập phiên bản thỏa mãn toàn bộ constraint. Nếu không có tập tương thích, phải báo conflict và giải thích package nào yêu cầu version nào.

Không nên âm thầm nâng dependency lớn hơn phạm vi đã khai báo. Với production, lockfile hoặc resolved manifest nên ghi lại phiên bản chính xác đã được triển khai để tái lập.

## 14. Compatibility matrix giữa các thành phần

Trong IDP, compatibility thường là quan hệ nhiều chiều. Ví dụ, template cần platform API tối thiểu, capability package cần runtime version, CLI cần API version và schema event cần consumer hỗ trợ.

Có thể dùng compatibility matrix:

| Consumer | Contract/provider | Phiên bản được hỗ trợ |
|---|---|---|
| CLI 3.x | Platform API | 1.8.x–2.x |
| Web portal 5.x | Platform API | 2.x |
| Template web-service 2.x | Runtime platform | 4.2+ |
| Observability package 2.x | Collector | 2.1.x–2.x |
| Deployment worker 4.x | Workflow API | 3.x |

Đây là ví dụ. Matrix thực tế cần được sinh hoặc kiểm tra từ manifest và integration tests để tránh tài liệu lỗi thời.

Nên kiểm thử các tổ hợp quan trọng thay vì mọi tổ hợp có thể có. Có thể xác định supported combinations cho stable channel và chạy compatibility suite cho những cặp phiên bản nằm trong support window.

## 15. Quản lý version trong môi trường phát triển và production

Không phải mọi môi trường nên nâng cấp cùng lúc. Một quy trình phát hành có thể có các channel:

- **Experimental:** thử nghiệm nội bộ, có thể thay đổi nhanh.
- **Preview/Alpha:** người dùng thử nghiệm có chủ đích, contract có thể chưa ổn định.
- **Beta:** đã có phạm vi kiểm thử rộng hơn, vẫn có thể thay đổi trước stable.
- **Stable:** được hỗ trợ theo policy.
- **LTS:** phiên bản được duy trì trong thời gian dài với phạm vi thay đổi hạn chế.

Channel cần có tiêu chí vào/ra và thông tin support. Không nên gọi một release là stable nếu chưa có test compatibility, migration guide và owner hỗ trợ.

Development có thể nhận preview sớm; staging xác minh tổ hợp gần production; production nâng cấp theo rollout có kiểm soát. Với platform capability shared, nên thử ở một nhóm nhỏ hoặc cluster canary trước khi áp dụng rộng.

## 16. Pin version và quản lý update policy

Consumer có thể chọn version cố định hoặc theo một range/channel.

- **Exact pin:** cố định một version cụ thể; dễ tái lập nhưng cần quy trình nâng cấp.
- **Range:** chấp nhận các version trong khoảng; thuận tiện nhưng resolver phải có quy tắc xác định version.
- **Channel tracking:** theo stable hoặc LTS; cần kiểm soát thời điểm cập nhật và thông báo.
- **Digest pin:** cố định chính xác nội dung artifact.

Với production, nên lưu resolved version hoặc digest thực tế. Nếu chỉ khai báo `stable`, lần triển khai sau có thể lấy version khác mà không có thay đổi trong repository. Điều này làm giảm khả năng tái lập.

Có thể áp dụng update policy:

- Patch security có thể được ưu tiên nâng cấp theo thời hạn.
- Minor update được đề xuất và kiểm thử trước.
- Major update cần migration plan và approval phù hợp.
- Unsupported version cần cảnh báo và thời hạn chuyển đổi.
- Emergency fix có thể có quy trình phát hành nhanh nhưng vẫn cần provenance và audit.

## 17. Migration plan cho breaking change

Khi API, schema, template hoặc package có thay đổi breaking, cần xác định đường chuyển đổi cho consumer.

Một migration plan nên có:

1. Mô tả thay đổi và lý do.
2. Danh sách consumer và phiên bản hiện đang dùng.
3. Contract cũ và mới.
4. Bước chuẩn bị hoặc compatibility layer.
5. Cách migrate dữ liệu/configuration/code.
6. Thứ tự rollout producer và consumer.
7. Thời gian hỗ trợ song song.
8. Điều kiện xác minh hoàn tất.
9. Kế hoạch rollback hoặc forward-fix.
10. Ngày deprecation và sunset.
11. Owner chịu trách nhiệm và kênh hỗ trợ.

Migration cần chia nhỏ để có thể đo tiến độ. Ví dụ, khi đổi API field, server có thể tạm thời hỗ trợ cả field cũ và mới; client chuyển sang field mới; telemetry ghi nhận việc sử dụng field cũ; sau khi consumer coverage đạt, field cũ mới bị loại bỏ trong major release.

Không nên phát hành breaking change trước rồi yêu cầu mọi team tự sửa ngay nếu IDP có nhiều consumer và không có cơ chế cập nhật đồng bộ.

## 18. Deprecation và sunset

Deprecation thông báo một API, schema field, template version hoặc package version sẽ không còn được khuyến nghị và sẽ bị loại bỏ trong tương lai. Sunset là thời điểm hoặc giai đoạn chính thức ngừng hỗ trợ.

Một quy trình nên gồm:

- Xác định phạm vi và lý do deprecate.
- Công bố replacement hoặc migration path.
- Ghi ngày deprecation và sunset.
- Thông báo tới owner/consumer đã đăng ký.
- Hiển thị cảnh báo trong portal, CLI và tài liệu.
- Theo dõi usage để biết ai chưa chuyển.
- Hỗ trợ migration và xử lý ngoại lệ.
- Ngừng nhận consumer mới nếu phù hợp.
- Loại bỏ sau khi điều kiện sunset được đáp ứng.

Deprecation cần có thời hạn đủ để consumer chuyển đổi theo chu kỳ release của họ. Với API nội bộ có ít consumer, thời gian có thể ngắn hơn; với schema event được nhiều hệ thống tiêu thụ, cần dài hơn và dựa trên bằng chứng usage.

Không nên xóa một API chỉ vì tài liệu đã ghi deprecated. Cần có usage telemetry, owner confirmation hoặc policy rõ ràng để xác nhận không còn consumer quan trọng.

## 19. Rollout và rollback phiên bản

Nâng cấp platform capability hoặc API có thể ảnh hưởng nhiều service. Nên rollout theo giai đoạn:

1. Kiểm thử trong môi trường development.
2. Triển khai vào staging hoặc một nhóm canary.
3. Theo dõi error rate, latency, resource health và compatibility failures.
4. Mở rộng tới một phần consumer.
5. Tiếp tục khi các guardrail đạt.
6. Hoàn tất rollout và cập nhật catalog.

Rollback cần được đánh giá theo loại artifact. API server có thể chạy song song hai major version; template cũ có thể tiếp tục được sử dụng; package có thể pin về version trước. Database migration có thể không rollback an toàn nếu đã xóa hoặc chuyển dữ liệu, vì vậy expand-contract thường giúp giảm rủi ro.

Với thay đổi destructive, có thể cần forward-fix hoặc restore thay vì rollback. Kế hoạch cần nêu điều kiện nào cho phép quay lại version cũ và dữ liệu nào có thể không tương thích.

## 20. Kiểm thử compatibility tự động

Compatibility không nên chỉ được xác nhận bằng review thủ công. Có thể tự động hóa các lớp kiểm thử:

- **API diff:** phát hiện endpoint, field, type, requiredness hoặc semantics thay đổi.
- **Schema compatibility test:** kiểm tra writer/reader schema theo policy.
- **Consumer-driven contract test:** consumer công bố contract mà provider cần đáp ứng.
- **Integration test:** kiểm tra consumer thật với provider version mới.
- **Template render test:** render template với bộ parameter chuẩn và biên.
- **Template upgrade test:** kiểm tra migration hoặc update path từ template version cũ.
- **Package dependency test:** resolver xác nhận dependency constraints.
- **Platform matrix test:** chạy các tổ hợp version được hỗ trợ.
- **Migration test:** chạy upgrade trên dữ liệu đại diện và đo thời gian.
- **Rollback/restore test:** xác minh phương án phục hồi khi nâng cấp thất bại.

Test cần có cả trường hợp negative: consumer cũ không được âm thầm nhận contract breaking; package không tương thích phải bị chặn; schema migration phải dừng khi precondition không đạt.

## 21. Provenance và tính bất biến của release

Một version chỉ hữu ích khi nội dung tương ứng có thể xác định chính xác. Artifact release nên bất biến sau khi công bố. Nếu phát hiện lỗi, phát hành version mới thay vì thay nội dung dưới cùng một version hoặc tag mutable.

Metadata release có thể gồm:

- Artifact name và version.
- Digest/checksum.
- Source repository và commit.
- Build pipeline và builder identity.
- Dependency lock hoặc manifest.
- SBOM nếu phù hợp.
- Test/approval result.
- Signature và provenance attestation.
- Release channel, thời điểm và owner.

Template, capability package, SDK và workflow artifact đều nên có provenance. Điều này giúp tổ chức xác định service được tạo từ template nào, package nào đã được cài và phiên bản nào tạo ra hành vi lỗi.

Với artifact container hoặc package, nên dùng digest để pin trong production. Tag như `latest` hoặc `stable` tiện cho discovery nhưng không đủ để tái lập chính xác nội dung đã chạy.

## 22. Quản trị và quyền phát hành phiên bản

Không phải mọi người dùng đều có quyền phát hành API, template hoặc capability package cho toàn tổ chức. Cần xác định ownership và approval theo mức tác động.

Một mô hình trách nhiệm:

| Hoạt động | Owner chính | Vai trò phối hợp |
|---|---|---|
| API contract | API/service owner | Platform architecture, consumer teams |
| Database/event schema | Data/event owner | Producer và consumer |
| Project template | Template owner | Developer experience, security |
| Capability package | Capability owner | Platform operations, security, consumer |
| Compatibility policy | Platform governance | Service owners |
| Deprecation/sunset | Artifact owner | Consumer owners, support |
| Release signing/provenance | Release engineering | Security, build platform |

Release pipeline nên xác minh quyền publisher, source, tests, policy và signature trước khi đưa artifact vào stable channel. Package không được tự cấp quyền rộng cho consumer chỉ vì nó là capability nội bộ.

## 23. Tích hợp versioning vào Service Catalog và Portal

Service catalog có thể hiển thị phiên bản các thành phần mà một service đang sử dụng:

- API version và SDK version.
- Template ID/version đã bootstrap.
- Capability packages đã bật.
- Runtime profile và platform compatibility.
- Event/schema versions được producer/consumer sử dụng.
- Deprecated dependency và migration status.
- Artifact digest và provenance.
- Owner và ngày hỗ trợ kết thúc.

Portal nên giúp owner biết có update nào cần hành động, mức độ ưu tiên, tác động và hướng dẫn migration. Cần phân biệt update bắt buộc do security với update tùy chọn để cải thiện tính năng.

Không nên chỉ hiển thị một biểu tượng “out of date”. Người dùng cần biết version hiện tại, version đích, breaking change, dependency và thời hạn hỗ trợ.

## 24. Ví dụ: nâng cấp capability package observability

Giả sử một service sử dụng `service-observability@2.3.0`. Bản `2.4.0` bổ sung dashboard và exporter mới, còn bản `3.0.0` thay đổi schema cấu hình collector không tương thích.

Quy trình:

1. Package registry phát hành `2.4.0` với manifest, digest và compatibility range.
2. Resolver xác nhận platform API và collector version hiện tại đáp ứng dependency.
3. Staging nâng cấp package, render template và chạy integration test.
4. Portal hiển thị update minor cho các service đang dùng `2.3.0`.
5. Owner chọn rollout theo service hoặc channel stable.
6. Với `3.0.0`, package owner công bố migration guide và deprecation của schema cũ.
7. Migration tool chuyển cấu hình theo plan, giữ field cũ trong giai đoạn tương thích.
8. Canary xác minh collector nhận config mới và telemetry không bị mất.
9. Sau khi consumer coverage đạt, schema cũ được sunset.
10. Catalog cập nhật version đã resolved và trạng thái migration.

Nếu rollout `2.4.0` gây lỗi exporter, có thể pin về digest của `2.3.0` nếu contract và dữ liệu tương thích. Với `3.0.0`, rollback có thể phức tạp hơn nếu migration đã xóa cấu trúc cũ; cần dựa vào migration strategy đã chuẩn bị.

## 25. Những sai lầm cần tránh

- **Dùng một version cho toàn bộ IDP:** che giấu vòng đời độc lập của API, schema, template và package.
- **Tăng version theo số lần build:** không phản ánh compatibility.
- **Coi mọi field mới là tương thích:** enum, default và client deserialization có thể gây lỗi.
- **Sửa artifact đã phát hành tại chỗ:** làm mất khả năng tái lập.
- **Cập nhật template và ghi đè project cũ:** có thể phá thay đổi riêng của developer.
- **Xóa database field trong cùng release với code mới:** instance cũ có thể vẫn cần field.
- **Không kiểm tra consumer event:** producer mới có thể phá consumer cũ.
- **Chỉ version schema mà bỏ semantics:** cùng cấu trúc nhưng ý nghĩa dữ liệu có thể đổi.
- **Không khai báo dependency package:** resolver không biết tổ hợp nào hợp lệ.
- **Dùng tag mutable cho production:** khó xác định chính xác artifact đã chạy.
- **Không có deprecation window:** consumer không đủ thời gian migration.
- **Không theo dõi usage trước sunset:** có thể xóa contract vẫn đang được dùng.
- **Giả định rollback luôn an toàn:** migration dữ liệu có thể không đảo ngược.
- **Không kiểm thử compatibility matrix:** lỗi chỉ xuất hiện khi các phiên bản kết hợp trong production.

## 26. Tiêu chí của một quy trình versioning và evolution đáng tin cậy

Một IDP quản lý tiến hóa tốt thường đáp ứng các tiêu chí sau:

- API, schema, template và capability package có version riêng.
- Version, revision, build, release, digest và channel được phân biệt.
- SemVer có quy tắc rõ gắn với compatibility contract.
- API contract được mô tả và kiểm tra bằng OpenAPI hoặc công cụ phù hợp.
- Breaking change có migration path và thời gian chuyển tiếp.
- Database schema dùng chiến lược expand-migrate-contract khi cần.
- Event schema có compatibility policy và registry.
- Template release bất biến, parameter schema được version và project có metadata nguồn gốc.
- Capability package có manifest, dependency, conflict và compatibility range.
- Production pin resolved version hoặc digest.
- Deprecation/sunset có owner, ngày, consumer inventory và telemetry.
- Rollout có canary, guardrail và kế hoạch rollback/forward-fix.
- CI kiểm thử API, schema, template, package dependency và compatibility matrix.
- Release có provenance, signature và quyền publisher được kiểm soát.
- Service catalog hiển thị version, trạng thái hỗ trợ và migration action.

Khi API, schema, template và capability package được quản lý bằng contract và vòng đời riêng, IDP có thể tiến hóa mà không buộc mọi consumer thay đổi cùng lúc. Nhóm nền tảng biết phiên bản nào tương thích, thay đổi nào cần migration và consumer nào còn sử dụng contract cũ. Lập trình viên nhận được template và capability có nguồn gốc rõ ràng, trong khi tổ chức có thể phát hành cải tiến theo từng giai đoạn với khả năng truy vết và phục hồi.

