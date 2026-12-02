# Thiết kế webhook có xác minh nguồn gửi và phục hồi thông báo bị bỏ lỡ

Một nhà cung cấp Orders API phát sự kiện `order.confirmed` tới hệ thống ERP của đối tác. Trong một lần thử nghiệm, đối tác nhận HTTP `POST`, trả `200 OK` và cập nhật đơn hàng thành công. Nhóm triển khai cho rằng webhook đã hoàn tất. Nhưng trong vận hành thật, callback có thể bị gửi lại, mất kết nối, tới sai thứ tự, không tới trong nhiều giờ, hoặc đến từ kẻ giả mạo biết URL. Nếu receiver chỉ dựa vào việc “có một request HTTP đến” để thay đổi trạng thái, dữ liệu ERP có thể bị sai, giao dịch bị lặp hoặc một tenant nhìn thấy dữ liệu của tenant khác.

Một webhook đáng tin cần giải quyết **hai bài toán độc lập nhưng liên kết chặt chẽ**:

1. **Xác minh nguồn gửi và tính toàn vẹn:** bên nhận có đủ căn cứ để biết request đến từ thực thể sở hữu khóa ký hợp lệ, không bị sửa nội dung và không phải một replay trái phép hay không?
2. **Phục hồi thông báo bị bỏ lỡ:** nếu receiver không nhận, không lưu, không xử lý hoặc bỏ qua một số event, có thể nhận biết khoảng trống và **đồng bộ lại theo nguồn dữ liệu có thẩm quyền** như thế nào?

Bài học **“Thiết kế webhook có xác minh nguồn gửi và phục hồi thông báo bị bỏ lỡ”** thuộc chương **Tình huống tổng hợp và rà soát hợp đồng API**, trong module `INTEGRATION_API_FUNDAMENTALS`. Module xây nền tảng thiết kế API như hợp đồng giao tiếp giữa các hệ thống, từ HTTP, request–response, dữ liệu và lỗi đến phiên bản, bảo mật, độ tin cậy, hiệu năng và nhu cầu tích hợp. Vì vậy đây là một **case study thiết kế và review hợp đồng trọn vẹn**, không chỉ là hướng dẫn viết một route nhận callback.

Chúng ta sẽ xây dựng một kịch bản giả định: **Orders Provider** có nhiều tenant; **Partner ERP** đăng ký webhook cho một tenant, nhận `order.created`, `order.confirmed` và `order.cancelled`, lưu vào durable inbox, rồi cập nhật trạng thái của ERP. Provider có event log, delivery workers, retry policy, API đọc lại trạng thái và cơ chế khôi phục. Các URL, tên header, thời hạn và định danh là **ví dụ thiết kế**, không phải tiêu chuẩn bắt buộc hay endpoint có thật.

Sau bài học, bạn có thể:

- Thiết kế hợp đồng delivery rõ ràng, phân biệt event, attempt, acknowledgment và business effect.
- Xác minh HMAC trên **raw request body** với timestamp, key ID và so sánh constant-time; hiểu giới hạn của chữ ký.
- Quy hoạch khóa bí mật, rotation, replay window, tenant isolation và callback URL an toàn.
- Sử dụng outbox, retry có giới hạn, durable inbox, idempotency, version guard và dead-letter handling.
- Thiết kế event history, replay/catch-up và **snapshot + delta reconciliation** khi thông báo bị bỏ lỡ lâu.
- Phân biệt HTTP `2xx` với kết quả xử lý nghiệp vụ và kiểm tra đúng sự nhất quán cuối cùng.
- Đánh giá lỗi, bảo mật, khả năng tương thích, kiểm thử và vận hành qua một checklist thống nhất.

## 1. Webhook là lời thông báo, không phải transaction xuyên hai hệ thống

Một webhook thường là request HTTP được **provider chủ động gửi** khi có sự kiện. Receiver cung cấp callback URL:

~~~text
Provider event xảy ra
  → Ghi sự kiện/outbox
  → Delivery worker gửi POST tới callback
  → Receiver xác minh và ghi inbox
  → Receiver trả HTTP acknowledgment
  → Worker của receiver cập nhật nghiệp vụ
~~~

Không nên ngầm hiểu các bước trên nằm trong cùng một transaction. Orders DB có thể đã commit trước khi callback được gửi. Receiver có thể đã commit inbox nhưng response `204` bị mất. Worker ERP có thể thất bại sau khi provider đã nhận acknowledgment.

**HTTP request thành công không đồng nghĩa business state của hai bên đã đồng bộ.** Đó là nền tảng của thiết kế webhook.

## 2. Kiến trúc tham chiếu có ranh giới rõ

~~~mermaid
flowchart LR
    C["Orders Command API"] --> D[("Orders DB")]
    C --> O[("Transactional Outbox")]
    O --> P["Delivery Publisher"]
    P --> L[("Event / Delivery Store")]
    L --> W["Webhook Delivery Worker"]
    W --> R["Partner HTTPS Receiver"]
    R --> V["Signature + Schema Gate"]
    V --> I[("Durable Inbox")]
    I --> B["ERP Worker"]
    B --> E[("ERP State")]
    E --> A["Reconciliation Job"]
    S["Orders State / History API"] --> A
    A --> E
~~~

Có ba ranh giới cần xác minh riêng:

| Ranh giới | Đơn vị cam kết | Cách chứng minh |
| --- | --- | --- |
| Orders → outbox | Sự kiện gắn với thay đổi nguồn | Transaction/invariant test |
| Delivery → receiver | Đã giao và **được nhận bền vững** | Signed HTTP, inbox commit, attempt log |
| Receiver inbox → ERP | Event đã áp vào trạng thái nghiệp vụ | Worker result, version, reconciliation |

Nếu provider chỉ có webhook retries mà không có history/state API, mất kết nối dài ngày có thể khiến ERP không có cách biết mình đã bỏ sót bao nhiêu event. Nếu receiver chỉ đọc body mà không kiểm tra chữ ký, callback URL trở thành một kênh thao tác giả mạo.

## 3. Xác định mục tiêu nghiệp vụ trước khi chọn kỹ thuật

Một yêu cầu “ERP luôn đồng bộ trạng thái đơn hàng” vẫn quá mơ hồ. Cần hỏi:

1. ERP cần biết **mọi chuyển đổi trạng thái** hay chỉ cần trạng thái cuối gần hiện tại?
2. Đối tác có cần chứng minh audit trail của mỗi event không?
3. Mức chậm cho phép giữa Orders và ERP là bao nhiêu?
4. Có nghiệp vụ nhạy cảm như hoàn tiền, xuất hóa đơn, release inventory không?
5. Khi một event đến hai lần, side effect nào **không được lặp**?
6. Nếu đã missed 7 ngày, nguồn còn giữ event history không?
7. Có thể đọc **snapshot có thẩm quyền** thay vì replay mọi event không?
8. Event có thứ tự toàn tenant, theo order, hay chỉ theo partition?
9. Hai tenant có thể sử dụng cùng callback host không, và quyền được tách như thế nào?
10. Khi webhook ngừng hoạt động, ai được cảnh báo và có đường khôi phục nào?

Ví dụ nếu ERP chỉ cần `order.status` cuối cùng, API tra cứu order + change feed có thể quan trọng hơn replay từng notification. Nhưng nếu ERP cần phát sinh **một chứng từ cho từng payment capture**, phải giữ identity và idempotency của từng business event; snapshot cuối không chứa đủ lịch sử chứng từ.

## 4. Phân biệt sự kiện nghiệp vụ, lần giao và yêu cầu gửi lại

Một event có thể được giao nhiều lần:

~~~text
Business event:
  eventId = evt_717
  orderId = ord_517
  resourceVersion = 12
  eventType = order.confirmed

Delivery attempt #1:
  deliveryId = dlv_501
  result = network_timeout

Delivery attempt #2:
  deliveryId = dlv_502
  result = 204 No Content

Manual replay attempt:
  deliveryId = dlv_611
  eventId = evt_717
  result = 204 No Content
~~~

| Định danh | Ý nghĩa | Có thay đổi khi retry/replay? |
| --- | --- | --- |
| `eventId` | Danh tính của một **sự kiện nghiệp vụ** | Thường **giữ nguyên** |
| `deliveryId` | Danh tính của một lần gửi HTTP | **Mới** cho mỗi attempt |
| `subscriptionId` | Kênh/cấu hình nhận của đối tác | Giữ theo subscription |
| `resourceId` | Tài nguyên được nhắc đến | Không đổi vì giao lại event |
| `resourceVersion` | Mốc trạng thái nguồn được event nói tới | Giữ theo event |
| `occurredAt` | Lúc sự kiện nghiệp vụ xảy ra | Giữ theo event |
| `sentAt` / signature timestamp | Lúc tạo một lần gửi | Có thể đổi mỗi attempt |

**Dedup business effects phải dựa trên identity phù hợp của event hoặc operation**, không dựa trên delivery attempt ID. Nếu dùng `deliveryId` để chống ghi trùng, một lần gửi lại sẽ có ID mới và lại kích hoạt nghiệp vụ.

## 5. Thiết kế envelope sự kiện đủ để khôi phục

Ví dụ payload:

~~~json
{
  "eventId": "evt_717",
  "eventType": "order.confirmed",
  "eventVersion": "1",
  "subscriptionId": "sub_org_a_orders",
  "tenantId": "org_a",
  "resource": {
    "type": "order",
    "id": "ord_517",
    "version": 12
  },
  "occurredAt": "2026-11-27T09:01:59Z",
  "data": {
    "status": "confirmed"
  }
}
~~~

Những thành phần quan trọng:

- `eventId` để dedup/replay và tra cứu delivery.
- `eventType` cho dispatch và chính sách subscription.
- `eventVersion` để giải mã payload qua các thay đổi hợp đồng.
- `tenantId` / `subscriptionId` để ràng buộc phạm vi, **sau xác minh**, không phải bằng chứng quyền tự thân.
- `resource.id` và `resource.version` để đối soát, xử lý out-of-order.
- `occurredAt` là thời điểm sự kiện, **không phải** timestamp của lần gửi HTTP.
- `data` là thông tin tối thiểu theo nhu cầu; có thể mang full snapshot, delta hoặc chỉ reference.

Không có một envelope phổ quát bắt buộc cho mọi webhook. Contract phải giải thích **trường nào ổn định**, field nào optional, event ID unique trong phạm vi nào và version nào được hỗ trợ.

## 6. Chọn reference event, delta event hay snapshot event?

Có ba kiểu phổ biến:

| Kiểu | Ví dụ | Điểm mạnh | Rủi ro |
| --- | --- | --- | --- |
| **Reference-only** | `{eventId, orderId, version}` | Ít PII, payload nhỏ; receiver GET nguồn | Cần API readback; nguồn có thể đổi trước khi GET |
| **Delta** | `{changedFields:{status:"confirmed"}}` | Tiết kiệm bandwidth, thể hiện chuyển đổi | Cần xử lý thứ tự/gap; không thể bắt đầu khi mất state |
| **Snapshot** | `{order:{id,status,...},version}` | Có đủ data tại event version | Payload lớn, PII, có thể stale |
| **Hybrid** | Reference + vài field quan trọng | Cân bằng nhu cầu nhanh và đối soát | Cần ràng buộc phiên bản/nguồn |

