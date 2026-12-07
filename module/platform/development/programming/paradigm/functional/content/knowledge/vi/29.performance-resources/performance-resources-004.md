# Chi phí chuỗi Stream so với vòng lặp theo dữ liệu thực tế

Một câu hỏi thường gặp khi dùng Java Stream API là: **“Viết một chuỗi filter/map/reduce có chậm hơn vòng for không?”**. Câu trả lời đúng về mặt kỹ thuật là **phụ thuộc vào dữ liệu, thuật toán, loại nguồn, kiểu phần tử, phiên bản JVM và cách đo**. Một vòng lặp đơn giản đôi khi nhanh và ít cấp phát hơn; một Stream primitive có thể rất gần vòng lặp sau khi JIT tối ưu; một pipeline tạo nhiều object, sort hoặc group có thể tốn nhiều bộ nhớ; còn một chuỗi filter/map có thể được *fuse* thành một lần duyệt mà không hề tạo danh sách trung gian cho mỗi bước.

Nếu chỉ dựa vào cảm giác “cú pháp hàm thì tốn overhead” hoặc “Stream tối ưu nên luôn nhanh”, chúng ta dễ đưa ra quyết định sai. Lập trình hàm hướng đến **dữ liệu bất biến, hàm thuần túy, các phép biến đổi có thể hợp thành và tác dụng phụ rõ ràng**. Những đặc tính này có giá trị về correctness và khả năng bảo trì, nhưng **không miễn chi phí CPU, allocation, GC và truy cập bộ nhớ**. Ngược lại, viết một vòng for nhanh cũng không có nghĩa phải từ bỏ tư duy hàm: một thuật toán imperative có thể giữ biến mutable **cục bộ**, không rò trạng thái ra API và vẫn dễ suy luận.

Bài thuộc chương **Hiệu năng và tài nguyên** trong module **FUNCTIONAL_PROGRAMMING**, tập trung vào phép so sánh **công bằng giữa Stream và vòng lặp Java** trên các dạng dữ liệu gần thực tế. Các ví dụ nền tảng dùng **Java 8+**; ví dụ microbenchmark với **JMH** yêu cầu thêm thư viện benchmark riêng và có hướng dẫn giới hạn. Không có số liệu benchmark giả định nào được coi là kết quả đo thật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả mô hình chi phí của một pipeline Stream: đọc nguồn, callback, boxing/unboxing, trạng thái trung gian, terminal operation và memory locality.
2. So sánh **hai thuật toán tương đương về ngữ nghĩa** thay vì so sánh hai đoạn mã vô tình làm công việc khác nhau.
3. Phân biệt **Stream<T>**, **IntStream/LongStream/DoubleStream**, map, mapToLong, boxed, collect và reduce.
4. Giải thích **lazy evaluation, operation fusion, short-circuiting** và khi nào sorted, distinct, groupingBy buộc hệ thống giữ trạng thái.
5. Phân tích ảnh hưởng của **mảng nguyên thủy, ArrayList, LinkedList, dữ liệu object, vùng nhớ, cache và GC** đến kết quả đo.
6. Hiểu vì sao **parallelStream()** có chi phí chia tác vụ và gộp kết quả, không mặc định nhanh hơn.
7. Thiết kế benchmark bằng **JMH**, tránh lỗi dead-code elimination, không warm-up, dữ liệu không đại diện và đo kèm I/O.
8. Chọn Stream, vòng lặp, hoặc cách tiếp cận lai dựa trên **dữ liệu thực tế, độ đúng, độ dễ hiểu và mục tiêu hiệu năng đo được**.

## 1. Đặt đúng câu hỏi trước khi so sánh

Thay vì hỏi “Stream hay for nhanh hơn?”, hãy làm rõ:

- **Dữ liệu nguồn** là int[], ArrayList<Integer>, danh sách Order, LinkedList, tệp lớn, cursor database hay stream vô hạn?
- **Kích thước** là 20 phần tử, 50.000, 10 triệu hay dữ liệu đến không có điểm kết thúc?
- **Nhiệm vụ** là tính tổng, tìm phần tử đầu, nhóm theo khóa, sắp xếp, deduplicate, tạo collection, hay gọi API?
- **Đầu ra** cần giữ thứ tự, chính xác số thực, loại bỏ duplicate, hoặc được phép short-circuit?
- **Chỉ tiêu** là latency p95/p99, throughput, số byte allocation, CPU, memory peak, GC hay năng lượng?
- **Môi trường** là phiên bản JDK nào, CPU, heap, GC, JIT, tải đồng thời, số worker?
- **Có cơ hội thay thuật toán không?** Từ O(n²) về O(n log n) thường quan trọng hơn đổi cú pháp for thành stream.

### 1.1. Hai đoạn mã chỉ được đem so tốc độ khi làm cùng việc

~~~java
import java.util.List;

static long sumPositiveLoop(List<Integer> numbers) {
    long sum = 0L;
    for (Integer value : numbers) {
        if (value > 0) {
            sum += value.longValue();
        }
    }
    return sum;
}

static long sumPositiveStream(List<Integer> numbers) {
    return numbers.stream()
        .filter(value -> value > 0)
        .mapToLong(Integer::longValue)
        .sum();
}
~~~

Hai hàm trên đều chọn phần tử dương và cộng vào kết quả long, giả định các phần tử không null. So sánh này **có ý nghĩa hơn** việc để vòng lặp chỉ tính tổng còn Stream vừa sorted, vừa collect(toList), vừa tính tổng.

Ngay cả so sánh trên cũng cần xét **overflow**: long có thể tràn nếu tổng rất lớn. Nếu nghiệp vụ cần phát hiện tràn, **cả hai phiên bản** phải dùng chính sách nhất quán, chẳng hạn Math.addExact, thay vì một phiên bản âm thầm wraparound.

### 1.2. Đọc tài liệu hiệu năng như đọc một thí nghiệm

Một kết luận hữu ích thường có dạng:

> Với **JDK X, CPU Y, nguồn int[] kích thước N, filter chọn p% phần tử, tác vụ chỉ cộng số**, phiên bản A có latency/throughput/allocation như số liệu kèm độ phân tán đo được; trên input khác cần đo lại.

Phát biểu **“Stream chậm gấp 5 lần for”** mà không có workload, JDK, phương pháp đo, phiên bản code, warm-up và sai số **không đủ để ra quyết định**. Benchmark có giá trị khi giúp trả lời một vấn đề kỹ thuật cụ thể, không phải khi biến thành tranh luận phong cách.

## 2. Mô hình chi phí: thuật toán trước, API sau

Có thể hình dung sơ bộ:

~~~text
Thời gian thực thi
≈ đọc dữ liệu nguồn
 + xử lý từng phần tử
 + overhead duyệt/dispatch/callback
 + allocation + GC
 + trạng thái trung gian/sort/hash
 + tách/gộp task nếu song song
 + I/O nếu có
~~~

Đây là mô hình **định tính**, không phải công thức cộng độc lập tuyệt đối: CPU cache, branch prediction, JIT, allocation và GC tương tác với nhau. Điều quan trọng là **tìm phần chiếm ưu thế** trong bài toán.

### 2.1. Độ phức tạp thuật toán thường lấn át chi phí cú pháp

| Nhu cầu | Cách thường gặp | Chi phí thời gian tham khảo |
| --- | --- | --- |
| Tính tổng | For hoặc Stream sum | O(n) |
| Tìm phần tử phù hợp | For có break / findFirst | O(n) worst case, có thể dừng sớm |
| Lọc và tạo danh sách | For+add / filter+collect | O(n) + lưu kết quả |
| Sắp xếp | Sort | O(n log n) trong mô hình so sánh thông thường |
| Distinct theo hash | HashSet / distinct | Thường kỳ vọng O(n), phụ thuộc hash |
| Group theo key | HashMap / groupingBy | Thường kỳ vọng O(n), với chi phí hash và nhóm |
| Kiểm tra mọi phần tử với mọi phần tử | Hai vòng lặp lồng / nested streams | O(n²) nếu không cải tiến thuật toán |

Nếu thuật toán đang duyệt tuyến tính n phần tử, đổi for sang map/filter thường **không đổi big-O**. Nhưng nếu đã dùng sorted thì đổi cú pháp thành for thuần cũng không tự làm sort rẻ đi; phải xem lại **bài toán có cần sort không**.

### 2.2. Constant factors có thể quan trọng khi phép tính rất nhẹ

Với một pipeline chỉ cộng 20 số nguyên, chi phí tạo pipeline, lambda/spliterator/dispatch có thể chiếm tỷ lệ đáng kể. Với 20 triệu bản ghi mà mỗi bản ghi phải phân tích JSON hay tính toán mật mã, chi phí duyệt của Stream có thể trở nên nhỏ so với xử lý chính.

**Không có ngưỡng N chung** mà trên đó Stream chắc chắn thắng hoặc thua. Ngưỡng phụ thuộc JVM, phần cứng, loại phần tử và công việc trên mỗi phần tử.

### 2.3. Chi phí thời gian khác chi phí tài nguyên

Hai cách có latency gần nhau vẫn có thể khác ở:

- **Allocated bytes/op**: bao nhiêu byte object mới trong một lần xử lý.
- **GC frequency/pause**: liệu số object trung gian gây nhiều lần thu gom hơn.
- **Peak live memory**: số dữ liệu phải giữ sống cùng lúc.
- **CPU usage**: sử dụng một core hay nhiều core; nếu nhiều hơn thì còn tài nguyên phục vụ request khác không.
- **Cache locality**: đọc bộ nhớ liên tục hay phải lần theo object rời rạc.

Một tối ưu giảm latency đơn lẻ bằng cách dùng nhiều core có thể **giảm throughput toàn hệ thống** nếu server đang phục vụ nhiều request đồng thời.

## 3. Pipeline Stream không tự tạo một List sau mỗi bước

Một quan niệm phổ biến nhưng sai: mỗi filter và map tự động tạo ra một danh sách trung gian rồi bước sau lại duyệt danh sách ấy.

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> normalized = names.stream()
    .filter(name -> name != null)
    .map(String::trim)
    .filter(name -> !name.isEmpty())
    .map(String::toUpperCase)
    .collect(Collectors.toList());
~~~

Với **intermediate operations stateless** như map và filter, Stream pipeline thường hoạt động **lười (lazy)** và có thể **fuse** xử lý: một phần tử đi qua các bước cho tới terminal operation, thay vì mỗi bước đều materialize một List.

~~~text
Phần tử A:
  filter -> map -> filter -> map -> collector
Phần tử B:
  filter -> map -> filter -> map -> collector
...
~~~

Điều đó **không có nghĩa zero allocation**. Trong ví dụ, trim() hoặc toUpperCase() có thể tạo String mới theo nội dung/JDK; collect cần vùng chứa kết quả; lambda pipeline cũng có chi phí khởi tạo/dispatch tùy tối ưu. Nhưng nói “4 bước Stream nghĩa là 4 list trung gian” là không đúng với pipeline trên.

### 3.1. Laziness nghĩa là chưa làm việc khi chưa có terminal

~~~java
java.util.stream.Stream<Integer> pipeline =
    java.util.stream.Stream.of(1, 2, 3)
        .map(n -> n * 2);

// Chưa có terminal operation: map chưa phải tạo ba kết quả.
long count = pipeline.count();
~~~

