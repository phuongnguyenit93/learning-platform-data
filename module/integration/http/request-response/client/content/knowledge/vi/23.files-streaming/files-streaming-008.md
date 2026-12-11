# NDJSON hoặc body theo luồng trong phạm vi một phản hồi HTTP

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, HTTP client phải xử lý đúng URI, method, headers, response, timeout, retry và vòng đời connection. Với response lớn hoặc dữ liệu liên tục phát sinh, đọc toàn bộ body vào mảng byte/chuỗi rồi mới parse có thể làm tăng memory, latency và áp lực GC. **Streaming response** cho phép ứng dụng nhận và xử lý từng phần dữ liệu khi chúng đến.

Bài thuộc chương **File và streaming**, tập trung vào **NDJSON hoặc body theo luồng trong phạm vi một phản hồi HTTP**. Ta sẽ phân biệt framing của HTTP với framing của NDJSON, đọc từng record bằng JDK HttpClient, xử lý response trong Spring RestClient, tiêu thụ Flux bằng Spring WebClient/Reactor Netty, kiểm soát backpressure, giới hạn kích thước record, đóng body đúng lúc và xử lý lỗi khi stream bị ngắt giữa chừng.

Các ví dụ sử dụng Java 17+, Jackson, Spring Framework 6.1+ và Spring WebFlux tương thích, Reactor, JUnit 5 và MockWebServer 4.x. Hãy kiểm tra phiên bản dependencies của dự án trước khi áp dụng.

> **Nguyên tắc:** HTTP response body là một luồng byte; TCP packets, HTTP/1.1 chunks và HTTP/2 DATA frames **không phải** ranh giới record nghiệp vụ. Với NDJSON, mỗi JSON value được phân tách bằng newline trong **một response body**. Hãy parse theo định dạng đã thỏa thuận, giới hạn buffer/record, giữ body mở đúng vòng đời và xử lý terminal error/cancellation rõ ràng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt buffered response, streaming response và NDJSON trong một HTTP response.
2. Giải thích vì sao TCP packet, HTTP/1.1 chunk và HTTP/2 frame không đồng nghĩa một JSON record.
3. Đọc NDJSON theo từng dòng UTF-8, xử lý LF/CRLF, EOF cuối stream và giới hạn độ dài record.
4. Phân biệt media type application/x-ndjson, application/ndjson, JSON array và Server-Sent Events (SSE).
5. Dùng JDK HttpClient BodyHandlers.ofInputStream() để xử lý response lớn mà không buffer toàn bộ.
6. Dùng Spring RestClient exchange(...) để đọc body trong callback và đóng resource đúng lifecycle.
7. Dùng Spring WebClient bodyToFlux(...) cho NDJSON và hiểu backpressure, prefetch, cancellation.
8. Phân biệt timeout lấy response headers, timeout chờ dữ liệu tiếp theo và deadline toàn stream.
9. Xử lý lỗi status trước body, lỗi decode và disconnect sau khi đã nhận một số records.
10. Thiết kế checkpoint/cursor để tiếp tục stream mà không xử lý trùng record.
11. Nhận diện proxy buffering, compression và ảnh hưởng đến thời điểm dữ liệu được chuyển tới client.
12. Kiểm thử response nhiều records, chia nhỏ tùy ý, body lỗi giữa chừng và cancellation bằng HTTP server cục bộ.
13. Theo dõi records/sec, bytes, processing lag, open duration, cancellations và incomplete responses.
14. Bảo vệ memory, CPU và dữ liệu nhạy cảm khi tiêu thụ response stream.

## 2. Streaming response trong phạm vi một HTTP exchange

Một HTTP request thông thường tạo ra một response. Body của response có thể nhỏ và được buffer, hoặc lớn và được đọc dần. Trong streaming response, client bắt đầu xử lý body trước khi toàn bộ dữ liệu được nhận.

Ví dụ endpoint xuất dữ liệu:

~~~http
GET /v1/orders/export HTTP/1.1
Host: api.partner.example
Accept: application/x-ndjson
Authorization: Bearer ACCESS_TOKEN
~~~

Server trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson; charset=utf-8
Transfer-Encoding: chunked

{"id":"A-101","status":"PAID"}
{"id":"A-102","status":"PENDING"}
{"id":"A-103","status":"CANCELLED"}
~~~

Client có thể parse từng dòng, validate và ghi nhận record tương ứng mà không cần giữ toàn bộ export trong heap.

### 2.1. Một response stream không phải nhiều HTTP responses

Trong phạm vi bài này:

- Client gửi một HTTP request.
- Server trả một status và response headers.
- Response body chứa một chuỗi byte có thể kéo dài theo thời gian.
- Nội dung body có thể gồm nhiều record NDJSON.
- Khi body hoàn tất, connection/stream được giải phóng theo transport lifecycle.

Đây **không** phải một request mới cho mỗi dòng NDJSON. Cũng không phải một HTTP response mới mỗi khi server flush một phần dữ liệu.

Nếu server cần gửi nhiều sự kiện độc lập trong thời gian dài, SSE hoặc WebSocket có thể phù hợp hơn tùy contract. NDJSON chỉ quy định cách biểu diễn các JSON values trong body; nó không tự cung cấp reconnect, event ID, acknowledgement hoặc resume protocol.

### 2.2. Phân biệt các định dạng

| Định dạng | Ví dụ body | Ranh giới dữ liệu | Phù hợp |
| --- | --- | --- | --- |
| JSON object | Một object JSON | Một JSON document | Response nhỏ |
| JSON array | Mảng nhiều object | Phần tử trong một JSON document | Danh sách vừa phải; parser streaming chuyên biệt nếu lớn |
| NDJSON | Mỗi dòng là một JSON value | Newline LF/CRLF | Export, log, batch records, event feed theo response |
| SSE | data: {...} và dòng trống | Event blocks theo SSE | Server-to-client events qua HTTP |
| Binary stream | Chuỗi byte | Theo format/protocol riêng | File download, media, archive |
| Multipart | Nhiều parts | Multipart boundary | Nhiều parts trong một body |

NDJSON thường dùng media type **application/x-ndjson**; một số hệ thống dùng **application/ndjson**. Hai bên phải thống nhất media type và charset. Đừng mặc định mọi application/json response là NDJSON chỉ vì server gửi nhiều object liên tiếp.

### 2.3. NDJSON record phải là một JSON value trên một dòng

Ví dụ hợp lệ:

~~~text
{"id":"A-101","status":"PAID"}
{"id":"A-102","status":"PENDING"}
{"id":"A-103","status":"CANCELLED"}
~~~

Ví dụ không phù hợp với NDJSON:

~~~json
[
  {"id":"A-101","status":"PAID"},
  {"id":"A-102","status":"PENDING"}
]
~~~

Đây là một JSON array duy nhất. Nếu parser đọc từng dòng, dấu ngoặc vuông không phải records riêng.

Cũng không nên pretty-print một record thành nhiều dòng:

