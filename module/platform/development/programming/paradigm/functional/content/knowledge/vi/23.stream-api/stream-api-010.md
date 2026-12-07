# `collect` và khác biệt với việc sửa một bộ tích lũy dùng chung

Một hệ thống cần đọc danh sách giao dịch, chỉ giữ những giao dịch đã được xác nhận, gom doanh thu theo cửa hàng và trả về một báo cáo. Trong Java, người viết chương trình có thể nghĩ tới hai cách:

~~~java
// Cách A: tự sửa một Map được tạo ngoài luồng.
Map<String, Long> totals = new HashMap<>();
transactions.parallelStream().forEach(tx ->
    totals.merge(tx.storeId(), tx.amountCents(), Long::sum)
);

// Cách B: mô tả phép gom bằng một Collector.
Map<String, Long> totalsByStore = transactions.parallelStream()
    .collect(Collectors.groupingBy(
        Transaction::storeId,
        Collectors.summingLong(Transaction::amountCents)
    ));
~~~

Cả hai đều có dấu hiệu **cập nhật một cấu trúc dữ liệu**. Nhưng chúng **khác nhau về hợp đồng và trách nhiệm**: ở cách A, nhiều callback có thể sửa **cùng một `HashMap`** từ bên ngoài và gây data race; ở cách B, Stream framework phối hợp **các container tích lũy do collector quản lý** rồi hợp nhất kết quả theo hợp đồng của `collect`.

**Lưu ý ngay:** cách B chưa tự bảo đảm không bao giờ tràn `long`, không tự xác nhận dữ liệu đầu vào và không biến mọi collector tùy viết thành thread-safe. Sự an toàn phụ thuộc việc dùng collector đúng hợp đồng và cách xây hàm lấy khóa/tính tiền.

Bài học thuộc chương **Stream API** của module **FUNCTIONAL_PROGRAMMING**. Nội dung kết nối tư duy **hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, tính kết hợp, đánh giá lười, tác dụng phụ** và những đánh đổi khi hiện thực phong cách hàm trong Java.

Sau khi học, bạn có thể:

- Giải thích vì sao `collect` là **terminal operation** cho *mutable reduction* có cấu trúc, khác với side effect tự phát lên biến dùng chung.
- Sử dụng đúng hai overload quan trọng của `collect`, cùng `Collector.of` và các collector chuẩn.
- Phân biệt `supplier`, `accumulator`, `combiner`, `finisher` và `Collector.Characteristics`.
- Giải thích vì sao **parallel stream không đòi một `ArrayList`/`HashMap` dùng chung**, trừ khi collector được thiết kế cho concurrent accumulation.
- Chọn `collect` hay `reduce` theo kiểu trạng thái và luật hợp thành; tránh dùng mutable identity với `reduce`.
- Tạo đầu ra không cho phép sửa, nhóm dữ liệu, xử lý khóa trùng, điều khiển thứ tự, kiểm tra tràn số và kiểm thử kết quả.

Các ví dụ dùng **Java 17 trở lên**, trừ đoạn ghi rõ là mã giả hoặc cần thêm dependency. Những snippet ngắn đặt trong cùng phạm vi minh họa; các ví dụ có `public class` được đánh dấu là chương trình độc lập.

## 1. Pipeline Stream và vai trò của phép `collect`

Stream API tách **nguồn dữ liệu**, **phép biến đổi trung gian** và **terminal operation**:

~~~text
Nguồn dữ liệu
  Collection / array / file lines / generated elements
           |
           v
    filter / map / flatMap
      (intermediate operations)
           |
           v
         collect
      (terminal operation)
           |
           v
  List / Set / Map / DTO / số liệu tổng hợp
~~~

Ví dụ:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of(" An ", "", "Bình", " Lan ");

List<String> normalized = names.stream()
    .map(String::trim)
    .filter(s -> !s.isEmpty())
    .collect(Collectors.toList());

System.out.println(normalized); // [An, Bình, Lan]
~~~

- `map` và `filter` là **intermediate operations**: xây mô tả pipeline; thông thường chúng chưa duyệt phần tử ngay.
- `collect` là **terminal operation**: kích hoạt việc tiêu thụ stream và trả kết quả tích lũy.
- Sau một terminal operation, **stream đó không được tái sử dụng**; muốn chạy pipeline lần nữa, tạo stream mới từ nguồn thích hợp.

Không nên nghĩ rằng `collect` chỉ có chức năng “đưa phần tử vào `List`”. Nó có thể tạo `Set`, `Map`, chuỗi, kết quả thống kê hoặc một **giá trị nghiệp vụ được tính từ nhiều phần tử**.

### 1.1. `collect` không được bảo đảm vô hại với mọi nguồn

Một stream vô hạn hoặc nguồn rất lớn có thể làm `collect(toList())` không kết thúc hoặc tiêu thụ quá nhiều bộ nhớ:

~~~java
// Không nên thu toàn bộ một stream vô hạn thành List:
// Stream.generate(() -> 1).collect(Collectors.toList());

List<Integer> firstFive = java.util.stream.Stream
    .generate(() -> 1)
    .limit(5)
    .toList();
~~~

Sự lười của các intermediate operations giúp **trì hoãn xử lý**, không tự đặt giới hạn số phần tử hay bộ nhớ cho terminal operation. Khi nguồn có thể vô hạn hoặc rất lớn, cần chiến lược giới hạn, streaming I/O hoặc tổng hợp có bộ nhớ hữu hạn.

## 2. Vì sao sửa một bộ tích lũy dùng chung bên ngoài thường sai?

Trong ví dụ sau, `result` được tạo **bên ngoài stream**, rồi callback thêm phần tử:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> values = List.of(1, 2, 3, 4);
List<Integer> result = new ArrayList<>();

values.forEach(value -> result.add(value * 2));
System.out.println(result); // [2, 4, 6, 8] trong ví dụ tuần tự
~~~

Đoạn code có thể cho kết quả dự kiến trong xử lý tuần tự. Nhưng callback **không độc lập về hiệu ứng**: nó sửa list được capture. Nếu caller còn tham chiếu tới `result`, sự thay đổi đó là **side effect quan sát được**.

Khi đổi thành parallel:

~~~java
List<Integer> values = java.util.stream.IntStream.range(0, 100_000)
    .boxed()
    .toList();

List<Integer> shared = new ArrayList<>();

values.parallelStream().forEach(shared::add); // NGUY HIỂM
~~~

`ArrayList.add` không được thiết kế cho nhiều luồng đồng thời mà không có phối hợp. Những tác vụ có thể cùng thay đổi `size` và vùng lưu trữ, gây **mất phần tử, sai số lượng, trạng thái không nhất quán hoặc lỗi runtime**. Không thể kết luận kết quả luôn có đúng 100.000 phần tử hoặc theo đúng thứ tự đầu vào.

### 2.1. `forEach` không tạo cơ chế tích lũy an toàn

`Stream.forEach` là terminal operation thực hiện hành động trên phần tử. Với parallel stream, nó **không hứa thứ tự encounter**, và hành động do người dùng cung cấp chịu trách nhiệm về đồng bộ nếu truy cập trạng thái dùng chung.

~~~java
// Có thể in không theo thứ tự 1,2,3,4.
List.of(1, 2, 3, 4).parallelStream()
    .forEach(System.out::println);
~~~

`forEachOrdered` duy trì **thứ tự encounter của hành động** đối với ordered stream, nhưng đó không phải giải pháp tổng quát cho tích lũy: việc dùng side effect vẫn khó hợp thành, khó kiểm thử và có thể làm mất lợi ích song song.

### 2.2. Dùng `Collections.synchronizedList` có đủ không?

~~~java
List<Integer> synchronizedResult =
    java.util.Collections.synchronizedList(new ArrayList<>());

values.parallelStream().forEach(synchronizedResult::add);
~~~

Ở đây, mỗi thao tác `add` được đồng bộ theo cơ chế của wrapper, nên giảm lỗi data race cho hành động đơn lẻ. **Nhưng thiết kế vẫn không tương đương với một collector tốt**:

- Mọi worker tranh chấp **một khóa/container chung**.
- Thứ tự thêm phần tử không nhất thiết là thứ tự nguồn.
- Pipeline có side effect tới state ngoài, khó tái sử dụng như phép biến đổi dữ liệu thuần.
- Chuỗi hành động phức tạp hơn một lần `add` có thể cần đồng bộ trên **toàn bộ giao dịch logic**, không chỉ từng lời gọi.
- Hiệu năng có thể tệ hơn collect theo phân vùng rồi merge.

**Kết luận:** đồng bộ hóa có thể làm một dạng shared mutation an toàn về race, nhưng không tự biến nó thành **mutable reduction đúng nghĩa theo hợp đồng Collector**.

## 3. `collect` cho phép mutation có kiểm soát bên trong phép reduction

Đây là điểm thường gây hiểu lầm: **`collect` không cấm mọi mutation**. Thực tế, nó thường **dùng một container mutable** để tích lũy dữ liệu.

~~~java
List<Integer> doubled = List.of(1, 2, 3, 4).parallelStream()
    .map(n -> n * 2)
    .collect(java.util.stream.Collectors.toList());
~~~

Mô hình phổ biến khi chạy song song:

~~~text
Nguồn có thứ tự: 1  2  3  4
                |      |
           phân vùng A  phân vùng B
                |      |
             map *2  map *2
                |      |
         container A  container B
           [2,4]       [6,8]
                \       /
                 \     /
                  merge
                    |
                [2,4,6,8]
~~~

Đây là **sơ đồ khái niệm**, không phải cam kết mỗi worker có đúng một container hay stream luôn được chia thành hai phần. Thực thi có thể sử dụng nhiều mức phân vùng, nhiều container và thứ tự kết hợp khác nhau.

Với collector **không có characteristic `CONCURRENT`**, cơ chế reduction của Stream đảm bảo các container kết quả trung gian được xử lý theo kiểu **thread confinement** phù hợp với hợp đồng: không yêu cầu chính container `ArrayList` phải thread-safe chỉ vì pipeline được chạy song song. Sau đó, combiner hợp nhất các phần kết quả.

