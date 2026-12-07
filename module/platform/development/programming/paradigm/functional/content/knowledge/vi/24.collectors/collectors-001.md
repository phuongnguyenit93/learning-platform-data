# Collector mô tả cách tích lũy và hoàn tất kết quả

Khi sử dụng **Java Stream API**, `map` và `filter` giúp diễn đạt các phép biến đổi trên từng phần tử. Nhưng sau khi có một dãy giá trị, ta thường cần **biến cả dãy thành một kết quả**: danh sách, tập hợp, bản đồ nhóm theo danh mục, bảng thống kê, chuỗi báo cáo hoặc một đối tượng nghiệp vụ.

`Collector` là abstraction mô tả **cách tạo bộ tích lũy, đưa từng phần tử vào bộ tích lũy, kết hợp những kết quả cục bộ và hoàn tất kết quả cuối**. Nhờ đó, một pipeline có thể mô tả *cần thu thập thành gì* mà không tự viết vòng lặp, biến toàn cục hoặc logic ghép kết quả song song.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Sale(String category, long amountCents) {}

List<Sale> sales = List.of(
    new Sale("book", 10_000L),
    new Sale("tool", 25_000L),
    new Sale("book", 15_000L)
);

Map<String, Long> totals = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountCents)
    ));

System.out.println(totals); // {book=25000, tool=25000}, thứ tự khóa không cam kết.
~~~

Đoạn mã chỉ định hai ý: **nhóm theo `category`** và **cộng `amountCents` trong mỗi nhóm**. Ta không phải tự quản lý `Map`, tạo nhóm rỗng, cập nhật từng nhóm hoặc quyết định kết hợp hai bản đồ kết quả trung gian như thế nào.

Bài học thuộc chương **Collector** của module **FUNCTIONAL_PROGRAMMING**. Nó liên hệ với tư duy **pure function, dữ liệu bất biến, hàm bậc cao và hợp thành**, đồng thời giải thích một đánh đổi quan trọng: **Collector có thể dùng trạng thái mutable bên trong một vùng kiểm soát để thực hiện một phép tổng hợp có giao diện bên ngoài rõ ràng**.

Ví dụ hướng tới **Java 17**. `Collectors.mapping` và nhiều collector cơ bản đã có từ Java 8; `filtering` và `flatMapping` xuất hiện ở Java 9; `teeing` xuất hiện ở Java 12. Các khối mã minh họa từng ý riêng; khi ghép chúng vào dự án, hãy đưa `import` và các khai báo vào phạm vi Java hợp lệ.

## 1. Mục tiêu học tập và mô hình tư duy

Sau bài, bạn cần có thể:

- Phân biệt **`Stream<T>`**, **terminal operation `collect`** và **`Collector<T, A, R>`**.
- Diễn giải được bốn vai trò `supplier`, `accumulator`, `combiner` và `finisher`.
- Hiểu vì sao một Collector có thể **tích lũy bằng trạng thái mutable** mà vẫn hỗ trợ phong cách thiết kế hàm.
- Dùng `toList`, `toCollection`, `toSet`, `toMap`, `groupingBy`, `partitioningBy` và các downstream collector đúng mục đích.
- Xây dựng một **custom Collector** có kiểu tích lũy nội bộ khác kiểu trả kết quả.
- Giải thích tính kết hợp, phần tử đơn vị và ba đặc tính `IDENTITY_FINISH`, `UNORDERED`, `CONCURRENT`.
- Nhận diện các bẫy về khóa trùng, null, thứ tự, mutation, song song và độ chính xác số học.
- Viết kiểm thử cho kết quả, luật kết hợp và ranh giới thay đổi trạng thái.

Ta có thể đọc một lời gọi theo cấu trúc:

~~~text
                         Stream<Sale>
                              │
                              ▼
                collect(Collector<Sale, A, R>)
                              │
             ┌────────────────┼────────────────┐
             ▼                ▼                ▼
         supplier         accumulator       combiner
         tạo A mới        đưa Sale vào A     gộp A với A
             └────────────────┼────────────────┘
                              ▼
                         finisher
                           A → R
                              │
                              ▼
                    Kết quả cuối kiểu R
~~~

Ký hiệu `A` và `R` rất đáng chú ý: **kiểu được dùng trong khi tích lũy có thể khác kiểu mà ứng dụng nhận về**.

## 2. Stream.collect và Collector không phải một khái niệm

`Stream<T>` biểu diễn một pipeline phần tử kiểu `T` được tiêu thụ bằng terminal operation. `collect(...)` yêu cầu pipeline được duyệt và tích lũy. `Collector` cung cấp **chiến lược thực hiện phép tích lũy**.

~~~java
import java.util.List;
import java.util.stream.Collectors;

class FirstCollection {
    static List<String> uppercase(List<String> names) {
        return names.stream()                     // Stream<String>
            .filter(name -> !name.isBlank())      // Stream<String>
            .map(String::toUpperCase)             // Stream<String>
            .collect(Collectors.toList());       // List<String>
    }
}
~~~

Ba bước `stream`/`filter`/`map` vẫn diễn đạt **dữ liệu đang đi qua pipeline**. `collect` là **điểm tiêu thụ** và trả về một kết quả, trong ví dụ là `List<String>`.

Một cách nhìn tương ứng với các ngôn ngữ chức năng:

\[
\operatorname{collect} :
\operatorname{Stream<T>} \times
\operatorname{Collector<T,A,R>}
\rightarrow R
\]

Khác với `map`, `collect` **không trả tiếp một Stream**. Sau khi thực hiện terminal operation, không được dùng lại đối tượng Stream cũ.

~~~java
var source = List.of(1, 2, 3).stream();
List<Integer> result = source.collect(Collectors.toList());

// Không dùng lại source:
// source.count(); // Có thể ném IllegalStateException.
~~~

Khi cần xử lý lại, hãy tạo Stream mới từ một nguồn có thể duyệt lại. Với nguồn sự kiện một lần, phải thiết kế cách tiêu thụ và lưu kết quả rõ ràng.

## 3. Ý nghĩa của Collector<T, A, R>

Interface chuẩn trong `java.util.stream` là:

~~~java
public interface Collector<T, A, R> {
    java.util.function.Supplier<A> supplier();

    java.util.function.BiConsumer<A, T> accumulator();

    java.util.function.BinaryOperator<A> combiner();

    java.util.function.Function<A, R> finisher();

    java.util.Set<Characteristics> characteristics();
}
~~~

Đây là **hình dạng rút gọn theo ý nghĩa**, không phải bản chép nguyên văn toàn bộ mã nguồn thư viện. Các kiểu tham số có vai trò:

| Tham số | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| `T` | Stream cung cấp từng phần tử kiểu gì? | `Sale` |
| `A` | Trong khi duyệt, giữ kết quả cục bộ ở kiểu gì? | `ArrayList<Sale>`, `Map<...>` hoặc một builder |
| `R` | Sau khi hoàn tất, trả cho người gọi kiểu gì? | `List<Sale>`, `Map<...>` hoặc `InvoiceSummary` |

Ví dụ, một Collector xây danh sách có thể dùng **`ArrayList<T>` mutable** khi tích lũy, nhưng một Collector báo cáo có thể dùng một đối tượng đếm mutable `A` và trả một **record bất biến `R`**.

**Không được mặc định `A = R`**. Nếu coi hai kiểu này là một, ta sẽ bỏ qua vai trò của `finisher` và gặp khó khi xây collector có bước chuẩn hóa, tính trung bình hoặc tạo snapshot không thể sửa.

## 4. Supplier: tạo bộ tích lũy mới

`supplier()` trả một `Supplier<A>`, được gọi để cung cấp **một bộ tích lũy mới**:

~~~java
import java.util.ArrayList;
import java.util.function.Supplier;

Supplier<ArrayList<String>> fresh = ArrayList::new;

ArrayList<String> first = fresh.get();
ArrayList<String> second = fresh.get();

first.add("A");

System.out.println(first);  // [A]
System.out.println(second); // []
~~~

Mỗi lần gọi ở ví dụ cho một danh sách khác nhau. Đây là một phần quan trọng của hợp đồng Collector: **không trả một accumulator dùng chung ngoài ý muốn**.

Cách viết cần tránh:

~~~java
import java.util.ArrayList;
import java.util.function.Supplier;

ArrayList<String> shared = new ArrayList<>();

// Sai ý tưởng đối với collector thông thường:
Supplier<ArrayList<String>> unsafe = () -> shared;
~~~

Nếu nhiều nhánh xử lý cùng gọi `supplier` mà đều nhận `shared`, dữ liệu cục bộ có thể lẫn nhau và tạo race condition. Collector chuẩn cần có hành vi đúng khi triển khai chia pipeline thành nhiều phần.

**Supplier chỉ có trách nhiệm tạo trạng thái tích lũy**, không phải tự truy vấn database, gửi thông báo hoặc thay đổi dữ liệu nghiệp vụ ngoài phạm vi. Trường hợp một Collector cần tài nguyên bên ngoài đòi hỏi một thiết kế vòng đời tài nguyên riêng, không thể suy ra từ `supplier` thông thường.

## 5. Accumulator: đưa một phần tử vào trạng thái đang xây dựng

