# Vai trò của collect trong gom kết quả

## 1. Collect đứng ở đâu trong một pipeline xử lý dữ liệu?

Trong module **DATA_PROCESSING**, một pipeline có thể đọc bản ghi từ Java Collections, tệp, truy vấn hoặc nguồn sự kiện, rồi chuẩn hóa, lọc, biến đổi, khử trùng, sắp xếp, join, gom nhóm và tổng hợp. Với Java 17 Stream API, nhiều thao tác trước đó là **intermediate operations** (như `filter`, `map`, `flatMap`, `sorted`), còn `collect` là một **terminal operation**: nó kích hoạt việc tiêu thụ Stream và gom những phần tử đi qua pipeline thành một kết quả phù hợp.

~~~text
Source: List<Payment>
      |
      v
filter(valid)           intermediate, lazy
      |
      v
map(normalize)          intermediate, lazy
      |
      v
filter(accepted)        intermediate, lazy
      |
      v
collect(collector)      terminal: tiêu thụ nguồn và tích lũy
      |
      +--> List<Payment>
      +--> Set<EventId>
      +--> Map<CustomerId, List<Payment>>
      +--> Map<GroupKey, Summary>
      +--> String hoặc một đối tượng tổng hợp khác
~~~

**Ý chính:** `collect` không có nghĩa duy nhất là “đổi Stream thành List”. Nó là **cơ chế gom dữ liệu theo một hợp đồng thu thập**: tạo vùng tích lũy, đưa các phần tử vào vùng đó, kết hợp những phần tích lũy khi cần và có thể hoàn thiện kết quả trước khi trả về.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích `collect` là terminal operation và ảnh hưởng đến cách Stream được thực thi.
2. Phân biệt phép **gom vào cấu trúc dữ liệu** và phép **tổng hợp theo nghiệp vụ**.
3. Phân biệt `collect`, `reduce`, `forEach`, `toList`, `count` và `toArray`.
4. Hiểu hai overload của `Stream.collect` và bốn thành phần `supplier`, `accumulator`, `combiner`, `finisher` trong `Collector`.
5. Chọn `Collectors.toList`, `toSet`, `toCollection`, `toMap`, `groupingBy`, `partitioningBy`, `mapping`, `filtering` và các downstream collectors.
6. Đặt đúng chính sách đối với duplicate keys, null values, ordering, mutability và BigDecimal.
7. Viết Java 17 để tính sum/count theo khóa, dedup có phát hiện conflict và đối soát kết quả.
8. Giải thích đặc tính `CONCURRENT`, `UNORDERED`, `IDENTITY_FINISH` và rủi ro custom Collector trên parallel streams.
9. Đánh giá giới hạn heap, cardinality, spill/state, checkpoint, replay trong batch/streaming/phân tán.
10. Thiết kế kiểm thử để phát hiện double count, lost records, non-associative merge hoặc collector làm phát sinh side effects.

### 1.2. Ví dụ kinh điển: từ các số sang danh sách và tổng

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> numbers = List.of(1, 2, 3, 4);

List<Integer> evens = numbers.stream()
    .filter(n -> n % 2 == 0)
    .collect(Collectors.toList());

int total = numbers.stream()
    .collect(Collectors.summingInt(Integer::intValue));

System.out.println(evens); // [2, 4]
System.out.println(total); // 10
~~~

Cùng nguồn có thể thu được **List** hoặc một **số tổng hợp** tùy collector. `collect` trả kết quả và kết thúc Stream; sau terminal operation, không được dùng lại chính Stream đó để collect lần nữa.

### 1.3. Câu hỏi đúng trước khi chọn Collector

- Cần giữ **mọi occurrence** hay chỉ các phần tử **duy nhất**?
- Cần **tra cứu theo khóa** hay giữ **nhiều bản ghi cùng khóa**?
- Cần trả về **rows đầy đủ** hay chỉ **count/sum/average/min/max**?
- Kết quả phải có **thứ tự xác định** hay không?
- Với duplicate keys, phải **throw**, lấy bản cũ/mới hay gộp theo quy tắc?
- Có thể chạy parallel không, và phép merge có **kết hợp** và **không phụ thuộc thứ tự** không?
- Input có giới hạn không? Kết quả có thể lớn tới mức nào trong heap?
- Nếu worker crash/replay, việc collect lại hoặc publish lại kết quả có dẫn tới side effects trùng không?

## 2. Vì sao collect là terminal operation?

Một Stream pipeline thường có hai pha về mặt khái niệm: **xây mô tả** và **tiêu thụ**.

~~~java
import java.util.List;
import java.util.stream.Stream;

Stream<String> pipeline = List.of("  A ", "B", "  ").stream()
    .map(String::trim)
    .filter(s -> !s.isEmpty());

// Tới đây chưa nhất thiết có phần tử nào đã đi qua map/filter.

List<String> result = pipeline.toList();
// Terminal operation kích hoạt việc duyệt nguồn.

System.out.println(result); // [A, B]
~~~

Trong ví dụ trên, `toList()` cũng là terminal operation. Nếu thay bằng `collect(Collectors.toList())` thì vẫn kích hoạt pipeline, nhưng hợp đồng kết quả và mutability không hoàn toàn giống nhau.

### 2.1. Một Stream không là Collection

`Collection` chứa hoặc đại diện một tập phần tử có thể duyệt lại theo contract; `Stream` mô tả một chuỗi phép tính trên nguồn, **thường chỉ được tiêu thụ một lần**. Khi gọi terminal operation, Stream coi như đã consumed, dù nguồn `List` ban đầu còn nguyên.

~~~java
var stream = List.of(1, 2, 3).stream();
long count = stream.count(); // 3
// Không được gọi stream.collect(...) tiếp trên cùng Stream.
~~~

Để tính hai kết quả độc lập, mở **hai Streams mới từ nguồn có thể duyệt lại**, hoặc dùng collector phức hợp (như `teeing`) để gom nhiều thước đo trong một pass.

### 2.2. Collect không tự sửa nguồn

~~~java
var source = new java.util.ArrayList<>(
    List.of("A", "B", "A"));

var unique = source.stream().collect(
    Collectors.toSet());

System.out.println(source.size()); // 3
System.out.println(unique.size()); // 2
~~~

`collect` không tự xóa duplicate khỏi `source`. Nó tạo một kết quả mới, trừ khi collector custom có side effects hoặc trả lại/ghi vào một container được chia sẻ (điều thường cần tránh).

### 2.3. Một số collectors giữ dữ liệu, một số chỉ giữ state

`toList` và `groupingBy(key)` thường giữ **từng phần tử** hoặc references. `counting`, `summingLong` và custom summary collectors có thể chỉ giữ **trạng thái tóm tắt**.

Đây là khác biệt quan trọng trong data processing: gom toàn bộ rows vào RAM có thể đúng trên 50 records và thất bại trên 50 triệu records. `collect` không tự bảo đảm kết quả bounded.

## 3. Ba khái niệm không nên nhập làm một: Stream, collect, Collector

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| `Stream<T>` | Biểu diễn chuỗi phần tử và pipeline thao tác | `payments.stream().filter(...)` |
| `Stream.collect(...)` | Terminal operation tiêu thụ Stream để gom kết quả | `collect(Collectors.toMap(...))` |
| `Collector<T,A,R>` | Hợp đồng cách tạo/tích lũy/kết hợp/hoàn thiện kết quả | `Collector.of(...)` |
| `Collectors` | Lớp utility có nhiều collector sẵn | `groupingBy`, `toList`, `joining` |
| Accumulation state `A` | Container trung gian dùng trong quá trình gom | `ArrayList<T>`, counter, map, summary |
| Result `R` | Kết quả caller nhận | `List<T>`, `Map<K,V>`, `Summary` |

Một Collector có generic type:

~~~java
Collector<T, A, R>
~~~

Trong đó:

- `T`: kiểu phần tử đầu vào.
- `A`: kiểu container trung gian, thường là **mutable** và implementation detail.
- `R`: kiểu kết quả cuối, có thể khác `A` sau bước finisher.

Ví dụ collector từ `Payment` vào `Map<GroupKey, MutableStats>` nhưng cuối cùng trả `Map<GroupKey, ImmutableSummary>` sẽ có `A` và `R` khác nhau, giúp caller không giữ quyền sửa state tích lũy nội bộ.

### 3.1. Collect không tương đương “callback cuối pipeline”

Một collector có thể được engine gọi `accumulator` và `combiner` nhiều lần theo chiến lược chia dữ liệu, đặc biệt với parallel streams. Do đó không được dựa vào thứ tự số lần callback hoặc coi accumulator như nơi hợp lệ để gửi email/charge/payment API.

### 3.2. Collector không phải một database hoặc transaction

Một `HashMap` được Collector tạo trong RAM không tự bền vững sau crash, không có checkpoint nguồn và không commit sink. Dù `collect` hoàn thành trong JVM, external effects và độ bền của output vẫn là **giao thức khác**.

## 4. Hai overload của Stream.collect trong Java 17

### 4.1. Overload nhận Collector

~~~java
<R, A> R collect(
    java.util.stream.Collector<? super T, A, R> collector)
~~~

Đây là **chữ ký giải thích kiểu**, không phải method riêng cần khai báo. Call phổ biến:

~~~java
var byCustomer = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId));
~~~

`payments` và `Payment` là model giả định. Dùng các collector sẵn thường đơn giản và ít rủi ro hơn tự cài đặt.

### 4.2. Overload ba tham số

~~~java
<R> R collect(
    java.util.function.Supplier<R> supplier,
    java.util.function.BiConsumer<R, ? super T> accumulator,
    java.util.function.BiConsumer<R, R> combiner)
~~~

Ví dụ tạo `ArrayList`:

~~~java
import java.util.ArrayList;
import java.util.List;

List<Integer> values = List.of(1, 2, 3).stream()
    .collect(
        ArrayList::new,
        List::add,
        List::addAll);

System.out.println(values); // [1, 2, 3]
~~~

Overload này trả chính container `R`, không có bước finisher riêng. Nếu cần chuyển mutable accumulator sang immutable result, dùng `Collector.of(supplier,accumulator,combiner,finisher)` hoặc `collectingAndThen`.

### 4.3. Combiner cần có nghĩa khi Stream được tách

Ở sequential stream, engine thường có thể tích lũy trong một container. Nhưng code không nên dựa vào việc combiner **chắc chắn không được gọi** trong mọi hoàn cảnh. Với parallel execution, các kết quả cục bộ phải được gộp đúng:

~~~text
source: [1, 2, 3, 4]

partial A: [1, 2]
partial B: [3, 4]

combiner: A.addAll(B) -> [1, 2, 3, 4]
~~~

