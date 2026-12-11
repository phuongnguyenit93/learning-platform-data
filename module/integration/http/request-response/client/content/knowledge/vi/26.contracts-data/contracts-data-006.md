# Version của API, media type và thay đổi schema tương thích

Một dịch vụ tích hợp đang gọi `GET /v1/orders/ORD-42`. Đối tác thông báo API mới thêm trường `discounts` vào JSON và chuẩn bị đổi `status` từ chuỗi `"PAID"` thành `"SETTLED"`. Client cũ có thể vẫn parse được JSON nếu Jackson bỏ qua thuộc tính lạ, nhưng liệu nó có còn hiểu đúng tình trạng thanh toán? Một thay đổi được quảng cáo là “không breaking” ở cấp cú pháp có thể trở thành lỗi nghiệp vụ nếu client chuyển một enum mới thành `null`, bỏ qua chiết khấu hay diễn giải ngày tháng theo múi giờ khác.

Bài học thuộc chương **Hợp đồng và dữ liệu** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Module hướng đến thiết kế HTTP client tin cậy, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, connection pooling, quan sát và kiểm thử mạng bất thường. Trọng tâm của bài là **API versioning, HTTP media type negotiation và đánh giá khả năng tương thích của request/response schema**, kết hợp thực hành JDK `HttpClient`, Spring `RestClient`/`WebClient` và Jackson để client không âm thầm chấp nhận dữ liệu không còn đúng nghĩa.

> **Bất biến của client:** Một HTTP 2xx chỉ chứng minh request thành công ở cấp HTTP. Chỉ coi kết quả **hợp lệ theo hợp đồng** khi media type, schema version, dữ liệu bắt buộc và các bất biến nghiệp vụ đều được kiểm tra. “JSON deserialize được” không đồng nghĩa “thay đổi tương thích”.

Các host `*.example`, payload, phiên bản và hạn mức là ví dụ. Không có một tiêu chuẩn chung buộc mọi REST API phải version bằng đường dẫn hay vendor media type; lựa chọn phải xuất phát từ hợp đồng cụ thể với provider.

## 1. API contract có ít nhất bốn lớp

Khi một HTTP client tích hợp hệ thống khác, “hợp đồng” không chỉ là tên các trường trong DTO. Có thể phân thành bốn lớp:

| Lớp | Cam kết của provider | Ví dụ vi phạm |
| --- | --- | --- |
| **HTTP transport/semantics** | Method, URI, status, redirect, timeout, caching, idempotency | GET đổi thành POST, 404 bị biến thành 200 |
| **Representation/media type** | `Content-Type`, `Accept`, charset/content coding | Trả HTML lỗi với `200 OK` thay cho JSON |
| **Data schema** | Tên trường, kiểu, required/optional/null, enum, container, validation | `orderId` là chuỗi đổi thành số, trường `total` biến mất |
| **Business semantics** | Tiền tệ, đơn vị, timezone, identity, trạng thái, completeness, side effects | `amount` đổi từ cents sang VND mà không đổi tên |

```mermaid
flowchart TD
    A["HTTP request của client"] --> B["URI + method + version negotiation"]
    B --> C["Response status + Content-Type"]
    C --> D["Parse JSON/XML/bytes theo contract version"]
    D --> E["Validate schema: fields/types/limits"]
    E --> F["Validate business invariants"]
    F --> G["Domain result hoặc typed contract error"]
    C -->|Media type không hợp lệ| H["Reject / negotiate explicitly"]
    D -->|Decode lỗi| H
    E -->|Schema lỗi| H
    F -->|Semantics không hỗ trợ| H
```

Mọi tầng có thể thất bại độc lập: TLS hoạt động đúng nhưng response trả sai media type; JSON hợp lệ nhưng thiếu field; field hiện diện đúng kiểu nhưng giá trị enum chưa được client hỗ trợ.

### Request contract và response contract là hai chiều khác nhau

Một client vừa **sinh request** gửi upstream, vừa **tiêu thụ response** từ upstream. Compatibility ở hai chiều thường bất đối xứng:

- Với **response**, provider có thể thêm field tùy chọn mà client cũ bỏ qua an toàn **nếu** nó không làm đổi ý nghĩa các field đang dùng.
- Với **request**, provider có thể chấp nhận thêm field từ client mới nhưng không thể đột ngột bắt tất cả clients cũ gửi field bắt buộc mới.
- Nếu provider bỏ bớt một enum value từng tồn tại hoặc đổi ý nghĩa status, client có thể sai dù shape JSON không đổi.
- Với callback/webhook, vai trò producer/consumer đảo chiều: ứng dụng của bạn có thể là producer dữ liệu cho downstream.

**Tính tương thích là quan hệ giữa hai phiên bản producer–consumer cụ thể**, không phải thuộc tính tuyệt đối của một file OpenAPI. Phải biết client thực tế gửi gì, đọc gì và dựa vào bất biến nào.

## 2. API version là lời hứa về behavior, không chỉ là một con số

Các API có thể công bố phiên bản theo nhiều cách:

| Chiến lược | Ví dụ | Ưu điểm | Rủi ro/điểm cần kiểm tra |
| --- | --- | --- | --- |
| URI path | `/v1/orders/42` vs `/v2/orders/42` | Rõ trong route/logs, dễ routing | URL, links, caches, clients phải đổi |
| Header riêng | `X-API-Version: 2026-12-01` | Giữ URI cố định | Proxy/cache cần tôn trọng header selection |
| Media type parameter | `Accept: application/vnd.acme.order+json;v=2` | Gắn version với representation | Negotiation/matching có thể phức tạp |
| Query parameter | `?api-version=2026-12-01` | Dễ thử nghiệm và quan sát | URL/caching/signature/redirect cần giữ param |
| Date-based | `Api-Version: 2026-12-01` | Rõ mốc hợp đồng được hỗ trợ | Date không bảo đảm thay đổi nhỏ hay lớn |
| Schema/feature negotiation | `Accept-Profile` hoặc capability header theo contract | Có thể tách profile và version | Không có behavior chung cho mọi provider |

Đừng tự trộn những cách trên. Nếu API quy định `/v2` thì thêm `Accept: ...;v=2` không làm nó “v2 hơn”; có thể tạo yêu cầu mâu thuẫn. Tài liệu provider phải giải thích **source of truth**, thứ tự ưu tiên, phiên bản mặc định và phản hồi khi client yêu cầu version không được hỗ trợ.

### Version trong URI và version của representation

```http
GET /v2/orders/ORD-42 HTTP/1.1
Host: orders.partner.example
Accept: application/json
```

Đường dẫn `/v2` định tuyến đến một thế hệ API. Response vẫn có thể là `application/json` thông thường, nếu provider không sử dụng vendor media types.

Một API khác chọn:

```http
GET /orders/ORD-42 HTTP/1.1
Host: orders.partner.example
Accept: application/vnd.partner.order+json;version=2
```

Ở đây media type/parameter dùng thương lượng **representation version**. Hai designs không tương đương nếu provider không cam kết vậy. Cùng một URI vẫn có thể trả hai representations khác nhau tùy `Accept`; HTTP cache phải được thiết kế để phân biệt chúng, ví dụ bằng `Vary: Accept` khi thích hợp.

### Semantic versioning không phải chuẩn bắt buộc cho HTTP APIs

Một provider dùng `v1/v2` hoặc `2026-12-01` không tự cam kết tuân theo SemVer. Kể cả provider có nhãn `1.5.0`, client phải đọc **compatibility policy** chính thức: trường nào được thêm không báo trước, enum có mở rộng hay không, thời gian hỗ trợ version cũ, vòng đời sunset và behavior khi dùng version hết hạn.

Không coi thay đổi “minor” là an toàn chỉ dựa vào số version. Compatibility cần được chứng minh bằng **consumer contracts, tests và migration plan**.

## 3. `Accept`, `Content-Type` và quá trình chọn representation

Hai header thường bị nhầm:

- Request `Accept`: client thông báo nó muốn **nhận** loại representation nào (và có thể ưu tiên).
- Request `Content-Type`: loại content **client đang gửi** trong request body.
- Response `Content-Type`: loại content **server thực sự trả**.
- `Content-Encoding`: content coding như gzip, không phải media type; có thể làm thay bytes trên wire nhưng không biến `application/json` thành loại dữ liệu khác.
- `Accept-Encoding`: thương lượng content coding, tách khỏi `Accept`.

### Ví dụ GET và POST

```http
GET /v2/orders/ORD-42 HTTP/1.1
Host: orders.partner.example
Accept: application/vnd.partner.order+json;version=2
Accept-Encoding: gzip
```

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.partner.order+json;version=2
Content-Encoding: gzip
Vary: Accept, Accept-Encoding
ETag: "order-v2-ORD-42-r8"

<gzip bytes mang representation JSON v2>
```

Với POST JSON:

```http
POST /v2/orders HTTP/1.1
Host: orders.partner.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: 7c849c8f-ea27-41ac-9939-48ef50003e2c

