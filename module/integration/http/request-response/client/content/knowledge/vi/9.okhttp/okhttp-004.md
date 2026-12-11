# ConnectionPool, Dispatcher và giới hạn lời gọi đồng thời trong OkHttp

## 1. Bài toán: vì sao HTTP client cần hai cơ chế điều phối?

Một ứng dụng có thể gửi hàng trăm lời gọi HTTP cùng lúc. Nếu mỗi lời gọi đều mở socket mới, DNS/TCP/TLS handshake làm tăng độ trễ và tiêu tốn tài nguyên. Ngược lại, nếu ứng dụng gửi quá nhiều request đồng thời đến một dịch vụ vốn chỉ xử lý được số lượng hạn chế, server có thể quá tải; hàng đợi tăng, timeout và retry có thể làm tình hình xấu hơn.

OkHttp cung cấp hai thành phần khác vai trò:

- **`ConnectionPool`** quản lý việc *giữ và tái sử dụng kết nối* HTTP đủ điều kiện, đặc biệt các kết nối đang nhàn rỗi.
- **`Dispatcher`** quản lý *lịch thực thi và số lượng lời gọi bất đồng bộ* qua `Call.enqueue(...)`, gồm giới hạn toàn client và theo hostname.

Bài học này thuộc chương **OkHttp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trong phạm vi thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, chúng ta sẽ liên hệ hai thành phần này với URI, header, phương thức và phản hồi, đồng thời đặt timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Ví dụ tập trung vào API Java của OkHttp thuộc package `okhttp3`, dùng Java 17 và các API phổ biến ở OkHttp 4.x/5.x. Khi tích hợp thật, đối chiếu API và giá trị mặc định với **phiên bản đang dùng**.

Sau bài học, bạn có thể:

1. Phân biệt *lời gọi HTTP* (call), *kết nối vật lý* (connection), *stream HTTP/2* và *luồng thực thi* (thread).
2. Giải thích vì sao giới hạn kết nối nhàn rỗi của `ConnectionPool` không phải giới hạn lời gọi đồng thời.
3. Cấu hình `Dispatcher.maxRequests` và `maxRequestsPerHost` theo tải, hiểu chính xác phạm vi áp dụng.
4. Dùng lại `OkHttpClient`, đóng response body đúng cách và tránh làm nghẽn callback thread.
5. Thiết lập timeout, hạn chế hàng đợi, theo dõi số call đang chạy/chờ và kiểm thử overload.

## 2. Bốn khái niệm không được đánh đồng

| Khái niệm | Đơn vị đếm | Vai trò |
|---|---|---|
| `Call` | Một lần thực hiện request của OkHttp, có thể gồm redirect/recovery | Được tạo bằng `client.newCall(request)`; thực hiện một lần bằng `execute()` hoặc `enqueue()` |
| `Connection` | TCP/TLS connection (hoặc kết nối tới proxy) | Chuyển tải byte; có thể dùng lại giữa nhiều call |
| HTTP/2 stream | Một trao đổi HTTP trên kết nối HTTP/2 | Nhiều stream có thể hoạt động đồng thời trên một connection, tùy peer và protocol |
| Thread | Luồng JVM thực thi mã | `execute()` chặn thread caller; `enqueue()` chạy công việc/callback qua dispatcher executor |

Vì các đơn vị đo khác nhau, **10 call đang chạy không đồng nghĩa có đúng 10 TCP connection**. Với HTTP/1.1, nhiều call đồng thời đến cùng host thường cần nhiều kết nối; với HTTP/2, nhiều stream có thể chia sẻ một kết nối. Số thread cũng không phải lúc nào bằng số socket.

Ví dụ:

- 20 HTTP/1.1 request cùng lúc đến một host có thể tạo nhiều kết nối riêng, phụ thuộc chính sách mạng và trạng thái pool.
- 20 HTTP/2 request cùng host có thể dùng ít connection hơn vì multiplexing; vẫn chịu giới hạn stream phía server.
- 20 call `execute()` từ 20 thread caller **không** bị `maxRequestsPerHost` của dispatcher chặn như 20 call `enqueue()`.

Đây là ba tình huống có thể cùng xảy ra trong một ứng dụng.

## 3. Vòng đời call: chỗ nào Dispatcher, chỗ nào ConnectionPool?

```mermaid
flowchart TD
    A["Tạo Request và Call"] --> B{"Cách thực thi?"}
    B -->|"enqueue (async)"| C["Dispatcher: hàng đợi ready"]
    C --> D{"Còn slot toàn cục / per-host?"}
    D -->|Không| C
    D -->|Có| E["Dispatcher executor chạy call"]
    B -->|"execute (sync)"| F["Thread caller chạy call"]
    E --> G["Interceptor, DNS, route và transport"]
    F --> G
    G --> H{"Pool có connection dùng lại?"}
    H -->|Có| I["Dùng connection đủ điều kiện"]
    H -->|Không| J["Mở connection mới: TCP/TLS"]
    I --> K["Gửi request, nhận headers/body"]
    J --> K
    K --> L["Ứng dụng tiêu thụ và đóng body"]
    L --> M["Connection có thể nhàn rỗi và được giữ lại"]
    M --> N["Pool eviction theo chính sách"]
    L --> O["Async callback hoàn tất, giải phóng slot Dispatcher"]
```

Sơ đồ minh họa hành trình điển hình. Thực tế, khi response body được đóng, khả năng tái sử dụng còn phụ thuộc tình trạng kết nối, HTTP version, lỗi giữa chừng và việc có thể bỏ phần dữ liệu chưa đọc hay không. Với async, việc callback kết thúc cũng có ý nghĩa đối với slot dispatcher; hai thời điểm giải phóng socket/connection và slot dispatcher không nhất thiết trùng nhau.

## 4. ConnectionPool: giữ kết nối nhàn rỗi để tái sử dụng

### 4.1. Pool lưu những gì?

`ConnectionPool` theo dõi các kết nối được OkHttp quản lý, gồm kết nối đang hoạt động và nhàn rỗi. Một kết nối dùng lại được khi các thuộc tính địa chỉ, proxy, TLS/security và trạng thái kết nối phù hợp với request mới. HTTP/2 có những trường hợp *connection coalescing* giữa các hostname khi thỏa các điều kiện nghiêm ngặt về chứng chỉ, địa chỉ, cấu hình và route; không nên tự giả định hai hostname dùng chung socket chỉ vì trỏ về cùng một IP.

