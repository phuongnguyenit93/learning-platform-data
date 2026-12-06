# Đo lượng cấp phát thực tế trước khi tối ưu cấu trúc dữ liệu

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt allocation rate, bytes per operation, heap occupancy, live set và retained size.
- Giải thích vì sao số câu lệnh `new` trong source code không phản ánh đầy đủ lượng object thực sự được cấp phát sau JIT.
- Dùng Java Flight Recorder (JFR) để tìm class và call path tạo nhiều object trong ứng dụng đang chạy.
- Dùng JMH với GC profiler để đo lượng byte cấp phát trên mỗi thao tác benchmark.
- Đo allocation theo thread khi cần khoanh vùng một đoạn code.
- Dùng Java Object Layout (JOL), heap dump và GC log đúng mục đích.
- So sánh cấu trúc dữ liệu trên cùng workload và cùng ngữ nghĩa trước khi thay đổi implementation.
- Đánh giá kết quả bằng allocation, throughput, latency và chi phí GC thay vì chỉ nhìn một con số.

## 1. Vì sao phải đo trước khi tối ưu?

Một cấu trúc dữ liệu nhìn có vẻ tốn bộ nhớ chưa chắc là nguồn cấp phát đáng kể trong ứng dụng thực tế. Ngược lại, một đoạn code ngắn có thể tạo hàng triệu object nhỏ qua mỗi request do boxing, chuyển đổi chuỗi, iterator, wrapper hoặc bản sao collection.

Tối ưu khi chưa biết allocation thực tế thường dẫn đến ba vấn đề:

- Sửa nhầm nơi không đóng góp đáng kể vào áp lực GC.
- Làm code phức tạp hơn nhưng lượng cấp phát hoặc latency gần như không đổi.
- Giảm số object nhưng vô tình tăng thời gian CPU, contention hoặc bộ nhớ được giữ sống lâu hơn.

Mục tiêu của phép đo là trả lời những câu hỏi cụ thể:

1. Workload đang tạo bao nhiêu byte mỗi giây và bao nhiêu byte cho mỗi thao tác?
2. Class nào và call path nào tạo ra nhiều allocation nhất?
3. Object được tạo rồi chết nhanh hay trở thành một phần của live set lâu dài?
4. Cấu trúc dữ liệu nào tạo ít allocation hơn khi thực hiện cùng một công việc?
5. Mức giảm allocation có cải thiện throughput, latency hoặc chi phí GC đủ để đáng thay đổi code không?

Trong module runtime JVM, việc đo allocation là một phần của thực hành giải thích GC và tối ưu runtime. Hãy bắt đầu từ workload đại diện cho ứng dụng, sau đó mới chọn công cụ và thay đổi cấu trúc dữ liệu.

## 2. Phân biệt các chỉ số bộ nhớ

Các chỉ số sau trả lời những câu hỏi khác nhau và không thể dùng thay thế cho nhau.

| Chỉ số | Ý nghĩa | Câu hỏi trả lời |
|---|---|---|
| Allocation volume | Tổng số byte được cấp phát trong một khoảng đo | Đã tạo bao nhiêu bộ nhớ mới? |
| Allocation rate | Byte cấp phát trên một đơn vị thời gian, thường là MB/s | Ứng dụng tạo object nhanh đến mức nào? |
| Bytes per operation (B/op) | Byte cấp phát trung bình cho mỗi thao tác hoàn thành | Một request hoặc operation tạo bao nhiêu byte? |
| Object count | Số object được cấp phát trong khoảng đo hoặc qua profiler | Có bao nhiêu object được tạo? |
| Heap occupancy | Dung lượng heap đang được sử dụng tại một thời điểm | Heap đang chứa bao nhiêu dữ liệu? |
| Live set | Các object còn sống sau khi GC hoàn tất ở một thời điểm quan sát | Bao nhiêu dữ liệu vẫn cần được giữ? |
| Retained size | Dung lượng chỉ có thể được giải phóng nếu một object hoặc nhóm object không còn được giữ tham chiếu | Object nào đang giữ lại nhiều bộ nhớ? |
| GC frequency/pause | Tần suất và thời gian các hoạt động GC | Allocation và object lifetime ảnh hưởng runtime thế nào? |

### 2.1. Allocation rate khác heap occupancy

Giả sử một service cấp phát 500 MB object tạm trong mỗi giây, nhưng phần lớn object chỉ sống vài mili giây. Heap có thể liên tục tăng rồi giảm qua các chu kỳ GC, trong khi live set sau GC vẫn chỉ khoảng 200 MB.

