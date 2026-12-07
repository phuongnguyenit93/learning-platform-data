# findFirst, findAny, match và khả năng kết thúc sớm

## 1. Vấn đề: nếu đã có câu trả lời, tại sao còn duyệt tiếp?

Một chương trình có thể nhận hàng trăm nghìn bản ghi nhưng chỉ cần biết **có bản ghi nào phù hợp không**, **tất cả bản ghi có hợp lệ không** hoặc **lấy một phần tử đầu tiên thỏa điều kiện**. Nếu luôn biến đổi toàn bộ danh sách rồi mới tìm kết quả, nhiều công việc có thể trở nên không cần thiết.

Giả sử có một danh sách đơn hàng theo thứ tự nhận:

```java
import java.util.List;

record Order(
    String id,
    boolean paid,
    boolean cancelled,
    long totalVnd
) {}

List<Order> orders = List.of(
    new Order("O-01", false, false, 100_000),
    new Order("O-02", true,  false, 240_000),
    new Order("O-03", true,  true,  150_000),
    new Order("O-04", true,  false, 300_000)
);
```

Để lấy đơn **đã thanh toán và chưa bị hủy** xuất hiện đầu tiên, có thể viết:

```java
import java.util.Optional;

Optional<Order> firstEligible = orders.stream()
    .filter(order -> order.paid() && !order.cancelled())
    .findFirst();

// Optional[Order[id=O-02, ...]]
```

Khi tìm được phần tử phù hợp đầu tiên trong pipeline tuần tự đơn giản này, Stream **không cần tiếp tục kiểm tra các phần tử phía sau** để tạo kết quả. Đây là trực giác của **short-circuit**, hay **kết thúc sớm**.

Nếu chỉ cần hỏi có đơn phù hợp không:

```java
boolean exists = orders.stream()
    .anyMatch(order -> order.paid() && !order.cancelled());

// true
```

`anyMatch` có thể kết luận ngay khi tìm được một phần tử khiến predicate trả `true`.

Nếu cần biết mọi đơn đều có mã ID hợp lệ:

```java
boolean allHaveIds = orders.stream()
    .allMatch(order -> order.id() != null && !order.id().isBlank());

// true
```

`allMatch` có thể kết luận ngay khi gặp một phần tử **không đạt**. Các phép toán này là chủ đề của bài học trong chương **Stream API**, thuộc module **FUNCTIONAL_PROGRAMMING**: sử dụng tư duy hàm, tính bất biến, hàm bậc cao, hợp thành và hiểu đúng những giới hạn về hiệu ứng/thứ tự khi thiết kế phần mềm.

**Mục tiêu cốt lõi:** Phân biệt *“kết quả của phép toán không đòi hỏi duyệt hết dữ liệu”* với *“JVM được bảo đảm gọi predicate ít nhất có thể”*. Điều thứ nhất là tính chất của short-circuit; điều thứ hai **không phải bảo đảm tuyệt đối**, đặc biệt khi chạy song song hoặc kết hợp thao tác có trạng thái.

### Sau bài học, bạn có thể

1. Giải thích `findFirst`, `findAny` và ba phép `anyMatch`, `allMatch`, `noneMatch`.
2. Dự đoán đúng kết quả trên Stream có thứ tự, không có thứ tự và rỗng.
3. Nhận diện trường hợp pipeline có thể **dừng sớm** và trường hợp một thao tác như `sorted` buộc phải xem nhiều dữ liệu.
4. Không nhầm tính lười, terminal operation, short-circuit và tính an toàn trong xử lý song song.
5. Dùng `Optional`/`OptionalInt` đúng cách khi không tìm được phần tử.
6. Tránh side effect trong predicate, đặc biệt với `parallelStream`.
7. Chọn API thể hiện đúng ý định nghiệp vụ, kiểm thử hành vi thay vì dựa vào số lần callback được gọi.

## 2. Ôn tập: một pipeline Stream gồm những phần nào?

Stream API của Java biểu diễn một **đường xử lý dữ liệu**, không phải một collection chứa kết quả đã tính.

```text
Nguồn dữ liệu
    │
    ▼
stream()
    │
    ▼
filter / map / sorted / distinct / limit ...  [intermediate]
    │
    ▼
findFirst / findAny / anyMatch / allMatch ... [terminal]
    │
    ▼
Optional<T> hoặc boolean
```

Hai loại thao tác cần phân biệt:

| Loại thao tác | Ví dụ | Kết quả |
| --- | --- | --- |
| **Intermediate operation** | `filter`, `map`, `sorted`, `limit` | Trả một Stream mới, xây pipeline |
| **Terminal operation** | `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch` | Tiêu thụ pipeline và trả kết quả |
| **Intermediate short-circuiting** | `limit`, `takeWhile` | Có thể hạn chế phần nguồn phải xử lý |
| **Terminal short-circuiting** | `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch` | Có thể quyết định kết quả khi chưa xét hết dữ liệu |

Ví dụ:

```java
var pipeline = orders.stream()
    .filter(Order::paid)
    .filter(order -> !order.cancelled());

// Chưa có terminal operation: chưa yêu cầu tạo kết quả.
Optional<Order> selected = pipeline.findFirst();
```

Các intermediate operation thường được đánh giá **lười (lazy)**: việc gọi `filter` hoặc `map` chỉ tạo mô tả xử lý; callback của chúng được kích hoạt trong quá trình terminal operation xử lý dữ liệu. JVM có thể gộp một số bước, bỏ những tính toán không cần thiết theo hợp đồng hoặc thay đổi lịch thực hiện, nên không thể suy số lần callback chạy chỉ bằng việc nhìn số thao tác trong pipeline.

**Stream chỉ dùng cho một lần tiêu thụ.** Sau `findFirst`, `anyMatch` hoặc bất kỳ terminal operation nào, đừng gọi tiếp một terminal operation khác trên chính Stream đó.

## 3. Bảng nhanh: năm terminal operation cần nhớ

| Phép toán | Kiểu kết quả với `Stream<T>` | Câu hỏi trả lời | Điều kiện có thể kết thúc |
| --- | --- | --- | --- |
| `findFirst()` | `Optional<T>` | Phần tử đầu tiên theo encounter order là gì? | Khi tìm được một phần tử phù hợp của pipeline |
| `findAny()` | `Optional<T>` | Có thể chọn một phần tử bất kỳ không? | Khi có phần tử có thể trả |
| `anyMatch(p)` | `boolean` | Có **ít nhất một** phần tử thỏa `p` không? | Gặp phần tử khiến `p` là `true` |
| `allMatch(p)` | `boolean` | **Tất cả** phần tử có thỏa `p` không? | Gặp phần tử khiến `p` là `false` |
| `noneMatch(p)` | `boolean` | **Không phần tử nào** thỏa `p`? | Gặp phần tử khiến `p` là `true` |

Nếu Stream **rỗng**:

| Phép toán | Kết quả |
| --- | --- |
| `findFirst()` | `Optional.empty()` |
| `findAny()` | `Optional.empty()` |
| `anyMatch(p)` | `false` |
| `allMatch(p)` | `true` |
| `noneMatch(p)` | `true` |

Đây không phải ngoại lệ tùy tiện. Ba phép match diễn đạt các mệnh đề logic trên tập phần tử; phần 9 sẽ giải thích tại sao `allMatch` và `noneMatch` đúng với tập rỗng.

## 4. `findFirst`: tìm phần tử đầu tiên theo thứ tự gặp

Chữ ký:

```java
Optional<T> findFirst()
```

`findFirst` trả một `Optional` chứa **phần tử đầu tiên theo encounter order**, nếu Stream có thứ tự và có phần tử. Nếu Stream không có encounter order, phương thức có thể trả **bất kỳ phần tử nào**.

```java
import java.util.List;
import java.util.Optional;

List<Integer> numbers = List.of(7, 3, 9, 1);

Optional<Integer> first = numbers.stream().findFirst();

System.out.println(first.orElse(-1)); // 7
```

`List` thông thường có encounter order tương ứng thứ tự phần tử. Trong pipeline không có thao tác đổi thứ tự, `findFirst` phản ánh thứ tự này.

### 4.1. `filter` rồi `findFirst`

```java
Optional<Integer> firstGreaterThanFive =
    List.of(2, 4, 8, 10, 12).stream()
        .filter(n -> n > 5)
        .findFirst();

System.out.println(firstGreaterThanFive.orElse(-1));
// 8
```

Khi duyệt nguồn tuần tự theo thứ tự, `2` và `4` bị loại, `8` là phần tử đầu tiên đạt predicate. Không cần tìm hết các phần tử còn lại để biết “đầu tiên”.

### 4.2. “Đầu tiên” là đầu tiên **sau các phép biến đổi trước đó**

```java
import java.util.Comparator;

Optional<Integer> smallest =
    List.of(7, 3, 9, 1).stream()
        .sorted()
        .findFirst();

System.out.println(smallest.orElse(-1)); // 1
```

Ở đây thứ tự do `sorted()` tạo ra là `[1,3,7,9]`, nên “đầu tiên” là `1`. Tuy nhiên, `sorted` cần xét nguồn hữu hạn đủ để xác định thứ tự; việc `findFirst` dừng ở phần tử đầu **không có nghĩa** cả pipeline chỉ đọc một phần tử từ nguồn.

### 4.3. Không có phần tử nào

```java
Optional<Integer> missing =
    List.of(1, 3, 5).stream()
        .filter(n -> n % 2 == 0)
        .findFirst();

System.out.println(missing.isEmpty()); // true
```

`findFirst` không trả `null` khi không có phần tử; nó trả `Optional.empty()`. Người gọi phải quyết định cách xử lý thiếu giá trị bằng API của Optional.

## 5. Encounter order là gì và tại sao quan trọng?

