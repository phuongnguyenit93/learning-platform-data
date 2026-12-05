# Đánh giá false sharing và tranh chấp dữ liệu trong tác vụ song song

## Vì sao tác vụ song song vẫn có thể chậm khi CPU còn dư?

Tăng số worker không phải lúc nào cũng làm tăng throughput. Khi nhiều thread cùng cập nhật dữ liệu dùng chung, chúng có thể phải tuần tự hóa qua lock hoặc atomic operation. Ngay cả khi mỗi thread cập nhật một biến riêng, hiệu năng vẫn có thể giảm nếu các biến nằm gần nhau trong bộ nhớ và dùng chung một cache line của CPU. Hiện tượng thứ hai được gọi là **false sharing**.

Hai vấn đề cần được phân biệt:

- **Data contention (tranh chấp dữ liệu)** xảy ra khi nhiều thread cạnh tranh quyền truy cập hoặc cập nhật cùng một trạng thái, thường dẫn đến lock contention, CAS retry hoặc cache-coherence traffic.
- **False sharing** xảy ra khi các thread thao tác trên những biến logic độc lập nhưng các biến đó nằm trên cùng cache line. CPU phải duy trì tính nhất quán cache cho cả line, nên việc một core ghi có thể làm bản sao line ở core khác bị invalidated.

False sharing không nhất thiết gây data race. Các biến có thể được cập nhật đúng bằng `volatile`, atomic hoặc quy tắc đồng bộ; chương trình vẫn đúng về mặt logic nhưng chạy chậm do cache line liên tục chuyển quyền sở hữu giữa các core. Ngược lại, data race là lỗi về tính đúng đắn của chương trình và cần được xử lý trước khi tối ưu hiệu năng.

Trong module quản lý tài nguyên runtime, hiểu hai hiện tượng này giúp giải thích vì sao CPU time tăng mà throughput không tăng, vì sao thêm worker lại làm p99 latency xấu hơn, và khi nào nên phân vùng dữ liệu, gom cập nhật, giảm lock hoặc thay đổi bố trí bộ nhớ.

## 1. Phân biệt data race, true sharing và false sharing

Ba khái niệm thường bị nhầm lẫn:

| Hiện tượng | Điều gì xảy ra? | Hậu quả chính |
|---|---|---|
| Data race | Nhiều thread truy cập cùng dữ liệu, ít nhất một truy cập là ghi, nhưng không có quan hệ đồng bộ phù hợp theo Java Memory Model | Kết quả không xác định theo kỳ vọng của ứng dụng; có thể mất cập nhật hoặc đọc giá trị cũ |
| True sharing | Nhiều thread thực sự cần đọc/ghi cùng một biến hoặc cùng trạng thái logic | Tuần tự hóa qua lock/atomic, cache line phải được chia sẻ và chuyển quyền sở hữu |
| False sharing | Thread thao tác trên biến độc lập nhưng các biến cùng nằm trên một cache line | Cache line bị invalidated/chuyển giữa core dù dữ liệu logic không phụ thuộc nhau |

Ví dụ về data race:

```java
final class UnsafeCounter {
    private int count;

    void increment() {
        count++; // Đọc, cộng và ghi; không phải một thao tác nguyên tử.
    }

    int get() {
        return count;
    }
}
```

Nếu nhiều thread gọi `increment()` đồng thời, hai thread có thể đọc cùng giá trị rồi ghi đè kết quả của nhau. Việc khai báo `count` là `volatile` không làm `count++` trở thành atomic; `volatile` cung cấp visibility và ordering theo quy tắc Java Memory Model, nhưng phép đọc-cộng-ghi vẫn gồm nhiều bước.

