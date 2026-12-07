# Parallel stream và điều kiện an toàn của phép biến đổi

Java Stream cho phép mô tả pipeline bằng các phép biến đổi như filter, map, flatMap và các phép kết thúc như reduce, collect. Khi chuyển một stream sang chế độ parallel, runtime có thể chia nguồn dữ liệu thành nhiều phần, xử lý các phần đó đồng thời rồi hợp nhất kết quả.

Tuy nhiên, thêm lời gọi parallel không tự làm cho một pipeline trở nên đúng hoặc nhanh hơn. Các hàm trong pipeline phải tuân theo những điều kiện nhất định: không can thiệp vào nguồn trong lúc xử lý, tránh trạng thái dùng chung có thể bị thay đổi đồng thời, và phép tổng hợp phải có quy tắc kết hợp hợp lệ. Nếu kết quả phụ thuộc thứ tự, thời điểm thực thi hoặc một biến mutable dùng chung, parallel stream có thể tạo race condition, kết quả không ổn định hoặc overhead lớn hơn lợi ích.

Bài thuộc chương **Dataflow trong Java** của module DATAFLOW_PROGRAMMING. Nội dung tập trung vào cách parallel stream phân chia công việc, điều kiện an toàn của các phép biến đổi, reduce và Collector, encounter order, shared state, ForkJoinPool, giới hạn hiệu năng và ví dụ Java 17.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách parallel stream chia nguồn, xử lý các phần và hợp nhất kết quả.
2. Phân biệt stream tuần tự và stream song song.
3. Áp dụng nguyên tắc non-interference và stateless behavior cho lambda trong pipeline.
4. Nhận diện race condition do biến mutable hoặc side effect dùng chung.
5. Kiểm tra tính associative, identity và compatibility của phép reduce.
6. Chọn reduce hoặc collect đúng với kiểu kết quả cần tạo.
7. Hiểu vai trò của Collector characteristics như CONCURRENT và UNORDERED.
8. Giải thích ảnh hưởng của encounter order và các operation có trạng thái.
9. Nhận diện khi nào common ForkJoinPool, blocking I/O hoặc nested parallelism gây vấn đề.
10. Đo hiệu năng và quyết định dùng parallel stream dựa trên workload thực tế.

## 2. Parallel stream thực hiện công việc như thế nào?

Một stream pipeline thường có ba phần:

- **Source:** nguồn dữ liệu như List, array, range hoặc generator.
- **Intermediate operations:** các phép biến đổi như filter, map, distinct và sorted.
- **Terminal operation:** phép kết thúc như sum, reduce, collect, count hoặc forEach.

Với stream tuần tự, pipeline xử lý dữ liệu theo một luồng thực thi logic. Với parallel stream, nguồn có thể được chia thành nhiều phần nhỏ; mỗi phần được xử lý độc lập ở mức có thể, sau đó kết quả từng phần được hợp nhất.

~~~mermaid
flowchart TD
    S["Source collection"] --> P["Split into partitions"]
    P --> A["Worker A: filter/map"]
    P --> B["Worker B: filter/map"]
    P --> C["Worker C: filter/map"]
    P --> D["Worker D: filter/map"]
    A --> R["Combine partial results"]
    B --> R
    C --> R
    D --> R
    R --> O["Terminal result"]
~~~

Ví dụ, một danh sách một triệu đơn hàng có thể được chia thành nhiều vùng. Mỗi worker lọc đơn hợp lệ và tính tổng tiền trên vùng của mình. Sau đó các tổng từng phần được cộng lại.

### 2.1. Bật parallel mode

Có thể tạo parallel stream trực tiếp từ collection:

~~~java
long total = orders.parallelStream()
    .filter(Order::isPaid)
    .mapToLong(Order::amountInCents)
    .sum();
~~~

Hoặc chuyển một stream hiện có:

~~~java
long total = orders.stream()
    .parallel()
    .filter(Order::isPaid)
    .mapToLong(Order::amountInCents)
    .sum();
~~~

Lời gọi sequential() có thể đưa pipeline trở lại chế độ tuần tự trước terminal operation. Chế độ thực thi là thuộc tính của pipeline; không nên trộn các giả định rằng mỗi intermediate operation sẽ tự chọn một thread riêng.

