# Lựa chọn kích thước bộ luồng theo đặc tính tải

## 1. Vì sao không có một con số worker đúng cho mọi ứng dụng?

Kích thước thread pool ảnh hưởng trực tiếp đến throughput, độ trễ và mức tiêu thụ tài nguyên. Pool quá nhỏ có thể để CPU hoặc dịch vụ downstream nhàn rỗi trong khi tác vụ vẫn chờ. Pool quá lớn có thể làm tăng context switch, bộ nhớ cho stack, tranh chấp khóa và số kết nối đang mở; throughput thậm chí giảm khi thêm worker.

Vì vậy, **kích thước pool phải dựa trên đặc tính tải và số liệu đo được**, không chỉ dựa trên số lõi CPU hoặc một công thức cố định. Câu hỏi đầu tiên là tác vụ chủ yếu tính toán trên CPU hay dành phần lớn thời gian chờ I/O, khóa hoặc tài nguyên khác.

Trong Java hiện đại, `ThreadPoolExecutor` vẫn là công cụ phù hợp để giới hạn số platform thread và điều khiển queue. Với nhiều tác vụ blocking, virtual threads từ Java 21 mở ra mô hình một thread cho mỗi tác vụ; khi đó cần giới hạn tài nguyên bên ngoài thay vì cố định số virtual thread.

Sau bài học, bạn có thể:

- Phân biệt CPU-bound và I/O-bound, concurrency và parallelism.
- Ước lượng số platform worker ban đầu từ số CPU, tỷ lệ chờ và thời gian xử lý.
- Chọn `corePoolSize`, `maximumPoolSize` và queue có giới hạn.
- Đo throughput, p95/p99 latency, CPU, queue wait và tỷ lệ từ chối để điều chỉnh.
- Tách các nhóm workload có đặc tính khác nhau để tránh một loại tác vụ làm nghẽn loại khác.
- Biết khi nào nên cân nhắc virtual threads và cách giới hạn database connection, API quota hoặc tài nguyên hữu hạn.

## 2. Phân biệt concurrency và parallelism

Hai khái niệm này liên quan nhưng không đồng nghĩa:

- **Concurrency (đồng thời):** nhiều tác vụ có tiến độ chồng lấn trong cùng khoảng thời gian. Một CPU có thể luân phiên thực hiện nhiều tác vụ.
- **Parallelism (song song):** nhiều tác vụ thực sự chạy cùng lúc trên nhiều đơn vị xử lý.

Một thread pool có 100 worker không có nghĩa máy có thể chạy 100 tác vụ CPU-bound song song. Nếu JVM chỉ được cấp 8 CPU khả dụng, số tác vụ tính toán thực sự chạy cùng lúc thường bị giới hạn gần mức đó; phần worker còn lại có thể chờ được lập lịch.

Sơ đồ đơn giản:

```text
CPU-bound, 8 CPU khả dụng

Worker:  T1 T2 T3 T4 T5 T6 T7 T8 T9 T10 ...
CPU:     [T1][T2][T3][T4][T5][T6][T7][T8]
          chạy song song trên các CPU khả dụng
         T9, T10 ... phải chờ hoặc luân phiên

I/O-bound

Worker A: [CPU][chờ mạng................][CPU]
Worker B: [CPU][chờ DB.....][CPU]
Worker C: [CPU][chờ mạng........][CPU]
           Khi A chờ I/O, CPU có thể xử lý B hoặc C.
```

Đối với tác vụ CPU-bound, tạo nhiều worker hơn số CPU khả dụng thường không tăng năng lực tính toán; nó có thể làm tăng chi phí chuyển ngữ cảnh. Đối với tác vụ I/O-bound chạy trên platform thread, có thêm worker có thể giúp CPU làm việc trong khi các worker khác chờ I/O, nhưng vẫn phải tính giới hạn tài nguyên downstream.

## 3. Nhận diện đặc tính workload

Trước khi chọn số worker, cần hiểu thời gian một tác vụ được chia thành những phần nào:

| Đặc tính | CPU-bound | I/O-bound |
| --- | --- | --- |
| Thời gian chủ yếu | Tính toán, nén, mã hóa, xử lý ảnh, thuật toán | Chờ HTTP, database, file, message broker |
| CPU khi tác vụ đang hoạt động | Thường cao | Thường thấp trong giai đoạn chờ |
| Tăng worker | Có lợi đến gần mức CPU song song phù hợp, sau đó dễ bão hòa | Có thể tăng concurrency để che thời gian chờ |
| Giới hạn thường gặp | CPU, memory bandwidth, khóa nội bộ | Connection pool, API quota, socket, downstream latency |
| Công cụ cần cân nhắc | Fixed pool hoặc work-stealing cho tác vụ chia nhỏ | Platform pool có giới hạn hoặc virtual threads |

Một tác vụ thực tế có thể vừa CPU-bound vừa I/O-bound. Ví dụ xử lý một request gồm gọi dịch vụ bên ngoài, giải mã payload và tính toán. Hãy đo hoặc ước lượng riêng thời gian CPU và thời gian chờ thay vì gắn nhãn toàn hệ thống theo một thao tác.

### 3.1. Đo thời gian CPU và thời gian chờ

Với một tác vụ đại diện, ký hiệu:

- `C`: thời gian CPU cần để hoàn tất phần tính toán.
- `W`: thời gian tác vụ chờ I/O hoặc tài nguyên khác.
- `T = C + W`: thời gian đáp ứng của tác vụ trong mô hình đơn giản.

Ví dụ một request cần khoảng 20 ms CPU và chờ tổng cộng 80 ms:

```text
C = 20 ms
W = 80 ms
T = 100 ms
W/C = 4
```

Tác vụ dành 80% thời gian trong trạng thái chờ theo mô hình này. Thêm worker platform thread có thể giúp CPU xử lý request khác trong lúc request hiện tại chờ, nhưng chỉ đến khi giới hạn downstream hoặc CPU bị bão hòa.

Không dùng thời gian wall-clock tổng thể để suy ra CPU time nếu hệ thống còn chịu ảnh hưởng của queue, scheduler, GC hoặc lock contention. Cần quan sát CPU utilization, thread state, profiler hoặc tracing để hiểu phần thời gian nào thực sự là CPU và phần nào là chờ.

## 4. Ước lượng ban đầu cho CPU-bound

Với tác vụ CPU-bound độc lập, một điểm bắt đầu thường là số worker gần bằng số CPU khả dụng mà JVM có thể dùng:

\[
N_{\text{threads}} \approx N_{\text{CPU}}
\]

Trong một số workload có chờ ngắn hoặc cần che latency hệ thống, có thể thử `N_CPU + 1` như một điểm đo bổ sung. Đây không phải quy tắc bắt buộc và cũng không bảo đảm tốt hơn `N_CPU`.

Lấy số CPU khả dụng qua API runtime:

```java
int processors = Runtime.getRuntime().availableProcessors();
System.out.println("Available processors: " + processors);
```

`availableProcessors()` trả về số bộ xử lý có sẵn cho JVM. Trong môi trường container, kết quả cần được đối chiếu với CPU limit/quota và cấu hình JDK đang chạy. Không lấy số lõi của máy vật lý từ một bảng cấu hình bên ngoài rồi mặc định JVM có thể dùng toàn bộ.

### 4.1. Ví dụ fixed pool cho CPU-bound

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

int cpuCount = Runtime.getRuntime().availableProcessors();

ExecutorService cpuExecutor =
        Executors.newFixedThreadPool(cpuCount);
