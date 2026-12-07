# Giữ thứ tự, thay đổi thứ tự và ảnh hưởng đến ý nghĩa kết quả

Hãy tưởng tượng hệ thống nhận sáu sự kiện từ các đơn hàng. Sự kiện **SHIPPED** đến trước sự kiện **CREATED** vì mạng gửi lại bản tin cũ. Một sự kiện **PAID** bị gửi hai lần. Nếu ứng dụng lấy “phần tử cuối danh sách” làm trạng thái mới nhất, hoặc gọi `distinct` rồi `limit` mà không suy nghĩ, nó có thể tạo báo cáo sai.

Trong lập trình hàm, các phép biến đổi tập hợp như `map`, `filter`, `flatMap`, `distinct`, `sorted`, `groupBy`, `fold` hay `reduce` được kết nối thành pipeline dễ đọc. Nhưng mỗi phép biến đổi có **hợp đồng thứ tự** riêng: một số bảo toàn thứ tự đầu vào; một số chủ động tạo thứ tự mới; một số chỉ bảo toàn thứ tự trong những điều kiện nhất định; một số trả cấu trúc **không có cam kết thứ tự**.

**Thứ tự không chỉ là chuyện trình bày đẹp.** Nó có thể quyết định:

- Bản ghi nào được chọn làm “đầu tiên”, “cuối cùng” hoặc “mới nhất”.
- Kết quả của `limit(10)` và phân trang.
- Nội dung một chuỗi ghép, lịch sử audit hoặc hàng đợi xử lý.
- Phần tử được giữ khi loại trùng.
- Độ tái lập của kết quả khi chạy song song.
- Lỗi nào được phát hiện đầu tiên trong một chuỗi xử lý fail-fast.

Bài thuộc chương **Biến đổi tập hợp** của module **`FUNCTIONAL_PROGRAMMING`**. Nó mở rộng tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao và hợp thành sang câu hỏi: **pipeline biến đổi giá trị nào, theo thứ tự nào, và kết quả có còn giữ nguyên ý nghĩa nghiệp vụ không?** Ví dụ dùng **Java 17**, đồng thời liên hệ với luật đại số, hiệu ứng, Functor/Monad và đánh đổi giữa khả năng đọc với hiệu năng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **encounter order**, **iteration order**, **sort order**, **thứ tự thời gian nghiệp vụ** và **thứ tự thực thi**.
- Xác định hợp đồng thứ tự của `List`, `LinkedHashSet`, `HashSet`, `TreeSet`, `LinkedHashMap` và `TreeMap` trong Java 17.
- Giải thích `Stream.map`, `filter` và `flatMap` bảo toàn thứ tự khi nào; `sorted` chủ động tạo thứ tự mới ra sao.
- Phân biệt `distinct` theo `equals/hashCode` với loại trùng theo khóa nghiệp vụ; hiểu khi nào giữ bản ghi xuất hiện đầu tiên.
- Suy luận về **thứ tự của các phép toán**: `sorted().limit(n)` khác `limit(n).sorted()`; `distinct().limit(n)` có thể khác `limit(n).distinct()`.
- Biết lúc nào cần `findFirst`, `findAny`, `forEachOrdered`, `anyMatch` hoặc một vòng lặp có điều kiện dừng.
- Giải thích `unordered()` là **nới ràng buộc thứ tự** chứ không phải một phép xáo trộn ngẫu nhiên.
- Lựa chọn collector đúng khi yêu cầu **thứ tự khóa**, **thứ tự phần tử trong nhóm**, **duy nhất theo khóa** hoặc **cấu trúc bất biến**.
- Sử dụng comparator có **tie-breaker** để tạo thứ tự xác định; nhận diện vấn đề sort stability và comparator trả 0 cho những phần tử khác nhau.
- Phân biệt “sự kiện tới cuối cùng” với “sự kiện có thời gian nghiệp vụ mới nhất”.
- Hiểu vì sao tính **kết hợp** của reduce không đồng nghĩa **giao hoán**, và vì sao thứ tự ảnh hưởng đến string concatenation, floating-point và chính sách chọn bản ghi.
- Thiết kế pipeline **thuần, có thứ tự và kiểm thử được** bằng Java 17.
- Viết JUnit 5 kiểm tra bản ghi được giữ khi loại trùng, tie-break, group order, top-N, ordered parallel stream và các trường hợp biên.
- Đánh giá khi nào duy trì thứ tự làm tăng chi phí parallel stream, và khi nào không được đánh đổi tính đúng lấy throughput.

## 2. Trước tiên phải định nghĩa “thứ tự” nào

Trong một pipeline, cùng từ “thứ tự” có thể chỉ nhiều điều khác nhau.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Encounter order** | Dòng giá trị được nguồn Stream cung cấp theo thứ tự nào? | Danh sách `[A,B,C]` |
| **Iteration order** | Khi duyệt một collection, các phần tử được trả theo thứ tự nào? | `LinkedHashSet` theo thứ tự thêm |
| **Sort order** | Quy tắc comparator đặt các phần tử ra sao? | Giá tăng dần, rồi SKU |
| **Event time** | Sự kiện thực sự xảy ra lúc nào? | `occurredAt` của bản tin |
| **Arrival/ingestion order** | Hệ thống nhận bản tin thứ mấy? | `sourceIndex` hoặc sequence log |
| **Execution order** | Callback ở các thread được chạy khi nào? | `parallelStream()` |
| **Output order** | Kết quả được trình bày/xuất ra theo thứ tự nào? | Danh sách dòng hóa đơn |

Chúng không thể thay thế cho nhau.

### 2.1. Encounter order là thuộc tính của nguồn và pipeline

Ví dụ:

```java
List<String> source =
        List.of("B", "A", "C");

List<String> output = source.stream()
        .map(String::toLowerCase)
        .toList();

// [b, a, c]
```

Một `List` có thứ tự vị trí nên Stream từ nó có **encounter order**. `map` biến đổi từng phần tử, không chủ động đổi vị trí của chúng trong kết quả này.

Ngược lại, Stream tạo từ một `HashSet` không có bảo đảm encounter order cố định. Không nên lấy một lần in ra từ `HashSet` rồi ghi nó thành hợp đồng của hệ thống.

### 2.2. Thứ tự thời gian không tự bằng thứ tự xuất hiện

Giả sử hệ thống nhận:

```text
Arrival 0: PACKED   lúc 10:03
Arrival 1: SHIPPED  lúc 10:04
Arrival 2: CREATED  lúc 10:01
```

Phần tử cuối theo **arrival order** là `CREATED`, nhưng trạng thái mới nhất theo **event time** là `SHIPPED`. Muốn tìm “mới nhất” phải làm rõ:

- Mới nhất theo **thời gian xảy ra**?
- Mới nhất theo **thứ tự được hệ thống ghi nhận**?
- Mới nhất theo **sequence do nguồn có thẩm quyền phát hành**?
- Khi cùng timestamp, có một **tie-breaker tin cậy** không?

Một phép `sorted` với comparator đúng có thể giải quyết **một** ý nghĩa đã chọn, không thể tự quyết định ý nghĩa nghiệp vụ.

### 2.3. Thứ tự thực thi không nhất thiết bằng thứ tự kết quả

Trong Stream song song, callback có thể chạy trên nhiều thread và hoàn thành không theo encounter order. Tuy nhiên, một số terminal operation vẫn có hợp đồng bảo toàn thứ tự kết quả đối với nguồn ordered.

Ví dụ `stream().parallel().map(f).toList()` trên một `List` có encounter order phải giữ **vị trí kết quả theo encounter order**, nếu mapper thuần, dù thời điểm chạy `f` trên từng phần tử có thể khác nhau.

Không dùng `println` bên trong `map` để kết luận về thứ tự của `toList()`: bạn đang quan sát **thứ tự hiệu ứng**, không phải chỉ thứ tự giá trị đầu ra.

## 3. Các collection Java 17 bảo đảm gì?

| Collection / nguồn | Hợp đồng thứ tự đáng chú ý |
| --- | --- |
| `ArrayList`, `List.of(...)` | Có thứ tự vị trí theo index |
| `LinkedList` | Có thứ tự vị trí; truy cập `get(i)` có đặc tính chi phí khác ArrayList |
| `LinkedHashSet` | Theo thứ tự chèn vào (insertion order) |
| `HashSet` | **Không bảo đảm** iteration order |
| `TreeSet` | Có thứ tự theo comparator hoặc natural ordering |
| `LinkedHashMap` | Mặc định theo thứ tự chèn; có thể cấu hình access-order khi xây instance |
| `HashMap` | **Không bảo đảm** iteration order |
| `TreeMap` | Có thứ tự khóa theo comparator hoặc natural ordering |
| `Map.of(...)`, `Set.of(...)` | **Không bảo đảm** iteration order |
| `List.copyOf(...)` | Giữ vị trí list, trả list không sửa được |
| `Set.copyOf(...)`, `Map.copyOf(...)` | Trả cấu trúc không sửa được, **không bảo đảm** thứ tự chèn của nguồn |
| `Stream.toList()` | Trả list không sửa được, thứ tự phần tử theo encounter order **nếu stream có encounter order** |
| `Collectors.toList()` | Thu các phần tử thành List; không hứa implementation hoặc tính mutable cụ thể |
| `Collectors.toSet()` | Không hứa kiểu Set hoặc thứ tự iteration |

### 3.1. `HashSet` không phải “tạo thứ tự ngẫu nhiên”

`HashSet` không có hợp đồng thứ tự. Trong một lần chạy cụ thể, bạn có thể nhìn thấy cùng một thứ tự lặp lại nhiều lần; điều đó **không biến nó thành thứ tự có bảo đảm**.

Đừng viết test:

```java
assertEquals(
        List.of("A", "B", "C"),
        new ArrayList<>(hashSet)
);
```

nếu requirement thực sự chỉ là **tập phần tử**. Nếu requirement cần A-B-C, hãy dùng nguồn có thứ tự hoặc sort theo comparator rõ ràng.

### 3.2. `LinkedHashSet` giữ lần xuất hiện đầu tiên theo thứ tự thêm

```java
var seen = new java.util.LinkedHashSet<String>();

seen.add("B");
seen.add("A");
seen.add("B");
seen.add("C");

System.out.println(seen);
// [B, A, C]
```

Phần tử `"B"` thứ hai không xuất hiện lại; thứ tự phần tử `"B"` đầu tiên được giữ. Đây là semantics hữu ích cho **unique-in-encounter-order**.

Nhưng `LinkedHashSet` dùng `equals/hashCode` của phần tử để xác định trùng, không tự hiểu khóa `eventId` hoặc `sku` trong object.

### 3.3. `TreeSet` có thể gộp các giá trị khác nhau theo comparator

```java
var sorted = new java.util.TreeSet<String>(
        String.CASE_INSENSITIVE_ORDER
);

sorted.add("book");
sorted.add("BOOK");

System.out.println(sorted.size()); // 1
```

Comparator so sánh hai chuỗi bằng 0 nên `TreeSet` xem chúng là một phần tử theo thứ tự của set, dù `String.equals` phân biệt chữ hoa/thường. Đó là một quyết định miền cần hiểu rõ.

Với tập giá trị và tiêu chí unique khác tiêu chí sort, cân nhắc **loại trùng theo khóa định danh trước**, sau đó **sort theo comparator hiển thị**; đừng dùng comparator thiếu tie-breaker để vô tình quyết định danh tính.

## 4. Pipeline của một danh sách có encounter order

Cho:

```java
List<Integer> source =
        List.of(5, 2, 5, 1, 4);
```

### 4.1. `map` giữ thứ tự vị trí

```java
var doubled = source.stream()
        .map(x -> x * 2)
        .toList();

// [10, 4, 10, 2, 8]
```

`map` thay **giá trị** của mỗi vị trí; đầu ra vẫn đi theo thứ tự của nguồn ordered khi terminal materialize list.

### 4.2. `filter` bỏ phần tử, giữ thứ tự tương đối của phần còn lại

```java
var odd = source.stream()
        .filter(x -> x % 2 != 0)
        .toList();

// [5, 5, 1]
```

`filter` không sort những phần tử còn lại. Với ordered stream, các phần tử được giữ có **thứ tự tương đối** như ban đầu.

### 4.3. `flatMap` có thể làm một phần tử thành nhiều phần tử

```java
var letters = List.of("ab", "cd").stream()
        .flatMap(text ->
                text.chars()
                        .mapToObj(code -> String.valueOf(
                                (char) code
                        ))
        )
        .toList();

// [a, b, c, d]
```

Ở ví dụ này, cả stream ngoài và stream con đều ordered. Kết quả nối lần lượt các phần tử con của `"ab"`, rồi của `"cd"`.

Nếu callback tạo các stream con **unordered** hoặc dùng nguồn unordered, không tự khẳng định mọi thứ luôn giữ vị trí như list gốc.

### 4.4. `peek` không phải nơi bảo đảm một effect

```java
var result = source.stream()
        .peek(x -> System.out.println("Observed " + x))
        .map(x -> x * 2)
        .toList();
```

`peek` thường được dùng để quan sát/debug; nhưng Stream API có lazy evaluation và có thể tối ưu bỏ qua invocation mà không ảnh hưởng kết quả terminal trong những trường hợp được phép. **Không đặt gửi email, trừ tiền hoặc ghi audit bắt buộc trong `peek`/`map` rồi coi output order là bằng chứng hiệu ứng đã được thực thi đúng một lần.**

## 5. `distinct`: thứ tự và “giữ bản ghi nào?”

Với ordered stream:

```java
List<String> source =
        List.of("B", "A", "B", "C", "A");

var unique = source.stream()
        .distinct()
        .toList();

// [B, A, C]
```

`distinct` dùng `Object.equals` để xác định phần tử trùng nhau. Với **ordered stream**, nó giữ phần tử **xuất hiện đầu tiên** trong mỗi lớp bằng nhau theo `equals`; encounter order của những phần tử được giữ cũng không bị đảo.

