# Đánh giá tối ưu cấp phát trước khi áp dụng object pooling

Object pooling là kỹ thuật giữ lại một nhóm đối tượng đã tạo để tái sử dụng thay vì liên tục tạo mới. Kỹ thuật này có thể giảm allocation trong một số workload, nhưng không phải cách mặc định để tối ưu Java. JVM hiện đại có thể cấp phát nhiều đối tượng nhỏ rất nhanh; garbage collector cũng được tối ưu cho các đối tượng có vòng đời ngắn. Một pool tự xây dựng đôi khi làm ứng dụng chậm hơn vì thêm thao tác đồng bộ, giữ object lâu trong heap, tăng độ phức tạp vòng đời và cản trở một số tối ưu của JIT.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, quyết định tối ưu allocation cần dựa trên CPU, heap, GC, thread và thời gian giữ tài nguyên. Trước khi tạo pool, hãy xác định allocation có thực sự là nút thắt, thử các cách giảm cấp phát đơn giản hơn, rồi benchmark trong điều kiện gần production. Chỉ giữ pool khi lợi ích đo được lớn hơn chi phí và rủi ro quản lý vòng đời.

## 1. Object pooling giải quyết vấn đề gì?

Khi code tạo một object mới, JVM cần cấp phát vùng nhớ cho object đó và khởi tạo trạng thái ban đầu. Khi object không còn reachable, GC có thể thu hồi vùng nhớ trong một chu kỳ phù hợp.

Object pooling thay đổi quy trình này:

1. Tạo trước một số object hoặc tạo dần khi cần.
2. Đưa object đã sẵn sàng vào vùng chứa pool.
3. Thành phần cần dùng lấy một object khỏi pool.
4. Sử dụng object trong thời gian mượn.
5. Reset trạng thái và trả object về pool để tái sử dụng.

Mục tiêu thường là giảm một hoặc nhiều chi phí:

- Allocation rate và lượng object tạm được tạo.
- Công việc GC do các object ngắn hạn.
- Chi phí khởi tạo object thực sự đắt.
- Chi phí tạo hoặc cấp phát tài nguyên có giới hạn ở hệ điều hành hay thư viện native.

Tuy nhiên, cần phân biệt hai loại pool:

- **Object pool:** tái sử dụng các object Java như buffer, builder hoặc cấu trúc dữ liệu có thể reset.
- **Resource pool:** quản lý tài nguyên khan hiếm hoặc đắt để tạo như database connection, socket, thread hoặc direct buffer.

Connection pool thường có lý do rõ ràng vì tạo kết nối mới tốn handshake, xác thực và tài nguyên ở cả hai đầu. Lý do đó không tự động áp dụng cho một object Java nhỏ như DTO hoặc wrapper.

## 2. Vì sao allocation object nhỏ thường đã rẻ?

Trong HotSpot JVM, nhiều object được cấp phát trên heap bằng cơ chế đơn giản như bump-pointer allocation trong vùng cấp phát của thread (TLAB). Khi TLAB còn chỗ, cấp phát thường chỉ cần di chuyển con trỏ và khởi tạo object. Đây là đường đi rất ngắn so với việc tìm kiếm và đồng bộ một pool dùng chung.

Object ngắn hạn cũng phù hợp với generational GC. Nhiều object được tạo rồi trở thành garbage sớm, nên collector có thể thu hồi chúng hiệu quả ở vùng young generation. Việc giảm allocation có thể hữu ích, nhưng phải so với chi phí GC thực tế chứ không suy ra từ số lượng object được tạo.

Ngoài ra, JIT có thể tối ưu một số object không thoát khỏi phạm vi sử dụng:

- **Escape analysis:** phân tích xem object có thể được truy cập từ bên ngoài phạm vi tạo ra nó hay không.
- **Scalar replacement:** trong trường hợp phù hợp, JIT có thể thay object bằng các giá trị riêng lẻ trong quá trình tối ưu, tránh allocation object thực tế.
- **Inlining và constant folding:** có thể loại bỏ một phần abstraction hoặc phép tính không cần thiết.

