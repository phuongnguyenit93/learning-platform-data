# EventListener và MockWebServer trong quan sát, kiểm thử

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, việc thiết kế HTTP client đáng tin cậy không dừng ở tạo đúng URI, header và method. Ứng dụng tích hợp còn phải giải thích được *request mất thời gian ở đâu*, *có thực sự kết nối đến dịch vụ không*, *có bị redirect hoặc thử lại không*, và *phản hồi chậm hoặc mạng ngắt giữa chừng được xử lý thế nào*. **OkHttp** cung cấp hai công cụ bổ trợ rất hữu ích cho các câu hỏi đó: **`EventListener`** để quan sát vòng đời một `Call`, và **`MockWebServer`** để kiểm tra HTTP request/response thật trong môi trường có thể điều khiển.

Bài thuộc chương **OkHttp**. Các ví dụ Java bên dưới dùng **OkHttp 4.12.x** và module **`okhttp3.mockwebserver`** cùng phiên bản; đây là phiên bản minh họa ổn định, **không phải khẳng định bản mới nhất**. Với OkHttp 5.x, đặc biệt artifact MockWebServer mới, package/API có thể khác; phải kiểm tra tài liệu và dependency của phiên bản dự án đang sử dụng. Chúng ta phân biệt rõ những gì quan sát được bằng sự kiện với những gì chỉ xác minh được bằng HTTP server kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vị trí của `EventListener` trong pipeline OkHttp và phân biệt nó với **application interceptor** và **network interceptor**.
2. Ghi lại các mốc `callStart`, DNS, connect/TLS, gửi request, nhận response và kết thúc/thất bại của một `Call`.
3. Tạo `EventListener.Factory` cung cấp **một listener độc lập cho mỗi Call**, tránh dùng chung trạng thái timing không an toàn giữa nhiều request.
4. Hiểu tại sao **không phải mọi Call đều có sự kiện DNS/connect/TLS**, và tại sao thứ tự/số lần sự kiện có thể khác khi connection được tái sử dụng, redirect hoặc retry.
5. Dùng `MockWebServer` để cấp phản hồi được lập trình trước và kiểm tra `RecordedRequest`: method, path, headers và raw body.
6. Kiểm thử timeout, trả lỗi HTTP, body chậm, redirect, số lần request tới server và sự khác nhau giữa HTTP status lỗi với lỗi I/O.
7. Thiết kế telemetry bảo vệ bí mật, tránh metric cardinality lớn, resource leak và những assertion dễ vỡ.

## 2. Quan sát qua lớp nào?

Một `OkHttpClient` có thể được tái sử dụng cho nhiều `Call`. Mỗi `Call` đại diện cho **một lời gọi logic** từ application, nhưng bên trong nó có thể có **nhiều network exchanges** nếu theo redirect hoặc phục hồi lỗi mạng theo chính sách được bật.

~~~mermaid
flowchart LR
    A["Ứng dụng"] --> B["OkHttpClient.newCall(request)"]
    B --> C["Application interceptor (nếu có)"]
    C --> D["Retry / follow-up và route selection"]
    D --> E["Network interceptor (nếu có)"]
    E --> F["DNS / TCP / TLS / HTTP exchange"]
    F --> G["Server"]
    B -. "Lifecycle callbacks" .-> L["EventListener cho Call"]
    D -. "Sự kiện từng pha khi phát sinh" .-> L
    F -. "Sự kiện I/O" .-> L
    G -. "Request thật và phản hồi test" .-> M["MockWebServer"]
~~~

| Công cụ | Quan sát được | Không nên dùng nó để |
| --- | --- | --- |
| **`EventListener`** | Call lifecycle, DNS, connection, request/response headers/body và lỗi I/O ở các pha | Sửa body hoặc ép retry; tự suy ra thời gian xử lý server chính xác |
| **Application interceptor** | Request/response logic bao quanh chuỗi follow-up; có thể sửa header, đo toàn call | Giả định luôn thấy từng kết nối TCP hoặc từng exchange của redirect |
| **Network interceptor** | Một network exchange khi có mạng thực; hữu ích cho header ở cấp exchange | Thấy tất cả cache hits mà không dùng mạng, hoặc thay thế đầy đủ EventListener |
| **`MockWebServer`** | Request **đã đến test server**, headers, raw body; tạo response/chậm/ngắt kết nối theo kịch bản | Giả lập đầy đủ Internet thật, TLS production, load balancer và mọi failure mode bằng một mock duy nhất |

Một **HTTP 503** là *phản hồi hợp lệ về giao thức*, không phải `IOException` chỉ vì status thuộc nhóm 5xx. Tương tự, `EventListener.callFailed` nói về Call thất bại ở tầng thực thi; việc server trả 404/503 mà application đọc hết body bình thường không mặc nhiên khiến `callFailed` được gọi.

## 3. Các pha thường gặp của EventListener

`EventListener` thuộc package `okhttp3`. OkHttp gọi callback khi bước tương ứng xảy ra. Một luồng điển hình cho **HTTPS và kết nối mới** có thể như sau:

~~~text
callStart
  proxySelectStart / proxySelectEnd      (nếu có)
  dnsStart / dnsEnd
  connectStart
  secureConnectStart / secureConnectEnd (HTTPS khi thiết lập TLS mới)
  connectEnd
  connectionAcquired
  requestHeadersStart / requestHeadersEnd
  requestBodyStart / requestBodyEnd      (khi có body và thực sự gửi)
  responseHeadersStart / responseHeadersEnd
  responseBodyStart / responseBodyEnd    (khi có body được đọc)
  connectionReleased
callEnd                                    (Call hoàn tất bình thường)
~~~

Đây **không phải danh sách bắt buộc cho mọi Call**. Một số pha có thể vắng mặt, lặp lại hoặc kết thúc bằng callback lỗi. Các event được phát ra khi thao tác tương ứng diễn ra, không phải để điền đủ một bộ histogram cố định.

