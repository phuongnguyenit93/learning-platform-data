# Thiết kế đối tượng giá trị và quy tắc bằng nhau theo giá trị

Trong một chương trình bán hàng, hai đối tượng biểu diễn **150 cent USD** thường nên được xem là **bằng nhau**, dù được tạo bằng hai lệnh `new` khác nhau. Ngược lại, hai đối tượng khách hàng có cùng tên, cùng địa chỉ vẫn có thể đại diện cho **hai khách hàng khác nhau**. Sự khác biệt ấy không nằm ở cú pháp của Java: nó nằm ở **ngữ nghĩa miền nghiệp vụ**.

**Đối tượng giá trị** (*value object*) biểu diễn một **giá trị có ý nghĩa**, không được nhận diện chủ yếu bằng danh tính của một instance. Khi sử dụng dữ liệu bất biến trong **Functional Programming**, value object giúp chúng ta coi nhiều phép tính như những phép biến đổi từ **giá trị đầu vào** sang **giá trị đầu ra**, thay vì phụ thuộc một đối tượng đang thay đổi ở nơi khác. Để mô hình này hoạt động, cần đồng thời thiết kế **tính bất biến** (*immutability*) và **quy tắc bằng nhau theo giá trị** (*value equality*).

Bài học thuộc chương **Dữ liệu bất biến** của module **FUNCTIONAL_PROGRAMMING**. Ta đi từ yêu cầu nghiệp vụ đến việc chọn các trường tham gia so sánh, xác thực và chuẩn hóa giá trị, thực hiện hợp đồng `equals`/`hashCode` của Java, kiểm soát mutable aliasing, rồi xem tác động tới `Set`, `Map`, cache, Stream và kiểm thử. Các ví dụ chính dùng **Java 8**, với một chương trình độc lập có thể chạy; những đặc điểm Java mới hơn được nêu riêng. Mục tiêu không phải viết nhiều boilerplate mà là **làm rõ điều gì tạo thành một giá trị và khi nào hai giá trị có thể thay thế cho nhau**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **value object**, **entity** và **DTO/snapshot** theo tiêu chí danh tính, vòng đời và quy tắc so sánh.
2. Chuyển một câu như “mã SKU không phân biệt chữ hoa/thường” thành **quy tắc chuẩn hóa** và `equals` có ý nghĩa nghiệp vụ.
3. Phát biểu đúng hợp đồng của `equals`: **phản xạ, đối xứng, bắc cầu, nhất quán, khác `null`**.
4. Giải thích quan hệ giữa `equals` và `hashCode`, đặc biệt với `HashMap`, `HashSet` và `Stream.distinct`.
5. Xây value object Java 8 với **trường `private final`, constructor/factory kiểm tra bất biến** và không lộ trạng thái mutable.
6. Phân biệt **bất biến nông**, **bất biến sâu**, **unmodifiable view** và **defensive copy**.
7. Chọn đúng thành phần của khóa bằng nhau: **loại tiền + số tiền**, **mã canonical**, **danh sách có thứ tự** hoặc tập hợp không có thứ tự theo nghiệp vụ.
8. Tránh các bẫy của `BigDecimal.equals` so với `compareTo`, `double` với sai số xấp xỉ, mảng, kế thừa và object có trường mutable.
9. Viết kiểm thử tính chất cho `equals`/`hashCode`, tính bất biến và các thao tác trên collection.
10. Biết khi nào tạo value object là đáng giá, và khi nào nên dùng primitive, enum hoặc một entity có danh tính riêng.

## 1. Câu hỏi gốc: hai giá trị “bằng nhau” có nghĩa gì?

Xét những cặp dữ liệu sau:

| Cặp dữ liệu | Có nên bằng nhau? | Phải hỏi điều gì? |
|---|---|---|
| `USD 1,50` và `USD 1,50` từ hai phép tạo | Có, theo giá trị tiền | Cùng **đơn vị tiền** và cùng lượng? |
| `USD 1,50` và `EUR 1,50` | Không | Không có quy tắc tỷ giá nào được cung cấp |
| SKU `" ab-12 "` và `"AB-12"` | Có, **nếu** chính sách SKU trim và không phân biệt hoa/thường | Canonicalization có thực sự thuộc yêu cầu? |
| Hai bản sao địa chỉ có cùng thành phần | Thường có | Những trường nào định nghĩa giá trị địa chỉ? |
| Hai khách hàng cùng tên và địa chỉ | Không mặc định | Có hai danh tính khách hàng khác nhau không? |
| Hai đơn hàng có các dòng giống nhau | Không mặc định | Đơn hàng có `orderId` và vòng đời riêng không? |
| Hai danh sách dòng hàng chứa cùng phần tử nhưng đảo thứ tự | Tùy | Thứ tự có ý nghĩa nghiệp vụ không? |

Không có một lời giải “so sánh tất cả field bằng reflection” áp dụng cho mọi trường hợp. Ta cần **lựa chọn ngữ nghĩa**.

### 1.1. Cùng tham chiếu và cùng giá trị

```java
String a = new String("CODE");
String b = new String("CODE");

System.out.println(a == b);      // false: hai instance.
System.out.println(a.equals(b)); // true: cùng nội dung.
```

Toán tử `==` trên **tham chiếu đối tượng** kiểm tra hai biến có chỉ đến **cùng instance** không. `equals` diễn đạt phép so sánh được **kiểu dữ liệu định nghĩa**. Đối với nhiều value object, `equals` nên dùng **các thành phần giá trị có ý nghĩa**, thay vì kế thừa định nghĩa cùng tham chiếu của `Object`.

### 1.2. Đối tượng giống bề ngoài không luôn cùng miền giá trị

Ví dụ `Money(150, "USD")` không bằng `Money(150, "EUR")` dù số `150` bằng nhau. Không có tỷ giá, ngày giao dịch hay quy tắc làm tròn, ta không thể coi hai loại tiền là cùng giá trị kinh tế.

Tương tự, một `Temperature(20, CELSIUS)` và `Temperature(68, FAHRENHEIT)` có thể được chuẩn hóa để so sánh **về đại lượng vật lý**, nhưng phải định nghĩa rõ độ chính xác/sai số trước khi dùng làm khóa `HashMap`.

### 1.3. Equality là một phần của API

Nếu `equals` thay đổi, hành vi của `contains`, `remove`, `distinct`, `groupingBy`, `HashSet` và các kiểm thử có thể đổi theo. Vì vậy chọn quy tắc equality không phải chuyện “viết thêm hai phương thức cho đẹp”, mà là một **quyết định hợp đồng** cần được xem xét khi thiết kế kiểu.

## 2. Value object, entity và DTO khác nhau ở đâu?

Trong mô hình miền nghiệp vụ (*domain modeling*), hai khái niệm thường bị lẫn:

**Value object:** được nhận diện bằng **giá trị**. Một `Money` với cùng currency/amount có thể được thay bằng `Money` khác mà không đổi ý nghĩa của phép tính.

**Entity:** thường có **danh tính ổn định qua thời gian**, dù thuộc tính thay đổi. `Customer(id="C-7", name="Lan")` và `Customer(id="C-8", name="Lan")` không tự động là cùng khách hàng; `Customer(id="C-7")` đổi tên vẫn có thể là cùng entity.

**DTO/snapshot:** cách **vận chuyển hoặc chụp dữ liệu**. Một DTO có thể được so sánh theo toàn bộ trường, theo ID, hoặc không có equality riêng. Chỉ vì một lớp là DTO không suy ra nó là value object đúng nghĩa.

### 2.1. Ví dụ đối chiếu

```text
Money:
  (currency = USD, minorUnits = 150)
  identity: không có danh tính cá thể độc lập
  equality: currency + minorUnits

Customer:
  (customerId = C-7, name = Lan, status = Active)
  identity: customerId (trong phạm vi hệ thống)
  equality: phụ thuộc thiết kế entity/persistence

CustomerSnapshot:
  (customerId = C-7, name = Lan, version = 9)
  identity/value semantics: do hợp đồng snapshot quyết định
  có thể muốn phân biệt version 8 với version 9
```

Trong ứng dụng thực, việc ghi đè `equals` của entity phải xét ORM proxy, lifecycle, ID chưa được cấp và ranh giới persistence. **Không sao chép cách `equals` của value object sang entity mà bỏ qua danh tính**.

### 2.2. Một value object có thể chứa một mã ID?

Có. `CustomerId` là **một giá trị định danh**: hai `CustomerId("C-7")` bằng nhau theo chuỗi ID. Nhưng **Customer entity** mang ID đó không vì thế trở thành value object chỉ với các trường đang nhìn thấy.

### 2.3. Thay thế được về mặt giá trị

Một tiêu chí kiểm tra: nếu hai instance có cùng giá trị theo hợp đồng, đổi instance A thành B trong một phép tính thuần khiết có làm thay đổi kết quả nghiệp vụ không?

- `sum(Money("USD",100), Money("USD",50))` không nên quan tâm instance nào được tạo trước.
- `charge(Customer("C-7"))` là một thao tác có hiệu ứng, cần biết danh tính khách hàng và giao thức thanh toán; việc so sánh mọi trường customer không đủ.

**Kết luận:** value equality gắn với **ngữ nghĩa và phép thay thế trong miền**, không đơn thuần với số field của class.

## 3. Từ câu nghiệp vụ đến quy tắc equality

Giả sử đội sản phẩm xác nhận:

1. Mã SKU chỉ gồm **ký tự ASCII `A-Z`, chữ số `0-9`, dấu gạch ngang và gạch dưới**.
2. SKU **không phân biệt chữ hoa/thường**.
3. Khoảng trắng đầu/cuối do nhập liệu được bỏ trước khi xác thực.
4. Mọi phép so sánh, tìm kiếm và tạo khóa đều dựa trên **mã canonical**.
5. Khi cần hiển thị đúng chuỗi nhập gốc, hệ thống lưu nó ở **trường khác**, không dùng nó làm khóa.

Đây là dữ liệu đủ để thiết kế:

\[
\operatorname{canonical}(s)=
\operatorname{upperRoot}(\operatorname{trim}(s)).
\]

\[
\operatorname{Sku}(a)=\operatorname{Sku}(b)
\iff
\operatorname{canonical}(a)=\operatorname{canonical}(b).
\]

Trong Java:

```java
String canonical = raw.trim()
        .toUpperCase(java.util.Locale.ROOT);
```

Sau chuẩn hóa, xác thực bằng một regular expression phù hợp **chính sách SKU được nêu**. Với miền chỉ có ASCII, `Locale.ROOT` giúp tránh phụ thuộc locale mặc định của JVM khi đổi chữ hoa.

### 3.1. Chuẩn hóa không phải phép sửa dữ liệu tùy tiện

Không được áp dụng `toLowerCase` bừa cho mọi chuỗi:

- **Email:** local part có thể mang quy tắc case sensitivity tùy hợp đồng/provider; không mặc nhiên hạ toàn bộ địa chỉ nếu chưa có chính sách.
- **Mã bí mật/token:** thường cần giữ chính xác từng byte/ký tự; trim hoặc đổi case có thể làm đổi danh tính.
- **Tên người:** nhiều tên giống nhau không có nghĩa là cùng người.
- **Chuỗi Unicode:** `trim`, `strip`, Unicode normalization và case folding là **những quy tắc khác nhau**. `strip` có từ Java 11, không phải Java 8.

Mục tiêu không phải “mọi giá trị đều được normalize”, mà là **normalize chính xác những gì domain xác định tương đương**.

### 3.2. Chốt bất biến khi tạo

Với `Sku`, constructor/factory cần đảm bảo:

- Input không null.
- Sau trim/uppercase, giá trị không rỗng.
- Chuỗi canonical hợp lệ theo mẫu và giới hạn độ dài.
- Object sau tạo không thể đổi canonical code.

Nếu mỗi lần so sánh mới normalize chuỗi mutable bên ngoài, equality có thể mất ổn định. **Canonicalize một lần khi tạo value object** thường dễ suy luận hơn.

### 3.3. Có nhất thiết giữ cả raw và canonical?

Không. Nếu `Sku` chỉ có nghĩa là mã định danh đã chuẩn hóa, giữ một trường `canonicalCode` là đủ. Nếu business cần lưu input ban đầu để audit, có thể tạo `EnteredSku(raw,canonical)` hay một đối tượng command tách biệt. Đưa raw vào `Sku.equals` có thể làm sai quy tắc “không phân biệt hoa/thường”.

## 4. Bình đẳng theo giá trị là một quan hệ tương đương

Để dùng một quy tắc equality trong những cấu trúc như hash set, ta cần các tính chất tương tự **quan hệ tương đương** (*equivalence relation*):

### 4.1. Phản xạ — reflexive

\[
\forall x:\quad x=x.
\]

Trong Java, với một đối tượng `x` hợp lệ, `x.equals(x)` phải là `true`.

### 4.2. Đối xứng — symmetric

\[
x=y\Longleftrightarrow y=x.
\]

Nếu `a.equals(b)` là true, `b.equals(a)` cũng phải true. Đây là lý do nhiều cách viết `equals` khi kế thừa và bổ sung field dễ gặp lỗi.

### 4.3. Bắc cầu — transitive

\[
(x=y)\land(y=z)\Longrightarrow(x=z).
\]

Nếu mỗi cặp “gần nhau trong sai số 0,1” được xem là bằng nhau, tính bắc cầu có thể bị phá: `0,00` gần `0,09`, `0,09` gần `0,18` nhưng `0,00` không gần `0,18`.

### 4.4. Nhất quán — consistent

Qua những lần gọi `equals`, nếu dữ kiện liên quan không thay đổi, kết quả phải không đổi. Một value object bất biến làm điều kiện này dễ bảo đảm hơn. Nếu `equals` đọc đồng hồ, cấu hình live hoặc thuộc tính mutable, kết quả có thể thay đổi giữa hai lần so sánh.

### 4.5. Khác null

Với `x` không null:

```java
x.equals(null) // phải trả false.
```

Trong `equals(Object other)`, kiểm tra `other` bằng `instanceof` hoặc so sánh class đúng cách trước khi đọc field giúp tránh lỗi.

### 4.6. Luật không đòi mọi object khác nhau phải có hash khác nhau