Các tối ưu này phụ thuộc code, phiên bản JVM và ngữ cảnh chạy; không phải mọi object đều được loại bỏ. Tuy vậy, nếu đưa object vào pool hoặc lưu nó qua nhiều scope, object có thể bị xem là escape và mất cơ hội được tối ưu như một giá trị cục bộ.

Vì vậy, đếm số lần gọi `new` không đủ để kết luận allocation là vấn đề. Hãy đo byte được cấp phát, allocation rate, GC CPU/pause và latency trên workload thực.

## 3. Phân biệt allocation pressure với memory retention

Allocation pressure và memory retention là hai vấn đề khác nhau:

- **Allocation pressure:** ứng dụng tạo object nhanh, khiến GC phải làm việc thường xuyên. Object có thể sống rất ngắn và được thu hồi hiệu quả.
- **Memory retention:** object còn reachable lâu hơn cần thiết, khiến live set và retained heap tăng.

Một object pool giảm số lần tạo object mới nhưng giữ các object đã tạo trong heap. Nếu pool quá lớn hoặc giữ object có buffer lớn, live set có thể tăng dù allocation rate giảm.

Ví dụ, một request tạo nhiều mảng tạm 64 KiB rồi bỏ tham chiếu sau khi xử lý. Nếu GC xử lý tốt, live set có thể ổn định. Đưa tất cả mảng đó vào pool không giới hạn có thể giữ lại hàng trăm MiB sau khi đợt tải kết thúc.

Hãy xem đồng thời:

| Tín hiệu | Allocation pressure | Retention tăng |
|---|---|---|
| Allocation rate | Thường cao | Có thể thấp hoặc vừa |
| Heap used giữa GC | Có thể tăng nhanh | Có thể tăng |
| Post-GC occupancy/live set | Thường ổn định nếu object ngắn hạn | Có xu hướng tăng |
| GC | Có thể chạy thường xuyên do allocation | Có thể khó thu hồi vì object vẫn reachable |
| Hướng xử lý | Giảm allocation không cần thiết, giảm object trung gian | Tìm tham chiếu giữ object, giới hạn cache/pool/queue |

Nếu pool làm giảm allocation nhưng tăng post-GC occupancy quá nhiều, lợi ích có thể không đáng giá. Bộ nhớ giữ lại cũng làm giảm headroom cho các request mới và tăng nguy cơ OOM.

## 4. Đo trước khi tối ưu

Bắt đầu bằng cách xác định code path và loại object đóng góp lớn nhất vào allocation. Các công cụ hữu ích gồm:

- **Java Flight Recorder (JFR):** xem allocation theo lớp, stack trace, thread và thời gian; đồng thời xem GC và CPU.
- **Java Mission Control:** phân tích file ghi JFR và xác định nơi tạo object nhiều.
- **Async-profiler:** có thể thu allocation profile và CPU profile với overhead phù hợp cho môi trường kiểm thử hoặc quan sát đã đánh giá.
- **GC log:** xem tần suất GC, thời gian pause, occupancy và chi phí collector.
- **Heap dump:** phân tích retained object và đường tham chiếu khi nghi ngờ retention hoặc leak.
- **JMH:** so sánh các cách triển khai ở mức microbenchmark.

Một quy trình đo cơ bản:

1. Chọn endpoint hoặc tác vụ có dấu hiệu tốn CPU/GC.
2. Ghi baseline dưới tải đại diện.
3. Xác định lớp object và call path tạo nhiều allocation.
4. Đo allocation bytes/op hoặc bytes/second, GC time, throughput và latency.
5. Thay đổi một yếu tố mỗi lần.
6. Chạy lại cùng dữ liệu, cấu hình JVM và mức tải.
7. So sánh cả hiệu năng lẫn memory footprint sau khi tải giảm.

Đừng chỉ nhìn tổng số object. Một object nhỏ được tạo hàng triệu lần có thể không đáng tối ưu nếu JIT/GC xử lý hiệu quả; một buffer lớn được giữ lâu có thể quan trọng dù số lần tạo ít.

## 5. Ưu tiên các cách giảm allocation đơn giản

Trước khi xây object pool, kiểm tra các cách sau. Chúng thường dễ bảo trì hơn và không tạo thêm giao thức mượn/trả.

