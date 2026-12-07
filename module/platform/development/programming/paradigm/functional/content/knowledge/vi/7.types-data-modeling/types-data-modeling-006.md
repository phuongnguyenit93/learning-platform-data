# Phân biệt kiểu nguyên thủy, đối tượng giá trị và định danh nghiệp vụ

Trong một chương trình, `long` có thể biểu diễn số lượng, số tiền, thời điểm epoch hoặc ID trong cơ sở dữ liệu. `String` có thể là tên hiển thị, mã khách hàng, địa chỉ email hoặc trạng thái đơn hàng. Những giá trị ấy **có thể giống nhau về cách lưu trữ**, nhưng hoàn toàn khác nhau về **ý nghĩa nghiệp vụ, điều kiện hợp lệ, phép toán được phép và quy tắc so sánh**.

Tư duy lập trình hàm giúp ta chuyển từ việc hỏi «dùng primitive nào?» sang hỏi **«giá trị này đại diện cho điều gì và hợp đồng của nó là gì?»**. Câu trả lời dẫn tới ba khái niệm thường bị trộn lẫn: **kiểu nguyên thủy** (*primitive types*), **đối tượng giá trị** (*value objects*) và **định danh nghiệp vụ** (*domain/business identity*).

Đây là bài thuộc chương **Kiểu và mô hình dữ liệu** của module **FUNCTIONAL_PROGRAMMING**. Bài tập trung vào việc mô hình hóa dữ liệu đúng ngữ nghĩa, tạo các kiểu bất biến có thể hợp thành qua hàm thuần, phân biệt equality theo giá trị với identity của thực thể, và nhận diện những đánh đổi khi đưa kiểu miền vào Java.

> **Phiên bản:** Các ví dụ dùng Java 17 trở lên, có `record`. Một số đoạn nhỏ trình bày riêng từng ý; phần `DomainTypesLab` là một chương trình Java 17 độc lập có thể sao chép để thực hành. Những quy tắc về mã định danh, tiền và vòng đời đơn hàng trong ví dụ là **đặc tả của bài tập**, không phải chuẩn bắt buộc cho mọi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt kiểu nguyên thủy Java, wrapper và reference type theo ý nghĩa sử dụng.
2. Nhận ra *primitive obsession*: nhiều giá trị mang nghĩa miền nhưng cùng bị biểu diễn bằng `String`, `int` hoặc `long`.
3. Thiết kế value object có **invariant**, **equality theo giá trị**, dữ liệu bất biến và API có tên rõ.
4. Phân biệt **value object** với **entity** có identity được duy trì qua thay đổi trạng thái.
5. Hiểu rằng **một domain ID tự nó có thể là value object**, dù nó dùng để nhận diện một entity.
6. Định nghĩa `CustomerId`, `OrderId`, `ProductId`, `Money`, `Quantity`… để tránh truyền nhầm tham số.
7. Phân biệt **ID kỹ thuật**, **mã hiển thị**, **business key**, **natural key** và **identity có phạm vi tenant**.
8. Hiểu quy tắc `equals`/`hashCode`, so sánh `==`, null và sự ổn định của key.
9. Biết khi nào sử dụng `record`, class bất biến, enum, sealed interface hoặc cấu trúc dữ liệu hợp thành.
10. Thiết kế snapshot bất biến của entity mà không nhầm **state equality** với **entity identity**.
11. Đưa parse/validate/I/O ra các ranh giới phù hợp, tránh giả định constructor tự cấp phát unique ID.
12. Kiểm thử invariants, phép toán trên value object, uniqueness theo phạm vi và các lỗi đảo ID.
13. Đánh giá đúng đánh đổi về boxing, cấp phát, serialization, migration và độ phức tạp API.

## 2. Ba câu hỏi khác nhau về một giá trị

Khi nhìn thấy biến:

~~~java
long x = 1200L;
~~~

Ta biết **cách biểu diễn số**, nhưng chưa biết:

- Có phải 1.200 **đơn vị nhỏ nhất của tiền tệ**, 1.200 **sản phẩm**, 1.200 **milliseconds** hay ID số 1.200?
- Giá trị âm có được chấp nhận không?
- Có được cộng hai giá trị như vậy không?
- Hai giá trị `1200` ở hai tenant có trỏ tới **cùng thực thể** không?
- Đây là **giá trị** có thể thay thế bằng một bản sao bằng nhau, hay là một **định danh** của thực thể?

Bảng định hướng:

| Khái niệm | Câu hỏi trung tâm | Ví dụ |
|---|---|---|
| **Primitive** | Dữ liệu được biểu diễn bằng loại giá trị cơ bản nào? | `int`, `long`, `boolean`, `double` |
| **Value object** | Giá trị này có ý nghĩa/invariant và equality ra sao? | `Money(1200,VND)`, `DateRange(start,end)` |
| **Domain identity** | Đây là **thực thể nào**, dù trạng thái của nó đổi? | `OrderId("ORD-0042")` |

Ba cột không phải ba tầng loại trừ nhau. **`OrderId` thường chính là một value object bao quanh primitive/reference value**. Khác biệt nằm ở **vai trò** của nó: value object mô tả giá trị; ID được sử dụng để khẳng định sự liên tục của entity.

## 3. Primitive trong Java thực sự là gì?

Java có tám primitive types:

| Kiểu | Dạng dữ liệu | Ví dụ |
|---|---|---|
| `byte` | Số nguyên 8-bit có dấu | `byte status = 1;` |
| `short` | Số nguyên 16-bit có dấu | `short port = 8080;` |
| `int` | Số nguyên 32-bit có dấu | `int quantity = 3;` |
| `long` | Số nguyên 64-bit có dấu | `long cents = 1200L;` |
| `float` | Số thực IEEE 754 32-bit | `float ratio = 0.5f;` |
| `double` | Số thực IEEE 754 64-bit | `double ratio = 0.5;` |
| `char` | Một UTF-16 code unit | `char letter = 'A';` |
| `boolean` | Giá trị logic | `boolean approved = true;` |

Primitive value **không phải object instance**, nên:

~~~java
int count = 12;
// count.toString();  // Không hợp lệ: int không có instance method.

String label = Integer.toString(count); // "12"
~~~

Primitive nói về phép toán cơ bản và miền biểu diễn, **không nói hết quy tắc nghiệp vụ**. Java cho phép:

~~~java
long paymentCents = 1000L;
long durationMillis = 500L;
long sum = paymentCents + durationMillis; // Biên dịch, nhưng vô nghĩa miền.
~~~

Compiler thấy hai toán hạng `long`; nó không biết một bên là tiền, một bên là thời lượng.

## 4. Primitive, reference và wrapper không đồng nghĩa

Java có wrapper classes:

~~~java
Integer boxed = 42;
Long boxedAmount = 1200L;
Boolean flag = Boolean.TRUE;
~~~

Wrapper là **reference types**. Khác primitive:

- `Integer` có thể là `null`; `int` không thể chứa null.
- Generic như `List<Integer>` làm việc với reference type; `List<int>` không hợp lệ.
- Wrapper có các method như `Integer.parseInt` và `compareTo`.
- Autoboxing/unboxing có thể tạo chi phí hoặc gây `NullPointerException`.

~~~java
Integer missing = null;
// int value = missing; // Ném NullPointerException khi unbox.
~~~

**Không được suy rằng `Integer` và `int` hoàn toàn thay thế được nhau.** `Integer` cung cấp khả năng vắng mặt dưới dạng null nhưng null thường khiến hợp đồng mơ hồ. Với dữ liệu miền, nên mô hình sự vắng mặt có chủ đích (ví dụ `OptionalInt` ở vị trí trả về phù hợp), thay vì ngầm hiểu mọi null đều có cùng nghĩa.

## 5. == và equals ở primitive và reference

~~~java
int a = 1200;
int b = 1200;
System.out.println(a == b); // true: so giá trị int.
~~~

Với object:

~~~java
String first = new String("A");
String second = new String("A");

System.out.println(first == second);      // false: khác reference.
System.out.println(first.equals(second)); // true: cùng nội dung.
~~~

`==` trên references so **cùng đối tượng hay không**. `equals` do kiểu object định nghĩa, có thể so **nội dung**, hoặc giữ semantics identity nếu không override.

**Lưu ý:** ví dụ `new String(...)` cố ý tạo hai object riêng. Java còn có string interning; không nên dùng kết quả `==` của những literal để suy ra «String so giá trị».

Với wrapper số nguyên:

~~~java
Integer left = Integer.valueOf(200);
Integer right = Integer.valueOf(200);
System.out.println(left.equals(right)); // true

// left == right KHÔNG là phép so giá trị đáng tin ở đây.
~~~

Một số wrapper instance có thể được cache. **Không dựa vào object identity của wrapper để quyết định nghiệp vụ**.

## 6. Primitive obsession: lỗi kiến trúc chứ không phải lỗi cú pháp

Xét API:

~~~java
static void charge(
    String customerId,
    String orderId,
    long amount,
    String currency
) {
    // ...
}
~~~

Những lời gọi sau đều **đúng kiểu Java**:

~~~java
charge("CUS-7", "ORD-9", 1000L, "VND");
charge("ORD-9", "CUS-7", 1000L, "VND"); // Đảo ID!
charge("CUS-7", "ORD-9", -1000L, "ABC"); // Không hợp lệ miền.
~~~

Khi mọi dữ liệu đều là `String` và `long`, compiler không giúp phân biệt:

- ID khách hàng với ID đơn hàng.
- Số tiền với thời lượng.
- Mã tiền hợp lệ với chuỗi bất kỳ.
- Số tiền âm được phép ở nghiệp vụ nào.

Đây là biểu hiện của **primitive obsession**: chương trình đang dùng loại dữ liệu quá rộng, buộc từng caller phải nhớ quy tắc miền bằng trí nhớ hoặc comment.

Giải pháp không nhất thiết là bọc mọi `int` thành class; nên **đặt kiểu miền ở những ranh giới có invariant hoặc nguy cơ nhầm lẫn đáng kể**.

## 7. Đối tượng giá trị là gì?

**Value object (VO)** là đối tượng mà ta quan tâm chủ yếu đến **giá trị được biểu diễn**, không phải một identity tách biệt với giá trị ấy.

Ví dụ hai số tiền:

~~~java
record Money(long minorUnits, Currency currency) {}

enum Currency { VND, USD }

Money one = new Money(1200, Currency.VND);
Money two = new Money(1200, Currency.VND);

System.out.println(one == two);      // false: hai record instance khác nhau.
System.out.println(one.equals(two)); // true: các component bằng nhau.
~~~

Nếu business rule chỉ quan tâm **1200 đơn vị nhỏ nhất của VND**, hai instance bằng nhau có thể **thay thế nhau** mà không làm thay đổi ý nghĩa phép tính.

Đặc trưng thường mong đợi:

1. **Equality theo giá trị** của những thành phần mang nghĩa.
2. **Bất biến theo hợp đồng** sau khi tạo.
3. **Invariant được bảo vệ** ở constructor/factory.
4. Phép biến đổi tạo **giá trị mới** thay vì mutate giá trị cũ.
5. Tên kiểu và method thể hiện **ngữ nghĩa miền**, không chỉ đơn vị lưu trữ.

Không có một từ khóa Java duy nhất biến mọi object thành VO. Đây là **quyết định mô hình hóa**.

## 8. Value equality phải gắn với hợp đồng ngữ nghĩa

~~~java
record Point(int x, int y) {}

Point p1 = new Point(2, 3);
Point p2 = new Point(2, 3);

System.out.println(p1.equals(p2)); // true
~~~

Với điểm 2D, equality theo hai tọa độ hợp lý. Nhưng với:

~~~java
record Temperature(double value, String unit) {}
~~~

ta cần quyết định `Temperature(0,"C")` và `Temperature(32,"F")` có bằng nhau không:

- **Equality theo biểu diễn**: hai record khác nhau.
- **Equality theo đại lượng vật lý**: có thể muốn xem chúng tương đương sau chuyển đổi, kèm chính sách làm tròn.

`record.equals` so các component; nó **không tự chuyển đơn vị hay hiểu nghiệp vụ**. Nếu yêu cầu equality vật lý khác representation equality, cần thiết kế canonical form hoặc method so sánh riêng với quy tắc rõ.

**Đừng coi mọi so sánh đều là một loại equality.** Một VO có thể cần `equals` ổn định theo representation và một phép `equivalentWithin(tolerance)` cho đo lường xấp xỉ.

## 9. Value object nên tự bảo vệ invariant

`record` hỗ trợ compact constructor để kiểm dữ liệu:

~~~java
import java.util.Objects;

