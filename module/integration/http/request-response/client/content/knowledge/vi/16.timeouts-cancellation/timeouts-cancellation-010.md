# Kiểm thử timeout bằng máy chủ phản hồi chậm ở từng giai đoạn

Một HTTP client có thể được cấu hình **connect timeout = 2 giây** và **response timeout = 5 giây**, nhưng điều đó không bảo đảm mọi request kết thúc trong 7 giây. Request còn có thể chờ connection pool, trải qua TLS handshake, upload body, chờ response headers, nhận từng phần body, giải mã dữ liệu và bị retry. Nếu chỉ viết một test “server ngủ 10 giây rồi trả 200”, chúng ta không biết timeout đã kích hoạt ở **giai đoạn nào**, tài nguyên có được giải phóng hay request đã đến server chưa.

Bài học thuộc chương **Timeout và hủy** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Theo mục tiêu module, chúng ta thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: URI, header, phương thức và phản hồi, xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường. Ở đây, chúng ta xây **bộ kiểm thử có chủ đích cho từng giai đoạn HTTP**, sử dụng máy chủ giả lập phản hồi chậm, công cụ mạng phù hợp và các tiêu chí xác minh cancellation.

Sau khi học, bạn có thể:

1. Phân biệt **pool acquire**, **DNS**, **TCP connect**, **TLS handshake**, **request upload**, **response headers**, **response body**, **retry/backoff** và **overall deadline**.
2. Chọn đúng kỹ thuật tạo trễ: **MockWebServer**, **Reactor Netty HttpServer**, raw TCP/TLS test server hoặc network fault injector.
3. Viết test tự động cho **delayed headers**, **body delay**, **slow-drip body**, **call timeout**, **cancel** và **pool saturation**.
4. Nhận biết trường hợp máy chủ HTTP thông thường **không thể** tái hiện connect timeout hoặc DNS timeout một cách đáng tin.
5. Kiểm tra **loại lỗi**, **thời điểm lỗi**, **số request thực sự đến server** và **việc giải phóng connection/stream**.
6. So sánh cách đặt giới hạn trên **JDK HttpClient**, **OkHttp**, **Spring RestClient/RestTemplate** và **Spring WebClient + Reactor Netty**.
7. Thiết kế kiểm thử retry có overall deadline, idempotency và hủy request trước/sau khi gửi dữ liệu.

> **Phạm vi ví dụ:** Java 17+, JUnit 5; các ví dụ MockWebServer sử dụng nhóm API phổ biến của **OkHttp/MockWebServer 4.x** (package **okhttp3.mockwebserver**), Reactor Netty và Spring Framework 6.x. Nếu dự án dùng MockWebServer 5.x, Spring/Reactor phiên bản khác hoặc client transport khác, phải chỉnh imports và API theo dependency tương thích. Không dùng những giá trị timeout rất nhỏ trong production chỉ vì test sử dụng chúng.

## 1. Định vị từng giai đoạn của một HTTP exchange

Trước khi viết test, cần biết chính xác trễ phát sinh ở đâu:

~~~mermaid
sequenceDiagram
    participant App as Caller
    participant Pool as Connection pool
    participant Net as Network transport
    participant Peer as HTTP server
    App->>Pool: Yêu cầu connection
    Note over App,Pool: Pool acquire / queue wait
    Pool->>Net: DNS + TCP connect khi cần
    Note over Pool,Net: DNS / connect timeout
    Net->>Peer: TLS ClientHello và handshake nếu HTTPS
    Note over Net,Peer: TLS handshake timeout
    App->>Peer: Request headers / upload body
    Note over App,Peer: Write/upload progress timeout
    Peer-->>App: Response status + headers
    Note over App,Peer: Response-header wait / TTFB
    Peer-->>App: Response body chunks
    Note over App,Peer: Read gap / body progress timeout
    App->>App: Decode, validate, persist
    Note over App,Peer: Overall deadline bao trùm các giai đoạn và retries
~~~

| Giai đoạn | Dấu hiệu chậm | Giới hạn cần xem | Mô phỏng thế nào? |
| --- | --- | --- | --- |
| **Pool acquisition** | Tất cả connection đang bận, request nằm trong pending queue. | Connection request / pending acquire timeout. | Pool thật giới hạn 1, giữ request đầu chưa hoàn tất. |
| **DNS resolution** | Không tra được hoặc truy vấn DNS chậm. | Resolver timeout / overall deadline tùy transport. | Fake DNS resolver hoặc network fault injector; HTTP mock đơn thuần không đủ. |
| **TCP connect** | Chưa hoàn thành bắt tay TCP. | Connect timeout. | Môi trường mạng cô lập có quy tắc drop SYN/packets. |
| **TLS handshake** | TCP đã kết nối nhưng TLS chưa xong. | TLS handshake timeout hoặc call deadline. | Test TLS server/proxy chấp nhận TCP rồi cố ý trì hoãn TLS. |
| **Request upload** | Server đọc body chậm hoặc đường truyền bị nghẽn. | Write timeout / upload progress / overall deadline. | Server không đọc/chỉ đọc nhỏ giọt, payload đủ lớn, kiểm soát socket buffers. |
| **Response headers** | Server đã nhận request nhưng chưa gửi status line/headers. | Response/read timeout hoặc overall deadline. | MockWebServer **setHeadersDelay**. |
| **Response body** | Status 200 đã gửi, body bắt đầu muộn hoặc ngừng giữa chừng. | Read/response timeout, body idle timeout. | **setBodyDelay**, **throttleBody** hoặc server gửi các chunks có kiểm soát. |
| **Retry/backoff** | Nhiều attempts, chờ giữa các lần. | Overall logical deadline. | Mock server trả 503/429 theo thứ tự, ghi nhận số request. |
| **Decode/processing** | JSON decoder/downstream xử lý chậm. | Application deadline hoặc giới hạn tác vụ. | Test processor/decoder riêng; không gán nhầm là network read timeout. |

**Timeout xảy ra tại client** không tương đương HTTP status **408** hoặc **504**. HTTP 408/504 là response có status thực sự do một HTTP peer gửi; DNS failure, pool acquire timeout và read timeout có thể **không có status**.

### 1.1. Trễ gửi headers khác trễ gửi body

~~~text
Case A — Response headers chậm:
  client -> GET /slow-headers -> server
  server nhận request
  ... 1.000 ms không gửi HTTP status/headers ...
  server -> HTTP/1.1 200 OK + headers + body

Case B — Body chậm:
  client -> GET /slow-body -> server
  server -> HTTP/1.1 200 OK + headers
  ... 1.000 ms không gửi body ...
  server -> "hello"
~~~

Ở case A, caller có thể **chưa nhận được Response object**. Ở case B, một số API đã cung cấp **status/response headers**, nhưng đọc body vẫn có thể thất bại. Ví dụ **JDK BodyHandlers.ofInputStream** và **OkHttp Call.execute()** thường cho phép bắt đầu tiêu thụ stream sau khi có headers, còn **BodyHandlers.ofString** hoặc decoder gom body hoàn chỉnh có thể chỉ trả kết quả khi body đã được đọc.

### 1.2. Trễ tổng thể khác khoảng im lặng giữa hai lần đọc

Giả sử server gửi 1 byte mỗi 100 ms suốt 10 giây. Một **read idle timeout 500 ms** có thể **không kích hoạt** vì luồng vẫn có tiến triển, dù logical call đã mất 10 giây. Muốn đảm bảo SLA tổng 2 giây, cần **call timeout hoặc overall deadline**, không chỉ read timeout.

Tương tự, nếu server gửi headers sau 100 ms nhưng không bao giờ kết thúc body, một test chỉ assert **status = 200** sẽ bỏ sót tình trạng download treo.

## 2. Thiết kế test có bằng chứng, không chỉ chờ một exception

Một ca kiểm thử timeout tốt phải chỉ ra được **giai đoạn đã chặn**, **giai đoạn nào đã hoàn tất** và **tài nguyên sau lỗi**.

Nên quan sát:

1. **Request có đến server không?** Dùng recorded request/latch, không suy từ loại exception.
2. **Server đã gửi status/headers chưa?** Ghi rõ mode chậm headers hay body.
3. **Client đã nhận status chưa?** Nếu lỗi phát sinh khi đọc body, status có thể đã sẵn có.
4. **Giới hạn nào được kích hoạt?** Pool, connect, TLS, read/response hay overall timeout.
5. **Thời gian thực tế có hợp lý không?** Dùng đồng hồ **monotonic** như **System.nanoTime()**, không so thời gian đồng hồ tường.
6. **Request được gửi bao nhiêu lần?** Kiểm tra retry, redirect và số requests server nhận.
7. **Tài nguyên đã cleanup chưa?** ResponseBody, InputStream, connection/stream, subscription, pool và server.

### 2.1. Điều chỉnh thời gian đủ cách biệt

Trong môi trường CI, tránh đặt server delay **101 ms** và timeout **100 ms** rồi kỳ vọng test ổn định. Tốc độ scheduler, GC, thread scheduling và tải máy có thể đảo thứ tự quan sát.