| Callback | Thường biểu thị | Chú ý khi suy luận |
| --- | --- | --- |
| `callStart` | Call bắt đầu được thực thi | Không đồng nghĩa byte đầu tiên đã gửi lên mạng |
| `dnsStart` / `dnsEnd` | Bắt đầu/kết thúc phân giải DNS | Có thể không xuất hiện nếu tái sử dụng connection hoặc đường đi khác |
| `connectStart` / `connectEnd` | Đang thiết lập một kết nối mạng mới | Có thể có nhiều route/IP; không phải mỗi Call một connect |
| `secureConnectStart` / `secureConnectEnd` | TLS handshake cho kết nối HTTPS mới | Không chạy lại khi reuse TLS connection |
| `connectionAcquired` | Call có connection để trao đổi | HTTP/2 có thể có nhiều stream trên cùng connection |
| `requestHeadersStart` / `requestHeadersEnd` | Phát request headers | Có thể xuất hiện nhiều lần khi follow-up |
| `requestBodyStart` / `requestBodyEnd` | Gửi request body | GET không body thường không có cặp này |
| `responseHeadersStart` / `responseHeadersEnd` | Nhận response headers | Đọc đủ headers không đồng nghĩa đã đọc xong body |
| `responseBodyStart` / `responseBodyEnd` | Đọc/hoàn thành đọc body response | Thời điểm phụ thuộc cách ứng dụng tiêu thụ body |
| `connectionReleased` | Call trả quyền sử dụng connection về quản lý của client | Không đồng nghĩa TCP socket bị đóng |
| `callEnd` | Call hoàn tất theo vòng đời OkHttp | Có thể đến **sau** lúc `execute()` trả `Response` |
| `callFailed` | Call kết thúc bằng lỗi I/O | Không đồng nghĩa mọi HTTP 4xx/5xx đều thất bại |

Ngoài ra có callback như `connectFailed`, `requestFailed` và `responseFailed` cho những lỗi xảy ra ở pha cụ thể. Khi phân tích một lỗi, nên ghi **pha lỗi và exception class**, không chỉ lấy message mà có thể chứa thông tin nhạy cảm.

### 3.1. Kết nối được tái sử dụng khiến một số callback biến mất

~~~text
Call A (connection mới):
  DNS -> TCP -> TLS -> connectionAcquired -> HTTP -> connectionReleased

Call B (connection có sẵn trong pool):
  connectionAcquired -> HTTP -> connectionReleased
  (không cần DNS/TCP/TLS mới)
~~~

Nếu Call B không có `dnsStart` thì **không được kết luận đo DNS mất 0 ms**. Đúng hơn: *không có pha tra cứu DNS riêng được ghi nhận cho Call này*. Metric cần phân biệt **“không diễn ra/không quan sát được”** với số đo **0**.

Đối với HTTP/2, nhiều request logic có thể cùng dùng một connection; connection acquisition và stream lifecycle không đồng nghĩa có một TCP connection mới cho mỗi request. Event của các Call khác nhau có thể **xen kẽ về thời gian**, vì vậy không sử dụng biến global không gắn Call ID để tính timing.

### 3.2. Redirect và retry làm event lặp lại

~~~text
Call logic GET /old
  requestHeaders... responseHeaders... (302 Location: /new)
  requestHeaders... responseHeaders... (200 ở /new)
callEnd
~~~

Một `Call` có thể nhận nhiều response nội bộ, trong khi ứng dụng nhìn thấy response cuối. Không suy ra số HTTP attempts từ số `callStart`: thông thường một Call có một `callStart`, nhưng có thể phát sinh nhiều exchange bên trong.

Lưu ý `OkHttpClient` không tự retry mọi response 503; cơ chế phục hồi kết nối, HTTP follow-up và policy retry do ứng dụng tạo là các khái niệm khác nhau. Muốn biết **số request thật đến upstream**, hãy đối chiếu server logs hoặc `MockWebServer.getRequestCount()` trong test.

## 4. Sử dụng EventListener.Factory theo từng Call

Không nên chia sẻ một `EventListener` **có trạng thái mutable** giữa hàng trăm Call đồng thời. Thay vào đó, tạo một instance cho **mỗi Call** bằng `EventListener.Factory`:

~~~java
import okhttp3.Call;
import okhttp3.EventListener;
import okhttp3.OkHttpClient;

OkHttpClient client = new OkHttpClient.Builder()
        .eventListenerFactory(call -> new TimingListener())
        .build();
~~~

Factory nhận `Call` để có thể đọc metadata không nhạy cảm như request tag hoặc tạo ID tương quan. Một listener mới cho mỗi Call có thể giữ các mốc thời gian riêng mà không bị trộn giữa các request.

### 4.1. Ví dụ TimingListener có độ trễ và kết quả cuối

Ví dụ Java dưới đây tập trung vào **tổng thời gian Call**, **DNS khi pha đó xuất hiện**, và ghi nhận lỗi I/O. Dùng `System.nanoTime()` cho khoảng thời gian vì nó được thiết kế cho đo duration, không phụ thuộc thay đổi wall clock.

~~~java
import java.io.IOException;
import java.net.InetAddress;
import java.util.List;
import java.util.concurrent.TimeUnit;

import okhttp3.Call;
import okhttp3.EventListener;
import okhttp3.OkHttpClient;
import okhttp3.Response;

public final class TimingListener extends EventListener {
    private long callStartNanos;
    private long dnsStartNanos = -1L;

    @Override
    public void callStart(Call call) {
        callStartNanos = System.nanoTime();
        // Chỉ log host; path/query có thể chứa dữ liệu nhạy cảm.
        System.out.println("call start host="
                + call.request().url().host());
    }

    @Override
    public void dnsStart(Call call, String domainName) {
        dnsStartNanos = System.nanoTime();
    }

