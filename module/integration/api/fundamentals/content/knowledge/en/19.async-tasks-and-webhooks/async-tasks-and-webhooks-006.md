# Thiết kế webhook subscription, callback URL và vòng đời đăng ký

## 1. Từ “gửi sự kiện” đến một hợp đồng tích hợp có vòng đời

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API được hiểu là **hợp đồng giao tiếp giữa các hệ thống**: request–response, HTTP, dữ liệu, lỗi, phiên bản và khả năng tương thích phải đi cùng bảo mật, độ tin cậy và hiệu năng. Webhook cũng là một dạng API contract, nhưng chiều tương tác đảo ngược: **nhà cung cấp sự kiện chủ động gọi HTTP endpoint của bên đăng ký** khi sự kiện liên quan xảy ra.

Ví dụ một nền tảng thương mại muốn thông báo cho hệ thống kho của đối tác khi đơn hàng được thanh toán. Thay vì đối tác gọi liên tục:

~~~http
GET /v1/orders/ORD-81 HTTP/1.1
Host: commerce.example.com
~~~

nền tảng có thể gửi:

~~~http
POST /integrations/commerce/webhooks HTTP/1.1
Host: hooks.partner.example
Content-Type: application/json
Webhook-Event-Id: evt_01

{
  "id": "evt_01",
  "type": "order.paid",
  "occurredAt": "2026-11-27T09:10:00Z",
  "data": {
    "orderId": "ORD-81",
    "paymentStatus": "paid"
  }
}
~~~

Nhưng **biết một URL chưa đủ để gửi an toàn**. Nhà cung cấp cần biết đối tác nào đăng ký, được nhận sự kiện nào, endpoint có thực sự thuộc quyền quản lý của họ không, callback có đang hoạt động không, credential xác minh nào được dùng, khi nào được retry, và phải làm gì nếu URL ngừng phục vụ.

Đây là lý do webhook cần một đối tượng **subscription** có danh tính và vòng đời riêng:

~~~mermaid
flowchart LR
    A["Subscriber / Partner"] -->|"Quản lý subscription"| B["Webhook Control API"]
    B --> C["Subscription Registry"]
    D["Business Service"] --> E["Event / Outbox"]
    E --> F["Delivery Worker"]
    C --> F
    F -->|"HTTPS POST + signature"| G["Callback Endpoint"]
    G --> H["Queue / Event Processor"]
~~~

Trong sơ đồ có **hai luồng độc lập nhưng liên kết chặt**:

1. **Control plane:** Tạo, xác minh, sửa, tạm dừng, kích hoạt lại, đổi URL/secret và hủy subscription.
2. **Delivery plane:** Lấy sự kiện đủ điều kiện, ký request, gửi tới callback, nhận acknowledgment, retry, đối soát và ghi lịch sử.

Một thiết kế tốt không chỉ có “POST JSON tới một URL”, mà phải quy định **ai được đăng ký**, **subscription hợp lệ khi nào**, **dữ liệu nào được gửi**, **mỗi lần gửi được xử lý ra sao** và **khi kết nối lỗi thì khôi phục thế nào**.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Mô hình hóa subscription bằng ID, owner, tenant, event types, filter, phiên bản schema, callback URL và trạng thái.
- Thiết kế HTTP API tạo/đọc/cập nhật/tạm dừng/kích hoạt/xóa subscription.
- Xác minh **khả năng kiểm soát callback** mà không coi challenge là một giấy phép nhận dữ liệu tự động.
- Bảo vệ hạ tầng khỏi **SSRF, DNS rebinding, redirect lạm dụng** và rò rỉ secret.
- Thiết kế signature, secret rotation, retry, timeout, dead-letter, replay và idempotent consumer.
- Công bố contract rõ về **at-least-once delivery, ordering, acknowledgment** và schema evolution.
- Kiểm thử các chuyển trạng thái, lỗi mạng, quyền truy cập và điều kiện vận hành.

## 2. Phân biệt event, subscription, delivery và attempt

Đây là bốn đối tượng **không được gộp làm một**.

| Đối tượng | Trả lời câu hỏi | Ví dụ ID |
| --- | --- | --- |
| **Event** | Điều gì đã xảy ra trong hệ thống nguồn? | `evt_01` |
| **Subscription** | Ai muốn nhận loại sự kiện nào tại endpoint nào? | `whsub_81` |
| **Delivery** | Sự kiện cụ thể này được giao cho subscription nào? | `whdel_91` |
| **Delivery attempt** | Lần thử HTTP thứ mấy cho delivery đó? | `whattempt_03` |

Một event `order.paid` có thể đến **ba subscription khác nhau**; mỗi subscription có một delivery riêng. Nếu endpoint của một subscription bị timeout hai lần, cùng delivery có thể có **ba HTTP attempts**.

~~~text
Event: evt_01
  |
  +-- Subscription whsub_A -> Delivery whdel_A1
  |                            +-- Attempt 1: timeout
  |                            +-- Attempt 2: 503
  |                            +-- Attempt 3: 204 (ack)
  |
  +-- Subscription whsub_B -> Delivery whdel_B1
  |                            +-- Attempt 1: 200 (ack)
  |
  +-- Subscription whsub_C -> Delivery whdel_C1
                               +-- Attempt 1: 410 (terminal policy)
~~~

**Event ID** cần ổn định để consumer nhận diện cùng một business event. **Delivery ID** ổn định qua các lần thử của cùng cặp event–subscription. **Attempt ID** thay đổi khi HTTP request được gửi lại. Provider phải tài liệu hóa ID nào ổn định, ID nào thay đổi; không ép consumer dedup bằng attempt ID.

### 2.1. Một subscription không phải một job

Subscription là **quy tắc nhận các sự kiện trong tương lai**. Job bất đồng bộ có một operation ID và thường có kết quả cuối; subscription có thể hoạt động nhiều tháng, nhận hàng nghìn events, bị pause, rotate secret hoặc revoke.

Vì vậy, không nên chỉ trả `202 Accepted` khi tạo subscription rồi quên mất trạng thái và quyền quản lý. Nó phải là một **resource có thể tra cứu và quản trị**.

## 3. Trước khi thiết kế endpoint: xác định hợp đồng sự kiện

Subscription chỉ có ý nghĩa khi danh mục sự kiện đủ rõ.

### 3.1. Event types có ngữ nghĩa nghiệp vụ ổn định

Ví dụ:

| Event type | Khi nào phát? | Dữ liệu tối thiểu |
| --- | --- | --- |
| `order.created` | Đơn hàng được tạo trong nguồn | `orderId`, `version` |
| `order.paid` | Thanh toán được xác nhận theo hợp đồng | `orderId`, `paymentId`, `version` |
| `order.cancelled` | Hủy đơn có hiệu lực | `orderId`, `reasonCode`, `version` |
| `refund.completed` | Hoàn tiền đã được xác nhận hoàn tất | `refundId`, `orderId`, `version` |
| `customer.updated` | Thông tin khách được cập nhật | `customerId`, `changedFields`, `version` |

Không nên dùng một tên mơ hồ `payment.updated` nếu consumer cần biết sự khác nhau giữa **đã nhận yêu cầu**, **đang xử lý**, **xác nhận thành công** và **thất bại cuối**.

### 3.2. Chọn push dạng snapshot hay thông báo tham chiếu

**Full payload**:

~~~json
{
  "type": "order.paid",
  "data": {
    "orderId": "ORD-81",
    "status": "paid",
    "totalMinor": 125000,
    "currency": "VND"
  }
}
~~~

Ưu điểm: consumer xử lý nhanh, ít gọi API bổ sung. Rủi ro: payload có thể chứa dữ liệu nhạy cảm, quá lớn hoặc stale khi được retry sau vài giờ.

**Thin event / reference payload**:

~~~json
{
  "type": "order.paid",
  "data": {
    "orderId": "ORD-81",
    "resourceVersion": 12
  }
}
~~~

Consumer dùng quyền riêng để gọi `GET /v1/orders/ORD-81` nếu cần thêm dữ liệu. Ưu điểm: **giảm dữ liệu chủ động push** và áp dụng object-level authorization khi đọc. Đánh đổi: tăng round trip, phải xử lý khi resource đã đổi hoặc bị xóa. **GET trạng thái hiện tại không nhất thiết cho biết representation đúng tại thời điểm sự kiện.**

### 3.3. Versioning cần định nghĩa trước khi có subscriber

Một subscription có thể chọn `eventSchemaVersion` hoặc `apiVersion`. Cần trả lời:

- Event v1/v2 tồn tại song song không?
- Version được cố định **tại subscription** hay từng event type?
- Field mới có thể được thêm theo chính sách tương thích không?
- Event được retry có giữ **cùng payload version** như lần đầu không?
- Khi bỏ version cũ, subscriber nhận cảnh báo và thời hạn migrate thế nào?

Không nên âm thầm đổi cấu trúc JSON của một delivery đang retry chỉ vì provider vừa deploy bản mới. Một cách dễ đối soát là **đóng băng event representation của delivery** trong phạm vi retention và policy.

## 4. Mô hình dữ liệu subscription

Một subscription minh họa:

~~~json
{
  "id": "whsub_81",
  "tenantId": "TENANT-81",
  "ownerClientId": "partner-erp-production",
  "description": "Notify partner warehouse about paid orders",
  "callbackUrl": "https://hooks.partner.example/integrations/orders",
  "eventTypes": ["order.paid", "order.cancelled"],
  "eventSchemaVersion": "2026-11-01",
  "filters": {
    "storeId": "STORE-7"
  },
  "status": "pending_verification",
  "verificationExpiresAt": "2026-11-27T10:00:00Z",
  "createdAt": "2026-11-27T09:00:00Z",
  "updatedAt": "2026-11-27T09:00:00Z",
  "revision": 1
}
~~~

### 4.1. Định danh không phải quyền

`subscriptionId` là khóa tham chiếu, **không phải bearer token**. Caller phải được xác thực và được ủy quyền để đọc/sửa subscription. Server không được suy tenant từ ID hoặc body rồi bỏ qua authorization.

### 4.2. Những trường nên có

| Nhóm | Trường đề xuất | Ghi chú |
| --- | --- | --- |
| Identity | `id`, `ownerClientId`, `tenantId` | Tenant từ ngữ cảnh đáng tin, không nhận mù từ body |
| Destination | `callbackUrl` | URL canonicalized/validated theo policy |
| Selection | `eventTypes`, `filters` | Chỉ cho event và scope caller được phép |
| Compatibility | `eventSchemaVersion` | Quy tắc nâng version, deprecated |
| Lifecycle | `status`, `createdAt`, `updatedAt` | Có state machine |
| Verification | `verifiedAt`, `verificationExpiresAt` | Không đồng nhất verified với always healthy |
| Security | `signingKeyId` hoặc reference nội bộ | Không trả signing secret qua GET |
| Concurrency | `revision`, `ETag` | Tránh lost update khi nhiều quản trị viên sửa |
| Operations | `failureCount`, `lastDeliveryAt`, `lastSuccessAt` | Metadata quan sát, hạn chế suy diễn “online” |
| Retention | `deliveryRetentionPolicy` | Tách khỏi retention của subscription |

