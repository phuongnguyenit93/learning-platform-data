# Đo chi phí khóa trước khi chọn ReadWriteLock

## 1. ReadWriteLock không tự động nhanh hơn khóa độc quyền

`ReadWriteLock` cho phép nhiều thread cùng giữ read lock, trong khi write lock cần quyền truy cập độc quyền. Mô hình này có vẻ hấp dẫn với dữ liệu được đọc thường xuyên và cập nhật ít. Tuy nhiên, thêm một loại khóa cũng thêm chi phí quản lý trạng thái, tranh chấp bộ nhớ và phối hợp giữa reader với writer.

Vì vậy, không nên chọn `ReadWriteLock` chỉ vì tỷ lệ đọc cao. Cần đo trên workload gần với ứng dụng thật, so sánh với các lựa chọn có cùng ngữ nghĩa và đánh giá cả throughput lẫn latency.

Một read lock có thể đắt hơn synchronized hoặc ReentrantLock trong các tình huống ít tranh chấp, vì mỗi lần đọc vẫn phải tham gia giao thức quản lý reader. Khi nhiều reader cùng cập nhật trạng thái khóa, cache line chứa trạng thái đồng bộ có thể trở thành điểm tranh chấp. Nếu critical section rất ngắn, chi phí khóa có thể lớn hơn thời gian bảo vệ dữ liệu.

Ngược lại, khi nhiều thread đọc cùng một cấu trúc dữ liệu trong thời gian đủ dài, khả năng đọc song song có thể bù lại overhead. Writer vẫn cần độc quyền và có thể phải chờ các reader hiện tại hoàn tất.

Bài thuộc chương **ReadWriteLock** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 còn được dùng trong Java hiện đại, bao gồm collections, concurrency, lock và Java Memory Model. Nội dung tập trung vào phương pháp đo chi phí và chọn khóa dựa trên bằng chứng.

## 2. Hiểu workload trước khi đo

Một benchmark chỉ có ý nghĩa khi mô tả đúng công việc ứng dụng thực hiện. Trước khi viết benchmark, hãy xác định ít nhất các yếu tố sau.

| Yếu tố | Câu hỏi cần trả lời | Ảnh hưởng tới lựa chọn |
| --- | --- | --- |
| Tỷ lệ đọc/ghi | Bao nhiêu phần trăm thao tác đọc và ghi? | ReadWriteLock có lợi thế tiềm năng khi đọc chiếm ưu thế |
| Số thread đồng thời | Có bao nhiêu reader và writer cùng hoạt động? | Tranh chấp tăng theo mức đồng thời |
| Thời gian critical section | Mỗi thao tác giữ khóa trong bao lâu? | Section quá ngắn có thể khiến overhead khóa chiếm phần lớn thời gian |
| Chi phí công việc bên trong | Có tính toán, truy cập bộ nhớ hay I/O? | I/O trong khóa thường kéo dài thời gian chặn các thread khác |
| Kích thước dữ liệu | Dữ liệu nhỏ hay lớn, có locality tốt không? | Cache, cấp phát và chi phí truy cập có thể chi phối kết quả |
| Mẫu truy cập | Mọi thread cùng một key hay phân tán nhiều key? | Một khóa toàn cục có thể tạo contention không cần thiết |
| Yêu cầu latency | Chỉ cần throughput hay phải giữ p95/p99 thấp? | Throughput cao vẫn có thể đi kèm thời gian chờ đuôi lớn |
| Công bằng | Writer có được phép chờ lâu khi reader liên tục tới không? | Fairness ảnh hưởng thứ tự chờ và throughput |

### 2.1. Tỷ lệ đọc/ghi không phải yếu tố duy nhất

Có thể bắt đầu với một số kịch bản:

- 99% đọc, 1% ghi.
- 90% đọc, 10% ghi.
- 70% đọc, 30% ghi.
- 50% đọc, 50% ghi.
- 10% đọc, 90% ghi.

Các tỷ lệ này là điểm bắt đầu để khảo sát, không phải ngưỡng quyết định phổ quát. Một workload 99% đọc nhưng mỗi lần đọc chỉ lấy một trường rất nhanh có thể không hưởng lợi từ ReadWriteLock. Một workload 70% đọc với mỗi lượt đọc duyệt cấu trúc dữ liệu lớn có thể có kết quả khác.

