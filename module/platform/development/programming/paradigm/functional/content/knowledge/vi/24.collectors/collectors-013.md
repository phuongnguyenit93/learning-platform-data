# Khả năng thay đổi, thứ tự và hợp đồng của kết quả thu thập

Trong Java Stream API, hai pipeline có thể xử lý **cùng một tập dữ liệu** và cho ra các phần tử giống nhau, nhưng **hợp đồng của kết quả** lại khác nhau: danh sách có cho phép `add` không? Các phần tử có giữ đúng thứ tự nguồn không? Map có trả khóa theo thứ tự cố định không? Kết quả có còn thay đổi nếu dữ liệu đầu vào bị sửa không? Và những hành vi vừa thấy trong một bản JDK có thật sự được API bảo đảm?

Đây là bài học trong chương **Collector** thuộc module **`FUNCTIONAL_PROGRAMMING`**. Ta dùng tư duy lập trình hàm để tách **phép tính trên dữ liệu** khỏi **quyền sửa dữ liệu**, đồng thời hiểu vì sao tính bất biến, hàm thuần và hợp thành rất hữu ích khi thiết kế báo cáo, API hoặc pipeline song song. Mục tiêu không phải thuộc tên collector, mà là **chọn collector theo hợp đồng cần công bố**.

Sau bài này, bạn có thể:

- Phân biệt **khả năng sửa cấu trúc collection**, **snapshot độc lập**, **bất biến của phần tử** và **an toàn đa luồng**.
- So sánh `Stream.toList()`, `Collectors.toList()`, `toCollection`, `toSet` và các collector tạo kết quả không cho sửa.
- Xác định khi nào encounter order được giữ và khi nào thứ tự duyệt `Map`/`Set` **không được bảo đảm**.
- Thiết kế kết quả `Map<K, List<V>>` với **thứ tự, tính duy nhất và khả năng thay đổi** được nêu rõ.
- Xử lý trùng khóa, giá trị `null`, các collector chạy song song và trạng thái mutable mà không dựa vào hành vi tình cờ.
- Xây một báo cáo Java 17 có hợp đồng đầu ra minh bạch, kèm cách kiểm tra những cam kết ấy.

## 1. Ba câu hỏi độc lập về kết quả thu thập

Giả sử một danh sách tên được xử lý qua Stream:

```java
List<String> names = List.of("Lan", "An", "Minh");

List<String> result = names.stream()
        .filter(name -> name.length() >= 3)
        .toList();
```

Để hiểu kết quả, cần hỏi riêng ba điều:

1. **Có thể thay đổi collection không?** Ví dụ `result.add("Bình")` có hợp lệ không?
2. **Thứ tự các phần tử được quy định ra sao?** `Lan` đứng trước `Minh` vì encounter order hay chỉ vì may mắn?
3. **Hợp đồng API nói gì?** Việc JDK đang trả một lớp danh sách cụ thể có nghĩa bạn được dựa vào tên lớp, khả năng serialize hay identity của nó không?

Một chiều thứ tư thường xuất hiện khi dữ liệu chứa đối tượng mutable: **các phần tử bên trong có thể thay đổi được không?** Danh sách không cho `add` vẫn có thể chứa một `StringBuilder` bị sửa bởi nơi khác.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Mutability của container** | Có được thêm/xóa/thay thế phần tử không? | `List.add`, `List.set` |
| **Encounter order** | Thứ tự logic của các phần tử trong Stream là gì? | `List.of("A","B")` có thứ tự A rồi B |
| **Iteration order** | Duyệt kết quả `Map`/`Set` theo thứ tự nào? | `TreeMap` theo comparator khóa |
| **Snapshot/aliasing** | Nguồn thay đổi thì kết quả có đổi theo không? | `unmodifiableList(source)` là view |
| **Bất biến sâu** | Các đối tượng phần tử có bị sửa qua tham chiếu khác không? | `List<StringBuilder>` |
| **Thread-safety** | Có thể nhiều luồng truy cập/sửa mà vẫn đúng không? | `ArrayList` không tự đồng bộ |

**Các trục này không thay thế nhau.** Một `TreeMap` có thứ tự khóa nhưng mặc định vẫn sửa được. Một danh sách không cho sửa vẫn có thể giữ các đối tượng phần tử mutable. Một `ConcurrentHashMap` hỗ trợ truy cập đồng thời nhưng không có thứ tự duyệt khóa theo alphabet.

## 2. `Stream.toList()` và `Collectors.toList()`: cùng tên, khác hợp đồng

Hai cách thường gặp:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> source = List.of("  Java  ", "  FP  ");

List<String> a = source.stream()
        .map(String::strip)
        .toList();

List<String> b = source.stream()
        .map(String::strip)
        .collect(Collectors.toList());

System.out.println(a); // [Java, FP]
System.out.println(b); // [Java, FP]
```

Cả hai đều tạo `List<String>` với các phần tử theo encounter order của nguồn này. Nhưng **không được đồng nhất hợp đồng**:

| Đặc điểm | `Stream.toList()` (Java 16+) | `Collectors.toList()` |
| --- | --- | --- |
| Cách dùng | **Terminal method** của `Stream` | **Collector** truyền vào `collect` |
| Thứ tự phần tử | Theo encounter order, **nếu Stream có thứ tự** | Gom phần tử theo encounter order đối với Stream có thứ tự |
| Có cho sửa kết quả? | **Không**; thao tác mutator ném `UnsupportedOperationException` | **Không có bảo đảm** về khả năng sửa |
| Loại list cụ thể | Không cam kết | Không cam kết |
| Khả năng serialize/thread-safety | Không cam kết | Không cam kết |
| Phần tử mutable có được sao chép sâu? | Không | Không |
| Có bảo đảm một đối tượng list mới/identity ổn định? | Không nên dựa vào identity | Không nên dựa vào identity/lớp cài đặt |

**Thí nghiệm hành vi được hợp đồng bảo đảm:**

```java
List<Integer> fixed = List.of(1, 2, 3).stream().toList();

