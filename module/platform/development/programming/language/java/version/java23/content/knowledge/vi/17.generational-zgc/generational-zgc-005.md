# Load barrier, store barrier và chi phí lên ứng dụng

Generational ZGC thực hiện phần lớn công việc đánh dấu và di chuyển object đồng thời với các thread ứng dụng. Để việc thu gom đồng thời vẫn an toàn, JVM phải xử lý các tham chiếu object khi ứng dụng đọc hoặc ghi chúng. Hai cơ chế liên quan trực tiếp là **load barrier** trên đường đọc tham chiếu và **store barrier** trên đường ghi tham chiếu.

Ở góc nhìn người viết ứng dụng, barrier là mã hỗ trợ do JVM/JIT chèn vào các điểm truy cập tham chiếu cần thiết. Không gọi barrier trực tiếp trong Java source, không xem chúng là API Java SE và không giả định một chuỗi instruction cụ thể là hợp đồng ổn định. Chi phí thực tế phụ thuộc JDK build, kiến trúc CPU, trạng thái GC, cách ứng dụng sử dụng object và workload.

## 1. Trạng thái Generational ZGC trong JDK 27

ZGC là garbage collector đã được đưa vào trạng thái product từ Java 15. Generational ZGC được giới thiệu trong Java 21 qua JEP 439 dưới dạng chế độ có thể bật riêng. Java 23 chuyển chế độ phân thế hệ thành mặc định theo JEP 474. Từ Java 24, JEP 490 loại bỏ chế độ ZGC không phân thế hệ. Do đó, **JDK 27 chỉ còn Generational ZGC**; đây không phải preview hoặc incubator feature. Khi cần chọn ZGC, dùng `-XX:+UseZGC`.

```bash
java -XX:+UseZGC -Xmx8g -jar application.jar
```

Không dùng các cờ lịch sử `-XX:+ZGenerational` hoặc `-XX:-ZGenerational` để lựa chọn chế độ trên JDK 27. Chế độ không phân thế hệ đã bị loại bỏ từ JDK 24; các ví dụ so sánh hai chế độ trên JDK 21–23 không còn là cấu hình có thể tái hiện trên JDK hiện hành.

Generational ZGC chia heap thành thế hệ trẻ (young) và thế hệ cũ (old). Young được thu gom thường xuyên hơn vì phần lớn object trong nhiều ứng dụng có vòng đời ngắn. Old được xử lý ít thường xuyên hơn. Cách chia này giảm lượng object sống lâu phải xem xét trong mỗi đợt thu gom young, nhưng collector cần theo dõi các tham chiếu đi từ old sang young. Store barrier là một phần của cơ chế bảo đảm điều đó.

ZGC hướng tới workload nhạy với độ trễ và có thể phải đánh đổi một phần throughput để giữ các khoảng dừng GC ngắn. Đây là đặc tính tổng thể của collector, không phải kết luận rằng riêng load barrier hoặc store barrier luôn làm ứng dụng chậm đi một tỷ lệ cố định.

## 2. Barrier là gì trong ngữ cảnh GC?

Trong bài này, từ *barrier* chỉ đoạn mã hỗ trợ garbage collector tại điểm ứng dụng đọc hoặc ghi tham chiếu object. Đây là khái niệm của implementation GC. Không nhầm với memory fence hoặc memory barrier dùng để quy định thứ tự truy cập bộ nhớ trong lập trình đồng thời; hai khái niệm có thể cùng xuất hiện trong implementation nhưng giải quyết vấn đề khác nhau.

| Cơ chế | Vị trí khái niệm | Mục tiêu chính |
| --- | --- | --- |
| Load barrier | Khi đọc một tham chiếu object từ heap | Bảo đảm tham chiếu mà ứng dụng nhận được phù hợp với trạng thái đánh dấu/di chuyển hiện tại của ZGC |
| Store barrier | Khi ghi một tham chiếu object vào heap | Ghi nhận thông tin cần thiết về cạnh tham chiếu giữa các thế hệ để thu gom young an toàn |

Barrier được thiết kế để đường chạy phổ biến có chi phí thấp. Khi trạng thái tham chiếu cần xử lý thêm, JVM có thể đi qua một đường xử lý chậm hơn. Tên gọi fast path/slow path mô tả cách tư duy về chi phí; số bước, điều kiện kiểm tra và cách lưu metadata là chi tiết implementation có thể thay đổi.