### 5.1. Với object, trùng theo whole object có thể khác trùng theo khóa

Giả sử có:

```java
record Product(String sku, long priceVnd) {}

var a = new Product("BOOK", 100_000L);
var b = new Product("BOOK", 120_000L);
```

`a.equals(b)` là false vì khác `priceVnd`. Do đó:

```java
List.of(a, b).stream()
        .distinct()
        .toList();
```

sẽ giữ **cả hai** theo `equals` của record.

Nếu business muốn duy nhất theo SKU, cần **khóa định danh rõ**. Các cách:

- Dùng `Map<Sku,Product>` và chính sách chọn bản ghi.
- Dùng vòng lặp với `LinkedHashMap.putIfAbsent` để giữ bản đầu.
- Dùng `Map.merge` để chọn bản mới nhất theo comparator đã định.
- Dùng một collector được thiết kế cho dedup theo khóa.

Không nên mặc định một `Predicate` stateful dùng `HashSet` bên ngoài trong `stream.filter(...)`, nhất là khi dùng parallel stream. Nó có side effect và có thể cho kết quả không xác định/khó suy luận.

### 5.2. `distinct` trên unordered stream

Nếu nguồn unordered hoặc đã gọi `unordered()`, `distinct` vẫn phải loại các giá trị trùng theo `equals`, nhưng **không bảo đảm giữ đại diện xuất hiện đầu tiên** theo một thứ tự mà API không còn cam kết.

Điều này có thể chấp nhận khi mọi đại diện bằng nhau thực sự thay thế được cho nhau. Nó **không chấp nhận được** nếu bạn dùng phép loại trùng như cơ chế chọn “bản ghi đầu tiên có thẩm quyền”.

### 5.3. “First seen” và “latest version” là hai yêu cầu khác nhau

- **First seen:** giữ giá trị đến đầu tiên theo arrival order. Có thể dùng `LinkedHashMap.putIfAbsent`.
- **Latest:** giữ giá trị có timestamp/sequence mới nhất. Cần comparator hoặc luật merge theo thời gian.
- **Last seen:** giữ giá trị đến sau cùng theo arrival order. Có thể cập nhật entry khi duyệt, nhưng cần xác định thứ tự xuất kết quả.
- **Highest priority:** cần comparator ưu tiên, không nhất thiết liên quan đến thời gian.

Không có một `distinct` duy nhất đáp ứng tất cả.

## 6. `sorted` tạo thứ tự mới, nhưng phải định nghĩa tie-breaker

```java
List<String> codes =
        List.of("PEN", "BOOK", "BAG");

var sorted = codes.stream()
        .sorted()
        .toList();

// [BAG, BOOK, PEN]
```

`sorted` tạo thứ tự theo natural order hoặc comparator, không phải chỉ “giữ nguyên nguồn”.

### 6.1. Comparator phải có nghĩa miền

Nếu sắp xếp sự kiện theo thời gian:

```java
Comparator<Event> byTime =
        Comparator.comparing(Event::occurredAt);
```

thì hai sự kiện có **timestamp giống nhau** được comparator xem là bằng về thứ tự, dù không phải cùng event.

Nếu cần kết quả xuất ra **được xác định giữa các lần chạy**, thêm một hoặc nhiều tie-breaker thích hợp:

```java
Comparator<Event> deterministic =
        Comparator.comparing(Event::occurredAt)
                .thenComparingInt(Event::sourceIndex)
                .thenComparing(Event::eventId);
```

Đây là ví dụ chữ ký dựa trên `Event` sẽ được định nghĩa đầy đủ ở mục 16.

**Tie-breaker phải đáng tin.** Nếu `sourceIndex` chỉ là số thứ tự cục bộ của một batch, nó không giải quyết thứ tự toàn cục giữa nhiều shard. Muốn global sequence cần một nguồn phát hành/đồng bộ thứ tự có hợp đồng.

### 6.2. Stable sort giữ thứ tự tương đối của các phần tử bằng nhau trong nguồn ordered

Java `List.sort` là stable sort. `Stream.sorted` cũng **stable đối với ordered stream**: khi comparator trả 0, các phần tử đó giữ thứ tự encounter ban đầu.

Ví dụ:

```java
record Row(String id, int group) {}

var rows = List.of(
        new Row("A", 1),
        new Row("B", 2),
        new Row("C", 1)
);

var sorted = rows.stream()
        .sorted(Comparator.comparingInt(Row::group))
        .toList();

// [A(group=1), C(group=1), B(group=2)]
```

`A` và `C` có cùng group 1; trên ordered stream, `A` vẫn đứng trước `C`.

**Nhưng** nếu nguồn unordered, stability không giúp khôi phục một encounter order vốn không được bảo đảm. Khi yêu cầu thứ tự xác định, **hãy định nghĩa tie-breaker**, không chỉ dựa vào “sort ổn định”.

### 6.3. Tránh comparator làm sai luật hoặc overflow

Không viết:

```java
Comparator<Event> bad =
        (a, b) -> a.sourceIndex() - b.sourceIndex();
```

vì trừ `int` có thể overflow. Dùng:

```java
Comparator<Event> safe =
        Comparator.comparingInt(Event::sourceIndex);
```

Với `Instant`, dùng `Comparator.comparing(Event::occurredAt)`. Với chữ có dấu và ngôn ngữ người dùng, thứ tự từ điển theo mã Unicode hoặc `String.CASE_INSENSITIVE_ORDER` chưa chắc là **thứ tự văn hóa/ngôn ngữ** mong muốn: có thể cần `Collator` với `Locale` được xác định, rồi thêm tie-breaker ổn định.

## 7. Thứ tự các phép biến đổi làm thay đổi kết quả

Hai pipeline có cùng các toán tử nhưng hoán vị vị trí **không nhất thiết tương đương**.

### 7.1. `sorted().limit(n)` khác `limit(n).sorted()`

Cho:

```java
List<Integer> values =
        List.of(9, 1, 7, 3);

var smallestTwo = values.stream()
        .sorted()
        .limit(2)
        .toList();

// [1, 3]
```

Ngược lại:

```java
var firstTwoThenSort = values.stream()
        .limit(2)
        .sorted()
        .toList();

// [1, 9]
```

Pipeline đầu tìm **hai giá trị nhỏ nhất**. Pipeline sau chỉ sort **hai giá trị xuất hiện đầu tiên**. Cả hai đều compile, nhưng ý nghĩa nghiệp vụ khác nhau.

### 7.2. `distinct().limit(n)` khác `limit(n).distinct()`

```java
List<Integer> values =
        List.of(2, 2, 3, 4);

var firstTwoUnique = values.stream()
        .distinct()
        .limit(2)
        .toList();

// [2, 3]
```

```java
var uniqueAmongFirstTwo = values.stream()
        .limit(2)
        .distinct()
        .toList();

// [2]
```

Nếu API yêu cầu **hai giá trị duy nhất đầu tiên**, phải loại trùng **trước** `limit`. Nếu yêu cầu “lấy đúng hai bản tin đến đầu rồi xem có bao nhiêu mã khác nhau”, đặt `limit` trước mới đúng.

### 7.3. `filter` và `limit` không phải lúc nào đổi chỗ được

```java
List<Integer> values =
        List.of(1, 2, 4, 6);

var firstTwoEven = values.stream()
        .filter(n -> n % 2 == 0)
        .limit(2)
        .toList();

// [2, 4]
```

```java
var evenAmongFirstTwo = values.stream()
        .limit(2)
        .filter(n -> n % 2 == 0)
        .toList();

// [2]
```

Một câu yêu cầu **đủ 2 giá trị thỏa điều kiện**, câu kia yêu cầu **chỉ xem 2 giá trị nguồn**.

### 7.4. `map` và `filter` cũng cần kiểm tra điều kiện đổi chỗ

Nếu `filter` phụ thuộc giá trị gốc, không thể tùy ý đưa nó sau `map` mà vẫn có cùng ý nghĩa nếu `map` làm mất thông tin.

Ví dụ:

```java
record Customer(String id, boolean active) {}

var ids = customers.stream()
        .filter(Customer::active)
        .map(Customer::id)
        .toList();
```

Đoạn này minh họa trên collection `customers` do ứng dụng cung cấp. Sau `map(Customer::id)`, bạn chỉ còn `String`; điều kiện `active` không còn dữ liệu để kiểm tra.

Ngay cả khi hai phép vẫn khớp kiểu, những phép biến đổi **không giao hoán** cần được kiểm chứng thay vì giả định refactor luôn an toàn.

## 8. `skip`, `limit` và phân trang

Một phân trang dựa trên index thường cần:

```java
var page = records.stream()
        .sorted(comparator)
        .skip(offset)
        .limit(pageSize)
        .toList();
```

Muốn kết quả ổn định, phải xác định:

- `comparator` tạo **thứ tự đủ chi tiết**, không mơ hồ khi hòa.
- `offset` và `pageSize` không âm và không overflow khi tính.
- Tập dữ liệu **không thay đổi không kiểm soát** giữa các lần lấy trang.
- Nguồn dữ liệu có snapshot/version khi cần nhất quán.
- Nếu phân trang từ database, câu SQL có **`ORDER BY` rõ**, thường gồm khóa unique cuối cùng làm tie-breaker.

### 8.1. `ORDER BY` không thể bỏ vì “database trả ổn định”

Một câu `SELECT ... LIMIT 20 OFFSET 20` **không có `ORDER BY`** không cho một thứ tự kết quả logic đáng dựa vào. Cơ sở dữ liệu có thể trả cùng thứ tự nhiều lần trong thử nghiệm, nhưng kế hoạch truy vấn, index, concurrent writes hay upgrade có thể thay đổi nó.

Với dữ liệu thay đổi liên tục, offset pagination vẫn có nguy cơ **bỏ sót hoặc lặp lại** khi chèn/xóa giữa các trang. Keyset/cursor pagination theo bộ khóa thứ tự xác định và snapshot thích hợp có thể tốt hơn.

### 8.2. `limit` trên ordered parallel stream có chi phí

Nếu cần **n phần tử đầu tiên chính xác** trong encounter order, parallel Stream phải phối hợp giữa các phần xử lý để xác định prefix. Điều này có thể tạo đồng bộ, buffering và chi phí cao.

Nếu requirement chỉ cần **bất kỳ n phần tử**, việc bỏ ràng buộc thứ tự có thể giảm chi phí ở một số workload, nhưng đó là **thay đổi ngữ nghĩa**; cần được cho phép rõ ràng.

## 9. `takeWhile`, `dropWhile` và `filter` không giống nhau

Java 9+ có `takeWhile` và `dropWhile`.

Cho:

```java
List<Integer> values =
        List.of(1, 2, 5, 3, 1);
```

```java
var taken = values.stream()
        .takeWhile(x -> x < 5)
        .toList();

// [1, 2]
```

`takeWhile` trên ordered stream lấy **prefix dài nhất** còn thỏa điều kiện và dừng tại phần tử đầu tiên không thỏa. Nó không giống:

```java
var filtered = values.stream()
        .filter(x -> x < 5)
        .toList();

// [1, 2, 3, 1]
```

`dropWhile` trên ordered stream bỏ **prefix dài nhất thỏa điều kiện**, rồi giữ toàn bộ phần còn lại:

```java
var dropped = values.stream()
        .dropWhile(x -> x < 5)
        .toList();

// [5, 3, 1]
```

### 9.1. Trên unordered stream, khái niệm prefix không có cùng nghĩa

Với nguồn unordered, tài liệu API cho phép `takeWhile` hoặc `dropWhile` chọn một số tập con hợp lệ khác với trực giác “các phần tử đầu tiên” vì không có thứ tự gặp ban đầu để xác định prefix duy nhất.

Nếu nghiệp vụ là “đọc log cho đến bản tin STOP đầu tiên”, **bắt buộc xác định thứ tự log** trước; không được bỏ ràng buộc encounter order để tối ưu một cách cơ học.

## 10. `findFirst`, `findAny`, `anyMatch` và “đầu tiên”

### 10.1. `findFirst`

```java
Optional<Integer> firstEven =
        List.of(5, 2, 4).stream()
                .filter(x -> x % 2 == 0)
                .findFirst();

// Optional[2]
```

Trên ordered stream, `findFirst` phải trả **phần tử đầu tiên** theo encounter order thỏa điều kiện.

### 10.2. `findAny`

```java
Optional<Integer> anyEven =
        List.of(5, 2, 4).parallelStream()
                .filter(x -> x % 2 == 0)
                .findAny();
```

`findAny` được phép trả **một phần tử bất kỳ** phù hợp, ví dụ `2` hoặc `4`. Nó có thể thường trả cùng một giá trị ở một môi trường cụ thể; đó không phải cam kết “chọn phần tử đầu tiên”.

Dùng `findAny` khi **mọi ứng viên phù hợp đều thay thế được cho nhau**. Nếu chọn bản ghi đầu tiên để quyết định quyền lợi hoặc thanh toán, cần `findFirst` trên ordered stream hoặc một quy tắc chọn có thể kiểm chứng.

### 10.3. `anyMatch` và `allMatch` là short-circuiting

```java
boolean hasLarge = List.of(1, 7, 3).stream()
        .anyMatch(x -> x > 5);

// true
```

`anyMatch` không có nghĩa lấy phần tử nào; nó trả **boolean tồn tại**. Không suy ra callback được gọi đúng một lần cho mọi phần tử hoặc theo thứ tự giống một loop trong mọi chế độ.

Với empty stream, `anyMatch` là false và `allMatch` là true (chân trị rỗng của lượng từ); điều này cần được xem là hợp đồng logic, không phải bug.

## 11. `forEach` và `forEachOrdered` khi thực sự có effect

```java
List<String> values = List.of("A", "B", "C");

values.parallelStream()
        .forEach(System.out::println);
```

Khi chạy song song, thứ tự những dòng được in **không được bảo đảm**.

Nếu bắt buộc in theo encounter order:

