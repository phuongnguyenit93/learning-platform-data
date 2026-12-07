# Tập hợp chỉ đọc, tập hợp không cho sửa và dữ liệu thực sự bất biến

## 1. Cùng “không sửa được” nhưng không có nghĩa giống nhau

Giả sử một phương thức trả danh sách sản phẩm:

```java
List<String> products = catalog.products();
```

Người sử dụng chỉ gọi `get` và `size`, nên có thể nghĩ danh sách “bất biến”. Nhưng còn nhiều câu hỏi:

- Caller có gọi `products.add("NEW")` được không?
- Nếu không add được, một tham chiếu **khác** có thể thêm sản phẩm và khiến `products` đổi không?
- Một `Product` bên trong danh sách có thể bị sửa giá hoặc tên không?
- Nếu có một `List<List<Product>>`, các danh sách con có bất biến không?
- Nếu danh sách nằm trong `record` hoặc field `final`, các đối tượng mà nó trỏ tới có bất biến không?
- Hai thread đọc dữ liệu có an toàn khi một thread vẫn đang sửa đối tượng nguồn không?
- Nếu đã tạo “snapshot”, ta có thể dựa vào đó để tính giá, so sánh `equals` hoặc làm khóa cache không?

Những câu hỏi này dẫn đến **ba khái niệm khác nhau**:

1. **Tập hợp chỉ đọc (read-only access)**: một bên được cung cấp khả năng đọc, nhưng trạng thái dữ liệu có thể thay đổi ở nơi khác.
2. **Tập hợp không cho sửa (unmodifiable collection)**: các thao tác sửa cấu trúc **qua tham chiếu này** không được hỗ trợ; điều đó chưa chắc ngăn một nguồn khác thay đổi nội dung được nhìn thấy.
3. **Dữ liệu thực sự bất biến (immutable data)**: sau khi một giá trị được xây dựng, không có đường thay đổi trạng thái nào có thể quan sát được qua những tham chiếu hợp lệ đến giá trị đó, kể cả thông qua đối tượng lồng bên trong.

Bài thuộc chương **Dữ liệu bất biến**, module **FUNCTIONAL_PROGRAMMING**. Mục tiêu của module là học tư duy lập trình hàm từ pure function, dữ liệu bất biến, hàm bậc cao, hợp thành và lazy evaluation đến Functor/Monad, tác dụng phụ và các đánh đổi khi áp dụng phong cách hàm vào thiết kế phần mềm.

Trong bài này, chúng ta làm rõ **bất biến ở cấp API, ở cấp cấu trúc collection và ở cấp toàn bộ đồ thị đối tượng**. Ví dụ sử dụng **Java 17**, `List`, `Set`, `Map`, `Collections.unmodifiableList`, `List.copyOf`, `List.of`, `Stream.toList`, `record` và kiểm thử JUnit 5.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Nhận diện chính xác ba mức “chỉ đọc”, “không cho sửa”, “bất biến”.
2. Giải thích aliasing và tác động của nó lên referential transparency.
3. Phân biệt **unmodifiable view** với **defensive snapshot**.
4. Sử dụng đúng `List.of`, `List.copyOf`, `Collections.unmodifiableList`, `Arrays.asList` và `Stream.toList`.
5. Hiểu vì sao một List không sửa được vẫn có thể chứa phần tử mutable.
6. Thiết kế `record`/class Java với bất biến nông và bất biến sâu có chủ đích.
7. Bảo vệ dữ liệu bằng bản sao ở cả đầu vào lẫn đầu ra.
8. Tránh lỗi với collection lồng nhau, array, mutable Map key và Set.
9. Phân tích các đánh đổi về bộ nhớ, độ phức tạp, structural sharing và concurrency.
10. Kiểm thử hợp đồng bằng JUnit, các tình huống mutation qua alias và những trường hợp biên.

## 2. Bản đồ ba cấp độ: quyền truy cập, cấu trúc và đồ thị

```text
                       CÙNG MỘT DANH SÁCH?
                                │
                ┌───────────────┴───────────────┐
                ▼                               ▼
        Quyền truy cập                    Trạng thái thực
         của caller                        của đối tượng
                │                               │
         chỉ đọc qua API?                có ai khác sửa được?
                │                               │
                ▼                               ▼
          READ-ONLY                      LIVE / IMMUTABLE?
                │                               │
          add/set bị cấm?             phần tử bên trong sửa được?
                │                               │
                ▼                               ▼
         UNMODIFIABLE                       DEEP IMMUTABILITY
                │                               │
                └───────────┬───────────────────┘
                            ▼
                HỢP ĐỒNG DỮ LIỆU CỤ THỂ
```

Hãy xem ba phát biểu có mức mạnh tăng dần:

**Phát biểu A:** “Code ở tầng UI không gọi phương thức sửa danh sách.”

Đây có thể chỉ là **quy ước dùng API**. Không có gì bảo đảm UI không lỡ gọi `clear()` nếu kiểu trả về vẫn là `List` mutable.

**Phát biểu B:** “UI gọi `add` trên danh sách trả về thì nhận `UnsupportedOperationException`.”

Đây là một tính chất **không cho sửa qua tham chiếu được trả**. Không nói gì về một alias khác đang giữ backing List.

**Phát biểu C:** “Sau khi tạo, cấu trúc danh sách và mọi dữ liệu mà API coi là thành phần của giá trị này không thể bị thay đổi từ bên ngoài.”

Đây là **bất biến của giá trị** trong một phạm vi đồ thị cụ thể. Phải xét cả collection, phần tử, các trường lồng nhau và tất cả tham chiếu có thể sửa chúng.

### 2.1. Bảng so sánh

| Tính chất | Chỉ đọc theo API/quy ước | Unmodifiable view | Immutable snapshot có phần tử immutable |
| --- | --- | --- | --- |
| Caller nên/được phép đọc | Có | Có | Có |
| Caller sửa cấu trúc qua tham chiếu được trả | Tùy API/kiểu | Không hỗ trợ | Không hỗ trợ |
| Backing collection khác có thể làm kết quả đổi | Có thể | **Có** | Không, nếu snapshot cấu trúc đã tách |
| Phần tử mutable bên trong có thể đổi | Có thể | **Có** | Không, nếu đã bất biến hóa cả phần tử |
| Có phụ thuộc alias bên ngoài | Có thể | Thường có | Không đối với đồ thị đã đóng băng |
| An toàn chia sẻ giữa thread | Không tự động | Không tự động | Thuận lợi nếu được công bố an toàn |
| Chi phí tạo bản sao cấu trúc | Không bắt buộc | Thường thấp | Có thể O(n) |

**Quan trọng:** `List.copyOf` bảo vệ cấu trúc danh sách, **không tự biến phần tử mutable thành immutable**. Vì vậy, `List.copyOf` đơn lẻ thường ở giữa cột 2 và cột 3 nếu phần tử chưa bất biến.

## 3. Read-only là quyền truy cập, không phải trạng thái bất biến

Tưởng tượng một hệ thống tồn kho:

```java
final class Inventory {
    private final List<String> productCodes =
        new ArrayList<>();

    List<String> products() {
        return productCodes;
    }

    void receive(String code) {
        productCodes.add(code);
    }
}
```

Tầng gọi `products()` **chỉ có ý định đọc**, nhưng object được trả chính là danh sách nội bộ. Caller hoàn toàn có thể:

```java
inventory.products().clear();
```

Điều này làm hỏng trạng thái của `Inventory`. Một comment như `// please do not mutate` **không phải cơ chế bảo vệ**.

### 3.1. Java `List` không tách riêng kiểu “read-only List”

Interface `java.util.List` có các phương thức truy cập và các phương thức có thể sửa như `add`, `remove`, `set`. Các phương thức sửa đó có thể là *optional operations*: một implementation được phép ném `UnsupportedOperationException`.

Vì vậy, chỉ nhìn kiểu:

```java
List<String> items;
```

không thể khẳng định `items` mutable hay unmodifiable. Phải dựa vào **hợp đồng và implementation thực tế**.

### 3.2. “Tôi không gọi setter” không đảm bảo gì

Hai đoạn code có thể cùng tham chiếu một object:

```text
Inventory.productCodes ──┐
                         ▼
                   ArrayList
                         ▲
Inventory.products() ────┘
                         ▲
                     UI caller
```

Chỉ cần một đường đến ArrayList còn quyền sửa, caller khác sẽ quan sát sự thay đổi. Đó là **aliasing**: nhiều tham chiếu đến cùng trạng thái mutable.

## 4. `Collections.unmodifiableList`: chặn sửa qua một góc nhìn

Thư viện chuẩn Java hỗ trợ tạo **unmodifiable view**:

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(
    List.of("A", "B")
);

List<String> view =
    Collections.unmodifiableList(source);

view.get(0);           // "A"

// view.add("C");      // UnsupportedOperationException
// view.set(0, "Z");   // UnsupportedOperationException
```

Các phương thức sửa qua `view` không được hỗ trợ. Tuy nhiên, phương thức này **không sao chép nguồn** theo nghĩa snapshot độc lập.

### 4.1. Aliasing vẫn tồn tại

```java
List<String> source = new ArrayList<>(
    List.of("A", "B")
);

List<String> view =
    Collections.unmodifiableList(source);

source.add("C");

System.out.println(view);
// [A, B, C]
```

`view` đã thay đổi nội dung **mà không hề gọi phương thức sửa qua view**. Đó là nguyên nhân không nên dùng `Collections.unmodifiableList` như một bằng chứng về snapshot bất biến khi có alias nguồn còn quyền sửa.

### 4.2. Khi unmodifiable view là lựa chọn đúng

Một API **cố ý cung cấp góc nhìn trực tiếp** vào trạng thái thay đổi theo thời gian:

```java
final class LiveInventory {
    private final List<String> codes =
        new ArrayList<>();

    private final List<String> readOnlyView =
        Collections.unmodifiableList(codes);

    List<String> productsLive() {
        return readOnlyView;
    }

    void receive(String code) {
        codes.add(code);
    }
}
```

Caller không thể sửa qua `productsLive()`, nhưng sẽ nhìn thấy lần nhận hàng mới khi đọc lại. Đây là hợp đồng **read-only live view**, không phải immutable snapshot.

**Cảnh báo:** nếu có nhiều thread, việc chỉ bọc unmodifiable **không làm backing ArrayList thread-safe**. Một thread duyệt khi thread khác sửa có thể gặp race hoặc `ConcurrentModificationException` tùy hoàn cảnh. Muốn cung cấp live view đồng thời cần một thiết kế synchronization/snapshot thích hợp.

## 5. `List.copyOf`: snapshot cấu trúc tách khỏi nguồn

Java 10 bổ sung `List.copyOf`:

```java
List<String> source = new ArrayList<>(
    List.of("A", "B")
);