Không phải webhook nào cũng nên chứa object đầy đủ. Với thanh toán, việc đưa số tài khoản, địa chỉ hoặc token vào event chỉ để “receiver tiện dùng” có thể vi phạm data minimization.

### Receiver không được suy từ event mà nó không có quyền hiểu

Một sự kiện `order.updated` chỉ nói “đã cập nhật” không tự khẳng định `status=confirmed`. Khi thiếu dữ liệu, receiver phải tra cứu authoritative API hoặc đưa vào hàng chờ chứ không tự đoán trạng thái.

## 7. Threat model: nguồn gửi giả, body bị sửa và replay

Những mối đe dọa cơ bản:

- Kẻ biết callback URL gửi `POST` giả `order.paid`.
- Request thật bị thay body trên đường đi hoặc bởi một proxy không tin cậy.
- Một payload từng hợp lệ được gửi lại để tạo side effect trùng.
- Khóa ký lộ từ log, source control hoặc cấu hình.
- Đối tác A dùng credential/subscription của B, lộ event chéo tenant.
- Một callback URL được đăng ký tới private network, tạo SSRF từ sender.
- Webhook có body rất lớn khiến receiver cạn RAM hoặc CPU.
- Handler trả `2xx` trước khi ghi inbox rồi crash, làm event biến mất.
- Schema version lạ bị hiểu như một trạng thái cho phép thanh toán/hoàn tiền.

**TLS là cần thiết cho bảo mật kênh**, nhưng URL HTTPS riêng không chứng minh request đến từ provider thật. Một kẻ ngoài vẫn có thể gọi callback HTTPS nếu biết URL. Phải xác thực thông điệp hoặc kênh theo một hợp đồng rõ.

## 8. Xác minh chữ ký: nên ký chính xác những byte nào?

Ví dụ chính sách HMAC-SHA256:

~~~text
signed_input =
  ASCII(timestamp) + "." +
  ASCII(deliveryId) + "." +
  raw_request_body_bytes

signature = HMAC_SHA256(subscription_secret, signed_input)
header = X-Webhook-Signature: v1=<hex_digest>
~~~

Header minh họa:

~~~http
POST /callbacks/orders HTTP/1.1
Host: partner-test.example.com
Content-Type: application/json
X-Webhook-Key-Id: key_2026_q4
X-Webhook-Timestamp: 1795780000
X-Webhook-Delivery-Id: dlv_501
X-Webhook-Signature: v1=<hex_hmac_sha256>

{"eventId":"evt_717","eventType":"order.confirmed","tenantId":"org_a"}
~~~

**Tất cả tên header và quy tắc ký ở đây là hợp đồng mẫu**, không phải chuẩn webhook chung. Mục đích thêm delivery ID vào chuỗi ký là bảo vệ cả danh tính attempt truyền qua header; timestamp bị thay sẽ làm chữ ký không hợp lệ. `X-Webhook-Key-Id` là selector để tìm khóa được cấp cho **subscription đã biết** — không được chọn khóa tùy tiện trên toàn hệ thống chỉ vì client gửi ID.

### Vì sao ký raw bytes thay vì parse rồi serialize JSON?

Hai JSON cùng ý nghĩa có thể có byte khác nhau:

~~~json
{"a":1,"b":2}
~~~

~~~json
{ "b": 2, "a": 1 }
~~~

Khoảng trắng, thứ tự key, escaped Unicode, newline và số dạng `1`/`1.0` có thể thay đổi. Nếu provider ký payload gốc nhưng receiver parse/serialize rồi xác minh, chữ ký sẽ fail dù dữ liệu “trông giống”. **Xác minh trước khi biến đổi body**, trên raw bytes đúng theo hợp đồng.

## 9. Luồng xác minh trên receiver trước khi xử lý nghiệp vụ

~~~mermaid
flowchart TD
    A["Nhận HTTP POST"] --> B{"HTTPS, path và giới hạn kích thước hợp lệ?"}
    B -->|"Không"| X["Từ chối sớm"]
    B -->|"Có"| C["Lấy raw body + signed headers"]
    C --> D{"Subscription và key ID được cấu hình?"}
    D -->|"Không"| X
    D -->|"Có"| E{"Timestamp trong replay window?"}
    E -->|"Không"| X
    E -->|"Có"| F["Tính HMAC trên raw bytes"]
    F --> G{"Constant-time compare đúng?"}
    G -->|"Không"| X
    G -->|"Có"| H["Parse JSON + schema/version"]
    H --> I{"Tenant và event type được phép?"}
    I -->|"Không"| X
    I -->|"Có"| J["Atomic insert durable inbox"]
    J --> K{"Đã commit?"}
    K -->|"Không"| Y["Trả lỗi tạm thời, không ack"]
    K -->|"Có"| L["2xx ack + xử lý async"]
~~~

Thứ tự trên là **một phương án an toàn minh họa**. Cần giới hạn input trước khi xử lý mật mã tốn tài nguyên. Sau xác minh mật mã vẫn phải kiểm tra **authorization/tenant/schema**; chữ ký chứng minh sở hữu khóa, không tự chứng minh mọi thao tác có quyền với mọi resource.

### Một chữ ký đúng nhưng business event sai vẫn phải bị từ chối/đưa vào xử lý lỗi

Ví dụ sender hợp lệ gửi `eventType` không nằm trong subscription, event version không hỗ trợ, hoặc resource thuộc tenant khác. Phải có chính sách rõ, không silently dùng event ấy để cập nhật sai trạng thái.

## 10. Replay window và clock skew không thay thế idempotency

Timestamp trong chữ ký giúp ngăn kẻ dùng payload cũ từ nhiều ngày trước. Receiver có thể dùng một tolerance minh họa là **5 phút**:

~~~text
abs(receiver_now - signed_timestamp) <= allowed_skew
~~~

Nhưng nếu payload được gửi lại **trong 5 phút**, timestamp vẫn hợp lệ. Vì vậy còn cần:

- Replay/attempt ID tracking nếu phải chặn cùng HTTP delivery lặp trong cửa sổ.
- **Event-level dedup** để không áp cùng business event lần hai.
- **Resource version guard** để không cho event cũ làm state quay ngược.
- Unique constraints/transaction để business side effects không nhân đôi.
- Alert nếu một request đã dùng lại bất thường.

### Thời gian sự kiện khác thời gian gửi

Một event `occurredAt` cách đây một tuần vẫn có thể được provider **gửi lại hợp lệ hôm nay**. Nếu provider tạo delivery timestamp/chữ ký **mới** cho mỗi replay, receiver không nên từ chối chỉ vì `occurredAt` cũ. Hãy xác minh `X-Webhook-Timestamp` theo window và xử lý `occurredAt` theo semantics nghiệp vụ/retention riêng.

### Không nới timestamp vô hạn để hỗ trợ replay

Giải pháp đúng là **ký lại attempt khi replay**, không tăng cửa sổ chống replay lên 30 ngày. Cửa sổ dài khiến các payload/credentials bị lộ có thể bị sử dụng lại lâu hơn.
## 11. Ví dụ xác minh HMAC-SHA256 trên raw body

Python minh họa một verifier **thuần**, nhận raw bytes, headers đã được framework chuẩn hóa an toàn và secret **đã được chọn đúng subscription/key ID**:

~~~python
import hashlib
import hmac
import re
from typing import Mapping

def verify_delivery(
    raw_body: bytes,
    headers: Mapping[str, str],
    subscription_secret: bytes,
    now_unix_seconds: int,
    allowed_skew_seconds: int = 300,
) -> bool:
    timestamp = headers.get("X-Webhook-Timestamp", "")
    delivery_id = headers.get("X-Webhook-Delivery-Id", "")
    signature = headers.get("X-Webhook-Signature", "")

    if not re.fullmatch(r"[0-9]{10,12}", timestamp):
        return False
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", delivery_id):
        return False
    if not re.fullmatch(r"v1=[0-9a-f]{64}", signature):
        return False

    sent_at = int(timestamp)
    if abs(now_unix_seconds - sent_at) > allowed_skew_seconds:
        return False

    signed_input = (
        timestamp.encode("ascii")
        + b"."
        + delivery_id.encode("ascii")
        + b"."
        + raw_body
    )
    expected_digest = hmac.new(
        subscription_secret, signed_input, hashlib.sha256
    ).hexdigest()
    supplied_digest = signature.removeprefix("v1=")
    return hmac.compare_digest(expected_digest, supplied_digest)
~~~

Mã này là **skeleton giáo dục**, không phải SDK production hoàn chỉnh. Nó cố ý tách việc tìm secret ra khỏi hàm để không vô tình nhận một `keyId` bất kỳ rồi chọn khóa thuộc đối tác khác. Trong triển khai thực cần thêm:

- Đọc raw body **trước** khi JSON parsing, gzip/body transformation hoặc charset conversion không nằm trong hợp đồng ký.
- Quy tắc xử lý duplicate headers và canonicalization của proxy/framework; không ghép giá trị mâu thuẫn tùy ý.
- Khóa theo `subscriptionId`/`keyId` đã cấu hình tin cậy, giới hạn rotation window và access.
- Giới hạn kích thước body, số header, tốc độ callback và nguồn lỗi.
- Bảo đảm `now_unix_seconds` lấy từ clock đủ chính xác; độ lệch chấp nhận hữu hạn.
- Xác minh event schema, tenant, event type, resource scope **sau khi** chữ ký đúng.
- Chống replay/dedup trong durable store, không chỉ kiểm tra thời gian.
- Test vector do **hai bên** cung cấp để tránh mismatch ký body/format.
- Ở Python cũ hơn, `str.removeprefix` có thể không có; cần chỉnh mã theo runtime.

Không so chuỗi hash bằng toán tử `==` nếu thư viện có hàm so sánh constant-time phù hợp. HMAC-SHA256 là mật mã xác thực đối xứng; độ tin cậy còn phụ thuộc **secret entropy, isolation, rotation và cách cấp phát**.

## 12. HMAC, chữ ký bất đối xứng và mTLS: chọn theo bối cảnh

| Cơ chế | Cách xác minh | Điểm mạnh | Điều phải chú ý |
| --- | --- | --- | --- |
| HMAC-SHA256 | Receiver và provider cùng giữ secret | Dễ triển khai, latency thấp | Hai bên giữ khóa bí mật; rotation và phân tách subscription |
| Ed25519/RSA-PSS hoặc cơ chế bất đối xứng phù hợp | Provider giữ private key, receiver giữ public key | Receiver không cần secret có thể ký giả | Public key distribution, key ID, algorithm agility |
| mTLS | TLS client certificate được xác minh trong handshake | Xác thực kết nối, tích hợp tốt cho partner/enterprise | Hạ tầng proxy/load balancer, certificate rotation |
| Private network/VPN + TLS | Giảm mặt phẳng tiếp xúc mạng | Bảo vệ đường truyền | Không thay thế message-level auth hoặc authorization |
| IP allowlist | Hạn chế một số nguồn IP | Lớp hỗ trợ | IP có thể đổi/chia sẻ qua proxy; không đủ làm chứng cứ nguồn |

