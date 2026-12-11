# Lời gọi tuần tự, song song và giới hạn fan-out

Khi một HTTP client phải gọi nhiều dịch vụ hoặc nhiều tài nguyên của cùng một dịch vụ, câu hỏi không chỉ là **gọi API nào**, mà còn là **gọi theo thứ tự nào, cho phép bao nhiêu lời gọi cùng lúc và dừng ở đâu khi tải tăng**. Gọi tuần tự dễ hiểu nhưng có thể quá chậm; gọi tất cả song song giảm độ trễ trong điều kiện thuận lợi nhưng có thể làm nghẽn connection pool, thread pool, upstream và chính ứng dụng. **Giới hạn fan-out** là cách đặt ngân sách concurrency cho từng chuỗi thao tác, từng dependency và toàn hệ thống.

Bài thuộc chương **Đồng thời và tải** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client tin cậy từ URI, header, phương thức, response và xác thực tới timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường. Ta sẽ khảo sát JDK `HttpClient`, `CompletableFuture`, Spring `RestClient` và `WebClient`, Reactor, pool/bulkhead, batching, thời hạn tổng và cách thử nghiệm để biết giới hạn đã thật sự bảo vệ hệ thống.

> **Nguyên tắc chính:** Chỉ song song hóa các tác vụ **độc lập**; giới hạn **số request đang in-flight** theo ngân sách được đo; không nhầm số thread, số connection và số logical operations; mỗi retry cũng tiêu tốn concurrency.

Ví dụ lấy Java 17+, Spring Framework 6.1+/WebFlux và Reactor phù hợp. Mọi địa chỉ `*.example` là giả định. Con số concurrency/timeout trong bài nhằm minh họa và **phải được đo lại với workload thực tế**.

## 1. Bài toán: tổng hợp một trang đơn hàng

Một API của Orders cần trả:

- Tồn kho của 12 SKU từ Inventory API.
- Giá của từng SKU từ Pricing API.
- Thông tin giao hàng từ Shipping API, phụ thuộc khối lượng/địa chỉ sau khi có danh sách items.
- Thông tin người dùng từ Customer API, độc lập với kho và giá.

Ví dụ một request:

~~~http
GET /api/orders/order-682/preview HTTP/1.1
Host: orders.example
Authorization: Bearer <access-token>
Accept: application/json
~~~

Nếu với mỗi SKU gọi `GET /api/stocks/{sku}` và `GET /api/prices/{sku}`, một preview có thể kích hoạt **24 HTTP requests đến upstream** chỉ từ hai loại dữ liệu. Nếu đồng thời có 200 users:

\[
200\ \text{preview requests} \times 24\ \text{upstream calls} = 4.800\ \text{HTTP calls}
\]

Đây là **số attempts danh nghĩa**, chưa tính retries, call tới Customer và Shipping, các cache hits, hay việc request được dàn thời gian. Đặt 4.800 upstream calls lên mạng cùng lúc là một quyết định rất khác với chia chúng thành các đợt có giới hạn.

### 1.1. Hai chiều của song song hóa

| Chiều | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Trong một request** (*per-request fan-out*) | Một preview mở 24 HTTP calls | Một user gây nhiều tải |
| **Giữa nhiều requests** (*cross-request concurrency*) | 200 previews cùng khởi chạy | Tổng tải nhân lên dù mỗi preview đã có cap |

Một giới hạn `flatMap(..., 8)` **trong một preview** không bảo đảm toàn bộ 200 previews chỉ có 8 calls tới Inventory; giới hạn lý thuyết có thể là **200 × 8 = 1.600** inner calls nếu tất cả chạy cùng lúc. Cần thêm giới hạn **toàn dependency**.

## 2. Lời gọi tuần tự: một lời gọi xong mới bắt đầu lời gọi kế

Giả sử năm lời gọi độc lập A–E có thời gian lý tưởng sau:

| Call | Thời gian |
| --- | ---: |
| A | 100 ms |
| B | 300 ms |
| C | 900 ms |
| D | 150 ms |
| E | 200 ms |

Nếu gọi tuần tự, không có overhead đáng kể:

\[
T_{\text{sequential}} = 100 + 300 + 900 + 150 + 200 = 1.650\ \text{ms}
\]

~~~text
Thời gian (ms)  0     100        400                           1300   1450   1650
                |-- A --|--- B ---|------------- C -------------|-- D --|-- E --|
~~~

### 2.1. Khi nào tuần tự là chính xác?

- B cần kết quả của A, ví dụ chỉ gọi thanh toán sau khi đã xác nhận reservation.
- Dịch vụ đích yêu cầu thứ tự thao tác hoặc có optimistic concurrency/sequence number.
- Muốn giữ tính dễ kiểm soát cho một tác vụ ít calls và latency thấp.
- Hệ thống đang bảo vệ upstream rất yếu, không có quyền mở thêm concurrency.
- Lời gọi có side effect không được phép thực hiện đồng thời trên cùng resource.

**Tuần tự không đồng nghĩa an toàn tuyệt đối.** Một request tuần tự có thể vẫn bị chậm/hết deadline, mỗi call vẫn có timeout, và hàng trăm callers vẫn khiến server quá tải nếu không có giới hạn toàn cục.

### 2.2. Khi nào tuần tự gây hại?

Nếu A–E thực sự độc lập, 1.650 ms có thể chiếm phần lớn SLA tổng 2 giây. Tăng timeout không sửa được **độ trễ cộng dồn do thiết kế**. Nhưng trước khi song song hóa, cần xác minh rằng các calls **không phụ thuộc nhau**, không tác dụng phụ cùng resource và không vượt quota upstream.

## 3. Song song không giới hạn: nhanh ở quy mô nhỏ, nguy hiểm khi mở rộng

Nếu A–E chạy đồng thời từ thời điểm 0:

\[
T_{\text{parallel}} \approx \max(100,300,900,150,200) = 900\ \text{ms}
\]

~~~text
0 ms:   A |--100--|
        B |------300------|
        C |-------------------------900-------------------------|
        D |---150---|
        E |----200----|
900 ms: Tất cả hoàn tất
~~~

Lý tưởng hóa trên bỏ qua chờ pool, DNS/TCP/TLS, scheduler, mạng, server queue, decode và tranh chấp tài nguyên. Nếu upstream giới hạn 10 concurrent requests, cố mở 1.000 calls không làm tất cả hoàn thành trong 900 ms; nó tạo queue, timeout và có thể làm thời gian thực **tệ hơn** tuần tự.

### 3.1. Một lời gọi nhanh không suy ra toàn bộ fan-out nhanh

Một preview dùng 24 upstream calls chỉ hoàn tất đầy đủ khi tất cả lời gọi **bắt buộc** đã hoàn thành. Độ trễ của tổng hợp dạng “đợi đủ” gần với **maximum** của các calls, nên tail latency càng đáng quan tâm.

Giả sử (chỉ để minh họa) mỗi call thành công độc lập với xác suất 99,5%. Khi cần đủ 24 calls:

\[
P(\text{tất cả thành công}) = 0{,}995^{24} \approx 88{,}7\%
\]

Xác suất độc lập thường **không đúng hoàn toàn trong sự cố thật** vì các calls chia sẻ cùng network, pool, zone hoặc upstream. Khi một dependency lỗi hàng loạt, sự phụ thuộc cùng nguyên nhân làm tỷ lệ thành công của toàn preview còn khó dự đoán hơn. Đừng gộp mọi lỗi thành kết quả giả “giá = 0”.

### 3.2. Không dùng `parallelStream()` làm HTTP client policy

~~~java
// ANTI-PATTERN cho fan-out HTTP tùy ý:
List<StockDto> stocks = skus.parallelStream()
        .map(this::getStockBlocking)
        .toList();
~~~

`parallelStream()` thường dùng common `ForkJoinPool`, vốn không phải pool HTTP chuyên trách; thread bị chặn bởi I/O, khó quota theo upstream và khó kiểm soát deadline, retry và cancellation. Không dùng common pool hoặc `CompletableFuture.supplyAsync(...)` không truyền executor như một cách “giới hạn concurrency” mặc định cho hàng nghìn HTTP calls.

## 4. Song song có giới hạn: một cửa sổ hoạt động

Giả sử giới hạn tối đa **2 calls đang in-flight** cho năm calls A–E của phần 2. Khi một call xong, bắt đầu call kế tiếp ngay:

~~~text
time 0     : A(100) và B(300) bắt đầu
time 100   : A xong -> C(900) bắt đầu, dự kiến xong ở 1000
time 300   : B xong -> D(150) bắt đầu, xong ở 450
time 450   : D xong -> E(200) bắt đầu, xong ở 650
time 650   : Slot thứ hai rảnh
time 1000  : C xong -> toàn bộ hoàn tất
~~~

Kết quả lý tưởng là khoảng **1.000 ms**, chỉ chậm hơn chạy tất cả song song (900 ms) nhưng không bao giờ có quá hai lời gọi đồng thời.

So sánh:

| Chiến lược | Max in-flight trong ví dụ | Thời gian lý tưởng | Đặc tính |
| --- | ---: | ---: | --- |
| Tuần tự | 1 | 1.650 ms | Dễ hiểu, ít áp lực |
| Mở 5 lời gọi ngay | 5 | 900 ms | Nhanh khi upstream đủ sức |
| Giới hạn cửa sổ 2 | 2 | 1.000 ms | Cân bằng latency và tải |
| **Wave/batch 2 có barrier** | 2 | 1.400 ms | Chờ cả đợt; có head-of-line blocking |

Với wave/barrier 2: wave 1 (A,B) mất 300 ms; wave 2 (C,D) mất 900 ms; wave 3 (E) mất 200 ms ⇒ **1.400 ms**. Giá trị chính xác phụ thuộc cách chia công việc và các độ trễ thực tế.

**Điểm tối ưu:** *sliding window/work-conserving scheduler* cho phép slot rảnh lập tức nhận việc kế tiếp; *wave/barrier* chờ cả đợt nên có thể làm slot bị bỏ trống. Với workload nhỏ, wave đơn giản có thể vẫn đủ tốt; với hàng nghìn calls, ưu tiên cơ chế điều phối cửa sổ.

## 5. Biểu diễn quan hệ phụ thuộc bằng DAG

Không nên song song hóa chỉ vì hai dòng code nằm cạnh nhau. Vẽ các quan hệ “phải có A mới gọi được B”:

~~~mermaid
flowchart LR
    U["Nhận yêu cầu preview"] --> A["Tải Customer"]
    U --> B["Tải Inventory (n SKU)"]
    U --> C["Tải Pricing (n SKU)"]
    B --> D["Tính số lượng khả dụng"]
    C --> E["Tính giá"]
    D --> F["Tính Shipping quote"]
    A --> G["Lắp preview"]
    E --> G
    F --> G
~~~

Ở đây:

- Customer, Inventory và Pricing có thể khởi chạy song song vì độc lập.
- Shipping quote phụ thuộc tồn kho/số lượng đã xác định và địa chỉ.
- Việc lắp preview chờ các nhánh **bắt buộc**; nhánh tùy chọn có thể có fallback theo contract.

