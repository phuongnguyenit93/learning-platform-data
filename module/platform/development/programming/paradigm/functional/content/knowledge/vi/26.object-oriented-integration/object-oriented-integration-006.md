# Thiết kế đối tượng giá trị thay cho thực thể có trạng thái không cần thiết

Trong một hệ thống hướng đối tượng, thật dễ tạo class có nhiều trường, setter và vòng đời riêng chỉ vì một nhóm dữ liệu cần được đặt tên. Chẳng hạn, một **Price** có phương thức **setAmount**, một **Address** có hàng loạt setter, hoặc một **DateRange** có hai thuộc tính có thể sửa độc lập. Cách thiết kế này có vẻ quen thuộc, nhưng thường làm phát sinh câu hỏi khó: ai có quyền sửa object, hai nơi tham chiếu cùng object có ảnh hưởng lẫn nhau không, và một giá trị đã được kiểm tra hợp lệ có còn hợp lệ sau lần sửa tiếp theo không?

Trong nhiều trường hợp, những object ấy **không phải thực thể (entity) có danh tính và vòng đời độc lập**, mà là **đối tượng giá trị (value object)**: chúng được nhận diện bởi **nội dung**, không bởi ID hay địa chỉ bộ nhớ. Thay vì thay đổi trạng thái tại chỗ, ta tạo giá trị mới khi cần cập nhật. Kết quả là mã dễ suy luận hơn, ít phụ thuộc ẩn hơn, và phù hợp với tư duy **dữ liệu bất biến, pure function và hợp thành** trong lập trình hàm.

Bài thuộc chương **Tích hợp hướng đối tượng** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu không phải tuyên bố mọi class đều phải bất biến, mà là học cách **phân biệt những tình huống thật sự cần identity và lifecycle** với những nơi chỉ cần một giá trị có quy tắc hợp lệ. Java được dùng làm ngôn ngữ minh họa, với cách triển khai Java 8 và tùy chọn **record** từ Java 16+.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **entity**, **value object**, **DTO** và **bản chụp trạng thái (snapshot)** theo ngữ nghĩa, không chỉ theo cú pháp.
2. Nhận diện dấu hiệu một class mutable đang có **trạng thái không cần thiết**.
3. Thiết kế value object với **invariant**, **kiểu bất biến**, **equality theo giá trị** và cập nhật bằng **giá trị mới**.
4. Tránh các lỗ hổng của bất biến bề mặt: **final nhưng giữ tham chiếu mutable**, **getter trả collection nội bộ** và **record chứa thành phần mutable**.
5. Viết các phép toán theo phong cách hàm: **đầu vào rõ ràng, đầu ra mới, không sửa đối tượng gốc**.
6. Biết khi nào phải **giữ entity thật** như tài khoản, đơn hàng hoặc phiên giao dịch vì identity và vòng đời có ý nghĩa.
7. Tích hợp value object vào hệ thống OO có repository, ORM, JSON và I/O mà không làm mờ ranh giới tác dụng phụ.
8. Kiểm thử invariant, equality, không chia sẻ mutable state và đánh đổi hiệu năng.

## 1. Entity và value object là hai khái niệm khác nhau

### 1.1. Entity: quan trọng **đó là đối tượng nào**

Một **entity** có danh tính liên tục trong vòng đời nghiệp vụ. Hai bản ghi người dùng có cùng tên, cùng ngày sinh không mặc nhiên là cùng một người. Hai đơn hàng có số tiền và sản phẩm giống nhau vẫn có thể là **hai đơn hàng khác nhau** nếu chúng có ID hoặc quá trình giao dịch riêng.

~~~text
Order(id=ORD-101, status=NEW, total=200)
   |
   | xác nhận thanh toán
   v
Order(id=ORD-101, status=PAID, total=200)

Danh tính đơn hàng vẫn là ORD-101.
Trạng thái nghiệp vụ thay đổi theo vòng đời.
~~~

Entity có thể được triển khai mutable hoặc immutable. **Cần identity** không đồng nghĩa **bắt buộc có setter công khai**; một entity bất biến vẫn có thể trả phiên bản mới mang cùng ID sau một chuyển trạng thái hợp lệ.

### 1.2. Value object: quan trọng **giá trị là gì**

Một **Money** có giá trị 125.000 VND không cần ID riêng chỉ để phân biệt nó với một Money khác cùng 125.000 VND. Một **DateRange** từ ngày A tới ngày B không cần vòng đời độc lập nếu chỉ dùng để mô tả khoảng ngày. Hai value object bằng nhau khi các thành phần **có ý nghĩa trong miền nghiệp vụ** bằng nhau.

~~~text
Money(125000, "VND")     Money(125000, "VND")
        |                         |
        +-------- bằng giá trị ---+

Money(125000, "VND")  ≠  Money(125000, "USD")
                           Đơn vị tiền cũng là một phần ý nghĩa.
~~~

Tư duy chủ đạo: **“Đổi giá trị” nghĩa là tạo một giá trị khác**, không thay đổi một vật thể có danh tính liên tục.

### 1.3. Cùng là class Java nhưng hợp đồng khác nhau

| Tiêu chí | Entity | Value object |
| --- | --- | --- |
| Danh tính | Có ý nghĩa độc lập với thuộc tính hiện tại | Thường được nhận diện bởi nội dung |
| Vòng đời | Có lịch sử, trạng thái/chuyển trạng thái | Thường không cần vòng đời riêng |
| So sánh | Thường theo domain ID và chính sách identity | Theo các thuộc tính tạo nên giá trị |
| Thay đổi | Theo nghiệp vụ; có thể tạo phiên bản mới | Ưu tiên tạo giá trị mới |
| Ví dụ | Account, Order, Customer | Money, EmailAddress, DateRange, Quantity |
| Persistence | Có thể cần ID, version, optimistic lock | Thường lưu cùng entity sở hữu |
| Nguy cơ | Đánh mất danh tính hoặc lịch sử khi tái tạo | Sửa nội dung khiến nơi khác bị ảnh hưởng |

**Cảnh báo:** bảng này là tiêu chí thiết kế, không phải quy tắc “class có ID luôn là entity”. Ví dụ **mã bưu chính** gồm nhiều ký tự có thể là một giá trị; việc nó được lưu trong một cột có khóa chính kỹ thuật không tự khiến nó có identity nghiệp vụ.

### 1.4. DTO và snapshot không đồng nghĩa value object

**DTO (Data Transfer Object)** chủ yếu là cấu trúc vận chuyển dữ liệu giữa các tầng hay qua mạng. Nó có thể mutable để hỗ trợ framework, có trường bỏ trống hoặc mang trạng thái chưa được xác thực. **Value object** cần bảo đảm **quy tắc miền nghiệp vụ** và equality theo giá trị.

**Snapshot** là bản chụp trạng thái tại một thời điểm. Snapshot có thể chứa các value object hoặc có cấu trúc bất biến; nhưng một snapshot của **Order(id=...)** không làm Order thôi là entity. Nó chỉ là biểu diễn trạng thái entity ở một thời điểm.

## 2. Vì sao trạng thái mutable không cần thiết gây khó khăn?

Xét một class giá tiền được viết như một “thực thể nhỏ”:

~~~java
class MutablePrice {
    private long amountCents;
    private String currency;

    MutablePrice(long amountCents, String currency) {
        this.amountCents = amountCents;
        this.currency = currency;
    }

    long getAmountCents() {
        return amountCents;
    }

    void setAmountCents(long amountCents) {
        this.amountCents = amountCents;
    }

    void setCurrency(String currency) {
        this.currency = currency;
    }
}
~~~

Object này không có ID hay lịch sử riêng. Nhưng hai phần khác nhau của chương trình có thể giữ **cùng tham chiếu**:

~~~java
MutablePrice price = new MutablePrice(10_000L, "VND");
MutablePrice selectedPrice = price;

price.setAmountCents(500L);

System.out.println(selectedPrice.getAmountCents()); // 500
~~~

Biến **selectedPrice** không được gán lại, nhưng giá trị nhìn thấy vẫn thay đổi vì đối tượng được chia sẻ. Đây là **aliasing**: nhiều tham chiếu cùng trỏ đến một object mutable.

### 2.1. Quy tắc hợp lệ dễ bị phá vỡ

Nếu mọi giá đều phải không âm, phải có currency và cần thuộc cùng đơn vị, setter công khai làm ta phải xác thực lại ở từng thao tác:

~~~java
// Những trạng thái đáng ngờ:
price.setAmountCents(-100L);
price.setCurrency(null);
~~~

Một object đã hợp lệ ở thời điểm tạo có thể bị đưa vào trạng thái sai sau đó. Chương trình phải liên tục đặt câu hỏi: **“ai đã sửa từ lần kiểm tra trước?”**

### 2.2. Trạng thái ngoài làm hàm mất tính thuần túy

~~~java
static long calculateDiscount(MutablePrice price) {
    return price.getAmountCents() / 10;
}
~~~

Nhìn chữ ký, người đọc có thể tưởng **đầu vào như nhau → đầu ra như nhau**. Nhưng nếu cùng một object price được sửa ở nơi khác, hai lần gọi liên tiếp với **cùng tham chiếu** có thể trả kết quả khác nhau. Điều này làm suy luận bằng thay thế biểu thức (*referential transparency*) trở nên khó khăn.

### 2.3. Tác động đến cache, Map và luồng song song

Nếu một object mutable được dùng làm **key của HashMap** rồi các trường tham gia equals/hashCode bị sửa, việc tìm lại key có thể thất bại. Nếu nhiều thread đọc/ghi các trường mutable không được đồng bộ, có thể có race condition hoặc quan sát trạng thái thiếu nhất quán.

Không phải mọi object mutable đều sai. **Giỏ hàng đang chỉnh sửa**, **entity được ORM quản lý**, **bộ đệm thuật toán** hoặc **đối tượng UI đang nhập liệu** có thể cần mutation. Câu hỏi đúng là: **mutation này có phục vụ identity/vòng đời/hiệu năng thật sự không, hay chỉ là thói quen tạo setter?**

## 3. Chọn value object khi nào?

Một class là ứng viên tốt để trở thành value object khi:

1. Hai instance cùng nội dung có thể **thay thế cho nhau về mặt nghiệp vụ**.
2. Không có yêu cầu theo dõi **lịch sử độc lập** của từng instance.
3. Các phép cập nhật có thể diễn đạt thành **tạo giá trị mới**.
4. Có **invariant** gắn với chính nhóm trường, chẳng hạn khoảng ngày luôn có **start ≤ end**.
5. Không cần cho nhiều tác nhân cùng điều khiển một object mutable bằng tham chiếu.
6. Cần dùng giá trị như **tham số hàm, kết quả, khóa Map hoặc thành phần của một mô hình lớn hơn**.

