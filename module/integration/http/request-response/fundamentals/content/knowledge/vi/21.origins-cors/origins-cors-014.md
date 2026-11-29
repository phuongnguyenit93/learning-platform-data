# Vì sao yêu cầu từ Java hoặc curl có thể chạy khi trình duyệt báo lỗi CORS

> **Chương: Nguồn gốc và CORS**  
> **Trọng tâm:** Cùng một API có thể trả HTTP `200 OK` cho `curl` hoặc chương trình Java, nhưng `fetch()` trên một trang web lại báo lỗi CORS. Muốn giải thích hiện tượng này, cần tách việc **máy chủ xử lý HTTP** khỏi việc **trình duyệt cho phép JavaScript đọc phản hồi**.

## 1. Tình huống: API trả JSON nhưng trang web không đọc được

Giả sử trang web chạy ở `https://app.example.test`, còn API ở `https://api.example.test`. Người phát triển kiểm tra trực tiếp:

```bash
curl -i https://api.example.test/v1/products
```

Máy chủ trả về:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"products":[{"id":1,"name":"Keyboard"}]}
```

Tương tự, ứng dụng Java gọi được API bằng `HttpClient`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ApiClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/products"))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println(response.statusCode());
        System.out.println(response.body());
    }
}
```

Nhưng đoạn mã chạy **trong trang web** lại thất bại:

```javascript
fetch("https://api.example.test/v1/products")
  .then(response => response.json())
  .then(console.log)
  .catch(console.error);
```

Console có thể hiển thị thông báo tương tự:

```text
Access to fetch at 'https://api.example.test/v1/products'
from origin 'https://app.example.test' has been blocked by CORS policy:
No 'Access-Control-Allow-Origin' header is present...
```

Không có mâu thuẫn: máy chủ **đã có thể xử lý và trả phản hồi HTTP**; trình duyệt **không cho mã JavaScript ở nguồn gốc khác đọc phản hồi ấy** vì máy chủ chưa cho phép qua CORS. Thông báo lỗi trong console là biểu hiện của chính sách bảo mật phía trình duyệt, không tự nó chứng minh máy chủ đã trả `4xx` hay API ngừng hoạt động.

## 2. Origin và chính sách cùng nguồn gốc

Một **origin** (nguồn gốc) được xác định bởi bộ ba **scheme + hostname + port** của URL. Đường dẫn và query string không nằm trong bộ ba này.

| Trang đang mở | URL được gọi | Cùng origin? | Lý do |
|---|---|---|---|
| `https://app.example.test` | `https://app.example.test/api` | Có | Cùng scheme, host, cổng mặc định `443` |
| `https://app.example.test` | `https://api.example.test/data` | Không | Khác hostname |
| `https://app.example.test` | `http://app.example.test/data` | Không | Khác scheme `https`/`http` |
| `http://localhost:3000` | `http://localhost:8080/api` | Không | Khác cổng `3000`/`8080` |
| `https://app.example.test/a` | `https://app.example.test/b?x=1` | Có | Chỉ khác path/query |

Trình duyệt áp dụng **Same-Origin Policy (SOP)** để hạn chế một tài liệu hoặc script ở origin A truy cập dữ liệu từ origin B. Nếu không có cơ chế kiểm soát, trang độc hại có thể lợi dụng phiên đăng nhập của người dùng để đọc dữ liệu nhạy cảm từ các trang khác.

**Cross-Origin Resource Sharing (CORS)** là cơ chế dùng các HTTP header để máy chủ thông báo cho trình duyệt **origin nào được phép đọc phản hồi qua những API trình duyệt như `fetch()` và `XMLHttpRequest`**. CORS không thay thế HTTP, cũng không phải cơ chế xác thực người dùng.

Điểm cốt lõi:

