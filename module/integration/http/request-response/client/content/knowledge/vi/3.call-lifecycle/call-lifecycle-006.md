# Thương lượng giao thức, giới hạn hỗ trợ và hành vi fallback

## 1. Mục tiêu và bối cảnh

Khi ứng dụng gọi một API qua HTTPS, câu lệnh `GET` hoặc `POST` chỉ là phần nhìn thấy ở tầng nghiệp vụ. Trước khi gửi HTTP request, client có thể phải phân giải DNS, mở kết nối, thiết lập TLS, **thương lượng phiên bản giao thức HTTP** và kiểm tra khả năng sử dụng kết nối đã có. Phiên bản thực tế dùng để trao đổi với server không nhất thiết trùng với phiên bản mà lập trình viên muốn ưu tiên.

Trong chương **Vòng đời lời gọi** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, bài này giải thích cách thiết kế HTTP client tin cậy khi phải lựa chọn giữa HTTP/1.1, HTTP/2 và, ở những môi trường hỗ trợ, HTTP/3. Đây là một phần của thiết kế tích hợp dịch vụ hoàn chỉnh: URI, header, phương thức, phản hồi, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường.

Sau bài học, bạn có thể:

- Mô tả thứ tự kết nối, TLS, ALPN và gửi request khi gọi API HTTPS.
- Phân biệt **phiên bản HTTP được cấu hình ưu tiên**, **phiên bản đã thương lượng** và **phiên bản mà thư viện thực sự hỗ trợ**.
- Giải thích khi nào có thể fallback từ HTTP/2 về HTTP/1.1, và vì sao lỗi TLS, lỗi mạng hay timeout không đồng nghĩa được phép gửi lại request.
- Nhận diện tác động của proxy, load balancer và HTTP client connector lên phiên bản giao thức.
- Kiểm tra phiên bản HTTP bằng JDK `HttpClient`, cấu hình client tương ứng trong Spring `RestClient`/`WebClient` và lập bảng thử nghiệm các nhánh fallback.

> **Phạm vi:** “Giao thức” ở đây chủ yếu là **phiên bản HTTP trên đường truyền** (HTTP/1.1, HTTP/2, HTTP/3), không phải phiên bản nghiệp vụ của API như `/v1/orders`. Việc thương lượng TLS và lựa chọn HTTP là hai vấn đề liên quan nhưng khác nhau.

## 2. Điều gì xảy ra trước khi client nhận HTTP response?

Với một request đến `https://inventory.example.com/v1/stocks/SKU-42`, vòng đời điển hình gồm:

1. **Xác định đích:** phân tích URI thành scheme `https`, host, port (ngầm định 443), path và query; áp dụng chính sách proxy nếu có.
2. **Tìm điểm kết nối:** dùng DNS hoặc kết quả đã lưu để xác định địa chỉ đích; cân nhắc tái sử dụng một kết nối hợp lệ trước khi mở kết nối mới.
3. **Thiết lập đường truyền:** với HTTP/1.1 và HTTP/2 qua HTTPS, thường dùng TCP; nếu có proxy, đường truyền và cơ chế tunnel có thể khác.
4. **Thiết lập TLS:** client xác thực chứng chỉ server, thương lượng thông số bảo mật; với HTTP/2 qua HTTPS, client và server có thể thương lượng **ALPN** để thống nhất giao thức tầng ứng dụng.
5. **Trao đổi HTTP:** client gửi request theo giao thức đã chọn; server gửi status, headers và body. HTTP/2 sử dụng frame nhị phân và multiplexing, trong khi HTTP/1.1 dùng cách truyền thông điệp khác.
6. **Đọc, giải mã, quan sát:** client kiểm tra status, giải mã body, ghi nhận thời gian và loại lỗi; kết nối có thể được tái sử dụng cho những request tiếp theo.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Client as HTTP client
    participant API as API Gateway
    App->>Client: GET dữ liệu tồn kho
    Note over Client: URI, DNS, pool, proxy policy
    Client->>API: TCP + TLS ClientHello (ALPN: h2, http/1.1)
    API-->>Client: TLS hoàn tất (ALPN chọn http/1.1)
    Note over Client,API: Hai bên dùng HTTP/1.1 trên kết nối này
    Client->>API: GET /v1/stocks/SKU-42 HTTP/1.1
    API-->>Client: HTTP/1.1 200 + JSON
    Client-->>App: Dữ liệu / kết quả tích hợp