List<String> snapshot = List.copyOf(source);

source.add("C");

System.out.println(source);
// [A, B, C]

System.out.println(snapshot);
// [A, B]
```

`snapshot` là List **không cho sửa cấu trúc**, đại diện các phần tử tại lúc copy. Thêm/xóa/sắp xếp lại `source` sau đó không làm thay đổi cấu trúc `snapshot`.

### 5.1. Hai điều không được suy sai

Thứ nhất, `List.copyOf` **không deep-copy** các phần tử. Nó giữ các tham chiếu phần tử vào snapshot.

Thứ hai, **không được dựa vào identity của instance** trả về. Với đầu vào vốn là một immutable/unmodifiable List thích hợp, implementation có thể dùng lại object thay vì cấp phát một List mới. Hợp đồng quan trọng là **nội dung snapshot không bị sửa bởi việc thay đổi nguồn mutable bên ngoài**, không phải `snapshot != source` trong mọi trường hợp.

### 5.2. Null là một phần của hợp đồng

`List.copyOf` không nhận `null` làm phần tử và không nhận collection nguồn `null`:

```java
List<String> values = new ArrayList<>();
values.add(null);

// List.copyOf(values); // NullPointerException
```

Vì vậy, chuyển từ một `ArrayList` cho phép null sang `List.copyOf` **có thể thay chính sách dữ liệu**. Không phải mọi refactor “trả unmodifiable” đều tương đương nếu nguồn có null hợp lệ.

## 6. `List.of`: tạo tập hợp không cho sửa ngay từ đầu

Java 9 bổ sung factory:

```java
List<String> colors =
    List.of("red", "green", "blue");
```

Danh sách được tạo không cho sửa cấu trúc, và không có backing `ArrayList` mutable bên ngoài để caller thêm phần tử. Nếu phần tử là các `String` bất biến, đây là một giá trị rất thuận tiện để chia sẻ.

```java
List<String> empty = List.of();
List<String> one = List.of("A");
List<String> many = List.of("A", "B", "C");
```

### 6.1. `List.of` không chấp nhận null

```java
// Ném NullPointerException:
List.of("A", null);
```

### 6.2. `List.of` không làm phần tử mutable trở thành immutable

```java
StringBuilder mutableName =
    new StringBuilder("Lan");

List<StringBuilder> names =
    List.of(mutableName);

mutableName.append(" Nguyen");

System.out.println(names.get(0));
// "Lan Nguyen"
```

Không thể gọi `names.add(...)`, nhưng **nội dung phần tử** vẫn đổi. Hợp đồng của immutable collection trong Java tiêu chuẩn chủ yếu nói về **cấu trúc collection**, không chứng minh tính bất biến sâu của toàn bộ object graph.

### 6.3. Không dùng identity của factory result làm khóa đồng bộ

Các collection từ factory immutable của JDK có đặc tính *value-based*. Không nên dựa vào `==`, identity hash code hoặc khóa `synchronized(list)` để gán danh tính lâu dài cho chúng. Dùng `equals` cho so sánh nội dung và một lock có vòng đời rõ nếu cần đồng bộ.

## 7. `Arrays.asList`: kích thước cố định, không phải List bất biến

Một bẫy phổ biến:

```java
String[] array = {"A", "B"};

List<String> fixed = Arrays.asList(array);

fixed.set(0, "X");   // Hợp lệ.
System.out.println(array[0]); // "X"

// fixed.add("C");   // UnsupportedOperationException
```

`Arrays.asList` trả một List **backed by array**, có kích thước cố định: thường không thể `add/remove` vì array không đổi độ dài, nhưng vẫn có thể `set` và thay giá trị trong array.

Tác động hai chiều:

```java
array[1] = "Y";

System.out.println(fixed.get(1));
// "Y"
```

Bảng:

| API | `add/remove` | `set` | Thay đổi array/source có phản ánh? |
| --- | --- | --- | --- |
| `Arrays.asList(array)` | Không hỗ trợ | Có | Có, cùng backing array |
| `Collections.unmodifiableList(source)` | Không hỗ trợ qua view | Không hỗ trợ qua view | Có, nếu source được sửa |
| `List.copyOf(source)` | Không hỗ trợ | Không hỗ trợ | Không với cấu trúc nguồn sau copy |
| `List.of(elements...)` | Không hỗ trợ | Không hỗ trợ | Không đối với cấu trúc List |
| `new ArrayList<>(source)` | Có | Có | Không với cấu trúc List sau copy |

Nếu một API yêu cầu **snapshot không cho sửa**, `Arrays.asList` không đạt. Cần chọn `List.copyOf` hoặc cách copy có chính sách null phù hợp.

## 8. `Stream.toList()`: kết quả không cho sửa cấu trúc nhưng có các giới hạn

Từ Java 16:

```java
List<String> normalized = names.stream()
    .map(String::strip)
    .toList();
```

`Stream.toList()` trả một List **unmodifiable** theo hợp đồng; các phương thức sửa như `add`, `remove`, `set` ném `UnsupportedOperationException`. Nó thích hợp để tạo danh sách kết quả mới từ pipeline.

### 8.1. Khác `List.copyOf` về phần tử null

Trong Java 17, `Stream.toList()` **cho phép phần tử null**:

```java
List<String> values = Stream
    .<String>of("A", null, "B")
    .toList();

System.out.println(values.size());
// 3
```

Trong khi:

```java
// Ném NullPointerException:
List.copyOf(values);
```

Nếu một refactor thay `stream().toList()` bằng `List.copyOf(...)` mà dữ liệu có null hợp lệ, kết quả không còn tương đương.

### 8.2. `Collectors.toList()` không có bảo đảm mutability cụ thể

```java
List<String> values = names.stream()
    .collect(Collectors.toList());
```

Theo API `Collectors.toList()`, không có bảo đảm cụ thể về kiểu implementation, mutability, serializability hoặc thread-safety của List trả về. Nhiều phiên bản JDK thường dùng ArrayList, nhưng **không nên dựa vào chi tiết đó như một hợp đồng**.

Muốn List mutable rõ ràng:

```java
List<String> mutable = names.stream()
    .collect(
        Collectors.toCollection(ArrayList::new)
    );
```

Muốn List unmodifiable và từ chối null:

```java
List<String> immutableStructure = names.stream()
    .collect(Collectors.toUnmodifiableList());
```

`Collectors.toUnmodifiableList()` không chấp nhận phần tử null; `Stream.toList()` có thể chứa null. Điều này ảnh hưởng trực tiếp tới kiểm thử và lựa chọn API.

### 8.3. Stream không tự làm phần tử bất biến

Nếu pipeline trả `List<MutableCustomer>`, việc dùng `toList()` chỉ khóa **cấu trúc kết quả**. Một `MutableCustomer` vẫn có thể bị gọi setter; các alias khác của object đó vẫn có thể sửa dữ liệu.

## 9. Bảng định hướng API Java 17

| Cách tạo | Cấu trúc sửa được? | Phụ thuộc alias nguồn sau tạo? | Null element | Ghi chú |
| --- | --- | --- | --- | --- |
| `new ArrayList<>(source)` | Có | Không (cấu trúc) | Có | Snapshot mutable, copy nông |
| `Collections.unmodifiableList(source)` | Không qua view | Có | Theo source | Live view, không snapshot |
| `Collections.unmodifiableList(new ArrayList<>(source))` | Không qua view | Không (cấu trúc) | Có | Snapshot tách nguồn, có null |
| `List.copyOf(source)` | Không | Không (cấu trúc) | Không | Snapshot unmodifiable, copy nông |
| `List.of(a,b)` | Không | Không có backing collection nguồn | Không | Phần tử vẫn có thể mutable |
| `Arrays.asList(array)` | `set` được | Có, backed by array | Có | Kích thước cố định |
| `Stream.toList()` | Không | Không do sửa List nguồn sau khi pipeline hoàn tất* | Có | Kết quả pipeline đã materialize |
| `Collectors.toList()` | Không được bảo đảm | Không do sửa List nguồn sau collect* | Tùy việc collect các giá trị | Không dựa vào mutability |
| `Collectors.toUnmodifiableList()` | Không | Không do sửa List nguồn sau collect* | Không | Kết quả không sửa |
| `Collectors.toCollection(ArrayList::new)` | Có | Không do sửa List nguồn sau collect* | Có | Muốn mutable có chủ đích |

Dấu `*`: với việc **sửa cấu trúc danh sách nguồn sau khi đã hoàn thành phép thu thập**. Các phần tử được đưa vào kết quả **vẫn có thể giữ cùng object mutable** và phản ánh thay đổi nội tại.

### 9.1. Tên “immutable” phải đi kèm phạm vi

Nên viết rõ trong tài liệu API:

> “Trả danh sách không cho sửa cấu trúc, là snapshot của thứ tự và phần tử tại thời điểm gọi. Các phần tử là immutable value object.”

Mô tả này mạnh hơn và kiểm thử được, khác với dòng comment mơ hồ “returns immutable List” khi phần tử là entity có setter.

## 10. Aliasing: nguồn sâu xa của lỗi “tự thay đổi”

Xét:

```java
final class MutableProduct {
    private String label;

    MutableProduct(String label) {
        this.label = label;
    }

    String label() {
        return label;
    }

    void rename(String newLabel) {
        label = newLabel;
    }
}

MutableProduct product =
    new MutableProduct("Old");

List<MutableProduct> source =
    new ArrayList<>(List.of(product));

List<MutableProduct> snapshot =
    List.copyOf(source);

product.rename("New");
```

`snapshot.get(0).label()` giờ là `"New"`. Vì:

```text
source ────────┐
               ▼
        MutableProduct(label="New")
               ▲
snapshot ──────┘
```

`List.copyOf` đã tách **collection container**, nhưng không tạo một `MutableProduct` khác.

### 10.1. “Bất biến nông” và “bất biến sâu”

**Bất biến nông (shallow immutability)**: không đổi cấu trúc/container ngoài cùng, nhưng những object mà container tham chiếu tới có thể đổi.

**Bất biến sâu (deep immutability)**: những đối tượng tham gia vào ý nghĩa của giá trị đều không thể bị sửa qua alias. Nói chính xác phải chọn **phạm vi đồ thị** và các kiểu được xem là thành phần của giá trị; một thuật toán copy sâu tổng quát cho mọi object Java không tự có sẵn.

### 10.2. Đây không chỉ là bài toán getter

Aliasing có thể xuất hiện qua:

- Collection truyền vào constructor.
- Collection trả qua getter.
- Element mutable trong List.
- List lồng trong Map.
- Array trong record/class.
- Entity ORM có quan hệ đến đối tượng khác.
- Key của HashMap bị sửa sau khi put.
- Closure/Supplier giữ tham chiếu dữ liệu đang thay đổi.

Một thiết kế bất biến cần xem **mọi đường ghi vào dữ liệu**, không chỉ method `add` của List ngoài cùng.

## 11. `final` và `record` không tạo deep immutability tự động

`final` ngăn gán lại **tham chiếu của field**, không ngăn sửa đối tượng mà field trỏ tới:

```java
final class Report {
    private final List<String> rows;