### 3.1. Các ví dụ thường gặp

| Đề bài | Ứng viên | Lý do |
| --- | --- | --- |
| Số tiền và đơn vị | Money | Không được cộng hai đơn vị khác nhau mà không quy đổi |
| Địa chỉ email đã chuẩn hóa | EmailAddress | Có invariant và quy tắc so sánh cần định nghĩa |
| Khoảng ngày | DateRange | start/end có quan hệ hợp lệ |
| Kích thước hình học | Dimensions | width/height có đơn vị và giới hạn |
| Tọa độ | Coordinate | Hai thành phần tạo một giá trị |
| Số lượng hàng | Quantity | Giá trị nguyên cùng invariant/đơn vị |
| Điều kiện tìm kiếm | SearchCriteria | Có thể coi là bản mô tả bất biến của một truy vấn |
| Thông số phân trang | PageRequest | page/size tạo một giá trị cấu hình |

### 3.2. Khi **không** nên xóa identity

**BankAccount** có số dư, chủ sở hữu và lịch sử giao dịch cần được kiểm soát theo một danh tính. Hai tài khoản cùng số dư không phải một tài khoản. **Order** và **User** cũng thường có identity lâu dài.

Một thiết kế tốt có thể kết hợp:

~~~text
Order (Entity, có ID và lifecycle)
  |
  +-- Money (Value Object)
  +-- ShippingAddress (Value Object)
  +-- OrderLine (có thể là value hoặc entity tùy nghiệp vụ)
         |
         +-- Quantity (Value Object)
         +-- Money (Value Object)
~~~

**OrderLine** minh họa sự phụ thuộc ngữ cảnh: nếu mỗi dòng hàng được nhận diện bằng line ID, được hoàn trả/đổi riêng theo thời gian, nó có thể mang identity. Nếu chỉ là một giá trị cấu thành đơn hàng, được thay thế nguyên khối, nó có thể là value object. **Không suy từ tên class hay việc nằm trong collection ra quyết định.**

## 4. Bốn nguyên tắc thiết kế một value object

### 4.1. Đặt invariant trong lúc tạo

Giá trị sai nên bị từ chối tại ranh giới tạo object, thay vì để một object “nửa hợp lệ” tồn tại rồi hy vọng caller sửa về đúng sau đó.

~~~java
final class Quantity {
    private final int units;

    private Quantity(int units) {
        if (units < 0) {
            throw new IllegalArgumentException(
                "Số lượng không được âm"
            );
        }
        this.units = units;
    }

    static Quantity of(int units) {
        return new Quantity(units);
    }

    int getUnits() {
        return units;
    }
}
~~~

Ở đây **Quantity.of(-1)** bị từ chối ngay. Hãy chọn invariant theo nghiệp vụ: một **số lượng tồn kho** có thể cho phép 0, còn một **số lượng trên dòng đặt hàng** có thể bắt buộc lớn hơn 0. Hai khái niệm gần nhau về kiểu nguyên không nhất thiết dùng cùng invariant.

### 4.2. Không để caller sửa trạng thái bên trong

Đối với value object Java cổ điển, ưu tiên:

- **final class** nếu không chủ ý hỗ trợ kế thừa.
- **private final fields** để ngăn gán lại tham chiếu.
- **Không có setter** hoặc phương thức trả tham chiếu mutable nội bộ.
- **Chỉ chứa thành phần bất biến**, hoặc sao chép/phòng thủ với thành phần mutable.

### 4.3. Định nghĩa equality theo ngữ nghĩa miền

Hai Quantity có cùng units được coi là cùng giá trị:

~~~java
import java.util.Objects;

@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (!(other instanceof Quantity)) return false;
    Quantity that = (Quantity) other;
    return units == that.units;
}

@Override
public int hashCode() {
    return Integer.hashCode(units);
}
~~~

Đây là đoạn phương thức **được đặt trong class Quantity**, không phải mã độc lập bên ngoài. Khi override equals, phải override hashCode phù hợp: **a.equals(b) ⇒ a.hashCode() == b.hashCode()**. Phép so sánh nên thỏa tính phản xạ, đối xứng, bắc cầu và nhất quán khi object không bị thay đổi.

### 4.4. Mọi phép “sửa” tạo giá trị mới

~~~java
Quantity existing = Quantity.of(4);
Quantity updated = Quantity.of(existing.getUnits() + 2);

System.out.println(existing.getUnits()); // 4
System.out.println(updated.getUnits());  // 6
~~~

Giá trị cũ vẫn giữ nguyên; caller có thể lựa chọn giữ **existing** hoặc dùng **updated**. Nếu value object cung cấp phương thức withX/plus, các phương thức ấy nên **trả object mới** thay vì mutate this.

**Lưu ý hiệu năng:** Không bắt buộc tạo mới trong mọi trường hợp; một đối tượng bất biến có thể trả **this** khi giá trị không thay đổi và không có vấn đề identity. Tính chất cần bảo đảm là **giá trị hiện có không bị sửa**, không phải mỗi lần gọi luôn tạo địa chỉ bộ nhớ mới.

## 5. Ví dụ Java 8: Money là giá trị, không phải thực thể

Tiền là ví dụ điển hình về value object vì **số lượng và đơn vị tiền tệ** phải đi cùng nhau. Chỉ dùng một số double hoặc một biến amount không gắn đơn vị dễ tạo ra các phép cộng sai nghĩa.

Ví dụ dưới dùng **long biểu diễn số đơn vị nhỏ nhất** (minor units): đồng, xu hoặc đơn vị phân chia do hệ thống lựa chọn. Đây là quy ước **được lưu trữ rõ trong hợp đồng dữ liệu**, không phải mọi currency đều có hai chữ số thập phân. Để tập trung vào value object, ví dụ chỉ kiểm tra mã đơn vị theo mẫu ba chữ cái, không đóng vai trò thư viện xác nhận toàn bộ ISO 4217 hoặc xử lý tỷ giá.

### 5.1. Class hoàn chỉnh có bất biến và equality theo giá trị

~~~java
import java.util.Locale;
import java.util.Objects;

public final class Money {
    private final long minorUnits;
    private final String currency;

    private Money(long minorUnits, String currency) {
        this.minorUnits = minorUnits;
        this.currency = normalizeCurrency(currency);
    }

    public static Money ofMinor(long minorUnits, String currency) {
        return new Money(minorUnits, currency);
    }

    private static String normalizeCurrency(String raw) {
        Objects.requireNonNull(raw, "currency");
        String normalized = raw.trim().toUpperCase(Locale.ROOT);
        if (!normalized.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException(
                "Mã tiền tệ phải có ba chữ cái"
            );
        }
        return normalized;
    }

    public long getMinorUnits() {
        return minorUnits;
    }

    public String getCurrency() {
        return currency;
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                "Không thể cộng/trừ các đơn vị tiền khác nhau"
            );
        }
    }

    public Money plus(Money other) {
        requireSameCurrency(other);
        return new Money(
            Math.addExact(minorUnits, other.minorUnits),
            currency
        );
    }

    public Money minus(Money other) {
        requireSameCurrency(other);
        return new Money(
            Math.subtractExact(minorUnits, other.minorUnits),
            currency
        );
    }

    public Money times(int multiplier) {
        return new Money(
            Math.multiplyExact(minorUnits, multiplier),
            currency
        );
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Money)) return false;
        Money that = (Money) other;
        return minorUnits == that.minorUnits
            && currency.equals(that.currency);
    }

    @Override
    public int hashCode() {
        return Objects.hash(minorUnits, currency);
    }

    @Override
    public String toString() {
        return currency + " " + minorUnits + " minor units";
    }
}
~~~

Lưu trong file **Money.java** để biên dịch ví dụ độc lập. Các phương thức **plus**, **minus**, **times** tạo giá trị mới, không thay đổi đối số hoặc this. **Math.addExact**, **subtractExact**, **multiplyExact** ném ArithmeticException khi phép toán tràn miền long, thay vì âm thầm wraparound.

### 5.2. Thử dùng Money

~~~java
Money price = Money.ofMinor(12_500L, "vnd");
Money shipping = Money.ofMinor(2_000L, "VND");
Money total = price.plus(shipping);

System.out.println(total.getMinorUnits()); // 14500
System.out.println(price.getMinorUnits()); // 12500 (không đổi)

Money sameValue = Money.ofMinor(12_500L, "VND");
System.out.println(price.equals(sameValue)); // true
System.out.println(price == sameValue);      // false

// Không hợp lệ về nghiệp vụ:
// price.plus(Money.ofMinor(100L, "USD"));
~~~

**==** so sánh tham chiếu. **equals** so sánh nội dung và cho phép hai object khác tham chiếu đại diện cùng một giá trị. Không được đưa ra quyết định nghiệp vụ bằng **==** chỉ vì một số instance được cache hoặc JVM tối ưu bộ nhớ.

### 5.3. Đặt invariant số lượng phù hợp nơi sử dụng

Money cho phép giá trị âm để mô tả **hoàn tiền, điều chỉnh hoặc công nợ**, vì những trường hợp ấy có thể hợp lệ. Nhưng một **Price** niêm yết có thể phải không âm. Không nên ép invariant của mọi khái niệm tiền vào một class nếu ngữ nghĩa khác nhau.

~~~java
public final class Price {
    private final Money amount;

    public Price(Money amount) {
        this.amount = java.util.Objects.requireNonNull(
            amount, "amount"
        );
        if (amount.getMinorUnits() < 0L) {
            throw new IllegalArgumentException(
                "Đơn giá không được âm"
            );
        }
    }

    public Money getAmount() {
        return amount;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Price)) return false;
        Price that = (Price) other;
        return amount.equals(that.amount);
    }

    @Override
    public int hashCode() {
        return amount.hashCode();
    }
}
~~~

Ở đây Money bất biến nên getter có thể trả thẳng tham chiếu **Money** mà không bị bên ngoài sửa nội dung. Nếu class chứa object mutable thì cách làm này **không an toàn**.

### 5.4. Equality của BigDecimal cần chính sách nhất quán

Khi dùng **BigDecimal**, lưu ý:

~~~java
import java.math.BigDecimal;

BigDecimal first = new BigDecimal("1.0");
BigDecimal second = new BigDecimal("1.00");

System.out.println(first.equals(second));    // false
System.out.println(first.compareTo(second)); // 0
~~~