**Không nên coi một mechanism loại trừ các cơ chế khác**. Ví dụ mTLS xác thực kênh nhưng raw-body HMAC vẫn hữu ích để chứng minh tính toàn vẹn ở tầng ứng dụng nếu webhook đi qua các proxy/queue. Ngược lại, chữ ký hợp lệ không tự bảo vệ dữ liệu khỏi lộ trên network; HTTPS vẫn cần thiết.

### Ngăn algorithm confusion

Nếu header có `v1=...` hoặc `alg=...`, không cho caller tự chọn algorithm yếu hơn hoặc `none`. Server phải có **allowlist các phiên bản scheme được cấu hình**; mỗi phiên bản ký phải được mô tả, test và deprecate rõ.

## 13. Bí mật theo subscription, rotation và thu hồi

Một thiết kế có nhiều đối tác không nên dùng **một HMAC secret cho toàn bộ khách hàng**. Khi một đối tác bị lộ secret, việc dùng secret chung sẽ làm phạm vi ảnh hưởng lan sang đối tác khác.

### Quy tắc vòng đời

1. Tạo secret đủ entropy bằng nguồn sinh ngẫu nhiên bảo mật.
2. Ràng buộc secret với subscription và môi trường (sandbox/prod).
3. Hiển thị secret qua kênh cấp phát phù hợp, không thường xuyên đưa lại plaintext.
4. Lưu ở secret manager/credentials store; hạn chế quyền đọc.
5. Khóa không xuất hiện trong logs, crash dumps, analytics hoặc URL.
6. Có `keyId` hoặc cách định danh version để rollover.
7. Trong giai đoạn rotation, cho phép **một số key version hợp lệ** theo chính sách thời gian.
8. Sau cutoff, revoke key cũ; xác minh receiver không còn chấp nhận.
9. Có quy trình xử lý compromise: revoke sớm, phát lại notifications nếu cần và audit.
10. Chỉ dùng test secrets với sandbox, không copy key production.

### Ví dụ rotation

~~~mermaid
sequenceDiagram
    participant P as Provider
    participant R as Partner
    P->>R: Cấp key v2 qua kênh quản trị an toàn
    R->>R: Cấu hình v1 + v2 trong overlap window
    P->>R: Delivery ký bằng v2
    R-->>P: Ack sau khi verify v2
    Note over P,R: Đo và xác minh việc chuyển đổi
    P->>R: Ngừng dùng v1 sau cutoff
    R->>R: Revoke v1
~~~

**Không đồng nghĩa “chấp nhận mọi key mãi mãi để tránh gián đoạn”.** Overlap window phải hữu hạn và được đo; khi mất khóa, phải có cách thu hồi khẩn cấp.

### Replay cần chữ ký mới

Provider có thể giữ event payload gốc nhưng ký lại mỗi delivery attempt bằng key còn hiệu lực. Một event phát sinh trước rotation vẫn có thể được gửi lại sau rotation nếu contract cho phép; receiver dùng key của **lần giao hiện tại**, không phải secret lịch sử không còn hợp lệ.

## 14. Bảo vệ endpoint nhận webhook trước input không tin cậy

Ngay cả webhook đã ký đúng cũng có thể mang dữ liệu lỗi hoặc quá lớn; một secret bị lộ làm tình huống tệ hơn. Receiver cần:

- HTTPS với TLS hợp lệ; redirect/host policy rõ.
- Body/header size limits trước khi xử lý.
- Timeout ngắn cho request; không gọi nhiều API đồng bộ trong request callback.
- Validation JSON theo event type/version và giới hạn nested structure.
- Không deserialize type động nguy hiểm hoặc chạy command từ body.
- Chặn SSRF do payload chứa URL mà worker tự động fetch.
- Giới hạn log và audit; không echo body chứa PII trong lỗi.
- Dedupe bền vững; tránh in-memory set không tồn tại sau restart.
- Phân biệt lỗi không thể xử lý vĩnh viễn với lỗi tạm thời.
- Tách endpoint authentication khỏi business authorization: tenant/event scope vẫn phải kiểm tra.

### Callback URL phía provider cũng có bề mặt SSRF

Provider cho đối tác đăng ký `callbackUrl` có thể bị lợi dụng để gọi địa chỉ private network hoặc metadata service:

~~~json
{
  "callbackUrl": "https://partner.example.com/hooks/orders"
}
~~~

Cần validate HTTPS, domain/ownership, DNS/IP ranges, redirects và egress policy bằng kỹ thuật chống SSRF thích hợp, đồng thời kiểm tra **địa chỉ đã resolve tại thời điểm kết nối**. Không chỉ dùng regex “URL chứa https” hoặc kiểm tra hostname một lần tại lúc đăng ký rồi mặc nhiên an toàn mãi.

### Ownership challenge

Có thể xác minh đối tác kiểm soát callback URL thông qua challenge/verification flow trước khi cho phép subscription. Nhưng **đã verify URL không thay thế chữ ký của từng event**.

## 15. HTTP acknowledgment: trả `2xx` khi nào?

Một lựa chọn an toàn cho delivery “at-least-once, receiver durable acceptance”:

~~~text
POST đến
  → kiểm tra signature + authorization + schema
  → INSERT inbox UNIQUE(subscriptionId, eventId)
  → COMMIT
  → HTTP 204 No Content
  → background worker áp nghiệp vụ
~~~

Với contract này, `204` nghĩa **receiver đã chấp nhận thông báo bền vững** hoặc đã biết nó là event trùng được ghi trước. Nó **không có nghĩa ERP đã cập nhật xong**.

### Vì sao không ack trước khi commit?

~~~mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver
    participant D as Inbox DB
    S->>R: POST signed event
    R-->>S: 204 ACK quá sớm
    R->>D: INSERT event
    Note over R,D: Receiver crash trước commit
    Note over S: Sender tưởng đã giao thành công
~~~

Nếu sender không retry một delivery đã nhận `204`, event có thể mất khỏi receiver. Chỉ ack sau khi dữ liệu đã durable theo semantics hợp đồng.

### Vì sao không chờ toàn bộ ERP workflow?

Một handler chờ database, external ERP và email xong có thể mất nhiều giây, khiến sender timeout dù receiver đã thực hiện side effect. Điều đó tăng duplicate deliveries. Durable inbox + async worker tạo ranh giới xử lý rõ, giảm request latency.
## 16. Thiết kế inbox idempotent bằng ràng buộc bền vững

Schema minh họa (cần điều chỉnh theo database):

~~~sql
CREATE TABLE webhook_inbox (
    subscription_id VARCHAR(128) NOT NULL,
    event_id        VARCHAR(128) NOT NULL,
    tenant_id       VARCHAR(128) NOT NULL,
    event_type      VARCHAR(128) NOT NULL,
    resource_id     VARCHAR(128) NOT NULL,
    resource_version BIGINT,
    received_at     TIMESTAMP NOT NULL,
    status          VARCHAR(32) NOT NULL,
    raw_payload_ref VARCHAR(255),
    PRIMARY KEY (subscription_id, event_id)
);
~~~

Ràng buộc `PRIMARY KEY (subscription_id, event_id)` là ví dụ theo **uniqueness scope được provider công bố**. Nếu event IDs chỉ unique theo tenant+provider, khóa phải có các chiều đó. Không ép tất cả hệ thống cùng một primary key schema.

### Xử lý insert trùng

~~~text
BEGIN
  INSERT inbox event nếu chưa tồn tại
  Hoặc xác định event đã tồn tại với payload digest khớp
COMMIT
→ 204 nếu durable và hợp lệ
~~~

Nếu event ID cũ nhưng payload mới/mâu thuẫn, không silently ghi đè. Ghi security/contract alert và áp policy lỗi phù hợp. Nếu bảng chỉ lưu event ID mà không có payload/hash, phải có cơ chế truy vết để phát hiện bất thường khi cần.

### Idempotency phải bao phủ business effects

Inbox unique tránh nhận cùng event hai lần vào hàng chờ, nhưng nếu worker retry sau khi đã ghi ERP mà trước khi mark processed, nó có thể áp side effect lần nữa. Business handler cũng cần **idempotent update, processed-event marker và transaction/outbox** ở ranh giới phù hợp.

### Pseudocode nhận event sau xác minh

~~~python
def receive_verified_event(db, event, raw_hash):
    with db.transaction():
        existing = db.find_inbox(
            subscription_id=event["subscriptionId"],
            event_id=event["eventId"],
        )
        if existing:
            if existing.payload_hash != raw_hash:
                raise SecurityConflict("same event ID, different payload")
            return "already_recorded"

        db.insert_inbox(
            subscription_id=event["subscriptionId"],
            event_id=event["eventId"],
            tenant_id=event["tenantId"],
            resource_id=event["resource"]["id"],
            resource_version=event["resource"]["version"],
            payload_hash=raw_hash,
            status="pending",
        )
    return "accepted"
~~~

Đây là mã giả, chưa xử lý đủ mọi race nếu chỉ SELECT rồi INSERT. Database phải có **unique constraint** và code xử lý unique conflict theo chính sách, không chỉ dựa vào check trước insert. Nếu re-delivery thay đổi metadata attempt ngoài body, hash so sánh nên là hash của **logical event payload được cam kết ổn định**, không phải HTTP headers của mỗi attempt.

## 17. Outbox ở provider: tránh mất sự kiện trước khi gửi

Nếu Orders xử lý:

~~~text
UPDATE orders SET status='confirmed'
COMMIT
→ publish event lên queue
~~~

và process crash **sau COMMIT trước publish**, order đã confirmed nhưng webhook không bao giờ được tạo. Một thiết kế phổ biến là **transactional outbox**:

~~~sql
BEGIN;

UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'pending';

-- Chỉ ghi event nếu chuyển trạng thái thực sự thành công.
INSERT INTO outbox_events (
    event_id, tenant_id, aggregate_id, event_type, payload
)
VALUES (
    :event_id, :tenant_id, :order_id, 'order.confirmed', :payload
);

COMMIT;
~~~

Đây là pseudocode SQL: triển khai thật phải kiểm tra **số hàng UPDATE thành công**, ràng buộc version/unique và đảm bảo INSERT outbox nằm trong **cùng transaction**. Nếu UPDATE không đổi trạng thái, không phát sự kiện giả. Outbox publisher có thể gửi lại sau restart; downstream vẫn phải dedup.

### Không tuyên bố exactly-once transport

Ngay cả khi outbox transaction đúng, delivery worker có thể gửi event thành công nhưng không ghi được acknowledgment do network. Gửi lại là hành vi hợp lý. **At-least-once delivery + idempotent processing** thường là mô hình thực tế hơn lời hứa “mỗi event chỉ được HTTP gửi đúng một lần”.

## 18. Retry policy theo từng nhóm kết quả

Provider cần quy định kết quả nào được retry:

| Kết quả delivery | Nguyên nhân có thể | Chính sách gợi ý |
| --- | --- | --- |
| `2xx` sau commit inbox | Receiver đã chấp nhận | Mark delivered, không retry lần này |
| Transport timeout/no response | Outcome chưa biết | Retry có giới hạn cùng event ID, delivery ID mới |
| `500/502/503/504` | Receiver hoặc gateway đang lỗi | Retry có backoff/jitter |
| `429 Too Many Requests` | Receiver quá quota | Tôn trọng `Retry-After` khi hợp lệ, trong budget |
| `408 Request Timeout` | Lỗi chờ request | Có thể retry theo contract có giới hạn |
| `400/422` do payload hợp lệ với provider nhưng receiver không hiểu | Schema/config mismatch | Alert/quarantine; retry vô hạn không giúp |
| `401/403` | Signature/tenant/credential/config sai | Dừng/escalate theo chính sách; không biến thành storm |
| `404/410` của callback URL | Endpoint mất hoặc bị gỡ | Đánh dấu subscription unhealthy, can thiệp |
| TLS/cert validation failure | Config hoặc bảo mật đường truyền | Không bỏ qua TLS; alert/repair |
| DNS/connect error | Network hoặc endpoint lỗi | Retry có giới hạn theo policy |

**Đây là chính sách thiết kế mẫu**, không phải HTTP tự quy định phải retry mọi mã này. Provider phải công bố số attempts/window, maximum delay, jitter, retryable statuses, behavior khi `Retry-After` vượt deadline và điều kiện dừng.

### Backoff ví dụ

~~~text
attempt 1: immediate
attempt 2: 5s + jitter
attempt 3: 30s + jitter
attempt 4: 2min + jitter
attempt 5: 10min + jitter
...
stop after delivery window / attempt cap
~~~

Tránh tính backoff từ thời điểm xảy ra event mà bỏ qua thời gian chờ hàng đợi; giới hạn tổng attempt phải được theo dõi. Retry nên tôn trọng concurrency/rate quota của subscription để một đối tác lỗi không làm nghẽn mọi đối tác khác.

## 19. Dead-letter và trạng thái delivery phải quan sát được

Khi hết retry window, event không nên “biến mất không dấu”. Provider có thể giữ trạng thái:

~~~text
QUEUED → DELIVERING → DELIVERED
                     ↘ RETRY_SCHEDULED
                      ↘ EXHAUSTED / DLQ
                      ↘ DISABLED_BY_POLICY
~~~

Một delivery record có thể có:

~~~json
{
  "eventId": "evt_717",
  "subscriptionId": "sub_org_a_orders",
  "lastDeliveryId": "dlv_508",
  "status": "exhausted",
  "attempts": 8,
  "lastAttemptAt": "2026-11-27T10:45:00Z",
  "lastOutcome": {
    "kind": "http_error",
    "status": 503
  },
  "nextRetryAt": null
}
~~~

Ý nghĩa:

- `exhausted` nói **delivery tự động đã dừng**, không khẳng định receiver chưa nhận event (có thể đã commit inbox trước khi mất response).
- DLQ/replay cần có **giới hạn truy cập theo subscription/tenant**, retention và audit.
- Support/operator cần tìm theo event ID, delivery ID, callback, status, attempt timestamps.
- Không lưu nguyên response body chứa secret/PII nếu không cần; log response code và error class đã redacted là đủ cho nhiều ca.

### Đừng trộn “replay event” với “tạo lại business event”

Replay chỉ nên **giao lại notification đã có danh tính**, không tạo thêm `order.confirmed` mới hay chạy lại nghiệp vụ tạo đơn ở provider.

## 20. Ordering: delivery order không phải business order

Một resource có các phiên bản:

~~~text
Order ord_517:
  v11 pending
  v12 confirmed
  v13 cancelled
~~~

Nhưng receiver có thể nhận `cancelled v13` trước `confirmed v12` do retries, queues hoặc workers song song.

Nếu code làm:

~~~text
on webhook:
    erp.order.status = payload.data.status
~~~

thì event `confirmed v12` đến muộn sẽ ghi đè `cancelled v13`. Cần:

- Version monotonic per resource hoặc cơ chế so sánh state hợp lệ.
- Khi event version **cũ hơn hoặc bằng** bản đã áp, không làm state quay ngược.
- Khi thấy gap version, có thể **hold/reconcile** thay vì tự suy luận những bước bị thiếu.
- Nếu event type không tương ứng mọi lần tăng resource version, đừng suy từ `v13 - v11 = 2` rằng chắc chắn có hai webhook đã mất.
- Nếu provider dùng nhiều partition, không giả định global ordering giữa các order khác nhau.
- Với sự kiện không commutative như capture/refund, **đừng chỉ dùng last-write-wins timestamp** mà cần idempotent business ledger/transition.

### Không đánh đồng thời điểm ký với thứ tự nguồn

`X-Webhook-Timestamp` là lúc gửi; event cũ replay hôm nay có thể có timestamp lớn hơn event mới nhận hôm qua. Sắp xếp theo timestamp ký sẽ làm state sai. Dùng **source version/sequence và semantics nghiệp vụ** nếu được công bố.
## 21. “Không thấy webhook” không đủ để kết luận nó bị mất

Có nhiều trạng thái khác nhau:

1. Event chưa xảy ra ở nguồn.
2. Event đã xảy ra nhưng outbox chưa được publish.
3. Event đang trong queue hoặc chờ retry.
4. Sender đã gửi, receiver chưa nhận do network.
5. Receiver đã **nhận và commit**, nhưng acknowledgment bị mất.
6. Inbox chứa event, worker ERP chưa xử lý.
7. Worker đã xử lý nhưng downstream state chưa hội tụ.
8. Event đã nằm trong DLQ sau khi hết retry.
9. Event đã quá retention và không còn trong delivery history.

Mỗi trạng thái đòi cách quan sát và khôi phục khác nhau. Nếu callback `204` bị mất sau inbox commit, sender có thể báo `timeout` dù receiver đã có event. Việc gửi lại an toàn khi receiver idempotent, nhưng không giải thích được mọi khoảng trống.

### Ba tập cần phân biệt

~~~text
E = business events đã commit ở nguồn
D = events sender đã thử giao/đã giao
R = events receiver đã nhận bền vững
A = events receiver đã áp thành công vào nghiệp vụ
~~~

Trong một cửa sổ thời gian, thường `A` là một tập con của `R`. Nhưng delivery attempts có thể lặp và status `delivered` ở provider không chứng minh event đã ở `A`. Để khôi phục, cần **so trạng thái hoặc lịch sử nguồn với trạng thái thực của receiver**, không chỉ đọc delivery logs.

## 22. Phát hiện khoảng trống bằng sequence, checkpoint và tín hiệu vận hành

Một event log có thứ tự theo tenant/partition có thể cung cấp sequence:

~~~json
{
  "eventId": "evt_718",
  "streamId": "orders-org_a-partition_2",
  "sequence": 1058,
  "eventType": "order.confirmed",
  "resource": {"id": "ord_517", "version": 12}
}
~~~

Nếu receiver đã apply sequence 1056 rồi thấy 1058, nó có lý do kiểm tra `1057` **chỉ khi** provider đã cam kết sequence liên tiếp và đủ mọi event thuộc stream đó. Nếu sequence được phân phối thưa, có nhiều event types bị lọc, hoặc nhiều partitions độc lập, khoảng số không chứng minh mất event.

### Những tín hiệu bổ sung

- Provider có delivery failures/retry exhausted cho subscription.
- Receiver không có event mới lâu hơn ngưỡng, trong khi source `updatedAt` thay đổi.
- Heartbeat/synthetic event không đến theo tần suất đã công bố.
- Source watermark cao hơn durable applied checkpoint của receiver.
- So sánh định kỳ số lượng/version resources giữa nguồn và ERP phát hiện sai lệch.
- Hệ thống phát hiện event mới nhưng thiếu predecessor bắt buộc của một business state machine.

**Không có chuỗi số liên tiếp cũng không có nghĩa không mất thông báo.** Cần reconciliation định kỳ kể cả khi delivery nhìn có vẻ khỏe.

## 23. Thiết kế API đọc lại sự kiện (event history/catch-up)

Webhook là **push**; để recovery đáng tin, có thể bổ sung API **pull** có quyền truy cập:

~~~http
GET /v1/order-events?cursor=opaque_1056&limit=100 HTTP/1.1
Host: api.example.com
Authorization: Bearer <read-events-token>
Accept: application/json
~~~

Response minh họa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "data": [
    {
      "eventId": "evt_717",
      "sequence": 1057,
      "eventType": "order.confirmed",
      "resource": {"id": "ord_517", "version": 12},
      "occurredAt": "2026-11-27T09:01:59Z"
    },
    {
      "eventId": "evt_718",
      "sequence": 1058,
      "eventType": "order.cancelled",
      "resource": {"id": "ord_518", "version": 7},
      "occurredAt": "2026-11-27T09:02:00Z"
    }
  ],
  "nextCursor": "opaque_1058",
  "hasMore": true,
  "streamWatermark": 1058
}
~~~

Các trường `sequence`, `streamWatermark` và tính liên tiếp phải được **provider thực sự bảo đảm**. Một API chỉ hỗ trợ `cursor` opaque mà không có sequence không nên để consumer tự suy ra các con số bên trong cursor.

### Điều hợp đồng cần nói rõ

- Scope của stream: theo tenant, subscription, event type hay partition.
- Order và cursor semantics; có thứ tự ổn định không?
- Các event mới có thể xuất hiện giữa hai page không?
- Cursor có được ràng buộc với filter, quyền và version không?
- Retention và `cursor expired` được báo như thế nào?
- Có bao gồm events đã bị filter khỏi webhook subscription không?
- Có thể đọc sự kiện bị DLQ hoặc đã ack trước đó không?
- Có thể tiếp tục từ checkpoint với giới hạn bất kỳ và retry không?
- Có nguồn snapshot authoritative để resync khi history hết hạn không?

Đừng đưa toàn bộ event history nhạy cảm vào một endpoint list mà không có tenant/object-level authorization.
## 24. Lưu checkpoint an toàn: nhận chưa phải đã áp

Một consumer đọc 100 events từ history rồi lưu ngay `nextCursor`, sau đó crash trước khi ghi ERP. Khi khởi động lại, nó tiếp tục từ cursor mới và **bỏ qua 100 events chưa xử lý**.

### Sai lầm phổ biến

~~~text
fetch page 1057..1156
save checkpoint = 1156     ← quá sớm
apply to ERP one by one
crash at 1088
restart from 1157          ← 1089..1156 bị bỏ lỡ
~~~

### Thiết kế an toàn hơn

- Lưu events vào **durable inbox** trước khi nâng ingest checkpoint.
- Hoặc xử lý business effects và checkpoint **atomically** trong cùng datastore/transaction khi kiến trúc cho phép.
- Nếu không thể atomic xuyên systems, dùng idempotency/transactional outbox cùng recovery/reconciliation.
- Chỉ coi checkpoint là đã applied khi những effects được cam kết thực sự durable.
- Khi worker fail, giữ event ở trạng thái retryable/DLQ, không bỏ qua âm thầm.
- Khi chạy lại có thể fetch trùng; processed-event ID/sequence đảm bảo không nhân effect.

### Một quy trình nhiều chặng