// Ném UnsupportedOperationException theo hợp đồng:
// fixed.add(4);
```

Với `Collectors.toList()`, một số phiên bản JDK có thể trả `ArrayList` có thể sửa, nhưng **tài liệu API không hứa điều đó**. Vì vậy, đoạn mã sau không phải thiết kế tốt nếu điều kiện “sửa được” là bắt buộc:

```java
List<Integer> unspecified = List.of(1, 2, 3)
        .stream()
        .collect(Collectors.toList());

// Không được dựa vào việc luôn sửa được:
// unspecified.add(4);
```

Nếu cần kết quả sửa được, hãy **nói rõ ngay trong collector**.

## 3. Muốn danh sách có thể sửa: `toCollection`

`Collectors.toCollection(Supplier<C>)` cho phép yêu cầu một loại collection cụ thể:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.stream.Collectors;

ArrayList<String> editable = List.of("Lan", "An")
        .stream()
        .collect(Collectors.toCollection(ArrayList::new));

editable.add("Minh");

System.out.println(editable); // [Lan, An, Minh]
```

Ở đây kiểu kết quả và ý định rất rõ:

- `ArrayList::new` yêu cầu collector tạo `ArrayList` làm container tích lũy.
- Các phần tử được thêm theo encounter order của một nguồn `List` có thứ tự.
- Kết quả là `ArrayList`, nên có thể dùng những thao tác sửa cấu trúc mà `ArrayList` hỗ trợ.

Một ví dụ khác nếu cần collection có thứ tự thêm và loại bỏ trùng:

```java
import java.util.LinkedHashSet;
import java.util.Set;

Set<String> uniqueInEncounterOrder = List.of("B", "A", "B", "C")
        .stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));

System.out.println(uniqueInEncounterOrder); // [B, A, C]
```

`LinkedHashSet` có iteration order theo thứ tự chèn. Với nguồn có encounter order, phép thu thập ở ví dụ giữ thứ tự **lần xuất hiện đầu tiên** của từng giá trị, nên `B` không bị đưa vào lần thứ hai.

**Lưu ý:** Collection có thể sửa không phải mục tiêu mặc định của mọi báo cáo. Nếu đầu ra chỉ dùng để đọc, việc công bố một `ArrayList` mutable cho mọi bên gọi làm tăng khả năng dữ liệu bị sửa ngoài ý muốn.

## 4. Muốn danh sách không cho sửa: lựa chọn và giới hạn

Có hai công cụ phổ biến:

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> a = List.of(" A ", " B ").stream()
        .map(String::strip)
        .toList();

List<String> b = List.of(" A ", " B ").stream()
        .map(String::strip)
        .collect(Collectors.toUnmodifiableList());
```

Cả hai cho danh sách không hỗ trợ sửa cấu trúc. Nhưng chúng có khác biệt về **null** và bối cảnh sử dụng:

- `Stream.toList()` có thể chứa phần tử `null` theo hợp đồng của phương thức này.
- `Collectors.toUnmodifiableList()` **từ chối `null`** và ném `NullPointerException` khi thu thập.
- `toUnmodifiableList()` là collector, vì vậy có thể dùng làm **downstream collector** bên trong `groupingBy`, `mapping` hoặc `filtering`.

```java
import java.util.stream.Stream;

List<String> withNull = Stream.<String>of("A", null).toList();
System.out.println(withNull); // [A, null]

// Ném NullPointerException:
// Stream.<String>of("A", null)
//       .collect(Collectors.toUnmodifiableList());
```

Khi cần tạo snapshot từ một danh sách có sẵn, `List.copyOf(source)` cũng trả danh sách không cho sửa và **từ chối null**. Nó thể hiện bản sao dữ liệu ở mức **tham chiếu phần tử**, không sao chép sâu đối tượng mutable.

### 4.1. Danh sách không cho sửa không đồng nghĩa bất biến sâu

```java
import java.util.List;

StringBuilder mutableName = new StringBuilder("Lan");

List<StringBuilder> fixedContainer =
        List.of(mutableName).stream().toList();

mutableName.append(" Anh");

System.out.println(fixedContainer.get(0)); // Lan Anh
```

Không thể gọi `fixedContainer.add(...)`, nhưng vẫn có thể sửa `StringBuilder` qua tham chiếu đã chia sẻ.

Nếu thực sự muốn snapshot tên, chuyển sang `String` bất biến khi thu thập:

```java
List<String> snapshots = List.of(mutableName).stream()
        .map(StringBuilder::toString)
        .toList();

mutableName.append("!");

System.out.println(snapshots); // [Lan Anh]
```

**Khả năng sửa container**, **tính bất biến của phần tử** và **snapshot độc lập** là ba điều phải thiết kế cùng nhau nếu API công bố dữ liệu theo kiểu giá trị.

## 5. View không cho sửa khác với snapshot

Một nguồn sai lầm thường gặp là tin rằng `Collections.unmodifiableList` luôn tạo bản sao.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));

List<String> view = Collections.unmodifiableList(source);
List<String> snapshot = List.copyOf(source);

source.add("B");

System.out.println(view);     // [A, B]
System.out.println(snapshot); // [A]
```

- `view` chỉ cấm sửa **qua tham chiếu view**. Nếu đối tượng `source` còn được ai đó giữ, thay đổi qua nguồn vẫn phản ánh vào view.
- `snapshot` lưu nội dung tại lúc gọi theo nghĩa phần tử được tham chiếu. Thay đổi **cấu trúc** nguồn về sau không làm thay đổi snapshot.

Nếu cần một danh sách duy trì **thứ tự** và không cho sửa, nhưng vẫn muốn điều khiển loại collection lúc sao chép:

```java
List<String> safe = Collections.unmodifiableList(
        new ArrayList<>(source)
);
```

Với `String` bất biến và không để lộ `ArrayList` vừa tạo, kết quả là snapshot thực dụng. Với `List<MutableItem>`, vẫn phải xem xét phần tử mutable.

**Không nên đánh đồng bất biến với thread-safety.** Một view không cho sửa vẫn có thể phản ánh dữ liệu nguồn đang bị nhiều luồng sửa. Ngay cả khi snapshot của collection đã tách biệt, các phần tử mutable dùng chung vẫn có thể bị thay đổi đồng thời.