`accumulator()` trả `BiConsumer<A, T>`: nhận **bộ tích lũy hiện tại** và **một phần tử**. Nó có thể cập nhật nội bộ `A`:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.BiConsumer;

BiConsumer<List<String>, String> append = List::add;

List<String> buffer = new ArrayList<>();
append.accept(buffer, "Java");
append.accept(buffer, "Collector");

System.out.println(buffer); // [Java, Collector]
~~~

Đây là ví dụ **mutation được kiểm soát**: ta cập nhật một danh sách cục bộ thay vì tạo danh sách mới sau từng phần tử.

### Vì sao mutation nội bộ không phủ nhận tư duy lập trình hàm?

Ta phân biệt:

1. **Giao diện bên ngoài:** từ một dãy phần tử, `collect` trả một kết quả có ý nghĩa.
2. **Chi tiết cài đặt:** Collector có thể dùng buffer mutable trong lúc xây kết quả.
3. **Ranh giới an toàn:** không làm lộ accumulator quá sớm, không chia sẻ trạng thái ngoài ý muốn và không sửa nguồn trong quá trình duyệt.

Functional Programming không yêu cầu **mọi phép gán** đều bị cấm. Điều quan trọng là **vị trí và tác động quan sát được** của mutation phải rõ ràng. Callback của pipeline như `map` và `filter` nên là **stateless, non-interfering**; collector được thiết kế để nhận trách nhiệm tích lũy có kiểm soát.

## 6. Combiner: kết hợp kết quả của hai phần dữ liệu

`combiner()` trả `BinaryOperator<A>`, có thể gộp **hai accumulator cục bộ** thành một:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.BinaryOperator;

BinaryOperator<List<String>> merge = (left, right) -> {
    left.addAll(right);
    return left;
};

List<String> a = new ArrayList<>(List.of("A", "B"));
List<String> b = new ArrayList<>(List.of("C"));

List<String> combined = merge.apply(a, b);

System.out.println(combined); // [A, B, C]
~~~

Combiner ở đây **sửa accumulator bên trái và trả chính nó**. Điều đó được phép theo chiến lược Collector. Nhưng chương trình không nên tiếp tục coi những accumulator đã giao cho việc gộp là các kết quả độc lập còn có thể tùy ý sửa/đọc sau khi kết hợp.

### Combiner không chỉ dành riêng cho parallel stream

Stream song song là lý do dễ thấy nhất cần combiner, nhưng **hợp đồng Collector luôn phải có phương thức kết hợp hợp lệ**, ngay cả khi một đường thực thi tuần tự cụ thể không cần gọi nó.

Đừng viết combiner chỉ trả `left` và bỏ `right` vì nghĩ “sản phẩm của tôi chỉ chạy sequential”. Sau này đổi sang `parallelStream()` hoặc thư viện dùng collector theo cách khác có thể làm mất dữ liệu.

## 7. Finisher: từ trạng thái tích lũy sang kết quả cuối

`finisher()` có kiểu `Function<A, R>`. Nó diễn đạt bước **hoàn tất** mà không nhất thiết chỉ là “trả nguyên bộ đệm”:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

Function<ArrayList<String>, List<String>> finish =
    buffer -> List.copyOf(buffer);

ArrayList<String> working = new ArrayList<>();
working.add("An");
working.add("Bình");

List<String> result = finish.apply(working);

System.out.println(result); // [An, Bình]

// result.add("Khác"); // Ném UnsupportedOperationException.
~~~

`A` ở ví dụ là `ArrayList<String>` dùng để xây dữ liệu. `R` là `List<String>` chỉ cho người gọi nhìn thấy một **kết quả không cho phép sửa qua API List**.

Trong các collector khác, finisher có thể:

- Tính trung bình từ `sum` và `count`.
- Chuyển một bản đồ tích lũy thành một record báo cáo.
- Sắp xếp hoặc làm phẳng một kết quả trung gian theo chính sách đã nêu.
- Tạo snapshot bất biến từ một builder.
- Tính trường dẫn xuất chỉ sau khi tất cả phần tử đã được tích lũy.

**Không phải mọi Collector đều cần một finisher biến đổi.** Với `A` cũng chính là `R`, kết quả có thể được trả trực tiếp; khi hợp đồng cho phép, collector có đặc tính `IDENTITY_FINISH`.

Finisher cũng không phải nơi thích hợp để âm thầm gửi email hay ghi database: logic có hiệu ứng bắt buộc cần được điều phối tại ranh giới hệ thống, không phụ thuộc cách Stream chia và thực thi pipeline.

## 8. Bốn vai trò kết hợp thành một phép toán

Hình dung một dãy `[2, 3, 5, 7]`. Ta muốn tính `count` và `sum`:

~~~text
                   [2, 3, 5, 7]
                     /       \
                    /         \
                  [2,3]       [5,7]
                    │           │
                supplier     supplier
                    │           │
                accumulator accumulator
                    │           │
                (2, 5)       (2, 12)
                    └──── combiner ────┘
                              │
                           (4, 17)
                              │
                           finisher
                              │
                  CountAndSum(count=4, sum=17)
~~~

Ở cách chạy tuần tự, runtime có thể chỉ cần một accumulator duy nhất. Ở cách chia dữ liệu, nó có thể dùng nhiều accumulator rồi kết hợp. **Kết quả nghiệp vụ phải tương đương trong phạm vi luật Collector**, không phụ thuộc ngẫu nhiên vào cách chia.

Ta chưa cần biết Collector được cài bằng array, map hay record để hiểu **hợp đồng cuối cùng**: một dãy được tổng hợp thành một giá trị.

## 9. Các luật nền tảng: đơn vị, kết hợp và tương đương

Một Collector hợp lệ cần đáp ứng các **ràng buộc về kết quả quan sát được**, đặc biệt **identity** và **associativity**.

### 9.1. Identity — gộp với accumulator rỗng

Giả sử `a` đã tích lũy một số phần tử, còn `e = supplier.get()` là accumulator mới chưa có phần tử. Kết hợp `a` với `e` phải cho **kết quả tương đương về nội dung** với `a`:

\[
\operatorname{combine}(a,e) \simeq a
\]

Ký hiệu `≃` nghĩa là tương đương theo **hợp đồng kết quả của Collector**, không nhất thiết cùng identity đối tượng trong Java.

Ví dụ: `["A","B"] + []` vẫn biểu diễn danh sách `["A","B"]`.

### 9.2. Associativity — cách chia dãy không làm sai kết quả

Với những phần dữ liệu `X`, `Y` và `Z`, hai cách nhóm:

\[
(X \oplus Y)\oplus Z
\qquad\text{và}\qquad
X\oplus(Y\oplus Z)
\]

phải cho kết quả tương đương. Đây là lý do **phép nối danh sách** và **phép cộng trên miền số thích hợp** thường là nền tốt cho một collector.

~~~java
import java.util.List;
import java.util.stream.Stream;

List<String> words = List.of("A", "B", "C", "D");

List<String> collected = words.stream()
    .collect(java.util.stream.Collectors.toList());

System.out.println(collected); // [A, B, C, D]
~~~

Không nên viết Collector trong đó kết quả là “lấy phần tử vừa đến cuối cùng theo lịch thực thi của các thread”, rồi mong mọi cách phân chia đều nhất quán, nếu hợp đồng không cho phép thứ tự ấy.

### 9.3. Cần tính cả kết quả của finisher

Luật áp dụng cho **kết quả cuối**. Hai accumulator khác identity hoặc khác bố cục nội bộ có thể được xem là tương đương nếu finisher tạo ra cùng kết quả theo hợp đồng.

Ví dụ một collector chỉ báo tổng và số lượng **không bắt buộc giữ thứ tự phần tử**, trong khi collector tạo `List` trên ordered stream cần bảo toàn thứ tự encounter nếu điều đó thuộc hợp đồng.

**Lưu ý số học:** cộng `double` không kết hợp tuyệt đối do sai số làm tròn. Với `long`, tổng có thể tràn. Với `Math.addExact`, overflow gây lỗi và vị trí phát sinh lỗi có thể phụ thuộc cách nhóm. Không được tuyên bố một phép gộp “đúng về toán” khi miền dữ liệu của sản phẩm có yêu cầu số học khác.

## 10. toList, toSet và toCollection: chọn dạng chứa kết quả

Những collector đơn giản nhất trong `java.util.stream.Collectors`:

~~~java
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

List<String> source = List.of("B", "A", "B", "C");

List<String> list = source.stream()
    .collect(Collectors.toList());

Set<String> unique = source.stream()
    .collect(Collectors.toSet());

ArrayList<String> mutableList = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));

LinkedHashSet<String> orderedSet = source.stream()
    .collect(Collectors.toCollection(LinkedHashSet::new));
~~~

| Collector | Điều được cam kết | Điều không nên tự suy diễn |
| --- | --- | --- |
| `toList()` | Trả một `List` chứa phần tử | Không bảo đảm loại List, khả năng sửa, thread safety hay serializability |
| `toSet()` | Thu thập thành `Set` | Không bảo đảm loại Set hay thứ tự iteration |
| `toCollection(factory)` | Dùng loại collection do factory cung cấp | Không tự bảo đảm thread safety hoặc bất biến |