Cũng cần kiểm tra phân bố truy cập. Nếu mọi thread tập trung vào cùng một đối tượng hoặc key, contention khác với trường hợp mỗi thread truy cập một vùng dữ liệu độc lập.

### 2.2. Đo thời gian giữ khóa, không chỉ thời gian của phương thức

Một phương thức có thể mất 10 ms nhưng chỉ giữ lock 100 µs; phần còn lại là xử lý bên ngoài critical section. Ngược lại, một phương thức mất 200 µs và giữ lock trong toàn bộ thời gian đó có thể chặn writer hoặc reader khác đáng kể.

Hãy phân biệt:

- **Wait time:** thời gian thread chờ lấy lock.
- **Hold time:** thời gian thread giữ lock.
- **Operation latency:** tổng thời gian từ lúc bắt đầu thao tác đến khi hoàn tất.
- **Throughput:** số thao tác hoàn tất trên một đơn vị thời gian.

Nếu chỉ đo tổng latency, bạn chưa biết độ trễ đến từ chờ khóa, công việc bên trong critical section hay phần xử lý còn lại.

Không đặt log hoặc `System.out.println` trong vùng benchmark. I/O console có thể lấn át chi phí khóa và làm sai kết luận.

## 3. Các lựa chọn cần đưa vào phép so sánh

Không nên chỉ so ReadWriteLock với một cách triển khai duy nhất. Tùy semantics của dữ liệu, các lựa chọn hiện hành có thể gồm:

| Cách đồng bộ | Đặc điểm | Khi nên đưa vào benchmark |
| --- | --- | --- |
| `synchronized` | Khóa độc quyền tích hợp trong ngôn ngữ | Baseline đơn giản cho critical section ngắn |
| `ReentrantLock` | Khóa độc quyền với API `Lock`, hỗ trợ tryLock, interruptible acquisition và Condition | Khi ứng dụng cần các khả năng điều khiển của Lock |
| `ReentrantReadWriteLock` | Nhiều reader hoặc một writer | Khi workload có nhiều đọc đồng thời và ghi tương đối ít |
| `ConcurrentHashMap` | Cấu trúc map hỗ trợ truy cập đồng thời theo hợp đồng riêng | Khi bài toán thực sự là thao tác map và không cần một invariant nhiều bước được bảo vệ bởi khóa toàn cục |
| `StampedLock` | Read/write lock có optimistic read và lock stamp | Khi có thể xác thực optimistic read và chấp nhận mô hình API phức tạp hơn |

Các lựa chọn này không luôn thay thế trực tiếp cho nhau. Ví dụ, `ConcurrentHashMap` không tự bảo vệ một invariant trải qua nhiều key hoặc nhiều đối tượng. Benchmark phải giữ nguyên tính đúng đắn của thao tác, không được bỏ đồng bộ chỉ để tạo một con số nhanh hơn.

### 3.1. Baseline phải có cùng ngữ nghĩa

Giả sử dữ liệu là một map được chia sẻ. Khi so sánh `synchronized`, `ReentrantLock` và `ReentrantReadWriteLock`, cả ba phiên bản phải:

- Bảo vệ cùng dữ liệu.
- Thực hiện cùng thao tác đọc và ghi.
- Dùng cùng số reader/writer.
- Có cùng cách khởi tạo và trạng thái dữ liệu.
- Trả về hoặc tiêu thụ kết quả để JIT không thể loại bỏ công việc.
- Không thêm logging, cấp phát hoặc I/O khác nhau giữa các biến thể.

Nếu một phiên bản dùng khóa độc quyền để bảo vệ `HashMap` còn phiên bản khác đọc `HashMap` không khóa, phép so sánh không hợp lệ vì semantics đã khác.

### 3.2. Không mặc định ReadWriteLock phù hợp với mọi cấu trúc

Nếu dữ liệu có thể được biểu diễn bằng object bất biến và thay thế bằng snapshot mới, mô hình công bố snapshot có thể giảm nhu cầu khóa đọc. Nếu bài toán là map đồng thời theo key, `ConcurrentHashMap` có thể phù hợp hơn. Nếu critical section ngắn và contention thấp, khóa độc quyền đơn giản thường dễ suy luận và có thể nhanh hơn.

Hãy đo lựa chọn thực sự phù hợp với mô hình dữ liệu, thay vì biến benchmark thành cuộc đua giữa các API có semantics khác nhau.

## 4. Những chi phí riêng của ReadWriteLock

### 4.1. Quản lý reader vẫn là công việc đồng bộ