**BigDecimal.equals** xét cả giá trị và scale; compareTo so sánh giá trị số. Nếu value object dùng BigDecimal để biểu diễn tiền, hãy chọn **một dạng chuẩn hóa có ý nghĩa nghiệp vụ** (ví dụ scale cố định theo currency, xử lý làm tròn rõ) trước khi định nghĩa equals/hashCode. Không nên chỉ override equals dựa trên compareTo rồi giữ hashCode mặc định của BigDecimal, vì sẽ phá hợp đồng equals/hashCode.

Ví dụ một chính sách **chỉ cho USD với hai chữ số lẻ**:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal usd = new BigDecimal("1.0")
    .setScale(2, RoundingMode.UNNECESSARY);

System.out.println(usd); // 1.00
~~~

Đây là **quy tắc của ví dụ USD**, không thể mặc định áp dụng scale 2 cho mọi currency. Những hệ thống tiền tệ nghiêm túc cần xác định chính sách scale, precision, tỷ giá, rounding và conversion tại ranh giới rõ ràng.

## 6. Bất biến phải đi qua toàn bộ đồ thị dữ liệu

Khai báo **final** chỉ ngăn gán lại một biến hoặc một field tham chiếu. Nó **không đóng băng object được tham chiếu**.

### 6.1. Lỗi phổ biến với List

~~~java
import java.util.List;

final class BadCart {
    private final List<String> skuCodes;

    BadCart(List<String> skuCodes) {
        this.skuCodes = skuCodes; // Giữ tham chiếu của caller.
    }

    List<String> getSkuCodes() {
        return skuCodes; // Để lộ danh sách nội bộ.
    }
}
~~~

Nếu caller còn giữ tham chiếu tới danh sách truyền vào, họ có thể thêm/xóa phần tử sau khi BadCart được tạo. Getter cũng cho phép sửa trực tiếp. **Field final chưa tạo bất biến cho nội dung danh sách.**

### 6.2. Sao chép phòng thủ và unmodifiable view

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public final class CartItems {
    private final List<String> skuCodes;

    public CartItems(List<String> source) {
        Objects.requireNonNull(source, "source");
        List<String> copy = new ArrayList<>(source.size());
        for (String code : source) {
            Objects.requireNonNull(code, "sku code");
            if (code.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "Mã SKU không được rỗng"
                );
            }
            copy.add(code);
        }
        this.skuCodes = Collections.unmodifiableList(copy);
    }

    public List<String> getSkuCodes() {
        return skuCodes;
    }

    public CartItems withAddedSku(String code) {
        List<String> updated = new ArrayList<>(skuCodes);
        updated.add(code);
        return new CartItems(updated);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof CartItems)) return false;
        CartItems that = (CartItems) other;
        return skuCodes.equals(that.skuCodes);
    }

    @Override
    public int hashCode() {
        return skuCodes.hashCode();
    }
}
~~~

Lưu trong file **CartItems.java** khi chạy độc lập. Constructor tạo **bản sao mới**, bọc bằng **unmodifiableList**, và từ chối null hoặc chuỗi rỗng. Vì **String bất biến**, danh sách này không bị sửa về mặt nội dung qua một alias của các phần tử.

### 6.3. Cập nhật trả object mới

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> external = new ArrayList<>(
    Arrays.asList("SKU-A")
);

CartItems initial = new CartItems(external);
external.add("SKU-B"); // Không sửa initial.

CartItems next = initial.withAddedSku("SKU-C");

System.out.println(initial.getSkuCodes()); // [SKU-A]
System.out.println(next.getSkuCodes());    // [SKU-A, SKU-C]

// Ném UnsupportedOperationException:
// initial.getSkuCodes().add("SKU-D");
~~~

Trong ví dụ này, **equals/hashCode** dùng ngữ nghĩa **danh sách có thứ tự** của skuCodes. Nếu bài toán coi các mã SKU như một **đa tập hàng hóa** mà thứ tự không quan trọng, cần mô hình hóa và so sánh theo **mã hàng + số lượng** tương ứng; không nên dùng List.equals khi nó không khớp domain.

### 6.4. Bản sao nông không đủ với thành phần mutable

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Date;
import java.util.List;

List<Date> dates = new ArrayList<>();
Date date = new Date();
dates.add(date);

List<Date> copied = Collections.unmodifiableList(
    new ArrayList<>(dates)
);

date.setTime(0L); // Giá trị bên trong copied cũng thay đổi.
~~~

**new ArrayList<>(dates)** sao chép cấu trúc danh sách, không clone các Date. Để đạt bất biến sâu, có thể chuyển sang **java.time.LocalDate/Instant** là những kiểu bất biến, hoặc tạo bản sao phòng thủ cho từng Date khi vào/ra theo hợp đồng.

### 6.5. Getter trả array cần sao chép

~~~java
import java.util.Arrays;

final class BinaryDigest {
    private final byte[] bytes;

    BinaryDigest(byte[] bytes) {
        this.bytes = Arrays.copyOf(bytes, bytes.length);
    }

    byte[] getBytes() {
        return Arrays.copyOf(bytes, bytes.length);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof BinaryDigest)) return false;
        BinaryDigest that = (BinaryDigest) other;
        return Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

Khi dùng array, **Arrays.equals/hashCode** so sánh nội dung; equals mặc định của array chỉ so sánh tham chiếu. Constructor và getter đều phải sao chép nếu không muốn người gọi sửa dữ liệu nội bộ.

Nếu BinaryDigest biểu diễn **mật mã hoặc secret**, còn phải xét so sánh thời gian hằng, xóa dữ liệu nhạy cảm và các yêu cầu an toàn khác; ví dụ trên chỉ dạy **defensive copying** và equality cho dữ liệu nhị phân không nhạy cảm.

## 7. Java record giúp giảm mã, nhưng không tự bảo đảm bất biến sâu

**Record** là cú pháp Java đã trở thành tính năng chính thức từ **Java 16**. Record giúp khai báo cấu trúc dữ liệu có component, constructor, accessor và cơ chế equals/hashCode/toString được sinh tự động, phù hợp nhiều value object đơn giản.

### 7.1. Record với các component bất biến

~~~java
import java.time.LocalDate;
import java.util.Objects;

public record DateRange(LocalDate start, LocalDate end) {
    public DateRange {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");
        if (end.isBefore(start)) {
            throw new IllegalArgumentException(
                "Ngày kết thúc phải >= ngày bắt đầu"
            );
        }
    }

    public boolean includes(LocalDate day) {
        Objects.requireNonNull(day, "day");
        return !day.isBefore(start) && !day.isAfter(end);
    }

    public DateRange withEnd(LocalDate newEnd) {
        return new DateRange(start, newEnd);
    }
}
~~~

**LocalDate** bất biến; record không cho gán lại component sau khi tạo. Compact canonical constructor kiểm tra invariant; phép **withEnd** trả DateRange mới và tái xác thực.

~~~java
DateRange stay = new DateRange(
    LocalDate.of(2026, 12, 1),
    LocalDate.of(2026, 12, 5)
);

DateRange extended = stay.withEnd(
    LocalDate.of(2026, 12, 7)
);

System.out.println(stay.end());     // 2026-12-05
System.out.println(extended.end()); // 2026-12-07
~~~

Record với component bất biến dễ dùng cho pure function: **DateRange → DateRange** hoặc **DateRange × LocalDate → boolean**.

### 7.2. Record với List mutable vẫn có lỗ hổng

~~~java
// Java 16+; không an toàn về bất biến sâu:
record BadRoster(java.util.List<String> names) {}
~~~

~~~java
java.util.List<String> source =
    new java.util.ArrayList<>();
source.add("A");

BadRoster roster = new BadRoster(source);
source.add("B");

System.out.println(roster.names()); // [A, B]
~~~

Record **không tự sao chép component**. Nếu component là List mutable, cả constructor và accessor mặc định đều có thể làm lộ alias.

### 7.3. Record với List.copyOf

~~~java
import java.util.List;
import java.util.Objects;

public record TeamRoster(List<String> names) {
    public TeamRoster {
        Objects.requireNonNull(names, "names");
        names = List.copyOf(names); // Java 10+
    }
}
~~~

**List.copyOf** tạo danh sách không sửa được và từ chối null phần tử. Nhưng nếu phần tử là object mutable, việc sao chép cấu trúc **không tạo bất biến sâu**. Cách này dùng Java 16+ vì record, đồng thời List.copyOf có từ Java 10.

### 7.4. Equality được sinh không phải lúc nào đúng domain

Record so sánh component bằng ngữ nghĩa equals của chúng, còn với **array**, record sử dụng so sánh tham chiếu cho component array. Hai record giữ **hai byte[] khác tham chiếu nhưng cùng byte** có thể không equals.

Nếu domain cần so sánh theo **nội dung mảng**, nên dùng wrapper có defensive copy và equals/hashCode theo Arrays.equals, hoặc chủ động triển khai equals/hashCode phù hợp. **Record không tự hiểu invariant hoặc equality đặc thù của mọi miền nghiệp vụ.**

### 7.5. Khi chọn class thay record

Chọn **final class** thay record khi cần một public API không phơi toàn bộ trạng thái dưới dạng component, muốn giữ biểu diễn nội bộ linh hoạt, hoặc khi bất biến/equality phức tạp. Chọn record khi các component đúng là một phần hợp đồng dữ liệu và phép so sánh do Java sinh phản ánh ý nghĩa domain.

Điểm quyết định là **mô hình miền và quyền kiểm soát bất biến**, không phải số dòng mã ngắn hơn.

## 8. Phép cập nhật theo phong cách hàm: giữ giá trị cũ, trả giá trị mới

Một value object hữu ích không chỉ “đọc được dữ liệu”. Nó thường cung cấp **các phép biến đổi có tên rõ** trả về value object khác.

### 8.1. Thay setter bằng phép chuyển đổi

Với class mutable:

~~~java
// Thiết kế có trạng thái:
// address.setCity("Da Nang");
// address.setPostalCode("550000");
~~~

Hai setter có thể tạo **trạng thái trung gian**: city đã thay nhưng postalCode chưa thay, thậm chí một phương thức khác có thể đọc object ở giữa. Với value object, ta tạo bản cập nhật nguyên khối:

~~~java
public final class ShippingAddress {
    private final String city;
    private final String postalCode;

    public ShippingAddress(String city, String postalCode) {
        if (city == null || city.trim().isEmpty()) {
            throw new IllegalArgumentException("City rỗng");
        }
        if (postalCode == null || postalCode.trim().isEmpty()) {
            throw new IllegalArgumentException("Postal code rỗng");
        }
        this.city = city.trim();
        this.postalCode = postalCode.trim();
    }

    public String getCity() {
        return city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public ShippingAddress relocate(
            String newCity, String newPostalCode) {
        return new ShippingAddress(newCity, newPostalCode);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ShippingAddress)) return false;
        ShippingAddress that = (ShippingAddress) other;
        return city.equals(that.city)
            && postalCode.equals(that.postalCode);
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(city, postalCode);
    }
}
~~~

