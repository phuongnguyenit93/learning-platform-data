# Đọc status, headers và body thay vì chỉ lấy dữ liệu trả về

## 1. Vì sao chỉ lấy DTO từ HTTP response là chưa đủ?

Trong ứng dụng tích hợp dịch vụ, lời gọi như `fetchOrder("OD-123")` thường được kỳ vọng trả về một đối tượng đơn hàng. Nhưng HTTP server không chỉ trả dữ liệu: nó trả về **một thông điệp phản hồi** có **mã trạng thái (status)**, **các trường header** và **nội dung (body)**. Ba phần này cùng quyết định điều gì đã xảy ra và ứng dụng phải làm gì tiếp theo.

Ví dụ:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/OD-123
ETag: "order-v1"
X-Request-ID: req-7b12

{"id":"OD-123","status":"CREATED"}
```

Nếu chỉ đọc JSON thành DTO rồi bỏ qua mọi thứ khác, ứng dụng không biết rằng đây là phản hồi **tạo mới tài nguyên** (`201`), không giữ được vị trí tài nguyên mới (`Location`), mất phiên bản để cập nhật có điều kiện (`ETag`) và thiếu mã liên hệ để chẩn đoán yêu cầu (`X-Request-ID`).

Trong chương **Phản hồi và lỗi** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, bài này tập trung vào việc đọc và diễn giải **toàn bộ HTTP response**. Mục tiêu chung của module là thiết kế HTTP client tin cậy: tạo URI, method và header đúng hợp đồng; kiểm soát xác thực, timeout, retry, kết nối; quan sát và kiểm thử cả các tình huống mạng bất thường. Đọc response đúng là điểm kết nối giữa giao thức HTTP với quyết định nghiệp vụ.

Sau bài này, bạn có thể:

- Xác định ý nghĩa status, headers và body đối với từng kiểu lời gọi API.
- Phân biệt **server trả status lỗi** với **không nhận được response hoàn chỉnh**.
- Xử lý những response không có body, tạo mới, xử lý bất đồng bộ, cache, dữ liệu một phần và hạn chế tần suất.
- Thực hành lấy đầy đủ thông tin response với JDK `HttpClient`, Spring `RestClient` và `WebClient`.
- Thiết kế lớp ánh xạ response thành kết quả nghiệp vụ, đo đạc và kiểm thử lỗi mà không làm mất thông tin quan trọng.

## 2. Ba thành phần của HTTP response

```mermaid
flowchart TD
    A["HTTP response nhận từ API"] --> B["Status: server báo kết quả gì?"]
    A --> C["Headers: quy tắc xử lý và metadata nào?"]
    A --> D["Body: dữ liệu hay chi tiết lỗi nào?"]
    B --> E["Diễn giải theo hợp đồng API"]
    C --> E
    D --> E
    E --> F["DTO hoặc kết quả nghiệp vụ"]
    E --> G["Lỗi có phân loại và hành động phù hợp"]