### 2.2. Chia nguồn là một phần của hiệu năng

Parallel stream cần chia nguồn thành các phần đủ độc lập. Java sử dụng Spliterator để duyệt và chia nguồn.

Nguồn thường dễ chia:
- Array và array-backed list.
- ArrayList.
- Primitive range như IntStream.range.
- Các nguồn có Spliterator hỗ trợ phân chia cân bằng.

Nguồn có thể khó chia hoặc tốn chi phí:
- LinkedList lớn.
- Iterator không có khả năng split hiệu quả.
- Stream đọc tuần tự từ socket hoặc file.
- Nguồn mà mỗi phần tử cần truy cập chung một dịch vụ chậm.

Khả năng split, độ cân bằng giữa các partition và chi phí tạo partition ảnh hưởng trực tiếp tới speedup.

## 3. Điều kiện thứ nhất: non-interference

Non-interference nghĩa là các behavioral parameter trong pipeline không được sửa đổi nguồn dữ liệu trong lúc pipeline đang chạy, trừ khi nguồn có contract cụ thể cho phép hành vi đó.

Ví dụ không an toàn:

~~~java
List<Integer> numbers = new ArrayList<>(
    List.of(1, 2, 3, 4, 5)
);

numbers.parallelStream().forEach(value -> {
    numbers.add(value * 10);
});
~~~

Pipeline đang duyệt numbers nhưng lambda lại thêm phần tử vào chính collection đó. Việc này có thể gây lỗi, kết quả không xác định hoặc hành vi phụ thuộc implementation.

Cách an toàn là tạo kết quả riêng:

~~~java
List<Integer> expanded = numbers.parallelStream()
    .map(value -> value * 10)
    .toList();
~~~

Phương thức Stream.toList() có từ Java 16 và trả về list không sửa đổi được. Nếu cần một collection có thể thay đổi, dùng collector phù hợp, chẳng hạn Collectors.toCollection(ArrayList::new).

### 3.1. Không sửa nguồn trong khi pipeline còn sử dụng

Nếu cần cập nhật dữ liệu gốc, hãy:
- Hoàn tất pipeline trước rồi thực hiện cập nhật.
- Tạo snapshot bất biến để xử lý.
- Dùng một cấu trúc dữ liệu có contract concurrency phù hợp, nếu semantics cho phép.
- Tách phần đọc và phần ghi thành các giai đoạn rõ ràng.

Một collection thread-safe không tự làm mọi pipeline an toàn nếu việc thay đổi collection đồng thời làm thay đổi tập phần tử đang được duyệt.

## 4. Điều kiện thứ hai: stateless behavior

Một behavioral parameter là stateless khi kết quả của nó không phụ thuộc vào trạng thái mutable bị thay đổi trong quá trình pipeline chạy.

Ví dụ không an toàn:

~~~java
int[] counter = {0};

List<Integer> values = IntStream.range(0, 1000)
    .parallel()
    .map(value -> {
        counter[0]++;
        return value;
    })
    .boxed()
    .toList();
~~~

Nhiều worker cùng tăng counter[0]. Phép tăng không phải thao tác nguyên tử, nên một số lần tăng có thể bị mất. Ngay cả khi đổi sang AtomicInteger, việc cập nhật shared counter vẫn tạo contention và khiến pipeline khó tái lập.

Nếu mục tiêu là đếm số phần tử, hãy dùng terminal operation:

~~~java
long count = IntStream.range(0, 1000)
    .parallel()
    .count();
~~~

### 4.1. Lambda nên tính kết quả từ input

Một phép map tốt thường có dạng:

\[
output = f(input)
\]

Cùng một input và cùng context bất biến sẽ cho cùng một output. Ví dụ:
- Chuyển Order thành amount.
- Chuẩn hóa mã sản phẩm.
- Tính hash từ nội dung record.
- Kiểm tra một điều kiện độc lập trên từng phần tử.

Một phép biến đổi có side effect như gửi email, cập nhật database hoặc tăng biến global cần được quản lý bằng cơ chế riêng. Không nên xem parallel stream là hệ thống đảm bảo side effect chạy đúng một lần hoặc theo thứ tự.

### 4.2. Side effect có thể không chạy như mong đợi

