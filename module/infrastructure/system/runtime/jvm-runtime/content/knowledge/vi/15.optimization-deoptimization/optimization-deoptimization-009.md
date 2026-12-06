# Phân biệt bảo đảm ngữ nghĩa Java với tối ưu không được bảo đảm

Java được thiết kế để chương trình có thể chạy trên nhiều JVM, hệ điều hành và kiến trúc CPU. Để đạt mục tiêu đó, đặc tả Java quy định hành vi mà chương trình được phép quan sát, còn compiler và runtime được quyền chọn cách triển khai hiệu quả. Một phương thức có thể được interpreter thực thi, được JIT biên dịch, được inline, được tối ưu dựa trên profiling hoặc được deoptimize khi giả định không còn đúng. Những lựa chọn này có thể thay đổi giữa các lần chạy mà không làm thay đổi ngữ nghĩa Java được bảo đảm.

Khi đọc hoặc tối ưu code, cần phân biệt ba lớp:

1. **Bảo đảm ngữ nghĩa:** hành vi được quy định bởi Java Language Specification (JLS), Java Virtual Machine Specification (JVMS), Java Memory Model (JMM) và hợp đồng API.
2. **Chi tiết triển khai:** cách một JVM cụ thể thực hiện hành vi đó, ví dụ HotSpot dùng TLAB, C1/C2, code cache, compressed oops hoặc một chiến lược GC.
3. **Kết quả hiệu năng quan sát được:** thời gian chạy, allocation rate, throughput, latency và mức sử dụng CPU/bộ nhớ trên một workload cụ thể.

Không được biến một tối ưu đang quan sát thấy thành cam kết của ngôn ngữ. JIT có thể inline một method hôm nay nhưng không inline ở JDK khác; một object có thể được scalar-replace trong benchmark nhưng phải được cấp phát thật khi thay đổi code; một vòng lặp có thể chạy ổn trên máy phát triển nhưng bộc lộ data race trên kiến trúc khác. Cách viết code đúng là dựa trên hợp đồng Java, sau đó đo hiệu năng và kiểm tra implementation đang triển khai.

## 1. Ba lớp: đặc tả, triển khai và quan sát

### 1.1 Đặc tả định nghĩa điều gì?

JLS quy định cú pháp, kiểu, thứ tự đánh giá biểu thức, exception, khởi tạo biến, constructor, class initialization và ngữ nghĩa của chương trình Java. JVMS quy định mô hình máy ảo, class file, bytecode, frame, operand stack, linking, loading và execution. JMM quy định quan hệ bộ nhớ giữa các thread, bao gồm happens-before, volatile, monitor và final-field semantics. Java API specification quy định hành vi của các lớp/thành phần thư viện.

Các đặc tả này là hợp đồng. Compiler và JVM có thể dùng những kỹ thuật nội bộ khác nhau, nhưng chương trình hợp lệ phải có hành vi phù hợp với hợp đồng áp dụng.

### 1.2 Chi tiết triển khai là gì?

Ví dụ về chi tiết triển khai:

- HotSpot thường dùng TLAB để cấp phát nhanh nhiều object nhỏ.
- HotSpot có thể dùng C1 và C2 trong tiered compilation.
- Một JIT compiler có thể inline method, scalar-replace object hoặc loại bỏ lock.
- Một collector có thể di chuyển object khi thu gom.
- HotSpot có thể dùng compressed oops trên một số cấu hình 64-bit.
- Compiler có thể sinh string concatenation qua invokedynamic và StringConcatFactory.
- Ngưỡng biên dịch, số compiler thread và cách chia code cache có thể phụ thuộc flags và phiên bản.

Những điều trên hữu ích để hiểu và vận hành JVM cụ thể, nhưng không phải tất cả đều được JLS hoặc JVMS bảo đảm cho mọi implementation.

### 1.3 Kết quả benchmark là gì?

Một benchmark có thể cho thấy phiên bản A nhanh hơn phiên bản B trên JDK 21, Linux x86-64, một loại CPU và một phân bố dữ liệu nhất định. Kết quả đó là bằng chứng cho môi trường và workload đã đo. Nó không tự động chứng minh A nhanh hơn trên mọi JVM, mọi input, mọi concurrency level hoặc mọi kiến trúc.

