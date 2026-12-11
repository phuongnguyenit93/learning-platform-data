# Redirect 301, 302, 303, 307, 308 và ảnh hưởng đến method, body

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client đáng tin cậy cần phân biệt **phản hồi HTTP** với **lỗi mạng**, đồng thời xử lý đúng địa chỉ, method và request body khi server yêu cầu chuyển hướng. Một redirect tưởng như đơn giản có thể làm thay đổi `POST` thành `GET`, khiến body biến mất, gửi dữ liệu nhạy cảm sang host khác, làm tăng latency hoặc gây thao tác trùng khi request được gửi lại.

Bài này thuộc chương **Phản hồi và lỗi** và tập trung vào năm trạng thái chuyển hướng quan trọng: **301, 302, 303, 307 và 308**. Các ví dụ sử dụng Java 17+, **JDK HttpClient**, **Spring RestClient** và **Spring WebClient**. Địa chỉ `api.partner.example` chỉ mang tính minh họa.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Nhận biết redirect từ status 3xx và header `Location`, phân biệt nó với lỗi HTTP 4xx/5xx và lỗi transport.
2. Giải thích sự khác nhau giữa 301, 302, 303, 307 và 308 về tính lâu dài, method và body.
3. Dự đoán chính xác rủi ro khi `POST` bị đổi thành `GET` hoặc khi body phải gửi lại sau redirect.
4. Thiết lập chính sách follow redirect ở JDK HttpClient và transport được dùng bởi Spring RestClient/WebClient.
5. Kiểm tra redirect target, scheme, authority, credential, timeout và giới hạn số hop để tránh gửi dữ liệu sai chỗ.
6. Tạo kiểm thử HTTP thực đo method, raw body và header **ở endpoint đích**, thay vì chỉ kiểm tra status cuối cùng.

## 2. Redirect là gì trong vòng đời một lời gọi?

Khi client gọi một URL, server có thể trả response dạng:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/orders
Content-Length: 0
~~~

Status `307` mang ý nghĩa chuyển hướng; `Location` cung cấp URI đích. Nếu client có chính sách follow redirect, nó thực hiện **một HTTP request mới** tới URI đã giải quyết (resolve). Điều này tạo thêm một chặng trong vòng đời thao tác:

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng
    participant C as HTTP client
    participant S as Server cũ
    participant T as Server đích
    A->>C: POST /v1/orders + body
    C->>S: POST /v1/orders + body
    S-->>C: 307 + Location: /v2/orders
    Note over C: Kiểm tra policy và URI đích
    C->>T: POST /v2/orders + body
    T-->>C: 201 Created
    C-->>A: Response cuối + lịch sử redirect (nếu API hỗ trợ)
~~~

**Response 3xx không phải ngoại lệ mạng.** Nếu tắt tự động follow, client có thể nhận 3xx như một response bình thường. Nếu bật follow, ứng dụng thường chỉ nhìn thấy response cuối của chuỗi, nên phải có telemetry hoặc API phù hợp để kiểm tra những chặng trung gian.

Cần phân biệt:

- **Redirect:** server trả status quy định chuyển hướng cùng `Location`; client cân nhắc tạo request mới.
- **Retry:** client gửi lại sau lỗi hoặc phản hồi tạm thời theo chính sách phục hồi; không cần có `Location`.
- **201 Created + Location:** header `Location` thường chỉ tài nguyên mới tạo, **không phải** yêu cầu tự động redirect.
- **304 Not Modified:** thuộc nhóm 3xx nhưng dùng cho cache validation, **không** mang nghĩa điều hướng giống 301/302/303/307/308.

Hai request của một chuỗi redirect có thể khác **URI**, **method**, **body**, **headers**, **origin**, **giao thức** và **kết nối mạng**. Chính sự khác biệt này quyết định thành công hoặc sự cố.

## 3. Ma trận 301, 302, 303, 307 và 308

| Status | Tên và ý nghĩa chính | Vĩnh viễn / tạm thời | Khi request ban đầu là POST | Quy tắc đối với body khi follow |
| --- | --- | --- | --- | --- |
| **301** | `Moved Permanently`: tài nguyên có URI thường trú mới | Vĩnh viễn | User agent **có thể** đổi POST thành GET vì lý do tương thích lịch sử | Nếu đổi sang GET thì bỏ body POST; nếu giữ POST thì xử lý body theo request mới |
| **302** | `Found`: tài nguyên tạm thời được tìm thấy ở URI khác | Tạm thời | User agent **có thể** đổi POST thành GET vì hành vi lịch sử | Như 301; không giả định body POST luôn được giữ |
| **303** | `See Other`: xem kết quả/tài nguyên khác bằng yêu cầu truy xuất | Không đồng nghĩa di chuyển vĩnh viễn | Thông thường follow bằng **GET** (với HEAD, có thể dùng HEAD) | Bỏ body của method trước khi truy xuất URI mới |
| **307** | `Temporary Redirect`: tạm thời dùng URI khác | Tạm thời | **Phải giữ** POST | **Giữ method và semantics của request body** khi follow |
| **308** | `Permanent Redirect`: địa chỉ thường trú mới, giữ request semantics | Vĩnh viễn | **Phải giữ** POST | **Giữ method và semantics của request body** khi follow |

