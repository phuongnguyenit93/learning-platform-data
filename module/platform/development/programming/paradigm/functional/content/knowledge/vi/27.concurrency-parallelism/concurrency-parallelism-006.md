# Phép toán chặn, nhóm luồng dùng chung và giới hạn của parallelStream

Trong Java, thêm `.parallel()` hoặc thay `stream()` bằng `parallelStream()` có thể làm một pipeline sử dụng nhiều luồng để xử lý dữ liệu. Điều này hấp dẫn khi hệ thống cần tăng tốc. Nhưng nếu callback **đọc cơ sở dữ liệu đồng bộ, chờ HTTP, ngủ, đợi khóa hoặc đợi một Future**, việc song song hóa không đơn giản là “thêm thread để chạy nhanh hơn”. Những tác vụ **bị chặn** không làm việc tính toán trong lúc chờ; chúng có thể giữ tài nguyên thực thi của **nhóm luồng dùng chung**, gây tranh chấp với các tác vụ không liên quan.

Ví dụ dễ gây hiểu nhầm:

~~~java
List<Result> results = ids.parallelStream()
    .map(id -> repository.loadById(id)) // I/O đồng bộ, có thể chặn.
    .toList();
~~~

Đoạn mã trông như một phép `map` chức năng, nhưng `repository.loadById` có thể chiếm một luồng trong lúc chờ kết nối mạng. Nếu nhiều request đồng thời thực hiện pipeline tương tự, chúng có thể cạnh tranh cùng tài nguyên thực thi và cùng giới hạn kết nối của repository. `parallelStream` không cho phép ta chỉ định rõ một pool độc lập, timeout cho từng thao tác, hay giới hạn số truy vấn đang bay chỉ bằng cú pháp trên.

Bài học thuộc chương **Đồng thời và song song** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ kết nối tính thuần của hàm, dữ liệu bất biến, phép gộp kết hợp và lazy evaluation với **lựa chọn mô hình thực thi**. Mục đích là biết khi nào `parallelStream` phù hợp cho phép tính CPU, khi nào nó làm tình hình tệ hơn vì chặn, và cách dùng `ExecutorService` hoặc các cơ chế chuyên dụng để kiểm soát I/O.

Các ví dụ lấy **Java 17** làm mốc. Không dựa vào virtual threads vì đó không phải tính năng chính thức của Java 17; Java 21 sẽ được nhắc ở phần so sánh phiên bản. Những chi tiết của Fork/Join và common pool được mô tả theo cách triển khai thông dụng của JDK, đồng thời phân biệt rõ **hợp đồng API** với **đặc điểm triển khai**.

## 1. Mục tiêu sau bài học

Bạn cần có thể:

- Phân biệt **đồng thời** (*concurrency*), **song song** (*parallelism*) và **phép toán chặn** (*blocking operation*).
- Mô tả cách một terminal operation kích hoạt pipeline `parallelStream` và vì sao nó không đồng nghĩa với “một thread cho mỗi phần tử”.
- Giải thích vai trò của `ForkJoinPool.commonPool()` trong triển khai phổ biến, việc các tác vụ cạnh tranh tài nguyên và giới hạn của việc kiểm soát pool.
- Phân biệt phép biến đổi **CPU-bound, thuần, không trạng thái** với callback **blocking I/O** hoặc callback có hiệu ứng.
- Nhận diện hậu quả của `Thread.sleep`, `Future.get`, JDBC, HTTP đồng bộ, khóa và semaphore khi chạy trên pool hữu hạn.
- Giải thích vì sao `parallelStream` không tự cung cấp **backpressure, timeout, retry, idempotency, cancellation hoặc bảo đảm đúng một lần**.
- Chọn collector, reduction, nguồn `Spliterator` và các thao tác giữ thứ tự phù hợp cho pipeline song song.
- Thiết kế xử lý I/O bằng executor có quy tắc vòng đời, giới hạn số tác vụ đang xử lý và chính sách lỗi rõ ràng.
- Đo **latency, throughput, allocation, thời gian chờ và mức sử dụng tài nguyên** trước khi chọn chiến lược thực thi.

## 2. Đồng thời, song song và chặn là ba trục khác nhau

**Đồng thời** nghĩa là nhiều công việc có thể *đang trong quá trình thực hiện* và xen kẽ nhau. **Song song** nghĩa là tại một thời điểm thực sự có nhiều công việc chạy trên các tài nguyên tính toán khác nhau. **Chặn** nghĩa là luồng đang thực thi không thể tiến hành công việc hiện tại cho đến khi một điều kiện bên ngoài được thỏa.

~~~text
Đồng thời (một CPU, lịch thực thi xen kẽ):
Thread A: [làm] [chờ]       [làm]   [xong]
Thread B:       [làm] [làm] [chờ]   [xong]

Song song (hai CPU/core có thể chạy cùng lúc):
Core 1:  [A xử lý tính toán] [A tiếp tục]
Core 2:  [B xử lý tính toán] [B tiếp tục]

Chặn I/O (luồng giữ chỗ nhưng không tính toán):
Worker:  [gửi yêu cầu] [===== chờ mạng =====] [nhận kết quả]
CPU:     [việc khác có thể cần tài nguyên thực thi riêng]
~~~

Một ứng dụng có 200 yêu cầu HTTP đang chờ là **đồng thời**, nhưng không cần 200 phép tính CPU chạy **song song**. Ngược lại, phép tính tổng của một mảng lớn có thể tận dụng nhiều core trong thời gian ngắn mà không cần I/O.

### Phân loại vài thao tác

| Thao tác | Thường chủ yếu bị giới hạn bởi | Có thể chặn luồng? |
| --- | --- | --- |
| Tính hash, lọc số, biến đổi ma trận | CPU và băng thông bộ nhớ | Thường không chờ I/O |
| `Thread.sleep(...)` | Thời gian chờ | Có; luồng ngủ |
| JDBC `executeQuery()` | Database/kết nối/mạng | Có thể chặn |
| `HttpClient.send(...)` | Mạng và máy chủ | Có thể chặn |
| `Future.get()` | Công việc khác hoàn tất | Có thể chặn |
| `BlockingQueue.take()` | Phần tử xuất hiện trong queue | Có thể chặn |
| `Semaphore.acquire()` | Giấy phép được trả | Có thể chặn |
| `synchronized` khi có tranh chấp | Khóa bị giữ bởi luồng khác | Có thể chặn |
| `HttpClient.sendAsync(...)` | Mạng nhưng trả một future ngay | Bản thân lời gọi khởi tạo thường không đợi phản hồi; xử lý tiếp theo phải được tổ chức đúng |

Chỉ nhìn loại trả về của callback không đủ. Hai hàm đều có kiểu `Function<Id, Result>` nhưng một hàm tính toán thuần, hàm còn lại thực hiện I/O đồng bộ. Chính **hành vi** mới quyết định mô hình thực thi phù hợp.

## 3. `parallelStream` thay đổi cách thực thi, không thay đổi mô hình dữ liệu

~~~java
import java.util.List;

class SequentialAndParallel {
    static List<Integer> squares(List<Integer> numbers) {
        return numbers.stream()
            .map(n -> n * n)
            .toList();
    }

    static List<Integer> squaresParallel(List<Integer> numbers) {
        return numbers.parallelStream()
            .map(n -> n * n)
            .toList();
    }
}
~~~

Cả hai cùng biểu diễn chuỗi biến đổi **List → Stream → map → List**. Khác biệt là pipeline thứ hai được đánh dấu **parallel**, cho phép thực thi tác vụ trên nhiều luồng.

Các điểm dễ nhầm:

1. `parallelStream()` không lập tức duyệt phần tử khi chưa có terminal operation. Pipeline Stream nhìn chung được thực thi khi có `toList`, `sum`, `collect`, `reduce` hoặc terminal khác.
2. `parallel()` là thao tác cấu hình chế độ pipeline, không có nghĩa “bắt đầu chạy nền”. Lời gọi terminal bình thường vẫn **chờ công việc được hoàn tất** rồi mới trả giá trị.
3. Không có lời hứa **mỗi phần tử chạy ở một thread riêng**. Runtime có thể chia dãy thành những phần việc lớn và phân phối lên các worker.
4. Luồng gọi terminal operation cũng có thể tham gia xử lý. Không được mặc định toàn bộ callback chỉ chạy trên worker của một pool.
5. Với nguồn có encounter order và terminal giữ thứ tự như `toList`, **thứ tự giá trị kết quả** có thể được bảo toàn dù **thứ tự/thời điểm chạy callback** không được bảo đảm như vòng lặp tuần tự.

### Stream không phải Future

~~~java
long sum = java.util.stream.LongStream.rangeClosed(1, 1_000)
    .parallel()
    .sum();

System.out.println(sum); // 500500
~~~

`sum()` trả một `long` sau khi tính xong. Đây không phải một API trả `Future<Long>` để caller tiếp tục rồi nhận kết quả sau. Nếu ứng dụng cần điều phối nhiều tác vụ không đồng bộ, phải dùng abstraction phù hợp (chẳng hạn `CompletableFuture` hoặc một executor) thay vì giả định `parallelStream` tự quản lý vòng đời tác vụ bất đồng bộ.

## 4. Fork/Join: chia nhỏ công việc và kết hợp kết quả

Trong triển khai Java phổ biến, các stream song song sử dụng cơ chế **Fork/Join** để chia những phần dữ liệu thành tác vụ nhỏ rồi kết hợp kết quả.

~~~text
                    [0 .. 999]
                      /    \
               [0 .. 499]  [500 .. 999]
                 /  \         /   \
             [0..249] ...   ...  [750..999]
                 │                │
                 ▼                ▼
            worker tính         worker tính
                 └── combine ... ┘
                        │
                        ▼
                  kết quả cuối
~~~

`ForkJoinPool` được thiết kế chủ yếu để thực thi các tác vụ **chia nhỏ, xử lý rồi kết hợp**. Nó dùng cơ chế **work stealing**: khi một worker cạn tác vụ cục bộ, nó có thể lấy việc từ các hàng đợi worker khác.

Điều này thường phù hợp với những phép tính:

- Dữ liệu lớn, dễ chia.
- Mỗi phần tử thực hiện công việc CPU đáng kể.
- Callback thuần/không chia sẻ mutable state.
- Kết quả có thể kết hợp theo quy luật thích hợp.

Ví dụ một phép tổng với kiểu primitive:

~~~java
import java.util.stream.LongStream;

long count = LongStream.range(0, 1_000_000)
    .parallel()
    .filter(n -> n % 3 == 0)
    .count();

System.out.println(count); // 333334
~~~

Ở đây không có database, file, mạng hay trạng thái ngoài callback. Runtime có thể chia công việc; kết quả đếm vẫn được xác định rõ.

**Fork/Join không có nghĩa mọi callback thích hợp để chạy song song**. Nếu một nhánh giữ worker vì chờ kết nối hoặc một task khác, worker ấy không còn rảnh để nhận thêm tính toán trong lúc bị chặn.

## 5. Nhóm luồng dùng chung: `ForkJoinPool.commonPool()`

JDK cung cấp một `ForkJoinPool` dùng chung trong quá trình chạy Java:

~~~java
import java.util.concurrent.ForkJoinPool;

ForkJoinPool common = ForkJoinPool.commonPool();

System.out.println(
    "Configured parallelism: " +
    common.getParallelism()
);

System.out.println(
    "Common pool parallelism: " +
    ForkJoinPool.getCommonPoolParallelism()
);
~~~

