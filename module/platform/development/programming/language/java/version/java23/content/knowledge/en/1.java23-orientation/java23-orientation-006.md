# Quan hệ giữa Stream, Gatherer, ScopedValue và tác vụ đồng thời

## 1. Bốn khái niệm, bốn vai trò trong ứng dụng Java hiện đại

Một dịch vụ Java thường nhận yêu cầu, gắn thông tin **request/tenant/trace**, truy xuất nhiều nguồn dữ liệu, rồi chuẩn hóa và tổng hợp kết quả. Những thao tác này có vẻ là một “pipeline” duy nhất, nhưng thực ra có **hai bài toán độc lập**:

- **Dữ liệu đi qua những phép biến đổi nào?** `Stream` và `Gatherer` giúp mô tả *luồng phần tử* và các phép biến đổi (lọc, ánh xạ, nhóm cửa sổ, cộng dồn, biến đổi đồng thời).
- **Công việc thực thi trên thread nào, ngữ cảnh thuộc ai và khi nào kết thúc?** `ScopedValue` giúp truyền **ngữ cảnh đọc** theo phạm vi thực thi; **virtual threads** cung cấp threads nhẹ cho các tác vụ chờ I/O; **structured concurrency** nhóm **các tác vụ con có vòng đời liên quan** vào một phạm vi có quản lý kết quả, lỗi và hủy.

Không có cơ chế nào tự động thay thế tất cả các cơ chế còn lại. `Stream` **không phải thread pool**; `Gatherer` **không phải một scheduler tổng quát**; `ScopedValue` **không làm tác vụ chạy song song**; và mở nhiều virtual threads **không tự động tạo cấu trúc cha–con, truyền ngữ cảnh hay chính sách hủy đúng**.

Bài **“Quan hệ giữa Stream, Gatherer, ScopedValue và tác vụ đồng thời”** thuộc chương **Định hướng Java 23** trong module **JAVA_VERSION_JAVA23**. Theo mô tả module, chúng ta khảo sát các hướng cải tiến được giới thiệu quanh **Java 23** nhưng **chỉ sử dụng những cách làm vẫn áp dụng trên Java hiện đại**, phân biệt tính năng đã ổn định với preview đang tiếp tục thay đổi. Không đề xuất sao chép nguyên API preview Java 23 vào ứng dụng JDK 27.

> **Tình trạng xác minh đến 29/11/2026:** Ở **JDK 23**, `Stream Gatherers` là **preview lần 2 — JEP 473**, `Scoped Values` là **preview lần 3 — JEP 481**, và `Structured Concurrency` là **preview lần 3 — JEP 480**. Hiện nay, **Stream Gatherers đã chính thức từ JDK 24 — JEP 485**, **Scoped Values đã chính thức từ JDK 25 — JEP 506**. **Structured Concurrency vẫn là preview lần 7 trong JDK 27 — JEP 533**, cần `--enable-preview` cho mã sử dụng nó. **Virtual threads đã chính thức từ JDK 21 — JEP 444**. Những mốc này quyết định cách chọn API, flags và phiên bản ví dụ.

**Sau bài học, bạn có thể:**

1. Mô tả đúng sự khác nhau giữa **dữ liệu** (`Stream/Gatherer`) và **ngữ cảnh/vòng đời thực thi** (`ScopedValue`, structured tasks).
2. Biết khi nào dùng `map/filter/collect`, các `Gatherers` dựng sẵn, `mapConcurrent` hoặc `StructuredTaskScope`.
3. Truyền request context **một chiều và có giới hạn thời gian**, không lạm dụng `ThreadLocal` hoặc biến toàn cục mutable.
4. Hiểu chính xác **cơ chế kế thừa ScopedValue** trong tác vụ con có cấu trúc, và vì sao **không được tự giả định** áp dụng cho mọi executor hoặc worker của `mapConcurrent`.
5. Xây dựng pipeline **chạy được trên JDK 25+ không preview**, và demo riêng **StructuredTaskScope của JDK 27 preview**.
6. Thiết kế thử nghiệm về thứ tự, exception, cancellation, throughput, giới hạn đồng thời và latency tail.