Tái sử dụng giảm chi phí:

- DNS và TCP connect cho các kết nối mới.
- TLS handshake và xác lập protocol.
- Số socket liên tục được tạo/đóng.
- Độ trễ cho các call liên tiếp đến cùng upstream.

Pool **không** biến connection lỗi thành connection tốt và không bảo đảm mọi call đều tìm được connection dùng lại. DNS, proxy, tình trạng mạng, header `Connection: close`, tuổi đời socket và yêu cầu security có thể khiến OkHttp mở kết nối mới.

### 4.2. Mặc định và ba tham số chính

Trong các bản OkHttp phổ biến, `ConnectionPool` mặc định giữ tối đa **5 kết nối nhàn rỗi**, với thời gian chờ nhàn rỗi **5 phút**. Đây là chính sách *idle-connection retention*, có thể thay đổi theo phiên bản; cần xác nhận từ mã nguồn/Javadoc của bản đang sử dụng.

```java
ConnectionPool pool =
    new ConnectionPool(8, 5, TimeUnit.MINUTES);

OkHttpClient client = new OkHttpClient.Builder()
    .connectionPool(pool)
    .build();
```

Ý nghĩa trong ví dụ:

- `8` là **số kết nối idle tối đa được giữ**, không phải tổng connection có thể mở.
- `5, TimeUnit.MINUTES` là khoảng giữ một connection khi **nhàn rỗi**; không phải timeout cho một request.
- Khi có nhiều hơn giới hạn idle hoặc connection quá thời gian nhàn rỗi, pool có thể loại bỏ connection cũ theo chính sách cleanup.
- Connection còn đang phục vụ call không bị tự cắt chỉ vì `maxIdleConnections` bằng 8.

**Sai lầm thường gặp:** “`ConnectionPool(8, ...)` cho phép tối đa 8 request đồng thời”. Không đúng. Để giới hạn số call bất đồng bộ, cần `Dispatcher`; để áp giới hạn admission chung kể cả call đồng bộ, cần tầng semaphore/executor/gateway riêng.

### 4.3. Cách quan sát pool

Các API hữu ích:

```java
ConnectionPool pool = client.connectionPool();

int totalConnections = pool.connectionCount();
int idleConnections = pool.idleConnectionCount();

int nonIdleConnectionsApprox =
    totalConnections - idleConnections;
```

`nonIdleConnectionsApprox` cho biết số connection hiện không idle ở mức ảnh chụp thời điểm đo; nó **không** chính xác bằng số request đang chạy. Một HTTP/2 connection có thể phục vụ nhiều request; phép đọc các counter liên tiếp cũng không bảo đảm là snapshot nguyên tử.

`pool.evictAll()` yêu cầu đóng và loại bỏ **các connection nhàn rỗi**, không phải cơ chế hủy các call đang chạy. Dùng chủ yếu trong test, xử lý vòng đời tài nguyên hoặc tình huống vận hành có chủ đích; không gọi nó trước mỗi request vì sẽ phá khả năng tái sử dụng.

### 4.4. Điều kiện quan trọng nhất: đóng Response/ResponseBody

Khi đọc xong một HTTP response, client phải giải phóng tài nguyên bằng cách đóng `Response` hoặc `ResponseBody`. Nếu để response body mở, connection có thể tiếp tục bị giữ, không thể tái sử dụng hiệu quả và gây tích lũy tài nguyên.

Ví dụ đồng bộ đúng cách:

```java
Request request = new Request.Builder()
    .url("https://catalog.example/api/items/42")
    .get()
    .build();

try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IOException("Unexpected HTTP status: " + response.code());
    }

    ResponseBody body = response.body();
    if (body == null) {
        throw new IOException("Expected a response body");
    }

    String json = body.string(); // Chỉ phù hợp payload kích thước có kiểm soát.
    // Parse JSON, ánh xạ DTO và xử lý tiếp.
}
```

`Response` hỗ trợ `Closeable` nên có thể dùng *try-with-resources*. `ResponseBody.string()` đọc body vào bộ nhớ; với response rất lớn, nên đọc stream theo từng phần và áp giới hạn kích thước thay vì gom hết vào một String.

Đừng chỉ đóng response khi status 2xx. **Lỗi 4xx, 5xx, decode error và exception nghiệp vụ cũng phải đi qua cleanup.** Khi body chưa được tiêu thụ hết, OkHttp có thể phải bỏ connection thay vì tái sử dụng; việc đóng vẫn cần thiết để tránh rò tài nguyên.

## 5. Dispatcher: điều phối các call bất đồng bộ

`Dispatcher` quản lý hàng đợi và thực thi call được gửi bằng `enqueue()`. Nó có thể cấp công việc cho một `ExecutorService` do OkHttp quản lý hoặc do ứng dụng cung cấp.

Hai giới hạn chính (mặc định thường là **64** và **5** trong các bản OkHttp phổ biến):

| Cấu hình | Mục đích | Phạm vi |
|---|---|---|
| `maxRequests` | Số **asynchronous call đang chạy** tối đa trong dispatcher | Tổng các host thuộc dispatcher |
| `maxRequestsPerHost` | Số **asynchronous call đang chạy** tối đa cho một hostname | Theo URL host, không theo IP/port như một connection pool |
| Hàng đợi ready | Giữ async call chưa được cấp slot | Chờ slot, không phải điều kiện chấp nhận tải có giới hạn kích thước |
| Executor | Chạy công việc async và callback | Có thể phát sinh thread; giới hạn dispatcher không đồng nghĩa giới hạn thread độc lập tuyệt đối |

Ví dụ:

```java
Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(24);
dispatcher.setMaxRequestsPerHost(6);

OkHttpClient client = new OkHttpClient.Builder()
    .dispatcher(dispatcher)
    .build();
```

Một request được enqueue nhưng chưa có slot sẽ nằm trong hàng đợi ready cho tới khi có slot, bị hủy hoặc bị timeout theo chính sách call. **Dispatcher không mặc định từ chối call mới chỉ vì hàng đợi đã dài.** Ứng dụng phải tự thiết kế giới hạn admission/backpressure nếu không muốn hàng nghìn call tích tụ trong bộ nhớ.