    Report(List<String> rows) {
        this.rows = rows;
    }

    List<String> rows() {
        return rows;
    }
}
```

Caller vẫn có thể sửa List đã đưa vào hoặc List được getter trả ra. Dùng `final` ở đây chỉ bảo đảm field `rows` không trỏ sang object khác.

### 11.1. Record có cùng vấn đề với collection lồng bên trong

```java
record Order(List<String> items) {}

List<String> source = new ArrayList<>();
source.add("A");

Order order = new Order(source);
source.add("B");

System.out.println(order.items());
// [A, B]
```

Record tự sinh constructor/accessor/`equals`/`hashCode`/`toString` cho các component, nhưng không deep-copy `List`. Một record có component mutable **không tự là deep immutable value**.

### 11.2. Tạo defensive copy trong compact constructor

```java
record Order(List<String> items) {
    Order {
        items = List.copyOf(items);
    }
}
```

Trong **compact canonical constructor**, tham số `items` được thay bằng snapshot; Java tự gán tham số cuối cùng vào field record sau phần thân constructor. Điều này bảo vệ cấu trúc List tại lúc tạo.

Vì phần tử ở đây là `String` immutable, `Order` có thể được xem là bất biến theo nội dung danh sách trong mô hình này.

**Quan trọng:** nếu kiểu là `List<MutableProduct>`, thay `List.copyOf` chưa đủ.

## 12. Defensive copy ở đầu vào: tránh nguồn sửa dữ liệu của object

Một constructor nên làm rõ ownership:

```java
record Catalog(List<String> codes) {
    Catalog {
        codes = List.copyOf(codes);
    }
}
```

Test ý tưởng:

```java
List<String> input = new ArrayList<>(
    List.of("A")
);

Catalog catalog = new Catalog(input);

input.add("B");

System.out.println(catalog.codes());
// [A]
```

Nếu không copy, tham chiếu của caller vẫn nắm quyền sửa dữ liệu nội bộ.

### 12.1. Null policy không tự biến mất

`List.copyOf(null)` ném `NullPointerException`; List chứa `null` cũng ném. Nếu domain muốn diễn đạt “không có danh sách” bằng empty, nên chuẩn hóa rõ ở boundary:

```java
List<String> normalized =
    raw == null
        ? List.of()
        : List.copyOf(raw);
```

Đây là **quy tắc nghiệp vụ mới**, không phải tính năng mặc định của `copyOf`. Nếu `null` phải bị coi là lỗi, dùng `Objects.requireNonNull` và trả lỗi phù hợp.

## 13. Defensive copy ở đầu ra: tránh caller sửa trạng thái nội bộ

Giả sử một class cần List mutable **bên trong** để thêm event:

```java
final class EventBuffer {
    private final List<String> events =
        new ArrayList<>();

    void add(String event) {
        events.add(event);
    }

    List<String> snapshot() {
        return List.copyOf(events);
    }
}
```

Mỗi `snapshot()` trả cấu trúc không sửa được và tách khỏi thay đổi của List nguồn sau đó.

```java
EventBuffer buffer = new EventBuffer();
buffer.add("A");

List<String> first = buffer.snapshot();

buffer.add("B");

List<String> second = buffer.snapshot();

System.out.println(first);  // [A]
System.out.println(second); // [A, B]
```

### 13.1. Snapshot khác live view

Nếu phương thức trên trả:

```java
return Collections.unmodifiableList(events);
```

thì `first` **cũng sẽ thấy "B"** sau khi buffer nhận thêm event. Đây là hợp đồng live view, không phải snapshot. Hai cách có thể cùng ngăn caller gọi `add` nhưng khác về **thời gian và tính ổn định của dữ liệu**.

### 13.2. Trả snapshot sau khi có đồng thời phải kiểm soát nguồn

`List.copyOf(events)` không tự biến một `ArrayList` đang bị thread khác sửa thành snapshot đồng bộ an toàn. Nếu nhiều thread gọi `add`/`snapshot`, class phải sử dụng lock, cấu trúc dữ liệu đồng thời phù hợp hoặc một chiến lược snapshot nguyên tử đã được thiết kế.

## 14. Một bản sao nông vẫn có thể bị sửa qua phần tử

Cách sau **chưa đủ** nếu element mutable:

```java
record Cart(List<MutableProduct> products) {
    Cart {
        products = List.copyOf(products);
    }
}
```

Vì `MutableProduct` còn setter `rename`, người giữ tham chiếu tới product vẫn có thể thay trạng thái bên trong Cart sau khi Cart được tạo.

### 14.1. Chuyển sang immutable value object

```java
record ProductSnapshot(
    String code,
    String label,
    long priceCents
) {
    ProductSnapshot {
        Objects.requireNonNull(code, "code");
        Objects.requireNonNull(label, "label");

        if (priceCents < 0) {
            throw new IllegalArgumentException(
                "negative price"
            );
        }
    }
}
```

Tạo snapshot từ entity:

```java
List<ProductSnapshot> items = entities.stream()
    .map(entity -> new ProductSnapshot(
        entity.code(),
        entity.label(),
        entity.priceCents()
    ))
    .toList();
```

Nếu `entity.code()` và `entity.label()` trả String và số nguyên được đọc ổn định, `ProductSnapshot` chứa toàn bộ thành phần có kiểu immutable. Điều này **tách ý nghĩa giá sản phẩm ở thời điểm snapshot khỏi entity** đang tiếp tục thay đổi trong DB/ORM.

### 14.2. Phải biết các trường nào tạo thành giá trị

Nếu quyết định báo giá cần cả `currency` và `taxPolicyVersion`, nhưng snapshot chỉ giữ giá và tên, nó **không đủ thông tin** để bảo toàn tính đúng của phép tính. Bất biến không cứu được một model thiếu trường nghiệp vụ.

## 15. Collection lồng nhau: cần đóng băng từng cấp

Với:

```java
List<List<String>> matrix;
```

chỉ bọc ngoài:

```java
List<List<String>> outer =
    List.copyOf(matrix);
```

mới làm bất biến **danh sách các hàng**. Mỗi `List<String>` bên trong vẫn có thể sửa nếu là ArrayList mutable.

```java
List<String> row = new ArrayList<>(
    List.of("A", "B")
);

List<List<String>> source =
    List.of(row);

List<List<String>> outer =
    List.copyOf(source);

row.set(0, "X");

System.out.println(outer.get(0));
// [X, B]
```

### 15.1. Snapshot từng hàng trước khi chép List ngoài

```java
List<List<String>> deepStructure = matrix.stream()
    .map(List::copyOf)
    .toList();
```

Mỗi hàng được `List.copyOf`, danh sách ngoài trả từ `Stream.toList()` cũng unmodifiable. Nếu các phần tử đều là `String` immutable, **đồ thị List hai tầng** này không có đường sửa qua alias đã có.

### 15.2. Miền null

`List.copyOf` không nhận hàng `null` hay phần tử trong hàng `null`. Nếu dữ liệu đầu vào cho phép null, thiết kế cần lựa chọn khác, không áp dụng phép map trên một hàng `null` rồi giả định tạo ra danh sách hợp lệ.

### 15.3. Rủi ro tạo alias trong code ứng dụng

Nếu một object có nhiều trường cùng trỏ vào một List con, snapshot riêng từng trường có thể làm mất **chính sách chia sẻ identity** mà caller dựa vào. Với model giá trị thuần, identity thường không là hợp đồng, nhưng nếu hệ thống cũ có quan hệ tham chiếu có nghĩa nghiệp vụ, phải xác nhận trước khi đổi sang deep copy.

## 16. `Map.copyOf`: snapshot map nhưng không đóng băng giá trị

Java 10 có:

```java
Map<String, Integer> source =
    new HashMap<>();

source.put("A", 1);

Map<String, Integer> copy =
    Map.copyOf(source);

source.put("B", 2);

System.out.println(copy);
// Chứa A=1, không thêm B=2.
```

Nếu key `String` và value `Integer`, đây là map có cấu trúc và phần tử bất biến trong phạm vi mô hình này.

Nhưng:

```java
Map<String, List<String>> roles =
    new HashMap<>();

List<String> admins =
    new ArrayList<>(List.of("read"));

roles.put("admin", admins);

Map<String, List<String>> snapshot =
    Map.copyOf(roles);

admins.add("write");

System.out.println(snapshot.get("admin"));
// [read, write]
```

Map ngoài không thêm/xóa/sửa entry được, nhưng List value còn mutable.

### 16.1. Copy cả value collection

```java
Map<String, List<String>> detached =
    new HashMap<>();

for (var entry : roles.entrySet()) {
    detached.put(
        entry.getKey(),
        List.copyOf(entry.getValue())
    );
}

Map<String, List<String>> frozen =
    Map.copyOf(detached);
```

Ở đây key là String, value là List<String> với String immutable. Đây là snapshot bất biến của **hai tầng dữ liệu** theo cấu trúc đã định.

**Lưu ý:** thứ tự lặp của Map trả về từ `Map.copyOf` **không phải thứ tự chèn được bảo đảm**. Nếu API yêu cầu thứ tự, phải chọn cấu trúc/hợp đồng order phù hợp thay vì mặc định HashMap hay `Map.copyOf` sẽ giữ thứ tự.

## 17. `Set.of` và `Set.copyOf`: không sửa được nhưng cần xét phần tử trùng

```java
Set<String> codes =
    Set.of("A", "B", "C");
```

Set factory không chấp nhận null hoặc các phần tử trùng theo `equals`:

```java
// IllegalArgumentException do duplicate:
Set.of("A", "A");
```

Trong khi `Set.copyOf` nhận một collection đầu vào và **loại bỏ các phần tử trùng** theo quy tắc Set:

```java
List<String> source =
    List.of("A", "A", "B");

Set<String> unique = Set.copyOf(source);

// Chứa A và B.
```

### 17.1. Không dùng Set nếu số lần xuất hiện là dữ liệu nghiệp vụ

Nếu danh sách dòng hàng có hai dòng cùng SKU nhưng quantity khác nhau, đổi sang `Set.copyOf` có thể làm mất thông tin. Tính bất biến **không đòi chuyển List sang Set**; phải giữ collection type phù hợp hợp đồng duplicate và order.

### 17.2. Equality của element cần ổn định

Một `Set<MutableCustomer>` có thể bị ảnh hưởng nếu `equals/hashCode` của element dựa vào field mutable và field đó bị sửa sau khi đưa vào Set. Trong trường hợp HashSet, điều này có thể phá khả năng tra cứu chính xác.

Vì vậy, deep immutability còn liên quan đến **khóa so sánh và định danh giá trị**, không chỉ việc chống `set` trên List.

## 18. Một mutable key có thể làm hỏng HashMap dù Map được bọc

Ví dụ:

```java
final class MutableKey {
    String code;

