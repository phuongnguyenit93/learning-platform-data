# Phản hồi rỗng, Content-Type sai và body không hợp lệ

Một HTTP client gọi `GET /v1/orders/42` và nhận `200 OK` nhưng response body chỉ có vài byte HTML. Lần khác, cùng API trả `204 No Content` đúng theo hợp đồng. Một lần khác nữa, server gửi `Content-Type: application/json` nhưng body bị cắt giữa chừng khi mạng đứt. Nếu mọi trường hợp đều được xử lý bằng `body(OrderDto.class)` rồi bắt chung một exception, ứng dụng rất khó phân biệt **không có dữ liệu hợp lệ**, **đối tác vi phạm hợp đồng**, **lỗi giải mã** và **lỗi truyền tải**.

Bài thuộc chương **Phản hồi và lỗi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu là thiết kế HTTP client tin cậy khi xử lý phản hồi, liên hệ với URI, header, phương thức, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Ví dụ tập trung vào **JDK `HttpClient`**, **Spring `RestClient`** và **Spring `WebClient`**.

## 1. Phải tách ba lớp: HTTP, biểu diễn dữ liệu và nghiệp vụ

Khi nhận response, không nên chỉ hỏi “mã HTTP có phải 2xx không?”. Hãy kiểm tra theo ba lớp:

| Lớp | Câu hỏi | Ví dụ lỗi |
| --- | --- | --- |
| **Giao thức và truyền tải** | Đã nhận response hợp lệ và body hoàn chỉnh theo HTTP chưa? | Kết nối reset khi nhận body, framing lỗi, timeout khi đọc |
| **Biểu diễn (representation)** | Status này có được mang body không? `Content-Type` và bytes có phù hợp định dạng đã thỏa thuận? | `200` có body rỗng dù bắt buộc JSON; `Content-Type: text/html`; JSON sai cú pháp |
| **Hợp đồng nghiệp vụ** | Dữ liệu đã parse có đúng schema và ý nghĩa endpoint không? | `id` thiếu, `status` không thuộc enum, JSON `null` khi phải trả object |

Một JSON có cú pháp hợp lệ chưa chắc thỏa hợp đồng nghiệp vụ. Ngược lại, response hoàn toàn không có body **không phải lúc nào cũng là lỗi**: `204`, `205`, `304` và response của `HEAD` đều có ngữ nghĩa đặc biệt.

```mermaid
flowchart TD
    A["HTTP client nhận response"] --> B{"Đã nhận đầy đủ response?"}
    B -->|Không| T["Lỗi truyền tải / timeout<br/>có thể chưa có HTTP status"]
    B -->|Có| C{"Method và status<br/>có cho phép body?"}
    C -->|Không| N["Xử lý không có body<br/>theo hợp đồng"]
    C -->|Có| D{"Hợp đồng yêu cầu body?"}
    D -->|Có, nhưng rỗng| P["Vi phạm hợp đồng / lỗi response"]
    D -->|Không hoặc đã có| E{"Content-Type đúng?"}
    E -->|Không| M["Unsupported/unexpected media type"]
    E -->|Có| F{"Decode và parse được?"}
    F -->|Không| J["Lỗi giải mã / cú pháp"]
    F -->|Có| G{"Schema + nghiệp vụ hợp lệ?"}
    G -->|Không| V["Lỗi dữ liệu đối tác"]
    G -->|Có| S["Trả kết quả đã xác thực"]
```

Sơ đồ là khung kiểm tra cho **một endpoint cụ thể**. Nếu status là `404` hoặc `503`, phải phân loại kết quả HTTP trước khi cố parse body theo DTO thành công. Một số endpoint trả lỗi chuẩn `application/problem+json`; một số gateway có thể trả HTML hoặc response rỗng khi upstream gặp sự cố.

## 2. Những trường hợp không có response body là hợp lệ

| Trường hợp | Ngữ nghĩa liên quan đến body | Xử lý của client |
| --- | --- | --- |
| **`HEAD`, bất kể status cuối** | Response của HEAD **không có message body**; header mô tả tài nguyên, phần lớn tương ứng GET | Đọc status/header, **không parse DTO body** |
| **`204 No Content`** | Thành công nhưng **không có response content** | Xác nhận thao tác, không cố đọc JSON |
| **`205 Reset Content`** | Yêu cầu client đặt lại giao diện/trạng thái nhập; server **không được tạo content** | Xử lý theo hợp đồng UI/API, không parse body |
| **`304 Not Modified`** | Phản hồi có điều kiện, **không có content** của tài nguyên | Chỉ sử dụng bản cache phù hợp nếu đã lưu; không xem là JSON mới |
| **Thông báo `1xx`** | Thông báo trung gian, không có content | Thường do HTTP stack xử lý; không dùng như kết quả nghiệp vụ cuối |
| **`200 OK` với body dài 0 byte** | Có thể xảy ra, nhưng **hợp lệ về nghiệp vụ hay không phụ thuộc endpoint** | Nếu API hứa trả JSON object thì báo lỗi hợp đồng; nếu API cho phép thì xử lý riêng |
| **`201 Created` hoặc `202 Accepted` không có body** | Có thể hợp lệ tùy hợp đồng; ý nghĩa đã tạo/đã tiếp nhận vẫn nằm ở status | Có thể lấy `Location` hoặc đường dẫn trạng thái được công bố |
| **`206 Partial Content`** | Có body **một phần** theo `Range` và header liên quan | Không parse như biểu diễn JSON đầy đủ nếu không có hợp đồng hỗ trợ |

Ví dụ một endpoint cập nhật nhãn trả:

```http
HTTP/1.1 204 No Content
ETag: "order-42-v8"
```