```

### 2.1. Status: kết quả ở mức giao thức

Mã trạng thái HTTP gồm ba chữ số, chia thành các nhóm 1xx, 2xx, 3xx, 4xx và 5xx. Status cho biết cách server hoặc thành phần HTTP trung gian phản hồi **yêu cầu này**; nó **không tự chứng minh** toàn bộ hành động nghiệp vụ cấp cao đã hoàn tất.

### 2.2. Headers: hướng dẫn cách hiểu hoặc xử lý response

Headers có thể mô tả media type (`Content-Type`), cách mã hóa nội dung (`Content-Encoding`), phiên bản tài nguyên (`ETag`), đích vừa được tạo (`Location`), điều kiện cache (`Cache-Control`) hoặc gợi ý thời điểm thử lại (`Retry-After`).

Tên header **không phân biệt hoa/thường**; một số field có nhiều giá trị. Không được suy luận rằng mọi giá trị đều có thể nối hoặc tách bằng dấu phẩy. Ví dụ các dòng `Set-Cookie` cần giữ riêng theo cú pháp cookie.

### 2.3. Body: biểu diễn của dữ liệu hoặc lỗi

Body có thể là JSON, văn bản, ảnh, dữ liệu nhị phân, một dòng sự kiện hoặc **không tồn tại**. Có response thành công mà không có body; có response lỗi mang body rất hữu ích; và có response status thành công nhưng body bị cắt, sai media type hoặc không hợp lệ theo schema.

**Nguyên tắc:** hãy đọc **status trước**, xem **headers cần thiết**, rồi mới chọn **cách đọc và diễn giải body** theo hợp đồng API. Không mặc định mọi phản hồi đều là một JSON DTO.

## 3. Phân loại status và hành động thường gặp

| Nhóm | Ý nghĩa HTTP | Ví dụ | Điều client cần quyết định |
| --- | --- | --- | --- |
| **1xx** | Thông tin/trạng thái trung gian | `100 Continue`, `103 Early Hints` | Thư viện thường xử lý ở tầng giao thức; không nhầm với response cuối cùng của nghiệp vụ |
| **2xx** | Xử lý thành công ở mức HTTP | `200`, `201`, `202`, `204`, `206` | Có body hay không? Công việc đã xong chưa? Có metadata quan trọng không? |
| **3xx** | Chuyển hướng hoặc sử dụng trạng thái cache | `301`, `302`, `303`, `304`, `307`, `308` | Có được phép redirect? Có cache hợp lệ để dùng với `304` không? |
| **4xx** | Yêu cầu không thể đáp ứng như gửi, hoặc bị từ chối | `400`, `401`, `403`, `404`, `409`, `412`, `422`, `429` | Lỗi input, quyền, xung đột hay giới hạn tần suất? Có thể sửa hoặc retry không? |
| **5xx** | Server hoặc thành phần trung gian gặp vấn đề | `500`, `502`, `503`, `504` | Có thể tạm thời? Request đã được xử lý ở backend chưa? Retry có an toàn không? |

Các ví dụ cần nhớ:

- **`200 OK`:** request thành công, response có thể chứa biểu diễn dữ liệu; vẫn cần kiểm tra tính hợp lệ của dữ liệu.
- **`201 Created`:** tài nguyên đã được tạo; `Location` có thể chỉ ra tài nguyên mới. Không nên bỏ qua header chỉ vì body đã có ID.
- **`202 Accepted`:** server đã chấp nhận xử lý nhưng công việc **có thể chưa hoàn tất**. Phải dựa vào API contract để biết cách kiểm tra tiến độ hoặc kết quả.
- **`204 No Content`:** thành công nhưng **không có nội dung phản hồi**; đừng cố parse JSON rỗng.
- **`206 Partial Content`:** chỉ trả một phần nội dung, thường đi với `Content-Range`; không được giả định đã có toàn bộ file.
- **`304 Not Modified`:** phản hồi cho yêu cầu có điều kiện; **không chứa body của tài nguyên**. Client dùng lại representation đã cache theo điều kiện HTTP phù hợp.
- **`401 Unauthorized`:** thường liên quan xác thực; `WWW-Authenticate` có thể nêu thách thức xác thực. `403 Forbidden` cho biết server từ chối quyền truy cập, dù có hoặc không có thông tin đăng nhập.
- **`404 Not Found`:** tài nguyên không được tìm thấy theo cách server muốn biểu thị; ánh xạ ra “không tồn tại” hay lỗi tích hợp phải dựa vào contract.
- **`409 Conflict`, `412 Precondition Failed`:** liên quan trạng thái tài nguyên và điều kiện thực thi; không tự động retry ghi đè.
- **`422 Unprocessable Content`:** server hiểu nội dung nhưng không xử lý được theo ngữ nghĩa đã quy định.
- **`429 Too Many Requests`:** server giới hạn tần suất; đọc `Retry-After` nếu có và tôn trọng chính sách giới hạn tải.
- **`503 Service Unavailable`:** tạm thời không sẵn sàng trong một số trường hợp; có thể kèm `Retry-After`, nhưng không bảo đảm mọi request đều an toàn để gửi lại.

**Không nên quy mọi status khác `200` thành thất bại.** Một API có thể quy định `201`, `202` hoặc `204` là kết quả đúng; `304` mang ngữ nghĩa bình thường trong chu trình cache. Ngược lại, **không nên quy mọi 2xx thành nghiệp vụ hoàn tất**: `202` là ví dụ rõ nhất.

## 4. Đọc headers để ra quyết định đúng

### 4.1. Các header tác động trực tiếp đến hành vi client

| Header | Ngữ cảnh thường gặp | Cách sử dụng đúng |
| --- | --- | --- |
| `Content-Type` | Response có body | Chọn decoder thích hợp; kiểm tra media type và charset theo contract |
| `Content-Encoding` | Nội dung được nén/mã hóa biểu diễn | Xử lý qua decoder/transport tương thích; không coi byte nén là JSON thô |
| `Location` | `201` hoặc redirect 3xx | Xác định tài nguyên được tạo hoặc URL chuyển hướng theo hợp đồng và chính sách bảo mật |
| `ETag` | Đọc/cập nhật tài nguyên | Lưu validator; dùng với `If-None-Match` hoặc `If-Match` khi API hỗ trợ |
| `Last-Modified` | Cache/đọc có điều kiện | Có thể gửi `If-Modified-Since` trong request tiếp theo |
| `Cache-Control` | Cache | Quyết định lưu, tái sử dụng hoặc xác thực lại representation |
| `Retry-After` | Thường gặp với `429`/`503`, một số 3xx | Xem thời điểm retry nếu thao tác an toàn và ngân sách thời gian cho phép |
| `WWW-Authenticate` | `401` | Hiểu cơ chế xác thực được yêu cầu; tránh retry mù với token sai |
| `Allow` | `405 Method Not Allowed` | Nhận biết phương thức được server công bố cho tài nguyên |
| `Content-Range` | `206` hoặc `416` | Xác định phần byte được phục vụ hoặc khoảng không hợp lệ |
| `X-Request-ID` / `traceparent` | Quan sát, tùy contract | Liên hệ log và trace giữa các dịch vụ |

**Không phải mọi API đều dùng toàn bộ các header này.** Nhiều header phụ thuộc quy ước server. Một số hệ thống dùng header tùy chỉnh để thông báo hạn mức, nhưng không nên tự suy ra một tên cụ thể là tiêu chuẩn bắt buộc.

### 4.2. `Retry-After` phải được diễn giải đúng

Giá trị `Retry-After` có thể là:

1. **Số giây chờ** (*delay-seconds*), ví dụ `Retry-After: 10`.
2. **Một HTTP-date**, ví dụ `Retry-After: Wed, 21 Oct 2015 07:28:00 GMT`.

Không phải lúc nào cũng có header này; giá trị có thể không hợp lệ hoặc thời điểm đã ở quá khứ. Client nên có parser phù hợp, giới hạn thời gian chờ, áp dụng deadline tổng thể và không retry khi thao tác không an toàn. Không dùng `Integer.parseInt(...)` cho mọi giá trị rồi giả định header luôn là một số.

### 4.3. Header có thể lặp và có cách diễn giải riêng

Ví dụ response:

```http
HTTP/1.1 200 OK
Cache-Control: private
Cache-Control: max-age=60
Set-Cookie: session=abc; Path=/; Secure; HttpOnly
Set-Cookie: theme=dark; Path=/; SameSite=Lax