### Tránh tạo object trung gian không cần thiết

Ví dụ, nối chuỗi lặp trong vòng lặp có thể tạo nhiều object trung gian:

```java
String result = "";
for (String part : parts) {
    result += part;
}
```

Dùng `StringBuilder` cục bộ thường phù hợp hơn:

```java
StringBuilder builder = new StringBuilder();
for (String part : parts) {
    builder.append(part);
}
String result = builder.toString();
```

Ở đây builder chỉ sống trong phạm vi phương thức. JIT có thể tối ưu code xung quanh và GC thu hồi builder khi không còn cần. Không cần đưa nó vào pool nếu đo đạc không cho thấy chi phí tạo builder là đáng kể.

### Chọn cấu trúc dữ liệu phù hợp

- Dùng primitive array hoặc collection chuyên cho primitive khi tránh được boxing đáng kể.
- Chọn capacity ban đầu hợp lý cho collection để giảm resize/copy lặp lại.
- Tránh chuyển đổi qua nhiều định dạng trung gian nếu có thể xử lý trực tiếp.
- Tránh tạo wrapper hoặc Optional trong vòng lặp nóng nếu profiler xác nhận chúng gây áp lực và có cách thay thế rõ ràng.
- Giới hạn kích thước payload, batch và queue để tránh allocation đột biến.

Không nên hy sinh độ rõ ràng hoặc an toàn kiểu chỉ để loại bỏ một allocation nhỏ chưa được đo là vấn đề.

### Tái sử dụng trong phạm vi cục bộ

Nếu một đối tượng chỉ cần trong một lần xử lý, giữ nó trong biến cục bộ và để scope kết thúc thường đơn giản nhất. Dùng lại một builder hoặc buffer trong cùng một phép tính có thể giảm allocation mà không cần chia sẻ object giữa nhiều request.

## 6. Khi nào object pooling có thể có ích?

Pool đáng được thử khi có bằng chứng rằng chi phí tạo mới hoặc thu hồi object là đáng kể và object có thể tái sử dụng an toàn.

Một số trường hợp có thể phù hợp:

- Object có bước khởi tạo thực sự đắt, ví dụ tạo cấu trúc parser lớn hoặc state machine có dữ liệu chuẩn bị tốn kém.
- Buffer lớn, direct buffer hoặc vùng nhớ native mà việc cấp phát/thu hồi có chi phí đáng kể.
- Object gắn với thư viện native hoặc API yêu cầu quy trình acquire/release cụ thể.
- Một thư viện đã cung cấp pool được kiểm chứng, có giới hạn và có metric.
- Workload có cấu trúc ổn định, mức đồng thời dự đoán được và object có thể reset hoàn toàn.

Ngay cả trong các trường hợp đó, cần so sánh với cache, lazy initialization, bounded reuse hoặc API quản lý tài nguyên có sẵn. Với direct buffer, cần tuân theo hợp đồng của thư viện/JVM và theo dõi direct memory; không tự quản lý vùng nhớ native bằng cách giữ object tùy tiện.

## 7. Khi nào không nên dùng object pool?

Tránh pool cho object nhỏ, rẻ, ngắn hạn nếu benchmark không chứng minh được lợi ích. Các trường hợp thường không phù hợp:

- DTO, value object hoặc object bất biến nhỏ.
- Object chỉ chứa vài primitive hoặc reference đơn giản.
- Object chỉ dùng trong một scope ngắn.
- Object có trạng thái khó reset hoặc phụ thuộc request trước.
- Workload có concurrency biến động lớn khiến pool khó chọn kích thước.
- Pool làm tăng đồng bộ, contention hoặc giữ heap lâu hơn.
- Pool dùng chung trong khi mỗi thread có thể tạo object cục bộ rất rẻ.

Object pool có thể làm code khó đọc hơn: caller phải acquire, release, reset, xử lý exception và cancellation. Nếu chỉ giảm một ít allocation nhưng thêm nhiều nhánh lỗi và đồng bộ, tổng chi phí vận hành có thể cao hơn.

## 8. Các chi phí ẩn của object pooling

### Chi phí acquire/release và đồng bộ