    @Override
    public void dnsEnd(
            Call call, String domainName, List<InetAddress> addresses) {
        if (dnsStartNanos != -1L) {
            long duration = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - dnsStartNanos);
            System.out.println("dns durationMs=" + duration);
            dnsStartNanos = -1L;
        }
    }

    @Override
    public void responseHeadersEnd(Call call, Response response) {
        System.out.println("HTTP status=" + response.code());
        // Không đọc response.body().string() ở đây.
    }

    @Override
    public void callEnd(Call call) {
        finish("ok", null);
    }

    @Override
    public void callFailed(Call call, IOException ioe) {
        finish("io-failed", ioe);
    }

    private void finish(String outcome, IOException error) {
        long elapsed = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - callStartNanos);
        String cause = error == null
                ? "none" : error.getClass().getSimpleName();

        System.out.println("call outcome=" + outcome
                + " elapsedMs=" + elapsed
                + " errorClass=" + cause);
    }
}
~~~

Khi xây client:

~~~java
OkHttpClient client = new OkHttpClient.Builder()
        .eventListenerFactory(call -> new TimingListener())
        .build();
~~~

Ví dụ trên để `System.out` cho dễ học. Production nên dùng metrics/tracing API, tránh log trực tiếp dữ liệu nhạy cảm. Đoạn mã giả định một `TimingListener` được tạo cho một Call, đúng với factory; không tái sử dụng cùng listener object cho mọi Call.

**Không nên đặt mọi callback vào biểu thức trừ các timestamp của một lần duy nhất.** Trong trường hợp DNS/connect lặp lại, phải ghi nhiều span hoặc tổng hợp rõ ràng; biến `dnsStartNanos` ở ví dụ chỉ lưu **một cặp DNS gần nhất** và không đại diện cho mọi lần thử DNS.

### 4.2. Đo nhiều pha mà không đánh tráo ý nghĩa

Nếu muốn thêm `connectStart`/`connectEnd`:

~~~java
import java.net.InetSocketAddress;
import java.net.Proxy;
import okhttp3.Call;
import okhttp3.Protocol;

// Các phương thức minh họa bổ sung bên trong TimingListener:
private long connectStartNanos = -1L;

@Override
public void connectStart(
        Call call, InetSocketAddress address, Proxy proxy) {
    connectStartNanos = System.nanoTime();
}

@Override
public void connectEnd(
        Call call, InetSocketAddress address,
        Proxy proxy, Protocol protocol) {
    if (connectStartNanos != -1L) {
        long millis = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - connectStartNanos);
        System.out.println("connect durationMs=" + millis);
        connectStartNanos = -1L;
    }
~~~

Đoạn này là phần thân mở rộng của lớp `TimingListener` phía trên, **không phải một Java class độc lập**. Nếu một route thử nhiều IP, bị `connectFailed` rồi thử route khác, cần ghi nhận từng attempt và reset state khi thất bại. Không lấy độ dài giữa callback của hai lần connect khác nhau rồi gắn nhãn “TCP latency”.

### 4.3. Vì sao Call không kết thúc ngay sau `execute()`?

OkHttp `Call.execute()` có thể trả về `Response` khi response headers đã sẵn sàng, **trước khi body được đọc xong**. Với response có body, Call thường chỉ thực sự hoàn tất khi ứng dụng đọc hoặc đóng response body phù hợp.

~~~java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
        .url("https://api.partner.example/v1/orders/42")
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    System.out.println(response.code());
    if (response.body() != null) {
        String json = response.body().string(); // Đọc một lần.
        System.out.println("Chars: " + json.length());
    }
} // Đóng Response kể cả khi parse lỗi.
~~~

Vì thế một metric “thời gian trả `Response`” và “thời gian hoàn tất Call/body” **không đồng nhất**. Nếu body được đọc chậm hoặc response bị bỏ quên, `callEnd`/`connectionReleased` có thể bị trì hoãn.

Trong lời gọi async `enqueue(Callback)` cũng phải đóng `Response` trong `onResponse`. Không đóng body sẽ làm rò rỉ tài nguyên, ảnh hưởng connection pool và khiến số liệu timing khó hiểu.

## 5. EventListener khác interceptor ở những điểm quan trọng nào?

| Nhu cầu | Chọn công cụ | Vì sao |
| --- | --- | --- |
| Đo DNS, connect, TLS, acquisition | **EventListener** | Có callback theo pha trong transport |
| Thêm `Authorization`, correlation ID, policy headers | **Application interceptor** hoặc cấu hình request | Cần thay request trước khi gửi |
| Quan sát từng network exchange khi follow-up | **Network interceptor** và/hoặc EventListener | Application interceptor có thể bao quanh cả chuỗi |
| Đo thời gian parse JSON của ứng dụng | **Tầng ứng dụng** | EventListener không biết thời gian deserialize nghiệp vụ sau đó |
| Đo đúng request đến server | **MockWebServer** / server observability | Listener phía client không chứng minh server đã nhận hay xử lý |
| Thay đổi status/body trả về | Handler/interceptor thích hợp | EventListener không được dùng để mutate response |
| Log request body | Cần chính sách bảo mật riêng; thường **không log** | Có thể lộ PII/token và tiêu thụ stream một lần |

**Một EventListener không thay thế HTTP logging interceptor.** Ngược lại, một logging interceptor không cho bạn thời gian DNS/TLS có độ phân giải theo pha. Khi bật logging ở môi trường phát triển, dùng mức tối thiểu cần thiết và che header/body nhạy cảm. Với request body streaming, việc đọc body để log có thể làm thay đổi hành vi hoặc tạo overhead lớn.

## 6. MockWebServer: server HTTP thật trên loopback

`MockWebServer` thuộc bộ công cụ kiểm thử OkHttp; nó mở cổng HTTP trên máy cục bộ, nhận request thực và cho phép ứng dụng chuẩn bị response theo kịch bản. Đây là **integration test ở cấp HTTP**, không phải mock method Java.

Ví dụ dependency cho **OkHttp 4.12.0** (đưa test server vào test scope):

~~~groovy
dependencies {
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    testImplementation("org.junit.jupiter:junit-jupiter:<junit-version>")
}

test {
    useJUnitPlatform()
}
~~~