{"customerId":"CUS-1","currency":"VND","amountMinor":129000}
```

Server có thể chấp nhận request JSON và trả `application/json`, nhưng media type giống nhau **không chứng minh schema request/response giống nhau**; operation và version mới định nghĩa fields và semantics.

### Media type parameter và suffix `+json`

Media type có type/subtype và các parameters; ví dụ:

```text
application/json
application/problem+json
application/vnd.partner.order+json;version=2
application/vnd.partner.order+json;version=2;charset=utf-8
```

Suffix có cấu trúc `+json` cho biết representation dùng JSON syntax theo quy tắc structured syntax suffix. Nhưng điều đó **không** có nghĩa mọi vendor media type tự động hợp lệ với mọi DTO; client vẫn phải kiểm tra **subtype và version** đã cam kết.

Đừng viết `contentType.equals("application/json")` theo so sánh chuỗi nguyên văn rồi vô tình chặn `application/json;charset=UTF-8` hợp lệ. Với Spring dùng `MediaType`; với JDK, parse media type theo rules hoặc dùng một parser chuẩn của thư viện. **Không** dùng `startsWith("application/json")` để chấp nhận `application/json-malicious`.

### `Accept` có quality factors

```http
Accept: application/vnd.partner.order+json;version=2, application/json;q=0.5
```

Giá trị `q` biểu diễn mức ưu tiên representation có thể chấp nhận. Nếu application thực tế chỉ parse v2, **không quảng bá fallback `application/json`** cho server rồi chấp nhận âm thầm response schema v1. Chỉ gửi nhiều alternatives khi code **thực sự có parser/validator riêng** cho từng loại và business logic chấp nhận fallback.

### Vì sao phải kiểm tra response `Content-Type`?

Client gửi `Accept` không phải bảo chứng server luôn tuân thủ. Proxy/API gateway có thể trả HTML error page; provider có thể trả legacy XML với HTTP 200; một deploy lỗi có thể trả v1 dù client xin v2.

**Kiểm tra response theo thứ tự**:

1. HTTP status có đúng các statuses được contract cho phép không?
2. Response `Content-Type` có nằm trong danh sách media types/versions cho operation không?
3. Content coding/charset có hỗ trợ và đúng policy không?
4. Body có được đọc với size/deadline constraints trước parse không?
5. Schema và các bất biến nghiệp vụ của phiên bản đó có hợp lệ không?

Nếu HTTP 200 nhưng Content-Type sai, phân loại **upstream contract violation**; không tự deserialise vào DTO cũ rồi đoán.

## 4. `406 Not Acceptable`, `415 Unsupported Media Type` và lỗi gần giống

Các HTTP status mang nghĩa khác nhau:

| Status | Chủ yếu nói điều gì? | Cách xử lý trong outbound client |
| --- | --- | --- |
| `200/201` | Operation thành công; representation tùy contract | Vẫn validate media type/schema/business semantics |
| `204 No Content` | Không mang response content | Chỉ hợp lệ nếu operation cho phép no-body; không deserialize như JSON rỗng |
| `206 Partial Content` | Range response cho một phần representation | Không nhầm với “API v2 chỉ có một phần fields” |
| `400 Bad Request` | Request không hợp lệ, có thể là JSON/schema sai | Kiểm tra request generator/contract |
| `406 Not Acceptable` | Không có representation phù hợp negotiation hoặc server chọn không đáp ứng | Không đoán media type fallback; báo contract mismatch |
| `409 Conflict` | Xung đột trạng thái tài nguyên | Domain resolution/idempotency tùy contract |
| `412 Precondition Failed` | Header điều kiện như If-Match không thỏa | Xử lý version conflict, không gửi lặp mù |
| `415 Unsupported Media Type` | Request content format/coding không được hỗ trợ | Xem `Content-Type`/`Content-Encoding` của request |
| `422 Unprocessable Content` | Payload có syntax hợp lệ nhưng semantic content không xử lý được | Validation/business error theo contract |
| `426 Upgrade Required` | Server yêu cầu nâng giao thức | Không đồng nghĩa cần nâng API JSON schema |
| `429 Too Many Requests` | Rate limited | Backoff hữu hạn theo `Retry-After` và deadline |
| `500/502/503/504` | Server/gateway failure | Phân loại transport/service; không tự chuyển parser/version |

Thông thường **406 liên quan response content negotiation theo `Accept`**, còn **415 liên quan định dạng nội dung client gửi trong request**. Một API có thể dùng status khác cho version unsupported theo contract, nên phân loại dựa trên cả status và typed error code, không chỉ status.

### Request không có body thì `Content-Type` có cần thiết?

Với GET không có request content, thường **không cần** `Content-Type: application/json`. Header này mô tả body của request chứ không nói “tôi muốn JSON”. Muốn JSON response dùng `Accept`. Gắn Content-Type không cần thiết có thể khiến gateway hoặc policy server chọn nhánh bất ngờ.

### Problem Details vẫn là content có media type riêng

Một provider có thể gửi:

```http
HTTP/1.1 406 Not Acceptable
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://errors.example/problems/unsupported-version",
  "title": "Unsupported representation version",
  "status": 406,
  "detail": "Accepted versions are v1 and v2.",
  "code": "UNSUPPORTED_MEDIA_VERSION"
}
```

Không cố parse `application/problem+json` thành `OrderDto`. RFC 9457 Problem Details cho phép extension members như `code`, nhưng `code` là convention **của provider**, không thuộc tập fields chuẩn buộc phải có. Giới hạn body lỗi, không log nội dung raw và không tiết lộ token/cookie.

## 5. Phân loại thay đổi schema: additive chưa chắc là compatible

Một ma trận sơ bộ đối với **JSON responses** mà producer tạo, consumer đọc:

| Thay đổi ở provider response | Khả năng tương thích với consumer cũ | Vì sao |
| --- | --- | --- |
| Thêm field *optional* không đổi meaning fields cũ | **Thường có** nếu client bỏ qua unknown fields | Parser strict có thể từ chối field mới |
| Thêm field mới *required* nhưng chỉ trong response | Tùy client; output mới vẫn có dữ liệu cũ | Consumer có thể không quan tâm, nhưng deserializer/schema strict vẫn có thể fail |
| Xóa field mà client đang yêu cầu | **Breaking** | Client mất dữ liệu/validation |
| Đổi field từ required sang đôi lúc vắng mặt | **Breaking đối với client cần field** | Missing không thể coi là value hợp lệ |
| Đổi `null` sang absent hoặc ngược lại | **Tùy contract, thường breaking** | Null/absent/default có thể khác semantics |
| Đổi chuỗi thành số | **Breaking** | `"42"` khác JSON number `42` |
| Đổi `integer` thành `number`/decimal | **Tùy, có nguy cơ breaking** | Precision, overflow, coercion |
| Thêm enum value | **Có thể breaking** với closed enum/exhaustive switch | Unknown value làm exception/null hoặc default sai |
| Đổi tên property | **Breaking** nếu không giữ alias/old field | Deserialization mapping |
| Đổi unit `amountMinor` từ cents sang units | **Breaking về semantics** dù type giữ nguyên | Sai số tiền |
| Đổi định dạng datetime/timezone | **Có thể breaking** | Mất offset, parse failure, ambiguity |
| Thay đổi order của array | Tùy contract | Nếu thứ tự có nghĩa nghiệp vụ sẽ breaking |
| Đổi thứ tự properties JSON object | Thường không breaking | JSON object member order không mang semantics chung |
| Bỏ phần tử enum đã được dùng | Thường breaking với clients gửi/dự đoán value đó | Business behavior thay đổi |
| Thêm pagination / đổi terminal metadata | Có thể breaking | Client dừng sớm, bỏ sót records |
| Đổi status mapping (200 ↔ 204 ↔ 404) | Có thể breaking | Client branch theo status |
| Đổi `Content-Type` sang vendor media type | Có thể breaking | Client allowlist/parser không hỗ trợ |

Các bảng đánh giá trên **không phải thuật toán tự động đảm bảo**. Tương thích phải xét consumer assumptions, validation policy, database downstream, caching, authorization và việc client có chịu được thay đổi đó hay không.

### Ma trận đối với request schema

Với dữ liệu client gửi cho provider, chiều tương thích đảo ngược:

| Provider thay đổi khả năng nhận request | Client cũ có bị ảnh hưởng không? |
| --- | --- |
| Chấp nhận thêm optional request field | Thường không, client cũ không gửi |
| Đột ngột **bắt buộc** field `customerRegion` | Breaking cho client cũ thiếu field |
| Cho phép enum request mới, giữ enums cũ | Thường không làm hỏng client cũ |
| Từ chối enum request cũ | Breaking |
| Thắt constraint từ 1000 ký tự xuống 100 | Có thể breaking với request cũ hợp lệ |
| Nới constraint (max length, allowed formats) | Thường thuận chiều, nhưng server behavior vẫn cần kiểm tra |
| Đổi request media type/charset | Breaking nếu client không đổi |
| Đổi semantics idempotency/retry | Potentially severe breaking dù JSON shape không đổi |

Đừng dùng một chữ “backward compatible” mà không chỉ rõ: **client phiên bản nào** tiếp tục gửi request thành công? **consumer nào** tiếp tục đọc response đúng nghĩa?

### Wire compatibility không đồng nghĩa business compatibility

Ví dụ provider đổi status:

```json
{"orderId":"ORD-42","status":"PAID"}
```

sang:

```json
{"orderId":"ORD-42","status":"SETTLED"}
```

Cả hai đều là JSON string hợp lệ, nhưng client cũ có thể tính doanh thu chỉ khi `status.equals("PAID")`. Nếu không cập nhật logic, tổng tiền sau migration giảm về 0 dù HTTP 200 và parser không ném lỗi. **Thay đổi enum phải được review theo use case**, không chỉ schema checker.


## 6. Optional, required, `null` và omitted field: cùng JSON nhưng nghĩa khác

Một trong những lỗi tinh vi nhất khi phát triển API client là đánh đồng ba trạng thái:

```json
{"orderId":"ORD-42"}
```

```json
{"orderId":"ORD-42","discount":null}
```

```json
{"orderId":"ORD-42","discount":0}
```

Đối với JSON, đây là **ba representations khác nhau**. Chúng có thể cùng biểu diễn “không có giảm giá” trong *một* contract cụ thể, nhưng có thể mang ba ý nghĩa khác:

| Trạng thái | Ý nghĩa có thể có | Điều client không được tự suy |
| --- | --- | --- |
| Field bị omitted | Chưa biết, không được phép xem, chưa hỗ trợ ở phiên bản này | Không mặc định 0/false nếu business không định nghĩa |
| Field có `null` | Giá trị chưa xác định/không áp dụng/được xóa tùy operation | Không đồng nghĩa omitted trong mọi API |
| Field có `0` | Giá trị biết chắc bằng không | Không đồng nghĩa unknown |
| Field có `[]` | Danh sách xác nhận rỗng | Không đồng nghĩa nguồn timeout |
| Field có `false` | Một kết luận boolean tường minh | Không đồng nghĩa không trả field |

Một API thống kê tồn kho đổi từ `{"available":false}` sang `{"available":null}` có thể là thay đổi đúng về nghiệp vụ “không biết tồn kho”, nhưng client cũ dùng `boolean available` primitive có thể lỗi hoặc nhận giá trị mặc định sai. Đây là **breaking đối với consumer cũ**, dù cú pháp JSON hợp lệ.

### Request create, update và PATCH có semantics khác nhau

Không mang quy tắc `null`/omitted của response áp thẳng lên request:

- Trong `POST /orders`, thiếu `discount` có thể nghĩa “dùng mặc định”; `"discount":null` có thể bị từ chối.
- Trong một `PUT` thay thế toàn bộ resource, omission có thể có semantics khác với PATCH.
- Với **JSON Merge Patch** (media type `application/merge-patch+json`), RFC 7396 định nghĩa `null` để **loại bỏ member** khỏi target trong nhiều trường hợp; omitted nghĩa là không thay đổi member đó. Một API dùng JSON Patch (`application/json-patch+json`) lại có thao tác op/path riêng.
- Một partial update tự xây dựng bằng `application/json` **không tự động** tuân JSON Merge Patch; phải theo contract của provider.

Do đó một thay đổi từ “optional field có thể omitted” thành “bắt buộc gửi null” thường không tương thích với clients cũ.

### Đừng dùng primitive khi trạng thái UNKNOWN có nghĩa nghiệp vụ

```java
// Không đủ biểu diễn UNKNOWN nếu provider có thể omitted/null.
record StockView(String sku, boolean inStock, int quantity) {}
```

Thiết kế an toàn hơn là dùng typed domain state và validation:

```java
enum Availability {
    IN_STOCK,
    OUT_OF_STOCK,
    UNKNOWN
}