```

Sơ đồ minh họa một trường hợp **thương lượng thành công và chọn HTTP/1.1** dù client có hỗ trợ HTTP/2. Trên TLS 1.3, lựa chọn ALPN được truyền trong phần thích hợp của handshake, không nhất thiết là thông điệp `ServerHello` thuần túy; sơ đồ gom các bước để thể hiện dòng xử lý.

Nếu đã có một kết nối còn dùng được, nhiều bước kết nối và thương lượng có thể không diễn ra lại cho mỗi request. Ngược lại, khi client dùng HTTP/3 thì đường truyền và cơ chế thiết lập sẽ khác vì HTTP/3 chạy trên QUIC, không phải TCP.

## 3. Thương lượng TLS và ALPN

### 3.1. ALPN giải quyết vấn đề gì?

**ALPN (Application-Layer Protocol Negotiation)** là phần mở rộng của TLS cho phép hai phía lựa chọn giao thức tầng ứng dụng trong quá trình bắt tay bảo mật. Khi client hỗ trợ HTTP/2 và HTTP/1.1 qua TLS, nó có thể đưa các định danh giao thức:

- `h2`: HTTP/2 qua TLS;
- `http/1.1`: HTTP/1.1 qua TLS.

Server xem xét các giao thức được client đề xuất và những giao thức mà endpoint của mình cho phép, rồi chọn một giao thức tương thích theo quy tắc thực thi của hai phía. **Cấu hình “ưu tiên HTTP/2” không ép một server chỉ hỗ trợ HTTP/1.1 trả response HTTP/2.**

Ví dụ:

| Client đề xuất | Server có thể phục vụ | Kết quả minh họa |
| --- | --- | --- |
| `h2`, `http/1.1` | `h2`, `http/1.1` | Có thể chọn `h2`, tùy thứ tự ưu tiên và cấu hình thực tế |
| `h2`, `http/1.1` | Chỉ `http/1.1` | Có thể chọn `http/1.1` nếu cả hai phía cho phép |
| Chỉ `h2` | Chỉ `http/1.1` | Không có giao thức tương thích được đề xuất; kết nối có thể thất bại |
| Chỉ `http/1.1` | `h2`, `http/1.1` | `http/1.1` nếu endpoint chấp nhận |

**Không phải mọi kết nối TLS đều có ALPN.** Ngoài ra, chi tiết xử lý khi không có giao thức chung phụ thuộc TLS endpoint và thư viện; không nên suy luận rằng client luôn có cơ chế tự động thử lại bằng HTTP/1.1.

### 3.2. TLS version không phải HTTP version

Một server có thể dùng **TLS 1.3 + HTTP/1.1** hoặc **TLS 1.3 + HTTP/2**; đây là hai lớp thương lượng khác nhau. SNI (Server Name Indication) giúp endpoint lựa chọn cấu hình TLS và chứng chỉ theo tên host; ALPN giúp lựa chọn giao thức ứng dụng. Chứng chỉ TLS không hợp lệ, hostname không khớp hoặc không có bộ mật mã phù hợp là **lỗi thiết lập bảo mật**, không phải tín hiệu để chuyển sang HTTP plaintext.

Trong môi trường production, phải giữ nguyên kiểm tra chứng chỉ và hostname. **Không fallback từ `https://` xuống `http://`, không vô hiệu hóa xác thực TLS và không hạ chính sách bảo mật chỉ để một yêu cầu “thành công”.**

### 3.3. HTTP/2 không chỉ có ALPN

Với HTTPS, HTTP/2 thường được thương lượng qua ALPN `h2`. Trên kết nối **HTTP không mã hóa**, một số hệ thống hỗ trợ HTTP/2 cleartext (thường gọi là **h2c**) qua các cơ chế như HTTP/1.1 Upgrade hoặc prior knowledge. Khả năng này **không đồng đều** giữa client, server và proxy; nó không mặc nhiên bật chỉ vì yêu cầu ưu tiên HTTP/2. Đối với API qua mạng công cộng, ví dụ học tập và triển khai mặc định nên sử dụng HTTPS.

