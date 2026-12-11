# Nhận diện từng giai đoạn để đặt timeout và đo độ trễ

## 1. Vì sao cần nhìn HTTP call như một vòng đời?

Khi một ứng dụng gọi dịch vụ khác, thời gian từ lúc bắt đầu gọi đến lúc nhận được dữ liệu có thể bao gồm nhiều giai đoạn: chuẩn bị request, chờ connection pool, phân giải DNS, thiết lập TCP/TLS, gửi dữ liệu, chờ server xử lý, nhận response và giải mã body. Mỗi giai đoạn có nguyên nhân chậm và cách xử lý khác nhau.

Nếu chỉ đặt một timeout chung mà không biết nó đang giới hạn điều gì, nhóm vận hành khó trả lời các câu hỏi quan trọng:

- Request chậm vì phải chờ một kết nối rảnh, vì DNS, hay vì server xử lý lâu?
- Server đã trả response header nhanh nhưng truyền body chậm, hay chưa trả byte nào?
- Kết nối mới mất thời gian bắt tay TLS, hay request dùng lại kết nối sẵn có?
- Một lần gọi mất 4 giây do một request chậm hay do nhiều lần retry và backoff?
- Độ trễ ghi nhận ở ứng dụng có bao gồm serialize, deserialize và xử lý sau HTTP không?

Bài học này thuộc chương **Vòng đời lời gọi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module tập trung thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, bao gồm URI, header, phương thức, phản hồi, xác thực, timeout, retry và quản lý kết nối; thực hành với JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử tình huống mạng bất thường.

Sau bài học, bạn có thể mô tả được các giai đoạn của một HTTP call, chọn timeout đúng tầng, đo độ trễ có ý nghĩa và phân tích dấu hiệu khi mạng hoặc dịch vụ phụ thuộc hoạt động bất thường.

## 2. Bản đồ vòng đời của một HTTP call

Một lần gọi điển hình có thể được chia thành các giai đoạn dưới đây. Không phải request nào cũng thực hiện mọi giai đoạn: kết nối đã được tái sử dụng có thể bỏ qua DNS, TCP connect và TLS handshake; request có thể được gửi qua proxy; HTTP/2 có thể multiplex nhiều stream trên một kết nối.

```mermaid
flowchart TD
    A["Ứng dụng bắt đầu lời gọi"] --> B["Xếp hàng / lập lịch tác vụ"]
    B --> C["Tạo URI, header, xác thực và body"]
    C --> D["Chờ connection pool"]
    D --> E{"Có kết nối phù hợp?"}
    E -->|Có| J["Gửi request trên kết nối tái sử dụng"]
    E -->|Không| F["DNS resolution"]
    F --> G["TCP connect"]
    G --> H["TLS handshake nếu dùng HTTPS"]
    H --> I["Thiết lập protocol / proxy nếu cần"]
    I --> J
    J --> K["Server / gateway tiếp nhận và xử lý"]
    K --> L["Nhận response headers: TTFB"]
    L --> M["Đọc toàn bộ response body"]
    M --> N["Decode / deserialize"]
    N --> O["Ánh xạ kết quả và kết thúc lời gọi"]
    K -. "timeout / lỗi có thể retry" .-> P["Backoff và lần thử tiếp theo"]
    P -. "tạo một attempt mới" .-> D
```

Trong thực tế, các giai đoạn có thể chồng lấp hoặc bị ẩn bên trong thư viện HTTP. Sơ đồ giúp đặt câu hỏi và tổ chức quan sát; nó không khẳng định mọi HTTP client đều phát ra một sự kiện riêng cho từng bước.

### 2.1. Xếp hàng và lập lịch ở phía ứng dụng

Trước khi thư viện HTTP gửi byte nào, công việc có thể phải chờ:

- Thread pool của ứng dụng hết worker.
- Event loop đang bận vì có tác vụ blocking hoặc xử lý CPU lâu.
- Hàng đợi nội bộ của ứng dụng hoặc giới hạn concurrency chưa cho phép bắt đầu call.
- Một semaphore/bulkhead giới hạn số lời gọi đồng thời.

Thời gian này thuộc **queueing/scheduling delay**. Nó có thể làm request chậm dù connection pool và server đều khỏe. Nếu chỉ đo từ thời điểm client bắt đầu gửi request xuống transport, độ trễ ở hàng đợi phía ứng dụng sẽ bị bỏ sót.

Với ứng dụng reactive, không nên chạy thao tác blocking trên event loop. Với ứng dụng blocking, cần giới hạn worker và hàng đợi có chủ đích để tránh giữ request vô thời hạn.

### 2.2. Chuẩn bị request

Client tạo URI, encode path/query parameter, thêm header, lấy token xác thực, chạy interceptor/filter và serialize body.

Các việc này có thể tiêu tốn CPU hoặc chờ một thành phần khác. Ví dụ, lấy token từ một dịch vụ xác thực hoặc serialize một payload lớn có thể kéo dài thời gian trước khi request được gửi.

Nên phân biệt:

- **Thời gian chuẩn bị request:** tính từ lúc bắt đầu xử lý lời gọi đến khi request sẵn sàng gửi.
- **Thời gian transport:** bắt đầu khi HTTP client thực sự thực hiện trao đổi mạng.
- **Thời gian nghiệp vụ:** có thể bao gồm cả xử lý trước và sau transport.

Nếu muốn tìm độ trễ mà người dùng cảm nhận, hãy đo toàn bộ từ lúc bắt đầu thao tác nghiệp vụ. Nếu muốn chẩn đoán mạng, cần thêm span/metric ở tầng transport.

### 2.3. Chờ connection pool

