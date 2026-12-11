# Từ URI đến DNS, kết nối TCP, TLS và gửi yêu cầu

## 1. Một HTTP request đi qua những bước nào?

Một HTTP client nhận mô tả request ở mức ứng dụng, sau đó biến mô tả đó thành hoạt động truyền thông qua mạng. Để hiểu timeout, lỗi kết nối, chứng chỉ TLS hay hiệu năng, cần biết request đi qua các bước nào và bước nào do thư viện đảm nhiệm.

Với một request HTTPS đi trực tiếp đến máy chủ, luồng tổng quát là:

~~~mermaid
flowchart TD
    A["Ứng dụng tạo request"] --> B["Phân tích và chuẩn hóa URI"]
    B --> C{"Có kết nối phù hợp trong pool?"}
    C -- "Có" --> H["Tái sử dụng kết nối"]
    C -- "Không" --> D["Chọn proxy / đường đi"]
    D --> E["DNS phân giải hostname"]
    E --> F["Thiết lập TCP tới địa chỉ đích"]
    F --> G["TLS handshake và xác minh chứng chỉ"]
    G --> H
    H --> I["Tạo và gửi HTTP request"]
    I --> J["Máy chủ nhận và xử lý request"]
    J --> K["Nhận HTTP response"]
~~~

Các bước này là mô hình dễ hiểu cho kết nối trực tiếp. Trong thực tế, proxy có thể phân giải hostname thay client; một kết nối đã được pool có thể bỏ qua DNS, TCP handshake và TLS handshake; HTTP/2 có thể mang nhiều request trên cùng một kết nối TCP. Vì vậy, không phải mỗi lần gọi API đều tạo một kết nối mới.

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, hiểu vòng đời này giúp ta phân biệt lỗi URI, DNS, TCP, TLS và HTTP; đồng thời cấu hình timeout, quản lý kết nối và quan sát hiệu năng đúng chỗ.

## 2. Bắt đầu từ URI: xác định đích và tài nguyên

URI (Uniform Resource Identifier) xác định tài nguyên mà request hướng tới. Một URI HTTPS thường có dạng:

~~~text
https://api.example.com:8443/v1/orders?state=paid&limit=20#results
\___/   \______________/ \__/\__________/ \___________________/ \_____/
scheme       host         port    path          query             fragment
~~~

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Scheme | Chọn giao thức và chính sách kết nối | `https` |
| Host | Tên máy chủ hoặc địa chỉ IP | `api.example.com` |
| Port | Cổng đích; HTTPS mặc định 443, HTTP mặc định 80 | `8443` |
| Path | Đường dẫn tài nguyên trên server | `/v1/orders` |
| Query | Tham số của tài nguyên hoặc thao tác | `state=paid&limit=20` |
| Fragment | Vị trí trong tài liệu phía client | `results` |

### 2.1. URI không đồng nghĩa với request target

Fragment bắt đầu bằng `#` thường chỉ có ý nghĩa phía client. Nó **không được gửi trong HTTP request target**. Với ví dụ trên, request target HTTP/1.1 thường là:

~~~http
GET /v1/orders?state=paid&limit=20 HTTP/1.1
Host: api.example.com:8443
Accept: application/json
~~~

Phần `#results` không xuất hiện. Máy chủ không nhận fragment qua request HTTP thông thường.

Với HTTP/1.1, request trực tiếp thường dùng origin-form (`/path?query`). Khi gửi qua một số forward proxy HTTP, client có thể dùng absolute-form chứa cả URI. Với HTTP/2, thông tin tương ứng được biểu diễn bằng các pseudo-header như `:method`, `:scheme`, `:authority` và `:path`.

### 2.2. Chọn scheme, host và port chính xác

- `http` và `https` có chính sách bảo mật khác nhau. Không gửi token hoặc dữ liệu nhạy cảm qua HTTP không mã hóa.
- Nếu không ghi port, client dùng cổng mặc định theo scheme, trừ khi thư viện hoặc cấu hình riêng quy định khác.
- Host có thể là tên DNS, IPv4 hoặc IPv6. IPv6 literal trong URI cần đặt trong ngoặc vuông, ví dụ `https://[2001:db8::10]:8443/health`.
- Hostname quốc tế có thể được biểu diễn theo dạng ASCII tương thích DNS (IDNA/Punycode) tùy API và thư viện.
- User-info như `user:password@host` không nên được dùng để nhúng thông tin xác thực vào URL; URL dễ lọt vào log, lịch sử và thông báo lỗi.