record StockResult(
        String sku,
        Availability state,
        Integer quantity) {

    StockResult {
        if (sku == null || sku.isBlank() || state == null) {
            throw new IllegalArgumentException("Invalid stock result");
        }
        if (state == Availability.UNKNOWN && quantity != null) {
            throw new IllegalArgumentException(
                    "Unknown stock must not claim a quantity");
        }
    }
}
```

Thậm chí `Integer` nullable cũng không đủ phân biệt **absent** và **explicit null** nếu semantics yêu cầu; lúc đó dùng presence wrapper/JSON tree/record of patch operations, hoặc deserializer có thông tin field-present.

## 7. Enum mở và enum đóng: thêm giá trị có breaking hay không?

Enum là một ví dụ rõ của sự khác biệt giữa **syntactic tolerance** và **semantic safety**.

Giả sử:

```json
{
  "orderId": "ORD-42",
  "paymentStatus": "PAID"
}
```

Trong v2, provider bổ sung `"PARTIALLY_REFUNDED"` và `"CHARGEBACK_PENDING"`. Một Java client dùng:

```java
enum PaymentStatus {
    UNPAID, AUTHORIZED, PAID, REFUNDED
}
```

Khi deserialize string mới, Jackson có thể ném exception theo cấu hình mặc định. Điều này **tốt hơn** việc lặng lẽ coi `CHARGEBACK_PENDING` là `UNPAID` hay `PAID` và tạo một quyết định thanh toán sai.

### Hai chiến lược tương thích có điều kiện

**Chiến lược 1 — Closed enum, fail fast.** Áp dụng khi mọi giá trị phải được hiểu chính xác để xử lý tiền, quyền truy cập, giao dịch hoặc trạng thái bất biến. Server thêm enum value là **breaking** cho những consumers đó; cần version mới hoặc phối hợp triển khai.

**Chiến lược 2 — Open enum có UNKNOWN.** Áp dụng khi consumer có thể hiển thị giá trị thô/ghi nhận dữ liệu mới mà không thực hiện hành động nguy hiểm:

```java
import com.fasterxml.jackson.annotation.JsonEnumDefaultValue;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

enum PaymentStatus {
    UNPAID,
    AUTHORIZED,
    PAID,
    REFUNDED,

    @JsonEnumDefaultValue
    UNKNOWN
}

ObjectMapper mapper = new ObjectMapper()
        .enable(DeserializationFeature
                .READ_UNKNOWN_ENUM_VALUES_USING_DEFAULT_VALUE);
```

Tùy chọn này có thể ánh xạ một giá trị enum không nhận diện được sang `UNKNOWN`, nhưng **không tạo semantics nghiệp vụ** cho giá trị đó. Không dùng đoạn mã tiếp theo kiểu `if (status != PAID) chargeAgain()`: `UNKNOWN` không phải bằng chứng đã/chưa thanh toán.

Nếu cần preserve nguyên giá trị ngoài enum:

```json
{
  "paymentStatus": "CHARGEBACK_PENDING",
  "paymentStatusClass": "UNKNOWN_TO_CLIENT"
}
```

Client có thể lưu raw string có giới hạn/ký tự an toàn và đưa nó vào observability có kiểm soát, nhưng **không** dùng raw upstream string làm metric label trực tiếp vì high cardinality và khả năng chứa dữ liệu nhạy cảm.

### Thêm enum trong request khác với thêm enum trong response

Một provider **chấp nhận** thêm giá trị enum mới trong request thường không làm hỏng client cũ vẫn gửi giá trị cũ. Nhưng provider **trả** giá trị mới trong response có thể làm client cũ hỏng. Hai bên producer/consumer cần có hợp đồng open vs closed enum ở từng field và từng hướng dữ liệu.

## 8. OpenAPI, JSON Schema và mức độ strict của client

Một API được đặc tả bằng OpenAPI giúp mô tả operation, request, response, media types và schema, nhưng tệp OpenAPI chỉ là **đặc tả**: cần contract testing để xác minh server thực sự phát hành đúng dữ liệu và clients xử lý đúng.

### Ví dụ request/response schema cho v2

Ví dụ cấu trúc OpenAPI 3.1 rút gọn:

```yaml
openapi: 3.1.0
info:
  title: Partner Order API
  version: "2.0.0"
paths:
  /v2/orders/{orderId}:
    get:
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Order details
          content:
            application/vnd.partner.order+json;version=2:
              schema:
                $ref: "#/components/schemas/OrderV2"
        "404":
          description: Not found
components:
  schemas:
    OrderV2:
      type: object
      required: [orderId, paymentStatus, amountMinor, currency]
      properties:
        orderId:
          type: string
          minLength: 1
        paymentStatus:
          type: string
          enum: [UNPAID, AUTHORIZED, PAID, REFUNDED]
        amountMinor:
          type: integer
          minimum: 0
        currency:
          type: string
          pattern: "^[A-Z]{3}$"
        discountMinor:
          type: [integer, "null"]
          minimum: 0
        createdAt:
          type: string
          format: date-time
```

Một số điểm cần hiểu:

- `required` nghĩa là **member phải có mặt**, không tự động nghĩa không thể có `null` nếu schema cho phép null.
- `discountMinor` không nằm trong `required`, nên có thể omitted; giá trị nếu xuất hiện theo schema phải integer hoặc null.
- Với **OpenAPI 3.1**, schema tương thích JSON Schema 2020-12 ở phần liên quan và có thể dùng `type: [integer, "null"]`. **OpenAPI 3.0** thường dùng `nullable: true`; không copy nhầm giữa versions như thể chúng giống hệt nhau.
- `format: date-time` mô tả kỳ vọng định dạng, nhưng mức độ xác nhận `format` khi chạy JSON Schema validator còn phụ thuộc implementation/cấu hình. Phải có test parse timestamp thật.
- Nếu dùng `additionalProperties: false` với object, việc thêm field response mới có thể khiến schema cũ **không chấp nhận được**. Nếu chọn extensible schema, phải bảo đảm logic và các yêu cầu bảo mật vẫn chặt.

### `additionalProperties` và khả năng mở rộng

Có hai thái cực:

1. **Strict wire decoder:** reject mọi unknown field. Lợi ích là phát hiện contract drift, nhưng làm những field additive gây lỗi runtime và yêu cầu phối hợp release.
2. **Tolerant wire decoder + strict domain validation:** bỏ qua unknown fields cho các response cho phép mở rộng, **nhưng** kiểm tra chặt required fields, types, ranges, enums quan trọng và business invariants.

Cách thứ hai thường giúp client tích hợp thực tế bền hơn, miễn là không nhầm “bỏ qua field lạ” thành “tự động chấp nhận thay đổi semantics”.

Một ví dụ với Jackson:

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

ObjectMapper tolerantWireMapper = new ObjectMapper()
        .disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);

// Đặt ranh giới strict ở bước validate sau parse.
// Tránh cấu hình coercion dễ dãi cho số tiền, ID hoặc boolean.
```

Đừng mặc định `FAIL_ON_UNKNOWN_PROPERTIES=false` nghĩa là `"amountMinor":"1000"` sẽ bị từ chối. Một số Jackson configurations cho phép **coercion kiểu**; muốn chặn cần test và cấu hình coercion/ranges theo schema. Với số tiền, ưu tiên integer minor units hoặc `BigDecimal` cùng currency/scale rõ ràng, không dùng `double` để làm tròn tài chính.

### Compatibility của schema cần xét cả ranh giới bảo mật

Một field mới `internalNotes` hoặc `customerEmail` có thể chỉ là additive ở wire level, nhưng làm lộ PII nếu DTO serializer của gateway sau đó trả nguyên upstream payload ra caller. “Tolerant reader” không phải giấy phép forward unknown fields. **Ánh xạ có chủ đích** từ wire DTO sang domain DTO rồi sang public response để giữ data minimization và access control.

## 9. Không phải thay đổi schema nào cũng phải nâng major version

Cần phối hợp **contract test** và **migration policy** thay vì version churn cho mọi field nhỏ. Một kế hoạch release thường phân nhóm:

| Nhóm thay đổi | Ví dụ | Hướng thực hiện |
| --- | --- | --- |
| Additive an toàn | Thêm `description?` response, clients bỏ qua field lạ | Có thể giữ version nếu policy cho phép |
| Additive có risk | Thêm enum `CHARGEBACK_PENDING`, client switch exhaustive | Đánh giá consumer impacts; có thể cần opt-in/version |
| Breaking request | Bắt buộc `customerRegion` | Ra v2/default có transition/compat adapter |
| Breaking response | Xóa/đổi tên `amountMinor` | Migrate consumers trước rồi ngừng v1 |
| Breaking semantics | Giữ field `amount` nhưng đổi currency/unit | Phải công bố version/field mới; tránh âm thầm |
| Breaking operation behavior | GET cũ trả list đủ, GET mới trả cursor bắt buộc | Cần client migration; đừng coi chỉ là đổi schema |
| Security hardening | Chặn dữ liệu cross-tenant trước đây bị rò | Có thể cần thay ngay theo incident policy, không hứa duy trì insecure behavior |
| Bug fix | Sửa giá trị sai chuẩn | Có thể thay behavior mà không tăng version, nhưng ảnh hưởng clients phải được điều tra |

Một API version mới không tự đảm bảo an toàn; nếu trong v2 server đổi semantics của cùng field theo từng feature flag mà không công bố, client vẫn có thể sai. Trong bất kỳ version nào, giữ **contract của một operation nhất quán** cho tất cả server instances được load balancer chọn, hoặc có cơ chế negotiation/feature discovery minh bạch.

### Cần ghi contract delta rõ ràng

Ví dụ changelog hữu ích:

```text
Order API v1 -> v2:
- Required response field totalCents renamed to amountMinor.
- currency remains ISO 4217 code.
- paymentStatus now includes PARTIALLY_REFUNDED.
- createdAt requires RFC 3339 timestamp including offset.
- v2 response: application/vnd.partner.order+json;version=2.
- v1 request path remains /v1/orders/{id} through announced sunset.
- 404/429 error bodies now use application/problem+json.
Client migration actions:
  1. Add v2 DTO, parser and business validation.
  2. Add UNKNOWN state handling or reject unsafe unknown statuses.
  3. Verify amount and date semantics.
  4. Canary v2; only then remove v1 code after support window.
```

Đừng dùng dòng changelog “thêm các thay đổi nhỏ” thay cho một **field-level diff** mà client owners có thể test.

## 10. Bài toán tương thích vượt ngoài JSON object

Ngoài thêm/xóa field, phải kiểm tra cả cách **chọn và diễn giải resource**:

| Diện thay đổi | Ví dụ | Nguy cơ |
| --- | --- | --- |
| URI/id | `/orders/{numericId}` → `/orders/{uuid}` | Parser/URL encoding và cache keys |
| Pagination | Response mới có `nextCursor`, pageSize nhỏ hơn | Client tưởng trang 1 là toàn bộ dữ liệu |
| Sorting | Từ createdAt DESC sang ID ASC | Pagination offset bị trùng/bỏ sót |
| HTTP codes | 200 empty → 404 resource absent | Logic null/error khác |
| Timestamps | `2026-12-11T09:00:00Z` → local time thiếu offset | Lỗi múi giờ/đối soát |
| Amounts | Decimal units, minor units, precision | Giao dịch sai số tiền |
| Localization | Name/description theo `Accept-Language` | Cache cần `Vary` và scope |
| Content coding | identity → gzip | Kiểm tra decoded size, không nhầm media type |
| Error contract | string error → Problem Details | Error mapping và retry policy |
| Authentication | Scope/token audience thay đổi | 401/403; không fallback sang token khác |
| Idempotency | POST v2 yêu cầu key hoặc đổi semantics khi timeout | Nguy cơ duplicate side effects |
| Date/version preconditions | ETag/If-Match được thêm để cập nhật | 412 là version conflict, không retry vô điều kiện |
| Rate limiting | `429 Retry-After` hoặc quota theo version | Retry amplification/bulkhead |
| Empty/null data | `items=[]` vs `items=null` | Sai đánh giá kết quả đầy đủ |
| Status transitions | `AUTHORIZED → PAID → REFUNDED` thay state machine | Logic terminal/retry không còn đúng |

**Version của media type không thay thế việc xác minh vòng đời request.** Một client nâng DTO nhưng vẫn dùng token scope cũ, retry POST không idempotent hoặc không duyệt hết pagination vẫn không trở thành client “tương thích v2”.


## 11. JDK `HttpClient`: yêu cầu v2 và xác nhận media type trước khi parse

JDK `HttpClient` xử lý kết nối TCP/TLS, HTTP/1.1/HTTP/2, timeouts và response body handlers; nó **không tự biết** thế nào là Order API v2 hợp lệ. Tầng client phải kiểm tra selected representation, giới hạn body, deserialize và validate domain model.

Ví dụ Java 17+ với Jackson 2.x. Ta định nghĩa DTO nghiêm ngặt cho thông tin tài chính:

```java
import java.util.Objects;

enum OrderPaymentStatus {
    UNPAID, AUTHORIZED, PAID, REFUNDED
}

// Wrapper Long giúp phân biệt missing/null với số 0.
// Domain contract v2 không chấp nhận unknown payment enum.
record OrderV2(
        String orderId,
        OrderPaymentStatus paymentStatus,
        Long amountMinor,
        String currency) {

    OrderV2 {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Missing orderId");
        }
        Objects.requireNonNull(paymentStatus, "paymentStatus");
        Objects.requireNonNull(amountMinor, "amountMinor");
        if (amountMinor < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        if (currency == null || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currency");
        }
    }
}
```

**Lưu ý:** Regular expression `[A-Z]{3}` chỉ kiểm tra hình dạng mã currency. Nếu nghiệp vụ yêu cầu đúng ISO 4217 code đang hoạt động, cần validate qua danh sách/khả năng hỗ trợ phù hợp; không phải mọi chuỗi ba chữ cái đều là currency hợp lệ.

### Reader với Content-Type/version allowlist

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Locale;

final class JdkOrderV2Client {
    private static final String TYPE =
            "application/vnd.partner.order+json;version=2";
    private static final int MAX_BYTES = 512 * 1024;

    private final HttpClient http;
    private final ObjectMapper mapper;

    JdkOrderV2Client(HttpClient http) {
        this.http = http;
        this.mapper = new ObjectMapper()
                .disable(DeserializationFeature
                        .FAIL_ON_UNKNOWN_PROPERTIES);
        // Cố ý KHÔNG bật READ_UNKNOWN_ENUM_VALUES_AS_NULL hay
        // mapping UNKNOWN thành một trạng thái thanh toán mặc định.
    }

    OrderV2 getOrder(URI approvedUri)
            throws IOException, InterruptedException {
        if (!"https".equalsIgnoreCase(approvedUri.getScheme())
                || !"orders.partner.example".equalsIgnoreCase(
                        approvedUri.getHost())
                || approvedUri.getPort() != -1 && approvedUri.getPort() != 443
                || !approvedUri.getPath().startsWith("/v2/orders/")) {
            throw new IllegalArgumentException("Unapproved API origin");
        }

        HttpRequest request = HttpRequest.newBuilder(approvedUri)
                .GET()
                .header("Accept", TYPE)
                .header("Accept-Encoding", "identity")
                .timeout(Duration.ofSeconds(5))
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            int status = response.statusCode();
            if (status != 200) {
                // 406/415/401/404/429 và 5xx được phân loại
                // ở error mapping riêng, không parse thành OrderV2.
                throw new IOException(
                        "Order v2 API returned HTTP " + status);
            }

            List<String> contentTypes = response.headers()
                    .allValues("Content-Type");
            if (contentTypes.size() != 1
                    || !canonicalV2Type(contentTypes.get(0))) {
                throw new IOException(
                        "Unexpected order v2 media type");
            }

            String contentEncoding = response.headers()
                    .firstValue("Content-Encoding").orElse("identity");
            if (!"identity".equalsIgnoreCase(contentEncoding)) {
                throw new IOException(
                        "Unsupported content encoding for this reader");
            }

            long declaredLength = response.headers()
                    .firstValueAsLong("Content-Length").orElse(-1L);
            if (declaredLength > MAX_BYTES) {
                throw new IOException("Order body announced too large");
            }

            byte[] bytes = readBounded(body, MAX_BYTES);
            try {
                return mapper.readValue(bytes, OrderV2.class);
            } catch (IllegalArgumentException badContract) {
                throw new IOException(
                        "Invalid order v2 business fields", badContract);
            }
        }
    }

    private static boolean canonicalV2Type(String received) {
        // Parser HẸP theo canonical format mà provider đã cam kết.
        // Production dùng parser MediaType tuân RFC, không chỉ so khớp
        // chuỗi nếu provider có thể trả equivalent parameter forms.
        String normalized = received.toLowerCase(Locale.ROOT)
                .replaceAll("\\s*;\\s*", ";");
        return normalized.equals(TYPE);
    }

    private static byte[] readBounded(InputStream body, int max)
            throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        int n;
        while ((n = body.read(buffer)) != -1) {
            if (n > max - output.size()) {
                throw new IOException("Order response body exceeds cap");
            }
            output.write(buffer, 0, n);
        }
        return output.toByteArray();
    }
}
```

Và transport được reuse thay vì tạo cho từng GET:

```java
HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

var orders = new JdkOrderV2Client(http);

// approved URI được build từ cấu hình, orderId đã được encode
// như path segment phù hợp, không ghép raw user input.
var order = orders.getOrder(
        URI.create("https://orders.partner.example/v2/orders/ORD-42"));
```

### Những giới hạn quan trọng của ví dụ

- Hàm `canonicalV2Type` **cố ý strict** theo canonical representation của provider. Một header hợp lệ với quoted parameter, parameter order khác hoặc `charset` bổ sung có thể bị từ chối; để hỗ trợ các dạng tương đương, cần **media type parser đúng chuẩn**, kiểm tra subtype và parameters **không phụ thuộc thứ tự** như Spring `MediaType.parseMediaType` ở mục 12.
- Chỉ cho phép host/path/HTTPS đã phê duyệt; code minh họa chưa bao phủ DNS rebinding/SSRF, Unicode hostname, redirect chain, TLS/proxy trust policy và mọi cách percent-encoding. Tầng egress policy vẫn bắt buộc.
- `HttpRequest.timeout` với `BodyHandlers.ofInputStream()` **không phải bằng chứng deadline tuyệt đối cho toàn bộ `read()` của ứng dụng**. Cần read-progress timeout, cancellation và operation deadline phù hợp.
- Giới hạn byte áp cho stream mà JDK trả; phải kiểm tra stack có transparent decompression hay không. Với gzip/br, cần cap decoded bytes riêng, không chỉ Content-Length.
- Jackson bỏ qua unknown fields có chủ đích, nhưng **không** bỏ qua required business fields. `Long` wrapper và constructor kiểm tra missing/null/negative; unknown enum vẫn bị từ chối.
- Một DTO parse đúng vẫn cần kiểm tra `orderId` có đúng ID yêu cầu và thuộc đúng account không; version validation không thay authorization/identity validation.
- `IOException` trong ví dụ là hình thức đơn giản để làm rõ fail-closed; trong production nên dùng các typed exceptions như `ContractMismatchException`, `UpstreamTransportException`, `UnsupportedMediaVersionException` và `DomainValidationException` để retry policy không phụ thuộc error text.

Đây không phải ví dụ “chịu được mọi response” — nó chứng minh client **chỉ nhận chính representation mà code biết hiểu**, không tự rơi về v1 khi 406 hoặc 200 trả schema lạ.

## 12. Spring `RestClient`: dùng `MediaType` để thương lượng version rõ ràng

Spring Framework 6.1+ cung cấp `RestClient`, cho phép cấu hình `Accept` và xử lý response bằng `exchange(...)` trước khi deserialize. Với media type parameter, dùng `MediaType.parseMediaType(...)` thay vì so khớp Content-Type nguyên chuỗi.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Locale;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

final class SpringOrderV2Client {
    private static final MediaType REQUESTED =
            MediaType.parseMediaType(
                    "application/vnd.partner.order+json;version=2");
    private static final int MAX_BODY_BYTES = 512 * 1024;

    private final RestClient rest;
    private final ObjectMapper mapper;

    SpringOrderV2Client(RestClient rest, ObjectMapper mapper) {
        this.rest = rest;
        this.mapper = mapper;
    }

    OrderV2 getOrder(String approvedOrderId) {
        return rest.get()
                .uri(uriBuilder -> uriBuilder
                        .path("/v2/orders/{id}")
                        .build(approvedOrderId))
                .accept(REQUESTED)
                .exchange((request, response) -> {
                    int status = response.getStatusCode().value();
                    if (status != 200) {
                        throw new IOException(
                                "Unexpected upstream status: " + status);
                    }

                    MediaType received =
                            response.getHeaders().getContentType();
                    if (!isSupportedV2(received)) {
                        throw new IOException(
                                "Upstream returned unsupported media type");
                    }

                    String coding = response.getHeaders()
                            .getFirst("Content-Encoding");
                    if (coding != null
                            && !coding.equalsIgnoreCase("identity")) {
                        throw new IOException(
                                "Unexpected compressed representation");
                    }

                    long length = response.getHeaders().getContentLength();
                    if (length > MAX_BODY_BYTES) {
                        throw new IOException(
                                "Declared response body too large");
                    }

                    byte[] bytes;
                    try (InputStream body = response.getBody()) {
                        bytes = limited(body, MAX_BODY_BYTES);
                    }

                    OrderV2 order = mapper.readValue(bytes, OrderV2.class);
                    if (!approvedOrderId.equals(order.orderId())) {
                        throw new IOException(
                                "Unexpected resource identity in response");
                    }
                    return order;
                });
    }

    private static boolean isSupportedV2(MediaType media) {
        return media != null
                && "application".equalsIgnoreCase(media.getType())
                && "vnd.partner.order+json"
                        .equalsIgnoreCase(media.getSubtype())
                && "2".equals(media.getParameter("version"));
    }

    private static byte[] limited(InputStream input, int cap)
            throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream(8192);
        byte[] buffer = new byte[8192];
        int n;
        while ((n = input.read(buffer)) != -1) {
            if (n > cap - output.size()) {
                throw new IOException("Response body exceeds cap");
            }
            output.write(buffer, 0, n);
        }
        return output.toByteArray();
    }
}
```