HTTP client thường giữ và tái sử dụng kết nối. Khi số kết nối phù hợp đã được sử dụng hết, request mới phải đợi một kết nối rảnh. Thời gian đợi này thường được gọi là **pool acquisition time**, **connection lease time** hoặc pending acquire time tùy thư viện.

Dấu hiệu pool bị nghẽn:

- Độ trễ tăng khi concurrency tăng, dù thời gian xử lý phía server không đổi.
- Số kết nối đang sử dụng chạm giới hạn.
- Hàng đợi acquire tăng hoặc xuất hiện pool-acquire timeout.
- Tăng số worker không cải thiện throughput vì mọi worker đều chờ kết nối.

Cần phân biệt **pool acquisition timeout** với **connect timeout**. Timeout đầu tiên giới hạn việc đợi một kết nối sẵn có trong pool; timeout thứ hai giới hạn việc tạo kết nối mạng mới. Một request có thể hết thời gian chờ pool trước khi bắt đầu DNS hoặc TCP.

### 2.4. DNS resolution

Khi cần mở kết nối đến host, client hoặc hệ điều hành phải phân giải tên miền thành địa chỉ IP. DNS có thể chậm do resolver, cache miss, cấu hình mạng, DNS server hoặc sự cố phân giải.

DNS thường không chạy lại ở mọi request: kết nối được tái sử dụng không cần phân giải lại tên cho mỗi lần gọi. DNS cache và cách resolver hoạt động phụ thuộc JVM, hệ điều hành và HTTP transport.

Không phải client nào cũng cung cấp một tùy chọn DNS timeout độc lập, dễ cấu hình. Khi nghi ngờ DNS, cần quan sát resolver hoặc dùng công cụ đo mạng phù hợp thay vì suy luận từ connect timeout.

### 2.5. TCP connect

Sau khi có địa chỉ đích, client thiết lập kết nối TCP (trực tiếp hoặc tới proxy). Quá trình có thể chậm vì định tuyến, firewall, packet loss, backlog hoặc host không phản hồi.

Một lỗi “connection refused” thường cho biết đích chủ động từ chối kết nối; timeout kết nối thường cho biết quá trình thiết lập không hoàn thành trong giới hạn. Hai lỗi này có ý nghĩa vận hành khác nhau.

**Connect timeout** chỉ áp dụng khi cần tạo kết nối mới. Nếu request sử dụng connection đã tồn tại, nó không phản ánh thời gian request chờ server trả response.

### 2.6. TLS handshake

Với HTTPS, client và server (hoặc proxy TLS tương ứng) thương lượng phiên TLS, xác minh chứng chỉ và thiết lập khóa mã hóa. Quá trình này có thể tốn thêm thời gian CPU và round trip mạng.

Nguyên nhân chậm hoặc lỗi có thể gồm:

- Kết nối mới thường xuyên do keep-alive/pooling không hiệu quả.
- Chuỗi chứng chỉ, trust store hoặc kiểm tra chứng chỉ có vấn đề.
- TLS version/cipher không tương thích.
- Proxy hoặc middlebox can thiệp.
- Tải CPU cao ở client/server.

Kết nối được tái sử dụng có thể tránh handshake mới. Một số transport hỗ trợ session resumption; tác động cụ thể phụ thuộc TLS stack. Không nên vô hiệu hóa xác minh chứng chỉ để “giảm timeout”.

### 2.7. Gửi request và upload body

Sau khi có kết nối, client gửi request line/headers (theo HTTP version) và body nếu có. Request lớn, upload chậm, client đọc dữ liệu nguồn chậm hoặc backpressure có thể làm giai đoạn này kéo dài.

Đối với POST/PUT/PATCH, cần xác định body có thể được gửi lại hay không trước khi bật retry. Một stream đã tiêu thụ có thể không replay được. Ngoài ra, khi client timeout hoặc kết nối bị cắt, server có thể đã nhận và xử lý một phần hoặc toàn bộ request.

### 2.8. Server, gateway và các dịch vụ phía sau

Sau khi request tới đích, thời gian phản hồi có thể gồm:

- Gateway/load balancer tiếp nhận và định tuyến.
- Hàng đợi hoặc giới hạn concurrency ở server.
- Xác thực, phân quyền và kiểm tra dữ liệu.
- Logic nghiệp vụ.
- Truy vấn database/cache hoặc gọi tiếp dịch vụ khác.
- Serialize response và ghi response headers/body.

Client thường không thể nhìn trực tiếp từng bước server nếu không có tracing xuyên suốt. Distributed trace giúp nối span outbound HTTP ở client với span inbound HTTP ở server và các thao tác tiếp theo, khi trace context được truyền và hệ thống có instrumentation.

### 2.9. Nhận response headers và TTFB

**Time to First Byte (TTFB)** trong quan sát HTTP client thường được dùng để mô tả khoảng thời gian từ lúc bắt đầu trao đổi đến khi nhận được byte phản hồi đầu tiên hoặc response headers, tùy cách công cụ định nghĩa.

TTFB lớn có thể đến từ network round trip, server queue, xử lý nghiệp vụ, upstream phụ thuộc hoặc gateway. TTFB nhỏ không bảo đảm toàn bộ response nhanh: server có thể gửi header ngay rồi truyền body rất chậm.

Khi so sánh TTFB giữa công cụ, phải kiểm tra điểm bắt đầu/kết thúc đo. Một công cụ có thể bắt đầu từ lúc mở socket, công cụ khác bắt đầu từ lúc gọi API; hai con số không nhất thiết tương đương.

### 2.10. Đọc response body