Nếu combiner chỉ `return left` hoặc chỉ lấy summary của partition cuối, parallel collect sẽ **mất dữ liệu** dù sequential test có vẻ đúng.

## 5. Bốn bộ phận của một Collector

Một `Collector<T,A,R>` mô tả:

| Thành phần | Kiểu ý niệm | Nhiệm vụ | Hậu quả khi sai |
| --- | --- | --- | --- |
| **Supplier** | `() -> A` | Tạo container *mới*, độc lập | Shared state làm lẫn dữ liệu/race |
| **Accumulator** | `(A,T) -> void` | Thêm một phần tử vào state | Bỏ row, double count hoặc side effect |
| **Combiner** | `(A,A) -> A` | Gộp hai partial containers | Sai khi parallel hoặc khi chia nguồn |
| **Finisher** | `A -> R` | Tạo kết quả sau tích lũy | Trả mutable internals, chia sai, mất metadata |

Ngoài ra có `characteristics()` để mô tả một số thuộc tính hỗ trợ tối ưu khi engine sử dụng collector.

### 5.1. Mô hình trực quan

~~~mermaid
flowchart TD
  A["Source Stream<T>"] --> B["Split / traversal"]
  B --> C["supplier -> A1"]
  B --> D["supplier -> A2"]
  C --> E["accumulator(A1, item)"]
  D --> F["accumulator(A2, item)"]
  E --> G["combiner(A1,A2)"]
  F --> G
  G --> H["finisher(A)"]
  H --> I["Result R"]
~~~

Sơ đồ minh họa khi có partials; không phải thứ tự thực thi cố định của mọi engine/collector. Sequential Stream có thể không cần tách; concurrent collector có thể có chiến lược tích lũy khác.

### 5.2. Supplier không được trả một singleton mutable chung

~~~java
// SAI nếu mọi lời gọi đều dùng chung List:
List<Integer> shared = new java.util.ArrayList<>();
var wrong = java.util.stream.Collector.of(
    () -> shared,
    List<Integer>::add,
    (a, b) -> { a.addAll(b); return a; });
~~~

Đoạn mã có ý nghĩa cảnh báo, không nên sử dụng. Supplier phải tạo container độc lập cho mỗi lần cần. Dùng `ArrayList::new` thay vì `() -> shared`. Với parallel collect, shared mutable singleton gây race và đôi khi chính nó được merge với nó, tạo dữ liệu trùng hoặc vòng lặp nguy hiểm.

### 5.3. Accumulator xử lý một phần tử đúng một lần *trong traversal*

Một `accumulator` có thể thêm một phần tử, cập nhật sum/count hoặc xây map theo key. Nó không quyết định business dedup toàn hệ khi source đã phát event nhiều lần; `accumulator` sẽ thấy **mọi occurrence** do stream cung cấp trừ khi pipeline lọc trước hoặc collector có dedup policy rõ.

### 5.4. Combiner phải giữ tất cả dữ liệu có nghĩa

Với `sum`, combiner cộng hai tổng. Với `Map<Key,Summary>`, combiner phải gộp summary theo key; nó không được chỉ `putAll` nếu keys ở hai partials trùng, bởi `putAll` ghi đè summary một bên.

### 5.5. Finisher có thể bất biến hóa kết quả

Một collector có thể tích lũy trong mutable list, sau đó gọi `List.copyOf` để trả unmodifiable list. Finisher cũng có thể chuyển `(sum,count)` thành một `Average` hoặc đối tượng audit có metadata. Lưu ý `List.copyOf` là snapshot của references, không tự deep-copy mutable elements.

## 6. Những hợp đồng toán học cần để collect đúng

Collector cần thỏa mãn các yêu cầu về **identity** và **associativity** theo hợp đồng Java, để sequential/parallel traversal không làm đổi kết quả có ý nghĩa.

### 6.1. Identity

Khi có empty accumulator và kết hợp nó với accumulator có dữ liệu, kết quả phải tương đương accumulator dữ liệu:

\[
combine(a, empty) \equiv a.
\]

Dấu `\equiv` ở đây diễn đạt sự tương đương có thể quan sát sau khi hoàn thiện, không bắt buộc cùng object identity.

### 6.2. Associativity

Chia cùng một input thành các phần rồi gộp theo những cây khác nhau phải cho kết quả tương đương:

\[
combine(combine(a,b),c)
\equiv combine(a,combine(b,c)).
\]

Tổng số nguyên `long` (nếu không overflow) có tính kết hợp theo toán học. Phép trừ hoặc phép chia không có tính kết hợp nói chung, vì vậy không nên dùng làm phép merge các partials nếu mong parallel kết quả như sequential.

### 6.3. Khi thứ tự quan trọng

Nếu collector không mang `UNORDERED` và nguồn có encounter order, kết quả cần phù hợp hợp đồng ordering của Collector. Với một danh sách tích lũy bằng add/addAll đúng cách, thứ tự phần tử phải được giữ theo encounter order trong kết quả của ordered collection theo Stream semantics.

Nếu collector đánh dấu `UNORDERED` sai nhưng business lại cần “bản ghi đầu tiên”, kết quả có thể phụ thuộc scheduling. Một số phép như set membership hoặc sum/count theo key là độc lập thứ tự; “first seen” và “latest by arrival” thì không.

### 6.4. Floating point không có tính kết hợp tuyệt đối

~~~text
(1e16 + -1e16) + 1.0 = 1.0
1e16 + (-1e16 + 1.0) = 0.0 (trong double điển hình)
~~~

Đối với số thực dấu phẩy động, các cây merge khác nhau có thể cho sai khác do làm tròn. Trong xử lý tài chính, nên dùng `BigDecimal` với quy tắc scale/rounding rõ hoặc dùng số nguyên đơn vị nhỏ nhất khi miền giá trị cho phép. Đừng nhầm kết quả parallel không trùng bit với lỗi concurrency duy nhất; đôi khi đó là đặc tính arithmetic.

## 7. So sánh collect với reduce, forEach, toList và count

| Phép | Kết quả | Khi dùng | Điểm khác collect |
| --- | --- | --- | --- |
| `collect(Collector)` | R theo Collector | Gom List/Map, grouping, summary | Mutable reduction/finisher tùy Collector |
| `collect(supplier,accumulator,combiner)` | Container R | Gom bằng mutable container | Không có finisher riêng |
| `reduce(identity,accumulator)` | Một giá trị T | Gộp bất biến/associative | Không nên mutate shared state |
| `reduce(identity,accumulator,combiner)` | U | Kết hợp/map cùng phép reduction | Hợp đồng kết hợp nghiêm ngặt |
| `forEach(consumer)` | void | Tạo tác dụng phụ được quản lý, logging | Không tự tạo output tổng hợp hoặc transaction |
| `toList()` | List unmodifiable | Thu đủ phần tử thành List | Không cần gọi Collectors, Java 16+ |
| `count()` | long | Đếm occurrences | Specialized terminal operation |
| `toArray()` | Array | Cần array | Materialize và không có collector policy |
| `findFirst()` | Optional | Chỉ cần phần tử đầu tiên hợp lệ | Short-circuit, không gom toàn bộ |

### 7.1. Vì sao không nên mutate accumulator trong reduce?

~~~java
// ĐỪNG sử dụng mutable List trong reduce theo kiểu này.
List<Integer> wrong = values.parallelStream()
    .reduce(
        new java.util.ArrayList<Integer>(),
        (list, n) -> { list.add(n); return list; },
        (left, right) -> {
            left.addAll(right);
            return left;
        });
~~~

Đây là **anti-pattern**, nhất là với parallel streams: identity object mutable bị chia sẻ, side effects phá quy tắc reduction và có thể gây race/double count. Để gom `List`, dùng `collect(ArrayList::new, List::add, List::addAll)` hoặc `Collectors.toList()`.

### 7.2. Khi nào reduce phù hợp?

~~~java
int sum = List.of(1, 2, 3, 4).stream()
    .reduce(0, Integer::sum);
// 10
~~~

Với tiền, có thể dùng `map(Payment::amount).reduce(BigDecimal.ZERO,BigDecimal::add)` nếu chỉ cần một tổng. Với nhiều trường, grouping hoặc mutable state, Collector thường rõ hơn.

### 7.3. forEach không thay thế collect cho kết quả ổn định

~~~java
// SAI thiết kế khi dùng parallel stream:
var output = new java.util.ArrayList<Integer>();
values.parallelStream().forEach(output::add);
~~~

`ArrayList` không thread-safe; ngay cả với synchronized list, thứ tự callbacks có thể không phải encounter order. Dùng `collect` với đúng collector; không gửi email/charge từ `forEach` mà suy rằng Stream cung cấp exactly-once effects.

### 7.4. Collectors.toList khác Stream.toList

- `Stream.toList()` (Java 16+) trả **unmodifiable List**; không bảo đảm kiểu concrete.
- `Collectors.toList()` **không cam kết** cụ thể kiểu/mutability/serializability/thread safety của List trả về. Trong implementation phổ biến có thể là mutable, nhưng không nên dựa vào đó như contract.
- Muốn loại list được chỉ định, dùng `Collectors.toCollection(ArrayList::new)`.
- Muốn unmodifiable list, dùng `Collectors.toUnmodifiableList()` hoặc `Stream.toList()`; chú ý chính sách null khác nhau giữa hai API.

Ví dụ:

~~~java
List<String> mutable = List.of("a", "bb").stream()
    .collect(java.util.stream.Collectors.toCollection(
        java.util.ArrayList::new));
mutable.add("ccc");

List<String> immutable = List.of("a", "bb").stream()
    .toList();
// immutable.add("ccc") -> UnsupportedOperationException.
~~~

`Collectors.toUnmodifiableList()` không chấp nhận null elements, còn `Stream.toList()` có thể chứa null elements theo hợp đồng; đừng coi hai cách hoàn toàn thay thế nhau trong pipeline có null.

## 8. Gom thành List, Set, Collection cụ thể và chuỗi

### 8.1. toList: giữ mọi occurrence

~~~java
var input = java.util.List.of("e1", "e2", "e2", "e3");

var all = input.stream().collect(
    java.util.stream.Collectors.toList());

System.out.println(all); // [e1, e2, e2, e3]
~~~

Dùng List khi cần giữ toàn bộ các occurrence, giữ một thứ tự encounter của stream có thứ tự hoặc muốn xử lý thêm các bản ghi bằng index. `toList` không khử trùng. Nếu muốn List mutable có chủ đích, dùng `toCollection(ArrayList::new)`.

### 8.2. toSet: uniqueness không đi kèm thứ tự kết quả

~~~java
var unique = java.util.List.of("e2", "e1", "e2")
    .stream()
    .collect(java.util.stream.Collectors.toSet());