{"ok":true}
```

`Cache-Control` có cú pháp directive dạng danh sách, trong khi các dòng `Set-Cookie` **không được gộp tùy tiện bằng dấu phẩy**. API như `allValues(...)` hoặc `HttpHeaders.get(...)` thường trả danh sách **giá trị field**, không tự parse đầy đủ cú pháp nội bộ của từng field. Với cookie, sử dụng cookie handler nếu cần quản lý trạng thái phiên.

### 4.4. Redirect có thể thay đổi đích và ngữ cảnh xác thực

Nếu response là `301`, `302`, `303`, `307` hoặc `308`, client cần tuân thủ chính sách redirect của thư viện và hợp đồng API. Khác nhau về việc giữ/đổi method khi redirect có thể ảnh hưởng nghiệp vụ; **`307` và `308` yêu cầu giữ nguyên method khi tự động chuyển hướng**. Không gắn token của dịch vụ A vào mọi host được trỏ tới bởi `Location`. Nếu ứng dụng cần quan sát chính xác redirect trung gian, có thể cần tắt auto-follow và xử lý thủ công trong phạm vi được phép.

## 5. Không phải response nào cũng có body

Một lỗi phổ biến là **luôn gọi JSON parser**, sau đó coi lỗi “unexpected end of input” là API bị hỏng. Thực tế có những response đúng chuẩn mà không có body.

| Tình huống | Có nên mong chờ body? | Cách xử lý |
| --- | --- | --- |
| `204 No Content` | Không | Trả kết quả thành công không có payload |
| `205 Reset Content` | Không được tạo nội dung phản hồi | Xử lý thành công và thông điệp đặt lại trạng thái giao diện nếu có ý nghĩa |
| `304 Not Modified` | Không | Sử dụng cache đã có khi thỏa điều kiện |
| Request `HEAD` | Không có response content, dù có metadata mô tả representation | Dùng status và headers; không parse body |
| `202 Accepted` | Có thể có hoặc không | Đọc thông tin theo dõi nếu contract có, không giả định tác vụ đã xong |
| `200 OK` | Tùy contract/method | Không suy đoán luôn có JSON; phát hiện thiếu dữ liệu bắt buộc |
| `206 Partial Content` | Có phần nội dung tương ứng | Kiểm tra phạm vi, không coi là đủ toàn bộ nội dung |

Đối với response thành công có body rỗng trái contract, hãy ghi nhận **lỗi dữ liệu hoặc hợp đồng API**. Đối với status không cho phép body, đừng ép decoder chạy rồi báo lỗi sai nguyên nhân.

### 5.1. Kết hợp `201 Location` với nội dung trả về

Một API tạo tài nguyên có thể trả:

```http
HTTP/1.1 201 Created
Location: /v1/orders/OD-123
ETag: "order-v1"
Content-Type: application/json

{"id":"OD-123","state":"CREATED"}
```

Nếu hệ thống cần theo dõi trạng thái mới nhất, có thể lưu `Location` hoặc ID do contract quy định. Nếu cần cập nhật có điều kiện, lưu `ETag`. **Đừng ghép dữ liệu từ hai nguồn mâu thuẫn mà không kiểm tra:** nếu body báo ID A nhưng `Location` trỏ ID B, cần xử lý như khác biệt hợp đồng.

### 5.2. `202 Accepted` và tác vụ xử lý nền

Ví dụ API xuất báo cáo trả `202` cùng một URL theo dõi:

```http
HTTP/1.1 202 Accepted
Location: /v1/jobs/JOB-42
Content-Type: application/json

{"jobId":"JOB-42","state":"QUEUED"}
```

Điều này chỉ cho biết request đã được nhận để xử lý. API có thể cung cấp endpoint `GET /v1/jobs/JOB-42` hoặc webhook để xem kết quả; phải đọc **hợp đồng API** để biết cơ chế phù hợp. Không tự đánh dấu báo cáo đã hoàn tất chỉ vì nhận 2xx.

## 6. Body dữ liệu khác body mô tả lỗi

Nhiều API trả JSON cả khi thành công lẫn khi báo lỗi, nhưng **schema thường khác nhau**:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
X-Request-ID: req-7b12

{
  "type": "https://errors.example.com/invalid-quantity",
  "title": "Invalid quantity",
  "status": 422,
  "detail": "Quantity must be greater than zero",
  "instance": "/v1/orders/requests/req-7b12"
}
```

`application/problem+json` là media type dành cho **Problem Details** (được định nghĩa trong RFC 9457). Các trường phổ biến gồm `type`, `title`, `status`, `detail` và `instance`; API có thể bổ sung những trường mở rộng đã quy định. **Không phải mọi API đều sử dụng Problem Details**: một server khác có thể dùng JSON riêng, văn bản ngắn, trang HTML do proxy phát sinh hoặc body rỗng.

Đối với lớp tích hợp:

- Đọc **status HTTP từ response** làm kết quả giao thức. Trường `status` trong body Problem Details là thông tin mô tả; nếu mâu thuẫn, cần ghi nhận lỗi contract thay vì tin body mù quáng.
- Kiểm tra `Content-Type` trước khi chọn cách giải mã; hỗ trợ những định dạng lỗi được API công bố.
- Không để lỗi parse error-body **che mất** status HTTP thực sự. Có thể lưu chi tiết “HTTP 422 + error body không hợp lệ” để chẩn đoán.
- Không hiển thị nguyên `detail` từ dịch vụ ngoài cho người dùng nếu có thể chứa dữ liệu nhạy cảm; ánh xạ thành thông báo phù hợp.
- Giới hạn kích thước body lỗi trước khi đưa vào log, metric hoặc exception.