Bảng thể hiện **ngữ nghĩa HTTP** của các status. Khi một client cụ thể có thể rewrite 301/302, hãy kiểm chứng implementation đó bằng test. “Có thể” trong 301/302 khác hoàn toàn “bắt buộc đổi” và khác “bắt buộc giữ” ở 307/308.

### 3.1. Tính vĩnh viễn không quyết định method

Tính vĩnh viễn và việc bảo toàn method là **hai trục khác nhau**:

| | Có thể chuyển POST → GET | Phải giữ method/body |
| --- | --- | --- |
| **Vĩnh viễn** | 301 | 308 |
| **Tạm thời** | 302 | 307 |

`303` có mục đích khác: hướng client tới một tài nguyên để **truy xuất kết quả** (thường GET), hay dùng trong mô hình *Post/Redirect/Get*.

Phản hồi 301/308 có khả năng được lưu hoặc tái sử dụng bởi cache theo quy tắc HTTP tương ứng. Tuy nhiên, **không có nghĩa mọi client đều lưu redirect mãi mãi**. Cache policy, `Cache-Control`, loại request và cấu hình của proxy/client quyết định khả năng lưu và hạn sử dụng. Redirect vĩnh viễn sai đích có thể khó sửa với những client đã lưu kết quả.

### 3.2. Với GET và HEAD thì sao?

Nếu yêu cầu ban đầu là `GET` không có body, cả năm status thường dẫn đến một request `GET` mới. Với `HEAD`, client thường truy xuất bằng `HEAD` và không gửi body. Điểm khác biệt quan trọng nhất xuất hiện với **POST, PUT, PATCH, DELETE** hoặc request có body.

Riêng 301/302: ngoại lệ tương thích được tiêu chuẩn cho phép là **POST có thể chuyển thành GET**; đừng tự suy rộng rằng một client được phép biến mọi method thành GET. Với 307/308, client **không được đổi method** khi tự động follow.

## 4. Đường đi của POST: minh họa từng status

Giả sử ứng dụng gửi:

~~~http
POST /v1/payments HTTP/1.1
Host: api.partner.example
Content-Type: application/json
Idempotency-Key: pay-123

{"orderId":"A-42","amount":250000}
~~~

### 4.1. 301/302: POST có thể trở thành GET

Server trả:

~~~http
HTTP/1.1 302 Found
Location: /v2/payments
Content-Length: 0
~~~

Một HTTP client cho phép rewrite theo hành vi lịch sử có thể gửi tiếp:

~~~http
GET /v2/payments HTTP/1.1
Host: api.partner.example
~~~

Body JSON **không còn** vì request mới là GET. Client nên loại bỏ các header chỉ liên quan body cũ như `Content-Length` và `Content-Type` nếu không còn body; việc chuyển header nào phải phù hợp implementation và chính sách an toàn.

Một HTTP client khác hoặc cấu hình khác có thể giữ POST trong trường hợp 301/302. Vì vậy API đích **không nên phụ thuộc** vào một giả định mơ hồ về 301/302 với thao tác ghi dữ liệu.

Nếu server muốn client **giữ POST và body**, 301/302 không phải lựa chọn rõ ràng; cần **307/308** theo tính tạm thời/vĩnh viễn mong muốn.

### 4.2. 303: truy xuất kết quả sau POST

Một server tiếp nhận POST có thể muốn client truy xuất trạng thái hoặc tài nguyên được tạo:

~~~http
HTTP/1.1 303 See Other
Location: /v1/payment-results/pay-123
Content-Length: 0
~~~

Request tiếp theo thường là:

~~~http
GET /v1/payment-results/pay-123 HTTP/1.1
Host: api.partner.example
Accept: application/json
~~~

Đây là mô hình **Post/Redirect/Get (PRG)**: POST là thao tác tạo/thay đổi, còn GET được dùng để xem kết quả. Redirect 303 **không chỉ là đổi địa chỉ**: nó chủ động hướng sang một yêu cầu truy xuất và **không phát lại body POST**.