Một service khác có thể chỉ cấp phát 20 MB/s nhưng giữ lại nhiều object trong cache, khiến live set tăng đến vài GB. Hai tình huống có hình dạng bộ nhớ khác nhau:

- Allocation rate cao và object sống ngắn tạo áp lực lên GC dù live set không lớn.
- Allocation rate thấp nhưng object sống lâu có thể làm heap occupancy và retained size cao.

Vì vậy, heap dump tại một thời điểm không cho biết toàn bộ allocation đã xảy ra trước đó. Object đã được tạo rồi thu hồi trước khi dump sẽ không xuất hiện trong heap dump.

### 2.2. Bytes per operation và allocation rate

Khi workload ổn định, có thể liên hệ hai chỉ số:

\[
\text{Allocation rate} \approx \text{B/op} \times \text{Operations per second}
\]

Ví dụ, một request tạo trung bình 40 KB và service xử lý 2.000 request mỗi giây:

\[
40\ \text{KB/op} \times 2.000\ \text{op/s} \approx 80\ \text{MB/s}
\]

Đây là ước lượng theo workload và cách quy đổi KB/MB. Nếu số request có kích thước hoặc đường xử lý khác nhau, cần phân loại workload thay vì lấy một trung bình duy nhất.

### 2.3. Object count và byte count không giống nhau

Một triệu object nhỏ có thể tạo áp lực khác với vài nghìn array lớn. Số lượng object ảnh hưởng đến công việc duyệt object graph của GC; tổng byte ảnh hưởng đến dung lượng cần cấp phát và thu hồi. Hãy xem cả số object, kích thước và call path khi profiler cung cấp các thông tin đó.

## 3. Vì sao source code không cho biết chính xác allocation?

Một dòng `new` trong source là dấu hiệu có thể phát sinh object, nhưng JIT có thể tối ưu allocation nếu object không thoát khỏi phạm vi sử dụng hoặc không cần tồn tại như object thực tế.

### 3.1. Escape analysis và scalar replacement

HotSpot có thể phân tích object có thoát khỏi method hoặc thread hay không. Trong trường hợp phù hợp, JIT có thể loại bỏ allocation bằng scalar replacement: các field của object được biểu diễn trực tiếp bằng giá trị trong register hoặc stack state thay vì tạo object heap hoàn chỉnh.

Ví dụ:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

Nếu object `Point` không thoát ra ngoài và JIT có thể tối ưu method này, allocation có thể bị loại bỏ. Vì vậy, đếm số lần `new Point` trong source không nhất thiết bằng số object được cấp phát trên heap trong workload đã warm-up.

### 3.2. TLAB giúp cấp phát object nhỏ nhanh

HotSpot thường dùng Thread-Local Allocation Buffer (TLAB) cho nhiều allocation nhỏ. Mỗi thread có một vùng cấp phát riêng; việc cấp phát thông thường có thể chỉ cần tăng con trỏ trong vùng đó. Khi TLAB hết chỗ, thread cần refill hoặc xử lý theo đường cấp phát khác.

Điều này có hai hệ quả:

- Allocation nhiều không đồng nghĩa mỗi `new` đều phải tranh một global lock.
- Một số event profiler ghi nhận TLAB refill hoặc allocation ngoài TLAB, chứ không phải từng object nhỏ được cấp phát.

Object lớn hoặc allocation không phù hợp với TLAB có thể đi theo đường cấp phát ngoài TLAB. Chi tiết ngưỡng và hành vi phụ thuộc JVM, collector và cấu hình.

### 3.3. Tối ưu hóa phụ thuộc trạng thái runtime

JIT cần thời gian warm-up và profile thực thi để quyết định tối ưu. Một benchmark đo ngay từ lần gọi đầu có thể quan sát interpreter hoặc code chưa được tối ưu, trong khi production thường chạy ở trạng thái đã warm-up.

Đừng tắt JIT hoặc escape analysis chỉ để buộc mọi `new` xuất hiện trong phép đo trừ khi bạn đang điều tra chính tối ưu hóa đó. Hãy đo hành vi của cấu hình production trước; nếu cần nghiên cứu compiler, tạo một benchmark riêng với giả thuyết rõ ràng.

## 4. Quy trình đo allocation có thể lặp lại

Một phép đo đáng tin cậy cần kiểm soát workload, môi trường và thời gian đo.

### Bước 1: Chọn thao tác đại diện