~~~mermaid
flowchart TD
    A["GET events từ cursor cũ"] --> B["Validate scope/schema"]
    B --> C["Upsert events vào durable inbox"]
    C --> D["Commit ingest checkpoint"]
    D --> E["Worker xử lý theo version/idempotency"]
    E --> F["Commit business effect + applied marker"]
    F --> G["Theo dõi applied watermark"]
~~~

**Ingest checkpoint và applied checkpoint không nhất thiết giống nhau.** Nếu receiver dùng mô hình inbox async, cần biết “đã tải vào inbox đến đâu” và “ERP đã áp đến đâu” để đánh giá convergence.

## 25. Snapshot + delta: khôi phục khi event stream có thể đọc tiếp

Nếu receiver downtime hai giờ nhưng event retention còn đủ, có thể catch up qua history. Nếu nó downtime lâu hơn retention, chỉ replay không còn đủ. Một chiến lược cho dữ liệu **trạng thái hiện tại** là **snapshot + delta**.

### Khi nguồn hỗ trợ snapshot nhất quán với watermark

~~~mermaid
sequenceDiagram
    participant R as ERP Reconciler
    participant S as Orders Source
    R->>S: GET consistent snapshot
    S-->>R: Snapshot ở watermark 2000
    R->>R: Upsert state, ghi checkpoint 2000
    R->>S: GET change feed after 2000
    S-->>R: Deltas 2001..2050
    R->>R: Apply idempotently / version guard
    R->>S: GET deltas tiếp
~~~

Một điều kiện quan trọng: snapshot phải đại diện cho state **tại hoặc được ràng buộc đúng với** watermark 2000, và log phải giữ những events sau watermark đến lúc consumer catch up. Nếu provider tạo snapshot bằng query kéo dài không có consistent cutoff, rồi trả “current sequence” sau khi query xong, có thể xuất hiện **khoảng trống giữa snapshot và deltas**.

### Điều kiện để thuật toán đúng

1. Nguồn công bố scope của watermark và snapshot (tenant/partition).
2. Snapshot và change feed dùng cùng mô hình thứ tự/version.
3. Consumer có thể apply snapshot idempotently và không đánh mất local data không thuộc source.
4. Event log giữ deltas sau watermark trong suốt quá trình khôi phục.
5. Checkpoint chỉ nâng sau khi trạng thái tương ứng được ghi bền vững.
6. Nếu snapshot không atomic, có cơ chế overlapping scan + dedup + iterative convergence được kiểm chứng.
7. Các business effects lịch sử không thể tái tạo từ state hiện tại phải có **ledger/history riêng**.

**Snapshot của trạng thái cuối không phục hồi được mọi sự kiện lịch sử.** Nếu ERP phải xuất hóa đơn cho mỗi lần payment capture, nguồn cần cung cấp ledger/capture events hoặc API đối soát tài chính riêng.

## 26. Khi history hết hạn: đừng âm thầm bắt đầu từ “now”

Giả sử checkpoint cũ đã bị xóa khỏi event history retention. Một contract phù hợp có thể trả:

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/event-cursor-expired",
  "title": "Checkpoint không còn khả dụng",
  "status": 410,
  "code": "EVENT_CURSOR_EXPIRED",
  "recovery": "full-resync-required"
}
~~~

`code` và `recovery` là extension minh họa. Tùy thiết kế, provider có thể dùng mã lỗi khác; phải ghi rõ trong đặc tả.

### Receiver nên làm gì?

- Không tự bỏ `cursor` và gọi “từ hiện tại” rồi báo đã đồng bộ.
- Tạm dừng các business effects cần dữ liệu chính xác nếu gap có thể nguy hiểm.
- Chạy full snapshot + delta protocol nếu nguồn hỗ trợ.
- Nếu thiếu nhất quán snapshot/watermark, dùng quy trình reconciliation có overlap và kiểm tra lại.
- Phân biệt **missing notification** với **missing business event history**; không tạo lại event giả.
- Ghi audit gap, thời gian downtime, số resource reconciled và những phần chưa khôi phục được.
- Mở support escalation nếu nguồn không còn dữ liệu đủ để khôi phục chính xác.

Không có retention đủ dài, không có authoritative state API và không có thủ tục đối soát, **không thể hứa phục hồi mọi thông báo bị mất**.

## 27. Replay API: yêu cầu gửi lại không tạo event mới

Provider có thể cho phép operator hoặc đối tác yêu cầu giao lại những event còn lưu:

~~~http
POST /v1/webhook-replay-jobs HTTP/1.1
Authorization: Bearer <webhook-replay-admin-token>
Content-Type: application/json
Idempotency-Key: replay-intent-42

{
  "subscriptionId": "sub_org_a_orders",
  "fromCursor": "opaque_checkpoint_1056",
  "toCursor": "opaque_checkpoint_1100"
}
~~~

Response minh họa:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/webhook-replay-jobs/job_42
Content-Type: application/json

{
  "jobId": "job_42",
  "status": "queued",
  "requestedEventRange": "bounded",
  "reason": "manual-recovery"
}
~~~

### Contract replay phải rõ

- **Ai được gọi?** Scope/role theo subscription + tenant, có audit và rate limits.
- **Phạm vi:** Event IDs, time window, checkpoint/cursor, loại event và maximum batch.
- **Retention:** Chỉ replay được những event còn trong history được cấp quyền.
- **Event identity:** `eventId` không đổi; `deliveryId`, signed timestamp và chữ ký được tạo mới.
- **Outcome:** `202` là job accepted, chưa chứng minh tất cả delivery thành công.
- **Tracking:** Có endpoint xem job status, số event được chọn/đã thử/đã ack/đã fail.
- **Retry:** Replay requests cũng cần idempotency để không khởi tạo nhiều jobs vô tình.
- **Throttling:** Không tạo hàng triệu deliveries làm nghẽn receiver đang hồi phục.
- **Privacy:** Event history không được dùng để đọc dữ liệu của tenant/subscription khác.
- **Semantics:** Replay notification không tái thực thi việc xác nhận đơn hoặc thu tiền tại source.

### Replay không phải giải pháp duy nhất

Nếu receiver đã bỏ lỡ các event **hết hạn**, API replay phải trả lỗi/hướng dẫn resync, không tạo cảm giác đã phục hồi thành công. Nếu receiver đang bị lỗi schema, replay cùng payload hàng nghìn lần chỉ lặp lại lỗi; cần sửa consumer và thử có kiểm soát trước.

## 28. Chọn giữa delivery retry, replay và reconciliation

Ba thao tác phục vụ các mục tiêu khác nhau:

| Cơ chế | Ai chủ động | Khi nào phù hợp | Không giải quyết hoàn toàn |
| --- | --- | --- | --- |
| **Delivery retry** | Sender tự động | Lỗi mạng/receiver tạm thời trong window | Offline lâu hơn retention hoặc state đã bị áp sai |
| **Replay** | Operator/consumer có quyền | Muốn giao lại event lịch sử còn giữ | Mất event ngoài retention, thiếu business history |
| **Catch-up pull** | Consumer | Receiver cần đọc những event mới kể từ checkpoint | Checkpoint expired nếu không có snapshot |
| **Snapshot reconciliation** | Consumer hoặc workflow chung | State ERP lệch, history quá cũ | Lịch sử từng business effect nếu snapshot không giữ |
| **Manual repair** | Support/operator có kiểm soát | Dữ liệu nguồn/đích mâu thuẫn không tự giải quyết được | Không thể thay thiết kế kiểm soát dài hạn |

### Một sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Receiver phát hiện gap hoặc trạng thái lệch"] --> B{"Checkpoint còn hiệu lực?"}
    B -->|"Có"| C["Pull events / replay bounded"]
    B -->|"Không"| D{"Có snapshot + delta đáng tin?"}
    D -->|"Có"| E["Resync + catch up + version guard"]
    D -->|"Không"| F["Escalate, không báo đồng bộ thành công"]
    C --> G["Apply idempotently"]
    E --> G
    G --> H{"State cuối khớp authoritative source?"}
    H -->|"Có"| I["Ghi checkpoint và kết thúc"]
    H -->|"Không"| J["Điều tra business mismatch"]
~~~

**Không tự động phát lại toàn bộ event cho mọi subscription chỉ vì một timeout đơn lẻ.** Trước hết cần kiểm tra trạng thái inbox/delivery, phạm vi gap và quota.

## 29. Retention, recovery point và recovery time là một phần của hợp đồng

Một thiết kế minh họa có thể công bố:

~~~text
Automatic delivery window: 24 giờ
Event history retention: 7 ngày
Replay API: tối đa 10.000 events mỗi job
Catch-up page size: 1..500
Receiver status check: theo dõi mỗi 5 phút
Full state snapshot: có API riêng
Recovery workflow: cung cấp checklist/manual escalation
~~~

Những con số trên **không phải tiêu chuẩn chung**. Cần tính theo nhu cầu đối tác, chi phí storage, lưu lượng, chính sách dữ liệu và SLA.

### Những câu hỏi bắt buộc

- Nếu receiver offline 36 giờ, auto retry có còn hoạt động không?
- Nếu retention 7 ngày mà đối tác offline 10 ngày, cách nào để đạt trạng thái cuối?
- Có event type bắt buộc phải xử lý từng giao dịch không thể khôi phục bằng snapshot?
- Khi một subscription bị vô hiệu vì lỗi lâu ngày, có thông báo và thủ tục bật lại không?
- Có chỉ tiêu **độ trễ tối đa để phát hiện gap** không?
- Có mục tiêu thời gian để recovery sau khi credential/callback được sửa không?
- Replay có bị giới hạn theo quota/tenant làm chậm catch-up không?
- Retention có tương thích yêu cầu xóa dữ liệu, data minimization và chính sách pháp lý không?
- Nếu checkpoint quá cũ, API trả lỗi rõ thay vì im lặng bỏ qua không?

**Một tuyên bố “webhook reliable” thiếu retention và thủ tục khôi phục là một hợp đồng chưa đầy đủ.**

## 30. Bảo mật khi đọc lại và khôi phục sự kiện

Event history và replay API có thể nhạy cảm hơn callback vì cho phép truy xuất **hàng loạt dữ liệu quá khứ**.

### Ràng buộc theo subscription và tenant

~~~http
GET /v1/order-events?cursor=opaque_checkpoint_1056 HTTP/1.1
Authorization: Bearer <events-read-access-token>
~~~

Token cần scope đọc events phù hợp; resource query phải giới hạn đúng tenant/subscription. Không để caller tùy ý truyền `tenantId=org_b` rồi dùng service token đọc data org_b.

### Cursor không phải credential

Một cursor opaque có thể bị lộ qua logs, URL hoặc support ticket. Dù nó khó đoán, **không được thay kiểm tra phân quyền bằng “ai biết cursor thì đọc được”**. Mỗi lần fetch vẫn phải xác thực và phân quyền, ràng buộc cursor với scope/filter/version nếu cần.

### Replay là một hành động vận hành có tác động