**Encounter order** là thứ tự mà Stream định nghĩa các phần tử sẽ được xem xét nếu nguồn hoặc pipeline có quy tắc thứ tự.

Ví dụ thường gặp:

- `List.stream()`: giữ thứ tự danh sách.
- `Arrays.stream(array)`: giữ thứ tự mảng.
- `IntStream.range(start,end)`: có thứ tự số tăng dần.
- `HashSet.stream()`: không cam kết thứ tự lặp ổn định như List.
- `HashMap` và những nguồn không có thứ tự: không được dựa vào kết quả “phần tử đầu tiên” như một quy tắc nghiệp vụ.
- `Stream.unordered()`: yêu cầu bỏ ràng buộc encounter order, có thể cho phép tối ưu trong một số pipeline.

```java
import java.util.HashSet;
import java.util.Set;

Set<String> ids = new HashSet<>();
ids.add("A");
ids.add("B");
ids.add("C");

var chosen = ids.stream().findFirst();

// Không được khẳng định luôn chọn "A" hoặc phần tử chèn đầu.
```

Một kết quả có vẻ ổn định qua vài lần chạy **không tạo thành bảo đảm của API**.

### 5.1. “Đầu tiên” theo nghiệp vụ phải có quy tắc

Giả sử yêu cầu là “đơn tạo sớm nhất”. Nếu dữ liệu không có thứ tự được bảo đảm, `findFirst` không thể tự suy ra ý nghĩa “sớm nhất”.

```java
record Event(String id, long createdAtEpochMillis) {}

List<Event> events = List.of(
    new Event("E-2", 200),
    new Event("E-1", 100)
);

var earliest = events.stream()
    .min(
        java.util.Comparator
            .comparingLong(Event::createdAtEpochMillis)
            .thenComparing(Event::id)
    );
```

`min` xét tiêu chí thời gian, rồi dùng `id` để phá hòa nếu thời gian trùng. Đây là **một bài toán khác** với “lấy phần tử đầu danh sách”. `min` thường phải xét mọi phần tử để bảo đảm phần tử nhỏ nhất, nên không phải short-circuit terminal operation giống `findFirst`.

Nếu dữ liệu **đã được sắp xếp đúng** theo hợp đồng, `findFirst` rất phù hợp. Nếu chưa, cần sắp xếp hoặc sử dụng phép tìm min/max có tiêu chí tường minh.

## 6. `findAny`: không hứa chọn phần tử đầu tiên

Chữ ký:

```java
Optional<T> findAny()
```

`findAny` trả một phần tử **bất kỳ** của Stream, nếu có. Hợp đồng cho phép sự lựa chọn **không tất định**, đặc biệt để tối ưu trong môi trường song song.

```java
List<String> names = List.of("An", "Binh", "Chi");

Optional<String> someName = names.stream()
    .findAny();

// Có một tên từ Stream; không được dựa vào việc luôn là "An".
```

Trên Stream tuần tự đơn giản của `List`, implementation thường cho kết quả giống `findFirst`. Nhưng điều này **không phải yêu cầu** của `findAny`. Khi thay đổi pipeline, implementation hoặc chế độ song song, phần tử được chọn có thể khác.

### 6.1. Vì sao có cả `findFirst` và `findAny`?

Hai phương thức diễn đạt **hai hợp đồng khác nhau**:

- `findFirst`: sự lựa chọn phụ thuộc encounter order khi Stream có thứ tự.
- `findAny`: bất kỳ phần tử nào phù hợp đều chấp nhận được.

Với `parallelStream`, việc giữ “phần tử đầu theo thứ tự” có thể đòi phối hợp giữa các tác vụ xử lý nhiều đoạn nguồn. Nếu không cần thứ tự, `findAny` có thể tránh một số ràng buộc này. Nhưng **không bảo đảm nhanh hơn trong mọi trường hợp**: còn tùy nguồn, kích thước, pipeline, chi phí predicate và môi trường chạy.

### 6.2. Trường hợp thích hợp

Ví dụ kiểm tra thủ công một sản phẩm có lỗi bất kỳ:

```java
record Product(String sku, boolean invalid) {}

List<Product> products = List.of(
    new Product("BOOK", false),
    new Product("PEN", true),
    new Product("BAG", true)
);

Optional<Product> sampleInvalid = products.parallelStream()
    .filter(Product::invalid)
    .findAny();
```

Nếu muốn **một ví dụ lỗi bất kỳ**, `findAny` phù hợp. Nếu yêu cầu “báo lỗi tại dòng xuất hiện sớm nhất”, phải dùng nguồn có thứ tự và `findFirst` hoặc một tiêu chí min rõ.

### 6.3. Không dùng `findAny` để tạo quyết định quan trọng cần tái lập

Những lựa chọn như “đơn nào sẽ được xử lý trước”, “người dùng nào nhận ưu tiên” hoặc “bản ghi nào được xóa” thường cần quy tắc ổn định. Dùng `findAny` có thể khiến kết quả thay đổi theo lịch chạy hoặc cấu trúc nguồn.

**Tính không xác định về lựa chọn không đồng nghĩa dữ liệu ngẫu nhiên bảo mật.** `findAny` không phải bộ sinh số ngẫu nhiên, càng không phải cách chọn ngẫu nhiên công bằng.

## 7. So sánh `findFirst` và `findAny` trong Stream song song

```java
import java.util.stream.IntStream;

var first = IntStream.range(0, 1_000_000)
    .parallel()
    .filter(n -> n > 900_000)
    .findFirst();

var any = IntStream.range(0, 1_000_000)
    .parallel()
    .filter(n -> n > 900_000)
    .findAny();

System.out.println(first.orElse(-1)); // 900001
System.out.println(any.isPresent()); // true
```

Nguồn `range` có thứ tự. `findFirst` phải trả `900001`, là số nhỏ nhất lớn hơn `900000` trong dãy tăng dần. `findAny` có thể trả **bất kỳ số nào từ 900001 đến 999999**. Không được suy rằng `findAny` cũng trả `900001` chỉ vì lần thử nào đó cho kết quả ấy.

### 7.1. Cả hai đều là short-circuit, nhưng khác ràng buộc

Một phép toán short-circuit có thể **không cần** xử lý toàn bộ nguồn để tạo đáp án. Trong xử lý song song, nhiều worker có thể đang kiểm tra các phần khác nhau trước khi đáp án cuối được chọn. Vì thế:

- Không bảo đảm chỉ đúng số phần tử tối thiểu bị xét.
- Không bảo đảm mọi callback sau phần tử được chọn đều chưa chạy.
- Không bảo đảm `findAny` và `findFirst` có cùng thời gian thực thi.
- Không nên đặt hiệu ứng ghi DB hoặc gửi email bên trong predicate để “đảm bảo chỉ một lần”.

### 7.2. Khi nào nên dùng `unordered()`?

Nếu thứ tự thật sự không quan trọng, có thể cân nhắc:

```java
var selected = products.parallelStream()
    .unordered()
    .filter(Product::invalid)
    .findAny();
```

`unordered` **gỡ ràng buộc về encounter order** của pipeline nếu có. Trong một số trường hợp, nó cho phép xử lý song song ít ràng buộc hơn. Nhưng nó không xáo trộn dữ liệu, không tạo random và không hứa tăng hiệu năng. Chỉ sử dụng khi hợp đồng nghiệp vụ không cần thứ tự.

## 8. Ba phép match là những câu hỏi logic

Java cung cấp:

```java
boolean anyMatch(java.util.function.Predicate<? super T> predicate);
boolean allMatch(java.util.function.Predicate<? super T> predicate);
boolean noneMatch(java.util.function.Predicate<? super T> predicate);
```

Ý nghĩa toán học, với `p(x)` là predicate:

```text
anyMatch(p)
    ∃ x trong Stream : p(x)

allMatch(p)
    ∀ x trong Stream : p(x)

noneMatch(p)
    ∀ x trong Stream : ¬p(x)
    tương đương ¬∃ x trong Stream : p(x)
```

`∃` có nghĩa “tồn tại ít nhất một”; `∀` có nghĩa “với mọi”.

### 8.1. `anyMatch` tìm bằng chứng tồn tại

```java
boolean hasEven = List.of(3, 5, 8, 10).stream()
    .anyMatch(n -> n % 2 == 0);

// true vì tồn tại n = 8 hoặc 10.
```

Khi gặp một phần tử có predicate true, hệ thống đã có đủ bằng chứng để kết luận `anyMatch` là true, nên có thể dừng sớm.

Nếu mọi phần tử đều false, cần xét hết nguồn **hữu hạn** để kết luận false, trừ khi pipeline có cơ chế giới hạn/tri thức khác.

### 8.2. `allMatch` tìm phản ví dụ

```java
boolean allPositive = List.of(1, 3, -2, 4).stream()
    .allMatch(n -> n > 0);

// false, vì -2 không dương.
```

Chỉ cần gặp một phần tử sai để kết luận false. Nếu mọi phần tử đều true, phải xét hết nguồn hữu hạn để kết luận true theo mô hình duyệt thông thường.

### 8.3. `noneMatch` tìm sự vi phạm điều “không có”

```java
boolean noNegative = List.of(1, 3, -2, 4).stream()
    .noneMatch(n -> n < 0);

// false, vì có -2.
```

`noneMatch` trả true khi **không có phần tử nào** khiến predicate true. Khi gặp một phần tử true, có thể dừng và trả false.

## 9. Tập rỗng: vì sao `allMatch` và `noneMatch` là true?

Xét một Stream rỗng:

```java
import java.util.stream.Stream;

boolean any = Stream.<Integer>empty()
    .anyMatch(n -> n > 0);

boolean all = Stream.<Integer>empty()
    .allMatch(n -> n > 0);

boolean none = Stream.<Integer>empty()
    .noneMatch(n -> n > 0);

// any  = false
// all  = true
// none = true
```

