# Content-Length, truyền theo khối và giới hạn của thư viện HTTP client

Khi gửi một HTTP request có body, ứng dụng phải cho bên nhận biết **bao nhiêu byte thuộc về body** và **khi nào body kết thúc**. Trong HTTP/1.1, hai cơ chế thường gặp là trường **Content-Length** và mã hóa truyền tải **Transfer-Encoding: chunked**. Trong HTTP/2 và HTTP/3, body được mang bằng các frame/stream của giao thức, nên cách xác định điểm kết thúc khác HTTP/1.1. Sự khác nhau này ảnh hưởng trực tiếp đến việc gửi JSON, tải tệp, stream dữ liệu, dùng kết nối lâu dài, đặt timeout và xử lý lỗi.

Bài học thuộc chương **Yêu cầu HTTP** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trong phạm vi thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, người học sẽ sử dụng **JDK HttpClient**, **Spring RestClient** và **Spring WebClient** để gửi body có kích thước biết trước hoặc chưa biết trước, đồng thời nhận biết phần việc thư viện tự xử lý. Các quy tắc này phải phối hợp với URI, header, method, xác thực, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường.

Kết thúc bài, bạn cần:

- Hiểu **Content-Length** đo **octet (byte)** của message content ở lớp HTTP, không đo số ký tự Java, kích thước JSON object hay tổng số byte trên đường truyền TCP/TLS.
- Giải thích **chunked transfer coding** và vì sao kích thước từng chunk không phải ranh giới message nghiệp vụ.
- Phân biệt framing trong **HTTP/1.1** với **HTTP/2/HTTP/3**.
- Biết khi nào body publisher, message converter hoặc connector có thể tự xác định độ dài, khi nào phải stream với độ dài chưa biết.
- Tránh lỗi **Content-Length sai**, khai báo đồng thời **Content-Length/Transfer-Encoding**, gửi body không phát lại được và buffer dữ liệu quá lớn.
- Thiết kế và kiểm thử yêu cầu với server/proxy có giới hạn kích thước, không hỗ trợ chunked, ngắt kết nối hoặc phản hồi chậm.

## 1. Vì sao HTTP cần biết ranh giới body?

Hãy xét một kết nối HTTP/1.1 được tái sử dụng để gửi nhiều request. Nếu request thứ nhất có body, bên nhận phải biết byte nào còn thuộc body của request đó và byte nào bắt đầu request kế tiếp. Đọc thiếu có thể làm hỏng nội dung; đọc thừa có thể làm nhầm nội dung thành một request khác.

Ví dụ một request có nội dung ASCII **hello**:

~~~http
POST /messages HTTP/1.1
Host: api.example.com
Content-Type: text/plain; charset=utf-8
Content-Length: 5

hello
~~~

Giá trị **5** đếm năm byte của **hello**, không đếm dòng request, header, dấu xuống dòng phân tách header/body hay dữ liệu TLS bên ngoài. Với kết nối HTTP/1.1, bên nhận dùng thông tin framing để xác định nơi message kết thúc và có thể tiếp tục xử lý kết nối.

Không phải mọi HTTP request đều có body. **GET** thường không gửi body; **POST/PUT/PATCH** thường có, nhưng method không tự quyết định rằng body nhất thiết phải tồn tại hoặc có kích thước cố định. Các cách truyền body còn phụ thuộc phiên bản HTTP, API client và khả năng của upstream.

### 1.1. Đừng nhầm bốn loại kích thước

| Đại lượng | Nó đo gì? | Ví dụ |
| --- | --- | --- |
| **Độ dài chuỗi** | Số đơn vị ký tự theo ngôn ngữ/runtime; Java **String.length()** đếm UTF-16 code unit. | Chuỗi có dấu tiếng Việt có thể chiếm nhiều byte UTF-8 hơn số đơn vị UTF-16. |
| **Content-Length** | Số **octet** của HTTP message content theo ngữ nghĩa trường này. | JSON sau khi được serialize, encode UTF-8 và (nếu có) content-encode. |
| **Kích thước dữ liệu trên wire** | Bao gồm byte framing của HTTP/1.1 chunked, header, frame của HTTP/2, TLS/TCP overhead tùy cách đo. | Thường lớn hơn độ dài body được khai báo. |
| **Kích thước đối tượng sau giải mã** | Dữ liệu mà ứng dụng sử dụng sau giải nén/parse JSON. | Có thể lớn hơn đáng kể so với body nén được truyền. |

**Content-Length không phải giới hạn tài nguyên**. Nó giúp biểu diễn framing và kiểm tra độ dài; ứng dụng vẫn phải áp chính sách kích thước body, giới hạn bộ nhớ, tốc độ nhận dữ liệu và thời hạn xử lý.

## 2. Content-Length: số byte của nội dung, không phải số ký tự

Trong HTTP, **Content-Length** là một giá trị thập phân không âm, chỉ số octet của nội dung message khi được khai báo đúng. Ví dụ:

~~~http
POST /messages HTTP/1.1
Host: api.example.com
Content-Type: text/plain; charset=utf-8
Content-Length: 8

cà phê
~~~

Văn bản **cà phê** có sáu ký tự nhìn thấy nhưng dài **8 byte trong UTF-8**: **c** (1) + **à** (2) + dấu cách (1) + **p** (1) + **h** (1) + **ê** (2). Nếu lập trình viên lấy **String.length() = 6** rồi đặt **Content-Length: 6**, server có thể chỉ đọc sáu byte, nhận body thiếu hoặc làm sai ranh giới request.

Trong Java, hãy tính byte thực sau khi chọn charset:

~~~java
import java.nio.charset.StandardCharsets;

String text = "cà phê";
byte[] bytes = text.getBytes(StandardCharsets.UTF_8);

System.out.println(text.length()); // 6 đơn vị UTF-16
System.out.println(bytes.length);  // 8 byte UTF-8
~~~

Với JSON, càng không nên suy độ dài từ số trường, số phần tử hay độ dài chuỗi trước serialization. Thư viện có thể escape ký tự, đổi encoding, thêm dữ liệu hoặc áp dụng nén:

~~~java
String json = "{\"name\":\"cà phê\"}";
byte[] payload = json.getBytes(StandardCharsets.UTF_8);

// Đây mới là độ dài body dạng UTF-8 nếu gửi chính xác các byte này.
int bodyByteCount = payload.length;
~~~

Các điểm cần nhớ:

1. **Content-Length** phải phản ánh **dữ liệu body thực được gửi**. Nếu dùng **Content-Encoding: gzip**, độ dài phải là số byte của **body đã nén**, không phải độ dài văn bản gốc.
2. **Chunked** thêm các byte framing như kích thước chunk và dấu **CRLF**; chúng **không được cộng vào Content-Length** vì Content-Length không dùng cùng chunked framing trong message HTTP/1.1 hợp lệ.
3. Nếu body là luồng có kích thước chưa biết, client **không được đoán** một con số. Hãy để thư viện chọn framing phù hợp hoặc tạo một body có kích thước xác định nếu upstream yêu cầu.
4. Việc response có **Content-Length** không bảo đảm ứng dụng nhận toàn bộ body: kết nối có thể ngắt giữa chừng. Phải kiểm tra lỗi khi đọc body và không xem dữ liệu thiếu là thành công.

### 2.1. Content-Length bằng 0 và trường hợp không có body

**Content-Length: 0** mô tả nội dung có độ dài bằng không. Một request không có body đôi khi được gửi với giá trị này; lúc khác thư viện có thể bỏ hẳn Content-Length tùy ngữ nghĩa request và giao thức.

Đặc biệt, phản hồi của request **HEAD**, phản hồi **1xx**, **204 No Content** và **304 Not Modified** **không có message body** theo ngữ nghĩa HTTP, ngay cả khi một số phản hồi như HEAD/304 được phép cung cấp Content-Length phản ánh kích thước nội dung **sẽ có** ở một phản hồi GET tương ứng. Vì vậy, **không được chỉ nhìn Content-Length để kết luận chắc chắn response đang mang body**.

## 3. HTTP/1.1: hai cơ chế framing phổ biến

HTTP/1.1 phải phân biệt rõ nơi kết thúc body trên một chuỗi byte. Các tình huống quan trọng:

| Tình huống HTTP/1.1 | Cách nhận biết cuối body | Nhận xét |
| --- | --- | --- |
| Có **Content-Length: N** hợp lệ, không dùng Transfer-Encoding | Sau đúng **N byte** nội dung. | Hữu ích khi kích thước biết trước; hỗ trợ kiểm tra dữ liệu thiếu/thừa. |
| Có **Transfer-Encoding: chunked** hợp lệ | Sau **chunk cuối kích thước 0** và phần trailer kết thúc. | Phù hợp khi kích thước chưa biết trước hoặc muốn truyền tiến dần. |
| Request không có Content-Length/Transfer-Encoding | Theo quy tắc framing thông thường, **body length bằng 0**. | Không tự hiểu “đọc tới khi đóng socket” cho request. |
| Response hợp lệ không có cả hai cơ chế và được phép mang body | Có thể dùng **đóng kết nối** để báo hết body. | Khó phân biệt hoàn tất bình thường với mất kết nối; ảnh hưởng reuse connection. |
| Response cho HEAD, 1xx, 204, 304 | Không có body theo quy tắc giao thức. | Không áp dụng cách đo body thông thường chỉ vì thấy Content-Length. |
| Response 2xx cho CONNECT thành công | Kết nối trở thành tunnel. | Không tiếp tục diễn giải như body HTTP response thông thường. |

Đây là các ý chính về framing, không thay thế toàn bộ thuật toán xác định độ dài message trong RFC 9112. Một proxy có thể đọc body từ client theo cơ chế này rồi phát lại tới server bằng framing khác. Vì vậy, header framing mà ứng dụng quan sát tại điểm cuối có thể **khác** header ban đầu trên một đoạn kết nối trước proxy.

### 3.1. Đóng kết nối không phải là chiến lược stream request tốt

Việc chờ đóng kết nối để biết hết body **không phải** cách đóng khung request HTTP/1.1 thông thường. Khi không biết độ dài request body, client HTTP/1.1 thường dùng **chunked**; một số upstream, proxy hoặc gateway cũ có thể không chấp nhận.

Với **response** dùng close-delimited, bên nhận đọc tới lúc kết nối đóng, nhưng rất khó biết server cố ý đóng sau khi gửi đủ dữ liệu hay mạng bị ngắt giữa chừng. Do đó, nếu có thể, response nên có framing xác định và client vẫn phải kiểm tra lỗi I/O trong lúc đọc.

## 4. Transfer-Encoding: chunked hoạt động như thế nào?

**Chunked transfer coding** là cách HTTP/1.1 chia body thành các **chunk ở tầng framing HTTP**. Mỗi chunk gồm:

1. Một dòng chứa kích thước chunk tính bằng **hexadecimal**, có thể kèm chunk extension.
2. Dấu **CRLF**, sau đó là đúng số byte dữ liệu trong chunk.
3. Dấu **CRLF** kết thúc chunk.
4. Một **zero-size chunk** kết thúc chuỗi dữ liệu; tiếp theo có thể là trailer section và dòng trống cuối cùng.

Ví dụ ở mức **wire**. Ký hiệu **\r\n** trong khối sau biểu diễn **hai byte CRLF**, không phải các ký tự ngược gạch chéo, r, n:

~~~text
POST /ingest HTTP/1.1\r\n
Host: api.example.com\r\n
Content-Type: text/plain\r\n
Transfer-Encoding: chunked\r\n
\r\n
5\r\n
hello\r\n
6\r\n
world!\r\n
0\r\n
\r\n
~~~

Ở đây:

- **5** là số hexadecimal bằng 5 byte của **hello**.
- **6** là 6 byte của **world!**.
- **0** kết thúc truyền dữ liệu; không có **Content-Length** trong message này.
- Sau khi **decode chunked**, ứng dụng nhận một body liên tục: **helloworld!**.

Kích thước chunk trên đường truyền **không phải một hợp đồng về ranh giới nghiệp vụ**. Nếu gửi hai object JSON, chia làm hai chunk không bảo đảm server nhận được hai object tách riêng. Proxy có thể dechunk, rechunk hoặc buffer rồi truyền lại; HTTP/2/3 cũng không có khái niệm chunked coding này. Nếu cần thông điệp riêng, dùng **NDJSON, multipart, length-prefix, SSE** hoặc giao thức dữ liệu phù hợp.

### 4.1. Chunked khác multipart và TCP packet