`maxRequestsPerHost` dựa trên **hostname** của URL; các hostname khác nhau trỏ tới cùng IP hoặc cùng proxy có thể vẫn tạo tổng tải lớn trên một hệ thống vật lý. Nó không phải rate limiter theo IP, tenant hoặc tài khoản.

### 5.1. Tình huống tính toán đơn giản

Giả sử cấu hình `maxRequests=10`, `maxRequestsPerHost=3`. Tại thời điểm ban đầu, ứng dụng gọi `enqueue()` 12 lần tới cùng `api.example`, tất cả call chưa hoàn tất.

- Tối đa **3** call đến hostname đó được chạy đồng thời.
- **9** call còn lại nằm trong hàng đợi.
- Dù tổng giới hạn là 10, 7 slot còn trống không thể dùng cho host đã chạm giới hạn 3.
- Call tới các hostname khác vẫn có thể sử dụng những slot tổng còn trống.

Nếu mỗi callback hoàn tất sau 250 ms và server đủ nhanh, 12 call cùng host có thể cần khoảng 4 lượt để hoàn tất, chưa tính thời gian biến động và các delay khác. Đây là mô hình minh họa, không phải cam kết latency; callback xử lý lâu, HTTP/2, retry và timeout đều ảnh hưởng kết quả.

### 5.2. execute() không bị hai giới hạn async này áp đặt như enqueue()

`Call.execute()` là gọi **đồng bộ**. Nó chạy trên thread gọi hàm, còn `Dispatcher` ghi nhận call này để quan sát và quản lý trạng thái; `maxRequests` / `maxRequestsPerHost` chủ yếu quyết định việc **xếp lịch các call enqueue**.

```java
// Nếu 30 thread khác nhau cùng chạy đoạn này,
// Dispatcher.maxRequestsPerHost = 5 KHÔNG tự chặn ở 5.
try (Response response = client.newCall(request).execute()) {
    consume(response);
}
```

Vì vậy, nếu backend tạo 200 worker thread đồng thời cùng chạy `execute()`, giới hạn async của dispatcher **không phải cơ chế bảo vệ downstream**. Phải thiết kế một giới hạn concurrency bao quanh `execute()`, chẳng hạn semaphore, bulkhead hoặc một executor có số worker/hàng đợi hữu hạn.

Đối với Android, không chạy `execute()` trên UI/main thread. Dùng `enqueue()` hoặc cơ chế background phù hợp và chuyển kết quả về UI thread khi cần.

### 5.3. Khi nào async call thực sự được coi là xong?

Đối với `enqueue()`, callback được thực thi trên thread của dispatcher; slot dispatcher thường chỉ được giải phóng khi callback kết thúc, không phải ngay khi response headers tới.

Điều này dẫn đến hai vấn đề:

- Callback đọc/parse dữ liệu rất lớn, chạy truy vấn database blocking hoặc xử lý CPU lâu có thể giữ slot dispatcher, khiến các call khác chờ.
- Callback bỏ quên việc đóng response body có thể giữ connection bận dù callback đã kết thúc.

**Khuyến nghị:** đọc, xử lý status và đóng response body bằng `try-with-resources`; chuyển công việc nặng sang executor chuyên biệt khi phù hợp. Nếu muốn xử lý dữ liệu sau khi đóng response, phải sao chép/phân tích phần dữ liệu cần thiết trước; không chuyển một `ResponseBody` đã đóng cho thread khác.

Ví dụ callback tối giản:

```java
client.newCall(request).enqueue(new Callback() {
    @Override
    public void onFailure(Call call, IOException failure) {
        // Phân loại network/timeout/cancel và ghi nhận outcome.
        recordFailure(failure);
    }

    @Override
    public void onResponse(Call call, Response response) {
        try (Response ignored = response) {
            int status = response.code();
            ResponseBody body = response.body();

            String payload =
                body == null ? "" : body.string();

            // Đưa dữ liệu có kích thước kiểm soát sang bước xử lý tiếp.
            handOffResult(status, payload);
        } catch (IOException readFailure) {
            // Lỗi đọc body phát sinh trong onResponse phải xử lý tại đây.
            recordFailure(readFailure);
        }
    }
});
```

`recordFailure` và `handOffResult` là hàm minh họa. `handOffResult` nên nhanh; công việc blocking/nặng nên giao cho executor khác. `onFailure()` dành cho lỗi xảy ra khi OkHttp thực hiện call; đừng giả định exception do code trong `onResponse()` tự động được chuyển sang `onFailure()`.

### 5.4. Các bộ đếm Dispatcher

```java
Dispatcher dispatcher = client.dispatcher();

int queued = dispatcher.queuedCallsCount();
int running = dispatcher.runningCallsCount();
int maxGlobal = dispatcher.getMaxRequests();
int maxPerHost = dispatcher.getMaxRequestsPerHost();
```

Trong API Java của OkHttp phổ biến, `getMaxRequests()` và `getMaxRequestsPerHost()` là accessor của thuộc tính; với Kotlin, cú pháp properties có thể khác. `queuedCallsCount()` phản ánh số async call trong hàng đợi; `runningCallsCount()` phản ánh các call đang được dispatcher theo dõi, có thể **bao gồm call đồng bộ** tùy cách implementation định nghĩa. Do đó không lấy `runningCallsCount()` làm bằng chứng duy nhất rằng giới hạn async đã bị vượt.

Đọc một số metric tại thời điểm cụ thể không thay thế histogram latency hoặc số call theo host. Muốn biết host nào gây bão hòa, bổ sung measurement ở adapter ứng dụng hoặc instrumentation đủ chi tiết.

## 6. HTTP/1.1 và HTTP/2 thay đổi quan hệ call–connection thế nào?

### 6.1. HTTP/1.1: thường một response đang hoạt động trên mỗi connection

Trong cách dùng HTTP/1.1 phổ biến của OkHttp, một connection thường được dùng để thực hiện một request/response tại một thời điểm. Nhiều request song song tới cùng host có thể cần nhiều TCP connection.

Pool giữ các connection rảnh sau khi chúng đủ điều kiện tái sử dụng; giá trị `maxIdleConnections` nhỏ không ngăn client tạo các connection đang hoạt động để phục vụ concurrency.