Nếu hợp đồng nói `PATCH /orders/42` thành công trả `204`, đây là kết quả hợp lệ. `ETag` là metadata hữu ích, còn body vắng mặt là điều phải chờ đợi. Gọi parser JSON và biến “không có body” thành “JSON hỏng” sẽ làm báo lỗi sai.

Trái lại, nếu hợp đồng yêu cầu `GET /orders/42` trả `200` cùng một `OrderDto`, thì:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 0
```

phải được coi là **response thiếu dữ liệu**, không tự chuyển thành “đơn hàng không tồn tại” hoặc đối tượng rỗng. Nếu tài nguyên không tồn tại, API có thể sử dụng `404 Not Found` hoặc một quy tắc khác được công bố; không được suy ra từ body rỗng.

### Lưu ý về header Content-Length

`Content-Length: 0` trong một response có thể cho biết độ dài content bằng 0, nhưng **không đủ** để xác định ý nghĩa nghiệp vụ. Với HEAD, `Content-Length` có thể mô tả độ dài content sẽ xuất hiện nếu cùng request được gửi bằng GET; HEAD vẫn không trả content. Với một số status đặc biệt, quy tắc gửi `Content-Length` và body có ràng buộc riêng của HTTP. Client nên dựa vào **method + status + hợp đồng** trước khi suy luận từ độ dài header.

Khi response bị cắt ngang không khớp framing, HTTP stack có thể báo exception lúc đọc; đây là **lỗi truyền tải** dù ứng dụng đã nhìn thấy status và vài header. Không tự biến trường hợp này thành body rỗng hợp lệ.

## 3. Không đánh đồng body vắng mặt, JSON null và dữ liệu trống

Các giá trị sau khác nhau rõ rệt:

| Bytes/content nhận được | Là JSON hợp lệ? | Ý nghĩa cần xác định |
| --- | --- | --- |
| **0 byte** | Không có JSON value | Có thể là “không có body” đúng hợp đồng hoặc response thiếu body |
| `null` | **Có** | Giá trị JSON null; chỉ được chấp nhận nếu hợp đồng cho phép |
| `{}` | **Có** | Object rỗng; khác null và khác không có body |
| `[]` | **Có** | Array rỗng; có thể là danh sách không có phần tử |
| `""` | **Có** | Chuỗi JSON rỗng; không phải object rỗng |
| `0` hoặc `false` | **Có** | Scalar hợp lệ; có thể sai schema nếu yêu cầu object |
| Chỉ có space/tab/newline | **Không có một JSON value hoàn chỉnh** | Không tự coi là `{}` hoặc null |
| `{"id":"42"}` | **Đúng cú pháp JSON** | Cần kiểm tra field bắt buộc, kiểu dữ liệu và quy tắc nghiệp vụ |

Nếu code dùng `Optional<OrderDto>` hoặc `Mono<OrderDto>`, phải phân biệt chính sách:

- `204` thành công và không có nội dung: có thể map thành `Mono<Void>` hoặc trả kết quả riêng chứa status.
- `404` có thể map thành “không tìm thấy” **nếu hợp đồng nói vậy**; không mặc định coi `404` và `204` là một.
- `200` nhưng body rỗng trong endpoint bắt buộc trả object: **lỗi hợp đồng của hệ thống đích**.
- `200` trả JSON `null`: parser có thể trả Java `null` hoặc nút JSON null; cần validation riêng.
- `200` trả `[]` cho endpoint danh sách: có thể là kết quả hợp lệ gồm 0 phần tử.

**Quy tắc tốt:** Định nghĩa chính xác bộ status và kiểu response của từng thao tác; không áp dụng một quy tắc “body rỗng = không có dữ liệu” cho mọi endpoint.

## 4. Content-Type cho biết định dạng *được khai báo*, không chứng minh body hợp lệ

`Content-Type` của response là metadata mô tả kiểu biểu diễn. Khi API hứa trả JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=UTF-8

{"id":"42","status":"PAID"}
```

Đối với API trả JSON theo chuẩn hiện đại, những media type thường gặp là:

| Content-Type | Ví dụ sử dụng | Cách xử lý |
| --- | --- | --- |
| `application/json` | DTO thông thường | Decode và parse JSON, rồi kiểm tra schema |
| `application/vnd.partner.order+json` | JSON đặc thù nhà cung cấp | Có thể chấp nhận nếu **API contract cho phép**; đối chiếu schema đúng |
| `application/problem+json` | Cấu trúc thông báo lỗi theo Problem Details | Xử lý như **problem document**, không parse như DTO thành công |
| `text/plain` | Văn bản đơn thuần, mã lỗi thô | Chỉ đọc như text nếu API cho phép |
| `text/html` | Trang HTML, thông báo proxy/gateway hoặc trang đăng nhập | Không tự parse thành JSON, dù status là `200` |
| `application/octet-stream` | Dữ liệu nhị phân | Xử lý bytes/stream theo hợp đồng, không dùng JSON parser |
| **Không có `Content-Type`** | Server không khai báo media type | Nếu hợp đồng bắt buộc JSON, báo vi phạm; fallback chỉ khi chủ động cho phép |

Khi so sánh, cần **parse media type** thay vì so khớp toàn bộ chuỗi:

```text
application/json
application/json; charset=utf-8
Application/Json; Charset=UTF-8
```

Các dạng trên có cùng type/subtype theo so sánh không phân biệt chữ hoa/thường. Tham số có thể xuất hiện sau dấu chấm phẩy. Nếu API hỗ trợ một media type `+json`, hãy kiểm tra chính xác **media type được chấp nhận**; không tự coi mọi `application/*+json` là DTO thành công giống nhau, vì `application/problem+json` có schema riêng.

### Accept và Content-Type có vai trò khác nhau

