# Giả lập connect lỗi, phản hồi chậm, mất kết nối và body bị cắt

Một HTTP client có thể hoạt động hoàn hảo khi upstream trả JSON hợp lệ trong vài mili giây, nhưng vẫn thất bại trong production khi DNS lỗi, cổng kết nối từ chối, proxy không trả lời, server gửi header rất chậm, TCP socket bị reset, hoặc response body dừng giữa chừng. Đặc biệt nguy hiểm là trường hợp client **nhận HTTP 200 nhưng dữ liệu chưa hoàn chỉnh**: nếu xử lý sai, ứng dụng có thể lưu file hỏng, ghi dữ liệu sai hoặc thực hiện retry không an toàn.

Kiểm thử HTTP client đáng tin cậy phải chủ động tạo ra các lỗi **ở đúng giai đoạn của một HTTP exchange**, không chỉ stub HTTP 500. Cách gọi `GET trả 503` đã chứng minh status handling nhưng **không** kiểm tra connection establishment, TCP read, cancellation, resource release hoặc phát hiện EOF sớm.

Bài thuộc chương **Kiểm thử client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, trong phạm vi thiết kế HTTP client đáng tin cậy từ URI, header, method, response đến authentication, timeout, retry, quản lý kết nối, observability và thử các tình huống mạng bất thường. Ví dụ sử dụng Java 17+, JDK `java.net.http.HttpClient`, Spring RestClient/WebClient, WireMock và raw TCP fixture. Đối với API phụ thuộc version, bài chỉ rõ giả định để tránh áp dụng nhầm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt connection refused, connect timeout, DNS failure, TLS handshake failure với HTTP status lỗi.
2. Tách các giai đoạn connect, chờ header, đọc body, chờ connection pool và overall deadline.
3. Giả lập response chậm bằng fixed delay và chunked dribble mà không dùng server production.
4. Mô phỏng reset/close socket trước khi có status hoặc trong lúc truyền body.
5. Phát hiện response bị cắt qua Content-Length, framing, expected size và checksum.
6. Viết test kiểm tra lỗi không bị biến thành “empty success” hoặc dữ liệu một phần.
7. Phân loại retryable/non-retryable theo HTTP method, idempotency và trạng thái của operation.
8. Kiểm tra cancellation, đóng InputStream, giải phóng DataBuffer và connection pool.
9. Kiểm soát tính quyết định của test trong CI: cổng ngẫu nhiên, timeout có biên, không phụ thuộc mạng ngoài.
10. Xây dựng test matrix, telemetry assertion và failure injection phù hợp JDK, RestClient và WebClient.

## 2. Lỗi xuất hiện ở giai đoạn nào của lời gọi HTTP?

Một request đi qua nhiều giai đoạn khác nhau:

~~~text
Ứng dụng gọi client
         |
         v
Resolve DNS / chọn proxy
         |
         v
Acquire connection từ pool
         |
         v
Mở TCP connection  ----> connection refused / connect timeout
         |
         v
TLS handshake          --> TLS handshake failure / certificate error
         |
         v
Gửi headers/body       --> broken pipe / write timeout / upload abort
         |
         v
Đợi response headers   --> upstream im lặng / slow headers
         |
         v
Nhận HTTP status       --> 200, 404, 408, 429, 503...
         |
         v
Đọc response body      --> slow body / EOF sớm / reset / bad chunk
         |
         v
Decode & validate      --> invalid JSON / Content-Length/checksum mismatch
         |
         v
Đóng body / release connection
         |
         v
Trả domain result
~~~

Hãy đặt fault **đúng vị trí**. Ví dụ server nhận TCP nhưng im lặng không gửi HTTP header chỉ kiểm tra **response wait/overall timeout**; nó không còn là test **TCP connect timeout** vì connect đã thành công.

### Vì sao giai đoạn lỗi quan trọng?

- Nếu lỗi xảy ra trước khi gửi request, có thể server chưa biết về operation.
- Nếu lỗi xảy ra **sau khi request body đã gửi**, client không thể biết server đã thực thi side effect chưa.
- HTTP 503 là **response hợp lệ có status lỗi**, không giống socket bị ngắt.
- EOF trong response body có thể để lại file/object chưa hoàn chỉnh.
- Nếu client giữ response body chưa đọc, connection pool có thể tiếp tục bị chiếm dụng.

## 3. Bảng phân biệt các dạng lỗi quan trọng

| Tình huống | Nơi lỗi | Có HTTP response/status? | Quan sát thường thấy |
| --- | --- | --- | --- |
| DNS không resolve | Trước connect | Không | `UnknownHostException` hoặc wrapper |
| Connection refused | TCP connect bị từ chối ngay | Không | `ConnectException`/connection refused |
| Connect timeout | TCP/TLS chưa thiết lập trong thời hạn | Không | `HttpConnectTimeoutException` hoặc timeout khác |
| TLS certificate invalid | TLS handshake | Không có HTTP response thông thường | `SSLHandshakeException` |
| Server accept rồi im lặng | Chờ response headers | Chưa | Request/response timeout |
| Slow headers | Response headers đến muộn | Chưa đủ | Timeout trước khi nhận response |
| HTTP 429/503 | Đã có response headers | Có | Status policy, Retry-After |
| Close/reset trước headers | Đang chờ HTTP status | Không có response hoàn chỉnh | IOException, EOF hoặc reset |
| Close/reset giữa body | Body đang đọc | Có thể đã có 200 | IOException hoặc framing/body error |
| Body cắt ngắn so với Content-Length | Sau headers, trước đủ byte | Có thể đã có 200 | Premature EOF, length mismatch |
| Chunked response thiếu chunk kết thúc | Khi parse framing | Có thể đã có 200 | Protocol/body error |
| Body đúng length nhưng sai nội dung | Decode/validate | Có thể đã có 200 | Checksum/schema mismatch |
| Slow drip từng byte | Body được gửi quá chậm | Có thể đã có 200 | Idle timeout có thể không kích hoạt, overall deadline mới bảo vệ |

Đừng assert duy nhất loại exception thấp nhất trong tất cả các client: Spring thường **wrap** IOException thành ResourceAccessException; WebClient có WebClientRequestException, Reactor Netty errors hoặc timeout từ Reactor; JDK HttpClient có IOException và các subclass. **Test nên xác nhận phân loại lỗi nghiệp vụ và hành vi cleanup**, chỉ assert exception cụ thể khi API và phiên bản đã được cố định.

## 4. Hai kịch bản thường bị nhầm: connection refused và connect timeout

**Connection refused** thường xảy ra khi hệ điều hành trả TCP RST do không có tiến trình lắng nghe cổng đích. Nó có thể thất bại gần như tức thì — **không cần đợi connect timeout**.

**Connect timeout** xảy ra khi client không thiết lập kết nối trong thời gian quy định: SYN bị drop, firewall im lặng, đường đi mạng bị blackhole hoặc quá trình TLS/connect kéo dài theo implementation.

~~~text
Connection refused:
Client --- SYN ----> Host:port không có listener
Client <-- RST ----- Host
             |
          Lỗi sớm

Connect timeout:
Client --- SYN ----> [drop silently]
        (không có response)
             |
     Hết connect deadline
~~~

### Không dùng IP “không tồn tại” làm giả lập connect timeout trong CI

Ví dụ cố định một địa chỉ 10.x.x.x hoặc IP tài liệu với hy vọng nó “không trả lời” **không quyết định**: máy test có thể có route, VPN, firewall từ chối nhanh, proxy, NAT hoặc chính sách mạng khác. Kết quả có thể là unreachable, refused, DNS failure hoặc timeout.

Nếu cần test **connect timeout thật**, dùng network proxy có khả năng drop connect có kiểm soát, network namespace/firewall được cô lập trong test harness hoặc fault-injection proxy có semantics rõ. Với CI phổ thông, có thể kiểm tra cấu hình connect timeout riêng và dùng test **server accept rồi im lặng** để xác minh response deadline; không gắn nhãn test sai.