Đường dẫn và query có quy tắc mã hóa riêng. Dấu cách, ký tự Unicode và ký tự dành riêng phải được encode đúng ngữ cảnh. Không encode toàn bộ URI như một chuỗi đơn lẻ: làm vậy có thể biến dấu phân cách cấu trúc (`/`, `?`, `&`, `=`) thành dữ liệu và thay đổi ý nghĩa request. Cũng không ghép chuỗi tùy tiện để tạo query; hãy dùng API URI builder hoặc encoder phù hợp.

### 2.3. URI tuyệt đối, URI tương đối và base URI

Client thường nhận một base URI như `https://api.example.com/v1/`, rồi tạo URI cho từng endpoint. Quy tắc resolve dấu `/` có ý nghĩa:

| Base URI | URI tương đối | Kết quả |
| --- | --- | --- |
| `https://api.example.com/v1/` | `orders` | `https://api.example.com/v1/orders` |
| `https://api.example.com/v1/` | `/orders` | `https://api.example.com/orders` |
| `https://api.example.com/v1` | `orders` | `https://api.example.com/orders` |

Một dấu `/` ở đầu có thể thay thế path của base URI. Vì thế, cần thống nhất quy ước base URI có slash cuối hay không và kiểm tra URI cuối cùng trong test.

Ví dụ với JDK:

~~~java
import java.net.URI;

URI base = URI.create("https://api.example.com/v1/");
URI endpoint = base.resolve("orders?state=paid");

System.out.println(endpoint);
// https://api.example.com/v1/orders?state=paid
~~~

Dùng `URI` để phân tích và resolve URI thay vì nối chuỗi thủ công. Khi nhận URI từ cấu hình hoặc dữ liệu bên ngoài, hãy kiểm tra scheme, host, port và đường dẫn được phép. Nếu host có thể do người dùng điều khiển, cần thêm chính sách ngăn ứng dụng gọi vào địa chỉ nội bộ hoặc endpoint không được phép; kiểm tra chuỗi ban đầu đơn thuần không đủ để bảo vệ đường đi mạng.

## 3. Từ hostname đến địa chỉ IP: DNS

TCP cần địa chỉ IP để mở kết nối. Khi URI chứa hostname như `api.example.com`, client hoặc proxy phải phân giải tên đó thành một hay nhiều địa chỉ IP.

Một truy vấn DNS có thể dẫn tới các bản ghi:

- `A`: ánh xạ hostname sang địa chỉ IPv4.
- `AAAA`: ánh xạ hostname sang địa chỉ IPv6.
- `CNAME`: bí danh trỏ tới một hostname khác, cần phân giải tiếp.

DNS resolver có thể hỏi cache của hệ điều hành, resolver trong mạng doanh nghiệp hoặc DNS recursive resolver. Kết quả có TTL (Time To Live), nên có thể được cache trong một khoảng thời gian. Một hostname có thể trả nhiều địa chỉ; IP được chọn còn phụ thuộc thứ tự, khả năng kết nối, chính sách của client và môi trường mạng.

### 3.1. DNS xảy ra ở đâu?

| Cách kết nối | Ai thường phân giải hostname của server? |
| --- | --- |
| Kết nối trực tiếp | Client hoặc resolver của hệ điều hành |
| HTTP qua forward proxy | Tùy proxy và dạng request; proxy có thể phân giải hostname đích |
| HTTPS qua HTTP proxy dùng `CONNECT` | Client kết nối tới proxy; proxy thường phân giải host trong lệnh `CONNECT` |
| Mạng có service discovery / DNS nội bộ | Resolver theo cấu hình môi trường có thể trả IP riêng hoặc địa chỉ của load balancer |

Điểm này quan trọng khi chẩn đoán: máy client phân giải được hostname không có nghĩa proxy cũng phân giải được, và ngược lại. Với proxy, cần kiểm tra cả đường kết nối tới proxy lẫn việc proxy tiếp cận đích.

### 3.2. Nhiều địa chỉ và IPv4/IPv6

DNS có thể trả cả IPv4 và IPv6. Một số client áp dụng chiến lược kết nối song song có độ trễ (thường được gọi là Happy Eyeballs) để tránh chờ quá lâu khi một họ địa chỉ không hoạt động. Không nên giả định mọi thư viện Java, hệ điều hành hay phiên bản runtime dùng cùng một chiến lược.