System.out.println(unique.size()); // 2
~~~

`Collectors.toSet()` không cam kết implementation cụ thể, thứ tự duyệt, mutability hoặc thread safety của Set kết quả. Khi cần thứ tự ID gặp đầu tiên trên một nguồn có encounter order:

~~~java
java.util.LinkedHashSet<String> firstSeen =
    java.util.List.of("B", "A", "B", "C").stream()
        .collect(java.util.stream.Collectors.toCollection(
            java.util.LinkedHashSet::new));

System.out.println(firstSeen); // [B, A, C]
~~~

Nếu cần Set được sắp theo comparator:

~~~java
java.util.TreeSet<String> sorted =
    java.util.List.of("B", "A", "B").stream()
        .collect(java.util.stream.Collectors.toCollection(
            java.util.TreeSet::new));
~~~

Cần thận trọng: trong `TreeSet`, comparator trả 0 làm hai phần tử được xem là cùng phần tử. Nếu comparator chỉ so event time, hai events khác ID cùng timestamp có thể bị mất.

### 8.3. toUnmodifiableList và toUnmodifiableSet

~~~java
var immutableIds = java.util.List.of("e1", "e2").stream()
    .collect(java.util.stream.Collectors.toUnmodifiableList());
~~~

Không thể gọi `immutableIds.add(...)`. Với `Collectors.toUnmodifiableList`, null input bị từ chối; `toUnmodifiableSet` cũng không chấp nhận null. Set unmodifiable không biến objects lồng bên trong thành deep immutable.

### 8.4. joining: đầu ra String không phải List

~~~java
var result = java.util.List.of("A", "B", "C")
    .stream()
    .collect(java.util.stream.Collectors.joining(", ", "[", "]"));

System.out.println(result); // [A, B, C]
~~~

`joining` tiêu thụ `CharSequence`; nếu nguồn là object domain, dùng `map` để định dạng trước. Với millions of rows, một chuỗi report khổng lồ có thể tốn nhiều heap và không thích hợp làm output cho pipeline lớn; dùng streaming writer với quy trình commit/staging.

### 8.5. toCollection cho nhu cầu đặc biệt

Ví dụ gom thành deque để xử lý FIFO trong **một JVM**:

~~~java
java.util.ArrayDeque<String> queue =
    java.util.List.of("e1", "e2").stream()
        .collect(java.util.stream.Collectors.toCollection(
            java.util.ArrayDeque::new));
~~~

Một `ArrayDeque` không tự thread-safe hoặc bounded. Không dùng queue nội bộ như thay thế durable source checkpoint.

## 9. toMap: ánh xạ khóa và quy tắc khi trùng

`Collectors.toMap` rất hữu ích cho dựng index, latest-by-key và tổng hợp riêng theo khóa, nhưng **duplicate key là quyết định nghiệp vụ** chứ không chỉ lỗi cú pháp.

### 9.1. Map với unique keys

~~~java
record Dimension(String code, String name) {}

var dimensions = java.util.List.of(
    new Dimension("USD", "US Dollar"),
    new Dimension("EUR", "Euro"));

java.util.Map<String, String> byCode =
    dimensions.stream().collect(
        java.util.stream.Collectors.toMap(
            Dimension::code,
            Dimension::name));
~~~

Nếu nguồn có hai Dimension với cùng code, overload hai arguments thường **ném `IllegalStateException`** thay vì tự lấy bản ghi đầu/cuối.

### 9.2. Merge function phải nêu rõ business policy

~~~java
record Update(String orderId, long revision, String status) {}

var updates = java.util.List.of(
    new Update("O1", 2L, "PAID"),
    new Update("O1", 1L, "CREATED"),
    new Update("O2", 1L, "OPEN"),
    new Update("O1", 3L, "SHIPPED"));

var latest = updates.stream().collect(
    java.util.stream.Collectors.toMap(
        Update::orderId,
        java.util.function.Function.identity(),
        (left, right) -> left.revision() >= right.revision()
            ? left : right));

System.out.println(latest.get("O1").status()); // SHIPPED
~~~

Đây là ví dụ minh họa revision. Nếu **cùng revision nhưng payload khác**, merge trên thiếu conflict guard; production cần quyết định quarantine/reject hoặc dùng source sequence có thẩm quyền. Nếu cần kết quả độc lập encounter order, tie-breaking phải rõ và có tính kết hợp.

### 9.3. Không dùng “giữ cuối” với stream unordered hoặc parallel để định nghĩa newest

~~~java
// Không chứng minh 'mới nhất' về nghiệp vụ:
(left, right) -> right
~~~

Kết quả này nói “giữ vế right theo cây merge”, không nhất thiết là revision mới nhất hoặc record có event time lớn nhất. Nếu kết quả quan trọng, chọn theo `revision`, `sourcePosition` hoặc cặp trường có total ordering và conflict policy phù hợp.

### 9.4. Chọn loại Map khi thứ tự quan trọng

Overload `toMap(keyMapper,valueMapper,mergeFunction,mapFactory)` cho phép quy định implementation:

~~~java
var byCodeInOrder = dimensions.stream().collect(
    java.util.stream.Collectors.toMap(
        Dimension::code,
        Dimension::name,
        (a, b) -> a,
        java.util.LinkedHashMap::new));
~~~

`LinkedHashMap` giữ insertion order trong quá trình tích lũy; nếu nguồn là ordered và collector không khai báo unordered, có thể dùng khi cần order dựa trên encounter. Tuy nhiên nếu kết quả tổng thể đến từ nhiều workers độc lập, nó **không suy ra global order**. Nếu cần sorted output, dùng `TreeMap` với Comparator hợp lệ hoặc sort rõ ở cuối.

### 9.5. Null và duplicate khác nhau

Một số `toMap` collectors từ chối null values, và `toUnmodifiableMap` từ chối null key/value; không dựa vào khả năng `HashMap` cho phép null để suy `Collectors.toMap` sẽ chấp nhận null mọi tình huống. Cần validate/normalize null trước khi gom.

Nếu key e1 lặp với **cùng payload**, có thể là retry. Nếu key e1 lặp với **amount/account khác**, cần ghi nhận conflict, không âm thầm bỏ theo `(oldValue,newValue) -> oldValue`.

### 9.6. BigDecimal và merge theo khóa

~~~java
import java.math.BigDecimal;
import java.util.Map;
import java.util.stream.Collectors;

record Sale(String currency, BigDecimal amount) {}

Map<String, BigDecimal> sumByCurrency =
    java.util.List.of(
        new Sale("USD", new BigDecimal("10.00")),
        new Sale("USD", new BigDecimal("5.00")),
        new Sale("EUR", new BigDecimal("3.00"))
    ).stream().collect(
        Collectors.toMap(
            Sale::currency,
            Sale::amount,
            BigDecimal::add));

System.out.println(sumByCurrency); // USD=15.00, EUR=3.00
~~~

Hàm merge `BigDecimal::add` gộp số tiền của **cùng currency**. Không gộp USD và EUR vào một giá trị tiền trừ khi có snapshot tỷ giá và quy tắc nghiệp vụ rõ.

## 10. groupingBy: từ Map<Key,List<T>> tới Map<Key,Summary>

`groupingBy(classifier)` gom mọi phần tử thành các lists theo key:

~~~java
var groups = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId));
~~~

`Payment` và `payments` là kiểu/biến ứng dụng giả định. Kết quả là `Map<CustomerId,List<Payment>>`; nếu một customer có 200.000 payments, list của nhóm đó có 200.000 references. Chọn cách này **chỉ khi thật sự cần raw records**.

### 10.1. Downstream counting thay vì giữ toàn bộ rows

~~~java
var counts = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId,
        java.util.stream.Collectors.counting()));
~~~

Kết quả `Map<String,Long>` có một counter trên mỗi group. Với input N và K groups, số rows không bị giữ trong các `List` bởi downstream collector (không tính riêng source hoặc state khác).

### 10.2. Hai cấp group

~~~java
var byCustomerAndCurrency = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId,
        java.util.stream.Collectors.groupingBy(
            Payment::currency)));
~~~

Kết quả `Map<String,Map<String,List<Payment>>>`. Cấu trúc này hữu ích nếu cần raw rows theo hai chiều, nhưng overhead lớn khi có rất nhiều khách hàng và currency. Nếu chỉ cần sum/count, dùng composite `record GroupKey(String customer,String currency)` cùng một summary map sẽ gọn và dễ phiên bản hóa hơn.

### 10.3. Grouping bằng composite key

~~~java
record GroupKey(String customerId, String currency) {}

var byGroup = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        p -> new GroupKey(p.customerId(), p.currency()),
        java.util.stream.Collectors.counting()));
~~~

Dùng immutable record có `equals`/`hashCode` đúng theo components. Không nối chuỗi kiểu `customerId + currency` vì hai cặp khác nhau có thể trùng sau khi nối; không biến null customer IDs thành một group khổng lồ nếu business policy yêu cầu quarantine.

### 10.4. groupingBy và iteration order

`Collectors.groupingBy` không cam kết loại Map hay iteration order, trừ khi cung cấp `mapFactory` thích hợp. `groupingBy(classifier, TreeMap::new, downstream)` có thể tạo sorted keys khi keys so sánh được; chi phí cũng khác `HashMap`.

Không suy rằng groupingBy giữ thứ tự toàn cục của records qua nhiều Kafka partitions hoặc worker nodes.

### 10.5. groupingBy không tự khử duplicate từ nguồn

Nếu `payment e2` xuất hiện hai lần do retry, `groupingBy(..., counting())` **đếm hai occurrences**. Khi business cần unique events, phải dedup bằng đúng event identity và conflict policy trước bước group, hoặc có downstream collector tính distinct với phạm vi memory/retention rõ.

## 11. partitioningBy: hai nhánh boolean, không phải distributed partitioning

`Collectors.partitioningBy(predicate)` chia các phần tử thành hai nhóm **true/false**:

~~~java
var flags = java.util.List.of(2, 5, 8, 11).stream()
    .collect(java.util.stream.Collectors.partitioningBy(
        n -> n % 2 == 0));

System.out.println(flags.get(true));  // [2, 8]
System.out.println(flags.get(false)); // [5, 11]
~~~

Kết quả là một `Map<Boolean,List<T>>` có hai keys boolean; `partitioningBy` có overload nhận downstream Collector:

~~~java
var counts = java.util.List.of(2, 5, 8, 11).stream()
    .collect(java.util.stream.Collectors.partitioningBy(
        n -> n % 2 == 0,
        java.util.stream.Collectors.counting()));

System.out.println(counts.get(true));  // 2
System.out.println(counts.get(false)); // 2
~~~