Ở đây `isSupportedV2(...)` kiểm tra **type, subtype và `version` parameter**, không chỉ `MediaType.isCompatibleWith`: phương thức compatibility của media types có thể chỉ quan tâm wildcards/type/subtype và **không đủ để chứng minh version parameter**.

### Cấu hình transport một lần

```java
RestClient rest = RestClient.builder()
        .baseUrl("https://orders.partner.example")
        // .requestFactory(...) gắn transport có TLS, proxy,
        // connection pool, connect/read timeouts đúng SLA.
        .build();
```

Khi dùng `exchange((request,response) -> ...)`, callback chịu trách nhiệm xử lý HTTP status và body; không mặc định status handlers từ `retrieve()` sẽ áp dụng như trước. Với `406` hay `415` cần phân loại và đọc error body có cap riêng nếu thực sự cần, **không** cố parse thành `OrderV2`.

Ví dụ chọn chỉ một approved order ID từ nghiệp vụ. Trong production, thêm validation path segment/identity, auth scope và chính sách redirects, không cho caller cung cấp URL tuyệt đối ngoài allowlist. **Không** cấu hình `Accept: */*` chỉ để upstream “khỏi trả 406”; như vậy client dễ nhận schema mà mình không hiểu.

### Spring HTTP message converters không tự làm contract QA

`RestClient.retrieve().body(OrderV2.class)` có thể gọi `HttpMessageConverter` phù hợp với media type mà converter biết đọc. Việc converter deserialize được `application/*+json` **không chứng minh schema version phù hợp**. Bước check `Content-Type;version=2` và domain validation vẫn cần khi provider dùng version trong media type.

Nếu endpoint dùng `application/json` và version chỉ ở path `/v2`, đừng buộc phải có vendor media type: kiểm tra đúng contract cụ thể. Không áp một rule global “mọi JSON cần vendor v=2” cho tất cả partners.

## 13. Spring `WebClient`: kiểm tra status/type rồi mới decode reactive body

Với `WebClient`, `retrieve().bodyToMono(OrderV2.class)` tiện khi hợp đồng đã được cố định nhưng không làm sẵn **kiểm tra version parameter**. Dùng `exchangeToMono(...)` khi muốn phân biệt 200, 406, 415, 401, 404 và 5xx trước khi decode.

Ví dụ Spring WebFlux 6.x; tái dùng `OrderV2`/`ObjectMapper` từ mục trước:

```java
import java.io.IOException;
import java.time.Duration;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

final class ReactiveOrderV2Client {
    private static final int MAX_BYTES = 512 * 1024;
    private static final MediaType REQUESTED = MediaType.parseMediaType(
            "application/vnd.partner.order+json;version=2");

    private final WebClient client;
    private final ObjectMapper mapper;

    ReactiveOrderV2Client(WebClient client, ObjectMapper mapper) {
        this.client = client;
        this.mapper = mapper;
    }

    Mono<OrderV2> getOrder(String approvedId) {
        return client.get()
                .uri(builder -> builder
                        .path("/v2/orders/{id}")
                        .build(approvedId))
                .accept(REQUESTED)
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();
                    if (status != 200) {
                        // Error body cũng phải được giới hạn nếu đọc.
                        return Mono.error(new IOException(
                                "Unexpected HTTP status: " + status));
                    }

                    MediaType media = response.headers()
                            .contentType().orElse(null);
                    if (!supported(media)) {
                        return Mono.error(new IOException(
                                "Unsupported response media/version"));
                    }

                    String coding = response.headers().asHttpHeaders()
                            .getFirst("Content-Encoding");
                    if (coding != null
                            && !coding.equalsIgnoreCase("identity")) {
                        return Mono.error(new IOException(
                                "Unexpected content encoding"));
                    }

                    long declared = response.headers()
                            .contentLength().orElse(-1L);
                    if (declared > MAX_BYTES) {
                        return Mono.error(new IOException(
                                "Declared body exceeds limit"));
                    }

                    return DataBufferUtils.join(
                            response.bodyToFlux(DataBuffer.class),
                            MAX_BYTES)
                            .flatMap(buffer -> {
                                try {
                                    byte[] bytes =
                                            new byte[buffer.readableByteCount()];
                                    buffer.read(bytes);
                                    OrderV2 order =
                                            mapper.readValue(bytes,
                                                    OrderV2.class);
                                    if (!approvedId.equals(order.orderId())) {
                                        return Mono.error(new IOException(
                                                "Wrong resource identity"));
                                    }
                                    return Mono.just(order);
                                } catch (Exception parseOrValidation) {
                                    return Mono.error(new IOException(
                                            "Invalid v2 response",
                                            parseOrValidation));
                                } finally {
                                    DataBufferUtils.release(buffer);
                                }
                            })
                            .switchIfEmpty(Mono.error(new IOException(
                                    "200 response missing required body")))
                            .doOnDiscard(
                                    DataBuffer.class,
                                    DataBufferUtils::release);
                })
                // Chặn toàn bộ publisher HTTP + body decode theo budget;
                // retries nếu có phải nằm BÊN TRONG deadline tổng.
                .timeout(Duration.ofSeconds(6));
    }

    private static boolean supported(MediaType media) {
        return media != null
                && media.getType().equalsIgnoreCase("application")
                && media.getSubtype().equalsIgnoreCase(
                        "vnd.partner.order+json")
                && "2".equals(media.getParameter("version"));
    }
}
```

`DataBufferUtils.join(..., MAX_BYTES)` giới hạn bytes **nhìn thấy ở tầng DataBuffer**, không đồng nghĩa một cap encoded bytes từ mạng nếu transport tự giải nén. Với `bodyToFlux(DataBuffer.class)`, mỗi buffer phải được quản lý lifecycle; `join` aggregate được release trong `finally` sau khi copied to bytes. Phải kiểm thử cancellation/pooled-buffer leak theo phiên bản Spring/Netty cụ thể.

**Một nhược điểm có chủ đích của ví dụ:** Nó dùng `ObjectMapper.readValue` đồng bộ sau khi gom body. Với JSON rất lớn hoặc parser CPU-bound, không parse lâu trên Netty event-loop; chuyển sang bounded scheduler/streaming parser theo workload. Khi `200` nhưng body trống, `switchIfEmpty` báo lỗi contract thay vì lặng lẽ trả `Mono.empty()`.

### `415` có thể đến từ request, không phải response decoder

Với POST:

```java
// Ví dụ request body dùng application/json.
// Version được chọn bằng endpoint + Accept theo provider contract.
webClient.post()
    .uri("/v2/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.parseMediaType(
            "application/vnd.partner.order+json;version=2"))
    .bodyValue(createOrderRequest);
```

Một `415` trong response thường yêu cầu kiểm tra **request Content-Type/Content-Encoding** so với provider contract. Không sửa bằng cách bỏ kiểm tra response Content-Type hoặc thay Accept sang `*/*`. Nếu provider yêu cầu vendor request media type riêng, phải đặt `contentType(...)` theo contract đó.

### Nếu provider trả `application/problem+json`

Ở nhánh 4xx/5xx, error schema có thể khác successful representation. Giới hạn error body (ví dụ 32 KiB), parse problem response theo allowlist, phân loại typed error code và redact sensitive details. Không đưa lỗi validation vào `retryWhen` như transport timeout; sai version/schema không được sửa bằng 10 retries.


## 14. Rollout và deprecation: chuyển v1 sang v2 mà không làm hỏng clients cũ

Version migration cần có **thứ tự triển khai**, đặc biệt khi producer và consumers được deploy độc lập hoặc server có nhiều vùng/CDN. Thực hành phổ biến là **expand → migrate → contract**, chứ không bật v2 rồi xóa v1 ngay.

```mermaid
sequenceDiagram
    participant P as Provider
    participant G as API Gateway
    participant C as Client
    Note over P,C: Giai đoạn 1: mở rộng
    P->>G: Hỗ trợ v1 và v2 đồng thời
    C->>G: GET v1 (đang hoạt động)
    G-->>C: 200 application/json; v1
    Note over P,C: Giai đoạn 2: migrate
    C->>G: GET v2 + Accept vendor media type v2
    G-->>C: 200 v2 representation
    C->>C: Validate schema + semantics + domain invariants
    Note over P,C: Giai đoạn 3: thu hẹp
    G->>C: Thông báo thời điểm ngừng hỗ trợ v1
    C->>G: Chỉ gửi v2 sau khi canary PASS
    P->>G: Loại v1 khi hết support window
```