Pool dùng chung thường cần queue, lock, atomic hoặc cơ chế điều phối để nhiều thread không lấy cùng một object. Khi tải cao, pool có thể trở thành điểm tranh chấp. Thời gian chờ lấy object có thể lớn hơn thời gian tạo object mới.

Một pool thread-safe cũng không tự đảm bảo object được sử dụng thread-safe. Nó chỉ bảo vệ cấu trúc lưu trữ; caller vẫn phải bảo đảm object chỉ có một borrower tại một thời điểm.

### Giữ object và bộ nhớ lâu hơn

Pool giữ object reachable. Một buffer có capacity lớn sau một request đặc biệt có thể tiếp tục chiếm heap hoặc direct memory khi được trả về pool. Nếu không có giới hạn theo kích thước và số lượng, pool có thể trở thành nguồn retention.

### Làm mất cơ hội tối ưu của JIT

Object được lưu vào cấu trúc pool hoặc truyền qua nhiều scope thường escape khỏi phương thức tạo. Điều này có thể làm JIT khó áp dụng scalar replacement hoặc các tối ưu dựa trên phạm vi cục bộ.

### Cache locality và false sharing

Việc truy cập object qua một cấu trúc pool dùng chung có thể làm giảm locality so với object được tạo và sử dụng ngay trên cùng thread. Nếu nhiều thread sửa các vùng dữ liệu gần nhau, có thể phát sinh cache-line contention hoặc false sharing trong những thiết kế đặc thù.

### Reset không đầy đủ và lỗi dữ liệu cũ

Nếu object tái sử dụng còn reference đến request trước, nó có thể giữ dữ liệu nhạy cảm hoặc làm rò rỉ trạng thái giữa các request. Mọi field, collection, callback và buffer cần được reset theo hợp đồng rõ ràng.

### Double release và use-after-return

Nếu một object được trả hai lần, hai caller có thể lấy cùng một object và sử dụng đồng thời. Nếu caller tiếp tục dùng object sau khi trả về, pool có thể giao nó cho thread khác. Đây là lỗi vòng đời, không chỉ là lỗi hiệu năng.

## 9. Thiết kế pool có giới hạn và hợp đồng rõ ràng

Nếu benchmark cho thấy pool có ích, cần định nghĩa:

- Số object tối đa được giữ nhàn rỗi.
- Số borrower đồng thời hoặc cách giới hạn tải.
- Hành vi khi pool rỗng: tạo mới, chờ có timeout hay từ chối.
- Hành vi khi trả object mà pool đã đầy: bỏ object hay giải phóng tài nguyên nền.
- Quy tắc reset và xác minh trạng thái.
- Cách xử lý exception, cancellation và shutdown.
- Metric số object idle, borrowed, created, discarded, thời gian chờ và kích thước thực tế.

Pool có giới hạn dung lượng idle không nhất thiết giới hạn số object đang hoạt động. Nếu pool rỗng và code tạo mới không giới hạn, số borrower vẫn có thể tăng theo tải. Cần tách rõ giới hạn object giữ lại và giới hạn concurrency.

Ví dụ dưới đây minh họa một pool đơn giản giữ tối đa một số buffer nhàn rỗi. Nó chỉ minh họa cơ chế lưu trữ; production cần bổ sung hợp đồng lease để ngăn double release và use-after-return.

```java
final class ReusableBufferPool {
    private final ArrayBlockingQueue<byte[]> idle;
    private final int bufferSize;

    ReusableBufferPool(int maxIdle, int bufferSize) {
        if (maxIdle <= 0 || bufferSize <= 0) {
            throw new IllegalArgumentException(
                    "maxIdle and bufferSize must be positive");
        }
        this.idle = new ArrayBlockingQueue<>(maxIdle);
        this.bufferSize = bufferSize;
        for (int i = 0; i < maxIdle; i++) {
            idle.offer(new byte[bufferSize]);
        }
    }

    byte[] acquire() {
        byte[] buffer = idle.poll();
        return buffer != null ? buffer : new byte[bufferSize];
    }

    void release(byte[] buffer) {
        if (buffer == null || buffer.length != bufferSize) {
            return;
        }

        Arrays.fill(buffer, (byte) 0);
        idle.offer(buffer); // Nếu pool đầy, buffer không được giữ lại.
    }
}
```

