# Tập hợp bất biến, tập hợp không cho sửa và nguồn dữ liệu còn thay đổi

Trong **Functional Programming**, dữ liệu bất biến giúp suy luận về phép tính bằng cách chỉ dựa vào đầu vào và đầu ra. Nếu một danh sách không thay đổi sau khi được truyền vào hàm, ta có thể phân tích kết quả mà không cần theo dõi những lần cập nhật âm thầm ở nơi khác. Nhưng trong **Java**, một tập hợp “không cho sửa” (*unmodifiable*) **chưa chắc đã giữ nguyên nội dung quan sát được**: nó có thể chỉ là *lớp nhìn* (*view*) lên một nguồn dữ liệu vẫn đang được thay đổi.

Hãy tưởng tượng API trả danh sách đơn hàng và người gọi không thể thực hiện `add` hoặc `remove`. Nghe có vẻ như danh sách đã bất biến. Tuy nhiên, nếu API trả `Collections.unmodifiableList(backingList)`, một tác vụ khác sửa `backingList` vẫn có thể khiến người gọi nhìn thấy danh sách thay đổi. Ngay cả `List.copyOf` tạo một danh sách không cho sửa độc lập về **cấu trúc**, các **phần tử tham chiếu** bên trong vẫn có thể bị sửa.

Bài này thuộc chương **Mô hình dữ liệu Java** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ phân biệt chính xác **tập hợp có thể sửa**, **view không cho sửa**, **bản chụp cấu trúc** (*snapshot*), **bất biến nông** và **bất biến sâu**; sau đó thiết kế API, phép biến đổi và kiểm thử để tránh rò rỉ trạng thái. Đây là nền tảng thiết thực khi áp dụng pure function, dữ liệu bất biến, hàm bậc cao và quản lý tác dụng phụ trong Java.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **không thể sửa qua một tham chiếu** khác với **nội dung không thể thay đổi**.
2. So sánh `Collections.unmodifiableList`, `List.of`, `List.copyOf` và `Arrays.asList` qua hành vi đối với nguồn dữ liệu, phần tử, `null` và phiên bản Java.
3. Nhận diện lỗi **aliasing** (nhiều tham chiếu cùng trỏ tới đối tượng mutable) và áp dụng **defensive copy** đúng ranh giới.
4. Phân biệt **bất biến cấu trúc** với **bất biến của phần tử**; thiết kế bản chụp dữ liệu đủ sâu theo hợp đồng.
5. Sử dụng `Stream`, `map`, `filter` và phép sao chép để trả danh sách kết quả mới, tránh cập nhật đầu vào.
6. Hiểu giới hạn về **concurrency**, việc công bố snapshot, chi phí cấp phát và tình huống cần một live view.
7. Viết kiểm thử có thể phát hiện cả sửa trực tiếp lẫn sửa nguồn qua một tham chiếu khác.

## 1. Ba câu hỏi phải tách riêng khi nói “bất biến”

Một danh sách có thể trả lời khác nhau cho ba câu hỏi:

1. **Có thể sửa cấu trúc thông qua tham chiếu đang cầm không?** Ví dụ `list.add(...)`, `list.remove(...)`, `list.set(...)`.
2. **Nếu nguồn ban đầu bị sửa qua tham chiếu khác, danh sách này có thay đổi không?** Đây là câu hỏi về **snapshot** hay **view sống**.
3. **Nếu một phần tử trong danh sách là đối tượng mutable, trạng thái phần tử có thể thay đổi không?** Đây là câu hỏi về **bất biến sâu/nông**.

Ba trục này không đồng nghĩa. Ta có thể có một tham chiếu không được phép thêm/xóa nhưng vẫn nhìn thấy nguồn thay đổi; hoặc một snapshot ổn định về số phần tử và thứ tự nhưng mỗi phần tử lại có trường `status` bị sửa.

### 1.1. Bảng so sánh nhanh

| Cách tạo danh sách | Có sửa cấu trúc qua kết quả? | Nguồn ban đầu sửa về sau có hiện ra? | Phần tử mutable có thể đổi? |
|---|---|---|---|
| `new ArrayList<>(source)` | Có | Không, đối với thay đổi cấu trúc của `source` | Có, nếu dùng chung đối tượng |
| `Collections.unmodifiableList(source)` | Không | **Có**: đây là view lên `source` | Có |
| `Collections.unmodifiableList(new ArrayList<>(source))` | Không | Không qua tham chiếu `source`; vẫn phụ thuộc việc ai giữ bản sao backing | Có |
| `List.of(a, b, c)` | Không | Không có danh sách nguồn để đồng bộ cấu trúc | Có, nếu `a/b/c` mutable |
| `List.copyOf(source)` | Không | Không phản ánh các thay đổi cấu trúc về sau của `source` | Có, nếu phần tử mutable |
| `Arrays.asList(array)` | Không thêm/xóa; **có thể `set`** | **Có**: được backed bởi mảng | Có |

Đây là bảng về **hành vi có thể quan sát** chứ không phải cam kết về implementation class, độ sâu sao chép hoặc chi tiết bộ nhớ.

### 1.2. Thuật ngữ cần dùng chính xác

- **Mutable collection:** cho phép thay đổi nội dung hoặc cấu trúc theo API của nó.
- **Unmodifiable collection:** chặn các thao tác thay đổi qua giao diện được trả về; **không tự khẳng định backing source bất biến**.
- **Unmodifiable view:** đối tượng đọc qua một backing collection có thể thay đổi; thay đổi backing có thể được quan sát qua view.
- **Snapshot:** ảnh chụp giá trị/cấu trúc tại một thời điểm, không tự theo nguồn sau đó.
- **Shallow copy:** sao chép container và các tham chiếu phần tử, **không** sao chép sâu đối tượng phần tử.
- **Deep immutability:** nội dung có thể truy cập từ dữ liệu kết quả cũng không thay đổi sau khi tạo, theo một hợp đồng rõ ràng.

Trong nhiều ứng dụng, chỉ cần **snapshot cấu trúc** đã đủ; trong ứng dụng khác, ví dụ giao thông điệp sang luồng khác hoặc lưu lịch sử, cần cả phần tử bất biến.

## 2. Aliasing: vì sao nhìn một biến chưa đủ?

Trong Java, biến kiểu tham chiếu lưu **tham chiếu đến đối tượng**, không phải toàn bộ nội dung của đối tượng. Hai biến có thể cùng tham chiếu tới một danh sách:

```java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>();
original.add("A");

List<String> alias = original;
alias.add("B");

System.out.println(original); // [A, B]
System.out.println(alias);    // [A, B]
```