```

Đây là cấu hình khởi đầu, không phải kết luận cuối cùng. Nếu mỗi tác vụ giữ nhiều bộ nhớ, tranh chấp cùng một lock hoặc dùng thư viện có luồng nội bộ, số worker phù hợp có thể thấp hơn. Nếu có thời gian chờ đáng kể, cần đo workload trước khi tăng số worker.

### 4.2. Vì sao tăng worker quá mức làm CPU-bound chậm hơn?

Khi số worker runnable vượt xa số CPU:

- Hệ điều hành phải luân phiên nhiều thread hơn.
- Context switch và chi phí lập lịch tăng.
- Các thread có thể tranh chấp cache, memory bandwidth và khóa.
- Nhiều tác vụ cùng cấp phát bộ nhớ có thể tăng áp lực GC.
- Throughput không tăng tương ứng, trong khi p95/p99 latency có thể xấu đi.

Đừng chỉ quan sát tổng CPU utilization. CPU 100% có thể cho thấy máy đang bão hòa, nhưng CPU thấp cũng có thể do worker bị chặn trên khóa, queue chưa được xử lý hoặc downstream không phản hồi.

## 5. Ước lượng ban đầu cho I/O-bound platform threads

Với platform thread, một heuristic thường dùng để ước lượng concurrency ban đầu là:

\[
N_{\text{threads}}
\approx
N_{\text{CPU}} \times U_{\text{CPU}}
\times \left(1 + \frac{W}{C}\right)
\]

Trong đó:

- `N_CPU`: số CPU khả dụng cho JVM.
- `U_CPU`: mức sử dụng CPU mục tiêu, từ 0 đến 1 (ví dụ 0,8).
- `W`: thời gian chờ trung bình trong một tác vụ.
- `C`: thời gian CPU trung bình của tác vụ.

Ý tưởng của công thức: khi một worker chờ I/O, worker khác có thể dùng CPU. Nếu `W/C` lớn, có thể cần nhiều tác vụ đồng thời hơn để duy trì mức sử dụng CPU mục tiêu.

### 5.1. Ví dụ tính toán

Giả sử:

- JVM có 8 CPU khả dụng.
- Mức sử dụng CPU mục tiêu là 80%.
- Một tác vụ cần 20 ms CPU và 80 ms chờ.

Khi đó:

\[
N \approx 8 \times 0.8 \times (1 + 80/20)
= 6.4 \times 5
= 32
\]

Con số 32 là **điểm thử ban đầu cho platform-thread concurrency**, không phải giá trị tối ưu đã được chứng minh. Nó giả định các tác vụ độc lập, tỷ lệ chờ tương đối ổn định và downstream có khả năng phục vụ mức đồng thời đó.

Nếu database chỉ cho phép 20 connection, cấu hình 32 worker đều cố giữ connection có thể tạo hàng đợi ở connection pool thay vì tăng throughput. Khi đó cần giới hạn concurrency database hoặc tách executor dành cho các thao tác khác.

### 5.2. Ví dụ hàm ước lượng trong Java

```java
public final class PoolSizing {
    private PoolSizing() {
    }

    public static int estimatePlatformThreads(
            int availableProcessors,
            double targetCpuUtilization,
            double waitSeconds,
            double computeSeconds) {

        if (availableProcessors < 1) {
            throw new IllegalArgumentException(
                    "availableProcessors must be positive");
        }
        if (targetCpuUtilization <= 0.0
                || targetCpuUtilization > 1.0) {
            throw new IllegalArgumentException(
                    "targetCpuUtilization must be in (0, 1]");
        }
        if (waitSeconds < 0.0 || computeSeconds <= 0.0) {
            throw new IllegalArgumentException(
                    "wait must be non-negative and compute positive");
        }

        double estimate = availableProcessors
                * targetCpuUtilization
                * (1.0 + waitSeconds / computeSeconds);

        return Math.max(1, (int) Math.ceil(estimate));
    }

    public static void main(String[] args) {
        int threads = estimatePlatformThreads(8, 0.80, 0.080, 0.020);
        System.out.println(threads); // 32
    }
}
```

Hàm này chỉ tính heuristic. Nó không đo thời gian CPU/chờ, không kiểm tra database connection limit, không tự cấu hình queue và không bảo đảm hiệu năng. Các giá trị đầu vào phải được lấy từ workload đại diện hoặc benchmark có kiểm soát.

## 6. Vì sao công thức không phải câu trả lời cuối cùng?

Công thức `N_CPU × U_CPU × (1 + W/C)` là một mô hình đơn giản. Nó có thể sai lệch đáng kể nếu:

- `W` thay đổi mạnh theo tải hoặc có tail latency dài.
- Nhiều tác vụ cùng chờ một database hoặc một API đang quá tải.
- Tác vụ giữ lock trong khi chờ I/O.
- Mỗi worker giữ nhiều bộ nhớ hoặc tài nguyên native.
- Downstream giới hạn connection, request rate hoặc số phiên đồng thời.
- Có nhiều pool cùng tranh chấp CPU trong một JVM.
- Một request thực tế tạo thêm tác vụ ở các executor khác.

Nếu tăng worker khiến queue downstream dài hơn, thời gian chờ `W` tăng theo, rồi công thức lại gợi ý tăng worker thêm nữa. Đây có thể trở thành vòng lặp tự khuếch đại quá tải. Vì vậy, không dùng công thức để hợp thức hóa việc mở rộng concurrency khi downstream đã bão hòa.

Hãy đặt giới hạn concurrency theo tài nguyên nhỏ nhất trong đường xử lý, rồi đo throughput và latency khi tăng tải.

## 7. Queue, corePoolSize và maximumPoolSize cũng ảnh hưởng kích thước thực tế

`ThreadPoolExecutor` không đơn giản tạo worker đến `maximumPoolSize` ngay khi các worker lõi bận. Thuật toán mặc định:

1. Tạo worker đến `corePoolSize`.
2. Khi đạt core, thử đưa tác vụ vào `workQueue`.
3. Chỉ khi queue không nhận tác vụ, thử tạo worker vượt core đến `maximumPoolSize`.
4. Khi không queue được và cũng không tạo được worker, gọi rejection handler.

Ví dụ:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int core = 8;
int max = 16;
int queueCapacity = 200;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        core,
        max,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new ThreadPoolExecutor.AbortPolicy());
```

