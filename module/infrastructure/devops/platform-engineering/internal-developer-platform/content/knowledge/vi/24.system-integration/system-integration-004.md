# Phiên bản hóa hợp đồng tích hợp và kiểm tra khả năng tương thích

Một **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các *golden paths* chuẩn. Portal gửi yêu cầu tới self-service API; workflow gọi adapter Git, CI, Kubernetes, cloud và service catalog; webhook hoặc event cập nhật tiến trình; verifier đọc tài nguyên thật để xác minh hoàn tất. Các thành phần đó **không được triển khai và nâng cấp đồng thời một cách tuyệt đối**: một job có thể chờ approval trong nhiều ngày, consumer event có thể bị chậm hàng giờ, một SDK provider có thể đổi kiểu lỗi, và một nhóm khác vẫn đang dùng phiên bản CLI cũ.

Nếu không có chiến lược **phiên bản hóa hợp đồng tích hợp**, thay đổi tưởng chừng nhỏ có thể làm hệ thống báo kết quả sai. Ví dụ: trước đây trường `status=SUCCEEDED` chỉ có nghĩa provider nhận yêu cầu; phiên bản mới dùng nó với nghĩa database đã `READY`. Dù payload JSON không đổi, các consumer cũ có thể ngừng polling quá sớm hoặc xóa dữ liệu dựa trên trạng thái không đúng. Ngược lại, một consumer mới yêu cầu thêm trường `resourceUid` sẽ không đọc được event cũ trong broker nếu không có đường tương thích.

Bài thuộc chương **Tích hợp hệ thống**, mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Mục tiêu là thiết kế IDP **như một sản phẩm nội bộ**: service catalog, template, self-service API, policy guardrails, cơ chế vận hành và phép đo trải nghiệm developer có thể tiến hóa mà không phá vỡ những hợp đồng giữa producer, consumer, adapter và công việc bất đồng bộ đã được ghi bền vững.

**Thông điệp chính:** tương thích không chỉ là “JSON còn parse được”. Cần kiểm **schema, ngữ nghĩa, hành vi, quyền, side effect, lịch sử và trải nghiệm người dùng**, đồng thời biết chính xác *phiên bản nào đang được consumer nào sử dụng*.

## 1. Hợp đồng tích hợp là gì và ai phụ thuộc vào nó?

Một hợp đồng tích hợp (*integration contract*) mô tả **điều hai bên có thể tin cậy** khi trao đổi dữ liệu hoặc thực hiện một hành động. Nó thường gồm:

| Thành phần hợp đồng | Ví dụ trong IDP | Điều consumer cần tin |
| --- | --- | --- |
| Request schema | `POST /v1/services`, `serviceId`, `templateRef` | Field nào required, validate ra sao |
| Response schema | `operationId`, `status`, `links` | Client biết theo dõi operation bằng gì |
| State semantics | `ACCEPTED`, `APPLIED`, `READY` | Mốc nào đã đạt, mốc nào chưa |
| Error taxonomy | `INVALID_INPUT`, `POLICY_DENIED`, `TRANSIENT` | Có nên retry hay yêu cầu người dùng sửa |
| Identity và scope | `tenantId`, `serviceId`, `environment` | Không nhầm resource/owner giữa tenant |
| Idempotency | `Idempotency-Key` / `operationKey` | Gửi lại có tạo resource trùng không |
| Authorization | Policy/approval, workload identity | Được phép gọi trên resource nào |
| Ordering/version | `desiredRevision`, `aggregateRevision` | Có thể so event mới/cũ trong phạm vi nào |
| Temporal behavior | Timeout, retry window, deadline | Khi nào kết quả có thể đến, khi nào cần can thiệp |
| Side effects | Create, patch, delete, compensation | Hành động nào thật sự xảy ra |
| Event delivery | Dedup key, ACK, replay, retention | Có thể thấy lại hoặc bỏ lỡ thông báo không |
| Evidence và completion | UID, revision, `observedAt`, readiness | Điều kiện nào chứng minh job thành công |

Những consumer thường gặp:

- Portal và CLI của developer.
- Workflow/orchestrator và jobs đã lưu trong durable store.
- Git/CI/Kubernetes/cloud adapters.
- Service catalog, resource inventory, search index, analytics và policy engine.
- Webhook handlers và các consumer của event broker.
- Runbooks, dashboards, automation cleanup và hệ thống audit.

**Một hợp đồng không chỉ là file OpenAPI.** OpenAPI mô tả tốt HTTP interface, nhưng không tự diễn đạt đầy đủ retry side effects, mức độ nhất quán của provider, authority theo thuộc tính, hoặc việc `202 Accepted` có nghĩa tài nguyên đã Ready hay chưa.

## 2. Bốn tầng tương thích cần kiểm riêng

Một thay đổi chỉ an toàn khi tất cả tầng liên quan đều được xem xét:

| Tầng | Câu hỏi | Ví dụ có thể phá vỡ |
| --- | --- | --- |
| **Syntactic/schema compatibility** | Payload có còn đọc/ghi được? | Đổi `resourceId` từ string thành object không có chuyển đổi |
| **Semantic compatibility** | Cùng trường còn có cùng ý nghĩa? | `READY` đổi từ “provider available” thành “endpoint healthy” |
| **Behavioral/temporal compatibility** | Thời gian, lỗi, retry, ordering còn như cam kết? | API trước trả 201 sau commit, sau trả 202 trước durable commit |
| **Security/policy compatibility** | Quyền và giới hạn có được giữ hoặc siết đúng? | Adapter v2 chấp nhận `cloudAccountId` từ client rồi dùng admin credential |

Một số thay đổi còn ảnh hưởng **operational compatibility**: log, metric labels, quota keys, trace IDs, runbook, mô hình backpressure và cách rollback. Ví dụ thêm một enum `VERIFYING` là thay đổi schema có thể được biểu diễn ở cả v1/v2, nhưng consumer cũ dùng `default: SUCCEEDED` cho mọi giá trị lạ sẽ gây false success.

### Ví dụ thay đổi trông “additive” nhưng không an toàn

Ở v1:
~~~json
{
  "operationId": "op-71",
  "status": "SUCCEEDED"
}
~~~

Ở v2:
~~~json
{
  "operationId": "op-71",
  "status": "SUCCEEDED",
  "readiness": "PROVISIONING"
}
~~~

Nếu v1 định nghĩa `SUCCEEDED` là “resource dùng được”, v2 trả `SUCCEEDED` khi provider mới nhận lệnh thì **đã phá tương thích ngữ nghĩa** dù chỉ thêm trường. Cách tốt hơn là giữ ý nghĩa v1 hoặc giới thiệu trạng thái/hợp đồng completion mới có version, đồng thời cho consumer hiểu rõ `SUBMITTED` và `READY`.

## 3. Backward, forward và full compatibility: luôn nêu góc nhìn

Thuật ngữ tương thích thường gây nhầm nếu không nói rõ **ai đọc, ai ghi**. Trong bài này:

- **Backward compatibility (reader mới đọc dữ liệu cũ):** consumer phiên bản mới vẫn đọc được payload/event do producer phiên bản cũ tạo.
- **Forward compatibility (reader cũ đọc dữ liệu mới):** consumer phiên bản cũ vẫn xử lý an toàn payload/event do producer mới tạo.
- **Full compatibility:** thỏa cả hai chiều trong phạm vi các version cụ thể được cam kết.

Đây là **quy ước định nghĩa cho bài học**; một số schema registry hoặc sản phẩm đặt tên/chiều “backward” theo phiên bản schema writer/reader. Vì vậy trong thiết kế và kiểm thử hãy **ghi rõ producer version → consumer version**, không chỉ ghi “BACKWARD=PASS”.

| Dữ liệu được gửi | Consumer cũ | Consumer mới | Ý nghĩa |
| --- | --- | --- | --- |
| Event v1 | Pha cũ tự nhiên | **Phải đọc được** nếu muốn backward | Rolling upgrade consumer trước producer |
| Event v2 | **Phải an toàn** nếu muốn forward | Pha mới tự nhiên | Producer mới coexist với consumer cũ |
| Event từ lịch sử/replay | Cần xử lý theo contract của event đó | **Phải đọc được** nếu replay hỗ trợ | Phục hồi projection sau outage |

**Tương thích parse không bằng tương thích an toàn.** Consumer cũ có thể parse event v2 bằng cách bỏ qua mọi field lạ, nhưng nếu event v2 thay đổi authority, retention hoặc nghĩa của `DELETE` thì việc “parse thành công” không chứng minh đã an toàn.

### Ba câu hỏi thực tế