### 6.2. HTTP/2: nhiều stream dùng chung connection

HTTP/2 có multiplexing, cho phép nhiều request/response stream cùng tồn tại trên một connection. Vì vậy:

- 10 call bất đồng bộ có thể chia sẻ một TCP/TLS connection nếu server và client hỗ trợ, điều kiện route phù hợp và còn capacity stream.
- Giới hạn `maxRequestsPerHost` vẫn là chính sách điều phối call bất đồng bộ ở tầng Dispatcher; nó không tự biến mất chỉ vì socket hỗ trợ HTTP/2.
- Số stream đồng thời còn phụ thuộc ngưỡng do peer quảng bá và tình trạng kết nối.

Nếu dashboard cho thấy `connectionCount()=1` và 6 call đang chạy, đó có thể là hành vi hợp lệ của HTTP/2. **Không dùng số socket làm phép đo thay thế số HTTP request đang xử lý.**

### 6.3. Bảng tránh nhầm lẫn

| Câu hỏi | Thành phần cần xem |
|---|---|
| Có bao nhiêu socket đang hoạt động hoặc nhàn rỗi? | `ConnectionPool` và metric transport |
| Có bao nhiêu async call đang chờ slot? | `Dispatcher.queuedCallsCount()` |
| Có bao nhiêu async call được phép bắt đầu? | `Dispatcher.maxRequests` và `maxRequestsPerHost` |
| Một host có xử lý quá nhiều giao dịch đồng thời không? | Metrics ứng dụng/downstream, admission limit, cả sync lẫn async |
| Một HTTP/2 connection có bao nhiêu stream? | Instrumentation protocol/transport, không suy từ `connectionCount()` |
| Call mất bao lâu từ lúc enqueue đến hoàn tất? | `callTimeout`, đo end-to-end và queueing |

## 7. Cấu hình OkHttpClient dùng chung cho ứng dụng

Ví dụ tạo một client có giới hạn async và timeout rõ ràng:

```java
import java.util.concurrent.TimeUnit;
import okhttp3.ConnectionPool;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

public final class CatalogHttpClientFactory {
    public static OkHttpClient create() {
        Dispatcher dispatcher = new Dispatcher();
        dispatcher.setMaxRequests(32);
        dispatcher.setMaxRequestsPerHost(8);

        ConnectionPool connectionPool =
            new ConnectionPool(10, 5, TimeUnit.MINUTES);

        return new OkHttpClient.Builder()
            .dispatcher(dispatcher)
            .connectionPool(connectionPool)
            .connectTimeout(500, TimeUnit.MILLISECONDS)
            .readTimeout(2, TimeUnit.SECONDS)
            .writeTimeout(2, TimeUnit.SECONDS)
            .callTimeout(4, TimeUnit.SECONDS)
            .build();
    }
}
```

Trong production, những con số này chỉ là **giá trị minh họa**, không phải “cấu hình tốt nhất”. Cần xác định tải peak, số host, độ trễ p95/p99, capacity upstream, giới hạn tài nguyên của tiến trình và ngân sách deadline.

Hãy tạo client một lần ở startup và dùng chung. `OkHttpClient` được thiết kế để chia sẻ giữa nhiều thread. Việc tạo một client mới trong mỗi request làm phân mảnh connection pool, dispatcher và executor, tăng số kết nối/luồng và làm các giới hạn khó kiểm soát.

### 7.1. Dùng newBuilder khi cần biến thể client

`OkHttpClient.newBuilder()` tạo một builder dựa trên cấu hình client gốc, thường giữ chia sẻ các thành phần như connection pool và dispatcher trừ khi chủ động thay thế.

```java
OkHttpClient shared = CatalogHttpClientFactory.create();

OkHttpClient slowReports = shared.newBuilder()
    .callTimeout(12, TimeUnit.SECONDS)
    .build();
```

Ví dụ hai client có thể dùng chung pool và dispatcher, nhưng `slowReports` có deadline khác. Nếu thay `connectionPool(...)` hoặc `dispatcher(...)` bằng đối tượng mới, chúng sẽ dùng pool/điều phối mới. Chia nhiều dispatcher khác nhau cho cùng downstream có thể làm tổng concurrency vượt giới hạn mà nhóm nghĩ đã đặt.

Tổ chức nhiều upstream có yêu cầu an toàn hoặc quota khác nhau có thể cần những client/dispatcher độc lập; đó là quyết định kiến trúc có chủ đích, phải được đo và quản lý theo ngân sách chung.

### 7.2. Timeout không thể được thay bằng maxRequests

| Cấu hình | Điều nó giới hạn | Điều nó không thay thế |
|---|---|---|
| `maxRequests` | Số async call đang chạy trong dispatcher | Timeout, admission queue size, sync concurrency |
| `maxRequestsPerHost` | Số async call đang chạy cho một hostname | Rate limiting theo giây, TCP connection limit, giới hạn toàn cụm |
| `maxIdleConnections` | Số connection nhàn rỗi pool giữ | Số connection đang bận, số call |
| `connectTimeout` | Thời gian tạo connection TCP mới | Tổng thời gian call |
| `readTimeout` | Giới hạn chờ đọc mạng theo transport | Total deadline bao gồm queue và retries |
| `writeTimeout` | Giới hạn chờ ghi mạng theo transport | Kích thước body hoặc business deadline |
| `callTimeout` | Tổng khoảng thời gian cho một call OkHttp theo phạm vi API | Deadline tổng của một thao tác nghiệp vụ gồm nhiều call, DB và công việc ngoài OkHttp |

`callTimeout` bao gồm các giai đoạn của một call như DNS, connect, ghi request, server xử lý, đọc response, và với `enqueue()` là khoảng chờ trước khi call thực sự chạy. Nó còn áp dụng qua các redirect/recovery attempt của cùng call. Hãy kiểm tra semantics của API và phiên bản đang dùng khi chọn deadline; cancellation do timeout không chứng minh server chưa xử lý request.

Ví dụ: `maxRequestsPerHost=5`, mỗi request tốn 700 ms, 100 call đến cùng hostname được enqueue. Các call cuối sẽ chờ lâu dù connect/read timeout đều đủ ngắn. `callTimeout` có thể hết hạn ngay trong lúc chờ slot; điều này là dấu hiệu bão hòa cần xử lý bằng giới hạn nhận việc và điều phối tải.