Độ trễ lý tưởng khi không tranh chấp bằng **chiều dài critical path** của DAG, không chỉ bằng tổng số calls hoặc số threads. Bổ sung concurrency lên một nhánh không nằm trên critical path có thể chẳng cải thiện latency.

### 5.1. Amdahl và phần không song song hóa được

Nếu 30% thời gian là công việc không thể song song và 70% có thể phân bổ trên `N` luồng xử lý độc lập, ước lượng giới hạn tốc độ theo Amdahl:

\[
S(N) \le \frac{1}{0{,}30 + \frac{0{,}70}{N}}
\]

Với `N = 8`, giới hạn lý thuyết khoảng **2,58 lần**, không phải 8 lần. Công thức phù hợp để hình dung phần tuần tự/critical path; HTTP workloads có queue, network, error và upstream capacity nên **không** dùng như lời hứa hiệu năng.

## 6. Phân biệt “concurrency”, “parallelism”, “fan-out” và “throughput”

| Khái niệm | Nghĩa | Ví dụ |
| --- | --- | --- |
| Concurrency | Có nhiều tác vụ cùng ở trạng thái đang thực hiện/chờ | 50 HTTP calls in-flight dù số thread I/O ít |
| Parallelism | Tác vụ thực sự tiến triển đồng thời trên tài nguyên | 8 network connections đang truyền dữ liệu |
| Fan-out | Một logical operation sinh ra nhiều downstream calls | Một preview mở 24 calls |
| In-flight HTTP request | Đã được tạo/gửi, chưa có kết quả cuối | Có thể đang chờ pool, server, body |
| Throughput | Số logical operations hoặc HTTP attempts trên đơn vị thời gian | 100 previews/s |
| Latency | Thời gian của một operation/attempt | p95 preview 1,2 giây |
| Rate limiting | Giới hạn **tần suất khởi tạo** hoặc số requests/giây | 500 calls/giây |
| Bulkhead | Giới hạn **số tác vụ đang chạy đồng thời** và tùy chọn queue | 40 in-flight calls tối đa |
| Connection pool | Quản lý socket/streams được tái sử dụng | 20 TCP connections tới Inventory |

**Concurrency limit và rate limit độc lập.** Một giới hạn 20 in-flight calls có thể cho throughput cao nếu mỗi call chỉ mất 20 ms, hoặc throughput thấp nếu mỗi call mất 2 giây. Một rate limit 500 calls/s vẫn có thể làm in-flight tăng lớn nếu response chậm.

## 7. Little's Law: chọn ngân sách ban đầu theo tải thực tế

Trong trạng thái tương đối ổn định:

\[
L = \lambda W
\]

Với `L` là số calls/operations trung bình trong hệ thống, `λ` là throughput trung bình và `W` là thời gian trung bình của chúng.

Ví dụ Inventory đang nhận 200 calls/giây:

| Thời gian trung bình của một attempt | Lượng calls in-flight trung bình |
| --- | ---: |
| 50 ms | 10 |
| 100 ms | 20 |
| 300 ms | 60 |
| 1 giây | 200 |
| 2 giây | 400 |

Nếu upstream chậm từ 100 ms lên 1 giây mà client vẫn phát **200 calls/giây**, số in-flight có xu hướng tăng từ 20 lên **200** — trước khi tính retries. Tăng max pool lên 200 có thể tiếp tục dồn tải vào upstream, thay vì khắc phục nguyên nhân.

### 7.1. Đừng chọn cap chỉ bằng `λW`

Little's Law là **quan hệ trung bình**, không trực tiếp cho p99, quota của server, số CPU cores hay tỉ lệ connection reuse. Chọn cap cần:

1. Đo latency p50/p95/p99 và error rate ở lưu lượng bình thường.
2. Biết upstream chấp nhận được bao nhiêu in-flight/rate thực tế.
3. Xác định ngân sách theo tenant/instance và số replicas của client.
4. Kiểm soát pending queue và thời gian chờ admission.
5. Thử tải tăng dần, ghi nhận điểm p99/error tăng nhanh.
6. Chừa headroom cho các dependency quan trọng và burst hợp lệ.

Đừng mặc định “số CPU cores × 2” là concurrency cap của HTTP I/O. CPU-heavy tasks và non-blocking network I/O có đặc tính khác nhau.

## 8. JDK HttpClient đồng bộ: viết đúng tuần tự trước

`java.net.http.HttpClient.send(...)` là API **blocking**: thread gọi đợi response theo `BodyHandler` đã chọn. Đoạn sau minh họa đọc từng SKU tuần tự với body JSON kích thước được kiểm soát bởi **hợp đồng API**:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;

record StockDto(String sku, int available) {}

final class SequentialStockReader {
    private final HttpClient http;
    private final ObjectMapper mapper;

    SequentialStockReader(HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    List<StockDto> load(List<String> skus)
            throws IOException, InterruptedException {

        List<StockDto> stocks = new ArrayList<>();
        for (String sku : skus) {
            String encoded = URLEncoder.encode(
                    sku, StandardCharsets.UTF_8);
            HttpRequest request = HttpRequest.newBuilder()
                    .uri(URI.create(
                            "https://inventory.example/api/stocks?sku="
                                    + encoded))
                    .timeout(Duration.ofSeconds(2))
                    .GET()
                    .build();

            HttpResponse<String> response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() != 200) {
                throw new IOException(
                        "Inventory status=" + response.statusCode());
            }

            stocks.add(mapper.readValue(
                    response.body(), StockDto.class));
        }
        return stocks;
    }
}
~~~

`URLEncoder` ở đây dùng cho **query parameter** `sku`, không sử dụng máy móc để mã hóa path segment; ở Spring hãy ưu tiên URI builder. `ObjectMapper` thuộc Jackson và cần dependency thích hợp. Code này giả định JSON nhỏ; `BodyHandlers.ofString()` gom toàn bộ body, nên với upstream không tin cậy cần giới hạn kích thước body bằng lựa chọn handler/decoder có quota.

**Tính chất:** nếu gọi SKU thứ tư thất bại, chỉ ba SKU đầu đã được gọi. Tổng latency gần bằng tổng latency các calls. Caller thread bị giữ bởi `send`; dùng cách này cho vài calls có quan hệ thứ tự thì hợp lý, nhưng không phù hợp nếu muốn 100 calls độc lập cùng nhanh mà vẫn giữ SLA.

## 9. JDK HttpClient bất đồng bộ: CompletableFuture không tự tạo giới hạn

`HttpClient.sendAsync(...)` trả `CompletableFuture<HttpResponse<T>>`; nhiều futures có thể được kết hợp bằng `thenCombine`/`allOf`. Khác biệt quan trọng là **khởi tạo nhiều lời gọi độc lập** mà không chặn caller thread khi đang đợi mạng.

### 9.1. Hai endpoint độc lập với thenCombine

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

record Preview(StockDto stock, PriceDto price) {}
record PriceDto(String sku, long cents) {}

CompletableFuture<StockDto> stockFuture =
        httpClient.sendAsync(
                stockRequest, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> decodeStock(response));

CompletableFuture<PriceDto> priceFuture =
        httpClient.sendAsync(
                priceRequest, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> decodePrice(response));

CompletableFuture<Preview> previewFuture =
        stockFuture.thenCombine(priceFuture, Preview::new);
~~~

`httpClient` là một instance JDK `HttpClient` dùng chung; `stockRequest`/`priceRequest` là các `HttpRequest` đã được chuẩn bị với base URL, headers, timeout và auth phù hợp. `decodeStock`/`decodePrice` là helpers do ứng dụng triển khai, phải kiểm tra status/JSON trước khi trả DTO. Không chặn bên trong `thenApply`: đoạn parse JSON rất lớn hoặc một lời gọi JDBC có thể chiếm executor/callback thread của HTTP client; khi công việc CPU nặng, dùng `thenApplyAsync(..., boundedCpuExecutor)` hoặc thiết kế pipeline riêng.

Hai `sendAsync` được gọi trước khi ghép, nên thường bắt đầu hai HTTP exchanges độc lập; `thenCombine` chỉ tạo `Preview` sau khi **cả hai** futures hoàn tất thành công. Nếu một future lỗi, future tổng hợp bị lỗi; điều đó **không có nghĩa future còn lại đã được hủy ngay**.

### 9.2. Anti-pattern: khởi chạy 50.000 futures cùng lúc

~~~java
// SAI với danh sách lớn hoặc input không có quota.
List<CompletableFuture<HttpResponse<String>>> pending =
        skus.stream()
                .map(sku -> httpClient.sendAsync(
                        stockRequest(sku),
                        HttpResponse.BodyHandlers.ofString()))
                .toList();

CompletableFuture.allOf(
        pending.toArray(CompletableFuture[]::new)).join();
~~~

`CompletableFuture.allOf` **không phải concurrency limiter**. Trước khi `allOf` được gọi, cả 50.000 `sendAsync` đã được gửi hoặc xếp hàng tại HTTP client/transport, khiến socket, HTTP/2 streams, connection queue, buffers và pending callbacks cùng tăng. Không đổi thành `parallelStream()` hoặc “đặt executor 8 threads cho `allOf`” rồi kỳ vọng số HTTP exchanges được giới hạn tự động.

### 9.3. JDK sendAsync theo từng wave nhỏ

Khi cần cách triển khai đơn giản, có thể tạo các **waves** tối đa `cap` calls; đợi cả wave rồi mới bắt đầu wave kế tiếp. Ví dụ self-contained sau dùng các helper cùng class:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class BoundedWaveReader {
    private final HttpClient http;
    private final ObjectMapper mapper;

    BoundedWaveReader(HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    private CompletableFuture<StockDto> fetch(String sku) {
        String encoded = URLEncoder.encode(
                sku, StandardCharsets.UTF_8);
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://inventory.example/api/stocks?sku="
                                + encoded))
                .timeout(Duration.ofSeconds(2))
                .GET()
                .build();

        return http.sendAsync(
                request, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> {
                    if (response.statusCode() != 200) {
                        throw new IllegalStateException(
                                "Inventory status=" + response.statusCode());
                    }
                    try {
                        return mapper.readValue(
                                response.body(), StockDto.class);
                    } catch (IOException parseError) {
                        throw new CompletionException(parseError);
                    }
                });
    }

    List<StockDto> load(
            List<String> skus, int cap, Duration totalDeadline)
            throws InterruptedException, ExecutionException,
                   TimeoutException {

        if (cap < 1 || totalDeadline.isZero()
                || totalDeadline.isNegative()) {
            throw new IllegalArgumentException("Invalid budget");
        }
        long deadlineNanos =
                System.nanoTime() + totalDeadline.toNanos();
        List<StockDto> result = new ArrayList<>(skus.size());

        for (int offset = 0; offset < skus.size(); offset += cap) {
            long remaining = deadlineNanos - System.nanoTime();
            if (remaining <= 0) {
                throw new TimeoutException("Total deadline exceeded");
            }

            int end = Math.min(skus.size(), offset + cap);
            List<CompletableFuture<StockDto>> wave =
                    new ArrayList<>(end - offset);
            for (int i = offset; i < end; i++) {
                wave.add(fetch(skus.get(i)));
            }

            try {
                CompletableFuture.allOf(
                        wave.toArray(CompletableFuture[]::new))
                        .get(remaining, TimeUnit.NANOSECONDS);
                for (CompletableFuture<StockDto> future : wave) {
                    result.add(future.join()); // Đã hoàn tất thành công.
                }
            } catch (InterruptedException interrupted) {
                wave.forEach(future -> future.cancel(true));
                Thread.currentThread().interrupt();
                throw interrupted;
            } catch (ExecutionException | TimeoutException failure) {
                wave.forEach(future -> future.cancel(true));
                throw failure;
            }
        }
        return result;
    }
}
~~~