**Không nên** tận dụng điều này để đưa một `ArrayList` duy nhất vào mọi lần supplier. Supplier phải tạo/trao một container hợp lệ cho phép tính mới, không trả tham chiếu singleton dùng chung khiến các nhánh cùng sửa một nơi.

### 3.1. Vì sao vẫn là tư duy FP?

Một phép tính có thể sử dụng **mutable state cục bộ, không thoát ra ngoài** để tối ưu hiệu năng mà vẫn có **hành vi quan sát giống hàm thuần**: cùng dữ liệu vào cho cùng kết quả, không sửa nguồn, không tác động biến toàn cục.

Đây là phân biệt giữa:

- **Mutation nội bộ được kiểm soát**, chỉ là kỹ thuật triển khai để tạo giá trị trả ra.
- **Side effect chia sẻ hoặc quan sát được**, như ghi biến ngoài, gọi database, cập nhật cache chung, in log ở mỗi phần tử.

Không phải cứ viết `ArrayList::add` là vi phạm FP; quan trọng là **ai sở hữu container**, **ai có thể quan sát việc sửa**, và **phép reduction có tuân luật hợp thành hay không**.

## 4. Overload ba tham số của `Stream.collect`

Java có một overload nhận trực tiếp ba hành vi:

~~~java
<R> R collect(
    java.util.function.Supplier<R> supplier,
    java.util.function.BiConsumer<R, ? super T> accumulator,
    java.util.function.BiConsumer<R, R> combiner
)
~~~

Trong đó:

| Thành phần | Vai trò | Hợp đồng cần giữ |
| --- | --- | --- |
| `supplier` | Tạo container kết quả mới | Không đưa một container dùng chung từ bên ngoài cho mọi nhánh |
| `accumulator` | Gắn một phần tử vào container của nhánh hiện tại | Cập nhật đúng container được truyền; không tự sửa trạng thái toàn cục |
| `combiner` | Kết hợp hai container kết quả trung gian | Gộp đầy đủ, đúng luật; trong overload này kiểu trả về là `void` |

Ví dụ thu các chuỗi thành list:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> words = List.of("alpha", "beta", "gamma");

ArrayList<String> result = words.parallelStream().collect(
    ArrayList::new,
    ArrayList::add,
    ArrayList::addAll
);

System.out.println(result); // [alpha, beta, gamma]
~~~

`ArrayList::new` là **supplier tạo container cho phép tích lũy**; `ArrayList::add` thêm từng phần tử; `ArrayList::addAll` **merge container thứ hai vào thứ nhất**.

Phương thức `add`/`addAll` trả boolean, nhưng method reference vẫn có thể thích nghi với `BiConsumer` có return `void` vì kết quả trả về bị bỏ qua trong ngữ cảnh phương thức có kiểu thích hợp.

### 4.1. Viết rõ bằng lambda

~~~java
ArrayList<String> another = words.parallelStream().collect(
    () -> new ArrayList<String>(),
    (list, item) -> {
        list.add(item);
    },
    (left, right) -> {
        left.addAll(right);
    }
);
~~~

Cả `result` và `another` đại diện cho cùng một nội dung theo thứ tự encounter của list đầu vào. Chúng là **hai đối tượng được tạo riêng bởi hai phép terminal operation**.

**Không được dùng cùng một `Stream` sau khi đã collect**. Mỗi đoạn trên gọi `words.parallelStream()` để tạo stream mới từ một `List` có thể duyệt nhiều lần.

### 4.2. Lỗi phổ biến: supplier trả lại object bên ngoài

~~~java
ArrayList<String> shared = new ArrayList<>();

// SAI: mọi yêu cầu supplier đều trả cùng một ArrayList.
ArrayList<String> broken = words.parallelStream().collect(
    () -> shared,
    ArrayList::add,
    ArrayList::addAll
);
~~~

Collector không còn kiểm soát các vùng tích lũy riêng biệt. Nhiều nhánh có thể sửa cùng object; khi combiner được gọi với **cùng đối tượng ở cả hai phía**, `left.addAll(right)` có thể nhân đôi dữ liệu ngoài ý muốn. Thực thi tuần tự có thể che lỗi này nhưng không làm thiết kế hợp lệ.

### 4.3. Không nhầm `collect` ba tham số với `reduce` ba tham số

Overload `reduce` tổng quát có kiểu khác:

~~~java
<U> U reduce(
    U identity,
    java.util.function.BiFunction<U, ? super T, U> accumulator,
    java.util.function.BinaryOperator<U> combiner
)
~~~

`reduce` kỳ vọng **trả lại giá trị tích lũy** và thỏa các luật với `identity`; `collect` ba tham số chuyên cho **mutable result container** được tạo bằng supplier. Sự khác nhau sẽ được phân tích riêng ở mục 10.

## 5. Tạo một `Collector` bằng `Collector.of`

Overload còn lại:

~~~java
<R, A> R collect(java.util.stream.Collector<? super T, A, R> collector)
~~~

`Collector<T,A,R>` có:

- `T`: kiểu phần tử nguồn.
- `A`: kiểu container tích lũy **trung gian**.
- `R`: kiểu **kết quả cuối cùng** trả về.

Không bắt buộc `A` và `R` giống nhau. Đây là chìa khóa cho phép **mutation cục bộ để tính toán**, nhưng trả một **DTO bất biến hoặc object miền**.

### 5.1. Năm thành phần của Collector

| Thành phần | Dạng chức năng | Ý nghĩa |
| --- | --- | --- |
| `supplier` | `() -> A` | Tạo `A` ban đầu |
| `accumulator` | `(A,T) -> void` | Gộp một phần tử vào `A` |
| `combiner` | `(A,A) -> A` | Hợp nhất hai trạng thái trung gian và trả container được giữ lại |
| `finisher` | `A -> R` | Chuyển container thành kết quả cuối |
| `characteristics` | Các cờ mô tả tính chất | Tuyên bố cách thu gom có thể được thực hiện an toàn |

Khác biệt đáng nhớ:

~~~text
Stream.collect(supplier, accumulator, combiner)
   combiner: BiConsumer<R,R> -> void

Collector.of(supplier, accumulator, combiner, finisher)
   combiner: BinaryOperator<A> -> A
   finisher: Function<A,R> -> R
~~~

Với `Collector.of`, **combiner phải trả về container đại diện cho kết quả đã gộp**. Nếu dùng một container mutable bên trái, thường trả `left` sau khi sửa nó.

### 5.2. Custom collector tạo kết quả không cho phép sửa

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collector;

Collector<String, ArrayList<String>, List<String>> snapshotCollector =
    Collector.of(
        ArrayList::new,
        ArrayList::add,
        (left, right) -> {
            left.addAll(right);
            return left;
        },
        List::copyOf
    );

List<String> snapshot = List.of("A", "B", "C")
    .parallelStream()
    .collect(snapshotCollector);

System.out.println(snapshot); // [A, B, C]
// snapshot.add("D");          // UnsupportedOperationException
~~~

**Lưu ý:** `List.copyOf` không cho phép phần tử `null`; collector trên phù hợp khi nguồn không có null. Nó tạo kết quả không cho sửa cấu trúc list, nhưng **không deep-freeze** object phần tử nếu chúng mutable.

Không được gắn `IDENTITY_FINISH` cho collector này, vì `ArrayList<String>` trung gian **phải trải qua `List.copyOf`** mới thành kết quả theo hợp đồng.

## 6. `supplier`, `accumulator`, `combiner` và `finisher` qua ví dụ tính tổng

Giả sử ta muốn số bản ghi và tổng tiền của các giao dịch. Một `Collector` tùy biến có thể dùng một container mutable **chỉ trong nội bộ**, rồi trả record bất biến.

~~~java
import java.util.List;
import java.util.stream.Collector;

public final class SalesCollectorDemo {
    record Sale(String id, long cents) {}
    record Summary(long count, long totalCents) {}

    static final class SummaryBox {
        long count;
        long totalCents;

        void add(Sale sale) {
            if (sale.cents() < 0) {
                throw new IllegalArgumentException("Negative sale");
            }
            count = Math.addExact(count, 1L);
            totalCents = Math.addExact(totalCents, sale.cents());
        }

        SummaryBox combine(SummaryBox other) {
            count = Math.addExact(count, other.count);
            totalCents = Math.addExact(totalCents, other.totalCents);
            return this;
        }

        Summary finish() {
            return new Summary(count, totalCents);
        }
    }

    static Collector<Sale, SummaryBox, Summary> summarize() {
        return Collector.of(
            SummaryBox::new,
            SummaryBox::add,
            SummaryBox::combine,
            SummaryBox::finish
        );
    }

    public static void main(String[] args) {
        List<Sale> sales = List.of(
            new Sale("S1", 12_000),
            new Sale("S2", 5_000),
            new Sale("S3", 3_000)
        );

        Summary summary = sales.parallelStream().collect(summarize());
        System.out.println(summary); // Summary[count=3, totalCents=20000]
    }
}
~~~

Chương trình dùng Java 17, không cần thư viện bên ngoài. **Điều kiện miền:** số tiền mỗi bản ghi không âm và tổng phù hợp phạm vi `long`. `Math.addExact` biến tràn số thành lỗi có thể nhận diện, không âm thầm tạo số âm; luật tổng của collector phù hợp trong miền dữ liệu mà các tổng trung gian hợp lệ.

Các giai đoạn:

~~~text
Sale(S1,12000)       Sale(S2,5000)  Sale(S3,3000)
      |                    |              |
      v                    v              v
SummaryBox A           SummaryBox B    SummaryBox C
 count 1                count 1        count 1
 total 12000            total 5000     total 3000
      \                    /              /
       \                 combine         /
        \                  /             /
             combined box
             count 3 / total 20000
                      |
                    finish
                      v
             Summary(3,20000)
~~~