```java
values.parallelStream()
        .forEachOrdered(System.out::println);
```

`forEachOrdered` tôn trọng encounter order nếu stream có order; có thể phải phối hợp/sắp xếp việc thực thi, làm mất một phần lợi ích parallelism.

### 11.1. Đừng nhầm in theo thứ tự với transaction đúng

`forEachOrdered` giúp kiểm soát **thứ tự gọi action**, nhưng không tạo transaction, idempotency, retry hay rollback.

Trong quy trình xuất hóa đơn, cách thường dễ kiểm chứng hơn:

```text
Core: source → immutable List<InvoiceLine> theo thứ tự đúng

Shell: duyệt List và ghi/đẩy thông điệp có
       checkpoint, retry, idempotency phù hợp
```

Nếu ghi vào nguồn bên ngoài và cần exactly-once semantics, còn phải dựa vào giao thức và kiến trúc hệ thống, không chỉ `forEachOrdered`.

## 12. `unordered()` là nới ràng buộc, không phải shuffle

```java
var output = List.of(3, 1, 2).parallelStream()
        .unordered()
        .distinct()
        .toList();
```

`unordered()` cho phép pipeline **không phải bảo toàn encounter order** nữa. Nó **không hứa xáo trộn danh sách** và không có nghĩa “chọn thứ tự ngẫu nhiên mới mỗi lần”.

Một số stateful operations như `distinct`, `limit` hoặc `takeWhile` có thể nhẹ hơn trên unordered stream trong một số trường hợp, vì không cần giữ đúng prefix hoặc đại diện đầu tiên.

### 12.1. Khi nào có thể bỏ order?

Ví dụ mục tiêu:

```text
Đếm số SKU duy nhất trong tập hợp,
không quan tâm SKU nào đến trước.
```

Nếu chỉ cần cardinality và mọi phần tử bằng nhau có ngữ nghĩa tương đương, có thể cân nhắc unordered processing.

### 12.2. Khi nào không được bỏ order?

- Chọn **sự kiện đầu tiên** theo sequence.
- Tạo chuỗi audit có thứ tự.
- Áp chính sách **first writer wins**.
- Lấy **top-N** có tie-breaker.
- Phân trang theo khóa.
- Chạy một state transition phụ thuộc sự kiện trước đó.
- Tính kết quả với phép gộp không giao hoán và encounter order là một phần hợp đồng.

Việc đổi `stream()` thành `parallelStream().unordered()` là **quyết định nghiệp vụ và vận hành**, không phải một tối ưu “an toàn mặc định”.

## 13. Grouping: thứ tự nhóm khác thứ tự phần tử trong nhóm

Giả sử nguồn:

```text
(order=O1, event=A)
(order=O2, event=B)
(order=O1, event=C)
```

Ta muốn:

```text
O1 → [A, C]
O2 → [B]
```

Có hai thứ tự cần phân biệt:

1. **Thứ tự các khóa nhóm**: O1 trước O2?
2. **Thứ tự các phần tử trong từng nhóm**: A trước C?

### 13.1. `Collectors.groupingBy` không mặc định hứa Map có thứ tự

```java
Map<String, List<Event>> groups =
        events.stream().collect(
                java.util.stream.Collectors.groupingBy(
                        Event::orderId
                )
        );
```

Mặc định collector không bảo đảm một **loại Map** hoặc **thứ tự iteration của các khóa** cụ thể.

Để chọn Map giữ thứ tự xuất hiện đầu tiên của mỗi khóa khi xử lý tuần tự:

```java
Map<String, List<Event>> groups =
        events.stream().collect(
                java.util.stream.Collectors.groupingBy(
                        Event::orderId,
                        java.util.LinkedHashMap::new,
                        java.util.stream.Collectors.toList()
                )
        );
```

Với nguồn List và sequential stream:

- `LinkedHashMap` duyệt khóa theo **lần đầu mỗi khóa được chèn**.
- `Collectors.toList()` thu các event của từng nhóm theo encounter order trong pipeline này.
- Map/list trả về **có thể mutable**; nếu caller cần bất biến, phải đóng gói thành snapshot phù hợp.

### 13.2. Group theo khóa sort khác group theo thứ tự gặp

Nếu muốn khóa nhóm tăng dần, dùng `TreeMap`:

```java
Collectors.groupingBy(
        Event::orderId,
        java.util.TreeMap::new,
        Collectors.toList()
)
```

Ở đây thứ tự khóa là **theo comparator/natural order**, không phải lần xuất hiện đầu tiên.

Dùng `LinkedHashMap` khi cần thứ tự xuất hiện, `TreeMap` khi cần thứ tự khóa. Chọn theo **hợp đồng đầu ra**, không theo thói quen.

### 13.3. `groupingByConcurrent` có ngữ nghĩa khác

`Collectors.groupingByConcurrent` được thiết kế cho grouping concurrent; nó là **unordered collector**. Nếu thứ tự phần tử trong nhóm là bắt buộc, không chuyển sang concurrent grouping mà không đánh giá lại semantics và có test.

Ngoài ra, dùng `Map.copyOf(linkedHashMap)` để “đóng băng” một map có thứ tự **không bảo đảm giữ thứ tự iteration**. Bài sẽ cho cách trả một `Collections.unmodifiableMap` bọc bản sao `LinkedHashMap` do hàm tự sở hữu.

## 14. `toSet`, `toMap` và các bẫy thứ tự

### 14.1. `Collectors.toSet()` không giữ hợp đồng insertion order

```java
var unique = List.of("B", "A", "B").stream()
        .collect(Collectors.toSet());
```

Thứ tự iteration của `unique` không được bảo đảm. Nếu muốn giữ lần xuất hiện đầu:

```java
var uniqueInOrder = List.of("B", "A", "B").stream()
        .collect(Collectors.toCollection(
                java.util.LinkedHashSet::new
        ));

// B rồi A khi duyệt
```

### 14.2. `Collectors.toMap` cần quyết định khi trùng khóa

```java
record Product(String sku, long price) {}

List<Product> products = List.of(
        new Product("BOOK", 100_000L),
        new Product("BOOK", 120_000L)
);
```

Nếu gọi:

```java
products.stream().collect(Collectors.toMap(
        Product::sku,
        Product::price
));
```

collector hai đối số sẽ ném `IllegalStateException` khi gặp khóa trùng.

Đó có thể là **lựa chọn tốt** nếu khóa trùng là vi phạm dữ liệu và ta muốn phát hiện ngay.

Nếu muốn chọn bản đầu:

```java
Map<String, Long> first = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                Product::price,
                (oldValue, newValue) -> oldValue,
                java.util.LinkedHashMap::new
        ));
```

Nếu muốn chọn giá cuối theo encounter order:

```java
Map<String, Long> last = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                Product::price,
                (oldValue, newValue) -> newValue,
                java.util.LinkedHashMap::new
        ));
```

Trong **ví dụ tuần tự có order**, các chính sách trên minh họa ý định “đầu/cuối theo nguồn”. Không áp dụng máy móc với unordered stream hoặc hàm merge phụ thuộc effect; nếu cần phiên bản mới nhất theo thời gian, hãy **so sánh timestamp hoặc sequence**, không chọn bừa old/new.

### 14.3. Overwrite value không tự di chuyển khóa đến cuối LinkedHashMap

```java
var map = new java.util.LinkedHashMap<String, Integer>();

map.put("A", 1);
map.put("B", 2);
map.put("A", 3);

System.out.println(map.keySet());
// [A, B]
```

Với `LinkedHashMap` mặc định **insertion-order**, cập nhật value của khóa đã có **không thay vị trí khóa**. Nếu muốn iteration theo **lần cập nhật gần nhất**, phải thiết kế rõ và không chỉ kỳ vọng `put` làm điều đó.

Java 17 không có các API sequenced collection mới hơn; đừng dùng `putLast` như thể nó có sẵn trên `LinkedHashMap` của Java 17.

## 15. Reduction: có tính kết hợp vẫn có thể nhạy thứ tự

Một `reduce` thường cần phép kết hợp **có tính kết hợp** (*associative*) để có thể chia nhóm và gộp kết quả.

Ví dụ phép nối chuỗi:

```text
("A" + "B") + "C" = "ABC"
"A" + ("B" + "C") = "ABC"
```

Phép nối có tính **kết hợp**, nhưng không có tính **giao hoán**:

```text
"A" + "B" = "AB"
"B" + "A" = "BA"
```

Vì vậy, hai vấn đề khác nhau:

- **Đổi cách nhóm** các phần tử: có thể đúng nhờ associativity.
- **Đổi thứ tự** phần tử: có thể làm thay đổi ý nghĩa, dù phép gộp associative.

### 15.1. `Collectors.joining` có ý nghĩa thứ tự

```java
String path = List.of("root", "src", "App.java")
        .stream()
        .collect(Collectors.joining("/"));

// root/src/App.java
```

`join` theo order khác sẽ cho chuỗi khác; đó không phải lỗi của operator, mà là **đường đi được định nghĩa bởi một chuỗi có thứ tự**.

### 15.2. Số thực dấu phẩy động có thể cho kết quả khác khi nhóm

Phép cộng `double` không kết hợp chính xác về bit trong mọi trường hợp:

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double left = (a + b) + c;   // 1.0
double right = a + (b + c);  // 0.0 trên double thông thường
```

Bởi làm tròn trung gian, thay cách nhóm có thể đổi kết quả. Parallel reduction có thể ghép các phần theo thứ tự khác nên cần một chính sách độ chính xác phù hợp. Trong tài chính, thường dùng `BigDecimal` với cách làm tròn rõ và không diễn giải “parallel sum double” như một phép cộng tiền chính xác.

### 15.3. Chuỗi trạng thái có thứ tự không phải một phép cộng tập hợp

Giả sử trạng thái đơn hàng tuân quy tắc:

```text
CREATED → PAID → PACKED → SHIPPED
```

Nếu bạn sort theo tên trạng thái hoặc `HashSet` rồi reduce, có thể phá causal sequence. Event sourcing đòi **thứ tự sự kiện có thẩm quyền**, xử lý duplicate và kiểm tra transition. Không được dùng arrival order làm causal order khi nguồn không bảo đảm điều đó.

Một phép tổng hợp có thể associative ở mức kiểu nhưng vẫn sai domain nếu input đã bị reorder không hợp lệ.

## 16. Chương trình Java 17: sự kiện đơn hàng nhận không theo thời gian

Chúng ta xây một chương trình xử lý các sự kiện với **hai trục thứ tự**:

- `sourceIndex`: thứ tự vị trí mà batch nhận bản tin.
- `occurredAt`: thời điểm bản tin nói sự kiện đã xảy ra.

Một mã `eventId` có thể xuất hiện nhiều lần vì hệ thống gửi lại message. Để xác định đại diện:

- `firstSeenById` giữ lần xuất hiện đầu tiên trong batch.
- `lastSeenById` giữ bản đến sau cùng trong batch, nhưng **không chuyển vị trí khóa** trong `LinkedHashMap`.
- `latestById` chọn bản có `occurredAt` mới nhất, khi bằng giờ thì dùng `sourceIndex` làm tie-break.
- `chronological` tạo danh sách theo thời gian, rồi thứ tự nhập batch.
- `groupInEncounterOrder` giữ thứ tự các nhóm được gặp đầu tiên và thứ tự phần tử trong từng nhóm.
- `latestForOrder` và `lastArrivalForOrder` cố ý có thể trả **khác nhau**.

### 16.1. Bộ dữ liệu mẫu

| sourceIndex | eventId | orderId | occurredAt (UTC) | Action |
| ---: | --- | --- | --- | --- |
| 0 | E3 | O1 | 10:03 | PACKED |
| 1 | E4 | O1 | 10:04 | SHIPPED |
| 2 | E2 | O2 | 10:02 | PAID |
| 3 | E2 | O2 | 10:02 | PAID (bản gửi lại) |
| 4 | E1 | O1 | 10:01 | CREATED |
| 5 | E5 | O2 | 10:05 | REFUNDED |

Giả định của ví dụ:

- Bản ghi `eventId=E2` thứ hai cùng nội dung nghiệp vụ nhưng có `sourceIndex` khác do đến lần thứ hai.
- Mỗi `sourceIndex` là **vị trí duy nhất trong batch này**, không phải global sequence giữa nhiều hệ thống.
- `Instant` giúp diễn đạt cùng một trục thời gian tuyệt đối; không dựa trên timezone mặc định của máy chạy.
- Không áp dụng logic xác thực transition trạng thái; bài tập này nghiên cứu **thứ tự và phép biến đổi collection**, không xây dựng một event-sourcing engine đầy đủ.

### 16.2. Sơ đồ luồng biến đổi

```mermaid
flowchart TD
    A["List<Event> theo arrival order"] --> B["firstSeenById: LinkedHashMap.putIfAbsent"]
    A --> C["lastSeenById: LinkedHashMap.put"]
    A --> D["latestById: Map.merge + comparator"]
    A --> E["chronological: sorted(eventTime, sourceIndex, id)"]
    A --> F["groupInEncounterOrder: groupingBy + LinkedHashMap"]
    E --> G["Top N theo thời gian"]
    E --> H["Group theo thứ tự thời gian"]
    B --> I["First-wins: cần policy"]
    C --> J["Last-arrival-wins: cần policy"]
    D --> K["Latest-event-time-wins: cần policy"]