| Lớp | Câu hỏi phù hợp | Ví dụ |
|---|---|---|
| Ngữ nghĩa | Chương trình phải làm gì? | volatile write/read tạo quan hệ đồng bộ theo JMM. |
| Triển khai | JVM đang làm bằng cách nào? | HotSpot có thể biên dịch method bằng C2. |
| Hiệu năng quan sát | Trong workload này, chi phí là bao nhiêu? | JMH đo được 18 ns/op và 24 B/op. |

## 2. Quy tắc as-if: được tối ưu miễn là giữ hành vi được bảo đảm

Compiler có quyền biến đổi chương trình nếu kết quả vẫn phù hợp với ngữ nghĩa Java. Trong ngữ cảnh tối ưu, nguyên tắc này thường được gọi là **as-if rule**: implementation có thể thực hiện các phép biến đổi tùy ý miễn là hành vi quan sát được của chương trình vẫn được bảo toàn theo các quy tắc đặc tả.

Ví dụ:

    int calculate() {
        int first = 10;
        int second = 20;
        int total = first + second;
        return total;
    }

Compiler có thể trả trực tiếp hằng số 30 mà không cần tạo các biến trung gian. Các biến local không phải đối tượng có thể quan sát qua reflection; nếu không có side effect hoặc exception bị thay đổi, phép biến đổi vẫn giữ kết quả.

Ngược lại:

    int calculate(int value) {
        System.out.println("start");
        return value * 2;
    }

Compiler không thể loại bỏ lời gọi println nếu việc in ra là hành vi quan sát được mà chương trình phải giữ. Tương tự, tối ưu không được tùy tiện bỏ một exception mà ngữ nghĩa yêu cầu phải phát sinh hoặc đổi thứ tự các side effect theo cách làm thay đổi hành vi được bảo đảm.

### 2.1 As-if không phải cam kết giữ nguyên từng lệnh

Source code không phải lịch thực thi vật lý. JIT có thể:

- Gộp nhiều phép tính.
- Giữ biến trong register thay vì load/store liên tục.
- Inline method.
- Loại bỏ code không thể ảnh hưởng kết quả.
- Hoist phép tính bất biến ra ngoài loop.
- Vectorize hoặc unroll loop nếu hợp lệ.
- Scalar-replace object không escape.

Debugger, profiler hoặc log có thể hiển thị trạng thái khác với cách đọc source code vì compiler đã biến đổi cách thực thi. JVM có thể dùng metadata để tái tạo trạng thái phù hợp khi cần deoptimization hoặc quan sát tại safepoint, nhưng không bảo đảm mọi biến local luôn có một ô nhớ vật lý cố định.

### 2.2 As-if phải được hiểu cùng JMM

Với chương trình nhiều thread, không thể chỉ xét một thread theo thứ tự source code. JMM định nghĩa những hành vi liên thread được phép. Compiler/JIT/CPU được phép reordering trong giới hạn JMM; một chương trình có data race có thể quan sát kết quả bất ngờ mà vẫn nằm trong tập hành vi được cho phép.

Java không dùng khái niệm undefined behavior cho data race theo cùng cách thường được nói về C/C++, nhưng điều đó không làm data race trở nên an toàn. Nếu chương trình không thiết lập happens-before, không được giả định các lần ghi sẽ tự động visible theo thứ tự mong muốn.

## 3. Bảo đảm ngôn ngữ và tối ưu JIT

### 3.1 Inlining

Inlining là thay lời gọi method bằng phần thân method tại call site. Nó có thể giảm chi phí dispatch và mở ra cơ hội tối ưu tiếp theo như constant propagation, dead-code elimination và scalar replacement.

    static int square(int value) {
        return value * value;
    }

    static int score(int input) {
        return square(input) + 1;
    }

JIT có thể inline square vào score. Nhưng Java không bảo đảm method sẽ được inline, cũng không bảo đảm method nhỏ luôn được inline. Quyết định phụ thuộc compiler, profiling, kích thước method, call-site polymorphism, code cache và flags.

Không nên viết code dựa trên giả định một method chắc chắn inline. Hãy giữ abstraction rõ ràng trước; nếu profiling cho thấy call overhead là bottleneck, kiểm tra compilation log/JFR trên JVM thật.