Kết quả DNS cũng có thể thay đổi theo thời gian hoặc vị trí mạng. Load balancer/CDN có thể trả địa chỉ khác nhau cho các resolver khác nhau. Khi điều tra lỗi, ghi nhận hostname, địa chỉ đã kết nối (nếu quan sát được), resolver và thời điểm sẽ hữu ích hơn việc chỉ ghi “API không truy cập được”.

### 3.3. Phân biệt lỗi DNS với lỗi kết nối

- **DNS thất bại:** không tìm được địa chỉ phù hợp, ví dụ hostname sai hoặc resolver không phản hồi. Java có thể biểu diễn qua `UnknownHostException` hoặc lỗi I/O bao ngoài.
- **DNS thành công nhưng TCP thất bại:** đã có IP nhưng không thể thiết lập kết nối tới IP:port; có thể do server không lắng nghe, firewall, route hoặc proxy.
- **DNS trả IP cũ:** cache hoặc cấu hình DNS chưa cập nhật; một số địa chỉ có thể còn hoạt động, số khác đã ngừng.

Có thể kiểm tra nhanh bằng `nslookup api.example.com` trên Windows hoặc `dig api.example.com` trên hệ thống có công cụ dig. Những lệnh này kiểm tra DNS từ môi trường shell; chúng không chứng minh ứng dụng đang dùng đúng resolver, proxy hay connection pool.

## 4. Thiết lập kết nối TCP

Sau khi có địa chỉ IP và port đích, client cần một kết nối truyền tải. Với HTTP/1.1 và HTTP/2 chạy trên TLS/TCP, bước này thường là TCP three-way handshake.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as Server
    C->>S: SYN
    S-->>C: SYN + ACK
    C->>S: ACK
    Note over C,S: TCP connection đã được thiết lập
~~~

Ba bước SYN, SYN-ACK và ACK đồng bộ trạng thái hai đầu. Sau handshake, TCP cung cấp một luồng byte tin cậy, có thứ tự; nó không bảo toàn ranh giới message của HTTP. HTTP client và server phải tự diễn giải byte thành request/response theo phiên bản giao thức.

### 4.1. Những gì TCP bảo đảm và không bảo đảm

TCP xử lý truyền lại segment mất, sắp xếp dữ liệu đúng thứ tự và điều khiển luồng/tắc nghẽn. Tuy vậy:

- TCP handshake thành công chỉ cho biết kết nối tới đầu bên kia đã được thiết lập.
- Nó chưa chứng minh TLS xác thực thành công.
- Nó chưa chứng minh HTTP request đã được gửi hoặc server đã xử lý.
- Nó không bảo đảm ứng dụng server hoàn tất nghiệp vụ.
- Kết nối có thể bị reset hoặc timeout sau khi client đã gửi một phần hay toàn bộ request.

Khi kết nối bị ngắt sau lúc gửi một request tạo dữ liệu, client có thể không biết server đã commit hay chưa. Đây là nguồn gốc của trạng thái kết quả không chắc chắn và lý do cần idempotency/đối soát ở tầng ứng dụng.

### 4.2. Port và connection pool

Client thường mở kết nối từ một cổng nguồn tạm thời (ephemeral port) tới cổng server. Một HTTP client tốt có thể tái sử dụng kết nối đã thiết lập thay vì tạo TCP mới cho từng request.

- Với HTTP/1.1, kết nối persistent cho phép gửi nhiều request tuần tự trên cùng connection khi framing và trạng thái kết nối cho phép.
- Với HTTP/2, nhiều stream có thể chạy đồng thời trên cùng kết nối TCP; một request chậm không nhất thiết chiếm độc quyền cả connection, dù mất gói TCP vẫn có thể ảnh hưởng các stream do TCP truyền theo thứ tự.
- Khi server hoặc proxy đóng kết nối, client cần phát hiện và tạo connection mới khi cần.
- Pool có giới hạn và chính sách idle/lifetime riêng; cấu hình không hợp lý có thể gây cạn connection, nhiều handshake hoặc dùng connection đã bị peer đóng.

Không nên tạo một `HttpClient` mới cho mỗi request nếu ứng dụng có thể tái sử dụng client. Với JDK `HttpClient`, tạo một instance cấu hình phù hợp rồi dùng lại giúp thư viện quản lý kết nối và tài nguyên hiệu quả hơn.