Ở Java 8, pipeline thường được đánh giá khi terminal được gọi; từ những JDK về sau có tối ưu cho phép count không thực thi map nếu có thể suy ra kích thước. Không được đặt side effect bắt buộc trong map rồi kỳ vọng count luôn gọi callback; quan hệ “lười” không đồng nghĩa “đúng một lần mỗi phần tử”.

### 3.2. Materialization do bạn yêu cầu thật sự có chi phí

~~~java
List<String> intermediate = names.stream()
    .filter(name -> name.startsWith("A"))
    .collect(Collectors.toList());

List<String> result = intermediate.stream()
    .map(String::toLowerCase)
    .collect(Collectors.toList());
~~~

Ở đây có **hai terminal collect**, do đó tạo một List trung gian thật sự. Nếu không cần tái sử dụng intermediate, có thể hợp thành thành một pipeline:

~~~java
List<String> result = names.stream()
    .filter(name -> name.startsWith("A"))
    .map(String::toLowerCase)
    .collect(Collectors.toList());
~~~

Nhưng nếu intermediate được dùng cho nhiều mục đích, cache nó **có thể giảm tính toán lặp**. Không có quy tắc “không bao giờ materialize”; cần xem dữ liệu và mục tiêu.

### 3.3. Chia pipeline nhiều lần có thể lặp duyệt nguồn

~~~java
long eligibleCount = orders.stream()
    .filter(Order::isEligible)
    .count();

long totalMinor = orders.stream()
    .filter(Order::isEligible)
    .mapToLong(Order::getAmountMinor)
    .sum();
~~~

Nếu isEligible đắt hoặc danh sách rất lớn, đây có thể là **hai lần duyệt**. Có thể gom trong **một vòng lặp** hoặc **một collector tổng hợp hai metric**, nhưng collector tùy chỉnh có trạng thái/combiner cần được thiết kế đúng, đặc biệt nếu chạy song song.

Trong ví dụ trên Order là kiểu miền giả định có các phương thức đã mô tả, không phải class được khai báo trong đoạn code.

## 4. Vòng lặp và Stream có thể có chi phí runtime khác nhau

### 4.1. Vòng lặp đơn giản trên mảng nguyên thủy

~~~java
static long sumPositiveLoop(int[] numbers) {
    long sum = 0L;
    for (int value : numbers) {
        if (value > 0) {
            sum += value;
        }
    }
    return sum;
}
~~~

Đường truy cập bộ nhớ và vòng lặp rất rõ: đọc int từ mảng, kiểm tra điều kiện, cộng vào long. JVM có thể tối ưu loop bằng các chiến lược như inlining, range-check elimination hoặc vectorization trong một số tình huống; không được khẳng định mọi loop đều được SIMD hóa.

### 4.2. Primitive IntStream

~~~java
import java.util.Arrays;

static long sumPositivePrimitiveStream(int[] numbers) {
    return Arrays.stream(numbers)
        .filter(value -> value > 0)
        .asLongStream()
        .sum();
}
~~~

Arrays.stream(int[]) trả **IntStream**, không phải Stream<Integer>. filter xử lý giá trị int nguyên thủy; asLongStream chuyển sang long mà không cần tạo Integer cho từng phần tử.

### 4.3. Boxed Stream

~~~java
import java.util.Arrays;

static long sumPositiveBoxedStream(int[] numbers) {
    return Arrays.stream(numbers)
        .boxed()
        .filter(value -> value > 0)
        .mapToLong(Integer::longValue)
        .sum();
}
~~~

boxed() đưa giá trị int vào ngữ cảnh **Integer object**. Điều này có thể tạo áp lực allocation và tăng indirection, dù JIT đôi khi loại bỏ một số object qua escape analysis. Đừng khẳng định **luôn có đúng một cấp phát Integer cho mỗi phần tử**: cache Integer và tối ưu JVM có thể làm khác. Điểm chắc chắn là **đường xử lý kiểu tham chiếu mang những rủi ro overhead không có ở IntStream nguyên thủy**.

### 4.4. Bảng so sánh một phép tổng

| Đường đi | Dữ liệu trung gian | Chi phí tiềm tàng | Lợi thế |
| --- | --- | --- | --- |
| For-each qua int[] | int, long | Branch/loop, truy cập mảng | Đơn giản, dễ tối ưu, không boxing |
| Arrays.stream(array).filter(...).asLongStream().sum() | Primitive stream | Pipeline/spliterator/callback | Diễn đạt phép lọc/tổng hợp rõ, không boxing từng int |
| Arrays.stream(array).boxed().filter(...).mapToLong(...).sum() | Integer ở đoạn giữa | Boxing, object/GC, thêm bước kiểu | Hữu ích khi bắt buộc dùng API generic |
| List<Integer>.stream().mapToLong(...).sum() | Integer đã có trong List | Đọc tham chiếu + unbox | Phù hợp khi nguồn vốn đã là List<Integer> |

Không so sánh phiên bản **mảng int[]** với một **List<Integer> được tạo ngay trong benchmark** rồi kết luận overhead chỉ do Stream. Khi đổi loại nguồn, bạn đang thay **cấu trúc dữ liệu và chi phí chuẩn bị**, không chỉ thay API duyệt.

### 4.5. Lambda có tạo object mỗi lần gọi không?

~~~java
int threshold = 100;
long count = Arrays.stream(numbers)
    .filter(n -> n >= threshold)
    .count();
~~~

Một lambda không capture và một lambda capture giá trị có thể được triển khai/khởi tạo khác nhau. JVM có nhiều tối ưu như inlining hoặc tái sử dụng đối tượng hàm; **không thể suy từ cú pháp có dấu mũi tên ra số lượng object thật được cấp phát**. Đo allocation bằng profiler/JMH thay vì giả định.

## 5. Short-circuit và tần suất chọn lọc quyết định lượng công việc

**Đánh giá lười** và **short-circuit** có thể làm vòng lặp và Stream đều tránh duyệt hết nguồn. Nhưng **đặt toán tử ở đâu** và **đầu vào phân bố thế nào** ảnh hưởng lớn đến số callback thật sự phải chạy.

### 5.1. Tìm phần tử đầu tiên: break và findFirst

~~~java
import java.util.List;
import java.util.Optional;

static String findFirstMatchLoop(List<String> names) {
    for (String name : names) {
        if (name.startsWith("VIP-")) {
            return name;
        }
    }
    return null; // Quy ước cụ thể của phiên bản loop.
}

static Optional<String> findFirstMatchStream(List<String> names) {
    return names.stream()
        .filter(name -> name.startsWith("VIP-"))
        .findFirst();
}
~~~

Hai API trả **khác kiểu biểu diễn khi không tìm thấy** (null so với Optional.empty), nhưng có thể biểu diễn cùng ngữ nghĩa nghiệp vụ. Nếu đem benchmark, cần chuẩn hóa đầu ra hoặc so sánh kết quả đã chuyển đổi để tránh lệch công việc.

Với 1 triệu bản ghi:

- Nếu bản ghi đầu tiên đã phù hợp, cả hai **có thể dừng rất sớm**.
- Nếu không bản ghi nào phù hợp, cả hai **thường phải kiểm tra toàn bộ**.
- Nếu bản ghi phù hợp nằm khoảng cuối nguồn, lợi ích short-circuit có thể nhỏ.

Không chỉ **N**, mà **phân bố dữ liệu và vị trí phần tử phù hợp** quyết định chi phí.

### 5.2. anyMatch, allMatch, noneMatch và limit

~~~java
boolean hasNegative = java.util.Arrays.stream(numbers)
    .anyMatch(n -> n < 0);

long firstTenPositive = java.util.Arrays.stream(numbers)
    .filter(n -> n > 0)
    .limit(10)
    .asLongStream()
    .sum();
~~~

anyMatch có thể dừng khi tìm được một phần tử âm. Pipeline thứ hai tính **tổng của tối đa mười số dương đầu tiên**, không phải tổng của mười phần tử nguồn đầu tiên. Nếu dữ liệu có rất ít số dương, vẫn phải đọc nhiều phần tử mới đạt limit.

**Không thể thay đổi thứ tự filter và limit tùy tiện**:

~~~java
// A: lấy tối đa 10 số dương đầu tiên.
Arrays.stream(numbers).filter(n -> n > 0).limit(10);

// B: chỉ xét 10 số đầu của nguồn, rồi bỏ số không dương.
Arrays.stream(numbers).limit(10).filter(n -> n > 0);
~~~

Hai pipeline có **ngữ nghĩa khác nhau**, nên không được so tốc độ rồi coi là cùng thuật toán.

### 5.3. Thứ tự filter và phép biến đổi đắt tiền

Giả sử việc tính điểm rủi ro cho một Order tốn CPU. Nếu điều kiện sơ cấp rất rẻ và có thể loại bỏ nhiều đơn:

~~~java
long risky = orders.stream()
    .filter(order -> order.isActive())
    .mapToLong(order -> expensiveRiskScore(order))
    .filter(score -> score > 1000L)
    .count();
~~~

Mã trên giả định **Order** và expensiveRiskScore thuộc ứng dụng. Với dữ liệu có nhiều Order không active, filter trước giúp tránh nhiều lần tính score. Nhưng nếu phép filter phải thực thi sau khi tính score vì có phụ thuộc logic, không thể chỉ đổi vị trí vì hiệu năng.

**Tỷ lệ chọn lọc (selectivity)** là thông số cần ghi lại trong benchmark: 1%, 50% hay 99% phần tử vượt qua một điều kiện thường tạo những hành vi runtime rất khác nhau.

### 5.4. Mọi short-circuit đều có đặc điểm khi chạy song song

Trong parallelStream, nhiều phân vùng có thể đang xử lý trước khi tín hiệu dừng được lan truyền. Với findFirst trên nguồn có encounter order, runtime còn phải bảo đảm “đầu tiên theo thứ tự nguồn”; điều đó có thể đắt hơn findAny khi thứ tự không quan trọng.

Không được suy từ việc kết quả đúng ra **số lần predicate luôn bằng đúng vị trí phần tử cần tìm** trong thực thi song song. Đặc biệt, không đặt logic phải chạy đúng một lần trên mỗi phần tử trong predicate.

## 6. Toán tử stateful: nơi chi phí bộ nhớ và sắp xếp xuất hiện

Một pipeline có thể không tạo danh sách ở từng map, nhưng một số toán tử phải nhớ dữ liệu để trả kết quả đúng. **sorted**, **distinct**, **skip/limit** trong một số ngữ cảnh ordered parallel và những collector phân nhóm là các điểm cần phân tích.

### 6.1. sorted: sắp xếp toàn bộ có thể chiếm ưu thế

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> sorted = names.stream()
    .map(String::trim)
    .sorted()
    .collect(Collectors.toList());
~~~

Với nguồn hữu hạn có n phần tử, sorting thường có chi phí bậc **O(n log n)** so sánh (với các giả định thông thường) và cần trạng thái chứa dữ liệu để sắp xếp. Chi phí Stream overhead có thể chỉ là phần nhỏ so với **so sánh chuỗi dài, cấp phát và sắp xếp**.

Nếu nghiệp vụ chỉ cần **phần tử nhỏ nhất**, việc sort toàn bộ rồi lấy đầu thường thừa:

~~~java
java.util.Optional<String> smallest = names.stream()
    .min(String::compareTo);
~~~

min tính một giá trị tổng hợp mà không cần duy trì danh sách đã được sắp thứ tự; khác biệt thuật toán mới là điểm tối ưu lớn.