Không được hiểu rằng response 303 xác nhận giao dịch đã thành công về mặt nghiệp vụ. Thành công hoặc thất bại phải được xác định từ trạng thái/tài nguyên kết quả và hợp đồng API.

### 4.3. 307/308: phải giữ method và body

Nếu server trả:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/payments
Content-Length: 0
~~~

Client tự động follow đúng ngữ nghĩa sẽ gửi lại **POST** cùng nội dung yêu cầu:

~~~http
POST /v2/payments HTTP/1.1
Host: api.partner.example
Content-Type: application/json
Idempotency-Key: pay-123

{"orderId":"A-42","amount":250000}
~~~

Status **308** có cùng yêu cầu bảo toàn method/body, nhưng chỉ địa chỉ mới mang ý nghĩa lâu dài. Header auth/cookie có thể được loại bỏ hoặc tái tạo theo origin và policy; “giữ body” **không có nghĩa sao chép mù quáng mọi header nhạy cảm**.

Cũng cần nhớ **307/308 không khiến request trở nên idempotent**. Nếu server cũ đã thực hiện side effect rồi mới trả redirect, hoặc request tới server mới bị ngắt sau khi được xử lý, việc phát lại POST vẫn có thể gây tác dụng phụ. Server và client phải thống nhất thời điểm xử lý, idempotency key và khả năng kiểm tra kết quả.

## 5. Body có thể gửi lại hay chỉ đọc một lần?

Muốn follow 307/308, client phải có cách tạo body tương đương cho request mới. Các nguồn body khác nhau có tính chất khác nhau:

| Nguồn body | Khả năng replay | Điều cần kiểm tra |
| --- | --- | --- |
| `byte[]` đã serialize | Thường có thể dùng lại bytes | Kích thước RAM, checksum, không thay dữ liệu giữa các hop |
| `String` / DTO có converter | Có thể serialize lần nữa | Serialization có deterministic không; metadata/nonce có thay đổi không |
| File trên đĩa | Có thể mở lại từ đầu nếu file còn ổn định | File không bị thay đổi/xóa; quyền đọc; giới hạn upload |
| `InputStream` chỉ sử dụng một lần | Có thể **không replay được** | Có factory mở stream mới không, hay phải từ chối follow |
| Publisher streaming/reactive | Tùy publisher có khả năng subscribe lại | Có nguồn một lần, side effects, backpressure hoặc buffering không |

Đặc biệt nguy hiểm là chuyển tiếp redirect khi **đã gửi một phần body** rồi gặp lỗi: không thể khẳng định server chưa nhận/ghi dữ liệu. Retry/follow có thể phát sinh request mới với side effect.

Trong JDK HttpClient, các `BodyPublisher` như `ofByteArray(...)` thuận tiện cho payload nhỏ đã ổn định. `BodyPublishers.ofInputStream(Supplier<InputStream>)` có cơ chế gọi supplier để cung cấp stream khi cần phát body; với body cần gửi lại, supplier phải tạo **stream mới độc lập**, không trả một stream đã tiêu thụ. Kiểm tra cách transport thực thi khi gặp 307/308 bằng test tại endpoint đích.

Không nên buffering mọi upload lớn vào RAM chỉ để đáp ứng redirect. Với API ghi dữ liệu nhạy cảm, thường nên xử lý trước canonical URL, hoặc yêu cầu caller follow có kiểm soát với nguồn body replayable.

## 6. Location và cách xác định đích redirect

Header `Location` thường là một URI tham chiếu có thể **tuyệt đối** hoặc **tương đối**. Ví dụ:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.partner.example/v2/orders
~~~

hoặc:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: ../v2/orders
~~~

URI tương đối phải được resolve **theo request URI đã nhận redirect**, không nối chuỗi tùy tiện với base URL ban đầu.

Ví dụ Java:

~~~java
import java.net.URI;

URI current = URI.create(
        "https://api.partner.example/v1/orders/42");

URI location = URI.create("../../v2/orders/42");
URI target = current.resolve(location).normalize();

System.out.println(target);
// https://api.partner.example/v2/orders/42
~~~

`URI.normalize()` có thể loại bỏ `.` và `..` trong đường dẫn theo quy tắc URI, nhưng **không thay thế kiểm tra bảo mật**. Không tự chuẩn hóa lại URL đã ký/HMAC nếu hợp đồng yêu cầu giữ nguyên biểu diễn cụ thể. Nếu `Location` rỗng, không parse được hoặc không có, client không thể follow theo cách bình thường; ứng dụng cần giữ response 3xx hoặc báo lỗi redirect có cấu trúc.