### 3.2 Devirtualization và speculative optimization

Với lời gọi virtual, JVM có thể quan sát rằng call site thường chỉ gặp một implementation. Compiler có thể suy đoán receiver type và tạo mã gọi trực tiếp kèm guard. Nếu sau này xuất hiện subtype khác, guard có thể thất bại và runtime deoptimize hoặc chuyển sang đường xử lý tổng quát hơn.

Đây là tối ưu có điều kiện. Giả định của compiler không phải hợp đồng của chương trình. Code vẫn phải đúng khi một subtype hợp lệ khác xuất hiện, khi plugin được nạp hoặc khi profiling thay đổi.

### 3.3 Escape analysis và scalar replacement

Java bảo đảm ngữ nghĩa của object, không bảo đảm mọi biểu thức new phải tạo một vùng heap riêng. Nếu JIT chứng minh object không escape và identity không thể quan sát theo cách đòi hỏi object vật lý, compiler có thể thay object bằng các scalar value.

    final class Pair {
        final int left;
        final int right;

        Pair(int left, int right) {
            this.left = left;
            this.right = right;
        }
    }

    static int sum() {
        Pair pair = new Pair(4, 7);
        return pair.left + pair.right;
    }

JIT có thể biểu diễn phép tính bằng hai giá trị số và không cấp phát Pair trên heap. Nhưng nếu pair được trả về, lưu vào field, đưa vào collection hoặc truyền tới code mà compiler không thể phân tích, object có thể cần được cấp phát.

Không nên nói object đã được “chuyển lên stack” như một bảo đảm Java. Scalar replacement có thể khiến object vật lý không tồn tại; các field có thể được giữ trong register hoặc vị trí lưu trữ nội bộ khác.

### 3.4 Lock elimination và lock coarsening

Synchronized có semantics monitor được JLS/JMM bảo đảm. JIT có thể loại bỏ lock nếu chứng minh object không được chia sẻ và lock không thể quan sát bởi thread khác. JIT cũng có thể gộp các vùng synchronized liền kề để giảm lock/unlock overhead nếu giữ nguyên semantics.

Điều này không cho phép ứng dụng bỏ synchronized với lý do “JIT chắc chắn sẽ tối ưu”. Nếu object thực sự được chia sẻ, việc bỏ cơ chế đồng bộ làm thay đổi ngữ nghĩa và có thể tạo data race.

## 4. Speculation và deoptimization

### 4.1 JIT có thể tối ưu dựa trên profiling

JIT thường thu thập thông tin về:

- Method nào được gọi thường xuyên.
- Call site gặp những receiver type nào.
- Nhánh nào thường được đi qua.
- Vòng lặp nào nóng.
- Giá trị hoặc kiểu nào xuất hiện phổ biến.

Dựa trên thông tin đó, compiler có thể tạo mã tối ưu cho đường thường gặp và đặt guard cho những giả định quan trọng.

Ví dụ, nếu một call site chỉ từng thấy Dog, JIT có thể tối ưu lời gọi virtual thành đường gọi trực tiếp Dog.sound(). Nếu sau này Cat cũng đi vào call site, guard phát hiện giả định không còn đúng.

### 4.2 Deoptimization khôi phục trạng thái thực thi

Khi một guard thất bại hoặc dependency bị invalidated, JVM có thể deoptimize frame đang chạy mã biên dịch. Runtime dùng metadata của nmethod để khôi phục local variables, operand stack và bytecode position, sau đó tiếp tục bằng interpreter hoặc mức thực thi khác.

Deoptimization là cơ chế nội bộ để duy trì đúng ngữ nghĩa khi tối ưu dựa trên giả định không còn phù hợp. Nó không có nghĩa chương trình được phép cho kết quả sai trước khi deoptimize.

### 4.3 Tối ưu hóa không phải cam kết hiệu năng

JIT có thể biên dịch lại method ở mức tối ưu cao hơn, nhưng:

- Không có bảo đảm method nào sẽ được biên dịch.
- Không có bảo đảm thời điểm biên dịch cố định.
- Không có bảo đảm C1/C2 hoặc một compiler cụ thể tồn tại trên mọi JVM.
- Không có bảo đảm một tối ưu xuất hiện trên mọi lần chạy.
- Không có bảo đảm deoptimization không xảy ra trong production.