### 6.2. distinct: cần theo dõi những giá trị đã thấy

~~~java
List<String> unique = names.stream()
    .distinct()
    .collect(Collectors.toList());
~~~

distinct thường cần một cấu trúc nhớ phần tử đã xuất hiện; với n giá trị gần như đều khác nhau, bộ nhớ cho trạng thái distinct có thể tăng theo số phần tử. Việc so sánh equals/hashCode của object cũng có chi phí. Nếu khóa đã được chuẩn hóa và chỉ cần biết **có trùng hay không**, có thể chọn Set hoặc một phép kiểm tra chuyên biệt mà không cần tạo List distinct.

Với **parallel stream có encounter order**, distinct phải giữ tính ổn định theo thứ tự đầu vào khi cần, nên có thể có rào cản và chi phí đáng kể. Nếu kết quả không quan trọng thứ tự, **unordered()** có thể mở cơ hội tối ưu, nhưng chỉ được dùng khi domain chấp nhận bỏ ràng buộc thứ tự.

### 6.3. groupingBy: nhiều đối tượng, nhiều khóa và chi phí hợp nhất

~~~java
import java.util.Map;
import java.util.List;
import java.util.stream.Collectors;

Map<String, Long> counts = events.stream()
    .collect(Collectors.groupingBy(
        Event::getCategory,
        Collectors.counting()
    ));
~~~

Giả định Event là kiểu domain có getCategory. Kết quả tạo Map, vùng lưu khóa, số đếm và các đối tượng liên quan. Chi phí phụ thuộc:

- **Số phần tử** và **số nhóm khác nhau**.
- Chi phí tính hashCode, equals, cấp phát key nếu classifier tạo key mới.
- Chi phí **merge nhiều Map** nếu dùng parallel groupingBy.
- Trạng thái result cần sống bao lâu và có được giải phóng nhanh không.

**groupingByConcurrent** có thể thay đổi đặc tính đồng thời/thứ tự nhưng không mặc nhiên nhanh hơn, đặc biệt khi có **ít key và tranh chấp tập trung**.

### 6.4. Bảng nhận diện trạng thái trung gian

| Pipeline | Trạng thái trung gian có thể cần | Cảnh báo chính |
| --- | --- | --- |
| map/filter stateless + sum | Tích lũy tổng, pipeline | Callback và primitive/boxing |
| filter + collect(toList) | Danh sách kết quả | Số phần tử giữ lại và capacity |
| sorted + collect | Vùng lưu để sort và danh sách kết quả | O(n log n), peak memory |
| distinct + count | Trạng thái nhận diện trùng | Hash/equality, số giá trị khác nhau |
| groupingBy + counting | Map theo khóa và số đếm | Nhiều nhóm, merge/map allocation |
| joining | Bộ đệm chuỗi kết quả | Độ dài đầu ra, mở rộng buffer |
| limit trên ordered parallel | Phụ thuộc vị trí/ordering | Phối hợp nhánh, cắt sớm |

### 6.5. Khác biệt giữa tính toán luồng và tải toàn bộ dữ liệu

Nếu dữ liệu đến từ **file, socket, cursor hoặc API**, chi phí có thể bị I/O chi phối. Dùng stream trên một collection **đã nạp toàn bộ vào RAM** và xử lý file **đọc theo dòng** là hai bài toán khác.

Một pipeline duyệt file theo dòng có thể giúp tránh load toàn bộ file, nhưng file stream cần **đóng tài nguyên**; ví dụ dùng try-with-resources:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countWarnings(Path path) throws java.io.IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> line.contains("WARN")).count();
    }
}
~~~

Khi đo, phân biệt **thời gian đọc/giải mã tệp** và **thời gian filter/đếm**, và đừng so với vòng lặp trên dữ liệu đã cache trong RAM như thể hai trường hợp tương đương.

## 7. Cấu trúc dữ liệu và locality thường quan trọng hơn cú pháp

### 7.1. int[] và List<Integer> là hai kiểu bộ nhớ khác nhau

Một mảng **int[]** lưu các giá trị int liên tục trong một vùng mảng. Một **ArrayList<Integer>** lưu một mảng **tham chiếu** trỏ tới các object Integer (một số Integer có thể được chia sẻ/cached). Truy cập dữ liệu từ danh sách object có thể gây **indirection** và kém locality hơn, dù phần tử đã được cấp phát sẵn trước benchmark.

~~~text
int[]:
[11][22][33][44]  (giá trị nguyên thủy)

ArrayList<Integer>:
[ref1][ref2][ref3][ref4] -> Integer objects
~~~

Vì vậy, một khảo sát **Stream<int> vs for<int>** không thể suy trực tiếp sang **Stream<Order> vs for<Order>**. Khi bản ghi Order là object lớn, chi phí truy cập field, cache và bộ nhớ có thể chi phối hơn chi phí Stream.

### 7.2. ArrayList và LinkedList

~~~java
import java.util.ArrayList;
import java.util.LinkedList;
import java.util.List;

List<Integer> arrayList = new ArrayList<>();
List<Integer> linkedList = new LinkedList<>();
~~~

ArrayList có truy cập theo chỉ số thường O(1); LinkedList cần đi qua các node với get(i) thường O(n). Một vòng lặp viết sai kiểu:

~~~java
for (int i = 0; i < linkedList.size(); i++) {
    Integer value = linkedList.get(i);
    // Xử lý.
}
~~~

có thể thành **O(n²)** với LinkedList. Phiên bản dùng **for-each/Iterator** hoặc **stream()** có thể duyệt tuyến tính và tránh vấn đề này. Kết luận “Stream nhanh hơn for” trong thí nghiệm ấy thực chất là “duyệt tuần tự tốt hơn truy cập chỉ số lặp trên LinkedList”.

### 7.3. Khả năng chia nguồn khi chạy song song

Stream dùng **Spliterator** để duyệt và phân chia dữ liệu. Spliterator của mảng/ArrayList thường thuận lợi cho chia theo vùng, trong khi nguồn khó tách hoặc có chi phí duyệt đặc thù có thể giảm lợi ích song song. Java không cam kết mọi nguồn và mọi Spliterator đều có cùng hiệu năng.

### 7.4. Thay object layout để tối ưu không phải việc miễn phí

Biến toàn bộ domain model thành mảng primitive có thể tiết kiệm object overhead nhưng làm giảm tính dễ đọc và tính an toàn kiểu. Một thiết kế hợp lý đôi khi có **immutable value object ở API** nhưng xử lý **buffer primitive cục bộ** trong điểm nóng CPU rồi dựng kết quả domain ở biên. Điều này vẫn phù hợp tư duy FP: không rò trạng thái mutable ra ngoài phạm vi được sở hữu.

### 7.5. Phân bố giá trị quyết định branch và cache

Cùng một mảng có một triệu phần tử nhưng:

- Dữ liệu toàn âm làm predicate **value > 0** luôn false.
- Dữ liệu toàn dương làm predicate luôn true.
- Dữ liệu ngẫu nhiên có tỷ lệ gần 50/50 làm điều kiện ít dễ đoán hơn.

Branch prediction và số phép cộng được thực hiện thay đổi. Để benchmark có giá trị, nên **thử nhiều tỷ lệ và phân bố giống sản xuất**, không chỉ sinh tất cả phần tử bằng một giá trị.

## 8. Allocation và GC: đếm object sống, không chỉ nhìn số lambda

### 8.1. Những nguồn cấp phát thường gặp

Một phép thu thập có thể cấp phát vì:

1. **Container đầu ra** như ArrayList, HashMap, Set hoặc StringBuilder.
2. **Object mới trong map**, ví dụ tạo DTO cho mỗi phần tử.
3. **Boxing** từ int/long/double sang wrapper.
4. **Dữ liệu trạng thái** cho distinct, sorted hoặc groupingBy.
5. **Phân vùng/combiner** khi chạy parallel.
6. **Dữ liệu nguồn** đã được dựng trước hoặc dựng trong quá trình xử lý.

Mỗi loại cần được tách khi phân tích profiler. Ví dụ Stream<Order> với map(Order::toDto) và collect(toList) tạo DTO đầu ra nếu toDto tạo object mới: một vòng for muốn trả **cùng danh sách DTO** cũng phải tạo DTO đó. Không được tính toàn bộ chi phí DTO là “overhead riêng của Stream”.

### 8.2. Tạo danh sách kết quả công bằng

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

static List<Integer> evenLoop(List<Integer> source) {
    List<Integer> result = new ArrayList<>();
    for (Integer value : source) {
        if (value % 2 == 0) {
            result.add(value);
        }
    }
    return result;
}

static List<Integer> evenStream(List<Integer> source) {
    return source.stream()
        .filter(value -> value % 2 == 0)
        .collect(Collectors.toList());
}
~~~

Cả hai cần một danh sách chứa các phần tử được chọn. Collector chuẩn không cam kết class chính xác, khả năng sửa đổi hay thread safety của List được trả về; còn phiên bản loop công khai ArrayList. Nếu nghiệp vụ phụ thuộc những đặc tính đó, phải chọn API/hợp đồng kết quả rõ ràng trước khi benchmark.

### 8.3. Pre-size có thể tiết kiệm mở rộng capacity

~~~java
List<Integer> result = new ArrayList<>(source.size());
for (Integer value : source) {
    if (value % 2 == 0) {
        result.add(value);
    }
}
~~~

Pre-size theo size của source có thể giảm chi phí mở rộng mảng bên trong, **nhưng tăng bộ nhớ giữ chỗ** nếu số phần tử được chọn rất ít. Với source một triệu phần tử và tỷ lệ chọn 1%, capacity một triệu có thể lãng phí. Phải so sánh bằng những case đại diện; mặc định pre-size tối đa không luôn tốt.

### 8.4. Bất biến không buộc tạo object ở mọi vòng lặp

~~~java
static long totalMinorUnits(List<Long> amounts) {
    long sum = 0L; // Biến mutable cục bộ, không bị chia sẻ.
    for (Long amount : amounts) {
        sum = Math.addExact(sum, amount);
    }
    return sum;
}
~~~

Biến sum thay đổi **bên trong hàm** nhưng hàm có thể vẫn **thuần túy về mặt quan sát** nếu chỉ phụ thuộc input không đổi, không thay đổi nguồn, không có I/O và mọi lỗi có tính xác định. FP không cấm mọi biến cục bộ mutable trong implementation; trọng tâm là **hợp đồng bên ngoài không gây side effect**.

### 8.5. Peak memory khác tổng allocated bytes

Một pipeline streaming có thể cấp phát một số object ngắn hạn nhưng giữ **rất ít object sống cùng lúc**. Ngược lại, một bước sorted có thể giữ hàng triệu phần tử đến khi sắp xếp xong. GC và peak memory phụ thuộc **thời gian sống** và đồ thị tham chiếu, không chỉ số lần cấp phát mới.

Với workload có giới hạn heap, hãy xem:

- **Throughput** khi GC hoạt động thường xuyên.
- **Allocation rate**, object lifetime và số bản sao trung gian.
- **Peak retained heap** khi xử lý lô lớn.
- **Latency outlier** của request chịu pause hoặc contention.

JMH có thể đo allocation với profiler GC của JMH trong môi trường được cấu hình phù hợp; production profiler/JFR cũng có thể cung cấp góc nhìn khác. Không suy ra kích thước object từ một cú pháp cụ thể mà không xét layout JVM.

