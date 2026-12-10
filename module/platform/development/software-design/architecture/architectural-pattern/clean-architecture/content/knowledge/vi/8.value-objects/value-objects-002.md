# Mô hình hóa tiền tệ, địa chỉ, mã định danh và khoảng thời gian

## 1. Vì sao cần Value Object?

Trong một hệ thống đặt hàng, lập trình viên có thể bắt đầu bằng bốn tham số:

```java
void placeOrder(String orderId, long amount, String address,
                String start, String end);
```

Chữ ký ngắn nhưng che giấu nhiều câu hỏi quan trọng:

- `amount = 10000` là **10.000 VNĐ**, **10.000 USD** hay **10.000 xu**?
- `address` là địa chỉ giao hàng ở Việt Nam, địa chỉ thuế hay một chuỗi tự do được người dùng nhập?
- `orderId` có thể bị truyền nhầm thành `customerId` vì cả hai đều là `String` không?
- `start` và `end` dùng múi giờ nào, có được bằng nhau không, và hai khoảng đặt lịch sát nhau có được coi là trùng?

Những nhầm lẫn này không chỉ là vấn đề đặt tên. Chúng khiến **ngữ nghĩa và điều kiện hợp lệ của dữ liệu** bị phân tán giữa controller, use case và database. Khi giao diện, công nghệ lưu trữ hoặc hệ thống tích hợp thay đổi, mã nguồn dễ dùng sai đơn vị, sai định dạng hoặc bỏ sót validation.

**Value Object (VO)** giúp đưa một khái niệm nghiệp vụ thành một **kiểu dữ liệu có quy tắc riêng**: dữ liệu đi cùng cách so sánh, kiểm tra hợp lệ và phép toán có ý nghĩa. Thay vì truyền những chuỗi và con số mơ hồ, ta truyền `Money`, `ShippingAddress`, `OrderId` và `BookingWindow`.

Trong module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`, mục tiêu là tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**. Value Object giúp entity và use case diễn đạt chính sách bằng ngôn ngữ nghiệp vụ; adapter chịu trách nhiệm chuyển đổi dữ liệu HTTP, SQL hoặc SDK sang các kiểu này, còn composition root nối các thành phần.

**Sau bài này, người học có thể** xây dựng Value Object bất biến, phân biệt VO với entity và DTO, mô hình hóa đúng đơn vị tiền, địa chỉ, định danh và thời gian; dùng chúng ở boundary của Clean Architecture; viết unit test và xác định các quyết định cần thuộc adapter hoặc use case.

## 2. Đặc điểm cốt lõi của Value Object

Một Value Object thường có các thuộc tính sau:

1. **Được nhận diện bằng giá trị, không bằng danh tính riêng.** Hai giá trị `Money(50000, VND)` bằng nhau nếu cùng số tiền và đơn vị tiền; không cần một ID duy nhất cho từng bản sao.
2. **Bất biến sau khi tạo.** Muốn đổi giá trị, tạo một VO mới; không gọi setter làm thay đổi object đang được chia sẻ.
3. **Hợp lệ ngay từ lúc được tạo.** Constructor/factory kiểm tra những điều kiện cốt lõi: khoảng thời gian có điểm kết thúc sau điểm bắt đầu; địa chỉ có các trường bắt buộc; mã định danh có cấu trúc đúng.
4. **Có hành vi gắn với khái niệm.** `Money.add` kiểm tra cùng tiền tệ, `BookingWindow.overlaps` xác định hai khoảng giao nhau, `OrderId.parse` kiểm tra cú pháp mã.
5. **Không làm I/O để tự xác nhận giá trị.** Không để `Money` hỏi dịch vụ tỷ giá, `ShippingAddress` tự gọi geocoding API hoặc `BookingWindow` tự đọc database để kiểm tra lịch đã bị đặt.

### 2.1. Entity, Value Object và DTO khác nhau thế nào?

| Đặc điểm | Entity | Value Object | DTO |
| --- | --- | --- | --- |
| Vai trò chính | Đại diện một đối tượng nghiệp vụ có **danh tính và vòng đời** | Biểu diễn **giá trị có ngữ nghĩa và bất biến** | Chuyển dữ liệu giữa các thành phần/biên |
| So sánh | Thường dựa trên định danh trong ngữ cảnh nghiệp vụ | Dựa trên toàn bộ các thành phần giá trị có ý nghĩa | Tùy mục đích; không mặc định có ngữ nghĩa nghiệp vụ |
| Thay đổi | Có thể chuyển trạng thái qua hành vi hợp lệ | Tạo giá trị mới thay cho sửa tại chỗ | Tùy giao thức và mục đích |
| Ví dụ | `Order`, `Customer`, `Reservation` | `Money`, `ShippingAddress`, `OrderId`, `BookingWindow` | `PlaceOrderHttpRequest`, `PlaceOrderResponse` |
| Vị trí thường gặp | Domain | Domain | Adapter hoặc application boundary |

**`OrderId` là Value Object**, mặc dù nó chứa một định danh: nó biểu diễn **giá trị của mã**. Còn một `Order` với mã đó là **entity** có danh tính qua thời gian. Hai khái niệm không mâu thuẫn.

### 2.2. Value Object không bắt buộc là một class phức tạp

Với Java 17+, `record` phù hợp cho nhiều VO vì tự sinh accessor, `equals`, `hashCode` và `toString` theo các thành phần. Có thể bổ sung compact constructor để kiểm tra dữ liệu và method nghiệp vụ.

```java
public record Quantity(int units) {
    public Quantity {
        if (units <= 0) {
            throw new IllegalArgumentException("Số lượng phải dương");
        }
    }
}
```

`record` chỉ hỗ trợ **bất biến nông** (*shallow immutability*): nếu giữ tham chiếu tới `List` có thể sửa hoặc mảng, dữ liệu bên trong vẫn có thể thay đổi. Khi VO chứa tập hợp, cần sao chép phòng vệ như `List.copyOf` và bảo đảm phần tử cũng không bị sửa từ ngoài.

## 3. Mô hình hóa tiền tệ: Money phải có cả số tiền và đơn vị

Một con số trần như `12500` không mô tả đủ tiền. Ngay cả khi ứng dụng hiện chỉ dùng VNĐ, đối tác thanh toán có thể gửi giá trị ở **đơn vị nhỏ nhất** (*minor unit*) hoặc một hệ thống báo cáo có thể dùng ngoại tệ. Thiếu hợp đồng về đơn vị sẽ tạo lỗi nghiêm trọng mà compiler không phát hiện.

### 3.1. Những lựa chọn cần chốt trước khi viết code

| Quyết định | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Tiền tệ | Giá trị thuộc đơn vị tiền nào? | `VND`, `USD`, `JPY` |
| Biểu diễn số | Lưu số đơn vị chính hay số đơn vị nhỏ nhất? | 10,50 USD = 1.050 cent nếu dùng quy tắc hai chữ số thập phân |
| Độ chính xác | Có cho phép phần lẻ không thể biểu diễn? | 10,005 USD có cần làm tròn hay bị từ chối? |
| Phép toán | Có cộng tiền khác loại không? | 1 USD + 1 VND phải bị từ chối nếu chưa quy đổi |
| Số âm | Một khoản âm có nghĩa nghiệp vụ không? | Bút toán hoàn/điều chỉnh có thể âm; giá sản phẩm thường không |
| Giới hạn | Có thể tràn kiểu số không? | Nhân giá với số lượng rất lớn |
| Quy đổi | Tỷ giá và thời điểm lấy tỷ giá thuộc ai? | Domain policy/use case và adapter cung cấp dữ liệu tỷ giá đáng tin cậy |

**Không dùng `double` để tích lũy giá trị tiền cần chính xác theo từng đơn vị nhỏ nhất.** Có thể dùng số nguyên đơn vị nhỏ nhất hoặc `BigDecimal` kèm quy tắc scale/rounding rõ ràng.

### 3.2. Ví dụ Java: Money bất biến bằng đơn vị nhỏ nhất

Ví dụ dưới đây dùng `long minorUnits` và `java.util.Currency`. Nó dựa vào số chữ số thập phân mặc định của tiền tệ theo metadata mà JDK cung cấp; hệ thống tích hợp vẫn phải kiểm tra **quy ước riêng của nhà cung cấp** thay vì suy diễn mọi API đều dùng đúng quy tắc này.

```java
// example/domain/Money.java
package example.domain;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Currency;
import java.util.Objects;