Trong cấu hình này, pool thường chạy với 8 worker trước. Tác vụ mới được xếp vào queue; khi queue đầy, pool mới có cơ hội tăng đến 16. Vì vậy, `maximumPoolSize` không phải concurrency mục tiêu luôn được duy trì.

### 7.1. Queue lớn hay nhỏ?

Queue lớn hấp thụ burst trong thời gian ngắn, nhưng giữ nhiều tác vụ chờ và có thể làm latency tăng. Queue nhỏ làm hệ thống phản ứng quá tải sớm hơn, nhưng rejection có thể xảy ra thường xuyên nếu burst vượt sức xử lý.

Không nên chọn capacity chỉ theo một con số worker. Hãy dựa trên:

- Số tác vụ có thể chờ mà vẫn còn hữu ích trước deadline.
- Kích thước dữ liệu mà mỗi task giữ tham chiếu.
- Burst đầu vào và thời gian phục hồi sau burst.
- Khả năng downstream xử lý backlog.
- Chính sách retry và idempotency ở tầng gọi.

Nếu tác vụ hết hạn sau 2 giây, một queue có thể giữ 10 phút backlog không giúp hệ thống tốt hơn; nó chỉ trì hoãn việc thất bại và tiêu thụ bộ nhớ.

## 8. Giới hạn theo tài nguyên downstream

Kích thước worker pool không nên vượt quá mức mà tài nguyên downstream có thể phục vụ một cách hữu ích.

| Tài nguyên | Giới hạn cần xem xét |
| --- | --- |
| Database | Số connection trong pool, giới hạn session và khả năng xử lý query |
| HTTP service | Rate limit, số request đồng thời, latency và quota |
| File system | IOPS, số file descriptor, băng thông |
| Message broker | Số consumer, partition, prefetch và giới hạn xử lý |
| Dịch vụ CPU bên ngoài | Năng lực tính toán và concurrency được cấp |

Nếu một request cần một database connection, semaphore hoặc connection pool có thể giới hạn số request cùng sử dụng database. Các worker còn lại có thể chờ permit hoặc connection; cần theo dõi queue wait của chính tài nguyên đó.

### 8.1. Semaphore làm bulkhead

```java
import java.util.concurrent.Callable;
import java.util.concurrent.Semaphore;

final class DatabaseGate {
    private final Semaphore permits = new Semaphore(20);

    <T> T withPermit(Callable<T> operation) throws Exception {
        permits.acquire();
        try {
            return operation.call();
        } finally {
            permits.release();
        }
    }
}
```

Ví dụ giới hạn tối đa 20 thao tác đồng thời đi vào vùng database. Trong ứng dụng thật, cần xác định timeout khi chờ permit nếu request có deadline.

Semaphore không tự làm database nhanh hơn. Nó bảo vệ downstream khỏi số request đồng thời quá lớn và giúp phần còn lại của ứng dụng có hành vi quá tải dễ kiểm soát hơn.

## 9. Tách executor theo loại công việc

Không nên dùng một pool duy nhất cho mọi loại tác vụ nếu chúng có đặc tính khác nhau rõ rệt. Một tác vụ blocking dài có thể chiếm worker khiến tác vụ CPU-bound ngắn phải chờ; một đợt xử lý ảnh nặng có thể làm request I/O bị đói worker.