## 3. Load barrier: chi phí trên đường đọc tham chiếu

ZGC có thể di chuyển object trong khi thread ứng dụng vẫn chạy. Nếu một field hoặc phần tử mảng đang giữ tham chiếu cũ tới object đã được di chuyển, ứng dụng vẫn phải nhận được tham chiếu hợp lệ tới object đó. Load barrier giúp xử lý tình huống này khi tham chiếu được đọc từ heap.

Ví dụ Java:

```java
final class Node {
    Node next;
    long value;
}

long traverse(Node start) {
    long sum = 0;
    for (Node current = start; current != null; current = current.next) {
        sum += current.value;
    }
    return sum;
}
```

Trong vòng lặp, biểu thức `current.next` đọc một tham chiếu object từ heap. Với ZGC, đường đọc tham chiếu đó là một vị trí mà load barrier có thể tham gia. Đọc field nguyên thủy `current.value` không tạo ra một tham chiếu object mới, nên không cần load barrier cho chính giá trị `long` đó.

Ở đường chạy thường gặp, trạng thái tham chiếu đã phù hợp và barrier có thể đi qua nhanh. Nếu tham chiếu cần được kiểm tra hoặc sửa lại sau một thay đổi trạng thái của GC, JVM có thể thực hiện thêm công việc trước khi trả tham chiếu cho ứng dụng. Việc xử lý tham chiếu giúp những lần đọc sau có cơ hội đi theo đường nhanh.

### Ảnh hưởng có thể quan sát

- Mã đọc nhiều object reference, duyệt đồ thị object sâu hoặc truy cập cấu trúc pointer-heavy có thể chịu thêm công việc trên đường đọc.
- Mã chủ yếu xử lý mảng primitive như `int[]`, `long[]` hoặc `double[]` có ít thao tác đọc reference bên trong vòng lặp hơn; tuy vậy vẫn có các lần đọc reference để lấy chính mảng hoặc object chứa mảng.
- Chi phí đường đọc có thể thay đổi theo giai đoạn GC. Một benchmark chỉ chạy khi heap ổn định có thể không đại diện thời điểm collector đang đánh dấu hoặc di chuyển object.
- Không thể suy ra thời gian của một lần đọc field chỉ bằng cách đếm số lần xuất hiện của cú pháp dấu chấm trong source. JIT có thể inline, loại bỏ hoặc biến đổi thao tác; chỉ một phần truy cập trở thành heap reference load thực sự.

## 4. Store barrier: theo dõi tham chiếu từ old sang young

Young collection cần tìm các object trẻ còn sống. Một object trẻ có thể vẫn được giữ sống bởi object thuộc thế hệ cũ. Nếu collector chỉ quét young mà không biết những vị trí trong old đang trỏ vào young, nó có thể bỏ sót một object vẫn còn reachable.

Ví dụ:

```java
final class CacheEntry {
    Payload current;
}

final class Payload {
    byte[] data = new byte[1024];
}

// Giả sử cacheEntry đã tồn tại đủ lâu và được đặt ở old generation.
cacheEntry.current = new Payload();
```

Nếu `cacheEntry` ở old và `new Payload()` còn ở young, phép gán tạo ra một cạnh old-to-young. Store barrier giúp ZGC ghi nhận tham chiếu liên thế hệ này để young collection có thể tìm được object trẻ còn sống mà không phải quét toàn bộ old generation ở mỗi đợt thu gom young.

Store barrier áp dụng cho việc ghi tham chiếu object; phép ghi primitive như `counter = 42` không tạo cạnh tham chiếu giữa hai object. Các phép ghi tham chiếu khác nhau cũng không nhất thiết có cùng chi phí: collector có thể xác định trường hợp không cần ghi nhận thêm và đi theo đường nhanh. Việc chính xác khi nào barrier phải thực hiện bookkeeping là chi tiết của implementation.

### Vì sao chi phí store barrier đáng quan tâm?