## 9. Song song: chia tác vụ có chi phí, gộp kết quả cũng có chi phí

**parallelStream()** là một công cụ để một số phép duyệt/thu thập tận dụng nhiều luồng thực thi. Nó không tự là tối ưu phù hợp cho mọi kích thước và mọi nguồn.

### 9.1. Mô hình chi phí định tính

~~~text
Sequential:
  đọc N phần tử + tính toán + ghi kết quả

Parallel:
  tạo/chia tác vụ
  + tính toán trên nhiều phân vùng
  + phối hợp và hợp nhất
  + xử lý thứ tự/đồng bộ nếu cần
~~~

Nếu **tính toán rất nhẹ**, chi phí chia/gộp có thể chiếm ưu thế. Nếu mỗi phần tử tốn nhiều CPU và các phần tử độc lập, song song có thể hữu ích khi có CPU core và bộ nhớ đủ.

### 9.2. Ví dụ cùng phép tổng với nhiều chế độ

~~~java
import java.util.Arrays;

static long sequential(int[] data) {
    return Arrays.stream(data).asLongStream().sum();
}

static long parallel(int[] data) {
    return Arrays.stream(data)
        .parallel()
        .asLongStream()
        .sum();
}
~~~

Cả hai dùng cùng nguồn int[] và phép cộng int chuyển sang long. Bật parallel có thể thêm chi phí tạo task/combiner. Với mảng nhỏ, thường không đáng; với mảng lớn cũng không chắc thắng nếu bị giới hạn băng thông bộ nhớ.

### 9.3. Memory bandwidth có thể là nút thắt

Một phép cộng tuyến tính có lượng tính toán rất ít so với số byte đọc. Sau khi một số core cùng quét mảng, **băng thông bộ nhớ** có thể đạt trần. Thêm core lúc ấy không làm dữ liệu đi từ RAM tới CPU nhanh hơn tương ứng. Vì vậy, speedup hiếm khi tăng tuyến tính không giới hạn theo số thread.

### 9.4. Parallel grouping có thể phải merge nhiều Map

~~~java
Map<String, Long> perCategory = records.parallelStream()
    .collect(Collectors.groupingBy(
        Record::getCategory,
        Collectors.counting()
    ));
~~~

Ví dụ giả định domain Record có getCategory. Mỗi phân vùng có thể tích lũy Map riêng rồi gộp; chi phí gộp có thể lớn nếu số key nhiều. **groupingByConcurrent** giảm hoặc thay kiểu gộp trong một số trường hợp nhưng có thể gặp contention nếu nhiều phần tử dồn vào ít key.

### 9.5. Đúng về mặt đại số là điều kiện để gộp được

Phép giảm song song cần identity, associativity và một cơ chế gộp tương thích với accumulator. Tổng số nguyên thông thường có đơn vị 0 và cộng có tính kết hợp theo mô hình thích hợp; nhưng **phép trừ không có tính kết hợp**:

~~~text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
~~~

Nếu nghiệp vụ cần **thứ tự tích lũy riêng**, không thể tùy tiện thay vòng lặp tuần tự bằng reduce song song. Với số thực dấu phẩy động, phép cộng có thể cho kết quả bitwise khác theo thứ tự nhóm do làm tròn; phải đặt chính sách độ chính xác.

### 9.6. Không dùng side effect chia sẻ làm bộ cộng

~~~java
long[] shared = {0L};

// Sai trong parallelStream vì có race:
// Arrays.stream(numbers).parallel().forEach(n -> shared[0] += n);
~~~

Thay bằng asLongStream().sum() hoặc reduction đúng hợp đồng. **AtomicLong** làm phép cập nhật có tính nguyên tử nhưng vẫn có contention và callback stateful; nó không tự biến cách tiếp cận này thành lựa chọn tốt hơn reduction cục bộ.

### 9.7. Chạy song song với blocking I/O là một quyết định riêng

Nếu mapper gọi HTTP hoặc database, parallelStream dùng cơ chế task pool không tự cấp **timeout, cancellation, rate limit hoặc bulkhead** phù hợp. Một executor riêng, client async và giới hạn concurrency có thể dễ kiểm soát hơn. Chuyển từ stream() sang parallel() mà không xem downstream I/O có thể làm cạn connection pool.

### 9.8. Đo tổng hệ thống, không chỉ một tác vụ cô lập

Một request sử dụng toàn bộ core có thể hoàn tất sớm hơn, nhưng nếu server đang có hàng trăm request, tổng CPU/GC/context switch có thể tăng và p99 xấu đi. Quyết định bật parallel cần đo **under representative concurrency**, không chỉ một tác vụ đứng một mình.

## 10. JIT, inlining và tối ưu runtime: đừng đo code lạnh

JVM không thực thi Java giống hệt một cách từ lần gọi đầu đến lần gọi thứ một triệu. **Interpreter, profiling, JIT compilation, inlining, escape analysis và GC** làm kết quả microbenchmark phụ thuộc lịch thực thi.

### 10.1. Warm-up có ý nghĩa

Một benchmark chỉ chạy một lần bằng System.nanoTime có thể đo cả chi phí nạp class, compile JIT, khởi tạo dữ liệu và độ trễ ngoài ý muốn. Những lần chạy sau có thể khác. Cần warm-up nhiều lần cho cả hai phương án theo quy trình nhất quán.

### 10.2. Inlining có thể làm overhead callback nhỏ hơn

Nếu callback đơn giản được JIT inline, biên gọi hàm có thể bị tối ưu đáng kể. Nhưng các trường hợp đa hình phức tạp, callback không ổn định hoặc code lớn có thể khó tối ưu hơn. Không nên nói **Stream callback luôn là lời gọi ảo đắt** hoặc **JIT luôn biến Stream thành vòng for tối ưu**: cả hai đều là khái quát quá mức.

### 10.3. Escape analysis có giới hạn

JVM đôi khi loại bỏ cấp phát cho object không thoát ra ngoài vùng phân tích. Nhưng không có cam kết JVM luôn loại bỏ wrapper hoặc các container Stream; khi object được giữ trong List kết quả, đi qua interface phức tạp hoặc thoát khỏi hàm, khả năng tối ưu có thể thay đổi.

### 10.4. Cùng mã nguồn, khác phiên bản JDK có thể khác hiệu năng

Runtime, compiler, API optimization, GC mặc định và implementation của các collector đã thay đổi qua nhiều JDK. Benchmark trên Java 8 không tự chứng minh kết quả trên Java 17, 21 hoặc phiên bản chạy production. **Ghi rõ JDK vendor, version, flags** khi đo.

### 10.5. JIT có thể loại bỏ việc tính kết quả không dùng

~~~java
// Benchmark không có consumer kết quả có thể bị tối ưu quá mức:
// for (...) { calculate(); } // Không dùng kết quả.
~~~

Nếu công việc không có tác dụng phụ quan sát được và kết quả bị bỏ, compiler có thể hợp pháp loại bỏ một phần tính toán. Điều đó không phản ánh chi phí thực của request cần trả kết quả. Cần dùng **JMH** với phương thức benchmark trả kết quả hoặc Blackhole để kết quả được tiêu thụ.

## 11. Thiết kế microbenchmark bằng JMH

**JMH (Java Microbenchmark Harness)** là công cụ chuyên dụng cho các phép đo nhỏ trên JVM. Nó giúp tổ chức **warm-up, measurement, forks, state setup, tiêu thụ kết quả và thống kê**, giảm các sai lầm khi tự dùng một vòng lặp đo thời gian.

### 11.1. Điều cần so sánh

Một bộ thử có ích cho bài này gồm bốn phiên bản **cùng lọc số dương và tính tổng long**:

1. **Vòng for** duyệt int[].
2. **IntStream** với filter, asLongStream và sum.
3. **Boxed Stream<Integer>** với boxed, filter, mapToLong và sum.
4. **Parallel IntStream** với cùng điều kiện và phép tổng.

Để làm rõ ảnh hưởng dữ liệu, đổi **N** (kích thước mảng) và **tỷ lệ phần tử được chọn**, nhưng giữ giống nhau **nội dung đầu vào** giữa bốn phương án của cùng một case.

### 11.2. Code mẫu JMH

Đoạn dưới dùng API JMH; nó **không thể được biên dịch chỉ bằng JDK nếu chưa thêm dependency JMH và annotation processor hoặc project mẫu JMH**. Đặt trong class **StreamVsLoopBenchmark.java** của một project JMH được thiết lập đúng.

~~~java
import java.util.Arrays;
import java.util.Random;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3, time = 1)
@Measurement(iterations = 5, time = 1)
@Fork(2)
public class StreamVsLoopBenchmark {
    @Param({"100", "10000", "1000000"})
    public int size;

    @Param({"10", "50", "90"})
    public int percentPositive;

    private int[] values;

    @Setup(Level.Trial)
    public void setUp() {
        Random random = new Random(123456789L);
        values = new int[size];
        for (int i = 0; i < size; i++) {
            // Tránh giá trị 0: kiểm soát tỷ lệ số dương dự kiến.
            int magnitude = random.nextInt(10000) + 1;
            boolean positive =
                random.nextInt(100) < percentPositive;
            values[i] = positive ? magnitude : -magnitude;
        }
    }

    @Benchmark
    public long loop() {
        long result = 0L;
        for (int value : values) {
            if (value > 0) {
                result += value;
            }
        }
        return result;
    }

    @Benchmark
    public long primitiveStream() {
        return Arrays.stream(values)
            .filter(n -> n > 0)
            .asLongStream()
            .sum();
    }

    @Benchmark
    public long boxedStream() {
        return Arrays.stream(values)
            .boxed()
            .filter(n -> n > 0)
            .mapToLong(Integer::longValue)
            .sum();
    }

    @Benchmark
    public long parallelStream() {
        return Arrays.stream(values)
            .parallel()
            .filter(n -> n > 0)
            .asLongStream()
            .sum();
    }
}
~~~

Các phương thức **trả long** để JMH tiêu thụ kết quả theo cơ chế benchmark, tránh viết một phép tính mà kết quả bị bỏ. **Setup** tạo cùng một phân bố có seed cho mỗi tham số và không được đo như phần xử lý; đối tượng dữ liệu được tạo một lần mỗi trial của từng worker state.

### 11.3. Những điều cần hiểu trước khi chạy

- **@State(Scope.Thread)**: mỗi worker benchmark có state riêng; đối với thử nghiệm một thread, tránh cùng sửa nguồn dữ liệu.
- **@Param**: tạo nhiều trường hợp kích thước/tỷ lệ; ở đây có **3 × 3 = 9** cấu hình dữ liệu cho mỗi phương thức.
- **@Warmup**: cho JVM cơ hội profile/JIT trước giai đoạn đo.
- **@Measurement**: lấy nhiều lần đo; thống kê có độ phân tán.
- **@Fork**: khởi chạy tiến trình JVM mới để giảm ảnh hưởng giữa những lần chạy.
- **@BenchmarkMode(AverageTime)**: đo thời gian trung bình mỗi operation, không phải thông số p99 request thật.
- **@OutputTimeUnit**: đổi đơn vị hiển thị, không thay ngữ nghĩa phép thử.

Mặc dù dùng @State(Scope.Thread), **parallelStream vẫn có thể dùng common pool** và không bị cô lập hoàn toàn khỏi các thread/tác vụ khác trên hệ thống. Cần chạy trên máy đủ yên tĩnh, kiểm soát CPU quota và đánh giá riêng mức tải đồng thời.