1. Nếu triển khai **consumer mới trước**, nó có đọc được bản ghi/event đã lưu từ hôm qua?
2. Nếu triển khai **producer mới trước**, consumer cũ có xử lý đúng cả **trường mới và nghĩa mới**?
3. Nếu rollback một thành phần trong khi dữ liệu v2 đã được ghi, thành phần v1 có còn hoạt động hoặc có thể giảm chức năng một cách có kiểm soát không?

Nếu câu trả lời không rõ, cần rollout theo pha hoặc tách version/coexistence thay vì phát hành đồng thời.

## 4. Phân loại thay đổi: additive, behavioral, breaking và security-critical

| Thay đổi | Có thể tương thích? | Rủi ro cần kiểm |
| --- | --- | --- |
| Thêm field response **optional**, consumer bỏ qua field lạ | Thường có thể | Không dùng field mới để đổi nghĩa field cũ |
| Thêm field request optional với default bảo toàn hành vi | Thường có thể | Default đã được phê duyệt, không tự mở network public |
| Bổ sung field required vào request | Thường breaking với client cũ | Client cũ không gửi nên bị từ chối |
| Bổ sung field required vào response | Reader mới có thể không đọc payload cũ | Backfill/default/migration cho event replay |
| Đổi type, xóa hoặc đổi tên field | Thường breaking | Cần dual-read/alias/version mới |
| Đổi meaning đơn vị tiền tệ hoặc thời gian | Breaking về semantics | 1000 có còn là milliseconds hay seconds? |
| Thêm enum status | Có thể breaking với consumer exhaustive | Unknown enum handling và fallback an toàn |
| Đổi error code/retryability | Có thể breaking hành vi | Retry storm hoặc job dừng nhầm |
| Đổi endpoint/path/header version | Thường breaking nếu không giữ tuyến cũ | SDK/CLI đang dùng version cũ |
| Thêm quyền kiểm mới | Có thể làm workflow cũ bị BLOCKED | Đường reapproval và nâng cấp scope |
| Mở rộng quyền mặc định | **Rủi ro bảo mật** | Không coi “backward-compatible” là đủ lý do |
| Đổi idempotency scope/TTL | Breaking với retry lâu | Duplicate resource sau timeout/re-drive |
| Đổi event partition key | Breaking ordering và replay assumptions | Consumer có thể thấy out-of-order |
| Đổi completion contract `READY` | Breaking semantic | False success và sai SLO |
| Thay provider/adapter sau lưng port | Có thể hoặc không | Capability, rate, consistency, owner mapping |

**SemVer không tự chứng minh thay đổi an toàn.** Nó chỉ hữu ích khi tổ chức xác định rõ public API surface và thế nào là breaking. Một version `2.0.0` vẫn cần contract tests; một patch `1.2.4` vẫn có thể phá consumer nếu đổi meaning enum.

## 5. Đặt version ở ranh giới nào của IDP?

Các version nên được quản lý theo phạm vi riêng:

| Ranh giới | Version nên có | Ví dụ |
| --- | --- | --- |
| Self-service REST API | API major/version scheme | `/v1/services`, `/v2/services` |
| OpenAPI/JSON schema | Spec revision, schema ID/hash | Contract artifact của mỗi release |
| Event/webhook | Event type/version, source contract | `platform.service.registered.v2` hoặc `eventVersion: 2` |
| Platform adapter port | Interface/DTO contract version | `DatabaseProvisioningPort v2` |
| Provider API/SDK | Vendor API/SDK version được hỗ trợ | Adapter mapping theo version |
| Golden-path template | Template revision/commit | `http-service@3.1.0` |
| Workflow definition | Workflow implementation/version | `create-service-v4` |
| Completion policy | Semantic policy version | `DATABASE_READY_V2` |
| Resource profile | Mapping/capability version | `postgres-small-v3` |
| Policy/approval | Policy decision/version | `deploy-prod-policy-r12` |
| Desired deployment | Per service/environment generation | `release-143` |

Không gộp toàn bộ vào một số `platformVersion=9` và suy mọi thứ cùng thay đổi. Portal v2 có thể gọi API v1; workflow v4 có thể cần database adapter port v2; provider SDK mới có thể vẫn hiện thực cùng platform contract nếu **ngữ nghĩa** được giữ.

### Chọn vị trí biểu diễn version

- **Path:** `/v1/services` và `/v2/services` dễ phân tuyến; phải duy trì tuyến cũ trong thời gian cam kết.
- **Header/media type:** linh hoạt cho content negotiation, nhưng cần quản trị cache/SDK/debug rõ.
- **Schema ID trong event:** consumer và DLQ biết decode payload đã lưu.
- **Version trong workflow state:** giúp job resume dùng đúng semantics ban đầu.
- **Adapter registry/capability declaration:** chọn implementation hỗ trợ contract mà workflow yêu cầu.

Tránh để client chọn version trong nhiều chỗ xung đột mà không có precedence; mỗi ranh giới có **một chiến lược negotiation và error cụ thể**.

## 6. REST API versioning: bảo toàn hành vi mà developer đã biết

Một self-service API có thể công bố:

~~~http
POST /v1/services HTTP/1.1
Authorization: Bearer <user-token>
Idempotency-Key: create-orders-71
Content-Type: application/json

{
  "serviceId": "orders-api",
  "templateRef": "http-service@3.1",
  "environment": "dev"
}
~~~

Với hợp đồng này:
1. `tenant/owner/account` phải được resolve từ identity/catalog/policy, không tin giá trị client tự khai.
2. API validate request, authz, quota và idempotency.
3. Nếu công việc dài, commit durable operation rồi trả `202 Accepted` với `Location`.
4. Error code và retryability phải được document; `429`/`503` có backoff phù hợp.
5. `GET /v1/operations/{id}` có trạng thái/correlation đủ để developer theo dõi.
6. Không đổi `202` thành “worker đã thực hiện toàn bộ” khi thực chất chỉ là “đã tiếp nhận”.

Ví dụ v2 muốn thêm vùng triển khai:

~~~json
{
  "serviceId": "orders-api",
  "templateRef": "http-service@3.1",
  "environment": "dev",
  "deploymentProfile": "regional-dev"
}
~~~

Nếu `deploymentProfile` là optional và thiếu nó vẫn tạo **cùng cấu hình được phép như v1**, có thể giữ v1. Nhưng nếu v2 bắt buộc chọn profile để tránh region rủi ro, đó có thể là thay đổi hành vi/validation cần version mới hoặc một migration rõ.

### Version mới không tự cấp quyền mới

Một API v2 không nên cho phép caller chỉ định `cloudAccountId=production-admin` chỉ vì cần hỗ trợ nhiều provider. Contract platform nên nhận **ý định hợp lệ** (`environment=production`, `profile=ha`), còn mapping account do catalog/policy quản trị.

## 7. OpenAPI/JSON Schema: minh họa request và evolution

Một contract v1 rút gọn ở dạng OpenAPI:

~~~yaml
openapi: 3.1.0
info:
  title: IDP Self-service API
  version: 1.0.0
paths:
  /v1/services:
    post:
      operationId: createService
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [serviceId, templateRef, environment]
              properties:
                serviceId:
                  type: string
                  minLength: 1
                templateRef:
                  type: string
                environment:
                  type: string
                  enum: [dev, staging, production]
      responses:
        '202':
          description: Durable operation accepted; resource is not necessarily ready
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                type: object
                required: [operationId, status]
                properties:
                  operationId: {type: string}
                  status:
                    type: string
                    enum: [ACCEPTED, RUNNING, VERIFYING, SUCCEEDED, FAILED]
~~~

Lược đồ chỉ **minh họa** một phần contract; implementation thật cần security scheme, response cho 400/403/409/422/429/503, operation status endpoint, idempotency semantics, pagination khi cần và policy. Trong OpenAPI 3.1, schema gần JSON Schema 2020-12 nhưng công cụ sinh code không đồng nhất hoàn toàn; hãy kiểm với toolchain đang dùng.

### Không tưởng “additionalProperties: false” luôn tốt

Với payload request, cấm trường ngoài có thể giúp tránh client tự chuyển một lệnh thô của provider vào IDP. Với **response/event** mà consumer cần mở rộng tương thích, parser đóng hoàn toàn sẽ khiến việc thêm field optional trở thành breaking.

Cách cân bằng:
- Request: validate nghiêm các trường ảnh hưởng policy và quyền.
- Response: client biết bỏ qua field **không liên quan tới quyết định an toàn**, đồng thời kiểm mạnh các field bắt buộc.
- Event: có schema/version và quy tắc thêm field; khi unknown field làm thay đổi hành vi bảo mật thì không được bỏ qua mù.
- Payload mở rộng provider: namespace/schema riêng, policy vẫn thắng mọi extension.

**Open/closed schema là một quyết định theo threat model và compatibility**, không phải một cờ đặt đồng loạt.