record ProductCode(String value) {
    ProductCode {
        Objects.requireNonNull(value, "value");
        value = value.trim().toUpperCase(java.util.Locale.ROOT);

        if (!value.matches("[A-Z0-9]{3,12}")) {
            throw new IllegalArgumentException(
                "Invalid product code"
            );
        }
    }
}
~~~

Sử dụng:

~~~java
ProductCode a = new ProductCode(" ab7 ");
ProductCode b = new ProductCode("AB7");

System.out.println(a.equals(b)); // true
System.out.println(a.value());    // AB7
~~~

Quy tắc **cắt khoảng trắng và uppercase** là **một lựa chọn nghiệp vụ của kiểu `ProductCode`**. Không nên tự áp dụng nó cho mọi loại ID, đặc biệt ID có phân biệt hoa/thường, chữ Unicode, chữ ký số hoặc định danh từ hệ thống ngoài.

### Canonicalization phải ổn định

Nếu hai input có ý nghĩa giống nhau theo domain, canonicalization giúp chúng có cùng value. Nhưng nó cũng có thể làm **mất thông tin** mà nghiệp vụ cần (ví dụ code có ký tự Unicode hoặc khoảng trắng có ý nghĩa). Mọi phép normalize phải được đặc tả và kiểm cả dữ liệu ngoại lệ.

## 10. Record là công cụ, không phải lời bảo đảm bất biến sâu

~~~java
import java.util.ArrayList;
import java.util.List;

record UnsafeBasket(List<String> items) {}

List<String> source = new ArrayList<>(List.of("A"));
UnsafeBasket basket = new UnsafeBasket(source);
source.add("B");

System.out.println(basket.items()); // [A, B]
~~~

`record` có component fields `final` theo Java, nhưng **tham chiếu tới list không tự đóng băng list**. Khi VO chứa collection:

~~~java
record Basket(List<String> items) {
    Basket {
        items = List.copyOf(items);
    }
}
~~~

`List.copyOf` bảo vệ **cấu trúc list** đối với nguồn mutable được dùng hợp lệ, còn phần tử phải bất biến hoặc được chụp theo semantic snapshot. Vì `String` bất biến, `Basket` này có hợp đồng giá trị ổn định phù hợp.

**Nếu phần tử là DTO có setter hoặc mảng**, copy mỗi list vẫn chưa đủ. Bất biến sâu của VO phụ thuộc toàn bộ những node thuộc giá trị có thể quan sát.

## 11. Value object và phép toán có nghĩa

Một số tiền nên cung cấp những phép toán miền hợp lệ:

~~~java
import java.util.Objects;

enum Currency { VND, USD }

record Money(long minorUnits, Currency currency) {
    Money {
        Objects.requireNonNull(currency, "currency");
        if (minorUnits < 0) {
            throw new IllegalArgumentException(
                "This Money type cannot be negative"
            );
        }
    }

    Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        if (currency != other.currency) {
            throw new IllegalArgumentException(
                "Currency mismatch"
            );
        }
        return new Money(
            Math.addExact(minorUnits, other.minorUnits),
            currency
        );
    }

    Money times(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity < 0");
        }
        return new Money(
            Math.multiplyExact(minorUnits, quantity),
            currency
        );
    }
}
~~~

`Money`:

- Không cho negative values trong **bài toán giá không âm**.
- Không cộng tiền khác currency.
- Báo tràn miền `long` thay vì lặng lẽ overflow.
- `plus`/`times` tạo `Money` mới, không mutate hai đầu vào.

**Quan trọng:** đây là **mô hình giá không âm có giới hạn `long`**, không phải kiểu Money tổng quát cho khoản nợ, hoàn tiền, nhiều decimal scale, tỉ giá hoặc kế toán quốc tế.

## 12. Số tiền không chỉ là một long

~~~java
long amount = 1_200L;
~~~

«1.200» không có ý nghĩa trọn vẹn khi chưa biết:

- **Currency** nào?
- Đơn vị là đồng/cents/minor units hay major units?
- Có thể âm không?
- Phép cộng yêu cầu currency trùng hay cho phép quy đổi?
- Quy tắc làm tròn khi nhân tỷ lệ?
- Khi overflow có ném lỗi hoặc mở rộng kiểu số?

Đối với những miền cần độ chính xác lớn:

~~~java
record ExactAmount(
    java.math.BigInteger minorUnits,
    Currency currency
) {
    ExactAmount {
        java.util.Objects.requireNonNull(minorUnits);
        java.util.Objects.requireNonNull(currency);
    }
}
~~~

`BigInteger` bảo vệ cộng/nhân khỏi tràn cố định, nhưng vẫn cần hợp đồng về **dấu và đơn vị**. `BigDecimal` cũng là một lựa chọn khác, song equality của nó phụ thuộc **scale**:

~~~java
var x = new java.math.BigDecimal("1.0");
var y = new java.math.BigDecimal("1.00");

System.out.println(x.compareTo(y) == 0); // true
System.out.println(x.equals(y));         // false
~~~

Khi dùng `BigDecimal` làm component của VO hoặc map key, quyết định rõ cần **equality theo scale** hay cần canonicalization như `stripTrailingZeros()`, kèm kiểm tra các trường hợp `0`, giá trị âm và định dạng hiển thị.

## 13. Tạo kiểu riêng cho đơn vị đo

~~~java
record DurationMillis(long value) {}
record DistanceMeters(long value) {}
record ItemCount(int value) {}
~~~

Từ đó:

~~~java
static long estimatedSpeed(
    DistanceMeters distance,
    DurationMillis duration
) {
    if (duration.value() <= 0) {
        throw new IllegalArgumentException(
            "duration must be positive"
        );
    }
    // Đây là phép chia nguyên, làm tròn về 0.
    return distance.value() * 1000 / duration.value();
}
~~~

Kiểu miền giúp API **không thể vô tình truyền `DurationMillis` vào chỗ `DistanceMeters`**. Tuy nhiên:

- Các record ví dụ chưa có validation cho giá trị âm.
- Phép nhân `distance.value() * 1000` có thể overflow.
- Đơn vị kết quả và chính sách làm tròn cần được ghi rõ.

Một API production nên kiểm miền và sử dụng `Math.multiplyExact`, `BigInteger` hoặc mô hình decimal theo nhu cầu. **Đặt tên kiểu không thay thế việc thiết kế phép toán đúng.**

## 14. Domain identity: điều gì làm thực thể vẫn là chính nó?

Giả sử đơn hàng đổi từ `DRAFT` sang `APPROVED` rồi `SHIPPED`.

~~~text
Thời điểm T1: Order ORD-0042, status=DRAFT,    total=1200
Thời điểm T2: Order ORD-0042, status=APPROVED, total=1200
Thời điểm T3: Order ORD-0042, status=SHIPPED,  total=1200
~~~

Ba trạng thái **không có toàn bộ nội dung bằng nhau**, nhưng có thể là **ba snapshot của cùng một đơn hàng trong nghiệp vụ**.

Điều nối chúng là **định danh có ý nghĩa trong miền**: `OrderId("ORD-0042")`.

Khác với VO:

- Với VO, **hai đối tượng có giá trị bằng nhau** thường có thể thay thế lẫn nhau.
- Với entity, **nội dung giống nhau** không nhất thiết là cùng entity.
- Cùng entity có thể đổi trạng thái, có nhiều phiên bản, nhưng identity được giữ ổn định.

Ví dụ hai khách hàng cùng tên và cùng ngày sinh **không mặc nhiên là một khách hàng**. Họ cần identity được định nghĩa bởi hệ thống/miền, không suy ra từ các thuộc tính mô tả.

## 15. Domain ID cũng có thể là một value object

Đây là mối quan hệ rất quan trọng:

~~~java
record OrderId(String value) {}
record CustomerId(String value) {}
~~~

`OrderId` là **VO của định danh**:

- Bản thân object `OrderId("ORD-0042")` được so theo **giá trị mã định danh**.
- Hai instance `OrderId` có cùng value thường tương đương nhau trong **cùng phạm vi định danh**.
- Nhưng ID đó được dùng để nói «đây là **Order entity nào**».

Vì vậy:

\[
\text{Domain ID is often a Value Object}
\]

trong khi:

\[
\text{Entity identity is not the same as Entity state equality.}
\]

**Tránh cách diễn đạt sai:** «định danh nghiệp vụ khác value object nên không thể là value object». Đúng hơn, một **ID object** có semantics giá trị, còn **entity được ID ấy nhận diện** có semantics identity qua thời gian.

## 16. Tạo các kiểu ID khác nhau thay vì dùng String chung

~~~java
import java.util.Locale;
import java.util.Objects;

record OrderId(String value) {
    OrderId {
        Objects.requireNonNull(value, "value");
        value = value.strip().toUpperCase(Locale.ROOT);
        if (!value.matches("ORD-[0-9]{4}")) {
            throw new IllegalArgumentException(
                "Order ID must match ORD-0000"
            );
        }
    }
}

record CustomerId(String value) {
    CustomerId {
        Objects.requireNonNull(value, "value");
        value = value.strip().toUpperCase(Locale.ROOT);
        if (!value.matches("CUS-[0-9]{3}")) {
            throw new IllegalArgumentException(
                "Customer ID must match CUS-000"
            );
        }
    }
}
~~~

Bây giờ:

~~~java
static String describeOrder(OrderId orderId) {
    return "Order " + orderId.value();
}

OrderId id = new OrderId(" ord-0042 ");
String label = describeOrder(id); // "Order ORD-0042".

// describeOrder(new CustomerId("CUS-007"));
// Không biên dịch: khác loại ID.
~~~

**Lợi ích:** một phương thức nhận `OrderId` không thể vô tình nhận `CustomerId` chỉ vì cả hai được lưu bằng `String`. Đây là ví dụ **khả năng diễn đạt ý nghĩa miền trong type system**.

## 17. Không phải mọi chuỗi «trông giống mã» đều là ID

Xét:

~~~text
OrderId      : ORD-0042
DisplayCode  : SALE-DEC-42
InvoiceNo    : INV/2026/0058
CustomerName : Công ty A
~~~

Có thể hệ thống cho phép thay `DisplayCode` hoặc `CustomerName` nhưng giữ `OrderId`. Số hóa đơn có thể là một **định danh pháp lý** với quy tắc riêng, hoặc chỉ là một mã được gán khi phát hành; phải dựa trên **đặc tả miền thực tế**, không suy từ tên trường.

**Domain ID** phải trả lời:

- Nó nhận diện **loại thực thể** nào?
- Phạm vi nào bảo đảm nó **không trùng**?
- Trong vòng đời nào identity được giữ?
- Có thể cấp ID trước khi lưu DB không?
- Nếu entity bị xóa rồi tái tạo, có **tái sử dụng ID** không?
- Một mã từ hệ thống ngoài có đủ tin cậy làm ID chính không?

**Không dùng một chuỗi bất kỳ làm identity chỉ vì nó có chữ «code» trong tên.**

## 18. ID kỹ thuật, natural key và business key

Ba loại thường gặp:

| Loại | Ví dụ | Quy tắc chính |
|---|---|---|
| **Technical/surrogate ID** | UUID, số tự tăng DB | Được tạo để nhận diện bản ghi/thực thể ổn định |
| **Natural key** | Mã số do miền xác định là duy nhất | Có ý nghĩa bên ngoài hệ thống, nhưng phải kiểm thực sự ổn định và duy nhất |
| **Business/display key** | Mã đơn hiển thị có format năm/chi nhánh | Có thể là identity hoặc chỉ là thuộc tính tìm kiếm tùy quy tắc miền |

Giả sử email khách hàng được dùng làm khóa:

~~~text
2025: alice@old.example
2026: alice@new.example
~~~

Nếu email có thể đổi, dùng email làm **identity duy nhất xuyên suốt thời gian** rất dễ gây khó khăn. Cách thường rõ hơn là:

~~~text
CustomerId : CUS-007  (giữ ổn định)
Email      : alice@new.example  (thuộc tính có thể đổi)
~~~

Nhưng không có quy tắc tuyệt đối rằng luôn phải dùng UUID hay auto-increment. **Chọn identity theo lifecycle và uniqueness thực tế của miền**, không chỉ theo sở thích database.

## 19. Identity luôn có một phạm vi

Hai hệ thống/tenant có thể cùng có:

~~~text
Tenant ACME:   Order 42
Tenant BETA:   Order 42
~~~

Nếu ID đơn hàng chỉ duy nhất **bên trong mỗi tenant**, `OrderId(42)` **không đủ** để nhận diện đơn hàng toàn cục.

Một lựa chọn:

~~~java
record TenantId(String value) {}
record OrderId(long value) {}

record OrderKey(TenantId tenantId, OrderId orderId) {}
~~~

~~~java
OrderKey a = new OrderKey(
    new TenantId("ACME"), new OrderId(42L)
);
OrderKey b = new OrderKey(
    new TenantId("BETA"), new OrderId(42L)
);

System.out.println(a.equals(b)); // false
~~~

**Chú ý:** ví dụ nhỏ ở đây tập trung vào **scoping equality**, chưa thêm validation. Trong hệ thống thật, `TenantId` và `OrderId` phải tự bảo vệ invariant; phương thức truy cập phải còn **xác thực quyền tenant**, không chỉ nhận một ID từ caller.

### Business identity và an ninh

Một ID đúng định dạng **không phải bằng chứng quyền sở hữu**. Việc biết `OrderId("ORD-0042")` không cho phép tự động xem, hủy hoặc sửa đơn ấy. **Authentication và authorization** là hợp đồng riêng phải kiểm với tenant/user/resource.

## 20. Tính duy nhất không được constructor record tự bảo đảm

~~~java
record CustomerId(String value) {}

CustomerId a = new CustomerId("CUS-007");
CustomerId b = new CustomerId("CUS-007");

System.out.println(a.equals(b)); // true
~~~

Hai instance bằng nhau **không có nghĩa chương trình vừa tạo hai khách hàng mới**. Chúng có thể cùng biểu diễn **một ID**.

Mặt khác, chỉ định nghĩa:

~~~java
record CustomerId(String value) {}
~~~

**không tự bảo đảm không có hai entity khác nhau bị gán nhầm cùng ID**. Đảm bảo uniqueness thuộc về cơ chế cấp phát, reservation, repository/transaction hoặc ràng buộc database phù hợp.

**Tách hai mệnh đề:**

1. `CustomerId` cho phép **so giá trị ID**.
2. Hệ thống quản lý entity có trách nhiệm **không cấp trùng ID trong phạm vi đã hứa**.

## 21. UUID, số tự tăng và chuỗi do nghiệp vụ cấp

Các cách định danh phổ biến:

~~~java
import java.util.UUID;

UUID randomId = UUID.randomUUID();
long databaseId = 42L;
String externalCode = "ORD-0042";
~~~

| Chiến lược | Ưu điểm thường gặp | Đánh đổi |
|---|---|---|
| UUID được tạo tại ứng dụng | Có thể cấp trước khi ghi DB, xác suất va chạm rất thấp | Kích thước và khả năng đọc, index và quy tắc lưu trữ |
| Số tăng trong DB | Gọn, dễ sắp xếp theo sequence cục bộ | Cấp phát phụ thuộc DB/namespace; dễ bị suy đoán |
| Business code | Thuận tiện tìm kiếm/giao tiếp với người dùng | Format có thể đổi; luật uniqueness/giá trị có thể phức tạp |

**Không hiểu sai:**

- UUID ngẫu nhiên giảm xác suất va chạm, không thay một **unique constraint** khi hệ thống yêu cầu chặn trùng chắc chắn.
- ID có vẻ khó đoán **không phải token xác thực**.
- Số tự tăng **không chứng minh** thứ tự nghiệp vụ hoặc thời gian tạo trong mọi hệ thống.
- `UUID.toString()` là một cách biểu diễn; nếu cần chấp nhận chuỗi nhập ngoài, cần validate/canonicalize theo hợp đồng.

## 22. ID có thể tồn tại trước hoặc sau khi lưu

Hai vòng đời mẫu:

**Cấp ID ở ứng dụng trước khi lưu:**

~~~text
NewOrderCommand
 -> allocate OrderId
 -> build OrderSnapshot
 -> repository.insert
~~~

**Cấp ID ở repository sau khi lưu:**

~~~text
NewOrderDraft (chưa có OrderId)
 -> repository.insert
 -> SavedOrder(OrderId,...)
~~~

Trong mô hình thứ hai, không nên gán **ID giả** như `-1` hoặc chuỗi rỗng chỉ để vừa một record yêu cầu `OrderId`. Có thể dùng **hai kiểu khác nhau cho hai giai đoạn**:

~~~java
record NewOrderDraft(CustomerId customerId) {}
record SavedOrder(OrderId orderId, CustomerId customerId) {}
~~~

Đó là một cách dùng **type-level state**: một lệnh chưa lưu **không thể bị nhầm** với đơn đã có identity.

### Khi nào Optional<OrderId> hợp lý?

Nếu API có một đối tượng chung đại diện cả hai trạng thái, `Optional<OrderId>` có thể biểu diễn «chưa có ID». Nhưng kiểu tách rõ `NewOrderDraft` và `SavedOrder` thường giúp compiler chặn nhiều đường đi không hợp lệ hơn.

## 23. Entity có thể đổi trạng thái mà giữ identity

Mô hình:

~~~java
enum OrderStatus { DRAFT, APPROVED, SHIPPED }

record OrderState(
    OrderId id,
    OrderStatus status,
    long revision
) {}
~~~

~~~java
OrderState draft =
    new OrderState(new OrderId(42L), OrderStatus.DRAFT, 1L);

OrderState approved =
    new OrderState(new OrderId(42L), OrderStatus.APPROVED, 2L);

System.out.println(draft.equals(approved)); // false
System.out.println(draft.id().equals(approved.id())); // true
~~~

Hai `OrderState` là **hai snapshot value** khác nhau; **entity Order** mà chúng mô tả có thể là **cùng một order**.

**Điểm dễ nhầm:** `record.equals` trên snapshot so **mọi component**, không có nghĩa so «cùng entity». Nếu cần biết «cùng đơn hàng?», so **domain identity đã định nghĩa**.

## 24. State equality khác identity equality

Có ba quan hệ dễ trộn:

1. **Reference identity:** `a == b` — cùng Java object instance?
2. **Value equality:** `a.equals(b)` — kiểu định nghĩa hai giá trị có bằng nhau?
3. **Entity identity:** `a.id().equals(b.id())` — cùng thực thể miền trong phạm vi ID?

Với hai snapshot:

~~~text
Snapshot A:
  id=42, revision=1, status=DRAFT

Snapshot B:
  id=42, revision=2, status=APPROVED
~~~

Có thể `A != B`, `!A.equals(B)` nhưng `A.id().equals(B.id())`.

Một mô hình entity mutable truyền thống cũng có thể override `equals` dựa trên ID. Tuy nhiên, với **record snapshot bất biến**, equality theo toàn bộ state thường dễ dự đoán hơn; phương thức **sameEntityAs** hoặc key ID nói rõ quan hệ identity khác.

## 25. Khi nào override equals theo ID?

Với một class entity truyền thống:

~~~java
final class CustomerEntity {
    private final CustomerId id;
    private String displayName;

    // ...
}
~~~

Một lựa chọn là định nghĩa equality theo `id`, vì tên có thể đổi mà vẫn là cùng khách hàng.

Tuy nhiên, cần cân nhắc:

- Entity mới **chưa có ID** có thể làm equality khó xác định.
- Hai entity ở **hai tenant** cần scope đúng.
- Các framework ORM có thể dùng proxy/subclass; chiến lược `equals`/`hashCode` phải nhất quán với lifecycle.
- Thay ID khi object đang ở `HashSet`/`HashMap` có thể phá cấu trúc.
- Có lúc cần so **snapshot state** chứ không so entity identity.

**Không có một override equals duy nhất đúng cho mọi ORM/entity model.** Với cách tiếp cận immutable snapshot, thường dễ hơn khi **giữ record.equals cho value state** và dùng **typed ID** làm khóa repository.

## 26. Revision là thuộc tính của một phiên bản, không phải entity ID

~~~java
record Revision(long value) {
    Revision {
        if (value < 0) {
            throw new IllegalArgumentException(
                "revision < 0"
            );
        }
    }
}
~~~

`Revision(3)` chỉ nói phiên bản thứ 3 trong ngữ cảnh đã chọn; **không nhận diện đơn hàng nào** nếu thiếu `OrderId`.

Một khóa version cụ thể có thể là:

~~~java
record OrderVersion(OrderId id, Revision revision) {}
~~~

Khi đó:

- `OrderId` nhận diện entity xuyên suốt vòng đời.
- `OrderVersion` nhận diện **một phiên bản cụ thể** của entity.
- `OrderSnapshot` chứa state của phiên bản ấy.

Đây là sự khác biệt có ích cho event sourcing, lịch sử thay đổi, cache theo version và optimistic locking.

## 27. Optimistic locking không tự xuất hiện nhờ record

Với hai request cùng đọc revision 4:

~~~text
Reader A: read OrderId=42, revision=4
Reader B: read OrderId=42, revision=4
Reader A: write revision=5, approved
Reader B: write revision=5, cancelled  <- có nguy cơ mất cập nhật
~~~

Hai snapshot đều bất biến nhưng race vẫn xảy ra ở **thao tác ghi repository**.

Một cơ chế optimistic locking có thể yêu cầu:

~~~text
update Order
  set state = newState, revision = expectedRevision + 1
  where id = orderId and revision = expectedRevision
~~~

Nếu update không ảnh hưởng bản ghi nào, caller nhận **conflict** và quyết định retry/merge/báo lỗi.

**Bất biến của dữ liệu** giúp giữ state đã đọc ổn định, nhưng **không tự tạo transaction, version check hoặc uniqueness constraint**.

## 28. Identity quan trọng khi nối quan hệ giữa entity

~~~java
record CustomerId(String value) {}
record OrderId(String value) {}

record OrderRelation(
    OrderId orderId,
    CustomerId customerId
) {}
~~~

Thay vì nhúng một `CustomerEntity` mutable vào mọi đơn hàng, có thể tham chiếu bằng `CustomerId`:

~~~text
OrderSnapshot
  -> OrderId
  -> CustomerId

CustomerRepository
  -> CustomerId
  -> CustomerSnapshot
~~~

Ưu điểm:

- Không vô tình kéo cả object graph mutable vào value snapshot.
- Dễ phân định **aggregate boundary** và lazy loading/I/O ở shell.
- Các hàm thuần xử lý ID và value object thay vì đọc DB ngầm.

**Đánh đổi:** cần tra cứu ở biên để lấy thông tin khách hàng, và dữ liệu có thể stale nếu không có chính sách nhất quán. ID **không tự bảo đảm entity được tham chiếu còn tồn tại**.

## 29. Identity không thay thế kiểm tồn tại và phân quyền

~~~java
static boolean canViewOrder(
    CustomerId requester,
    OrderState state
) {
    // Không thể chỉ so giá trị ID nếu state không có owner
    // hoặc hệ thống cần kiểm tenant/permission.
    return false;
}
~~~

Ví dụ trên cho thấy một chữ ký còn thiếu **đối tượng owner, tenant, vai trò hoặc policy** sẽ không diễn đạt đầy đủ quy tắc authorization.

Trong thực tế, việc nhận `OrderId` từ request:

1. Parse và validate format.
2. Kiểm principal/tenant.
3. Tải entity/snapshot qua repository phù hợp.
4. Kiểm policy quyền truy cập trên state hiện hành.
5. Chỉ sau đó thực hiện đọc/ghi phù hợp.

**Một ID hợp lệ không phải vé thông hành**. Mã hóa ID bằng UUID, Base64 hoặc prefix khác không thay cho kiểm quyền.

## 30. Identity của yêu cầu khác ID của thực thể

Một lần gửi yêu cầu tạo đơn hàng có thể bị retry do network timeout.

~~~text
CreateOrderRequest:
  idempotencyKey = K-101
  customerId = CUS-007

First attempt: order ORD-0042 created
Retry: same idempotencyKey K-101
~~~

**Idempotency key** dùng để nhận diện **một ý định/yêu cầu xử lý lặp lại**, không nhất thiết là domain ID của Order.

~~~java
record IdempotencyKey(String value) {}
record OrderId(String value) {}
~~~

Hệ thống cần policy: key có phạm vi user/tenant nào, sống bao lâu, lưu kết quả ra sao, xử lý cùng key với payload khác như thế nào, và transaction nào bảo vệ deduplication.

**Không mặc định** rằng một key ngẫu nhiên có thể thay trực tiếp cho OrderId. Đây là hai identity khác **đối tượng được nhận diện**.

## 31. Case study: đơn hàng, giá trị tiền và ID có kiểu

Xây một bài toán nhỏ với các thành phần:

~~~text
OrderId("ORD-0042")      <-- nhận diện Order entity
CustomerId("CUS-007")    <-- nhận diện Customer entity
ProductId("SKU-A")       <-- nhận diện Product entity