Trong các triển khai JDK thông dụng, công việc của ordinary parallel stream chạy thông qua cơ chế Fork/Join, thường chia sẻ **common pool** và có thể còn sử dụng thread khởi tạo phép tính. Common pool cũng được nhiều API bất đồng bộ dùng theo mặc định, ví dụ các nhánh `CompletableFuture.supplyAsync(...)` khi không truyền executor, tùy môi trường và chi tiết cài đặt.

### Shared không có nghĩa “một pool cho mỗi lời gọi”

~~~text
Request A ── parallelStream() ──┐
                               │
Request B ── parallelStream() ──┼── cùng tài nguyên xử lý thông dụng
                               │     ForkJoinPool.commonPool()
Job định kỳ ─ parallelStream() ─┤          /     |     \
                               │       worker worker worker
Async task ── supplyAsync() ───┘
~~~

Nếu request A chứa nhiều callback chặn, request B và công việc nền có thể chịu ảnh hưởng về **thời gian xếp hàng, độ trễ và mức sử dụng CPU**. Đây là bài toán **tranh chấp tài nguyên dùng chung**, không thể phát hiện bằng cách chỉ đọc một pipeline riêng lẻ.

### Phân biệt hợp đồng Stream và chi tiết pool

**Hợp đồng Stream API không cho phép người gọi chỉ định executor qua `parallelStream()` hoặc `parallel()`.** Cách triển khai stream song song dùng pool nào và phối hợp thread gọi ra sao là chi tiết cần xem trên JDK đang chạy; không nên viết hợp đồng thư viện dựa vào một giả định chưa được đảm bảo.

Đặt một stream song song trong `ForkJoinPool.submit(() -> stream.parallel()...)` đôi khi dẫn tới việc nó dùng pool đang thực thi trong các JDK nhất định, nhưng **đó không phải một API stream chính thức để cấu hình pool độc lập**. Nếu cần ranh giới thực thi, hạn mức hoặc vòng đời có thể dựa vào hợp đồng, hãy thiết kế bằng `ExecutorService`, `CompletableFuture` với executor tường minh hoặc một framework xử lý phù hợp.

### Kích thước common pool không phải giới hạn I/O lý tưởng

Giá trị `getCommonPoolParallelism()` đại diện mức song song đích của pool, không nói “bao nhiêu kết nối DB nên chạy”, “bao nhiêu truy vấn mỗi request” hoặc “mọi luồng trong hệ thống có đúng bằng số ấy”. JVM/container, cấu hình pool, đặc tính nguồn và cách hệ thống dùng các pool khác đều ảnh hưởng.

Không nên sửa `java.util.concurrent.ForkJoinPool.common.parallelism` như cách tối ưu mặc định cho một API chỉ vì callback bên trong đang chặn: thay đổi common pool có thể ảnh hưởng toàn ứng dụng và vẫn không giải quyết giới hạn kết nối, timeout hoặc chính sách retry.

## 6. Thử quan sát thread: ví dụ minh họa, không phải phép đo

~~~java
import java.util.List;
import java.util.stream.IntStream;

public class ParallelThreadObservation {
    public static void main(String[] args) {
        List<String> observations =
            IntStream.range(0, 12)
                .parallel()
                .mapToObj(n ->
                    n + ":" + Thread.currentThread().getName()
                )
                .toList();

        observations.forEach(System.out::println);
    }
}
~~~

Chạy thử có thể thấy `main` và một số worker; thứ tự tên thread cụ thể, số lượng worker thực sự tham gia và cách chia công việc **không phải kết quả được chuẩn hóa để kiểm thử**.

`toList()` trên một stream có encounter order như `IntStream.range` trả danh sách theo thứ tự gặp của các giá trị nguồn, mặc dù callback có thể được đánh giá trên nhiều luồng. Không nên đánh đồng:

- **Thứ tự phần tử trong kết quả**.
- **Thứ tự callback bắt đầu**.
- **Thứ tự callback hoàn thành**.
- **Tên và số lượng thread được dùng**.

Một phép đo hiệu năng phải quan sát workload thực, không dựa trên vài dòng tên thread in ra. Đặc biệt, `System.out.println` trong callback là **I/O có khóa**, có thể làm sai lệch phép đo tốc độ song song.

## 7. Phép toán chặn làm gì với worker của pool hữu hạn?

Một callback chặn khiến thread thực thi phải **đợi** thay vì tiếp tục xử lý phần việc khác:

~~~java
import java.util.concurrent.TimeUnit;

static String slowLookup(int id) {
    try {
        TimeUnit.MILLISECONDS.sleep(100);
        return "item-" + id;
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("lookup interrupted", ex);
    }
}
~~~

Đây là mô phỏng **thời gian chờ**, không phải truy cập mạng. Việc ngủ 100 ms không tiêu tốn 100 ms CPU tính toán hữu ích; nó giữ đường thực thi của luồng đang chờ.

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<String> fetched = IntStream.range(0, 20)
    .parallel()
    .mapToObj(id -> slowLookup(id))
    .toList();
~~~

Về mặt kết quả, pipeline có thể tạo danh sách 20 chuỗi đúng thứ tự số. Nhưng để hoàn tất, nó phải thực hiện đủ 20 lần chờ. **Số lượng tác vụ chặn đồng thời, số worker sẵn có và các công việc khác dùng chung pool** ảnh hưởng rất lớn đến thời gian hoàn thành.

### Không đơn giản là “chặn một worker bằng mất một core”

Khi worker chờ mạng hoặc ngủ, CPU có thể chạy luồng khác. Vấn đề chính là **pool có số lượng phần việc đang thực thi bị giới hạn**; worker bị chặn không tiến hành các tác vụ của pool trong thời gian đó. Có những cơ chế bù trừ nhất định trong Fork/Join khi nhận biết tác vụ chặn, nhưng không được giả định pool có thể hoặc sẽ tự tạo vô hạn worker để bù mọi lời gọi I/O tùy ý.

### Điểm nghẽn có thể nằm sau JVM

Giả sử database chỉ có 10 kết nối trong pool, còn pipeline cố chạy 100 truy vấn đồng thời. Một phần lời gọi có thể chờ lấy kết nối, database có thể phải xử lý nhiều truy vấn nặng hơn, và throughput **không tăng tương ứng với số thread**.

**Song song hóa nhiều hơn chỉ có ích khi hệ thống phía sau và tài nguyên thực thi có thể tiếp nhận nó.** Có trường hợp tăng concurrency làm *latency trung bình*, *p95* và khả năng timeout tệ hơn.

## 8. Các loại chặn thường gặp trong pipeline thực tế

| Nguồn chặn | Ví dụ | Điều cần kiểm soát |
| --- | --- | --- |
| HTTP đồng bộ | `HttpClient.send(...)` | Kết nối, thời hạn, retry, máy chủ nhận tải |
| JDBC/ORM | `DataSource.getConnection()`, query | Pool kết nối, transaction, timeout DB |
| Đọc tệp đồng bộ | `InputStream.read(...)` | Giới hạn I/O, đóng tài nguyên |
| Chờ khóa | `synchronized`, `Lock.lock()` | Phạm vi khóa, thứ tự khóa, contention |
| Chờ task khác | `Future.get()`, `CompletableFuture.join()` | Dependency graph, starvation, timeout |
| Chờ điều kiện | `BlockingQueue.take()`, `Semaphore.acquire()` | Khả năng tiến triển, hủy, interruption |
| Chờ chủ động | `Thread.sleep(...)` | Sử dụng tài nguyên thực thi vô ích trong lúc chờ |

Nhiều loại chặn không có cùng cách giải quyết. Ví dụ, một HTTP client bất đồng bộ có thể không giữ thread gọi trong lúc chờ phản hồi, nhưng vẫn phải **giới hạn request**, theo dõi timeout và xử lý lỗi khi nhận kết quả. Dùng một executor riêng với nhiều platform threads cũng vẫn có thể dẫn tới hàng đợi lớn hoặc hết kết nối.

## 9. Cạnh tranh với công việc `CompletableFuture` mặc định

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Long> future =
    CompletableFuture.supplyAsync(() -> calculate());

long value = future.join();
~~~

Khi không truyền executor, nhiều thao tác `CompletableFuture` bất đồng bộ dùng executor mặc định (thông thường là common Fork/Join pool, với ngoại lệ tùy cấu hình/JDK). Nếu cùng JVM còn có parallel streams dùng pool ấy, chúng có thể **chia sẻ và cạnh tranh worker**.

Ví dụ kiến trúc đáng xem xét:

~~~text
API A
  └── request handler
       └── parallelStream()
            └── repository.load()  ← blocking

API B
  └── supplyAsync(compute)         ← cần worker để chạy CPU

Job C
  └── parallelStream()
       └── aggregate()            ← cần worker để gộp kết quả
~~~

Khi API A tạo nhiều chờ đồng thời, độ trễ của B và C có thể tăng dù B/C không trực tiếp sử dụng repository. Đây là lý do cần đánh giá **tác động toàn JVM**, không chỉ benchmark một request đơn lẻ.

### Chỉ định executor khi cần kiểm soát

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;

ExecutorService ioExecutor =
    java.util.concurrent.Executors.newFixedThreadPool(8);

CompletableFuture<String> loaded =
    CompletableFuture.supplyAsync(
        () -> slowLookup(7),
        ioExecutor
    );

// Cần shutdown ioExecutor theo vòng đời chủ sở hữu.
~~~

Ở đây việc chọn pool được truyền **tường minh** vào `supplyAsync`. Điều đó không biến `slowLookup` thành phép toán không chặn: nó chỉ chuyển việc chặn sang những thread được bố trí cho mục đích ấy. Ngoài ra, `newFixedThreadPool` mặc định dùng hàng đợi không giới hạn; **phải giới hạn số công việc được gửi** hoặc thiết kế executor có hàng đợi bounded khi hệ thống có thể nhận tải lớn.

## 10. Chờ công việc khác trong cùng tài nguyên thực thi

Một tình huống rủi ro hơn I/O độc lập là **công việc A đang giữ worker lại chờ B**, nhưng B cũng cần có worker được cấp từ một nguồn thực thi hữu hạn.

~~~text
Pool hữu hạn

Worker 1: Task A ──► đợi Future B.get() ──► [blocked]
Worker 2: Task C ──► đợi Future D.get() ──► [blocked]

Queue:     [Task B] [Task D] [Task E] ...
             │        │
             └────────┴── cần worker để chạy nhưng worker đang chờ
~~~

Nếu scheduler không có cơ chế hỗ trợ hoặc bổ sung công suất phù hợp, cấu trúc này có thể gây **thread starvation deadlock**: các tác vụ đang chạy chờ những tác vụ không được chạy. Không phải mọi lời gọi `Future.get()` trong Fork/Join đều dẫn tới deadlock; cơ chế Fork/Join có xử lý đặc thù cho một số kiểu join và có thể bù trừ khi công việc khai báo chặn. Nhưng không được kết luận một **đường phụ thuộc lồng nhau** là an toàn chỉ vì nó nằm trong `parallelStream`.

### Một thiết kế cần tránh

~~~java
// Minh họa cấu trúc có nguy cơ; không dùng làm công thức production:
ids.parallelStream()
    .map(id -> {
        Future<Result> future = submitToSharedPool(id);
        return future.get(); // Chặn đợi một việc ở cùng pool hữu hạn.
    })
    .toList();