## 6. `toSet`: loại trùng không có nghĩa là có thứ tự

`Collectors.toSet()` dùng khi đầu ra là **tập hợp phần tử duy nhất**, không yêu cầu giữ phần tử trùng nhau.

```java
import java.util.Set;
import java.util.stream.Collectors;

Set<String> tags = List.of("java", "fp", "java", "stream")
        .stream()
        .collect(Collectors.toSet());

System.out.println(tags.size()); // 3
```

Nhưng không nên dựa vào thứ tự `java, fp, stream` khi duyệt `tags`. `toSet()` **không cam kết** loại Set cụ thể, tính mutable, thread-safety, hoặc iteration order.

Với `toUnmodifiableSet()`:

```java
Set<String> fixedTags = List.of("java", "fp", "java")
        .stream()
        .collect(Collectors.toUnmodifiableSet());

// Không cho thêm hoặc xóa phần tử.
System.out.println(fixedTags.contains("fp")); // true
```

Collector này từ chối phần tử `null`, nhưng vẫn **không hứa thứ tự duyệt**. Ngoài ra, đầu ra không cho sửa của `Set` không làm bất biến một đối tượng mutable nằm bên trong.

Nếu cần **thứ tự chèn**, dùng `toCollection(LinkedHashSet::new)`. Nếu cần **thứ tự so sánh**, dùng `toCollection(TreeSet::new)` với kiểu/comparator phù hợp; hai yêu cầu này khác nhau.

```java
import java.util.LinkedHashSet;
import java.util.TreeSet;

Set<String> firstSeenOrder = List.of("C", "A", "B", "A")
        .stream()
        .collect(Collectors.toCollection(LinkedHashSet::new));
// Iteration: C, A, B

Set<String> alphabetical = List.of("C", "A", "B", "A")
        .stream()
        .collect(Collectors.toCollection(TreeSet::new));
// Iteration: A, B, C
```

**Cẩn thận:** `TreeSet` dùng comparator hoặc natural ordering để quyết định hai phần tử có được coi là trùng hay không. Nếu comparator coi hai giá trị là bằng nhau dù `equals` khác, một giá trị có thể không được thêm vào tập. Hãy đảm bảo quy tắc so sánh phù hợp với ý nghĩa nghiệp vụ.

## 7. Encounter order, iteration order và thứ tự xử lý song song

Một nguồn như `List` có **encounter order**. Nhưng pipeline song song có thể chạy callback của phần tử số 4 trước phần tử số 1.

```java
List<Integer> source = List.of(4, 1, 3, 2);

List<Integer> result = source.parallelStream()
        .map(n -> n * 10)
        .toList();

System.out.println(result); // [40, 10, 30, 20]
```

`Stream.toList()` giữ encounter order nếu Stream có thứ tự, **không phải thứ tự hoàn tất của `map`**. Không nên chèn log hoặc cập nhật biến vào `map` rồi dùng thứ tự log để suy ra thứ tự kết quả.

Đến các dạng map/set, ta phải phân biệt:

```text
Encounter order của nguồn List:
    A → B → C

Thứ tự xử lý callback song song:
    có thể C, A, B

Thứ tự List kết quả từ toList:
    A → B → C

Thứ tự khóa Map mặc định:
    không được cam kết nếu collector không quy định
```

Lưu ý các khái niệm gần nhau nhưng khác nhau:

| Công cụ | Hợp đồng liên quan đến thứ tự |
| --- | --- |
| `sorted(comparator)` | Đặt encounter order theo tiêu chí sắp xếp |
| `unordered()` | Loại bỏ yêu cầu encounter order; **không phải shuffle** |
| `toList()` | Kết quả theo encounter order nếu có |
| `toSet()` | Không cam kết iteration order |
| `toMap(...)` mặc định | Không cam kết loại Map hay thứ tự khóa |
| `forEach(...)` trên Stream song song | Không bảo đảm thứ tự action |
| `forEachOrdered(...)` | Thực hiện action theo encounter order nếu có |

Nếu mục tiêu chỉ là tạo danh sách kết quả, **đừng dùng một `ArrayList` ngoài rồi `parallelStream().forEach(list::add)`**. Cách đó vừa có race condition, vừa không giữ thứ tự. Dùng terminal operation `toList()` hoặc collector phù hợp sẽ đúng ý định hơn.

## 8. `toMap`: hợp đồng về khóa trùng còn quan trọng hơn lớp Map

Một `Map` không thể chứa hai entry có cùng khóa theo `equals`. Do đó khi chuyển một Stream thành Map, cần quyết định **xử lý trùng khóa**.

Giả sử:

```java
record Product(String sku, String category, long priceVnd) {}

List<Product> products = List.of(
        new Product("P1", "BOOK", 100_000),
        new Product("P2", "TECH", 300_000),
        new Product("P3", "BOOK", 150_000)
);
```

Nếu dùng mã `sku` làm khóa và các mã duy nhất:

```java
Map<String, Product> bySku = products.stream()
        .collect(Collectors.toMap(
                Product::sku,
                product -> product
        ));
```

Hợp đồng của overload `toMap(keyMapper, valueMapper)` không cam kết loại Map, tính mutable, thread-safety hoặc iteration order. **Nếu mapper tạo hai khóa bằng nhau, collector ném `IllegalStateException`**.

Lúc đó không thể coi trùng khóa là một chi tiết triển khai. Cần một **chính sách nghiệp vụ**.

### 8.1. Chọn phần tử khi trùng khóa

Khi dùng `category` làm khóa, BOOK xuất hiện hai lần. Ta có thể chọn sản phẩm **giá cao hơn**, với tiêu chí hòa rõ ràng:

```java
import java.util.Comparator;
import java.util.function.BinaryOperator;

Comparator<Product> byPriceThenSku =
        Comparator.comparingLong(Product::priceVnd)
                  .thenComparing(Product::sku);

BinaryOperator<Product> chooseHigher =
        BinaryOperator.maxBy(byPriceThenSku);

Map<String, Product> highestPricedByCategory =
        products.stream().collect(Collectors.toMap(
                Product::category,
                product -> product,
                chooseHigher
        ));

System.out.println(
        highestPricedByCategory.get("BOOK").sku()
); // P3
```