`equals` cho biết hai giá trị có tương đương không. `hashCode` chỉ trả **một số nguyên dùng phân vùng tra cứu**; hai object không bằng nhau **vẫn có thể trùng hash** (*collision*). Một hash tốt giảm va chạm phổ biến, nhưng không thể yêu cầu tính duy nhất tuyệt đối với chỉ 32 bit.

## 5. Hợp đồng `equals` và `hashCode` trong Java

Hợp đồng quan trọng nhất:

\[
x.equals(y)=true
\Longrightarrow
x.hashCode()=y.hashCode().
\]

Chiều ngược lại **không bắt buộc**:

\[
\operatorname{hashCode}(x)=\operatorname{hashCode}(y)
\quad\text{không đủ để kết luận}\quad x=y.
\]

### 5.1. Vì sao phải ghi đè cả hai?

`HashMap` và `HashSet` sử dụng **hash** để định hướng tìm kiếm, rồi dùng equality để xác nhận key. Nếu hai value object bằng nhau theo `equals` nhưng cho hai hash khác nhau, một map có thể không tìm thấy giá trị bằng một key khác nhưng tương đương.

```java
Map<Sku, String> names = new HashMap<>();
names.put(new Sku(" ab-12 "), "Sổ tay");

String name = names.get(new Sku("AB-12"));
// Mong đợi: "Sổ tay" vì hai SKU bằng nhau theo giá trị.
```

Trong `HashMap`, việc này cần `Sku.equals` **và** `Sku.hashCode` dùng cùng representation canonical.

### 5.2. `Object.equals` mặc định không đủ cho value object

Nếu không ghi đè `equals`, kế thừa từ `Object` thường có ngữ nghĩa **cùng instance**. Hai `new Sku("AB-12")` có thể được xem là hai khóa khác nhau dù nội dung như nhau.

### 5.3. Tránh dùng field không có trong `equals` khi tính hash

Nếu `equals` so sánh `currency` và `minorUnits`, `hashCode` cũng phải dựa trên **các thành phần tương ứng**. Thêm một `debugId` hay thời điểm tạo vào hash nhưng không có trong equals sẽ phá luật đối với hai object bằng nhau.

### 5.4. Chọn thứ tự field không đổi luật, nhưng phải đồng bộ

Với value object bất biến:

```java
@Override
public boolean equals(Object other) {
    if (this == other) {
        return true;
    }
    if (!(other instanceof Money)) {
        return false;
    }
    Money that = (Money) other;
    return minorUnits == that.minorUnits
            && currency.equals(that.currency);
}

@Override
public int hashCode() {
    return java.util.Objects.hash(currency, minorUnits);
}
```

`Money` ở ví dụ là một **final class**. Vì không có subtype làm thay đổi equality, `instanceof Money` an toàn hơn nhiều trường hợp kế thừa phức tạp. Trong chương trình đầy đủ, ta dùng phiên bản nhất quán của hai phương thức này.

### 5.5. Ghi đè `equals` chỉ vì IDE gợi ý là chưa đủ

IDE có thể tạo mã so sánh tất cả field. Nhưng câu hỏi quan trọng hơn:

- Field nào là **giá trị có ý nghĩa**?
- Field nào chỉ là cache, timestamp ghi log hoặc metadata kỹ thuật?
- Có field **mutable** không?
- Việc chuẩn hóa có cần diễn ra **trước khi tạo instance** không?
- Có subtype hoặc ORM proxy ảnh hưởng equality không?

Sinh mã chỉ là công cụ; **ngữ nghĩa của key** vẫn phải do thiết kế quyết định.

## 6. Tính bất biến là nền tảng cho equality ổn định

Giả sử một `HashSet` chứa một khóa `ProductKey` dựa trên mã SKU, nhưng sau khi thêm vào Set thì mã SKU bị sửa. Lúc tìm kiếm, hash mới có thể khác hash dùng lúc lưu. Kết quả là `set.contains(key)` có thể trả false **ngay cả khi key đó vẫn tồn tại trong cấu trúc bên trong**.

### 6.1. Phản ví dụ: khóa có field mutable

```java
final class MutableKey {
    String code;

    MutableKey(String code) { this.code = code; }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof MutableKey)) return false;
        return java.util.Objects.equals(
                code, ((MutableKey) other).code);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hashCode(code);
    }
}

MutableKey key = new MutableKey("A");
java.util.Set<MutableKey> set = new java.util.HashSet<>();
set.add(key);

key.code = "B"; // Đã đổi thành phần tham gia hash/equality.

// Không có bảo đảm tra cứu key còn hoạt động đúng.
// set.contains(key) có thể là false.
```

Đây là một **lỗi thiết kế** chứ không phải lỗi riêng `HashSet`.

### 6.2. Tối thiểu: field final và không lộ mutable state

```java
final class ImmutableKey {
    private final String code;

    ImmutableKey(String code) {
        this.code = java.util.Objects.requireNonNull(code);
    }

    String code() { return code; }
}
```

`String` bất biến; không có setter hay tham chiếu tới dữ liệu mutable bên ngoài. Để dùng làm key theo giá trị, ta vẫn phải thực hiện `equals/hashCode` đúng. **`final` không tự sinh hai phương thức ấy**.

### 6.3. Có thể dùng local mutation để xây value object

Constructor có thể đọc/validate rồi gán các trường `final`, hoặc factory dùng local builder trước khi trả object bất biến. Điều quan trọng là sau khi object **được công bố**, caller không thể sửa các thành phần xác định giá trị của nó.

Trong FP thực dụng, **xây dựng có kiểm soát** khác với việc để một object đang dùng làm key biến đổi theo thời gian.

## 7. Bất biến nông, bất biến sâu và defensive copy

`final` trên một tham chiếu chỉ cấm **gán lại tham chiếu**, không cấm sửa object đang được trỏ tới.

```java
final java.util.List<String> values =
        new java.util.ArrayList<>();

values.add("A"); // Hợp lệ dù biến values là final.
```

### 7.1. Unmodifiable view không phải snapshot

```java
java.util.List<String> source =
        new java.util.ArrayList<>();
source.add("A");

java.util.List<String> view =
        java.util.Collections.unmodifiableList(source);

source.add("B");
System.out.println(view.size()); // 2.
```

`view` không cho sửa qua chính nó, nhưng vẫn **nhìn thấy thay đổi của nguồn**. Nếu dùng `view` trong `equals/hashCode` của một object được gọi là immutable, luật ổn định có thể bị phá.

### 7.2. Copy cấu trúc trước khi bọc

```java
java.util.List<String> snapshot =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source)
        );

source.add("C");
System.out.println(snapshot.size()); // 2.
```

Ở đây ta đã copy **cấu trúc List**, nên thêm phần tử vào `source` sau khi copy không làm đổi `snapshot`.

### 7.3. Shallow copy vẫn chia sẻ phần tử mutable

```java
final class MutablePoint {
    int x;
    MutablePoint(int x) { this.x = x; }
}

MutablePoint p = new MutablePoint(1);
java.util.List<MutablePoint> source =
        new java.util.ArrayList<>();
source.add(p);

java.util.List<MutablePoint> copy =
        java.util.Collections.unmodifiableList(
                new java.util.ArrayList<>(source));

p.x = 9;
System.out.println(copy.get(0).x); // 9.
```

Nếu content của `MutablePoint` tham gia equality, object chứa `copy` **không thực sự bất biến theo giá trị**. Cần snapshot sang **immutable point**, hoặc sao chép sâu đúng mức cần thiết và không để phần tử bị sửa từ bên ngoài.

### 7.4. Copy trong lúc nguồn bị sửa đồng thời vẫn có thể không nhất quán

`new ArrayList<>(source)` **không bảo đảm snapshot nguyên tử** nếu luồng khác sửa `source` mà không có đồng bộ phù hợp. Biên I/O/concurrency cần định nghĩa ownership, lock hoặc snapshot version. Value object được tạo từ **dữ kiện không nhất quán** vẫn có thể bất biến, nhưng bất biến ấy không giúp dữ kiện trở thành đúng.

### 7.5. Những dữ liệu mutable của JDK cần chú ý

- `Date`, `Calendar`: mutable; cân nhắc `Instant`/`LocalDate` hoặc defensive copy.
- `List`, `Map`, `Set`: interface không hứa bất biến.
- Mảng `byte[]`, `int[]`: mutable; cần clone khi nhận và khi trả nếu dùng trong value object.
- `StringBuilder`, `ByteBuffer`: thường mang trạng thái mutable.
- Object con do thư viện trả về: phải đọc hợp đồng mutability/ownership, không tự suy từ tên getter.

## 8. Quy tắc canonicalization phải giữ luật equality

Giả sử SKU **không phân biệt hoa/thường**. Có hai cách:

**Cách A — normalize khi tạo:**

```java
this.code = raw.trim().toUpperCase(Locale.ROOT);
```

Sau đó `equals` chỉ cần `code.equals(other.code)`.

**Cách B — so sánh bất kể hoa/thường mỗi lần:**

```java
return code.equalsIgnoreCase(other.code);
```

Nếu chọn B, `hashCode` phải tính trên một representation tương đương theo đúng luật ấy; gọi thẳng `code.hashCode()` sẽ **phá hợp đồng** khi `"abc"` và `"ABC"` được cho là bằng nhau.

### 8.1. Canonicalization tạo ra một lớp tương đương

Những input sau cùng biểu diễn một mã theo chính sách giả định:

```text
" ab-12 "
"AB-12"
"aB-12"
          |
          v
      "AB-12"
```

Ta có thể xem chúng thuộc **cùng một lớp tương đương** và lưu duy nhất representation `"AB-12"`.

### 8.2. Canonicalization phải có giới hạn miền rõ

Quy tắc `toUpperCase(Locale.ROOT)` tương đối đơn giản cho mã **ASCII được giới hạn từ đầu**. Với tên người, địa chỉ quốc tế, ký tự có dấu và Unicode normalization, các quy tắc trở nên phức tạp:

- Hai chuỗi có thể hiển thị giống nhau nhưng khác sequence Unicode.
- Lowercase/uppercase có thể thay đổi độ dài chuỗi với một số ký tự.
- Locale có thể ảnh hưởng cách đổi chữ.
- Cách chuẩn hóa có thể liên quan bảo mật với identifier.

Khi hệ thống cần identifier Unicode, phải thiết kế chính sách normalization/case folding cụ thể và test các trường hợp biên, không dựa vào ví dụ ASCII đơn giản này.

### 8.3. Chuẩn hóa ở đâu?

Ưu tiên **một điểm nhập miền dữ liệu**, ví dụ `Sku.of(raw)`. Các thành phần khác dùng `Sku` thay vì chuẩn hóa lại tùy ý ở repository, controller và service. Nếu có định danh từ hệ thống cũ với quy tắc khác, cần adapter/migration hoặc loại kiểu riêng để tránh trộn hai chính sách.

### 8.4. Điều kiện để dùng làm key

Với `Sku` bất biến:

- Hai input canonical bằng nhau cho `equals == true`.
- `hashCode` dựa trên `canonical`, nên bằng nhau về hash.
- Sau khi cho vào `HashMap`, canonical code không đổi.
- Khi serialize/deserialize, quá trình tái tạo phải **giữ cùng luật normalize và validation**.

Đây là những tính chất tốt để viết unit test và property-based test.

## 9. Ví dụ thiết kế: `Sku`, `Money` và `CartLine`

Một ứng dụng có thể mô hình hóa ba loại giá trị:

| Loại | Thành phần tạo giá trị | Quy tắc bằng nhau |
|---|---|---|
| `Sku` | Chuỗi SKU đã canonical hóa | Cùng canonical code |
| `Money` | Mã tiền tệ + số đơn vị nhỏ nhất | Cùng currency **và** cùng amount |
| `CartLine` | SKU + số lượng + đơn giá | Ba thành phần tương ứng cùng giá trị |

### 9.1. SKU là identifier có chuẩn hóa, không phải entity

`Sku(" ab-12 ")` và `Sku("AB-12")` bằng nhau theo chính sách bài này, nhưng hai **catalog item** có thể có vòng đời khác, version và metadata riêng. `Sku` là một **giá trị định danh**, còn catalog item vẫn là entity hoặc read model có hợp đồng của nó.

### 9.2. Money phải gắn với đơn vị tiền

Nếu biểu diễn `Money` chỉ bằng `long minorUnits`, `150` có thể là 150 cent USD, 150 euro cent hoặc 150 đồng Việt Nam. Khi xử lý nhiều tiền tệ, thiếu currency làm equality và phép cộng thiếu nghĩa.

```text
Money(USD, 150) == Money(USD, 150) : true
Money(USD, 150) == Money(EUR, 150) : false
Money(USD, 150) + Money(EUR, 150)  : không được phép
```

**Đơn vị nhỏ nhất** của mỗi loại tiền không luôn là 1/100: JPY thông thường không có chữ số thập phân, VND cũng có cấu hình phân số 0 theo mã tiền tệ. Trong chương trình mẫu, `minorUnits` là lượng **theo đơn vị nhỏ nhất đã chọn** của currency tương ứng; ví dụ `USD 150` nghĩa là **1,50 USD**. Nếu ứng dụng cần lưu fractional precision khác ISO 4217 hoặc hỗ trợ đơn vị phụ theo chính sách kế toán riêng, phải thiết kế loại số/currency scale rõ hơn.

### 9.3. Thẻ giỏ hàng là giá trị gồm nhiều thành phần

Giả sử một dòng của **bản nháp giỏ hàng** được xác định bằng:

```text
(sku, quantity, unitPrice)
```

Hai dòng có cùng SKU nhưng **khác đơn giá** không bằng nhau theo hợp đồng này, ví dụ do giá được chốt ở hai thời điểm khác nhau. Một dòng có cùng SKU và giá nhưng **khác số lượng** cũng không bằng nhau.

Nếu trong hệ thống thật, mỗi dòng đơn hàng có `lineId`, trạng thái giao dịch và lifecycle riêng, nó có thể là **entity**, không phải value object theo toàn bộ thuộc tính. Ta đang mô hình hóa **CartLine dưới dạng snapshot giá trị**, không khẳng định mọi dòng hàng trong mọi ứng dụng phải dùng value equality.

### 9.4. Tổng giá trị dòng là hàm thuần khiết

```java
Money total = line.unitPrice().times(line.quantity());
```