~~~text
{
  "id": "A-101",
  "status": "PAID"
}
~~~

Newline formatting làm phá framing theo dòng. NDJSON producer cần serialize mỗi value thành **một dòng JSON hợp lệ**, không chèn newline giữa các field.

Một JSON string có thể chứa newline được escape:

~~~json
{"id":"A-101","note":"first line\nsecond line"}
~~~

Trong byte stream, ký tự backslash và n là dữ liệu JSON, không phải byte LF kết thúc record. JSON serializer chuẩn sẽ escape newline trong string. Client chỉ tách tại newline thực của NDJSON framing.

## 3. HTTP framing khác NDJSON framing

Đây là điểm dễ gây bug nhất khi đọc stream.

### 3.1. TCP packets không giữ ranh giới JSON

TCP cung cấp byte stream. Một lần InputStream.read() có thể trả:

- Nửa dòng JSON.
- Đúng một dòng.
- Ba dòng cùng lúc.
- Cuối một record cộng đầu record tiếp theo.
- Ít byte hơn buffer yêu cầu dù stream chưa kết thúc.

Không giả định một read(byte[]) tương ứng một record, một HTTP chunk hoặc một JSON object.

### 3.2. HTTP/1.1 chunked transfer coding

Với HTTP/1.1, server có thể dùng Transfer-Encoding: chunked để truyền body theo các chunks có kích thước được khai báo trong wire framing. HTTP client engine sẽ **dechunk** body trước khi đưa bytes tới ứng dụng.

Một chunk có thể chứa nửa dòng, nhiều dòng hoặc một phần bất kỳ của JSON text. Chunk size không phải NDJSON record count.

Ứng dụng **không tự set Transfer-Encoding: chunked** trong request để ép response streaming. Đây là cơ chế framing của HTTP/1.1 do transport/server quản lý. Không phải mọi HTTP version đều dùng chunked transfer coding.

### 3.3. HTTP/2 DATA frames

HTTP/2 truyền body qua DATA frames trên một stream. Một JSON record có thể bị chia qua nhiều frames; một frame cũng có thể chứa nhiều records. Client API thường ghép các frame thành byte stream cho body consumer.

HTTP/2 không dùng Transfer-Encoding: chunked theo cách HTTP/1.1 dùng. Không tự kiểm tra HTTP/2 frame boundary để parse NDJSON.

### 3.4. NDJSON framing nằm ở application layer

~~~mermaid
flowchart TD
    A["TCP byte stream"] --> B["TLS records"]
    B --> C["HTTP/1.1 chunks hoặc HTTP/2 DATA frames"]
    C --> D["HTTP client giải mã/dechunk body bytes"]
    D --> E["UTF-8 character decoding"]
    E --> F["NDJSON newline framing"]
    F --> G["Parse từng JSON value"]
    G --> H["Validate và xử lý record"]
~~~

Các lớp có thể được tối ưu/buffer ở nhiều vị trí. Chỉ **newline của NDJSON body** mới xác định record theo contract. Kích thước read buffer hay thời điểm onNext không xác định record boundary.

## 4. Header và contract của streaming endpoint

Một endpoint NDJSON nên công bố rõ:

~~~http
GET /v1/orders/export HTTP/1.1
Host: api.partner.example
Accept: application/x-ndjson
Authorization: Bearer ACCESS_TOKEN
~~~

Response có thể chứa:

~~~http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson; charset=utf-8
Cache-Control: no-store
X-Request-Id: export-7f21
~~~

Contract cần làm rõ:

- Media type và charset.
- Mỗi dòng có đúng một JSON object/value hay có thể là scalar.
- Empty lines được phép, bỏ qua hay là lỗi.
- Có newline sau record cuối hay EOF được phép kết thúc record cuối.
- Có giới hạn kích thước mỗi record và tổng response không.
- Có giới hạn thời gian giữa hai records hoặc tổng stream duration không.
- Thứ tự records có ổn định không.
- Có sequence number, cursor hoặc event ID để resume không.
- Khi stream kết thúc bình thường, làm sao biết dữ liệu đầy đủ.
- Khi stream bị ngắt, consumer cần retry từ đâu.
- Có thể nhận duplicate records khi resume không.

Không suy đoán semantics từ tên endpoint /stream. Phải có API contract rõ để consumer biết record nào đã xử lý thành công và điều kiện nào được coi là complete.

### 4.1. Content-Length và streaming

Streaming **không bắt buộc** phải dùng chunked transfer coding hoặc thiếu Content-Length. Server có thể biết trước kích thước body và vẫn để client đọc dần qua stream API. Ngược lại, response không có Content-Length không tự chứng minh đó là NDJSON.

Client không nên buffer toàn bộ chỉ để biết tổng kích thước. Nếu cần progress, có thể hiển thị bytes đã nhận khi tổng bytes được biết; nếu không biết tổng, hiển thị bytes/records đã xử lý thay vì phần trăm giả.

### 4.2. Compression

Content-Encoding: gzip có thể giảm network bytes nhưng client cần giải nén trước khi parse NDJSON. HTTP client engine thường hỗ trợ compression tùy cấu hình; kiểm tra behavior thực tế của JDK/Apache/Reactor/OkHttp connector.

Compression làm **network byte count** khác **decoded body size**. Cần giới hạn cả decompressed size/record length để chống decompression bombs. Một compressed response nhỏ có thể mở rộng thành body rất lớn.

### 4.3. Cache và proxy

Streaming response chứa dữ liệu nhạy cảm hoặc thay đổi liên tục thường cần cache policy phù hợp như Cache-Control: no-store hoặc contract riêng. Proxy có thể buffer response, làm client không nhận từng record ngay cả khi server đã flush. Không kết luận ứng dụng parse sai trước khi kiểm tra server/proxy buffering và compression.

## 5. Đọc NDJSON bằng JDK HttpClient

JDK HttpClient cung cấp nhiều body handlers:

| BodyHandler | Hành vi | Phù hợp |
| --- | --- | --- |
| BodyHandlers.ofString() | Đọc toàn bộ body vào String | Response nhỏ, bounded |
| BodyHandlers.ofByteArray() | Buffer toàn bộ bytes | File nhỏ/binary nhỏ |
| BodyHandlers.ofInputStream() | Trả InputStream để caller đọc dần | Body lớn/streaming |
| BodyHandlers.ofLines() | Trả Stream<String> theo dòng | NDJSON đơn giản, cần close stream |
| BodyHandlers.ofFile() | Ghi body vào file | Download file lớn |
| BodyHandlers.ofPublisher() | Reactive publisher của byte buffers | Custom non-blocking pipeline |

Với NDJSON, ofInputStream() cho phép kiểm tra status/header trước rồi đọc body từng dòng bằng parser có giới hạn.

### 5.1. Bounded line reader

BufferedReader.readLine() tiện nhưng không giới hạn độ dài một dòng. Một server lỗi hoặc độc hại có thể gửi một dòng rất lớn không có newline, khiến buffer nội bộ tăng theo body. Ví dụ sau giới hạn số UTF-16 characters của một record; production còn nên giới hạn bytes ở transport/decoder layer.