## 4. Giới hạn hỗ trợ thực tế của HTTP/1.1, HTTP/2 và HTTP/3

| Tiêu chí | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Đường truyền thường dùng | TCP; với HTTPS thêm TLS | TCP; với HTTPS thêm TLS và ALPN `h2` | QUIC trên UDP, tích hợp TLS 1.3; ALPN `h3` |
| Cách biểu diễn | Văn bản ở lớp thông điệp HTTP/1.1 | Frame nhị phân, multiplex nhiều stream trong một kết nối | Frame và stream trên QUIC |
| Nhiều request đồng thời | Thường dùng nhiều kết nối; không giả định pipelining | Nhiều stream trên một kết nối, bị giới hạn bởi cấu hình/flow control | Nhiều stream QUIC, giảm tình trạng chặn chéo ở mức transport |
| Phụ thuộc khi triển khai | Được hỗ trợ rộng rãi | Cần cả endpoint và client/connector hỗ trợ | Cần cả client/connector, server, mạng UDP và cơ chế khám phá/chọn HTTP/3 tương thích |
| Quan sát/kiểm thử | Status, header, thời gian, kết nối | Thêm stream, SETTINGS, giới hạn đồng thời, lỗi protocol | Thêm đặc thù QUIC, UDP, đường truyền và khả năng chuyển giao |

HTTP/2 không có nghĩa là mỗi request nhanh hơn HTTP/1.1 trong mọi tình huống. Multiplexing có lợi khi cần gửi nhiều request đồng thời, nhưng vẫn chịu giới hạn tài nguyên của server và có thể gặp ảnh hưởng khi TCP mất gói. HTTP/3 sử dụng QUIC nên có đặc điểm phục hồi và multiplexing khác; lợi ích thực tế phụ thuộc mạng, phần mềm và cách sử dụng.

**Không tự suy diễn hỗ trợ HTTP/3 từ nhãn “HTTP client hiện đại”.** HTTP/3 đòi hỏi một HTTP stack có hỗ trợ QUIC/HTTP/3 và cấu hình thích hợp. Việc tìm endpoint HTTP/3 có thể sử dụng thông tin như `Alt-Svc` hoặc bản ghi DNS HTTPS/SVCB tùy implementation; khả năng tự nâng cấp hoặc fallback khi UDP bị chặn cũng tùy client. Vì thế cần kiểm tra **phiên bản cụ thể** của thư viện và connector được đưa vào sản phẩm.

### 4.1. “Server hỗ trợ HTTP/2” còn phụ thuộc đường đi

Trong kiến trúc có nhiều thành phần, mỗi chặng có thể sử dụng phiên bản khác nhau:

```mermaid
flowchart LR
    C["Ứng dụng / HTTP client"] -->|"HTTPS: HTTP/2"| G["API Gateway / Proxy"]
    G -->|"HTTP/1.1 nội bộ"| S["Dịch vụ nghiệp vụ"]
```

Client có thể quan sát `HTTP/2` ở kết nối đến gateway nhưng service đích chỉ nhận HTTP/1.1. Ngược lại, backend có thể dùng HTTP/2 trong khi kết nối ở phía client là HTTP/1.1. **Phiên bản báo bởi client chỉ phản ánh chặng mà client trực tiếp giao tiếp**, không mô tả toàn bộ tuyến đến mọi backend.

Proxy có thể kết thúc TLS, mở TLS mới, rewrite header hoặc áp dụng chính sách kết nối riêng. Với HTTP CONNECT tunnel, cách bảo toàn kết nối TLS end-to-end lại khác. Một thiết lập proxy cũng có thể làm client không dùng được phiên bản HTTP mong muốn. Cần xác định **chặng nào đang thương lượng** trước khi kết luận lỗi do server ứng dụng.

## 5. Fallback là gì, và không phải là gì?

