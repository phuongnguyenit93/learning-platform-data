# Quản lý phiên bản API, schema, template và gói khả năng nền tảng

## 1. Vì sao IDP cần một chiến lược versioning thống nhất?

Một **Internal Developer Platform (IDP)** giúp developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi số lượng service, team, environment và runtime provider tăng lên, nền tảng không chỉ quản lý phiên bản source code của ứng dụng. Nó còn phải quản lý **API tự phục vụ, schema dữ liệu, project templates, runtime profiles, policy bundles, provider adapters và các gói khả năng nền tảng**.

Nếu các thành phần này thay đổi mà không có version contract, một template mới có thể sinh manifest không còn tương thích với cluster; API portal có thể gửi field mà backend cũ không hiểu; event producer có thể phát schema khiến consumer đang chạy lỗi; platform capability bundle có thể nâng controller nhưng không cập nhật CRD hoặc adapter; một service cũ có thể bị thay đổi hành vi dù không hề phát hành code.

Hãy xét nhóm Checkout đang dùng template `service-http@2.3`, API `workload-provisioning/v1`, schema event `OrderCreated/v4` và runtime profile `http-standard@3.2`. Platform Team chuẩn bị phát hành template 3.0, API v2, schema event v5 và capability bundle mới. Nếu không biết các phiên bản này liên hệ với nhau ra sao, developer có thể tạo service mới bằng template 3.0 nhưng backend provisioning chỉ hỗ trợ API v1; worker cũ nhận event v5 nhưng parser không hiểu; production cluster đang ở capability bundle cũ và thiếu controller cần thiết.

**Versioning là hợp đồng về cấu trúc, hành vi, khả năng tương thích và vòng đời hỗ trợ.** Một số thành phần có thể nâng độc lập; một số cần được phát hành theo một tập tương thích đã kiểm chứng. IDP phải giúp consumer biết mình đang dùng phiên bản nào, có thể nâng lên đâu, cần migration gì và điều gì sẽ xảy ra khi một phiên bản hết hỗ trợ.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt version của API, schema, template, runtime profile, capability bundle và provider adapter.
2. Áp dụng semantic versioning và compatibility policy theo loại artifact.
3. Thiết kế API versioning, contract evolution và backward/forward compatibility.
4. Thay đổi database schema, event schema và configuration schema an toàn.
5. Quản lý template version, generated project và các bản nâng cấp sau khi khởi tạo.
6. Đóng gói runtime capabilities, policy và adapter thành bundle có dependency rõ.
7. Xây registry/catalog, compatibility matrix, deprecation và migration workflow.
8. Kiểm thử, rollout, rollback và đo mức độ adoption của từng version.

## 2. Version là định danh của một hợp đồng cụ thể

Không nên dùng một chuỗi `platform-version` duy nhất để đại diện cho mọi thành phần. Mỗi artifact có **owner, lifecycle, compatibility rules và consumer** khác nhau.

| Loại artifact | Ví dụ | Consumer chính | Điều cần kiểm soát |
| --- | --- | --- | --- |
| Self-service API | `workload-api/v1` | Portal, CLI, automation | Request/response, auth, semantics |
| API schema | OpenAPI `3.1` contract | Client generator, validator | Field, type, constraints, errors |
| Data schema | `OrderCreated/v4` | Producers, consumers | Field evolution, semantics, ordering |
| Database migration set | `orders-db/2026.12` | App, data platform | Schema state, migration order, rollback |
| Project template | `service-http@2.3.0` | Developer tạo repository mới | Generated files, workflow, defaults |
| Runtime profile | `http-standard@3.2.0` | Workload controller | Resource, health, scaling, lifecycle |
| Policy bundle | `runtime-guardrails@5.1.0` | Admission/validation | Allow/deny behavior, exceptions |
| Capability bundle | `cluster-runtime@7.0.0` | Cluster operators, adapters | Controller/CRD/config dependencies |
| Provider adapter | `k8s-adapter@4.2.0` | IDP control plane | Mapping intent sang provider API |
| SDK/CLI | `idp-cli@1.8.0` | Developer, pipeline | API compatibility, auth, UX |

Một API có thể vẫn ở v1 trong khi template chuyển từ 2.x lên 3.x. Runtime profile có thể giữ semantic contract ổn định trong khi provider adapter được nâng để hỗ trợ Kubernetes version mới. **Đừng ép mọi artifact tăng cùng một số version** nếu chúng không có cùng compatibility boundary.

### Version identity nên có metadata

Mỗi version cần ít nhất:

- Artifact ID và version.
- Owner và source repository.
- Immutable content digest hoặc source revision.
- Release timestamp và changelog.
- Supported consumers/providers/environments.
- Dependencies và constraints.
- Compatibility classification.
- Support status, deprecation và end-of-support.
- Migration guide và validation evidence.

Version string giúp con người đọc; digest/source revision giúp tái lập chính xác nội dung đã phát hành.

## 3. Semantic Versioning và khi nào nên dùng

**Semantic Versioning (SemVer)** phổ biến biểu diễn version theo dạng `MAJOR.MINOR.PATCH`:

- **MAJOR:** thay đổi không tương thích theo contract đã công bố.
- **MINOR:** thêm chức năng tương thích ngược.
- **PATCH:** sửa lỗi tương thích ngược, không chủ ý đổi contract.

Ví dụ `2.4.1` có thể là bản vá của `2.4.0`; `2.5.0` thêm field optional; `3.0.0` loại bỏ field cũ hoặc thay đổi semantics mà consumer phải cập nhật.

### SemVer chỉ hữu ích khi contract được định nghĩa

Không thể gọi một thay đổi là PATCH chỉ vì code diff nhỏ. Một thay đổi một dòng có thể đổi default timeout, quyền truy cập hoặc thứ tự event và phá consumer. Ngược lại, thêm một endpoint độc lập có thể là MINOR nếu không làm thay đổi behavior cũ.

| Thay đổi | SemVer thường phù hợp | Điều kiện |
| --- | --- | --- |
| Sửa lỗi parser không theo spec | PATCH | Không thay đổi behavior hợp lệ đã công bố |
| Thêm endpoint mới | MINOR | Endpoint cũ giữ nguyên semantics |
| Thêm field response optional | MINOR | Client cũ bỏ qua field không bị lỗi |
| Thêm required request field | MAJOR | Consumer cũ không thể gửi field mới |
| Xóa field/endpoint | MAJOR | Có migration và deprecation trước |
| Đổi default security policy | Có thể MAJOR | Consumer behavior/permissions thay đổi |
| Tăng timeout mặc định | Có thể MINOR hoặc MAJOR | Dựa trên contract, SLO và compatibility |
| Nâng implementation không đổi contract | PATCH/MINOR | Tests chứng minh behavior giữ nguyên |