Phép gán `alias = original` **không tạo bản sao**. Cả hai biến trỏ tới cùng một `ArrayList`. Nếu một hàm giữ tham chiếu này và sửa danh sách, hàm đó tạo tác dụng phụ mà người gọi có thể quan sát.

### 2.1. Một hàm trông như biến đổi nhưng lại làm thay đổi đầu vào

```java
static List<String> appendUnsafe(List<String> source, String value) {
    source.add(value);
    return source;
}

List<String> input = new ArrayList<>();
input.add("first");

List<String> output = appendUnsafe(input, "second");

// input == output (cùng tham chiếu)
// input và output đều chứa ["first", "second"].
```

Trong phong cách hàm thuần khiết, ta thường muốn biến đổi dữ liệu theo cách **đầu vào không đổi**, rồi trả kết quả mới:

```java
static List<String> appendedCopy(
        List<String> source,
        String value
) {
    List<String> result = new ArrayList<>(source);
    result.add(value);
    return result;
}

List<String> input = new ArrayList<>();
input.add("first");

List<String> output = appendedCopy(input, "second");

// input vẫn là ["first"].
// output là ["first", "second"].
```

`appendedCopy` tạo một danh sách mới, nhưng **danh sách kết quả vẫn có thể sửa**. Nếu muốn bảo đảm người gọi không thể thêm/xóa qua kết quả, cần chọn thêm chính sách `unmodifiable` và, nếu cần, cách tạo snapshot.

> *Sao chép* và *cấm sửa* là hai quyết định khác nhau. API có thể sao chép mà vẫn cho sửa bản sao; hoặc cấm sửa một view mà nguồn vẫn đang thay đổi.

## 3. `Collections.unmodifiableList`: lớp nhìn không cho sửa

`Collections.unmodifiableList(list)` có từ các phiên bản Java cũ, kể cả Java 8. Phương thức này tạo một **view không cho sửa** đối với danh sách được đưa vào. Những thao tác thay đổi qua view như `add` hoặc `set` sẽ không được phép, nhưng backing list vẫn có thể được sửa bằng tham chiếu khác.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>();
backing.add("A");

List<String> readonlyView =
        Collections.unmodifiableList(backing);

System.out.println(readonlyView); // [A]

backing.add("B");

System.out.println(readonlyView); // [A, B]

// readonlyView.add("C"); // UnsupportedOperationException
```

Người gọi không thể thay đổi view **qua chính view ấy**, nhưng lại nhìn thấy `B` được thêm từ `backing`. Điều này là **hành vi dự kiến** của một *unmodifiable view*, không phải lỗi của thư viện.

### 3.1. Hình dung bằng sơ đồ tham chiếu

```text
  backing -----------------+
                           |
                           v
                    Mutable ArrayList
                       ["A", "B"]
                           ^
                           |
  readonlyView ---------- View
                 (chặn add/remove/set)

backing.add("C") -> readonlyView đọc ra ["A", "B", "C"].
```

View và nguồn chia sẻ một backing list. Việc chặn đường sửa qua view **không chặn** đường sửa qua biến `backing`.

### 3.2. Trường hợp cần một kết quả độc lập với nguồn

Để tách cấu trúc khỏi nguồn trong Java 8, hãy **sao chép trước, bọc sau**:

```java
List<String> input = new ArrayList<>();
input.add("A");

List<String> snapshot = Collections.unmodifiableList(
        new ArrayList<>(input)
);

input.add("B");

System.out.println(input);    // [A, B]
System.out.println(snapshot); // [A]
```

Ở đây bản `ArrayList` trung gian là một **backing list mới**. Khi chỉ có lớp bọc `snapshot` được công bố và không ai giữ tham chiếu có thể sửa backing list đó, cấu trúc quan sát được qua `snapshot` sẽ ổn định.

Tuy nhiên, đây vẫn chỉ là **sao chép nông**: nếu mỗi phần tử là đối tượng có thể sửa và được chia sẻ với `input`, trạng thái bên trong phần tử vẫn có thể đổi.

### 3.3. Khi nào unmodifiable view là lựa chọn có chủ đích?

Không phải live view luôn sai. Ví dụ một thành phần sở hữu danh sách nội bộ và muốn cung cấp **cửa sổ chỉ đọc phản ánh trạng thái hiện tại**, view có thể phục vụ nhu cầu đó. Nhưng hợp đồng phải tuyên bố rõ:

- Kết quả **có thể thay đổi khi nguồn đổi**.
- Ai có quyền cập nhật nguồn?
- Người đọc có được giữ view sau khi trả về không?
- Có cơ chế đồng bộ nào khi nhiều luồng đọc/ghi?

Nếu yêu cầu của người gọi là **ảnh chụp ổn định tại thời điểm gọi**, đừng trả một live view rồi gọi nó là snapshot.

## 4. `List.of` và `List.copyOf`: danh sách không cho sửa độc lập về cấu trúc

Từ **Java 9**, `List.of(...)` cung cấp cách tạo danh sách không cho sửa từ các phần tử:

```java
import java.util.List;

List<String> names = List.of("Lan", "An");

System.out.println(names); // [Lan, An]

// names.add("Bình"); // UnsupportedOperationException
// names.set(0, "Mai"); // UnsupportedOperationException
```

`List.of` không có một backing `ArrayList` của người dùng để đồng bộ theo thời gian. Nó thích hợp khi các phần tử được biết sẵn lúc tạo danh sách.

Từ **Java 10**, `List.copyOf(collection)` tạo danh sách không cho sửa chứa các phần tử của collection đầu vào:

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>();
source.add("A");

List<String> snapshot = List.copyOf(source);
source.add("B");

System.out.println(source);   // [A, B]
System.out.println(snapshot); // [A]

// snapshot.set(0, "X"); // UnsupportedOperationException
```

Đây là điểm khác cốt lõi với `Collections.unmodifiableList(source)`: **thay đổi cấu trúc của source về sau không được phản ánh trong kết quả của `List.copyOf`**.

### 4.1. `copyOf` không có nghĩa chắc chắn cấp phát một đối tượng mới

Nếu đầu vào đã là một danh sách không cho sửa thuộc loại thích hợp, thư viện Java **có thể tái sử dụng** đối tượng đó. Không nên viết mã dựa vào:

```java
// Không phải hợp đồng được bảo đảm:
// List.copyOf(existing) != existing
```

Điều cần dựa vào là **hợp đồng giá trị và khả năng sửa**, không phải danh tính đối tượng. So sánh nội dung bằng `equals` khi phù hợp, không dùng `==` để suy luận rằng hai danh sách đã tách biệt hay chưa.