**Fallback giao thức** là hành vi sử dụng giao thức tương thích khác khi giao thức được ưu tiên không thể dùng trong những điều kiện cho phép. Trường hợp điển hình là client muốn HTTP/2 nhưng endpoint chỉ hỗ trợ HTTP/1.1: hai phía có thể thống nhất HTTP/1.1 qua ALPN rồi mới gửi request.

Ba tình huống dễ bị nhầm lẫn:

| Tình huống | Bản chất | Có thể tự động fallback? |
| --- | --- | --- |
| **Thương lượng giao thức trước request** | Chọn `http/1.1` khi `h2` không được endpoint cung cấp | Có thể, nếu client/server hỗ trợ và cấu hình cho phép |
| **Không thiết lập được kết nối/bảo mật** | TLS lỗi, certificate invalid, proxy từ chối, không kết nối được | Không có bảo đảm; phải xử lý như lỗi kết nối/bảo mật, tuyệt đối không bỏ qua xác thực |
| **Request đã gửi nhưng response bị lỗi/mất** | Timeout, reset stream, mất kết nối khi đang ghi/đọc | Không thể coi là “thử giao thức khác an toàn”; cần xét trạng thái nghiệp vụ và idempotency |

Cũng cần phân biệt:

- **Fallback giao thức:** lựa chọn HTTP/1.1 thay HTTP/2 trên một kết nối thích hợp.
- **Retry request:** gửi lại HTTP request sau thất bại; có rủi ro trùng tác dụng phụ.
- **Fallback nghiệp vụ:** chuyển sang nguồn dữ liệu dự phòng hoặc dùng giá trị cache; do thiết kế nghiệp vụ quyết định.
- **Redirect:** nhận phản hồi chuyển hướng sang URI khác; không đồng nghĩa downgrade/fallback giao thức.

Những cơ chế này có thể xuất hiện cùng một quy trình, nhưng **không thay thế nhau**.

### 5.1. Fallback thương lượng trước request

Ví dụ client được phép dùng `h2` và `http/1.1`:

1. Client mở kết nối TLS và đề xuất cả hai giao thức.
2. Endpoint chỉ cho phép `http/1.1`.
3. Hai phía thống nhất `http/1.1`.
4. Client gửi request **một lần** dưới dạng HTTP/1.1.
5. Ứng dụng nhận response bình thường, nếu có; log/metric có thể ghi nhận phiên bản thực tế.

Đây là fallback tương đối an toàn vì chưa có thao tác nghiệp vụ nào được gửi dưới giao thức trước đó. Tuy nhiên, kết quả cuối cùng vẫn phụ thuộc vào thư viện, cách cấu hình, proxy và endpoint.

### 5.2. “Thử lại bằng HTTP/1.1” sau lỗi HTTP/2 nguy hiểm ở đâu?

Giả sử client gửi `POST /payments` qua HTTP/2. Server xử lý thành công, nhưng phản hồi bị mất do reset stream hoặc kết nối hỏng. Client không thể suy ra server chưa ghi giao dịch. Nếu tự gửi lại `POST` qua HTTP/1.1 với dữ liệu y hệt, có thể tạo **hai giao dịch**.

Do đó, khi lỗi xảy ra **sau khi request có thể đã đến server**, việc đổi HTTP version không tự khiến retry trở nên an toàn. Chỉ gửi lại khi hợp đồng API hoặc cơ chế idempotency cho phép (ví dụ server hỗ trợ `Idempotency-Key`), hoặc tra cứu trạng thái giao dịch trước. Ngay cả `GET` thường idempotent cũng cần giới hạn số lần retry, timeout tổng thể, backoff và tránh dồn tải lên server đang lỗi.

### 5.3. Lỗi bảo mật và yêu cầu giao thức bắt buộc

Nếu API quy định **chỉ HTTP/2**, việc tự chuyển sang HTTP/1.1 có thể vi phạm hợp đồng và cần được coi là lỗi cấu hình/tương thích. Nếu chứng chỉ không hợp lệ, không thay đổi scheme, không tắt kiểm tra TLS, không chấp nhận kết nối kém an toàn như một “fallback”. Nếu server trả mã `426 Upgrade Required` hoặc `505 HTTP Version Not Supported`, phải đọc yêu cầu cụ thể và kiểm tra khả năng client; mã trạng thái này không có nghĩa một thư viện bất kỳ có thể tự thực hiện nâng/hạ phiên bản.