~~~java
import java.io.IOException;
import java.io.PushbackReader;

static String readLineBounded(
        PushbackReader reader, int maxChars) throws IOException {

    StringBuilder line = new StringBuilder(
            Math.min(maxChars, 256));
    boolean sawAny = false;

    while (true) {
        int ch = reader.read();

        if (ch == -1) {
            return sawAny ? line.toString() : null;
        }

        sawAny = true;

        if (ch == '\n') {
            return line.toString();
        }

        if (ch == '\r') {
            int next = reader.read();
            if (next != '\n' && next != -1) {
                reader.unread(next);
            }
            return line.toString();
        }

        if (line.length() >= maxChars) {
            throw new IOException(
                    "NDJSON record exceeds maxChars=" + maxChars);
        }

        line.append((char) ch);
    }
}
~~~

Hàm xử lý LF, CRLF và dòng cuối không có newline. maxChars tính character units sau decode, không phải byte count. Nếu cần byte limit nghiêm ngặt, giới hạn input bytes trước hoặc trong decoder, đồng thời nhớ UTF-8 multibyte characters có thể chiếm nhiều bytes.

**Không dùng readLine() vô hạn** trên endpoint không tin cậy. Đặt giới hạn phù hợp với schema và từ chối record vượt ngưỡng thay vì cố buffer.

### 5.2. Strict UTF-8 decoding

NDJSON thường dùng UTF-8. Có thể tạo decoder báo lỗi khi byte sequence không hợp lệ thay vì âm thầm thay thế ký tự:

~~~java
import java.io.InputStreamReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

var decoder = StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT);

var reader = new InputStreamReader(body, decoder);
var lines = new PushbackReader(reader, 1);
~~~

body là InputStream của response. Nếu producer contract cho phép BOM ở đầu stream, xác định cách bỏ BOM đúng tại byte/character đầu tiên; không tự strip mọi BOM ở đầu từng record.

### 5.3. Ví dụ đầy đủ: đọc từng OrderEvent

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.PushbackReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Locale;
import java.util.function.Consumer;

record OrderEvent(String id, String status) {}

public final class NdjsonJdkClient {
    private final HttpClient http;
    private final ObjectMapper mapper;

    public NdjsonJdkClient(HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    public long streamOrders(
            URI uri,
            String accessToken,
            Consumer<OrderEvent> consumer)
            throws IOException, InterruptedException {

        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(60))
                .header("Accept", "application/x-ndjson")
                .header("Authorization", "Bearer " + accessToken)
                .GET()
                .build();

        HttpResponse<InputStream> response = http.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() / 100 != 2) {
                throw new IOException(
                        "Export endpoint HTTP " + response.statusCode());
            }

            String contentType = response.headers()
                    .firstValue("Content-Type")
                    .orElse("");
            String mediaType = contentType.split(";", 2)[0]
                    .trim().toLowerCase(Locale.ROOT);

            if (!mediaType.equals("application/x-ndjson")
                    && !mediaType.equals("application/ndjson")) {
                throw new IOException(
                        "Unexpected Content-Type: " + mediaType);
            }

            var decoder = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT);

            try (PushbackReader reader = new PushbackReader(
                    new InputStreamReader(body, decoder), 1)) {

                long count = 0;
                String line;

                while ((line = readLineBounded(reader, 64 * 1024))
                        != null) {
                    if (line.isBlank()) {
                        throw new IOException(
                                "Empty NDJSON record is not allowed");
                    }

                    JsonNode json;
                    try {
                        json = mapper.readTree(line);
                    } catch (Exception malformed) {
                        throw new IOException(
                                "Invalid JSON record at index " + count,
                                malformed);
                    }

                    if (json == null || !json.isObject()) {
                        throw new IOException(
                                "Expected JSON object at index " + count);
                    }

                    OrderEvent event =
                            mapper.treeToValue(json, OrderEvent.class);

                    if (event.id() == null || event.id().isBlank()) {
                        throw new IOException(
                                "Missing order id at index " + count);
                    }

                    consumer.accept(event);
                    count++;
                }

                return count;
            }
        }
    }

    private static String readLineBounded(
            PushbackReader reader, int maxChars) throws IOException {

        StringBuilder line = new StringBuilder(
                Math.min(maxChars, 256));
        boolean sawAny = false;

        while (true) {
            int ch = reader.read();

            if (ch == -1) {
                return sawAny ? line.toString() : null;
            }

            sawAny = true;

            if (ch == '\n') {
                return line.toString();
            }

            if (ch == '\r') {
                int next = reader.read();
                if (next != '\n' && next != -1) {
                    reader.unread(next);
                }
                return line.toString();
            }

            if (line.length() >= maxChars) {
                throw new IOException("NDJSON record too large");
            }

            line.append((char) ch);
        }
    }
}
~~~

Đây là client đồng bộ: thread gọi streamOrders sẽ chờ network/body và thực thi consumer. Không gọi nó trên Reactor Netty event-loop. Consumer.accept nên xử lý một record trong thời gian hữu hạn; nếu consumer block lâu, stream sẽ đọc chậm theo, có thể tạo backpressure tự nhiên ở blocking read nhưng server/proxy vẫn có thể buffer.

HttpRequest.timeout(60s) không nên được xem là total deadline chắc chắn cho toàn bộ quá trình tiêu thụ InputStream sau khi headers đã được nhận. Cần thêm **stream duration/idle deadline** và cancellation phù hợp với API/runtime. try-with-resources đảm bảo body/reader được đóng khi thành công hoặc exception.

### 5.4. Status và body lifecycle

Với BodyHandlers.ofInputStream(), response body được trả dưới dạng stream. **Đóng body trong mọi nhánh**:

- 2xx: parse cho tới EOF hoặc chủ động dừng.
- 4xx/5xx: đọc diagnostic body có giới hạn nếu cần, sau đó đóng.
- Content-Type sai: đóng body rồi báo lỗi protocol.
- Parser/consumer lỗi: đóng body, không tiếp tục đọc vô hạn.
- Caller cancel/timeout: hủy request/đóng stream theo khả năng API.

Đừng trả một InputStream ra ngoài mà không định nghĩa ai sở hữu và đóng nó. Không đóng body có thể giữ connection/HTTP stream và làm cạn pool.

## 6. JDK BodyHandlers.ofLines và ofPublisher

### 6.1. ofLines cho NDJSON đơn giản

JDK có BodyHandlers.ofLines() trả body là Stream<String>. Ví dụ:

~~~java
HttpResponse<java.util.stream.Stream<String>> response =
        client.send(request, HttpResponse.BodyHandlers.ofLines());

if (response.statusCode() / 100 != 2) {
    response.body().close();
    throw new IOException("HTTP " + response.statusCode());
}