Ví dụ lược bỏ import `ArrayBlockingQueue` và `Arrays`. Các giả định là mọi buffer có cùng kích thước được cấu hình; caller không dùng buffer sau khi release; mỗi lần acquire chỉ có một borrower; pool chỉ giới hạn số buffer idle. Nếu caller release hai lần, cùng một mảng có thể được thêm vào queue hai lần. Nếu buffer chứa dữ liệu nhạy cảm, xóa nội dung có thể cần thiết nhưng cũng tốn CPU. Trong code thực tế, nên dùng abstraction lease/handle có trạng thái và đảm bảo release đúng một lần.

Nếu chỉ cần giảm allocation của một builder trong thread worker cố định, `ThreadLocal` có thể là một thử nghiệm đơn giản hơn pool dùng chung. Tuy nhiên, nó cũng giữ object theo vòng đời thread và cần giới hạn capacity:

```java
private static final int MAX_RETAINED_CAPACITY = 16 * 1024;

private static final ThreadLocal<StringBuilder> BUILDERS =
        ThreadLocal.withInitial(() -> new StringBuilder(256));

static String render(String value) {
    StringBuilder builder = BUILDERS.get();
    builder.setLength(0);

    try {
        builder.append("value=").append(value);
        return builder.toString();
    } finally {
        if (builder.capacity() > MAX_RETAINED_CAPACITY) {
            BUILDERS.set(new StringBuilder(256));
        }
    }
}
```

Cách này tránh đồng bộ giữa các thread, nhưng không phải giải pháp miễn phí. Thread pool sống lâu sẽ giữ builder theo worker; capacity lớn có thể giữ heap không cần thiết. Với virtual thread, không nên giả định ThreadLocal là pool dùng chung: mỗi virtual thread có thể có giá trị riêng, khiến số object được giữ tăng theo số virtual thread. Hãy benchmark và cân nhắc vòng đời thread trước khi áp dụng.

## 10. Benchmark bằng JMH đúng cách

Microbenchmark có thể giúp so sánh allocation cục bộ, nhưng rất dễ đo sai nếu JVM chưa warm-up, code bị dead-code elimination hoặc benchmark không đại diện workload.

JMH (Java Microbenchmark Harness) cung cấp warm-up, measurement, fork và cơ chế tiêu thụ kết quả phù hợp hơn việc tự đo bằng `System.nanoTime()` trong vòng lặp.

Khi so sánh cách tạo mới với cách tái sử dụng:

- Dùng cùng logic xử lý và cùng dữ liệu đầu vào.
- Tách benchmark cho từng phương án.
- Có warm-up đủ để JIT tối ưu.
- Chạy nhiều fork để giảm ảnh hưởng trạng thái JVM.
- Trả kết quả hoặc dùng Blackhole để tránh dead-code elimination.
- Dùng profiler allocation, ví dụ JMH GC profiler (`-prof gc`) khi phù hợp.
- Đo cả throughput và thời gian trung bình/sample time tùy mục tiêu.
- Không benchmark pool với một thread nếu production có nhiều thread tranh pool.
- Kiểm tra kết quả trong tải end-to-end, không chỉ microbenchmark.

Ví dụ skeleton JMH so sánh tạo builder mới với builder tái sử dụng theo thread:

```java
@State(Scope.Thread)
public class BuilderBenchmark {
    private String input;
    private StringBuilder reusable;

    @Setup
    public void setup() {
        input = "representative-payload";
        reusable = new StringBuilder(128);
    }

    @Benchmark
    public String allocateEachTime() {
        StringBuilder builder = new StringBuilder(128);
        builder.append("value=").append(input);
        return builder.toString();
    }

    @Benchmark
    public String reusePerThread() {
        reusable.setLength(0);
        reusable.append("value=").append(input);
        return reusable.toString();
    }
}
```

Benchmark trên chỉ minh họa hai cách dùng builder. Cần đặt class trong project JMH có annotation processor và cấu hình phù hợp; import và phần build được lược bỏ. Dữ liệu đầu vào phải giống production, bao gồm trường hợp payload lớn và nhỏ. Kết quả microbenchmark không chứng minh phương án tốt hơn dưới tải dịch vụ nếu chưa đo contention, GC và latency đầu cuối.