### 4.2. `List.of` và `List.copyOf` không chấp nhận phần tử `null`

```java
List<String> good = List.of("A", "B");

// Ném NullPointerException:
// List<String> bad = List.of("A", null);

List<String> source = new ArrayList<>();
source.add("A");
source.add(null);

// Ném NullPointerException:
// List<String> badCopy = List.copyOf(source);
```

Nếu `null` mang ý nghĩa “chưa có dữ liệu”, nên quyết định một mô hình rõ ràng: lọc giá trị thiếu, dùng `Optional` tại ranh giới phù hợp, hoặc dùng kiểu kết quả có nhãn. **Không nên âm thầm bỏ giá trị `null`** nếu nghiệp vụ cần biết dữ liệu đã thiếu ở đâu.

### 4.3. List và các kiểu Set/Map tương ứng

Java còn có các factory cùng họ:

- `Set.of(...)` và `Map.of(...)` (từ Java 9).
- `Set.copyOf(collection)` và `Map.copyOf(map)` (từ Java 10).

Chúng tạo các kết quả **không cho sửa**. Các factory `of`/`copyOf` này không chấp nhận `null` theo quy tắc của từng API. `Set.of` không chấp nhận phần tử trùng lặp; `Set.copyOf` lấy từ collection có phần tử trùng thì chỉ giữ một phần tử tương ứng theo ngữ nghĩa Set, và không bảo đảm chọn một trong những đối tượng `equals` nhau theo thứ tự cố định.

`Map.copyOf` chụp lại **các ánh xạ key/value** trong cấu trúc kết quả, không làm sâu các đối tượng key/value. Nếu key là một đối tượng mutable mà `equals`/`hashCode` có thể thay đổi, điều đó vẫn gây vấn đề tra cứu ngay cả khi Map không cho thêm/xóa entry.

## 5. `Arrays.asList`: cố định kích thước nhưng không bất biến

`Arrays.asList(array)` là một nguồn nhầm lẫn phổ biến. Danh sách trả về có **kích thước cố định**, được **backed bởi mảng** đã truyền vào. Nó không cho `add` hoặc `remove` làm đổi kích thước, nhưng cho phép `set` thay phần tử ở vị trí có sẵn.

```java
import java.util.Arrays;
import java.util.List;

String[] array = { "A", "B" };
List<String> fixedSize = Arrays.asList(array);

fixedSize.set(0, "X");
System.out.println(Arrays.toString(array)); // [X, B]

array[1] = "Y";
System.out.println(fixedSize); // [X, Y]

// fixedSize.add("Z"); // UnsupportedOperationException
```

Kết luận: **không thêm/xóa được** khác với **không sửa được**. `Arrays.asList` vừa cho `set` vừa phản ánh sửa đổi từ mảng nguồn.

### 5.1. Bọc một `Arrays.asList` vẫn không làm mảng nguồn ngừng thay đổi

```java
String[] array = { "A", "B" };

List<String> view = java.util.Collections.unmodifiableList(
        Arrays.asList(array)
);

array[0] = "CHANGED";

System.out.println(view); // [CHANGED, B]
```

View chặn `set` qua `view`, nhưng mảng bên dưới vẫn bị sửa trực tiếp. Nếu cần snapshot cấu trúc ở Java 10+, dùng:

```java
List<String> snapshot = List.copyOf(Arrays.asList(array));
```

Với Java 8, có thể tạo `new ArrayList<>(Arrays.asList(array))` rồi bọc bằng `Collections.unmodifiableList`.

### 5.2. So sánh dấu hiệu nhận biết

| API | Thêm/xóa? | Thay vị trí bằng `set`? | Có thể thấy sửa đổi nguồn? |
|---|---|---|---|
| `new ArrayList<>(source)` | Có | Có | Không với cấu trúc `source` |
| `Arrays.asList(array)` | Không | Có | Có, qua mảng |
| `Collections.unmodifiableList(source)` | Không | Không | Có, qua source |
| `List.of(...)` | Không | Không | Không có backing list do caller sửa |
| `List.copyOf(source)` | Không | Không | Không với cấu trúc `source` |

Đối với mọi dòng, **đối tượng phần tử mutable** vẫn là một trục thay đổi độc lập cần xem xét.

## 6. Sao chép nông: phần tử có thể đổi dù danh sách không cho sửa

Giả sử phần tử là một đối tượng có thể thay đổi:

```java
final class MutableProduct {
    private final String sku;
    private int stock;

    MutableProduct(String sku, int stock) {
        this.sku = sku;
        this.stock = stock;
    }

    String getSku() {
        return sku;
    }

    int getStock() {
        return stock;
    }

    void setStock(int nextStock) {
        this.stock = nextStock;
    }
}
```

Tạo bản copy cấu trúc:

```java
MutableProduct product = new MutableProduct("SKU-1", 5);
List<MutableProduct> source = new ArrayList<>();
source.add(product);

List<MutableProduct> snapshot = List.copyOf(source);

source.clear();
System.out.println(snapshot.size()); // 1

product.setStock(0);
System.out.println(snapshot.get(0).getStock()); // 0
```

`List.copyOf` đã tạo một kết quả **không phụ thuộc vào việc `source.clear()`**. Nhưng nó giữ tham chiếu tới chính `product`, nên khi `product.setStock(0)` chạy, người đọc `snapshot.get(0)` quan sát trạng thái mới.

Đó là **bất biến nông**: container ổn định, các đối tượng bên trong có thể không ổn định.

### 6.1. Thiết kế giá trị phần tử bất biến

Trong Java 8, ta có thể dùng một class với trường `final` và không cung cấp setter:

```java
final class ProductSnapshot {
    private final String sku;
    private final int stock;

    ProductSnapshot(String sku, int stock) {
        this.sku = java.util.Objects.requireNonNull(sku, "sku");
        if (stock < 0) {
            throw new IllegalArgumentException("stock phải không âm");
        }
        this.stock = stock;
    }

    String getSku() {
        return sku;
    }

    int getStock() {
        return stock;
    }
}
```

`String` là kiểu bất biến và `int` là kiểu nguyên thủy, nên nội dung quan sát qua `ProductSnapshot` trên không thể bị đổi sau khi tạo bằng các API đã cung cấp.

### 6.2. Chụp cả phần tử, không chỉ container

```java
import java.util.stream.Collectors;

static List<ProductSnapshot> snapshotProducts(
        List<MutableProduct> products
) {
    List<ProductSnapshot> copies = products.stream()
            .map(product -> new ProductSnapshot(
                    product.getSku(),
                    product.getStock()
            ))
            .collect(Collectors.toList());

    return List.copyOf(copies); // Java 10 trở lên.
}
```