Nếu `Money` và `CartLine` bất biến, phép nhân không đọc database và không sửa object, kết quả chỉ phụ thuộc vào đầu vào. Nó có thể trả **Money mới**; caller có thể so sánh theo giá trị thay vì theo tham chiếu. Nếu phép nhân vượt phạm vi `long`, chính sách mẫu là ném `ArithmeticException`, không âm thầm quay vòng.

## 10. Chương trình Java 8 hoàn chỉnh: equality hoạt động trong collection

Chương trình sau có **một lớp `public`** chứa các value object dưới dạng lớp lồng `static final`, nên có thể đặt trọn vào file **`ValueObjectEqualityDemo.java`**. Nó dùng Java 8, không cần thư viện ngoài.

Chương trình kiểm chứng:

1. Hai SKU sau chuẩn hóa bằng nhau và có cùng hash.
2. Hai Money USD cùng lượng bằng nhau; Money USD khác Money EUR.
3. `HashMap` tìm được giá trị bằng key mới nhưng tương đương.
4. `HashSet` loại các giá trị trùng đúng theo equality.
5. `CartLine` so sánh **cả SKU, số lượng và đơn giá**.
6. `CartSnapshot` bảo vệ cấu trúc danh sách và **giữ thứ tự** theo hợp đồng.
7. Đổi List nguồn **sau khi** tạo snapshot không làm đổi snapshot.
8. Các phép cộng/nhân Money có kiểm tra currency và overflow.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Currency;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ValueObjectEqualityDemo {
    private ValueObjectEqualityDemo() {}

    // SKU là một giá trị; canonicalization thuộc domain.
    static final class Sku {
        private final String canonical;

        private Sku(String canonical) {
            this.canonical = canonical;
        }

        static Sku of(String raw) {
            Objects.requireNonNull(raw, "sku");
            String trimmed = raw.trim();

            // Chính sách ví dụ: 1..20 ký tự ASCII,
            // ký tự đầu: chữ hoặc số, các ký tự tiếp:
            // chữ, số, gạch dưới, gạch ngang.
            if (!trimmed.matches(
                    "[A-Za-z0-9][A-Za-z0-9_-]{0,19}")) {
                throw new IllegalArgumentException(
                        "Invalid SKU: " + raw);
            }
            return new Sku(
                    trimmed.toUpperCase(Locale.ROOT));
        }

        String code() {
            return canonical;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Sku)) return false;
            Sku that = (Sku) other;
            return canonical.equals(that.canonical);
        }

        @Override
        public int hashCode() {
            return canonical.hashCode();
        }

        @Override
        public String toString() {
            return canonical;
        }
    }

    // Lượng tiền không âm theo đơn vị nhỏ nhất của currency.
    static final class Money {
        private final String currencyCode;
        private final long minorUnits;

        private Money(String currencyCode, long minorUnits) {
            this.currencyCode = currencyCode;
            this.minorUnits = minorUnits;
        }

        static Money ofMinor(
                String currencyCode, long minorUnits
        ) {
            Objects.requireNonNull(currencyCode, "currencyCode");
            String trimmed = currencyCode.trim();

            if (!trimmed.matches("[A-Za-z]{3}")
                    || minorUnits < 0L) {
                throw new IllegalArgumentException(
                        "Invalid money value");
            }
            String code = trimmed.toUpperCase(Locale.ROOT);

            // Chỉ chấp nhận currency được JDK nhận diện
            // và có đơn vị thập phân xác định.
            Currency currency = Currency.getInstance(code);
            if (currency.getDefaultFractionDigits() < 0) {
                throw new IllegalArgumentException(
                        "Currency has no defined fraction digits");
            }
            return new Money(code, minorUnits);
        }

        String currencyCode() {
            return currencyCode;
        }

        long minorUnits() {
            return minorUnits;
        }

        Money plus(Money other) {
            Objects.requireNonNull(other, "other");
            if (!currencyCode.equals(other.currencyCode)) {
                throw new IllegalArgumentException(
                        "Cannot add different currencies");
            }
            return new Money(
                    currencyCode,
                    Math.addExact(minorUnits, other.minorUnits)
            );
        }

        Money times(int quantity) {
            if (quantity < 0) {
                throw new IllegalArgumentException(
                        "Negative quantity");
            }
            return new Money(
                    currencyCode,
                    Math.multiplyExact(minorUnits, (long) quantity)
            );
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Money)) return false;
            Money that = (Money) other;
            return minorUnits == that.minorUnits
                    && currencyCode.equals(that.currencyCode);
        }

        @Override
        public int hashCode() {
            return Objects.hash(currencyCode, minorUnits);
        }

        @Override
        public String toString() {
            return currencyCode + " " + minorUnits
                    + " minor units";
        }
    }

    // Bản mô tả giá trị của một dòng giỏ hàng, không
    // đại diện cho entity dòng hóa đơn có lifecycle.
    static final class CartLine {
        private final Sku sku;
        private final int quantity;
        private final Money unitPrice;

        CartLine(Sku sku, int quantity, Money unitPrice) {
            this.sku = Objects.requireNonNull(sku, "sku");
            this.unitPrice = Objects.requireNonNull(
                    unitPrice, "unitPrice");
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                        "Quantity must be positive");
            }
            this.quantity = quantity;
        }

        Sku sku() { return sku; }
        int quantity() { return quantity; }
        Money unitPrice() { return unitPrice; }

        Money total() {
            return unitPrice.times(quantity);
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof CartLine)) return false;
            CartLine that = (CartLine) other;
            return quantity == that.quantity
                    && sku.equals(that.sku)
                    && unitPrice.equals(that.unitPrice);
        }

        @Override
        public int hashCode() {
            return Objects.hash(sku, quantity, unitPrice);
        }

        @Override
        public String toString() {
            return "CartLine(" + sku + ", " + quantity
                    + ", " + unitPrice + ")";
        }
    }

    // Trong kiểu này, thứ tự dòng là một phần giá trị.
    static final class CartSnapshot {
        private final List<CartLine> lines;

        CartSnapshot(List<CartLine> source) {
            Objects.requireNonNull(source, "source");
            List<CartLine> copy = new ArrayList<>(
                    source.size());
            for (CartLine line : source) {
                copy.add(Objects.requireNonNull(line, "line"));
            }
            // Chỉ lộ view không sửa được của bản copy riêng.
            this.lines = Collections.unmodifiableList(copy);
        }

        List<CartLine> lines() {
            return lines;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof CartSnapshot)) return false;
            CartSnapshot that = (CartSnapshot) other;
            return lines.equals(that.lines);
        }

        @Override
        public int hashCode() {
            return lines.hashCode();
        }

        @Override
        public String toString() {
            return lines.toString();
        }
    }

    static void check(boolean condition, String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    public static void main(String[] args) {
        Sku skuA = Sku.of(" ab-12 ");
        Sku skuB = Sku.of("AB-12");
        Sku otherSku = Sku.of("CD-07");

        check(skuA != skuB, "Different references");
        check(skuA.equals(skuB), "Canonical SKU equality");
        check(skuA.hashCode() == skuB.hashCode(),
                "Equal SKU hashes");
        check(!skuA.equals(otherSku), "Different SKU");
        check(!skuA.equals(null), "SKU must not equal null");
        check(skuA.equals(skuA), "Reflexive SKU equality");

        Map<Sku, String> catalog = new HashMap<>();
        catalog.put(skuA, "Sổ tay");
        check("Sổ tay".equals(catalog.get(skuB)),
                "Value key lookup failed");

        Set<Sku> uniqueSkus = new HashSet<>();
        uniqueSkus.add(skuA);
        uniqueSkus.add(skuB);
        uniqueSkus.add(otherSku);
        check(uniqueSkus.size() == 2,
                "Equal values should deduplicate");

        Money usdA = Money.ofMinor("usd", 150L);
        Money usdB = Money.ofMinor("USD", 150L);
        Money eur = Money.ofMinor("EUR", 150L);

        check(usdA != usdB, "Separate Money instances");
        check(usdA.equals(usdB), "Same money value");
        check(usdA.hashCode() == usdB.hashCode(),
                "Equal Money hashes");
        check(!usdA.equals(eur), "Currency matters");

        Money total = usdA.plus(
                Money.ofMinor("USD", 50L));
        check(total.equals(Money.ofMinor("USD", 200L)),
                "Money plus");
        check(usdA.times(2).equals(
                Money.ofMinor("USD", 300L)),
                "Money times");

        boolean crossCurrencyRejected = false;
        try {
            usdA.plus(eur);
        } catch (IllegalArgumentException expected) {
            crossCurrencyRejected = true;
        }
        check(crossCurrencyRejected,
                "Mixed-currency addition must fail");

        CartLine first = new CartLine(skuA, 2, usdA);
        CartLine equivalent = new CartLine(
                skuB, 2, usdB);
        CartLine differentQuantity = new CartLine(
                skuB, 3, usdB);
        CartLine second = new CartLine(
                otherSku, 1, Money.ofMinor("USD", 200L));

        check(first.equals(equivalent),
                "Composed value equality");
        check(first.hashCode() == equivalent.hashCode(),
                "Composed hash equality");
        check(!first.equals(differentQuantity),
                "Quantity must affect equality");
        check(first.total().equals(
                Money.ofMinor("USD", 300L)),
                "Pure line total");

        List<CartLine> editable = new ArrayList<>();
        editable.add(first);
        CartSnapshot snapshot = new CartSnapshot(editable);

        // Thay đổi cấu trúc nguồn SAU khi tạo snapshot.
        editable.add(second);
        check(snapshot.lines().size() == 1,
                "Defensive copy must preserve snapshot");

        CartSnapshot sameSnapshot = new CartSnapshot(
                Arrays.asList(equivalent));
        check(snapshot.equals(sameSnapshot),
                "Snapshot equality by value");
        check(snapshot.hashCode()
                        == sameSnapshot.hashCode(),
                "Snapshot equality implies same hash");

        CartSnapshot forward = new CartSnapshot(
                Arrays.asList(first, second));
        CartSnapshot reversed = new CartSnapshot(
                Arrays.asList(second, first));
        check(!forward.equals(reversed),
                "This snapshot treats order as significant");

        boolean immutableApi = false;
        try {
            snapshot.lines().add(second);
        } catch (UnsupportedOperationException expected) {
            immutableApi = true;
        }
        check(immutableApi, "Snapshot view is read-only");

        // Ghi nhận chính sách overflow của Money.
        boolean overflowReported = false;
        try {
            Money.ofMinor("USD", Long.MAX_VALUE)
                    .plus(Money.ofMinor("USD", 1L));
        } catch (ArithmeticException expected) {
            overflowReported = true;
        }
        check(overflowReported, "Overflow must be reported");

        System.out.println(
                "PASS: value equality, hashing, snapshots");
    }
}
```

### 10.1. Cách chạy

Nếu đã có JDK và `javac`/`java` trong đường dẫn lệnh:

```bash
javac -encoding UTF-8 ValueObjectEqualityDemo.java
java ValueObjectEqualityDemo
```

Đầu ra dự kiến khi mọi kiểm tra thành công:

```text
PASS: value equality, hashing, snapshots
```

Các test trong `main` dùng input cố định, không đọc clock, random hay database. `System.out.println` chỉ ở lớp thực thi thử nghiệm, không nằm trong `equals`, `hashCode` hay các phép biến đổi giá trị.

### 10.2. Những gì chương trình đã kiểm chứng

**SKU canonical:** `Sku.of(" ab-12 ")` và `Sku.of("AB-12")` có cùng trường `canonical`. Không yêu cầu chúng là **cùng đối tượng** (`==` false).

**Money có chiều kích tiền tệ:** `Money.ofMinor("USD",150)` và `Money.ofMinor("EUR",150)` khác nhau; `plus` từ chối cộng khác currency.

**Equality cấu thành:** `CartLine.equals` gọi equality của `Sku` và `Money`, đồng thời so sánh `quantity`. Đổi một thành phần làm đổi giá trị theo hợp đồng.

**Giữ thứ tự:** `CartSnapshot.equals` dựa trên `List.equals`, nên bản chứa `[first,second]` khác bản `[second,first]`. Đây là **quyết định thiết kế**, không phải thuộc tính mặc định của mọi giỏ hàng.

**Defensive copy:** `CartSnapshot` tạo danh sách riêng và phần tử `CartLine` bất biến, nên việc thêm `second` vào danh sách nguồn sau đó không thay đổi snapshot.

**Overflow rõ:** `Math.addExact`/`Math.multiplyExact` ném exception khi phép tính vượt `long`; không lặng lẽ tạo số âm hoặc kết quả sai.

### 10.3. Vì sao constructor `CartSnapshot` đi qua từng phần tử?

Mục đích là **không nhận phần tử null** và tạo bản copy có chủ đích. `Objects.requireNonNull(source)` chỉ kiểm tra chính List, không kiểm tra từng phần tử. Nếu null là giá trị hợp lệ trong một domain khác, quy tắc validation phải đổi tương ứng.

### 10.4. Giới hạn của snapshot mẫu

Constructor không thể tự làm một `ArrayList` bị một thread khác sửa **đồng thời** trở thành nguồn có snapshot nguyên tử. Nguồn phải được cung cấp theo hợp đồng sở hữu/đồng bộ phù hợp. Bản copy **sau khi tạo thành công** có trạng thái cố định vì các `CartLine` bên trong bất biến.

### 10.5. Giới hạn của Money mẫu

Đây là một mô hình dạy học chủ ý đơn giản:

- `Money` chỉ biểu diễn lượng **không âm**; refund hoặc khoản nợ có thể cần kiểu hoặc luật riêng.
- Không tự quy đổi giữa các currency.
- Không dùng `double`.
- `minorUnits` theo độ chính xác đơn vị nhỏ nhất đã chọn cho currency; muốn hỗ trợ độ chính xác kế toán khác cần hợp đồng số học khác.
- `Currency.getInstance` nhận biết mã tiền tệ theo dữ liệu JDK hiện hành; nếu miền giá trị phải hỗ trợ token/đơn vị không phải ISO, cần một kiểu currency riêng.
- `toString` chỉ để debug, không thay thế format tiền theo `Locale` và quy định hiển thị.

Không nên sao chép nguyên mẫu này làm thư viện thanh toán production mà chưa đánh giá tiền tệ, giao dịch, làm tròn và luật thuế riêng.

## 11. Quy luật của equality khi ghép các value object

Nếu `Sku` và `Money` đều có equality hợp lệ, ta có thể tạo `CartLine` với quy tắc:

\[
\operatorname{CartLine}(s_1,q_1,p_1)
=
\operatorname{CartLine}(s_2,q_2,p_2)
\]

khi và chỉ khi:

\[
(s_1=s_2)\land(q_1=q_2)\land(p_1=p_2).
\]

Đây là một phép so sánh **thành phần** (*structural value equality*) theo **những trường được domain chọn**.

### 11.1. Một field không tham gia equality sẽ thay đổi ý nghĩa

Giả sử thêm `String displayLabel` vào `CartLine` chỉ để hiện giao diện. Nếu hai dòng có cùng sku/quantity/price nhưng label được dịch khác nhau, có nên xem chúng là **một giá trị**?

Hai hướng đều có thể có lý:

- Nếu label là **metadata hiển thị**, không tham gia equality của giá trị đặt mua.
- Nếu snapshot phải bảo đảm **nội dung đã trình bày cho khách**, label có thể là một phần giá trị snapshot, hoặc là kiểu `RenderedCartLine` khác.

Hỏi “field mới có nên vào `equals` không?” chính là hỏi **hợp đồng giá trị có đổi không**.

### 11.2. Khóa kỹ thuật không nên tự động vào value equality

Một `generatedDebugId`, `cachedHash` hoặc thời điểm tạo object phục vụ observability thường không thuộc giá trị nghiệp vụ. Nếu dùng những field đó trong `equals`, hai kết quả tính thuần khiết tương đương có thể thành “khác nhau” vì metadata kỹ thuật.

### 11.3. Immutable value có thể được thay bằng instance khác

```java
Sku a = Sku.of("ab-12");
Sku b = Sku.of("AB-12");