~~~

Đoạn trên không phải khối Java hoàn chỉnh: `submitToSharedPool`, `Result` và chính sách exception là những thành phần minh họa. Vấn đề thiết kế là **gửi công việc tới tài nguyên dùng chung rồi chặn cùng tài nguyên để đợi nó**.

Nếu có quan hệ phụ thuộc, hãy làm rõ đồ thị task, giới hạn tải và cơ chế chờ. Với `CompletableFuture`, dùng các thao tác `thenApply`, `thenCompose` và `allOf` để mô tả phụ thuộc mà không tự gọi `get()` trong mỗi callback xử lý phần tử; vẫn cần quản lý executor và thời hạn.

### Không giải bài toán bằng cách tăng vô hạn thread

Tăng số worker chỉ **đẩy giới hạn ra xa hơn**. Nếu số task chờ tăng theo số request hoặc nguồn phụ thuộc không tiến triển, hệ thống vẫn có thể bị đầy pool, queue, connection hay bộ nhớ. Lời giải bền vững bắt đầu từ **phụ thuộc task và cơ chế cấp tải có giới hạn**.

## 11. Trường hợp `parallelStream` phù hợp: CPU-bound và phép gộp đúng luật

Một pipeline có thể hưởng lợi từ thực thi song song khi có **nhiều dữ liệu, mỗi phần tử xử lý tương đối nặng và kết quả có thể gộp độc lập**.

~~~java
import java.util.stream.LongStream;

public final class PureCpuAggregation {
    private PureCpuAggregation() {}

    static long mix(long input) {
        long x = input;
        for (int i = 0; i < 120; i++) {
            x ^= x << 13;
            x ^= x >>> 7;
            x ^= x << 17;
        }
        return x;
    }

    static long checksumSequential(int size) {
        return LongStream.range(0, size)
            .map(PureCpuAggregation::mix)
            .reduce(0L, (a, b) -> a ^ b);
    }

    static long checksumParallel(int size) {
        return LongStream.range(0, size)
            .parallel()
            .map(PureCpuAggregation::mix)
            .reduce(0L, (a, b) -> a ^ b);
    }

    public static void main(String[] args) {
        long a = checksumSequential(100_000);
        long b = checksumParallel(100_000);
        System.out.println(a == b); // true
    }
}
~~~

Tại sao có thể suy luận về kết quả?

- `mix` chỉ phụ thuộc `input`, không ghi file, sửa biến dùng chung hay đọc đồng hồ.
- `LongStream.range` dễ chia thành những dải con.
- Phép XOR trên `long` có phần tử đơn vị `0L`, có tính kết hợp và giao hoán.
- Dù cách chia nhánh khác nhau, cùng các giá trị đầu vào có cùng checksum.

Đây là ví dụ **đúng về cấu trúc**, không phải lời cam kết song song sẽ nhanh hơn tuần tự với `100_000` phần tử trên mọi máy. Hiệu năng còn phụ thuộc số core, memory bandwidth, overhead splitting, JVM warmup và các tiến trình đang chạy.

### “Đúng kết quả” và “đáng dùng parallel” là hai quyết định

Một phép toán chỉ cộng vài trăm số có thể đúng khi chạy song song, nhưng chi phí tạo và gộp task lớn hơn phần việc hữu ích. `parallelStream` nên là **lựa chọn dựa trên workload**, không phải thuộc tính mặc định của mọi collection.

## 12. Nguyên lý Amdahl và chi phí phối hợp

Ngay cả một workload CPU-bound cũng có phần không thể song song hóa: kiểm tra đầu vào, đọc nguồn, khởi tạo, tạo kết quả, serialize response hoặc một phần thuật toán tuần tự.

Với `f` là tỷ lệ công việc có thể song song hóa và `p` là số đơn vị xử lý, giới hạn lý tưởng thường được minh họa bằng **định luật Amdahl**:

\[
S(p)\leq
\frac{1}{(1-f)+\frac{f}{p}}
\]

Nếu 80% tổng thời gian có thể song song hóa (`f = 0.8`) và có 8 đơn vị xử lý:

\[
S(8)\leq\frac{1}{0.2+0.8/8}
=\frac{1}{0.3}\approx3.33
\]

Giới hạn này **chưa tính thêm overhead** của phân chia tác vụ, luồng cạnh tranh bộ nhớ, allocation, cache miss, GC và đồng bộ. Trên workload thực, lợi ích có thể nhỏ hơn, bằng không hoặc âm.

Với I/O-bound, tăng số request đang bay đôi khi cải thiện throughput tới một ngưỡng, nhưng Amdahl của CPU **không đủ để dự đoán hiệu năng** vì có các giới hạn khác: connection pool, server, rate limit, giới hạn file descriptor và thời gian chờ.

### Đánh giá đúng lợi ích

Thay vì hỏi “có bao nhiêu core?”, cần hỏi:

1. Bao nhiêu phần trăm thời gian là CPU thực sự?
2. Bao nhiêu thời gian đang chờ I/O hoặc đợi khóa?
3. Chia dữ liệu có rẻ không?
4. Việc gộp kết quả có phải điểm nghẽn không?
5. Có workload khác đang dùng pool/CPU không?
6. Thay đổi có cải thiện *throughput toàn hệ thống* hay chỉ một benchmark đơn lẻ?

## 13. Nguồn dữ liệu và `Spliterator` quyết định khả năng chia việc

Stream song song dựa vào `Spliterator` của nguồn để duyệt hoặc chia phần tử thành các nhánh. Những đặc tính như `SIZED`, `SUBSIZED`, `ORDERED` và khả năng `trySplit()` có ảnh hưởng đến hiệu quả.

~~~java
import java.util.List;
import java.util.Spliterator;

List<Integer> values = List.of(10, 20, 30, 40);

Spliterator<Integer> split = values.spliterator();

System.out.println(split.hasCharacteristics(Spliterator.ORDERED));
// true

System.out.println(split.estimateSize()); // 4
~~~

### Hai nguồn cùng N phần tử nhưng không có cùng chi phí

- `IntStream.range(...)` hoặc mảng có kích thước và ranh giới rõ, thường thuận lợi cho việc chia dải.
- `ArrayList` hỗ trợ truy cập/splitting khá hiệu quả trên nhiều kiểu workload.
- Một nguồn đọc từng dòng qua I/O có thể phải trả giá đọc/chia nguồn, không phải lúc nào chia thành nhiều nhánh cũng hiệu quả.
- Một `Iterator` không biết kích thước hoặc một spliterator tùy biến chia kém có thể hạn chế parallel speedup.

`parallel()` **không tự khiến mọi nguồn hỗ trợ chia đều**. Nếu một spliterator không chia được, thực thi thực tế có thể vẫn chủ yếu tuần tự dù pipeline được gắn cờ parallel.

### Kích thước không phải điều kiện đủ

Một triệu phần tử có phép `n -> n + 1` rất rẻ; độ lớn của nguồn chưa chắc bù overhead của parallel stream. Ngược lại, vài nghìn phần tử có phép biến đổi CPU rất nặng có thể đáng thử song song nếu mỗi phần độc lập và có đủ công suất CPU.

## 14. Các thao tác giữ thứ tự có thể trở thành nút thắt

Một pipeline thường chứa những bước **stateful** hoặc yêu cầu bảo toàn thứ tự:

- `sorted()`: sắp xếp theo comparator.
- `distinct()`: loại trùng, có thể cần trạng thái hoặc phối hợp.
- `skip(n)` / `limit(n)`: cắt theo vị trí đối với ordered stream.
- `takeWhile(p)` / `dropWhile(p)`: cắt theo **tiền tố** của ordered stream.
- `forEachOrdered(...)`: thực hiện action theo encounter order nếu stream có thứ tự.

~~~java
import java.util.List;

List<Integer> result = List.of(8, 3, 7, 1, 6, 2)
    .parallelStream()
    .sorted()
    .limit(3)
    .toList();

System.out.println(result); // [1, 2, 3]
~~~

Kết quả đúng, nhưng `sorted` không thể chỉ nhìn ba phần tử đầu nguồn rồi bỏ hết phần còn lại mà vẫn biết ba số nhỏ nhất. Chia việc song song cho `sorted` có thể hữu ích với nguồn đủ lớn, song vẫn phải thực hiện lượng công việc và phối hợp đáng kể.

### `limit` và `skip` trên ordered parallel streams

~~~java
import java.util.stream.IntStream;

List<Integer> page = IntStream.range(0, 1_000)
    .parallel()
    .skip(500)
    .limit(20)
    .boxed()
    .toList();

System.out.println(page.get(0)); // 500
~~~

Để trả đúng vị trí 500–519, triển khai phải tôn trọng encounter order. Trên một số nguồn/pipeline, điều này gây chi phí phối hợp lớn hơn việc chọn bất kỳ 20 phần tử.

`unordered()` có thể cho phép một số tối ưu **chỉ khi thứ tự không thuộc hợp đồng nghiệp vụ**. Không được thêm `unordered()` để tăng tốc phân trang rồi vẫn giả định trang kết quả là phần tử 500–519.

### `takeWhile` và `dropWhile` càng phụ thuộc tiền tố

Trên ordered stream, `takeWhile` dừng ở phần tử đầu tiên không khớp, `dropWhile` bỏ tiền tố khớp. Ở pipeline song song, phải xác định **điểm cắt theo encounter order**, điều này có thể tốn phối hợp hơn lọc độc lập từng phần tử.

Nếu mục tiêu là “mọi phần tử có timestamp nhỏ hơn mốc”, không có bảo đảm thứ tự đầu vào, `filter` thể hiện ý nghĩa đúng hơn `takeWhile`. Ngược lại, nếu đầu vào đã sắp xếp và cần *đúng tiền tố*, không được tùy ý thay bằng cách unordered để lấy lợi ích tốc độ.

## 15. `forEach`, `forEachOrdered` và thứ tự hiệu ứng

~~~java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 5)
    .parallel()
    .forEach(System.out::println);

// Thứ tự các dòng có thể khác 1, 2, 3, 4, 5.
~~~

`forEach` trên parallel stream không cam kết thứ tự thực thi callback. Nếu cần giữ encounter order của action:

~~~java
import java.util.stream.IntStream;

IntStream.rangeClosed(1, 5)
    .parallel()
    .forEachOrdered(System.out::println);

// In theo encounter order: 1, 2, 3, 4, 5.
~~~

`forEachOrdered` có thể thêm chi phí đồng bộ hoặc giảm lợi ích song song; nó **không phải cách mặc định để tạo một danh sách kết quả**. Nếu chỉ muốn giá trị bất biến, hãy dùng `map(...).toList()`, rồi thực hiện I/O bắt buộc ở ranh giới thích hợp.

### `findFirst` và `findAny`

~~~java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt first = IntStream.range(1, 100)
    .parallel()
    .filter(n -> n % 7 == 0)
    .findFirst();

System.out.println(first.orElse(-1)); // 7
~~~

`findFirst` có ràng buộc phần tử đầu tiên nếu có encounter order. `findAny` được phép trả một phần tử khớp bất kỳ, do đó thuận lợi hơn khi thứ tự không quan trọng. Nhưng nó **không cam kết trả một phần tử khác nhau ở mỗi lần chạy**; đừng dùng tính bất định như nguồn ngẫu nhiên.

## 16. Callback có trạng thái dùng chung: lỗi đúng đắn trước lỗi hiệu năng