| Kỹ thuật | Tầng/ý nghĩa | Có bảo đảm ranh giới thông điệp nghiệp vụ không? |
| --- | --- | --- |
| **Transfer-Encoding: chunked** | Framing body của HTTP/1.1. | **Không**; các chunk có thể được tạo lại khi qua trung gian. |
| **multipart/form-data** | Định dạng **nội dung body** gồm nhiều phần có boundary. | Có ranh giới phần theo định dạng multipart. |
| **NDJSON** | Dòng JSON được phân tách bằng newline ở tầng ứng dụng. | Có thể có nếu receiver parse dòng theo đặc tả. |
| **TCP segment** | Đơn vị truyền tải mạng. | **Không**; ứng dụng đọc stream byte, không được suy message từ segment. |
| **HTTP/2 DATA frame** | Đơn vị framing của HTTP/2. | **Không**; frame boundary không mặc nhiên là ranh giới dữ liệu nghiệp vụ. |

**Chunked không đồng nghĩa bất đồng bộ hay reactive.** Client blocking vẫn có thể phát chunked; client reactive vẫn có thể gửi body với kích thước biết trước. Ngược lại, body có Content-Length lớn vẫn có thể được gửi tiến dần qua nhiều lần write.

### 4.2. Trailers và khả năng hỗ trợ của thư viện

Chunked cho phép trailer fields xuất hiện sau chunk cuối. Chúng có thể phục vụ thông tin chỉ tính được khi dữ liệu đã truyền, nhưng **không phải mọi client, server, proxy hoặc API framework đều hỗ trợ truy cập/truyền trailer theo cùng một cách**. Không thiết kế cơ chế bảo mật hoặc xác nhận nghiệp vụ chỉ dựa vào trailer nếu không kiểm thử toàn tuyến.

Đặc biệt, **Transfer-Encoding** là thông tin framing của một chặng HTTP/1.1; nó có thể được thay đổi khi đi qua intermediary. Không dùng sự có mặt của header này như bằng chứng server đích đã nhận cùng một chuỗi chunk như client tạo.

## 5. HTTP/2 và HTTP/3 không sử dụng chunked transfer coding

Trong **HTTP/2**, body được gửi qua các **DATA frame**; việc kết thúc stream được biểu diễn qua cơ chế **END_STREAM**, không phải zero-size chunk của HTTP/1.1. Trong **HTTP/3**, body cũng được biểu diễn bằng DATA frame trên các stream thuộc QUIC và kết thúc theo cơ chế stream của giao thức.

Do đó:

- **Không gửi Transfer-Encoding: chunked trong HTTP/2 hoặc HTTP/3**. Transfer coding chunked thuộc HTTP/1.1; HTTP/2 hạn chế Transfer-Encoding và không dùng nó để đóng khung request.
- **Content-Length vẫn có thể xuất hiện** trong HTTP/2/3. Khi có giá trị, nó phải nhất quán với tổng số byte content nhận được theo quy tắc giao thức.
- Nếu chưa biết tổng độ dài khi bắt đầu gửi, client có thể phát DATA theo từng phần rồi kết thúc stream **mà không khai báo Content-Length**.
- **DATA frame** không phải là “chunk” của HTTP/1.1. Không suy ra từng frame bằng một sự kiện dữ liệu hay một object ứng dụng.
- Gateway chuyển HTTP/2/3 thành HTTP/1.1 phải chọn framing hợp lệ trên **từng chặng**, ví dụ xác định Content-Length hoặc dùng chunked khi thích hợp.

Sơ đồ cùng một body chưa biết độ dài:

~~~mermaid
flowchart TB
    A["Body do ứng dụng tạo dần"] --> B{"Phiên bản HTTP"}
    B -->|"HTTP/1.1"| C["Transfer-Encoding: chunked"]
    C --> D["Các chunk + chunk cuối 0"]
    B -->|"HTTP/2"| E["Các DATA frame + END_STREAM"]
    B -->|"HTTP/3"| F["Các DATA frame trên QUIC stream"]
    D --> G["Server nhận body logic"]
    E --> G
    F --> G
~~~

Khi cấu hình client “ưu tiên HTTP/2”, điều đó **không bảo đảm mọi kết nối dùng HTTP/2**: phiên bản thực tế còn phụ thuộc server, TLS/ALPN, proxy và khả năng fallback. Trong kiểm thử, quan sát **phiên bản HTTP đã thương lượng**, đừng chỉ kiểm tra cấu hình client.

## 6. Thư viện HTTP client quyết định framing ở lớp nào?

Ứng dụng thường tạo **body** rồi giao cho HTTP client. Client/connector chọn cách gửi byte phù hợp với phiên bản giao thức, HTTP method, body publisher, request factory và khả năng của connection.

| Tầng | Nó biết gì? | Vai trò thường có |
| --- | --- | --- |
| Code nghiệp vụ | DTO, tệp, byte[], một publisher/stream. | Chọn dữ liệu, định dạng, validation, policy kích thước. |
| Serializer/message converter/codec | Cách biến DTO thành JSON/XML/byte. | Mã hóa dữ liệu; có thể biết kích thước nếu có buffer hoặc giá trị đã serialize. |
| Body publisher / output stream | Byte có sẵn hoặc sẽ được tạo dần; có thể biết/không biết tổng số byte. | Cung cấp dữ liệu và, ở một số API, khai báo độ dài body. |
| HTTP client/connector | HTTP version, connection, request headers, khả năng stream. | Chọn Content-Length/chunked/DATA frames và truyền dữ liệu. |
| Proxy/gateway/server | Framing của kết nối đang nhận và chính sách hạ tầng. | Có thể buffer, chuyển protocol, reframe, từ chối request. |

Từ đó phát sinh ba quy tắc thực hành:

**Thứ nhất:** khi dùng API ở mức cao, nên để thư viện **tự tạo Content-Length hoặc Transfer-Encoding**. Không tự thêm cả hai header để “cho chắc”.

**Thứ hai:** không được giả định **một DTO nhỏ luôn sinh Content-Length**. Có thư viện/connector biết trước kích thước khi serialize, có thư viện stream và chỉ biết khi phát byte; interceptor, filter hoặc proxy có thể thay đổi cách gửi.

**Thứ ba:** “streaming” là một thuộc tính **của đường đi toàn tuyến**. Nếu một lớp logging, retry interceptor, JSON serializer hoặc proxy buffer toàn body, ứng dụng có thể mất lợi ích tiết kiệm bộ nhớ dù API bề ngoài trả Publisher.

## 7. JDK HttpClient: BodyPublisher và contentLength()

JDK **java.net.http.HttpClient** tách phần body gửi đi thành **HttpRequest.BodyPublisher**. Mỗi publisher có phương thức **contentLength()**:

- Trả một số **không âm** nếu biết chính xác tổng số byte (bao gồm **0** cho body rỗng).
- Trả **-1** nếu độ dài chưa biết.

Giá trị này giúp thư viện chọn cách truyền hợp lệ; nó **không đồng nghĩa ứng dụng phải tự đặt header Content-Length**.

### 7.1. Body có độ dài biết trước

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .version(HttpClient.Version.HTTP_1_1)
        .build();

String json = "{\"message\":\"cà phê\"}";

HttpRequest.BodyPublisher body =
        HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8);

System.out.println(body.contentLength()); // Số byte UTF-8 thực tế

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/messages"))
        .header("Content-Type", "application/json; charset=utf-8")
        .timeout(Duration.ofSeconds(5))
        .POST(body)
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

**ofString** biết byte thực sau khi chuyển sang charset đã chỉ định; **ofByteArray** biết độ dài mảng byte; **noBody()** có độ dài bằng 0. Với **ofFile(Path)**, thư viện có thể biết kích thước tệp để truyền với độ dài xác định theo API của implementation, nhưng file vẫn có thể thay đổi trong lúc gửi; khi cần tính toàn vẹn, nên giữ file ổn định trong suốt yêu cầu.

Trong ví dụ, **HTTP_1_1** là phiên bản mong muốn cho minh họa framing; không nên suy đoán giao thức thực tế khi chưa quan sát kết nối. **api.example.com** là địa chỉ giả định.

### 7.2. Body chưa biết độ dài

**BodyPublishers.ofByteArrays** cho phép cung cấp một **Iterable<byte[]>** được tiêu thụ để tạo body. Tổng số byte không nhất thiết được biết ngay khi tạo publisher:

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.util.List;

Iterable<byte[]> pieces = List.of(
        "dòng thứ nhất\n".getBytes(StandardCharsets.UTF_8),
        "dòng thứ hai\n".getBytes(StandardCharsets.UTF_8));

HttpRequest.BodyPublisher streamingBody =
        HttpRequest.BodyPublishers.ofByteArrays(pieces);

System.out.println(streamingBody.contentLength()); // -1: chưa biết

HttpRequest streamingRequest = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/ingest"))
        .header("Content-Type", "text/plain; charset=utf-8")
        .POST(streamingBody)
        .build();
~~~

Trong HTTP/1.1, một body publisher có độ dài chưa biết thường khiến client dùng **Transfer-Encoding: chunked**. Trong HTTP/2, dữ liệu được gửi dưới dạng DATA frame và không có chunked coding. Không nên tự thêm **Transfer-Encoding** trong code chỉ để “bật streaming”; kết quả đúng phải được xác minh với phiên bản giao thức và implementation thực tế.

JDK còn hỗ trợ **BodyPublishers.ofInputStream(Supplier&lt;? extends InputStream&gt;)** và **BodyPublishers.fromPublisher(Flow.Publisher&lt;? extends ByteBuffer&gt;)**. Với **fromPublisher(publisher, contentLength)**, nếu lập trình viên cung cấp một độ dài, đó là **cam kết về số byte publisher sẽ phát**: khai báo sai có thể dẫn tới thất bại truyền tải, body bị lỗi hoặc chờ vô ích. Chỉ dùng overload có độ dài khi thật sự biết chính xác số byte sẽ được phát.

### 7.3. Không tự đặt Content-Length trên HttpRequest.Builder

**JDK HttpClient** hạn chế một số header ở mức builder, trong đó thường có **Content-Length**, vì đây là header do tầng transport quản lý. Ví dụ dưới đây **không phải** cách nên làm:

~~~java
// Tránh: Content-Length do BodyPublisher và HTTP client quyết định.
HttpRequest.newBuilder(uri)
        .header("Content-Length", "123")
        .POST(HttpRequest.BodyPublishers.ofString(json))
        .build();
~~~

Trong cấu hình JDK thông thường, việc thêm header bị hạn chế có thể bị từ chối bằng **IllegalArgumentException**. Không bật cơ chế cho phép restricted headers để né kiểm soát framing; cách bền vững là chọn một BodyPublisher thể hiện đúng độ dài hoặc cách phát body.

### 7.4. Expect: 100-continue không phải Content-Length

Khi gửi body lớn, client có thể muốn đợi server phản hồi cho phần header trước khi gửi phần body. JDK hỗ trợ:

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
        .expectContinue(true)
        .POST(body)
        .build();
~~~

Điều này liên quan đến **Expect: 100-continue** và phản hồi trung gian **100 Continue**. Nó có thể giảm việc tải body lớn khi server sẽ từ chối request ngay, nhưng kết quả thực tế phụ thuộc server/proxy/client và timeout. **100 Continue không cho biết tổng độ dài body**, không thay thế Content-Length/chunked, và không nên dùng như cơ chế kiểm soát kích thước duy nhất.

## 8. Spring RestClient: message converter và request factory

**Spring RestClient** cung cấp cú pháp đồng bộ, nhưng việc tính Content-Length và cách truyền body phụ thuộc **HttpMessageConverter**, **ClientHttpRequestFactory** và HTTP implementation bên dưới.

Ví dụ gửi một DTO dưới dạng JSON (giả định ứng dụng có converter JSON, chẳng hạn Jackson):

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record EventPayload(String message) {}

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

restClient.post()
        .uri("/v1/events")
        .contentType(MediaType.APPLICATION_JSON)
        .body(new EventPayload("Đơn hàng mới"))
        .retrieve()
        .toBodilessEntity();
~~~

**RestClient** sẽ nhờ converter phù hợp biến **EventPayload** thành byte. Một số cấu hình có thể buffer để biết kích thước trước khi gửi; cấu hình khác có thể stream với độ dài chưa biết. **Không kết luận Content-Length luôn có mặt chỉ vì body là DTO**. Hãy kiểm tra request factory và ghi nhận request thực trên server thử nghiệm.

Nếu đã có nội dung chính xác dưới dạng byte[]:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.http.MediaType;

byte[] payload =
        "{\"message\":\"cà phê\"}".getBytes(StandardCharsets.UTF_8);

restClient.post()
        .uri("/v1/events")
        .contentType(MediaType.APPLICATION_JSON)
        .body(payload)
        .retrieve()
        .toBodilessEntity();
~~~

**byte[]** có kích thước biết trước và là lựa chọn hợp lý khi upstream **bắt buộc** biết độ dài request. Tuy nhiên, việc tạo byte[] cũng có nghĩa nội dung phải nằm trong bộ nhớ. Với file hàng gigabyte, không nên tải toàn bộ tệp vào RAM chỉ để tạo Content-Length; hãy tìm phương án gửi từ file theo độ dài xác định hoặc một giao thức upload mà đối tác thực sự hỗ trợ.