## 8. Hàng đợi Dispatcher không phải backpressure hoàn chỉnh

Dispatcher có hàng đợi cho các call async vượt giới hạn, nhưng ứng dụng có thể enqueue nhanh hơn tốc độ hoàn thành. Nếu tốc độ đến lớn hơn tốc độ phục vụ trong một thời gian dài, số call chờ tăng, tiêu tốn bộ nhớ và kéo dài latency. **Đừng coi hàng đợi này là một buffer vô hạn an toàn.**

Một mô hình gần đúng theo Little’s Law:

\[
L = \lambda \times W
\]

Với hệ thống ổn định, `L` là số request trung bình đang ở trong hệ thống, `\lambda` là throughput trung bình (request/giây), `W` là thời gian trung bình trong hệ thống (giây). Ví dụ 100 request/giây với latency trung bình 0,2 giây tương ứng khoảng 20 request đồng thời trong phạm vi đo. Công thức không tự cho biết nên đặt `maxRequestsPerHost` bằng bao nhiêu, vì tail latency, burst, server quota và saturation còn quyết định mức an toàn.

Để có backpressure có chủ đích, áp dụng thêm:

- **Admission limit:** chỉ nhận một số call đang chờ/chạy nhất định; từ chối sớm hoặc phản hồi overload khi quá giới hạn.
- **Bulkhead/semaphore:** cô lập quota theo upstream hoặc tenant. Phải áp cho cả sync và async nếu muốn một giới hạn chung.
- **Bounded work queue:** chặn upstream producer hoặc loại bỏ công việc không còn giá trị.
- **Rate limiter:** điều tiết request/giây khi API có quota; concurrency limit không thay thế rate limit.
- **Deadline/cancellation:** dừng công việc đã hết ý nghĩa đối với caller; kiểm tra tính an toàn của retry.
- **Circuit breaker và retry budget:** tránh nhân số call khi upstream đã quá tải.

Ví dụ minh họa admission trước khi enqueue:

```java
Semaphore permits = new Semaphore(40);

void submit(Request request) {
    if (!permits.tryAcquire()) {
        rejectOverloadedRequest();
        return;
    }

    try {
        client.newCall(request).enqueue(new Callback() {
            @Override
            public void onFailure(Call call, IOException error) {
                try {
                    recordFailure(error);
                } finally {
                    permits.release();
                }
            }

            @Override
            public void onResponse(Call call, Response response) {
                try (Response ignored = response) {
                    handleResponse(response);
                } finally {
                    permits.release();
                }
            }
        });
    } catch (RuntimeException submitFailure) {
        permits.release();
        throw submitFailure;
    }
}
```

Đây là mô hình khái niệm với các helper do ứng dụng định nghĩa. Semaphore ở đây giới hạn số lời gọi được nhận vào tầng async này (bao gồm đang chờ dispatcher), không giới hạn đồng thời theo hostname. Code production cần có chính sách hủy, đồng bộ lifecycle và ghi metric cho số permit đang dùng; callback phải luôn kết thúc và giải phóng permit.

Nếu application gửi thêm call mới ở nhiều entry point không qua `submit()`, semaphore không còn là giới hạn tổng. Thiết kế cần tập trung tại cùng adapter/gateway và tránh “đường vòng” bỏ admission policy.

## 9. Chọn giới hạn theo năng lực hệ thống

Không có công thức cố định cho mọi dự án. Một quy trình bắt đầu tốt:

1. **Đo nhu cầu:** request rate, burst, số hostname, p50/p95/p99, tỉ lệ lỗi và số retry.
2. **Đo khả năng downstream:** server concurrency, quota, rate limit, connection và thread pool.
3. **Đặt giới hạn an toàn ban đầu:** `maxRequests` toàn client, `maxRequestsPerHost` theo hệ thống phụ thuộc; nếu cần hard cap, thêm admission.
4. **Chạy load test:** tăng tải từng mức, theo dõi queue length, timeouts, throughput, latency tail, CPU, memory và socket.
5. **Kiểm tra HTTP version:** HTTP/2 multiplexing thay đổi socket count nhưng không loại bỏ giới hạn tài nguyên server.
6. **Điều chỉnh theo SLO:** tăng concurrency chỉ khi throughput thực sự cải thiện và latency/error không vượt ngưỡng.
7. **Kiểm tra khi lỗi:** giả lập 429/503, body chậm và network reset; retry có thể nhân tải lên.

### 9.1. Ví dụ mô phỏng cấu hình

Một dịch vụ nhận 120 request/giây đến một upstream có latency bình quân 200 ms. Mức concurrent requests trung bình gần 24, nhưng burst có thể cao hơn. Nếu chỉ cho 5 async call/host, hàng đợi có thể kéo dài ngay cả khi downstream còn năng lực.

Có thể thử tăng `maxRequestsPerHost` theo các mức 5 → 10 → 20 trong load test, đồng thời quan sát p95/p99 và error rate. Nếu server bắt đầu trả 503 hoặc p99 tăng mạnh khi đạt 20, **không** tiếp tục tăng chỉ để giảm queue phía client. Chọn một ngưỡng an toàn và điều chỉnh admission, caching, batching hoặc kiến trúc xử lý.

Các con số trên minh họa cách thử nghiệm, không khẳng định upstream nào cũng phục vụ được 120 request/giây.

### 9.2. Tại sao maxRequests phải xét nhiều host?

Giả sử một client gọi 4 upstream, mỗi upstream cho phép 15 async call. Nếu `maxRequests=20`, tổng 4 host vẫn phải chia nhau 20 slot; một host bị chậm có thể giữ nhiều slot khiến các host khác phải chờ. Khi có nhiều host và yêu cầu cô lập mạnh, có thể cân nhắc dispatcher/client tách biệt kèm giới hạn tài nguyên tổng toàn ứng dụng.

Mặt khác, nếu đặt mỗi dispatcher `maxRequests=100` và tạo 10 dispatcher cho cùng một downstream, tổng giới hạn tiềm năng trở thành rất lớn. **Concurrency limit chỉ có hiệu lực trong phạm vi đối tượng dispatcher đang được chia sẻ**.