### 14.1. Giai đoạn expand

Provider thực hiện:
1. Định nghĩa v2 ở path/header/media type **tường minh**, không lén đổi default.
2. Phục vụ v1 theo hợp đồng cũ và v2 theo hợp đồng mới; mọi region/instance có cùng negotiation behavior.
3. Phát hành OpenAPI/JSON Schemas, changelog field-level, error mapping, deprecated fields và timeline.
4. Bổ sung test với consumers đang dùng v1, đặc biệt các fields/enum/amount/date từng được coi là cố định.
5. Gắn cache partition theo URI/Accept/Vary và authorization context để không trả body v1 cho v2.

Client thực hiện:
1. Pin version rõ ràng; không lệ thuộc vào “latest” default của provider.
2. Thêm DTO/decoder/validator **riêng** cho v2, không sửa DTO v1 đến mức client cũ thay nghĩa.
3. Ánh xạ cả hai DTO sang **domain model nhất quán**, quy định UNKNOWN/unsupported status.
4. Tách retry/error mapping của version mới nếu 4xx/5xx contract khác.
5. Bật feature flag hoặc config theo provider/account/region, không auto-switch ngẫu nhiên giữa attempts.

### 14.2. Giai đoạn migrate

Cho API read-only, có thể thử v2 trên canary traffic:
- Chạy real GET v2 cho một tập requests được phê duyệt và so sánh kết quả **sau domain normalization** với v1, có giới hạn data volume/cost.
- Không mặc định so sánh raw JSON string (thứ tự fields và optional fields có thể khác hợp lệ).
- Với các versions có semantics thay đổi có chủ đích (ví dụ amount đổi đơn vị), dùng **một normalization được đặc tả** trước khi so sánh.
- Ghi rõ các khác biệt được chấp nhận, như `description` mới, và các khác biệt không thể chấp nhận như khác `orderId`, `currency` hoặc trạng thái thanh toán.
- Quan sát tỷ lệ `406/415/422`, parse failures, unknown enum, latency, cache misses, retries và business mismatches.

Đối với **write operations**, không mirror POST tạo đơn/thanh toán sang v1 và v2 chỉ để so sánh: hai requests có thể tạo **hai side effects**. Nếu provider cho phép dry-run/sandbox hoặc idempotency key scoped đúng logical operation, phải theo contract và xác nhận hành vi; không tự tin rằng gửi cùng Idempotency-Key sang **hai API versions** sẽ dedupe chung.

### 14.3. Giai đoạn contract

Chỉ ngừng hỗ trợ v1 sau khi:

- Có bằng chứng consumers đã migrate hoặc có phương án chấp nhận ngừng.
- Shared caches/CDN/API gateway không còn response cũ được phục vụ sai version.
- Batch jobs và mobile clients lâu không nâng cấp đã được inventory/tiêu thụ timeline.
- Migration/rollback window và capability fallback được xử lý rõ ràng.
- Error rate, data reconciliation và latency của v2 đạt tiêu chí chấp nhận.
- Có tài liệu rollback nếu v2 deploy bị lỗi mà không phá dữ liệu/operation đã ghi.

**Không rollback bất kỳ giá nào:** nếu v2 tạo resource có schema/state mà v1 không đọc/ghi được, rollback server hoặc client sang v1 có thể không an toàn. Phải công bố one-way migrations và thiết kế compatibility adapters hoặc ngừng ghi tạm thời.

### Deprecation và Sunset headers

Provider có thể thông báo deprecation/sunset bằng tài liệu, response headers và developer portal. Ví dụ minh họa:

```http
HTTP/1.1 200 OK
Deprecation: @1800000000
Sunset: Wed, 01 Dec 2027 00:00:00 GMT
Link: <https://docs.partner.example/migrate-v2>; rel="deprecation"
```

Các trường thời gian/link trong ví dụ chỉ là minh họa và phải tuân chuẩn mà provider công bố. `Deprecation` thông báo giai đoạn một API bị đánh dấu không nên dùng tiếp; `Sunset` mô tả thời điểm có thể ngừng hoạt động theo policy. **Không tự động coi Sunset là hard deadline thực sự nếu provider có văn bản khác hoặc header thiếu**; cần xác minh theo contract/timeline chính thức.

Đối với ứng dụng, log và metrics có thể theo dõi **approved API version in use**, nhắc team migrate, nhưng không tự gửi request tới một version khác chỉ vì nhận Deprecation header.

## 15. Negotiation failure, fallback và retry: đừng tạo silent downgrade

Khi client xin v2 nhưng server trả 406, hai cách xử lý thường được xem xét: fail closed hoặc explicit fallback. Trong hệ thống có thông tin quan trọng, **mặc định fail closed** an toàn hơn.

### Vì sao không tự đổi sang v1 sau `406`?

- v1 có thể không có trường v2 cần cho việc xác nhận business state.
- v1 có thể trả đơn vị tiền/ngày tháng/enum khác.
- v1 có thể có scope bảo mật yếu hoặc đã bị deprecate vì rủi ro.
- Caching/proxy có thể giữ v1 representation khi request chọn v2.
- Một GET v1 retry tự động có thể khiến caller tin rằng đang đọc v2 vì code không cập nhật metadata.
- Với POST/PUT, thử một version khác sau lỗi transport có thể gây **duplicate side effect** hoặc kết quả nghiệp vụ UNKNOWN.

### Bảng quyết định

| Lỗi | Retry cùng version? | Chuyển sang version khác? |
| --- | --- | --- |
| `406 Unsupported Accept/version` | Không, trừ khi cấu hình/capability được sửa | Chỉ với fallback policy explicit và compatible |
| `415 Request Content-Type unsupported` | Không retry mù; sửa request serializer | Không tự switch API |
| `200 Content-Type v1 khi client xin v2` | Không; protocol violation | Reject/quarantine; không deserialize sai version |
| `200 JSON v2 thiếu required field` | Không retry dữ liệu sai mặc định | Reject; điều tra deployment |
| `200 enum mới chưa được client hiểu` | Không tự map sang enum khác | Chỉ dùng UNKNOWN nếu business-safe |
| `429/503/504` | Có thể retry hữu hạn theo deadline/Retry-After | Giữ cùng version, identity, request body |
| Network reset sau GET | Có thể retry idempotent theo budget | Giữ version của operation |
| Response mất sau POST tạo đơn | Operation outcome có thể UNKNOWN | Dùng idempotency/lookup, không gửi POST v1/v2 mù |
| `401/403` sau migrate | Kiểm tra token audience/scope, không retry storm | Không downgrade auth policy |
| `412` sau If-Match | Giải quyết version conflict | Không xóa precondition để “cho qua” |

### Khi fallback thật sự được phép

Nếu sản phẩm là một viewer read-only chấp nhận cả v1 và v2, có thể định nghĩa:

```text
Operation getPublicCatalog:
  preferred: v2
  fallback: v1 ONLY if provider returns 406 version unsupported
  authentication scope: same approved public catalog
  data mapping: v1 and v2 -> CatalogPublicView
  required fields: id, name, displayPriceCurrency
  unsupported fields: never fabricate availability/status
  retry/fallback budget: one fallback max within original deadline
  response metadata: actualSourceVersion = "v1"
  cache key: includes actual version and representation type
```

Tuy nhiên, không dùng fallback khi v2 lỗi 401/403, TLS certificate invalid, response sai account, schema corrupted hoặc gặp error không thuộc danh sách. **Fallback có contract rõ và test độc lập**, không phải catch-all `onErrorResume(e -> callV1())`.

### Loại lỗi cần phân biệt trong code

Có thể chuẩn hóa một error taxonomy:

```text
UPSTREAM_MEDIA_TYPE_MISMATCH      (non-retryable)
UPSTREAM_UNSUPPORTED_API_VERSION  (non-retryable until config/capability changes)
UPSTREAM_SCHEMA_MISMATCH          (non-retryable)
UPSTREAM_UNKNOWN_BUSINESS_ENUM    (business policy decision)
UPSTREAM_SEMANTIC_INVARIANT_FAIL  (non-retryable/security or data)
UPSTREAM_AUTHENTICATION_FAILED    (credential flow separate)
UPSTREAM_AUTHORIZATION_DENIED     (fail closed)
UPSTREAM_RATE_LIMITED            (bounded retry)
UPSTREAM_TEMPORARY_UNAVAILABLE   (bounded retry)
UPSTREAM_NETWORK_UNKNOWN_OUTCOME (idempotency/reconciliation)
```

Đừng catch một `JsonProcessingException` rồi trả DTO mặc định có `amountMinor=0`, `status=PAID` hoặc `items=[]`. Lỗi parse phải được biểu diễn như **không có dữ liệu đáng tin**.

### Cache và version pinning trong retry

- ETag/Last-Modified là **validators của selected representation**, không phải thay thế API version trong request.
- Nếu provider gửi `Vary: Accept`, cache phải tôn trọng; cả application-private caches cũng nên gắn key theo actual version/account.
- Một cached v1 body không được trả cho request đòi v2 chỉ vì URI giống nhau hoặc ETag opaque giống nhau.
- Nếu một retry đổi `Accept`/version trong lúc logical operation đang chạy, có thể tạo **hỗn hợp phiên bản giữa các pages**; không đánh dấu collection COMPLETE nếu các pages không cùng schema/version/snapshot policy.
- Khi version được chọn qua path, không tự đổi path trong các retries; khi version qua media type, giữ nguyên approved `Accept`.

## 16. Kiểm thử hợp đồng tự động: không chỉ xem HTTP 200

Kiểm thử tương thích cần nhiều tầng:

1. **Schema diff/static checks:** so sánh OpenAPI trước/sau, bắt breaking candidates ở request/response fields, enum, status, media types và constraints.
2. **Provider contract tests:** server thực trả đúng status, Content-Type, data constraints, version selection và error shape.
3. **Consumer-driven contract tests:** dùng requests/expectations mà consumer thực cần; phát hiện breaking dù OpenAPI diff nhìn “additive”.
4. **HTTP integration tests:** dùng MockWebServer hoặc test server để xác nhận wire headers, redirects, errors và JSON malformed.
5. **Domain equivalence tests:** hai version có thể có shape khác nhưng phải ánh xạ ra cùng kết quả nghiệp vụ nếu được công bố tương đương.
6. **Negative/fault tests:** thiếu fields, `null`, unknown enum, wrong media type, oversized body, timeout, 406/415, mixed page versions.
7. **Canary/synthetic tests:** kiểm tra provider regions/CDN/auth scopes và behavior ngoài môi trường mock.