## 8. Enum và trạng thái: thay đổi nhỏ nhưng có thể rất nguy hiểm

Giả sử v1 có:
~~~typescript
type OperationStatus = "ACCEPTED" | "RUNNING" | "SUCCEEDED" | "FAILED";
~~~

V2 bổ sung:
~~~typescript
type OperationStatusV2 =
  | "ACCEPTED"
  | "RUNNING"
  | "VERIFYING"
  | "WAITING_APPROVAL"
  | "SUCCEEDED"
  | "FAILED";
~~~

Một client v1 dùng exhaustive switch và throw khi gặp `VERIFYING` có thể ngừng hiển thị trang. Tệ hơn, client dùng `default: return true` sẽ **báo hoàn tất sai**. Thiết kế consumer nên có chính sách unknown enum được document:

~~~typescript
function renderSafeStatus(status: string): string {
  switch (status) {
    case "SUCCEEDED":
      return "Đã hoàn tất theo completion contract";
    case "FAILED":
      return "Không hoàn tất";
    case "ACCEPTED":
    case "RUNNING":
      return "Đang xử lý";
    default:
      // Không suy luận đã thành công hoặc đã được cấp quyền.
      return "Chưa xác định - kiểm tra lại trạng thái";
  }
}
~~~

Nếu consumer phải quyết định hành động đặc quyền như cleanup, unknown status phải **fail closed**; không được tự động xóa resource vì status lạ. Đừng hứa forward compatibility chỉ bằng quy tắc “ignore unknown values” khi chúng có thể ảnh hưởng quyền.

### Readiness contract phải có version riêng

`READY` của database có thể ở v1 chỉ nghĩa provider state `AVAILABLE`; golden path v2 yêu cầu secret binding/network/connectivity. Nên đặt `completionPolicy=DATABASE_READY_V2` và chỉ đánh dấu success khi evidence đủ. Job đã hoàn tất theo v1 vẫn giữ lịch sử; không sửa lại “v1 chưa từng thành công” khi policy v2 ra đời.

## 9. Lỗi, retry, timeout và idempotency là một phần của hợp đồng

Một thay đổi mapper `429 → INVALID_INPUT` sẽ khiến client ngừng retry mặc dù provider đang rate-limit. Ngược lại, biến `403 POLICY_DENIED` thành `TRANSIENT` có thể tạo retry storm, tiêu quota và che lấp vấn đề quyền.

| Thay đổi | Rủi ro | Kiểm tra cần có |
| --- | --- | --- |
| Đổi mã lỗi `RESOURCE_CONFLICT` thành `TRANSIENT` | Retry ghi mù vào resource thuộc team khác | Error classification/owner tests |
| Đổi `Retry-After` semantics | Client retry quá sớm hoặc quá muộn | Parse seconds/date, upper bound |
| Tăng SDK retry ngầm từ 0 lên 3 | Nhân request ngoài budget workflow | Attempt accounting và rate tests |
| Đổi idempotency key scope | Duplicate database sau re-drive | Same-key/same-payload test |
| Rút TTL idempotency token | Job chờ approval lâu có thể duplicate | Cross-version historical retry |
| Đổi timeout cho CreateDatabase | Unknown outcome tăng | Durable verification path |
| Đổi `202` thành `201` dù job còn chờ | Consumer coi là ready | Completion semantic contract |
| Đổi mã `403` vì workload RBAC | Client có thể xin quyền sai người | Phân biệt policy denial với platform defect |

**Idempotency có hai cấp:** ở self-service API, cùng key+payload phải trả operation cũ hoặc conflict với payload khác; ở provider side effect, cùng business intent không được tạo hai resource hoặc phải chuyển `UNKNOWN_OUTCOME → VERIFYING`. Version mới phải giữ những bảo đảm này qua retry và crash.

## 10. Phiên bản hợp đồng event và webhook

Webhook từ Git/CI/cloud là nguồn bên ngoài; event nội bộ của IDP có thể do catalog, workflow hoặc resource inventory phát. Cả hai đều cần quản lý version, nhưng **quyền thay schema khác nhau**:

| Nguồn | Ai quyết định schema | Cách đối phó thay đổi |
| --- | --- | --- |
| Webhook của Git/CI/provider | Nhà cung cấp bên ngoài | Adapter decode theo version, feature detection, provider sandbox và fallback đọc API |
| Domain event của IDP | Team sở hữu domain/contract | Schema review, compatibility CI, outbox và consumer tests |
| Kubernetes watch/status | Kubernetes API và controllers | API version mapping, list/watch/relist, verify conditions |
| Identity/SCIM events | Identity provider/directory | Verify authoritative source, account mapping và revocation |
| Portal subscription/notification | IDP backend | Client tolerance, unknown states và version negotiation |

Ví dụ event envelope:

~~~json
{
  "eventId": "evt-101",
  "eventType": "platform.database.ready",
  "eventVersion": 2,
  "schemaId": "platform.database.ready.v2",
  "producer": "idp-provisioning",
  "tenantId": "tenant-a",
  "aggregateId": "tenant-a/orders-api/dev/db",
  "aggregateRevision": 17,
  "occurredAt": "2026-12-01T09:30:00Z",
  "correlationId": "corr-op-71",
  "data": {
    "resourceId": "db-uid-17",
    "accountRef": "cloud-dev-a",
    "completionPolicy": "DATABASE_READY_V2",
    "evidenceRef": "evidence-71"
  }
}
~~~

Dữ liệu minh họa; không đặt raw token, secret, database password hay toàn bộ provider response vào event. Version và schema ID cho phép consumer xử lý replay/history mà không phỏng đoán schema bằng timestamp.

## 11. Quy tắc thay đổi event schema

Giả sử event `ServiceRegistered` v1:

~~~json
{
  "eventType": "platform.service.registered",
  "eventVersion": 1,
  "serviceId": "orders-api",
  "ownerTeamId": "team-payments"
}
~~~

V2 muốn thêm `catalogRevision`:

~~~json
{
  "eventType": "platform.service.registered",
  "eventVersion": 2,
  "serviceId": "orders-api",
  "ownerTeamId": "team-payments",
  "catalogRevision": "cat-r41"
}
~~~

Bổ sung field mới có thể:
- **Forward-safe** nếu consumer v1 bỏ qua field lạ và không cần revision để đưa ra quyết định an toàn.
- **Backward-safe** nếu consumer v2 biết xử lý event v1 không có revision bằng read-authority/resync thay vì giả định revision 0.
- **Không an toàn** nếu consumer v2 bắt buộc `catalogRevision` để chống stale owner, nhưng lại coi v1 thiếu field là revision mới nhất.

Với các event có semantics bảo mật hoặc lifecycle, có thể cần **event type/major version mới**, consumer adapter v1 và v2 chạy cùng lúc hoặc migration projection, thay vì ép v1 consumers hiểu sự thật mới bằng cách bỏ field.

### Đừng thay đổi event ID khi redelivery

Outbox relay có thể publish lại cùng một sự kiện sau restart. Giữ **event ID ổn định cho cùng event đã commit** để consumer dedup; không sinh event ID mới cho mỗi attempt publish, nếu không inbox dedup vô hiệu.

## 12. Ordering, replay và event retention qua phiên bản

Một event có thể được replay sau nhiều tháng để xây lại catalog projection, trong khi schema/consumer đã nâng cấp. Các giả định cần kiểm:

- Broker có thể có ordering trong partition/message group, **không hứa thứ tự toàn cục**.
- Partition key đổi từ `serviceId` sang `tenantId/serviceId` có thể làm các event cùng entity chuyển partition; cần kế hoạch chuyển và offset.
- Event ID dùng dedup phải ổn định qua relay/replay.
- `aggregateRevision` chỉ so trong đúng authority/aggregate; Git commit SHA không có thứ tự theo giá trị chuỗi.
- Consumer mới phải đọc được event versions còn trong retention hoặc có migration/rebuild từ authoritative state.
- Replay phải chặn side effect lặp; consumer projection có thể rebuild, nhưng email/cloud create không được phát lại như lần đầu.

~~~mermaid
sequenceDiagram
    participant P as Producer v2
    participant B as Event broker
    participant C1 as Consumer v1
    participant C2 as Consumer v2
    participant A as Authoritative source

    P->>B: Event v2 với eventId cố định
    B-->>C1: v2 event
    C1->>C1: Nếu hiểu: apply an toàn; nếu không: quarantine/defer
    B-->>C2: v2 event
    C2->>A: Re-read authority nếu revision không rõ
    A-->>C2: State hiện hành
    C2->>C2: Conditional update projection
~~~

**Quarantine** tốt hơn “default success” cho event mà consumer không hiểu, nhưng phải có cảnh báo, DLQ, runbook và SLO để không biến event lạ thành backlog vô hạn.