try (var lines = response.body()) {
    lines.forEach(line -> {
        // Parse một JSON value trên mỗi dòng.
        // Cần xử lý exception, empty line và record size theo contract.
    });
}
~~~

Stream phải được đóng để release resource. ofLines() tiện cho line-oriented text nhưng nếu cần giới hạn record size, strict decoder, checkpoint và error context thì custom ofInputStream() parser có thể kiểm soát tốt hơn. Đừng gọi collect(toList()) cho hàng triệu dòng vì sẽ buffer toàn bộ records.

### 6.2. ofPublisher cho pipeline byte-oriented

BodyHandlers.ofPublisher() cung cấp publisher các List<ByteBuffer> theo JDK API. Đây là mức byte-oriented; ứng dụng phải tự xử lý:

1. ByteBuffer có thể kết thúc giữa UTF-8 multibyte character.
2. Một NDJSON line có thể đi qua nhiều ByteBuffers/lists.
3. Một buffer có thể chứa nhiều lines.
4. Subscriber cần quản lý demand, cancellation và giới hạn accumulator.
5. Khi kết thúc/error, giải phóng state và không giữ buffers lâu.

Đừng decode từng ByteBuffer thành String độc lập vì multibyte UTF-8 character có thể bị chia giữa buffers. Dùng CharsetDecoder stateful hoặc thư viện reactive codec đã xử lý framing.

## 7. Spring RestClient: xử lý body trong exchange callback

Spring RestClient phù hợp với mô hình blocking. Với body lớn, tránh body(String.class) hoặc body(byte[].class) nếu mục tiêu là không buffer toàn bộ response. Dùng exchange(...) để xử lý response body ngay trong callback.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

import java.io.InputStreamReader;
import java.io.PushbackReader;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.function.Consumer;

long count = restClient.get()
        .uri("/v1/orders/export")
        .accept(MediaType.valueOf("application/x-ndjson"))
        .exchange((request, response) -> {
            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IllegalStateException(
                        "Export HTTP " + response.getStatusCode());
            }

            String contentType = response.getHeaders()
                    .getFirst("Content-Type");
            String mediaType = contentType == null ? ""
                    : contentType.split(";", 2)[0]
                            .trim().toLowerCase(Locale.ROOT);

            if (!mediaType.equals("application/x-ndjson")
                    && !mediaType.equals("application/ndjson")) {
                throw new IllegalStateException(
                        "Unexpected Content-Type: " + mediaType);
            }

            var decoder = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT);

            try (var reader = new PushbackReader(
                    new InputStreamReader(response.getBody(), decoder), 1)) {
                long processed = 0;
                String line;

                while ((line = readLineBounded(reader, 64 * 1024))
                        != null) {
                    if (line.isBlank()) {
                        throw new IllegalStateException(
                                "Empty NDJSON record");
                    }

                    JsonNode json = mapper.readTree(line);
                    OrderEvent event =
                            mapper.treeToValue(json, OrderEvent.class);

                    consumer.accept(event);
                    processed++;
                }

                return processed;
            }
        });
~~~

Đây là fragment giả định restClient, mapper, consumer, OrderEvent và readLineBounded đã được khai báo như các phần trước. Trong RestClient exchange callback, ứng dụng tự xử lý status; không dựa vào retrieve().onStatus(...) cho cùng callback này. Body được đọc **trong callback**, tránh trả stream ra ngoài sau khi framework hoàn tất response lifecycle.

Nếu consumer.accept ghi database đồng bộ, thread HTTP sẽ bị giữ trong suốt quá trình. Có thể chuyển record sang bounded queue/worker riêng, nhưng queue phải giới hạn và có chính sách reject/backpressure; đừng chuyển hàng triệu records vào một queue không giới hạn.

## 8. Spring WebClient: NDJSON thành Flux records

WebClient phù hợp khi cần reactive I/O và downstream consumer có thể xử lý theo Reactive Streams. Với Jackson codec hỗ trợ NDJSON, bodyToFlux(OrderEvent.class) có thể decode từng JSON record từ response body.

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;

Flux<OrderEvent> events = webClient.get()
        .uri("/v1/orders/export")
        .accept(MediaType.parseMediaType("application/x-ndjson"))
        .retrieve()
        .onStatus(HttpStatusCode::isError,
                response -> response.createException())
        .bodyToFlux(OrderEvent.class);
~~~

application/x-ndjson giúp codec nhận diện streaming JSON format. Kiểm tra default codecs/custom codecs và media type của provider; nếu đối tác trả application/json nhưng body thực tế là NDJSON, cần thống nhất sửa contract hoặc cấu hình decoder tường minh. Không parse bằng split trên toàn bộ body vì sẽ buffer và copy toàn bộ response.

### 8.1. Consume theo demand

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Void> processing = events
        .limitRate(32)
        .publishOn(Schedulers.boundedElastic(), 32)
        .doOnNext(event -> processOne(event))
        .then();
~~~

- limitRate(32) điều chỉnh request demand theo batches ở vị trí operator.
- publishOn(..., 32) chuyển downstream processing sang scheduler khác với prefetch giới hạn 32.
- processOne là xử lý ứng dụng; nếu blocking, không chạy nó trên Reactor Netty event-loop.
- then() hoàn tất khi Flux hoàn tất; error giữa stream được truyền thành terminal error.

Đây là fragment; events là Flux ở phần trước và processOne do ứng dụng định nghĩa. boundedElastic có giới hạn tài nguyên theo cấu hình/runtime; nếu workload lớn, chọn scheduler/concurrency và queue phù hợp thay vì giả định vô hạn.

### 8.2. Không collectList cho response lớn

Anti-pattern:

~~~java
Mono<List<OrderEvent>> all = events.collectList();
~~~

collectList() giữ mọi record trong memory đến khi stream hoàn tất. Với export hàng triệu dòng, memory tăng theo tổng payload và có thể gây OOM. Hãy xử lý từng record, batch theo kích thước hữu hạn hoặc ghi ra storage theo streaming.

### 8.3. Backpressure có giới hạn ở đâu?

Reactive Streams cho phép downstream điều khiển demand upstream trong pipeline, nhưng **không bảo đảm mọi server/proxy/network layer đều dừng phát byte ngay lập tức**. Transport có socket buffers, codec buffers, prefetch queues, proxy buffers và server write queues.

Thiết kế cần kiểm soát:

- Decoder maximum in-memory size.
- Số records đang được xử lý đồng thời.
- Prefetch/publishOn queue.
- Bounded downstream work queue.
- Maximum record size.
- Maximum stream duration/idle gap.
- Cancellation propagation.
- Server/proxy buffering.

Ví dụ cấu hình WebClient codec:

~~~java
WebClient boundedWebClient = WebClient.builder()
        .codecs(codecs -> codecs.defaultCodecs()
                .maxInMemorySize(64 * 1024))
        .build();
~~~

Giới hạn này bảo vệ phần buffering của codecs theo semantics của Spring version; không được diễn giải thành hard limit tổng bytes của toàn bộ stream. Với NDJSON, mỗi record vẫn cần giới hạn kích thước; nếu một JSON record đơn lẻ quá lớn, codec có thể báo DataBufferLimitException hoặc lỗi tương ứng.