### Pre-release và build metadata

SemVer có thể dùng pre-release như `3.0.0-beta.2` và build metadata như `3.0.0+build.91827`. Pre-release có precedence thấp hơn release ổn định tương ứng. Build metadata không làm version có precedence cao hơn. Không dùng pre-release trong production trừ khi có policy/approval rõ ràng.

### Không phải mọi artifact đều cần SemVer

Một database schema có thể dùng migration sequence hoặc schema registry version; một image được định danh bằng digest; một cluster state có revision. Có thể gắn SemVer cho package nhưng phải giữ digest và revision bất biến để xác định nội dung thực.

## 4. Compatibility: backward, forward và full compatibility

Từ “compatible” phải nói rõ **ai tương thích với ai và theo hướng nào**.

- **Backward compatibility:** consumer mới vẫn làm việc với provider/schema cũ trong phạm vi contract.
- **Forward compatibility:** consumer cũ có thể bỏ qua hoặc xử lý provider/schema mới theo contract.
- **Full compatibility:** hai chiều cùng đáp ứng các điều kiện đã xác định.
- **Source compatibility:** source code cũ vẫn compile với interface mới.
- **Binary/runtime compatibility:** artifact cũ vẫn chạy với runtime/dependency mới.
- **Behavioral compatibility:** kết quả và semantics không đổi ngoài phần được công bố.
- **Operational compatibility:** workload vẫn deploy/scale/observe được trên platform capability mới.

Ví dụ thêm một field JSON optional thường backward-compatible với consumer cũ nếu consumer bỏ qua unknown fields. Nhưng đổi field `amount` từ đơn vị đồng sang đơn vị xu mà vẫn giữ tên/type là **breaking behavioral change**, dù schema JSON không đổi.

### Ma trận compatibility

| Provider/schema mới | Consumer cũ | Consumer mới |
| --- | --- | --- |
| Field optional được thêm | Thường tương thích nếu unknown fields được bỏ qua | Đọc field nếu cần |
| Field bắt buộc được thêm vào request | Có thể không tương thích | Tương thích theo schema mới |
| Field bị xóa | Consumer còn dùng field sẽ lỗi | Consumer đã migration có thể chạy |
| Enum mới | Consumer exhaustive switch có thể lỗi | Consumer hiểu enum mới |
| Meaning/default đổi | Có thể âm thầm sai nghiệp vụ | Cần contract mới/explicit opt-in |
| Endpoint/route đổi | Client cũ có thể lỗi | Client mới dùng route mới |

**Không suy ra compatibility chỉ từ JSON/YAML syntax.** Cần xét semantics, auth, defaults, ordering, error handling, performance và lifecycle.

## 5. API versioning: quản lý contract cho portal, CLI và automation

Self-service API có nhiều consumer: portal frontend, CLI, GitOps controller, automation, templates và internal integrations. Một API breaking change có thể làm mọi workflow cùng thất bại.

### Các chiến lược thường gặp

| Chiến lược | Ví dụ | Phù hợp |
| --- | --- | --- |
| URI path | `/v1/workloads`, `/v2/workloads` | API cần dễ quan sát |
| Header/media type | `Accept: application/vnd.idp.v2+json` | Khi muốn giữ URI ổn định |
| Query version | `?api-version=2026-01-01` | Một số API platform/cloud |
| Schema evolution trong một endpoint | Thêm optional fields | Thay đổi additive, contract ổn định |

Chọn một cách nhất quán và công bố policy. Không tạo nhiều cơ chế versioning cho cùng API nếu không có lý do và tooling hỗ trợ.

### Ví dụ OpenAPI fragment

~~~yaml
openapi: 3.1.0
info:
  title: IDP Workload API
  version: 1.4.0
paths:
  /v1/workloads:
    post:
      operationId: createWorkload
      summary: Create a workload from a supported intent
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/WorkloadIntentV1'
      responses:
        '202':
          description: Accepted for asynchronous reconciliation
        '400':
          description: Invalid intent
        '403':
          description: Caller is not authorized
        '409':
          description: Desired revision conflict
components:
  schemas:
    WorkloadIntentV1:
      type: object
      required: [name, ownerRef, environment, runtimeProfile]
      properties:
        name:
          type: string
        ownerRef:
          type: string
        environment:
          type: string
          enum: [dev, staging, production]
        runtimeProfile:
          type: string
~~~

Ví dụ chỉ minh họa contract; OpenAPI document version `1.4.0` là version của document/API package, còn `/v1` là major version của endpoint. Hai con số có thể có quy ước riêng và cần được giải thích.

### API response cũng là contract

Chuẩn hóa error envelope gồm code, message an toàn, field violations, correlation ID, retryability và remediation link. Không để client phải parse text tự do hoặc dựa vào HTTP status một mình. Khi thêm reason code, giữ consumer cũ xử lý unknown code an toàn.

## 6. Khi nào nên tạo API major version mới?

Tạo major version mới khi thay đổi không thể giữ tương thích trong contract hiện tại, chẳng hạn:

- Bỏ endpoint hoặc request/response field đang được hỗ trợ.
- Đổi type/meaning của field.
- Đổi auth model hoặc permission semantics theo cách phá consumer.
- Thay đổi pagination/filtering/error semantics không tương thích.
- Thay đổi operation lifecycle hoặc idempotency behavior.
- Đổi resource identity hoặc reference format không thể chuyển đổi trong cùng version.

Không tạo v2 chỉ vì muốn đổi tên field nội bộ hoặc refactor implementation. Nếu có thể thêm field, alias, optional behavior hoặc adapter mà không làm consumer cũ lỗi, hãy cân nhắc additive evolution.

### Không duy trì nhiều major vô thời hạn

Mỗi major API tăng chi phí:
- Test matrix lớn hơn.
- Documentation và SDKs phải hỗ trợ nhiều contract.
- Security fixes phải backport.
- Metrics và support cần phân biệt version.
- Consumer migration kéo dài.

Hãy công bố support window, migration tooling và sunset date ngay khi phát hành major mới. Có thể dùng compatibility facade/gateway để chuyển đổi dần nhưng cần owner và ngày kết thúc.

## 7. Contract-first và consumer-driven contract testing

Một API/schema không nên chỉ được suy ra từ implementation. **Contract-first** định nghĩa request/response, validation, errors và semantics trước; code generator/server/client có thể được xây từ contract.

### Quy trình đề xuất

1. Mô tả use case và consumers.
2. Định nghĩa schema và behavior.
3. Review compatibility với version đang hỗ trợ.
4. Sinh server/client types nếu phù hợp.
5. Viết provider contract tests.
6. Consumer viết tests cho assumptions quan trọng.
7. CI xác minh provider không phá consumer contracts.
8. Publish immutable contract artifact và release notes.