## 13. Schema registry và AsyncAPI là công cụ, không phải bảo đảm

Với hệ thống event lớn, có thể dùng **schema registry** và **AsyncAPI** để quản lý những hợp đồng:

- Tên event/topic/channel, payload schema, version và owner.
- Compatibility policy cho từng subject/type.
- Quy tắc validation của producer tại publish.
- Consumer schemas/test fixtures, sample payloads và retention.
- Quy tắc phân quyền topic, dữ liệu nhạy cảm và partition key.
- Changelog/deprecation và mapping từ contract tới implementation.

Tuy nhiên công cụ schema không thể biết:
- Một status mới có khiến cleanup xóa nhầm resource không.
- Một field `region` mới có mở residency không hợp lệ không.
- Retry 3 lần ở adapter mới có phá provider rate limit không.
- `READY` ở v2 còn đáp ứng completion policy v1 không.
- Service catalog owner authority có thay đổi hay không.

Vì thế **schema compatibility checker chỉ là một lớp**. Cần semantic/behavior tests và security review bổ sung.

## 14. Adapter ports và provider SDK: ổn định platform, thay được vendor

Đường tích hợp chuẩn của IDP thường là:
~~~mermaid
flowchart LR
    WF["Workflow v4"] --> PORT["Platform port: DatabaseProvisioning v2"]
    PORT --> A["Provider A adapter"]
    PORT --> B["Provider B adapter"]
    A --> SDK1["Provider A SDK/API version X"]
    B --> SDK2["Provider B SDK/API version Y"]
    SDK1 --> CLOUD1["Cloud A"]
    SDK2 --> CLOUD2["Cloud B"]
~~~

**Port là lời hứa của IDP**, không đơn thuần là chữ ký hàm. Hai adapter hiện thực cùng port phải đáp ứng:
- Scope/owner/account mapping được quản trị.
- Stable operation key/idempotency semantics.
- `ACCEPTED/APPLIED/UNKNOWN_OUTCOME` có ý nghĩa nhất quán.
- Query quan sát resource và readiness theo completion policy.
- Error category/retryability không bỏ qua policy.
- Capability rõ cho các tính năng provider không hỗ trợ.
- Deadline/concurrency/rate behavior không vượt giới hạn.

Vì vậy **nâng SDK provider không tự yêu cầu nâng port major**, nếu adapter giữ đúng contract và conformance tests. Ngược lại, một thay đổi adapter “không đổi hàm” nhưng trả `APPLIED` trước khi resource tồn tại có thể là semantic breaking change.

### Bảng capability version

| Capability | Adapter A | Adapter B | Workflow yêu cầu |
| --- | --- | --- | --- |
| Idempotent create token | Có theo contract provider | Không, dùng stable name + observe | Không duplicate side effect hoặc giữ VERIFYING |
| Readiness observable | Có status API | Có resource state | Bắt buộc cho `DATABASE_READY_V2` |
| Snapshot trước delete | Có | Không | Bắt buộc với môi trường có retention |
| Optimistic update precondition | Có ETag | Chỉ serial writer | Workflow phải biết giới hạn bảo đảm |
| Private network profile | Có | Có nhưng mapping khác | Đáp ứng policy, không fallback public |

Bảng mang tính minh họa; không khẳng định tính năng của nhà cung cấp cụ thể. Nếu adapter không đáp ứng capability bắt buộc, phải báo `UNSUPPORTED_CAPABILITY` hoặc chọn provider/lộ trình khác, không silently ignore.

## 15. Job bất đồng bộ sống lâu hơn phiên bản code đang chạy

Đây là rủi ro quan trọng của IDP. Một `CreateService` workflow có thể:

~~~text
Ngày 1: API v1 nhận job, workflow v2 bắt đầu, adapter port v1
Ngày 1: Repo đã được tạo và pipeline đã cấu hình
Ngày 2: Job chờ production approval
Ngày 3: Deploy workflow v3 và adapter port v2
Ngày 4: Approval đến, worker resume job từ trạng thái v2
~~~

Nếu workflow v3 tự áp dụng semantics mới lên lịch sử v2, nó có thể:
- Bắt đầu lại bước đã có side effect.
- Chọn template revision/provider tier khác với ý định được duyệt.
- Áp compensation theo quy tắc mới và xóa resource có dữ liệu.
- Đọc một serialized state v2 bằng decoder chỉ hỗ trợ v3.
- Coi `SUCCEEDED` v2 là `READY` theo nghĩa v3 và bỏ qua verification.
- Dùng quyền/approval cũ mà không recheck policy hiện hành.

### Pin những gì cần để resume

~~~json
{
  "operationId": "op-create-71",
  "workflowType": "CreateService",
  "workflowVersion": "2",
  "apiContractVersion": "v1",
  "templateRef": "http-service@3.1.0",
  "normalizedIntentHash": "hash-of-approved-intent",
  "resourceProfileVersion": "postgres-small-v2",
  "completionPolicy": "DATABASE_READY_V1",
  "adapterPortContractVersion": "database-provisioning-v1",
  "policyDecisionRef": "decision-817",
  "desiredRevision": "release-41",
  "stepState": "WAITING_APPROVAL"
}
~~~

Dữ liệu ví dụ; phải lưu **normalized intent** hoặc reference bền vững đủ đọc lại, chứ không chỉ hash. Approval/policy tại thời điểm job bắt đầu là evidence lịch sử; trước side effect đặc quyền cần **kiểm lại quyền/approval hiện hành** theo chính sách. Pin version không có nghĩa bypass guardrails mới.

### Ba chiến lược tiến hóa workflow

1. **Versioned workers:** job v2 được route tới implementation v2 cho đến khi hết job.
2. **Deterministic version gates / patches:** engine hỗ trợ chốt nhánh logic khi replay history theo version; cần dùng đúng API engine.
3. **Explicit migration:** chuyển serialized state/steps v2 → v3 với mapping, preconditions, backup và test replay.

Không dựa vào tên phương thức cũ còn tồn tại để kết luận compatible. Side effects đã chạy, retry keys, compensation và deadline đều phải được kiểm.

## 16. Catalog migration: version hóa cả định danh lẫn quyền sở hữu

Service catalog thường liên kết `serviceId`, `ownerTeamId`, `repositoryRef`, `runtimeRefs` và lifecycle. Nếu chuyển schema từ email và URL sang canonical IDs, cần biết **nguồn thẩm quyền** của mỗi thuộc tính.

V1:
~~~json
{"serviceId":"orders-api","owner":"payments@example.internal","repositoryUrl":"https://git.example.internal/payments/orders-api"}
~~~

V2:
~~~json
{
  "serviceId": "svc-uid-41",
  "displayName": "orders-api",
  "ownerTeamId": "team-payments",
  "repositoryRef": {"provider":"git-main","repositoryId":"repo-uid-231"},
  "catalogRevision": "cat-r18"
}
~~~

Thay đổi này **breaking** nếu consumer cũ còn dùng email/URL làm khóa ownership hoặc authorization. Quy trình đúng:

1. Lấy ánh xạ email/URL → principal/team/repository IDs từ identity/catalog/Git **có thẩm quyền**.
2. Backfill vào v2 kèm provenance, version và audit; không đoán owner qua tên.
3. Cung cấp v1 projection read-only hoặc adapter tương thích trong giai đoạn chuyển.
4. Migrate consumers, kiểm quyền theo canonical IDs và provider resource UID.
5. Cấm ghi field v1 làm lùi dữ liệu v2, có conflict handling.
6. Theo dõi consumers chưa chuyển và resource mapping còn ambiguous.
7. Chỉ retire v1 sau khi đã xử lý workflows, replay và các đường đọc có cam kết.

**Version schema không trao thêm authority.** Git webhook mang `ownerTeamId` mới vẫn không có quyền thay service owner nếu catalog governance là nguồn chính.

## 17. Contract registry: một phiên bản phải có owner và support envelope

Một hợp đồng cần được sở hữu và quản trị, không chỉ là file JSON. Registry có thể ghi owner, supported versions, capabilities, semantic guarantees, consumer dependencies và deprecation.

~~~yaml
# Metadata ví dụ, không phải registry schema bắt buộc.
contract:
  id: idp.database.provisioning
  version: 2.1.0
  ownerTeam: platform-foundations
  type: adapter-port
  lifecycle: active
  guarantees:
    completion: DATABASE_READY_V2
    ambiguousWrite: VERIFY_BEFORE_RETRY
    idempotencyScope: tenant-operation-step
  providers:
    - cloud-db-adapter-a@4
    - cloud-db-adapter-b@3
  consumers:
    - create-service-workflow@4
    - preview-workflow@3
  breakingChangeReviewRequired: true