Các intermediate operation là lazy. Một số terminal operation có thể tính kết quả mà không cần thực hiện mọi behavioral parameter nếu kết quả đã biết từ source hoặc pipeline. Ví dụ, count trên nguồn có kích thước đã biết có thể không cần gọi map chỉ để đếm phần tử.

Vì vậy, không đặt logic nghiệp vụ bắt buộc trong peek hoặc map chỉ với kỳ vọng side effect của chúng luôn xảy ra.

## 5. Điều kiện thứ ba: phép reduce phải kết hợp được

Parallel reduction chia dữ liệu thành nhiều nhóm. Mỗi nhóm tạo một kết quả từng phần, sau đó runtime kết hợp các kết quả đó.

Để kết quả đúng khi cách chia nhóm thay đổi, phép kết hợp thường phải có tính kết hợp (associative):

\[
(a \oplus b) \oplus c = a \oplus (b \oplus c)
\]

Phép cộng số nguyên trong miền không tràn là ví dụ điển hình. Phép trừ không có tính kết hợp:

\[
(10 - 3) - 2 \ne 10 - (3 - 2)
\]

Do đó, không thể tùy tiện thay phép trừ tuần tự bằng reduce song song với combiner là phép trừ.

### 5.1. Identity và accumulator/combiner compatibility

Với reduce ba tham số, cần chú ý:
- Identity là phần tử đơn vị của phép combiner.
- Accumulator phải có tính kết hợp phù hợp.
- Combiner phải có tính kết hợp.
- Accumulator và combiner phải tương thích: gộp một phần tử vào kết quả ban đầu phải tương đương với việc tạo partial result rồi combine.

Một identity sai có thể làm kết quả sai ngay cả khi accumulator có vẻ hợp lý.

Ví dụ tổng số tiền:

~~~java
long total = orders.parallelStream()
    .mapToLong(Order::amountInCents)
    .reduce(0L, Long::sum);
~~~

0 là identity của phép cộng. Mỗi partition có thể tính tổng cục bộ rồi hợp nhất bằng Long.sum.

### 5.2. Floating-point và tính tái lập

Phép cộng double có thể tạo sai khác nhỏ khi thứ tự cộng thay đổi do làm tròn số dấu phẩy động. Một phép cộng toán học có tính kết hợp trong số thực lý tưởng nhưng không hoàn toàn associative trong biểu diễn floating-point hữu hạn.

Nếu cần kết quả tiền tệ chính xác:
- Dùng số nguyên theo đơn vị nhỏ nhất, chẳng hạn cents, nếu miền giá trị và overflow được kiểm soát.
- Hoặc dùng BigDecimal với scale và rounding policy rõ ràng.
- Tránh làm tròn từng partial nếu yêu cầu chỉ làm tròn một lần ở cuối.
- Nếu cần kết quả bit-for-bit ổn định, phải kiểm soát cả thứ tự và thuật toán cộng.

## 6. Không dùng reduce để thay thế mutable collection

Một lỗi phổ biến là dùng reduce với một object mutable làm identity:

~~~java
StringBuilder text = words.parallelStream()
    .reduce(
        new StringBuilder(),
        (builder, word) -> builder.append(word),
        StringBuilder::append
    );
~~~

StringBuilder mutable. Identity có thể bị thay đổi trong quá trình reduction và không đáp ứng contract của reduce cho kiểu sử dụng này. Kết quả có thể sai hoặc bị lặp nội dung.

Dùng collect cho mutable reduction:

~~~java
StringBuilder text = words.parallelStream()
    .collect(
        StringBuilder::new,
        StringBuilder::append,
        StringBuilder::append
    );
~~~

collect được thiết kế cho mutable container. Supplier tạo container cho các phần xử lý; accumulator thêm dữ liệu vào container; combiner hợp nhất các container từng phần.

Nếu không cần StringBuilder cụ thể, có thể dùng Collectors.joining() để biểu đạt ý định rõ hơn:

~~~java
String text = words.parallelStream()
    .collect(Collectors.joining(", "));
~~~

## 7. Collector và mutable reduction an toàn

Collector mô tả cách tạo và tích lũy kết quả mutable. Một collector gồm:
- Supplier: tạo container ban đầu.
- Accumulator: thêm một phần tử vào container.
- Combiner: hợp nhất hai container.
- Finisher: chuyển container sang kết quả cuối, nếu cần.
- Characteristics: mô tả đặc tính của collector.