Đoạn mã dưới đây không an toàn:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.IntStream;

List<Integer> unsafe = new ArrayList<>();

// KHÔNG làm như sau:
IntStream.range(0, 10_000)
    .parallel()
    .forEach(unsafe::add);

// Kích thước/nội dung có thể sai hoặc phát sinh lỗi đồng thời.
~~~

`ArrayList` thông thường không hỗ trợ nhiều thread cùng sửa không đồng bộ. Một pipeline khác cũng dễ sai:

~~~java
int[] counter = {0};

// KHÔNG dùng đột biến dùng chung trong parallel map:
List<Integer> numbered = IntStream.range(0, 1_000)
    .parallel()
    .map(n -> counter[0]++) // race condition
    .boxed()
    .toList();
~~~

Đoạn thứ hai không chỉ có nguy cơ mất cập nhật; nó còn khiến kết quả mỗi phần tử phụ thuộc lịch thực thi. Một callback kiểu `IntUnaryOperator` không tự là **hàm thuần** chỉ vì có cú pháp lambda.

### Thu thập thành kết quả qua cơ chế Stream

~~~java
import java.util.List;
import java.util.stream.IntStream;

List<Integer> safe = IntStream.range(0, 10_000)
    .parallel()
    .boxed()
    .toList();

System.out.println(safe.size()); // 10000
~~~

Ở đây pipeline trả một danh sách kết quả. Với ordered source, `toList` giữ encounter order; ta không phải tự bảo vệ một `ArrayList` dùng chung trong callback.

### AtomicInteger không tự làm thuật toán đúng

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger();

List<Integer> values = IntStream.range(0, 1_000)
    .parallel()
    .map(n -> sequence.incrementAndGet())
    .boxed()
    .toList();
~~~

`AtomicInteger` giúp tăng bộ đếm **nguyên tử**, nhưng thứ tự gán số theo phần tử **không được xác định**; nó có thể gây contention và khiến kết quả khó lặp lại. Nếu mục tiêu là đánh số theo vị trí nguồn, hãy dùng chỉ số từ `IntStream.range` hoặc một phép xử lý có thứ tự tường minh, không phụ thuộc lịch chạy của worker.

**Suy luận theo dữ liệu bất biến** thường giảm nhu cầu chia sẻ state và làm phép song song dễ đúng hơn.

## 17. Phép gộp phải kết hợp: reduce khác mutation trong collector

Một phép giảm `reduce` trên stream song song phải có **identity** và **combiner** phù hợp. Ví dụ phép XOR:

~~~java
long checksum = java.util.stream.LongStream.range(0, 100)
    .parallel()
    .reduce(0L, (a, b) -> a ^ b);
~~~

Giá trị `0L` là phần tử đơn vị và XOR kết hợp được theo cách nhóm. Với phép cộng `long` thông thường, kết quả số nguyên có thể tràn theo quy tắc kiểu Java; với `Math.addExact`, phép cộng có thể ném lỗi nếu vượt miền `long`. Với số thực, **cộng `double` không kết hợp tuyệt đối do làm tròn**, nên kết quả tuần tự và song song có thể sai khác nhỏ.

### Không mutate identity của reduce

~~~java
import java.util.ArrayList;
import java.util.List;