### Provider tests và consumer tests

- Provider test chứng minh server thực hiện contract.
- Consumer-driven contract test ghi assumptions thực tế của client.
- Integration test kiểm tra wiring, auth và dependency thật trong môi trường thử nghiệm.
- End-to-end test kiểm tra hành trình nghiệp vụ đại diện.

Không dùng consumer-driven tests thay toàn bộ integration tests; chúng không luôn kiểm tra performance, network, policy hoặc data migration.

### Ví dụ contract test intent

~~~text
Given: portal client uses workload API v1
And:   client sends a valid WorkloadIntentV1
When:  provider accepts the request
Then:  response contains operationId and status
And:   unknown additive response fields are ignored
And:   existing error codes retain their documented meaning
And:   authorization is evaluated against the authenticated caller
~~~

## 8. Schema evolution: schema là hợp đồng dữ liệu

Schema xuất hiện ở nhiều lớp:

- API request/response.
- Event/message payload.
- Database tables/columns/indexes.
- Config files/environment variables.
- Service catalog entities/relations.
- Template inputs/outputs.
- Policy and capability descriptors.

Một thay đổi schema có thể **syntax-compatible nhưng semantics-breaking**. Ví dụ field `status` vẫn là string nhưng giá trị `READY` được dùng với nghĩa khác; consumer có thể xử lý sai mà không gặp lỗi parser.

### Những câu hỏi khi thay schema

1. Producer nào phát schema này?
2. Consumer nào đọc nó và version nào đang chạy?
3. Field có required/optional/default/nullable semantics gì?
4. Unknown fields/enums được xử lý ra sao?
5. Ordering, duplicate, retry và idempotency có ảnh hưởng không?
6. Data migration/backfill có cần thiết không?
7. Có thể chạy producer/consumer cũ và mới cùng lúc không?
8. Ai sở hữu registry, compatibility mode và deprecation?

**Schema owner phải quản cả syntax lẫn meaning.** Một schema registry không thể tự biết field `amount` là gross hay net nếu business contract không mô tả.

## 9. Thay đổi API schema an toàn

Các thay đổi additive thường dễ tương thích hơn nhưng vẫn cần điều kiện.

| Thay đổi | Thường an toàn? | Điều kiện/rủi ro |
| --- | --- | --- |
| Thêm response field optional | Có thể | Consumer bỏ qua unknown fields |
| Thêm request field optional | Có thể | Server có default hợp lệ |
| Thêm enum value | Có điều kiện | Client phải xử lý unknown enum |
| Xóa field optional | Không luôn | Consumer có thể còn dùng |
| Đổi string thành number | Thường breaking | Client/parser/schema thay đổi |
| Đổi nullable thành required | Breaking | Dữ liệu/request cũ thiếu field |
| Đổi default | Có thể breaking | Behavior đổi dù payload không đổi |
| Đổi ordering/side effects | Có thể breaking | Consumer assumptions thay đổi |

### Field deprecation

Một field deprecated cần:
- Ghi rõ thay thế.
- Giữ behavior cũ trong support window.
- Emit warning/usage telemetry phù hợp, tránh log payload nhạy cảm.
- Thông báo consumer owners.
- Có migration guide.
- Xác nhận usage đã về 0 hoặc có exception.
- Xóa trong major version theo policy.

Không xóa field chỉ vì grep repository hiện tại không thấy; consumer có thể ở repo khác, external integration hoặc deployed artifact cũ.

## 10. Event schema: producer và consumer không deploy cùng lúc

Trong hệ thống event-driven, producer và consumer thường có release cadence độc lập. Một event schema mới phải tương thích trong giai đoạn hai phiên bản cùng tồn tại.

### Ví dụ event v1

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "orderId": "ord-123",
  "amountMinor": 125000,
  "currency": "VND"
}
~~~

### Thêm field optional ở v2

~~~json
{
  "eventType": "OrderCreated",
  "eventVersion": 2,
  "orderId": "ord-123",
  "amountMinor": 125000,
  "currency": "VND",
  "salesChannel": "mobile"
}
~~~

Nếu consumer cũ bỏ qua field chưa biết, thêm `salesChannel` có thể tương thích. Nhưng nếu producer bắt đầu **đổi semantics** của `amountMinor` hoặc dùng enum mới mà consumer không hiểu, chỉ tăng `eventVersion` không tự giải quyết. Phải có contract và compatibility policy.

### Envelope và payload

Một event envelope thường chứa:
- Event ID và type.
- Schema/version reference.
- Producer identity.
- Occurred-at timestamp.
- Correlation/causation IDs.
- Payload.
- Optional tenant/partition metadata theo policy.

Không đưa secrets, raw customer data hoặc payload không cần thiết vào envelope/logs. Correlation IDs cần được kiểm soát retention và privacy.

### Consumer strategy

- Ignore unknown optional fields.
- Reject/route to quarantine unknown incompatible versions theo policy.
- Hỗ trợ nhiều schema trong migration window khi cần.
- Dùng idempotency key và xử lý redelivery.
- Theo dõi schema parse failures và DLQ.
- Không giả định mọi consumer nâng cấp cùng thời điểm.

## 11. Database schema evolution: expand-and-contract

Database migration là thay đổi có trạng thái và thường không rollback đơn giản. Một migration có thể tác động đồng thời app cũ, app mới, worker và báo cáo.

### Quy trình expand-and-contract

~~~mermaid
flowchart TD
    A[Current schema + old application] --> B[Expand: add compatible structure]
    B --> C[Deploy code compatible with old and new schema]
    C --> D[Backfill / dual-read or dual-write if needed]
    D --> E[Switch reads and verify correctness]
    E --> F[Stop old writers and consumers]
    F --> G[Contract: remove obsolete structure]
    G --> H[New schema + new application only]
~~~

### Ví dụ thêm cột

~~~sql
-- Expand: thêm cột nullable để code cũ vẫn hoạt động
ALTER TABLE orders ADD COLUMN fulfillment_region VARCHAR(32);

-- Backfill theo batch và theo dõi tiến độ.
-- Chỉ sau khi mọi writer/consumer đã chuyển đổi mới cân nhắc NOT NULL.
~~~

Không chạy backfill khổng lồ trong một transaction nếu gây lock hoặc replication lag. Dùng batch, checkpoint, throttling, observability và khả năng resume.

### Contract phase cần trì hoãn

Chỉ xóa cột cũ sau khi:
- Mọi writer cũ đã ngừng.
- Mọi reader/reporting/ETL consumer đã migration.
- Backfill và data validation đạt.
- Retention/audit yêu cầu đã được xem xét.
- Rollback window không còn cần schema cũ.
- Owner chấp nhận việc không thể rollback về code cũ theo cách đơn giản.