`lastSuccessAt` chỉ nói endpoint từng xác nhận một lần gửi; **không chứng minh callback hiện còn thuộc quyền kiểm soát của subscriber**.

### 4.3. Subscription có thể chọn filter nhưng không được tự mở rộng quyền

Giả sử client chỉ có quyền xem đơn hàng của STORE-7. Nếu body yêu cầu `"storeId":"STORE-8"`, server **phải kiểm tra authorization** và từ chối. Thêm filter có thể **thu hẹp** tập event nhưng không được dùng để **mở rộng** tập dữ liệu vượt scope.

Một filter có thể áp dụng lúc event xảy ra, lúc delivery được tạo hoặc lúc gửi. Hợp đồng phải công bố **thời điểm đánh giá filter** để tránh thay đổi danh sách sự kiện giữa các lần retry.

## 5. API tạo subscription

### 5.1. Request minh họa

~~~http
POST /v1/webhook-subscriptions HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: create-whsub-orders-01

{
  "description": "Warehouse order notifications",
  "callbackUrl": "https://hooks.partner.example/integrations/orders",
  "eventTypes": ["order.paid", "order.cancelled"],
  "eventSchemaVersion": "2026-11-01",
  "filters": {
    "storeId": "STORE-7"
  }
}
~~~

Server cần kiểm tra:

1. Credential có quyền quản lý subscription cho tenant hay không.
2. Event types có được phát hành và caller được phép nhận không.
3. Filter có trong schema, không vượt scope được cấp.
4. Callback URL thỏa chính sách HTTPS, hostname/port/network.
5. Số subscription chưa vượt quota.
6. Cùng request retry với `Idempotency-Key` có tạo trùng subscription hay không.
7. Version schema đang được hỗ trợ.

**Không dùng việc đăng ký URL thành công để tự động gửi dữ liệu thật tới endpoint chưa được xác minh.**

### 5.2. Response cho subscription chưa xác minh

~~~http
HTTP/1.1 201 Created
Location: /v1/webhook-subscriptions/whsub_81
Content-Type: application/json
Cache-Control: no-store
ETag: "whsub-81-v1"

{
  "id": "whsub_81",
  "status": "pending_verification",
  "callbackUrl": "https://hooks.partner.example/integrations/orders",
  "eventTypes": ["order.paid", "order.cancelled"],
  "eventSchemaVersion": "2026-11-01",
  "verification": {
    "state": "required",
    "expiresAt": "2026-11-27T10:00:00Z"
  }
}
~~~

**201 Created** ở đây xác nhận **resource subscription đã được tạo**, không có nghĩa callback đã chứng minh quyền kiểm soát hoặc delivery đã kích hoạt. Nếu việc tạo subscription phải qua một operation bất đồng bộ phức tạp, API có thể chọn **202 Accepted** cùng operation status resource; phải mô tả khác biệt này rõ ràng.

### 5.3. Secret ký webhook được phân phối khi nào?

Receiver cần biết secret hoặc public key/trust material để kiểm tra webhook thật. Có thể có:

- **Secret generated by provider:** Chỉ trả một lần qua kênh được bảo vệ cho chủ sở hữu có quyền; receiver lưu trong secret manager.
- **Provider-to-provider key distribution:** Tạo và lưu vào kho bí mật được ủy quyền mà không hiện plaintext trong UI/API quản trị.
- **Asymmetric signing:** Provider ký bằng private key; subscriber lấy public key tin cậy theo key ID và cơ chế phân phối xác thực.

Nếu API tạo trả `signingSecret` một lần, response phải có chính sách **không log, không cache, không hiển thị lại trong GET**, và quyền cấp phát riêng. Cách này **không phải bắt buộc cho mọi nhà cung cấp**; thiết kế phải công bố luồng provisioning cụ thể.

## 6. Subscription lifecycle: nhiều trạng thái hơn active/inactive

Một state machine đề xuất:

~~~mermaid
stateDiagram-v2
    [*] --> pending_verification: create
    pending_verification --> active: verify success
    pending_verification --> disabled: verify expired/abuse policy
    active --> paused: owner pauses
    paused --> active: owner resumes after checks
    active --> disabled: policy or repeated failures
    paused --> disabled: policy
    disabled --> pending_verification: authorized recovery
    active --> pending_verification: callback URL changed
    paused --> pending_verification: callback URL changed
    active --> deleted: owner deletes
    paused --> deleted: owner deletes
    disabled --> deleted: owner deletes
    pending_verification --> deleted: owner deletes
    deleted --> [*]
~~~

Không có state machine duy nhất được chuẩn hóa cho mọi webhook provider. Điều quan trọng là **mỗi trạng thái có ngữ nghĩa và chuyển trạng thái hợp lệ, rõ về việc có được phát dữ liệu hay không**.

### 6.1. Bảng trạng thái

| Status | Ý nghĩa | Có gửi sự kiện nghiệp vụ mới không? |
| --- | --- | --- |
| `pending_verification` | Subscription đã tạo nhưng callback chưa được xác minh theo policy | **Không** |
| `active` | Được phép phát delivery theo event/filter và giới hạn đã công bố | **Có** |
| `paused` | Chủ sở hữu tạm ngừng delivery | **Không gửi**, xử lý backlog theo contract |
| `disabled` | Provider tắt vì lỗi liên tục, bảo mật hoặc policy | **Không**, cần recovery được ủy quyền |
| `deleted` | Subscription ngừng tồn tại về mặt sử dụng | **Không**, lịch sử/audit xử lý theo retention |

Nếu có `expired`, `suspended`, `pending_approval` hoặc `draining`, chúng cần được định nghĩa thêm, không nên để client tự đoán.

### 6.2. Transition cần người có quyền

Một subscriber bình thường có thể pause subscription của mình, nhưng **không được tùy ý bỏ qua chính sách disabled vì nghi ngờ bị chiếm quyền**. Recovery từ trạng thái disabled do bảo mật có thể đòi kiểm tra lại endpoint, rotate key hoặc phê duyệt.

### 6.3. Không gửi dữ liệu nhạy cảm khi chưa verified

Trong trạng thái `pending_verification`, sender chỉ nên gửi **verification probe không chứa dữ liệu khách hàng**, theo giới hạn an toàn. Các event phát sinh trong lúc pending được **queue tạm**, **bỏ qua** hay **bắt đầu nhận sau active** phải được ghi rõ.

Đừng âm thầm coi việc có một URL hợp lệ về cú pháp là đủ để gửi order/customer events.

## 7. Vì sao phải xác minh callback URL?

Một chủ thể có thể gửi bất kỳ URL nào khi tạo subscription, ví dụ một trang của người khác hoặc một địa chỉ nội bộ. Nếu provider gửi webhook ngay:

- Có thể tiết lộ nội dung đơn hàng cho bên thứ ba không được ủy quyền.
- Có thể khiến server gửi HTTP request tới **nội bộ hạ tầng của chính provider** (SSRF).
- Có thể dùng hạ tầng webhook để quét cổng, đánh thức dịch vụ hoặc tạo lưu lượng tới mục tiêu.
- Có thể gây rò rỉ qua redirect, URL query, logs hoặc endpoint bị chiếm.

**Xác minh endpoint** thường nhằm xác nhận bên đăng ký có thể **điều khiển một hành vi được yêu cầu ở callback URL**. Nhưng phải phân biệt:

1. **URL reachable:** Provider kết nối được tới endpoint.
2. **Control proof:** Endpoint đáp ứng challenge đúng, chứng tỏ caller đăng ký có khả năng cấu hình endpoint đó ở mức nhất định.
3. **Authorization:** Chủ sở hữu subscription có quyền nhận event của tenant/resource được yêu cầu.
4. **Ongoing security:** Endpoint tiếp tục ở vùng mạng tin cậy và không bị đổi DNS/ownership hay compromise.

**Proof of URL control không thay thế authorization và không phải xác nhận vĩnh viễn.**

## 8. Một giao thức verification challenge minh họa

Một thiết kế có thể dùng **HTTPS POST challenge** không chứa dữ liệu nghiệp vụ.

### 8.1. Chuỗi tương tác

~~~mermaid
sequenceDiagram
    participant A as Partner Admin
    participant S as Subscription API
    participant V as Verification Worker
    participant R as Partner Callback
    A->>S: POST create subscription
    S-->>A: 201, status=pending_verification
    S->>V: Queue verification probe
    V->>R: HTTPS POST challenge nonce + subscription ID
    R-->>V: 200 JSON echo nonce
    V->>V: Check nonce, deadline, URL and policy
    V->>S: Mark verified/active
    A->>S: GET subscription
    S-->>A: status=active
~~~

### 8.2. Request challenge

~~~http
POST /integrations/orders HTTP/1.1
Host: hooks.partner.example
Content-Type: application/json
Webhook-Verification: challenge-v1

{
  "type": "webhook.endpoint_verification",
  "subscriptionId": "whsub_81",
  "challenge": "nonce-from-secure-random-generator",
  "expiresAt": "2026-11-27T09:05:00Z"
}
~~~

`challenge` là **giá trị ngẫu nhiên khó đoán, ngắn hạn**, không phải dữ liệu người dùng hoặc credential cấp quyền. Nếu dùng chung signing mechanism cho challenge, receiver phải được phân phối verifier secret/trust material trước đó.

### 8.3. Response challenge

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "challenge": "nonce-from-secure-random-generator"
}
~~~

Provider chỉ công nhận khi **giá trị challenge khớp chính xác**, probe còn hạn, subscription chưa bị thay đổi/hủy, URL vẫn phù hợp chính sách và response tới từ kết nối callback đã kiểm soát. Có thể dùng một giao thức GET/HEAD, DNS ownership proof hoặc challenge đã ký khác; đây là **ví dụ thiết kế**, không phải giao thức webhook bắt buộc.

### 8.4. Challenge cũng tạo request outbound: phải chống SSRF

Việc nói “chỉ gửi challenge vô hại” **không làm outbound request trở nên vô hại**. Một HTTP POST trống hay một HTTP GET tới metadata service nội bộ vẫn có thể gây tác dụng không mong muốn.

Do đó **kiểm tra URL/network phải xảy ra trước cả verification probe**, không chỉ trước delivery nghiệp vụ.

### 8.5. Retry verification có giới hạn

API có thể cung cấp:

~~~http
POST /v1/webhook-subscriptions/whsub_81/verification-attempts HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/json

{}
~~~

Endpoint trên là **API tùy biến minh họa**. Server phải rate-limit, ghi audit và không cho caller biến nó thành máy phát probe vô hạn tới URL của người khác. Verification thất bại nên trả **trạng thái/mã lý do an toàn** cho owner, không lộ chi tiết hạ tầng mạng nội bộ.

## 9. Xác thực URL ở cả cú pháp lẫn đích mạng

Callback URL là đầu vào nguy hiểm vì nó khiến server **khởi tạo một kết nối HTTP outbound**.

