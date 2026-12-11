# Đóng body và giải phóng kết nối trên cả nhánh thành công lẫn nhánh lỗi

Một HTTP client có connection pool không tự động bảo đảm kết nối được **trả về pool** sau khi ứng dụng đã nhận mã trạng thái. Nếu một `ResponseBody` còn đang giữ luồng dữ liệu mà không được đọc hết, đóng hoặc hủy đúng cách, connection/HTTP stream có thể tiếp tục bị chiếm. Lỗi thường không rõ ràng ở lưu lượng nhỏ: mọi unit test 200 đều qua, nhưng khi dịch vụ đích trả 503 liên tục, số kết nối đang sử dụng tăng, request xếp hàng chờ pool và hệ thống bắt đầu timeout dây chuyền.

Trong chương **Kết nối và pool** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, bài này tập trung vào một cam kết kỹ thuật: **đối với mỗi HTTP response đã được trao cho ứng dụng, phải có đường đi kết thúc body rõ ràng ở cả nhánh thành công, nhánh HTTP lỗi, lỗi parse, return sớm và cancellation**. Từ đó kết nối mới có thể được tái sử dụng hoặc đóng đúng lúc. Chủ đề gắn trực tiếp với thiết kế URI/header/method/response, xác thực, timeout, retry, quan sát và kiểm thử các lỗi mạng bất thường bằng JDK HttpClient, Apache HttpClient 5, OkHttp và Spring RestClient/WebClient.

> **Quy tắc nhớ:** *Nhận được response* không đồng nghĩa *đã tiêu thụ response body*. **Giải phóng tài nguyên** và **tái sử dụng chính connection đó** là hai kết quả khác nhau.

Ví dụ viết bằng Java 17+ với các API phổ biến của thư viện tương ứng; cần đối chiếu phiên bản dependency đang triển khai. Mọi domain `.example` chỉ phục vụ bài học.

## 1. Tình huống: lỗi 503 khiến connection pool cạn kiệt

Ứng dụng Orders gọi dịch vụ Inventory:

~~~http
GET /api/stocks?sku=SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
~~~

Vào giờ cao điểm, server thường xuyên phản hồi:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Content-Length: 83

{"error":"OVERLOADED","message":"Inventory service is temporarily unavailable"}
~~~

Lập trình viên xử lý trạng thái theo mẫu sau:

~~~java
// ANTI-PATTERN, ví dụ khái niệm:
Response response = httpClient.execute(request);
if (response.code() >= 400) {
    throw new InventoryUnavailableException("HTTP " + response.code());
}
return parse(response.body());
~~~

Ở nhánh 503, code **ném exception trước khi đọc/đóng body**. Nếu đó là response streaming do socket hoặc pool quản lý, tài nguyên có thể không được hoàn trả; request mới chờ mãi dù server chỉ gửi một error body nhỏ. Nhánh 200 cũng không an toàn nếu `parse(...)` ném exception và không có `finally`.

Các triệu chứng vận hành:

- Chỉ số `leased`/`active` connection tăng nhưng throughput thành công lại giảm.
- Nhiều threads chờ `connectionRequestTimeout` hoặc reactive requests chờ `pendingAcquireTimeout`.
- 4xx/5xx tăng làm xác suất quên đóng body tăng; lỗi trở nên nặng hơn khi upstream vốn đã gặp sự cố.
- Sau vài phút xảy ra pool saturation, 502/503/timeout ở **ứng dụng gọi** dù DNS/TCP vẫn bình thường.
- Sau khi restart ứng dụng, triệu chứng tạm hết vì connection pool mới được tạo, không phải vì logic đã được sửa.

## 2. Vòng đời một connection từ pool

HTTP/1.1 thường cho phép keep-alive để gửi nhiều HTTP requests tuần tự trên một TCP connection. Pool giữ những connection còn hợp lệ nhằm giảm chi phí TCP/TLS handshake. Dòng đời đơn giản:

~~~mermaid
flowchart TD
    A["Ứng dụng gọi HTTP client"] --> B["Pool cấp connection / tạo connection mới"]
    B --> C["Gửi request, nhận response headers"]
    C --> D["Ứng dụng sở hữu response body"]
    D --> E{"Xử lý body kết thúc hợp lệ?"}
    E -->|"Đọc hết + điều kiện keep-alive phù hợp"| F["Connection có thể quay về pool"]
    E -->|"Close sớm / lỗi mạng / protocol không an toàn"| G["Đóng connection hoặc hủy stream"]
    E -->|"Bỏ quên body"| H["Connection / stream còn bị giữ"]
    F --> I["Lời gọi tiếp theo có thể reuse"]
    G --> J["Lời gọi sau tạo/cấp connection khác"]
    H --> K["Pool thiếu chỗ, pending/timeout"]
~~~

**Chú ý:** sơ đồ chỉ là mô hình tư duy cho một logical exchange. Với HTTP/2, nhiều request/response streams có thể cùng chạy trên một connection, nên việc giải phóng một response stream **không tương đương** việc đóng toàn bộ TCP connection.

### 2.1. Ba trạng thái dễ nhầm

| Từ khóa | Ý nghĩa đúng | Có đồng nghĩa nhau không? |
| --- | --- | --- |
| **Đọc hết body (EOF)** | Consumer đã nhận tất cả bytes theo protocol hoặc body không có nội dung | Thường tăng khả năng reuse, nhưng không bảo đảm socket còn tốt |
| **Đóng body/response** | Kết thúc quyền sở hữu resource; bỏ phần dữ liệu chưa dùng nếu cần | Bắt buộc dù không đọc; có thể làm connection bị loại bỏ |
| **Connection tái sử dụng** | Một HTTP request khác có thể sử dụng kết nối đã sống qua exchange trước | Phụ thuộc protocol, server, transport, trạng thái socket và chính sách pool |

Nếu body còn dữ liệu nhưng ứng dụng chỉ gọi `close()`, client có thể thử drain lượng còn lại hữu hạn, gửi lệnh hủy HTTP/2 stream hoặc đóng hẳn HTTP/1.1 socket. Lựa chọn là **chi tiết implementation**, không thể khẳng định “close sẽ luôn trả socket sống về pool”.

### 2.2. Đường phân chia giữa body và connection

Một pool connection chỉ được tái sử dụng khi transport tin rằng phản hồi trước đã được xử lý đến ranh giới chính xác, không còn bytes làm lẫn vào response tiếp theo. Với HTTP/1.1, nếu ứng dụng bỏ đọc nửa body rồi tiếp tục trên socket cũ, bytes còn lại có thể bị hiểu nhầm thành response của request sau — điều transport không được phép làm.

Vì thế:

- Khi body nhỏ và đáng tin, **đọc đầy đủ** có thể giúp giữ keep-alive.
- Khi không cần body, hoặc body quá lớn/không tin cậy, **đóng ngay** là đúng; chấp nhận mất một connection nếu cần.
- Khi đã bị protocol/socket error hoặc server thông báo `Connection: close`, không kỳ vọng reuse.
- Với HTTP/2, cancel một stream có thể giữ connection cho các streams khác nếu transport và protocol vẫn lành mạnh.

## 3. Cơ chế “đọc hết hay đóng” theo loại body

Không phải mọi API HTTP client đều trao cùng một loại body cho caller.

| Cách nhận response | Body ở phía ứng dụng | Trách nhiệm |
| --- | --- | --- |
| JDK `BodyHandlers.ofString()` | `String` đã được gom đủ trước khi `send` hoàn tất | Body được handler nội bộ tiêu thụ; không có stream trả ra để caller đóng |
| JDK `BodyHandlers.ofInputStream()` | `InputStream` có thể còn dữ liệu mạng | Caller **phải** đọc EOF hoặc đóng |
| JDK `BodyHandlers.ofLines()` | `Stream<String>` gắn với response | Caller phải tiêu thụ/đóng stream đúng cách |
| Apache HC5 response-handler `execute(...)` | DTO/giá trị trả từ handler | Client chịu trách nhiệm tiêu thụ entity và release theo hợp đồng handler |
| Apache HC5 manual response | `ClassicHttpResponse`/`HttpEntity` | Caller giữ scope đóng response/entity thích hợp |
| OkHttp `Call.execute()` | `Response`/`ResponseBody` | Caller đóng `Response` dù status nào |
| OkHttp `Callback.onResponse()` | `Response` được bàn giao vào callback | Callback hoặc consumer được chuyển ownership phải đóng |
| Spring `RestClient.retrieve().body(Dto.class)` | DTO đã được giải mã | Spring quản lý response; caller không nhận stream để đóng thủ công |
| Spring `RestClient.exchange(callback)` | `ClientHttpResponse` trong callback | Mặc định response đóng sau callback; không trả stream chưa tiêu thụ ra khỏi scope |
| Spring `WebClient.retrieve().bodyToMono(...)` | Reactive Publisher | Framework quản lý response trong chain; giữ subscription/cancellation đúng contract |
| Spring `WebClient.exchangeToMono(...)` | `ClientResponse` trong callback | Body không tiêu thụ được kiểm tra/release khi Publisher callback hoàn tất |
| Raw `DataBuffer`/custom stream | Dữ liệu thấp tầng do code sở hữu | Áp dụng ownership và release của API tương ứng, kể cả cancel/discard |