public record Money(long minorUnits, Currency currency) {
    public Money {
        Objects.requireNonNull(currency, "currency");
        if (currency.getDefaultFractionDigits() < 0) {
            throw new IllegalArgumentException(
                    "Đơn vị tiền chưa có độ chia nhỏ được hỗ trợ");
        }
    }

    public static Money ofMinor(long units, Currency currency) {
        return new Money(units, currency);
    }

    public static Money ofMajor(String amount, Currency currency) {
        Objects.requireNonNull(amount, "amount");
        Objects.requireNonNull(currency, "currency");
        int scale = currency.getDefaultFractionDigits();
        if (scale < 0) {
            throw new IllegalArgumentException("Tiền tệ không hỗ trợ");
        }
        long units = new BigDecimal(amount)
                .setScale(scale, RoundingMode.UNNECESSARY)
                .movePointRight(scale)
                .longValueExact();
        return new Money(units, currency);
    }

    public Money add(Money other) {
        requireSameCurrency(other);
        return new Money(
                Math.addExact(minorUnits, other.minorUnits), currency);
    }

    public Money subtract(Money other) {
        requireSameCurrency(other);
        return new Money(
                Math.subtractExact(minorUnits, other.minorUnits), currency);
    }

    public Money multiply(long quantity) {
        return new Money(Math.multiplyExact(minorUnits, quantity), currency);
    }

    public boolean isNegative() {
        return minorUnits < 0;
    }

    public String toMajorString() {
        return BigDecimal.valueOf(
                minorUnits, currency.getDefaultFractionDigits())
                .toPlainString();
    }

    private void requireSameCurrency(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                    "Không thể tính toán hai tiền tệ khác nhau");
        }
    }
}
```

### 3.3. Cách đọc kết quả

```java
import example.domain.Money;
import java.util.Currency;

Currency vnd = Currency.getInstance("VND");
Currency usd = Currency.getInstance("USD");

Money lunch = Money.ofMinor(50_000L, vnd);  // 50.000 VNĐ
Money drink = Money.ofMinor(15_000L, vnd);  // 15.000 VNĐ
Money total = lunch.add(drink);
// total.minorUnits() == 65_000; total.toMajorString() == "65000"

Money price = Money.ofMajor("10.50", usd);
// price.minorUnits() == 1050; price.toMajorString() == "10.50"

// lunch.add(price) -> IllegalArgumentException: khác tiền tệ.
// Money.ofMajor("10.005", usd) -> ArithmeticException:
// không biểu diễn được 3 chữ số thập phân nếu chưa có chính sách làm tròn.
```

`Money` cho phép giá trị âm vì một khoản điều chỉnh sổ cái có thể âm. **Giá bán không âm** lại là bất biến của `ProductPrice`, `OrderLine` hoặc nghiệp vụ tính giá cụ thể. Không nên cấm mọi giá trị âm ở kiểu `Money` nếu cùng VO cần biểu diễn hoàn tiền hoặc bút toán điều chỉnh.

Trong ví dụ, `Math.addExact`/`subtractExact`/`multiplyExact` phát hiện tràn `long` thay vì âm thầm trả kết quả sai. Khi giá trị vượt phạm vi hoặc cần nhiều chữ số thập phân linh hoạt, có thể thiết kế VO dựa trên `BigDecimal` nhưng **phải định nghĩa nhất quán cách chuẩn hóa scale, so sánh và làm tròn**. Ví dụ `BigDecimal("1.0").equals(BigDecimal("1.00"))` là `false` dù `compareTo` cho giá trị bằng nhau; một VO tiền dựa trên `BigDecimal` cần xử lý tính nhất quán này.

### 3.4. Làm tròn, thuế và tỷ giá không nên bị giấu trong getter

Nếu chia 100 VNĐ cho ba người, kết quả không là số nguyên VNĐ. Hệ thống cần **chính sách phân bổ**: hai người 33 VNĐ, một người 34 VNĐ, chẳng hạn; quy tắc chọn người nhận phần dư phải được nói rõ và kiểm thử.

Tương tự, quy đổi USD sang VND không phải `Money.add` và cũng không nên là một phương thức âm thầm gọi internet. Có thể tạo `ExchangeRate` domain value object có nguồn/hiệu lực rõ ràng, để use case lấy tỷ giá từ một port và gọi domain policy quy đổi với cách làm tròn được quyết định trước.

**Quy tắc cần nhớ:** `Money` bảo vệ phép toán với số tiền và tiền tệ đã biết; các quyết định như tỷ giá, phần trăm giảm giá và phân bổ phần dư nằm ở chính sách được mô hình hóa rõ, không bị rải rác trong adapter.

## 4. Mô hình hóa địa chỉ: không phải chỉ là một String

Địa chỉ có thể là địa chỉ giao hàng, địa chỉ lập hóa đơn, địa chỉ đăng ký doanh nghiệp hoặc địa điểm sự kiện. Mỗi loại có **phạm vi sử dụng khác nhau**. Đặc biệt, định dạng địa chỉ khác nhau giữa các quốc gia: có nơi bắt buộc mã bưu chính, có nơi không; cách ghi tỉnh/thành, khu vực hành chính và số nhà cũng khác.

Nếu định nghĩa đơn giản:

```java
String address = "12 Nguyễn Huệ, TP. Hồ Chí Minh";
```

ứng dụng không biết mã quốc gia, địa phương, thông tin đơn vị nhận hoặc tính hợp lệ của từng thành phần. Nhưng ngược lại, ép mọi địa chỉ trên thế giới vào cùng mẫu “số nhà - quận - tỉnh - ZIP bắt buộc” cũng sẽ từ chối nhiều địa chỉ hợp lệ.

### 4.1. Chọn một phạm vi rõ cho ví dụ ShippingAddress

Ta giả định nền tảng giao hàng yêu cầu: **dòng địa chỉ chính, địa phương và quốc gia**; vùng/tỉnh và mã bưu chính có thể không có. Đây là **hợp đồng của sản phẩm ví dụ**, không phải quy tắc địa chỉ toàn cầu.

```java
// example/domain/ShippingAddress.java
package example.domain;

