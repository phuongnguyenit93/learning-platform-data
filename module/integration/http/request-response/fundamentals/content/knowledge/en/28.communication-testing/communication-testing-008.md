# Kiểm thử CORS bằng trình duyệt và phân biệt với lời gọi ngoài trình duyệt

Một lập trình viên gọi API bằng `curl` và nhận `200 OK` cùng JSON hợp lệ. Nhưng khi giao diện web dùng `fetch()` gọi đúng URL đó, trình duyệt báo:

```text
Access to fetch at 'http://127.0.0.1:9090/api'
from origin 'http://127.0.0.1:8080'
has been blocked by CORS policy ...
```

Hai kết quả này **có thể cùng đúng**. API có thể đã xử lý yêu cầu và gửi response `200`, nhưng trình duyệt từ chối cho JavaScript đọc response vì máy chủ chưa cấp quyền truy cập giữa các origin. `curl`, Postman và phần lớn HTTP client phía server **không tự thực thi chính sách CORS của trình duyệt**.

Bài này thuộc chương **Kiểm thử giao tiếp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Trong hành trình HTTP request-response, URL, method, status code, header, body, phiên bản giao thức và kết nối đều quan trọng; CORS bổ sung một lớp kiểm soát của **trình duyệt** lên việc JavaScript truy cập phản hồi từ origin khác. Mục tiêu là kiểm thử toàn bộ hành trình qua browser, phân biệt lỗi CORS với lỗi HTTP/thất bại truyền tải và đọc đúng vai trò của request/response headers.

Sau bài học, bạn có thể:

- Xác định hai URL có **cùng origin** hay không, và khi nào browser cần CORS.
- Phân biệt **CORS request thông thường**, **preflight OPTIONS**, **actual request** và **response mà JavaScript được phép đọc**.
- Kiểm thử `Access-Control-Allow-Origin`, các header cho phép method/header, cookie/credentials và header response được expose.
- Tái hiện trường hợp `curl` trả `200` nhưng `fetch()` lỗi với server Java chạy tại máy cá nhân.
- Dùng DevTools và browser automation khoanh vùng lỗi tại preflight, gateway, API, cache hoặc chính sách bảo mật khác.

## 1. Origin là gì và vì sao browser quan tâm?

**Origin** được xác định bằng bộ ba **scheme + hostname + port**. Path, query string và fragment không thuộc origin.

| URL A | URL B | Cùng origin? | Vì sao? |
|---|---|---|---|
| `https://app.example.test/home` | `https://app.example.test/api/orders` | Có | Cùng scheme, host, port mặc định 443 |
| `https://app.example.test` | `http://app.example.test` | Không | Khác scheme |
| `https://app.example.test` | `https://api.example.test` | Không | Khác hostname |
| `http://127.0.0.1:8080` | `http://127.0.0.1:9090` | Không | Khác port |
| `https://api.example.test/v1?a=1` | `https://api.example.test/v2?a=2` | Có | Khác path/query không tạo origin mới |
| `http://localhost:8080` | `http://127.0.0.1:8080` | Không | Khác hostname dù có thể trỏ cùng máy |

Trình duyệt thực thi **Same-Origin Policy (SOP)** để hạn chế một tài liệu/script từ origin A đọc dữ liệu riêng của origin B. CORS (*Cross-Origin Resource Sharing*) là cơ chế dùng **HTTP headers** để origin B cho phép một số JavaScript ở origin A truy cập response của nó.

Ví dụ:

```mermaid
sequenceDiagram
    participant JS as JavaScript @ 127.0.0.1:8080
    participant B as Trình duyệt
    participant API as API @ 127.0.0.1:9090
    JS->>B: fetch("http://127.0.0.1:9090/api")
    B->>API: GET /api + Origin: http://127.0.0.1:8080
    API-->>B: 200 + JSON + Access-Control-Allow-Origin
    alt CORS cho phép
        B-->>JS: Response đọc được
    else CORS không cho phép
        B--xJS: Lỗi CORS / TypeError
    end
```

CORS kiểm soát **khả năng truy cập response từ mã JavaScript trong browser**. Nó không phải giao thức xác thực và không tự bảo đảm request nguy hiểm sẽ không tới server. Một số request cross-origin vẫn được gửi trước khi browser chặn JavaScript đọc phản hồi.

### Cross-origin khác cross-site

**Cross-origin** so sánh chính xác scheme, host và port. **Cross-site** trong cơ chế cookie `SameSite` thường xét scheme và *registrable domain* (ví dụ `example.test`), không dùng port để phân biệt.

- `https://app.example.test` → `https://api.example.test`: **cross-origin**, nhưng thông thường **same-site**.
- `http://127.0.0.1:8080` → `http://127.0.0.1:9090`: **cross-origin**, nhưng **same-site** do khác port.
- `https://app.example.test` → `https://payments.example-pay.test`: thường vừa **cross-origin** vừa **cross-site**.

Điều này giải thích vì sao **CORS** và cookie **SameSite** thường cùng xuất hiện trong một lỗi nhưng giải quyết hai bài toán khác nhau. Khi kiểm thử, cần ghi đủ origin của trang, origin API và cấu hình cookie.

## 2. Bài toán thật: API trả 200 nhưng `fetch()` thất bại

Giả sử trang được mở tại:

```text
http://127.0.0.1:8080/
```

JavaScript gọi:

```js
const response = await fetch("http://127.0.0.1:9090/api");
console.log(response.status);
console.log(await response.json());
```

Trình duyệt thường gửi request có header quản lý bởi browser:

```http
GET /api HTTP/1.1
Host: 127.0.0.1:9090
Origin: http://127.0.0.1:8080
Accept: */*
```

Nếu API trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

thì JSON và HTTP framing đều hợp lệ, nhưng response **thiếu `Access-Control-Allow-Origin`**. JavaScript không được quyền đọc response. Trong `fetch()`, promise thường bị reject bằng `TypeError`, thay vì trả một `Response` với `status = 200`.

Nếu API trả thêm:

```http
Access-Control-Allow-Origin: http://127.0.0.1:8080
```

thì browser cho phép JavaScript truy cập response đối với một request không dùng credentials và không vi phạm chính sách khác.