### JUnit Jupiter + MockWebServer: kiểm tra Accept và Content-Type

Ví dụ tiếp tục dùng `SpringOrderV2Client`, `OrderV2` và `ObjectMapper` ở trên. Test dùng HTTP localhost **chỉ** trong môi trường kiểm thử; production client/egress policy phải bắt buộc HTTPS đến approved origin.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class MediaVersionContractTest {

    private SpringOrderV2Client clientFor(MockWebServer server) {
        ObjectMapper mapper = new ObjectMapper()
                .disable(DeserializationFeature
                        .FAIL_ON_UNKNOWN_PROPERTIES);
        RestClient rest = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();
        return new SpringOrderV2Client(rest, mapper);
    }

    @Test
    void acceptsApprovedV2AndIgnoresSafeAdditionalField()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type",
                            "application/vnd.partner.order+json;version=2")
                    .setBody("""
                            {
                              "orderId":"ORD-42",
                              "paymentStatus":"PAID",
                              "amountMinor":129000,
                              "currency":"VND",
                              "newOptionalDescription":"sale"
                            }
                            """));
            server.start();

            OrderV2 result = clientFor(server).getOrder("ORD-42");
            assertEquals("ORD-42", result.orderId());
            assertEquals(OrderPaymentStatus.PAID, result.paymentStatus());
            assertEquals(129000L, result.amountMinor().longValue());

            var request = server.takeRequest();
            assertEquals(
                    "application/vnd.partner.order+json;version=2",
                    request.getHeader("Accept"));
        }
    }

    @Test
    void rejectsContentTypeFromOldVersionDespiteHttp200()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type",
                            "application/vnd.partner.order+json;version=1")
                    .setBody("""
                            {"orderId":"ORD-42","paymentStatus":"PAID",
                             "amountMinor":129000,"currency":"VND"}
                            """));
            server.start();

            assertThrows(RuntimeException.class,
                    () -> clientFor(server).getOrder("ORD-42"));
        }
    }

    @Test
    void rejectsMissingMandatoryAmountInsteadOfDefaultingToZero()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type",
                            "application/vnd.partner.order+json;version=2")
                    .setBody("""
                            {"orderId":"ORD-42","paymentStatus":"PAID",
                             "currency":"VND"}
                            """));
            server.start();

            assertThrows(RuntimeException.class,
                    () -> clientFor(server).getOrder("ORD-42"));
        }
    }
}
```

Trong ví dụ, test dự kiến các contract failures được adapter Spring chuyển thành unchecked exception; khi dự án định nghĩa `ContractMismatchException` riêng, hãy assert **đúng loại và mã lỗi** thay vì `RuntimeException.class`. Mục tiêu là chứng minh 200 với sai version hoặc thiếu amount không được trả về `OrderV2` hợp lệ.

Bộ test còn thiếu các case chuẩn về media type parameter quoted/ordering; thêm chúng theo **negotiation rules được provider hỗ trợ**. Không hardcode “chỉ có một trường hợp canonical” nếu hợp đồng chấp nhận cả quoted values, charset và equivalent media parameters.

### Test unknown enum trong response

```java
@Test
void doesNotMisclassifyUnknownPaymentStatus()
        throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type",
                        "application/vnd.partner.order+json;version=2")
                .setBody("""
                        {"orderId":"ORD-42",
                         "paymentStatus":"CHARGEBACK_PENDING",
                         "amountMinor":129000,"currency":"VND"}
                        """));
        server.start();

        // Domain tài chính dùng enum đóng: không chấp nhận
        // UNKNOWN rồi tính như PAID hoặc UNPAID.
        assertThrows(RuntimeException.class,
                () -> clientFor(server).getOrder("ORD-42"));
    }
}
```

Đoạn trên là **test method nối vào class `MediaVersionContractTest`**, không phải một file Java độc lập; cùng helper `clientFor`. Nếu hệ thống chọn enum mở, test phải assert mapping sang UNKNOWN rồi **fail closed ở business decision có rủi ro**.

### Ma trận contract tests nên có

| Biến thể upstream | Điều client phải chứng minh |
| --- | --- |
| v2 chuẩn, tất cả required fields | Parse + business validation PASS |
| v2 thêm optional field không ảnh hưởng semantics | Tolerant reader PASS (nếu policy cho phép) |
| v2 bỏ `amountMinor` | Reject, không mặc định 0 |
| v2 `amountMinor=null` | Reject nếu required non-null |
| v2 `amountMinor="129000"` | Reject/coercion policy được kiểm chứng |
| v2 `amountMinor=1.5` | Reject nếu integer minor units |
| v2 `amountMinor` vượt long | Reject overflow |
| v2 currency không được chấp nhận | Reject hoặc typed unsupported currency |
| v2 unknown `paymentStatus` | Reject hoặc explicit UNKNOWN; không map tùy tiện |
| v2 date thiếu timezone/offset | Reject nếu contract đòi offset |
| v2 Content-Type với version 1 | Reject dù HTTP 200 |
| v2 Content-Type thiếu hoặc lặp nhiều | Reject theo strict provider policy |
| v2 `application/problem+json` cho lỗi 406/415 | Parse error bounded theo type riêng |
| Response HTML với HTTP 200 | Reject; không parse như JSON |
| Request có `Accept` v2 đúng | Server chọn v2 và trả Vary phù hợp |
| Request `Content-Type` sai khi POST | 415 được phân loại đúng, không auto-retry |
| Client dùng unsupported version | 406 hoặc provider-defined typed error |
| `Vary: Accept` cache v1 và v2 | Không trả nhầm representation |
| Batch pages version v1/v2 lẫn nhau | Reject/không kết luận COMPLETE |
| New required request field v2 | Old v1 calls vẫn hoạt động trong support window |
| Timeout sau POST với idempotency key | Outcome được reconcile; không gửi hai phiên bản mù |
| Credential scope/audience v2 khác | 401/403 không downgrade |
| Mixed server regions, một region chưa v2 | Canary phát hiện negotiation mismatch |
| `429`/503 cùng version | Retry hữu hạn, giữ identity + budget |

### Test migration semantics, không chỉ test DTO

Đối với tiền tệ và timestamps, dùng **golden test fixtures**:

```text
v1 response: amountCents = 12345, currency = USD
v2 response: amountMinor = 12345, currency = USD
Expected normalized domain value: USD 123.45

v1 response: createdAt = "2026-12-11T09:00:00Z"
v2 response: createdAt = "2026-12-11T16:00:00+07:00"
Expected normalized Instant: same instant
```

Với VND, `amountMinor` cần định nghĩa theo ISO 4217 exponent hoặc contract riêng; không mặc định mọi đơn vị tiền tệ có hai chữ số thập phân. Với timestamp, hai chuỗi có thể tương đương về instant dù biểu diễn offset khác; parser phải bảo toàn nghĩa thời gian.

**Schema diff không thay domain tests**: hai versions có thể đều pass JSON Schema nhưng business mapping cho báo cáo/fulfillment thay đổi.

### Fault injection và resource safety

Khi body 200 vượt giới hạn, gzip bomb, JSON malformed hoặc socket reset:
- Đừng cache DTO chưa hợp lệ hay gắn nhãn response thành v2.
- Close/cancel HTTP body, release Netty pooled buffers và connection slots.
- Không retry schema error hoặc negotiation error như timeout.
- Sau lỗi, chạy một request hợp lệ qua cùng client để xác nhận transport phục hồi.
- Khi nhận `206` không mong đợi cho GET không có Range, hoặc response headers mâu thuẫn, xử lý protocol error theo policy.


## 17. Tình huống thực hành: Order API đổi v1 sang v2 giữa nhiều region

Một `Checkout Gateway` đã gọi Order API nhiều năm. Provider chuẩn bị thay `amountCents` bằng `amountMinor`, mở rộng enum thanh toán và thêm representation version 2.

```text
v1:
  GET https://orders.partner.example/v1/orders/{orderId}
  Accept: application/json
  {"orderId":"ORD-42","amountCents":12345,"currency":"USD",
   "paymentStatus":"PAID","createdAt":"2026-12-11T09:00:00Z"}

v2:
  GET https://orders.partner.example/v2/orders/{orderId}
  Accept: application/vnd.partner.order+json;version=2
  {"orderId":"ORD-42","amountMinor":12345,"currency":"USD",
   "paymentStatus":"SETTLED",
   "createdAt":"2026-12-11T16:00:00+07:00",
   "discountMinor":null}
```

Nhóm provider nói thay đổi “chỉ chuẩn hóa tên field”. Tuy nhiên trong canary xảy ra các hiện tượng:

- Region A trả v2 đúng Content-Type và payload.
- Region B còn serializer v1 nhưng proxy gắn sai Content-Type `application/vnd.partner.order+json;version=2`.
- CDN không tính `Accept` vào selection/cache key trong một endpoint thương lượng version chung.
- Batch job cũ vẫn dùng `/v1`, trong khi public gateway đã chuyển v2.
- Code tính doanh thu chỉ tính `paymentStatus == PAID`, vì thế báo cáo v2 có thể tụt về 0 khi provider gửi `SETTLED`.
- Nhóm đề nghị “chữa” bằng `FAIL_ON_UNKNOWN_PROPERTIES=false` và `READ_UNKNOWN_ENUM_VALUES_AS_NULL=true` ở mọi object mapper.

### 17.1. Chẩn đoán theo hợp đồng

| Hiện tượng | Tầng sai | Quyết định an toàn |
| --- | --- | --- |
| `Content-Type v2` nhưng body chứa `amountCents` | Media metadata vs schema không đồng nhất | Reject; sửa region/proxy |
| v2 có enum `SETTLED` chưa biết | Business semantics | Không gán bừa PAID/UNPAID; thống nhất state machine |
| v2 Accept nhưng CDN trả v1 | HTTP negotiation/cache `Vary` | Tách variants, invalidate cache, test CDN |
| v1 batch job còn sống | Consumer inventory | Chưa gỡ v1; migrate batch riêng |
| Report revenue giảm | Domain normalization | Thử golden equivalence; xác minh SETTLED có nghĩa gì |
| `amountMinor` vắng mặt | Required schema | Reject, không default 0 |
| POST v2 timeout | Operation outcome chưa biết | Idempotency/reconciliation; không gửi lại POST v1 mù |
| 406 ở một region | Inconsistent rollout/capability | Fail closed hoặc rollback canary; không random fallback |

### 17.2. Tách wire DTO khỏi domain model

Không để DTO version của provider đi trực tiếp vào nghiệp vụ thanh toán:

```java
import java.time.Instant;