    MutableKey(String code) {
        this.code = code;
    }

    @Override
    public int hashCode() {
        return code.hashCode();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableKey key
            && code.equals(key.code);
    }
}
```

Đưa key vào Map:

```java
MutableKey key = new MutableKey("A");
Map<MutableKey, String> source =
    new HashMap<>();

source.put(key, "value");

// Nếu sửa key ở đây:
key.code = "B";
```

Dù key vẫn là cùng object, hash bucket theo giá trị cũ có thể không phù hợp để lookup bằng giá trị mới. Một unmodifiable wrapper không chặn sửa `key.code`. Ngay cả `Map.copyOf` cũng không biến key này thành immutable.

### 18.1. Chọn key bất biến

```java
record ProductKey(String code, int version) {
    ProductKey {
        Objects.requireNonNull(code, "code");
    }
}
```

Một record chỉ có các component immutable thích hợp sẽ có `equals`/`hashCode` ổn định theo giá trị. Tránh dùng entity có field mutable làm key nếu hash/equality phụ thuộc field đó.

## 19. Java array: chỗ dễ phá bất biến nhất

Array luôn có thể sửa phần tử:

```java
byte[] source = {1, 2, 3};

byte[] alias = source;

alias[0] = 9;

System.out.println(source[0]);
// 9
```

Một record chứa array **không tự phòng vệ**:

```java
record Payload(byte[] bytes) {}

byte[] source = {1, 2};
Payload payload = new Payload(source);

source[0] = 9;

// payload.bytes()[0] cũng bằng 9.
```

Thậm chí caller có thể gọi `payload.bytes()[1] = 8` để sửa chính array nội bộ.

### 19.1. Copy ở cả constructor và accessor

```java
final class SafePayload {
    private final byte[] bytes;

    SafePayload(byte[] input) {
        bytes = Objects.requireNonNull(
            input, "input"
        ).clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }

    int size() {
        return bytes.length;
    }
}
```

Hai lớp bảo vệ có mục đích khác nhau:

- **Copy đầu vào** ngăn caller cầm array gốc sửa dữ liệu sau khi xây dựng.
- **Copy đầu ra** ngăn caller lấy getter sửa array nội bộ.

`size()` chỉ trả primitive, nên không làm lộ alias.

### 19.2. Vì sao không nên dùng record array như một value object đơn giản?

`record` tự sinh `equals`/`hashCode` theo component. Với array, phép so sánh mặc định của component là **theo tham chiếu array**, không phải so nội dung từng byte như `Arrays.equals`. Nếu cần value equality cho payload, phải thiết kế `equals/hashCode` phù hợp hoặc biểu diễn dữ liệu theo một kiểu giá trị khác.

Và khi xử lý dữ liệu nhạy cảm, defensive copy **không tự đảm bảo bí mật được xóa khỏi bộ nhớ**: nhiều bản sao có thể làm tăng số nơi tồn tại dữ liệu. Cần chính sách vòng đời riêng.

## 20. Bất biến của record có List: compact constructor và accessor

Một ví dụ tương đối an toàn:

```java
record Line(String sku, int quantity) {
    Line {
        Objects.requireNonNull(sku, "sku");

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}

record Order(List<Line> lines) {
    Order {
        lines = List.copyOf(lines);
    }
}
```

Trong đồ thị này:

- `Line.sku` là String immutable.
- `Line.quantity` là primitive.
- `Order.lines` là snapshot List không sửa được.
- `Line` không expose object mutable.
- `Order.lines()` trả List đã unmodifiable nên không cần clone lại mỗi lần.

**Kết luận theo phạm vi:** `Order` là một immutable value object theo những component đã nêu và không có reference mutable khác được giữ.

### 20.1. Không đồng nhất bất biến và tính hợp lệ

Một `Order` bất biến vẫn có thể chứa **0 dòng**, tùy contract. Nếu nghiệp vụ yêu cầu ít nhất một dòng, cần validate:

```java
record NonEmptyOrder(List<Line> lines) {
    NonEmptyOrder {
        lines = List.copyOf(lines);

        if (lines.isEmpty()) {
            throw new IllegalArgumentException(
                "order needs at least one line"
            );
        }
    }
}
```

Immutability trả lời “có sửa được sau khi tạo không?”. Validation trả lời “giá trị tạo ra có hợp lệ theo nghiệp vụ không?”. Hai mục tiêu **bổ trợ nhưng khác nhau**.

## 21. Bất biến sâu không có một hàm `deepCopy` thần kỳ chung

Với dữ liệu lồng nhau:

```text
Customer
  ├─ name: String
  ├─ addresses: List<Address>
  │     └─ Address
  │           └─ tags: List<String>
  └─ preferences: Map<String, String>
```

Muốn bất biến sâu, cần đảm bảo:

1. `Customer` không expose trường mutable.
2. `addresses` được snapshot.
3. Mỗi `Address` là value object bất biến.
4. `Address.tags` cũng được snapshot.
5. `preferences` được snapshot và key/value bất biến.
6. Không có đường alias khác sửa trạng thái có ý nghĩa.

Một serializer/deserializer tùy tiện đôi khi tạo “bản sao”, nhưng có thể làm mất kiểu đặc biệt, identity graph, phân biệt null, field không serialize hoặc quyền truy cập. Một hàm deep copy chung cũng gặp vấn đề **chu kỳ tham chiếu**, shared references, file handle và những class không có public constructor.

### 21.1. Ưu tiên model hóa với value type

Đưa phần cần bất biến thành các record được thiết kế có chủ đích và sao chép collection ở mỗi tầng. Điều này dễ kiểm thử và suy luận hơn một cơ chế “đệ quy đóng băng mọi object” không có ranh giới rõ.

## 22. Một snapshot không thay đổi không có nghĩa “dữ liệu luôn mới nhất”

Một API cung cấp:

```java
Order snapshot = orderRepository.loadSnapshot(id);
```

có thể trả một Order immutable. Nhưng database ngoài kia có thể thay đổi sau khi snapshot được tạo. Bất biến nói rằng **giá trị của Order snapshot không thay đổi**, không nói rằng nó luôn phản ánh **trạng thái mới nhất của hệ thống**.

Phân biệt:

- **Immutability:** bản thân giá trị không đổi.
- **Consistency:** dữ liệu từ nhiều nguồn có cùng phiên bản/giao dịch không.
- **Freshness:** dữ liệu còn mới theo yêu cầu không.
- **Isolation:** các lần đọc trong transaction thấy trạng thái nào.
- **Authorization:** caller được quyền xem dữ liệu nào.

### 22.1. Version và snapshot

```java
record ProductPrice(
    String sku,
    long cents,
    long version
) {}
```

Nếu cần phát hiện giá đã thay đổi trước khi thanh toán, một immutable snapshot có `version` giúp thực hiện optimistic concurrency/version check ở imperative shell.

Không cache mãi một snapshot rồi suy rằng “immutable” là “đúng mãi mãi”.

## 23. Bất biến hỗ trợ hàm thuần và referential transparency như thế nào?

Một hàm thuần:

```java
static long totalQuantity(Order order) {
    return order.lines().stream()
        .mapToLong(Line::quantity)
        .sum();
}
```

Nếu `Order` và mọi `Line` thực sự bất biến theo nội dung, cùng một `order` luôn cho cùng lượng hàng, trừ những khác biệt nằm ngoài contract (chẳng hạn runtime failure không dự kiến).

Nếu `Order.lines` là unmodifiable view của một List nguồn còn mutable, kết quả có thể đổi:

```text
t0: order.lines = [A quantity=2]
    totalQuantity(order) = 2

t1: alias thêm B quantity=5
    totalQuantity(order) = 7
```

Mặt chữ ký, hàm chỉ đọc. Nhưng **đối tượng đầu vào thay đổi theo thời gian**, nên thay lời gọi bằng kết quả đã tính trước có thể sai. Immutability giúp bảo đảm **tính ổn định của đầu vào** cần cho suy luận theo giá trị.

### 23.1. Không phải mọi hàm trên immutable input đều thuần

```java
static long valuePlusCurrentTime(Order order) {
    return totalQuantity(order)
        + System.currentTimeMillis();
}
```

Hàm vẫn phụ thuộc clock, nên không thuần. Bất biến là điều kiện rất hữu ích, nhưng **không đủ** để loại bỏ I/O, random, clock hoặc side effect khác.

## 24. Immutable snapshot giúp composition rõ hơn

Với:

```java
record Invoice(List<Line> lines) {
    Invoice {
        lines = List.copyOf(lines);
    }
}
```

Ta có thể suy luận về nhiều phép biến đổi:

```java
static int countLines(Invoice invoice) {
    return invoice.lines().size();
}

static long totalQuantity(Invoice invoice) {
    return invoice.lines().stream()
        .mapToLong(Line::quantity)
        .sum();
}
```

Các hàm chỉ đọc một snapshot ổn định; không có nhu cầu nắm lock quanh từng hàm chỉ để tránh một bên khác thêm dòng vào List.

### 24.1. Quan hệ với `map` và Functor

```java
List<String> codes = invoice.lines().stream()
    .map(Line::sku)
    .toList();
```

Pipeline tạo List kết quả không sửa được; các `String` immutable. Nếu mapper thuần, đây là một phép biến đổi dữ liệu theo ngữ nghĩa dễ kiểm tra.

**Tuy nhiên**, “List là Functor” là cách nói trừu tượng về phép `map` bảo toàn cấu trúc và luật, không phải cam kết rằng mọi `Stream.map` callback có thể có side effect đều thuần. Chỉ khi lựa chọn callback đúng tiền điều kiện mới suy luận bằng luật `map(identity)` và composition một cách an toàn.

## 25. Tạo phiên bản mới thay vì sửa phiên bản cũ

Trong lập trình hàm, cập nhật thường được biểu diễn bằng **giá trị mới**:

```java
static Order withLine(
    Order original,
    Line newLine
) {
    List<Line> result =
        new ArrayList<>(original.lines());

    result.add(newLine);

    return new Order(result);
}
```

Sử dụng:

```java
Order before = new Order(
    List.of(new Line("A", 2))
);

Order after = withLine(
    before,
    new Line("B", 5)
);

System.out.println(before.lines().size());
// 1

System.out.println(after.lines().size());
// 2
```

`before` không bị sửa. Đây là cách mô hình hóa “state evolution” thành chuỗi các giá trị:

```text
Order v1 ── withLine(B) ──> Order v2
    │                            │
    └── vẫn dùng được             └── bản mới
```

### 25.1. Đánh đổi hiệu năng

Trong ví dụ, mỗi lần thêm dòng tạo một List mới nên có thể phải sao chép O(n) tham chiếu. Nếu làm cách này lặp lại n lần để xây List từ rỗng, tổng chi phí copy có thể gần O(n²).

Một phương án thực dụng: dùng builder/ArrayList mutable **cục bộ trong một scope**, rồi tạo immutable snapshot **một lần** ở ranh giới.

## 26. Bất biến không đồng nghĩa mỗi bước phải sao chép toàn bộ dữ liệu

Trong Functional Programming, các cấu trúc **persistent data structures** thường dùng **structural sharing**:

```text
Version A:
        rootA
       /     \
    branch1  branch2
       |
      nodeX

Version B sau một thay đổi:
        rootB
       /     \
   branch1'  branch2  ← chia sẻ
       |
      nodeY
```

Chỉ những nút nằm trên đường bị sửa cần được xây mới; những phần không đổi có thể dùng chung **vì chúng immutable**.

### 26.1. Phân biệt persistent và unmodifiable view

- **Unmodifiable view:** góc nhìn không sửa được vào một backing state có thể mutable.
- **Snapshot copy:** cấu trúc mới tách nguồn, có thể sao chép nhiều tham chiếu.
- **Persistent collection:** nhiều phiên bản bất biến chia sẻ các nút cấu trúc không đổi; có thể tối ưu cập nhật nhiều lần.

Java 17 standard library có `List.of`/`List.copyOf`, nhưng **không cung cấp một API persistent vector/trie tổng quát tương đương các thư viện persistent collections chuyên dụng**. Khi chọn thư viện ngoài, cần đánh giá cấu trúc, chi phí, thread-safety và contract riêng.

### 26.2. Structural sharing chỉ an toàn nếu các nút chia sẻ không bị sửa

Chia sẻ một node **mutable** rồi một bên sửa nó sẽ làm các version khác đổi theo. Đó không phải persistent immutability đúng nghĩa.

## 27. Immutability và concurrency: giảm shared mutable state, không loại bỏ mọi vấn đề

Một snapshot immutable phù hợp để **chia sẻ đọc** giữa nhiều thread vì không có thao tác sửa trên chính dữ liệu đó.

Ví dụ:

```java
Order stable = new Order(
    List.of(
        new Line("A", 2),
        new Line("B", 3)
    )
);

long total = stable.lines().parallelStream()
    .mapToLong(Line::quantity)
    .sum();
```

Với đầu vào ổn định, hàm mapping thuần, phép tổng hợp đúng miền và Java Stream API dùng đúng hợp đồng, không có race vì **sửa một List dùng chung**.

### 27.1. Công bố an toàn (*safe publication*) vẫn quan trọng

Một object bất biến được xây dựng đúng cần được chuyển giữa thread bằng cơ chế bảo đảm visibility phù hợp với Java Memory Model. Field `final` và cách xây dựng không để `this` thoát ra trước khi constructor hoàn tất là các thành phần hữu ích, nhưng không nên suy rằng mọi object có `final List` đều an toàn nếu List bên trong có mutable elements hoặc constructor publish `this` sai cách.

Ví dụ chuyển qua `BlockingQueue`, `CompletableFuture`, cơ chế lock/volatile thích hợp hoặc các cơ chế thread-safe khác có những quy tắc *happens-before* riêng; phải sử dụng đúng.

### 27.2. Unmodifiable wrapper không tạo thread safety cho backing List

```java
List<String> mutable = new ArrayList<>();
List<String> view =
    Collections.unmodifiableList(mutable);
```

Nếu thread A đọc `view` trong khi thread B gọi `mutable.add`, wrapper **không bổ sung đồng bộ**. Kết quả không thể coi là một immutable snapshot an toàn.

### 27.3. Immutable result không làm thao tác giao dịch atomic

Hai thread có thể cùng tạo giá trị mới từ cùng snapshot cũ và ghi đè cập nhật của nhau nếu thiếu compare-and-set/version/transaction. **Dữ liệu bất biến giúp tính toán an toàn hơn; việc cập nhật trạng thái dùng chung vẫn cần điều phối**.

## 28. `CopyOnWriteArrayList` là một trường hợp cần phân biệt

`CopyOnWriteArrayList` cho phép **sửa danh sách**, nhưng các operation sửa thường tạo mảng nền mới. Iterator có ngữ nghĩa snapshot tại lúc iterator được tạo, thuận tiện cho workload đọc nhiều, ghi ít.

```java
CopyOnWriteArrayList<String> values =
    new CopyOnWriteArrayList<>(
        List.of("A")
    );

var iterator = values.iterator();

values.add("B");

// Iterator cũ có thể chỉ duyệt snapshot cũ.
```

Đây **không phải List immutable**. `values.add("B")` là hợp lệ, và object List đó tiếp tục thay đổi trạng thái hiển thị ở các lần đọc mới.

### 28.1. Khi nào cần nghĩ đến COW?

Một registry listener có nhiều lần đọc/duyệt và rất ít lần cập nhật có thể phù hợp. Nhưng thêm/xóa lặp lại trên danh sách lớn có thể gây copy tốn kém; cũng cần xem memory retention của các snapshot iterator còn sống.

Không chọn COW chỉ vì thấy chữ “copy” rồi nghĩ nó bảo đảm deep immutability.

## 29. Bản sao và nguồn đang bị sửa đồng thời: ảnh chụp không tự nguyên tử

Nếu một thread đang sửa `ArrayList` và thread khác gọi:

```java
List<String> snapshot = List.copyOf(source);
```

không có bảo đảm từ `copyOf` rằng nó sẽ tạo được một **snapshot nguyên tử** của mọi thay đổi đang diễn ra. Việc duyệt nguồn không đồng bộ có thể gặp race hoặc exception tùy tình huống.

Muốn snapshot đồng bộ:

```java
final class ThreadSafeBuffer {
    private final Object lock = new Object();
    private final List<String> entries =
        new ArrayList<>();