// Sai ý tưởng khi chạy song song:
List<Integer> bad = List.of(1, 2, 3, 4)
    .parallelStream()
    .reduce(
        new ArrayList<Integer>(),
        (list, number) -> {
            list.add(number);
            return list;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

Một identity mutable bị chia sẻ và sửa như trên có thể phá yêu cầu của reduction. Nếu muốn xây collection bằng mutation **nội bộ được Stream quản lý**, hãy dùng `collect`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> good = List.of(1, 2, 3, 4)
    .parallelStream()
    .collect(Collectors.toCollection(ArrayList::new));
~~~

Collector đúng hợp đồng có `supplier` tạo accumulator, `accumulator` thêm phần tử và `combiner` gộp những accumulator cục bộ. Nó không yêu cầu một danh sách global bị nhiều worker cùng sửa.

## 18. Collector song song, `groupingBy` và `groupingByConcurrent`

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

record Event(String category, int value) {}

List<Event> events = List.of(
    new Event("A", 1),
    new Event("B", 2),
    new Event("A", 3)
);

Map<String, Long> counts = events.parallelStream()
    .collect(Collectors.groupingBy(
        Event::category,
        Collectors.counting()
    ));

ConcurrentMap<String, Long> concurrentCounts =
    events.parallelStream()
        .collect(Collectors.groupingByConcurrent(
            Event::category,
            Collectors.counting()
        ));
~~~

`groupingBy` không phải concurrent collector, nhưng vẫn có thể **đúng khi dùng với parallel stream**: runtime sử dụng những kết quả cục bộ và gộp chúng theo hợp đồng collector.

`groupingByConcurrent` cho kết quả `ConcurrentMap` và có đặc tính concurrent/unordered phù hợp. Điều đó không có nghĩa nó **luôn nhanh hơn**; chi phí contention theo khóa và nhu cầu encounter order có thể khiến phương án khác hợp lý hơn.

### Đặc tính của Collector là một hợp đồng

| Characteristic | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| `CONCURRENT` | Có thể gọi accumulator đồng thời trên cùng container | Chỉ dùng khi container/accumulator hỗ trợ thật |
| `UNORDERED` | Kết quả không bị ràng buộc bởi encounter order | Không phù hợp nếu thứ tự kết quả là yêu cầu |
| `IDENTITY_FINISH` | Bước hoàn tất là identity | Không được đánh dấu khi finisher đổi accumulator thành kiểu khác |

**Parallel-safe** không đồng nghĩa mọi accumulator đều được nhiều thread sửa đồng thời. Một collector không concurrent có thể đúng nhờ mỗi nhánh có accumulator riêng và được gộp sau đó.

Nếu yêu cầu lưu log theo thứ tự chính xác, dùng một collector concurrent unordered rồi dựa trên thứ tự iteration của Map/Set sẽ không đáp ứng hợp đồng, kể cả khi kiểm thử nhỏ tình cờ pass.

## 19. Dùng `ExecutorService` khi muốn kiểm soát nhóm luồng cho I/O chặn

Nếu thật sự cần chạy đồng thời các lời gọi I/O **đồng bộ**, một executor được sở hữu tường minh cho phép:

1. Quyết định số worker.
2. Gửi các `Callable<T>` và nhận `Future<T>`.
3. Đặt thời hạn chờ ở cấp lô hoặc cấp kết quả.
4. Xử lý từng lỗi.
5. Quy định **ai đóng executor và vào thời điểm nào**.

Đây là một chương trình Java 17 độc lập. `Thread.sleep` chỉ mô phỏng thời gian chờ, không gửi HTTP thật:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.stream.IntStream;

public class BoundedBlockingBatch {
    static String fetchSimulated(int id)
        throws InterruptedException {
        TimeUnit.MILLISECONDS.sleep(40);
        return "item-" + id;
    }

    public static void main(String[] args)
        throws InterruptedException {

        List<Callable<String>> jobs = IntStream.range(0, 12)
            .mapToObj(id -> (Callable<String>)
                () -> fetchSimulated(id))
            .toList();

        ExecutorService pool = Executors.newFixedThreadPool(4);

        try {
            List<Future<String>> futures =
                pool.invokeAll(jobs, 2, TimeUnit.SECONDS);

            List<String> results = new ArrayList<>();

            for (Future<String> future : futures) {
                if (future.isCancelled()) {
                    results.add("TIMED_OUT");
                    continue;
                }

                try {
                    results.add(future.get());
                } catch (ExecutionException ex) {
                    results.add(
                        "FAILED:" + ex.getCause().getClass()
                            .getSimpleName()
                    );
                } catch (CancellationException ex) {
                    results.add("CANCELLED");
                }
            }

            System.out.println(results);
        } finally {
            pool.shutdown();

            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }
}
~~~

Điều chương trình này minh họa:

- Chỉ có **4 worker** ở executor được tạo; các task còn lại xếp hàng.
- `invokeAll(jobs, 2, TimeUnit.SECONDS)` cố gắng hoàn thành lô trước thời hạn, hủy những task chưa hoàn thành khi hết hạn.
- Mỗi `Future` biểu diễn riêng một kết quả, lỗi hoặc việc hủy.
- Executor được tạo **trong `main` và đóng trong `finally`**; đây là vòng đời thuộc về chương trình minh họa, không phải cách quản lý một executor dùng chung cho mỗi request.

Với `InterruptedException` được khai báo ở `main`, ví dụ cho phép lỗi gián đoạn lan ra caller. Trong mã thư viện nếu **bắt** `InterruptedException` và không ném tiếp, cần cân nhắc khôi phục cờ gián đoạn bằng `Thread.currentThread().interrupt()` theo hợp đồng hiện hành.

### Ba giới hạn của ví dụ

**Thứ nhất:** `newFixedThreadPool(4)` có **hàng đợi không giới hạn**, nên 4 worker không có nghĩa hệ thống không thể tích lũy hàng triệu job trong hàng đợi. Muốn chống quá tải phải giới hạn cả **số job được gửi** và **độ sâu queue**.

**Thứ hai:** timeout/hủy bằng `Future` có thể gửi interrupt cho task, nhưng **không bảo đảm chặn I/O bên dưới sẽ lập tức dừng**. Một driver hoặc client có thể cần timeout được cấu hình ở tầng kết nối, socket, truy vấn.

**Thứ ba:** executor không giải quyết idempotency, retry, giới hạn hệ thống bên ngoài hoặc transaction. Nó chỉ cung cấp **một ranh giới thực thi dễ kiểm soát hơn** so với gọi I/O tùy ý trong common pool.

## 20. `CompletableFuture` với executor tường minh

`CompletableFuture` hữu ích khi cần **hợp thành các tác vụ bất đồng bộ**, đồng thời cho phép truyền executor nơi ta muốn kiểm soát chạy task.

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class AsyncBatchExample {
    static String load(int id) {
        try {
            TimeUnit.MILLISECONDS.sleep(40);
            return "item-" + id;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "interrupted load", ex
            );
        }
    }

    public static void main(String[] args) {
        ExecutorService ioExecutor = Executors.newFixedThreadPool(4);

        try {
            List<CompletableFuture<String>> futures =
                List.of(1, 2, 3, 4, 5, 6).stream()
                    .map(id -> CompletableFuture.supplyAsync(
                        () -> load(id),
                        ioExecutor
                    ))
                    .toList();

            CompletableFuture<Void> all =
                CompletableFuture.allOf(
                    futures.toArray(
                        new CompletableFuture<?>[0]
                    )
                );

            all.orTimeout(2, TimeUnit.SECONDS).join();

            List<String> results = futures.stream()
                .map(CompletableFuture::join)
                .toList();

            System.out.println(results);
        } finally {
            ioExecutor.shutdownNow();
        }
    }
}
~~~

Ở ví dụ:

- `supplyAsync(..., ioExecutor)` **chỉ định executor** thay vì dùng async executor mặc định.
- `allOf` tạo một future hoàn tất khi các future thành phần đã hoàn tất; nó không tự thu các kết quả thành `List<String>`.
- `join()` ở dòng `all.orTimeout(...).join()` vẫn là **điểm chờ chặn của thread gọi**. Ta dùng nó ở ranh giới chương trình ví dụ, không đặt mỗi `join` vào một callback đang chạy trong cùng executor rồi tạo phụ thuộc chéo.
- `orTimeout` có thể hoàn tất future kết hợp bằng lỗi timeout. **Nó không bảo đảm hủy/interrupt mọi tác vụ thành phần đang chạy**; chương trình thực phải có chính sách dọn dẹp riêng.

Nếu một task thất bại, `join()` có thể ném `CompletionException`; nếu future bị hủy, có thể ném `CancellationException`. Mã production cần chuyển chúng thành loại lỗi phù hợp. Việc `finally` gọi `shutdownNow()` ở ví dụ nhằm dừng một executor **do chính `main` tạo**; không áp dụng cách này cho một executor dùng chung được tiêm vào service.

### Hợp thành thay vì chờ lồng nhau

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> name =
    CompletableFuture.completedFuture("an");

CompletableFuture<String> upper =
    name.thenApply(String::toUpperCase);

CompletableFuture<Integer> length =
    upper.thenCompose(text ->
        CompletableFuture.completedFuture(text.length())
    );

System.out.println(length.join()); // 2
~~~

`thenApply` biến đổi kết quả khi có giá trị; `thenCompose` làm phẳng trường hợp bước tiếp theo trả `CompletionStage`. Các callback không có hậu tố `Async` có thể chạy trên thread hoàn tất giai đoạn trước hoặc trên thread gọi trong một số trường hợp; đừng mặc định chúng luôn được đưa vào executor mới.

Nếu cần giai đoạn CPU hoặc I/O được thực thi ở một pool cụ thể, dùng các phương thức `...Async(..., executor)` và quy định rõ chính sách phân phối, chứ không phụ thuộc tên thread quan sát từ một lần chạy.

## 21. Giới hạn đồng thời và backpressure: số worker chưa đủ

Một hệ thống có thể có executor 8 thread nhưng vẫn **xếp hàng vô hạn** nếu tốc độ nhận job cao hơn tốc độ hoàn thành. Khi đó latency tăng, bộ nhớ phình ra và request timeout hàng loạt.

~~~text
Tốc độ đến:    500 job/s
Tốc độ xử lý:  200 job/s

Trong mỗi giây: hàng đợi tăng thêm ~300 job.
Giới hạn worker = 8 KHÔNG tự giới hạn độ sâu queue.
~~~

**Backpressure** là cơ chế ngăn nguồn tiếp tục tạo/gửi việc vượt khả năng xử lý. Các chiến lược gồm:

- Dùng **bounded queue** và có chính sách khi đầy.
- Giới hạn số request đang bay bằng semaphore hoặc cơ chế bulkhead.
- Chia dữ liệu thành những lô với kích thước hữu hạn.
- Từ chối sớm (fail fast), trả tình trạng quá tải hoặc điều chỉnh tốc độ upstream.
- Điều phối bằng reactive streams hoặc queue chuyên dụng khi tải và pipeline đủ phức tạp.

### Executor có queue bounded và chính sách từ chối

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ExecutorService boundedIoPool = new ThreadPoolExecutor(
    4,                               // corePoolSize
    4,                               // maximumPoolSize
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(12),  // tối đa 12 job đang chờ
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

Executor trên nhận tối đa 4 task đang chạy và có queue chờ tối đa 12 task (bỏ qua những công việc khác liên quan tới chính sách thread lifecycle). Khi không thể nhận thêm, `AbortPolicy` ném `RejectedExecutionException` tại thời điểm submit/execute.

**Đây là một quyết định API, không phải lỗi có thể bỏ qua.** Cần bắt/ánh xạ việc từ chối thành chính sách quá tải phù hợp, không nuốt exception khiến request treo.

`CallerRunsPolicy` là một lựa chọn khác nhưng sẽ thực hiện task trên **thread gọi submit** trong một số trường hợp; điều đó có thể chặn thread nhận request và thay đổi latency. Nếu pool đã shutdown, chính sách cũng có cách xử lý riêng. Không nên chuyển sang `CallerRunsPolicy` mà không đánh giá hậu quả.

### Giới hạn lời gọi ra hệ thống bên ngoài bằng `Semaphore`

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class LimitedRepositoryAccess {
    private final Semaphore permits = new Semaphore(8);

    String load(int id) {
        boolean acquired = false;

        try {
            acquired = permits.tryAcquire(
                500, TimeUnit.MILLISECONDS
            );

            if (!acquired) {
                throw new IllegalStateException(
                    "repository is busy"
                );
            }

            return slowLookup(id);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "interrupted while waiting for permit", ex
            );
        } finally {
            if (acquired) {
                permits.release();
            }
        }
    }
}
~~~

Tại đây, **tối đa tám lời gọi đi qua vùng bảo vệ** cùng lúc trên cùng instance `LimitedRepositoryAccess`. `tryAcquire(timeout)` tránh chờ giấy phép vô hạn. `finally` trả giấy phép kể cả khi `slowLookup` thất bại.

Nhưng nếu hàng nghìn task bị submit trước, chúng vẫn có thể **chiếm chỗ trong queue hoặc worker để chờ permit**. Semaphore nội bộ chỉ giới hạn **số lời gọi vào resource**, không tự giải quyết giới hạn công việc được nhận. Đối với hệ thống chịu tải lớn, cần phối hợp cả **admission control trước lúc submit** và kích thước executor/queue.

### Kích thước pool và kết nối cần được cân đối

Nếu database pool có tám kết nối cho toàn ứng dụng, một executor tám worker chỉ dành cho một loại query có thể chiếm hết công suất ấy, làm các API khác phải chờ. Đừng lấy kích thước connection pool để suy ngược cứng nhắc rằng executor nên bằng đúng số đó; hãy tính **công việc cùng chia sẻ tài nguyên**, mức tiêu thụ mỗi request và ngân sách latency.

## 22. `ForkJoinPool.managedBlock`: công cụ chuyên biệt, không phải chữa cháy chung

Fork/Join có API:

~~~java
java.util.concurrent.ForkJoinPool.managedBlock(blocker);
~~~

với `ForkJoinPool.ManagedBlocker`. Nó cho phép thông báo cho Fork/Join framework rằng một task **có khả năng cần chặn**, để runtime có thể thực hiện các bước điều chỉnh phù hợp trong một số trường hợp.

Ví dụ minh họa đợi phần tử từ `BlockingQueue`:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ForkJoinPool;

final class ManagedQueueTake {
    private ManagedQueueTake() {}

    static <T> T takeManaged(BlockingQueue<T> queue)
        throws InterruptedException {

        final class TakeBlocker
            implements ForkJoinPool.ManagedBlocker {

            private T value;

            @Override
            public boolean isReleasable() {
                if (value != null) {
                    return true;
                }
                value = queue.poll();
                return value != null;
            }

            @Override
            public boolean block() throws InterruptedException {
                if (value == null) {
                    value = queue.take();
                }
                return true;
            }
        }

        TakeBlocker blocker = new TakeBlocker();
        ForkJoinPool.managedBlock(blocker);
        return blocker.value;
    }
}
~~~

Đây là ví dụ sử dụng **API chuyên biệt**, không phải lời khuyên bọc mọi `repository.load()` bằng `managedBlock`. Những giới hạn quan trọng:

1. Managed blocking **không làm I/O thành nonblocking**; thread vẫn có thể bị chặn.
2. Khả năng bù trừ worker phụ thuộc tình trạng pool và giới hạn tài nguyên, **không bảo đảm mở rộng vô hạn**.
3. Nó không đặt timeout của database, không hủy request HTTP và không thực hiện backpressure.
4. Cần triển khai `isReleasable`/`block` đúng contract và xử lý interruption.
5. Với workload I/O phổ biến, executor riêng hoặc async API với hạn mức rõ thường **dễ vận hành và kiểm soát hơn**.

Không nên dùng `managedBlock` như lý do để nhét một lượng I/O chặn không giới hạn vào `parallelStream`.

## 23. Pool riêng bao quanh `parallelStream`: hiểu giới hạn API

Đoạn mã đôi khi được thấy:

~~~java
import java.util.concurrent.ForkJoinPool;

ForkJoinPool customPool = new ForkJoinPool(4);

try {
    long result = customPool.submit(
        () -> data.parallelStream()
            .mapToLong(Item::value)
            .sum()
    ).join();

    System.out.println(result);
} finally {
    customPool.shutdown();
}
~~~

Ở đây `data` và `Item` là các kiểu minh họa cho một source thực tế. Một số phiên bản/triển khai JDK có thể để công việc stream song song tham gia pool của worker khởi tạo task; nhưng **`Stream.parallel()` không cung cấp overload nhận `Executor`**.

Không nên xây **hợp đồng cách ly tài nguyên quan trọng** dựa trên việc “bao một parallel stream trong `customPool.submit` chắc chắn khiến mọi callback của nó chỉ chạy trong custom pool”. Nếu điều đó cần đúng trong sản phẩm, phải kiểm tra cả tài liệu JDK mục tiêu và đặc tính triển khai, hoặc chọn mô hình cho phép **chỉ định executor tường minh** tới từng công việc.

### Đừng đồng nhất “pool riêng” với “đúng giới hạn”

Cho dù task thực sự chạy trong pool riêng, nó vẫn có thể:

- Chặn toàn bộ worker vì I/O.
- Gửi số job lớn vào queue.
- Dùng một connection pool DB chung với phần khác của ứng dụng.
- Gặp deadlock vì các task chờ nhau.
- Thất bại mà không có chính sách timeout/cancellation đúng.

Isolation của **thread** chỉ là một phần của isolation tài nguyên. Tốt hơn là quy định **ngân sách request, connection, memory, deadline và chính sách lỗi** cùng nhau.

## 24. I/O không chặn và I/O chặn chạy trên executor: khác nhau thế nào?

Hai thiết kế có thể cùng trả `CompletableFuture<T>` nhưng khác cách sử dụng thread:

### Bọc lời gọi chặn trong `supplyAsync`

~~~java
CompletableFuture<Response> future =
    CompletableFuture.supplyAsync(
        () -> blockingClient.load(id),
        ioExecutor
    );
~~~

Mã giả trên dùng `Response`, `blockingClient` và `id` như các thành phần ứng dụng. Callback **vẫn chặn một worker của `ioExecutor`** trong thời gian `load` đợi phản hồi. `supplyAsync` chỉ làm việc chờ diễn ra trên executor đã chọn thay vì thread caller.

### Dùng API bất đồng bộ do client cung cấp

Java 11+ có `java.net.http.HttpClient.sendAsync`:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .build();

HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://example.org/")
    )
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

CompletableFuture<String> bodyFuture =
    client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString()
    ).thenApply(HttpResponse::body);
~~~

`sendAsync` trả về future mà không chờ toàn bộ HTTP response theo cách `send` đồng bộ; thư viện HTTP quản lý hoạt động bất đồng bộ theo cơ chế của nó. Tuy nhiên, điều đó **không có nghĩa tuyệt đối không sử dụng thread**, cũng không loại bỏ giới hạn kết nối, số request đang bay, bộ nhớ, timeout hoặc thread dùng để xử lý response.

Ví dụ chỉ trình bày API, không yêu cầu thực hiện request thật khi học bài. `example.org` là URL minh họa. Nếu tải thực tế không thành công, future có thể hoàn thành bằng lỗi và pipeline xử lý lỗi cần hợp đồng riêng.

### Nên chọn gì?