Sau headers, client phải đọc body. Thời gian tải phụ thuộc kích thước payload, băng thông, packet loss, server streaming, tốc độ tiêu thụ dữ liệu và backpressure.

Cần phân biệt:

- **Headers received:** client đã biết status code và headers.
- **Body complete:** toàn bộ body đã được đọc.
- **Body consumed:** ứng dụng đã tiêu thụ stream; với reactive stream, thời điểm này có thể phụ thuộc subscriber.

Một response có thể trả headers nhanh nhưng body không bao giờ hoàn tất. Read/response timeout và total deadline phải phản ánh hành vi mong muốn đối với body, đặc biệt khi dùng streaming.

### 2.11. Decode và xử lý sau HTTP

Client chuyển bytes thành dữ liệu ứng dụng: giải nén nếu có, chọn message converter, parse JSON/XML, kiểm tra schema và ánh xạ DTO. Sau đó code nghiệp vụ có thể kiểm tra dữ liệu, ghi database hoặc tạo response mới.

Đây là phần quan trọng của độ trễ đầu-cuối nhưng không phải lúc nào cũng được tính trong metric HTTP transport. Ví dụ một API trả 200 nhanh nhưng JSON 20 MB mất nhiều thời gian parse; dashboard chỉ hiển thị thời gian chờ headers sẽ không phản ánh trải nghiệm thật.

## 3. Những khái niệm thời gian cần phân biệt

| Chỉ số | Đo khoảng nào? | Trả lời câu hỏi |
|---|---|---|
| Queue/scheduling delay | Ứng dụng chờ worker, semaphore hoặc lượt thực thi | Công việc có được bắt đầu kịp lúc không? |
| Pool acquisition time | Chờ lấy connection từ pool | Có đủ kết nối rảnh không? |
| DNS duration | Phân giải hostname | Resolver có chậm không? |
| Connect duration | Thiết lập TCP connection mới | Có kết nối được tới peer không? |
| TLS handshake duration | Thương lượng TLS trên kết nối mới | HTTPS handshake có chậm không? |
| Request write/upload duration | Gửi headers/body | Payload có lớn hoặc nguồn upload có chậm không? |
| TTFB | Từ mốc bắt đầu được định nghĩa đến byte/headers phản hồi đầu tiên | Bao lâu mới có phản hồi đầu tiên? |
| Response body duration | Đọc hết body | Server/network truyền nội dung có chậm không? |
| Decode duration | Parse bytes thành đối tượng | CPU/serializer có là nút thắt không? |
| Client call duration | Từ lúc gọi client đến lúc hoàn tất theo định nghĩa instrumentation | HTTP client call mất bao lâu? |
| End-to-end duration | Từ lúc bắt đầu thao tác nghiệp vụ đến khi kết quả sẵn sàng | Người dùng hoặc caller phải đợi bao lâu? |

Không nên so sánh hai metric cùng tên nếu chúng có mốc đo khác nhau. Tên metric, đơn vị, điểm bắt đầu, điểm kết thúc và việc có tính retry/body decode hay không cần được ghi rõ.

### 3.1. Tổng thời gian của một lần thử

Với một lần thử tuần tự, có thể hình dung:

\[
T_{\text{attempt}} =
T_{\text{queue}} +
T_{\text{prepare}} +
T_{\text{pool}} +
T_{\text{DNS}} +
T_{\text{connect}} +
T_{\text{TLS}} +
T_{\text{upload}} +
T_{\text{remote}} +
T_{\text{download}} +
T_{\text{decode}}
\]

Đây là mô hình phân rã để suy luận. Một số client gộp nhiều giai đoạn vào cùng một timer; một số bước không xảy ra khi tái sử dụng kết nối. Với fan-out song song, thời gian tổng thường do nhánh hoàn thành chậm nhất quyết định, không phải tổng thời gian tất cả nhánh.

### 3.2. Tổng thời gian có retry

Nếu một call thử nhiều lần:

\[
T_{\text{call}} =
\sum_{i=1}^{n} T_{\text{attempt},i}
+
\sum_{i=1}^{n-1} T_{\text{backoff},i}
+
T_{\text{caller-overhead}}
\]

Retry làm tăng thời gian và tải. Một dashboard chỉ hiển thị thời gian của lần thử cuối sẽ đánh giá thấp thời gian caller đã chờ. Nên quan sát cả tổng thời gian call, số attempt, thời gian từng attempt và thời gian backoff.

## 4. Đặt timeout theo từng tầng

Timeout là giới hạn chờ cho một hoạt động cụ thể. Một cấu hình đáng tin cậy thường phối hợp nhiều giới hạn:

| Loại timeout | Giới hạn | Khi hết hạn thường có nghĩa |
|---|---|---|
| Application queue/admission timeout | Chờ được cấp quyền chạy hoặc worker | Ứng dụng quá tải hoặc giới hạn concurrency |
| Pool acquisition timeout | Chờ kết nối rảnh | Pool đầy hoặc kết nối bị giữ quá lâu |
| DNS timeout | Chờ phân giải tên | Resolver hoặc đường DNS có vấn đề |
| Connect timeout | Thiết lập kết nối TCP | Không tạo được kết nối trong thời gian cho phép |
| TLS handshake timeout | Hoàn thành TLS handshake | Bắt tay TLS hoặc đường mạng chậm |
| Response/read timeout | Chờ dữ liệu phản hồi theo semantics transport | Peer không gửi dữ liệu kịp hoặc body bị ngưng |
| Request/overall timeout | Hoàn thành request theo phạm vi client quy định | Tổng trao đổi đã vượt giới hạn |
| Business deadline | Hoàn tất toàn bộ thao tác nghiệp vụ | Không còn ngân sách thời gian để tiếp tục |