```

Các nhánh trả **kết quả giá trị**; chúng không gửi email hoặc cập nhật trạng thái đơn hàng trong database. Application shell mới quyết định dùng kết quả nào.

### 16.3. Toàn bộ mã nguồn chạy độc lập

Lưu thành `CollectionOrderingDemo.java`:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.stream.Collectors;

public final class CollectionOrderingDemo {

    private CollectionOrderingDemo() {}

    // =========================================================
    // 1. Kiểu dữ liệu bất biến và có hợp đồng đầu vào rõ.
    // =========================================================

    public enum Action {
        CREATED,
        PAID,
        PACKED,
        SHIPPED,
        REFUNDED
    }

    public record Event(
            String eventId,
            String orderId,
            Instant occurredAt,
            int sourceIndex,
            Action action
    ) {
        public Event {
            Objects.requireNonNull(eventId, "eventId");
            Objects.requireNonNull(orderId, "orderId");
            Objects.requireNonNull(occurredAt, "occurredAt");
            Objects.requireNonNull(action, "action");

            if (!eventId.matches("[A-Z][A-Z0-9_-]{0,15}")
                    || !orderId.matches(
                            "[A-Z][A-Z0-9_-]{0,15}"
                    )
                    || sourceIndex < 0) {
                throw new IllegalArgumentException(
                        "Invalid event metadata"
                );
            }
        }

        public String label() {
            return eventId + ":" + action;
        }
    }

    // Thứ tự thời gian + tie-breaker rõ.
    // Giả định sourceIndex duy nhất trong một batch.
    public static final Comparator<Event> BY_EVENT_TIME =
            Comparator.comparing(Event::occurredAt)
                    .thenComparingInt(Event::sourceIndex)
                    .thenComparing(Event::eventId);

    // =========================================================
    // 2. Dữ liệu minh họa: arrival != chronological.
    // =========================================================

    public static List<Event> sampleEvents() {
        return List.of(
                new Event(
                        "E3", "O1",
                        Instant.parse(
                                "2026-01-01T10:03:00Z"
                        ),
                        0, Action.PACKED
                ),
                new Event(
                        "E4", "O1",
                        Instant.parse(
                                "2026-01-01T10:04:00Z"
                        ),
                        1, Action.SHIPPED
                ),
                new Event(
                        "E2", "O2",
                        Instant.parse(
                                "2026-01-01T10:02:00Z"
                        ),
                        2, Action.PAID
                ),
                new Event(
                        "E2", "O2",
                        Instant.parse(
                                "2026-01-01T10:02:00Z"
                        ),
                        3, Action.PAID
                ),
                new Event(
                        "E1", "O1",
                        Instant.parse(
                                "2026-01-01T10:01:00Z"
                        ),
                        4, Action.CREATED
                ),
                new Event(
                        "E5", "O2",
                        Instant.parse(
                                "2026-01-01T10:05:00Z"
                        ),
                        5, Action.REFUNDED
                )
        );
    }

    // Snapshot đầu vào ở ranh giới mỗi phép biến đổi.
    // Từ chối collection hoặc phần tử null.
    private static List<Event> checked(List<Event> events) {
        return List.copyOf(
                Objects.requireNonNull(events, "events")
        );
    }

    public static List<String> labels(
            List<Event> events
    ) {
        return checked(events).stream()
                .map(Event::label)
                .toList();
    }

    // =========================================================
    // 3. Sort tạo thứ tự thời gian mới.
    // =========================================================

    public static List<Event> chronological(
            List<Event> events
    ) {
        return checked(events).stream()
                .sorted(BY_EVENT_TIME)
                .toList();
    }

    public static List<Event> earliest(
            List<Event> events,
            long limit
    ) {
        if (limit < 0L) {
            throw new IllegalArgumentException(
                    "limit cannot be negative"
            );
        }

        return checked(events).stream()
                .sorted(BY_EVENT_TIME)
                .limit(limit)
                .toList();
    }

    // Cố tình khác earliest: lấy prefix rồi mới sort.
    public static List<Event> sortFirstArrivals(
            List<Event> events,
            long limit
    ) {
        if (limit < 0L) {
            throw new IllegalArgumentException(
                    "limit cannot be negative"
            );
        }

        return checked(events).stream()
                .limit(limit)
                .sorted(BY_EVENT_TIME)
                .toList();
    }

    // =========================================================
    // 4. Ba chính sách đại diện cho eventId.
    // =========================================================

    // Bản ghi đầu tiên của mỗi ID, theo arrival order.
    public static List<Event> firstSeenById(
            List<Event> events
    ) {
        Map<String, Event> selected =
                new LinkedHashMap<>();

        for (Event event : checked(events)) {
            selected.putIfAbsent(
                    event.eventId(), event
            );
        }

        return List.copyOf(selected.values());
    }

    // Bản đến cuối cùng cho mỗi ID.
    // Vị trí khóa vẫn là lần chèn đầu tiên.
    public static List<Event> lastSeenById(
            List<Event> events
    ) {
        Map<String, Event> selected =
                new LinkedHashMap<>();

        for (Event event : checked(events)) {
            selected.put(event.eventId(), event);
        }

        return List.copyOf(selected.values());
    }

    // Bản có event time lớn nhất; nếu bằng timestamp
    // thì lấy sourceIndex lớn nhất trong batch.
    public static List<Event> latestById(
            List<Event> events
    ) {
        Map<String, Event> selected =
                new LinkedHashMap<>();

        for (Event event : checked(events)) {
            selected.merge(
                    event.eventId(),
                    event,
                    (left, right) ->
                            BY_EVENT_TIME.compare(
                                    left, right
                            ) >= 0
                                    ? left
                                    : right
            );
        }

        // Map giữ thứ tự ID gặp đầu, không phải
        // thứ tự thời gian của các value.
        return List.copyOf(selected.values());
    }

    // =========================================================
    // 5. Grouping theo thứ tự khóa gặp đầu tiên.
    // =========================================================

    public static Map<String, List<Event>>
    groupInEncounterOrder(List<Event> events) {

        Map<String, List<Event>> grouped =
                checked(events).stream()
                        .collect(Collectors.groupingBy(
                                Event::orderId,
                                LinkedHashMap::new,
                                Collectors.toList()
                        ));

        Map<String, List<Event>> snapshot =
                new LinkedHashMap<>();

        grouped.forEach((key, values) ->
                snapshot.put(
                        key,
                        List.copyOf(values)
                )
        );

        // snapshot không được công bố ở nơi khác,
        // nên wrapper này giữ bảo đảm iteration order.
        return Collections.unmodifiableMap(snapshot);
    }

    // Muốn các nhóm theo event time, sort trước khi group.
    public static Map<String, List<Event>>
    groupChronologically(List<Event> events) {
        return groupInEncounterOrder(
                chronological(events)
        );
    }

    // =========================================================
    // 6. "Last arrival" khác "latest event time".
    // =========================================================

    public static Optional<Event>
    lastArrivalForOrder(
            List<Event> events,
            String orderId
    ) {
        Objects.requireNonNull(orderId, "orderId");

        Event last = null;

        for (Event event : checked(events)) {
            if (event.orderId().equals(orderId)) {
                last = event;
            }
        }

        return Optional.ofNullable(last);
    }

    public static Optional<Event>
    latestForOrder(
            List<Event> events,
            String orderId
    ) {
        Objects.requireNonNull(orderId, "orderId");

        return checked(events).stream()
                .filter(e -> e.orderId().equals(orderId))
                .max(BY_EVENT_TIME);
    }

    public static Optional<Event>
    firstArrivalWithAction(
            List<Event> events,
            Action action
    ) {
        Objects.requireNonNull(action, "action");

        return checked(events).stream()
                .filter(e -> e.action() == action)
                .findFirst();
    }

    // =========================================================
    // 7. Limit trước/sau distinct thay đổi số lượng kết quả.
    // =========================================================

    public static List<String> firstNUniqueIds(
            List<Event> events,
            long limit
    ) {
        if (limit < 0L) {
            throw new IllegalArgumentException(
                    "limit cannot be negative"
            );
        }

        return firstSeenById(events).stream()
                .map(Event::eventId)
                .limit(limit)
                .toList();
    }

    public static List<String> uniqueIdsAmongFirstN(
            List<Event> events,
            long limit
    ) {
        if (limit < 0L) {
            throw new IllegalArgumentException(
                    "limit cannot be negative"
            );
        }

        return checked(events).stream()
                .limit(limit)
                .map(Event::eventId)
                .distinct()
                .toList();
    }

    // =========================================================
    // 8. Stream song song với nguồn có order.
    // =========================================================

    public static List<String> parallelLabels(
            List<Event> events
    ) {
        return checked(events).parallelStream()
                .map(Event::label)
                .toList();
    }

    public static List<String> chronologicalLabels(
            List<Event> events
    ) {
        return labels(chronological(events));
    }

    // =========================================================
    // 9. Shell: chỉ in dữ liệu trả về.
    // =========================================================

    public static void main(String[] args) {
        List<Event> arrival = sampleEvents();

        System.out.println(labels(arrival));
        // [E3:PACKED, E4:SHIPPED, E2:PAID,
        //  E2:PAID, E1:CREATED, E5:REFUNDED]

        System.out.println(chronologicalLabels(arrival));
        // [E1:CREATED, E2:PAID, E2:PAID,
        //  E3:PACKED, E4:SHIPPED, E5:REFUNDED]

        System.out.println(labels(firstSeenById(arrival)));
        // [E3:PACKED, E4:SHIPPED, E2:PAID,
        //  E1:CREATED, E5:REFUNDED]

        System.out.println(labels(earliest(arrival, 2)));
        // [E1:CREATED, E2:PAID]

        System.out.println(labels(
                sortFirstArrivals(arrival, 2)
        ));
        // [E3:PACKED, E4:SHIPPED]

        System.out.println(
                firstNUniqueIds(arrival, 4)
        );
        // [E3, E4, E2, E1]

        System.out.println(
                uniqueIdsAmongFirstN(arrival, 4)
        );
        // [E3, E4, E2]

        System.out.println(
                lastArrivalForOrder(arrival, "O1")
                        .orElseThrow().action()
        );
        // CREATED (đến cuối, nhưng sự kiện cũ)

        System.out.println(
                latestForOrder(arrival, "O1")
                        .orElseThrow().action()
        );
        // SHIPPED (có timestamp mới nhất)

        System.out.println(
                new ArrayList<>(
                        groupInEncounterOrder(arrival)
                                .keySet()
                )
        );
        // [O1, O2]

        System.out.println(
                labels(arrival)
                        .equals(parallelLabels(arrival))
        );
        // true: toList bảo toàn encounter order

        // Tránh side effect nghiệp vụ trong mapper.
        // Những phép biến đổi trên đều trả giá trị.
    }
}
```

### 16.4. Vì sao sử dụng kiểu record và snapshot?

`Event` là `record` có các trường bất biến: `String`, `Instant`, `int` và enum đều có ngữ nghĩa giá trị không cho sửa nội dung. Những hàm public gọi `List.copyOf` trên list đầu vào để tạo snapshot vị trí và từ chối null.

Đây là một lựa chọn an toàn để học và dễ kiểm thử; **mỗi lần snapshot có thể tạo overhead** trên workload lớn. Trong một ứng dụng thật, có thể snapshot **một lần ở boundary** rồi truyền list bất biến đã xác thực qua pure core. Không cần copy lại ở từng bước nếu quyền sở hữu đã rõ.

### 16.5. `List.copyOf` chỉ bảo vệ container

Nếu `Event` có field `StringBuilder` hoặc một object mutable mà caller giữ tham chiếu, `List.copyOf` không deep-copy field đó. Khi muốn pipeline thuần, phải dùng **giá trị phần tử bất biến** hoặc chính sách defensive copy cho đồ thị object.

### 16.6. Vị trí khóa không thay đổi khi cập nhật value trong LinkedHashMap

Trong `lastSeenById`, mã `E2` được cập nhật ở sourceIndex 3 nhưng **vẫn xuất hiện ở vị trí khóa thứ ba** theo thứ tự gặp lần đầu. Kết quả của `selected.values()` không phải “thứ tự các lần cập nhật gần nhất”.

Nếu cần sắp xếp **theo sự kiện được chọn**, hãy gọi `sorted` trên những value sau khi chọn, dùng comparator phù hợp. Đừng dựa trên insertion order của map để mô phỏng recency order.

### 16.7. `latestById` chọn theo event time; không phải causal ordering hoàn chỉnh

`Instant` chỉ cho biết mốc thời gian; trong hệ phân tán, đồng hồ có thể lệch, message có thể đến muộn, và cùng timestamp có thể không đủ để quyết định quan hệ nhân quả.

Chính sách `BY_EVENT_TIME` của demo chỉ phù hợp **khi dữ liệu và hợp đồng cho phép so theo mốc giờ này**, với `sourceIndex` là tie-breaker trong batch. Một hệ thống event-sourcing thật có thể cần stream sequence từ aggregate, expected version và kiểm tra transition trước khi cập nhật trạng thái.

## 17. Theo dấu kết quả: cùng sự kiện, nhiều ý nghĩa

Với dữ liệu mẫu:

| Truy vấn | Kết quả | Ngữ nghĩa |
| --- | --- | --- |
| `labels(arrival)` | E3, E4, E2, E2, E1, E5 | Thứ tự nhận batch |
| `chronologicalLabels(arrival)` | E1, E2, E2, E3, E4, E5 | Theo timestamp/tie-breaker |
| `firstSeenById` | E3, E4, E2(index 2), E1, E5 | Mỗi ID lấy bản đến đầu |
| `lastSeenById` | E3, E4, E2(index 3), E1, E5 | Mỗi ID lấy bản đến sau |
| `latestById` | E3, E4, E2(index 3), E1, E5 | Mỗi ID lấy timestamp/tie-breaker lớn nhất |
| `earliest(arrival,2)` | E1, E2(index 2) | Hai event có timestamp sớm nhất |
| `sortFirstArrivals(arrival,2)` | E3, E4 | Sort trong hai event đến đầu |
| `lastArrivalForOrder(O1)` | CREATED | Event O1 đến cuối theo batch |
| `latestForOrder(O1)` | SHIPPED | Event O1 có timestamp lớn nhất |

**Kết luận:** các toán tử có thể tạo **nhiều câu trả lời đều đúng về mặt code nhưng không cùng ý nghĩa nghiệp vụ**. Vì thế tên hàm như `firstSeenById` và `latestForOrder` tốt hơn `getLatest` mơ hồ.

