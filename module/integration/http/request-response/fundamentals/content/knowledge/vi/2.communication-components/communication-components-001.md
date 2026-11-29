# Client trong HTTP: trình duyệt, ứng dụng di động và dịch vụ khác

Khi nói đến mô hình **HTTP request–response**, nhiều người hình dung một người dùng mở trình duyệt và truy cập trang web. Đó là trường hợp phổ biến, nhưng **client không nhất thiết là trình duyệt hoặc thiết bị của người dùng**. Một ứng dụng di động, chương trình dòng lệnh, tác vụ chạy theo lịch hay một dịch vụ backend đều có thể đóng vai trò client nếu chúng **khởi tạo HTTP request** và tiếp nhận HTTP response.

Trong hành trình HTTP, client quyết định **gửi request đến URL nào, dùng method nào, cung cấp header/body gì và xử lý response ra sao**. Hiểu đúng vai trò này giúp thiết kế giao tiếp client–server phù hợp với ngữ nghĩa method, status code, cache, redirect, content negotiation, phiên bản giao thức và kết nối mạng.

## 1. Client là một vai trò trong cuộc giao tiếp

**HTTP client** là thành phần tạo và gửi HTTP request đến một HTTP server, sau đó nhận và xử lý response (nếu việc trao đổi thành công đến giai đoạn có response). **HTTP server** là thành phần nhận request và tạo response. Hai tên gọi diễn tả vai trò trong **một lượt trao đổi cụ thể**, không cố định danh tính của cả ứng dụng.

Ví dụ, khi người dùng xem đơn hàng:

```mermaid
sequenceDiagram
    autonumber
    participant B as Trình duyệt
    participant O as Order Service
    participant I as Inventory Service
    B->>O: GET /api/orders/123
    Note over B,O: B là client; O là server
    O->>I: GET /api/items/42/availability
    Note over O,I: O trở thành client; I là server
    I-->>O: HTTP 200 + dữ liệu tồn kho
    O-->>B: HTTP 200 + dữ liệu đơn hàng
```

Trong sơ đồ, `Order Service` **vừa là server đối với trình duyệt, vừa là client đối với `Inventory Service`**. Một dịch vụ có thể đảm nhiệm cả hai vai trò, kể cả đồng thời ở nhiều request khác nhau.

> **Phân biệt:** Người dùng (human user) không đồng nghĩa với HTTP client. Người dùng thao tác trên giao diện; **phần mềm** như trình duyệt mới tạo request. Một backend tự động gọi API không cần có người dùng đang tương tác vẫn là HTTP client.

### Client thường làm những việc gì?

1. **Xây dựng đích đến:** chọn URL gồm scheme (`https`), host, port (nếu có), path và query string.
2. **Định nghĩa yêu cầu:** chọn method (`GET`, `POST`, `PUT`, ...), header (`Accept`, `Authorization`, `Content-Type`, ...) và body khi cần.
3. **Gửi request qua mạng:** phân giải tên miền và sử dụng kết nối phù hợp; với HTTPS cần thiết lập và kiểm tra bảo mật TLS. Thư viện HTTP thường làm phần lớn việc này thay ứng dụng.
4. **Đọc response:** nhận status code, header, body; giải mã nội dung theo định dạng trả về.
5. **Quyết định bước tiếp theo:** hiển thị nội dung, ghi cache, đi theo redirect, báo lỗi, xác thực lại, thử lại có kiểm soát hoặc đóng/hủy thao tác.

Lưu ý: không phải mỗi request đều mở một kết nối mới. Client có thể **tái sử dụng kết nối**; HTTP/2 cho phép nhiều luồng request trên một kết nối và HTTP/3 sử dụng QUIC. Ngữ nghĩa URL, method, status, header và body vẫn áp dụng, dù cách biểu diễn thông điệp trên đường truyền khác nhau giữa các phiên bản.

## 2. Một request–response nhìn từ phía client