Một lệnh chạy ví dụ sau khi project đã cấu hình JMH:

```bash
java -jar target/benchmarks.jar BuilderBenchmark -prof gc
```

GC profiler có thể cung cấp allocation rate và bytes/op. Hãy xem cả thời gian xử lý lẫn lượng bộ nhớ cấp phát; một phương án giảm bytes/op nhưng tăng latency hoặc retention vẫn có thể là lựa chọn kém.

## 11. Đo end-to-end trong môi trường gần production

Sau microbenchmark, chạy kiểm thử với request rate, concurrency, payload và tỷ lệ nhánh gần thực tế. Đo ít nhất:

| Chỉ số | Vì sao cần |
|---|---|
| Throughput | Xác định lượng công việc hoàn tất |
| p50/p95/p99 latency | Phát hiện tác động đến người dùng và tail latency |
| Allocation rate/bytes per operation | Xác định pool có thực sự giảm allocation |
| GC frequency và pause | Đo chi phí collector |
| Post-GC occupancy/live set | Phát hiện pool giữ object quá nhiều |
| CPU usage và GC CPU | Xác định giảm allocation có giảm CPU tổng không |
| Pool wait/acquire time | Phát hiện pool trở thành điểm nghẽn |
| Pool idle/borrowed/discarded | Xác minh kích thước và hành vi pool |
| Container memory/RSS | Kiểm tra tác động ngoài heap và giới hạn tổng |

Nên chạy các kịch bản:

1. **Steady-state:** tải ổn định để đo lợi ích thông thường.
2. **Spike:** tải tăng nhanh để xem pool cạn, tạo mới hoặc chờ ra sao.
3. **Soak:** tải kéo dài để phát hiện retention, pool phình hoặc trạng thái không được reset.
4. **Recovery:** giảm tải rồi xem pool và heap có trở về mức ổn định không.
5. **Concurrency thay đổi:** kiểm tra nhiều thread và số worker khác nhau.
6. **Payload lớn bất thường:** xem buffer lớn có bị giữ lại sau request hay không.

Giữ cấu hình JVM, collector, container quota và dữ liệu giống nhau giữa baseline và thử nghiệm. Chạy đủ lần để kết quả ổn định, không chỉ chọn một lần đo thuận lợi.

## 12. Đọc kết quả để quyết định giữ hay bỏ pool

Một số kiểu kết quả thường gặp:

| Kết quả đo | Diễn giải | Quyết định tiếp theo |
|---|---|---|
| Allocation giảm, throughput tăng, latency tốt hơn, live set ổn định | Pool có thể đem lại lợi ích thực | Kiểm tra thêm spike/soak và cleanup |
| Allocation giảm nhưng latency không đổi | Allocation có thể chưa phải bottleneck | Đánh giá độ phức tạp và chi phí bảo trì |
| Allocation giảm nhưng CPU tăng | Acquire/release, reset hoặc đồng bộ có thể đắt | Profile lock, reset và cache behavior |
| Throughput giảm, pool wait tăng | Pool trở thành điểm tranh chấp | Tăng tính cục bộ, đổi thiết kế hoặc bỏ pool |
| Heap post-GC tăng đáng kể | Pool giữ object lâu hơn | Giảm capacity, bỏ buffer lớn hoặc không pool |
| Spike gây pool exhaustion và tạo mới hàng loạt | Pool không đáp ứng concurrency peak | Định nghĩa admission/limit hoặc dùng cách khác |
| Soak test cho thấy object cũ còn dữ liệu | Reset chưa đầy đủ | Sửa hợp đồng reset và kiểm thử isolation |

Một quyết định tốt không chỉ dựa trên một metric. Ví dụ, giảm allocation 40% không đủ nếu p99 latency tăng 20%, memory container tăng 30% và code có thêm nhiều đường cleanup dễ lỗi. Cần đánh giá theo SLO và ngân sách runtime của dịch vụ.

## 13. Các lỗi vòng đời cần kiểm thử nếu dùng pool