### 9.1. Kiểm tra tối thiểu

| Ràng buộc | Lý do |
| --- | --- |
| **HTTPS** bắt buộc cho production | Chống nghe lén/sửa đổi khi gửi event |
| Hostname/domain phù hợp chính sách | Tránh endpoint vô danh hoặc vùng mạng sai |
| Không username/password trong URL | Tránh phát tán credential qua URL/log |
| Chỉ những port được cho phép | Giảm rủi ro SSRF/quét dịch vụ |
| Không fragment | Fragment không gửi tới server, dễ gây nhầm contract |
| Query string được kiểm soát | Có thể chứa token, PII và bị log |
| Giới hạn độ dài/encoding | Tránh parser ambiguity và resource abuse |
| Chứng chỉ TLS hợp lệ, hostname check | Chống kết nối tới endpoint giả mạo |
| Giới hạn response và redirect | Tránh redirect tùy ý, memory exhaustion |

Không nên cố “lọc URL” bằng một regex đơn giản. URL parser phải xử lý **IDN/punycode, IPv4/IPv6, percent encoding, hostname normalization, userinfo, dấu chấm cuối hostname, port mặc định** và những trường hợp không thông thường.

### 9.2. SSRF: chặn cả IP nội bộ sau DNS resolve

Những đích thường phải bị chặn khỏi webhook public:

- Loopback (`127.0.0.0/8`, `::1`).
- Private RFC 1918 (`10/8`, `172.16/12`, `192.168/16`).
- Link-local (`169.254/16`, `fe80::/10`).
- IPv6 unique-local (`fc00::/7`).
- Metadata endpoints và dải địa chỉ dành riêng theo kiến trúc cloud.
- Multicast, unspecified, địa chỉ reserved và các đích nội bộ đặc biệt khác theo policy.

Danh sách ví dụ **không đủ làm bộ lọc hoàn chỉnh**. Cần dùng IP/network classification đáng tin, xử lý cả địa chỉ IPv4 được biểu diễn dưới dạng IPv6-mapped và **egress network policy** ở tầng hạ tầng.

### 9.3. DNS rebinding và re-resolution

Một hostname có thể phân giải:

~~~text
Khi tạo subscription: hooks.partner.example -> IP công khai
Khi gửi delivery sau đó: hooks.partner.example -> IP nội bộ
~~~

Nếu chỉ kiểm tra DNS ở thời điểm đăng ký rồi tin mãi, attacker có thể lợi dụng **DNS rebinding hoặc thay đổi DNS**.

Cần:

- Resolve và **xác thực đích thực tế** trước khi kết nối, kể cả các lần retry.
- Không để thư viện HTTP tự resolve sang IP khác **sau khi đã validate** mà không có cơ chế gắn kết/kiểm soát.
- Nếu kết nối theo IP đã kiểm tra, vẫn giữ đúng hostname cho **TLS SNI và certificate hostname verification**.
- Áp dụng **egress firewall/proxy** chặn mạng nội bộ ngay cả khi validation logic bị bypass.
- Xem xét mọi bản ghi A/AAAA/CNAME và hành vi fallback địa chỉ của client.

**Validation tại application layer và egress policy là hai lớp bổ sung**, không thay thế cho nhau.

### 9.4. Không tự động theo redirect

Nếu callback trả:

~~~http
HTTP/1.1 302 Found
Location: http://169.254.169.254/
~~~

sender **không nên tự động follow**. Ngay cả redirect sang một domain công khai khác cũng có thể làm chữ ký, quyền sở hữu và nơi nhận dữ liệu thay đổi.

Một chính sách đơn giản là **không follow bất kỳ 3xx nào cho webhook**, coi 3xx là delivery không được xác nhận theo contract. Nếu thực sự hỗ trợ redirect, phải tái xác minh toàn bộ URL, host, IP, TLS và giới hạn chain; nhưng mô hình này phức tạp và thường không cần thiết.

### 9.5. HTTPS không giải quyết toàn bộ rủi ro

HTTPS bảo vệ **kênh**, không bảo đảm tenant có quyền nhận event, không ngăn một endpoint đã được verify nhưng bị compromise, và không tự chặn SSRF đến một HTTPS service nội bộ.

## 10. Verify endpoint không có nghĩa đăng ký hợp lệ về quyền dữ liệu

Giả sử người dùng của Tenant A kiểm soát hoàn toàn `https://hooks.a.example` và vượt challenge. Họ vẫn **không** được đăng ký `order.paid` của Tenant B.

Phải kiểm tra độc lập:

1. Caller có quyền `webhooks:manage` trong tenant.
2. Event type có được cấp cho caller/plan hay không.
3. Filter nằm trong phạm vi tài nguyên caller được phép.
4. Endpoint vượt verification và network policy.
5. Signing credential được cấp đúng subscription.
6. Quota và security policy không bị vi phạm.

**Cần cả “đúng người đăng ký” lẫn “đúng endpoint”**. Việc một URL có thể echo challenge không chứng minh rằng nó được phép nhận dữ liệu của bất kỳ tenant nào.

### 10.1. Callback bị chuyển quyền sở hữu sau verification

Domain có thể đổi chủ, DNS có thể bị sửa, server có thể bị xâm nhập. Một subscription `active` vì đã verify hôm qua không có nghĩa endpoint luôn an toàn về sau.

Những thay đổi như **callback URL đổi, chứng chỉ/trust bất thường, security incident, chủ sở hữu credential thay đổi** có thể yêu cầu re-verification hoặc pause. Mức độ giám sát phải được xác định theo độ nhạy event và môi trường.

## 11. Truy vấn, cập nhật và tránh mất thay đổi subscription

### 11.1. GET subscription metadata

~~~http
GET /v1/webhook-subscriptions/whsub_81 HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "whsub-81-v3"
Cache-Control: no-store

{
  "id": "whsub_81",
  "status": "active",
  "callbackUrl": "https://hooks.partner.example/integrations/orders",
  "eventTypes": ["order.paid", "order.cancelled"],
  "eventSchemaVersion": "2026-11-01",
  "revision": 3,
  "verifiedAt": "2026-11-27T09:01:00Z"
}
~~~

**Không trả signing secret trong GET.** Metadata có thể bao gồm `signingKeyId` và ngày rotation, nhưng chỉ cho owner có quyền phù hợp.

### 11.2. PATCH subscription với concurrency control

~~~http
PATCH /v1/webhook-subscriptions/whsub_81 HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/merge-patch+json
If-Match: "whsub-81-v3"

{
  "eventTypes": ["order.paid"]
}
~~~

Nếu server chấp nhận:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "whsub-81-v4"

{
  "id": "whsub_81",
  "status": "active",
  "eventTypes": ["order.paid"],
  "revision": 4
}
~~~

Nếu một quản trị viên khác đã thay đổi subscription từ revision 3 sang revision 4, server có thể trả **412 Precondition Failed**. `If-Match` tránh hai admin vô tình ghi đè thay đổi của nhau.

### 11.3. Thay event types phải xét dữ liệu đã queue

Nếu từ `["order.paid","order.cancelled"]` đổi thành `["order.paid"]`, cần công bố:

- Những `order.cancelled` đã được đưa vào delivery queue trước lúc sửa có còn được gửi không?
- Chỉ các event **phát sinh sau revision mới** mới chịu filter mới?
- Các delivery đang retry có bị hủy hay vẫn dùng cấu hình khi tạo?
- Có yêu cầu lại quyền nếu thêm event nhạy cảm không?

Một chính sách dễ đối soát là **lưu subscription revision và filter decision tại thời điểm tạo delivery**. Nếu cần hủy cả backlog, hãy cung cấp thao tác rõ, không lặng lẽ dùng filter mới để viết lại quá khứ.

## 12. Đổi callback URL: không phải chỉ sửa một trường text

Callback URL là **ranh giới phân phối dữ liệu**, thay đổi nó có thể chuyển sự kiện sang một hệ thống khác.

### 12.1. Quy trình an toàn

1. Caller có quyền quản lý subscription và quyền đổi endpoint.
2. Server kiểm tra URL mới theo policy và egress restrictions.
3. Tạo **candidate endpoint** hoặc chuyển subscription sang `pending_verification`.
4. **Không gửi event nghiệp vụ tới URL mới chưa verified**.
5. Gửi challenge tới URL mới, validate response và timeout.
6. Chỉ khi xác minh thành công mới kích hoạt URL mới.
7. Định nghĩa rõ cách xử lý pending deliveries và URL cũ.
8. Ghi audit đổi endpoint, không lưu secret hoặc raw sensitive payload.

### 12.2. Hai lựa chọn vận hành

| Cách đổi | Lợi ích | Rủi ro/điều kiện |
| --- | --- | --- |
| **Pause delivery trong lúc verify URL mới** | Không gửi dữ liệu ra đích chưa xác minh; đơn giản về bảo mật | Có backlog, cần retention và SLA recovery |
| **Giữ URL cũ đang active tới lúc đổi nguyên tử** | Ít gián đoạn | Không phù hợp nếu URL cũ đã bị compromise; phải quy định rõ deliveries đang chạy |

Không có một lựa chọn đúng cho mọi sự cố. **Nếu đổi URL vì nghi ngờ đích cũ bị chiếm, tiếp tục gửi tới đích cũ để duy trì uptime có thể không an toàn.**

### 12.3. Ví dụ trạng thái chờ URL mới

~~~http
PATCH /v1/webhook-subscriptions/whsub_81 HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/merge-patch+json
If-Match: "whsub-81-v4"

{
  "callbackUrl": "https://hooks-v2.partner.example/integrations/orders"
}

HTTP/1.1 200 OK
Content-Type: application/json
ETag: "whsub-81-v5"

{
  "id": "whsub_81",
  "status": "pending_verification",
  "callbackUrl": "https://hooks-v2.partner.example/integrations/orders",
  "deliveryPolicy": "paused_until_verified"
}
~~~

Đây là **chính sách minh họa**: hệ thống chủ động ngừng delivery từ lúc đổi endpoint cho đến khi verify URL mới. Nếu chọn cách staging candidate URL, schema và status phải mô tả rõ URL nào hiện active, URL nào pending.

### 12.4. In-flight delivery không biến mất chỉ vì PATCH

Một HTTP delivery tới URL cũ có thể đang chạy khi subscription được sửa. Cần định nghĩa:

- Dùng subscription revision đã gắn với attempt hay revision mới nhất?
- Có hủy request đang mở không?
- Nếu URL cũ bị compromise, có cơ chế khẩn cấp **disable and revoke signing secret** không?
- Cần làm gì với những attempt đã gửi body mà chưa nhận ACK?

**Không hứa rằng PATCH URL ngay lập tức thu hồi mọi byte đã gửi trên network.**

## 13. Pause, resume, disable và delete

### 13.1. Pause do subscriber yêu cầu

~~~http
POST /v1/webhook-subscriptions/whsub_81/pause HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/json

{"reasonCode":"MAINTENANCE"}

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"whsub_81","status":"paused"}
~~~