Các nhánh và thứ tự hợp nhất ở sơ đồ chỉ mang tính minh họa. Trong thực thi thực tế, mỗi container có thể tích lũy nhiều bản ghi và combiner chạy theo cây phân chia bất kỳ.

**Lợi ích thiết kế:** caller nhận `Summary` là **giá trị kết quả**, không có tham chiếu tới `SummaryBox` cho phép sửa bên ngoài. Nếu thay đổi chiến lược tích lũy, API trả về có thể giữ nguyên.

### 6.1. Vì sao không dùng `AtomicLong` để giải quyết mọi thứ?

Một cách làm khác là một `AtomicLong` dùng chung, rồi cho mọi phần tử gọi `addAndGet`. Dù thao tác riêng trên `AtomicLong` an toàn hơn phép tăng biến `long` không đồng bộ, nó vẫn là **shared mutation**, có thể gây contention, khó gộp nhiều chỉ số theo một ảnh chụp nhất quán và làm logic phụ thuộc trạng thái ngoài.

Trong bài toán tổng hợp thuần, **tích lũy theo nhánh rồi combine** thường rõ ràng và dễ mở rộng hơn. `AtomicLong` có thể phù hợp cho **counter vận hành hoặc metric** được chia sẻ có chủ đích, nhưng đó là bài toán khác.

## 7. Luật hợp thành của Collector: không thể viết combiner tùy tiện

Để collector cho kết quả tương đương khi đổi cách phân chia dữ liệu, các hàm thành phần phải thỏa **luật đồng nhất và kết hợp** theo hợp đồng Collector.

Gọi `A0` là container rỗng do supplier tạo; `accumulate(A, t)` là thêm phần tử `t`; `combine(A,B)` là gộp container.

### 7.1. Luật identity

Gộp một kết quả đã tích lũy với **container rỗng mới** không được làm đổi kết quả quan sát:

~~~text
combine(accumulated, supplier())
    ≈ accumulated
~~~

Ký hiệu `≈` nói về **tính tương đương theo kết quả Collector**, không bắt buộc cùng reference object, vì combiner có thể trả một container khác.

### 7.2. Luật associativity

Cách phân chia stream thành các nhánh khác nhau phải cho **kết quả cuối tương đương**:

~~~text
  accumulate sequentially [a, b, c, d]
              ≈
  combine(accumulate [a,b], accumulate [c,d])
              ≈
  combine(combine([a], [b]), combine([c], [d]))
~~~

Đây không phải luật “cứ gộp tùy thứ tự là đúng”. Với collector có **encounter order**, combiner phải giữ **thứ tự tương đối của các phân đoạn** khi cần. Ví dụ, nối `[a,b]` với `[c,d]` thành `[a,b,c,d]`, không được đảo thành `[c,d,a,b]` nếu hợp đồng yêu cầu giữ encounter order.

### 7.3. Combiner sai: bỏ mất nhánh phải

~~~java
// Mã sai cho Collector.of:
(left, right) -> left
~~~

Khi xử lý tuần tự, có thể không thấy vấn đề vì combiner hiếm khi được gọi. Khi parallel, dữ liệu tích lũy trong `right` bị bỏ, khiến kết quả thiếu phần tử.

### 7.4. Combiner sai: cộng số lượng bằng số bản ghi *đã thấy trong một nhánh*

~~~text
countA = 3, countB = 4

Đúng: countTotal = 3 + 4 = 7
Sai:  countTotal = 3 + 1 = 4
~~~

Nếu accumulator cộng 1 cho mỗi phần tử, combiner phải cộng **toàn bộ count của nhánh kia**, không tự giả định nhánh kia chỉ chứa một phần tử.

### 7.5. Các luật không bảo vệ được một hàm lấy khóa có side effect

Collector có supplier/combiner đúng vẫn có thể cho kết quả không đáng tin nếu `Transaction::amountCents` thực chất đọc **giá trị thay đổi**, hoặc classifier gọi I/O. Các hàm hành vi người dùng đưa vào pipeline cần **non-interfering**, không sửa nguồn đang xử lý và tốt nhất **stateless** theo yêu cầu Stream API.

## 8. Collector Characteristics: `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH`

`Collector.Characteristics` cho framework biết một số tính chất có thể sử dụng để tối ưu hóa.

| Characteristic | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| `CONCURRENT` | Accumulator có thể được gọi đồng thời từ nhiều luồng lên **cùng result container** | Mọi callback khác của pipeline đều thread-safe |
| `UNORDERED` | Phép reduction không cam kết giữ encounter order | Có quyền tạo kết quả số học sai hoặc bỏ phần tử |
| `IDENTITY_FINISH` | Finisher về thực chất là phép đồng nhất với kiểu kết quả thích hợp | Có thể bỏ finisher có logic xử lý thật |

**Không tự đánh dấu `CONCURRENT`** cho một collector dùng `ArrayList`, `HashMap` hoặc accumulator không thread-safe. Nếu dùng nhãn sai, framework có thể thực hiện concurrent accumulation trên cùng container và tạo race.

### 8.1. `CONCURRENT` không bắt buộc stream chạy song song

Collector có đặc tính `CONCURRENT` chỉ nói về **khả năng tích lũy đồng thời** của collector. Pipeline có thực hiện song song hay không còn phụ thuộc nguồn, lựa chọn `parallel()`, terminal operation và kế hoạch thực thi.

Với concurrent collector **không `UNORDERED`**, framework cũng phải quan tâm encounter order; không nên suy ra nó luôn gom tất cả luồng vào một container chung ở mọi trường hợp.

### 8.2. Tại sao `Collector.of(..., finisher)` không phải `IDENTITY_FINISH`?

~~~java
Collector<String, ArrayList<String>, List<String>> collector =
    Collector.of(
        ArrayList::new,
        ArrayList::add,
        (a, b) -> {
            a.addAll(b);
            return a;
        },
        List::copyOf
    );
~~~

Finisher **đổi container mutable thành kết quả không cho sửa**, vì vậy không được khai `IDENTITY_FINISH`. Nếu khai sai, có thể khiến kết quả quan sát khác với hợp đồng hoặc dẫn tới lỗi kiểu khi runtime bỏ qua phép hoàn thiện.

### 8.3. Khi nào `UNORDERED` là quyết định hợp lý?

Tính tổng tiền không phụ thuộc thứ tự trong miền số học không tràn; một `Set` không dựa vào thứ tự của nguồn. Với những phép tích lũy này, có thể không cần encounter order.

Nhưng danh sách hiển thị, chuỗi nối và việc giữ “bản ghi đầu tiên” thường cần quy tắc thứ tự rõ. Đánh dấu `UNORDERED` chỉ để có cảm giác tối ưu có thể làm mất yêu cầu nghiệp vụ.

## 9. Collector và các hàm bậc cao

`Collectors` là nhà máy tạo **hành vi thu gom**, còn `Stream.collect` nhận hành vi đó để thực thi. Ví dụ:

~~~java
import java.util.List;
import java.util.stream.Collectors;

record User(String id, String department, boolean active) {}

List<User> users = List.of(
    new User("U1", "Tech", true),
    new User("U2", "Sales", false),
    new User("U3", "Tech", true)
);

java.util.Map<String, Long> activeCounts = users.stream()
    .filter(User::active)
    .collect(Collectors.groupingBy(
        User::department,
        Collectors.counting()
    ));
~~~

`User::department` là **classifier function**, `Collectors.counting()` là một downstream collector và `groupingBy` tạo collector mới bằng cách kết hợp hai ý tưởng. Đây là tư duy **hàm bậc cao**: một hàm có thể nhận và trả các đối tượng mô tả hành vi.

**Cần phân biệt:** `Collector` không phải một Monad giống `Maybe`/`IO` theo nghĩa cấu trúc tùy ý; ta có thể nhận ra tinh thần hợp thành nhưng không nên tự gán các luật Functor/Monad cho API `Collectors` mà không có định nghĩa và chứng minh riêng.

## 10. `reduce` và `collect`: khi nào chọn cái nào?

`reduce` và `collect` đều là terminal operations tổng hợp phần tử, nhưng **mô hình tích lũy** thường khác nhau.

### 10.1. `reduce` bằng giá trị bất biến

~~~java
import java.util.List;

int sum = List.of(1, 2, 3, 4).parallelStream()
    .reduce(0, Integer::sum);

System.out.println(sum); // 10
~~~

Trong bài toán này:

- `0` là **identity** của phép cộng.
- `Integer::sum` là phép nối hai giá trị int.
- Kết quả mới được trả ra, không cần sửa container dùng chung.

Với những kiểu như `BigInteger`:

~~~java
import java.math.BigInteger;
import java.util.List;

BigInteger total = List.of(
    BigInteger.valueOf(10),
    BigInteger.valueOf(20),
    BigInteger.valueOf(30)
).parallelStream().reduce(BigInteger.ZERO, BigInteger::add);

System.out.println(total); // 60
~~~

`BigInteger` là immutable; phép `add` trả giá trị mới. Phép cộng nguyên chính xác có luật kết hợp phù hợp, không phải đoán tính kết hợp của số thực dấu phẩy động.

### 10.2. `collect` cho phép xây container

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> doubled = List.of(1, 2, 3, 4).stream()
    .map(n -> n * 2)
    .collect(Collectors.toList());
~~~

Thay vì nhiều lần tạo toàn bộ list mới cho mỗi phép nối, collector có thể dùng `ArrayList` trung gian mutable để tích lũy hiệu quả.

### 10.3. Anti-pattern: dùng mutable identity cho `reduce`

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> numbers = List.of(1, 2, 3, 4);

// SAI, đặc biệt khi parallel:
List<Integer> wrong = numbers.parallelStream()
    .reduce(
        new ArrayList<Integer>(),
        (acc, n) -> {
            acc.add(n);
            return acc;
        },
        (left, right) -> {
            left.addAll(right);
            return left;
        }
    );
~~~