Xác định một operation cụ thể, ví dụ:

- Parse một JSON request.
- Tạo response DTO từ entity.
- Tìm kiếm trong cache hoặc map.
- Xây dựng batch gồm N phần tử.
- Xử lý một message trong consumer.

Ghi lại kích thước input, tỷ lệ hit/miss, số phần tử, concurrency và đường xử lý nghiệp vụ. Không benchmark một collection với 100 phần tử rồi áp kết luận cho workload production có 100.000 phần tử.

### Bước 2: Lấy baseline

Trước khi sửa code, ghi nhận:

- JDK vendor/version, OS, kiến trúc CPU và collector.
- `-Xms`, `-Xmx`, `-Xss` cùng các tùy chọn JVM liên quan.
- Throughput, latency p50/p95/p99.
- Allocation rate và B/op nếu có.
- GC count, pause time và heap occupancy sau GC.
- Số thread, concurrency và dữ liệu đầu vào.

Baseline cần có cùng cấu hình và cùng workload để so sánh sau này.

### Bước 3: Chọn công cụ theo câu hỏi

| Câu hỏi | Công cụ phù hợp |
|---|---|
| Class/call path nào tạo nhiều object trong service? | JFR allocation events và Java Mission Control |
| Một operation tạo bao nhiêu byte trong microbenchmark? | JMH với `-prof gc` |
| Một thread cấp phát bao nhiêu byte trong một đoạn đo? | `com.sun.management.ThreadMXBean` nếu JVM hỗ trợ |
| Một object hoặc cấu trúc dữ liệu chiếm bao nhiêu byte nông? | JOL `ClassLayout` |
| Một object graph có footprint xấp xỉ bao nhiêu? | JOL `GraphLayout` |
| Object nào đang giữ live heap? | Heap dump và Eclipse MAT |
| GC có thường xuyên phải thu hồi object không? | GC log và JFR GC events |

Không có một công cụ duy nhất trả lời tất cả câu hỏi. JFR/JMH đo allocation; heap dump mô tả object còn sống tại thời điểm dump; JOL giúp hiểu layout; GC log cho biết hành vi collector.

### Bước 4: Chạy đủ warm-up và measurement

Với ứng dụng lâu dài, hãy chờ service qua giai đoạn startup và warm-up. Với benchmark, dùng nhiều warm-up iteration, measurement iteration và fork độc lập. Giữ input và concurrency giống nhau giữa baseline và candidate.

### Bước 5: Thay đổi một yếu tố mỗi lần

Ví dụ, chỉ đổi `ArrayList` sang `LinkedList` hoặc chỉ pre-size `HashMap`. Nếu cùng lúc thay collection, thuật toán, batching và GC flags, bạn sẽ khó biết thay đổi nào tạo ra kết quả.

### Bước 6: Đo lại và giải thích trade-off

So sánh B/op, allocation rate, throughput, latency và GC. Một thay đổi giảm B/op nhưng làm latency p99 xấu hơn hoặc tăng live set có thể không phải lựa chọn tốt.

## 5. Dùng Java Flight Recorder để tìm allocation trong ứng dụng

JFR là cơ chế ghi sự kiện của JVM với overhead thường thấp khi dùng cấu hình phù hợp. Nó có thể cung cấp thông tin về thread, class, stack trace, GC, compilation, monitor và allocation.

### 5.1. Ghi một recording khi ứng dụng chạy

Với JDK hỗ trợ JFR, có thể attach vào tiến trình đang chạy bằng `jcmd`:

```bash
jcmd <pid> JFR.start name=allocation settings=profile duration=60s filename=allocation.jfr
```

Lệnh trên yêu cầu ghi trong khoảng 60 giây với profile settings và lưu recording thành `allocation.jfr`. Hãy chọn khoảng thời gian có workload đại diện; recording lúc service nhàn rỗi sẽ không phản ánh allocation của giờ cao điểm.

Có thể bắt đầu recording ngay khi khởi động ứng dụng:

```bash
java -XX:StartFlightRecording=filename=allocation.jfr,settings=profile,dumponexit=true -jar application.jar
```

Tên event, mức chi tiết và cấu hình mặc định có thể thay đổi theo JDK. Kiểm tra các event được bật trong recording trước khi kết luận không có allocation event.

### 5.2. Xem tổng quan và allocation events

```bash
jfr summary allocation.jfr
```

Có thể in event allocation sample nếu recording có event này:

```bash
jfr print --events jdk.ObjectAllocationSample allocation.jfr
```