`Accept: application/json` là client **nêu ưu tiên biểu diễn có thể nhận**, không bảo đảm server hay gateway sẽ luôn trả JSON. Phía server có thể trả `406 Not Acceptable`, trả lỗi ở dạng khác, hoặc vi phạm hợp đồng.

`Content-Type: application/json` trong **request** nói về body client gửi đi; `Content-Type` trong **response** nói về body server trả về. Đừng dùng header request để suy ra response sẽ được decode bằng JSON, nhất là khi có tầng API gateway.

### Ví dụ lỗi thường gặp

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8

<!doctype html><html><body>Sign in to continue</body></html>
```

Đây là dấu hiệu tích hợp đang nhận **HTML thay vì JSON mong đợi**, có thể do trang xác thực, reverse proxy, route sai, captive portal hoặc cấu hình server. Không kết luận ngay nguyên nhân chỉ từ HTML. Ghi nhận route, status, media type và correlation ID; kiểm tra authentication/redirect/proxy theo cách an toàn.

Một lỗi khác:

```http
HTTP/1.1 200 OK
Content-Type: application/json

<html>Upstream temporarily unavailable</html>
```

Header nói JSON nhưng body là HTML: có **hai sự thật khác nhau**. Media type không phải phép kiểm chứng nội dung. Parser sẽ báo lỗi cú pháp; hệ thống cần phân loại thành **response không hợp lệ từ đối tác**.

### Có nên thử parse JSON dù Content-Type sai?

Chỉ nên cho phép *fallback có kiểm soát* khi hợp đồng đối tác hoặc dữ liệu thực tế đã được kiểm chứng rõ ràng, có giới hạn kích thước và được ghi nhận trong adapter. Với API nội bộ hoặc tích hợp cần tính tin cậy cao, mặc định nên **từ chối media type sai**, vì fallback bừa bãi có thể che dấu lỗi định tuyến, trang đăng nhập HTML hoặc thay đổi bất ngờ ở gateway.

Nếu yêu cầu bắt buộc chấp nhận JSON khi `Content-Type` thiếu, hãy thể hiện đó là ngoại lệ **riêng cho endpoint**, có metric/cảnh báo, test định kỳ và kế hoạch loại bỏ sau khi server được sửa.

## 5. Phân biệt JSON lỗi cú pháp, lỗi schema và lỗi encoding

Sau khi xác nhận status và media type, client cần phân biệt ít nhất ba nhóm:

### 5.1. JSON hỏng cú pháp

```json
{"id":"42","status":"PAID"
```

Thiếu dấu `}` kết thúc. Parser có thể báo lỗi như `JsonParseException`, `JsonProcessingException` hoặc `DecodingException` tùy thư viện. Một response bị cắt giữa lúc truyền cũng có thể để lại JSON không hoàn chỉnh, nhưng khi HTTP framing báo lỗi, nên lưu **nguyên nhân truyền tải** thay vì đánh đồng với server gửi JSON sai cú pháp.

### 5.2. JSON hợp lệ nhưng sai schema

```json
{"id":42,"status":"UNKNOWN","items":"invalid-type"}
```

Đây là JSON hợp lệ về cú pháp nhưng có thể sai hợp đồng nếu `id` phải là string, `status` là enum và `items` phải là array. Parser có thể parse thành cây `JsonNode` thành công, nhưng bước validation phải báo lỗi schema/kiểu dữ liệu.

Các lỗi thường gặp:

- Thiếu field bắt buộc; một số mapper mặc định cho phép null hoặc giá trị mặc định nên có thể **không phát hiện**.
- Trường dữ liệu khác kiểu (number thay string, object thay array), giá trị enum lạ hoặc ngày giờ không hợp lệ.
- Giá trị `null`, danh sách rỗng hay object rỗng trái với quy tắc nghiệp vụ.
- Trường mới được thêm vào response; quyết định bỏ qua hay từ chối trường lạ phải theo chính sách tương thích phiên bản API.

### 5.3. Encoding, charset hoặc Content-Encoding không phù hợp

JSON trao đổi giữa các hệ thống theo chuẩn hiện đại dùng **UTF-8**. Header `Content-Type` có thể kèm tham số `charset`, nhưng tham số đó **không thay thế** yêu cầu về encoding phù hợp của JSON interoperable. Bytes UTF-8 sai có thể làm parser báo lỗi hoặc tạo ký tự thay thế nếu decode thiếu chặt chẽ.

`Content-Encoding` (ví dụ `gzip`) là **mã hóa nội dung nén**, khác với `Content-Type` và charset. HTTP client/transport có thể cấu hình tự giải nén hoặc trả bytes còn nén; cần biết hành vi của thư viện và header request/response trước khi đưa body vào parser. Nếu đọc stream và giải nén thủ công, áp dụng giới hạn cả **dung lượng nén và dung lượng sau giải nén** để tránh dữ liệu lớn bất thường.

Không nên tự “chữa” payload bằng cách thêm dấu ngoặc, trim mọi whitespace, thay ký tự lỗi hoặc đoán charset khi không có quy tắc trong hợp đồng. Việc tự sửa có thể biến phản hồi hỏng thành dữ liệu nghiệp vụ không đúng mà vẫn báo thành công.

## 6. Xử lý error response khi body cũng có thể rỗng hoặc sai

HTTP status là **tín hiệu chính** để biết request nhận kết quả nào. Body lỗi là dữ liệu bổ sung cho chẩn đoán; không được đặt giả định rằng mọi lỗi đều mang JSON đúng schema.

| Tình huống | Có thể thấy body gì? | Chính sách |
| --- | --- | --- |
| `400 Bad Request` | JSON mô tả validation, đôi khi rỗng | Phân biệt lỗi đầu vào; chỉ hiển thị thông tin đã chuẩn hóa |
| `401 Unauthorized` / `403 Forbidden` | JSON, text hoặc HTML | Kiểm tra credential/quyền; không log token |
| `404 Not Found` | JSON, text hoặc rỗng | Chuyển thành “không tìm thấy” **khi hợp đồng quy định** |
| `409 Conflict` / `412 Precondition Failed` | JSON lỗi hoặc body rỗng | Giải quyết xung đột/ETag, không retry nguyên trạng vô hạn |
| `422 Unprocessable Content` | Thông tin validation nghiệp vụ | Chuẩn hóa lỗi theo hợp đồng |
| `429 Too Many Requests` | JSON, HTML gateway hoặc rỗng | Đọc `Retry-After`, tôn trọng quota và retry budget |
| `502`/`503`/`504` | Error page của proxy, problem JSON hoặc body rỗng | Phân loại lỗi tạm thời; retry theo idempotency/deadline |
| Không có HTTP response hoàn chỉnh | **Không có body lỗi đáng tin cậy** | Xử lý exception DNS/TLS/timeout/reset riêng |

### Problem Details là một định dạng lỗi, không phải DTO thành công

Một API có thể trả:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.partner.example/problems/order-state",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "Order 42 has already shipped",
  "instance": "/v1/orders/42"
}
```