Có thể dùng `AtomicInteger` hoặc khóa để bảo đảm phép cập nhật an toàn:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class SafeCounter {
    private final AtomicInteger count = new AtomicInteger();

    void increment() {
        count.incrementAndGet();
    }

    int get() {
        return count.get();
    }
}
```

Đây là ví dụ an toàn về cập nhật đồng thời, nhưng nếu hàng chục core cùng cập nhật một `AtomicInteger`, biến đó vẫn là điểm **true sharing**. Atomic bảo đảm tính đúng đắn; nó không làm cho một điểm ghi chung có chi phí bằng không.

## 2. Cache line và cơ chế false sharing

CPU thường truyền dữ liệu giữa bộ nhớ và cache theo đơn vị **cache line**, không phải từng biến Java. Kích thước cache line phụ thuộc kiến trúc CPU; 64 byte là giá trị phổ biến trên máy chủ hiện đại nhưng không phải quy luật cho mọi nền tảng.

Khi một core ghi vào địa chỉ nằm trong cache line, giao thức cache coherence phải bảo đảm các core khác không tiếp tục dùng bản sao cũ của line đó. Với các giao thức kiểu MESI/MOESI, trạng thái line có thể thay đổi giữa shared, exclusive, modified và invalid. Chi tiết phụ thuộc vi kiến trúc, nhưng nguyên tắc quan trọng là: **đơn vị coherence thường là cả cache line**.

Giả sử hai biến `counterA` và `counterB` nằm cạnh nhau:

```text
Một cache line (ví dụ 64 byte, chỉ để minh họa)
+--------------------------------------------------------------+
| counterA (8 byte) | counterB (8 byte) | các dữ liệu khác ... |
+--------------------------------------------------------------+
        Core 0 ghi A                 Core 1 ghi B
```

Hai thread không chia sẻ biến logic. Tuy nhiên, cả hai ghi cùng một line. Khi Core 0 cần quyền ghi line, Core 1 có thể phải invalidated bản sao; sau đó Core 1 lại cần quyền ghi và line chuyển ngược lại. Hiện tượng ping-pong này tiêu tốn băng thông liên kết giữa cache và làm tăng độ trễ bộ nhớ.

Nếu đặt hai biến trên các cache line khác nhau, core có thể ghi độc lập hơn:

```text
Cache line X                         Cache line Y
+------------------------------+     +------------------------------+
| counterA | padding / dữ liệu  |     | counterB | padding / dữ liệu  |
+------------------------------+     +------------------------------+
       Core 0 ghi                         Core 1 ghi
```

Padding chỉ có ích khi nó thực sự tách dữ liệu được ghi thường xuyên sang các cache line khác nhau. Chỉ thêm một số field hoặc byte đệm theo phỏng đoán chưa chắc tạo được bố trí mong muốn vì JVM có quyền quyết định object layout, alignment và cách đặt field.

### 2.1. Vì sao false sharing làm CPU-bound code chậm?

Khi nhiều core liên tục ghi vào các phần khác nhau của cùng cache line:

1. Core cần line ở trạng thái có quyền ghi.
2. Các bản sao line ở core khác bị invalidated hoặc phải chuyển trạng thái.
3. Core khác muốn ghi phải lấy lại quyền sở hữu line.
4. Line liên tục di chuyển giữa các core thay vì được giữ ổn định trong cache cục bộ.

CPU vẫn có thể báo utilization cao, nhưng mỗi core dành nhiều chu kỳ để chờ dữ liệu hoặc xử lý coherence traffic. Throughput không tăng tương xứng với số worker. Trường hợp này khác với lock contention, nơi thread có thể bị block/park để chờ một lock.

### 2.2. False sharing có thể xuất hiện ở đâu?

- Các counter của nhiều worker được đặt liên tiếp trong một array.
- Các field thống kê của nhiều partition nằm trong cùng một object.
- Các phần tử lân cận của một cấu trúc dữ liệu được cập nhật bởi các core khác nhau.
- Head/tail index của queue hoặc ring buffer được cập nhật độc lập nhưng nằm gần nhau.
- Metadata của nhiều shard được đặt sát nhau và cập nhật thường xuyên.

Không phải cứ hai field gần nhau là có false sharing. Hiện tượng cần có truy cập ghi đủ thường xuyên, xảy ra trên các core khác nhau và cùng tác động lên một cache line. Field chỉ đọc hoặc dữ liệu ít thay đổi thường không tạo ra vấn đề tương tự.

## 3. Data contention trong Java

### 3.1. Lock contention

Lock contention xảy ra khi nhiều thread cùng muốn vào vùng critical section. Chỉ một thread được giữ lock tại một thời điểm; các thread còn lại phải chờ. Thời gian chờ tăng khi:

- Critical section thực hiện quá nhiều công việc.
- Thread giữ lock trong lúc gọi I/O hoặc chờ dependency.
- Một lock bảo vệ nhiều loại dữ liệu không cần dùng chung.
- Nhiều request cập nhật cùng một hot key hoặc counter.
- Thread pool có nhiều worker hơn mức song song hữu ích của vùng được khóa.

Ví dụ:

```java
final class SharedStatistics {
    private long completed;