### 6.1. “HTTP thành công” vẫn có thể là lỗi nghiệp vụ

Ví dụ `200 OK` kèm dữ liệu:

```json
{
  "sku": "SKU-42",
  "available": -5
}
```

Nếu hợp đồng nghiệp vụ quy định `available` không âm, dữ liệu này không thể được sử dụng dù response là `200` và JSON parse thành công. Lỗi có thể nằm ở **dữ liệu**, **schema** hoặc **quy tắc miền nghiệp vụ**. Cần kiểm tra các lớp này trước khi trả DTO cho ứng dụng.

## 7. Phân biệt bốn nhóm kết quả của một HTTP call

```mermaid
flowchart TD
    A["Gửi request"] --> B{"Nhận được response HTTP hoàn chỉnh?"}
    B -->|Không| N["Lỗi mạng / TLS / timeout / body bị cắt"]
    B -->|Có| C{"Status và headers có hợp lệ theo contract?"}
    C -->|Không| H["Lỗi HTTP / hợp đồng giao thức"]
    C -->|Có| D{"Body cần đọc có hợp lệ?"}
    D -->|Không| P["Lỗi decode / schema"]
    D -->|Có| E{"Dữ liệu thỏa quy tắc nghiệp vụ?"}
    E -->|Không| V["Lỗi nghiệp vụ"]
    E -->|Có| S["Kết quả thành công"]
```

| Loại tình huống | Quan sát thấy gì? | Ví dụ | Hướng xử lý |
| --- | --- | --- | --- |
| **Kết quả HTTP theo contract** | Có status, headers và body hợp lệ nếu cần | `200` với DTO, `204` không body, `304` với cache | Trả kết quả phù hợp với ý nghĩa của status |
| **HTTP trả lỗi** | Đã nhận status 4xx/5xx, có thể có error body | `404`, `429`, `503` | Ánh xạ loại lỗi, đọc header hỗ trợ và policy retry |
| **Lỗi truyền tải** | Không có response HTTP hoàn chỉnh để dùng | DNS lỗi, handshake TLS thất bại, reset kết nối, timeout, body bị cắt | Báo lỗi transport; không tự bịa status `500` do server gửi |
| **Lỗi giải mã/hợp đồng/nghiệp vụ** | Response có thể là 2xx nhưng body sai | `200` trả HTML thay JSON, trường bắt buộc thiếu | Báo lỗi decode/contract, không đánh dấu nghiệp vụ thành công |

Ranh giới giữa “đã nhận response” và “đọc xong body” rất quan trọng. Một client streaming có thể nhận được **status `200` và headers trước**, rồi thất bại trong lúc đọc body. Khi đó status tồn tại nhưng **kết quả nghiệp vụ chưa hoàn chỉnh**. Không coi response là thành công chỉ vì đã nhìn thấy status 2xx.

### 7.1. Timeout không chứng minh server chưa xử lý request

Giả sử client gửi `POST /payments` và bị read timeout. Server có thể đã tạo thanh toán, nhưng response bị thất lạc. Nếu client tự động retry như một request mới, có thể thu tiền hai lần.

**Quyết định retry phải xét idempotency và API contract**: ví dụ server hỗ trợ `Idempotency-Key` cho cùng một giao dịch, hoặc cung cấp endpoint truy vấn trạng thái. Việc client nhận `503` hay gặp timeout chỉ là **thông tin kỹ thuật**; chưa đủ để quyết định gửi lại một thao tác có tác dụng phụ.

## 8. Thực hành JDK `HttpClient`: đọc đủ ba phần

JDK `java.net.http.HttpClient` (Java 11+) cho phép lấy đối tượng `HttpResponse<T>` gồm `statusCode()`, `headers()`, `body()` và `version()`. Một đặc điểm quan trọng: **status 4xx/5xx thường không khiến `send()` tự ném ngoại lệ**. Client vẫn có thể trả `HttpResponse` để ứng dụng chủ động phân loại.

Ví dụ dưới đây minh họa một request kiểm tra phiên bản đơn hàng; URI là địa chỉ giả định, chưa phải endpoint thật:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Optional;

public final class ReadFullResponse {
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static void main(String[] args)
            throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.com/v1/orders/OD-123"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = CLIENT.send(
                request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        Optional<String> contentType =
                response.headers().firstValue("Content-Type");
        Optional<String> etag =
                response.headers().firstValue("ETag");
        Optional<String> requestId =
                response.headers().firstValue("X-Request-ID");

        System.out.println("HTTP status = " + status);
        System.out.println("HTTP version = " + response.version());
        System.out.println("Content-Type = " + contentType.orElse("(none)"));
        System.out.println("ETag = " + etag.orElse("(none)"));
        System.out.println("Request ID = " + requestId.orElse("(none)"));