CartLine x = new CartLine(a, 2, Money.ofMinor("USD",150));
CartLine y = new CartLine(b, 2, Money.ofMinor("USD",150));

System.out.println(x.equals(y)); // true.
```

Đoạn này dùng các kiểu lồng của `ValueObjectEqualityDemo`, nên nếu viết code bên ngoài class cần thêm tên lớp hoặc thay phạm vi truy cập tương ứng. Điều được nhấn mạnh là **tính thay thế theo giá trị**, không phải identity.

## 12. Thứ tự có phải là một phần giá trị không?

Hình thức container quyết định một phần semantics, nhưng domain vẫn phải chọn:

```text
List[A, B]  != List[B, A]  (theo List.equals)
Set{A, B}  == Set{B, A}   (theo Set.equals)
```

### 12.1. Khi danh sách có thứ tự

Một **danh sách bước phê duyệt**, **chuỗi thao tác định tuyến** hoặc **dòng sản phẩm hiển thị theo thứ tự** có thể xem thứ tự là một phần ý nghĩa. `CartSnapshot` trong chương trình mẫu đi theo hướng này.

```java
java.util.List<String> a =
        java.util.Arrays.asList("A", "B");
java.util.List<String> b =
        java.util.Arrays.asList("B", "A");

System.out.println(a.equals(b)); // false.
```

### 12.2. Khi thứ tự không quan trọng

Một tập **quyền đã cấp** có thể không quan tâm thứ tự:

```java
java.util.Set<String> a = new java.util.HashSet<>(
        java.util.Arrays.asList("READ", "WRITE"));
java.util.Set<String> b = new java.util.HashSet<>(
        java.util.Arrays.asList("WRITE", "READ"));

System.out.println(a.equals(b)); // true.
```

Nhưng `Set` cũng **loại trùng**. Nếu domain cần **đa tập** (*multiset*, đếm số lần xuất hiện) nhưng không quan tâm thứ tự, dùng `Set` làm mất thông tin. Có thể cần `Map<Item,Integer>` hoặc kiểu multiset với equality đúng theo số lượng.

### 12.3. Map equality

`Map.equals` so sánh **các mapping key → value** theo equality của key và value, không dựa trên thứ tự lặp lại của entry:

```java
java.util.Map<String, Integer> a =
        new java.util.HashMap<>();
a.put("A", 1);
a.put("B", 2);

java.util.Map<String, Integer> b =
        new java.util.LinkedHashMap<>();
b.put("B", 2);
b.put("A", 1);

System.out.println(a.equals(b)); // true.
```

**Lưu ý:** không nên dùng Map chứa key mutable như thành phần của một value object nếu key có thể bị sửa sau khi chèn.

### 12.4. Equality của container phụ thuộc equality của phần tử

Nếu `Product` là entity và `Product.equals` chưa được định nghĩa theo ý định, thì `List<Product>.equals` có thể so sánh theo identity, không theo dữ liệu nhìn thấy. Copy một List không làm cho **equality của phần tử** tự chuyển thành value semantics.

## 13. Bẫy `BigDecimal.equals` và `compareTo`

Trong Java, `BigDecimal` là kiểu bất biến thường dùng cho số thập phân chính xác. Nhưng cần hiểu hai phép so sánh **không có cùng ngữ nghĩa**:

```java
java.math.BigDecimal a =
        new java.math.BigDecimal("1.0");
java.math.BigDecimal b =
        new java.math.BigDecimal("1.00");

System.out.println(a.compareTo(b) == 0); // true.
System.out.println(a.equals(b));         // false.
```

`compareTo` so sánh **giá trị số học**; `equals` còn xét **scale**, nên `1.0` và `1.00` không bằng nhau theo `BigDecimal.equals`.

### 13.1. Tác động tới `HashSet` và `TreeSet`

```java
java.util.Set<java.math.BigDecimal> byEquals =
        new java.util.HashSet<>();
byEquals.add(new java.math.BigDecimal("1.0"));
byEquals.add(new java.math.BigDecimal("1.00"));
System.out.println(byEquals.size()); // 2.

java.util.Set<java.math.BigDecimal> byOrder =
        new java.util.TreeSet<>();
byOrder.add(new java.math.BigDecimal("1.0"));
byOrder.add(new java.math.BigDecimal("1.00"));
System.out.println(byOrder.size()); // 1.
```

`HashSet` dựa trên `equals/hashCode`; `TreeSet` dùng **thứ tự tự nhiên hoặc comparator** để quyết định hai phần tử có trùng khóa sắp xếp không. Vì `BigDecimal.compareTo` không nhất quán với `equals`, hai loại Set có thể cho **số phần tử khác**.

### 13.2. Khi nào chọn chuẩn hóa scale?

Giả sử miền nghiệp vụ xác định giá USD trong một API phải có **đúng hai chữ số thập phân**, và `1.0`/`1.00` là **cùng giá trị**. Factory có thể dùng:

```java
static java.math.BigDecimal usdAmount(
        java.math.BigDecimal raw
) {
    return java.util.Objects.requireNonNull(raw)
            .setScale(
                    2,
                    java.math.RoundingMode.UNNECESSARY
            );
}
```

`setScale(2, UNNECESSARY)`:

- Chuyển `1.0` thành `1.00`.
- Giữ `1.00` là `1.00`.
- Báo lỗi nếu input đòi làm tròn để còn hai chữ số, ví dụ `1.234`.

Sau chuẩn hóa, phép so sánh `BigDecimal.equals` của các giá trị trong miền **có cùng scale** phù hợp hơn với kỳ vọng số học.

### 13.3. Không tự chọn scale 2 cho mọi loại tiền

JPY và một số currency không sử dụng hai chữ số thập phân theo quy ước đơn vị nhỏ nhất. Những ứng dụng cần precision đặc biệt, tỷ giá hoặc thuế nhiều tầng cũng có chính sách khác. Tốt hơn là để **kiểu Money hoặc CurrencyPolicy** quản lý scale, làm tròn và phạm vi giá trị; không trải các lời gọi `setScale(2)` rải rác.

### 13.4. `stripTrailingZeros` cũng cần hợp đồng

`stripTrailingZeros()` có thể giúp canonical hóa theo giá trị số học, nhưng kết quả có thể có **scale âm** và cách hiển thị dạng khoa học (ví dụ các số tròn lớn). Nếu cần format hay serialize cố định, việc bỏ hết số 0 không phải luôn là đại diện mong muốn.

**Nguyên tắc:** Khi value equality phải theo “giá trị số” nhưng object chuẩn so sánh khác, ta nên **quyết định một canonical representation có kiểm soát**, không vá `equals` mà bỏ quên `hashCode`.

## 14. Vì sao không dùng so sánh sai số trong `equals` của số thực?

Một số thuật toán gần đúng làm việc với `double` hoặc `float`. Người viết có thể đề xuất:

```java
static boolean approximatelyEqual(double x, double y) {
    return Math.abs(x - y) < 0.1;
}
```

Đây là một **phép kiểm tra gần đúng cho một mục đích tính toán**, không nên dùng làm `equals` của object key.

### 14.1. Phản ví dụ phá tính bắc cầu

Với các giá trị:

```text
a = 0.00
b = 0.09
c = 0.18
tolerance = 0.10
```

Ta có:

\[
|a-b|<0.1,\qquad |b-c|<0.1,
\]

nhưng:

\[
|a-c|=0.18\not<0.1.
\]

Kết luận:

```text
a ≈ b
b ≈ c
a không ≈ c
```

Nếu coi `≈` là `equals`, tính **bắc cầu** bị vi phạm. Hash code cũng rất khó nhất quán cho mọi cặp “gần nhau” theo ngưỡng.

### 14.2. Tolerance là predicate theo ngữ cảnh

Thay vì định nghĩa:

```java
@Override
public boolean equals(Object other) {
    // Phản ví dụ: abs(x - other.x) < epsilon
}
```

hãy dùng một hàm có tên:

```java
static boolean isWithinTolerance(
        double actual, double expected, double epsilon
) {
    if (!Double.isFinite(actual)
            || !Double.isFinite(expected)
            || !Double.isFinite(epsilon)
            || epsilon < 0.0) {
        throw new IllegalArgumentException(
                "Non-finite value or invalid epsilon");
    }
    return Math.abs(actual - expected) <= epsilon;
}
```

Hàm trên dùng để **so sánh xấp xỉ có chủ đích** trên các giá trị hữu hạn, với `epsilon` hữu hạn và không âm. Kể cả với điều kiện này, nó vẫn không phải quan hệ tương đương vì thiếu tính bắc cầu. Đây là lý do một hàm so sánh gần đúng cần **hợp đồng số học riêng**, không biến thành equality mặc định.

### 14.3. `NaN` và `-0.0` cần xử lý riêng

`double` có các trường hợp đặc biệt:

- Theo phép `==` số học, `Double.NaN == Double.NaN` là false.
- `Double.valueOf(Double.NaN).equals(Double.valueOf(Double.NaN))` là true theo hợp đồng wrapper Java.
- `+0.0 == -0.0` là true theo phép `==` số học.
- `Double.valueOf(+0.0).equals(Double.valueOf(-0.0))` là false.

Nếu một value object chứa `double`, nên cân nhắc cách `Double.compare` hoặc các phương thức wrapper phù hợp thay vì một phép so sánh không rõ với NaN/signed zero. Với tiền, **không nên dùng `double` làm kiểu số tiền chỉ để tránh thiết kế quy tắc làm tròn**.

### 14.4. Định lượng thành giá trị rời rạc nếu nghiệp vụ cần khóa

Nếu domain thật sự quy định mọi chiều dài được lưu theo **milimét nguyên**, có thể chuẩn hóa/định lượng input ở boundary, rồi lưu `long millimeters` và dùng equality nguyên. Nhưng việc **làm tròn từ số thực** phải được quy định rõ; hai số gần nhau không nhất thiết cùng bucket, và các phép đo nhiễu phải được xử lý theo domain.

## 15. Mảng và mutable value: khi nào dùng `Arrays.equals`?

Java array không có value equality mặc định như `List`.

```java
byte[] a = new byte[] {1, 2, 3};
byte[] b = new byte[] {1, 2, 3};

System.out.println(a.equals(b));                // false.
System.out.println(java.util.Arrays.equals(a,b)); // true.
```

`a.equals(b)` dùng `Object.equals` của array, về cơ bản kiểm tra cùng tham chiếu. Nếu một value object chứa array, muốn so sánh theo nội dung thì cần:

```java
java.util.Arrays.equals(bytesA, bytesB);
java.util.Arrays.hashCode(bytesA);
```

Với mảng lồng nhau, có thể dùng `Arrays.deepEquals`/`deepHashCode` theo cấu trúc và kiểu thành phần thích hợp.

### 15.1. Array là mutable: so sánh nội dung chưa đủ

```java
final class BytesValue {
    private final byte[] bytes;

    BytesValue(byte[] input) {
        this.bytes = java.util.Objects.requireNonNull(
                input, "input").clone();
    }

    byte[] bytes() {
        return bytes.clone();
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof BytesValue)) return false;
        return java.util.Arrays.equals(
                bytes, ((BytesValue) other).bytes);
    }

    @Override
    public int hashCode() {
        return java.util.Arrays.hashCode(bytes);
    }
}
```

Constructor **clone input** và getter **clone output**. Nếu getter trả array nội bộ trực tiếp, caller có thể sửa nó sau khi object được chèn vào Set và phá tính ổn định của equality/hash.

### 15.2. Nội dung bí mật cần cân nhắc bảo mật riêng

Không nên mặc định đưa mật khẩu, token hoặc khóa bí mật vào `toString`/`hashCode` để debug. Mã hóa, xóa vùng nhớ, so sánh thời gian cố định và quản lý secret đòi thiết kế bảo mật riêng; một value object thông thường không tự bảo đảm những tính chất ấy.

### 15.3. Mảng trong Java record

Nếu dùng `record DocumentId(byte[] bytes)` ở Java mới, equals được sinh tự động cho thành phần array **không biến array thành value equality theo nội dung**, và array vẫn mutable. Cần định nghĩa lại hoặc chọn representation bất biến có equality phù hợp.

## 16. Kế thừa và vấn đề đối xứng của `equals`

Một sai lầm nổi tiếng: lớp con bổ sung field tham gia equality nhưng lớp cha xem mọi subtype là cùng loại điểm.

```java
class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof Point)) return false;
        Point that = (Point) other;
        return x == that.x && y == that.y;
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(x, y);
    }
}