Đặc điểm chung là **ai nhận một resource còn mở thì người đó phải bảo đảm hoàn tất/đóng hoặc chuyển quyền sở hữu hợp lệ**. Đừng tự đóng những đối tượng framework đang quản lý rồi vẫn cố sử dụng chúng ở nơi khác.

## 4. Đóng trên mọi nhánh: bản đồ quyền sở hữu

Một lần gọi có ít nhất sáu đường kết thúc:

~~~mermaid
flowchart TD
    A["execute / onResponse trả response"] --> B{"Kết quả xử lý?"}
    B --> C["2xx và decode thành công"]
    B --> D["4xx/5xx: throw/return sớm"]
    B --> E["Body không hợp schema / lỗi parse"]
    B --> F["Response body quá lớn"]
    B --> G["Network reset trong khi đang đọc"]
    B --> H["Caller cancel/timeout sau khi nhận headers"]
    C --> Z["finally / try-with-resources / release đúng scope"]
    D --> Z
    E --> Z
    F --> Z
    G --> Z
    H --> Z
    Z --> Y["Pool reuse nếu an toàn; ngược lại đóng/hủy"]
~~~

| Đường đi | Có response trong tay? | Cần làm gì? |
| --- | --- | --- |
| Success 200/201 | Có | Đọc/parse đến hết, đóng theo API |
| 204 hoặc response rỗng | Có thể có body rỗng/không có body | Vẫn hoàn tất/đóng response theo API |
| HTTP 400/401/404/409/429/503 | Có | Đọc error body có giới hạn khi cần; **luôn đóng** |
| Parser ném exception | Có | `finally`/try đóng response hoặc stream |
| Download vượt giới hạn | Có | Hủy/đóng ngay; không drain vô hạn để giữ socket |
| Mất mạng giữa body | Có thể đã có response | Đóng scope còn sở hữu, loại bỏ file tạm |
| Connect/DNS/TLS thất bại trước response | Không | Không có response để đóng; transport quản lý tài nguyên nội bộ |
| Async callback bị từ chối handoff | Có nếu callback đã nhận | Bên chuyển giao phải đóng ngay |

Mẫu logic an toàn cho imperative HTTP client là:

~~~java
// Pseudocode khái niệm, không phụ thuộc thư viện cụ thể.
Response response = null;
try {
    response = execute(request);
    checkStatus(response);       // Có thể throw HTTP error.
    return parseBody(response);  // Có thể throw decode error.
} finally {
    if (response != null) {
        response.close();        // Dù 2xx, 4xx, 5xx hay parser lỗi.
    }
}
~~~

Trong code thật, ưu tiên **try-with-resources** khi response/stream implement `AutoCloseable`. Tránh ném exception từ `close()` làm mất thông tin lỗi chính; Java try-with-resources giữ lỗi khi đóng như suppressed exception.

## 5. JDK HttpClient: sự khác biệt giữa ofString và ofInputStream

Trong `java.net.http.HttpClient`, `HttpResponse.BodyHandler<T>` quyết định khi nào caller nhận kết quả và ai sở hữu body.

### 5.1. ofString: body đã được tiêu thụ trước khi trả kết quả

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example/api/stocks?sku=SKU-42"))
        .timeout(Duration.ofSeconds(5))
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IOException("Inventory HTTP " + response.statusCode());
}

String json = response.body(); // Không còn stream mạng để caller đóng.
~~~

`ofString()` tiêu thụ body qua subscriber nội bộ trước khi `send()` trả về. Không cần `response.close()` (và `HttpResponse<T>` không phải `AutoCloseable`). **Nhưng** cách này giữ toàn bộ body trong bộ nhớ, kể cả một HTTP 503 trả lỗi dài bất thường. Với API không giới hạn kích thước, nên chọn chiến lược streaming có giới hạn.

### 5.2. ofInputStream: caller nhận một stream còn mở

~~~java
import java.io.InputStream;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

// Status/headers đã có; body có thể vẫn đang đi qua mạng.
try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        throw new IOException("Inventory HTTP " + response.statusCode());
    }

    byte[] limited = body.readNBytes(64 * 1024 + 1);
    if (limited.length > 64 * 1024) {
        throw new IOException("Inventory response exceeds 64 KiB");
    }
    String json = new String(limited, StandardCharsets.UTF_8);
    // Parse JSON/validate trong phạm vi try này.
}
~~~

Nếu `statusCode() != 200`, exception vẫn khiến `InputStream.close()` được gọi. Trong trường hợp đã đọc một phần rồi vượt giới hạn, try cũng đóng stream. **Theo JDK API**, caller phải đọc hết đến EOF hoặc `close()` để giải phóng các resource của exchange; đóng trước EOF **có thể khiến HTTP connection bị đóng thay vì tái sử dụng**. Điều đó chấp nhận được vì ưu tiên không leak và không đọc thêm dữ liệu không tin cậy.

### 5.3. ofLines và luồng xuất dữ liệu

~~~java
HttpResponse<java.util.stream.Stream<String>> response =
        client.send(request, HttpResponse.BodyHandlers.ofLines());

try (java.util.stream.Stream<String> lines = response.body()) {
    lines.limit(100).forEach(System.out::println);
}
~~~

`Stream.limit(100)` có thể dừng đọc trước EOF. Vì thế việc đóng stream là cần thiết; socket có được tái sử dụng hay không tùy transport. Cẩn trọng không đưa `Stream<String>` ra ngoài `try` rồi mới dùng: nó sẽ trở thành tài nguyên đã đóng.

### 5.4. sendAsync và custom BodySubscriber

`sendAsync(..., BodyHandlers.ofString())` hoàn tất `CompletableFuture<HttpResponse<String>>` khi subscriber đã nhận body; tài nguyên đọc body do handler nội bộ quản lý. Với `BodyHandlers.ofInputStream()`, future có thể hoàn tất sau headers và chuyển một `InputStream` còn mở cho caller:

~~~java
client.sendAsync(request, HttpResponse.BodyHandlers.ofInputStream())
        .thenApply(response -> {
            try (InputStream body = response.body()) {
                // Read and parse in this callback, always closing body.
                return body.readNBytes(64 * 1024);
            } catch (IOException ex) {
                throw new java.util.concurrent.CompletionException(ex);
            }
        });
~~~

Đây là ví dụ về **ownership**, không phải khuyến nghị đọc network stream blocking trong một `thenApply` tùy ý. `CompletableFuture` callback có thể chạy trên thread thuộc HTTP client/executor; nếu parse hoặc đọc chậm, cần đặt công việc vào executor được giới hạn và xử lý cancellation, rejected task và cleanup đúng cách. Nếu future bị cancel sau khi response đã cấp stream, cancellation cũng không thay thế nghĩa vụ dọn stream mà code đã nhận.

Với custom `BodySubscriber`/`Flow.Publisher`, subscription phải yêu cầu dữ liệu đến `onComplete`/`onError` hoặc **cancel** để hoàn tất resource lifecycle. Không tạo `Publisher` rồi quên subscribe/cancel.

## 6. Apache HttpClient 5 Classic: ưu tiên response handler

Với Apache HttpClient 5 Classic, cách thuận tiện nhất để tránh bỏ quên entity là overload `CloseableHttpClient.execute(request, responseHandler)`. Hợp đồng của API này yêu cầu HTTP client **tiêu thụ entity và giải phóng connection** sau khi handler hoàn tất, kể cả khi handler phát sinh lỗi. Tài liệu Apache khuyến nghị response handler cho đường gọi thông thường.

### 6.1. Ví dụ response handler

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.core5.http.HttpEntity;

// Tạo client/connection manager một lần trong ứng dụng.
CloseableHttpClient apacheClient = HttpClients.createDefault();
HttpGet request = new HttpGet(
        "https://inventory.example/api/stocks?sku=SKU-42");

String json = apacheClient.execute(request, response -> {
    int status = response.getCode();
    if (status != 200) {
        // Handler API vẫn có trách nhiệm cleanup entity/connection.
        throw new IOException("Inventory HTTP " + status);
    }

    HttpEntity entity = response.getEntity();
    if (entity == null) {
        throw new IOException("Missing response entity");
    }

    // API ví dụ chỉ chấp nhận JSON <= 64 KiB.
    try (InputStream input = entity.getContent()) {
        byte[] data = input.readNBytes(64 * 1024 + 1);
        if (data.length > 64 * 1024) {
            throw new IOException("Inventory body too large");
        }
        return new String(data, StandardCharsets.UTF_8);
    }
});
~~~