Với Maven, dùng `com.squareup.okhttp3:okhttp` trong application dependencies và `com.squareup.okhttp3:mockwebserver` với `scope=test`, đồng bộ version. **Không thêm MockWebServer vào runtime production** nếu chỉ dùng trong test. Nếu dùng OkHttp 5.x, cần kiểm tra tên artifact/package của MockWebServer 3 và cách Java gọi Kotlin APIs tương ứng; các import `okhttp3.mockwebserver.*` bên dưới được viết **theo bản 4.12.x**.

### 6.1. Chu trình test cơ bản

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as MockWebServer
    participant C as OkHttpClient
    T->>S: start(), enqueue(response)
    T->>C: newCall(request).execute()
    C->>S: HTTP request thật trên 127.0.0.1
    S-->>C: Response đã cấu hình
    C-->>T: Response
    T->>S: takeRequest(timeout)
    S-->>T: RecordedRequest
    T->>T: assert method / path / headers / body
    T->>S: shutdown()
~~~

Các API chính:

| API | Vai trò |
| --- | --- |
| `new MockWebServer()` và `start()` | Khởi chạy server; cổng tự cấp nếu không chọn cổng cụ thể |
| `server.url("/path")` | Tạo URL an toàn dựa trên host/port thật của test server |
| `server.enqueue(new MockResponse()...)` | Xếp response vào hàng đợi cho request tiếp theo |
| `server.takeRequest(timeout, unit)` | Lấy request đã nhận trong khoảng chờ giới hạn; có thể trả `null` |
| `RecordedRequest.getMethod()` | Method server thấy trên wire |
| `getPath()`, `getHeader(name)` | Path/query và header server nhận |
| `getBody().readUtf8()` | Đọc request body đã ghi nhận dưới dạng UTF-8 **khi đúng là text** |
| `getBody().readByteArray()` | Lấy raw bytes để so sánh binary/checksum |
| `getRequestCount()` | Đếm số request đến test server |
| `shutdown()` | Dừng server và giải phóng cổng/tài nguyên |

**Quan trọng:** dùng `takeRequest(timeout, unit)` thay vì `takeRequest()` không giới hạn ở các test có nguy cơ lỗi, để suite không treo vô hạn khi request không đến server.

Nếu test thực hiện các request **đồng thời**, không nên giả định thứ tự phản hồi định trước được gắn với request theo thứ tự nghiệp vụ. Trong trường hợp đó, dùng dispatcher trả response theo **path/headers** hoặc đánh dấu ID để correlation, thay vì chỉ dựa vào FIFO.

## 7. Bài kiểm thử đầy đủ: POST JSON, headers và EventListener

Ví dụ JUnit 5 cho OkHttp 4.12.x: test tạo server, một response JSON, listener đếm `callEnd` và `callFailed`, gửi POST và kiểm tra raw request thực tế.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import okhttp3.Call;
import okhttp3.EventListener;
import okhttp3.MediaType;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.RequestBody;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.Test;

class OkHttpObservationTest {

    @Test
    void recordsPostAndCompletesOneCall() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        AtomicInteger ended = new AtomicInteger();
        AtomicInteger failed = new AtomicInteger();

        OkHttpClient client = new OkHttpClient.Builder()
                .eventListenerFactory(call -> new EventListener() {
                    @Override
                    public void callEnd(Call call) {
                        ended.incrementAndGet();
                    }

                    @Override
                    public void callFailed(Call call, IOException ioe) {
                        failed.incrementAndGet();
                    }
                })
                .build();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(201)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"id\":\"A-42\"}"));

            String json = "{\"sku\":\"CA-PHE\",\"note\":\"Cà phê sữa\"}";
            RequestBody body = RequestBody.create(
                    json, MediaType.get("application/json; charset=utf-8"));

            Request request = new Request.Builder()
                    .url(server.url("/v1/orders?source=test"))
                    .header("Accept", "application/json")
                    .header("X-Correlation-Id", "test-42")
                    .post(body)
                    .build();

            try (Response response = client.newCall(request).execute()) {
                assertEquals(201, response.code());
                assertNotNull(response.body());
                assertEquals("{\"id\":\"A-42\"}",
                        response.body().string());
            }

            RecordedRequest seen =
                    server.takeRequest(1, TimeUnit.SECONDS);
            assertNotNull(seen);
            assertEquals("POST", seen.getMethod());
            assertEquals("/v1/orders?source=test", seen.getPath());
            assertEquals("test-42",
                    seen.getHeader("X-Correlation-Id"));
            assertEquals(json, seen.getBody().readUtf8());
            assertTrue(seen.getHeader("Content-Type")
                    .startsWith("application/json"));

            assertEquals(1, server.getRequestCount());
            assertEquals(1, ended.get());
            assertEquals(0, failed.get());
        } finally {
            client.dispatcher().executorService().shutdown();
            client.connectionPool().evictAll();
            server.shutdown();
        }
    }
}
~~~

Các điểm kỹ thuật được kiểm chứng:

1. **Request thực sự được gửi** qua socket loopback, không phải một hàm mock trả `201`.
2. Server đọc được JSON tiếng Việt nguyên vẹn nhờ charset UTF-8 của `RequestBody`.
3. Header, query và method phải đúng như hợp đồng.
4. `callEnd` được đếm sau khi response đã được tiêu thụ/đóng; `callFailed` không xuất hiện chỉ vì body có status.
5. `getRequestCount() == 1` chứng minh trong kịch bản này chỉ có một request đến test server.

Trong test, client được tạo riêng để cô lập cấu hình. Trong production, hãy dùng **một `OkHttpClient` dùng chung** và quản lý dispatcher, connection pool, cache (nếu có) theo lifecycle ứng dụng; không tạo client mới cho mỗi lần gọi API.

### 7.1. Kiểm tra lỗi HTTP không đồng nghĩa callFailed

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setBody("temporarily unavailable"));

Request request = new Request.Builder()
        .url(server.url("/v1/orders/42"))
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    assertEquals(503, response.code());
    assertNotNull(response.body());
    assertEquals("temporarily unavailable",
            response.body().string());
}
~~~