- Yêu cầu replay phải được audit: actor, subscription, khoảng event, lý do, job result.
- Rate/concurrency giới hạn theo tenant, tránh đánh sập receiver đang yếu.
- Không cho replay xuyên subscription hoặc tự thay callback URL nếu quyền không cho phép.
- Replay callback phải được ký bằng key hợp lệ hiện tại.
- Không echo full event body/secret vào error/report không được bảo vệ.
- Nếu event history chứa PII, áp chính sách access, retention và deletion cho API lẫn storage.
- Nếu quyền receiver thay đổi sau khi event phát sinh, phải có **quy tắc rõ về disclosure của event cũ khi replay**, không mặc nhiên gửi lại dữ liệu không còn được cấp quyền.

Security và recovery không tách rời: **cơ chế khôi phục cần được bảo vệ ít nhất nghiêm túc như cơ chế giao webhook ban đầu**.
## 31. Công bố hợp đồng webhook: push, pull và replay phải thống nhất

Một bộ hợp đồng đầy đủ nên có cả ba mặt:

| Giao diện | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Push delivery** | Provider POST event đã ký | `POST https://partner.example.com/hooks/orders` |
| **History/catch-up** | Consumer GET events từ checkpoint | `GET /v1/order-events?cursor=...` |
| **Replay control** | Consumer yêu cầu gửi lại một khoảng hợp lệ | `POST /v1/webhook-replay-jobs` |
| **Authoritative state** | Consumer tra trạng thái resource thật | `GET /v1/orders/{id}` |
| **Delivery status** | Quan sát attempts và subscription health | `GET /v1/webhook-deliveries/{id}` |

### Trích đoạn OpenAPI 3.1 cho giao diện recovery

~~~yaml
openapi: 3.1.0
info:
  title: Orders Webhook Recovery API
  version: 1.0.0
servers:
  - url: https://api.example.com
security:
  - bearerAuth: []
paths:
  /v1/order-events:
    get:
      operationId: listOrderEvents
      summary: Đọc sự kiện còn lưu từ một checkpoint
      parameters:
        - name: cursor
          in: query
          required: false
          schema:
            type: string
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 500
      responses:
        '200':
          description: Trang sự kiện hợp lệ theo phạm vi token
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/EventPage'
        '401':
          description: Credential không hợp lệ
        '403':
          description: Không đủ quyền đọc stream
        '410':
          description: Cursor đã hết hiệu lực, cần resync
        '429':
          description: Vượt quota đọc history
  /v1/webhook-replay-jobs:
    post:
      operationId: startWebhookReplay
      summary: Tạo tác vụ giao lại sự kiện còn lưu
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [subscriptionId, fromCursor]
              properties:
                subscriptionId:
                  type: string
                fromCursor:
                  type: string
                toCursor:
                  type: string
      responses:
        '202':
          description: Replay job đã được nhận
          headers:
            Location:
              schema:
                type: string
              description: URI của replay job
        '403':
          description: Không được replay subscription này
        '410':
          description: Khoảng sự kiện không còn trong retention
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    EventPage:
      type: object
      required: [data, hasMore]
      properties:
        data:
          type: array
          items:
            type: object
            required: [eventId, eventType]
            properties:
              eventId:
                type: string
              eventType:
                type: string
        nextCursor:
          type: [string, "null"]
        hasMore:
          type: boolean
~~~

Đây là **đặc tả minh họa tối giản**. Chưa đủ để triển khai production vì thiếu scopes chi tiết, Problem Details schemas, job resource, retention, snapshot API và quy tắc phân trang. Các endpoint và mã lỗi phải được điều chỉnh theo hợp đồng thật.

### Chữ ký push không được suy từ bearerAuth của pull API

`securitySchemes.bearerAuth` ở trên áp cho **consumer gọi provider**. Ngược lại, khi provider POST tới receiver, cơ chế là **chữ ký/mTLS của callback**. Đây là hai phương giao tiếp khác nhau, có credential, đối tượng bị tấn công và quy trình rotation riêng.

## 32. Event specification và tài liệu hướng dẫn cho con người

Định nghĩa event/message có thể được biểu đạt bằng AsyncAPI hoặc một contract schema khác, trong khi phần đọc/replay HTTP được mô tả bằng OpenAPI. Tuy nhiên công cụ không tự diễn giải đầy đủ:

- Provider có thể giao trùng hoặc out-of-order đến mức nào?
- `204` từ receiver có ý nghĩa durable acceptance hay completed processing?
- Event IDs ổn định qua replay không?
- Signed bytes, timestamp tolerance và key rotation cụ thể ra sao?
- Receiver nên làm gì với event type/version chưa biết?
- Retention và thủ tục resync sau `410` như thế nào?
- Authz khi event cũ được replay sau khi tenant đổi quyền ra sao?
- Thông báo bị lỡ tác động nghiệp vụ nào cần đối soát thủ công?

### Một tài liệu hướng dẫn nên có thứ tự

1. **Getting started:** đăng ký subscription, xác minh callback và cất secret.
2. **Signature verification:** byte layout, thuật toán, ví dụ thành công/thất bại, test vectors.
3. **Receiver design:** durable inbox, ack policy, giới hạn request và idempotency.
4. **Delivery guarantees:** at-least-once, ordering, retries, status/retention, DLQ.
5. **Recovery:** checkpoint/history, replay job, snapshot + delta, cursor expiry.
6. **Versioning:** event types/schema versions, deprecation và unknown handling.
7. **Observability:** request ID, delivery ID, event ID, metrics, support.
8. **Security operations:** rotation, incident response, callback URL changes.

**Spec và guide cùng mô tả một hợp đồng**: schema có thể đúng nhưng receiver vẫn xử lý sai nếu tài liệu không giải thích timestamp, retry và recovery semantics.

## 33. Observability để biết sự kiện đang ở đâu

Provider cần theo dõi **delivery**, receiver cần theo dõi **ingest và application**. Chỉ đo tỷ lệ HTTP `2xx` không cho thấy dữ liệu ERP đã đồng bộ.

### Metrics phía provider

| Signal | Ý nghĩa |
| --- | --- |
| `outbox_pending_age` | Sự kiện đã commit nhưng chưa được publish bao lâu |
| `event_delivery_attempts_total` | Số lần gửi HTTP theo kết quả |
| `webhook_delivery_success_ratio` | Tỷ lệ attempts nhận 2xx |
| `delivery_retry_queue_depth` | Số attempt đang chờ retry |
| `delivery_exhausted_total` | Event/subscription đã hết budget |
| `callback_latency_p95/p99` | Thời gian chờ receiver |
| `subscription_unhealthy_count` | Số subscription bị lỗi kéo dài |
| `replay_jobs_started/failed` | Số tác vụ khôi phục |
| `replay_throttle_rejections` | Khôi phục gây tải vượt quota |

### Metrics phía receiver

| Signal | Ý nghĩa |
| --- | --- |
| `signature_validation_failures` | Chữ ký, timestamp hoặc key mismatch |
| `inbox_insert_failures` | Không thể nhận bền vững |
| `inbox_lag_seconds` | Tuổi event chưa được xử lý |
| `duplicate_event_count` | Số event ID đã nhận lại |
| `unknown_event_version_count` | Các loại/version chưa hỗ trợ |
| `applied_watermark_lag` | Độ trễ xử lý theo stream |
| `reconciliation_mismatches` | Nguồn và ERP lệch state |
| `cursor_expired_count` | Consumer để history quá hạn |
| `worker_dead_letter_count` | Events có business processing thất bại |

### Correlation không đồng nghĩa logging full payload

Một sự cố nên có thể tìm từ `eventId` → `deliveryId` → `subscriptionId` → `inboxId` → `ERP resource version`. Nhưng không ghi HMAC secret, raw bearer token, dữ liệu thẻ hay toàn PII trong logs. Dùng retention, redaction và access control.

### Alert theo mất tiến triển, không chỉ theo lỗi

Nếu sender liên tục nhận `204` nhưng receiver applied checkpoint đứng yên 20 phút, có thể worker đang kẹt. Nếu receiver không có event mới nhưng source watermark vẫn tăng, có thể có missing deliveries. Hai loại alert này phát hiện những sự cố mà HTTP status alone bỏ sót.

## 34. Kiểm thử hợp đồng và bảo mật của một webhook

Các lớp kiểm thử nên cùng bảo vệ một invariant, không chỉ một happy path:

| Nhóm | Kịch bản | Assertion chính |
| --- | --- | --- |
| Chữ ký | Raw body đúng, timestamp trong window | Chấp nhận |
| Chữ ký | Đổi một byte trong body | Từ chối |
| Chữ ký | Đổi delivery ID hoặc timestamp sau ký | Từ chối |
| Chữ ký | Key ID lạ, key thuộc subscription khác | Từ chối |
| Chữ ký | Timestamp quá cũ hoặc quá xa tương lai | Từ chối |
| Chữ ký | Hai signed headers cùng tên nhưng khác giá trị | Từ chối/chuẩn hóa theo policy |
| Rotation | Delivery ký bằng v2 trong overlap | Chấp nhận |
| Rotation | Key v1 sau cutoff | Từ chối |
| Authorization | Tenant trong event không khớp subscription | Không áp side effect |
| Receiver | Inbox DB thất bại trước commit | Không trả 2xx |
| Receiver | Same event ID, same payload tới hai lần | Một inbox/business effect |
| Receiver | Same event ID, payload khác | Security/contract alert |
| Retry | Receiver commit, response bị mất | Sender retry; receiver dedup |
| Ordering | Event v13 tới trước v12 | State không quay ngược |
| History | Cursor hợp lệ có nhiều trang | Không bỏ sót/double-apply |
| History | Cursor thuộc tenant khác | Không đọc được |
| History | Cursor hết retention | Lỗi rõ + recovery path |
| Replay | Replay event cũ | Event ID giữ, delivery ID/chữ ký mới |
| Recovery | Snapshot ở watermark W, deltas W+1.. | State cuối hội tụ |
| Privacy | Replay event chứa field không được cấp quyền | Không rò dữ liệu |
| Callback security | URL private-IP hoặc redirect nguy hiểm | Provider từ chối |
| Resilience | Body cực lớn / nested sâu | Bounded resource usage |

### Test vector chữ ký

Provider nên công bố một test fixture có **secret thử nghiệm**, raw body bytes, signed timestamp, delivery ID và expected signature để consumer đối chiếu. Một test vector không chứa secret production giúp phát hiện lỗi do UTF-8, newline, dấu chấm phân cách hoặc hex encoding.

### Nên assert cả kết quả cuối

Một test webhook trả `204` là chưa đủ nếu mục tiêu là cập nhật ERP. E2E cần đợi worker (có deadline) và so resource version/state với source. Khi worker lỗi, test phải phân loại **ingest succeeded, apply failed**, không gộp thành HTTP delivery failure.

## 35. Fault injection: thử những điểm mất kết nối khó nhất

Một bài test resilience có thể mô phỏng lỗi có kiểm soát theo từng điểm:

~~~mermaid
sequenceDiagram
    participant O as Orders Source
    participant Q as Outbox / Sender
    participant R as Receiver
    participant I as Inbox DB
    participant E as ERP Worker
    O->>Q: Commit event
    Q->>R: Send signed webhook
    R->>I: Insert + COMMIT
    I-->>R: OK
    Note over R,Q: Drop HTTP ACK sau COMMIT
    Q->>R: Retry cùng event ID, delivery ID mới
    R->>I: Detect duplicate
    R-->>Q: 204
    E->>I: Claim event
    E->>E: Apply idempotently