**Rollback app và rollback database schema là hai quyết định khác nhau.** Với destructive migration, roll-forward thường an toàn hơn.

## 12. Configuration schema và default evolution

Configuration schema cũng là API của platform. Một field như `replicas`, `exposure`, `healthPath` hay `timeout` có thể xuất hiện trong project template, runtime profile và self-service API.

### Các rủi ro

- Default mới thay đổi behavior của service đã tạo trước đây.
- Field optional được đổi thành required khiến pipeline cũ fail.
- Enum value bị đổi hoặc xóa.
- Một field được đổi đơn vị nhưng giữ tên.
- Unknown fields bị silently ignored ở adapter.
- Environment overlays có precedence khác nhau.

### Ví dụ schema có version

~~~yaml
apiVersion: idp.example/v2
kind: WorkloadIntent
metadata:
  name: orders-api
spec:
  runtimeProfileRef: http-standard@3.2.0
  health:
    readiness:
      path: /readyz
      initialDelaySeconds: 5
  scaling:
    minReplicas: 2
    maxReplicas: 8
~~~

Đây là schema IDP minh họa, không phải Kubernetes object mặc định. `apiVersion` định danh contract của WorkloadIntent; `runtimeProfileRef` định danh một capability/profile độc lập. Khi API v2 thay đổi, adapter cần biết cách đọc v1 và chuyển đổi có kiểm chứng nếu vẫn hỗ trợ.

### Default phải được version hóa hoặc materialize

Nếu template chỉ sinh `replicas: 2` và không ghi profile version, runtime có thể nhận default mới sau này khiến workload thay đổi bất ngờ. Có thể:
- Materialize các giá trị có ý nghĩa vào generated project.
- Pin profile/version trong workload intent.
- Có policy rõ cho defaults động và thông báo khi default thay đổi.
- Dùng migration explicit cho existing services.

Không để một bản cập nhật template âm thầm sửa mọi service đã tạo trước đó.

## 13. Project template versioning: template sinh code, không phải runtime controller

Project template tạo repository và cấu hình khởi đầu: source skeleton, pipeline, manifest, docs, catalog metadata và default configuration. Sau khi repository được sinh, **nó trở thành một artifact độc lập do team sở hữu**, trừ khi có cơ chế update rõ.

### Template version nên ghi gì?

- Template ID/version và immutable revision.
- Input schema và validation rules.
- File set được sinh, conditional logic và hooks.
- Runtime profile/API version dependencies.
- CI/CD workflow version và security defaults.
- Documentation/changelog.
- Supported project types/languages.
- Upgrade path và migration notes.
- Owner/support channel.

### Ví dụ template metadata

~~~yaml
apiVersion: idp.example/v1
kind: ProjectTemplate
metadata:
  id: service-http
  version: 2.3.0
  ownerRef: group:default/developer-platform
spec:
  inputsSchema: schemas/service-http-inputs-v3.json
  generated:
    runtimeIntentApi: workload-api/v1
    runtimeProfile: http-standard@3.2.0
    catalogSchema: service-catalog/v2
  support:
    status: SUPPORTED
    minimumCliVersion: 1.7.0
~~~

Các trường trên là schema minh họa. Một template registry thật cần pin source digest, validate input schema và kiểm tra dependency references còn được hỗ trợ.

### Template version không phải version ứng dụng sinh ra

Nếu một template tạo project `orders-api`, version `service-http@2.3.0` mô tả nguồn khởi tạo. Sau đó team Checkout có thể phát hành app `2.4.1` hoặc commit khác; không nên tự động đổi app version theo template version.

## 14. Template updates: sửa nguồn và nâng project đã sinh là hai việc

Có hai loại thay đổi thường bị nhầm:

1. **Template source update:** lần tạo project mới dùng nội dung template mới.
2. **Generated project upgrade:** repository đã sinh nhận một migration/update có kiểm soát.

Khi template chuyển từ 2.3 lên 3.0, các repository hiện hữu không tự nhiên nhận CI workflow, security defaults hoặc schema mới. Cần một **upgrade mechanism** riêng như generated patch, codemod, migration PR hoặc explicit user action.

### Một quy trình nâng template

1. Xác định version template hiện tại và file ownership trong project.
2. So sánh template mới với generated project hiện tại.
3. Chỉ rõ file do template quản, file do developer quản và conflict.
4. Chạy migration/codemod trong branch hoặc PR riêng.
5. Validate build, tests, policy, runtime compatibility.
6. Developer review diff và merge.
7. Cập nhật template version metadata sau khi migration đạt.
8. Theo dõi adoption và các repository chưa nâng.

### Không overwrite customizations

Nếu template update ghi đè toàn bộ `catalog-info.yaml`, workflow hoặc Dockerfile, nó có thể xóa thay đổi hợp lệ của team. Generated project nên có:
- Marker/metadata chỉ rõ file generated.
- Ownership boundaries hoặc merge strategy.
- Migration scripts có version và idempotency.
- Conflict report.
- Preview diff và rollback bằng Git.
- Human review cho file có customization.

### Codemod không phải phép biến đổi vô hại

Một codemod có thể thay hàng trăm file. Chạy trước trên representative repositories, test fixtures và dry-run. Không tự động merge PR thay đổi production behavior nếu policy yêu cầu owner review.

## 15. Runtime profiles và capability packages

Runtime profile là hợp đồng về cách workload chạy: resources, health, scaling, networking bindings, lifecycle và observability. **Capability bundle** có phạm vi rộng hơn, có thể bao gồm controllers, CRDs, policy, adapters, shared services và supported profiles.

### Quan hệ khái niệm

~~~mermaid
flowchart TD
    T[Project Template] --> I[Workload Intent API]
    I --> R[Runtime Profile]
    R --> A[Provider Adapter]
    A --> K[Runtime Provider]
    C[Platform Capability Bundle] --> R
    C --> A
    C --> P[Policy Bundle]
    C --> S[Shared Services: DNS, gateway, telemetry]
    P --> I
~~~

Một template có thể tham chiếu API v1, runtime profile v3 và catalog schema v2. Capability bundle cluster có thể hỗ trợ tổ hợp đó; provider adapter ánh xạ intent sang Kubernetes hoặc managed runtime. **Không nhất thiết mọi component cùng có version 3**.

### Bundle metadata

Một capability bundle nên công bố:
- Bundle ID/version/digest.
- Required control-plane/adapter versions.
- Provider and cluster compatibility.
- CRD/API dependencies.
- Runtime profiles và policy references.
- Upgrade order, health checks và rollback/roll-forward.
- Consumer inventory và support window.
- Security review và release evidence.

### Bundle là một tập đã kiểm chứng

Không chỉ gom các version strings vào một YAML. Bundle phải có integration tests chứng minh các controller, policy, adapters và profiles hoạt động cùng nhau trong provider/environment cụ thể.