### 11.1. Khi nào nên dùng?

- Tách valid/invalid với **một predicate** đã được định nghĩa.
- Tách cần kiểm tra/đã chấp nhận.
- Đếm số bản ghi thành công/thất bại sau validation.
- Tách positive/negative cases cho báo cáo QA.

Nếu cần ba hay nhiều nhánh `VALID/REJECTED/REVIEW`, nên dùng `groupingBy` với một enum classifier, thay vì lồng nhiều partition boolean khó giải thích.

### 11.2. Không nhầm với partitioning của hệ phân tán

`partitioningBy` trong Stream API không chọn hash partition, Kafka partition hay worker placement. Nó chỉ tạo map có keys true/false trong JVM. Trong hệ phân tán, chọn partition theo key/range/round-robin và quản lý shuffle/state/checkpoint là bài toán riêng.

### 11.3. Nếu dữ liệu lỗi vẫn phải được lưu, không xóa tự động

`partitioningBy(valid)` giúp phân loại nhưng không tự định nghĩa error handling. Nếu collector tạo `Map<Boolean,List<Record>>` rồi chỉ sử dụng `true`, có thể vô ý bỏ mất thông tin cần quarantine/audit; quyết định retention, redaction và side output theo business policy.

## 12. Mapping, filtering, flatMapping và collectingAndThen

Các downstream collectors giúp biểu diễn phép tổng hợp phức tạp trong **một lệnh collect**.

### 12.1. mapping: biến đổi bên trong mỗi nhóm

~~~java
var customersByCurrency = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::currency,
        java.util.stream.Collectors.mapping(
            Payment::customerId,
            java.util.stream.Collectors.toSet())));
~~~

Kết quả `Map<String,Set<String>>`. Nó khác `Map<String,List<Payment>>` vì chỉ giữ danh tính khách hàng distinct theo currency, không giữ toàn bộ row.

### 12.2. filtering downstream khác filter upstream

~~~java
var paidByCustomer = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId,
        java.util.stream.Collectors.filtering(
            p -> p.status().equals("PAID"),
            java.util.stream.Collectors.counting())));
~~~

`Payment.status()` được giả định có trong model của ví dụ này. Downstream `filtering` có ý nghĩa: **mỗi group đã xuất hiện từ input vẫn có entry**, kể cả group không có item vượt predicate và có count=0. Ngược lại, gọi `stream.filter(paid)` trước `groupingBy` có thể làm các groups không có item paid **biến mất hẳn**. Tùy report yêu cầu hiển thị 0 hay chỉ có nhóm phát sinh.

### 12.3. flatMapping downstream

~~~java
record Order(String customerId, java.util.List<String> tags) {}

var tagsByCustomer = java.util.List.of(
    new Order("A", java.util.List.of("vip", "online")),
    new Order("A", java.util.List.of("repeat")),
    new Order("B", java.util.List.of("new"))
).stream().collect(
    java.util.stream.Collectors.groupingBy(
        Order::customerId,
        java.util.stream.Collectors.flatMapping(
            o -> o.tags().stream(),
            java.util.stream.Collectors.toSet())));
~~~

Kết quả `A -> {vip,online,repeat}` và `B -> {new}`; Set không cam kết thứ tự. `flatMapping` chỉ nên map streams có vòng đời đúng, đặc biệt nếu tạo substream I/O-backed. Nó không xóa yêu cầu đóng nguồn outer Stream.

### 12.4. collectingAndThen: hoàn thiện cấu trúc bất biến

~~~java
var immutableByCustomer = payments.stream().collect(
    java.util.stream.Collectors.groupingBy(
        Payment::customerId,
        java.util.stream.Collectors.collectingAndThen(
            java.util.stream.Collectors.toList(),
            java.util.List::copyOf)));
~~~

Mỗi `List<Payment>` bên trong Map trở thành unmodifiable list (shallow immutability). Map bên ngoài vẫn có thể mutable; nếu cần immutable outer map, thêm bước finishing phù hợp, chú ý null/duplicate và khả năng snapshot.

### 12.5. collectingAndThen để trả domain result

Một accumulator có `sum` và `count` có thể được finish thành `AverageReport`, thay vì để người dùng trực tiếp nhìn vào mutable stats. Điều này hữu ích khi cần đóng state, kiểm tra count=0 và gắn metadata về sample size.

## 13. counting, summing, averaging, summarizing và teeing

### 13.1. counting và summing

~~~java
long count = payments.stream().collect(
    java.util.stream.Collectors.counting());

long units = orders.stream().collect(
    java.util.stream.Collectors.summingLong(
        Order::units));
~~~

Hai đoạn này giả định `payments`, `orders` và `Order.units()` thuộc ứng dụng. `summingLong` không tự phát hiện overflow theo kiểu nghiệp vụ; số liệu quá lớn cần kiểm tra miền giá trị hoặc dùng accumulator với `Math.addExact`.

### 13.2. averagingDouble không đồng nghĩa phép tính tiền chính xác

~~~java
double average = java.util.List.of(2.0, 3.0, 4.0)
    .stream()
    .collect(java.util.stream.Collectors.averagingDouble(
        Double::doubleValue));
// 3.0
~~~

Độ chính xác dấu phẩy động phụ thuộc thứ tự và cách tích lũy; với tiền tệ nên giữ `BigDecimal sum` và `count`, chia bằng `MathContext` hoặc scale/rounding rõ ràng.

### 13.3. summarizingInt/Long/Double

~~~java
var stats = java.util.List.of(3, 7, 9, 11).stream()
    .collect(java.util.stream.Collectors.summarizingInt(
        Integer::intValue));

System.out.println(stats.getCount()); // 4
System.out.println(stats.getSum());   // 30
System.out.println(stats.getMin());   // 3
System.out.println(stats.getMax());   // 11
~~~

Các `*SummaryStatistics` rất phù hợp cho độ đo số học trong miền dữ liệu cho phép, nhưng không có semantics về currency, grouping theo eventID hoặc dedup business; cần chọn model phù hợp.

### 13.4. teeing: tính hai kết quả trong một lần collect

Java 12+ hỗ trợ `Collectors.teeing(downstream1,downstream2,merger)`:

~~~java
record MinMax(int min, int max) {}

var range = java.util.List.of(3, 7, 9, 11).stream()
    .collect(java.util.stream.Collectors.teeing(
        java.util.stream.Collectors.minBy(
            Integer::compareTo),
        java.util.stream.Collectors.maxBy(
            Integer::compareTo),
        (min, max) -> new MinMax(
            min.orElseThrow(), max.orElseThrow())));

System.out.println(range); // MinMax[min=3, max=11]
~~~

Nếu input rỗng, `orElseThrow` ném exception; đây là **chính sách rõ ràng**. Nếu domain cho phép tập rỗng, hãy trả Optional hoặc một type chứa trạng thái EMPTY.

### 13.5. Không lấy trung bình của trung bình khi gộp partitions

Giả sử partition A có 1 record với amount=100, partition B có 9 records amount=10:

~~~text
Avg(A) = 100
Avg(B) = 10
(Avg(A)+Avg(B))/2 = 55    (SAI)

Combined sum = 100 + 9*10 = 190
Combined count = 1 + 9 = 10
Avg(global) = 190 / 10 = 19  (ĐÚNG)
~~~

Cần gộp `(sum,count)` rồi chia; `Map<Key,AverageOnly>` không đủ để merge đúng khi kích thước partitions khác nhau.

## 14. Java 17 hoàn chỉnh: từ nguồn nhiều occurrence tới kết quả nhóm chính xác

Ví dụ dưới đây dùng sáu occurrences có một lần phát lại trùng của `e2`. Mục tiêu:

1. Giữ nguyên các occurrence để kiểm tra input.
2. Loại replay **cùng nội dung** bằng `Collectors.toMap` có merge policy.
3. **Báo conflict** nếu cùng eventId nhưng payload khác.
4. Nhóm các event duy nhất theo `(customerId,currency)`.
5. Thu `(count,sum)` mà **không tạo `List<Payment>` cho mỗi nhóm**.
6. Đối soát tổng USD/EUR riêng biệt và khẳng định các bất biến.

### 14.1. Dữ liệu đầu vào

| Occurrence | eventId | customerId | currency | amount | Ghi chú |
| --- | --- | --- | --- | ---: | --- |
| 1 | e1 | A | USD | 10.00 | Hợp lệ |
| 2 | e2 | B | USD | 5.00 | Hợp lệ |
| 3 | e3 | A | USD | 7.50 | Hợp lệ |
| 4 | e2 | B | USD | 5.00 | Replay chính xác |
| 5 | e4 | A | EUR | 3.00 | Hợp lệ |
| 6 | e5 | C | USD | 2.50 | Hợp lệ |

Sau dedup: **5 logical events**, **4 nhóm**, tổng USD = **25.00**, EUR = **3.00**.

### 14.2. Mã nguồn độc lập

~~~java
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;
import java.util.stream.Collector;
import java.util.stream.Collectors;

public class CollectorsPipelineExample {

    record Payment(
        String eventId,
        String customerId,
        String currency,
        BigDecimal amount
    ) {}

    record GroupKey(String customerId, String currency) {}

    record Summary(long count, BigDecimal sum) {}

    // A: mutable partial state; R: immutable Summary.
    static final class Stats {
        private long count;
        private BigDecimal sum = BigDecimal.ZERO;

        void add(Payment payment) {
            count = Math.addExact(count, 1L);
            sum = sum.add(payment.amount());
        }

        Stats merge(Stats other) {
            count = Math.addExact(count, other.count);
            sum = sum.add(other.sum);
            return this;
        }

        Summary finish() {
            return new Summary(count, sum);
        }
    }

    static void validate(Payment p) {
        if (p == null
                || p.eventId() == null
                || p.eventId().isBlank()
                || p.customerId() == null
                || p.customerId().isBlank()
                || p.currency() == null
                || !(p.currency().equals("USD")
                     || p.currency().equals("EUR"))
                || p.amount() == null
                || p.amount().signum() < 0
                || p.amount().scale() != 2) {
            throw new IllegalArgumentException(
                "Invalid payment");
        }
    }

    static Collector<Payment, Stats, Summary>
            summaryCollector() {

        return Collector.of(
            Stats::new,        // supplier: một Stats mới.
            Stats::add,        // accumulator.
            Stats::merge,      // combiner.
            Stats::finish      // finisher.
        );
    }

    static Map<String, Payment> uniqueByEventId(
            List<Payment> occurrences) {

        occurrences.forEach(
            CollectorsPipelineExample::validate);

        return occurrences.stream().collect(
            Collectors.toMap(
                Payment::eventId,
                Function.identity(),
                (first, retry) -> {
                    if (!first.equals(retry)) {
                        throw new IllegalStateException(
                            "Conflicting eventId: "
                            + first.eventId());
                    }
                    return first;
                },
                LinkedHashMap::new
            )
        );
    }