        if (status == 200) {
            // Chỉ minh họa: production cần validate media type,
            // parse JSON thành DTO và kiểm tra schema.
            String rawJson = response.body();
            System.out.println("Received characters = " + rawJson.length());
        } else if (status == 204) {
            System.out.println("Thành công, không có body");
        } else if (status == 404) {
            System.out.println("Đơn hàng không tồn tại theo API contract");
        } else if (status == 429 || status == 503) {
            String retryAfter = response.headers()
                    .firstValue("Retry-After").orElse("(none)");
            System.out.println("Server hint Retry-After = " + retryAfter);
            // Chưa tự retry: cần xét idempotency và deadline.
        } else {
            System.out.println("HTTP status cần phân loại = " + status);
        }
    }
}
```

Điểm thực hành:

- `statusCode()` là mã trạng thái của response thực nhận.
- `headers().firstValue(name)` trả `Optional<String>`; tên header không phân biệt hoa/thường. Dùng `allValues(name)` khi cần giữ nhiều giá trị của cùng field.
- `body()` trả kiểu `T` đã chọn qua `BodyHandler<T>`. Ở đây `ofString()` đọc body thành chuỗi; nó **không tự xác thực JSON hoặc nghiệp vụ**.
- `version()` phản ánh phiên bản HTTP thực tế được dùng cho response; không thay thế đọc status.
- `IOException` có thể thể hiện lỗi mạng/đọc dữ liệu; `InterruptedException` là tín hiệu luồng bị ngắt. Nếu bắt thay vì chuyển tiếp `InterruptedException`, cần khôi phục cờ ngắt.

**Giới hạn của ví dụ:** `BodyHandlers.ofString()` thu thập toàn bộ body vào bộ nhớ. Với body lớn hoặc không tin cậy, nên dùng body handler/luồng phù hợp, giới hạn số byte và quản lý tài nguyên. Ví dụ này cũng chỉ in **độ dài chuỗi**, tránh ghi trực tiếp body hoặc token ra log.

### 8.1. Đọc body là byte khi nội dung không phải văn bản

Đối với file hoặc nội dung nhị phân, có thể chọn:

```java
HttpResponse<byte[]> response = CLIENT.send(
        request, HttpResponse.BodyHandlers.ofByteArray());

int status = response.statusCode();
byte[] data = response.body();
```

`ofByteArray()` vẫn giữ toàn bộ body trong bộ nhớ. Với tệp lớn, sử dụng cơ chế stream/file body handler thích hợp, chỉ ghi tệp khi status và headers hợp lệ, đồng thời xử lý download lỗi và cleanup file một phần. Không dùng `new String(data)` để đọc ảnh/PDF hoặc bỏ qua `Content-Encoding`, `Content-Range` và giới hạn kích thước.

## 9. Spring `RestClient`: chọn DTO, `ResponseEntity` hay `exchange`?

Spring `RestClient` (Spring Framework 6.1+) là client đồng bộ. Nó có nhiều mức truy cập kết quả, mỗi mức phù hợp mục đích khác nhau.

| Cách đọc | Nhận được gì? | Lưu ý |
| --- | --- | --- |
| `retrieve().body(Order.class)` | DTO sau khi chuyển đổi | Không trực tiếp giữ status/headers; mặc định xử lý 4xx/5xx theo cơ chế báo lỗi |
| `retrieve().toEntity(Order.class)` | `ResponseEntity<Order>` gồm status, headers và body | Thuận tiện cho response thành công cần metadata; 4xx/5xx vẫn mặc định là lỗi |
| `retrieve().onStatus(...)` | Chính sách phân loại status lỗi | Dùng khi muốn chuyển error response thành ngoại lệ hoặc loại lỗi riêng |
| `exchange((request, response) -> ...)` | Truy cập response thô và tự quyết định xử lý | Không tự áp dụng status handlers của `retrieve()`; phải kiểm tra status và đọc body tường minh |

### 9.1. Đọc response thành công cùng headers

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.create("https://api.example.com");

ResponseEntity<Order> response = restClient.get()
        .uri("/v1/orders/{id}", "OD-123")
        .retrieve()
        .toEntity(Order.class);

int status = response.getStatusCode().value();
String etag = response.getHeaders().getETag();
Order order = response.getBody();

// record Order(String id, String state) {} // Java 16+
```

`Order` trong ví dụ là DTO ứng dụng cần định nghĩa; `toEntity(Order.class)` đọc body theo message converters của Spring. `getBody()` **có thể trả `null`**, nhất là với response không có nội dung. Với `204`, hãy thiết kế kiểu trả về không cần một `Order` giả định.

### 9.2. Muốn tự xử lý cả response có status lỗi

Khi phải giữ **status, headers và body** của cả 4xx/5xx để ánh xạ theo hợp đồng API, `exchange` là một lựa chọn:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

RestClient restClient = RestClient.create("https://api.example.com");

ResponseEntity<byte[]> raw = restClient.get()
        .uri("/v1/orders/{id}", "OD-123")
        .exchange((request, response) -> ResponseEntity
                .status(response.getStatusCode())
                .headers(response.getHeaders())
                .body(response.getBody().readAllBytes()));

int status = raw.getStatusCode().value();
String contentType = String.valueOf(raw.getHeaders().getContentType());
byte[] payload = raw.getBody();
```

Điểm khác với `retrieve().toEntity(...)` là **`exchange` không dùng mặc định các status handler của `retrieve`**; người viết chịu trách nhiệm xử lý mọi status. `readAllBytes()` chỉ hợp lý với body nhỏ, có giới hạn và đáng tin cậy. Trong production, hãy giới hạn lượng dữ liệu cần đọc, kiểm tra content type và tránh giữ/ghi body lỗi quá lớn.

Với lỗi HTTP có cấu trúc, bạn cũng có thể dùng `retrieve().onStatus(...)` để đọc và chuyển đổi error body theo chính sách rõ ràng. Dù chọn cách nào, **đừng làm mất status và response metadata quan trọng** khi ánh xạ thành ngoại lệ nghiệp vụ.

## 10. Spring `WebClient`: đọc response đầy đủ trong luồng reactive

Trong WebFlux, `WebClient` thường trả `Mono<T>` hoặc `Flux<T>`. Giống `RestClient`, `retrieve().bodyToMono(...)` tiện cho trường hợp chỉ cần body thành công; nó **mặc định phát lỗi cho response 4xx/5xx** theo cơ chế của WebClient.

Nếu muốn nhận status và headers với response thành công:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.create("https://api.example.com");

Mono<ResponseEntity<Order>> result = webClient.get()
        .uri("/v1/orders/{id}", "OD-123")
        .retrieve()
        .toEntity(Order.class);

// DTO Order do ứng dụng định nghĩa.
```