    synchronized void recordCompleted() {
        completed++;
    }

    synchronized long completedCount() {
        return completed;
    }
}
```

Code này an toàn nhưng tất cả worker phải lần lượt vào cùng monitor. Nếu `recordCompleted()` được gọi rất thường xuyên, monitor có thể trở thành bottleneck. Không nên bỏ `synchronized` chỉ để tăng throughput nếu điều đó làm mất tính đúng đắn; hãy xem xét cơ chế đếm phù hợp với yêu cầu đọc và ghi.

### 3.2. Atomic contention và CAS retry

Các lớp `AtomicInteger`, `AtomicLong` và `AtomicReference` thường dùng compare-and-set (CAS) hoặc primitive phù hợp của JVM/CPU để cập nhật trạng thái nguyên tử. Khi nhiều thread cùng cập nhật một địa chỉ, chỉ một lần CAS có thể thành công với một giá trị kỳ vọng; các thread khác phải đọc lại và thử lại.

CAS không nhất thiết block thread như lock, nhưng retry liên tục vẫn tiêu tốn CPU. Khi contention cao, một vòng lặp CAS có thể tạo nhiều lần thử thất bại và giảm throughput.

```java
AtomicLong sequence = new AtomicLong();

long nextId() {
    return sequence.incrementAndGet();
}
```

Nếu mỗi request cần một ID duy nhất theo thứ tự toàn cục, một counter chung có thể là lựa chọn đúng dù có chi phí contention. Nếu chỉ cần số liệu thống kê tổng hợp, có thể dùng bộ đếm phân tán như `LongAdder` để giảm cạnh tranh giữa các thread.

### 3.3. Tranh chấp dữ liệu do hot key

Trong hệ thống nhiều tenant hoặc nhiều partition, một key có lượng truy cập lớn bất thường có thể tạo điểm nóng. Ví dụ, tất cả request cùng cập nhật một row trạng thái, một cache entry, một bucket hoặc một counter toàn cục.

Giải pháp có thể gồm:

- Chia dữ liệu theo tenant, partition hoặc shard.
- Gom nhiều cập nhật thành batch rồi ghi một lần.
- Dùng counter cục bộ theo worker rồi tổng hợp định kỳ.
- Giảm số lần ghi bằng cách chỉ cập nhật khi giá trị thay đổi.
- Tách đường đọc khỏi đường ghi nếu semantics cho phép.
- Dùng lock striping hoặc nhiều accumulator thay cho một điểm khóa chung.

Phân vùng cần giữ được semantics nghiệp vụ. Nếu yêu cầu một thứ tự toàn cục hoặc giao dịch nguyên tử trên toàn bộ dữ liệu, sharding có thể đòi hỏi bước tổng hợp hoặc coordination bổ sung.

## 4. Java Memory Model: đúng đắn trước khi tối ưu

Java Memory Model (JMM) xác định các quy tắc visibility và ordering giữa thread. Khi tối ưu tác vụ song song, cần phân biệt ba vấn đề:

- **Atomicity**: thao tác có được thực hiện như một đơn vị không thể bị quan sát ở trạng thái dở dang không?
- **Visibility**: thay đổi của thread này có được thread khác nhìn thấy không?
- **Ordering**: compiler/JVM/CPU có được phép sắp xếp lại các thao tác theo cách làm thay đổi quan hệ quan sát giữa thread không?

Các cơ chế thường dùng:

| Cơ chế | Bảo đảm chính | Giới hạn |
|---|---|---|
| `synchronized` | Mutual exclusion và happens-before khi unlock/lock cùng monitor | Có thể tạo lock contention |
| `volatile` | Visibility và ordering cho đọc/ghi biến volatile | Không biến phép read-modify-write thành atomic |
| `Atomic*` / `VarHandle` | Các thao tác nguyên tử và memory ordering theo API được chọn | Nhiều thread cập nhật cùng địa chỉ vẫn có contention |
| `Lock` | Mutual exclusion, có thêm khả năng tryLock/interruptible theo loại lock | Cần unlock đúng cách; có thể block hoặc park |
| Thread confinement | Một thread sở hữu dữ liệu trong scope | Cần cơ chế truyền kết quả hoặc tổng hợp |

Ví dụ `volatile` không bảo vệ phép tăng:

```java
final class StillRacy {
    private volatile int count;