### 11.4. Không nhầm thời gian trung bình và tốc độ toàn hệ thống

JMH AverageTime của một phép duyệt mảng trả lời câu hỏi tương đối hẹp. Nó không đo:

- **p99 latency** dưới tải API server thật.
- Tác động lên các service cùng dùng CPU/heap.
- Chi phí đọc network/database và serialize JSON.
- Dung lượng bộ nhớ giữ lâu sau khi hoàn tất.
- Việc warm cache ở production khác bộ dữ liệu cố định của benchmark.

Nếu cần đánh giá production, kết hợp **microbenchmark có kiểm soát** với **integration/load test** có dữ liệu đại diện.

### 11.5. JMH và profiler cho allocation

Trong cấu hình JMH thích hợp, profiler GC có thể cung cấp số byte được cấp phát trên operation và các chỉ số liên quan. Dùng dữ liệu ấy để kiểm tra giả thuyết rằng boxedStream tạo overhead; không suy từ tên phương thức mà khẳng định trước số byte/op.

Khi chạy kết quả, lưu lại **JDK, JVM flags, CPU, heap, GC, parameter size, tỷ lệ chọn lọc, số forks, warm-up và số mẫu**, vì thiếu những yếu tố đó người khác khó tái hiện. Một chiến thắng có giá trị chỉ khi nó lớn hơn biến động đo hoặc được kiểm chứng qua nhiều lần đo đáng tin cậy.

### 11.6. JMH không phải giấy phép dùng dữ liệu giả thiếu thực tế

Ví dụ trên dùng random seed để **tái lập phân bố**, không cố khẳng định phân bố ấy đại diện doanh thu hoặc sự kiện của hệ thống cụ thể. Để áp dụng thực tế, cần bổ sung bộ dữ liệu có:

- Kích thước theo phân vị thực (p50/p95/p99).
- Số nhóm/độ trùng key phù hợp.
- Chuỗi dài/ngắn, null hợp lệ, dữ liệu skewed.
- Vị trí phần tử trúng điều kiện short-circuit.
- Cấu trúc nguồn thật: array, ArrayList, LinkedList, batch từ database.

Không chạy benchmark bằng **dữ liệu production nhạy cảm** ngoài môi trường được phép; có thể dùng dữ liệu tổng hợp đã được tạo theo thống kê không nhận dạng cá nhân.

## 12. Chương trình Java 8 hoàn chỉnh: kiểm tra equivalence trước khi đo

Mục đích của chương trình dưới là **xác minh bốn cách triển khai trả cùng kết quả**, không phải đo benchmark. Nó dùng input có **số dương, âm, 0 và giá trị lớn hơn bộ nhớ cache Integer phổ biến**, giúp phát hiện sai khác khi thay đổi pipeline.

Đặt nội dung vào file **StreamCostCorrectnessDemo.java**. Đây là chương trình độc lập chỉ cần Java 8.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.OptionalInt;
import java.util.stream.Collectors;

public final class StreamCostCorrectnessDemo {
    static long sumPositiveLoop(int[] data) {
        long total = 0L;
        for (int value : data) {
            if (value > 0) {
                total += value;
            }
        }
        return total;
    }

    static long sumPositivePrimitive(int[] data) {
        return Arrays.stream(data)
            .filter(value -> value > 0)
            .asLongStream()
            .sum();
    }

    static long sumPositiveBoxed(int[] data) {
        return Arrays.stream(data)
            .boxed()
            .filter(value -> value > 0)
            .mapToLong(Integer::longValue)
            .sum();
    }

    static long sumPositiveParallel(int[] data) {
        return Arrays.stream(data)
            .parallel()
            .filter(value -> value > 0)
            .asLongStream()
            .sum();
    }

    static void verifySums(int[] data) {
        long expected = sumPositiveLoop(data);
        long primitive = sumPositivePrimitive(data);
        long boxed = sumPositiveBoxed(data);
        long parallel = sumPositiveParallel(data);

        if (expected != primitive ||
            expected != boxed ||
            expected != parallel) {
            throw new AssertionError(
                "Kết quả khác nhau: " + Arrays.toString(data)
            );
        }
    }

    static List<Integer> selectEvenLoop(List<Integer> values) {
        List<Integer> result = new ArrayList<>();
        for (Integer value : values) {
            if (value % 2 == 0) {
                result.add(value);
            }
        }
        return result;
    }

    static List<Integer> selectEvenStream(List<Integer> values) {
        return values.stream()
            .filter(value -> value % 2 == 0)
            .collect(Collectors.toList());
    }

    static OptionalInt firstNegative(int[] data) {
        return Arrays.stream(data)
            .filter(value -> value < 0)
            .findFirst();
    }

    public static void main(String[] args) {
        verifySums(new int[0]); // Empty input.
        verifySums(new int[] {0});
        verifySums(new int[] {7, -5, 0, 1500, 42});
        verifySums(new int[] {-1, -2, -3});
        verifySums(new int[] {1, 2, 3, 4, 5});
        verifySums(new int[] {
            Integer.MAX_VALUE, Integer.MAX_VALUE
        });

        List<Integer> values = Arrays.asList(
            7, 2, 0, -4, 9, 1500, 2
        );

        List<Integer> loop = selectEvenLoop(values);
        List<Integer> stream = selectEvenStream(values);

        if (!loop.equals(stream)) {
            throw new AssertionError("Filter không tương đương");
        }

        OptionalInt negative = firstNegative(
            new int[] {8, 3, -4, -7}
        );
        if (!negative.isPresent() ||
            negative.getAsInt() != -4) {
            throw new AssertionError("findFirst sai");
        }

        System.out.println("PASS: equivalent results");
        System.out.println("sum = " +
            sumPositiveLoop(
                new int[] {7, -5, 0, 1500, 42}
            )); // 1549
        System.out.println("even = " + stream);
    }
}
~~~

### 12.1. Vì sao kiểm tra kết quả trước khi benchmark?

Nếu một cách xử lý tình cờ bỏ qua 10% dữ liệu, nó có thể **nhanh hơn** chỉ vì làm ít việc hơn. Một thuật toán sai không được coi là tối ưu. Kiểm tra kết quả trên nhiều trường hợp (empty, âm, dương, trùng, kích thước lớn) là bước đầu để bảo đảm **chung một hợp đồng**.

Chương trình ở đây không chạy nhiều triệu phần tử và không đo CPU; nó chỉ minh họa **chứng cứ về kết quả đầu ra**. Công thức tổng nguyên trong ví dụ vẫn theo quy tắc cộng long thông thường; nếu có overflow long, cả hai cách có thể trả tổng không còn ý nghĩa nghiệp vụ, nên phải bổ sung chính sách số học.

### 12.2. Có thể dùng property-based testing để mở rộng độ phủ

Với cùng một mảng bất kỳ gồm các số nguyên trong một miền an toàn, kết quả của loop và primitive Stream phải bằng nhau nếu thuật toán và chính sách overflow tương đương. Ta có thể tạo nhiều mảng có seed cố định, so sánh bốn kết quả, và thử những phân bố phần tử khác nhau.

Property-based test giúp tìm lỗi do các giá trị biên, nhưng **không thay benchmark**; nó đo correctness, không đo latency/GC. Ngược lại, JMH đo hiệu năng không tự chứng minh correctness nếu bốn implementation không làm cùng việc.

### 12.3. Điểm tự kiểm tra về độ phức tạp

Tổng số dương là **O(n)** ở cả bốn cách nếu đều duyệt toàn bộ mảng. Không có cách nào biến việc đọc tất cả số dương trong mảng thành O(1) chỉ nhờ tên API. Việc tối ưu chủ yếu nằm ở **constant factors và phần cứng**, trừ khi thay đổi bài toán (ví dụ nguồn đã lưu sẵn tổng hợp và cho phép truy vấn kết quả O(1) sau chi phí cập nhật).

## 13. Các tình huống dữ liệu thực tế

### 13.1. API nhận danh sách chỉ khoảng vài chục sản phẩm

Một đơn hàng có trung bình 5–30 dòng, mỗi dòng chỉ cần nhân giá với số lượng và cộng tổng. Ưu tiên **mã dễ hiểu và đúng domain**. Vòng lặp nhỏ có thể rất hiệu quả; Stream với mapToLong/reduce cũng có thể đủ nhanh vì thời gian xử lý có thể bị HTTP, JSON và database chi phối.

Một vài microsecond chênh lệch trong phép tính chưa chắc có ý nghĩa khi tổng request phải đợi database vài chục millisecond. Đo độ trễ **end-to-end** trước khi tối ưu đường duyệt.

### 13.2. Bộ nhớ chứa vài triệu bản ghi số nguyên

Với dữ liệu int[] hàng triệu phần tử, mỗi phần tử chỉ filter và cộng, **loop hoặc primitive stream** là những ứng viên hợp lý để benchmark. Boxed Stream có thêm đường xử lý object; parallel stream có chi phí chia/gộp nhưng có thể tận dụng core nếu công việc đủ lớn.

Nguy cơ bottleneck ở đây là **memory bandwidth** và branch prediction, không nhất thiết là số dòng Java. Đo trên kích thước thực với mảng vừa đủ lớn để đại diện cache/memory của production.

### 13.3. Báo cáo nhóm doanh thu theo nhiều khóa

~~~java
Map<String, Long> totalByRegion = orders.stream()
    .collect(Collectors.groupingBy(
        Order::getRegion,
        Collectors.summingLong(Order::getAmountMinor)
    ));
~~~

Một vòng for + HashMap cũng phải tính key, lookup, gộp số tiền và giữ Map đầu ra. Khi so sánh, đừng quên **số nhóm khác nhau**, skew tập trung vào một số key, null key, và chính sách tràn số. Thực hiện **groupingByConcurrent** chỉ hợp lệ khi các yêu cầu về thứ tự và collector downstream cho phép; phải đo contention thật.

Với dữ liệu đang nằm trong database, đôi khi **GROUP BY ngay trong database** hiệu quả hơn nạp toàn bộ hàng triệu bản ghi qua network rồi nhóm bằng Stream/vòng lặp. Đây là tối ưu **vị trí tính toán**, không liên quan đặc biệt tới cú pháp Stream.

### 13.4. Tìm một bản ghi có điều kiện

Một dịch vụ tìm **lần đăng nhập thất bại gần nhất** không nhất thiết phải sorted tất cả event. Nếu dữ liệu đã ordered theo thời gian hoặc có index thích hợp, có thể dùng short-circuit hay truy vấn index. Một pipeline sort toàn bộ chỉ để lấy một phần tử thường lãng phí.

Nếu thứ tự nguồn không đúng ý nghĩa “gần nhất”, dùng findFirst mà không sắp xếp hoặc không dựa index có thể sai kết quả. **Chọn thuật toán đúng trước**, sau đó mới so vòng lặp và Stream.

### 13.5. Chuyển đổi danh sách object lớn sang DTO

~~~java
List<OrderDto> dtos = orders.stream()
    .map(OrderDto::fromOrder)
    .collect(Collectors.toList());
~~~

Nếu một DTO mới được tạo cho mỗi Order, **đa phần allocation có thể xuất phát từ chính DTO**, là phần đầu ra nghiệp vụ bắt buộc. Viết vòng for cũng phải tạo chúng. Đo hiệu năng hợp lý cần tách **cost of mapping** và **cost of traversal** bằng các benchmark tương ứng.