Đây là ví dụ đơn giản để dạy bất biến. Trong ứng dụng thực tế, **địa chỉ bưu chính** có thể gồm nhiều trường, vùng quốc gia và quy tắc kiểm tra liên trường; không thể xem hai chuỗi city/postalCode hợp lệ độc lập là đủ chứng minh một địa chỉ có thật.

~~~java
ShippingAddress original =
    new ShippingAddress("Hanoi", "100000");

ShippingAddress moved =
    original.relocate("Da Nang", "550000");

System.out.println(original.getCity()); // Hanoi
System.out.println(moved.getCity());    // Da Nang
~~~

Hàm **relocate** không sửa original. Cả hai object đều được xây qua constructor đã kiểm tra invariant.

### 8.2. Trạng thái cũ hữu ích cho so sánh và kiểm thử

~~~java
ShippingAddress oldAddress =
    new ShippingAddress("Hanoi", "100000");

ShippingAddress proposed =
    oldAddress.relocate("Da Nang", "550000");

boolean changed = !oldAddress.equals(proposed);
System.out.println(changed); // true
~~~

Với dữ liệu bất biến, việc so sánh **trước/sau** trở nên trực tiếp: không cần clone object mutable ngay trước khi gọi setter để lưu trạng thái cũ. Tuy nhiên, đây **không tự sinh audit log**; nếu cần lưu lịch sử thay đổi pháp lý/nghiệp vụ, phải tổ chức event hoặc persistence riêng.

### 8.3. Hàm thuần nhận object bất biến

~~~java
import java.util.Objects;

static boolean isInCity(
        ShippingAddress address, String city) {
    Objects.requireNonNull(address, "address");
    Objects.requireNonNull(city, "city");
    return address.getCity().equalsIgnoreCase(city);
}
~~~

Nếu hai tham số không thay đổi, lời gọi không phụ thuộc bộ nhớ dùng chung hay thời điểm. Đây là một **hàm đọc thuần** trong phạm vi logic đã mô tả. **equalsIgnoreCase** không phải giải pháp chuẩn hóa địa danh theo địa chính; ví dụ chỉ cho thấy cách tách logic đọc khỏi trạng thái mutable.

### 8.4. Với collection: map thành giá trị mới

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<ShippingAddress> addresses = Arrays.asList(
    new ShippingAddress("Hanoi", "100000"),
    new ShippingAddress("Hue", "530000")
);

List<ShippingAddress> updated = addresses.stream()
    .map(address -> "Hue".equals(address.getCity())
        ? address.relocate("Da Nang", "550000")
        : address)
    .collect(Collectors.toList());
~~~

Nguồn addresses không bị sửa. **Trả lại chính address** ở nhánh không thay đổi là chấp nhận được vì nó là value object bất biến. Nhánh khác tạo giá trị mới. Đây là mô hình hợp với **map**, nhưng chỉ nên dùng khi việc thay thế theo predicate thực sự thể hiện yêu cầu nghiệp vụ.

## 9. Entity vẫn giữ identity, còn value object giúp trạng thái bên trong an toàn

Không nên hiểu bài này thành “thay mọi Order bằng value object”. Một **Order** vẫn có **ID**, trạng thái thanh toán, phiên bản và quy tắc chuyển trạng thái. Nhưng **số tiền**, **địa chỉ giao hàng** hoặc **thông số thuế** của Order có thể được mô hình hóa bằng value object.

### 9.1. Phân biệt identity với snapshot trạng thái

~~~text
Order ID: O-2026-001
  state 1: NEW, total=Money(10000,VND)
       |
       v
  state 2: PAID, total=Money(10000,VND)

Đây là hai trạng thái của cùng một entity theo domain ID.
Money không cần một entity ID riêng để thể hiện giá trị 10000 VND.
~~~

**Immutable entity** vẫn có thể mang cùng ID ở nhiều phiên bản. Việc cập nhật entity bằng bản sao đòi hỏi một tầng quản lý phiên bản, giao dịch hoặc optimistic locking để không ghi đè thay đổi đồng thời; bất biến của snapshot **không tự giải quyết nhất quán persistence**.

### 9.2. Ví dụ Order bất biến có identity và value object

Ví dụ giả định class **Money** được định nghĩa ở mục 5.

~~~java
import java.util.Objects;

public final class Order {
    public enum Status { NEW, PAID }

    private final String id;
    private final long version;
    private final Money total;
    private final Status status;

    public Order(
            String id, long version, Money total, Status status) {
        if (id == null || id.trim().isEmpty()) {
            throw new IllegalArgumentException("Order ID rỗng");
        }
        if (version < 0L) {
            throw new IllegalArgumentException("Version âm");
        }
        this.id = id;
        this.version = version;
        this.total = Objects.requireNonNull(total, "total");
        this.status = Objects.requireNonNull(status, "status");
    }

    public String getId() {
        return id;
    }

    public long getVersion() {
        return version;
    }

    public Money getTotal() {
        return total;
    }

    public Status getStatus() {
        return status;
    }

    public Order withShippingFee(Money fee) {
        if (status != Status.NEW) {
            throw new IllegalStateException(
                "Không đổi phí sau khi đã thanh toán"
            );
        }
        return new Order(
            id,
            Math.addExact(version, 1L),
            total.plus(fee),
            status
        );
    }

    public Order markPaid() {
        if (status != Status.NEW) {
            throw new IllegalStateException(
                "Đơn không ở trạng thái NEW"
            );
        }
        return new Order(
            id,
            Math.addExact(version, 1L),
            total,
            Status.PAID
        );
    }
}
~~~

Ở đây Order là **entity theo domain ID**, dù class immutable. Khi chuyển trạng thái, method tạo snapshot mới cùng id và tăng version. Trong ví dụ, fee có thể âm vì Money cho phép số âm; nếu nghiệp vụ **phí vận chuyển phải không âm**, cần thêm invariant tại **withShippingFee** hoặc dùng kiểu ShippingFee riêng.

~~~java
Order draft = new Order(
    "O-2026-001",
    0L,
    Money.ofMinor(10_000L, "VND"),
    Order.Status.NEW
);

Order updated = draft.withShippingFee(
    Money.ofMinor(2_000L, "VND")
);

Order paid = updated.markPaid();

System.out.println(draft.getVersion());  // 0
System.out.println(updated.getVersion()); // 1
System.out.println(paid.getVersion());    // 2
System.out.println(paid.getStatus());     // PAID
~~~

Đây là một **mô hình chuyển trạng thái tại bộ nhớ**. Một ứng dụng giao dịch thật cần kiểm soát trường hợp hai tiến trình cùng đọc version 0, tính hai bản cập nhật khác nhau rồi cùng ghi. Repository phải xử lý **version check/optimistic locking hoặc transaction** theo yêu cầu.

### 9.3. Equality của entity không nên tự động sao chép equality của value object

Nếu hai Order có id khác nhau nhưng cùng status và total, chúng **không tự trở thành cùng entity**. Nếu hệ thống cần equals/hashCode cho entity, phải lựa chọn chính sách domain về identity, thời điểm ID được cấp, proxy ORM và trạng thái trước khi lưu.

Đối với value object, equals theo thành phần là tự nhiên hơn. Đối với entity, **so sánh theo ID** hoặc cách quản lý identity cụ thể cần được thiết kế cẩn trọng. Không nên tự động sinh equals theo toàn bộ trường có thể đổi của entity rồi dùng nó làm HashMap key.

### 9.4. Tránh entity cho những thành phần không có vòng đời

Ví dụ hệ thống có một table **order_shipping_address** với khóa kỹ thuật do ORM tạo. Điều này không tự có nghĩa ShippingAddress cần một domain entity riêng. Nếu địa chỉ chỉ là **giá trị của đơn hàng**, được thay nguyên khối theo nghiệp vụ, có thể map nó thành value object dù lưu trữ bằng nhiều cột hoặc một bảng phụ.

Ngược lại, nếu **địa chỉ giao hàng có lịch sử thay đổi, trạng thái xác thực, xác nhận riêng và nhiều tác nhân cùng tham chiếu theo identity**, nó có thể phù hợp với entity riêng. Quyết định phải đi từ nghiệp vụ trước, persistence sau.

## 10. Ranh giới functional core và imperative shell

Value object giúp phần **logic nghiệp vụ thuần túy (functional core)** dễ kiểm thử. Tầng **imperative shell** chịu trách nhiệm đọc/ghi database, gọi API, kiểm soát transaction và phát sự kiện.

~~~mermaid
flowchart TD
    A["HTTP / CLI / Message"] --> B["Imperative shell: nhận đầu vào, I/O"]
    B --> C["Validate / chuyển DTO thành value object"]
    C --> D["Functional core: quy tắc, tính toán, chuyển trạng thái"]
    D --> E["Giá trị / quyết định / snapshot mới"]
    E --> F["Imperative shell: repository, giao dịch, gửi thông báo"]
    F --> G["Kết quả cho người gọi"]
~~~

### 10.1. Một hàm tính toán độc lập với I/O

~~~java
import java.util.List;
import java.util.Objects;

static Money calculateTotal(
        List<Money> prices, String currency) {
    Objects.requireNonNull(prices, "prices");
    Money zero = Money.ofMinor(0L, currency);
    return prices.stream().reduce(zero, Money::plus);
}
~~~

Hàm **calculateTotal** dựa trên các Money bất biến và **không tự sửa danh sách đầu vào**. Với currency đã định và phần tử cùng currency, nó tính tổng theo phép kết hợp có identity 0. Nếu danh sách chứa một Money khác currency, **plus** ném lỗi thay vì cộng sai đơn vị.

~~~java
import java.util.Arrays;

Money total = calculateTotal(Arrays.asList(
    Money.ofMinor(4_000L, "VND"),
    Money.ofMinor(6_000L, "VND")
), "VND");

System.out.println(total.getMinorUnits()); // 10000
~~~

**Giới hạn:** Nếu danh sách được thread khác mutate đồng thời, cách dùng stream có thể không an toàn dù các phần tử Money là bất biến. Bản thân list có thể cần snapshot hoặc quyền sở hữu rõ. Ngoài ra, phép tổng có thể overflow và Math.addExact ném lỗi; chính sách xử lý lỗi thuộc API gọi.

### 10.2. Service điều phối side effects

~~~java
// Phác thảo kiến trúc: repository và gateway là interface
// do ứng dụng cung cấp; không phải chương trình độc lập.

Order current = repository.load(orderId);
Order proposal = current.withShippingFee(shippingFee);

repository.saveIfVersionMatches(
    proposal,
    current.getVersion()
);

