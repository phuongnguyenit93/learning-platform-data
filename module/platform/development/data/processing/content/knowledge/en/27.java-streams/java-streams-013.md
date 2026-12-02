# Hợp đồng kết quả của Stream.toList và Collectors.toList

> **Chương:** Java Stream  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Giả sử một pipeline Java 17 đọc các giao dịch, chuẩn hóa dữ liệu, lọc trạng thái `PAID` rồi tạo danh sách kết quả để chuyển sang bước làm giàu dữ liệu khách hàng. Người viết có thể chọn một trong hai biểu thức rất giống nhau:

```java
List<Sale> a = sales.stream()
    .filter(s -> s.status() == Status.PAID)
    .toList();

List<Sale> b = sales.stream()
    .filter(s -> s.status() == Status.PAID)
    .collect(Collectors.toList());
```

Hai câu lệnh có thể tạo danh sách chứa **các phần tử bằng nhau và cùng thứ tự**, nhưng không có cùng **hợp đồng về khả năng chỉnh sửa**. Danh sách do `Stream.toList()` trả về là **unmodifiable**: mọi lời gọi mutator trên danh sách đều ném `UnsupportedOperationException`. Còn `Collectors.toList()` **không bảo đảm** danh sách kết quả mutable, không bảo đảm lớp triển khai, khả năng tuần tự hóa hoặc thread-safety; nếu cần một `ArrayList` có thể sửa, phải yêu cầu rõ bằng `Collectors.toCollection(ArrayList::new)` hoặc bản sao được quản lý có chủ đích.

Sự khác biệt có thể gây lỗi khi refactor:

```java
// Trước đây:
List<Sale> selected = sales.stream()
    .filter(this::isPaid)
    .collect(Collectors.toList());

// Một đoạn code phía sau muốn chèn phần tử:
selected.add(supplement);

// Refactor tưởng chỉ rút ngắn cú pháp:
List<Sale> selected = sales.stream()
    .filter(this::isPaid)
    .toList();

// selected.add(supplement); // UnsupportedOperationException.
```

Không chỉ chuyện `add`. Kết quả có thể được trả qua API, cache, chia sẻ giữa thread, serialize, sắp xếp lại, hoặc dùng làm snapshot kiểm chứng. Nếu không nắm hợp đồng, lập trình viên có thể làm lộ một danh sách có thể bị thay đổi ngoài ý muốn, hoặc trái lại cố sửa một danh sách chỉ-đọc và làm pipeline fail ở bước sau.

**Nguyên tắc cốt lõi:** đừng chọn terminal operation theo độ ngắn của cú pháp. Hãy chọn theo **hợp đồng của kết quả**: danh sách có được sửa cấu trúc không, các phần tử có bất biến không, có bảo đảm thứ tự không, có cho phép `null` không, có cần concrete collection type không, ai sở hữu dữ liệu và trạng thái có phải được lưu bền qua retry/checkpoint không.

## 1. Kết quả học tập

Sau bài học này, người học có thể:

1. Phân biệt chính xác hợp đồng `Stream.toList()` với `stream.collect(Collectors.toList())` và cách hai API xuất hiện qua các phiên bản Java.
2. Giải thích **unmodifiable list** khác **immutable elements**, snapshot cấu trúc và unmodifiable view trên danh sách backing.
3. Chọn `Collectors.toCollection(ArrayList::new)` khi cần danh sách mutable có lớp triển khai cụ thể; chọn `Stream.toList()` khi muốn kết quả read-only.
4. So sánh `Collectors.toUnmodifiableList()`, `List.of(...)`, `List.copyOf(...)`, `Collections.unmodifiableList(...)`, nêu rõ chính sách `null` và sao chép.
5. Hiểu encounter order, unordered/parallel streams, sự khác nhau giữa **thứ tự phần tử** và **thứ tự task hoàn thành**.
6. Nhận diện những giả định sai về class name, serializability, object identity, đồng bộ hóa, memory footprint và hiệu năng.
7. Viết ví dụ Java 17 chạy độc lập để kiểm chứng các bất biến: nội dung, thứ tự, tính không thể sửa, nullable elements, shallow snapshot và collector mutable rõ ràng.
8. Thiết kế API nhận/trả `List<T>` có ownership rõ, tránh làm hỏng dữ liệu trong các bước normalize, enrich, dedup, grouping và join.
9. Sử dụng terminal materialization đúng ranh giới trong batch, streaming, phân tán; không nhầm `toList` trong RAM với sink commit/checkpoint.
10. Lập bộ kiểm thử cho việc refactor giữa hai API, đặc biệt các thao tác `add`, `sort`, `replaceAll`, `removeIf`, input `null`, parallel order và replay.

## 2. Định vị hai API trong Java Stream

Java Stream là một chuỗi thao tác **lazy** trên phần tử. Các phép `map`, `filter`, `flatMap`, `distinct`, `sorted` thường là intermediate operations. `toList()` và `collect(...)` là **terminal operations** — chúng tiêu thụ pipeline để tạo kết quả.

```mermaid
flowchart LR
    A["Source: List / file chunk / query result"] --> B["filter: chọn bản ghi"]
    B --> C["map: chuẩn hóa / projection"]
    C --> D["distinct / sorted nếu cần"]
    D --> E{"Terminal operation"}
    E --> F["Stream.toList(): unmodifiable List"]
    E --> G["collect(Collectors.toList()): List, mutability không cam kết"]
    E --> H["collect(toCollection(...)): collection được yêu cầu"]
```

Một ví dụ rõ:

```java
List<String> input = List.of(" hcm ", "HN", " hcm ");

List<String> output = input.stream()
    .map(value -> value.strip().toUpperCase(Locale.ROOT))
    .distinct()
    .toList();
// ["HCM", "HN"]
```

Trong ví dụ này, `map` thay đổi giá trị từng phần tử, `distinct` loại bản trùng theo `equals`, `toList` materialize kết quả. **Không** có bảo đảm `output` là `ArrayList`, và `output.add("DN")` không được phép.

### Các mốc phiên bản cần biết

| API | Phiên bản Java khả dụng | Mục tiêu/hợp đồng cần nhớ |
| --- | --- | --- |
| `Stream.collect(Collector)` cùng `Collectors.toList()` | Java 8+ | Thu kết quả thành `List`, không cam kết mutability/type |
| `Collectors.toCollection(Supplier)` | Java 8+ | Cho phép chỉ định collection factory |
| `Collections.unmodifiableList(List)` | Có trước Stream API | Tạo **view** không sửa được qua wrapper |
| `List.of(...)` | Java 9+ | List unmodifiable, không nhận `null` |
| `List.copyOf(Collection)` | Java 10+ | List unmodifiable, không nhận `null`, copy/snapshot cấu trúc theo contract |
| `Collectors.toUnmodifiableList()` | Java 10+ | List unmodifiable, không nhận phần tử `null` |
| `Stream.toList()` | Java 16+ | List unmodifiable, có encounter order nếu stream có; có thể value-based |

Trong module sử dụng **Java 17**, `Stream.toList()` có sẵn. Nếu dự án còn target Java 8 hoặc Java 11, phải chọn API có sẵn cho target runtime/compiler thực tế; không thể chỉ thay code Java 11 bằng `.toList()` rồi giả định build sẽ thành công.

**Lưu ý thuật ngữ:** `stream.toList()` là method của `Stream<T>` dạng object stream, không phải lời hứa `IntStream/LongStream/DoubleStream` có cùng method trả `List`. Với primitive stream có thể dùng `boxed().toList()` khi cần danh sách wrapper:

```java
List<Integer> numbers = IntStream.range(1, 4)
    .boxed()
    .toList();
// [1, 2, 3]
```

Nếu chỉ muốn tổng, đếm hoặc min/max, đừng box và materialize không cần thiết: dùng terminal reduction như `sum()`/`count()` trên primitive stream.

## 3. Bảng so sánh hợp đồng cốt lõi

| Thuộc tính | `stream.toList()` | `stream.collect(Collectors.toList())` |
| --- | --- | --- |
| Terminal operation | Có | Có, thông qua `collect` |
| Kết quả | `List<T>` | `List<T>` |
| Giữ encounter order nếu có | Có | Có theo contract collector cho ordered stream |
| **Khả năng sửa danh sách** | **Không thể sửa**; mutator ném `UnsupportedOperationException` | **Không có bảo đảm** mutable hay unmodifiable |
| Có thể yêu cầu `ArrayList`? | Không | Không qua `toList()` collector; hãy dùng `toCollection(ArrayList::new)` |
| Lớp triển khai cụ thể | Không cam kết | Không cam kết |
| Serializability của kết quả | Không cam kết | Không cam kết |
| Thread-safety của danh sách trả về | Không tự được bảo đảm là thread-safe cho object graph | Không cam kết thread-safety |
| Object identity | Kết quả **có thể value-based**; tránh `==`, identity hash/synchronization | Không dùng class/identity ngẫu nhiên làm hợp đồng nghiệp vụ |
| Có cần accumulator kiểu collector? | Không cần cung cấp collector | Có collector do `Collectors.toList()` tạo |
| Độ phức tạp/bộ nhớ | Materialize kết quả, phụ thuộc N và pipeline | Materialize kết quả, phụ thuộc N và pipeline |
| Có tự tạo dữ liệu bền/checkpoint? | Không | Không |
| Có làm phần tử T bất biến? | Không | Không |

Hai phép có thể đều bảo toàn **nội dung/encounter order** trong pipeline tuần tự được xác định. Nhưng **“bằng nhau về nội dung” không đồng nghĩa “thay thế được ở mọi nơi”**. Nếu một API downstream dựa vào `list.add`, `sort` hoặc cast sang `ArrayList` thì hai kết quả không có cùng khả năng tương thích.

### Nhận xét về implementation hiện tại

Nhiều bản JDK từng trả `ArrayList` mutable cho `Collectors.toList()`. Đó là **chi tiết triển khai**. Không viết tài liệu hay API theo khẳng định “`Collectors.toList()` luôn trả `ArrayList` và sửa thoải mái”, vì contract không yêu cầu điều ấy.