Muốn **chính xác một `ArrayList` mutable**, dùng `toCollection(ArrayList::new)`. Muốn giữ thứ tự thêm vào trong `Set`, dùng `LinkedHashSet` (với nguồn/thu thập phù hợp). Nếu chỉ cần danh sách kết quả thông thường, `toList()` là diễn đạt đủ rõ.

### Collectors.toList khác Stream.toList

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> viaCollector = List.of(1, 2, 3).stream()
    .collect(Collectors.toList());

List<Integer> viaStream = List.of(1, 2, 3).stream()
    .toList();
~~~

`Stream.toList()` từ Java 16 trả danh sách **không cho phép sửa bằng thao tác thay đổi List**. Ngược lại, **`Collectors.toList()` không có cam kết API về khả năng sửa**, dù một triển khai thường trả `ArrayList`. Không nên viết mã chỉ đúng khi nó tình cờ mutable.

`Collectors.toUnmodifiableList()` (Java 10) diễn đạt rõ một danh sách không cho phép sửa và **từ chối phần tử null**. Khi muốn khóa kết quả ngay sau thu thập, còn có `collectingAndThen` ở mục sau.

## 11. toMap: khóa duy nhất, khóa trùng và quy tắc gộp

Một bản đồ có hai chiều: **tính khóa** và **tính giá trị** từ từng phần tử.

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Product(String sku, String title) {}

List<Product> products = List.of(
    new Product("B-1", "Sách Java"),
    new Product("C-2", "Khóa học FP")
);

Map<String, String> bySku = products.stream()
    .collect(Collectors.toMap(
        Product::sku,
        Product::title
    ));

System.out.println(bySku.get("B-1")); // Sách Java
~~~

Hai tham số `keyMapper` và `valueMapper` là những hàm biến đổi phần tử. Với overload hai tham số, nếu **hai phần tử tạo cùng khóa**, collector ném `IllegalStateException` thay vì tự đoán cách giải quyết.

### Khóa trùng phải có chính sách rõ

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record StockEvent(String sku, int quantityDelta) {}

List<StockEvent> updates = List.of(
    new StockEvent("A", 2),
    new StockEvent("B", 3),
    new StockEvent("A", 5)
);

Map<String, Integer> deltaBySku = updates.stream()
    .collect(Collectors.toMap(
        StockEvent::sku,
        StockEvent::quantityDelta,
        Integer::sum
    ));

System.out.println(deltaBySku.get("A")); // 7
~~~

Hàm thứ ba `mergeFunction` quy định cách gộp **giá trị của khóa trùng**. Ở ví dụ, cộng hai thay đổi tồn kho là quyết định nghiệp vụ đúng. Nhưng một bản đồ “SKU → tên sản phẩm” với hai tên mâu thuẫn có thể cần **trả lỗi**, không nên luôn dùng “giữ phần tử đầu” hoặc “giữ phần tử cuối”.

### Giữ thứ tự khóa khi cần

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Integer> ordered = updates.stream()
    .collect(Collectors.toMap(
        StockEvent::sku,
        StockEvent::quantityDelta,
        Integer::sum,
        LinkedHashMap::new
    ));
~~~

Overload bốn tham số nhận `mapFactory` để chọn loại Map. Với `LinkedHashMap`, thứ tự iteration theo **thứ tự chèn của kết quả được xây**, nên việc bảo toàn encounter order và cách kết hợp vẫn quan trọng nếu dùng parallel pipeline.

**Không đưa null vào toMap một cách tùy tiện.** Hợp đồng của mapper/merge phải được kiểm tra; nhiều triển khai và overload của các collector bản đồ từ chối kết quả mapper null. Nếu “không có giá trị” là trạng thái hợp lệ, hãy mô hình bằng `Optional`/kiểu sum hoặc lọc/tách trường hợp thiếu trước khi thu thập.

## 12. groupingBy: từ từng phần tử tới nhiều nhóm

`groupingBy(classifier)` nhóm phần tử theo khóa do hàm phân loại tạo:

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

record Student(String name, String cohort) {}

List<Student> students = List.of(
    new Student("An", "K1"),
    new Student("Bình", "K2"),
    new Student("Chi", "K1")
);

Map<String, List<Student>> byCohort = students.stream()
    .collect(Collectors.groupingBy(Student::cohort));

System.out.println(byCohort.get("K1").size()); // 2
~~~

Ở đây:

- **Classifier** `Student::cohort` tính khóa nhóm từ mỗi phần tử.
- **Collector mặc định của nhóm** thu thập các phần tử thành danh sách.
- **Kết quả cuối** là một bản đồ từ khóa sang danh sách.

Đừng mặc định thứ tự các **khóa** của map hoặc loại Map được trả về. Nếu cần thứ tự khóa cụ thể, dùng overload nhận map factory hoặc sắp xếp kết quả theo yêu cầu.

### groupingBy với downstream collector

Ta không nhất thiết muốn lưu `List<Student>` trong mỗi nhóm. Có thể tính **số lượng**:

~~~java
Map<String, Long> countByCohort = students.stream()
    .collect(Collectors.groupingBy(
        Student::cohort,
        Collectors.counting()
    ));

System.out.println(countByCohort.get("K1")); // 2
~~~

`Collectors.counting()` là một **downstream collector**: thay vì biến cả Stream thành một kết quả, nó được áp dụng để tổng hợp **bên trong từng nhóm**.

Ví dụ tính tổng theo danh mục:

~~~java
import java.util.stream.Collectors;

Map<String, Long> totalsByCategory = sales.stream()
    .collect(Collectors.groupingBy(
        Sale::category,
        Collectors.summingLong(Sale::amountCents)
    ));
~~~

`groupingBy` quyết định **đưa phần tử vào nhóm nào**, còn `summingLong` quyết định **tích lũy trong nhóm ấy thế nào**. Đây là ví dụ rõ của **hợp thành các abstraction**, thay vì cần tự tạo vòng lặp lồng nhau cho mọi báo cáo.

## 13. partitioningBy: một trường hợp nhóm hai nhánh

`partitioningBy(predicate)` phân chia các phần tử theo **đúng hai khả năng boolean**:

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

List<Integer> numbers = List.of(1, 2, 3, 4, 5, 6);

Map<Boolean, List<Integer>> parts = numbers.stream()
    .collect(Collectors.partitioningBy(n -> n % 2 == 0));

System.out.println(parts.get(true));  // [2, 4, 6]
System.out.println(parts.get(false)); // [1, 3, 5]
~~~

`true` là nhóm thỏa điều kiện, `false` là nhóm không thỏa. Theo hợp đồng `partitioningBy`, map kết quả có **cả hai khóa boolean**, ngay cả khi một nhánh không có phần tử.

~~~java
Map<Boolean, Long> counts = numbers.stream()
    .collect(Collectors.partitioningBy(
        n -> n > 100,
        Collectors.counting()
    ));

System.out.println(counts.get(true));  // 0
System.out.println(counts.get(false)); // 6
~~~

`partitioningBy` là lựa chọn tự nhiên khi dữ liệu phân làm **hai lớp cố định**. Nếu có nhiều danh mục bằng `String` hoặc enum, `groupingBy` diễn đạt mục tiêu phù hợp hơn.

## 14. Các Collector thống kê: counting, summing, averaging và summarizing

Khi chỉ cần một đại lượng tổng hợp, `Collectors` cung cấp nhiều hàm dựng:

~~~java
import java.util.LongSummaryStatistics;
import java.util.Map;
import java.util.stream.Collectors;

long count = sales.stream()
    .collect(Collectors.counting());

long sum = sales.stream()
    .collect(Collectors.summingLong(Sale::amountCents));

double average = sales.stream()
    .collect(Collectors.averagingLong(Sale::amountCents));

LongSummaryStatistics statistics = sales.stream()
    .collect(Collectors.summarizingLong(Sale::amountCents));

System.out.println(count); // 3
System.out.println(sum);   // 50000
System.out.println(average); // khoảng 16666.6667
System.out.println(statistics.getMax()); // 25000
~~~

Các họ tương ứng còn có `summingInt`, `summingDouble`, `averagingInt`, `averagingDouble`, `summarizingInt` và `summarizingDouble`.

### Quy tắc với nguồn rỗng

~~~java
import java.util.stream.Collectors;
import java.util.stream.Stream;

long zeroCount = Stream.<Sale>empty()
    .collect(Collectors.counting()); // 0

long zeroSum = Stream.<Sale>empty()
    .collect(Collectors.summingLong(Sale::amountCents)); // 0

double emptyAverage = Stream.<Sale>empty()
    .collect(Collectors.averagingLong(Sale::amountCents)); // 0.0
~~~

Ở đây `0.0` là quy ước của `averagingLong` cho một luồng rỗng; nó **không tự diễn đạt “không có quan sát nào”** như một `OptionalDouble`. Nếu nghiệp vụ cần phân biệt “trung bình bằng 0” với “không có dữ liệu”, hãy giữ thêm `count` hoặc biểu diễn khả năng vắng mặt rõ ràng.

### Tràn số và độ chính xác không tự biến mất

`summingLong` có thể tràn khi tổng vượt phạm vi `long`; `averagingDouble` chịu sai số số thực; `summarizingLong` cho một đối tượng thống kê có trạng thái. Nếu tính tiền cần báo lỗi khi tràn, hãy chọn một chiến lược số học khác, chẳng hạn collector kiểm tra bằng `Math.addExact`, tính bằng `BigDecimal` hoặc kiểu tiền có chính sách miền rõ ràng.