**Tính chất được bảo đảm bởi cách tạo wave:** một invocation của `load` chỉ khởi tạo tối đa `cap` HTTP calls tại một thời điểm, không spawn toàn bộ calls rồi chờ semaphore. `get(...)` chờ ở **caller thread đồng bộ**; không gọi `load` trên Reactor Netty event loop. `cancel(true)` của JDK `CompletableFuture` là yêu cầu hủy **best effort**, có thể mất thời gian để HTTP client dọn socket/stream và **không bảo đảm server ngừng xử lý**.

**Giới hạn của waves:** một call chậm ở cuối đợt giữ các slots đã rảnh của cùng wave không được chạy việc của wave sau. Cách này đơn giản và hợp với batch nhỏ; một **sliding window** được điều phối theo completion sẽ giảm khoảng trống đó. Nhiều invocations của `load` vẫn có thể chạy đồng thời, do đó cần thêm cap **toàn Inventory**.

### 9.4. Đừng chặn callback bằng join hoặc get

`allOf(...).join()` ở một CLI/batch worker sync có thể chấp nhận khi giới hạn job đã có, nhưng gọi `join/get/block` trong reactive event loop hoặc completion callback thuộc HTTP I/O có thể gây starvation. Thay vì `future.thenApply(v -> anotherFuture.join())`, dùng `thenCompose` để ghép phụ thuộc một cách bất đồng bộ:

~~~java
CompletableFuture<ShippingQuote> shipping =
        stockFuture.thenCompose(stock ->
                shippingAsync(stock.available()));
~~~

`shippingAsync` phải trả `CompletableFuture<ShippingQuote>` và không chặn caller; `ShippingQuote` là DTO ứng dụng. Nếu dùng JDK client mà cần điều phối nhiều HTTP calls mà không có wave barrier, xây bounded asynchronous dispatcher có queue hữu hạn hoặc chọn Reactor `flatMap(..., concurrency)` để giữ window được quản lý theo subscription.

## 10. Blocking RestClient: giới hạn toàn dependency bằng Semaphore

`Spring RestClient`/`RestTemplate` thường là API blocking. Muốn ngăn hàng trăm servlet threads cùng gọi Inventory, có thể đặt **bulkhead** trong gateway, độc lập với connection pool:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.springframework.web.client.RestClient;

public final class InventoryBlockingGateway {
    private final RestClient client;
    private final Semaphore permits = new Semaphore(20);

    public InventoryBlockingGateway(RestClient client) {
        this.client = client;
    }

    public StockDto getStock(String sku) throws InterruptedException {
        if (!permits.tryAcquire(50, TimeUnit.MILLISECONDS)) {
            throw new InventoryBusyException(
                    "Inventory concurrency budget exhausted");
        }
        try {
            StockDto result = client.get()
                    .uri("/api/stocks/{sku}", sku)
                    .retrieve()
                    .body(StockDto.class);
            if (result == null) {
                throw new IllegalStateException("Missing stock body");
            }
            return result;
        } finally {
            permits.release();
        }
    }
}
~~~

`InventoryBusyException` là runtime exception do ứng dụng tự định nghĩa. 20 permits và 50 ms chỉ là ví dụ; `tryAcquire` có thời gian chờ hữu hạn để **từ chối sớm** thay vì treo hàng nghìn threads. `finally` bảo đảm trả permit cả khi HTTP 4xx/5xx, parse lỗi, timeout hoặc `return` sớm. Không gọi `permits.release()` nếu chưa lấy được permit.

Điểm cần suy nghĩ:

- Nếu chỉ tạo một `InventoryBlockingGateway` dùng chung mỗi process, cap áp dụng **cho process đó**. Mười replicas với 20 permits có thể cho **200 concurrent calls**, chưa kể retries/other clients.
- Nếu retry bao quanh `getStock`, permit được lấy và trả **mỗi attempt**; retry cùng lúc có thể làm nhiều công việc mới vào queue. Có thể cân nhắc giữ quota xuyên logical operation tùy policy.
- `tryAcquire(timeout)` là blocking wait; không gọi trên WebFlux event loop. Với reactive pipeline, dùng admission non-blocking.
- Semaphore không giới hạn tốc độ 100 req/s khi upstream phản hồi rất nhanh; cần thêm rate limiting nếu upstream có QPS quota.
- Connection pool 20 sockets và semaphore 20 permits **không đồng nghĩa** mọi request mất đúng một socket trong mọi HTTP protocol; quota đặt ở ranh giới nghiệp vụ, transport vẫn cần timeout/pending queue riêng.

### 10.1. Fixed thread pool không đồng nghĩa bounded queue

~~~java
// Cẩn trọng: chỉ giới hạn threads chạy, không giới hạn tasks đang chờ.
ExecutorService executor = Executors.newFixedThreadPool(20);
for (String sku : hugeSkuList) {
    executor.submit(() -> getStockBlocking(sku));
}
~~~

`Executors.newFixedThreadPool(20)` dùng **hàng chờ không giới hạn thực tế** cho tasks nếu producer tiếp tục submit, có thể làm memory tăng khi số lượng SKU lớn. Cần giới hạn số tasks được accept (bounded queue + rejection policy/admission) hoặc dùng sliding window/lazy source. `ThreadPoolExecutor` với `ArrayBlockingQueue` có thể tạo queue hữu hạn, nhưng cách xử lý rejected task phải nằm trong thiết kế, không được âm thầm mất kết quả.

Đừng giải quyết bằng cách tăng threads vô hạn; mỗi thread blocking chiếm memory/stack và có thể tăng tải upstream.

## 11. Spring WebClient: biểu diễn fan-out bằng Reactor

`WebClient` thường sử dụng non-blocking I/O với Reactor Netty, giúp nhiều requests chờ mạng mà không giữ một thread cho mỗi request. Nhưng **non-blocking không có nghĩa không có quota**: mỗi lời gọi vẫn tiêu tốn socket/stream, buffers, memory, scheduler callbacks và năng lực của upstream.

### 11.1. Hai nhánh độc lập: Mono.zip

~~~java
import java.math.BigDecimal;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record StockDto(String sku, int available) {}
record PriceDto(String sku, BigDecimal amount) {}
record ProductPreview(String sku, int available, BigDecimal price) {}

final class ProductPreviewService {
    private final WebClient inventoryClient;
    private final WebClient pricingClient;

    ProductPreviewService(WebClient inventoryClient, WebClient pricingClient) {
        this.inventoryClient = inventoryClient;
        this.pricingClient = pricingClient;
    }

    Mono<ProductPreview> preview(String sku) {
        Mono<StockDto> stock = inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class);

        Mono<PriceDto> price = pricingClient.get()
                .uri("/api/prices/{sku}", sku)
                .retrieve()
                .bodyToMono(PriceDto.class);

        return Mono.zip(stock, price)
                .map(pair -> new ProductPreview(
                        sku,
                        pair.getT1().available(),
                        pair.getT2().amount()));
    }
}
~~~

Hai HTTP publishers được ghép theo kết quả; khi `Mono.zip` được subscribe, các nguồn thường bắt đầu **độc lập**. `Mono.zip` không chờ thread bằng `block()`. Với Spring WebFlux controller, hãy trả `Mono<ProductPreview>` cho framework, không tự `subscribe()` rồi bỏ kết quả.

Nếu một source là `Mono.empty()`, `zip` có thể hoàn tất rỗng mà không tạo preview; nếu một source lỗi, kết quả thường lỗi và các subscriptions khác có thể bị cancel. Nếu thiếu giá/tồn kho là lỗi dữ liệu, khai báo rõ:

~~~java
Mono<StockDto> requiredStock =
        inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Stock response missing")));
~~~

### 11.2. Nhiều SKU: flatMap với maxConcurrency

~~~java
import java.util.List;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<StockDto> bounded = Flux.fromIterable(skus)
        .flatMap(sku -> inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class), 8);

Mono<List<StockDto>> allStocks = bounded.collectList();
~~~

`flatMap(mapper, 8)` ở đây **giới hạn số inner Publishers đang được subscribe đồng thời trong pipeline này** tối đa 8; với mỗi inner là một WebClient `Mono` cho một HTTP call, đây là **giới hạn per-subscription fan-out**. Chỉ tạo HTTP request của những inner publishers đang được điều phối, thay vì khởi chạy toàn bộ với `allOf` rồi mới tìm cách giới hạn.

**Chú ý:**

- `flatMap` phát kết quả **theo thời điểm có dữ liệu**, không bảo đảm trùng thứ tự `skus`.
- Nếu input dài hoặc response body lớn, `collectList()` gom kết quả vào memory; phải giới hạn số phần tử hoặc stream/paginate.
- `8` không phải giới hạn toàn ứng dụng: mỗi HTTP caller có thể tạo một subscription mới có 8 calls riêng.
- Tham số `prefetch` của `flatMap` kiểm soát demand/buffer của từng inner publisher, **không đồng nghĩa giới hạn HTTP connections toàn cục**.
- Nếu `mapper` tạo ra side effect trước khi trả Publisher (ví dụ tự `subscribe()` hoặc gọi JDBC ngay), `flatMap` không thể kiểm soát tác vụ đã khởi chạy ngoài contract.

### 11.3. Khi cần giữ thứ tự

| Reactor operator | Số inner Publishers đồng thời | Thứ tự kết quả | Khi dùng |
| --- | --- | --- | --- |
| `concatMap(mapper)` | Thường 1 inner đang xử lý | Giữ thứ tự nguồn | Mỗi call phụ thuộc thứ tự, hoặc upstream chỉ cho xử lý tuần tự |
| `flatMap(mapper, cap)` | Tối đa `cap` inner subscriptions | Không bảo đảm thứ tự | Ưu tiên throughput khi item độc lập |
| `flatMapSequential(mapper, cap)` | Tối đa `cap` inner subscriptions | Giữ thứ tự nguồn ở output | Muốn concurrency nhưng output theo input |

~~~java
// Song song tối đa 8 calls, kết quả được xếp theo thứ tự skus.
Mono<List<StockDto>> ordered =
        Flux.fromIterable(skus)
                .flatMapSequential(sku ->
                        inventoryClient.get()
                                .uri("/api/stocks/{sku}", sku)
                                .retrieve()
                                .bodyToMono(StockDto.class), 8)
                .collectList();
~~~