- `curl` là HTTP client dòng lệnh; `HttpClient` của Java là HTTP client phía ứng dụng. Hai client này **không tự áp dụng CORS của trình duyệt**. Chúng có thể gửi yêu cầu và đọc phản hồi mà máy chủ cho phép trả về.
- JavaScript chạy trên trang web bị ràng buộc bởi chính sách của **trình duyệt**. JavaScript gọi `fetch()` có thể nhận lỗi CORS dù yêu cầu đã đến server và server đã trả dữ liệu.
- Máy chủ vẫn có thể từ chối bất kỳ client nào bằng xác thực, phân quyền, firewall, giới hạn tốc độ hoặc quy tắc nghiệp vụ. Không bị CORS chặn **không** đồng nghĩa được phép truy cập mọi tài nguyên.

```mermaid
flowchart TD
    A[JavaScript trên app.example.test] --> B[Trình duyệt gửi yêu cầu HTTP]
    B --> C[API tại api.example.test]
    C --> D[Phản hồi HTTP và các CORS header]
    D --> E{Trình duyệt kiểm tra CORS}
    E -->|Hợp lệ| F[JavaScript đọc status, header, body được phép]
    E -->|Không hợp lệ| G[JavaScript bị chặn đọc phản hồi]
    H[curl hoặc Java HttpClient] --> I[API trả phản hồi theo quy tắc HTTP và server]
```

Một lưu ý quan trọng: CORS chủ yếu kiểm soát quyền **đọc kết quả từ JavaScript**. Nó không chặn mọi yêu cầu khác origin. Chẳng hạn, biểu mẫu HTML hoặc một số tài nguyên như ảnh có thể được trình duyệt gửi/tải theo cơ chế riêng, nhưng khả năng truy cập nội dung từ JavaScript vẫn bị giới hạn.

## 3. Phản hồi HTTP thành công vẫn có thể bị chặn đọc