Ở đây **merge function** `chooseHigher` nêu một quy tắc cụ thể, thay vì “giữ phần tử bất kỳ”. Một hàm merge nên có tính chất phù hợp khi phép thu thập được phân chia/gộp, nhất là trong parallel stream. Chọn giá cao hơn theo một comparator nhất quán là cách diễn đạt dễ suy luận hơn một callback dựa vào biến đếm ngoài.

Nếu chủ đích là giữ **phần tử đến đầu tiên** của một Stream có encounter order, có thể dùng `(existing, incoming) -> existing` trong tình huống biết rõ hợp đồng xử lý thứ tự. Tuy vậy, lựa chọn ấy **không phù hợp khi nguồn không có thứ tự** hoặc khi nghiệp vụ cần một quy tắc độc lập với thứ tự. Với dữ liệu quan trọng, ưu tiên tiêu chí lựa chọn rõ ràng như thời gian hoặc độ ưu tiên.

### 8.2. Chọn loại Map và thứ tự khóa

Overload bốn đối số của `toMap` nhận thêm `mapFactory`:

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Product> inInsertionOrder =
        products.stream().collect(Collectors.toMap(
                Product::sku,
                product -> product,
                (oldValue, newValue) -> oldValue,
                LinkedHashMap::new
        ));

System.out.println(inInsertionOrder.keySet());
// [P1, P2, P3] trong pipeline tuần tự có thứ tự ở ví dụ
```

`LinkedHashMap` giữ thứ tự chèn của các khóa. Để duyệt khóa theo alphabet, có thể dùng `TreeMap::new`. Cũng cần hiểu rằng **thứ tự khóa không nói gì về khả năng sửa Map**: các container đó thông thường vẫn mutable.

**Phân biệt:** `toMap` không phải `groupingBy`. Nếu một khóa có nhiều phần tử và mục tiêu là giữ **tất cả**, hãy dùng `groupingBy` với danh sách hoặc downstream collector; đừng vô tình bỏ dữ liệu bằng merge function giữ phần tử đầu/cuối.

## 9. `toUnmodifiableMap` và chính sách null

`Collectors.toUnmodifiableMap` tạo một `Map` **không cho sửa**:

```java
Map<String, Long> pricesBySku = products.stream()
        .collect(Collectors.toUnmodifiableMap(
                Product::sku,
                Product::priceVnd
        ));

System.out.println(pricesBySku.get("P1")); // 100000
```

Những điểm phải nhớ:

- Overload hai đối số ném `IllegalStateException` nếu có **khóa trùng**.
- Bộ thu thập từ chối **khóa hoặc giá trị null**.
- Không cam kết thứ tự duyệt khóa theo encounter order của nguồn.
- Các value mutable, nếu được dùng thay `Long`, vẫn có thể thay đổi trạng thái bên trong.
- Một Map không cho sửa không có nghĩa là mọi đối tượng được nó tham chiếu đều có bất biến sâu.

Nếu cần xử lý khóa trùng với chính sách, có overload nhận merge function. Khi cần **thứ tự khóa cụ thể**, `toUnmodifiableMap` không cung cấp `mapFactory`; hãy tạo Map có thứ tự bằng `toMap(..., mapFactory)` rồi **sao chép và bọc an toàn** theo ranh giới cần công bố.

### 9.1. Null trong các API thu thập

Những công cụ khác nhau có chính sách null khác nhau:

| Công cụ | Chính sách `null` liên quan |
| --- | --- |
| `Stream.toList()` | Có thể chứa phần tử null |
| `Collectors.toUnmodifiableList()` | Từ chối phần tử null |
| `List.copyOf(source)` | Từ chối phần tử null |
| `Collectors.toUnmodifiableSet()` | Từ chối phần tử null |
| `Collectors.toUnmodifiableMap(...)` | Từ chối key hoặc value null |
| `Map.copyOf(source)` | Từ chối key hoặc value null |
| `Collectors.groupingBy(classifier, ...)` | Classifier trả null bị từ chối |

Không nên dựa vào việc một collector khác “tình cờ cho phép null” để xây hợp đồng dữ liệu. Khi null có ý nghĩa nghiệp vụ, hãy làm rõ cách biểu diễn **thiếu dữ liệu** trước khi thu thập, ví dụ dùng một loại khóa riêng hoặc bỏ phần tử có chủ đích.

## 10. `groupingBy`: thứ tự khóa và đặc tính value là hai hợp đồng

`Collectors.groupingBy` thường tạo `Map<K, List<T>>`:

```java
Map<String, List<Product>> byCategory = products.stream()
        .collect(Collectors.groupingBy(Product::category));
```

Ở đây:

- Khóa là danh mục, xác định bởi `Product::category`.
- Value mặc định là danh sách các sản phẩm trong mỗi nhóm.
- Loại Map cụ thể, khả năng sửa và thread-safety **không được bảo đảm**.
- Thứ tự duyệt các khóa **không được bảo đảm** bởi overload mặc định.
- Downstream mặc định theo ý nghĩa là `Collectors.toList()`, **không cam kết tính mutable** của list.

Vì vậy, một API nhận kết quả kiểu `Map<String, List<Product>>` chưa đủ để suy ra rằng: “khóa luôn được sắp”, “value có thể sửa” hoặc “toàn bộ dữ liệu bất biến”.

### 10.1. Chọn thứ tự khóa bằng mapFactory

```java
import java.util.TreeMap;

Map<String, List<Product>> sortedCategories =
        products.stream()
                .collect(Collectors.groupingBy(
                        Product::category,
                        TreeMap::new,
                        Collectors.toList()
                ));

System.out.println(sortedCategories.keySet());
// [BOOK, TECH]
```

Thứ tự này đến từ **TreeMap**, không phải mặc định của `groupingBy`.

Nếu cần thứ tự xuất hiện lần đầu theo nguồn tuần tự, `LinkedHashMap::new` có thể phù hợp; nếu cần alphabet, `TreeMap::new` thường bộc lộ quy tắc rõ hơn.

### 10.2. Downstream quyết định value cho từng nhóm

Không nhất thiết phải lưu `List<Product>`:

```java
Map<String, Long> counts = products.stream()
        .collect(Collectors.groupingBy(
                Product::category,
                TreeMap::new,
                Collectors.counting()
        ));