## 16. Provider adapter và capability negotiation

Một IDP có thể chạy trên Kubernetes, VM, managed container hoặc serverless. Provider adapters chuyển một intent trung lập thành thao tác cụ thể. Nhưng các runtime không hỗ trợ cùng một feature.

### Capability negotiation

Trước khi apply, control plane cần hỏi/resolve:
- Provider/runtime type và version.
- Region/cluster/environment.
- Supported workload kinds.
- Scaling modes và bounds.
- Health/readiness semantics.
- Identity, networking, storage và endpoint support.
- Resource limits và quota.
- Unsupported fields hoặc behavior differences.

### Capability matrix ví dụ

| Feature | Kubernetes cluster A | Managed container B | Serverless C |
| --- | --- | --- | --- |
| HTTP service | Supported | Supported | Supported |
| Queue worker | Supported | Supported | Conditional |
| Scale-to-zero | Adapter/controller dependent | Provider dependent | Supported by selected mode |
| Custom node selector | Supported if pool exists | Unsupported | Unsupported |
| Stateful volume | CSI/storage policy dependent | Provider dependent | Limited/unsupported |
| Custom admission | Platform managed | Provider policy hooks only | Provider policy hooks only |
| Per-pod identity | Workload identity integration | Task/service identity | Invocation/runtime identity |

Đây là bảng minh họa. **Không hardcode giả định** vào template; capability registry phải được cập nhật từ adapter/provider versions và tests.

### Fail fast với field không hỗ trợ

Nếu developer yêu cầu `nodeSelector` nhưng runtime managed không expose node scheduling, API phải trả `UNSUPPORTED_FIELD` hoặc đề xuất profile tương đương. Silently bỏ field có thể làm developer tin rằng workload được đặt trên phần cứng/region đã yêu cầu trong khi thực tế không phải vậy.

## 17. Version dependency và compatibility matrix

Mỗi artifact có dependencies và constraints. Một release template có thể yêu cầu CLI tối thiểu, API version, runtime profile và capability bundle.

### Ví dụ dependency constraints

~~~yaml
artifact:
  id: service-http
  version: 3.0.0
requires:
  cli: ">=1.8.0 <3.0.0"
  workloadApi: ">=2.0.0 <3.0.0"
  runtimeProfile:
    id: http-standard
    range: ">=4.0.0 <5.0.0"
  catalogSchema: ">=2.0.0 <3.0.0"
~~~

Ví dụ range là syntax minh họa; resolver phải định nghĩa semantics chính xác, đặc biệt prerelease, upper bound và transitive dependencies.

### Compatibility matrix nên là dữ liệu có thể truy vấn

| Template | CLI | Workload API | Runtime profile | Capability bundle | Status |
| --- | --- | --- | --- | --- | --- |
| service-http 2.3 | 1.7+ | v1 | http-standard 3.x | cluster-runtime 6.x | Maintenance |
| service-http 3.0 | 1.8+ | v2 | http-standard 4.x | cluster-runtime 7.x | Supported |
| worker-queue 2.1 | 1.8+ | v2 | queue-worker 2.x | cluster-runtime 7.x | Supported |
| service-http 1.x | 1.4+ | v1 legacy | http-standard 2.x | cluster-runtime 5.x | Deprecated |

Dữ liệu minh họa không thể dùng làm policy thật. Registry cần tính compatibility theo **tổ hợp và environment**, không chỉ nhìn version từng component độc lập.

### Không tạo matrix bằng tay rồi để stale

Có thể generate matrix từ package metadata, integration test results, provider capabilities và release records. Mỗi ô phải có source/evidence timestamp và trạng thái verified/unknown.

## 18. Pinning, ranges và lockfiles

Một workload nên biết nó đang dùng profile/bundle nào. Có ba kiểu dependency reference:

- **Exact pin:** `http-standard@3.2.0`.
- **Compatible range:** `>=3.2.0 <4.0.0`.
- **Floating channel:** `stable`, `latest` hoặc `recommended`.

### Khi nào dùng?

| Cách | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Exact pin | Tái lập và audit tốt | Có thể bỏ lỡ patch/security update |
| Range | Tự nhận bản compatible trong phạm vi | Kết quả resolve có thể khác theo thời điểm |
| Floating channel | Dễ dùng, luôn theo bản mới | Hành vi thay đổi mà không có commit rõ |
| Lockfile/resolved manifest | Ghi lại phiên bản thực đã resolve | Cần refresh/upgrade có kiểm soát |

### Khuyến nghị

- Production workloads: pin hoặc lock resolved version/digest, có quy trình update.
- Dev/preview: có thể dùng recommended channel nếu rủi ro được chấp nhận và version được materialize trong operation record.
- Security patches: có thể cần policy override có audit và rollout khẩn cấp.
- Template: pin minimum CLI/API/profile compatibility nhưng publish lock/resolution khi generate.
- Capability bundle: pin toàn bộ component versions theo tested set.

### Lockfile minh họa

~~~yaml
# idp-lock.yaml - schema khái niệm
lockVersion: 1
resolvedAt: "2026-12-01T09:00:00Z"
artifacts:
  workloadApi:
    version: 2.1.0
    digest: sha256:API_DIGEST
  runtimeProfile:
    version: 4.0.2
    digest: sha256:PROFILE_DIGEST
  capabilityBundle:
    version: 7.0.1
    digest: sha256:BUNDLE_DIGEST
  providerAdapter:
    version: 5.3.0
    digest: sha256:ADAPTER_DIGEST
~~~

Không coi lockfile là quyền bypass policy. Apply vẫn phải xác thực artifact, signature, provider compatibility và current policy.

## 19. Version registry và service catalog

Một registry lưu artifact/version metadata; service catalog liên kết **consumer đang dùng version nào** và trạng thái lifecycle.

### Registry nên cung cấp

- Publish immutable versions.
- Verify signature/digest.
- Store schema/changelog/dependencies.
- Track support/deprecation.
- Resolve version constraints.
- Query compatibility.
- Retain artifacts/evidence.
- Prevent overwrite/reuse of released version.

### Catalog nên cung cấp

- Service owner và environment.
- Template version lúc khởi tạo và last migration.
- API/schema/profile/bundle versions đang dùng.
- Desired và observed runtime capability revisions.
- Consumer/dependency links.
- Support status, deprecation dates và exception.
- Upgrade recommendation và migration status.

### Nguồn sự thật

| Metadata | Source of truth gợi ý |
| --- | --- |
| Template release version | Template registry |
| API schema version | API contract repository/registry |
| Event schema version | Schema registry |
| Artifact digest | Image/artifact registry |
| Runtime profile | Platform capability registry |
| Cluster bundle | Platform release repository + observed inventory |
| Service adoption | Catalog/runtime inventory |
| Approval/exception | Governance/change record |
| Migration completion | Upgrade operation/PR/provider readback |