Nếu một service có latency nhạy với warmup, hãy đo cả cold start, warmup và steady state. Một benchmark chỉ đo sau khi JIT đã ổn định có thể không phản ánh trải nghiệm khởi động thực tế.

## 5. Những bảo đảm Java thường bị nhầm với tối ưu

### 5.1 Integer overflow có ngữ nghĩa được quy định

Phép toán số nguyên int và long dùng arithmetic hai bù với độ rộng cố định. Tràn số không tự động ném exception; kết quả được giữ theo các bit thấp tương ứng.

    int max = Integer.MAX_VALUE;
    int wrapped = max + 1;
    System.out.println(wrapped); // Integer.MIN_VALUE

Compiler không được giả định phép cộng int không bao giờ overflow rồi biến code thành phép toán số thực hoặc loại bỏ nhánh chỉ dựa trên giả định đó.

Nếu nghiệp vụ cần phát hiện overflow, dùng Math.addExact(), Math.multiplyExact() hoặc kiểm tra giới hạn trước khi thực hiện phép toán.

### 5.2 Floating-point có quy tắc riêng

Java quy định kiểu float và double theo mô hình IEEE 754 cùng các quy tắc ngôn ngữ. Từ Java 17, floating-point expressions luôn strict theo JEP 306; modifier strictfp không còn cần thiết để yêu cầu strict evaluation.

Tuy vậy, không nên giả định mọi hàm toán học trả kết quả bit-identical giữa mọi implementation nếu API chỉ quy định sai số trong một giới hạn. Math và StrictMath có hợp đồng accuracy/reproducibility khác nhau cho một số hàm. Khi cần hành vi có thể tái lập theo hợp đồng StrictMath, hãy dùng API tương ứng.

Nếu cần fused multiply-add với một lần làm tròn theo semantics được quy định, gọi Math.fma() tường minh. Không dựa vào giả định compiler sẽ tự thay a * b + c thành FMA ở mọi nền tảng.

### 5.3 Thứ tự đánh giá biểu thức và exception

Java quy định thứ tự đánh giá toán hạng và hành vi khi một biểu thức hoàn tất bất thường. Ví dụ, đối số method được đánh giá theo thứ tự trái sang phải. Compiler có thể tối ưu nhưng phải giữ side effect và exception behavior theo ngữ nghĩa.

    static int mark(String label, int value) {
        System.out.println(label);
        return value;
    }

    int result = mark("left", 1) + mark("right", 2);

Chương trình phải giữ thứ tự quan sát được của hai lần gọi mark. Không được giả định compiler có thể hoán đổi hai lời gọi có side effect chỉ vì phép cộng số học có tính giao hoán.

## 6. JMM bảo đảm điều gì và không bảo đảm điều gì?

### 6.1 Happens-before là bảo đảm, visibility tình cờ không phải

JMM quy định các quan hệ synchronizes-with và happens-before. Ví dụ:

- Unlock monitor happens-before lần lock tiếp theo trên cùng monitor.
- Volatile write synchronizes-with volatile read tương ứng theo synchronization order.
- Các thao tác trước Thread.start() happens-before các thao tác trong thread mới.
- Các thao tác trong thread happens-before thread khác phát hiện thread đó kết thúc, ví dụ join() trả về.

Các quan hệ này tạo cơ sở để công bố dữ liệu. Một writer gán field thường rồi reader đọc field đó mà không có happens-before không được bảo đảm reader sẽ thấy giá trị mới.

### 6.2 Volatile không biến compound operation thành atomic

    volatile int count;
    count++;

count++ vẫn là read-modify-write: đọc, cộng, ghi. Hai thread có thể cùng đọc một giá trị rồi cùng ghi cùng kết quả, làm mất update. Dùng AtomicInteger.incrementAndGet() hoặc monitor nếu cần thao tác tăng nguyên tử.

### 6.3 Synchronized bảo vệ monitor, không tự bảo vệ truy cập bên ngoài

Nếu một field chỉ được đọc/ghi trong synchronized block dùng cùng monitor, các thao tác được sắp thứ tự phù hợp. Nếu có một đường code đọc field bên ngoài lock, quy tắc bảo vệ có thể bị phá vỡ.