## 10. Response body chậm, cancellation và retry ảnh hưởng thế nào?

### 10.1. Response body quyết định tuổi thọ connection

Đối với nội dung tải lâu hoặc streaming, connection có thể bận trong suốt thời gian body được tiêu thụ. `execute()` thường trả về khi response headers sẵn sàng; ứng dụng vẫn phải đọc/đóng body. Trong async, callback có thể nhận headers rồi tiếp tục đọc body, giữ slot dispatcher cho đến khi callback hoàn tất.

Nếu xử lý streaming vài phút, một call có thể giữ tài nguyên lâu; cần thiết kế riêng giới hạn concurrency, timeout theo inactivity/heartbeat và cách hủy khi caller không còn quan tâm.

### 10.2. Cancel không đảm bảo server rollback

`Call.cancel()` yêu cầu OkHttp hủy lời gọi, có thể đóng stream/connection liên quan; một call có thể bị hủy ngay trong hàng đợi hoặc trong lúc trao đổi mạng. Nhưng nếu server đã nhận POST và ghi dữ liệu, hủy ở client không đảo ngược giao dịch.

Đối với thao tác ghi cần dùng idempotency key hoặc cơ chế deduplication/đối soát theo hợp đồng. Timeout, cancellation và retry không thay thế tính đúng đắn nghiệp vụ.

### 10.3. Retry làm tăng cả concurrency và thời gian

OkHttp có cơ chế khôi phục một số lỗi kết nối/route theo policy transport. Ứng dụng cũng có thể cấu hình retry ở lớp cao hơn. Nếu nhiều lớp cùng retry, số attempt có thể vượt dự kiến.

Khi cân nhắc retry:

- Chỉ retry lỗi có thể phục hồi theo hợp đồng; không retry mù 400/401/403/422.
- Cân nhắc idempotency cho POST và khả năng replay request body.
- Giới hạn số attempt và backoff có jitter.
- Đặt retry trong ngân sách deadline nghiệp vụ.
- Ghi nhận cả logical call count và network attempt count.
- Đối chiếu với giới hạn concurrency để tránh bão hòa dispatcher/pool.

`Dispatcher` giới hạn số call async được xếp lịch, không phải toàn bộ số *network exchange* có thể phát sinh qua redirect/recovery hoặc retry ở nhiều tầng.

## 11. Quan sát bằng EventListener, metrics và tracing

Để biết chậm ở đâu, cần kết hợp nhiều loại tín hiệu.

### 11.1. Các bộ đếm dễ thu thập

| Metric gợi ý | Nguồn | Ý nghĩa |
|---|---|---|
| `okhttp.dispatcher.queued` | `queuedCallsCount()` | Số async call đang chờ |
| `okhttp.dispatcher.running` | `runningCallsCount()` | Số call dispatcher đang theo dõi là đang chạy |
| `okhttp.pool.connections` | `connectionCount()` | Số connection được pool theo dõi |
| `okhttp.pool.idle` | `idleConnectionCount()` | Số connection nhàn rỗi |
| HTTP call duration histogram | Instrumentation tại adapter | Thời gian caller chờ kết quả |
| Failure/timeout/cancel counts | Callback/exception/transport | Tỉ lệ lỗi và loại lỗi |
| Admission rejected count | Tầng admission/bulkhead | Số request không được nhận vào hàng đợi |
| Retry attempts | Retry handler | Tải thực tăng do retry |

`ConnectionPool` và `Dispatcher` cung cấp bộ đếm tức thời; không đo chính xác tổng thời gian chờ theo host. Với một số cấu hình, việc đo queueing time cần instrumentation ở tầng tiếp nhận và mốc bắt đầu thực thi của application/transport.

### 11.2. EventListener mô tả các mốc mạng

`EventListener` trong OkHttp hỗ trợ nhiều callback như:

- `callStart`, `callEnd`, `callFailed`.
- `dnsStart` và `dnsEnd`.
- `connectStart` và `connectEnd`.
- `secureConnectStart` và `secureConnectEnd`.
- `connectionAcquired` và `connectionReleased`.
- `requestHeadersStart/End`, `responseHeadersStart/End`.
- `responseBodyStart/End`.

Một call dùng lại connection có thể **không phát sinh** DNS/connect/TLS callback mới. Một logical call có thể có nhiều giai đoạn connect do route fallback. Không suy rằng thiếu event tức là metric bị hỏng.

Ví dụ listener đo tổng thời gian call:

```java
final class TimingEventListener extends EventListener {
    private long startedNanos;

    @Override
    public void callStart(Call call) {
        startedNanos = System.nanoTime();
    }

    @Override
    public void callEnd(Call call) {
        long duration = System.nanoTime() - startedNanos;
        recordDuration("success", duration);
    }

    @Override
    public void callFailed(Call call, IOException failure) {
        long duration = System.nanoTime() - startedNanos;
        recordDuration("failure", duration);
    }

    private void recordDuration(String outcome, long nanos) {
        // Ghi histogram theo service, route template và nhóm outcome.
    }
}

OkHttpClient observed = client.newBuilder()
    .eventListenerFactory(call -> new TimingEventListener())
    .build();
```

Ví dụ lược bỏ import và recorder thực tế. Tạo listener **riêng cho mỗi call** giúp tránh state race trên một listener dùng chung. Dùng `System.nanoTime()` đo duration; không dùng wall clock để đo khoảng thời gian ngắn.

`callStart` được kích hoạt ở vòng đời call nhưng mốc đến `connectStart` không chỉ là thời gian chờ dispatcher: nó còn có thể bao gồm interceptor, route selection, cache lookup hoặc tái sử dụng connection. Để đo chính xác queue delay, xác định rõ ranh giới nhận việc và bắt đầu thực thi theo code của phiên bản OkHttp.

### 11.3. Tracing không được lộ dữ liệu

Khi instrument, nên đặt các thuộc tính có giới hạn cardinality:

- HTTP method.
- Upstream name/hostname được cho phép.
- Route template, ví dụ `/api/items/{id}`.
- HTTP status class.
- Outcome: success/HTTP error/network error/timeout/cancel.
- Retry count và duration.