### 8.1. Trường hợp RestClient cần gửi stream

RestClient có thể viết body thông qua API streaming phù hợp với phiên bản Spring và request factory được chọn. Nhưng **không phải factory nào cũng hỗ trợ streaming, buffering, replay và redirect giống nhau**. Khi cần stream body lớn:

1. Chọn request factory/underlying client có hành vi đã được tài liệu hóa.
2. Xác định source có biết kích thước không và có đọc lại được không.
3. Tránh interceptor ghi log toàn body hoặc serializer buffer vô hạn.
4. Xác minh thực tế **HTTP version**, **Content-Length/Transfer-Encoding**, số byte nhận được trên server và hành vi khi hủy request.

Đối với các hệ thống cần streaming nhiều dữ liệu hoặc backpressure rõ ràng, **WebClient** thường có API thuận tiện hơn; còn các hệ thống imperative vẫn có thể dùng streaming của client phù hợp mà không phải chuyển kiến trúc sang reactive.

## 9. Spring WebClient: Publisher không bảo đảm Content-Length

**Spring WebClient** biểu diễn body qua codec, **BodyInserter** và Publisher. API reactive giúp phát dữ liệu tiến dần và phối hợp backpressure ở tầng Publisher, nhưng **không bảo đảm connector sẽ không buffer** hoặc **mỗi onNext sẽ bằng một chunk trên wire**.

### 9.1. Body nhỏ, biết trước

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .build();

String json = "{\"message\":\"cà phê\"}";

Mono<Void> response = webClient.post()
        .uri("/v1/events")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue(json)
        .retrieve()
        .bodyToMono(Void.class);
~~~

**bodyValue** cung cấp giá trị cho codec. Nó không phải lệnh bắt buộc gửi chunked hay Content-Length; framing cuối cùng do client/connector quản lý. Trong một WebClient thông thường, request được gửi khi Publisher được **subscribe**, không phải ngay lúc tạo biến **response**.

### 9.2. Body được sinh dần

Ví dụ gửi các phần dữ liệu dưới dạng **DataBuffer**. Ở đây các chuỗi chỉ minh họa nguồn dữ liệu; ứng dụng thực tế có thể đọc file hoặc nhận dữ liệu theo luồng:

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<DataBuffer> content = Flux.just(
        "dòng thứ nhất\n",
        "dòng thứ hai\n")
        .map(text -> DefaultDataBufferFactory.sharedInstance.wrap(
                text.getBytes(StandardCharsets.UTF_8)));

Mono<Void> upload = webClient.post()
        .uri("/v1/ingest")
        .contentType(MediaType.TEXT_PLAIN)
        .body(BodyInserters.fromDataBuffers(content))
        .retrieve()
        .bodyToMono(Void.class);
~~~

Với nguồn body chưa biết trước độ dài, **Reactor Netty** trên HTTP/1.1 thường dùng framing chunked; trên HTTP/2 không dùng chunked. **Từng DataBuffer không đồng nghĩa một HTTP/1.1 chunk** và không đồng nghĩa một HTTP/2 DATA frame. Transport, flush strategy và proxy có thể gộp/tách dữ liệu.

Đối với body tự tạo bằng **DataBuffer**, phải hiểu quyền sở hữu và vòng đời buffer; producer tùy chỉnh cần xử lý cả lỗi và hủy subscription để tránh rò rỉ tài nguyên. Không được tái sử dụng một buffer đã chuyển quyền xử lý cho transport theo cách không an toàn.

### 9.3. Backpressure là một phần của pipeline, không phải giới hạn upload tự động

Backpressure giúp subscriber báo mức độ sẵn sàng nhận thêm phần tử, nhưng **không tự đặt giới hạn byte tổng**, **không bảo đảm server sẽ tiêu thụ tương ứng từng onNext** và **không thay thế timeout**. HTTP client vẫn cần giới hạn concurrent requests, buffer, connection pool, timeout và chính sách retry.

Chẳng hạn, một **Flux** được sinh từ một file lớn có thể giảm yêu cầu giữ toàn bộ file trong RAM, nhưng nếu hệ thống cố **collectList()**, buffer body để logging hoặc tạo một byte[] trước khi gửi, lợi ích streaming bị triệt tiêu.

## 10. HTTP client có thể dùng Content-Length cho response, nhưng đọc body vẫn là quyết định riêng

Các nguyên tắc framing cũng áp dụng khi client **nhận response**. Server có thể trả body kèm Content-Length, trả chunked theo HTTP/1.1 hoặc trả DATA frames qua HTTP/2/3.

JDK HttpClient có các **BodyHandler** cho chiến lược nhận nội dung khác nhau:

| Body handler | Hành vi ứng dụng | Khi nào phù hợp |
| --- | --- | --- |
| **BodyHandlers.ofString()** | Tập hợp body thành **String**. | Response nhỏ, JSON/text sau khi có giới hạn hợp lý. |
| **BodyHandlers.ofByteArray()** | Tập hợp thành **byte[]**. | Payload nhỏ, cần dữ liệu nhị phân trong bộ nhớ. |
| **BodyHandlers.ofFile(path)** | Ghi body vào tệp. | Tải tệp; cần kiểm soát quyền ghi, không gian đĩa và kiểm tra nội dung. |
| **BodyHandlers.ofInputStream()** | Cấp luồng để đọc dần. | Response lớn; caller phải đọc/đóng stream phù hợp. |
| **BodyHandlers.ofPublisher()** | Cấp Publisher của các buffer nhận được. | Pipeline streaming; xử lý backpressure, lỗi và cancel. |

Ví dụ đọc response theo luồng:

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://api.example.com/v1/export")).GET().build();

HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream input = response.body()) {
    // Đọc và xử lý theo từng phần; không giữ toàn bộ nội dung trong RAM.
    input.transferTo(outputStream);
}
~~~

Trong ví dụ, **client** là JDK HttpClient đã khởi tạo và **outputStream** là stream đầu ra đã mở/được quản lý tại nơi gọi. Đoạn mã minh họa cách tiêu thụ, chưa có giới hạn kích thước/thời gian và không xác định vị trí lưu dữ liệu. Với code production, cần kiểm tra **status**, giới hạn tổng byte được đọc và bảo đảm đóng nguồn/đích khi gặp lỗi.

