# `mapConcurrent` với virtual thread: giới hạn đồng thời và thứ tự kết quả

## 1. Mục tiêu và trạng thái của tính năng

Trong học phần **`JAVA_VERSION_JAVA24`**, chương **Stream Gatherers** tập trung vào những phép biến đổi dữ liệu mới, phù hợp để thử nghiệm và triển khai trên JDK hiện đại. Bài này đi sâu vào **`Gatherers.mapConcurrent(int maxConcurrency, Function mapper)`**: chạy các phép biến đổi độc lập bằng **virtual threads**, giới hạn số lần gọi `mapper` đang diễn ra, đồng thời **giữ thứ tự kết quả** của stream có thứ tự đầu vào.

Bạn sẽ biết cách:

- Sử dụng `mapConcurrent` mà không cần tự tạo executor, `Future` hay `parallelStream()`.
- Phân biệt **thực thi đồng thời** với **phát kết quả theo thứ tự nguồn**.
- Chọn `maxConcurrency` dựa trên khả năng chịu tải của dịch vụ và tài nguyên.
- Viết mã an toàn với dữ liệu chia sẻ, hủy tác vụ và ngoại lệ.
- Đánh giá khi nào cách này phù hợp với I/O và khi nào không giúp ích cho tính toán CPU.

**Trạng thái hiện hành:** **JEP 485: Stream Gatherers** được **chuẩn hóa trong Java 24** sau các đợt preview ở Java 22–23. `Stream.gather`, `Gatherers` và `Gatherers.mapConcurrent` là API tiêu chuẩn từ JDK 24, tiếp tục xuất hiện trong tài liệu API của JDK 25–27. **Không cần `--enable-preview`** chỉ để dùng `mapConcurrent` trên JDK 24 trở lên. Điều này khác với những tính năng Java 24 vẫn ở trạng thái preview, chẳng hạn một số cú pháp ngôn ngữ hoặc API được phát hành cùng thời kỳ.

> **Khuyến nghị phiên bản:** Ví dụ dùng đúng API chuẩn từ Java 24 nên tiếp tục có giá trị trên các JDK mới tương thích, đặc biệt JDK 25 LTS. Nếu ứng dụng đồng thời dùng tính năng riêng của phiên bản khác, vẫn cần kiểm tra phiên bản triển khai và cờ tương ứng. Java 24 là bản không LTS; trong vận hành nên dùng bản JDK đang được hỗ trợ phù hợp.

## 2. `mapConcurrent` làm gì?

Chữ ký API trong `java.util.stream.Gatherers`:

```java
public static <T, R> Gatherer<T, ?, R> mapConcurrent(
    int maxConcurrency,
    Function<? super T, ? extends R> mapper
)
```

Một stream đầu vào `T` được biến đổi thành stream đầu ra `R` theo **quan hệ một–một**. Khác `Stream.map` thông thường, `mapper` của `mapConcurrent` có thể được thực thi **đồng thời** trên nhiều phần tử, bằng **virtual threads** do thư viện quản lý.

Các cam kết chính trong Javadoc:

| Thuộc tính | Ý nghĩa thực tế |
| --- | --- |
| `maxConcurrency` | Số lượng tối đa mong muốn cho các lời gọi `mapper` chạy đồng thời trong phép gather này |
| `mapper` | Biến đổi một phần tử `T` thành một kết quả `R`; có thể chứa lời gọi I/O đồng bộ có thời gian chờ |
| Virtual threads | Các phép gọi mapper được thực hiện bằng luồng ảo, phù hợp với nhiều công việc chờ I/O |
| Thứ tự kết quả | Với nguồn **có encounter order**, phần tử kết quả được đưa xuống pipeline theo **thứ tự đầu vào**, dù các mapper hoàn tất không cùng thứ tự |
| Hủy tác vụ | Khi downstream không cần thêm kết quả, các tác vụ đang chạy được **cố gắng hủy ở mức best effort** |
| Ngoại lệ | Nếu kết quả sắp được đẩy xuống downstream nhưng mapper thất bại, ngoại lệ được ném ra theo dạng `RuntimeException` và các tác vụ còn lại được hủy |

**Điều kiện đầu vào:** `maxConcurrency` phải từ **1 trở lên**, nếu không sẽ ném `IllegalArgumentException`; `mapper == null` gây `NullPointerException`. Không có mức mặc định tự động được chọn cho ứng dụng: người gọi phải đưa ra giới hạn phù hợp.