import java.util.Locale;
import java.util.Objects;

public record ShippingAddress(
        String line1,
        String locality,
        String region,
        String postalCode,
        String countryCode) {

    public ShippingAddress {
        line1 = required(line1, "Dòng địa chỉ");
        locality = required(locality, "Địa phương");
        region = optional(region);
        postalCode = optional(postalCode);
        countryCode = required(countryCode, "Mã quốc gia")
                .toUpperCase(Locale.ROOT);
        if (!countryCode.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException(
                    "Mã quốc gia phải có hai chữ cái");
        }
    }

    private static String required(String raw, String label) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException(label + " không được rỗng");
        }
        return raw.strip();
    }

    private static String optional(String raw) {
        return raw == null ? "" : raw.strip();
    }

    public String summary() {
        return line1 + ", " + locality + ", " + countryCode;
    }
}
```

`ShippingAddress` là VO vì hai địa chỉ có các thành phần bằng nhau sẽ bằng nhau theo `equals` của record. Constructor chuẩn hóa khoảng trắng đầu/cuối và chữ hoa mã quốc gia, đồng thời ngăn thiếu trường bắt buộc theo chính sách đầu vào của sản phẩm.

**Điều cần tránh:** biểu thức `[A-Z]{2}` chỉ kiểm tra **cú pháp**, chưa chứng minh đây là mã ISO 3166-1 alpha-2 có tồn tại hoặc hãng vận chuyển có hỗ trợ. Nếu cần xác thực mã quốc gia, dùng danh mục đáng tin cậy; nếu cần giao hàng được, use case/port hỏi khả năng giao của đơn vị vận chuyển. Đừng để VO tự gọi API địa lý.

### 4.2. Phân biệt địa chỉ hợp lệ về cấu trúc và địa chỉ giao được

| Câu hỏi | Tầng thường chịu trách nhiệm | Lý do |
| --- | --- | --- |
| `line1` không rỗng, mã quốc gia có dạng đúng | VO / domain | Thuộc định nghĩa giá trị địa chỉ của sản phẩm |
| Địa chỉ có tồn tại thực tế không? | Use case + địa chỉ/geocoding adapter | Cần dữ liệu bên ngoài và có thể không chính xác tuyệt đối |
| Dịch vụ vận chuyển A có phục vụ khu vực này không? | Use case + shipping gateway port | Phụ thuộc năng lực và trạng thái nhà cung cấp |
| Trên form web phải điền mục nào trước? | UI/input adapter | Quy trình nhập liệu của một kênh |
| Biểu diễn địa chỉ bằng JSON, cột SQL hoặc nhãn in | Adapter | Chi tiết giao thức, lưu trữ và trình bày |

**Địa chỉ là dữ liệu cá nhân** trong nhiều trường hợp. Khi logging, tracing hoặc phát sự kiện, không tự động ghi toàn bộ `ShippingAddress`; cần quy định trường nào thực sự cần truyền và kiểm soát quyền truy cập. `record.toString()` tự sinh có thể chứa tất cả field, nên tránh log nguyên object; nếu cần, tạo cách biểu diễn đã giảm thiểu dữ liệu.

### 4.3. Bình đẳng giá trị không luôn là bình đẳng địa lý

Hai chuỗi “TP. Hồ Chí Minh” và “Ho Chi Minh City” có thể chỉ cùng một địa điểm mà **không bằng nhau ở cấp dữ liệu**. Ngược lại, hai địa chỉ văn bản bằng nhau cũng chưa đủ để chứng minh cùng hộ gia đình hoặc người nhận.

Việc chuẩn hóa địa chỉ theo dữ liệu bưu chính hoặc geocoding là một **quyết định tách biệt**, có thể cần phiên bản, nguồn và độ tin cậy. Không nên biến `equals` của `ShippingAddress` thành một lời gọi mạng hoặc một phép so sánh dựa trên thông tin địa lý biến động.

## 5. Mô hình hóa mã định danh: kiểu mạnh ngăn nhầm đối tượng

Xét method sau:

```java
void approveRefund(String orderId, String customerId);
```

Đoạn gọi `approveRefund(customerId, orderId)` vẫn biên dịch vì cả hai đều là `String`. Nếu hệ thống dùng UUID cho nhiều loại đối tượng, giá trị trông cũng giống nhau nên lỗi khó nhận ra qua log.

Một VO có **kiểu riêng cho từng khái niệm định danh** giúp compiler phát hiện nhiều lỗi truyền nhầm tham số.

### 5.1. OrderId và CustomerId là hai kiểu khác nhau

```java
// example/domain/OrderId.java
package example.domain;

import java.util.Objects;
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value, "value");
    }

    public static OrderId parse(String raw) {
        if (raw == null || !raw.matches(
                "(?i)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}"
              + "-[0-9a-f]{4}-[0-9a-f]{12}")) {
            throw new IllegalArgumentException("OrderId không hợp lệ");
        }
        return new OrderId(UUID.fromString(raw));
    }

    @Override
    public String toString() {
        return value.toString();
    }
}
```

```java
// example/domain/CustomerId.java
package example.domain;

import java.util.Objects;
import java.util.UUID;

public record CustomerId(UUID value) {
    public CustomerId {
        Objects.requireNonNull(value, "value");
    }
}
```

### 5.2. Sử dụng định danh mạnh kiểu

```java
// Application port:
interface OrderReader {
    java.util.Optional<Order> findById(OrderId orderId);
}

OrderId orderId = OrderId.parse(
        "c0d592bb-c842-493d-8684-68df9d60bda1");
CustomerId customerId = new CustomerId(
        java.util.UUID.fromString(
                "c4fb96de-4e23-47c4-954e-43e2a329b491"));