Đổi `reduce` sang `Collectors.summingLong` không làm thuật toán trở thành phép cộng số nguyên vô hạn.

## 15. Downstream mapping, filtering và flatMapping

Downstream collector có thể **biến đổi dữ liệu trong từng nhóm**.

### mapping: biến đổi giá trị của mỗi nhóm

~~~java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

Map<String, List<String>> namesByCohort = students.stream()
    .collect(Collectors.groupingBy(
        Student::cohort,
        Collectors.mapping(
            Student::name,
            Collectors.toList()
        )
    ));

System.out.println(namesByCohort.get("K1")); // [An, Chi]
~~~

`groupingBy` nhận **Student** để phân loại, còn `mapping` đưa **String tên** cho collector của từng nhóm.

### filtering: khác với lọc trước khi groupingBy

Giả sử muốn biết **sinh viên có tên dài từ 4 ký tự trong từng khóa K1/K2**, kể cả nhóm có số người đạt điều kiện bằng 0:

~~~java
Map<String, List<Student>> longNamesByCohort = students.stream()
    .collect(Collectors.groupingBy(
        Student::cohort,
        Collectors.filtering(
            student -> student.name().length() >= 4,
            Collectors.toList()
        )
    ));
~~~

`filtering` ở **downstream** giữ các nhóm đã được tạo từ phần tử đi qua classifier, ngay cả khi nhóm đó không giữ lại phần tử nào sau bước lọc. Nếu gọi `stream().filter(...)` **trước** `groupingBy`, nhóm không còn phần tử hợp lệ có thể **không xuất hiện**.

### flatMapping: một phần tử tạo nhiều giá trị trong nhóm

~~~java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

record Article(String section, List<String> tags) {}

List<Article> articles = List.of(
    new Article("Java", List.of("stream", "lambda")),
    new Article("Java", List.of("lambda", "collector")),
    new Article("FP", List.of("pure", "fold"))
);

Map<String, Set<String>> tagsBySection = articles.stream()
    .collect(Collectors.groupingBy(
        Article::section,
        Collectors.flatMapping(
            article -> article.tags().stream(),
            Collectors.toSet()
        )
    ));

System.out.println(tagsBySection.get("Java").contains("collector"));
// true
~~~

`flatMapping` lấy một Stream từ mỗi phần tử, đưa các phần tử của stream ấy vào downstream, rồi quản lý việc đóng stream theo hợp đồng collector. Ở đây `toSet` loại nhãn trùng trong mỗi nhóm.

Ba công cụ `mapping`, `filtering` và `flatMapping` minh họa **hợp thành**: thay vì tự quản lý các cấu trúc nhóm mutable ở nhiều tầng, ta mô tả phép tổng hợp bằng những thành phần có kiểu.

## 16. joining: hoàn tất thành một chuỗi

`joining` dùng khi các phần tử đã là `CharSequence` và kết quả mong muốn là một chuỗi:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of("An", "Bình", "Chi");

String csv = names.stream()
    .collect(Collectors.joining(", "));

String display = names.stream()
    .collect(Collectors.joining(", ", "[", "]"));

System.out.println(csv);     // An, Bình, Chi
System.out.println(display); // [An, Bình, Chi]
~~~

Các tham số `delimiter`, `prefix` và `suffix` ảnh hưởng **kết quả cuối**. Bên trong, collector có thể tích lũy qua một bộ dựng chuỗi thay vì tạo chuỗi mới sau mỗi phần tử.

~~~java
String none = List.<String>of().stream()
    .collect(Collectors.joining(", ", "[", "]"));

System.out.println(none); // []
~~~

**Không nhầm `joining` với sinh CSV hoàn chỉnh**: CSV thực tế có quy tắc escape dấu phẩy, dấu ngoặc kép và xuống dòng. `joining(",")` chỉ nối chuỗi; nếu dữ liệu có dấu phân cách, cần hàm escape thích hợp trước bước joining hoặc dùng thư viện định dạng có hợp đồng đúng.

## 17. collectingAndThen: hoàn tất kết quả bằng một bước bổ sung

`collectingAndThen(downstream, finisher)` nhận một collector và thêm **một bước hoàn tất**.

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<String> immutableNames = names.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.toList(),
        List::copyOf
    ));

System.out.println(immutableNames); // [An, Bình, Chi]

// immutableNames.add("D"); // UnsupportedOperationException.
~~~

Hai bước có ý nghĩa:

1. `toList()` thu thập các phần tử vào kết quả trung gian.
2. `List.copyOf` tạo kết quả cuối không cho phép sửa qua API List.

Không cần chia đoạn mã thành hai lần terminal operation. `collectingAndThen` biến “tổng hợp rồi hoàn tất” thành **một Collector được hợp thành**.

### Finisher không nhất thiết tạo collection

~~~java
record Report(long count, long totalLength) {}

Report report = names.stream()
    .collect(Collectors.collectingAndThen(
        Collectors.summarizingInt(String::length),
        stats -> new Report(
            stats.getCount(),
            stats.getSum()
        )
    ));

System.out.println(report.count());       // 3
System.out.println(report.totalLength()); // 9
~~~

`summarizingInt` tạo thống kê trung gian `IntSummaryStatistics`; finisher đọc số lượng và tổng độ dài **từ chính những phần tử đã tiêu thụ** để tạo record `Report`. Không cần đọc `names.size()` từ nguồn bên ngoài, bởi nếu pipeline có `filter` hoặc nguồn khác, kích thước danh sách gốc có thể không còn đúng với kết quả thu thập. Nếu cần hai phép tổng hợp độc lập hoặc khác kiểu, `teeing` ở mục tiếp theo là một lựa chọn khác.

## 18. teeing: phối hợp hai Collector độc lập trong một lượt

`Collectors.teeing` (Java 12) cho phép **cùng một phần tử của nguồn** đi tới **hai downstream collector**, sau đó kết hợp hai kết quả thành một:

~~~java
import java.util.List;
import java.util.stream.Collectors;

record SalesSummary(long count, long totalCents) {}

SalesSummary summary = sales.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.summingLong(Sale::amountCents),
        SalesSummary::new
    ));

System.out.println(summary.count());      // 3
System.out.println(summary.totalCents()); // 50000
~~~

Chữ ký khái niệm:

\[
\begin{aligned}
\operatorname{teeing}:&
\ \operatorname{Collector<T,?,R_1>}\\
&\times\operatorname{Collector<T,?,R_2>}\\
&\times (R_1,R_2\rightarrow R)
\ \rightarrow\operatorname{Collector<T,?,R>}
\end{aligned}
\]

Ví dụ không phải duyệt `sales.stream()` hai lần để tính số lượng và tổng. Runtime dùng một Collector hợp thành với hai accumulator nội bộ, rồi áp dụng hàm gộp cuối cùng.

`teeing` phù hợp khi hai kết quả **độc lập trên cùng các phần tử** và có một bước kết hợp rõ nghĩa. Nó không có nghĩa hai phép có hiệu ứng được phép tùy ý chạy song song hoặc thay thứ tự vì muốn nhanh hơn.

### Có thể tạo kết quả trung gian có tên

~~~java
record LengthReport(long words, double averageLength) {}

LengthReport lengthReport = names.stream()
    .collect(Collectors.teeing(
        Collectors.counting(),
        Collectors.averagingInt(String::length),
        LengthReport::new
    ));
~~~

`LengthReport` là một **product type** chứa hai đại lượng liên quan; cách này giúp tránh `Pair<Long, Double>` không rõ `first` và `second` là gì.

## 19. Viết custom Collector: tích lũy mutable, trả record bất biến

Sau khi hiểu các thành phần, ta có thể viết một Collector riêng khi thư viện chuẩn không cung cấp đúng kết quả cần dùng.

Yêu cầu ví dụ: từ một Stream chuỗi, tính **số từ**, **tổng độ dài** và **độ dài trung bình**. Kết quả cuối phải có **kiểu có tên** và không làm lộ accumulator mutable.

### 19.1. Định nghĩa kết quả và accumulator

~~~java
import java.util.Objects;
import java.util.stream.Collector;

public final class WordSummaryCollectors {
    private WordSummaryCollectors() {}

    public record WordSummary(
        long count,
        long totalLength,
        double averageLength
    ) {}

    private static final class Acc {
        private long count;
        private long totalLength;

        void add(String word) {
            Objects.requireNonNull(word, "word");
            count = Math.addExact(count, 1L);
            totalLength = Math.addExact(
                totalLength,
                (long) word.length()
            );
        }

        Acc merge(Acc right) {
            count = Math.addExact(count, right.count);
            totalLength = Math.addExact(
                totalLength,
                right.totalLength
            );
            return this;
        }

        WordSummary finish() {
            double average = count == 0L
                ? 0.0
                : (double) totalLength / count;

            return new WordSummary(
                count,
                totalLength,
                average
            );
        }
    }

    public static Collector<String, ?, WordSummary> toWordSummary() {
        return Collector.of(
            Acc::new,
            Acc::add,
            Acc::merge,
            Acc::finish
        );
    }
}
~~~