    static Map<GroupKey, Summary> groupAndSummarize(
            Map<String, Payment> unique) {

        return unique.values().stream().collect(
            Collectors.groupingBy(
                p -> new GroupKey(
                    p.customerId(), p.currency()),
                LinkedHashMap::new,
                summaryCollector()
            )
        );
    }

    static BigDecimal sumCurrency(
            Map<GroupKey, Summary> groups,
            String currency) {

        return groups.entrySet().stream()
            .filter(e -> e.getKey()
                .currency().equals(currency))
            .map(e -> e.getValue().sum())
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        List<Payment> source = List.of(
            new Payment("e1", "A", "USD",
                new BigDecimal("10.00")),
            new Payment("e2", "B", "USD",
                new BigDecimal("5.00")),
            new Payment("e3", "A", "USD",
                new BigDecimal("7.50")),
            new Payment("e2", "B", "USD",
                new BigDecimal("5.00")),
            new Payment("e4", "A", "EUR",
                new BigDecimal("3.00")),
            new Payment("e5", "C", "USD",
                new BigDecimal("2.50"))
        );

        Map<String, Payment> unique =
            uniqueByEventId(source);

        Map<GroupKey, Summary> summary =
            groupAndSummarize(unique);

        Map<String, Set<String>> customersByCurrency =
            unique.values().stream().collect(
                Collectors.groupingBy(
                    Payment::currency,
                    Collectors.mapping(
                        Payment::customerId,
                        Collectors.toCollection(
                            LinkedHashSet::new))));

        long uniqueCount = unique.size();
        long groupedCount = summary.values().stream()
            .mapToLong(Summary::count)
            .sum();

        BigDecimal usd =
            sumCurrency(summary, "USD");
        BigDecimal eur =
            sumCurrency(summary, "EUR");

        System.out.println(source.size());   // 6
        System.out.println(uniqueCount);     // 5
        System.out.println(summary.size());  // 4
        System.out.println(summary.get(
            new GroupKey("A", "USD")));
        // Summary[count=2, sum=17.50]

        System.out.println(usd); // 25.00
        System.out.println(eur); // 3.00
        System.out.println(customersByCurrency);
        // USD -> [A, B, C], EUR -> [A]
        // Thứ tự in của Map bên ngoài không được cam kết.

        if (uniqueCount != 5
                || groupedCount != uniqueCount
                || summary.size() != 4
                || usd.compareTo(
                    new BigDecimal("25.00")) != 0
                || eur.compareTo(
                    new BigDecimal("3.00")) != 0) {
            throw new AssertionError(
                "Reconciliation failed");
        }
    }
}
~~~

### 14.3. Giải thích sự phối hợp các collector

- `toMap` dựng `Map<eventId,Payment>` từ các occurrences. Merge function so **toàn bộ Payment**, giữ một bản sao chính xác và từ chối payload conflict.
- `LinkedHashMap::new` xác định kiểu Map kết quả phục vụ duyệt theo insertion order của những eventIDs lần đầu xuất hiện trong nguồn có encounter order.
- `groupingBy` gom theo `GroupKey` với đúng hai thành phần customer/currency.
- `summaryCollector` chỉ giữ `Stats(count,sum)` cho mỗi nhóm, không giữ raw rows trong `Map<Key,List<Payment>>`.
- `Stats::merge` cộng hai partial stats khi engine kết hợp kết quả, nên cả sequential/parallel grouping đều có đường gộp theo nhóm.
- `Stats::finish` trả một `record Summary`, ngăn caller sửa ngầm `Stats` đã tích lũy.
- `mapping` + `toCollection(LinkedHashSet::new)` trả tập customer IDs duy nhất cho từng currency.
- `reduce` ở `sumCurrency` chỉ cộng các tổng của cùng currency, sau khi nhóm đã được tạo.

### 14.4. Phạm vi bảo đảm

Đây là mô hình **trong một JVM, trên một danh sách nhỏ và hữu hạn**. Nó không tự bảo đảm dedup bền vững qua restart, unique event IDs giữa nhiều source systems, source checkpoint, exactly-once DB effect, watermark, TTL hoặc xử lý hàng triệu distinct groups. Trong production, nên namespace event key theo `(sourceSystem,eventId)`, validate canonical payload, lưu dedup/idempotency state theo replay horizon và chọn output commit protocol.

### 14.5. Một số kết quả cần đối chiếu

Sau dedup:

| GroupKey | count | sum |
| --- | ---: | ---: |
| A / USD | 2 | 17.50 |
| B / USD | 1 | 5.00 |
| A / EUR | 1 | 3.00 |
| C / USD | 1 | 2.50 |

Tổng counts = `2+1+1+1=5`. Tổng USD = `17.50+5.00+2.50=25.00`. EUR không được cộng vào USD. Cùng event e2 chỉ xuất hiện **một lần** trong dữ liệu logical sau dedup.

### 14.6. Nếu nguồn không còn ordered?

Trong ví dụ `LinkedHashMap` được chọn để có insertion order cục bộ, nhưng khi source là parallel/unordered/distributed, thứ tự xuất hiện lần đầu có thể không còn ngữ nghĩa nghiệp vụ toàn cục. Đối với report cần thứ tự, phải sort theo key/time có tie-breaker rõ tại publication layer.

## 15. Custom Collector: từ bộ tích lũy đến kết quả bất biến

Một custom Collector có ích khi nghiệp vụ cần nhiều thống kê trong **một lần duyệt** nhưng không có collector sẵn diễn đạt gọn hoặc cần kiểm soát overflow/rounding.

### 15.1. Phân biệt accumulation type và result type

Trong ví dụ mục 14:

~~~text
T = Payment
A = Stats {long count; BigDecimal sum;}
R = Summary(count, sum)
~~~

`Stats` là private implementation detail, được tạo bằng `supplier` và mutate trong quá trình `accumulator`. Caller chỉ nhìn thấy `Summary` sau `finisher`. Việc tách loại này tránh để downstream vô ý sửa collector state sau khi collect.

### 15.2. Vì sao Stats::merge trả về this?

~~~java
Stats merge(Stats other) {
    count = Math.addExact(count, other.count);
    sum = sum.add(other.sum);
    return this;
}
~~~

Một combiner cho `Collector.of` có kiểu `BinaryOperator<Stats>`: nhận hai containers và trả container đại diện cho kết quả gộp. Nó **có thể mutate left** và trả left theo contract, miễn các partials được coi là độc lập và không dùng lại trái quy tắc. Với parallel collect, từng container được tạo bởi supplier độc lập trong chiến lược giảm mutable bình thường.

### 15.3. Khi không nên tự viết custom Collector

Nếu yêu cầu là `toList`, `toSet`, `groupingBy(...,counting())` hoặc `mapping(...,toSet())`, dùng API sẵn dễ kiểm toán hơn. Custom Collector cần chứng minh identity/associativity, xử lý rỗng, concurrency và overflow; một collector “có vẻ chạy” trên List 5 phần tử chưa chắc đúng với parallel stream.

### 15.4. Không làm side effects trong accumulator

~~~java
// SAI về semantics nếu source có replay hoặc parallel:
Collector<Payment, ?, ?> unsafe = Collector.of(
    java.util.ArrayList::new,
    (list, p) -> {
        paymentGateway.charge(p);
        list.add(p);
    },
    (a, b) -> {
        a.addAll(b);
        return a;
    });
~~~

Đây là đoạn anti-pattern, trong đó `paymentGateway` là dependency giả định và types được lược giản. Không phụ thuộc các callbacks của collector được gọi “đúng một lần về business” để tạo side effect; external commit cần stage riêng có idempotency và recovery.

### 15.5. Không dùng một object chung trong supplier

Nếu supplier trả cùng một `Stats` mutable singleton cho tất cả partials, parallel workers có thể cùng cập nhật object ấy, gây data races và lỗi cộng trùng khi combiner merge nó với chính nó. Supplier nên trả `new Stats()` mỗi lần.

### 15.6. Thử collector với nhiều cách chia nguồn

Một test collector đáng tin nên đối chiếu:

1. Kết quả sequential trên dữ liệu nguyên.
2. Kết quả parallel trên cùng input có thứ tự.
3. Kết quả tự chia input thành phần A/B rồi gộp partials.
4. Đổi thứ tự partial-combination tree khi phép toán được kỳ vọng không phụ thuộc thứ tự.
5. Đầu vào rỗng, singleton, duplicate keys, các số rất lớn và payload conflict.

Với BigDecimal cộng tiền chính xác cùng currency và scale policy ổn định, kết quả sum phải nhất quán; với double phép cộng không có tính kết hợp tuyệt đối, test dùng error tolerances/bounds thay vì đòi luôn cùng bit.

## 16. Collector.Characteristics: lời hứa cho bộ thu thập

Một Collector có thể khai báo các characteristics sau:

| Characteristic | Nghĩa | Khi nào phù hợp? |
| --- | --- | --- |
| `CONCURRENT` | Accumulator có thể được gọi đồng thời trên **cùng result container** theo contract | Container và update operation thread-safe |
| `UNORDERED` | Kết quả không phụ thuộc encounter order | Sum/count/set membership khi business order không quan trọng |
| `IDENTITY_FINISH` | Finisher là đồng nhất; A có thể dùng trực tiếp như R theo contract | Collector tích lũy xong trả container chính nó |

### 16.1. CONCURRENT không chỉ vì dùng parallelStream

Custom Collector có `ArrayList` hoặc `Stats` mutable thường **không** được đánh dấu `CONCURRENT` vì updates trên cùng container không thread-safe. Java có thể dùng nhiều containers độc lập rồi combine, không cần một shared container cho mọi threads.

Một `ConcurrentHashMap` có atomic-per-key operations không tự làm **mọi cập nhật nhiều keys** thành transaction. Không đánh dấu `CONCURRENT` cho collector nếu accumulator gọi external API hoặc cần atomic update nhiều map entries.

### 16.2. UNORDERED là tuyên bố business order không quan trọng

Set membership và sum/count theo key có thể bất biến theo encounter order; nhưng “giữ bản ghi đầu tiên” không phải phép không quan trọng thứ tự. Nếu đánh dấu UNORDERED sai, engine có thể tối ưu theo cách làm kết quả thay đổi. Tránh dùng arrival order làm latest-by-key khi source parallel.

### 16.3. IDENTITY_FINISH phải thật sự identity