Ứng dụng có nhiều cấu trúc mutable như cache, graph, object pool, danh sách liên kết hoặc bảng chỉ mục có thể cập nhật reference thường xuyên. Các lần ghi tham chiếu này nằm trên đường thực thi ứng dụng, nên việc duy trì thông tin liên thế hệ có thể làm tăng số instruction, thao tác metadata hoặc công việc ghi nhận cần xử lý sau đó.

Đổi lại, collector có thể dùng thông tin đã ghi nhận để tìm các cạnh old-to-young khi thu gom young. Đây là tradeoff giữa chi phí nhỏ hơn trên một số thao tác ghi của ứng dụng và giảm công việc phải làm trong các đợt thu gom young. Lợi ích ròng phụ thuộc tần suất cập nhật reference, phân bố tuổi object, tốc độ cấp phát và thời gian CPU dành cho GC.

## 5. Load barrier và store barrier phối hợp ra sao?

Hai barrier xử lý hai hướng truy cập khác nhau trong cùng một object graph:

```mermaid
flowchart TD
    A[Java code đọc hoặc ghi object reference] --> B{Loại thao tác?}
    B -->|Đọc reference từ heap| C[Load barrier]
    C --> D[Kiểm tra trạng thái tham chiếu]
    D --> E[Trả reference hợp lệ cho ứng dụng]
    B -->|Ghi reference vào heap| F[Store barrier]
    F --> G[Theo dõi thông tin cần thiết về cạnh liên thế hệ]
    G --> H[Young collection có thể tìm reference từ old sang young]
```

Load barrier hỗ trợ tính đúng đắn khi tham chiếu được đọc trong lúc collector đánh dấu và di chuyển object đồng thời. Store barrier hỗ trợ việc thu gom riêng thế hệ trẻ bằng cách theo dõi các tham chiếu từ thế hệ cũ sang thế hệ trẻ. Chúng bổ sung cho nhau; không thể bỏ store barrier chỉ vì đã có load barrier, hoặc ngược lại.

Các khái niệm như colored pointers, forwarding information, remembered set và các đường fast/slow path giúp giải thích cách một collector concurrent đạt mục tiêu này. Tuy nhiên, không nên coi số bit màu, bố trí bit, cách mã hóa pointer, cấu trúc bitmap, buffer hay chuỗi assembly của một bản HotSpot là cam kết API. Những chi tiết đó có thể được thay đổi trong các bản JDK sau mà không làm thay đổi hợp đồng Java của ứng dụng.

## 6. Tradeoff lên ứng dụng: throughput, latency và CPU

Barrier được thực thi xen vào đường đọc/ghi của ứng dụng, vì vậy tác động thường thể hiện ở throughput hoặc CPU time hơn là một khoảng dừng GC riêng biệt. Cần tách ba khái niệm khi đọc số liệu:

| Chỉ số | Có thể phản ánh điều gì? | Không chứng minh được điều gì? |
| --- | --- | --- |
| Throughput ứng dụng | Tổng chi phí thực thi, bao gồm công việc ứng dụng, barrier và GC | Không tách riêng được bao nhiêu phần trăm là load barrier hay store barrier |
| CPU time của process/GC | Mức CPU mà ứng dụng và collector tiêu thụ | Không phải phép đo trực tiếp số instruction của barrier |
| Pause time và tail latency | Thời gian các điểm đồng bộ GC và ảnh hưởng lên request | Pause ngắn không đồng nghĩa mọi thao tác đọc/ghi không có overhead |
| Allocation rate và heap occupancy | Áp lực cấp phát, live set và khả năng đáp ứng của heap | Không xác định trực tiếp chi phí từng lần load/store barrier |

Một số kiểu workload có thể nhạy với từng đường:

- **Read-heavy, pointer-heavy:** duyệt object graph, đọc nhiều field tham chiếu, tra cứu cấu trúc liên kết. Load barrier có nhiều cơ hội xuất hiện trên đường nóng.
- **Write-heavy reference mutation:** cập nhật liên tục field tham chiếu hoặc phần tử mảng object, đặc biệt khi object chứa tham chiếu đã sống lâu và trỏ tới object mới. Store barrier có thể đóng góp nhiều hơn.
- **Primitive-heavy:** tính toán trên mảng số hoặc dữ liệu primitive. Số lần truy cập object reference bên trong kernel thường thấp hơn, nên đây là nhóm đối chứng hữu ích.
- **Allocation-heavy:** tạo nhiều object ngắn hạn. Lợi ích của phân thế hệ có thể đáng kể do young collection tập trung vào vùng chứa nhiều object mới; chi phí barrier vẫn cần được xem cùng chi phí cấp phát và GC.