Nhiều reader có thể cùng giữ read lock, nhưng mỗi lần acquire/release vẫn cần cập nhật hoặc kiểm tra trạng thái khóa. Khi có rất nhiều reader trên nhiều core, thao tác cập nhật trạng thái chung có thể gây cache-coherence traffic.

Do đó, "nhiều reader cùng chạy" không đồng nghĩa "read lock miễn phí". Nếu thao tác đọc chỉ là một phép lấy trường đơn giản, chi phí quản lý lock có thể lớn hơn công việc được bảo vệ.

### 4.2. Writer phải chờ reader và reader phải chờ writer

Write lock là độc quyền. Khi writer cần cập nhật, nó phải đợi các reader đang giữ read lock kết thúc. Trong thời gian writer giữ write lock, reader mới cũng không thể tiến hành đọc qua read lock.

Nếu critical section của reader kéo dài, writer latency có thể tăng. Nếu writer thường xuyên tới, reader throughput và latency cũng có thể suy giảm.

### 4.3. Fairness có thể đổi throughput và thời gian chờ

`ReentrantReadWriteLock` có chế độ không công bằng mặc định và có thể tạo với chế độ công bằng:

```java
ReadWriteLock nonFair =
        new ReentrantReadWriteLock();

ReadWriteLock fair =
        new ReentrantReadWriteLock(true);
```

- Chế độ không công bằng thường có throughput tốt hơn, nhưng một reader hoặc writer có thể bị trì hoãn rất lâu trong tình huống cạnh tranh kéo dài.
- Chế độ công bằng dùng chính sách gần theo thứ tự thread chờ lấy khóa. Nó có thể giảm nguy cơ một nhóm thread bị bỏ đói, nhưng thường làm giảm throughput.
- Công bằng không phải bảo đảm thời gian chờ tối đa hoặc deadline cứng.
- `tryLock()` không chờ vẫn có thể lấy lock ngay cả khi lock được cấu hình công bằng, nếu lock đang sẵn sàng.

Nếu hệ thống có yêu cầu writer không được chờ quá lâu, hãy đo riêng writer wait time và tail latency. Đừng suy ra fairness chỉ từ throughput tổng.

### 4.4. Read-to-write upgrade không phải thao tác chuyển đổi an toàn mặc định

`ReentrantReadWriteLock` cho phép writer lấy read lock để downgrade: writer lấy write lock, sau đó lấy read lock rồi mới nhả write lock. Nhờ vậy, thread vẫn giữ quyền đọc khi writer khác chưa thể chen vào.

Chiều ngược lại, đang giữ read lock rồi gọi `writeLock().lock()` để nâng cấp có thể deadlock vì thread đang giữ read lock ngăn writer lấy write lock, trong khi chính thread đó chờ write lock.

Nếu cần cập nhật dựa trên dữ liệu đã đọc, có thể nhả read lock, lấy write lock rồi kiểm tra lại predicate/trạng thái trước khi ghi. Không giả định dữ liệu vẫn giữ nguyên trong khoảng giữa hai lần khóa.

`StampedLock` có các thao tác chuyển đổi stamp riêng, nhưng đây là API khác với `ReadWriteLock`, không reentrant và cần dùng đúng hợp đồng của nó.

## 5. Chọn công cụ benchmark phù hợp

Microbenchmark JVM rất dễ đo sai do JIT compilation, dead-code elimination, warmup, garbage collection, CPU frequency scaling và tương tác giữa các thread.

Với benchmark Java hiện đại, `Java Microbenchmark Harness (JMH)` là công cụ chuyên dụng nên cân nhắc. JMH không thuộc JDK và không phải API Java 5; nó là công cụ benchmark được dùng trong hệ sinh thái Java hiện đại. Có thể dùng JMH để đo các API concurrency từ Java 5 trên một JDK còn được hỗ trợ.

JMH giúp tổ chức warmup, measurement, fork và đồng bộ benchmark thread. Nó không tự biến workload tổng hợp thành đại diện hoàn hảo cho production.

### 5.1. Những khái niệm cần cấu hình

| Thành phần | Mục đích |
| --- | --- |
| Warmup iterations | Cho JVM có thời gian biên dịch và ổn định hành vi |
| Measurement iterations | Thu kết quả sau warmup |
| Forks | Chạy benchmark trong JVM process riêng để giảm ảnh hưởng trạng thái JVM trước đó |
| Thread groups | Mô phỏng số reader và writer trong một nhóm workload |
| Benchmark mode | Đo throughput hoặc thời gian mỗi thao tác |
| State scope | Xác định dữ liệu được chia sẻ giữa benchmark thread ở phạm vi nào |
| Profiler | Quan sát allocation, GC, CPU hoặc các chỉ số phù hợp khác |