## 18. Một “latest” thật sự cần chính sách xử lý hòa

Khi hai bản tin có cùng `occurredAt`:

```text
E2 at 10:02, sourceIndex=2
E2 at 10:02, sourceIndex=3
```

demo chọn bản có `sourceIndex` lớn hơn. Nhưng cần phân biệt:

- `sourceIndex` là thứ tự ingest trong **batch**, đủ để quyết định **bản đến sau** trong batch.
- Nếu dữ liệu đến từ nhiều batch hoặc node khác nhau, chỉ số ấy **không có ý nghĩa toàn cục**.
- Nếu eventId là ID bất biến cho cùng một sự kiện, **hai payload khác nhau của cùng ID** có thể là vi phạm tính nhất quán và đáng bị từ chối/audit, không chỉ chọn một cái.

Khi thiết kế, nên hỏi nguồn phát hành có:

- Version của aggregate.
- Sequence number tăng đơn điệu theo key.
- Event ID bất biến.
- Timestamp được đồng bộ hay chỉ có tính tham khảo.
- Quy tắc tie-breaker và giải quyết xung đột.

**Đừng tự “chữa” event stream bằng sort timestamp rồi áp state transition** nếu hệ thống thật đòi causal ordering theo version/sequence.

## 19. Chọn theo thứ tự hay chọn theo cực trị?

Có thể tìm sự kiện mới nhất bằng `max(comparator)` mà không cần sort toàn bộ:

```java
Optional<Event> latest = events.stream()
        .max(BY_EVENT_TIME);
```

Trong khi:

```java
Optional<Event> latest = events.stream()
        .sorted(BY_EVENT_TIME)
        .reduce((left, right) -> right);
```

cũng có thể trả phần tử cuối theo thứ tự đã sort, nhưng đòi sort toàn bộ. Với `n` phần tử:

- `max`: thường `O(n)` thời gian, không tạo list đã sort.
- `sorted`: thường `O(n log n)` thời gian và cần bộ nhớ/phần tử trung gian theo implementation.

Nếu chỉ cần một cực trị, **`max/min` thường rõ hơn `sorted().findFirst()`** hoặc sort toàn bộ rồi lấy cuối.

### 19.1. Nếu cần top-K

```java
events.stream()
        .sorted(BY_EVENT_TIME)
        .limit(k)
        .toList();
```

đúng về ngữ nghĩa với `k` sự kiện sớm nhất. Nhưng nếu `n` rất lớn còn `k` nhỏ, một heap kích thước `k` có thể giảm chi phí so với sort toàn bộ, miễn cuối cùng vẫn tạo **thứ tự đầu ra xác định** theo comparator.

Một tối ưu heap cần kiểm thử kết quả với bản sort đầy đủ trên những tập có tie, timestamp bằng nhau và input ở ranh giới. Không thay đổi chính sách tie-breaker trong quá trình tối ưu.

## 20. Parallel Stream và các điểm phải kiểm tra

Một chương trình muốn chuyển:

```java
events.stream()
```

thành:

```java
events.parallelStream()
```

vì số lượng phần tử tăng. Trước tiên hãy phân loại những operation:

| Operation | Trên ordered source | Khi xử lý song song |
| --- | --- | --- |
| `map`/`filter` thuần | Bảo toàn encounter order trong ordered output | Callback có thể chạy không theo thứ tự |
| `toList` | Kết quả có thứ tự nguồn | Vẫn giữ vị trí encounter order của output |
| `sorted` | Theo comparator, stable cho ordered source | Có thể cần buffer/sort/merge |
| `distinct` | Giữ bản đầu theo `equals` | Có thể phải phối hợp để giữ ổn định |
| `limit(n)` | Prefix `n` phần tử | Có thể tốn phối hợp để giữ đúng prefix |
| `findFirst` | Phần tử đầu thỏa điều kiện | Có thể tốn chi phí tìm đúng đầu |
| `findAny` | Bất kỳ phần tử | Không hứa phần tử đầu; có thể thuận lợi hơn cho parallel |
| `forEach` | Không hứa thứ tự thực thi | Side effect có thể xen kẽ |
| `forEachOrdered` | Tuân encounter order | Có thể giảm mức song song của action |
| `unordered()` | Bỏ ràng buộc encounter order | Không phải shuffle; có thể giúp một số stateful operations |

### 20.1. Stateful lambda trong parallel Stream là rủi ro

Đoạn sau có vấn đề:

```java
Set<String> seen = new HashSet<>();

List<Event> unique = events.parallelStream()
        .filter(e -> seen.add(e.eventId()))
        .toList();
```

Đây là **anti-pattern**. `HashSet` không thread-safe, và predicate có trạng thái ngoài. Đổi thành concurrent set có thể tránh data race cụ thể nhưng **không làm chính sách first-seen thành có thứ tự**: phần tử được xử lý ở thread chạy trước có thể không phải phần tử đầu theo encounter order.

Hãy dùng một thuật toán có chính sách chọn bản ghi rõ, hoặc đưa dedup vào stage có hợp đồng thứ tự phù hợp.

### 20.2. Comparator phải không phụ thuộc state đang thay đổi

Nếu comparator đọc một mức ưu tiên từ map mutable bị cập nhật trong lúc sort, quan hệ so sánh có thể thay đổi giữa các lần gọi, gây kết quả khó dự đoán hoặc vi phạm hợp đồng comparator.

Tạo **snapshot ưu tiên/khóa sort** trước rồi sort theo dữ liệu ổn định. Tư duy pure function làm phép biến đổi dễ chạy trên parallel stream **khi luật và hợp đồng API cho phép**, nhưng không khiến mọi pipeline tự nhiên phù hợp song song.

## 21. Kết quả bất biến và bảo toàn thứ tự là hai hợp đồng độc lập

Cần phân biệt hai câu:

1. “Caller **không sửa được collection**.”
2. “Caller **duyệt collection theo thứ tự nào**.”

Một `Map.copyOf(linkedHashMap)` cho map không sửa được nhưng **không hứa** iteration order như `LinkedHashMap` nguồn.

Một `Collections.unmodifiableMap(new LinkedHashMap<>(source))` có thể cung cấp cả hai: wrapper không cho mutation qua API Map, và backing map do hàm tự sở hữu giữ insertion order. Nhưng nhớ rằng `Collections.unmodifiableMap` là **view**, không phải deep immutable copy; nếu backing map bị giữ và sửa ở nơi khác, view phản ánh thay đổi. Ví dụ chính tránh điều đó bằng cách không công bố backing map cho ai khác.

### 21.1. List bất biến cũng cần phần tử bất biến

`List.copyOf`, `Stream.toList` và `Collectors.toUnmodifiableList` không tự deep-copy object mutable. Nếu một `Event` chứa `AtomicInteger` hoặc `StringBuilder`, việc thay đổi field bên trong có thể làm một comparator đang sort nhìn thấy giá trị khác nhau theo thời gian.

Để giữ kết quả tái lập, **bất biến ở cấp giá trị được dùng làm khóa sort/dedup** là phần quan trọng nhất.

### 21.2. Map equality không đo thứ tự iteration

Hai map có cùng entries nhưng iteration order khác nhau vẫn có thể `equals` theo hợp đồng Map. Nếu requirement là “khóa O1 phải trước O2”, test cần kiểm tra:

```java
assertEquals(
        List.of("O1", "O2"),
        new ArrayList<>(groups.keySet())
);
```

Không chỉ `assertEquals(expectedMap, actualMap)` rồi suy ra thứ tự đã đúng.

## 22. Kiểm thử JUnit 5: thứ tự là một phần của đặc tả

Đặt chương trình `CollectionOrderingDemo.java` trong nguồn chính. Bộ kiểm thử sau dùng JUnit Jupiter và đặt trong `CollectionOrderingDemoTest.java` ở cùng package.

Đặc biệt, các test **không** bắt `HashSet` hay `findAny` phải trả một thứ tự cố định ngoài hợp đồng. Chúng kiểm tra **thứ tự khi API bảo đảm**, **ngữ nghĩa chọn bản ghi** và **giá trị khi thứ tự bị thay đổi có chủ đích**.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;

class CollectionOrderingDemoTest {

    private static List<CollectionOrderingDemo.Event> sample() {
        return CollectionOrderingDemo.sampleEvents();
    }

    private static List<String> ids(
            List<CollectionOrderingDemo.Event> events
    ) {
        return events.stream()
                .map(CollectionOrderingDemo.Event::eventId)
                .toList();
    }

    private static List<Integer> indexes(
            List<CollectionOrderingDemo.Event> events
    ) {
        return events.stream()
                .map(CollectionOrderingDemo.Event::sourceIndex)
                .toList();
    }

    private static CollectionOrderingDemo.Event newEvent(
            String id,
            String order,
            String timestamp,
            int sourceIndex,
            CollectionOrderingDemo.Action action
    ) {
        return new CollectionOrderingDemo.Event(
                id,
                order,
                Instant.parse(timestamp),
                sourceIndex,
                action
        );
    }

    @Test
    void arrivalOrderIsNotChronologicalOrder() {
        var arrival = sample();

        assertEquals(
                List.of("E3", "E4", "E2", "E2", "E1", "E5"),
                ids(arrival)
        );

        assertEquals(
                List.of(0, 1, 2, 3, 4, 5),
                indexes(arrival)
        );
    }

    @Test
    void mapPreservesOrderedSourcePositions() {
        assertEquals(
                List.of(
                        "E3:PACKED",
                        "E4:SHIPPED",
                        "E2:PAID",
                        "E2:PAID",
                        "E1:CREATED",
                        "E5:REFUNDED"
                ),
                CollectionOrderingDemo.labels(sample())
        );
    }

    @Test
    void filterKeepsRelativeEncounterOrder() {
        var orderOne = sample().stream()
                .filter(e -> e.orderId().equals("O1"))
                .toList();

        assertEquals(
                List.of("E3", "E4", "E1"),
                ids(orderOne)
        );
    }

    @Test
    void orderedFlatMapKeepsOuterThenInnerOrder() {
        var result = List.of("AB", "CD").stream()
                .flatMap(s -> List.of(
                        s.substring(0, 1),
                        s.substring(1, 2)
                ).stream())
                .toList();

        assertEquals(
                List.of("A", "B", "C", "D"),
                result
        );
    }

    @Test
    void distinctRetainsFirstEqualValuesInOrderedList() {
        var result = List.of(
                "B", "A", "B", "C", "A"
        ).stream().distinct().toList();

        assertEquals(
                List.of("B", "A", "C"),
                result
        );
    }

    @Test
    void recordDistinctDoesNotDeduplicateByEventId() {
        // Hai event E2 khác sourceIndex => record khác.
        var result = sample().stream()
                .distinct()
                .toList();

        assertEquals(6, result.size());
    }

    @Test
    void explicitFirstSeenPolicyKeepsFirstIdOccurrence() {
        var result =
                CollectionOrderingDemo.firstSeenById(
                        sample()
                );

        assertEquals(
                List.of("E3", "E4", "E2", "E1", "E5"),
                ids(result)
        );

        assertEquals(
                List.of(0, 1, 2, 4, 5),
                indexes(result)
        );
    }

    @Test
    void lastSeenKeepsLastValueButOriginalKeyPosition() {
        var result =
                CollectionOrderingDemo.lastSeenById(
                        sample()
                );

        assertEquals(
                List.of("E3", "E4", "E2", "E1", "E5"),
                ids(result)
        );

        assertEquals(
                List.of(0, 1, 3, 4, 5),
                indexes(result)
        );
    }

    @Test
    void latestEventTimeIsDifferentFromLastArrival() {
        var newer = newEvent(
                "E9", "O9", "2026-01-01T10:10:00Z",
                0, CollectionOrderingDemo.Action.SHIPPED
        );

        var olderReceivedLast = newEvent(
                "E9", "O9", "2026-01-01T10:00:00Z",
                1, CollectionOrderingDemo.Action.CREATED
        );

        var events = List.of(newer, olderReceivedLast);

        assertEquals(
                olderReceivedLast,
                CollectionOrderingDemo
                        .lastSeenById(events).get(0)
        );

        assertEquals(
                newer,
                CollectionOrderingDemo
                        .latestById(events).get(0)
        );
    }

    @Test
    void latestByIdHasDeterministicTimestampTieBreak() {
        var result =
                CollectionOrderingDemo.latestById(
                        sample()
                );

        assertEquals(
                List.of("E3", "E4", "E2", "E1", "E5"),
                ids(result)
        );

        // E2 index 3 thay cho E2 index 2 cùng timestamp.
        assertEquals(3, result.get(2).sourceIndex());
    }

    @Test
    void chronologicalSortChangesOrderIntentionally() {
        var original = sample();

        var chronological =
                CollectionOrderingDemo.chronological(
                        original
                );

        assertEquals(
                List.of("E1", "E2", "E2", "E3", "E4", "E5"),
                ids(chronological)
        );

        assertEquals(
                List.of(4, 2, 3, 0, 1, 5),
                indexes(chronological)
        );

        // Không sửa danh sách đầu vào.
        assertEquals(
                List.of("E3", "E4", "E2", "E2", "E1", "E5"),
                ids(original)
        );
    }

    @Test
    void stableSortKeepsEqualTimestampOrderWhenOrdered() {
        var first = newEvent(
                "EA", "O1", "2026-01-01T10:00:00Z",
                7, CollectionOrderingDemo.Action.CREATED
        );

        var second = newEvent(
                "EB", "O1", "2026-01-01T10:00:00Z",
                3, CollectionOrderingDemo.Action.PAID
        );

        // Comparator cố ý chỉ xét timestamp.
        Comparator<CollectionOrderingDemo.Event> byTimeOnly =
                Comparator.comparing(
                        CollectionOrderingDemo.Event::occurredAt
                );

        var sorted = List.of(first, second).stream()
                .sorted(byTimeOnly)
                .toList();

        assertEquals(
                List.of(first, second),
                sorted
        );
    }