## 5. Nên dùng công cụ nào?

| Công cụ | Tốt cho | Hạn chế |
| --- | --- | --- |
| **WireMock** | HTTP status, delay, dribble, malformed response, connection faults | Một số fault socket khác nhau theo OS |
| **OkHttp MockWebServer** | Ghi nhận request, delay headers/body, socket policy | API/package khác giữa 4.x và 5.x |
| **Raw ServerSocket** | Byte-for-byte HTTP response, Content-Length sai, EOF, thiếu chunk terminator | Cần quản lý thread/socket và tránh hang |
| **Toxiproxy** | Latency, bandwidth, timeout, reset trên proxy link | Cần container/service, không tự giống TCP SYN drop ở mọi môi trường |
| **Linux network namespace/netem/firewall** | Packet loss, delay, blackhole gần tầng mạng | Yêu cầu quyền OS/CI và setup phức tạp |
| **Spring MockRestServiceServer** | RestClient/RestTemplate request metadata và status | Không kiểm tra socket, TLS hoặc TCP faults thật |
| **Mock ExchangeFunction** | WebClient filters/mapping | Không kiểm tra Reactor Netty connection pool |
| **Local TLS HTTP server** | TLS truststore, mTLS, cert expiry, hostname mismatch | Cần test certificates và cleanup |

**Chiến lược hiệu quả:** nhiều unit tests cho mapping/status, một số integration tests với mock HTTP server cho transport faults, và một nhóm nhỏ test qua proxy/network harness cho connect timeout/circuit isolation nếu môi trường cho phép.

## 6. Thiết lập môi trường kiểm thử ổn định

Các ví dụ WireMock bên dưới giả định **WireMock 3.x standalone/library Java API**, JUnit Jupiter 5 và Java 17+. Artifact test phổ biến là `org.wiremock:wiremock` phiên bản **được pin theo dự án**; không dùng dynamic dependency version.

Gradle ví dụ (Groovy DSL, placeholders thay bằng phiên bản được phê duyệt):

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter-api:<pin-version>'
    testRuntimeOnly 'org.junit.jupiter:junit-jupiter-engine:<pin-version>'
    testImplementation 'org.wiremock:wiremock:<pin-version>'
}

test {
    useJUnitPlatform()
}
~~~

Nếu dùng Spring WebClient, cần Reactor Netty hoặc client connector phù hợp runtime; WireMock đóng vai trò server, không thay thế HTTP connector thật của client.

### Nguyên tắc chống test flaky

1. Bind **`127.0.0.1`/loopback** và cổng động, không hard-code port 8080 hoặc 9000.
2. Mỗi test có fixture độc lập, reset stubs/requests trước khi chạy.
3. Có timeout cho cả **client** và **test runner**; không để thread/socket treo vô hạn.
4. Delay tạo fault phải cách timeout đủ xa để scheduler jitter không làm đảo kết quả.
5. Không assert “chính xác 250 ms” trên CI; kiểm tra loại kết quả và giới hạn rộng hợp lý.
6. Không dựa vào response ordering trong tests chạy song song nếu dùng chung mock server.
7. Dừng mock server, proxy và mọi custom executor cuối test ngay cả khi assertion fail.
8. Không gọi Internet hoặc partner thật trong test gây lỗi mạng; dùng local fixture.
9. Để retry policy quyết định tổng attempts; tránh mock server chỉ enqueue một response rồi test chờ mãi.
10. Có cách lấy server request journal và client trace/correlation để debug khi test fail.

## 7. JDK HttpClient: cấu hình test có các timeout phân biệt

Với Java 17, tạo client dùng chung:

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(300))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(baseUri.resolve("/v1/data"))
        .timeout(Duration.ofMillis(500))
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

- `connectTimeout` chỉ áp dụng khi phải mở một connection mới; **không** tác động tới request tái sử dụng kết nối đã có.
- `HttpRequest.Builder.timeout` giới hạn thời gian chờ phản hồi theo JDK semantics. Với `BodyHandlers.ofInputStream()` phần body có thể được đọc **sau khi** `send` trả response; không xem nó là deadline duy nhất cho toàn file stream.
- `HttpConnectTimeoutException` là subclass của `HttpTimeoutException`. Test cần phân biệt theo giai đoạn lỗi và hoàn cảnh, không chỉ kiểm tra `instanceof HttpTimeoutException`.
- `HttpClient` tái sử dụng kết nối; không tạo client mới trong mỗi attempt chỉ để ép mở TCP mới.
- TLS handshake, HTTP/2 và proxy có những đường đi khác với HTTP/1.1 trực tiếp; test fixtures phải tương ứng mục tiêu đang kiểm tra.

### Bộ test WireMock tối thiểu cho JDK

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.junit.jupiter.api.Assertions.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.core.WireMockConfiguration;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class JdkHttpFaultTest {
    private WireMockServer upstream;
    private HttpClient client;

    @BeforeEach
    void startServer() {
        upstream = new WireMockServer(
                WireMockConfiguration.options().dynamicPort());
        upstream.start();
        client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofMillis(300))
                .build();
    }

    @AfterEach
    void stopServer() {
        if (upstream != null) upstream.stop();
    }

    private HttpRequest newGetRequest(String path, Duration timeout) {
        return HttpRequest.newBuilder(
                    URI.create(upstream.baseUrl() + path))
                .timeout(timeout)
                .GET()
                .build();
    }

    @Test
    void fastResponseSucceeds() throws Exception {
        upstream.stubFor(get(urlEqualTo("/ok"))
                .willReturn(aResponse()
                        .withStatus(200)
                        .withBody("ok")));

        var response = client.send(
                newGetRequest("/ok", Duration.ofSeconds(2)),
                HttpResponse.BodyHandlers.ofString());

        assertEquals(200, response.statusCode());
        assertEquals("ok", response.body());
    }

    @Test
    void slowHeadersTriggerRequestTimeout() {
        upstream.stubFor(get(urlEqualTo("/slow"))
                .willReturn(aResponse()
                        .withStatus(200)
                        .withFixedDelay(1500)
                        .withBody("late")));

        assertThrows(HttpTimeoutException.class,
                () -> client.send(
                        newGetRequest("/slow", Duration.ofMillis(250)),
                        HttpResponse.BodyHandlers.ofString()));
    }
}
~~~

**Đặc điểm:** `withFixedDelay(1500)` mô phỏng response đến muộn, thường trước khi gửi response headers. Nó không phải connect timeout: WireMock đã accept TCP connection. `HttpTimeoutException` từ JDK thể hiện timeout trong exchange; không assert rằng nó nhất thiết là `HttpConnectTimeoutException`.

Lưu ý `WireMockServer` là test fixture, không dùng cho production. Nếu một HTTP client có built-in retry, cần kiểm tra test không vô tình thành công bằng attempt thứ hai sau timeout.

## 8. Giả lập phản hồi chậm: headers, body và trickle

Có ba kiểu response chậm cần thử riêng:

| Kiểu | Mô phỏng | Timeout cần kiểm tra |
| --- | --- | --- |
| **Slow headers** | Chấp nhận TCP, giữ không trả HTTP response | Response/request deadline |
| **Slow first body byte** | Gửi status/headers, chờ lâu mới gửi body | Body read/idle/overall deadline |
| **Slow trickle** | Gửi một ít byte đều đặn, mỗi chunk rất nhỏ | **Overall deadline**, không chỉ idle timeout |

### WireMock: fixed delay

~~~java
upstream.stubFor(get(urlEqualTo("/delayed"))
        .willReturn(aResponse()
                .withStatus(200)
                .withFixedDelay(2000)
                .withHeader("Content-Type", "application/json")
                .withBody("{\"ok\":true}")));
~~~

Nếu client có deadline thấp hơn 2 giây, kỳ vọng timeout/trạng thái lỗi **trước khi** trả business success.