class ColoredPoint extends Point {
    final String color;

    ColoredPoint(int x, int y, String color) {
        super(x, y);
        this.color = color;
    }

    @Override
    public boolean equals(Object other) {
        if (!(other instanceof ColoredPoint)) {
            return false;
        }
        ColoredPoint that = (ColoredPoint) other;
        return super.equals(that)
                && java.util.Objects.equals(color, that.color);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(x, y, color);
    }
}
```

Khi đó:

```java
Point p = new Point(1, 2);
ColoredPoint red = new ColoredPoint(1, 2, "red");

System.out.println(p.equals(red));   // true.
System.out.println(red.equals(p));   // false.
```

**Tính đối xứng đã bị phá.** Ngoài ra hai object mà `p.equals(red)` trả true có thể có hash khác nhau, phá luôn hợp đồng hash.

### 16.1. Vì sao đây không chỉ là bug điều kiện `instanceof`?

Ta có một xung đột ngữ nghĩa:

- `Point` muốn so sánh chỉ `(x,y)`, bỏ qua màu của subtype.
- `ColoredPoint` muốn màu là một phần giá trị.

Việc thay một phép kiểm tra class có thể chữa một số luật nhưng làm đổi kỳ vọng khác. Trong domain, vấn đề là **đã cho kế thừa một kiểu có value equality rồi cố thêm thành phần giá trị ở subtype**.

### 16.2. Hướng an toàn: final value type và composition

```java
final class PointValue {
    final int x;
    final int y;

    PointValue(int x, int y) {
        this.x = x;
        this.y = y;
    }
    // equals/hashCode theo x và y.
}

final class ColoredPointValue {
    final PointValue point;
    final String color;

    ColoredPointValue(PointValue point, String color) {
        this.point = java.util.Objects.requireNonNull(point);
        this.color = java.util.Objects.requireNonNull(color);
    }
    // equals/hashCode theo point và color.
}
```

Khi mỗi value object là **final**, tập field và cách so sánh có thể được đóng rõ hơn. `ColoredPointValue` **chứa** `PointValue`, không cố định nghĩa một subtype vừa “bằng Point” vừa “có thêm màu”.

### 16.3. `getClass` và `instanceof`

- `getClass() == other.getClass()` so sánh đúng runtime class; loại subclass khỏi equality.
- `instanceof` chấp nhận subclass ở cấp type; có thể hợp lý với kiểu final hoặc inheritance design cụ thể.

Không có một lựa chọn chung đúng cho mọi hierarchy. Với **value object mới**, cân nhắc dùng `final` và composition để tránh bài toán đối xứng/bắc cầu. Với ORM entity/proxy, càng phải đọc hợp đồng framework; đừng áp dụng `getClass` hoặc `instanceof` máy móc.

## 17. Java `record`: thuận tiện nhưng không thay thế thiết kế ngữ nghĩa

Từ Java 16, `record` là tính năng chính thức giúp định nghĩa kiểu chứa dữ liệu ngắn hơn; Java 17 thường được dùng làm baseline thực tế:

```java
// Java 16+ (không phải Java 8).
record MoneyCode(String currencyCode, long minorUnits) {
    MoneyCode {
        java.util.Objects.requireNonNull(currencyCode);
        if (minorUnits < 0L) {
            throw new IllegalArgumentException("Negative amount");
        }
    }
}
```

Java tạo accessors, `equals`, `hashCode` và `toString` dựa trên các thành phần của record. Nhưng có những điều **không được tự động bảo đảm**:

1. `currencyCode` không tự được trim/uppercase/validate theo miền tiền tệ.
2. Hai kiểu record khác nhau vẫn là hai kiểu khác nhau dù cùng field.
3. Một thành phần `List` hoặc array vẫn có thể là mutable.
4. Quy tắc bằng nhau được sinh theo **thành phần record**, không tự biết business muốn so sánh những trường nào.
5. Nếu value có một canonical representation bắt buộc, constructor/factory vẫn phải đảm nhiệm nó.

### 17.1. `record` và mảng

```java
record RawBytes(byte[] data) {}
```

Hai record chứa **hai array khác nhau nhưng có cùng nội dung** có thể không bằng nhau vì equality mặc định của array là identity. Hơn nữa array có thể được sửa từ bên ngoài; đây không phải một immutable value object hoàn chỉnh.

### 17.2. `record` và các giá trị BigDecimal

```java
record DecimalAmount(java.math.BigDecimal value) {}
```

Hai `DecimalAmount(new BigDecimal("1.0"))` và `DecimalAmount(new BigDecimal("1.00"))` không tự động bằng nhau, do equality của thành phần `BigDecimal`. Cần chuẩn hóa scale hoặc thiết kế quy tắc khác nếu domain muốn đồng nhất chúng.

### 17.3. Java 8 vẫn làm được value object

Như chương trình `ValueObjectEqualityDemo`, Java 8 dùng `final class`, `private final`, factory, validation và ghi đè `equals/hashCode` thủ công. `record` giảm boilerplate khi phù hợp, nhưng **không phải điều kiện cần để có dữ liệu bất biến hoặc giá trị thuần khiết**.

## 18. Equality trong Stream, `distinct`, `groupingBy` và `toMap`

Trong mô hình lập trình hàm của Java, collection và Stream áp dụng rất nhiều phép biến đổi dựa trên **quy tắc bằng nhau của phần tử**. Một `Sku.equals` sai có thể làm lỗi cả pipeline dù các lambda `map` và `filter` đều thuần khiết.

### 18.1. `distinct` dùng value equality

```java
java.util.List<Sku> input = java.util.Arrays.asList(
        Sku.of(" ab-12 "),
        Sku.of("AB-12"),
        Sku.of("CD-07")
);

java.util.List<Sku> unique = input.stream()
        .distinct()
        .collect(java.util.stream.Collectors.toList());

System.out.println(unique.size()); // 2.
```

`Sku` ở đây là kiểu đã định nghĩa trong chương trình mẫu. Với ordered sequential Stream, `distinct` giữ **lần xuất hiện đầu tiên** của mỗi giá trị tương đương. Nhưng `distinct` là thao tác có trạng thái: cần ghi nhớ những giá trị đã thấy, nên có thể tốn bộ nhớ tỷ lệ với số giá trị phân biệt.

Nếu `Sku` không ghi đè `equals/hashCode` hoặc hai phương thức dùng hai quy tắc khác nhau, pipeline có thể giữ trùng SKU hoặc hành xử không đúng ý định.

### 18.2. Grouping theo key giá trị

```java
java.util.List<Sku> input = java.util.Arrays.asList(
        Sku.of(" ab-12 "),
        Sku.of("AB-12"),
        Sku.of("CD-07")
);

java.util.Map<Sku, Long> counts = input.stream()
        .collect(java.util.stream.Collectors.groupingBy(
                sku -> sku,
                java.util.stream.Collectors.counting()
        ));

// counts chứa 2 khóa:
// AB-12 -> 2; CD-07 -> 1.
```

`groupingBy` dùng các key của Map theo luật `equals/hashCode` của chúng. Nếu chính sách SKU thay đổi từ case-sensitive sang case-insensitive, **số nhóm có thể thay đổi**. Việc sửa value equality vì vậy có thể là thay đổi nghiệp vụ cần migration và test.

### 18.3. `Collectors.toMap` và khóa trùng

Giả sử có các entry mang SKU cùng giá trị:

```java
java.util.List<Sku> skus = java.util.Arrays.asList(
        Sku.of("ab-12"),
        Sku.of("AB-12")
);

// Nếu không có merge function, collectors.toMap
// sẽ ném IllegalStateException khi gặp khóa trùng.
// skus.stream().collect(
//     Collectors.toMap(s -> s, Sku::code));
```

Một cách có chính sách gộp tường minh:

```java
java.util.Map<Sku, String> bySku = skus.stream()
        .collect(java.util.stream.Collectors.toMap(
                s -> s,
                Sku::code,
                (first, second) -> first
        ));
```

Merge function trên chọn giá trị đầu theo thứ tự gặp trong một số ngữ cảnh. Nếu xử lý song song hoặc nghiệp vụ không cho phép mất dữ liệu, cần xét **tính kết hợp của phép gộp, encounter order và quy tắc duplicate**. Không biến việc “một Map chỉ có một key” thành lý do tự động bỏ bản ghi thứ hai mà không biết nó có ý nghĩa gì.

### 18.4. `Set` loại trùng theo giá trị, không theo ID do người viết tưởng tượng

Nếu hai `CartLine` có cùng SKU nhưng khác `quantity` hoặc `unitPrice`, chúng **không bằng nhau** trong chương trình mẫu. Đưa chúng vào `HashSet<CartLine>` không tạo quy tắc “một SKU chỉ xuất hiện một lần”; Set sẽ giữ cả hai.

Nếu yêu cầu là “mỗi SKU có một dòng”, cần một bước **grouping theo `Sku`** và định nghĩa cách gộp số lượng/giá; đó là một quy tắc nghiệp vụ **khác với CartLine equality**.

## 19. Dùng value object làm khóa cache và cấu trúc băm

Một lợi ích của value object bất biến là có thể dùng làm **khóa rõ nghĩa**:

```java
java.util.Map<Money, String> labels =
        new java.util.HashMap<>();

labels.put(Money.ofMinor("USD", 150L), "One dollar fifty");

System.out.println(labels.get(
        Money.ofMinor("usd", 150L)));
// "One dollar fifty".
```

Hai object khác nhau nhưng cùng giá trị sẽ tìm được cùng entry, vì `equals/hashCode` tương thích.

### 19.1. Cache key phải chứa toàn bộ thông tin ảnh hưởng kết quả

Giả sử một báo giá phụ thuộc:

\[
\operatorname{price}:
(\mathrm{Sku},\mathrm{PolicyVersion},\mathrm{Currency})
\rightarrow\mathrm{Money}.
\]

Nếu cache chỉ theo `Sku`, thay đổi version chính sách hoặc currency có thể làm cache trả giá cũ/sai. Một value object `PriceKey(sku,version,currency)` giúp gom các thông tin **thực sự quyết định kết quả**.

### 19.2. Một key bất biến không làm dữ liệu cache tự mới

Dù `PriceKey` hoàn toàn bất biến và `equals` hoàn hảo, cache vẫn cần chính sách:

- Khi nào invalidation?
- Cache theo version hay TTL?
- Có chia sẻ giá giữa tenant không?
- Có cho phép stale hay không?
- Trong race cập nhật, caller đọc kết quả nào?

**Equality giải quyết “cùng key hay không”, không giải quyết freshness của giá trị**.

### 19.3. Mối liên hệ với referential transparency

Nếu `calculate(a)` là pure function, cùng input value cho cùng output value, memoization theo **đầu vào đầy đủ** có thể hợp lệ về ngữ nghĩa. Nếu hàm bí mật đọc đồng hồ, database hoặc mutable config, một key thiếu các input ẩn khiến “cùng khóa” chưa chắc nghĩa là “cùng kết quả”.

Value object giúp ghi rõ đầu vào, nhưng không tự biến một hàm có I/O thành pure.

### 19.4. Không cache `hashCode` khi chưa cần thiết

Với value object nhỏ, tính hash từ vài trường thường đủ nhanh. Có thể cache hash nếu profiler chỉ ra chi phí đáng kể, nhưng phải bảo đảm:

- Các thành phần hash **không thể thay đổi**.
- Cơ chế lazy cache không gây vấn đề visibility hay data race theo hợp đồng.
- Giá trị hash bằng 0 được xử lý đúng nếu dùng 0 làm sentinel “chưa tính”.

Không nên đưa một trường `cachedHash` mutable vào `equals` như một phần giá trị nghiệp vụ.

## 20. Immutable object không có nghĩa mọi thao tác dùng nó thread-safe

Một `Sku` hoặc `Money` bất biến có thể được chia sẻ giữa nhiều luồng để **đọc giá trị** mà không cần phối hợp để bảo vệ các field ấy, khi object đã được **công bố an toàn** theo Java Memory Model.

Nhưng điều đó không làm các thành phần bên ngoài tự thread-safe:

```java
Money amount = Money.ofMinor("USD", 150L);

// amount bất biến; nhưng map dưới đây là HashMap mutable.
java.util.Map<Sku, Money> prices =
        new java.util.HashMap<>();

// Nhiều luồng cùng put/get mà không có giao thức
// đồng bộ phù hợp vẫn là một vấn đề concurrency.
```

### 20.1. Phân biệt bất biến của phần tử và bất biến của collection

- `List<Money>` có thể thay đổi **số lượng/thứ tự phần tử** dù mỗi Money bất biến.
- `Collections.unmodifiableList(source)` chỉ là view, vẫn có thể thấy nguồn đổi.
- `Collections.unmodifiableList(new ArrayList<>(source))` chụp cấu trúc khi copy đúng điều kiện, với các Money bất biến.
- `ConcurrentHashMap<Sku, Money>` hỗ trợ các thao tác concurrent theo hợp đồng riêng, nhưng việc duyệt nó không tự thành **snapshot toàn cục tại một thời điểm**.

### 20.2. Safe publication của object value

`final` fields giúp quy tắc công bố an toàn trong Java, với điều kiện object được xây đúng và không để `this` thoát ra trước khi constructor hoàn tất. Trong mô hình lồng `static final` của chương trình mẫu, các object chỉ được trả ra **sau khi khởi tạo xong**.

**Không dùng constructor để đăng ký object vào một global listener** trước khi gán hết field; việc làm rò `this` có thể phá kỳ vọng về initialization safety.

### 20.3. Bất biến còn giúp làm việc với parallel Stream

```java
long count = skus.parallelStream()
        .filter(sku -> sku.code().startsWith("AB"))
        .count();