Hàm này tạo **đối tượng phần tử mới** và danh sách không cho sửa. Nếu nguồn thay đổi **sau khi lời gọi hoàn tất**, dữ liệu của những `ProductSnapshot` đã tạo không bị thay đổi theo nguồn.

**Giới hạn:** ví dụ không bảo đảm ảnh chụp đồng thời nhất quán nếu **nguồn bị các luồng khác sửa trong chính quá trình đọc/copy**. Muốn snapshot nhất quán ở thời điểm logic, cần cơ chế đồng bộ hoặc một nguồn dữ liệu cung cấp giao thức snapshot riêng (xem phần 11).

### 6.3. `record` không tự đem lại bất biến sâu

Từ Java 16, `record` là cách viết ngắn gọn cho nhiều đối tượng dữ liệu:

```java
record ProductSnapshotV2(String sku, int stock) {
    ProductSnapshotV2 {
        java.util.Objects.requireNonNull(sku);
        if (stock < 0) throw new IllegalArgumentException();
    }
}
```

Nhưng nếu một record chứa `List<MutableProduct>`, record chỉ bảo vệ **tham chiếu trường khỏi bị gán lại theo API thông thường**; nó không tự sao chép danh sách và đối tượng phần tử. Một record muốn chụp danh sách có thể dùng **compact constructor** với defensive copy, nhưng vẫn phải xét độ sâu của các phần tử.

## 7. Defensive copy ở biên constructor và getter

Một class muốn bảo toàn bất biến cần kiểm soát **hai đường rò rỉ tham chiếu**:

1. **Đầu vào:** constructor giữ một danh sách mutable do người gọi vẫn sở hữu.
2. **Đầu ra:** getter trả thẳng tham chiếu tới danh sách mutable nội bộ.

### 7.1. Constructor giữ tham chiếu đầu vào là nguy hiểm

```java
final class BadOrder {
    private final List<String> items;

    BadOrder(List<String> items) {
        this.items = items; // Chỉ giữ lại tham chiếu.
    }

    List<String> getItems() {
        return java.util.Collections.unmodifiableList(items);
    }
}

List<String> input = new ArrayList<>();
input.add("A");

BadOrder order = new BadOrder(input);
input.add("B");

System.out.println(order.getItems()); // [A, B]
```

`items` được khai báo `final` chỉ có nghĩa **tham chiếu trường không bị gán lại** sau khi khởi tạo bình thường. Nó không ngăn người gọi sửa danh sách mà trường đang trỏ tới.

### 7.2. Constructor sao chép và getter chỉ công bố snapshot

```java
import java.util.List;
import java.util.Objects;

final class OrderSnapshot {
    private final List<String> items;

    OrderSnapshot(List<String> items) {
        Objects.requireNonNull(items, "items");
        this.items = List.copyOf(items); // Java 10+.
    }

    List<String> getItems() {
        return items;
    }
}

List<String> input = new ArrayList<>();
input.add("A");

OrderSnapshot order = new OrderSnapshot(input);
input.add("B");

System.out.println(order.getItems()); // [A]
```

Đây là cách thiết kế tốt khi phần tử là **`String` bất biến**, không chứa `null`, và đầu vào được cung cấp trong điều kiện không có sửa đồng thời khi constructor đang đọc. Constructor **sao chép/bảo vệ dữ liệu ở ranh giới**, getter trả chính danh sách không cho sửa đã lưu.

Getter không cần tạo thêm một bản sao mới mỗi lần gọi **nếu trạng thái đã lưu thật sự ổn định**. Điều này giảm cấp phát và giúp API giữ một nguồn sự thật duy nhất.

### 7.3. Nếu class cần cập nhật riêng nội bộ thì sao?

Một class có trạng thái nội bộ mutable vẫn có thể trả **ảnh chụp mới mỗi lần đọc**:

```java
final class MutableCatalog {
    private final List<String> internal = new ArrayList<>();

    synchronized void add(String sku) {
        internal.add(sku);
    }

    synchronized List<String> snapshot() {
        return List.copyOf(internal); // Java 10+.
    }
}
```

`synchronized` giúp không có lời gọi `add` và `snapshot` **qua cùng instance** xen vào nhau khi đang chụp. Kết quả là snapshot cấu trúc độc lập với những lần thêm sau đó. Điều này không biến chính `MutableCatalog` thành đối tượng bất biến; nó chỉ bảo vệ API **đọc snapshot** theo cơ chế đã cài đặt.

Nếu phần tử mutable được chia sẻ, vẫn cần sao chép hoặc bất biến hóa phần tử tại ranh giới.

## 8. Getter, `subList`, `keySet` và những view dễ bỏ sót

Không chỉ `Collections.unmodifiableList` mới tạo view. Nhiều API Java trả **khung nhìn lên cấu trúc khác**.

### 8.1. `subList` thường là một view

```java
List<String> source = new ArrayList<>();
source.add("A");
source.add("B");
source.add("C");

List<String> firstTwo = source.subList(0, 2);
firstTwo.set(0, "X");

System.out.println(source); // [X, B, C]
```

`subList` có quan hệ với backing list: sửa thông qua view có thể sửa backing và ngược lại. Nếu danh sách backing bị **thay đổi cấu trúc ngoài phạm vi view** sau khi tạo, ngữ nghĩa hành vi của view có thể không còn được xác định như một snapshot bình thường. Đừng dùng `subList` làm bản sao độc lập.

Khi cần danh sách riêng:

```java
List<String> independent = List.copyOf(source.subList(0, 2));
```

### 8.2. `Map.keySet` và `Map.values` là các view

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Set;

Map<String, Integer> scores = new HashMap<>();
scores.put("A", 10);

Set<String> keysView = scores.keySet();

scores.put("B", 20);
System.out.println(keysView); // Chứa "A" và "B".
```

`keysView` không phải snapshot danh sách khóa. Nếu cần snapshot khóa ổn định về cấu trúc:

```java
Set<String> keysSnapshot = Set.copyOf(scores.keySet());
```

Tương tự, `entrySet`, `values` hoặc những view của map khác có thể phản ánh backing map. **Loại tên `Set` hay `Collection` không tự nói rằng dữ liệu đã được chụp**.

### 8.3. Wrapper không cho sửa vẫn có thể bao một view sống

```java
Set<String> readonlyKeys =
        java.util.Collections.unmodifiableSet(scores.keySet());

scores.put("C", 30);