Trong ứng dụng thật, không đóng `apacheClient` sau mỗi request: chia sẻ nó theo vòng đời gateway, sau đó đóng khi application shutdown. Nếu có response body rất lớn hoặc độc hại, một response handler có thể tìm cách **consume entity còn lại** để salvage connection khi handler ném exception. Khi quyết định **không** đọc một body không tin cậy, cần cân nhắc đường manual response/đóng sớm để tránh phải drain vô hạn chỉ để reuse socket, tùy implementation/version. Đặt network timeout và giới hạn body tại tầng thích hợp.

### 6.2. Manual response: caller tự sở hữu tài nguyên

Khi phải xử lý response theo stream đặc biệt, `executeOpen(...)` cung cấp response cần được đóng:

~~~java
import java.io.InputStream;
import org.apache.hc.core5.http.ClassicHttpResponse;

HttpGet request = new HttpGet(
        "https://inventory.example/api/reports/daily");

try (ClassicHttpResponse response =
         apacheClient.executeOpen(null, request, null)) {

    if (response.getCode() != 200) {
        throw new IOException("Report HTTP " + response.getCode());
    }
    if (response.getEntity() == null) {
        throw new IOException("Missing report entity");
    }

    try (InputStream input = response.getEntity().getContent()) {
        // Copy vào file tạm theo chunks và giới hạn bytes.
        copyBounded(input, temporaryOutput);
    }
}
~~~

`copyBounded(...)` và `temporaryOutput` là hàm/đối tượng minh họa do ứng dụng định nghĩa. Điểm chính là **nhánh HTTP lỗi cũng đóng response** nhờ try-with-resources. Nếu body chỉ được đọc một phần rồi đóng, pool có thể loại bỏ connection đó; không có lý do giữ stream mở chỉ để tối ưu reuse.

**Không đưa `InputStream` ra ngoài scope response**:

~~~java
// ANTI-PATTERN: response đóng trước khi caller đọc stream.
InputStream openReport() throws IOException {
    try (ClassicHttpResponse response =
             apacheClient.executeOpen(null, request, null)) {
        return response.getEntity().getContent();
    }
}
~~~

Hãy trả DTO/bytes đã xử lý, hoặc chủ động chuyển **cả resource owner** (response) sang consumer với API ownership được ghi rõ. Nếu trả raw stream, cần thiết kế wrapper `Closeable` quản lý response và xác định consumer luôn đóng.

## 7. OkHttp: Response.close() trong execute và enqueue

OkHttp quản lý pool/dispatcher ở `OkHttpClient`. Mỗi `Call` được thực thi một lần; `ResponseBody` từ network là nguồn một lần và có thể giữ socket hoặc file cache. **Caller phải đóng response khi đã nhận nó**, dù HTTP status 2xx hay 4xx/5xx.

### 7.1. execute đồng bộ

~~~java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.ResponseBody;

public String getStock(OkHttpClient client, Request request)
        throws IOException {
    try (Response response = client.newCall(request).execute()) {
        if (!response.isSuccessful()) {
            // Không parse body lỗi, nhưng response vẫn được đóng.
            throw new IOException("Inventory HTTP " + response.code());
        }

        ResponseBody body = response.body();
        if (body == null) {
            throw new IOException("Inventory body missing");
        }
        return body.string(); // Chỉ cho response JSON nhỏ/đã giới hạn.
    }
}
~~~

`body.string()` tiêu thụ toàn body vào memory và đóng source khi thực hiện thành công; `try (Response ...)` vẫn quan trọng khi status lỗi, response không có body, parser throw hoặc return sớm. Với body lớn, chọn `body.byteStream()`/`body.source()` và xử lý theo từng chunk trong cùng scope.

### 7.2. enqueue bất đồng bộ

~~~java
import okhttp3.Call;
import okhttp3.Callback;

client.newCall(request).enqueue(new Callback() {
    @Override
    public void onFailure(Call call, IOException error) {
        // Không có Response đã được bàn giao trong nhánh này.
        notifyFailure(error);
    }

    @Override
    public void onResponse(Call call, Response response) {
        // HTTP 503 vẫn đi vào onResponse, không tự coi là onFailure.
        try (Response owned = response) {
            if (!response.isSuccessful()) {
                notifyHttpError(response.code());
                return;
            }
            ResponseBody body = response.body();
            if (body == null) {
                notifyFailure(new IOException("Missing body"));
                return;
            }
            notifySuccess(body.string());
        } catch (IOException error) {
            notifyFailure(error);
        }
    }
});
~~~

`notifyFailure`, `notifyHttpError` và `notifySuccess` tượng trưng cho callback của ứng dụng; phải tự triển khai và bảo đảm chúng không tự ghi token/body nhạy cảm hay ném lỗi khiến mất cleanup. Vì response nằm trong try-with-resources, nó vẫn được đóng nếu callback ứng dụng ném runtime exception khi đang trong scope.

### 7.3. Async handoff phải chuyển ownership, không chỉ chuyển InputStream

Một lỗi rất thường gặp là:

~~~java
// SAI: worker nhận stream sau khi callback đóng response.
try (Response response = getResponseSomehow()) {
    InputStream body = response.body().byteStream();
    executor.execute(() -> saveToDisk(body));
}
~~~

Sửa bằng cách **chuyển ownership của toàn response** cho worker. Nếu executor từ chối nhận task, callback vẫn phải đóng:

~~~java
// Minh họa phần onResponse(...) khi worker được phép sở hữu response.
try {
    executor.execute(() -> {
        try (Response owned = response) {
            ResponseBody body = owned.body();
            if (body == null) {
                throw new IOException("Missing body");
            }
            saveToDisk(body.byteStream());
        } catch (IOException error) {
            notifyFailure(error);
        }
    });
} catch (java.util.concurrent.RejectedExecutionException rejected) {
    response.close(); // Chưa có worker nào nhận ownership.
    notifyFailure(new IOException("No worker capacity", rejected));
}
~~~

Các biến `executor`, `response`, `saveToDisk` trong ví dụ này phải được khai báo ở phần callback/ứng dụng thích hợp. Code thật cũng cần xử lý unchecked exceptions ở worker theo chính sách. Không truyền một `ResponseBody` cho nhiều consumers đọc cùng lúc; chuyển ownership **một lần**.

### 7.4. Connection reuse khác với việc đóng

Với OkHttp, việc gọi `response.close()` trên body chưa đọc hết **không bảo đảm** socket được tái sử dụng ngay. OkHttp có thể cố đọc nốt trong một giới hạn nhỏ hoặc đóng socket theo trạng thái HTTP/1.1, trong khi HTTP/2 có thể hủy một stream. Ứng dụng không cần — và không nên — cố can thiệp vào pool bằng cách tự giữ response mở.

## 8. Spring RestClient và RestTemplate: trường hợp framework đã đóng

Spring cung cấp `RestClient` (fluent, đồng bộ) và `RestTemplate` (template, đồng bộ). Với các API giải mã DTO thông thường, Spring quản lý vòng đời response trong một lần gọi; ứng dụng nhận **DTO/`ResponseEntity<T>`**, không nhận raw socket stream.

### 8.1. retrieve() và trường hợp HTTP lỗi

~~~java
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example")
        .build();

StockDto stock = client.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(StockDto.class);
~~~

Với `retrieve()` mặc định, 4xx/5xx được xử lý qua status handler/error exception; Spring quản lý response/body. **Không cần tự tìm và gọi `close()` trên DTO**. Nếu chỉ cần status và headers mà không cần body, dùng API đúng mục đích như `retrieve().toBodilessEntity()` thay vì cố giữ raw body.

Không nên thiết kế custom `onStatus` đọc body từ `ClientHttpResponse` rồi đưa stream ra ngoài. Nếu cần error payload, giới hạn kích thước và decode trong scope do framework quản lý. Đừng biến mọi 503 thành một DTO “không có hàng” để che giấu lỗi upstream.

### 8.2. RestClient.exchange() đóng response sau callback

~~~java
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.springframework.http.HttpStatus;

String result = client.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .exchange((request, response) -> {
            if (response.getStatusCode() != HttpStatus.OK) {
                throw new IOException(
                        "Inventory HTTP " + response.getStatusCode().value());
            }
            try (InputStream input = response.getBody()) {
                byte[] limited = input.readNBytes(64 * 1024 + 1);
                if (limited.length > 64 * 1024) {
                    throw new IOException("Body too large");
                }
                return new String(limited, StandardCharsets.UTF_8);
            }
        });
~~~