Đây là **đoạn trích nằm trong test có `server` và `client` đã được khởi tạo**. Nếu không có interceptor hoặc tầng ứng dụng ném exception riêng, response `503` vẫn là một `Response` bình thường. EventListener ghi `responseHeadersEnd` và `callEnd` sau khi body hoàn tất, **không bắt buộc gọi `callFailed`**.

Nếu ứng dụng muốn chuyển 503 thành lỗi nghiệp vụ, làm việc đó **sau khi đọc response code/body theo contract**; không cố diễn giải mọi status 5xx thành lỗi transport.

## 8. Kiểm thử timeout và kết nối lỗi

### 8.1. Server trì hoãn response headers

`MockResponse.setHeadersDelay(...)` làm server chậm gửi headers. Với `readTimeout` ngắn và `retryOnConnectionFailure(false)` để test dễ dự đoán, client thường phát sinh lỗi timeout trước khi nhận status:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;

// Bên trong một JUnit test:
MockWebServer server = new MockWebServer();
server.start();

OkHttpClient client = new OkHttpClient.Builder()
        .readTimeout(100, TimeUnit.MILLISECONDS)
        .retryOnConnectionFailure(false)
        .build();

try {
    server.enqueue(new MockResponse()
            .setHeadersDelay(600, TimeUnit.MILLISECONDS)
            .setBody("late"));

    Request request = new Request.Builder()
            .url(server.url("/slow"))
            .get()
            .build();

    assertThrows(IOException.class, () -> {
        try (Response response = client.newCall(request).execute()) {
            if (response.body() != null) {
                response.body().string();
            }
        }
    });
} finally {
    client.dispatcher().executorService().shutdown();
    client.connectionPool().evictAll();
    server.shutdown();
}
~~~

Đoạn này minh họa một **request không nhận đủ response kịp thời**; loại exception cụ thể có thể khác theo nơi timeout xảy ra. Trong test production, cần assert đúng type/cause mong muốn của phiên bản và môi trường, nhưng không nên gắn chặt vào một thông điệp exception do socket/OS tạo.

**Phân biệt các timeout:**

| Timeout | Cấp áp dụng | Thứ cần kiểm tra |
| --- | --- | --- |
| `connectTimeout` | Thiết lập TCP connection | Không áp dụng khi connection có sẵn trong pool |
| `readTimeout` | Thời gian chờ thao tác đọc I/O | Không nhất thiết là deadline toàn call; body chậm có thể timeout |
| `writeTimeout` | Thời gian chờ thao tác ghi | Quan trọng khi upload/peer tiếp nhận chậm |
| `callTimeout` | Giới hạn tổng thời gian cho **một OkHttp Call** | Bao gồm redirect/follow-up trong Call; retry **bên ngoài** Call cần deadline nghiệp vụ riêng |

Nếu tầng ứng dụng tạo **nhiều `Call`** với cơ chế retry của mình, mỗi `callTimeout` chỉ giới hạn Call tương ứng; thời gian backoff và các Call mới vẫn cộng dồn ngoài timeout đó. Hãy đặt **deadline tổng của thao tác nghiệp vụ** khi cần.

### 8.2. Ngắt kết nối có chủ đích

MockWebServer 4.x hỗ trợ một số `SocketPolicy` như `DISCONNECT_AT_START` để mô phỏng server đóng kết nối sớm. Ví dụ:

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;

server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START));
~~~

Kết hợp `retryOnConnectionFailure(false)` để giảm những lần thử lại tự động trong bài kiểm tra một lỗi cụ thể. **Không khẳng định server đã nhận đầy đủ request body** khi socket bị đóng ngay từ đầu; số request được ghi nhận tùy thời điểm đóng kết nối.

Một test tinh hơn có thể cho server đọc hết POST body, sau đó ngắt trước khi gửi response. Client thấy `IOException` nhưng server có thể đã ghi dữ liệu; điều này minh họa vì sao **timeout/reset không chứng minh request chưa được xử lý**. Với POST thanh toán, cần idempotency key theo hợp đồng hoặc truy vấn trạng thái trước khi retry.

### 8.3. Body chậm và phân biệt thời gian nhận headers

~~~java
server.enqueue(new MockResponse()
        .setBody("0123456789")
        .setBodyDelay(500, TimeUnit.MILLISECONDS));
~~~

Với `readTimeout` nhỏ, `execute()` có thể nhận được `Response` và status **trước khi việc đọc `response.body().string()` bị timeout**. Vì vậy cần kiểm thử **việc tiêu thụ body**, không chỉ assert `execute()` đã trả response.

EventListener giúp phân biệt `responseHeadersEnd` đã xảy ra nhưng `responseBodyEnd` chưa xảy ra, hoặc `callFailed` đến trong quá trình đọc body.

## 9. Quan sát redirect và retry bằng request count

### 9.1. Redirect tạo thêm request trong một Call

OkHttp thường hỗ trợ follow redirects theo client policy. Với GET và Location tương đối, test có thể xếp hai response:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(302)
        .addHeader("Location", "/new"));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("finished"));

Request request = new Request.Builder()
        .url(server.url("/old"))
        .get()
        .build();

try (Response response = client.newCall(request).execute()) {
    assertEquals(200, response.code());
    assertEquals("finished", response.body().string());
}

assertEquals(2, server.getRequestCount());

RecordedRequest first =
        server.takeRequest(1, TimeUnit.SECONDS);
RecordedRequest second =
        server.takeRequest(1, TimeUnit.SECONDS);
assertNotNull(first);
assertNotNull(second);
assertEquals("/old", first.getPath());
assertEquals("/new", second.getPath());
~~~

Đoạn code giả định `server` và `client` đã tạo trong test, cũng như các import JUnit/MockWebServer cần thiết. Một `Call` trả response cuối `200` nhưng **test server đã nhận hai HTTP requests**. `EventListener.callStart` vẫn đại diện cho Call logic; pha headers/connection có thể ghi nhận nhiều lần.