## 6. Quan sát phiên bản thực tế bằng JDK `HttpClient`

JDK `java.net.http.HttpClient` có từ Java 11 và cho phép cấu hình phiên bản HTTP **ưu tiên**, ví dụ `HttpClient.Version.HTTP_2` hoặc `HTTP_1_1`. Cần phân biệt việc cấu hình ưu tiên với phiên bản của response thực tế.

Ví dụ Java 11+:

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ProtocolProbe {
    public static void main(String[] args)
            throws IOException, InterruptedException {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_2) // Phiên bản ưu tiên
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/v1/health"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("HTTP version: " + response.version());
        System.out.println("Response body: " + response.body());
    }
}
```

`api.example.com` là **địa chỉ minh họa**, không phải endpoint kiểm thử bảo đảm tồn tại. Khi dùng với API thật và chứng chỉ hợp lệ, `response.version()` cho biết phiên bản **đã sử dụng để nhận phản hồi**. Nếu cấu hình ưu tiên `HTTP_2` mà thấy `HTTP_1_1`, điều đó có thể hoàn toàn hợp lệ: thư viện đã chọn phiên bản được hỗ trợ ở đường đi hiện tại.

**Cần nhớ:**

- `HttpClient.newBuilder().version(HTTP_2)` là **ưu tiên**, không phải cam kết mọi request bắt buộc HTTP/2.
- `response.version()` là chứng cứ tốt hơn để biết request này thực sự dùng giao thức nào. Nếu request thất bại trước khi có response, không có `HttpResponse` để đọc phiên bản.
- Phạm vi hỗ trợ tùy phiên bản JDK. Trong các ví dụ Java 11/17/21, các lựa chọn minh họa là HTTP/1.1 và HTTP/2; đừng tự giả định khả năng HTTP/3 của JDK hoặc một triển khai bất kỳ khi chưa kiểm tra tài liệu phiên bản đang chạy.
- Tái sử dụng `HttpClient` thay vì tạo mới mỗi request, vì kết nối đã có có thể được dùng lại và không cần thực hiện ALPN lần nữa.
- Kết quả do client quan sát có thể chịu ảnh hưởng của proxy, TLS endpoint, redirect policy và quá trình tái sử dụng kết nối.

Nếu API **bắt buộc** HTTP/2, chỉ đặt `HTTP_2` trong builder chưa đủ để chứng minh tuân thủ. Cần kiểm tra response version, xác định chính sách khi không thể dùng HTTP/2, và viết test buộc lỗi khi giao thức thực tế không phù hợp.

## 7. Spring `RestClient`: phiên bản phụ thuộc request factory

`RestClient` là API đồng bộ trong hệ sinh thái Spring. Nó quản lý cách xây request, ánh xạ status và chuyển đổi body; **phần HTTP transport thực tế phụ thuộc vào `ClientHttpRequestFactory`**. Vì thế không nên nói “RestClient luôn dùng HTTP/1.1” hoặc “RestClient tự bật HTTP/2” mà không nhìn vào request factory.

Ví dụ Spring Framework có hỗ trợ `RestClient` và `JdkClientHttpRequestFactory`:

```java
import java.net.http.HttpClient;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkClient = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_2)
        .build();

RestClient inventoryApi = RestClient.builder()
        .requestFactory(new JdkClientHttpRequestFactory(jdkClient))
        .baseUrl("https://api.example.com")
        .build();