### WireMock: chunked dribble delay

~~~java
upstream.stubFor(get(urlEqualTo("/slow-body"))
        .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "text/plain")
                .withBody("abcdefghijklmnopqrstuvwxyz")
                .withChunkedDribbleDelay(8, 2400)));
~~~

`withChunkedDribbleDelay(chunks, totalDurationMs)` gửi body từng phần theo thời gian (theo khả năng của WireMock version). Điều này hữu ích để kiểm tra client tiêu thụ stream chậm, retry budget, cancellation và **tổng thời hạn**.

### Idle/read timeout không đồng nhất với total deadline

Giả sử idle timeout là 1 giây và server cứ 700 ms lại gửi một byte. Không có khoảng dừng nào vượt 1 giây, nên **idle timeout có thể không kích hoạt** dù 10 KiB mất nhiều giờ để tải. Một overall deadline 3 giây vẫn cần dừng operation khi hết hạn.

Một test tốt dùng clock/scheduler có kiểm soát hoặc local server drip body thực, rồi assert **operation kết thúc theo overall deadline**; đừng chỉ kiểm tra `responseTimeout` rồi suy đó là giới hạn toàn giao dịch ở mọi thư viện.

## 9. Lỗi “mất kết nối” cần phân biệt trước và sau response headers

Các kịch bản:

~~~text
A. Reset trước response:
Client -> Request sent -> [RST / EOF] -> Không có HTTP status

B. Reset giữa headers:
Client <- "HTTP/1.1 20..." rồi close -> Status line không hoàn chỉnh

C. Reset trong body:
Client <- HTTP/1.1 200 OK, Content-Length: 1000
Client <- 200 bytes, rồi RST/FIN -> Có headers 200, body chưa đủ

D. Close sau đúng Content-Length:
Client <- HTTP/1.1 200 OK, Content-Length: 1000
Client <- 1000 bytes, rồi FIN -> Thành công bình thường theo framing
~~~

**Không xem mọi “connection close” là lỗi.** HTTP/1.1 có thể dùng `Connection: close` sau một response hoàn chỉnh. Chỉ khi framing/body/contract bị vi phạm hoặc I/O thất bại thì đó mới là lỗi.

### WireMock fault injection

WireMock hỗ trợ các fault enum phổ biến:
 
| Fault | Hành vi thường dùng |
| --- | --- |
| `Fault.EMPTY_RESPONSE` | Đóng mà không trả HTTP response |
| `Fault.RANDOM_DATA_THEN_CLOSE` | Gửi byte không phải HTTP hợp lệ rồi đóng |
| `Fault.MALFORMED_RESPONSE_CHUNK` | Gửi response rồi một chunk hỏng |
| `Fault.CONNECTION_RESET_BY_PEER` | Thử socket RST, hành vi có thể khác OS |

Ví dụ:

~~~java
import com.github.tomakehurst.wiremock.http.Fault;

upstream.stubFor(get(urlEqualTo("/reset"))
        .willReturn(aResponse()
                .withFault(Fault.CONNECTION_RESET_BY_PEER)));

upstream.stubFor(get(urlEqualTo("/empty"))
        .willReturn(aResponse()
                .withFault(Fault.EMPTY_RESPONSE)));

upstream.stubFor(get(urlEqualTo("/bad-chunk"))
        .willReturn(aResponse()
                .withFault(Fault.MALFORMED_RESPONSE_CHUNK)));
~~~

**Quan trọng trên Windows:** WireMock ghi nhận `CONNECTION_RESET_BY_PEER` sử dụng SO_LINGER=0 và có thể hoạt động không giống Linux/macOS, thậm chí giống hang thay vì reset. Đừng assert đúng chuỗi exception “Connection reset by peer” trên mọi OS. Với CI đa nền tảng, dùng fault `EMPTY_RESPONSE`/raw TCP fixture và assert **không có business success, kết thúc có deadline, cleanup hoàn chỉnh**; dành test bắt đúng TCP RST cho môi trường đã kiểm soát.

### Reset không phải HTTP 500

Nếu không có response headers hoàn chỉnh, không nên bọc lỗi thành `status=500` như thể server đã trả 500. Trong metrics dùng error category như `CONNECT_RESET`, `UPSTREAM_EOF`, `IO_FAILURE`, status `IO_ERROR`/`UNKNOWN` tùy convention; giữ khác biệt với upstream HTTP 5xx thực.

## 10. Body bị cắt: HTTP 200 vẫn có thể là thất bại

Xét response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1000
Connection: close

hello
~~~

HTTP headers tuyên bố body 1000 byte nhưng chỉ gửi 5 byte. Client phải nhận biết **body chưa hoàn tất**. Phát hiện có thể xảy ra trong HTTP parser, khi đọc InputStream, lúc giải mã JSON hoặc ở bước kiểm tra kích thước/checksum của ứng dụng.

Các dạng thiếu dữ liệu:

- **Content-Length mismatch:** body có ít byte hơn header.
- **Chunked incomplete:** thiếu chunk cuối `0\r\n\r\n`, hoặc chunk size không khớp.
- **Compressed body truncated:** gzip stream bị cắt, CRC/trailer không đủ hoặc decoder lỗi.
- **JSON truncated:** response kết thúc giữa string/object/array, parser không hoàn tất.
- **Streaming NDJSON:** nhiều record đầu hợp lệ nhưng stream dừng giữa record cuối.
- **Response không có declared length:** clean EOF có thể được xem là kết thúc hợp lệ ở tầng HTTP; ứng dụng cần **expected size/checksum/record count** từ contract nếu muốn nhận diện bị cắt.

### HTTP framing không thay thế application integrity

Với `Content-Length: 1000` và 1000 byte đã đến đủ, server vẫn có thể trả **nội dung sai**. Đối với file/artifact, dùng expected SHA-256 từ manifest đáng tin cậy; với JSON, kiểm tra schema, field bắt buộc, tổng bản ghi, pagination completeness và semantic constraints.

Không coi `HTTP 200 + InputStream trả EOF` là “file hợp lệ” khi hợp đồng yêu cầu checksum hoặc kích thước xác định.

## 11. Raw TCP fixture mô phỏng thiếu body byte-for-byte

Đôi khi HTTP mock framework tự sửa `Content-Length` hoặc xử lý framing đúng thay bạn. Với bài test chuyên về EOF sớm, dùng `ServerSocket` để kiểm soát từng byte trên dây.

Ví dụ dưới tạo **one-shot HTTP/1.1 server** trên loopback, trả `Content-Length: 1000` nhưng chỉ gửi `hello`. Mã giả định Java 17+ và JUnit Jupiter.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.io.IOException;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class TruncatedBodyTest {

    @Test
    void rejectsShortBodyEvenAfterHttp200() throws Exception {
        try (ServerSocket server = new ServerSocket(
                0, 1, InetAddress.getByName("127.0.0.1"))) {
            server.setSoTimeout(3000);
            ExecutorService worker =
                    Executors.newSingleThreadExecutor();

            try {
                Future<?> sent = worker.submit(() -> {
                    try (Socket socket = server.accept()) {
                        socket.setSoTimeout(2000);

                        // Đọc request headers để client-server giao tiếp đúng.
                        int matched = 0;
                        byte[] terminator = {'\r', '\n', '\r', '\n'};
                        while (matched < terminator.length) {
                            int value = socket.getInputStream().read();
                            if (value == -1) {
                                throw new IOException("Request EOF");
                            }
                            matched = value == terminator[matched]
                                    ? matched + 1
                                    : value == terminator[0] ? 1 : 0;
                        }

                        byte[] wire = (
                                "HTTP/1.1 200 OK\r\n"
                              + "Content-Type: application/octet-stream\r\n"
                              + "Content-Length: 1000\r\n"
                              + "Connection: close\r\n"
                              + "\r\n"
                              + "hello").getBytes(StandardCharsets.US_ASCII);
                        socket.getOutputStream().write(wire);
                        socket.getOutputStream().flush();
                        // Đóng socket trước khi đủ 1000 byte.
                    } catch (IOException error) {
                        throw new java.io.UncheckedIOException(error);
                    }
                });

                URI uri = URI.create(
                        "http://127.0.0.1:" + server.getLocalPort() + "/data");
                HttpClient client = HttpClient.newBuilder()
                        .connectTimeout(Duration.ofSeconds(1))
                        .version(HttpClient.Version.HTTP_1_1)
                        .build();

                HttpRequest request = HttpRequest.newBuilder(uri)
                        .timeout(Duration.ofSeconds(3))
                        .GET()
                        .build();

                // IOException có thể xuất hiện ngay trong send() hoặc
                // khi readAllBytes() nhận EOF sớm, tùy JDK body handler.
                assertThrows(IOException.class, () -> {
                    HttpResponse<java.io.InputStream> response = client.send(
                            request, HttpResponse.BodyHandlers.ofInputStream());
                    try (var body = response.body()) {
                        byte[] bytes = body.readAllBytes();
                        if (bytes.length != 1000) {
                            throw new IOException("Truncated body");
                        }
                    }
                });

                sent.get(3, TimeUnit.SECONDS);
            } finally {
                worker.shutdownNow();
            }
        }
    }
}
~~~