    void increment() {
        count++; // Vẫn là read-modify-write không nguyên tử.
    }
}
```

Không dùng false sharing như lời giải thích cho kết quả sai của data race. False sharing là vấn đề hiệu năng do bố trí cache line; data race là vấn đề tính đúng đắn do thiếu đồng bộ. Hãy làm cho chương trình đúng trước, sau đó mới đo và tối ưu vị trí dữ liệu.

## 5. Nhận diện false sharing và contention từ triệu chứng

Một triệu chứng đơn lẻ hiếm khi đủ để kết luận. Hãy ghép dữ liệu CPU, thread, lock, cache và throughput.

| Triệu chứng | Khả năng | Cần kiểm tra |
|---|---|---|
| CPU cao, throughput gần như không tăng khi thêm worker | True sharing, false sharing, CAS retry hoặc memory bandwidth | CPU profile, perf counters, hot data structure, scaling curve |
| Nhiều thread `BLOCKED` | Chờ intrinsic monitor | Thread dump, monitor owner, JFR Java Monitor Enter |
| Nhiều thread `WAITING`/`TIMED_WAITING` trong lock/park | Lock hoặc executor coordination | Thread dump, JFR Thread Park, lock profiler |
| CPU cao nhưng ít thread block | CAS retry, false sharing, cache miss, tính toán lặp | CPU flame graph, perf, hardware counters |
| p99 tăng khi tăng concurrency | Contention, queueing, lock hold time hoặc dependency saturation | Queue wait, lock wait, pool pending, latency theo tải |
| Một vài key/shard chiếm phần lớn update | Hot key hoặc phân phối dữ liệu lệch | Metric theo partition/key class, không dùng label cardinality vô hạn |
| Cache-to-cache transfer/HITM tăng ở một vùng địa chỉ | Có thể có false sharing hoặc true sharing | `perf c2c`, symbol/address mapping và bố trí dữ liệu |

### 5.1. Dùng thread dump để tìm lock contention

Thread dump giúp xem thread đang ở trạng thái nào, stack trace và monitor/synchronizer mà thread đang chờ. Nhiều thread cùng `BLOCKED` trên một monitor là dấu hiệu đáng chú ý. Tuy nhiên, thread dump không trực tiếp chứng minh false sharing vì false sharing thường không khiến thread chuyển sang trạng thái `BLOCKED`.

Có thể lấy thread dump bằng công cụ phù hợp với JDK và môi trường chạy, ví dụ `jcmd <pid> Thread.print`. Nên lấy nhiều snapshot cách nhau một khoảng ngắn để phân biệt trạng thái kéo dài với một lần chờ thoáng qua.

### 5.2. Dùng JFR và profiler

Java Flight Recorder (JFR) có thể cung cấp:

- CPU execution samples để tìm method nóng.
- Java Monitor Enter để xem thời gian chờ monitor.
- Thread Park để quan sát các lần park liên quan đến lock hoặc coordination.
- Allocation và GC event để loại trừ áp lực bộ nhớ làm méo kết quả.
- Thread scheduling và native method samples tùy cấu hình JDK.

JFR hữu ích để khoanh vùng CPU hotspot và lock contention, nhưng không phải lúc nào cũng chỉ ra trực tiếp cache line nào bị false sharing. Khi nghi ngờ false sharing, cần kết hợp công cụ ở mức phần cứng/hệ điều hành.

### 5.3. Dùng perf và cache-to-cache analysis trên Linux

`perf stat` có thể đo các bộ đếm phần cứng tổng quát như cycles, instructions, cache references và cache misses. Ví dụ:

```bash
perf stat -e cycles,instructions,cache-references,cache-misses \
    java -jar app.jar