Không phải mọi thư viện đều có một cấu hình riêng cho tất cả dòng trong bảng. Ví dụ, DNS hoặc TLS timeout có thể không được phơi bày thành API độc lập; cần đọc tài liệu của transport đang dùng và kiểm chứng bằng test.

### 4.1. Timeout từng giai đoạn và deadline tổng

Timeout từng giai đoạn giúp phát hiện nguyên nhân. **Deadline tổng** bảo đảm toàn bộ công việc không vượt ngân sách caller cho phép.

Ví dụ một thao tác nghiệp vụ có deadline 2.5 giây. Nhóm có thể phân bổ ngân sách mục tiêu như sau:

| Thành phần | Ngân sách minh họa |
|---|---:|
| Queue/admission | 100 ms |
| Pool acquisition | 150 ms |
| DNS + TCP + TLS nếu cần kết nối mới | 450 ms |
| Server response + body transfer | 1,500 ms |
| Decode và ánh xạ kết quả | 150 ms |
| Phần dự phòng | 150 ms |
| **Tổng** | **2,500 ms** |

Các con số chỉ minh họa cách chia ngân sách, không phải giá trị mặc định. Nếu có retry, phải dành ngân sách cho attempt tiếp theo và backoff; không thể cấp lại toàn bộ 2.5 giây cho mỗi lần thử. Nếu kết nối được tái sử dụng, phần DNS/connect/TLS có thể không phát sinh trong attempt đó.

Deadline cần được truyền xuống các lời gọi con dưới dạng **thời gian còn lại**, nếu kiến trúc hỗ trợ. Một downstream không nên tiếp tục làm việc sau khi caller đã hết thời gian chờ, trừ khi có yêu cầu nghiệp vụ rõ ràng. HTTP không có một header timeout tổng phổ quát mà mọi server/client tự động tuân theo; nếu hệ thống dùng header nội bộ để truyền deadline, phải định nghĩa và xác thực hợp đồng đó.

### 4.2. Timeout không đồng nghĩa request chưa được xử lý

Client timeout chỉ cho biết client không hoàn tất trao đổi trong ngân sách. Nó **không chứng minh** server chưa nhận hoặc chưa thực hiện thao tác.

Ví dụ: client gửi `POST /payments`, server ghi nhận thanh toán, nhưng response bị mất trên đường về. Client timeout và retry POST có thể tạo tác động lặp nếu server không hỗ trợ idempotency.

Vì vậy:

- Với thao tác ghi, xác định idempotency key hoặc cơ chế chống xử lý trùng.
- Ghi nhận trạng thái không chắc chắn khi kết nối bị ngắt sau lúc gửi request.
- Không chuyển mọi timeout thành lỗi “server chưa thực hiện”.
- Thiết kế đối soát hoặc truy vấn trạng thái cho nghiệp vụ có tác động không thể lặp.

### 4.3. Timeout và cancellation

Khi timeout xảy ra, client thường cố hủy công việc hoặc đóng/hủy stream liên quan. Việc hủy có hiệu lực đến đâu phụ thuộc transport, trạng thái request và server. Server có thể vẫn tiếp tục xử lý nếu đã nhận request và không nhận được tín hiệu hủy.

Trong reactive flow, cancellation là tín hiệu tới upstream publisher. Nó không phải bảo đảm giao dịch ở hệ thống từ xa được rollback. Cần theo dõi cancellation, timeout và lỗi mạng riêng biệt khi chúng có ý nghĩa vận hành khác nhau.

## 5. Cấu hình timeout trong các HTTP client phổ biến

### 5.1. JDK HttpClient

JDK HttpClient cung cấp hai giới hạn thường dùng:

- `HttpClient.Builder.connectTimeout(...)`: giới hạn thời gian thiết lập kết nối mới.
- `HttpRequest.Builder.timeout(...)`: giới hạn thời gian request theo semantics của JDK HttpClient; khi vượt giới hạn, request có thể kết thúc với `HttpTimeoutException`.

Ví dụ:

```java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(400))
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://catalog.example/api/books/b-42"))
    .timeout(Duration.ofSeconds(2))
    .header("Accept", "application/json")
    .GET()
    .build();

long started = System.nanoTime();

try {
    HttpResponse<String> response =
        client.send(request, HttpResponse.BodyHandlers.ofString());

    long elapsedNanos = System.nanoTime() - started;
    System.out.printf(
        "status=%d durationMs=%.1f%n",
        response.statusCode(),
        elapsedNanos / 1_000_000.0
    );
} catch (HttpTimeoutException ex) {
    long elapsedNanos = System.nanoTime() - started;
    // Ghi nhận timeout và thời gian đã trôi qua.
    System.out.printf("timeout after %.1f ms%n",
        elapsedNanos / 1_000_000.0);
}
```

Ví dụ dùng `BodyHandlers.ofString()`, nên thời điểm `send()` trả về là sau khi body được nhận và chuyển thành String. Với body handler dạng streaming, thời điểm nhận headers và thời điểm ứng dụng tiêu thụ hết body có thể khác nhau; cần đo riêng theo mục tiêu.

`HttpRequest.timeout` không phải API để cấu hình riêng pool acquire, DNS, TLS, upload và read timeout. JDK HttpClient quản lý connection reuse/pooling bên trong; không nên giả định có thể đặt mọi giới hạn transport bằng một phương thức. Hãy kiểm tra tài liệu JDK đang chạy, đặc biệt khi dùng async hoặc body streaming.

### 5.2. Spring RestClient và request factory