Tương tự, không dựa vào tên lớp nội bộ của đối tượng trả bởi `Stream.toList()`, hoặc suy kết quả luôn là một loại `ImmutableCollections` cụ thể. JDK có thể thay implementation miễn tuân thủ contract.

## 4. `Stream.toList()`: unmodifiable nghĩa chính xác là gì?

Một danh sách **unmodifiable** là danh sách mà các phương thức biến đổi cấu trúc/trạng thái của chính danh sách không được phép thành công. Với `Stream.toList()`, lời gọi mutator luôn gây `UnsupportedOperationException`:

```java
List<String> regions = Stream.of("HCM", "HN").toList();

regions.add("DN");         // UnsupportedOperationException.
// regions.remove("HN");    // Cũng không được.
// regions.set(0, "DN");    // Cũng không được.
// regions.clear();         // Cũng không được.
```

Đây là các ví dụ **không chạy cùng lúc** vì dòng `add` đầu tiên đã ném exception. Với test, dùng một hàm riêng bắt `UnsupportedOperationException` để kiểm chứng từng trường hợp.

### Những thao tác không được phép

| Thao tác | Lý do |
| --- | --- |
| `list.add(element)` | Thêm phần tử vào danh sách |
| `list.addAll(...)` | Thêm hàng loạt |
| `list.remove(...)` / `removeIf(...)` | Xóa phần tử |
| `list.set(index,value)` | Thay tham chiếu phần tử |
| `list.clear()` | Làm rỗng |
| `list.replaceAll(fn)` | Thay các phần tử theo hàm |
| `list.sort(comparator)` | Thường dùng mutator để đổi thứ tự danh sách |
| `Collections.sort(list)` | Cố sắp lại danh sách |
| `ListIterator.set/add/remove` | Thao tác thay đổi qua iterator |

Không nên suy rằng mutator chỉ thất bại khi làm thay đổi thực tế. Hợp đồng `Stream.toList()` nêu các lời gọi mutator sẽ gây `UnsupportedOperationException`; với các wrapper/unmodifiable collections khác, một số trường hợp biên của default methods có thể có chi tiết riêng. Khi cần bảo đảm kết quả có thể sửa, hãy yêu cầu mutable collection rõ ràng thay vì dựa vào hành vi của một lời gọi “không làm gì”.

### Những thao tác vẫn hợp lệ

```java
List<String> regions = Stream.of("HCM", "HN").toList();

int size = regions.size();             // 2
String first = regions.get(0);         // "HCM"
boolean found = regions.contains("HN");// true

List<String> other = regions.stream()
    .filter(region -> region.startsWith("H"))
    .toList();                         // List unmodifiable mới.
```

Bạn có thể **đọc, duyệt, lọc và tạo kết quả mới**. Unmodifiable không ngăn xử lý dữ liệu; nó chỉ ngăn cập nhật **trực tiếp lên chính danh sách**.

### Phép materialize này là read-only snapshot cấu trúc

Sau khi `toList()` hoàn tất, danh sách không phải một live view của cấu trúc source:

```java
List<String> source = new ArrayList<>();
source.add("HCM");

List<String> result = source.stream().toList();

source.add("HN");
// result vẫn có đúng một phần tử "HCM".
```

Điều này khác với wrapper `Collections.unmodifiableList(source)`, vốn phản ánh thay đổi được thực hiện thông qua tham chiếu `source` gốc. Tuy nhiên, **snapshot ở đây là snapshot của tham chiếu phần tử**, không phải deep copy của mọi object lồng nhau.

## 5. `Collectors.toList()`: “không bảo đảm mutable” là một hợp đồng

Javadoc của `Collectors.toList()` cố ý **không cam kết**:

- Loại class triển khai cụ thể.
- Danh sách kết quả có thể chỉnh sửa hay không.
- Danh sách kết quả có thể serialize hay không.
- Thread-safety của danh sách kết quả.

Điều nên nói trong code review:

> `collect(Collectors.toList())` biểu đạt yêu cầu **thu các phần tử vào một List**. Nó không biểu đạt yêu cầu **tôi cần một ArrayList mutable**.

### Tại sao code sau thường chạy nhưng không nên phụ thuộc?

```java
List<String> values = Stream.of("HCM", "HN")
    .collect(Collectors.toList());

// Trên nhiều JDK, values.add("DN") có thể chạy.
// Nhưng đây KHÔNG phải bảo đảm API của toList collector.
values.add("DN");
```

Ví dụ này chỉ mô tả tình huống thường thấy, không phải test portability. Nếu cần mutability có bảo đảm, thay bằng `Collectors.toCollection(ArrayList::new)`.

### Nếu không cam kết mutable thì có thể dùng làm kết quả đọc không?

Có. `Collectors.toList()` thích hợp khi muốn **một danh sách kết quả** mà downstream chỉ đọc, không phụ thuộc lớp triển khai hoặc mutability. Nhưng trong Java 16+ nếu mục tiêu chỉ đọc và muốn thể hiện rõ danh sách không thể sửa, `Stream.toList()` thường diễn đạt ý định trực tiếp và chặt hơn.

Không suy rằng list từ collector là immutable chỉ vì code của bạn **không có lệnh sửa trong hàm hiện tại**. Một reference được truyền sang nơi khác có thể bị sửa nếu implementation cho phép; cần xác định ownership khi xuất bản qua API.

## 6. Muốn mutable có bảo đảm: `Collectors.toCollection(ArrayList::new)`

Nếu đoạn code phía sau thực sự phải thêm/xóa/sắp xếp lại, dùng collector nói rõ loại collection:

```java
ArrayList<String> editable = Stream.of("HCM", "HN")
    .collect(Collectors.toCollection(ArrayList::new));

editable.add("DN");
editable.remove("HN");
editable.sort(Comparator.naturalOrder());
// editable == ["DN", "HCM"]
```

`Collectors.toCollection(Supplier<C>)` cho phép chỉ định factory tạo collection. Với `ArrayList::new`, bạn yêu cầu một `ArrayList` mới theo contract của supplier và có thể gọi mutator mà `ArrayList` hỗ trợ.

### Có cần `ArrayList` chính xác không?

Nếu downstream yêu cầu một `List` mutable nhưng không cần concrete class, có thể chọn:

```java
List<String> editable = source.stream()
    .collect(Collectors.toCollection(ArrayList::new));
```

Nếu cần thứ tự chèn, một số bài toán dùng `LinkedList`; nếu cần uniqueness, `toCollection(LinkedHashSet::new)` trả `Set` chứ không phải List. Không “cưỡng ép” một `Set` thành List chỉ vì API đang yêu cầu list.

### Tạo bản sao mutable từ `toList()`

```java
List<String> readOnly = source.stream().toList();
List<String> editable = new ArrayList<>(readOnly);

editable.add("DN"); // Được phép.
```

Đây là cách hợp lệ khi một API upstream trả read-only list còn một bước downstream cần working copy. Nó có chi phí copy O(N) và thêm bộ nhớ; nếu luôn cần mutable và chưa có list trung gian, `toCollection(ArrayList::new)` trực tiếp thường rõ nghĩa hơn.

### Không trả working list mutable của bộ phận nội bộ

Một service giữ `ArrayList` để bổ sung kết quả trước khi commit nên cân nhắc xuất bản **bản sao read-only**:

```java
List<PublicRecord> published = new ArrayList<>(working)
    .stream()
    .toList();
```

Đây chỉ là snapshot **của các reference PublicRecord**. Nếu `PublicRecord` là mutable, consumer vẫn có thể thay đổi nội dung bên trong phần tử. Trường hợp cần snapshot nghiệp vụ thực sự bất biến, hãy copy phần tử sang DTO immutable trước khi publish.

## 7. `Collectors.toUnmodifiableList()` và `List.copyOf(...)`

Một lựa chọn gần `Stream.toList()` về khả năng sửa là:

```java
List<String> a = Stream.of("HCM", "HN")
    .collect(Collectors.toUnmodifiableList());

List<String> b = List.copyOf(
    List.of("HCM", "HN")
);

List<String> c = Stream.of("HCM", "HN")
    .toList();
```

Cả ba kết quả đều unmodifiable. Nhưng **khả năng nhận phần tử `null` khác nhau**, và không được xem chúng có cùng implementation type hoặc object identity.

| API | Unmodifiable? | `null` trong phần tử? | Ý định sử dụng |
| --- | --- | --- | --- |
| `Stream.toList()` | **Có** | **Được phép** theo hành vi/hợp đồng Java 17 | Materialize stream dạng read-only |
| `Collectors.toUnmodifiableList()` | **Có** | **Không**; ném `NullPointerException` | Materialize và buộc không có null |
| `List.of(...)` | **Có** | **Không** | Tạo danh sách hằng/nhỏ, không có null |
| `List.copyOf(collection)` | **Có** | **Không** | Tạo bản sao read-only từ collection, kiểm tra null |
| `Collections.unmodifiableList(backing)` | View unmodifiable | Phụ thuộc backing | Bọc một list hiện hữu; thay đổi qua backing vẫn được phản ánh |
| `Collectors.toList()` | **Không cam kết** | Không nên dùng làm chính sách null validation | Materialize List không ràng buộc mutability |
| `toCollection(ArrayList::new)` | Không, mutable | `ArrayList` nhận null | Working list có thể sửa |

**Đừng nói `Stream.toList()` tương đương `Collectors.toUnmodifiableList()` về mọi mặt.** Một danh sách có `null` là ví dụ phản chứng rõ ở Java 17.

### Ví dụ `null` trên Java 17

```java
List<String> withNull = Stream.<String>of(
    "HCM", null, "HN"
).toList();

System.out.println(withNull.get(1)); // null
// withNull.add("DN"); // UnsupportedOperationException.

List<String> noNulls = Stream.of("HCM", "HN")
    .collect(Collectors.toUnmodifiableList());
// noNulls hợp lệ, không thể sửa.
```

Với `Stream.of("HCM", null, "HN").collect(Collectors.toUnmodifiableList())`, collector sẽ ném `NullPointerException`. `List.copyOf(withNull)` cũng ném `NullPointerException`.