Không lấy kết quả một lần chạy ngắn làm kết luận. Chạy nhiều fork, warmup và measurement đủ dài, giữ môi trường tương đương giữa các phiên bản.

## 6. Ví dụ JMH: nhóm reader và writer dùng ReadWriteLock

Ví dụ sau mô phỏng bảy reader và một writer cùng truy cập map. `Scope.Group` làm cho các thread trong cùng benchmark group dùng chung trạng thái.

Tạo benchmark trong dự án JMH hiện đại:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Group;
import org.openjdk.jmh.annotations.GroupThreads;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Group)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class ReadWriteLockBenchmark {

    private final Map<Integer, Integer> data =
            new HashMap<Integer, Integer>();

    private final ReadWriteLock rwLock =
            new ReentrantReadWriteLock();

    private final Lock readLock = rwLock.readLock();
    private final Lock writeLock = rwLock.writeLock();

    @Setup
    public void setup() {
        data.put(Integer.valueOf(1), Integer.valueOf(0));
    }

    @Benchmark
    @Group("mixed")
    @GroupThreads(7)
    public int read() {
        readLock.lock();
        try {
            return data.get(Integer.valueOf(1)).intValue();
        } finally {
            readLock.unlock();
        }
    }

    @Benchmark
    @Group("mixed")
    @GroupThreads(1)
    public void write() {
        writeLock.lock();
        try {
            int current = data.get(Integer.valueOf(1)).intValue();
            data.put(Integer.valueOf(1), Integer.valueOf(current + 1));
        } finally {
            writeLock.unlock();
        }
    }
}
```

Cách đọc ví dụ:

- Có bảy thread gọi benchmark `read` và một thread gọi benchmark `write` trong group `mixed`.
- Reader cùng giữ read lock nên có thể chạy đồng thời.
- Writer lấy write lock nên loại trừ reader và writer khác trong critical section.
- `HashMap` chỉ được truy cập bên trong lock tương ứng.
- Kết quả đọc được trả về để JMH sử dụng, tránh biến phép đọc thành công việc không có observable result.

Tỷ lệ bảy reader trên một writer là tỷ lệ thread được cấu hình, **không phải cam kết chính xác rằng 87,5% số operation hoàn tất là đọc**. Tốc độ hoàn tất của từng phương thức phụ thuộc thời gian chờ và thời gian thực thi. Hãy ghi lại cấu hình thread group cùng kết quả benchmark để người đọc hiểu workload đã đo.

### 6.1. So sánh với synchronized và ReentrantLock

Tạo các biến thể benchmark tương đương, chỉ thay cơ chế đồng bộ:

- `synchronized`: cùng map và cùng critical section; cả reader lẫn writer vào cùng monitor.
- `ReentrantLock`: cùng map; cả reader lẫn writer lấy cùng exclusive lock.
- `ReentrantReadWriteLock`: reader lấy read lock, writer lấy write lock.

Không thay đổi kích thước dữ liệu, logic đọc/ghi, số thread, warmup, fork hoặc benchmark mode giữa các biến thể. Nên đặt tên kết quả theo implementation và workload để tránh nhầm lẫn.

Nếu muốn đánh giá fairness, so sánh `new ReentrantReadWriteLock(false)` và `new ReentrantReadWriteLock(true)` bằng cùng cấu hình thread group.

### 6.2. Thay đổi workload thay vì chỉ thay lock

Chạy nhiều cấu hình riêng:

| Cấu hình | Reader | Writer | Mục tiêu |
| --- | ---: | ---: | --- |
| Read-heavy | 15 | 1 | Kiểm tra khả năng mở rộng khi đọc chiếm ưu thế |
| Mixed | 7 | 1 | Quan sát nhóm đọc/ghi hỗn hợp |
| Balanced | 4 | 4 | Đo cạnh tranh hai phía |
| Write-heavy | 1 | 7 | Xác định overhead khi write lock được dùng thường xuyên |

Đây là tỷ lệ thread, không phải tỷ lệ operation. Có thể thay đổi số thread, độ dài critical section và lượng công việc đọc/ghi để tạo các workload sát thực tế hơn.

## 7. Đo throughput và latency cùng lúc

Throughput cao cho biết hệ thống hoàn tất được nhiều thao tác hơn trong một đơn vị thời gian. Nhưng nó không nói đầy đủ một request riêng lẻ phải chờ bao lâu.

Nên đo ít nhất:

- **Throughput:** số thao tác hoàn tất mỗi giây hoặc mỗi đơn vị thời gian.
- **Average latency:** thời gian trung bình mỗi thao tác; dễ bị các trường hợp chậm che khuất.
- **Percentile latency:** p50, p95, p99 hoặc percentile phù hợp SLA.
- **Writer wait time:** thời gian writer chờ lấy write lock.
- **Reader wait time:** thời gian reader chờ read lock, đặc biệt khi writer cạnh tranh.
- **Hold time:** thời gian giữ read/write lock.
- **CPU utilization:** mức sử dụng CPU và khả năng có contention làm thread quay/chờ.
- **Allocation và GC:** benchmark có tạo object không cần thiết hoặc gây áp lực bộ nhớ không.

Trong JMH, chạy throughput mode và sample-time mode như các lần benchmark riêng để hiểu cả số operation lẫn phân bố thời gian. Với latency production, dùng telemetry hoặc profiler phù hợp và đo ở đúng ranh giới request; chi phí đo cũng phải được tính đến.

### 7.1. Vì sao p99 quan trọng?

Giả sử hai lựa chọn có kết quả:

| Metric | Exclusive lock | ReadWriteLock |
| --- | ---: | ---: |
| Throughput | 100.000 op/s | 125.000 op/s |
| p50 | 20 µs | 18 µs |
| p99 | 2 ms | 15 ms |

Các con số trên chỉ minh họa cách diễn giải, không phải kết quả benchmark thực tế. ReadWriteLock có throughput cao hơn nhưng p99 xấu hơn đáng kể. Nếu ứng dụng có deadline nghiêm ngặt, sự đánh đổi này có thể không chấp nhận được.

Một benchmark chỉ báo cáo throughput có thể che giấu writer starvation hoặc tail latency tăng.

### 7.2. Đo riêng reader và writer

Kết quả tổng hợp có thể che khuất việc writer phải chờ lâu trong khi reader vẫn có throughput tốt. Nếu nghiệp vụ có cập nhật định kỳ quan trọng, hãy ghi riêng latency của writer.

Tương tự, khi write lock xuất hiện thường xuyên, reader latency có thể tăng dù số reader lớn. Hãy xem xét phân bố thời gian chờ của cả hai nhóm.

## 8. Critical section dài hay ngắn làm thay đổi kết quả

ReadWriteLock có cơ hội phát huy tác dụng khi nhiều reader có đủ công việc để chạy song song. Nhưng critical section càng dài, writer càng có thể phải chờ các reader hoàn tất.

Cần khảo sát ít nhất hai trường hợp:

1. **Critical section ngắn:** đọc một trường hoặc tra cứu một entry. Overhead acquire/release có thể chiếm phần lớn chi phí.
2. **Critical section dài:** duyệt một cấu trúc hoặc tính toán trên snapshot được bảo vệ. Khả năng nhiều reader cùng chạy có thể đem lại lợi ích rõ hơn, nhưng writer latency cũng tăng.

Không thêm `Thread.sleep()` tùy tiện trong critical section để giả lập workload. Sleep thay đổi lịch thread theo cách không đại diện cho chi phí CPU và có thể phóng đại thời gian giữ khóa. Nếu ứng dụng thực sự có công việc chờ I/O, hãy đo đúng tình huống đó ở cấp tích hợp và cân nhắc đưa I/O ra ngoài vùng khóa.

### 8.1. Không giữ lock khi gọi dịch vụ bên ngoài

Mẫu rủi ro:

```java
readLock.lock();
try {
    return remoteService.fetchData();
} finally {
    readLock.unlock();
}
```

Nếu lời gọi mạng chậm, reader giữ read lock lâu. Writer có thể phải chờ toàn bộ các lời gọi bên ngoài kết thúc. Nhiều reader cùng chờ I/O cũng không đảm bảo writer có thể tiến triển.

Một thiết kế thường tốt hơn là:

1. Lấy lock để đọc hoặc sao chép dữ liệu cần thiết.
2. Nhả lock.
3. Thực hiện I/O bên ngoài.
4. Nếu cần cập nhật trạng thái, lấy write lock và kiểm tra lại dữ liệu/predicate trước khi ghi.

Chỉ giữ khóa quanh phần truy cập trạng thái thực sự cần được bảo vệ.

## 9. Fair và non-fair: đo cả nguy cơ starvation

Với `ReentrantReadWriteLock`, constructor cho phép chọn fairness:

```java
ReadWriteLock nonFair =
        new ReentrantReadWriteLock(false);