**Đừng suy ra mọi redirect giữ nguyên method/body.** Với `301/302/303`, method có thể thay đổi; với `307/308`, hợp đồng HTTP yêu cầu giữ method khi follow, nhưng **client cụ thể có thể không tự follow một số method/redirect**. Trong những API ghi dữ liệu, cần test method và body của request ở đích, không chỉ status cuối.

### 9.2. Thử lại ở tầng ứng dụng: mỗi lần phải tạo Call mới

Một `Call` của OkHttp là **one-shot**: không gọi `execute()` hai lần trên cùng instance. Khi retry do application quản lý, hãy tạo một `Call` mới:

~~~java
Request request = new Request.Builder()
        .url(server.url("/availability"))
        .get()
        .build();

server.enqueue(new MockResponse()
        .setResponseCode(503)
        .setBody("busy"));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("ok"));

int firstStatus;
try (Response first = client.newCall(request).execute()) {
    firstStatus = first.code();
    if (first.body() != null) {
        first.body().string();
    }
}

if (firstStatus == 503) {
    try (Response second = client.newCall(request).execute()) {
        assertEquals(200, second.code());
        assertEquals("ok", second.body().string());
    }
}
assertEquals(2, server.getRequestCount());
~~~

Đây là demo cho **GET idempotent** và hai lần thử rõ ràng; nó **chưa có** backoff, jitter, `Retry-After`, giới hạn lần thử hoặc deadline tổng. Trong production, phải kiểm soát những điều kiện này để tránh retry storm. Một OkHttp `Request` có thể được dùng để tạo Call mới khi body còn phát lại được; **không** dùng lại nguồn body one-shot đã tiêu thụ.

Lưu ý `retryOnConnectionFailure(false)` điều khiển hành vi phục hồi các lỗi kết nối ở tầng OkHttp; **không đồng nghĩa** “vô hiệu hóa mọi retry nghiệp vụ” do code như ví dụ tự thực hiện, và không có nghĩa OkHttp tự thử lại mọi response HTTP 503.

### 9.3. Dùng dispatcher khi request chạy đồng thời

`server.enqueue(...)` cấp response theo thứ tự request đến server. Khi hai request được thực hiện song song, request nào đến trước có thể không cố định. Nếu response cần gắn với path:

~~~java
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;

server.setDispatcher(new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        if ("/orders/1".equals(request.getPath())) {
            return new MockResponse().setBody("{\"id\":1}");
        }
        if ("/orders/2".equals(request.getPath())) {
            return new MockResponse().setBody("{\"id\":2}");
        }
        return new MockResponse().setResponseCode(404);
    }
});
~~~

**Không đồng thời sử dụng FIFO enqueue và một dispatcher custom mà không hiểu cơ chế điều phối của phiên bản đang dùng.** Nếu test cần kiểm soát thứ tự chính xác, thiết kế giao thức đồng bộ của test (latches/barriers) thay vì dựa vào sleep ngẫu nhiên.

## 10. Quan sát connection reuse, HTTP/2 và giới hạn của test

Khi nhận nhiều response liên tiếp trên cùng `OkHttpClient`, connection có thể được tái sử dụng từ pool. Khi đó một Call sau có thể không phát sinh DNS/TCP/TLS events; chỉ xuất hiện `connectionAcquired` và các events request/response.

HTTP/2 hỗ trợ nhiều stream trên một TCP/TLS connection, nên các Call chạy đồng thời có thể chia sẻ connection nếu server/client đã thương lượng giao thức phù hợp. **Đừng đo số Call rồi coi đó là số TCP connections.** Đồng thời, HTTP/2 không xóa head-of-line blocking ở tầng TCP khi mất gói.

Trong test:

- Để xác minh **reuse**, có thể quan sát `connectionAcquired` hoặc số connect events, và so sánh với log server/`RecordedRequest.getSequenceNumber()` trong tình huống HTTP/1.1 được kiểm soát. Không hardcode rằng mọi test luôn dùng đúng một socket: connection có thể bị đóng hoặc client chọn route khác.
- Để xác minh **HTTP/2**, server phải thực sự hỗ trợ h2 và quá trình TLS/ALPN (khi dùng HTTPS) phải thành công. MockWebServer cấu hình HTTP/1.1 mặc định **không tự chứng minh** HTTP/2 multiplexing.
- Nếu cấu hình MockWebServer sử dụng HTTPS, phải cung cấp chứng chỉ phù hợp và trust configuration **chỉ cho test**; không tắt certificate validation/hostname verification ở production để chạy test nhanh.
- Trong nhiều test song song, đặt giới hạn in-flight, thread pool và timeouts để tránh test suite chết do connection/resource exhaustion.

`EventListener` đo ở phía client. Nó không thể tự cung cấp các số như thời gian xử lý database của server hoặc latency từng reverse proxy. Muốn phân tích end-to-end, hãy kết hợp với **server-side tracing**, trace context được truyền an toàn qua headers và metrics ở các chặng.

## 11. Thiết kế telemetry tốt cho ứng dụng tích hợp

Bộ dữ liệu quan sát tối thiểu cho một HTTP call nên gồm:

| Dữ liệu | Nguồn phù hợp | Khuyến nghị |
| --- | --- | --- |
| Phụ thuộc/host đích đã chuẩn hóa | `call.request().url().host()` hoặc cấu hình service | Không đưa raw user-controlled hostname vào metric label |
| HTTP method | Request | Cardinality thấp, dùng được |
| URI template | Lớp tạo request | Dùng `/orders/{id}`, không dùng nguyên `/orders/123` |
| Total Call duration | `callStart` → `callEnd/callFailed` | Chú ý bao gồm thời gian đọc/đóng body |
| DNS/connect/TLS duration | EventListener pairs khi có | **Không diễn ra** khác 0 ms |
| Response status | `responseHeadersEnd` hoặc response được trả | Status có thể thuộc một hop trung gian |
| Lỗi thực thi | `callFailed` và nguyên nhân đã phân loại | Tránh log message chứa URL/token |
| Bytes request/response | `requestBodyEnd`, `responseBodyEnd` | Có thể vắng mặt nếu body không có, chưa được đọc hoặc lỗi |
| Redirect/retry attempts | Kết hợp events và application policy | Đếm HTTP exchanges, không chỉ Call logic |
| Correlation/trace ID | Truyền qua header hoặc request tag | Không dùng PII làm ID; tránh log bí mật |
| Pool/dispatcher pressure | Connection/dispatcher metrics riêng khi có | EventListener đơn thuần không có đầy đủ thống kê pool |