Đây là **endpoint action minh họa**, không phải bắt buộc của HTTP. Một API có thể dùng PATCH với `status` nếu quy tắc chuyển trạng thái vẫn được thực thi chặt chẽ.

### 13.2. Resume phải kiểm tra điều kiện

Resume không nên chỉ là `status = "active"` trong database. Server cần kiểm tra:

- Caller vẫn có quyền nhận event.
- Endpoint hiện có còn phù hợp URL/network policy.
- Challenge/verification còn được coi là hợp lệ theo chính sách.
- Subscription không bị **security-disabled**.
- Signing material và event version còn dùng được.
- Backlog có thể khôi phục trong retention không.

### 13.3. Provider disable vì lỗi lâu dài

Ví dụ một endpoint liên tục trả 401 hoặc 404, hoặc TLS certificate hết hạn. Provider có thể chuyển `active → disabled` sau ngưỡng chính sách:

~~~json
{
  "id": "whsub_81",
  "status": "disabled",
  "statusReason": "DELIVERY_FAILURE_THRESHOLD",
  "disabledAt": "2026-11-27T12:00:00Z"
}
~~~

Không tự động coi mọi 401/404 là sai URL vĩnh viễn ngay sau **một attempt**; mạng/proxy/deployment có thể tạm lỗi. Ngưỡng disable và loại lỗi terminal phải được tài liệu hóa.

### 13.4. Delete không bắt buộc xóa lịch sử kiểm toán ngay

~~~http
DELETE /v1/webhook-subscriptions/whsub_81 HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>

HTTP/1.1 204 No Content
~~~

Việc xóa cần ngừng tạo delivery mới; pending/in-flight attempts, retention, report và audit phải theo chính sách. Provider có thể giữ **tombstone metadata** để chống trùng hoặc phục vụ đối soát, không cần giữ secret không còn sử dụng.

Lần DELETE lặp có thể trả 204 hoặc 404 theo contract. Không bắt buộc response giống hệt để DELETE có intended effect lũy đẳng.

## 14. Đăng ký webhook gắn với một cơ chế xác thực delivery

Khi provider POST event tới callback, receiver cần phân biệt request **thực sự do provider gửi** với request giả mạo từ Internet.

Những phương án có thể dùng:

- **HMAC signature:** Provider và receiver chia sẻ một signing secret; provider ký các byte đã định và receiver tự xác minh.
- **Asymmetric signature:** Provider ký bằng private key; receiver lấy public key từ trust source được cấu hình tin cậy.
- **mTLS:** Hai phía xác thực danh tính ở tầng TLS nếu hạ tầng và routing hỗ trợ.
- **Authentication bổ sung:** Các dạng token hoặc credential do hai bên thỏa thuận; cần cân nhắc expiry, rotation và khả năng rò rỉ.

**Không có cơ chế nào được bảo đảm chỉ nhờ việc request đến một URL bí mật.** Callback URL không nên được coi là credential; URL có thể xuất hiện trong deployment config, logs hoặc monitoring.

### 14.1. HMAC signature là mô hình dễ hiểu để bắt đầu

Giả sử mỗi subscription có một signing secret riêng `S_81` mà chỉ provider và receiver được phép sở hữu. Với body là các **raw bytes chính xác đã gửi**, provider tính:

~~~text
canonicalPrefix =
    "v1\n" +
    timestamp + "\n" +
    subscriptionId + "\n" +
    eventId + "\n" +
    deliveryId + "\n" +
    attemptId + "\n" +
    keyId + "\n"

messageBytes = UTF8(canonicalPrefix) || rawBodyBytes
signature = HMAC_SHA256(signingSecret, messageBytes)
headerValue = "v1=" + HEX(signature)
~~~

Đây là **định dạng ký do bài học tự định nghĩa**, không phải chuẩn webhook chung. Việc dùng `\n` làm dấu phân cách chỉ an toàn khi các trường được **validate chặt** và có canonicalization không mơ hồ; một hệ thống production có thể dùng length-prefix hoặc giao thức ký được chuẩn hóa phù hợp.

### 14.2. Delivery request có chữ ký

~~~http
POST /integrations/orders HTTP/1.1
Host: hooks.partner.example
Content-Type: application/json
Webhook-Subscription-Id: whsub_81
Webhook-Event-Id: evt_01
Webhook-Delivery-Id: whdel_91
Webhook-Attempt-Id: whattempt_03
Webhook-Key-Id: wk_2026_b
Webhook-Timestamp: 2026-11-27T09:10:30Z
Webhook-Signature: v1=<hex-hmac-redacted>

{
  "id": "evt_01",
  "type": "order.paid",
  "schemaVersion": "2026-11-01",
  "occurredAt": "2026-11-27T09:10:00Z",
  "data": {
    "orderId": "ORD-81",
    "resourceVersion": 12
  }
}
~~~

Tất cả header `Webhook-*` ở đây là **quy ước của API minh họa**, không phải header mặc định của HTTP. Nếu áp dụng cần công bố chính xác cú pháp, cách ký, encoding, thứ tự field và phiên bản thuật toán.

### 14.3. Chữ ký cần bao phủ metadata quan trọng

Nếu server ký body nhưng để `Webhook-Subscription-Id`, `Webhook-Event-Id` hay `Webhook-Delivery-Id` không được bảo vệ, attacker có thể sửa các header đó mà vẫn giữ nguyên chữ ký của body. Cần ký metadata cần thiết hoặc ràng buộc bằng cơ chế trust riêng.

`keyId` có thể giúp chọn verifier key, nhưng receiver phải tra `keyId` trong **danh sách key tin cậy của đúng subscription**, không cho header tự chỉ tới một URL public key do attacker kiểm soát.

## 15. Receiver kiểm tra chữ ký trước khi tin nội dung

Một callback có thể nhận JSON hợp lệ và vẫn là request giả mạo.

### 15.1. Quy trình verification

~~~text
receive HTTP POST with rawBodyBytes and webhook headers

reject if body exceeds configured maximum
validate header syntax and expected signature version

subscription = lookupTrustedSubscription(subscriptionId)
key = lookupActiveOrOverlappingKey(subscription, keyId)

require timestamp within allowed skew/replay window
canonicalPrefix = buildPrefixFromValidatedHeaders()
expected = HMAC_SHA256(key.secret, UTF8(canonicalPrefix) || rawBodyBytes)

if not constantTimeEqual(expected, signatureFromHeader):
    return authenticationFailure()

event = parseJsonWithSchemaLimits(rawBodyBytes)
require event.id == signedEventId
require event.type is allowedBySubscriptionPolicy

if inboxAlreadyHas(subscriptionId, deliveryId):
    return 204  # acknowledged duplicate

durablyRecordEventAndInboxDedup(subscriptionId, deliveryId, event)
return 204
~~~

Đây là **pseudocode**, chưa bao gồm tất cả tình huống lỗi và transaction. Cần thiết kế cơ chế **atomic insert/unique constraint** cho inbox record và công việc xử lý, không làm `alreadyHas` rồi mới lưu theo hai bước dễ race.

### 15.2. Tại sao phải dùng raw body bytes?

Nếu receiver parse JSON rồi serialize lại trước khi tính HMAC, có thể thay:

- Thứ tự key trong object.
- Whitespace và newline.
- Cách escape Unicode.
- Định dạng số.
- Chuẩn hóa line ending.

Ngay cả khi JSON vẫn có cùng nghĩa, **dãy byte ký đã thay đổi**. Với giao thức trên, receiver tính HMAC trên **byte body chính xác nhận được**, trước khi bất kỳ middleware nào sửa payload.

### 15.3. Thời gian giúp hạn chế replay nhưng chưa đủ

Receiver có thể yêu cầu `Webhook-Timestamp` nằm trong cửa sổ ±5 phút theo đồng hồ tin cậy. Đây là **ví dụ chính sách**, không phải quy tắc bắt buộc mọi webhook.

Tuy nhiên, attacker lấy được một request có chữ ký hợp lệ **vẫn có thể phát lại trong 5 phút**. Vì vậy phải kết hợp:

- Signature verification.
- Timestamp window và đồng bộ đồng hồ.
- **Persistent deduplication** theo delivery/event identity thích hợp.
- Authorization/tenant scope phù hợp.
- Rate limits và body limits.

Một retry thật có thể đến sau vài giờ; provider cần **ký lại attempt với timestamp mới** theo hợp đồng. Không bắt receiver chấp nhận timestamp cũ quá hạn chỉ để retry hoạt động.

### 15.4. Signature không mã hóa payload

HMAC xác minh **tính toàn vẹn và người sở hữu secret ký**, nhưng **không làm body bí mật**. HTTPS/TLS vẫn cần thiết để bảo vệ dữ liệu truyền qua network.

Việc có chữ ký hợp lệ cũng không có nghĩa sự kiện mô tả một hành động đã được consumer phê duyệt; nó chỉ cho biết thông điệp đến từ sender được tin cậy theo khóa và policy đã cấu hình.

## 16. Luân chuyển signing secret không gián đoạn

Webhook secret có thể bị lộ, hết hạn hoặc phải đổi định kỳ. Không nên dùng cùng một secret cho mọi tenant và subscription nếu có thể tránh.

### 16.1. Rotation có overlap

~~~mermaid
sequenceDiagram
    participant A as Partner Admin
    participant P as Webhook Provider
    participant M as Partner Secret Manager
    participant R as Callback Receiver
    A->>P: Request signing-key rotation
    P-->>A: Key ID mới + secret qua kênh bảo vệ
    A->>M: Lưu secret mới
    M-->>R: Receiver nhận secret mới
    Note over P,R: Chấp nhận key cũ và mới trong overlap có hạn
    P->>R: Gửi event ký bằng key mới
    R-->>P: 204 ACK
    A->>P: Xác nhận migration
    P->>P: Ngừng dùng/revoke key cũ theo policy
~~~

Một chính sách ví dụ:

1. Tạo `wk_new`, chưa thu hồi `wk_old`.
2. Phân phối key mới an toàn cho receiver.
3. Cho receiver kiểm tra chữ ký dùng **cả key cũ và key mới** trong cửa sổ giới hạn.
4. Provider chuyển các attempt mới sang ký bằng `wk_new`.
5. Theo dõi tỷ lệ xác minh và ACK; kiểm tra worker/region dự phòng.
6. Thu hồi `wk_old` và dọn khỏi runtime/config theo policy.

Nếu secret cũ đã bị compromise, **không kéo dài overlap chỉ để giữ uptime**. Có thể cần revoke khẩn cấp, pause subscription và thực hiện quy trình khôi phục an toàn.

### 16.2. Đổi secret là operation khác đổi URL

**Secret rotation** có thể không cần verify lại callback URL nếu địa chỉ không đổi và chính sách cho phép; ngược lại, **đổi callback URL** thường cần chứng minh quyền kiểm soát đích mới.

Tuy nhiên, khi nghi ngờ ownership của domain thay đổi, việc chỉ rotate secret **không đủ**, vì secret mới vẫn sẽ được gửi gián tiếp qua events tới endpoint không còn tin cậy.

### 16.3. Không trả secret qua GET hoặc audit log