String json = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(String.class);
```

Điểm cần hiểu là **`JdkClientHttpRequestFactory` dùng một JDK `HttpClient` đã được cấu hình**. Bản thân code fluent `RestClient.get().uri(...)` không quy định ALPN; việc thương lượng diễn ra ở transport và endpoint. `RestClient` không cung cấp trực tiếp cùng một API `response.version()` trong kiểu kết quả mức cao như ví dụ JDK. Khi yêu cầu đo phiên bản thực tế, cần quan sát ở transport, proxy hoặc nguồn telemetry phù hợp thay vì suy luận từ kiểu `RestClient`.

Tùy môi trường, Spring còn có các request factory khác như dựa trên Apache HttpComponents. Hành vi HTTP/2, TLS, proxy, kết nối và timeout **có thể khác theo factory/phiên bản cấu hình**. Nếu muốn thống nhất giao thức khi chuyển môi trường, hãy cấu hình và kiểm thử request factory tường minh.

## 8. Spring `WebClient`: giao thức phụ thuộc client connector

`WebClient` cung cấp API reactive, nhưng việc hỗ trợ HTTP/2/HTTP/3 hay dùng TLS/ALPN vẫn phụ thuộc **`ClientHttpConnector`** và HTTP stack phía dưới. Trong nhiều ứng dụng Spring WebFlux, Reactor Netty là lựa chọn thường gặp; nó không nên được hiểu là “mọi WebClient luôn tự thương lượng mọi phiên bản HTTP”.

Ví dụ cấu hình Reactor Netty để cho phép HTTP/2 cùng HTTP/1.1 trên HTTPS:

```java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;

HttpClient nettyClient = HttpClient.create()
        .protocol(HttpProtocol.H2, HttpProtocol.HTTP11)
        .secure();

WebClient inventoryApi = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(nettyClient))
        .baseUrl("https://api.example.com")
        .build();