Nguồn nền: [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html), [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html), [JEP 473](https://openjdk.org/jeps/473), [JEP 481](https://openjdk.org/jeps/481), [JEP 480](https://openjdk.org/jeps/480).

## 2. Một sơ đồ để tránh nhầm tầng dữ liệu với tầng tác vụ

```mermaid
flowchart TB
    A[HTTP / message / batch request] --> B[Bind RequestContext bằng ScopedValue]
    B --> C{Có nhiều I/O độc lập?}
    C -->|Có: có quan hệ cha-con| D[StructuredTaskScope: fork -> join -> close]
    C -->|Không| E[Chạy tuần tự hoặc một tác vụ]
    D --> F[Thu kết quả đã hoàn thành]
    E --> F
    F --> G[Stream: filter / map / sort]
    G --> H[Gatherer: window / scan / fold]
    H --> I[Đầu ra hoặc aggregate]
    G --> J[mapConcurrent: biến đổi nhiều phần tử bằng virtual threads]
    J --> H
    B -. ScopedValue truyền vào subtasks do StructuredTaskScope tạo .-> D
```

**Phân lớp bằng câu hỏi:**

| Câu hỏi | Công cụ nên nghĩ tới | Công cụ **không tự giải quyết** |
| --- | --- | --- |
| Cần lọc, chuyển kiểu, gom hoặc tính toán trên các phần tử? | `Stream` | Không tự quản lý lifecycle một nhóm I/O tasks |
| Cần tạo cửa sổ, tổng tiền chạy, phép biến đổi trung gian có trạng thái? | `Stream.gather(Gatherers...)` | Không tự xác thực user hoặc đặt deadline cho cả request |
| Cần chạy một **hàm độc lập trên từng phần tử** bằng tối đa N virtual threads? | `Gatherers.mapConcurrent(N, mapper)` | Không cung cấp cây công việc, chính sách task-group và tự động bảo đảm context propagation |
| Cần một request context chỉ có hiệu lực trong dynamic scope? | `ScopedValue` | Không tạo threads, không tự chặn kẻ tấn công truy cập dữ liệu |
| Cần fork hai service calls và hủy tác vụ còn lại khi một tác vụ lỗi? | `StructuredTaskScope` với chính sách phù hợp | Vẫn là **preview** trên JDK 27; cần mã tương ứng đúng release |
| Cần mở một tác vụ blocking I/O độc lập bằng thread nhẹ? | Virtual thread/executor | Không tự kế thừa mọi `ScopedValue` của caller hoặc có structured lifecycle |

Một pipeline hợp lệ có thể **không cần** `StructuredTaskScope` nếu nó chỉ xử lý danh sách trong bộ nhớ, và **không cần** `Gatherers.mapConcurrent` nếu chỉ thực hiện tính toán nhanh theo thứ tự. Dùng thêm cơ chế chỉ khi có nhu cầu cụ thể.

## 3. Bảng vòng đời API: Java 23 so với JDK hiện nay

| Thành phần | Trạng thái **Java 23** | Mốc chính thức/thay đổi tiếp | Trạng thái **JDK 27** | Cách áp dụng hiện nay |
| --- | --- | --- | --- | --- |
| `java.util.stream.Stream`, `map/filter/collect` | **Ổn định** từ Java 8 | Vẫn tiếp tục phát triển | **Ổn định** | Dùng mặc định cho biến đổi dữ liệu phù hợp |
| `Stream.gather`, `Gatherer`, `Gatherers` | **Preview lần 2**, JEP 473 | **Chính thức JDK 24**, JEP 485 | **Ổn định**, không preview | Dùng từ JDK 24+ |
| `ScopedValue` | **Preview lần 3**, JEP 481 | **Chính thức JDK 25**, JEP 506 | **Ổn định**, API `where(...).run/call` | Dùng từ JDK 25+ để truyền ngữ cảnh đọc |
| `StructuredTaskScope` | **Preview lần 3**, JEP 480 | Thay đổi đáng kể API qua những vòng preview | **Preview lần 7**, JEP 533 | Chỉ dùng khi chấp nhận phụ thuộc preview của **release đích** |
| Virtual threads, `Thread.ofVirtual()` | **Ổn định** từ JDK 21 | JDK 24 cải thiện đồng bộ `synchronized` theo JEP 491 | **Ổn định** | Phù hợp tác vụ chờ I/O, không mặc nhiên tăng tốc CPU-bound work |
| `Executors.newVirtualThreadPerTaskExecutor()` | **Ổn định** | Không mang semantics structured concurrency | **Ổn định** | Dùng khi mô hình executor phù hợp, tự quản lý context và lifecycle |

**Quan trọng về source compatibility:** Mã gọi `ScopedValue.runWhere` theo JDK 23 và `new StructuredTaskScope.ShutdownOnFailure()` theo preview cũ **không** là công thức hiện hành cho JDK 27. `ScopedValue` hiện dùng `ScopedValue.where(KEY, value).run/call`, còn **StructuredTaskScope JDK 27** là **interface** tạo qua `StructuredTaskScope.open(...)`. Không đưa các tên preview đã thay đổi vào code production mới.

**Quy tắc về `--enable-preview`:**

- Với **JDK 23 preview**, mã liên quan cần `javac --enable-preview --release 23 ...` và `java --enable-preview ...` trên **JDK 23**. Chỉ dùng khi cần tái lập lịch sử, **không khuyến nghị tạo dependency mới trên preview cũ**.
- **Gatherers** trên JDK 24+ và **ScopedValue** trên JDK 25+ là API **chính thức**, không cần preview cho hai API đó.
- Với **Structured Concurrency JDK 27**, biên dịch **bằng JDK 27** với `javac --enable-preview --release 27 ...`, chạy `java --enable-preview ...`. Preview code có thể cần sửa khi chuyển release.

## 4. `Stream`: mô tả dữ liệu, **không tự chạy đồng thời**

`Stream<T>` là một **pipeline** gồm nguồn, các intermediate operations và terminal operation:

```java
import java.util.List;

List<Integer> ids = List.of(7, 2, 8, 5, 4);
List<Integer> selected = ids.stream()
        .filter(id -> id % 2 == 0)
        .map(id -> id * 10)
        .toList();
// selected = [20, 80, 40]
```

**Những điều cần phân biệt:**

1. `filter`/`map` là **intermediate** và thường **lazy**: nếu không có terminal operation như `toList`, `count`, `forEach` hoặc `reduce`, pipeline có thể chưa làm công việc mong đợi.
2. `stream()` mặc định **sequential**; chỉ vì có nhiều phần tử không có nghĩa chúng được xử lý trên nhiều threads.
3. `parallelStream()` hoặc `stream().parallel()` có thể chia công việc, nhưng có **quy tắc chia partition/reduction** và không bảo đảm hiệu quả cho nhiều tác vụ blocking I/O.
4. `Stream` **single-use**: sau terminal operation, phải tạo stream mới nếu cần chạy tiếp.
5. Với các phép biến đổi tiêu chuẩn, lambda nên **stateless, non-interfering**, tránh sửa nguồn và chia sẻ mutable state không đồng bộ.
6. `Stream` có thể chứa reference tới tài nguyên cần đóng như `Files.lines(path)`; dùng `try-with-resources` khi nguồn yêu cầu. `Stream.toList` không tự giải phóng mọi file/connection mà nguồn mở.

**Ví dụ sai cần tránh:**

```java
// Không làm theo trong code thật: trạng thái mutable dùng chung giữa
// nhiều phần tử có thể lỗi nếu pipeline chuyển sang parallel.
java.util.ArrayList<Integer> sink = new java.util.ArrayList<>();
List.of(1, 2, 3).parallelStream().forEach(sink::add);
```

Lựa chọn tốt hơn là để terminal collector tạo cấu trúc đích, ví dụ `stream().map(...).toList()` hoặc `collect(Collectors.toList())`. Một list được trả từ `Stream.toList()` là **unmodifiable** theo hợp đồng Java hiện hành.

## 5. `Gatherer`: mở rộng intermediate operations theo hướng có trạng thái

Đối với nhiều phép biến đổi, `map`, `filter`, `flatMap`, `distinct` và `reduce` đã đủ. Nhưng có những bài toán **không dễ diễn tả bằng một phép chuyển đổi phần tử độc lập**:

- Gom các phần tử liền nhau thành **cửa sổ cố định hoặc trượt**.
- Xuất ra **tổng tích lũy** sau mỗi phần tử (prefix scan).
- Gom toàn bộ đầu vào thành **một kết quả cuối** dưới dạng intermediate operation.
- Cho một bước của pipeline xử lý các phần tử đồng thời, với **giới hạn số task đang chạy**.
- Viết một **custom intermediate operation** có trạng thái theo từng pipeline evaluation.

`Stream.gather(gatherer)` xử lý những việc này. Hợp đồng `Gatherer<T,A,R>` cho phép một bước nhận các phần tử loại `T`, sử dụng state loại `A` khi cần và đẩy ra phần tử loại `R`. Nhiều gatherer có thể được ghép nối bằng `andThen` hoặc thông qua các lệnh `gather` liên tiếp.

### 5.1. Các gatherers dựng sẵn vẫn phù hợp JDK 27

| Gatherer | Vai trò | Ví dụ và lưu ý |
| --- | --- | --- |
| `Gatherers.windowFixed(n)` | Gom các phần tử gặp theo thứ tự thành nhóm tối đa `n` | `[1,2,3,4,5]` với `n=2` → `[[1,2],[3,4],[5]]` |
| `Gatherers.windowSliding(n)` | Cửa sổ trượt theo encounter order | `[1,2,3,4]` với `n=2` → `[[1,2],[2,3],[3,4]]` |
| `Gatherers.scan(initial, f)` | Xuất **kết quả tích lũy sau mỗi phần tử** | `[1,2,3]` → `[1,3,6]` với phép cộng |
| `Gatherers.fold(initial, f)` | Gộp dần thành **một giá trị cuối** | Nên chọn `reduce` nếu bài toán reduction cơ bản đã được hỗ trợ tốt |
| `Gatherers.mapConcurrent(n, mapper)` | Gọi mapper đồng thời bằng **virtual threads**, tối đa mức đồng thời đặt trước | Giữ **encounter order của kết quả**, nhưng hoàn thành nội bộ có thể khác thứ tự |

`windowFixed/windowSliding` sản xuất các `List` **không thể sửa** theo hợp đồng API. Các windows được tạo với kích thước rất lớn có thể gây dùng nhiều bộ nhớ; kiểm soát `n` và kích thước input, nhất là dữ liệu do người dùng cung cấp.

### 5.2. Ví dụ ngắn, chạy trên **JDK 24+**, không preview

```java
import java.util.List;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class GatherersBasics24 {
    public static void main(String[] args) {
        var fixed = Stream.of(1, 2, 3, 4, 5)
                .gather(Gatherers.windowFixed(2))
                .toList();

        var sliding = Stream.of(1, 2, 3, 4)
                .gather(Gatherers.windowSliding(2))
                .toList();

        var running = Stream.of(1, 2, 3)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        System.out.println("fixed=" + fixed);
        System.out.println("sliding=" + sliding);
        System.out.println("running=" + running);
    }
}
```

```bash
javac --release 24 GatherersBasics24.java
java GatherersBasics24
```

Đầu ra mong đợi:

```text
fixed=[[1, 2], [3, 4], [5]]
sliding=[[1, 2], [2, 3], [3, 4]]
running=[1, 3, 6]
```

**Không dùng `--enable-preview`** cho `Stream.gather` trên JDK 24+. Ví dụ này **không cần** `ScopedValue` hay threads, giúp tách rõ chức năng **biến đổi dữ liệu** khỏi **truyền ngữ cảnh/tạo tác vụ**.

### 5.3. Custom `Gatherer`: chỉ khi API dựng sẵn chưa đủ

Đối với custom gatherer, vòng đời xử lý gồm các bước:

| Hook | Vai trò |
| --- | --- |
| `initializer` | Tạo state cho một evaluation/partition |
| `integrator` | Tiếp nhận phần tử, cập nhật state và có thể `push` kết quả xuống downstream |
| `combiner` | Ghép trạng thái các partitions khi phép gather có hỗ trợ xử lý parallel |
| `finisher` | Phát ra kết quả cuối hoặc hoàn tất state |

Ví dụ gatherer **tuần tự** gộp các số thành chuỗi tăng dần (minh họa kiến trúc, có thể dùng `scan` thay thế cho production):

```java
import java.util.ArrayList;
import java.util.stream.Gatherer;
import java.util.stream.Stream;

var gatherer = Gatherer.<Integer, ArrayList<Integer>, String>ofSequential(
        ArrayList::new,
        (acc, value, downstream) -> {
            acc.add(value);
            return downstream.push(acc.toString());
        });

System.out.println(Stream.of(2, 4, 6).gather(gatherer).toList());
// [[2], [2, 4], [2, 4, 6]]
```

Đây là snippet nằm trong một method đã có imports, không phải file `.java` độc lập. **Điểm quan trọng:** `ofSequential` tuyên bố **integrator có trạng thái tuần tự**; không tự thêm `parallelStream` rồi giả định state `ArrayList` được chia sẻ thread-safe. Một gatherer tự viết với `combiner` phải thỏa yêu cầu hợp nhất state và tương thích thứ tự/cancellation nếu muốn vận hành đúng khi parallel.

Với một phép `scan` thông thường, **ưu tiên `Gatherers.scan`** thay vì tự quản lý `ArrayList`. Viết custom gatherer chỉ khi logic thực tế không được diễn đạt đơn giản, hoặc cần control downstream/short-circuit đặc biệt.

## 6. `mapConcurrent`: ranh giới giữa data pipeline và tác vụ I/O

`Gatherers.mapConcurrent(maxConcurrency, mapper)` dùng **virtual threads** để gọi `mapper` đồng thời trên các phần tử, và **giữ thứ tự encounter order** ở kết quả đẩy xuống stream. Đây là một điểm tiếp xúc giữa `Stream` và concurrency.

Ví dụ:

```java
var responses = requests.stream()
        .gather(Gatherers.mapConcurrent(8, request -> fetch(request)))
        .toList();
```

**Đọc chính xác hợp đồng:**

- `8` là giới hạn mức đồng thời **mong muốn** của gatherer này, **không phải** tổng số threads/requests đồng thời của cả JVM.
- `mapper` được gọi trên **virtual threads**; tốc độ hoàn thành nội bộ khác nhau nhưng **dữ liệu đầu ra giữ encounter order**.
- `mapConcurrent` phù hợp hơn với **I/O có thể chờ** (và có giới hạn tải downstream) so với các phép CPU-bound cực nhỏ.
- Khi downstream kết thúc sớm hoặc mapper lỗi, các task đang chạy được **cố gắng hủy trên cơ sở best effort**, không cam kết mọi remote I/O bị hủy ngay.
- Khi mapper phát sinh exception, API sẽ lan truyền lỗi dưới dạng `RuntimeException` theo hợp đồng; những task còn lại được cố gắng hủy. **Không** được bỏ qua lỗi hoặc trả kết quả từng phần mà không có chính sách.
- Không truyền `maxConcurrency <= 0`; API ném `IllegalArgumentException`.
- Tính đồng thời **không** tạo authentication/authorization, transaction boundary, deadline cho cả nhóm hay correlation ID một cách tự động.

**Backpressure cần hiểu đúng:** số mapper được chạy đồng thời có thể bị giới hạn bởi `maxConcurrency`, nhưng **một stream pipeline không tự là message broker có buffer vô hạn/đầy đủ retry/rate limiting**. Các yêu cầu khác trong service cũng đang tạo tác vụ. Với hệ thống có nhiều request đồng thời, phải có **global concurrency budget**, timeout, circuit breaker và downstream rate limits riêng.

### 6.1. `parallelStream` không đồng nghĩa `mapConcurrent`

| Thuộc tính | `stream().parallel()` | `gather(Gatherers.mapConcurrent(n, f))` |
| --- | --- | --- |
| Cơ chế lập lịch | Stream parallel execution, thường chia work qua ForkJoin | Virtual threads theo `maxConcurrency` |
| Bài toán điển hình | Xử lý CPU-bound có thể phân hoạch tốt, phép toán associative | Nhiều lời gọi độc lập, thường blocking I/O |
| Tầng giới hạn | Pool/parallelism của stream và runtime | Con số `n` cho riêng gatherer |
| Thứ tự encounter | Phụ thuộc operation/terminal và yêu cầu ordered | Gatherer giữ thứ tự kết quả cho ordered stream |
| Chính sách nhóm lỗi/hủy/deadline | Không phải API task-scope | Cũng **không phải** `StructuredTaskScope` tổng quát |

**Tránh áp dụng `parallel()` đồng thời với `mapConcurrent` chỉ vì muốn “song song hai lần”**. Nó dễ tạo thêm scheduling overhead, tăng tổng tải tới downstream và gây khó hiểu về thứ tự/thread safety mà không có lợi ích được chứng minh.

## 7. `ScopedValue`: ngữ cảnh đọc có phạm vi, **không phải queue**

`ScopedValue<T>` truyền dữ liệu **từ một caller xuống các method được gọi trong cùng dynamic scope** mà không cần đưa tham số đó qua mọi tầng API. Nó rất hợp với:

- Trace/request ID, correlation metadata.
- Tenant ID, locale hoặc các thông tin request **đã được xác thực**.
- Transaction context hoặc configuration read-only trong một lần xử lý.

Khi chạy:

```java
private static final ScopedValue<String> TRACE_ID = ScopedValue.newInstance();

ScopedValue.where(TRACE_ID, "trace-42").run(() -> {
    System.out.println(TRACE_ID.get()); // trace-42
});
// Ra ngoài dynamic scope, TRACE_ID không còn binding đó.
```

Đây là API **chính thức trên JDK 25+**. `ScopedValue` được tạo bằng `newInstance()`, sau đó gắn tạm giá trị bằng `ScopedValue.where(key, value).run(...)` hoặc `.call(...)`; `get()` trả giá trị đang bind trên **thread hiện tại**, `isBound()` để kiểm tra có binding không, `orElse()` nếu muốn fallback.

### 7.1. “Immutable binding” không đồng nghĩa “object bất biến”

Binding từ `ScopedValue` tới một object không được thay đổi bằng `set()` trong phạm vi đó. **Nhưng object được bind có thể là một object mutable nếu bạn chủ ý đưa vào**, làm mất bảo đảm thread safety khi chia sẻ. Vì vậy:

```java
// Tốt: RequestContext là record chứa dữ liệu immutable.
record RequestContext(String requestId, String tenantId) { }
static final ScopedValue<RequestContext> CTX = ScopedValue.newInstance();
```

Không bind một `HashMap` mutable dùng chung giữa requests rồi nghĩ vì `ScopedValue` không có setter nên mọi thứ thread-safe. Nếu context tham chiếu tới data structure mutable, cần cơ chế đồng bộ/ownership phù hợp hoặc chuyển sang snapshot bất biến.

### 7.2. Scoped binding là ngữ cảnh, **không tự chứng minh quyền**

Một `tenantId` hoặc `principal` trong `ScopedValue` chỉ là **dữ liệu** được ứng dụng chọn bind. Nó **không** xác minh JWT, không cấp quyền đọc file và không tự chặn truy cập tenant khác. Authentication/authorization phải diễn ra ở **trusted boundary**, rồi dữ liệu tin cậy mới được truyền tới các method bên trong.

Khi dùng `ScopedValue` chứa token/credentials, vẫn phải áp dụng privacy policy, giới hạn người đọc key `ScopedValue` và tuyệt đối tránh log secret. Tên biến `REQUEST_CONTEXT` không biến dữ liệu do client tự gửi thành danh tính đã xác thực.

## 8. Phần quan trọng nhất: **ngữ cảnh có tự đi sang thread mới không?**

**Không nên suy “ScopedValue là biến toàn cục nên thread nào cũng đọc được”**. Binding là **per-thread**, và cơ chế kế thừa được quy định rõ trong **structured concurrency**.

### 8.1. `StructuredTaskScope`: kế thừa có cấu trúc

Khi caller đã bind một `ScopedValue` rồi mở `StructuredTaskScope`, scope **chụp các bindings hiện tại**. Subtasks được tạo bằng `scope.fork(...)` **kế thừa bindings đó**; khi scope đóng, parent chỉ tiếp tục sau khi các subtasks đã kết thúc. Đây là cơ sở để đảm bảo context không biến mất giữa lúc child đang dùng.

**Không** tự ý mở scope dưới một binding, rồi `fork` nó trong một binding khác: API kiểm tra **khớp bindings tại lúc fork với lúc mở scope**. Nếu vi phạm cấu trúc, JDK có cơ chế lỗi để ngăn lifetime/context không nhất quán.

### 8.2. Executor/virtual thread bất kỳ: **không tự đảm bảo kế thừa**

`Executors.newVirtualThreadPerTaskExecutor()` là API **ổn định**, nhưng task được submit qua executor không có chung hợp đồng kế thừa `ScopedValue` như `StructuredTaskScope.fork`. Không dựa vào việc “caller đang bind” để giả định `CTX.get()` chạy được từ mọi executor worker.

Để bảo đảm context có mặt trên worker không cấu trúc, **capture immutable context trước**, rồi **bind lại tường minh trong task**:

```java
RequestContext snapshot = CTX.get(); // Chụp trên caller đang có binding.

try (var executor = java.util.concurrent.Executors.newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() ->
            ScopedValue.where(CTX, snapshot).call(() -> {
                // Code trên worker thread chạy bên trong binding mới.
                return CTX.get().requestId();
            }));
    System.out.println(future.get());
}
```

Đây là snippet dùng trong method có `throws Exception` hoặc xử lý `ExecutionException/InterruptedException`. Khi phải dùng executor, ứng dụng chịu trách nhiệm **deadline/cancellation/cleanup** và không được để tác vụ sống lâu hơn request chỉ vì đã capture context.

### 8.3. `Gatherers.mapConcurrent`: **truyền đối số rõ ràng**

`mapConcurrent` dùng virtual threads, nhưng Javadoc của nó **không cam kết** truyền các scoped bindings của caller giống `StructuredTaskScope`. Vì vậy **không** viết:

```java
// KHÔNG DỰA VÀO MẪU NÀY ĐỂ TRUYỀN NGỮ CẢNH:
// list.stream().gather(Gatherers.mapConcurrent(8, x -> CTX.get().tenantId()))
// Worker có thể KHÔNG có binding CTX theo hợp đồng API.
```

Mẫu tin cậy hơn:

```java
RequestContext captured = CTX.get();
var results = list.stream()
        .gather(Gatherers.mapConcurrent(8, x -> transform(x, captured)))
        .toList();
```

Ở đây `transform` là hàm được thiết kế **nhận context tường minh**. Code không phụ thuộc ngầm vào cách `Gatherers.mapConcurrent` triển khai threads, và các worker chỉ đọc một record immutable. Khi `transform` *bắt buộc* gọi các method mà bên dưới dùng `CTX.get()`, có thể bind lại **trong chính mapper**:

```java
var results = list.stream()
        .gather(Gatherers.mapConcurrent(8, x ->
                ScopedValue.where(CTX, captured)
                           .call(() -> transformFromScopedContext(x))))
        .toList();
```

**Không** bind bên ngoài pipeline rồi coi `mapConcurrent` tự mang binding sang mọi worker. Cả hai pattern trên yêu cầu `captured` được lấy từ trusted caller scope và dữ liệu bất biến/được đồng bộ.

## 9. Ví dụ **ổn định JDK 25+**: phối hợp Stream, Gatherer và ScopedValue

Đây là chương trình **độc lập**, không cần preview và không gọi mạng. Nó mô phỏng việc xử lý một danh sách mặt hàng cho một request:

1. Bind một `RequestContext` cho **request scope** bằng `ScopedValue`.
2. Capture context và thực hiện `mapConcurrent(3, ...)`; mỗi phần tử được xử lý qua virtual thread nhưng nhận context **tường minh**.
3. `windowFixed(2)` chia kết quả thành các nhóm có thứ tự.
4. `scan` tạo tổng tiền tích lũy.
5. Kiểm tra **thứ tự, tenant/trace ID, tổng tiền và số cửa sổ**.

Tạo file **`GatherContext25.java`**:

```java
import java.util.List;
import java.util.stream.Gatherers;

public class GatherContext25 {

    record RequestContext(String requestId, String tenantId) { }
    record Item(int id, int cents) { }
    record Enriched(int id, int cents, String tenantId, String requestId) { }

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private static Enriched enrich(Item item, RequestContext captured) {
        // CPU work rất nhỏ: demo semantics, KHÔNG phải benchmark.
        return new Enriched(item.id(), item.cents(),
                captured.tenantId(), captured.requestId());
    }

    private static void runRequest() {
        RequestContext captured = CONTEXT.get(); // caller đang bind.
        List<Item> items = List.of(
                new Item(1, 100),
                new Item(2, 200),
                new Item(3, 300),
                new Item(4, 400),
                new Item(5, 500));

        // mapConcurrent xử lý trong virtual threads, giữ encounter order.
        // Context truyền TƯỜNG MINH; không dựa vào inheritance ngầm.
        List<Enriched> enriched = items.stream()
                .gather(Gatherers.mapConcurrent(
                        3, item -> enrich(item, captured)))
                .toList();

        List<List<Enriched>> windows = enriched.stream()
                .gather(Gatherers.windowFixed(2))
                .toList();

        List<Integer> runningTotals = enriched.stream()
                .map(Enriched::cents)
                .gather(Gatherers.scan(() -> 0, Integer::sum))
                .toList();

        if (!enriched.stream().map(Enriched::id).toList()
                    .equals(List.of(1, 2, 3, 4, 5))
                || !runningTotals.equals(List.of(100, 300, 600, 1000, 1500))
                || windows.size() != 3
                || enriched.stream().anyMatch(e ->
                        !e.tenantId().equals(captured.tenantId())
                        || !e.requestId().equals(captured.requestId()))) {
            throw new AssertionError("Pipeline result invalid");
        }

        System.out.println("ids=" +
                enriched.stream().map(Enriched::id).toList());
        System.out.println("windows=" +
                windows.stream().map(List::size).toList());
        System.out.println("totals=" + runningTotals);
        System.out.println("request=" + captured.requestId()
                + ", tenant=" + captured.tenantId());
    }

    public static void main(String[] args) {
        if (CONTEXT.isBound()) {
            throw new AssertionError("Unexpected outer binding");
        }

        ScopedValue.where(CONTEXT,
                new RequestContext("req-42", "tenant-a"))
                .run(GatherContext25::runRequest);

        System.out.println("afterScopeBound=" + CONTEXT.isBound());
    }
}
```

Trên **JDK 25** hoặc JDK mới có API chính thức:

```bash
# Dùng chính JDK 25 trở lên; nếu chạy trên JDK 27, --release 25 vẫn hợp lệ.
java --version
javac --release 25 GatherContext25.java
java GatherContext25
```

Kết quả logic:

```text
ids=[1, 2, 3, 4, 5]
windows=[2, 2, 1]
totals=[100, 300, 600, 1000, 1500]
request=req-42, tenant=tenant-a
afterScopeBound=false
```

**Giới hạn của demo:** `enrich` làm việc nhỏ và thuần CPU, nên **không thể rút ra rằng `mapConcurrent` nhanh hơn `map`**. Trong bài thực hành này, nó cho thấy **bounded virtual-thread execution + encounter order + explicit context capture**, không phải lợi ích throughput. Muốn đánh giá hiệu năng, thay bằng một **I/O mock có latency được kiểm soát** hoặc môi trường staging và đo các metrics thật.

**Tại sao chia thành hai pipelines?** `enriched` đã được materialize thành `List`, sau đó tạo stream mới cho `windowFixed` và `scan`. Một `Stream` sau terminal `toList` không thể dùng lần hai; code không cố tái sử dụng nó.

## 10. Ví dụ **JDK 27 preview**: truyền `ScopedValue` qua `StructuredTaskScope`

Một nhóm tác vụ con có quan hệ theo **request** khác với việc gọi mapper độc lập cho mỗi phần tử: chẳng hạn **lấy catalogue và bảng giá từ hai service** rồi chỉ trả response khi cả hai đều thành công. Ở đây `StructuredTaskScope` phù hợp vì thể hiện **lifetime cha–con, join, hủy và xử lý lỗi**.

Trên **JDK 27**, `StructuredTaskScope` là **preview lần 7 (JEP 533)**, đã chuyển sang **interface** và factory `open()`. Ví dụ dưới **không chạy trên JDK 23/24/25** bằng cách đơn giản đổi tham số `--release`.

Tạo file **`StructuredContext27.java`**:

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.stream.Gatherers;
import java.util.stream.Stream;

public class StructuredContext27 {
    record RequestContext(String traceId, String tenantId) { }

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private static String fetchFakeService(String service) {
        // Chạy trong scope.fork() -> inherits ScopedValue binding.
        RequestContext ctx = CONTEXT.get();
        return service + ":" + ctx.traceId() + ":" + ctx.tenantId();
    }

    public static void main(String[] args) throws Exception {
        String output = ScopedValue.where(
                CONTEXT, new RequestContext("trace-007", "tenant-a"))
                .call(() -> {
                    // API PREVIEW của JDK 27: phải bật --enable-preview.
                    try (var scope = StructuredTaskScope.<String>open()) {
                        var catalog = scope.fork(
                                () -> fetchFakeService("catalog"));
                        var prices = scope.fork(
                                () -> fetchFakeService("prices"));

                        // Cùng một nhóm: chờ cả hai; nếu một lỗi thì throw.
                        scope.join();

                        // Kết quả dùng Stream/Gatherer sau khi các task xong.
                        List<List<String>> groups =
                                Stream.of(catalog.get(), prices.get())
                                        .gather(Gatherers.windowFixed(2))
                                        .toList();
                        return groups.getFirst().toString();
                    }
                });

        System.out.println(output);
        System.out.println("outsideBound=" + CONTEXT.isBound());
    }
}
```

**Chỉ trên JDK 27:**

```bash
java --version
javac --enable-preview --release 27 StructuredContext27.java
java --enable-preview StructuredContext27
```

Kết quả logic:

```text
[catalog:trace-007:tenant-a, prices:trace-007:tenant-a]
outsideBound=false
```

**Những gì ví dụ chứng minh:**

- `ScopedValue.where(...).call` bind context **cho request scope**.
- `StructuredTaskScope.open()` chụp bindings, hai task được `fork` **kế thừa binding** mà **không phải** truyền `RequestContext` vào `fetchFakeService`.
- `join` chờ kết quả theo default policy; một task lỗi thì `join` ném `ExecutionException`, scope được cancel theo policy. Các task được yêu cầu hủy thông qua interruption, nhưng không có bảo đảm mọi native/network operation sẽ kết thúc ngay nếu nó không phản hồi interruption.
- `close` trong `try-with-resources` bảo đảm không rời phạm vi quản lý khi các task con vẫn đang chạy; vì thế parent không rút binding trước khi child cần dùng nó.
- `Stream`/`Gatherer` xử lý **kết quả đã có**, chứ không thay thế việc fork/join.

**Không dùng đoạn này làm thư viện ổn định liên phiên bản** khi còn preview. Khi nâng JDK 27 lên release sau, kiểm tra JEP/Javadoc của target, cập nhật code và biên dịch lại bằng `--enable-preview --release <target>` nếu API vẫn preview.

## 11. Từ JDK 23 đến JDK 27: thay đổi API cần biết

Java 23 là mốc **định hướng** quan trọng vì cả Stream Gatherers, Scoped Values và Structured Concurrency cùng đang được thiết kế qua preview, nhưng đó **không phải lý do duy trì cú pháp preview cũ**.

| Mục đích | Cú pháp/kiểu **JDK 23 preview** (để nhận diện) | Cách hiện hành |
| --- | --- | --- |
| Group/window bằng Gatherers | `Stream.gather(Gatherers.windowFixed(2))` với `--enable-preview` | **Cùng ý tưởng/cách gọi** trên JDK 24+, **không preview** |
| Bind ScopedValue một scope | `ScopedValue.runWhere(KEY, value, action)` | **JDK 25+**: `ScopedValue.where(KEY, value).run(action)` |
| Bind và trả kết quả | `ScopedValue.callWhere(KEY, value, operation)` | **JDK 25+**: `ScopedValue.where(KEY, value).call(operation)` |
| Tạo structured task group | `new StructuredTaskScope<...>()` hoặc subclasses `ShutdownOnFailure/ShutdownOnSuccess` | **JDK 27 preview**: `StructuredTaskScope.open(...)`, cấu hình `Joiner` khi cần |
| Quản lý task lifecycle | `fork`, `join`, `close` có các dạng preview cũ | Vẫn là ý tưởng chính, nhưng **API types/chính sách lỗi thay đổi** |
| Dùng virtual threads | `Thread.ofVirtual`, `newVirtualThreadPerTaskExecutor` | Ổn định từ JDK 21, tiếp tục áp dụng |

Các đoạn cú pháp cũ trong bảng chỉ có vai trò **đọc hiểu mã legacy**. **Không biên dịch chương trình Java 25/27 hiện đại bằng `javac --enable-preview --release 23`** và kỳ vọng các phiên bản API tự ánh xạ: preview không có cam kết tương thích nguồn/nhị phân qua các release.

### 11.1. Trạng thái “feature đã chính thức” là theo **từng API**

Không nói “Project Loom đã final hết” vì virtual threads, ScopedValue và Structured Concurrency **không cùng trạng thái**:

- **Virtual threads** là feature chính thức từ JDK 21.
- **ScopedValue** là API chính thức từ JDK 25.
- **StructuredTaskScope** đến **JDK 27** vẫn là preview.

Việc chúng bổ trợ nhau **không** khiến toàn bộ hệ sinh thái thành một đơn vị preview. Có thể dùng **virtual threads + stable ScopedValue + stable Stream/Gatherer** trong ứng dụng mà **không đụng vào StructuredTaskScope preview**. Cũng có thể dùng `StructuredTaskScope` có preview khi tổ chức chấp nhận rủi ro thay đổi API vì nhu cầu quản trị nhóm tác vụ.

## 12. Lựa chọn thiết kế cho **ba tình huống**

### 12.1. Xử lý danh sách đã nằm trong bộ nhớ

**Ví dụ:** làm sạch danh sách hàng hóa, phân nhóm và tính tổng theo cửa sổ.

Nên bắt đầu bằng:

```java
var windows = products.stream()
        .filter(Product::isActive)
        .map(Product::price)
        .gather(Gatherers.windowFixed(100))
        .toList();
```

`Product` là kiểu dữ liệu giả định của ứng dụng, snippet không phải file độc lập. Không cần `ScopedValue`, virtual threads hay `StructuredTaskScope` nếu mọi dữ liệu đã được cung cấp tường minh và không có I/O đáng kể.

### 12.2. Enrichment I/O độc lập cho nhiều elements

**Ví dụ:** gọi API lấy metadata cho 50 item có nhu cầu giữ thứ tự kết quả. Có thể cân nhắc:

```java
RequestContext ctx = CONTEXT.get();
var enriched = items.stream()
        .gather(Gatherers.mapConcurrent(10, item -> enrich(item, ctx)))
        .toList();
```

Nhưng chỉ nên làm khi `enrich` là hàm I/O phù hợp, được **bounded** và tôn trọng timeout/cancellation. Với downstream có quota 5 requests/s, việc chọn maxConcurrency 10 không có nghĩa bạn đã thỏa rate limit. Cần giới hạn tốc độ, retries có backoff và circuit breaker ở tầng thích hợp.

### 12.3. Một nghiệp vụ phải gọi **hai hay nhiều service phụ thuộc**

**Ví dụ:** tạo response đơn hàng cần cả pricing và inventory; nếu một tác vụ lỗi thì không thể dùng response còn lại.

Ở đây, khi dùng **JDK 27 preview**, `StructuredTaskScope` phản ánh tốt hơn mối quan hệ cha–con và chính sách failure/timeout. `ScopedValue` có thể truyền trace/tenant vào các subtasks; sau `join` dùng `Stream/Gatherer` để xử lý kết quả.

Nếu dự án **không chấp nhận preview**, dùng một cấu trúc ổn định với `ExecutorService`/`CompletableFuture` (tự quản lý hủy, timeout và join/close) và truyền context **tường minh**. Một giải pháp ít “hiện đại” hơn nhưng **đúng lifecycle và được hỗ trợ** tốt hơn một giải pháp preview chưa có kế hoạch nâng cấp.

## 13. Cancellation, lỗi và tính đúng đắn

### 13.1. Khi downstream dừng sớm

Trong stream:

```java
var first = items.stream()
        .gather(Gatherers.mapConcurrent(8, item -> callRemote(item)))
        .findFirst();
```

Do `findFirst` có thể dừng sớm, mapConcurrent sẽ **cố gắng** hủy các tác vụ không còn cần thiết. Tuy nhiên, **cancellation là best effort**; network SDK/native operation không hỗ trợ interruption có thể tiếp tục chạy. Không dùng nó làm cơ chế bảo đảm **“request trả kết quả rồi mọi I/O dừng ngay”**.

### 13.2. Khi một subtask thất bại

Trong `StructuredTaskScope.open()` của JDK 27 (default policy), `join()` sẽ báo lỗi nếu một subtask thất bại, và scope cố hủy các task còn lại. Điều quan trọng:

- **Xử lý lỗi trước khi công bố kết quả nghiệp vụ**; đừng chỉ lấy một kết quả đã thành công rồi bỏ lỗi của task còn lại.
- **Viết các I/O tasks có khả năng đáp ứng interruption/timeout**; phải kiểm tra SDK thực tế, không coi interrupt đồng nghĩa cancel remote transaction.
- **Chỉ đọc `Subtask.get()` khi nó ở trạng thái thành công**, theo hợp đồng scope/join.
- **Dùng deadline chung** cho nghiệp vụ khi cần; mỗi request không được để vô hạn chỉ vì không có một remote timeout.

### 13.3. Thứ tự kết quả khác thứ tự thực thi

`Gatherers.mapConcurrent` giữ encounter order nhưng **các hàm mapper có thể hoàn thành khác thứ tự**. Đừng dùng thứ tự log hoặc thời điểm remote side effect để suy ra thứ tự của `List` trả về. Ngược lại, nếu mapper tạo tác dụng phụ (ghi DB, gửi message), việc `toList` giữ thứ tự **không** biến các side effects đó thành một transaction theo thứ tự.

### 13.4. Idempotency và lỗi lặp

Nếu có retry, timeout hoặc cancellation sau khi remote đã nhận request, task có thể bị xử lý **hai lần**. Với write operations, cần **idempotency key, transaction/outbox/compensation** theo kiến trúc dịch vụ; `Stream` và `StructuredTaskScope` tự chúng **không đảm bảo exactly-once delivery**.

## 14. Performance: khi nào concurrency giúp, khi nào làm chậm?

### 14.1. Tách I/O-bound và CPU-bound

| Workload | Điều kỳ vọng | Cách đo |
| --- | --- | --- |
| Blocking I/O độc lập, độ trễ mỗi lần cao | `mapConcurrent(n,...)`/virtual threads có thể giảm wall-clock | Throughput thành công, p95/p99, downstream saturation, errors |
| CPU-bound trên mảng/danh sách, phép map rất nhỏ | Thêm virtual threads có thể **chậm hơn** do overhead | CPU utilization, allocations, throughput; thử `map` và `parallelStream` |
| Stateful window/scan trên ordered stream | `Gatherer` mô tả phép biến đổi gọn hơn | Kiểm tra đúng output, memory window sizes, latency và GC |
| Nhiều tác vụ cùng một request, cần fail-fast | Structured task group giúp reliability/observability | Error/timeout, request lifecycle, cancellation lag, p99 |
| Rất nhiều context variables trên virtual threads | ScopedValue có thể giảm overhead so với ThreadLocal trong một số cấu hình | NMT/heap, thread counts, CPU, latency; không tự suy từ API |

**Virtual threads không làm CPU nhanh hơn**. Chúng làm lập trình blocking I/O có khả năng **scale nhiều concurrent tasks** thuận lợi hơn khi backend và OS cho phép. Một giới hạn đồng thời 1000 trên dịch vụ chỉ cho 20 connections có thể **làm xấu tail latency**.

### 14.2. Chi phí memory của windows và context

- `windowFixed(10000)` có thể cấp phát bộ nhớ lớn ngay cả khi stream ngắn; tránh chọn window size tùy ý từ dữ liệu không đáng tin.
- `windowSliding(n)` tạo các cửa sổ chồng lặp; số lượng/công giữ references có thể tăng.
- `mapConcurrent(n)` có thể giữ các kết quả hoàn thành sớm để **đợi phần tử trước đó** trong encounter order; chọn `n` phù hợp và theo dõi memory/latency khi có head-of-line blocking.
- `ScopedValue` có thể giữ reference tới object lớn trong dynamic scope; đừng bind toàn bộ request body/log buffer khi chỉ cần một ID ngắn.
- `StructuredTaskScope` có overhead khởi tạo subtasks; không fork riêng cho một phép cộng vài nanoseconds.

### 14.3. Benchmark cần đo đủ

Khi so bản tuần tự với bản dùng concurrency, giữ **cùng workload, môi trường, nguồn dữ liệu và policy timeout**:

1. Request/operation success rate và business correctness.
2. p50/p95/p99 end-to-end, không chỉ thời gian mapper.
3. Throughput tại **arrival rate cố định** hoặc concurrency được ghi rõ.
4. Số virtual threads, pending tasks, downstream connections, retry counts.
5. CPU/GC/RSS và peak memory, alloc/op khi có thể.
6. Cancellation delay và lỗi phát sinh khi một task fail.

Không dùng một lần chạy ngắn trên laptop để kết luận một API luôn nhanh hơn. Sử dụng JFR/JMH khi phù hợp, giảm coordinated omission nếu mục tiêu là tail SLO, và giữ mức instrumentation giống nhau ở các lượt A/B.

## 15. Thử nghiệm cần có trước khi đưa vào hệ thống

| Test | Tình huống | Điều kiện PASS |
| --- | --- | --- |
| **Ordered results** | Mapper hoàn thành theo thứ tự ngược | `mapConcurrent` vẫn trả kết quả theo encounter order |
| **Context isolation** | Hai requests có tenant/trace khác nhau chạy đồng thời | Mỗi request dùng đúng context, không lẫn thông tin |
| **Scope exit** | Kết thúc `ScopedValue.where(...).run` | Binding không còn hiệu lực ngoài scope |
| **Scoped inheritance** | `StructuredTaskScope.fork` trong binding | Child đọc cùng context cha; chỉ kiểm tra trên đúng JDK preview |
| **Executor behavior** | Submit task sang executor thông thường | Không giả định context được kế thừa; explicit rebind test đúng |
| **Mapper exception** | Một item gây lỗi ở `mapConcurrent` | Pipeline báo lỗi; cancellation best effort; không báo thành công sai |
| **Subtask exception** | Một remote task lỗi trong scope | `join` phát lỗi; siblings được yêu cầu hủy theo policy |
| **Timeout** | Một remote call treo/không phản hồi interruption | Hệ thống có deadline, timeout và xử lý hạ tầng phù hợp |
| **Window boundaries** | 0/1/(n−1)/n/(n+1) items | `windowFixed`/`windowSliding` đúng các biên, không lost/duplicate |
| **Input validation** | `maxConcurrency=0`, `windowSize=0`, null mapper | API hoặc validation từ chối rõ |
| **Load saturation** | 10× requests đồng thời trong staging | Không vượt global concurrency, DB pool/HTTP limits; p99/errors có ngưỡng |
| **Sensitive data** | Log/JFR/traces | Không xuất credentials hoặc dữ liệu tenant khác vào logs |

**Không đo inheritance của scoped bindings bằng cách gọi `Thread.ofVirtual().start(...)` một lần rồi thấy may mắn chạy được.** Chỉ sử dụng **hợp đồng được Javadoc cam kết** hoặc truyền/bind lại tường minh.

## 16. Debug và khả năng quan sát tác vụ đồng thời

Với ứng dụng sử dụng virtual threads và structured concurrency, nên thu thập ở tầng ứng dụng **trace IDs, task scopes, outcomes, deadlines và canceled subtasks**, sau đó ghép với runtime telemetry:

```bash
# PID là process ID thực tế, không phải chuỗi literal.
jcmd PID Thread.dump_to_file -format=json /path/to/threads.json

# Có thể bắt đầu JFR nếu JVM cho phép attach và có quyền phù hợp.
jcmd PID JFR.start name=concurrency_diagnostics settings=profile
jcmd PID JFR.dump name=concurrency_diagnostics filename=/path/to/diagnostics.jfr
jcmd PID JFR.stop name=concurrency_diagnostics

# Đọc recording qua công cụ JFR từ JDK tương thích.
jfr summary /path/to/diagnostics.jfr
```

Các lệnh là **mẫu dành cho môi trường bạn kiểm soát**, cần thay PID và paths, không chạy dump chứa dữ liệu nhạy cảm lên thư mục công khai. Việc các scope có tên xuất hiện trong thread dumps phụ thuộc **release và cấu hình scope**. Trên JDK 27 preview, có thể đặt `withName`/`withThreadFactory` trong `StructuredTaskScope.Configuration` để tăng khả năng quan sát.

**JFR không tự đo SLA nghiệp vụ**. Nó giúp xác định virtual thread scheduling, blocking, allocations, GC hoặc scope hierarchy theo events được cấu hình. Kết hợp với metrics từ load generator và tracing của service; không kết luận “không có blocking” chỉ vì một snapshot thread dump không cho thấy thread đang chờ.

Nguồn: [Oracle JDK 27 — Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html), [Oracle JDK 27 `jcmd`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html), [Oracle JDK 27 `jfr`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html).

## 17. Bảng lỗi và hiểu nhầm thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý hiện hành |
| --- | --- | --- |
| `Stream.gather` không compile trên JDK 23 | Đang gọi preview mà chưa bật `--enable-preview` | Nếu cần học lịch sử dùng đúng JDK 23/flags; trong code mới dùng JDK 24+ ổn định |
| `ScopedValue.runWhere` không tìm thấy trên JDK 27 | API preview cũ đã đổi | Dùng `ScopedValue.where(...).run/call` chính thức |
| `new StructuredTaskScope.ShutdownOnFailure()` không compile JDK 27 | Thiết kế API preview đã đổi sang `open` và `Joiner` | Dùng Javadoc JDK 27/JEP 533 và `--enable-preview` |
| `StructuredTaskScope` cần preview trên JDK 27 | **Đúng**, vẫn là preview lần 7 | Compile/run với `--enable-preview` trên cùng release |
| `ScopedValue.get()` thất bại trong worker của executor | Binding có phạm vi per-thread, không tự truyền | Capture immutable context và rebind trong task |
| Mapper `mapConcurrent` đọc context không có binding | Giả định nhầm đây là `StructuredTaskScope.fork` | Truyền context tham số hoặc rebind trong mapper |
| Dữ liệu kết quả đúng thứ tự nhưng logs khác thứ tự | Mapper thực thi đồng thời, completion order khác encounter order | Không dùng thứ tự logs suy ra thứ tự output |
| `parallelStream` và `mapConcurrent` dùng cùng lúc lại chậm | Overhead, nested parallelism, saturation | Benchmark riêng, chọn một mô hình phù hợp |
| CPU-bound nhỏ chậm hơn khi dùng virtual threads | Context switching/scheduling/alloc overhead | Dùng map/sequential hoặc parallel strategy thích hợp |
| ScopedValue chứa `HashMap` bị race | Binding cố định nhưng object bên trong mutable | Dùng record/immutable snapshot hoặc synchronization |
| `windowFixed` cuối cùng có nhóm ngắn hơn | Đúng hợp đồng gatherer | Kiểm thử biên, không giả định mọi nhóm đủ `n` |
| `findFirst` vẫn thấy remote side effect tiếp tục chạy | Hủy `mapConcurrent` là best effort | Thiết kế timeout/idempotency/compensation |
| Scope đóng nhưng rất lâu mới thoát | Task không đáp ứng interrupt, native/remote SDK block | Tạo deadlines ở client/I/O layer, fix interruptability |
| Trộn `requestId` của tenant này sang tenant kia | Context bị giữ trong singleton/static mutable hoặc không rebind đúng | Scope riêng request, explicit propagation và negative tests |
| JDK25 stable demo không chạy với `--release 23` | `ScopedValue` final và syntax mới ở JDK25 | Chọn toolchain/target đúng API, không “backport preview code” bằng flags |

## 18. Bài tập ứng dụng và câu hỏi suy luận

### Bài tập A — Dữ liệu và Gatherer

Với danh sách `[3, 6, 9, 12, 15]`, dùng `Stream.gather` tính:

1. `windowFixed(2)` → `[[3,6],[9,12],[15]]`.
2. `windowSliding(3)` → `[[3,6,9],[6,9,12],[9,12,15]]`.
3. `scan(() -> 0, Integer::sum)` → `[3,9,18,30,45]`.
4. So sánh ý nghĩa của `fold` và `reduce`; lý giải khi nào phép reduction phải giữ encounter order.

**Yêu cầu:** chạy trên JDK 24+ không preview, dùng test assertions thay vì chỉ đọc kết quả console.

### Bài tập B — Scoped context

Trên JDK 25+:

1. Bind `RequestContext("req-A", "tenant-A")` và xử lý một pipeline.
2. Bind `RequestContext("req-B", "tenant-B")` trong một invocation riêng, chạy đồng thời hai requests.
3. Xác nhận không có kết quả nào chứa `tenantId` của request khác.
4. Kiểm tra `CTX.isBound() == false` sau khi thoát từng dynamic scope.
5. Chạy lại với `Gatherers.mapConcurrent` và **explicit context capture**.

**Yêu cầu:** biến context phải immutable, không bind một mutable map chia sẻ, không chấp nhận tenant ID do client tự khai báo mà không có authentication.

### Bài tập C — StructuredTaskScope preview

Chỉ khi được phép dùng JDK 27 preview:

1. Mở một `StructuredTaskScope` bên trong `ScopedValue.where(...).call`.
2. Fork hai tác vụ có các độ trễ khác nhau nhưng đều đọc cùng context.
3. Kiểm tra `join` và tổng hợp kết quả bằng một `Stream/Gatherer`.
4. Làm một tác vụ cố ý ném exception: ghi nhận chính sách hủy và exception propagate, không báo thành công sai.
5. Đặt thời hạn cho scope và timeouts ở I/O layer; xác nhận không còn orphan task sau khi scope đóng.

**Không** đem cú pháp `new StructuredTaskScope.ShutdownOnFailure` của JDK 23 vào bài này.

### Bài tập D — Lựa chọn kiến trúc

Cho một API thực hiện:

```text
request -> auth/trace -> fetch inventory + fetch price
        -> enrich 100 items -> window(10) -> response
```

Hãy đề xuất:

- Tác vụ nào thuộc **structured task group** và vì sao?
- Context nào nên truyền bằng **ScopedValue**, context nào nên là tham số tường minh?
- Có nên dùng `Gatherers.mapConcurrent` với 100 items không? Chọn `maxConcurrency` theo **DB/API quotas** và connection pool ra sao?
- Khi pricing fail, làm sao hủy inventory và không trả dữ liệu nửa vời?
- Mốc release nào cho phép bỏ `--enable-preview` và phần nào trên JDK 27 vẫn cần preview?
- Các metrics nào cần có trước khi chấp nhận rollout: p99, throughput, timeout, errors, pending tasks, memory?

## 19. Checklist áp dụng hiện nay

1. **Đúng release:** Java 23 có Gatherers/ScopedValue/Structured Concurrency preview; JDK 27 có Gatherers/ScopedValue chính thức nhưng Structured Concurrency vẫn preview.
2. **Stream cho dữ liệu:** stream operations lazy, single-use, không mặc nhiên concurrent.
3. **Gatherer cho biến đổi trung gian:** dùng `windowFixed/windowSliding/scan/fold` trước khi tự viết custom stateful gatherer.
4. **Kiểm soát window size:** tránh cấp phát quá lớn và phân biệt output list unmodifiable.
5. **`mapConcurrent` cho independent mapper calls:** chọn max concurrency theo downstream budget, không coi đây là global rate limiter.
6. **Phân biệt parallel stream với virtual-thread mapper:** benchmark theo loại CPU/I/O thật.
7. **ScopedValue có phạm vi:** dùng `where(...).run/call` từ JDK25+, giữ key private và bind immutable context.
8. **Không tự tin vào context inheritance:** executor/`mapConcurrent` cần explicit capture/rebind nếu contract không bảo đảm.
9. **StructuredTaskScope khi có cha–con thật:** fork/join/close, failure/cancel policy, deadline; trên JDK27 cần preview.
10. **Dùng cú pháp hiện hành:** không copy `runWhere/callWhere/ShutdownOnFailure` preview cũ vào JDK27.
11. **Đúng error model:** hủy là best effort với I/O không đáp ứng interruption; thiết kế timeouts/idempotency.
12. **Giữ thứ tự đúng kỳ vọng:** `mapConcurrent` giữ encounter order nhưng side effects không có transaction guarantee.
13. **Giám sát đủ:** traces, p95/p99, errors, in-flight tasks, CPU, GC/RSS và downstream saturation.
14. **Không thêm preview vô ý:** nếu dự án cấm preview, vẫn có thể dùng Gatherer + ScopedValue + virtual thread executor ổn định.
15. **Kiểm thử tính an toàn và dữ liệu:** không lẫn tenant/trace giữa các request, không để credentials sống quá request.
16. **Chọn JDK còn được hỗ trợ:** học từ Java 23 nhưng áp dụng API chính thức của release hiện tại khi xây sản phẩm mới.

## 20. Tài liệu chính thức và nguồn theo phiên bản

1. [Oracle JDK 23 Release Notes](https://www.oracle.com/java/technologies/javase/23-relnote-issues.html): mốc **JEP 473 (Gatherers 2nd Preview), JEP 480 (Structured Concurrency 3rd Preview), JEP 481 (Scoped Values 3rd Preview)**.
2. [OpenJDK — JEP 473: Stream Gatherers (Second Preview)](https://openjdk.org/jeps/473), [Oracle JDK 23 — Gatherers API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/stream/Gatherers.html): bối cảnh 2024 của hướng phát triển stream.
3. [OpenJDK — JEP 485: Stream Gatherers](https://openjdk.org/jeps/485), [Oracle JDK 24 — Gatherers API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html), [Oracle JDK 27 — Gatherers API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html): **API chính thức** và hành vi `window/scan/fold/mapConcurrent`.
4. [Oracle JDK 27 — Gatherer API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): `initializer/integrator/combiner/finisher`, `ofSequential` và downstream short-circuit.
5. [OpenJDK — JEP 481: Scoped Values (Third Preview)](https://openjdk.org/jeps/481), [Oracle JDK 23 — ScopedValue API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/ScopedValue.html): cú pháp preview lịch sử và structured inheritance.
6. [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506), [Oracle JDK 25 — ScopedValue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html), [Oracle JDK 27 — ScopedValue API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): **API chính thức** `where/run/call`, lexical binding, lifetime, thread safety.
7. [OpenJDK — JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480), [Oracle JDK 23 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): nhận diện thiết kế preview Java 23, không dùng nguyên code cũ trên JDK mới.
8. [OpenJDK — JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533), [Oracle JDK 27 — StructuredTaskScope API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [Oracle JDK 27 — Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): trạng thái preview **JDK 27**, `open/fork/join/close`, `Joiner` và ScopedValue inheritance.
9. [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): virtual threads chính thức từ JDK 21.
10. [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): cải tiến runtime JDK 24, giúp hiểu vì sao concurrency performance còn phụ thuộc JVM release và locking patterns.
11. [Oracle JDK 27 — Stream API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Stream.html): lazy evaluation, single-use, encounter order, terminal operations.
12. [Oracle JDK 27 — Executors API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html), [Oracle JDK 27 `jcmd`](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): executor/virtual threads và khả năng quan sát task runtime.

**Kết luận:** `Stream/Gatherer` mô tả **cách dữ liệu được biến đổi**; `ScopedValue` mô tả **ngữ cảnh đọc hợp lệ trong phạm vi nào**; virtual threads/structured concurrency mô tả **tác vụ thực thi và kết thúc theo quan hệ nào**. Trên Java hiện đại, **Stream Gatherers và Scoped Values đã chính thức**, còn **Structured Concurrency trong JDK 27 vẫn preview**. Dùng đúng lớp công cụ và **chủ động truyền ngữ cảnh ở các ranh giới thread không được đặc tả**, thay vì kết hợp bốn API theo giả định mọi thứ tự đồng bộ.