**Response có Content-Length vẫn có thể ngắt sớm**; việc lấy metadata của response không đồng nghĩa body đã được đọc đủ. Với **ofInputStream**, lỗi có thể xuất hiện trong lúc caller đang đọc. Ngoài ra, middleware/connector có thể tự giải nén nội dung; độ dài **body đã giải nén** mà ứng dụng thấy có thể không bằng Content-Length của representation được truyền qua mạng.

## 11. Giới hạn thư viện và phía server: những lỗi thực tế

Không phải server nào cũng chấp nhận mọi cách framing. Một số API gateway, load balancer, dịch vụ legacy hoặc chính sách upload yêu cầu kích thước biết trước hoặc từ chối body quá lớn.

| Hiện tượng | Khả năng nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| **411 Length Required** | Server yêu cầu Content-Length nhưng request dùng cách truyền không có độ dài xác định, ví dụ chunked HTTP/1.1. | Tìm cách gửi body với độ dài đã biết, dùng endpoint/protocol được hỗ trợ hoặc cấu hình server; không tự bịa con số. |
| **413 Content Too Large** | Body vượt giới hạn của server/proxy; có thể đánh giá trước hoặc trong lúc đọc. | Giới hạn ở client, dùng upload nhiều phần/chunk nghiệp vụ nếu API hỗ trợ, theo dõi giới hạn từng tầng. |
| **400 Bad Request** | Framing malformed, Content-Length sai, Transfer-Encoding không hợp lệ hoặc proxy không hiểu request. | Kiểm tra wire request, version, intermediaries, body publisher và cấu hình framing. |
| Kết nối reset khi đang upload | Server ngắt, timeout, không nhận chunked hoặc mạng lỗi. | Phân loại lỗi transport; không mặc định retry thao tác ghi. |
| Server đợi mãi không kết thúc request | Publisher không phát tín hiệu hoàn tất, body khai báo sai độ dài, hoặc network stall. | Đặt deadline/timeout; kiểm tra publisher thực sự complete và số byte phát. |
| Memory tăng khi upload lớn | Serializer/interceptor/connector buffer toàn body. | Dùng nguồn streaming và đo buffer ở mọi tầng. |
| **Content-Length** không xuất hiện dù body là JSON | Converter/connector chọn streaming hoặc phiên bản giao thức khác. | Kiểm tra version thực tế và wire capture; không tự suy lỗi từ việc thiếu header. |
| Đọc response lỗi dù HTTP status là 200 | Body bị cắt, giải nén lỗi hoặc kết nối đóng giữa chừng. | Xem cả lỗi đọc body; kiểm tra độ dài và kiểm soát kết quả chưa hoàn chỉnh. |

### 11.1. Giới hạn body trên nhiều tầng không giống nhau

Một ứng dụng có thể có các mức giới hạn khác nhau:

~~~text
HTTP client  ->  proxy công ty  ->  API gateway  ->  dịch vụ đích
     |               |                |                 |
   buffer         max body         body limit       parser limit
   timeout        timeout          timeout          validation
~~~

**Content-Length: 1000000** không buộc gateway chấp nhận một triệu byte. Gateway có thể áp dụng giới hạn thấp hơn, xử lý nén/giải nén hoặc đóng kết nối. Ngược lại, body không có Content-Length vẫn có thể vượt giới hạn sau khi server nhận đủ dữ liệu.

Với tài liệu/upload lớn, cần cân nhắc cả:

- **Tổng kích thước** body, số byte đã nạp vào bộ nhớ và số byte gửi thực tế.
- **Kích thước sau giải nén** và giới hạn chống payload nén có tỉ lệ phình lớn.
- **Thời gian gửi** và tốc độ tối thiểu nếu cần ngăn client/peer chậm kéo dài kết nối.
- **Dung lượng đĩa**, file tạm và thời gian tồn tại file.
- **Connection/pool occupancy** khi upload chậm.
- **Giới hạn request song song** và rate limit của upstream.

## 12. Bảo mật framing: Content-Length và Transfer-Encoding không được xung đột

Trong HTTP/1.1, message có cả **Content-Length** và **Transfer-Encoding** có thể tạo cách hiểu khác nhau giữa proxy và origin server, là một nhóm nguyên nhân của **HTTP request smuggling/desynchronization**. Theo quy tắc framing HTTP/1.1, Transfer-Encoding được ưu tiên khi chúng xung đột, nhưng message không nên chứa cả hai; intermediary cần xử lý lỗi/loại bỏ nội dung gây mơ hồ theo chuẩn thay vì chuyển tiếp tùy tiện.

Ví dụ **không hợp lệ và không được tạo**:

~~~http
POST /v1/ingest HTTP/1.1
Host: api.example.com
Content-Length: 10
Transfer-Encoding: chunked

...
~~~

Nếu hai thành phần trong chuỗi proxy/server diễn giải ranh giới body khác nhau, có thể xảy ra hiện tượng một phần byte bị hiểu thành request khác. Những hệ thống chuyển **HTTP/2 → HTTP/1.1** cũng phải đảm bảo framing nhất quán khi dịch các request.

Quy tắc cho **HTTP client ứng dụng**:

1. **Không tự đồng thời đặt Content-Length và Transfer-Encoding**.
2. **Không viết custom Content-Length bằng số đoán trước** khi serializer/body publisher chưa cố định byte đầu ra.
3. **Không dựa vào việc proxy sẽ sửa lỗi framing**. Cần kiểm tra và cập nhật thư viện/HTTP stack khi xuất hiện bất thường.
4. **Không nới lỏng xử lý header mơ hồ để tương thích server cũ**. Sửa nguyên nhân ở contract hoặc transport.
5. Khi phải đi qua proxy protocol conversion, kiểm thử end-to-end cả **HTTP/1.1 và HTTP/2**, không chỉ một hop.

Đây là lý do thực tế để dùng **API cấp cao của HTTP client** thay vì tự viết framing bằng socket hoặc cố ép các restricted headers.

## 13. Streaming, retry và redirect: phải xét khả năng phát lại body

Body có độ dài biết trước **không tự động có khả năng gửi lại**. Body chưa biết độ dài cũng **không nhất thiết chỉ dùng một lần**. Khả năng replay phụ thuộc nguồn dữ liệu:

| Nguồn body | Biết độ dài? | Có thể phát lại? | Lưu ý |
| --- | --- | --- | --- |
| **byte[]** ổn định | Có | Thường có | Tốn bộ nhớ bằng kích thước body. |
| **String** được encode cố định | Có | Thường có | Đảm bảo cùng charset/serializer. |
| File ổn định trên đĩa | Có thể biết | Thường có nếu có thể mở lại và file không đổi | Xét thay đổi tệp, quyền truy cập và chi phí I/O. |
| **InputStream** chỉ đọc một lượt | Thường chưa biết | Thường không | Không tự retry/redirect nếu không có cách tạo lại stream. |
| Publisher sinh dữ liệu từ queue sống | Thường chưa biết | Phụ thuộc thiết kế, thường khó | Retry có thể phát dữ liệu khác hoặc không phát đủ. |
| Publisher tái tạo từ nguồn bất biến | Có thể biết hoặc chưa | Có thể | Phải bảo đảm mỗi subscription tạo luồng dữ liệu tương đương. |

Các tình huống cần đặc biệt cẩn thận:

**Retry:** Một POST upload lớn bị mất kết nối sau khi đã gửi 90% body. Client không thể chắc chắn server đã xử lý gì, và việc retry có thể tạo bản ghi trùng. Chỉ retry khi endpoint có ngữ nghĩa an toàn hoặc hỗ trợ **idempotency key** đáng tin cậy; giới hạn số lần, backoff và deadline tổng.

**Redirect 307/308:** Những mã này yêu cầu giữ method khi client tự động theo redirect; với POST/PATCH, điều đó có nghĩa body có thể phải phát lại tới một URI mới. Kiểm tra **đích chuyển hướng** và quyền nhận body/credential, đồng thời chỉ replay khi body thực sự replayable.

**Authentication challenge/proxy negotiation:** Một số HTTP client có thể cần phát lại request sau bước xác thực hoặc khi connection thay đổi. Nguồn chỉ đọc một lần có thể không tương thích; phải kiểm thử với transport thực và cơ chế xác thực của upstream.

**Timeout/cancellation:** Một nguồn streaming có thể còn đang đọc file hoặc phát dữ liệu khi client hủy request. Producer phải dừng/đóng tài nguyên đúng cách; chỉ hủy ở client không đảm bảo thao tác nghiệp vụ server đã rollback.

### 13.1. Streaming không phải chia tệp theo nghiệp vụ

Khi đối tác yêu cầu “upload từng phần”, cần xác định họ nói đến:

- **HTTP/1.1 chunked transfer coding**: framing của **một request duy nhất**, không mang ý nghĩa resume.
- **Multipart body**: nhiều phần trong **một request**, mỗi phần có metadata riêng.
- **Resumable/chunked upload protocol**: **nhiều request**, mỗi request có offset/chunk ID hoặc upload session; có thể tiếp tục sau lỗi mạng nếu API định nghĩa.

Nếu cần **resume upload** sau mất kết nối, chỉ bật Transfer-Encoding: chunked **không giải quyết** bài toán. Phải dùng giao thức upload được server hỗ trợ.

## 14. Kiểm thử Content-Length và chunked qua mạng giả lập

Unit test có thể kiểm tra byte serializer và **BodyPublisher.contentLength()**, nhưng để khẳng định request được gửi theo framing nào cần **integration test ở HTTP server hoặc proxy giả lập**. Có thể dùng **MockWebServer**, **WireMock** hoặc server test có khả năng quan sát request header/body; với yêu cầu kiểm chứng byte framing tuyệt đối, cần công cụ capture raw HTTP/1.1 trên một kết nối phù hợp.

### 14.1. Ma trận kiểm thử tối thiểu

| Tình huống | Điều cần xác minh |
| --- | --- |
| Body ASCII biết trước | Server nhận đúng byte; Content-Length hợp lệ khi được sử dụng. |
| Body UTF-8 có tiếng Việt/emoji | Không nhầm **String.length()** với số byte gửi. |
| JSON qua converter | Byte trên wire đúng với serialized payload; không ép Content-Length sai. |
| Body stream chưa biết độ dài trên HTTP/1.1 | Client dùng framing hợp lệ, server nhận đủ byte và nhận biết kết thúc body. |
| Cùng nguồn dữ liệu qua HTTP/2 | Không có **Transfer-Encoding: chunked**; stream kết thúc đúng cách. |
| Server trả **411 Length Required** | Caller nhận lỗi có ngữ nghĩa, không retry vô hạn. |
| Server trả **413 Content Too Large** | Request bị dừng/giải phóng tài nguyên và lỗi được phân loại. |
| Server đóng kết nối giữa upload | Client báo lỗi I/O/timeout; không coi như upload thành công. |
| Publisher phát không đủ byte so với độ dài khai báo | Thấy lỗi mismatch/hang được giới hạn bằng timeout, không giả định gửi thành công. |
| Interceptor hoặc proxy buffer body | Quan sát bộ nhớ/thời gian bắt đầu gửi; kiểm chứng streaming thực sự hoạt động. |
| Retry/307/308 với one-shot stream | Không tự replay dữ liệu sai hoặc gửi body sang host không được phép. |
| Request body lớn, nhiều request song song | Giới hạn pool/bộ nhớ/queue phù hợp, không phát sinh tài nguyên không giới hạn. |

### 14.2. Ví dụ unit test đúng số byte

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class BodyLengthTest {
    @Test
    void utf8LengthIsMeasuredInBytes() {
        String data = "cà phê";
        long expected = data.getBytes(StandardCharsets.UTF_8).length;

        HttpRequest.BodyPublisher publisher =
                HttpRequest.BodyPublishers.ofString(
                        data, StandardCharsets.UTF_8);

        assertEquals(8, expected);
        assertEquals(expected, publisher.contentLength());
    }
}
~~~

Test này xác minh **độ dài publisher**, chưa chứng minh request thực sự đến server qua HTTP/1.1 với Content-Length. Để kiểm tra framing, phải gửi request tới server thử nghiệm và xem header/byte thực tế.

### 14.3. Test raw wire khác test application body

Phần lớn HTTP server framework **tự giải mã chunked** trước khi đưa body cho handler. Vì vậy handler có thể thấy **helloworld!** nhưng không biết client đã gửi hai chunk 5/6 byte hay một chunk duy nhất. Nếu bài kiểm tra cần xác minh **Transfer-Encoding**, hãy xem header tại đúng hop; nếu cần kiểm tra **kích thước chunk trên wire**, dùng raw capture hoặc test server hỗ trợ mức giao thức thấp.

Tương tự, một proxy có thể đổi từ chunked sang Content-Length. Khi đó, test ở origin server chỉ chứng minh **origin đã nhận request hợp lệ**, không chứng minh client ban đầu đã gửi cùng framing.