`flatMapSequential` có thể **buffer** kết quả của các calls phía sau nếu item đầu chậm, để giữ thứ tự. Đừng mặc định nó tiết kiệm memory hơn `flatMap`. Nếu phải giữ chỉ số nguồn để sắp xếp hoặc báo lỗi theo SKU, có thể map sang `record IndexedResult(int index, StockDto value)` rồi sort sau khi đã kiểm soát số phần tử.

### 11.4. Tách nhánh phụ thuộc bằng flatMap, không block

~~~java
Mono<ShippingQuote> shipping =
        inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class)
                .flatMap(stock ->
                        shippingService.quote(
                                sku, stock.available()));
~~~

`shippingService.quote(...)` phải trả `Mono<ShippingQuote>` hoặc Publisher tương ứng; không âm thầm gọi JDBC/RestTemplate blocking trong body `flatMap`. Nếu có dependency blocking chưa thể thay, dùng `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` **và giới hạn sức chứa** của dependency đó, không để event loop bị chặn.

## 12. Giới hạn toàn dependency: bulkhead cho các subscriptions độc lập

`flatMap(..., 8)` chỉ giới hạn công việc của **một pipeline**. Để nhiều previews không cộng lại thành hàng nghìn calls, thêm **bulkhead dùng chung** ở gateway Inventory cho mỗi instance:

~~~mermaid
flowchart TD
    A["Request Preview A: flatMap concurrency 8"] --> C["Inventory gateway: shared permits 40"]
    B["Request Preview B: flatMap concurrency 8"] --> C
    D["Request Preview N: flatMap concurrency 8"] --> C
    C --> E["Reactor Netty / HTTP client"]
    E --> F["Pool / HTTP streams"]
    F --> G["Inventory API"]
~~~

Giới hạn per-request vẫn giúp một preview không độc chiếm quá nhiều slots, còn shared permits giới hạn tổng `in-flight` qua **mọi requests đi qua instance gateway**.

### 12.1. Reactor Mono.using: nhận permit khi subscribe, trả trên mọi đường kết thúc

~~~java
import java.util.concurrent.Semaphore;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class ReactiveInventoryBulkhead {
    private final WebClient client;
    private final Semaphore slots = new Semaphore(40);

    public ReactiveInventoryBulkhead(WebClient client) {
        this.client = client;
    }

    public Mono<StockDto> getStockAttempt(String sku) {
        return Mono.using(
                () -> {
                    // Không block Reactor event loop để chờ permit.
                    if (!slots.tryAcquire()) {
                        throw new InventoryBusyException(
                                "Inventory capacity exhausted");
                    }
                    return slots;
                },
                permit -> client.get()
                        .uri("/api/stocks/{sku}", sku)
                        .retrieve()
                        .bodyToMono(StockDto.class),
                Semaphore::release,
                true);
    }
}
~~~

`InventoryBusyException` là runtime exception tự định nghĩa. `Mono.using(resourceSupplier, sourceSupplier, cleanup, eager)` bảo đảm cleanup resource theo lifecycle subscription: complete, error hoặc cancellation. `true` yêu cầu cleanup theo chế độ eager khi terminal signal, hữu ích khi các toán tử phía ngoài có thể retry/resubscribe. **Dùng `tryAcquire()` không chờ** trên event loop; nếu hết permit, trả lỗi có kiểm soát thay vì giữ I/O thread trong `Semaphore.acquire()`.

Lưu ý:

- `slots` phải thuộc **một bean/gateway được chia sẻ**, không tạo mới ở mỗi request handler; nếu mỗi request tạo một Semaphore(40), chẳng giới hạn được toàn instance.
- Đây là cap **per process**, không phải quota phân tán trên tất cả replicas.
- Nếu gọi lại `getStockAttempt` để retry, phải quản lý error filter để tránh retry vô hạn `InventoryBusyException`.
- Cancellation chỉ cố gắng hủy upstream I/O, **không** chứng minh server đã ngừng xử lý. Resource cleanup/permit release không tương đương rollback POST.
- Với xử lý nhiều tenants, có thể thêm quota riêng theo tenant/độ ưu tiên; không chia sẻ một cap lớn khiến một tenant độc chiếm toàn bộ.

### 12.2. Nếu caller muốn chờ quota thì sao?

`tryAcquire()` là **fail-fast**. Nếu sản phẩm chấp nhận một hàng đợi ngắn, thiết kế **asynchronous admission** có queue hữu hạn và thời gian chờ permit rõ ràng, hoặc dùng một bulkhead/reactive resilience library đã hỗ trợ các thao tác đó. Không đặt `Semaphore.acquire()` trực tiếp trong `Mono.defer(...)` khi execution có thể chạy trên event loop, vì nó sẽ **chặn event loop**.

Khi queue đầy hoặc caller vượt deadline, trả lỗi phù hợp với server contract (ví dụ HTTP 429 hoặc 503 khi policy tương ứng), chứ không nuốt lỗi thành dữ liệu thành công. Trên client SDK, hiển thị `DEPENDENCY_BUSY` để workflow có thể backoff/đối soát, không phát retry storm ngay.

### 12.3. Quota theo tenant và distributed replicas

Giả sử có 8 replicas, mỗi replica cho phép 40 in-flight Inventory calls. Tổng cộng có thể lên tới **320 in-flight calls** trong điều kiện phân phối tương đối đều. Muốn upstream chỉ nhận tối đa 150 calls toàn cụm, cần:

- Chia cap theo instance với headroom phù hợp và auto-scaling policy được kiểm soát.
- Hoặc một distributed quota/admission controller đáng tin cậy (có consistency/latency overhead).
- Hoặc quota tại upstream/API gateway, kết hợp rate limit và per-tenant fairness.

Không thiết kế distributed semaphore ngây thơ bằng key Redis hết hạn đơn giản: khi network partition hoặc lease hết thời gian, có thể mất permit hoặc cho hai owners cùng dùng quota. Concurrency limit là biện pháp vận hành, nhưng sai lệch vẫn có thể khiến upstream quá tải.

## 13. Connection pool không phải là giới hạn fan-out logic

HTTP connection pooling giúp tái sử dụng socket, kiểm soát số kết nối và thời gian chờ lấy connection. Nó **không** quyết định:

- Một user được mở bao nhiêu calls tới Inventory.
- Bao nhiêu previews có thể chạy đồng thời.
- Tenant nào được ưu tiên khi upstream quá tải.
- Có được retry POST sau timeout hay không.
- Deadline tính cho một logical operation gồm bao nhiêu attempts.
- Có cho phép 5.000 calls đứng chờ pool trong memory hay không.

### 13.1. Reactor Netty pool với queue hữu hạn

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider connectionProvider =
        ConnectionProvider.builder("inventory-pool")
                .maxConnections(40)
                .pendingAcquireMaxCount(80)
                .pendingAcquireTimeout(Duration.ofMillis(300))
                .maxIdleTime(Duration.ofSeconds(20))
                .build();

HttpClient transport = HttpClient.create(connectionProvider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(2));

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(
                new ReactorClientHttpConnector(transport))
        .build();

// Quản lý ConnectionProvider theo lifecycle ứng dụng,
// không dispose sau mỗi request.
~~~

Ý nghĩa:

- `maxConnections(40)` đặt cap cho **connections trong pool** phù hợp với loại transport/protocol; không tự coi là 40 logical operations toàn ứng dụng.
- `pendingAcquireMaxCount(80)` giới hạn số yêu cầu **đang chờ lấy connection**; không bật queue vô hạn.
- `pendingAcquireTimeout(300 ms)` giúp fail khi chờ pool quá lâu, khác connect/response timeout.
- `responseTimeout(2 s)` áp dụng ở transport theo semantics Reactor Netty, không phải deadline tổng mọi retry/backoff/deserialize.

**HTTP/2 có multiplexing:** một TCP connection có thể chứa nhiều streams tùy client/server/proxy. Vì thế số connections không luôn bằng số HTTP requests in-flight; cần kiểm soát logical concurrency ở gateway và quota streams ở transport/server.

**Chọn giới hạn theo dependency:** pool 40 của Inventory không nhất thiết phù hợp Payment hoặc Shipping. Nếu hai dependencies có TLS, proxy, quota hoặc SLA khác nhau, cấu hình transport/Client riêng để tránh một dependency chiếm hết tài nguyên của dependency khác.

### 13.2. Bốn lớp giới hạn bổ trợ nhau

| Lớp | Bảo vệ cái gì? | Ví dụ |
| --- | --- | --- |
| Per-request fan-out | Một preview không tạo quá nhiều calls | `flatMap(..., 8)` |
| Global/per-tenant bulkhead | Tổng logical calls tới dependency | 40 permits/instance, quota tenant |
| Transport pool/pending | Socket/stream/connection acquisition | Max connections 40, pending 80/300 ms |
| Rate limit/deadline | QPS và thời gian người dùng chờ | 250 QPS và end-to-end 4 s |

Thiếu một lớp có thể khiến các lớp khác thành điểm nghẽn: chỉ dùng pool quota nhưng tạo 100.000 futures sẽ giữ nhiều dữ liệu trong queue; chỉ dùng bulkhead nhưng không có read timeout có thể giữ permit mãi khi server không trả dữ liệu.

## 14. Fan-out và timeout: ngân sách phải áp vào toàn DAG

Giả sử preview có SLA 2,5 giây. Nếu mỗi lời gọi có timeout 2 giây, **không** thể kết luận preview sẽ xong trong 2 giây khi có chuỗi phụ thuộc hoặc retry.

~~~text
T=0 ms       Load Customer/Inventory/Pricing
T=1.500 ms   Inventory hoàn tất
T=1.500 ms   Bắt đầu Shipping do phụ thuộc Inventory
T=3.000 ms   Shipping hoàn tất
T=3.100 ms   Lắp DTO và serialize

SLA đã vượt 2.500 ms dù mỗi call riêng chỉ mất 1.500 ms.
~~~

### 14.1. Per-attempt timeout vs operation deadline

| Cấp | Ví dụ | Phần thời gian bảo vệ |
| --- | --- | --- |
| Connect timeout | 800 ms | TCP connect theo HTTP engine |
| Pool acquire timeout | 300 ms | Chờ connection |
| HTTP response/read timeout | 1,5 s | Chờ response I/O theo engine |
| Per-attempt publisher timeout | 2 s | Một HTTP Publisher |
| Retry backoff | 150–800 ms | Đợi giữa các attempts |
| Logical operation deadline | 2,5 s | Mọi attempts/branches cần thiết và aggregation |

Đặt một deadline ở **ngoài** toàn chuỗi logical operation:

~~~java
Mono<ProductPreview> result =
        previewService.preview(sku)
                .timeout(Duration.ofMillis(2500));
~~~

Nếu đã có retry bên trong `preview`, phép `timeout` này giới hạn **tổng thời gian publisher** kể từ lúc subscribe đến lúc phát tín hiệu cuối, không bảo đảm remote server rollback/cancel tức thì. Nếu cần phân bổ deadline cho từng dependency, tính **thời gian còn lại** trước khi mở một call mới; không cho một nhánh bắt đầu với budget lớn hơn deadline tổng.

### 14.2. Fan-out có retry: số attempts phình lên