**Hai điều cần luôn ghi riêng trong báo cáo kiểm thử:**

1. **Server đã làm gì?** Có nhận request, trả mã HTTP nào, body và header nào?
2. **Browser cho JavaScript thấy gì?** Nhận `Response` hợp lệ, bị chặn do CORS, hay bị lỗi kết nối/TLS/CSP?

Không ghi “API trả 0” khi `fetch()` bị chặn: mã `0` trong một số giao diện hoặc opaque response **không phải HTTP status do server trả**. Lỗi mạng thật cũng có thể khiến `fetch()` reject `TypeError`, nên cần kết hợp Network panel và console để xác định nguyên nhân.

## 3. Khi nào browser gửi preflight `OPTIONS`?

Không phải request cross-origin nào cũng có preflight. Browser có thể gửi **actual request** ngay đối với các yêu cầu đáp ứng điều kiện *CORS-safelisted*.

Một số tình huống thường gặp:

| Request từ JavaScript | Thường có preflight? | Giải thích |
|---|---|---|
| `GET` không có header tự đặt không safelisted | Không | Method thuộc nhóm safelisted |
| `HEAD` thông thường | Không | Method thuộc nhóm safelisted |
| `POST` với `Content-Type: text/plain` và header phù hợp | Không | Thỏa điều kiện safelisted trong tình huống thông thường |
| `POST` với `Content-Type: application/x-www-form-urlencoded` | Không | Loại content type safelisted |
| `POST` với `Content-Type: multipart/form-data` do browser tạo phù hợp | Không, trong tình huống thông thường | Content type safelisted, còn phải xét các header/giới hạn khác |
| `POST` với `Content-Type: application/json` | **Có** | `application/json` không thuộc nhóm content type safelisted |
| `PUT` hoặc `DELETE` | **Có** | Method không thuộc nhóm safelisted |
| `GET` thêm `Authorization` hoặc `X-Client-Version` | **Có** | Header do script đặt không thuộc nhóm safelisted |
| `GET` với `credentials: "include"` nhưng không thêm header đặc biệt | Không chỉ vì credentials | Cookie do browser quản lý không tự động kích hoạt preflight |

Đây là quy tắc thực hành cho các request `fetch()` thông thường. Chuẩn Fetch có thêm điều kiện chi tiết về header/value và cách tải nội dung; đừng quy mọi khác biệt chỉ cho method.

### Một preflight hoàn chỉnh

JavaScript:

```js
await fetch("https://api.example.test/v1/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer demo-token"
  },
  body: JSON.stringify({ cartId: "cart-17" })
});
```

Browser từ `https://app.example.test` có thể gửi preflight:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Server/gateway cần cho phép origin, method và những request headers tương ứng:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Nếu preflight được chấp nhận, browser mới gửi actual request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/json
Authorization: Bearer demo-token
Content-Length: 20

{"cartId":"cart-17"}
```

Response actual vẫn cần CORS:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"orderId":"ord-901"}
```

**Preflight thành công không thay thế CORS của actual response.** Nếu `OPTIONS` trả đủ header nhưng `POST` trả `201` thiếu `Access-Control-Allow-Origin`, JavaScript vẫn bị chặn.

### Vì sao preflight không nên phụ thuộc phiên đăng nhập?

Preflight theo chuẩn được gửi **không kèm credentials của người dùng** trong các trường hợp thông thường. Nếu gateway bắt buộc mọi `OPTIONS` phải có cookie, session hoặc Bearer token, preflight rất dễ nhận `401/403` và actual request sẽ không được gửi.

Điều này không có nghĩa “bỏ authentication cho API”. Gateway nên xử lý preflight đúng quy tắc CORS; actual request `POST/GET` vẫn phải xác thực, phân quyền và validate đầu vào như thường.

### Caching của preflight

`Access-Control-Max-Age` cho browser lưu kết quả preflight một khoảng thời gian; trình duyệt có thể giới hạn thời gian tối đa khác với con số server gửi. Đây là **preflight cache riêng**, không đồng nghĩa với cache HTTP thông thường của response JSON.

Khi thay đổi cấu hình CORS mà không còn thấy `OPTIONS`, hãy kiểm thử với origin/URL mới, dữ liệu duy nhất hoặc profile trình duyệt mới; kiểm tra cả các lớp cache tại CDN/proxy. Không kết luận “browser bỏ qua preflight” chỉ dựa trên một lần mở Network panel.

## 4. Đọc đúng các header CORS

| Header | Nằm ở đâu? | Vai trò cần kiểm thử |
|---|---|---|
| `Origin` | Request do browser tạo | Cho biết origin muốn truy cập API |
| `Access-Control-Request-Method` | Preflight request | Browser muốn dùng method gì cho actual request |
| `Access-Control-Request-Headers` | Preflight request | Những request header không safelisted cần được cho phép |
| `Access-Control-Allow-Origin` | Response preflight và actual | Origin nào được phép đọc response; một origin cụ thể hoặc `*` trong trường hợp phù hợp |
| `Access-Control-Allow-Methods` | Response preflight | Các method được phép trong preflight |
| `Access-Control-Allow-Headers` | Response preflight | Các header của actual request được phép |
| `Access-Control-Allow-Credentials` | Response preflight và actual khi dùng credentials | Với credentialed CORS request, phải là `true` cùng origin tường minh |
| `Access-Control-Max-Age` | Response preflight | Gợi ý thời gian cache kết quả preflight |
| `Access-Control-Expose-Headers` | Response actual | Cho JavaScript đọc những response header ngoài danh sách mặc định được expose |
| `Vary: Origin` | Response qua HTTP cache | Tránh dùng lẫn response đã cấp CORS cho hai origin khi giá trị ACAO thay đổi |

**Cảnh báo về header:** `Access-Control-Allow-Origin` không nhận danh sách kiểu `https://a.test, https://b.test`. Nếu có nhiều origin hợp lệ, server kiểm tra `Origin` bằng allowlist và trả lại **một origin chính xác** phù hợp request. Khi response thay đổi theo origin, cần `Vary: Origin` và cấu hình cache đúng.