`RestClient` là API đồng bộ; timeout và quản lý kết nối do `ClientHttpRequestFactory` cùng HTTP transport bên dưới quyết định. Một ứng dụng có thể dùng JDK HttpClient thông qua `JdkClientHttpRequestFactory`, hoặc chọn Apache HttpComponents để có cấu hình pool/transport phù hợp.

Ví dụ minh họa sử dụng JDK HttpClient làm transport:

```java
HttpClient jdkClient = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(400))
    .build();

JdkClientHttpRequestFactory requestFactory =
    new JdkClientHttpRequestFactory(jdkClient);

requestFactory.setReadTimeout(Duration.ofSeconds(2));

RestClient catalogClient = RestClient.builder()
    .baseUrl("https://catalog.example")
    .requestFactory(requestFactory)
    .build();
```

Cần kiểm tra phiên bản Spring Framework cụ thể để xác nhận API và cách `readTimeout` được ánh xạ vào JDK request. Với Apache HttpComponents, cần cấu hình riêng thời gian chờ lấy kết nối từ pool, connect timeout và response timeout theo API của phiên bản HttpComponents đang dùng. Tên thuộc tính và kiểu timeout có thể thay đổi theo phiên bản.

Không nên tạo một `RestClient` hoặc request factory mới cho từng request. Hãy quản lý client theo vòng đời ứng dụng và dùng chung cấu hình đã kiểm chứng.

### 5.3. Spring WebClient với Reactor Netty

Với Reactor Netty, có thể cấu hình giới hạn chờ pool, TCP connect và response read ở connector. Sau đó dùng Reactor `timeout` để đặt deadline cho publisher.

```java
ConnectionProvider pool = ConnectionProvider.builder("catalog-pool")
    .maxConnections(100)
    .pendingAcquireTimeout(Duration.ofMillis(200))
    .build();

reactor.netty.http.client.HttpClient transport =
    reactor.netty.http.client.HttpClient.create(pool)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 400)
        .responseTimeout(Duration.ofSeconds(2));

WebClient catalogClient = WebClient.builder()
    .baseUrl("https://catalog.example")
    .clientConnector(new ReactorClientHttpConnector(transport))
    .build();

Mono<BookDto> book = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .bodyToMono(BookDto.class)
    .timeout(Duration.ofMillis(2500));
```

Ví dụ lược bỏ import và xử lý exception. `pendingAcquireTimeout` giới hạn thời gian đợi connection pool; `CONNECT_TIMEOUT_MILLIS` giới hạn kết nối TCP mới; `responseTimeout` là giới hạn đọc response theo semantics Reactor Netty; toán tử Reactor `timeout` giới hạn thời gian publisher không hoàn thành theo vị trí được đặt trong pipeline.

Các timeout có thể cùng tác động. Cần xác định rõ deadline tổng bắt đầu ở đâu và pipeline có bao gồm decode hay không. Với `Flux` streaming dài hạn như SSE, một timeout tổng ngắn có thể hủy một stream đang hoạt động bình thường; khi đó cần chính sách timeout theo khoảng không có dữ liệu (inactivity) hoặc heartbeat phù hợp với giao thức.

## 6. Đo độ trễ bằng đồng hồ phù hợp

### 6.1. Dùng monotonic clock cho thời lượng

Để đo khoảng thời gian trong cùng tiến trình Java, dùng `System.nanoTime()`:

```java
long started = System.nanoTime();

try {
    callRemoteService();
} finally {
    long elapsedNanos = System.nanoTime() - started;
    recordDuration(elapsedNanos);
}
```

`System.nanoTime()` phù hợp để tính chênh lệch thời gian vì nó là đồng hồ đơn điệu cho đo duration. Không dùng `System.currentTimeMillis()` để tính thời lượng chính xác: đồng hồ hệ thống có thể được đồng bộ hoặc điều chỉnh.

Timestamp dạng wall clock vẫn hữu ích để ghi sự kiện và đối chiếu log giữa hệ thống, nhưng không nên dùng chênh lệch hai wall-clock timestamp ở hai máy làm phép đo latency chính xác nếu chưa xử lý sai lệch đồng hồ.

### 6.2. Đo ở nhiều ranh giới

Một cách thực tế là ghi lại các mốc sau:

| Mốc | Ý nghĩa |
|---|---|
| `operation.started` | Bắt đầu thao tác nghiệp vụ |
| `http.call.started` | Bắt đầu gọi HTTP client |
| `http.response.headers` | Đã nhận response headers |
| `http.response.body.completed` | Đã đọc xong body |
| `http.decode.completed` | Đã parse/deserialize xong |
| `operation.completed` | Thao tác nghiệp vụ hoàn tất |

Từ các mốc này có thể tính:

- `http.client.duration`: từ lúc gọi client đến lúc client hoàn tất theo định nghĩa đã chọn.
- `time_to_first_response`: từ lúc gọi client đến lúc nhận headers/byte đầu tiên.
- `response_body.duration`: từ lúc nhận headers đến khi body hoàn tất.
- `decode.duration`: từ khi có bytes/body đến khi có đối tượng ứng dụng.
- `operation.duration`: từ lúc bắt đầu đến lúc hoàn tất nghiệp vụ.

Không phải API client nào cũng cho phép lấy chính xác từng mốc mà không can thiệp transport. Nếu chỉ có tổng thời gian HTTP client, hãy đặt tên metric đúng với phạm vi đo thay vì gán nhãn đó là DNS, TTFB hay server processing.

### 6.3. Dùng histogram và phân vị

Độ trễ không nên chỉ được biểu diễn bằng trung bình. Trung bình có thể che khuất một nhóm nhỏ request rất chậm.