## 5. TLS: bảo vệ kết nối HTTPS

Với HTTPS kết nối trực tiếp, sau TCP handshake, hai đầu thực hiện TLS handshake trước khi trao đổi HTTP application data. TLS cung cấp mã hóa, bảo vệ tính toàn vẹn và xác thực server bằng chứng chỉ.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: ClientHello (hỗ trợ TLS, cipher, SNI, ALPN)
    S-->>C: ServerHello và tham số bảo mật
    S-->>C: Certificate và bằng chứng xác thực
    Note over C: Client xác minh chuỗi chứng chỉ và hostname
    C->>S: Hoàn tất handshake / xác nhận khóa
    S-->>C: Hoàn tất handshake
    Note over C,S: Kênh TLS được thiết lập; có thể gửi HTTP
~~~

Sơ đồ lược giản để nêu các thành phần chính; thông điệp thực tế khác nhau giữa TLS 1.2 và TLS 1.3.

### 5.1. SNI, chứng chỉ và xác minh hostname

Một địa chỉ IP có thể phục vụ nhiều domain. Client gửi **SNI (Server Name Indication)** trong quá trình TLS để server chọn chứng chỉ/cấu hình phù hợp với hostname. Sau đó client phải xác minh:

1. Chứng chỉ có chuỗi tin cậy dẫn tới CA nằm trong trust store được chấp nhận.
2. Chứng chỉ còn hiệu lực theo thời gian.
3. Hostname trong URI khớp với danh tính được chứng chỉ cấp (thường là Subject Alternative Name).
4. Các điều kiện xác minh khác theo chính sách TLS của runtime.

Nếu gọi `https://api.example.com` nhưng chứng chỉ chỉ hợp lệ cho `other.example.com`, TLS phải thất bại dù TCP kết nối được tới IP. Tương tự, thiếu CA nội bộ trong trust store có thể khiến client Java báo lỗi chứng chỉ không tin cậy.

Không khắc phục lỗi bằng cách tắt xác minh hostname hoặc chấp nhận mọi chứng chỉ. Cần cài đúng CA, sửa certificate chain/hostname hoặc cấu hình trust store phù hợp với môi trường.

### 5.2. ALPN và phiên bản HTTP

**ALPN (Application-Layer Protocol Negotiation)** cho phép client và server thống nhất giao thức ứng dụng chạy trên TLS, chẳng hạn `h2` cho HTTP/2 hoặc `http/1.1`. Khi client yêu cầu ưu tiên HTTP/2, server và runtime vẫn có thể thương lượng về HTTP/1.1 nếu HTTP/2 không khả dụng.

Vì vậy, “đã bật HTTP/2” có thể có nghĩa client ưu tiên HTTP/2, không phải mọi kết nối chắc chắn đang dùng HTTP/2. Hãy quan sát phiên bản thực tế của response hoặc log kết nối.

### 5.3. Mutual TLS (mTLS)

Thông thường server chứng minh danh tính với client bằng chứng chỉ. Với mutual TLS, server còn yêu cầu client trình chứng chỉ để xác thực ứng dụng gọi tới. Client phải có private key tương ứng và certificate chain được server tin cậy. mTLS là lớp xác thực ở kết nối; nó không thay thế authorization ở API và không chứng minh nghiệp vụ thành công.

### 5.4. HTTPS qua proxy

Khi dùng HTTP proxy cho đích HTTPS, client thường:

1. Mở TCP tới proxy.
2. Gửi lệnh `CONNECT api.example.com:443`.
3. Proxy thiết lập đường hầm TCP tới đích và phản hồi thành công.
4. Client thực hiện TLS handshake qua tunnel với server đích.

Proxy có thể yêu cầu xác thực riêng. Nếu proxy chặn TLS và giải mã traffic theo chính sách doanh nghiệp, mô hình trust/certificate sẽ khác và client có thể cần tin cậy CA do tổ chức quản lý. Cần hiểu rõ proxy đang tunnel hay terminate TLS để chẩn đoán đúng.

## 6. Tạo và gửi HTTP request

Sau khi có kênh truyền tải thích hợp, client mã hóa request theo phiên bản HTTP đã thương lượng.

### 6.1. Request HTTP/1.1

Một request HTTP/1.1 đơn giản có dạng:

~~~http
POST /v1/orders?validate=true HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
Content-Length: 28

{"sku":"A-17","quantity":2}
~~~

Các phần chính:

- **Method:** `GET`, `POST`, `PUT`, `PATCH`, `DELETE`... biểu thị thao tác dự kiến.
- **Request target:** path và query trong request trực tiếp dạng origin-form.
- **Host:** xác định authority của server trong HTTP/1.1; với port khác mặc định, authority thường bao gồm port.
- **Headers:** metadata về nội dung, xác thực, cache, tracing và khả năng client chấp nhận.
- **Body:** dữ liệu gửi lên nếu method/hợp đồng endpoint sử dụng.

### 6.2. Framing body

Server cần biết request body kết thúc ở đâu. HTTP/1.1 thường dùng `Content-Length` để nêu số byte hoặc `Transfer-Encoding: chunked` để truyền body theo từng chunk khi độ dài chưa biết trước. Hai cách framing này có quy tắc riêng; không tự đặt cả hai một cách tùy tiện. HTTP/2 dùng DATA frames và cơ chế framing của chính giao thức, không dùng chunked transfer coding của HTTP/1.1.

Với JSON, `Content-Type: application/json` mô tả kiểu nội dung gửi đi. `Accept: application/json` mô tả kiểu response client mong muốn. Hai header này có vai trò khác nhau.

### 6.3. Request trên HTTP/2

HTTP/2 không gửi request line và header text như HTTP/1.1. Nó dùng binary frames và pseudo-header:

~~~text
:method    POST
:scheme    https
:authority api.example.com
:path      /v1/orders?validate=true
content-type: application/json
accept: application/json
~~~

Các stream được multiplex trên một connection. Điều này giúp giảm số kết nối và cho phép nhiều request đồng thời. Tuy nhiên, flow control, giới hạn stream, reset stream và sự cố TCP vẫn ảnh hưởng hoạt động. Không thể suy luận “HTTP/2 multiplex” nghĩa là không còn timeout hoặc không thể nghẽn.

### 6.4. Header nhạy cảm và redirect

`Authorization`, cookie và các header nội bộ có thể chứa thông tin nhạy cảm. Khi tự động theo redirect, cần xem client có chuyển credential sang origin khác hay không và chính sách của thư viện ra sao. Không đưa token vào query string vì URL thường xuất hiện trong log, proxy và hệ thống giám sát.

## 7. Ví dụ với JDK HttpClient

JDK `HttpClient` quản lý các chi tiết DNS, TCP, TLS, connection pooling và HTTP framing bên dưới API. Ứng dụng khai báo URI, method, header, body và timeout; thư viện thực hiện giao tiếp.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class OrderApiExample {
    // Tạo một client dùng lại trong vòng đời ứng dụng.
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NORMAL)
            .version(HttpClient.Version.HTTP_2)
            .build();

    public static void main(String[] args) throws Exception {
        URI uri = URI.create(
                "https://api.example.com/v1/orders?state=paid");

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(8))
                .header("Accept", "application/json")
                .header("Authorization", "Bearer " + loadAccessToken())
                .GET()
                .build();

        try {
            HttpResponse<String> response = CLIENT.send(
                    request,
                    HttpResponse.BodyHandlers.ofString());

            System.out.println("HTTP status: " + response.statusCode());
            System.out.println("HTTP version: " + response.version());
            System.out.println("Response body: " + response.body());

            // 404/500 vẫn là HTTP response; cần xử lý theo hợp đồng API.
            if (response.statusCode() >= 200
                    && response.statusCode() < 300) {
                // Kiểm tra thêm schema và kết quả nghiệp vụ tại đây.
            } else {
                // Ánh xạ status/error body sang lỗi ứng dụng phù hợp.
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Request was interrupted", e);
        }
    }

    private static String loadAccessToken() {
        // Lấy token từ secret/configuration provider của ứng dụng.
        return System.getenv("API_ACCESS_TOKEN");
    }
}
~~~

Một số điểm cần hiểu:

- `connectTimeout` giới hạn thời gian thiết lập kết nối mới. Nếu client tái sử dụng kết nối sẵn có, request không cần thực hiện lại toàn bộ TCP/TLS handshake.
- `HttpRequest.timeout` đặt thời hạn cho request theo API JDK; nó khác với timeout riêng khi thiết lập kết nối.
- `version(HTTP_2)` thể hiện phiên bản ưu tiên. Hãy xem `response.version()` để biết phiên bản thực tế.
- `send(...)` có thể ném `IOException` khi có lỗi I/O và `InterruptedException` khi thread bị ngắt. Status `404` hoặc `500` không tự biến thành `IOException`; chúng được trả trong `HttpResponse`.
- `BodyHandlers.ofString()` thu body thành chuỗi. Với response lớn hoặc streaming, cân nhắc body handler khác và kiểm soát kích thước/việc tiêu thụ body.
- `HttpClient` là đối tượng có thể dùng lại và được thiết kế cho nhiều request. Tránh tạo mới client ở mỗi lần gọi.

