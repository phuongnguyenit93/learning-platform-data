# Kiểu tích (product type) để kết hợp nhiều thành phần dữ liệu

Một giá trị nghiệp vụ hiếm khi chỉ gồm một số hoặc một chuỗi. Địa chỉ giao hàng cần số nhà, tên đường và mã bưu chính; một dòng đơn hàng cần mã sản phẩm, số lượng và đơn giá; một điểm hai chiều cần tọa độ `x` và `y`. Các thành phần đó có **cùng tồn tại** để mô tả **một giá trị có cấu trúc**. Trong lý thuyết kiểu, đây là ý tưởng của **kiểu tích** (*product type*).

Ví dụ với Java 17:

~~~java
record Point(int x, int y) {}

Point origin = new Point(0, 0);
Point destination = new Point(12, -3);
~~~

Một `Point` không phải **hoặc có `x` hoặc có `y`**: nó có **cả hai**. Việc gom hai dữ liệu vào một giá trị giúp hàm nhận đúng thứ nó cần:

~~~java
static long squaredDistance(Point a, Point b) {
    long dx = (long) b.x() - a.x();
    long dy = (long) b.y() - a.y();
    return Math.addExact(
        Math.multiplyExact(dx, dx),
        Math.multiplyExact(dy, dy)
    );
}
~~~

Thay vì truyền bốn đối số nguyên không có nhãn tại điểm gọi, chúng ta truyền **hai điểm có nghĩa**. Phương thức còn diễn đạt rõ quy tắc của miền: tính bình phương khoảng cách bằng phép toán có kiểm tra tràn số. Chữ ký Java vẫn chỉ là một phương thức thông thường, nhưng mô hình dữ liệu đã tốt hơn.

Bài thuộc chương **Kiểu và mô hình dữ liệu** của module **FUNCTIONAL_PROGRAMMING**, nơi người học rèn tư duy hàm từ mô hình ngôn ngữ: pure function, bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, các kiểu Functor/Monad và cách kiểm soát tác dụng phụ. **Product type** là một nền tảng quan trọng: nó gom những dữ liệu cần đi cùng nhau thành giá trị rõ nghĩa để các hàm thuần có thể nhận, biến đổi và trả kết quả mà không cần chia sẻ trạng thái mutable.

Các đoạn code sử dụng **Java 17**, ưu tiên `record`, `sealed interface`, `Optional` và các API chuẩn. Những snippet độc lập có thể cần đặt trong class hoặc thêm import; một chương trình tự chứa ở phần thực hành có thể lưu vào một file và biên dịch bằng `javac --release 17`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích kiểu tích `A × B` nghĩa là **một cặp giá trị có đồng thời thành phần A và B**.
- Liên hệ tập hợp các giá trị có thể tạo với **tích Descartes** và công thức số trường hợp khi các miền hữu hạn.
- Phân biệt **product type**, **sum type** và kiểu chỉ có một giá trị (unit).
- Dùng Java `record` để tạo product type có **tên thành phần** và value semantics.
- Chọn khi nào dùng cặp generic (`Pair`), khi nào dùng kiểu miền có tên (`Money`, `OrderLine`, `Coordinate`).
- Gom tham số liên quan và trả nhiều kết quả có tên thay vì dùng `Object[]` hoặc giá trị positional khó đọc.
- Tạo product type có constructor bảo vệ **bất biến nghiệp vụ**, hiểu ranh giới giữa kiểu tích lý thuyết và **tập con các giá trị hợp lệ**.
- Giải thích vì sao `record` bất biến nông; bảo vệ list, map, array và mutable elements đúng cách.
- Dùng hàm thuần nhận/trả product type để xây phép biến đổi và pipeline rõ nghĩa.
- Đánh giá trade-off giữa record phẳng, record lồng, nhóm dữ liệu tùy tiện và mô hình miền.
- Kiểm thử đúng `equals`/`hashCode`, invariant, defensive copying, các phép tính số và trạng thái biên.
- Nhận diện việc phải dùng **sum type** nếu dữ liệu có nhiều trạng thái thay thế nhau chứ không phải đồng thời.

**Kết quả cần đạt:** thiết kế được các kiểu `Sku`, `Money`, `OrderLine` và `PriceBreakdown`, tính số tiền của dòng hàng bằng các hàm thuần và kiểm thử rằng các giá trị đầu vào không bị thay đổi.

## 2. Từ tích Descartes đến kiểu tích

Cho hai kiểu `A` và `B`. Một giá trị của kiểu tích:

\[
A\times B
\]

có dạng:

\[
(a,b),\quad a\in A,\;b\in B.
\]

Ví dụ:

~~~text
A = {S, M, L}               // kích cỡ
B = {red, blue}             // màu

A × B = {
  (S, red), (S, blue),
  (M, red), (M, blue),
  (L, red), (L, blue)
}
~~~

Nếu `A` có `m` giá trị và `B` có `n` giá trị, thì:

\[
|A\times B|=|A|\cdot |B|=m\cdot n.
\]

Trong ví dụ, có `3 × 2 = 6` kết hợp. Đây là **số tổ hợp giá trị hợp lệ về mặt kiểu**, chưa xét ràng buộc nghiệp vụ. Nếu cửa hàng không bán áo cỡ `S` màu xanh, tập sản phẩm thực tế chỉ là **một tập con** của tích trên.

### “Tích” không phải nhân số học

Ký hiệu `A×B` chỉ việc **kết hợp hai thành phần cùng tồn tại**, không có nghĩa nhân hai số thuộc A và B.

Ví dụ `String × LocalDate` tạo các cặp *(tên, ngày)* chứ không thể hiểu là “lấy chuỗi nhân với ngày”.

### Hơn hai thành phần

\[
A\times B\times C
\]

là các bộ ba `(a,b,c)`. Một địa chỉ có thể được mô hình hóa bằng:

~~~java
record Address(String street, String city, String postalCode) {}
~~~

Không bắt buộc phải dùng một `Pair<Pair<String,String>,String>` để biểu diễn ba trường. **Kiểu có tên** thường diễn đạt ý nghĩa rõ hơn kiểu ghép positional.

## 3. Tư duy “cả hai” thay vì “một trong hai”

So sánh hai mô hình:

~~~text
Product type:
    OrderLine = SKU × Quantity × UnitPrice
    Một OrderLine có cả ba trường.

Sum type:
    PaymentState = Pending | Paid | Failed
    Một PaymentState là một trong ba biến thể.
~~~

Đây là một sự phân biệt nền tảng:

- **Product type** cho phép **phối hợp những thông tin đi cùng nhau**.
- **Sum type** cho phép **lựa chọn một trong các hình dạng dữ liệu**.

Java 17 biểu diễn hai khái niệm ấy tự nhiên bằng `record` và `sealed interface`:

~~~java
record OrderLine(String sku, int quantity, long priceCents) {}

sealed interface PaymentState
    permits PaymentState.Pending,
            PaymentState.Paid,
            PaymentState.Failed {

    record Pending() implements PaymentState {}
    record Paid(String receiptId) implements PaymentState {}
    record Failed(String errorCode) implements PaymentState {}
}
~~~

`OrderLine` là tích của ba kiểu; `PaymentState` là **tổng** của ba trường hợp. Hệ thống thực thường kết hợp cả hai: mỗi nhánh của một sum type có thể chứa **product type riêng**.

### Số trường hợp tăng khác nhau

Nếu có ba giá trị màu và bốn giá trị size, một kiểu tích có `3×4=12` tổ hợp. Nếu một trường trạng thái có ba biến thể và trường khác có bốn biến thể **thay thế**, một sum type đơn giản tương ứng có `3+4=7` lựa chọn được gắn nhãn.

Không dùng `null` hoặc nhiều cờ boolean để biến một product type thành một sum type không được khai báo; điều đó có thể tạo những **trạng thái kết hợp bất hợp lệ**.

## 4. Cấu tạo và phép chiếu của product type

Tạo một giá trị tích từ hai thành phần:

\[
pair:A\times B\rightarrow Pair<A,B>
\]

và hai phép chiếu:

\[
\pi_1(a,b)=a,\qquad \pi_2(a,b)=b.
\]

Trong Java:

~~~java
record Pair<A, B>(A first, B second) {}

Pair<String, Integer> item =
    new Pair<>("orange", 3);

String name = item.first();
int amount = item.second();
~~~

`first()` và `second()` chính là những phép chiếu. Với record miền:

~~~java
record StockItem(String sku, int quantity) {}

StockItem stock = new StockItem("SKU-7", 3);

String sku = stock.sku();
int quantity = stock.quantity();
~~~

các phép chiếu có tên `sku` và `quantity`, nên ý nghĩa ở điểm dùng rõ hơn. Về mặt cấu trúc, cả hai đều kết hợp `String` và `int`; về mặt **mô hình miền**, chúng không nên xem là cùng một kiểu.

### Sơ đồ

~~~text
       "SKU-7"         3
          │            │
          └─────┬──────┘
                ▼
      StockItem("SKU-7", 3)
           │          │
        .sku()     .quantity()
           ▼          ▼
        "SKU-7"       3
~~~

Các hàm dựng/chiếu này **không cần mutable state**. Một phép tính nhận product có thể lấy từng phần rồi trả một product mới.

## 5. Vì sao Java `record` là một biểu diễn thích hợp?

Với Java 17:

~~~java
record Coordinate(double latitude, double longitude) {}
~~~

Record cung cấp:

- Component có tên và accessor tương ứng: `latitude()`, `longitude()`.
- Một canonical constructor (có thể tùy biến) để tạo giá trị.
- Các field component là `private final`.
- `equals`, `hashCode` và `toString` dựa trên component.
- Cú pháp ngắn để biểu diễn dữ liệu **theo giá trị**.

Không cần viết một class có setter, builder và toàn bộ boilerplate chỉ để chứa một cặp tọa độ đơn giản.

~~~java
Coordinate a = new Coordinate(10.5, 106.7);
Coordinate b = new Coordinate(10.5, 106.7);

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false: hai object khác nhau
~~~

### Cần tránh nhầm lẫn

**Record không tự bảo đảm bất biến sâu.** Nếu component chứa một `ArrayList`, `Date` hoặc array, object bên trong vẫn có thể thay đổi. `final` chỉ giữ reference chứ không đóng băng toàn bộ đồ thị.

**Record cũng không tự xác minh miền giá trị.** `new Coordinate(999, -999)` vẫn được tạo nếu không có constructor kiểm tra latitude/longitude.

**Record không phải mọi “Data Class” trong mọi ngôn ngữ.** Nó có những quy tắc Java cụ thể về kế thừa, thành phần, constructor và accessor; bài này dùng những tính năng ổn định của Java 17, không dựa vào record patterns của các phiên bản JDK mới hơn.

## 6. Pair generic và kiểu có tên: chọn theo ý nghĩa

Một `Pair<A,B>` có ích trong code nội bộ ngắn khi hai thành phần thật sự chỉ là **thông tin vị trí tạm thời**. Nhưng:

~~~java
Pair<String, Long> payment = new Pair<>("VND", 100_000L);
~~~

buộc người đọc nhớ rằng `first` là currency code và `second` là số tiền. Một kiểu miền:

~~~java
record Money(String currency, long minorUnits) {}

Money amount = new Money("VND", 100_000L);
~~~

cho thấy ý nghĩa ngay ở chữ ký và accessor.

| Tiêu chí | `Pair<String,Long>` | `Money` |
| --- | --- | --- |
| Tên trường | `first`, `second` | `currency`, `minorUnits` |
| Ý nghĩa trong chữ ký | Phải đọc tài liệu ngoài | Thấy tiền và đơn vị |
| Kiểm tra ràng buộc | Phải xử lý riêng | Có thể đặt ở constructor |
| Nguy cơ nhầm tham số | Tương đối cao | Giảm nhờ tên type |
| Tái sử dụng khắp domain | Có thể thành “túi đựng” mơ hồ | Domain-specific, rõ ý nghĩa |
| Code tạm ở helper | Ngắn gọn | Có thể dư một tên type |

### Không coi Pair là “sai”