Trong Java Mission Control (JMC), mở file `.jfr`, tìm trang Memory/Allocation và nhóm theo class, thread hoặc stack trace. Tên trang và cách trình bày phụ thuộc phiên bản JMC.

### 5.3. Hiểu allocation sampling

Trong nhiều JDK hiện đại, `jdk.ObjectAllocationSample` cung cấp mẫu allocation. Event có thể chứa class được cấp phát, thread, stack trace và trường `weight` biểu thị lượng allocation ước tính gắn với mẫu. Vì đây là sampling, số event không phải số object chính xác và tổng weight là ước lượng theo phương pháp lấy mẫu.

Các event như `jdk.ObjectAllocationInNewTLAB` và `jdk.ObjectAllocationOutsideTLAB` có thể xuất hiện tùy JDK và cấu hình. Chúng mô tả những tình huống liên quan TLAB/refill hoặc allocation ngoài TLAB; không nên hiểu rằng mỗi event tương ứng một object nhỏ đã được cấp phát.

Vì vậy:

- Dùng JFR để tìm hotspot allocation và call path đáng điều tra.
- Không coi số event sample là số object tuyệt đối.
- Không cộng các loại event khác nhau một cách máy móc vì semantics và cách đo có thể khác nhau.
- Dùng benchmark có kiểm soát hoặc công cụ đo bổ sung nếu cần B/op chính xác hơn cho một operation.

### 5.4. Cách đọc allocation profile

Khi thấy một class xuất hiện nhiều trong allocation profile, hãy xem:

1. **Class:** object nào đang được tạo nhiều?
2. **Allocation stack trace:** method nào tạo object đó?
3. **Thread:** allocation đến từ request thread, scheduler, worker hay background task?
4. **Weight/estimated bytes:** lượng byte ước tính có đáng kể so với tổng không?
5. **Workload context:** sự kiện xảy ra trong parse, serialization, logging, cache miss hay một luồng nền?

Ví dụ, nếu `byte[]` chiếm tỷ lệ lớn, nguyên nhân có thể là buffer copy, serialization hoặc đọc file. Nếu `String`/`byte[]`/`char[]` nổi bật, hãy kiểm tra chuyển đổi encoding, format log và thao tác nối chuỗi. Nếu node nội bộ của collection xuất hiện nhiều, xem lại cách xây dựng và resize collection.

### 5.5. JFR không thay thế heap dump

JFR allocation profile giúp biết object được tạo ở đâu trong khoảng ghi. Heap dump giúp biết object nào còn sống và object nào đang giữ tham chiếu đến chúng tại thời điểm dump.

Nếu nghi ngờ allocation churn, ưu tiên JFR. Nếu nghi ngờ memory leak hoặc retained heap lớn, dùng heap dump và MAT để phân tích dominator tree, GC roots và retained size. Hai kỹ thuật bổ sung cho nhau.

## 6. Dùng JMH để đo bytes per operation

JMH (Java Microbenchmark Harness) là framework dành cho microbenchmark JVM. Nó xử lý các vấn đề thường làm benchmark tự viết sai lệch như warm-up, fork, dead-code elimination và cách lặp phép đo.

### 6.1. Ví dụ so sánh allocation khi xây dựng collection

Ví dụ sau xây dựng cùng một danh sách `Entry` bằng `ArrayList` và `LinkedList`:

```java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;

record Entry(int id) {}

@State(Scope.Thread)
public class CollectionAllocationBenchmark {
    @Param({"100", "10000"})
    int size;

    @Benchmark
    public List<Entry> buildArrayList() {
        List<Entry> result = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            result.add(new Entry(i));
        }
        return result;
    }

    @Benchmark
    public List<Entry> buildLinkedList() {
        List<Entry> result = new LinkedList<>();
        for (int i = 0; i < size; i++) {
            result.add(new Entry(i));
        }
        return result;
    }
}
```

Hai benchmark tạo cùng số `Entry` và trả về collection để kết quả được harness tiêu thụ. Sự khác biệt allocation chủ yếu đến từ backing array của `ArrayList` so với các node liên kết của `LinkedList`, cùng overhead của chính collection. Layout và số byte chính xác còn phụ thuộc JDK/VM.

Chạy benchmark với GC profiler:

```bash
java -jar benchmarks.jar CollectionAllocationBenchmark -prof gc
```

Xem chỉ số `gc.alloc.rate.norm`, thường được hiển thị theo `B/op`. Đây là lượng byte cấp phát trung bình cho một lần thực thi benchmark theo profiler. So sánh hai phương án ở cùng `size`, JDK, cấu hình và measurement.