Với preflight mà response thay đổi theo `Access-Control-Request-Method` hoặc `Access-Control-Request-Headers`, có thể cần đưa các trường này vào `Vary` của response được cache chung.

## 5. Cookies, credentials và wildcard

Một `fetch()` cross-origin mặc định dùng `credentials: "same-origin"`: browser **không gửi cookies cho origin khác** theo thiết lập mặc định này. Nếu API cần cookie từ origin được gọi, mã thường phải dùng:

```js
const response = await fetch("https://api.example.test/me", {
  credentials: "include"
});
```

Đối với credentialed CORS request, response phải có dạng:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Cấu hình sau **không hợp lệ khi browser đang gửi request ở chế độ credentials `include`**:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Browser sẽ chặn JavaScript đọc response. `*` chỉ phù hợp cho những trường hợp truy cập không dùng credentials theo quy tắc CORS; không thể “bật cả hai” để cho phép cookie từ mọi trang.

### Cookie còn chịu chính sách riêng

Kể cả CORS cho phép, cookie có thể không được gửi/lưu vì:

- Cookie thiếu hoặc có `Domain`/`Path` không phù hợp URL.
- `Secure` yêu cầu kết nối an toàn theo quy tắc browser.
- `SameSite=Lax`/`Strict` ngăn cookie trong một số ngữ cảnh **cross-site**.
- Cookie dùng cross-site thường cần `SameSite=None; Secure` khi trình duyệt cho phép; trình duyệt có thể còn áp dụng hạn chế cookie bên thứ ba.
- Người dùng hoặc browser chặn cookie, hoặc profile test có trạng thái cookie cũ.

**CORS không phải CSRF protection.** Một request cross-site có thể được browser gửi tới server trong một số điều kiện ngay cả khi JavaScript sau đó không đọc được response. API thay đổi trạng thái cần cơ chế chống CSRF/phân quyền thích hợp, cùng với cookie policy; không coi “đã khóa CORS” là bảo đảm không ai có thể gửi request.

### Header response nào JavaScript đọc được?

Ví dụ response actual:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: X-Trace-Id
X-Trace-Id: trace-abcdef
Set-Cookie: session=demo; HttpOnly; Secure; SameSite=None

{"ok":true}
```

JavaScript:

```js
const r = await fetch("https://api.example.test/me", {
  credentials: "include"
});
console.log(r.headers.get("X-Trace-Id")); // đọc được nếu được expose
console.log(r.headers.get("Set-Cookie"));  // null: browser không expose header này
```

Những response headers như `Content-Type`, `Content-Length`, `Cache-Control` thuộc danh sách mặc định có thể đọc qua CORS trong điều kiện phù hợp. `Set-Cookie` là *forbidden response-header name* đối với JavaScript và **không thể mở bằng `Access-Control-Expose-Headers`**.

## 6. Dựng phòng thí nghiệm CORS bằng Java

Cần một môi trường mà người học biết chắc **hai origin khác nhau**. Dưới đây là chương trình Java tạo:

- **Trang web:** `http://127.0.0.1:8080/`.
- **API:** `http://127.0.0.1:9090/api?mode=good`.

Hai địa chỉ khác port nên cross-origin, dù cùng máy. Chương trình chỉ lắng nghe `127.0.0.1`, dùng các API có sẵn của **Java 17+**, không cần framework hay dependency ngoài.