**Vì sao test có kiểm tra `bytes.length != 1000`?** Một transport/JDK có thể ném IOException vì framing thiếu; nếu không ném, application vẫn phải từ chối khi số byte thực không khớp expected length. Test vì thế kiểm tra **invariant end-to-end**, không phụ thuộc hoàn toàn vào một subtype exception.

### Giới hạn của fixture

- Server chỉ phục vụ **một kết nối**. Client không được bật retry tự động có thể tạo lần thứ hai ngoài fixture.
- `get(3, TimeUnit.SECONDS)` giúp phát hiện worker bị kẹt; nếu timeout, teardown đóng socket và executor.
- `readAllBytes()` chỉ dùng cho body nhỏ của test, **không** dùng nguyên mẫu với file lớn. Production phải stream và có maxBytes.
- Code kiểm tra raw HTTP/1.1 trực tiếp; TLS, proxy và HTTP/2 cần fixtures riêng.
- Socket close sau partial body là FIN; muốn test TCP RST chính xác phải dùng SO_LINGER/traffic proxy trên môi trường phù hợp.
- Test này xác nhận phát hiện body thiếu nhưng **chưa** kiểm tra file temp được dọn; có thể bổ sung storage integration test.

## 12. HTTP chunked transfer bị cắt

HTTP/1.1 chunked transfer dùng framing:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

5
hello
0

~~~

Trong wire format thật, mỗi dòng kết thúc bằng CRLF. Chunk kết thúc kích thước 0 là dấu xác nhận body đã hoàn tất. Nếu socket đóng sau:

~~~text
HTTP/1.1 200 OK\r\n
Transfer-Encoding: chunked\r\n
\r\n
5\r\n
hello\r\n
~~~

và **không** gửi `0\r\n\r\n`, response là incomplete. Một mock server raw có thể tạo đúng tình huống này. Client nên báo protocol/IO failure hoặc tầng validation phải từ chối kết quả, không trả business success.

**Chú ý:** không nhầm HTTP/1.1 chunked framing với cách transport chia TCP packets; một chunk HTTP có thể trải nhiều TCP segments, và HTTP/2 không dùng Transfer-Encoding: chunked theo cùng cơ chế.

## 13. Khi không có Content-Length: phải có contract khác

Response HTTP/1.1 `Connection: close` và không có `Content-Length`/chunking có thể dùng EOF để báo kết thúc message. Nếu server chỉ gửi nửa dữ liệu rồi đóng một cách “hợp lệ” theo framing, client không thể tự biết từ protocol rằng còn nửa kia.

Giải pháp theo use case:

| Use case | Cách xác minh |
| --- | --- |
| Artifact/file | Trusted expected size và SHA-256 |
| JSON một object | Parse toàn document, required fields, semantic checks |
| CSV import | Expected record count, checksum hoặc manifest |
| NDJSON streaming | End-of-stream marker hoặc sequence/checkpoint theo contract |
| Paginated API | next cursor, hasMore, totalCount hoặc consistency token |
| Binary protocol | Length prefix, checksum, sequence, final frame |
| Event stream vô hạn | Idle heartbeat và cancellation, không yêu cầu EOF như file |

Với artifact, quy trình an toàn:

~~~text
HTTP stream
    |
    v
Temp file + running SHA-256
    |
    v
Đọc đủ EOF / verify framing
    |
    v
Compare actualBytes == expectedBytes
    |
    v
Compare SHA-256 với trusted manifest
    |
  +----+
  |    |
 Match Mismatch/error
  |       |
  v       v
Publish   Delete temp
~~~

Dữ liệu **chưa verified** không được xuất hiện dưới final filename hoặc đưa vào business state như bản hoàn chỉnh.

## 14. Spring RestClient: thử read timeout với server thật

RestClient có thể dùng nhiều `ClientHttpRequestFactory` khác nhau. Để test có ý nghĩa, hãy **chốt request factory** thay vì mặc định mọi HTTP implementation xử lý timeout giống nhau.

Ví dụ Spring Framework 6.1+, Java 17 và WireMock:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static org.junit.jupiter.api.Assertions.assertThrows;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.core.WireMockConfiguration;
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

class RestClientSlowResponseTest {

    @Test
    void slowServerIsRejectedByReadTimeout() {
        WireMockServer upstream = new WireMockServer(
                WireMockConfiguration.options().dynamicPort());
        upstream.start();

        try {
            upstream.stubFor(get(urlEqualTo("/slow"))
                    .willReturn(aResponse()
                            .withStatus(200)
                            .withFixedDelay(1500)
                            .withBody("late")));

            SimpleClientHttpRequestFactory transport =
                    new SimpleClientHttpRequestFactory();
            transport.setConnectTimeout(Duration.ofMillis(300));
            transport.setReadTimeout(Duration.ofMillis(250));

            RestClient client = RestClient.builder()
                    .baseUrl(upstream.baseUrl())
                    .requestFactory(transport)
                    .build();

            assertThrows(ResourceAccessException.class,
                    () -> client.get()
                            .uri("/slow")
                            .retrieve()
                            .body(String.class));
        } finally {
            upstream.stop();
        }
    }
}
~~~

### Vì sao không phải connect timeout?

WireMock đã bind và accept TCP connection. `withFixedDelay` làm chậm response, còn `setReadTimeout` giới hạn chờ dữ liệu trên underlying URLConnection. Test xác minh lỗi trong **giai đoạn đọc/chờ response**, không phải `HttpConnectTimeoutException`.

`SimpleClientHttpRequestFactory` không đại diện cho Apache HttpClient 5 hay Reactor Netty. Trong production, kiểm thử **chính request factory** mà ứng dụng dùng. Với Spring Framework 6.2+, `HttpComponentsClientHttpRequestFactory` hỗ trợ response/read timeout, nhưng semantics theo Apache HttpClient và pool riêng; phải xác minh phiên bản.

Không chỉ assert `ResourceAccessException` mà bỏ qua nguyên nhân: DNS, TLS handshake và connection refused cũng có thể được wrapper thành lỗi I/O. Adapter nên phân loại reason code khi khả thi, nhưng không dựa cứng vào message theo OS.

## 15. Spring WebClient: slow response, timeout và cancellation

WebClient trả `Mono`/`Flux`; một request thường chỉ thực thi khi có subscriber. `timeout(Duration)` của Reactor giới hạn thời gian chờ signal từ publisher, nhưng đặt trên Flux và Mono có ý nghĩa khác nhau.

Ví dụ JUnit + reactor-test:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