Money(250,VND)           <-- value object số tiền
OrderLine(ProductId,Money,quantity)
                          <-- một giá trị cấu thành đơn

OrderSnapshot:
  id: OrderId
  customerId: CustomerId
  lines: List<OrderLine>
  status: DRAFT | APPROVED
  revision: long
~~~

**Phép biến đổi cần có:**

1. Tạo đơn mới dưới dạng snapshot `DRAFT`.
2. Thêm dòng hàng bằng **một snapshot mới**, không sửa danh sách cũ.
3. Chuyển trạng thái sang `APPROVED` bằng một snapshot mới.
4. Giữ nguyên `OrderId` qua mọi phiên bản.
5. So **state equality** của snapshot bằng `equals`, nhưng so **entity identity** bằng ID.
6. Dùng `Money.plus` và `times` để bảo vệ currency và overflow.
7. Dùng `OrderId` làm khóa `Map` mô phỏng repository **in-memory**, không nhầm nó với bản thân entity.

### Bất biến mong đợi

\[
\text{OrderSnapshot.id không đổi khi đổi version.}
\]

\[
\text{revision}_{new}=\text{revision}_{old}+1
\]

cho các phép biến đổi thành công của ví dụ.

Đơn được duyệt phải có ít nhất một dòng; mọi dòng trong một snapshot phải có cùng currency, và `lines` không được bị thay đổi qua alias ngoài API.

## 32. Mã Java 17 độc lập: DomainTypesLab

Đặt khối mã sau vào file `DomainTypesLab.java` **nếu tự thực hành ngoài workspace của bài học**. Nó có đủ các import, record và `main` để chạy như một ví dụ độc lập.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;

public final class DomainTypesLab {
    private DomainTypesLab() {}

    enum Currency { VND, USD }
    enum OrderStatus { DRAFT, APPROVED }

    record OrderId(String value) {
        OrderId {
            Objects.requireNonNull(value, "value");
            value = value.strip().toUpperCase(Locale.ROOT);
            if (!value.matches("ORD-[0-9]{4}")) {
                throw new IllegalArgumentException(
                    "Order ID must match ORD-0000"
                );
            }
        }
    }

    record CustomerId(String value) {
        CustomerId {
            Objects.requireNonNull(value, "value");
            value = value.strip().toUpperCase(Locale.ROOT);
            if (!value.matches("CUS-[0-9]{3}")) {
                throw new IllegalArgumentException(
                    "Customer ID must match CUS-000"
                );
            }
        }
    }

    record ProductId(String value) {
        ProductId {
            Objects.requireNonNull(value, "value");
            value = value.strip().toUpperCase(Locale.ROOT);
            if (!value.matches("SKU-[A-Z0-9]{1,8}")) {
                throw new IllegalArgumentException(
                    "Invalid product ID"
                );
            }
        }
    }

    record Money(long minorUnits, Currency currency) {
        Money {
            Objects.requireNonNull(currency, "currency");
            if (minorUnits < 0) {
                throw new IllegalArgumentException(
                    "Money must be non-negative in this example"
                );
            }
        }

        Money plus(Money other) {
            Objects.requireNonNull(other, "other");
            if (currency != other.currency) {
                throw new IllegalArgumentException(
                    "Cannot add different currencies"
                );
            }
            return new Money(
                Math.addExact(minorUnits, other.minorUnits),
                currency
            );
        }

        Money times(int quantity) {
            if (quantity < 0) {
                throw new IllegalArgumentException(
                    "Quantity cannot be negative"
                );
            }
            return new Money(
                Math.multiplyExact(minorUnits, quantity),
                currency
            );
        }
    }

    record OrderLine(
        ProductId productId,
        Money unitPrice,
        int quantity
    ) {
        OrderLine {
            Objects.requireNonNull(productId, "productId");
            Objects.requireNonNull(unitPrice, "unitPrice");
            if (quantity <= 0) {
                throw new IllegalArgumentException(
                    "Quantity must be positive"
                );
            }
        }

        Money lineTotal() {
            return unitPrice.times(quantity);
        }
    }

    record OrderSnapshot(
        OrderId id,
        CustomerId customerId,
        List<OrderLine> lines,
        OrderStatus status,
        long revision
    ) {
        OrderSnapshot {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(customerId, "customerId");
            Objects.requireNonNull(status, "status");
            lines = List.copyOf(
                Objects.requireNonNull(lines, "lines")
            );
            if (revision < 0) {
                throw new IllegalArgumentException(
                    "Revision must be >= 0"
                );
            }
            if (status == OrderStatus.APPROVED
                    && lines.isEmpty()) {
                throw new IllegalArgumentException(
                    "Approved order cannot be empty"
                );
            }

            // Mỗi snapshot chứa tối đa một currency.
            if (!lines.isEmpty()) {
                Currency currency =
                    lines.get(0).unitPrice().currency();
                for (OrderLine line : lines) {
                    if (line.unitPrice().currency() != currency) {
                        throw new IllegalArgumentException(
                            "Mixed currencies in one order"
                        );
                    }
                }
            }
        }

        // Hàm trả phiên bản mới, không sửa original.
        OrderSnapshot append(OrderLine line) {
            if (status != OrderStatus.DRAFT) {
                throw new IllegalStateException(
                    "Only DRAFT can accept new lines"
                );
            }
            Objects.requireNonNull(line, "line");

            List<OrderLine> nextLines =
                new ArrayList<>(lines);
            nextLines.add(line);

            return new OrderSnapshot(
                id,
                customerId,
                nextLines,
                status,
                Math.addExact(revision, 1L)
            );
        }

        OrderSnapshot approve() {
            if (status != OrderStatus.DRAFT
                    || lines.isEmpty()) {
                throw new IllegalStateException(
                    "Cannot approve this order"
                );
            }
            return new OrderSnapshot(
                id,
                customerId,
                lines,
                OrderStatus.APPROVED,
                Math.addExact(revision, 1L)
            );
        }

        Money total(Currency expectedCurrency) {
            Objects.requireNonNull(
                expectedCurrency, "expectedCurrency"
            );
            Money sum = new Money(0L, expectedCurrency);
            for (OrderLine line : lines) {
                sum = sum.plus(line.lineTotal());
            }
            return sum;
        }

        boolean sameEntityAs(OrderSnapshot other) {
            return other != null && id.equals(other.id);
        }
    }

    static void assertEqual(
        Object expected,
        Object actual,
        String context
    ) {
        if (!Objects.equals(expected, actual)) {
            throw new AssertionError(
                context + ": expected=" + expected
                    + ", actual=" + actual
            );
        }
    }

    public static void main(String[] args) {
        OrderId inputId = new OrderId(" ord-0042 ");
        OrderId canonicalId = new OrderId("ORD-0042");
        assertEqual(canonicalId, inputId, "ID normalization");

        CustomerId customerId = new CustomerId("CUS-007");
        ProductId productA = new ProductId("sku-a");
        ProductId productB = new ProductId("SKU-B");

        OrderLine first = new OrderLine(
            productA,
            new Money(250L, Currency.VND),
            2
        );
        OrderLine second = new OrderLine(
            productB,
            new Money(100L, Currency.VND),
            1
        );

        OrderSnapshot draft = new OrderSnapshot(
            inputId,
            customerId,
            List.of(first),
            OrderStatus.DRAFT,
            0L
        );

        OrderSnapshot expanded = draft.append(second);
        OrderSnapshot approved = expanded.approve();

        assertEqual(0L, draft.revision(), "draft revision");
        assertEqual(1L, expanded.revision(), "expanded revision");
        assertEqual(2L, approved.revision(), "approved revision");
        assertEqual(1, draft.lines().size(), "draft unchanged");
        assertEqual(2, expanded.lines().size(), "new snapshot");
        assertEqual(
            new Money(600L, Currency.VND),
            approved.total(Currency.VND),
            "order total"
        );

        // Hai snapshot khác state nhưng cùng entity.
        assertEqual(true,
            draft.sameEntityAs(approved),
            "same Order identity");
        assertEqual(false,
            draft.equals(approved),
            "different snapshot states");

        // Chỉ minh họa repository in-memory, không có transaction.
        Map<OrderId, OrderSnapshot> repository = new HashMap<>();
        repository.put(draft.id(), draft);
        repository.put(approved.id(), approved);

        assertEqual(1, repository.size(), "one entity key");
        assertEqual(
            approved,
            repository.get(new OrderId("ORD-0042")),
            "lookup by typed ID"
        );

        System.out.println(draft);
        System.out.println(approved);
        System.out.println("All domain type checks passed");
    }
}
~~~

### Cách đọc case study

`OrderId`, `CustomerId` và `ProductId`:

- Là **value objects dùng làm typed identity values**.
- Có format và chuẩn hóa riêng.
- Được so theo giá trị, không theo địa chỉ object.

`Money` và `OrderLine`:

- Là **value objects mô tả trạng thái/đại lượng**.
- Có invariant và phép biến đổi tạo giá trị mới.
- Không tự mang lifecycle identity độc lập.

`OrderSnapshot`:

- Là **value snapshot** mô tả trạng thái một **Order entity**.
- So `record.equals` theo **toàn bộ state**.
- So `sameEntityAs` theo **OrderId**.
- Thay state bằng **snapshot mới giữ ID cũ**, tăng revision.

`Map<OrderId,OrderSnapshot>`:

- Giữ **một phiên bản hiện hành cho mỗi ID** trong ví dụ.
- **Không phải repository production**, không triển khai atomic update, auth, transaction, persistence hay concurrency.

## 33. Kết quả và giới hạn của case study

Với dữ liệu:

~~~text
Order ORD-0042 / Customer CUS-007

Snapshot v0: DRAFT
  SKU-A: 250 × 2 = 500 VND

Snapshot v1: DRAFT
  SKU-A: 250 × 2 = 500 VND
  SKU-B: 100 × 1 = 100 VND

Snapshot v2: APPROVED
  subtotal = 600 VND
~~~

Hai version cùng `OrderId` nhưng khác `revision`, `lines` hoặc `status`, vì vậy:

~~~java
draft.sameEntityAs(approved) // true
draft.equals(approved)       // false
~~~

**Lưu ý về currency:** `VND` trong bài được mô hình bằng `minorUnits` là số nguyên. Trong thanh toán thật, mỗi currency có quy tắc số chữ số thập phân riêng, làm tròn và chuyển đổi; mô hình bài tập không thực hiện FX và không quyết định tự động số chữ số thập phân.

**Lưu ý về kết quả thuần:** `append`/`approve` không có side effect lên object nguồn. Nhưng một hệ thống thật muốn **lưu** version mới vẫn cần repository I/O, version checks và xử lý exception/lỗi theo hợp đồng.

## 34. Vì sao một typed ID là giá trị nhưng không phải «một entity thu nhỏ»?

~~~java
OrderId id1 = new OrderId("ORD-0042");
OrderId id2 = new OrderId("ORD-0042");

assert id1.equals(id2);
~~~

Sự bằng nhau của hai ID **không** làm chúng thành hai entity. Cũng không có state đơn hàng nằm trong object `OrderId`; nó chỉ giữ một khóa để tra cứu/đối chiếu entity.

~~~text
OrderId("ORD-0042") ---> nhận diện ---> Order entity
                                              |
                           +------------------+------------------+
                           |                  |                  |
                      snapshot v0        snapshot v1         snapshot v2
~~~

**Đừng đưa toàn bộ thông tin entity vào ID object**, ví dụ giá tiền và trạng thái. ID nên ổn định; state của entity nên có nơi biểu diễn riêng.

## 35. Thế nào là equality nhất quán theo thời gian?

Với một VO bất biến:

~~~java
Money first = new Money(100L, Currency.VND);
Money second = new Money(100L, Currency.VND);
~~~

Ta mong:

\[
first.equals(second)=true
\]

và giá trị hash tương thích:

\[
first.equals(second)\Rightarrow
first.hashCode()=second.hashCode().
\]

`record` sinh `equals`/`hashCode` từ các component. Nhưng khi component mutable, equality/hash có thể **thay đổi theo thời gian**:

~~~java
record BadKey(List<String> tags) {}

List<String> source = new ArrayList<>(List.of("A"));
BadKey key = new BadKey(source);

Map<BadKey, Integer> index = new HashMap<>();
index.put(key, 1);
source.add("B");

// index.get(key) có thể không tìm thấy vị trí đã put.
~~~

**Kết luận:** value object dùng làm key cần các component tham gia equality/hash **ổn định**, đặc biệt khi chia sẻ qua cache hoặc map.

## 36. Equality của số thực có các góc cạnh riêng