Từ khóa synchronized không phải “tăng tốc” và không phải chú thích. Nó tạo semantics đồng bộ mà compiler/runtime phải giữ, dù JIT có thể tối ưu cách hiện thực lock khi chứng minh điều đó an toàn.

### 6.4 Final field có initialization safety nhưng không làm object graph bất biến

Field final được gán trong constructor có semantics đặc biệt khi constructor hoàn tất đúng cách và this không escape sớm. Thread khác có thể nhận được bảo đảm về giá trị final theo JMM ngay cả trong một số tình huống công bố không đồng bộ.

Tuy nhiên:

- Field final không làm object được tham chiếu trở thành immutable.
- Một final List vẫn có thể chứa và cho phép sửa phần tử nếu list mutable.
- Các mutation sau constructor cần cơ chế đồng bộ hoặc ownership phù hợp.
- Không để this escape khỏi constructor trước khi khởi tạo hoàn tất.

## 7. Garbage collection: ngữ nghĩa được bảo đảm và cách thu gom tùy JVM

### 7.1 Java không bảo đảm thời điểm object được thu hồi

Khi object không còn reachable theo quy tắc GC, nó đủ điều kiện để được thu hồi. Java không bảo đảm GC sẽ chạy ngay tại thời điểm đó hoặc object được thu hồi trước một thời hạn cụ thể.

System.gc() chỉ là lời gợi ý/request tới runtime; JVM có thể bỏ qua hoặc xử lý theo chính sách. Không dùng System.gc() như cơ chế giải phóng tài nguyên đúng hạn.

### 7.2 Collector và compaction là chi tiết triển khai

JVM có thể dùng Serial, Parallel, G1, ZGC, Shenandoah hoặc collector khác tùy implementation và phiên bản. Một số collector di chuyển object; một số pha concurrent; pause time và throughput phụ thuộc workload, heap, cấu hình và phần cứng.

Ứng dụng Java không được dựa vào địa chỉ vật lý của object. Nếu collector di chuyển object, JVM duy trì ngữ nghĩa tham chiếu và identity. Dùng JNI handles hoặc API native chính thức khi cần tương tác với object Java từ native code.

### 7.3 Finalization và cleanup không phải thời điểm giải phóng xác định

Không dùng finalize() để giải phóng file, socket hoặc native memory. Finalization đã bị deprecated for removal; thời điểm thực thi không được bảo đảm và có thể làm chậm thu hồi object. Dùng try-with-resources, AutoCloseable, Cleaner trong trường hợp phù hợp hoặc API quản lý lifetime rõ ràng.

## 8. Lập lịch thread và thời gian không phải cam kết tối ưu

### 8.1 Thread scheduler

Java không bảo đảm một thread cụ thể sẽ được scheduler chạy trước hoặc nhận một lượng CPU cố định. Thread priority là gợi ý cho scheduler và không nên dùng làm cơ chế đồng bộ.

Thread.sleep(duration) yêu cầu thread tạm ngừng ít nhất theo ngữ nghĩa API trong giới hạn môi trường, nhưng thời điểm tiếp tục còn phụ thuộc scheduler và hệ điều hành. Thread.yield() là gợi ý nhường CPU, không bảo đảm thread khác sẽ chạy.

### 8.2 Thread.onSpinWait()

Thread.onSpinWait() là hint cho runtime/CPU trong vòng lặp chờ bận. Nó có thể giúp một số kiến trúc tối ưu spin loop, nhưng không tạo happens-before, không thay thế volatile/atomic và không bảo đảm một mức cải thiện hiệu năng.

### 8.3 Không dùng timing để thay thế đồng bộ

    writer.write(value);
    Thread.sleep(10);
    reader.read();

Sleep không công bố value tới reader. Nếu cần chờ writer hoàn tất, dùng CountDownLatch, Future, join, BlockingQueue hoặc một protocol đồng bộ có hợp đồng rõ.

## 9. Tối ưu thường gặp: bảo đảm nào và phần nào không?