import com.github.tomakehurst.wiremock.WireMockServer;
import com.github.tomakehurst.wiremock.core.WireMockConfiguration;
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class WebClientDelayTest {

    @Test
    void slowResponseTimesOut() {
        WireMockServer upstream = new WireMockServer(
                WireMockConfiguration.options().dynamicPort());
        upstream.start();
        try {
            upstream.stubFor(get(urlEqualTo("/slow"))
                    .willReturn(aResponse()
                            .withStatus(200)
                            .withFixedDelay(1500)
                            .withBody("late")));

            WebClient client = WebClient.builder()
                    .baseUrl(upstream.baseUrl())
                    .build();

            Mono<String> operation = client.get()
                    .uri("/slow")
                    .retrieve()
                    .bodyToMono(String.class)
                    .timeout(Duration.ofMillis(250));

            StepVerifier.create(operation)
                    .expectError(TimeoutException.class)
                    .verify(Duration.ofSeconds(3));
        } finally {
            upstream.stop();
        }
    }
}
~~~

`StepVerifier` cần `reactor-test` test dependency. Test này chứng minh Reactor timeout ở tầng operation và expected error; nó **chưa** chứng minh socket đã được giải phóng trong thời gian xác định. Muốn chứng minh cleanup, chạy thêm integration test với Reactor Netty và pool metrics/active connections.

### Timeout trên Flux có thể chỉ là idle timeout

~~~java
Flux<DataBuffer> chunks = client.get()
        .uri("/stream")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .timeout(Duration.ofSeconds(1));
~~~

Nếu upstream cứ mỗi 700 ms gửi một buffer, mỗi `onNext` có thể reset bộ đếm timeout, nên stream có thể kéo dài vô hạn. Một **overall deadline** phải bọc toàn bộ workflow bao gồm đọc/ghi/validate stream, hoặc dùng một `Mono<Void>` chỉ hoàn tất khi đã xử lý xong body rồi giới hạn thời gian completion.

Snippet `Flux<DataBuffer>` trên chỉ minh họa semantics; nếu tự nhận DataBuffer phải release đúng cách theo Spring version, kể cả error/cancel/discard. Không mang đoạn code này vào production như consumer hoàn chỉnh.

### Reactor Netty responseTimeout không tự là overall deadline

~~~java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 300)
        .responseTimeout(Duration.ofSeconds(1));

WebClient client = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

Reactor Netty `responseTimeout` xử lý response timeout theo transport implementation. Nó không thay thế thời hạn tổng bao gồm pool acquire, backoff, retries, parsing và fallback. Khi test thực tế, có thể cần cấu hình `ConnectionProvider` riêng và dispose bởi chủ sở hữu.

## 16. JDK HttpClient: BodyHandler quyết định thời điểm hoàn tất

### BodyHandlers.ofString()

~~~java
var response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

Khi `send` trả thành công, body đã được xử lý thành String; phù hợp với payload nhỏ và có giới hạn. Không dùng cho file nhiều gigabyte.

### BodyHandlers.ofInputStream()

~~~java
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    // Caller chủ động đọc và kiểm tra byte đến EOF.
}
~~~

Với `ofInputStream()`, `send` có thể trả sau khi response headers tới, **trước khi body được đọc hết**. Do đó:

1. Test tổng thời gian download không chỉ đo quanh `send()`.
2. Test cancellation phải đóng body stream khi dừng.
3. Test truncation tiêu thụ stream và xác minh expected size/checksum.
4. `HttpRequest.timeout` không nên xem là deadline duy nhất khi caller còn giữ InputStream.
5. Nếu thread đọc bị kẹt, cần chính sách deadline và cleanup độc lập.

### `HttpConnectTimeoutException` và `HttpTimeoutException`

`HttpConnectTimeoutException` mô tả connect phase vượt timeout; `HttpTimeoutException` mô tả không nhận response trong giới hạn. Đừng kỳ vọng slow headers của một server đã accept socket sẽ tạo `HttpConnectTimeoutException`.

## 17. Kiểm thử retry: lỗi, ngân sách attempts và idempotency

Một test chỉ chứng minh “lần hai thành công” là chưa đủ. Cần kiểm tra:

- Tổng attempts và backoff/jitter đúng policy.
- Không retry HTTP 400/401/403, schema failure hoặc cancellation theo policy.
- Retry-After có được tôn trọng và vẫn nằm trong total deadline.
- Mutation không idempotent được bảo vệ bằng key hoặc reconciliation.
- Response trước đó được close/cancel, không giữ connection qua attempt kế tiếp.
- Metrics phân biệt HTTP attempts và business operation.

### WireMock scenario: GET 503 rồi 200

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.stubbing.Scenario.STARTED;

upstream.stubFor(get(urlEqualTo("/inventory/SKU-42"))
        .inScenario("temporary-outage")
        .whenScenarioStateIs(STARTED)
        .willReturn(aResponse().withStatus(503))
        .willSetStateTo("recovered"));

upstream.stubFor(get(urlEqualTo("/inventory/SKU-42"))
        .inScenario("temporary-outage")
        .whenScenarioStateIs("recovered")
        .willReturn(aResponse()
                .withStatus(200)
                .withBody("{\"quantity\":7}")));
~~~

Sau khi gọi **application retry policy**:

~~~java
// Đặt trong test class có WireMockServer upstream.
upstream.verify(2, getRequestedFor(
        urlEqualTo("/inventory/SKU-42")));
~~~

Không giả định JDK HttpClient hoặc RestClient mặc định tự retry HTTP 503. Mock chỉ thiết lập response; retry phải do code/test policy thật thực hiện. Nếu test endpoint có built-in retry transport, kiểm tra và điều chỉnh để không nhân số attempts.

### Vì sao POST timeout sau khi upload rất nguy hiểm?

Server có thể nhận trọn request, tạo payment, commit và **mất socket trước khi response tới client**. Client chỉ thấy IOException nhưng server đã thực thi side effect. Nếu tự retry POST không có idempotency key, có thể tạo giao dịch thứ hai.

Test tình huống mất response của POST phải chứng minh **không replay mù quáng**, hoặc với idempotency key phải xác minh server chỉ tạo một hiệu ứng cho cùng key. Khi chưa biết outcome, chọn reconciliation/query status thay vì diễn giải lỗi mạng là transaction chưa chạy.

### 429 Retry-After và overall deadline

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

Nếu deadline tổng còn 2 giây, **không retry trong operation hiện tại**. Test nên xác minh policy dừng vì budget, không đợi 30 giây làm suite treo.

## 18. Cancellation không phải HTTP response lỗi

Cancellation nghĩa là caller **không còn cần kết quả**; nó không nhất thiết là lỗi upstream.

Với JDK `sendAsync`:

~~~java
var future = client.sendAsync(
        request, HttpResponse.BodyHandlers.ofString());

future.cancel(true); // Best effort: không cam kết socket đóng tức thì.
~~~

**Không coi `future.orTimeout(...)` và `future.cancel(true)` là tương đương hoàn toàn.** `orTimeout` đánh dấu future exceptional khi quá hạn; transport có dừng ngay hay không phải được kiểm thử theo JDK/version và cách sử dụng. Một overall deadline thực tế phải phối hợp hủy I/O và ngừng retries.

Với WebClient, subscriber có thể hủy subscription khi không cần response:

~~~java
import reactor.core.Disposable;

Disposable subscription = client.get()
        .uri("/slow-stream")
        .retrieve()
        .bodyToMono(String.class)
        .subscribe(value -> useResult(value));

// Ví dụ khi caller không cần kết quả:
subscription.dispose();
~~~

Không tự gọi `subscribe()` trong request-response adapter để “fire and forget”, vì sẽ mất quyền cancel/error handling của caller. Đoạn code chỉ minh họa subscription ownership.

### Những assertion sau cancellation

- Không có domain result được publish sau khi caller cancel.
- Không có retry attempt mới.
- InputStream/DataBuffer/temp file được close/release/delete.
- Connection pool không giữ active resources vô hạn.
- Context shutdown hoàn tất trong deadline.
- Metrics dùng CANCELLED/TIMEOUT thay vì gán HTTP 200 giả.
- Nếu upstream đã xử lý mutation, application dùng reconciliation chứ không giả định rollback.