Trong ví dụ, `loadAccessToken()` chỉ minh họa nguồn lấy token; ứng dụng thực tế cần xử lý token vắng mặt/hết hạn và không ghi token vào log.

## 8. Timeout và lỗi theo từng giai đoạn

Một lỗi tổng quát như “request failed” không cho biết lỗi xuất hiện ở đâu. Phân loại theo giai đoạn sẽ giúp tìm nguyên nhân và quyết định có nên retry.

| Giai đoạn | Dấu hiệu thường gặp | Nguyên nhân có thể |
| --- | --- | --- |
| Parse URI | `IllegalArgumentException` hoặc lỗi tạo URI | URI sai cú pháp, scheme/host thiếu, ký tự không hợp lệ |
| DNS | `UnknownHostException` hoặc lỗi resolver | Hostname sai, DNS không sẵn sàng, cấu hình resolver |
| TCP connect | `ConnectException`, connect timeout | Port đóng, server không lắng nghe, firewall, route, proxy |
| TLS handshake | `SSLHandshakeException`, lỗi chứng chỉ | CA không tin cậy, hostname mismatch, certificate hết hạn, cấu hình TLS |
| Gửi/đọc dữ liệu | `IOException`, connection reset | Peer đóng socket, proxy/network reset, lỗi I/O |
| Chờ response | `HttpTimeoutException` hoặc timeout tương ứng | Server xử lý chậm, mạng chậm, deadline quá ngắn |
| HTTP response | Có `HttpResponse` với status 4xx/5xx | Server/API từ chối hoặc gặp lỗi ở tầng HTTP |
| Parse body | Lỗi JSON/schema hoặc body stream | Response không đúng hợp đồng, body hỏng/thiếu |

`HttpTimeoutException` không tự cho biết server chưa xử lý request. Nếu timeout xảy ra sau khi request đã được gửi, server có thể đã thực hiện side effect. Đối với thao tác tạo đơn hàng, chuyển tiền hay gửi lệnh, hãy dùng idempotency key hoặc API tra cứu trạng thái trước khi gửi lại.

Cần tách các giới hạn thời gian:

- **Connect timeout:** thời gian tối đa chờ thiết lập kết nối mới.
- **Request/response timeout:** thời hạn cho request theo client API.
- **Deadline nghiệp vụ:** tổng thời gian caller cho phép toàn bộ luồng, có thể bao gồm nhiều request và retry.
- **Timeout ở proxy/load balancer/server:** giới hạn độc lập ở các hop khác trong đường đi.

Nếu mỗi lớp đều có timeout và retry riêng mà không có deadline chung, thời gian chờ thực tế có thể vượt quá kỳ vọng. Hãy truyền deadline hoặc ngân sách thời gian xuyên suốt các lớp tích hợp.

## 9. Quan sát vòng đời request

Một log chỉ có `status=500` chưa đủ để biết DNS, connect hay TLS mất bao lâu. Với HTTP client tích hợp, nên theo dõi các tín hiệu sau:

| Nhóm quan sát | Dữ liệu hữu ích |
| --- | --- |
| Đích gọi | Scheme, hostname, port, endpoint đã chuẩn hóa; tránh query có dữ liệu nhạy cảm |
| DNS | Thời gian phân giải, kết quả/địa chỉ đã chọn nếu runtime cho phép quan sát |
| Kết nối | Kết nối mới hay tái sử dụng, thời gian connect, proxy, số connection/stream |
| TLS | Phiên bản TLS, cipher suite, kết quả xác minh chứng chỉ, ALPN |
| HTTP request | Method, phiên bản HTTP, kích thước body, thời điểm gửi |
| HTTP response | Status, header được phép ghi, thời gian tới response header và thời gian đọc body |
| Tương quan | Trace ID, request ID, operation ID, attempt |