~~~mermaid
flowchart TD
    S["Supplier"] --> A["Partial container A"]
    S --> B["Partial container B"]
    S --> C["Partial container C"]
    X["Input partitions"] --> A
    X --> B
    X --> C
    A --> M["Combiner"]
    B --> M
    C --> M
    M --> F["Finisher"]
    F --> O["Final result"]
~~~

Mỗi partition có container riêng khi collector không khai báo CONCURRENT. Sau đó các container được hợp nhất theo combiner. Đây là lý do Collectors.toList() hoặc groupingBy có thể dùng với parallel stream mà không cần tự bọc ArrayList bằng synchronized.

### 7.1. Ví dụ groupingBy

~~~java
Map<String, Long> totalsByStore = orders.parallelStream()
    .filter(Order::isPaid)
    .collect(Collectors.groupingBy(
        Order::storeId,
        Collectors.summingLong(Order::amountInCents)
    ));
~~~

Collector tạo các map từng phần rồi kết hợp chúng. Không cần tạo một HashMap dùng chung bên ngoài và để nhiều worker cập nhật cùng lúc.

### 7.2. Collector characteristics

Ba characteristic thường gặp:

| Characteristic | Ý nghĩa |
| --- | --- |
| CONCURRENT | Accumulator có thể được gọi đồng thời trên cùng một result container |
| UNORDERED | Kết quả không phụ thuộc encounter order |
| IDENTITY_FINISH | Container tích lũy chính là kết quả cuối, không cần chuyển đổi |

Một collector có CONCURRENT có thể cho phép nhiều thread tích lũy trên cùng container. Với ordered stream, concurrent reduction chỉ được sử dụng khi collector có đặc tính UNORDERED hoặc stream được bỏ yêu cầu order. Nếu không, runtime có thể dùng các container riêng rồi combine.

Không tự khai báo CONCURRENT chỉ vì đang dùng ConcurrentHashMap. Accumulator và các giá trị bên trong cũng phải an toàn khi nhiều thread cập nhật đồng thời.

### 7.3. groupingBy và groupingByConcurrent

- groupingBy có thể giữ encounter order của các phần tử trong từng nhóm theo contract của downstream collector; trong parallel, các map cục bộ có thể phải merge. Map mặc định không cam kết thứ tự duyệt key.
- groupingByConcurrent là collector concurrent và unordered; phù hợp khi không cần thứ tự encounter và việc cập nhật concurrent có lợi.

~~~java
ConcurrentMap<String, Long> countsByStatus = orders.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Order::status,
        Collectors.counting()
    ));
~~~

Concurrent collector không đảm bảo thứ tự key hoặc thứ tự phần tử trong từng nhóm. Chỉ dùng khi điều đó không ảnh hưởng kết quả nghiệp vụ.

## 8. Shared mutable state và race condition

Không nên cập nhật collection hoặc object mutable dùng chung từ lambda song song.

Ví dụ không an toàn:

~~~java
List<String> paidIds = new ArrayList<>();

orders.parallelStream()
    .filter(Order::isPaid)
    .forEach(order -> paidIds.add(order.id()));
~~~

ArrayList không hỗ trợ nhiều thread ghi đồng thời. Có thể mất phần tử, hỏng cấu trúc nội bộ hoặc phát sinh exception.

Cách đúng:

~~~java
List<String> paidIds = orders.parallelStream()
    .filter(Order::isPaid)
    .map(Order::id)
    .toList();
~~~

Nếu cần một collection có thể thay đổi sau đó, tạo bản sao mutable sau khi pipeline hoàn tất.

### 8.1. Thread-safe không đồng nghĩa hiệu quả

Có thể thay ArrayList bằng synchronizedList hoặc concurrent collection, nhưng mỗi phần tử có thể phải tranh chấp lock hoặc cache line. Nếu mục tiêu là tạo kết quả, collector thường phù hợp hơn shared mutable state.

AtomicInteger cũng không giải quyết mọi vấn đề:
- Nó tránh lost update cho phép tăng đơn giản.
- Nó không làm cho nhiều thao tác nghiệp vụ trở thành một transaction.
- Nó có thể tạo contention.
- Nó không bảo đảm thứ tự hoặc tính tái lập của side effect.