    void add(String item) {
        synchronized (lock) {
            entries.add(item);
        }
    }

    List<String> snapshot() {
        synchronized (lock) {
            return List.copyOf(entries);
        }
    }
}
```

Lock bảo vệ **cả thao tác sửa lẫn tạo snapshot** trên cùng nguồn. Sau khi thoát lock, List kết quả không cần giữ lock để đọc cấu trúc.

### 29.1. Không chỉ đồng bộ phía reader

Nếu writer vẫn sửa `entries` mà không dùng cùng lock, việc reader `synchronized(lock)` **không tạo bảo vệ đúng**. Quy tắc đồng bộ là một hợp đồng giữa **mọi bên cùng truy cập trạng thái mutable**.

## 30. Unmodifiable Map view và những view có thể thay đổi theo nguồn

```java
Map<String, Integer> source =
    new HashMap<>();

source.put("A", 1);

Map<String, Integer> view =
    Collections.unmodifiableMap(source);

source.put("B", 2);

System.out.println(view.containsKey("B"));
// true
```

`Collections.unmodifiableMap` không cho sửa qua view, nhưng là **góc nhìn trực tiếp vào backing Map**. Các view con như `keySet()`, `values()`, `entrySet()` cũng phải được hiểu theo ngữ nghĩa unmodifiable view của wrapper, không tự biến nguồn thành bất biến.

Nếu code cần snapshot:

```java
Map<String, Integer> snapshot =
    Map.copyOf(source);
```

### 30.1. Map factory có những giới hạn khác List

`Map.of`/`Map.copyOf` không chấp nhận null key hoặc null value. `Map.of` không cho trùng key; `Map.copyOf` nhận đầu vào là Map đã có các key phân biệt theo cấu trúc Map.

Nếu API yêu cầu insertion order, cần thiết kế collection khác hoặc một biểu diễn ordered sequence. Không suy từ thứ tự in console của một `Map.copyOf` rằng thứ tự đó được đặc tả.

## 31. Bất biến có thể làm ranh giới cache rõ hơn

Một giá trị immutable có những ưu thế:

- Có thể chia sẻ nhiều nơi mà không lo một caller sửa nó.
- Có thể cache kết quả phép tính thuần theo input nếu key/value ổn định.
- Dễ so `equals` và thực hiện memoization.
- Có thể dùng làm snapshot cho undo/history.
- Giảm nhu cầu defensive copy khi mọi phía tuân bất biến đã xác nhận.

Nhưng:

- Cache cần chính sách TTL/invalidation nếu dữ liệu nguồn thay đổi.
- Immutable snapshot có thể lớn, giữ nhiều object lâu.
- Nếu key chứa mutable phần tử bên trong, hash/equality vẫn có thể bất ổn.
- Nếu giữ rất nhiều phiên bản persistent, memory vẫn có thể tăng.

**Không đồng nhất “immutable” với “không tốn tài nguyên” hay “dữ liệu luôn còn mới”.**

## 32. Bất biến và equality: nội dung khác identity

Hai immutable List cùng nội dung:

```java
List<String> first = List.of("A", "B");

List<String> second = List.copyOf(
    new ArrayList<>(List.of("A", "B"))
);

System.out.println(first.equals(second));
// true
```

Không nên dùng:

```java
// Không phải hợp đồng equality:
first == second
```

Một implementation có thể tái sử dụng hoặc không tái sử dụng instance tùy tình huống. Tư duy theo giá trị khuyến khích kiểm thử **equality dựa trên nội dung** thay vì identity của collection.

### 32.1. Mutable element phá tính ổn định của hash

Nếu một record dùng `List<MutableProduct>` làm component, `hashCode` có thể thay khi element sửa nội dung ảnh hưởng hash. Nếu object được dùng như key HashMap hoặc phần tử HashSet, cấu trúc hash có thể bị ảnh hưởng.

Lựa chọn an toàn hơn là value object bất biến xuyên suốt các component tham gia equality/hash.

## 33. Chọn hợp đồng “chỉ đọc” khi nguồn được phép cập nhật

Một số ứng dụng **thật sự cần view live**, ví dụ:

- Một bảng dashboard muốn đọc trạng thái hiện tại.
- Một service cung cấp live registry của worker hiện có.
- Một component cần nhìn dữ liệu đang cập nhật mà không có quyền ghi.

Trong các trường hợp đó, “unmodifiable live view” có thể là đúng, **nếu** có chính sách đồng thời và người gọi biết rằng kết quả có thể thay giữa hai lượt đọc.

Ví dụ hợp đồng:

> “productsLive() trả góc nhìn không sửa được; nội dung có thể thay giữa các lần đọc do cập nhật của Inventory. Caller không được dựa vào snapshot nhất quán trừ khi dùng productsSnapshot().”

Đặt tên hai phương thức khác nhau có thể ngăn cả một lớp bug về timing và đồng thời.

## 34. Chọn immutable snapshot khi cần kết quả ổn định

Các tình huống nên cân nhắc snapshot:

- Tính báo giá tại thời điểm đặt hàng.
- Dữ liệu cấu hình cho một request.
- Danh sách quyền cần xem nhất quán trong một bước kiểm tra.
- Payload event để xuất khỏi domain.
- Kết quả test mong muốn không đổi khi nguồn tiếp tục cập nhật.
- Dữ liệu phục vụ undo/redo.
- Đầu vào của một pipeline thuần có nhiều phép gấp hoặc chạy song song.

Snapshot bảo vệ **nội dung đầu vào trong scope**, nhưng không tự xử lý authorization, hiệu lực thời gian và transaction consistency giữa nhiều nguồn.

### 34.1. Snapshot tại đúng ranh giới

```text
Mutable API / Database / UI state
                 │
                 ▼
         Validate + snapshot
                 │
                 ▼
         Immutable domain value
                 │
                 ▼
       Pure transform / compose
                 │
                 ▼
          Immutable result
                 │
                 ▼
       Imperative shell / I/O
```

Đây là mô hình **functional core, imperative shell**: nhận trạng thái ở biên, chuyển thành giá trị có thể suy luận, tính toán trong core, rồi thực hiện hiệu ứng theo quy trình riêng.

## 35. Lời giải Java 17 hoàn chỉnh: thiết kế Order bất biến

Đoạn mã sau có thể lưu thành `ImmutableOrderDemo.java` trong dự án thực hành riêng. Đây là ví dụ **tự chứa**, không cần thư viện ngoài Java 17.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ImmutableOrderDemo {
    private ImmutableOrderDemo() {}

    public record Line(
        String sku,
        int quantity,
        long unitPriceCents
    ) {
        public Line {
            Objects.requireNonNull(sku, "sku");

            if (sku.isBlank()) {
                throw new IllegalArgumentException(
                    "sku is blank"
                );
            }

            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }

            if (unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                    "negative price"
                );
            }
        }
    }

    public record Order(List<Line> lines) {
        public Order {
            lines = List.copyOf(lines);
        }

        public Order withAdded(Line line) {
            Objects.requireNonNull(line, "line");

            List<Line> next =
                new ArrayList<>(lines);

            next.add(line);

            return new Order(next);
        }

        public long totalQuantity() {
            return lines.stream()
                .mapToLong(Line::quantity)
                .reduce(0L, Math::addExact);
        }

        public long totalPriceCents() {
            return lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                    line.unitPriceCents(),
                    (long) line.quantity()
                ))
                .reduce(0L, Math::addExact);
        }
    }

    public static void main(String[] args) {
        List<Line> mutableSource =
            new ArrayList<>();

        mutableSource.add(
            new Line("A", 2, 100L)
        );

        Order first = new Order(mutableSource);

        // Thay đổi nguồn sau khi tạo Order.
        mutableSource.add(
            new Line("B", 1, 20L)
        );

        // first vẫn chỉ có A.
        if (first.lines().size() != 1) {
            throw new AssertionError(
                "source alias changed snapshot"
            );
        }

        Order second = first.withAdded(
            new Line("C", 3, 5L)
        );

        if (first.totalQuantity() != 2L) {
            throw new AssertionError(
                "first order was mutated"
            );
        }

        if (second.totalQuantity() != 5L) {
            throw new AssertionError(
                "second order quantity is wrong"
            );
        }

        if (second.totalPriceCents() != 215L) {
            throw new AssertionError(
                "second order price is wrong"
            );
        }

        System.out.println(
            "immutable order snapshot: OK"
        );
    }
}
```

### 35.1. Vì sao code này được coi là immutable trong miền bài?

- `Line` chứa String và primitive, không có field mutable lồng bên trong.
- `Order` dùng `List.copyOf` ở compact constructor.
- `withAdded` tạo List cục bộ mới và trả Order mới, không sửa Order cũ.
- `Order.lines()` trả List unmodifiable.
- `totalQuantity` và `totalPriceCents` không làm mutation bên ngoài.
- `Math.multiplyExact`/`Math.addExact` làm rõ chính sách **không chấp nhận tràn số** trong tổng tiền/số lượng.

### 35.2. Vì sao đây vẫn không phải “tất cả vấn đề đã giải quyết”?

- Object có thể chứa dữ liệu nghiệp vụ đã cũ so với DB.
- Danh sách Order có thể rỗng vì constructor không cấm.
- Không có currency/tax policy/discount trong mô hình mẫu.
- Không có persistence, transaction hoặc unique inventory reservation.
- Với danh sách rất lớn, `withAdded` copy O(n) tham chiếu; cần đánh giá cấu trúc persistent nếu cập nhật thường xuyên.

Đây là bài học về **bất biến và ranh giới API**, không phải hệ thống thương mại điện tử hoàn chỉnh.

## 36. Một ví dụ sâu hơn: Map chứa List giá trị

Để phòng vệ với nhiều cấp:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record PermissionSnapshot(
    Map<String, List<String>> permissions
) {
    PermissionSnapshot {
        Objects.requireNonNull(
            permissions, "permissions"
        );

        Map<String, List<String>> detached =
            new HashMap<>();

        for (var entry : permissions.entrySet()) {
            detached.put(
                Objects.requireNonNull(
                    entry.getKey(), "role"
                ),
                List.copyOf(
                    entry.getValue()
                )
            );
        }

        permissions = Map.copyOf(detached);
    }
}
```

Giả định mã role và permission là String, không dùng null, không yêu cầu thứ tự duyệt Map. Mọi List value đã được snapshot, Map ngoài được snapshot, nên source mutable sau đó không thể thêm quyền vào snapshot theo các đường alias đã biết.

### 36.1. Không dùng bản sao để “đóng băng” quyền thật ngoài hệ thống

`PermissionSnapshot` có thể ổn định nhưng quyền người dùng trong hệ thống trung tâm có thể bị thu hồi sau khi snapshot tạo. Chính sách authorization phải quy định **snapshot có thời hạn**, khi nào làm mới và rủi ro truy cập với dữ liệu stale.

Bất biến của data model và **hiệu lực của quyết định bảo mật** là hai yêu cầu khác nhau.

## 37. Kiểm thử JUnit 5: chứng minh cả hai đường alias

Một test chỉ kiểm tra `assertThrows` trên List trả về là **chưa đủ**. Cần kiểm tra cả:

1. Caller không sửa được qua accessor.
2. Caller sửa nguồn gốc **không làm snapshot thay đổi**.

Dùng lớp `ImmutableOrderDemo` ở mục 35.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ImmutableOrderDemoTest {
    @Test
    void sourceMutationDoesNotChangeOrder() {
        List<ImmutableOrderDemo.Line> source =
            new ArrayList<>();

        source.add(
            new ImmutableOrderDemo.Line(
                "A", 2, 100L
            )
        );

        var order =
            new ImmutableOrderDemo.Order(source);

        source.add(
            new ImmutableOrderDemo.Line(
                "B", 1, 20L
            )
        );

        assertEquals(1, order.lines().size());
        assertEquals("A", order.lines().get(0).sku());
    }

    @Test
    void callerCannotModifyOrderStructure() {
        var order = new ImmutableOrderDemo.Order(
            List.of(
                new ImmutableOrderDemo.Line(
                    "A", 2, 100L
                )
            )
        );

        assertThrows(
            UnsupportedOperationException.class,
            () -> order.lines().add(
                new ImmutableOrderDemo.Line(
                    "B", 1, 20L
                )
            )
        );
    }

    @Test
    void withAddedReturnsNewOrder() {
        var original = new ImmutableOrderDemo.Order(
            List.of(
                new ImmutableOrderDemo.Line(
                    "A", 2, 100L
                )
            )
        );

        var updated = original.withAdded(
            new ImmutableOrderDemo.Line(
                "B", 1, 20L
            )
        );

        assertEquals(1, original.lines().size());
        assertEquals(2, updated.lines().size());
        assertEquals(220L, updated.totalPriceCents());
    }
}
```

### 37.1. Test phần tử nested mutable nếu model có nó

Nếu Line là class mutable, hãy giữ reference bên ngoài tới Line trước khi xây Order, sửa field Line rồi kiểm tra Order. Test đó sẽ bắt bug `List.copyOf` chỉ copy nông.

### 37.2. Không test bằng identity

`assertNotSame(source, copy)` không phải bằng chứng đúng cho mọi collection API vì có những tối ưu tái sử dụng instance hợp lệ. Test **nội dung không thay khi sửa nguồn mutable**, và **không có phương thức sửa cấu trúc qua API** mới phản ánh hợp đồng.

## 38. Kiểm thử các API khác nhau để nhận diện đúng ngữ nghĩa

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.*;
import org.junit.jupiter.api.Test;

class CollectionSemanticsTest {
    @Test
    void unmodifiableViewStillReflectsSource() {
        List<String> source =
            new ArrayList<>(List.of("A"));

        List<String> view =
            Collections.unmodifiableList(source);

        assertThrows(
            UnsupportedOperationException.class,
            () -> view.add("B")
        );

        source.add("B");

        assertEquals(List.of("A", "B"), view);
    }