Phải phân biệt **redirect tới URL mới** và **request đến URL được cho phép**. Một `Location` có thể đi tới scheme không mong muốn, host khác, port khác hoặc một đường dẫn không được hệ thống cấp phép.

## 7. JDK HttpClient: tắt, bật và kiểm tra redirect

`java.net.http.HttpClient` cho phép đặt `followRedirects` theo ba chế độ:

| Policy | Ý nghĩa |
| --- | --- |
| `HttpClient.Redirect.NEVER` | Không tự follow redirect |
| `HttpClient.Redirect.NORMAL` | Follow theo chính sách client, nhưng không chuyển từ HTTPS xuống HTTP |
| `HttpClient.Redirect.ALWAYS` | Cho phép follow rộng hơn, bao gồm trường hợp HTTPS → HTTP; phải tự đánh giá an toàn |

JDK HttpClient mặc định là **NEVER** nếu không cấu hình follow redirects. Khi có yêu cầu cần chặn downgrade, `NORMAL` là lựa chọn có chính sách chặt hơn `ALWAYS`, nhưng cả hai đều **không tự thực hiện** đầy đủ allowlist host, credential scoping và kiểm tra nghiệp vụ của ứng dụng.

### 7.1. Không follow: đọc response 3xx đầu tiên

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

String payload = "{\"orderId\":\"A-42\",\"amount\":250000}";

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.partner.example/v1/payments"))
        .timeout(Duration.ofSeconds(5))
        .header("Content-Type", "application/json")
        .POST(HttpRequest.BodyPublishers.ofString(
                payload, StandardCharsets.UTF_8))
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

System.out.println("Status: " + response.statusCode());
System.out.println("Location: " +
        response.headers().firstValue("Location").orElse("<absent>"));
System.out.println("URI đã gọi: " + response.uri());
~~~

Nếu server trả 307, ứng dụng nhận response 307 và `Location`, vì đã tắt follow. Cách này đặc biệt thích hợp khi POST chứa token, tài liệu hoặc thao tác tài chính, nơi ứng dụng cần kiểm tra đích chuyển hướng trước khi phát lại body.

### 7.2. Bật tự động follow, đọc response cuối

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NORMAL)
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

System.out.println("Status cuối: " + response.statusCode());
System.out.println("URI cuối: " + response.uri());

// JDK giữ liên kết response trước để có thể xem lịch sử.
response.previousResponse().ifPresent(previous -> {
    System.out.println("Redirect trước đó: " + previous.statusCode());
    System.out.println("URI trước đó: " + previous.uri());
});
~~~

Chỉ gọi `previousResponse()` một lần mới thấy **một phần tử gần nhất** trong chuỗi; có thể duyệt tiếp `previousResponse()` theo `Optional` để xem toàn bộ các hop. Body của các response trung gian không nên được giả định là sẵn có giống response cuối.

Lưu ý: code ở mục 7.1 và 7.2 là **hai cấu hình minh họa riêng**. Trong ứng dụng thực phải xây `request` theo đúng `client` được sử dụng và tái sử dụng client/pool phù hợp. `response.uri()` là URI ứng với response đã nhận, không nhất thiết là URI request ban đầu khi redirect được follow.

### 7.3. Policy không thay thế xử lý method/body

Thư viện có thể xử lý 301/302 với POST khác cách bạn mong đợi; `NORMAL` không phải một cam kết “giữ nguyên POST”. Với thao tác ghi dữ liệu, cần test từng status trong môi trường thực, xác định `GET/POST` và body nhận tại đích, rồi mới quyết định bật follow tự động.

Thậm chí khi follow được phép, giới hạn hop, deadline cho cả chuỗi, credential, redirect cross-origin và khả năng replay body đều là điều kiện riêng. Không coi response 200 cuối là đủ chứng minh thao tác ban đầu được xử lý đúng.

## 8. Spring RestClient và WebClient: chính sách nằm ở backend

**RestClient** là API đồng bộ của Spring; **WebClient** là API reactive. Hành vi tự động follow redirect phụ thuộc **request factory/connector và HTTP engine** bên dưới, không thể suy ra chỉ bằng tên facade.

### 8.1. RestClient với JDK HttpClient

~~~java
import java.net.http.HttpClient;
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkEngine = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.partner.example")
        .requestFactory(new JdkClientHttpRequestFactory(jdkEngine))
        .build();

ResponseEntity<Void> response = restClient.get()
        .uri("/v1/orders/42")
        .retrieve()
        .toBodilessEntity();