Nếu một thuật toán generic định nghĩa phép zip của hai danh sách, kiểu `Pair<A,B>` có thể rất hợp lý. Nhưng ở **public API và domain core**, một kiểu tên cụ thể thường đáng chi phí khai báo.

`Map.Entry<K,V>` cũng biểu diễn cặp khóa/giá trị, nhưng ý nghĩa chính là **một entry trong cấu trúc map**. Không nên dùng nó để thay mọi record miền chỉ vì có hai trường.

## 7. Kiểu tích giải quyết “parameter clumps”

Một phương thức nhận nhiều tham số cùng nhóm:

~~~java
static String formatDeliveryLabel(
    String recipientName,
    String street,
    String city,
    String postalCode,
    String countryCode
) {
    return recipientName + ": " + street + ", " +
        city + " " + postalCode + ", " + countryCode;
}
~~~

Cách gọi dễ vô tình đảo các chuỗi cùng kiểu:

~~~java
formatDeliveryLabel(
    "An",
    "12 Nguyen Du",
    "700000",
    "Ho Chi Minh City",
    "VN"
);
~~~

Java vẫn biên dịch vì `city` và `postalCode` đều là `String`, nhưng **ý nghĩa đã bị tráo**.

Đặt một product type có tên:

~~~java
record PostalAddress(
    String street,
    String city,
    String postalCode,
    String countryCode
) {}

record Recipient(
    String displayName,
    PostalAddress address
) {}

static String formatDeliveryLabel(Recipient recipient) {
    PostalAddress address = recipient.address();
    return recipient.displayName() + ": " +
        address.street() + ", " +
        address.city() + " " +
        address.postalCode() + ", " +
        address.countryCode();
}
~~~

Chữ ký một tham số `Recipient` giờ nói **phải có tên và địa chỉ cùng nhau**. Nếu nhiều chức năng cùng sử dụng địa chỉ giao hàng, `PostalAddress` là một khái niệm miền có thể tái sử dụng.

### Tên field không ngăn mọi lỗi positional constructor

~~~java
new PostalAddress(
    "12 Nguyen Du", "700000",
    "Ho Chi Minh City", "VN"
);
~~~

vẫn biên dịch do các trường đều là `String`. Product type giúp nhóm ý nghĩa, nhưng constructor positional vẫn có rủi ro nếu thành phần cùng kiểu. Có thể dùng factory rõ hơn, builder ở boundary nhập liệu hoặc **value types** cho mã bưu chính và tên thành phố khi miền cần bảo vệ chặt hơn.

## 8. Khi nên tạo product type thay vì thêm tham số

Đặt câu hỏi:

1. Các thành phần có **cùng biểu diễn một khái niệm** không?
2. Chúng có **cùng vòng đời** hoặc thường được truyền cùng nhau không?
3. Có **bất biến giữa các thành phần** không?
4. Có nhiều lời gọi bị lặp nhóm tham số này không?
5. Người đọc có hiểu tên type nhanh hơn danh sách đối số không?

Nếu “có” cho nhiều câu, một product type thường đáng cân nhắc.

Ngược lại, hàm `add(int a, int b)` đơn giản không cần tạo `AddInput` chỉ để giảm từ hai tham số xuống một. **Product type không phải cách đếm số tham số thấp nhất bằng mọi giá.**

### Mùi thiết kế: gom dữ liệu không có quan hệ

~~~java
record Everything(
    String userName,
    long serverUptime,
    String databaseUrl,
    boolean showTips
) {}
~~~

Nó vẫn là một product type về mặt hình thức, nhưng các trường có thể thuộc **bốn phạm vi trách nhiệm khác nhau**. Việc trộn chúng thành một object chỉ vì “đều cần truyền qua pipeline” dễ tạo dependency khó hiểu.

**Các trường nên được gom bởi ý nghĩa và bất biến, không chỉ bởi vị trí xuất hiện trong code.**

## 9. Bất biến miền: không phải mọi phần tử của tích đều hợp lệ

Về mặt hình dạng, kiểu `OrderLine` có thể mô tả:

\[
String\times Integer\times Long.
\]

Nhưng một dòng hàng thật sự có những ràng buộc:

- SKU không null, không rỗng.
- Số lượng lớn hơn `0`.
- Đơn giá không âm.

Vậy tập giá trị **hợp lệ của miền** là một tập con của tích hình thức:

\[
ValidOrderLine\subseteq
String\times Integer\times Long.
\]

Java 17 cho phép giữ bất biến bằng compact constructor:

~~~java
import java.util.Objects;

record OrderLine(
    String sku,
    int quantity,
    long unitPriceCents
) {
    public OrderLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank()) {
            throw new IllegalArgumentException("blank SKU");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
        if (unitPriceCents < 0L) {
            throw new IllegalArgumentException(
                "unit price must be nonnegative"
            );
        }
    }
}
~~~

Sau đó:

~~~java
OrderLine valid = new OrderLine("SKU-1", 2, 15_000L);
// new OrderLine("SKU-1", 0, 15_000L); // IllegalArgumentException
~~~

### Cái giá của constructor có validation

Product type không thể biểu diễn một giá trị không hợp lệ **dưới cùng tên type**. Vì vậy một API parse dữ liệu ngoài nên xử lý lỗi rõ:

~~~text
RawInput
   │ parse
   ▼
ParsedInput
   │ validate / construct
   ├── success → OrderLine
   └── error   → ValidationError
~~~

Không nên dùng `OrderLine` làm nơi tạm chứa mọi dữ liệu lỗi từ CSV rồi để các quy tắc rò rỉ vào hệ thống.

## 10. Value object nhỏ giúp tạo product type có nghĩa

Thay vì đặt mọi quy tắc vào `OrderLine`, ta có thể biểu diễn những thành phần đã được xác minh:

~~~java
import java.util.Objects;

record Sku(String value) {
    public Sku {
        Objects.requireNonNull(value, "value");
        value = value.strip();
        if (!value.matches("[A-Z0-9-]+")) {
            throw new IllegalArgumentException("invalid SKU");
        }
    }
}

record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }
    }
}

record UnitPrice(long cents) {
    public UnitPrice {
        if (cents < 0L) {
            throw new IllegalArgumentException(
                "negative unit price"
            );
        }
    }
}

record ProductLine(
    Sku sku,
    Quantity quantity,
    UnitPrice unitPrice
) {
    public ProductLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(quantity, "quantity");
        Objects.requireNonNull(unitPrice, "unitPrice");
    }
}
~~~

`ProductLine` là kiểu tích:

\[
Sku\times Quantity\times UnitPrice.
\]

Những kiểu thành phần đã hạn chế tập giá trị trước khi tạo `ProductLine`. Bởi vậy, một hàm nhận `ProductLine` có ít điều kiện cần kiểm tra hơn một hàm nhận `String, int, long` tùy ý.

### Không lạm dụng wrapper

Nếu một kiểu `Count` chỉ xuất hiện một lần và không có bất biến hữu ích, việc tạo wrapper có thể không đáng. Nhưng `Sku` là **định danh có nghĩa riêng**, và `Quantity` giúp chặn giá trị không dương ở nhiều API. Quyết định nên theo nhu cầu ngăn lỗi và tính ổn định của miền.

### Chú ý cách chuẩn hóa SKU

Constructor `Sku` trên chỉ `strip()`, không tự uppercase. Đây là chính sách minh họa: chỉ chấp nhận ký tự in hoa. Nếu miền muốn SKU không phân biệt hoa thường, hãy có một bước normalize dùng `Locale.ROOT` trước khi tạo `Sku` hoặc điều chỉnh constructor với chính sách đã được xác nhận. **Đừng âm thầm đổi định danh có thể phân biệt hoa thường.**

## 11. Tính hợp lệ của tích khi có quan hệ giữa các trường

Ràng buộc không phải lúc nào cũng nằm trọn trong từng thành phần.

Ví dụ khoảng thời gian:

~~~java
import java.time.Instant;
import java.util.Objects;

record TimeWindow(Instant start, Instant end) {
    public TimeWindow {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");
        if (!start.isBefore(end)) {
            throw new IllegalArgumentException(
                "start must be before end"
            );
        }
    }
}
~~~

Cả `start` và `end` đều là `Instant` hợp lệ riêng lẻ, nhưng không phải mọi cặp của chúng tạo ra một `TimeWindow` hợp lệ:

\[
ValidWindow=\{(s,e)\in Instant\times Instant\mid s<e\}.
\]

Đó là một ví dụ thực tế của **kiểu tích có ràng buộc quan hệ**. Các thành phần vẫn tồn tại đồng thời, nhưng constructor loại những kết hợp vi phạm bất biến.

### “Make illegal states unrepresentable” có giới hạn

Chữ ký `TimeWindow` cùng constructor kiểm tra khiến nhiều trạng thái không hợp lệ **không thể được tạo bằng public API bình thường**, nhưng không có nghĩa mọi bất biến hệ thống đã được chứng minh:

- Thời điểm có thể xuất phát từ dữ liệu ngoài chưa parse được.
- Một khoảng thời gian đúng vẫn có thể **trùng** khoảng khác khi nghiệp vụ không cho phép.
- Ràng buộc toàn hệ thống (ví dụ lịch đặt phòng không chồng nhau) phụ thuộc dữ liệu khác và có thể cần transaction.
- Reflection, serialization và adapter không đúng vẫn đòi hỏi chính sách bảo vệ boundary.

**Product type bảo vệ cấu trúc cục bộ; điều kiện toàn cục cần mô hình và cơ chế riêng.**

## 12. Lỗi validation nên là một kết quả khác, không là trường tùy ý

Phản ví dụ:

~~~java
record Registration(
    String email,
    String validationError,
    boolean valid
) {}
~~~

Về mặt tích, cả ba thành phần luôn tồn tại, tạo ra nhiều kết hợp vô nghĩa: `valid=true` cùng `validationError="INVALID_EMAIL"`, hoặc `valid=false` nhưng không có lỗi.

Nếu miền chỉ có hai trạng thái **thành công hoặc thất bại**, một kiểu tổng rõ hơn:

~~~java
sealed interface RegistrationResult
    permits RegistrationResult.Accepted,
            RegistrationResult.Rejected {

    record Accepted(RegisteredUser user)
        implements RegistrationResult {}

    record Rejected(String code)
        implements RegistrationResult {}
}

record RegisteredUser(String email, String displayName) {}
~~~

`RegisteredUser` là **product type** của email và tên hiển thị; `RegistrationResult` là **sum type** lựa chọn giữa accepted và rejected.

### Kết hợp product và sum để giảm trạng thái giả

~~~text
RegistrationResult
  ├── Accepted(RegisteredUser(email, displayName))
  └── Rejected(errorCode)
~~~

Không có nhu cầu tạo `RegisteredUser(null,null)` để biểu diễn thất bại. Khi trạng thái có **các bộ field khác nhau**, sum type thường biểu đạt ý nghĩa tốt hơn một record có mọi field nullable.

## 13. Mô hình tiền: giá trị luôn có đơn vị

Một `long` đơn thuần không cho biết số tiền là VND, USD, JPY hay một đơn vị nội bộ. Product type có thể kết hợp **số tiền và đơn vị**:

~~~java
import java.util.Currency;
import java.util.Objects;

record Money(Currency currency, long minorUnits) {
    public Money {
        Objects.requireNonNull(currency, "currency");
    }
}
~~~

`minorUnits` là số lượng **đơn vị tiền nhỏ nhất theo chính sách của ứng dụng**, không phải luôn là cent cho mọi currency. Ví dụ mã JPY và USD có thông lệ số chữ số thập phân khác nhau; API phải nêu rõ scale/rounding và chính sách dùng `Currency.getDefaultFractionDigits()` nếu cần. Không được tự suy `minorUnits` luôn nhân/chia 100.

Một phép cộng tiền:

~~~java
static Money addMoney(Money left, Money right) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");

    if (!left.currency().equals(right.currency())) {
        throw new IllegalArgumentException(
            "currency mismatch"
        );
    }

    return new Money(
        left.currency(),
        Math.addExact(left.minorUnits(), right.minorUnits())
    );
}
~~~