- **CPU-bound:** xem xét tuần tự hoặc song song trên nguồn có thể chia.
- **Blocking I/O với thư viện chưa có async:** executor dành cho I/O, có hạn mức và deadline.
- **I/O có async API đáng tin cậy:** dùng API async và hợp thành các future, vẫn cần giới hạn in-flight.
- **Phối hợp CPU + I/O:** đặt rõ từng giai đoạn ở tài nguyên phù hợp, tránh chặn CPU workers để đợi network.

Không nên dùng `parallelStream` làm “bộ chuyển I/O đồng bộ thành I/O bất đồng bộ”. Nó không thay đổi bản chất blocking của callback.

## 25. Timeout, hủy và interruption là ba cơ chế khác nhau

**Timeout** nghĩa là caller quyết định không chờ quá một khoảng hoặc deadline. **Cancellation** là yêu cầu hủy một tác vụ. **Interruption** là tín hiệu hợp tác gửi đến một thread trong Java. Chúng liên quan nhau nhưng **không tự đồng nhất**.

### Future và việc gửi yêu cầu hủy

~~~java
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    String value = future.get(1, TimeUnit.SECONDS);
    use(value);
} catch (TimeoutException ex) {
    future.cancel(true); // Yêu cầu hủy, có thể interrupt task.
}
~~~

Trong ví dụ, `future` và `use` là những thành phần của chương trình bao quanh. `cancel(true)` trên `Future` yêu cầu cancellation với khả năng interrupt thread đang thực hiện; **không có bảo đảm mọi thư viện chặn sẽ giải phóng ngay**. Nếu tác vụ đang gọi driver DB, thư viện mạng hoặc chờ native I/O, nó có thể cần timeout và hỗ trợ cancellation riêng.

### CompletableFuture không biến cancellation thành interrupt

`CompletableFuture.cancel(true)` hoàn tất future ở trạng thái hủy theo hợp đồng của `CompletableFuture`, nhưng tham số `mayInterruptIfRunning` không làm cơ chế `CompletableFuture` tự interrupt computation đang chạy như `FutureTask` có thể làm. Vì vậy, thiết kế không được giả định:

~~~java
stage.cancel(true);
// Không suy ra chắc chắn blockingCall() đã bị ngắt.
~~~

Tương tự, `orTimeout(...)` có thể đánh dấu future hoàn tất lỗi timeout nhưng **không bảo đảm chặn I/O thực tế đã dừng**.

### Phản hồi interruption đúng cách

~~~java
import java.util.concurrent.TimeUnit;

static String slowOperation() {
    try {
        TimeUnit.MILLISECONDS.sleep(100);
        return "READY";
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
            "operation interrupted", ex
        );
    }
}
~~~

Khi không thể khai báo tiếp `throws InterruptedException` do chữ ký `Function`/`Supplier`, một cách là **khôi phục cờ interrupt** rồi chuyển thành ngoại lệ phù hợp. Nếu chữ ký phương thức cho phép, **ném tiếp `InterruptedException`** thường thể hiện ý nghĩa rõ hơn. Không nên nuốt interruption rồi tiếp tục tác vụ dài như chưa có chuyện gì xảy ra.

### Deadline end-to-end

Một request có thể đi qua ba bước:

~~~text
Request (deadline tổng 2 giây)
    │
    ├── chờ queue executor
    ├── chờ giấy phép semaphore
    ├── chờ connection pool
    └── chờ HTTP/DB response
~~~

Nếu mỗi bước có timeout **2 giây riêng** mà không trừ phần thời gian đã dùng, tổng thời gian có thể vượt ngân sách request. Với hệ thống thực, nên tính **thời gian còn lại theo deadline chung** và truyền xuống các lớp có thể hỗ trợ. `parallelStream` tự thân không làm công việc đó.

## 26. Quản lý vòng đời executor và tài nguyên

Một executor không nên được tạo rồi bỏ quên sau mỗi lời gọi API:

~~~java
// Không nên tạo executor mới cho mọi dòng:
for (int id : ids) {
    var executor = java.util.concurrent.Executors
        .newFixedThreadPool(4);
    executor.submit(() -> slowLookup(id));
    // Không có quy tắc shutdown và gom kết quả.
}
~~~

Thiết kế như vậy tạo quá nhiều thread/pool, khó giới hạn tải, có thể làm tiến trình không kết thúc do các worker chưa shutdown.

### Rõ ràng về ownership

| Đối tượng | Ai thường sở hữu? | Trách nhiệm |
| --- | --- | --- |
| Executor application-scoped | Composition root / tầng hạ tầng | Cấu hình, giám sát, shutdown khi ứng dụng dừng |
| Executor của một tác vụ batch độc lập | Tác vụ tạo nó | Shutdown trong `finally`, đợi/chủ động hủy |
| HTTP client hoặc data source | Tầng hạ tầng | Vòng đời connection, timeout, metrics |
| Future của một request | Thành phần điều phối request | Theo dõi kết quả, lỗi, deadline, cancellation |
| Dữ liệu thuần/record | Lõi nghiệp vụ | Không gắn việc đóng resource ngoài vào value object |

Trong **Java 17**, `ExecutorService` chưa được dùng như một đối tượng `AutoCloseable` theo hợp đồng cần dựa vào cho `try-with-resources`. Hãy viết `shutdown()`/`shutdownNow()` và `awaitTermination(...)` rõ ràng, hoặc dùng cơ chế quản lý vòng đời của framework tương ứng.

### Không shutdown executor được tiêm vào sau một request

~~~java
import java.util.concurrent.ExecutorService;

final class LookupService {
    private final ExecutorService ioExecutor;

    LookupService(ExecutorService ioExecutor) {
        this.ioExecutor = ioExecutor;
    }

    // Service dùng executor, nhưng không sở hữu quyền shutdown
    // ở cuối mỗi lời gọi; owner của executor đóng nó.
}
~~~

Chính sách ownership này quan trọng: một request không được vô tình tắt pool **đang phục vụ những request khác**. Khi sử dụng DI, hãy ghi rõ executor là **owned** hay **borrowed**.

## 27. Không đưa nhiệm vụ I/O bắt buộc vào các callback Stream

Xét một pipeline:

~~~java
orders.parallelStream()
    .map(order -> {
        auditService.record("started", order.id());
        return calculate(order);
    })
    .toList();
~~~

Đây là **mã minh họa** với `orders`, `auditService` và `calculate` do hệ thống cung cấp. Nó có ba vấn đề:

1. `map` vừa tính toán vừa thực hiện I/O, làm việc song song bị phụ thuộc dịch vụ audit.
2. Nếu terminal operation hoặc pipeline được refactor, số lần/thứ tự callback có thể không còn là nơi an toàn để gắn **hành động bắt buộc**.
3. Nếu một phép tính sau khi ghi audit thất bại, không có rollback tự động; một request retry có thể ghi audit lần nữa.

### Tách quyết định thuần khỏi hành động có hiệu ứng

~~~java
record AuditCommand(String orderId, String action) {}
record Decision(long amountCents, AuditCommand audit) {}

static Decision decide(Order order) {
    long total = calculatePure(order);
    return new Decision(
        total,
        new AuditCommand(order.id(), "CALCULATED")
    );
}
~~~

`Order` và `calculatePure` là các thành phần miền minh họa. Quan trọng là `decide` **trả dữ liệu về việc cần làm**, thay vì trực tiếp gửi audit. Một phần điều phối có thể tính các `Decision` bằng pipeline thuần rồi thực thi command theo chính sách I/O có hạn mức.

~~~text
Orders
  │
  ▼
parallelStream().map(decide)    ← CPU-bound, không ghi ngoài
  │
  ▼
List<Decision>
  │
  ▼
Imperative shell
  ├── điều phối persistence/audit
  ├── giới hạn concurrency
  ├── retry/idempotency
  └── deadline và kiểm soát lỗi
~~~

Thiết kế này tạo ranh giới dễ kiểm thử. Nhưng nó không phải bảo đảm “gửi đúng một lần”: chính phần điều phối phải có idempotency/transaction/outbox hoặc cơ chế nhất quán cần thiết.

### Không phải mọi callback có hiệu ứng đều bị cấm

`forEach` thường được dùng tại biên để thực hiện hành động lên từng phần tử. Cảnh báo là **không nên biến các callback tính toán của pipeline song song thành nơi gắn hiệu ứng nghiệp vụ bắt buộc mà không có hợp đồng về thứ tự, retry, lỗi và đồng thời**.

Với I/O vốn là mục tiêu chính, một vòng lặp tuần tự có timeout hoặc executor I/O chuyên dụng có thể rõ ràng hơn một chuỗi Stream phức tạp.

## 28. Đo hiệu năng dưới tải: latency và throughput không phải một số

Một phép đo đơn lẻ:

~~~java
long start = System.nanoTime();
long count = values.parallelStream().filter(predicate).count();
long elapsed = System.nanoTime() - start;
~~~

không đủ để khẳng định pipeline song song phù hợp production. Kết quả có thể bị ảnh hưởng bởi:

- Chưa warmup JIT, compiler optimization và GC.
- Một số terminal operation được tối ưu không gọi hết callback như người viết tưởng.
- Nguồn dữ liệu nhỏ hoặc cùng dữ liệu bị cache quá tốt.
- Common pool đang rảnh trong benchmark nhưng đang tranh chấp khi có nhiều request.
- Giá trị trả về không được tiêu thụ/kiểm tra đúng, dẫn tới tối ưu không mong muốn trong microbenchmark.
- I/O giả chỉ ngủ, không đại diện giới hạn connection/database thực.

### Cần đo các chỉ số nào?

| Chỉ số | Vì sao cần? |
| --- | --- |
| Throughput (request/s, item/s) | Hệ thống hoàn thành bao nhiêu công việc trên một đơn vị thời gian |
| Latency p50, p95, p99 | Người dùng ở đuôi phân phối chờ bao lâu |
| CPU utilization | Còn dư CPU hay đang bão hòa |
| Executor active threads, queue depth | Công việc có đang xếp hàng lâu không |
| Connection pool wait / DB latency | Điểm nghẽn nằm ngoài executor hay không |
| Allocation rate và GC pause | Pipeline có tạo nhiều object/hàng đợi hơn không |
| Timeout, rejection, cancellation | Có đang trả giá bằng lỗi hoặc mất tải |
| Số request đang bay | Mức concurrency thực tế |

### So sánh công bằng

Hãy so cùng một tập đầu vào và cùng tiêu chí correctness:

1. `stream()` tuần tự.
2. `parallelStream()` trên workload **thuần CPU-bound**.
3. Executor chuyên dụng với số worker cố định và giới hạn queue trên workload **I/O-bound**.
4. Async client nếu thư viện hỗ trợ, với số request đang bay tối đa được kiểm soát.

Với các phép toán CPU, dùng JMH và kiểm tra kết quả được tiêu thụ đúng cách. Với I/O thật, nên dùng thử nghiệm tải có deadline, tải hỗn hợp và hạ tầng thử nghiệm phù hợp; **JMH riêng cho một lời gọi mạng** có thể không đại diện bài toán vận hành.

**Không tối ưu dựa trên số thread xuất hiện trong log.** Hãy tối ưu **đường đi của dữ liệu và điểm nghẽn được đo**.

## 29. Kiểm thử điều kiện chặn theo cách xác định