~~~

Một ma trận cụ thể:

1. **Crash trước outbox commit:** business transaction không được ghi một nửa.
2. **Crash sau outbox commit trước publish:** publisher phục hồi và phát event.
3. **Sender timeout trước receiver:** retry có budget.
4. **Receiver commit inbox rồi mất HTTP ACK:** redelivery không nhân business effect.
5. **Receiver trả 204 trước DB commit (thiết kế sai):** test chứng minh có nguy cơ mất event.
6. **Worker apply ERP rồi crash trước mark processed:** replay không ghi trùng invoice/refund.
7. **Delivery out-of-order:** version guard hoặc ledger xử lý đúng.
8. **Subscription ngừng vài ngày:** retry, history/catch-up và cảnh báo phù hợp.
9. **Cursor expired:** full resync hoặc escalation, không silently skip.
10. **Key rotation khi có event pending:** delivery mới được ký đúng key còn hiệu lực.

**Không dùng sandbox chia sẻ để tấn công hoặc cố ý gây quá tải hạ tầng không được cho phép.** Fault tests cần môi trường/hook có kiểm soát, credential/test data riêng và quan sát đầy đủ.
## 36. Case study A: ERP offline lâu hơn thời gian retry

**Bối cảnh:** Orders Provider phát `order.confirmed` và `order.cancelled` cho ERP. Hợp đồng minh họa:

- Automatic retry window: 24 giờ.
- Event history retention: 7 ngày.
- ERP lưu `eventId` và applied resource version.
- ERP có quyền đọc history và authoritative `GET /orders/{id}`.
- Provider hỗ trợ snapshot nhất quán với change-stream watermark.

ERP bị sự cố 10 ngày. Khi hoạt động lại, hàng trăm orders đã đổi trạng thái; một phần event bị đánh dấu `EXHAUSTED`, một phần đã hết retention.

### Cách xử lý sai

~~~text
1. Receiver trở lại hoạt động
2. Gọi history với cursor cũ → 410 Gone
3. Bỏ cursor, bắt đầu nhận từ hiện tại
4. Đánh dấu "đồng bộ thành công"
~~~

Đây là **mất dữ liệu âm thầm**. ERP có thể giữ một order ở `pending` mặc dù Orders đã `cancelled` trong thời gian offline. Những nghiệp vụ dựa trên ERP như giao hàng hoặc đối soát có thể đưa ra quyết định sai.

### Quy trình khôi phục đúng theo capability đã có

~~~mermaid
flowchart TD
    A["Alert: ERP downtime 10 ngày"] --> B["Đưa webhook receiver về trạng thái nhận bền vững"]
    B --> C["Đọc last applied checkpoint"]
    C --> D["GET history → 410 Gone"]
    D --> E["Dừng những quyết định cần trạng thái chính xác"]
    E --> F["Lấy consistent snapshot + watermark W"]
    F --> G["Upsert ERP state idempotently"]
    G --> H["GET deltas sau W"]
    H --> I["Apply + commit checkpoint"]
    I --> J["So source vs ERP theo sample / toàn bộ scope cần thiết"]
    J --> K{"Có mismatch?"}
    K -->|"Có"| L["Investigate / reconcile / escalate"]
    K -->|"Không"| M["Bật lại workflow và giám sát lag"]
~~~

### Các điểm phải thận trọng

1. **Chưa thể kết luận mọi event lịch sử đã được áp** nếu chỉ dựng lại current state. Cần audit/ledger riêng cho nghĩa vụ nghiệp vụ phụ thuộc lịch sử.
2. Nếu snapshot trả data ở watermark W, event stream phải cung cấp mọi delta sau W; **không được tạo gap giữa hai pha**.
3. Worker nhận live webhooks trong lúc resync phải đưa vào inbox và xử lý bằng version guard; không cho event cũ ghi đè snapshot mới.
4. Không tự tạo một `order.confirmed` event giả để “bù lịch sử” ở provider.
5. Đối soát những trạng thái quan trọng như cancelled/refunded/paid theo authoritative API.
6. Ghi evidence: checkpoint cũ, cursor expired, snapshot W, số records, deltas và mismatches.
7. Sau hồi phục cần kiểm tra nguyên nhân offline, cấu hình alert và retry/recovery windows có phù hợp thực tế không.

### Kết luận case study A

**Recovery không phải “gửi lại tất cả”**. Khi lịch sử không còn, cần state reconciliation hoặc một nguồn ledger phù hợp. Nếu cả hai đều không có, phải thừa nhận **không thể khôi phục chính xác mọi thông tin đã mất** và escalates theo quy trình nghiệp vụ.

## 37. Case study B: URL callback bị lộ và có request giả mạo

**Bối cảnh:** Partner nhận webhook vào `https://partner.example.com/hooks/orders`. Một kẻ ngoài biết URL và gửi:

~~~http
POST /hooks/orders HTTP/1.1
Host: partner.example.com
Content-Type: application/json

{
  "eventId": "evt_fake_1",
  "eventType": "order.confirmed",
  "tenantId": "org_a",
  "resource": {"type": "order", "id": "ord_517", "version": 99},
  "data": {"status": "confirmed"}
}
~~~

Nếu receiver chỉ kiểm tra JSON schema và endpoint URL, payload có thể được xử lý như thật. Kẻ tấn công có thể thay trạng thái, kích hoạt chứng từ hoặc gây bất nhất trong ERP.

### Phương án review an toàn

- Request thiếu signature/timestamp/key ID hợp lệ → **không qua authentication**.
- Không xử lý payload hay side effect trước khi verify raw-body signature.
- Không tự chọn secret từ `tenantId` chưa xác minh.
- Sau chữ ký đúng, kiểm tra subscription owner, tenant và event type.
- Dùng event ID + resource version guard để chống replay/đến trễ.
- Với quyết định nghiệp vụ nhạy cảm, có thể tra authoritative API trước khi thực thi.
- Không log raw fake payload chứa dữ liệu nhạy cảm do attacker gửi.
- Giới hạn kích thước/rate callback và phát hiện signature failures tăng đột biến.

### Tình huống thứ hai: replay một request đã từng ký đúng

Kẻ tấn công không biết secret nhưng giữ được raw HTTP request cũ. Nếu gửi lại trong timestamp window, HMAC có thể **vẫn đúng**. Receiver cần unique event handling và có thể chặn cùng delivery ID; một event đã processed không được tạo lại hiệu ứng tài chính.

### Tình huống thứ ba: secret bị lộ

Nếu attacker lấy được secret, chữ ký đúng không còn là bằng chứng tin cậy tuyệt đối. Cần revoke/rotate key, điều tra các events được chấp nhận trong khoảng compromise, so với authoritative source và áp recovery/reconciliation. Không chỉ đổi endpoint URL rồi cho rằng đã xử lý được nguyên nhân.

### Kết luận case study B

**Webhook URL là địa chỉ giao hàng, không phải yếu tố xác thực.** Chữ ký, freshness, subscription/tenant authorization, idempotency và đối soát tạo thành các lớp bảo vệ bổ sung nhau.

## 38. Những ngộ nhận thường gặp trong thiết kế webhook

| Ngộ nhận | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| “Biết callback URL nghĩa là provider thật” | URL có thể bị đoán/lộ | Xác minh chữ ký hoặc kênh tin cậy |
| “HTTPS đủ để chứng minh người gửi” | Bất kỳ client nào cũng có thể dùng HTTPS | Message authentication và authorization |
| “Có HMAC thì không cần TLS” | Payload vẫn có thể bị đọc trên đường truyền | TLS + chữ ký theo nhu cầu |
| “HMAC ký JSON object, không cần raw body” | Re-serialization đổi bytes | Verify raw bytes đúng contract |
| “Chỉ so hash bằng `==` cũng được” | Có thể tạo khác biệt thời gian quan sát được | Constant-time compare phù hợp |
| “Timestamp hợp lệ nghĩa request chưa từng gửi” | Replay trong window vẫn hợp lệ | Event/delivery dedup |
| “Replay event cũ phải dùng timestamp cũ” | Signature sẽ quá hạn | Ký lại attempt với timestamp hiện tại |
| “`occurredAt` phải nằm trong replay window” | Event lịch sử có thể được giao lại hợp lệ | Tách event time với send time |
| “Key ID nào trong header cũng được” | Confused subscription / key lookup | Bind key vào subscription được xác minh |
| “Secret dùng chung cho tất cả tenants tiết kiệm hơn” | Một leak ảnh hưởng toàn hệ thống | Key isolation + rotation |
| “IP allowlist thay thế chữ ký” | Proxy/IP có thể thay đổi hoặc dùng chung | Defense-in-depth, không chỉ IP |
| “Đã verify callback URL thì có thể gửi tới mọi redirect” | SSRF/DNS rebinding | Validate destination tại connect, hạn chế redirect |
| “Nhận `204` nghĩa ERP đã xử lý xong” | Có thể chỉ commit inbox | Theo dõi applied state |
| “Trả `204` rồi mới lưu event sẽ nhanh hơn” | Crash có thể làm mất event | Durable commit trước ack |
| “Provider gửi đúng một lần là được” | Mất response dẫn tới duplicate | At-least-once + idempotency |
| “Dedup bằng delivery ID” | Retry/replay có attempt ID mới | Event ID và business effect key |
| “Event version lớn đến sau thì luôn đúng” | Delivery order không bảo đảm | Resource version + invariant |
| “Gap sequence luôn chứng minh mất event” | Stream có thể thưa/filter/partition | Hiểu sequence contract |
| “Không thấy gap nghĩa không mất event” | Có thể mất event không có sequence | Reconciliation/heartbeat |
| “Bị `503` cứ retry vô hạn” | Có thể gây storm, hết retention | Bounded backoff + DLQ |
| “`401` do receiver thì cứ gửi lại nhanh” | Có thể là key rotation/config sai | Alert, fix auth, replay sau |
| “Hết retry là sự kiện chắc chưa nhận” | ACK có thể bị mất sau inbox commit | Check receiver state/dedup |
| “Replay là tạo business event mới” | Sẽ nhân nghiệp vụ | Giữ event identity, tạo delivery mới |
| “Cursor opaque có thể dùng thay token” | Rò data khi cursor lộ | Authz từng request |
| “Lưu nextCursor trước rồi xử lý sau” | Crash có thể mất events | Durable ingest/applied checkpoints |
| “History hết hạn thì bắt đầu từ now” | Bỏ trạng thái trung gian âm thầm | Full resync/ledger/escalation |
| “Snapshot cuối đủ cho mọi nghiệp vụ” | Thiếu transaction history | Ledger/events theo nghĩa vụ |
| “Có snapshot và delta thì tự động không gap” | Cutoff có thể không nhất quán | Watermark atomic/overlap proof |
| “Đổi key xong có thể quên event đang retry” | Pending delivery có thể dùng key cũ | Rotation window + re-sign attempts |
| “Chỉ cần theo dõi delivery `2xx`” | Receiver có thể kẹt worker | Applied lag và reconciliation |
| “Sandbox pass là production chắc an toàn” | Tải, secrets, outages khác nhau | Controlled E2E/fault + runbooks |