Một cấu trúc thường gặp:

```text
                 Request / Message
                         |
              +----------+----------+
              |                     |
              v                     v
       CPU-bound tasks        Blocking I/O tasks
              |                     |
              v                     v
       Fixed / ForkJoinPool   I/O executor / Virtual threads
              |                     |
              v                     v
       CPU / memory bound      DB / HTTP / file limits
```

Tách pool tạo bulkhead: một loại tải không dễ dàng chiếm hết worker của loại khác. Tuy nhiên, nhiều pool cũng có thể cùng tranh chấp CPU; tổng concurrency của toàn JVM vẫn cần được xem xét.

### 9.1. Đừng tạo pool mới cho từng request

Executor thường là tài nguyên sống lâu theo application/service scope. Tạo một pool mới cho mỗi request dẫn đến nhiều nhóm worker, khó kiểm soát tổng số thread và khó đóng đúng vòng đời.

Hãy quản lý executor như dependency của service, chia sẻ trong phạm vi phù hợp và đóng khi component/application kết thúc. Nếu framework đã quản lý executor, dùng lifecycle của framework thay vì tự tạo thêm pool trùng lặp.

## 10. Virtual threads thay đổi cách nghĩ về I/O concurrency

Từ Java 21, virtual threads là tính năng chính thức. Với workload chủ yếu chờ I/O, có thể dùng:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> callRemoteService());
    executor.submit(() -> queryDatabase());
}
```

Mô hình này tạo một virtual thread cho mỗi tác vụ. Virtual threads nhẹ hơn platform threads trong nhiều workload blocking vì JVM có thể tạm dừng virtual thread khi nó chờ ở các API hỗ trợ và dùng platform thread để chạy virtual thread khác.

**Không cần áp dụng công thức platform-thread sizing để chọn số virtual thread.** Thay vào đó:

- Tạo virtual thread cho mỗi tác vụ blocking phù hợp.
- Giới hạn số thao tác đồng thời trên tài nguyên hữu hạn bằng connection pool, semaphore hoặc bulkhead.
- Đặt timeout và deadline cho HTTP/database.
- Theo dõi số tác vụ đang chờ, số permit đang dùng, latency và lỗi downstream.
- Không dùng virtual thread để làm CPU-bound task chạy nhanh hơn số CPU có sẵn.

### 10.1. Virtual threads không phải tài nguyên vô hạn

Virtual thread nhẹ không có nghĩa ứng dụng có thể nhận số lượng tác vụ vô hạn. Mỗi tác vụ vẫn có thể giữ:

- Bộ nhớ heap cho stack/frame và dữ liệu cục bộ.
- Request body, object graph, buffer.
- Connection hoặc permit.
- Socket, file handle hoặc tài nguyên native.

Nếu nhận nhiều hơn khả năng xử lý, ứng dụng vẫn có thể cạn heap hoặc làm downstream quá tải. Cần giới hạn đầu vào, số request đang hoạt động hoặc tài nguyên mà tác vụ sử dụng.

### 10.2. Không dùng pool platform thread cố định để tái sử dụng virtual thread

Virtual thread được thiết kế theo mô hình tạo cho từng tác vụ, không phải để pooling và tái sử dụng như platform thread. Dùng `newVirtualThreadPerTaskExecutor()` hoặc cơ chế thread-per-task phù hợp; giới hạn tài nguyên bên ngoài thay vì gom virtual thread vào một pool nhỏ.

## 11. Đo lường trước khi điều chỉnh

Một cấu hình pool tốt phải được xác minh bằng workload gần với production. Tối thiểu cần quan sát:

| Chỉ số | Điều cần hiểu |
| --- | --- |
| Throughput | Số tác vụ hoàn tất mỗi giây |
| p50/p95/p99 latency | Độ trễ trung vị và tail latency |
| CPU utilization | CPU có bão hòa hay còn dư địa |
| Queue size / queue wait | Tác vụ chờ bao lâu trước khi được chạy |
| Active worker / pool size | Bao nhiêu worker đang hoạt động |
| Rejected task | Có xảy ra quá tải hoặc shutdown không |
| Downstream pool wait | Thời gian chờ DB connection, HTTP permit... |
| GC / heap / allocation rate | Tăng concurrency có làm tăng áp lực bộ nhớ không |
| Context switch / thread state | Có quá nhiều worker runnable hoặc bị block không |

Không chỉ nhìn average latency. Một hệ thống có p50 tốt nhưng p99 tăng rất cao có thể đang tích tụ queue hoặc một nhóm tác vụ chậm làm giữ worker quá lâu.

### 11.1. Dùng Little's Law để hiểu concurrency

Little's Law mô tả quan hệ ổn định:

\[
L = \lambda \times W
\]

Trong đó:

- `L`: số công việc trung bình đang ở trong hệ thống (đang xử lý và chờ, theo phạm vi đo).
- `λ`: throughput trung bình, số công việc hoàn tất mỗi giây.
- `W`: thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống hoàn tất 200 request/giây và thời gian trung bình từ nhận đến hoàn tất là 0,25 giây:

\[
L = 200 \times 0.25 = 50
\]

Khoảng 50 request trung bình đang nằm trong phạm vi hệ thống được đo. Đây là concurrency quan sát được, **không đồng nghĩa cần 50 worker thread**: một số request có thể đang chờ queue, connection hoặc I/O.

Little's Law giúp phát hiện mối quan hệ giữa throughput, latency và số request đang tồn tại. Nó không tự chọn `corePoolSize`; cần phân biệt số request trong hệ thống với số worker thực sự đang chạy.

## 12. Quy trình điều chỉnh pool có kiểm soát

Một quy trình thực tế:

1. **Phân loại workload.** Tách CPU-bound, I/O-bound, tác vụ định kỳ, tác vụ blocking dài và các công việc có deadline khác nhau.
2. **Đo baseline.** Ghi throughput, p50/p95/p99, CPU, queue wait, active worker, rejection và latency downstream.
3. **Chọn điểm bắt đầu.** CPU-bound bắt đầu gần số CPU khả dụng; I/O-bound platform threads có thể dùng heuristic `N_CPU × U_CPU × (1 + W/C)` để thử.
4. **Giới hạn queue và tài nguyên.** Đặt bounded queue nếu cần backpressure; giới hạn DB/API bằng pool hoặc semaphore.
5. **Thay đổi một biến mỗi lần.** Điều chỉnh worker, queue capacity hoặc downstream concurrency riêng để thấy nguyên nhân kết quả.
6. **Tải thử theo nhiều mức.** Có steady load, burst và tình huống downstream chậm; theo dõi tail latency và rejection.
7. **Chọn điểm cân bằng.** Ưu tiên SLA, độ ổn định và khả năng phục hồi thay vì chỉ tối đa throughput trong một bài benchmark ngắn.
8. **Kiểm tra khi triển khai.** Container CPU limit, memory limit, số replica và tổng connection trên toàn cụm có thể khác môi trường local.

### 12.1. Ví dụ bảng kết quả thử nghiệm

Giả sử thử ba cấu hình worker trên cùng workload; số liệu dưới đây chỉ minh họa cách đọc kết quả, không phải benchmark tham chiếu:

| Workers | Throughput | p95 latency | CPU | Queue wait p95 |
| ---: | ---: | ---: | ---: | ---: |
| 8 | 700 req/s | 180 ms | 55% | 25 ms |
| 16 | 950 req/s | 220 ms | 82% | 45 ms |
| 32 | 970 req/s | 520 ms | 95% | 240 ms |

Từ 16 lên 32 worker, throughput chỉ tăng nhẹ trong khi p95 latency và queue wait xấu đi rõ rệt. Cấu hình 32 không phải lựa chọn tốt chỉ vì có nhiều worker hơn. Cần xem CPU đã bão hòa chưa, downstream có nghẽn không và task có tranh chấp tài nguyên hay không.

## 13. Những dấu hiệu pool quá nhỏ hoặc quá lớn

| Dấu hiệu | Khả năng nguyên nhân | Hướng kiểm tra |
| --- | --- | --- |
| CPU còn thấp, queue tăng, worker đều bận chờ I/O | Thiếu concurrency để che thời gian chờ | Đo W/C và giới hạn downstream trước khi tăng worker |
| CPU cao, throughput không tăng khi thêm worker | CPU đã bão hòa hoặc tranh chấp tăng | Giảm worker, profile CPU, xem lock/context switch |
| p99 latency tăng theo queue size | Backlog lớn hơn sức xử lý | Giảm đầu vào, bounded queue, deadline và backpressure |
| DB connection pool wait tăng | Quá nhiều task cùng chờ connection | Giới hạn DB concurrency và kiểm tra query latency |
| Nhiều worker blocked trên cùng lock | Critical section hoặc thiết kế đồng bộ gây nghẽn | Profile lock, giảm vùng khóa hoặc phân chia trạng thái |
| Rejection tăng đột biến | Pool/queue chạm giới hạn hoặc executor shutdown | Kiểm tra burst, service time và chính sách retry |
| Heap/GC tăng cùng số worker | Mỗi task giữ nhiều object hoặc backlog quá lớn | Giảm queue, payload, concurrency; kiểm tra allocation |

Đừng phản ứng với mọi queue tăng bằng cách tăng `maximumPoolSize`. Nếu nguyên nhân là database chậm, thêm worker có thể chỉ tạo thêm request chờ database.

## 14. Lỗi thiết kế thường gặp

| Lỗi | Vì sao gây vấn đề | Cách khắc phục |
| --- | --- | --- |
| Chọn số worker chỉ theo số lõi | Bỏ qua tỷ lệ chờ và giới hạn downstream | Phân loại workload và đo C/W |
| Áp dụng công thức sizing như giá trị bắt buộc | Công thức chỉ là heuristic với giả định đơn giản | Benchmark và điều chỉnh theo SLA |
| Tăng max nhưng dùng queue không giới hạn | Queue nhận task trước nên max thường không được dùng | Dùng queue bounded nếu cần mở rộng đến max |
| Dùng pool quá lớn cho CPU-bound | Tăng context switch và tranh chấp | Bắt đầu gần số CPU khả dụng |
| Dùng cached pool làm giới hạn concurrency | Cached pool có thể tạo rất nhiều platform thread | Dùng bounded pool hoặc semaphore |
| Tạo pool cho mỗi request | Tổng số worker tăng không kiểm soát | Quản lý executor theo service/application scope |
| Dùng chung pool cho tác vụ ngắn và blocking dài | Tác vụ dài chiếm worker của tác vụ cần latency thấp | Tách executor hoặc dùng virtual threads cho I/O |
| Không giới hạn DB/API khi tăng worker | Downstream quá tải, latency lan truyền | Bulkhead, connection pool, rate limit |
| Đo average mà bỏ p99 | Không thấy tail latency và queueing | Theo dõi percentile và queue wait |
| Chỉ benchmark tải đều | Không thấy hành vi khi burst hoặc downstream lỗi | Thử steady load, burst và degraded dependency |

## 15. Ví dụ cấu hình hoàn chỉnh cho platform-thread workload

Ví dụ dưới đây minh họa cấu hình bounded `ThreadPoolExecutor` từ một ước lượng ban đầu. Giá trị phải được hiệu chỉnh bằng số liệu production-like:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class WorkerPoolFactory {
    private WorkerPoolFactory() {
    }

    public static ThreadPoolExecutor createIoPool(
            int workerCount,
            int queueCapacity) {

        if (workerCount < 1 || queueCapacity < 1) {
            throw new IllegalArgumentException(
                    "workerCount and queueCapacity must be positive");
        }

        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory threadFactory = task -> new Thread(
                task,
                "remote-io-" + sequence.incrementAndGet());

        return new ThreadPoolExecutor(
                workerCount,
                workerCount,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                threadFactory,
                new ThreadPoolExecutor.AbortPolicy());
    }
}
```