### “Có thể chứa null” không có nghĩa dữ liệu đầu vào nên chứa null

Trong DATA_PROCESSING, một `null` có thể là biểu hiện dữ liệu nguồn thiếu/invalid, hoặc một trạng thái nghiệp vụ hợp lệ nếu contract cho phép. Nếu trường như `amount` bắt buộc không được null, **validate và phân loại trước** khi chọn collection materialization. Không dùng việc `Collectors.toUnmodifiableList()` ném NPE như “data quality pipeline” đầy đủ, vì nó không ghi reason code/source position.

```java
List<ValidationResult> decisions = input.stream()
    .map(this::validateAndClassify)
    .toList();
```

Ví dụ minh họa: `validateAndClassify` nên trả một kết quả có kiểu rõ (ví dụ `Valid` / `Invalid(reason)`), không trả `null` để biểu diễn mọi lỗi. Khi đó `toList()` chứa decision objects được phép đọc mà không cần sửa cấu trúc.

## 8. Unmodifiable list khác immutable object graph

Một danh sách có thể **không cho phép `set/add/remove`**, nhưng nếu chứa tham chiếu tới object mutable thì trạng thái object vẫn đổi được.

```java
final class MutableBox {
    String label;
    MutableBox(String label) {
        this.label = label;
    }
}

MutableBox box = new MutableBox("PENDING");

List<MutableBox> snapshot = Stream.of(box)
    .toList();

box.label = "COMMITTED";

System.out.println(snapshot.get(0).label);
// COMMITTED — element vẫn là cùng object mutable.
```

Vì thế:

- **Unmodifiable collection:** không thay cấu trúc hoặc element references qua API list.
- **Immutable element:** object không cho thay đổi trạng thái quan sát được sau khi tạo.
- **Deeply immutable snapshot:** cả cấu trúc lẫn phần tử/các object lồng nhau đều không thay đổi theo hợp đồng.
- **Detached reference snapshot:** một danh sách mới, nhưng có thể chia sẻ các phần tử mutable với source.
- **Durable snapshot:** dữ liệu được ghi bền ở storage cùng version/checksum, có thể phục hồi sau crash.

Chỉ `Stream.toList()` **không biến các khái niệm này thành một**.

### DTO bất biến trong Java 17

Dùng `record` với component bất biến:

```java
record PublishedSale(
    String saleId,
    String region,
    String currency,
    BigDecimal amount
) {}
```

`String` và `BigDecimal` là các kiểu bất biến; do đó record này có thể phù hợp để công bố dữ liệu chỉ-đọc. Nhưng nếu record chứa `List<MutableItem>`, chỉ là bất biến nông. Cần defensive copy phù hợp:

```java
record Report(String id, List<String> tags) {
    Report {
        tags = List.copyOf(tags); // Từ chối null trong tags.
    }
}
```

Nếu `tags` chứa object mutable, `List.copyOf` vẫn không deep-copy chúng. Với array, byte buffer, mutable date hoặc map lồng nhau cần xem xét chiến lược copy/ownership riêng.

### Không dùng unmodifiable list làm khóa chống giả mạo dữ liệu

Một API trả read-only list chưa tự xác thực **schema, business ID, source position hoặc checksum**. Consumer vẫn có thể nhận dữ liệu sai nghiệp vụ hoặc object chứa trường mutable. Đúng “collection contract” và đúng “data contract” là hai kiểm chứng khác nhau.

## 9. View và bản sao: `Collections.unmodifiableList` rất khác `toList`

`Collections.unmodifiableList(backing)` trả một **view** đọc, không sao chép cấu trúc backing. Nếu một chủ thể khác còn tham chiếu tới backing và sửa nó, view thấy sự thay đổi.

```java
List<String> backing = new ArrayList<>(
    List.of("HCM")
);

List<String> view =
    Collections.unmodifiableList(backing);

List<String> detached = backing.stream().toList();

backing.add("HN");

System.out.println(view);     // [HCM, HN]
System.out.println(detached); // [HCM]
```

Cả `view.add(...)` và `detached.add(...)` đều bị chặn, nhưng **khả năng quan sát thay đổi từ backing khác nhau**.

### Vì sao điều này quan trọng với concurrency?

Nếu một thread ghi vào backing mutable trong khi thread khác đọc view, wrapper `unmodifiableList` không tự tạo thread-safety hoặc consistent snapshot. Bạn có thể thấy dữ liệu đổi giữa hai lần đọc.

Nếu cần một snapshot cấu trúc phục vụ báo cáo, tạo list mới tại một ranh giới đồng bộ/transaction/ownership rõ. Sau đó chuyển các phần tử thành object immutable nếu cần đảm bảo dữ liệu không bị sửa gián tiếp.

Không dùng `unmodifiableList` để “đóng băng” object mà code vẫn tiếp tục sửa qua reference gốc.

## 10. Thứ tự phần tử: encounter order và parallel streams

Với một source có encounter order như `List`, cả hai cách thường dùng để materialize danh sách đều giữ **encounter order** theo contract.

```java
List<String> input =
    List.of("a", "b", "c", "d");

List<String> direct = input.stream()
    .map(String::toUpperCase)
    .toList();

List<String> collected = input.stream()
    .map(String::toUpperCase)
    .collect(Collectors.toList());

// direct và collected đều ["A", "B", "C", "D"].
```

### Song song có làm đảo thứ tự trả về?

Với **ordered stream** như `List.parallelStream()`, kết quả `toList()` vẫn theo encounter order dù các task có thể thực thi hoặc hoàn thành lệch thứ tự:

```java
List<Integer> ordered = IntStream.range(0, 100)
    .parallel()
    .boxed()
    .toList();

// ordered bằng [0,1,...,99].
```

Tương tự, `collect(Collectors.toList())` trên một ordered stream tuân thủ ordering semantics của collector. Nhưng **thứ tự của side effects** trong `parallel().forEach(...)` không nhất thiết là encounter order.

### Nguồn không có encounter order

Với `HashSet` hoặc sau `unordered()`, không nên kỳ vọng một thứ tự list xác định:

```java
Set<String> set = new HashSet<>(
    List.of("HCM", "HN", "DN")
);

List<String> output = set.stream().toList();
// Đủ các phần tử, không dựa vào thứ tự cụ thể.
```

`toList()` bảo toàn encounter order **nếu stream có encounter order**; nó **không tự sort** kết quả.

### Sắp xếp trước khi materialize

```java
List<String> sorted = set.stream()
    .sorted()
    .toList();
// ["DN", "HCM", "HN"].
```

Nếu nghiệp vụ cần thứ tự tái lập, đặt `sorted(comparator)` với tie-break phù hợp. Việc chọn `Collectors.toList()` thay cho `Stream.toList()` không tạo ordering mới.

### Unordered + `limit` có thể đổi dữ liệu được chọn

`list.parallelStream().unordered().limit(3).toList()` không phải API để chọn chính xác ba phần tử đầu danh sách nguồn. Khi bỏ encounter order, runtime có thể chọn bất kỳ ba phần tử phù hợp. Kết quả có thể nhanh hơn trong một số workload nhưng không tương đương khi business yêu cầu prefix theo source position.

## 11. Lazy, short-circuit và thời điểm materialization

Cả hai cách đều là terminal operations, nên chúng bắt đầu traversal/đánh giá pipeline khi được gọi. Intermediate operations **lazy**.

```java
Stream<String> pipeline = source.stream()
    .map(String::strip)
    .filter(s -> !s.isBlank());

// Chưa có materialized List ở đây.
List<String> result = pipeline.toList();
```

Một `Stream` không phải reusable collection. Sau `toList` hoặc `collect`, stream đã bị tiêu thụ; không dùng lại cùng stream cho terminal operation khác.

### Terminal operation không đồng nghĩa đã đi qua mọi phần tử

Nếu upstream có `limit(3)`, chỉ cần đủ ba phần tử theo pipeline. Nếu có `takeWhile`, nó có thể dừng trước cuối input. Nếu source là vô hạn và pipeline không có giới hạn dừng, cả `toList` và `collect(Collectors.toList())` đều không phải phương án an toàn để chờ “toàn bộ” luồng.

```java
List<Integer> small = Stream.iterate(1, n -> n + 1)
    .filter(n -> n % 2 == 0)
    .limit(5)
    .toList();
// [2, 4, 6, 8, 10] trong pipeline tuần tự có nguồn vô hạn.
```

Đừng hiểu rằng `toList` tự xử lý dữ liệu theo mô hình backpressure hoặc phân trang. Nó **materialize tất cả phần tử được yêu cầu trong kết quả**; không phải một storage bền hoặc streaming sink.

### Short-circuit không được dùng để tính số record đã commit

Một pipeline `events.stream().limit(100).toList()` chỉ lấy một prefix 100 phần tử, không chứng minh source có đúng 100 event hay mọi event đã được phân loại. Nếu hệ thống cần đối soát toàn bộ input snapshot, phải chốt input boundary và số record dự kiến riêng.

## 12. Object identity và value-based instances

Hợp đồng `Stream.toList()` cho phép kết quả là **value-based instance**. Điều này có hậu quả quan trọng:

- Không dùng `list1 == list2` để xác định hai kết quả nghiệp vụ giống nhau.
- Không dùng `System.identityHashCode(list)` làm khóa để theo dõi một phiên bản báo cáo.
- Không dùng chính list làm monitor để `synchronized(list)` trong một protocol cần identity ổn định.
- Không giả định mỗi lần `toList` chắc chắn tạo một instance khác nhau, hoặc mọi kết quả rỗng cùng một instance.

Đúng cách so kết quả nội dung:

```java
List<Integer> a = Stream.of(1, 2).toList();
List<Integer> b = Stream.of(1, 2).toList();

boolean sameValues = a.equals(b); // true.
// Không kiểm tra a == b để xác định dữ liệu giống nhau.
```

### Dùng business ID/version thay cho identity object

Một báo cáo nên có `reportId`, `sourceSnapshotId`, `ruleVersion`, `publishedVersion` và checksum tùy mục đích, không lấy identity của `List` trong RAM làm version.