API quản trị có thể trả:

~~~json
{
  "subscriptionId":"whsub_81",
  "signingKeys":[
    {"keyId":"wk_2026_a","status":"retiring"},
    {"keyId":"wk_2026_b","status":"active"}
  ]
}
~~~

Không trả secret thô, không lưu trong `reason`, `description`, telemetry hoặc export. Nếu receiver làm mất secret, cần rotation/reissue theo policy thay vì một GET công khai để xem lại.

## 17. Delivery contract: acknowledgment có nghĩa gì?

Provider cần quy định HTTP response nào được coi là **đã nhận** một delivery.

Ví dụ contract đơn giản:

| Callback response | Ý nghĩa đối với provider | Hành vi điển hình |
| --- | --- | --- |
| **200/201/202/204**, hoặc các 2xx được chấp nhận | Receiver đã **acknowledge request** | Đánh dấu delivered, không retry attempt cùng delivery |
| **400/422** | Payload bị từ chối do định dạng/semantics | Có thể terminal hoặc DLQ, theo chính sách |
| **401/403** | Vấn đề xác thực, quyền hoặc cấu hình receiver | Có thể cảnh báo và disable sau ngưỡng; không giả định retry mãi |
| **404/410** | Callback path không tồn tại hoặc không còn được dùng | Có thể terminal/disable theo policy |
| **408/425/429** | Receiver chưa sẵn sàng hoặc giới hạn | Retry có giới hạn nếu contract cho phép |
| **500/502/503/504** | Lỗi tạm thời phía receiver/gateway | Retry có giới hạn |
| **3xx** | Callback đề nghị redirect | Thường **không follow**; xử lý theo failure policy |
| **Network timeout/TLS error** | Không nhận ACK hợp lệ | Retry hoặc đối soát, kết quả có thể bất định |

**Bảng là một chính sách minh họa, không phải tiêu chuẩn duy nhất.** Một provider có thể chọn coi mọi non-2xx là retryable trong thời hạn; chính sách khác dừng ở 4xx. Điều quan trọng là **công bố rõ**, đồng thời không gây retry storm hoặc gửi mãi tới endpoint không hợp lệ.

### 17.1. 2xx là ACK nhận delivery, không nhất thiết là business success

Receiver có thể trả:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"ingestionId":"ing_91"}
~~~

Điều này có thể có nghĩa receiver đã lưu công việc để xử lý sau, **không phải order đã được đồng bộ xong** trong database downstream.

Với provider, delivery có thể được đánh dấu **acknowledged**. Với subscriber, xử lý nghiệp vụ còn diễn ra trong queue/worker riêng. Không dùng cùng một trường `success` để mô tả hai mức cam kết.

### 17.2. ACK sớm nhưng phải durable theo nhu cầu

Flow khuyến nghị cho event quan trọng:

~~~mermaid
sequenceDiagram
    participant P as Webhook Provider
    participant R as Receiver
    participant Q as Durable Inbox/Queue
    participant W as Business Worker
    P->>R: Signed webhook event
    R->>R: Verify signature and basic schema
    R->>Q: Persist event + dedup atomically
    Q-->>R: Durable commit
    R-->>P: HTTP 204 ACK
    W->>Q: Read inbox event
    W->>W: Process idempotently
    W->>Q: Commit processed result
~~~

Nếu receiver trả **204 trước khi lưu bền vững**, rồi process crash, provider sẽ tin delivery đã hoàn tất và có thể **không gửi lại**. Đây là một hình thức mất dữ liệu dù HTTP response hợp lệ.

Nếu receiver **đã lưu bền vững nhưng ACK bị mất**, provider có thể retry: inbox/dedup giúp không xử lý business event lần hai.

### 17.3. Đừng chờ xử lý nghiệp vụ dài trong HTTP callback

Webhook thường có một **response timeout ngắn** để bảo vệ worker của provider. Nếu receiver giữ kết nối 30 giây để chạy báo cáo, provider có thể timeout, retry và tạo áp lực chồng lên receiver.

Nên xác minh nhanh, **persist**, trả ACK rồi làm nghiệp vụ bất đồng bộ. Ngoại lệ phải được thỏa thuận bằng timeout và tải phù hợp, không giả định provider sẽ chờ mãi.

## 18. At-least-once delivery, duplicates và ordering

Hệ thống webhook thực tế thường chọn **at-least-once delivery trong cửa sổ retry/retention được công bố**.

### 18.1. Vì sao có duplicates?

~~~text
Provider -> Receiver: POST evt_01
Receiver: persist event successfully
Receiver -> Provider: 204 ACK
Network: ACK lost
Provider: no ACK => retry evt_01
Receiver: receives evt_01 again
~~~

Provider không thể biết receiver đã commit nếu ACK không đến. Retry là hợp lý để tránh mất delivery, nhưng tạo **khả năng trùng**.

### 18.2. Delivery stable IDs

Một hợp đồng nhất quán có thể công bố:

~~~text
eventId:       evt_01   (cùng business event qua subscriptions)
subscriptionId: whsub_81
deliveryId:    whdel_91 (ổn định qua retry cùng subscription)
attemptId:     attempt_1 -> attempt_2 -> attempt_3
~~~

Receiver dedup theo **`(subscriptionId, deliveryId)`** nếu mục tiêu là xử lý một delivery một lần. Nếu cùng business event đến qua nhiều subscription và chỉ được xử lý một lần toàn nghiệp vụ, dedup theo **`(business scope, eventId)`** hoặc version thích hợp, nhưng phải xét liệu **hai subscription có chủ đích khác nhau** cần xử lý riêng không.

### 18.3. Ordering không mặc nhiên được bảo đảm

Hai sự kiện:

~~~text
evt_01: order.created (v1)
evt_02: order.paid    (v2)
~~~

có thể đến receiver theo thứ tự **evt_02 rồi evt_01** vì retry, fan-out worker hoặc network. Không suy từ `occurredAt` rằng delivery sẽ đến tuần tự.

Nếu ordering quan trọng:

- Đưa **aggregate ID và resource version/sequence** vào event.
- Consumer áp dụng cập nhật theo version, bỏ qua event cũ hoặc lưu chờ xử lý.
- Provider có thể hỗ trợ ordering per aggregate/partition, nhưng cần công bố scope và giới hạn throughput.
- Chấp nhận rằng **global total order** trên mọi tenant/resource có thể tốn kém hoặc không khả thi.

### 18.4. Inbox pattern phía receiver

~~~text
transaction:
  INSERT inbox(subscriptionId, deliveryId, eventId, payload)
  ON CONFLICT(subscriptionId, deliveryId) DO NOTHING

  if newlyInserted:
      INSERT processing_jobs(... stable id ...)
commit

return HTTP 204
~~~

Pseudocode này thể hiện **atomicity** giữa dedup record và job enqueue trong cùng storage boundary, nếu có. Nếu queue nằm ở hệ khác, cần outbox hoặc cơ chế tương đương để tránh **đã ACK nhưng không có job durable**.

**Exactly-once HTTP delivery** không phải bảo đảm phổ quát của webhook. Có thể thiết kế **hiệu ứng nghiệp vụ không trùng trong một ranh giới cụ thể** bằng stable IDs, transactions và idempotent consumers.

## 19. Retry policy, deadline và backoff

Một provider không nên gửi lại vô hạn chỉ vì receiver không trả 2xx.

### 19.1. Các thông số cần công bố

| Thuộc tính | Cần định nghĩa |
| --- | --- |
| Per-attempt timeout | Thời gian chờ kết nối và ACK |
| Maximum attempts | Số lần gửi tối đa |
| Retry window | Thời gian dài nhất sau khi delivery được tạo |
| Backoff | Cách tăng khoảng chờ, jitter |
| Retryable statuses | Những status/lỗi network được thử lại |
| Terminal statuses | Khi nào coi delivery permanently failed |
| `Retry-After` | Có tôn trọng không, trong giới hạn nào |
| Paused/disabled behavior | Delivery đang chờ sẽ được queue, ngừng hay hủy |
| DLQ/dead delivery | Đưa delivery thất bại cuối vào đâu và xem/khôi phục thế nào |

### 19.2. Lịch retry minh họa

~~~text
Attempt 1: ngay khi event được enqueue
Attempt 2: sau khoảng 30 giây + jitter
Attempt 3: sau khoảng 2 phút + jitter
Attempt 4: sau khoảng 10 phút + jitter
Attempt 5: sau khoảng 30 phút + jitter
Hết retry window: mark failed_final, notify owner
~~~

Đây là **lịch ví dụ**, không phải mặc định chuẩn. Thời gian thực tế cần theo SLA, khối lượng event, tải partner và giới hạn retention. Provider nên có **per-subscription rate limit** để một endpoint lỗi không chiếm hết capacity giao event cho tenant khác.

### 19.3. Response 429 và Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
~~~

Provider có thể tôn trọng thời gian gợi ý khi còn trong **retry window** và không vượt giới hạn vận hành. Không cho receiver yêu cầu `Retry-After` vô hạn hoặc quá lớn rồi giữ queue không giới hạn.

### 19.4. Khi không nhận response, kết quả là unknown

Nếu receiver đã persist event nhưng ACK bị mất, provider có thể thấy **timeout**. Provider không được kết luận receiver chưa xử lý; **retry cùng delivery ID** và để receiver deduplicate.

### 19.5. Retry mỗi delivery phải độc lập với subscription control

Một subscription `active` có thể có:

- 100 deliveries acknowledged.
- 3 deliveries waiting for retry.
- 1 delivery failed_final.

Không thể dùng một trường `subscription.status = "active"` để suy rằng **mọi event đã giao thành công**. Subscription state và delivery state là hai tập trạng thái khác nhau.

## 20. Quản lý backlog khi pause, resume và disable

Khi subscription không active, các event mới có thể vẫn được phát sinh.

### 20.1. Ba chính sách backlog

| Chính sách | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| **Do not enqueue while paused** | Event trong khoảng pause không được lưu cho subscription | Đơn giản nhưng có khoảng trống |
| **Enqueue and hold** | Tạo delivery nhưng không gửi đến khi resume | Cần retention/quota/backpressure |
| **Resume from event stream checkpoint** | Sau resume, đọc lại event log theo watermark | Cần nguồn event có retention và khả năng replay |

**Không có một lựa chọn đúng cho mọi API.** Nhà cung cấp phải công bố chính sách để subscriber không tưởng rằng pause/resume bảo đảm “không mất sự kiện” khi thực tế provider bỏ event trong khoảng pause.

### 20.2. Ví dụ hợp đồng hold backlog

~~~json
{
  "subscriptionId": "whsub_81",
  "status": "paused",
  "deliveryPolicy": {
    "onPause": "hold",
    "backlogRetentionHours": 72,
    "maxPendingDeliveries": 10000
  },
  "pendingDeliveries": 18
}
~~~

Các giá trị 72 giờ/10.000 deliveries chỉ để minh họa. Khi vượt quota, provider phải có chính sách rõ: **reject new subscription workload, drop oldest với cảnh báo, dead-letter hoặc yêu cầu resync** tùy mức cam kết. Không thể hứa giữ backlog vô hạn.