### 13.6. Phân trang theo offset và dữ liệu rất lớn

~~~java
List<Order> page = orders.stream()
    .skip(offset)
    .limit(pageSize)
    .collect(Collectors.toList());
~~~

Trên collection đã ở bộ nhớ, skip có thể cần duyệt qua phần đầu hoặc dùng tối ưu đặc thù nguồn. Nhưng nếu tổng dữ liệu nằm ở database, nạp hết vào Java rồi skip có thể thừa network/memory so với truy vấn **LIMIT/OFFSET hoặc keyset pagination** phù hợp.

Với offset rất lớn trên database, keyset pagination có thể hiệu quả hơn trong một số thiết kế index và thứ tự; không có giải pháp duy nhất cho mọi hệ thống. Đừng lấy benchmark Java trên List để quyết định chiến lược truy vấn database.

### 13.7. Xử lý log file theo luồng

Dữ liệu log có thể lớn hơn RAM. Dùng Files.lines trong try-with-resources để đọc theo dòng có thể tiết kiệm peak memory so với đọc tất cả vào List. Nhưng phép **sorted/collect(toList)** trên toàn bộ luồng có thể buộc materialize nhiều dữ liệu, xóa mất lợi ích stream từng phần.

So sánh với vòng lặp BufferedReader cũng hợp lệ nếu **cả hai cùng đọc, giải mã và xử lý một nguồn**. Cần thống kê cả I/O cache của hệ điều hành và các trường hợp file cold/hot nếu điều đó quan trọng.

### 13.8. Mối quan hệ O(n²) ẩn trong Stream

~~~java
// Với mỗi Order, duyệt tất cả Customer để tìm ID tương ứng:
List<String> joined = orders.stream()
    .map(order -> customers.stream()
        .filter(customer ->
            customer.getId().equals(order.getCustomerId()))
        .findFirst()
        .map(Customer::getName)
        .orElse("unknown"))
    .collect(Collectors.toList());
~~~

Nếu có n orders và m customers, code này có thể có chi phí **O(n × m)** trong trường hợp xấu. Đổi cú pháp thành hai vòng lặp lồng **không tự cải thiện**. Nếu customer ID là unique và lookup thường xuyên, tạo **Map<ID, Customer>** trước rồi thực hiện lookup theo khóa có thể giảm chi phí kỳ vọng xuống O(n + m) (giả định hash tốt), đổi lại bộ nhớ index.

Đây là ví dụ cho thấy **tối ưu thuật toán và cấu trúc dữ liệu có thể quan trọng hơn tranh luận Stream vs for**.

## 14. Những lỗi benchmark và anti-pattern thường gặp

### 14.1. So sánh hai công việc khác nhau

~~~java
// Không công bằng:
// Loop chỉ đếm, Stream vừa sorted vừa collect.
int count = 0;
for (int value : numbers) {
    if (value > 0) count++;
}

long streamCount = Arrays.stream(numbers)
    .filter(value -> value > 0)
    .sorted()
    .count();
~~~

Hai đoạn có thể cùng trả số phần tử nhưng Stream đã thêm bước sorted **không cần thiết**. So sánh này không chứng minh Stream chậm; nó chứng minh **một thuật toán có thêm công việc có thể đắt hơn**.

Và ở một số JDK, phép count trên pipeline sized với sorted không thay đổi số phần tử có thể được tối ưu theo cách đặc thù, nên **số lần comparator hoặc mapper thực thi cũng không được suy ra từ code**. Muốn đo chi phí sorted, hãy dùng terminal thực sự cần thứ tự, chẳng hạn collect(toList).

### 14.2. Dựng dữ liệu ngay bên trong phép đo

~~~java
// Không phải chỉ đo chi phí duyệt:
// for (int repeat = 0; repeat < runs; repeat++) {
//     List<Integer> values = new ArrayList<>();
//     for (...) values.add(...);
//     values.stream().mapToLong(...).sum();
// }
~~~

Đoạn này còn đo cấp phát List, Integer, random generator và GC. Nếu mục tiêu là **chi phí duyệt dữ liệu đã có**, hãy tạo input trong setup và tái sử dụng ở các phương án. Nếu yêu cầu nghiệp vụ thực sự bao gồm cả **parse và nạp dữ liệu**, phải có benchmark khác đo toàn bộ đường đi end-to-end.

### 14.3. Không giữ kết quả hoặc không tiêu thụ đúng

~~~java
// Có nguy cơ JIT loại bỏ phần tính toán không quan sát được:
// for (int i = 0; i < iterations; i++) {
//     Arrays.stream(data).filter(x -> x > 0).sum();
// }
~~~

JMH xử lý bằng return value hoặc Blackhole trong phương thức @Benchmark. Đừng tự ngăn tối ưu bằng cách in System.out trong vòng lặp: chi phí console I/O có thể **lấn át hoàn toàn** chi phí pipeline.

### 14.4. Đo riêng một lần System.nanoTime

~~~java
long start = System.nanoTime();
long total = Arrays.stream(data).asLongStream().sum();
long elapsed = System.nanoTime() - start;
~~~

Đoạn trên có thể hữu ích như một phép đo chẩn đoán sơ bộ trong môi trường thật, nhưng **không đủ làm benchmark so sánh microsecond/nanosecond đáng tin cậy**. Những lần chạy đầu chịu JIT, class loading; GC, OS scheduling và CPU frequency thay đổi.

### 14.5. Dùng dữ liệu quá đẹp

Một triệu số đều bằng 1, tất cả bản ghi có cùng key hoặc mọi giá trị vượt điều kiện có thể không giống production. Điều đó ảnh hưởng branch, hash distribution, duplicate handling và memory locality. Hãy có cả **uniform, skewed, sparse, duplicated và worst-case** ở mức phù hợp domain.

### 14.6. Dùng parallelStream để xử lý I/O không kiểm soát

~~~java
// Rủi ro nếu gọi external API trong pool chung:
// users.parallelStream()
//     .map(api::fetchProfile)
//     .collect(Collectors.toList());
~~~

Một lượng request không được giới hạn theo connection pool, rate limit và timeout có thể làm hệ thống chậm hoặc bị khóa tài nguyên. Nếu cần async I/O, chọn client/executor với **max concurrency, timeout và retry policy** rõ.

### 14.7. Ép mọi pipeline vào một Stream rất dài

Nếu pipeline có nhiều nhánh, trạng thái phụ thuộc giữa các phần tử hoặc hàng chục toán tử tạo object mới, có thể khó debug và tối ưu. Việc tách thành **các hàm thuần túy có tên** giúp test từng bước; sau khi profiling, có thể hợp nhất những pass thật sự gây overhead.

Đừng gộp mọi thứ thành một biểu thức phức tạp chỉ để tránh một vòng for dễ đọc. **Clarity** và **correctness** là tiêu chí thiết kế, không phải “số lần xuất hiện dấu chấm” trong mã.

### 14.8. Chia sẻ mutable state trong parallel pipeline

~~~java
List<String> output = new ArrayList<>();

// Không an toàn khi parallel:
// names.parallelStream().forEach(output::add);
~~~

Thay bằng collector phù hợp để runtime quản lý vùng tích lũy. Một Collection synchronized có thể tránh một số race, nhưng **không tự giữ encounter order**, không làm callback stateless và có thể tạo contention.

### 14.9. Giả định sorted/distinct luôn được duyệt hết

Một terminal operation có thể short-circuit hoặc tối ưu bỏ qua callback không ảnh hưởng kết quả. Không dựa vào side effects trong peek/map hoặc sorted comparator để thực hiện công việc bắt buộc. Với nguồn vô hạn, sorted toàn bộ cũng có thể không hoàn tất vì cần biết toàn bộ đầu vào mới sắp xếp được.

### 14.10. Quên chuẩn hóa overflow/precision

~~~java
int sum = Arrays.stream(numbers).sum();

long wide = Arrays.stream(numbers)
    .asLongStream()
    .sum();
~~~

Hai đoạn **không cùng chính sách miền số học** khi tổng vượt int. Khi benchmark phép tính tài chính hoặc khoa học, cả hai phiên bản phải có chính sách **đơn vị, overflow, precision và rounding** như nhau.

### 14.11. Dùng Stream để che truy vấn database tốn kém

Nếu mỗi phần tử map gọi một query để nạp chi tiết sản phẩm, bạn có thể tạo lỗi **N+1 queries**. Tối ưu vòng lặp thành Stream không giảm số query. Hãy xem **batch loading, join, cache, projection và data-access strategy** trước khi tối ưu Java traversal.

### 14.12. Dùng chỉ một chỉ số throughput

Một biến thể nhanh hơn ở một lần benchmark vẫn có thể cấp phát gấp nhiều lần, làm tail latency xấu hoặc chiếm hết core. Đối với hệ thống có SLA, đánh giá **latency, throughput, allocated bytes/op, peak memory, GC pause và ảnh hưởng concurrency** theo ưu tiên nghiệp vụ.

## 15. Quy trình ra quyết định thực tế

### Bước 1 — Xác định hợp đồng đúng

Viết rõ yêu cầu đầu vào, đầu ra, trường hợp rỗng, null, thứ tự, tính duy nhất, overflow và I/O. Tạo test correctness trước khi nói tới hiệu năng.

### Bước 2 — Chọn thuật toán có độ phức tạp tốt

Nếu cần truy vấn theo key nhiều lần, có thể tạo index. Nếu chỉ cần min, tránh full sort. Nếu cần 10 phần tử phù hợp, cân nhắc short-circuit. Đừng tối ưu callback nếu chi phí chính là O(n²).

### Bước 3 — Giữ đơn vị dữ liệu phù hợp

Nếu dữ liệu vốn là **int[]**, ưu tiên benchmark vòng for và primitive stream trước khi boxing. Nếu dữ liệu vốn là object, đừng đổi sang mảng nguyên thủy trong benchmark trừ khi bạn thực sự đang cân nhắc thay kiến trúc dữ liệu.

### Bước 4 — Ưu tiên API dễ đọc trong code chưa phải điểm nóng

Nếu Stream giúp thể hiện rõ **lọc → ánh xạ → tổng hợp** và dữ liệu nhỏ/vừa, thường không cần chuyển thành for chỉ vì dự đoán overhead. Nếu vòng for đơn giản hơn cho một state machine tuần tự hoặc phép update phức tạp, dùng vòng for với trạng thái cục bộ.

### Bước 5 — Kiểm tra vật liệu trung gian

Có collect không cần thiết? Có box/unbox? Có sorted/distinct/groupingBy chi phí lớn? Có tạo DTO mới? Có hai lần duyệt nguồn? Tối ưu các bước thừa hoặc giữ cấu trúc có thể dễ hơn thay toàn bộ phong cách.

### Bước 6 — Đo trên dữ liệu và JDK đại diện

Dùng JMH cho micro-cost; dùng integration/load test cho end-to-end. Thử nhiều kích thước, độ chọn lọc, số nhóm, tỷ lệ duplicate, phân bố key và độ dài chuỗi. Đo cả allocation/GC, không chỉ nanosecond.

### Bước 7 — Thử parallel sau khi đã đúng

Chỉ đo parallel khi công việc **độc lập, đủ lớn, đủ CPU-bound và phép reduction hợp lệ**. Đánh giá tốc độ theo core thực, tranh chấp thread pool và ảnh hưởng request đồng thời.