Ở đây `corePoolSize` bằng `maximumPoolSize`, nên số worker platform thread được giữ cố định. Queue có capacity hữu hạn; khi cả worker và queue đều đầy, caller nhận `RejectedExecutionException` để có thể phản hồi quá tải hoặc áp dụng chính sách retry có kiểm soát.

Tên `createIoPool` chỉ là ví dụ. Trước khi dùng, cần bảo đảm `workerCount` không vượt quá concurrency downstream có thể phục vụ; nếu worker phải chờ một connection pool nhỏ hơn nhiều, hãy đặt semaphore/connection pool hoặc giảm số worker tương ứng.

## 16. Bài tập tự kiểm tra

### Bài 1: CPU-bound

Một JVM được cấp 8 CPU khả dụng và chạy tác vụ tính toán độc lập, gần như không chờ I/O. Nên bắt đầu thử với bao nhiêu worker platform thread?

**Đáp án:** Bắt đầu gần 8 worker, sau đó benchmark các mức lân cận. Không mặc định 32 hoặc 64 worker sẽ tăng throughput; CPU-bound thường bão hòa gần số CPU song song khả dụng.

### Bài 2: I/O-bound theo heuristic

Một tác vụ có `C = 10 ms`, `W = 90 ms`, JVM có 4 CPU khả dụng và mục tiêu CPU là 75%. Ước lượng ban đầu theo công thức là bao nhiêu?