// Nếu cần phát sự kiện hoặc gọi gateway thanh toán,
// lớp điều phối phải kiểm soát transaction/idempotency.
~~~

**withShippingFee** là logic miền có thể được gọi trong test mà không cần database. **load/saveIfVersionMatches** là tác dụng phụ có giao thức riêng. Việc tạo proposal **không ghi dữ liệu**; persistence chỉ diễn ra khi shell quyết định ghi.

Không nên gửi email hoặc gọi gateway thanh toán ngay trong constructor Money hay setter của Address. Tác dụng phụ nên xuất hiện ở **ranh giới dễ quan sát, giám sát và retry** thay vì bị ẩn trong phép biến đổi giá trị.

### 10.3. Không biến sự thất bại thành object nửa hợp lệ

Có hai lựa chọn khi đầu vào bên ngoài sai:

1. **Factory ném exception rõ** nếu đây là lỗi lập trình hoặc lỗi tiền điều kiện trong API nội bộ.
2. **Factory trả Result/Either hoặc kiểu validation** nếu dữ liệu có thể sai là tình huống nghiệp vụ dự kiến và caller cần thông báo lỗi có cấu trúc.

~~~java
// Kiểu Option/Result chỉ là minh họa API miền.
// Result<ShippingAddress, ValidationError> createAddress(...);
~~~

Dù dùng cách nào, **khi value object được tạo thành công thì invariant phải được giữ**. Không trả một ShippingAddress thiếu city rồi chờ caller tự gọi setCity để object “hợp lệ sau”.

## 11. ORM, JSON và khung ứng dụng: giữ ranh giới rõ

Nhiều công nghệ OO phổ biến làm việc thuận tiện với **constructor rỗng, setter, proxy, reflection hoặc dữ liệu JSON có thể thiếu trường**. Điều đó không buộc toàn bộ domain model phải mutable.

### 11.1. Persistence model khác domain value object

Một cách tích hợp là **tách persistence model** khỏi domain model:

~~~text
Database row / ORM entity
    |
    | mapper (kiểm tra + chuyển kiểu)
    v
Domain Entity / Value Objects bất biến
    |
    | nghiệp vụ thuần túy
    v
Domain Entity / Value Objects mới
    |
    | mapper
    v
Persistence operation trong transaction
~~~

Ví dụ, ORM có các cột **amount_minor**, **currency_code**. Một mapper chuyển chúng thành **Money.ofMinor(amount, currency)**; constructor kiểm tra invariant. Nếu dữ liệu lưu trữ không hợp lệ, mapper **báo lỗi**, không âm thầm tạo Money sai.

### 11.2. JPA embeddable khi công nghệ hỗ trợ

Một số ORM/JPA implementation hỗ trợ **@Embeddable** để ánh xạ nhóm cột thành kiểu giá trị. Có thể dùng nó khi phù hợp, nhưng **cách JPA truy cập trường, constructor, proxy, equality và hỗ trợ immutable type phụ thuộc phiên bản/provider/mapping**.

Không nên khẳng định một record Java tự động tương thích mọi JPA provider hoặc đặt annotation vào domain rồi mặc định mọi constructor bất biến vẫn được ORM khởi tạo đúng. Nếu framework đòi cấu trúc mutable, cân nhắc adapter/persistence DTO hoặc một cách mapping đã được tài liệu nhà cung cấp hỗ trợ.

### 11.3. JSON DTO cần bước validate riêng

~~~java
// Phác thảo DTO ranh giới, có thể bị null/thiếu trường:
class AddressRequest {
    public String city;
    public String postalCode;
}

static ShippingAddress toDomain(AddressRequest dto) {
    if (dto == null) {
        throw new IllegalArgumentException("Thiếu địa chỉ");
    }
    return new ShippingAddress(dto.city, dto.postalCode);
}
~~~

**AddressRequest** là cấu trúc tiếp nhận dữ liệu, không bắt buộc bất biến. **ShippingAddress** là giá trị domain hợp lệ sau khi qua constructor. Việc tách hai lớp giúp tránh đưa null hoặc dữ liệu chưa kiểm tra đi sâu vào core.

### 11.4. Domain event không phải thay thế identity

Trong thiết kế event-driven, một sự kiện như **ShippingAddressChanged(orderId, oldAddress, newAddress)** có thể chứa các value object bất biến. Nhưng nó vẫn nói về **một Order có identity**, không biến cả quá trình thay đổi đơn hàng thành tập giá trị không liên quan.

Nếu yêu cầu audit, versioning, concurrency hoặc lịch sử nghiệp vụ, hãy giữ entity aggregate và cơ chế event/persistence phù hợp, thay vì kỳ vọng bất biến tự tạo ra đầy đủ các bảo đảm ấy.

## 12. Giá trị bất biến giúp suy luận về đồng thời, nhưng không thay transaction

### 12.1. Không phải đồng bộ từng trường của value object

Nếu Money có trường final và chỉ chứa String/long bất biến, sau khi object được tạo và **công bố an toàn**, nhiều thread có thể đọc cùng một instance mà không lo một thread thay đổi nội dung Money. Những hàm thuần túy như **money.plus(other)** không sửa hai đối số; chúng dễ tổ chức trong pipeline song song hơn thao tác mutate một đối tượng tiền dùng chung.

~~~java
Money base = Money.ofMinor(10_000L, "VND");

// Nhiều phép tính đọc cùng base và tạo Money mới;
// chúng không cần sửa base.
Money a = base.plus(Money.ofMinor(1_000L, "VND"));
Money b = base.plus(Money.ofMinor(2_000L, "VND"));
~~~

Điều này giảm **một loại shared mutable state**. Tuy nhiên, độ an toàn đồng thời của cả ứng dụng còn phụ thuộc vào collection, cache, repository, I/O, hành vi callback và cách công bố object.

### 12.2. Trạng thái của entity vẫn cần phối hợp

Hai request có thể cùng đọc Order version 0:

~~~text
Request A đọc Order(version=0)
Request B đọc Order(version=0)

A tính proposal A(version=1)
B tính proposal B(version=1)

Nếu cả hai save không kiểm tra version:
  lần ghi sau có thể ghi đè lần ghi trước.
~~~

**Immutable Order snapshot không tự ngăn lost update.** Repository có thể dùng optimistic locking dựa trên version, transaction hoặc một chính sách điều phối phù hợp.

### 12.3. Đồng thời không làm các phép toán có tác dụng phụ trở thành thuần túy

~~~java
import java.util.concurrent.atomic.AtomicLong;

AtomicLong counter = new AtomicLong();

java.util.function.Function<Money, Long> countCalls =
    money -> counter.incrementAndGet();
~~~

AtomicLong bảo đảm thao tác tăng đếm theo hợp đồng concurrent của nó, nhưng callback vẫn phụ thuộc trạng thái ngoài và trả kết quả theo số lần đã được gọi. Nó không có **referential transparency**. Chuyển dữ liệu đầu vào sang value object không tự biến mọi lambda dùng nó thành pure function.

### 12.4. Cache với value object làm key

~~~java
import java.util.HashMap;
import java.util.Map;

Map<Money, String> labels = new HashMap<>();
Money key = Money.ofMinor(5_000L, "VND");
labels.put(key, "Mức phí A");

Money equivalentKey = Money.ofMinor(5_000L, "VND");
System.out.println(labels.get(equivalentKey)); // Mức phí A
~~~

Với equals/hashCode nhất quán và object bất biến, giá trị được dùng làm key ổn định trong suốt vòng đời Map. Ngược lại, entity có thuộc tính mutable thường không nên dùng **toàn bộ trạng thái** làm key nếu hashCode có thể thay đổi.

## 13. Chi phí của bất biến và chiến lược tránh lạm dụng

Value object thường giúp correctness và bảo trì, nhưng nó **không miễn phí tuyệt đối**.

### 13.1. Tạo object mới có chi phí cấp phát

~~~java
Money sum = Money.ofMinor(0L, "VND");

for (Money item : values) {
    sum = sum.plus(item); // Có thể tạo nhiều object mới.
}
~~~

Với một số lượng vừa phải, đây là code rõ nghĩa. Với hàng triệu phần tử và phép cộng rất nhẹ, việc tạo object trung gian có thể tăng allocation/GC. JVM có thể tối ưu qua escape analysis nhưng **không nên dựa vào đó như lời bảo đảm**.

Nếu yêu cầu chỉ là tổng số đơn vị nhỏ nhất, có thể tổng hợp qua primitive rồi đóng gói một lần:

~~~java
long totalMinor = values.stream()
    .mapToLong(Money::getMinorUnits)
    .reduce(0L, Math::addExact);

Money total = Money.ofMinor(totalMinor, "VND");
~~~

**Điều kiện quan trọng:** Chỉ làm vậy khi đã **xác thực mọi Money có cùng currency VND**. Việc bỏ qua currency trong bước tổng hợp mà không kiểm tra sẽ làm mất invariant của phép cộng. Với dữ liệu hỗn hợp currency, phải nhóm theo currency hoặc định nghĩa bước quy đổi có tỷ giá/nguồn thời gian phù hợp.

### 13.2. Sao chép sâu có thể tốn bộ nhớ

Mỗi lần cập nhật một List lớn bằng **new ArrayList<>(old)** phải sao chép nhiều tham chiếu. Trong miền có dữ liệu lớn và cập nhật thường xuyên, hãy cân nhắc:

- **Batch update**: gom các thay đổi trong một vùng mutable cục bộ rồi tạo bản bất biến ở cuối.
- **Persistent data structures** có chia sẻ cấu trúc (structural sharing) nếu thư viện và hệ sinh thái phù hợp.
- **Thiết kế lại aggregate** để các phép cập nhật chỉ thay một phần nhỏ, không sao chép cả đồ thị.
- **Giữ mutable state ở biên thuật toán** khi mutation thực sự là cách triển khai hiệu quả, nhưng không để nó rò rỉ ra hợp đồng domain.

Không cần dùng một thư viện persistent collections chỉ để lưu vài mã SKU. **Độ phức tạp trừu tượng** cũng là một chi phí.

### 13.3. Value object không cần phải được cấp ID và lưu riêng

Đưa mỗi Money hoặc DateRange thành entity lưu một hàng riêng với ID có thể tạo ra **join**, vòng đời, transaction và thao tác quản trị dư thừa. Nếu dữ liệu chỉ thuộc một Order, lưu các thuộc tính của nó **như thành phần của aggregate** có thể đơn giản hơn.

### 13.4. Equality đắt tiền không phải lúc nào cũng phù hợp