Với retry và phân tán, hai JVM tạo hai list có cùng phần tử vẫn là hai object khác nhau; chúng có thể đại diện cùng logical result khi contract/source versions giống nhau. Vì thế **content/lineage/version/transaction status** mới là bằng chứng đối soát, không phải `==`.

### Về `Collectors.toList()`

Dù API đó không gắn đúng câu chữ “may be value-based” như `Stream.toList()`, nó cũng không bảo đảm class hay object identity như một business protocol. Đừng dựa vào việc hiện tại collector trả `new ArrayList()` để làm cơ chế đồng bộ/distributed identity.

## 13. Serializability: đừng serialize chỉ vì List có vẻ đơn giản

Cả hai API trong chủ đề không hứa kết quả list có thể serialize theo Java Object Serialization.

```java
List<PublishedSale> result = sales.stream()
    .map(this::project)
    .toList();

// Đừng giả định rằng ObjectOutputStream.writeObject(result)
// luôn thành công chỉ vì result là java.util.List.
```

Thêm nữa, ngay cả khi container hỗ trợ serialization, **mỗi phần tử** cũng phải phù hợp với cơ chế serialization cụ thể. Một record không tự động là `Serializable`. Và Java Object Serialization không phải định dạng trao đổi khuyến nghị mặc định giữa các dịch vụ không cùng trust boundary.

### Khi cần ghi ra file, broker hoặc HTTP

Ưu tiên dùng một **schema có version** (JSON/Avro/Protobuf hoặc định dạng phù hợp) để xuất dữ liệu, kèm ID/partition/window/outputVersion/checksum. Đừng phụ thuộc implementation class của list, hay dùng Java serialization làm hợp đồng dữ liệu xuyên hệ thống.

Với batch result, materialized list trong RAM chỉ là một bước trước **stage, validate, commit manifest**. Một file JSON đã ghi dở cũng chưa phải kết quả published.

## 14. Ví dụ Java 17 hoàn chỉnh: kiểm tra nội dung, mutability, null và ownership

Ví dụ độc lập sau đặt các khác biệt cạnh nhau mà **không** khẳng định `Collectors.toList()` mutable theo contract. Nó cũng xử lý một tình huống DATA_PROCESSING: có 10 giao dịch, tám bản `PAID`, hai bản `CANCELLED`; tính tổng tiền theo currency từ danh sách kết quả đã materialize.

Các hành vi được kiểm chứng:

- `Stream.toList()` trả `List` unmodifiable.
- `collect(Collectors.toList())` có cùng phần tử và thứ tự trong pipeline được chọn, nhưng demo **không phụ thuộc** khả năng chỉnh sửa.
- `collect(Collectors.toCollection(ArrayList::new))` tạo một working list có thể sửa.
- `Collectors.toUnmodifiableList()` từ chối `null`; `Stream.toList()` có thể chứa `null` trên Java 17.
- `Collections.unmodifiableList(backing)` là view; `backing.stream().toList()` là detached structure.
- `toList()` chỉ bất biến về **cấu trúc**, không đóng băng một phần tử mutable.
- `parallel().toList()` giữ encounter order khi source là ordered stream.
- Count và revenue theo currency được đối chiếu, không cộng xuyên VND/USD.

Lưu thành `StreamToListContractsDemo.java` và dùng Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.IntStream;
import java.util.stream.Stream;

public class StreamToListContractsDemo {
    enum Status { PAID, CANCELLED }

    record Sale(
        String id,
        String region,
        String currency,
        BigDecimal amount,
        Status status
    ) {
        Sale {
            id = Objects.requireNonNull(id, "id").strip();
            region = Objects.requireNonNull(
                region, "region").strip()
                .toUpperCase(Locale.ROOT);
            currency = Objects.requireNonNull(
                currency, "currency").strip()
                .toUpperCase(Locale.ROOT);
            amount = Objects.requireNonNull(
                amount, "amount").setScale(
                    2, RoundingMode.UNNECESSARY);
            Objects.requireNonNull(status, "status");

            if (!id.matches("[a-z0-9-]{1,32}")
                    || !Set.of("HCM", "HN").contains(region)
                    || !Set.of("VND", "USD").contains(currency)
                    || amount.signum() < 0) {
                throw new IllegalArgumentException(
                    "Invalid sale");
            }
        }
    }

    record PublishedSale(
        String id,
        String region,
        String currency,
        BigDecimal amount
    ) {}

    static final class MutableLabel {
        String text;
        MutableLabel(String text) {
            this.text = text;
        }
    }

    static Sale sale(
        String id, String region, String currency,
        String amount, Status status
    ) {
        return new Sale(
            id, region, currency,
            new BigDecimal(amount), status
        );
    }