### Cách dùng tối thiểu

```java
import java.util.List;
import java.util.stream.Gatherers;

public class SimpleConcurrentMap {
    public static void main(String[] args) {
        List<String> output = List.of("a", "bb", "ccc")
            .stream()
            .gather(Gatherers.mapConcurrent(3, String::length))
            .map(length -> "Độ dài: " + length)
            .toList();

        System.out.println(output);
    }
}
```

Kết quả:

```text
[Độ dài: 1, Độ dài: 2, Độ dài: 3]
```

Đây là ví dụ minh họa API; **tính độ dài chuỗi quá rẻ** nên chạy đồng thời thường tốn chi phí hơn `stream().map(String::length)`. Lợi ích xuất hiện khi từng mapper cần chờ I/O hoặc công việc có độ trễ đáng kể.

## 3. Vì sao virtual threads phù hợp?

Virtual thread là luồng nhẹ do JVM quản lý, được chuẩn hóa từ **Java 21 (JEP 444)**. Khi một virtual thread chờ I/O thuộc các cơ chế được hỗ trợ, JVM có thể nhả **carrier thread** (platform thread đang thực thi virtual thread) để phục vụ các virtual thread khác.

Với `mapConcurrent`, ý tưởng là **một mapper có thể chờ phản hồi** trong khi mapper khác tiếp tục xử lý. Bạn vẫn có thể viết code đồng bộ, theo luồng xử lý rõ ràng:

```java
List<Result> results = inputs.stream()
    .gather(Gatherers.mapConcurrent(
        8,
        input -> service.fetch(input) // Ví dụ hàm I/O đồng bộ
    ))
    .toList();
```

Ở ví dụ trên `Result`, `inputs` và `service.fetch` đại diện cho kiểu dữ liệu và client trong ứng dụng thực tế; ví dụ chỉ minh họa cách ghép pipeline.

**Không cần `.parallel()`**: khả năng chạy mapper đồng thời đã có trong gatherer, kể cả khi luồng đầu vào gọi `.stream()` bình thường. Ngược lại, `parallelStream().map(...)` thường phân chia công việc vào ForkJoinPool và **không có tham số giới hạn trực tiếp số lời gọi I/O đang chạy như `mapConcurrent`**.

| Phương án | Cách chạy mapper | Kiểm soát mức đồng thời | Giữ thứ tự kết quả khi dùng `toList()` trên nguồn có thứ tự |
| --- | --- | --- | --- |
| `stream().map(fn)` | Tuần tự ở pipeline tuần tự | 1 | Có |
| `parallelStream().map(fn)` | Tách công việc theo cơ chế parallel stream | Gián tiếp qua môi trường thực thi và nguồn dữ liệu | Có |
| `stream().gather(mapConcurrent(n, fn))` | Virtual threads xử lý mapper đồng thời | **`n` được cấu hình trực tiếp** | **Có** |

Lưu ý phân biệt **giới hạn số mapper đang thực thi** với **giới hạn số truy vấn mạng thực tế**: nếu *mỗi mapper tự sinh thêm nhiều công việc bất đồng bộ* rồi trả về sớm, `maxConcurrency` **không** giới hạn tổng số công việc con bên ngoài. Chỉ nên hiểu nó là giới hạn phạm vi mapper do gatherer quản lý.

## 4. Thứ tự hoàn tất khác thứ tự đầu ra

Giả sử dữ liệu nguồn có thứ tự `[A, B, C]`. Công việc A mất 400 ms, B mất 100 ms, C mất 250 ms; cả ba có thể đang hoạt động đồng thời khi giới hạn là 3:

```text
Đầu vào có thứ tự:     A ---------- B ---------- C

Mapper đang chạy:     A [................] hoàn tất muộn
                     B [....]             hoàn tất sớm
                     C [.........]        hoàn tất giữa

Thứ tự hoàn tất có thể là: B, C, A
Thứ tự output theo nguồn: A, B, C
```

`mapConcurrent` cho phép xử lý **đồng thời**, nhưng Javadoc yêu cầu **preserve ordering of the stream**. Do đó:

- `mapper(B)` có thể xong sớm hơn `mapper(A)`.
- Pipeline downstream **không nhận B trước A** nếu nguồn có thứ tự A–B–C.
- Kết quả B hoặc C có thể phải **chờ kết quả A** trước khi được phát ra downstream: một dạng *head-of-line blocking*.
- Kết quả giữ thứ tự **không** có nghĩa các side effect bên trong mapper diễn ra đúng thứ tự.

Nếu đầu vào không có encounter order, chẳng hạn bạn gọi `.unordered()` hoặc nguồn vốn không xác định thứ tự, **không có thứ tự nguồn cụ thể nào để dựa vào**. Nếu ứng dụng đòi kết quả xác định, cung cấp một nguồn có thứ tự hoặc bổ sung khóa thứ tự và sắp xếp chủ động.

### Ví dụ quan sát bằng `Thread.sleep`

Tạo tệp `OrderedConcurrentDemo.java`:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class OrderedConcurrentDemo {
    static String slowWork(int id) {
        long delayMs = (4L - id) * 150;
        try {
            Thread.sleep(delayMs); // Mô phỏng chờ I/O
            System.out.printf(
                "Hoàn tất %d, virtual=%s%n",
                id, Thread.currentThread().isVirtual()
            );
            return "Kết quả " + id;
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Bị ngắt khi xử lý " + id, e);
        }
    }

    public static void main(String[] args) {
        List<String> results = List.of(1, 2, 3)
            .stream()
            .gather(Gatherers.mapConcurrent(3, OrderedConcurrentDemo::slowWork))
            .toList();

        System.out.println("Output: " + results);
    }
}
```

Chạy với **JDK 24 trở lên**:

```bash
java OrderedConcurrentDemo.java
```

Trong điều kiện thường, các dòng `Hoàn tất` có thể xuất hiện theo **3, 2, 1**, và cờ `virtual=true`; **thứ tự log phụ thuộc lập lịch, không nên dựa vào đó để kiểm thử**. Dòng output cuối luôn có cấu trúc:

```text
Output: [Kết quả 1, Kết quả 2, Kết quả 3]
```

Chú ý `Thread.sleep` chỉ mô phỏng độ trễ, không chứng minh hiệu quả thực sự của truy vấn mạng hay database. Nếu chưa có terminal hỗ trợ Java 24+, chạy lại kiểm tra `java --version`.

## 5. `maxConcurrency`: giới hạn đồng thời, không phải tốc độ mỗi giây

Giá trị:

```java
Gatherers.mapConcurrent(4, mapper)
```

diễn đạt: gatherer có thể chạy **tối đa bốn lời gọi mapper đồng thời**. Không có bảo đảm luôn đủ bốn tác vụ; số thực tế còn phụ thuộc độ dài nguồn, độ trễ, tài nguyên, nhu cầu downstream và cách pipeline được đánh giá.

### 5.1. Tác dụng của các mức khác nhau

| Giới hạn | Đặc tính | Khi nào cân nhắc |
| --- | --- | --- |
| `1` | Tối đa một mapper đang chạy tại một thời điểm, kết quả vẫn có thứ tự | Chỉ thử API hoặc khi nguồn dữ liệu, service chỉ cho một truy vấn tại thời điểm |
| `2`–`8` | Một số phép gọi có thể chồng lấp thời gian chờ | Điểm xuất phát để benchmark workload I/O cỡ nhỏ |
| `16`, `32`, … | Có thể tăng throughput nếu tài nguyên và service còn dư | Chỉ tăng dựa trên đo lường, SLA, pool và giới hạn upstream |
| `0` hoặc số âm | **Không hợp lệ** | Ném `IllegalArgumentException` |

**Quan trọng:** `maxConcurrency` **không** phải *rate limit* theo đơn vị yêu cầu/giây. Nếu mỗi mapper trả về rất nhanh, một giới hạn nhỏ vẫn có thể tạo nhiều lời gọi liên tiếp trong một giây. Nếu dịch vụ giới hạn QPS, phải dùng thêm rate limiter hoặc chính sách backoff độc lập.

### 5.2. Tự xác minh giới hạn

Ví dụ dưới đây dùng `AtomicInteger` để đo số mapper đang hoạt động, tránh dùng biến đếm `int` chia sẻ không đồng bộ:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.stream.Gatherers;
import java.util.stream.IntStream;

public class ConcurrencyLimitDemo {
    public static void main(String[] args) {
        int maxConcurrency = 3;
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        List<Integer> results = IntStream.rangeClosed(1, 12)
            .boxed()
            .gather(Gatherers.mapConcurrent(maxConcurrency, id -> {
                int now = active.incrementAndGet();
                peak.accumulateAndGet(now, Math::max);
                try {
                    Thread.sleep(100);
                    return id * 10;
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException("Mapper bị ngắt", e);
                } finally {
                    active.decrementAndGet();
                }
            }))
            .toList();

        System.out.println("Kết quả: " + results);
        System.out.println("Đỉnh đồng thời: " + peak.get());
        if (peak.get() > maxConcurrency) {
            throw new AssertionError("Vượt mức đồng thời đã cấu hình");
        }
    }
}
```