`double` là primitive, nhưng không mang semantics số thực toán học lý tưởng:

~~~java
double x = 0.1 + 0.2;
double y = 0.3;

System.out.println(x == y); // false, do làm tròn nhị phân.
~~~

Với `NaN`:

~~~java
double nan = Double.NaN;
System.out.println(nan == nan); // false.
~~~

Record chứa `double` được Java đặc tả equality phù hợp các phép so sánh kiểu wrapper số thực; **không mặc định** rằng equality một record chứa `double` giống hoàn toàn operator `==` với mọi giá trị biên như NaN và signed zero.

Nếu mô hình **giá trị đo lường**:

- Quyết định precision và tolerance theo miền.
- Phân biệt `equals` ổn định để làm hash key với `approximatelyEqual` theo sai số.
- Nếu một đại lượng cần **chính xác**, dùng mô hình số có đơn vị và định dạng phù hợp.

**Không nên override `equals` dùng epsilon một cách tùy tiện**: phép «gần bằng» có thể không bắc cầu, làm hỏng hợp đồng equivalence relation và collection kiểu hash.

## 37. Không so định danh bằng mô tả của thực thể

Hai khách hàng:

~~~java
record CustomerSnapshot(
    CustomerId id,
    String displayName
) {}

CustomerSnapshot a = new CustomerSnapshot(
    new CustomerId("CUS-007"),
    "Nguyễn An"
);
CustomerSnapshot b = new CustomerSnapshot(
    new CustomerId("CUS-008"),
    "Nguyễn An"
);
~~~

~~~java
System.out.println(
    a.displayName().equals(b.displayName())
); // true

System.out.println(a.id().equals(b.id())); // false
~~~

**Tên trùng không chứng minh cùng identity**. Ngược lại, khi khách hàng đổi tên, ID vẫn ổn định nếu hệ thống giữ quy tắc đó.

Các thuộc tính như email, số điện thoại, địa chỉ hoặc mã hiển thị **có thể là identity ở một miền cụ thể** nếu nghiệp vụ xác định như vậy, nhưng không tự trở thành identity chỉ vì chúng có vẻ duy nhất trong một bộ dữ liệu hiện tại.

## 38. Entity identity và lịch sử thay đổi

Trong một hệ thống cần audit:

~~~text
OrderId = ORD-0042

Revision 0: CREATED
Revision 1: LINE_ADDED
Revision 2: APPROVED
~~~

**Có hai loại câu hỏi:**

- «Đây có phải cùng đơn hàng?» → `OrderId`.
- «Đây có phải cùng snapshot?» → `OrderId` + `revision` + state theo định nghĩa.

Nếu cache theo ID:

~~~text
cache[OrderId] = latest snapshot
~~~

thì một update cần invalidate/replace entry. Nếu cache lịch sử:

~~~text
history[(OrderId, Revision)] = snapshot
~~~

thì cả ID và revision cần được dùng đúng scope. Đây là lý do **typed ID + typed version** giúp thiết kế caching và event processing rõ ràng.

## 39. Mô hình chức năng: functional core và imperative shell

Trong thiết kế functional:

~~~text
HTTP/DB input
    |
    v
parse & validate ở biên
    |
    v
typed commands / value objects
    |
    v
pure domain transformation
    |
    v
new OrderSnapshot + domain decision
    |
    v
repository transaction / side effects
~~~

Các bước thuộc **functional core**:

- Kiểm invariant của value object.
- Tính `Money.plus`, `Money.times`.
- `OrderSnapshot.append`, `approve` trên input ổn định.
- So ID hoặc state theo hợp đồng.

Các bước thuộc **imperative shell**:

- Cấp ID khi cần nguồn uniqueness.
- Đọc/ghi repository.
- Kiểm quyền truy cập.
- Transaction, retry, optimistic locking, gửi sự kiện.
- Đọc đồng hồ và quyết định request-scope context.

**Có thể giữ core thuần mà vẫn thao tác với entity identity**. Identity được truyền vào core như dữ liệu có kiểu; shell chịu trách nhiệm quản lý sự tồn tại và nhất quán của entity trong thế giới bên ngoài.

## 40. Không cần đóng gói mọi phép tính trong entity mutable

Một thiết kế quá phụ thuộc mutation:

~~~java
// Minh họa phản mẫu:
// order.setStatus(APPROVED);
// order.getLines().add(line);
// repository.save(order);
~~~

Khi cùng object được chia sẻ cho nhiều nơi, mutation có thể làm thay đổi những phép tính đã thực hiện trước đó.

Với snapshot bất biến:

~~~java
OrderSnapshot next = current.append(line);
~~~

`current` vẫn là snapshot cũ; `next` mới. Điều đó hữu ích cho:

- Test giá trị trước/sau.
- Audit và sự kiện.
- Tối ưu concurrency ở mức đọc.
- Hợp thành các hàm thuần.
- Tránh getter trả mutable alias.

**Nhưng:** một entity lớn được copy cấu trúc mỗi lần thay đổi có thể tốn bộ nhớ/thời gian. Với nhiều phiên bản và cập nhật sâu, cân nhắc persistent data structures hoặc một boundary mutable được quản lý chặt, miễn giữ đúng hợp đồng.

## 41. Parse primitive tại biên không phải validation nghiệp vụ

~~~java
long raw = Long.parseLong("1200");
~~~

Lời gọi trên chỉ xác nhận chuỗi có thể được chuyển thành `long`. Nó **không chứng minh**:

- Số đó thuộc đơn vị cents hay VND.
- Giá trị phù hợp ngưỡng nghiệp vụ.
- Currency hợp lệ.
- Bản ghi dùng `raw` thuộc khách hàng nào.
- Giá trị lấy từ input có được quyền sử dụng không.

Khi parse ID:

~~~java
String rawId = " ord-0042 ";
OrderId id = new OrderId(rawId);
~~~

Constructor của `OrderId` có thể validate và canonicalize theo luật đã chọn. Nhưng `new OrderId(...)` cũng **không chứng minh ID tồn tại trong repository**. Ta phải phân biệt:

\[
\text{parse} \ne \text{validate domain rule} \ne \text{lookup existence}.
\]

Nhiều lỗi thiết kế xuất hiện khi một helper tên `validate` cố gắng làm cả ba việc, rồi giấu I/O trong constructor của một VO vốn nên dễ suy luận.

## 42. Parse và Result: lỗi đầu vào là dữ liệu có thể mô hình hóa

Ví dụ API chỉ cần biết chuỗi có biểu diễn OrderId hợp lệ không:

~~~java
static java.util.Optional<OrderId> tryOrderId(String raw) {
    if (raw == null) {
        return java.util.Optional.empty();
    }
    try {
        return java.util.Optional.of(new OrderId(raw));
    } catch (IllegalArgumentException invalid) {
        return java.util.Optional.empty();
    }
}
~~~

`Optional<OrderId>` diễn đạt «có ID đúng định dạng hoặc không có». Tuy nhiên, nó làm mất chi tiết **vì sao** input không hợp lệ.

Nếu API trả lỗi cho người dùng, có thể tạo một **algebraic data type**:

~~~java
sealed interface ParseOrderIdResult
    permits ValidOrderId, InvalidOrderId {}

record ValidOrderId(OrderId id)
    implements ParseOrderIdResult {}

record InvalidOrderId(String code, String message)
    implements ParseOrderIdResult {}
~~~

Sau đó một parser trả:

~~~java
static ParseOrderIdResult parseOrderId(String raw) {
    if (raw == null || raw.isBlank()) {
        return new InvalidOrderId(
            "MISSING_ID", "Order ID is blank"
        );
    }
    try {
        return new ValidOrderId(new OrderId(raw));
    } catch (IllegalArgumentException ex) {
        return new InvalidOrderId(
            "INVALID_FORMAT", "Order ID has invalid format"
        );
    }
}
~~~

**Đây là dữ liệu hóa một kết quả có hai khả năng** (thành công hoặc thất bại), không nhất thiết cần exception để truyền lỗi nghiệp vụ thông thường ở mọi tầng.

### Ranh giới giữa lỗi và điều kiện tiền đề

- Constructor VO có thể **ném exception** khi caller lập trình sai hợp đồng hoặc parse input chưa kiểm.
- Parser ở biên có thể chuyển input sai thành **Result/ValidationError** có nhãn.
- Repository có thể trả `NotFound`, `Forbidden`, `Conflict`… theo chính sách riêng.

**Không đưa network call vào `OrderId` constructor** để «xác minh ID tồn tại»: như vậy một VO sẽ phụ thuộc I/O, khó test và không còn là một phép tạo giá trị đơn giản.

## 43. Null, Optional và trạng thái chưa tồn tại

Primitive không thể null:

~~~java
long count = 0L;
~~~

Reference có thể null:

~~~java
OrderId orderId = null;
~~~

Nhưng `null` không giải thích đây là:

- ID chưa được cấp.
- Người dùng không cung cấp.
- Input bị lỗi.
- Record đã xóa.
- Người gọi quên gán trường.

Thay vì dùng một `OrderId?` ngầm, ta có thể:

1. Tách `NewOrderDraft` và `SavedOrder`.
2. Dùng `Optional<OrderId>` ở API trả về khi absence là trường hợp bình thường.
3. Dùng `Result<OrderId,Error>` khi cần giữ lý do thất bại.
4. Dùng `enum` hoặc sealed hierarchy nếu có nhiều trạng thái loại trừ nhau.

**Tránh sentinel:** `id=-1`, `id=""` hoặc `UUID(0,0)` có thể vô tình đi xa qua hệ thống và bị hiểu như ID thật. Type/state nên thể hiện rõ tình huống «chưa có ID».

## 44. Khi nào dùng enum và sealed interface thay vì String?

Phản mẫu:

~~~java
record OrderSnapshot(String status) {}

// "APPROVED", "Approve", "aprove" đều compile.
~~~

Khi tập trạng thái là hữu hạn:

~~~java
enum OrderStatus {
    DRAFT,
    APPROVED,
    SHIPPED,
    CANCELLED
}
~~~

Một hệ thống có **những trạng thái mang dữ liệu khác nhau** có thể dùng sealed interface:

~~~java
sealed interface PaymentState
    permits Pending, Settled, Failed {}

record Pending() implements PaymentState {}
record Settled(String transactionId) implements PaymentState {}
record Failed(String reason) implements PaymentState {}
~~~

Các loại này giúp:

- Ngăn chuỗi trạng thái tùy ý.
- Phân biệt những dữ liệu chỉ tồn tại trong một trạng thái.
- Hỗ trợ compiler/rà soát nhánh khi xử lý một tập trường hợp đóng.

**Đừng nhầm:** `OrderStatus` là một **giá trị trạng thái**, không phải `OrderId`. Trạng thái đổi trong vòng đời entity; ID được giữ ổn định theo luật của miền.

## 45. ID có kiểu ở API nhưng cần chuyển biểu diễn ở I/O

HTTP, JSON và database thường lưu ID ở dạng chuỗi hoặc UUID:

~~~json
{
  "orderId": "ORD-0042",
  "customerId": "CUS-007",
  "totalMinorUnits": 600,
  "currency": "VND"
}
~~~

Payload này có **kiểu biểu diễn bên ngoài**; trong core:

~~~java
record OrderDto(
    String orderId,
    String customerId,
    long totalMinorUnits,
    String currency
) {}
~~~

và:

~~~java
record OrderView(
    OrderId orderId,
    CustomerId customerId,
    Money total
) {}
~~~

Một adapter tại biên cần:

1. Parse `String -> OrderId`, `String -> CustomerId`.
2. Parse `String currency -> Currency` và xác định minor unit.
3. Validate số tiền.
4. Chuyển lỗi thành response phù hợp.
5. Khi serialize ra ngoài, chọn format chuẩn và tránh làm lộ dữ liệu nhạy cảm.

**Không nhất thiết đưa các record miền thẳng vào JSON serializer như API công khai**. DTO giúp ổn định hợp đồng I/O trong khi mô hình miền có thể phát triển độc lập.

## 46. Khi thay đổi format ID cần kế hoạch migration

Giả sử hệ thống cũ dùng:

~~~text
OrderId = "42"
~~~

Hệ thống mới muốn:

~~~text
OrderId = "ORD-0042"
~~~

Không thể chỉ sửa regex trong constructor rồi giả định dữ liệu lịch sử vẫn hoạt động. Phải đánh giá:

- Records cũ đang lưu định dạng nào?
- External links, email, API clients đã ghi nhớ mã cũ chưa?
- ID cũ/new có thể trùng hoặc va chạm mapping không?
- Luồng import cần chuyển alias thành canonical ID thế nào?
- Quan hệ giữa các bản ghi có phụ thuộc khóa cũ không?
- Cần đọc cả hai format trong giai đoạn chuyển tiếp không?