```

Predicate chỉ đọc `Sku` bất biến. Điều đó làm callback **stateless và non-interfering** hơn, nhưng vẫn phải bảo đảm **nguồn không bị sửa đồng thời**, và các phép giảm/collector song song có hợp đồng phù hợp.

Parallel không tự nhanh hơn, không tự tiết kiệm bộ nhớ và không tự quản lý tác dụng phụ I/O.

### 20.4. Mutable builder chỉ nên có một chủ sở hữu rõ

Một builder có thể được sửa trong lúc dựng value object; sau khi `build`, nên trả một **bản sao bất biến**. Nếu builder tiếp tục giữ và sửa cùng một `List` mà sản phẩm đã trả ra tham chiếu tới, object “immutable” sẽ bị đổi gián tiếp.

## 21. Functional update: thay đổi giá trị bằng cách tạo giá trị mới

Trong FP, khi “đổi” một dữ liệu bất biến, ta không sửa instance cũ, mà tạo một **giá trị mới**:

\[
\operatorname{update}:\mathrm{Value}\times\mathrm{Change}
\rightarrow\mathrm{Value'}.
\]

Ví dụ số lượng giỏ hàng:

```java
static CartLine withQuantity(
        CartLine line, int newQuantity
) {
    return new CartLine(
            line.sku(), newQuantity, line.unitPrice());
}
```

Với `CartLine` bất biến, nếu `line` có quantity 2 và `newQuantity` là 3, phép tạo mới không làm đổi `line`:

```java
CartLine original = new CartLine(
        Sku.of("AB-12"), 2, Money.ofMinor("USD", 150));
CartLine changed = withQuantity(original, 3);

System.out.println(original.quantity()); // 2.
System.out.println(changed.quantity());  // 3.
```

### 21.1. Tạo mới không có nghĩa mọi object bên trong đều phải copy sâu

Nếu `Sku` và `Money` đều bất biến, `changed` có thể **chia sẻ tham chiếu** đến cùng các value object ấy với `original` mà không sợ nội dung của chúng đổi. Đó là một dạng **structural sharing** rất đơn giản.

### 21.2. Copy-on-write với List

```java
static CartSnapshot append(
        CartSnapshot source, CartLine next
) {
    java.util.List<CartLine> copy =
            new java.util.ArrayList<>(source.lines());
    copy.add(next);
    return new CartSnapshot(copy);
}
```

Hàm trên tạo một danh sách mới, sau đó `CartSnapshot` lại copy khi khởi tạo để bảo vệ sở hữu. Nó **rõ nghĩa nhưng có thêm cấp phát**, phù hợp ví dụ nhỏ; trong hệ thống có dữ liệu lớn, có thể tối ưu builder/ownership hoặc dùng persistent collections, miễn giữ bất biến.

### 21.3. Persistent data structure

Một **persistent collection** giữ được các phiên bản cũ sau cập nhật và thường dùng **structural sharing** giữa các phiên bản, thay vì copy lại toàn bộ cây dữ liệu. Cấu trúc như persistent vector/map cần thuật toán riêng; Java `ArrayList` thông thường **không tự là persistent vector**.

Lựa chọn phụ thuộc:

- Số lượng cập nhật/đọc.
- Kích thước dữ liệu.
- Nhu cầu giữ history/undo.
- Áp lực GC và memory.
- Thư viện được phép dùng và mô hình concurrency.

**Bất biến là đặc tính ngữ nghĩa; cách hiện thực có thể là full copy hoặc structural sharing.**

## 22. Serializing, deserializing và thay đổi luật equality theo phiên bản

Khi dữ liệu đi qua JSON, database, message queue hoặc cache phân tán, ta có thể tái tạo **instance mới** cho cùng giá trị:

```text
Instance A -> JSON -> Instance B

A != B (tham chiếu)
A.equals(B) == true nếu cùng value semantics
```

### 22.1. Khi đọc dữ liệu vào, áp dụng lại invariant

Nếu constructor của `Sku` kiểm tra canonical code, nhưng framework deserialize trực tiếp vào field làm **bỏ qua validation**, ta có thể có instance vi phạm luật miền. Thiết kế adapter nên đưa dữ liệu từ DTO vào **factory hợp lệ** như `Sku.of(raw)`.

### 22.2. Thay đổi canonicalization có thể đổi danh tính khóa

Giả sử hệ thống đầu tiên phân biệt chữ hoa/thường, lưu `"ab-12"` và `"AB-12"` là hai mã. Một phiên bản mới đổi thành case-insensitive. Hai mã trước đây khác nhau **bị gộp thành một** theo equality mới. Điều này có thể ảnh hưởng:

- Unique constraint trong database.
- Map key/cache đã lưu.
- Các reference từ order hoặc lịch sử.
- Tính nhất quán giữa service cũ và mới.
- Quy tắc migration/dedup khi đổi schema.

Không nên thay equality/canonicalization trong một release mà không đánh giá **tác động tới dữ liệu đã tồn tại**.

### 22.3. `hashCode` không phải khóa lưu trữ bền vững

`hashCode` có collision và không được thiết kế như một định danh duy nhất, ổn định giữa mọi bản triển khai/JVM/schema. Không nên lưu một số hash 32-bit rồi dùng nó làm **ID duy nhất** của khách hàng, giao dịch hoặc một giá trị quan trọng.

Nếu cần persistent key, lưu **canonical value** hoặc một định danh được thiết kế riêng, kèm version khi cần.

### 22.4. Tính bằng nhau của snapshot có thể cần version

Hai `PriceSnapshot` cùng số tiền nhưng từ **hai phiên bản chính sách** có nên được xem là cùng giá trị không? Tùy hợp đồng:

- Nếu snapshot chỉ biểu diễn **giá trị tiền tại một thời điểm**, có thể chỉ so sánh Money.
- Nếu nó còn biểu diễn **nguồn gốc và giá trị audit**, version là thành phần của snapshot equality.

Có thể tạo **hai kiểu khác nhau** (ví dụ `Money` và `QuotedPrice`) thay vì nhồi cả hai ý nghĩa vào một `equals` mơ hồ.

## 23. Chi phí thực thi: thiết kế đúng trước, benchmark sau

Value object thường tạo nhiều instance nhỏ. Tuy nhiên, không nên tự suy:

- “Mọi immutable object đều chậm”.
- “Record luôn nhanh hơn class”.
- “Tự viết hash thủ công luôn tốt hơn Objects.hash”.
- “Một field cachedHash luôn tăng hiệu năng”.

JVM có JIT, escape analysis, GC và các chiến lược tối ưu theo workload. Đánh giá thực tế cần dữ liệu:

| Hạng mục đo | Điều cần hiểu |
|---|---|
| Allocation bytes/op | Có tạo quá nhiều wrapper/temporary object không? |
| Thời gian `equals` | Mỗi lần so sánh có duyệt List/array lớn không? |
| Chi phí `hashCode` | Key phức hợp/hash sâu có tốn CPU không? |
| Phân bố hash | Collision có khiến tra cứu chậm không? |
| Memory retention | Snapshot/version cũ có còn được giữ bởi cache không? |
| GC pause/throughput | Cấp phát nhiều có ảnh hưởng độ trễ không? |
| Độ đúng của key | Cache/Set có còn hoạt động khi dữ liệu thay đổi không? |

### 23.1. Đừng đánh đổi bất biến chỉ để tránh tạo vài object

Sửa một `Money` đang được dùng làm key có thể gây bug khó phát hiện hơn nhiều so với lợi ích tiết kiệm cấp phát. Nếu profiler cho thấy constructor hoặc hash thực sự là nút thắt, hãy cải thiện **representation/algorithm** mà không phá hợp đồng.

### 23.2. Tránh `equals` có I/O

Một implementation kiểu:

```java
@Override
public boolean equals(Object other) {
    // PHẢN VÍ DỤ: gọi repository hoặc HTTP
    // để lấy dữ liệu phục vụ so sánh.
}
```

có thể khiến một thao tác `HashSet.contains` bất ngờ block mạng, timeout hoặc trả khác nhau theo thời gian. Equality của value object nên **dựa trên những giá trị đã có trong object**, không đọc thế giới bên ngoài.

### 23.3. Đánh giá collection theo miền dữ liệu

Một `HashSet` cần hash/equality ổn định; `TreeSet` cần comparator phù hợp; một `List` cần memory theo số phần tử. Nếu chỉ cần **đếm SKU duy nhất**, pipeline `distinct().count()` có thể có chi phí stateful. Nếu cần **giữ toàn bộ phần tử**, danh sách kết quả là chi phí có chủ đích.

Không nên đưa mọi bài toán về một cấu trúc dữ liệu chỉ vì phong cách FP.

## 24. Viết kiểm thử cho hợp đồng equality và immutability

Một bài test chỉ kiểm tra `a.equals(b)` trên một cặp ví dụ chưa chứng minh equality đúng. Cần kiểm tra **cả luật toán học và hành vi collection**.

### 24.1. Ma trận kiểm thử cho `Sku`

| Tình huống | Input | Kỳ vọng |
|---|---|---|
| Cùng instance | `a.equals(a)` | true |
| Chuẩn hóa case/trim | `" ab-12 "`, `"AB-12"` | equals true |
| Mã khác | `"AB-12"`, `"CD-07"` | equals false |
| So với null | `a.equals(null)` | false |
| Đối xứng | `a.equals(b)` và `b.equals(a)` | cùng true |
| Bắc cầu | `a="ab-12"`, `b="AB-12"`, `c=" Ab-12 "` | cả ba cặp bằng nhau |
| Hash bằng nhau | `a.equals(b)` | `hashCode` bằng nhau |
| Hash key lookup | put với `a`, get với `b` | tìm đúng giá trị |
| Invalid input | chuỗi rỗng, ký tự không hợp lệ | factory báo lỗi |
| Bất biến | đã tạo `a` rồi thay biến input gốc | `a.code()` không đổi |

### 24.2. Ma trận kiểm thử cho `Money`

| Tình huống | Input | Kỳ vọng |
|---|---|---|
| Cùng currency và amount | USD 150, USD 150 | equals true |
| Khác currency | USD 150, EUR 150 | equals false |
| Khác amount | USD 150, USD 151 | equals false |
| Amount âm | USD −1 | factory báo lỗi |
| Currency không hợp lệ | mã không được JDK nhận biết | factory báo lỗi |
| Cộng cùng currency | USD 150 + USD 50 | USD 200 |
| Cộng khác currency | USD 150 + EUR 50 | lỗi rõ ràng |
| Tràn cộng | `Long.MAX_VALUE + 1` | `ArithmeticException` |
| Tràn nhân | amount lớn × quantity lớn | `ArithmeticException` |
| Hash key | key USD 150 mới | tìm được entry bằng giá trị |

### 24.3. Kiểm tra luật một cách hệ thống

Một số assert cơ bản:

```java
Sku a = Sku.of(" ab-12 ");
Sku b = Sku.of("AB-12");
Sku c = Sku.of("aB-12");

if (!a.equals(a)) {
    throw new AssertionError("Reflexivity");
}
if (a.equals(b) != b.equals(a)) {
    throw new AssertionError("Symmetry");
}
if (a.equals(b) && b.equals(c) && !a.equals(c)) {
    throw new AssertionError("Transitivity");
}
if (a.equals(b) && a.hashCode() != b.hashCode()) {
    throw new AssertionError("Hash consistency");
}
if (a.equals(null)) {
    throw new AssertionError("Non-null rule");
}
```

Ở đây `Sku` là lớp lồng trong chương trình hoàn chỉnh; snippet có thể đặt trong phạm vi `ValueObjectEqualityDemo` hoặc điều chỉnh tên lớp nếu nằm bên ngoài.

**Đừng chỉ thử ba SKU đều bằng nhau.** Với property-based testing, nên sinh cả những nhóm bằng nhau và không bằng nhau, gồm giá trị biên, để test có khả năng bắt bug.

### 24.4. Lưu ý luật consistency không đồng nghĩa cùng object

`Sku.of("AB-12")` mỗi lần có thể trả instance mới; test nên kiểm tra **giá trị**, không yêu cầu `==` true. Đối tượng có thể được intern/cache như một tối ưu, nhưng caller của value object không nên dựa vào interning nếu API không hứa điều đó.

### 24.5. Kiểm thử defensive copy

```java
List<CartLine> editable = new ArrayList<>();
editable.add(first);

CartSnapshot snapshot = new CartSnapshot(editable);
editable.clear();

if (snapshot.lines().size() != 1) {
    throw new AssertionError("Aliasing from source");
}

boolean blocked = false;
try {
    snapshot.lines().clear();
} catch (UnsupportedOperationException expected) {
    blocked = true;
}
if (!blocked) {
    throw new AssertionError("Mutable result escaped");
}
```

Đây là các biến/kiểu trong phạm vi chương trình ở phần 10; với các phần tử mutable, còn cần test **sửa một phần tử từ bên ngoài**. `CartLine` mẫu là bất biến nên shallow copy đủ cho cấu trúc list.

### 24.6. Kiểm thử kết quả trong Map/Set thật sự hữu ích

Một lỗi `hashCode` chỉ lộ ra khi người gọi dùng `HashMap`. Đừng chỉ so sánh `hashCode` bằng tay; hãy có ca:

```java
Map<Sku, Integer> inventory = new HashMap<>();
inventory.put(Sku.of("ab-12"), 5);