Không để mỗi hệ thống tự viết lại version của nhau. Catalog nên ingest references và verified observations, có timestamp và ownership rõ.

## 20. Deprecation: thông báo trước khi ngừng hỗ trợ

Deprecation là trạng thái cho biết artifact/capability **sẽ ngừng được khuyến nghị hoặc hỗ trợ vào một thời điểm**. Nó không nhất thiết có nghĩa lập tức ngừng chạy.

### Vòng đời version

~~~mermaid
stateDiagram-v2
    [*] --> PREVIEW
    PREVIEW --> SUPPORTED
    SUPPORTED --> DEPRECATED
    DEPRECATED --> END_OF_SUPPORT
    END_OF_SUPPORT --> RETIRED
    PREVIEW --> RETIRED
    SUPPORTED --> RETIRED
~~~

### Các mốc cần công bố

| Trạng thái | Ý nghĩa | Chính sách |
| --- | --- | --- |
| Preview | Thử nghiệm, giới hạn | Không có production support mặc định |
| Supported | Có owner, tests, support | Được dùng trong scope công bố |
| Deprecated | Có replacement hoặc lịch kết thúc | Không dùng cho project mới nếu đã công bố |
| End of support | Không còn nhận bug/security fixes theo contract | Migration/exception bắt buộc theo risk |
| Retired | Artifact/capability không còn được cung cấp | Không resolve cho operation mới |

### Deprecation notice cần có

- Artifact ID/version và consumer inventory.
- Lý do: security, EOL, compatibility, cost hoặc product direction.
- Replacement và migration guide.
- Announcement date, support end date và retirement date.
- Required action và owner.
- Exception process và expiry.
- Dashboard theo dõi adoption/migration.
- Contact và escalation.

**Không xóa version trước khi biết ai đang dùng.** Với API public hoặc event schema, consumer có thể nằm ngoài tổ chức; cần usage telemetry và communication phù hợp.

## 21. Migration plan: chuyển consumer theo cohort

Một migration lớn nên chia thành các cohort để kiểm soát risk.

1. **Inventory:** tìm tất cả service/template/repo/environment đang dùng version cũ.
2. **Classify:** production criticality, owner, dependency và customizations.
3. **Validate target:** compatibility matrix, test evidence và provider support.
4. **Pilot:** chọn service đại diện, chạy migration trên dev/staging.
5. **Automate:** codemod, CLI migration hoặc PR generation nếu có thể.
6. **Canary:** nâng một cohort production nhỏ.
7. **Observe:** errors, deployment failures, policy denies, DX feedback.
8. **Expand:** tiếp tục các cohort còn lại.
9. **Enforce:** chặn version cũ theo deadline đã công bố, với exception có kiểm soát.
10. **Retire:** xác nhận không còn consumers và thu hồi artifacts/resources.

### Migration status minh họa

~~~text
DISCOVERED -> PLANNED -> PREVIEWED -> IN_PROGRESS
            -> VALIDATING -> COMPLETED
            -> BLOCKED -> EXCEPTION_REQUESTED
            -> ROLLED_BACK / RETRY
~~~

Mỗi operation cần owner, source version, target version, expected revision, diff, logs, tests và rollback/recovery status. Không chỉ đánh dấu migrated khi PR được tạo; cần biết target version đã chạy ở environment nào.

## 22. Migration tooling và generated project upgrades

Tooling có thể giảm toil nhưng cần an toàn:

- **CLI upgrade command:** phát hiện template/profile/API version và đề xuất thay đổi.
- **Codemod:** chuyển cấu trúc code/config theo rule có test.
- **Generated PR:** tạo branch/PR để owner review.
- **Schema converter:** đọc payload cũ và chuyển sang schema mới.
- **Compatibility shim:** hỗ trợ giai đoạn hai version cùng tồn tại.
- **Policy linter:** cảnh báo deprecated fields/capabilities trước apply.
- **Inventory scanner:** tìm repo/service chưa khai version hoặc đang dùng version cũ.

### Yêu cầu cho migration tool

- Idempotent: chạy lại không làm hỏng state.
- Dry-run và diff.
- Không xóa customization không thuộc template.
- Có preconditions và postconditions.
- Ghi operation ID và audit.
- Fail rõ khi conflict/unknown syntax.
- Có test fixtures cho các pattern thực tế.
- Có cách phục hồi từ partial failure.

### Đừng auto-merge mọi migration

Nếu migration thay security context, public endpoint, database schema hoặc business behavior, cần review của owner và có thể cả Security/Data Owner. Mức tự động hóa phải theo blast radius.

## 23. Rollout phiên bản platform package an toàn

Một capability bundle có thể nâng API server add-on, CRDs, controller, policy và adapter. Thứ tự nâng quan trọng.

### Upgrade dependency order

Ví dụ một bundle cần:
1. Kiểm tra provider/Kubernetes compatibility.
2. Nâng CRD/API definitions theo cách tương thích.
3. Nâng controller/operator.
4. Nâng provider adapter.
5. Publish runtime profile/policy mới.
6. Enable capability cho cohort.
7. Verify observed status và consumers.

Đây chỉ là thứ tự mẫu; một số hệ thống yêu cầu controller cũ chạy trước CRD mới hoặc migration cụ thể. **Phải theo upgrade contract của từng component**, không áp thứ tự chung.

### Canary và health gates

- Controller reconcile success/queue age.
- Admission latency/deny rates.
- API error rate.
- DNS/gateway/network synthetic tests.
- Representative workloads.
- Resource usage/capacity.
- Consumer compatibility tests.
- Security/audit pipeline health.

Nếu bundle lỗi, dừng mở rộng cohort và xác định rollback/roll-forward. Không rollback CRD/storage/data migration một cách mù quáng nếu đã có object dùng schema mới.

## 24. API gateway và compatibility facade

Khi cần hỗ trợ nhiều API versions, một facade có thể route hoặc transform request/response. Nhưng nó không thể tự sửa mọi semantic differences.

### Khi facade hữu ích

- Thêm alias cho endpoint mới.
- Chuyển field cũ sang field mới có mapping rõ.
- Chuyển auth token format trong migration.
- Ghi usage telemetry theo API version.
- Cho phép consumer migration từng bước.

### Khi facade không đủ

- Business meaning thay đổi.
- Operation lifecycle khác.
- Data consistency semantics đổi.
- Một permission mới cần approval.
- Old API behavior không thể mô phỏng an toàn.

Không giữ facade vô hạn. Có owner, tests, sunset date và usage-based removal. Facade cũng là một production dependency cần SLO và security review.

## 25. Policy bundle và versioning của security controls