Hàm **không làm conversion giữa currency**; đó là một nghiệp vụ khác cần tỷ giá, thời điểm và rounding policy. Product type giúp chúng ta nhận ra thiếu đơn vị ngay ở kiểu dữ liệu, nhưng không tự cung cấp các quy tắc tài chính.

### Một kiểu tích có thể chứa một kiểu tích khác

~~~java
record InvoiceLine(
    Sku sku,
    Quantity quantity,
    Money unitPrice
) {}
~~~

Đây là:

\[
Sku\times Quantity\times(Currency\times MinorUnits).
\]

Trong miền tiền tệ, có thể yêu cầu tất cả `InvoiceLine` trong cùng hóa đơn có **cùng currency**. Ràng buộc ấy thuộc ở aggregate/factory hóa đơn, không phải được chứng minh chỉ từ hình dạng `InvoiceLine`.

## 14. Product type làm đầu vào cho phép tính thuần

Một hàm:

\[
lineTotal: ProductLine\rightarrow Long
\]

có thể đọc các thành phần rồi tạo một giá trị:

~~~java
static long subtotalCents(ProductLine line) {
    Objects.requireNonNull(line, "line");

    return Math.multiplyExact(
        (long) line.quantity().value(),
        line.unitPrice().cents()
    );
}
~~~

`ProductLine` ở đây chứa quantity dương và đơn giá không âm theo constructor. Với cùng `line`, hàm cho cùng tổng hoặc ném `ArithmeticException` nếu vượt miền số `long`. Không có state toàn cục, I/O, hoặc setter nào được gọi.

Ví dụ:

~~~java
ProductLine line = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(3),
    new UnitPrice(12_500L)
);

System.out.println(subtotalCents(line)); // 37500
~~~

### Vì sao product giúp suy luận?

Với kiểu đầu vào `ProductLine`, ta có thể phát biểu **tiền điều kiện** rõ: mọi giá trị đã được tạo qua constructor hợp lệ có quantity dương, unit price không âm. Không phải mỗi phép tính đều bắt đầu bằng `if (quantity <= 0)`.

**Tuy nhiên:** input hợp lệ không đảm bảo phép nhân không overflow. Cần phân biệt **hợp lệ của dữ liệu** và **giới hạn phép tính trên biểu diễn số**.

## 15. Trả nhiều kết quả bằng product type

Một phép tính có thể trả **hai hoặc ba kết quả liên quan**, ví dụ giá trước giảm, mức giảm và giá cuối:

~~~java
record PriceBreakdown(
    long subtotalCents,
    long discountCents,
    long payableCents
) {
    public PriceBreakdown {
        if (subtotalCents < 0L ||
            discountCents < 0L ||
            payableCents < 0L) {
            throw new IllegalArgumentException(
                "negative monetary component"
            );
        }

        if (discountCents > subtotalCents ||
            payableCents !=
                Math.subtractExact(subtotalCents, discountCents)) {
            throw new IllegalArgumentException(
                "inconsistent price breakdown"
            );
        }
    }
}
~~~

Hàm tính:

~~~java
static PriceBreakdown price(ProductLine line) {
    long subtotal = subtotalCents(line);
    long discount = subtotal >= 100_000L
        ? subtotal / 10L
        : 0L;
    long payable = Math.subtractExact(subtotal, discount);

    return new PriceBreakdown(
        subtotal, discount, payable
    );
}
~~~

Một product type phù hợp vì **cả ba con số cùng mô tả một quyết định giá**, và kết quả cần chúng đồng thời. Các accessor có tên giúp code sau đọc:

~~~java
PriceBreakdown breakdown = price(line);
long total = breakdown.payableCents();
~~~

thay vì phải nhớ `result[2]` là gì.

### So với `long[]` hay `Object[]`

~~~java
// Khó đọc và dễ nhầm index:
long[] amounts = {subtotal, discount, payable};
long finalAmount = amounts[2];
~~~

Array mutable và tên từng vị trí không nằm trong type. `PriceBreakdown` bảo vệ **đúng số trường, kiểu trường, tên và invariant** trong một giá trị duy nhất.

## 16. Đầu ra nhiều giá trị và hàm hợp thành

Giả sử hàm tổng hợp cần vừa giữ `PriceBreakdown` vừa tính hạng mục phí:

~~~java
record PricingReport(
    ProductLine source,
    PriceBreakdown amounts,
    String appliedRule
) {}

static PricingReport report(ProductLine line) {
    PriceBreakdown amounts = price(line);
    String rule = amounts.discountCents() > 0L
        ? "VOLUME_DISCOUNT_10_PERCENT"
        : "NO_DISCOUNT";

    return new PricingReport(line, amounts, rule);
}
~~~

`PricingReport` là product:

\[
ProductLine\times PriceBreakdown\times String.
\]

Ta không cần trả ba kết quả độc lập trong một ngôn ngữ chỉ cho một giá trị trả về: **một product là một giá trị có nhiều thành phần**.

### Trách nhiệm của product không phải làm I/O

`PricingReport` có thể được serialize, lưu audit hoặc đưa lên giao diện, nhưng việc **gửi báo cáo** không nên bị giấu trong `report` nếu muốn giữ hàm thuần. Product type giúp thiết kế ranh giới:

~~~text
ProductLine
   │ price / report (pure)
   ▼
PricingReport
   │ persist/publish (side-effect boundary)
   ▼
Database / external service
~~~

Kết quả có tên còn giúp kiểm tra rằng một lần tính dùng đúng snapshot của `ProductLine` và policy, thay vì rải các giá trị tạm trong mutable singleton.

## 17. Một cập nhật bất biến trả product mới

Khi tăng số lượng, không sửa `Quantity` bên trong `ProductLine`:

~~~java
static ProductLine withQuantity(
    ProductLine line,
    int newQuantity
) {
    Objects.requireNonNull(line, "line");
    return new ProductLine(
        line.sku(),
        new Quantity(newQuantity),
        line.unitPrice()
    );
}
~~~

~~~java
ProductLine before = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(2),
    new UnitPrice(12_500L)
);

ProductLine after = withQuantity(before, 3);

System.out.println(before.quantity().value()); // 2
System.out.println(after.quantity().value());  // 3
~~~

Tham chiếu `Sku` và `UnitPrice` có thể **được chia sẻ** giữa `before` và `after` vì chúng là immutable value objects. Không cần tạo một bản copy của mọi trường khi không có mutation nào đe dọa.

### “Wither” và bản sao hợp lệ

Trong Java record không có setter, nên `withQuantity` là một **hàm tạo giá trị mới**. Constructor `Quantity` và `ProductLine` kiểm tra input mới. Điều này khác:

~~~java
mutableLine.setQuantity(3);
~~~

vì lời gọi trên đổi object cũ và mọi alias tới object ấy đều quan sát thay đổi.

## 18. Product lồng nhau và product phẳng

Hai cách biểu diễn:

~~~java
record ShippingLabelFlat(
    String recipient,
    String street,
    String city,
    String postalCode,
    String country
) {}

record PostalAddress(
    String street,
    String city,
    String postalCode,
    String country
) {}

record ShippingLabel(
    String recipient,
    PostalAddress address
) {}
~~~

Cả hai chứa về mặt thông tin tên người nhận và bốn thành phần địa chỉ, nhưng cấu trúc lồng giúp **đặt tên khái niệm địa chỉ** và chia sẻ validation cho address qua nhiều use case.

### Về mặt toán học

Có sự tương ứng tự nhiên giữa:

\[
(A\times B)\times C
\]

và:

\[
A\times(B\times C).
\]

Chúng có thể **chuyển đổi cấu trúc mà không mất thông tin** khi không có ràng buộc bổ sung. Trong Java, `Pair<Pair<A,B>,C>` và `Pair<A,Pair<B,C>>` vẫn là **hai kiểu khác nhau**, không tự động gán qua lại.

### Khi nào nên lồng?

- Một nhóm thành phần có **tên miền và invariant riêng**.
- Nhiều API dùng lại nhóm đó.
- Đọc và viết data boundary cần xử lý một phần độc lập.
- Muốn giảm việc truyền đồng thời những tham số liên quan.

### Khi nào nên để phẳng?

- Kết quả nhỏ, dùng cục bộ và không có nhóm con có nghĩa.
- Lồng nhiều cấp tạo navigation quá dài.
- Serialization/schema yêu cầu cấu trúc phẳng rõ ràng (vẫn có thể dùng adapter).

Độ sâu object không là thước đo chất lượng. **Mỗi mức lồng nên phản ánh một khái niệm hoặc một bất biến có ích**.

## 19. Product type, `Optional` và trạng thái không đầy đủ

Giả sử một khách hàng có thể chưa có số điện thoại:

~~~java
import java.util.Optional;

record Contact(
    String email,
    Optional<String> phone
) {}
~~~

Về mặt hình dạng, đây là một product:

\[
Email\times Optional<Phone>.
\]

Tức một `Contact` luôn có trường `email` và **một giá trị Optional** biểu diễn có hoặc không có số điện thoại. Đây vẫn là product type; **optional nằm trong một thành phần của tích**, không biến toàn bộ `Contact` thành sum type khác nhau.

### Thiết kế có nghĩa hơn null

~~~java
Contact contact = new Contact(
    "an@example.test",
    Optional.empty()
);
~~~

`Optional.empty()` truyền đạt một trạng thái vắng mặt hợp lệ hơn `phone = null` khi hợp đồng yêu cầu field có thể thiếu.

Nhưng cần suy nghĩ về **cách dùng Java**: `Optional` thường phù hợp nhất làm **giá trị trả về của API**. Dùng làm record field có thể chấp nhận ở mô hình nội bộ, nhưng có thể gây phức tạp cho serialization, ORM hoặc các convention framework. Một sealed domain type hay adapter chuyển đổi có thể phù hợp hơn ở boundary.

### Null không được “cứu” bởi Optional field

~~~java
new Contact("an@example.test", null);
~~~

vẫn có thể tạo nếu record không kiểm tra. Một constructor tốt phải bảo vệ:

~~~java
record Contact(
    String email,
    Optional<String> phone
) {
    public Contact {
        java.util.Objects.requireNonNull(email, "email");
        java.util.Objects.requireNonNull(phone, "phone");
    }
}
~~~

Nếu `phone` có giá trị, quy tắc định dạng số điện thoại vẫn là một bất biến riêng. **Sự hiện diện của product type không tự giải quyết mọi validation.**

## 20. Product type không nên thay sum type khi có nhiều hình dạng hợp lệ

Một mô hình thanh toán dễ lỗi:

~~~java
record PaymentRecord(
    String status,
    String transactionId,
    String failureReason
) {}
~~~

Những kết hợp không rõ nghĩa:

~~~text
status=PAID, transactionId=null, failureReason="DENIED"
status=FAILED, transactionId="tx-123", failureReason=null
status=PENDING, transactionId="tx-123", failureReason="?"
~~~

Nếu trạng thái quyết định trường nào hợp lệ, dùng kiểu tổng:

~~~java
sealed interface Payment
    permits Payment.Pending,
            Payment.Completed,
            Payment.Rejected {

    record Pending(String requestId) implements Payment {}

    record Completed(
        String transactionId,
        long paidAtEpochMillis
    ) implements Payment {}

    record Rejected(
        String code,
        String message
    ) implements Payment {}
}
~~~

`Completed` vẫn là **product** của ID và thời điểm; `Rejected` vẫn là **product** của mã và thông báo. **Sum type cho phép chọn hình dạng, product type mô tả thành phần trong mỗi hình dạng.**

### Tại sao quan trọng khi thiết kế API?

Một callback xử lý `Payment.Completed` có thể tin rằng nó nhận cả `transactionId` và `paidAtEpochMillis` (nếu constructor còn chặn null/ràng buộc). Không cần kiểm tra hàng loạt tổ hợp cờ và trường null mà model trước cho phép.

## 21. Các tính chất đại số của tích

Khái niệm product có một số tương ứng cấu trúc hữu ích:

\[
A\times B \cong B\times A
\]

khi ta **định nghĩa phép hoán đổi có chủ ý**:

\[
swap(a,b)=(b,a).
\]