Vấn đề nằm ở **identity là một object mutable có thể được tái sử dụng giữa nhiều nhánh**. Trong `reduce`, accumulator được kỳ vọng tạo giá trị kết quả theo hợp đồng hàm, không được sửa một identity chia sẻ rồi trả lại như cách trên. Khi parallel, code có thể gây race và nhân đôi phần tử khi gộp.

**Thay bằng**:

~~~java
List<Integer> correct = numbers.parallelStream()
    .collect(java.util.stream.Collectors.toList());
~~~

Hoặc dùng overload `collect(ArrayList::new, ArrayList::add, ArrayList::addAll)` nếu cần container cụ thể.

### 10.4. `reduce` với phép toán không kết hợp

~~~java
int result = List.of(10, 3, 2).stream()
    .reduce(0, (a, b) -> a - b);
~~~

Phép trừ **không kết hợp**; thứ tự nhóm ảnh hưởng kết quả. Do đó, không thể coi phép này là reduction đúng nghĩa **phân chia tùy ý rồi kết hợp song song** với cùng ngữ nghĩa. Chạy tuần tự có thể cho một số cụ thể nhưng không khiến phép toán hợp lệ cho mọi chiến lược song song.

Với `double`, phép cộng cũng có thể không kết hợp theo phép tính máy vì làm tròn. Cần phân biệt **luật số học lý tưởng** và **hành vi dấu phẩy động thực tế** khi yêu cầu tính lặp lại giữa các lần chạy hoặc khi đổi mức song song.

## 11. `Collectors.toList`, `Stream.toList` và `toCollection`: khác biệt quan trọng

Ba cách thường bị dùng như thể có cùng hợp đồng:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> source = List.of(3, 1, 2);

List<Integer> a = source.stream().collect(Collectors.toList());
List<Integer> b = source.stream().toList();
ArrayList<Integer> c = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));
~~~

| API | Điều được bảo đảm đáng chú ý |
| --- | --- |
| `Collectors.toList()` | Thu phần tử vào `List`; **không cam kết** kiểu triển khai cụ thể, khả năng sửa, serializability hay thread safety |
| `Stream.toList()` (Java 16+) | Trả `List` **không cho sửa cấu trúc**; có thể chứa `null` theo hợp đồng Stream.toList |
| `Collectors.toCollection(ArrayList::new)` | Tạo một `ArrayList` được yêu cầu bằng supplier; là danh sách **mutable** |
| `Collectors.toUnmodifiableList()` (Java 10+) | Trả danh sách không cho sửa cấu trúc và **không cho phép `null`** |

**Không được** suy từ một JDK mà `Collectors.toList()` đang trả `ArrayList` rằng đây là hợp đồng Java cho mọi phiên bản.

### 11.1. Kết quả `Stream.toList()` không biến các phần tử thành bất biến

~~~java
import java.util.List;

final class Box {
    int value;
    Box(int value) { this.value = value; }
}

Box element = new Box(5);
List<Box> result = List.of(element).stream().toList();

// result.add(new Box(6)); // UnsupportedOperationException
element.value = 10;        // Object được tham chiếu vẫn mutable.
System.out.println(result.get(0).value); // 10
~~~

Đây là phân biệt giữa **unmodifiable collection structure** và **deep immutability của dữ liệu**.

### 11.2. Null trong các collector

~~~java
import java.util.Arrays;

List<String> nullable = Arrays.asList("A", null, "B");

List<String> supportsNull = nullable.stream().toList();
// Không nên dùng toUnmodifiableList() nếu có null:
// nullable.stream().collect(Collectors.toUnmodifiableList());
~~~

Nếu miền **không cho phép null**, nên validate ở biên hoặc có chính sách lọc/chuyển rõ; không nên chọn collector theo hành vi ném lỗi rồi xem đó là quy tắc nghiệp vụ duy nhất.

## 12. `toSet`, `toUnmodifiableSet` và `distinct`

~~~java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

List<String> codes = List.of("A", "B", "A");

Set<String> unique = codes.stream()
    .collect(Collectors.toSet());
System.out.println(unique.size()); // 2

List<String> distinctList = codes.stream().distinct().toList();
System.out.println(distinctList); // [A, B]
~~~

`toSet()` không hứa một loại `Set` cụ thể hoặc thứ tự duyệt. `distinct()` loại phần tử trùng theo `equals`/`hashCode`; với ordered stream, nó giữ **lần xuất hiện đầu tiên** của mỗi nhóm tương đương, nhưng điều đó không áp dụng tương tự cho unordered stream.

Nếu muốn một `Set` có chính sách cụ thể:

~~~java
import java.util.LinkedHashSet;

LinkedHashSet<String> encounterOrderSet = codes.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));
~~~

Với luồng có encounter order và phép thu gom đúng hợp đồng, `LinkedHashSet` duy trì thứ tự chèn. Nếu yêu cầu thứ tự đầu ra độc lập nguồn, dùng comparator hoặc sắp xếp riêng sau đó.

`Collectors.toUnmodifiableSet()` trả Set không cho sửa và từ chối null; với những phần tử trùng bằng nhau, không nên phụ thuộc **instance nào được giữ** nếu điều đó chưa được API cam kết. Nếu cần quy tắc “giữ bản ghi đầu tiên”, nên chọn mô hình có encounter order và một cơ chế xử lý trùng phù hợp.

## 13. `toMap`: khóa trùng, hàm merge và kiểu Map

`Collectors.toMap(keyMapper, valueMapper)` dùng equality của khóa để phát hiện **trùng key**. Nếu hai phần tử ánh xạ tới cùng key mà không cung cấp merge function, Java sẽ ném `IllegalStateException`.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Sale(String store, long cents) {}

List<Sale> sales = List.of(
    new Sale("HCM", 100),
    new Sale("HN", 200),
    new Sale("HCM", 300)
);

// Lỗi: store HCM xuất hiện hai lần.
// Map<String, Long> wrong = sales.stream().collect(
//     Collectors.toMap(Sale::store, Sale::cents)
// );
~~~

Nếu muốn gộp doanh thu:

~~~java
Map<String, Long> revenue = sales.stream().collect(
    Collectors.toMap(
        Sale::store,
        Sale::cents,
        (oldValue, newValue) -> Math.addExact(oldValue, newValue)
    )
);

System.out.println(revenue.get("HCM")); // 400
~~~

Tại đây:

- `Sale::store` tạo **key**.
- `Sale::cents` tạo **value**.
- Hàm merge quy định xử lý **hai value thuộc cùng key**.

**`Math.addExact`** phát hiện overflow. Nếu có số âm và số dương rất lớn, thứ tự nhóm phép cộng có thể ảnh hưởng thời điểm overflow; cần giới hạn miền dữ liệu hoặc dùng `BigInteger` khi yêu cầu kết quả tính toán chính xác cho mọi tổng có thể có.

### 13.1. Chọn Map implementation rõ ràng

~~~java
import java.util.LinkedHashMap;

Map<String, Long> insertionOrder = sales.stream().collect(
    Collectors.toMap(
        Sale::store,
        Sale::cents,
        Long::sum,
        LinkedHashMap::new
    )
);
~~~

Tham số thứ tư cho phép tạo kiểu Map cụ thể. **`LinkedHashMap`** thường hữu ích khi trình bày các khóa theo thứ tự chèn trong một pipeline tuần tự có encounter order.

Với parallel stream, cần hiểu việc các nhánh hợp nhất map và các điều kiện bảo đảm encounter order. Nếu thứ tự **phải xác định độc lập nguồn**, tốt hơn là sắp xếp kết quả bằng một comparator/key chuẩn sau khi collect.

### 13.2. `toUnmodifiableMap` và null

~~~java
Map<String, Long> immutableMap = sales.stream().collect(
    Collectors.toUnmodifiableMap(
        Sale::store,
        Sale::cents,
        Long::sum
    )
);
~~~

Collector này tạo map không cho sửa và **không chấp nhận key/value null**. Nó cũng cần xử lý key trùng theo hàm merge ở overload trên.

Đừng coi unmodifiable map là deep-immutable nếu object value bên trong có trạng thái có thể thay đổi.

## 14. `groupingBy` và `partitioningBy`: tích lũy theo nhóm

Nếu mục tiêu là **gom phần tử theo khóa** và tính riêng trong từng nhóm, `Collectors.groupingBy` thường diễn đạt nghiệp vụ rõ hơn một `Map` được sửa thủ công trong callback.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Employee(String id, String department, int years) {}

List<Employee> employees = List.of(
    new Employee("E1", "Tech", 5),
    new Employee("E2", "Sales", 4),
    new Employee("E3", "Tech", 2)
);

Map<String, List<Employee>> byDepartment = employees.stream()
    .collect(Collectors.groupingBy(Employee::department));

System.out.println(byDepartment.get("Tech").size()); // 2
~~~

Mỗi phần tử đi qua **classifier `Employee::department`** để chọn khóa nhóm. Một downstream collector mặc định lưu những phần tử trong nhóm vào list. Muốn đếm thay vì giữ mọi phần tử:

~~~java
Map<String, Long> countByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.counting()
    ));

System.out.println(countByDepartment.get("Tech")); // 2
~~~

Sự khác nhau rất lớn về bộ nhớ: `groupingBy(..., toList())` cần giữ mọi phần tử, còn `groupingBy(..., counting())` chỉ cần các bộ đếm theo khóa. Nếu cuối cùng chỉ cần thống kê, **đừng mặc định thu toàn bộ danh sách trước rồi mới đếm**.

### 14.1. `partitioningBy`: hai nhóm theo điều kiện boolean

~~~java
Map<Boolean, List<Employee>> partitioned = employees.stream()
    .collect(Collectors.partitioningBy(e -> e.years() >= 4));

System.out.println(partitioned.get(true).size());  // 2
System.out.println(partitioned.get(false).size()); // 1
~~~

Khác `groupingBy` với một classifier trả boolean, `partitioningBy` trả map có **cả hai khóa `true` và `false`** theo hợp đồng, ngay cả khi một nhóm không có phần tử.

~~~java
Map<Boolean, Long> counts = employees.stream()
    .collect(Collectors.partitioningBy(
        e -> e.years() >= 4,
        Collectors.counting()
    ));