Trong Spring Framework 6.1/6.2, overload `exchange(exchangeFunction)` đóng response sau khi callback chạy (theo Javadoc). Các phiên bản có overload `exchange(exchangeFunction, boolean close)`: khi `close = false`, **caller tự chịu trách nhiệm đóng response** — chỉ dùng nếu thiết kế ownership thực sự đòi hỏi. Để code dễ kiểm chứng, ưu tiên overload mặc định đóng response và **hoàn tất việc đọc trong callback**. Nếu callback return `InputStream` chưa tiêu thụ, stream có thể đã đóng khi caller cố đọc.

### 8.3. RestTemplate.execute() có ResponseExtractor

`RestTemplate.execute(..., ResponseExtractor<T>)` cũng quản lý response theo phạm vi method. `ResponseExtractor` không cần tự đóng response gốc nhưng phải **không trả ra một stream gắn với response đã đóng**:

~~~java
import org.springframework.http.HttpMethod;
import org.springframework.web.client.RestTemplate;

RestTemplate template = new RestTemplate();
byte[] reportHeader = template.execute(
        "https://inventory.example/api/reports/daily",
        HttpMethod.GET,
        null,
        response -> {
            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IOException("Report HTTP error");
            }
            // Sao chép dữ liệu cần dùng trong callback.
            return response.getBody().readNBytes(4096);
        });
~~~

Nếu dùng `getForObject`/`getForEntity` để lấy DTO, trách nhiệm cleanup nằm trong Spring HTTP execution/converter. Với `ResponseExtractor` custom, caller phải tránh tiếp tục đọc raw `response.getBody()` sau khi `execute` đã trả về.

### 8.4. Spring không thay thế pool của HTTP engine

`RestClient` và `RestTemplate` sử dụng `ClientHttpRequestFactory`; JDK, Apache HC5 hay một transport khác bên dưới sẽ quyết định reuse/đóng socket. Nếu ứng dụng dùng singleton client với pool, vẫn phải cấu hình lease timeout, connect/read timeout và quản lý client/connection manager khi shutdown. Framework **đóng response đúng scope** không có nghĩa nó tự tạo đủ quota, deadline hoặc backpressure.

## 9. Spring WebClient: release body theo reactive lifecycle

`WebClient` không chặn theo mặc định khi kết hợp với Reactor Netty. Resource nằm trong Publisher/subscription và `ClientResponse`/data buffers. Hạn chế của các callback reactive khác với `try (Response ...)` nhưng nguyên tắc vẫn như nhau: **mọi response được nhận phải có đường hoàn tất, giải phóng hoặc hủy**.

### 9.1. retrieve() tiêu thụ body thành DTO

~~~java
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example")
        .build();

Mono<StockDto> stock = client.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class);
~~~

Tầng WebClient/codec quản lý resource trong reactive pipeline khi được subscribe và dữ liệu được tiêu thụ/giải mã đúng. Với status 4xx/5xx, `retrieve()` mặc định tạo error signal thay vì trả DTO thành công; response body lỗi được xử lý theo error path của framework. Không tự `subscribe()` rồi bỏ Publisher trong controller; hãy trả `Mono`/`Flux` cho framework hoặc quản lý subscription ở một owner rõ ràng.

### 9.2. Chỉ cần status, không giữ response body

~~~java
Mono<org.springframework.http.ResponseEntity<Void>> acknowledged =
        client.post()
                .uri("/api/notifications")
                .bodyValue(notification)
                .retrieve()
                .toBodilessEntity();
~~~

`notification` là DTO được tạo trong ứng dụng; code này gửi POST và chỉ giữ status/headers. Phương thức `toBodilessEntity()` xử lý việc loại bỏ/release body theo WebClient contract, không yêu cầu caller giữ một raw input stream. HTTP 4xx/5xx vẫn đi qua error handling mặc định của `retrieve()`.

### 9.3. exchangeToMono và body không đọc

~~~java
Mono<StockDto> result = client.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(StockDto.class);
            }
            if (response.statusCode().value() == 404) {
                // Không giải mã body 404 nhưng framework vẫn cleanup.
                return Mono.error(
                        new IllegalStateException("Stock not found"));
            }
            return response.createException()
                    .flatMap(Mono::error);
        });
~~~

Theo Spring WebClient reference, sau khi `Mono`/`Flux` được callback trả về hoàn tất, **body chưa được tiêu thụ sẽ được kiểm tra và release** để tránh leak. Vì vậy không được đưa `ClientResponse` ra một nơi khác rồi đọc body **sau** khi Publisher callback đã kết thúc. Nếu cần giữ dữ liệu, decode và chuyển thành DTO/bytes trong phạm vi Publisher trả về.

### 9.4. Raw DataBuffer: caller có thể phải release

Với code xử lý raw `DataBuffer` trên Reactor Netty, đây là dữ liệu thấp tầng có thể chứa reference-counted buffers. Nếu code tự sở hữu buffer và chuyển nó thành bytes, phải release theo API:

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

Flux<byte[]> copied = client.get()
        .uri("/api/reports/stream")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .map(buffer -> {
            try {
                byte[] copy = new byte[buffer.readableByteCount()];
                buffer.read(copy);
                return copy;
            } finally {
                DataBufferUtils.release(buffer);
            }
        });
~~~

Đoạn trên minh họa ownership khi **ứng dụng trực tiếp đọc raw buffer**. Cần thêm chính sách max chunk/total bytes, backpressure và quản lý discarded buffers khi có cancellation hoặc các toán tử bỏ phần tử. Với các toán tử Spring DataBuffer tích hợp (ví dụ ghi file), kiểm tra Javadoc của overload cụ thể để tránh **double release**; không gọi `release()` tùy tiện trên buffer đã được framework/consumer khác quản lý.

**Không gọi `block()` bên trong WebFlux event loop chỉ để “đợi body đóng”.** Reactive pipeline sử dụng completion/cancel/error signals để cleanup. Nếu phải tích hợp một API blocking, cách ly bằng scheduler được giới hạn với `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` hoặc dùng HTTP client phù hợp mô hình thread.

## 10. Feign và Spring Cloud OpenFeign: DTO khác với raw Response

Với `@FeignClient` trả DTO, framework/decoder thông thường xử lý response body và giải phóng response sau khi giải mã hoặc theo error path. Lỗi 4xx/5xx được đưa vào `ErrorDecoder`, không phải một DTO thành công.

~~~java
@FeignClient(
        name = "inventory",
        url = "${integrations.inventory.base-url}")
interface InventoryFeignClient {
    @GetMapping("/api/stocks/{sku}")
    StockDto getStock(@PathVariable("sku") String sku);
}
~~~

Trong ví dụ, `StockDto` là DTO ứng dụng và cần các import/config Spring Cloud OpenFeign phù hợp. Caller không được cố gọi `close()` lên `StockDto`; framework sở hữu response trong quá trình decode. Tuy nhiên, khi trả kiểu **`feign.Response`** thô hoặc custom decoder trả stream, hợp đồng thay đổi: `feign.Response` implement `Closeable`; body raw có thể giữ kết nối.

~~~java
import feign.Response;

// Chỉ minh họa khi method Feign được thiết kế trả raw Response.
try (Response response = rawInventoryFeignClient.downloadReport()) {
    if (response.status() != 200) {
        throw new IOException("Report HTTP " + response.status());
    }
    if (response.body() == null) {
        throw new IOException("Missing report body");
    }
    try (InputStream input = response.body().asInputStream()) {
        copyBounded(input, temporaryOutput);
    }
}
~~~

`rawInventoryFeignClient`, `copyBounded`, `temporaryOutput` là những thành phần giả định đã được triển khai; cách Feign xử lý `Response` trả thẳng hoặc body được buffer có thể phụ thuộc phiên bản. Theo hợp đồng `feign.Response.close()`, thao tác đóng bảo đảm body resource được đóng khi cần. **Không bỏ qua ownership chỉ vì lời gọi xuất phát từ declarative interface**.

### Custom ErrorDecoder

Nếu tự viết `ErrorDecoder` để đọc error body, cần tuân thủ hợp đồng version đang dùng. Feign thường quản lý việc đóng body theo luồng decode/error, nhưng không được giữ `response.body().asInputStream()` hoặc `feign.Response` để đọc **sau** khi method Feign đã kết thúc. Khi cần error detail, đọc hữu hạn và lưu DTO/metadata, không lưu raw body:

~~~java
// SAI về ý tưởng: lưu stream gắn với response cho xử lý về sau.
InputStream leaked = response.body().asInputStream();
errorQueue.add(leaked);

// ĐÚNG về ý tưởng: đọc giới hạn, tạo thông tin lỗi bất biến.
byte[] errorPrefix = response.body().asInputStream().readNBytes(4096);
ErrorInfo info = parseErrorPrefix(errorPrefix);
~~~

Hai đoạn minh họa được dùng trong phạm vi một `ErrorDecoder` có `response`, `errorQueue` và các DTO/hàm ứng dụng tương ứng. Việc wrapper Feign sẽ đóng response sau decoder không làm cho việc đưa raw stream ra ngoài trở nên hợp lệ.