~~~

Danh sách này phải được **kiểm thực tế** qua deployment inventory, consumer tests và version telemetry. Việc chỉ khai trong YAML không chứng minh provider A/B đáp ứng cùng semantics.

| Người chịu trách nhiệm | Quyết định/chứng cứ |
| --- | --- |
| Contract owner | Field/enum/semantics, changelog, version policy |
| Producer owner | Payload và hành vi đúng hợp đồng, compatibility fixtures |
| Consumer owner | Bản đang dùng, fallback unknown fields/states, CDC tests |
| Adapter owner | Provider capability, error mapping, rate/timeout/idempotency |
| Security/policy owner | Identity, permissions, data residency, blast radius |
| Platform SRE | Rollout, canary, rollback, DLQ, latency, incident runbook |

### Quy tắc version metadata

- `contractVersion`: version của port/API/schema.
- `producerImplementationVersion`: release đã tạo payload.
- `providerApiVersion`: SDK/API bên dưới mà adapter dùng.
- `completionPolicy`: điều kiện nghiệp vụ để đánh dấu Ready.
- `workflowVersion`: thuật toán điều phối và serialized history.
- `templateRevision`: commit/generation của golden-path template.

Không gộp các version độc lập vào một `platformVersion` duy nhất rồi phỏng đoán compatibility.

## 18. Consumer-driven contract tests (CDC): kiểm nhu cầu thật của client

**Consumer-driven contracts** mô tả consumer dựa vào gì từ provider. Portal có thể yêu cầu:
- `GET /v1/operations/{id}` trả `operationId`, `status` và thời điểm cập nhật.
- Unknown status phải hiển thị “chưa xác định”, **không** coi là `SUCCEEDED`.
- `POLICY_DENIED` không retry; `TRANSIENT` có thể hẹn lại theo budget.
- `SUCCEEDED` phải mang ý nghĩa completion contract đã công bố.

Một expectation mang tính mô tả:

~~~yaml
# Pseudocode contract test, không ràng buộc một framework.
consumer: developer-portal-v2
provider: idp-operations-api
interaction:
  request:
    method: GET
    path: /v1/operations/op-71
  response:
    status: 200
    requiredFields: [operationId, status]
  semantics:
    unknownStatus: uncertain_not_success
    successRequiresEvidence: true
    policyDenied: never_retry_automatically
~~~

Có thể dùng Pact hay một harness tự xây miễn test được **producer implementation với expectations của consumer**, lưu version pair và kết quả verification vào CI.

**Giới hạn của CDC:** nó không tự bảo đảm cloud resource đúng owner, Kubernetes thật Ready, workflow resume sau crash, provider retry an toàn, hay quyền không vượt tenant. Những tính chất đó cần integration/conformance/security/fault tests.

## 19. Conformance tests chung cho adapter Git, Kubernetes và cloud

Khi port `DatabaseProvisioningV2` có hai adapter, chúng phải đáp ứng cùng bất biến nền tảng dù API bên dưới khác nhau.

~~~typescript
// Pseudocode; adapterFactory và fixture là test harness do đội platform xây.
function databasePortConformance(factory: AdapterTestFactory) {
  test("same operation key does not duplicate database", async () => {
    const port = await factory.adapter();
    const intent = factory.validIntent();
    const context = factory.context("op-71:db");
    await port.ensureDatabase(intent, context);
    await port.ensureDatabase(intent, context);
    expect(await factory.resourcesFor(intent)).toHaveLength(1);
  });

  test("timeout after write is not interpreted as not-created", async () => {
    const port = await factory.adapter();
    await factory.simulateResponseLostAfterProviderCommit();
    const result = await port.ensureDatabase(
      factory.validIntent(), factory.context("op-72:db")
    );
    expect(result.kind).toBe("UNKNOWN_OUTCOME");
  });

  test("foreign-owned resource cannot be adopted", async () => {
    const port = await factory.adapter();
    await factory.seedForeignOwnedResource();
    const result = await port.ensureDatabase(
      factory.conflictingIntent(), factory.context("op-73:db")
    );
    expect(result.error.code).toBe("RESOURCE_CONFLICT");
  });
}
~~~

Mã này biểu diễn ý tưởng; implementation cần provider sandbox, cleanup và capability-specific assertions. Nếu provider không có token idempotency, adapter phải dùng stable resource identity/lookup/reconciliation, hoặc giữ `UNKNOWN_OUTCOME` thay vì tự nhận bảo đảm mà nó không thực hiện được.

| Bài kiểm provider | Bằng chứng mong đợi |
| --- | --- |
| Create → 202 → Ready trễ | Không báo success trước observed readiness |
| Create timeout nhưng resource đã sinh | Không tạo database thứ hai |
| `429`/`Retry-After` | Thống nhất error class và rate budget |
| `403` do policy vs worker RBAC | Phân biệt business denial với platform defect |
| Resource name giống nhưng UID khác | Không adopt/xóa nhầm |
| Kubernetes observedGeneration cũ | Không hoàn tất desired revision mới |
| Provider read-after-write trả `404` | Không kết luận write chưa xảy ra |
| SDK mới đổi error body | Mapping contract vẫn đúng |
| Delete accepted nhưng còn finalizer | Không báo `REMOVED` sớm |

Không dùng tài nguyên production thật để “test delete”; sandbox cần scope/identity, quota và quy trình dọn riêng.

## 20. Semantic invariants: các điều schema checker không thể biết

Một compatibility gate quan trọng phải tự động kiểm:

1. **`ACCEPTED` không phải `READY`:** `202` không báo resource usable.
2. **Idempotency:** cùng business intent/scope/operation key không tạo duplicate resource hoặc phải verify.
3. **Unknown write outcome:** timeout sau ghi không được retry Create mù.
4. **Success có evidence:** provider ID, owner, desired generation, observed state thỏa completion policy.
5. **Ownership:** resource cùng tên nhưng owner/UID khác phải bị chặn.
6. **Authorization freshness:** job chờ lâu phải kiểm lại policy/approval trước side effect.
7. **Ordering:** callback cũ không hồi sinh canceled job hoặc ghi lùi terminal step.
8. **Tenant isolation:** consumer không thể đọc hay mutate resource của tenant khác.
9. **Secret safety:** event v2 không thêm token/password/raw secret vào payload.
10. **Retry budgets:** SDK upgrade không âm thầm nhân tổng số attempts.
11. **Destructive action safety:** delete cần owner, UID/version, retention và approval.
12. **Historical vs current:** job đã thành công theo policy cũ vẫn là lịch sử hợp lệ dù runtime về sau `DEGRADED`.

~~~text
GIVEN  workflow v1 đang WAITING_APPROVAL
AND    catalog owner đã chuyển sang team mới
WHEN   worker v2 nhận approval theo event v1
THEN   phải recheck owner, approval và policy hiện hành
AND    không gửi cloud command nếu quyền đã bị thu hồi
AND    giữ history/evidence để có thể điều tra
~~~

Đây là **kiểm tra tương thích an toàn**, không chỉ kiểm event v1 có được parse bởi consumer v2 hay không.

## 21. Lập ma trận producer × consumer thay vì báo PASS chung

Giả sử P1/P2 là producer event v1/v2 và C1/C2 là consumer tương ứng:

| Producer → Consumer | Consumer v1 | Consumer v2 |
| --- | --- | --- |
| **Producer v1** | Baseline | Bắt buộc nếu consumer mới triển khai trước |
| **Producer v2** | Bắt buộc khi consumer cũ và producer mới coexist | Mục tiêu sau migration |

Các cặp cần test cụ thể trong IDP:

| Ranh giới | Old producer → New consumer | New producer → Old consumer | Bộ test |
| --- | --- | --- | --- |
| REST API | Portal v2 hiểu response v1 | Portal v1 có đường v1 hoặc parse response mới an toàn | CDC/API integration |
| Event v1/v2 | Consumer mới replay event cũ | Consumer cũ hiểu event mới hoặc được phân tuyến riêng | Schema + semantic fixtures |
| Webhook provider | Decoder mới hỗ trợ payload cũ | Decoder cũ không cần nhận payload mới nếu routed riêng | Provider sandbox |
| Adapter port | Workflow mới dùng shim/adapter port cũ | Workflow cũ route adapter giữ semantics cũ | Conformance |
| Durable workflow | Engine v3 đọc history v2 | Engine v2 rollback đọc dữ liệu v3? | Replay/migration |
| Catalog schema | Policy v2 hiểu owner mapping v1 | Portal v1 đọc v1 projection từ canonical IDs | Authority/security |
| Completion policy | Verifier mới hiểu evidence cũ | Job v1 không bị thay nghĩa `READY` | Historical lifecycle |