~~~

Đây là ví dụ về **hợp thành các phép reduction**: partition theo điều kiện, rồi cho mỗi partition chạy một collector khác.

### 14.2. Thứ tự map và kiểu collection

`groupingBy` mặc định **không hứa** trả `HashMap` cụ thể, không hứa iteration order và không hứa thread safety của map kết quả.

Nếu muốn có map giữ thứ tự chèn khóa với một nguồn tuần tự có encounter order:

~~~java
import java.util.LinkedHashMap;

Map<String, List<Employee>> orderedGroups = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        LinkedHashMap::new,
        Collectors.toList()
    ));
~~~

Trong môi trường cần thứ tự kết quả **không phụ thuộc thứ tự dữ liệu đầu vào**, nên sắp xếp các khóa bằng comparator ở bước kết quả hoặc dùng `TreeMap` với chính sách null/collation phù hợp, thay vì chỉ hy vọng map duyệt đúng ý.

## 15. Downstream collectors: `mapping`, `filtering`, `collectingAndThen`, `teeing`

Một trong các lợi ích lớn nhất của `collect` là **có thể hợp thành phép thu gom**.

### 15.1. `mapping`: đổi giá trị ở trong từng nhóm

~~~java
Map<String, List<String>> idsByDepartment = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(
            Employee::id,
            Collectors.toList()
        )
    ));

System.out.println(idsByDepartment.get("Tech")); // [E1, E3]
~~~

`mapping` chuyển mỗi `Employee` trong một nhóm thành `String id` trước khi đưa vào collector của nhóm. Đây là cách viết biểu diễn rõ **nhóm theo một khóa, thu về một giá trị khác**.

### 15.2. `filtering` downstream khác `Stream.filter` trước grouping

~~~java
Map<String, List<String>> experienced = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.filtering(
            e -> e.years() >= 5,
            Collectors.mapping(Employee::id, Collectors.toList())
        )
    ));
~~~

Vì phần tử được **đưa vào nhóm trước khi downstream filtering** được thực hiện, khóa `Sales` có thể vẫn xuất hiện với list rỗng nếu có Sales nhưng không ai đạt điều kiện. Ngược lại:

~~~java
Map<String, List<Employee>> preFiltered = employees.stream()
    .filter(e -> e.years() >= 5)
    .collect(Collectors.groupingBy(Employee::department));
~~~

Sau khi filter **trước** grouping, những phòng ban không có phần tử đạt điều kiện **không xuất hiện**. Hai cách khác nhau về **ngữ nghĩa tập khóa**; hãy chọn theo yêu cầu nghiệp vụ.

### 15.3. `collectingAndThen`: hoàn thiện kết quả nhóm

~~~java
Map<String, List<String>> frozenIds = employees.stream()
    .collect(Collectors.groupingBy(
        Employee::department,
        Collectors.mapping(
            Employee::id,
            Collectors.collectingAndThen(
                Collectors.toList(),
                List::copyOf
            )
        )
    ));
~~~

`collectingAndThen` chạy một **finisher bổ sung** sau collector bên trong. Mỗi list nhóm ở đây trở thành list **không cho sửa cấu trúc**. Bản thân **map bên ngoài** vẫn chưa được bảo đảm là unmodifiable; nếu cần, phải hoàn thiện cả map ở tầng ngoài.

### 15.4. `teeing`: tính hai số liệu rồi ghép thành một DTO

Từ Java 12, có `Collectors.teeing` để đưa các phần tử qua **hai downstream collectors** rồi kết hợp kết quả:

~~~java
import java.util.List;
import java.util.stream.Collectors;

record Sale(long cents) {}
record Metrics(long count, long sumCents) {}

List<Sale> sales = List.of(
    new Sale(100),
    new Sale(200),
    new Sale(300)
);

Metrics metrics = sales.stream().collect(
    Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::cents),
        Metrics::new
    )
);

System.out.println(metrics); // Metrics[count=3, sumCents=600]
~~~

Đây là lựa chọn tiện lợi cho các thống kê độc lập, nhưng cả hai downstream collectors sẽ cùng xử lý dữ liệu, nên có thể không tối ưu bằng custom collector một lượt nếu mỗi phép tính rất đắt hoặc cần cùng dữ liệu trung gian. Đồng thời, `summingLong` **không tự báo lỗi tràn `long`**; với miền tiền tệ yêu cầu an toàn số học nghiêm ngặt, nên chọn collector và kiểu số phù hợp.

## 16. Parallel stream và `CONCURRENT`: khi nào thật sự chia sẻ container?

Với collector chuẩn không `CONCURRENT`, một parallel reduction có thể phân vùng, tích lũy trong các container riêng rồi combine. Với collector có `CONCURRENT`, framework **có thể** gọi accumulator đồng thời lên cùng container khi thỏa các điều kiện của pipeline/collector.

Ví dụ:

~~~java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

record Event(String category, long value) {}

List<Event> events = List.of(
    new Event("A", 1),
    new Event("B", 2),
    new Event("A", 3)
);

ConcurrentMap<String, Long> counts = events.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Event::category,
        Collectors.counting()
    ));

System.out.println(counts.get("A")); // 2
~~~

`groupingByConcurrent` là collector theo nhóm dành cho tình huống concurrent/unordered; nó có thể cải thiện một số trường hợp parallel grouping nhưng **không phải luôn nhanh hơn** `groupingBy` thường.

### 16.1. Không suy ra mỗi list nhóm là một list thread-safe độc lập

~~~java
ConcurrentMap<String, List<Event>> groups = events.parallelStream()
    .collect(Collectors.groupingByConcurrent(Event::category));
~~~

Map trả về là `ConcurrentMap`, nhưng **List value** trong các nhóm không được API hứa là thread-safe để người gọi tùy tiện thêm/xóa từ nhiều luồng **sau collect**. Stream framework quản lý việc tích lũy của collector trong quá trình reduction; nó **không biến mọi object bên trong map thành concurrent collection cho các thao tác bên ngoài**.

### 16.2. `toConcurrentMap` cho khóa cần gộp

~~~java
ConcurrentMap<String, Long> totals = events.parallelStream()
    .collect(Collectors.toConcurrentMap(
        Event::category,
        Event::value,
        Long::sum
    ));

System.out.println(totals.get("A")); // 4
~~~

Hàm merge được dùng cho khóa trùng. **Không có quy tắc thứ tự chèn ổn định** cho `ConcurrentMap` được tạo bởi collector này; không phù hợp nếu yêu cầu là “giữ bản ghi gặp đầu tiên” theo thứ tự encounter.

### 16.3. `parallel()` không biến một hàm có trạng thái thành thuần

~~~java
long[] mutableCounter = {0L};

// SAI: nhiều callback ghi vào cùng phần tử mảng không đồng bộ.
events.parallelStream().forEach(e -> mutableCounter[0]++);
~~~

Không có lý do để mong số đếm cuối luôn bằng `events.size()`. Hãy dùng:

~~~java
long count = events.parallelStream().count();
~~~

Hoặc `collect(Collectors.counting())` nếu cần lồng trong `groupingBy`. Biểu diễn phép đếm là **phép reduction**, không phải một biến dùng chung được sửa thủ công.

## 17. Encounter order, thứ tự kết hợp và khả năng tái lập

Một ordered stream có **encounter order** từ nguồn, như `List.stream()`. Nhưng các loại phép tích lũy khác nhau có yêu cầu thứ tự khác nhau.

| Phép thu gom | Có quan tâm thứ tự không? | Điều cần ghi nhớ |
| --- | --- | --- |
| `toList()` trên ordered stream | Có, theo thứ tự encounter | Collector có thể tích lũy từng nhánh và combine đúng thứ tự |
| `joining(",")` | Có | Nối chuỗi theo thứ tự phần tử nếu stream có encounter order |
| `toSet()` | Không có thứ tự duyệt được cam kết | Trùng phần tử dựa trên equality |
| `groupingBy(..., counting())` | Thường không cần thứ tự để đếm | Đừng dựa vào thứ tự iteration của map mặc định |
| `toConcurrentMap` | Không có thứ tự chèn ổn định | Cần hàm merge hợp lệ với ý nghĩa dữ liệu |
| “Lấy phần tử đầu tiên theo thời điểm chạy” | Phụ thuộc yêu cầu | Phân biệt **encounter order** và thứ tự thực thi parallel |

### 17.1. `Collectors.joining` và thứ tự chuỗi

~~~java
import java.util.List;
import java.util.stream.Collectors;

String csv = List.of("A", "B", "C").parallelStream()
    .collect(Collectors.joining(","));

System.out.println(csv); // A,B,C
~~~

Đây là một ordered stream. Collector chuẩn giữ ngữ nghĩa nối theo encounter order; không có nghĩa framework phải thực hiện `accumulator` tuần tự hay chỉ dùng một `StringBuilder` cho mọi worker.

### 17.2. Floating point và khả năng tái lập

~~~java
import java.util.List;

List<Double> values = List.of(1.0e16, 1.0, -1.0e16);
~~~

Về số thực toán học, tổng là `1.0`. Nhưng theo IEEE 754 `double`, các cách nhóm phép cộng có thể cho kết quả khác do làm tròn:

~~~text
(1e16 + 1) + (-1e16)  -> có thể 0
1e16 + (1 + -1e16)    -> có thể 0
(1e16 + -1e16) + 1    -> 1
~~~

Đây là ví dụ **cách nhóm phép tính ảnh hưởng kết quả**, không phải khẳng định một biểu thức Java cụ thể bắt buộc được thực hiện đúng theo nhóm nào trong mọi collector. `Collectors.summingDouble` có quy định riêng về tổng xấp xỉ và độ chính xác; thứ tự xử lý có thể ảnh hưởng kết quả.

Nếu yêu cầu tổng tiền **đúng tuyệt đối**, ưu tiên số nguyên theo đơn vị tiền nhỏ nhất với kiểm soát overflow, `BigInteger` hoặc `BigDecimal` theo hợp đồng. Nếu yêu cầu tổng `double` tái lập, cần một chiến lược số học/thuật toán cụ thể, không chỉ chọn `parallelStream`.