Trong ví dụ:

| Thành phần | Cài đặt | Kiểu/ý nghĩa |
| --- | --- | --- |
| `supplier` | `Acc::new` | Tạo một `Acc` rỗng |
| `accumulator` | `Acc::add` | Đưa một `String` vào `Acc` |
| `combiner` | `Acc::merge` | Gộp hai `Acc` |
| `finisher` | `Acc::finish` | Tạo `WordSummary` |

Chữ ký trả về `Collector<String, ?, WordSummary>` cố tình che kiểu `Acc`: người sử dụng **không cần và không nên can thiệp vào trạng thái trung gian**.

### 19.2. Sử dụng custom collector

~~~java
import java.util.List;

List<String> words = List.of("Java", "FP", "Stream");

WordSummaryCollectors.WordSummary stats = words.stream()
    .collect(WordSummaryCollectors.toWordSummary());

System.out.println(stats.count());         // 3
System.out.println(stats.totalLength());   // 12
System.out.println(stats.averageLength()); // 4.0
~~~

`count = 3`, `totalLength = 4 + 2 + 6 = 12` và `averageLength = 12 / 3 = 4.0`.

Đối với danh sách rỗng:

~~~java
WordSummaryCollectors.WordSummary empty =
    List.<String>of().stream()
        .collect(WordSummaryCollectors.toWordSummary());

System.out.println(empty.count());         // 0
System.out.println(empty.totalLength());   // 0
System.out.println(empty.averageLength()); // 0.0
~~~

`0.0` ở đây là **quyết định biểu diễn**: không có từ nào thì trung bình chưa thực sự được xác định. Một thiết kế chặt hơn có thể trả `OptionalDouble` hoặc một kiểu `NoData/HasData` nếu người gọi cần phân biệt.

**Chú ý chi tiết ngôn ngữ:** `String.length()` đếm **đơn vị mã UTF-16**, không đếm chính xác số ký tự người dùng cảm nhận hoặc số code point Unicode. Nếu báo cáo là “số ký tự hiển thị”, cần định nghĩa và triển khai phép đếm phù hợp.

### 19.3. Vì sao hai lần cộng trong merge là đúng ý nghĩa?

Cho hai nhóm:

~~~text
Nhóm trái:  ["Java", "FP"] → (count=2, length=6)
Nhóm phải: ["Stream"]     → (count=1, length=6)
                        gộp
                         ▼
                     (3, 12)
~~~

Hai trường `count` và `totalLength` có thể cộng từng thành phần. Khi làm trung bình, ta **không lấy trung bình của hai trung bình nhóm** một cách đơn giản nếu kích thước nhóm khác nhau. Finisher chỉ chạy khi đã có tổng `count` và `totalLength`, nên tính được trung bình **có trọng số đúng theo số phần tử**.

Ví dụ hai nhóm có trung bình 2.0 (một từ) và 10.0 (chín từ): trung bình toàn bộ không phải 6.0. Cần tích lũy **tổng độ dài và số lượng**, rồi mới chia.

## 20. Đừng dùng combiner sai: ví dụ trung bình của trung bình

Một collector không đúng có thể giữ mỗi nhóm bằng một giá trị `average` rồi gộp bằng cách lấy trung bình cộng:

~~~java
record WrongPartial(long count, double average) {}

static WrongPartial wrongMerge(
    WrongPartial left,
    WrongPartial right
) {
    return new WrongPartial(
        left.count() + right.count(),
        (left.average() + right.average()) / 2.0
    );
}
~~~

Điều này **sai khi số phần tử của các nhóm khác nhau**, và còn làm lệch kết quả khi thay cách nhóm:

~~~java
WrongPartial a = new WrongPartial(1, 2.0);
WrongPartial b = new WrongPartial(1, 4.0);
WrongPartial c = new WrongPartial(1, 10.0);

WrongPartial leftGrouped =
    wrongMerge(wrongMerge(a, b), c);

WrongPartial rightGrouped =
    wrongMerge(a, wrongMerge(b, c));

System.out.println(leftGrouped.average());  // 6.5
System.out.println(rightGrouped.average()); // 4.5
~~~

Với ba phần tử `2,4,10`, trung bình thực là `16/3`, khoảng `5.333...`. Hai cách gộp sai cho hai kết quả khác nhau, vi phạm **tính kết hợp**.

### Cách đúng: giữ đủ thống kê để gộp

~~~java
record Partial(long count, long sum) {}

static Partial merge(Partial left, Partial right) {
    return new Partial(
        Math.addExact(left.count(), right.count()),
        Math.addExact(left.sum(), right.sum())
    );
}

static double average(Partial partial) {
    return partial.count() == 0L
        ? 0.0
        : (double) partial.sum() / partial.count();
}
~~~

Trong **miền dữ liệu không gây overflow**, cộng số lượng và tổng rồi chia ở cuối cho phép kết quả nhất quán với cách chia nhóm.

**Nguyên tắc:** nếu kết quả cuối không chứa đủ thông tin để gộp đúng, hãy đặt thông tin ấy trong **kiểu accumulator `A`** và chỉ chuyển sang kết quả công khai `R` ở finisher.

## 21. Characteristics: đặc tính là lời hứa về cách tích lũy

Ngoài bốn hàm chính, một Collector còn báo các **đặc tính** thông qua `characteristics()`:

~~~java
import java.util.Set;
import java.util.stream.Collector;

Set<Collector.Characteristics> properties =
    WordSummaryCollectors.toWordSummary().characteristics();

System.out.println(properties);
// Collector tự tạo ở trên không khai báo đặc tính đặc biệt.
~~~

Ba đặc tính phổ biến:

| Đặc tính | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `IDENTITY_FINISH` | Finisher là phép đồng nhất, kiểu tích lũy phù hợp để trả trực tiếp | **Không khai báo** nếu A khác R hoặc finisher thực sự chuyển dữ liệu |
| `UNORDERED` | Kết quả không bị ràng buộc bởi encounter order | Không phù hợp với collector cần giữ thứ tự như danh sách báo cáo |
| `CONCURRENT` | Accumulator có thể chấp nhận nhiều lời gọi đồng thời trên cùng container | Chỉ khai báo khi accumulator/container thật sự hỗ trợ |

### IDENTITY_FINISH không có nghĩa “kết quả bất biến”

Nếu một Collector dùng `ArrayList<T>` làm accumulator và trả thẳng chính đối tượng ấy, finisher có thể là identity. Nhưng danh sách vẫn **mutable**.

Ngược lại, custom collector ở mục 19:

~~~text
Acc (mutable) --finish--> WordSummary (record)
~~~

không có `IDENTITY_FINISH`. Nếu khai báo sai, runtime có thể bỏ qua bước hoàn tất và trả kiểu không đúng hoặc hành vi không phù hợp hợp đồng.

### UNORDERED không phải ngẫu nhiên đảo thứ tự

`UNORDERED` chỉ nói **thứ tự encounter không là một phần của hợp đồng kết quả**. Ví dụ, `Set` thường chỉ quan tâm phần tử nào có mặt, không quan tâm thứ tự duyệt. Không có nghĩa một collector được tùy ý bỏ các phần tử hoặc trả kết quả không nhất quán.

### CONCURRENT yêu cầu cài đặt đồng thời thật

Không thể chỉ thêm `CONCURRENT` cho một collector dùng chung `ArrayList` hoặc bộ đếm `long` không đồng bộ rồi mong nó trở nên an toàn. Đặc tính này là **lời cam kết của tác giả Collector** với triển khai Stream.

Trong thông thường, một Collector không concurrent vẫn có thể được dùng trên **parallel stream**: framework tạo nhiều accumulator cục bộ và gọi combiner để gộp. **Parallel-safe collection không đồng nghĩa concurrent accumulation trên cùng một A**.

## 22. Parallel stream và cách dùng characteristics

Với một Collector không concurrent, một luồng song song có thể được chia:

~~~text
           Stream nguồn
            /       \
           /         \
       nhánh A       nhánh B
         │             │
     supplier A     supplier B
         │             │
     accumulate     accumulate
         │             │
         └── combiner ─┘
                 │
              finisher
                 │
              kết quả
~~~

Các accumulator cục bộ không bắt buộc được cập nhật đồng thời **trên cùng một đối tượng**. Điều này giúp các collector có trạng thái mutable cục bộ hoạt động đúng trong nhiều trường hợp song song nếu combiner giữ đúng luật.

### Khi một accumulator có thể được chia sẻ?

Với collector có `CONCURRENT`, triển khai Stream có thể tích lũy đồng thời vào **cùng** container nếu **collector có `UNORDERED` hoặc stream không có encounter order**. Nếu cần bảo toàn một encounter order mà collector không tuyên bố unordered, runtime phải tôn trọng ngữ nghĩa ấy và có thể không sử dụng concurrent reduction trên cùng container.

Một ví dụ:

~~~java
import java.util.List;
import java.util.concurrent.ConcurrentMap;
import java.util.stream.Collectors;

ConcurrentMap<String, Long> counts = students.parallelStream()
    .collect(Collectors.groupingByConcurrent(
        Student::cohort,
        Collectors.counting()
    ));
~~~