Đối với JDK `HttpClient`, API cấp cao không cung cấp sẵn mọi mốc DNS/TCP/TLS cho từng request. Có thể kết hợp log của HTTP client, Java Flight Recorder (JFR), metric ở hệ điều hành/proxy và công cụ quan sát mạng. Không nên giả vờ rằng tổng latency là thời gian server xử lý: nó còn có thể gồm DNS, kết nối, TLS, chờ hàng đợi, truyền body và đọc response.

Bảo vệ dữ liệu nhạy cảm trong telemetry: không ghi access token, cookie, private key, dữ liệu thanh toán hoặc body chứa thông tin cá nhân. Với URL, chuẩn hóa endpoint và loại bỏ/che query có thể chứa secret.

## 10. Kiểm thử từng chặng của vòng đời

Một bài test chỉ mock response `200 OK` chưa kiểm tra được DNS, TCP hay TLS. Hãy chọn công cụ và môi trường test theo giai đoạn cần xác minh.

| Tình huống | Cách tạo điều kiện kiểm thử | Điều cần xác minh |
| --- | --- | --- |
| URI sai hoặc resolve sai | Unit test với URI hợp lệ, thiếu host, path có slash đầu/cuối, query cần encode | Client tạo đúng scheme/host/path/query |
| DNS không phân giải | Hostname test không tồn tại hoặc resolver giả lập | Phân loại lỗi DNS; không báo nhầm HTTP status |
| TCP bị từ chối | Kết nối tới port test không có listener | Phân loại connect failure |
| TCP timeout | Môi trường test có firewall/drop packet có kiểm soát | Timeout và chẩn đoán kết nối |
| Chứng chỉ không tin cậy | HTTPS test server dùng CA không nằm trong trust store | TLS thất bại đúng; không tắt xác minh để làm test qua |
| Hostname mismatch | Chứng chỉ không chứa hostname request | Client từ chối chứng chỉ |
| mTLS thiếu client certificate | Server test yêu cầu client certificate | Xác minh lỗi xác thực TLS |
| Redirect | Mock server trả 301/302/307/308 | Method/body/header theo chính sách redirect |
| HTTP/2 | Server test hỗ trợ HTTP/2 và ALPN | Xác minh protocol thực tế, không chỉ cấu hình ưu tiên |
| Response chậm/body chậm | Mock server trì hoãn header hoặc body | Timeout, cancel và giải phóng tài nguyên |
| Server đóng socket | Server test đóng kết nối trong khi gửi | Xử lý I/O và kết quả không chắc chắn |

WireMock hoặc MockWebServer hữu ích cho status, header, body, redirect và độ trễ ở tầng HTTP. Để kiểm tra DNS, TLS, proxy và TCP thực sự, cần integration test trong môi trường mạng kiểm soát được. Một mock HTTP handler trong cùng tiến trình không thể chứng minh ứng dụng đã xác minh certificate như khi đi qua TLS thật.

## 11. Checklist khi triển khai HTTP client

Trước khi đưa adapter vào vận hành, rà soát các câu hỏi sau:

1. URI có scheme, hostname, port, path và query đúng không? Có vô tình gửi fragment hoặc credential trong URL không?
2. Base URI và cách resolve endpoint có nhất quán với dấu `/` không?
3. Client đang kết nối trực tiếp hay qua proxy? Ai phân giải hostname đích?
4. Connection pool có được tái sử dụng không? Có giới hạn connection, idle timeout và xử lý connection bị peer đóng không?
5. TLS có xác minh chain và hostname? Trust store và mTLS được cấu hình đúng chưa?
6. ALPN/protocol thực tế có phù hợp yêu cầu? Có theo dõi fallback HTTP/1.1 không?
7. Method, request target, header, content type và body framing có đúng hợp đồng?
8. Connect timeout, request timeout và deadline toàn luồng có phối hợp hợp lý?
9. Telemetry có phân biệt DNS, connect, TLS, HTTP status và lỗi đọc body không?
10. Nếu kết nối mất sau khi gửi request, ứng dụng có cách xử lý trạng thái chưa xác định và tránh tạo side effect trùng không?

Một HTTP request không “nhảy thẳng” từ URI đến server. Nó được phân tích, định tuyến, phân giải tên, kết nối, bảo vệ bằng TLS (với HTTPS), mã hóa theo HTTP rồi mới được gửi. Nắm được từng bước giúp ta xác định đúng lỗi nằm ở đâu, cấu hình client có chủ đích và tránh kết luận sai khi request bị timeout hoặc kết nối bị ngắt.