// orders.findById(customerId);  // Lỗi biên dịch: không phải OrderId.
```

Ví dụ trên giả định `Order` thuộc domain; snippet `OrderReader` chỉ minh họa kiểu của một port. Nếu nhà cung cấp gán mã đơn dạng `SO-2026-0001` thay vì UUID, cần thiết kế VO theo **định dạng thật và nơi sở hữu định danh**, không ép mọi định danh thành UUID.

### 5.3. Những giới hạn quan trọng

- **ID đúng định dạng chưa chắc tồn tại.** `OrderId.parse` không bảo đảm có bản ghi tương ứng; đó là trách nhiệm của use case và repository.
- **ID không phải bằng chứng quyền truy cập.** UUID khó đoán không thay thế kiểm tra người dùng có quyền xem/sửa đơn hàng.
- **Định dạng trong domain không nên phụ thuộc cách truyền.** HTTP path hay JSON có thể là chuỗi; adapter parse thành `OrderId` rồi chuyển vào use case.
- **Entity giữ danh tính, VO chỉ mang giá trị định danh.** Hai đối tượng `Order` có cùng `OrderId` có thể biểu diễn hai ảnh chụp của cùng entity ở những thời điểm khác nhau; so sánh toàn bộ field không phải cách duy nhất xác định danh tính.
- **Không dùng thông tin cá nhân làm ID khi không cần.** Ví dụ địa chỉ email, số điện thoại có thể thay đổi và chứa dữ liệu nhạy cảm; mã định danh nội bộ ổn định thường phù hợp hơn.

## 6. Mô hình hóa khoảng thời gian: ngữ nghĩa quan trọng hơn hai timestamp

Một hệ thống đặt lịch cần biết một phòng được giữ trong bao lâu. Nếu chỉ lưu `start` và `end` như hai chuỗi, các tầng có thể hiểu khác nhau về múi giờ, điểm kết thúc hay điều kiện giao nhau.

Ta chọn quy ước **khoảng nửa mở** `[startInclusive, endExclusive)`: bao gồm thời điểm bắt đầu, không bao gồm thời điểm kết thúc.

```text
Lịch A: [09:00, 10:00)
Lịch B: [10:00, 11:00)
          ^
          B bắt đầu đúng khi A kết thúc.

Hai khoảng này KHÔNG trùng nhau.
```

Quy ước nửa mở giúp dễ tính thời lượng, ghép các khoảng sát nhau và tránh hai lần tính cùng một thời điểm biên. Nhưng đây là một **lựa chọn hợp đồng**; một miền nghiệp vụ khác có thể cần khoảng đóng hoặc ranh giới theo ngày.

### 6.1. BookingWindow với Instant

```java
// example/domain/BookingWindow.java
package example.domain;

import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public record BookingWindow(
        Instant startInclusive,
        Instant endExclusive) {

    public BookingWindow {
        Objects.requireNonNull(startInclusive, "start");
        Objects.requireNonNull(endExclusive, "end");
        if (!startInclusive.isBefore(endExclusive)) {
            throw new IllegalArgumentException(
                    "Điểm kết thúc phải sau điểm bắt đầu");
        }
    }

    public boolean contains(Instant instant) {
        Objects.requireNonNull(instant, "instant");
        return !instant.isBefore(startInclusive)
                && instant.isBefore(endExclusive);
    }

    public boolean overlaps(BookingWindow other) {
        Objects.requireNonNull(other, "other");
        return startInclusive.isBefore(other.endExclusive)
                && other.startInclusive.isBefore(endExclusive);
    }

    public Duration duration() {
        return Duration.between(startInclusive, endExclusive);
    }
}
```

Điều kiện `overlaps` đúng khi **mỗi khoảng bắt đầu trước khi khoảng kia kết thúc**. Với khoảng `[09:00,10:00)` và `[10:00,11:00)`, điều kiện thứ nhất đúng nhưng điều kiện còn lại sai, nên hai khoảng không giao nhau.

### 6.2. Instant, LocalDate, LocalDateTime và ZoneId có vai trò khác nhau

| Kiểu Java Time | Biểu diễn | Khi phù hợp | Lưu ý |
| --- | --- | --- | --- |
| `Instant` | Một thời điểm trên trục thời gian UTC | Bắt đầu/kết thúc phiên, timestamp sự kiện, đặt lịch đã chốt theo thời điểm | Không tự mang múi giờ hiển thị của địa phương |
| `LocalDate` | Ngày theo lịch, chưa gắn múi giờ | Ngày sinh, ngày kế toán, hạn ngày nghiệp vụ | Không nên tùy tiện đổi sang UTC midnight |
| `LocalTime` | Giờ theo đồng hồ, không có ngày/múi giờ | Giờ mở cửa lặp hằng ngày | Cần ngày và zone để suy ra thời điểm thực |
| `LocalDateTime` | Ngày + giờ địa phương, chưa gắn zone/offset | Thông tin người dùng nhập theo đồng hồ địa phương | Có thể không tồn tại hoặc mơ hồ vào lúc đổi DST |
| `ZoneId` | Quy tắc múi giờ theo vùng | Chuyển lịch địa phương thành thời điểm | Quy tắc múi giờ có thể thay đổi theo luật |
| `Duration` | Khoảng thời gian theo số giây/nano | Phiên chạy trong 90 phút | Không đồng nghĩa “một ngày theo lịch” |
| `Period` | Số năm/tháng/ngày theo lịch | Kỳ hạn 1 tháng, gia hạn theo ngày | Độ dài thực trên trục `Instant` không cố định |

**Không nên lưu “09:00 tại Hà Nội” thành một chuỗi UTC mà đánh mất ngữ cảnh lịch địa phương.** Nếu lịch được đặt theo giờ của một địa điểm, cần xác định múi giờ nguồn trước khi đổi sang `Instant`. Với những lịch lặp trong tương lai, có thể phải lưu cả quy tắc lịch địa phương và `ZoneId` để xử lý thay đổi timezone về sau.

### 6.3. Chuyển giờ địa phương sang Instant an toàn

Ở một số khu vực có giờ mùa hè (DST), cùng một `LocalDateTime` có thể xảy ra **hai lần** khi đồng hồ lùi, hoặc **không xảy ra** khi đồng hồ tiến. `LocalDateTime.atZone` có chính sách xử lý mặc định; trong một nghiệp vụ quan trọng, nên chọn rõ cách xử lý.

Ví dụ factory dưới đây **chỉ chấp nhận giờ địa phương có đúng một offset hợp lệ**; các trường hợp mơ hồ hoặc không tồn tại đều bị từ chối để người gọi quyết định:

```java
// example/domain/BookingWindows.java
package example.domain;

import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Objects;

public final class BookingWindows {
    private BookingWindows() {}