### 8.4. Xử lý record lỗi và terminal error

Một NDJSON stream có thể gồm 100 records hợp lệ rồi record 101 sai JSON. Khi đó Flux thường kết thúc bằng error. Không âm thầm biến lỗi thành Flux.empty() rồi coi toàn export thành công.

Có thể map lỗi để thêm context (record index, request ID) nhưng không log raw payload chứa dữ liệu nhạy cảm. Nếu contract cho phép bỏ qua một record lỗi, hãy có metric/limit và quy tắc rõ; bỏ qua mọi lỗi decode có thể làm dữ liệu thiếu mà job vẫn báo success.

## 9. Một response stream có lifecycle rõ ràng

HTTP response body là resource. Trong lúc đọc:

- Connection/HTTP2 stream có thể vẫn đang được giữ.
- Flow control/window có thể bị ảnh hưởng bởi consumer đọc chậm.
- Response body cần được consume hoặc cancel/close.
- Connection có thể được reuse sau khi body kết thúc và engine xử lý lifecycle tương ứng.

### 9.1. Khi nào release body?

| API | Kết thúc body hợp lý | Bẫy |
| --- | --- | --- |
| JDK ofInputStream() | Đọc EOF hoặc close/cancel stream | Chỉ nhận headers không có nghĩa body đã hoàn tất |
| JDK ofLines() | Stream được consume hoặc close | Không collect tất cả records |
| RestClient exchange | Xử lý/đóng body trong callback | Không trả raw InputStream ra ngoài mà không chuyển ownership rõ |
| WebClient bodyToFlux | Publisher complete/error/cancel và buffers được release | Không giữ DataBuffer thủ công sai lifecycle |
| Apache HC5 response handler | Handler xử lý/đóng entity đúng API | Raw response không đóng làm cạn pool |
| OkHttp ResponseBody | Đọc xong/close | Header đến chưa có nghĩa connection đã rảnh |

### 9.2. Consumer chậm

Nếu processOne chậm hơn tốc độ server tạo records:

- Blocking reader sẽ đọc chậm hơn; OS/transport buffers có thể đầy và TCP flow control giảm tốc độ gửi.
- Reactive subscriber giảm demand; một số layers vẫn có prefetch/buffer hữu hạn.
- Proxy hoặc server có thể buffer trước khi TCP backpressure truyền ngược.
- Queue ứng dụng không giới hạn có thể che giấu consumer chậm cho tới khi heap cạn.

Đo **processing lag** và pending queue. Nếu cần parallel processing, dùng concurrency hữu hạn và giữ thứ tự/commit semantics nếu nghiệp vụ yêu cầu.

### 9.3. Hủy stream

Người dùng hủy download, deadline hết hoặc consumer không còn cần dữ liệu:

- JDK: đóng InputStream/cancel request theo API đang dùng.
- WebClient: cancel subscription; đảm bảo connector giải phóng response/body.
- RestClient: thoát callback và đóng body.
- Server có thể tiếp tục tính toán nếu cancellation không được propagate hoặc đã thực hiện side effect.

**Cancel không phải rollback.** Nếu stream là export read-only, cancellation thường chỉ dừng truyền dữ liệu. Nếu response đại diện một command/job, phải có API trạng thái/hủy nghiệp vụ riêng.

## 10. Timeout: response timeout không phải idle timeout của stream

Một stream có thể mở lâu nhưng vẫn khỏe nếu liên tục phát records. Ngược lại, stream có thể bị treo giữa hai records trong thời gian dài. Cần phân biệt:

| Deadline/timeout | Phạm vi | Ví dụ |
| --- | --- | --- |
| Connection timeout | Mở TCP connection mới | DNS/TCP/TLS setup theo engine |
| Response/header timeout | Chờ response bắt đầu/headers | Request timeout/response timeout theo client |
| Inter-record idle timeout | Thời gian tối đa không có byte/record mới | Không nhận record trong 30 giây |
| Whole-stream deadline | Tổng thời gian của toàn response | Export tối đa 10 phút |
| Consumer processing deadline | Thời gian xử lý mỗi record/batch | Một record xử lý không quá 2 giây |
| Business job deadline | Tổng acquire, stream, persist và finalize | Job hoàn tất trong SLA |

HttpRequest.timeout(...), Apache response timeout và Reactor Netty response timeout có semantics riêng theo implementation/version; không tự coi một trong số đó là **idle timeout giữa mọi NDJSON records**. Với reactive pipeline, Flux.timeout(Duration) có thể đặt timeout theo tín hiệu tiếp theo, nhưng cần hiểu placement/operator semantics và reset behavior. Whole-stream deadline và inter-record idle timeout là hai policy khác nhau.

### 10.1. Timeout sau một phần response

Giả sử server đã gửi 10.000 records rồi connection reset. Client không thể trả về “export thành công” chỉ vì đã xử lý nhiều dòng. Cần biết:

- Server có gửi completion marker/record cuối không?
- Có tổng record count hoặc checksum không?
- Có cursor/sequence để resume không?
- Consumer đã commit record nào?
- Nếu retry, có thể nhận duplicate records không?

Nếu không có completion protocol, EOF bình thường có thể là điều kiện kết thúc transport nhưng chưa chắc xác nhận **business completeness**.

## 11. Lỗi giữa stream và chiến lược tiếp tục

### 11.1. Status lỗi trước khi body bắt đầu

Nếu server trả 401/403/429/503 trước khi gửi body, xử lý theo status:

- 401: kiểm tra authentication/token.
- 403: authorization/scope.
- 429: rate limit và Retry-After.
- 5xx: transient availability theo contract.

Đọc error body có giới hạn, không buffer một trang lỗi vô hạn.

### 11.2. Lỗi sau khi body đã bắt đầu

Sau khi đã nhận một phần NDJSON:

- Parser có thể đã commit một số records.
- Stream có thể kết thúc giữa một JSON line.
- Connection có thể reset hoặc timeout.
- Client không thể tự động replay response từ byte đầu mà bảo đảm không duplicate side effects.
- HTTP status đã được gửi từ đầu thường không thể đổi thành một status mới khi stream lỗi sau đó.

Vì vậy, stream consumer nên thiết kế **at-least-once + idempotent processing** hoặc một cơ chế checkpoint/ack rõ ràng.

### 11.3. Cursor/sequence và checkpoint

Một record có thể chứa sequence:

~~~json
{"sequence":1001,"id":"A-101","status":"PAID"}
{"sequence":1002,"id":"A-102","status":"PENDING"}
~~~

Consumer lưu checkpoint sau khi record được **xử lý và commit thành công**, không chỉ sau khi bytes được nhận. Khi reconnect, gửi cursor/offset theo contract, ví dụ:

~~~http
GET /v1/orders/events?after=1002 HTTP/1.1
Accept: application/x-ndjson
~~~