Policy version có thể thay đổi hành vi deploy dù API/schema không đổi. Ví dụ `runtime-guardrails@5.0` chặn image unsigned; một workload cũ vẫn dùng image hợp lệ về mặt syntax nhưng không đạt trust policy mới.

### Policy release cần công bố

- Policy ID/version/digest.
- Scope: org, cluster, environment, namespace, workload type.
- Rule changes và reason codes.
- Audit-only/warn/enforce mode.
- Exception/expiry semantics.
- False-positive tests và negative tests.
- Rollout plan và rollback/override authority.
- Impacted consumer inventory.

### Audit trước khi enforce

Với policy mới, có thể chạy audit-only hoặc report mode để tìm workloads bị ảnh hưởng, sau đó remediation window, canary enforce và rollout theo cohort. Với lỗ hổng nghiêm trọng, enforcement khẩn cấp có thể cần thiết; phải ghi quyết định, risk và communication.

**Không dùng policy version làm chi tiết ẩn.** Developer cần biết tại sao request bị deny, policy nào áp dụng và đường khắc phục hợp lệ.

## 26. Versioning của CLI, SDK và portal

Developer tooling cũng có compatibility lifecycle.

| Client | Cần version gì? | Lưu ý |
| --- | --- | --- |
| CLI | Binary version, API versions supported | Có thể yêu cầu minimum version |
| SDK | Package version và API model generation | Generated types có thể stale |
| Portal frontend | Frontend release/API contract | Rollout nhiều browser sessions |
| CI plugin/action | Plugin version, CLI/API compatibility | Pipeline cũ tồn tại lâu |
| Template generator | Template engine/schema version | Output reproducibility |
| GitOps controller | Controller version, CRDs, API compatibility | Reconcile behavior |
| Provider adapter | Provider/runtime version matrix | Feature negotiation |

### Client-server compatibility

Một portal frontend mới có thể gọi API field chỉ backend mới hỗ trợ. Dùng staged rollout, backward-compatible API additions hoặc capability negotiation. Với CLI, server có thể trả `MINIMUM_CLIENT_VERSION` cùng hướng dẫn upgrade; không nên từ chối client cũ một cách đột ngột nếu chưa công bố support window, trừ yêu cầu bảo mật khẩn cấp.

### Generated SDK

Pin generator version và OpenAPI input digest để tái lập. Khi regenerate, review diff, unknown enums, nullable semantics, date/time format và retry behavior. Code generation không bảo đảm client semantics đúng.

## 27. Security và supply chain của versioned artifacts

Version registry là một bề mặt supply chain. Kẻ tấn công có thể cố publish version mới, thay tag, chiếm package name hoặc đưa dependency độc hại vào template.

### Controls cần có

- Publisher identity và role-based publish permission.
- Immutable version/digest; không overwrite release.
- Signature/attestation và trusted builder.
- Dependency scanning/SBOM.
- Review/approval cho template hooks và scripts.
- Provenance của generated project.
- Registry retention/backup và audit.
- Namespace/name reservation để chống dependency confusion.
- Consumer pinning/lockfiles.
- Revocation/yank process khi artifact bị compromise.

### Yank/revoke khác deprecate

- **Deprecate:** khuyên consumer chuyển sang version khác theo lịch.
- **Yank:** ngừng cung cấp version cho các resolve mới vì có vấn đề, nhưng có thể còn metadata.
- **Revoke:** đánh dấu artifact/signature/identity không còn được tin cậy.
- **Retire:** ngừng hỗ trợ và loại khỏi distribution theo lifecycle.

Không xóa evidence khi revoke. Giữ audit và mapping consumer để tìm nơi đang chạy artifact bị ảnh hưởng.

## 28. API/schema registry và governance

Một registry tốt phải hỗ trợ cả publish lẫn consumer discovery.

### Registry capabilities

- Namespace và ownership.
- Immutable schema versions.
- Compatibility mode theo format.
- Schema validation on publish/consume.
- References/dependencies.
- Deprecation and lifecycle metadata.
- Usage/consumer inventory.
- Audit and access controls.
- Documentation/examples.
- Migration and diff tooling.

### Governance không nên biến thành bottleneck

Đặt rule tự động cho thay đổi additive có test pass; yêu cầu review chuyên môn cho semantic breaking changes, data classification, public API hoặc security changes. Có thể phân loại:
- Low risk: auto-validate và publish.
- Medium risk: owner review.
- High risk: consumer/security/data review và migration plan.

Một schema registry không thay product/API ownership. Team vẫn cần chịu trách nhiệm semantics và consumer impact.

## 29. Compatibility testing strategy

Một version chỉ nên được đánh dấu supported khi có evidence tương ứng.

### Các lớp test

| Test | Phạm vi | Mục tiêu |
| --- | --- | --- |
| Schema validation | Một artifact | Syntax/types/constraints |
| Compatibility diff | Old vs new schema | Phát hiện breaking changes |
| Provider contract | API/service | Behavior theo spec |
| Consumer contract | Client/consumer | Assumptions của consumer |
| Golden fixtures | Template/config | Output ổn định và migration |
| Adapter conformance | Provider adapter | Intent mapping chính xác |
| Bundle integration | Capability bundle | Components tương thích |
| Upgrade test | Old state to new | Migration và rollback/roll-forward |
| Security negative tests | Policy | Deny behavior và bypass resistance |
| End-to-end | Developer journey | Tạo, deploy, observe và upgrade |

### Test matrix phải đại diện

- Supported Kubernetes/provider versions.
- Dev/staging/production policies.
- Template generated projects hiện tại và cũ.
- API clients/CLI versions trong support window.
- Workload kinds: HTTP, worker, job, stateful.
- Existing customizations và legacy schemas.
- Partial failure/rollback.

Không cần test mọi tổ hợp vô hạn. Chọn pairwise/representative matrix có risk-based coverage và công bố unsupported combinations.

## 30. Quan sát adoption, compatibility và deprecation

Versioning cần dữ liệu để biết ai bị ảnh hưởng.

### Metrics gợi ý

- Consumer count theo artifact/version.
- % services trên supported versions.
- % production workloads có pinned digest/profile.
- Deprecated version adoption và age.
- Migration completion/blocked/exception rates.
- Breaking change escape rate.
- API version usage và client distribution.
- Schema validation failures/DLQ parse failures.
- Template upgrade PR success/conflict rate.
- Capability bundle rollout failure rate.
- Time from release to adoption.
- Support tickets liên quan version incompatibility.

### Dashboard nên trả lời

1. Có bao nhiêu consumer đang dùng version cũ?
2. Consumer nào là production-critical?
3. Phiên bản mới đã được kiểm chứng trên provider/environment nào?
4. Ai đang bị block và lý do?
5. Deadline deprecation gần nhất?
6. Exception nào sắp hết hạn?
7. Có thể retire version cũ chưa?