Nếu `A=Stats` nhưng `R=Summary`, finisher tạo một record mới, **không được** đánh dấu `IDENTITY_FINISH`. Nếu `finisher` chỉ trả container và A/R tương thích theo contract, có thể sử dụng characteristic này. `Collector.of(supplier,accumulator,combiner)` overload không có finisher riêng thường khai báo IDENTITY_FINISH.

### 16.4. Collector.of thường không tự thread-safe

Một lambda `(stats, p) -> stats.add(p)` dùng mutable state không phải synchronous chỉ vì đặt trong `Collector.of`. Đừng tự thêm `CONCURRENT` để “tăng tốc” khi chưa chứng minh thread-safety và tính đúng.

### 16.5. Parallel stream không phải distributed data processing

`parallelStream` chạy trong cùng JVM (thường trên một ForkJoinPool), không tự tạo Kafka partitions, distributed checkpoint, per-key state migration hoặc exactly-once sink commit. Các characteristics giúp framework chọn cách tích lũy trong JVM, **không** thay thế giao thức phân tán.

## 17. Parallel Collectors và quan hệ giữa thứ tự, state, concurrency

### 17.1. Parallel không mặc nhiên nhanh hơn

Với input nhỏ, object allocation và merge overhead có thể làm `parallelStream` chậm hơn. Với high-cardinality grouping, mỗi worker partial map có K keys, combiner phải merge nhiều maps và có thể gây memory spike.

Với I/O-bound data, mở nhiều database connections không giới hạn có thể làm cạn pool hoặc tăng tail latency. Đo throughput, latency, CPU/GC, allocation rate, number of groups và size từng partial trước khi chọn parallel.

### 17.2. groupingByConcurrent

~~~java
var concurrent = payments.parallelStream().collect(
    java.util.stream.Collectors.groupingByConcurrent(
        Payment::customerId,
        java.util.stream.Collectors.counting()));
~~~

Kết quả có kiểu `ConcurrentMap<String,Long>`. `groupingByConcurrent` là collector concurrent và unordered; nó không cam kết thứ tự encounter của values. Trong ví dụ này, downstream counting trả kết quả một counter per key, thích hợp khi không quan trọng order.

**Lưu ý:** Không suy rằng downstream collector bất kỳ cũng thread-safe chỉ vì outer collector là concurrent; implementation có thể dùng cơ chế đồng bộ cần thiết để bảo vệ downstream. Việc tự viết collector concurrent mới yêu cầu contract đúng ở mỗi update.

### 17.3. toConcurrentMap và null key/value

~~~java
var byId = payments.parallelStream().collect(
    java.util.stream.Collectors.toConcurrentMap(
        Payment::eventId,
        java.util.function.Function.identity(),
        (a, b) -> {
            if (!a.equals(b)) {
                throw new IllegalStateException(
                    "Duplicate eventId conflict");
            }
            return a;
        }));
~~~

`ConcurrentHashMap` không chấp nhận null key/value; validator phải kiểm tra trước. Vì Map result không hứa encounter order, merge với các duplicate exact phù hợp nhưng **merge chọn “bản đầu tiên theo nguồn”** không phải policy an toàn khi concurrent.

### 17.4. Map.merge và thread safety không cùng nghĩa global snapshot

`ConcurrentMap.merge` bảo vệ cập nhật một key theo contract, nhưng việc đọc `map.values()` trong khi updates đang chạy không là một atomic snapshot của toàn bộ accounts/keys. Với report cần nhất quán đa khóa, nên quiesce/snapshot hoặc dùng transaction/state store hỗ trợ phiên bản.

### 17.5. Combiner performance và skew

Nếu một customer chiếm 60% input, các partial maps vẫn có một key nóng và combiner/merge cho key đó. `parallelStream` có thể tăng throughput nếu phép tính có thể chia/merge, nhưng không tự giải quyết hot-key của worker phân tán hay fanout join nhiều-nhiều.

### 17.6. Kỹ thuật chọn API theo order

- Cần giữ mọi rows theo encounter order: `toList` trên ordered Stream, có thể xét sequential.
- Cần distinct set, không cần order: `toSet`.
- Cần Map sorted by business key: `toMap(..., TreeMap::new)` với comparator hợp lệ, hoặc sort output.
- Cần group count/sum không order: `groupingBy` hoặc `groupingByConcurrent` theo benchmark.
- Cần “latest by revision”: merge theo revision/sequence và tie-breaker hợp lệ; không dùng scheduling order.

## 18. Memory, cardinality và vòng đời của kết quả collect

Collector có thể giữ toàn bộ phần tử hoặc chỉ summary; nó không có cơ chế bounded state mặc định.

### 18.1. Memory theo N và K

Gọi `N` là số occurrences đầu vào, `K` là số group keys phân biệt, `Lmax` là group lớn nhất:

| Collector | Bộ nhớ tích lũy khái niệm | Rủi ro |
| --- | --- | --- |
| `toList()` | O(N) references + row objects nếu source giữ | OOM với dữ liệu lớn |
| `toSet()` | O(U) unique values | U gần N thì Set rất lớn |
| `toMap(eventId,record)` | O(U) keys/records | Dedup state không giới hạn |
| `groupingBy(key)` | O(N+K) + lists overhead | Một group khổng lồ và fanout |
| `groupingBy(key,counting())` | O(K) summaries | K quá lớn/high-cardinality |
| `groupingBy(key,summaryCollector())` | O(K) summaries | State TTL/replay/heap budget |
| `joining` | O(total output text) | Chuỗi khổng lồ, Unicode/escape |
| `summarizingLong` | O(1) | Overflow/missing group semantics |

Big-O mô tả số phần tử/state, không tính đầy đủ object headers, hash capacity, GC, bytes mỗi key và các copies do parallel merge tạo. Một `Map` với một triệu keys rất dài có thể vượt memory budget dù chỉ giữ count/sum.

### 18.2. Materialize có chủ đích

Khi cần xuất toàn bộ records ra file, việc gọi `toList()` rồi ghi có thể lãng phí RAM. Có thể dùng source iterator/stream I/O-backed, xử lý từng record/batch, ghi **attempt-scoped staging output** và publish manifest sau validation/commit. Điều này không phủ nhận giá trị collect cho in-memory batch; nó xác định **giới hạn sử dụng**.

### 18.3. Group keys phải được canonical hóa

Hai khóa `" A "` và `"A"` có thể cần gộp hoặc phân biệt theo domain. Nếu dùng `GroupKey(customerId,currency)` mà không normalize, cùng khách hàng có thể xuất hiện nhiều groups. Nếu dùng null customer ID cho một nhóm duy nhất, có thể gây hot key hoặc sai policy. Xác định Unicode/case/null/tenant namespace trước collector.

### 18.4. Collector không hỗ trợ incremental unbounded result tự động

Một streaming source không có EOF có thể không bao giờ kết thúc terminal `collect`. Thay vì cố gom Stream vô hạn vào một Map mãi mãi, dùng **bounded windows**, keyed state store có TTL, checkpoint, backpressure và snapshot/incremental sink.

### 18.5. Clear Map chưa đồng nghĩa đã xử lý xong

Một task có thể `collector.clear()` để tiết kiệm RAM, nhưng nếu output chưa durable commit, xóa state có thể làm mất kết quả khi crash. Cần phân biệt **flush**, **sink commit**, **checkpoint** và **state cleanup**. Khi worker bị hủy, không xóa output đã publish hoặc checkpoint state còn cần restore.

## 19. Batch, streaming và xử lý tăng dần: giới hạn của collect

`collect` phù hợp để gom **tập hữu hạn** hoặc micro-batch đã giới hạn. Khi nguồn vô hạn, kết quả cần tồn tại qua các attempts hoặc CDC thay đổi bản ghi cũ, phải bổ sung state/progress/commit protocol bên ngoài Stream API.

### 19.1. Batch hữu hạn trên Collections

~~~text
List<Payment> snapshot
  -> filter(valid) -> map(normalize)
  -> collect(groupingBy(GroupKey, summaryCollector()))
  -> validate counts/sums
  -> publish report version
~~~

Ưu điểm: dễ đọc và kiểm thử. Nhược điểm: toàn bộ nguồn đã ở RAM; K nhóm có thể rất lớn, và collect xong không tự là durable output commit.

### 19.2. Mỗi micro-batch chỉ tạo partial result

~~~text
batch-1 -> Map<GroupKey,Summary> partial-1
batch-2 -> Map<GroupKey,Summary> partial-2
batch-3 -> Map<GroupKey,Summary> partial-3
~~~

Muốn global summary phải **merge theo GroupKey** chứ không `Map.putAll` ghi đè. Nếu partial-1 bị publish hai lần do retry, merge hai lần gây double count. Cần logical partial ID, retry/dedup và snapshot version, không chỉ combiner thuần.

### 19.3. CDC INSERT/UPDATE/DELETE

- **INSERT:** thêm contribution.
- **UPDATE:** rút `before` khỏi group/window cũ, thêm `after` vào group/window mới.
- **DELETE:** rút contribution đã tồn tại.
- **Replay:** cùng change ID/version không được áp dụng hai lần.
- **Out-of-order:** chọn theo source revision/log position có thẩm quyền.

`groupingBy` gom occurrences đã thấy, không tự biết retract delta cho CDC hoặc tạo correction khi bản ghi đổi group.

### 19.4. Cửa sổ event time và bản sửa đến muộn

~~~text
Window [10:00,10:05), A/USD
 v1 = {count=1, sum=10.00}

Late e2 amount=5.00, eventTime thuộc window
 v2 = {count=2, sum=15.00}
~~~

Nếu output mang snapshot semantics, consumer **thay v1 bằng v2**, không cộng 10+15. Nếu output mang delta semantics, cần correctionId/retraction. `collect` không tự có watermark, allowed lateness, TTL hoặc revision/manifest.

### 19.5. Dedup state và replay

Một `Set<EventId>`/`Map<EventId,Payload>` có thể lớn dần mãi và mất khi JVM crash. External DB effect có thể đã commit trước checkpoint, nên khi replay sẽ cần **durable idempotency ledger** hoặc checkpointed state với retention đủ dài. Chỉ dùng Set trong RAM không chứng minh exactly-once.

### 19.6. Đóng I/O-backed Stream sau collect

`Files.lines`, `Files.walk` và custom Iterator có file/socket/JDBC resource cần close. `collect` **không tự đóng Stream**.

~~~java
try (java.util.stream.Stream<String> lines =
        java.nio.file.Files.lines(path)) {
    var counts = lines
        .filter(s -> !s.isBlank())
        .collect(java.util.stream.Collectors.groupingBy(
            s -> s,
            java.util.stream.Collectors.counting()));
    consumeCounts(counts);
}
~~~