```

Tên event và quyền truy cập phụ thuộc CPU, kernel, cấu hình perf và môi trường container. Cache misses tổng thể tăng không đủ để kết luận false sharing; nó chỉ là tín hiệu cần điều tra tiếp.

Trên phần cứng và kernel hỗ trợ, `perf c2c` có thể phân tích cache-to-cache transfers và các dòng cache có hoạt động HITM (hit modified) nổi bật:

```bash
perf c2c record -- java -jar app.jar
perf c2c report
```

Kết quả cần được ánh xạ về địa chỉ, symbol hoặc cấu trúc dữ liệu cụ thể. HITM hoặc cache-to-cache traffic cao có thể xuất phát từ true sharing hoặc false sharing; cần kết hợp địa chỉ field, layout và quyền sở hữu dữ liệu để phân biệt.

Một số môi trường container không cho phép truy cập performance counter hoặc yêu cầu quyền kernel/admin. Nếu `perf` không có quyền hoặc event không được hỗ trợ, ghi nhận giới hạn này và dùng profiler/JFR cùng benchmark có kiểm soát.

### 5.4. Kiểm tra object layout

Java không quy định vị trí vật lý chính xác của field trong object. JVM có thể thay đổi field layout theo phiên bản, compressed oops, alignment, class hierarchy và tùy chọn runtime.

Java Object Layout (JOL) có thể giúp quan sát kích thước và offset field của object trong một JVM cụ thể. JOL không tự chứng minh false sharing, nhưng giúp kiểm tra giả thuyết rằng các field được cập nhật độc lập nằm trên cùng cache line. Với array, cần xét base offset, phần tử và alignment thực tế.

Không dựa vào thứ tự khai báo field trong source để kết luận hai field sẽ nằm cạnh nhau trong heap. Hãy kiểm tra layout trên đúng JDK và cấu hình triển khai.

## 6. Benchmark để xác nhận giả thuyết

False sharing rất dễ bị kết luận nhầm từ một benchmark ngắn. Để kiểm tra, cần so sánh các trường hợp có workload tương đương và chỉ khác cách bố trí dữ liệu.

### 6.1. Thiết kế benchmark

Một benchmark tốt nên:

1. Dùng JMH thay vì tự viết vòng lặp đo bằng `System.currentTimeMillis()`.
2. Có warmup, nhiều measurement iteration và nhiều fork để giảm ảnh hưởng trạng thái JVM.
3. Dùng cùng số thread, cùng số thao tác và cùng kiểu atomic/volatile giữa các biến thể.
4. So sánh biến độc lập đặt gần nhau với biến được tách bằng stride/padding đã kiểm tra layout.
5. Đo scaling khi tăng số thread: 1, 2, 4, 8… trong giới hạn core khả dụng.
6. Đo throughput và latency; nếu có thể, ghép với perf/JFR để tìm nguyên nhân.
7. Chạy trên máy ít nhiễu, pin/affinity thread nếu phù hợp và ghi rõ CPU model, OS, JDK, GC và cgroup quota.

Ví dụ dưới đây minh họa cấu trúc benchmark JMH với hai counter trong cùng một array so với hai counter cách xa nhau. Nó là một phép thử giả thuyết, không bảo đảm hai index liền kề luôn cùng cache line trên mọi JVM/CPU; cần kiểm tra layout và chạy trên đúng nền tảng.

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLongArray;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Group;
import org.openjdk.jmh.annotations.GroupThreads;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@State(Scope.Group)
public class CounterLayoutBenchmark {
    private final AtomicLongArray adjacent = new AtomicLongArray(2);
    private final AtomicLongArray separated = new AtomicLongArray(16);

    @Benchmark
    @Group("adjacent")
    @GroupThreads(1)
    public long adjacentA() {
        return adjacent.incrementAndGet(0);
    }

    @Benchmark
    @Group("adjacent")
    @GroupThreads(1)
    public long adjacentB() {
        return adjacent.incrementAndGet(1);
    }

    @Benchmark
    @Group("separated")
    @GroupThreads(1)
    public long separatedA() {
        return separated.incrementAndGet(0);
    }

    @Benchmark
    @Group("separated")
    @GroupThreads(1)
    public long separatedB() {
        return separated.incrementAndGet(8);
    }
}
```

Hai group được JMH đo riêng. Index 0 và 1 ở group `adjacent` có cơ hội nằm cùng line; index 0 và 8 ở group `separated` cách nhau 64 byte theo kích thước phần tử `long` 8 byte. Nếu cache line hoặc base alignment của nền tảng khác, stride cần điều chỉnh. Benchmark cũng có thể bị ảnh hưởng bởi chi phí CAS của `AtomicLongArray`; vì cả hai group đều dùng cùng API, phép so sánh giúp quan sát tác động tương đối của vị trí dữ liệu, nhưng vẫn cần xác nhận bằng profiler phần cứng.