### 11.1. Ví dụ tránh metric cardinality lớn

Không nên tạo nhãn metric:

~~~text
http_client_duration_ms{url="https://api.partner.example/orders/482935?email=a@x"}
~~~

Thay bằng:

~~~text
http_client_duration_ms{
  downstream="partner-orders",
  method="GET",
  route="/orders/{id}",
  outcome="success"
}
~~~

Trong production, export các nhãn bằng thư viện metrics được dự án quản lý, giới hạn số route và loại lỗi. Phải **che `Authorization`, cookie, query token, nội dung JSON và dữ liệu cá nhân** trong log/traces. `EventListener` không cần đọc raw body để đo thời gian mạng; đừng làm việc đó chỉ để “có thêm telemetry”.

### 11.2. Gắn listener với Call bằng metadata không nhạy cảm

Có thể dùng `Request.tag(...)` hoặc một correlation ID đã tạo ở tầng ứng dụng để liên kết các event về cùng thao tác. Nếu gắn object tùy chỉnh vào request tag, hãy giữ kích thước nhỏ và không chứa token/PII; mục đích là correlation, không phải lưu toàn bộ payload trong bộ nhớ của Call.

Trong các luồng async, không dựa trên `ThreadLocal` của thread gọi `enqueue()` để nhận diện Call: callbacks có thể chạy trên thread khác. Listener factory theo từng Call và trace context được truyền tường minh sẽ ổn định hơn.

## 12. Quản lý tài nguyên và độ tin cậy

### 12.1. Đóng Response là điều kiện thiết yếu

~~~java
try (Response response = client.newCall(request).execute()) {
    if (response.body() != null) {
        String body = response.body().string();
        // Parse/validate DTO theo Content-Type và contract.
    }
}
~~~

Nếu response body lớn, `string()` đọc toàn bộ body vào bộ nhớ; cần streaming với `ResponseBody.byteStream()`, giới hạn bytes và đóng response đúng lúc. Khi xử lý byte stream trong callback async, bảo đảm callback sẽ đóng body trong cả nhánh thành công và lỗi.

### 12.2. Không để event handler làm chậm I/O

Một `EventListener` chạy sát pipeline I/O của OkHttp. Nếu callback ghi log đồng bộ rất chậm, gọi network khác, block hoặc ném unchecked exception, nó có thể tăng latency và làm méo số đo. Nên:

- Thu thập số liệu nhỏ, thực hiện nhanh và không block.
- Đẩy dữ liệu sang công cụ metrics/tracing phù hợp với overhead được kiểm soát.
- Không mở recursive HTTP call vào chính cùng client từ callback đo timing.
- Không đọc toàn bộ response body trong `responseHeadersEnd`.
- Hạn chế số events/sampling khi QPS lớn và kiểm thử tác động overhead.

### 12.3. Retry và timeout phải được phối hợp

Một lỗi khi đọc body có thể đến **sau** khi upstream đã thực hiện side effect. Với GET idempotent, retry có thể hợp lý nếu có ngân sách và nguồn body đọc lại được. Với POST thanh toán, phải có idempotency key do server hỗ trợ hoặc kiểm tra trạng thái; chỉ vì `callFailed` được gọi **không đủ** để kết luận có thể thử lại.

OkHttp hỗ trợ cấu hình `connectTimeout`, `readTimeout`, `writeTimeout` và `callTimeout`. Nếu application có thêm vòng retry tạo nhiều `Call`, deadline nghiệp vụ phải bao phủ toàn bộ attempts + backoff. EventListener giúp chẩn đoán pha tắc nghẽn nhưng không tự thiết kế retry policy.

## 13. Các sai lầm thường gặp

**“Có `callStart` là đã gửi HTTP request.”** Không. Call có thể thất bại trước khi phát request headers, chẳng hạn DNS/TCP/TLS lỗi.

**“Call không có DNS event nghĩa là DNS mất 0 ms.”** Không. Connection có thể đã được tái sử dụng; phải phân biệt pha không diễn ra với một phép đo 0.

**“`responseHeadersEnd` nghĩa là đã đọc hết body.”** Không. Response body có thể còn đang streaming hoặc chưa được ứng dụng đọc.

**“HTTP 503 luôn gọi `callFailed`.”** Không. 503 là HTTP response; nếu đọc/đóng body bình thường, Call có thể kết thúc với `callEnd`.

**“Một `EventListener` mutable dùng chung cho mọi Call sẽ đơn giản hơn.”** Không. Các Call chạy song song làm timestamps và trạng thái trộn lẫn; dùng `EventListener.Factory` mỗi Call một listener.

**“MockWebServer chỉ mock một hàm, không kiểm tra HTTP thật.”** Sai. Nó chạy server loopback và có thể đọc raw request nhận qua socket.

**“`server.getRequestCount() == 1` chứng minh chưa từng có retry trong hệ thống.”** Chỉ chứng minh một request đến **test server đó** trong kịch bản cụ thể; retry ở các chặng khác hoặc request bị lỗi trước khi tới server không được tính.

**“MockWebServer trả 200 là đủ để kiểm thử client.”** Không. Cần assert method, path, headers, raw body, status, xử lý lỗi, tiêu thụ response và số request thực.

**“Ngủ một khoảng rồi assert thứ tự request song song.”** Dễ flaky. Hãy dùng dispatcher theo path hoặc cơ chế đồng bộ rõ ràng.

**“Bật logging toàn bộ header/body giúp observability tốt nhất.”** Có thể lộ dữ liệu nhạy cảm và tăng overhead hoặc làm thay đổi hành vi streaming. Ưu tiên timings, status, route template và correlation ID.