`path` và `consumeCounts` thuộc ứng dụng; try-with-resources đóng Stream kể cả khi collect ném exception. Nếu Stream được tạo từ resource-owning iterator, cần `onClose` nối upstream.

### 19.7. Bounded buffers và backpressure

Nếu nguồn nhận 8.000 events/s, sink xử lý 3.000/s, queue sẽ tăng nếu không có điều tiết. `collect` không tự tạo demand/backpressure. Dùng bounded micro-batches, source pause, inflight limits và checkpoint theo **contiguous safe commit frontier**, không phải số rows đã đưa vào RAM.

### 19.8. Kết quả gom không tự bền vững

Nếu collect tạo Map đúng nhưng worker chết trước output commit, Map mất. Nếu report đã publish nhưng source offset chưa commit, replay có thể ghi lại report; cần idempotent versioned publication, không chỉ collect thành công.

## 20. Thu thập kết quả trong hệ phân tán

### 20.1. Partial collector của một JVM chưa phải toàn cụm

~~~text
Worker A: Map<GroupKey,Summary> partial-A
Worker B: Map<GroupKey,Summary> partial-B
Worker C: Map<GroupKey,Summary> partial-C
      |
      v
network shuffle / repartition / merge
      |
      v
final Map<GroupKey,Summary>
      |
      v
durable sink commit / report publication
~~~

Java `Collector.combiner` là contract gộp partials **trong một Java Stream**. Nhiều JVM đòi network exchange, key ownership, fault recovery, checkpoint/fencing và output idempotency.

### 20.2. Những phép merge không tương đương

| Phép | Merge đúng | Lỗi phổ biến |
| --- | --- | --- |
| Sum/count | Cộng cùng group và kiểm soát overflow | Double count partial retry |
| Min/max | Comparator có total order | Thiếu tie-breaker |
| Average | Gộp (sum,count), chia sau | Average-of-averages |
| Latest-by-key | Source revision/sequence | Arrival order của workers |
| Distinct count chính xác | Hợp ID sets/dedup exact | Cộng local distinct counts |
| Median/percentile | Data đầy đủ hoặc sketch có bounds | Median của medians |
| Top-K | Candidate merge có chứng minh pruning | Bỏ mất global winner |

### 20.3. Co-partition theo khóa nghiệp vụ

Muốn sum per customer/currency, contributions cùng `GroupKey` phải được merge đúng. Hash collision chỉ khiến hai keys khác nhau vào cùng worker, không khiến chúng bằng nhau trong Map. Đổi số partitions có thể chuyển owner của key; state handoff/restore phải đi kèm serializer/plan version.

### 20.4. Một partial bị replay gây sai dù combiner đúng

~~~text
partial A = {A/USD count=2, sum=17.50}
partial B = {A/USD count=1, sum=2.50}

correct total = {count=3,sum=20.00}

replay partial A and naive add:
wrong total = {count=5,sum=37.50}
~~~

`Map.merge` không nhận ra cùng logical partial đã được áp dụng. Cần deterministic partial identity, checkpoint/sink commit protocol, owner fencing và dedup bền vững.

### 20.5. Local sort không tạo global sorted report

`TreeMap` ở mỗi worker chỉ sorted **cục bộ**. Nối outputs theo thời điểm xong không tạo global order; cần range partition/merge sort có comparator và tie-breaker rõ.

### 20.6. Exactly-once state không bao phủ external side effects

Checkpoint operator state nhất quán không tự khiến email/payment API đúng một lần. Effect commit trước checkpoint rồi replay có thể lặp; checkpoint trước effect có thể làm mất effect. Cần transaction/idempotency/outbox phù hợp với sink.

### 20.7. Schema/partition plan evolution

Nếu đổi `GroupKey`, normalization hoặc partition plan giữa deployments, checkpoint cũ có thể không còn tra đúng. Version hóa schema, serializer và key routing; migrate/reconcile có kiểm soát trước khi áp dụng.

### 20.8. Khi nào không nên dùng collect để tạo global result?

Khi nguồn vô hạn, N/K vượt RAM, join/shuffle phức tạp, có corrections từ CDC, hoặc output cần durable distributed transactions, hãy dùng state store/stream engine/database/external aggregation tương ứng. `Collectors` vẫn rất hữu ích để thực hiện **local bounded partial aggregation** trong các hệ thống đó.

## 21. Ma trận kiểm thử collect, Collector và kết quả gom

Ma trận sau tách **đúng phép tính**, **đúng collector contract**, **đúng thứ tự và đồng thời**, **giới hạn tài nguyên** và **phục hồi sau lỗi**. Một test chạy được trên List 10 phần tử không chứng minh custom collector an toàn với parallel/replay hoặc sink ngoài hệ.

| Test | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Khai báo `filter/map` chưa có terminal | Pipeline không bị tiêu thụ chỉ do khai báo |
| T02 | `collect` được gọi | Tiêu thụ Stream và trả kết quả |
| T03 | Gọi terminal op lần hai trên cùng Stream | Từ chối reuse |
| T04 | `collect(toList)` với duplicate occurrences | Giữ mọi occurrences |
| T05 | `toSet` với duplicate | Distinct theo equality, không dựa vào iteration order |
| T06 | `toCollection(LinkedHashSet::new)` | Encounter order được bảo toàn trên nguồn ordered |
| T07 | `toCollection(TreeSet::new)` | Sorted distinct theo comparator |
| T08 | Comparator TreeSet chỉ theo eventTime | Phát hiện hai events khác ID bị coi trùng |
| T09 | `Stream.toList` rồi `add` | UnsupportedOperationException |
| T10 | `Collectors.toList` | Không mặc định cụ thể kiểu/mutability |
| T11 | `toCollection(ArrayList::new)` | Mutable ArrayList đúng contract |
| T12 | `Collectors.toUnmodifiableList` gặp null | Null bị từ chối |
| T13 | `Stream.toList` chứa null | Có thể giữ null theo contract |
| T14 | `Collectors.joining` có prefix/delimiter/suffix | Chuỗi kết quả đúng |
| T15 | `toCollection(ArrayDeque::new)` | Container cụ thể được tạo |
| T16 | `toMap` unique keys | Mỗi key đúng một value |
| T17 | `toMap` duplicate key không merge | IllegalStateException |
| T18 | `toMap` duplicate key có sum merge | Giá trị được cộng đúng |
| T19 | Same eventId, same payload | Dedup policy giữ một logical event |
| T20 | Same eventId, amount khác | Conflict, không bỏ âm thầm |
| T21 | Hai source systems dùng cùng ID | Scoped identity không loại nhầm |
| T22 | Merge right-only để chọn latest | Test phát hiện phụ thuộc encounter order |
| T23 | Revisions 2,1,3 đến sai thứ tự | Chọn revision 3 |
| T24 | Cùng revision nhưng nội dung khác | Policy conflict/tie-breaker rõ |
| T25 | `LinkedHashMap::new` trong toMap | Iteration theo insertion order |
| T26 | Null classifier key trong groupingBy | Reject/quarantine theo contract |
| T27 | Mutable key thay `hashCode` sau insert | Test phát hiện lookup sai |
| T28 | Composite record GroupKey | Không nhầm customer/currency |
| T29 | `groupingBy(key)` | Values chứa mọi occurrences |
| T30 | `groupingBy(key,counting())` | Mỗi key có counter |
| T31 | Nested groupingBy | Hai cấp groups đúng |
| T32 | groupingBy custom summaryCollector | Không giữ raw lists không cần thiết |
| T33 | `partitioningBy` với mọi item true | Key false vẫn có kết quả rỗng/zero downstream |
| T34 | `partitioningBy(predicate,counting())` | Đếm true và false đúng |
| T35 | Ba trạng thái business | Dùng enum classifier thay vì boolean sai nghĩa |
| T36 | downstream `mapping` customer IDs | Set theo currency đúng |
| T37 | downstream `filtering` với group không có paid | Giữ group với count 0 |
| T38 | upstream `filter` trước groupingBy | Group không có item matched không xuất hiện |
| T39 | downstream `flatMapping` tags | Tags per customer đúng |
| T40 | `collectingAndThen(toList,List::copyOf)` | List unmodifiable |
| T41 | Outer Map sau downstream immutable list | Không tự coi Map cũng immutable |
| T42 | `counting` trên 6 occurrences | Count=6 trước dedup |
| T43 | `counting` trên 5 unique events | Count=5 sau dedup |
| T44 | `summingInt` với số dương | Sum đúng miền giá trị |
| T45 | `Math.addExact` gặp overflow | Có lỗi, không wrap âm thầm |
| T46 | `summarizingInt` trên 3,7,9,11 | Count=4, sum=30, min=3, max=11 |
| T47 | `teeing` min/max | MinMax(3,11) |
| T48 | `teeing` input rỗng với orElseThrow | Exception theo policy |
| T49 | Hai partial có average 100 và 10 khác kích thước | Global average=19, không phải 55 |
| T50 | BigDecimal sum theo currency | Không có lỗi nhị phân của double |
| T51 | Example nguồn 6 occurrences có e2 replay | Unique events=5 |
| T52 | GroupKey(A,USD) | Count=2, sum=17.50 |
| T53 | Example GroupKey count | 4 groups |
| T54 | Example USD | 25.00 |
| T55 | Example EUR | 3.00 |
| T56 | Sum counts của groups | 5 |
| T57 | Supplier trả một mutable singleton | Test phát hiện shared-state race |
| T58 | Supplier tạo Stats riêng | Partials độc lập |
| T59 | Accumulator nhận một record hợp lệ | Count/sum tăng đúng |
| T60 | Combiner map chỉ `putAll` khi cùng key | Test phát hiện mất partial |
| T61 | Combiner Stats gộp hai partials | Count/sum chính xác |
| T62 | Finisher trả immutable Summary | Không rò mutable accumulator |
| T63 | Identity law với empty Stats | Kết quả tương đương |
| T64 | Associativity ở nhiều cây combiner | Kết quả tương đương |
| T65 | Dùng trừ làm combiner | Test phát hiện non-associativity |
| T66 | Collector khai báo CONCURRENT sai | Phát hiện race/contract violation |
| T67 | UNORDERED nhưng business cần first-seen | Phát hiện sai order semantics |
| T68 | IDENTITY_FINISH sai khi A khác R | Phát hiện type/semantic conflict |
| T69 | Sequential và parallel cùng sample | Cùng summary nghiệp vụ |
| T70 | `groupingByConcurrent` | Per-key counts đúng, không dựa order |
| T71 | `toConcurrentMap` gặp null | Null bị từ chối |
| T72 | `parallelStream.forEach` mutate shared ArrayList | Test phát hiện thread-safety bug |
| T73 | ConcurrentHashMap cập nhật nhiều keys | Không hứa atomic multi-key transaction |
| T74 | Group cardinality K gần N | State/heap budget cảnh báo |
| T75 | Một hot key chiếm đa số input | Đo skew và merge contention |
| T76 | `toList` trên nguồn rất lớn | Phát hiện materialization risk |
| T77 | `collect` trên `Files.lines` | TWR đóng file kể cả khi collect fail |
| T78 | Cùng Stream dùng count rồi collect | Từ chối reuse |
| T79 | Polling timeout ở nguồn vô hạn | Không coi là EOF để finalize toàn job |
| T80 | Late event sửa window cũ | Snapshot revision v2 thay v1 đúng |
| T81 | CDC UPDATE replay | Không double apply delta |
| T82 | UPDATE đổi key từ A sang B | Retract old, apply new |
| T83 | DELETE sau aggregate | Retract contribution |
| T84 | Source checkpoint trước external effect rồi crash | Test phát hiện lost effect risk |
| T85 | Sink commit trước checkpoint rồi crash | Replay idempotent |
| T86 | Một partial xuất hai lần | Stable partial ID ngăn double merge |
| T87 | Cộng distinct counts cục bộ có ID giao nhau | Test phát hiện overcount |
| T88 | Map TreeMap sorted local nối từ nhiều workers | Không suy ra global sorted |
| T89 | Dedup TTL ngắn hơn replay horizon | Test phát hiện duplicate risk |
| T90 | Same grand total nhưng event IDs sai | Reconcile identity phát hiện |
| T91 | Gộp USD/EUR vào một GroupKey thiếu currency | Test phát hiện mix currency |
| T92 | Snapshot nguồn thay giữa retries | Check source version/checksum mismatch |
| T93 | Partial commit xong nhưng task báo failure | Cleanup không xóa output referenced |
| T94 | Worker rebalance giữa collect và publish | Fencing/checkpoint giữ consistency |
| T95 | Report có đúng count nhưng sai payload fingerprint | Audit phát hiện conflict |