`groupingByConcurrent` tạo một kết quả `ConcurrentMap` và là collector **concurrent, unordered**. Nó không cam kết giữ encounter order của các danh sách/giá trị nhóm theo cách `groupingBy` trên ordered stream có thể giữ.

Không nên thay `groupingBy` thành `groupingByConcurrent` chỉ vì thấy chữ “parallel”. Hãy hỏi trước:

- Thứ tự phần tử trong từng nhóm có quan trọng không?
- Kết quả có yêu cầu loại Map hoặc đặc tính đồng bộ cụ thể không?
- Phân bố khóa có dẫn tới nhiều luồng tranh chấp cùng một nhóm không?
- Đã đo trên dữ liệu thật chưa?

### Parallel không luôn nhanh hơn

Với vài trăm phần tử hoặc một phép biến đổi rất nhẹ, chi phí chia việc, tạo/gộp accumulator và đồng bộ có thể vượt phần lợi ích. Với collector có finisher tốn kém hoặc nhiều dữ liệu đổ về một khóa, lợi ích song song cũng không được bảo đảm.

**Chọn thuật toán và luật đúng trước; dùng benchmark sau.**

## 23. Reduce khác Collect: bất biến trong phép gấp, mutation trong tích lũy

`reduce` và `collect` đều là **terminal operations** để gộp dữ liệu, nhưng thường biểu đạt các kiểu tính toán khác nhau.

### Reduce trên giá trị bất biến

~~~java
import java.util.List;

long total = sales.stream()
    .map(Sale::amountCents)
    .reduce(0L, Long::sum);

System.out.println(total); // 50000
~~~

`reduce` mô tả phép kết hợp giữa các **giá trị** bằng toán tử. Với giá trị bất biến và toán tử kết hợp hợp lệ, đây là một mô hình gọn cho tổng, tích hoặc nhiều phép gấp khác.

### Collect với bộ tích lũy mutable có kiểm soát

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Long> amounts = sales.stream()
    .map(Sale::amountCents)
    .collect(Collectors.toList());
~~~

Nếu muốn tạo một collection lớn, việc dùng `reduce` để liên tục tạo bản sao một danh sách mới có thể gây sao chép dữ liệu không cần thiết.

### Không sử dụng reduce bằng cách sửa identity dùng chung

Ví dụ **không nên dùng**:

~~~java
import java.util.ArrayList;
import java.util.List;

// Sai thiết kế: identity mutable dùng chung giữa các nhánh.
List<String> result = names.parallelStream().reduce(
    new ArrayList<>(),
    (list, name) -> {
        list.add(name);
        return list;
    },
    (left, right) -> {
        left.addAll(right);
        return left;
    }
);
~~~

Đối tượng `new ArrayList<>()` ở đây được dùng làm **identity của reduce**. Thao tác tích lũy **sửa chính identity**, phá kỳ vọng về phép gộp không có mutation quan sát được trong reduce, nhất là khi chạy song song.

Cách phù hợp:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<String> collected = names.parallelStream()
    .collect(Collectors.toCollection(ArrayList::new));
~~~

Collector mô tả rõ việc **tạo accumulator mới cho từng phần**, **thêm phần tử** và **kết hợp**. Đây là một khác biệt thiết kế quan trọng: `reduce` dành cho phép gộp giá trị, `collect` dành cho **mutable reduction** có hợp đồng.

### Stream.collect còn có overload ba tham số

Ngoài `collect(Collector)`, `Stream<T>` còn có:

~~~java
<R> R collect(
    java.util.function.Supplier<R> supplier,
    java.util.function.BiConsumer<R, ? super T> accumulator,
    java.util.function.BiConsumer<R, R> combiner
);
~~~

Ví dụ:

~~~java
import java.util.ArrayList;
import java.util.List;

ArrayList<String> output = names.stream().collect(
    ArrayList::new,
    ArrayList::add,
    ArrayList::addAll
);
~~~

Overload này tạo và gộp một kết quả mutable bằng ba hàm, **không có finisher riêng** như trong `Collector<T,A,R>`. Khi cần kết quả khác accumulator hoặc tái sử dụng chiến lược tổng hợp giữa nhiều API, một `Collector` rõ tên thường linh hoạt hơn.

Với `IntStream`, `LongStream` và `DoubleStream`, API `collect` nguyên thủy sử dụng overload ba hàm tương ứng với `ObjIntConsumer`/`ObjLongConsumer`/`ObjDoubleConsumer` và `BiConsumer`, chứ không trực tiếp nhận một generic `Collector` như `Stream<T>`.

## 24. Tích lũy an toàn: tránh rò rỉ trạng thái, null và nguồn bị sửa

Một Collector có thể trả kết quả đúng với vài phần tử thử nghiệm nhưng vẫn không ổn định khi:

- **Supplier trả state toàn cục**, khiến các lượt collect lẫn nhau.
- **Accumulator sửa chính nguồn**, vi phạm yêu cầu non-interfering của Stream.
- **Combiner bỏ nhánh phải**, làm mất dữ liệu khi thực thi có chia nhóm.
- **Finisher trả tham chiếu mutable không mong muốn**, trong khi API hứa bất biến.
- **Merge function dựa trên trạng thái thời gian hoặc thứ tự thread**, không bảo đảm kết quả.
- **Null xuất hiện tại điểm không được hỗ trợ**, dẫn tới lỗi chỉ xuất hiện sau khi dữ liệu đến.
- **Kết quả bị sửa sau khi dùng làm khóa của Map**, khiến hash/equality thay đổi.

### Ví dụ về mutation ngoài phạm vi

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> shared = new ArrayList<>();

// Không dùng một callback kiểu này trong pipeline song song:
List<Integer> doubled = List.of(1, 2, 3, 4)
    .stream()
    .map(n -> {
        shared.add(n); // Tác dụng phụ ở ngoài kết quả map.
        return n * 2;
    })
    .collect(Collectors.toList());
~~~

Ngay cả khi đoạn mã tuần tự in ra kết quả dễ hiểu, nó tạo **một kênh trạng thái thứ hai** ở `shared`. Nếu `shared` thực sự là kết quả cần có, hãy mô tả phép thu thập ở một ranh giới Collector thay vì viết mutation như hệ quả ngầm của `map`.

### Một phần tử null không tự động biến thành lỗi có kiểu

`Collectors.toList()` có thể chứa giá trị null theo hợp đồng cho phép của một `List`, nhưng `List.copyOf` và `Collectors.toUnmodifiableList()` không cho phép null. `groupingBy` không chấp nhận **khóa phân nhóm null**. `toMap` đòi hỏi chính sách riêng với null trong mapper/merge.

Hãy phân biệt:

1. **Dữ liệu có thể thiếu:** biểu diễn bằng `Optional` hoặc kiểu miền có biến thể thiếu khi phù hợp.
2. **Dữ liệu sai:** trả lỗi có kiểu hoặc xác thực trước khi thu thập.
3. **Lỗi kỹ thuật:** callback ném exception hoặc nguồn I/O thất bại.

Collector không tự bắt hoặc chuyển mọi ngoại lệ thành `Result`. Khi downstream có thể ném, terminal operation có thể thất bại và những hiệu ứng đã xảy ra bên ngoài **không được rollback tự động**.

## 25. Thiết kế API nghiệp vụ: Collector trả báo cáo thay vì bộ đệm

Một API tốt thường trả **kiểu có tên**, thay vì tiết lộ chi tiết tích lũy.

~~~java
record CheckoutTotals(
    long lineCount,
    long totalCents
) {}

static CheckoutTotals calculateTotals(
    List<Sale> sales
) {
    return sales.stream().collect(
        java.util.stream.Collectors.teeing(
            java.util.stream.Collectors.counting(),
            java.util.stream.Collectors.summingLong(
                Sale::amountCents
            ),
            CheckoutTotals::new
        )
    );
}
~~~

Người gọi chỉ cần biết `CheckoutTotals`. Nó không quan tâm runtime dùng bao nhiêu accumulator, bao nhiêu thread hay map mutable nào để xây kết quả.

Nhưng cần bảo đảm **đúng miền nghiệp vụ**:

- Số tiền có thể âm không? Nếu không, xác thực trước hoặc ngay trong kiểu `Sale`.
- Cộng `long` có thể tràn không? Nếu có, cần chiến lược số học chính xác.
- Có bản ghi hủy hoặc điều chỉnh cần tính khác không?
- “Tổng” là tổng của snapshot nào khi dữ liệu bên ngoài đang thay đổi?
- API có cần phân biệt không có đơn hàng với tổng bằng 0 không?

Việc dùng Collector **không thay thế thiết kế kiểu dữ liệu, bất biến nghiệp vụ hoặc tính nhất quán của hệ thống**.

### Tính thuần của bước tổng hợp phụ thuộc nguồn và callback

Nếu `sales` là một danh sách giá trị bất biến và các hàm lấy khóa/giá trị không đọc môi trường, kết quả tổng hợp có thể được suy luận từ input. Nếu callback gọi `Date.now()`, đọc database, sửa danh sách dùng chung hoặc nguồn bị thay đổi đồng thời, cùng một lời gọi cú pháp `collect` có thể không còn cùng ý nghĩa quan sát được.

## 26. Kiểm thử Collector bằng kết quả và bằng luật

Với collector tự viết, cần kiểm thử nhiều hơn “một danh sách ba phần tử cho kết quả mong đợi”.

