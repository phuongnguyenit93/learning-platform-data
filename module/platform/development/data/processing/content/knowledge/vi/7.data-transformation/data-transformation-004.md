# Gộp các trường để tạo thuộc tính dẫn xuất

## 1. Thuộc tính dẫn xuất là gì và tại sao cần gộp trường?

Trong một pipeline **DATA_PROCESSING**, dữ liệu đầu vào thường chứa các trường đơn lẻ nhưng bước lọc, join, gom nhóm hoặc tổng hợp lại cần một giá trị được **tính từ nhiều trường**. Giá trị đó được gọi là **thuộc tính dẫn xuất** (*derived attribute*).

Ví dụ một bản ghi đơn hàng có `quantity`, `unitPrice`, `discount` và `shippingFee`. Bước tính doanh thu phải kết hợp chúng thành `payableAmount`. Một bản ghi khác có `countryCode` và `city` có thể tạo khóa khu vực để nhóm. `givenName` và `familyName` có thể tạo `displayName`, nhưng quy tắc ghép phải phù hợp ngôn ngữ và không được tự suy ra danh tính.

**Gộp trường** có thể là ghép chuỗi, áp dụng công thức số học, dựng một đối tượng khóa gồm nhiều phần, ánh xạ có điều kiện, hoặc kết hợp dữ liệu sau join. Không phải mọi kết quả gộp đều là một chuỗi duy nhất.

Ví dụ:

| Các trường nguồn | Thuộc tính dẫn xuất | Quy tắc minh họa | Mục đích |
| --- | --- | --- | --- |
| `familyName`, `givenName` | `displayName` | Ghép theo thứ tự đã công bố và xử lý trường trống | Hiển thị, xuất báo cáo |
| `countryCode`, `city` | `regionKey` | Tạo khóa có cấu trúc gồm hai thành phần | Group/join theo khu vực |
| `unitPrice`, `quantity`, `discount`, `shippingFee` | `payableAmount` | `unitPrice × quantity − discount + shippingFee` | Tổng hợp tiền |
| `eventTime`, `businessTimezone` | `businessDate` | Chuyển sang múi giờ kinh doanh rồi lấy ngày | Báo cáo theo ngày |
| `customerType`, `payableAmount` | `segment` | Áp dụng quy tắc phân nhóm có phiên bản | Lọc và thống kê |
| `orderId`, `lineNumber` | `orderLineKey` | Tạo khóa hai phần không mơ hồ | Khử trùng lặp, upsert |

Bài này tập trung vào **cách thiết kế và thực hiện phép gộp trường** với Java Collections và Stream API, đồng thời xem xét kết quả trong batch, streaming và xử lý phân tán. Các phép tính đúng về cú pháp có thể vẫn tạo số liệu sai nếu bỏ qua đơn vị, ranh giới giao dịch, giá trị thiếu hoặc phiên bản quy tắc.

### 1.1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xác định trường đầu vào, công thức và kiểu dữ liệu đầu ra của một thuộc tính dẫn xuất.
2. Gộp chuỗi và tạo khóa nhiều thành phần mà không gây nhập nhằng hoặc mất ý nghĩa.
3. Tính số tiền dẫn xuất chính xác bằng `BigDecimal`, kiểm soát làm tròn và đơn vị.
4. Dẫn xuất thuộc tính theo thời gian, điều kiện và dữ liệu tham chiếu có phiên bản.
5. Viết hàm `map` từ bản ghi nguồn sang bản ghi mới bằng Java, rồi `filter`, `groupingBy` và tổng hợp trên thuộc tính đã tạo.
6. Kiểm thử các ca biên, khử trùng lặp, dữ liệu đến muộn và khả năng chạy lại khi công thức thay đổi.

## 2. Xác định hợp đồng cho từng thuộc tính dẫn xuất

Không nên bắt đầu từ phép nối chuỗi hoặc phép cộng. Trước tiên hãy ghi rõ **hợp đồng của kết quả**: đầu vào nào được dùng, quy tắc nào áp dụng, lỗi được xử lý thế nào và cách chứng minh kết quả đúng.

| Thành phần hợp đồng | Cần xác định | Ví dụ |
| --- | --- | --- |
| Danh sách đầu vào | Trường nào, tên và phiên bản schema nào | `quantity`, `unitPrice`, `discount`, `shippingFee` |
| Miền giá trị | Null, số âm, giới hạn, Unicode, timezone, currency | `quantity > 0`, tiền không âm |
| Quy tắc tính | Biểu thức, thứ tự thao tác, ranh giới dữ liệu | Phí giao hàng tính **một lần cho mỗi đơn** |
| Kiểu đầu ra | Chuỗi, số, ngày, enum hay record có cấu trúc | `BigDecimal`, `RegionKey`, `YearMonth` |
| Đơn vị và độ chính xác | Tiền tệ, số chữ số thập phân, đơn vị thời gian | USD với 2 chữ số sau dấu thập phân |
| Chính sách lỗi | Từ chối, cách ly, để trống hoặc sử dụng giá trị thay thế hợp lệ | Không tính `null` discount thành 0 nếu chưa được xác nhận |
| Tính ổn định | Phụ thuộc thời gian hiện tại, locale hoặc dữ liệu bên ngoài không? | Cố định múi giờ báo cáo, chính sách chuẩn hóa |
| Truy vết | Có cần giữ raw value và phiên bản công thức? | `transformationVersion = 1` |

Một thuộc tính dẫn xuất tốt phải **xác định được từ hợp đồng**. Cùng một bản ghi đầu vào và cùng một phiên bản quy tắc nên tạo cùng đầu ra, kể cả khi chạy lại trên node khác.

### 2.1. Phân biệt ba lớp biến đổi