Ba kết quả có cơ sở logic:

- **`anyMatch`**: không có phần tử nào để làm bằng chứng tồn tại, nên false.
- **`allMatch`**: không có phản ví dụ nào phá mệnh đề “mọi phần tử đều thỏa”, nên true.
- **`noneMatch`**: không có phần tử nào vi phạm mệnh đề “không phần tử nào thỏa”, nên true.

Tính đúng của `allMatch` trên tập rỗng gọi là **vacuous truth** — chân lý đúng một cách rỗng.

### 9.1. Hệ quả nghiệp vụ quan trọng

Giả sử cần kiểm tra mọi thành viên của một nhóm đều đã xác nhận:

```java
List<String> confirmations = List.of();

boolean allConfirmed = confirmations.stream()
    .allMatch(value -> value.equals("confirmed"));

// true
```

Nếu nghiệp vụ đòi **ít nhất một thành viên** và tất cả xác nhận, chỉ `allMatch` là chưa đủ:

```java
boolean validGroup =
    !confirmations.isEmpty()
    && confirmations.stream()
        .allMatch("confirmed"::equals);

// false
```

Đây là ví dụ điển hình về việc **toán tử đúng về logic nhưng không đủ hợp đồng nghiệp vụ**. Dữ liệu rỗng có thể là hợp lệ trong phép toán toán học, nhưng không nhất thiết hợp lệ cho đơn đặt hàng, nhóm phê duyệt hoặc biểu mẫu.

### 9.2. Match trên Stream rỗng không gọi predicate

Trong ví dụ trên, không có phần tử, nên không có lời gọi `predicate.test` cho một phần tử. Khi kiểm thử, hãy xác minh **giá trị kết quả** và bất biến nghiệp vụ; đừng coi số lần chạy callback là cơ chế thiết kế ứng dụng.

## 10. Điều kiện dừng của từng phép match

Có thể nhìn theo bảng trạng thái:

| Phép toán | Thấy predicate true | Thấy predicate false | Duyệt hết không tìm điều kiện dừng |
| --- | --- | --- | --- |
| `anyMatch(p)` | Đủ bằng chứng → trả true | Chưa đủ → tiếp tục | Trả false |
| `allMatch(p)` | Chưa đủ → tiếp tục | Đủ phản ví dụ → trả false | Trả true |
| `noneMatch(p)` | Có phần tử cấm → trả false | Chưa đủ → tiếp tục | Trả true |

Sơ đồ:

```text
anyMatch(p):
  phần tử tiếp theo ── p(x) == true? ── Có ──> true
                          │
                         Không
                          ▼
                   còn phần tử?
                    Có → lặp
                    Không → false

allMatch(p):
  phần tử tiếp theo ── p(x) == false? ─ Có ─> false
                          │
                         Không
                          ▼
                   còn phần tử?
                    Có → lặp
                    Không → true

noneMatch(p):
  phần tử tiếp theo ── p(x) == true? ── Có ─> false
                          │
                         Không
                          ▼
                   còn phần tử?
                    Có → lặp
                    Không → true
```

Sơ đồ thể hiện **ý nghĩa kết quả và cơ hội short-circuit**. Nó không phải mô tả bắt buộc về lịch xử lý hay số lần callback trong mọi kiểu Stream, nhất là nguồn song song.

## 11. `filter(...).findAny()` và `anyMatch(...)` khác nhau thế nào?

Hai cách sau có thể cùng trả lời câu hỏi **có phần tử nào hợp lệ không**:

```java
boolean existsViaFind = orders.stream()
    .filter(Order::paid)
    .findAny()
    .isPresent();

boolean existsViaMatch = orders.stream()
    .anyMatch(Order::paid);
```

Với dữ liệu và predicate thuần, hai kết quả boolean tương đương: có ít nhất một đơn đã thanh toán.

Tuy nhiên chúng khác **hợp đồng đầu ra**:

- `findAny` trả `Optional<Order>`: có thể dùng chính phần tử được chọn.
- `anyMatch` trả `boolean`: chỉ xác nhận tồn tại, không đưa phần tử ra.

Nếu chỉ cần boolean, `anyMatch` thường diễn đạt ý định trực tiếp hơn. Nếu cần **một đơn cụ thể** để hiển thị hoặc xử lý tiếp, `findAny` phù hợp hơn; nếu phải chọn đơn đầu theo thứ tự, dùng `findFirst`.

### 11.1. Không chuyển máy móc mọi `findFirst` thành `anyMatch`

```java
Optional<Order> selected = orders.stream()
    .filter(Order::paid)
    .findFirst();
```

`selected` giữ **dữ liệu** cần dùng ở bước sau. Đổi thành `anyMatch(Order::paid)` sẽ làm mất Order. Ngược lại, dùng `findFirst` chỉ để gọi `isPresent()` khi không quan tâm đến phần tử cụ thể có thể che ý định “kiểm tra tồn tại”.

## 12. Các quan hệ logic giữa `anyMatch`, `allMatch`, `noneMatch`

Với predicate **thuần, có kết thúc**, cùng nguồn hữu hạn có ngữ nghĩa ổn định:

```text
noneMatch(p) = !anyMatch(p)

allMatch(p) = !anyMatch(x -> !p(x))

noneMatch(p) = allMatch(x -> !p(x))
```

Ví dụ:

```java
List<Integer> values = List.of(1, 2, 3);

boolean noEven =
    values.stream().noneMatch(n -> n % 2 == 0);

boolean notAnyEven =
    !values.stream().anyMatch(n -> n % 2 == 0);

// Hai giá trị đều false.
```

Chú ý **Stream chỉ tiêu thụ một lần**; hai phép toán trên dùng `values.stream()` riêng, không gọi hai terminal operation trên cùng một Stream.

### 12.1. Đừng áp dụng luật khi callback mang trạng thái ngoài

Nếu `p` tăng biến đếm, đọc giờ hệ thống hoặc ghi log, thay thế một phép match bằng tổ hợp phủ định có thể khiến các lần gọi, thứ tự hoặc quan sát khác nhau; đặc biệt ở parallel stream.

Ngoài ra, nếu predicate **ném exception** trước khi phép toán có thể kết luận, kết quả không phải boolean bình thường. Khi dùng các luật để refactor, hãy xác định đúng **điều kiện miền và kiểu quan sát**.

## 13. Short-circuit không phải một lệnh “duyệt đến đúng N phần tử”

Trong pipeline tuần tự đơn giản:

```java
List<Integer> values = List.of(2, 4, 7, 8, 10);

boolean found = values.stream()
    .anyMatch(n -> n % 2 != 0);

// true khi gặp 7 trong ví dụ này.
```

Ta có thể hình dung callback được gọi trên `2`, `4` rồi `7`. Đây là cách giải thích hữu ích cho **pipeline tuần tự, nguồn có thứ tự, không có thao tác cản trở**.

Nhưng phát biểu mạnh hơn như “`anyMatch` luôn gọi predicate đúng ba lần” không phải một contract chung cho mọi pipeline, do:

1. **Chạy song song:** một số worker có thể đã đánh giá các phần tử khác trước khi kết quả được công bố.
2. **Nguồn có đặc tính khác:** pipeline có thể không có encounter order.
3. **Intermediate operation:** `sorted`, `distinct` và các bước khác ảnh hưởng công việc ở upstream.
4. **Tối ưu của Stream:** implementation có quyền tối ưu trong phạm vi hợp đồng, không bảo đảm chạy callback có hiệu ứng như một vòng lặp tuần tự do người dùng định nghĩa.

Nếu ứng dụng cần “tác động đúng vào ba phần tử đầu, không hơn”, hãy dùng một **vòng lặp với điều kiện dừng tường minh** hoặc một cơ chế điều phối có bảo đảm phù hợp; không dựa vào quan sát ngẫu nhiên về số lần predicate chạy.

## 14. Tại sao predicate nên thuần và không có trạng thái chia sẻ?

Một `Predicate<T>` đưa dữ liệu vào boolean:

```java
import java.util.function.Predicate;

Predicate<Order> isEligible =
    order -> order.paid() && !order.cancelled();
```

Nếu predicate chỉ dựa trên giá trị Order hợp lệ, nó có thể được gọi lại hoặc sắp xếp lịch khác mà không tạo hiệu ứng ngoài.

Cách làm rủi ro:

```java
import java.util.ArrayList;
import java.util.List;

List<String> touchedIds = new ArrayList<>();

boolean exists = orders.parallelStream()
    .anyMatch(order -> {
        touchedIds.add(order.id()); // Shared mutable state!
        return order.paid();
    });
```

Các vấn đề:

- `ArrayList` không an toàn khi nhiều luồng cùng sửa.
- Short-circuit khiến danh sách `touchedIds` **không nhất thiết** chứa mọi ID.
- Thứ tự và số lượng ID được thêm có thể khác giữa các lần chạy.
- Nếu callback gửi email hoặc ghi DB, short-circuit không tự bảo đảm “chỉ gửi đúng một lần”.

### 14.1. Viết lại theo functional core

```java
static boolean eligible(Order order) {
    return order.paid() && !order.cancelled();
}

boolean anyEligible =
    orders.parallelStream().anyMatch(
        StreamLesson::eligible // Nếu hàm nằm trong lớp StreamLesson.
    );
```

Hoặc không cần method reference:

```java
boolean anyEligible =
    orders.parallelStream()
        .anyMatch(o -> o.paid() && !o.cancelled());
```