    @Test
    void totalComparatorBreaksTimestampTies() {
        var first = newEvent(
                "EA", "O1", "2026-01-01T10:00:00Z",
                7, CollectionOrderingDemo.Action.CREATED
        );

        var second = newEvent(
                "EB", "O1", "2026-01-01T10:00:00Z",
                3, CollectionOrderingDemo.Action.PAID
        );

        var result = List.of(first, second).stream()
                .sorted(CollectionOrderingDemo.BY_EVENT_TIME)
                .toList();

        assertEquals(
                List.of(second, first),
                result
        );
    }

    @Test
    void sortingBeforeLimitFindsEarliestEvents() {
        var firstTwo =
                CollectionOrderingDemo.earliest(
                        sample(), 2L
                );

        assertEquals(
                List.of("E1", "E2"),
                ids(firstTwo)
        );

        assertEquals(
                List.of(4, 2),
                indexes(firstTwo)
        );
    }

    @Test
    void limitBeforeSortOnlySortsArrivalPrefix() {
        var firstTwo =
                CollectionOrderingDemo.sortFirstArrivals(
                        sample(), 2L
                );

        assertEquals(
                List.of("E3", "E4"),
                ids(firstTwo)
        );

        assertNotEquals(
                CollectionOrderingDemo.earliest(
                        sample(), 2L
                ),
                firstTwo
        );
    }

    @Test
    void distinctBeforeLimitDiffersFromLimitBeforeDistinct() {
        assertEquals(
                List.of("E3", "E4", "E2", "E1"),
                CollectionOrderingDemo
                        .firstNUniqueIds(sample(), 4L)
        );

        assertEquals(
                List.of("E3", "E4", "E2"),
                CollectionOrderingDemo
                        .uniqueIdsAmongFirstN(sample(), 4L)
        );
    }

    @Test
    void zeroLimitReturnsEmptyList() {
        assertEquals(
                List.of(),
                CollectionOrderingDemo.earliest(
                        sample(), 0L
                )
        );

        assertEquals(
                List.of(),
                CollectionOrderingDemo
                        .firstNUniqueIds(sample(), 0L)
        );
    }