### 14.4. Test response bị cắt

Ví dụ server thử nghiệm khai báo **Content-Length: 1000** nhưng chỉ gửi 100 byte rồi đóng kết nối. Client phải báo lỗi khi đọc phần thiếu hoặc phản ánh thất bại phù hợp với API body handler. Không được lấy status **200** để suy body thành công mà bỏ qua lỗi khi đọc nội dung.

Với WebClient, kiểm tra lỗi của Publisher tới khi hoàn tất; với JDK **ofInputStream()**, kiểm tra exception trong vòng đọc stream; với RestClient, kiểm tra exception từ message converter/transport thay vì chỉ status.

## 15. Quan sát và xử lý sự cố production

Khi gặp lỗi liên quan đến kích thước hoặc framing, trước hết xác định **client thực sự dùng HTTP/1.1, HTTP/2 hay HTTP/3**, có proxy ở giữa không, và body được tạo bằng loại publisher/converter nào. Các trường đo hữu ích:

- **Logical request size** (nếu biết) và **số byte upload thực tế** được quan sát.
- **HTTP protocol version** trên từng hop khả dụng.
- **Content-Length có/không**, **chunked có/không** trên HTTP/1.1, nhưng không lưu lại header nhạy cảm.
- Thời gian **serialize**, chờ pool, kết nối, upload, đợi response và đọc response body.
- Tỉ lệ **411**, **413**, **400** framing, timeout, connection reset, cancel.
- Số request đang upload, kích thước buffer, queue và số lần retry/redirect.

Khi ghi log, hạn chế nội dung body có token, mật khẩu hoặc dữ liệu cá nhân. Không ghi toàn bộ byte stream vào log để chẩn đoán framing nếu không có nhu cầu đặc biệt và cơ chế bảo vệ. Dùng metric label theo endpoint/template, tránh gắn ID động hoặc độ dài chi tiết từng request vào nhãn có cardinality cao.

Một quy trình chẩn đoán thường hiệu quả:

1. **Xác nhận trạng thái và thời điểm lỗi**: lỗi ngay sau header (411/413 sớm), trong lúc upload hay khi đọc response.
2. **Xác nhận byte nguồn**: payload sau serialize/encode/compress có kích thước bao nhiêu?
3. **Xác nhận transport**: loại BodyPublisher/BodyInserter, request factory, phiên bản HTTP, proxy.
4. **Kiểm tra ranh giới**: Content-Length do ai tạo? Chunked hay DATA frames? Có layer rebuffer/reframe?
5. **Kiểm tra giới hạn**: server, proxy, client memory, deadline và khả năng replay.
6. **Kiểm thử tái hiện trên một upstream giả lập**: body nhỏ/lớn, UTF-8, stream, ngắt giữa chừng và concurrency.

## 16. Chọn cách gửi body theo tình huống

| Nhu cầu thực tế | Hướng chọn | Cần kiểm tra thêm |
| --- | --- | --- |
| JSON nhỏ, DTO thông thường | Serializer/codec của **RestClient/WebClient** hoặc **JDK ofString**. | Charset, Content-Type, kích thước byte, giới hạn response. |
| Payload nhị phân nhỏ, đã có trong RAM | **byte[]** hoặc BodyPublisher biết độ dài. | Không sửa byte sau khi tính độ dài; bộ nhớ và timeout. |
| File lớn, upstream chấp nhận streaming | Body publisher/file stream hoặc WebClient Publisher. | Hỗ trợ chunked HTTP/1.1, HTTP/2, buffer, giới hạn upload và cancel. |
| Server legacy yêu cầu Content-Length | Tạo body có độ dài **thực sự biết trước**, chọn transport phù hợp. | Không ép header sai; cân nhắc file source có kích thước cố định. |
| Upload cần tiếp tục sau lỗi | Protocol resumable upload do server định nghĩa. | Offset, chunk ID, checksum, idempotency và expiry. |
| Request có khả năng retry/redirect | Nguồn body có thể replay và chính sách xác thực/đích rõ ràng. | Tác dụng phụ, idempotency key, deadline và host cho phép. |
| Response rất lớn | Streaming body handler, output stream hoặc Flux có xử lý giới hạn. | Đọc/đóng tài nguyên, lỗi body bị cắt, backpressure, disk quota. |

### Câu hỏi tự kiểm tra

1. Vì sao **Content-Length** của chuỗi **"cà phê"** là **8** nếu gửi UTF-8, không phải **6**?
2. Nếu client gửi **Transfer-Encoding: chunked** trong HTTP/1.1, dấu hiệu nào cho biết body đã kết thúc?
3. Vì sao không thể bật **Transfer-Encoding: chunked** trên HTTP/2?
4. Với JDK **BodyPublisher.contentLength() == -1**, ứng dụng có nên tự thêm Content-Length bằng độ dài ước đoán không?
5. Một proxy chấp nhận chunked nhưng origin không chấp nhận: tại sao framing origin nhìn thấy có thể khác framing client đã phát?
6. HTTP request upload bị timeout sau khi đã phát gần hết body: khi nào được retry mà không tạo tác dụng phụ trùng?
7. Tại sao nhận **200 OK** chưa đủ để kết luận response có Content-Length lớn đã được đọc hoàn chỉnh?

**Nguyên tắc kết thúc:** Hãy để tầng HTTP quản lý framing dựa trên **body byte thực**, dùng Content-Length khi kích thước xác định và framing theo protocol khi streaming. Tránh tự ghép Content-Length/Transfer-Encoding và kiểm thử qua đúng client, connector, HTTP version và proxy mà hệ thống sẽ sử dụng. Streaming, timeout, retry và giới hạn tài nguyên cần được thiết kế cùng nhau để request vẫn an toàn khi mạng hoặc upstream hoạt động bất thường.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics, Content-Length](https://www.rfc-editor.org/rfc/rfc9110#section-8.6) — ngữ nghĩa Content-Length và các trường hợp đặc biệt.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — xác định message body length và chunked transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — DATA frames, kết thúc stream và quy tắc header.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) — message framing trên QUIC streams.
- [Java SE 21 — HttpRequest.BodyPublisher](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html) — API contentLength và phát body.
- [Java SE 21 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html) — ofString, ofByteArray, ofByteArrays, ofInputStream, fromPublisher.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, WebClient, message converters và cách gửi body.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — BodyInserters, reactive body, streaming và codec.