## 11. Đọc body nhỏ, body lớn và error body độc hại

Không phải mọi body nên được tiêu thụ đến EOF trong ứng dụng. Có ba chính sách thông dụng:

| Chính sách | Khi dùng | Rủi ro và cleanup |
| --- | --- | --- |
| Đọc toàn bộ vào `String`/`byte[]` | JSON đã giới hạn dung lượng, schema rõ | Tốn RAM; phải đặt max bytes ở biên/codec khi cần |
| Streaming đến file/parser | Download hoặc feed dữ liệu lớn | Đọc theo chunk, có quota, timeout, cancel và cleanup file |
| Chỉ dùng status/headers | API chỉ cần ACK hoặc phản hồi lỗi không cần detail | Đóng/bỏ body; socket có thể không được reuse |

### 11.1. Không drain vô hạn chỉ để giữ socket

Giả sử server trả 503 với `Transfer-Encoding: chunked` và tiếp tục gửi bytes rất lâu. Nếu ứng dụng cố đọc hết error body chỉ để tái sử dụng connection, nó có thể bị **cạn memory, disk, thời gian và connection slots**. Đặt giới hạn:

- **Bytes tối đa:** chỉ đọc tối đa N bytes cần cho error report; không log quá kích thước.
- **Thời gian:** read timeout và deadline tổng cho toàn exchange.
- **Số response đang đọc:** bulkhead/admission để không nhân tải.
- **Media type/schema:** chỉ parse JSON khi Content-Type/contract hợp lệ.
- **Compression:** dữ liệu sau giải nén có thể lớn hơn Content-Length hoặc payload nén.

Khi vượt giới hạn, hãy **đóng/cancel phần còn lại**. Mất khả năng reuse một connection còn tốt vẫn rẻ hơn việc để cả hệ thống kẹt vào body không tin cậy.

### 11.2. Ví dụ download có giới hạn và file tạm

Ví dụ dùng JDK HttpClient để tải báo cáo vào file tạm và chỉ đưa vào đường dẫn cuối nếu hoàn tất:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

public static void downloadBounded(
        HttpClient client, HttpRequest request, Path destination)
        throws IOException, InterruptedException {

    Path directory = destination.toAbsolutePath().getParent();
    Path temporary = Files.createTempFile(
            directory, "download-", ".part");

    long limit = 100L * 1024L * 1024L; // 100 MiB.
    try {
        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        // Dù HTTP là 503 hoặc JSON/stream lỗi, body vẫn được đóng.
        try (InputStream input = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Download HTTP " + response.statusCode());
            }

            try (OutputStream output =
                     Files.newOutputStream(temporary)) {
                byte[] buffer = new byte[8192];
                long total = 0L;
                int count;
                while ((count = input.read(buffer)) != -1) {
                    total += count;
                    if (total > limit) {
                        throw new IOException("Report larger than 100 MiB");
                    }
                    output.write(buffer, 0, count);
                }
            }
        }

        Files.move(temporary, destination,
                StandardCopyOption.REPLACE_EXISTING);
    } finally {
        Files.deleteIfExists(temporary);
    }
}
~~~

Điều kiện áp dụng: `destination` do ứng dụng kiểm soát, thư mục cha tồn tại và writable; không cho input từ người dùng tự quyết định đường dẫn nhạy cảm. `Files.move` chưa bảo đảm atomic trên mọi filesystem; nếu cần atomic publish, sử dụng `ATOMIC_MOVE` khi môi trường hỗ trợ và xử lý trường hợp không hỗ trợ. Thêm checksum, kiểm tra media type, quota đĩa và deadline phù hợp.

Khi server trả 503 **trước** khi download, body có thể không được đọc hết và connection có thể không reuse. Khi server reset giữa lúc stream đang ghi, try-with-resources đóng stream và `finally` xóa file tải dở. Nếu download thành công, kết quả chỉ được công bố sau khi dữ liệu đã ghi hoàn tất.

### 11.3. Không nhầm Content-Length với giới hạn đáng tin

`Content-Length` mô tả số bytes theo wire representation trong tình huống phù hợp, nhưng có thể thiếu (chunked/HTTP/2), bị sai do server lỗi hoặc không phản ánh dung lượng đã giải nén trong bộ giải mã. Vì thế:

~~~text
Server: Content-Encoding: gzip
Network payload: 2 MiB
Sau giải nén: 200 MiB
Ứng dụng chỉ cho phép: 50 MiB
~~~

Nếu chỉ kiểm `Content-Length <= 50 MiB` mà không kiểm số bytes **đang đọc sau giải nén**, vẫn có thể cạn tài nguyên. Với Spring message converters và codecs, cân nhắc `maxInMemorySize`/decoder limit, nhưng nhận thức rằng streaming file và custom decoder có các giới hạn riêng.

## 12. Timeout, cancellation và lỗi giữa body

Một call có thể vượt qua giai đoạn connect, nhận HTTP 200 headers rồi lỗi sau 40% body. Khi đó **HTTP status 200 không nghĩa dữ liệu thành công**. Phải phân biệt:

| Điểm lỗi | Đã có response/body? | Cleanup cần làm | Outcome nghiệp vụ |
| --- | --- | --- | --- |
| DNS resolution lỗi | Chưa | Transport tự dọn kết nối chưa hoàn thành | Chưa gửi được request tới host đích |
| TCP connect timeout | Chưa nhận response | Transport tự dọn socket attempt | Chưa có phản hồi; không mặc định các proxy không xử lý gì |
| TLS handshake fail | Chưa có HTTP response | Transport đóng socket/TLS resource | Phân loại security/transport |
| HTTP 503 + error body | Có | Tiêu thụ có giới hạn hoặc đóng ngay | Upstream đã trả lỗi HTTP |
| Read timeout giữa body | Có thể có status/partial bytes | Đóng stream/response, xóa file tạm | Response không đầy đủ |
| JSON parse exception | Có response đã đọc ít/nhiều | Đóng owner trong finally | HTTP success chưa đủ để coi nghiệp vụ thành công |
| Caller cancel sau headers | Có body/stream đang mở | Hủy upstream/đóng resource | Kết quả server có thể chưa xác định |
| Callback handoff fail | Có response trong callback | Callback đóng trước khi báo lỗi | Không có consumer sở hữu nữa |
| Application shutdown | Có thể còn calls đang chạy | Dừng nhận việc mới, drain/cancel rồi đóng pool | Đo và log các request chưa hoàn tất |

### 12.1. Cancellation không phải server rollback

Nếu ứng dụng gửi `POST /reservations`, server commit xong nhưng TCP reset khi gửi response, client có thể chỉ nhìn thấy `IOException`. **Đóng body, cancel call hoặc hết timeout không chứng minh server chưa tạo reservation**. Khi retry thao tác có tác dụng phụ:

1. Dùng `Idempotency-Key` nếu upstream hỗ trợ và giữ cùng key cho cùng logical operation.
2. Hoặc tra cứu/đối soát trạng thái theo business ID trước khi gửi lại.
3. Giới hạn attempts, backoff/jitter và deadline; không để retry làm pool bão hòa.
4. Ghi kết quả “chưa xác định” khi không thể xác minh thay vì tự báo chắc chắn thất bại/success.

### 12.2. Socket close và HTTP/2 cancel

Với HTTP/1.1, response body đọc dở thường khiến socket không thể reuse an toàn nếu transport không thể discard nốt đúng ranh giới. Với HTTP/2, transport có thể gửi `RST_STREAM` để hủy response stream đó và giữ TCP/TLS connection dùng chung, nếu session còn lành mạnh. Vì vậy:

- Đóng/cancel là **quyết định đúng**, dù chi phí tái kết nối có thể tăng.
- Không tự quyết định protocol bằng cách kiểm số socket; connection count không đồng nghĩa số request/stream.
- Không thiết kế logic nghiệp vụ dựa vào việc connection chắc chắn reuse sau `close()`.
- Metric “connection closed” sau lỗi lớn có thể là hành vi bảo vệ đúng, không nhất thiết là leak.

## 13. Đóng từng response khác với đóng HTTP client

Hai cấp resource có vòng đời khác nhau:

| Resource | Vòng đời thích hợp | Lỗi khi nhầm |
| --- | --- | --- |
| Response body/stream | Một HTTP exchange; đóng ngay khi không dùng | Leak nếu quên; stream đóng sớm nếu consumer chưa xong |
| `Response` (OkHttp/Apache manual) | Cùng scope của exchange | Nhận 4xx rồi return mà không close |
| `OkHttpClient`, JDK `HttpClient` | Dùng chung theo gateway/ứng dụng | Tạo rồi đóng mỗi call phá pooling |
| Apache `CloseableHttpClient`/connection manager | Dùng chung, ứng dụng đóng khi shutdown | Đóng global pool trong một request |
| Reactor Netty `ConnectionProvider`/event loops | Chia sẻ theo chính sách app/context | Dispose khi request còn hoạt động |
| Token/correlation context | Theo một request/operation | Lưu mutable token trong singleton, lộ chéo user |