Integer found = inventory.get(Sku.of("AB-12"));
if (!Integer.valueOf(5).equals(found)) {
    throw new AssertionError("Value lookup failed");
}
```

Tương tự với `HashSet.contains`, `Stream.distinct` và `groupingBy` nếu chúng là đường dùng thực tế của hệ thống.

### 24.7. Property-based testing phải biết giới hạn miền

Sinh SKU hợp lệ bằng ký tự ASCII và giới hạn độ dài, sau đó biến đổi **case/trim** rồi kiểm tra canonicalization. Với SKU không hợp lệ, mong đợi lỗi validation; đừng thử tính reflexivity trên object chưa tạo được.

Sinh Money với `minorUnits >= 0` và currency hợp lệ; khi test `plus`/`times`, phân loại **kết quả thành công** với **overflow**. Nếu chỉ muốn kiểm tra tính chất cộng trên miền không tràn, phải giới hạn số tiền sao cho các phép tính có nghĩa trong `long`.

### 24.8. Luật equality cần giữ qua phiên bản build

Khi thay constructor, thêm field hoặc đổi normalize, chạy lại bộ property test và test migration. Đặc biệt với đối tượng làm khóa cache hoặc dữ liệu lưu bền, việc đổi equality có thể gây lỗi chỉ sau khi deploy nhiều phiên bản cùng lúc.

## 25. Quy trình thiết kế một value object từ yêu cầu nghiệp vụ

Một quy trình có thể dùng trong code review:

1. **Đặt tên giá trị.** Nó là Money, SKU, Email, Address, Measurement, Quantity hay một entity mang identity?
2. **Xác định ý nghĩa equality.** Hai giá trị được thay thế cho nhau khi nào? Có chiều kích loại tiền, đơn vị, version hoặc thứ tự không?
3. **Chọn representation.** `long` minor units, `String` canonical, `Instant`, `BigDecimal` theo scale, List/Set hay kiểu miền riêng?
4. **Ghi invariant.** Null, số âm, độ dài, miền mã, quy tắc tràn và giá trị rỗng.
5. **Định nghĩa canonicalization.** Thực hiện trước khi object tồn tại; ghi quy tắc rõ ràng và giới hạn miền.
6. **Đóng quyền sửa.** `final class`, `private final`, không setter; xem toàn bộ đối tượng con và collection.
7. **Chặn aliasing.** Defensive copy input và output mutable; bảo đảm snapshot được thu thập từ nguồn có ownership/đồng bộ phù hợp.
8. **Viết `equals`.** So sánh đúng những trường tạo nghĩa giá trị; giữ phản xạ, đối xứng, bắc cầu.
9. **Viết `hashCode`.** Dùng các thành phần nhất quán với `equals`, không đọc dữ liệu mutable/time/I/O.
10. **Quyết định ordering.** Nếu có `Comparable`/comparator, kiểm tra sự nhất quán với equality khi dùng `TreeSet`/`TreeMap`.
11. **Xét serialize/version.** Tái tạo instance có đi qua validation? Đổi luật normalize có cần migration không?
12. **Viết test.** Các luật equality, hash keys, input lỗi, bất biến qua alias và dùng trong Stream/Set/Map.
13. **Đo nếu cần.** Nếu performance là vấn đề, đo allocation/GC/hash collisions thay vì tự loại bất biến.

### 25.1. Checklist phân biệt value object và entity

| Câu hỏi | Tín hiệu nghiêng về value object | Tín hiệu nghiêng về entity |
|---|---|---|
| Hai instance cùng mọi dữ kiện có thay thế nhau được không? | Có | Không nhất thiết |
| Có danh tính tồn tại qua lần đổi thuộc tính không? | Không | Có |
| Có cần lifecycle và event theo cá thể không? | Thường không | Thường có |
| Có thể tái tạo từ các thành phần giá trị? | Có | Có thể, nhưng identity vẫn là trọng tâm |
| Có hợp lý khi hai bản copy độc lập bằng nhau? | Có | Chỉ khi hợp đồng identity cho phép |
| Ví dụ | Money, Sku, Coordinate, DateRange | Customer, Order, Payment |

Các cột là **tín hiệu thiết kế**, không phải phân loại cứng từ tên class. Ví dụ `Sku` là một **giá trị định danh**, nhưng `CatalogItem` mang SKU đó có thể là entity.

### 25.2. Checklist “hai đối tượng có bằng nhau không?”

Trước khi trả lời, hãy xác nhận:

- Cùng **loại miền dữ liệu** hay hai loại khác nhau?
- Cùng **đơn vị/currency/zone/scale** hay đã có quy tắc chuẩn hóa?
- Có **ID hoặc version** thuộc nghĩa giá trị không?
- Collection có quan tâm **thứ tự** và **số lần xuất hiện** không?
- Những field nào **không mang ý nghĩa** (cache/debug metadata)?
- Có **trạng thái mutable hoặc quan sát môi trường** nào ảnh hưởng so sánh không?
- Quy tắc `equals` có đồng bộ với `hashCode` và comparator không?

### 25.3. Bản phác thiết kế nên ghi ra trước khi code

```text
Tên: Sku
Ngữ nghĩa: mã sản phẩm, không phân biệt hoa/thường ASCII
Representation: canonical String, độ dài 1..20
Factory: Sku.of(raw), trim, validate ASCII, uppercase Locale.ROOT
Equality: cùng canonical String
Hash: canonical String.hashCode
Immutability: final class, private final, không setter
Lỗi: null -> NullPointerException; invalid -> IllegalArgumentException
Sử dụng: HashMap key, Grouping, Stream.distinct
Test: symmetry, transitivity, canonical variants, invalid input
```

Viết rõ như vậy giúp reviewer nhận ra hai vấn đề lớn trước khi đọc phương thức `equals`: **input nào được xem là tương đương** và **những cách nào có thể làm giá trị thay đổi sau khi làm khóa**.

## 26. Các lỗi thiết kế cần tránh

| Lỗi | Hậu quả | Hướng sửa |
|---|---|---|
| So sánh reference với `==` | Hai value instance độc lập bị coi khác | Dùng `equals` theo hợp đồng |
| Ghi đè `equals` nhưng quên `hashCode` | Key không tìm được trong Map/Set | Ghi đè cả hai dựa trên cùng giá trị |
| Hash dùng thêm field không có trong equals | Equal objects có thể khác hash | Đồng bộ các thành phần tạo giá trị |
| Dùng field mutable trong key | Set/Map mất khả năng tra cứu ổn định | Khóa bất biến, defensive copy |
| `final List` được coi là immutable | List vẫn có thể thay đổi | Chọn snapshot/ownership đúng |
| Unmodifiable view được coi là snapshot | Nguồn sửa làm thay đổi view | Copy rồi bảo vệ, xét deep immutability |
| Dùng `BigDecimal.equals` như so sánh số học | `1.0` khác `1.00` | Chọn canonical scale hoặc so sánh có chủ đích |
| Dùng epsilon trong `equals` | Vi phạm bắc cầu | Hàm tolerance riêng, không làm hash key |
| Dùng array `equals` mặc định | So sánh identity thay vì nội dung | `Arrays.equals/hashCode` và clone |
| Kế thừa value object rồi thêm field vào equals | Lỗi symmetry/transitivity/hash | `final` + composition |
| Tự normalize mã bí mật/email | Hai giá trị khác bị gộp sai | Quy tắc theo domain và security |
| Dùng `Set` cho đa tập | Mất số lần xuất hiện | Map đếm hoặc kiểu multiset |
| Cache chỉ theo ID, bỏ version/currency | Kết quả stale hoặc sai miền | Key chứa đủ input và freshness policy |
| Dùng `hashCode` làm persistent unique ID | Va chạm, thay implementation | Lưu canonical value/ID có thiết kế |
| Dùng record và cho rằng deep immutable | Mutable component vẫn sửa được | Constructor copy/immutable elements |
| Equality gọi database/clock | Kết quả không ổn định, tốn I/O | Snapshot dữ kiện trong object trước |

### 26.1. Tác hại có thể vượt ngoài class

Một lỗi nhỏ trong `equals` có thể dẫn tới:

```text
Sku.equals/hashCode sai
         |
         +--> HashMap cache lookup miss
         |
         +--> HashSet chứa SKU trùng
         |
         +--> Stream.distinct không loại đúng phần tử
         |
         +--> groupingBy tạo nhóm thừa
         |
         +--> JUnit test so sánh List<Product> khó hiểu
```

**Một value object tốt bảo vệ rất nhiều đường dữ liệu phía sau.**

### 26.2. Không cố đưa tất cả ngữ nghĩa vào `equals`

Một số phép so sánh là **quan hệ khác với equality**:

- `sameCurrency(a,b)`: cùng đơn vị tiền, không nhất thiết cùng amount.
- `isWithinTolerance(a,b,epsilon)`: gần nhau theo ngưỡng.
- `isSameCustomerId(a,b)`: cùng identity khách hàng, dù snapshot khác version.
- `overlaps(rangeA,rangeB)`: hai khoảng thời gian giao nhau, không phải bằng nhau.
- `hasSameItemsIgnoreOrder(cartA,cartB)`: so sánh giỏ hàng bỏ qua thứ tự cho một use case cụ thể.

Đặt tên cho **quan hệ có ý nghĩa riêng**, thay vì làm `equals` lúc thì so sánh value, lúc thì so sánh một tiêu chí phụ thuộc ngữ cảnh.

## 27. Bài thực hành thiết kế lại một giá trị mutable

Cho code legacy:

```java
class LegacyPrice {
    String currency;
    java.math.BigDecimal amount;
    java.util.List<String> tags;

    LegacyPrice(
            String currency,
            java.math.BigDecimal amount,
            java.util.List<String> tags
    ) {
        this.currency = currency;
        this.amount = amount;
        this.tags = tags;
    }
}
```

Người gọi muốn sử dụng `LegacyPrice` làm key trong `HashMap` để ghi nhớ một bảng báo giá, nhưng gặp các vấn đề:

- `currency` có thể được viết `"usd"` hoặc `"USD"`.
- `amount` có thể là `new BigDecimal("1.0")` hoặc `new BigDecimal("1.00")`.
- `tags` có thể được sửa sau khi tạo, hoặc được đưa vào theo thứ tự khác.
- Chưa có `equals`/`hashCode` theo giá trị.
- Chưa rõ **tags** có phải là một phần giá trị báo giá hay chỉ là thông tin tìm kiếm/hiển thị.

### 27.1. Chặng A — Viết lại câu hỏi nghiệp vụ

Trước khi code, hãy yêu cầu chốt:

1. Giá tiền được biểu diễn bằng **đơn vị nhỏ nhất nguyên** hay bằng `BigDecimal` với scale theo currency?
2. Currency có cho phép viết hoa/thường khác nhau không?
3. `"1.0"` và `"1.00"` có được xem là cùng giá trị không?
4. Tags có ảnh hưởng **nghĩa vụ thanh toán** hoặc **đầu ra báo giá** không?
5. Nếu tags thuộc giá trị, **thứ tự có quan trọng**, và bản ghi lặp có ý nghĩa không?
6. Có cần hỗ trợ tiền âm, chiết khấu, hoàn tiền, tỷ giá hay không?
7. Bảng báo giá có version/time/country/tenant ảnh hưởng giá không?

**Không có đủ câu trả lời thì không nên tự viết `equals` ngay.**

### 27.2. Chặng B — Chọn mô hình rõ nghĩa

Giả sử nghiệp vụ xác nhận:

- Chỉ lưu đơn vị nhỏ nhất không âm, với currency ISO được xác thực.
- Mã currency ASCII **không phân biệt hoa/thường**.
- Tags chỉ phục vụ UI, **không** là thành phần giá trị tiền.
- Giá báo theo chính sách còn phụ thuộc một **version**.

Có thể tách:

```text
Money = (currency, minorUnits)

PriceKey = (sku, policyVersion, market)