```

Có thể kết hợp classifier với downstream để tạo số lượng, tổng tiền, danh sách ID hoặc báo cáo riêng cho mỗi nhóm. Khi API yêu cầu value không cho sửa, có thể dùng downstream `toUnmodifiableList` hoặc `collectingAndThen(..., List::copyOf)` **nếu phần tử không null**.

Tuy vậy, khóa nhóm và value phải được xem riêng. **Value không cho sửa không tự làm Map ngoài bất biến.**

## 11. Cách tạo Map nhóm vừa có thứ tự vừa không cho sửa

Giả sử báo cáo cần:

1. **Các khóa danh mục theo alphabet**.
2. **Mã sản phẩm trong mỗi nhóm theo thứ tự từ điển**.
3. **Không cho bên gọi sửa Map hoặc danh sách mã**.
4. Các mã là `String` bất biến.

Ta có thể diễn đạt yêu cầu ở hai tầng:

```java
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

Map<String, List<String>> mutableOuter = products.stream()
        .collect(Collectors.groupingBy(
                Product::category,
                TreeMap::new,
                Collectors.collectingAndThen(
                        Collectors.mapping(
                                Product::sku,
                                Collectors.toList()
                        ),
                        ids -> ids.stream()
                                  .sorted()
                                  .toList()
                )
        ));

Map<String, List<String>> published =
        Collections.unmodifiableMap(new TreeMap<>(mutableOuter));
```

Tại sao phải cân nhắc cả hai tầng?

- `TreeMap::new` ở collector ngoài tạo các khóa theo natural ordering của `String`.
- Downstream `mapping` lấy mã, rồi finisher `sorted().toList()` tạo list đã sắp xếp **không cho sửa**.
- `new TreeMap<>(mutableOuter)` tạo bản sao Map riêng; `Collections.unmodifiableMap` ngăn sửa Map qua tham chiếu công bố.
- Giá trị `String` là bất biến; list cũng không cho sửa, nên việc trả Map này phù hợp để công bố snapshot dữ liệu ví dụ.

**Vì sao không chỉ gọi `Map.copyOf(mutableOuter)`?** Nó tạo Map không cho sửa nhưng **không cam kết iteration order** theo `TreeMap`. Nếu thứ tự khóa là phần của hợp đồng báo cáo, cách giữ một `TreeMap` và bọc bản sao là dễ hiểu hơn.

**Vì sao không chỉ gọi `Collections.unmodifiableMap(mutableOuter)`?** View ấy không cho sửa qua chính nó, nhưng nếu nơi khác vẫn giữ `mutableOuter` và sửa Map sau khi công bố, view cũng phản ánh thay đổi. Sao chép tại ranh giới làm quyền sở hữu rõ ràng hơn.

## 12. Ví dụ hoàn chỉnh Java 17: công bố báo cáo có hợp đồng xác định

Đoạn chương trình dưới đây dùng cùng dữ liệu sản phẩm, rồi tạo cả **danh sách mutable để tiếp tục chỉnh sửa** và **báo cáo chỉ đọc** cho bên ngoài.

Yêu cầu đối với báo cáo:

- Khóa danh mục tăng dần theo alphabet.
- Mỗi danh mục chứa mã `sku` tăng dần.
- Không thể `put`, `remove` hay `add` qua kết quả công bố.
- Được dựng từ dữ liệu giá trị có kiểu `record` chứa `String` và `long`, không chứa trường mutable.

Lưu mã sau thành `CollectorResultContractsDemo.java` và chạy trong Java 17+:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class CollectorResultContractsDemo {

    record Product(String sku, String category, long priceVnd) {}

    static Map<String, List<String>> publicCatalog(
            List<Product> source
    ) {
        Map<String, List<String>> groups = source.stream()
                .collect(Collectors.groupingBy(
                        Product::category,
                        TreeMap::new,
                        Collectors.collectingAndThen(
                                Collectors.mapping(
                                        Product::sku,
                                        Collectors.toList()
                                ),
                                ids -> ids.stream()
                                          .sorted()
                                          .toList()
                        )
                ));

        // Sao chép Map có thứ tự, rồi chỉ công bố view.
        return Collections.unmodifiableMap(new TreeMap<>(groups));
    }

    public static void main(String[] args) {
        List<Product> products = List.of(
                new Product("P3", "BOOK", 150_000),
                new Product("P1", "TECH", 300_000),
                new Product("P2", "BOOK", 100_000)
        );

        ArrayList<String> workingIds = products.stream()
                .map(Product::sku)
                .collect(Collectors.toCollection(ArrayList::new));

        workingIds.add("DRAFT"); // Hợp lệ: danh sách làm việc mutable.

        Map<String, List<String>> catalog =
                publicCatalog(products);

        System.out.println(workingIds);
        // [P3, P1, P2, DRAFT]

        System.out.println(catalog);
        // {BOOK=[P2, P3], TECH=[P1]}

        // Các thao tác sau đều bị từ chối:
        // catalog.put("FOOD", List.of("P4"));
        // catalog.get("BOOK").add("P5");
    }
}
```

### 12.1. Hợp đồng công bố được hiện thực ra sao?

| Yêu cầu | Quyết định trong mã | Phạm vi bảo đảm |
| --- | --- | --- |
| Khóa theo alphabet | `TreeMap` | Thứ tự duyệt khóa theo natural ordering của `String` |
| Mã theo alphabet | `sorted().toList()` | List có thứ tự và không cho sửa |
| Map không cho sửa | `Collections.unmodifiableMap(new TreeMap<>(groups))` | Không sửa qua tham chiếu công bố; không lộ backing Map |
| Không chia sẻ phần tử mutable | `Product` là record chỉ chứa `String` và `long` | Dữ liệu mô hình này không có thành phần mutable |
| Danh sách làm việc được sửa | `toCollection(ArrayList::new)` | Có thể `add`/`remove` theo API của `ArrayList` |