Một mô hình có thể phân biệt:

~~~java
record LegacyOrderKey(String value) {}
record OrderId(String canonicalValue) {}
~~~

Rồi có một **mapping được quản lý ở biên/repository**, thay vì để mọi domain method tự đoán format.

**Typed ID không tự giải quyết migration** nhưng giúp đánh dấu rõ nơi cần chuyển đổi và nơi chỉ nên nhận canonical ID.

## 47. Generic typed ID: tiện dụng nhưng không nên giấu ngữ nghĩa

Một số hệ thống dùng generic wrapper:

~~~java
record Id<T>(String value) {}

final class OrderTag {}
final class CustomerTag {}

Id<OrderTag> orderId = new Id<>("42");
Id<CustomerTag> customerId = new Id<>("42");
~~~

Về mặt generic type checking, `Id<OrderTag>` khác `Id<CustomerTag>` ở những lời gọi có type tĩnh.

Nhưng lưu ý:

- **Type erasure** làm generic type argument không được giữ đầy đủ ở runtime.
- `record Id<T>` không tự có validation theo từng miền.
- Thành phần `value` giống nhau có thể dẫn đến `equals` coi các wrapper **bằng nhau ở runtime**, vì record `equals` không tự so generic type argument đã bị erase.
- Kiểu `OrderTag` chỉ đóng vai trò phantom type; không phải identity thật của Order.

Nếu runtime equality, serialization, validation và phân biệt namespace là yêu cầu quan trọng, các record riêng như `OrderId`/`CustomerId` thường **an toàn và dễ hiểu hơn**.

### Cẩn trọng với equals của Id<T>

~~~java
Id<OrderTag> a = new Id<>("42");
Id<CustomerTag> b = new Id<>("42");

System.out.println(a.equals(b)); // true theo record value ở runtime.
~~~

Lập luận «compiler không cho truyền nhầm ID» **không có nghĩa** generic wrapper tự bảo đảm **runtime cross-type identity separation**. Nếu cần cả hai, hãy mã hóa loại/phạm vi ID vào value hoặc dùng những class riêng.

## 48. Domain ID và tính bảo mật dữ liệu

Giả sử API:

~~~text
GET /orders/ORD-0042
~~~

Không được suy rằng người dùng biết mã đơn có quyền truy cập đơn ấy. Mã đơn thường là **identifier**, không phải **bearer credential**.

Các ranh giới riêng:

1. **Format**: chuỗi có đúng kiểu `OrderId`?
2. **Existence**: đơn hàng đó có trong repository không?
3. **Scope**: ID có thuộc tenant/namespace hợp lệ không?
4. **Permission**: principal có quyền đọc/sửa entity không?
5. **Version**: thao tác update có dựa trên revision hiện hành không?

Một API an toàn cần xét các bước này theo threat model và chính sách cụ thể. Dùng UUID khó đoán có thể giảm việc quét ID dễ dàng, nhưng **không thay kiểm authorization**.

## 49. Chọn giữa primitive và VO theo tỷ lệ lợi ích/chi phí

Không phải mọi số nguyên cần tạo record:

~~~java
for (int i = 0; i < 10; i++) {
    // i là chỉ số vòng lặp cục bộ; int thường đủ rõ.
}
~~~

Nhưng:

~~~java
static Money calculateCharge(
    CustomerId customer,
    OrderId order,
    Money amount
) {
    // Chữ ký mô tả rõ các miền dữ liệu.
    return amount;
}
~~~

Trường hợp đáng tạo VO/typed ID:

- Nhiều tham số cùng primitive type dễ đảo.
- Dữ liệu có invariant phải kiểm ở nhiều nơi.
- Đơn vị đo, currency hoặc timezone quan trọng.
- Equality và canonicalization cần được chuẩn hóa.
- API public/internal rộng, nhiều người sử dụng.
- Value được dùng làm map key hoặc qua nhiều module.

Trường hợp giữ primitive có thể hợp lý:

- Biến cục bộ ngắn, hiển nhiên.
- Counter/index của vòng lặp.
- Đường nóng có phép toán đơn giản và profiler chứng minh wrapper gây chi phí.
- Một module có ranh giới kiểu miền rõ ở ngoài và dùng primitive nội bộ có kiểm soát.

**Không chọn một cực đoan:** «mọi thứ là primitive» gây lỗi miền; «mọi giá trị trung gian đều là record» có thể tăng boilerplate và chi phí không cần thiết.

## 50. Hiệu năng, boxing và memory layout

Java 17 có sự khác nhau giữa primitive và wrapper objects:

~~~java
long[] primitiveValues = new long[1_000_000];
List<Long> boxedValues = new ArrayList<>();
~~~

Một array `long[]` lưu các primitive elements theo biểu diễn mảng. `List<Long>` lưu references tới wrapper values (với boxing theo cách thêm phần tử), có thể kéo theo cấp phát và chi phí truy cập bộ nhớ lớn hơn tùy workload.

Một `record Money(long,Currency)` cũng là **reference object** trong Java 17, không phải primitive mới; khi có hàng triệu instance, chi phí allocation/GC cần được đo. **Đừng nhầm value object theo mô hình miền với một kiểu «primitive-like» ở mức VM**.

Những điều nên đo:

- Throughput của xử lý hàng loạt.
- Allocation rate và retained heap.
- GC pauses.
- Chi phí boxing/unboxing và phương thức gọi.
- Khả năng inline/JIT và cache locality.

**Tối ưu an toàn:** giữ typed value ở **ranh giới API** để bảo vệ nghĩa miền; khi profiler cho thấy bottleneck thật sự, cân nhắc tối ưu representation trong thuật toán nội bộ mà không làm thay đổi hợp đồng public.

## 51. Tư duy về giá trị và identity trong thiết kế tổng quát

Một cách phân loại nhanh:

~~~text
Value:
  Money(100,VND)
  DateRange(2026-01-01,2026-01-31)
  Temperature(20,C)

Domain ID (thường cũng là value object):
  CustomerId("CUS-007")
  OrderId("ORD-0042")
  TenantOrderKey(TenantId,OrderId)

Entity snapshots:
  CustomerSnapshot(CustomerId,name,email,revision)
  OrderSnapshot(OrderId,lines,status,revision)
~~~

**Nhận xét:**

- Value objects thường có **state = ý nghĩa giá trị**.
- Domain IDs có **giá trị được dùng để nhận diện một entity**.
- Entity snapshots là **giá trị bất biến mô tả trạng thái** của entity có identity.
- Repository/transaction mới quyết định entity có tồn tại, thuộc tenant nào và revision nào đang hiện hành.

Khi tách được các vai trò, code dễ hợp thành những hàm xử lý giá trị mà không quên các ràng buộc identity ở biên hệ thống.

## 52. Kiểm thử value equality và typed IDs

Để bổ sung vào `DomainTypesLab`:

~~~java
static void testTypedIdentity() {
    OrderId a = new OrderId("ord-0042");
    OrderId b = new OrderId(" ORD-0042 ");

    assertEqual(a, b, "canonicalized OrderId values");
    assertEqual(a.hashCode(), b.hashCode(), "hash contract");

    CustomerId customer = new CustomerId("CUS-007");
    assertEqual(false,
        a.equals(customer),
        "different domain ID types");

    Map<OrderId, String> cache = new HashMap<>();
    cache.put(a, "order");
    assertEqual("order", cache.get(b), "typed ID map lookup");
}
~~~

Đoạn test này kiểm:

- Hai mã `OrderId` đúng format nhưng khác cách viết **canonicalize thành cùng giá trị**.
- `equals` bằng nhau thì `hashCode` bằng nhau.
- `OrderId` và `CustomerId` không bị so thành cùng một ID.
- Typed ID bất biến hoạt động ổn định làm key của map.

**Giới hạn:** `OrderId` có prefix bắt buộc trong đặc tả ví dụ. Chúng ta đang so loại ID theo **record class khác nhau**, không suy ra một UUID trùng value trong hai hệ thống là cùng một entity.

## 53. Kiểm thử invariant: dữ liệu không hợp lệ phải bị từ chối

Đặt trong `DomainTypesLab`:

~~~java
static void expectIllegalArgument(
    Runnable action,
    String context
) {
    try {
        action.run();
    } catch (IllegalArgumentException expected) {
        return;
    }
    throw new AssertionError(
        "Expected IllegalArgumentException: " + context
    );
}

static void testInvalidInputs() {
    expectIllegalArgument(
        () -> new OrderId("NOT-AN-ORDER"),
        "invalid OrderId"
    );

    expectIllegalArgument(
        () -> new Money(-1L, Currency.VND),
        "negative price"
    );

    expectIllegalArgument(
        () -> new OrderLine(
            new ProductId("SKU-A"),
            new Money(100L, Currency.VND),
            0
        ),
        "zero quantity"
    );

    expectIllegalArgument(
        () -> new OrderSnapshot(
            new OrderId("ORD-0042"),
            new CustomerId("CUS-007"),
            List.of(),
            OrderStatus.APPROVED,
            0L
        ),
        "empty approved order"
    );
}
~~~

`Objects.requireNonNull` thường ném `NullPointerException` chứ không phải `IllegalArgumentException`, nên test null phải **kiểm đúng exception contract** thay vì dùng helper trên cho mọi lỗi.

~~~java
static void testNullId() {
    try {
        new OrderId(null);
        throw new AssertionError("null ID accepted");
    } catch (NullPointerException expected) {
        // Constructor đã từ chối null.
    }
}
~~~

Trong dự án thực tế, có thể dùng JUnit `assertThrows` để viết ngắn gọn và đưa exception message/code vào kiểm thử.

## 54. Kiểm thử Money theo luật giá trị

Với cùng currency và trong miền không overflow:

\[
(a+b)+c=a+(b+c)
\]

\[
a+0=a=0+a.
\]

Mô hình của bài dùng `Math.addExact`, nên **không có overflow im lặng**. Với số không âm trong miền kết quả vẫn nằm trong `long`:

~~~java
static void testMoneyLaws() {
    Money a = new Money(100L, Currency.VND);
    Money b = new Money(200L, Currency.VND);
    Money c = new Money(300L, Currency.VND);
    Money zero = new Money(0L, Currency.VND);

    assertEqual(a, a.plus(zero), "right identity");
    assertEqual(a, zero.plus(a), "left identity");

    assertEqual(
        a.plus(b).plus(c),
        a.plus(b.plus(c)),
        "associativity within valid long range"
    );

    assertEqual(
        a.times(3),
        a.plus(a).plus(a),
        "multiplication by 3"
    );
}
~~~

Thử currency khác:

~~~java
static void testCurrencyMismatch() {
    Money vnd = new Money(100L, Currency.VND);
    Money usd = new Money(100L, Currency.USD);

    expectIllegalArgument(
        () -> vnd.plus(usd),
        "cross-currency sum"
    );
}
~~~

**Không diễn giải:** «mỗi `Money` có cùng số `minorUnits` đều bằng nhau». Currency là thành phần của giá trị; `Money(100,VND)` khác `Money(100,USD)`.

## 55. Kiểm thử identity qua nhiều phiên bản

~~~java
static void testSnapshotIdentity() {
    OrderId id = new OrderId("ORD-0042");
    CustomerId customer = new CustomerId("CUS-007");
    OrderLine line = new OrderLine(
        new ProductId("SKU-A"),
        new Money(100L, Currency.VND),
        1
    );

    OrderSnapshot before = new OrderSnapshot(
        id, customer, List.of(line), OrderStatus.DRAFT, 0L
    );
    OrderSnapshot after = before.approve();

    assertEqual(true,
        before.sameEntityAs(after),
        "same entity");
    assertEqual(false,
        before.equals(after),
        "different snapshot state");
    assertEqual(0L, before.revision(), "original version");
    assertEqual(1L, after.revision(), "next version");
    assertEqual(OrderStatus.DRAFT,
        before.status(), "original unchanged");
    assertEqual(OrderStatus.APPROVED,
        after.status(), "approved state");
}
~~~

Test kiểm chính xác điều kiện:

~~~text
Cùng OrderId
  != cùng object instance
  != cùng state
  != cùng revision
~~~

Một phép so `before.equals(after)` trả false không có nghĩa «đây là hai đơn hàng khác nhau». Một phép so ID trả true cũng **không có nghĩa hai phiên bản có cùng nội dung**.

## 56. Kiểm thử defensive copy của snapshot