DisplayedPrice = (Money value, List<String> tags)
```

Nếu bảng nhớ theo SKU/chính sách/thị trường, **đừng dùng `DisplayedPrice` làm cache key**. Key chứa những dữ kiện **quyết định** giá; Money là **kết quả** của phép tính, còn tags thuộc hiển thị.

### 27.3. Chặng C — Refactor theo từng bước

1. Thêm `Money.ofMinor(currency,amount)`, validate và normalize.
2. Viết `Money.equals/hashCode` theo currency và minorUnits.
3. Đổi các hàm tính toán sang nhận/trả `Money` thay vì hai tham số `String/long` rời rạc.
4. Thiết kế `PriceKey` bất biến với `Sku/version/market` và equality tương ứng.
5. Chuyển tags vào object hiển thị hoặc snapshot, với copy và ownership rõ.
6. Viết test độc lập cho Money, PriceKey và DisplayedPrice.
7. Tách adapter nhập/xuất để chuyển legacy DTO sang các value object hợp lệ.
8. Kiểm tra migration nếu dữ liệu cũ có currency/amount không hợp lệ.

### 27.4. Chặng D — Kiểm chứng dữ liệu trước/sau

Một bộ ví dụ tối thiểu:

| Trường hợp | Kỳ vọng |
|---|---|
| `usd/150` so với `USD/150` | Money equals true |
| `USD/150` so với `EUR/150` | Money equals false |
| Cùng SKU/version/market | PriceKey equals true |
| Đổi policyVersion | PriceKey equals false |
| Đổi tags hiển thị | Không thay Money |
| Sửa List tags nguồn sau tạo snapshot | DisplayedPrice snapshot không đổi |
| Dùng key tương đương cho HashMap.get | Tìm đúng giá trị |
| Tiền âm hoặc code sai | Factory báo lỗi |
| Cộng USD với EUR | Từ chối bằng lỗi rõ |

Nếu domain quyết định tags là **một phần giá trị hiển thị**, `DisplayedPrice.equals` có thể so sánh tags theo `List.equals` hoặc theo tập/đa tập tùy hợp đồng. **Không có đáp án chung chỉ từ tên `tags`**.

### 27.5. Tiêu chí nghiệm thu

Một lời giải tốt phải:

- Giải thích vì sao đây là value object, không phải entity.
- Có **bất biến và chính sách canonical hóa công khai**.
- Giữ đúng luật `equals`/`hashCode`.
- Không lộ List/mảng mutable làm thay đổi giá trị đã tạo.
- Phân biệt kết quả tiền với khóa báo giá có version.
- Có test tra cứu qua key bằng giá trị và test đổi input/alias.
- Không biến lỗi dữ liệu/hạ tầng thành `null` không rõ nghĩa.

## 28. Bài tập tự kiểm tra

**Câu 1.** Hai đối tượng `Money("USD",150)` được tạo bằng hai lệnh `new` độc lập. Theo định nghĩa value object của bài, `==` và `equals` nên cho kết quả gì?

**Câu 2.** Tại sao hai `Customer` cùng tên và địa chỉ có thể không bằng nhau, dù hai `Address` cùng trường có thể bằng nhau?

**Câu 3.** Liệu `CustomerId` có thể là value object dù `Customer` là entity không? Giải thích.

**Câu 4.** Với SKU không phân biệt chữ hoa/thường, `" ab-12 "` và `"AB-12"` có nên bằng nhau không? Nêu nơi nên chuẩn hóa.

**Câu 5.** Vì sao không thể tùy ý áp dụng `trim().toLowerCase()` cho token bảo mật hoặc mọi địa chỉ email?

**Câu 6.** Phát biểu năm yêu cầu cốt lõi của `equals` trong Java.

**Câu 7.** Chỉ ra quy luật liên hệ `equals` với `hashCode`. Hai object có cùng hash có bắt buộc bằng nhau không?

**Câu 8.** Nếu ghi đè `equals` của `Sku` so sánh không phân biệt chữ hoa/thường, nhưng `hashCode` dùng trực tiếp chuỗi raw, hệ thống có thể gặp lỗi gì?

**Câu 9.** Một object mutable làm khóa `HashSet`, được sửa field tham gia `hashCode` sau khi thêm vào Set. Vì sao `contains` có thể sai?

**Câu 10.** Phân biệt `final List<String>` với một List có **cấu trúc bất biến**.

**Câu 11.** `Collections.unmodifiableList(source)` và `Collections.unmodifiableList(new ArrayList<>(source))` khác nhau thế nào khi source được sửa **sau khi tạo**?

**Câu 12.** Nếu phần tử là `MutablePoint`, copy một `List<MutablePoint>` có ngăn việc field `x` của điểm bị sửa qua tham chiếu ngoài không?

**Câu 13.** Vì sao `new ArrayList<>(source)` trong lúc thread khác sửa source không tự tạo một snapshot nguyên tử?

**Câu 14.** Trong `Money`, vì sao equality phải so sánh **cả loại tiền và lượng tiền**, không chỉ `minorUnits`?

**Câu 15.** Hai `CartLine` cùng SKU và đơn giá nhưng khác số lượng có bằng nhau theo mô hình chương trình không? Nếu domain chỉ muốn một SKU một dòng, phải thêm quy tắc gì?

**Câu 16.** Hai `CartSnapshot` chứa lần lượt `[A,B]` và `[B,A]` có bằng nhau theo chương trình mẫu không? Điều gì thay đổi nếu domain không quan tâm thứ tự?

**Câu 17.** Vì sao `Set<A,B>` không thể dùng thay một multiset chứa `A,A,B` nếu số lần xuất hiện có ý nghĩa?

**Câu 18.** `BigDecimal("1.0").equals(BigDecimal("1.00"))` cho kết quả gì? `compareTo` cho kết quả gì?

**Câu 19.** Vì sao `HashSet<BigDecimal>` và `TreeSet<BigDecimal>` có thể cho kích thước khác nhau khi thêm `1.0` và `1.00`?

**Câu 20.** Nếu domain chọn cố định scale 2 cho số USD, có thể chuẩn hóa `BigDecimal` ra sao mà không tự làm tròn dữ liệu không được phép?

**Câu 21.** Dùng `Math.abs(a-b)<0.1` làm `equals` với `a=0.00`, `b=0.09`, `c=0.18` vi phạm luật nào?

**Câu 22.** Cho hai mảng `new byte[]{1,2}` khác instance. `a.equals(b)` và `Arrays.equals(a,b)` trả gì? Một value object chứa mảng cần thực hiện biện pháp nào?

**Câu 23.** Một lớp `Point` dùng `instanceof Point` trong `equals`; lớp con `ColoredPoint` thêm màu vào equality. Có nguy cơ phá luật nào? Hướng thiết kế an toàn?

**Câu 24.** Java `record` có tự làm các thành phần `List`, `byte[]` bất biến sâu và so sánh nội dung mảng không? Giải thích.

**Câu 25.** `Stream.distinct` dựa vào điều gì để xác định hai phần tử `Sku` trùng nhau? Nó có luôn tiết kiệm bộ nhớ không?

**Câu 26.** Khi `Collectors.toMap` gặp hai key `Sku` bằng nhau, điều gì xảy ra nếu không có merge function? Nếu có merge function, phải quyết định điều gì?

**Câu 27.** Tại sao chỉ dùng `Sku` làm cache key có thể sai nếu giá còn phụ thuộc `policyVersion` hoặc `currency`?

**Câu 28.** Một value object bất biến được chia sẻ giữa nhiều luồng có làm `HashMap` chứa nó tự thread-safe không?

**Câu 29.** Trong functional update, tại sao có thể tái sử dụng `Sku` và `Money` bất biến giữa `CartLine` cũ và mới?

**Câu 30.** Vì sao không nên lưu `hashCode` như ID bền vững duy nhất của một giao dịch?

**Câu 31.** Một nhóm đổi quy tắc SKU từ case-sensitive sang case-insensitive. Những rủi ro nào có thể xuất hiện với dữ liệu và hệ thống đã triển khai?

**Câu 32.** Nếu snapshot báo giá chứa **đúng cùng Money nhưng khác policyVersion**, có nên bằng nhau không? Hãy phân biệt `Money` và `QuotedPriceSnapshot`.

**Câu 33.** Một người viết `equals` gọi database để lấy giá sản phẩm hiện tại. Hãy chỉ ra ít nhất ba vấn đề của thiết kế này.

**Câu 34.** Hãy nêu các phép kiểm thử tối thiểu trước khi dùng một lớp tự viết làm key cho `HashMap`.

**Câu 35.** Khi nào nên tạo wrapper `Sku`/`Money` thay vì dùng `String`/`long`? Khi nào primitive vẫn là lựa chọn hợp lý?

<details>
<summary>Đáp án và phân tích gợi ý</summary>

1. Hai instance khác nhau nên `==` thường false; nếu cùng currency và amount theo hợp đồng, `equals` phải true và hash tương ứng bằng nhau. Không phụ thuộc việc có interning.
2. Entity `Customer` có identity/vòng đời riêng, không phải chỉ nội dung đang nhìn thấy. `Address` có thể được định nghĩa bằng các thành phần địa chỉ, khi đó hai bản sao cùng giá trị là tương đương.
3. Có. `CustomerId` là **giá trị định danh** so sánh theo mã; entity `Customer` được nhận diện theo ID và lifecycle của nó.
4. Có theo chính sách đã chốt. Chuẩn hóa trong factory như `Sku.of(raw)` và chỉ lưu canonical code bất biến; tránh mỗi caller tự đổi case khác nhau.
5. Vì token có thể phân biệt từng byte; email có quy tắc về local part và provider, không có nghĩa mọi chuỗi Unicode/địa chỉ đều case-insensitive. Chuẩn hóa phải theo hợp đồng domain.
6. Phản xạ, đối xứng, bắc cầu, nhất quán khi dữ kiện không đổi, và `x.equals(null) == false` với `x` không null.
7. Nếu `x.equals(y)` true thì `x.hashCode()==y.hashCode()`. Cùng hash **không bắt buộc** equals true vì collision hợp lệ.
8. Hai SKU bằng nhau nhưng hash khác nhau, khiến `HashMap.get`, `HashSet.contains`, `Stream.distinct` hoặc grouping không tuân kỳ vọng của value equality.
9. Khi chèn, vị trí tra cứu được xác định từ hash cũ; sau mutation, hash mới có thể dẫn tới vị trí khác. Key trong cấu trúc chưa được sắp lại nên `contains` có thể false.
10. `final` chỉ cấm gán lại biến tham chiếu; object `List` vẫn có thể bị `add/remove`. Một snapshot bất biến cần có ownership/copy và phần tử có hợp đồng thích hợp.
11. View không cho sửa qua view nhưng thấy thay đổi sau đó của `source`; bản copy giữ cấu trúc tại lúc copy thành công. Tuy nhiên copy là shallow và cần nguồn ổn định khi copy.
12. Không. Bản copy vẫn giữ cùng tham chiếu tới `MutablePoint`; sửa `p.x` có thể đổi nội dung quan sát trong cả hai List. Cần snapshot element hoặc immutable point.
13. Sao chép cấu trúc không bảo đảm một điểm thời gian nguyên tử khi source bị ghi đồng thời. Cần lock, quyền sở hữu hoặc cơ chế snapshot/version của nguồn.
14. Vì `USD 150` và `EUR 150` là hai lượng thuộc hai đơn vị khác nhau; không được ngầm xem là cùng giá trị hay cộng trực tiếp nếu không có quy tắc tỷ giá.
15. Không, vì `quantity` tham gia equality. Nếu cần một SKU mỗi dòng, nhóm theo `Sku` rồi định nghĩa cách gộp số lượng/giá và xử lý duplicate.
16. Không: `CartSnapshot` dùng `List.equals` nên thứ tự là thành phần giá trị. Nếu domain bỏ thứ tự, cần mô hình tập hoặc đa tập đúng với số lần xuất hiện; không tự đổi sang `Set` khi có duplicate.
17. `Set` loại trùng theo equality; `{A,A,B}` bị chuyển thành `{A,B}`. Dùng `Map<Item,Integer>` hoặc kiểu multiset nếu count quan trọng.
18. `equals` false do scale khác; `compareTo` trả 0 vì giá trị số học bằng nhau.
19. `HashSet` dùng `equals/hashCode` và giữ hai `BigDecimal` với scale khác; `TreeSet` dùng `compareTo` cho 0 nên coi chúng là một key sắp xếp.
20. Dùng `raw.setScale(2,RoundingMode.UNNECESSARY)` trong factory để chuẩn hóa và báo lỗi khi cần làm tròn; nhưng chỉ phù hợp nếu domain thật sự cố định scale 2.
21. Phá **tính bắc cầu**: a gần b, b gần c nhưng a không gần c. Một predicate tolerance không nên làm `equals` của hash key.
22. `a.equals(b)` false khi khác reference; `Arrays.equals(a,b)` true theo nội dung. Value object cần clone input/output mảng và dùng `Arrays.equals/hashCode`; với mảng lồng nhau cân nhắc deep variants.
23. Có thể phá symmetry và hash consistency: `Point.equals(ColoredPoint)` true nhưng chiều ngược false. Thường dùng `final` value object và composition thay vì kế thừa thêm state tham gia equality.
24. Không. Record giữ tham chiếu final nhưng List/array bên trong vẫn mutable; array thường được so sánh theo identity mặc định. Phải copy/validate và chọn representation/equality đúng.
25. `distinct` dựa trên equality/hash của phần tử theo hợp đồng Stream. Nó là stateful operation có thể phải giữ dữ liệu đã thấy; không cam kết O(1) bộ nhớ.
26. `Collectors.toMap` thường ném `IllegalStateException` khi duplicate key mà không có merge function. Với merge function, phải chọn giữ bản đầu, cuối, gộp hay báo lỗi, và xem luật với parallel.
27. Giá có thể đổi giữa version hoặc currency; key chỉ có SKU thiếu input ảnh hưởng kết quả. Cần `PriceKey(sku,version,currency,...)` và chính sách freshness/invalidation riêng.
28. Không. Phần tử bất biến giúp đọc nó an toàn, nhưng `HashMap` mutable vẫn cần đồng bộ hoặc collection concurrent đúng giao thức khi có nhiều thread sửa/đọc.
29. Vì `Sku`/`Money` không thể bị sửa sau khi tạo, hai CartLine có thể chia sẻ chúng mà không làm giá trị object cũ thay đổi. Đây là structural sharing đơn giản.
30. Hash có collision, không phải định danh duy nhất, và có thể phụ thuộc representation/implementation. Persistent ID nên được thiết kế riêng hoặc lưu canonical value phù hợp.
31. Các mã trước đây khác có thể nhập thành một; unique constraints, cache keys, references và service chạy phiên bản cũ/mới có thể bất đồng. Cần migration, đánh giá collision và test phối hợp.
32. Tùy. `Money` bằng nhau vì chỉ cùng currency/amount; `QuotedPriceSnapshot` có thể gồm policyVersion và metadata audit nên khác nhau dù Money bằng. Tốt nhất tách kiểu để giữ hai ý nghĩa.
33. Equality phụ thuộc trạng thái sống, có thể đổi theo thời gian, gây I/O/timeout trong `Set.contains`, làm hash khó nhất quán và đánh mất referential transparency. Nên lấy snapshot trước rồi so sánh các field bất biến.
34. Test reflexive/symmetric/transitive, khác null, consistency, equal implies same hash, lookup bằng key tương đương trong HashMap/HashSet, validation và thử alias/mutation sau khi tạo.
35. Wrapper đáng giá khi đơn vị, domain invariant, canonicalization hoặc API boundary cần chống truyền nhầm; primitive có thể đủ trong hàm nội bộ ngắn, tên rõ và không gây nhầm. Không tạo hàng trăm wrapper nếu không mang lợi ích cụ thể.

</details>

## 29. Ghi nhớ

- **Value object được nhận diện bằng giá trị**, còn entity thường có danh tính và vòng đời riêng. `CustomerId` có thể là value object dù `Customer` là entity.
- **Equality là quyết định nghiệp vụ**, không phải mặc định “so sánh mọi field”. Cần xác định đơn vị, canonical representation, version và thứ tự có mang ý nghĩa không.
- **`equals` phải là quan hệ tương đương**: phản xạ, đối xứng, bắc cầu, nhất quán và khác null; cùng giá trị phải có **cùng `hashCode`**.
- **Bất biến bảo vệ tính nhất quán của key.** `final`, unmodifiable view và shallow copy không tự bảo đảm deep immutability hoặc snapshot đồng thời.
- **Canonicalize tại ranh giới tạo giá trị** theo chính sách cụ thể; không tự hạ chữ hoa/thường cho token, email hay identifier Unicode nếu chưa có hợp đồng.
- **Money phải có currency và quy tắc số học**, tránh dùng `double` cho tiền; `BigDecimal.equals` có semantics scale, khác `compareTo`.
- **Mảng, số thực gần đúng và inheritance** có các bẫy equality riêng. `record` giảm boilerplate nhưng không tự bảo đảm deep immutability hay quy tắc domain.
- **`HashMap`, `HashSet`, `Stream.distinct` và grouping phụ thuộc equality**. Một bug trong value object có thể lan sang cache, nhóm dữ liệu và kiểm thử.
- **Functional update tạo giá trị mới**, có thể chia sẻ những thành phần thực sự bất biến; persistent collections có thể tối ưu chia sẻ cấu trúc nếu cần.
- **Kiểm thử luật, không chỉ ví dụ**; đo hiệu năng bằng số liệu và giữ nguyên hợp đồng value equality khi tối ưu.

Thiết kế đúng một value object là xác định **“điều gì làm nên giá trị này?”** rồi bảo vệ câu trả lời đó bằng **kiểu dữ liệu, bất biến, canonicalization, `equals`/`hashCode` và kiểm thử**. Khi các giá trị có thể được thay thế cho nhau một cách ổn định, những phép biến đổi thuần khiết, kết hợp hàm, cache và xử lý tập dữ liệu lớn đều trở nên dễ suy luận hơn.