Trong một API thật, có thể trả kiểu `SortedMap<String, List<String>>` nếu cần làm lộ rõ ràng hợp đồng “khóa có thứ tự”. Lúc đó `Collections.unmodifiableSortedMap(new TreeMap<>(groups))` là một lựa chọn phù hợp. Chọn kiểu trả về theo nhu cầu bên gọi, không nhất thiết lộ tất cả khả năng của cấu trúc cài đặt.

**Hạn chế của ví dụ:** Constructor mặc định của record không kiểm tra `null`, mã trùng, số tiền âm hoặc quan hệ giữa danh mục và sản phẩm. Những bất biến đó cần được xác thực tại ranh giới nhập dữ liệu trong ứng dụng thực tế. `sorted()` với dữ liệu `null` có thể ném lỗi và `toList()` không tự xác thực mã sản phẩm.

## 13. Các đặc tính `Collector.Characteristics` có nghĩa gì?

Một `Collector` mô tả cách tạo bộ tích lũy, nhận phần tử, gộp kết quả từng phần và hoàn tất kết quả. Một số collector còn khai báo các đặc tính như:

| Đặc tính | Ý nghĩa chính | Điều **không** suy ra được |
| --- | --- | --- |
| `CONCURRENT` | Có thể gọi accumulator đồng thời trên cùng container kết quả theo điều kiện của collector | Không có nghĩa mọi đối tượng phần tử tự thread-safe |
| `UNORDERED` | Việc thu thập không buộc giữ encounter order | Không có nghĩa dữ liệu đã được đảo ngẫu nhiên |
| `IDENTITY_FINISH` | Có thể coi bước finisher như phép đồng nhất theo hợp đồng | Không có nghĩa kết quả immutable hay thread-safe |

Những cờ này là **hợp đồng về cách thu thập**, không phải một phương pháp kiểm tra việc result có cho phép `add` hay không.

Ví dụ:

```java
var collector = Collectors.toList();
System.out.println(collector.characteristics());
```

Có thể dùng đặc tính để hiểu chiến lược thực thi, nhưng **không** nên suy ra “`IDENTITY_FINISH` thì List có thể sửa” hoặc “`CONCURRENT` thì mọi List bên trong Map đều thread-safe với ứng dụng”.

### 13.1. `groupingByConcurrent` khác `groupingBy`

`groupingByConcurrent` được thiết kế cho việc phân nhóm đồng thời và thường là collector **unordered**:

```java
import java.util.concurrent.ConcurrentMap;

ConcurrentMap<String, Long> concurrentCounts =
        products.parallelStream()
                .collect(Collectors.groupingByConcurrent(
                        Product::category,
                        Collectors.counting()
                ));
```

Nó không hứa hẹn iteration order các khóa và không thích hợp nếu kết quả phải tuân theo encounter order của các phần tử trong list nhóm. Dù trả `ConcurrentMap`, bạn vẫn phải cân nhắc chính sách cập nhật sau thu thập và khả năng mutable của **từng value**.

**Không nhầm “collector quản lý tích lũy an toàn” với “biến mutable ngoài pipeline an toàn”.** Đoạn sau có thể sai khi song song:

```java
List<String> result = new ArrayList<>();

// Không an toàn; nhiều callback cùng sửa ArrayList.
// products.parallelStream()
//         .forEach(product -> result.add(product.sku()));
```

Cách đúng để **thu được danh sách** là để terminal/collector quản lý kết quả:

```java
List<String> safe = products.parallelStream()
        .map(Product::sku)
        .toList();
```

Kết quả `safe` theo encounter order của danh sách nguồn và không cho sửa. Việc mapper được chạy trên những luồng nào **không phải** hợp đồng của danh sách kết quả.

## 14. Tránh tác dụng phụ của callback và hiểu giới hạn snapshot

Phong cách lập trình hàm ưu tiên classifier, mapper, predicate và merge function **thuần**: chúng đọc dữ liệu đầu vào và trả kết quả, không sửa nguồn, không phụ thuộc biến đếm chia sẻ và không gọi I/O làm điều kiện tính đúng.

Ví dụ cần tránh:

```java
int[] seen = {0};

Map<String, Long> result = products.parallelStream()
        .collect(Collectors.groupingBy(
                product -> {
                    seen[0]++; // Race condition: trạng thái chia sẻ.
                    return product.category();
                },
                Collectors.counting()
        ));
```

`groupingBy` không biến tác dụng phụ của classifier thành an toàn. Thứ tự và số lần callback được gọi cũng không nên là dữ liệu nghiệp vụ.

Giải pháp đúng khi muốn số lượng theo danh mục đã có:

```java
Map<String, Long> result = products.parallelStream()
        .collect(Collectors.groupingBy(
                Product::category,
                Collectors.counting()
        ));
```

Collector có quyền sử dụng accumulator mutable **ở bên trong** để tối ưu, rồi trả về kết quả. Sự tồn tại của accumulator mutable không làm cho code gọi collector trở thành bất biến sâu, nhưng nó giúp giới hạn quyền sửa trạng thái khỏi các callback nghiệp vụ.

### 14.1. Một snapshot không tự giải quyết mọi vấn đề đồng thời

Nếu `source` là một `ArrayList` đang bị luồng khác chỉnh sửa **trong lúc stream đang duyệt**, phép thu thập không có bảo đảm sẽ tạo snapshot nguyên tử. Nó có thể quan sát dữ liệu không nhất quán hoặc ném ngoại lệ tùy nguồn.

Nếu cần báo cáo tại một thời điểm logic cụ thể, hãy lấy **snapshot nhất quán** ở ranh giới nguồn (khóa, transaction, cơ chế phiên bản hay dữ liệu bất biến) trước khi thực hiện phép tổng hợp.

Tương tự, `List.copyOf` hoặc `Map.copyOf` không làm các đối tượng phần tử mutable bên trong trở thành bất biến sâu. Khi mô hình nghiệp vụ đòi hỏi tính bất biến, chuyển các đối tượng mutable sang kiểu giá trị an toàn trước khi công bố kết quả.

## 15. Hợp đồng khi dùng phép giảm và tổng hợp số liệu