Với yêu cầu `GET` đơn giản ở phần đầu, trình duyệt thường gửi một request tương tự:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: */*
```

`Origin` cho biết nguồn gốc của ngữ cảnh khởi tạo request. Trình duyệt tự quản lý header này; mã JavaScript thông thường không thể tự gán giá trị `Origin` bằng `fetch()`.

Nếu API trả `200 OK` và JSON nhưng **không** có header CORS phù hợp, trình duyệt không cung cấp body cho mã JavaScript gọi `fetch()`. Với request thuộc loại không cần preflight, request **vẫn có thể đã được gửi đầy đủ tới server**, kể cả khi JavaScript nhận lỗi.

Khi API muốn cho phép trang `https://app.example.test`, phản hồi có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"products":[{"id":1,"name":"Keyboard"}]}
```

Lúc này trình duyệt kiểm tra `Access-Control-Allow-Origin`, thấy origin phù hợp rồi cho `fetch()` đọc phản hồi (giả sử không vướng chính sách bảo mật khác). Header `Vary: Origin` cần thiết khi server thay đổi giá trị cho phép theo `Origin`, để cache trung gian không dùng nhầm phản hồi giữa các origin.

### Ba tầng kết quả cần phân biệt

| Tầng | Câu hỏi | Ví dụ kết quả |
|---|---|---|
| Mạng và giao thức | Có kết nối, TLS và trao đổi HTTP được không? | Kết nối thành công; hoặc DNS/TLS/timeout lỗi |
| Xử lý ở máy chủ | API quyết định status và body nào? | `200`, `401`, `403`, `500`; JSON hoặc HTML |
| Quyền đọc trong trình duyệt | SOP/CORS có cho JavaScript thấy phản hồi không? | Đọc được `Response`; hoặc `fetch()` bị từ chối với lỗi CORS |

Ví dụ, API trả `401 Unauthorized` nhưng quên CORS header trên nhánh lỗi. `curl` sẽ nhìn thấy `401`; trình duyệt có thể chỉ báo CORS và JavaScript không đọc được status/body chi tiết. Ngược lại, nếu CORS hợp lệ, `fetch()` **không tự reject vì HTTP `401`/`500`**: mã ứng dụng phải kiểm tra `response.ok` hoặc `response.status`.

```javascript
async function loadProducts() {
  try {
    const response = await fetch("https://api.example.test/v1/products");
    if (!response.ok) {
      throw new Error(`API trả HTTP ${response.status}`);
    }
    return await response.json();
  } catch (error) {
    // Có thể do mạng, CORS hoặc lỗi ứng dụng được ném ở trên.
    console.error(error);
  }
}
```

## 4. Vì sao có lúc trình duyệt gửi OPTIONS trước?

Không phải mọi cross-origin request đều có preflight. Trình duyệt quyết định có cần kiểm tra trước hay không dựa trên **method, header và một số điều kiện của request**. Thuật ngữ thường gặp là *simple request* (request đáp ứng các điều kiện CORS-safelisted), dù đặc tả định nghĩa bằng tập điều kiện cụ thể.

Một `GET` thông thường, không kèm header tự đặt ngoài danh sách an toàn, thường **không có preflight**. `HEAD` và `POST` cũng có thể không cần preflight nếu đáp ứng các điều kiện, chẳng hạn `POST` dùng `Content-Type: application/x-www-form-urlencoded`, `multipart/form-data` hoặc `text/plain` và không có header ngoài danh sách an toàn. `POST` dùng JSON (`Content-Type: application/json`), request có `Authorization`, hoặc dùng `PUT`, `PATCH`, `DELETE` thường **cần preflight**.

Ví dụ, trang web gửi:

```javascript
fetch("https://api.example.test/v1/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer <access-token>"
  },
  body: JSON.stringify({ productId: 1, quantity: 2 })
});
```

Trước khi gửi `POST` thật, trình duyệt có thể gửi:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

Server trả một phản hồi preflight chấp thuận:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin
```

Khi kiểm tra preflight thành công, trình duyệt mới gửi `POST` thực tế. **Phản hồi của `POST` vẫn phải có `Access-Control-Allow-Origin` hợp lệ**; thành công ở bước `OPTIONS` không tự động cấp quyền đọc mọi phản hồi sau đó.

```mermaid
sequenceDiagram
    participant JS as JavaScript (app.example.test)
    participant B as Trình duyệt
    participant API as API (api.example.test)
    JS->>B: fetch POST JSON + Authorization
    B->>API: OPTIONS + Origin + Access-Control-Request-*
    API-->>B: 204 + Access-Control-Allow-*
    alt Preflight được chấp thuận
        B->>API: POST + Origin + JSON
        API-->>B: HTTP response + CORS headers
        B-->>JS: Response nếu CORS của response hợp lệ
    else Preflight không được chấp thuận
        B-->>JS: Lỗi CORS (không gửi POST thực tế)
    end
```

Nếu server trả `404`, `403`, chuyển hướng không được hỗ trợ trong ngữ cảnh cụ thể, hoặc thiếu các header cần thiết khi xử lý `OPTIONS`, trình duyệt sẽ không gửi request thực tế theo luồng preflight thất bại. Đây là nguyên nhân phổ biến của tình huống **`curl -X POST` hoặc Java POST thành công, nhưng browser POST thất bại**: hai HTTP client kia không tự động thực hiện và đánh giá bước preflight như trình duyệt.

`Access-Control-Max-Age` cho trình duyệt cache kết quả preflight trong một khoảng thời gian, tùy giới hạn của trình duyệt. Vì thế không thấy `OPTIONS` ở mọi lần gọi không chứng minh preflight chưa từng xảy ra.

## 5. Dùng curl để kiểm tra CORS đúng cách

Lệnh `curl` mặc định không cần gửi `Origin` và không thực thi quyết định chặn đọc của trình duyệt. Ta có thể **chủ động gửi `Origin` để kiểm tra server trả header gì**, nhưng `curl` vẫn hiển thị phản hồi dù cấu hình CORS sai.

Kiểm tra phản hồi của yêu cầu thực tế:

```bash
curl -i 'https://api.example.test/v1/products' \
  -H 'Origin: https://app.example.test'
```

Mô phỏng **nội dung HTTP của preflight** (không mô phỏng việc browser tự chặn):

```bash
curl -i -X OPTIONS 'https://api.example.test/v1/orders' \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

Khi đọc kết quả, đối chiếu:

| Header phản hồi | Vai trò |
|---|---|
| `Access-Control-Allow-Origin` | Cho phép origin cụ thể, hoặc `*` khi điều kiện áp dụng cho phép |
| `Access-Control-Allow-Methods` | Các method được cho phép trong **kiểm tra preflight** |
| `Access-Control-Allow-Headers` | Các request header được cho phép trong **kiểm tra preflight** |
| `Access-Control-Allow-Credentials` | Cho phép browser cung cấp phản hồi cho request dùng chế độ credentials `include` khi các điều kiện CORS khác đáp ứng |
| `Access-Control-Max-Age` | Gợi ý thời hạn cache kết quả preflight |
| `Access-Control-Expose-Headers` | Cho phép JavaScript đọc thêm các **response header** không thuộc danh sách CORS-safelisted |
| `Vary: Origin` | Giữ đúng biến thể phản hồi theo origin qua HTTP cache |

Đừng nhầm `Access-Control-Allow-Headers` với `Access-Control-Expose-Headers`: cái đầu quyết định **request header nào có thể được gửi** sau preflight; cái sau quyết định **response header nào JavaScript có thể đọc**. Ví dụ, muốn JavaScript đọc header phản hồi `X-Request-Id`, server có thể thêm `Access-Control-Expose-Headers: X-Request-Id`.

Kết quả `curl` là bằng chứng về **phản hồi HTTP của server** cho một bộ request header cụ thể, chưa phải bằng chứng cuối cùng rằng trình duyệt sẽ chấp thuận request. Muốn xác nhận từ đầu đến cuối, vẫn cần chạy `fetch()` trong một trang web có origin đúng và xem DevTools.

## 6. Credentials: cookie và Authorization tạo thêm điều kiện

Trường hợp cần gửi cookie hoặc thông tin xác thực do trình duyệt quản lý, frontend có thể dùng:

```javascript
fetch("https://api.example.test/v1/account", {
  credentials: "include"
});
```

Với một cross-origin request ở chế độ `credentials: "include"`, để JavaScript đọc phản hồi, server cần gửi **origin cụ thể** và cho phép credentials:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Không thể dùng cặp sau để cấp quyền cho request ở chế độ `include`:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Wildcard `*` không hợp lệ trong trường hợp này. Nếu server có nhiều origin hợp lệ, nó nên kiểm tra origin trong **danh sách cho phép**, trả lại **đúng một origin phù hợp** và thêm `Vary: Origin`; tuyệt đối không phản chiếu vô điều kiện mọi giá trị `Origin` được gửi tới.

Ngoài CORS, cookie còn tuân theo quy định cookie và chính sách quyền riêng tư của trình duyệt. `credentials: "include"` không bảo đảm cookie sẽ được gửi: còn phụ thuộc domain, path, `Secure`, `SameSite` và chính sách cookie bên thứ ba. Hai khái niệm **cross-origin** và **cross-site** cũng khác nhau; khác cổng đã là cross-origin, nhưng chưa chắc là cross-site.

Header `Authorization` do JavaScript gắn vào request thường khiến trình duyệt thực hiện preflight; server phải cho phép `authorization` trong `Access-Control-Allow-Headers` nếu muốn chấp thuận request đó. Header `Access-Control-Allow-Credentials` không phải là sự thay thế cho xác thực hoặc phân quyền ở server.

## 7. Bảng chẩn đoán nhanh: cùng API, ba loại client

| Tình huống | `curl`/Java HTTP client | `fetch()` trên origin khác |
|---|---|---|
| `GET` trả `200` nhưng thiếu `Access-Control-Allow-Origin` | Đọc được `200` và body | Request thường đã được gửi, nhưng JavaScript không đọc được body |
| `GET` trả `401` nhưng thiếu CORS header | Thấy rõ `401` | Có thể chỉ thấy lỗi CORS, không lấy được status `401` |
| `POST` JSON, preflight `OPTIONS` bị từ chối | Gửi `POST` trực tiếp nếu tự lập trình như vậy | Không gửi `POST` thực tế sau preflight thất bại |
| CORS hợp lệ, API trả `403` | Thấy `403` | Đọc được `Response.status === 403`; vẫn không được cấp quyền truy cập |
| CORS hợp lệ, API trả `200` | Đọc phản hồi | Đọc phản hồi, nếu không vướng kiểm tra khác |

Một số cách xử lý sai thường gặp:

- **Đặt `Access-Control-Allow-Origin` vào request từ frontend:** đây là **response header do server trả**; frontend tự thêm không cấp quyền cho nó và thường còn tạo preflight ngoài ý muốn.
- **Dùng `fetch(..., { mode: "no-cors" })` để “sửa” lỗi:** cách này tạo phản hồi **opaque** trong các trường hợp áp dụng, khiến JavaScript không đọc được status, header hoặc body cần dùng. Nó không giải quyết nhu cầu gọi API để lấy JSON.
- **Tắt bảo mật trình duyệt hoặc cài extension để bỏ CORS:** che giấu sai cấu hình và không giải quyết lỗi trong môi trường người dùng thực.
- **Thấy API chạy bằng `curl` là kết luận server đã cấu hình CORS đúng:** `curl` không đánh giá chính sách này; phải kiểm tra request `Origin`, preflight và header trên phản hồi thực tế.

## 8. Quy trình điều tra lỗi CORS trên dự án thực tế

1. **Xác định hai origin.** Ghi lại chính xác scheme, hostname, port của trang và API. Ví dụ `http://localhost:5173` gọi `http://localhost:8080` là cross-origin dù cùng máy.
2. **Mở DevTools → Network và Console.** Xem request nào bị lỗi, URL có redirect không, status mạng/HTTP nào hiển thị, có `OPTIONS` trước request chính hay không.
3. **Kiểm tra `Origin` ở request và `Access-Control-Allow-Origin` ở response.** Header phải phù hợp. Với credentials `include`, kiểm tra thêm `Access-Control-Allow-Credentials: true` và bảo đảm không trả `*`.
4. **Nếu có preflight, kiểm tra riêng `OPTIONS`.** Đối chiếu `Access-Control-Request-Method` và `Access-Control-Request-Headers` với `Access-Control-Allow-Methods` và `Access-Control-Allow-Headers`. Middleware xác thực, gateway, reverse proxy hoặc route xử lý OPTIONS có thể gây lỗi trước khi request thật được gửi.
5. **Kiểm tra cả phản hồi của request thật và các nhánh lỗi.** CORS header có thể đúng ở `200` nhưng thiếu ở `401`, `403`, `500` hoặc response do proxy tạo. Cấu hình CORS cần áp dụng nhất quán cho những phản hồi mà frontend phải xử lý.
6. **Đối chiếu bằng `curl` với bộ header phù hợp.** Kiểm tra header và status HTTP. Nếu cần, thử cả OPTIONS và method thực tế để khoanh vùng tầng server; sau đó xác nhận lại bằng browser.
7. **Phân biệt CORS với lỗi khác.** DNS, TLS, mất kết nối, mixed content (trang HTTPS gọi tài nguyên HTTP bị chặn), Content Security Policy, redirect hoặc cookie bị chặn đều có thể khiến `fetch()` không thành công. Đọc thông báo Console và Network để xác định nguyên nhân thay vì gắn nhãn CORS cho mọi `TypeError: Failed to fetch`.

Ở phía server, nguyên tắc cấu hình là: nhận diện origin tin cậy, xử lý preflight khi cần, cấp đúng CORS header cho response thực tế và không mở rộng quyền tùy tiện. Một phép kiểm tra origin ở mức ý tưởng:

```text
allowedOrigins = {"https://app.example.test", "https://admin.example.test"}

if request.Origin thuộc allowedOrigins:
    response.Access-Control-Allow-Origin = request.Origin
    response.Vary = "Origin"

if request là CORS preflight:
    kiểm tra method và request headers được đề nghị
    nếu được phép: trả Access-Control-Allow-Methods/Headers phù hợp
```

Đây là logic minh họa, không phải một đoạn mã cấu hình framework hoàn chỉnh. Trong ứng dụng Java/Spring hay hệ thống qua API gateway, cần đặt cấu hình ở tầng thực sự xử lý request và bảo đảm các filter bảo mật không chặn nhầm preflight hợp lệ.

## 9. CORS không phải tường lửa hay cơ chế phân quyền

Một chương trình Java hay lệnh `curl` có thể tự thêm:

```bash
curl -i 'https://api.example.test/v1/products' \
  -H 'Origin: https://app.example.test'
```

Giá trị `Origin` trong lệnh trên **không chứng minh** client thật sự chạy từ trang web ấy. Do đó không nên dùng CORS hoặc header `Origin` như bằng chứng danh tính để cấp dữ liệu nhạy cảm cho mọi người gọi API. Phía server vẫn cần xác thực và phân quyền độc lập.

CORS cũng **không tự ngăn CSRF** (Cross-Site Request Forgery). Một số request khác origin, ví dụ gửi form, có thể được gửi tới server dù JavaScript ở trang tấn công không được đọc phản hồi. Với thao tác làm thay đổi trạng thái, server vẫn cần biện pháp chống CSRF phù hợp như CSRF token, cookie `SameSite` thích hợp và kiểm tra nguồn gửi theo thiết kế ứng dụng.

Nếu backend thực sự muốn hạn chế cả `curl`, Java client và mọi client khác, phải dùng cơ chế kiểm soát **tại server hoặc hạ tầng**, không thể dựa vào CORS. CORS giải quyết câu hỏi **“Trình duyệt có cho JavaScript ở origin A đọc phản hồi từ origin B không?”**, còn xác thực/phân quyền giải quyết câu hỏi **“Người gọi có được truy cập dữ liệu hoặc thực hiện hành động này không?”**.

## 10. Tự kiểm tra hiểu biết

**Tình huống A.** Một `GET` cross-origin trả `200 OK` và JSON, không có `Access-Control-Allow-Origin`; DevTools cho thấy request đã đến server. `curl` đọc được JSON. Vì sao `fetch()` thất bại?

**Đáp án:** Request GET có thể được gửi và server trả `200`, nhưng bước kiểm tra CORS trên **phản hồi** thất bại nên JavaScript không được đọc kết quả.

**Tình huống B.** Frontend `POST` JSON kèm `Authorization`; server xử lý POST tốt nhưng trả `404` cho `OPTIONS`. Vì sao không thấy POST trong log server khi gọi từ browser?

**Đáp án:** Trình duyệt cần preflight. OPTIONS không được chấp thuận, nên trình duyệt không gửi POST thật. Java/curl có thể gửi trực tiếp POST và không bị kiểm tra preflight này.

**Tình huống C.** API trả `Access-Control-Allow-Origin: *` và `Access-Control-Allow-Credentials: true`. Trang gọi bằng `fetch(url, { credentials: "include" })`. Có đọc được kết quả không?

**Đáp án:** Không theo CORS. Với credentials mode `include`, `Access-Control-Allow-Origin` phải là origin được phép cụ thể, không thể là `*`; server còn phải trả `Access-Control-Allow-Credentials: true` và trình duyệt vẫn áp dụng các chính sách cookie liên quan.

**Tình huống D.** API đã sửa CORS đúng, nhưng người dùng không có quyền nên server trả `403` với CORS header hợp lệ. Frontend sẽ nhận gì?

**Đáp án:** `fetch()` nhận được đối tượng `Response` với `status = 403`; ứng dụng phải xử lý lỗi HTTP. CORS hợp lệ chỉ cho phép đọc thông tin phản hồi, không biến `403` thành `200`.

**Ghi nhớ:** Khi `curl`/Java thành công nhưng browser báo CORS, hãy kiểm tra **origin → có/không preflight → header CORS của phản hồi thực tế → credentials → quy tắc xác thực**. Phân biệt rõ HTTP được xử lý thế nào với việc trình duyệt có cho JavaScript đọc phản hồi hay không.