Không có quy tắc rằng workload ghi nhiều luôn chậm với ZGC hoặc workload đọc nhiều luôn bị phạt đáng kể. Đường nhanh được tối ưu và tổng chi phí còn phụ thuộc JIT, CPU, locality, cache, heap headroom, allocation rate và GC cycle.

## 7. Cách đo overhead một cách có ý nghĩa

Không có cờ Java công khai để tắt riêng load barrier hoặc store barrier trong Generational ZGC. Vì vậy, không thể đo trực tiếp bằng cách bật/tắt một barrier trên cùng collector. Có thể đánh giá tác động bằng các phép đo có kiểm soát và workload đại diện.

### Bước 1: Xác định hành vi ứng dụng cần đo

Trước khi chạy benchmark, dùng profiler hoặc tracing của ứng dụng để tìm các đoạn nóng:

- Đường đọc nhiều reference như duyệt cây, graph, cache entry hoặc object relationship.
- Đường ghi nhiều reference như thay thế node, cập nhật cache hoặc liên kết object.
- Đường tính toán primitive có ít truy cập object reference để làm nhóm đối chứng.
- Phân bố tuổi object: object nào sống lâu, object nào được tạo và bỏ đi nhanh, cấu trúc nào thường giữ object trẻ qua nhiều chu kỳ.

Không tạo microbenchmark chỉ có một phép đọc/ghi vài nanosecond rồi diễn giải toàn bộ thời gian đo là chi phí barrier. Chi phí gọi benchmark, timer, JIT, cache miss và allocation có thể lớn hơn phần cần quan sát.

### Bước 2: So sánh collector trên cùng JDK và phần cứng

JDK 27 chỉ còn Generational ZGC. Có thể so sánh tổng thể ZGC với G1 trên cùng bản JDK, cùng phần cứng và cùng workload:

```bash
# Generational ZGC trên JDK 27
java -XX:+UseZGC -Xms8g -Xmx8g \
     -Xlog:gc*,safepoint:file=zgc.log:time,uptime,level,tags \
     -XX:StartFlightRecording=filename=zgc.jfr,settings=default,dumponexit=true \
     -jar application.jar
```

```bash
# G1 trên cùng JDK và cùng cấu hình heap
java -XX:+UseG1GC -Xms8g -Xmx8g \
     -Xlog:gc*,safepoint:file=g1.log:time,uptime,level,tags \
     -XX:StartFlightRecording=filename=g1.jfr,settings=default,dumponexit=true \
     -jar application.jar
```

Đây là phép so sánh **tổng chi phí của hai collector**, không phải phép đo riêng barrier. G1 có cơ chế barrier và remembered set riêng; khác biệt kết quả còn đến từ thuật toán thu gom, cách cấp phát, relocation, số worker và chính sách điều phối GC.

Giữ nguyên JDK vendor/build, CPU, số core, CPU quota, hệ điều hành, heap, cấu hình ứng dụng, dữ liệu đầu vào, lưu lượng và thời gian chạy. Chạy warmup trước khi lấy số liệu, lặp lại nhiều lần và đổi thứ tự thử nghiệm để giảm ảnh hưởng tải nền hoặc thay đổi nhiệt độ CPU. Đừng so sánh Generational ZGC với non-generational ZGC trên JDK 27: chế độ cũ đã bị loại bỏ từ JDK 24.

Vì ZGC thu gom đồng thời với ứng dụng, heap cần đủ chỗ cho live set và allocation phát sinh trong lúc GC đang chạy. Hướng dẫn JDK 27 xem `-Xmx` là tùy chọn heap quan trọng nhất; nếu heap quá sát live set, allocation stall có thể làm sai lệch phép so sánh. Chọn kích thước theo dữ liệu đo của ứng dụng, không sao chép máy móc `8g` từ lệnh minh họa.

### Bước 3: Tạo workload đọc/ghi tham chiếu có kiểm soát