Tạo một file `CorsLab.java` khi thực hành:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class CorsLab {
    private static final String UI_ORIGIN = "http://127.0.0.1:8080";

    public static void main(String[] args) throws IOException {
        HttpServer ui = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);
        HttpServer api = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 9090), 0);

        ui.createContext("/", exchange -> {
            String html = """
                <!doctype html>
                <html lang="vi">
                  <meta charset="utf-8">
                  <title>CORS Lab</title>
                  <h1>CORS Lab</h1>
                  <p>Mo DevTools Console de chay cac lenh trong bai.</p>
                </html>
                """;
            byte[] body = html.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/html; charset=utf-8");
            exchange.sendResponseHeaders(200, body.length);
            try (var out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        api.createContext("/api", CorsLab::handleApi);
        ui.start();
        api.start();
        System.out.println("UI:  " + UI_ORIGIN + "/");
        System.out.println("API: http://127.0.0.1:9090/api?mode=good");
    }

    private static void handleApi(HttpExchange ex) throws IOException {
        String query = ex.getRequestURI().getRawQuery();
        String mode = "good";
        if (query != null) {
            for (String part : query.split("&")) {
                if (part.startsWith("mode=")) {
                    mode = part.substring("mode=".length());
                }
            }
        }

        String origin = ex.getRequestHeaders().getFirst("Origin");
        var headers = ex.getResponseHeaders();
        headers.set("Cache-Control", "no-store");
        headers.set("Vary",
                "Origin, Access-Control-Request-Method,"
                        + " Access-Control-Request-Headers");

        if ("wildcard".equals(mode) || "badcred".equals(mode)) {
            headers.set("Access-Control-Allow-Origin", "*");
            if ("badcred".equals(mode)) {
                headers.set("Access-Control-Allow-Credentials", "true");
            }
        } else if ("wrong-origin".equals(mode)) {
            headers.set("Access-Control-Allow-Origin",
                    "http://127.0.0.1:7000");
        } else if (!"missing".equals(mode)
                && !"error-nocors".equals(mode)
                && UI_ORIGIN.equals(origin)) {
            headers.set("Access-Control-Allow-Origin", UI_ORIGIN);
            headers.set("Access-Control-Allow-Credentials", "true");
            headers.set("Access-Control-Expose-Headers", "X-Trace-Id");
        }

        if ("OPTIONS".equals(ex.getRequestMethod())) {
            if ("preflight-denied".equals(mode)) {
                ex.sendResponseHeaders(403, -1);
            } else {
                headers.set("Access-Control-Allow-Methods",
                        "GET, POST, OPTIONS");
                headers.set("Access-Control-Allow-Headers",
                        "Content-Type, Authorization, X-Client-Version");
                headers.set("Access-Control-Max-Age", "60");
                ex.sendResponseHeaders(204, -1);
            }
            ex.close();
            return;
        }

        String method = ex.getRequestMethod();
        if (!"GET".equals(method) && !"POST".equals(method)) {
            ex.sendResponseHeaders(405, -1);
            ex.close();
            return;
        }

        // Chỉ đọc body ở môi trường demo; không có logic nghiệp vụ.
        ex.getRequestBody().readAllBytes();

        String cookie = ex.getRequestHeaders().getFirst("Cookie");
        boolean cookieSeen =
                cookie != null && cookie.contains("labSession=demo");
        if ("cookie".equals(mode)) {
            headers.set("Set-Cookie",
                    "labSession=demo; HttpOnly; SameSite=Lax; Path=/");
        }

        boolean error = "error".equals(mode)
                || "error-nocors".equals(mode);
        headers.set("Content-Type", "application/json; charset=utf-8");
        headers.set("X-Trace-Id", "trace-demo-001");

        String json = "{\"ok\":" + (!error)
                + ",\"cookieSeen\":" + cookieSeen + "}";
        byte[] body = json.getBytes(StandardCharsets.UTF_8);
        ex.sendResponseHeaders(error ? 503 : 200, body.length);
        try (var out = ex.getResponseBody()) {
            out.write(body);
        }
    }
}
```

Biên dịch và chạy (ở thư mục chứa file):

```bash
javac CorsLab.java
java CorsLab
```

Truy cập **`http://127.0.0.1:8080/` bằng trình duyệt** rồi mở Developer Tools → **Console**. Trang từ cổng 8080 là yếu tố quan trọng: nếu chạy snippet từ một tab `about:blank`, `file://` hoặc origin khác, kết quả sẽ khác và có thể có `Origin: null`.

Server demo cung cấp các chế độ:

| `mode` | Hành vi API |
|---|---|
| `good` | Trả origin chính xác; hỗ trợ preflight, credentials và expose `X-Trace-Id` |
| `missing` | Không gửi `Access-Control-Allow-Origin` |
| `wrong-origin` | Gửi ACAO cho origin khác |
| `wildcard` | Gửi `Access-Control-Allow-Origin: *` |
| `badcred` | Gửi `*` đồng thời với `Access-Control-Allow-Credentials: true` |
| `preflight-denied` | Trả `403` cho `OPTIONS` |
| `error` | Trả `503` **có** CORS đúng |
| `error-nocors` | Trả `503` **không** có ACAO |
| `cookie` | Set cookie minh họa và báo có nhận cookie từ request hay không |

Lưu ý: server cố ý đơn giản; `Authorization` trong test chỉ là chuỗi giả, server không triển khai xác thực. Một hệ thống thật phải xác thực và phân quyền **sau** khi preflight được xử lý đúng, đồng thời kiểm soát allowlist origin và method theo từng API. Đừng chạy server bài học trên giao diện mạng công khai.

## 7. Thực hành trong DevTools: cùng API, khác kết quả browser

Đứng trong **Console** của tab `http://127.0.0.1:8080/`, khai báo:

```js
const api = "http://127.0.0.1:9090/api";

async function checkCors(mode, options = {}) {
  try {
    const response = await fetch(
      api + "?mode=" + encodeURIComponent(mode),
      options
    );
    const body = await response.text();
    console.log({
      mode,
      status: response.status,
      ok: response.ok,
      type: response.type,
      traceId: response.headers.get("X-Trace-Id"),
      body
    });
  } catch (error) {
    console.log({
      mode,
      errorName: error.name,
      errorMessage: error.message
    });
  }
}
```

### 7.1. Một request GET được CORS cho phép

```js
await checkCors("good");
```

Kỳ vọng: có `status: 200`, `ok: true`, `type: "cors"`, JSON và `traceId: "trace-demo-001"`. Browser đã nhận actual response và cấp quyền đọc header `X-Trace-Id` nhờ `Access-Control-Expose-Headers`.

Mở tab **Network**, bật Preserve log nếu cần. Chọn request đến cổng 9090 và quan sát **Request Headers** có `Origin: http://127.0.0.1:8080`; **Response Headers** có `Access-Control-Allow-Origin: http://127.0.0.1:8080`. GET này thông thường không tạo OPTIONS.

### 7.2. HTTP 200 nhưng browser chặn vì thiếu CORS

```js
await checkCors("missing");
await checkCors("wrong-origin");
```

Kỳ vọng Console hiện thông báo CORS; `checkCors()` bắt được lỗi, thường là `TypeError`. Network panel có thể vẫn cho thấy actual request đã nhận **HTTP 200**.

Đó là hai loại dữ kiện khác nhau:

- **HTTP response ở network:** server trả `200` và body.
- **Đường truy cập của JavaScript:** bị browser chặn, không có đối tượng `Response` để đọc `status` hoặc `body`.

Thử thêm:

```js
await checkCors("error");
await checkCors("error-nocors");
```

Với `error`, JavaScript đọc được response `503`, `response.ok === false` và body báo lỗi. Với `error-nocors`, response trên mạng cũng là `503` nhưng JavaScript bị CORS chặn. Vì vậy, một lỗi CORS ở màn hình có thể đang che giấu lỗi HTTP 401/403/500/503 thực sự.

### 7.3. Preflight do `POST application/json`

```js
await checkCors("good", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "X-Client-Version": "1.0"
  },
  body: JSON.stringify({ itemId: 7 })
});
```

Trong Network, filter theo `api` hoặc `OPTIONS`. Kỳ vọng hai trao đổi:

1. Browser gửi `OPTIONS` với `Origin`, `Access-Control-Request-Method: POST` và `Access-Control-Request-Headers` chứa `content-type, x-client-version`.
2. Sau preflight thành công, browser gửi `POST` thực sự và cho JavaScript đọc JSON.

Trình duyệt có thể dùng preflight cache, nên `OPTIONS` không nhất thiết xuất hiện ở mọi lần chạy lại. Dùng URL/query khác hoặc browser profile mới khi cần chứng minh preflight đã được gửi.

### 7.4. Preflight thất bại: actual request không được gửi

```js
await checkCors("preflight-denied", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ itemId: 7 })
});
```

Kỳ vọng `OPTIONS` nhận `403`. Browser chặn trước khi phát `POST` actual. Dùng log tại API/gateway để xác nhận **không có POST tới handler** trong ca này. Nếu chỉ thấy “CORS error”, rất dễ nhầm rằng POST đã được gửi và thất bại.

### 7.5. Wildcard và credentials

Không dùng credentials:

```js
await checkCors("wildcard");
```

Thông thường thành công: `ACAO: *` cho phép request không dùng credentials.

Yêu cầu browser gửi credentials:

```js
await checkCors("wildcard", { credentials: "include" });
await checkCors("badcred", { credentials: "include" });
await checkCors("good", { credentials: "include" });
```

Hai request đầu bị chặn vì wildcard không thể dùng với credentialed CORS request. Request `good` được CORS cho phép vì header origin chính xác và `Access-Control-Allow-Credentials: true`. Việc CORS cho phép **không tự chứng minh cookie đã tồn tại hoặc được gửi**.

### 7.6. Cookie: kiểm tra việc gửi, nhận và khả năng đọc

Dùng cookie demo với mode `cookie`:

```js
// Có thể mở tab riêng tư hoặc xóa site data trước ca này.
await checkCors("cookie", { credentials: "include" });
await checkCors("cookie", { credentials: "include" });
```

Nếu browser cho phép lưu cookie trong ngữ cảnh này, lần đầu API trả `Set-Cookie`, lần sau request gửi `Cookie: labSession=demo` và JSON có thể chuyển từ `"cookieSeen":false` sang `true`. Vì hai origin khác **port** nhưng vẫn same-site, cookie `SameSite=Lax` phù hợp ví dụ này. Trên hệ thống **cross-site** thật, chính sách cookie có thể khác.

Mở Network → Cookies/Request Headers và Application/Storage để kiểm tra. Trong JavaScript, `response.headers.get("Set-Cookie")` vẫn không đọc được kể cả khi CORS thành công. Không nhầm việc cookie không hiển thị qua `Response.headers` với cookie không được lưu.

### 7.7. Thử `mode: "no-cors"` để hiểu giới hạn

```js
const opaque = await fetch(api + "?mode=missing", {
  mode: "no-cors"
});
console.log(opaque.type);   // "opaque"
console.log(opaque.status); // 0 (không phải status HTTP thực)
console.log(await opaque.text()); // body không đọc được như JSON API
```

`mode: "no-cors"` **không mở khóa CORS**. Nó yêu cầu fetch theo chế độ hạn chế, tạo response dạng `opaque` trong nhiều trường hợp; JavaScript không thể đọc body, status hay header thông thường. Browser cũng giới hạn method/header có thể dùng ở chế độ này. Không nên dùng nó để “sửa” ứng dụng cần đọc JSON API.

## 8. Vì sao `curl` hoặc Postman có thể thành công?

Dùng terminal trong khi Java server còn chạy:

```bash
curl --include \
  'http://127.0.0.1:9090/api?mode=missing'
```

Kỳ vọng thấy HTTP `200` và body JSON. `curl` không tự chặn quyền đọc body theo CORS của trình duyệt.

Thử thêm header `Origin` bằng tay:

```bash
curl --include \
  -H 'Origin: http://127.0.0.1:8080' \
  'http://127.0.0.1:9090/api?mode=missing'
```

Kết quả vẫn đọc được: thêm `Origin` không biến `curl` thành browser có Same-Origin Policy. HTTP client ngoài browser có thể gửi header `Origin` cho mục đích test; còn đối với ứng dụng web, `Origin` là header do browser quản lý, JavaScript thông thường không thể tự đặt tùy ý.

Mô phỏng request preflight bằng `curl`:

```bash
curl --include --request OPTIONS \
  -H 'Origin: http://127.0.0.1:8080' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-client-version' \
  'http://127.0.0.1:9090/api?mode=good'
```

Kỳ vọng status `204` và các header `Access-Control-Allow-*`. Đây là **kiểm thử hợp đồng CORS phía server**, hữu ích để debug cấu hình. Nhưng `curl` sẽ **không tự quyết định** có được gửi actual POST hay không dựa trên kết quả OPTIONS; chỉ browser thực thi quy tắc đó.

Gửi POST ngoài trình duyệt:

```bash
curl --include \
  -H 'Content-Type: application/json' \
  --data '{"itemId":7}' \
  'http://127.0.0.1:9090/api?mode=missing'
```

Dù dùng `application/json`, `curl` chỉ gửi POST trực tiếp, không tự phát `OPTIONS` preflight. Vì vậy, test của API client ngoài browser và test của giao diện web phải là **hai lớp kiểm thử riêng**.

### “Postman chạy được” chứng minh điều gì?

Nó chứng minh endpoint có thể được client đó kết nối và xử lý HTTP trong điều kiện đã gửi. Nó **không chứng minh** browser sẽ chấp nhận `Access-Control-Allow-Origin`, gửi preflight đúng, lưu cookie, phơi bày response headers cho JavaScript hoặc vượt qua CSP.

Ngược lại, nếu `curl` cũng không kết nối được, hãy chẩn đoán DNS, TLS, firewall, URL, method hoặc lỗi server trước khi quy toàn bộ cho CORS.

## 9. Tự động hóa kiểm thử bằng một trình duyệt thực

Khi pipeline cần xác minh CORS của giao diện, có thể dùng Playwright hoặc Selenium chạy Chromium/Firefox/WebKit. Ví dụ Playwright dưới đây giả định đã cài `@playwright/test` và server `CorsLab` đang hoạt động. Đặt ví dụ vào một file test trong dự án thực hành khi cần.

```js
import { test, expect } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("http://127.0.0.1:8080/");
});

test("GET co CORS dung cho phep JavaScript doc JSON", async ({ page }) => {
  const result = await page.evaluate(async () => {
    const response = await fetch(
      "http://127.0.0.1:9090/api?mode=good"
    );
    return {
      status: response.status,
      body: await response.json(),
      traceId: response.headers.get("X-Trace-Id")
    };
  });

  expect(result.status).toBe(200);
  expect(result.body.ok).toBe(true);
  expect(result.traceId).toBe("trace-demo-001");
});

test("GET thieu CORS bi browser chan", async ({ page }) => {
  const result = await page.evaluate(async () => {
    try {
      await fetch("http://127.0.0.1:9090/api?mode=missing");
      return "unexpected-success";
    } catch (error) {
      return error.name;
    }
  });

  expect(result).toBe("TypeError");
});

test("HTTP 503 co CORS van doc duoc status", async ({ page }) => {
  const result = await page.evaluate(async () => {
    const response = await fetch(
      "http://127.0.0.1:9090/api?mode=error"
    );
    return { status: response.status, ok: response.ok };
  });

  expect(result.status).toBe(503);
  expect(result.ok).toBe(false);
});

test("Credentialed request khong cho ACAO wildcard", async ({ page }) => {
  const result = await page.evaluate(async () => {
    try {
      await fetch("http://127.0.0.1:9090/api?mode=wildcard", {
        credentials: "include"
      });
      return "unexpected-success";
    } catch (error) {
      return error.name;
    }
  });

  expect(result).toBe("TypeError");
});
```

Điểm quyết định là gọi `page.goto()` tới origin UI rồi thực hiện `fetch()` **bên trong page.evaluate()**. Dùng request API riêng của test runner hoặc HTTP client Java ở ngoài browser sẽ không áp Same-Origin Policy và có thể khiến test CORS “xanh giả”.

Trong bộ test hoàn chỉnh, bổ sung ca `OPTIONS` và xác minh actual `POST` không đến server khi preflight thất bại. Có thể thu request của browser qua event Network và đối chiếu log backend. Cần kiểm soát preflight cache để test không phụ thuộc lịch sử request trong cùng context.

## 10. Ma trận kiểm thử CORS cho API thực tế

Mỗi ca nên chạy **từ đúng origin UI** bằng browser, kiểm tra Network và kết quả JavaScript. Dùng `curl` phụ trợ để so sánh response server.

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| **CORS-01** | GET cross-origin từ origin được phép | JavaScript đọc được status/body, không bị CORS chặn |
| **CORS-02** | GET từ origin không thuộc allowlist | Browser không cho đọc response; server không phản chiếu origin tùy tiện |
| **CORS-03** | GET thiếu ACAO dù HTTP 200 | `fetch()` bị reject, Network vẫn có thể thấy HTTP 200 |
| **CORS-04** | ACAO trả origin khác | Browser chặn truy cập response |
| **CORS-05** | ACAO `*`, request không dùng credentials | CORS có thể cho phép theo quy tắc của request |
| **CORS-06** | ACAO `*` với `credentials: "include"` | Browser chặn, kể cả server trả 200 |
| **CORS-07** | ACAO tường minh, ACAC `true`, credentials include | Browser cho đọc response; kiểm tra cookie riêng |
| **CORS-08** | ACAO tường minh nhưng thiếu ACAC khi include | Browser chặn |
| **CORS-09** | `POST application/json` | Có preflight hợp lệ trước actual POST nếu chưa cache |
| **CORS-10** | `PUT/DELETE` hoặc header `Authorization` | Preflight chứa đúng method/header yêu cầu |
| **CORS-11** | `OPTIONS` bị 401/403/405 ở gateway | Actual request bị ngăn; sửa route/auth policy cho preflight |
| **CORS-12** | Preflight cho origin đúng nhưng không cho method/header | Browser ngăn actual request |
| **CORS-13** | Preflight thành công, actual 201 thiếu ACAO | Actual có thể đã được xử lý; JavaScript vẫn bị chặn |
| **CORS-14** | Actual 400/401/403/500/503 | API vẫn cấp CORS đúng để UI đọc status/body lỗi theo hợp đồng |
| **CORS-15** | Redirect 301/302/307/308 giữa các host | Kiểm tra tuyến cuối, method, auth, Origin và CORS ở các response liên quan |
| **CORS-16** | `X-Trace-Id` chưa/đã expose | Header chỉ đọc được khi cấu hình expose phù hợp |
| **CORS-17** | `Set-Cookie` từ response hợp lệ | Cookie tuân browser policy; JavaScript không đọc header Set-Cookie |
| **CORS-18** | Cookie SameSite khác ngữ cảnh same-site/cross-site | Cookie gửi hoặc bị chặn đúng theo ngữ cảnh, độc lập với CORS |
| **CORS-19** | Hai origin hợp lệ dùng chung CDN/cache | ACAO và nội dung không rò rỉ qua cache key; `Vary: Origin` đúng |
| **CORS-20** | `Origin: null`, origin lạ hoặc HTTP/HTTPS khác nhau | Không chấp nhận origin không nằm trong allowlist an toàn |
| **CORS-21** | Preflight được cache | Hành vi vẫn đúng khi thay method/header/URL/allowlist; không hiểu nhầm không có OPTIONS |
| **CORS-22** | `mode: "no-cors"` | Response opaque không đọc được body/status như JSON API |
| **CORS-23** | Request bị CSP `connect-src` hoặc mixed content chặn | Phân biệt chính sách này với response CORS từ server |
| **CORS-24** | Browser thật và `curl` cùng URL | Ghi rõ khác biệt enforcement; không kết luận CORS pass từ `curl` |

Không nhất thiết mọi dịch vụ đều dùng cookie hay CDN. Hãy chọn case theo thực tế nhưng phải bao phủ **origin được phép**, **origin bị từ chối**, **preflight**, **actual response lỗi HTTP** và **kết quả JavaScript**.

## 11. Các tình huống lỗi hay bị quy nhầm cho CORS

### 11.1. HTTP 401/403 khác với “browser không được đọc 401/403”

Với một request cross-origin thông thường, API có thể thực sự trả:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"error":"unauthorized"}
```

Browser cho JavaScript đọc `status = 401` nếu CORS hợp lệ. Khi gateway trả `401` nhưng **bỏ header ACAO**, UI chỉ thấy lỗi CORS chung và khó thông báo đúng nghiệp vụ. Phải cấu hình CORS trên **đường phản hồi lỗi** của gateway, middleware, WAF hoặc reverse proxy, không chỉ cho các response `2xx`.

Với preflight thì khác: một `OPTIONS 401` có thể ngăn actual request chạy. Hãy xem request nào nhận 401 trước khi sửa.

### 11.2. Lỗi DNS/TLS/network không được sửa bằng `Access-Control-Allow-Origin`

Nếu tên miền không phân giải, TLS certificate sai, socket bị reset hoặc gateway timeout trước khi gửi response, browser có thể cũng trả lỗi `TypeError: Failed to fetch`. Những lỗi này **không tự trở thành lỗi CORS chỉ vì phát sinh khi fetch cross-origin**. Kiểm tra Network: request có nhận response headers hay không, mã lỗi mạng cụ thể, đường TLS và log gateway.

### 11.3. CSP, mixed content và extension có thể chặn request trước

Nếu trang HTTPS cố gọi API HTTP không an toàn, browser thường áp quy tắc mixed content; nếu trang có CSP `connect-src 'self'`, fetch đến API khác origin có thể bị từ chối trước khi request đi. Browser extension hoặc service worker cũng có thể thay đổi hành vi. Một response có ACAO hoàn hảo **không thể tự vượt** các chính sách bảo mật khác.

### 11.4. Redirect có thể thay URL và điều kiện CORS

Một endpoint `/api` chuyển sang `/login` ở hostname khác có thể khiến origin/URL/credential của chặng cuối khác kỳ vọng. Browser áp chính sách CORS và redirect theo luồng Fetch; một số trường hợp redirect sau preflight hoặc redirect có credentials trong URL bị giới hạn. Kiểm tra **toàn bộ redirect chain** trong Network, đặc biệt:

- Status `301/302/303/307/308`, header `Location` và scheme/host đích.
- Method/body có được giữ đúng theo từng mã redirect hay không.
- Header `Authorization`/cookie có được browser chuyển theo chính sách an toàn hay không.
- Response cuối có CORS phù hợp với origin UI hay không.

Không bật `redirect: "manual"` để “né” vấn đề CORS: browser có thể trả opaque-redirect response, không cho JavaScript tùy ý đọc `Location`.

### 11.5. CDN có thể cache sai header CORS

Giả sử CDN cache response với `Access-Control-Allow-Origin: https://app-a.example.test` rồi phục vụ cùng object cho `https://app-b.example.test`. App B có thể bị chặn dù B hợp lệ. Nếu cache biến thể theo origin, cần `Vary: Origin` và cấu hình cache key tương thích. Nếu response chứa dữ liệu cá nhân, còn phải xét `Cache-Control`, cookie/auth và phân tách dữ liệu: CORS không thay thế kiểm soát cache.