Kết quả phần danh sách **xác định**:

```text
Kết quả: [10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120]
```

`peak` phản ánh lần chạy cụ thể và **không cần phải bằng 3**, nhưng phải **không vượt quá 3** đối với số mapper được đo trong pipeline. Đây là cách kiểm tra độc lập giữa số tác vụ đồng thời và thứ tự của kết quả; biến đo dùng lớp atomic để bảo đảm an toàn luồng.

### 5.3. Giới hạn này không thay thế quản lý tài nguyên

Nếu gọi JDBC, API HTTP hoặc truy cập lưu trữ:

1. Chọn `maxConcurrency` phù hợp với **pool kết nối**, hạn mức API, CPU, RAM và khả năng chịu tải downstream.
2. Đặt **timeout** cho mỗi thao tác I/O; đừng xem số lượng virtual threads nhẹ là lý do cho phép chờ vô hạn.
3. Nếu cần **rate limiting** theo thời gian hoặc retries, thêm chính sách riêng, có giới hạn và điều kiện dừng.
4. Theo dõi độ trễ p95/p99, số yêu cầu lỗi, timeout, mức dùng pool, queue, tài nguyên máy chủ và sự cố downstream.
5. Đo lại sau khi nâng cấp JDK, driver hoặc thay đổi cấu hình service.

Không có một giá trị `maxConcurrency` “tối ưu cho mọi hệ thống”. Chọn giá trị bằng **benchmark thực tế** và giới hạn an toàn của các phụ thuộc.

## 6. Mẫu sử dụng với I/O đồng bộ: HTTP client

Giả sử ứng dụng đã có danh sách URI hợp lệ, được phép truy vấn. Java `HttpClient.send` cung cấp lời gọi **đồng bộ**, phù hợp để minh họa virtual threads khi mỗi lời gọi phải chờ mạng.

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.stream.Gatherers;

public class FetchStatuses {
    static int fetchStatus(HttpClient client, URI uri) {
        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        try {
            return client.send(
                request,
                HttpResponse.BodyHandlers.discarding()
            ).statusCode();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Bị ngắt khi gọi " + uri, e);
        } catch (IOException e) {
            throw new UncheckedIOException("Không truy vấn được " + uri, e);
        }
    }