Nếu một ô **không hỗ trợ**, phải ghi rõ version routing, block incompatible combination và thời điểm retire. Đừng coi test parse v2/v2 là bằng chứng mọi rolling upgrade đều an toàn.

### Support envelope nên thu thập từ runtime

Bản cam kết hỗ trợ cần bao gồm CLI/SDK versions, API clients, adapter worker deployments, workflow histories đang chờ, broker retention/DLQ, monthly cron integrations và provider APIs đang dùng. Đây là inventory **thực sự đang hoạt động**, không chỉ là danh sách version viết trong tài liệu.

## 22. CI pipeline kiểm contract trước khi canary

~~~mermaid
flowchart TD
    PR["PR đổi API/event/adapter"] --> DIFF["Detect schema/semantic diff"]
    DIFF --> LINT["OpenAPI/JSON Schema lint"]
    LINT --> CDC["Consumer contract tests"]
    CDC --> SEM["Behavior/error/security invariants"]
    SEM --> CONF["Provider adapter conformance"]
    CONF --> REPLAY["Old job/event replay fixtures"]
    REPLAY --> SANDBOX["Integration sandbox"]
    SANDBOX --> GATE{"Compatibility gate?"}
    GATE -->|Đạt| CAN["Canary / limited rollout"]
    GATE -->|Chưa| FIX["Migrate / revise / version mới"]
~~~

Một chính sách CI giáo dục:

~~~yaml
# Không phải định dạng của một CI vendor cụ thể.
contractValidation:
  artifacts:
    - openapi/idp-services-v1.yaml
    - events/service-registered-v2.schema.json
    - ports/database-provisioning-v2.yaml
  requiredGates:
    schemaValidation: true
    backwardFixtures: true
    forwardFixturesWhenVersionsCoexist: true
    semanticInvariants: true
    consumerVerification: true
    providerConformance: true
    oldWorkflowReplayOnWorkflowChanges: true
    securityReviewOnPrivilegeChanges: true
  deployment:
    strategy: canary
    rollbackMustCheckPersistedDataCompatibility: true
~~~

Test fixtures cần chứa success, partial, timeout ambiguous, 403/429, stale callbacks, duplicate events, owner mismatch, unknown enum và provider errors. Nếu lấy mẫu dữ liệu thật phải **loại bỏ PII và secrets** trước khi commit.

## 23. Rollout qua expand–migrate–observe–contract

~~~mermaid
flowchart LR
    E["EXPAND: readers hiểu v1/v2"] --> M["MIGRATE: backfill/route writer"]
    M --> O["OBSERVE: shadow read/metrics"]
    O --> C["CONTRACT: ngừng ghi v1"]
    C --> R["RETIRE: gỡ v1 khi không còn dependency"]
~~~

### Expand

- Triển khai decoder/consumer mới có thể xử lý cả v1/v2.
- Giữ endpoint/event v1 theo support commitment.
- Cho response thêm field optional mà không đổi semantics cũ.
- Thêm usage telemetry và contract-version observability.

### Migrate

- Backfill canonical owner/resource IDs từ authority có audit.
- Chuyển writers/producers sang v2 theo đợt.
- Với workflow cũ, dùng versioned worker, compatibility shim hoặc migration kiểm được.
- Nếu dual-publish event, phải bảo đảm không nhân side effect nghiệp vụ.

### Observe

- So sánh read-only mapping v1/v2 trên cùng resource.
- Đo false success, unknown outcomes, event decode errors, resource orphans, latency và policy denials.
- Kiểm toàn bộ version pair còn coexist.

### Contract/Retire

- Ngừng tạo dữ liệu v1, giữ reader khi còn replay/history.
- Chỉ gỡ endpoint/adapter khi hết consumer/cron/job/DLQ/backups cần.
- Có migration guide, lịch thông báo và rollback plan.

**Không dual-write vào hai nơi có thẩm quyền cùng một field** như catalog owner rồi gọi đó là “migrate an toàn”. Một authoritative commit, outbox và projection/reconciliation thường tốt hơn.

## 24. Canary, shadow-read và rollback sau side effect

| Giai đoạn | Hoạt động | Kiểm tra chính |
| --- | --- | --- |
| Contract tests | Không đụng provider | Schema và semantic compatibility |
| Sandbox | Resource thử nghiệm, quyền hạn chế | Rate/idempotency/status mapping |
| **Shadow read** | Adapter v2 quan sát resource của v1, không mutate | Owner/UID/version và Ready khớp |
| Canary write | Một ít tenant dev opt-in | Không duplicate/orphan, không mở quyền |
| Limited rollout | Mở rộng provider/tenant có trần | SLO, cost, provider errors |
| Broad rollout | Sau các gate | Runbook và deprecation rõ |

**Không shadow-write** hai lệnh Create/Deploy đến provider thật để so sánh phiên bản; side effect có thể gây race và chi phí. Shadow-read cũng cần quyền và rate budgets.

Rollback code v2 **không rollback cloud resource đã tạo**. Trước khi lùi version phải kiểm:
- V1 có đọc được event/DB state/operation history v2 không?
- Provider đang xử lý lệnh đã gửi ở v2?
- Idempotency key và resource UID có còn tương thích?
- Completion policy v1 có bảo đảm an toàn với resource v2 không?
- Có cần forward fix, compatibility shim hoặc drain thay vì rollback trực tiếp?

## 25. Dual-publish event v1/v2: đừng nhân một sự kiện nghiệp vụ thành hai hành động

Trong giai đoạn chuyển từ `ServiceRegistered v1` sang v2, producer có thể phát hai định dạng cho **cùng một sự kiện nghiệp vụ**:

~~~text
Catalog authoritative commit: ServiceRegistered(serviceId=svc-41, revision=18)
   -> outbox representation v1 dành cho legacy consumer
   -> outbox representation v2 dành cho consumer mới
~~~

Điều này chỉ an toàn khi có **cùng business occurrence identity**, consumer được route đúng version và không vô tình xử lý cả hai như hai sự kiện khác nhau. Ví dụ:

~~~json
{
  "eventId": "evt-v2-201",
  "businessOccurrenceId": "service-registered-tenant-a-svc-41-r18",
  "eventType": "platform.service.registered",
  "eventVersion": 2,
  "aggregateId": "svc-41",
  "aggregateRevision": 18,
  "data": {"ownerTeamId":"team-payments","catalogRevision":"cat-r18"}
}
~~~

Nếu bản v1 và v2 có hai `eventId` khác nhau, inbox chỉ dedup theo event ID **không** ngăn notification gửi hai email hoặc worker cấp hai resource. Các consumer tạo side effect cần idempotency theo `businessOccurrenceId` hoặc một occurrence mapping đáng tin, không dựa đơn thuần vào ID giao nhận message.

Quy tắc:
- Chỉ **một nơi** có thẩm quyền commit sự thật nghiệp vụ.
- Hai representations được phát qua outbox/serializer có version.
- Retention và replay biết phân biệt v1/v2.
- Migration có mốc ngừng publish v1.
- Trước khi dual-publish, test trường hợp consumer subscribe cả hai topic hoặc dùng wildcard subscription.
- Không dùng dual event để cấp quyền mới nếu policy/owner chưa được kiểm.

## 26. Deprecation và sunset là cam kết sản phẩm

Một API hoặc event contract không biến mất chỉ vì developer team đã nâng code. Việc ngừng hỗ trợ cần có:
- Contract ID/version và lý do ngừng: security, provider API EOL, bỏ semantics sai, giảm chi phí.
- Phiên bản thay thế và hướng dẫn migrate có ví dụ request/response/event.
- Ngày/mốc ngừng **nhận request mới**, **phát event mới** và **đọc history cũ** nếu khác nhau.
- Danh sách consumers/CLI/SDK còn dùng và owner liên hệ.
- Workflow histories chưa terminal, monthly jobs, DLQ, event retention và backup restore.
- Cách thông báo, exception có thời hạn, rollback/forward-fix plan.
- Usage metrics, error budget, thời điểm kiểm việc hoàn thành migration.

HTTP API có thể công bố header `Deprecation`, `Sunset` và liên kết tài liệu migration nếu hệ sinh thái hỗ trợ. Tuy vậy không giả định client sẽ tự nâng version khi nhận header; cần thông báo và công cụ chuyển đổi rõ.

### “Ba ngày không có request v1” chưa đủ để retire

Một integration v1 có thể chỉ chạy hàng tháng. Workflow `DeployProduction v1` có thể đang chờ approval hai tuần; DLQ còn event v1 cần replay sau sự cố. Cần **inventory version từ runtime và contract registry**, không chỉ nhìn traffic ngắn hạn.

Nếu job v1 còn có thể được khôi phục, giữ versioned worker/decoder hoặc chuyển lịch sử qua một migration đã kiểm. Không xóa interpreter cũ khi còn durable state cần đọc.