**Đáp án:**

\[
4 \times 0.75 \times (1 + 90/10)
= 3 \times 10 = 30
\]

Khoảng 30 platform threads là điểm bắt đầu thử, không phải đáp án tối ưu. Phải kiểm tra giới hạn database/API và latency thực tế.

### Bài 3: Queue không giới hạn

Một pool có `corePoolSize = 8`, `maximumPoolSize = 40`, dùng `LinkedBlockingQueue` không giới hạn. Vì sao pool thường không tăng đến 40 khi tải cao?

**Đáp án:** Khi đạt 8 worker, `ThreadPoolExecutor` thử queue trước. Queue không giới hạn thường nhận được task, nên nhánh tăng worker vượt core không được kích hoạt.

### Bài 4: Throughput tăng nhưng p99 xấu đi

Khi tăng worker từ 16 lên 32, throughput tăng 2% nhưng p99 latency tăng gấp đôi và DB pool wait tăng mạnh. Có nên giữ 32 worker?

**Đáp án:** Chưa có cơ sở để giữ. Dấu hiệu cho thấy concurrency có thể đang đẩy nghẽn sang database. Thử giảm worker hoặc giới hạn DB concurrency, sau đó đo lại throughput và tail latency.

### Bài 5: Virtual threads

Một dịch vụ có hàng nghìn request chủ yếu chờ HTTP I/O. Có nên tạo pool cố định 500 virtual thread để tái sử dụng không?