Với `application/problem+json` (Problem Details, RFC 9457), các field như `type`, `title`, `status`, `detail` và `instance` giúp mô tả vấn đề; API có thể bổ sung extension fields. `status` trong body phản ánh mã lỗi của problem document nhưng **HTTP status thực trên response vẫn là nguồn xác định kết quả truyền tải**. Phải xử lý trường hợp hai giá trị mâu thuẫn, không lấy status trong JSON làm nguồn duy nhất.

`detail` có thể chứa nội dung do server/đối tác tạo ra, đôi khi có dữ liệu nhạy cảm. Không ghi nguyên error body vào log, không hiển thị nguyên HTML/chi tiết upstream cho người dùng, và không dùng chuỗi `detail` làm mã lỗi ổn định. Ưu tiên `type` hoặc mã lỗi riêng đã được hợp đồng quy định.

### Khi error body không parse được

Nếu `503` trả HTML hoặc body rỗng:

1. Giữ **status = 503** và các header có ích như `Retry-After`, trace ID.
2. Ghi nhận thêm `error_body_unparseable` hoặc `unexpected_content_type` như **dữ liệu chẩn đoán**.
3. Áp dụng chính sách retry cho `503` **theo method, idempotency và ngân sách thời gian**, không dựa vào khả năng parse JSON lỗi.
4. Không thay lỗi gốc thành “JSON parsing error” duy nhất khiến hệ thống bỏ qua khả năng downstream đang quá tải.

Ngược lại, `200` chứa JSON hỏng nên được phân loại là **response không hợp lệ từ hệ thống đích**; không có lý do mặc định để retry vô hạn chỉ vì JSON parser báo lỗi.

## 7. Thiết kế phân loại lỗi trong adapter

Một adapter bền vững nên phân biệt các nhánh:

```text
PartnerCallResult
  ├── SuccessWithData(value, status, metadata)
  ├── SuccessWithoutData(status, metadata)
  ├── RemoteBusinessError(status, code, safeMessage)
  ├── RemoteHttpError(status, retryAfter?, metadata)
  ├── InvalidRemoteResponse(reason, status?, contentType?)
  └── TransportFailure(kind, status? = absent)
```

Đây là **mô hình gợi ý**, không phải API có sẵn của JDK hay Spring. Tùy ứng dụng có thể dùng sealed types, exception chuyên biệt hoặc `Result<T>`; quan trọng là phân biệt đủ các lớp lỗi để đưa ra quyết định đúng.

Một bộ quy tắc thực hành:

- **Thành công có dữ liệu:** status nằm trong tập được hợp đồng chấp nhận, có body hợp lệ và DTO đã validation.
- **Thành công không có dữ liệu:** chỉ với các status/tình huống được hợp đồng định nghĩa (ví dụ `204` sau PATCH).
- **Lỗi nghiệp vụ từ HTTP:** status và mã lỗi đã được công bố (ví dụ `409 ORDER_ALREADY_SHIPPED`); không cho JSON parse exception làm mất status.
- **Lỗi response không hợp lệ:** status cần body nhưng rỗng, media type bất ngờ, JSON không parse được, DTO sai schema.
- **Lỗi truyền tải:** lỗi không hoàn tất response do timeout, DNS, TLS hoặc kết nối bị ngắt; có thể chưa biết server đã xử lý request chưa.

Không nên dùng một `catch (Exception)` để biến mọi lỗi thành `null`. Việc đó làm xóa dấu vết của lỗi mạng và vi phạm hợp đồng, dẫn đến dữ liệu sai hoặc retry không kiểm soát.

## 8. Ví dụ JDK HttpClient: kiểm tra status, bytes và Content-Type

JDK `HttpClient` (Java 11+) có thể trả **raw bytes** để ứng dụng tự quyết định parse hay không. Ví dụ dưới đây giả định hợp đồng endpoint:

- `GET /v1/orders/42` trả **`200` + JSON object** chứa `id` và `status`, hoặc `404` nếu không tồn tại.
- `200` với body rỗng, JSON `null`, media type khác JSON hoặc DTO sai cấu trúc đều là **vi phạm hợp đồng**.
- Các status khác được phân loại riêng; không tự retry trong hàm này.

Ví dụ sử dụng thư viện Jackson Databind để parse JSON; Jackson là dependency **ngoài JDK**.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.NoSuchElementException;

public final class OrderHttpReader {
    private final HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();
    private final ObjectMapper mapper = new ObjectMapper();