### 6.2. Tránh benchmark sai

- Không dùng một thread cho biến thể này và nhiều thread cho biến thể kia.
- Không đo chung thời gian khởi động JVM với thời gian steady-state.
- Không để các thread benchmark cùng ghi một counter duy nhất nếu mục tiêu là false sharing; đó là true sharing.
- Không bỏ qua GC, allocation hoặc background workload.
- Không kết luận từ một lần chạy hoặc một CPU model.
- Không giả định `volatile`, atomic hay `@Contended` tự động loại bỏ mọi cache contention.

## 7. Các cách giảm false sharing

### 7.1. Tách dữ liệu được ghi thường xuyên

Nếu nhiều thread cập nhật các counter độc lập, có thể đặt chúng ở các vùng nhớ cách nhau đủ xa để không dùng chung cache line. Cần xác nhận alignment và layout thay vì dựa vào số byte padding cố định trong source.

Trong Java, HotSpot có annotation nội bộ `@Contended` để yêu cầu padding quanh field hoặc class trong một số cấu hình. Đây không phải API Java chuẩn ổn định cho mọi JVM; việc dùng thường cần tùy chọn runtime như `-XX:-RestrictContended`, và có thể thay đổi theo phiên bản JDK. Padding tăng footprint bộ nhớ, vì vậy chỉ dùng sau khi benchmark chứng minh lợi ích.

### 7.2. Dùng per-thread hoặc per-worker accumulator

Thay vì mọi worker ghi vào một counter chung, mỗi worker có thể cập nhật bộ đếm riêng. Một bước tổng hợp định kỳ cộng các giá trị lại.

Ưu điểm là giảm số lần nhiều core tranh chấp cùng địa chỉ. Đổi lại, cần quy định cách đọc snapshot, xử lý worker kết thúc và quản lý số accumulator khi thread pool thay đổi kích thước.

### 7.3. Dùng `LongAdder` cho thống kê nhiều writer

`LongAdder` phân tán cập nhật qua nhiều cell khi contention tăng, phù hợp với thống kê như request count hoặc event count khi cần throughput ghi cao.

```java
import java.util.concurrent.atomic.LongAdder;

final class RequestMetrics {
    private final LongAdder completed = new LongAdder();

    void recordCompleted() {
        completed.increment();
    }

    long completedCount() {
        return completed.sum();
    }
}
```

`sum()` không phải snapshot nguyên tử nếu có update đồng thời; giá trị có thể phản ánh trạng thái trong lúc các thread vẫn đang cập nhật. `LongAdder` phù hợp cho metric thống kê, không phù hợp khi cần cấp sequence ID duy nhất hoặc quyết định logic dựa trên một giá trị tổng chính xác tại một thời điểm.

### 7.4. Gom cập nhật theo batch

Worker có thể tích lũy nhiều thay đổi cục bộ rồi cập nhật shared state một lần. Ví dụ, thay vì tăng global counter cho từng record, worker đếm cục bộ 500 record rồi cộng một lần. Điều này giảm tần suất truy cập điểm nóng.

Batching làm thay đổi độ mới của metric và có thể làm mất cập nhật nếu worker crash trước khi flush. Cần chọn batch size theo độ trễ chấp nhận được và yêu cầu durability.

### 7.5. Phân vùng dữ liệu và ownership

Gán mỗi partition cho một worker hoặc một nhóm worker giúp giảm truy cập chéo. Dữ liệu có thể được shard theo tenant, key range hoặc hash. Nếu một partition vẫn quá nóng, cần chia nhỏ hoặc áp dụng cơ chế xử lý hot key.

Partitioning giảm tranh chấp nhưng tăng chi phí routing, merge kết quả và cân bằng tải. Một shard lớn hơn nhiều shard khác có thể trở thành bottleneck riêng.

## 8. Các cách giảm true data contention

False sharing và true sharing cần giải pháp khác nhau. Nếu nhiều thread thực sự cần cập nhật cùng một giá trị, chỉ padding field không loại bỏ được sự tranh chấp tại địa chỉ chung.