Nếu server chỉ hỗ trợ export snapshot, có thể cần pageToken, snapshotId hoặc range key. Không tự phát minh query parameter; phải theo API contract.

### 11.4. Deduplicate records

Resume có thể trả lại record cuối đã nhận trước khi disconnect. Dùng event ID/sequence ổn định và idempotent sink để tránh xử lý side effect hai lần. Không deduplicate bằng JSON stringify nếu field order/timestamps có thể thay đổi.

### 11.5. Không retry mù một phần stream

Sai:

~~~java
// Anti-pattern: retry toàn bộ export sau mọi lỗi,
// trong khi một phần records đã được commit.
retry(() -> downloadAndApplyAllRecords());
~~~

Đúng hơn là retry/resume từ **checkpoint đã commit** nếu server hỗ trợ cursor và consumer idempotent. Nếu không có cursor/resume contract, cần reconciliation hoặc chạy lại snapshot với deduplication. Retry là quyết định ứng dụng, không tự xuất hiện chỉ vì HTTP client có retry handler.

## 12. NDJSON khác SSE và WebSocket

| Thuộc tính | NDJSON response | SSE | WebSocket |
| --- | --- | --- | --- |
| Transport | HTTP response body | HTTP response body | Kết nối WebSocket sau upgrade |
| Media/protocol | application/x-ndjson | text/event-stream | WebSocket subprotocol nếu có |
| Record/event framing | Newline JSON values | SSE fields, event block kết thúc bằng dòng trống | WebSocket frames/messages |
| Direction | Server → client trong response | Server → client | Hai chiều |
| Event ID/reconnect | Phải tự định nghĩa trong body/API | Có id, Last-Event-ID semantics | Phải tự định nghĩa |
| Backpressure | HTTP/Reactive stream semantics | Event stream/implementation | Message queue/buffer theo implementation |
| Phù hợp | Export, record feed, batch stream | Notifications/events | Interactive bidirectional messaging |

Không dùng parser NDJSON cho SSE chỉ vì cả hai có newline. SSE có comments, data:, event:, id:, retry: và quy tắc ghép nhiều data lines thành một event. WebSocket có framing riêng.

## 13. Proxy buffering và server flush

Một endpoint có thể tạo records đều đặn nhưng client vẫn nhận chúng theo từng đợt vì proxy/load balancer buffering. Những yếu tố ảnh hưởng:

- Reverse proxy buffering.
- Compression layer chờ đủ dữ liệu để nén hiệu quả.
- Server framework flush policy.
- CDN/gateway response transformation.
- HTTP/2 flow control.
- Network latency và socket buffers.

Nếu dùng Nginx, có thể có cấu hình/response header riêng như X-Accel-Buffering: no, nhưng đây **không phải HTTP standard header phổ quát**. Chỉ dùng khi kiến trúc thực sự có Nginx và policy cho phép. Không tắt buffering toàn cục nếu nó ảnh hưởng CPU/network hoặc security.

### 13.1. Flush không phải một record

Server có thể flush sau mỗi record, sau 100 records hoặc theo timer. Flush gợi ý dữ liệu xuống tầng dưới; nó không bảo đảm client nhận ngay lập tức một lần đọc. Client vẫn phải parse body stream theo newline.

### 13.2. Compression và flush

Compression có thể giữ dữ liệu trong buffer nội bộ để tạo block hiệu quả. Với real-time streaming, kiểm tra latency/flush behavior của compressor/proxy. Cân nhắc tắt compression cho endpoint event nhỏ nếu đo được lợi ích, nhưng không mặc định tắt cho mọi download lớn.

## 14. Giới hạn memory, CPU và record size

Một streaming client vẫn có thể OOM nếu mỗi record cực lớn hoặc consumer giữ tất cả records. Cần nhiều lớp limit:

- **Maximum line length:** chặn một NDJSON record bất thường.
- **Maximum decompressed bytes:** bảo vệ khỏi compression bomb.
- **Maximum records/job:** chống response không kết thúc.
- **Maximum stream duration:** bảo vệ connection/HTTP2 stream.
- **Bounded downstream queue:** không giữ vô hạn records chờ xử lý.
- **Bounded parallelism:** tránh tạo hàng nghìn futures.
- **JSON parser constraints:** depth, token/string size và cấu trúc theo policy thư viện.
- **Per-tenant quotas:** một tenant không chiếm hết bandwidth/worker.

Nếu record hợp lệ có thể tới 2 MB, không đặt line cap 64 KB rồi làm fail use case. Chọn ngưỡng từ schema/traffic thực và có metric về record size. Với file/binary stream, dùng byte limits/checksum thay cho NDJSON line limits.

### 14.1. Xử lý mỗi record đúng một lần là bài toán nghiệp vụ

HTTP streaming không tự cung cấp exactly-once processing. Nếu consumer ghi database rồi crash trước khi cập nhật checkpoint, record có thể được gửi lại. Nếu cập nhật checkpoint trước khi commit dữ liệu, record có thể bị mất. Thiết kế transaction/outbox/idempotency phù hợp với sink và source contract.

### 14.2. JSON schema và versioning

Mỗi line nên có schema version hoặc version nằm trong endpoint contract. Consumer cần:

- Cho phép field bổ sung nếu contract backward-compatible.
- Từ chối hoặc cách ly field/type không tương thích.
- Không coi missing required field là record thành công.
- Phân biệt lỗi schema với lỗi network.
- Có policy cho unknown event type.

Một record parse được JSON không đồng nghĩa record đúng schema nghiệp vụ.

## 15. Kiểm thử bằng MockWebServer: chunks không đồng nghĩa records

Dùng JUnit 5 và MockWebServer test dependency. MockWebServer có thể gửi response body theo chunks nhỏ để chứng minh parser không phụ thuộc ranh giới network/HTTP chunks.

### 15.1. Hai records bị chia thành nhiều chunks

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.PushbackReader;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

class NdjsonStreamingTest {

    @Test
    void parsesRecordsAcrossArbitraryHttpChunks() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            String ndjson =
                    "{\"id\":\"A-1\",\"status\":\"PAID\"}\n"
                    + "{\"id\":\"A-2\",\"status\":\"PENDING\"}\n";

            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type",
                            "application/x-ndjson; charset=utf-8")
                    .setChunkedBody(ndjson, 5));

            HttpClient client = HttpClient.newHttpClient();
            HttpRequest request = HttpRequest.newBuilder(
                    URI.create(server.url("/export").toString()))
                    .timeout(Duration.ofSeconds(5))
                    .header("Accept", "application/x-ndjson")
                    .GET()
                    .build();

            HttpResponse<InputStream> response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            assertEquals(200, response.statusCode());

            List<String> lines = new ArrayList<>();
            try (InputStream body = response.body();
                 PushbackReader reader = new PushbackReader(
                         new InputStreamReader(
                                 body, StandardCharsets.UTF_8), 1)) {
                String line;
                while ((line = NdjsonJdkClient.readLineBounded(
                        reader, 4096)) != null) {
                    lines.add(line);
                }
            }

            assertEquals(2, lines.size());
            assertTrue(lines.get(0).contains("\"A-1\""));
            assertTrue(lines.get(1).contains("\"A-2\""));
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Test gửi NDJSON thành chunks tối đa 5 bytes. Một JSON record bị chia qua nhiều chunks, nhưng line parser vẫn đọc đúng hai records. Đây là điều test muốn chứng minh: **HTTP chunk boundary không phải record boundary**.