## 27. Migration và backfill: xử lý dữ liệu lịch sử an toàn

Một số thay đổi cần biến đổi dữ liệu, ví dụ `ownerEmail → ownerTeamId` hoặc `databaseName → providerResourceId`. Chỉ đổi TypeScript type không đủ.

### Quy trình có kiểm soát

1. Xác định source và destination schemas, authority và tenant scope.
2. Snapshot/checkpoint, chuẩn bị recovery và hạn chế quyền mutate.
3. Đọc dữ liệu v1 theo cursor/batch; xác minh schema và provenance.
4. Tra authority để map canonical IDs, không đoán ownership bằng tên.
5. Lưu mapping + version + audit; bản ghi ambiguous chuyển `NEEDS_GOVERNANCE_ACTION`.
6. Chạy reconciliation với catalog, Git/provider inventory hoặc workflow history.
7. So kết quả v1/v2, kiểm authorization decisions và các field nhạy cảm.
8. Đưa consumer sang read v2 theo đợt; giữ compatibility readers khi còn event cũ.
9. Có gating và kill switch khi tỷ lệ mismatch/duplicate/orphan tăng.
10. Chỉ retire v1 khi support envelope đã được kiểm đầy đủ.

~~~mermaid
flowchart TD
    OLD["Records/event v1"] --> DEC["Decode theo v1 schema"]
    DEC --> AUTH["Resolve canonical IDs tại authority"]
    AUTH --> VALID{"Ownership/version rõ?"}
    VALID -->|Có| MAP["Transform + provenance"]
    VALID -->|Không| QUAR["Quarantine/manual governance"]
    MAP --> SAVE["Conditional write v2 + audit"]
    SAVE --> REC["Reconcile projection/resource"]
    REC --> CHECK{"Data + policy checks PASS?"}
    CHECK -->|Có| CUT["Cutover theo tenant/canary"]
    CHECK -->|Không| QUAR
~~~

**Backfill không phải replay mọi command.** Có thể phát lại event để dựng search index, nhưng phát lại `CreateDatabaseRequested` như một request mới có thể tạo duplicate DB. Với history chứa side effect, phải observe resource/request ID, kiểm idempotency và current policy trước bất kỳ mutation.

### Event replay và workflow replay khác nhau

- **Event replay:** consumer đọc events đã lưu để xây projection; mọi xử lý tạo side effect phải có dedup/guard.
- **Workflow history replay:** engine dựng lại quyết định/các bước dựa trên lịch sử; code mới phải tương thích với version marker, deterministic replay hoặc migration có chủ đích.
- **Provider reconciliation:** đọc actual resource để xác minh lệnh trước đã được thực hiện; không giả định replay history sẽ tự đảo mọi side effect.

## 28. Tương thích bảo mật: không giữ lỗ hổng vì muốn “không breaking”

Một thay đổi có thể là breaking về behavior nhưng **bắt buộc về bảo mật**. Ví dụ v1 cho client gửi `cloudAccountId` tùy ý, còn v2 buộc mapping account từ catalog/policy.

| Thay đổi | Rủi ro | Gate bắt buộc |
| --- | --- | --- |
| Mở quyền cloud/Kubernetes role | Privilege escalation | Least privilege và security approval |
| Đổi identity claim mapping | Nhầm `sub`/issuer hoặc email tái sử dụng | Principal canonicalization tests |
| Thêm trường provider endpoint | SSRF, gọi URL bằng credential cao | Server-side endpoint allowlist |
| Thay network default | Mở database ra public | Policy/profile, không unsafe fallback |
| Bổ sung field secret trong event | Lộ password/token cho consumer mới | Schema data classification/redaction |
| Đổi policy fail-closed sang default allow | Truy cập trái quyền khi provider lỗi | Negative authorization tests |
| Đổi idempotency key derivation | Cross-tenant collision/duplicate side effects | Tenant-scoped key tests |
| Thay delete contract | Xóa nhầm resource có dữ liệu | UID/owner/version/retention/approval tests |
| Thay webhook verification | Forged/replayed event | Signature, timestamp/nonce và correlation |
| Thay retry budget | Retry storm làm quá tải provider | Rate/concurrency/attempt tests |

**Authenticity, authorization và authority là ba lớp riêng:** webhook ký đúng không được sửa owner nếu catalog không giao quyền; worker có credential cao không có nghĩa caller được phép dùng; schema parse được không chứng minh policy còn hiệu lực.

Khi buộc phải siết quyền, hãy ghi rõ **security-driven breaking change**, trả lỗi có hành động cho client cũ và hỗ trợ migration — không tiếp tục chấp nhận hành vi nguy hiểm chỉ để giữ tương thích.

## 29. Observability: biết chính xác version pair nào đang lỗi

| Metric | Câu hỏi |
| --- | --- |
| `idp_api_requests_total{api_major,operation,result}` | API v1 còn được gọi không |
| `contract_decode_failures_total{contract,major}` | Event/payload nào không parse được |
| `contract_semantic_mismatches_total{type}` | Có behavior diverge dù schema hợp lệ? |
| `event_consumed_total{event_type,major}` | Consumer đang đọc versions nào |
| `outbox_publish_lag_seconds{contract_major}` | Migration có làm publish chậm |
| `consumer_replay_failures_total{workflow_major}` | History cũ có resume/replay được không |
| `adapter_errors_total{adapter_major,category}` | Nâng SDK có làm lỗi mapping |
| `unknown_side_effects_total{provider}` | Timeout mơ hồ có tăng |
| `duplicate_resource_detected_total{kind}` | Idempotency có sai |
| `stale_callback_rejected_total{event_type}` | Event cũ bị chặn đúng |
| `catalog_owner_conflicts_total` | Canonical ID mapping có sai |
| `idp_time_to_verified_ready_seconds{template_major}` | Developer có nhận dịch vụ nhanh hơn |
| `contract_deprecation_usage{api_major,client_class}` | Bản cũ vẫn còn sử dụng |
| `policy_denials_total{policy_major,reason}` | Nâng version có đổi quyền ngoài dự kiến |

Giữ label cardinality thấp; không gắn operation ID, resource UID, email hoặc arbitrary client version strings vào mọi metric. Định danh chi tiết dùng log/trace/audit có quyền kiểm soát. Không log secrets.

Một rollout v2 chỉ đáng gọi thành công khi **time-to-verified-ready, resource ownership, cost, no-duplicate, policy và SLO** đều ổn; tăng HTTP 200 nhưng tăng false success hay orphan resources là dấu hiệu cần dừng.

## 30. Runbook khi nâng contract làm consumer và job bất đồng

Giả sử event v2 bổ sung `VERIFYING`; portal cũ coi đó là `SUCCEEDED` và workflow còn chờ.

1. **Khoanh vùng version pair:** contract ID, producer release, consumer/CLI versions, adapter/provider SDK, affected tenants/operations.
2. **Giảm blast radius:** dừng side effect mới của operation type bị ảnh hưởng; không dừng read-only observe/audit nếu an toàn.
3. **Thu thập evidence:** operation ID, normalized intent, provider request ID, resource UID, desired revision, completion policy, event IDs và status.
4. **Xác định lỗi:** schema parse, unknown enum, status semantics, idempotency, retry/authorization hoặc provider capability?
5. **Đọc nguồn thật:** Git desired state, catalog owner, provider/Kubernetes observed resource; không lấy cache stale làm authority.
6. **Đánh giá rollback:** consumer v1 có đọc persisted event/state v2 không? Provider đã nhận lệnh ghi chưa? Nếu không an toàn, dùng forward fix/compatibility shim.
7. **Khắc phục nhỏ và test:** thêm decoder, sửa unknown-state handling, giữ error mapping đúng, route workflow histories theo version.
8. **Reconcile ảnh hưởng:** verify trước re-drive; không gửi lại tất cả `Create` hay `Delete` chỉ vì DLQ tồn tại.
9. **Canary và theo dõi:** consumer lag, false success, orphan, policy denial, quota, time-to-ready.
10. **Bổ sung test regression:** fixture v1/v2 và fault injection cho điều kiện đã gây sự cố.

Không đóng incident chỉ vì parser đã chạy lại. Cần xác minh resource/owner/desired revision thật và thông tin portal đã đúng.