## 19. Response body, DataBuffer và connection pool phải được giải phóng

Bắt IOException mà không đóng body có thể làm pool cạn dần, nhất là với streaming.

| Runtime | Resource | Test cần xác nhận |
| --- | --- | --- |
| JDK HttpClient `ofInputStream` | Response InputStream | try-with-resources, early close |
| Spring RestClient `exchange(...)` | Response trong callback | Consume/close đúng lifecycle |
| Spring WebClient `exchangeToMono` | ClientResponse body | Consume hoặc `releaseBody()` |
| Reactor Netty `DataBuffer` | Pooled buffer | Release đúng một lần |
| Apache HttpClient 5 `executeOpen` | CloseableHttpResponse | Close response/handler |
| HTTP file downloader | OutputStream/temp file | Cleanup khi mismatch/cancel |

### WebClient error path không nên bỏ body lại

~~~java
public Mono<String> fetch(WebClient client) {
    return client.get()
            .uri("/v1/data")
            .exchangeToMono(response -> {
                if (response.statusCode().is2xxSuccessful()) {
                    return response.bodyToMono(String.class);
                }
                return response.releaseBody()
                        .then(Mono.error(new IllegalStateException(
                                "Upstream HTTP " + response.statusCode())));
            });
}
~~~

Với `retrieve()`, Spring có mặc định xử lý nhiều HTTP 4xx/5xx; với `exchangeToMono()`, code ứng dụng kiểm soát response body và phải hiểu cách release. Không chuyển `ClientResponse` ra khỏi handler rồi quên cleanup.

### Dấu hiệu leak

- Reactor Netty active connections không giảm sau test.
- Pending acquires tăng qua mỗi test.
- Số open file descriptors/socket tăng.
- Test suite không thoát vì executor/event-loop sống quá lâu.
- Sau lỗi timeout, request mới vẫn không lấy được connection.

Fake `ExchangeFunction` không mở socket nên **không thể** phát hiện leak connection thật. Cần test với local HTTP server, connector thực và metric/pool stats khi kiểm tra tài nguyên.

## 20. Phân loại lỗi vận chuyển và status HTTP

Hai tình huống khác nhau:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Length: 0
~~~

là **response hợp lệ có status 503**.

Trong khi:

~~~text
Request đã gửi
TCP connection reset
Không có HTTP response status
~~~

là **transport/protocol failure**, không phải server trả HTTP 500.

| Loại | Error category tham khảo | Retry theo policy? |
| --- | --- | --- |
| Connection refused | CONNECT_REFUSED | Có thể nếu còn budget |
| Connect timeout | CONNECT_TIMEOUT | Có thể nếu còn budget |
| DNS permanent NXDOMAIN | DNS_RESOLUTION | Không retry dày |
| TLS certificate invalid | TLS_VALIDATION | Không, phải sửa trust/config |
| Slow header/body | RESPONSE_TIMEOUT | GET có thể retry |
| Mid-body disconnect | RESPONSE_INCOMPLETE | GET có thể tải lại, mutation cần đối soát |
| Truncated artifact | INTEGRITY_FAILURE | Không publish; điều tra hoặc fetch lại |
| HTTP 429 | RATE_LIMITED | Retry-After + budget |
| HTTP 503 | UNAVAILABLE | Có thể retry có jitter |
| HTTP 400/422 | REQUEST_REJECTED | Thường không retry |
| Invalid JSON | DECODE_FAILURE | Không retry vô hạn |
| Caller cancelled | CANCELLED | Không retry |

Đừng map mọi IOException thành status 500. Nếu không có HTTP response, status có thể là `IO_ERROR` hoặc `UNKNOWN` theo metric convention; giữ cause chain để chẩn đoán.

## 21. Chuỗi lỗi và retry budget

Một upstream hỏng có thể trả:

~~~text
Attempt 1: TCP reset before headers
Attempt 2: HTTP 503 + Retry-After
Attempt 3: Slow response đến timeout
Attempt 4: HTTP 200 với body hoàn chỉnh
~~~

Policy phải quyết định còn **budget** để đi tới attempt 4 hay không. Nếu maxAttempts = 3, dừng sau attempt 3 là đúng. Không cố đạt 200 bằng mọi giá.

| Operation | Attempts tham khảo | Rủi ro đặc biệt |
| --- | --- | --- |
| GET inventory | Tối đa 3 | Deadline/backoff và stale fallback |
| GET artifact | Tối đa 2 hoặc resume | Checksum/ETag/Content-Range |
| POST payment | Mặc định 1 | Không biết side effect đã commit chưa |
| PUT update | Theo contract | Idempotency thực tế và callbacks |
| Upload chunk | Theo protocol | Session, offset, checksum |

Số attempts chỉ minh họa; các hệ thống khác nhau có SLO/upstream rate limit khác nhau. Test cần đo tổng thời gian, không chỉ kiểm tra cuối cùng có HTTP 200.

## 22. Thời hạn theo tầng: test đúng giai đoạn đang bảo vệ

| Timeout | Giai đoạn | Fault tương ứng |
| --- | --- | --- |
| DNS resolution | Resolve tên máy | Resolver/DNS test fixture kiểm soát |
| Pool acquire | Chờ có connection từ pool | Pool nhỏ và nhiều slow requests |
| TCP connect | Thiết lập connection mới | Controlled SYN drop/blackhole |
| TLS handshake | Đàm phán TLS | Server TLS stall, certificate failure |
| Request write | Gửi upload body | Server không đọc, buffers đầy |
| Response headers | Chờ status/header | Server accept rồi im lặng |
| Response idle/read | Không có byte response một thời gian | Pause giữa body |
| Overall deadline | Toàn operation, retry, decode | Slow dribble hoặc retry chain |
| Freshness policy | Dữ liệu còn hữu ích về nghiệp vụ không | 200 với timestamp cũ |

**Không giả định** `readTimeout` của library A giống `responseTimeout` của library B. Cùng giá trị 500 ms chưa chắc bảo vệ cùng khoảng thời gian. Cần đo và ghi nhận đúng runtime/version khi triển khai.

### Thứ tự deadline

Ví dụ operation có tổng deadline 2 giây; nếu client dùng 1 giây connect, 1 giây response rồi retry 2 lần, tổng operation có thể vượt xa 2 giây nếu không có budget bao ngoài. Kiểm thử nên khẳng định:

- Không retry khi remaining budget không đủ cho backoff + attempt.
- Cấu hình pool acquire timeout không vượt total deadline một cách vô nghĩa.
- Caller cancel ngăn attempt mới.
- Số attempts bị giới hạn khi upstream liên tục trả chậm.
- Không tạo một timeout exception mới nhằm che nguyên nhân integrity/contract violation đã được xác định.

## 23. Connection pool saturation và lỗi do body leak

Giả sử pool chỉ có 2 kết nối, nhưng 10 requests cùng giữ body stream chưa đọc. Những request tiếp theo xếp hàng pending acquisition. Đây là lỗi **resource ownership**, không chỉ upstream chậm.

Ví dụ cấu hình Reactor Netty để thảo luận:

~~~java
import java.time.Duration;
import reactor.netty.resources.ConnectionProvider;
import reactor.netty.http.client.HttpClient;

ConnectionProvider provider =
        ConnectionProvider.builder("fault-test-pool")
                .maxConnections(2)
                .pendingAcquireMaxCount(3)
                .pendingAcquireTimeout(Duration.ofMillis(300))
                .build();

HttpClient transport = HttpClient.create(provider);
~~~

Test:

1. Local server trả body chậm, cố ý giữ một vài exchanges.
2. Khởi chạy N requests đồng thời vượt số connection + pending queue.
3. Xác minh acquire timeout/rejection hoặc backpressure đúng policy.
4. Cancel/close toàn bộ responses.
5. Kiểm tra active/pending giảm và request tiếp theo hoạt động.
6. Dispose **provider do test sở hữu** trong teardown.

Không dùng count của connections để suy concurrency khi HTTP/2 được bật: multiplexing streams thay đổi mô hình. Nếu muốn chứng minh pool saturation HTTP/1.1, chốt protocol/version và kiểm tra server thực sự chạy HTTP/1.1.

### Test connection hỏng không được tái sử dụng

Sau khi socket reset giữa body, gửi một request hợp lệ khác tới upstream:

- Request mới phải thành công nếu upstream đã phục hồi.
- Pool không trả connection bị đóng/hỏng như thể còn hoạt động.
- Không tạo pool mới cho từng attempt để che leak.
- Không giữ pending queue lâu hơn deadline.

Nếu transport có tính năng tự thử lại request trên stale connection, test cần ghi nhận attempts thật và bảo đảm method/idempotency phù hợp.

## 24. Proxy, TLS và DNS là fault khác nhau

Đối với môi trường có proxy/mTLS, đường đi có thêm giai đoạn:

~~~text
Client -> HTTP proxy -> CONNECT tunnel -> TLS upstream -> HTTP response
~~~

Các test cần phân biệt:

- Proxy TCP refused khác upstream origin TCP refused.
- Proxy trả HTTP 407 yêu cầu credential proxy, không phải upstream 401.
- TLS hostname/SAN mismatch và CA chưa tin phải **fail closed**, không tắt verification.
- mTLS client cert không được server chấp nhận phải fail dù HTTP endpoint tương ứng vẫn tồn tại.
- TLS handshake chậm cần được test ở đúng giai đoạn kết nối, không chỉ delay HTTP response.
- Redirect cross-host không được rò Authorization hoặc Proxy-Authorization.
- DNS cache và connection reuse có thể khiến một test “DNS failure” thực tế không thực hiện lookup mới.

Không dùng private key/token production trong test. Dùng test CA/certificate chỉ dành cho fixture. Tạo hostname test và truststore đúng để không nhầm lỗi TLS config với test response timeout.

## 25. Observability cho fault injection

Các trạng thái được đo nên phản ánh sự thật, không biến TCP lỗi thành HTTP 500:

| Fault | HTTP status có thật? | Metric/log nên giữ |
| --- | --- | --- |
| Refused | Không | CONNECT_REFUSED |
| Connect timeout | Không | CONNECT_TIMEOUT |
| Slow headers timeout | Không có status hoàn chỉnh | RESPONSE_TIMEOUT |
| HTTP 503 | Có: 503 | UPSTREAM_UNAVAILABLE |
| HTTP 429 | Có: 429 | RATE_LIMITED + Retry-After policy |
| Mid-body reset | Có thể đã có 200 headers | RESPONSE_INCOMPLETE + bytesReceived |
| Truncated artifact | Có thể 200 | INTEGRITY_FAILURE, không publish |
| Caller cancel | Không nhất thiết | CANCELLED, không giả thành upstream 5xx |
| Retry phục hồi | Nhiều HTTP attempts | Overall operation success và attempt failures riêng |

Không dùng URL đầy đủ, query token, user ID, tenant, correlation ID hay raw exception message làm metric tags. Dùng URI template và low-cardinality error category; correlationId nằm trong log/trace có redaction.

### Test logging không làm lộ bí mật

Một test có thể gửi Authorization chứa sentinel `test-sensitive-token`, inject HTTP 503/connection reset, rồi kiểm tra captured log/trace không chứa sentinel. Không dump raw error body chứa PII vào public API. Khi request fail sau HTTP 200 headers, đo cả **body completion** thay vì chỉ đo time-to-headers, nếu không dashboard có thể báo success giả.

## 26. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Sửa bằng |
| --- | --- | --- |
| Dùng HTTP 503 để giả connect timeout | Test sai phase | Mock fault đúng tầng |
| Gọi unused localhost port rồi mong timeout | Thường là refused | Chỉ assert connect failure; timeout cần blackhole có kiểm soát |
| Dùng IP “không tồn tại” | CI/VPN/firewall cho kết quả khác | Local fixture hoặc network sandbox |
| Delay 510 ms, timeout 500 ms | Flaky vì scheduling jitter | Độ cách biệt lớn hơn |
| Assert exception message chính xác | Khác OS/JDK/library | Assert error category và invariant |
| Chỉ assert HTTP 200 | Bỏ sót body incomplete | Đọc hết, verify length/checksum |
| Chỉ dựa vào Content-Length | Đủ length nhưng sai bytes | Trusted digest/schema |
| Dùng readAllBytes với file lớn | OOM | Streaming, maxBytes |
| Không đóng mock server | Port/thread leak | try/finally hoặc AfterEach |
| Fixture chỉ nhận một request, client lại retry | Treo attempt tiếp theo | Disable retry hoặc chuẩn bị fixture đủ attempts |
| Chỉ trả Mono.error trong mock | Không test socket/pool | Real transport + local server |
| Chỉ test slow headers | Bỏ sót slow body | Body delay/dribble/truncation |
| Chỉ có idle timeout | Slow trickle kéo dài vô hạn | Overall deadline |
| Assert TCP RST message trên mọi Windows/Linux | Socket behavior khác nhau | Platform-aware assertions |
| Retry POST sau response unknown | Duplicate transaction | Idempotency key/reconciliation |
| Không test cleanup sau error | Pool leak | Theo dõi stream/active/pending |
| Không phân biệt 503 với reset | Sai retry/alert | Error classification |
| Retry vượt deadline | Amplification và CI chậm | Một budget end-to-end |

## 27. Ma trận kiểm thử tổng hợp

| ID | Giai đoạn | Fault | Assertion |
| --- | --- | --- | --- |
| C01 | DNS | Không resolve | DNS category, không HTTP status |
| C02 | TCP connect | Port refused | Fail sớm, không assert timeout |
| C03 | TCP connect | SYN drop có kiểm soát | Connect timeout |
| C04 | Proxy | Proxy từ chối | Phân loại lỗi proxy |
| C05 | TLS | Cert invalid | Fail closed |
| C06 | Upload | Server không đọc body | Write timeout/cancel, không unsafe retry |
| H01 | Headers | Accept rồi không trả header | Response deadline |
| H02 | Headers | Fixed delay dài | Không trả success |
| H03 | Headers | HTTP 503 | Status đúng, không gọi là reset |
| H04 | Headers | HTTP 429 + Retry-After | Budget policy |
| B01 | Body | Chậm byte đầu | Body read/idle timeout |
| B02 | Body | Chunk dribble | Overall deadline |
| B03 | Body | Disconnect giữa body | Không publish partial |
| B04 | Body | Content-Length mismatch | Detect truncation |
| B05 | Body | Chunked thiếu terminator | Framing/protocol error |
| B06 | Body | Không declared length | Expected checksum/size nếu contract có |
| B07 | Body | Gzip bị cắt | Decoder/checksum fail |
| B08 | Body | Đủ bytes nhưng sai content | Checksum/schema fail |
| R01 | Retry | 503 rồi 200 | Số attempts đúng |
| R02 | Retry | Retry-After vượt deadline | Không retry |
| R03 | Mutation | POST commit rồi mất response | Không duplicate effect |
| X01 | Cancellation | Cancel giữa stream | Cleanup, không retry mới |
| P01 | Pool | Responses giữ connection | Pending bound, recovery |
| P02 | Pool | Reset rồi request tiếp | Không tái sử dụng broken connection |
| S01 | Shutdown | In-flight request | Bounded graceful shutdown |

Một nhóm **smoke tests** nhanh có thể chạy mọi PR; **fault tests** dùng raw TCP và OS-specific setup chạy trong CI kiểm soát môi trường; **soak tests** dài hơn dùng để tìm connection leak. Không nhất thiết mọi kịch bản chạy trên mỗi commit, nhưng các ca bảo vệ integrity và side effects cần được ưu tiên.