- **Chuẩn hóa** (*normalization*): chuyển một trường về cách biểu diễn nhất quán, ví dụ chuẩn hóa mã tiền hoặc Unicode NFC.
- **Dẫn xuất** (*derivation*): kết hợp một hoặc nhiều trường thành giá trị mới, ví dụ `lineSubtotal = quantity × unitPrice`.
- **Bổ sung từ nguồn ngoài** (*enrichment*): ghép với bảng tỷ giá, hồ sơ khách hàng hoặc danh mục sản phẩm để có thêm thông tin rồi dẫn xuất kết quả.

Ba lớp có thể nối tiếp nhau. Đặc biệt, nếu `customerId` ở hai nguồn khác nhau về cách biểu diễn, cần chuẩn hóa khóa ở cả hai phía **trước** khi join; nếu tỷ giá phụ thuộc ngày giao dịch thì phải xác định bản ghi tỷ giá hiệu lực tại thời điểm nào.

~~~mermaid
flowchart LR
    A["Bản ghi nguồn"] --> B["Parse + kiểm tra schema"]
    B --> C["Chuẩn hóa đầu vào"]
    C --> D["Dẫn xuất thuộc tính"]
    D --> E["Kiểm tra kết quả"]
    E -->|Hợp lệ| F["Filter / join / group / aggregate"]
    E -->|Lỗi| G["Quarantine + metric"]
    F --> H["Sink + đối soát"]
~~~

## 3. Gộp nhiều trường văn bản

Nối chuỗi thích hợp cho **tên hiển thị**, **nhãn báo cáo** hoặc **địa chỉ trình bày**. Tuy nhiên, ghép chuỗi không đủ để định nghĩa một **định danh nghiệp vụ**.

### 3.1. Tạo tên hiển thị có quy tắc rõ ràng

Ví dụ nếu hợp đồng ghi tên tiếng Việt theo thứ tự `familyName` rồi `givenName`, tên hiển thị có thể được tạo như sau:

~~~java
import java.text.Normalizer;
import java.util.Objects;

public class DisplayNameExample {
    static String requiredPart(String value, String field) {
        Objects.requireNonNull(value, field + " must not be null");
        String cleaned = Normalizer.normalize(
                value.strip(), Normalizer.Form.NFC);
        if (cleaned.isBlank()) {
            throw new IllegalArgumentException("Empty " + field);
        }
        return cleaned;
    }

    static String displayName(String familyName, String givenName) {
        return requiredPart(familyName, "familyName")
                + " " + requiredPart(givenName, "givenName");
    }

    public static void main(String[] args) {
        System.out.println(displayName("Nguyễn", "An")); // Nguyễn An
    }
}
~~~

Chính sách của ví dụ là **cả hai trường bắt buộc**, loại khoảng trắng đầu/cuối theo `strip()`, chuẩn hóa NFC rồi ghép với dấu cách. Đây là quy tắc minh họa; nếu dữ liệu đầu vào cho phép họ hoặc tên thiếu, phải công bố một chính sách riêng thay vì âm thầm in `null` hoặc tạo tên trống.

Lưu ý:

- Không dùng `firstName + " " + lastName` một cách máy móc khi dữ liệu có nhiều quy ước tên theo ngôn ngữ.
- `strip()` không xóa tất cả ký tự trông giống khoảng trắng, đặc biệt một số non-breaking space; nếu cần chuẩn hóa whitespace, hãy viết quy tắc rõ ràng.
- NFC giữ nguyên dấu tiếng Việt ở mức ngữ nghĩa. Không bỏ dấu để tạo `displayName` chỉ vì muốn tăng khả năng tìm kiếm.
- Tên hiển thị **không phải khóa duy nhất**: nhiều người có thể cùng tên hoặc một người đổi tên theo thời gian.
- Giữ trường nguồn để có thể tạo lại tên sau khi thay đổi chính sách hiển thị.

### 3.2. Ghép địa chỉ và xử lý phần tùy chọn

Với `street`, `ward`, `city`, `country`, cách ghép `street + ", " + ward + ", " + city` có thể tạo chuỗi `"null, ..."` hoặc `", , ..."` khi một trường vắng mặt.

Nếu hợp đồng cho phép một số trường thiếu, hãy tạo nguồn duyệt chấp nhận phần tử `null`, rồi lọc các phần thiếu trước khi nối. `List.of(...)` không thích hợp ở đây vì nó không chấp nhận phần tử `null`:

~~~java
import java.util.Arrays;
import java.util.Objects;
import java.util.stream.Collectors;

static String displayAddress(
        String street, String ward, String city, String country) {
    return Arrays.stream(new String[]{street, ward, city, country})
        .filter(Objects::nonNull)
        .map(String::strip)
        .filter(s -> !s.isEmpty())
        .collect(Collectors.joining(", "));
}
~~~

Đối với **địa chỉ gửi hàng**, bỏ qua một thành phần bắt buộc như `country` có thể tạo địa chỉ không hợp lệ. Vì vậy, chỉ bỏ qua phần tùy chọn khi hợp đồng cho phép, và kiểm tra các trường bắt buộc trước khi gộp. Địa chỉ hiển thị vẫn chỉ là dữ liệu trình bày; các bước địa chỉ địa lý chính xác cần mô hình có cấu trúc.

## 4. Tạo khóa tổ hợp cho join, group và khử trùng lặp

Khi nhiều trường cùng định danh một thực thể hoặc một nhóm, hãy ưu tiên **khóa có cấu trúc** thay vì chuỗi nối đơn giản.

Ví dụ:

- Một dòng đơn hàng được định danh bằng **(`orderId`, `lineNumber`)**.
- Một nhóm tổng hợp vùng được định danh bằng **(`countryCode`, `city`)**.
- Một báo cáo doanh thu tháng được định danh bằng **(`yearMonth`, `region`, `currency`)**.

### 4.1. Vì sao nối trực tiếp nguy hiểm?

Nếu dùng `country + city`:

- `("VN", "HANOI")` thành `"VNHANOI"`.
- `("VNH", "ANOI")` cũng thành `"VNHANOI"`.

Nếu dùng dấu phân cách `"|"` mà một trường có thể chứa chính ký tự đó, khóa vẫn có thể nhập nhằng. Nếu thực sự cần mã hóa khóa thành chuỗi để truyền qua API hoặc partition, phải định nghĩa **encoding không mơ hồ** như độ dài tiền tố hoặc định dạng có escape rõ ràng. Không được phụ thuộc vào cách hiển thị `toString()` của đối tượng.

### 4.2. Dùng record làm khóa trong Java

~~~java
import java.util.Map;
import java.util.stream.Collectors;
import java.util.List;

record RegionKey(String countryCode, String city) {}
record OrderRow(String orderId, RegionKey region) {}

List<OrderRow> rows = List.of(
    new OrderRow("o-1", new RegionKey("VN", "Hà Nội")),
    new OrderRow("o-2", new RegionKey("VN", "Hà Nội")),
    new OrderRow("o-3", new RegionKey("VN", "Huế"))
);

Map<RegionKey, Long> countByRegion = rows.stream()
    .collect(Collectors.groupingBy(
        OrderRow::region, Collectors.counting()
    ));
// RegionKey("VN", "Hà Nội") -> 2, RegionKey("VN", "Huế") -> 1
~~~

`record` cung cấp `equals()` và `hashCode()` dựa trên các thành phần, nên phù hợp cho `Map` và `groupingBy` khi các trường thành phần có ngữ nghĩa bình đẳng rõ ràng. Nhưng `RegionKey("vn", "Hà Nội")` và `RegionKey("VN", "Hà Nội")` vẫn khác nhau; cần chuẩn hóa từng thành phần **trước khi tạo khóa**.

Ngoài ra, địa danh có thể đổi tên hoặc tồn tại tên trùng giữa các vùng. Khi có mã địa lý chuẩn từ nguồn đáng tin cậy, nên sử dụng mã đó làm khóa thay vì chỉ dùng tên thành phố.

### 4.3. Khóa tổ hợp và nghiệp vụ cập nhật

Nếu một đơn hàng có thể sửa `lineNumber` hoặc chuyển `customerId`, hãy xác định rõ khóa nào là **định danh bền vững** và thuộc tính nào là **dữ liệu có thể thay đổi**. Không nên đưa các trường thường xuyên thay đổi vào khóa idempotency nếu việc thay đổi sẽ tạo ra thực thể giả mới.

Đối với dữ liệu nhạy cảm, không nên ghép trực tiếp email, số điện thoại hoặc thông tin cá nhân vào partition key, log hay tên tệp nếu không có lý do và biện pháp bảo vệ phù hợp.

## 5. Dẫn xuất giá trị số: tiền, số lượng, tỷ lệ

Gộp trường bằng số học cần xác định rõ **đơn vị**, **thứ tự áp dụng**, **độ chính xác**, **ngưỡng hợp lệ** và **phạm vi của từng khoản phí**.

Giả sử **mỗi bản ghi đại diện cho một đơn hàng chỉ có một loại mặt hàng**, phí giao hàng và giảm giá là **mức tổng cho đơn**, chưa tính thuế, chỉ hỗ trợ **USD** với 2 chữ số thập phân.

Công thức là:

\[
\operatorname{subtotal} = \operatorname{unitPrice} \times \operatorname{quantity}
\]

\[
\operatorname{payableAmount}
= \operatorname{subtotal} - \operatorname{discount} + \operatorname{shippingFee}
\]

Ví dụ: `unitPrice = 19.90 USD`, `quantity = 2`, `discount = 4.80 USD`, `shippingFee = 2.50 USD` thì `payableAmount = 37.50 USD`.

Nếu đầu vào là **nhiều dòng trong cùng một đơn**, phí giao hàng thuộc cấp đơn hàng; cộng phí vào mỗi dòng sẽ **đếm phí nhiều lần**. Khi đó cần tổng hợp các dòng theo đơn trước, rồi chỉ cộng phí ở cấp đơn.

### 5.1. Tại sao dùng BigDecimal?

Các kiểu dấu phẩy động nhị phân như `float` hoặc `double` không biểu diễn chính xác được mọi giá trị thập phân, nên phù hợp cho nhiều phép tính khoa học nhưng dễ gây sai lệch khi xử lý tiền.

~~~java
import java.math.BigDecimal;

BigDecimal price = new BigDecimal("19.90");
BigDecimal quantity = BigDecimal.valueOf(2);
BigDecimal subtotal = price.multiply(quantity); // 39.80
~~~

Để tạo `BigDecimal` từ dữ liệu thập phân trong JSON hoặc CSV, nên nhận chuỗi chính xác hoặc kiểu decimal được parser hỗ trợ. Tránh `new BigDecimal(0.1)` nếu muốn biểu diễn chính xác giá trị thập phân 0.1; dùng `new BigDecimal("0.1")`.

`BigDecimal.equals()` có xét **scale**: `new BigDecimal("1.0")` và `new BigDecimal("1.00")` có thể `equals() == false`, dù `compareTo() == 0`. Khi cần so sánh **giá trị tiền**, dùng `compareTo()` hoặc chuẩn hóa scale theo hợp đồng. Nếu dùng `BigDecimal` làm khóa `HashMap`, cần đặc biệt lưu ý khác biệt này.

### 5.2. Chính sách làm tròn

Không có một quy tắc làm tròn dùng đúng cho mọi trường hợp. Nên ghi rõ:

- Đơn vị tiền tệ và số chữ số phần thập phân hợp lệ.
- Thời điểm làm tròn: mỗi dòng, mỗi khoản thuế, từng hóa đơn hay tổng cuối.
- Chế độ làm tròn như `HALF_UP`, `HALF_EVEN` hoặc `UNNECESSARY`.
- Cách xử lý hoàn tiền, số âm, mã giảm giá và phí giao hàng.