    public static BookingWindow fromLocal(
            LocalDateTime start, LocalDateTime end, ZoneId zone) {
        Objects.requireNonNull(zone, "zone");
        return new BookingWindow(
                toUnambiguousInstant(start, zone),
                toUnambiguousInstant(end, zone));
    }

    private static Instant toUnambiguousInstant(
            LocalDateTime local, ZoneId zone) {
        Objects.requireNonNull(local, "local");
        List<ZoneOffset> offsets =
                zone.getRules().getValidOffsets(local);
        if (offsets.size() != 1) {
            throw new IllegalArgumentException(
                    "Giờ địa phương không tồn tại hoặc bị mơ hồ");
        }
        return local.toInstant(offsets.get(0));
    }
}
```

Với hệ thống cho phép người dùng chọn lần xuất hiện thứ nhất hoặc thứ hai của giờ mơ hồ, input model cần có `ZoneOffset` hoặc một lựa chọn tường minh. Việc từ chối như ví dụ chỉ là **một chính sách hợp lệ trong sản phẩm giả định**, không phải đáp án duy nhất cho mọi hệ thống lịch.

### 6.4. Thời gian hợp lệ chưa chắc đặt được lịch

`BookingWindow` bảo vệ điều kiện `start < end` và quy tắc giao nhau giữa **hai giá trị**. Nó không thể tự bảo đảm phòng đang trống, bởi điều đó cần biết những booking khác trong database.

Use case `ReserveRoom` cần đọc các khoảng đã giữ qua port và áp dụng chính sách trùng lịch. Để tránh hai request đồng thời cùng thấy “trống” rồi cùng ghi, persistence adapter/database cần **transaction, locking hoặc ràng buộc thích hợp**. Unit test của VO không thay thế được kiểm thử đồng thời.

## 7. Sử dụng bốn Value Object trong entity và use case

Giả sử hệ thống đặt giao hàng có một entity `DeliveryOrder` với:

- `OrderId` làm danh tính đơn.
- `Money` biểu diễn tổng tiền theo đơn vị tiền cụ thể.
- `ShippingAddress` biểu diễn nơi nhận.
- `BookingWindow` biểu diễn khung giờ giao đã chốt.

### 7.1. Entity bảo vệ các bất biến liên quan

```java
// example/domain/DeliveryOrder.java
package example.domain;

import java.util.Objects;

public final class DeliveryOrder {
    private final OrderId id;
    private final Money total;
    private final ShippingAddress destination;
    private final BookingWindow deliveryWindow;

    public DeliveryOrder(
            OrderId id,
            Money total,
            ShippingAddress destination,
            BookingWindow deliveryWindow) {
        this.id = Objects.requireNonNull(id, "id");
        this.total = Objects.requireNonNull(total, "total");
        this.destination = Objects.requireNonNull(destination, "destination");
        this.deliveryWindow =
                Objects.requireNonNull(deliveryWindow, "deliveryWindow");
        if (total.isNegative()) {
            throw new IllegalArgumentException(
                    "Tổng tiền đơn không được âm");
        }
    }

    public OrderId id() { return id; }
    public Money total() { return total; }
    public ShippingAddress destination() { return destination; }
    public BookingWindow deliveryWindow() { return deliveryWindow; }
}
```

Entity `DeliveryOrder` không phải kiểm tra lại `OrderId` đúng định dạng, địa chỉ có dòng bắt buộc hay `BookingWindow` có thời lượng dương: **các VO đã bảo vệ điều kiện riêng khi được tạo**. Entity chỉ kiểm tra điều kiện ở cấp đơn hàng, ví dụ tổng tiền không âm và các thành phần không thiếu.

VO không xóa bỏ nhu cầu nghiệp vụ cấp cao: phí giao hàng, hạn mức, quyền đặt giờ và khả năng giao đến địa chỉ vẫn có thể cần domain policy/use case riêng.

### 7.2. Application port và use case

```java
// example/application/PlaceDeliveryOrder.java
package example.application;

import example.domain.BookingWindow;
import example.domain.DeliveryOrder;
import example.domain.Money;
import example.domain.OrderId;
import example.domain.ShippingAddress;
import java.util.Objects;

public final class PlaceDeliveryOrder {
    public record Command(
            OrderId id,
            Money total,
            ShippingAddress destination,
            BookingWindow deliveryWindow) {}

    public interface OrderWriter {
        void save(DeliveryOrder order);
    }

    private final OrderWriter writer;

    public PlaceDeliveryOrder(OrderWriter writer) {
        this.writer = Objects.requireNonNull(writer, "writer");
    }

    public OrderId execute(Command command) {
        Objects.requireNonNull(command, "command");
        DeliveryOrder order = new DeliveryOrder(
                command.id(), command.total(),
                command.destination(), command.deliveryWindow());
        writer.save(order);
        return order.id();
    }
}
```

`PlaceDeliveryOrder` điều phối hành động tạo và lưu. **Output port** `OrderWriter` được application định nghĩa để adapter lưu trữ hiện thực; use case không biết PostgreSQL, MongoDB, HTTP hoặc framework. Ví dụ giữ phạm vi đơn giản; ứng dụng thực tế còn phải kiểm tra danh tính khách hàng, quyền đặt hàng, năng lực giao, transaction và lỗi ghi dữ liệu theo yêu cầu.

### 7.3. Adapter chuyển dữ liệu ngoài thành các VO

Một HTTP adapter có thể nhận dữ liệu như sau:

```json
{
  "orderId": "c0d592bb-c842-493d-8684-68df9d60bda1",
  "totalMajor": "250000",
  "currency": "VND",
  "shippingAddress": {
    "line1": "12 Nguyễn Huệ",
    "locality": "TP. Hồ Chí Minh",
    "region": "",
    "postalCode": "",
    "countryCode": "VN"
  },
  "deliveryStartUtc": "2026-12-12T02:00:00Z",
  "deliveryEndUtc": "2026-12-12T03:00:00Z"
}
```

Controller thuộc **web adapter** parse JSON, kiểm tra giới hạn request và chuyển:

```java
// Ví dụ mapping ở adapter, dùng các giá trị đã lấy từ HTTP request.
OrderId id = OrderId.parse(rawOrderId);
Money total = Money.ofMajor(
        rawTotalMajor, java.util.Currency.getInstance(rawCurrency));
ShippingAddress address = new ShippingAddress(
        rawLine1, rawLocality, rawRegion, rawPostalCode, rawCountryCode);
BookingWindow window = new BookingWindow(
        java.time.Instant.parse(rawStartUtc),
        java.time.Instant.parse(rawEndUtc));

var command = new PlaceDeliveryOrder.Command(
        id, total, address, window);