System.out.println(response.getStatusCode());
System.out.println(response.getHeaders().getLocation());
~~~

Với `NEVER`, khi server trả 301/302/303/307/308, response 3xx có thể được trả về cho ứng dụng để xử lý. `RestClient.retrieve()` mặc định tạo exception cho **4xx/5xx**, không phải vì bất kỳ status 3xx nào. Nếu có nhu cầu đọc body lỗi/redirect đặc biệt, dùng `exchange(...)` hoặc handler phù hợp.

Đổi sang Apache HttpClient, Jetty hoặc backend khác có thể làm thay đổi redirect policy mặc định, cách giới hạn hop và cách phát lại body. Khi cần bảo đảm hành vi, cấu hình **engine tường minh** và kiểm thử lại các trường hợp của bảng ở mục 3.

### 8.2. WebClient với Reactor Netty

Reactor Netty `HttpClient` hỗ trợ cấu hình `followRedirect`. Cấu hình dưới đây **chủ động tắt** tự động follow:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

reactor.netty.http.client.HttpClient nettyEngine =
        reactor.netty.http.client.HttpClient.create()
                .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.partner.example")
        .clientConnector(new ReactorClientHttpConnector(nettyEngine))
        .build();

Mono<ResponseEntity<Void>> response = webClient.get()
        .uri("/v1/orders/42")
        .exchangeToMono(clientResponse ->
                clientResponse.toBodilessEntity());

// Khi được subscribe, kết quả chứa status/headers của response.
~~~

Để bật theo chính sách Reactor Netty, có thể dùng `followRedirect(true)`, nhưng cần xem xét khả năng redirect đến host khác và dữ liệu xác thực. Backend và phiên bản thư viện quyết định chi tiết hành vi. `WebClient.retrieve()` mặc định đánh dấu **4xx/5xx** là lỗi; 3xx không nhất thiết khiến reactive pipeline lỗi nếu transport không follow, vì thế phải **kiểm tra status** thay vì chỉ mong exception.

Spring WebClient thường trì hoãn I/O cho tới khi `Mono`/`Flux` được subscribe. Khi một chuỗi chuyển hướng có request body dạng publisher, phải kiểm chứng khả năng subscribe/replay lại nguồn dữ liệu; không coi mọi publisher là nguồn có thể chạy lại vô hạn.

## 9. Bảo mật: redirect có thể đổi nơi gửi credential và body

Một redirect có thể chuyển từ:

~~~text
https://api.partner.example/v1/orders
~~~

sang:

~~~text
https://other.example/upload
http://api.partner.example/v2/orders
http://127.0.0.1:8080/admin
~~~

Các đích này **không tương đương** về mức độ tin cậy. Khi có bearer token, cookie, API key, chữ ký request hoặc body nhạy cảm, follow vô điều kiện là rủi ro đáng kể.

### 9.1. Những điểm phải kiểm tra

| Rủi ro | Tình huống | Biện pháp |
| --- | --- | --- |
| **Lộ Authorization** | Redirect đến host khác rồi sao chép token | Chỉ dùng credential cho origin/scopes đã được phép; bỏ header nhạy cảm khi đổi origin và chỉ cấp lại sau khi xác thực đích |
| **HTTPS → HTTP downgrade** | `Location` dùng `http://` | Chặn downgrade với chính sách phù hợp; không gửi token/body nhạy cảm qua HTTP |
| **SSRF** | Redirect đến localhost, private network hoặc metadata endpoint | Kiểm tra allowlist scheme/host/port, giải quyết DNS và chính sách mạng phù hợp cho các kết nối thực tế |
| **Rò rỉ Cookie** | Cross-domain redirect | Tôn trọng domain, path, secure và chính sách cookie; không copy thủ công từ host cũ |
| **Lộ body** | 307/308 chuyển POST upload sang host không tin cậy | Kiểm tra URI đích trước khi phát lại bytes; cân nhắc tắt automatic redirect |
| **Redirect loop / hop chain** | A → B → A, hoặc chuỗi hàng chục URL | Giới hạn hop, deadline toàn thao tác và tổng bytes/body được xử lý |
| **Open redirect** | Upstream chấp nhận `next=...` và trả `Location` tùy ý | Validate target trên cả server và client; không cho caller quyết định tùy ý điểm đến |
| **Mất chữ ký** | HMAC ký URI/path/method, redirect đổi URI hoặc method | Ký lại chính request mới theo hợp đồng, hoặc từ chối redirect; không tái dùng chữ ký cũ mù quáng |