### 17.3. Không lẫn “thứ tự combine” và “thứ tự kết quả”

Các nhánh có thể được thực thi theo thứ tự bất kỳ, nhưng collector có **hợp đồng giữ encounter order** vẫn phải tạo kết quả theo ý nghĩa đã định. Việc nhìn thấy worker chạy theo thứ tự không giống thứ tự kết quả **không tự chứng minh collector bị lỗi**.

Ngược lại, với collector cho phép unordered, không nên viết test yêu cầu một thứ tự duyệt không được API hứa.

## 18. Side effects, stateful lambda và `non-interference`

Với các hàm truyền vào Stream API, nguyên tắc thiết kế mạnh là **stateless** và **non-interfering**:

- **Stateless:** kết quả hàm không phụ thuộc trạng thái mutable thay đổi trong lúc pipeline chạy.
- **Non-interfering:** hàm không sửa nguồn dữ liệu mà stream đang sử dụng trong lúc traversal, trừ những trường hợp đặc biệt được API nguồn cho phép.

Ví dụ xấu:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> values = new ArrayList<>(List.of(1, 2, 3));

// SAI: sửa chính nguồn dữ liệu đang được stream duyệt.
// values.stream().map(n -> {
//     values.add(n * 2);
//     return n;
// }).toList();
~~~

Thay bằng **tạo kết quả mới**:

~~~java
List<Integer> doubled = values.stream()
    .map(n -> n * 2)
    .toList();
~~~

### 18.1. Có thể ghi log trong callback không?

~~~java
List<Integer> result = values.stream()
    .peek(System.out::println)
    .toList();
~~~

`peek` thường được dùng để **quan sát/debug**, nhưng không nên là nơi thực thi một hiệu ứng nghiệp vụ quan trọng. Stream có thể tối ưu hóa hoặc bỏ qua một số hoạt động không cần thiết để tính terminal result, và thứ tự/cách gọi callback có thể khác theo pipeline.

Không được xây hợp đồng “mỗi phần tử chắc chắn được log đúng một lần theo thứ tự này” chỉ từ một `peek` trong pipeline tùy ý. Với log kiểm toán, gửi email, ghi database hoặc thay đổi hệ thống cần đảm bảo, hãy đặt chúng tại **ranh giới ứng dụng rõ ràng**.

### 18.2. Khi `collect` bị lỗi giữa chừng

Một `accumulator` có thể ném exception vì dữ liệu sai, tràn số hoặc lỗi trong callback. Nếu collector đã có **side effect bên ngoài** trước lúc lỗi, những hiệu ứng đó **không tự rollback**.

~~~text
collect đang chạy:
   phần tử 1 -> cập nhật DB bên ngoài
   phần tử 2 -> cập nhật DB bên ngoài
   phần tử 3 -> throw

Kết quả:
   terminal operation thất bại,
   nhưng hai cập nhật DB trước đó có thể đã xảy ra.
~~~

Vì vậy, phần reduction nên **tính dữ liệu**, không tự thực hiện các thao tác ghi không thể đảo ngược. Sau khi collect thành công, lớp biên có thể quyết định **commit** trong transaction hoặc phát sự kiện theo cơ chế phù hợp.

### 18.3. Dùng Stream không loại bỏ tác dụng phụ của terminal operation

Một pipeline `stream().map(...).collect(...)` có thể nhìn như hàm thuần nếu `map` thuần và kết quả không sửa nguồn. Nhưng `List.sort` hay `forEach` có thể thay đổi cấu trúc hoặc trạng thái bên ngoài. Tính thuần thuộc về **hành vi toàn phép tính**, không thuộc về việc có dấu `->` hay chữ `stream`.

## 19. Hiệu năng: không phải mọi `collect` đều đáng chạy parallel

Parallel stream có **chi phí phân chia, lập lịch, tạo container, combine và đồng bộ**. Với dữ liệu nhỏ hoặc phép biến đổi rẻ, nó có thể chậm hơn chạy tuần tự.

Một số câu hỏi trước khi gọi `.parallel()`:

1. **Nguồn có chia tách hiệu quả không?** Một `ArrayList` thường thuận tiện hơn nguồn I/O có thứ tự phức tạp.
2. **Mỗi phần tử có đủ công việc không?** Chỉ `x+1` trên vài chục phần tử không đáng thêm overhead.
3. **Collector có phải gộp container lớn không?** Nối map/list nhiều lần có thể tốn bộ nhớ và CPU.
4. **Encounter order có bắt buộc không?** Giữ thứ tự có thể hạn chế tối ưu.
5. **Có shared mutable state hoặc I/O không?** Parallel sẽ phóng đại race và tranh chấp.
6. **Có giới hạn bộ nhớ/tài nguyên không?** `collect(toList())` vẫn giữ tất cả phần tử, dù song song.
7. **Đã đo trong môi trường thật chưa?** Benchmark với kích thước dữ liệu, phân phối khóa và cấu hình máy mục tiêu.

### 19.1. Cardinality của khóa ảnh hưởng grouping

Với `groupingBy`:

- **Rất ít khóa và rất nhiều phần tử:** nhiều nhánh phải gộp vào cùng vài khóa; concurrent map có thể gặp contention.
- **Rất nhiều khóa:** map trung gian có thể lớn; merge các map có chi phí.
- **Khóa bất biến và hàm classifier rẻ:** dễ tối ưu hơn.
- **Hàm classifier đọc database:** chi phí và tính đúng đắn bị phụ thuộc I/O, cần chuyển ra lớp chuẩn bị dữ liệu.

Không có quy tắc “`groupingByConcurrent` luôn nhanh hơn `groupingBy`” hoặc “parallel luôn hiệu quả gấp số core”. Phải kiểm chứng bằng dữ liệu và công cụ đo.

### 19.2. Chọn bộ nhớ theo kết quả mong muốn

Nếu chỉ cần tổng doanh thu, **đừng thu toàn bộ `List<Transaction>` rồi mới reduce**. Nếu chỉ cần top 10, việc `sorted().limit(10)` trên dữ liệu rất lớn có thể không phải thuật toán chọn hiệu quả nhất; một heap có giới hạn và collector thiết kế riêng có thể thích hợp khi luật thứ tự/merge được định nghĩa rõ.

Hiệu năng là một **đánh đổi với độ phức tạp**. Collector ngắn, đúng hợp đồng và dễ đọc thường nên là lựa chọn mặc định trước khi tối ưu.

## 20. Case study hoàn chỉnh: gom doanh thu theo khóa kho + SKU

Bài toán: một hệ thống nhận các dòng đơn hàng:

~~~text
(warehouse, sku, quantity, unitPriceCents)
~~~

Yêu cầu:

- Gom các dòng có **cùng kho và SKU**.
- Tính **tổng số lượng** và **tổng tiền** của từng nhóm.
- Không sửa danh sách đầu vào; không dùng `Map` toàn cục.
- Phát hiện tràn số và đầu vào không hợp lệ.
- Kết quả là **record bất biến** theo từng nhóm, có thể chuyển sang DTO ở lớp biên.

Một triển khai Java 17 độc lập:

~~~java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public final class OrderReport {

    record Line(
        String warehouse,
        String sku,
        int quantity,
        long unitPriceCents
    ) {
        Line {
            Objects.requireNonNull(warehouse, "warehouse");
            Objects.requireNonNull(sku, "sku");
            if (warehouse.isBlank() || sku.isBlank()
                    || quantity <= 0 || unitPriceCents < 0) {
                throw new IllegalArgumentException("Invalid line");
            }
        }
    }

    record Key(String warehouse, String sku) {}
    record Totals(long quantity, long amountCents) {}
    record ReportLine(Key key, Totals totals) {}

    static final class Box {
        private long quantity;
        private long amountCents;

        void add(Line line) {
            quantity = Math.addExact(quantity, (long) line.quantity());
            long amount = Math.multiplyExact(
                (long) line.quantity(),
                line.unitPriceCents()
            );
            amountCents = Math.addExact(amountCents, amount);
        }

        Box merge(Box other) {
            quantity = Math.addExact(quantity, other.quantity);
            amountCents = Math.addExact(amountCents, other.amountCents);
            return this;
        }

        Totals finish() {
            return new Totals(quantity, amountCents);
        }
    }

    static Collector<Line, Box, Totals> totalsCollector() {
        return Collector.of(
            Box::new,
            Box::add,
            Box::merge,
            Box::finish
        );
    }

    static List<ReportLine> summarize(List<Line> input) {
        Objects.requireNonNull(input, "input");

        Map<Key, Totals> grouped = input.stream()
            .collect(Collectors.groupingBy(
                line -> new Key(line.warehouse(), line.sku()),
                LinkedHashMap::new,
                totalsCollector()
            ));

        return grouped.entrySet().stream()
            .map(entry -> new ReportLine(
                entry.getKey(), entry.getValue()
            ))
            .toList();
    }

    public static void main(String[] args) {
        List<Line> lines = List.of(
            new Line("HCM", "P1", 2, 1_000),
            new Line("HN", "P2", 1, 5_000),
            new Line("HCM", "P1", 3, 1_200),
            new Line("HCM", "P2", 1, 2_000)
        );

        List<ReportLine> result = summarize(lines);
        result.forEach(System.out::println);
        System.out.println("Input size: " + lines.size());
    }
}
~~~

Kết quả:

~~~text
ReportLine[key=Key[warehouse=HCM, sku=P1], totals=Totals[quantity=5, amountCents=5600]]
ReportLine[key=Key[warehouse=HN, sku=P2], totals=Totals[quantity=1, amountCents=5000]]
ReportLine[key=Key[warehouse=HCM, sku=P2], totals=Totals[quantity=1, amountCents=2000]]
Input size: 4
~~~

### 20.1. Vì sao kiểu khóa không gồm `quantity` hay `unitPriceCents`?