Có thể dùng JMH để xây các benchmark riêng cho các mẫu truy cập. Ví dụ source code tối thiểu mô tả hai thao tác cần khảo sát:

```java
final class Node {
    Node next;
    long value;
}

static long readPath(Node root, int steps) {
    long sum = 0;
    Node current = root;
    for (int i = 0; i < steps && current != null; i++) {
        sum += current.value;
        current = current.next; // Đọc một object reference từ heap
    }
    return sum;
}

static void replaceReference(Node longLivedOwner, Node newTarget) {
    longLivedOwner.next = newTarget; // Ghi một object reference vào heap
}
```

Đặt các thao tác này trong JMH state, chuẩn bị graph trong setup, dùng warmup/measurement/fork, trả về kết quả hoặc dùng `Blackhole` để tránh dead-code elimination. Tách riêng benchmark đọc, benchmark ghi và benchmark primitive. Dùng nhiều kích thước graph và nhiều tỷ lệ cập nhật để gần với ứng dụng thật.

Khi khảo sát store barrier old-to-young, cần hiểu rằng việc một object đã được đặt vào old generation do GC quyết định; source code không thể bảo đảm tuổi object chỉ bằng cách tạo nó trước một khoảng thời gian cố định. Dùng graph sống lâu và chạy warmup đủ dài để tạo điều kiện cho object được promote, nhưng không tuyên bố mọi lần ghi trong benchmark đều chắc chắn là old-to-young. Kiểm tra kết quả qua log/profiling và thiết kế benchmark như một phép đo workload, không phải phép cô lập barrier tuyệt đối.

Một skeleton JMH giúp tách ba mẫu truy cập để chạy dưới cùng collector:

```java
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
public class ReferenceBarrierWorkload {
    static final class Node {
        Node next;
        long value;
    }

    @Param({"256", "4096"})
    int size;

    Node[] roots;
    long[] primitiveValues;
    int cursor;

    @Setup(Level.Trial)
    public void setup() {
        roots = new Node[size];
        primitiveValues = new long[size * 8];

        for (int i = 0; i < size; i++) {
            Node root = new Node();
            Node current = root;
            for (int depth = 0; depth < 7; depth++) {
                current.value = i + depth;
                current.next = new Node();
                current = current.next;
            }
            current.value = i + 7;
            roots[i] = root;
        }

        for (int i = 0; i < primitiveValues.length; i++) {
            primitiveValues[i] = i;
        }
    }

    @Benchmark
    public long readReferenceGraph() {
        long sum = 0;
        for (Node root : roots) {
            Node current = root;
            while (current != null) {
                sum += current.value;
                current = current.next;
            }
        }
        return sum;
    }

    @Benchmark
    public long replaceReference() {
        Node owner = roots[cursor++ % roots.length];
        Node child = new Node();
        child.value = cursor;
        owner.next = child;
        return child.value;
    }

    @Benchmark
    public long readPrimitiveArray() {
        long sum = 0;
        for (long value : primitiveValues) {
            sum += value;
        }
        return sum;
    }
}
```

`readReferenceGraph` tạo nhiều lần đọc object reference; `replaceReference` đo một thao tác cấp phát rồi ghi reference vào một object được giữ bởi mảng roots; `readPrimitiveArray` là mẫu đối chứng đọc dữ liệu primitive. Ba benchmark không có cùng lượng công việc, vì vậy không lấy tỷ lệ score của chúng làm con số overhead barrier. Dùng chúng để quan sát profile, độ nhạy theo collector và xu hướng khi thay đổi kích thước graph/tỷ lệ cập nhật. `replaceReference` còn bao gồm chi phí cấp phát object mới; nếu cần nghiên cứu sâu hơn, hãy thiết kế thêm biến thể tái sử dụng target và ghi rõ tuổi object không được Java API điều khiển trực tiếp.

Benchmark micro chỉ cho biết một mẫu truy cập trong điều kiện thử nghiệm. Sau đó phải chạy load test hoặc benchmark cấp ứng dụng để xác nhận ảnh hưởng lên request latency, throughput và CPU dưới tải thực tế.

### Bước 4: Thu thập log GC và JFR

Unified Logging của JDK 27 có thể ghi các sự kiện GC và safepoint:

```bash
java -XX:+UseZGC \
     -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
     -jar application.jar
```

Đọc log để theo dõi loại chu kỳ young/old, tần suất và thời lượng các pha, heap trước/sau GC, CPU time GC và dấu hiệu allocation stall. Không dựa vào một dòng log đơn lẻ để kết luận chi phí barrier; log GC mô tả hoạt động collector, không cung cấp bộ đếm thời gian load barrier/store barrier của từng dòng Java.

JFR có thể giúp quan sát CPU usage, allocation, GC và hành vi ứng dụng trong cùng khoảng thời gian:

```bash
java -XX:+UseZGC \
     -XX:StartFlightRecording=filename=profile.jfr,settings=profile,dumponexit=true \
     -jar application.jar
```

`settings=default` phù hợp ghi liên tục với mức dữ liệu thấp hơn; `settings=profile` thu thập nhiều dữ liệu hơn để điều tra có mục tiêu và có thể tạo overhead cao hơn. Phân tích bằng JDK Mission Control hoặc công cụ JFR phù hợp. CPU sampling có thể chỉ ra method/đường nóng, nhưng không phải lúc nào cũng tách được số instruction barrier khỏi mã ứng dụng xung quanh.

### Bước 5: Đọc đúng các chỉ số

Ghi lại ít nhất:

- Throughput (request/s hoặc operation/s) và latency p50, p95, p99, max.
- CPU process, CPU time dành cho GC nếu có thể suy ra từ log/profiling, và mức sử dụng CPU theo từng core.
- Allocation rate, live set, heap occupancy, heap headroom và số lần/loại chu kỳ young, old.
- Thời lượng pause, thời lượng các pha concurrent và dấu hiệu ứng dụng phải chờ cấp phát.
- Số thread, số request đồng thời, kích thước dữ liệu và tỷ lệ thao tác đọc/ghi reference.

Nếu ZGC có pause rất ngắn nhưng throughput giảm, hãy kiểm tra CPU time và profile các đường truy cập reference. Nếu throughput tốt nhưng p99 xấu, kiểm tra allocation stall, CPU quota, tải nền, heap headroom và thời điểm GC. Không gán mọi biến động cho barrier khi chưa loại trừ các nguyên nhân khác.

## 8. Các yếu tố làm sai lệch phép đo

| Sai lệch | Vì sao nguy hiểm | Cách xử lý |
| --- | --- | --- |
| So JDK 21/23 với JDK 27 | Khác phiên bản JIT, GC và chế độ ZGC; JDK 27 không còn non-generational mode | So sánh collector trên cùng JDK 27 trước |
| So heap hoặc live set khác nhau | Thay đổi tần suất GC và headroom | Cố định `-Xms`, `-Xmx`, dữ liệu và live set |
| Chỉ đo một vòng lặp nhỏ | Timer/JIT/cache có thể lấn át công việc cần đo | Dùng JMH và workload đủ dài, rồi xác nhận bằng load test |
| Không warmup | Đo mã chưa được JIT tối ưu | Có warmup và nhiều fork/iteration |
| Object chưa được promote | Benchmark ghi reference có thể không tạo cạnh old-to-young | Tạo workload object sống lâu, quan sát nhiều chu kỳ và ghi rõ giới hạn |
| Đếm mọi field access là barrier | Primitive field và local variable không tương đương heap reference load/store | Phân loại đúng thao tác reference |
| Chỉ xem pause time | Bỏ qua CPU overhead trên mutator và concurrent GC | Xem cả throughput, CPU, latency và GC logs |
| Bật profile nặng trong lần báo cáo chính | Profiler có thể làm thay đổi overhead | Dùng profile để điều tra, sau đó chạy lại với cấu hình đo chuẩn |

Không tắt hoặc chỉnh các cờ diagnostic/internal để cố loại bỏ barrier trong benchmark. Chúng không phải giao diện tuning được bảo đảm, có thể thay đổi giữa các bản build và có thể làm collector không còn đúng hoặc không còn đại diện cho production.

## 9. Hướng giảm tác động ở cấp ứng dụng

Ứng dụng không thể và không nên tự quản lý load/store barrier. Có thể cải thiện workload để giảm áp lực truy cập heap và giúp collector hoạt động hiệu quả hơn:

- Tránh tạo object tạm không cần thiết trong vòng lặp nóng; giảm allocation rate nếu không làm giảm tính rõ ràng hoặc correctness.
- Dùng cấu trúc dữ liệu phù hợp với mẫu truy cập. Nếu phép tính chỉ cần dữ liệu primitive, cân nhắc layout ít pointer hơn khi điều đó cải thiện locality và vẫn đáp ứng yêu cầu thiết kế.
- Hạn chế cập nhật object graph mutable quá mức; gom các thay đổi nhỏ thành thao tác hợp lý khi phù hợp với ngữ nghĩa ứng dụng.
- Tránh giữ object sống lâu không cần thiết trong cache, listener, map hoặc collection; live set lớn làm tăng công việc GC độc lập với barrier.
- Đo trước và sau mỗi thay đổi trên workload đại diện; không tối ưu dựa trên giả định rằng mọi reference store đều đắt như nhau.

Không chuyển toàn bộ object graph sang mảng primitive chỉ để né barrier nếu điều đó làm code phức tạp, tăng lỗi hoặc không cải thiện kết quả đo. Mục tiêu là tối ưu hành vi ứng dụng tổng thể, không phải giảm số lần gọi một cơ chế nội bộ bằng mọi giá.

## 10. Những điều không nên kết luận

- Không kết luận load barrier là một lần truy cập bộ nhớ phụ cho mọi field access. Nó liên quan đến việc đọc object reference từ heap; đường chạy nhanh và tối ưu của JIT rất quan trọng.
- Không kết luận store barrier thực hiện cùng một lượng công việc cho mọi phép gán. Cạnh tham chiếu liên thế hệ và trạng thái GC quyết định công việc cần thiết.
- Không coi barrier là một lời gọi Java method hoặc một API có thể gọi thủ công.
- Không đồng nhất GC barrier với `volatile`, `synchronized`, CPU memory fence hoặc cơ chế đồng bộ Java Memory Model.
- Không coi pause time ngắn là bằng chứng overhead ứng dụng bằng không.
- Không coi số liệu G1-vs-ZGC là phép đo trực tiếp load barrier/store barrier; đó là so sánh hai collector với nhiều khác biệt implementation.
- Không dùng non-generational ZGC làm cấu hình production hoặc baseline trên JDK 27; chế độ đó đã bị loại bỏ từ JDK 24.

## Tài liệu tham khảo

- [JEP 439: Generational ZGC](https://openjdk.org/jeps/439): thiết kế phân thế hệ, mục tiêu giảm công việc GC và các thay đổi cần thiết cho tham chiếu liên thế hệ.
- [JEP 377: ZGC: A Scalable Low-Latency Garbage Collector](https://openjdk.org/jeps/377): đưa ZGC thành product feature trong Java 15.
- [JEP 474: ZGC: Generational Mode by Default](https://openjdk.org/jeps/474): Generational ZGC trở thành chế độ mặc định từ JDK 23.
- [JEP 490: ZGC: Remove the Non-Generational Mode](https://openjdk.org/jeps/490): loại bỏ chế độ không phân thế hệ từ JDK 24.
- [The Z Garbage Collector — Java SE 27 GC Tuning Guide](https://docs.oracle.com/en/java/javase/27/gctuning/z-garbage-collector.html): hành vi và các tùy chọn vận hành ZGC hiện hành, gồm heap sizing và uncommit.
- [The java Command — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): tùy chọn `-XX:+UseZGC`, unified logging và cấu hình JVM.
- [Diagnostic Tools — Java SE 27 Troubleshooting Guide](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): cách tạo và phân tích JFR recording.
- [Flight Recorder Configurations — Java SE 27](https://docs.oracle.com/en/java/javase/27/jfapi/flight-recorder-configurations.html): cấu hình `default.jfc` và `profile.jfc`, mức dữ liệu và overhead.
- [Deep-dive into ZGC's Architecture — dev.java](https://dev.java/learn/jvm/tool/garbage-collection/zgc-deepdive/): giải thích khái niệm colored pointers, load barrier và concurrent relocation trong kiến trúc ZGC; các chi tiết minh họa ở đây thuộc phiên bản cũ và không phải đặc tả layout của JDK 27.