ReadWriteLock fair =
        new ReentrantReadWriteLock(true);
```

Trong chế độ non-fair, throughput thường cao hơn vì scheduler khóa có thể cho thread mới lấy lock mà không phải tuân thủ gần theo thứ tự đến. Đổi lại, một số reader hoặc writer có thể bị trì hoãn rất lâu trong tình huống cạnh tranh.

Chế độ fair cố gắng xử lý theo thứ tự chờ gần FIFO hơn. Nó có thể giảm nguy cơ một nhóm thread bị bỏ đói, nhưng làm giảm cơ hội gom nhiều reader mới vào cùng đợt và thường giảm throughput.

Fairness không bảo đảm deadline và không loại bỏ mọi nguyên nhân starvation từ scheduler hoặc hệ điều hành. Đặc biệt, thao tác `tryLock()` không chờ có thể lấy lock ngay khi lock sẵn sàng, kể cả khi chế độ fair có thread đang đợi.

## 10. Các lỗi làm benchmark khóa mất giá trị

| Sai lầm | Vì sao kết quả sai lệch | Cách sửa |
| --- | --- | --- |
| Chỉ chạy một lần | JIT, GC và trạng thái máy có thể làm kết quả dao động | Dùng warmup, nhiều measurement và fork |
| Đo bằng một vòng lặp `nanoTime()` đơn giản | Dễ bị dead-code elimination, warmup và scheduling ảnh hưởng | Dùng JMH hoặc harness có kiểm soát |
| In log trong critical section | I/O lấn át chi phí khóa | Loại logging khỏi vùng đo |
| Dùng workload khác nhau giữa các lock | Không còn so sánh cùng semantics | Giữ nguyên dữ liệu và logic |
| Chỉ đo một thread | Không thể hiện lợi ích đọc song song hoặc contention | Tăng thread theo các kịch bản thực tế |
| Chỉ đo một tỷ lệ đọc/ghi | Kết luận phụ thuộc một workload duy nhất | Thử nhiều tỷ lệ và phân bố truy cập |
| Chỉ báo throughput | Bỏ qua writer latency và tail latency | Đo latency theo nhóm và percentile |
| Dùng dữ liệu không được bảo vệ ở một biến thể | Benchmark không còn tương đương về tính đúng đắn | Bảo vệ mọi truy cập theo cùng invariant |
| Tạo object ngẫu nhiên trong mỗi operation | Allocation/GC có thể chi phối kết quả | Tách chi phí tạo dữ liệu khỏi chi phí khóa nếu không thuộc workload |
| Chỉ dùng critical section rỗng | Đo chủ yếu overhead khóa, không đại diện công việc thật | Đo cả thao tác thực tế và một micro-case đơn giản |
| Dùng sleep để tạo critical section dài | Thay đổi scheduling và thời gian chờ không giống workload CPU/I/O | Dùng thao tác có chi phí đại diện |
| Chỉ nhìn average | Các request chậm bị che khuất | Xem p95/p99 và writer wait time |

## 11. Quy trình benchmark có thể lặp lại

Một quy trình thực tế:

1. **Ghi workload hiện tại:** tỷ lệ đọc/ghi, số thread, kích thước dữ liệu, critical section và latency mục tiêu.
2. **Chọn baseline:** thường bắt đầu với `synchronized` hoặc `ReentrantLock` nếu cần exclusive access.
3. **Tạo biến thể ReadWriteLock:** chỉ thay cơ chế khóa, giữ nguyên semantics.
4. **Chạy ma trận tải:** thay đổi tỷ lệ reader/writer, số thread và thời gian critical section.
5. **Warmup và fork:** để giảm ảnh hưởng trạng thái JVM trước đó.
6. **Thu metric:** throughput, latency percentile, reader/writer wait, CPU và GC.
7. **Lặp lại trên môi trường tương đương:** cùng JDK, cấu hình JVM, CPU, container quota và dữ liệu.
8. **Kiểm tra correctness:** xác nhận kết quả dữ liệu đúng khi có đọc/ghi đồng thời.
9. **Thử ở staging/production có kiểm soát:** xác minh benchmark phản ánh workload thật.
10. **Ghi lại quyết định:** nêu workload, số liệu, trade-off và điều kiện khiến quyết định cần xem xét lại.

### 11.1. Cấu hình môi trường phải được ghi lại

Một kết quả benchmark không có bối cảnh khó tái sử dụng. Ghi tối thiểu:

- Phiên bản JDK và JVM flags liên quan.
- CPU, số core/processor được JVM nhìn thấy và container CPU quota.
- Hệ điều hành, kiến trúc và môi trường chạy.
- Phiên bản JMH và benchmark source revision.
- Số fork, warmup iteration, measurement iteration.
- Số reader/writer, loại lock và fairness mode.
- Kích thước dữ liệu, tỷ lệ đọc/ghi và cách tạo tải.
- Metric và đơn vị được báo cáo.

Khi nâng JDK hoặc chuyển môi trường chạy, hãy benchmark lại nếu hiệu năng khóa là yếu tố quan trọng. Không suy rộng một con số từ một máy sang mọi máy.

## 12. Cách quyết định sau khi có số liệu

Có thể dùng các nguyên tắc sau để đọc kết quả:

| Kết quả quan sát | Hướng quyết định |
| --- | --- |
| Exclusive lock nhanh tương đương và latency ổn định | Giữ giải pháp đơn giản hơn |
| ReadWriteLock tăng throughput rõ rệt, reader/writer latency vẫn đạt yêu cầu | Có cơ sở cân nhắc ReadWriteLock |
| ReadWriteLock tăng throughput nhưng writer p99 vượt SLA | Không chấp nhận nếu writer latency là yêu cầu bắt buộc; thử fairness hoặc thay thiết kế |
| ReadWriteLock chậm hơn ở mọi workload thực tế | Không dùng nó cho đường xử lý đó |
| Fair mode giảm starvation nhưng throughput giảm vừa phải | Cân nhắc theo yêu cầu tiến triển của writer/reader |
| `ConcurrentHashMap` tốt hơn và thao tác chỉ theo key | Cân nhắc dùng collection đồng thời thay cho khóa ngoài |
| Lock giữ quá lâu do I/O hoặc xử lý không liên quan | Rút ngắn critical section trước khi đổi loại lock |

Đừng đặt một ngưỡng phần trăm cố định để quyết định. Mức cải thiện cần đủ lớn so với độ dao động benchmark và có ý nghĩa với SLA, chi phí vận hành, độ phức tạp code.

### 12.1. Ví dụ cách diễn giải

Giả sử phép đo trên workload thực tế cho thấy:

- `ReentrantLock` đạt throughput tốt nhất khi chỉ có ít thread.
- `ReentrantReadWriteLock` cải thiện throughput ở kịch bản nhiều reader và ít writer.
- Khi writer tăng, thời gian chờ write lock tăng mạnh.
- Fair mode giảm độ lệch thời gian chờ giữa reader và writer nhưng throughput giảm.

Kết luận hợp lý không phải "ReadWriteLock nhanh hơn" hoặc "ReentrantLock nhanh hơn". Kết luận phải gắn với workload: ReadWriteLock có lợi ở đường đọc nhiều, còn đường cập nhật thường xuyên có thể phù hợp hơn với exclusive lock hoặc một thiết kế dữ liệu khác.

Các số liệu phải đến từ benchmark của chính hệ thống. Ví dụ này chỉ mô tả cách lập luận, không phải kết quả đo sẵn.

## 13. Những câu hỏi cần trả lời trước khi chọn ReadWriteLock

- Đọc có thực sự chiếm ưu thế trong workload production không?
- Nhiều reader có cùng truy cập một trạng thái cần khóa không?
- Critical section đủ dài để lợi ích đọc song song bù overhead không?
- Writer latency có đạt yêu cầu khi reader hoạt động liên tục không?
- Có thể rút ngắn critical section hoặc đưa I/O ra ngoài không?
- Có thể dùng immutable snapshot hoặc collection đồng thời phù hợp hơn không?
- Có cần fairness để giảm nguy cơ writer bị trì hoãn không?
- Benchmark đã đo p95/p99, wait time và hold time chưa?
- Các biến thể có cùng semantics và được kiểm tra correctness chưa?
- Kết quả có lặp lại trên JDK và môi trường mục tiêu không?

Nếu chưa trả lời được những câu hỏi này, chưa có đủ bằng chứng để thay exclusive lock bằng ReadWriteLock.

## 14. Bài tập tự kiểm tra

1. Vì sao tỷ lệ đọc 99% chưa đủ để kết luận ReadWriteLock sẽ nhanh hơn?
2. Phân biệt wait time, hold time và operation latency.
3. Vì sao read lock vẫn có overhead dù nhiều reader được phép chạy đồng thời?
4. Khi writer giữ write lock, reader mới có thể tiếp tục đọc qua read lock không?
5. Vì sao critical section ngắn có thể khiến exclusive lock nhanh hơn ReadWriteLock?
6. Một benchmark chỉ báo throughput có thể bỏ sót vấn đề gì?
7. Fair mode của ReentrantReadWriteLock nhằm giải quyết vấn đề nào và có trade-off gì?
8. `tryLock()` có luôn tuân thủ thứ tự chờ của fair lock không?
9. Vì sao không nên giữ read lock trong lúc gọi dịch vụ mạng?
10. JMH giúp kiểm soát những yếu tố benchmark JVM nào?
11. Vì sao benchmark không khóa không phải baseline hợp lệ nếu dữ liệu mutable được chia sẻ?
12. Khi nào ConcurrentHashMap có thể phù hợp hơn khóa ngoài?
13. ReadWriteLock có hỗ trợ nâng cấp trực tiếp từ read lock lên write lock an toàn không?
14. Cần ghi lại thông tin môi trường nào để kết quả benchmark có thể tái lập?

**Gợi ý đáp án:**

1. Vì còn phụ thuộc số thread, thời gian critical section, chi phí đọc, contention, cache và tần suất writer.
2. Wait time là thời gian chờ lấy lock; hold time là thời gian giữ lock; operation latency là tổng thời gian của thao tác.
3. Reader vẫn phải tham gia giao thức acquire/release và có thể tranh chấp trạng thái khóa dùng chung.
4. Không. Write lock loại trừ reader và writer khác.
5. Vì overhead quản lý read/write state có thể lớn hơn phần công việc được bảo vệ.
6. Writer starvation, tail latency, reader latency và thời gian chờ theo nhóm.
7. Fair mode giảm nguy cơ một nhóm thread bị trì hoãn lâu theo chính sách gần FIFO, nhưng thường giảm throughput và không bảo đảm deadline.
8. Không. `tryLock()` không chờ có thể lấy lock ngay nếu lock sẵn sàng.
9. I/O chậm làm kéo dài thời gian giữ lock và chặn writer.
10. Warmup, measurement, fork, thread group và benchmark mode.
11. Vì kết quả không còn bảo đảm tính đúng đắn khi nhiều thread cùng sửa dữ liệu.
12. Khi thao tác là các cập nhật/truy cập map theo key và không cần một invariant rộng hơn được bảo vệ chung.
13. Không. Giữ read lock rồi chờ write lock có thể deadlock; cần nhả read, lấy write và kiểm tra lại trạng thái.
14. JDK/JVM, CPU và quota, OS, JMH version, fork/warmup/measurement, workload, lock mode và metric.

## 15. Tài liệu tham khảo

- [Java SE API — ReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReadWriteLock.html): hợp đồng read lock và write lock.
- [Java SE API — ReentrantReadWriteLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantReadWriteLock.html): fairness, reentrancy, lock downgrading và hành vi khóa.
- [Java SE API — ReentrantLock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): khóa độc quyền và chính sách fairness.
- [Java SE API — ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): lựa chọn collection đồng thời cho thao tác map.
- [OpenJDK JMH](https://github.com/openjdk/jmh): công cụ benchmark JVM với warmup, fork và các chế độ đo.
- [Java Language Specification — Java Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): quy tắc đồng bộ hóa và quan hệ bộ nhớ.

**Ghi nhớ:** ReadWriteLock chỉ đáng chọn khi khả năng nhiều reader chạy song song tạo lợi ích đo được trên workload thật. Đo tỷ lệ đọc/ghi, số thread, critical-section duration, throughput, reader/writer latency và tail latency; so sánh với exclusive lock hoặc concurrent collection có cùng semantics. Fairness có thể giảm nguy cơ starvation nhưng đổi lại throughput. Benchmark có warmup, fork, workload đại diện và kiểm tra correctness mới cung cấp bằng chứng đủ tốt cho quyết định.