Nhóm nghiệp vụ được định nghĩa bằng `(warehouse, sku)`. Nếu thêm số lượng hoặc giá đơn vị vào `Key`, những dòng cùng kho + SKU nhưng giá khác nhau sẽ trở thành **hai nhóm**, không còn đúng yêu cầu.

`record Key` tự cung cấp value equality và hash code theo hai component `String` bất biến, phù hợp làm khóa map.

### 20.2. Vì sao dùng container `Box` mutable?

Trong mỗi nhóm, `Box` cộng dồn `quantity` và `amountCents` mà không cần tạo record mới ở mỗi dòng. Nó là một **chi tiết nội bộ** do collector quản lý; caller chỉ nhận `Totals` và `ReportLine`, là các record chứa giá trị immutable.

`groupingBy` và `Collector.of` phối hợp tạo các container cần thiết; **không có biến map dùng chung ở ngoài pipeline** để callback tự sửa.

### 20.3. Vì sao dùng `LinkedHashMap` ở đây?

Đây là **stream tuần tự** từ `List` có encounter order. Với chính sách chèn khóa lần đầu của `LinkedHashMap`, đầu ra theo thứ tự **khóa gặp lần đầu**: `(HCM,P1)`, `(HN,P2)`, `(HCM,P2)`. Nếu report cần sắp theo mã kho và SKU độc lập input, hãy dùng bước `.sorted(Comparator.comparing(...))` trên `ReportLine` trước khi trả kết quả, thay vì dựa vào encounter order.

### 20.4. Vì sao dùng `Math.addExact`/`Math.multiplyExact`?

`long` có giới hạn. Việc tính tiền bằng số nguyên giúp tránh sai số floating point, nhưng **không tự loại bỏ overflow**. Hai phương thức này phát hiện tình trạng đó và ném `ArithmeticException` thay vì cho tổng sai im lặng.

Trong bài này, các lượng tiền đầu vào **không âm**, nên nếu tổng vượt `long`, mọi cách gộp không âm cũng không thể biểu diễn tổng hợp lệ bằng `long`. Với miền có giá trị âm/dương hoặc cần tổng lớn hơn `long`, hãy cân nhắc `BigInteger` và quy tắc nghiệp vụ rõ.

### 20.5. Có phải `summarize` là hàm thuần không?

Trong hợp đồng dữ liệu đã định nghĩa (list và các record không bị sửa trong khi gọi), `summarize` **không có hiệu ứng bên ngoài**:

- Không sửa `input` hay các phần tử đầu vào.
- Dùng mutable `Box` và `LinkedHashMap` chỉ trong nội bộ.
- Trả về dữ liệu mới theo nội dung đầu vào.
- Không gọi database, đồng hồ, random hoặc network.

Đó là **hành vi thuần có thể quan sát** dù implementation sử dụng mutation cục bộ. Điều này minh họa sự khác biệt cốt lõi giữa **mutable reduction có kiểm soát** và **sửa bộ tích lũy được chia sẻ từ bên ngoài**.

## 21. Kiểm thử Collector: đừng chỉ kiểm tra một lần chạy tuần tự

Một custom collector cần được kiểm tra theo **hành vi và luật hợp thành**, không chỉ xem output có đúng trên một list nhỏ không.

### 21.1. Test case study bằng JUnit

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class OrderReportTest {

    @Test
    void combinesSameWarehouseAndSku() {
        List<OrderReport.Line> input = List.of(
            new OrderReport.Line("HCM", "P1", 2, 1_000),
            new OrderReport.Line("HCM", "P1", 3, 1_200)
        );

        List<OrderReport.ReportLine> result =
            OrderReport.summarize(input);

        assertEquals(1, result.size());
        assertEquals(
            new OrderReport.Totals(5, 5_600),
            result.get(0).totals()
        );
        assertEquals(2, input.size());
    }
}
~~~

Code sử dụng các record và phương thức trong `OrderReport` ở phần 20, cùng dependency JUnit Jupiter trong dự án. Đặt cùng package để truy cập các kiểu/method có mức nhìn thấy mặc định như ví dụ.

### 21.2. So kết quả tuần tự và song song

Với custom collector thỏa luật:

~~~java
import java.util.List;

List<OrderReport.Line> input = List.of(
    new OrderReport.Line("HCM", "P1", 2, 1_000),
    new OrderReport.Line("HCM", "P1", 3, 1_200)
);

OrderReport.Totals sequential =
    input.stream().collect(OrderReport.totalsCollector());

OrderReport.Totals parallel =
    input.parallelStream().collect(OrderReport.totalsCollector());

System.out.println(sequential.equals(parallel)); // true
~~~

So sánh ở đây dựa trên **record value equality** của `Totals`, không dựa vào identity của hai container `Box`.

Nên kiểm tra thêm **nhiều cách chia dữ liệu**, bao gồm list rỗng, một phần tử, nhiều phần tử trùng khóa và số liệu biên; có thể sinh dữ liệu ngẫu nhiên theo miền hợp lệ và so kết quả tổng quát.

### 21.3. Tự kiểm tra luật combiner

~~~java
OrderReport.Box a = new OrderReport.Box();
a.add(new OrderReport.Line("HCM", "P1", 2, 100));

OrderReport.Box b = new OrderReport.Box();
b.add(new OrderReport.Line("HCM", "P1", 3, 100));

OrderReport.Box empty = new OrderReport.Box();

OrderReport.Totals merged = a.merge(b).finish();
System.out.println(merged); // Totals[quantity=5, amountCents=500]

OrderReport.Totals sameAfterEmpty = a.merge(empty).finish();
System.out.println(sameAfterEmpty.equals(merged)); // true
~~~

`a.merge(b)` **thay đổi `a`**, nên bài kiểm tra này chỉ hợp lệ nếu ta biết a/b/empty chưa bị chia sẻ ra ngoài và không tái sử dụng chúng để kiểm tra tình huống khác sau merge. Trong property tests, nên tạo **container mới cho từng cấu hình gộp** để không tự làm sai test bằng mutation của fixture.

### 21.4. Kiểm thử đặc biệt cho tính thứ tự

- Với `joining`, kiểm tra chuỗi đúng encounter order của ordered stream.
- Với `toList`, kiểm tra thứ tự phần tử đầu ra được giữ.
- Với `toSet` hoặc `toConcurrentMap`, **không** kiểm tra thứ tự duyệt không được API cam kết.
- Với `groupingBy`, so dữ liệu nhóm bằng map/set/value equality, không phụ thuộc thứ tự iterator nếu không có chính sách rõ.
- Với collector `CONCURRENT` tự viết, cần kiểm thử concurrency và **thực sự chứng minh accumulator an toàn trên cùng container**; một lần chạy không lỗi chưa đủ.

## 22. Những ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`collect` không dùng mutation.” | Nhiều collector dùng **mutation nội bộ** trên container tích lũy. |
| “Mutation nào cũng sai với FP.” | Mutation **cục bộ, không quan sát được từ ngoài** có thể vẫn cho phép tính có hành vi thuần. |
| “`forEach(list::add)` và `collect(toList())` là như nhau.” | `forEach` tự sửa object ngoài; collector quản lý tích lũy và merge theo hợp đồng. |
| “Dùng `synchronizedList` nghĩa là có cùng ngữ nghĩa với `collect`.” | Có thể tránh race của `add`, nhưng vẫn có contention, side effect chia sẻ và thứ tự không cam kết. |
| “Supplier có thể luôn trả cùng một `ArrayList`.” | Phải cung cấp **container hợp lệ**; chia sẻ singleton phá thread confinement và combiner. |
| “Combiner chỉ cần trả nhánh bên trái.” | Phải gộp **toàn bộ nội dung** của các nhánh theo luật. |
| “Collector.of có combiner trả `void`.” | Combiner của `Collector.of` là `BinaryOperator<A>` trả container; khác collect ba tham số. |
| “`reduce` với identity là một `ArrayList` mutable là tối ưu.” | Dễ vi phạm luật reduction và gây chia sẻ identity trong parallel; hãy dùng `collect`. |
| “`CONCURRENT` có nghĩa mọi container và callback trong stream đều thread-safe.” | Chỉ là đặc tính tích lũy của collector; phải thực sự hỗ trợ concurrent accumulation. |
| “`groupingByConcurrent` bảo đảm thứ tự như `groupingBy`.” | Collector concurrent thuộc loại unordered; không dùng khi cần giữ encounter order theo cách đó. |
| “`Collectors.toList()` luôn trả `ArrayList` sửa được.” | API không bảo đảm implementation/mutability. |
| “`Stream.toList()` giống `Collectors.toUnmodifiableList()` ở mọi trường hợp.” | Cả hai không cho sửa cấu trúc, nhưng `toUnmodifiableList` **từ chối null**. |
| “Unmodifiable list có các phần tử bất biến.” | Không; object phần tử có thể còn mutable. |
| “`groupingBy` luôn trả HashMap theo thứ tự chèn.” | Không có bảo đảm kiểu Map/iteration order mặc định. |
| “`toMap` tự động giữ một giá trị khi key trùng.” | Overload không merge sẽ ném lỗi khi duplicate key. |
| “Parallel stream tự giải quyết overflow và lỗi số học.” | Không; cần lựa chọn kiểu số và kiểm soát miền dữ liệu. |
| “`peek` là nơi bảo đảm mỗi phần tử được ghi log đúng một lần.” | Không nên dùng side effect trong pipeline làm hợp đồng vận hành. |
| “Collector đúng luật sẽ tự rollback I/O khi exception xảy ra.” | Các tác dụng phụ bên ngoài không tự hoàn tác. |
| “Chỉ cần thêm `.parallel()` là chương trình nhanh hơn.” | Overhead chia/merge, contention và kích thước dữ liệu có thể khiến chậm hơn. |

## 23. Bài tập thực hành có lời giải

### Bài 1 — Nhận diện shared mutation

~~~java
List<Integer> output = new ArrayList<>();
source.parallelStream().forEach(x -> output.add(x * 2));
~~~