Ví dụ một test headers chậm:

~~~text
server headers delay:        1.000 ms
client read timeout:           200 ms
client overall timeout:      3.000 ms
test watchdog timeout:       5.000 ms
~~~

**Read timeout** có khoảng cách rõ so với server delay. **Overall timeout** giữ test không treo nếu lỗi cấu hình; **test watchdog** là tầng bảo vệ riêng. Với các client có semantics timeout khác nhau, chọn delay theo API thực tế.

### 2.2. Đồng bộ bằng tín hiệu thay vì Thread.sleep để đoán thứ tự

Đối với test cần giữ một connection đang bận, không viết:

~~~java
startFirstRequest();
Thread.sleep(100);  // Sai: không bảo đảm request 1 đã acquire.
startSecondRequest();
~~~

Thay thế bằng **CountDownLatch**, **Sinks.One**, **CompletableFuture** hoặc tín hiệu từ máy chủ xác nhận **request đầu đã đến**, sau đó mới phát request thứ hai. Máy chủ có thể chủ động giữ body chưa hoàn tất cho đến khi test giải phóng.

### 2.3. Cấu hình client riêng cho từng loại timeout

Một ca test muốn kiểm tra **read timeout** cần đặt overall timeout **dài hơn đáng kể** để không bị call timeout che mất. Ngược lại, muốn chứng minh **overall deadline** kích hoạt dù vẫn liên tục nhận byte thì đặt read timeout đủ dài và tạo body gửi nhỏ giọt.

Đừng tắt mọi timeout ngoài loại đang thử; như vậy test có thể treo nếu code bị lỗi. Hãy để **watchdog hữu hạn** và phân biệt nguyên nhân qua exception, elapsed time và sự kiện server.

## 3. MockWebServer: máy chủ HTTP chậm có thể kiểm soát

**MockWebServer** là thư viện test của hệ sinh thái OkHttp. Nó chạy **HTTP server qua socket thật trên loopback** và cho phép xếp hàng các response được lập trình trước. Điều này khác hẳn mock method **Call.execute()**: TCP connection và việc đọc response thật sự diễn ra.

Các API thường dùng ở MockWebServer 4.x:

| API | Tác động đến phản hồi | Dùng để thử |
| --- | --- | --- |
| **enqueue(MockResponse)** | Xếp response cho request tiếp theo. | Nhiều attempts, 503 rồi 200. |
| **setHeadersDelay(time, unit)** | Trễ trước khi gửi response headers. | Header wait/read timeout. |
| **setBodyDelay(time, unit)** | Trễ trước khi gửi response body. | Body read timeout sau khi có status. |
| **throttleBody(bytesPerPeriod, period, unit)** | Giới hạn tốc độ gửi body. | Gaps/chậm tiến độ, idle so với total timeout. |
| **takeRequest(timeout, unit)** | Đợi và lấy request server đã nhận. | Xác nhận request thật sự đến server. |
| **getRequestCount()** | Số requests được server ghi nhận. | Xác nhận retry/cancel không phát sinh quá nhiều lần. |
| **server.url(path)** | Tạo URL cho port được cấp động. | Tránh hard-code port test. |

**setHeadersDelay** và **setBodyDelay** mô phỏng chậm ở tầng HTTP **sau khi socket đã kết nối**. Chúng không chứng minh **DNS, TCP connect hoặc TLS handshake** timeout.

### 3.1. Bộ test nền dùng JUnit 5 và OkHttp

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class OkHttpSlowServerTest {
    private MockWebServer server;

    @BeforeEach
    void start() throws IOException {
        server = new MockWebServer();
        server.start();
    }

    @AfterEach
    void stop() throws IOException {
        server.shutdown();
    }

    private Request request(String path) {
        return new Request.Builder()
                .url(server.url(path))
                .get()
                .build();
    }

    private OkHttpClient client(
            long readTimeoutMillis,
            long callTimeoutMillis) {
        return new OkHttpClient.Builder()
                .connectTimeout(500, TimeUnit.MILLISECONDS)
                .readTimeout(readTimeoutMillis, TimeUnit.MILLISECONDS)
                .callTimeout(callTimeoutMillis, TimeUnit.MILLISECONDS)
                .retryOnConnectionFailure(false)
                .build();
    }

    @Test
    void sanityCheckFastResponse() throws IOException {
        server.enqueue(new MockResponse().setBody("ok"));

        OkHttpClient client = client(500, 2_000);
        try (Response response = client.newCall(
                request("/fast")).execute()) {
            assertEquals(200, response.code());
            assertNotNull(response.body());
            assertEquals("ok", response.body().string());
        }

        assertEquals(1, server.getRequestCount());
    }
}
~~~

Đây là **lớp test nền**. Các đoạn test ở mục sau là những method bổ sung cho lớp này và dùng helper **request(...)**, **client(...)**, cùng server đã khởi động. Mỗi test nên tạo một client/response riêng khi muốn tránh ảnh hưởng connection reuse từ test khác. Thư viện MockWebServer phải có trong **test scope** cùng phiên bản OkHttp tương thích.

### 3.2. Vì sao nên tắt retry khi test riêng một phase?

**retryOnConnectionFailure(false)** giúp giảm nguy cơ thư viện retry nội bộ làm méo kết quả một ca test timeout đơn. Nó không phải cơ chế vô hiệu hóa **mọi** hành vi redirect hoặc retry do tầng ứng dụng tự thêm. Khi cần test retry, hãy bật chính sách có chủ đích và đếm requests thực tế.

Tương tự, test phase cần route loopback cố định để không vướng DNS, TLS và proxy production. Đừng để proxy hệ thống can thiệp khi muốn đo phản hồi chậm của local mock server.

## 4. Test response headers gửi muộn

Mục tiêu: server đã **nhận GET**, nhưng không gửi status line và headers trước khi client hết **read/response timeout**.

~~~java
@Test
void readTimeoutWhenHeadersArriveTooLate() {
    server.enqueue(new MockResponse()
            .setHeadersDelay(1_000, TimeUnit.MILLISECONDS)
            .setBody("ok"));

    OkHttpClient client = client(200, 3_000);

    long start = System.nanoTime();
    IOException error = assertThrows(
            IOException.class,
            () -> {
                try (Response response = client.newCall(
                        request("/headers-late")).execute()) {
                    if (response.body() != null) {
                        response.body().string();
                    }
                }
            });
    long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - start);

    assertNotNull(error);
    assertTrue(elapsedMillis >= 100);
    assertEquals(1, server.getRequestCount());
}
~~~

Kỳ vọng:

- Request đã đi tới server; vấn đề không phải thiếu URL hoặc không mở được TCP.
- Server **chưa gửi HTTP status/headers kịp thời**.
- Lỗi xuất hiện trước thời điểm MockWebServer định gửi headers 1.000 ms.
- Việc bắt **IOException** là khung kiểm thử đa phiên bản; nếu muốn khẳng định chính xác read timeout, kiểm tra exception/cause theo transport thực tế, thường có **SocketTimeoutException**.

Không assert chính xác “thất bại sau 200 ms ±1 ms”; CI scheduling và hệ điều hành có thể gây trễ. Khi cần kiểm định latency SLA, hãy đo phân phối và đặt biên hợp lý, không kiểm thử nano precision.

### 4.1. Negative control: tăng read timeout thì response thành công

Một cặp test hữu ích là:

~~~java
@Test
void laterHeadersSucceedIfReadBudgetIsSufficient()
        throws IOException {
    server.enqueue(new MockResponse()
            .setHeadersDelay(300, TimeUnit.MILLISECONDS)
            .setBody("ok"));

    OkHttpClient client = client(1_000, 3_000);
    try (Response response = client.newCall(
            request("/headers-late")).execute()) {
        assertEquals(200, response.code());
        assertEquals("ok", response.body().string());
    }
    assertEquals(1, server.getRequestCount());
}
~~~

Cặp test **cùng route, khác ngưỡng timeout** giúp xác nhận cơ chế test thật sự mô phỏng chờ headers, không phải URL sai hoặc server không chạy.

## 5. Test response body chậm sau khi đã nhận status

Trường hợp này đặc biệt dễ bỏ sót khi ứng dụng chỉ log HTTP status. Server trả headers nhanh nhưng trì hoãn gửi body:

~~~java
@Test
void bodyReadTimesOutAfterHeadersWereReceived()
        throws IOException {
    server.enqueue(new MockResponse()
            .setBodyDelay(1_000, TimeUnit.MILLISECONDS)
            .setBody("delayed-body"));

    OkHttpClient client = client(200, 3_000);

    // execute() thường hoàn tất sau khi nhận response headers.
    try (Response response = client.newCall(
            request("/body-late")).execute()) {
        assertEquals(200, response.code());
        assertNotNull(response.body());

        assertThrows(IOException.class,
                () -> response.body().string());
    }
    assertEquals(1, server.getRequestCount());
}
~~~

Điểm test muốn chứng minh là:

1. **Response status 200 đã có**.
2. Việc tiêu thụ body thất bại vì server chưa gửi dữ liệu đủ kịp.
3. **try-with-resources** vẫn đóng Response sau lỗi, tránh giữ socket/connection lease.

**Lỗi khi đọc body không được biến thành thành công chỉ vì status là 200.** Với JSON, nếu chỉ một phần body đến trước timeout thì kết quả không còn là JSON hoàn chỉnh. Không lưu bản ghi nghiệp vụ “đã hoàn tất” nếu việc đọc/validate response thất bại.

### 5.1. Body nhỏ giọt và read idle timeout

Server có thể gửi body theo các đoạn nhỏ:

~~~java
server.enqueue(new MockResponse()
        .setBody("abcdefghijklmnopqrstuvwxyz")
        .throttleBody(1, 400, TimeUnit.MILLISECONDS));
~~~

Ví dụ này gửi rất chậm theo cấu hình throttle. Với read timeout **150 ms**, một khoảng ngừng giữa các byte có thể làm lần đọc kế tiếp thất bại. Với read timeout **1.000 ms**, mỗi đợt dữ liệu đến có thể vẫn nằm trong giới hạn inactivity, dù toàn bộ body mất nhiều giây.

Không suy rằng **throttleBody(1, 400 ms)** bảo đảm mọi lần đọc của client nhìn thấy một byte cách nhau đúng 400 ms; TCP buffering, kernel scheduling và implementation có thể ghép/tách các phần dữ liệu. Để test có độ tin cậy cao, cần kích thước body đủ lớn, đọc stream thực và tạo khoảng cách timeout rõ ràng.

### 5.2. Test call timeout dù read timeout không hết

Một **call timeout** tổng bao phủ logical call trong OkHttp; nó có thể hết hạn ngay cả khi không có lần chờ đọc nào quá lâu.

~~~java
@Test
void callTimeoutStopsSlowWholeResponse() {
    server.enqueue(new MockResponse()
            .setBodyDelay(2_000, TimeUnit.MILLISECONDS)
            .setBody("eventually"));

    // Read timeout dài, nhưng call timeout ngắn.
    OkHttpClient client = client(3_000, 350);

    assertThrows(IOException.class, () -> {
        try (Response response = client.newCall(
                request("/call-deadline")).execute()) {
            if (response.body() != null) {
                response.body().string();
            }
        }
    });
    assertEquals(1, server.getRequestCount());
}
~~~

Đây là phép thử phân biệt **read timeout** và **call timeout**: read budget còn đủ để đợi body, nhưng toàn call đã hết 350 ms. Nếu muốn phân biệt thêm “body liên tục có tiến triển nhưng tổng quá dài”, dùng **throttleBody** với khoảng cách ngắn hơn read timeout và tổng thời gian dài hơn call timeout.

### 5.3. HEAD, 204 và các response không có body

Với **HEAD** hoặc **204 No Content**, client không được đợi một response body vốn không tồn tại theo semantics. Khi kiểm thử slow-body, chọn endpoint **GET trả 200 và Content-Length/body có thật** để lỗi không bị ảnh hưởng bởi các quy tắc không-body. Khi kiểm thử 204, hãy xác nhận client hoàn thành mà không cần dữ liệu body.

## 6. Test hủy request khi server còn đang giữ body

**Timeout** là chính sách thời gian. **Cancellation** là tín hiệu caller không còn cần kết quả và yêu cầu dừng công việc. Hai cơ chế có thể gặp nhau, nhưng không đồng nghĩa:

- Caller có thể gọi **cancel()** trước deadline vì người dùng đóng màn hình.
- Một deadline hết hạn có thể dẫn tới cancellation ở HTTP transport.
- Cancellation là **best effort**: server có thể đã nhận body hoặc commit dữ liệu trước khi client ngừng đợi.
- Connection sau hủy có thể bị đóng hoặc HTTP/2 stream bị reset; không bảo đảm socket được tái sử dụng.

### 6.1. Kiểm thử OkHttp Call.cancel()

Ví dụ JUnit 5 bổ sung cho lớp test dùng MockWebServer ở mục 3:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import okhttp3.Call;
import okhttp3.mockwebserver.RecordedRequest;

@Test
void cancellationAbortsBodyReadAfterHeaders() throws Exception {
    server.enqueue(new MockResponse()
            .setBodyDelay(5, TimeUnit.SECONDS)
            .setBody("too late"));

    OkHttpClient client = client(8_000, 10_000);
    Call call = client.newCall(request("/cancel-after-headers"));
    CountDownLatch headersArrived = new CountDownLatch(1);
    ExecutorService executor = Executors.newSingleThreadExecutor();

    Future<String> reading = executor.submit(() -> {
        try (Response response = call.execute()) {
            headersArrived.countDown();
            return response.body().string();
        }
    });

    try {
        RecordedRequest received =
                server.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(received, "Server did not receive request");
        assertTrue(headersArrived.await(2, TimeUnit.SECONDS));

        call.cancel();

        ExecutionException error = assertThrows(
                ExecutionException.class,
                () -> reading.get(3, TimeUnit.SECONDS));
        assertTrue(error.getCause() instanceof IOException);
        assertTrue(call.isCanceled());
        assertEquals(1, server.getRequestCount());
    } finally {
        call.cancel();
        reading.cancel(true);
        executor.shutdownNow();
    }
}
~~~

**Ý nghĩa test:**

1. **takeRequest** chứng minh server đã nhận request.
2. **headersArrived** chứng minh **Call.execute() đã trả Response** và thread đang đọc body.
3. **call.cancel()** gửi tín hiệu hủy khi body chưa hoàn tất.
4. Future thất bại với lỗi I/O do request bị hủy.
5. Response vẫn được đóng qua try-with-resources và executor được shutdown.

Nếu lỗi xuất hiện **trước khi headersArrived** thì test thất bại ở giai đoạn khác, không còn chứng minh “hủy trong lúc đọc body”. Đó là lý do cần latch thay vì chỉ gọi cancel sau một lần Thread.sleep tùy ý.

### 6.2. Cancellation trước khi gửi có bảo đảm không có side effect?

Không. **cancel()** có thể đua với thời điểm transport gửi request. Nếu hủy ngay sau khi submit, request **có thể** chưa tới server, nhưng cũng có thể đã được gửi. Vì vậy:

- Test phải ghi nhận **server.getRequestCount()** và thời điểm request tới.
- Không assert “cancel thành công nghĩa là upstream chắc chắn không nhận gì”.
- Với POST tạo đơn hàng hoặc thanh toán, dùng **idempotency key** và cơ chế tra cứu/đối soát.
- Một request nhận HTTP **504** hoặc client timeout không chứng minh upstream chưa commit.

### 6.3. Cancel khi đang chờ pool

Khi request đang pending acquisition mà caller hủy, client nên loại request khỏi hàng đợi và không gửi nó khi connection rảnh. Test cần:

1. Request thứ nhất đang giữ connection.
2. Request thứ hai đã vào hàng chờ acquire.
3. Caller hủy request thứ hai.
4. Request thứ nhất hoàn tất, giải phóng connection.
5. Server **không nhận request thứ hai sau hủy** (ngoài cuộc đua đã được kiểm soát).

Không chỉ assert Future/Mono mang trạng thái canceled; server count và tín hiệu pool là bằng chứng quan trọng.

## 7. JDK HttpClient: request timeout, body completion và Future cancellation

JDK **java.net.http.HttpClient** có **connectTimeout** trên client, **timeout** trên HttpRequest và **send/sendAsync**. Đây không phải hệ thống timeout giống hệt OkHttp hoặc Apache HttpClient.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(500))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/v1/items"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());
~~~

**HttpRequest.timeout** là giới hạn dành cho request/response theo contract JDK, **không phải read idle timeout** mang tên giống OkHttp.readTimeout. Cẩn thận nếu chọn **BodyHandlers.ofInputStream()**: lời gọi có thể cung cấp InputStream khi body chưa được đọc đến EOF, vì vậy phải quản lý thời gian đọc stream, giới hạn bytes và đóng stream.

### 7.1. Test headers chậm với MockWebServer

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.net.http.HttpTimeoutException;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

@Test
void jdkRequestTimeoutOnSlowHeaders() throws Exception {
    server.enqueue(new MockResponse()
            .setHeadersDelay(1_000, TimeUnit.MILLISECONDS)
            .setBody("ok"));

    HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(500))
            .build();

    HttpRequest request = HttpRequest.newBuilder()
            .uri(server.url("/jdk-headers-late").uri())
            .timeout(Duration.ofMillis(200))
            .GET()
            .build();

    assertThrows(HttpTimeoutException.class, () ->
            client.send(request, HttpResponse.BodyHandlers.ofString()));
    assertEquals(1, server.getRequestCount());
}
~~~

**HttpTimeoutException** biểu diễn request quá thời hạn; **HttpConnectTimeoutException** là lớp con chuyên biệt cho connect timeout trong trường hợp thích hợp. Test này có TCP loopback thành công và server cố ý chưa gửi headers, **không chứng minh connectTimeout đã được kiểm tra**.