// readonlyKeys vẫn có thể nhìn thấy khóa "C".
```

Việc chặn thao tác thêm/xóa qua `readonlyKeys` không tách nó khỏi `scores`.

## 9. Stream: biến đổi dữ liệu mà không sửa nguồn

Trong Java, `Stream` giúp mô tả **hành trình dữ liệu** bằng các hàm bậc cao. Để tuân thủ cách thiết kế hàm, callback truyền vào `map`, `filter` và các bước trung gian nên **không sửa nguồn hoặc trạng thái ngoài** khi không có lý do đặc biệt.

```java
import java.util.List;
import java.util.Locale;
import java.util.stream.Collectors;

static List<String> normalizedNames(List<String> rawNames) {
    return rawNames.stream()
            .map(String::trim)
            .filter(name -> !name.isEmpty())
            .map(name -> name.toLowerCase(Locale.ROOT))
            .collect(Collectors.toList());
}
```

Trong ví dụ này, mỗi `String` là giá trị bất biến, và các phép biến đổi không sửa `rawNames`. Nhưng phải phân biệt: **`Collectors.toList()` không cam kết danh sách trả về là unmodifiable**. Đặc tả không bảo đảm implementation type, mutability, serializability hay thread safety của kết quả.

Nếu hợp đồng API yêu cầu **danh sách không cho sửa**:

```java
static List<String> normalizedSnapshot(List<String> rawNames) {
    List<String> values = rawNames.stream()
            .map(String::trim)
            .filter(name -> !name.isEmpty())
            .map(name -> name.toLowerCase(Locale.ROOT))
            .collect(Collectors.toList());

    return List.copyOf(values); // Java 10+.
}
```

### 9.1. Những lựa chọn theo phiên bản Java

| Cách kết thúc Stream | Phiên bản | Hợp đồng cần nhớ |
|---|---|---|
| `collect(Collectors.toList())` | Java 8+ | Không có cam kết unmodifiable |
| `collect(Collectors.toUnmodifiableList())` | Java 10+ | Không cho sửa, không chấp nhận `null` |
| `stream().toList()` | Java 16+ | Không cho sửa, không mặc định giống `Collectors.toList()` |
| `collect(Collectors.collectingAndThen(toList(), Collections::unmodifiableList))` | Java 8+ | Bọc danh sách do collector vừa tạo; nếu không rò backing thì cấu trúc ổn định |
| `List.copyOf(collected)` | Java 10+ | Không cho sửa; tách cấu trúc khỏi `collected` sau thời điểm sao chép |

Với `Stream.toList()` từ Java 16, kết quả không cho sửa; khác với `Collectors.toUnmodifiableList()`, nó có thể chứa `null` theo dữ liệu của stream. Không nên suy luận hai phương thức giống nhau chỉ vì có từ “toList” hoặc “unmodifiable”.

### 9.2. Chạy pipeline sau khi nguồn đã thay đổi

Stream trung gian thường **lazy**:

```java
List<String> source = new ArrayList<>();
source.add("A");

java.util.stream.Stream<String> pipeline = source.stream()
        .map(String::trim);

source.add("B");

// Chỉ bây giờ pipeline mới có thao tác kết thúc.
List<String> result = pipeline.collect(Collectors.toList());
```

Trong trường hợp mã tuần tự minh họa này, thao tác kết thúc có thể quan sát dữ liệu cập nhật trước khi chạy. Ngược lại, nếu sửa nguồn **trong lúc đang duyệt hoặc xử lý song song** mà không dùng giao thức phù hợp, hành vi có thể không xác định hoặc vi phạm hợp đồng Stream.

Không nên dùng một `Stream` như thể nó là “ảnh chụp bất biến” ngay khi gọi `source.stream()`. Nếu cần snapshot tại một thời điểm, hãy **chụp nguồn trước**:

```java
List<String> stableInput = List.copyOf(source);
List<String> result = stableInput.stream()
        .map(String::trim)
        .collect(Collectors.toList());
```

Trong ví dụ `String`, snapshot cấu trúc và phần tử ổn định là đủ để tránh thay đổi từ nguồn về sau. Với phần tử mutable, hãy xem lại phần 6.

### 9.3. Callback có tác dụng phụ phá khả năng suy luận

```java
List<String> audit = new ArrayList<>();

List<String> output = source.stream()
        .map(value -> {
            audit.add(value); // Ghi vào trạng thái bên ngoài.
            return value.trim();
        })
        .collect(Collectors.toList());
```

Đoạn này có thể chạy tuần tự, nhưng không còn là pipeline chỉ biến đổi giá trị. Với Stream song song, danh sách `audit` thường không an toàn để sửa từ nhiều luồng. Hãy tách **phần biến đổi thuần khiết** khỏi **phần ghi nhận I/O** hoặc thiết kế collector phù hợp khi cần tổng hợp thêm kết quả.

## 10. Thiết kế các phép chuyển trạng thái bất biến

Giả sử một trạng thái ứng dụng chứa danh sách mã hàng:

```java
final class InventoryState {
    private final List<String> skus;

    InventoryState(List<String> skus) {
        this.skus = List.copyOf(skus);
    }

    List<String> getSkus() {
        return skus;
    }
}
```

Một hàm chuyển trạng thái có thể **nhận state cũ và trả state mới**, không chỉnh sửa đối tượng cũ:

```java
static InventoryState addSku(
        InventoryState current,
        String sku
) {
    List<String> next = new ArrayList<>(current.getSkus());
    next.add(sku);
    return new InventoryState(next);
}

InventoryState first = new InventoryState(List.of("A"));
InventoryState second = addSku(first, "B");

System.out.println(first.getSkus());  // [A]
System.out.println(second.getSkus()); // [A, B]
```

Đây là mô hình gần với State trong lập trình hàm ở mức phép chuyển `S → S`: trạng thái mới được biểu diễn như **giá trị**, còn trạng thái trước vẫn dùng được để kiểm thử, so sánh hoặc lưu lịch sử.

### 10.1. Thực hiện nhiều bước mà không sửa state cũ

```java
InventoryState initial =
        new InventoryState(List.of("A"));

InventoryState afterOne = addSku(initial, "B");
InventoryState afterTwo = addSku(afterOne, "C");