Giả sử client muốn lấy thông tin sản phẩm `42` từ một API. Ví dụ dưới đây dùng cú pháp thông điệp **HTTP/1.1 dạng văn bản để dễ quan sát**:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

Server có thể phản hồi:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt","price":250000,"currency":"VND"}
```

Các thành phần client cần hiểu:

| Thành phần | Ý nghĩa đối với client |
| --- | --- |
| URL `https://api.example.test/v1/products/42?locale=vi` | `https` chọn giao thức bảo mật, `api.example.test` xác định host, `/v1/products/42` là path, `locale=vi` là query. **Fragment `#...` của URL không được gửi trong HTTP request.** |
| Method `GET` | Đề nghị lấy biểu diễn của tài nguyên; theo ngữ nghĩa HTTP, đây là method an toàn (safe), không dùng để yêu cầu thay đổi trạng thái. |
| Header request `Accept` | Client thông báo muốn nhận JSON; server có thể dùng thông tin này để lựa chọn biểu diễn hoặc trả `406 Not Acceptable`. |
| Header request `Accept-Language` | Client nêu ưu tiên ngôn ngữ; server có thể chọn bản phù hợp. |
| Status `200 OK` | Server đã trả lời thành công cho yêu cầu. Client vẫn cần kiểm tra nội dung có đúng định dạng và schema mong đợi. |
| Header response `Content-Type` | Cho biết media type của body, ở đây là JSON mã hóa UTF-8. |
| Header response `Cache-Control` và `Vary` | Cho phép cache tuân theo chính sách tuổi thọ 60 giây và phân biệt biến thể theo `Accept-Language`. |
| Body JSON | Dữ liệu thực tế để client phân tích cú pháp và sử dụng. |

`api.example.test` là tên miền minh họa, không phải dịch vụ API cần truy cập. Trong thực tế, giao dịch qua HTTP/2 hoặc HTTP/3 **không** sử dụng trực tiếp dòng bắt đầu văn bản như ví dụ HTTP/1.1; thư viện HTTP chuyển các thông tin tương đương sang dạng frame/field của phiên bản được thương lượng.

Phần tiếp theo so sánh ba loại client thường gặp, với **cùng giao thức HTTP** nhưng khác môi trường vận hành và trách nhiệm xử lý.

## 3. Trình duyệt web là HTTP client

Trình duyệt tạo request khi người dùng nhập URL, nhấn liên kết, tải lại trang, gửi biểu mẫu hoặc khi JavaScript gọi `fetch()`. Một lần mở trang có thể kích hoạt **nhiều request** để tải HTML, CSS, JavaScript, ảnh và dữ liệu API.

```mermaid
flowchart LR
    U[Người dùng mở trang] --> B[Trình duyệt]
    B -->|GET /| W[Web server]
    W -->|HTML| B
    B -->|GET /app.js| W
    B -->|GET /api/products| A[API server]
    A -->|JSON| B
    B --> R[Hiển thị giao diện]
```

Ở đây, trình duyệt tự quản lý nhiều chi tiết như cookie, cache, redirect, chứng chỉ TLS, kết nối và giải mã nội dung. JavaScript trong trang có thể điều khiển việc gửi request đến API, nhưng vẫn chịu **chính sách bảo mật của trình duyệt**.

Ví dụ gọi API bằng JavaScript:

```javascript
async function laySanPham(id) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);

  try {
    const response = await fetch(
      `https://api.example.test/v1/products/${encodeURIComponent(id)}`,
      {
        method: "GET",
        headers: { Accept: "application/json" },
        signal: controller.signal
      }
    );

    // fetch() vẫn trả Response khi server trả HTTP 404/500.
    if (!response.ok) {
      throw new Error(`Yêu cầu thất bại: HTTP ${response.status}`);
    }

    return await response.json();
  } finally {
    clearTimeout(timeout);
  }
}
```

Trong đoạn mã trên:

- `method`, `Accept` cho biết client yêu cầu dữ liệu gì và muốn định dạng nào.
- `response.ok` đúng khi status nằm trong khoảng `200`–`299`; **`fetch()` không tự ném lỗi chỉ vì có status `404` hoặc `500`**. Lỗi mạng, yêu cầu bị hủy hoặc việc truy cập bị chính sách trình duyệt chặn mới thường làm promise bị reject.
- `response.json()` có thể thất bại nếu body không phải JSON hợp lệ, ngay cả khi server trả `200`.
- `AbortController` đặt giới hạn thời gian chờ ở mức ứng dụng; `fetch` không có tham số `timeout` mặc định theo số giây.

### Same-origin policy, CORS và cookie

Một điểm đặc thù của **JavaScript chạy trong trang web** là **same-origin policy**. Hai URL có cùng *origin* khi cùng scheme, host và port. Ví dụ, trang `https://app.example.test` và API `https://api.example.test` là **khác origin** dù đều thuộc cùng tên miền cấp cao hơn.

Trình duyệt sử dụng **CORS (Cross-Origin Resource Sharing)** để quyết định JavaScript ở origin này có được đọc response từ origin khác hay không. Server phải trả các header CORS phù hợp như `Access-Control-Allow-Origin`. Một số request còn phát sinh **preflight `OPTIONS`** trước request thực tế, tùy method/header và các điều kiện của chuẩn CORS; không phải mọi request cross-origin đều preflight.

Cookie có thể được trình duyệt đính kèm theo quy tắc domain, path, `Secure`, `SameSite` và chế độ credentials của request. Nếu dùng xác thực bằng cookie, backend còn phải có biện pháp chống CSRF thích hợp. Với JavaScript `fetch`, việc gửi cookie **cross-origin** cần cấu hình credentials phù hợp từ client và phản hồi CORS phù hợp từ server; `Access-Control-Allow-Origin: *` không hợp lệ cho phản hồi được chia sẻ với credentials.

**CORS là cơ chế bảo vệ được trình duyệt thực thi, không phải cơ chế xác thực của API.** API vẫn phải xác minh quyền truy cập ngay cả khi request đến từ công cụ dòng lệnh hay backend không chịu hạn chế CORS của trình duyệt.

## 4. Ứng dụng di động là HTTP client

Ứng dụng Android/iOS có thể gọi cùng một API như trình duyệt, nhưng thường sử dụng thư viện networking hoặc HTTP stack của hệ điều hành. Chẳng hạn, ứng dụng đặt hàng gửi `POST /v1/orders`, hoặc gọi `GET /v1/orders/123` để cập nhật trạng thái.

Ví dụ minh họa bằng **Kotlin với thư viện OkHttp** (giả sử dự án đã thêm dependency OkHttp):

```kotlin
import okhttp3.OkHttpClient
import okhttp3.Request

// Chạy trên luồng I/O hoặc trong coroutine Dispatchers.IO,
// không gọi execute() trực tiếp trên main thread của Android.
fun laySanPham(client: OkHttpClient): String {
    val request = Request.Builder()
        .url("https://api.example.test/v1/products/42")
        .header("Accept", "application/json")
        .get()
        .build()

    client.newCall(request).execute().use { response ->
        if (!response.isSuccessful) {
            throw IllegalStateException("HTTP ${response.code}")
        }
        return response.body?.string()
            ?: throw IllegalStateException("Response không có body")
    }
}
```

`OkHttpClient` nên được **tái sử dụng** để tận dụng connection pool, thay vì tạo mới cho mọi request. Đoạn mã tập trung minh họa cách tạo và đọc một request; ứng dụng thật cần xử lý timeout, lỗi I/O, trạng thái đăng nhập và cấu trúc JSON theo hợp đồng API.

Đặc điểm quan trọng khi client chạy trên thiết bị di động:

| Tình huống | Hành vi nên thiết kế |
| --- | --- |
| Chuyển giữa Wi-Fi và mạng di động, mất sóng hoặc vào chế độ máy bay | Nhận biết lỗi kết nối, có giao diện thông báo và phương án đồng bộ khi có mạng trở lại. |
| Độ trễ và dữ liệu mạng có chi phí | Phân trang, nén phản hồi khi phù hợp, tận dụng cache HTTP, hạn chế tải lại dữ liệu không cần thiết. |
| Ứng dụng chuyển sang nền hoặc người dùng thoát màn hình | Hủy request không còn cần thiết; dùng cơ chế chạy nền đúng với giới hạn của hệ điều hành. |
| Access token hết hạn | Xử lý phản hồi `401`, thực hiện quy trình làm mới token theo thiết kế bảo mật, tránh vòng lặp retry vô hạn. |
| Dữ liệu nhạy cảm | Dùng HTTPS, kiểm tra chứng chỉ, lưu token trong kho bảo mật phù hợp với nền tảng; không ghi token vào log. |

Ứng dụng mobile **native** thường không bị chính sách CORS dành cho JavaScript trong trình duyệt chi phối. Tuy nhiên, một thành phần **WebView chạy trang web** vẫn có thể chịu các giới hạn origin/CORS của môi trường web. Không được suy ra rằng “không có CORS” đồng nghĩa với “không cần kiểm tra quyền” ở server.

## 5. Một dịch vụ backend cũng là HTTP client

Trong hệ thống nhiều dịch vụ, thành phần A nhận request từ client bên ngoài rồi tiếp tục gọi dịch vụ B. Khi thực hiện cuộc gọi ra ngoài, **A đang là HTTP client**. Các tác vụ không có giao diện như batch job, scheduler, worker xử lý hàng đợi hay ứng dụng tích hợp bên thứ ba cũng vậy.