    public JsonNode getOrder() throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.partner.example/v1/orders/42"))
            .timeout(Duration.ofSeconds(4))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<byte[]> response =
            client.send(request, HttpResponse.BodyHandlers.ofByteArray());

        int status = response.statusCode();
        byte[] bytes = response.body();
        if (bytes == null) {
            bytes = new byte[0];
        }

        if (status == 404) {
            throw new NoSuchElementException("Order not found");
        }
        if (status != 200) {
            // Đừng parse error body như DTO thành công.
            throw new IOException("Unexpected partner HTTP status: " + status);
        }
        if (bytes.length == 0) {
            throw new IOException("Partner returned empty HTTP 200 body");
        }

        String contentType =
            response.headers().firstValue("Content-Type").orElse("");
        if (!isApplicationJson(contentType)) {
            throw new IOException("Unexpected response Content-Type");
        }

        final JsonNode root;
        try {
            root = mapper.readTree(bytes);
        } catch (JsonProcessingException ex) {
            throw new IOException("Invalid JSON from partner", ex);
        }

        if (root == null || !root.isObject()
                || !root.path("id").isTextual()
                || !root.path("status").isTextual()) {
            throw new IOException("Partner JSON violates order schema");
        }
        return root;
    }

    private static boolean isApplicationJson(String header) {
        // Ví dụ này chỉ nhận application/json cho endpoint cụ thể.
        String mediaType = header.split(";", 2)[0]
            .trim().toLowerCase(Locale.ROOT);
        return "application/json".equals(mediaType);
    }
}
```

Điểm đáng chú ý:

1. `BodyHandlers.ofByteArray()` giúp nhìn thấy bytes mà không ép JSON parse ngay. Nhưng handler này **đệm toàn bộ body vào bộ nhớ**. Chỉ dùng nguyên mẫu này khi phía đối tác và HTTP transport được giới hạn kích thước hợp lý; nếu có thể nhận body lớn, nên xử lý stream với giới hạn số byte và đóng tài nguyên đúng cách.
2. Hàm `isApplicationJson` **chỉ chấp nhận `application/json`** vì đó là hợp đồng giả định. Nếu endpoint cho phép `application/vnd.partner.order+json`, phải đưa nó vào danh sách media type đã cho phép; không tự cho phép mọi content type.
3. `readTree` có thể trả nút JSON `null` hoặc trả `null` khi không có JSON value; kiểm tra `isObject()`, field bắt buộc và giá trị nghiệp vụ sau khi parse.
4. `HttpClient.send(...)` trả `HttpResponse` cho các mã như `404` hoặc `503` nếu nhận được response hợp lệ; nó **không tự chuyển mọi 4xx/5xx thành exception**. Lỗi kết nối/timeout có thể ném `IOException` và ngắt luồng có thể ném `InterruptedException`.
5. Nếu cần xác thực, thêm header token từ cơ chế quản lý bí mật của ứng dụng; không hardcode token hoặc log raw response. Trong code thực, nên phân loại exception riêng thay vì cùng một `IOException` như ví dụ tối giản.
6. Với response đã bị cắt hoặc giải nén thất bại, HTTP stack có thể ném lỗi trước khi hàm thấy một `HttpResponse<byte[]>` hoàn chỉnh. Không xử lý như `bytes.length == 0`.

Để áp dụng trong production, đặt giới hạn body trước khi decode, cấu hình timeout/deadline, tách mã lỗi có retry được và gửi metric theo loại sự cố. Nếu phải đọc `application/problem+json`, dùng parser/schema lỗi riêng trong nhánh status lỗi.

## 9. Spring RestClient: đọc response và xử lý converter error

Trong Spring `RestClient` (Spring Framework 6.1+), cách gọi thuận tiện thường là:

```java
OrderDto order = restClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .body(OrderDto.class);
```

Cách này phù hợp khi response **đúng hợp đồng**: status thành công, body hợp lệ và có message converter phù hợp. Tuy nhiên:

- Với `204` hoặc một response thành công không có body, lời gọi `body(...)` có thể trả `null`. Không nên gộp trường hợp đó với `200` thiếu body.
- Khi status là `4xx/5xx`, `retrieve()` mặc định ném exception theo status; adapter nên giữ status, headers và body lỗi nếu có.
- Khi JSON hỏng hoặc body không chuyển sang DTO được, Spring có thể ném exception liên quan đọc/chuyển đổi body; lớp exception cụ thể phụ thuộc phiên bản và request factory.
- Có `Content-Type` không có nghĩa body đúng JSON; converter có thể từ chối media type hoặc parse body rồi thất bại.

Để **phân loại theo hợp đồng trước khi deserialize**, có thể đọc bytes và status:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

RestClient restClient = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

try {
    ResponseEntity<byte[]> response = restClient.get()
        .uri("/v1/orders/{id}", "42")
        .retrieve()
        .toEntity(byte[].class);

    int status = response.getStatusCode().value();
    byte[] body = response.getBody() != null
        ? response.getBody() : new byte[0];
    String type = response.getHeaders().getContentType() != null
        ? response.getHeaders().getContentType().toString() : "";

    // Kiểm tra status -> empty body -> type -> JSON -> schema.
    // Theo hợp đồng giả định, 200 + body rỗng là lỗi.
} catch (RestClientResponseException ex) {
    int errorStatus = ex.getStatusCode().value();
    byte[] errorBody = ex.getResponseBodyAsByteArray();
    // Giữ HTTP status để phân loại; errorBody có thể rỗng hoặc HTML.
}
```