## 9. Encounter order và các operation có trạng thái

Stream từ List thường có encounter order. Một số operation hoặc terminal operation giữ thứ tự, một số có thể bỏ yêu cầu thứ tự.

| Operation | Đặc điểm |
| --- | --- |
| forEach | Hành động có thể chạy theo thứ tự bất kỳ |
| forEachOrdered | Phát hành động theo encounter order |
| findFirst | Tôn trọng phần tử đầu theo encounter order |
| findAny | Có thể trả về phần tử bất kỳ; thường linh hoạt hơn khi parallel |
| sorted | Cần sắp xếp toàn bộ hoặc phối hợp nhiều phần |
| distinct | Có trạng thái để loại trùng |
| limit/skip | Có thể cần phối hợp để giữ đúng vị trí khi stream có order |

### 9.1. forEach không bảo đảm thứ tự

~~~java
orders.parallelStream()
    .forEach(order -> System.out.println(order.id()));
~~~

Các dòng log có thể xuất hiện theo thứ tự khác nhau giữa các lần chạy.

Nếu bắt buộc xử lý theo encounter order:

~~~java
orders.parallelStream()
    .forEachOrdered(order -> processInOrder(order));
~~~

forEachOrdered giữ thứ tự quan sát được nhưng có thể làm giảm khả năng chạy đồng thời, nhất là khi action nặng hoặc có side effect tuần tự.

### 9.2. unordered chỉ dùng khi nghiệp vụ cho phép

unordered() cho runtime biết không cần giữ encounter order của stream. Điều này có thể giúp một số operation song song hiệu quả hơn, nhưng chỉ hợp lệ nếu kết quả không phụ thuộc thứ tự.

Không gọi unordered() chỉ để tăng tốc mà chưa xác định semantics của kết quả.

## 10. Stateless operation và stateful operation

Các intermediate operation có thể chia thành hai nhóm khái quát:

- **Stateless:** mỗi phần tử có thể được xử lý mà không cần nhớ các phần tử khác, như map và filter.
- **Stateful:** cần phối hợp hoặc lưu trạng thái giữa nhiều phần tử, như sorted và distinct.

Trong parallel stream, stateful operation có thể tạo ranh giới đồng bộ, buffer dữ liệu hoặc yêu cầu hợp nhất state giữa partition. Vì vậy, một pipeline gồm nhiều map/filter độc lập thường dễ song song hóa hơn pipeline có nhiều sorted, distinct hoặc limit trên ordered stream.

Stateful không có nghĩa là không thể chạy song song. Nó chỉ có nghĩa chi phí phối hợp có thể cao hơn và cần đánh giá semantics kỹ hơn.

## 11. ForkJoinPool và tài nguyên thực thi

Trong các triển khai Java phổ biến, parallel stream sử dụng ForkJoinPool.commonPool. Common pool là tài nguyên dùng chung của JVM, không chỉ dành riêng cho một pipeline.

Điều này có một số hệ quả:
- Nhiều parallel stream trong cùng process có thể cạnh tranh worker.
- Một tác vụ blocking có thể giữ worker trong thời gian dài.
- Thư viện khác dùng common pool cũng có thể bị ảnh hưởng.
- Không có API chuẩn trên Stream để chỉ định trực tiếp executor riêng cho từng pipeline.

### 11.1. Parallel stream phù hợp với CPU-bound work

Các trường hợp phù hợp:
- Tính toán độc lập trên lượng dữ liệu lớn.
- Transform CPU-bound có chi phí đủ lớn mỗi phần tử.
- Reduce/collect có phép combine rẻ và đúng.
- Nguồn dữ liệu chia partition tốt.

Các trường hợp cần thận trọng:
- Gọi HTTP hoặc database trong từng map.
- Chờ lock hoặc queue.
- Đọc stream từ socket.
- Mỗi phần tử thực hiện một tác vụ rất nhỏ.
- Pipeline cạnh tranh với các tác vụ khác trong common pool.

Với blocking I/O, nên dùng cơ chế concurrency có giới hạn và executor được quản lý rõ ràng, hoặc API async/reactive phù hợp. Parallel stream không phải một bộ điều phối I/O tổng quát.