Các phân vị thường hữu ích:

- **p50:** mức điển hình ở giữa phân phối.
- **p95:** 95% request hoàn tất trong hoặc dưới thời gian này.
- **p99:** thể hiện phần đuôi chậm, thường quan trọng với hệ thống có tải cao.
- **max:** hữu ích để tìm sự kiện bất thường nhưng nhạy với mẫu nhỏ.

Nên theo dõi histogram theo từng upstream và operation có tập giá trị hữu hạn. Kết hợp latency với throughput, error rate, timeout count, retry count, active/pending connections và saturation để phân biệt nguyên nhân.

### 6.4. Tránh metric cardinality cao

Không dùng các giá trị có thể thay đổi theo từng request làm metric label:

- URL đầy đủ chứa ID người dùng hoặc ID đơn hàng.
- Query string tùy ý.
- Correlation ID, trace ID hoặc user ID.
- Exception message có nội dung động.

Ưu tiên các nhãn có tập giá trị hữu hạn như HTTP method, route template, tên dịch vụ đích, status class hoặc nhóm lỗi. Trace ID nên nằm trong trace/log để liên kết sự kiện, không dùng làm nhãn metric.

## 7. Quan sát bằng logs, metrics và distributed tracing

Ba loại dữ liệu quan sát bổ sung cho nhau:

| Loại | Dùng để trả lời | Nội dung nên có |
|---|---|---|
| Logs | Một request cụ thể đã gặp chuyện gì? | Correlation/trace ID, upstream, method, route template, status hoặc nhóm lỗi, attempt, duration |
| Metrics | Vấn đề xảy ra thường xuyên đến mức nào? | Latency histogram, request rate, error/timeout/retry count, pool utilization |
| Traces | Thời gian nằm ở service/span nào trong một luồng? | Span inbound/outbound, dependency call, database, gateway, thời gian từng span |

### 7.1. HTTP client span

Một outbound HTTP span thường nên ghi nhận thông tin đủ để xác định:

- HTTP method.
- Đích/upstream service hoặc server address theo chính sách telemetry.
- Route template, không phải URL có dữ liệu nhạy cảm.
- Status code nếu có response.
- Kết quả lỗi/timeout và exception type phù hợp.
- Thời gian span và liên kết trace context.

W3C Trace Context thường dùng `traceparent` và có thể dùng `tracestate` để truyền ngữ cảnh trace. Chỉ truyền các header tracing theo chính sách của tổ chức; không đưa access token, cookie hoặc dữ liệu cá nhân vào baggage hay span attribute.

### 7.2. Phân biệt client duration và server duration

Ví dụ một trace cho thấy:

- Outbound span từ service A đến service B: 1.8 giây.
- Inbound span của service B: 1.2 giây.
- Phần chênh lệch có thể bao gồm network, proxy, queue ở các lớp không được instrument, hoặc khác biệt mốc đo.

Không nên kết luận ngay rằng 600 ms là “network latency”. Có thể có span chưa được ghi nhận hoặc cách bắt đầu/kết thúc span khác nhau. Cần kiểm tra toàn bộ trace và metric transport trước khi quy trách nhiệm.

### 7.3. Instrumentation tự động không phải lúc nào cũng có đủ chi tiết

Spring/Micrometer Observation và OpenTelemetry instrumentation có thể tự động tạo HTTP client observation/span và metric tổng thời gian. Tuy nhiên, DNS, pool wait, TCP connect, TLS handshake, TTFB và body transfer có thể cần hook hoặc metric riêng của connector.

Khi cần chẩn đoán sâu, bổ sung instrumentation ở đúng tầng thay vì suy ra từng giai đoạn từ một con số tổng. Tránh log body hoặc header nhạy cảm chỉ để tăng chi tiết quan sát.

## 8. Đọc dấu hiệu để khoanh vùng sự cố

| Dấu hiệu quan sát | Nhóm nguyên nhân cần kiểm tra | Bước xác minh |
|---|---|---|
| Pool pending tăng, pool acquire timeout | Pool nhỏ, response body không được tiêu thụ/đóng, request giữ connection lâu | Kiểm tra active/idle/pending, body lifecycle và giới hạn concurrency |
| DNS duration tăng hoặc phân giải thất bại | DNS resolver, cache, cấu hình mạng | So sánh phân giải từ host/container, kiểm tra resolver và cache |
| Connect timeout tăng | Định tuyến, firewall, đích không phản hồi, backlog | Kiểm tra TCP tới đúng host/port, network path và server listener |
| TLS handshake chậm/lỗi | Chứng chỉ, trust store, proxy, TLS negotiation, CPU | Kiểm tra certificate chain, TLS logs và handshake duration |
| TTFB cao, body ngắn | Server queue/processing, gateway hoặc downstream | Dùng distributed trace và server-side latency |
| TTFB thấp, body duration cao | Payload lớn, bandwidth, streaming chậm, server flush chậm | Đo kích thước body, tốc độ đọc và thời gian giữa các chunk |
| HTTP 5xx tăng | Lỗi ứng dụng/upstream/gateway | Đối chiếu status, server logs và trace |
| Timeout tăng nhưng server log vẫn có giao dịch thành công | Response chậm/mất hoặc client deadline quá ngắn | Đối soát nghiệp vụ, idempotency và trace |
| Latency tăng khi concurrency tăng, CPU thấp | Pool/queue/network saturation | Kiểm tra pool wait, active connection và giới hạn concurrency |
| Decode duration tăng, TTFB ổn định | Payload lớn, JSON parsing, converter hoặc CPU | Profile CPU, đo payload size và parse duration |