**Giới hạn của ví dụ:** `toEntity(byte[].class)` cũng có thể phải lưu body vào RAM; cần cấu hình giới hạn và HTTP transport phù hợp. Nếu cần tự kiểm tra mọi status mà không để `retrieve()` áp dụng mặc định, Spring còn có `exchange((request, response) -> ...)` để xử lý status/headers/body ở mức thấp hơn; khi sử dụng `exchange`, code tự chịu trách nhiệm phân loại status. Thống nhất một cách phân loại trong adapter để không bỏ sót các nhánh lỗi.

Với endpoint trả `204` theo hợp đồng, nên dùng `toBodilessEntity()` hoặc cách xử lý riêng lưu status/headers; không coi `null` từ `body(OrderDto.class)` là DTO rỗng hợp lệ cho mọi thao tác.

## 10. Spring WebClient: bodyToMono có thể hoàn thành rỗng

`WebClient` sử dụng mô hình reactive. Với:

```java
Mono<OrderDto> result = webClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .bodyToMono(OrderDto.class);
```

Một response thành công **không có body** thường làm `Mono<OrderDto>` hoàn thành mà không phát ra giá trị. Việc dùng `defaultIfEmpty(new OrderDto(...))` một cách chung chung sẽ **che giấu** trường hợp `200` rỗng trái hợp đồng. Cần kiểm tra status và có/không có body riêng trước khi tạo default nghiệp vụ.

Có thể lấy status, headers và bytes:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .codecs(config -> config.defaultCodecs()
        .maxInMemorySize(64 * 1024)) // Giới hạn cho body được buffer.
    .build();

Mono<ResponseEntity<byte[]>> rawResponse = webClient.get()
    .uri("/v1/orders/{id}", "42")
    .exchangeToMono(response -> response.toEntity(byte[].class));