### 20.3. Resume sau retention window

Nếu subscription pause 7 ngày nhưng backlog chỉ giữ 3 ngày, resume không thể tự phục hồi các events đã hết retention. API có thể:

- Trả cảnh báo `BACKLOG_GAP`.
- Cung cấp mốc `oldestAvailableEventId` hoặc `earliestReplayFrom` nếu hệ thống hỗ trợ.
- Yêu cầu subscriber **reconcile bằng GET/export/change feed**.
- Cho phép replay còn trong retention rồi làm incremental sync.

Không nói “resume thành công” đồng nghĩa subscriber đã có đủ lịch sử.

## 21. Replay, redelivery và vận hành sự cố

**Retry tự động** và **manual replay** cần được phân biệt.

- **Retry tự động:** Provider thử lại cùng delivery còn trong retry policy.
- **Manual redelivery:** Admin yêu cầu gửi lại một delivery cụ thể.
- **Historical replay:** Tạo/gửi lại một phạm vi event lịch sử theo điều kiện và retention.
- **Reconciliation:** Consumer so sánh trạng thái với nguồn authoritative, không chỉ trông chờ webhook.

### 21.1. API yêu cầu redelivery

~~~http
POST /v1/webhook-deliveries/whdel_91/redeliveries HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: redeliver-whdel-91-01

{"reasonCode":"PARTNER_INCIDENT_RECOVERY"}

HTTP/1.1 202 Accepted
Location: /v1/webhook-redelivery-operations/redelop_81
Content-Type: application/json

{
  "operationId": "redelop_81",
  "deliveryId": "whdel_91",
  "state": "queued"
}
~~~

Đây là **API operation minh họa**, không phải chuẩn bắt buộc. Server cần quyền riêng cho redelivery, quota, audit, và phải định nghĩa liệu redelivery dùng **cùng delivery ID** hay tạo delivery mới có liên kết với event cũ.

### 21.2. Replay không xóa trách nhiệm dedup

Khi subscriber bấm replay vì thiếu event, những events đã được xử lý cũng có thể đến lại. Consumer phải xử lý idempotent theo event/delivery identity và resource version. Không dùng attempt ID mới để quyết định “sự kiện mới”.

### 21.3. Dead-letter và terminal failure

Sau khi hết retry:

~~~json
{
  "deliveryId": "whdel_91",
  "eventId": "evt_01",
  "subscriptionId": "whsub_81",
  "state": "failed_final",
  "attemptCount": 5,
  "lastFailureCode": "ENDPOINT_UNAVAILABLE",
  "lastAttemptAt": "2026-11-27T10:00:00Z"
}
~~~

Không cần lưu plaintext response body từ endpoint chứa PII/secret; dùng **mã lỗi và metadata được allowlist**. Nếu lưu response snippet để debug, phải giới hạn kích thước, redaction, quyền xem và retention.

Một DLQ không tự xử lý được dữ liệu. Cần **owner, runbook, cảnh báo, chính sách requeue, expiry và đối soát**.

## 22. Phân quyền tenant và quyền riêng tư trong delivery

### 22.1. Quyền quản lý subscription

Một API multi-tenant phải kiểm tra:

- Ai được **tạo** subscription.
- Ai được **sửa callback URL/event types/filter**.
- Ai được **xem signing key metadata hoặc rotate secret**.
- Ai được **pause/resume/delete**.
- Ai được **xem delivery logs/replay**.
- Ai được **xuất các payload lịch sử**.

Không mặc định một actor có quyền `webhooks:read` cũng có quyền `webhooks:manage`.

### 22.2. Tác dụng dữ liệu của event types

Một subscription `order.paid` có thể chứa order ID, payment ID và metadata. `customer.updated` có thể chạm tới dữ liệu cá nhân. Vì vậy cần **quyền đăng ký theo loại sự kiện** và chính sách field redaction.

Không nên push toàn bộ object khách hàng chỉ vì subscriber xin `customer.updated`. Có thể gửi **thin event**, áp dụng authorization khi subscriber dùng API để lấy dữ liệu chi tiết.

### 22.3. Thay đổi quyền sau khi đã đăng ký

Nếu quyền của client bị thu hồi trong lúc subscription còn active, provider phải có chính sách:

- Tạm dừng/disable subscription hoặc thu hẹp event scope.
- Không tiếp tục gửi dữ liệu nhạy cảm chỉ vì đăng ký từng được duyệt.
- Kiểm tra lại quyền khi thêm event type nhạy cảm hoặc thay filter.
- Ghi audit lý do thay đổi và lịch sử.

**Subscription active không phải quyền vĩnh viễn.**

### 22.4. Dữ liệu đã gửi không thể “thu hồi khỏi Internet”

Nếu một event nhạy cảm đã được POST tới callback cũ, đổi URL, pause hoặc delete **không xóa được bản sao bên receiver**. Cần giảm thiểu dữ liệu ngay từ thiết kế, tránh payload quá rộng và có chính sách xử lý sự cố.

## 23. Audit, quan sát vận hành và chỉ số sức khỏe

### 23.1. Những sự kiện quản trị nên ghi audit

| Action | Bằng chứng |
| --- | --- |
| Subscription created | Actor, tenant, event types, callback hostname hoặc ID, không ghi secret |
| Verification attempted/succeeded/failed | Subscription ID, result code, attempt ID |
| Callback changed | Actor, old/new endpoint reference, revision và verification state |
| Signing key rotated | Key IDs, actor, state, không ghi key material |
| Subscription paused/resumed/disabled | Lý do, actor, thời điểm |
| Subscription deleted | Actor, policy đối với pending deliveries |
| Manual replay requested | Actor, phạm vi, reason, operation ID |
| Delivery terminal failure | Delivery ID, event type, error class, attempt count |

Không log signing secret, bearer token, raw Authorization header hoặc nội dung nhạy cảm của event vào audit.

### 23.2. Metrics hữu ích

- Số subscription theo `pending_verification/active/paused/disabled`.
- Tỷ lệ verification success/failure; các URL bị policy từ chối.
- Delivery acknowledgment rate theo endpoint và loại event.
- p50/p95/p99 callback latency.
- Queue depth, oldest pending delivery age.
- Attempts per delivery và retry amplification.
- Tỷ lệ 2xx/4xx/5xx/network timeout/TLS failure.
- Số failed_final và DLQ backlog.
- Số subscriptions lâu không có successful delivery.
- Chênh lệch `event.occurredAt` đến `delivery acknowledgedAt`.

Không đưa `callbackUrl` chứa query, signing key hay order/customer IDs vào **metric labels** có thể lan rộng. Dùng subscription ID/tenant grouping theo policy và chỉ số aggregate phù hợp.

### 23.3. Health là nhiều chiều

~~~text
Subscription status: active
Callback verification: verified
Last delivery: failed
Current backlog: 400 events
Oldest backlog age: 2h
Signing key: rotation due
~~~

Chỉ hiển thị “Active” không phản ánh thực tế endpoint có đang nhận dữ liệu đều hay không. UI vận hành nên tách **trạng thái đăng ký**, **trạng thái callback** và **sức khỏe giao nhận**.

### 23.4. SLO delivery cần rõ ranh giới

Ví dụ:

> 99% sự kiện đủ điều kiện được **acknowledge bởi callback** trong vòng 60 giây kể từ khi event đã được commit vào nguồn phát, với các subscription active/healthy và trong điều kiện được công bố.

Đây là **câu SLO minh họa**, không phải cam kết chuẩn cho mọi webhook provider. SLO cần xử lý paused, receiver downtime, backlog, permanent errors và cơ sở đo thời gian. Không nhầm **webhook ACK** với **business processing xong ở receiver**.

## 24. Case study: đăng ký webhook theo dõi đơn hàng cho ERP

### 24.1. Bối cảnh

Một doanh nghiệp có:

- Commerce API phát `order.paid` và `order.cancelled`.
- ERP của đối tác cần cập nhật kho khi thanh toán hoàn tất.
- Mỗi tenant có thể tạo tối đa một số subscription theo gói.
- Callback chỉ được dùng HTTPS public với port được phép.
- Event được ký HMAC bằng secret riêng theo subscription.
- Delivery có thể lặp và không cam kết thứ tự toàn cục.
- Client có thể pause, đổi URL hoặc yêu cầu redelivery trong retention.

### 24.2. Bước 1: tạo subscription

Partner dùng credential có scope quản lý webhook:

~~~http
POST /v1/webhook-subscriptions HTTP/1.1
Host: api.commerce.example
Authorization: Bearer <redacted>
Idempotency-Key: tenant81-erp-orders-create-01
Content-Type: application/json

{
  "callbackUrl":"https://erp.partner.example/hooks/orders",
  "eventTypes":["order.paid","order.cancelled"],
  "eventSchemaVersion":"2026-11-01"
}
~~~

Response `201` chứa `whsub_81`, trạng thái `pending_verification`. Secret dùng ký được cấp qua kênh riêng đã kiểm soát, lưu trong secret manager của ERP.

### 24.3. Bước 2: xác minh callback

Provider gửi challenge đến `https://erp.partner.example/hooks/orders`; ERP trả nonce phù hợp trong giới hạn thời gian. Provider chuyển subscription thành `active`.

**Trước thời điểm active, không gửi order events nhạy cảm.** Các event phát sinh trước lúc active có được replay hay không phải theo chính sách đã công bố.

### 24.4. Bước 3: event order.paid

~~~http
POST /hooks/orders HTTP/1.1
Host: erp.partner.example
Content-Type: application/json
Webhook-Subscription-Id: whsub_81
Webhook-Event-Id: evt_1001
Webhook-Delivery-Id: whdel_1001
Webhook-Attempt-Id: attempt_1
Webhook-Key-Id: wk_2026_b
Webhook-Timestamp: 2026-11-27T09:20:05Z
Webhook-Signature: v1=<hex-hmac-redacted>

{
  "id":"evt_1001",
  "type":"order.paid",
  "schemaVersion":"2026-11-01",
  "occurredAt":"2026-11-27T09:20:00Z",
  "data":{
    "orderId":"ORD-81",
    "resourceVersion":12
  }
}
~~~

ERP:

1. Kiểm tra header, timestamp và HMAC trên raw bytes.
2. Kiểm tra subscription/key thuộc cấu hình tin cậy.
3. Persist event vào inbox với unique dedup key.
4. Trả **204 No Content**.
5. Worker sau đó cập nhật ERP theo business version/authorization.

### 24.5. Bước 4: ACK bị mất

~~~text
ERP: persisted evt_1001, returned 204
Network: response lost
Provider: marks attempt_1 as timeout
Provider: retries whdel_1001 using attempt_2
ERP: inbox already has whdel_1001
ERP: returns 204 without duplicating stock operation
~~~

**Không cập nhật tồn kho hai lần** dù provider đã gửi hai HTTP requests.

### 24.6. Bước 5: đổi URL khi nâng cấp ERP