| Chủ đề | Bảo đảm ngữ nghĩa | Tối ưu/chi tiết không được bảo đảm |
|---|---|---|
| Method call | Method được dispatch theo quy tắc Java và kiểu runtime. | Có được inline hay không, ngưỡng inline và compiler tier. |
| Virtual call | Override phù hợp được gọi theo dispatch semantics. | Devirtualization hoặc speculative direct call. |
| Object creation | Object phải có hành vi tương đương theo identity/field/exception semantics. | TLAB allocation, scalar replacement, loại bỏ allocation. |
| Synchronized | Monitor semantics và happens-before được giữ. | Lock elimination, lock coarsening và cách hiện thực lock. |
| String concatenation | Giá trị String kết quả theo quy tắc ngôn ngữ. | StringBuilder, invokedynamic, StringConcatFactory hoặc chiến lược khác. |
| Loop | Kết quả và side effect theo ngữ nghĩa Java. | Unrolling, vectorization, hoisting và mức tối ưu. |
| GC | Object reachable không bị thu hồi trái quy tắc; reference semantics được giữ. | Collector, thời điểm GC, compaction, pause và throughput. |
| Thread scheduling | Các hợp đồng đồng bộ và lifecycle API được giữ. | Thread nào chạy trước, thời gian chạy và fairness. |
| Tail recursion | Lời gọi đệ quy phải giữ semantics. | Java không bảo đảm tail-call optimization. |
| Constant folding | Kết quả phải đúng theo quy tắc kiểu và overflow. | Compiler có fold biểu thức cụ thể hay không. |

## 10. Ví dụ: không dựa vào tối ưu không được bảo đảm

### 10.1 Tail recursion

    static long sumTail(int n, long accumulator) {
        if (n <= 0) {
            return accumulator;
        }
        return sumTail(n - 1, accumulator + n);
    }

Đây là dạng đệ quy đuôi, nhưng Java không bảo đảm compiler tái sử dụng frame. Nếu cần stack usage O(1), viết vòng lặp:

    static long sumIterative(int n) {
        long result = 0;
        for (int current = n; current > 0; current--) {
            result += current;
        }
        return result;
    }

### 10.2 Object allocation

Không viết code dựa trên giả định JIT sẽ loại bỏ một object:

    Point point = new Point(x, y);
    consume(point);

Nếu consume lưu object vào field hoặc trả reference ra ngoài, object có thể escape. Hãy thiết kế API đúng trước, rồi đo allocation thực tế.

### 10.3 String concatenation

Một biểu thức nối đơn có thể được compiler tối ưu:

    String label = "id=" + id + ",state=" + state;

Nhưng nối tích lũy trong vòng lặp có thể tạo nhiều intermediate String:

    String output = "";
    for (String part : parts) {
        output += part;
    }

Dùng StringBuilder hoặc ghi theo chunk nếu workload chứng minh cần. Không cần thay mọi dấu cộng trong source.

### 10.4 Constant variable và inlining ở compile time

    public class Limits {
        public static final int MAX = 100;
    }

Compiler có thể nhúng giá trị constant variable vào class sử dụng. Nếu đổi MAX thành 200 rồi chỉ thay JAR khai báo mà không biên dịch lại consumer, consumer cũ có thể vẫn dùng 100. Đây là ngữ nghĩa binary compatibility của constant variable, không phải JIT runtime optimization.

Với giá trị cần thay đổi độc lập khi triển khai, dùng cấu hình runtime hoặc API getter thay vì public compile-time constant nếu phù hợp.

## 11. Vì sao hiệu năng có thể đổi giữa các lần chạy?

Ngay cả khi input giống nhau, hiệu năng có thể khác do:

- JVM đang ở interpreter, C1 hay C2.
- Profiling data tích lũy khác nhau.
- Code cache pressure hoặc compiler queue thay đổi.
- GC cycle, heap occupancy và allocation rate khác nhau.
- CPU frequency scaling, thermal throttling và process scheduling.
- JIT deoptimization hoặc class loading xảy ra trong measurement.
- Cache CPU, NUMA placement, I/O và background workload.
- JDK build, vendor, flags và OS khác nhau.

Đó là lý do không nên dùng một lần chạy hoặc một con số từ máy cá nhân làm cam kết hiệu năng production.

### 11.1 Cold start và steady state