placeDeliveryOrder.execute(command);
```

Đoạn này minh họa mapping tại controller, **không phải tệp biên dịch độc lập**: các biến `raw...` là giá trị do adapter đã đọc và xử lý từ HTTP, còn `placeDeliveryOrder` là use case được cấp qua composition root. Controller cần chuyển lỗi parse/validation thành phản hồi phù hợp và kiểm soát dữ liệu client được phép cung cấp. Trong hệ thống thật, mã đơn có thể phải do server sinh thay vì tin một ID do client tự gửi.

Nếu một hệ thống khác cung cấp tiền ở đơn vị nhỏ nhất, adapter phải dùng `Money.ofMinor` sau khi xác minh quy ước của provider. Nếu JSON dùng giờ địa phương, adapter cần thông tin timezone và chọn chính sách giải quyết giờ mơ hồ trước khi tạo `BookingWindow`. **Không thay đổi VO chỉ vì schema HTTP hoặc database có tên trường khác.**

### 7.4. Sơ đồ vị trí các Value Object trong Clean Architecture

```mermaid
flowchart TB
    subgraph Outer["Adapters / Frameworks & Drivers"]
        H["HTTP Adapter: JSON -> Command"]
        P["Persistence Adapter: rows <-> domain"]
        W["Composition Root"]
    end
    subgraph App["Application / Use Cases"]
        UC["PlaceDeliveryOrder"]
        WR["OrderWriter (port)"]
    end
    subgraph Domain["Domain / Entities"]
        E["DeliveryOrder"]
        VO["Money | ShippingAddress | OrderId | BookingWindow"]
    end
    H --> UC
    UC --> E
    E --> VO
    UC --> WR
    P -.->|"implements"| WR
    P --> E
    W --> UC
    W --> P
```

**Chiều phụ thuộc mã nguồn** hướng từ adapter/use case tới domain. Khi chạy, use case gọi `OrderWriter` và adapter thực hiện ghi dữ liệu ra database; domain không import JDBC/JPA. Những VO được domain sở hữu vẫn có thể xuất hiện trong **hợp đồng application** nếu thực sự cùng ngữ nghĩa nghiệp vụ và không rò rỉ kiểu hạ tầng.

## 8. Persist và trao đổi Value Object qua boundary

Value Object cần được lưu hoặc truyền qua mạng, nhưng **cách mã hóa không phải là định nghĩa nghiệp vụ**.

| VO | Kiểu domain | Biểu diễn storage/API có thể dùng | Điều adapter phải làm rõ |
| --- | --- | --- | --- |
| Money | `Money(minorUnits, currency)` | `amount_minor BIGINT` + `currency CHAR(3)` | Đơn vị nhỏ nhất, mã tiền, giá trị âm, tràn số |
| ShippingAddress | Các thành phần có ngữ nghĩa | Nhiều cột hoặc JSON object | Trường bắt buộc theo sản phẩm, mã quốc gia, dữ liệu cá nhân |
| OrderId | `OrderId(UUID)` | UUID hoặc canonical string | Parse/format, tồn tại, phân quyền đối tượng |
| BookingWindow | Hai `Instant`, khoảng nửa mở | UTC timestamps | Múi giờ nguồn, precision và quy tắc biên |

Ví dụ một persistence adapter đọc dữ liệu tiền:

```java
// JDBC adapter; chỉ là ví dụ mapping, không phải domain code.
long amountMinor = rows.getLong("amount_minor");
if (rows.wasNull()) {
    throw new IllegalStateException("amount_minor bị NULL");
}
String code = rows.getString("currency");
Money amount = Money.ofMinor(
        amountMinor, java.util.Currency.getInstance(code));
```

Adapter phải biết tên cột và cách lưu, còn `Money` không biết `ResultSet`. Khi đổi ORM/schema, code mapping cần đổi; nếu khái niệm tiền vẫn như cũ thì phần tính toán nghiệp vụ có thể được giữ.

### 8.1. Không lộ giá trị nội bộ qua API thiếu chủ đích

`OrderId` và `BookingWindow` có thể là giá trị domain, nhưng public API cần hợp đồng riêng: trường nào công bố, định dạng UTC hay giờ địa phương, versioning ra sao. Đặc biệt, **địa chỉ giao hàng** cần được giảm thiểu khi đưa vào log, event hoặc API dành cho người không có quyền.

Không serialize toàn bộ entity/VO chỉ vì framework làm được. Với API công khai, một output adapter có thể chuyển `Money` thành:

```json
{
  "amountMinor": 250000,
  "currency": "VND"
}
```

Ở client khác, contract có thể yêu cầu chuỗi giá trị chính `"250000"` để tránh vấn đề số lớn trong JavaScript. **Chọn một format có ngữ nghĩa rõ** và duy trì tính tương thích cho người tiêu thụ API.

### 8.2. Validation qua các tầng không phải bản sao y hệt

- **Input adapter:** JSON hợp lệ, field hiện diện, giới hạn kích thước, thời gian parse được.
- **Value Object:** giá trị và các phép toán giữ đúng bất biến của khái niệm.
- **Entity/domain policy:** kết hợp VO để xác định trạng thái hoặc quyết định nghiệp vụ hợp lệ.
- **Use case:** quyền, trình tự, kiểm tra nguồn dữ liệu, giao dịch và tương tác với port.
- **Persistence/provider adapter:** ánh xạ schema, xử lý dữ liệu ngoài sai, version/transaction, contract với nhà cung cấp.

Input adapter có thể từ chối sớm để đưa lỗi dễ hiểu, nhưng **không nên là nơi duy nhất bảo vệ bất biến domain** vì còn nhiều đường vào khác.

## 9. Kiểm thử Value Object bằng JUnit 5

Vì VO không phụ thuộc database, HTTP hay DI container, unit test có thể chạy nhanh và mô tả chính xác ngữ nghĩa.

### 9.1. Kiểm thử Money: tiền tệ, độ chính xác và tràn số

```java
// example/domain/MoneyTest.java
package example.domain;