Nếu JDK/OS hoặc scheduler khiến subtype lỗi biến thiên, cần xem cause và elapsed time trước khi khóa assertion quá cụ thể. Không tăng timeout production chỉ để làm một test chạy thiếu ổn định qua đi.

### 7.2. BodyHandlers.ofString khác ofInputStream

~~~java
HttpResponse<String> fullBody = client.send(
        request, HttpResponse.BodyHandlers.ofString());

// Đây là lần gọi HTTP khác; caller sở hữu body stream.
HttpResponse<java.io.InputStream> streaming = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream body = streaming.body()) {
    byte[] chunk = new byte[8192];
    while (body.read(chunk) != -1) {
        // Xử lý có giới hạn byte/time và ghi dữ liệu theo luồng.
    }
}
~~~

Đây là **hai lời gọi HTTP khác nhau**, không phải hai cách đọc cùng một response. Khi test timeout body stream, cần thực sự tiêu thụ **InputStream.read()**, vì chỉ xác minh lời gọi send đã trả Response có thể bỏ qua phần body đang bị trì hoãn. Thêm giới hạn kích thước và deadline tổng cho upstream không tin cậy.

### 7.3. Hủy sendAsync bằng CompletableFuture

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<String>> future =
        client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

// Khi caller không còn cần kết quả:
boolean cancellationRequested = future.cancel(true);
~~~

Theo contract JDK HttpClient, cancellation của CompletableFuture do **sendAsync** trả về có thể cố hủy exchange đang chạy. Đây là **best effort**; không cam kết request chưa gửi hoặc server chưa xử lý side effect. Test nên ghi nhận server đã nhận request hay chưa, bytes upload, và trạng thái response.

### 7.4. Thread interruption khi gọi send đồng bộ

**HttpClient.send** có thể ném **InterruptedException** và cố gắng hủy exchange. Code phải giữ interrupt flag:

~~~java
try {
    HttpResponse<String> result =
            client.send(request, HttpResponse.BodyHandlers.ofString());
    handleResult(result);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw new IllegalStateException("HTTP call interrupted", ex);
}
~~~

**handleResult** là hàm nghiệp vụ minh họa. Không nuốt interrupt rồi âm thầm retry POST. Khi thread bị ngắt, upstream vẫn có thể đã nhận và xử lý thao tác ghi.

## 8. Spring RestClient/RestTemplate: test read timeout ở request factory

Trong Spring client đồng bộ, timeout HTTP thường được đặt tại **ClientHttpRequestFactory** và transport bên dưới. **MockRestServiceServer** thích hợp kiểm thử URI, headers, status handlers và JSON mapping, nhưng **không dùng TCP socket thật**, nên không chứng minh thời gian chờ kết nối hoặc đọc mạng.

### 8.1. RestClient với SimpleClientHttpRequestFactory

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(500);
factory.setReadTimeout(200);

RestClient restClient = RestClient.builder()
        .requestFactory(factory)
        .build();
~~~

Ví dụ phù hợp cho HTTP GET cơ bản. Factory dựa trên HTTP stack JDK truyền thống có giới hạn về một số method như PATCH; nếu cần pooling sâu hoặc transport khác, chọn request factory thích hợp như **HttpComponentsClientHttpRequestFactory**.

### 8.2. Test chậm headers bằng RestClient qua socket

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.util.concurrent.TimeUnit;
import org.springframework.web.client.ResourceAccessException;

@Test
void restClientReportsReadTimeoutFromTransport() {
    server.enqueue(new MockResponse()
            .setHeadersDelay(1_000, TimeUnit.MILLISECONDS)
            .setBody("ok"));

    SimpleClientHttpRequestFactory factory =
            new SimpleClientHttpRequestFactory();
    factory.setConnectTimeout(500);
    factory.setReadTimeout(200);

    RestClient client = RestClient.builder()
            .requestFactory(factory)
            .build();

    assertThrows(ResourceAccessException.class,
            () -> client.get()
                    .uri(server.url("/restclient-slow").toString())
                    .retrieve()
                    .body(String.class));
    assertEquals(1, server.getRequestCount());
}
~~~

Lỗi transport thường được wrap thành **ResourceAccessException** trong RestClient, khác với **HttpClientErrorException/HttpServerErrorException** khi đã có HTTP response lỗi. Với request factory khác, xem cause chain của phiên bản chạy thực tế. **Không tạo HTTP status 503 giả khi chưa có response**.

### 8.3. Apache HttpClient 5 có những giai đoạn khác nhau

Khi RestClient/RestTemplate dùng **HttpComponentsClientHttpRequestFactory** trên Apache HttpClient 5:

| Giới hạn | Tầng cấu hình phổ biến | Test thích hợp |
| --- | --- | --- |
| **Connection request timeout** | RequestConfig của Apache, chờ connection từ pool. | Pool max 1, giữ request đầu, request thứ hai phải chờ. |
| **Connect timeout** | ConnectionConfig/connection manager hoặc API transport theo version. | TCP connect bị drop, không dùng chậm headers. |
| **Response timeout** | Apache RequestConfig hoặc cấu hình tương thích. | Server gửi response headers/body chậm. |
| **Overall deadline** | Gateway/retry orchestration. | Nhiều attempts/backoff tổng vượt deadline. |

Nếu chỉ mock **HTTP 503** trong MockRestServiceServer, test **không bao phủ** pool acquisition timeout của Apache, connect timeout hay TLS handshake. Với các lỗi mạng cần server/socket và đúng request factory production.

## 9. Spring WebClient và Reactor Netty: responseTimeout khác Mono.timeout

Spring WebClient có thể sử dụng **Reactor Netty HttpClient** làm HTTP connector. Hai tầng thời gian cần phân biệt:

- **HttpClient.responseTimeout(...)**: giới hạn chờ/đọc response ở tầng transport theo Reactor Netty.
- **Mono.timeout(...)** hoặc deadline của pipeline: giới hạn toàn bộ publisher kể từ khi subscribe, tùy vị trí toán tử.

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
        .responseTimeout(Duration.ofMillis(200));

WebClient webClient = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
~~~

### 9.1. Dùng MockWebServer test headers đến quá muộn

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import reactor.test.StepVerifier;

@Test
void webClientTimesOutWaitingForHeaders() {
    server.enqueue(new MockResponse()
            .setHeadersDelay(1_000, TimeUnit.MILLISECONDS)
            .setBody("ok"));

    HttpClient transport = HttpClient.create()
            .responseTimeout(Duration.ofMillis(200));

    WebClient client = WebClient.builder()
            .clientConnector(new ReactorClientHttpConnector(transport))
            .build();

    StepVerifier.create(
            client.get()
                    .uri(server.url("/reactive-headers-late").toString())
                    .retrieve()
                    .bodyToMono(String.class))
            .expectError()
            .verify(Duration.ofSeconds(3));

    assertEquals(1, server.getRequestCount());
}
~~~

**StepVerifier** xác minh publisher phát onError. Nếu muốn test subtype, dùng **expectErrorSatisfies** và kiểm tra exception/cause theo Reactor Netty đang dùng; read timeout của Netty có thể bị wrap bởi WebClient. Không giả định mọi timeout đều trực tiếp là một class exception giống OkHttp.

### 9.2. Mono.timeout là deadline của publisher

~~~java
import reactor.core.publisher.Mono;

Mono<String> bounded = webClient.get()
        .uri(server.url("/slow").toString())
        .retrieve()
        .bodyToMono(String.class)
        .timeout(Duration.ofSeconds(2));
~~~

**Mono.timeout(2s)** có thể hủy subscription khi publisher không hoàn tất trong thời hạn kể từ subscribe. Nếu upstream gửi chunks đủ thường xuyên để **responseTimeout** không kích hoạt, deadline tổng vẫn có thể giới hạn request.

Khi có retry:

~~~java
Mono<String> result = webClient.get()
        .uri(server.url("/unstable").toString())
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(retryPolicy)
        .timeout(Duration.ofSeconds(3));
~~~

**retryPolicy** là Reactor Retry do ứng dụng định nghĩa. Đặt timeout **sau retryWhen** nhằm giới hạn chuỗi attempts và backoff. Nếu đặt timeout trước retryWhen, mỗi lần retry có thể bắt đầu một timeout mới và tổng thời gian có thể vượt SLA.

### 9.3. Cancellation từ reactive pipeline

Khi downstream hủy subscription hoặc **timeout** phát lỗi, cancellation thường lan tới nguồn HTTP. Nhưng không được coi đó là cam kết server đã dừng xử lý. Test nên:

1. Xác nhận server đã nhận request.
2. Giữ response body chưa hoàn tất.
3. Hủy subscription hoặc để Mono.timeout hết thời hạn.
4. Kiểm tra pool/connection trở lại trạng thái sử dụng được nếu phù hợp, hoặc socket được đóng.
5. Đếm số HTTP requests thực sự nhận để phát hiện retry/cancel race.

Không giữ **DataBuffer** ngoài vòng đời hợp lệ, không **collectList()** Flux vô hạn và tránh blocking I/O trên Netty event loops.