**Same-origin** thông thường yêu cầu cùng scheme, hostname và effective port. Cùng hostname nhưng khác scheme hoặc port **không nhất thiết** cùng origin. Các bước allowlist cũng phải tính tới DNS rebinding, địa chỉ IP private, proxy và hướng kết nối cuối cùng nếu HTTP client có khả năng đi ra mạng không tin cậy.

Không giả định HTTP client sẽ tự động giữ hoặc tự động loại bỏ mọi header nhạy cảm đúng như quy tắc ứng dụng. Một số engine có cơ chế an toàn riêng, song chính sách của hệ thống vẫn cần được kiểm thử bằng test cross-origin.

### 9.2. Khi nào nên tắt follow tự động?

Các trường hợp đáng cân nhắc dùng `NEVER`/`followRedirect(false)`, rồi đánh giá `Location` trước khi gửi tiếp:

- Gửi `POST` chứa dữ liệu thanh toán, tài liệu, thông tin cá nhân hoặc API key.
- Chữ ký HMAC phụ thuộc URI, method, host hoặc body.
- Đối tác có nhiều tenant/region, đích redirect phải tuân thủ allowlist.
- Request body là stream không thể replay hoặc có nguy cơ phát sinh tác dụng phụ.
- Cần log/audit toàn bộ redirect chain, kiểm soát hop và deadline ở mức nghiệp vụ.

Nếu ứng dụng **tự follow**, phải tạo request mới theo ngữ nghĩa từng status, kiểm tra target trước khi gửi, tái thiết lập header phù hợp, kiểm tra khả năng replay và có giới hạn hop rõ ràng. Không chỉ lấy `Location` rồi làm `GET` cho mọi status; cách đó phá vỡ 307/308.

## 10. Timeout, retry và redirect: ngân sách phải tính cả chuỗi

Một lời gọi nghiệp vụ có thể phát sinh:

~~~text
POST A --307--> POST B --308--> POST C --201--> hoàn tất
~~~

Mỗi hop có thể tốn DNS, TCP/TLS handshake, chờ connection pool, upload body, chờ response và đọc body. Nếu timeout cho từng hop là 5 giây nhưng cho phép 5 hop cùng hai lần retry, tổng thời gian thực tế có thể vượt xa deadline nghiệp vụ.

Cách thiết kế đáng tin cậy:

1. Đặt **deadline cho toàn thao tác** và theo dõi thời gian còn lại mỗi khi follow/retry.
2. Cấu hình **connect timeout**, **response/read timeout**, **pool acquire timeout** nếu transport hỗ trợ; hiểu rõ semantics từng thông số.
3. Đặt **maxRedirects** hoặc kiểm tra số hop theo chính sách; việc library tự giới hạn không thay thế yêu cầu của nghiệp vụ.
4. Chặn vòng lặp redirect bằng kiểm soát số hop; có thể phát hiện URI đã thăm nếu tự follow.
5. Phân biệt **redirect** với **retry** để không cộng vô hạn: redirect dẫn tới URI khác, retry phục hồi lỗi theo policy.
6. Chỉ phát lại body nếu nguồn dữ liệu và thao tác hỗ trợ; với thao tác ghi, dùng idempotency key đúng hợp đồng.

Trên hệ thống production, nên đo số redirect trong mỗi lời gọi, tỷ lệ redirect, thời gian từng hop, URI template đích, thay đổi origin và status cuối cùng. Cẩn thận với cardinality của metrics và bí mật trong `Location`: query có thể chứa token hoặc dữ liệu nhạy cảm, không nên ghi nguyên URL vào logs/traces.

## 11. Kiểm thử bằng HTTP server thực: xem method và body tại đích

**Kiểm thử quan trọng nhất** không phải “client nhận 200 ở cuối”, mà là **request nào thực sự đã tới endpoint đích**. Ví dụ với Java 17+ dùng `HttpServer` cục bộ của JDK để trả redirect và ghi nhận request được follow. Đây là bài tập minh họa độc lập, không phụ thuộc thư viện mock HTTP ngoài JDK.

~~~java
import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