Giả sử 200 previews đồng thời, mỗi preview mở 12 calls tới Inventory; nếu mỗi call tối đa 3 attempts, upper bound theo số lần gửi:

\[
200 \times 12 \times 3 = 7.200\ \text{HTTP attempts}
\]

Không có nghĩa 7.200 attempts đồng thời, nhưng khi nhiều calls thất bại cùng lúc, retries có thể dồn thành **retry storm**. Nếu application, SDK, load balancer và service mesh đều retry, các hệ số attempts còn có thể **nhân nhau**.

Đặt retry policy:

- Chỉ retry các lỗi tạm thời **được contract cho phép**, có max attempts, backoff/jitter và deadline chung.
- Retry của GET đọc dữ liệu khác với POST giữ hàng/thanh toán; POST cần idempotency key và đối soát.
- Mọi retry cần đi qua quota dependency, không bypass bulkhead/connection pool.
- Đừng retry `InventoryBusyException` tức thì khi local bulkhead đã đầy; cần backoff hoặc trả lỗi có cấu trúc.
- Có budget cho **retry rate** hoặc tổng attempts nếu upstream đang quá tải.

### 14.3. Hủy các nhánh không còn cần thiết

Khi một nhánh bắt buộc lỗi và preview không thể trả thành công, nên hủy các nhánh đang chờ nếu abstraction hỗ trợ, để giảm tải; nhưng lưu ý:

- Reactor `Mono.zip` có thể cancel các sources khác khi một source lỗi/empty.
- `CompletableFuture.allOf` không tự bảo đảm cancel mọi HTTP exchange còn chạy khi một future lỗi.
- JDK `sendAsync` cancellation là best effort; request có thể đã đến server.
- Các POST có side effect phải được đối soát/idempotency, **không coi cancellation là rollback**.
- Response streaming cần đóng/cancel body để giải phóng pool slot; không chỉ bỏ reference đến future.

Không dùng `onErrorResume(error -> Mono.empty())` trên mọi nhánh rồi cho rằng preview thành công. Trường hợp một SKU không có giá khác với trường hợp Pricing API 503; domain contract phải chỉ rõ nhánh nào optional.

## 15. Tính đúng đắn của kết quả khi fan-out có lỗi từng phần

Một preview với 24 upstream calls có nhiều cách hợp lệ để trả kết quả. Cách chọn phụ thuộc **API contract**, không phụ thuộc việc dùng `CompletableFuture` hay Reactor.

| Chính sách | Khi nên dùng | Nếu một trong 24 calls lỗi |
| --- | --- | --- |
| **All-or-nothing** | Giá/tồn kho bắt buộc đủ để đặt hàng | Trả lỗi toàn preview, hủy các branches không cần thiết |
| **Partial result có khai báo** | Trang gợi ý/analytics có dữ liệu không bắt buộc | Trả phần thành công và liệt kê phần thiếu cùng nguyên nhân |
| **Fail-fast** | Lỗi của một nhánh làm mọi kết quả vô giá trị | Dừng sớm, giảm tải phần còn lại |
| **Wait-all / collect errors** | Cần báo cáo đầy đủ trạng thái batch | Chờ mọi call đã được nhận, thống kê lỗi, vẫn có deadline |
| **Fallback được phép** | Có cache tin cậy và giới hạn độ cũ | Dùng dữ liệu đã kiểm chứng, đánh dấu stale rõ ràng |

### 15.1. Không biến lỗi upstream thành một DTO thành công

~~~java
// ANTI-PATTERN: trả zero stock khi Inventory timeout/503.
Mono<StockDto> unsafe = inventoryClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class)
        .onErrorReturn(new StockDto(sku, 0));
~~~

`0` giờ có thể bị hiểu là “thực sự hết hàng” dù nguyên nhân là network failure. Điều này làm sai quyết định nghiệp vụ; với checkout/payment càng nguy hiểm. Nên dùng một mô hình trạng thái có phân loại rõ:

~~~java
sealed interface StockOutcome
        permits StockAvailable, StockUnavailable {}

record StockAvailable(StockDto value) implements StockOutcome {}
record StockUnavailable(String sku, String errorClass)
        implements StockOutcome {}

Mono<StockOutcome> outcome =
        inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class)
                .<StockOutcome>map(StockAvailable::new)
                .onErrorResume(error -> Mono.just(
                        new StockUnavailable(
                                sku, classifySafely(error))));
~~~

`classifySafely(error)` là helper do ứng dụng tự triển khai để chuyển exception thành một **mã lỗi giới hạn** (ví dụ `TIMEOUT`/`UNAVAILABLE`/`INVALID_RESPONSE`), không chứa raw token, URL query hay nội dung response nhạy cảm. Cách này phù hợp khi preview được phép trả **partial results**; không dùng cho thao tác cần tất cả dữ liệu chính xác trước khi commit.

### 15.2. Wait-all không tự động xảy ra với zip/allOf

- `Mono.zip` mặc định có thể terminate/cancel các nhánh khác ngay khi một source lỗi; nó không tự tạo một báo cáo đầy đủ lỗi của mọi nhánh.
- `CompletableFuture.allOf` báo lỗi nếu một thành phần lỗi; không tự cancel các HTTP exchanges còn chạy và cần xem thời điểm hoàn tất cụ thể.
- `Flux.flatMapDelayError`/các toán tử delay-error có thể đợi các inner Publishers được xử lý rồi mới phát lỗi tổng, nhưng chúng có thêm buffering/cost và phải giới hạn concurrency.
- Để report kết quả **từng SKU**, map mỗi call thành `Outcome` có tag SKU/index rồi tập hợp; tách “không tìm thấy SKU” với “không gọi được Inventory”.

Với `POST` có side effects, không đồng nghĩa partial retry được phép gửi lại toàn batch. Nếu một số items đã commit, cần idempotency key/batch operation ID và một API đối soát theo từng item; **“retry all failed batch”** dễ thực hiện lại cả những công việc đã thành công.

## 16. Giảm fan-out ngay từ thiết kế API: batching và data locality

Giới hạn concurrency là một biện pháp bảo vệ, nhưng **không phải cách duy nhất**. Đôi khi giải pháp tốt nhất là **giảm số HTTP calls**.

### 16.1. N+1 HTTP calls

Một danh sách 100 SKUs nếu gọi mỗi SKU:

~~~http
GET /api/stocks/SKU-1 HTTP/1.1
GET /api/stocks/SKU-2 HTTP/1.1
...
GET /api/stocks/SKU-100 HTTP/1.1
~~~

Sẽ tạo 100 attempts, 100 lần request routing/auth/headers, nhiều lần acquire connection và response parse. Nếu Inventory hỗ trợ batch endpoint:

~~~http
POST /api/stocks/search HTTP/1.1
Content-Type: application/json
Accept: application/json

{"skus":["SKU-1","SKU-2","SKU-3"]}
~~~

Server có thể trả danh sách kết quả cho ba SKU bằng **một** round trip. POST ở đây dùng để **truy vấn** theo contract, không mặc định có tác dụng phụ; tuy nhiên client/proxy vẫn phải đối chiếu retry semantics của endpoint. Cách giảm số request thường cải thiện độ trễ, overhead và độ tin cậy hơn việc mở 100 calls đồng thời.

### 16.2. Batch cũng cần giới hạn

Một request chứa 100.000 SKU có thể làm server tốn nhiều memory, parse chậm và giữ connection quá lâu. Tách thành các batches có max items/max bytes:

~~~java
// Ví dụ ý tưởng: API batch cho tối đa 50 SKU/request.
int batchSize = 50;
for (int start = 0; start < skus.size(); start += batchSize) {
    int end = Math.min(skus.size(), start + batchSize);
    List<String> batch = skus.subList(start, end);
    submitBatch(batch);
}
~~~

`submitBatch(batch)` là hàm ứng dụng; nếu nó chỉ gửi mọi batch ngay rồi bỏ qua giới hạn thì vẫn có **unbounded fan-out theo batch**. Cần chạy số batches đồng thời hữu hạn (ví dụ tối đa 4), và có total items/bytes quota. Với response kiểu “một số SKU không có”, API phải có **per-item error contract** thay vì chỉ trả 200 nhưng bỏ mất items.

### 16.3. Cache, prefetch và data locality

| Kỹ thuật | Lợi ích | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Caching TTL ngắn | Ít calls tới upstream cho dữ liệu đọc nhiều | Stale data, invalidation, tenant isolation |
| Conditional GET/ETag | Có thể giảm body/transfer khi chưa thay đổi | Vẫn có network round trip nếu chưa có local cache |
| Batch endpoint | Giảm số HTTP exchanges | Body/response lớn, per-item partial errors |
| Đồng bộ dữ liệu qua event/outbox | Tính preview từ read model gần ứng dụng | Eventual consistency và reconciliation |
| Prefetch có dự báo | Che bớt latency cho nhu cầu sắp tới | Tăng tải vô ích, cache warming không giới hạn |
| Thay remote call bằng local compute | Loại round trip | Phải giữ đúng business contract và version dữ liệu |

Không cache số lượng tồn kho hoặc giá theo SKU giữa các tenants/users nếu cùng SKU có giá/quyền xem khác nhau. Đối với reservation/payment, **cache GET** không thay thế concurrency control và idempotency của thao tác ghi.

## 17. Queueing, overload và cơ chế từ chối sớm

Khi lưu lượng đến nhanh hơn khả năng xử lý lâu dài, một hàng đợi **dài vô hạn** không giải quyết vấn đề, chỉ hoãn thất bại và làm caller chờ lâu hơn.

~~~mermaid
flowchart TD
    A["Rất nhiều requests đến"] --> B{"Admission / per-tenant quota"}
    B -->|"Còn chỗ"| C["Bounded queue / bulkhead"]
    B -->|"Hết ngân sách"| D["Fail fast / 429 hoặc 503 theo contract"]
    C --> E{"Đủ permit trước deadline?"}
    E -->|Có| F["HTTP transport với pool hữu hạn"]
    E -->|Không| D
    F --> G["Upstream"]
    G --> H["Completion/error/cancel -> release"]
~~~

### 17.1. Hàng đợi và concurrency có những giới hạn riêng

- `maxInFlight`: số calls thực sự được phép thực thi.
- `maxQueued`: số callers/tasks được phép đợi.
- `queueWaitTimeout`: chờ suất tối đa bao lâu.
- `maxRequestItems`: một caller có thể yêu cầu bao nhiêu SKU.
- `overallDeadline`: thời gian tối đa của logical operation từ trước admission tới response.

Nếu `maxInFlight = 20`, `maxQueued = 80` và downstream chậm 3 giây, dù queue chỉ 80 tasks, nhiều requests sẽ vượt SLA trước khi đến lượt. Khi năng lực upstream giảm, một hệ thống có SLO nghiêm thường **giảm tiếp nhận tải**, không cố giữ mọi requests trong RAM.

### 17.2. Có nên đặt fairness theo tenant?

Giả sử tenant A gửi 500 previews, tenant B chỉ gửi 5 nhưng cùng chia một bulkhead 40. Nếu queue được xử lý FIFO toàn cục, B có thể bị giữ sau phần lớn công việc A, ảnh hưởng SLO:

- Có thể áp dụng quota theo tenant kết hợp quota chung.
- Có thể dùng weighted fair queueing với tenant/priorities đã xác thực.
- Tránh caller tự khai một priority cao bằng header không kiểm chứng.
- Theo dõi starvation, queue wait p95 và lượng requests bị reject theo quota.

Quy tắc fairness phải được thiết kế ở lớp gateway/admission. HTTP connection pool thường **không** tự hiểu tenant hay độ ưu tiên nghiệp vụ.

### 17.3. Circuit breaker không thay bulkhead

Circuit breaker đánh giá trạng thái **lỗi/latency** của dependency và có thể mở mạch để fail fast khi upstream gặp sự cố. Bulkhead giới hạn **số công việc đồng thời**, kể cả upstream vẫn đang hoạt động bình thường.

| Cơ chế | Câu hỏi mà nó trả lời |
| --- | --- |
| Bulkhead | “Có còn chỗ để gửi thêm một HTTP attempt không?” |
| Rate limiter | “Tốc độ lời gọi có vượt quota mỗi giây không?” |
| Circuit breaker | “Có nên thử tiếp khi dependency đang lỗi nhiều không?” |
| Timeout/deadline | “Operation này còn bao nhiêu thời gian?” |
| Retry | “Có an toàn và đáng thử lại không?” |

Một kiến trúc tin cậy thường cần **phối hợp** các cơ chế trên, không thay cái này bằng cái khác.

## 18. Observability: đo đúng logical operation lẫn từng HTTP attempt

Nếu chỉ theo dõi tổng thời gian của `preview()`, rất khó biết chậm do số fan-out quá lớn, chờ pool, server hay việc deserialize JSON. Nên phân tách:

| Metric / dấu hiệu | Đơn vị / nhãn | Dùng để |
| --- | --- | --- |
| `preview.duration` p50/p95/p99 | operation type, outcome | Đánh giá SLA người dùng |
| `preview.fanout.count` | số inner HTTP calls/operation | Phát hiện N+1 hoặc batch quá lớn |
| `inventory.inflight` | gauge theo dependency | Quan sát bulkhead active |
| `inventory.admission.rejected` | counter theo reason/tenant tier | Theo dõi số callers bị fail fast |
| `inventory.admission.wait` | timer | Xác định queue wait |
| `inventory.http.attempts` | count theo route template/status group | Phân biệt retry vs một operation |
| `inventory.http.latency` | per attempt | Xem upstream/transport chậm |
| Pool active/idle/pending | connection provider / HC5 | Chẩn đoán pool saturation |
| HTTP connect/read/pool timeout | error type | Phân biệt nơi tiêu tốn thời gian |
| Client worker/executor queue | số tasks queued/running | Phát hiện thread pool saturation |
| Retry count/backoff time | operation type/dependency | Nhận biết retry amplification |
| Cancelled/aborted calls | count theo cause | Kiểm tra cleanup khi fail-fast/deadline |
| Upstream HTTP 429/503 | status group | Dấu hiệu vượt năng lực hoặc rate limit |
| Body size/codec failures | bytes/exception category | Phát hiện OOM/buffering/JSON lỗi |

### 18.1. Không đưa SKU và URL thô vào metric labels

Ví dụ nhãn metric nên dùng:

~~~json
{
  "dependency": "inventory",
  "method": "GET",
  "route": "/api/stocks/{sku}",
  "outcome": "TIMEOUT",
  "retry": "attempt-2"
}
~~~

`SKU-42`, bearer token, email, customer ID và full URL query không nên làm label có cardinality cao hoặc dễ lộ dữ liệu. Trace có thể liên kết logical operation và HTTP attempts qua span IDs được quản lý, nhưng mỗi HTTP attempt cần giữ riêng status và thời gian.

### 18.2. Những câu hỏi dashboard phải trả lời

1. Bao nhiêu previews đồng thời? Fan-out trung bình/p99 mỗi preview là bao nhiêu?
2. Khi p99 tăng, phần tăng nằm ở chờ admission, pool, network, upstream hay decode?
3. Có bao nhiêu attempts thực sự được gửi cho mỗi logical operation? Retry nào đã khuếch đại tải?
4. Các quota per-request/global/tenant có đang reject đúng thay vì xếp queue vô hạn?
5. Upstream trả 429/503 tăng trước hay sau khi client tăng concurrency?
6. Sau khi một nhánh lỗi, số HTTP calls còn chạy có giảm/cancel thích hợp không?
7. Độ lệch latency của từng dependency ảnh hưởng critical path bao nhiêu?

Không nhìn một chỉ số “tăng throughput” rồi kết luận thay đổi đã tốt; phải đo kèm p95/p99, error rate, upstream health và memory.

## 19. Bảo mật và context propagation khi nhiều nhánh chạy đồng thời

Một preview gồm 24 HTTP calls có thể tạo nhiều request cùng mang `Authorization`, correlation/tracing headers và tenant scope. Song song hóa không được làm trộn dữ liệu hoặc quyền truy cập giữa các callers.

### 19.1. Không lưu “token hiện tại” trong singleton HTTP client

~~~java
// ANTI-PATTERN: mutable field dùng chung giữa nhiều callers.
class BadGateway {
    private String currentAccessToken;

    void prepare(String token) {
        currentAccessToken = token;
    }

    // Các calls song song có thể lấy token của user khác.
}
~~~

Thay vào đó, truyền token/reference đến đúng request hoặc dùng token provider theo authorization context đã xác thực. Nếu `WebClient` có filter tự gắn token, filter phải lấy token **của subscription/current reactive context**, không lưu mutable field “người dùng cuối cùng”.

~~~java
Mono<StockDto> stock = inventoryClient.get()
        .uri("/api/stocks/{sku}", sku)
        .headers(headers ->
                headers.setBearerAuth(accessToken))
        .retrieve()
        .bodyToMono(StockDto.class);
~~~

Ví dụ dùng biến `accessToken` từ request context đã được kiểm tra; không được log nó khi một branch fail. Với service-to-service auth, token có thể thuộc service account và refresh theo provider, nhưng scope/trust boundary vẫn phải rõ.

### 19.2. ThreadLocal và Reactor Context

`CompletableFuture` callbacks có thể chạy trên executor khác; `WebClient` reactive pipeline chuyển từ event loop sang worker scheduler. Do đó `ThreadLocal` của servlet/request thread không **tự động** được truyền đầy đủ qua mọi đoạn code.

Ở Reactor, có thể truyền metadata theo subscription:

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<StockDto> securedStock = Mono.deferContextual(context -> {
    String traceId = context.get("traceId");
    return inventoryClient.get()
            .uri("/api/stocks/{sku}", sku)
            .header("X-Correlation-ID", traceId)
            .retrieve()
            .bodyToMono(StockDto.class);
}).contextWrite(Context.of("traceId", "trace-order-682"));
~~~

Hằng `trace-order-682` là dữ liệu minh họa; production phải dùng tracing/instrumentation phù hợp và kiểm soát việc liên kết context với identity. Không sử dụng correlation ID làm idempotency key cho toàn bộ 24 calls có tác dụng phụ.

### 19.3. Fan-out và SSRF

Đừng nhận một danh sách URL bất kỳ từ user rồi `flatMap(url -> webClient.get().uri(url))`, vì mỗi user có thể khiến ứng dụng mở hàng trăm kết nối tới host nội bộ, metadata endpoint hoặc hệ thống không được phép (SSRF).

- Cố định `baseUrl` và allowlist scheme/host/port cho từng dependency.
- Encode path/query bằng URI builder; không nối chuỗi URL trực tiếp với input chưa kiểm soát.
- Cấm/giới hạn redirect sang host lạ, đặc biệt khi có bearer token.
- Giới hạn số SKU, độ dài SKU, kích thước batch và số calls mỗi caller.
- Tách TLS/proxy/mTLS policy theo upstream; xác minh server certificate/hostname.
- Giới hạn retries và fan-out của caller không được xác thực để tránh biến ứng dụng thành một hệ thống phát tải ngoài ý muốn.

## 20. Kiểm thử: chứng minh concurrency cap, không chỉ thời gian chạy

Một unit test gọi một mock method trả ngay 200 **không chứng minh** giới hạn đang hoạt động khi upstream chậm. Kiểm thử cần bao gồm **thời gian overlap thực tế, số requests đồng thời, network errors, cancellation và pool pressure**.

### 20.1. Unit test Reactor: đo max inner Publishers đồng thời

Ví dụ JUnit 5 cùng `reactor-test`:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class FanOutLimitTest {
    @Test
    void flatMapNeverOpensMoreThanFourInnerPublishers() {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        Flux<Integer> result = Flux.range(1, 30)
                .flatMap(value -> Mono.defer(() -> {
                    int inFlight = active.incrementAndGet();
                    peak.accumulateAndGet(inFlight, Math::max);

                    // Giả lập I/O non-blocking có độ trễ.
                    return Mono.delay(Duration.ofMillis(30))
                            .map(ignored -> value)
                            .doOnSuccess(done -> active.decrementAndGet());
                }), 4);

        StepVerifier.create(result)
                .expectNextCount(30)
                .verifyComplete();

        assertTrue(peak.get() <= 4);
        assertEquals(0, active.get());
    }
}
~~~

Test dùng `Mono.delay` để mô phỏng I/O; số active tăng khi **inner Mono được subscribe** và giảm khi tín hiệu thành công xuất hiện. `doOnSuccess` trong ví dụ đặt giảm count trước khi Mono phát tiếp, tránh đếm nhầm do cleanup `doFinally` chạy sau khi downstream nhận tín hiệu và có thể subscribe item kế tiếp. Test này chứng minh **giới hạn của Reactor operator ở một subscription**, chưa chứng minh HTTP engine/connection pool hay quota toàn application.

Thử thay `flatMap(..., 4)` thành một tác vụ tự `subscribe()` bên trong mapper: test chỉ đếm các outer publishers sẽ không đo được các tác vụ đã bị tách khỏi lifecycle. Vì vậy bài học luôn yêu cầu **không tự subscribe thủ công trong mapper**.

### 20.2. Integration test WebClient và MockWebServer

Ví dụ có thể dùng OkHttp **MockWebServer 4.x**, JUnit 5, Spring WebFlux và `reactor-test`. Server mock có thể delay khi đang xử lý request, trong khi WebClient fan-out tối đa 3:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertEquals;

class InventoryFanOutHttpTest {
    record StockDto(String sku, int available) {}