Mono<String> outcome = rawResponse.map(entity -> {
    int status = entity.getStatusCode().value();
    byte[] body = entity.getBody() != null
        ? entity.getBody() : new byte[0];

    if (status == 204) {
        return "success-without-body"; // Chỉ nếu hợp đồng cho phép.
    }
    if (status == 200 && body.length == 0) {
        return "invalid-empty-body";
    }
    if (status >= 400) {
        return "remote-http-error"; // Lưu status, headers.
    }
    return "inspect-content-type-and-schema";
});
```

Đoạn mã biểu diễn **cách lấy dữ kiện trước khi phân loại**. Trong ứng dụng thật, trả về loại kết quả/exception riêng, kiểm tra `Content-Type` (qua `entity.getHeaders()`), parse JSON và validate schema; các chuỗi `outcome` chỉ là nhãn minh họa, không phải kết quả nghiệp vụ. `64 KiB` là giới hạn minh họa cho bộ đệm codec, cần chọn theo API và kích thước DTO dự kiến, không phải mức bắt buộc chung.

`exchangeToMono(...)` cho phép ứng dụng xử lý status khác nhau trong cùng nhánh. Với `retrieve()`, status `4xx/5xx` mặc định là lỗi; với `exchangeToMono`, phải **tự phân loại** hoặc tạo error signal. Dù dùng API nào, hãy bảo đảm response body được tiêu thụ hoặc giải phóng đúng cách để HTTP transport có thể quản lý kết nối.

Nếu parse phản hồi bằng `bodyToMono(OrderDto.class)`, lỗi decode hoặc mismatch DTO được phát qua **reactive error signal**. Nếu dùng operator `onErrorResume` hoặc `retryWhen`, không bắt mọi lỗi parse rồi tự retry: phải phân biệt lỗi dữ liệu đối tác với lỗi mạng tạm thời và xem lại idempotency của request.

## 11. Xử lý đúng khi các loại lỗi gặp nhau

Ví dụ một client gọi API giao hàng, gặp các trường hợp:

| Quan sát | Phân loại ưu tiên | Hành động đề xuất |
| --- | --- | --- |
| `GET 200`, JSON object đúng schema | Thành công | Trả DTO |
| `GET 200`, 0 byte | Response vi phạm hợp đồng (nếu phải có object) | Báo lỗi đối tác, không biến thành “không tìm thấy” |
| `PATCH 204`, 0 byte | Thành công không có content | Trả kết quả thao tác/metadata |
| `GET 200`, body `null` | JSON hợp lệ nhưng trái schema nếu yêu cầu object | Báo lỗi schema |
| `GET 200`, `Content-Type: text/html` | Media type không phù hợp | Điều tra proxy/login/route, không parse như JSON |
| `GET 200`, `Content-Type: application/json`, HTML body | JSON sai cú pháp | Báo invalid remote response |
| `GET 200`, JSON đúng cú pháp nhưng thiếu `id` | Dữ liệu sai schema | Không trả DTO thiếu field một cách im lặng |
| `GET 503`, `Content-Type: text/html` | Lỗi HTTP tạm thời, error body không đúng format JSON dự kiến | Giữ `503` và header; retry theo chính sách |
| `POST 504` sau khi server có thể đã xử lý | Kết quả nghiệp vụ **chưa xác định** | Kiểm tra idempotency/đối soát trước khi retry |
| `GET` lỗi DNS/TLS/timeout | Lỗi truyền tải, có thể không có HTTP status | Retry có giới hạn nếu an toàn |
| `GET` bắt đầu nhận body rồi connection reset | Lỗi truyền tải/body chưa hoàn chỉnh | Đừng parse bytes dở như response đầy đủ |

### Retry có phụ thuộc việc JSON parse được không?

Có, nhưng không theo kiểu “parse hỏng thì retry”. Quyết định retry phải dựa vào **tính chất lỗi + phương thức + hợp đồng + ngân sách thời gian**:

- `503` kèm error body sai JSON: giữ status `503`, cân nhắc retry nếu method/idempotency cho phép, và tôn trọng `Retry-After` nếu có.
- `200` với response rỗng hoặc sai schema: đây thường là **lỗi hợp đồng**, nên cảnh báo phía đối tác; chỉ retry nếu API có quy định lỗi tạm thời đặc thù và đảm bảo không gây tác dụng phụ.
- Connection reset hoặc timeout chưa có response hoàn chỉnh: không chắc server chưa xử lý, nhất là POST/PATCH; cần idempotency key hoặc đối soát.
- `400`, `401`, `403`, `409`, `412`: sửa đầu vào, credential hoặc xử lý xung đột theo hợp đồng; không retry y nguyên một cách vô hạn.

Timeout trên request và giới hạn bộ nhớ đọc body là hai cơ chế **khác nhau**. Body quá lớn có thể dẫn đến hết bộ nhớ/buffer limit, còn thời gian tải body dài có thể vượt deadline. Cần kiểm soát đồng thời; không tăng timeout để “sửa” lỗi media type hoặc JSON không hợp lệ.

## 12. Bảo mật và khả năng quan sát

### Không hiển thị nguyên body lỗi không tin cậy

HTML từ proxy, JSON lỗi của nhà cung cấp hoặc chuỗi nhập của người dùng đều là **dữ liệu không tin cậy**. Không nhúng nguyên HTML/`detail` vào trang web, không đưa nội dung vào log ở mức INFO và không để exception vô tình in token, cookie, thông tin cá nhân hay nội dung thanh toán.

Trong log/metric có thể ghi:

```text
partner=shipping-api
method=GET
route=/v1/orders/{id}
http_status=200
expected_media_type=application/json
actual_media_type=text/html
body_bytes=317
error_kind=unexpected_content_type
elapsed_ms=231
trace_id=<trace-id>
```

Với `204` hợp lệ, metric có thể ghi `error_kind=none`, `body_bytes=0`. Với lỗi kết nối chưa có HTTP response, **không bịa** `http_status=500` hoặc `http_status=0` nếu hệ thống chưa định nghĩa rõ sentinel; có thể để trống status và ghi `error_kind=transport_timeout`.

Tránh đặt nguyên URI có query chứa dữ liệu nhạy cảm làm metric label; dùng route template. Nếu cần lưu mẫu payload để điều tra, áp dụng chính sách dữ liệu, redaction, giới hạn kích thước và quyền truy cập. Đối với API dùng trace propagation, ghi correlation ID để nối log ở client, gateway và backend.

### Quan sát cấu trúc lỗi theo giai đoạn

Một sơ đồ metric hữu ích có thể tách:

```text
partner_call_total{outcome="success"}
partner_call_total{outcome="remote_http_error",status="503"}
partner_call_total{outcome="invalid_response",reason="empty_body"}
partner_call_total{outcome="invalid_response",reason="wrong_content_type"}
partner_call_total{outcome="invalid_response",reason="malformed_json"}
partner_call_total{outcome="invalid_response",reason="schema_mismatch"}
partner_call_total{outcome="transport_failure",reason="timeout"}
```

Tên metric chỉ là minh họa; chọn theo chuẩn quan sát của hệ thống. Không đưa ID đơn hàng, raw query, response body hoặc thông báo lỗi tùy ý làm label vì có thể gây lộ dữ liệu và tăng cardinality.

## 13. Kiểm thử bằng HTTP stub và tình huống mạng bất thường

Nên dùng WireMock, MockWebServer hoặc HTTP server cục bộ để kiểm soát **status, headers, body bytes, độ trễ và kết nối**. Kiểm thử adapter với HTTP client thật; chỉ mock một Java method không đủ để phát hiện sai media type, decode hoặc response bị cắt.

| Tình huống stub trả về | Điều cần khẳng định |
| --- | --- |
| `204` không body | Adapter báo thành công không dữ liệu theo hợp đồng, không gọi JSON parser |
| `205` hoặc `HEAD 200` không body | Chỉ đọc status/header, không mặc định parse body |
| `304` với ETag và cache có sẵn | Dùng cache phù hợp; không tạo DTO từ response 304 |
| `GET 200` + body rỗng | Lỗi hợp đồng nếu endpoint yêu cầu JSON object |
| `GET 200` + `null` | Phân biệt JSON null với body dài 0 byte; validation đúng |
| `GET 200` + `{}` hoặc `[]` | Phân biệt object/array rỗng với thiếu dữ liệu |
| `GET 200` + header JSON + JSON hợp lệ | Deserialize và validate đúng DTO |
| `GET 200` + thiếu `Content-Type` | Từ chối hoặc fallback theo chính sách riêng đã được công bố |
| `GET 200` + `text/html` và trang login | Phân loại wrong content type; không hiển thị HTML thô |
| `GET 200` + header JSON nhưng body HTML | Báo JSON malformed, giữ status/metadata |
| `GET 200` + JSON cắt dở | Báo syntax error nếu framing hoàn chỉnh; transport error nếu stream/truyền tải lỗi |
| `GET 200` + JSON đúng cú pháp nhưng field sai | Báo schema mismatch |
| `GET 200` + payload cực lớn | Giới hạn dung lượng hoạt động, không gây OOM |
| `GET 200` + gzip sai hoặc charset không hợp lệ | Phân loại decode/transport theo cấu hình |
| `404` không body | Giữ status, map not-found khi hợp đồng quy định |
| `409` + `application/problem+json` | Parse đúng schema lỗi; giữ status và loại lỗi nghiệp vụ |
| `503` + HTML hoặc body rỗng | Giữ status `503` và retry budget; không đánh mất lỗi HTTP |
| `429` + `Retry-After` | Không retry vô hạn; tôn trọng quota, tính an toàn nghiệp vụ |
| Socket reset khi nhận body | Lỗi truyền tải, không coi bytes chưa đủ là response thành công |
| Timeout trước khi có response | Không có HTTP status hợp lệ; xử lý exception riêng |

### Kiểm thử dạng bảng với cùng một endpoint

Giả sử API quy định `GET /v1/orders/42` phải trả `200` với JSON object:

```text
Test 1:
  status=200; Content-Type=application/json
  body={"id":"42","status":"PAID"}
  => SuccessWithData