Tuy nhiên, trong Java:

~~~java
record WidthHeight(int width, int height) {}
record HeightWidth(int height, int width) {}
~~~

hai kiểu không thể hoán đổi tự động, và **ý nghĩa nghiệp vụ có thể khác nhau**. Đẳng cấu toán học chỉ nói có cách chuyển đổi không mất dữ liệu trong mô hình phù hợp, không cho phép tự thay đổi tên trường hoặc dùng sai đơn vị.

### Tính kết hợp

\[
(A\times B)\times C \cong A\times(B\times C).
\]

Nhờ phép ghép/tách rõ ràng, ta có thể đổi cách nhóm dữ liệu nhưng phải cập nhật cấu trúc Java và những bất biến liên quan. Nó không có nghĩa các record lồng nhau có cùng `equals` hoặc cùng schema JSON.

### Kiểu đơn vị (*unit*)

Có một kiểu chỉ mang một giá trị duy nhất, thường ký hiệu `1` hoặc `Unit`:

\[
A\times 1\cong A.
\]

Trong Java:

~~~java
enum Unit {
    INSTANCE
}

record WithUnit<T>(T value, Unit unit) {}
~~~

`WithUnit<String>("hello", Unit.INSTANCE)` không mang nhiều thông tin hơn `"hello"` ngoài dấu vết cấu trúc. Unit có thể hữu ích ở generic API biểu diễn **một hành động thành công nhưng không trả dữ liệu mới**; không cần thêm field Unit vào mọi record nghiệp vụ.

### Kiểu rỗng (*empty type*) khác Unit

Kiểu **không có giá trị** thường được ký hiệu `0`. Unit có **đúng một giá trị**, không phải “không có giá trị”. Trong Java, `void` là kiểu trả về đặc biệt của phương thức, không phải một giá trị Unit bình thường có thể truyền trực tiếp làm generic argument.

## 22. Đếm trạng thái: product giúp phát hiện tổ hợp vô nghĩa

Xét hai cờ boolean:

~~~java
record ShippingFlags(
    boolean shipped,
    boolean cancelled
) {}
~~~

Mỗi boolean có hai giá trị, nên:

\[
Bool\times Bool
\]

có `2×2=4` kết hợp:

| shipped | cancelled | Ý nghĩa |
| --- | --- | --- |
| false | false | Chưa gửi, chưa hủy |
| true | false | Đã gửi |
| false | true | Đã hủy |
| true | true | Mâu thuẫn nếu nghiệp vụ cấm |

Nếu miền chỉ cho ba trạng thái, một sum type phù hợp hơn:

~~~java
enum ShippingState {
    PENDING,
    SHIPPED,
    CANCELLED
}
~~~

**Không phải vì product type xấu**, mà vì ta đã chọn tích của hai boolean để mô hình một **lựa chọn loại trừ lẫn nhau**. Đếm tổ hợp kiểu giúp phát hiện những trạng thái không có nghĩa trước khi viết code.

### Cờ vẫn có lúc phù hợp

Nếu shipped và insured là hai thuộc tính **độc lập** có thể cùng đúng hoặc cùng sai, tích hai boolean có thể hợp lý. Câu hỏi quyết định là **các thành phần có thực sự độc lập và cùng tồn tại không?**

## 23. Hàm nhiều tham số và hàm nhận một product

Trong toán học, một hàm hai đối số:

\[
f:A\times B\rightarrow C
\]

nhận **một cặp (a,b)** rồi cho `C`. Trong Java, có thể biểu diễn theo vài cách:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

BiFunction<Integer, Integer, Integer> add =
    Integer::sum;

record IntPair(int first, int second) {}

Function<IntPair, Integer> addPair =
    pair -> Math.addExact(pair.first(), pair.second());
~~~

`BiFunction.apply(a,b)` nhận hai tham số theo API Java; `Function<IntPair,C>` nhận một product rõ ràng. Với logic generic đơn giản, `BiFunction` thường là lựa chọn gọn. Với dữ liệu miền có invariant, một record riêng đem lại lợi ích đáng kể.

### Currying là một cách biểu diễn khác

Ta cũng có thể xây:

\[
A\rightarrow(B\rightarrow C).
\]

Java:

~~~java
Function<Integer, Function<Integer, Integer>> addCurried =
    a -> b -> Math.addExact(a, b);

Function<Integer, Integer> addTen =
    addCurried.apply(10);

System.out.println(addTen.apply(5)); // 15
~~~

`addCurried` là hàm nhận `a` rồi trả **một hàm chờ `b`**. Đây là một công cụ của **hàm bậc cao**, khác việc tạo value object có tên.

### Lựa chọn

- `BiFunction<A,B,C>`: phép toán generic ngắn với hai input.
- `Function<Pair<A,B>,C>`: thuật toán tổng quát thực sự thao tác trên cặp.
- `Function<DomainInput,C>`: hợp đồng nghiệp vụ có nghĩa và cần validation.
- `Function<A,Function<B,C>>`: cần **partial application** hoặc composition theo từng tham số.

Đừng dùng currying chỉ để thay một record miền giàu ý nghĩa bằng nhiều lớp lambda khó đọc.

## 24. Hợp thành hàm trên product type

Product trở thành đầu vào/đầu ra của các hàm thuần, từ đó xây pipeline:

~~~java
import java.util.function.Function;

Function<ProductLine, Long> calculateSubtotal =
    YourClass::subtotalCents;

Function<ProductLine, PriceBreakdown> calculatePrice =
    YourClass::price;

Function<ProductLine, PricingReport> createReport =
    YourClass::report;
~~~

`YourClass` là lớp bao quanh các phương thức `static` trong snippet; khi dùng code của bạn, thay bằng tên class thật.

Một hàm nhận `ProductLine` đã được kiểm tra đầy đủ có thể tập trung vào **quy tắc nghiệp vụ**. Nếu muốn tạo summary:

~~~java
record Summary(Sku sku, long payableCents) {}

Function<ProductLine, Summary> summarize =
    line -> new Summary(
        line.sku(),
        price(line).payableCents()
    );
~~~

Với nhiều dòng:

~~~java
List<Summary> summaries = lines.stream()
    .map(summarize)
    .toList();
~~~

`lines` ở đây là `List<ProductLine>` đã được caller cung cấp. `Stream.map` tạo một giá trị `Summary` cho mỗi dòng được duyệt; bản `ProductLine` gốc không bị sửa.

### Product type mang theo ngữ cảnh miền, không phải mọi dependency

Nếu tính giá phụ thuộc bảng thuế hoặc khuyến mại, đừng tự đọc singleton bên trong `price` rồi gọi kết quả là pure. Có thể nhận thêm một record policy bất biến:

~~~java
record PricingPolicy(long discountThresholdCents) {}

static PriceBreakdown priceWithPolicy(
    ProductLine line,
    PricingPolicy policy
) {
    long subtotal = subtotalCents(line);
    long discount = subtotal >= policy.discountThresholdCents()
        ? subtotal / 10L
        : 0L;
    return new PriceBreakdown(
        subtotal,
        discount,
        Math.subtractExact(subtotal, discount)
    );
}
~~~

**Lưu ý:** snippet này giả định policy có ngưỡng không âm và discount là 10%; production cần validate policy. Gom dữ liệu thành product type giúp **phụ thuộc rõ ràng**, không chứng minh bất biến policy nếu constructor chưa bảo vệ nó.

## 25. `map` trên một thành phần: cập nhật có chủ đích

Trong FP, có lúc ta muốn đổi **một trường** của product type mà giữ những trường còn lại. Java record không có `copy`/`with` tự sinh, nhưng có thể viết helper:

~~~java
static ProductLine adjustQuantity(
    ProductLine source,
    java.util.function.IntUnaryOperator update
) {
    java.util.Objects.requireNonNull(source, "source");
    java.util.Objects.requireNonNull(update, "update");

    int next = update.applyAsInt(
        source.quantity().value()
    );

    return new ProductLine(
        source.sku(),
        new Quantity(next),
        source.unitPrice()
    );
}
~~~

~~~java
ProductLine increased = adjustQuantity(
    line,
    old -> Math.addExact(old, 1)
);
~~~

Một `IntUnaryOperator` nhận/trả số nguyên; helper bảo vệ invariant bằng cách dựng `new Quantity(next)`. Không sửa `line`.

### Liên hệ khái niệm lens

Trong hệ FP, một **lens** mô tả phép tập trung vào **một phần bên trong product**: lấy giá trị con và tạo một bản cấu trúc mới với giá trị con thay đổi. Với Java 17, không cần dựng thư viện optics lớn chỉ để sửa một field. Nhưng ý tưởng “đọc thành phần + viết thành bản mới” rất hữu ích khi xử lý product lồng nhau bất biến.

Ví dụ:

~~~java
record CustomerProfile(String id, PostalAddress address) {}

static CustomerProfile withCity(
    CustomerProfile source,
    String newCity
) {
    PostalAddress old = source.address();
    PostalAddress changed = new PostalAddress(
        old.street(),
        newCity,
        old.postalCode(),
        old.country()
    );
    return new CustomerProfile(source.id(), changed);
}
~~~

`PostalAddress` ở đây là record từ mục 18. Cách này rõ cho một vài phép cập nhật; khi update sâu và lặp nhiều, có thể cân nhắc helper/lens chuyên biệt nhưng cần đo lợi ích bảo trì.

## 26. Equality, identity và kiểu tích theo giá trị

Record giúp so sánh theo **component**:

~~~java
OrderLine first = new OrderLine("SKU-1", 2, 15_000L);
OrderLine second = new OrderLine("SKU-1", 2, 15_000L);

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false
~~~

`equals` diễn tả **hai product có giá trị tương đương theo component**, trong khi `==` hỏi có phải **cùng một object** không.

### Value semantics phù hợp khi

- Cần so sánh input/output của hàm thuần.
- Dùng object làm khóa của map/set (khi component ổn định).
- Cần kiểm tra dữ liệu cũ/mới có khác nhau hay không.
- Muốn test hai phép biến đổi tạo cùng kết quả logic.

### Lưu ý về domain identity

Hai customer có cùng tên và ngày sinh **không nhất thiết là một khách hàng**. Một record `CustomerNameAndBirthday` có thể so bằng giá trị; còn một entity `Customer` có identity riêng như `CustomerId` và lifecycle. Việc dùng product type không có nghĩa mọi entity phải so equality theo mọi field.

**Phân biệt value object với entity dựa trên ngữ nghĩa**, không dựa trên `record` hay `class` đơn thuần.

## 27. Bất biến nông: một product có thể chứa dữ liệu mutable

Ví dụ:

~~~java
import java.util.List;

record ShoppingBasket(String customerId, List<OrderLine> lines) {}
~~~

Các field component của record không thể được gán lại sau constructor. Nhưng nếu caller đưa vào một `ArrayList` rồi sửa nó:

~~~java
List<OrderLine> working = new java.util.ArrayList<>();
working.add(new OrderLine("SKU-1", 1, 10_000L));

ShoppingBasket basket = new ShoppingBasket("C-1", working);
working.add(new OrderLine("SKU-2", 1, 20_000L));

System.out.println(basket.lines().size()); // 2
~~~

Về mặt cú pháp, `ShoppingBasket` là **product của customerId và list dòng hàng**, nhưng trạng thái quan sát được của nó **vẫn bị thay đổi qua alias**.

### Bảo vệ bằng defensive copy

~~~java
import java.util.List;
import java.util.Objects;

record ShoppingBasket(
    String customerId,
    List<OrderLine> lines
) {
    public ShoppingBasket {
        Objects.requireNonNull(customerId, "customerId");
        lines = List.copyOf(lines);
    }
}
~~~

Giờ `lines` là **snapshot danh sách không cho sửa qua API List**; sửa list nguồn về sau không đổi danh sách của basket. Vì `OrderLine` ở mục 9 chỉ chứa `String` và primitive bất biến, các phần tử cũng an toàn theo mô hình này.

### Copy ngoài không tự deep-copy