    public static void main(String[] args) {
        // Chuyển các URL hợp lệ của ứng dụng thành URI và truyền qua args.
        List<URI> uris = java.util.Arrays.stream(args)
            .map(URI::create)
            .toList();

        try (HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build()) {

            List<Integer> statuses = uris.stream()
                .gather(Gatherers.mapConcurrent(
                    8, uri -> fetchStatus(client, uri)
                ))
                .toList();

            System.out.println(statuses);
        }
    }
}
```

Ví dụ **biên dịch được trên JDK 24+**, có thể chạy với các URL mà bạn được phép gọi:

```bash
java FetchStatuses.java https://example.com/ https://www.iana.org/
```

Các mã trạng thái phụ thuộc website và mạng, vì vậy không gán trước kết quả cụ thể. Danh sách `statuses` **giữ vị trí URI đầu vào** khi tất cả thành công. Một URI trả lỗi HTTP (như 404) vẫn tạo kết quả mã trạng thái bình thường; lỗi I/O/timeout mới làm mapper ném ngoại lệ theo cách xử lý ở đây.

Một `HttpClient` được **dùng chung** trong toàn pipeline để tận dụng quản lý kết nối; không khởi tạo client mới cho từng URI. Ví dụ dùng `args` để tránh phụ thuộc URL nội bộ hoặc thông tin xác thực. Trong hệ thống sản xuất, phải thêm chính sách cho HTTP status bất thường, retries có giới hạn, logging và bảo vệ dịch vụ downstream tùy hợp đồng API.

## 7. Ngoại lệ và dừng sớm: phải hiểu rõ giới hạn

### 7.1. Mapper ném ngoại lệ

`mapConcurrent` chấp nhận `Function` thông thường nên **không được khai báo ném checked exception trực tiếp** từ lambda. Với `IOException`, hãy bắt và chuyển thành một dạng không kiểm tra, chẳng hạn `UncheckedIOException`. Với `InterruptedException`, thường nên **khôi phục interrupt flag** rồi ném một runtime exception như trong các ví dụ.

Ví dụ thất bại có chủ ý:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class FailureDemo {
    public static void main(String[] args) {
        try {
            List<Integer> out = List.of(1, 2, 3)
                .stream()
                .gather(Gatherers.mapConcurrent(2, n -> {
                    if (n == 2) {
                        throw new IllegalStateException("Không xử lý được 2");
                    }
                    return n * 10;
                }))
                .toList();
            System.out.println(out);
        } catch (RuntimeException ex) {
            System.err.println("Pipeline thất bại: " + ex);
        }
    }
}
```

Javadoc yêu cầu: nếu một **kết quả sắp được đẩy xuống downstream** tương ứng với mapper đã thất bại, gatherer **ném `RuntimeException`** và cố gắng hủy các tác vụ còn lại. Không nên dựa vào **kiểu lớp exception cụ thể** hoặc chính xác chuỗi `getCause()` qua mọi phiên bản: hãy kiểm thử cách truyền lỗi của ứng dụng bằng phiên bản JDK triển khai.

### 7.2. `limit`, `findFirst` và hủy best effort

```java
var firstTwo = java.util.stream.IntStream.range(0, 1_000)
    .boxed()
    .gather(Gatherers.mapConcurrent(8, n -> load(n)))
    .limit(2)
    .toList();
```

`load(n)` ở đây là thao tác I/O của ứng dụng, giả định trả về một giá trị. Vì gatherer có **tác vụ đang chạy song song**, khi `limit(2)` nhận đủ kết quả thì thư viện **cố gắng hủy** công việc thừa. Tuy nhiên:

- Có thể **nhiều hơn 2 mapper đã được khởi động** trước khi downstream dừng.
- Hủy chỉ là **best effort**; không bảo đảm chặn được yêu cầu đã gửi hoặc hoàn tác side effect.
- Nếu tác vụ bỏ qua interrupt hoặc dịch vụ remote vẫn xử lý, công việc có thể tiếp tục sau khi downstream không cần nữa.
- Không dựa vào short circuit để bảo đảm tính **exactly-once**, rollback hay ngừng ngay các tác vụ có hiệu ứng phụ.

Nếu ứng dụng cần giao dịch, hủy chắc chắn hoặc cô lập lỗi giữa các phần tử, cần thiết kế thêm **idempotency**, timeout, kiểm soát tài nguyên và chiến lược xử lý lỗi rõ ràng.

### 7.3. Muốn thu thập lỗi từng phần tử thay vì fail cả pipeline