### 6.2. Đọc kết quả benchmark

Một output minh họa có thể có các cột:

| Benchmark | Mode | Score | Units | `gc.alloc.rate.norm` |
|---|---|---:|---|---:|
| `buildArrayList` | thrpt | ... | ops/s | ... B/op |
| `buildLinkedList` | thrpt | ... | ops/s | ... B/op |

Không điền số minh họa thành kết luận. Chạy benchmark trên môi trường mục tiêu để lấy kết quả thực tế. Ngoài B/op, hãy xem throughput và sai số/độ biến thiên của phép đo.

### 6.3. Đo riêng construction và steady-state operation

Ví dụ trên đo việc tạo mới collection và các phần tử. Nếu production tạo collection một lần rồi thực hiện hàng triệu lookup, benchmark cần mô phỏng lookup trên collection đã được setup ở `@Setup(Level.Trial)`.

Đừng gộp construction, populate, lookup và cleanup vào một benchmark nếu bạn muốn biết chính xác giai đoạn nào tạo allocation. Hãy tạo các benchmark riêng cho từng operation.

### 6.4. Vì sao không dùng `System.nanoTime()` trong vòng lặp đơn giản?

Một vòng lặp tự viết thường không xử lý đầy đủ:

- JIT warm-up và compilation tier.
- Dead-code elimination hoặc constant folding.
- Fork độc lập và trạng thái JVM.
- GC xảy ra giữa các lần đo.
- Biến thiên do scheduler, CPU frequency và background activity.

JMH không loại bỏ mọi nhiễu, nhưng cung cấp cấu trúc đo đáng tin cậy hơn. Vẫn cần chọn workload và tham số phù hợp với câu hỏi.

## 7. Đo allocation theo thread

HotSpot cung cấp extension `com.sun.management.ThreadMXBean` với API đo số byte được cấp phát bởi một thread. Đây là API không thuộc interface `java.lang.management.ThreadMXBean` chuẩn theo cùng cách trên mọi JVM; cần kiểm tra hỗ trợ trước khi dùng.

Ví dụ:

```java
import java.lang.management.ManagementFactory;
import com.sun.management.ThreadMXBean;

public class ThreadAllocationProbe {
    public static void main(String[] args) {
        var baseBean = ManagementFactory.getThreadMXBean();
        if (!(baseBean instanceof ThreadMXBean bean)
                || !bean.isThreadAllocatedMemorySupported()) {
            throw new UnsupportedOperationException(
                "Thread allocated-memory measurement is unavailable"
            );
        }

        if (!bean.isThreadAllocatedMemoryEnabled()) {
            bean.setThreadAllocatedMemoryEnabled(true);
        }

        long threadId = Thread.currentThread().getId();
        long before = bean.getThreadAllocatedBytes(threadId);

        runMeasuredOperation();

        long after = bean.getThreadAllocatedBytes(threadId);
        System.out.println("Allocated bytes: " + (after - before));
    }

    static void runMeasuredOperation() {
        // Dat workload can do trong mot thread.
    }
}
```

### 7.1. Giới hạn của thread allocation counter

- Bộ đếm phản ánh allocation của thread được hỏi trong khoảng đo, không tự cộng allocation của thread con hoặc worker khác.
- Nó không phải phép đo native memory do `malloc()` hoặc thư viện C/C++ cấp phát.
- Phải loại bỏ warm-up, setup và log của chính đoạn đo nếu muốn cô lập operation.
- Hỗ trợ và chi phí đo phụ thuộc JVM; hãy kiểm tra trên JDK production.
- Với workload concurrent, đo một thread không đại diện cho tổng allocation của toàn service.

Đây là công cụ hữu ích để kiểm tra một đoạn xử lý đồng bộ đơn luồng hoặc một worker cụ thể. Với service nhiều thread, JFR thường phù hợp hơn để xem allocation theo toàn ứng dụng và call path.

## 8. Đo kích thước object với JOL

Java Object Layout (JOL) là công cụ phân tích layout object thực tế trên JVM đang chạy. Nó giúp thấy object header, field layout, padding và kích thước array theo cấu hình hiện tại.

Ví dụ dùng API JOL:

```java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

Entry entry = new Entry(42);
System.out.println(ClassLayout.parseInstance(entry).toPrintable());

List<Entry> entries = List.of(new Entry(1), new Entry(2));
System.out.println(GraphLayout.parseInstance(entries).toFootprint());
```