Tránh chỉ đo “số version đã phát hành”. Nhiều version không đồng nghĩa tiến hóa tốt; quan trọng là consumer migration an toàn và chi phí duy trì hợp lý.

## 31. Tình huống tổng hợp: nâng template, API, schema và capability bundle

**Bối cảnh:** IDP đang hỗ trợ `service-http@2.3.0`, `workload-api/v1`, `OrderCreated/v4`, `http-standard@3.2.0` và `cluster-runtime@6.4.0`. Platform muốn đưa ra template 3.0, API v2, event schema v5, runtime profile 4.0 và capability bundle 7.0.

### Bước 1 — Inventory

Registry/catalog tìm:
- Repository được tạo từ template 2.3.
- CLI/portal clients đang gọi API v1.
- Producers/consumers của event schema v4.
- Workloads pin runtime profile 3.2.
- Clusters đang chạy bundle 6.4 và adapter versions tương ứng.

### Bước 2 — Compatibility review

API v2 loại bỏ một field legacy; cần deprecation window và facade. Event v5 thêm metadata nhưng giữ consumer compatibility nếu unknown fields được bỏ qua. Runtime profile 4.0 đổi semantics shutdown timeout; cần test app readiness/drain. Template 3.0 đổi CI workflow và generated catalog schema; cần migration PR cho repo cũ. Bundle 7.0 nâng controller/CRD; cần provider upgrade order và canary.

### Bước 3 — Phát hành theo dependency

- Publish API v2 cùng giai đoạn hỗ trợ API v1.
- Nâng adapter/backend để hỗ trợ v1 và v2.
- Publish schema v5 với compatibility tests.
- Publish runtime profile 4.0 và capability bundle 7.0 sau integration tests.
- Publish template 3.0 với dependency constraints và minimum CLI.
- Tạo migration tooling cho existing projects.

### Bước 4 — Pilot

Một service API, một worker và một scheduled job đại diện được nâng trên dev/staging. Tests xác minh:
- Generated project build/deploy được.
- API v2 client và facade hoạt động.
- Producer/consumer event v4/v5 tương thích trong giai đoạn coexistence.
- Runtime profile 4.0 không phá drain/health.
- Bundle 7.0 hoạt động trên provider matrix.
- Rollback/recovery có bằng chứng.

### Bước 5 — Canary và adoption

Nâng một cohort production nhỏ, theo dõi deployment failures, policy denies, latency, worker lag, schema parse errors và support tickets. Catalog hiển thị version desired/observed và migration state. Nếu lỗi, pause cohort; không ép toàn bộ teams nâng đồng loạt.

### Bước 6 — Deprecate và retire

Sau migration window:
- Chặn tạo project mới từ template cũ.
- Ngừng nhận request API v1 theo sunset plan.
- Đảm bảo không còn consumers schema v4 trước khi ngừng publish.
- Chuyển workloads khỏi profile cũ.
- Nâng cluster bundles/adapter theo support matrix.
- Xử lý exceptions có thời hạn.
- Retire version cũ khi consumer inventory và evidence đạt.

**Mỗi artifact có timeline riêng**, nhưng dependency map bảo đảm không loại một API/schema mà template hoặc adapter vẫn cần.

## 32. Checklist nghiệm thu versioning và evolution

### Identity và compatibility

- [ ] Mỗi API/schema/template/profile/bundle/adapter có owner và version identity.
- [ ] Released artifacts bất biến, có digest/source revision.
- [ ] SemVer được áp theo contract và semantics, không theo kích thước code diff.
- [ ] Backward/forward compatibility được định nghĩa theo consumer direction.
- [ ] Dependency constraints và compatibility matrix có thể truy vấn.
- [ ] Production pin/lock version và ghi resolved state.

### Schema và API

- [ ] API request/response/errors có schema và contract tests.
- [ ] Major API changes có deprecation/sunset và migration path.
- [ ] Event schemas xét producer/consumer coexistence, ordering và idempotency.
- [ ] Database changes theo expand-and-contract và backfill verification.
- [ ] Config defaults/units/enums được version hóa và không đổi âm thầm.
- [ ] Unknown fields/enums có semantics được công bố.

### Template và platform package

- [ ] Template version tách khỏi app version sinh ra.
- [ ] Existing generated projects có migration/update path.
- [ ] Template updates có dry-run/diff, không overwrite customization.
- [ ] Runtime profiles, policy bundles, capability bundles và adapters có dependencies rõ.
- [ ] Provider capability negotiation từ chối field không hỗ trợ.
- [ ] Bundle integration/upgrade tests chứng minh tested set tương thích.

### Lifecycle và operations

- [ ] Registry có immutable publish, signature, provenance và audit.
- [ ] Catalog cho biết consumer/version/environment/observed state.
- [ ] Deprecation có owner, reason, dates, replacement và exception expiry.
- [ ] Migration chia cohort, có status và rollback/roll-forward.
- [ ] Security yank/revoke/retire có consumer inventory và evidence retention.
- [ ] Metrics theo dõi adoption, migration, incompatibility và support cost.
- [ ] Có compatibility, upgrade, partial-failure và security negative tests.

### Câu hỏi tự luyện

1. Vì sao một PATCH release có thể vẫn phá behavior nếu default thay đổi?
2. API document version và URL major version khác nhau thế nào?
3. Khi thêm enum value, client cũ cần xử lý ra sao để tránh lỗi?
4. Vì sao event producer và consumer phải tương thích trong giai đoạn deploy lệch thời điểm?
5. Tại sao database schema migration thường dùng expand-and-contract?
6. Template version có tự động cập nhật repository đã sinh không? Cần cơ chế gì?
7. Khi capability bundle nâng controller và CRD, cần kiểm tra dependencies và thứ tự upgrade nào?
8. Exact pin và floating channel có đánh đổi gì trong production?
9. Deprecate, yank, revoke và retire khác nhau thế nào?
10. Làm thế nào biết có thể ngừng hỗ trợ API/schema/template version cũ?

**Kết luận:** quản lý phiên bản API, schema, template và gói khả năng nền tảng là cách IDP tiến hóa có kiểm soát khi số lượng consumer và runtime ngày càng lớn. Mỗi artifact cần identity, owner, compatibility rules, dependency constraints và lifecycle riêng; registry/catalog phải cho biết ai đang dùng gì; migration tooling và tests phải giúp consumer nâng cấp theo cohort; deprecation phải có thông báo, thời hạn và phương án phục hồi. Khi versioning trở thành một hợp đồng có thể kiểm chứng thay vì một nhãn số, platform có thể đổi mới nhanh mà vẫn giữ các service đang chạy ổn định, bảo mật và có thể tái lập.