Mono<String> result = inventoryApi.get()
        .uri("/v1/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(String.class);
```

Trong ví dụ:

- `HttpProtocol.H2` cho phép sử dụng HTTP/2 qua TLS khi endpoint và runtime hỗ trợ.
- `HttpProtocol.HTTP11` cung cấp lựa chọn HTTP/1.1 tương thích trong cấu hình này.
- `secure()` bật TLS cho client Netty trong ví dụ HTTPS.
- `Mono<String>` thể hiện kết quả bất đồng bộ/reactive; **không tự nói lên phiên bản HTTP đã thương lượng**.

Cần kiểm tra API/configuration của **phiên bản Reactor Netty đang sử dụng** và các ràng buộc ALPN/TLS. Nếu chỉ cấu hình `H2` và gặp endpoint HTTP/1.1-only, đừng giả định client tự thêm HTTP/1.1 vào danh sách fallback. Nếu dùng connector khác, cấu hình trên không áp dụng nguyên xi.

Không dùng `block()` trên event loop chỉ để lấy phiên bản HTTP hay xử lý một sự cố kết nối: việc này ảnh hưởng mô hình thực thi reactive mà không giải quyết vấn đề thương lượng.

## 9. Các tình huống thực tế cần chẩn đoán

### 9.1. API công bố HTTP/2 nhưng ứng dụng nhận HTTP/1.1

Kiểm tra theo thứ tự:

1. URI là `https://` đúng endpoint và port hay không; có request redirect sang địa chỉ khác không?
2. Client có **đề xuất `h2`** không, và thư viện/connector hiện tại có hỗ trợ không?
3. TLS endpoint ở gateway/load balancer có bật HTTP/2 không, hay chỉ backend phía sau có?
4. Proxy hoặc thiết bị trung gian có thay đổi chặng giao tiếp không?
5. Ứng dụng có thực sự **quan sát phiên bản response** hoặc log ALPN, hay chỉ nhìn cấu hình “ưu tiên HTTP/2”?

Nếu server chỉ chấp nhận HTTP/1.1, response HTTP/1.1 không nhất thiết là lỗi. Nhưng nếu yêu cầu kiến trúc bắt buộc HTTP/2, đó là sai khác cần phát hiện tự động.

### 9.2. Sau khi bật HTTP/2, một số đường mạng gặp lỗi

Có thể thiếu tương thích ALPN, proxy không cho phép giao thức, giới hạn stream, cấu hình TLS, chính sách chặn kết nối hoặc lỗi transport. Việc cho phép HTTP/1.1 như một lựa chọn **có chủ đích** có thể tăng khả năng tương thích trong những trường hợp phù hợp; song cần quan sát tỷ lệ fallback và độ trễ. Nếu lỗi xảy ra sau khi request gửi, quyết định retry vẫn phải dựa trên idempotency.

### 9.3. HTTP/3 dùng được ở mạng này, không dùng được ở mạng khác

HTTP/3 dựa trên QUIC/UDP, nên đường mạng chỉ cho TCP, firewall hoặc proxy có thể làm kết nối HTTP/3 không thiết lập được. Một HTTP stack **có hỗ trợ** có thể thử HTTP/2 hoặc HTTP/1.1 qua TCP theo chính sách của nó; client không có hỗ trợ hoặc không được cấu hình thích hợp thì không bảo đảm hành vi này. Kiểm tra cả khả năng tìm endpoint HTTP/3, TLS 1.3, policy fallback và phiên bản thực tế.

### 9.4. POST bị timeout sau khi đã truyền body

Đây là **trạng thái chưa rõ kết quả nghiệp vụ**, không phải chỉ là vấn đề giao thức. Server có thể đã ghi dữ liệu và response bị mất. Không ép retry bằng HTTP/1.1 hoặc HTTP/2 trước khi xác định contract idempotency, khóa chống trùng hoặc endpoint kiểm tra trạng thái.

## 10. Thiết kế kiểm thử khả năng thương lượng và fallback

Cần một **test server hoặc proxy có cấu hình giao thức kiểm soát được**, thay vì chỉ gọi một trang Internet bất kỳ rồi kết luận client hỗ trợ HTTP/2/HTTP/3. Mục tiêu là kiểm tra **phiên bản thực tế**, số lần request được server nhận và kết quả lỗi trong mỗi tình huống.

| Kịch bản | Cấu hình kiểm thử | Kỳ vọng cần xác minh |
| --- | --- | --- |
| Thương lượng HTTP/2 | Client cho phép `h2` + `http/1.1`; HTTPS server cho phép `h2` | Kết nối và response dùng HTTP/2 khi hai phía thực sự chọn `h2` |
| Fallback HTTP/1.1 | Client cho phép cả hai; server chỉ cho phép HTTP/1.1 | Có thể nhận HTTP/1.1 nếu stack/policy cho phép; request chỉ thực thi một lần |
| Không có giao thức chung | Client chỉ chấp nhận `h2`; server chỉ `http/1.1` | Lỗi thương lượng hoặc lỗi kết nối được báo rõ; không tự khẳng định HTTP/2 đã hoạt động |
| TLS certificate không hợp lệ | Endpoint dùng chứng chỉ/hostname không hợp lệ | Client từ chối; không bỏ qua xác thực hoặc chuyển sang plaintext |
| Proxy thay đổi giao thức | Client ↔ proxy dùng HTTP/2; proxy ↔ backend dùng HTTP/1.1 | Phân biệt phiên bản mỗi chặng; không nhầm client hop với backend hop |
| HTTP/2 stream reset sau POST | Server nhận body rồi đóng stream trước response | Không tự replay thao tác không idempotent nếu chưa có cơ chế chống trùng |
| HTTP/3 gặp mạng chặn UDP | HTTP/3 client/server hỗ trợ; đường truyền UDP bị chặn | Xác minh timeout, khả năng fallback có cấu hình, phiên bản cuối và số lần gửi |
| Tái sử dụng kết nối | Gửi nhiều GET trên cùng client | Kiểm tra reuse/pooling; không giả định ALPN chạy lại mỗi request |

Nên đo thêm:

- **Negotiated HTTP version** ở client hoặc gateway: HTTP/1.1, HTTP/2, HTTP/3.
- **Thời gian kết nối và TLS handshake** tách khỏi thời gian server xử lý khi telemetry cho phép.
- **Tỷ lệ fallback**, số lỗi TLS/protocol, timeout, reset stream/kết nối.
- **Số request server thực nhận** để phát hiện retry hoặc replay ngoài ý muốn, đặc biệt với thao tác ghi.
- **Ảnh hưởng đến tải** khi thay đổi mức multiplexing, giới hạn stream, connection pool và timeout.

Không nên đưa URI chứa token, header `Authorization` hoặc body nhạy cảm vào log. Khi ghi metric phiên bản giao thức, dùng giá trị có tập hữu hạn thay vì gắn toàn bộ URL làm label.

## 11. Bảng quyết định triển khai

| Yêu cầu tích hợp | Cấu hình/thiết kế nên cân nhắc | Điểm cần xác minh |
| --- | --- | --- |
| API HTTPS thông thường, server hỗ trợ cả HTTP/1.1 và HTTP/2 | Cho phép `h2` và `http/1.1` trong transport tương thích | Response thực tế dùng phiên bản nào; fallback có xảy ra |
| Phải dùng HTTP/2 theo contract | Chỉ chấp nhận giao thức phù hợp, kiểm tra version/telemetry | Fail rõ khi endpoint chỉ cung cấp HTTP/1.1 |
| Java độc lập | JDK `HttpClient` với version ưu tiên và `response.version()` | Hành vi thực tế của JDK và đường đi |
| Spring MVC dùng `RestClient` | Chọn request factory hỗ trợ phiên bản cần thiết | Factory được khởi tạo thực tế, không chỉ API fluent |
| Spring WebFlux dùng `WebClient` | Chọn connector và giao thức cho phép; giữ luồng reactive | Runtime Netty/connector và cấu hình ALPN |
| Muốn dùng HTTP/3 | Kiểm tra stack hỗ trợ QUIC/HTTP3 và policy endpoint | UDP, discovery, TLS, fallback qua TCP |
| API thanh toán có thể bị đứt response | Dùng idempotency key/tra cứu trạng thái theo contract | Không tạo trùng khi đổi transport hoặc retry |

## 12. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu chính xác |
| --- | --- |
| “Đặt preferred HTTP/2 thì server bắt buộc trả HTTP/2.” | Preferred chỉ là ý định; giao thức thực tế do khả năng và thương lượng quyết định. |
| “Hễ HTTP/2 không được thì mọi client tự về HTTP/1.1.” | Fallback phụ thuộc danh sách giao thức được phép, TLS endpoint và implementation. |
| “TLS 1.3 luôn đồng nghĩa HTTP/2 hoặc HTTP/3.” | TLS version và HTTP version là hai lựa chọn độc lập; HTTP/1.1 vẫn có thể dùng TLS 1.3. |
| “Spring WebClient luôn dùng HTTP/2.” | Giao thức phụ thuộc connector, cấu hình và server; reactive không tự đồng nghĩa HTTP/2. |
| “RestClient chỉ hỗ trợ HTTP/1.1.” | RestClient dùng request factory; khả năng HTTP/2 tùy transport được cấu hình. |
| “Timeout là tín hiệu chuyển giao thức rồi gửi lại an toàn.” | Request có thể đã được server xử lý; retry cần dựa vào idempotency/contract. |
| “Backend dùng HTTP/2 thì client chắc chắn dùng HTTP/2.” | Gateway/proxy có thể dùng phiên bản khác nhau ở từng chặng. |
| “TLS certificate lỗi có thể fallback xuống HTTP.” | Không được giảm bảo mật để che lỗi; kết nối phải fail an toàn. |

## 13. Tổng kết

Thương lượng giao thức là **một bước trong vòng đời kết nối**, trước khi một request HTTP thông thường được trao đổi. Với HTTPS qua TCP, TLS và ALPN giúp lựa chọn `h2` hay `http/1.1` khi client, endpoint và chính sách đều cho phép; HTTP/3 có mô hình transport và yêu cầu hỗ trợ riêng. Phiên bản được cấu hình ưu tiên có thể khác phiên bản thực tế, nhất là khi có proxy, gateway hoặc connector.

**Fallback có giới hạn rõ ràng:** chọn HTTP/1.1 ngay ở bước thương lượng có thể là hành vi tương thích hợp lệ; thử gửi lại một request sau lỗi kết nối/response là quyết định khác, chịu ràng buộc bởi timeout, retry và idempotency. Một HTTP client đáng tin cậy phải quan sát được giao thức thật, báo lỗi TLS/protocol rõ ràng, kiểm thử các đường đi không tương thích và không đánh đổi bảo mật hoặc tính đúng đắn nghiệp vụ để đổi lấy việc “gọi thành công”.