**“Test HTTPS chỉ cần tắt xác minh chứng chỉ.”** Không. Dùng chứng chỉ test và trust store/client configuration phù hợp; tuyệt đối không mang cấu hình bỏ xác minh TLS sang production.

## 14. Ma trận kiểm thử đề xuất

| Kịch bản | MockWebServer cấu hình | Điều phải xác minh |
| --- | --- | --- |
| GET JSON thành công | `200` với JSON body | Method/path/Accept đúng; response đóng; `callEnd` |
| POST JSON UTF-8 | `201`, ghi `RecordedRequest` | `Content-Type`, body bytes và field tiếng Việt nguyên vẹn |
| HTTP lỗi nghiệp vụ | `400`/`404` | Trả response status; không tự coi là lỗi mạng |
| Throttling | `429` + `Retry-After` | Retry policy ứng dụng có giới hạn, không retry storm |
| Lỗi service | `503` | Phân loại HTTP response và lỗi I/O; đếm attempts |
| Slow headers | `setHeadersDelay(...)` | Timeout đúng pha, `callFailed` có thể xảy ra |
| Slow body | `setBodyDelay(...)` / `throttleBody(...)` | Đọc response body cũng có thể timeout |
| Server reset | `SocketPolicy` phù hợp | Không treo; exception và không giả định server chưa xử lý |
| Redirect | `302` + `Location` | Số request/paths, method sau redirect |
| Request body one-shot | POST dùng nguồn chỉ đọc một lần | Không tự retry nguy hiểm; phát hiện lỗi replay |
| Connection reuse | Nhiều request tuần tự | Không đòi DNS/TCP/TLS events cho mọi Call |
| HTTP/2 multiplexing | Test server thực sự hỗ trợ h2 | Nhiều logical calls trên một connection khi điều kiện phù hợp |
| Resource leak | Cố tình không đọc/đóng body trong test riêng | Chẩn đoán pool/`callEnd`; sửa bằng đóng response |
| Cancellation | `Call.cancel()` khi đang chờ | Callback lỗi/kết thúc hợp lý, không treo test suite |

Khi dùng các chính sách mô phỏng lỗi nâng cao, chú ý rằng một số `SocketPolicy` có thể đóng kết nối **trước khi server ghi nhận request**; test không được giả định sẽ luôn lấy được `RecordedRequest` cho tình huống đó.

## 15. Bài tập tổng hợp

Bạn đang triển khai OkHttp client cho dịch vụ đối tác đơn hàng. Hãy thực hành:

1. Tạo một `OkHttpClient` dùng chung, đặt `callTimeout`, `connectTimeout`, `readTimeout` hợp lý, cấu hình `EventListener.Factory` cung cấp listener riêng từng Call.
2. Ghi các mốc `callStart`, `connectionAcquired`, `requestHeadersEnd`, `responseHeadersEnd`, `callEnd`/`callFailed` vào một bản ghi tóm tắt có correlation ID. Với DNS/connect/TLS, chỉ ghi timing khi cặp callback có thật.
3. Dùng `MockWebServer` tạo `POST /orders` trả `201`; kiểm tra JSON UTF-8, method, path và `X-Correlation-Id` bằng `RecordedRequest`.
4. Tạo case `503`, `429`, delay headers, delay body và ngắt kết nối. Phân biệt **HTTP status lỗi** và **IOException**, đồng thời xác nhận response luôn được đóng.
5. Tạo một GET redirect 302. Xác nhận `getRequestCount() == 2` và hai path tương ứng, dù client logic chỉ tạo một `Call`.
6. Tạo hai GET song song. Thay enqueue FIFO bằng dispatcher theo path, tránh test flaky vì timing.
7. Giả lập mất response sau POST có side effect và giải thích vì sao không thể tự retry chỉ vì `callFailed`. Thiết kế idempotency key và deadline nghiệp vụ theo hợp đồng đối tác.
8. Đối chiếu metric theo `EventListener` với logs từ `MockWebServer`; ghi rõ **metric nào là quan sát tại client** và **điều gì được xác nhận đã đến server**.

**Câu hỏi tự kiểm tra**

**1.** Tại sao nên dùng `EventListener.Factory` thay vì một listener mutable dùng chung?  
**Đáp án:** Mỗi Call cần trạng thái timing riêng; các Call song song có thể xen kẽ events và làm sai số đo nếu chia sẻ biến.

**2.** Một GET sử dụng lại connection có bắt buộc có `dnsStart` và `connectStart` không?  
**Đáp án:** Không. Các pha này có thể không cần thực hiện lại khi connection còn phù hợp.

**3.** Vì sao response `503` chưa chắc kích hoạt `callFailed`?  
**Đáp án:** Đây là một HTTP response bình thường về mặt giao thức; `callFailed` phản ánh lỗi thực thi Call, không trực tiếp phân loại status.

**4.** `MockWebServer.takeRequest(...)` chứng minh điều gì?  
**Đáp án:** Chứng minh một HTTP request đã đến test server và cung cấp method, path, headers, body mà server ghi nhận.

**5.** Tại sao cần đọc hoặc đóng `Response` trước khi đánh giá thời gian kết thúc Call?  
**Đáp án:** `execute()` có thể trả khi headers tới, body chưa xong; lifecycle cuối có thể phụ thuộc việc consume/close body.

**6.** Nếu một Call theo 302 rồi nhận 200, `callStart` và số request server nhận là bao nhiêu?  
**Đáp án:** Thông thường một `callStart` cho Call logic, nhưng server có thể nhận hai HTTP requests; cần kiểm tra request count trong test.

> **Ghi nhớ:** `EventListener` cho thấy **các pha thực sự diễn ra phía client**; `MockWebServer` xác nhận **request thực sự đến một HTTP server kiểm thử** và cho phép mô phỏng response/lỗi. Kết hợp cả hai, cùng timeout, lifecycle đóng body và policy bảo mật, giúp HTTP client có thể quan sát, kiểm chứng và vận hành tin cậy.