Partner muốn chuyển sang `https://erp-v2.partner.example/hooks/orders`. Theo policy ví dụ, API:

- Chuyển subscription sang `pending_verification`.
- Ngừng gửi trong lúc xác minh.
- Verify URL mới.
- Kích hoạt lại với revision mới.
- Resume backlog còn hạn.

Nếu retention bị vượt, API phát cảnh báo **gap** và ERP phải đối soát bằng nguồn dữ liệu chính thức.

### 24.7. Bước 6: disable do lỗi bảo mật

Provider phát hiện URL chuyển sang IP nội bộ theo DNS. Sender **không gửi probe hoặc data**, ghi lỗi policy và disable. Partner không thể chỉ gửi `resume` để vượt khóa bảo mật; cần cập nhật DNS, reverify và được khôi phục theo quy tắc.

## 25. Hợp đồng API hoàn chỉnh cần quy định những gì?

### 25.1. Control plane

- Cách **create/list/get/update/delete** subscription.
- Cách phân quyền theo tenant, event type và filter.
- Giới hạn subscription/event types và quota.
- Cách xác minh URL, hết hạn challenge, retry verification.
- Trạng thái và chuyển trạng thái hợp lệ.
- Tác dụng của pause/resume/delete lên backlog và in-flight deliveries.
- Chính sách thay URL, re-verification, rotation key và phiên bản schema.
- Cơ chế ETag/If-Match hoặc chống mất cập nhật.
- Cách lấy metadata, xem delivery logs, redelivery và audit.

### 25.2. Delivery plane

- Sự kiện nào kích hoạt webhook, tại mốc nghiệp vụ nào.
- Body schema, version, timezone, encoding và kích thước tối đa.
- Định danh event/delivery/attempt và tính ổn định của mỗi ID.
- Authentication/signature format, replay window, key rotation.
- Per-attempt timeout, status được ack, retry window/backoff và DLQ.
- Ordering, duplicates và consistency expectations.
- Backlog retention, replay và giải pháp khi có gap.
- Quyền riêng tư và dữ liệu được phép gửi.

### 25.3. Mẫu chính sách dạng YAML minh họa

~~~yaml
webhook:
  subscription:
    requireAuthentication: true
    verifyCallbackBeforeActivation: true
    callbackScheme: https
    callbackRedirects: disallowed
    callbackNetworkPolicy: public-addresses-only
    states:
      - pending_verification
      - active
      - paused
      - disabled
      - deleted
    onCallbackChange: pause-and-reverify
  delivery:
    httpMethod: POST
    ackStatusClass: 2xx
    signatureVersion: v1
    signatureAlgorithm: hmac-sha256
    maxAttemptTimeoutSeconds: 5
    retries: bounded-with-backoff-and-jitter
    duplicateDeliveryPossible: true
    globalOrderingGuaranteed: false
    payloadFrozenAcrossRetries: true
  lifecycle:
    pauseBacklogPolicy: hold-until-retention
    deletePendingDeliveryPolicy: cancel
~~~

**Đây là tài liệu giả lập về policy, không phải định dạng YAML tiêu chuẩn của webhook**. Các giá trị `5 seconds` và mô hình retry phải được điều chỉnh theo hệ thống thật. Không đưa signing secret vào file contract.

### 25.4. OpenAPI rút gọn cho subscription

~~~yaml
paths:
  /v1/webhook-subscriptions:
    post:
      summary: Create a webhook subscription
      security:
        - BearerAuth: []
      responses:
        "201":
          description: Subscription created, possibly pending verification
        "400":
          description: Invalid callback URL or event configuration
        "403":
          description: Not authorized to subscribe to selected events
        "409":
          description: Subscription or idempotency conflict
        "429":
          description: Subscription or verification quota exceeded
  /v1/webhook-subscriptions/{subscriptionId}:
    get:
      summary: Get authorized subscription metadata
      responses:
        "200":
          description: Subscription metadata without signing secret
        "404":
          description: Subscription unavailable to caller
    patch:
      summary: Update subscription using a revision precondition
      responses:
        "200":
          description: Updated, may require callback re-verification
        "412":
          description: ETag precondition failed
    delete:
      summary: Delete a subscription
      responses:
        "204":
          description: Deletion accepted/completed per API contract
~~~

Đoạn này **chưa phải OpenAPI đầy đủ** vì không khai báo path parameters, request bodies, schemas hay security scheme chi tiết. Mục tiêu là cho thấy status và yêu cầu quản trị cần có trong tài liệu giao tiếp giữa provider và subscriber.

## 26. Ma trận kiểm thử subscription và callback

| Kịch bản | Kết quả cần chứng minh |
| --- | --- |
| Create subscription hợp lệ | 201/resource ID, status pending |
| Retry create cùng Idempotency-Key | Không tạo hai subscriptions cùng ý định |
| Tạo với event type không có quyền | 403 hoặc lỗi tương đương theo contract, không active |
| Tạo với filter tenant khác | Bị từ chối, không rò dữ liệu cross-tenant |
| Tạo callback HTTP không có TLS | Bị từ chối theo production policy |
| URL chứa username/password hoặc token trong query | Bị từ chối/kiểm soát theo policy |
| URL là loopback/private/link-local/metadata IP | Không có probe/delivery outbound |
| Hostname DNS đổi từ public sang private | Revalidate đích, chặn delivery |
| Callback trả 302 tới IP nội bộ | Không follow redirect |
| TLS certificate sai hostname | Không gửi payload, ghi failure an toàn |
| Callback không phản hồi challenge | Giữ pending, không gửi event nghiệp vụ |
| Callback echo challenge sai/hết hạn | Không active |
| Caller điều khiển URL nhưng không có quyền tenant | Verification không cấp authorization |
| Callback verify thành công | Active theo state machine |
| GET subscription | Không trả signing secret |
| PATCH với ETag cũ | 412, không ghi đè revision mới |
| PATCH đổi event types | Filter/queued delivery theo policy đã công bố |
| PATCH đổi callback URL | Reverify, không gửi đến URL mới trước verified |
| Pause subscription | Không gửi mới; backlog theo policy |
| Resume sau downtime dài | Gap/retention được phát hiện và xử lý |
| Disable vì lỗi dài hạn | Recovery yêu cầu quyền và điều kiện |
| Delete subscription khi delivery đang chạy | In-flight/pending theo policy, không gửi dữ liệu mới |
| Event được gửi hai lần do mất ACK | Receiver xử lý nghiệp vụ một lần |
| Event thứ tự v2 rồi v1 | Consumer không ghi đè state mới bằng state cũ |
| Attempt header bị thay nhưng signature không cập nhật | Verification thất bại |
| Raw body bị sửa một byte | HMAC không hợp lệ |
| Timestamp quá xa hiện tại | Request bị từ chối theo replay policy |
| Replay trong thời gian còn hạn | Dedup bằng stable delivery/event ID |
| Rotation secret có overlap | Key cũ/mới được chấp nhận đúng cửa sổ |
| Secret cũ bị revoke | Không còn được chấp nhận sau thời điểm hiệu lực |
| Receiver ACK trước khi persist và crash | Test phát hiện rủi ro mất event |
| Receiver persist rồi ACK bị mất | Provider retry, receiver dedup |
| Callback 429 và Retry-After | Retry trong deadline/window và quota |
| Callback luôn trả 503 | Backoff, max attempts, DLQ, alert |
| Manual redelivery | Kiểm tra quyền và giữ business dedup |
| Delivery failure log chứa response nhạy cảm | Không lộ secret/PII trong audit |
| Nhiều subscription cùng một event | Các delivery độc lập, không lẫn tenant |
| Event payload version cũ đang retry | Schema/payload ổn định theo contract |
| Provider restart trước khi gửi | Outbox/queue không mất event đã được cam kết |

### 26.1. Kiểm thử an toàn DNS rebinding

Trong **môi trường test cô lập**, cấu hình DNS giả lập:

~~~text
First resolve:  webhook.test.example -> approved public test IP
Later resolve:  webhook.test.example -> blocked private test IP
~~~

Kỳ vọng: sender không tạo kết nối tới private address dù subscription trước đó đã được verify. Không thử quét hoặc gọi các địa chỉ metadata thật của hạ tầng production.

### 26.2. Kiểm thử lost ACK và dedup

~~~text
given subscription whsub_81 is active
and event evt_01 creates delivery whdel_91

when receiver durably commits whdel_91
and its HTTP 204 response is dropped
and provider retries whdel_91 with a new attempt ID

then:
    receiver validates both signatures
    receiver stores one logical inbox/dedup record
    receiver executes the business effect once
    provider eventually observes a valid 2xx ACK
~~~

Đây là **pseudocode test nghiệm thu**. Không khẳng định exactly-once transport; bài test chứng minh **idempotent effect** trong phạm vi có kiểm soát.

### 26.3. Kiểm thử đổi URL khi còn delivery cũ

1. Tạo active subscription tới callback A.
2. Bắt đầu một delivery A đang in-flight.
3. PATCH callback sang B với policy pause-until-verified.
4. Thử tạo event mới và quan sát queue.
5. Chứng minh không có payload nghiệp vụ mới gửi tới B trước verification.
6. Xác minh B rồi resume.
7. Kiểm tra deliveries cũ và mới tuân theo chính sách revision/cancel được tài liệu hóa.

Mục tiêu là phát hiện **rò rỉ ở ranh giới thay đổi đích**, không chỉ kiểm tra response 200 của PATCH.

## 27. Sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Lưu callback URL rồi gửi ngay | Rò dữ liệu, SSRF, gửi nhầm đích | Verify + authorization trước khi active |
| Tin URL vì có HTTPS | Không chặn tenant sai hoặc host nội bộ | Authz, network checks, TLS verification |
| Chỉ kiểm tra DNS lúc đăng ký | DNS rebinding sau verification | Revalidate đích khi deliver + egress firewall |
| HTTP client tự follow 3xx | Redirect tới vùng mạng khác | Không follow hoặc revalidate toàn bộ |
| Dùng URL bí mật làm authentication | URL bị lộ sẽ giả mạo webhook | HMAC/asymmetric signature/mTLS phù hợp |
| Ký JSON sau khi parse/serialize lại | Sai chữ ký dù cùng nghĩa JSON | Ký raw bytes với canonical metadata |
| Ký body nhưng không ký metadata quan trọng | Header ID có thể bị sửa | Ràng buộc subscription/event/delivery IDs trong signature |
| Chỉ kiểm tra timestamp, không dedup | Replay trong cửa sổ hợp lệ | Signature + timestamp + persistent dedup |
| Dùng attempt ID để dedup nghiệp vụ | Mỗi retry thành một event mới | Stable event/delivery identity |
| ACK trước khi lưu durable | Crash làm mất event không được retry | Persist inbox trước 2xx |
| Xử lý nghiệp vụ 30 giây trong callback | Timeout và retry storm | Queue rồi ACK nhanh |
| Coi mọi 2xx là business completed | Sai nghĩa kết quả downstream | Tách delivery ACK với business outcome |
| Hứa “exactly once delivery” mà không có cơ chế | Lỗi khi mất ACK | At-least-once + idempotent receiver |
| Tin delivery luôn đúng thứ tự | Cập nhật state cũ đè state mới | Resource version/sequence |
| Không giới hạn retry/backlog | Quá tải và chi phí vô hạn | Retry window, caps, DLQ, alerts |
| Pause rồi resume nhưng bỏ qua gap | Subscriber thiếu sự kiện mà không biết | Retention contract + reconciliation |
| Thay callback URL mà không reverify | Gửi dữ liệu tới đích không được kiểm soát | Pending verification trước active |
| Đổi signing secret rồi xóa key cũ tức thì | Receiver cũ lỗi xác minh | Rotation overlap có giới hạn |
| Khi bị compromise vẫn giữ key cũ lâu | Kéo dài cửa sổ tấn công | Revoke/disable khẩn cấp theo policy |
| Chỉ kiểm tra quyền lúc tạo subscription | Tiếp tục push sau khi quyền bị thu hồi | Revalidate rights/policy khi cần |
| GET metadata trả lại signing secret | Rủi ro lộ qua API/log/UI | One-time secret distribution, metadata-only GET |
| Chỉ hiển thị status active | Che giấu backlog và delivery failures | Tách lifecycle state với delivery health |
| Manual replay không có quyền và audit | Lạm dụng hệ thống phát event | RBAC, quota, case/reason, audit |