Nếu cần **tự xử lý cả status 4xx/5xx**, dùng `exchangeToMono(...)` để có `ClientResponse`:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.create("https://api.example.com");

Mono<ResponseEntity<String>> rawResponse = webClient.get()
        .uri("/v1/orders/{id}", "OD-123")
        .exchangeToMono(response -> response.toEntity(String.class));

Mono<String> classified = rawResponse.map(entity -> {
    int status = entity.getStatusCode().value();
    String requestId = entity.getHeaders().getFirst("X-Request-ID");
    String body = entity.getBody(); // Có thể null với response rỗng.

    if (status == 204) {
        return "SUCCESS_WITHOUT_BODY";
    }
    if (status >= 200 && status < 300) {
        return "SUCCESS_HTTP_" + status;
    }
    return "ERROR_HTTP_" + status + "_REQUEST_" + requestId;
});
```

Ví dụ sử dụng chuỗi kết quả để minh họa **phân loại response**; một adapter production nên trả kiểu kết quả/ngoại lệ có cấu trúc, đồng thời kiểm tra body và contract. Không log body hoặc request ID thiếu kiểm soát; `requestId` trong ví dụ có thể không tồn tại.

**Quản lý body trong reactive rất quan trọng.** `exchangeToMono`/`exchangeToFlux` cung cấp cơ chế quản lý tài nguyên tốt hơn việc lấy `ClientResponse` rồi bỏ quên body. Trong ví dụ, `response.toEntity(String.class)` tiêu thụ body. Nếu tự viết một nhánh chỉ đọc status rồi bỏ body, cần bảo đảm release/consume response theo API của thư viện để không giữ kết nối và buffer. Không gọi `block()` tùy tiện trên WebFlux event loop; trả `Mono` để framework hoặc caller quản lý subscription, hủy và lỗi.

### 10.1. Phân loại lỗi mà không che lỗi mạng

Với `retrieve()`, một HTTP 4xx/5xx có thể được đại diện bởi `WebClientResponseException`, vốn chứa status, headers và dữ liệu response khi đã được thu thập theo cơ chế của thư viện. Lỗi kết nối/timeout thường là nhóm khác (chẳng hạn `WebClientRequestException` hoặc ngoại lệ gốc tương ứng). **Không ép tất cả về “server trả 500”** khi server chưa hề gửi status.

Với `exchangeToMono(...)`, bạn tự đặt quy tắc phân loại status, nhưng lỗi mạng trong khi nhận headers/body vẫn có thể làm `Mono` thất bại. Hãy xử lý riêng tín hiệu lỗi transport và lỗi decode theo mục đích ứng dụng.

## 11. Từ response thô đến kết quả nghiệp vụ có kiểu

Một lớp client tốt không nhất thiết trả trực tiếp `HttpResponse` cho mọi service. Nhưng nó **phải đọc đủ thông tin để ánh xạ chính xác**.

Ví dụ một contract tra cứu tồn kho có thể quy định:

| Response | Diễn giải ở adapter | Đầu ra cho nghiệp vụ |
| --- | --- | --- |
| `200` + JSON đúng schema | Tồn kho được tìm thấy | `StockFound(quantity)` |
| `404` + mã lỗi `SKU_NOT_FOUND` | Không có SKU | `StockNotFound` |
| `429` + `Retry-After` | Bị giới hạn tần suất | `RateLimited(retryHint)` |
| `503` | API không sẵn sàng | `UpstreamUnavailable` |
| `200` + JSON sai schema | Sai hợp đồng response | `InvalidUpstreamPayload` |
| Timeout hoặc TLS lỗi | Không có response HTTP đầy đủ | `TransportFailure` |

Đây là **tên kiểu minh họa**, không phải class sẵn có trong JDK/Spring. Ứng dụng có thể chọn kiểu `Result`, sealed interface, exception hierarchy hoặc DTO lỗi theo phong cách riêng. Quan trọng là không đánh đồng “không tìm thấy” với “API không phản hồi”, và không đánh đồng “mã 200” với “dữ liệu dùng được”.

### 11.1. Cần lưu thông tin nào trong lỗi?

Một lỗi ở ranh giới tích hợp thường nên giữ đủ các thông tin **được phép** để chẩn đoán:

- Tên hệ thống đích và thao tác gọi (không chứa token, dữ liệu nhạy cảm).
- **HTTP status nếu có**, hoặc **loại lỗi transport/decode** nếu không có.
- Mã lỗi nghiệp vụ từ API nếu contract hỗ trợ; không coi lời nhắn tự do là mã lỗi ổn định.
- Correlation/trace ID từ request hoặc response để tra log liên dịch vụ.
- Có thể retry hay không theo **quy tắc được xác định**, không suy luận chỉ từ 5xx.

Đừng giữ toàn bộ error body vào exception hoặc log nếu nó có thể chứa PII, token hoặc payload lớn. Cần cắt/loại bỏ dữ liệu nhạy cảm theo chính sách quan sát.

## 12. Giải mã body phải dựa vào media type, giới hạn và lifecycle

### 12.1. `Content-Type` và decoder

Một API hứa trả JSON nhưng lại trả:

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><body>Proxy login required</body></html>
```

Nếu chỉ lấy body và cố parse thành `Order`, ứng dụng nhận lỗi JSON khó hiểu. Đọc status **và `Content-Type`** giúp nhận diện response không đúng hợp đồng (có thể do gateway/proxy). Cũng cần xem media type như `application/problem+json` hoặc các kiểu kết thúc bằng `+json` theo contract, thay vì mặc định chỉ có `application/json`.

### 12.2. Giới hạn kích thước và loại body