So sánh một vector hoặc danh sách rất lớn theo giá trị có thể tốn O(n) so với so sánh identity O(1). Quyết định equality nên dựa trên **ý nghĩa domain** và kích thước dữ liệu. Không biến một cấu trúc lớn, mutable bên trong thành Map key chỉ vì muốn gọi nó là value object.

### 13.5. Kiểm chứng bằng đo lường thay vì phỏng đoán

Hãy ưu tiên thiết kế đúng và rõ trước. Với điểm nóng thực sự, dùng benchmark hợp lý để so sánh allocation, GC, latency và throughput. Khi tối ưu, giữ **hợp đồng bất biến ở biên** dù bên trong thuật toán có sử dụng mutable buffer được quản lý kín.

## 14. Các anti-pattern thường gặp

| Dấu hiệu | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Setter cho mọi trường của Price/Address | Invariant bị phá sau constructor | Value object với factory/constructor và phép withX |
| So sánh Money bằng == | Nhầm địa chỉ bộ nhớ với giá trị | equals/hashCode theo ngữ nghĩa |
| Money chỉ có amount | Cộng nhầm đơn vị tiền | Gắn currency và quy tắc cộng/trừ |
| Value object chứa List mutable của caller | Alias làm giá trị đổi sau khi tạo | Defensive copy + unmodifiable |
| Record chứa array và mặc định equals đúng nội dung | So sánh tham chiếu array | Wrapper/equals theo Arrays.equals |
| Dùng BigDecimal.equals mà không chuẩn hóa scale | 1.0 khác 1.00 dù cùng số | Chính sách scale + equality nhất quán |
| Dùng DTO JSON như domain model đã hợp lệ | Null/trường sai đi sâu vào nghiệp vụ | Mapping + validation tại biên |
| Đổi mọi entity thành record không ID | Mất identity/lifecycle | Giữ entity khi nghiệp vụ cần |
| Coi immutable snapshot tự ngăn lost update | Ghi đè trong concurrency | Version/locking/transaction |
| Chứa repository hoặc HTTP client trong Money | Giá trị đơn giản mang side effects | Functional core / imperative shell |
| Tạo object mới ở mọi bước cực nhỏ của vòng lặp lớn | Allocation không cần thiết | Đo, batch, primitive/persistent structure |
| Dùng hashCode từ trường mutable | Map/Set tìm kiếm sai sau mutation | Key bất biến hoặc identity ổn định |
| Ném mọi dữ liệu vào Object/Map chung | Mất invariant và kiểu miền | Kiểu giá trị có tên rõ ràng |

### 14.1. Không nhầm “bất biến” với “mọi nơi dùng final”

~~~java
final java.util.List<String> names =
    new java.util.ArrayList<>();

names.add("A"); // Hợp lệ: biến names final, object List vẫn mutable.
~~~

**final** ở biến cục bộ chỉ ngăn gán biến sang tham chiếu khác. Chỉ riêng final **không phải phương án bảo đảm bất biến sâu**.

### 14.2. Không dùng mutable object làm khóa theo nội dung thay đổi

~~~java
// Minh họa thiết kế nguy hiểm:
// Map<MutablePrice, String> prices = new HashMap<>();
// prices.put(price, "X");
// price.setAmountCents(999);
// prices.get(price); // Có thể không tìm được nếu hash thay đổi.
~~~

Nếu MutablePrice có equals/hashCode dựa trên amountCents, việc sửa lượng tiền sau khi đưa làm key phá giả định băm. Một value object bất biến giúp giữ hash ổn định theo nội dung.

### 14.3. Không đồng nhất data class với value object

~~~java
class RawAddress {
    public String city;
    public String postalCode;
}
~~~

RawAddress có thể là DTO phù hợp ở biên, nhưng **chưa phải một value object đáng tin cậy** nếu không có invariant, hợp đồng equality và kiểm soát mutation. Đổi class thành record cũng chưa hoàn thành thiết kế miền nếu các component vẫn thiếu validate hoặc chứa object mutable.

### 14.4. Không tự động đổi mọi cập nhật thành full copy

Với **entity có vòng đời** hoặc **dữ liệu rất lớn**, immutable snapshot là một lựa chọn nhưng không phải bắt buộc. Một aggregate có thể sử dụng mutable state nội bộ và chỉ công bố giá trị bất biến qua API, miễn là **invariant, đồng thời và quyền sở hữu** được quản lý đúng.

### 14.5. Đừng tạo một lớp chỉ để có một lớp

Nếu một giá trị đơn giản không có invariant, không tạo nhầm lẫn kiểu và chỉ dùng cục bộ, việc bao thêm nhiều wrapper có thể làm code nặng. Value object đặc biệt hữu ích khi nó **bảo vệ một khái niệm miền**, không phải khi nó chỉ thay một biến tên rõ bằng một class không có hành vi.

## 15. Ví dụ Java 8 hoàn chỉnh: entity chứa các value object

Đoạn sau là chương trình độc lập **ValueObjectDemo.java**. Nó mô phỏng một đơn hàng có **identity**, một giá trị tiền và một địa chỉ giao hàng **không sửa tại chỗ**. Các phép biến đổi trả snapshot mới, trong khi các invariant vẫn được giữ tại constructor.

~~~java
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class ValueObjectDemo {
    static final class Money {
        private final long minorUnits;
        private final String currency;

        private Money(long minorUnits, String currency) {
            this.minorUnits = minorUnits;
            this.currency = Objects.requireNonNull(
                currency, "currency"
            );
            if (!currency.matches("[A-Z]{3}")) {
                throw new IllegalArgumentException(
                    "Currency không hợp lệ"
                );
            }
        }

        static Money of(long minorUnits, String currency) {
            return new Money(minorUnits, currency);
        }

        Money plus(Money other) {
            Objects.requireNonNull(other, "other");
            if (!currency.equals(other.currency)) {
                throw new IllegalArgumentException(
                    "Khác currency"
                );
            }
            return new Money(
                Math.addExact(minorUnits, other.minorUnits),
                currency
            );
        }

        long minorUnits() {
            return minorUnits;
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Money)) return false;
            Money that = (Money) other;
            return minorUnits == that.minorUnits &&
                currency.equals(that.currency);
        }

        @Override
        public int hashCode() {
            return Objects.hash(minorUnits, currency);
        }
    }

    static final class Address {
        private final String city;
        private final String postalCode;

        Address(String city, String postalCode) {
            if (city == null || city.trim().isEmpty()) {
                throw new IllegalArgumentException("City rỗng");
            }
            if (postalCode == null || postalCode.trim().isEmpty()) {
                throw new IllegalArgumentException(
                    "Postal code rỗng"
                );
            }
            this.city = city.trim();
            this.postalCode = postalCode.trim();
        }

        String city() {
            return city;
        }

        Address relocate(String city, String postalCode) {
            return new Address(city, postalCode);
        }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Address)) return false;
            Address that = (Address) other;
            return city.equals(that.city) &&
                postalCode.equals(that.postalCode);
        }

        @Override
        public int hashCode() {
            return Objects.hash(city, postalCode);
        }
    }

    static final class Order {
        enum Status { NEW, PAID }

        private final String id;
        private final long version;
        private final Money total;
        private final Address address;
        private final Status status;

        Order(String id, long version, Money total,
              Address address, Status status) {
            if (id == null || id.trim().isEmpty()) {
                throw new IllegalArgumentException("ID rỗng");
            }
            if (version < 0L) {
                throw new IllegalArgumentException(
                    "Version âm"
                );
            }
            this.id = id;
            this.version = version;
            this.total = Objects.requireNonNull(total);
            this.address = Objects.requireNonNull(address);
            this.status = Objects.requireNonNull(status);
        }

        Order withAddress(Address newAddress) {
            if (status != Status.NEW) {
                throw new IllegalStateException(
                    "Không đổi địa chỉ sau thanh toán"
                );
            }
            return new Order(
                id,
                Math.addExact(version, 1L),
                total,
                Objects.requireNonNull(newAddress),
                status
            );
        }

        Order markPaid() {
            if (status != Status.NEW) {
                throw new IllegalStateException(
                    "Chỉ thanh toán khi NEW"
                );
            }
            return new Order(
                id,
                Math.addExact(version, 1L),
                total,
                address,
                Status.PAID
            );
        }

        String id() { return id; }
        long version() { return version; }
        Address address() { return address; }
        Money total() { return total; }
        Status status() { return status; }
    }

    public static void main(String[] args) {
        Money first = Money.of(12_500L, "VND");
        Money equivalent = Money.of(12_500L, "VND");

        if (!first.equals(equivalent) || first == equivalent) {
            throw new AssertionError("Money equality sai");
        }

        Map<Money, String> cache = new HashMap<>();
        cache.put(first, "Tổng cũ");
        if (!"Tổng cũ".equals(cache.get(equivalent))) {
            throw new AssertionError("Money hash sai");
        }

        List<Money> prices = Arrays.asList(
            Money.of(10_000L, "VND"),
            Money.of(2_500L, "VND")
        );

        Money total = prices.stream().reduce(
            Money.of(0L, "VND"),
            Money::plus
        );

        Order original = new Order(
            "ORDER-7",
            0L,
            total,
            new Address("Hanoi", "100000"),
            Order.Status.NEW
        );

        Order relocated = original.withAddress(
            original.address().relocate(
                "Da Nang", "550000"
            )
        );
        Order paid = relocated.markPaid();

        if (!original.id().equals(relocated.id()) ||
            !relocated.id().equals(paid.id())) {
            throw new AssertionError("Mất entity identity");
        }
        if (!"Hanoi".equals(original.address().city())) {
            throw new AssertionError("Đã sửa object gốc");
        }
        if (!"Da Nang".equals(paid.address().city())) {
            throw new AssertionError("Địa chỉ mới sai");
        }
        if (original.version() != 0L ||
            relocated.version() != 1L ||
            paid.version() != 2L ||
            paid.status() != Order.Status.PAID) {
            throw new AssertionError("Transition sai");
        }
        if (paid.total().minorUnits() != 12_500L) {
            throw new AssertionError("Tính tổng sai");
        }

        System.out.println("PASS: value objects + entity snapshot");
    }
}
~~~

### 15.1. Những gì ví dụ bảo đảm

- **Money** và **Address** không có setter; equality theo các thành phần miền.
- **Order** có ID và version; nó vẫn là **entity**, dù object immutable.
- **withAddress** và **markPaid** trả snapshot mới, không sửa original.
- Các hàm tính tiền không phụ thuộc database, đồng hồ hoặc mạng.
- Các điều kiện sai được phát hiện tại constructor hoặc tại bước chuyển trạng thái.

### 15.2. Những gì ví dụ **không** bảo đảm