~~~java
static void testLineIsolation() {
    OrderLine line = new OrderLine(
        new ProductId("SKU-A"),
        new Money(100L, Currency.VND),
        1
    );
    List<OrderLine> source = new ArrayList<>();
    source.add(line);

    OrderSnapshot snapshot = new OrderSnapshot(
        new OrderId("ORD-0042"),
        new CustomerId("CUS-007"),
        source,
        OrderStatus.DRAFT,
        0L
    );

    source.clear();

    assertEqual(1, snapshot.lines().size(),
        "source mutation must not leak");

    try {
        snapshot.lines().clear();
        throw new AssertionError("list was mutable");
    } catch (UnsupportedOperationException expected) {
        // Không thể sửa qua accessor.
    }
}
~~~

Ở ví dụ, `OrderLine`, `Money` và typed IDs là các value object không có mutable child đáng kể, nên copy cấu trúc list đủ để bảo vệ nội dung snapshot theo hợp đồng. Nếu `OrderLine` chứa `StringBuilder`, `byte[]` hoặc DTO có setter, cần **snapshot sâu hơn**, không chỉ `List.copyOf`.

## 57. Property-based testing: sinh giá trị có miền rõ

Property testing hữu ích vì VO và typed IDs có luật ổn định, dễ phát biểu:

~~~text
For every valid OrderId raw input:
  parse(normalize(raw)) == parse(raw)

For every valid Money a, b of same currency:
  a.plus(b) uses same currency
  a.plus(zero) == a
  sum is exact or explicitly fails on overflow

For every valid OrderSnapshot s:
  s.approve() (when allowed) keeps s.id
  s.approve() does not mutate s
  next.revision == s.revision + 1

For every CustomerId c and OrderId o:
  methods requiring one domain ID cannot receive the other
  in statically typed Java code
~~~

**Quan trọng về generator:** 

- Sinh ID đúng và sai regex có chủ đích.
- Sinh giá trị trùng trước/sau canonicalization.
- Sinh `minorUnits` = 0, 1, `Long.MAX_VALUE`.
- Sinh currency khác nhau để kiểm phép cộng bị từ chối.
- Sinh revision 0 và `Long.MAX_VALUE` để kiểm overflow của tăng version.
- Sinh list rỗng, singleton và nhiều OrderLine.

Với property liên quan `Math.addExact`, phải **ràng buộc miền kết quả** hoặc phát biểu «trả kết quả chính xác **hoặc ném lỗi overflow**». Không viết property rằng mọi cặp `long` đều luôn cộng thành công.

### Kiểm runtime và kiểm compile-time khác nhau

Một chương trình có:

~~~java
static String showOrder(OrderId id) {
    return id.value();
}

// showOrder(new CustomerId("CUS-007")); // lỗi compiler.
~~~

Test runtime không thể «mong một đoạn code không compile chạy rồi trả false». Đây là **bảo đảm kiểu tĩnh**; có thể minh họa bằng compile-fail test nếu quy trình build hỗ trợ, hoặc dựa vào compiler để bảo vệ API. Trong STEP 4 của bài này, chúng ta chỉ trình bày ví dụ và hợp đồng; **chưa chạy compiler/build**.

## 58. Hai thứ không nên trộn trong một phép so

Ví dụ:

~~~text
OrderSnapshot a = <snapshot hợp lệ A>
OrderSnapshot b = <snapshot hợp lệ B>
~~~

Những câu hỏi cần **chọn phép so đúng**:

| Câu hỏi | Phép so theo ý nghĩa |
|---|---|
| Hai reference có cùng instance Java không? | `a == b` |
| Hai snapshot có cùng state không? | `a.equals(b)` với cấu trúc value đã thiết kế |
| Hai snapshot nói về cùng order không? | `a.id().equals(b.id())` trong đúng scope |
| Hai version có cùng revision không? | `a.id()` và `a.revision()` đều bằng |
| Hai Money có cùng số tiền & currency không? | `money1.equals(money2)` |
| Hai số tiền khác currency có tương đương theo FX không? | Cần **quy tắc quy đổi và thời điểm tỷ giá** riêng |
| ID chuỗi có đúng format không? | Constructor/parser `OrderId` |
| Entity được ID ấy nhận diện có tồn tại không? | Repository tại biên |
| Người dùng có quyền sửa entity không? | Authorization policy với context phù hợp |

Không nên viết một helper tên `areSame` cho tất cả các câu hỏi này. Tên như `sameEntityAs`, `equals`, `equivalentInCurrency`, `canUpdate` giúp người đọc hiểu đúng trách nhiệm.

## 59. Những ngộ nhận thường gặp

| Ngộ nhận | Giải thích đúng |
|---|---|
| «Primitive nào cũng có nghĩa nghiệp vụ rõ» | `long` không biết nó là tiền, thời gian hay ID |
| «Integer và int hoàn toàn như nhau» | Wrapper có null, boxing, object semantics |
| «== luôn so giá trị» | Trên reference, `==` so identity của object |
| «String là primitive» | `String` là class bất biến, không thuộc 8 primitive types |
| «record luôn là VO bất biến sâu» | Record có field final nhưng child references có thể mutable |
| «Cùng amount là cùng Money» | Currency và đơn vị là một phần giá trị |
| «Money dùng double là chính xác như toán học» | Floating point có sai số nhị phân/làm tròn |
| «Tất cả VO phải có database ID» | VO thường được nhận diện theo giá trị, không cần entity ID |
| «Domain ID không thể là VO» | Typed ID thường là một VO của chính định danh |
| «Hai entity trùng tên là cùng entity» | Tên không mặc nhiên là identity |
| «Cùng ID thì toàn bộ state phải giống» | Một entity có thể đổi state/revision |
| «record.equals là so cùng entity» | Record snapshot thường so toàn bộ component state |
| «Constructor ID bảo đảm uniqueness» | Uniqueness cần cấp phát/ràng buộc repository |
| «UUID là quyền truy cập» | Identifier không phải credential |
| «ID đúng format nghĩa entity tồn tại» | Cần lookup và kiểm scope |
| «Hai ID=42 ở hai tenant là cùng đơn» | Identity có thể chỉ unique trong tenant |
| «Revision chính là OrderId» | Revision chỉ xác định version khi gắn với entity |
| «Snapshot immutable tự tránh lost update» | Ghi đồng thời vẫn cần transaction/CAS/version check |
| «Generic Id<T> luôn phân biệt loại ở runtime» | Type erasure không tự thêm type tag vào equality |
| «Optional.empty giải thích mọi lý do thiếu dữ liệu» | Absence không chứa mã lỗi |
| «Mọi giá trị nhỏ phải tạo record» | Kiểu miền nên dùng ở nơi có lợi ích ngữ nghĩa |
| «VO không có chi phí runtime» | Java 17 record vẫn là reference object; phải đo |

## 60. Bài tập vận dụng

**Bài 1 — Phân loại kiểu.** Trong Java, `int`, `long`, `double`, `boolean`, `String`, `Integer` và `Money`, kiểu nào thực sự là primitive? Vì sao `String` không thuộc nhóm này?

**Bài 2 — Boxing.** Với `Integer count = null; int n = count;`, điều gì xảy ra khi chạy? Nó khác `int n = 0;` thế nào?

**Bài 3 — So sánh.** Với hai `new String("A")` khác nhau, hãy dự đoán kết quả `a == b` và `a.equals(b)`. Khi nào nên dùng `==` trên reference?

**Bài 4 — Primitive obsession.** Một API `send(String customerId,String orderId,long amount)` có những rủi ro ngữ nghĩa gì? Hãy sửa chữ ký bằng kiểu miền.

**Bài 5 — Value object.** Nêu ít nhất bốn đặc trưng mong muốn của một VO và một ví dụ VO không cần ID.

**Bài 6 — Record nông.** Tại sao `record Basket(List<String> items){}` chưa đủ an toàn khi caller giữ `ArrayList` nguồn? Viết compact constructor phù hợp.

**Bài 7 — Nested mutation.** Nếu `List.copyOf` chứa các `StringBuilder` mutable, dữ liệu quan sát qua list có đổi được không? Đề xuất cách freeze.

**Bài 8 — Money equality.** So `Money(100,VND)` với `Money(100,USD)`. Vì sao bằng nhau về số nguyên chưa đủ để coi hai tiền là cùng giá trị?

**Bài 9 — Cộng tiền.** Tại sao `Money.plus` cần kiểm currency và overflow? Với `Long.MAX_VALUE` cộng thêm 1, hợp đồng nên làm gì?

**Bài 10 — BigDecimal.** Giải thích sự khác nhau giữa `new BigDecimal("1.0").equals(new BigDecimal("1.00"))` và `compareTo`. Vì sao điều này quan trọng khi VO dùng làm key?

**Bài 11 — Đơn vị đo.** Cho `long distance=500` và `long duration=1000`. Thiết kế hai record để không thể truyền nhầm chúng trong một method.

**Bài 12 — ID như VO.** Tại sao `OrderId("ORD-0042")` có thể là VO dù nó đại diện entity Order? Khác biệt giữa **giá trị ID** và **state của entity** là gì?

**Bài 13 — Typed ID.** Viết `record CustomerId(String value)` và `record OrderId(String value)` với validation đơn giản. Nêu lỗi compiler được ngăn so với dùng `String` chung.

**Bài 14 — Canonicalization.** Vì sao `new OrderId(" ord-0042 ")` có thể bằng `new OrderId("ORD-0042")` trong mô hình bài? Khi nào tự uppercase ID là sai?

**Bài 15 — Uniqueness.** Tạo hai `new OrderId("ORD-0042")` cùng giá trị. Điều đó có tạo hai Order entity độc lập hay vi phạm uniqueness không?

**Bài 16 — Technical/natural key.** Một ứng dụng dùng email làm khóa nhận diện khách hàng. Nếu email đổi được, rủi ro gì xảy ra? Đề xuất một identity khác.

**Bài 17 — Tenant scope.** Hai tenant đều có đơn số 42. Vì sao `OrderId(42)` không đủ làm global key? Xây kiểu `OrderKey(TenantId,OrderId)`.

**Bài 18 — UUID.** Nêu hai lợi ích và hai giới hạn của UUID cho domain ID. Tại sao UUID không thay thế unique constraint và authorization?

**Bài 19 — Lifecycle.** Nếu DB cấp ID chỉ sau khi lưu, có nên dùng `OrderId(-1)` cho một đơn chưa lưu không? Đề xuất typed model khác.

**Bài 20 — Snapshot equality.** Hai `OrderSnapshot` cùng ID, một có status `DRAFT` và revision 1, cái kia `APPROVED` và revision 2. `equals` của record và phép so ID cho kết quả gì?

**Bài 21 — Identity với cùng nội dung.** Hai khách hàng có cùng `displayName` nhưng khác `CustomerId`. Nên coi là một hay hai entity? Vì sao?

**Bài 22 — Version.** Phân biệt `OrderId`, `Revision` và `OrderVersion(OrderId,Revision)`. Kiểu nào nhận diện một entity, kiểu nào nhận diện một phiên bản?

**Bài 23 — Lost update.** Hai writer đọc revision 4 rồi cùng ghi revision 5. Bất biến của snapshot có tự chặn lost update không? Cần điều kiện nào ở repository?

**Bài 24 — Hash key.** Dùng một record chứa `List<String>` mutable làm key trong `HashMap` có thể gây lỗi gì nếu list thay đổi? Cách sửa?

**Bài 25 — Idempotency.** Khi client retry tạo đơn với cùng key K, vì sao `IdempotencyKey` không nhất thiết bằng `OrderId`? Hệ thống cần lưu những gì?

**Bài 26 — Parse vs tồn tại.** Tại sao `new OrderId("ORD-0042")` thành công không chứng minh đơn ấy tồn tại? Chỗ nào nên kiểm tồn tại?

**Bài 27 — Parse error.** Với input OrderId là chuỗi rỗng hoặc chuỗi sai regex, khi nào trả `Optional<OrderId>`, khi nào dùng `Result<OrderId,ParseError>`?

**Bài 28 — Null.** Một method nhận `OrderId` nhưng caller truyền null. Thay sentinel `""` bằng `Optional<OrderId>` có đủ cho mọi trường hợp không? Khi nào nên dùng hai kiểu cho giai đoạn chưa/có ID?

**Bài 29 — Enum.** Thay `String status` bằng `OrderStatus` có lợi gì? Enum status có phải domain identity của đơn không?

**Bài 30 — DTO boundary.** Vì sao HTTP JSON có `"orderId": "ORD-0042"` không có nghĩa core phải nhận mọi `String` raw? Vẽ/viết chuỗi chuyển đổi tới typed ID.