Không phải body nào cũng nên đưa vào RAM:

- **JSON nhỏ:** có thể đọc thành string/DTO, nhưng cần giới hạn dung lượng và validate schema.
- **File lớn:** dùng streaming hoặc ghi vào tệp theo kiểm soát, xác minh độ dài/phạm vi/chữ ký nếu contract yêu cầu.
- **Server-Sent Events / luồng sự kiện:** đọc như stream và duy trì khả năng hủy, timeout phù hợp; không đợi “toàn bộ body” của một luồng dài hạn.
- **Error body từ hệ thống bên ngoài:** có thể là HTML rất dài hoặc nội dung không tin cậy; chỉ giữ phần cần thiết để phân loại và giám sát.

`Content-Length` không phải lúc nào cũng tồn tại, và con số trên wire không nhất thiết bằng độ dài chuỗi sau decode hoặc số byte sau giải nén. `Content-Encoding`, chunked transfer (ở HTTP/1.1), streaming và HTTP/2 framing đều có thể ảnh hưởng cách nhận dữ liệu. Đừng dùng riêng `Content-Length` để kết luận body đã được giải mã đúng.

### 12.3. Tiêu thụ/release body để tái sử dụng kết nối

Một response có body mà adapter **không đọc hoặc giải phóng đúng cách** có thể giữ tài nguyên và ảnh hưởng connection pooling. Với JDK, chọn `BodyHandler` phù hợp và đóng stream nếu nhận `InputStream`. Với Spring `RestClient`, đọc response trong phạm vi `exchange` đúng lifecycle; với `WebClient`, dùng API đảm nhiệm tiêu thụ/release hoặc tuân thủ quy tắc của `ClientResponse`. Mục tiêu là **không làm rò rỉ connection/buffer** khi gặp error status hay nhánh không cần dữ liệu.

## 13. Cache, ETag và phản hồi `304`

Hãy xem hai request liên tiếp:

```http
GET /v1/products/SKU-42 HTTP/1.1
Host: catalog.example.com
Accept: application/json
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "sku42-v3"
Cache-Control: private, max-age=60

{"sku":"SKU-42","name":"Bình giữ nhiệt"}
```

Khi cần xác thực lại representation, client có thể gửi:

```http
GET /v1/products/SKU-42 HTTP/1.1
Host: catalog.example.com
If-None-Match: "sku42-v3"
```

Nếu không thay đổi, server có thể trả:

```http
HTTP/1.1 304 Not Modified
ETag: "sku42-v3"
Cache-Control: private, max-age=60
```

Ở đây `304` **không chứa JSON của sản phẩm**. Client phải có representation đã lưu hợp lệ để dùng lại theo quy tắc HTTP cache. Nếu không có bản cache, `304` không đủ dữ liệu để tạo `Product`. Nếu dùng thư viện cache HTTP tự động, cần hiểu lớp nào quản lý cache để không tự giải mã lại response rỗng.

## 14. Quan sát và xác thực trong xử lý response

### 14.1. Những chỉ số nên đo

Quan sát HTTP call nên phân biệt:

- Thời lượng **tổng** của một lời gọi và thời lượng **mỗi attempt** nếu có retry.
- Số request theo hệ thống đích, route chuẩn hóa, phương thức và **status thực nhận**.
- Số lỗi DNS/TLS/kết nối/timeout/đọc body **không có status**, tách khỏi lỗi HTTP 4xx/5xx.
- Số lỗi parse/schema, body vượt giới hạn và trường hợp trả dữ liệu không đạt quy tắc nghiệp vụ.
- Tỷ lệ retry và phản hồi `429`/`503`; dùng `Retry-After` để phân tích điều tiết tải.

Không sử dụng toàn bộ URL, user ID, token hoặc request ID làm metric label có số lượng giá trị rất lớn. Có thể ghi request ID trong log/trace theo chính sách phù hợp; không tự động ghi toàn bộ error body.

### 14.2. Response có thể yêu cầu hành động xác thực

`401` kèm `WWW-Authenticate` có thể gợi ý thiếu hoặc hết hạn credential. Cơ chế làm mới token phải được đặt ở auth layer theo policy, tránh vòng lặp vô hạn khi refresh thất bại. `403` có thể là thiếu quyền thực sự, không thể sửa chỉ bằng gửi lại. Khi redirect sang đích khác, không truyền token tùy tiện theo `Location`.

## 15. Ma trận kiểm thử status, headers và body

Dùng HTTP test server có thể tạo response theo kịch bản, trì hoãn hoặc cắt kết nối. Kiểm thử **kết quả mà adapter trả về**, không chỉ việc hàm đọc được JSON.