Tránh kiểm thử đa luồng chỉ bằng `Thread.sleep(100)` rồi suy đoán tác vụ đã chạy xong. Khi cần xác nhận một tác vụ thật sự **đang đợi**, có thể dùng `CountDownLatch` để điều phối một cách có kiểm soát.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class BlockingContractCheck {
    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            Future<String> task = pool.submit(() -> {
                started.countDown();
                release.await();
                return "DONE";
            });

            if (!started.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("task did not start");
            }

            if (task.isDone()) {
                throw new AssertionError("task ended before release");
            }

            release.countDown();

            String result = task.get(2, TimeUnit.SECONDS);
            if (!"DONE".equals(result)) {
                throw new AssertionError("wrong result");
            }
        } finally {
            release.countDown(); // Không để task mắc kẹt nếu test lỗi.
            pool.shutdownNow();
        }
    }
}
~~~

Thay vì phụ thuộc vào số mili-giây sleep, kiểm thử điều khiển **lúc task được phép tiến triển**. Timeout ở `await`/`get` đóng vai trò **giới hạn chống treo kiểm thử**, không phải nguồn tạo kết quả mong đợi.

### Điều cần thử riêng

- **Correctness tuần tự/song song:** cùng tập giá trị và reduction có luật phù hợp cho cùng kết quả.
- **Lỗi chặn:** task phản hồi interruption theo hợp đồng.
- **Hàng đợi đầy:** executor có `AbortPolicy` từ chối thêm việc; caller nhận và xử lý lỗi.
- **Timeout:** task chưa hoàn thành không bị coi là kết quả thành công.
- **Lỗi từng phần:** một task thất bại không âm thầm biến toàn lô thành “đã thành công”.
- **Cleanup:** executor được shutdown bởi owner dù có ngoại lệ.
- **Đồng thời tối đa:** số lời gọi thực tới resource không vượt hạn mức đã cam kết.
- **Hủy:** caller không giả định mọi hoạt động I/O đã dừng ngay khi future bị cancel.
- **Thứ tự:** không assert tên worker hoặc thứ tự `forEach` không được API bảo đảm.

### Kiểm thử song song không chỉ so tốc độ

Một pipeline có thể nhanh hơn nhưng mất bản ghi vì race condition. Hãy **kiểm chứng kết quả và bất biến trước**, sau đó đo performance; cả hai loại kiểm thử đều cần thiết và không thay thế nhau.

## 30. Java 17 và các lựa chọn ở phiên bản mới hơn

Bài sử dụng API ổn định của **Java 17**:

- `Stream.parallel()` và `Collection.parallelStream()`.
- `ForkJoinPool`, `ExecutorService`, `Future`, `CompletableFuture`.
- `HttpClient.sendAsync` và `HttpClient.send` (từ Java 11).
- `ThreadPoolExecutor`, `BlockingQueue`, `Semaphore`, `CountDownLatch`.

### Virtual threads ở Java 21

Java 21 đưa **virtual threads** thành tính năng chính thức. Chúng giúp tổ chức nhiều tác vụ blocking theo mô hình **thread-per-task** với chi phí khác platform threads ở nhiều trường hợp, phù hợp với một số ứng dụng I/O-bound.

Nhưng:

- Virtual threads **không tăng tốc phép tính CPU-bound** bằng cách vượt giới hạn core.
- Chúng không làm database có thêm kết nối hoặc máy chủ bên ngoài chấp nhận vô hạn request.
- Cần kiểm soát concurrency tới tài nguyên bằng connection pool, semaphore, rate limit hoặc cơ chế phù hợp.
- Mã có `synchronized`, native I/O hoặc thư viện không phù hợp có thể ảnh hưởng hành vi và hiệu quả; cần đánh giá trên JDK/framework mục tiêu.
- Virtual threads **không phải thứ mà `parallelStream()` tự chuyển sang sử dụng** chỉ vì nâng lên Java 21.

Với Java 17, không nên viết `Executors.newVirtualThreadPerTaskExecutor()` như ví dụ chạy được: API đó không thuộc bộ tính năng chính thức của Java 17. Nếu nâng phiên bản, đánh giá API, vòng đời và giới hạn mới riêng.

### Structured concurrency

Ý tưởng **structured concurrency** giúp điều phối các tác vụ con theo vòng đời rõ và hủy/thu kết quả có cấu trúc. Tuy nhiên, trạng thái API liên quan thay đổi theo phiên bản Java; không nên coi các API preview/incubator là một phần mặc định của Java 17. Các ví dụ chính ở bài này chỉ dựa trên `ExecutorService`/`CompletableFuture` ổn định.

## 31. Ma trận lựa chọn cho từng loại công việc

| Bối cảnh | Phương án khởi đầu | Lý do |
| --- | --- | --- |
| Mảng lớn, phép `map`/`reduce` thuần tốn CPU | Đo `stream()` so với `parallelStream()` | Có khả năng chia và gộp độc lập |
| Danh sách nhỏ, callback rất nhẹ | `stream()` hoặc vòng lặp | Tránh overhead chia việc |
| Nhiều truy vấn JDBC đồng bộ | Executor I/O + giới hạn in-flight + timeout | Kiểm soát worker và tải DB |
| HTTP client hỗ trợ async | `sendAsync`/API async + admission control | Không cần giữ thread caller chờ phản hồi |
| Chạy việc theo chu kỳ, nhiều nguồn cùng pool | Executor dành riêng theo loại workload | Giảm tranh chấp tài nguyên ngoài ý muốn |
| Phải giữ thứ tự của hành động | Pipeline có thứ tự + điều phối I/O rõ | Không dựa vào lịch worker song song |
| Kết quả không cần thứ tự, bộ tổng hợp associative | Parallel reduction/collector phù hợp | Cho phép gộp độc lập |
| Có task chờ kết quả task khác | Xem lại dependency graph; `thenCompose`/`allOf` | Tránh wait lồng nhau chiếm worker |
| Tập dữ liệu đang ở DB | Sắp xếp, lọc, phân trang tại DB nếu phù hợp | Không tải mọi bản ghi rồi mới xử lý trong Java |
| Cần retry, idempotency, transaction | Service điều phối + API có hợp đồng lỗi | Stream không quản lý các ràng buộc ấy |
| Cần nhiều I/O blocking khi nâng Java | Cân nhắc virtual threads của Java 21+ | Vẫn giữ hạn mức tài nguyên |

**Đừng chọn theo khẩu hiệu “FP thì phải parallel” hoặc “thread càng nhiều càng tốt”.** Hãy chọn theo **tính chất dữ liệu, loại công việc và hợp đồng tài nguyên**.

## 32. Những sai lầm thường gặp

| Nhận định hoặc cách viết | Vì sao sai hoặc nguy hiểm? | Cách tiếp cận tốt hơn |
| --- | --- | --- |
| “Thêm `parallelStream()` là chạy nền.” | Terminal operation thông thường vẫn chờ và trả kết quả đồng bộ | Dùng Future/async nếu cần API bất đồng bộ |
| “Mỗi phần tử có một thread.” | Runtime chia task theo source và scheduler | Không dựa vào số thread bằng số phần tử |
| “Một lần gọi parallel stream có pool riêng.” | Triển khai thường chia sẻ common pool | Đánh giá tranh chấp toàn JVM và ranh giới executor |
| “Common pool chỉ phục vụ Stream.” | Nhiều async API có thể dùng tài nguyên mặc định tương tự | Chỉ định executor cho workload cần isolation |
| “Callback I/O chặn phù hợp vì có nhiều thread.” | Worker bị giữ khi chờ; DB/HTTP cũng có hạn mức | Dùng I/O executor có hạn mức hoặc async client |
| “Tăng common parallelism là sửa được I/O.” | Không giải connection pool, queue hay deadline | Xác định điểm nghẽn, admission control |
| “`managedBlock` làm I/O thành nonblocking.” | Nó chỉ cho runtime cơ hội nhận biết chặn | Giữ chính sách I/O riêng, không lạm dụng |
| “Bọc parallel stream trong custom pool là API cách ly chuẩn.” | Không có overload stream nhận executor | Dùng cơ chế chỉ định executor rõ ràng |
| “`newFixedThreadPool(8)` giới hạn toàn bộ công việc ở 8.” | Queue mặc định không giới hạn | Giới hạn cả queue/in-flight và xử lý rejection |
| “`supplyAsync` loại bỏ blocking I/O.” | Blocking callback vẫn giữ worker của executor | Cân nhắc client async, đặt giới hạn |
| “`orTimeout` dừng mọi tác vụ gốc.” | Timeout ở future không bảo đảm underlying I/O dừng | Deadline và cancellation tại nhiều lớp |
| “`CompletableFuture.cancel(true)` chắc chắn interrupt.” | Cơ chế CompletableFuture không dùng tham số đó để interrupt computation | Thiết kế cancellation hợp tác |
| “Task có thể chờ task con trong cùng pool tùy ý.” | Có thể tạo starvation và dependency vòng | Dùng composition, xem dependency graph |
| “`parallel().forEach` giữ thứ tự.” | Không có cam kết action theo encounter order | Dùng dữ liệu đầu ra hoặc `forEachOrdered` khi cần |
| “`forEachOrdered` luôn nhanh như `forEach`.” | Bảo toàn thứ tự có thể làm giảm lợi ích | Chọn theo hợp đồng, đo chi phí |
| “`takeWhile` trên unordered stream là tiền tố chính xác.” | Không có encounter order xác định | Giữ ordered hoặc dùng filter theo yêu cầu |
| “Thêm `AtomicInteger` là mọi thuật toán parallel đều đúng.” | Chỉ atomic update; lịch gán dữ liệu vẫn bất định | Tách state, dùng chỉ số nguồn hoặc reduction |
| “Dùng `ArrayList.add` trong parallel forEach vẫn ổn.” | Mutation đồng thời không được bảo vệ | Dùng collector hoặc kết quả bất biến |
| “Reduce có thể sửa cùng identity mutable.” | Có thể phá luật identity/associativity | Dùng collect cho mutable reduction |
| “`groupingByConcurrent` luôn tốt hơn groupingBy.” | Contention và mất yêu cầu thứ tự có thể ảnh hưởng | Chọn theo contract và đo |
| “Parallel luôn nhanh nếu máy có nhiều core.” | Amdahl, overhead và bottleneck khác | Benchmark trên tải thực |
| “Bài test in 4 tên thread chứng minh 4x speedup.” | Số thread không đo throughput/latency | Dùng đo lường đầy đủ, warmup |
| “Tạo ExecutorService trong mỗi item là tiện.” | Sinh thread/pool quá nhiều, khó shutdown | Quản lý ownership ở tầng điều phối |
| “Shutdown pool được DI vào sau mỗi request.” | Có thể dừng công việc của request khác | Owner của pool quản lý vòng đời |
| “Parallel stream bảo đảm audit đúng một lần.” | Callback, retry và side effect không có transaction | Cơ chế idempotency/transaction/outbox |
| “Nâng Java 21 là parallelStream dùng virtual threads.” | Stream không tự thay mô hình Fork/Join thành virtual threads | Chọn API phù hợp với Java version |

Một vấn đề thường bắt đầu từ **đánh đồng tốc độ của một phép biến đổi độc lập với khả năng vận hành của một hệ thống đang chịu tải**. `parallelStream` là một API biến đổi/tổng hợp có chế độ thực thi song song; nó không phải công cụ điều phối I/O tổng quát.

## 33. Bài tập thực hành

Các bài tập dùng **Java 17**. Không chạy ví dụ cố tình có khả năng chờ vô hạn trên môi trường production. Với mỗi bài, hãy nêu **hợp đồng đúng đắn**, **điểm chặn**, **tài nguyên bị chiếm** và **phương pháp kiểm thử** trước khi chọn giải pháp.