Ví dụ Java 11+ dùng `java.net.http.HttpClient` để đọc dữ liệu tồn kho:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InventoryClientExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://inventory.example.test/v1/stock/42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        if (response.statusCode() == 200) {
            System.out.println(response.body());
        } else {
            System.err.println("Inventory API trả HTTP " + response.statusCode());
        }
    }
}
```

Ví dụ tắt việc tự động đi theo redirect để caller thấy và quyết định xử lý status `3xx`. Trong code dịch vụ thực tế, nên dùng HTTP client dùng chung, quản lý cấu hình endpoint/timeout, phân biệt các nhóm lỗi, kiểm tra dữ liệu trả về và truyền **correlation/trace ID** giữa các dịch vụ theo quy ước hệ thống.

### Khác biệt thường gặp khi gọi giữa các dịch vụ

- **Xác thực:** thường dùng access token, mTLS hoặc cơ chế định danh giữa các dịch vụ. `User-Agent` hay địa chỉ IP không đủ để chứng minh danh tính và quyền truy cập.
- **Thời gian chờ:** thời gian của một call downstream tiêu tốn ngân sách thời gian của request upstream. Cần cấu hình connect timeout, request timeout và đôi khi deadline xuyên suốt luồng xử lý.
- **Độ bền hệ thống:** cân nhắc connection pooling, giới hạn số request đồng thời, circuit breaker, retry có backoff và jitter khi thật sự phù hợp.
- **Quan sát lỗi:** ghi log status, thời gian, đích gọi, request ID; tránh ghi dữ liệu cá nhân, cookie, token hoặc toàn bộ body nhạy cảm.
- **Ngữ nghĩa thao tác:** tự động retry `GET` có thể hợp lý khi lỗi tạm thời; retry `POST` tạo thanh toán/đơn hàng có thể gây thao tác lặp nếu server không hỗ trợ idempotency key hoặc cơ chế tương đương.

Một backend cũng có thể là client khi gọi đến dịch vụ của **bên thứ ba** (thanh toán, vận chuyển, email). Những endpoint này có giới hạn tốc độ, chính sách xác thực, timeout và mã lỗi riêng cần tuân thủ.

## 6. So sánh ba loại client

| Tiêu chí | Trình duyệt | Ứng dụng di động native | Dịch vụ backend |
| --- | --- | --- | --- |
| Ai kích hoạt request? | Điều hướng, biểu mẫu, tài nguyên của trang, JavaScript | Thao tác người dùng, đồng bộ dữ liệu, công việc nền | Một request khác, job định kỳ, thông điệp hoặc sự kiện |
| Thư viện/stack thường dùng | Browser networking stack, `fetch`, `XMLHttpRequest` | URLSession, OkHttp, thư viện HTTP của framework | Java HttpClient, OkHttp, Apache HttpClient, thư viện của ngôn ngữ |
| Chính sách CORS của trình duyệt | Áp dụng với JavaScript trong trang | Thường không áp dụng cho native code; WebView là trường hợp khác | Không áp dụng theo cách trình duyệt thực thi |
| Xác thực thường gặp | Session cookie, bearer token theo kiến trúc ứng dụng | Access token, cơ chế phiên thiết bị | Service credentials, token máy–máy, mTLS |
| Rủi ro vận hành | CORS, cookie/CSRF, tải nhiều tài nguyên, tương thích trình duyệt | Mất kết nối, đổi mạng, pin, giới hạn chạy nền | Chuỗi phụ thuộc, nghẽn connection pool, timeout lan truyền |
| Ai quản lý hiển thị? | Trình duyệt và JavaScript/UI | Giao diện ứng dụng | Thường chuyển kết quả cho service hoặc job khác |

Tất cả đều có thể gửi `GET` hoặc `POST`, nhận `2xx`, `4xx`, `5xx` và sử dụng `Content-Type`, `Accept`, `Authorization`. **Loại phần mềm không quyết định ý nghĩa của method hay status code.**

## 7. Cùng một response, các client có thể phản ứng khác nhau

Giả sử một API trả về các phản hồi sau. HTTP định nghĩa ý nghĩa chung của status/header; phần mềm client quyết định hành động cụ thể theo nhu cầu của nó.

| Phản hồi/tình huống | Trình duyệt | Ứng dụng di động | Dịch vụ backend |
| --- | --- | --- | --- |
| `200 OK`, body JSON | Cập nhật giao diện | Cập nhật màn hình và dữ liệu cục bộ | Phân tích JSON, tiếp tục nghiệp vụ |
| `201 Created` sau `POST` | Hiển thị tài nguyên vừa tạo | Chuyển sang chi tiết đối tượng mới | Lưu định danh trả về; đọc `Location` nếu có |
| `204 No Content` | Coi là thành công không có body | Hoàn tất thao tác, không parse JSON | Ghi nhận thành công, không chờ payload |
| `301`/`308` hoặc `302`/`307` | Thường xử lý điều hướng/redirect theo chính sách trình duyệt | Thư viện có thể tự theo redirect tùy cấu hình | Kiểm soát redirect, đặc biệt khi có token hoặc dữ liệu nhạy cảm |
| `304 Not Modified` | Cache có thể tái sử dụng biểu diễn đã lưu | Cache HTTP sử dụng dữ liệu đã lưu nếu có | Cache HTTP do client hoặc ứng dụng cấu hình quản lý |
| `400 Bad Request` / `422 Unprocessable Content` | Thông báo dữ liệu nhập không hợp lệ theo API | Hiển thị lỗi gắn với form | Sửa request hoặc trả lỗi nghiệp vụ phù hợp cho caller |
| `401 Unauthorized` / `403 Forbidden` | Kiểm tra đăng nhập hoặc quyền | Tái xác thực nếu đúng quy trình | Kiểm tra credentials/quyền của dịch vụ; không lặp request vô hạn |
| `404 Not Found` | Hiển thị không tìm thấy | Hiển thị trạng thái dữ liệu không tồn tại | Xử lý nhánh nghiệp vụ thiếu tài nguyên |
| `429 Too Many Requests` / `503 Service Unavailable` | Báo bận, thử lại hợp lý | Có thể hoãn đồng bộ | Giảm tải, retry giới hạn; chú ý `Retry-After` nếu được cung cấp |
| Mất mạng, DNS/TLS lỗi hoặc timeout **chưa có response HTTP** | `fetch` reject hoặc điều hướng báo lỗi | Thư viện báo lỗi I/O | Exception/lỗi mạng; không có status code để đọc |

**Phân biệt rất quan trọng:** nhận `HTTP 500` nghĩa là **đã nhận được HTTP response**. Ngược lại, khi không kết nối được hoặc TLS handshake thất bại, có thể **không có response/status code HTTP nào**. Đừng gom hai trường hợp vào cùng một nhánh xử lý.

### Redirect, cache và content negotiation dưới góc nhìn client

**Redirect:** với response `3xx` kèm `Location`, client có thể gửi request tiếp đến URL mới. `307 Temporary Redirect` và `308 Permanent Redirect` yêu cầu giữ nguyên method và body khi tự động chuyển hướng; `303 See Other` dẫn đến truy xuất địa chỉ mới bằng `GET` (trừ `HEAD`). Hành vi đối với `301`/`302` có yếu tố tương thích lịch sử với việc chuyển `POST` sang `GET`, vì vậy phải hiểu chính sách redirect của thư viện trước khi dùng cho thao tác thay đổi dữ liệu. Cẩn thận khi theo redirect sang origin khác: không vô tình gửi credentials hoặc dữ liệu nhạy cảm sang đích không tin cậy.

**Cache:** client có thể giữ lại response cacheable để giảm độ trễ và băng thông. `Cache-Control` đặt chỉ thị cache; `ETag` và `If-None-Match` giúp kiểm tra lại dữ liệu, và `304 Not Modified` cho phép tái sử dụng body đã lưu. Không phải mọi thư viện HTTP mặc định đều có cache lưu trên ổ đĩa; chính sách cache và khả năng cache cần được kiểm tra cho từng môi trường.

**Content negotiation:** client dùng `Accept`, `Accept-Language`, `Accept-Encoding` để thể hiện định dạng, ngôn ngữ hoặc mã hóa nội dung mong muốn. Server có thể chọn một biến thể và trả `Content-Type`, `Content-Language`, `Content-Encoding` tương ứng. `Vary` cho cache biết header request nào ảnh hưởng tới việc chọn biểu diễn. `Content-Type` của **request body** (ví dụ `application/json`) nói lên định dạng dữ liệu client gửi đi; nó không có nghĩa “muốn response JSON” — đó là vai trò của `Accept`.

## 8. Ví dụ xuyên suốt: thao tác tạo đơn hàng

Một người dùng nhấn **Đặt hàng** trên website. Trình duyệt tạo `POST /api/orders` với JSON. `Order Service` xử lý request, đồng thời đóng vai client khi hỏi `Inventory Service` xem còn hàng hay không.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser (client)
    participant O as Order Service (server + client)
    participant I as Inventory Service (server)
    B->>O: POST /api/orders (JSON)
    O->>I: GET /api/stock/42
    I-->>O: 200 OK (available: true)
    O-->>B: 201 Created (Location: /api/orders/123)
    Note over B: Hiển thị đơn hàng #123
```