**Không “sửa leak” bằng cách đóng HTTP client sau mỗi lần gọi.** Cách đó che giấu việc chưa đóng response đồng thời phá connection reuse và tăng TCP/TLS handshake. Tập trung đóng đúng body tại đúng scope.

### Quy tắc ownership khi chuyển giữa thread

Trong callback hoặc asynchronous executor, xác định rõ:

~~~text
Callback có Response
  |
  +-- Xử lý ngay trong callback -> callback đóng trong finally
  |
  +-- Worker chấp nhận sở hữu toàn Response
  |       -> worker đóng sau khi dùng xong
  |
  +-- Worker từ chối task
          -> callback đóng ngay
~~~

Không dùng `ThreadLocal` hoặc một biến static “current response” để bàn giao resource: dễ bị race condition, leak và dùng nhầm giữa requests. Nếu một xử lý downstream cần stream lâu, nên thiết kế giao diện `Closeable`/reactive ownership cụ thể hoặc lưu tạm thành file được quản lý rồi chỉ truyền `Path` sau khi hoàn tất.

## 14. Theo dõi pool để phát hiện leak và phân biệt quá tải

Không có một metric duy nhất chứng minh body leak. Cần ghép **lifecycle evidence** và **tải**.

| Tín hiệu | Ví dụ từ HTTP engine | Diễn giải |
| --- | --- | --- |
| Active/leased connections | Apache HC5 pool stats, Reactor Netty active connections | Đang được dùng hoặc được cấp cho exchange |
| Available/idle connections | HC5 available, OkHttp idle connection count | Có kết nối còn sống chờ reuse |
| Pending acquire/wait time | HC5 pending, Reactor Netty pending connections | Có request đang chờ lấy kết nối |
| Connection creation/closure | Log/metrics HTTP engine | Kết nối mới nhiều có thể do không reuse, TTL hoặc upstream close |
| In-flight logical operations | Gateway/Resilience metrics | Một nghiệp vụ có thể gồm nhiều attempts |
| Body bytes read / cancelled | Application/transport instrumentation | Body đã hoàn tất, bỏ giữa chừng hay không được đọc |
| HTTP 4xx/5xx rate | Upstream attempts | Lỗi nhiều có kích hoạt đường quên close? |
| Client read/pool timeout | Transport exceptions | Phân biệt chờ pool với chờ response |
| Callback/worker queue | Dispatcher/executor | Ownership chuyển giao có bị từ chối? |

### 14.1. Apache HC5 và OkHttp có những chỉ số nào?

Với `PoolingHttpClientConnectionManager` của Apache HC5:

~~~java
// Biến manager là connection manager được chia sẻ của client.
var stats = manager.getTotalStats();
int leased = stats.getLeased();
int available = stats.getAvailable();
int pending = stats.getPending();
int max = stats.getMax();
~~~

Với OkHttp:

~~~java
int openConnections = client.connectionPool().connectionCount();
int idleConnections = client.connectionPool().idleConnectionCount();
int runningCalls = client.dispatcher().runningCallsCount();
int queuedCalls = client.dispatcher().queuedCallsCount();
~~~

Các đoạn trên minh họa API, giả định `manager` và `client` là các objects đã tạo; phạm vi/ý nghĩa metrics có thể khác nhau giữa synchronous/async transport và phiên bản thư viện. Không assert “idle luôn bằng 1” trong test vì pool có thể đóng socket chủ động, server có thể gửi `Connection: close` và HTTP/2 có multiplex.

Reactor Netty hỗ trợ metrics ở `ConnectionProvider`/HTTP client tùy cấu hình Micrometer; nhãn metric/tên chỉ số thay đổi theo phiên bản. JDK `java.net.http.HttpClient` không công bố pool manager giống Apache HC5, nên dùng JFR, logs HTTP client/server hoặc instrumentation riêng thay vì giả định có một API `getPoolStats()` tương đương.

### 14.2. Vì sao leased cao chưa đủ kết luận leak?

Một response 500 MB đang được người dùng tải chậm **có thể hợp lệ** và giữ một connection/HTTP stream trong một thời gian dài. Nếu `leased` tăng cùng số downloads hợp lệ, đó chưa phải leak. Ngược lại, nếu:

1. Tăng request 503/400 có body nhỏ,
2. `leased` tăng nhưng số thao tác đang chạy/đọc body đã giảm,
3. `pending` tăng liên tục, và
4. Số idle/available không phục hồi sau khi lưu lượng dừng,

thì cần kiểm tra **đường ném exception hoặc return sớm không close response**. Dùng thread dumps, traces và test có thể kiểm soát server để xác nhận.

### 14.3. Little's Law và pool saturation

Ở trạng thái ổn định, số lời gọi đang chạy trung bình xấp xỉ:

\[
L \approx \lambda W
\]

Trong đó `L` là số logical operations in-flight, `λ` là throughput (operations/second) và `W` là thời gian lưu trong hệ thống (seconds).

| Thông lượng | Thời gian trung bình | In-flight trung bình |
| --- | ---: | ---: |
| 200/s | 50 ms | 10 |
| 200/s | 500 ms | 100 |
| 200/s | 2 giây | 400 |

Tăng thời gian **đọc body hoặc giữ response mở** sẽ tăng thời gian chiếm pool, kể cả khi server trả headers rất nhanh. Một pool 20 connections không thể giải quyết 400 requests đồng thời trên HTTP/1.1 nếu mọi response giữ socket lâu. Tuy nhiên HTTP/2 streams/connection và backpressure thay đổi cách tính capacity, nên không lấy số connection làm giới hạn duy nhất.

### 14.4. Chẩn đoán theo thứ tự

Khi thấy `connectionRequestTimeout` hoặc `pendingAcquireTimeout`:

1. Xác định HTTP engine và protocol HTTP/1.1 hay HTTP/2.
2. Kiểm tra max pool/per-route, leased/active/available/pending, tổng request in-flight.
3. Quan sát 4xx/5xx và các nhánh code mới thêm error handling.
4. Xem response body đã được đọc đến EOF/đóng ở những nhánh nào.
5. Kiểm tra custom interceptor, retry, decoder hoặc logger có giữ/đọc body không.
6. Chạy test khi upstream trả 503 liên tục, ngắt giữa body và parser ném lỗi.
7. Chỉ tăng pool sau khi xác định không leak và server đích còn đủ capacity.

## 15. Kiểm thử vòng đời body trên HTTP transport thật

Mock một interface gọi HTTP không chứng minh socket và pool được giải phóng. Cần một HTTP server có thể kiểm soát status, body, delay và reset kết nối. Các công cụ phù hợp gồm OkHttp MockWebServer, WireMock hoặc server thử nghiệm chạy qua network stack thực.

### 15.1. Ví dụ test: lỗi 503 lặp lại nhưng không bỏ quên body

Ví dụ JUnit 5 dùng **MockWebServer 4.x** (`okhttp3.mockwebserver`) và OkHttp client:

~~~java
import java.time.Duration;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ResponseCleanupTest {

    @Test
    void repeated503DoesNotLeaveResponsesUnclosed() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            for (int i = 0; i < 30; i++) {
                server.enqueue(new MockResponse()
                        .setResponseCode(503)
                        .setBody("{\"error\":\"overloaded\"}"));
            }
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("OK"));

            OkHttpClient client = new OkHttpClient.Builder()
                    .callTimeout(Duration.ofSeconds(2))
                    .build();

            Request request = new Request.Builder()
                    .url(server.url("/api/stocks?sku=SKU-42"))
                    .build();

            for (int i = 0; i < 30; i++) {
                try (Response response =
                             client.newCall(request).execute()) {
                    assertEquals(503, response.code());
                    // Có chủ đích không parse error body.
                    // Đóng Response trong try scope.
                }
            }

            try (Response response = client.newCall(request).execute()) {
                assertEquals(200, response.code());
                assertEquals("OK", response.body().string());
            }
            assertEquals(31, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Test xác nhận các response đã được đóng theo scope và một lời gọi sau lỗi vẫn thực thi được. **Không kết luận pool hoàn toàn không leak chỉ dựa vào test tuần tự này**: cần thêm test tải đồng thời, cố tình quên close để có đối chứng, và theo dõi pool/dispatcher/threads trong thời gian đủ dài. Vì đóng body 503 trước EOF có thể khiến OkHttp tạo lại socket, không yêu cầu `connectionCount()` hay số TCP connections luôn bằng 1.

### 15.2. Ma trận kiểm thử quan trọng

| Case | Cách tạo tình huống | Tiêu chí |
| --- | --- | --- |
| GET 200 JSON hợp lệ | Trả body nhỏ đúng schema | Đọc một lần, đóng và trả DTO |
| GET 204 | Trả no-content | Không ép parse JSON; resource hoàn tất |
| GET 400/401/404 | Trả error JSON nhỏ | Dù throw sớm vẫn đóng response |
| GET 429/503 lặp | Trả 100 responses lỗi | Pool không bị chiếm bất thường sau khi ngừng tải |
| Parser ném exception | Trả 200 + JSON sai schema | Finally/try cleanup chạy |
| Error body rất lớn | Trả chunked body vượt quota | Dừng có giới hạn, đóng/cancel, không drain vô hạn |
| Body nén nhưng phình lớn | Trả gzip nén rất nhỏ, giải nén lớn | Max bytes sau giải nén được thực thi |
| Mid-body reset | Server đóng socket khi đã gửi vài chunks | Lỗi I/O, temp file bị xóa, body đóng |
| Slow body | Delay giữa các chunks | Read timeout/deadline hoạt động; resource cleanup |
| Callback early return | onResponse nhận 503, return | Callback vẫn close response |
| Executor handoff bị từ chối | Queue đầy hoặc shutdown | Bên gửi đóng response vì không có owner mới |
| Caller cancel | Cancel download/HTTP client request | Stream/subscription release, không giữ indefinite |
| Connection close từ server | Header `Connection: close` | Client mở socket mới khi cần; không coi đó là leak |
| HTTP/2 stream cancel | Hủy một stream đang tải | Stream được cleanup, các streams khác không bị ảnh hưởng sai |
| Pool 2 connections, 10 callers | Giới hạn pool + delay response | Pending acquire hữu hạn, không queue vô hạn |
| Shutdown dưới tải | Có stream đang mở rồi dừng app | Không tự đóng pool trước khi owner cleanup theo policy |

### 15.3. Test parser error: cố ý throw sau khi nhận response

Tạo hai variants trên cùng server:

~~~java
// Bản A — đúng:
try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("HTTP " + response.code());
    }
    return parseAsStock(response.body().string()); // Có thể throw.
}

// Bản B — sai:
Response response = client.newCall(request).execute();
if (!response.isSuccessful()) {
    throw new IOException("HTTP " + response.code());
}
return parseAsStock(response.body().string());
~~~

Đây là **minh họa đối chứng**, các biến/hàm phải được khai báo trong test thực. Khi parser cố tình ném lỗi, bản A vẫn thực thi `close()`. Bản B có thể rò rỉ response nếu ném sớm, nhưng với success branch `body.string()` tự tiêu thụ body trước parser nên một vài trường hợp test vẫn qua — vì vậy phải test **nhánh status lỗi và lỗi xảy ra trước khi body được đọc**, không chỉ JSON sai sau khi `string()` hoàn tất.

### 15.4. Test concurrent pool saturation

Với Apache HC5, đặt `maxConnTotal=2`, `maxConnPerRoute=2`, `connectionRequestTimeout` ngắn. Cho server giữ hai responses bằng cách gửi headers rồi trì hoãn body, sau đó chạy lời gọi thứ ba:

~~~text
T0: Call A lấy connection 1, giữ body chưa đọc
T0: Call B lấy connection 2, giữ body chưa đọc
T1: Call C chờ pool
T1 + lease timeout: C thất bại nếu A/B không release
T2: Đóng A/B
T3: Call D có thể lấy slot và hoàn thành
~~~

Kiểm tra metrics `leased=2`, `pending>=1` ở thời điểm thích hợp, rồi số leased giảm sau khi A/B đóng và Call D hoàn thành. Đặt latch/barrier trong test để tránh race, không assert giá trị thời gian chính xác từng millisecond. Sau đó biến thể A/B **đọc đến EOF**, so sánh connection reuse và latency; socket có được reuse hay không vẫn chịu ảnh hưởng server/protocol.

## 16. Anti-pattern và sửa đúng

| Anti-pattern | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Chỉ xem status, bỏ body | Body/stream tiếp tục giữ resource | Close response/stream dù không cần body |
| Chỉ đóng khi HTTP 200 | 4xx/5xx làm leak tăng đúng lúc upstream lỗi | `try/finally` bao trùm cả kiểm tra status |
| Lấy InputStream rồi return khỏi try | Stream đã đóng hoặc không còn owner | Decode trong scope hoặc chuyển cả owner |
| ErrorDecoder giữ stream để đọc sau | Framework có thể đã đóng response | Chỉ giữ error DTO/bytes đã giới hạn |
| Callback enqueue nhận 503 rồi return | 503 vẫn trao Response cho onResponse | Try-with-resources trong callback |
| Chuyển stream cho worker nhưng callback đã close | Worker đọc resource hết hạn | Chuyển ownership của response, xử lý rejection |
| Dùng `bytes()` cho report vài GB | OOM/GC pause, heap tăng | Streaming với byte limit và file tạm |
| Drain body vô hạn để tăng reuse | Cạn tài nguyên hoặc treo nếu server bất thường | Close/cancel sớm, chấp nhận socket mới |
| Gọi `HttpClient.close()` mỗi lần GET | Phá pool/lifecycle client | Client dùng chung, close từng response |
| Tưởng `BodyHandlers.ofString()` cần đóng response | JDK `HttpResponse<String>` không implement Closeable | Handler nội bộ tiêu thụ; kiểm soát body size |
| Tưởng `ofInputStream()` tự giải phóng sau headers | Body chưa được đọc | Read EOF hoặc close stream |
| Dùng `WebClient.exchange()` cũ rồi bỏ ClientResponse | Dễ bỏ body, gây leak | `retrieve()` hoặc `exchangeToMono/Flux` |
| Raw `DataBuffer` không release | Netty direct memory bị giữ | Áp dụng `DataBufferUtils.release` theo ownership |
| Assert connectionCount luôn bằng 1 | Server/protocol/pool hợp lệ vẫn có thể tạo connection mới | Test cleanup, throughput và pending pool |
| Bắt mọi lỗi rồi trả danh sách rỗng | Che giấu 401/503/transport và nguyên nhân leak | Phân loại status, transport, parse |
| Retry 503 vô hạn khi pool đầy | Amplify upstream outage, giữ thêm threads/buffers | Attempts hữu hạn, backoff, deadline và bulkhead |
| Cho rằng cancel là rollback POST | Server có thể đã commit | Idempotency/reconciliation |
| Đóng shared pool trong worker task | Các requests khác lỗi do resource bị đóng | Chỉ owner cấp ứng dụng đóng khi shutdown |

### Checklist code review

Trước khi merge một HTTP client mới, rà:

- Có đoạn nào **đã nhận response** nhưng có thể throw/return mà chưa close/release không?
- Nếu response là stream, ai đọc nó? Có chuyển ownership sang thread/publisher khác không?
- Nếu body lỗi lớn hoặc vô hạn, code có **giới hạn thời gian và bytes** không?
- Nếu parser thất bại, cleanup có chạy không?
- Với framework-managed DTO, có vô tình tự giữ raw response vượt scope không?
- Nếu API là reactive, cancellation và discarded `DataBuffer` được xử lý theo contract chưa?
- Nếu vừa nhận 503, retry logic có làm nhân số response chưa được đóng không?
- Pool metrics, số request in-flight và error rate có được quan sát không?
- Có test 4xx/5xx, parser error, mid-body reset và shutdown/cancel không?

## 17. Bài thực hành: InventoryGateway không rò rỉ connection khi upstream lỗi

**Bối cảnh:** ứng dụng Orders có một HTTP client dùng chung để:

1. Gọi `GET /api/stocks/{sku}` trả JSON nhỏ (thành công hoặc 404/503).
2. Gọi `GET /api/reports/{id}` trả file có kích thước lớn.
3. Gửi `POST /api/reservations` có tác dụng phụ, đôi khi server commit rồi cắt kết nối.

Chọn **một** stack chính trong các lựa chọn: JDK HttpClient, Apache HC5 Classic, OkHttp, Spring RestClient hoặc WebClient. Các stack còn lại dùng để đối chiếu ownership.

### 17.1. Thiết kế API và ownership

| Method ứng dụng | Kết quả trả về | Ai sở hữu raw response sau method kết thúc? |
| --- | --- | --- |
| `getStock(sku)` | `StockDto` | Không ai; body phải đã được giải mã/đóng |
| `downloadReport(id, path)` | `Path` của file hoàn tất | Không ai; stream/file tạm đã được cleanup |
| `reserve(orderId, sku)` | `ReservationResult` hoặc lỗi có cấu trúc | Không ai; body và kết quả chưa xác định phải xử lý |