record Money(String currency, long minorUnits) {}

enum SettlementClass {
    NOT_SETTLED, SETTLED, UNKNOWN
}

record DomainOrder(
        String orderId,
        Money total,
        SettlementClass settlement,
        Instant createdAt,
        String sourceApiVersion) {}
```

Lược đồ:

```text
OrderV1 wire DTO ----> validate v1 ----> normalize
                                               |
                                               v
                                         DomainOrder
                                               ^
                                               |
OrderV2 wire DTO ----> validate v2 ----> normalize
                                               |
                                               v
                               Approved business decisions
```

Provider phải xác nhận **v1 PAID có tương đương v2 SETTLED** với use case quyết toán cụ thể không. Một trạng thái SETTLED có thể biểu diễn thời điểm clearing khác PAID; hai tên không tự động có cùng business semantics.

### 17.3. Kế hoạch khắc phục có kiểm chứng

1. Xác nhận source of truth cho version (path, Accept media parameter) và error responses.
2. Giữ `OrderV1` riêng; thêm `OrderV2` với validation required/null/enum/amount/timezone.
3. Định nghĩa domain mapping cho hai versions do business owner phê duyệt; có UNKNOWN khi hợp lệ.
4. Test negotiation trên **tất cả regions/CDN**, không chỉ môi trường localhost.
5. Chặn HTTP 200 với metadata v2 nhưng schema v1; không cho decoder v1 tự fallback.
6. Dùng v2 canary read-only GET và so normalized outputs với v1 cùng order ID/snapshot.
7. Kiểm thử caching `Vary: Accept` và authorization scope; không trộn dữ liệu qua principals.
8. Migrate public API, background workers, nightly jobs và long-lived clients độc lập.
9. Không mirror POST v1+v2 có side effects; dùng sandbox/dry-run hoặc idempotency có contract.
10. Chỉ loại v1 khi kết thúc support/rollback window và mọi consumers liên quan đã chuyển.

**Một kết luận quan trọng:** cùng một thay đổi additive có thể tương thích với client chỉ hiển thị ID, nhưng breaking với client quyết toán có enum đóng, precision chặt và business state machine. Compatibility là quan hệ giữa provider contract **và consumer thực tế**, không phải một nhãn chung của v2.

## 18. Câu hỏi, checklist và tài liệu tham khảo

### 18.1. Câu hỏi tự kiểm tra

1. API contract có những lớp nào ngoài schema JSON?
2. `/v2/orders` và media type có `version=2` có tự thay thế nhau không?
3. `Accept` và `Content-Type` khác nhau ở request GET/POST?
4. Vì sao `Accept-Encoding: gzip` không quyết định API schema version?
5. HTTP 406 và 415 khác nhau ở điểm nào?
6. Khi HTTP 200 nhưng trả HTML trong lúc client đòi JSON v2, có được parse thử không?
7. Suffix `+json` có chứng minh payload đúng OrderV2 không?
8. Thêm optional response field có luôn tương thích không?
9. Tại sao thêm enum `CHARGEBACK_PENDING` có thể breaking với client thanh toán?
10. Khi parser map enum mới sang UNKNOWN, có thể tự coi nó là PAID không?
11. Omitted field, explicit null, zero và false có luôn cùng semantics không?
12. JSON Merge Patch thường diễn giải null như thế nào?
13. Tại sao dùng primitive `long amountMinor` có thể che field missing?
14. Đổi `amountCents` thành `amountMinor` cần kiểm tra điều gì để bảo đảm tương đương?
15. Object property order khác đi có thường breaking không? Array order khi nào breaking?
16. Trong JSON Schema, `required` có đồng nghĩa field không thể null?
17. OpenAPI 3.0 và 3.1 dùng cú pháp nullable giống nhau không?
18. `FAIL_ON_UNKNOWN_PROPERTIES=false` có tự tắt mọi type coercion nguy hiểm không?
19. Có nên gửi `Accept: */*` chỉ để chữa lỗi 406?
20. Khi retry GET page sau 503, có nên thay version hoặc filter không?
21. Nếu POST tạo đơn mất response, có được gửi lại trên v1 khi v2 timeout?
22. ETag có phải API version? Cache cần chứa những chiều version/identity nào?
23. Vì sao shadow GET thường phù hợp hơn mirror POST khi test migration?
24. Khi Region A đã v2 nhưng Region B chưa, có thể coi rollout hoàn tất không?
25. OpenAPI diff PASS có chứng minh client nghiệp vụ vẫn hiểu đúng tiền/trạng thái không?
26. Decoder bỏ qua unknown fields rồi gateway forward nguyên JSON, có nguy cơ gì?
27. Header Deprecation/Sunset có nên kích hoạt tự động downgrade/upgrade không?
28. Body 200 thiếu required fields có phải lỗi cần retry 10 lần không?
29. Vì sao cần validate domain invariants sau JSON deserialization?
30. Tương thích request và response có cùng chiều suy luận không?

**Gợi ý trả lời:** (1) HTTP transport, negotiation, schema, business semantics. (2) Không; tùy provider contract. (3) Accept chọn response; Content-Type mô tả request body hoặc response body. (4) Nó là content coding. (5) 406 response negotiation, 415 request content media/coding. (6) Không, từ chối. (7) Không, chỉ nói về JSON syntax. (8) Không, strict consumers/semantics/security có thể hỏng. (9) Exhaustive enum/switch không biết giá trị. (10) Không. (11) Không. (12) Thường xóa member theo RFC 7396. (13) Có thể mặc định 0. (14) Currency minor units, mapping và golden tests. (15) Object thường không; array có thể là thứ tự nghiệp vụ. (16) Không, presence và nullability khác nhau. (17) Không; 3.0 có nullable, 3.1 JSON Schema type unions. (18) Không. (19) Không, có thể silent downgrade. (20) Không, cùng logical operation. (21) Không, cần idempotency/reconciliation. (22) Không; URI, Accept/Vary, identity, representation. (23) POST có side effects. (24) Chưa. (25) Không, cần consumer/domain tests. (26) Lộ dữ liệu/PII mới. (27) Không, phải có migration plan. (28) Không, đó là contract violation. (29) JSON syntax đúng chưa nói business đúng. (30) Không, producer/consumer hai chiều bất đối xứng.

### 18.2. Checklist triển khai

- [ ] Quy định version được chọn bằng URI, media type parameter, query hay header; không pha trộn mâu thuẫn.
- [ ] Pin API version đã phê duyệt, không dùng ngẫu nhiên latest/default.
- [ ] Phân biệt request `Accept`, request/response `Content-Type` và `Accept-Encoding`.
- [ ] Chỉ gửi fallback media types khi có decoder và business mapping đã kiểm chứng.
- [ ] Kiểm tra response status, media type, version parameter và content coding trước khi parse.
- [ ] Phân loại 406/415/412/422/401/403/429/5xx theo semantics; không retry schema mismatch.
- [ ] Duy trì bảng compatibility cho cả request và response, bao gồm fields, types, enum, semantics.
- [ ] Phân biệt missing/null/zero/empty array, không dùng default values cho unknown nghiệp vụ.
- [ ] Kiểm tra JSON numeric precision, currency minor units, timezone, IDs và pagination semantics.
- [ ] Chọn enum open/closed theo rủi ro; unknown enum không được tự biến thành success state.
- [ ] JSON schema validators/Jackson coercion được cấu hình và test theo đúng version thư viện.
- [ ] Giữ wire DTO và domain DTO tách biệt; chặn lộ unknown upstream fields sang caller.
- [ ] Giới hạn decoded body bytes, JSON nesting, CPU, read time và timeout tổng.
- [ ] Reuse HTTP clients/pools nhưng kiểm tra TLS/redirect/SSRF/authorization cho từng partner.
- [ ] Cache key tách theo URI, Accept/Vary, API version, identity và authorization context.
- [ ] Giữ version/filter/snapshot nhất quán qua retry và phân trang.
- [ ] Không tự fallback v1 khi 406, không retry POST hai versions khi outcome chưa xác định.
- [ ] Rollout expand–migrate–contract; inventory tất cả regions, batch jobs, long-lived clients.
- [ ] Kiểm tra migration warnings và timeline Deprecation/Sunset, không tự switch từ header.
- [ ] Chạy OpenAPI schema diff, provider tests, consumer-driven contracts, golden domain equivalence.
- [ ] Test sai media type, unknown enum, missing/null, type coercion, invalid dates, 406/415, region drift.
- [ ] Theo dõi negotiated version, error types, parse failures, latency, data discrepancies, CDN cache behavior.
- [ ] Chỉ retire v1 sau support window và có bằng chứng consumers đã migrate/an toàn rollback.

### 18.3. Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP content negotiation, Accept, Content-Type, 406/415 và method/status semantics.
- [RFC 6838 — Media Type Specifications and Registration Procedures](https://www.rfc-editor.org/rfc/rfc6838) — media types, parameters và vendor subtypes.
- [RFC 6839 — Media Type Structured Syntax Suffixes](https://www.rfc-editor.org/rfc/rfc6839) — `+json` và structured suffixes.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — typed errors với `application/problem+json`.
- [RFC 7396 — JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396) — semantics của null/omitted members trong merge patch.
- [RFC 6902 — JSON Patch](https://www.rfc-editor.org/rfc/rfc6902) — operation patch với op/path.
- [RFC 3339 — Internet Timestamps](https://www.rfc-editor.org/rfc/rfc3339) — dates, times và offsets.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — Vary/validators/cached representations.
- [RFC 8594 — Sunset HTTP Header Field](https://www.rfc-editor.org/rfc/rfc8594) — thời điểm có thể dừng hỗ trợ một API.
- [RFC 9745 — The Deprecation HTTP Response Header Field](https://www.rfc-editor.org/rfc/rfc9745) — tín hiệu deprecation của tài nguyên/API.
- [OpenAPI Specification 3.1.0](https://spec.openapis.org/oas/v3.1.0.html) — schema, request/response media types và API operations.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12) — required/type/enum/additionalProperties semantics.
- [Oracle Java — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — JDK HTTP requests, TLS và connection management.
- [Oracle Java — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — cách đọc response body có streaming.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient và HTTP message converters.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — ClientResponse handling và codecs.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — size caps, pooled buffers và release.
- [Jackson Databind — Deserialization Features](https://github.com/FasterXML/jackson-databind/wiki/Deserialization-Features) — unknown properties và enum mapping.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/#mockwebserver) — kiểm thử HTTP negotiation, bodies và fault injection.