import java.util.Currency;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MoneyTest {
    private final Currency vnd = Currency.getInstance("VND");
    private final Currency usd = Currency.getInstance("USD");

    @Test
    void addsOnlySameCurrency() {
        Money a = Money.ofMinor(20_000L, vnd);
        Money b = Money.ofMinor(30_000L, vnd);
        assertEquals(Money.ofMinor(50_000L, vnd), a.add(b));
        assertThrows(IllegalArgumentException.class,
                () -> a.add(Money.ofMinor(100L, usd)));
    }

    @Test
    void parsesMajorUnitsWithoutImplicitRounding() {
        assertEquals(1050L,
                Money.ofMajor("10.50", usd).minorUnits());
        assertThrows(ArithmeticException.class,
                () -> Money.ofMajor("10.005", usd));
    }

    @Test
    void refusesOverflow() {
        Money huge = Money.ofMinor(Long.MAX_VALUE, vnd);
        assertThrows(ArithmeticException.class,
                () -> huge.add(Money.ofMinor(1L, vnd)));
    }
}
```

Nên bổ sung test cho JPY (0 chữ số thập phân), số âm khi phù hợp, chia/phân bổ tiền nếu ứng dụng có chính sách đó, và kết quả trên các đồng tiền provider hỗ trợ. Phương thức `Currency.getDefaultFractionDigits` không thay thế việc xác thực quy ước tiền tệ của từng API thanh toán.

### 9.2. Kiểm thử ShippingAddress và OrderId

```java
// example/domain/AddressAndIdTest.java
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class AddressAndIdTest {
    @Test
    void normalizesBasicAddressFields() {
        var address = new ShippingAddress(
                " 12 Nguyễn Huệ ", "TP. Hồ Chí Minh", null, "", "vn");
        assertEquals("12 Nguyễn Huệ", address.line1());
        assertEquals("VN", address.countryCode());
        assertEquals("", address.postalCode());
    }

    @Test
    void rejectsMissingAddressLine() {
        assertThrows(IllegalArgumentException.class,
                () -> new ShippingAddress(
                        " ", "Hà Nội", "", "", "VN"));
    }

    @Test
    void comparesIdsByTheirValues() {
        String raw = "c0d592bb-c842-493d-8684-68df9d60bda1";
        assertEquals(OrderId.parse(raw), OrderId.parse(raw));
        assertThrows(IllegalArgumentException.class,
                () -> OrderId.parse("order-1"));
    }
}
```

Khi sản phẩm mở rộng nhiều quốc gia, cần test những cấu trúc địa chỉ khác nhau và phân biệt **điều kiện bắt buộc của sản phẩm** với quy tắc địa chỉ/bưu chính thuộc đối tác.

### 9.3. Kiểm thử BookingWindow và các ranh giới thời gian

```java
// example/domain/BookingWindowTest.java
package example.domain;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BookingWindowTest {
    @Test
    void adjacentWindowsDoNotOverlap() {
        BookingWindow a = new BookingWindow(
                Instant.parse("2026-12-12T09:00:00Z"),
                Instant.parse("2026-12-12T10:00:00Z"));
        BookingWindow b = new BookingWindow(
                Instant.parse("2026-12-12T10:00:00Z"),
                Instant.parse("2026-12-12T11:00:00Z"));
        assertFalse(a.overlaps(b));
        assertFalse(b.overlaps(a));
        assertFalse(a.contains(Instant.parse("2026-12-12T10:00:00Z")));
    }

    @Test
    void overlappingWindowsAreDetected() {
        BookingWindow a = new BookingWindow(
                Instant.parse("2026-12-12T09:00:00Z"),
                Instant.parse("2026-12-12T10:00:00Z"));
        BookingWindow b = new BookingWindow(
                Instant.parse("2026-12-12T09:30:00Z"),
                Instant.parse("2026-12-12T10:30:00Z"));
        assertTrue(a.overlaps(b));
    }

    @Test
    void rejectsEmptyOrReversedWindow() {
        Instant at = Instant.parse("2026-12-12T09:00:00Z");
        assertThrows(IllegalArgumentException.class,
                () -> new BookingWindow(at, at));
    }
}
```

Để kiểm thử ứng dụng dùng múi giờ, bổ sung trường hợp giờ **không tồn tại** và giờ **mơ hồ** theo `ZoneId` có DST, đồng thời test khi hệ thống chuyển đổi từ lịch địa phương sang thời điểm UTC. Nếu nghiệp vụ đặt theo ngày, cần test `LocalDate` và quy tắc ngày, thay vì bắt mọi dữ liệu đi qua `Instant`.

### 9.4. Unit test không thay thế kiểm thử adapter và concurrency

Các test VO chứng minh bất biến của **một giá trị**. Chúng không chứng minh:

- Adapter PostgreSQL ánh xạ đúng mã tiền, độ chính xác timestamp hay trường địa chỉ.
- Controller từ chối payload sai và không vô tình công bố dữ liệu nhạy cảm.
- Hệ thống có hai request đặt cùng slot không bị race condition.
- Tỷ giá bên ngoài có đúng đơn vị, thời điểm hiệu lực hoặc giao dịch thất bại an toàn.

Vì vậy vẫn cần **integration test**, **contract test** và cơ chế giao dịch/đồng thời phù hợp theo ranh giới. Clean Architecture giúp chọn đúng loại test cho đúng trách nhiệm.

## 10. Những lỗi thiết kế thường gặp

### 10.1. Dùng primitive ở mọi nơi rồi phân biệt bằng tên biến

```java
void create(String orderId, String customerId,
            long price, long startEpoch, long endEpoch);