Một lỗi nguy hiểm hơn là backend phản chiếu **mọi** `Origin` mà không kiểm tra allowlist, đồng thời cho phép credentials. Khi đó trang không tin cậy có thể được browser cấp quyền đọc response cá nhân hóa của người dùng nếu cookie được gửi. Chỉ trả ACAO cho origin thực sự được cấp phép.

### 11.6. `Origin: null` không phải lựa chọn “cho phép localhost”

Nguồn opaque như một số tài liệu `file://`, iframe sandbox hoặc URL đặc biệt có thể gửi `Origin: null`. Không nên chấp nhận rộng rãi giá trị `null` như cách sửa lỗi dev, vì các trang không đáng tin cũng có thể tạo opaque origin. Thay vào đó, phục vụ trang UI qua HTTP tại origin xác định trong môi trường phát triển.

### 11.7. WebSocket, navigation và tài nguyên nhúng có quy tắc riêng

CORS dùng cho nhiều kiểu request script và tài nguyên chịu cơ chế CORS, nhưng không có nghĩa mọi hoạt động cross-origin của trình duyệt đều tạo preflight `OPTIONS`. Một điều hướng trang thông thường, ảnh nhúng hay `WebSocket` có ngữ nghĩa và chính sách riêng. WebSocket handshake có thể mang `Origin`, nhưng WebSocket **không được bảo vệ bởi cơ chế CORS preflight/ACAO như `fetch()`**; server WebSocket phải kiểm tra origin và xác thực theo yêu cầu. Không dùng kết quả test fetch để suy kết quả bảo vệ WebSocket.