## 28. Bài tập tình huống và hướng giải

### Bài 1 — Cùng event, nhiều subscription

Một `order.paid` được gửi cho hai subscription A và B. A timeout hai lần và thành công lần ba; B thành công lần đầu. Có mấy event, deliveries và attempts?

**Gợi ý:** **Một event**, **hai deliveries**, **bốn attempts** (A có 3, B có 1), nếu định nghĩa ID theo mô hình bài học.

### Bài 2 — URL mới chưa được verified

Tenant đã có subscription active tới URL A. Người quản trị PATCH sang URL B, nhưng B chưa echo challenge. Có được gửi order events ngay tới B không?

**Gợi ý:** Không. Theo policy ví dụ, subscription `pending_verification` và delivery tạm dừng. Nếu giữ A active trong lúc staging B, phải có quy tắc rõ và không làm vậy khi A bị compromise.

### Bài 3 — DNS rebinding

Hostname đã verify bằng public IP, sau đó DNS trả private IP khi delivery chạy. Có thể tin kết quả kiểm tra lúc tạo không?

**Gợi ý:** Không. Re-resolve/validate đích thực tế trên mỗi attempt và dùng egress firewall chặn private/internal addresses.

### Bài 4 — Redirect tới metadata service

Callback công khai trả 302 sang IP link-local. Sender HTTP library có bật auto-follow. Nguy cơ?

**Gợi ý:** SSRF và truy cập dịch vụ nội bộ. Tắt follow redirects hoặc áp dụng validation và network isolation nghiêm ngặt; đơn giản nhất là coi 3xx là non-ACK.

### Bài 5 — HMAC sai dù JSON giống

Provider ký raw bytes nhưng receiver parse rồi serialize JSON trước khi verify. Có thể bị sai không?

**Gợi ý:** Có. Whitespace, ordering và encoding làm byte khác. Xác minh signature trên raw bytes nhận được trước khi parse.

### Bài 6 — ACK mất trên đường mạng

Receiver persist event và trả 204 nhưng response bị mất. Provider retry; phải làm gì để không xử lý hai lần?

**Gợi ý:** Provider giữ stable delivery ID, receiver dùng durable inbox và unique dedup trước khi ACK.

### Bài 7 — 2xx nhưng chưa xử lý xong

Receiver trả 202 sau khi enqueue event, worker xử lý 20 phút sau. Provider có thể coi nghiệp vụ receiver đã hoàn tất không?

**Gợi ý:** Không. 202/2xx thường là ACK receipt theo delivery contract, không phải kết quả nghiệp vụ downstream.

### Bài 8 — Event đến sai thứ tự

`order.paid` version 12 tới trước `order.created` version 11. Consumer nên làm gì?

**Gợi ý:** Dùng resource version/sequence và policy xử lý out-of-order; không dùng event cũ để ghi đè state mới.

### Bài 9 — Pause 5 ngày, retention 3 ngày

Subscriber resume sau 5 ngày. Có bảo đảm nhận đủ events trong lúc pause không?

**Gợi ý:** Không nếu backlog hết hạn. Cần cảnh báo gap, reconcile bằng GET/export/change feed và công bố retention.

### Bài 10 — Tenant kiểm soát callback nhưng không có scope

Client của tenant A vượt verification challenge của URL do họ sở hữu, rồi yêu cầu `customer.updated` cho tenant B. Có nên active không?

**Gợi ý:** Không. URL control không thay authorization; phải chặn theo tenant và event rights.

### Bài 11 — Signing secret bị lộ

Một signing secret xuất hiện trong CI log. Có nên giữ key cũ thêm một tháng để receiver nâng cấp dễ dàng?

**Gợi ý:** Không nên mặc định. Xử lý như compromise: revoke/disable theo rủi ro, cấp secret mới, sửa nguồn lộ và kiểm tra các sự kiện giả mạo có thể đã được gửi.

### Bài 12 — Manual redelivery

Admin bấm replay delivery đã ACK thành công. Consumer nhận lại event. Làm sao không cập nhật tồn kho hai lần?

**Gợi ý:** Dedup theo stable event/delivery ID hoặc business id/version tùy mục đích, không theo attempt ID mới.

### Bài 13 — Callback trả 429

Receiver trả `429 Retry-After: 120` nhưng retry window chỉ còn 30 giây. Provider phải chờ 120 giây vô hạn không?

**Gợi ý:** Không. Tuân theo retry window và giới hạn policy; đánh dấu appropriate terminal/dead-letter khi hết thời hạn.

### Bài 14 — Subscription status active nhưng backlog 50.000

UI chỉ hiện “Active” màu xanh. Điều đó có phản ánh delivery health không?

**Gợi ý:** Không. Cần tách control-plane state khỏi queue age, ACK rate, retry count, DLQ và signing key state.

### Bài 15 — Xóa subscription đang có in-flight requests

Owner gửi DELETE. Có thể khẳng định từ thời điểm nhận 204 rằng mọi HTTP attempt trước đó chưa thể tới callback không?

**Gợi ý:** Không. In-flight bytes có thể đã được gửi. Hợp đồng phải xác định cách cancel, cleanup và retention, không hứa xóa dữ liệu đã truyền.

### Bài 16 — Schema version thay giữa lúc retry

Một delivery phát sinh khi schema version v1. Provider deploy v2 trước attempt 3. Có nên đổi body của attempt 3 sang v2 mà vẫn dùng delivery ID cũ không?

**Gợi ý:** Không nếu contract cam kết payload frozen across retries. Giữ representation phù hợp với version khi tạo delivery, hoặc có cơ chế migrate/replay được công bố.

## 29. Checklist triển khai webhook subscription an toàn

- [ ] Đã tách **event, subscription, delivery và attempt** với định danh ổn định rõ.
- [ ] Event type, thời điểm phát và payload schema được định nghĩa theo nghiệp vụ.
- [ ] Có **event schema version** và chính sách tương thích/deprecation.
- [ ] Subscription có owner, tenant, callback URL, event types, filter, status và revision.
- [ ] Control API kiểm tra **authentication, authorization, object-level và tenant scope** cho mọi thao tác.
- [ ] Create dùng **Idempotency-Key** hoặc cơ chế chống tạo subscription trùng khi retry.
- [ ] Subscription mới ở trạng thái **pending_verification** cho tới khi hoàn tất kiểm soát URL.
- [ ] Verification challenge không mang dữ liệu nghiệp vụ và có nonce/TTL/giới hạn.
- [ ] Callback URL được validate về **HTTPS, hostname, port, userinfo, redirect, IP/network**.
- [ ] Có bảo vệ **SSRF/DNS rebinding** tại thời điểm kết nối và **egress isolation**.
- [ ] Không gửi payload nghiệp vụ tới callback mới trước khi verified.
- [ ] Đổi callback URL yêu cầu re-verification, có chính sách rõ cho URL cũ và in-flight deliveries.
- [ ] State machine mô tả **active/paused/disabled/deleted**, transition và quyền recovery.
- [ ] Pause/resume/delete có chính sách **backlog, pending, retry window và retention**.
- [ ] Signatures được xác minh trên **raw body bytes và metadata quan trọng**.
- [ ] Có **timestamp/replay window + persistent dedup**, không chỉ chữ ký.
- [ ] Signing secret/key được lưu qua cơ chế bảo vệ, **không trả lại trong GET hoặc audit**.
- [ ] Rotation có overlap có hạn; compromise có **revoke/disable khẩn cấp**.
- [ ] Hợp đồng ACK mô tả **2xx vs non-2xx, 3xx, timeout, Retry-After**.
- [ ] Receiver **persist event/dedup trước 2xx**, rồi xử lý bất đồng bộ.
- [ ] Delivery được thiết kế **at-least-once**, consumer không giả định exactly-once transport.
- [ ] Resource version/sequence được dùng nếu business state phụ thuộc ordering.
- [ ] Retry có **per-attempt timeout, max attempts, backoff/jitter và DLQ**.
- [ ] Có API/operation cho **redelivery/replay** với quyền, quota và audit.
- [ ] Event payload giảm thiểu PII; data access không tự mở rộng khi subscription còn active.
- [ ] Có phân quyền riêng cho xem delivery logs, export và thay URL/secret.
- [ ] Có metrics về **ACK rate, p95/p99 latency, backlog age, failed_final, DLQ, verification failures**.
- [ ] Đã kiểm thử lost ACK, duplicate, out-of-order, crash, callback change, DNS rebinding và secret rotation.
- [ ] Tài liệu API nói rõ **trạng thái đăng ký khác trạng thái delivery**, cùng giới hạn consistency và khả năng khôi phục.

---

**Ghi nhớ:** Webhook subscription là **một tài nguyên có danh tính, quyền và vòng đời**, không chỉ là một callback URL. Nhà cung cấp phải xác minh URL và kiểm soát đích mạng trước khi gửi dữ liệu, chặn SSRF/redirect nguy hiểm, chỉ cho subscriber nhận những event thuộc phạm vi được ủy quyền và có quy trình **tạo → xác minh → kích hoạt → tạm dừng/khôi phục → đổi URL/secret → vô hiệu hóa/xóa**. Delivery cần **chữ ký kiểm chứng, ACK nhanh sau khi lưu bền vững, retry có giới hạn, định danh sự kiện ổn định, deduplication và phương án replay/đối soát**. Quan trọng nhất, **một HTTP 2xx chỉ là bằng chứng callback đã xác nhận nhận delivery theo hợp đồng, không phải bằng chứng toàn bộ nghiệp vụ downstream đã hoàn thành**. Thiết kế đúng từng ranh giới này mới giúp webhook trở thành kênh tích hợp có thể vận hành an toàn, đáng tin và tương thích lâu dài.