### 11.2. Nested parallelism

Nếu một parallel stream bên trong lambda lại tạo một parallel stream khác, nhiều tầng công việc có thể cùng tranh chấp common pool. Điều này làm tăng overhead, khó dự đoán độ trễ và có thể gây starvation khi kết hợp với blocking.

Thông thường, hãy chọn một tầng chia song song chính. Nếu cần kiểm soát concurrency theo từng stage, dùng executor hoặc framework có cấu hình rõ.

## 12. Chi phí và giới hạn hiệu năng

Parallel stream có thêm chi phí:
- Chia nguồn thành partition.
- Tạo và lập lịch task.
- Đồng bộ hoặc combine kết quả.
- Cấp phát container từng phần.
- Di chuyển dữ liệu giữa cache và core.
- Tranh chấp lock hoặc memory bandwidth.

Nếu mỗi phần tử chỉ thực hiện một phép cộng rất nhỏ, chi phí chia task có thể lớn hơn công việc. Nếu nguồn quá nhỏ, stream tuần tự thường nhanh hơn.

### 12.1. Amdahl và phần việc tuần tự

Nếu một phần pipeline bắt buộc chạy tuần tự, phần đó giới hạn speedup tổng thể. Chẳng hạn, 90% thời gian có thể song song hóa nhưng 10% cuối phải ghi tuần tự vào một sink duy nhất. Dù tăng số worker, thời gian tuần tự vẫn còn.

### 12.2. Memory bandwidth và allocation

Pipeline map tạo nhiều object trung gian có thể bị giới hạn bởi allocation và garbage collection. Một phép toán đơn giản trên mảng lớn đôi khi bị giới hạn bởi memory bandwidth thay vì CPU. Tăng thread không nhất thiết tăng throughput.

### 12.3. Đo bằng benchmark phù hợp

Không kết luận từ một lần chạy System.nanoTime. JIT compilation, warmup, GC, CPU frequency và dữ liệu đầu vào có thể làm kết quả nhiễu.

Dùng JMH hoặc benchmark framework tương đương:
- Có warmup và nhiều measurement iteration.
- Có nhiều fork để tránh ảnh hưởng trạng thái JVM.
- So sánh sequential và parallel trên cùng dữ liệu.
- Dùng dữ liệu đại diện về kích thước, phân phối và độ phức tạp.
- Theo dõi allocation, GC, CPU utilization và throughput.
- Đo cả trường hợp key skew hoặc contention nếu workload có chúng.

## 13. Java 17: ví dụ pipeline an toàn

Ví dụ sau dùng record Order, filter và map độc lập, sau đó tính tổng và nhóm doanh thu. Các kết quả được tạo bằng terminal operation thay vì sửa collection bên ngoài.

~~~java
import java.util.List;
import java.util.Map;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

public class ParallelStreamSafety {
    record Order(
        String id,
        String storeId,
        String status,
        long amountInCents
    ) {
        boolean isPaid() {
            return "PAID".equals(status);
        }
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("O-1", "S-01", "PAID", 1200),
            new Order("O-2", "S-01", "PENDING", 800),
            new Order("O-3", "S-02", "PAID", 2500),
            new Order("O-4", "S-02", "PAID", 500)
        );

        long totalPaid = orders.parallelStream()
            .filter(Order::isPaid)
            .mapToLong(Order::amountInCents)
            .sum();

        Map<String, Long> totalsByStore =
            orders.parallelStream()
                .filter(Order::isPaid)
                .collect(Collectors.groupingBy(
                    Order::storeId,
                    Collectors.summingLong(Order::amountInCents)
                ));

        ConcurrentMap<String, Long> countsByStatus =
            orders.parallelStream()
                .collect(Collectors.groupingByConcurrent(
                    Order::status,
                    Collectors.counting()
                ));

        List<String> paidOrderIds = orders.parallelStream()
            .filter(Order::isPaid)
            .map(Order::id)
            .toList();

        System.out.println("totalPaid=" + totalPaid);
        System.out.println("totalsByStore=" + totalsByStore);
        System.out.println("countsByStatus=" + countsByStatus);
        System.out.println("paidOrderIds=" + paidOrderIds);
    }
}
~~~

Một kết quả có thể là:

~~~text
totalPaid=4200
totalsByStore={S-01=1200, S-02=3000}
countsByStatus={PAID=3, PENDING=1}
paidOrderIds=[O-1, O-3, O-4]
~~~

Thứ tự hiển thị của map không được đảm bảo. List được tạo từ ordered source bằng toList() giữ encounter order theo contract của stream. Nếu dùng nguồn không ordered hoặc gọi unordered(), không nên dựa vào thứ tự đó.

### 13.1. Những điều kiện ví dụ đang đáp ứng

- Predicate isPaid chỉ đọc trạng thái của Order.
- mapToLong chỉ đọc amountInCents.
- Không lambda nào sửa source collection.
- sum là phép tổng hợp có identity và combiner phù hợp.
- groupingBy tạo các container từng phần rồi merge.
- groupingByConcurrent được dùng cho số đếm trạng thái khi không cần thứ tự encounter.
- Kết quả được thu nhận sau pipeline, không ghi vào shared ArrayList.

Ví dụ dùng long cho amount theo cents. Hệ thống thực tế phải xác định giới hạn tổng để tránh overflow; nếu giá trị có thể vượt miền long, cần kiểu hoặc chiến lược tổng hợp khác.

## 14. Xử lý exception và cancellation

Parallel stream không phải transaction. Nếu một lambda ném exception:
- Terminal operation có thể kết thúc bằng exception.
- Một số task khác có thể đã bắt đầu hoặc tiếp tục một phần công việc.
- Side effect đã thực hiện không tự được rollback.
- Không nên giả định mọi worker bị dừng ngay lập tức.

Vì vậy, không đặt side effect không thể đảo ngược trong một pipeline song song nếu chưa có cơ chế idempotency, transaction hoặc bù trừ.

Nếu cần hủy công việc theo deadline, kiểm soát từng task, giới hạn concurrency hoặc quan sát completion riêng, ExecutorService, CompletableFuture hay reactive pipeline có thể phù hợp hơn.

## 15. Checklist trước khi bật parallel

| Câu hỏi | Điều kiện nên đạt |
| --- | --- |
| Source có chia partition hiệu quả không? | Spliterator có thể split cân bằng |
| Lambda có sửa source không? | Không |
| Lambda có shared mutable state không? | Không, hoặc được quản lý bằng contract rõ |
| Kết quả có phụ thuộc thứ tự không? | Nếu có, giữ order và dùng operation phù hợp |
| Reduce có associative và identity đúng không? | Có |
| Accumulator và combiner có tương thích không? | Có |
| Mutable result được tạo bằng collect không? | Có |
| Có blocking I/O không? | Tránh common pool hoặc giới hạn bằng cơ chế phù hợp |
| Workload đủ lớn không? | Lợi ích dự kiến vượt overhead |
| Có benchmark đại diện không? | Đã so sánh sequential/parallel |
| Có side effect không thể rollback không? | Có idempotency/transaction hoặc tách khỏi pipeline |

## 16. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Kết quả đếm thiếu | Nhiều worker tăng biến mutable dùng chung | Dùng count hoặc collector |
| List bị thiếu phần tử hoặc lỗi | Nhiều worker cùng add vào ArrayList | Dùng collect/toList |
| Tổng sai khi chạy song song | Reduce dùng phép không associative hoặc identity sai | Kiểm tra algebraic contract |
| Nội dung chuỗi bị lặp | Dùng mutable StringBuilder trong reduce | Dùng collect hoặc joining |
| Output đổi thứ tự | Dùng forEach trên parallel stream | Dùng forEachOrdered nếu thực sự cần |
| CPU không tăng throughput | Source khó split hoặc operation quá nhỏ | Đổi source/partition hoặc dùng tuần tự |
| Latency tăng toàn ứng dụng | Blocking task chiếm common pool | Tách I/O khỏi parallel stream |
| Nhiều task tranh chấp | Nested parallel stream hoặc nhiều pipeline đồng thời | Chọn một tầng parallelism, giới hạn executor |
| Kết quả double sai khác nhỏ | Thứ tự cộng floating-point thay đổi | Tolerance, BigDecimal hoặc deterministic algorithm |
| Side effect đã chạy dù pipeline lỗi | Parallel stream không có rollback | Transaction, idempotency hoặc tách side effect |