## 12. Quy trình chẩn đoán một lỗi CORS trong sản phẩm

Khi UI báo lỗi CORS, đi theo một chuỗi câu hỏi có thể quan sát được:

```mermaid
flowchart TD
    A["JavaScript fetch thất bại"] --> B{"Network có request tới API?"}
    B -- "Không" --> C["Kiểm tra CSP, mixed content, URL và lỗi browser trước network"]
    B -- "Có" --> D{"Có preflight OPTIONS?"}
    D -- "Có" --> E{"OPTIONS được browser chấp nhận?"}
    E -- "Không" --> F["Kiểm tra Origin, method/header được cho phép, OPTIONS 2xx, auth/WAF/gateway"]
    E -- "Có" --> G["Kiểm tra actual request"]
    D -- "Không" --> G
    G --> H{"Actual có HTTP response hoàn chỉnh?"}
    H -- "Không" --> I["Kiểm tra DNS/TLS/timeout/stream/network"]
    H -- "Có" --> J{"ACAO/ACAC phù hợp origin và credentials?"}
    J -- "Không" --> K["Sửa cấu hình CORS tại tầng phát response, kể cả lỗi 4xx/5xx"]
    J -- "Có" --> L["Xem status, body, auth/cookie, redirect và parser ứng dụng"]
```