## 10. Pool acquire timeout: không thể mô phỏng bằng delay headers đơn lẻ

Muốn test **pending acquire timeout**, server phải thực sự giữ **connection đầu tiên** để request thứ hai không lấy được. Đặt **ConnectionProvider.maxConnections(1)**, **pendingAcquireMaxCount(1)**, **pendingAcquireTimeout(150ms)** và dùng HTTP/1.1.

### 10.1. Mô phỏng bão hòa pool Reactor Netty

Ví dụ dùng server MockWebServer đang khởi động trong test và WebClient connector thực:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.Disposable;
import reactor.netty.http.HttpProtocol;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import reactor.test.StepVerifier;

@Test
void pendingAcquireTimesOutWhileFirstBodyIsHeld()
        throws Exception {
    server.enqueue(new MockResponse()
            .setBodyDelay(5, TimeUnit.SECONDS)
            .setBody("first-late"));
    server.enqueue(new MockResponse().setBody("second"));

    ConnectionProvider provider =
            ConnectionProvider.builder("phase-test")
                    .maxConnections(1)
                    .pendingAcquireMaxCount(1)
                    .pendingAcquireTimeout(
                            Duration.ofMillis(150))
                    .build();

    Disposable first = null;
    try {
        HttpClient transport = HttpClient.create(provider)
                .protocol(HttpProtocol.HTTP11);
        WebClient client = WebClient.builder()
                .clientConnector(
                        new ReactorClientHttpConnector(transport))
                .build();

        first = client.get()
                .uri(server.url("/first").toString())
                .retrieve()
                .bodyToMono(String.class)
                .subscribe(value -> {}, error -> {});

        assertNotNull(server.takeRequest(2, TimeUnit.SECONDS));

        StepVerifier.create(client.get()
                        .uri(server.url("/second").toString())
                        .retrieve()
                        .bodyToMono(String.class))
                .expectError()
                .verify(Duration.ofSeconds(3));

        // Request thứ hai không được gửi trong lúc pool đang bận.
        assertEquals(1, server.getRequestCount());
    } finally {
        if (first != null) {
            first.dispose();
        }
        provider.dispose();
    }
}
~~~

**Điều chứng minh:** request đầu đã tới server và đang đọc body bị trì hoãn; pool chỉ cho một connection; request thứ hai không lấy được connection trong thời hạn 150 ms. Đây là **lỗi local acquisition**, không phải upstream trả HTTP 503.

Để test chính xác và tránh flaky trong hệ thống lớn, ngoài việc đếm requests cần:

- Đo **pending connections / pending acquire** trên provider.
- Kiểm tra **cause** là timeout acquisition theo đúng version Reactor Netty, không chỉ expectError rộng.
- Xác minh response thứ nhất đang giữ lease sau khi headers tới; có thể gắn latches/metrics.
- Sau khi hủy request thứ nhất, gửi request kiểm tra pool còn sử dụng được; không reuse provider đã dispose.
- Dùng port động, HTTP/1.1 và tắt retry tự động/redirect khi cần xác định số requests chính xác.

### 10.2. Apache HttpClient 5: connection request timeout

Apache sử dụng **PoolingHttpClientConnectionManager** và giới hạn **connectionRequestTimeout**:

~~~java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

var pool = PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(1)
        .setMaxConnPerRoute(1)
        .build();

RequestConfig config = RequestConfig.custom()
        .setConnectionRequestTimeout(
                Timeout.ofMilliseconds(200))
        .setResponseTimeout(Timeout.ofSeconds(5))
        .build();

CloseableHttpClient apache = HttpClients.custom()
        .setConnectionManager(pool)
        .setDefaultRequestConfig(config)
        .build();
~~~

Kịch bản test:

1. Server HTTP/1.1 nhận request A và giữ body lâu hơn 200 ms.
2. Request A đang dùng connection; không được để wrapper đọc/đóng body sớm.
3. Gửi request B tới **cùng route** bằng cùng Apache client.
4. B thất bại khi hết hạn chờ lease (kiểm tra exception/cause theo version); **server chưa nhận B**.
5. Đóng response A, gửi request C và kiểm tra pool phục hồi.
6. Đóng Apache client và server ở teardown, không giữ connection leak qua test khác.

Tăng **maxConnTotal** không giải quyết bão hòa **maxConnPerRoute** nếu per-route vẫn bằng 1. Nếu cùng manager gọi nhiều host, test phải bảo đảm A và B dùng **đúng route** để kỳ vọng B chờ pool.

### 10.3. Vì sao Testcontainers/WireMock mock-only chưa đủ?

Một mock HTTP response mà không có socket/pool thực **không thể** kiểm tra acquire timeout. **MockWebServer, WireMock hoặc Reactor Netty HttpServer chạy qua socket thật** thì có thể, nếu request factory/connector production thật được dùng. Khi thêm proxy container, network fault injector hay service mesh, test còn có thể đo DNS, TLS và socket stalls; không nên nhầm một in-memory mocked exchange với network simulation.

## 11. DNS, TCP connect và TLS handshake: phải thử ở tầng thấp hơn HTTP

Đây là điểm quan trọng nhất khi kiểm thử “từng giai đoạn”: **máy chủ HTTP đã khởi động và đang delay headers thường đã hoàn tất TCP connect**. Vì vậy, test đó không có giá trị chứng minh TCP connect timeout.

### 11.1. Chậm DNS resolution

DNS diễn ra **trước khi biết kết nối TCP phải đi đâu**. Một MockWebServer cung cấp URL loopback không thể tự làm resolver của client bị chậm. Các cách kiểm thử phù hợp:

- Fake DNS resolver của HTTP client, nếu thư viện cho phép inject resolver.
- DNS proxy/resolver trong môi trường test cô lập, có thể giữ/không trả DNS response.
- Network namespace/container có DNS server giả lập hoặc fault injection có kiểm soát.
- Unit test riêng cho deadline/cancellation trong resolver abstraction của gateway.

**Không dựa vào một domain không tồn tại** để khẳng định DNS timeout. NXDOMAIN có thể đến rất nhanh, trong khi caching của máy và resolver công ty khiến kết quả không ổn định.

### 11.2. TCP connect timeout: tránh bẫy “server accept chậm”

Một test server **đã listen** nhưng cố ý trì hoãn **accept()** không bảo đảm client bị TCP connect timeout: kernel TCP backlog vẫn có thể hoàn tất **SYN/SYN-ACK/ACK** trước khi ứng dụng gọi accept. Đó là lý do:

- **Server nhận kết nối nhưng không trả HTTP headers** là **response wait**, không phải TCP connect.
- **Server bind port nhưng không accept ngay** chưa chắc tạo connect timeout.
- **Port không lắng nghe** thường tạo **connection refused** nhanh, không phải timeout.
- **Địa chỉ IP “không tồn tại”** có thể trả network unreachable/refused ngay tùy router.

Để tái hiện connect timeout, dùng môi trường mạng kiểm soát được **drop SYN/packets**, chẳng hạn firewall rule trong network namespace/container có khả năng chạy riêng hoặc một network fault injector thực sự giữ kết nối ở giai đoạn connect. Không thay đổi firewall của máy phát triển hay môi trường công ty chỉ để test, và bảo đảm rule được cleanup.

### 11.3. TLS handshake timeout: TCP thành công nhưng TLS chưa hoàn tất

Một HTTPS client cần TCP connection trước, sau đó trao đổi **TLS ClientHello/ServerHello/certificate/finished**. Để test handshake stall, có thể dùng raw TCP server:

1. Bind một **ServerSocket** trên loopback và chấp nhận TCP connection.
2. Không gửi bất kỳ TLS handshake bytes nào trong khoảng dài hơn timeout cần thử.
3. Gọi HTTPS client tới đúng host/port đó.
4. Xác nhận TCP connect đã thành công, nhưng TLS handshake/overall deadline kích hoạt.
5. Đóng socket và thread server trong finally.

Nếu HTTP client có **TLS handshake timeout riêng**, cấu hình riêng để xác minh loại lỗi. Nếu chỉ có **overall call timeout**, test sẽ chứng minh tổng deadline đã chặn handshake stall, **không chứng minh một timeout TLS chuyên biệt**.

Một TLS server đưa ra certificate **không tin cậy** sẽ gây lỗi xác minh chứng chỉ nhanh, **không phải handshake timeout**. Không tắt hostname verification hoặc dùng trust-all để biến test lỗi certificate thành “test timeout”.

### 11.4. Toxiproxy và các công cụ fault injection

Một network proxy dành cho test có thể kiểm soát latency, bandwidth, timeout hoặc việc đóng kết nối; tuy nhiên, **không phải mọi tính năng của proxy mô phỏng được TCP SYN drop**. Một proxy chấp nhận kết nối TCP rồi không chuyển tiếp dữ liệu thường tạo trễ ở **TLS/HTTP phase**, không hẳn connect timeout.

Ghi rõ vị trí đặt proxy:

~~~text
Client --TCP connect--> Fault-injection proxy --TCP--> Upstream
             |                               |
         Connect tới proxy            Trễ tới upstream
~~~