Một nguyên tắc hữu ích: **đừng gọi mọi lỗi không nhận được response là HTTP 5xx**. DNS failure, TCP connect timeout, TLS failure, pool acquisition timeout và read timeout thường không có status code HTTP. Hãy lưu chúng thành nhóm lỗi transport phù hợp.

## 9. Kiểm thử từng giai đoạn và tình huống mạng bất thường

Kiểm thử một endpoint trả 200 ngay lập tức chỉ chứng minh happy path. Để kiểm chứng timeout và đo lường, cần mô phỏng các hành vi khác nhau.

| Kịch bản kiểm thử | Cách mô phỏng | Điều cần xác minh |
|---|---|---|
| Pool cạn | Giới hạn pool nhỏ, giữ một số response chưa hoàn tất, gửi thêm request đồng thời | Pending acquire tăng và pool timeout xảy ra đúng |
| DNS lỗi/chậm | Dùng resolver/test environment có thể kiểm soát hoặc host không phân giải được | Lỗi DNS được phân loại riêng; không nhầm thành HTTP status |
| TCP từ chối | Gọi port không có listener trong môi trường test | Connect failure được ghi nhận |
| TCP không phản hồi | Dùng network fault injection/firewall ở môi trường cô lập | Connect timeout và deadline tổng có hiệu lực |
| TLS certificate không hợp lệ | HTTPS test server với chứng chỉ không được trust | Client từ chối handshake; không tắt xác minh TLS để test pass |
| Server chậm trước headers | Stub server trì hoãn gửi response headers | TTFB/response timeout phản ánh độ trễ |
| Headers nhanh, body chậm | Gửi headers rồi chia body thành nhiều chunk có delay | Đo riêng thời gian nhận headers và body completion |
| Body lớn | Trả payload lớn có kiểm soát | Đo transfer và decode, kiểm tra giới hạn bộ nhớ |
| Reset giữa body | Ngắt socket sau một phần response | Body read thất bại; không coi response là đầy đủ |
| 429/503 | Trả status và `Retry-After` phù hợp | Retry đúng policy, số attempt và tổng deadline |
| Server xử lý xong nhưng response bị mất | Server ghi nhận thao tác rồi cắt kết nối trước khi trả kết quả | Client không retry thao tác ghi thiếu idempotency |
| Tải đồng thời cao | Tăng dần concurrency và giữ payload/tốc độ cố định | Tìm điểm bão hòa pool, latency tail và error rate |

Các công cụ như WireMock, MockWebServer hoặc proxy fault-injection có thể giúp tạo response delay, throttling và disconnect. Một mock in-memory không mô phỏng đầy đủ DNS, TCP, TLS hoặc packet loss; cần test ở tầng mạng thích hợp cho các tình huống đó.

### 9.1. Kiểm thử timeout phải kiểm tra cả thời gian và loại lỗi

Một test tốt không chỉ assert rằng “có exception”. Nó cần kiểm tra:

1. Exception hoặc nhóm lỗi đúng (pool acquire, connect, response/read, total deadline).
2. Thời gian kết thúc nằm trong khoảng hợp lý quanh timeout đã cấu hình, có tính đến sai số scheduler.
3. Request/attempt count đúng, không có retry ngoài dự kiến.
4. Response body/connection được giải phóng đúng để pool không bị rò.
5. Metric, trace và log ghi đúng outcome.
6. Với thao tác ghi, server không bị xử lý lặp hoặc test chứng minh cơ chế idempotency hoạt động.

Không nên assert duration bằng một giá trị mili giây chính xác tuyệt đối; CI, scheduler và môi trường mạng có độ dao động. Hãy dùng một khoảng cho phép và test policy một cách xác định.

## 10. Ví dụ phân tích một lời gọi chậm

Giả sử dashboard cho thấy thao tác đọc thông tin sản phẩm p95 tăng từ 350 ms lên 2.2 giây. Trước khi thay timeout, kiểm tra các tín hiệu:

- `http.client.duration` tăng.
- TTFB tăng lên 1.9 giây.
- Response body duration vẫn khoảng 80 ms.
- Pool pending gần 0, connect failure không tăng.
- Trace cho thấy inbound span ở dịch vụ catalog kéo dài khoảng 1.7 giây.

Các dấu hiệu này gợi ý thời gian chủ yếu nằm trước response headers và trong xử lý phía dịch vụ catalog hoặc dependency của nó. Tăng pool hoặc giảm connect timeout không giải quyết đúng nguyên nhân. Bước tiếp theo là mở trace phía catalog, xem server queue, database và outbound dependency.

Một tình huống khác: TTFB chỉ 100 ms nhưng body duration tăng lên 1.8 giây; body có kích thước lớn hơn trước. Khi đó cần kiểm tra kích thước payload, streaming, băng thông và thời gian deserialize. Chỉ nhìn TTFB sẽ bỏ qua phần chậm chính.

## 11. Quy trình thực hành khi một HTTP call chậm

Thực hiện theo thứ tự để tránh đổi timeout theo cảm tính:

1. **Xác định ranh giới đo.** Call duration bắt đầu ở đâu, kết thúc ở đâu; có bao gồm queue, retry, body decode và business mapping không?
2. **Xem phân phối.** p50/p95/p99, request rate, status/error rate và thời điểm bắt đầu tăng.
3. **Kiểm tra retry.** Số attempt, backoff và tổng thời gian chờ; phân biệt attempt chậm với nhiều attempt.
4. **Kiểm tra pool.** Active/idle/pending, acquire duration, pool timeout và body lifecycle.
5. **Tách TTFB khỏi body.** Xác định server chậm trước headers hay truyền body chậm.
6. **Mở trace.** Theo dõi gateway, server, database và downstream dependency.
7. **Đối chiếu tầng mạng.** Khi có bằng chứng, kiểm tra DNS, TCP, TLS và packet-level behavior.
8. **Điều chỉnh timeout theo deadline.** Chọn giới hạn ở đúng tầng, dành ngân sách cho decode và retry nếu có.
9. **Kiểm thử lại.** Mô phỏng chậm, reset, pool saturation và tải đồng thời; xác nhận cả hành vi lẫn telemetry.