Phần tính toán trả boolean, không chỉnh trạng thái ngoài. Nếu muốn ghi audit, hãy xác định riêng **audit của kết quả quyết định** (ví dụ “có ít nhất một đơn hợp lệ”) hoặc một quy trình audit đầy đủ duyệt riêng, thay vì giấu audit trong predicate có thể dừng sớm.

## 15. Chạy song song: short-circuit không hủy ngay mọi công việc

`parallelStream` hoặc `stream.parallel()` cho phép hệ thống chia nguồn thành các phần và xử lý cùng lúc khi thích hợp.

```java
boolean hasLarge =
    java.util.stream.IntStream.range(0, 1_000_000)
        .parallel()
        .anyMatch(n -> n > 900_000);
```

Khi một worker tìm thấy số phù hợp, hệ thống có thể quyết định true và yêu cầu các phần việc khác ngừng theo cơ chế hủy nội bộ của pipeline. Nhưng nhiều phần việc có thể **đã hoặc đang chạy**.

Do đó:

- Không bảo đảm đúng một lần gọi predicate với phần tử đạt điều kiện.
- Không bảo đảm phần tử nào đạt điều kiện được xét trước về thời gian.
- Không bảo đảm việc hủy làm dừng một thao tác I/O đang chặn.
- Không dùng short-circuit như cơ chế rollback hoặc cancellation cho công việc nghiệp vụ.

**Short-circuit là quy tắc lấy kết quả, không phải hệ thống quản lý giao dịch.**

### 15.1. `findFirst` vẫn phải giữ thứ tự khi nguồn có thứ tự

Nếu một List có encounter order và ta gọi `parallelStream().findFirst()`, kết quả phải là phần tử đầu của pipeline theo thứ tự gặp, ngay cả khi một worker khác tìm thấy phần tử phía sau sớm hơn.

Điều này đôi khi cần phối hợp nhiều công việc hơn so với `findAny`. Không thể kết luận nên dùng parallel cho mọi truy vấn; nguồn nhỏ và predicate rẻ thường chạy tuần tự đơn giản và có thể hiệu quả hơn.

### 15.2. Test song song không nên assert số lần callback

Một test kiểu “predicate đã chạy đúng 21 lần” có thể thất bại dù kết quả boolean đúng và implementation tuân hợp đồng. Với parallel stream, nên test **kết quả và các bất biến có ý nghĩa**, không gắn test vào một lịch thread cụ thể.

## 16. `limit`, `takeWhile` và `dropWhile` ảnh hưởng việc dừng sớm

Một terminal short-circuit có thể kết hợp với **intermediate short-circuiting operations**.

### 16.1. `limit(n)`

`limit(n)` cắt Stream còn tối đa `n` phần tử theo thứ tự pipeline, với nguồn có thứ tự thì chọn prefix đầu tiên:

```java
import java.util.List;

var firstTen = java.util.stream.IntStream.range(0, 1_000_000)
    .limit(10)
    .boxed()
    .toList();

// [0, 1, ..., 9]
```

`limit` không tự tiêu thụ Stream; terminal `toList()` mới kích hoạt việc xử lý. Nó cho phép không phải duyệt hết nguồn trong nhiều pipeline tuần tự.

### 16.2. `takeWhile` (Java 9+)

Với Stream **có thứ tự**, `takeWhile(p)` lấy **prefix dài nhất** mà các phần tử liên tiếp từ đầu đều thỏa `p`:

```java
List<Integer> prefix = List.of(1, 2, 3, 0, 4, 5)
    .stream()
    .takeWhile(n -> n > 0)
    .toList();

// [1, 2, 3]
```

Khác với `filter(n -> n > 0)`, `takeWhile` dừng khi gặp `0` và **không lấy** `4,5` dù chúng cũng dương.

Nếu Stream không có thứ tự, ý nghĩa “prefix từ đầu” không còn như trên; API cho phép một tập con phù hợp với điều kiện, không nên dùng để diễn đạt “chỉ lấy phần tử đầu theo thời gian” nếu không có order.

### 16.3. `dropWhile` (Java 9+)

Với Stream có thứ tự, `dropWhile(p)` **bỏ prefix đầu tiên** mà các phần tử liên tiếp thỏa `p`, rồi để phần còn lại đi tiếp:

```java
List<Integer> tail = List.of(1, 2, 3, 0, 4, 5)
    .stream()
    .dropWhile(n -> n > 0)
    .toList();

// [0, 4, 5]
```

`dropWhile` không chỉ là phủ định của `takeWhile` theo nghĩa lọc từng phần tử; nó phụ thuộc vào điểm ngắt prefix của ordered stream.

### 16.4. `takeWhile` khác `findFirst`

`takeWhile` trả Stream con, sau đó cần terminal operation. `findFirst` trả một Optional và kết thúc pipeline. Chúng giải quyết mục tiêu khác nhau:

- Lấy **đoạn đầu** thỏa điều kiện: `takeWhile`.
- Lấy **một phần tử đầu tiên** sau biến đổi/lọc: `findFirst`.
- Hỏi **có ít nhất một phần tử** thỏa điều kiện: `anyMatch`.

## 17. `sorted` và `distinct`: có short-circuit phía sau chưa chắc giảm công việc

Một pipeline có thể chứa các **stateful intermediate operation** cần nhớ dữ liệu đã đi qua hoặc toàn bộ nguồn.

### 17.1. `sorted().findFirst()`

```java
var smallest = List.of(9, 1, 5, 3).stream()
    .sorted()
    .findFirst();

// Optional[1]
```

Muốn biết phần tử đầu sau khi sắp xếp, `sorted` phải xác định thứ tự toàn bộ nguồn hữu hạn (trong cách xử lý tổng quát). Không thể chỉ đọc `9` rồi kết luận nó là phần tử nhỏ nhất.

**Kết thúc sớm của terminal operation không xuyên qua mọi intermediate operation một cách miễn phí.**

Nếu thực sự tìm số nhỏ nhất, `min(Comparator.naturalOrder())` thường thể hiện mục đích trực tiếp hơn:

```java
var smallest = List.of(9, 1, 5, 3).stream()
    .min(Integer::compareTo);
```

`min` không phải short-circuit terminal operation; nó xét đủ các phần tử để bảo đảm kết quả nhỏ nhất. Nhưng nó không cần tạo một chuỗi đã sắp toàn bộ chỉ để lấy một phần tử.

### 17.2. `distinct()`

`distinct` loại phần tử trùng theo `equals`/`hashCode` và có thể cần trạng thái ghi nhớ phần tử đã thấy:

```java
List<Integer> unique = List.of(2, 2, 3, 2, 4)
    .stream()
    .distinct()
    .toList();

// [2, 3, 4]
```

Nếu phía sau có `findFirst`, pipeline có thể không phải đọc hết trong trường hợp đơn giản, nhưng `distinct` vẫn là phép có trạng thái và có chi phí ghi nhớ phần tử. Với parallel stream có ordered source, yêu cầu giữ phần tử đầu tiên trong từng nhóm trùng có thể làm pipeline đắt hơn.

### 17.3. `sorted` trên nguồn vô hạn có thể không kết thúc

```java
// KHÔNG CHẠY như một ví dụ cần có kết quả:
// java.util.stream.IntStream.iterate(0, n -> n + 1)
//     .sorted()
//     .findFirst();
```

Dù đằng sau là `findFirst`, phép sắp xếp không thể hoàn thành trên một dãy vô hạn tổng quát. Đây là ví dụ rõ nhất cho việc **short-circuit terminal không đảm bảo pipeline tổng thể kết thúc**.

## 18. Stream vô hạn: short-circuit giúp được đến đâu?

Stream có thể được xây từ một nguồn sinh liên tục:

```java
import java.util.stream.IntStream;

int firstOver100 = IntStream.iterate(0, n -> n + 1)
    .filter(n -> n > 100)
    .findFirst()
    .orElseThrow();

System.out.println(firstOver100); // 101
```

Trường hợp này kết thúc vì tồn tại phần tử thỏa điều kiện tại một vị trí hữu hạn.

### 18.1. Một `anyMatch` có thể kết thúc trên Stream vô hạn

```java
boolean hasTen = IntStream.iterate(0, n -> n + 1)
    .anyMatch(n -> n == 10);

// true
```

### 18.2. Không có bằng chứng dừng thì có thể không kết thúc

```java
// Ví dụ KHÔNG NÊN CHẠY: kết quả không thể được xác nhận
// bằng duyệt hết một nguồn sinh vô hạn luôn là số 1.
//
// IntStream.generate(() -> 1)
//     .noneMatch(n -> n == 2);
//
// IntStream.generate(() -> 1)
//     .allMatch(n -> n == 1);
//
// IntStream.generate(() -> 1)
//     .anyMatch(n -> n == 2);
```

Với các nguồn này, predicate không đưa ra dấu hiệu kết thúc sớm theo hướng cần thiết, và nguồn cũng không kết thúc.

### 18.3. Giới hạn để bảo đảm số lượng phần tử có thể xét

```java
boolean anyEven = IntStream.iterate(1, n -> n + 1)
    .limit(100)
    .anyMatch(n -> n % 2 == 0);

// true
```

`limit(100)` giới hạn kích thước dữ liệu đầu ra của phần Stream ở đó. Tuy nhiên, nếu có `filter` phía **trước `limit`**, để tìm đủ 100 phần tử qua filter có thể phải xét nhiều hơn 100 phần tử nguồn, hoặc không bao giờ đủ nếu không có phần tử phù hợp. Vị trí của các phép toán trong pipeline rất quan trọng.

## 19. Thứ tự `filter`, `map` và terminal operation có ý nghĩa gì?

Giả sử một phép ánh xạ tốn thời gian:

```java
static String expensiveLabel(Order order) {
    // Giả định tính toán CPU thuần và có kết thúc.
    return order.id() + ":" + order.totalVnd();
}
```