- **Không có persistence**: chưa có transaction, xử lý xung đột version hoặc event log.
- **Không có quy đổi tiền tệ**: các Money chỉ được cộng khi currency trùng.
- **Không có xác minh địa chỉ thực**: chỉ kiểm tra trường chuỗi không rỗng.
- **Không có giải pháp cho side effects thanh toán**: gọi gateway và kiểm soát retry/idempotency thuộc application service.
- **Không chứng minh performance**: ví dụ minh họa tính đúng kiểu và bất biến, không phải benchmark.

Đây là một nguyên tắc tích hợp quan trọng: **OO vẫn tổ chức identity và trách nhiệm**, trong khi **FP khuyến khích biểu diễn phép tính và thay đổi trạng thái thành chuyển đổi dữ liệu có đầu vào/đầu ra rõ ràng**. Hai phong cách bổ sung cho nhau thay vì loại trừ nhau.

## 16. Bài tập thực hành

### Bài 1 — Phân loại entity hay value object

Xét các khái niệm: **BankAccount**, **Money**, **EmailAddress**, **Order**, **DateRange**, **ShoppingCartSession**, **Quantity**, **CustomerId**. Hãy phân loại theo identity/vòng đời nghiệp vụ. Có trường hợp nào cần hỏi thêm bối cảnh trước khi kết luận không? Vì sao CustomerId thường là một value object dù nó **đại diện danh tính** của Customer?

### Bài 2 — Phát hiện trạng thái không cần thiết

Cho class:

~~~java
class MutablePoint {
    private int x;
    private int y;

    MutablePoint(int x, int y) {
        this.x = x;
        this.y = y;
    }

    void setX(int x) { this.x = x; }
    void setY(int y) { this.y = y; }
    int getX() { return x; }
    int getY() { return y; }
}
~~~

Hãy viết lại thành value object bất biến có phép **translate(dx,dy)** trả điểm mới. Nêu trường hợp nên giữ một Point mutable thay vì thay toàn bộ bằng object mới.

### Bài 3 — Kiểm tra invariant

Thiết kế **DateRange(start,end)** sao cho hai ngày không null và **end không đứng trước start**. Viết phương thức **contains(day)**. Nếu cần cập nhật end, hãy dùng một phép cập nhật không mutate.

### Bài 4 — Giá trị tiền và đơn vị

Vì sao **Money(100,"USD")** không tương đương **Money(100,"VND")**? Viết phương thức plus bảo đảm hai currency giống nhau và phát hiện tràn số long. Nếu muốn quy đổi giữa USD và VND, dữ liệu nào cần được cung cấp thêm?

### Bài 5 — equals/hashCode

Hai instance Quantity có units = 5. Có nên dùng **==** để kiểm tra bằng nhau theo miền không? Hãy viết equals/hashCode và giải thích vì sao dùng object mutable có hashCode dựa trên trạng thái làm key HashMap là nguy hiểm.

### Bài 6 — Bất biến sâu với List

Cho:

~~~java
class Roster {
    private final List<String> members;

    Roster(List<String> members) {
        this.members = members;
    }

    List<String> members() {
        return members;
    }
}
~~~

Hãy sửa để việc caller thay đổi danh sách đã truyền hoặc gọi **roster.members().add(...)** không thể sửa nội dung Roster. Nếu List chứa Date thay String, còn thiếu điều gì?

### Bài 7 — Record có đủ bất biến không?

~~~java
record Payload(byte[] data) {}
~~~

Record có cho phép caller sửa **data[0]** sau khi object được tạo không? Record tự sinh equals có so sánh nội dung byte[] không? Đề xuất cách biểu diễn an toàn hơn và cho biết phiên bản Java tối thiểu để dùng record.

### Bài 8 — Chính sách BigDecimal

Giải thích vì sao:

~~~java
new BigDecimal("1.0").equals(
    new BigDecimal("1.00")
)
~~~

trả false. Tại sao override equals theo compareTo mà vẫn dùng hashCode mặc định của BigDecimal là sai? Hãy nêu một chính sách chuẩn hóa số tiền khi dùng BigDecimal.

### Bài 9 — Chuyển trạng thái Order

Một **Order** có id, version, status và Money. Thiết kế method **markPaid** trả snapshot mới với **cùng ID**, version tăng một và status = PAID. Vì sao hai Order có cùng total và status nhưng khác ID không thể là cùng entity?

### Bài 10 — Lost update

Hai request đồng thời đọc **Order(id=A, version=5)**, sau đó cả hai tạo snapshot **version=6** và ghi. Bất biến có ngăn được lần ghi sau ghi đè lần trước không? Hãy mô tả ít nhất một phương án phối hợp ở persistence.

### Bài 11 — Functional core, imperative shell

Một ứng dụng cần:

1. Nhận JSON yêu cầu thay địa chỉ giao hàng.
2. Xác thực city/postalCode.
3. Đọc Order từ repository.
4. Tính snapshot Order mới.
5. Lưu có kiểm tra version.
6. Phát thông báo.

Hãy phân loại việc nào nên nằm trong **functional core** và việc nào nằm trong **imperative shell**. Có thể đưa thao tác gửi email vào constructor ShippingAddress không? Vì sao?

### Bài 12 — Bất biến và concurrency

Một Money chỉ chứa long/String final, không setter, không chia sẻ object mutable. Hai thread cùng đọc Money và tính hai tổng độc lập. Chúng có cần khóa để bảo vệ nội dung Money không? Điều đó có đảm bảo **repository save** không bị lost update không?

### Bài 13 — Tính toán bằng Stream

Với List<Money> cùng currency VND, hãy viết một hàm tính tổng mà không sửa danh sách. Khi nào phép **mapToLong + sum** tiện hơn **reduce(Money::plus)**? Những điều kiện nào cần kiểm tra để không làm mất ý nghĩa currency hoặc bỏ qua overflow?

### Bài 14 — Equality của Address

Với ShippingAddress chứa city và postalCode, nêu hai chính sách equality có thể có: **so sánh chuỗi đã chuẩn hóa** hoặc **so sánh thêm các thành phần domain khác**. Nếu hai địa chỉ có cùng city/postalCode nhưng khác quốc gia, equality theo hai trường trên có còn đúng không?

### Bài 15 — Chi phí của copy

Một value object chứa danh sách một triệu phần tử và được “thêm một phần tử” hàng trăm lần mỗi giây. Việc tạo **new ArrayList<>(old)** mỗi lần có thể gây gì? Hãy đề xuất hai phương án cải thiện mà vẫn giữ hợp đồng không sửa object đã công bố.

### Bài 16 — ORM và DTO

Framework JSON đưa vào một DTO có trường **amountMinor = -5** cho một Price bắt buộc không âm. Nên đưa DTO thẳng vào domain hay chuyển qua constructor/factory có invariant? Nếu ORM cần constructor rỗng hoặc proxy, có bắt buộc domain Money phải có setter công khai không?

### Bài 17 — Quy luật của Money.plus

Giả sử các Money dùng cùng một currency và tổng nằm trong giới hạn long. Kiểm tra:

~~~text
a.plus(zero) = a
zero.plus(a) = a

a.plus(b).plus(c)
  =
a.plus(b.plus(c))
~~~

Hai vế có phải cùng đối tượng tham chiếu không? Vì sao luật này giúp sử dụng Money trong reduce? Trường hợp nào có thể khiến việc kiểm tra luật không còn có nghĩa nghiệp vụ?

### Bài 18 — Thiết kế lại trạng thái không cần thiết

Cho một hệ thống có ba class mutable:

~~~text
OrderEntity(id, status, addressId, totalId)
AddressEntity(id, city, postalCode)
PriceEntity(id, amountMinor, currency)
~~~

Giả định AddressEntity và PriceEntity **không có vòng đời, lịch sử, quyền truy cập hay identity nghiệp vụ độc lập**. Hãy đề xuất mô hình mới giữ đúng phần identity cần thiết. Có thể giữ bảng dữ liệu cũ trong database nhưng đổi domain model không?

### Bài 19 — Tính thuần túy của phương thức value object

Một class Money bất biến có method:

~~~java
String display() {
    return formatter.format(this) + " at " +
        System.currentTimeMillis();
}
~~~

Vì sao method này **không thuần túy** chỉ vì Money bất biến? Đề xuất chữ ký nhận các phụ thuộc cần thiết thành đối số để việc hiển thị dễ kiểm thử hơn.

### Bài 20 — Lựa chọn có chừng mực

Một thuật toán xử lý hàng triệu điểm ảnh dùng buffer mutable cục bộ để tránh cấp phát. Có bắt buộc đổi mọi phép cập nhật trong buffer thành tạo value object mới không? Hãy đề xuất ranh giới hợp lý để vừa đạt hiệu năng, vừa không làm rò rỉ shared mutable state vào API domain.

## 17. Gợi ý đáp án và tiêu chí đối chiếu

**Bài 1.** **BankAccount, Order** thường là entity vì identity và lịch sử giao dịch; **Money, EmailAddress, DateRange, Quantity, CustomerId** thường là value object. **ShoppingCartSession** có thể là entity nếu cần session ID và vòng đời, hoặc chỉ là cấu trúc giá trị trong trường hợp không có identity riêng. **CustomerId** là *giá trị biểu diễn ID* của một Customer, không nhất thiết có identity riêng như một thực thể Customer.

**Bài 2.** Ví dụ một Point bất biến:

~~~java
final class Point {
    private final int x;
    private final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    Point translate(int dx, int dy) {
        return new Point(
            Math.addExact(x, dx),
            Math.addExact(y, dy)
        );
    }

    int x() { return x; }
    int y() { return y; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Point)) return false;
        Point that = (Point) other;
        return x == that.x && y == that.y;
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(x, y);
    }
}
~~~

Một **buffer hình học nội bộ** được cập nhật hàng triệu lần mỗi giây có thể sử dụng class mutable được quản lý kín để giảm cấp phát. Nhưng giá trị Point công bố cho domain/API có thể vẫn bất biến.

**Bài 3.** Dùng LocalDate bất biến và kiểm tra **start != null**, **end != null**, **!end.isBefore(start)** trong constructor. Hàm contains:

~~~java
boolean contains(LocalDate day) {
    return !day.isBefore(start) && !day.isAfter(end);
}
~~~

Để đổi end, trả **new DateRange(start,newEnd)**; constructor kiểm tra lại invariant. Cần định rõ **biên bao gồm hay loại trừ**, ví dụ trên dùng hai đầu mút đều bao gồm.

**Bài 4.** Currency là một phần của giá trị. **Money(100,"USD")** và **Money(100,"VND")** khác nhau dù lượng đơn vị nhỏ nhất cùng 100. Phương thức plus phải kiểm tra currency giống nhau và dùng Math.addExact hoặc chính sách số học khác phù hợp. Muốn quy đổi, cần **tỷ giá, cặp tiền tệ, thời điểm lấy tỷ giá, chính sách làm tròn và nguồn tỷ giá**.