### 26.1. Trường hợp cơ bản và rỗng

~~~java
import java.util.List;

var collector = WordSummaryCollectors.toWordSummary();

var summary = List.of("A", "BB", "CCC").stream()
    .collect(collector);

if (summary.count() != 3L ||
    summary.totalLength() != 6L ||
    summary.averageLength() != 2.0) {
    throw new AssertionError("wrong summary");
}

var empty = List.<String>of().stream()
    .collect(WordSummaryCollectors.toWordSummary());

if (empty.count() != 0L || empty.totalLength() != 0L) {
    throw new AssertionError("wrong empty case");
}
~~~

### 26.2. So sánh sequential và parallel trong miền hợp lệ

~~~java
import java.util.List;

List<String> input = List.of(
    "Java", "Stream", "Lambda", "Collector", "FP"
);

var sequential = input.stream()
    .collect(WordSummaryCollectors.toWordSummary());

var parallel = input.parallelStream()
    .collect(WordSummaryCollectors.toWordSummary());

if (!sequential.equals(parallel)) {
    throw new AssertionError("parallel mismatch");
}
~~~

Ví dụ đếm độ dài nguyên rồi chia ở cuối, nên dữ liệu nhỏ trong miền số cho kết quả giống nhau. Với **đại lượng số thực** cần cộng các `double`, các cách nhóm khác nhau có thể dẫn tới sai khác làm tròn; khi đó kiểm thử có thể cần định nghĩa **ngưỡng sai số** thay vì ép bằng tuyệt đối.

### 26.3. Kiểm tra tính kết hợp của combiner

Nếu tự triển khai combiner, có thể tạo các accumulator cục bộ tương ứng ba đoạn dữ liệu rồi gộp theo hai cách:

~~~text
leftGrouped  = combine(combine(A, B), C)
rightGrouped = combine(A, combine(B, C))
~~~

Vì combiner có thể **sửa A và B**, không được dùng **cùng một bộ ba đối tượng mutable** cho cả hai phép thử mà không tạo bản sao mới. Hãy tạo các accumulator mới và thêm cùng dữ liệu vào từng nhóm trước mỗi lần thử.

Với custom collector ở mục 19, `Acc` là private nên kiểm thử từ bên ngoài nên ưu tiên **so kết quả thu thập từ cùng nguồn khi chia thành những danh sách nguồn theo các kiểu khác nhau** hoặc thêm test package-private phù hợp nếu thật sự cần kiểm tra trực tiếp chi tiết cài đặt.

### 26.4. Kiểm tra các bất biến khác

- **Lỗi khóa trùng:** `toMap` không có merge function phải báo lỗi khi trùng khóa.
- **Không mất phần tử:** collector danh sách phải giữ đủ phần tử theo hợp đồng.
- **Không làm thay đổi nguồn:** cùng danh sách nguồn giữ nguyên sau terminal operation.
- **Kết quả bất biến khi đã hứa:** collector hoàn tất bằng `List.copyOf` không cho phép sửa.
- **Nhóm không có dữ liệu hợp lệ:** `partitioningBy` vẫn có hai khóa; downstream `filtering` có thể để nhóm rỗng.
- **Thứ tự:** không kiểm tra thứ tự map/set nếu API không cam kết.
- **Null:** kiểm tra đúng ranh giới collector có thể từ chối giá trị/khóa null.
- **Không tạo state xuyên các lần collect:** chạy collector nhiều lần trên các nguồn độc lập không trộn dữ liệu.

Property-based testing có thể sinh nhiều dãy và cách chia nhóm để tìm phản ví dụ cho các luật. Nhưng kiểm thử mẫu không thay thế hợp đồng của Collector khi triển khai song song hoặc dữ liệu lớn.

## 27. Hiệu năng: đừng tạo collector phức tạp khi có sẵn phép đơn giản

`collect` rất linh hoạt, nhưng có chi phí:

- Tạo accumulator mới qua `supplier`.
- Duyệt phần tử và gọi callback `accumulator`.
- Kết hợp accumulator khi pipeline được chia.
- Chạy `finisher` nếu cần.
- Có thể cấp phát Map/List/Set/record kết quả.

Trong các phép tổng đơn giản trên primitive, API `IntStream.sum()` hay `LongStream.sum()` có thể diễn đạt mục tiêu trực tiếp hơn việc boxing và dùng `Collectors.summingLong`.

~~~java
long total = sales.stream()
    .mapToLong(Sale::amountCents)
    .sum();
~~~

Điểm khác không chỉ là tốc độ: pipeline trên chọn **một đại lượng primitive và tổng nó**, trong khi `groupingBy(..., summingLong(...))` diễn đạt yêu cầu **nhiều nhóm**. Hãy chọn API theo **hình dạng kết quả** trước khi tối ưu.

### Tính chi phí toàn pipeline

`Collectors.toList()` có thể phù hợp khi cần giữ mọi phần tử. Nhưng nếu chỉ cần **một tổng**, thu thập hàng triệu đối tượng vào danh sách để rồi cộng sau là công việc thừa.

~~~java
// Có thể tạo dữ liệu trung gian lớn không cần thiết:
List<Long> amounts = sales.stream()
    .map(Sale::amountCents)
    .collect(java.util.stream.Collectors.toList());

long totalFromList = amounts.stream()
    .mapToLong(Long::longValue)
    .sum();

// Nếu chỉ cần tổng:
long directTotal = sales.stream()
    .mapToLong(Sale::amountCents)
    .sum();
~~~

Các thao tác collector có thể tăng bộ nhớ, nhưng cũng có thể giảm mã thủ công, tận dụng một lượt duyệt và tránh sao chép dữ liệu theo cách kém hiệu quả. Không có kết luận “Collector luôn nhanh” hoặc “Collector luôn chậm”.

Nếu cần tối ưu, hãy **đo workload thật**: kích thước nguồn, độ phân bố khóa, số nhóm, memory allocation, GC, mức độ song song, thứ tự kết quả và chi phí finisher. Với microbenchmark, dùng JMH hoặc công cụ tương đương để tránh các sai lệch từ JIT và warmup.

## 28. Những sai lầm thường gặp

| Biểu hiện | Vì sao nguy hiểm? | Cách sửa |
| --- | --- | --- |
| Nghĩ `Collector<T,A,R>` chỉ có hai kiểu | Bỏ qua accumulator khác kết quả cuối | Phân biệt rõ T, A và R |
| Supplier trả một `ArrayList` dùng chung | Dữ liệu của nhiều nhánh/lượt collect lẫn nhau | Cung cấp container mới theo mỗi lần gọi |
| Combiner bỏ nhánh phải | Mất dữ liệu khi phải gộp | Dùng phép gộp đúng luật |
| Combiner lấy trung bình của hai trung bình | Không kết hợp, sai nhóm không đều | Giữ sum và count tới finisher |
| Đánh dấu `IDENTITY_FINISH` khi A khác R | Runtime có thể bỏ finisher cần thiết | Không khai báo nếu cần chuyển A → R |
| Đánh dấu `CONCURRENT` cho `ArrayList` không bảo vệ | Race condition nếu cùng container được tích lũy đồng thời | Chỉ khai báo với thiết kế đồng thời hợp lệ |
| Dùng `toMap` khi khóa có thể trùng, không có merge | `IllegalStateException` | Xác định quy tắc trùng khóa tường minh |
| Tin `toSet` hoặc `groupingBy` có thứ tự Map cố định | Code phụ thuộc chi tiết triển khai | Chọn factory/sort theo yêu cầu |
| Tin `Collectors.toList()` luôn mutable | API không cam kết | Chọn `toCollection` hoặc `toUnmodifiableList` |
| Đặt I/O bắt buộc trong mapper/accumulator/finisher | Khó kiểm soát lỗi, số lần gọi, retry | Tách lớp điều phối hiệu ứng |
| Dùng `reduce` sửa identity mutable | Phá luật gộp, có thể lỗi song song | Dùng `collect` để tích lũy mutable |
| Xem empty average = 0.0 là có quan sát 0 | Nhầm không dữ liệu với dữ liệu bằng 0 | Giữ count hoặc Optional |
| Bỏ qua overflow/rounding | Kết quả thống kê có thể sai | Chọn kiểu số và chính sách lỗi |
| Dùng `parallel()` vì nghĩ luôn nhanh | Chi phí split/combine hoặc tranh chấp cao | Đo theo nguồn và phân bố khóa |

Những lỗi trên phần lớn đến từ việc **chỉ nhìn thấy cú pháp lambda và collector**, mà quên **hợp đồng dữ liệu và luật tổng hợp**. Một Collector tốt không cần trừu tượng phức tạp; nó cần người đọc hiểu **đối tượng trung gian thuộc về ai, gộp ra sao và kết quả được phép sử dụng thế nào**.

## 29. Bài tập thực hành

Các bài tập sử dụng Java 17. Hãy tự dự đoán kết quả và giải thích **kiểu `T`, `A`, `R`** trước khi chạy code. Với ví dụ tích lũy có trạng thái, chỉ cho phép mutable state **bên trong collector**, không dùng một danh sách toàn cục để thu kết quả.

### Bài 1 — Gán vai trò bốn thành phần