Nếu muốn nhãn của đơn đã thanh toán đầu tiên:

```java
Optional<String> label = orders.stream()
    .filter(Order::paid)
    .map(StreamLesson::expensiveLabel)
    .findFirst();
```

Đối với Stream tuần tự từ List, phép `map` chỉ cần chạy trên những phần tử qua `filter` tới khi tìm được phần tử đầu. Đặt `filter` trước `map` có thể tránh tính toán trên các phần tử không hợp lệ.

Không nên tùy tiện đổi thành:

```java
// Không tương đương về kiểu nếu filter cần trường Order,
// nhưng map trước đã đổi Order thành String.
// orders.stream().map(...).filter(Order::paid);
```

Nếu filter được định nghĩa trên kết quả map, việc đổi thứ tự có thể tạo **một phép tính khác**. Tư duy hợp thành hàm đòi khớp kiểu và giữ đúng ngữ nghĩa, không chỉ hoán đổi để “tối ưu”.

### 19.1. Short-circuit khiến việc tách tạo danh sách có thể tốn hơn

So sánh:

```java
Optional<Order> firstPaid = orders.stream()
    .filter(Order::paid)
    .findFirst();
```

với:

```java
List<Order> allPaid = orders.stream()
    .filter(Order::paid)
    .toList();

Optional<Order> fromList = allPaid.stream()
    .findFirst();
```

Cách thứ hai **thu toàn bộ danh sách thỏa điều kiện trước**, có thể duyệt hết nguồn và cấp phát mảng mới. Nếu chỉ cần phần tử đầu, pipeline trực tiếp thường hợp lý hơn.

Tuy nhiên, nếu `allPaid` cần được tái sử dụng cho nhiều thao tác, việc materialize một lần có thể tốt hơn lặp cùng phép lọc nhiều lần. Quyết định dựa trên **nhu cầu thực** và kết quả đo lường.

## 20. `Optional`: kết quả tìm kiếm có thể vắng mặt

`findFirst` và `findAny` trả `Optional<T>` vì có thể không có phần tử.

```java
Optional<Order> selected = orders.stream()
    .filter(order -> order.totalVnd() > 1_000_000)
    .findFirst();
```

Đừng gọi `selected.get()` nếu chưa biết chắc có giá trị, vì khi rỗng sẽ ném `NoSuchElementException`.

### 20.1. Dùng `ifPresent` để xử lý kết quả

```java
selected.ifPresent(order ->
    System.out.println("Selected: " + order.id())
);
```

`ifPresent` nhận `Consumer<T>`, thường dùng tại ranh giới có tác dụng phụ. Nó không trả một giá trị biến đổi.

### 20.2. Dùng `map` để biến đổi giá trị

```java
Optional<String> selectedId = selected.map(Order::id);
```

Nếu `selected` rỗng, `selectedId` cũng rỗng; callback `Order::id` không chạy.

### 20.3. Mặc định và báo lỗi

```java
String idOrDefault = selected
    .map(Order::id)
    .orElse("NO_ORDER");

// Nếu nghiệp vụ bắt buộc phải tìm thấy:
Order required = orders.stream()
    .filter(Order::paid)
    .findFirst()
    .orElseThrow(
        () -> new IllegalStateException("No paid order")
    );
```

Dùng `orElseThrow` khi “không có” là **vi phạm hợp đồng của nơi gọi**. Nếu “không có” là một trạng thái bình thường, giữ Optional hoặc trả Result với lỗi có kiểu thay vì ném exception không cần thiết.

### 20.4. `orElse` có eager argument, `orElseGet` có lazy supplier

```java
String fallback = "MISSING";

String chosen = selected.map(Order::id)
    .orElse(fallback);

// Nếu việc tạo fallback tốn kém:
String chosenLazily = selected.map(Order::id)
    .orElseGet(() -> expensiveDefaultId());
```

`orElse(fallback)` nhận giá trị đã được tính trước khi gọi phương thức, còn `orElseGet(supplier)` chỉ gọi supplier khi Optional rỗng. Nếu không có nhu cầu tính mặc định phức tạp, `orElse` ngắn gọn và rõ ràng hơn.

## 21. Với primitive Stream, kết quả là `OptionalInt`, `OptionalLong` hoặc `OptionalDouble`

`IntStream`, `LongStream` và `DoubleStream` có các phiên bản `findFirst`/`findAny` trả về các Optional chuyên biệt.

```java
import java.util.OptionalInt;
import java.util.stream.IntStream;

OptionalInt firstOdd = IntStream.of(2, 4, 7, 9)
    .filter(n -> n % 2 != 0)
    .findFirst();

System.out.println(firstOdd.orElse(-1)); // 7
```

Không phải `Optional<Integer>`, vì stream primitive tránh nhiều trường hợp boxing. Với primitive Optional:

- `isPresent()` hoặc `isEmpty()` kiểm tra trạng thái.
- `orElse(int)` trả mặc định.
- `orElseThrow()` ném nếu không có giá trị.
- `getAsInt()` chỉ nên dùng khi đã kiểm tra chắc chắn có giá trị.

`IntStream.anyMatch`, `IntStream.allMatch` và `IntStream.noneMatch` vẫn trả `boolean`, tương tự Stream object.

## 22. Phần tử `null` và ngoại lệ khi tìm kiếm

`Optional<T>` không thể chứa `null`. Theo hợp đồng của Stream API, `findFirst` hoặc `findAny` **ném `NullPointerException` nếu phần tử được chọn là `null`**.

Ví dụ:

```java
import java.util.stream.Stream;

// Ví dụ cố ý gây lỗi:
// Stream.of((String) null).findFirst();
// Ném NullPointerException.
```

Để xử lý nguồn có thể chứa null, lọc trước:

```java
import java.util.Arrays;
import java.util.Objects;

List<String> names = Arrays.asList(null, "An", "Binh");

Optional<String> firstNonNull = names.stream()
    .filter(Objects::nonNull)
    .findFirst();

// Optional["An"]
```

Nhưng không phải lúc nào “bỏ null” cũng đúng nghiệp vụ. Nếu null biểu thị **lỗi dữ liệu**, nên kiểm tra và báo lỗi có cấu trúc, thay vì âm thầm loại bỏ rồi chọn một bản ghi khác.

### 22.1. Predicate có thể ném exception

```java
// Nếu order là null, Order::paid sẽ ném NullPointerException:
boolean anyPaid = orders.stream().anyMatch(Order::paid);
```

Với dữ liệu thực sự có thể chứa null, phải có chính sách:

```java
boolean anyPaidNonNull = orders.stream()
    .filter(Objects::nonNull)
    .anyMatch(Order::paid);
```

Nếu dữ liệu đầu vào là bất hợp lệ mà cần từ chối cả lô, việc lọc bỏ null là sai; dùng validation riêng có kết quả `Result`/lỗi.

### 22.2. Short-circuit không tự bắt exception

Nếu predicate của `allMatch` hoặc `anyMatch` ném exception trước khi trả kết quả, terminal operation có thể kết thúc bất thường. Nó không tự chuyển exception thành `false` hay `Optional.empty()`.

Tránh dùng ngoại lệ như một cách “dừng tìm kiếm” khi đã có các phép match/`find` tường minh. Exception là một **kênh thất bại khác** cần hợp đồng xử lý riêng.

## 23. Case study: kiểm tra lô đơn hàng theo quy tắc nghiệp vụ

Ta xét lô đơn có những yêu cầu khác nhau:

1. Có **ít nhất một** đơn đủ điều kiện xử lý?
2. **Tất cả** đơn trong lô có mã và số tiền hợp lệ?
3. Có **bất kỳ** đơn bị hủy nào trong lô hay không?
4. Đơn đủ điều kiện **đầu tiên theo thứ tự ưu tiên** là đơn nào?
5. Nếu chỉ cần một ví dụ để debug, lấy một đơn lỗi bất kỳ?

### 23.1. Định nghĩa predicate thuần

```java
static boolean eligible(Order order) {
    return order.paid()
        && !order.cancelled()
        && order.totalVnd() >= 0;
}

static boolean valid(Order order) {
    return order.id() != null
        && !order.id().isBlank()
        && order.totalVnd() >= 0;
}
```

Ví dụ giả định `Order` không null; nếu nguồn bên ngoài có thể đưa phần tử null, hãy xác thực ở ranh giới trước khi chạy các phép trên. Các hàm này chỉ dựa vào các field của Order record với thành phần primitive/String, không I/O.

### 23.2. Các câu hỏi được diễn tả trực tiếp

```java
boolean anyEligible = orders.stream()
    .anyMatch(o -> o.paid() && !o.cancelled()
        && o.totalVnd() >= 0);

boolean allValid = orders.stream()
    .allMatch(o -> o.id() != null
        && !o.id().isBlank() && o.totalVnd() >= 0);

boolean noCancelled = orders.stream()
    .noneMatch(Order::cancelled);

Optional<Order> firstEligible = orders.stream()
    .filter(o -> o.paid() && !o.cancelled()
        && o.totalVnd() >= 0)
    .findFirst();

Optional<Order> someCancelled = orders.stream()
    .filter(Order::cancelled)
    .findAny();
```

Với `orders` ở phần mở đầu:

| Câu hỏi | Kết quả |
| --- | --- |
| Có đơn đủ điều kiện không? | `true` |
| Tất cả có ID và tổng tiền hợp lệ? | `true` |
| Không có đơn bị hủy? | `false` |
| Đơn đủ điều kiện đầu tiên? | `O-02` |
| Một đơn bị hủy bất kỳ? | `O-03` trong dữ liệu mẫu |

Trong bài toán thật, cần phân biệt “hợp lệ để lập báo cáo” và “được phép thực hiện thanh toán”. Chỉ một điều kiện `anyMatch` trả true **không có nghĩa tất cả đơn trong lô hợp lệ**.