    static PublishedSale project(Sale sale) {
        return new PublishedSale(
            sale.id(), sale.region(),
            sale.currency(), sale.amount());
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectUnsupported(
        Runnable operation, String message
    ) {
        try {
            operation.run();
        } catch (UnsupportedOperationException expected) {
            return;
        }
        throw new AssertionError(message);
    }

    static void expectNullPointer(
        Runnable operation, String message
    ) {
        try {
            operation.run();
        } catch (NullPointerException expected) {
            return;
        }
        throw new AssertionError(message);
    }

    public static void main(String[] args) {
        List<Sale> input = List.of(
            sale("e01", " hcm ", "VND", "100.00",
                Status.PAID),
            sale("e02", "HCM", "VND", "200.00",
                Status.PAID),
            sale("e03", "HN", "VND", "50.00",
                Status.CANCELLED),
            sale("e04", "HN", "VND", "80.00",
                Status.PAID),
            sale("e05", "HCM", "USD", "10.00",
                Status.PAID),
            sale("e06", "HCM", "VND", "40.00",
                Status.PAID),
            sale("e07", "HN", "VND", "20.00",
                Status.PAID),
            sale("e08", "HCM", "VND", "0.00",
                Status.CANCELLED),
            sale("e09", "HCM", "VND", "30.00",
                Status.PAID),
            sale("e10", "HCM", "USD", "5.00",
                Status.PAID)
        );

        // Cả hai kết quả chứa cùng 8 sale đã chiếu.
        List<PublishedSale> readOnly = input.stream()
            .filter(s -> s.status() == Status.PAID)
            .map(StreamToListContractsDemo::project)
            .toList();

        List<PublishedSale> viaCollector = input.stream()
            .filter(s -> s.status() == Status.PAID)
            .map(StreamToListContractsDemo::project)
            .collect(Collectors.toList());

        check(input.size() == 10
                && readOnly.size() == 8
                && readOnly.equals(viaCollector),
            "List contents / encounter order differ");

        // Stream.toList(): mọi mutator trên list bị chặn.
        PublishedSale first = readOnly.get(0);
        expectUnsupported(
            () -> readOnly.add(first),
            "Stream.toList must reject add");
        expectUnsupported(
            () -> readOnly.set(0, first),
            "Stream.toList must reject set");
        expectUnsupported(
            () -> readOnly.clear(),
            "Stream.toList must reject clear");

        // Không gọi viaCollector.add: mutability không
        // được Collectors.toList cam kết.
        ArrayList<PublishedSale> editable = input.stream()
            .filter(s -> s.status() == Status.PAID)
            .map(StreamToListContractsDemo::project)
            .collect(Collectors.toCollection(ArrayList::new));

        check(editable.size() == 8,
            "Wrong editable list size");
        editable.remove(0);
        check(editable.size() == 7
                && readOnly.size() == 8,
            "Mutating working copy affected readOnly");

        // Java 17 Stream.toList nhận phần tử null.
        List<String> withNull = Stream.<String>of(
            "HCM", null, "HN"
        ).toList();
        check(withNull.size() == 3
                && withNull.get(1) == null,
            "Stream.toList nullable element contract");

        // Collector và List.copyOf dưới đây từ chối null.
        expectNullPointer(
            () -> Stream.<String>of("HCM", null)
                .collect(
                    Collectors.toUnmodifiableList()),
            "toUnmodifiableList must reject null");
        expectNullPointer(
            () -> List.copyOf(withNull),
            "List.copyOf must reject null");

        // So sánh unmodifiable VIEW và detached list.
        List<String> backing = new ArrayList<>(
            List.of("HCM"));
        List<String> liveView =
            Collections.unmodifiableList(backing);
        List<String> detached = backing.stream().toList();
        backing.add("HN");

        check(liveView.equals(List.of("HCM", "HN"))
                && detached.equals(List.of("HCM")),
            "View and detached list must differ");

        // Unmodifiable list KHÔNG deep-freeze phần tử.
        MutableLabel label = new MutableLabel("PENDING");
        List<MutableLabel> shallow =
            Stream.of(label).toList();
        label.text = "COMMITTED";

        check(shallow.get(0).text.equals("COMMITTED"),
            "Mutable element was expected to remain shared");

        // Ordered parallel stream vẫn giữ encounter order.
        List<Integer> parallelOrder =
            IntStream.range(0, 20)
                .parallel()
                .boxed()
                .toList();

        List<Integer> sequentialOrder =
            IntStream.range(0, 20)
                .boxed()
                .collect(Collectors.toList());

        check(parallelOrder.equals(sequentialOrder)
                && parallelOrder.get(0) == 0
                && parallelOrder.get(19) == 19,
            "Ordered parallel list changed ordering");

        // Revenue theo currency: read-only List vẫn là
        // nguồn input cho các bước phân tích tiếp.
        Map<String, BigDecimal> totalsByCurrency =
            readOnly.stream()
                .collect(Collectors.groupingBy(
                    PublishedSale::currency,
                    Collectors.reducing(
                        BigDecimal.ZERO,
                        PublishedSale::amount,
                        BigDecimal::add
                    )
                ));

        check(totalsByCurrency.get("VND").compareTo(
                    new BigDecimal("470.00")) == 0
                && totalsByCurrency.get("USD").compareTo(
                    new BigDecimal("15.00")) == 0,
            "Wrong currency totals");

        Map<String, Long> countByCurrency =
            readOnly.stream()
                .collect(Collectors.groupingBy(
                    PublishedSale::currency,
                    Collectors.counting()
                ));
        check(countByCurrency.get("VND") == 6L
                && countByCurrency.get("USD") == 2L,
            "Wrong currency counts");

        List<String> sortedIds = readOnly.stream()
            .map(PublishedSale::id)
            .sorted(Comparator.naturalOrder())
            .toList();

        check(sortedIds.size() == 8
                && sortedIds.get(0).equals("e01")
                && sortedIds.get(7).equals("e10"),
            "Unexpected sorted IDs");

        System.out.println(
            "Input=10, PAID=8, CANCELLED=2");
        System.out.println(
            "toList vs Collectors.toList contents: PASS");
        System.out.println(
            "Stream.toList unmodifiable: PASS");
        System.out.println(
            "toCollection(ArrayList::new) mutable: PASS");
        System.out.println(
            "Null contracts: PASS");
        System.out.println(
            "View vs detached snapshot: PASS");
        System.out.println(
            "Shallow element mutability: PASS");
        System.out.println(
            "Ordered parallel equivalence: PASS");
        System.out.println(
            "Currency VND count=6 sum=470.00");
        System.out.println(
            "Currency USD count=2 sum=15.00");
        System.out.println("Reconciliation: PASS");
    }
}
```

Kết quả dự kiến:

```text
Input=10, PAID=8, CANCELLED=2
toList vs Collectors.toList contents: PASS
Stream.toList unmodifiable: PASS
toCollection(ArrayList::new) mutable: PASS
Null contracts: PASS
View vs detached snapshot: PASS
Shallow element mutability: PASS
Ordered parallel equivalence: PASS
Currency VND count=6 sum=470.00
Currency USD count=2 sum=15.00
Reconciliation: PASS
```

### 14.1. Vì sao bài demo không kiểm tra `viaCollector.add`?

Mục tiêu là **dạy theo contract**. Nếu demo buộc `viaCollector.add(...)` thành công, người học có thể hiểu sai rằng API Collector cam kết mutable. Nhiều JDK hiện tại thực hiện được thao tác đó, nhưng một test portability **không được yêu cầu** điều contract không hứa.

Thay vào đó, ví dụ tạo `ArrayList` bằng `toCollection(ArrayList::new)` và kiểm tra sửa được. Code nhìn vào có thể biết ngay ý định và ranh giới ownership.

### 14.2. Vì sao danh sách read-only vẫn có thể dùng để group?

“Unmodifiable” chỉ cấm **sửa danh sách**, không cấm đọc phần tử. Bạn vẫn có thể gọi `stream()` lại trên một `List` đã materialize, thực hiện `groupingBy`, `counting` và `reducing`. Chính các terminal collector tạo trạng thái tổng hợp mới; chúng không sửa danh sách input nếu behavioral parameters được thiết kế non-interfering.

### 14.3. Vì sao `withNull` được cho phép nhưng vẫn không được khuyến khích?

Đây là **kiểm chứng hợp đồng API** trên Java 17, không phải chính sách dữ liệu. Với giao dịch thiếu ID/amount, một pipeline đáng tin nên xuất `FAILED_DATA` hoặc typed validation result chứa reason/source position. Nó không nên đẩy `null` vào nhiều stage rồi chờ một collector ném NPE không có ngữ cảnh.

### 14.4. Vì sao tổng VND là 470, không phải 520?

Dữ liệu VND đã thanh toán gồm:

\[
100 + 200 + 80 + 40 + 20 + 30 = 470.
\]

Bản `e03` VND 50 đã `CANCELLED` nên **không** đóng góp. Bản `e08` cũng `CANCELLED`. Hai giao dịch USD là `10+5=15`. Không cộng 470 VND và 15 USD thành một số doanh thu chung không có đơn vị.

### 14.5. Một list unmodifiable có “thread-safe” không?

Read-only structure giúp tránh một lớp lỗi do consumer thay cấu trúc, nhưng **không bảo đảm mọi object phần tử bất biến**, không cho phép sửa source đồng thời khi đang traverse nó, cũng không tự tạo cơ chế publish an toàn với thread khác. Trong thiết kế multi-thread, phải có ownership/happens-before và immutable DTO/snapshot thích hợp.

## 15. Refactor từ `collect(Collectors.toList())` sang `toList()`

Đây là thay đổi phổ biến khi nâng target JDK lên 17. Nhưng nên coi nó là **thay đổi hợp đồng** có thể quan sát được, không chỉ là rút ngắn cú pháp.

### Quy trình kiểm tra từng call site

1. **Tìm consumer của list trả về.** Có `add`, `remove`, `set`, `sort`, `replaceAll`, `removeIf` hay `Collections.shuffle` không?
2. **Tìm consumer gián tiếp.** List có được truyền vào method có quyền sửa hoặc cache với ownership mơ hồ không?
3. **Kiểm tra cụ thể target type.** Có cast sang `ArrayList`, dùng API cần mutable hoặc một subclass method không?
4. **Kiểm tra `null`.** Có ý định cho phép/bắt lỗi phần tử null không? Có cần `toUnmodifiableList`/validation thay vì `toList`?
5. **Kiểm tra ordering.** Stream source có encounter order không? Có `unordered` hoặc `parallel` làm thay câu hỏi nghiệp vụ không?
6. **Kiểm tra DTO immutability.** List read-only có chứa object mutable mà downstream có thể sửa không?
7. **Kiểm tra identity/serialization.** Có dùng `==`, monitor/synchronization, class name hoặc Java serialization không?
8. **Kiểm tra state boundary.** Đây là output chỉ đọc trong RAM hay kết quả cần stage/commit/ack?
9. **Viết test theo contract mới.** Test không những kiểm tra elements, mà kiểm tra cấm sửa và bảo toàn đối soát.
10. **Chọn rõ API.** Read-only → `toList`; mutable list → `toCollection(ArrayList::new)`; không null → validate/`toUnmodifiableList`.

### Các ca migration

| Mã cũ | Nhu cầu thực | Cách viết đúng |
| --- | --- | --- |
| `collect(toList())` rồi chỉ duyệt | Read-only result | `toList()` |
| `collect(toList())` rồi `sort` | Cần reorder | `sorted(comparator).toList()` nếu chỉ cần sorted result, hoặc `toCollection(ArrayList::new)` rồi sort |
| `collect(toList())` rồi `add` | Working list mutable | `collect(toCollection(ArrayList::new))` |
| `collect(toList())` dùng làm DTO trả ra | Không cho sửa structure | `toList()` + immutable element DTO |
| `collect(toList())` rồi truyền vào API được sửa | Consumer sở hữu bản sao | `new ArrayList<>(stream.toList())` hoặc `toCollection` |
| `collect(toList())` rồi `Collections.shuffle` | Cần shuffle | `ArrayList` mutable riêng |
| `collect(toList())` rồi cast `(ArrayList)` | Muốn class cụ thể | `toCollection(ArrayList::new)`, không cast |
| `collect(toList())` với record nullable | Giữ null theo contract? | `toList()` nếu cho phép; hoặc validate/filter typed result |
| `collect(toUnmodifiableList())` | Unmodifiable, null không hợp lệ | Giữ nguyên nếu muốn null rejection |
| `collect(toList())` trong Java 11 | Chưa hỗ trợ `Stream.toList` | Giữ collector hoặc nâng target có kiểm soát |

**Không viết một lệnh tìm–thay toàn bộ repository một cách máy móc** nếu API downstream có thể sửa list. Hai chữ `toList` giống nhau không chứng minh behavior tương đương.

### Chú ý generic type inference

`Stream.toList()` trả kiểu `List<T>` theo **kiểu phần tử đã được xác định của stream**. `collect` có cơ chế generic target inference riêng. Trong một số call site, đổi sang `toList()` có thể làm lộ lỗi assign giữa `List<Subtype>` và `List<Supertype>` do Java generics invariant.

Ví dụ diễn đạt kiểu một cách rõ:

```java
List<CharSequence> texts =
    Stream.<CharSequence>of("a", "b").toList();
```

Nếu source đã là `Stream<String>`, `List<String>` không tự gán được cho `List<CharSequence>`. Có thể widen trước khi terminal:

```java
List<CharSequence> texts = Stream.of("a", "b")
    .map(value -> (CharSequence) value)
    .toList();
```

Đừng dùng unchecked cast `(List<CharSequence>)(List<?>)...` để che lỗi khi không cần thiết.

## 16. Tại sao “không thể sửa danh sách” không đồng nghĩa dữ liệu đã publish?

Trong DATA_PROCESSING, một `List` read-only chỉ là **kết quả của một terminal operation trong JVM**. Nó có thể tồn tại trước bất kỳ thao tác ghi bền nào.

```text
Source FETCHED
 → Java Stream normalize/filter/project
 → Stream.toList() [READ-ONLY IN MEMORY]
 → validate count/amount/identity
 → stage result / write sink
 → sink COMMITTED
 → checkpoint source ACKED
 → output PUBLISHED / visible
```

Nếu JVM chết sau `toList()` nhưng trước khi ghi sink, kết quả có thể mất hoàn toàn. Nếu nguồn đã ack sớm, lần chạy mới có thể bỏ qua record hợp lệ. Do đó:

- `Stream.toList()` **không** có durability.
- `Collectors.toList()` **không** có durability.
- `Collections.unmodifiableList(...)` **không** có durability.
- Immutable DTO **không** đồng nghĩa idempotent sink.
- Một collection bị cấm sửa **không** ngăn source replay tạo thêm đóng góp trong lần chạy sau.

Phải phân biệt **hợp đồng Java collection** và **hợp đồng kết quả pipeline**.

### Bản kết quả trong RAM và bản ghi bền có version

Một pipeline có thể tạo `List<PublishedSale>`, kiểm tra số PAID và tổng tiền theo currency, sau đó ghi file part/DB transaction. Chỉ sau khi sink commit hoặc manifest final hợp lệ, các downstream readers mới được coi kết quả là published theo contract.

`toList()` giúp tránh consumer vô tình `add` vào một danh sách dùng chung, nhưng mọi bước sink commit, identity dedup, checkpoint và đối soát vẫn phải thiết kế riêng.

## 17. Batch: làm việc với list hữu hạn và ranh giới sở hữu

Batch thường có input snapshot và số lượng record dự kiến. Có thể chia thành chunk, dùng Java Stream để xử lý một chunk rồi materialize list của chunk đó.

```mermaid
flowchart TD
    I["Input snapshot / chunk"] --> N["normalize & validate"]
    N --> F["filter, map, dedup theo policy"]
    F --> L["toList(): read-only intermediate result"]
    L --> V{"Validate count / amount / IDs"}
    V -->|FAIL| Q["Quarantine / fail scope / repair"]
    V -->|PASS| S["Stage output part"]
    S --> C["Sink commit / manifest publish"]
```

### Khi nào `toList()` hợp lý?

- Chunk đủ nhỏ để materialize trong RAM.
- Bước sau chỉ đọc danh sách để kiểm chứng hoặc chuyển thành payload.
- Cần tách boundary rõ giữa tính toán và publish.
- Elements là DTO immutable hoặc có ownership được kiểm soát.
- Không cần thêm/xóa phần tử trực tiếp sau materialization.

### Khi nào nên dùng `toCollection(ArrayList::new)`?

- Bước enrichment được thiết kế **thêm dòng kết quả** vào working set.
- Cần sắp xếp lại/sửa cấu trúc sau khi đã materialize.
- Một API thư viện **ghi rõ yêu cầu collection mutable**.
- Cần thao tác in-place có chủ đích trong phạm vi owner duy nhất.

Ngay cả khi mutable là cần thiết, hãy giữ **working list ở trong stage** và chỉ xuất bản một bản đã validate, không trả nó cho các consumer khác để sửa tùy ý.

### Tránh materialize toàn bộ N record không cần thiết

Nếu mục tiêu chỉ cần count/sum/average theo key:

```java
Map<GroupKey, Summary> grouped = chunk.stream()
    .filter(this::isEligible)
    .collect(groupingCollector);
```

Đây là snippet theo ngữ cảnh; `GroupKey`, `Summary`, `groupingCollector` được định nghĩa trong ứng dụng. Nếu collector giữ state O(K), không cần tạo `List` chứa tất cả N accepted records chỉ để ngay sau đó lại group. Nhưng nếu K≈N hoặc collector giữ list per key, tổng bộ nhớ vẫn có thể lớn.

### Staging và retry

Retry một chunk không nên cộng hai lần cùng logical contribution. Dùng `(jobId,partition,sourceRange,ruleVersion)` hoặc contribution ID phù hợp để nhận diện output đã commit; đừng dùng object identity của `List` làm dấu hiệu chunk mới.

## 18. Streaming: Java `toList()` không có watermark hay checkpoint

Khi dữ liệu đi liên tục, một cách viết:

```java
List<Event> all = eventStream.toList();
```

không thể là phương án tổng quát cho một stream không có điểm kết thúc. Java Stream materialize tất cả output được terminal operation yêu cầu. Nếu nguồn vô hạn hoặc phình không giới hạn, có rủi ro không hoàn thành hoặc hết bộ nhớ.

Trong streaming thực tế, có thể materialize **micro-batch hữu hạn** hoặc **cửa sổ đã chốt**:

```text
bounded micro-batch / window snapshot
  → Java Stream transformations
  → toList() for read-only payload
  → validate
  → transactional sink / idempotent upsert
  → checkpoint state + source progress
```

### State windows khác list trong RAM

Một window 5 phút có `count,sum` và có thể nhận late event. Trạng thái này cần:

- Key window theo `(tenant,region,currency,windowStart)`.
- Event time và watermark.
- Allowed lateness/late corrections.
- State TTL và checkpoint tương thích replay horizon.
- Output version, upsert hoặc retraction.
- Idempotent sink và owner/fencing khi distributed.

Một `List` unmodifiable của snapshot version 1 **không tự** đảm bảo version 2 sẽ thay thế đúng version 1 trong database hoặc webhook. Khi late correction xảy ra, hệ thống phải tạo snapshot/delta mới với identity và policy.

### Lỗ hổng offset

Nếu micro-batch đã tạo `toList()` cho offset 100–109 nhưng sink chưa commit offset 104, checkpoint không được nhảy qua 104 chỉ vì danh sách đã materialize. Tiến độ ack phải dựa trên **các tác động/decision bền của tiền tố**, không phải số phần tử ở `List`.

## 19. Xử lý phân tán: mỗi worker có List không có nghĩa global result

Giả sử bốn worker xử lý các partition nguồn:

```text
worker A → read-only List partial-A
worker B → read-only List partial-B
worker C → read-only List partial-C
worker D → read-only List partial-D
              ↓
        global merge / validate / publish
```

Có thể dùng `Stream.toList()` trong từng worker để biểu diễn kết quả cục bộ không cho sửa cấu trúc. Nhưng:

- Danh sách các worker không tự theo **một thứ tự toàn cục**.
- `toList()` cục bộ không dedup duplicate xuất hiện giữa partition A/B.
- Một worker retry có thể gửi lại chính partial của nó.
- Một worker cũ có thể hoàn thành sau khi owner mới đã tiếp quản.
- Cùng một `eventId` có thể xuất hiện ở hai partial khác nhau.
- List trong JVM của worker A không thể được truyền sang node B chỉ vì lớp list có vẻ Serializable.

### Merge toàn cục cần semantic protocol

Với aggregate theo key, có thể merge partial summaries khi phép merge associative và dữ liệu không trùng theo logical contribution. Nhưng mỗi partial cần identity, source range/checkpoint epoch và version rõ:

```text
logicalPartialId = (jobId, sourcePartition, range, epoch)
attemptId       = lượt chạy A / B / C
ownerEpoch      = thế hệ có quyền commit
payloadVersion  = schema/rule/reference version
```

Đừng coi `List.equals` hoặc `List.hashCode` là giải pháp thay thế đầy đủ cho protocol commit. Hai partial giống nội dung có thể thuộc hai phạm vi nguồn khác nhau, và hai partial khác nội dung có thể là correction hợp lệ của cùng phạm vi.

### Sắp xếp toàn cục khác thứ tự trong mỗi List

Mỗi worker `sorted().toList()` chỉ tạo danh sách sorted cục bộ. Global report sorted cần merge theo comparator/tie-break, hoặc shuffle/sort theo khóa. **Kết quả của `toList()` giữ encounter order cục bộ không tự tạo ordering xuyên cluster.**

## 20. Độ phức tạp và hiệu năng: tránh benchmark dựa vào giả định

Cả `Stream.toList()` và `collect(Collectors.toList())` đều materialize **một List có N phần tử đầu ra**. Do đó không thể coi một trong hai là thuật toán O(1) bộ nhớ chỉ vì cú pháp ngắn.

| Công đoạn | Chi phí cần xét |
| --- | --- |
| `map/filter` trước terminal | Thường duyệt mỗi input, chi phí phụ thuộc mapper/predicate |
| `distinct` | State theo số giá trị khác nhau D, hash/equals và ordering |
| `sorted` | Thường O(N log N) thời gian, có thể cần buffer lớn |
| `toList()` | Chứa N references/output elements trong kết quả; có thể có buffer/phân bổ tùy implementation |
| `collect(toList())` | Tạo list qua collector, phụ thuộc accumulate/combiner và allocation |
| `toCollection(ArrayList::new)` | Tạo ArrayList mutable qua factory, có capacity/allocation phù hợp |
| `new ArrayList<>(readOnly)` | Thêm một lượt copy O(N) và bộ nhớ cho bản mutable |
| `List.copyOf(collection)` | Sao chép cấu trúc theo hợp đồng; không hứa luôn copy physically nếu có tối ưu |
| `parallel().toList()` | Có overhead split/merge/coordination; ordered output vẫn có contract |
| Serialize result | Chi phí số phần tử, payload bytes, schema và I/O, không phải do List method một mình |

### N không phải lúc nào cũng là số input raw

Nếu `filter` loại 90% input, list đầu ra chỉ chứa 10%. Nếu `flatMap` fan-out 10 lần, list đầu ra có thể lớn gấp 10 input. Nếu `distinct` giảm N xuống D, list chứa D elements (với business equality tương ứng). Vì vậy cần định nghĩa **N của đầu ra thực tế** khi lập ngân sách RAM.

### Đừng tuyên bố phương án nào luôn nhanh nhất

Một JDK có thể tối ưu `Stream.toList()` tốt khi biết kích thước nguồn, trong khi collector tạo buffer/combiner khác. Nhưng kết quả hiệu năng phụ thuộc:

- Java version/JDK implementation.
- N và hình dạng pipeline.
- Stream source có `SIZED`/`ORDERED` hay không.
- `parallel` và số core/độ phức tạp mapper.
- Allocation/GC, escape analysis, memory limits.
- Phần tử lớn, boxing/unboxing, cache locality.
- Có cần copy mutable hay validate null không.

**Hợp đồng API là quyết định đúng trước**, sau đó benchmark trên workload thật để tối ưu. Không hứa `toList()` luôn ít cấp phát hơn hoặc nhanh hơn `Collectors.toList()`.

### Các phép không nên materialize chỉ để đếm

```java
long count = sales.stream()
    .filter(s -> s.status() == Status.PAID)
    .count();
```

Nếu chỉ cần count, gọi `toList().size()` tạo một List không cần thiết. Với tổng tiền, dùng `reduce` hoặc collector phù hợp. Chọn terminal operation theo **output mong muốn**, không tự thêm một list vì quen dùng `toList()`.

## 21. Trạng thái, concurrency và quyền sở hữu dữ liệu

Unmodifiable structure giúp đơn giản hóa hợp đồng **giữa các thành phần**, nhưng không thay thế synchronization/ownership khi source hoặc elements mutable.

### Cạnh tranh khi source đang được duyệt

Một lời gọi như:

```java
List<Event> result = mutableEvents.parallelStream()
    .map(this::transform)
    .toList();
```

không nên chạy đồng thời với thread khác `mutableEvents.add(...)` nếu source không hỗ trợ concurrency theo contract. Behavioral parameters không được can thiệp source đang được traversal. Kết quả có thể không xác định, thiếu/bỏ record hoặc xảy ra `ConcurrentModificationException`.

**Snapshot sau khi traversal kết thúc không sửa được** không chữa được một traversal đã bị race trước đó.

### Immutable DTO và publication giữa thread

Nếu mọi object trong danh sách là immutable, việc bàn giao một `List` unmodifiable sau khi xây dựng và publish an toàn theo Java Memory Model có thể giảm rủi ro sửa shared state. Nhưng vẫn cần một cơ chế **happens-before** hợp lệ, ví dụ thread-safe queue hoặc field/lock được quản lý đúng.

Một `List` unmodifiable không phải “memory barrier” cho mọi dữ liệu được ghi tùy ý trong các object mutable bên trong.

### Nếu cần thay đổi state qua nhiều lần chạy

Giữ working state trong `Map<Key,Accumulator>` hoặc keyed state backend theo ownership. Chỉ xuất một snapshot immutable tại ranh giới **giao dữ liệu cho consumer**. Không cố “mở khóa” một list unmodifiable bằng reflection/cast hoặc lấy internal array.

### Java parallel collectors

`Collectors.toList()` không cam kết thread-safety của **List trả về**, nhưng Java Stream framework có thể tổ chức các accumulator partial và combine đúng khi dùng `parallel().collect(...)` trong phạm vi collector contract. Điều đó **không** cho phép nhiều thread tùy tiện `add` vào cùng list sau khi collect hoàn tất.

Đừng đánh đồng “collector được framework dùng trong parallel stream” với “kết quả là thread-safe mutable list”.

## 22. Dữ liệu lỗi, `null` và hợp đồng API đầu ra

Trong một pipeline dữ liệu, input có thể thiếu `region` hoặc `amount`. Có ít nhất ba cách xử lý:

1. **Quarantine / typed validation result:** giữ record và reason code, quyết định terminal theo contract.
2. **Filter/drop có chính sách:** nếu dữ liệu hợp lệ nhưng không thuộc phạm vi báo cáo, như `CANCELLED`.
3. **Biểu diễn optional field:** nếu schema cho phép thiếu, dùng type rõ và null policy có căn cứ.

Không để cách chọn `toList` quyết định nghiệp vụ: vì `Stream.toList()` nhận `null`, một bản ghi thiếu vẫn có thể nằm trong list; vì `toUnmodifiableList()` từ chối `null`, pipeline có thể ném NPE ở cuối mà không giải thích được nguồn hay trường sai.

### Mô hình kết quả validation gợi ý

```java
sealed interface ValidationResult
    permits ValidSale, InvalidSale {}

record ValidSale(PublishedSale sale)
    implements ValidationResult {}

record InvalidSale(
    String sourceId,
    long sourceOffset,
    String reasonCode
) implements ValidationResult {}

List<ValidationResult> decisions = rawSales.stream()
    .map(this::validate)
    .toList();
```

Đây là snippet minh họa, `PublishedSale`, `rawSales` và `validate` cần được định nghĩa trong ứng dụng. Ý tưởng: một record sai được thể hiện bởi **đối tượng lỗi có reason**, không phải một phần tử `null` vô nghĩa.

### Đọc kết quả rồi đối soát

Nếu một snapshot có N raw events, mọi record phải thuộc một trạng thái rõ:

\[
N_{\text{raw}}
=N_{\text{accepted}}
+N_{\text{rejected}}
+N_{\text{invalid}}
+N_{\text{duplicate}}
+N_{\text{pending}}.
\]

Công thức yêu cầu các nhóm được định nghĩa **không chồng lấp** trong cùng một phạm vi/đơn vị. `List.size()` sau `filter` không tự giải thích bản bị loại do business rule hay do data error; cần ledger/metrics cho các quyết định.

### Ghi side output trước checkpoint

Nếu record invalid cần gửi quarantine, chỉ ack nguồn khi decision hoặc side output đã commit theo contract. `List<InvalidSale> errors = ...toList()` trong RAM không phải quarantine bền. Khi DLQ lỗi, giữ trạng thái pending hoặc fail-safe thay vì ack vì danh sách errors đã tồn tại.

## 23. Những anti-pattern cần loại bỏ

| Anti-pattern | Hậu quả | Thay thế |
| --- | --- | --- |
| “`Stream.toList` và `Collectors.toList` hoàn toàn giống nhau.” | Refactor làm `add/sort/remove` ném lỗi | Chọn theo mutability contract |
| “`Collectors.toList` luôn là `ArrayList`.” | Phụ thuộc implementation | `toCollection(ArrayList::new)` khi cần |
| “`Stream.toList` trả immutable objects.” | Mutable elements vẫn đổi | Immutable DTO / defensive copy |
| “Unmodifiable List là durable snapshot.” | Crash vẫn mất kết quả RAM | Sink commit/checkpoint/manifest |
| “`Collections.unmodifiableList` tạo bản copy.” | Backing đổi thì view đổi | `toList` / `List.copyOf` theo null policy |
| “`List.copyOf` deep copy mọi thứ.” | Mutable nested objects vẫn bị sửa | Deep copy thích hợp |
| “`Collectors.toUnmodifiableList` nhận null như `toList`.” | NPE | Validate trước, chọn null policy |
| “`List.of(null)` hợp lệ.” | NPE | Dùng typed optional/validation |
| “Không sửa list nên code chắc thread-safe.” | Mutable elements/source vẫn race | Immutable state và safe publication |
| Cast list từ `toList` sang `ArrayList` | ClassCastException, vi phạm contract | Không cast; `toCollection` |
| Dùng `==` so kết quả list | Identity không có nghĩa dữ liệu | `equals`, business ID/version |
| Dùng list làm lock lâu dài | Value-based instance không phải monitor an toàn | Lock/owner object riêng |
| Serialize list tùy ý | Container/elements không hứa Serializable | Schema/version serializer |
| `parallel().forEach` ghi mutable list chung | Race/ordering lỗi | `collect` hoặc `toList` |
| Giữ list của cả infinite stream | OOM hoặc không kết thúc | Bounded micro-batch/window |
| Gọi `toList().size()` chỉ để đếm | Materialize thừa | `count()` |
| Materialize N raw rồi ngay lập tức group | Tốn RAM không cần thiết | Downstream collector/aggregation |
| Thấy `toList` thì ack source | Chưa commit kết quả | Durable decision/sink rồi checkpoint |
| Cho rằng `toList` tự dedup event | Nhân logical effects khi replay | Identity/resolver/state rõ |
| Cho rằng list order là global order | Sai khi merge worker | Global comparator/order protocol |
| Gọi remote I/O trong `map/peek` | Retry/side effects khó kiểm soát | Isolate I/O/outbox và idempotency |

## 24. Bộ kiểm thử thực tế cho hai hợp đồng

| Test | Thiết lập | Kết quả mong muốn |
| --- | --- | --- |
| Input rỗng | `Stream.empty()` | List rỗng, `toList` unmodifiable |
| Một phần tử | `Stream.of(x)` | Một phần tử đúng |
| Ordered list source | A,B,C | Cả hai trả A,B,C theo encounter order |
| Unordered source | `HashSet` | Không cố định thứ tự nếu không sort |
| Parallel ordered | `IntStream.range(...).parallel()` | Output vẫn đúng encounter order |
| `Stream.toList.add` | List nonempty | `UnsupportedOperationException` |
| `Stream.toList.set` | Set phần tử đầu | `UnsupportedOperationException` |
| `Stream.toList.clear` | Clear | `UnsupportedOperationException` |
| `Stream.toList.sort` | Sort chính list | `UnsupportedOperationException` |
| `Collectors.toList` | Thu N phần tử | Kiểm tra nội dung, **không bắt buộc mutable** |
| `toCollection(ArrayList::new)` | Thêm/xóa sau collect | Mutable operation hợp lệ |
| `toUnmodifiableList` | Thêm/xóa | Bị chặn |
| `Stream.toList` với null | `Stream.of("a",null)` | Có phần tử null trên Java 17 |
| `toUnmodifiableList` với null | `Stream.of("a",null)` | `NullPointerException` |
| `List.copyOf` với null | Collection có null | `NullPointerException` |
| `List.of(null)` | Một phần tử null | `NullPointerException` |
| `Collections.unmodifiableList` | Sửa backing sau khi tạo view | View phản ánh thay đổi backing |
| `source.stream().toList` | Sửa source sau materialize | List kết quả không thêm phần tử |
| Mutable element | Sửa object sau toList | List vẫn thấy object đổi |
| Immutable DTO | Record với fields immutable | Content không bị đổi gián tiếp |
| Stream reuse | Gọi terminal hai lần trên stream | Nhận biết single-use |
| `filter + count` | Không cần list | Kết quả count đúng |
| `sorted().toList` | Sorted source subset | Thứ tự theo comparator/tie-break |
| `parallel().unordered().limit` | Nhiều candidates | Không đòi prefix cụ thể |
| Source concurrent mutation | Thread khác sửa list | Test/design ngăn vi phạm non-interference |
| Generic widening | `List<CharSequence>` | Dùng stream/map typing đúng |
| Refactor mutation path | Code cũ `add/remove` | Chọn mutable API, không đổi mù |
| Serialization | DTO cần lưu file | Dùng serializer/schema rõ, không tin List subtype |
| Batch staging | Result trong RAM chưa commit | Chưa báo PUBLISHED |
| Checkpoint gap | Offset thiếu, list đủ kích thước | Không ack vượt gap |
| Replay chunk | Cùng source range xử lý lại | Không double count sink |
| Late correction | Window version 1/2 | Upsert/retraction đúng |
| Cross-partition duplicate | Cùng event ID trên hai list | Dedup theo business identity |
| Large N | N≈10^7, K nhỏ | Đo RAM/GC, cân nhắc collector |
| Fan-out lớn | `flatMap` sinh E≫N | Budget theo E output |
| Quarantine unavailable | Invalid list có nhưng DLQ lỗi | Không ack bừa |
| Property-based oracle | Input nhiều cấu hình | Contents/ordering/contract bền qua refactor |

### Không test chi tiết mà contract không hứa

Một test như:

```java
assertTrue(
    stream.collect(Collectors.toList())
        instanceof ArrayList
);
```

là test một **implementation**, không phải hợp đồng `Collectors.toList`. Nếu production cần `ArrayList`, test đúng lựa chọn `toCollection(ArrayList::new)`.

Tương tự, không viết test đòi `toList()` trả đúng tên class, đúng identity hash hoặc đúng định dạng Java serialization nội bộ.

### Test mutability cho API của riêng mình

Nếu một method của ứng dụng hứa trả mutable list, test `add`/`remove`. Nếu hứa unmodifiable list, test mutator ném exception. Nếu hứa **deeply immutable report**, test cả phần tử lồng nhau — chỉ kiểm tra `list.add` thất bại là chưa đủ.

## 25. Quan sát pipeline và chi phí trong production

Các metric quan trọng không phải tên class list, mà là **đầu vào, đầu ra, dung lượng và khả năng phục hồi**.

| Metric | Mục đích |
| --- | --- |
| `raw_records_total` | Số record thuộc snapshot/range nguồn |
| `validated_records_total` | Số record qua contract validation |
| `business_rejected_total` | Số record bị filter hợp lệ |
| `invalid_records_total{reason}` | Data errors theo reason ổn định |
| `distinct_logical_ids_total` | Số logical events sau dedup đúng key |
| `materialized_output_count` | Số phần tử sau `toList` |
| `materialized_output_bytes` | Kích thước dữ liệu thực, không chỉ count |
| `stream_terminal_duration_seconds` | Độ trễ terminal operation |
| `heap_used_bytes` và `gc_pause_seconds` | Áp lực bộ nhớ/allocation |
| `parallel_task_count` / `merge_wait_seconds` | Overhead song song nếu instrument được |
| `validation_count_gap` | Chênh phân loại input/output |
| `amount_gap_by_currency` | Đối soát sum đã chấp nhận và đã publish |
| `sink_committed_unique_total` | Số result/contribution bền |
| `checkpoint_lag` | Khoảng xử lý chưa ack |
| `replay_attempts_total` | Lượt xử lý lại, không phải event mới |
| `window_state_bytes` và `watermark_lag` | Trạng thái streaming/event-time |
| `manifest_publish_status` | STAGED/VALIDATED/PUBLISHED |

Tránh gắn từng `eventId` hay nội dung payload vào label của time-series metric vì làm cardinality tăng không kiểm soát. Giữ thông tin chi tiết trong audit/trace có giới hạn retention và quyền truy cập phù hợp.

### Benchmark đúng cách

1. Dùng cùng input snapshot, cùng JDK/config và môi trường tương đương.
2. Đo **terminal operation hoàn tất**, không chỉ thời gian dựng pipeline lazy.
3. Chạy warm-up/đo nhiều vòng; dùng công cụ benchmark thích hợp trong giai đoạn QA.
4. So **nội dung** và order của hai kết quả trước khi so thời gian.
5. Thay đổi N, fan-out, tỉ lệ filter, kích thước elements, ordered/unordered và parallel.
6. Ghi peak heap, allocation, GC, CPU, p95/p99 và số bản cuối đã commit.
7. Không xem việc thay đổi collector khiến kết quả khác hoặc mutability khác là một “tối ưu” tương đương.
8. Khi cần list mutable, tính chi phí cách giải quyết: `toCollection` trực tiếp hay `new ArrayList<>(toList())`.

**Không có một đáp án “API nào nhanh hơn mọi lúc”.** Trên workload thật, contract correctness thường quan trọng hơn phần chênh rất nhỏ của cách materialize.

## 26. Bài tập vận dụng

Một nền tảng DATA_PROCESSING chạy Java 17, đọc 10 triệu sự kiện/ngày từ nhiều partition. Mỗi event có:

```text
tenantId, eventId, revision, status, region, currency,
amount, eventTime, sourcePartition, sourceOffset
```

Pipeline dùng Java Collections và Stream API để chuẩn hóa, lọc `PAID`, dedup, join customer reference, group doanh thu theo `(tenantId,region,currency,5-minute-window)`, xuất output batch và phát cập nhật streaming. Một số phần cần danh sách tạm để enrich, một số chỉ đọc để đối soát, còn kết quả cuối phải được publish qua sink/manifest. Nhóm code muốn chuyển toàn bộ `collect(Collectors.toList())` thành `toList()`.

Hãy thực hiện:

1. Viết bảng hợp đồng cho `Stream.toList`, `Collectors.toList`, `Collectors.toCollection(ArrayList::new)`, `Collectors.toUnmodifiableList`, `List.of` và `List.copyOf`.
2. Tìm những đoạn code có `add`, `set`, `removeIf`, `sort`, `Collections.shuffle` sau khi materialize. Chọn API phù hợp cho từng đoạn, có giải thích.
3. Viết Java 17 kiểm tra một list từ `Stream.toList` ném `UnsupportedOperationException` ở ba mutator khác nhau.
4. Viết kiểm thử nội dung `Stream.toList` và `Collectors.toList` bằng `List.equals`, không so concrete class hay identity.
5. Giải thích vì sao không được khẳng định `Collectors.toList` luôn trả `ArrayList`.
6. Dùng `toCollection(ArrayList::new)` tạo working list, thay đổi nó rồi so với read-only snapshot tạo từ cùng input.
7. Tạo source chứa phần tử `null`; so kết quả `Stream.toList`, `Collectors.toUnmodifiableList` và `List.copyOf`. Đề xuất data validation có reason code thay vì để NPE mơ hồ.
8. Tạo `record` chứa `List<MutableItem>`; giải thích bất biến nông và đề xuất snapshot bất biến theo business contract.
9. Tạo `Collections.unmodifiableList(backing)`, sau đó sửa backing; so với danh sách từ `backing.stream().toList()`.
10. Tạo `List<Integer>` từ `IntStream.range(...).boxed().toList()`; giải thích vì sao primitive stream không tự trả cùng kiểu List.
11. So ordered sequential và ordered parallel Stream; kiểm tra thứ tự `toList`/`collect(toList)`.
12. Gọi `unordered().limit(10)` trên parallel stream rồi giải thích vì sao không nên dùng khi cần mười bản ghi đầu theo source position.
13. Thiết kế API `getPublishedReport()` trả list read-only có immutable DTO và outputVersion; không dùng list object identity làm revision.
14. Thiết kế boundary staging/validation/commit cho output list từ batch; nêu rõ khi nào có thể đặt `PUBLISHED`.
15. Đặt lỗi giả lập sau `toList()` nhưng trước sink commit; giải thích tại sao nguồn không được ack sớm.
16. Thiết kế idempotent sink theo logical contribution ID để retry cùng chunk sau crash không nhân doanh thu.
17. Xử lý cùng event ID xuất hiện ở hai list worker khác nhau; chỉ ra vì sao một List unmodifiable không giải quyết global dedup.
18. Thiết kế 5-minute event-time window với late correction và versioned upsert; không cộng hai snapshot.
19. Viết thử nghiệm so `toList().size()` với `count()` khi chỉ cần đếm; phân tích chi phí materialize.
20. Benchmark N nhỏ/lớn, filter selectivity cao/thấp, fan-out lớn, ordered/parallel và record size; đo heap/GC/latency trên cùng nội dung.
21. Viết ít nhất mười hai test kiểm tra mutation contract, null, order, shallow state, serialization policy, source replay và checkpoint.
22. Lập bảng `input→accepted/rejected/invalid/duplicate→published`, đối soát số đóng góp và amount **theo currency**.
23. Viết một *decision record* cho việc nâng JDK và refactor `collect(toList())` thành `toList()`: những call site nào chuyển, những call site nào giữ, lý do và bài test bắt buộc.
24. Chọn một đoạn code downstream thực sự yêu cầu mutable `List` và một đoạn chỉ cần đọc; viết lại cả hai với API thể hiện ý định rõ ràng, không dựa vào implementation.

**Tiêu chí hoàn thành:** reviewer có thể kiểm tra **hợp đồng unmodifiable/mutability, null, encounter order, snapshot và element immutability, generic target, ownership của danh sách, số phần tử/thời điểm materialize, cùng sự khác biệt giữa kết quả Java trong RAM với output nghiệp vụ đã commit**.

## Ghi nhớ

**`Stream.toList()` (Java 16+) trả một `List` unmodifiable**, bảo toàn encounter order khi stream có order; không bảo đảm class/serializability và kết quả có thể value-based. **`Collectors.toList()` (Java 8+) trả một `List` nhưng không cam kết mutability, concrete implementation, serializability hoặc thread-safety**. Vì vậy, hai cách có thể cho cùng nội dung nhưng **không được thay thế máy móc** nếu downstream cần sửa danh sách.

Khi cần mutable `ArrayList`, dùng **`collect(Collectors.toCollection(ArrayList::new))`**. Khi cần unmodifiable list **và từ chối null**, cân nhắc `Collectors.toUnmodifiableList()` hoặc `List.copyOf(...)` theo nhu cầu; `Stream.toList()` trên Java 17 cho phép phần tử null. `Collections.unmodifiableList(backing)` là một view, không phải bản sao tách biệt. Mọi danh sách unmodifiable chỉ bất biến **về cấu trúc**: phần tử mutable vẫn có thể thay đổi.

Trong DATA_PROCESSING, chọn đúng List contract giúp kiểm soát ownership giữa normalize, filter, join, group và publish, nhưng **không tự bảo đảm kết quả đã commit hoặc có thể replay**. Hãy giữ source identity, schema/rule version, checkpoint và sink idempotency; đối soát count/amount theo currency; tách bản kết quả read-only trong JVM khỏi business output đã staged, committed và published. **Đúng hợp đồng Java Collection là một nền móng của pipeline đáng tin, không phải là toàn bộ bảo đảm kết quả.**