    @Test
    void copyOfDoesNotReflectSourceStructure() {
        List<String> source =
            new ArrayList<>(List.of("A"));

        List<String> snapshot = List.copyOf(source);

        source.add("B");

        assertEquals(List.of("A"), snapshot);
    }

    @Test
    void arraysAsListAllowsSet() {
        String[] array = {"A", "B"};

        List<String> fixed = Arrays.asList(array);

        fixed.set(0, "X");

        assertEquals("X", array[0]);

        assertThrows(
            UnsupportedOperationException.class,
            () -> fixed.add("C")
        );
    }

    @Test
    void streamToListAllowsNullButRejectsAdd() {
        List<String> result =
            java.util.stream.Stream
                .<String>of("A", null)
                .toList();

        assertEquals(2, result.size());
        assertNull(result.get(1));

        assertThrows(
            UnsupportedOperationException.class,
            () -> result.add("B")
        );
    }
}
```

### 38.1. Test null contract

```java
@Test
void copyOfRejectsNullElements() {
    List<String> source = new ArrayList<>();
    source.add(null);

    assertThrows(
        NullPointerException.class,
        () -> List.copyOf(source)
    );
}
```

Test này quan trọng nếu code có ý định thay đổi implementation từ một List chấp nhận null sang `copyOf`.

## 39. Kiểm thử defensive array copy

Nếu dùng `SafePayload` ở mục 19:

```java
@Test
void payloadDefendsBothInputAndOutput() {
    byte[] input = {1, 2, 3};

    SafePayload payload =
        new SafePayload(input);

    // Mutate nguồn sau constructor.
    input[0] = 9;

    // Mutate array trả về từ getter.
    byte[] exposed = payload.bytes();
    exposed[1] = 8;

    assertArrayEquals(
        new byte[] {1, 2, 3},
        payload.bytes()
    );
}
```

Nếu bỏ copy đầu vào, test fail tại byte đầu. Nếu bỏ copy đầu ra, test fail tại byte thứ hai. Đây là một cách thực tế để **tách rõ hai đường alias** cần đóng.

## 40. Property-based testing: bất biến là các quan hệ quan sát được

Các property nên thử trên nhiều danh sách đầu vào:

1. **Snapshot membership:** sau khi tạo Order, sửa source không đổi danh sách dòng Order.
2. **No mutation through accessor:** caller không thể add/remove/set trên List kết quả.
3. **Equality by value:** hai Order xây từ cùng các Line bất biến có `equals` như nhau.
4. **Functional update:** `withAdded` không đổi Order gốc.
5. **Size relation:** `withAdded` tăng `lines.size()` đúng 1.
6. **Quantity relation:** tổng quantity mới bằng tổng cũ cộng quantity dòng thêm, nếu không overflow.
7. **Nested immutability:** sửa collection con của nguồn không làm nested snapshot đổi nếu thiết kế copy từng tầng.
8. **Array isolation:** sửa array trước/sau gọi getter không đổi dữ liệu nội bộ.
9. **Null policy:** null bị từ chối hoặc được xử lý rõ, không tùy tiện.
10. **No hidden alias:** dữ liệu nội bộ không lộ qua một đường accessor khác.

### 40.1. Sinh dữ liệu biên

Dùng các trường hợp:

```text
[]
[A]
[A, B]
[A, A]             // duplicate
[null]             // nếu contract cho phép/không cho phép
List rất dài
List chứa phần tử mutable
List lồng trong Map
Array bị sửa sau khi tạo
Nguồn cập nhật giữa hai lần snapshot
Các mã Unicode
Giá trị biên số học
```

Một test happy path chỉ kiểm tra `List.of("A","B")` không thể chứng minh deep immutability.

### 40.2. Bằng chứng test không thay phân tích ownership

Một bộ test không thể thử tất cả alias có thể tồn tại trong ứng dụng. Cần thiết kế ranh giới ownership rõ, đọc kiểu dữ liệu component và bảo đảm không có đường mutator “bí mật” ở tầng dưới.

## 41. Refactor cần kiểm tra cả cấu trúc lẫn hành vi

Nếu đổi:

```java
return new ArrayList<>(source);
```

thành:

```java
return List.copyOf(source);
```

ta đã đổi ít nhất một điều: caller **không thể sửa cấu trúc kết quả** nữa. Nếu hợp đồng cũ cho phép caller tự thêm phần tử vào List độc lập, refactor không còn behavior-preserving.

Nếu đổi:

```java
return Collections.unmodifiableList(source);
```

thành:

```java
return List.copyOf(source);
```

ta đổi từ **live view** sang **snapshot**. Nếu caller đang dựa vào việc thấy cập nhật mới từ source, refactor thay semantics thời gian.

Nếu đổi:

```java
return Collections.unmodifiableList(
    new ArrayList<>(source)
);
```

thành `List.copyOf(source)`, phải xét **null element policy**, khả năng thay đổi representation/identity và các yếu tố công khai khác. Hai cách thường có cùng mục tiêu snapshot cấu trúc unmodifiable khi dữ liệu không null, nhưng không đồng nhất tuyệt đối cho mọi miền.

### 41.1. Ma trận đánh giá thay đổi

| Quan sát | Câu hỏi |
| --- | --- |
| Khả năng add/remove/set | Có thay không? |
| Thay source sau return | Kết quả có tiếp tục đổi không? |
| Null/duplicate | Có bị từ chối hoặc mất không? |
| Thứ tự | Có được giữ đúng hợp đồng không? |
| Equality/hash | Mutable element có làm đổi kết quả không? |
| Concurrency | Đường đọc/ghi có còn an toàn không? |
| Memory | Copy có giữ graph lâu hoặc tăng allocation không? |
| Tài nguyên | Snapshot có giữ entity/ORM session ngoài ý định không? |

## 42. Hiệu năng: view, snapshot và persistent structure đánh đổi gì?

Một cách ước lượng:

| Chiến lược | Chi phí tạo | Chi phí cập nhật | Bộ nhớ giữ | Hợp đồng |
| --- | --- | --- | --- | --- |
| Unmodifiable view | Thường nhỏ | Backing source cập nhật như cũ | View có thể giữ nguồn | Live view không cho sửa qua wrapper |
| `List.copyOf` từ mutable List | Thường O(n) theo số phần tử | Không có cập nhật in-place trên kết quả | O(n) tham chiếu; element không copy sâu | Snapshot cấu trúc |
| Deep snapshot hai tầng | Tùy tổng số phần tử lồng | Không sửa in-place | Lớn hơn shallow copy | Bất biến trong đồ thị đã snapshot |
| Copy-on-update List | Thường copy O(n) mỗi lần thêm | O(n) | Nhiều phiên bản có thể giữ memory | Giá trị mới, dễ suy luận |
| Persistent vector/trie | Tùy cấu trúc | Thường theo chiều sâu cấu trúc | Chia sẻ node immutable | Nhiều phiên bản bất biến |
| `CopyOnWriteArrayList` | Tùy thao tác | Ghi có thể sao chép array | Snapshot iterator có thể giữ array cũ | Mutable thread-safe với snapshot iterators |

Đây là bảng **mô hình tư duy**, không phải benchmark. Runtime có thể tối ưu một số bản copy hoặc tái sử dụng immutable instance; cần đo trên dữ liệu thật.

### 42.1. Retention của view

Một `subList(0,10)` từ một ArrayList rất lớn là view, có thể giữ backing storage của danh sách gốc. Nếu chỉ muốn giữ 10 phần tử độc lập:

```java
List<String> ten = List.copyOf(
    source.subList(0, 10)
);
```

Nhưng 10 phần tử vẫn có thể tham chiếu object nặng. Nếu cần giải phóng cả graph nguồn, cần tạo **projection** nhỏ hoặc deep snapshot phù hợp.

## 43. Những ngộ nhận cần loại bỏ

### Ngộ nhận 1 — “Không gọi setter thì object immutable”

Không. Các alias khác có thể sửa trạng thái.

### Ngộ nhận 2 — “`Collections.unmodifiableList` là copy”

Không. Nó là view; backing List có thể tiếp tục thay đổi.

### Ngộ nhận 3 — “`List.copyOf` deep-copy mọi phần tử”

Không. Nó snapshot cấu trúc và giữ các element reference.

### Ngộ nhận 4 — “Record và final field tự tạo deep immutability”

Không. Component là List, Map, array hoặc mutable entity vẫn có thể đổi.

### Ngộ nhận 5 — “`Arrays.asList` là immutable vì add ném lỗi”

Không. `set` được hỗ trợ và thay array nền.

### Ngộ nhận 6 — “`Stream.toList()` giống `Collectors.toList()` ở mọi phiên bản Java”

Không. `Stream.toList()` là unmodifiable theo hợp đồng Java 17; `Collectors.toList()` không cam kết mutability.

### Ngộ nhận 7 — “`List.of` với element mutable là deep immutable”

Không. Element vẫn thay đổi qua alias.

### Ngộ nhận 8 — “Immutable List luôn không có null”

Không đúng với mọi unmodifiable List. `Stream.toList()` có thể chứa null; `List.copyOf`/`List.of` không cho phép.

### Ngộ nhận 9 — “Set là lựa chọn immutable hơn List”

Cả List/Set đều có factory unmodifiable; chọn Set có thể **làm mất duplicate và order**, phá nghiệp vụ.

### Ngộ nhận 10 — “Copy List giải quyết mọi race”

Không. Phải bảo đảm nguồn ổn định trong lúc copy và object lồng bên trong không bị sửa sai.

### Ngộ nhận 11 — “Immutable object luôn là dữ liệu mới nhất”

Không. Snapshot bất biến theo thời điểm tạo, có thể stale.

### Ngộ nhận 12 — “Immutable data tự giải quyết transaction”

Không. Cập nhật trạng thái chung vẫn cần concurrency control/idempotency/transaction.

### Ngộ nhận 13 — “Một List immutable cần được clone mỗi lần getter”

Không nếu toàn bộ đồ thị được bảo vệ thích hợp. Trả chính immutable List đã snapshot là đủ; clone lại không thêm an toàn cấu trúc.

### Ngộ nhận 14 — “Mọi lần đổi giá trị phải copy cả cây”

Persistent data structures chia sẻ node **immutable** giữa các phiên bản.

### Ngộ nhận 15 — “`List.copyOf` chắc chắn trả instance khác”

Không có cam kết identity như vậy. So bằng nội dung và hành vi.

### Ngộ nhận 16 — “Bất biến có nghĩa không dùng biến mutable cục bộ”

Không. Builder/accumulator cục bộ là kỹ thuật thực dụng khi không để mutable reference thoát ra ngoài.

## 44. Quy trình thiết kế một immutable value object

Một checklist thực hành:

1. **Liệt kê các field** tham gia ý nghĩa của giá trị.
2. **Phân loại kiểu:** primitive, String, record immutable, List/Map, array, entity mutable.
3. **Xác định vòng đời:** snapshot tại constructor, tại request hay live view?
4. **Xác định null/empty/duplicate/order policy** trước khi chọn collection.
5. **Đóng mọi alias đầu vào** bằng defensive copy hoặc projection cho các đối tượng cần thiết.
6. **Đóng mọi alias đầu ra**: không expose mutable array/collection/entity nội bộ.
7. **Đảm bảo tính bất biến của các phần tử**, lặp lại ở từng tầng dữ liệu.
8. **Kiểm tra equality/hash** nếu giá trị làm key hoặc bị cache.
9. **Kiểm tra concurrent ownership** và safe publication khi chia sẻ giữa thread.
10. **Kiểm tra tương đương khi refactor**: live vs snapshot, mutable vs unmodifiable, chính sách null.
11. **Đo chi phí** nếu dữ liệu lớn hoặc được cập nhật thường xuyên.
12. **Viết test theo hành vi**, nhất là hai đường mutation qua nguồn và qua getter.

```text
Define contract
     │
     ▼
Identify mutable references
     │
     ▼
Choose snapshot/live policy
     │
     ▼
Copy/projection at ingress
     │
     ▼
Protect egress
     │
     ▼
Test alias mutation + boundaries
     │
     ▼
Publish/share with lifecycle guarantees
```

## 45. Bài tập thực hành

### Bài 1 — Phân loại API

Với `new ArrayList<>(source)`, `List.copyOf(source)`, `Collections.unmodifiableList(source)`, `Arrays.asList(array)` và `List.of("A","B")`, phân loại: mutable, fixed-size, unmodifiable view, snapshot cấu trúc. Nêu trường hợp source sửa sau khi tạo.

### Bài 2 — View và snapshot

Tạo `ArrayList` chứa `["A"]`. Tạo cả `view` và `snapshot`, thêm `"B"` vào source. Dự đoán kết quả và chạy test.

### Bài 3 — Bug constructor giữ alias

Viết `record Catalog(List<String> codes)` không copy. Cho source thêm phần tử sau construction. Sửa bằng compact constructor và test.

### Bài 4 — Getter lộ mutable List

Viết class `EventBuffer` giữ ArrayList private, trả thẳng `events`. Tạo test dùng getter `clear()` làm hỏng state. Sửa bằng snapshot, phân biệt với live view.

### Bài 5 — Phần tử mutable

Dùng `List.copyOf` trên `List<MutableProduct>`; sau đó gọi setter qua một reference bên ngoài. Giải thích vì sao List vẫn thấy thay đổi; sửa model sang `ProductSnapshot`.

### Bài 6 — List hai tầng

Tạo `List<List<String>>` với List con mutable. Chỉ bọc ngoài bằng `List.copyOf`, sửa List con. Sau đó dùng `map(List::copyOf).toList()` và test không còn alias mutable trong đồ thị được mô hình hóa.

### Bài 7 — Map chứa List

Tạo `Map<String,List<String>>` có value mutable. So kết quả của `Map.copyOf(source)` với bản copy thêm `List.copyOf` cho từng value.

### Bài 8 — Array hai đường

Viết `SafePayload` copy đầu vào và đầu ra. Test sửa cả array gốc và array getter; bảo đảm bytes nội bộ không đổi.

### Bài 9 — Record array equality

Tạo hai record chứa hai array khác nhau nhưng cùng nội dung. Quan sát `equals` của record mặc định, so sánh với `Arrays.equals` và đề xuất value class phù hợp nếu cần equality theo nội dung.

### Bài 10 — `Arrays.asList`

Tạo array hai phần tử, gọi `set` trên List rồi đọc array. Gọi `add` và xác nhận exception. Giải thích “fixed-size” khác “immutable”.

### Bài 11 — Null policy

So `List.copyOf(sourceWithNull)`, `Stream.of("A",null).toList()` và `Collections.unmodifiableList(new ArrayList<>(sourceWithNull))`. Viết đặc tả khi nào null bị cấm và khi nào được biểu diễn bằng `Optional`.

### Bài 12 — Set duplicate

Đưa `["A","A","B"]` vào `Set.copyOf` và thử `Set.of("A","A")`. Giải thích vì sao dùng Set cho cart line có thể phá số lượng dòng.

### Bài 13 — Mutable Map key

Tạo key có `hashCode` phụ thuộc field mutable. Thêm key vào HashMap rồi sửa field; chứng minh lookup không còn đáng tin. Sửa bằng immutable record key.

### Bài 14 — Stream result

So `Stream.toList()` và `Collectors.toList()` về hợp đồng mutability. Viết code tạo ArrayList mutable rõ ràng bằng `toCollection(ArrayList::new)`.

### Bài 15 — Functional update

Viết `withAdded` trả Order mới, giữ Order cũ không đổi. Test size, contents và totalQuantity với số lượng dương.

### Bài 16 — Overflow

Tạo Order với `quantity × price` gần `Long.MAX_VALUE`. Kiểm tra `Math.multiplyExact`/`Math.addExact` và giải thích bất biến không tự ngăn lỗi số học.

### Bài 17 — Concurrent snapshot

Tạo `ThreadSafeBuffer` với writer và reader dùng cùng lock. Trình bày vì sao chỉ synchronized ở reader không đủ. Không dùng `Thread.sleep` như một chứng minh về tính đúng đồng thời.

### Bài 18 — Persistent vs copy-on-update

Mô tả cách thêm phần tử vào immutable List bằng copy và một persistent vector bằng structural sharing. So chi phí cập nhật và retained memory của nhiều phiên bản.

### Bài 19 — Live view có chủ đích

Thiết kế `productsLive()` và `productsSnapshot()` cho một Inventory. Ghi rõ contract về freshness, snapshot và concurrent access; tạo hai test khác nhau.

### Bài 20 — Review model thực tế

Chọn một DTO trong dự án Java có field List/Map/array. Vẽ đồ thị tham chiếu, đánh dấu mutator/alias, quyết định tầng nào cần snapshot, đề xuất JUnit test và ước lượng chi phí.

## 46. Câu hỏi tự đánh giá

1. Read-only API khác unmodifiable collection ở đâu?
2. Unmodifiable view khác immutable snapshot thế nào?
3. Tại sao `Collections.unmodifiableList` không ngăn nguồn thay đổi?
4. Thế nào là aliasing?
5. `final List` có ngăn `add` lên object List không?
6. `record` có deep-copy List component không?
7. Vì sao `List.copyOf` chỉ là snapshot nông theo phần tử?
8. Khi nào `List.copyOf` có thể tái sử dụng instance?
9. Tại sao không dùng `==` để kiểm tra nội dung immutable List?
10. `List.of` có cho phần tử null không?
11. `List.copyOf` có cho phần tử null không?
12. `Stream.toList()` trong Java 17 có cho null không?
13. `Stream.toList()` có cho `add` không?
14. `Collectors.toList()` cam kết gì về mutability?
15. API nào để thu Stream vào ArrayList mutable theo ý định rõ?
16. `Arrays.asList` có cho `set` không?
17. `Arrays.asList` có backed by array không?
18. Vì sao một `List<StringBuilder>` không deep immutable dù là `List.of`?
19. Vì sao phải phòng vệ cả constructor và accessor với array?
20. Record chứa byte[] có equality theo nội dung array mặc định không?
21. `Map.copyOf` có snapshot List value lồng bên trong không?
22. `Set.copyOf` xử lý phần tử trùng như thế nào?
23. `Set.of` xử lý duplicate và null thế nào?
24. Vì sao đổi List sang Set có thể làm mất dữ liệu?
25. HashMap với key mutable nguy hiểm ở chỗ nào?
26. Khi nào kiểu String và primitive giúp làm immutable record dễ hơn?
27. `List.copyOf(matrix)` có bảo vệ các List con không?
28. Cách copy từng tầng cho `List<List<String>>` là gì?
29. Shallow copy và deep copy khác nhau thế nào?
30. Vì sao không tồn tại một cách deep-copy Java object graph tổng quát vô điều kiện?
31. Một snapshot immutable có bảo đảm dữ liệu DB mới nhất không?
32. Immutable snapshot khác transaction consistency thế nào?
33. Bất biến hỗ trợ referential transparency theo cách nào?
34. Hàm đọc System.currentTimeMillis trên immutable input có thuần không?
35. Functional update khác mutation in-place như thế nào?
36. Vì sao copy-on-update List có thể tốn O(n²) khi thêm từng phần tử?
37. Structural sharing trong persistent collection là gì?
38. Vì sao structural sharing yêu cầu node chia sẻ bất biến?
39. Unmodifiable wrapper có làm backing ArrayList thread-safe không?
40. Safe publication là vấn đề gì?
41. Vì sao copy từ nguồn đang sửa đồng thời không tự tạo snapshot atomic?
42. `CopyOnWriteArrayList` có immutable không?
43. Khi nào live view là hợp đồng đúng?
44. Khi nào snapshot là hợp đồng đúng?
45. Tại sao immutable List có thể vẫn giữ object graph lớn trong memory?
46. Cần test những đường alias nào để xác minh tính bất biến?
47. Vì sao thay unmodifiable live view bằng List.copyOf có thể đổi semantics?
48. Vì sao bảo vệ tính bất biến không đồng nghĩa bảo vệ mọi quyền truy cập hoặc bảo mật?

## 47. Tổng kết: hãy nói chính xác mình đang bảo đảm mức nào

Một collection **chỉ đọc đối với một caller** chưa chắc không thể thay đổi. Một **unmodifiable view** chặn các thao tác sửa qua chính view nhưng có thể phản ánh mọi thay đổi ở backing collection. Một **immutable snapshot** tách cấu trúc khỏi nguồn, nhưng nếu những phần tử bên trong còn mutable, giá trị được quan sát **chưa thực sự bất biến sâu**.

Bảng ghi nhớ:

```text
Read-only by usage
    └─ Tôi chỉ đọc
       (chưa đảm bảo không ai khác ghi)

Unmodifiable view
    └─ Tôi không sửa được qua reference này
       (backing source vẫn có thể thay đổi)

Unmodifiable structural snapshot
    └─ Tôi không sửa được container này
       và sửa nguồn không đổi membership/order
       (element object vẫn có thể mutable)

Deep immutable domain value
    └─ Container + các giá trị thành phần
       không có đường mutation hợp lệ
       ảnh hưởng ý nghĩa của object
```

Với Java 17, hãy chọn công cụ theo hợp đồng:

- `Collections.unmodifiableList(source)` khi **cố ý cung cấp một live read-only view**.
- `List.copyOf(source)` khi cần **snapshot cấu trúc không cho sửa** và không cho null.
- `List.of(...)` khi xây trực tiếp một cấu trúc không cho sửa.
- `Stream.toList()` khi cần kết quả pipeline unmodifiable và chấp nhận null theo ngữ nghĩa API.
- `new ArrayList<>(source)` khi cần **snapshot mutable** độc lập với cấu trúc nguồn.
- `Collections.unmodifiableList(new ArrayList<>(source))` khi cần snapshot không cho sửa nhưng **vẫn cho phép null**.
- Defensive copy **ở từng tầng và tại hai đầu boundary** khi object chứa collection/array mutable.
- Immutable record/value object cho những phần tử mà ta muốn suy luận như giá trị thật.

Bất biến là nền tảng quan trọng cho **pure functions**, hợp thành, memoization, kiểm thử theo luật và chia sẻ đọc giữa thread. Nhưng nó không tự giải quyết việc dữ liệu mới hay cũ, transaction, authorization, resource lifecycle hoặc hiệu năng. Những điều đó cần mô hình và hợp đồng riêng.

**Câu hỏi cuối trước khi gọi một dữ liệu là “immutable”:** “Từ bất kỳ tham chiếu hợp lệ nào còn tồn tại — kể cả tham chiếu đến phần tử lồng bên trong — có cách nào làm **giá trị mà caller quan sát** thay đổi sau khi tạo không?” Nếu có, ta mới chỉ bảo vệ một phần của đồ thị; cần ghi đúng phạm vi hoặc tiếp tục thiết kế để đạt mức bất biến mong muốn.