Đề xuất cách cài một Collector tạo `List<String>` từ `Stream<String>`. Xác định:

- `supplier` tạo gì?
- `accumulator` cập nhật gì?
- `combiner` gộp ra sao?
- `finisher` có cần chuyển dữ liệu không?

Giải thích điều gì sẽ xảy ra nếu supplier luôn trả **cùng một mảng danh sách dùng chung**.

### Bài 2 — Chọn collector theo kết quả

Với danh sách tên `["An","Bình","An","Chi"]`, hãy tạo:

1. Danh sách giữ phần tử trùng.
2. Tập hợp tên duy nhất, không đòi thứ tự.
3. Tập hợp tên duy nhất, bảo toàn thứ tự chèn.
4. Chuỗi dạng `"An | Bình | An | Chi"`.

Chọn `toList`, `toSet`, `toCollection`, `joining` sao cho hợp đồng phù hợp; giải thích các cam kết về thứ tự và khả năng sửa.

### Bài 3 — Xử lý khóa trùng trong toMap

Cho các dòng `StockEvent("A",2)`, `StockEvent("A",-1)` và `StockEvent("B",5)`. Thử `toMap` hai tham số và dự đoán lỗi. Sau đó dùng `Integer::sum` làm merge function. Nếu yêu cầu **mỗi SKU xuất hiện đúng một lần**, giải thích vì sao không nên âm thầm cộng và cần báo lỗi trùng khóa.

### Bài 4 — groupingBy với downstream

Cho `Student(name, cohort)`, viết ba kiểu báo cáo:

1. `cohort → List<Student>`.
2. `cohort → Long` đếm số lượng.
3. `cohort → List<String>` chỉ giữ tên.

Giải thích `classifier` và `downstream collector` khác nhau về vai trò như thế nào.

### Bài 5 — filtering trong nhóm và lọc ngoài nhóm

Cho hai khóa `K1`, `K2`, trong đó chỉ sinh viên của `K1` đạt điều kiện tên dài hơn 5 ký tự. So sánh:

~~~java
students.stream()
    .filter(student -> student.name().length() > 5)
    .collect(Collectors.groupingBy(Student::cohort));
~~~

và

~~~java
students.stream()
    .collect(Collectors.groupingBy(
        Student::cohort,
        Collectors.filtering(
            student -> student.name().length() > 5,
            Collectors.toList()
        )
    ));
~~~

Trả lời khi nào nhóm `K2` bị bỏ hẳn và khi nào xuất hiện với danh sách rỗng.

### Bài 6 — Tính tổng, đếm và trung bình

Dùng `teeing` để tạo record `Summary(long count, long totalCents)` từ `List<Sale>`. Viết thêm phương thức tính trung bình; quyết định rõ ý nghĩa của trường hợp `count == 0` và cách tránh chia cho 0. Thảo luận trường hợp `summingLong` tràn.

### Bài 7 — Tạo custom Collector cho số nguyên

Viết `Collector<Integer, ?, RangeSummary>`, trong đó `RangeSummary` có `count`, `min`, `max`. Thiết kế accumulator cho nguồn **rỗng**; không chọn giá trị min/max bịa đặt có thể nhầm với dữ liệu hợp lệ. Có thể dùng `OptionalInt` trong kết quả hoặc một biến thể riêng `Empty/NonEmpty`.

### Bài 8 — Luật kết hợp

Cho ba nhóm dữ liệu có kích thước khác nhau. Giải thích vì sao combiner “trung bình của hai trung bình” sai. Thiết kế accumulator `(sum,count)` và kiểm tra kết quả khi gộp theo `(A+B)+C` và `A+(B+C)`.

### Bài 9 — Kiểm tra parallel và characteristics

Dùng custom `WordSummaryCollectors` của bài. So kết quả từ `stream()` và `parallelStream()` trên cùng một danh sách. Giải thích vì sao **không nên đánh dấu `CONCURRENT`** cho `Acc` đang dùng `long` mutable không đồng bộ, dù collector vẫn có thể hoạt động đúng trong parallel pipeline nhờ combiner.

### Bài 10 — Hoàn tất kết quả bất biến

Tạo một collector sử dụng `collectingAndThen(toList(), List::copyOf)`. Kiểm tra việc sửa danh sách kết quả bị từ chối. Sau đó thử đưa `null` vào nguồn và dự đoán khác biệt nếu chỉ dùng `Collectors.toList()`.

### Bài 11 — Reduce hay collect?

Giải thích vì sao `reduce` là lựa chọn tự nhiên cho phép cộng bất biến, còn `collect` phù hợp để dựng một danh sách mutable cục bộ. Viết một phiên bản `reduce` sai có mutation của identity rồi sửa lại bằng `toCollection(ArrayList::new)`. Nêu điều kiện về tính kết hợp cho `parallelStream()`.

### Bài 12 — Thiết kế báo cáo sản xuất

Một hệ thống có danh sách giao dịch gồm `orderId`, `category`, `amountCents` và `status`. Thiết kế báo cáo **theo category**, đếm số giao dịch thành công và tính tổng tiền của những giao dịch thành công. Hãy phân biệt:

- Xác thực dữ liệu đầu vào.
- Bộ lọc trước hoặc downstream `filtering`.
- `groupingBy` và `teeing` hoặc một custom collector.
- Kiểu record kết quả có tên.
- Quy tắc khi không có giao dịch thành công.
- Tràn số, thứ tự nhóm và tính nhất quán khi nguồn được cập nhật đồng thời.

Không cần thiết dùng mọi collector trong một pipeline; chọn **cấu trúc đơn giản nhất vẫn thể hiện đúng hợp đồng**.

## 30. Checklist thiết kế Collector

Khi cần tổng hợp một Stream thành giá trị, hãy lần lượt tự hỏi:

1. **Kết quả cuối là gì?** Danh sách, tập hợp, Map, thống kê hay record nghiệp vụ?
2. **Dùng collector chuẩn được không?** Ưu tiên `toMap`, `groupingBy`, `partitioningBy`, `mapping`, `teeing` trước khi tự viết.
3. **Kiểu phần tử nguồn `T` là gì?** Các callback đọc/trả kiểu nào?
4. **Accumulator `A` cần giữ thông tin nào?** Có đủ để combiner gộp đúng không?
5. **Supplier có tạo state mới mỗi lần không?** Có vô tình chia sẻ biến toàn cục?
6. **Accumulator có chỉ sửa state của mình không?** Có đụng nguồn hoặc state ngoài không?
7. **Combiner có identity và associativity không?** Chia nguồn theo nhiều cách có cho kết quả tương đương?
8. **Finisher có hợp đồng rõ không?** Có trả record, snapshot bất biến hoặc tính đại lượng dẫn xuất?
9. **Characteristics có được khai báo chính xác không?** Đặc biệt `IDENTITY_FINISH` và `CONCURRENT`.
10. **Kết quả có phụ thuộc encounter order không?** Nếu có, không được tùy tiện bỏ thứ tự.
11. **Khóa có thể trùng hoặc null không?** Phải xác định merge và xử lý dữ liệu thiếu.
12. **Có ràng buộc miền số không?** Overflow, sai số, trung bình rỗng và miền hợp lệ.
13. **Có thật sự cần parallel không?** Đánh giá kích thước, số nhóm, chi phí gộp và contention.
14. **Đã kiểm thử nhiều trường hợp chưa?** Rỗng, một phần tử, khóa trùng, null, nhiều nhóm và sequential/parallel.
15. **Tác dụng phụ nằm ở đâu?** Ghi database, mạng, log bắt buộc và retry phải được điều phối ngoài phép tính tổng hợp khi thích hợp.

## Ghi nhớ

**`Collector<T,A,R>` là mô tả một phép tổng hợp có cấu trúc**, không chỉ là “đưa mọi phần tử vào một danh sách”. `supplier` tạo trạng thái tích lũy, `accumulator` đưa phần tử vào trạng thái đó, `combiner` gộp các kết quả cục bộ, còn `finisher` chuyển bộ tích lũy thành kết quả cuối. Vì vậy, **`A` có thể khác `R`**: quá trình thu thập có thể dùng buffer mutable nhưng API trả một record hoặc collection bất biến.

Những collector có sẵn như `toList`, `toMap`, `groupingBy`, `partitioningBy`, `mapping`, `collectingAndThen` và `teeing` thể hiện sự **hợp thành**: từ từng phần tử, ta mô tả được kết quả có nhiều tầng mà không phải tự viết tất cả vòng lặp. Khi tự viết Collector, các luật **identity/associativity**, cách xử lý thứ tự và đặc tính song song quan trọng hơn việc code có ngắn hay không.

Trong **Functional Programming**, việc cho phép mutation **cục bộ và được kiểm soát** bên trong Collector không có nghĩa các callback được tùy ý sửa trạng thái dùng chung hoặc gọi hiệu ứng bắt buộc. Hãy tách phép tổng hợp dữ liệu khỏi I/O, làm rõ trường hợp rỗng, trùng khóa và tràn số, kiểm tra kết quả trên nhiều cách chia dữ liệu, rồi chỉ tối ưu song song khi có căn cứ. Một Collector tốt giúp **quyết định “tích lũy như thế nào” trở thành hợp đồng rõ ràng**, để chương trình dễ suy luận, kiểm thử và bảo trì.