Nếu client kết nối tới proxy thành công và proxy chậm ở chặng sau, timeout được quan sát có thể khác connect timeout của socket client. Khi báo cáo test, ghi **thành phần nào thực sự chậm** và **socket nào đã hoàn tất connect**.

## 12. Upload body chậm: test write timeout phải kiểm soát backpressure

Upload khác download. Khi client gửi POST/PUT với body lớn, **write timeout** hoặc overall deadline có thể kích hoạt nếu bên nhận không tiêu thụ request body đủ nhanh. Một server chờ trước khi gửi response **không tự mô phỏng write stall**, vì client có thể đã upload xong body và chỉ đang đợi response.

### 12.1. Vì sao “server không đọc body” chưa chắc làm write timeout?

TCP kernel có receive buffer. Nếu payload nhỏ hơn phần buffer rảnh, client có thể ghi toàn bộ request body vào socket mà **không cần ứng dụng server đọc byte nào**. Sau đó chỉ có việc chờ response bị chậm.

Muốn kiểm tra write timeout đúng nghĩa:

1. Tạo server TCP/HTTP có thể **chủ động dừng hoặc làm chậm đọc request body**, không chỉ trì hoãn response.
2. Gửi payload đủ lớn, theo dạng streaming hoặc generator có kiểm soát, để vượt buffering của socket.
3. Giới hạn send/receive buffers trong môi trường test nếu có thể, không dựa vào cấu hình kernel không kiểm soát được.
4. Đặt **write timeout ngắn hơn** khoảng server không đọc, nhưng **call deadline dài hơn** để không bị che.
5. Quan sát số byte server thật sự nhận và tiến độ write của client.
6. Assert lỗi **ở giai đoạn upload**, không chỉ một exception chung khi response đến muộn.

### 12.2. OkHttp writeTimeout và callTimeout

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;

OkHttpClient uploadClient = new OkHttpClient.Builder()
        .connectTimeout(500, TimeUnit.MILLISECONDS)
        .writeTimeout(250, TimeUnit.MILLISECONDS)
        .readTimeout(3_000, TimeUnit.MILLISECONDS)
        .callTimeout(5_000, TimeUnit.MILLISECONDS)
        .build();
~~~

**writeTimeout** bảo vệ một số hoạt động ghi I/O theo transport; **callTimeout** giới hạn toàn bộ call. Đừng đặt writeTimeout=250ms rồi gửi body 20 byte và kỳ vọng nó chắc chắn timeout chỉ vì server không đọc ứng dụng. Cần một server đã được điều khiển sao cho socket ghi **thực sự bị backpressure**.

Khi dùng **streaming RequestBody** từ một nguồn chậm, cần phân biệt:

- Nguồn tạo dữ liệu chậm vì CPU/đĩa hoặc callback của ứng dụng.
- TCP write bị chặn vì peer không đọc.
- Server đã đọc hết request nhưng không gửi response.

Những nguyên nhân này có thể biểu hiện cùng là “POST chậm”, nhưng timeout/cách sửa khác nhau.

### 12.3. Expect: 100-continue tạo một pha chờ riêng

Một request có header **Expect: 100-continue** có thể đợi server gửi **100 Continue** trước khi truyền body. Nếu server chậm ở pha này, chưa thể kết luận write stall hoặc network upload stall; client có thể đang tuân theo HTTP handshake ứng dụng.

Khi test một endpoint dùng Expect: 100-continue, ghi rõ:

1. Client đã gửi request headers chưa?
2. Server đã gửi 100 Continue hoặc final status chưa?
3. Client đã bắt đầu gửi body chưa?
4. Timeout được kích hoạt trong pha chờ nào?

Đừng cố thử upload timeout bằng một server chưa cho phép truyền body rồi ghi nhãn kết quả là “TCP write timeout”.

## 13. Response bị cắt giữa chừng: không phải timeout nhưng dễ bị nhầm

Không phải mọi response chưa hoàn tất là timeout. Server có thể đóng connection sau khi đã trả một phần body:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 100

{"id":"SKU-42"
~~~

Response khai báo **100 bytes** nhưng chỉ gửi một phần và đóng connection. Client có thể gặp **EOFException, ProtocolException, connection reset** hoặc lỗi decode tùy transport và thời điểm phát hiện, thay vì timeout.

**Cần kiểm thử riêng hai kịch bản:**

| Kịch bản | Server làm gì? | Lỗi mong đợi |
| --- | --- | --- |
| **Body stall** | Giữ connection mở nhưng ngừng gửi bytes. | Read/response timeout hoặc overall deadline. |
| **Body truncated** | Gửi ít bytes hơn Content-Length rồi đóng socket. | Lỗi body/protocol/I/O; không tự là timeout. |
| **JSON malformed** | Gửi đủ HTTP body nhưng JSON sai cú pháp. | Decode/contract error, không nhất thiết network failure. |
| **Connection reset** | Đóng đột ngột bằng TCP reset. | I/O reset, có thể trước hoặc sau headers. |
| **Chunked response không kết thúc** | Gửi một số chunks nhưng không gửi chunk kết thúc. | Có thể chờ đến timeout. |

Nếu hệ thống ghi “HTTP 200 success” khi chỉ nhận status, một response truncated có thể bị tính thành công dù dữ liệu đã mất. Tại tầng nghiệp vụ, chỉ đánh dấu hoàn tất **sau khi đọc/validate đủ body**, hoặc theo một streaming protocol có trạng thái hoàn thành rõ ràng.

### 13.1. Khi nào có thể retry body lỗi?

GET tải một representation bất biến có thể được thử lại theo retry budget. Nhưng đối với:

- POST tạo đơn/thanh toán: upstream có thể đã commit.
- Streaming event: retry có thể phát lại sự kiện đã xử lý; cần checkpoint/cursor.
- Download có Range: cần xác minh **ETag**, **Content-Range** và checksum trước khi nối phần tải dở.
- Multi-part upload: cần giao thức resume/idempotency do server hỗ trợ.

**Retry không phải hành động mặc định mỗi khi chưa nhận đủ body.**

## 14. Kiểm thử retry và deadline tổng với nhiều phản hồi chậm

Một bài test timeout chỉ có **một HTTP attempt** không đủ đánh giá khi ứng dụng còn retry/backoff. Ví dụ mỗi attempt có response timeout 2 giây, tối đa ba attempts và mỗi lần chờ 500 ms; tổng có thể vượt 7 giây nếu không đặt deadline toàn nghiệp vụ.

~~~text
Attempt #1: chờ 2.0 s -> timeout
Backoff #1: 0.5 s
Attempt #2: chờ 2.0 s -> timeout
Backoff #2: 0.5 s
Attempt #3: chờ 2.0 s -> timeout
Tổng: 7.0 s (chưa tính pool/connect/deserialize)
~~~

Nếu SLA là 3 giây, phải đặt **overall deadline 3 giây** và dừng các attempts/backoff không còn phù hợp. Không cấp lại một deadline 3 giây hoàn toàn mới cho mỗi lần retry rồi cho rằng caller được bảo vệ.

### 14.1. MockWebServer có thể trả các status theo thứ tự

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(503)
        .addHeader("Retry-After", "1"));
server.enqueue(new MockResponse()
        .setResponseCode(503)
        .addHeader("Retry-After", "1"));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("ok"));
~~~

Đây là dữ liệu server cho **ba requests**, không phải code tự retry. Client/gateway phải có retry policy riêng. Khi test, assert:

1. Số attempts không vượt giới hạn.
2. Retry chỉ xảy ra cho method/exception/status được phép.
3. **Retry-After: 1** không bị bỏ qua rồi gửi request ngay lập tức.
4. Deadline tổng có thể cắt chuỗi sau một hoặc hai attempts.
5. Request body có thể phát lại, nếu phép thử áp dụng cho thao tác gửi body.
6. Khi logical call kết thúc hoặc bị hủy, không còn attempts chạy ở hậu trường.

### 14.2. Kiểm thử Retry-After là hai định dạng

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 3
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 15 Nov 1994 08:12:31 GMT
~~~

**Retry-After** có thể là số giây nguyên không âm hoặc HTTP-date. Với ngày tháng, test parser bằng **Clock/Instant cố định** để không phụ thuộc đồng hồ thực. Với policy retry, một công thức thường dùng là:

\[
\text{delay}=\max(\text{backoff với jitter},\ \text{Retry-After hợp lệ})
\]

Nếu Retry-After yêu cầu đợi 3 giây nhưng logical deadline còn 500 ms, dừng retry (hoặc chuyển sang durable deferred job khi nghiệp vụ cho phép). Không cắt hint còn 100 ms rồi gửi lại trước hạn chỉ để cố đạt SLA.

### 14.3. Test không có retry vô ý khi response bị mất

Một POST có thể được upstream xử lý rồi response bị reset. Nếu gateway thử lại POST mà không có idempotency, có thể tạo đơn hàng hoặc thanh toán hai lần.

Test nên dùng một server giả lập có **counter side-effect**:

1. Nhận POST, tăng counter và lưu idempotency key/body digest.
2. Cố ý đóng connection trước khi client nhận response hoàn chỉnh.
3. Quan sát client có tự gửi lại POST không.
4. Nếu có retry, xác minh server bảo đảm trùng key **không tạo side effect thứ hai** theo contract.
5. Nếu không thể bảo đảm idempotency, gateway phải trả trạng thái **kết quả chưa rõ** và đối soát.

**Không dùng 504 hoặc timeout làm bằng chứng server chưa xử lý request.**

### 14.4. Virtual time và network I/O

**StepVerifier.withVirtualTime** hữu ích để kiểm thử các toán tử thời gian thuần Reactor như **delayElements**, **timeout** trên nguồn giả lập hoặc backoff policy. Nhưng server HTTP qua socket, Netty event loops và hệ điều hành hoạt động trong **thời gian thật**. Không giả định virtual time có thể tua nhanh mọi chờ TCP/TLS/response của một integration test thực.

Chiến lược tốt:

- **Unit test** retry policy/deadline parser bằng Clock giả hoặc virtual scheduler.
- **Integration test** qua socket cho response stalls, cancel, pool acquire và timeout transport.
- **Load/chaos test** trong môi trường cô lập cho network faults, DNS, proxy, TLS và tải cao.

## 15. Đo lường từng phase và chứng minh timeout được kích hoạt đúng

Một test nhận exception sau 200 ms chưa đủ để biết nó thuộc giai đoạn nào. Khi có thể, kết hợp **client instrumentation** với sự kiện server.

### 15.1. OkHttp EventListener

OkHttp hỗ trợ **EventListener** để ghi nhận các mốc của một call. Một số callback hữu ích gồm:

| Callback | Ý nghĩa |
| --- | --- |
| **dnsStart / dnsEnd** | Bắt đầu/kết thúc DNS lookup. |
| **connectStart / connectEnd / connectFailed** | Thiết lập TCP connection và kết quả. |
| **secureConnectStart / secureConnectEnd** | Mốc TLS handshake khi HTTPS. |
| **connectionAcquired / connectionReleased** | Một call sử dụng/rời connection theo sự kiện OkHttp. |
| **requestHeadersStart / requestHeadersEnd** | Gửi request headers. |
| **requestBodyStart / requestBodyEnd** | Upload request body nếu có. |
| **responseHeadersStart / responseHeadersEnd** | Đọc response headers. |
| **responseBodyStart / responseBodyEnd** | Đọc response body. |
| **callEnd / callFailed** | Call hoàn tất hoặc thất bại. |

**Không phải callback nào cũng luôn xuất hiện**: connection được reuse có thể không có connectStart; không có body thì không có body events; call thất bại sớm có thể không đi tới responseHeadersStart. Đo khoảng thời gian bằng **System.nanoTime()** và không log full URL, Authorization hoặc payload nhạy cảm.

### 15.2. Sự kiện nào chứng minh từng scenario?

| Scenario | Bằng chứng quan trọng |
| --- | --- |
| **Headers delay** | Server nhận request; client đã gửi request headers; chưa nhận response headers trước khi hết hạn. |
| **Body delay** | Client đã nhận response headers/status; responseBodyEnd chưa xuất hiện; lỗi trong body read. |
| **Connect timeout** | Chưa có connectEnd; connectFailed/cause phù hợp; không có request được server nhận. |
| **TLS stall** | TCP connect thành công, secureConnectStart có mặt, handshake chưa hoàn tất. |
| **Acquire timeout** | Pending queue có request; không có connectionAcquired cho request đó; server không nhận request. |
| **Upload stall** | Gửi headers thành công; requestBodyEnd chưa có; socket write bị chặn/cause phù hợp. |
| **Cancellation** | Caller đã gửi tín hiệu hủy; callFailed hoặc terminal signal đến; không giữ stream/lease vô hạn. |
| **Overall deadline** | Tổng thời gian nhiều attempts bị chặn ở deadline; không có retry sau khi deadline hết. |

Với Reactor Netty, theo dõi metrics **active/idle/pending connections**, **pending acquisition time**, **response time** và callback/pipeline logs khi cần. Tên metrics/cause cụ thể phụ thuộc phiên bản. Với Apache HttpClient, dùng pool manager stats và transport logging có kiểm soát.

### 15.3. Không suy từ elapsed time ra đúng loại timeout

Ví dụ một test kết thúc sau 200 ms có thể do:

- Read timeout 200 ms.
- Call timeout 200 ms.
- Pool acquire timeout 200 ms.
- Một test watchdog chủ động interrupt sau 200 ms.
- Server đóng connection sớm tại mốc gần đó.

Do vậy, phải **kiểm tra exception và phase evidence**, không chỉ khẳng định “test qua vì chạy nhanh hơn 1 giây”. Tương tự, response 503 đến trong 200 ms không phải một timeout; nó là HTTP status lỗi.

## 16. Ma trận kiểm thử có chủ đích cho các tình huống mạng

| # | Kịch bản | Máy chủ/transport tạo tình huống | Bằng chứng và kết quả mong đợi |
| --- | --- | --- | --- |
| 1 | GET nhanh | MockWebServer trả 200 ngay. | Body đọc đủ, không timeout, 1 request. |
| 2 | Headers chậm hơn read timeout | setHeadersDelay lớn hơn ngưỡng. | Server nhận request; client lỗi trước khi có headers. |
| 3 | Headers chậm nhưng trong hạn | setHeadersDelay ngắn hơn ngưỡng. | Response thành công; negative control. |
| 4 | Body bắt đầu chậm | setBodyDelay lớn hơn read timeout. | Status 200 có, body read thất bại, Response đóng. |
| 5 | Body drip với gap quá dài | throttleBody gửi ít dữ liệu, khoảng gap lớn. | Read timeout khi đang đọc body. |
| 6 | Body drip đều nhưng rất lâu | Gap nhỏ hơn read timeout, tổng dài hơn call deadline. | Overall timeout kích hoạt, không treo. |
| 7 | Body bị cắt | Server gửi ít hơn Content-Length rồi đóng. | I/O/protocol/decode error, không coi là thành công. |
| 8 | Connection reset | Server chủ động reset giữa body. | Lỗi I/O được phân loại riêng. |
| 9 | HEAD/204 không body | Server trả đúng semantics không body. | Client không đợi body không tồn tại. |
| 10 | Pool max=1, request A giữ body | B tới cùng route khi A bận. | B pending, có thể acquire timeout; server chưa nhận B. |
| 11 | Pending queue đầy | Nhiều callers vượt pendingMax. | Fail-fast, không tích trữ vô hạn. |
| 12 | Cancel trong lúc pending | Hủy B trước khi A release. | B không tới server sau khi tài nguyên rảnh. |
| 13 | Cancel khi body đang đọc | Status đã về, bodyDelay dài. | Caller nhận cancellation/error; cleanup stream. |
| 14 | TCP connect bị drop | Mạng cô lập drop SYN. | Connect timeout, không có request HTTP. |
| 15 | TCP port không nghe | Kết nối tới port bị từ chối. | Connection refused nhanh, không nhầm connect timeout. |
| 16 | DNS resolution chậm | Fake resolver/DNS injector. | Resolver/deadline timeout được phân loại đúng. |
| 17 | TLS handshake stall | Raw TCP peer không hoàn tất TLS. | TCP thành công, TLS/deadline timeout. |
| 18 | Invalid certificate | TLS peer trả cert không tin cậy. | Certificate validation error, không phải timeout. |
| 19 | Upload body bị backpressure | Server không đọc đủ nhanh + payload lớn. | Write/upload timeout, kiểm tra bytes đã nhận. |
| 20 | Server chờ 100 Continue | Delay interim response có kiểm soát. | Phân biệt continue wait với network write stall. |
| 21 | 429 có Retry-After | Enqueue 429 và 200. | Không retry trước hint, không vượt deadline. |
| 22 | 503 rồi thành công | Enqueue 503, 503, 200. | Attempts/budget đúng, không retry storm. |
| 23 | POST đã commit nhưng mất response | Server ghi side effect rồi đóng. | Không tạo dữ liệu trùng nếu retry; cần idempotency. |
| 24 | Redirect sang đích chậm/khác host | Mock server trả Location. | Kiểm tra per-hop policy và timeout/deadline. |
| 25 | HTTP/2 multiplexing | Server HTTP/2 với stream delays. | Số stream khác số connection; không assert pool đơn giản. |
| 26 | Caller bị interrupt | Ngắt thread gọi sync client. | Giữ interrupt flag và không coi server rollback. |
| 27 | Application shutdown | Dừng khi vẫn có in-flight calls. | Cleanup pool/threads sau ngừng công việc hợp lệ. |

Không cần triển khai cả 27 trường hợp trong một test suite tối thiểu. Hãy ưu tiên các pha thực sự xuất hiện trong client/transport production, nhưng **không bỏ qua body stall, pool pressure, cancel và deadline tổng** chỉ vì test headers delay đã qua.

## 17. Chống flaky test trong CI và bảo vệ môi trường chạy