```

Đặt tên tốt giúp đọc code nhưng compiler vẫn không ngăn đổi chỗ ID hoặc nhầm `startEpoch` là giây với millisecond. Dùng `OrderId`, `CustomerId`, `Money` và `BookingWindow` khi các khái niệm có rủi ro nhầm lẫn cao.

### 10.2. VO mutable hoặc public field

Một `Money` có `setAmount()` có thể đổi giá trị sau khi được đưa vào entity, khiến bất biến kiểm tra trước đó không còn đúng. Với VO, dùng immutable fields/record và trả object mới từ phép tính.

### 10.3. Đưa I/O và framework vào VO

`ShippingAddress.geocodeViaHttp()` hoặc `Money.convertUsingRemoteRates()` kéo API/SDK vào domain. Để use case lấy dữ liệu qua port, rồi cung cấp giá trị đầu vào cho chính sách domain.

### 10.4. Chuẩn hóa quá tay làm mất ngữ nghĩa

Tự xóa dấu tiếng Việt trong tên đường, viết hoa toàn bộ địa chỉ hoặc loại bỏ ký tự trong mã sản phẩm có thể phá dữ liệu hợp lệ. Chuẩn hóa cần có **quy tắc miền nghiệp vụ**: trim khoảng trắng và chuẩn mã quốc gia có thể phù hợp; gộp hai địa chỉ khác nhau thành một cần bằng chứng và logic riêng.

### 10.5. “Equals theo giá trị” bị hiểu thành “bằng nhau ngoài đời”

Hai `ShippingAddress` có cùng field không chứng minh hai người nhận là một. Hai giá trị `Money(1000, VND)` bằng nhau không có nghĩa cùng một giao dịch. Hai `BookingWindow` có cùng thời điểm không có nghĩa cùng một lần đặt. **Danh tính và quan hệ nghiệp vụ thuộc entity**, không do VO tự đoán.

### 10.6. Đồng nhất “tiền” với một số decimal tùy ý

`BigDecimal` giải quyết sai số biểu diễn số thập phân nhưng không tự bảo đảm cùng tiền tệ, scale hợp lệ, phép chia phân bổ hay chính sách làm tròn. Những ràng buộc này cần có **VO và chính sách** được thiết kế rõ.

### 10.7. Đồng nhất mọi thời gian với UTC timestamp

`Instant` phù hợp cho thời điểm trên trục thời gian, nhưng một ngày sinh hoặc “mở cửa lúc 09:00 mỗi thứ Hai ở Hà Nội” có ngữ nghĩa **lịch địa phương**. Đổi hết thành UTC mà không lưu `ZoneId`/quy tắc lịch cần thiết có thể làm mất ý nghĩa nghiệp vụ.

## 11. Khi nào nên tạo Value Object?

Hãy cân nhắc một VO khi ít nhất một trong các dấu hiệu sau xuất hiện:

- Một primitive lặp lại khắp code với **ý nghĩa nghiệp vụ cần kiểm soát**.
- Có bất biến, phép tính hoặc quy tắc so sánh gắn tự nhiên với một giá trị.
- Các loại ID cùng là chuỗi hoặc UUID và dễ bị truyền nhầm.
- Dữ liệu đi qua nhiều adapter có đơn vị/định dạng khác nhau.
- Khi thấy code kiểu `if (amount < 0)`, `parseDate(...)`, `normalizeCountry(...)` lặp lại ở nhiều use case.
- Cần viết test riêng cho phép toán hoặc trường hợp biên của giá trị.

Ngược lại, không nhất thiết tạo một class cho mọi `boolean` hoặc `int`. Nếu một tham số chỉ có ý nghĩa cục bộ, đơn giản và không có quy tắc riêng, kiểu nguyên thủy có thể đủ. **Mục tiêu là giảm nhập nhằng và bảo vệ nghiệp vụ**, không phải tối đa hóa số lượng file.

### Hướng refactor thực tế

1. Chọn một giá trị dễ sai nhất, chẳng hạn giá tiền đang dùng `double` hoặc thời gian đang dùng `String`.
2. Viết rõ đơn vị, điều kiện hợp lệ, phép toán và ý nghĩa bằng nhau.
3. Tạo VO bất biến và test cho các trường hợp biên.
4. Thay dần chữ ký domain/use case đang dùng primitive bằng VO.
5. Đặt mapping từ HTTP/SQL/SDK ở adapter; không cho các kiểu framework len vào domain.
6. Tập trung sửa lỗi tại nguồn dữ liệu và integration test thay vì cố “ép” mọi dữ liệu bên ngoài vào VO.
7. Kiểm tra Dependency Rule và chạy test nghiệp vụ để xác nhận hành vi vẫn đúng.

## 12. Bài tập tự đánh giá

### Bài tập A: Thiết kế Money đúng đơn vị

Provider A gửi `amount = 2500` với `currency = USD` và quy ước cents; provider B gửi `amount = "25.00"` với `currency = USD` và quy ước dollar.

**Yêu cầu:** Viết hàm mapping ở từng adapter để cả hai tạo cùng một `Money`. Giải thích vì sao không thể đơn giản truyền một `long` sang domain.

*Gợi ý:* A chuyển qua `Money.ofMinor(2500, USD)`, B qua `Money.ofMajor("25.00", USD)`. Trước khi mapping phải xác nhận tài liệu của provider về đơn vị và khả năng làm tròn.

### Bài tập B: Địa chỉ giao hàng quốc tế

Một form yêu cầu mã ZIP của mọi quốc gia, nhưng khách từ một khu vực không có mã bưu chính không thể hoàn thành checkout.

**Yêu cầu:** Phân biệt validation thuộc VO, validation theo quốc gia thuộc policy/use case và validation của web form. Đề xuất những field bắt buộc nào nên được xem xét lại.

*Gợi ý:* `postalCode` không nên mặc định bắt buộc toàn cầu. Cần danh mục/quy tắc theo quốc gia và hãng vận chuyển; VO giữ hợp đồng tối thiểu hoặc có policy riêng nếu miền nghiệp vụ yêu cầu.

### Bài tập C: Định danh cùng kiểu lưu trữ

Một use case nhận `UUID orderId` và `UUID customerId`. Dev vô tình đảo thứ tự khi gọi repository, kiểm thử không phát hiện vì cả hai ID đều là UUID hợp lệ.

**Yêu cầu:** Đổi chữ ký sang `OrderId` và `CustomerId`; chỉ ra những lỗi còn phải phát hiện bằng kiểm tra phân quyền và test tích hợp.

*Gợi ý:* Kiểu mạnh giúp ngăn truyền nhầm loại ID, không bảo đảm người gọi được phép truy cập đơn cụ thể.

### Bài tập D: Lịch chạm biên và DST

Lịch A là `[09:00,10:00)`, lịch B là `[10:00,11:00)`, lịch C là `[09:59,10:30)` trong cùng một ngày và múi giờ đã xác định.

**Yêu cầu:** Xác định cặp nào giao nhau theo quy ước nửa mở. Sau đó giải thích vì sao việc nhập 01:30 tại một ngày chuyển DST có thể cần thêm lựa chọn offset.

*Gợi ý:* A và B không giao; A với C giao; B với C giao. Khi đồng hồ lùi, giờ 01:30 có thể xuất hiện hai lần với hai offset khác nhau ở một số múi giờ.

### Bài tập E: Ranh giới Clean Architecture

Một class `Money` trong domain import `javax.persistence.Column` và gọi HTTP API tỷ giá trong method `convert()`. Controller trả thẳng entity `DeliveryOrder` dưới dạng JSON.

**Yêu cầu:** Vẽ lại trách nhiệm của domain, application, persistence adapter, HTTP adapter, rate provider adapter và composition root.

*Gợi ý:* `Money` là giá trị thuần với phép toán; application gọi `ExchangeRateProvider` qua port; adapter lấy tỷ giá và map vào domain policy; persistence adapter lo cột SQL; HTTP adapter xuất response DTO có chủ đích; composition root cấp hiện thực cụ thể.

## 13. Ghi nhớ

**Value Object biến dữ liệu rời rạc thành giá trị nghiệp vụ có kiểu, bất biến và hành vi rõ ràng.** `Money` quản lý số tiền cùng tiền tệ; `ShippingAddress` bảo vệ cấu trúc địa chỉ trong phạm vi sản phẩm; `OrderId` tách loại định danh; `BookingWindow` xác lập ranh giới và phép toán thời gian.

Trong Clean Architecture, **entity sử dụng các VO để bảo vệ bất biến cấp nghiệp vụ**, **use case điều phối hành động và lấy dữ liệu bên ngoài qua port**, còn **adapter chuyển đổi định dạng HTTP, persistence và SDK**. Thiết kế đúng quyền sở hữu, đơn vị và ngữ nghĩa cho từng VO giúp giảm sai sót và thu hẹp phạm vi thay đổi khi giao diện, cơ sở dữ liệu hoặc framework được thay thế.