- `ClassLayout` mô tả layout và shallow size của một instance.
- `GraphLayout` duyệt object graph có thể truy cập từ root và ước lượng footprint của graph.

Graph footprint không đồng nghĩa retained size. Object có thể được chia sẻ từ root khác; JOL không thay thế phân tích dominator/GC roots trong heap dump khi cần xác định object nào giữ lại heap.

Kích thước object phụ thuộc:

- Header và alignment của object.
- Compressed ordinary object pointers (compressed oops) và compressed class pointers.
- Kiểu và cách sắp xếp field.
- Độ dài array.
- Kiến trúc và cấu hình JVM.

Không nên hard-code giả định “mọi object có header X byte” hoặc “reference luôn Y byte”. Hãy dùng JOL trên đúng JDK, flags và kiến trúc mà ứng dụng chạy.

## 9. Dùng heap dump và GC log đúng mục đích

### 9.1. Heap dump cho object còn sống

Có thể tạo heap dump từ tiến trình đang chạy:

```bash
jcmd <pid> GC.heap_dump heap.hprof
```

Mở file trong Eclipse Memory Analyzer (MAT) để xem:

- Histogram theo class.
- Dominator tree.
- Retained size và object graph.
- GC roots giữ object sống.
- Collection hoặc cache đang giữ nhiều phần tử.

Heap dump thường mô tả object heap tại thời điểm dump. Nó không lưu lại mọi object đã được tạo rồi thu hồi trước đó, vì vậy không phải công cụ chính để tìm allocation churn.

### 9.2. GC log cho áp lực thu hồi