### 21.1. Bất biến dùng trong ví dụ

Với 6 source occurrences, trong đó đúng một occurrence của e2 là duplicate:

\[
N_{\mathrm{occurrences}}
=
N_{\mathrm{uniqueLogical}}
+
N_{\mathrm{duplicateOccurrences}}
=
5+1=6.
\]

Với giả định mỗi logical event hợp lệ được gán vào **đúng một GroupKey** (không có join fanout, flatMap hoặc hopping windows):

\[
N_{\mathrm{uniqueLogical}}
=
\sum_{\mathrm{groups}} count(group)
=
2+1+1+1=5.
\]

Theo currency:

\[
sum_{\mathrm{USD}}=25.00,\qquad
sum_{\mathrm{EUR}}=3.00.
\]

Không lấy tổng USD + EUR khi chưa có tỷ giá và chính sách quy đổi. Đối soát theo event identity, customer/currency/amount và source snapshot, không chỉ grand total — một event thiếu và một event lặp cùng số tiền có thể khiến tổng vẫn khớp.

### 21.2. Kiểm thử custom Collector theo nhiều cách phân chia

Để kiểm tra contract mà không dựa vào một execution schedule:

1. Thu kết quả sequential từ input toàn bộ.
2. Thu kết quả parallel trên cùng input và so bất biến.
3. Chia input thành 2, 3, 5 partitions; collect partials rồi merge theo các cây khác nhau.
4. Kiểm tra empty/singleton, null, duplicates và conflicting payload.
5. Với floating point, quy định tolerance/rounding; với BigDecimal đảm bảo scale/precision policy.
6. Kiểm tra collector characteristics không tuyên bố sai thread safety/ordering/finisher.
7. Đo heap/GC và combiner overhead ở N,K thực tế.
8. Fault-inject crash/replay sau external publication và kiểm tra idempotency.

### 21.3. Đánh giá đủ ba trục

| Trục | Câu hỏi kiểm tra |
| --- | --- |
| Tính đúng phép toán | Groups, sum/count, duplicate, order, null và merge có đúng không? |
| Tài nguyên và hiệu năng | Map/List có bounded không, có cạn RAM, queue, FD hoặc DB pool không? |
| Phục hồi và kết quả cuối | Checkpoint/replay, partial IDs, output versions, sink commit có nhất quán không? |

Một collector cho sum đúng trên mọi unit tests vẫn có thể sai về **đúng một lần business effect** nếu output được publish hai lần sau retry. Ngược lại, một output idempotent vẫn có thể sai nếu combiner loại mất partials.

## 22. Bài tập áp dụng và checklist trước khi triển khai

Một hệ thống thương mại của module DATA_PROCESSING có:

~~~text
Kafka payments + CSV backfill + Orders CDC
  -> validate / normalize
  -> dedup logical events
  -> join dimension Orders
  -> collect group summaries
  -> publish snapshot report và DB ledger
  -> checkpoint source/state
~~~

Giả định:

- CSV có 10 triệu rows, Kafka nhận 8.000 events/s và có replay sau crash.
- Dữ liệu có duplicate ID chính xác và duplicate ID nhưng amount khác.
- Một customer tạo 60% sự kiện; số khách hàng phân biệt có thể rất lớn.
- CDC UPDATE có thể chuyển order giữa hai khách hàng hoặc business dates.
- Báo cáo chia theo `customerId/currency/windowStart`, cần late corrections.
- Job có thể chạy 4→8 workers, có partial retries và rebalance.
- Sink DB có rate limits; kết quả không được mất hay nhân đôi business effects.

### 22.1. Bài tập thiết kế

1. Chọn ở mỗi bước nên dùng `toList`, `toMap`, `groupingBy` hay custom Collector, và giải thích vì sao.
2. Định nghĩa `Payment`, `GroupKey`, `Summary` bằng Java records và quy tắc canonical key.
3. Dùng `toMap` với scoped event identity để nhận exact duplicates và báo conflict.
4. Viết collector count/sum trả immutable Summary; chứng minh identity/associativity.
5. Dùng downstream `mapping` lấy distinct customers per currency.
6. So sánh `groupingBy` raw lists với `groupingBy` downstream counting/summary về RAM.
7. Dùng `collectingAndThen` trả result unmodifiable khi business yêu cầu.
8. Phân biệt `filter` upstream và `filtering` downstream nếu muốn giữ group count=0.
9. Dùng `teeing` tính hai chỉ số trong một pass, quy định input rỗng.
10. Thử parallelStream; đo kết quả, memory và overhead combiner.
11. Xác định chỗ dùng `groupingByConcurrent` và chỗ phải giữ encounter order.
12. Với source file lớn, chuyển sang bounded micro-batches và đóng I/O Stream bằng TWR.
13. Thiết kế merge partials theo stable ID để không cộng lại sau retry.
14. Với CDC UPDATE/DELETE, mô tả retract old/add new và report revisions.
15. Khi worker đổi owner sau rebalance, nêu state/checkpoint/fencing.
16. Đối soát IDs, counts, amounts và currencies sau crash/partial replay.

### 22.2. Checklist triển khai

- [ ] Đã xác định `collect` là terminal operation, Stream chỉ tiêu thụ một lần.
- [ ] Chọn output thật sự cần: List/Set/Map/String/summary, không mặc định List.
- [ ] Đã quyết định giữ occurrences hay dedup logical events theo ID.
- [ ] ToMap duplicate key có chính sách throw/merge/latest/conflict đúng nghiệp vụ.
- [ ] Grouping key gồm đủ customer, currency, time-window và scope cần thiết.
- [ ] Không dùng mutable object có hash/equality thay đổi làm GroupKey.
- [ ] Đã phân biệt order của Map/Set với encounter order và global order.
- [ ] Không dựa vào mutability/concrete type không được Collectors.toList cam kết.
- [ ] Không nhầm Stream.toList với Collectors.toList/toUnmodifiableList.
- [ ] Null/invalid input có policy reject/quarantine rõ ràng.
- [ ] Khi chỉ cần count/sum, không gom toàn bộ rows vào List per key.
- [ ] Average merge từ sum/count, không lấy average of averages.
- [ ] Tiền tệ dùng BigDecimal hoặc đơn vị nguyên phù hợp, không trộn currency.
- [ ] Custom Collector có supplier tạo container độc lập.
- [ ] Accumulator và combiner giữ đủ đóng góp, không phụ thuộc vào side effects.
- [ ] Finisher không rò mutable internal state khi output cần immutable.
- [ ] Identity/associativity được kiểm thử với nhiều partition trees.
- [ ] Không khai báo CONCURRENT/UNORDERED/IDENTITY_FINISH sai contract.
- [ ] Không dùng reduce với mutable identity hay parallel forEach với shared ArrayList.
- [ ] Tính heap/cardinality K/N và max group size trước khi materialize.
- [ ] Nguồn lớn xử lý bounded batch/partial state, không giữ tất cả trong RAM.
- [ ] I/O-backed Stream được đóng bằng try-with-resources.
- [ ] Streaming vô hạn có window/state TTL/backpressure, không chờ collect toàn nguồn.
- [ ] CDC UPDATE/DELETE có before/after, retract và correction strategy.
- [ ] Các partial results có identity, không double merge sau retry.
- [ ] Distributed group-by có repartition/merge và plan version.
- [ ] Source checkpoint và external sink commit được thiết kế riêng.
- [ ] Replay sau crash có idempotent publication/effect ledger.
- [ ] Có metric keys/cardinality, hot key, heap/GC, source lag và collector failures.
- [ ] Test duplicate/conflict, null, order, parallel, empty input, overflow và replay.
- [ ] Đã đối soát identity, counts/sums, currency và snapshot/version, không chỉ grand total.
- [ ] Chưa gọi “exactly-once” nếu chưa xác định rõ scope source/state/sink.

**Kết luận:** `collect` là **terminal operation để gom dữ liệu theo một hợp đồng**; nó có thể tạo `List`, `Set`, `Map`, chuỗi hoặc một summary domain, chứ không chỉ chuyển Stream thành danh sách. `Collector` diễn tả bốn bước **supplier → accumulator → combiner → finisher**, giúp tổ chức các phép grouping, counting, summing, dedup và kết hợp partials — đặc biệt quan trọng khi Stream chạy parallel. Trong DATA_PROCESSING, chọn collector đúng cần đi kèm **khóa nhóm đúng nghiệp vụ, chính sách duplicate/conflict, đại số merge hợp lệ, giới hạn bộ nhớ, xử lý batch/streaming/distributed và đối soát sau replay**. Hoàn tất `collect` trong JVM **không đồng nghĩa** dữ liệu đã được commit hay mọi external side effects được thực hiện đúng một lần; những bảo đảm đó cần checkpoint, idempotency và output transaction protocol riêng.