Không cho caller nhận một `InputStream` mà không nói rõ ai đóng; tốt nhất là đóng raw HTTP body trong scope gateway và chỉ trả giá trị **không còn phụ thuộc socket**.

### 17.2. Đường thành công

- Đối với JSON nhỏ, đặt max body bytes hợp lý, parse DTO và validate trường bắt buộc.
- Đối với report, sử dụng stream/buffer cố định, ghi file tạm, xác minh độ dài/checksum nếu contract quy định, rồi mới công bố đường dẫn cuối.
- Với 204 hoặc body rỗng, phân loại đúng thay vì gọi parser vô điều kiện.
- Sau khi hoàn thành, metric leased/pending của pool trở về mức hợp lý tương ứng tải hiện tại; không yêu cầu socket luôn đóng hoặc luôn reuse.

### 17.3. Đường lỗi

Viết test bắt buộc cho:

1. 400, 401, 404, 429, 503: return/throw sớm nhưng response vẫn đóng.
2. JSON thiếu trường, sai kiểu hoặc converter ném exception.
3. Download bị server cắt kết nối khi vừa gửi 20% body.
4. Download vượt maxBytes hoặc chờ quá deadline.
5. Async worker queue bị từ chối ngay sau khi callback đã nhận response.
6. Caller cancel HTTP request/Publisher giữa stream.
7. Connection pool chỉ có hai connections và request thứ ba đang chờ.
8. Nhiều lỗi 503 liên tiếp rồi service phục hồi 200.
9. HTTP/2 nếu stack hỗ trợ: cancel một stream, bảo đảm stream khác hoạt động đúng.
10. POST đã commit nhưng client chưa nhận response: không retry mù gây tạo reservation trùng.

### 17.4. Đo và ghi kết quả

| Kịch bản | Số calls thành công/lỗi | Pool leased/available/pending sau khi dừng tải | Socket reuse (nếu đo được) | Dữ liệu/file tạm còn lại? | Kết luận |
| --- | --- | --- | --- | --- | --- |
| 100 GET 200 | *(đo)* | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* |
| 100 GET 503 | *(đo)* | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* |
| 100 GET 404 + return sớm | *(đo)* | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* |
| 100 GET JSON sai | *(đo)* | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* |
| 20 download bị reset | *(đo)* | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* |
| 20 download vượt bytes limit | *(đo)* | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* |
| Async handoff bị từ chối | *(đo)* | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* |
| Pool 2 connections dưới tải | *(đo)* | *(đo)* | *(đo)* | *(kiểm)* | *(điền)* |

Để đánh giá công bằng, dùng cùng test server, concurrency, timeout và body patterns; không đòi “mọi kết nối phải reuse” làm tiêu chí duy nhất. Với response đóng sớm, **pool leased phải được giải phóng**, còn TCP connection có thể đã bị đóng đúng cách.

### 17.5. Tiêu chí hoàn thành

Một nghiệm thu đạt yêu cầu phải chứng minh được bằng **code review, integration test và số đo**:

- Không có đường đi response đã nhận nhưng không có owner đóng/release.
- Lỗi 4xx/5xx và parser exception không làm tăng liên tục số leased/pending khi tải đã dừng.
- Download lỗi không để lại file tạm hoặc reference đến stream/socket.
- Body rất lớn hoặc không tin cậy bị dừng/đóng trong quota thay vì bị drain vô hạn.
- Retry có max attempts, backoff, deadline, idempotency phù hợp.
- Client/pool dùng chung không bị đóng sau mỗi request; shutdown có chủ đích.
- Bảo mật được giữ: token, cookie, body nhạy cảm không đi vào log/trace.

## 18. Câu hỏi tự kiểm tra

1. Nhận `HTTP 200 OK` headers có nghĩa body đã được đọc hoàn toàn chưa?
2. Vì sao một lỗi 503 có body nhỏ vẫn gây pool exhaustion nếu ứng dụng chỉ lấy status và throw?
3. Đọc đến EOF, đóng stream và tái sử dụng connection có phải là ba sự kiện đồng nghĩa?
4. Khi đóng sớm body HTTP/1.1, vì sao client có thể loại bỏ socket khỏi pool?
5. Với HTTP/2, cancel một response stream có nhất thiết đóng TCP connection đang phục vụ streams khác không?
6. `HttpResponse<String>` của JDK có cần gọi `close()` như `OkHttp.Response` không?
7. Khi dùng `BodyHandlers.ofInputStream()`, caller nhận response từ thời điểm nào và ai phải đóng body?
8. Nếu dùng `BodyHandlers.ofLines()` rồi `limit(100)`, còn nghĩa vụ cleanup nào?
9. Apache HC5 `CloseableHttpClient.execute(request, responseHandler)` có trách nhiệm quản lý entity/connection nào?
10. Vì sao `executeOpen(...)` trong HC5 cần phạm vi `try-with-resources` khác với response handler?
11. OkHttp `onResponse(...)` nhận 503 có phải đóng `Response` không? `onFailure(...)` có response để đóng không?
12. Nếu worker đã nhận stream nhưng callback đóng response trước, chuyện gì xảy ra?
13. Trong Spring RestClient `retrieve().body(Dto.class)`, caller có cần tự đóng DTO/response stream không?
14. Vì sao không được trả raw `InputStream` từ `RestClient.exchange(...)` callback mặc định?
15. `WebClient.exchangeToMono(...)` xử lý body chưa tiêu thụ sau khi Publisher hoàn tất ra sao?
16. Tại sao direct `DataBuffer` có thể cần `DataBufferUtils.release(...)` dù WebClient bình thường đã quản lý response?
17. Khi một error body từ server kéo dài vô hạn, có nên cố đọc hết để giữ connection reuse không?
18. Vì sao kiểm `Content-Length` thôi chưa đủ chống dữ liệu nén phình lớn?
19. HTTP 200 nhưng download bị reset giữa body phải được coi là thành công hay lỗi?
20. Vì sao cancel POST không khẳng định server rollback?
21. Có thể dùng metric leased tăng cao để kết luận leak mà không xem active downloads và tải không?
22. JDK HttpClient có cung cấp API pool stats giống Apache HC5 không?
23. Vì sao test 100 HTTP 503 trong vòng lặp tuần tự chưa chứng minh không leak khi chạy đồng thời?
24. Để phân biệt pool bão hòa do upstream chậm với leak ở error path, cần thu thập những tín hiệu nào?
25. Đóng `OkHttpClient`/Apache connection manager sau mỗi request có giúp sửa lỗi quên close response đúng cách không?

## 19. Tài liệu tham khảo

- [JDK HttpClient — HttpResponse.BodySubscribers](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscribers.html): `ofInputStream`, đọc EOF hoặc đóng stream, ảnh hưởng tới khả năng reuse.
- [JDK HttpClient — BodyHandlers](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): `ofString`, `ofInputStream`, `ofLines` và cách nhận body.
- [JDK HttpClient — HTTP client resource lifecycle](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.html): tài nguyên client và streaming/publishing response phải được tiêu thụ, close hoặc cancel.
- [Apache HttpClient 5 — Classic HttpClient API](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/classic/HttpClient.html): hợp đồng response handler tự động tiêu thụ entity và giải phóng connection.
- [Apache HttpClient 5 — Classic examples](https://hc.apache.org/httpcomponents-client-5.6.x/examples.html): response handling và manual connection release.
- [OkHttp — ResponseBody API](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-response-body/): trách nhiệm close và tiêu thụ body một lần.
- [Spring Framework — RestClient.RequestHeadersSpec](https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/client/RestClient.RequestHeadersSpec.html): `exchange` và chính sách đóng response sau callback.
- [Spring Framework — RestTemplate ResponseExtractor](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/ResponseExtractor.html): phạm vi response khi trích xuất dữ liệu.
- [Spring Framework — WebClient exchange](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html): `exchangeToMono`/`exchangeToFlux` và việc release phần body chưa tiêu thụ.
- [Spring Framework — DataBuffer và codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html): xử lý dữ liệu và reference-counted buffers.
- [OpenFeign — Response source](https://github.com/OpenFeign/feign/blob/master/core/src/main/java/feign/Response.java): `Response.close()` và `Body.close()`.

**Kết luận:** connection pool chỉ mang lại lợi ích khi mỗi response được **tiêu thụ hoặc kết thúc vòng đời có kiểm soát**. Đọc hết body thường giúp giữ khả năng reuse; đóng/hủy sớm giúp giải phóng tài nguyên ngay cả khi phải bỏ connection. Việc này phải đúng ở nhánh 2xx, 4xx/5xx, parse lỗi, timeout, download bị cắt, cancellation và callback bàn giao thất bại. Giữ client/pool dùng chung ở cấp ứng dụng, đóng body ở cấp từng exchange, đặt giới hạn dữ liệu và kiểm thử cả các đường lỗi — đó là nền tảng của một HTTP client tin cậy.