Nếu list chứa `MutableOrderLine` có setter, `List.copyOf` không clone từng phần tử. Caller còn giữ reference tới element có thể sửa số lượng mà basket nhìn thấy. **Muốn product là value bất biến sâu, tất cả thành phần mutable có thể quan sát phải được bảo vệ.**

## 28. Array và `Date`: bẫy trong record

Array là object mutable:

~~~java
record BinaryPayload(byte[] bytes) {}
~~~

Ngay cả khi field của record là final, caller có thể:

~~~java
byte[] original = {1, 2, 3};
BinaryPayload payload = new BinaryPayload(original);
original[0] = 9;

System.out.println(payload.bytes()[0]); // 9
~~~

Một cách đóng gói:

~~~java
import java.util.Arrays;
import java.util.Objects;

record BinaryPayload(byte[] bytes) {
    public BinaryPayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    // Nếu muốn value equality theo nội dung array:
    @Override
    public boolean equals(Object other) {
        return other instanceof BinaryPayload that &&
            Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

Mã này cố ý dùng field `bytes` trực tiếp bên trong record để `equals` không tạo bản clone qua accessor. Caller chỉ nhận clone của array, nên không thể sửa array bên trong bằng API thường.

### Vì sao cần `equals`/`hashCode` tùy chỉnh?

Record mặc định so array component theo **reference equality**, không so từng phần tử. Hai mảng khác object dù nội dung giống nhau có thể làm hai record không `equals`. Nếu mục tiêu là byte-sequence có value semantics, cần thiết kế equality theo nội dung như trên.

### Chi phí của việc copy

Clone mảng rất lớn ở cả input và output có chi phí thời gian/bộ nhớ. Đó là một trade-off an toàn có chủ đích. Nếu muốn zero-copy ở vùng nội bộ, phải thiết kế ownership và quyền truy cập riêng; không được giảm copy rồi tiếp tục quảng bá API là deeply immutable khi alias vẫn còn.

### Trường hợp `java.util.Date`

`Date` là mutable object. Một record có component `Date` vẫn có thể bị sửa qua một reference mà caller giữ:

~~~java
record LegacyEvent(java.util.Date happenedAt) {}

java.util.Date when = new java.util.Date();
LegacyEvent event = new LegacyEvent(when);
when.setTime(0L); // Thay đổi dữ liệu quan sát qua event.
~~~

Nếu miền chỉ cần một thời điểm, nên chuyển sang `Instant`:

~~~java
record Event(java.time.Instant happenedAt) {}

Event safe = new Event(when.toInstant());
~~~

`Instant` bất biến, nên đổi `when` sau khi dựng `Event` không làm `safe.happenedAt()` đổi. Nếu buộc phải dùng `Date` ở adapter cũ, phải có defensive copy tại những ranh giới nhận/trả reference và xác định equality theo ngữ nghĩa mong muốn.

## 29. Product type dùng làm khóa map: nội dung phải ổn định

Ví dụ khóa kết hợp:

~~~java
record InventoryKey(String warehouseId, Sku sku) {}

java.util.Map<InventoryKey, Integer> stock =
    new java.util.HashMap<>();

InventoryKey key = new InventoryKey(
    "WH-1",
    new Sku("SKU-7")
);

stock.put(key, 20);
System.out.println(
    stock.get(new InventoryKey("WH-1", new Sku("SKU-7")))
); // 20
~~~

`InventoryKey` biểu diễn tích:

\[
WarehouseId\times Sku
\]

và giá trị là số tồn kho của **một SKU tại một kho**. Một SKU có thể xuất hiện ở nhiều kho và một kho có thể chứa nhiều SKU, nên cặp này là một khóa miền hợp lý.

### Không dùng mutable component trong key

Nếu một component ảnh hưởng `equals`/`hashCode` bị sửa sau khi key được đưa vào `HashMap`, lookup có thể thất bại hoặc các invariant của map bị phá. **Kiểu tích có cấu trúc đúng chưa đủ; khóa phải ổn định về giá trị trong suốt thời gian lưu.**

### Rủi ro của khóa generic

~~~java
Pair<String, String> key = new Pair<>("WH-1", "SKU-7");
~~~

Mẫu generic có thể dùng được, nhưng `InventoryKey` ngăn vô tình đảo `sku` và `warehouseId` ở những API nhận type miền (đặc biệt khi sau này dùng `Sku` và `WarehouseId` thành record riêng). Nó còn có thể bổ sung chính sách validation tại một nơi.

## 30. Product type generic: khi sự tổng quát có ích

Một thuật toán `zip` kết hợp từng phần tử của hai danh sách:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

record Pair<A, B>(A first, B second) {}

static <A, B> List<Pair<A, B>> zip(
    List<A> left,
    List<B> right
) {
    Objects.requireNonNull(left, "left");
    Objects.requireNonNull(right, "right");

    int length = Math.min(left.size(), right.size());
    List<Pair<A, B>> working = new ArrayList<>(length);

    for (int index = 0; index < length; index++) {
        working.add(
            new Pair<>(left.get(index), right.get(index))
        );
    }

    return List.copyOf(working);
}
~~~

Ví dụ:

~~~java
List<Pair<String, Integer>> combined = zip(
    List.of("A", "B", "C"),
    List.of(10, 20)
);

System.out.println(combined);
// [Pair[first=A, second=10], Pair[first=B, second=20]]
~~~

Hợp đồng ở đây là **cắt theo chiều dài ngắn hơn**. Một số thư viện khác chọn báo lỗi nếu độ dài khác nhau hoặc dùng phần tử mặc định; không có một cách duy nhất đúng cho mọi `zip`.

### Đây là nơi Pair phát huy tác dụng

`zip` hoạt động trên mọi `A` và `B` mà không biết ý nghĩa miền. `Pair<A,B>` rõ hơn việc tạo `List<Object[]>` và ép kiểu tại điểm dùng.

### Tính bất biến cần được hiểu theo tầng

Kết quả `List.copyOf` không thể sửa cấu trúc list; `Pair` không có setter. Nhưng nếu `A` hoặc `B` là các object mutable, giá trị được cặp tham chiếu tới vẫn có thể thay đổi. Thuật toán generic không thể **deep copy** mọi loại `A,B` mà không có hợp đồng bổ sung.

## 31. Record lồng và record cục bộ trong Java 17

Để tổ chức kiểu tích theo phạm vi dùng, Java có thể khai báo **nested record** hoặc **local record**:

~~~java
final class Geometry {
    record Point(int x, int y) {}

    static long squaredDistance(Point a, Point b) {
        long dx = (long) b.x() - a.x();
        long dy = (long) b.y() - a.y();
        return Math.addExact(
            Math.multiplyExact(dx, dx),
            Math.multiplyExact(dy, dy)
        );
    }
}
~~~

Nested record là **implicitly static**; nó không cần giữ tham chiếu đến instance `Geometry`.

Local record:

~~~java
static String formatLocation(int x, int y) {
    record Coordinate(int x, int y) {}

    Coordinate point = new Coordinate(x, y);
    return "(" + point.x() + ", " + point.y() + ")";
}
~~~

`Coordinate` chỉ tồn tại trong **phạm vi khai báo method**. Hữu ích khi một phép tính cần cấu trúc trung gian có tên nhưng không nên trở thành API công khai.

### Cẩn thận không biến local record thành nơi giấu domain model

Nếu `Coordinate` được nhiều method sử dụng hoặc có nhiều invariant, hãy đặt nó ở nơi dùng chung phù hợp. Nếu chỉ hỗ trợ một thuật toán ngắn, local record tránh làm phình API.

## 32. Java 17 chưa hỗ trợ record patterns ổn định

Trong Java 17, ta có thể lấy thành phần qua accessor:

~~~java
Geometry.Point point = new Geometry.Point(4, 7);

int x = point.x();
int y = point.y();
~~~

Và có thể pattern-match **kiểu** với `instanceof`:

~~~java
static String describe(Object candidate) {
    if (candidate instanceof Geometry.Point point) {
        return point.x() + ", " + point.y();
    }
    return "not a point";
}
~~~

Nhưng cú pháp **record deconstruction pattern** kiểu:

~~~java
// Không phải cú pháp Java 17 ổn định:
// if (candidate instanceof Geometry.Point(int x, int y)) { ... }
~~~

chưa có trong Java 17 thông thường. Đừng trộn ví dụ của Java 21+ về record patterns/pattern-switch vào mã ghi rõ `javac --release 17`.

### Lấy component bằng accessor là đủ

Phần lớn mục đích học kiểu tích — dựng record, chiếu component, tạo bản mới, truyền vào hàm thuần — đều **không cần cú pháp destructuring đặc biệt**. Đừng lầm cú pháp đẹp hơn ở phiên bản mới với việc thay đổi bản chất kiểu tích.

## 33. Public API và thay đổi product type theo thời gian

Giả sử phiên bản đầu của một API:

~~~java
record CustomerSummary(String id, String displayName) {}
~~~

Sau này thêm trường `loyaltyTier`:

~~~java
record CustomerSummary(
    String id,
    String displayName,
    String loyaltyTier
) {}
~~~

Một thay đổi trông đơn giản có thể ảnh hưởng:

- Mọi lời gọi `new CustomerSummary(id,name)`.
- Những phép ánh xạ JSON/database đã giả định hai trường.
- Những nơi dùng `equals`/`hashCode` làm key/cache.
- Kiểm thử snapshot và code so sánh các kết quả.
- Các consumer dùng reflection hoặc schema đã công bố.

**Thay đổi số thành phần của một kiểu tích là thay đổi cấu trúc type và có thể là thay đổi hợp đồng API**, không đơn thuần thêm một property ở implementation.

### Hướng thiết kế khi schema thay đổi

- Tạo factory/adapter cho đầu vào legacy, có chính sách mặc định rõ.
- Tách domain model khỏi wire format/schema khi vòng đời khác nhau.
- Dùng record mới cho version API mới nếu thay đổi không tương thích.
- Chỉ thêm default ở chỗ **ý nghĩa nghiệp vụ thực sự hợp lệ**.
- Giữ domain invariants ở constructor/factory, không rải check trong controller.

### Phụ thuộc serialization

Các thư viện JSON/ORM có chiến lược hỗ trợ Java record khác nhau theo phiên bản. Đừng khẳng định chỉ cần thêm component là mọi JSON reader/writer vẫn compatible. Cần **contract tests tại boundary** với mapper thực tế và dữ liệu của phiên bản cũ.

## 34. Hiệu năng: nhiều object nhỏ không tự có nghĩa “chậm”

Product types dùng record có thể tạo thêm một số object trung gian. Ví dụ:

~~~java
ProductLine line = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(2),
    new UnitPrice(10_000L)
);
~~~

So với ba biến primitive:

~~~java
String sku = "SKU-7";
int quantity = 2;
long unitPriceCents = 10_000L;
~~~

cách thứ nhất cấp phát value objects theo cú pháp. Nhưng hiệu năng thực tế còn phụ thuộc:

- JVM/JIT có inline hoặc loại bỏ allocation không escape hay không.
- Kích thước workload và tần suất gọi.
- Boxing/unboxing và cấu trúc collections.
- GC throughput, latency, retained memory và cache locality.
- Mức chi phí của nghiệp vụ/I/O so với chi phí tạo record.

Không có một con số cố định kiểu “record tốn 20%” áp dụng cho mọi ứng dụng.

### Khi product mang lại lợi ích vượt chi phí

- Giảm lỗi đảo tham số.
- Tập trung validation vào một constructor.
- Tạo test oracle dễ đọc.
- Cho phép lưu snapshot bất biến.
- Dễ review một API vì kiểu của các thành phần biểu đạt nghĩa.

### Khi cần đo trước khi tối ưu

Với vòng lặp xử lý hàng triệu điểm hoặc telemetry samples trong một hot path, **đại diện dữ liệu object** có thể đáng được đánh giá với primitive arrays, specialized structures hoặc những cách lưu trữ khác. Hãy giữ cùng semantics, dùng JMH hoặc profiling để đo throughput, allocation, heap, GC theo workload.

**Mục tiêu thiết kế là tối ưu chất lượng tổng thể**, không cực tiểu số lượng `new` bất kể code còn dễ đúng và dễ bảo trì hay không.

## 35. Case study: từ dữ liệu phẳng sang mô hình dòng đơn hàng

Một hệ thống ban đầu nhận hàm:

~~~java
static long calculate(
    String sku,
    int quantity,
    long unitPriceCents,
    boolean hasDiscount,
    String currencyCode
) {
    // Logic nghiệp vụ chưa được mô hình hóa rõ.
    throw new UnsupportedOperationException("illustrative");
}
~~~

Những vấn đề:

1. `sku`, `quantity`, `unitPriceCents` là một **dòng hàng**, nhưng chỉ xuất hiện như ba tham số rời.
2. `hasDiscount` không diễn đạt **chính sách nào** và ngưỡng nào.
3. `currencyCode` cần đi cùng đơn giá để tránh cộng nhầm tiền khác đơn vị.
4. Không có invariant ở boundary.
5. Hàm chỉ trả `long` nên mất thông tin subtotal/discount.

Một thiết kế tốt hơn có thể là:

~~~java
record DiscountPolicy(
    long thresholdMinorUnits,
    int percent
) {
    public DiscountPolicy {
        if (thresholdMinorUnits < 0L ||
            percent < 0 || percent > 100) {
            throw new IllegalArgumentException("invalid policy");
        }
    }
}

record PricedOrderLine(
    ProductLine source,
    PriceBreakdown breakdown
) {}
~~~

Với một currency cố định đã được quy định ở boundary, `ProductLine` nhận dạng dòng, `DiscountPolicy` mô tả chính sách và `PriceBreakdown` báo cả ba số tiền. Nếu hệ thống thật hỗ trợ nhiều currency, cần đổi `UnitPrice` hoặc dùng `Money` có currency và quy tắc scale, không thể **giữ `long cents` rồi bỏ qua mã currency**.

### Product type không giải quyết hết nghiệp vụ

Trong một giao dịch thật còn có tồn kho, giảm giá theo khách hàng, concurrency, transaction và external I/O. Các vấn đề đó cần **hợp đồng và boundary tương ứng**. Product type chỉ làm dữ liệu đi qua các phép tính trở nên rõ ràng, không tự cung cấp atomic update hay idempotency.

### Một pipeline theo vai trò

~~~text
RawOrderLine (chuỗi từ API)
       │ parse / normalize / validate
       ▼
ProductLine (giá trị miền hợp lệ)
       │ price với DiscountPolicy
       ▼
PriceBreakdown (product của ba giá trị)
       │ kết hợp source + breakdown
       ▼
PricedOrderLine (product lồng nhau)
       │ persist / publish (boundary I/O)
       ▼
Database / external system
~~~

Các kiểu có tên giúp ngăn **lẫn dữ liệu thô với dữ liệu đã hợp lệ**, đồng thời các hàm thuần có thể kiểm thử mà không cần server thật.

## 36. Chương trình Java 17 tự chứa để thực hành

Đoạn này chứa đầy đủ khai báo và một phương thức `main` để xác minh ý tưởng **tích nhiều thành phần → tính toán → product kết quả → snapshot bất biến**. Lưu thành `ProductTypeLab.java`, không cần thư viện ngoài hoặc preview features.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class ProductTypeLab {
    private ProductTypeLab() {}

    record Sku(String value) {
        Sku {
            Objects.requireNonNull(value, "value");
            value = value.strip().toUpperCase(Locale.ROOT);
            if (!value.matches("[A-Z0-9-]+")) {
                throw new IllegalArgumentException("invalid SKU");
            }
        }
    }

    record Quantity(int value) {
        Quantity {
            if (value <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }
        }
    }

    record UnitPrice(long cents) {
        UnitPrice {
            if (cents < 0L) {
                throw new IllegalArgumentException(
                    "unit price must be nonnegative"
                );
            }
        }
    }

    record ProductLine(
        Sku sku,
        Quantity quantity,
        UnitPrice unitPrice
    ) {
        ProductLine {
            Objects.requireNonNull(sku, "sku");
            Objects.requireNonNull(quantity, "quantity");
            Objects.requireNonNull(unitPrice, "unitPrice");
        }
    }

    record PriceBreakdown(
        long subtotalCents,
        long discountCents,
        long payableCents
    ) {
        PriceBreakdown {
            if (subtotalCents < 0L ||
                discountCents < 0L ||
                payableCents < 0L ||
                discountCents > subtotalCents) {
                throw new IllegalArgumentException(
                    "invalid breakdown"
                );
            }
            if (payableCents !=
                Math.subtractExact(subtotalCents, discountCents)) {
                throw new IllegalArgumentException(
                    "inconsistent breakdown"
                );
            }
        }
    }

    record PricingReport(
        ProductLine source,
        PriceBreakdown breakdown,
        String rule
    ) {
        PricingReport {
            Objects.requireNonNull(source, "source");
            Objects.requireNonNull(breakdown, "breakdown");
            Objects.requireNonNull(rule, "rule");
        }
    }

    record Basket(List<ProductLine> lines) {
        Basket {
            lines = List.copyOf(lines);
        }
    }

    static long subtotalCents(ProductLine line) {
        Objects.requireNonNull(line, "line");
        return Math.multiplyExact(
            (long) line.quantity().value(),
            line.unitPrice().cents()
        );
    }

    static PriceBreakdown price(ProductLine line) {
        long subtotal = subtotalCents(line);
        long discount = subtotal >= 100_000L
            ? subtotal / 10L
            : 0L;
        long payable = Math.subtractExact(subtotal, discount);
        return new PriceBreakdown(subtotal, discount, payable);
    }

    static PricingReport report(ProductLine line) {
        PriceBreakdown b = price(line);
        String rule = b.discountCents() > 0L
            ? "DISCOUNT_10_PERCENT"
            : "NO_DISCOUNT";
        return new PricingReport(line, b, rule);
    }

    static ProductLine withQuantity(
        ProductLine source,
        int quantity
    ) {
        Objects.requireNonNull(source, "source");
        return new ProductLine(
            source.sku(),
            new Quantity(quantity),
            source.unitPrice()
        );
    }

    static long sumPayableCents(
        List<PricingReport> reports
    ) {
        return reports.stream()
            .mapToLong(r -> r.breakdown().payableCents())
            .reduce(0L, Math::addExact);
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        ProductLine a = new ProductLine(
            new Sku(" sku-a "),
            new Quantity(2),
            new UnitPrice(60_000L)
        );
        ProductLine b = new ProductLine(
            new Sku("SKU-B"),
            new Quantity(1),
            new UnitPrice(10_000L)
        );

        require(a.sku().value().equals("SKU-A"), "SKU normalized");

        PriceBreakdown amountsA = price(a);
        require(amountsA.subtotalCents() == 120_000L, "subtotal");
        require(amountsA.discountCents() == 12_000L, "discount");
        require(amountsA.payableCents() == 108_000L, "payable");

        List<ProductLine> source = new ArrayList<>();
        source.add(a);
        source.add(b);

        Basket basket = new Basket(source);
        source.add(
            new ProductLine(
                new Sku("SKU-C"),
                new Quantity(1),
                new UnitPrice(5_000L)
            )
        );

        require(basket.lines().size() == 2, "defensive copy");

        List<PricingReport> reports = basket.lines().stream()
            .map(ProductTypeLab::report)
            .toList();

        long total = sumPayableCents(reports);
        require(total == 118_000L, "total");

        ProductLine revised = withQuantity(a, 3);
        require(a.quantity().value() == 2, "old unchanged");
        require(revised.quantity().value() == 3, "new quantity");

        boolean rejectedInvalid = false;
        try {
            new Quantity(0);
        } catch (IllegalArgumentException expected) {
            rejectedInvalid = true;
        }
        require(rejectedInvalid, "invalid quantity rejected");

        boolean rejectedMutation = false;
        try {
            basket.lines().add(b);
        } catch (UnsupportedOperationException expected) {
            rejectedMutation = true;
        }
        require(rejectedMutation, "unmodifiable snapshot");

        System.out.println("firstSku = " + a.sku().value());
        System.out.println(
            "firstPayableCents = " + amountsA.payableCents()
        );
        System.out.println("totalPayableCents = " + total);
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

Lệnh chạy:

~~~bash
javac --release 17 ProductTypeLab.java
java ProductTypeLab
~~~

Kết quả mong đợi:

~~~text
firstSku = SKU-A
firstPayableCents = 108000
totalPayableCents = 118000
ALL CHECKS PASSED
~~~

### Những điều chương trình kiểm tra

1. Một `ProductLine` thật sự chứa cả SKU, quantity và unit price.
2. `Sku`/`Quantity`/`UnitPrice` chặn các giá trị không hợp lệ theo policy.
3. `PriceBreakdown` giữ ba số tiền và invariant quan hệ giữa chúng.
4. Hai `ProductLine` khác nhau tạo các `PricingReport` bất biến.
5. `Basket` chụp snapshot danh sách; sửa list nguồn không làm basket thay đổi.
6. Cập nhật quantity tạo một `ProductLine` mới, không sửa giá trị cũ.
7. Kết quả từng dòng và tổng tiền khớp expected độc lập.

### Phân biệt minh họa với mã production

Đây là một bài tập nhỏ về **kiểu tích**; nó giả định đơn vị tiền là cent trong một currency thống nhất, chính sách giảm 10% ở ngưỡng 100.000 cent và không có tác dụng phụ. Hệ thống thương mại thật cần kiểm tra currency, taxes, stock reservation, discounts per-customer, authorization, persistence, refund và các chính sách quan sát lỗi khác.

**Chương trình đã cung cấp lệnh biên dịch để người học tự chạy; phần soạn bài này không ngầm khẳng định đã thực thi compiler hoặc integration tests.**

## 37. Kiểm thử product type: hình dạng, bất biến và phép tính

Một product type có tên không có nhiều giá trị nếu constructor cho tạo trạng thái sai hoặc các hàm sử dụng nó bỏ qua hợp đồng. Hãy viết test theo **các lớp rủi ro**.

### Nhóm A — thành phần được giữ đúng

~~~java
ProductLine line = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(3),
    new UnitPrice(12_500L)
);

if (!line.sku().value().equals("SKU-7") ||
    line.quantity().value() != 3 ||
    line.unitPrice().cents() != 12_500L) {
    throw new AssertionError("product components");
}
~~~

### Nhóm B — constructor loại input sai

~~~java
boolean invalidQuantity = false;

try {
    new Quantity(-1);
} catch (IllegalArgumentException expected) {
    invalidQuantity = true;
}

if (!invalidQuantity) {
    throw new AssertionError("negative quantity accepted");
}
~~~

Các trường hợp khác: SKU rỗng/không đúng mẫu, đơn giá âm, `ProductLine` nhận null ở bất cứ thành phần nào, `PriceBreakdown` có discount lớn hơn subtotal.

### Nhóm C — equality theo giá trị

~~~java
ProductLine one = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(3),
    new UnitPrice(12_500L)
);

ProductLine two = new ProductLine(
    new Sku("SKU-7"),
    new Quantity(3),
    new UnitPrice(12_500L)
);

if (!one.equals(two) ||
    one.hashCode() != two.hashCode()) {
    throw new AssertionError("value semantics");
}
~~~

Kiểm tra `hashCode` đi cùng `equals` rất quan trọng nếu product được dùng làm key. Không yêu cầu **hai giá trị khác nhau phải có hashCode khác nhau**: hash collision vẫn hợp lệ.

### Nhóm D — kết quả nhiều thành phần đúng quan hệ

~~~java
PriceBreakdown breakdown = price(one);

if (breakdown.subtotalCents() != 37_500L ||
    breakdown.discountCents() != 0L ||
    breakdown.payableCents() != 37_500L) {
    throw new AssertionError("pricing output");
}
~~~

Test nên có **mốc ngưỡng** 99.999, 100.000 và 100.001 cent theo policy; khi subtotal quá lớn phải bắt overflow rõ, không chấp nhận wraparound.

## 38. Property tests: luật của product và của domain

Ngoài test từng ví dụ, ta có thể nêu các **tính chất** đúng cho mọi giá trị trong miền được xác định.

### Luật 1 — dựng rồi chiếu thành phần

Với một record đơn giản:

\[
\pi_1(pair(a,b))=a,\quad
\pi_2(pair(a,b))=b.
\]

Trong Java:

~~~java
Pair<Integer, String> pair = new Pair<>(7, "A");

if (pair.first() != 7 ||
    !pair.second().equals("A")) {
    throw new AssertionError("projections");
}
~~~

Với constructor có **normalization**, luật phải điều chỉnh. `new Sku(" sku-a ").value()` bằng `"SKU-A"`, không phải chuỗi gốc: đó là một **biến đổi có chủ đích**, không phải bug của projection.

### Luật 2 — dựng lại từ thành phần không đổi giá trị

Với một product hợp lệ:

~~~java
ProductLine sameValue = new ProductLine(
    line.sku(),
    line.quantity(),
    line.unitPrice()
);

if (!sameValue.equals(line)) {
    throw new AssertionError("round trip");
}
~~~

Luật này dựa trên **value semantics** của record và component bất biến. Không suy nó tự đúng với component array/mutable object có equality bất thường.

### Luật 3 — cập nhật một thành phần giữ những thành phần khác

Với `withQuantity(line, next)`:

\[
sku(after)=sku(before),
\]

\[
unitPrice(after)=unitPrice(before),
\]

\[
quantity(after)=next.
\]

Trong miền `next>0`, test thêm rằng `before` không thay đổi.

### Luật 4 — giá tiền có quan hệ nội bộ

Với `PriceBreakdown` hợp lệ:

\[
payable=subtotal-discount,
\]

\[
0\le discount\le subtotal.
\]

Nếu tính theo `long`, cần dùng số học checked và xác định tiền đề **không overflow** khi sinh input ngẫu nhiên.

### Luật 5 — snapshot ngăn mutation nguồn

~~~java
List<ProductLine> source = new java.util.ArrayList<>();
source.add(line);

Basket basket = new Basket(source);
source.clear();

if (basket.lines().size() != 1) {
    throw new AssertionError("source alias leaked");
}
~~~

Đó là một tính chất quan trọng cho product chứa collection. `List.copyOf` chỉ bảo đảm snapshot collection ngoài; để kiểm tra **bất biến sâu**, phải xét các element type.

### Không chỉ so hai implementation với nhau

Nếu hai hàm tính tổng cùng mắc một lỗi giảm giá, kiểm tra `f(x)==g(x)` vẫn pass. Hãy có **expected độc lập từ chính sách**, ví dụ dòng 2 × 60.000 phải có subtotal 120.000, discount 12.000, payable 108.000.

## 39. Ma trận ra quyết định: record, Pair, array hay class?

| Nhu cầu | Cách nên cân nhắc | Lý do |
| --- | --- | --- |
| Giá trị nghiệp vụ có vài trường | `record DomainType(...)` | Tên kiểu/field, equality, validation |
| Kết quả nhiều thành phần có ý nghĩa | `record ResultDetails(...)` | Tránh index và ép kiểu |
| Hai giá trị tạm trong thuật toán generic | `Pair<A,B>` | Không cần tạo tên miền giả |
| Ghép dữ liệu theo khóa/value của map | `Map.Entry<K,V>` nếu đúng nghĩa entry | Đúng ngữ cảnh cấu trúc map |
| Phân biệt các trạng thái thay thế | `sealed interface`/enum | Cần sum type, không phải product với cờ/null |
| Collection nhiều bản ghi | `List<DomainRecord>` | Mỗi phần tử là một product có kiểu |
| Khóa theo nhiều chiều | `record CompositeKey(...)` | Equality/hashCode theo giá trị ổn định |
| Một cấu trúc mutable có identity/lifecycle | `class` có encapsulation | Record không thay thế mọi entity |
| Cấu trúc có array/buffer mutable | Record có defensive copy hoặc class chuyên biệt | Giữ ownership rõ |
| Kênh dữ liệu tối ưu cực nóng | Primitive/specialized representation sau đo | Có thể giảm allocation với trade-off clarity |
| API nhận nhiều trường thường đi cùng | Record input có nghĩa | Tránh parameter clumps |
| Thuật toán chỉ cần 2 số tạm | Hai biến local | Không tạo object không mang ý nghĩa |

### Một quy trình lựa chọn ngắn

1. Hỏi **giá trị này biểu diễn điều gì** trong miền.
2. Hỏi **các thành phần cùng tồn tại hay thay thế nhau**.
3. Nếu cùng tồn tại, liệt kê **trường, kiểu và invariant**.
4. Kiểm tra xem có nhóm con có ý nghĩa để lồng product không.
5. Quyết định **public API** hay kiểu local để chọn tên và compatibility.
6. Bảo vệ null, mutable component và các bất biến.
7. Viết test lỗi/giá trị trước khi tối ưu.

**Product type tốt là kiểu có tên phù hợp với sự thật của miền, không phải chỉ là gói nhiều biến lại cho ít tham số.**

## 40. Những lỗi tư duy và thiết kế thường gặp

| Ngộ nhận | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Product type là phép nhân số.” | Hiểu sai `A×B` | Nhìn như tập cặp giá trị |
| “Product là một trong nhiều lựa chọn.” | Nhầm product với sum | Product có **cả hai**, sum chọn **một biến thể** |
| “Cứ có hai field là nên dùng Pair.” | Domain API mơ hồ | Dùng record có tên nếu có ý nghĩa |
| “Pair luôn là anti-pattern.” | Tạo class giả cho thuật toán generic | Dùng Pair khi hai giá trị thực sự positional |
| “Record tự bất biến sâu.” | Mutable component bị sửa qua alias | Defensive copy/immutable elements |
| “`final` trên field làm array bất biến.” | Array vẫn có thể bị sửa | Clone/ownership rõ |
| “`List.copyOf` deep-copy mọi element.” | Mutable element vẫn thay đổi | Freeze/copy element |
| “Unmodifiable view là snapshot.” | Sửa nguồn vẫn đổi view | Snapshot theo hợp đồng khi cần |
| “Record equals so array theo nội dung.” | Hai payload cùng bytes không equals | Custom equality/hashCode hoặc value representation |
| “Mọi product có constructor đều hợp lệ.” | SKU rỗng, quantity âm | Invariant trong constructor/factory |
| “Tên `Validated` đủ chặn lỗi.” | Có thể dựng trạng thái sai | Kiểm tra bằng logic và test |
| “Hai trường individually valid thì cặp valid.” | TimeWindow start sau end | Kiểm tra quan hệ giữa các trường |
| “Không thể có trạng thái sai vì dùng nhiều boolean.” | Tích tạo tổ hợp không mong muốn | Sum type/enum khi mutually exclusive |
| “Mọi record là entity.” | Sai equality theo identity nghiệp vụ | Phân biệt value object/entity |
| “Mọi entity phải là record.” | Bỏ qua lifecycle/identity/state | Chọn class/value theo miền |
| “Đổi chỗ hai trường cùng type không sao.” | City và postal code bị tráo | Tên kiểu, factory, value objects |
| “Đẳng cấu A×B ≅ B×A nghĩa code Java hoán đổi tự động.” | Sai type/schema/đơn vị | Conversion rõ và có test |
| “`Money(USD,100)` tương đương `Money(JPY,100)`.” | Trộn đơn vị | Kiểm tra currency và scale |
| “Chỉ cần `long cents` cho mọi loại tiền.” | Nhầm đơn vị của currency | Money có currency và policy |
| “Product tự bảo đảm không overflow.” | Số tiền tính sai | `Math.*Exact` và policy lỗi |
| “Để nhiều nullable fields diễn đạt status.” | Nhiều tổ hợp vô nghĩa | Sealed sum type |
| “Thay quantity nên sửa record cũ.” | Phá value semantics | Tạo bản record mới |
| “Thêm field vào public record luôn backward-compatible.” | Caller/schema cũ hỏng | Versioning và contract tests |
| “Nested record giữ outer instance.” | Hiểu sai lifetime | Nested record implicitly static |
| “Java 17 có record pattern stable.” | Ví dụ không compile | Dùng accessor + instanceof type pattern |
| “Nhiều value object chắc chắn chậm.” | Tối ưu sớm không có số liệu | Đo workload, xét lỗi thiết kế |
| “Pure function không thể ném exception.” | Hiểu sai hợp đồng | Hàm thuần vẫn có lỗi xác định |
| “Chỉ cần test happy path.” | Bỏ null, overflow, equality, aliasing | Test giá trị và invariant |

**Đánh giá thiết kế bằng điều kiện có thể kiểm chứng:** giá trị nào được tạo, trạng thái nào bị chặn, ai có quyền sửa component, và các phép biến đổi có giữ nguyên hợp đồng hay không.

## 41. Bài tập thực hành

Tất cả bài tập ưu tiên **Java 17**. Với mỗi bài, hãy ghi rõ **hình dạng kiểu, giá trị hợp lệ, cách dựng/chiếu, bất biến, test lỗi và kết quả mong đợi**. Các đoạn cần viết code nên dùng `record` hoặc `sealed interface` khi phù hợp; không tự đưa thêm thư viện ngoài chỉ để có `Pair`.

### Bài 1 — Liệt kê giá trị của một tích

Cho `Size = {S,M,L}` và `Color = {RED,BLUE}`. Viết toàn bộ các cặp trong `Size×Color`, đếm bằng công thức `|A×B|`. Dùng Java enum và record `Variant(Size size,Color color)` để tạo danh sách sáu tổ hợp.

**Tự kiểm tra:** có đúng `3×2=6` giá trị khác nhau nếu hai enum không có ràng buộc khác.

### Bài 2 — Tạo và chiếu một điểm

Viết `record Point(int x,int y)`, dựng hai điểm và lấy `x()`/`y()`. Tính bình phương khoảng cách bằng `long` và checked arithmetic. Test `Point(0,0)` đến `Point(3,4)` cho kết quả `25`. Phân biệt với khoảng cách Euclid `5`.

### Bài 3 — Product hay sum?

Phân loại các tình huống:

1. Địa chỉ có street và city.
2. Kết quả parse thành công hoặc lỗi.
3. Thẻ thanh toán có number và expiry.
4. Task đang `Pending`, `Succeeded` hoặc `Failed`.
5. Hóa đơn có nhiều dòng và tổng tiền.

Với mỗi trường hợp, vẽ một product, một sum hoặc **sum of products** thích hợp. Giải thích câu hỏi “cùng tồn tại hay thay thế nhau?”.

### Bài 4 — Đổi Pair thành kiểu miền

Một API trả `Pair<String,Integer>` với `first=sku`, `second=quantity`. Tạo record `StockCount(Sku sku,Quantity quantity)`, sửa hàm và unit tests. So sánh sự rõ nghĩa của hai chữ ký.

### Bài 5 — Parameter clumps

Một hàm nhận recipient name, street, city, postal code, country. Thiết kế `PostalAddress` và `Recipient`, refactor chữ ký và điểm gọi. Thử đảo city/postal code khi cả hai còn là `String`; đề xuất factory hoặc value type bổ sung nếu cần chặn nhầm tốt hơn.

### Bài 6 — Constructor giữ bất biến

Viết `record Quantity(int value)` và `record UnitPrice(long cents)`. Từ chối quantity `<=0` và giá âm. Test biên `1`, `0`, `-1`, `Long.MAX_VALUE`. Tại sao đơn giá `0` có thể hợp lệ trong một số chính sách nhưng quantity `0` không hợp lệ ở bài này?

### Bài 7 — Product có bất biến quan hệ

Viết `record TimeWindow(Instant start,Instant end)` chấp nhận chỉ khi `start.isBefore(end)`. Kiểm tra các ca start trước end, bằng nhau và sau end. Phân biệt valid component với valid pair.

### Bài 8 — Dữ liệu thô và dữ liệu đã xác minh

Thiết kế `RawOrderLine(String sku,String quantityText,String priceText)` và `ProductLine(Sku,Quantity,UnitPrice)`. Viết pipeline parse/validate. Phải có cách báo `NOT_INTEGER`, `NOT_POSITIVE` và `INVALID_SKU` rõ; không tạo ProductLine chứa placeholder null để biểu diễn lỗi.

### Bài 9 — Trả ba kết quả có tên

Tính subtotal, discount và payable cho một `ProductLine` theo chính sách 10% ở ngưỡng 100.000 cent. Trả `PriceBreakdown` thay vì `long[]`. Với số lượng `2`, đơn giá `60.000`, expected: `120.000`, `12.000`, `108.000`.

### Bài 10 — Chặn kết quả mâu thuẫn

Trong `PriceBreakdown`, từ chối `discount > subtotal`, số âm và `payable != subtotal-discount`. Viết một test constructor thành công và ít nhất ba test constructor thất bại.

### Bài 11 — Overflow là lỗi tính, không phải lỗi dựng mọi sản phẩm

Cho `Quantity(2)`, `UnitPrice(Long.MAX_VALUE)`. Các component vẫn hợp lệ theo policy miền, nhưng phép nhân sẽ overflow. Phải phân biệt lỗi do **hạn chế biểu diễn của phép tính** và lỗi quantity âm. Tại sao không nên để phép nhân wrap rồi trả số âm như một giá hợp lệ?

### Bài 12 — Money và đơn vị tiền

Thiết kế `Money(Currency,long minorUnits)`, viết `addMoney` chỉ cộng khi currency trùng và dùng `Math.addExact`. Thử USD + USD và USD + JPY. Thảo luận vì sao `minorUnits` không luôn có hai chữ số thập phân ở mọi currency.

### Bài 13 — Product lồng nhau

Viết `ShippingLabel(String recipient,PostalAddress address)` và một phiên bản record phẳng năm trường. Lập bảng ưu/nhược theo reuse, validation, JSON schema và số accessor ở điểm dùng. Không khẳng định nested luôn tốt hơn.

### Bài 14 — A×B và B×A

Viết `Pair<A,B>` và hàm:

~~~java
static <A, B> Pair<B, A> swap(Pair<A, B> input) {
    return new Pair<>(input.second(), input.first());
}
~~~

Kiểm tra `swap(swap(pair)).equals(pair)` với các component ổn định. Giải thích tại sao hoán đổi dữ liệu không có nghĩa có thể hoán đổi tùy tiện hai trường cùng type nhưng khác ý nghĩa nghiệp vụ.

### Bài 15 — Associativity về cấu trúc

Tạo `Pair<Pair<String,Integer>,Boolean>` và chuyển sang `Pair<String,Pair<Integer,Boolean>>` mà không mất dữ liệu. Viết hàm inverse và test round-trip. Chỉ ra vì sao hai kiểu lồng không tự gán qua lại trong Java.

### Bài 16 — Kiểu Unit

Tạo `enum Unit { INSTANCE }` và `record ActionResult(String actionId,Unit done)`. Giải thích vì sao Unit có **đúng một giá trị**, khác kiểu không có giá trị; so với phương thức trả `void` trong Java.

### Bài 17 — Tích của hai boolean

Liệt kê bốn trạng thái `ShippingFlags(boolean shipped,boolean cancelled)`. Nếu hệ thống cấm cả shipped và cancelled cùng true, đề xuất enum/sealed type ba trạng thái. Trường hợp nào hai boolean **độc lập thực sự** và product là lựa chọn tốt?

### Bài 18 — Currying và Product input

Viết ba dạng phép cộng: `BiFunction<Integer,Integer,Integer>`, `Function<IntPair,Integer>` và `Function<Integer,Function<Integer,Integer>>`. Dùng input `(10,5)`, xác minh cả ba ra `15`. Nêu lúc nào dùng partial application để tạo hàm `addTen`.

### Bài 19 — Cập nhật một trường bất biến

Viết `withQuantity(ProductLine,int)`. Dùng giá trị ban đầu quantity `2`, tạo bản quantity `3`, xác nhận cả hai tồn tại độc lập và SKU/đơn giá giữ nguyên. Gọi với quantity `0` để kiểm tra invariant.

### Bài 20 — Defensive copy của List

Tạo `record Basket(List<ProductLine> lines)` với compact constructor `lines=List.copyOf(lines)`. Cho caller giữ một `ArrayList` nguồn và sửa sau khi tạo Basket. Kiểm tra Basket không đổi; thử `basket.lines().add(...)` và xác minh bị từ chối.

### Bài 21 — Array và equality

Viết `record BinaryPayload(byte[] bytes)` với clone ở constructor và accessor, định nghĩa equality/hashCode theo nội dung bằng `Arrays.equals`/`Arrays.hashCode`. Tạo hai array có nội dung giống nhau nhưng identity khác; xác minh payloads bằng nhau và thay đổi array gốc không ảnh hưởng.

### Bài 22 — Khóa tổng hợp cho tồn kho

Tạo `record InventoryKey(WarehouseId warehouse,Sku sku)` với hai thành phần bất biến. Dùng làm key của `HashMap`, kiểm tra hai giá trị cùng warehouse+sku cho cùng lookup. Giải thích vì sao component mutable có hash thay đổi làm sai giả định của map.

### Bài 23 — Java 17 và phạm vi của record

Viết nested record `Geometry.Point` và local record `Coordinate` trong một phương thức. Sử dụng `instanceof Point point` để đọc accessor. Giải thích vì sao `instanceof Point(int x,int y)` không là cú pháp ổn định của Java 17.

### Bài 24 — Review mô hình miền có nhiều trạng thái

Một API trả:

~~~java
record Response(
    boolean success,
    String value,
    String errorCode,
    String errorMessage
) {}
~~~

Hãy chỉ ra các tổ hợp sai có thể được tạo; refactor thành sum type `Success(ResultPayload) | Failure(ErrorDetails)`, trong đó mỗi biến thể có một product type riêng. Viết ít nhất ba test chứng minh API mới không cho caller tạo “success nhưng có errorCode” theo cách thông thường.

### Bài 25 — Thử nghiệm hiệu năng có kiểm soát

Tạo hai implementation xử lý một triệu dòng nhỏ:

1. Các product records có tên và hàm thuần.
2. Representation primitive hoặc mảng chuyên biệt.

Giữ cùng giá trị đầu ra, cùng chính sách overflow, đo allocation/throughput bằng benchmark phù hợp, không dùng một lần chạy `System.nanoTime()` chưa warm-up để kết luận. Liệt kê trade-off về rõ nghĩa và lỗi dễ ngăn.

### Bài 26 — Viết đề xuất thiết kế

Chọn một use case của chính bạn (địa chỉ, đơn hàng, tọa độ, kết quả phân tích hoặc cấu hình). Lập một tài liệu ngắn:

- Các thành phần nào **cùng tồn tại**?
- Type của từng thành phần là gì?
- Những tổ hợp nào không hợp lệ?
- Có trạng thái nào **loại trừ nhau** cần sum type không?
- Product phẳng hay lồng? Vì sao?
- Có mutable component và alias nào cần bảo vệ không?
- Cần những phép tính thuần hoặc phép trả nhiều kết quả nào?
- Test nào chứng minh constructor, equality, conversion và error boundary?

## 42. Checklist trước khi đưa product type vào API

1. **Giá trị đang biểu diễn khái niệm miền nào?** Có tên rõ hơn `Pair` không?
2. **Các trường có đồng thời tồn tại không?** Hay là các biến thể loại trừ nhau?
3. **Đã phân biệt product với sum chưa?** Không dùng nhiều cờ/null cho các state thay thế.
4. **Số tổ hợp giá trị có tạo ra trạng thái vô nghĩa không?** Có thể giới hạn bằng constructor hoặc sum type?
5. **Mỗi thành phần có đúng kiểu không?** Mã định danh, quantity, tiền, thời gian, đơn vị?
6. **Tham số cùng type có dễ bị đảo không?** Có cần value object hoặc factory?
7. **Những trường nào tạo thành một nhóm có tên và bất biến riêng?**
8. **Record phẳng hay lồng mang nghĩa tốt hơn?** Có tránh lồng quá sâu?
9. **Constructor có chặn null, chuỗi rỗng, số âm và quy tắc quan hệ không?**
10. **Một thành phần individually valid nhưng pair invalid có được kiểm không?**
11. **Kiểu có tên `Validated` có thực sự bảo vệ invariant không?**
12. **Dữ liệu ngoài chưa xác minh có được tách khỏi domain value không?**
13. **Lỗi parse/validation có kênh riêng thay vì chèn placeholder vào product không?**
14. **Giá tiền có currency, scale và rounding policy phù hợp không?**
15. **Các phép tính có kiểm overflow khi hợp đồng yêu cầu không?**
16. **Khi cần trả nhiều giá trị, đã dùng record có tên thay `Object[]` chưa?**
17. **Product có chứa list/map/array/mutable element không?**
18. **Đã defensive-copy ở input/output boundary nơi cần chưa?**
19. **`List.copyOf` có đang bị hiểu nhầm thành deep copy không?**
20. **Array component có cần equality/hashCode theo nội dung không?**
21. **Nếu dùng làm map key, mọi component có equality/hash ổn định không?**
22. **Đã phân biệt value object với entity có identity/lifecycle chưa?**
23. **Phép cập nhật có trả giá trị mới và giữ snapshot cũ không?**
24. **Có chia sẻ immutable subcomponents an toàn thay vì copy vô ích không?**
25. **Hàm nhận product có đầu vào/đầu ra dễ suy luận và kiểm thử không?**
26. **Có đang tạo một product “túi tất cả” không có trách nhiệm chung không?**
27. **Generic Pair có thật sự là cấu trúc phù hợp hơn record miền không?**
28. **Kiểu local/nested có phạm vi dùng phù hợp không?**
29. **Code có đúng Java 17, không lẫn record patterns JDK mới không?**
30. **Thay đổi component có ảnh hưởng public constructor, schema và consumer không?**
31. **Unit tests có kiểm value, invalid input, equality, overflow và aliasing không?**
32. **Có expected độc lập, không chỉ so hai implementation có thể cùng sai không?**
33. **Đã tách pure core khỏi I/O và mutable state dùng chung chưa?**
34. **Có đo performance trên workload thực nếu object allocation là ràng buộc không?**
35. **Người bảo trì có thể nhìn chữ ký type và hiểu các thành phần đang đi cùng nhau không?**

## 43. Ghi nhớ

**Kiểu tích (`A×B`) là một giá trị kết hợp nhiều thành phần cùng tồn tại.** Nó không phải “một trong nhiều lựa chọn” — đó là vai trò của **sum type**. Trong Java 17, `record` là cách tự nhiên để biểu diễn một product có tên thành phần, constructor, accessor và equality theo giá trị.

**Tên kiểu và bất biến nghiệp vụ làm product type có giá trị thiết kế.** `Pair<String,Long>` diễn đạt hình dạng của một cặp, nhưng `Money(currency,minorUnits)` hoặc `ProductLine(sku,quantity,unitPrice)` diễn đạt **ý nghĩa**. Những ràng buộc như quantity dương, giá không âm, `start < end` hay `payable = subtotal − discount` không được bảo đảm chỉ nhờ record syntax: cần constructor/factory và kiểm thử.

**Product types là vật liệu đầu vào/đầu ra của hàm thuần.** Chúng giúp nhóm tham số liên quan, trả nhiều kết quả có tên, tạo phiên bản mới khi cập nhật và hợp thành phép tính mà không sửa dữ liệu cũ. Muốn giữ giá trị ổn định khi chia sẻ, phải hiểu **bất biến nông của record, aliasing, defensive copy và phần tử mutable**.

Trong **FUNCTIONAL_PROGRAMMING**, điều quan trọng không phải thuộc bao nhiêu tên cấu trúc toán học, mà là biết **mô hình hóa thông tin đi cùng nhau thành những giá trị có kiểu, có ý nghĩa và có invariant**, rồi dùng các giá trị đó để xây những phép biến đổi rõ ràng, dễ kiểm thử, có thể tái sử dụng. Khi biết phân biệt product với sum và biết chọn giữa kiểu miền, Pair generic hay representation đơn giản, ta giảm được lỗi trạng thái, nhầm tham số và tác dụng phụ ngầm trong phần mềm thực tế.