Điều gì thay đổi nếu hệ thống gặp sự cố?

1. Nếu request từ browser **không tới được** `Order Service`, browser thấy lỗi mạng hoặc timeout; có thể không có status HTTP.
2. Nếu `Inventory Service` trả `503`, `Order Service` phải quyết định retry trong giới hạn thời gian hay trả lỗi phù hợp (chẳng hạn `503`) cho browser.
3. Nếu browser **đã gửi `POST` và mất kết nối trước khi nhận response**, đơn hàng **có thể đã được tạo**. Tự động gửi lại `POST` dễ tạo đơn trùng. API nên hỗ trợ **idempotency key** cho các thao tác tạo dữ liệu có nguy cơ lặp do retry; client dùng lại cùng key cho cùng một yêu cầu logic theo hợp đồng của API.
4. Nếu HTTP response là `201`, client có thể đọc header `Location` để truy cập đơn hàng vừa tạo. URL trong `Location` có thể là tuyệt đối hoặc tương đối, và client xử lý theo quy tắc phân giải URL.

Ví dụ này cho thấy việc phân vai client/server giúp lần theo lỗi: request browser → Order Service khác với request Order Service → Inventory Service, dù cả hai đều sử dụng HTTP.

## 9. Các nhầm lẫn thường gặp