### 23.3. Sắp thứ tự ưu tiên có quy tắc rõ

Nếu ưu tiên đơn có tổng tiền cao nhất, cần xác định rõ thứ tự:

```java
import java.util.Comparator;

Comparator<Order> priority =
    Comparator.comparingLong(Order::totalVnd)
        .reversed()
        .thenComparing(Order::id);

Optional<Order> highestPriority = orders.stream()
    .filter(o -> o.paid() && !o.cancelled())
    .sorted(priority)
    .findFirst();

// O-04 theo dữ liệu mẫu.
```

Điều kiện `thenComparing(Order::id)` phá hòa một cách xác định khi cùng tổng tiền. Tuy nhiên `sorted` phải làm thêm công việc so với một nguồn đã có thứ tự đúng; nếu chỉ chọn cực trị, có thể dùng `min(priority)` với comparator tương ứng.

### 23.4. Vì sao short-circuit không thay thế validation toàn bộ?

```java
boolean hasValid = orders.stream()
    .anyMatch(StreamLesson::valid);
```

`hasValid == true` chỉ chứng minh **ít nhất một** đơn hợp lệ. Nó không chứng minh toàn bộ lô hợp lệ, không liệt kê lỗi và cũng không bảo vệ ràng buộc giữa các đơn.

Nếu yêu cầu “tất cả đơn hợp lệ và lô không rỗng”, hãy viết:

```java
boolean acceptableBatch =
    !orders.isEmpty()
    && orders.stream().allMatch(StreamLesson::valid);
```

Nếu cần **tất cả nguyên nhân lỗi**, các phép `match` không phù hợp vì chúng trả boolean và có thể dừng sớm. Hãy xây một bước validation trả lỗi có cấu trúc theo từng phần tử, có thể dùng `map`/`collect`, `Result` hoặc một mô hình Validation tích lũy.

## 24. Khi nào `anyMatch` chưa đủ cho nghiệp vụ bảo mật?

Một ví dụ dễ sai:

```java
boolean someoneIsAuthorized = users.stream()
    .anyMatch(user -> user.canAccess(resource));
```

Điều này đúng nếu chính sách là **chỉ cần tồn tại một người được ủy quyền**. Nhưng nếu yêu cầu là “người dùng hiện tại có quyền”, việc bất kỳ một người nào có quyền **không nói gì** về người đang gửi yêu cầu.

Tương tự, `allMatch` không tự thay thế kiểm tra một điều kiện ở mức lô:

- Mỗi giao dịch có số tiền hợp lệ không?
- Tổng các giao dịch có vượt hạn mức chung không?
- Các giao dịch có trùng ID hoặc phụ thuộc thứ tự không?

`allMatch` chỉ kiểm tra predicate trên **từng phần tử**. Các ràng buộc như **tổng**, **duy nhất**, **quan hệ giữa các phần tử** cần phép tổng hợp hoặc mô hình trạng thái khác.

**Quy tắc thiết kế:** Chọn match dựa vào câu hỏi logic thật sự, không chỉ vì nó ngắn hoặc có thể dừng sớm.

## 25. `findFirst` trên dữ liệu đã sort so với `min`/`max`

Xét yêu cầu chọn bản ghi có thời gian sớm nhất.

Cách A: sort toàn bộ rồi lấy đầu:

```java
Optional<Event> earliestBySort = events.stream()
    .sorted(
        java.util.Comparator
            .comparingLong(Event::createdAtEpochMillis)
            .thenComparing(Event::id)
    )
    .findFirst();
```

Cách B: tìm cực trị:

```java
Optional<Event> earliestByMin = events.stream()
    .min(
        java.util.Comparator
            .comparingLong(Event::createdAtEpochMillis)
            .thenComparing(Event::id)
    );
```

Với comparator xác định cùng một thứ tự toàn phần cho dữ liệu mẫu, hai cách chọn cùng giá trị. Nhưng:

- `sorted` phải tạo thứ tự cho các phần tử rồi mới lấy đầu.
- `min` chỉ cần duy trì cực trị khi duyệt, thường ít cấp phát hơn.
- `min` vẫn phải xét toàn bộ nguồn hữu hạn để đảm bảo phần tử nhỏ nhất, không thể kết thúc sớm chỉ vì đã thấy một giá trị “khá nhỏ”.
- Nếu comparator cho kết quả bằng nhau cho nhiều phần tử, chính sách **phá hòa** ảnh hưởng việc xác định bản ghi nào được chọn. Không nên mặc định `min` và `sorted().findFirst()` luôn cùng identity khi có các phần tử bằng nhau theo comparator.

### 25.1. Khi nguồn đã được sắp xếp và có hợp đồng thứ tự

Nếu repository hoặc API bảo đảm kết quả theo thời gian tăng dần, `findFirst` là chính xác và có thể rất hiệu quả:

```java
Optional<Event> earliest =
    eventsAlreadySortedByTime.stream().findFirst();
```

Nhưng tên biến `eventsAlreadySortedByTime` không tự chứng minh nguồn thật sự đã sort; bảo đảm phải đến từ **hợp đồng dữ liệu** và được kiểm thử ở ranh giới.

## 26. Hiệu năng: có thể nhanh hơn, nhưng đừng đoán

Một phép tính có thể nhanh hay chậm tùy:

- Vị trí của phần tử phù hợp đầu tiên.
- Mức độ chọn lọc của predicate.
- Chi phí `filter`/`map` trước terminal operation.
- Nguồn có encounter order hay không.
- Có `sorted`, `distinct`, `skip` hoặc thao tác stateful không.
- Chạy tuần tự hay song song, overhead chia việc và đồng bộ.
- Khả năng tối ưu của JVM/JIT và cấu trúc nguồn.

Ví dụ trực giác:

```text
Nguồn 1.000.000 phần tử

anyMatch(p):
  p đúng ngay ở phần tử thứ 2
  → có cơ hội dừng rất sớm.

allMatch(p):
  p đúng trên mọi phần tử
  → thường phải xét hết nguồn hữu hạn.

sorted().findFirst():
  → phải xác định phần tử đầu sau sắp xếp,
    không thể chỉ lấy phần tử nguồn đầu tiên.
```

Những nhận định này không đồng nghĩa một cam kết về thời gian chạy cụ thể.

### 26.1. Độ phức tạp trực giác

Với pipeline tuần tự, nguồn hữu hạn có `n` phần tử, predicate chi phí trung bình `O(1)`:

- `findFirst` trên nguồn có phần tử đầu ngay: thường `O(1)` công việc để lấy đầu.
- `anyMatch`, `allMatch`, `noneMatch`: trường hợp xấu nhất `O(n)`, có thể kết thúc trước.
- `filter(p).findFirst()`: trường hợp xấu nhất `O(n)` khi không có phần tử đạt.
- `sorted().findFirst()`: sắp xếp tổng quát thường `O(n log n)` thời gian và bộ nhớ phụ tương ứng, không phải `O(1)`.
- `min(comparator)`: thông thường `O(n)` thời gian, giữ ứng viên cực trị thay vì sắp toàn bộ.

Đây là ước lượng **mô hình thuật toán**, không là bảo đảm hiệu năng của từng Stream implementation. Benchmark thực tế nên xem kích thước dữ liệu, JIT warm-up, độ chọn lọc, overhead của parallel và phân bổ bộ nhớ.

### 26.2. Không mặc định parallel luôn nhanh

Với vài chục phần tử và predicate nhẹ như `n > 0`, chi phí chia tác vụ có thể lớn hơn phần việc được tiết kiệm. Với predicate CPU-bound nặng và nguồn chia được hiệu quả, parallel có thể hữu ích.

Nếu nguồn từ database/network, cách tối ưu tốt nhất thường là **đẩy điều kiện tìm kiếm xuống nguồn** (ví dụ truy vấn có chỉ mục, giới hạn bản ghi), chứ không phải tải toàn bộ dữ liệu vào bộ nhớ rồi đổi `stream()` thành `parallelStream()`.

## 27. Không kiểm soát hiệu ứng bằng `peek` hoặc side effect trong predicate

Một lỗi thiết kế thường gặp:

```java
boolean found = orders.stream()
    .peek(order -> audit(order.id()))
    .anyMatch(Order::paid);
```

Nếu `anyMatch` dừng sớm, nhiều phần tử không bao giờ tới `peek`. Trong các pipeline khác, Stream còn có thể tối ưu làm callback của một số intermediate operation không được thực thi. Vì vậy **không dùng `peek` để bảo đảm đã audit mọi phần tử**, cũng không dùng nó làm ranh giới bắt buộc cho I/O.

Cách tốt hơn tùy yêu cầu:

- Nếu cần audit **quyết định cuối**: tính kết quả bằng hàm thuần, sau đó log một sự kiện mô tả quyết định.
- Nếu cần audit **mọi bản ghi nguồn**: tách một giai đoạn xử lý đầy đủ với hợp đồng hiệu ứng và lỗi rõ ràng.
- Nếu cần audit **bản ghi được chọn**: sau `findFirst`, dùng `Optional.ifPresent` để thực hiện một action trên chính giá trị đã chọn; việc ghi action thành công hay thất bại vẫn cần xử lý riêng.

```java
Optional<Order> chosen = orders.stream()
    .filter(Order::paid)
    .findFirst();

chosen.ifPresent(order ->
    System.out.println("Selected: " + order.id())
);
```

`Optional.ifPresent` không biến phần in thành hàm thuần, nhưng **tách rõ lựa chọn dữ liệu và hành động**.

## 28. Stream từ file hoặc repository: phải quan tâm tài nguyên