## 39. Checklist review hợp đồng và triển khai webhook

### Thiết kế sự kiện và subscription

- [ ] Event type, version, ID scope và resource ID rõ.
- [ ] `eventId` giữ nguyên qua retry/replay; `deliveryId` phân biệt từng attempt.
- [ ] Dữ liệu event tối thiểu, không gửi PII/secret không cần thiết.
- [ ] Contract nói rõ at-least-once, ordering và delivery guarantees thực tế.
- [ ] Có nguồn authoritative để đối soát trạng thái hoặc ledger thích hợp.
- [ ] Subscription được giới hạn tenant/event types/scopes và có ownership verification.
- [ ] Callback URL validation, HTTPS, redirect/SSRF protections được kiểm thử.
- [ ] Event schemas/example payload/HTTP headers được version control.

### Xác minh nguồn và quản lý khóa

- [ ] Raw-body signature format được định nghĩa chính xác, có test vector.
- [ ] Timestamp, delivery ID và payload được ký/kiểm tra theo hợp đồng.
- [ ] Header duplicate/malformed/unsupported algorithm bị xử lý an toàn.
- [ ] Constant-time signature comparison, max body/header size được áp dụng.
- [ ] Secret/public key ràng buộc đúng subscription và environment.
- [ ] Có key rotation overlap, cutoff, revoke và incident response.
- [ ] Có replay window hữu hạn, clock skew policy và event-level dedup.
- [ ] TLS/mTLS/IP controls được dùng đúng vai trò, không lấy một lớp thay tất cả.
- [ ] Sau verify, event tenant/type/resource vẫn qua authorization và schema validation.

### Độ tin cậy của sender và receiver

- [ ] Business transaction và outbox event được ghi atomically hoặc có cơ chế bền vững tương đương.
- [ ] Sender có retry policy rõ, attempt cap, backoff/jitter và deadline.
- [ ] Trạng thái delivery và DLQ có thể tìm theo event/subscription.
- [ ] Receiver commit durable inbox **trước** khi trả `2xx`.
- [ ] Inbox có unique constraint theo scope event ID; xử lý duplicate an toàn.
- [ ] Business worker có idempotency ở nơi thực hiện side effect.
- [ ] Source resource version/sequence được dùng đúng để chống out-of-order.
- [ ] Không giả định ack HTTP chứng minh đã cập nhật ERP.
- [ ] Request size, callback latency, bulkhead và quotas được kiểm soát.

### Khôi phục thông báo bị bỏ lỡ

- [ ] Có event history/catch-up hoặc cơ chế recovery tương đương.
- [ ] Cursor có scope/filter/order/expiry rõ và mỗi lần đọc vẫn được authz.
- [ ] Ingest vs applied checkpoint được phân biệt và lưu bền vững.
- [ ] Replay giữ event ID nhưng có delivery ID/chữ ký attempt mới.
- [ ] Replay jobs có RBAC, audit, rate limits và tracking results.
- [ ] Khi cursor expired, client nhận lỗi rõ, không bỏ dữ liệu âm thầm.
- [ ] Có snapshot + delta **được ràng buộc watermark nhất quán** hoặc một quy trình resync được kiểm chứng.
- [ ] Có ledger/history riêng cho business effects không thể dựng từ snapshot cuối.
- [ ] Retention, recovery windows, SLA và incident escalation đã công bố.
- [ ] Có reconciliation định kỳ kể cả khi delivery nhìn có vẻ khỏe.

### Kiểm thử và vận hành

- [ ] Test signature đúng/sai, sửa body, timestamp quá hạn và key rotation.
- [ ] Test cross-tenant, callback SSRF, oversized body và dữ liệu nhạy cảm.
- [ ] Test outbox crash-before-publish, inbox crash-before-ack.
- [ ] Test ack lost after commit, duplicate/out-of-order deliveries.
- [ ] Test cursor pagination, checkpoint crash, history expired.
- [ ] Test replay và full resync giữa lúc vẫn có live events.
- [ ] Test ledger/state convergence sau lỗi, không chỉ HTTP status.
- [ ] Metrics/alerts cho outbox lag, delivery failures, inbox/apply lag và cursor expiry.
- [ ] Runbook phân công rõ provider/receiver/support; log đã redacted.
- [ ] Migration và event-schema evolution được kiểm tra với consumer cũ.

## 40. Tự luyện qua 20 tình huống

**A — Callback có URL bí mật.** Provider gửi webhook tới một URL khó đoán. Có thể bỏ chữ ký vì URL được giữ bí mật không?

**Gợi ý:** Không. URL có thể bị lộ; cần xác minh sender/message và xử lý quyền.

**B — JSON đổi khoảng trắng.** Provider ký raw body, proxy của receiver pretty-print JSON rồi verifier tính HMAC. Vì sao fail?

**Gợi ý:** Chữ ký dùng bytes gốc, JSON parse/serialize có thể thay byte.

**C — Gửi lại trong 2 phút.** Kẻ tấn công chép một request HMAC hợp lệ trong timestamp window 5 phút. Receiver cần gì ngoài timestamp check?

**Gợi ý:** Durable event/delivery dedup và idempotency của business effect.

**D — Replay sự kiện 10 ngày tuổi.** Provider ký lại attempt hôm nay nhưng `occurredAt` vẫn là 10 ngày trước. Có nên reject theo `occurredAt` không?

**Gợi ý:** Không nếu replay được phép; verify signed delivery timestamp và authorization, giữ event time đúng nghĩa.

**E — Hai tenants cùng provider.** Secret của org_a bị lộ. Có nên dùng secret chung cho org_b?

**Gợi ý:** Không. Isolate key theo subscription/tenant và môi trường.

**F — Inbox DB lỗi.** Handler verify chữ ký xong nhưng không thể commit inbox. Trả `204` để sender không retry có an toàn không?

**Gợi ý:** Không. Cần failure response theo contract để sender retry; không ack trước durable receipt.

**G — ACK bị mất.** Receiver commit event rồi gửi `204`, nhưng mạng làm mất ACK. Sender gửi lại. Làm sao tránh tạo hai hóa đơn?

**Gợi ý:** Dedup event ID và idempotency tại ledger/business handler, không chỉ delivery ID.

**H — Event version đảo thứ tự.** `order.cancelled v13` tới trước `order.confirmed v12`. Có nên ghi đè v13 bằng v12?

**Gợi ý:** Không; version guard/state policy và reconciliation.

**I — Sequence nhảy.** Receiver thấy 1056 rồi 1058. Có chắc mất 1057 không?

**Gợi ý:** Chỉ nếu provider cam kết sequence liên tiếp trong đúng stream và filter; nếu không cần đánh giá context.

**J — `410 Gone` từ event history.** SDK tự bỏ cursor và bắt đầu từ thời điểm hiện tại. Vấn đề?

**Gợi ý:** Bỏ mất events âm thầm; cần full resync, ledger hoặc escalation.

**K — Snapshot và log không cùng watermark.** Provider lấy snapshot mất 20 giây rồi trả sequence hiện tại; receiver đọc events sau sequence ấy. Có thể mất cập nhật không?

**Gợi ý:** Có. Snapshot/delta phải có consistent boundary hoặc thuật toán overlap được chứng minh.

**L — Hóa đơn từng giao dịch.** ERP cần chứng từ cho hai payment captures, nhưng chỉ có current order snapshot “paid”. Có đủ không?

**Gợi ý:** Không. Cần payment ledger/events lịch sử, snapshot cuối không đại diện từng capture.

**M — Key rotation.** Receiver đã chuyển key v2, nhưng sender replay event cũ với chữ ký v1 hết hiệu lực. Cách thiết kế đúng?

**Gợi ý:** Re-sign attempt bằng key hiện hành; rotation overlap/cutoff rõ.

**N — Provider trả `202` cho replay job.** Có thể kết luận events đã giao thành công chưa?

**Gợi ý:** Không. `202` chỉ nhận job; cần theo dõi job/attempt outcomes và receiver convergence.

**O — Cùng event ID, body khác.** Receiver đã lưu `evt_717`, lần sau nhận cùng event ID nhưng status khác. Bỏ qua im lặng hay cảnh báo?

**Gợi ý:** Contract/security anomaly; so logical payload identity/hash và điều tra.

**P — Cursor của tenant khác.** Token org_a dùng cursor do org_b tạo. Nếu cursor opaque khó đoán, API có được trả data org_b không?

**Gợi ý:** Không. Authz từng request và scope binding của cursor.

**Q — Replay hàng triệu events.** Đối tác hồi phục bằng cách tạo jobs replay không giới hạn, làm nghẽn các đối tác khác. Cơ chế thiếu?

**Gợi ý:** Per-tenant quota, bounded batch, concurrency, backpressure và recovery scheduling.

**R — Webhook delivery 2xx cao nhưng ERP lag.** Dashboard sender thấy 99,99% deliveries thành công. Có thể kết luận ERP đồng bộ không?

**Gợi ý:** Không. Đo inbox-to-applied lag, source watermark và reconciliation mismatch.

**S — Callback URL trỏ nội bộ.** Đối tác đăng ký URL tới IP private hoặc redirect tới metadata service. Rủi ro thuộc loại nào?

**Gợi ý:** SSRF ở sender; cần DNS/IP/redirect/egress protections và ownership checks.

**T — Sau 10 ngày offline.** Retry window 24 giờ, history 7 ngày, ERP cần current status và lịch sử capture. Cần những nguồn nào?

**Gợi ý:** State snapshot+delta cho trạng thái hiện tại; payment ledger/history cho từng capture; nếu thiếu nguồn cần escalation, không giả định replay đã đủ.

## Ghi nhớ

**Webhook an toàn không bắt đầu và kết thúc bằng một callback HTTP.** Cần phân biệt **business event, delivery attempt, durable receipt và business application**. Chữ ký HMAC hoặc cơ chế tương đương phải được xác minh trên dữ liệu đúng hợp đồng, trong một replay window hữu hạn, với khóa được ràng buộc subscription và có vòng đời rotation. HTTPS, authorization, giới hạn input và quản lý bí mật là các lớp bổ sung, không phải các lựa chọn thay thế tùy tiện.

**Webhook đáng tin không đồng nghĩa HTTP được gửi đúng một lần.** Outbox ở provider giảm nguy cơ mất event trước khi publish; retry và dead-letter giúp xử lý lỗi giao; durable inbox và idempotent business effects giúp receiver chịu được duplicate; version/sequence guard giúp xử lý out-of-order. `2xx` là acknowledgment theo hợp đồng, **không tự chứng minh ERP đã hoàn tất**.

Cuối cùng, **khôi phục thông báo bị bỏ lỡ phải là một phần của API contract**: lịch sử sự kiện, cursor/checkpoint, retention, replay có quyền và giới hạn, snapshot + delta nhất quán, đối soát authoritative state, cùng quy trình khi dữ liệu lịch sử đã hết hạn. Thiết kế tốt không che sự mất mát bằng cách bỏ checkpoint cũ; nó cho phép phát hiện gap, nêu giới hạn có thật và phục hồi **đúng dữ liệu, đúng quyền, không tạo lại tác động nghiệp vụ**.