### Bước 8 — Quyết định, ghi nhận và theo dõi

Nếu thay Stream bằng for thực sự cải thiện SLA hoặc giảm chi phí tài nguyên trên workload đại diện, hãy ghi rõ **trước/sau, môi trường, benchmark và lý do**, rồi giữ test correctness. Nếu khác biệt nhỏ trong nhiễu đo, ưu tiên phương án rõ ràng, ít rủi ro và dễ bảo trì.

### Bảng quyết định nhanh

| Điều kiện | Hướng ưu tiên | Kiểm tra thêm |
| --- | --- | --- |
| Dữ liệu nhỏ, pipeline rõ ràng | Stream hoặc for dễ đọc | Correctness trước |
| Mảng primitive lớn, phép tính rất nhẹ | For và primitive stream đều đáng đo | JIT, locality, băng thông |
| List<Integer> có nhiều boxing/unboxing | Tránh boxing mới nếu có thể | Cấu trúc nguồn thực |
| Chỉ tìm phần tử đầu | Break / findFirst hoặc findAny phù hợp | Encounter order, vị trí hit |
| Nhiều filter/map stateless | Một pipeline fuse thường hợp lý | Đừng materialize giữa bước vô cớ |
| sorted chỉ để lấy min | min/Comparator | Thuật toán khác ngữ nghĩa đúng |
| groupingBy nhiều nhóm | Collector hoặc map loop | Số key, skew, GC |
| Thao tác cần trạng thái tuần tự | For/fold có trạng thái tường minh | Không lén mutable counter vào map |
| Lô CPU-bound lớn | Benchmark parallel nếu độc lập | Pool, memory bandwidth, combiner |
| I/O/network/database chi phối | Tối ưu I/O và truy vấn trước | Timeout, batch, index, rate limit |
| Data stream quá RAM | Duyệt theo dòng, xử lý incremental | Đóng tài nguyên, tránh full sort |
| SLA nghiêm và hotspot đã đo | Tối ưu theo bằng chứng | p95/p99, allocation, regression test |

## 16. Bài tập thực hành

### Bài 1 — So sánh công bằng

Hãy viết hai hàm tính tổng các phần tử dương của một mảng int[], trả long: một dùng for, một dùng Arrays.stream(int[]) với IntStream. Nêu điều kiện để kết quả là tương đương, kể cả overflow.

### Bài 2 — Hai công việc khác nhau

Một benchmark để vòng lặp tính tổng, còn Stream dùng sorted, distinct và collect(toList). Vì sao không thể kết luận Stream chậm hơn vòng lặp dựa trên phép đo này? Hãy đề xuất hai cách benchmark hợp lệ.

### Bài 3 — Boxing

Cho int[] có một triệu phần tử. So sánh sơ đồ xử lý của **Arrays.stream(data).asLongStream().sum()** và **Arrays.stream(data).boxed().mapToLong(...).sum()**. Boxing ảnh hưởng đến allocation và locality thế nào? Có được khẳng định luôn tạo một triệu Integer mới không?

### Bài 4 — Fusion và materialization

Một pipeline gồm filter → map → filter → collect(toList). Nó có bắt buộc tạo ba List trung gian không? Trong trường hợp nào hai lần gọi collect thực sự tạo một collection trung gian và có thể lặp duyệt?

### Bài 5 — Tỷ lệ chọn lọc

Hai tập dữ liệu cùng kích thước nhưng tập A có 1% phần tử dương, tập B có 90%. Vì sao chi phí filter+map hoặc phép tính đắt sau filter có thể khác rõ rệt? Những case nào cần đưa vào JMH?

### Bài 6 — Short-circuit

Một List có một triệu phần tử, phần tử đầu đã thỏa predicate. So sánh vòng for có break, findFirst và filter+collect(toList). Phiên bản nào có thể không cần đọc hết nguồn? Nếu chuyển sang parallel, việc tối ưu short-circuit còn phụ thuộc điều gì?

### Bài 7 — Thứ tự filter và limit

Hãy giải thích vì sao **filter(n>0).limit(10)** khác **limit(10).filter(n>0)**. Đề xuất một input cụ thể cho thấy kết quả không giống nhau.

### Bài 8 — sorted hoặc min?

Một hệ thống cần bản ghi có mức giá nhỏ nhất từ vài trăm nghìn sản phẩm. So sánh sorted().findFirst() với min(Comparator) về thuật toán và bộ nhớ. Những điều kiện nào về null/comparator cần kiểm tra?

### Bài 9 — Distinct và cardinality

Hai nguồn cùng một triệu phần tử: nguồn A chỉ có 10 giá trị khác nhau, nguồn B gần như không trùng. distinct có thể dùng bộ nhớ và hash/equality khác nhau như thế nào? Có thể xóa ordered constraint khi nghiệp vụ cần giữ thứ tự đầu tiên xuất hiện không?

### Bài 10 — LinkedList

Một vòng for chạy i từ 0 đến n-1 và gọi linkedList.get(i). So sánh với for-each và linkedList.stream(). Vấn đề lớn nhất là Stream overhead hay độ phức tạp của truy cập theo chỉ số?

### Bài 11 — Allocation của DTO

Một pipeline Stream chuyển một triệu Order thành một triệu OrderDto mới rồi collect vào List. Vì sao một vòng for làm cùng nhiệm vụ không nhất thiết giúp giảm một triệu DTO phải tạo? Cần benchmark thêm những gì để tìm bottleneck?

### Bài 12 — Pre-size ArrayList

Vòng lặp lọc 1% phần tử nhưng pre-size ArrayList bằng toàn bộ size một triệu. Ưu và nhược điểm về CPU/memory là gì? Khi nào nên tránh pre-size quá lớn?

### Bài 13 — Parallel có phải luôn nhanh hơn?

Cho mảng int[] 200 phần tử, phép tính chỉ cộng. Hãy phân tích overhead của parallelStream. Với mảng 10 triệu phần tử và mỗi phần tử tính toán CPU nặng, kết luận sẽ thay đổi thế nào? Vì sao vẫn phải đo?

### Bài 14 — Grouping theo key

Một danh sách Order được nhóm theo region. Nguồn A có 5 region, nguồn B có 500.000 region. Những khác biệt nào xuất hiện trong Map allocation, hash lookup, merge và contention nếu chọn groupingByConcurrent?

### Bài 15 — Benchmark JMH

Hãy nêu vai trò của @Benchmark, @Warmup, @Measurement, @Fork, @Param, @Setup và việc trả kết quả benchmark. Vì sao không đặt Random tạo dữ liệu trong mỗi lời gọi cần đo, nếu mục tiêu là so sánh traversal?

### Bài 16 — JIT và dead-code elimination

Một lập trình viên chạy mỗi biến thể một lần, dùng System.nanoTime, không dùng kết quả. Hãy chỉ ra ít nhất bốn nguyên nhân khiến số liệu có thể sai hoặc dao động.

### Bài 17 — I/O thay vì CPU

Một API lấy một triệu bản ghi từ database rồi dùng Java Stream lọc một region duy nhất. Khi nào có thể chuyển bộ lọc xuống database? Lợi ích đến từ việc đổi Stream thành for, hay giảm số bản ghi phải chuyển qua network?

### Bài 18 — N² trong nested Stream

Với n Order và m Customer, cho mỗi Order duyệt tất cả Customer để tìm ID. Hãy phân tích độ phức tạp và đề xuất cải tiến bằng Map<ID,Customer>. Nếu chuyển nested stream thành nested loop, độ phức tạp có thay đổi không?

### Bài 19 — Bất biến và biến cục bộ mutable

Một hàm for dùng biến long sum cục bộ rồi trả kết quả, không sửa input hoặc biến ngoài. Có thể được xem là pure function ở cấp hợp đồng không? Vì sao FP không đồng nghĩa cấm mọi biến cục bộ mutable?

### Bài 20 — Kế hoạch đo workload thật

Hãy đề xuất một bảng thí nghiệm so sánh Stream và for trên dữ liệu Order thực tế: các chiều kích thước, tỷ lệ chọn lọc, độ dài chuỗi, cardinality, p95/p99 và bộ nhớ. Phân biệt JMH với load test.

### Bài 21 — Tính toán số thực

Vì sao kết quả của phép cộng double song song có thể khác vài bit so với cộng tuần tự? Khi số tiền phải chính xác, bạn nên chọn kiểu hoặc chính sách số học nào trước khi benchmark?

### Bài 22 — Vị trí tối ưu

Một dịch vụ có thời gian request 120 ms, trong đó 100 ms là I/O database, 15 ms parse JSON và 5 ms Java traversal. Bạn sẽ ưu tiên tối ưu phần nào? Nếu thay Stream thành for giảm được 40% traversal, tổng request cải thiện bao nhiêu ms trong mô hình cộng đơn giản này?

## 17. Gợi ý đáp án và tiêu chí đối chiếu

**Bài 1.** Hai cách phải cùng lọc điều kiện **value > 0**, cộng vào long, xử lý input rỗng thành 0, cùng chính sách null/overflow và không sửa nguồn. Ví dụ:

~~~java
static long loop(int[] values) {
    long sum = 0L;
    for (int n : values) {
        if (n > 0) sum += n;
    }
    return sum;
}

static long stream(int[] values) {
    return java.util.Arrays.stream(values)
        .filter(n -> n > 0)
        .asLongStream()
        .sum();
}
~~~

Với dữ liệu cực lớn, tổng long có thể overflow. Hai implementation này dùng phép cộng long thông thường; nếu nghiệp vụ đòi phát hiện overflow, phải cập nhật cả hai, ví dụ dùng Math.addExact với reduction phù hợp thay vì sum âm thầm wraparound.

**Bài 2.** Không công bằng vì Stream làm thêm sort/distinct/collect. Cách thứ nhất: so hai hàm **cùng filter và sum**. Cách thứ hai: so hai hàm **cùng lọc, loại trùng, sắp xếp và tạo List**, một dùng collection utilities/vòng lặp, một dùng Stream. Kết quả cuối phải tương đương theo thứ tự/phần tử.

**Bài 3.** Primitive Stream giữ int, không cần wrapper cho mỗi giá trị. Boxed Stream sử dụng Integer tham chiếu, có thể cần object/indirection và tăng allocation/GC. Không thể khẳng định cứ có một triệu phần tử là tạo một triệu Integer mới, vì cache và JIT escape analysis có thể can thiệp.

**Bài 4.** Chuỗi filter/map stateless có thể fuse và không tự tạo List sau mỗi bước. Nhưng **collect rồi tạo stream mới** chắc chắn materialize kết quả trung gian do chính người viết yêu cầu; nếu duyệt lại nguồn hoặc collection mới, tổng số lần duyệt có thể tăng.

**Bài 5.** Khi chỉ 1% vượt filter, phép xử lý đắt phía sau chạy ít lần; khi 90% vượt, nó chạy nhiều hơn. Benchmark nên có tỷ lệ 1%, 10%, 50%, 90% hoặc các mức từ thống kê thực, kèm phân bố vị trí và kiểu giá trị; không chỉ một input toàn giá trị dương.

**Bài 6.** For có break và findFirst có thể dừng sớm, trong khi collect(toList) cần tạo toàn bộ kết quả phù hợp. Parallel findFirst phải giữ encounter order với nguồn ordered và có thể xử lý thêm phần tử trước khi dừng; nó không hứa chỉ gọi predicate đúng một lần cho phần tử đầu.