## 12. Những sai lầm thường gặp

- **Dùng connect timeout như timeout tổng.** Request có thể đã kết nối thành công nhưng chờ server vô hạn nếu không có giới hạn khác.
- **Cho rằng mọi request đều có DNS/TCP/TLS.** Connection reuse và HTTP/2 multiplexing có thể bỏ qua các bước thiết lập mới.
- **Chỉ đo đến response headers.** Body có thể truyền chậm hoặc không bao giờ hoàn tất.
- **Dùng wall clock để đo duration.** Đồng hồ hệ thống thay đổi có thể làm phép đo sai.
- **Chỉ xem latency trung bình.** p95/p99 và histogram cho thấy phần đuôi mà trung bình che khuất.
- **Gọi pool timeout là connect timeout.** Hai sự cố cần kiểm tra hai tài nguyên khác nhau.
- **Tăng pool ngay khi latency tăng.** Nếu downstream đang quá tải, mở thêm kết nối có thể làm tình hình tệ hơn.
- **Retry sau mọi timeout.** Timeout không cho biết server chưa thực hiện tác vụ.
- **Đặt timeout ngắn cho stream dài hạn.** Deadline tổng có thể hủy stream hợp lệ; cần timeout theo inactivity/heartbeat nếu phù hợp.
- **Ghi URL/token/body đầy đủ vào metric hoặc log.** Có thể làm lộ dữ liệu và tăng cardinality.

## 13. Checklist thiết kế và vận hành

Trước khi đưa HTTP client vào production, xác nhận:

- [ ] Đã xác định các giai đoạn có thể phát sinh trong đường đi của request.
- [ ] Đã phân biệt queue delay, pool acquire, DNS, connect, TLS, TTFB, body read và decode.
- [ ] Đã cấu hình timeout ở các tầng transport có hỗ trợ.
- [ ] Đã có deadline tổng phù hợp với ngân sách caller.
- [ ] Timeout của attempt và backoff không vượt deadline tổng.
- [ ] Request ghi có idempotency/đối soát khi kết quả không chắc chắn.
- [ ] Connection pool có giới hạn, metric active/pending và timeout acquire.
- [ ] Đã đo call duration bằng monotonic clock hoặc instrumentation chuẩn.
- [ ] Có histogram và p50/p95/p99 theo upstream/route template.
- [ ] Logs, metrics và traces không chứa secret hoặc nhãn có cardinality cao.
- [ ] Đã kiểm thử pool exhaustion, DNS/TCP/TLS failure, slow headers, slow body và connection reset.
- [ ] Đã xác minh cancellation và giải phóng response body/connection.

## 14. Câu hỏi tự kiểm tra

1. Một request mất 2 giây trước khi nhận response headers, nhưng body được tải trong 40 ms. Bạn cần xem những span/metric nào để phân biệt server processing với DNS, pool wait và connect?
2. Vì sao connect timeout không bảo vệ ứng dụng khỏi một server đã nhận kết nối nhưng không trả response?
3. Một response có TTFB 80 ms nhưng body hoàn tất sau 3 giây. Những chỉ số nào cần tách riêng để tìm nguyên nhân?
4. Pool acquire timeout và TCP connect timeout khác nhau ở điểm nào? Nêu một dấu hiệu cho từng loại.
5. Khi một POST bị timeout sau khi server đã ghi dữ liệu, vì sao retry tự động có thể nguy hiểm? Thiết kế nào giúp bảo vệ nghiệp vụ?
6. Vì sao một `Flux` SSE không nên luôn bị áp một timeout tổng ngắn? Có thể dùng loại giới hạn nào để phát hiện stream bị treo?
7. Nếu metric HTTP client chỉ ghi tổng duration, bạn có thể kết luận DNS hoặc TLS đang chậm không? Cần thêm bằng chứng gì?
8. Khi gọi hai dịch vụ song song bằng fan-out, tổng latency phụ thuộc tổng thời gian hai nhánh hay nhánh chậm hơn? Giải thích.

## 15. Tài liệu tham khảo

- **Java SE — `java.net.http.HttpClient`:** builder, connect timeout, gửi đồng bộ/bất đồng bộ và quản lý response body. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java SE — `HttpRequest.Builder`:** request timeout và cấu hình request. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Spring Framework — REST Clients:** RestClient, RestTemplate, request factory và cấu hình HTTP transport. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — WebClient:** cấu hình WebClient và cách xử lý response reactive. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Reactor Netty — HTTP Client:** connection pool, connect timeout, response timeout và quan sát transport. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Micrometer Observation:** mô hình observation, metrics và tracing trong ứng dụng Spring. https://docs.micrometer.io/micrometer/reference/observation.html
- **OpenTelemetry — HTTP semantic conventions:** thuộc tính và cách mô tả HTTP client/server span, metric. https://opentelemetry.io/docs/specs/semconv/http/

Các API cấu hình timeout thay đổi theo phiên bản JDK, Spring Framework, Reactor Netty và connector. Hãy đối chiếu tài liệu đúng phiên bản dependency trong dự án và kiểm thử hành vi thực tế của transport đang chạy.