**Bài 31 — Migration.** Từ `"42"` sang `"ORD-0042"`, kể ít nhất bốn vấn đề cần giải quyết trước khi đổi regex trong constructor.

**Bài 32 — Generic Id<T>.** Với `record Id<T>(String value){}`, tại sao `Id<OrderTag>("42")` và `Id<CustomerTag>("42")` có thể `equals` nhau ở runtime? Type erasure có ý nghĩa gì?

**Bài 33 — Security.** Người dùng biết một `OrderId` đúng định dạng. Những kiểm tra nào phải diễn ra trước khi đọc hoặc sửa đơn?

**Bài 34 — Value và purity.** Vì sao `OrderSnapshot.approve()` trả bản mới dễ suy luận hơn mutation state chia sẻ? Nó có tự ghi DB không?

**Bài 35 — Case study.** Với hai dòng SKU-A giá 250, số lượng 2 và SKU-B giá 100, số lượng 1, tổng `Money` là bao nhiêu? Sau `append` và `approve`, những thứ gì giữ nguyên và những thứ gì đổi?

**Bài 36 — Chọn độ trừu tượng.** Một phép tính trong vòng lặp dùng `int i`, trong khi API tính tiền nhận `long amount` và `String currency`. Nên tạo VO ở vị trí nào? Giải thích lợi ích và chi phí.

### Gợi ý đáp án

1. `int`, `long`, `double` và `boolean` là primitive; `String`, `Integer` và `Money` là reference types. `String` là class, dù được dùng thường xuyên.
2. Unbox `null` ném `NullPointerException`. Primitive `int` luôn chứa một giá trị `int` hợp lệ, không chứa null.
3. `a == b` là false vì hai instances khác nhau; `a.equals(b)` là true vì cùng nội dung. `==` trên reference dùng khi thật sự cần **cùng instance**.
4. Có thể đảo ID, dùng tiền sai đơn vị/currency, truyền âm hoặc overflow. Thay bằng `charge(CustomerId,OrderId,Money)` và validation thích hợp.
5. Equality theo giá trị, bất biến, invariant được bảo vệ, phép biến đổi tạo giá trị mới. Ví dụ `Money(100,VND)` hoặc `DateRange(start,end)`.
6. Record giữ reference mutable được truyền vào. Dùng `Basket { items = List.copyOf(items); }`; phần tử `String` là bất biến, nên giá trị quan sát ổn định.
7. Có, caller vẫn sửa `StringBuilder` qua alias. Chuyển mỗi phần tử thành `String` bằng `toString()` trên nguồn ổn định, rồi chụp list.
8. Không bằng nhau vì currency khác. Giá trị tiền cần cả đơn vị, không chỉ số nguyên lưu trữ.
9. Tránh cộng không có quy tắc FX và overflow làm sai giá. `Math.addExact` ném `ArithmeticException`; nếu miền cần lớn hơn `long`, dùng `BigInteger`.
10. `equals` false do scale khác, `compareTo==0` vì đại lượng số bằng. Một VO làm hash key cần định nghĩa representation/equality ổn định.
11. Ví dụ `record DistanceMeters(long value){}` và `record DurationMillis(long value){}`; method nhận đúng hai kiểu giúp compiler tránh đảo.
12. ID object được so theo mã định danh, nên là VO. Entity có state và lifecycle riêng có thể thay đổi mà giữ ID.
13. Dùng hai record riêng với regex/constructor phù hợp. Compiler từ chối truyền `CustomerId` cho method nhận `OrderId`.
14. Constructor chuẩn hóa `strip` và uppercase theo hợp đồng bài tập. Nếu ID phân biệt chữ hoa/thường hoặc ký tự Unicode có nghĩa, phép normalize có thể làm mất identity đúng.
15. Chỉ tạo hai VO cùng value; không tạo entity. Uniqueness của entity được bảo vệ tại cấp phát/repository, không bởi số instance ID.
16. Email thay đổi có thể làm đứt quan hệ và lịch sử. Dùng `CustomerId` ổn định; email là thuộc tính/contact có quy tắc uniqueness riêng.
17. ID đơn chỉ unique trong tenant; dùng `OrderKey(TenantId,OrderId)` làm khóa nếu cần global uniqueness trên nhiều tenant.
18. UUID có thể cấp trước khi DB và xác suất đụng thấp; đánh đổi kích thước/đọc khó và không bảo đảm quyền. Unique constraint chặn trùng ở storage, authorization kiểm principal.
19. Không nên dùng sentinel mơ hồ. Dùng `NewOrderDraft` và `SavedOrder(OrderId,...)` hoặc mô hình trạng thái được gắn nhãn.
20. `record.equals` false vì status/revision khác, còn `id().equals(...)` true nếu cùng ID trong cùng scope.
21. Hai entity khác nhau; tên hiển thị không mặc nhiên là identity.
22. `OrderId` nhận diện Order, `Revision` là thứ tự version trong ngữ cảnh; `OrderVersion` kết hợp cả hai để nhận diện snapshot version cụ thể.
23. Không. Repository cần điều kiện compare-and-set/optimistic locking như `where id=? and revision=4` trong transaction.
24. Hash và equality của record có thể đổi khi list đổi, khiến lookup thất bại. Chuyển list thành snapshot bất biến với phần tử immutable trước khi dùng làm key.
25. Key nhận diện request/ý định retry; OrderId nhận diện entity được tạo. Cần scope, TTL, mapping từ key tới kết quả, xử lý payload trùng key và transaction chống race.
26. Constructor chỉ kiểm format/invariant. Lookup phải ở repository/imperative shell, thêm auth/scope đúng context.
27. `Optional` phù hợp nếu chỉ cần vắng mặt; `Result` nếu cần phân biệt `MISSING_ID`, `INVALID_FORMAT` và lỗi cụ thể.
28. `Optional` diễn đạt có/không nhưng không giải thích mọi lý do. Hai kiểu `NewOrderDraft`/`SavedOrder` có thể chặn dùng ID trước khi được cấp.
29. Enum giới hạn tập trạng thái và tránh lỗi chính tả; status là thuộc tính có thể đổi, không phải identity.
30. JSON/DTO nhận `String`, adapter parse/validate thành `OrderId`, core nhận typed ID, repository lookup với scope và policy.
31. Xem dữ liệu lịch sử, liên kết và external clients, alias mapping, collision, thời kỳ đọc nhiều định dạng, migration transaction/backfill.
32. Generic argument bị erase ở runtime; generated equals của record có thể chỉ so component `value` của cùng raw class, không so `OrderTag`/`CustomerTag`. Dùng ID record riêng hoặc runtime type tag khi cần.
33. Parse, kiểm existence, scope tenant, authentication/authorization, version/precondition, transaction cho update; chỉ biết ID không đủ quyền.
34. Bản cũ giữ nguyên để test/audit, bản mới là giá trị đã chuyển trạng thái. Việc ghi DB vẫn là một tác dụng phụ riêng của repository.
35. `250×2+100×1=600` minor units VND. `OrderId`/`CustomerId` giữ nguyên; list/status/revision thay đổi theo phiên bản, bản gốc không mutate.
36. Chỉ số vòng lặp `int i` thường không cần wrapper; `Money(amount,currency)` nên dùng ở API vì mang đơn vị, phép toán và invariant. Đo allocation/GC nếu đường xử lý số học thật sự nóng.

## 61. Checklist thiết kế primitive, value object và domain ID

1. **Ý nghĩa:** Biến dữ liệu này là số đếm, số tiền, thời lượng, trạng thái hay định danh?
2. **Primitive:** Có thực sự chỉ cần một phép toán/giá trị cơ bản?
3. **Wrapper:** Có null/unboxing/boxing nào làm thay đổi hợp đồng?
4. **Nguy cơ đảo:** Có nhiều tham số cùng `long`/`String` mang nghĩa khác nhau?
5. **Value object:** Giá trị có invariant và equality theo nội dung rõ chưa?
6. **Bất biến:** Có mutable alias từ constructor hoặc accessor không?
7. **Bất biến sâu:** Có array/list/map hoặc DTO mutable nằm trong graph không?
8. **Đơn vị:** Tiền, thời gian, khoảng cách có đơn vị/scale rõ chưa?
9. **Overflow:** Có kiểm tràn hoặc dùng kiểu số đủ miền?
10. **Equality:** `equals` và `hashCode` có nhất quán, ổn định và đúng semantics?
11. **BigDecimal:** Equality theo scale hay canonical numeric value?
12. **Domain ID:** Nó nhận diện loại entity nào, trong phạm vi nào?
13. **ID là VO:** Có ngăn trộn `CustomerId`, `OrderId` và `ProductId` không?
14. **Canonicalization:** Có quy tắc trim/case/Unicode được xác định thật sự?
15. **Uniqueness:** ID được cấp và bảo vệ trùng ở đâu?
16. **Lifecycle:** ID có trước hay sau khi lưu? Có dùng sentinel không?
17. **Business key:** Mã hiển thị, natural key và identity có bị trộn không?
18. **Scope:** Tenant/region/namespace có thuộc key khi cần không?
19. **Entity snapshot:** Có phân biệt record state equality và entity identity?
20. **Revision:** Version có được mô hình riêng và có optimistic locking không?
21. **Idempotency:** Request key có bị nhầm với entity ID không?
22. **Relationships:** Dùng typed IDs cho liên kết entity có phù hợp không?
23. **Existence:** Parse thành công có bị nhầm là entity tồn tại không?
24. **Security:** ID đúng format có được xem là credential sai lầm không?
25. **Error:** Optional, Result, exception có được chọn theo nhu cầu thông tin lỗi?
26. **Serialization:** DTO/JSON và domain values có adapter hai chiều rõ không?
27. **Migration:** Đổi format ID có tương thích dữ liệu và client cũ không?
28. **Generics:** `Id<T>` có phụ thuộc type erasure trong equality/runtime không?
29. **Type-level state:** Có thể tách `NewOrderDraft`/`SavedOrder` thay null ID không?
30. **Functional core:** Những phép biến đổi nào thuần, bước nào cần I/O?
31. **Testing:** Có thử giá trị biên, sai format, currency mismatch, alias và version?
32. **Performance:** Cần primitive array nội bộ hay VO ở ranh giới API?
33. **Readability:** Kiểu miền mới có giảm hiểu nhầm và lặp validation không?
34. **Business contract:** Các giả định về currency, ID và identity đã được viết rõ và thống nhất chưa?

## 62. Tổng kết

**Kiểu nguyên thủy** trả lời «giá trị được biểu diễn bằng cấu trúc dữ liệu cơ bản nào?». `int`, `long`, `double` hoặc `boolean` hữu ích cho toán học và thuật toán, nhưng **không mang sẵn ý nghĩa nghiệp vụ**. Khi nhiều ID, đơn vị đo hoặc số tiền đều bị biểu diễn bằng cùng `String`/`long`, code có nguy cơ *primitive obsession*: hợp lệ về cú pháp nhưng sai về ngữ nghĩa.

**Đối tượng giá trị (value object)** diễn đạt **một giá trị có ý nghĩa**, với invariant và equality được thiết kế rõ. `Money(minorUnits,currency)`, `ProductCode` hoặc `DateRange` có thể được tạo thành các value objects bất biến, có constructor validation và phép toán trả giá trị mới. Java `record` là công cụ tiện lợi, nhưng **không tự biến các collection/mảng con thành bất biến sâu**. Equality theo giá trị cần xét đơn vị, scale, tính ổn định của `hashCode` và khả năng aliasing.

**Định danh nghiệp vụ** trả lời «đây là thực thể nào xuyên suốt vòng đời?». `OrderId` có thể là **một value object của ID**, trong khi **Order entity** mà nó nhận diện có nhiều snapshot khác nhau về trạng thái và revision. `OrderSnapshot.equals` thường so toàn bộ state; phép so **same entity** dựa vào typed ID với đúng scope. Constructor ID không bảo đảm uniqueness, existence hoặc quyền truy cập; các trách nhiệm ấy thuộc về cấp phát ID, repository, transaction và chính sách hệ thống.

Trong tư duy lập trình hàm, việc dùng **value objects và typed domain IDs** tạo ra các hàm có chữ ký rõ nghĩa, dễ hợp thành và kiểm thử. Các phép biến đổi trên snapshot bất biến giúp tách **functional core** khỏi **imperative shell** chứa I/O, quyền truy cập và quản lý phiên bản. Mục tiêu không phải bọc mọi primitive thành record, mà là **đặt đúng kiểu ở những nơi ý nghĩa dữ liệu cần được bảo vệ**, để compiler, constructor, test và người đọc cùng giúp giữ tính đúng của chương trình.