**Đáp án:** Không. Virtual threads được thiết kế theo mô hình thread-per-task, không pooling để tái sử dụng. Dùng `newVirtualThreadPerTaskExecutor()` và giới hạn số request đồng thời hoặc tài nguyên downstream bằng semaphore, connection pool và rate limit.

### Bài 6: Chọn số worker cho mixed workload

Một tác vụ gồm 15 ms CPU, 45 ms chờ HTTP và sau đó 20 ms CPU. Nên xem nó là workload nào?

**Đáp án:** Đây là mixed workload, có cả CPU và I/O. Có thể đo tổng C/W, nhưng cũng nên quan sát riêng từng giai đoạn và giới hạn HTTP concurrency. Nếu một pool dùng chung bị chiếm bởi các tác vụ chờ dài, cân nhắc virtual threads hoặc tách workload.

### Bài 7: Little's Law

Một hệ thống hoàn tất 120 request/giây, thời gian trung bình trong hệ thống là 0,5 giây. Số request trung bình trong hệ thống theo Little's Law là bao nhiêu?

**Đáp án:**

\[
L = 120 \times 0.5 = 60
\]

Khoảng 60 request đang ở trong phạm vi đo. Không suy ra cần 60 worker; một số request có thể đang chờ queue hoặc I/O.

## 17. Tài liệu đối chiếu

- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): cấu hình core/max, queue, worker và rejection.
- [Java SE 25 API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): factory tạo pool và virtual-thread-per-task executor.
- [Java SE 25 API — Runtime.availableProcessors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Runtime.html#availableProcessors()): số bộ xử lý khả dụng với JVM.
- [Java SE 25 API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): giới hạn concurrency trên tài nguyên.
- [Java SE 25 API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): platform thread và virtual thread.
- [Java SE 25 API — ForkJoinPool](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing pool cho tác vụ có thể chia nhỏ.

**Ghi nhớ:** Kích thước pool là quyết định dựa trên workload. CPU-bound thường bắt đầu gần số CPU khả dụng; I/O-bound platform threads có thể dùng tỷ lệ `W/C` để ước lượng concurrency ban đầu, nhưng phải giới hạn downstream và kiểm chứng bằng throughput, tail latency, queue wait, CPU và tài nguyên. Với virtual threads, tạo thread theo tác vụ và giới hạn tài nguyên hữu hạn thay vì cố định một pool virtual thread.