Ứng dụng Java có thể có chi phí class loading, verification, interpreter execution, profiling và compilation trong giai đoạn đầu. Sau warmup, một số hot method có thể được biên dịch và chạy nhanh hơn. Nhưng không phải ứng dụng nào cũng đạt steady state giống nhau; workload ngắn có thể kết thúc trước khi JIT tối ưu sâu.

Nếu yêu cầu startup latency quan trọng, đo cold start riêng. Nếu service chạy lâu, đo steady state và cả các giai đoạn thay đổi tải.

### 11.2 Deoptimization có thể tạo biến động

Khi giả định tối ưu không còn đúng, JVM có thể deoptimize và biên dịch lại. Latency có thể xuất hiện spike ở một số thời điểm. Đây không phải lỗi ngữ nghĩa; đó là cơ chế runtime thích ứng. Dùng JFR hoặc compilation/deoptimization logs để kiểm tra nếu có bằng chứng tương quan.

## 12. Cách đo mà không nhầm quan sát với bảo đảm

### 12.1 Dùng JMH cho microbenchmark

JMH cung cấp warmup, measurement iteration, fork và cơ chế chống dead-code elimination. Khi benchmark:

1. So sánh cùng semantics và cùng dữ liệu.
2. Tách setup khỏi vùng đo nếu setup không thuộc workload.
3. Dùng nhiều fork để giảm ảnh hưởng trạng thái JVM.
4. Trả kết quả hoặc dùng Blackhole để kết quả không bị loại bỏ.
5. Đo allocation với GC profiler khi cần.
6. Chạy trên JDK, CPU và flags gần môi trường triển khai.

Ví dụ skeleton:

    @State(Scope.Thread)
    public class CalculationBenchmark {
        private int input = 12345;

        @Benchmark
        public int calculate() {
            return input * 31 + 7;
        }
    }

Không benchmark bằng vòng lặp tự viết rồi kết luận từ một lần System.nanoTime(). JIT có thể constant-fold hoặc loại bỏ phần tính toán nếu kết quả không được quan sát.

### 12.2 Dùng JFR để quan sát runtime

JFR có thể ghi nhận compilation, deoptimization, allocation sampling, GC, thread scheduling và lock events tùy JDK/recording profile. Nó giúp giải thích vì sao một workload chạy khác kỳ vọng.

Khởi động recording:

    java -XX:StartFlightRecording=filename=runtime.jfr,settings=profile,duration=120s -jar service.jar

Hoặc attach:

    jcmd <pid> JFR.start name=runtime settings=profile duration=120s filename=runtime.jfr

Mở recording bằng Java Mission Control và đối chiếu timestamp của compilation/deoptimization, GC pause, allocation và latency. Event schema thay đổi theo JDK; hãy kiểm tra metadata của recording đang dùng.

### 12.3 Đọc compilation và deoptimization logs

HotSpot có thể cung cấp log compilation:

    java -XX:+PrintCompilation -jar service.jar

Unified logging có thể ghi chi tiết hơn tùy tag được hỗ trợ:

    java -Xlog:compilation*=debug,deoptimization*=debug -jar service.jar

Dùng java -Xlog:help để xem tag có trong bản dựng. Log chi tiết có thể tạo nhiều I/O và ảnh hưởng hiệu năng, nên bật trong khoảng điều tra có kiểm soát.

### 12.4 Không dùng profiler để định nghĩa ngữ nghĩa

Profiler cho biết điều gì đã xảy ra trong lần đo, không quyết định điều gì được Java bảo đảm. Nếu profiler cho thấy một method đã inline, code vẫn phải đúng nếu method không inline ở runtime khác. Nếu allocation profiler không thấy object do scalar replacement, code vẫn phải giữ semantics nếu object identity trở nên observable sau một thay đổi hợp lệ.

## 13. Quy trình quyết định khi tối ưu