### Bài 1 — Đồng thời, song song và chặn

Phân loại những tình huống sau:

1. Hai tác vụ tính toán trên hai core cùng lúc.
2. Mười request HTTP cùng đang chờ phản hồi DB.
3. Một thread gọi `Future.get()` trong lúc task kết quả chưa hoàn thành.
4. Một Stream xử lý 100.000 phần tử thuần bằng `parallel().map(...)`.

Giải thích vì sao “đang có nhiều request” không đồng nghĩa “đang sử dụng nhiều CPU để tính toán”.

### Bài 2 — Pipeline CPU-bound thuần

Viết một hàm `long mix(long value)` chỉ sử dụng các phép tính bit hoặc số nguyên xác định. So kết quả tổng hợp bằng XOR của `LongStream.range(...).map(...).reduce(0L, xor)` và phiên bản `parallel()`.

Hãy giải thích tính **kết hợp** và **đơn vị** của phép XOR; không đánh giá hiệu năng chỉ từ một lần chạy.

### Bài 3 — I/O chặn trong parallelStream

Cho:

~~~java
List<User> users = userIds.parallelStream()
    .map(repository::load)
    .toList();
~~~

Giả sử mỗi lời gọi `load` có thể chờ kết nối DB. Hãy liệt kê **ít nhất bốn** rủi ro liên quan worker, connection pool, timeout và tranh chấp với request khác. Đề xuất hai thay thế: executor I/O hữu hạn và API async nếu repository hỗ trợ.

### Bài 4 — Common pool là tài nguyên dùng chung

Một dịch vụ có API A dùng `parallelStream` với callback I/O, API B tính checksum bằng `parallelStream`, và job C dùng `CompletableFuture.supplyAsync` không truyền executor. Vẽ sơ đồ cạnh tranh tài nguyên theo triển khai JDK thường gặp. Giải thích vì sao đo riêng B khi A không chạy có thể cho kết luận sai.

### Bài 5 — Thứ tự kết quả và thứ tự callback

Chạy:

~~~java
IntStream.range(0, 20).parallel()
    .map(n -> n * 2)
    .boxed()
    .toList();
~~~

Sau đó thay terminal bằng `forEach(System.out::println)` và `forEachOrdered(System.out::println)`. So sánh thứ tự **giá trị kết quả**, thứ tự **hành động in ra** và chi phí bảo toàn encounter order. Không assert tên thread cụ thể.

### Bài 6 — Đột biến dùng chung

Giải thích vì sao `parallel().forEach(list::add)` với `ArrayList` là sai. Thử một phương án dùng `Collections.synchronizedList` và một phương án dùng `collect(toList())`. Phương án synchronized có đảm bảo thứ tự encounter của phần tử được thêm không? Vì sao kiểu kết quả hợp đồng vẫn là lựa chọn quan trọng?

### Bài 7 — Atomic không đủ

Cho `IntStream.range(0, 1000).parallel().map(n -> counter.incrementAndGet())` với `AtomicInteger`. Tại sao không có lost update nhưng giá trị gắn với từng vị trí đầu vào có thể thay đổi qua các lần chạy? Hãy đề xuất một pipeline chỉ dựa trên **chỉ số từ nguồn** để tạo ID xác định.

### Bài 8 — Gộp song song và tính kết hợp

Viết `Collector` hoặc phép `reduce` tính `sum/count` trên dãy số nguyên dương. Đừng gộp bằng cách lấy **trung bình của hai trung bình**. Kiểm tra kết quả trên những cách chia nhóm khác nhau. Thảo luận overflow và sai số nếu chuyển sang `double`.

### Bài 9 — Executor riêng cho việc chặn

Dùng `Executors.newFixedThreadPool(4)` và `invokeAll` để xử lý 12 `Callable` có thời gian chờ mô phỏng. Đặt deadline cấp lô. Thu kết quả thành công, lỗi và task bị hủy. Đảm bảo `shutdown` xảy ra trong `finally`.

Tiếp theo giải thích **vì sao executor fixed pool chưa đủ để chống quá tải** nếu client có thể gửi hàng triệu task vào queue.

### Bài 10 — Bounded queue và rejection

Tạo `ThreadPoolExecutor` với 2 worker, hàng đợi kích thước 3 và `AbortPolicy`. Dùng latch để giữ worker bận, gửi đủ job làm đầy queue rồi gửi thêm. Kiểm tra `RejectedExecutionException` theo cách xác định, sau đó giải phóng latch và shutdown pool. Đề xuất phản hồi của API khi bị từ chối: trả lỗi quá tải, retry có hạn hay giảm tốc độ nguồn.

### Bài 11 — Semaphore và timeout

Viết một lớp bảo vệ repository bằng `Semaphore(3)` với `tryAcquire(timeout)`. Đảm bảo `release()` trong `finally` và không trả giấy phép khi chưa acquire thành công. Kiểm thử dưới tải rằng **không quá ba lời gọi thực sự đi vào repository cùng lúc**.

Giải thích vì sao vẫn cần kiểm soát queue của executor nếu hàng trăm request đồng thời chờ giấy phép.

### Bài 12 — Bẫy Future chờ Future

Một pool chỉ có hai thread. Hai task đang thực thi lần lượt gửi hai task con vào **cùng pool** rồi gọi `get()` để chờ. Vẽ sơ đồ tiến triển và giải thích nguy cơ starvation. Đề xuất cách bỏ chờ lồng nhau bằng completion stage hoặc điều phối từ bên ngoài.

Không cần cố chạy chương trình gây deadlock để chứng minh; sơ đồ phụ thuộc task và bài test dùng deadline đã đủ cho bài học.

### Bài 13 — Timeout và cancellation

Cho một `CompletableFuture` chạy callback chặn trên executor riêng. Dùng `orTimeout` trên future kết hợp và kiểm thử caller nhận lỗi timeout. Giải thích vì sao **callback chặn không được bảo đảm dừng ngay**. Đề xuất timeout ở HTTP/DB client và phương án đóng resource khi request bị hủy.

### Bài 14 — Functional core / imperative shell

Thiết kế luồng xử lý một lô đơn hàng:

~~~text
List<Order> → tính Decision thuần → List<Decision>
                                     ↓
                          gửi lệnh lưu/audit
~~~

Chỉ ra chỗ phù hợp để thử `parallelStream` và chỗ cần executor hoặc cơ chế điều phối I/O với giới hạn. Nếu một lệnh audit có thể được gửi lại sau retry, phần nào cần idempotency key?

### Bài 15 — Thứ tự và stateful pipeline

Với một dãy log đã sắp theo timestamp, so sánh `parallel().takeWhile(...)`, `parallel().filter(...)` và `unordered().takeWhile(...)`. Chỉ rõ **khi nào** ba cách có thể khác về ngữ nghĩa, và vì sao việc bảo toàn tiền tố có thể khiến song song tốn phối hợp.

### Bài 16 — Đo và kết luận

Thiết kế thử nghiệm ba phương án: tuần tự, `parallelStream`, và executor I/O bounded. Đo **throughput, p95 latency, CPU, queue depth, số kết nối và tỷ lệ timeout** dưới ít nhất hai mức tải. Dự đoán tình huống pipeline song song giảm latency một request nhưng làm throughput toàn hệ thống hoặc p95 tệ hơn.

Không kết luận chiến lược tốt nhất trước khi kiểm tra cả correctness và dữ liệu đo.

## 34. Checklist trước khi dùng `parallelStream()`

1. **Loại công việc là gì?** CPU-bound, memory-bound, I/O-bound hay pha trộn?
2. **Callback có chặn không?** Database, HTTP, file, sleep, lock, semaphore, `Future.get`?
3. **Nguồn có thể chia hiệu quả không?** `Spliterator` hỗ trợ splitting, sized, ordered ra sao?
4. **Mỗi phần tử có đủ công việc để bù overhead không?** Đừng song song hóa phép tính quá rẻ vô điều kiện.
5. **Callback có stateless và non-interfering không?** Tránh sửa nguồn hoặc mutable object dùng chung.
6. **Kết quả giảm có luật kết hợp không?** Identity/combiner hợp lệ khi thứ tự chia khác nhau?
7. **Có yêu cầu encounter order không?** `sorted`, `limit`, `skip`, `takeWhile`, `forEachOrdered` có làm tăng chi phí?
8. **Có biết pool/worker thực tế không?** Phân biệt triển khai phổ biến với bảo đảm của Stream API.
9. **Những workload nào dùng chung tài nguyên đó?** Common pool, CompletableFuture mặc định, request khác?
10. **Nếu callback chặn, có executor I/O riêng không?** Nó có owner, cấu hình, shutdown và metrics rõ không?
11. **Executor có queue bounded hoặc admission control không?** Số worker hữu hạn không tự giới hạn backlog.
12. **Có giới hạn kết nối và request đang bay không?** Semaphore/rate limit/connection pool phải nhất quán.
13. **Các bước có timeout và deadline không?** Timeout của future không tự dừng underlying I/O.
14. **Có quan hệ chờ lồng nhau giữa các task không?** Xem dependency graph, tránh thread starvation.
15. **Có kế hoạch xử lý failure/cancellation không?** Exception, interruption, partial success, cleanup?
16. **I/O có cần idempotency hoặc transaction không?** Stream không thay thế cơ chế này.
17. **Đã đo end-to-end dưới tải hỗn hợp chưa?** Quan sát throughput và p95/p99, không chỉ thời gian một lời gọi.
18. **Phiên bản Java mục tiêu là gì?** Không nhầm virtual threads Java 21 với `parallelStream` của Java 17.

## 35. Ghi nhớ

**`parallelStream` là cách thực thi phép biến đổi/tổng hợp dữ liệu song song, đặc biệt phù hợp với một số workload CPU-bound, thuần, có thể chia và gộp đúng luật.** Nó không phải một executor I/O độc lập cho mỗi lời gọi, không trả Future theo mặc định và không hứa giữ số lượng thread bằng số phần tử.

Trong triển khai JDK thông dụng, stream song song sử dụng cơ chế Fork/Join và thường chia sẻ **common pool** với những công việc bất đồng bộ khác. Nếu callback bị chặn vì database, HTTP, khóa hoặc chờ task khác, worker có thể không tiến triển trong thời gian chờ; nhiều request có thể ảnh hưởng lẫn nhau. `managedBlock` là cơ chế chuyên biệt có giới hạn, không phải phương án thay thế timeout, backpressure và quản lý tài nguyên.

Khi xử lý I/O, hãy ưu tiên **API async khi thích hợp** hoặc **executor chuyên dụng với kích thước, hàng đợi, số yêu cầu đang bay, deadline và chính sách hủy** được định nghĩa rõ. Với phép tính song song, hãy giữ callback **không có trạng thái dùng chung**, tôn trọng encounter order và luật gộp. Quan trọng nhất, hãy đánh giá **tính đúng đắn, latency và throughput toàn hệ thống**, thay vì chỉ tối ưu một pipeline riêng lẻ.

Đây chính là cách vận dụng tư duy **FUNCTIONAL_PROGRAMMING** vào concurrency: đặt phép tính thuần trong lõi dễ suy luận, đưa tác dụng phụ ra ranh giới được điều phối, và chọn mô hình thực thi theo đặc tính công việc chứ không theo cú pháp ngắn hay kỳ vọng “song song luôn nhanh hơn”.