Trên JDK 9 trở lên, có thể bật unified GC logging:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar application.jar
```

GC log giúp quan sát thời điểm GC, loại collection, dung lượng heap trước/sau và pause time theo mức log được bật. Nó có thể gợi ý allocation pressure hoặc live set tăng, nhưng thường không chỉ ra đầy đủ class và call path tạo object.

Kết hợp:

- JFR để tìm nguồn allocation.
- GC log để xem nhịp GC và tác động lên pause.
- Heap dump để tìm object còn sống và retained size.
- JOL để hiểu shallow size/layout của loại object cụ thể.

## 10. So sánh cấu trúc dữ liệu bằng phép đo

Không có cấu trúc dữ liệu tốt nhất cho mọi workload. Hãy so sánh cả chi phí allocation, truy cập, cập nhật và bộ nhớ được giữ.

### 10.1. `ArrayList` và `LinkedList`

`ArrayList` dùng một backing array chứa reference đến phần tử. Khi vượt capacity, nó cấp phát array lớn hơn và copy reference. Có thể giảm resize bằng cách truyền capacity dự kiến nếu biết kích thước.

`LinkedList` dùng node liên kết; mỗi phần tử được bọc trong node chứa item và liên kết trước/sau. Việc thêm phần tử tạo node mới, tăng số object và pointer traversal.

Với workload duyệt tuần tự hoặc truy cập theo index, `ArrayList` thường có locality tốt và ít object quản lý hơn. `LinkedList` có thể phù hợp với một số thao tác đầu/cuối khi đã có vị trí node, nhưng không nên chọn chỉ vì lý thuyết thêm/xóa giữa danh sách là O(1): tìm đến vị trí vẫn cần duyệt.

Hãy đo kích thước danh sách thực tế, tần suất thêm/xóa, cách truy cập và concurrency trước khi quyết định.

### 10.2. `HashMap` và capacity

`HashMap` cần table array và entry/node cho mapping. Khi vượt ngưỡng load factor, table có thể resize và phân bố lại entry. Nếu biết số mapping dự kiến, chọn initial capacity hợp lý có thể giảm resize và allocation tạm.

Tuy nhiên, capacity quá lớn cũng lãng phí bộ nhớ và có thể làm iteration tốn công hơn. Cấu trúc node và chiến lược resize là chi tiết implementation của JDK; đừng dựa vào layout nội bộ như một contract API.

Benchmark nên tách:

- Xây map từ đầu.
- Thêm mapping vào map đã có.
- Lookup hit và miss.
- Resize ở ngưỡng tăng trưởng.
- Iteration trên map.

### 10.3. Wrapper và primitive collections

`List<Integer>` hoặc `Map<Integer, V>` lưu reference đến wrapper object. Autoboxing có thể tạo wrapper mới khi giá trị không dùng cache hoặc khi đường code không thể tái sử dụng wrapper. Nếu dữ liệu số lớn và dày, primitive array hoặc primitive collection chuyên dụng có thể giảm object và indirection.

Ví dụ:

```java
int[] counters = new int[1_000_000];
```

Array primitive lưu giá trị trực tiếp, không cần một `Integer` object cho mỗi phần tử. Đổi lại, array có kích thước cố định và không cung cấp semantics của `List<Integer>`.

Primitive collection từ thư viện bên thứ ba có thể giảm allocation nhưng cần cân nhắc dependency, API, boxing ở ranh giới, serialization và khả năng bảo trì. Hãy đo toàn bộ đường xử lý, không chỉ vòng lặp cập nhật.

### 10.4. `ArrayDeque` và `LinkedList` cho queue/stack

Với queue hoặc stack trong bộ nhớ, `ArrayDeque` thường tránh được một node object cho mỗi phần tử như `LinkedList`. Nó dùng array vòng và có thể resize khi cần. Nếu workload có capacity dự kiến, đánh giá cách cấu hình và resize theo API/JDK đang dùng.

Đừng thay collection nếu ứng dụng cần semantics đặc biệt như null handling, iterator behavior hoặc thao tác đồng thời. Ví dụ `ArrayDeque` không cho phép null; một số queue concurrent có semantics khác hoàn toàn.

### 10.5. Buffer, String và object trung gian

Allocation lớn có thể đến từ việc copy dữ liệu hơn là cấu trúc collection:

- Nối chuỗi lặp lại trong vòng lặp.
- Chuyển `byte[]` sang `String` rồi lại encode thành `byte[]`.
- Tạo nhiều bản sao khi slice/convert dữ liệu.
- Tạo DTO trung gian qua nhiều tầng mapping.
- Tạo wrapper hoặc temporary object trong pipeline.

Đừng tự động thay mọi phép nối chuỗi bằng `StringBuilder`; compiler có thể tối ưu một số phép nối, đặc biệt trong biểu thức cố định. Hãy profile call path thực tế và benchmark đúng pattern.

## 11. Object pooling có luôn giảm allocation không?

Object pooling có thể hữu ích với tài nguyên đắt tiền hoặc có giới hạn rõ ràng, chẳng hạn connection, buffer lớn được quản lý theo pool hoặc handle native. Nhưng pooling object Java nhỏ không mặc nhiên tốt hơn tạo mới.

Lý do:

- Tạo object nhỏ trong TLAB thường rất rẻ.
- Pool cần quản lý đồng bộ hoặc cấu trúc concurrent, có thể tạo contention.
- Object được giữ lâu làm live set tăng và khiến GC phải duyệt nhiều object hơn.
- Reset trạng thái sai có thể gây bug dữ liệu hoặc rò rỉ thông tin giữa request.
- Pool có thể tạo thêm queue, wrapper, bookkeeping và allocation phụ.

Chỉ dùng pool khi có bằng chứng đo cho thấy chi phí tạo mới hoặc tài nguyên bên ngoài là bottleneck. Pool cần giới hạn kích thước, chính sách reset, timeout và cách xử lý khi tài nguyên không được trả lại.

## 12. Ví dụ quy trình A/B tối ưu một cấu trúc dữ liệu

Giả sử JFR cho thấy một request tạo nhiều `LinkedList$Node` trong call path xây dựng batch. Đội ngũ nghi ngờ batch có kích thước đã biết trước và chỉ được duyệt tuần tự.

Quy trình hợp lý:

1. Ghi lại baseline JFR trong workload có batch size đại diện.
2. Xác nhận `LinkedList$Node` chiếm tỷ lệ allocation đáng kể và call path đúng là đoạn xây batch.
3. Tạo benchmark JMH so sánh `LinkedList` và `ArrayList` với cùng số phần tử, cùng loại phần tử và cùng cách sử dụng.
4. Dùng `-prof gc` để lấy `gc.alloc.rate.norm`; đo throughput và latency của operation liên quan.
5. Thay đổi implementation trong nhánh thử nghiệm, giữ nguyên semantics và kiểm thử chức năng.
6. Chạy lại JFR trên workload tương đương để xác nhận allocation hotspot giảm trong ứng dụng thật.
7. So sánh GC pause, throughput, p95/p99 và live set để phát hiện trade-off.

Nếu benchmark cho thấy allocation giảm nhưng production không cải thiện, có thể call path đó không chi phối tổng chi phí hoặc workload thực tế khác benchmark. Không nên tiếp tục tối ưu chỉ vì một chỉ số microbenchmark đẹp hơn.

## 13. Những sai lầm phổ biến khi đo

| Sai lầm | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Đo ngay khi JVM vừa start | Bị ảnh hưởng bởi interpreter, class loading và warm-up | Dùng warm-up hoặc chờ workload ổn định |
| Đếm `new` trong source | Bỏ qua JIT optimization và allocation gián tiếp | Đo runtime bằng JFR/JMH |
| Dùng heap dump để tìm object đã chết | Object churn không xuất hiện trong dump | Dùng allocation profile |
| Coi mỗi JFR sample là một object | Đánh giá sai object count và bytes | Đọc semantics sampling và weight |
| Benchmark một lần | Kết quả dễ bị nhiễu | Dùng JMH với fork, warm-up và nhiều measurement |
| Benchmark không tiêu thụ kết quả | JIT có thể loại bỏ code | Trả kết quả hoặc dùng Blackhole đúng cách |
| So sánh hai cấu trúc với workload khác nhau | Không biết khác biệt đến từ đâu | Giữ input, size, semantics và cấu hình giống nhau |
| Chỉ nhìn B/op | Có thể bỏ qua latency, throughput và live set | Đánh giá nhiều chỉ số cùng lúc |
| Tăng heap để che allocation churn | Có thể trì hoãn GC mà không giảm công việc tạo object | Tìm call path và lifetime của object |
| Pool mọi object nhỏ | Tăng retained heap và contention | Chỉ pool khi phép đo chứng minh có lợi |
| Bật profiler nặng trong giờ cao điểm mà không kiểm soát | Tăng overhead hoặc tạo recording quá lớn | Chọn cấu hình và khoảng ghi phù hợp |

## 14. Checklist cho một báo cáo allocation

Một báo cáo đủ để người khác lặp lại nên có:

- Workload: loại request, input size, concurrency, tỷ lệ hit/miss và thời gian đo.
- Môi trường: JDK, OS, CPU, collector và flags.
- Công cụ: JFR/JMC, JMH profiler, ThreadMXBean, JOL hoặc heap dump.
- Baseline: allocation rate, B/op, object classes/call paths, throughput, latency và GC.
- Thay đổi: đúng một giả thuyết và một thay đổi chính.
- Kết quả: số đo trước/sau, sai số hoặc độ biến thiên, workload tương đương.
- Trade-off: live set, retained size, CPU, latency, complexity và tính đúng đắn.
- Kết luận: có nên giữ thay đổi trong production hay cần đo thêm.

## 15. Tự kiểm tra sau bài học

1. Phân biệt allocation rate, B/op, heap occupancy, live set và retained size.
2. Vì sao số lần `new` trong source không nhất thiết bằng số object thực sự được cấp phát sau JIT?
3. TLAB giúp allocation object nhỏ nhanh như thế nào?
4. JFR `ObjectAllocationSample` khác một bộ đếm chính xác từng object ra sao?
5. Khi nào dùng JMH `-prof gc` và đọc chỉ số `gc.alloc.rate.norm` như thế nào?
6. ThreadMXBean allocation counter đo phạm vi nào và bỏ sót loại allocation nào?
7. Vì sao heap dump không phù hợp để tìm object đã được cấp phát rồi thu hồi?
8. JOL `ClassLayout` và `GraphLayout` trả lời những câu hỏi nào? Vì sao GraphLayout footprint không phải retained size?
9. So sánh `ArrayList` và `LinkedList` cần giữ những yếu tố workload nào giống nhau?
10. Vì sao object pooling có thể làm live set và contention tăng dù giảm số lần tạo object mới?

## Ghi nhớ

Hãy đo lượng cấp phát trên workload đại diện trước khi thay đổi cấu trúc dữ liệu. Allocation rate và B/op cho biết tốc độ tạo bộ nhớ mới; heap occupancy, live set và retained size cho biết dữ liệu đang được giữ lại. Dùng JFR để tìm class và call path tạo object trong ứng dụng, JMH với `-prof gc` để so sánh bytes/op, ThreadMXBean để đo một thread, JOL để hiểu layout và heap dump để phân tích object còn sống. Sampling không phải số đếm tuyệt đối, heap dump không lưu object đã chết, và số `new` trong source có thể khác allocation thực tế sau JIT. Chỉ giữ một tối ưu khi phép đo trước/sau trên cùng workload cho thấy lợi ích rõ ràng mà không làm xấu latency, throughput, live set hoặc độ phức tạp của hệ thống.