| Kỹ thuật | Khi phù hợp | Đánh đổi |
|---|---|---|
| Giảm critical section | Lock bảo vệ quá nhiều công việc | Cần giữ invariant khi tách vùng khóa |
| Lock striping | Nhiều key độc lập dùng chung một lock | Có thể còn collision giữa key khác nhau |
| Per-thread accumulator | Counter/statistics nhiều writer | Snapshot và aggregation phức tạp hơn |
| `LongAdder` | Counter thống kê có nhiều writer | `sum()` không phải snapshot nguyên tử; không cấp ID |
| Batch update | Nhiều update nhỏ vào một điểm nóng | Tăng độ trễ cập nhật và cần flush đúng lúc |
| Immutable snapshot / copy-on-write | Đọc nhiều, ghi ít | Copy có thể tốn CPU và bộ nhớ |
| Sharding theo key/tenant | Dữ liệu có thể phân vùng độc lập | Cần routing, merge và xử lý hot shard |
| Queue single-writer | Nhiều producer, một consumer sở hữu state | Queue có thể trở thành bottleneck và thêm latency |

Nếu dùng lock, giữ lock trong thời gian ngắn và tránh I/O, sleep hoặc gọi callback bên ngoài khi đang giữ lock. Nếu dùng atomic, giảm số thread cùng ghi một địa chỉ và tránh vòng lặp CAS có công việc lớn bên trong.

## 9. Quy trình chẩn đoán từ triệu chứng đến nguyên nhân

Một quy trình thực tế có thể đi theo các bước:

1. **Xác nhận vấn đề**: đo throughput, p95/p99 latency, CPU time và số worker khi tăng concurrency. Xác định điểm mà thêm worker không còn cải thiện.
2. **Loại trừ giới hạn bên ngoài**: kiểm tra CPU quota/throttling của container, CPU host, memory pressure, GC, I/O và dependency. Nếu container bị throttling, chưa thể kết luận false sharing.
3. **Xác định loại chờ**: lấy nhiều thread dump; dùng JFR để xem monitor enter, thread park và CPU samples. Nhiều thread BLOCKED gợi ý lock contention; CPU cao với ít block có thể là CAS/cache issue hoặc tính toán.
4. **Tìm hot data**: xác định counter, queue index, cache entry, array hoặc shard được cập nhật thường xuyên. So sánh phân phối update theo key/tenant.
5. **Đo ở mức phần cứng**: nếu nghi false sharing, dùng perf c2c hoặc công cụ tương đương để tìm cache-to-cache traffic/HITM; xác định địa chỉ và symbol liên quan.
6. **Kiểm tra layout**: dùng JOL hoặc thông tin runtime để xem offset/alignment của field/array trên đúng JDK và nền tảng.
7. **Tạo benchmark cô lập**: dùng JMH so sánh bố trí liền kề và tách biệt, giữ nguyên workload, số thread và atomic semantics.
8. **Thử một thay đổi**: padding, per-thread counter, batching, lock striping hoặc partitioning tùy nguyên nhân.
9. **Đo lại và kiểm tra tính đúng**: xác nhận throughput/latency cải thiện, không mất update, không vi phạm ordering và không tăng footprint quá mức.
10. **Theo dõi dưới tải thực**: kiểm tra metric theo tenant, CPU, queue, GC và cache traffic sau khi triển khai.

## 10. Ví dụ: counter thống kê trở thành điểm nóng

Một dịch vụ có 16 worker xử lý event. Mỗi event gọi `globalCounter.incrementAndGet()`. Khi tăng từ 4 lên 16 worker, CPU usage tăng nhưng throughput gần như không đổi.

Phân tích:

- Nếu mọi worker cập nhật cùng `AtomicLong`, đây là true sharing. Tất cả cần quyền ghi trên cùng vị trí và có thể retry CAS.
- Nếu mỗi worker có một counter riêng nhưng các counter nằm sát nhau trong một array, đây có thể là false sharing. Mỗi worker ghi địa chỉ riêng, nhưng cache line vẫn bị chuyển giữa core.
- Nếu thread dump cho thấy nhiều worker BLOCKED trên cùng monitor, vấn đề có thể là lock contention thay vì false sharing.

Hướng xử lý tùy yêu cầu:

- Nếu chỉ cần metric số event, dùng `LongAdder` hoặc per-worker counters rồi tổng hợp.
- Nếu cần sequence ID duy nhất, giữ cơ chế atomic chung hoặc cấp ID theo block để giảm số lần tranh chấp mà vẫn bảo đảm uniqueness.
- Nếu cần cập nhật trạng thái theo tenant, shard counter theo tenant và tổng hợp khi đọc.
- Nếu perf c2c cho thấy cache line của các counter riêng bị HITM, kiểm tra layout rồi tách chúng bằng padding hoặc stride phù hợp.

Không chọn giải pháp chỉ dựa trên tên hiện tượng. Một `LongAdder` có thể giảm true sharing cho counter thống kê; padding có thể giảm false sharing giữa counter độc lập; hai kỹ thuật không thay thế nhau trong mọi trường hợp.

## 11. Những nhầm lẫn thường gặp

- **“Mỗi thread ghi biến riêng thì không thể tranh chấp.”** Sai: các biến riêng vẫn có thể dùng chung cache line.
- **“False sharing gây sai dữ liệu.”** Không nhất thiết. Nó chủ yếu làm giảm hiệu năng; data race mới là vấn đề tính đúng đắn.
- **“Thêm `volatile` sẽ sửa data race của phép tăng.”** Sai: `volatile` không làm read-modify-write thành atomic.
- **“Dùng atomic là hết contention.”** Sai: atomic bảo đảm thao tác nguyên tử nhưng nhiều writer trên cùng địa chỉ vẫn phải phối hợp.
- **“Thread dump có thể chỉ ra false sharing.”** Thường không. False sharing không nhất thiết làm thread block; cần đo cache/coherence ở mức phần cứng.
- **“Cache miss cao chứng minh false sharing.”** Sai: cache miss có nhiều nguyên nhân; cần cache-to-cache analysis và ánh xạ địa chỉ.
- **“Field khai báo cạnh nhau chắc chắn nằm cùng cache line.”** Không thể kết luận từ source; JVM quyết định object layout và alignment.
- **“Padding càng nhiều càng tốt.”** Sai: padding làm tăng footprint, pressure lên cache/TLB và có thể giảm locality.
- **“`LongAdder` thay được mọi `AtomicLong`.”** Sai: semantics đọc tổng và yêu cầu uniqueness/atomic snapshot khác nhau.

## 12. Checklist đánh giá false sharing và data contention

Khi một tác vụ song song không scale theo số worker, hãy kiểm tra:

1. Chương trình có data race hoặc vi phạm Java Memory Model không?
2. Nhiều thread có ghi cùng một biến logic, counter hoặc hot key không?
3. Có lock contention, CAS retry hoặc queue coordination không?
4. Các biến độc lập có nằm trên cùng cache line không?
5. Có bằng chứng cache-to-cache traffic/HITM từ perf c2c hoặc công cụ tương đương không?
6. Layout object/array đã được kiểm tra trên đúng JDK và CPU chưa?
7. Benchmark có dùng JMH, warmup, fork, cùng concurrency và workload tương đương không?
8. Có thể dùng per-thread accumulator, batching, sharding, lock striping hoặc padding không?
9. Giải pháp có giữ đúng semantics, ordering, snapshot và durability không?
10. Có đo lại throughput, p95/p99, CPU, memory footprint và hiệu năng dưới tải thật không?

## Kết luận

Data contention và false sharing đều có thể khiến tác vụ song song không tăng throughput dù đã thêm worker, nhưng nguyên nhân khác nhau. True sharing xảy ra khi nhiều thread thực sự cần cập nhật cùng trạng thái; false sharing xảy ra khi các thread cập nhật dữ liệu độc lập nhưng dữ liệu nằm trên cùng cache line. Data race lại là lỗi đồng bộ và tính đúng đắn, cần xử lý riêng theo Java Memory Model.

Hãy bắt đầu bằng thread dump, JFR và CPU profile để phân biệt lock contention với CPU-bound/cache issue; dùng perf c2c và JOL để kiểm tra false sharing; dùng JMH để xác nhận trước/sau. Sau đó chọn biện pháp đúng với nguyên nhân: giảm critical section, sharding, batching, per-thread counters, `LongAdder`, lock striping hoặc padding có kiểm chứng. Chỉ coi tối ưu thành công khi hiệu năng cải thiện mà tính đúng đắn và semantics của ứng dụng vẫn được giữ nguyên.