## 28. Thiết kế test không flaky trong CI

~~~text
Unit:
  mapping, retry predicate, error taxonomy
  fake Clock/VirtualTimeScheduler cho logic backoff
          |
          v
HTTP integration:
  WireMock + dynamic loopback port
  slow headers, 503, reset, body truncation
          |
          v
Raw TCP:
  Content-Length thiếu byte, chunked incomplete
          |
          v
Network sandbox:
  deterministic connect blackhole, packet loss, TLS/proxy
          |
          v
Resource/soak:
  concurrency, reuse, pool acquire, graceful shutdown
~~~

**Những quy tắc bắt buộc:**

1. Để server lắng nghe trước khi client gửi.
2. Dùng cổng động từ OS và loopback, không dùng cổng hard-code.
3. Cấu hình deadline cả phía client lẫn JUnit test runner.
4. Fault delay phải cách timeout đủ xa, không kiểm tra đồng hồ đến từng mili giây.
5. Reset server stubs/scenarios giữa tests; không để test khác thay state.
6. Dùng thread-safe counters/latches khi cần đo số attempts.
7. Mọi fixture/server/provider/executor do test tạo đều có cleanup.
8. Tránh truy cập dịch vụ thật, gửi email hoặc gọi payment thật khi inject lỗi.
9. Nếu dùng virtual time cho Reactor retry/backoff, nhớ rằng nó **không làm TCP network thực chạy nhanh**.
10. Khi test fail, ghi request count/status/error category/cause chain đủ chẩn đoán nhưng không lộ credential.

### Thread.sleep không phải assertion

`Thread.sleep(500)` chỉ làm test thread chờ. Nó không chứng minh HTTP request đã được gửi, response đã đến, hay timeout policy hoạt động. Hãy dùng fault server, signal/latch và assert **kết quả, attempt count, response bytes và cleanup**.

## 29. Bài tập thực hành

**Tình huống:** Một ứng dụng Spring Boot dùng RestClient để gọi Inventory API, WebClient để tải báo cáo streaming, JDK HttpClient để tải artifact; Payment API dùng POST qua proxy.

- Inventory GET có overall deadline 2 giây, tối đa 2 attempts cho transient errors.
- Report stream gửi một chunk mỗi 500 ms nhưng phải hoàn tất trong 5 giây.
- Artifact có expected length và SHA-256 được lưu trong manifest tin cậy.
- Payment POST không được retry mù quáng nếu response mất sau commit.

**Yêu cầu:**

1. Vẽ timeline connect, headers, body, decode và cleanup cho mỗi client.
2. Viết test phân biệt refused port với server accept rồi im lặng.
3. Dùng WireMock tạo delayed response và scenario 503 rồi 200.
4. Dùng raw TCP gửi HTTP 200 Content-Length 1000 nhưng chỉ có 100 byte.
5. Đảm bảo artifact ghi file tạm, không publish nếu digest khác.
6. Kiểm thử slow trickle không vượt overall deadline.
7. Kiểm tra cancellation giải phóng body và pool.
8. Mô phỏng POST commit rồi mất socket; không tạo hai side effects.
9. Đề xuất metrics phân biệt RESPONSE_INCOMPLETE với HTTP 503.
10. Lập chiến lược chạy trên Linux/Windows không assert OS-specific reset message.

**Gợi ý đáp án:** dùng WireMock local dynamic port và raw TCP fixture; phân biệt connectTimeout với response/idle/overall; HTTP 503 là HTTP status, không phải IOException; response body thiếu phải bị từ chối kể cả headers là 200. WebClient slow stream cần deadline toàn workflow và release DataBuffer khi cancel. File chỉ publish sau length + checksum verification. Payment cần idempotency key hoặc reconciliation, không suy timeout nghĩa chưa commit.

## 30. Câu hỏi tự kiểm tra

1. Connection refused khác connect timeout thế nào?
2. Vì sao HTTP 503 không phải lỗi TCP?
3. Tại sao server accept rồi im lặng không phải connect timeout?
4. Những giai đoạn nào cần timeout riêng?
5. Dùng `BodyHandlers.ofInputStream()`, `send()` đã đọc xong body chưa?
6. Vì sao slow trickle có thể vượt idle timeout?
7. HTTP 200 nhưng body bị cắt phải xử lý thế nào?
8. Vì sao Content-Length đúng chưa đủ chứng minh integrity?
9. Chunked response thiếu terminating chunk là gì?
10. Không có Content-Length, cần gì để biết file đã hoàn chỉnh?
11. Vì sao không assert chính xác “Connection reset by peer” trên mọi OS?
12. GET reset giữa body có thể retry khi nào?
13. Vì sao POST mất response không được retry vô điều kiện?
14. Retry-After 30 giây, deadline còn 2 giây: làm gì?
15. Vì sao timeout trên Flux<DataBuffer> không luôn là tổng deadline?
16. `future.orTimeout()` có bảo đảm socket dừng ngay không?
17. Khi tự nhận DataBuffer, xử lý cancellation thế nào?
18. Vì sao fake ExchangeFunction không test được connection leak?
19. Tại sao dùng dynamic localhost port cho test?
20. Vì sao phải xác định HTTP/1.1 hay HTTP/2 khi test pool?
21. Nếu log HTTP 200 nhưng file chưa hoàn chỉnh, cần đo thêm gì?
22. Tại sao không dùng public “blackhole IP” trong mọi CI?

**Đáp án gợi ý:** (1) Refused bị RST nhanh, timeout là chờ connect không xong. (2) 503 là HTTP response hợp lệ. (3) TCP connect đã thành công. (4) Pool, connect, TLS, upload, headers, read/idle, overall. (5) Chưa; caller phải đọc stream. (6) Mỗi chunk có thể reset idle timer. (7) Fail integrity, không publish. (8) Đủ số byte vẫn có thể sai nội dung. (9) Response framing chưa hoàn chỉnh. (10) Expected size/checksum/end marker theo contract. (11) Socket semantics phụ thuộc OS/transport. (12) GET an toàn, budget còn, version/validator hợp lệ. (13) Server có thể đã commit. (14) Không retry. (15) Timeout giữa onNext có thể reset. (16) Không chắc; cần cancellation/cleanup. (17) Release buffered resources. (18) Không mở socket. (19) Tránh xung đột port/mạng ngoài. (20) HTTP/2 multiplex nhiều stream. (21) Body completion, bytes, checksum và overall operation outcome. (22) Route/VPN/firewall có thể làm lỗi khác.

## Tài liệu tham khảo

- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/): fixed delays, chunked dribble và fault enum.
- [WireMock — JUnit Jupiter](https://wiremock.org/docs/junit-jupiter/): quản lý mock server trong JUnit 5.
- [Oracle Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): connect timeout, BodyHandlers và response lifecycle.
- [Oracle Java 21 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html): timeout semantics.
- [Oracle Java 21 — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html): timeout khi thiết lập connection.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient và client config.
- [Spring Framework 6.2 — SimpleClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.2.10/javadoc-api/org/springframework/http/client/SimpleClientHttpRequestFactory.html): connect/read timeouts.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive resource cleanup và error handling.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html): responseTimeout, ConnectionProvider và pool metrics.
- [Reactor Test — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): reactive tests.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP method, idempotency và status.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): framing, Content-Length và chunked coding.

**Ghi nhớ:** Một HTTP client đáng tin cậy phải được kiểm thử với lỗi **trước connect, sau connect, trước response headers, giữa body và sau HTTP 200**. Mỗi fault cần timeout, retry và cleanup đúng. Không publish dữ liệu chưa xác minh; không mặc định mutation chưa thực thi chỉ vì client mất response. Dùng local deterministic fixtures, assert invariants và kiểm tra resource lifecycle để tránh biến lỗi mạng thành sai lệch nghiệp vụ.