**Bài 7.** Với đầu vào **[-1, 1, -2, 2, 3, ...]** và 10 phần tử đầu chỉ có 2 số dương, filter trước limit có thể đọc qua vị trí thứ 10 để lấy đủ tối đa 10 số dương; limit trước filter chỉ xét đúng 10 phần tử nguồn. Không được reorder chỉ để tiết kiệm CPU nếu làm đổi kết quả.

**Bài 8.** sorted để lấy min có thể cần O(n log n) và lưu dữ liệu để sort, còn min có thể đi tuyến tính O(n) và chỉ giữ ứng viên nhỏ nhất. Comparator phải ổn định và phù hợp hợp đồng, dữ liệu null phải được xử lý theo chính sách; không được tùy tiện đưa null vào comparator không hỗ trợ.

**Bài 9.** Với 10 giá trị khác nhau, cấu trúc nhận diện trùng có cardinality nhỏ; gần một triệu giá trị unique, bộ nhớ trạng thái có thể lớn. Nếu domain yêu cầu giữ lần xuất hiện đầu tiên theo encounter order, không được tự gỡ ràng buộc thứ tự rồi kỳ vọng đầu ra giống nhau.

**Bài 10.** LinkedList.get(i) bên trong vòng lặp theo chỉ số có thể gây O(n²). For-each/Iterator hoặc linkedList.stream thường duyệt tuyến tính hơn. Lỗi chủ yếu là **chọn cách truy cập dữ liệu**, không phải for vốn luôn chậm hơn Stream.

**Bài 11.** Nếu cần một DTO mới cho mỗi Order, loop vẫn phải tạo DTO như Stream. Nên tách phép đo **mapping riêng**, **traversal khi không tạo DTO**, **traversal + DTO + collect** và **GC/allocation** để biết chi phí thật sự.

**Bài 12.** Pre-size giúp bớt tăng capacity và copy mảng nội bộ khi kết quả lớn. Nhưng nếu chỉ 1% được giữ, capacity theo size toàn bộ input có thể giữ quá nhiều chỗ, gây memory pressure. Dùng ước lượng tỷ lệ chọn lọc hoặc capacity mặc định khi chưa có dữ liệu cho thấy pre-size lớn là có lợi.

**Bài 13.** Với 200 số cộng đơn giản, chia/gộp task có thể đắt hơn phép cộng. Với 10 triệu phần tử CPU-heavy, parallel đáng thử nếu các phần tử độc lập, có nhiều core, đủ bandwidth và reduction đúng. Vẫn phải đo vì scheduling, allocation, cache và throughput server có thể làm speedup nhỏ hơn kỳ vọng.

**Bài 14.** Ít key có thể gây contention với concurrent map; nhiều key tăng chi phí map allocation/hash và có thể làm merge nhiều Map đắt. Số phần tử mỗi nhóm, phân bố skew và tính ổn định của classifier quyết định đường chi phí. groupingByConcurrent không mặc định tốt hơn groupingBy.

**Bài 15.** @Benchmark đánh dấu operation cần đo; @Warmup làm nóng JIT; @Measurement lấy dữ liệu đo; @Fork tách JVM; @Param thử nhiều cấu hình; @Setup tạo dữ liệu bên ngoài operation. Trả kết quả hoặc Blackhole ngăn công việc bị tối ưu bỏ vì không quan sát được. Random trong operation biến phép thử thành **tạo dữ liệu + xử lý**, khác mục tiêu chỉ đo traversal.

**Bài 16.** Có thể gặp: cold JIT/class loading, OS scheduling, GC pause, CPU frequency/turbo, dead-code elimination, cache chưa ổn định, input khác nhau và overhead đo thời gian. Một lần System.nanoTime chưa xác định được sự khác biệt nhỏ có đáng tin hay không. Dùng JMH và mô tả môi trường.

**Bài 17.** Nếu business rule có thể chuyển thành predicate database và index/query phù hợp, lọc tại database giúp giảm số hàng đưa qua mạng, giảm parse và RAM Java. Lợi ích chính đến từ **pushdown filter và giảm dữ liệu**, không phải đổi Stream thành for.

**Bài 18.** Duyệt mọi Customer cho mỗi Order có chi phí xấu nhất O(n × m). Dùng Map<CustomerId,Customer> tạo trước tốn O(m) expected time và bộ nhớ O(m), sau đó lookup mỗi Order expected O(1), tổng O(n + m) với hash phù hợp. Đổi nested Stream thành nested loop vẫn O(n × m).

**Bài 19.** Có thể. Một local accumulator được sở hữu bên trong hàm không có tác dụng phụ quan sát được ngoài kết quả; cùng input bất biến có cùng output. FP nhấn mạnh **referential transparency của giao diện và kiểm soát side effects**, không đòi implementation vật lý hoàn toàn không dùng biến tạm.

**Bài 20.** Ví dụ bảng thiết kế:

| Chiều dữ liệu | Các trường hợp |
| --- | --- |
| Size | 10, 100, 10.000, 1.000.000 và mức production |
| Selectivity | 1%, 10%, 50%, 90%, 100% |
| Cardinality | 5, 500, 50.000 key khác nhau |
| Nguồn | int[], ArrayList<Order>, các nguồn thật |
| Chuỗi | Ngắn, dài, nhiều Unicode/ký tự khác nhau |
| Thao tác | sum, filter+collect, grouping, sort, findFirst |
| Chỉ số | latency/operation, throughput, bytes/op, GC |

JMH đo phép xử lý nhỏ theo cấu hình có kiểm soát. Load test đo p95/p99 request, contention, I/O và GC khi hệ thống phục vụ lượng request đồng thời thực.

**Bài 21.** Floating point có rounding; phép cộng double không có tính kết hợp bitwise tuyệt đối. Cách chia phần và gộp song song có thể thay đổi kết quả ở bit cuối hoặc nhiều hơn nếu dữ liệu triệt tiêu. Với tiền, ưu tiên **minor units trong long có kiểm tra overflow**, hoặc BigDecimal có precision/scale/rounding và đơn vị rõ. Đảm bảo hai phương án có **cùng hợp đồng số học** trước khi so hiệu năng.

**Bài 22.** Trong mô hình cộng đơn giản, 40% của 5 ms là **2 ms**, tức request có thể giảm từ 120 ms xuống khoảng **118 ms** nếu không có hiệu ứng phụ. Đây chỉ khoảng **1,67%** tổng thời gian, chưa tính nhiễu và I/O thay đổi. Thường nên ưu tiên xem 100 ms database trước; nhưng nếu traversal là hotspot khi chạy hàng nghìn request song song, cũng cần xét CPU tổng hệ thống, không chỉ tỷ lệ của một request.

## 18. Tổng kết: đo trước khi tối ưu, giữ đúng ngữ nghĩa

### Các quy tắc cốt lõi

1. **Stream không tự chậm hoặc nhanh hơn for** trong mọi trường hợp. Kết quả phụ thuộc nguồn, N, dữ liệu, JIT, thuật toán và phần cứng.
2. **Độ phức tạp thuật toán có ưu tiên cao hơn cú pháp**: min thường tốt hơn sort nếu chỉ cần min; Map lookup tốt hơn tìm tuyến tính lặp lại khi nhiều truy vấn theo key.
3. **Các map/filter stateless thường fuse** và không tạo một danh sách cho mỗi bước; nhưng sorted, distinct và collect có trạng thái và bộ nhớ riêng.
4. **Dùng primitive streams** khi nguồn/đầu ra là số nguyên thủy; boxing có overhead tiềm tàng, nhưng số allocation thật phụ thuộc JVM.
5. **Data locality và source type quan trọng**: int[] khác ArrayList<Integer> và LinkedList; đừng so rồi gán mọi khác biệt cho Stream.
6. **Short-circuit phụ thuộc phân bố dữ liệu**; findFirst/anyMatch/limit có thể tiết kiệm nhiều công việc nhưng không phải mọi trường hợp đều dừng sớm.
7. **Parallelism có overhead và giới hạn tài nguyên**; không chuyển sang parallel chỉ vì code là Stream. Cần phép reduction đúng và benchmark trên tải đại diện.
8. **Correctness trước performance**: so cùng input, cùng output, cùng ordering, overflow, precision và side effects.
9. **JMH cho microbenchmark, load test cho hệ thống**; không dùng một lần System.nanoTime để kết luận về những khác biệt nhỏ.
10. **FP và hiệu năng có thể hợp tác**: API giá trị bất biến bên ngoài, trạng thái cục bộ có kiểm soát bên trong hot loop và ranh giới I/O rõ ràng.

### Sơ đồ quy trình

~~~mermaid
flowchart TD
  A["Có vấn đề hiệu năng?"] --> B{"Đã đo hotspot chưa?"}
  B -->|"Chưa"| C["Profile: CPU, allocation, GC, I/O"]
  C --> B
  B -->|"Rồi"| D["Xác nhận hai thuật toán cùng ngữ nghĩa"]
  D --> E{"Thuật toán / nguồn đang tối ưu?"}
  E -->|"Chưa"| F["Index, lọc sớm, giảm sort, cải thiện data layout"]
  E -->|"Rồi"| G["Đo for vs primitive Stream vs boxed Stream"]
  F --> G
  G --> H{"Có lợi khi chạy parallel?"}
  H -->|"Có thể"| I["JMH + workload concurrent + kiểm tra reduction"]
  H -->|"Không"| J["Chọn mã rõ ràng, dễ kiểm thử"]
  I --> K["So latency, throughput, allocation, GC"]
  J --> K
  K --> L["Ghi nhận bằng chứng, giữ regression tests"]
~~~

### Checklist dùng khi review code

| Câu hỏi | Vì sao cần hỏi |
| --- | --- |
| Hai phiên bản có cùng kết quả và hợp đồng không? | Tránh benchmark sai thuật toán |
| Có thao tác sorted/distinct/collect thừa không? | Loại chi phí lớn không cần thiết |
| Có boxing hoặc tạo object mới không? | Xác định allocation thật |
| Nguồn là array hay List object? | Khác biệt locality và khả năng phân chia |
| Tỷ lệ chọn lọc và vị trí hit đã đại diện chưa? | Ảnh hưởng short-circuit/branch |
| Có cần giữ encounter order không? | Ảnh hưởng parallel và stateful operations |
| Có lỗi overflow hoặc precision không? | Không tối ưu bằng cách đổi nghĩa |
| Benchmark đã warm-up, fork, tiêu thụ kết quả chưa? | Tăng độ tin cậy phép đo |
| Có đo GC, bytes/op và p99 khi cần không? | Tránh chỉ tối ưu mean latency |
| Lợi ích có đủ bù độ phức tạp code không? | Duy trì khả năng bảo trì dài hạn |

**Kết luận:** Stream giúp diễn đạt những phép biến đổi hàm bậc cao rõ ràng, còn vòng lặp cho phép điều khiển thao tác cục bộ trực tiếp. **Cả hai đều có chỗ đứng trong thiết kế phần mềm tốt.** Điều cần tối ưu không phải “có bao nhiêu lambda” mà là **tổng công việc thực sự phải thực hiện, cách dữ liệu được lưu và di chuyển, tài nguyên bị tiêu thụ, và mức độ đúng đắn của kết quả**. Khi có benchmark công bằng với dữ liệu thực tế, quyết định chọn Stream hay vòng lặp sẽ dựa trên bằng chứng thay vì định kiến.