Không dùng full URL có user ID/query string, token, cookie, request body hoặc trace ID làm metric label. Trace ID dùng để liên kết log/tracing, không tạo một time series cho mỗi request.

## 12. Kiểm thử concurrency và connection reuse

Kiểm thử cần quan sát hành vi thật của HTTP client, không chỉ mock một phương thức trả DTO. OkHttp có MockWebServer để dựng HTTP server cục bộ; package và dependency khác nhau giữa nhánh 4.x và 5.x, nên xem tài liệu tương ứng. Đối với lỗi DNS/TCP/TLS thật, có thể cần fault injection hoặc test network riêng.

### 12.1. Ma trận test

| Kịch bản | Cách tạo điều kiện | Điều cần assert |
|---|---|---|
| 12 async call cùng host, giới hạn per-host = 3 | Server chặn response bằng latch/barrier | Ban đầu tối đa 3 call được phục vụ; các call còn lại queued |
| Hai hostname, global limit nhỏ | Tạo call đồng thời tới hai server | Tổng async running không vượt giới hạn global |
| Sync calls đồng thời | Nhiều thread gọi `execute()` | Giới hạn async không chặn sync; cần kiểm soát bằng semaphore riêng |
| Connection reuse HTTP/1.1 | Hai request tuần tự, đọc và đóng body | Phần lớn trường hợp khỏe mạnh tái sử dụng connection (xác minh qua event/socket phù hợp) |
| Không đóng body | Giữ response đầu tiên mở | Khả năng tái sử dụng/giải phóng connection giảm; cảnh báo leak có thể xảy ra |
| HTTP/2 multiplexing | HTTP/2 test server và request đồng thời | Nhiều stream có thể chia sẻ một connection |
| Slow callback | Callback giữ thread lâu sau headers | Slot dispatcher không được giải phóng tới khi callback kết thúc |
| Queue lớn và callTimeout ngắn | Enqueue nhiều call, server chậm | Một số call timeout/cancel khi vẫn chờ; queue giảm sau cleanup |
| Response body chậm | Server gửi headers sớm, body từng phần | Timeout/body lifecycle và metric phù hợp |
| Cancel call đang queued | Call chưa được cấp slot | Callback nhận lỗi hủy theo policy, call không chạy như request thành công |
| Retry khi 503 | Stub trả 503 trước 200 theo policy của app | Số attempt giới hạn, tổng deadline không bị vượt |
| TLS/DNS/TCP failure | Test server/cấu hình mạng có kiểm soát | Lỗi transport được phân loại, không biến thành HTTP 5xx |

### 12.2. Test không phụ thuộc vào sleep cố định

Một test concurrency đáng tin cậy nên sử dụng `CountDownLatch` hoặc cơ chế barrier để cố định trạng thái call đang chờ. Đừng assert kiểu “sau đúng 100 ms nhất định phải có 3 call” vì CI scheduler, CPU và networking đều dao động.

Ý tưởng test `maxRequestsPerHost`:

1. Tạo dispatcher với `maxRequests=10`, `maxRequestsPerHost=2`.
2. Dựng local HTTP server, giữ hai request đầu ở trạng thái chờ đáp ứng.
3. Enqueue năm request tới cùng hostname.
4. Khi hai request đầu đang được server giữ, xác minh chỉ hai call được bắt đầu, phần còn lại vẫn chờ.
5. Giải phóng response của một call, đóng body và để callback hoàn tất.
6. Kiểm tra request thứ ba được bắt đầu và cuối cùng toàn bộ response được đóng.
7. Đo state từ server request count và dispatcher counters; bảo đảm test luôn có timeout tối đa để không treo CI.

Chú ý: `MockWebServer` ghi nhận request khi network thực sự tới server, nên kết hợp dữ liệu này với dispatcher counters giúp phân biệt queued với running. Để kiểm tra connection reuse, dùng EventListener hoặc thông tin connection ở server; số request thành công không tự chứng minh socket được tái sử dụng.

## 13. Phân tích ba sự cố phổ biến

### 13.1. Hàng đợi tăng nhưng pool chỉ có vài connection

**Quan sát:** `queuedCallsCount()` tăng từ 0 đến hàng nghìn, `connectionCount()` chỉ 1–3. Có thể là HTTP/2 đang multiplexing, hoặc `maxRequestsPerHost` quá thấp, hoặc callback giữ slot quá lâu.

**Chẩn đoán:** xem `maxRequests`, `maxRequestsPerHost`, protocol negotiated, duration của call, số active callback và response body size. Không kết luận pool thiếu socket chỉ từ count thấp.

**Hướng xử lý:** giới hạn admission, xác định downstream capacity; cân nhắc tăng giới hạn per-host sau load test nếu downstream còn headroom. Đưa xử lý CPU nặng ra khỏi dispatcher callback.

### 13.2. Số connection tăng cao và ứng dụng xuất hiện leak warning

**Quan sát:** connection không được giải phóng, số socket tăng cùng traffic; log có thể cảnh báo response body bị bỏ quên.

**Chẩn đoán:** kiểm tra mọi nhánh success/error/exception, đặc biệt các nhánh trả sớm khi HTTP status không thành công. Kiểm tra streaming, interceptor tự đọc body và callback xử lý response.

**Hướng xử lý:** đặt `try-with-resources` tại biên đọc response, tiêu thụ/đóng body đúng cách, tránh giữ reference sang stream quá vòng đời. Không kỳ vọng `evictAll()` sửa lỗi rò connection đang bận.

### 13.3. Đã tăng maxRequests nhưng request vẫn timeout

**Quan sát:** global/per-host limit cao hơn, timeout không giảm hoặc p99 tăng.

**Khả năng:** downstream quá tải, pool/connection chưa phải nút thắt, write/read timeout ở network, nhiều retry, DNS/TLS lỗi hoặc server trả body chậm.

**Hướng xử lý:** kiểm tra EventListener/tracing, xác định connect/TLS/header/body delay và error distribution; điều chỉnh theo capacity thật. Nếu upstream đã bão hòa, tăng concurrency có thể nhân số request chờ và làm service phục hồi chậm hơn.

## 14. Những hiểu lầm cần tránh