Nguồn Stream không phải lúc nào cũng là một `List` trong bộ nhớ. Một số stream như `Files.lines(path)` giữ tài nguyên I/O cần đóng.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static boolean fileContainsKeyword(
    Path path,
    String keyword
) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.anyMatch(line -> line.contains(keyword));
    }
}
```

`anyMatch` có thể dừng sớm khi gặp dòng chứa từ khóa, nhưng **vẫn phải đóng stream** để trả tài nguyên về hệ thống. `try-with-resources` xử lý điều này ngay cả khi terminal operation kết thúc sớm hoặc có exception.

### 28.1. Ranh giới I/O và exception

`Files.lines` có thể ném `IOException` khi mở file; lỗi đọc trong quá trình tiêu thụ có thể được bọc trong `UncheckedIOException`. Tên API `anyMatch` không tự bắt hoặc chuyển những lỗi này thành `false`.

Vì vậy, hàm `fileContainsKeyword` là **hàm có I/O**, không phải pure function chỉ từ `Path` và `String` đến boolean. Nếu hệ thống cần lỗi có kiểu, đặt adapter chuyển exception thành `Result<Boolean, FileError>` ở ranh giới phù hợp.

### 28.2. Đừng chỉ mở stream rồi bỏ quên đóng

Với stream giữ file, socket hoặc cursor database, short-circuit không thay thế việc đóng tài nguyên. Nếu nguồn có vòng đời đặc biệt, hãy theo đúng hợp đồng của API cung cấp stream.

## 29. Khi cần lấy nhiều phần tử hoặc báo tất cả lỗi, chọn công cụ khác

Không phải câu hỏi nào cũng nên được ép vào `findFirst` hoặc `match`.

| Mục tiêu | Công cụ thường phù hợp |
| --- | --- |
| Lấy **một** phần tử đầu tiên đúng thứ tự | `filter(...).findFirst()` |
| Lấy **một** phần tử bất kỳ | `filter(...).findAny()` |
| Hỏi có tồn tại không | `anyMatch(p)` |
| Hỏi mọi phần tử đạt không | `allMatch(p)` |
| Hỏi không có phần tử bị cấm | `noneMatch(p)` |
| Lấy **N phần tử đầu** từ pipeline | `limit(n).toList()` |
| Tìm phần tử nhỏ nhất/lớn nhất | `min` / `max` |
| Thu **tất cả phần tử** thỏa điều kiện | `filter(...).toList()` |
| Thu **tất cả lỗi validation** | `map`/`collect` hoặc Validation/Result có chính sách tích lũy |
| Phân nhóm hoặc tính tổng | `collect`, `groupingBy`, `reduce` |
| Thực hiện hành động trên từng phần tử | `forEach` tại ranh giới hiệu ứng, với hợp đồng thứ tự/đồng thời rõ |

Dù `allMatch` có thể xác định “có lỗi hay không”, nó chỉ trả boolean. Nếu UI cần chỉ ra **năm dòng lỗi khác nhau**, một phép validation thu mọi lỗi sẽ phù hợp hơn, dù phải xét nhiều phần tử.

## 30. Kiểm thử các tính chất đúng, không kiểm thử chi tiết thực thi

### 30.1. Kiểm thử kết quả của `findFirst`

```java
import java.util.List;
import java.util.Optional;

List<Integer> xs = List.of(4, 7, 8, 9);

boolean testFirst = xs.stream()
    .filter(n -> n > 6)
    .findFirst()
    .equals(Optional.of(7));

// true
```

### 30.2. Kiểm thử `findAny` bằng thuộc tính thành viên

```java
List<Integer> xs = List.of(4, 7, 8, 9);

Optional<Integer> result = xs.parallelStream()
    .filter(n -> n > 6)
    .findAny();

boolean isValid =
    result.isPresent()
    && xs.contains(result.orElseThrow())
    && result.orElseThrow() > 6;

// true
```

Không nên assert kết quả luôn là `7`. Một test dựa vào phần tử cố định sẽ vi phạm hợp đồng của `findAny`.

### 30.3. Kiểm thử ba phép match trên rỗng và không rỗng

```java
List<Integer> empty = List.of();

boolean a = empty.stream().anyMatch(n -> n > 0);  // false
boolean b = empty.stream().allMatch(n -> n > 0);  // true
boolean c = empty.stream().noneMatch(n -> n > 0); // true

List<Integer> values = List.of(2, 4, 7);

boolean d = values.stream().anyMatch(n -> n % 2 != 0);  // true
boolean e = values.stream().allMatch(n -> n > 0);      // true
boolean f = values.stream().noneMatch(n -> n < 0);     // true
```

### 30.4. Kiểm thử không sửa nguồn

```java
List<Integer> input = new java.util.ArrayList<>(
    List.of(1, 2, 3)
);

List<Integer> before = List.copyOf(input);

boolean found = input.stream().anyMatch(n -> n == 2);

// Đối chiếu input.equals(before) == true.
// Không giả định find* hoặc match được phép sửa input.
```

### 30.5. Kiểm thử kết thúc sớm thế nào cho hợp lý?

Có thể quan sát bằng counter **trong một test tuần tự đơn giản** để học cơ chế, nhưng không biến số lần gọi predicate thành contract của mọi pipeline.

```java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

boolean result = List.of(1, 3, 5, 8, 10)
    .stream()
    .anyMatch(n -> {
        calls.incrementAndGet();
        return n % 2 == 0;
    });

// Trong pipeline tuần tự đơn giản, thường thấy calls == 4.
// Không dùng test này để khẳng định cùng con số cho parallel.
```

Bởi callback test có tác dụng phụ, đây **chỉ là công cụ quan sát**, không phải mẫu code nên áp dụng vào functional core. Test thiết kế phần mềm nên tập trung vào **boolean/Optional trả về, thứ tự khi API cam kết và bất biến đầu vào**.

## 31. Những nhầm lẫn phổ biến cần tránh

### Nhầm 1 — `findAny` luôn trả phần tử đầu trong Stream tuần tự

Một số lần thử có thể cho kết quả như `findFirst`, nhưng API không cam kết chọn phần tử đầu. Đừng đưa “cách JDK hiện tại tình cờ chạy” thành quy tắc nghiệp vụ.

### Nhầm 2 — `parallel().findFirst()` có thể tùy ý trả phần tử được worker tìm thấy trước

Với Stream có encounter order, `findFirst` phải giữ phần tử đầu theo thứ tự, kể cả khi xử lý song song.

### Nhầm 3 — `allMatch` trên Stream rỗng là false

Không đúng. `allMatch` và `noneMatch` đều true trên Stream rỗng; `anyMatch` là false.

### Nhầm 4 — Short-circuit có nghĩa chỉ gọi predicate đúng số lần tối thiểu

Không có cam kết chung này, đặc biệt với parallel stream. Hãy giữ predicate không có hiệu ứng để không phụ thuộc lịch đánh giá.

### Nhầm 5 — `sorted().findFirst()` luôn tiết kiệm đọc dữ liệu

`sorted` cần xác định thứ tự toàn bộ nguồn hữu hạn, nên có thể làm mất cơ hội dừng sớm ở upstream.

### Nhầm 6 — `findFirst` luôn có nghĩa “sớm nhất theo thời gian”

“Đầu tiên” là theo **encounter order**, không phải ý nghĩa thời gian. Muốn sớm nhất theo timestamp cần hợp đồng sort hoặc `min` với comparator rõ.

### Nhầm 7 — `Optional.empty` giống một lỗi mạng

`Optional.empty` chỉ nói **không có phần tử** trong pipeline. Nó không mô tả nguồn đọc thất bại hay predicate ném exception. Đừng gộp các trạng thái lỗi thành vắng mặt nếu nghiệp vụ cần nguyên nhân.

### Nhầm 8 — `anyMatch` đủ để chứng minh cả lô hợp lệ

`anyMatch` chỉ kiểm tra tồn tại; muốn mọi phần tử đạt thì dùng `allMatch` và xem xét trường hợp rỗng. Muốn liệt kê mọi lỗi thì cần thuật toán khác.

### Nhầm 9 — `peek` ghi nhật ký cho mọi phần tử trước khi `findFirst` chạy

Không. Short-circuit có thể khiến nhiều phần tử không bao giờ qua `peek`.

### Nhầm 10 — Stream vô hạn luôn an toàn khi có `findFirst`/`anyMatch`

Nếu không có phần tử phù hợp hoặc có thao tác như `sorted` trên upstream vô hạn, pipeline vẫn có thể không kết thúc.

### Nhầm 11 — `findAny` là chọn ngẫu nhiên công bằng

Không. Nó chọn một phần tử bất kỳ theo lịch thực thi, không phải thuật toán lấy mẫu ngẫu nhiên có phân phối xác định.

### Nhầm 12 — `Optional` chứa được phần tử `null`

`findFirst`/`findAny` có thể ném `NullPointerException` nếu phần tử được chọn null. Cần chuẩn hóa dữ liệu hoặc có chính sách null rõ ràng.

## 32. Bài tập thực hành có định hướng

### Bài 1 — Dự đoán `findFirst` và `findAny`

Cho:

```java
List<String> xs = List.of("A", "B", "C");