Object pool thêm trạng thái và chuyển giao ownership. Cần kiểm thử các nhánh sau:

- Mượn object thành công và trả đúng một lần.
- Xử lý bình thường rồi reset đầy đủ.
- Exception trong lúc sử dụng vẫn trả hoặc loại object đúng cách.
- Cancellation khi task đang dùng object.
- Caller không dùng object sau khi trả về.
- Không có hai borrower cùng sử dụng một object.
- Double release bị phát hiện hoặc ngăn chặn.
- Pool đầy thì object dư được xử lý đúng.
- Pool rỗng có hành vi đã định nghĩa: tạo mới, chờ timeout hay từ chối.
- Shutdown không làm mất object đang được mượn.
- Object có buffer lớn được loại bỏ khi vượt ngưỡng giữ lại.
- Dữ liệu nhạy cảm không bị lộ sang request khác.

Một pool nên có metric và log cho trạng thái bất thường. Không nên dựa vào finalizer hoặc garbage collector để tự sửa lỗi borrower quên trả object. Nếu object không được trả, pool không thể tái sử dụng nó và có thể tạo thêm object mới cho đến khi áp lực bộ nhớ tăng.

## 14. Quy trình quyết định trước khi áp dụng object pooling

Thực hiện theo trình tự sau:

1. **Xác định vấn đề:** có bằng chứng allocation hoặc khởi tạo object gây CPU/GC/latency đáng kể không?
2. **Tìm nguồn:** dùng JFR, allocation profiler và GC log để xác định lớp, call path và thread.
3. **Thử tối ưu đơn giản:** giảm object trung gian, chọn collection phù hợp, điều chỉnh capacity, batch hoặc scope.
4. **Lập giả thuyết:** pool sẽ giảm loại allocation nào và kỳ vọng cải thiện metric nào?
5. **Tạo benchmark:** so sánh baseline và pool bằng JMH với dữ liệu đại diện.
6. **Kiểm thử tải:** chạy steady-state, spike, soak, recovery và concurrency thực tế.
7. **Đánh giá chi phí:** xem lock, pool wait, reset CPU, live set, RSS và độ phức tạp cleanup.
8. **Đặt giới hạn:** giới hạn số object idle, kích thước object, thời gian chờ và concurrency.
9. **Xác định ownership:** quy định rõ acquire, release, reset, cancellation và shutdown.
10. **Triển khai có quan sát:** thêm metric cho pool, allocation, GC và latency; giữ khả năng quay lại phương án đơn giản nếu lợi ích không còn.

## 15. Checklist review

- [ ] Có profiling chứng minh allocation hoặc khởi tạo object là vấn đề.
- [ ] Đã thử các cách giảm allocation đơn giản trước khi thêm pool.
- [ ] Benchmark dùng JMH hoặc công cụ phù hợp, có warm-up và nhiều fork.
- [ ] Có đo bytes/op, allocation rate, GC, throughput và p95/p99.
- [ ] Đã kiểm tra object có thể được JIT tối ưu khi dùng cục bộ hay không.
- [ ] Pool có giới hạn số lượng và kích thước object giữ lại.
- [ ] Đã phân biệt giới hạn idle pool với giới hạn borrower đồng thời.
- [ ] Có hợp đồng acquire/release/reset rõ ràng.
- [ ] Xử lý exception, cancellation, double release và shutdown.
- [ ] Không để object được sử dụng sau khi trả về pool.
- [ ] Buffer lớn hoặc dữ liệu nhạy cảm được xử lý theo chính sách phù hợp.
- [ ] Đã chạy spike, soak và recovery test.
- [ ] Lợi ích hiệu năng lớn hơn chi phí đồng bộ, retention và bảo trì.

Object pooling là một lựa chọn tối ưu có điều kiện. JVM đã tối ưu mạnh cho allocation và thu hồi object ngắn hạn, nên pool chỉ đáng giữ khi phép đo cho thấy nó cải thiện kết quả của workload thực. Bắt đầu từ profiling, thử giảm allocation cục bộ, rồi benchmark và kiểm tra vòng đời sẽ giúp tránh biến một tối ưu nhỏ thành nguồn contention, memory retention hoặc lỗi trạng thái khó chẩn đoán.