Ví dụ dùng `RoundingMode.UNNECESSARY` trong mã bên dưới để **từ chối** dữ liệu không đạt hợp đồng 2 chữ số thập phân, thay vì tự làm tròn và che lỗi. Trong hệ thống hỗ trợ nhiều loại tiền, quy tắc scale cần theo currency, không cố định 2.

## 6. Ví dụ Java hoàn chỉnh: nhiều trường thành OrderDerived

Ví dụ sau dùng **Java 17+** và mô hình một bản ghi cho một đơn hàng như đã nêu. Đầu vào gồm người mua, khu vực, thời điểm và các khoản tiền; kết quả dẫn xuất gồm tên hiển thị, khóa khu vực, tháng theo UTC, thành tiền và số phải trả.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.Normalizer;
import java.time.Instant;
import java.time.YearMonth;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class DerivedOrderExample {

    record OrderRow(
            String orderId,
            String customerId,
            String familyName,
            String givenName,
            String countryCode,
            String city,
            int quantity,
            BigDecimal unitPrice,
            BigDecimal discount,
            BigDecimal shippingFee,
            String currency,
            Instant orderedAt) {}

    record RegionKey(String countryCode, String city) {}

    record MonthRegionCurrency(
            YearMonth monthUtc, RegionKey region, String currency) {}

    record DerivedOrder(
            String orderId,
            String customerId,
            String displayName,
            RegionKey region,
            YearMonth monthUtc,
            BigDecimal subtotal,
            BigDecimal payableAmount,
            String currency) {}

    static String requiredText(String raw, String field) {
        Objects.requireNonNull(raw, field + " must not be null");
        String value = Normalizer.normalize(
            raw.strip(), Normalizer.Form.NFC);
        if (value.isEmpty()) {
            throw new IllegalArgumentException("Empty " + field);
        }
        return value;
    }

    static BigDecimal money(BigDecimal value, String field) {
        Objects.requireNonNull(value, field + " must not be null");
        if (value.signum() < 0) {
            throw new IllegalArgumentException("Negative " + field);
        }
        // Hợp đồng ví dụ: số tiền USD có tối đa 2 chữ số thập phân.
        return value.setScale(2, RoundingMode.UNNECESSARY);
    }

    static DerivedOrder derive(OrderRow row) {
        Objects.requireNonNull(row, "row");
        String orderId = requiredText(row.orderId(), "orderId");
        String customerId = requiredText(row.customerId(), "customerId");
        String country = requiredText(row.countryCode(), "countryCode");
        String city = requiredText(row.city(), "city");
        String currency = requiredText(row.currency(), "currency");

        // Ví dụ chấp nhận đúng mã USD; không tính gộp nhiều tiền tệ.
        if (!"USD".equals(currency)) {
            throw new IllegalArgumentException("Expected USD");
        }
        if (!country.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException("Invalid countryCode");
        }
        if (row.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        BigDecimal unitPrice = money(row.unitPrice(), "unitPrice");
        BigDecimal discount = money(row.discount(), "discount");
        BigDecimal shippingFee = money(row.shippingFee(), "shippingFee");

        BigDecimal subtotal =
            unitPrice.multiply(BigDecimal.valueOf(row.quantity()));
        if (discount.compareTo(subtotal) > 0) {
            throw new IllegalArgumentException("Discount exceeds subtotal");
        }
        BigDecimal payable = subtotal.subtract(discount).add(shippingFee);

        Instant orderedAt = Objects.requireNonNull(
            row.orderedAt(), "orderedAt");
        YearMonth monthUtc =
            YearMonth.from(orderedAt.atZone(ZoneOffset.UTC));

        String displayName =
            requiredText(row.familyName(), "familyName") + " "
            + requiredText(row.givenName(), "givenName");

        return new DerivedOrder(
            orderId, customerId, displayName,
            new RegionKey(country, city),
            monthUtc, subtotal, payable, currency
        );
    }

    static Map<MonthRegionCurrency, BigDecimal> revenue(
            List<OrderRow> rows) {
        return rows.stream()
            .map(DerivedOrderExample::derive)
            .collect(Collectors.groupingBy(
                d -> new MonthRegionCurrency(
                    d.monthUtc(), d.region(), d.currency()),
                Collectors.reducing(
                    BigDecimal.ZERO,
                    DerivedOrder::payableAmount,
                    BigDecimal::add
                )
            ));
    }

    public static void main(String[] args) {
        List<OrderRow> rows = List.of(
            new OrderRow(
                "o-1", "c-1", "Nguyễn", "An", "VN", "Hà Nội", 2,
                new BigDecimal("19.90"), new BigDecimal("4.80"),
                new BigDecimal("2.50"), "USD",
                Instant.parse("2026-11-25T09:00:00Z")
            ),
            new OrderRow(
                "o-2", "c-2", "Trần", "Bình", "VN", "Hà Nội", 3,
                new BigDecimal("5.00"), new BigDecimal("0.00"),
                new BigDecimal("1.00"), "USD",
                Instant.parse("2026-11-26T09:00:00Z")
            )
        );

        DerivedOrder first = derive(rows.get(0));
        System.out.println(first.displayName());  // Nguyễn An
        System.out.println(first.subtotal());     // 39.80
        System.out.println(first.payableAmount()); // 37.50

        System.out.println(revenue(rows));
        // Một khóa (2026-11, VN/Hà Nội, USD) có tổng 53.50.
    }
}
~~~

Trong đoạn mã:

1. **`OrderRow`** chỉ biểu diễn đầu vào; **`DerivedOrder`** biểu diễn các giá trị đã tính và đã kiểm tra.
2. **`requiredText`** thực hiện chính sách xử lý chuỗi của ví dụ; các mã định danh thực tế chỉ nên chuẩn hóa Unicode/whitespace khi hợp đồng nguồn cho phép.
3. **`money`** chặn số âm, null và tiền có nhiều hơn 2 chữ số thập phân cần làm tròn. `discount <= subtotal` bảo đảm không sinh số tiền hàng âm.
4. **`YearMonth`** được tạo từ `Instant` trong UTC; báo cáo theo múi giờ kinh doanh phải dùng timezone đã công bố thay vì UTC.
5. **`RegionKey`** là khóa có cấu trúc; `MonthRegionCurrency` kết hợp thời gian, khu vực và tiền tệ để gom nhóm.
6. **`Stream.map`** áp dụng phép dẫn xuất cho từng bản ghi; **`groupingBy`** và **`reducing`** tổng hợp trên các giá trị đã chuẩn hóa.
7. Kết quả **37.50 + 16.00 = 53.50 USD** có thể đối soát trực tiếp với dữ liệu ví dụ.

Mã dùng `Map` có thứ tự duyệt khóa không được bảo đảm. Không lấy thứ tự in kết quả map làm cam kết sắp xếp báo cáo.

### 6.1. Một phép map nên trả về giá trị rõ ràng

Hàm dẫn xuất ưu tiên kiểu **pure function**: không sửa đối tượng đầu vào, không sử dụng biến toàn cục có thể thay đổi và không đọc đồng hồ hệ thống nếu không được chỉ định.

~~~java
List<DerivedOrder> derived = rows.stream()
    .map(DerivedOrderExample::derive)
    .toList();
~~~

`toList()` của Java 16+ trả về danh sách không cho sửa cấu trúc. Tuy vậy, việc dùng `toList()` chứa toàn bộ kết quả có thể tốn RAM với input lớn; trong thực tế có thể xử lý từng lô, dùng cursor hoặc streaming với state/sink được giới hạn.

## 7. Dẫn xuất theo điều kiện và theo thời gian

Gộp trường không luôn là phép toán trực tiếp. Một thuộc tính như `riskSegment` có thể phụ thuộc **nhiều điều kiện**.

Ví dụ chính sách minh họa:

~~~java
static String segment(BigDecimal payableAmount, String currency) {
    if (!"USD".equals(currency)) {
        throw new IllegalArgumentException("Unsupported currency");
    }
    return payableAmount.compareTo(new BigDecimal("100.00")) >= 0
        ? "HIGH_VALUE"
        : "STANDARD";
}
~~~

Quy tắc này giả định số tiền USD và ngưỡng 100.00 USD. Nếu đầu vào gồm nhiều tiền tệ, so sánh trực tiếp 100 USD với 100 JPY là sai; muốn áp dụng ngưỡng chung cần tỷ giá có thời điểm hiệu lực và quy tắc làm tròn.

Các quy tắc phân nhóm thường thay đổi theo hoạt động kinh doanh. Vì vậy hãy lưu **phiên bản quy tắc** và thời điểm hiệu lực, đặc biệt nếu kết quả đã được sử dụng làm khóa phân vùng, báo cáo hoặc điều kiện giao dịch.

### 7.1. Ngày kinh doanh không nhất thiết là ngày UTC

Từ `Instant` và timezone, có thể tạo `businessDate`:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

static LocalDate businessDate(Instant eventTime, ZoneId zone) {
    return eventTime.atZone(zone).toLocalDate();
}

Instant event = Instant.parse("2026-11-30T17:30:00Z");
System.out.println(businessDate(
    event, ZoneId.of("Asia/Ho_Chi_Minh")
)); // 2026-12-01
~~~

Cùng một `Instant` có thể thuộc **hai ngày hoặc tháng khác nhau** nếu chọn UTC hoặc múi giờ kinh doanh. Không được lấy tháng UTC rồi dán nhãn là tháng theo địa phương. Nên lưu `eventTime` gốc dưới dạng thời điểm có timezone rõ ràng và chọn timezone nghiệp vụ tại lúc dẫn xuất.

Đối với **window streaming**, ngày được dẫn xuất từ `eventTime` khác với ngày nhận dữ liệu `ingestTime`. Nếu sử dụng `LocalDate.now()` trong hàm `map`, bản ghi replay hôm nay có thể bị xếp sang ngày khác với lần chạy trước.

### 7.2. Dẫn xuất thuộc tính từ dữ liệu đã join

Ví dụ tính `grossAmountLocal = amount × exchangeRate`: đầu vào cần thêm bản ghi tỷ giá có **currency pair**, **ngày/giờ hiệu lực**, **nguồn** và **quy tắc làm tròn**. Nếu join với bảng tỷ giá đang thay đổi, cùng dữ liệu lịch sử có thể cho kết quả khác khi chạy lại.

Hai lựa chọn cần được mô tả rõ:

- **As-of join**: chọn tỷ giá có hiệu lực tại thời điểm giao dịch.
- **Current lookup**: dùng tỷ giá hiện tại theo mục đích nghiệp vụ, chấp nhận kết quả thay đổi khi chạy lại.

Nếu sản phẩm cần tái hiện báo cáo lịch sử, ưu tiên lưu `exchangeRateId` hoặc phiên bản snapshot tỷ giá đã dùng, cùng công thức tính để đối soát.

## 8. Thứ tự biến đổi trong pipeline

Thứ tự thao tác có thể quyết định kết quả. Một pipeline xử lý đơn hàng nên xác định việc dẫn xuất ở đâu so với lọc, khử trùng lặp, join, group và tổng hợp.

~~~mermaid
flowchart TD
    A["Source: tệp / DB / collection / event"] --> B["Parse + schema version"]
    B --> C["Validate + normalize"]
    C --> D["Dedup theo orderId / eventId"]
    D --> E["Map tạo DerivedOrder"]
    E --> F["Filter theo thuộc tính"]
    F --> G["Join / group / aggregate"]
    G --> H["Sink + đối soát"]
    C --> X["Bản ghi sai hợp đồng"]
    E --> X
    X --> Y["Quarantine / DLQ / metrics"]
~~~

Nếu tính `payableAmount` rồi lọc `payableAmount > 0`, cần đảm bảo các giá trị âm hoặc null không bị âm thầm loại trong `filter` trước khi đưa vào metric lỗi.

### 8.1. Cẩn thận với phạm vi của các trường

Giả sử đơn hàng `o-1` có hai dòng hàng và `shippingFee = 2.50` ở **header**:

| Dòng | Số lượng | Đơn giá | Phí ship ở header |
| --- | ---: | ---: | ---: |
| 1 | 2 | 10.00 | 2.50 |
| 2 | 1 | 5.00 | 2.50 |

Nếu join header vào từng dòng rồi tính `quantity × unitPrice + shippingFee` cho mỗi dòng, tổng sẽ là `20.00 + 2.50 + 5.00 + 2.50 = 30.00`, trong khi **tổng đúng nếu phí ship được tính một lần là 27.50**.

Giải pháp: tổng hợp tiền hàng ở cấp dòng `(20.00 + 5.00)`, sau đó cộng phí ship `2.50` ở **cấp đơn hàng**, hoặc phân bổ phí có hợp đồng rõ nếu yêu cầu kết quả cấp dòng.

Tương tự, một `discount` có thể là giảm giá từng dòng, từng đơn hoặc từng giỏ hàng. Chưa xác định phạm vi thì không thể chọn công thức hợp lệ.

### 8.2. Cẩn thận khi join tạo nhiều bản ghi

Một bản ghi giao dịch join với bảng danh mục có nhiều dòng trùng khóa có thể bị **nhân bản**. Sau đó cộng `payableAmount` sẽ tăng sai dù hàm dẫn xuất từng bản ghi hoàn toàn đúng.

Trước khi dùng dữ liệu bổ sung, cần kiểm tra cardinality dự kiến (`1:1`, `n:1`, `1:n`), thời điểm hiệu lực và cách xử lý nhiều bản ghi khớp. Theo dõi số dòng trước/sau join và tổng tiền trước/sau để phát hiện sai lệch.

## 9. Thiết kế cho batch, streaming và hệ thống phân tán

### 9.1. Batch và backfill

Batch thường đọc một tập dữ liệu hữu hạn. Khi có thuộc tính dẫn xuất mới:

- **Backfill** phải dùng cùng schema và phiên bản quy tắc với mục tiêu báo cáo.
- **Kết quả chạy lại** phải đối soát được theo khóa, số bản ghi và tổng tiền.
- **Trường raw** nên được giữ theo chính sách dữ liệu để có thể tính lại khi thay đổi logic.
- **Ghi kết quả** cần staging/transaction hoặc upsert idempotent để retry không tạo bản ghi trùng.
- **Thay đổi công thức** như tính phí ship hoặc thuế ở cấp đơn thay vì cấp dòng phải được coi là thay đổi nghiệp vụ, có kiểm thử với dữ liệu lịch sử.

Lưu `payableAmount` vật lý giúp truy vấn nhanh nhưng có nguy cơ **stale** khi input thay đổi. Nếu `quantity` hoặc `discount` được sửa, cần tính lại thuộc tính dẫn xuất tương ứng và cập nhật các aggregate phụ thuộc.

### 9.2. Streaming, thứ tự sự kiện và state

Nguồn sự kiện có thể gửi thay đổi của cùng đơn hàng nhiều lần, giao hàng ít nhất một lần hoặc gửi sự kiện đến muộn. Khi `payableAmount` phụ thuộc dữ liệu cuối cùng, phải làm rõ:

- **Event là snapshot hay delta?** Snapshot chứa toàn bộ trạng thái đơn; delta chỉ chứa phần thay đổi. Không thể dùng một công thức chung mà bỏ qua ý nghĩa đó.
- **Có thứ tự phiên bản không?** Nếu sự kiện cập nhật v3 đến trước v2, cập nhật state theo thứ tự nhận sẽ có thể ghi đè giá trị mới bằng giá trị cũ.
- **Khử trùng lặp thế nào?** Cùng `eventId` phát lại cần idempotent; sự kiện sửa đơn thật sự cần được áp dụng đúng một lần.
- **Thuộc tính phụ thuộc nhiều sự kiện?** Phải giữ state chờ đủ dữ liệu hoặc phát kết quả tạm theo chính sách.
- **Đã đóng cửa sổ?** Sự kiện đến muộn có thể cần correction/retraction thay vì cộng thêm đơn giản.
- **Dẫn xuất có thay đổi khóa partition không?** Nếu khóa dẫn xuất trở thành partition key, thay đổi quy tắc cần kế hoạch repartition và di trú state.

Ví dụ nếu luồng phát **`OrderCreated`** và sau đó **`DiscountApplied`**, tổng đơn không nên tính discount mặc định bằng 0 rồi coi là kết quả vĩnh viễn trừ khi có chính sách trạng thái tạm. Một bảng trạng thái theo `orderId` có thể chờ và cập nhật lại `payableAmount`, đồng thời sink hỗ trợ thay thế bản ghi tổng hợp cũ.

### 9.3. Parallel Stream và tính thuần khiết của phép biến đổi

Hàm `derive(row)` không nên tăng biến đếm toàn cục, sửa `Map` dùng chung hoặc gọi dịch vụ bên ngoài có side effect. Điều đó giúp dễ thay đổi thứ tự, chạy song song và replay.

Với `parallelStream()`, những phép biến đổi/collector phải an toàn cho thực thi song song; việc sử dụng `BigDecimal` immutable và `Collectors.groupingBy(..., reducing(...))` có thể phù hợp về mặt ngữ nghĩa, nhưng hiệu năng thực tế phụ thuộc kích thước dữ liệu, số nhóm và chi phí kết hợp. Không mặc định `parallelStream()` sẽ nhanh hơn.

Trong pipeline phân tán, nên phát hành **cùng phiên bản công thức** cho mọi node đang tính cùng một kết quả. Nếu node A dùng công thức v1 còn node B dùng v2, việc gom kết quả lại có thể tạo aggregate không nhất quán.

### 9.4. Backpressure và giới hạn tài nguyên

Không phải phép gộp nào cũng cần lưu trạng thái; tính `lineSubtotal` trên một dòng là phép `map` cục bộ. Nhưng phép ghép nhiều sự kiện theo `orderId` hoặc join với dữ liệu tham chiếu có thể cần buffer, state hoặc cache.

Nên đặt giới hạn cho kích thước chuỗi đầu vào, số bản ghi đang chờ đủ trường, thời gian chờ, kích thước batch, số key trong state và số lần retry. Giám sát `processing_lag`, `transformation_latency`, `state_size` và `quarantine_count` để phát hiện tắc nghẽn.

## 10. Quản lý thay đổi và lineage của thuộc tính dẫn xuất

Khi một thuộc tính được dùng bởi nhiều consumer, nó trở thành **hợp đồng dữ liệu mới**, không còn chỉ là một biến tạm trong Java.

Ví dụ, quy tắc v1:

\[
payable = unitPrice \times quantity - discount + shippingFee
\]

Quy tắc v2 thêm thuế:

\[
payable = unitPrice \times quantity - discount + shippingFee + tax
\]

Hai công thức có cùng tên `payable` nhưng khác ý nghĩa. Nếu lẫn v1 và v2 trong cùng báo cáo mà không ghi chú, số liệu sai lệch khó truy ra. Có thể:

1. Công bố tên/version của công thức và ngày hiệu lực.
2. Ghi lại nguồn dữ liệu, phiên bản schema, field gốc và tỷ giá/thuế đã dùng.
3. Tính lại dữ liệu lịch sử theo chính sách đã chọn hoặc giữ số liệu cũ với nhãn rõ ràng.
4. Kiểm tra consumer đang dùng `payable` để xác định cần nâng cấp hay hỗ trợ hai phiên bản.
5. Có kế hoạch rollback và đối soát trước/sau thay đổi.

Với thuộc tính dẫn xuất lưu sẵn, hãy phân biệt:

- **Tính khi đọc** (*on read*): không phải duy trì cột dẫn xuất, nhưng tốn CPU và có thể sinh kết quả khác nếu quy tắc thay đổi.
- **Tính khi ghi** (*on write*): đọc nhanh và nhất quán theo thời điểm ghi, nhưng cần cơ chế cập nhật khi trường nguồn thay đổi.
- **Materialized view**: có thể cập nhật tự động theo nguồn nếu nền tảng hỗ trợ, song phải hiểu độ trễ, tính nhất quán và cơ chế sửa đổi khi dữ liệu đến muộn.

Một số quy tắc dẫn xuất cần **tham số bất biến** như timezone, phiên bản bảng giá hoặc `businessRuleVersion`. Không phụ thuộc mơ hồ vào `Locale.getDefault()`, đồng hồ hệ thống hay dữ liệu tham chiếu “mới nhất” khi mục tiêu là tái hiện chính xác kết quả cũ.

## 11. Ma trận kiểm thử và đối soát

Các phép kiểm thử cần chứng minh **cả công thức và phạm vi dữ liệu**. Đối với mã ví dụ ở mục 6:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| `19.90 × 2 − 4.80 + 2.50` | `37.50 USD` |
| `5.00 × 3 − 0.00 + 1.00` | `16.00 USD` |
| Hai đơn cùng tháng, cùng khu vực, USD | Tổng `53.50 USD`, chỉ một khóa nhóm |
| `quantity = 0` hoặc âm | Từ chối theo hợp đồng của ví dụ |
| `unitPrice = null` | Từ chối, không tự thay bằng 0 |
| `discount > subtotal` | Từ chối để tránh tổng tiền hàng âm |
| `unitPrice = 1.001` | Từ chối theo quy tắc 2 chữ số thập phân; không âm thầm làm tròn |
| `currency = EUR` | Từ chối vì ví dụ chỉ hỗ trợ USD |
| `countryCode` không phải 2 chữ ASCII in hoa | Từ chối theo ràng buộc mã quốc gia |
| Hai bản ghi có cùng `orderId` do retry | Cần dedup trước tổng hợp; không tính trùng |
| Hai dòng hàng chung một đơn với phí ship ở header | Phí ship chỉ được cộng một lần nếu hợp đồng quy định |
| `familyName` hoặc `givenName` rỗng | Từ chối theo hợp đồng displayName của ví dụ |
| Thời điểm giao dịch qua ranh giới ngày UTC và giờ địa phương | Tháng/ngày kinh doanh theo timezone được định nghĩa |
| Join tham chiếu khớp hai bản ghi | Báo lỗi cardinality hoặc xử lý theo quy tắc, không nhân đôi tổng tiền |
| Thay đổi discount sau khi đã tính | Derived field và aggregate phải được tính lại hoặc cập nhật bằng correction |
| Chạy lại cùng input cùng phiên bản công thức | Kết quả dẫn xuất và tổng hợp không thay đổi |

### 11.1. Các bất biến hữu ích

Với hợp đồng không cho discount vượt subtotal và tiền đầu vào không âm:

\[
0 \leq discount \leq subtotal
\]

\[
payableAmount \geq 0
\]

Ngoài ra, nếu tất cả đơn thuộc cùng một currency và đúng một lần trong tập được tổng hợp, ta có thể đối soát:

\[
\sum payableAmount
= \sum subtotal - \sum discount + \sum shippingFee
\]

Điều kiện **đúng một lần và cùng phạm vi đơn hàng** rất quan trọng. Nếu trong dữ liệu có retry hoặc mỗi dòng hàng mang lại phí ship ở header thì phương trình trên có thể tính đúng trên bản ghi hiện tại nhưng lại sai so với tổng tiền thực tế phải thu.

### 11.2. Các số liệu quan sát vận hành

Nên theo dõi:

- `records_in`, `records_derived`, `records_invalid`, `records_quarantined`.
- `missing_field_count`, `currency_mismatch_count`, `invalid_amount_count`.
- `duplicate_order_count`, `join_multiple_matches_count`.
- `sum_subtotal`, `sum_discount`, `sum_shipping`, `sum_payable` theo currency.
- `group_key_count`, `state_size`, `late_event_count`, `retry_count`, `processing_lag`.
- `transformationVersion`, schema version và tỷ lệ kết quả theo từng phiên bản.

Các bộ đếm cần có định nghĩa rõ ràng để tránh đếm một bản ghi nhiều lần ở các lần retry. Chỉ khi đối soát và ngưỡng lỗi đạt yêu cầu mới nên đánh dấu batch hoặc checkpoint đã xử lý xong theo quy tắc hệ thống.

## 12. Bài tập thực hành: tạo thuộc tính từ dữ liệu vận chuyển

Một hệ thống giao hàng nhận đầu vào:

~~~json
{
  "orderId": "O-102",
  "customerId": "C-08",
  "givenName": "Lan",
  "familyName": "Trần",
  "provinceCode": "79",
  "districtCode": "001",
  "orderedAt": "2026-11-30T17:30:00Z",
  "currency": "USD",
  "unitPrice": "12.50",
  "quantity": 3,
  "discount": "2.50",
  "shippingFee": "1.50"
}
~~~

Yêu cầu tạo:

- `displayName` từ họ và tên theo quy ước tiếng Việt.
- `deliveryRegionKey` gồm `provinceCode` và `districtCode`, dùng làm khóa group.
- `businessDate` theo `Asia/Ho_Chi_Minh`.
- `subtotal` và `payableAmount` bằng `BigDecimal`, chưa tính thuế.
- `highValue` với ngưỡng nghiệp vụ giả định `40.00 USD`.

**Kết quả tham chiếu:**

- `displayName = "Trần Lan"`.
- `deliveryRegionKey = ("79", "001")`. Giữ `districtCode` dạng chuỗi để không làm mất số 0 đầu.
- `businessDate = 2026-12-01`.
- `subtotal = 12.50 × 3 = 37.50 USD`.
- `payableAmount = 37.50 − 2.50 + 1.50 = 36.50 USD`.
- `highValue = false` với ngưỡng `>= 40.00 USD`.

Hãy mở rộng tình huống: trong bản v2, phí giao hàng chuyển từ cấp đơn sang nhiều khoản phí theo loại dịch vụ; một số đơn bị điều chỉnh giảm giá sau khi đã phát sự kiện ban đầu. Hãy chỉ ra cần thay đổi schema, công thức, cơ chế replay và đối soát nào để tránh tính tiền sai.

**Gợi ý triển khai:**

1. Đọc và validate các trường nguồn, giữ raw value và phiên bản schema.
2. Chuẩn hóa từng mã địa lý nhưng không đổi số 0 đầu; tạo `record DeliveryRegionKey(String province, String district)`.
3. Chuyển thời điểm sang `ZoneId.of("Asia/Ho_Chi_Minh")` trước khi dẫn xuất `businessDate`.
4. Viết hàm `derive` thuần, dùng `BigDecimal` và thông báo lỗi với `orderId`/trường tương ứng.
5. Đảm bảo mỗi `orderId` và phiên bản trạng thái được xử lý đúng theo chính sách trước khi group/aggregate.
6. Tạo test cho null, loại tiền khác, sai mã vùng, phí cấp đơn/cấp dòng, dữ liệu trùng và sự kiện đến muộn.

## 13. Checklist trước khi đưa phép gộp trường vào vận hành

- Đã xác định các trường nguồn, kiểu dữ liệu, đơn vị, trường bắt buộc và schema version.
- Công thức dẫn xuất có mô tả rõ **cấp bản ghi** (dòng hàng, đơn hàng, khách hàng, cửa sổ thời gian).
- Có chính sách thiếu dữ liệu, giá trị không hợp lệ, null và Unicode/whitespace cho chuỗi.
- Khóa tổ hợp được biểu diễn rõ ràng, không ghép chuỗi mơ hồ; có kiểm tra collision.
- Tiền tệ, scale, rounding, timezone và thời điểm hiệu lực của tham số được công bố.
- Các bước normalize, derive, dedup, join, group, aggregate được đặt theo thứ tự có thể kiểm chứng.
- Đã kiểm thử side effects, retry, replay, dữ liệu đến muộn và cập nhật sau khi dẫn xuất.
- Có cơ chế thay đổi phiên bản công thức, backfill/migration và rollback khi dữ liệu dẫn xuất được lưu.
- Đã đối soát tổng tiền, số nhóm, số dòng, số lỗi và ghi nhận lineage đủ để điều tra.

**Kết luận:** Gộp nhiều trường để tạo thuộc tính dẫn xuất là bước quan trọng giữa chuẩn hóa dữ liệu và các phép lọc, join, gom nhóm, tổng hợp trong DATA_PROCESSING. Chất lượng của bước này phụ thuộc vào **hợp đồng dữ liệu, phạm vi phép tính, tính chính xác của kiểu dữ liệu, khóa có cấu trúc và khả năng tái hiện**. Khi thiết kế hàm biến đổi có kiểm tra đầu vào, công thức rõ ràng và kiểm thử kết quả, cùng một quy tắc có thể được sử dụng an toàn trong Java Collections, Stream API, batch và streaming.