**Bài 5.** Không dùng == để so sánh giá trị hai object riêng biệt. Implement equals theo units và hashCode theo units; giá trị bất biến giúp hashCode ổn định. Nếu dùng mutable key rồi sửa trường tham gia hashCode, HashMap có thể không tìm lại key ở bucket cũ.

**Bài 6.** Sao chép danh sách lúc tạo, bọc bằng unmodifiableList hoặc dùng List.copyOf trên Java 10+, rồi không trả tham chiếu mutable nội bộ. Với List<Date>, sao chép danh sách là **bản sao nông**; phải sao chép từng Date hoặc chuyển sang java.time type bất biến.

**Bài 7.** Có: caller vẫn có thể sửa byte[] sau khi truyền vào record, và accessor trả mảng cho phép sửa. Record tự sinh equals theo tham chiếu của mảng, không phải byte-by-byte content. Dùng class wrapper với **Arrays.copyOf** khi vào/ra và **Arrays.equals/hashCode**, hoặc một kiểu dữ liệu nhị phân bất biến. Record chính thức từ **Java 16**.

**Bài 8.** BigDecimal.equals xét scale; 1.0 có scale 1 và 1.00 có scale 2. Nếu equals coi chúng bằng nhau nhưng hashCode vẫn theo BigDecimal gốc, có thể phá **equals/hashCode contract**. Chuẩn hóa scale theo currency và chính sách rounding trước khi so sánh; không giả định mọi tiền tệ có hai chữ số thập phân.

**Bài 9.** markPaid kiểm tra trạng thái hợp lệ, tạo Order mới với **cùng id**, **version + 1**, **status = PAID**, giữ Money và địa chỉ theo nghiệp vụ. Hai Order cùng total/status nhưng khác ID vẫn có **identity và vòng đời riêng**, không thể gộp thành một entity.

**Bài 10.** Bất biến của snapshot không ngăn hai ghi cạnh tranh. Có thể dùng **optimistic locking**: câu lệnh update chỉ thành công nếu version hiện tại bằng version người ghi đã đọc; nếu không phải retry/merge/báo conflict. Hoặc sử dụng transaction/lock tùy yêu cầu.

**Bài 11.** Shell nhận JSON, gọi repository, lưu có kiểm tra version và phát thông báo. Bước chuyển DTO thành value object phải validate; quy tắc tính snapshot Order mới là core. Constructor ShippingAddress không nên gửi email vì đó là I/O ẩn, khó kiểm soát retry, transaction và test.

**Bài 12.** Hai thread đọc một Money bất biến được công bố an toàn không cần khóa chỉ để bảo vệ nội dung Money. Nhưng repository vẫn cần đồng bộ/giao dịch khi ghi hai trạng thái entity có cùng ID.

**Bài 13.** Có thể dùng **reduce(Money.ofMinor(0,"VND"), Money::plus)** để giữ kiểm tra currency trong mỗi phép cộng. **mapToLong(...).reduce(0L,Math::addExact)** có thể giảm tạo Money trung gian nhưng cần kiểm tra toàn bộ phần tử cùng VND và bảo đảm không âm/thỏa giới hạn nếu đó là invariant. Không dùng **sum()** nếu yêu cầu phát hiện overflow mà sum không kiểm tra.

**Bài 14.** Equality cần phản ánh đủ trường có ý nghĩa: city, postalCode, country, street, region... theo domain. Nếu bỏ country trong khi địa chỉ thực khác nhau theo country, equality theo chỉ city/postalCode là thiếu. Chuẩn hóa chữ/Unicode, dấu cách và mã quốc gia cần chính sách rõ, không dựa vào lowercase tùy tiện.

**Bài 15.** Sao chép một triệu phần tử thường xuyên có thể gây allocation, GC và chi phí O(n) mỗi cập nhật. Có thể dùng **persistent collection có structural sharing**, **batch update vào builder mutable cục bộ rồi công bố snapshot**, hoặc chia aggregate thành những phần giá trị nhỏ hơn để giảm phạm vi sao chép.

**Bài 16.** DTO từ JSON là dữ liệu chưa tin cậy; chuyển qua **Price/Money factory với invariant** và báo lỗi khi amount không hợp lệ. ORM cần setter/constructor rỗng không bắt buộc domain Money mutable: có thể dùng mapper/persistence DTO hoặc một cơ chế embeddable/immutable mapping mà provider hỗ trợ.

**Bài 17.** Các đẳng thức được hiểu theo **giá trị Money**, không phải tham chiếu. Với cùng currency, phép cộng số nguyên trong miền hợp lệ có identity 0 và tính kết hợp. Điều đó cho phép reduce. Nếu overflow, khác currency, hoặc các trường hợp nghiệp vụ có phí/tỷ giá gắn thời gian, không được giả định phép cộng thuần nhất luôn còn hợp lệ.

**Bài 18.** Giữ **Order** là entity với ID và lifecycle. Đưa địa chỉ thành **ShippingAddress** value object và tiền thành **Money** hoặc **Price** value object nằm bên trong Order. Database có thể giữ mô hình lưu trữ cũ trong giai đoạn chuyển đổi; dùng mapper để chuyển **persistence representation ↔ domain representation** và quản lý version/transaction. Không cần thêm ID riêng cho value object nếu domain không yêu cầu.

**Bài 19.** Method phụ thuộc formatter có thể mutable và **System.currentTimeMillis()**, nên cùng Money có thể hiển thị khác nhau theo thời điểm. Có thể đưa các phụ thuộc thành đối số, chẳng hạn:

~~~java
static String displayAt(
        Money money,
        java.util.function.Function<Money, String> formatter,
        long timestampMillis) {
    return formatter.apply(money) +
        " at " + timestampMillis;
}
~~~

Hàm này dễ kiểm thử hơn **nếu formatter được cung cấp là thuần túy**. Việc đưa dependency vào tham số là bước làm rõ hiệu ứng; nó **không tự chứng minh mọi Function truyền vào đều thuần túy**.

**Bài 20.** Không bắt buộc tạo object mới cho từng điểm ảnh trong buffer. Có thể giữ **mutable buffer cục bộ**, bảo đảm không bị chia sẻ ngoài phạm vi thuật toán; sau khi xử lý, tạo **kết quả bất biến/snapshot hoặc ownership transfer rõ ràng**. Nếu công bố buffer ra ngoài, phải kiểm soát alias và quyền sửa.

## 18. Tổng kết: kết hợp OO và FP theo đúng trách nhiệm

### 18.1. Checklist nhận diện value object

1. **Hai instance cùng nội dung có thay thế cho nhau được không?** Nếu có, hãy cân nhắc value object.
2. **Có identity/vòng đời độc lập thật không?** Nếu có, cân nhắc entity.
3. **Có invariant liên quan nhiều trường không?** Đặt invariant tại constructor/factory.
4. **Có ai đang giữ alias tới dữ liệu mutable không?** Defensive copy và kiểm soát getter.
5. **Equality/hashCode đã phù hợp domain chưa?** Đặc biệt currency, đơn vị, scale, thành phần lồng.
6. **Phép cập nhật có thể trả giá trị mới không?** Dùng plus, withX, relocate, copy nếu phù hợp.
7. **Bất biến chỉ bề mặt hay cả dữ liệu bên trong?** Kiểm tra List, array, Date, nested objects.
8. **Bài toán còn cần transaction/lifecycle không?** Giữ entity và tầng persistence phù hợp.
9. **Tác dụng phụ có nằm ở biên dễ kiểm soát không?** Không giấu I/O trong value object.
10. **Hiệu năng có thực sự là vấn đề đã đo chưa?** Đừng tối ưu sớm bằng shared mutable state.

### 18.2. Bảng quyết định

| Câu hỏi | Ưu tiên khi phù hợp |
| --- | --- |
| Một nhóm trường chỉ cùng biểu diễn một khái niệm? | **Value object** |
| Cần danh tính qua nhiều lần cập nhật và lịch sử? | **Entity**, có thể dùng snapshot bất biến |
| Phải nhận dữ liệu JSON chưa hợp lệ? | **DTO ở biên** + chuyển đổi có validation |
| Muốn thay một giá trị đã được công bố? | **Tạo giá trị mới** thay vì setter |
| Cần dùng key Map theo nội dung? | **Value object immutable với equals/hashCode đúng** |
| Cần lưu trạng thái giao dịch? | **Repository/transaction/versioning** |
| Cần tính toán domain dễ test? | **Functional core** với value object |
| Cần gọi API hoặc gửi sự kiện? | **Imperative shell** có xử lý lỗi |
| Cập nhật cấu trúc lớn với tần suất cao? | **Persistent structure hoặc mutation cục bộ có kiểm soát** |

### Ghi nhớ ngắn

- **Value object được nhận diện bởi giá trị**, không bởi ID kỹ thuật hay địa chỉ bộ nhớ. Entity được nhận diện bởi **identity nghiệp vụ**.
- **Bất biến** làm giảm aliasing và trạng thái khó quan sát, nhưng **final** hoặc **record** không tự bảo đảm bất biến sâu.
- **Constructor/factory bảo vệ invariant**; equals/hashCode phản ánh ngữ nghĩa giá trị; thao tác **plus/withX** trả giá trị mới.
- **Money cần đơn vị tiền tệ**, DateRange cần quy tắc về biên, Address cần chính sách thành phần và chuẩn hóa rõ. Value object không chỉ là một class có getter.
- **Entity có thể bất biến** mà vẫn là entity. Chuyển trạng thái có ID/version; persistence cần xử lý lost update và transaction.
- **Functional core** tính toán trên các giá trị bất biến; **imperative shell** quản lý I/O, đồng thời, retry và các side effects.
- **Đừng lạm dụng:** mutable buffer cục bộ có thể phù hợp cho hiệu năng, ORM/DTO có thể mutable tại biên; điều quan trọng là không để sự thay đổi không cần thiết rò vào hợp đồng domain.

Khi một object **không cần danh tính và vòng đời riêng**, hãy thử hỏi: **“Nếu hai instance có cùng nội dung, điều gì khiến chúng phải được xem là hai vật thể khác nhau?”**. Nếu không có lý do nghiệp vụ thuyết phục, một **value object bất biến** thường diễn đạt chính xác hơn. Đây là điểm giao nhau hữu ích giữa thiết kế hướng đối tượng và tư duy lập trình hàm: **giữ identity ở nơi cần identity, giữ giá trị ở nơi chỉ cần giá trị, và biến thay đổi trạng thái thành phép chuyển đổi rõ ràng, có thể kiểm thử**.