Các test mạng chậm dễ trở nên flaky nếu thiếu kiểm soát. Một số quy tắc:

### 17.1. Sử dụng port động và loopback

Chọn **server.start()** rồi sử dụng **server.url(...)**, hoặc bind port 0 với Reactor Netty và lấy port thực tế. Không hard-code 8080/9090; những port đó có thể đã bị chiếm trong CI. Dùng loopback để không phụ thuộc dịch vụ Internet, proxy hoặc firewall công ty.

### 17.2. Phân biệt timeout client với timeout test

Test nên có:

- **Client stage timeout**: ví dụ 200 ms để kiểm tra read timeout.
- **Overall call timeout**: ví dụ 3 giây để bảo vệ toàn call.
- **Test watchdog**: ví dụ 5 giây để chặn lỗi khiến test treo.

Test watchdog **không chứng minh HTTP client có timeout đúng** nếu nó là tầng đầu tiên ngắt công việc. Hãy kiểm tra class/cause và thời gian để biết đúng ngưỡng đã kích hoạt.

### 17.3. Không dùng assertion mốc thời gian quá sát

Đừng test “lỗi sau chính xác 200 ±1 ms”. Dùng khoảng cách đủ lớn giữa delay và timeout, và test tiến trình chờ bằng **monotonic clock**. Nếu cần benchmark p99 latency, đó là phép đo hiệu năng với nhiều mẫu, không phải một unit test sleep.

### 17.4. Cleanup mọi tài nguyên trên đường lỗi

Trong afterEach/finally, giải phóng:

- **MockWebServer.shutdown()**, Reactor Netty **server.disposeNow()**.
- **Response/ResponseBody/InputStream** của lời gọi đồng bộ.
- Subscription/Call/Future đang chạy; gửi cancel rồi dọn executor.
- **ConnectionProvider.dispose()** hoặc Apache CloseableHttpClient.close() do test tạo.
- Socket/TCP proxy/namespace và firewall rules dùng cho fault injection.
- Tệp tạm của streaming download.

Không dispose global resources hoặc pool đang được các test khác chia sẻ. Nếu test dùng pool Spring bean chung, tổ chức lifecycle qua test context phù hợp và tránh làm các test chạy song song ảnh hưởng lẫn nhau.

### 17.5. Phân lập tình huống để không tạo kết luận sai

Khi test headers delay, tránh đồng thời bật một pendingAcquireTimeout quá ngắn trên pool đang bão hòa. Khi test acquire timeout, không dùng HTTP/2 nếu đang kỳ vọng một connection chỉ phục vụ một request. Khi test TLS handshake, không dùng certificate không tin cậy khiến lỗi xảy ra trước giai đoạn dự định.

Nếu một test thất bại bất thường, hãy xem **sự kiện server đã gửi/nhận gì** thay vì lập tức tăng timeout test lên 30 giây.

### 17.6. Chẩn đoán theo dấu hiệu

| Dấu hiệu | Nguyên nhân cần kiểm tra |
| --- | --- |
| Test chậm headers nhưng trả 200 trước timeout | Client dùng cấu hình timeout khác, connection/route khác, hoặc headers delay không áp dụng. |
| Test body delay không lỗi | Test chỉ đọc status, body không được tiêu thụ hoặc read timeout dài hơn delay. |
| Test acquire timeout nhưng server nhận cả A và B | A release sớm, HTTP/2 multiplexing, pool không dùng đúng hoặc route khác. |
| Test connect timeout trả refused ngay | TCP port không nghe, không phải packet drop. |
| Test TLS timeout trả SSLHandshakeException sớm | Certificate/protocol mismatch chứ không phải TLS stall. |
| Test write timeout không lỗi | Payload quá nhỏ, OS buffer hấp thụ toàn bộ, hoặc server vẫn đọc. |
| Future canceled nhưng server vẫn ghi dữ liệu | Cancellation đến sau khi request đã tới server; đây có thể là behavior hợp lệ. |
| CI chỉ fail khi chạy song song | Pool/port/global resources dùng chung, contention hoặc timing quá sát. |
| HTTP 503 xuất hiện nhưng test mong timeout | Upstream/mock thực sự đã trả status; cần phân biệt lỗi HTTP và timeout local. |

## 18. Checklist triển khai bộ test timeout có giá trị

1. **Vẽ timeline của HTTP call** và chọn pha muốn gây trễ trước khi viết test.
2. **Phân biệt HTTP response timeout và connect/pool/TLS timeout**; không dùng delayed headers để chứng minh TCP connect timeout.
3. **Dùng mock server chạy qua socket thật** cho header delay, body delay, body drip và connection reset.
4. **Dùng raw TCP/TLS hoặc mạng cô lập** khi cần DNS, SYN drop, TLS handshake stall hoặc upload backpressure.
5. **Cấu hình timeout giai đoạn và overall deadline riêng**; không để watchdog test che lỗi client.
6. **Đồng bộ bằng latch/event**, không dùng sleep để phỏng đoán request đã đến server.
7. **Xác minh server request count** để phát hiện retry, cancel race và request ngoài ý muốn.
8. **Đọc response body trong test** nếu muốn kiểm tra body timeout; status 200 chưa đủ.
9. **Đóng stream/response và hủy Future/subscription** trên mọi nhánh.
10. **Không coi cancellation là rollback**; với POST cần idempotency hoặc đối soát.
11. **Kiểm thử pool saturation thật** với max connections nhỏ, pending queue và acquire timeout rõ.
12. **Phân loại exception/cause theo transport**, không tạo HTTP 408/504 giả cho lỗi local.
13. **Test retry budget và Retry-After** với overall deadline và số attempts có thể quan sát.
14. **Tách HTTP/1.1 và HTTP/2** khi giả định mỗi connection phục vụ một request.
15. **Chạy qua CI ổn định**: port động, loopback, timing có khoảng cách, watchdog và cleanup.
16. **Không bật trust-all TLS hay sửa firewall production** để tạo network test; fault injection phải cô lập và có teardown.
17. **Ghi metric phase-specific**: pool acquire, connect/TLS, response headers/body, logical duration và error kind.
18. **Kiểm tra negative control**, ví dụ tăng read timeout lên đủ lớn thì cùng một delayed response phải thành công.

### Câu hỏi tự kiểm tra

1. Một server chờ 1 giây trước khi gửi status line; test đó kiểm tra connect timeout hay response header wait?
2. Vì sao một response 200 chưa bảo đảm client đã tải xong body?
3. Nếu server gửi một byte mỗi 100 ms trong 10 giây, read timeout 500 ms và overall deadline 2 giây có thể cho kết quả khác nhau thế nào?
4. Tại sao một HTTP server accept chậm không bảo đảm TCP connect bị timeout?
5. Vì sao gửi payload 20 byte tới server không đọc request body chưa chắc làm write timeout?
6. Khi pool max=1 nhưng client dùng HTTP/2, request thứ hai có nhất thiết phải pending không?
7. Nếu client cancel POST sau khi request đã tới server, có thể kết luận giao dịch đã bị rollback không?
8. Trong WebClient, vì sao timeout đặt sau retryWhen có ý nghĩa khác timeout đặt trước?
9. Test dùng MockRestServiceServer có xác minh được DNS failure hoặc TLS handshake timeout thực không?
10. Những bằng chứng tối thiểu nào chứng minh một request đã thất bại ở pha body, không phải trước khi nhận headers?

**Kết luận:** Muốn kiểm thử timeout chính xác, phải làm chậm **đúng giai đoạn** của request: pool acquisition, DNS, TCP, TLS, upload, response headers, response body và toàn bộ chuỗi retries. **MockWebServer** là công cụ hiệu quả cho các pha HTTP; những pha thấp hơn cần raw socket hoặc network fault injection có kiểm soát. Một test đáng tin không chỉ assert exception: nó chứng minh request đã đi đến đâu, **giới hạn nào kích hoạt**, **có bao nhiêu attempts**, và **socket/body/subscription có được giải phóng**. Đó là nền tảng để xây HTTP client tin cậy khi mạng gặp sự cố thực.

### Tài liệu tham khảo

- [OkHttp — Call, timeouts và cancellation](https://square.github.io/okhttp/features/calls/) — synchronous/async calls, cancel và call lifecycle.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — máy chủ test HTTP qua socket.
- [OkHttp — Timeouts](https://square.github.io/okhttp/features/calls/#timeouts) — connect, read, write và call timeout.
- [OkHttp — EventListener](https://square.github.io/okhttp/features/events/) — các mốc DNS, connect, TLS, request/response.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — client, connectTimeout, sendAsync và cancellation.
- [Java SE 21 — HttpRequest.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html) — request timeout.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — ofString, ofInputStream và body lifecycle.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, RestTemplate và request factory.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — response body, cancellation, status handling.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connection pool, timeout, TLS, metrics.
- [Reactor Core — Retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — retryWhen, backoff, error operators.
- [Apache HttpClient 5 — RequestConfig](https://hc.apache.org/httpcomponents-client-5.5.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.html) — connection request timeout và response timeout.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status, Retry-After, idempotency và HTTP semantics.