Một số collector trả một giá trị thay vì collection, như `counting`, `summingLong`, `averagingDouble` hoặc `summarizingLong`. Khi dùng chúng, vẫn có những hợp đồng cần xem xét:

- **Giá trị đầu ra là kiểu gì?** `counting` trả `Long`; `summingLong` trả `Long`; `averagingDouble` trả `Double`.
- **Độ chính xác và tràn số:** tổng trên `long` có thể tràn; tính trung bình bằng `double` có thể sai số dấu phẩy động.
- **Tính xác định khi song song:** phép gộp có cần tính kết hợp hay không, có dựa vào trạng thái ngoài không?
- **Đầu vào rỗng:** đếm và tính tổng có identity phù hợp, còn các phép chọn cực đại/tối thiểu có thể trả `Optional`.

Ví dụ báo cáo tổng theo danh mục:

```java
Map<String, Long> totalValue = products.stream()
        .collect(Collectors.groupingBy(
                Product::category,
                TreeMap::new,
                Collectors.summingLong(Product::priceVnd)
        ));
```

Bản thân `TreeMap` tạo thứ tự khóa, còn `summingLong` xác định value là tổng kiểu `Long`. Điều đó **không** tự xác thực rằng `priceVnd` không âm hoặc tổng không tràn. Một API báo cáo tài chính thật phải có mô hình tiền tệ và chính sách xử lý lỗi phù hợp, thay vì xem `Collector` như bộ kiểm tra nghiệp vụ.

## 16. Chọn collector bằng bảng quyết định

| Nhu cầu đầu ra | Lựa chọn nên xem xét | Lý do |
| --- | --- | --- |
| Danh sách theo encounter order, không cho sửa | `Stream.toList()` | Hợp đồng rõ cho trường hợp đơn giản |
| Danh sách sửa được, cần `ArrayList` | `toCollection(ArrayList::new)` | Chủ động chọn loại container |
| Downstream list không cho sửa, không chứa null | `toUnmodifiableList()` | Phù hợp trong `groupingBy`/`mapping` |
| Set loại trùng, không yêu cầu thứ tự | `toSet()` hoặc `toUnmodifiableSet()` tùy mutability | Không hứa thứ tự duyệt |
| Set giữ thứ tự gặp đầu tiên | `toCollection(LinkedHashSet::new)` | Cấu trúc có insertion order |
| Set theo tiêu chí sắp xếp | `toCollection(TreeSet::new)` | Cấu trúc có comparator/natural order |
| Map khóa duy nhất, không yêu cầu thứ tự | `toMap(key, value)` | Khóa trùng bị từ chối |
| Map có khóa trùng cần chính sách | `toMap(key, value, merge)` | Merge nêu quy tắc rõ ràng |
| Map có iteration order xác định | `toMap(..., mapFactory)` | Chọn `TreeMap` hoặc `LinkedHashMap` |
| Map không cho sửa, khóa/value không null | `toUnmodifiableMap(...)` | Hợp đồng không cho sửa rõ |
| Nhóm theo khóa, value là list | `groupingBy(classifier)` | Không cam kết thứ tự khóa mặc định |
| Nhóm theo khóa, value là số lượng | `groupingBy(classifier, counting())` | Không phải giữ danh sách của từng nhóm |
| Báo cáo nhóm có thứ tự và value không cho sửa | `groupingBy(..., TreeMap::new, downstream)` rồi công bố snapshot an toàn | Quy định cả map ngoài và value |
| Phân nhóm đồng thời, không cần encounter order | `groupingByConcurrent(...)` | Ưu tiên điều kiện đồng thời, chấp nhận unordered |

Không có một collector “tốt nhất” cho mọi trường hợp. **Hợp đồng nghiệp vụ** phải là đầu vào của quyết định chọn API, không phải điều bị suy ra sau khi mã đã chạy.

## 17. Những nhầm lẫn thường gặp

**“`Collectors.toList()` luôn trả `ArrayList` sửa được.”** Không phải cam kết API. Muốn `ArrayList`, hãy dùng `toCollection(ArrayList::new)`.

**“`Stream.toList()` và `Collectors.toUnmodifiableList()` hoàn toàn giống nhau.”** Không: cả hai không cho sửa, nhưng `Stream.toList()` cho phép phần tử null, còn `toUnmodifiableList()` từ chối null.

**“Không cho sửa collection nghĩa là toàn bộ dữ liệu bất biến sâu.”** Không: phần tử mutable vẫn có thể thay đổi qua tham chiếu khác.

**“`Collections.unmodifiableList(source)` tạo snapshot.”** Không: đó là view; nguồn bên dưới vẫn có thể đổi. Muốn snapshot, cần sao chép hoặc dùng cấu trúc bất biến phù hợp.

**“`Collectors.toSet()` luôn trả `HashSet`.”** Không có cam kết về lớp hiện thực hay thứ tự.

**“`TreeMap` làm các danh sách value tự được sắp.”** Không: `TreeMap` chỉ quy định thứ tự khóa; value cần chính sách riêng.

**“`Map.copyOf(treeMap)` luôn giữ thứ tự duyệt khóa của `TreeMap`.”** Không. `Map.copyOf` không cam kết iteration order cụ thể.

**“`groupingBy` luôn trả `HashMap` và list mutable.”** Hợp đồng không cam kết loại map hay mutability của container/value, nên không dùng hành vi quan sát được làm quy tắc API.

**“`toMap` sẽ tự chọn một giá trị khi trùng khóa.”** Overload hai đối số ném `IllegalStateException` khi khóa trùng; nếu muốn chọn, phải có merge policy.

**“Dùng parallel stream là được quyền cập nhật một `ArrayList` bên ngoài.”** Không. Phép thu thập nên để collector quản lý accumulator; callback không được tự chia sẻ mutable state tùy tiện.

**“`IDENTITY_FINISH` nghĩa là đầu ra immutable.”** Không liên quan: đó là đặc tính về finisher, không phải quyền sửa kết quả.

**“`groupingByConcurrent` giữ encounter order.”** Không. Collector này có tính unordered; chỉ dùng khi thứ tự không là yêu cầu cần bảo vệ.