// initial  : [A]
// afterOne : [A, B]
// afterTwo : [A, B, C]
```

Phép chuyển chỉ là hàm thuần khiết nếu:

- Đầu vào `InventoryState` đã ổn định;
- `sku` là giá trị bất biến hợp lệ;
- Hàm không đọc/ghi trạng thái bên ngoài;
- Các constructor và helper không chứa tác dụng phụ ẩn.

### 10.2. Đánh đổi của sao chép mỗi lần cập nhật

Với `ArrayList`, `new ArrayList<>(old)` sao chép danh sách hiện tại. Nếu danh sách đang dài `n`, mỗi lần tạo phiên bản mới có chi phí gần `O(n)`. Nếu lặp tăng từng phần tử từ 0 đến `n` mà liên tục sao chép, tổng chi phí có thể tiến tới `O(n²)`.

Giải pháp tùy yêu cầu:

- Gom nhiều thay đổi vào một **bộ dựng mutable cục bộ**, rồi công bố một snapshot không cho sửa.
- Dùng một cấu trúc dữ liệu **persistent** có structural sharing nếu cần nhiều phiên bản lâu dài.
- Giữ một mutable collection có chủ sở hữu duy nhất trong phạm vi điều phối, chỉ chụp ở ranh giới cần công bố.
- Đo hiệu năng và bộ nhớ trước khi tối ưu; đừng hy sinh hợp đồng vì giả định chi phí chưa được đo.

**Functional Programming không cấm hoàn toàn mutation nội bộ**. Điều quan trọng là tính bất biến **có thể quan sát từ bên ngoài** và ranh giới tác dụng phụ phải rõ ràng.

## 11. Concurrency: snapshot không thay thế đồng bộ

Tình huống nhiều luồng làm nổi bật ranh giới giữa “không cho sửa” và “an toàn để chia sẻ”.

### 11.1. Unmodifiable view không tự an toàn khi backing bị sửa

```java
List<String> backing = new ArrayList<>();
List<String> view = java.util.Collections.unmodifiableList(backing);

// Luồng A đọc view; luồng B thêm/xóa qua backing.
```

`view` chặn phương thức sửa qua chính nó, nhưng **không thêm đồng bộ** cho `backing`. Nếu luồng B sửa `ArrayList` khi luồng A đang duyệt, việc đọc không nhất thiết nhận ảnh chụp nhất quán.

`ConcurrentModificationException` nếu xuất hiện chỉ là một cơ chế phát hiện **best-effort** của một số iterator, **không phải bảo đảm phát hiện mọi race**, càng không phải giải pháp đồng bộ.

### 11.2. Chụp một nguồn đang bị sửa cũng cần giao thức

```java
List<String> copied = List.copyOf(backing);
```

Lời gọi này không làm cho những cập nhật **đang xảy ra đồng thời trên `backing`** trở nên an toàn. Để bảo đảm snapshot là một trạng thái hợp lệ của nguồn, hãy sử dụng khóa chung, cấu trúc dữ liệu có bảo đảm đọc nhất quán hoặc một snapshot API được nguồn hỗ trợ.

Ví dụ `MutableCatalog` ở phần 7 dùng `synchronized` cho cả cập nhật và chụp, nhờ đó tránh xen kẽ giữa hai thao tác qua cùng đối tượng.

### 11.3. Công bố snapshot bất biến bằng tham chiếu nguyên tử

Nếu tập hợp chỉ chứa giá trị bất biến như `String`, có thể lưu snapshot trong một `AtomicReference`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

final class SnapshotRegistry {
    private final AtomicReference<List<String>> current =
            new AtomicReference<>(List.of());

    List<String> read() {
        return current.get();
    }

    void add(String value) {
        current.updateAndGet(previous -> {
            List<String> next = new ArrayList<>(previous);
            next.add(value);
            return List.copyOf(next);
        });
    }
}
```

Ở đây:

1. Mỗi trạng thái được công bố là danh sách **không cho sửa**.
2. Người đọc nhận một tham chiếu snapshot ổn định; cập nhật kế tiếp tạo danh sách khác và thay tham chiếu một cách nguyên tử.
3. `AtomicReference.updateAndGet` có thể gọi lại hàm cập nhật khi có tranh chấp; **hàm cập nhật phải không có tác dụng phụ** như ghi log không idempotent, gửi email hay cấp ID ở bên ngoài.

Mô hình này mang chi phí sao chép theo kích thước danh sách. Nó phù hợp khi đọc nhiều, cập nhật ít và danh sách không quá lớn. Nếu phần tử mutable hoặc cập nhật có ràng buộc nghiệp vụ phức tạp, vẫn cần thiết kế thêm.

### 11.4. Đừng coi “an toàn để đọc” là “toàn bộ hệ thống không cần đồng bộ”

Một snapshot có nội dung bất biến và được **công bố an toàn** có thể được chia sẻ giữa các luồng để đọc không khóa theo chính sách phù hợp. Nhưng các thao tác **phối hợp nhiều cập nhật**, nhất quán giữa nhiều đối tượng, ghi vào cơ sở dữ liệu hoặc hủy tác vụ vẫn đòi hỏi cơ chế riêng.

Khi một hàm quyết định dựa trên snapshot cũ rồi ghi thay đổi ở nguồn khác, nguy cơ **time-of-check/time-of-use (TOCTOU)** vẫn tồn tại. Snapshot giúp bạn biết **đã nhìn thấy dữ liệu gì**, không chứng minh trạng thái bên ngoài vẫn như vậy tại thời điểm ghi.

## 12. Làm việc với Java 8 và các phiên bản mới

Không phải dự án nào cũng dùng Java hiện đại. Các ví dụ phải bám đúng API khả dụng.

| API hoặc tính năng | Có từ | Ghi nhớ |
|---|---|---|
| `Collections.unmodifiableList` | Java phiên bản cũ, có trong Java 8 | Unmodifiable **view**, có thể theo nguồn |
| `new ArrayList<>(source)` | Có trong Java 8 | Sao chép nông, kết quả vẫn mutable |
| `Arrays.asList` | Có trong Java 8 | Fixed-size view backed bởi array |
| `List.of`, `Set.of`, `Map.of` | Java 9 | Factory không cho sửa |
| `List.copyOf`, `Set.copyOf`, `Map.copyOf` | Java 10 | Snapshot cấu trúc không cho sửa |
| `Collectors.toUnmodifiableList` | Java 10 | Collector không cho sửa và từ chối `null` |
| `Stream.toList` | Java 16 | Kết quả không cho sửa |
| `record` dạng chuẩn | Java 16 | Cú pháp mô hình dữ liệu gọn, **không deep immutable tự động** |

### 12.1. Tạo snapshot chỉ đọc trong Java 8

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