- **“Client là frontend.”** Không đúng. Bất kỳ chương trình nào phát HTTP request đều có thể là client, kể cả backend và worker.
- **“Server chỉ có thể trả lời, không thể gọi nơi khác.”** Không đúng. Một ứng dụng có thể là server ở một kết nối và client ở kết nối khác.
- **“Browser, mobile, backend có các status code khác nhau.”** Không đúng. Status do HTTP server trả về theo cùng hệ ngữ nghĩa; cách **xử lý** của từng client mới khác nhau.
- **“Bị CORS nghĩa là API không nhận request hoặc API đã bảo mật.”** Không thể kết luận như vậy. CORS chủ yếu kiểm soát khả năng JavaScript của trang web đọc response cross-origin; server vẫn phải xác thực và phân quyền.
- **“Có lỗi thì luôn có status 500.”** Không đúng. Lỗi DNS, TLS, timeout hoặc hủy request có thể xảy ra trước khi có HTTP response.
- **“`Content-Type: application/json` đủ để nhận JSON.”** Không đúng. `Content-Type` mô tả body đang gửi; `Accept` thể hiện định dạng response mong muốn, nhưng client vẫn phải kiểm tra `Content-Type` và dữ liệu thực nhận.
- **“Retry request nào cũng vô hại.”** Không đúng. Retry cần dựa vào ngữ nghĩa method, tính idempotent thực tế của endpoint và kết quả có thể đã xảy ra ở phía server.

## 10. Tự kiểm tra hiểu biết

**Tình huống A.** Một ứng dụng Android gọi `GET https://api.example.test/v1/products` và nhận `200 OK` kèm JSON. Ai là client, ai là server? Có cần server bật CORS để ứng dụng Android native đọc response không?

**Tình huống B.** `Billing Service` nhận `POST /payments` từ `Order Service` rồi trả `201 Created`. Vì sao `Order Service` vẫn có thể gọi là HTTP server trong cùng hệ thống?

**Tình huống C.** JavaScript gọi `fetch()` và API trả `404`. `fetch()` có nhất thiết reject không? Nếu DNS thất bại thì có `response.status === 404` không?

**Gợi ý đối chiếu:**

1. A: Ứng dụng Android native là client, API là server. Chính sách CORS của trình duyệt thường không áp dụng cho HTTP call từ native code.
2. B: Vai trò thay đổi theo lượt trao đổi; `Order Service` là client khi gọi `Billing Service`, nhưng vẫn là server khi tiếp nhận request từ nơi khác.
3. C: `fetch()` thường resolve thành `Response` cho HTTP `404`; ứng dụng tự kiểm tra `response.ok/status`. DNS thất bại có thể làm promise reject và không có HTTP response để đọc status.

**Điểm cần nắm:** *Client* là **bên khởi tạo request trong một lần giao tiếp HTTP**, không phải tên gọi riêng cho trình duyệt. Dù thực thi ở web, di động hay backend, client đều phải hiểu URL, method, header, body, status và lỗi truyền tải; sự khác biệt nằm ở môi trường thực thi, chính sách bảo mật và cách sử dụng kết quả response.