    @Test
    void webClientFanOutIsBounded() throws Exception {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();
        MockWebServer server = new MockWebServer();

        server.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request)
                    throws InterruptedException {

                int count = active.incrementAndGet();
                peak.accumulateAndGet(count, Math::max);
                try {
                    // Chỉ chặn thread của MOCK SERVER, không chặn WebFlux.
                    Thread.sleep(80);
                    return new MockResponse()
                            .setResponseCode(200)
                            .setHeader(
                                    "Content-Type", "application/json")
                            .setBody(
                                    "{\"sku\":\"SKU-42\",\"available\":7}");
                } finally {
                    active.decrementAndGet();
                }
            }
        });
        server.start();

        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Flux<StockDto> result = Flux.range(1, 18)
                    .flatMap(i -> client.get()
                            .uri("/api/stocks/{sku}", "SKU-" + i)
                            .retrieve()
                            .bodyToMono(StockDto.class), 3);

            StepVerifier.create(result)
                    .expectNextCount(18)
                    .verifyComplete();

            assertTrue(peak.get() <= 3);
            assertEquals(18, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Đây là bài test kiểm tra **một reactive pipeline** qua HTTP thực. Mỗi response được tạo với SKU cố định nhằm đơn giản hóa phép đo concurrency, không xác minh mapping đúng từng SKU; test production nên assert request path/response correlation và status/error handling. `MockWebServer` có version/package khác trong OkHttp 5.x; dùng dependency tương thích thay vì copy package 4.x sang 5.x.

Với HTTP/2, backend mock và transport cần cấu hình protocol thích hợp; số connections không đồng nghĩa số streams. Thời gian `Thread.sleep(80)` ở phía mock server không chứng minh tất cả production services đều phản hồi như vậy, chỉ tạo điều kiện để **đo số requests chồng lên nhau**.

### 20.3. Test quota toàn dependency qua nhiều pipelines

Một test `flatMap(...,3)` chưa đủ. Tạo đồng thời 20 previews, mỗi preview có 10 SKUs; nếu mỗi preview tự có concurrency 3, lý thuyết có thể có 60 HTTP attempts đồng thời. Gắn cả 20 previews qua **cùng một ReactiveInventoryBulkhead** với 10 permits, rồi assert:

1. Tổng request đang active tại mock HTTP server không vượt khoảng 10 (nếu mỗi permit bao đúng một call).
2. Call vượt quota trả lỗi `InventoryBusyException` có phân loại, không nằm chờ vô hạn.
3. Khi response hoàn thành/timeout/cancel, permit được trả; một preview mới vẫn gọi được.
4. Mọi tenant được kiểm soát quota đã thiết kế, không có token/context trộn giữa calls.
5. Không có retry tự động ngay lập tức gây lỗi `InventoryBusyException` lặp hàng nghìn lần.

Nếu muốn các calls dư thừa **chờ** thay vì fail-fast, test cả `maxQueued`/`queueWaitTimeout` và tổng deadline. Test phải đo **total in-flight toàn gateway**, không chỉ xem `connectionCount()` của HTTP pool.

### 20.4. Ma trận failure và tải

| Kịch bản | Cách mô phỏng | Tiêu chí nghiệm thu |
| --- | --- | --- |
| 5 calls độc lập, latency khác nhau | Delay A–E như phần 2 | So tuần tự/song song/window; bounded cap đúng |
| Một SKU HTTP 404 | Mock server trả 404 | Theo contract: item missing, không nuốt thành 503 |
| Pricing HTTP 503 | Chỉ Pricing bị lỗi | Preview fail/partial theo contract, không tự trả giá 0 |
| 429 của Inventory | Rate-limit response | Backoff, quota, không retry vô hạn |
| Connect timeout | Network test drop SYN | Deadline và cleanup đúng |
| Read timeout giữa body | Delay body/chunks | Close/cancel, không giữ pool permit |
| HTTP 200 JSON hỏng | Response malformed | Decoder error, phân biệt transport |
| 100.000 SKUs | Input lớn hoặc generator | Max items, queue/batch/backpressure có giới hạn |
| 20 previews đồng thời | Nhiều publishers | Shared bulkhead thực sự áp dụng toàn instance |
| Global cap đầy | Giữ upstream delay | Fail-fast/queue bounded, không block event loop |
| Pool cap nhỏ hơn bulkhead | Pool 2, permits 10 | Pending acquisition có giới hạn/timeout |
| Retries xảy ra trong load | 503 rồi 200 | Total attempts có cap và deadline |
| Fail-fast khi một branch lỗi | Một source lỗi ngay | Hủy/cleanup các nhánh không còn cần |
| POST commit rồi reset | Fault injection server | Idempotency, không tạo tác dụng phụ trùng |
| HTTP/2 multiplex | Nhiều streams trên một connection | Giới hạn logical calls, không dựa socket count |
| Shutdown lúc còn in-flight | Dừng gateway/HTTP engine | Không leak/cancel sai, cleanup theo policy |
| Tenant lớn chiếm quota | Hai tenants tải lệch nhau | Không để tenant nhỏ starvation ngoài contract |

### 20.5. Virtual time và transport thật

`StepVerifier.withVirtualTime(...)` có thể test toán tử `delay`/`timeout` khi tất cả schedulers liên quan được tạo trong phạm vi virtual-time test. Nhưng **virtual time không tạo network thật, DNS, TCP/TLS hoặc pool acquisition**. Các timeout của Reactor Netty và behavior socket cần integration test với mock HTTP server hoặc network fault injection.

Không khẳng định deadline chính xác từng millisecond trên CI vì scheduling, GC và hệ điều hành biến động. Dùng khoảng dung sai, kiểm tra đúng error category và tổng số attempts, và test deterministic ở mức state machine bất cứ khi nào có thể.

## 21. Anti-pattern và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mở một HTTP call cho mỗi SKU không có cap | Hàng nghìn pending calls, upstream quá tải | Batch endpoint, per-request concurrency |
| Dùng `CompletableFuture.allOf` để “giới hạn” | `allOf` chỉ đợi, không điều tiết số requests đã start | Bounded window/scheduler hoặc Reactor `flatMap(..., cap)` |
| `parallelStream()` cho blocking HTTP I/O | Common pool bị chặn, khó quota | Bounded executor/gateway và rate policy rõ ràng |
| `Executors.newFixedThreadPool(20)` rồi submit 1 triệu tasks | Worker cap 20 nhưng queue có thể không giới hạn | Bounded queue và admission/rejection |
| Chỉ dùng `flatMap(...,8)`, không có global cap | N user × 8 vẫn quá tải | Shared bulkhead per dependency/tenant |
| Chỉ chỉnh maxConnections của HTTP pool | Logical calls vẫn xếp hàng vô hạn | Pool + bulkhead + bounded pending acquisition |
| Coi 1 socket HTTP/2 = 1 request | Sai với multiplexing | Đo streams/in-flight, không chỉ sockets |
| Gọi `block()` trong WebFlux event loop | Reactor lỗi hoặc I/O threads bị giữ | Trả `Mono`/`Flux`, ghép bất đồng bộ |
| Gọi JDBC trong `map` của WebClient | Chặn event loop dù không gọi `block()` | Reactive driver hoặc boundedElastic có quota |
| Dùng `Semaphore.acquire()` trong reactive callback | Chặn event loop khi hết permit | Non-blocking `tryAcquire` hoặc async admission |
| Quên release semaphore khi parser ném exception | Slot bị leak, throughput suy giảm theo thời gian | `finally` hoặc reactive resource cleanup |
| Retry bypass bulkhead | Retry storm nhân tải và chờ pool | Mọi attempt đi qua quota, max attempts/deadline |
| Retry POST sau timeout mà không có key | Trùng reservation/payment | Idempotency key + server contract/reconciliation |
| Dùng `timeout` riêng mỗi attempt rồi không có deadline tổng | 3 attempts có thể kéo dài nhiều lần SLA | Deadline bao trùm toàn chain |
| Biến mọi 503/timeout thành stock=0 | Dữ liệu giả thành kết quả nghiệp vụ | Outcome typed, fail/partial rõ |
| Dùng `flatMapSequential` và tưởng không buffer | Kết quả đến sau bị giữ vì item đầu chậm | Đo memory, chọn thứ tự output đúng nhu cầu |
| Chỉ test với mock trả ngay 200 | Không tái hiện overlap, queue, cancellation | Delayed HTTP server + load/fault tests |
| Tăng cap vì p95 giảm ở tải thấp | p99/429/503 có thể tăng ở tải cao | Test nhiều mức tải và theo dõi upstream |
| Không giới hạn số SKU/batch từ caller | Một user có thể tạo lượng công việc lớn | Per-user request size/bytes/item quotas |
| Dùng full SKU/URL làm metric label | Cardinality cao và có thể lộ dữ liệu | Dependency/route template/status group |
| Chia sẻ token mutable giữa futures | Credential race/leak xuyên users | Per-call token hoặc đúng reactive/security context |
| Mở fan-out tới URL do user cung cấp | SSRF, quét host nội bộ và khuếch đại tải | Base URL cố định, allowlist và URI builder |
| Đóng HTTP client/connection pool sau mỗi request | Mất reuse, tăng TCP/TLS handshake | Client/pool dùng chung theo vòng đời app |
| Sau một branch fail vẫn để các calls không cần chạy | Lãng phí quota, giữ socket/buffers | Cancel/cleanup theo contract; lưu ý side effects |

### Checklist code review nhanh

Trước khi triển khai fan-out mới, trả lời:

1. Calls nào **thực sự độc lập**? Đã biểu diễn DAG/critical path chưa?
2. Mỗi logical operation sinh bao nhiêu HTTP calls khi không có cache? Có batch endpoint không?
3. Có cap **mỗi request**, **toàn dependency** và theo tenant không? Các caps có phù hợp số replicas?
4. Có queue hữu hạn và admission wait timeout, hay đang để task/futures vô hạn?
5. HTTP connection pool có lease/pending timeout; body có được đóng/hủy trên đường lỗi?
6. Mọi attempts, cả retries, có đi qua cùng quota và deadline không?
7. Retry POST có dựa trên idempotency server contract không?
8. Khi một branch lỗi, kết quả trả về là fail-fast/partial/wait-all theo quy tắc nào?
9. Có thể hủy nguồn còn lại và cleanup resource không?
10. Test có dùng upstream chậm/bị cắt, đo peak in-flight và logical p99 không?
11. Headers chứa token/tracing có theo đúng caller dù futures chạy trên threads khác nhau không?
12. Metrics có phân biệt số logical operations với HTTP attempts và không chứa dữ liệu nhạy cảm không?

## 22. Bài thực hành: Order Preview với ba mức fan-out

**Đề bài:** xây một `OrderPreviewService` nhận danh sách từ **1 đến 60 SKU**. Mỗi SKU cần kết quả của Inventory và Pricing; Shipping phụ thuộc danh sách items đã xác nhận; Customer độc lập. Phần dữ liệu này dùng **GET** trên các API đọc. Sau đó thử thêm `POST /reservations` như một bước **ghi riêng**, không đưa vào batch preview nếu không có contract.

### 22.1. Yêu cầu đầu vào

- Mỗi SKU có định dạng hợp lệ, tối đa 60 items/preview, không chấp nhận URL tùy ý.
- Inventory/Pricing có URI template, bearer token, connect/response timeout và HTTP engine được cấu hình.
- Có tối thiểu 3 upstream dependencies, mỗi dependency được giả lập độ trễ và lỗi 429/503.
- Có tổng SLA 2,5 giây cho preview, không tạo kết quả giả khi dữ liệu bắt buộc thiếu.
- Có khả năng chọn partial-result policy cho **phần hiển thị tùy chọn**, nhưng giữ rõ cờ stale/error.

### 22.2. Chặng A — Tuần tự

Viết version 1 gọi:

~~~text
for sku in skus:
    stock = getStock(sku)
    price = getPrice(sku)
    addProduct(sku, stock, price)
shipping = getShipping(items)
customer = getCustomer()
return preview
~~~

Đây là **pseudocode**. Đo thời gian với 3, 12, 60 SKUs; ghi p50/p95 và số calls thực sự. Kiểm tra tổng latency cộng dồn và lỗi ở SKU thứ 8 làm các SKU sau không được gọi.

### 22.3. Chặng B — Song song không giới hạn (môi trường test cô lập)

Chỉ trong bài lab có quota test, tạo tất cả requests đồng thời bằng `sendAsync` hoặc `flatMap` không đặt cap cụ thể. Ghi:

- Thời gian đến lần đầu completion.
- Peak in-flight HTTP calls.
- Pool active/pending, HTTP 429/503, heap và queue wait.
- Tỉ lệ thành công đủ dữ liệu cho preview.

**Không chạy bước này trên production upstream**. Nếu upstream test bị quá tải, dừng thử nghiệm và giảm concurrency; mục đích là nhìn thấy đường cong saturation, không phải cố phá dịch vụ.

### 22.4. Chặng C — Bounded sliding window và global bulkhead

Cấu hình giả định:

~~~yaml
integration:
  preview:
    max-skus: 60
    total-deadline-ms: 2500
  inventory:
    per-preview-fan-out: 6
    max-inflight-per-instance: 24
    max-queued: 48
    queue-wait-ms: 100
  pricing:
    per-preview-fan-out: 6
    max-inflight-per-instance: 16
    max-queued: 32
    queue-wait-ms: 100
~~~

Đây là YAML **cấu hình ứng dụng minh họa**, không phải property chuẩn của Spring Boot/Spring Cloud; người học phải tự tạo `@ConfigurationProperties` hoặc binding tương ứng và triển khai chính sách. Các con số chỉ là điểm khởi đầu để đo, không có nghĩa Inventory luôn nên cap 24 hoặc Pricing nên cap 16.

Triển khai:

1. Mỗi preview có `flatMap(...,6)` cho Inventory và Pricing.
2. Shared gateway có quota toàn instance riêng của Inventory/Pricing; không chặn Reactor I/O thread.
3. Admission queue hữu hạn hoặc fail-fast; kết quả khi thiếu quota phải có error contract.
4. Các HTTP attempts có connect/read/pool timeout và toàn preview có deadline 2,5 giây.
5. Customer có thể chạy song song với hai nhánh; Shipping chỉ bắt đầu khi dữ liệu phụ thuộc đã sẵn sàng.
6. Khi một nhánh bắt buộc lỗi, cancel/cleanup nhánh không còn cần; không tự retry vô hạn.
7. Với dữ liệu không bắt buộc, xây `PartialPreview` có danh sách warnings/error codes thay vì giá trị giả.

### 22.5. Thực nghiệm so sánh

Đo cùng request patterns và upstream latency profile cho từng version:

| Kịch bản | Tuần tự | Song song không cap (lab) | Bounded fan-out | Điều cần giải thích |
| --- | --- | --- | --- | --- |
| 3 SKU, upstream 50 ms | *(đo)* | *(đo)* | *(đo)* | Overhead scheduling có đáng kể? |
| 12 SKU, upstream 150 ms | *(đo)* | *(đo)* | *(đo)* | Critical path thay đổi ra sao? |
| 60 SKU, upstream 300 ms | *(đo)* | *(đo)* | *(đo)* | Pool pending và p99 |
| 60 SKU, Inventory chậm 2 s | *(đo)* | *(đo)* | *(đo)* | Cap và deadline bảo vệ tài nguyên? |
| 200 previews cùng lúc | *(đo)* | *(đo)* | *(đo)* | Per-preview cap vs global cap |
| Inventory 503, 20% calls | *(đo)* | *(đo)* | *(đo)* | Retry count và load amplification |
| Pricing 429 toàn bộ | *(đo)* | *(đo)* | *(đo)* | Rate limit/backoff/partial policy |
| Một branch bị reset | *(đo)* | *(đo)* | *(đo)* | Cancel, cleanup và pool slot release |
| 60 SKU nhưng batch API hỗ trợ | *(đo)* | *(đo)* | *(đo)* | Có nên giảm fan-out trước khi tăng cap? |

Trong mỗi ô, ghi ít nhất **p50/p95/p99, throughput, error rate, peak in-flight, pending pool và attempts/preview**. Đừng chỉ ghi “tổng thời gian lần chạy duy nhất” vì kết quả chịu ảnh hưởng JIT/GC/network và có thể không đại diện tải thực.

### 22.6. Tiêu chí nghiệm thu

Một hệ thống đạt yêu cầu khi:

- Có sơ đồ DAG thể hiện dependency và critical path.
- Không có logical preview vượt max SKU hay không gian URI được phép.
- Peak in-flight per-preview và per-dependency nằm trong quota đã thiết kế khi có nhiều callers.
- Hàng đợi admission và HTTP pool hữu hạn, timeout/rejection không giữ resource vô thời hạn.
- End-to-end deadline được thực thi; timeout/cancel đúng scope.
- HTTP retries không vượt ngân sách hoặc phát lại POST thiếu idempotency.
- Lỗi 404, 429, 503, malformed JSON, reset có kết quả đúng contract; không biến thành dữ liệu giả.
- Các nhánh lỗi release permit/socket/response body khi không còn được sử dụng.
- Cùng cấu hình có thể giải thích p95/p99 và cách cap ảnh hưởng upstream error rate.
- Các controls bảo mật, bearer token/tenant context, logging và metrics không rò rỉ thông tin nhạy cảm.

## 23. Câu hỏi tự kiểm tra

1. Điều kiện nào cần thỏa để hai HTTP calls có thể chạy song song mà không đổi kết quả nghiệp vụ?
2. Với A–E 100/300/900/150/200 ms, tổng thời gian tuần tự và parallel lý tưởng là bao nhiêu?
3. Với cap = 2 và **sliding window**, thời gian A–E lý tưởng là bao nhiêu? Khác wave/barrier 2 ra sao?
4. Vì sao tăng concurrency từ 2 lên 100 có thể **tăng** p99 khi upstream không đủ capacity?
5. Một preview mở 24 calls, 200 previews đồng thời: số attempts danh nghĩa là bao nhiêu trước retries?
6. `CompletableFuture.allOf` có tự giới hạn requests đã được start không?
7. `thenCombine` khác `thenCompose` ở quan hệ độc lập/phụ thuộc như thế nào?
8. Vì sao `parallelStream()` thường không phù hợp cho nhiều HTTP blocking calls?
9. `Executors.newFixedThreadPool(20)` có giới hạn số tasks đang chờ trong queue không?
10. JDK `sendAsync` cancellation có bảo đảm server ngừng xử lý và rollback POST không?
11. `Mono.zip` xử lý source rỗng/lỗi như thế nào; có tự thu thập tất cả branch errors không?
12. Reactor `flatMap(mapper, 8)` giới hạn điều gì và **không** giới hạn điều gì?
13. `flatMapSequential` khác `flatMap` ở thứ tự output, memory buffer như thế nào?
14. `concatMap` có phù hợp khi cần xử lý từng item theo thứ tự không?
15. Vì sao 100 previews cùng `flatMap(...,8)` vẫn có thể gây 800 HTTP calls đồng thời?
16. Bulkhead dùng chung per process khác connection pool limit và rate limit ra sao?
17. Vì sao không được gọi `Semaphore.acquire()` trong reactive event loop?
18. `Mono.using(...)` bảo vệ trường hợp lỗi/cancel nào của một permit?
19. Với 8 replicas, mỗi replica có 40 permits, tổng in-flight tối đa danh nghĩa là bao nhiêu?
20. HTTP/2 multiplexing ảnh hưởng cách diễn giải số connection thế nào?
21. Little's Law `L = λW` dùng để ước lượng điều gì và vì sao không quyết định trực tiếp p99/cap?
22. Giới hạn per-attempt timeout có bảo đảm deadline của toàn DAG không?
23. Nếu 12 calls/preview, 200 previews, 3 attempts/call, upper bound số HTTP attempts là bao nhiêu?
24. Nên phân biệt 429/503 với “SKU hết hàng” trong partial results ra sao?
25. Vì sao cùng một `Idempotency-Key` không tự bảo vệ POST nếu upstream không hỗ trợ contract?
26. Batch endpoint cải thiện gì so với N+1 HTTP calls, và nó cần quota body/batch như thế nào?
27. Khi một branch fail-fast, vì sao phải cancel các calls không còn cần nhưng không khẳng định server rollback?
28. Những metric nào cần để xác định tăng cap đã giúp latency hay chỉ đẩy tải qua upstream?
29. Vì sao `ConnectionProvider.maxConnections(40)` không đủ làm global fan-out budget của HTTP/2?
30. Có thể chứng minh giới hạn concurrency chỉ bằng test mock trả ngay 200 không? Cần đo thêm gì?
31. Vì sao `ThreadLocal` chứa token có thể sai khi nhiều futures chuyển executor?
32. Fan-out tới một URL do caller cung cấp có rủi ro bảo mật nào?

## 24. Tài liệu tham khảo chính thức

- [JDK 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `send()`, `sendAsync()`, tái sử dụng client và cancellation best effort.
- [JDK 21 — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `thenCombine`, `thenCompose`, `allOf` và completion/cancellation.
- [JDK 21 — Semaphore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Semaphore.html): permit acquisition, release và fairness.
- [JDK 21 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker count, bounded queue, rejection policy.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): HTTP requests với reactive publishers.
- [Spring Framework — WebClient synchronous use](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-synchronous.html): kết hợp nhiều HTTP calls trước khi block ở biên đồng bộ phù hợp.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `flatMap`, `flatMapSequential`, `concatMap` và giới hạn concurrency.
- [Project Reactor — Mono API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html): `zip`, `using` và cleanup trên terminal/cancel.
- [Project Reactor — Schedulers](https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html): event loop/`boundedElastic` cho nguồn blocking không thể tránh.
- [Reactor Netty — HTTP Client reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection pool, pending acquisition, timeout và metrics.
- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods và idempotency cho retry.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead): semaphore/thread-pool bulkheads cho dependency, cần đối chiếu Reactor integration version.

**Kết luận:** Gọi tuần tự là phù hợp khi có dependency hoặc cần giữ thứ tự, còn gọi song song giúp giảm latency trên các nhánh độc lập. Nhưng **unbounded fan-out không phải tối ưu hóa miễn phí**: nó có thể biến một request của người dùng thành hàng trăm pending HTTP calls, khuếch đại lỗi và làm cạn pool/upstream. Thiết kế tin cậy cần **DAG rõ, per-request concurrency, shared bulkhead, queue hữu hạn, deadline tổng, retry có ngân sách, quản lý HTTP connection và quan sát toàn chuỗi**. Đo tải thực tế để điều chỉnh cap; giảm số remote calls bằng batching/cache khi có thể, và luôn bảo vệ tính đúng đắn nghiệp vụ của các thao tác ghi.