static <T> List<T> readonlySnapshot(List<? extends T> source) {
    return Collections.unmodifiableList(
            new ArrayList<T>(source)
    );
}
```

Hàm này tạo một backing `ArrayList` mới rồi trả view không cho sửa. Cấu trúc được tách khỏi `source` sau khi sao chép trong điều kiện nguồn ổn định khi đọc. Nhưng nó vẫn **sao chép nông** và, khác `List.copyOf`, có thể chứa phần tử `null`.

### 12.2. Khi nâng phiên bản Java

Không nên tự động thay mọi `Collections.unmodifiableList(source)` bằng `List.copyOf(source)` mà không xem xét:

- **Ngữ nghĩa live view hay snapshot:** nếu API đang cố ý cho người gọi theo dõi backing source, đổi sang snapshot làm thay đổi hành vi.
- **`null`:** `List.copyOf` ném khi có phần tử `null`; wrapper cũ có thể chấp nhận.
- **Phần tử mutable:** thay API không giải quyết bất biến sâu.
- **Danh tính đối tượng:** không nên dựa vào `==` cho giá trị List.
- **Tần suất tạo snapshot:** sao chép có thể làm tăng CPU và bộ nhớ với nguồn lớn/cập nhật liên tục.

Nâng cấp cú pháp phải đi cùng **kiểm thử hợp đồng**, không phải chỉ tìm-thay bằng máy.

## 13. Lựa chọn theo nhu cầu thực tế

| Nhu cầu | Lựa chọn thường phù hợp | Lưu ý |
|---|---|---|
| Danh sách hằng được viết ngay trong mã | `List.of(...)` | Java 9+, không cho `null` |
| Trả ảnh chụp từ danh sách mutable | `List.copyOf(source)` | Java 10+, phần tử vẫn có thể mutable |
| Chụp trong Java 8 | `Collections.unmodifiableList(new ArrayList<>(source))` | Bản sao nông; bảo vệ backing |
| Trả view chỉ đọc phản ánh nguồn cập nhật | `Collections.unmodifiableList(source)` | Phải công bố rõ là live view và chính sách đồng bộ |
| Danh sách có kích thước cố định chia sẻ mảng | `Arrays.asList(array)` | `set` sửa mảng, không phải immutable |
| Trả dữ liệu có phần tử mutable cần ổn định | Sao chép phần tử sang kiểu bất biến rồi `List.copyOf` | Cần độ sâu và ràng buộc dữ liệu rõ |
| Phần biến đổi Stream cần trả danh sách không cho sửa | `Collectors.toUnmodifiableList()` hoặc `Stream.toList()` | Khác biệt về Java version, `null` |
| Nhiều luồng đọc, ít cập nhật | Snapshot bất biến, công bố an toàn | Không thay thế giao dịch và đồng bộ nghiệp vụ |
| Cập nhật rất nhiều trên tập lớn | Bộ dựng cục bộ hoặc persistent collection | Cân nhắc cấp phát và structural sharing |

Đối với API công khai, **tên phương thức** cũng nên cho biết ý nghĩa. `getLiveView()`, `snapshot()` và `copyMutable()` là ba hợp đồng khác nhau. Nếu chỉ có tên `getItems()`, tài liệu phải giải thích người gọi nhận gì, có thể sửa gì và nguồn có thể đổi về sau hay không.

### 13.1. Một quy tắc chọn theo ba bước

1. **Nguồn có thể tiếp tục thay đổi không?** Nếu có và người đọc cần lịch sử ổn định, hãy sao chép ở ranh giới.
2. **Người gọi có được sửa kết quả không?** Nếu không, trả kết quả không cho sửa sau khi xác định rõ nguồn backing.
3. **Phần tử có thể thay đổi không?** Nếu có và yêu cầu snapshot thực sự ổn định, hãy chuyển phần tử thành kiểu bất biến hoặc sao chép đủ sâu.

Khi ba câu hỏi có đáp án tường minh, sự khác nhau giữa mutable collection, unmodifiable view và immutable snapshot trở nên dễ thiết kế hơn.

## 14. Kiểm thử những điều không được phép thay đổi

Với tập hợp được công bố là snapshot bất biến về cấu trúc, kiểm thử phải kiểm tra **cả hai chiều**:

1. Không thể sửa trực tiếp qua kết quả.
2. Sửa nguồn ban đầu **sau khi chụp** không làm thay đổi kết quả.

### 14.1. Kiểm tra không cho sửa trực tiếp

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>();
source.add("A");
List<String> snapshot = List.copyOf(source);

boolean rejected = false;
try {
    snapshot.add("X");
} catch (UnsupportedOperationException expected) {
    rejected = true;
}

if (!rejected) {
    throw new AssertionError("Snapshot cho phép sửa");
}
```

### 14.2. Kiểm tra không phản ánh sửa đổi nguồn

```java
List<String> source = new ArrayList<>();
source.add("A");

List<String> snapshot = List.copyOf(source);
source.add("B");
source.set(0, "X");

if (!snapshot.equals(List.of("A"))) {
    throw new AssertionError("Snapshot đổi theo nguồn");
}
```

Nếu đổi `List.copyOf(source)` thành `Collections.unmodifiableList(source)`, kiểm thử thứ hai sẽ **thất bại**, qua đó bộc lộ khác biệt giữa view và snapshot.

### 14.3. Kiểm tra bất biến của phần tử

```java
MutableProduct mutable = new MutableProduct("SKU-1", 5);
List<MutableProduct> source = List.of(mutable);

List<ProductSnapshot> snapshot = snapshotProducts(source);
mutable.setStock(99);

if (snapshot.get(0).getStock() != 5) {
    throw new AssertionError("Phần tử snapshot bị thay đổi");
}
```

Kiểm thử này giúp phát hiện một implementation sai chỉ dùng `List.copyOf(source)` rồi **giữ lại các đối tượng mutable**. Với dữ liệu lồng nhau nhiều cấp, cần kiểm tra tương ứng ở từng ranh giới có thể thay đổi.

### 14.4. Kiểm thử concurrency không chỉ dựa vào việc “không thấy exception”

Chạy một lần không có `ConcurrentModificationException` **không đủ chứng minh thread safety**. Với code có nhiều luồng, hãy xác định bất biến rõ ràng (ví dụ snapshot luôn gồm danh sách hợp lệ, không lẫn phần tử của hai phiên bản) và kiểm tra dưới điều kiện tranh chấp có kiểm soát. Thiết kế đồng bộ phải có cơ sở từ **hợp đồng API và Java Memory Model**, không chỉ từ một ca stress test không tìm thấy lỗi.

## 15. Bài tập tự kiểm tra

**Câu 1.** Tại sao `List<String> a = original;` không tạo ra bản sao danh sách? Hãy nêu hậu quả khi `a.add("X")`.