**Thực hiện cụ thể:**

1. Xác nhận URL đang mở trong thanh địa chỉ. Ghi origin chính xác (scheme, hostname, port); đừng dùng `localhost` và `127.0.0.1` thay nhau tùy tiện.
2. Trong DevTools → Network, chọn request bị lỗi. Ghi method, URL, request `Origin`, các header preflight và status thực tế nếu có.
3. Nếu có `OPTIONS`, đọc **response của OPTIONS** trước. Với lỗi preflight, actual request có thể chưa chạy.
4. Nếu preflight pass hoặc không cần preflight, đọc **response actual**. Kiểm tra ACAO/ACAC, redirect, `401/403/5xx` và body.
5. Dùng `curl` mô phỏng từng request HTTP để kiểm tra server/gateway trả header gì; sau đó **xác nhận lại bằng browser**.
6. Xem cookie, `SameSite`, `credentials`, CSP và cache nếu symptom không được giải thích chỉ bởi ACAO.
7. Sau khi sửa, kiểm thử lại bằng profile hoặc URL có trạng thái cache được kiểm soát. Đảm bảo cả đường thành công lẫn đường lỗi đều có CORS đúng.

### Ghi nhận lỗi trong báo cáo

Một lỗi CORS có giá trị chẩn đoán nên chứa tối thiểu:

```text
UI origin:        https://app.example.test
API URL:          https://api.example.test/v1/orders
Browser:          Chromium, phiên bản test
Fetch:            POST, Content-Type: application/json,
                  credentials: include
Preflight:        OPTIONS 401 tại gateway
Actual request:   Không được gửi
Console:          CORS preflight failure
Curl observation: OPTIONS cùng Origin cũng nhận 401
Expected:         OPTIONS 204 với ACAO=UI origin,
                  ACAM chứa POST, ACAH chứa Content-Type,
                  ACAC=true theo hợp đồng
Owner to fix:     Gateway / preflight routing
```

Tránh ghi token thật hay giá trị cookie của người dùng vào log test. Các header có thông tin nhạy cảm có thể được redacted; chỉ cần nêu tên header và trạng thái có/không.

## 13. Bài tập vận dụng

### Bài A — Preflight bị `401`

Giao diện `https://app.example.test` gọi `POST https://api.example.test/orders` với `Content-Type: application/json` và Bearer token. Network thấy `OPTIONS 401`, không có `POST`.

**Câu hỏi:** Token có sai không? Đổi gì để kiểm thử?

**Gợi ý:** Chưa thể kết luận token sai, vì preflight thường không gửi Authorization token. Kiểm tra quy tắc auth/gateway cho `OPTIONS` và response ACAO/ACAM/ACAH; actual POST vẫn phải được xác thực.

### Bài B — `curl` được 200 nhưng browser thấy CORS

`curl -i https://api.example.test/me` cho `200`. Browser từ app origin nhận được 200 trong Network nhưng `fetch()` reject `TypeError`; response không có ACAO.

**Câu hỏi:** API xử lý đúng rồi, vì sao UI không dùng được?

**Gợi ý:** SOP/CORS do browser kiểm soát khả năng đọc. Server phải cấp đúng `Access-Control-Allow-Origin` cho UI; `curl` không thực thi chính sách đó.

### Bài C — Có ACAO nhưng cookie không được gửi

Response có `Access-Control-Allow-Origin: https://app.example.test`, nhưng API không nhận session cookie khi UI gọi từ origin khác.

**Câu hỏi:** Nên kiểm tra những đâu?

**Gợi ý:** `fetch credentials`, `Access-Control-Allow-Credentials`, thuộc tính `SameSite`/`Secure`/`Domain`/`Path`, browser cookie restrictions và việc hai origin là same-site hay cross-site.

### Bài D — API trả 503 nhưng UI báo CORS

Gateway phát sinh `503` khi upstream chết và không thêm ACAO. UI chỉ hiện “Failed to fetch”.

**Câu hỏi:** Test gì sau khi sửa?

**Gợi ý:** Đảm bảo gateway vẫn trả CORS hợp lệ cho response lỗi để JavaScript thấy `status = 503`. Không biến 503 thành 200; UI phải phân biệt lỗi server với lỗi CORS.

### Bài E — Thêm `mode: "no-cors"` thì promise resolve

Lập trình viên sửa lỗi bằng:

```js
const r = await fetch("https://api.example.test/me", {
  mode: "no-cors"
});
console.log(r.status); // 0
```

**Câu hỏi:** Vì sao UI vẫn không hiển thị được thông tin tài khoản?

**Gợi ý:** Response opaque không cho JavaScript đọc status/body/headers. Cần cấu hình CORS của API chính xác và bảo đảm credential/cookie nếu cần.

### Bài F — Cache phản hồi ACAO của origin khác

CDN có hai UI origin được phép: `https://admin.example.test` và `https://app.example.test`. App thường bị chặn sau khi admin gọi cùng API trước.

**Câu hỏi:** Nghi ngờ gì?

**Gợi ý:** Cache trả lại ACAO dành cho origin khác. Kiểm tra allowlist, `Vary: Origin` và cách CDN xác định cache key. Tách dữ liệu cá nhân khỏi shared cache theo chính sách tương ứng.

## 14. Checklist hoàn thành kiểm thử CORS

Một bộ kiểm thử CORS đạt yêu cầu khi có bằng chứng cho các tiêu chí sau:

- **Origin được xác định chính xác:** scheme, hostname, port của UI và API được ghi rõ.
- **Dùng browser thật:** kiểm tra phản hồi mà JavaScript có thể đọc, không chỉ response nhận bằng `curl`/Postman.
- **Bao phủ hai nhánh request:** request không preflight và request có preflight `OPTIONS` do method/header/content type.
- **Kiểm tra cả preflight và actual response:** origin, allowed method/headers, credentials, expose headers và các đường lỗi.
- **Cookie kiểm tra độc lập:** `credentials`, `SameSite`, `Secure`, `Domain`, `Path` và trạng thái browser được quan sát.
- **Không mở quyền quá mức:** không phản chiếu origin không tin cậy, không dùng `*` với credentials, không coi CORS là authentication/CSRF defense.
- **Có thử lỗi HTTP thực:** `401/403/503` cần được JavaScript đọc đúng khi hợp đồng yêu cầu; không để header CORS chỉ xuất hiện ở `2xx`.
- **Có thử cache, redirect và gateway:** CORS tiếp tục đúng ở tuyến thật, khi preflight cache hit và khi response do trung gian phát sinh.
- **Phân biệt lỗi:** DNS/TLS, CSP, mixed content, CORS, HTTP status và JSON/business validation không bị gộp thành một nhóm.
- **Có thể tái hiện:** ghi request headers, response headers, preflight/actual status, console, Network và origin của trang test.

Điểm mấu chốt: **HTTP client ngoài browser kiểm tra được API có trả response hay không; trình duyệt còn quyết định JavaScript từ origin nào được phép đọc response đó.** Bài kiểm thử CORS chỉ hoàn chỉnh khi xác minh cả phản hồi trên mạng lẫn kết quả thực tế trong JavaScript tại đúng origin UI.