## 17. Bài tập thực hành

Một ứng dụng Java đọc 2 triệu Order từ bộ nhớ. Mỗi Order có orderId, storeId, status và amountInCents. Yêu cầu tính tổng doanh thu đã thanh toán theo cửa hàng và lấy danh sách orderId hợp lệ.

Một lập trình viên viết:

~~~java
List<String> paidIds = new ArrayList<>();
Map<String, Long> totals = new HashMap<>();

orders.parallelStream()
    .filter(order -> {
        if ("PAID".equals(order.status())) {
            paidIds.add(order.orderId());
            return true;
        }
        return false;
    })
    .forEach(order ->
        totals.merge(
            order.storeId(),
            order.amountInCents(),
            Long::sum
        )
    );
~~~

Hãy trả lời:

1. Chỉ ra các race condition trong đoạn code.
2. Viết lại pipeline để tạo paidIds bằng collector.
3. Viết lại phép tính totals bằng groupingBy và summingLong.
4. Nếu không cần thứ tự orderId, collector nào có thể cân nhắc?
5. Nếu amountInCents có thể làm tổng vượt long, cần thay đổi gì?
6. Nếu mỗi record phải gọi một API blocking để xác minh, parallel stream có còn là lựa chọn phù hợp không?
7. Giải thích vì sao dùng AtomicLong cho tổng không nhất thiết là cách tối ưu.
8. Nếu muốn in log theo encounter order, dùng operation nào và đánh đổi là gì?
9. Với phép tính trừ, có thể dùng reduce song song theo cách tương tự sum không? Giải thích.
10. Đề xuất benchmark để so sánh sequential và parallel cho workload này.

### Gợi ý đối chiếu

- paidIds là ArrayList dùng chung; totals là HashMap dùng chung. Cả hai đều bị nhiều worker sửa đồng thời.
- Dùng filter/map/toList để tạo danh sách ID.
- Dùng groupingBy(Order::storeId, summingLong(...)) để tạo tổng theo cửa hàng.
- groupingByConcurrent phù hợp khi không cần encounter order và collector downstream có semantics phù hợp.
- Kiểm tra overflow; dùng BigInteger hoặc BigDecimal nếu miền long không đủ.
- API blocking có thể chiếm common pool; nên dùng executor có giới hạn hoặc API bất đồng bộ.
- AtomicLong tránh lost update nhưng tạo contention và không cần thiết nếu có reduction.
- forEachOrdered giữ encounter order nhưng có thể giảm mức song song.
- Phép trừ không associative nên không thể dùng reduce song song tùy tiện.
- Benchmark cần warmup, nhiều lần đo, dữ liệu thực tế, cùng điều kiện JVM và theo dõi allocation/GC.

## 18. Ghi nhớ

- Parallel stream chia nguồn thành partition, xử lý các phần rồi combine kết quả.
- Lambda cần non-interfering và stateless để tránh race và kết quả phụ thuộc lịch thực thi.
- Không sửa source hoặc shared mutable collection trong pipeline.
- Reduce cần associative, identity đúng và accumulator/combiner tương thích.
- Mutable reduction nên dùng collect; Collector mô tả cách tạo, tích lũy và hợp nhất container.
- CONCURRENT và UNORDERED là contract, không phải nhãn để bật cho nhanh.
- forEach không bảo đảm encounter order; forEachOrdered có thể giảm lợi ích song song.
- Stateful operations như sorted và distinct có thể cần phối hợp hoặc buffer.
- Parallel stream phù hợp hơn với CPU-bound work có thể chia đều; blocking I/O cần concurrency được quản lý rõ.
- Common ForkJoinPool là tài nguyên dùng chung; nested parallelism và blocking có thể gây tranh chấp.
- Đo bằng benchmark có warmup và workload đại diện trước khi quyết định.

Khi chuyển một pipeline Java sang parallel, hãy kiểm tra **nguồn có chia được không, mỗi phép biến đổi có độc lập không, phép tổng hợp có thể kết hợp đúng không và thứ tự có phải là một phần của kết quả không**. Chỉ khi các điều kiện đó được đáp ứng, parallel stream mới vừa giữ đúng semantics vừa có cơ hội cải thiện hiệu năng.