**Câu 2.** Cho:

```java
List<String> backing = new ArrayList<>();
backing.add("A");
List<String> view = Collections.unmodifiableList(backing);
backing.add("B");
```

`view` chứa những gì? Vì sao `view.add("C")` bị chặn nhưng `backing.add("B")` vẫn ảnh hưởng `view`?

**Câu 3.** Phân biệt `new ArrayList<>(source)`, `Collections.unmodifiableList(source)` và `List.copyOf(source)` theo khả năng sửa và việc phản ánh thay đổi nguồn.

**Câu 4.** `Arrays.asList(array)` có bất biến không? `set` và sửa trực tiếp `array[i]` có tác dụng gì?

**Câu 5.** Tại sao `List.copyOf(List<MutableProduct>)` chưa đủ tạo một lịch sử tồn kho bất biến sâu?

**Câu 6.** Một constructor lưu `this.items = items` và getter trả `Collections.unmodifiableList(items)`. Người gọi sửa `items` sau khi tạo đối tượng. Có gì thay đổi? Hãy sửa constructor cho Java 10+.

**Câu 7.** Một đoạn Stream dùng `collect(Collectors.toList())`. Có thể khẳng định danh sách kết quả không cho sửa không? Nếu cần hợp đồng đó, hãy đưa ra hai lựa chọn theo phiên bản Java.

**Câu 8.** Có nên coi `source.stream()` là snapshot ngay khi tạo Stream? Việc dùng `List.copyOf(source)` trước khi dựng Stream giúp điều gì?

**Câu 9.** Vì sao `Collections.unmodifiableList(backing)` không tự làm một `ArrayList` an toàn cho đọc/ghi đồng thời?

**Câu 10.** Trong `AtomicReference.updateAndGet`, vì sao hàm chuyển trạng thái không nên gửi email hoặc ghi log mỗi lần được gọi?

**Câu 11.** Vì sao một record chứa `List<MutableProduct>` vẫn có thể có nội dung thay đổi sau khi tạo, dù mọi component của record đều là `final`?

**Câu 12.** Khi API cần một live view của dữ liệu đang cập nhật, vì sao thay bằng `List.copyOf` có thể là thay đổi **hành vi**, chứ không chỉ là tối ưu triển khai?

**Câu 13.** Hãy đề xuất chữ ký và hướng cài đặt một hàm `snapshotProducts` nhận danh sách `MutableProduct` và trả danh sách không cho sửa chứa các giá trị độc lập với thay đổi `stock` về sau.

<details>
<summary>Đáp án gợi ý</summary>

1. Phép gán chỉ sao chép **tham chiếu**. Hai biến cùng trỏ một đối tượng, nên `a.add("X")` làm nội dung qua `original` thay đổi.
2. `view` chứa `["A","B"]`. View chặn thao tác qua chính nó, nhưng đọc từ backing list; nguồn còn thay đổi sẽ được phản ánh.
3. `new ArrayList<>(source)` tạo bản sao nông **có thể sửa**; `unmodifiableList(source)` chặn sửa qua view nhưng **theo source**; `List.copyOf(source)` không cho sửa và không phản ánh sửa đổi cấu trúc source sau đó.
4. Không. `Arrays.asList` cho `set` để thay phần tử trong mảng, và sửa `array[i]` cũng phản ánh qua danh sách.
5. Vì chỉ sao chép **các tham chiếu phần tử**. Người khác vẫn có thể gọi `setStock` trên đối tượng đã được chia sẻ.
6. Getter vẫn quan sát cập nhật từ danh sách được lưu chung tham chiếu. Trong constructor có thể dùng `this.items = List.copyOf(items)`; getter trả danh sách đã chụp nếu phần tử là dữ liệu bất biến.
7. Không. `Collectors.toList()` không hứa kết quả unmodifiable. Có thể dùng `Collectors.toUnmodifiableList()` (Java 10+) hoặc `Stream.toList()` (Java 16+), chú ý khác biệt về `null`.
8. Không. Stream thường lazy và có thể đọc nguồn khi thao tác kết thúc chạy. Sao chép nguồn trước giúp các phép duyệt về sau dựa trên **cấu trúc snapshot**, miễn là phần tử đã ổn định và quá trình chụp nguồn an toàn.
9. Wrapper không đồng bộ các lần đọc với những lần sửa `ArrayList`. Cần thiết kế khóa chung, snapshot/công bố an toàn hoặc cấu trúc concurrent có hợp đồng phù hợp.
10. Vì khi có tranh chấp, hàm được truyền vào `updateAndGet` có thể được gọi lại, dẫn tới **gửi hoặc ghi nhiều lần** dù cập nhật thành công chỉ một lần.
11. Record chỉ bảo vệ các tham chiếu component; không tự chụp danh sách và không đóng băng đối tượng con. Phải defensive copy và xét độ sâu phần tử.
12. Live view được thiết kế để phản ánh trạng thái mới; `List.copyOf` là snapshot tại thời điểm gọi, nên người đọc sẽ không còn thấy cập nhật về sau.
13. Ví dụ `List<ProductSnapshot> snapshotProducts(List<MutableProduct> source)`; ánh xạ từng `MutableProduct` sang đối tượng bất biến `ProductSnapshot` mới, rồi dùng `List.copyOf` cho container. Nếu nguồn được sửa đồng thời khi copy, cần cơ chế đồng bộ/nguồn snapshot riêng.

</details>

## Ghi nhớ

- **Không cho sửa qua tham chiếu** không đồng nghĩa **giá trị không bao giờ đổi**: `Collections.unmodifiableList(source)` có thể phản ánh nguồn còn mutable.
- **Snapshot cấu trúc** như `List.copyOf(source)` tách kết quả khỏi thay đổi cấu trúc của nguồn về sau nhưng **không sao chép sâu phần tử**.
- `Arrays.asList(array)` là danh sách kích thước cố định **backed bởi mảng**, vẫn có thể `set` và phản ánh sửa đổi mảng.
- **Defensive copy** phải đặt đúng ranh giới vào/ra của API; nếu phần tử mutable, cần chụp thành giá trị bất biến ở độ sâu phù hợp.
- **Stream và callback thuần khiết** giúp biến đổi dữ liệu dễ suy luận, nhưng `Collectors.toList()` không bảo đảm kết quả unmodifiable và `stream()` không tự là snapshot.
- **Concurrency và hiệu năng vẫn phải được thiết kế**: unmodifiable view không tự thread-safe; snapshot phải được tạo/công bố an toàn và sao chép có thể tốn tài nguyên.