var a = xs.stream().findFirst();
var b = xs.parallelStream().findFirst();
var c = xs.parallelStream().findAny();
```

Hỏi kết quả nào bắt buộc là `"A"` và kết quả nào không cam kết? Vì sao?

**Định hướng:** `a` và `b` phải chọn `"A"` do encounter order; `c` có thể chọn bất kỳ phần tử nào.

### Bài 2 — `anyMatch`, `allMatch`, `noneMatch`

Cho:

```java
List<Integer> values = List.of(2, 4, 6, 9);
```

Dự đoán:

```java
values.stream().anyMatch(n -> n % 2 != 0);
values.stream().allMatch(n -> n > 0);
values.stream().noneMatch(n -> n < 0);
```

**Đáp án:** `true`, `true`, `true`.

### Bài 3 — Ba phép match trên danh sách rỗng

Cho `List<Integer> empty = List.of()`, dự đoán cả ba phép match với predicate `n -> n > 0`. Sau đó thêm yêu cầu “danh sách phải có ít nhất một phần tử” vào phép kiểm tra tất cả.

### Bài 4 — Vì sao `filter(...).findAny().isPresent()` có thể thay bằng `anyMatch`?

Viết lại cách kiểm tra có đơn đã thanh toán bằng `anyMatch`. Nêu tình huống vẫn cần `findAny` hoặc `findFirst` thay vì boolean.

### Bài 5 — `sorted` thay đổi ý nghĩa “đầu tiên”

Với `List.of(8, 3, 10, 2)`:

1. `stream().findFirst()` trả gì?
2. `stream().sorted().findFirst()` trả gì?
3. `stream().min(Integer::compareTo)` trả gì?
4. Vì sao hai phép cuối vẫn phải xét nguồn để biết cực trị?

### Bài 6 — Nguồn vô hạn

Dùng `IntStream.iterate(0,n -> n+1)`. Viết một phép `anyMatch` tìm số `10` rồi giải thích vì sao nó có thể kết thúc. Sau đó xét `IntStream.generate(() -> 1).noneMatch(n -> n == 2)`: nguồn vô hạn chỉ tạo số `1`, nên không bao giờ xuất hiện bằng chứng để `noneMatch` trả `false`, cũng không có điểm kết thúc nguồn để trả `true`. Không chạy ví dụ thứ hai trong chương trình thực tế.

### Bài 7 — `takeWhile` và `filter`

Cho `List.of(1,2,0,3,4)`. So sánh:

```java
xs.stream().takeWhile(n -> n > 0).toList();
xs.stream().filter(n -> n > 0).toList();
```

**Định hướng:** `takeWhile` trả `[1,2]`; `filter` trả `[1,2,3,4]`.

### Bài 8 — Xử lý null đúng hợp đồng

Tạo một danh sách có `null`. Cho biết `findFirst` có thể ném exception trong trường hợp nào. Thiết kế hai chính sách khác nhau: bỏ qua null để tìm giá trị đầu, hoặc từ chối cả lô khi thấy null. Đừng trộn hai chính sách.

### Bài 9 — Kết quả của `findAny` không ổn định

Viết test cho `parallelStream().filter(p).findAny()` sao cho kiểm tra:

- Có kết quả khi tồn tại phần tử phù hợp.
- Kết quả thuộc nguồn.
- Kết quả thỏa predicate.

Không assert chính xác phần tử được chọn.

### Bài 10 — Dùng `Optional` đúng cách

Từ `orders.stream().filter(...).findFirst()`, hãy:

1. Lấy ID dạng `Optional<String>`.
2. Dùng `orElse("NO_ORDER")` để có giá trị mặc định.
3. Dùng `ifPresent` để in ID khi tìm thấy.
4. Giải thích khi nào `orElseThrow` phù hợp.

### Bài 11 — Đừng ghi audit trong predicate

Một đoạn code dùng `anyMatch` với predicate vừa tính điều kiện, vừa gửi event audit. Hãy refactor để phần quyết định được tính thuần; event audit được gửi sau terminal operation theo một hợp đồng có lỗi và thời điểm rõ.

### Bài 12 — Lấy đơn ưu tiên cao nhất

Mỗi Order có `totalVnd` và `id`. Thiết kế comparator xếp tổng tiền giảm dần, ID tăng dần. So sánh `sorted(comparator).findFirst()` với `min(comparator)` theo ý nghĩa và chi phí.

### Bài 13 — `allMatch` không kiểm tra được ràng buộc toàn lô

Một lô có ba giao dịch số tiền dương, nhưng **tổng** vượt hạn mức. Vì sao `allMatch(tx -> tx.amount() > 0)` không phát hiện? Viết bước tổng hợp riêng với kiểm tra tràn số và hạn mức.

### Bài 14 — Xử lý nguồn tài nguyên

Viết `fileContainsKeyword(Path,String)` với `Files.lines`, `anyMatch` và `try-with-resources`. Nêu vì sao vẫn phải đóng Stream ngay cả khi dừng sớm; phân biệt kết quả false với lỗi đọc file.

### Bài 15 — Đánh giá chi phí

Một danh sách có 10 triệu phần tử, chỉ 1% thỏa predicate rất nặng. So sánh tuần tự/parallel, `findFirst`/`findAny` và ảnh hưởng của thứ tự nguồn. Không cần đoán kết quả benchmark; hãy nêu **các đại lượng cần đo** và những điều kiện khiến lựa chọn có thể thay đổi.

### Bài 16 — API phù hợp với câu hỏi

Với các yêu cầu sau, chọn một trong `findFirst`, `findAny`, `anyMatch`, `allMatch`, `noneMatch`, `min` hoặc một phép thu thập khác:

- Có người dùng bị khóa không?
- Tất cả dòng CSV đã hợp lệ không?
- Lấy một dòng sai bất kỳ để minh họa.
- Lấy lỗi xuất hiện sớm nhất theo số dòng.
- Có trạng thái cấm nào không?
- Lấy bản ghi có thời điểm tạo nhỏ nhất.
- Thu **tất cả** lỗi để hiển thị cùng lúc.

## 33. Câu hỏi tự đánh giá

1. `findFirst` trả kiểu gì và tại sao có Optional?
2. `findAny` có cam kết trả phần tử đầu tiên trên Stream tuần tự không?
3. Encounter order được quyết định bởi nguồn hay do tên `findFirst`?
4. Với List có thứ tự, `parallelStream().findFirst()` phải bảo toàn điều gì?
5. Vì sao `findAny` có thể phù hợp hơn khi không cần thứ tự trong parallel?
6. `anyMatch` trả true trong điều kiện logic nào?
7. `allMatch` trả false ngay khi gặp trường hợp nào?
8. `noneMatch` trả false ngay khi gặp trường hợp nào?
9. Kết quả ba phép match với Stream rỗng là gì?
10. Vì sao `allMatch` trên danh sách rỗng có thể sai với chính sách nghiệp vụ “phải có thành viên”?
11. `filter(...).findAny().isPresent()` khác `anyMatch(...)` ở loại kết quả nào?
12. Short-circuit có bảo đảm đúng số lần predicate được gọi không?
13. Vì sao predicate có side effect khiến song song hóa và refactor rủi ro?
14. `limit`, `takeWhile` và `findFirst` khác nhau về kiểu thao tác nào?
15. `takeWhile` có cùng kết quả với `filter` trong mọi trường hợp không?
16. Vì sao `sorted().findFirst()` không bảo đảm dừng sớm ở upstream?
17. Stream vô hạn trong trường hợp nào có thể kết thúc nhờ `anyMatch`?
18. Khi nào Stream vô hạn với `allMatch` có thể không kết thúc?
19. `min` có phải short-circuit terminal operation không?
20. Tại sao chọn “sớm nhất theo timestamp” cần comparator/hợp đồng order?
21. `OptionalInt` khác `Optional<Integer>` trong tình huống nào?
22. `findFirst` gặp phần tử `null` được chọn có thể làm gì?
23. `orElse` và `orElseGet` khác nhau ở thời điểm tính giá trị mặc định?
24. Vì sao `Files.lines` phải được đóng dù `anyMatch` đã dừng sớm?
25. Vì sao `anyMatch` không thay thế một hệ thống kiểm tra lỗi tất cả phần tử?
26. `findAny` có phải một phép lấy mẫu random công bằng không?
27. Vì sao không nên assert phần tử chính xác của `findAny` trong test?
28. Khi nào nên dùng `forEach` thay các phép match?
29. Luật `noneMatch(p) = !anyMatch(p)` cần giả định gì về predicate?
30. Điều kiện nào khiến chi phí parallel Stream lớn hơn lợi ích short-circuit?

## 34. Kết luận: kết thúc sớm đúng với câu hỏi, không phải hiệu ứng

Tóm tắt năm phép toán:

```text
findFirst()   → Optional<T> : chọn phần tử đầu theo encounter order
findAny()     → Optional<T> : chọn phần tử bất kỳ
anyMatch(p)   → boolean     : tồn tại phần tử thỏa p
allMatch(p)   → boolean     : mọi phần tử đều thỏa p
noneMatch(p)  → boolean     : không phần tử nào thỏa p
```

Chúng là **short-circuiting terminal operations**: trong những trường hợp thích hợp, kết quả có thể được xác định trước khi đánh giá mọi phần tử. Nhưng kết thúc sớm **không bảo đảm** lượng công việc tối thiểu trong Stream song song, không bảo đảm hủy các side effect đã khởi động, và không cứu được pipeline có thao tác như `sorted` trên nguồn vô hạn.

Khi áp dụng Functional Programming vào Java Stream, hãy **diễn đạt đúng câu hỏi logic**, tôn trọng encounter order, giữ predicate thuần và định nghĩa rõ chính sách thiếu dữ liệu qua `Optional`. Nếu cần kiểm tra cả lô hoặc thu mọi lỗi, hãy dùng một phép xử lý đầy đủ có hợp đồng tương ứng. Nếu cần sớm nhất/nhỏ nhất theo nghiệp vụ, hãy nêu comparator hoặc bảo đảm thứ tự của nguồn thay vì dựa vào một phần tử “đầu tiên” không có nghĩa ổn định.

**Năng lực quan trọng nhất:** biết khi nào có thể ngừng tính toán mà vẫn có câu trả lời đúng — và biết điều gì **không** được suy ra từ việc một pipeline có khả năng dừng sớm.