Thay vì ném lỗi ra ngoài mapper, có thể trả một **kết quả có kiểu**:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class PerItemResult {
    sealed interface Outcome permits Success, Failure {}
    record Success(int input, int value) implements Outcome {}
    record Failure(int input, String message) implements Outcome {}

    static Outcome transform(int input) {
        try {
            if (input == 3) {
                throw new IllegalArgumentException("Dữ liệu không hợp lệ");
            }
            return new Success(input, input * 10);
        } catch (IllegalArgumentException e) {
            return new Failure(input, e.getMessage());
        }
    }

    public static void main(String[] args) {
        List<Outcome> results = List.of(1, 2, 3, 4).stream()
            .gather(Gatherers.mapConcurrent(2, PerItemResult::transform))
            .toList();
        System.out.println(results);
    }
}
```

Kết quả có thứ tự, gồm `Success` ở vị trí 1, 2, 4 và `Failure` ở vị trí 3. Cách này phù hợp khi **mỗi item có thể thất bại độc lập** và yêu cầu nghiệp vụ là trả kết quả từng item. Chỉ nên bắt những lỗi dự kiến; không biến mọi `Throwable` thành kết quả thành công giả.

## 8. Những bẫy thường gặp trong ứng dụng

### 8.1. Thứ tự của side effect

Vì mapper chạy đồng thời, các lời gọi `System.out.println`, việc ghi cơ sở dữ liệu, gửi message hoặc cập nhật đối tượng bên ngoài có thể xảy ra **khác thứ tự**. `mapConcurrent` chỉ bảo toàn **thứ tự phần tử đưa xuống downstream**.

Nếu bắt buộc ghi dữ liệu theo thứ tự đầu vào, hãy để mapper **tạo kết quả không có side effect cần thứ tự**, sau đó ghi tuần tự từ danh sách đã `toList()` hoặc dùng bước downstream tương ứng với semantics đặt ra.

### 8.2. Trạng thái có thể bị truy cập đồng thời

Không cập nhật trực tiếp một `ArrayList` hoặc `HashMap` dùng chung trong các mapper mà không có cơ chế bảo vệ. Dùng dữ liệu bất biến, trạng thái riêng từng mapper, `AtomicInteger`, `ConcurrentHashMap` hoặc các công cụ đồng bộ phù hợp. Tránh giữ khóa dài quanh I/O vì nó có thể **tuần tự hóa** hoạt động và làm mất lợi ích đồng thời.

Java 24 còn có **JEP 491 — Synchronize Virtual Threads without Pinning**, đã loại bỏ vấn đề pinning phổ biến do virtual threads chặn bên trong `synchronized` trên các JDK hiện đại. Không áp dụng máy móc lời khuyên cũ rằng mọi I/O trong `synchronized` đều gây pinning carrier trên JDK 24+. Tuy nhiên khóa vẫn gây **tranh chấp/đợi tuần tự**, còn các trường hợp native I/O/class initialization cần được đo riêng.

### 8.3. Head-of-line blocking

Nếu item đầu tiên chậm bất thường, các kết quả sớm của item sau vẫn phải **chờ được phát theo thứ tự**. Với pipeline truyền dữ liệu cho người dùng theo thời gian thực, đây có thể là hạn chế quan trọng. Có thể dùng mô hình gửi kết quả kèm ID/sequence và cơ chế nhận bất đồng bộ nếu yêu cầu **thứ tự hoàn tất** thay cho **thứ tự nguồn**. Không nên kỳ vọng `mapConcurrent` tự chuyển thành completion-order API.

### 8.4. Virtual threads không làm phép tính CPU nhanh hơn

Nếu mapper chủ yếu tính toán CPU nặng và không chờ, tài nguyên CPU vẫn bị giới hạn bởi số core. Đo đạc và cân nhắc parallel stream hoặc mô hình thực thi phù hợp với workload tính toán; không mặc định tăng `maxConcurrency` sẽ giảm thời gian. Với công việc I/O, chi phí của thư viện, timeout và dịch vụ đích mới quyết định mức cải thiện.

### 8.5. Quên terminal operation nên pipeline chưa chạy

`gather(...)` là **intermediate operation** nên chỉ khai báo pipeline. Mapper không bắt đầu chạy cho tới khi có terminal operation như `toList()`, `count()` hoặc `findFirst()`. Ngoài ra, các tối ưu của Stream có thể bỏ qua một số bước trong vài trường hợp, nên **không phụ thuộc side effect của mapper** để thực hiện các nghiệp vụ bắt buộc trong mọi pipeline.

### 8.6. `maxConcurrency` có phạm vi cục bộ

Nếu nhiều request đồng thời mỗi request khởi tạo **một pipeline riêng** với `mapConcurrent(8, ...)`, tổng số mapper trên toàn ứng dụng có thể lớn hơn 8. Muốn giới hạn chung trên toàn service, cần kiểm soát **ở cấp ứng dụng/tài nguyên**, chẳng hạn semaphore chung hoặc connection pool cấu hình phù hợp.

## 9. Đo lường và xác minh đúng hành vi

Một quy trình kiểm tra có giá trị khi tích hợp ứng dụng thật:

1. **Kiểm tra tương thích:** dùng `java --version` và `javac --version` để chắc chắn là JDK 24+; compile và chạy ví dụ **không có** `--enable-preview`.
2. **Kiểm tra thứ tự:** truyền `List.of(1, 2, 3, ...)`, tạo các độ trễ khác nhau và xác nhận danh sách kết quả luôn bám thứ tự đầu vào.
3. **Kiểm tra đồng thời:** dùng `AtomicInteger` đếm số mapper đang chạy; đảm bảo giá trị đỉnh không vượt `maxConcurrency`.
4. **Kiểm tra lỗi:** tạo tình huống mapper ném lỗi và xác nhận pipeline phản hồi lỗi/cancel theo hợp đồng của ứng dụng.
5. **Kiểm tra dừng sớm:** đặt `limit` hoặc `findFirst` và đo số mapper đã khởi động; **không** mặc định số đó đúng bằng số kết quả cần lấy.
6. **Benchmark thật:** đo throughput, p95/p99, số kết nối và lỗi theo các mức `maxConcurrency`, đồng thời quan sát hệ thống remote.

**Tránh kết luận sai từ một lần chạy**: log hoàn tất khác thứ tự chỉ là biểu hiện của lập lịch, không phải tiêu chuẩn hiệu năng. Benchmark nên làm nóng hệ thống, lặp đủ lần, và kiểm tra cả hệ thống downstream. Nếu cần xem hiện tượng chặn và lịch chạy, có thể dùng Java Flight Recorder/JDK Mission Control với các event phù hợp.

### Câu hỏi tự kiểm tra

1. Với nguồn `[1,2,3]`, `mapConcurrent(3, fn)` và `fn(3)` hoàn tất trước `fn(1)`, `toList()` có được trả `[3,1,2]` không? **Không:** output vẫn giữ thứ tự đầu vào nếu nguồn có encounter order.
2. `mapConcurrent(5, fn)` có bảo đảm **đúng năm** tác vụ luôn chạy không? **Không:** đó là mức đồng thời tối đa, số thực tế có thể nhỏ hơn.
3. Giới hạn 5 có tương đương **5 yêu cầu HTTP mỗi giây** không? **Không:** đó là hai dạng giới hạn khác nhau.
4. `limit(1)` phía sau gatherer có bảo đảm chỉ duy nhất một mapper được gọi không? **Không:** các mapper khác có thể đã chạy do thực thi đồng thời, cancellation là best effort.
5. Có cần `.parallel()` để `mapConcurrent` dùng virtual threads không? **Không**.
6. Một mapper cần xử lý 2 giây CPU liên tục và không chờ I/O có nhất thiết tăng tốc nhờ virtual threads không? **Không**.
7. API này có phải preview trong JDK 24? **Không:** Stream Gatherers là **tính năng chuẩn từ Java 24 (JEP 485)**.

## 10. Tài liệu tham khảo chính thức

- [Oracle JDK 24 API — `Gatherers.mapConcurrent`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html#mapConcurrent(int,java.util.function.Function)): chữ ký, giới hạn, thứ tự, virtual threads, hủy tác vụ và ngoại lệ.
- [Oracle JDK 26 API — `Gatherers.mapConcurrent`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html#mapConcurrent(int,java.util.function.Function)): kiểm tra API tiếp tục có trên JDK mới.
- [Oracle JDK 27 API — `Gatherers.mapConcurrent`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html#mapConcurrent(int,java.util.function.Function)): xác minh trạng thái và hợp đồng API ở JDK 27.
- [OpenJDK JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485): tính năng được chuẩn hóa trong JDK 24.
- [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): liệt kê Stream Gatherers và JEP 485 trong bản phát hành.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): nền tảng mô hình virtual threads đã chuẩn hóa từ Java 21.
- [OpenJDK JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): cải tiến cơ chế synchronized từ Java 24.
- [Oracle JDK 26 API — `Stream.gather`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Stream.html#gather(java.util.stream.Gatherer)): xác nhận đây là stateful intermediate operation của Stream.

**Ghi nhớ:** `mapConcurrent(n, fn)` cho phép **tối đa `n` mapper thực thi đồng thời trên virtual threads** và **bảo toàn thứ tự kết quả theo nguồn có thứ tự**. Đây là cách đơn giản để tăng mức chồng lấp khi chờ I/O; không phải bảo đảm rate limit, thứ tự side effect hay hủy tác vụ tức thời.