    @Test
    void negativeLimitIsRejectedByTheDomainApi() {
        assertThrows(
                IllegalArgumentException.class,
                () -> CollectionOrderingDemo.earliest(
                        sample(), -1L
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> CollectionOrderingDemo
                        .uniqueIdsAmongFirstN(
                                sample(), -1L
                        )
        );
    }

    @Test
    void eventLatestByTimeIsNotLastArrival() {
        var lastArrival =
                CollectionOrderingDemo
                        .lastArrivalForOrder(
                                sample(), "O1"
                        ).orElseThrow();

        var latestByTime =
                CollectionOrderingDemo
                        .latestForOrder(
                                sample(), "O1"
                        ).orElseThrow();

        assertEquals(
                CollectionOrderingDemo.Action.CREATED,
                lastArrival.action()
        );

        assertEquals(
                CollectionOrderingDemo.Action.SHIPPED,
                latestByTime.action()
        );
    }

    @Test
    void missingOrderHasNoLastOrLatestEvent() {
        assertTrue(
                CollectionOrderingDemo
                        .lastArrivalForOrder(
                                sample(), "MISSING"
                        ).isEmpty()
        );

        assertTrue(
                CollectionOrderingDemo
                        .latestForOrder(
                                sample(), "MISSING"
                        ).isEmpty()
        );
    }

    @Test
    void findFirstUsesArrivalOrderForOrderedStream() {
        Optional<CollectionOrderingDemo.Event> paid =
                CollectionOrderingDemo
                        .firstArrivalWithAction(
                                sample(),
                                CollectionOrderingDemo.Action.PAID
                        );

        assertEquals(
                2,
                paid.orElseThrow().sourceIndex()
        );
    }

    @Test
    void groupingKeepsFirstSeenKeyOrder() {
        Map<String, List<CollectionOrderingDemo.Event>> groups =
                CollectionOrderingDemo
                        .groupInEncounterOrder(sample());

        assertEquals(
                List.of("O1", "O2"),
                new ArrayList<>(groups.keySet())
        );

        assertEquals(
                List.of("E3", "E4", "E1"),
                ids(groups.get("O1"))
        );

        assertEquals(
                List.of("E2", "E2", "E5"),
                ids(groups.get("O2"))
        );
    }

    @Test
    void chronologicalGroupingKeepsPerGroupTimeOrder() {
        var groups =
                CollectionOrderingDemo
                        .groupChronologically(sample());

        assertEquals(
                List.of("O1", "O2"),
                new ArrayList<>(groups.keySet())
        );

        assertEquals(
                List.of("E1", "E3", "E4"),
                ids(groups.get("O1"))
        );

        assertEquals(
                List.of("E2", "E2", "E5"),
                ids(groups.get("O2"))
        );
    }

    @Test
    void groupAndListsAreUnmodifiable() {
        var groups =
                CollectionOrderingDemo
                        .groupInEncounterOrder(sample());

        assertThrows(
                UnsupportedOperationException.class,
                () -> groups.put("NEW", List.of())
        );

        assertThrows(
                UnsupportedOperationException.class,
                () -> groups.get("O1").clear()
        );
    }

    @Test
    void listOutputsAreUnmodifiable() {
        var output =
                CollectionOrderingDemo.chronological(
                        sample()
                );

        assertThrows(
                UnsupportedOperationException.class,
                () -> output.clear()
        );

        var unique =
                CollectionOrderingDemo.firstSeenById(
                        sample()
                );

        assertThrows(
                UnsupportedOperationException.class,
                () -> unique.clear()
        );
    }

    @Test
    void parallelToListPreservesOrderedResult() {
        var source = sample();

        assertEquals(
                CollectionOrderingDemo.labels(source),
                CollectionOrderingDemo.parallelLabels(
                        source
                )
        );
    }

    @Test
    void sortingAndGroupingHaveRepeatablePureOutputs() {
        var source = sample();

        assertEquals(
                CollectionOrderingDemo.chronological(source),
                CollectionOrderingDemo.chronological(source)
        );

        assertEquals(
                CollectionOrderingDemo
                        .groupInEncounterOrder(source),
                CollectionOrderingDemo
                        .groupInEncounterOrder(source)
        );

        // Map.equals kiểm tra entries; test riêng key order.
        assertEquals(
                new ArrayList<>(
                        CollectionOrderingDemo
                                .groupInEncounterOrder(source)
                                .keySet()
                ),
                new ArrayList<>(
                        CollectionOrderingDemo
                                .groupInEncounterOrder(source)
                                .keySet()
                )
        );
    }

    @Test
    void inputValidationRejectsInvalidMetadata() {
        assertThrows(
                IllegalArgumentException.class,
                () -> newEvent(
                        "BAD ID", "O1",
                        "2026-01-01T10:00:00Z",
                        0,
                        CollectionOrderingDemo.Action.CREATED
                )
        );

        assertThrows(
                IllegalArgumentException.class,
                () -> newEvent(
                        "E9", "O1",
                        "2026-01-01T10:00:00Z",
                        -1,
                        CollectionOrderingDemo.Action.CREATED
                )
        );
    }

    @Test
    void functionsSnapshotMutableSourceBeforeOutput() {
        var mutable =
                new ArrayList<>(sample());

        var result =
                CollectionOrderingDemo.firstSeenById(
                        mutable
                );

        mutable.clear();

        assertEquals(5, result.size());
        assertEquals(
                List.of("E3", "E4", "E2", "E1", "E5"),
                ids(result)
        );
    }

    @Test
    void orderedTakeWhileIsNotFilter() {
        var values = List.of(1, 2, 5, 3, 1);

        assertEquals(
                List.of(1, 2),
                values.stream()
                        .takeWhile(n -> n < 5)
                        .toList()
        );

        assertEquals(
                List.of(1, 2, 3, 1),
                values.stream()
                        .filter(n -> n < 5)
                        .toList()
        );
    }

    @Test
    void joiningDependsOnEncounterOrder() {
        var values = List.of("A", "B", "C");

        assertEquals(
                "A/B/C",
                values.stream()
                        .collect(Collectors.joining("/"))
        );

        assertEquals(
                "C/B/A",
                List.of("C", "B", "A").stream()
                        .collect(Collectors.joining("/"))
        );
    }

    @Test
    void treeSetCanTreatDifferentStringsAsSame() {
        Set<String> ordered =
                new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

        ordered.add("book");
        ordered.add("BOOK");

        assertEquals(1, ordered.size());
    }

    @Test
    void linkedHashSetKeepsFirstInsertionPosition() {
        Set<String> seen = new LinkedHashSet<>(
                List.of("B", "A", "B", "C")
        );

        assertEquals(
                List.of("B", "A", "C"),
                new ArrayList<>(seen)
        );
    }

    @Test
    void toMapWithoutMergeRejectsDuplicateKeys() {
        record Product(String sku, long priceVnd) {}

        var products = List.of(
                new Product("BOOK", 100_000L),
                new Product("BOOK", 120_000L)
        );

        assertThrows(
                IllegalStateException.class,
                () -> products.stream()
                        .collect(Collectors.toMap(
                                Product::sku,
                                Product::priceVnd
                        ))
        );
    }

    @Test
    void findAnyOnlyPromisesAValidMatchingElement() {
        var match = sample().parallelStream()
                .filter(e ->
                        e.action() ==
                        CollectionOrderingDemo.Action.PAID
                )
                .findAny();

        assertTrue(match.isPresent());
        assertEquals(
                CollectionOrderingDemo.Action.PAID,
                match.orElseThrow().action()
        );

        // Không assert sourceIndex = 2 hay 3:
        // findAny không hứa một đại diện cụ thể.
    }
}
```

### 22.1. Vì sao không tạo test “HashSet phải duyệt A, B, C”?

Bởi đó **không phải hợp đồng Java**. Một test như vậy có thể xanh trên máy phát triển nhưng thất bại ở môi trường khác, hoặc vô tình “khóa” code vào chi tiết implementation.

Bộ test nên bảo vệ những tính chất mà ứng dụng thật cần:

- Tập phần tử bằng nhau (không quan tâm thứ tự) → so sánh tập.
- Danh sách có thứ tự → so sánh List và vị trí.
- Map có thứ tự khóa → kiểm tra `keySet()` trong một danh sách có thứ tự.
- Cần chọn bản mới nhất → kiểm tra `occurredAt` và tie-breaker.
- Cho phép một đại diện bất kỳ → kiểm tra đại diện **hợp lệ**, không assert cố định một lần chạy.

### 22.2. Vì sao test không cố ép `parallelStream` có thứ tự gọi callback?

Vì đó là **thứ tự thực thi**, không phải thứ tự giá trị output. Test `parallelToListPreservesOrderedResult` chỉ xác minh hợp đồng đầu ra của `toList` khi nguồn có encounter order.

Nếu ứng dụng cần side effect đúng thứ tự, hãy điều phối effect ở shell và kiểm thử hiệu ứng qua giao diện được kiểm soát, không dựa trên một tập log do nhiều thread in ra ngẫu nhiên.

### 22.3. Test kết quả có cùng giá trị chưa đủ cho độ bền vận hành

Hai phiên bản sequential/parallel có thể trả List giống nhau nhưng:

- CPU/GC khác.
- Các callback I/O chạy với số lần khác trong những pipeline được tối ưu hoặc retry.
- Đường lỗi và thời điểm exception phát sinh khác nếu mapper có bug.
- Bộ nhớ trung gian do `sorted`/`distinct` khác.
- Tranh chấp với common fork-join pool hoặc nguồn dữ liệu thay đổi đồng thời khác.

Vì vậy, kiểm thử tính đúng và benchmark tài nguyên phải là **hai vòng đánh giá riêng**.

## 23. Thứ tự của lỗi và chiến lược fail-fast

Giả sử cần kiểm tra từng đơn hàng và **trả lỗi đầu tiên**.

Với một `List` có thứ tự:

```text
[OrderA, OrderB, OrderC]
```

“Lỗi đầu tiên” có thể mang nghĩa:

- Lỗi ở **vị trí sớm nhất của input**.
- Lỗi có **mức nghiêm trọng cao nhất**.
- Lỗi có **timestamp sớm nhất**.
- Lỗi được **phát hiện xong trước nhất** khi xử lý song song.

Bốn thứ này có thể khác nhau.

### 23.1. Nếu lỗi đầu tiên theo input là hợp đồng

Có thể dùng một loop:

```java
for (Order order : orders) {
    Result<ValidatedOrder> outcome =
            validate(order);

    if (outcome.isFailure()) {
        return outcome.error();
    }
}
```

Đây là **pseudocode Java**: `Order`, `Result`, `ValidatedOrder` và `validate` là API miền cần định nghĩa riêng. Loop làm rõ **thứ tự input** và điểm dừng; một Stream phức tạp với side effect hoặc parallel execution có thể khiến ý nghĩa lỗi đầu tiên khó theo dõi.

### 23.2. Nếu cần tất cả lỗi

Tích lũy `List<Problem>` kèm index/khóa dòng rõ ràng. Có thể duyệt tuần tự hoặc xử lý song song rồi **sort lỗi theo index được giữ từ input** trước khi trả về cho người dùng.

Không nên để “thứ tự thread hoàn thành” quyết định thứ tự hiển thị lỗi trừ khi đó là requirement có chủ đích.

### 23.3. Với Result/Optional, thứ tự ghép vẫn có ý nghĩa

Trong chuỗi:

```text
parse → validate → price → render
```

`flatMap` trên Result thường dừng ở lỗi đầu tiên của **đường biến đổi phụ thuộc**. Nếu đổi vị trí `validate` với `price`, bạn có thể **thay lỗi nào được thấy đầu** hoặc gọi một bước chưa có tiền điều kiện hợp lệ.

**Thứ tự toán tử là một phần hợp đồng lỗi**, không chỉ hợp đồng danh sách.

## 24. Tính thuần, dữ liệu bất biến và deterministic ordering

Một pipeline có thể dễ suy luận nếu:

- Nguồn là **snapshot bất biến**.
- Mapper/comparator/predicate không có side effect.
- Quy tắc sort/merge/tie-breaker được định nghĩa tường minh.
- Nguồn có encounter order khi kết quả phụ thuộc prefix.
- Thao tác dedup có định danh và chính sách đại diện rõ.
- Không dùng giá trị thay đổi theo clock hoặc trạng thái global trong comparator.
- Không dựa vào iteration order của collection không có hợp đồng.
- Lỗi và overflow được xử lý theo hợp đồng.

### 24.1. Bất biến dữ liệu không tự tạo thứ tự

Một `Set.of("A","B","C")` là một tập không sửa được, nhưng **không bảo đảm thứ tự iteration A-B-C**.

### 24.2. Có order chưa chắc có tính thuần

`ArrayList` có thứ tự vị trí, nhưng callback `map(e -> repository.save(e))` vẫn có hiệu ứng.

### 24.3. Có tính thuần chưa chắc thứ tự kết quả được xác định

Một pipeline thuần duyệt `HashSet` và trả `List` có thể không có thứ tự đầu ra được bảo đảm. Tính thuần là vấn đề **phụ thuộc đầu vào/trạng thái và effect**; deterministic output order còn yêu cầu **hợp đồng sắp thứ tự**.

## 25. Hiệu năng và bộ nhớ: order thường có giá

Các độ phức tạp điển hình với `n` phần tử (phụ thuộc implementation và dữ liệu):

| Phép | Thời gian tham khảo | Bộ nhớ/đánh đổi |
| --- | --- | --- |
| `map`/`filter` tuần tự | `O(n)` | Có thể duyệt streaming, chỉ giữ output nếu terminal materialize |
| `distinct` dùng hash | Trung bình gần `O(n)` | Cần giữ những giá trị đã thấy; hash/equals quan trọng |
| `sorted` | Thường `O(n log n)` | Stateful; thường cần buffer phần tử |
| `groupingBy` hash-map | Trung bình gần `O(n)` | Cần lưu buckets và phần tử nhóm |
| `TreeMap` insert `n` khóa | `O(n log n)` | Duy trì thứ tự khóa |
| `LinkedHashMap.putIfAbsent` `n` phần tử | Trung bình gần `O(n)` | Lưu tất cả khóa đại diện |
| `max`/`min` | `O(n)` | Chỉ giữ ứng viên hiện tại trong duyệt tuần tự |
| Top-K bằng heap kích thước `k` | `O(n log k)` | `O(k)` heap, cần sort kết quả cuối khi muốn thứ tự xác định |
| `limit(n)` trên ordered parallel | Tùy pipeline | Có thể phải đồng bộ/buffer để giữ prefix |
| `forEachOrdered` trên parallel | Tùy pipeline | Có thể giảm khả năng chạy action song song |

Đây là **phân tích định tính**, không phải benchmark cho máy cụ thể. Các operation stateful có thể bị ảnh hưởng bởi nguồn Stream, pipeline trước/sau và terminal operation; không dựa vào một công thức duy nhất để dự đoán toàn bộ execution plan.

### 25.1. Bảo toàn correctness trước khi tối ưu order

Nếu người dùng cần “10 giao dịch đầu tiên theo thời gian hợp lệ”, không thể chuyển sang `unordered().limit(10)` chỉ để giảm overhead: đó là **yêu cầu khác**.

Nếu người dùng chỉ cần “10 mẫu bất kỳ để đo hiệu năng”, pipeline unordered có thể là một lựa chọn được cho phép. Hãy ghi rõ trong API/tài liệu rằng danh sách đại diện **không có thứ tự định danh**.

### 25.2. Khi nào cần benchmark?

Khi dữ liệu đủ lớn hoặc latency/throughput quan trọng, đo:

- Sort toàn bộ hay heap top-K.
- `HashMap`/`LinkedHashMap`/`TreeMap`.
- Ordered parallel `distinct` và unordered parallel `distinct`.
- Pipeline eager qua `List` so với streaming/lazy.
- Chi phí `List.copyOf` tại mỗi boundary.
- Tác động của comparator có parse/format nặng.
- Thời gian xử lý và bộ nhớ ở trường hợp nhiều duplicate/timestamp tie.

Dùng workload đại diện, warmup/JIT hợp lý và framework benchmark thích hợp như JMH. **Không thay đổi ngữ nghĩa chỉ vì một microbenchmark tốt hơn**.

## 26. Một quy trình refactor an toàn cho collection transformations

Khi chuyển một đoạn loop sang Stream hoặc đổi thứ tự các operation, nên làm theo trình tự:

1. **Định nghĩa nguồn:** List, Set, Map, database query hay luồng ngoài? Có encounter order không?
2. **Viết contract đầu ra:** cùng thứ tự nguồn, sort theo giá, time order hay chỉ là tập phần tử?
3. **Định nghĩa unique:** theo `equals`, theo business key, theo version hay theo ID?
4. **Định nghĩa đại diện:** first-seen, last-arrival, latest-time hay highest-priority?
5. **Định nghĩa tie-breaker:** các khóa bằng nhau được phân giải ra sao?
6. **Kiểm tra vị trí `filter`/`distinct`/`sorted`/`limit`** bằng ví dụ có duplicate và input lệch thứ tự.
7. **Kiểm tra điều kiện dừng:** cần prefix, phần tử đầu, bất kỳ phần tử hay tất cả?
8. **Kiểm tra collector:** map/set có order không, list có immutable không?
9. **Kiểm tra reduction laws:** identity, associativity, liệu order/commutativity có quan trọng?
10. **Kiểm tra effect:** callback có thể bị gọi song song hoặc không đúng thứ tự quan sát?
11. **Đặt regression tests:** dữ liệu lỗi, tie, thứ tự ngược, input rỗng, dữ liệu lớn.
12. **Chỉ sau đó** đo chi phí và cân nhắc `parallel`/`unordered` hoặc cấu trúc dữ liệu khác.

### 26.1. Chọn tên biến mô tả thứ tự

Không nên:

```java
var data2 = events.stream()
        .sorted(...)
        .distinct()
        .toList();
```

khi tên không giúp nói rõ ý nghĩa.

Thay bằng các tên miền:

```java
chronologicalEvents
firstSeenEventPerId
latestEventPerId
firstTenEligibleEvents
groupedByFirstSeenOrder
```

Người đọc sẽ phát hiện sớm khi pipeline tạo **thứ tự khác với điều tên hàm hứa**.

## 27. Bảng quyết định

| Yêu cầu | Cách triển khai đáng xem xét | Kiểm tra quan trọng |
| --- | --- | --- |
| Giữ thứ tự List nhưng đổi giá trị | `map`/`filter` | Source ordered, mapper thuần |
| Lấy bản đầu theo `equals` | `distinct` trên ordered stream | `equals/hashCode` đúng |
| Lấy bản đầu theo business key | `LinkedHashMap.putIfAbsent` | Khóa đúng, order xác định |
| Lấy bản cuối theo arrival | `LinkedHashMap.put` hoặc loop | Map key position không dịch |
| Lấy bản mới nhất theo event time | `max`/`merge` với comparator | Tie-breaker và clock/sequence |
| K phần tử nhỏ nhất | `sorted(...).limit(k)` | Không đảo vị trí limit |
| Xem K phần tử đầu rồi sort | `limit(k).sorted(...)` | Yêu cầu là prefix nguồn |
| Group theo thứ tự gặp khóa | `groupingBy(..., LinkedHashMap::new, toList())` | Sequential ordered source |
| Group theo khóa tăng dần | `TreeMap` | Comparator đúng luật |
| Unique insertion-order | `LinkedHashSet` | Unique theo equals |
| Unique sorted-order | `TreeSet` | Comparator 0 có thể gộp object |
| Tìm giá trị đầu | `findFirst` | Encounter order tồn tại |
| Tìm một giá trị bất kỳ | `findAny` | Mọi đại diện đều hợp lệ |
| Kiểm tra có tồn tại | `anyMatch` | Không dùng reduce để đòi short-circuit |
| In theo encounter order | `forEachOrdered` | Không tự giải quyết I/O transaction |
| Tính số lượng/tập không cần order | Tập hợp hoặc unordered pipeline | Xác nhận order thật sự không quan trọng |
| Phân trang dữ liệu thay đổi | ORDER BY xác định + cursor/snapshot | Tránh duplicate/missing do concurrent writes |
| Audit/event sourcing | Sequence có thẩm quyền + dedup + transition | Không lấy arrival/time sort làm causal truth |

## 28. Những hiểu lầm thường gặp

**“Collection không sửa được thì chắc chắn có thứ tự cố định.”** Sai. `Set.of`/`Map.copyOf` không bảo đảm iteration order.

**“HashMap luôn trả theo thứ tự thêm vào trong lần chạy của tôi.”** Không có hợp đồng đó.

**“HashSet tạo thứ tự ngẫu nhiên.”** Không được bảo đảm ngẫu nhiên hay shuffle; chỉ không cam kết iteration order.

**“List và Set giống nhau vì đều là collection.”** Không. List là chuỗi có vị trí; Set định nghĩa tính duy nhất, implementation cụ thể có thể có order hoặc không.

**“map/filter luôn đổi thứ tự.”** Không trên ordered stream với mapper/predicate bình thường; chúng giữ encounter order của các phần tử còn tồn tại trong kết quả.

**“flatMap luôn trộn ngẫu nhiên kết quả child.”** Không. Trên outer và inner ordered streams, thứ tự nối có hợp đồng theo encounter order.

**“`distinct` hiểu mã SKU của record.”** Không, nó dùng `equals`; các record cùng SKU nhưng khác trường vẫn không bằng nhau.

**“`distinct` luôn chọn bản đầu trong mọi source.”** Chỉ có bảo đảm về đại diện xuất hiện đầu cho **ordered stream**.

**“`sorted` là stable nên không cần tie-breaker.”** Sai nếu cần xác định thứ tự giữa comparator ties từ nguồn unordered hoặc giữa các snapshot khác nhau.

**“Đổi `sorted().limit(n)` thành `limit(n).sorted()` chỉ là tối ưu.”** Sai, hai yêu cầu khác nhau.

**“`limit(n).distinct()` luôn cho n giá trị duy nhất.”** Sai, prefix có thể chứa duplicate.

**“`filter` và `takeWhile` giống nhau.”** Sai. `takeWhile` xử lý prefix của ordered stream.

**“`unordered()` làm randomize kết quả.”** Không. Nó chỉ nới ràng buộc encounter order.

**“`findAny` trên parallel luôn lấy phần tử đầu tiên.”** Không; đó là hợp đồng của `findFirst` trên ordered stream.

**“`forEachOrdered` đảm bảo exactly-once gửi email.”** Không; nó không quản lý transaction, retry hay idempotency.

**“groupingBy mặc định tạo LinkedHashMap.”** Không có bảo đảm loại map/thứ tự khóa như vậy.

**“groupingByConcurrent là thay thế không khác nghĩa cho groupingBy.”** Không; collector concurrent/unordered có hợp đồng khác.

**“Dùng `Map.copyOf(LinkedHashMap)` sẽ giữ insertion order.”** Không được bảo đảm.

**“Thay value trong LinkedHashMap sẽ đưa key xuống cuối.”** Không trong insertion-order mode mặc định.

**“`TreeSet` chỉ bỏ những phần tử mà `equals` coi là bằng.”** Không; comparator `compare==0` có thể làm hai object khác nhau bị gộp.

**“Kết quả của Map.equals giống nhau nghĩa là iteration order giống nhau.”** Không; map equality không quan sát thứ tự khóa.

**“Một reduce associative luôn không quan tâm thứ tự phần tử.”** Không; associativity khác commutativity.

**“Cộng double có tính kết hợp như cộng số thực toán học.”** Không chính xác với floating-point rounding.

**“Đến cuối danh sách là sự kiện mới nhất.”** Không khi message có thể đến trễ.

**“Sort theo timestamp đủ để tạo causal order trong hệ phân tán.”** Không nếu clock skew, missing sequence hoặc event version chưa được xét.

**“Stream song song luôn trả list không theo thứ tự.”** Không. `toList` trên ordered stream vẫn giữ encounter order dù callback thực thi song song.

**“Đã có Stream tức mọi callback pure.”** Không. Lambda có thể ghi shared state hoặc đọc dữ liệu mutable.

**“Bài test xanh với thứ tự HashSet nghĩa là Java hứa thứ tự đó.”** Không. Test không nên khóa hành vi không thuộc hợp đồng.

**“Cứ dùng parallel và unordered cho nhanh.”** Không nếu thứ tự là một phần yêu cầu nghiệp vụ và chi phí chưa được đo.

## 29. Checklist trước khi triển khai

- [ ] Tôi biết **encounter order** của nguồn có được bảo đảm không.
- [ ] Tôi phân biệt encounter order với iteration order, sort order và event time.
- [ ] Tôi không xem order của `HashMap`/`HashSet` là hợp đồng.
- [ ] Tôi biết cách bảo toàn order khi đi từ List sang kết quả List.
- [ ] Tôi chọn `LinkedHashSet` hay `TreeSet` theo mục đích thay vì tiện tay.
- [ ] Nếu dùng `distinct`, tôi biết `equals` hay khóa định danh được sử dụng.
- [ ] Tôi định nghĩa đại diện first-seen/last-arrival/latest-time rõ ràng.
- [ ] Comparator có tie-breaker khi yêu cầu deterministic output.
- [ ] Tôi không phụ thuộc sort stability của unordered source để tạo thứ tự tuyệt đối.
- [ ] Tôi đã kiểm tra `sorted().limit` so với `limit().sorted`.
- [ ] Tôi đã kiểm tra `distinct().limit` so với `limit().distinct`.
- [ ] Tôi không thay `filter` bằng `takeWhile` khi không có ý nghĩa prefix.
- [ ] Tôi dùng `findFirst` nếu thật sự cần phần tử đầu.
- [ ] Tôi dùng `findAny` chỉ khi chọn bất kỳ là hợp lệ.
- [ ] Nếu grouping, tôi phân biệt **thứ tự khóa nhóm** với **thứ tự values trong nhóm**.
- [ ] Nếu trả Map bất biến có order, tôi không dùng `Map.copyOf` rồi mặc định thứ tự được giữ.
- [ ] Tôi kiểm tra luật comparator và ảnh hưởng của `TreeSet` khi comparator trả 0.
- [ ] Tôi không dùng stateful predicate bên ngoài trong parallel Stream.
- [ ] Tôi không che side effect bắt buộc trong `peek`/`map`.
- [ ] Tôi hiểu `forEachOrdered` không tạo transaction.
- [ ] Tôi biết phép reduce có associative/commutative không, và kết quả có nhạy thứ tự không.
- [ ] Tôi không dùng timestamp đơn độc thay causal sequence khi nghiệp vụ cần event sourcing.
- [ ] Tôi có test so sánh cả **giá trị lẫn vị trí** khi output order quan trọng.
- [ ] Tôi có test với duplicate keys, timestamp ties, input đảo thứ tự, empty input và limit biên.
- [ ] Tôi chỉ tối ưu bằng unordered/parallel sau khi kiểm chứng semantics và đo workload thật.

## 30. Bài tập vận dụng

### Bài 1 — Ba loại thứ tự

Giải thích khác nhau giữa **encounter order**, **iteration order** và **sort order**. Cho ví dụ List, HashSet và TreeSet. Từ nào biểu diễn thứ tự thời gian nghiệp vụ?

### Bài 2 — Dùng `map` trên List

Cho `["b","a","c"]`, dùng `map(String::toUpperCase)`. Dự đoán output và giải thích vì sao vị trí tương đối được giữ.

### Bài 3 — Lọc không sort

Cho `[5,2,5,1,4]`, lấy các giá trị lẻ bằng `filter`. Có kết quả nào được sort tự động không? So sánh với việc gọi `sorted` thêm vào.

### Bài 4 — FlatMap có thứ tự

Cho `[["A","B"],["C"],["D","E"]]`. Dùng Stream `flatMap(List::stream)` để nối. Nếu outer List là một Set không có order, có thể hứa kết quả chuỗi nào không?

### Bài 5 — Distinct và record

Cho hai `Product("BOOK",100000)` và `Product("BOOK",120000)`. Tại sao `distinct` không loại một record? Thiết kế hàm dedup theo SKU có chính sách giữ bản đầu.

### Bài 6 — LinkedHashSet

Tạo `LinkedHashSet` từ `["B","A","B","C","A"]`. Dự đoán iteration order. Thay bằng `HashSet` và giải thích điều nào không còn được bảo đảm.

### Bài 7 — TreeSet case-insensitive

Thêm `"book"` và `"BOOK"` vào TreeSet dùng `String.CASE_INSENSITIVE_ORDER`. Vì sao chỉ còn một giá trị dù `String.equals` phân biệt hai chuỗi?

### Bài 8 — Stable sort và tie-breaker

Có ba sản phẩm cùng giá nhưng khác SKU. Sort theo giá trên List ordered. Vì sao stable sort giữ thứ tự ties? Nếu nguồn ban đầu là HashSet, muốn thứ tự deterministic phải làm gì?

### Bài 9 — Comparator overflow

Viết một comparator bằng `a.priority-b.priority`. Tìm trường hợp gây overflow int. Thay bằng `Integer.compare` hoặc `Comparator.comparingInt`.

### Bài 10 — Top hai giá trị

Với `[9,1,7,3]`, tính:

```java
stream.sorted().limit(2)
stream.limit(2).sorted()
```

Giải thích yêu cầu nghiệp vụ khác nhau của hai kết quả.

### Bài 11 — Distinct và limit

Với `[2,2,3,4]`, tính:

```java
stream.distinct().limit(2)
stream.limit(2).distinct()
```

Khi nào một API cần đúng **hai giá trị duy nhất**, khi nào cần **duy nhất trong hai bản tin đầu tiên**?

### Bài 12 — Filter và takeWhile

Với `[1,2,5,3,1]`, so sánh `filter(x<5)`, `takeWhile(x<5)` và `dropWhile(x<5)`. Tại sao thứ tự input là thành phần quan trọng của hai thao tác cuối?

### Bài 13 — FindFirst hoặc FindAny

Tạo ordered List `[1,4,6,8]`. Tìm số chẵn bằng `findFirst` và `findAny` trong parallel Stream. Bạn có thể assert chính xác đáp án nào? Vì sao?

### Bài 14 — Short-circuit

Dùng `anyMatch` để kiểm tra có số lớn hơn 100. Tại sao không thay bằng `reduce` nếu bạn muốn predicate không được gọi sau khi đã tìm thấy phần tử thỏa?

### Bài 15 — ForEachOrdered

Cho List `["A","B","C"]`, so sánh `parallelStream().forEach` với `forEachOrdered`. Mục tiêu nào cho phép dùng `forEach` không thứ tự? Vì sao cả hai không tự giải quyết gửi email exactly-once?

### Bài 16 — Unordered không phải shuffle

Gọi `unordered()` trước `distinct()`. Giải thích API đã bỏ ràng buộc nào và vì sao không thể dùng nó để tạo thứ tự ngẫu nhiên công bằng.

### Bài 17 — Dữ liệu sự kiện nhận trễ

Dùng `CollectionOrderingDemo.sampleEvents()`, tìm event cuối theo arrival của `O1` và event mới nhất theo occurredAt. Vì sao chúng khác nhau? Nếu hệ thống thực có sequence riêng, nên chọn chính sách nào?

### Bài 18 — Hai bản gửi lại

Với hai `E2` có cùng timestamp nhưng sourceIndex khác nhau, so sánh `firstSeenById`, `lastSeenById` và `latestById`. Vì sao không được coi sourceIndex cục bộ là global causal order?

### Bài 19 — Group key order

Dùng `groupingBy(Event::orderId)` và `groupingBy(Event::orderId, LinkedHashMap::new, toList())`. Cái nào có thể dựa vào insertion-order của khóa? Nếu muốn key sort alphabetically, dùng cấu trúc nào?

### Bài 20 — Bất biến với order

Một hàm tạo `LinkedHashMap` rồi trả `Map.copyOf(...)`. Nếu requirement cần iteration order, vì sao không nên dựa vào bản sao này? Viết lại bằng snapshot `LinkedHashMap` chỉ sở hữu nội bộ và `Collections.unmodifiableMap`.

### Bài 21 — Map equals và iteration order

Tạo hai `LinkedHashMap` cùng entries nhưng thứ tự chèn khác nhau. So sánh `map1.equals(map2)` và `new ArrayList<>(map1.keySet())`. Từ đó thiết kế test đúng cho yêu cầu thứ tự khóa.

### Bài 22 — Duplicate keys trong toMap

Tạo hai Product cùng SKU khác giá. Gọi `Collectors.toMap(Product::sku,Product::price)`. Dự đoán exception. Thêm merge function giữ bản đầu, rồi bản cuối; vì sao cần nguồn ordered nếu semantics là first/last?

### Bài 23 — Recency không phải insertion order

Dùng `LinkedHashMap.put` hai lần trên khóa A với giá trị khác nhau. Kiểm tra thứ tự key không đổi. Nếu muốn sort các value theo thời gian cập nhật, đề xuất comparator/sequence.

### Bài 24 — Phân trang

Một API lấy 20 dòng của trang 3 từ database. Tại sao cần `ORDER BY` có khóa tie-breaker? Nếu có insert trong khi người dùng chuyển trang, phân trang offset có thể gây gì? Đề xuất keyset/cursor với snapshot/version.

### Bài 25 — Chuỗi gộp theo thứ tự

Dùng `Collectors.joining("/")` ghép `["root","src","App.java"]`. Đổi thứ tự input. Vì sao phép nối chuỗi có tính kết hợp nhưng không giao hoán?

### Bài 26 — Phép cộng double

Tính `(1e16 + -1e16) + 1` và `1e16 + (-1e16 + 1)`. Tại sao kết quả floating-point có thể khác? Đề xuất chính sách tổng tiền với `BigDecimal` hoặc kiểu tiền tệ có đơn vị.

### Bài 27 — Stateful predicate

Một developer viết `parallelStream().filter(e -> seen.add(e.id()))` với HashSet chia sẻ. Liệt kê data race và vấn đề first-wins. Thay bằng thuật toán dedup theo key có hợp đồng rõ.

### Bài 28 — Kiểm thử ties

Tạo ba event có cùng timestamp. Sắp theo timestamp đơn thuần rồi thêm `sourceIndex` và `eventId` làm tie-break. Viết JUnit test so sánh vị trí; tại sao không kiểm tra thứ tự HashSet cố định?

### Bài 29 — Biên của limit

Kiểm tra `earliest(events,0)`, `earliest(events,-1)` và `earliest(events,100)` khi nguồn có ít hơn 100 phần tử. Có cần chuẩn hóa limit âm thành 0 không hay từ chối rõ lỗi? Chọn hợp đồng và bảo vệ bằng test.

### Bài 30 — Design review tổng hợp

Một hệ thống nhận 1 triệu sự kiện từ nhiều shard, có timestamp lệch, duplicate ID, payload cần audit và API phân trang. Người phát triển đề xuất:

```text
HashSet<Event>
  → parallelStream()
  → unordered()
  → distinct()
  → sorted(byTimestamp)
  → limit(100)
  → forEach(saveToDatabase)
```

Hãy phân tích từng điểm:

1. HashSet làm mất thứ tự nguồn nào?
2. `distinct` theo equals có xử lý duplicate event ID không?
3. Sort timestamp có đủ bảo đảm causal order không?
4. Không có tie-breaker sẽ ảnh hưởng top-100 thế nào?
5. `limit(100)` dựa trên kết quả trước nó có nghĩa gì?
6. `forEach(saveToDatabase)` có bảo đảm transaction/idempotency không?
7. Nếu cần báo lỗi đầu tiên theo input, parallel pipeline có phù hợp không?
8. Nên lưu snapshot, sắp theo authoritative sequence và xử lý lỗi ở boundary nào?
9. Chỉ số hiệu năng nào có thể đo sau khi semantics đã đúng?
10. Những regression tests nào cần chạy trên input đảo thứ tự, timestamp tie và duplicate?

### Câu hỏi tự kiểm tra

**Tại sao `sorted().limit(10)` và `limit(10).sorted()` không chỉ là hai cách viết khác nhau của cùng một phép tính?**

Vì **toán tử thay đổi tập phần tử được xét**. Cách thứ nhất sort **toàn bộ các ứng viên** rồi lấy 10 phần tử đầu theo comparator — có thể là “10 giao dịch sớm nhất”. Cách thứ hai chỉ lấy **10 phần tử đầu của nguồn** rồi sort trong đúng 10 phần tử ấy — có thể là “sắp xếp 10 bản tin đến đầu”. Khi nguồn chưa được sort, hai tập kết quả có thể khác nhau, không chỉ khác thứ tự hiển thị.

## 31. Tổng kết

Giữ hoặc thay đổi thứ tự trong một pipeline collection phải là **quyết định có chủ đích**, không phải hiệu ứng phụ ngẫu nhiên của việc chọn một API.

1. **Xác định thứ tự đang nói tới.** Encounter order của List, iteration order của Set/Map, thứ tự comparator, thời gian sự kiện và thứ tự callback thực thi **không đồng nghĩa**.
2. **Đọc luật của từng phép biến đổi.** `map`/`filter` thường giữ relative order của ordered source; `distinct` giữ đại diện đầu khi source ordered; `sorted` tạo thứ tự mới; `limit`/`takeWhile` phụ thuộc prefix; `findAny` không hứa phần tử đầu.
3. **Đừng đổi thứ tự toán tử tùy tiện.** `sorted().limit` khác `limit().sorted`; `distinct().limit` khác `limit().distinct`; đổi `filter` và `takeWhile` có thể đổi tập kết quả. Refactor phải bảo toàn **ngữ nghĩa nghiệp vụ**, không chỉ kiểu compile.
4. **Chọn collection/collector theo hợp đồng đầu ra.** `LinkedHashMap`/`LinkedHashSet` có insertion order; `TreeMap`/`TreeSet` có comparator order; `HashMap`/`HashSet` không hứa iteration order. Bất biến container và thứ tự là hai hợp đồng riêng; `Map.copyOf` không tự giữ insertion order.
5. **Thận trọng với parallelism và effect.** Parallel Stream có thể chạy callback không theo thứ tự dù `toList` giữ ordered output. `unordered` không shuffle, `forEachOrdered` không thay thế transaction, và callback stateful làm suy luận khó khăn.
6. **Đưa tính xác định vào dữ liệu.** Nếu cần latest, first, top-K hoặc phân trang, hãy chọn khóa, comparator, tie-breaker và phiên bản/snapshot đáng tin. Thời gian đến không bằng thời gian xảy ra; timestamp chưa chắc là causal sequence.
7. **Kiểm thử luật thứ tự như một phần contract.** Test phải kiểm tra vị trí khi order quan trọng, kiểm tra tập giá trị khi order không quan trọng, và không đòi bảo đảm mà API không cung cấp.

Với lập trình hàm, mục tiêu không phải tạo chuỗi method dài nhất. Mục tiêu là **biểu diễn phép biến đổi bằng những hàm có đầu vào/đầu ra rõ, giữ đúng dữ liệu và không che giấu tác dụng phụ**. Một pipeline tốt là pipeline mà người đọc có thể trả lời: **“Giá trị nào được giữ, giá trị nào bị loại, cái nào đứng trước, vì sao đứng trước, và quyết định ấy có còn đúng khi chạy song song hay thay nguồn dữ liệu không?”**