public class RedirectProbe {
    static void probe(int status) throws Exception {
        AtomicReference<String> method = new AtomicReference<>();
        AtomicReference<String> body = new AtomicReference<>();

        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/start", exchange -> {
            // Trả redirect. Server chưa xử lý nghiệp vụ.
            exchange.getRequestBody().readAllBytes();
            exchange.getResponseHeaders().set("Location", "/target");
            exchange.sendResponseHeaders(status, -1);
            exchange.close();
        });

        server.createContext("/target", exchange -> {
            method.set(exchange.getRequestMethod());
            body.set(new String(
                    exchange.getRequestBody().readAllBytes(),
                    StandardCharsets.UTF_8));

            byte[] reply = "ok".getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(200, reply.length);
            try (var out = exchange.getResponseBody()) {
                out.write(reply);
            }
        });

        server.start();
        try {
            URI uri = URI.create(
                    "http://127.0.0.1:" + server.getAddress().getPort()
                            + "/start");

            HttpClient client = HttpClient.newBuilder()
                    .followRedirects(HttpClient.Redirect.NORMAL)
                    .build();

            String original = "{\"payment\":\"P-123\"}";

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            original, StandardCharsets.UTF_8))
                    .build();

            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            System.out.printf(
                    "%d -> HTTP %d, method=%s, body=%s%n",
                    status, response.statusCode(),
                    method.get(), body.get());

            if (status == 307 || status == 308) {
                if (!"POST".equals(method.get())
                        || !original.equals(body.get())) {
                    throw new AssertionError(
                            "307/308 phải giữ POST và body");
                }
            }

            if (status == 303) {
                if (!"GET".equals(method.get())
                        || !"".equals(body.get())) {
                    throw new AssertionError(
                            "303 phải chuyển sang GET không có body");
                }
            }

            // Với 301/302: quan sát implementation thực tế của JDK.
            // Không viết quy tắc cố định nếu client/transport khác nhau.
        } finally {
            server.stop(0);
        }
    }

    public static void main(String[] args) throws Exception {
        for (int code : new int[] {301, 302, 303, 307, 308}) {
            probe(code);
        }
    }
}
~~~

Đoạn mã dùng module `jdk.httpserver` có sẵn trong JDK phù hợp; nếu môi trường build theo Java module system, thêm yêu cầu module tương ứng (`requires jdk.httpserver;`) khi cần. Chạy ở môi trường có quyền mở local loopback socket. Server ghi nhận method/body sau redirect để xác nhận hành vi, còn `301/302` được ghi log để người học quan sát thay vì giả định trên mọi thư viện.

### 11.1. Các kịch bản bắt buộc

| Thử nghiệm | Yêu cầu ban đầu | Response redirect | Kỳ vọng kiểm tra tại đích |
| --- | --- | --- | --- |
| 301 với GET | GET không có body | 301 tới URL mới | GET tại đích; URI đã đổi |
| 302 với POST | POST JSON | 302 | Xác nhận method/body **thực tế**; có thể POST→GET |
| 303 với POST | POST JSON | 303 | GET (thông thường) và bỏ body POST |
| 307 với POST | POST JSON | 307 | POST, nội dung JSON tương đương |
| 308 với PUT | PUT JSON | 308 | PUT và body được giữ |
| Redirect tương đối | GET `/a/b` | `Location: ../c` | URI được resolve đúng theo URI hiện tại |
| Thiếu Location | GET | 302 không có `Location` | Không follow tùy tiện; response/lỗi rõ ràng |
| Vòng lặp | GET /a | /a→/b→/a | Không treo; kết thúc theo giới hạn hop |
| Cross-origin | POST có token | 307 tới host khác | Token/body chỉ tới đích đã được cho phép |
| Downgrade | HTTPS có bearer token | 302 tới HTTP | Chính sách an toàn chặn hoặc kiểm soát downgrade |
| Body chỉ đọc một lần | POST stream | 307 | Fail có kiểm soát hoặc dùng nguồn replayable |
| Redirect và retry kết hợp | POST + 307 + timeout | Mạng mất sau upload | Không phát sinh giao dịch trùng |
| Chuỗi nhiều hop | A→B→C→D | nhiều 3xx | Deadline tổng và metrics từng hop được ghi nhận |

Khi kiểm thử Spring RestClient/WebClient, dùng một server hỗ trợ bắt raw request để so sánh hành vi backend thật (JDK, Apache, Reactor Netty...). Mock riêng facade không kiểm chứng được follow policy, method/body trên wire hay credential scoping.

### 11.2. Quan sát response cuối và các chặng

Một phép kiểm thử đầy đủ nên lưu ít nhất:

- Method, URI, status của **từng hop**.
- `Location` (nên xóa hoặc che query nhạy cảm khi log).
- Raw body bytes hoặc hash so sánh khi cần bảo toàn payload; với JSON có thể parse để đối chiếu semantics.
- Các header được truyền hoặc loại bỏ: `Authorization`, `Cookie`, `Content-Type`, `Content-Length`, `Idempotency-Key`.
- Số hop, thời gian từng hop, HTTP protocol thực tế và trạng thái timeout.
- Số request thực sự đến server, đặc biệt khi có các thao tác có side effect.