Test 2:
  status=200; Content-Type=application/json
  body=<0 bytes>
  => InvalidRemoteResponse(empty_body)

Test 3:
  status=200; Content-Type=text/html
  body=<html>Login</html>
  => InvalidRemoteResponse(wrong_content_type)

Test 4:
  status=200; Content-Type=application/json
  body={"id":
  => InvalidRemoteResponse(malformed_json)

Test 5:
  status=503; Content-Type=text/html
  body=<html>Upstream timeout</html>
  => RemoteHttpError(status=503, unexpected_error_body_type)

Test 6:
  socket đóng giữa body, Content-Length thông báo dài hơn dữ liệu nhận
  => TransportFailure(incomplete_response)
```

Các test phải assert **phân loại lỗi, HTTP status nếu có, quyết định retry và dữ liệu log/metric**. Không yêu cầu parser trả cùng một exception class trên mọi JDK hoặc phiên bản Spring; adapter nên cung cấp một mô hình lỗi ổn định cho nghiệp vụ.

## 14. Tình huống thực hành và câu hỏi tự kiểm tra

Một ứng dụng mua hàng gọi ba endpoint:

- `GET /v1/orders/42`: thành công trả JSON `OrderDto`, không tìm thấy trả `404`.
- `PATCH /v1/orders/42`: cập nhật thành công trả `204`.
- `POST /v1/payments`: tạo thanh toán, có thể trả `201` với JSON giao dịch hoặc lỗi `503` từ gateway.

**Câu hỏi 1:** GET nhận `200`, body chỉ chứa khoảng trắng. Có nên tạo `new OrderDto()` mặc định?

**Trả lời:** Không. Khoảng trắng không tạo thành một JSON value; hợp đồng đang yêu cầu object. Đây là lỗi response không hợp lệ, không phải đơn hàng trống hợp lệ.

**Câu hỏi 2:** PATCH trả `204`, header `Content-Type` không có. Có phải lỗi?

**Trả lời:** Không, nếu hợp đồng quy định thành công không body. Không cần media type của body không tồn tại; xử lý status/metadata, không cố deserialize.

**Câu hỏi 3:** POST thanh toán trả `503` cùng HTML từ gateway. Có nên coi đó chỉ là JSON parse exception rồi retry?

**Trả lời:** Không. Giữ `503` và dữ kiện body lỗi không thuộc định dạng mong đợi, sau đó quyết định retry dựa vào idempotency key, trạng thái giao dịch có thể đã được xử lý và ngân sách thời gian.

**Câu hỏi 4:** GET trả `200` với `application/json` và body `[]`. JSON parse thành công; đã đủ chưa?

**Trả lời:** Chưa. Nếu hợp đồng yêu cầu một object `OrderDto`, array là sai schema. Với endpoint danh sách, `[]` có thể hoàn toàn hợp lệ.

**Câu hỏi 5:** HTTP client ném `HttpTimeoutException` trước khi có response. Có nên gán `http_status=504`?

**Trả lời:** Không. `504 Gateway Timeout` là một HTTP status chỉ có khi nhận được response mang mã đó. Timeout nội bộ client là lỗi I/O riêng; ghi nhận exception và tình trạng chưa có status.

## 15. Checklist xử lý phản hồi tin cậy

- [ ] Có hợp đồng cụ thể về **method, status hợp lệ, body bắt buộc/tùy chọn và media type** cho từng endpoint.
- [ ] Đã xử lý đúng các trường hợp **HEAD, 204, 205, 304** không có content.
- [ ] Không biến `200` body rỗng thành DTO rỗng, not-found hoặc success nếu hợp đồng yêu cầu JSON.
- [ ] Phân biệt **0 byte, JSON `null`, `{}`, `[]`, whitespace** và JSON object hợp lệ.
- [ ] So sánh `Content-Type` theo media type; hỗ trợ `; charset=...` và các `+json` **đã được hợp đồng cho phép**.
- [ ] Không parse HTML, text hoặc bytes nhị phân như JSON chỉ vì request gửi `Accept: application/json`.
- [ ] Đã phân biệt **JSON sai cú pháp, schema sai, charset/content encoding sai** và **truyền tải chưa hoàn chỉnh**.
- [ ] Với HTTP lỗi, giữ status/header ngay cả khi error body rỗng, không parse được hoặc sai media type.
- [ ] Có chính sách đọc response body giới hạn dung lượng và bảo vệ dữ liệu nhạy cảm.
- [ ] Retry dựa vào **status/loại lỗi, idempotency, deadline**, không đơn giản dựa vào parser exception.
- [ ] JDK `HttpClient`, Spring `RestClient` và `WebClient` đều có test cho empty body, wrong media type, malformed JSON, schema mismatch và network reset.
- [ ] Metric/log/trace phân loại rõ **remote HTTP error**, **invalid remote response** và **transport failure**.

**Ghi nhớ:** Một response tin cậy được xử lý theo đúng thứ tự **method/status → sự hiện diện của body → Content-Type → decode/parse → schema/nghiệp vụ**. `204` không có body có thể hoàn toàn đúng; `200` có body rỗng, sai media type hoặc JSON hỏng có thể là vi phạm hợp đồng. Khi response là lỗi HTTP, luôn giữ status và header ngay cả khi error body không đọc được, để ứng dụng đưa ra quyết định đúng về retry, quan sát và xử lý nghiệp vụ.