1. **“Pool 5 connection nghĩa là chỉ chạy 5 call.”** Sai: đây là giới hạn connection idle, không phải giới hạn active.
2. **“maxRequestsPerHost=5 áp cho cả execute().”** Sai: nó điều phối call bất đồng bộ enqueue; synchronous concurrency cần kiểm soát riêng.
3. **“Thêm thread sẽ tăng throughput vô hạn.”** Sai: băng thông, server capacity, CPU, socket và deadline vẫn hữu hạn.
4. **“HTTP/2 cho phép vô hạn request trên một socket.”** Sai: có giới hạn stream và tài nguyên ở cả client/server.
5. **“Callback đã nhận response nghĩa là call được giải phóng ngay.”** Sai: callback và body lifecycle vẫn quan trọng.
6. **“Chỉ cần tăng maxIdleConnections là hết timeout.”** Sai: đó là tham số giữ connection rảnh.
7. **“Dispatcher queue tự từ chối khi quá nhiều lời gọi.”** Sai: cần admission/backpressure ở tầng ứng dụng.
8. **“Dùng nhiều OkHttpClient mới sẽ cho pool hiệu quả hơn.”** Thường ngược lại: chia pool và dispatcher làm mất lợi ích reuse và gây khó kiểm soát tải.
9. **“EvictAll hủy mọi request đang chạy.”** Sai: chủ yếu loại bỏ idle connection.
10. **“Cancellation chứng minh server chưa thực hiện POST.”** Sai: phải có idempotency/đối soát.

## 15. Checklist trước khi đưa vào production

- [ ] Dùng một hoặc vài `OkHttpClient` dùng chung theo vòng đời ứng dụng có chủ đích.
- [ ] Không tạo client/pool/dispatcher mới trong mỗi request.
- [ ] Phân biệt và đo số `Call`, connection, HTTP/2 stream và thread.
- [ ] `maxRequests`, `maxRequestsPerHost` được chọn theo tải và capacity upstream.
- [ ] Mọi đường gọi `execute()` có giới hạn concurrency riêng nếu cần.
- [ ] Có admission/backpressure để ngăn queue tăng không giới hạn.
- [ ] Tất cả response body đều được đóng ở mọi nhánh, kể cả 4xx/5xx và exception.
- [ ] Các callback ngắn gọn, không chạy tác vụ blocking nặng trên dispatcher thread.
- [ ] Có timeout connect, read, write, call và business deadline phù hợp.
- [ ] Retry có giới hạn và an toàn với idempotency, không nhân tải quá mức.
- [ ] Thu thập queued/running calls, pool idle/total, duration và error metrics.
- [ ] Không đưa URL chứa dữ liệu nhạy cảm, token hay body vào metric/log.
- [ ] Đã test HTTP/1.1, HTTP/2, server chậm, body chậm, cancellation và network failure.
- [ ] Đã kiểm tra hành vi khi concurrency tăng đột biến và khi downstream phục hồi.

## 16. Bài tập tự kiểm tra

1. `ConnectionPool(5, 5, TimeUnit.MINUTES)` thực sự giới hạn điều gì? Một ứng dụng có thể có 20 connection đang bận cùng lúc không?
2. Cùng một host nhận 12 call `enqueue()`, cấu hình global=10 và per-host=3. Ban đầu có bao nhiêu call chạy và bao nhiêu call chờ? Vì sao?
3. Khi dùng HTTP/2, tại sao `connectionCount()` có thể là 1 trong khi nhiều request cùng chạy?
4. Nếu 100 thread gọi `execute()`, `maxRequestsPerHost=5` có bảo vệ upstream khỏi 100 request đồng thời không? Cần thêm lớp nào?
5. Callback đã nhận headers nhưng chạy xử lý JSON rất lớn trong 5 giây. Điều gì xảy ra với dispatcher slot và connection?
6. Khi pool có nhiều idle connection nhưng vẫn có timeout, cần kiểm tra những thành phần nào trước khi tăng `maxIdleConnections`?
7. Vì sao call timeout cần tính cả thời gian chờ dispatcher và retry? Nếu timeout xảy ra với POST, có thể kết luận server chưa ghi dữ liệu không?
8. Thiết kế một test chứng minh per-host limit đang hoạt động mà không dựa vào `Thread.sleep(100)` cố định.
9. Nếu tạo 5 OkHttpClient có 5 dispatcher riêng, mỗi dispatcher `maxRequests=64`, giới hạn toàn tiến trình có còn là 64 call không?
10. Trình bày sự khác nhau giữa `queuedCallsCount()`, `runningCallsCount()`, `connectionCount()` và `idleConnectionCount()`.

## 17. Tài liệu tham khảo

- **OkHttp — dự án nguồn chính thức:** mã nguồn, release, ví dụ và tài liệu theo phiên bản. https://github.com/square/okhttp
- **OkHttp — README chính thức:** nguyên tắc tái sử dụng client, kết nối và cách tích hợp Java/Kotlin. https://github.com/square/okhttp/blob/master/README.md
- **OkHttp — API Dispatcher:** cấu hình `maxRequests`, `maxRequestsPerHost` và theo dõi queued/running calls. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-dispatcher/
- **OkHttp — API ConnectionPool:** giữ kết nối nhàn rỗi, `connectionCount`, `idleConnectionCount` và `evictAll`. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-connection-pool/
- **OkHttp — Connections:** nguyên tắc HTTP/1.1, HTTP/2 và connection reuse. https://square.github.io/okhttp/features/connections/
- **OkHttp — EventListener:** các mốc DNS, connect, TLS, request, response và vòng đời call. https://square.github.io/okhttp/features/events/
- **OkHttp — MockWebServer:** server kiểm thử HTTP và hành vi mạng. https://github.com/square/okhttp/tree/master/mockwebserver3
- **RFC 9113 — HTTP/2:** multiplexing và cơ chế stream. https://www.rfc-editor.org/rfc/rfc9113

**Ghi nhớ:** `ConnectionPool` quyết định *kết nối nào được giữ để tái sử dụng*; `Dispatcher` quyết định *call bất đồng bộ nào được cấp lượt chạy*; ứng dụng còn cần *admission limit, deadline, cleanup và quan sát* để bảo vệ hệ thống tích hợp trước tải cao và lỗi mạng. Các giá trị mặc định và signature chính xác có thể thay đổi theo phiên bản; kiểm tra bản OkHttp mà dự án thực sự sử dụng.