Với response `301/302/303` đã được tự động follow, **response cuối 200 không có nghĩa POST ban đầu đã được xử lý**. Có thể chỉ một GET tới đích thành công; kiểm tra method và side effects mới cho biết điều gì đã xảy ra.

## 12. Những hiểu lầm thường gặp

**“Mọi redirect đều tự động gửi lại request nguyên vẹn.”** Sai: 301/302 có thể rewrite POST, 303 dùng request truy xuất, còn 307/308 yêu cầu giữ method/body.

**“301 và 308 giống hệt nhau vì đều permanent.”** Sai: 301 cho phép ngoại lệ POST→GET, trong khi 308 giữ method/body.

**“307 chỉ là status code khác của 302.”** Sai: 307 được định nghĩa để tránh việc client chuyển POST sang GET.

**“Redirect 303 là lỗi vì request gốc không được lặp lại.”** Không đúng: 303 thường chủ ý chuyển từ thao tác POST sang GET để truy xuất kết quả.

**“Tự follow bằng cách gọi GET theo Location là đủ.”** Sai cho 307/308, đồng thời có thể làm mất body, header và idempotency semantics.

**“Client nhận 200 thì mọi redirect đều an toàn.”** Không đúng: dữ liệu có thể đã chuyển sang host khác hoặc POST có thể đã bị đổi thành GET; cần xác minh chain.

**“Redirect đến cùng hostname luôn an toàn.”** Scheme, port, DNS, quyền truy cập, proxy và endpoint cũng cần được xem xét. HTTP client hoặc gateway có thể làm thay đổi origin trên đường đi.

**“Bật followRedirect là xong chuyện.”** Còn phải kiểm tra giới hạn hop, timeout tổng, credential, khả năng replay body, redirect cross-origin và side effects.

## 13. Bài tập áp dụng

Một dịch vụ tích hợp thanh toán gửi `POST /v1/payments` có body JSON, header `Authorization: Bearer ...` và `Idempotency-Key`. Đối tác đang di chuyển endpoint sang `/v2/payments`.

1. So sánh hậu quả nếu đối tác trả **301, 302, 303, 307 hoặc 308**. Status nào giữ POST/body? Status nào có thể khiến method đổi sang GET? Status nào biểu đạt địa chỉ mới lâu dài?
2. Tạo test server trả lần lượt từng redirect và ghi method, raw body, header tại đích. Chạy thử với JDK HttpClient `NEVER` và `NORMAL`.
3. Lặp lại bằng Spring RestClient với `JdkClientHttpRequestFactory` và WebClient với Reactor Netty. Phân biệt hành vi của API cấp cao và transport.
4. Cho server redirect sang một host khác hoặc từ HTTPS sang HTTP. Kiểm tra rằng credentials không bị gửi tới đích không được phép.
5. Thêm chuỗi 6 redirect, một vòng lặp và một timeout giữa upload để đánh giá giới hạn hop, deadline và idempotency.

**Câu hỏi tự kiểm tra**

**Câu 1.** POST gặp 302, client có bắt buộc giữ POST không?  
**Đáp án:** Không. User agent được phép đổi POST thành GET theo quy tắc tương thích; phải kiểm chứng client/transport thực tế.

**Câu 2.** POST gặp 307, client có được đổi thành GET để tiện xử lý không?  
**Đáp án:** Không. Nếu follow 307, phải giữ method và semantics của body.

**Câu 3.** Sự khác nhau quan trọng giữa 303 và 307 là gì?  
**Đáp án:** 303 hướng sang một request truy xuất kết quả (thường GET) và bỏ body cũ; 307 chuyển URI nhưng giữ method/body.

**Câu 4.** Vì sao không sao chép `Authorization` sang mọi URL trong `Location`?  
**Đáp án:** Redirect có thể đổi host, scheme hoặc port; token dành cho origin cũ có thể bị lộ cho bên không được ủy quyền.

**Câu 5.** Nếu JDK HttpClient ưu tiên `NORMAL`, có chắc body POST được giữ qua 302 không?  
**Đáp án:** Không. `NORMAL` quy định chính sách tự follow, không đảm bảo giữ POST/body qua 301/302; cần kiểm tra method ở endpoint đích.

> **Ghi nhớ:** 301/302 có lịch sử cho phép **POST→GET**; 303 hướng tới **GET/HEAD để truy xuất kết quả**; 307/308 **giữ method và body** khi follow. Một redirect là **request mới**, nên phải kiểm soát đích, credential, khả năng gửi lại body, giới hạn hop và thời gian tổng trước khi coi nó là một phần an toàn của HTTP client.