Vì sao đoạn này nguy hiểm? Viết lại bằng `collect`.

**Lời giải:** `ArrayList` được capture và nhiều callback có thể cùng sửa nó khi parallel, không có phối hợp và không hứa thứ tự. Thay bằng:

~~~java
List<Integer> output = source.parallelStream()
    .map(x -> x * 2)
    .collect(java.util.stream.Collectors.toList());
~~~

Ở đây `source` là `List<Integer>` được tạo ở phần ứng dụng; mục đích bài là sửa mô hình tích lũy, không phải khai báo lại nguồn.

### Bài 2 — Ba tham số của collect

Điền vai trò của ba đối số:

~~~java
ArrayList<String> result = words.stream().collect(
    ArrayList::new,
    ArrayList::add,
    ArrayList::addAll
);
~~~

**Lời giải:** supplier tạo container mới, accumulator thêm phần tử, combiner gộp container bên phải vào bên trái. `collect` ba tham số dùng combiner kiểu `BiConsumer` với kết quả `void` trong hợp đồng.

### Bài 3 — Vì sao supplier singleton sai?

~~~java
List<Integer> shared = new ArrayList<>();
List<Integer> result = source.parallelStream()
    .collect(() -> shared, List::add, List::addAll);
~~~

**Lời giải:** Các lần supplier trả lại cùng một list, nên các nhánh có thể sửa một object chia sẻ; combiner có thể gộp list vào chính nó và nhân đôi dữ liệu. Supplier phải tạo **container mới** cho phép tích lũy.

### Bài 4 — Reduce trên mutable identity

Tại sao dùng `reduce(new StringBuilder(), (sb,s) -> sb.append(s), ...)` cho parallel stream thường sai nếu accumulator mutate rồi trả chính `sb`?

**Lời giải:** Các nhánh có thể sử dụng chung một mutable identity trong cơ chế `reduce`; accumulator gây side effect trên object có thể được dùng ở các nhánh khác. Dùng `collect(Collectors.joining())` hoặc overload `collect(StringBuilder::new, StringBuilder::append, StringBuilder::append)` với kiểu method reference thích hợp, thay vì dùng mutable identity của `reduce`.

### Bài 5 — Nhận diện luật combiner

Cho hai container chứa `[A,B]` và `[C,D]`. Một collector có ordered output cần gộp chúng thành gì?

**Lời giải:** `[A,B,C,D]` để bảo toàn encounter order. Nếu combiner trả `[C,D,A,B]`, kết quả không tương đương với tích lũy tuần tự theo ordered source.

### Bài 6 — Hai cách thu list khác nhau

Phân biệt `Collectors.toList()`, `Stream.toList()` và `Collectors.toCollection(ArrayList::new)`.

**Lời giải:** `Collectors.toList()` không cam kết mutable/list implementation cụ thể; `Stream.toList()` trả list không cho sửa; `toCollection(ArrayList::new)` trả `ArrayList` mutable do supplier quyết định. Không có cách nào tự deep-freeze object phần tử.

### Bài 7 — Gộp khóa trùng trong toMap

Cho:

~~~java
record Event(String type, int amount) {}

List<Event> events = List.of(
    new Event("A", 2),
    new Event("A", 3),
    new Event("B", 4)
);
~~~

Viết phép `collect` tạo Map tổng amount theo type.

**Lời giải:**

~~~java
Map<String, Integer> totals = events.stream().collect(
    Collectors.toMap(
        Event::type,
        Event::amount,
        Math::addExact
    )
);
// A -> 5, B -> 4
~~~

Ở đây cần các import `Map`, `List`, `Collectors` tương ứng. `Math.addExact` giúp phát hiện overflow; dữ liệu mẫu nằm trong miền an toàn.

### Bài 8 — GroupingBy giữ nhóm rỗng?

Một phòng ban `"Sales"` có nhân viên nhưng không ai đủ 5 năm. Nếu dùng `groupingBy(dept, filtering(years >= 5, toList()))`, `"Sales"` có xuất hiện không? Nếu `filter` trước rồi `groupingBy` thì sao?

**Lời giải:** Với downstream `filtering`, khóa `"Sales"` được hình thành trước, thường có giá trị **list rỗng**. Nếu `filter` trước grouping, không còn nhân viên Sales trong stream và khóa đó không được tạo.

### Bài 9 — Concurrent map và list trong nhóm

`groupingByConcurrent(Event::type)` trả một `ConcurrentMap<String,List<Event>>`. Có được tùy tiện sửa các list value đồng thời từ nhiều luồng sau collect không?

**Lời giải:** Không. Việc **map concurrent** không cam kết mỗi `List` bên trong là một concurrent list. Framework xử lý accumulator trong reduction; sau đó người gọi vẫn phải tuân hợp đồng của các object value.

### Bài 10 — Tự viết custom collector

Một báo cáo cần `(count,sum)` cho dãy số nguyên không âm, tổng không vượt `long`. Hãy nêu bốn bước của collector và kiểu kết quả.

**Gợi ý:** Supplier tạo `Box(0,0)`; accumulator tăng count và cộng số; combiner cộng hai count/tổng; finisher tạo `record Summary(long count, long sum)`. Không công bố `Box` mutable ra ngoài. Với nguồn tiền tệ có thể vượt phạm vi, đổi kiểu tổng hoặc báo overflow rõ.

### Bài 11 — Bài toán số thực

Vì sao đổi phép tổng `double` từ stream tuần tự sang parallel có thể đổi vài chữ số cuối?

**Lời giải:** Phép cộng số thực máy có **sai số làm tròn** và không kết hợp đúng như số học thực. Parallel reduction có thể thay cách nhóm phép cộng. Nếu yêu cầu tái lập/chính xác, cần lựa chọn chiến lược số học và thứ tự tính theo hợp đồng.

### Bài 12 — Case study gom theo hai khóa

Hai dòng:

~~~text
(HCM, P1, quantity=2, unitPrice=1000)
(HCM, P1, quantity=3, unitPrice=1200)
~~~

Nếu nhóm theo `(warehouse, sku)`, kết quả là gì?

**Lời giải:** Một nhóm `(HCM,P1)` với tổng số lượng **5** và tổng tiền **5600** đơn vị nhỏ nhất (`2*1000 + 3*1200`). Khóa **không gồm số lượng hoặc đơn giá** vì chúng là dữ liệu cần tổng hợp, không phải tiêu chí phân nhóm.

### Bài 13 — Side effect trong peek

Một chương trình dùng `.peek(event -> sendEmail(event)).count()` với kỳ vọng mỗi email chắc chắn được gửi một lần. Điều gì sai?

**Lời giải:** `peek` không phù hợp làm cơ chế bảo đảm side effect; terminal operation có thể tối ưu hoặc không cần thực thi các bước trung gian trong một số trường hợp và side effect còn có nguy cơ bị lặp/mất khi xử lý lỗi. Hãy tạo danh sách/quyết định nghiệp vụ trước, rồi thực hiện gửi ở lớp biên có chính sách đảm bảo, retry và idempotency phù hợp.

## 24. Checklist thiết kế phép thu gom

Khi thấy một đoạn mã dùng `collect`, `reduce` hoặc tự sửa accumulator, hãy hỏi:

1. **Bài toán cần kết quả gì?** Danh sách, tập hợp, map, thống kê, top K hay DTO?
2. **Có thực sự cần lưu mọi phần tử không?** Nếu chỉ cần count/sum, chọn collector bộ nhớ gọn hơn.
3. **Mutation xảy ra ở đâu?** Container nội bộ do collector quản lý hay object bên ngoài bị chia sẻ?
4. **Supplier có tạo container mới hợp lệ không?** Có vô tình trả singleton hoặc cache dùng chung không?
5. **Accumulator có đúng tiền điều kiện không?** Có lấy khóa từ dữ liệu ổn định và chỉ sửa container của nó?
6. **Combiner có gộp toàn bộ hai nhánh không?** Thỏa identity, associativity và encounter order khi cần?
7. **Finisher có cần thiết không?** Muốn trả DTO/value bất biến hay container mutable?
8. **Characteristics có được khai chính xác không?** Đặc biệt `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH`.
9. **`reduce` hay `collect` là mô hình đúng?** Tránh mutable identity trong `reduce` song song.
10. **Khóa map/set có equality/hash ổn định không?** Có chính sách duplicate key và null?
11. **Output có cần immutable không?** `toList`/`toUnmodifiableList`/`toCollection` có phù hợp?
12. **Có phụ thuộc thứ tự không?** Encounter order, thứ tự map, `forEach`, merging và tie-breaker.
13. **Có overflow/NaN/sai số làm tròn không?** Kiểu số và phép gộp có đúng miền nghiệp vụ?
14. **Có side effect trong `peek`/`map`/accumulator không?** Có thể bị bỏ qua, gọi nhiều lần hoặc lỗi giữa chừng?
15. **Đồng thời có thực sự cần không?** Đã đo chi phí chia nhánh/merge và contention chưa?
16. **Đã kiểm thử tuần tự và song song chưa?** Bao gồm list rỗng, dữ liệu biên, nhóm trùng và luật combiner.
17. **Tác dụng phụ được đặt ở lớp biên chưa?** Lưu database, gửi email, ghi sự kiện cần hợp đồng thực thi riêng.

**Điểm cần nhớ:** `collect` và việc sửa một bộ tích lũy dùng chung **không tương đương**, dù cả hai có thể chứa các phép `add` hoặc `merge`. `collect` tổ chức một **mutable reduction có hợp đồng**, trong đó các container trung gian được quản lý, các nhánh có thể hợp nhất đúng luật, và kết quả cuối có thể là một giá trị bất biến. Việc callback tự sửa state bên ngoài thường phá tính độc lập, khó kiểm soát concurrency, thứ tự và rollback khi lỗi. Theo tư duy **Functional Programming**, cách thiết kế hiệu quả là **hàm biến đổi thuần, phụ thuộc tường minh, mutation cục bộ có kiểm soát và tác dụng phụ đặt tại ranh giới hệ thống**.