Đoạn dùng NdjsonJdkClient.readLineBounded như helper cần được đặt static với visibility phù hợp trong test package; trong source production trước đó helper đang private, nên khi tách class hãy đổi visibility hoặc kiểm thử qua public streamOrders(...) với consumer spy. Không thay đổi parser thành split chỉ để tiện test.

### 15.2. Test CRLF và EOF không có newline

Tạo body:

~~~text
{"id":"A-1","status":"PAID"}\r\n
{"id":"A-2","status":"PENDING"}
~~~

Parser phải đọc hai records: dòng thứ nhất kết thúc bằng CRLF, dòng thứ hai kết thúc do EOF. Contract có thể yêu cầu final newline, nhưng parser cần biết rõ policy và test tương ứng. Nếu producer được quy định bắt buộc newline cuối, có thể validate thay vì tự chấp nhận.

### 15.3. Test record vượt giới hạn

Tạo một dòng dài hơn maxChars và xác minh parser báo lỗi trước khi giữ toàn bộ record. Đừng chỉ dùng body nhỏ trong unit test; kiểm tra byte/chunk behavior và không để lỗi này bị biến thành successful partial export.

### 15.4. Test disconnect giữa một JSON record

MockWebServer hỗ trợ socket policies để mô phỏng disconnect. Có thể enqueue một response với body có phần JSON dang dở và policy disconnect trong lúc truyền. Xác minh:

- Client nhận được một số records hoàn chỉnh trước lỗi.
- Record cuối không hoàn chỉnh không được parse thành công.
- Body/connection được close.
- Job được đánh dấu incomplete/error.
- Checkpoint chỉ phản ánh records đã commit.
- Retry/resume không áp dụng nếu không có cursor/idempotency contract.

API cụ thể của SocketPolicy phụ thuộc MockWebServer version; test cần chọn policy phù hợp version đang dùng, không giả định disconnect luôn xảy ra ở đúng byte boundary.

## 16. Observability cho response streaming

Một metric request duration duy nhất chưa đủ mô tả stream. Nên theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| http.client.stream.duration | Thời gian toàn response stream |
| http.client.stream.time_to_headers | Thời gian tới status/headers |
| http.client.stream.inter_record_gap | Khoảng thời gian giữa records |
| http.client.stream.records | Tổng records đã parse/commit |
| http.client.stream.bytes_received | Bytes body nhận được |
| http.client.stream.record_size | Kích thước record phân phối |
| http.client.stream.processing_lag | Thời gian từ nhận tới xử lý/commit |
| http.client.stream.cancelled | Stream bị cancel |
| http.client.stream.incomplete | Stream lỗi trước khi hoàn tất |
| http.client.stream.decode_errors | UTF-8/JSON/schema failures |
| http.client.pool.pending | Chờ connection/stream resource |
| http.client.stream.resume_count | Số lần reconnect/resume |

Đây là tên metric minh họa, không mặc định framework tự tạo. Dùng tag cardinality thấp như downstream, endpoint template, media type, status class. Không gắn order ID, raw URL, customer ID hoặc nội dung NDJSON vào metrics.

### 16.1. Log theo record index, không log raw record

Khi JSON line lỗi, log:

- Request/correlation ID.
- Endpoint template.
- Record index hoặc sequence.
- Error category (MALFORMED_UTF8, INVALID_JSON, SCHEMA_MISMATCH).
- Bytes/characters của record nếu không nhạy cảm.
- Stream state (OPEN, COMPLETED, CANCELLED, INCOMPLETE).

Không log nguyên body/record nếu có PII, access tokens hoặc dữ liệu nghiệp vụ nhạy cảm.

### 16.2. Đo bytes và records riêng

Một record JSON ngắn và một record có trường base64 lớn có thể có chi phí khác nhau. Theo dõi bytes và records đồng thời giúp phát hiện một stream có ít records nhưng payload cực lớn, hoặc rất nhiều records nhỏ gây CPU overhead.

## 17. Sai lầm thường gặp

**“Một TCP read là một JSON record.”** Sai. TCP là byte stream, read có thể trả nửa dòng hoặc nhiều dòng.

**“Một HTTP/1.1 chunk là một NDJSON record.”** Sai. Chunk framing và newline framing là hai lớp độc lập.

**“HTTP/2 DATA frame là record boundary.”** Sai. Một record có thể đi qua nhiều frames.

**“NDJSON là JSON array nhưng không có dấu ngoặc vuông.”** Không. Mỗi dòng là một JSON value độc lập, không phải một JSON document array.

**“Pretty-print JSON nhiều dòng vẫn là NDJSON.”** Không nếu newline formatting phá ranh giới record.

**“Content-Type application/json luôn có thể bodyToFlux(DTO).”** Không mặc nhiên; media type/codec phải hỗ trợ định dạng streaming đã thỏa thuận.

**“bodyToFlux nghĩa toàn bộ pipeline tự không giới hạn memory.”** Sai. Codec buffers, prefetch, queues và consumer vẫn có thể giữ dữ liệu.

**“collectList tiện nên dùng cho mọi stream.”** Sai với response lớn; nó giữ tất cả records trong memory.

**“Body đã có headers thì connection đã rảnh.”** Sai. Body stream còn mở có thể giữ connection/HTTP2 stream.

**“Để InputStream mở và trả ra ngoài không cần owner.”** Sai. Cần xác định ownership, close/cancel và resource lifecycle.

**“Response timeout luôn giới hạn thời gian giữa hai NDJSON lines.”** Không. Cần idle timeout theo semantics phù hợp.

**“Retry toàn bộ stream sau disconnect sẽ không trùng.”** Sai. Records trước lỗi có thể đã được commit.

**“EOF luôn chứng minh export đầy đủ.”** Không nếu contract cần completion marker, record count, checksum hoặc snapshot ID.

**“SSE và NDJSON đều là text có newline nên parser dùng chung.”** Sai. SSE có event framing/fields riêng.

**“Proxy buffering không ảnh hưởng streaming.”** Sai. Proxy/compression/server flush có thể gom dữ liệu thành batches.

**“Client cancel là server đã rollback.”** Sai. Cancellation không bảo đảm dừng xử lý phía server.

**“Tăng buffer để hết lỗi line too long.”** Có thể che payload bất thường và tăng memory. Xác định schema limit trước.

**“Log toàn bộ line lỗi để debug.”** Có thể lộ PII/token/business data; log metadata và error category.

## 18. Checklist triển khai