**“Kết quả không cho sửa luôn thread-safe.”** Không nhất thiết: các phần tử mutable, view của nguồn mutable hoặc trạng thái chia sẻ khác vẫn có thể gây lỗi. Bất biến và an toàn đồng thời là những thuộc tính cần kiểm tra riêng.

## 18. Bài tập vận dụng

### Bài 1 — Hợp đồng khác nhau

Với cùng `Stream<String>` có thứ tự, hãy so sánh kết quả từ:

```java
List<String> a = values.stream().toList();

List<String> b = values.stream()
        .collect(Collectors.toList());

ArrayList<String> c = values.stream()
        .collect(Collectors.toCollection(ArrayList::new));

List<String> d = values.stream()
        .collect(Collectors.toUnmodifiableList());
```

Hãy xác định **có thể sửa được hay không**, **có giữ encounter order không** và **có chấp nhận null không** (khi API cam kết). Giải thích vì sao không thể khẳng định `b` luôn sửa được chỉ bằng quan sát một lần chạy.

### Bài 2 — Set có thứ tự

Nguồn là `List.of("B", "A", "B", "C")`. Viết ba phép thu thập: (1) Set không cần thứ tự, (2) Set theo thứ tự xuất hiện đầu tiên, (3) Set tăng dần alphabet. Nêu rõ sự khác nhau của `toSet`, `toCollection(LinkedHashSet::new)` và `toCollection(TreeSet::new)`.

### Bài 3 — Map trùng khóa

Cho hai sản phẩm cùng danh mục BOOK với giá khác nhau. Tại sao `toMap(Product::category, product -> product)` ném lỗi? Hãy viết merge function chọn sản phẩm có giá cao hơn; nếu bằng giá, chọn mã `sku` lớn hơn theo natural ordering. Mục đích của tiêu chí phá hòa là gì khi chạy song song?

### Bài 4 — Báo cáo nhóm có hai cấp thứ tự

Thiết kế `Map<String, List<String>>` chứa mã sản phẩm theo danh mục, với khóa và mỗi danh sách đều tăng dần alphabet, đồng thời không cho sửa. Có thể dựa vào `Map.copyOf` để giữ thứ tự `TreeMap` không? Hãy nêu cách làm rõ hợp đồng khi công bố kết quả.

### Bài 5 — Danh sách không cho sửa nhưng phần tử mutable

```java
StringBuilder item = new StringBuilder("A");
List<StringBuilder> result = List.of(item).stream().toList();

item.append("B");
System.out.println(result.get(0));
```

Hãy dự đoán kết quả, giải thích **aliasing**, rồi thay phần tử `StringBuilder` bằng snapshot `String`.

**Gợi ý:** kết quả in là `AB`; muốn snapshot giá trị, dùng `map(StringBuilder::toString).toList()` khi thu thập.

### Bài 6 — Phân biệt thứ tự và an toàn đồng thời

Một nhóm đề xuất thay:

```java
List<String> output = products.parallelStream()
        .map(Product::sku)
        .toList();
```

bằng:

```java
List<String> output = new ArrayList<>();
products.parallelStream().forEach(p -> output.add(p.sku()));
```

Hãy nêu **hai lỗi thiết kế độc lập** liên quan đến trạng thái và thứ tự. Khi nào `forEachOrdered` phù hợp hơn `forEach`, và vì sao vẫn nên chọn `toList` để tạo dữ liệu kết quả?

### Bài 7 — Hợp đồng API rõ ràng

Một API xuất báo cáo tài chính theo danh mục, yêu cầu:

- Các khóa hiển thị theo alphabet.
- Tổng tiền dùng đơn vị VND, không được vượt phạm vi biểu diễn.
- Bên gọi không thể sửa Map báo cáo.
- Dữ liệu phải biểu diễn đúng trạng thái tại thời điểm chốt báo cáo.

Hãy xác định trách nhiệm của collector, của `mapFactory`, của mô hình số tiền và của ranh giới tạo snapshot dữ liệu. Giải thích tại sao không thể chỉ gọi `Collectors.groupingBy(...)` là đủ.

### Câu hỏi tự kiểm tra

**Một `Map<String, List<String>>` được tạo bằng `groupingBy` có cho phép sửa không? Có giữ thứ tự khóa theo nguồn không?**

**Không thể kết luận chỉ từ kiểu `Map<String, List<String>>` và overload mặc định.** Hợp đồng `groupingBy` không cam kết loại Map, quyền sửa hay thứ tự duyệt các khóa; downstream mặc định cũng không cam kết danh sách có thể sửa. Nếu hệ thống cần một đặc tính cụ thể, phải lựa chọn và công bố nó rõ ràng.

## 19. Tổng kết

**Thu thập dữ liệu không chỉ là chọn hình dạng đầu ra** như `List`, `Set` hoặc `Map`. Nó còn là lựa chọn hợp đồng về **khả năng thay đổi**, **thứ tự**, **giá trị trùng**, **null**, **quyền sở hữu tham chiếu** và cách xử lý khi chạy song song.

Hãy bắt đầu từ những yêu cầu thực tế:

1. Nếu cần dữ liệu kết quả chỉ đọc, ưu tiên API có **cam kết không cho sửa** và kiểm tra tính bất biến của phần tử.
2. Nếu cần cấu trúc sửa được, chọn `toCollection` hoặc loại container tường minh thay vì dựa vào hiện thực mặc định.
3. Nếu thứ tự quan trọng, xác định **thứ tự của phần tử** hay **thứ tự của khóa**, rồi dùng `sorted`, `TreeMap` hoặc `LinkedHashMap` theo đúng mục đích.
4. Nếu có khóa trùng hoặc dữ liệu thiếu, biểu diễn **chính sách xử lý** trong API thay vì để xảy ra ngẫu nhiên.
5. Nếu chạy song song, ưu tiên callback thuần và để collector quản lý trạng thái tích lũy.

Khi hợp đồng của kết quả được diễn đạt rõ, các phép thu thập trở thành phần có thể suy luận và hợp thành của chương trình hàm, thay vì nguồn lỗi âm thầm do mutability, thứ tự hoặc aliasing.