| Kịch bản | Response / sự cố | Kỳ vọng từ HTTP client tích hợp |
| --- | --- | --- |
| Đọc thành công | `200` + JSON hợp lệ | Parse DTO, kiểm tra schema, trả kết quả đúng |
| Dữ liệu sai schema | `200` + JSON thiếu trường bắt buộc | Báo lỗi hợp đồng, không trả DTO thiếu hợp lệ |
| Sai media type | `200` + `text/html` thay vì JSON | Phát hiện sai hợp đồng; không che lỗi bằng mặc định null |
| Tạo tài nguyên | `201` + `Location` và ETag | Trả/lưu metadata cần thiết cùng kết quả |
| Tác vụ chưa hoàn tất | `202` + job ID | Trả trạng thái đã chấp nhận, không đánh dấu done |
| Không có nội dung | `204` | Thành công không body, không parse JSON |
| Trả một phần | `206` + `Content-Range` | Nhận diện phạm vi, không coi là file đầy đủ |
| Cache hợp lệ | `304` sau `If-None-Match` | Dùng representation cache thích hợp; không parse body rỗng |
| Không có tài nguyên | `404` + error code | Ánh xạ thành NotFound theo contract |
| Sai thông tin xác thực | `401` + `WWW-Authenticate` | Chuyển lỗi auth thích hợp, không retry vô hạn |
| Xung đột ETag | `412` | Giữ trạng thái conflict, không ghi đè vô điều kiện |
| Giới hạn tần suất | `429` + `Retry-After: 10` | Parse hint, quyết định retry có giới hạn |
| Backend tạm lỗi | `503` + error body | Giữ status và mã lỗi; retry chỉ khi an toàn |
| Body bị cắt | Nhận `200` rồi mất kết nối giữa body | Báo lỗi nhận dữ liệu, không coi là hoàn tất |
| Mất kết nối trước headers | Reset TCP / lỗi DNS / lỗi TLS | Phân loại transport; không gán một status bịa ra |
| Response rất lớn | Body vượt ngưỡng ứng dụng | Dừng/giới hạn xử lý và release tài nguyên |
| Header nhiều giá trị | Hai `Set-Cookie` | Giữ từng giá trị; không nối thành một cookie sai |
| Redirect khác host | `302` + `Location` đến host khác | Tuân thủ redirect policy, không phát tán token |

Ngoài test server, có thể kiểm tra **quy tắc ánh xạ lỗi** ở unit level bằng tập response giả lập. Kiểm thử end-to-end với API thật giúp xác nhận contract, gateway và cấu hình SSL/proxy, nhưng thường không thể tái hiện ổn định mọi sự cố mạng nên không thay thế test có kiểm soát.

## 16. Checklist triển khai cho mỗi endpoint

Trước khi đưa một HTTP client vào production, cần trả lời:

1. **Status thành công nào được chấp nhận?** Chỉ `200`, hay cả `201`, `202`, `204` và `206` theo contract?
2. **Có status đặc biệt nào không có body?** Chẳng hạn `204`, `304`, `HEAD`, `205`.
3. **Những header nào bắt buộc đọc?** `Location`, `ETag`, `Retry-After`, `Content-Type`, `WWW-Authenticate` hoặc metadata riêng?
4. **Error body theo schema nào?** Problem Details, định dạng riêng, văn bản, HTML hay rỗng? Có giới hạn kích thước không?
5. **Ai giải mã và validate body?** Có phân biệt JSON parse error, thiếu trường, sai quy tắc nghiệp vụ?
6. **Nếu không có response hoặc body bị cắt thì sao?** Loại lỗi nào được trả lên; trạng thái nghiệp vụ đã chắc chắn chưa?
7. **Retry có thực sự an toàn không?** Có idempotency key, backoff, deadline và giới hạn số attempt?
8. **Đã kiểm thử tiêu thụ body và tài nguyên?** Đặc biệt với streaming, error status và cancellation?
9. **Có đủ observability?** Phân biệt status HTTP với lỗi transport; log/trace đủ để tìm sự cố nhưng không lộ dữ liệu nhạy cảm?

## 17. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Lấy được DTO nghĩa là đã xử lý đủ response.” | Cần xem status, headers, validate body và kiểm tra nghiệp vụ. |
| “Mọi 2xx đều có JSON body.” | `204`/`205` không có body; `202` có thể chưa xong; `206` chỉ là một phần. |
| “Status khác 200 là lỗi.” | `201`/`202`/`204`/`206`/`304` có ý nghĩa hợp lệ theo ngữ cảnh. |
| “Mọi lỗi HTTP khiến JDK `send()` ném ngoại lệ.” | Response `404`/`503` vẫn có thể được trả về; phải đọc `statusCode()`. |
| “Spring `retrieve()` luôn cho đọc 4xx/5xx như body bình thường.” | Mặc định `RestClient`/`WebClient` xử lý các status lỗi; dùng status handler hoặc API `exchange` thích hợp. |
| “`Retry-After` luôn là số giây.” | Có thể là delay-seconds hoặc HTTP-date; có thể không xuất hiện. |
| “Nhận headers 200 là đã tải thành công.” | Đọc body có thể lỗi hoặc bị cắt giữa chừng. |
| “Timeout nghĩa là server chưa thực hiện POST.” | Server có thể đã xử lý; cần xác nhận trạng thái hoặc idempotency. |
| “Error body luôn là JSON chuẩn.” | Có thể là Problem Details, định dạng riêng, HTML, text hoặc rỗng. |
| “Cứ lưu toàn bộ response để debug là an toàn.” | Body và headers có thể chứa thông tin nhạy cảm; cần giới hạn và che dữ liệu. |

## 18. Tổng kết

Một HTTP response là **bộ ba status, headers và body**. Status trả lời server xử lý request ở mức HTTP ra sao; headers cho biết cách diễn giải dữ liệu và hành động tiếp theo; body có thể là dữ liệu, thông tin lỗi hoặc không tồn tại. Chỉ lấy DTO dễ đánh mất `Location`, `ETag`, `Retry-After`, mã lỗi và khác biệt giữa những trạng thái có cùng kiểu body.

**JDK `HttpClient`** cung cấp `HttpResponse` để đọc ba phần trực tiếp; **Spring `RestClient`** có `ResponseEntity`, status handlers và `exchange`; **Spring `WebClient`** cung cấp `ResponseEntity` trong `Mono` và `exchangeToMono` cho các chính sách phản hồi tùy chỉnh. Dù dùng công cụ nào, hãy phân biệt lỗi HTTP, lỗi mạng, lỗi giải mã và lỗi nghiệp vụ; kiểm soát body và vòng đời kết nối; chỉ retry khi an toàn; và kiểm thử đầy đủ response thay vì chỉ kiểm tra JSON đã parse thành công.