- [ ] API contract xác định rõ một response body chứa NDJSON hay format khác.
- [ ] Content-Type và charset thống nhất giữa producer/consumer.
- [ ] Mỗi NDJSON record là một JSON value trên một dòng.
- [ ] Empty-line và final-line-at-EOF policy được xác định.
- [ ] Không parse theo TCP read, HTTP chunk hoặc HTTP/2 frame.
- [ ] Dùng streaming body handler cho response lớn.
- [ ] Có giới hạn line/record size và decompressed bytes.
- [ ] UTF-8 decoding có policy lỗi rõ.
- [ ] JSON/schema validation tách khỏi network errors.
- [ ] JDK InputStream/ofLines được close trong mọi nhánh.
- [ ] RestClient xử lý body trong exchange callback và không trả raw stream thiếu ownership.
- [ ] WebClient dùng decoder/codec đúng media type cho NDJSON.
- [ ] Reactive consumer có bounded prefetch/queue và concurrency.
- [ ] Blocking record processing không chạy trên event-loop.
- [ ] Không collect toàn bộ records nếu response có thể lớn.
- [ ] Có response/header, inter-record idle và whole-stream deadline riêng.
- [ ] Consumer cancellation giải phóng body/connection/buffers.
- [ ] Proxy buffering/compression được kiểm tra ở staging.
- [ ] Disconnect giữa record làm stream incomplete, không báo success.
- [ ] Cursor/sequence/checkpoint được dùng nếu API hỗ trợ resume.
- [ ] Processing idempotent hoặc dedup khi có thể nhận duplicate.
- [ ] Retry có giới hạn và bắt đầu từ checkpoint đã commit.
- [ ] Metrics đo records, bytes, record size, latency, cancellation và incomplete streams.
- [ ] Không log raw records, access token hoặc dữ liệu nhạy cảm.
- [ ] Test chunks chia giữa record, nhiều records trong một chunk, CRLF và EOF.
- [ ] Test line quá dài, malformed UTF-8/JSON và disconnect giữa stream.
- [ ] Test body close/cancel và connection pool reuse.
- [ ] Test proxy buffering/streaming latency khi môi trường có proxy.

## 19. Bài tập thực hành tổng hợp

Bạn cần tải export Orders có thể chứa vài triệu records, mỗi record gồm id, status, sequence và updatedAt. API trả application/x-ndjson và có thể ngắt kết nối sau một thời gian.

1. Viết contract NDJSON quy định UTF-8, một JSON object mỗi dòng, LF/CRLF, empty lines và final newline.
2. Giải thích vì sao Transfer-Encoding: chunked không phải cách phân tách record.
3. Viết bounded line reader xử lý LF/CRLF/EOF, giới hạn 64 KB và strict UTF-8.
4. Dùng JDK BodyHandlers.ofInputStream() đọc từng record và commit theo batch hữu hạn.
5. Dùng BodyHandlers.ofLines() cho phiên bản đơn giản; so sánh khả năng giới hạn record với custom parser.
6. Dùng Spring RestClient exchange(...) đọc body trong callback; chứng minh response được đóng cả khi consumer ném exception.
7. Dùng WebClient bodyToFlux(OrderEvent.class) với media type NDJSON; kiểm tra codec thực tế.
8. Đặt limitRate/publishOn prefetch phù hợp và đo peak in-flight processing.
9. Viết test MockWebServer chia một JSON record qua nhiều HTTP chunks, xác minh parser vẫn đúng.
10. Viết test CRLF, final record không newline, empty line và line vượt giới hạn.
11. Mô phỏng disconnect sau record thứ 100; chỉ checkpoint records đã commit.
12. Thiết kế cursor afterSequence hoặc snapshot token theo API contract để resume.
13. Gửi lại record cuối khi resume và xác minh sink deduplicate bằng sequence/event ID.
14. Mô phỏng proxy buffering và so sánh thời gian server flush với client nhận record.
15. Thêm metrics records/sec, bytes/sec, inter-record gap, processing lag và incomplete count.
16. Thử compression gzip và giới hạn decompressed body/record size.
17. Cho consumer cancel sau 100 records; xác minh stream/body được giải phóng.
18. Kiểm tra lỗi 401/403/429/503 trước body và phân loại khác lỗi JSON giữa stream.
19. Chạy tải nhiều streams đồng thời, kiểm tra connection pool, HTTP/2 streams và memory.
20. Viết báo cáo completeness: record count, final sequence, snapshot/cursor và trạng thái complete/incomplete.

### Câu hỏi tự kiểm tra

**1.** NDJSON record được phân tách bằng gì?  
**Đáp án:** Newline LF hoặc CRLF theo contract; không phải TCP read, HTTP chunk hay HTTP/2 DATA frame.

**2.** Một HTTP response có thể chứa nhiều JSON records không?  
**Đáp án:** Có. Một response body có thể là NDJSON stream với nhiều JSON values, mỗi value trên một dòng.

**3.** Vì sao read(byte[]) không thể được dùng làm record parser?  
**Đáp án:** TCP/client reads có kích thước tùy ý, có thể chứa một phần hoặc nhiều records.

**4.** HTTP/1.1 chunked transfer có thay thế NDJSON newline không?  
**Đáp án:** Không. HTTP client dechunk ở transport layer; NDJSON newline phân tách records ở application layer.

**5.** Vì sao cần giới hạn độ dài một dòng?  
**Đáp án:** Một body không có newline hoặc record độc hại có thể khiến parser buffer quá lớn và gây memory exhaustion.

**6.** Vì sao không collectList() cho một export lớn?  
**Đáp án:** Nó giữ toàn bộ records trong memory đến khi stream kết thúc.

**7.** Khi nào RestClient nên xử lý stream?  
**Đáp án:** Trong exchange callback, nơi body được đọc và đóng trong cùng response lifecycle.

**8.** WebClient bodyToFlux() có tự bảo đảm toàn hệ thống không bao giờ buffer lớn không?  
**Đáp án:** Không. Codec limits, prefetch, downstream queues, record size và proxy/server buffers vẫn phải được kiểm soát.

**9.** Nếu connection reset sau khi 1.000 records đã commit, có thể retry toàn export không?  
**Đáp án:** Không mù quáng. Cần cursor/checkpoint và idempotent processing/dedup để tránh mất hoặc trùng records.

**10.** EOF có luôn chứng minh snapshot đã hoàn tất không?  
**Đáp án:** Không nếu contract cần completion marker, expected count, checksum hoặc snapshot metadata.

> **Ghi nhớ:** Streaming response là **một HTTP exchange có body được đọc dần**. NDJSON đặt ranh giới record bằng newline; HTTP chunking, TCP reads và HTTP/2 frames chỉ là cách truyền bytes. Dùng parser có giới hạn, đúng UTF-8, quản lý response lifecycle, backpressure và cancellation; nếu stream lỗi giữa chừng, chỉ resume từ checkpoint theo contract và xử lý duplicate một cách idempotent.