1. **Viết rõ yêu cầu hành vi:** xác định output, side effects, exception, ordering và concurrency semantics.
2. **Đối chiếu đặc tả:** xác định phần nào được JLS/JVMS/JMM/API bảo đảm.
3. **Tách giả định triển khai:** ghi rõ giả định nào chỉ đúng cho HotSpot, JDK cụ thể hoặc kiến trúc cụ thể.
4. **Đo baseline:** dùng JMH cho microbenchmark và JFR/metrics cho workload thực.
5. **Tìm bottleneck:** CPU, allocation, GC, lock contention, I/O, code cache hay scheduling.
6. **Thay đổi nhỏ:** tối ưu một yếu tố, giữ nguyên semantics.
7. **Kiểm thử đúng:** unit/integration tests cho behavior; jcstress cho outcome concurrency; benchmark cho hiệu năng.
8. **So sánh trên môi trường mục tiêu:** cùng JDK, flags, dữ liệu và tải đại diện.
9. **Ghi lại giới hạn:** nêu rõ kết quả chỉ áp dụng cho cấu hình và workload đã đo.
10. **Tránh phụ thuộc tối ưu tình cờ:** nếu correctness cần một tối ưu cụ thể, thiết kế đó đang dựa vào điều không được bảo đảm.

## 14. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| JIT luôn inline method nhỏ. | Inlining là quyết định tối ưu phụ thuộc compiler, profiling và cấu hình. |
| Mọi object new đều cấp phát heap thật. | JIT có thể scalar-replace object không escape; Java không bảo đảm stack allocation. |
| Java tối ưu tail recursion. | Không có bảo đảm tail-call optimization; dùng loop nếu cần giới hạn stack. |
| Synchronized luôn tốn một lần khóa vật lý. | JIT có thể tối ưu lock khi chứng minh an toàn, nhưng monitor semantics vẫn được giữ. |
| System.gc() chắc chắn chạy GC. | Đây là request/hint, không phải bảo đảm thu gom ngay. |
| Thread.sleep() tạo visibility. | Sleep không tạo happens-before. |
| volatile làm count++ nguyên tử. | volatile không biến read-modify-write thành một thao tác atomic. |
| Code chạy đúng trên một CPU là đủ. | Các kiến trúc có thể bộc lộ khác nhau outcome mà JMM cho phép khi code thiếu đồng bộ. |
| Một benchmark nhanh chứng minh tối ưu phổ quát. | Kết quả chỉ mô tả JVM, môi trường và workload đã đo. |
| Deoptimization nghĩa là JIT đã tạo code sai. | Deoptimization là cơ chế hợp lệ để rời mã tối ưu khi giả định không còn đúng. |
| Java không có undefined behavior nên data race vô hại. | Data race vẫn có thể tạo kết quả bất ngờ và không được bảo đảm theo trực giác tuần tự. |
| Chi tiết HotSpot áp dụng cho mọi JVM. | TLAB, C1/C2, compressed oops và code cache là chi tiết implementation. |

## 15. Những điểm cần ghi nhớ

- JLS, JVMS, JMM và API specification định nghĩa hợp đồng; compiler/JIT/GC được quyền chọn cách thực hiện trong giới hạn đó.
- As-if rule cho phép tối ưu miễn là giữ hành vi quan sát được theo ngữ nghĩa Java; nó không yêu cầu giữ nguyên từng lệnh source hoặc từng bước máy.
- Inlining, devirtualization, escape analysis, scalar replacement, lock elimination, loop optimization và speculative optimization không được bảo đảm sẽ xảy ra.
- Deoptimization giúp JVM khôi phục trạng thái khi giả định tối ưu không còn đúng; nó không phải sửa lỗi ngữ nghĩa.
- Java quy định integer overflow, thứ tự đánh giá biểu thức, exception behavior và floating-point semantics; không suy luận như thể compiler được phép bỏ qua các quy tắc đó.
- JMM bảo đảm happens-before qua volatile, monitor, thread lifecycle và concurrent APIs; timing, sleep, logging hoặc thứ tự source không tự tạo visibility.
- Volatile không làm compound operation nguyên tử; final field có initialization safety nhưng không làm toàn bộ object graph immutable.
- Java không bảo đảm thời điểm GC, collector cụ thể, thread scheduling, tail-call optimization hoặc mức hiệu năng.
- Code cache, TLAB, C1/C2, compressed oops và các cờ HotSpot là chi tiết triển khai cần kiểm tra trên runtime thực tế.
- Dùng JMH, JFR, GC logs và compilation/deoptimization logs để đo và giải thích hành vi; không biến kết quả quan sát thành cam kết phổ quát.
- Tối ưu đúng bắt đầu từ semantics, giữ correctness, rồi mới đánh giá hiệu năng trên môi trường và workload mục tiêu.