## 31. Ma trận fault tests xuyên phiên bản

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Response v2 thêm field optional | Consumer v1 an toàn và không đổi behavior |
| Request v2 thêm required field | Client v1 có đường version cũ hoặc migration error rõ |
| Enum `VERIFYING` tới portal v1 | Không tự báo success hoặc cho phép cleanup |
| Event v1 thiếu `aggregateRevision` | Reader v2 tra authoritative state/migrate an toàn |
| Event v2 tới consumer v1 | PASS compatibility hoặc được route/quarantine rõ |
| Outbox relay publish event trùng | Consumer idempotent, không tạo duplicate side effects |
| Dual publish v1/v2 cùng occurrence | Không gửi hai notification/tạo hai resource |
| Callback v1 đến sau desired v2 | Không hoàn tất generation hiện hành |
| SDK upgrade đổi 429 error body | Adapter giữ retry/Retry-After semantics |
| Create timeout sau provider side effect | `UNKNOWN_OUTCOME`, không tạo database khác |
| API v2 đổi default region/profile | Không vượt policy, residency hoặc budget |
| Job v1 chờ approval, worker v3 chạy | Resume đúng historical intent và recheck policy |
| Rollback code sau ghi state v2 | Reader compatibility hoặc rollback bị chặn |
| GitOps desired B, worker cũ patch A | CAS/single-writer chống stale write |
| Owner email v1 chuyển team ID v2 | Không gán nhầm tenant/team |
| Resource cùng tên nhưng UID mới | Không nhận nhầm hoặc xóa resource mới |
| Policy engine upgrade deny→allow sai | Security tests bắt privilege escalation |
| Webhook signature scheme thay đổi | Không bỏ signature verification khi chuyển version |
| Event v2 chứa raw secret | Schema/data policy chặn publish |
| DLQ replay event v1 sau migration | Parse/dedup và không tạo side effect trái policy |
| Provider không hỗ trợ snapshot bắt buộc | `UNSUPPORTED_CAPABILITY`, không silently degrade |
| Timeout units đổi giây→mili-giây | Tests phát hiện đổi nghĩa |
| Kubernetes observedGeneration cũ | Không báo Ready cho revision mới |
| API v1 monthly cron không phát request gần đây | Deprecation inventory vẫn nhận ra dependency |
| Ownership transfer khi job cũ chờ | Recheck before privileged mutation |
| Quota schema đổi giữa các workers | Constraint/reservation không vượt giới hạn |
| Canary gây orphan cloud DB | Pause, observe, reconcile và audit |

**Tiêu chí PASS** phải chỉ rõ version pair, test environment, fixture, resource side effect, quyền và evidence. Không coi unit test pass hoặc HTTP 200 là bằng chứng hợp đồng an toàn hoàn toàn.

## 32. Bài tập tình huống

### Bài 1 — Enum mới không phải lúc nào cũng additive

V2 thêm `VERIFYING`, portal v1 mặc định coi giá trị lạ là `DONE`. Cần sửa ở đâu?

**Gợi ý:** consumer unknown-state fallback không thể coi success; nếu chưa nâng portal, giữ v1 representation/version routing phù hợp và test producer v2 → consumer v1.

### Bài 2 — Workflow lâu ngày mới được approve

Job v2 đã cấp DB tier nhỏ và chờ approval. Worker v3 thay mapping `small` sang tier khác. Có được dùng mapping v3 cho job này?

**Gợi ý:** phải giữ normalized intent/effective profile/step history và không cấp trùng; recheck policy hiện tại trước tác động mới, version route hoặc migrate có kiểm.

### Bài 3 — Schema event v1 thiếu revision

Consumer v2 dùng `catalogRevision` để chống callback cũ nhưng DLQ còn `ServiceOwnerChanged v1`. Chọn cách xử lý.

**Gợi ý:** reader v2 đọc authority hoặc migration/backfill v1 an toàn; không tự suy missing revision là mới nhất; test historical replay.

### Bài 4 — Dual-publish tạo email trùng

Producer phát v1 và v2 cho cùng `ServiceRegistered`; consumer gửi hai email do event IDs khác nhau.

**Gợi ý:** phân tuyến consumers hoặc dùng business occurrence identity làm side-effect idempotency key; outbox event ID chỉ giúp dedup cùng representation.

### Bài 5 — SDK thay đổi retry dù DTO giữ nguyên

Workflow retry 3 lần; SDK mới retry 4 lần mỗi lần worker. Có thể có bao nhiêu provider requests tối đa trong giả định mọi attempts đều phát đủ?

**Gợi ý:** tối đa 12. Cần tính SDK retries vào ngân sách chung, áp rate/concurrency budgets và kiểm unknown outcomes.

### Bài 6 — Rollback không đồng nghĩa undo resource

V2 đã ghi event v2 và cấp một DB theo profile v2; team rollback server v1 vì error spike.

**Gợi ý:** trước rollback kiểm reader v1 hiểu persisted state/event v2, resource profile và side effects chưa xong; khi không thể, forward fix/compatibility shim.

### Bài 7 — Security-driven breaking change

V1 cho phép client cung cấp cloud account ID bất kỳ, v2 buộc ánh xạ qua catalog và từ chối request cũ.

**Gợi ý:** đúng là breaking nhưng cần thiết. Giữ guardrail, công bố migration, trả safe error và kiểm tenant isolation; không giữ lỗ hổng vì compatibility.

### Bài 8 — Version schema không bằng version semantics

Event `ResourceReady` giữ nguyên JSON nhưng từ v2 yêu cầu connectivity probe, còn v1 chỉ cần cloud state `AVAILABLE`. Schema checker báo compatible. Đã đủ chưa?

**Gợi ý:** chưa. Cần completion policy version, semantic conformance và evidence; có thể tách `ResourceAvailable` khỏi `ResourceUsableVerified`.

### Bài 9 — Deprecation sau vài ngày không có traffic

API v1 không có request ba ngày, nhưng có cron chạy hàng tháng và job đang chờ approval.

**Gợi ý:** chưa thể retire. Kiểm support envelope, workflow histories, API consumers, event retention, DLQ, backups và chính sách sunset.

## 33. Checklist phát hành hợp đồng tích hợp có kiểm soát

1. Đặt tên contract ID/version, owner, supported consumers và nguồn artifacts.
2. Tách schema, semantic, behavioral, security và operational compatibility.
3. Ghi rõ producer version → consumer version được hỗ trợ.
4. Review required/optional fields, type, enum, units, defaults, lỗi và state meaning.
5. Version hóa completion policy, không định nghĩa lại thành công lịch sử.
6. Quản trị API, webhook/event, adapter port, provider SDK, template và workflow versions riêng.
7. Dùng canonical tenant/service/resource IDs, desired generation và owner mapping từ authority.
8. Pin normalized intent, workflow history, template/profile, operation key và provider request IDs.
9. Recheck policy/approval hiện hành trước side effect đặc quyền.
10. Unknown enum/error phải fail safe, không tự báo success hoặc retry mù.
11. Có fixtures event/API v1/v2, duplicate, out-of-order và stale callback.
12. Chạy consumer-driven contract tests và provider conformance tests.
13. Chạy historical workflow replay và event retention/DLQ tests.
14. Kiểm security: cross-tenant, workload identity, secrets, destructive preconditions.
15. Ma trận producer–consumer phải được versioned và CI gated.
16. Expand readers trước, migrate producers sau và contract theo mốc quan sát.
17. Tránh dual-write authorities; dùng transactional outbox và governed projections.
18. Canary/shadow read, không shadow-write side effects lên tài nguyên thật.
19. Rollback chỉ khi persisted data và provider effects còn tương thích.
20. Deprecation có migration guide, usage telemetry và support commitment.
21. Theo dõi false success, time-to-ready, duplicate/orphan resource và policy errors.
22. Có runbook: khoanh version pair, đọc provider thật, không re-drive lệnh ghi mù.
23. Chỉ retire khi không còn dependency trong histories, cron, consumers và backups.
24. Lưu audit về quyết định nâng version, exceptions và việc dừng support.

## Ghi nhớ

**Phiên bản hóa hợp đồng tích hợp là quản trị những lời hứa giữa các hệ thống**, không chỉ thêm `v2` vào URL hoặc tăng version JSON schema. Một thay đổi có thể parse được nhưng vẫn phá ý nghĩa `READY`, retry, quyền, idempotency hoặc khả năng khôi phục công việc bất đồng bộ. Ngược lại, một thay đổi schema lớn vẫn có thể đưa vào an toàn nếu reader/writer được chuyển đúng thứ tự và có kiểm chứng.

Trong Internal Developer Platform, cách làm bền vững là **contract có chủ sở hữu và semantics rõ → version theo từng ranh giới → compatibility matrix → schema + semantic + security + provider conformance tests → expand–migrate–observe–contract → deprecation dựa trên dữ liệu và đường phục hồi**. Nhờ đó platform có thể thay Git, CI, Kubernetes, cloud adapter, catalog và golden-path workflow mà không biến nâng cấp công nghệ thành sự cố quyền, thất lạc tài nguyên hoặc trải nghiệm self-service không đáng tin.
