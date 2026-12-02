# Quy định cách xử lý dữ liệu thiếu, sai hoặc trùng

> **Hợp đồng xử lý · DATA_PROCESSING** — Một pipeline chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp chỉ đáng tin khi mọi bản ghi đầu vào đều có **quy tắc xử lý rõ ràng**. Bản ghi thiếu trường, giá trị sai định dạng hay khóa bị trùng phải được phân loại và xử lý nhất quán trước khi tính toán. Bài này xây dựng một *processing contract* có thể áp dụng bằng Java Collections/Stream API, rồi mở rộng tư duy sang batch, streaming và xử lý phân tán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt dữ liệu **thiếu** (*missing*), **không hợp lệ** (*invalid*) và **trùng** (*duplicate*); nhận ra một bản ghi có thể mắc nhiều loại lỗi.
2. Viết chính sách theo từng trường và từng loại lỗi: **chuẩn hóa**, **dùng giá trị mặc định**, **loại khỏi phép tính**, **cách ly để xử lý lại** hoặc **dừng lô**.
3. Xác định **khóa nghiệp vụ**, phạm vi chống trùng, quy tắc chọn phiên bản và cách xử lý xung đột dữ liệu.
4. Thực hành pipeline Java 17 sử dụng `List`, `Map`, `BigDecimal`, `LocalDate` để kiểm tra, chống trùng, join, lọc và tổng hợp có thể đối soát.
5. Thiết lập chỉ số chất lượng, ràng buộc đầu ra và chính sách khôi phục phù hợp với batch, streaming hoặc hệ thống phân tán.

## 2. Vì sao cần quy định trước khi xử lý?

Giả sử hệ thống bán hàng nhận các bản ghi đơn hàng từ nhiều nguồn và phải tính **doanh thu đơn đã thanh toán theo ngày, khu vực**. Đầu vào có thể chứa:

- `orderId` rỗng: không biết đơn nào đang được nói tới.
- `amountText = "abc"`: không chuyển thành tiền hợp lệ được.
- `status = " paid "`: hợp lệ về ý nghĩa, nhưng chưa được chuẩn hóa.
- Hai dòng có cùng `orderId`: có thể là bản gửi lại, bản cập nhật hoặc lỗi xung đột.
- `customerId` chưa có trong bảng khách hàng: không biết khu vực để join.

Nếu chỉ viết `stream().filter(...).collect(...)` mà chưa quyết định cách xử lý các trường hợp này, kết quả có thể **thiếu doanh thu**, **đếm trùng đơn**, **phình số tiền sau join** hoặc **thay đổi giữa các lần chạy**. Hợp đồng xử lý làm rõ việc nào được sửa tự động, việc nào cần loại khỏi báo cáo và bằng chứng nào phải được lưu để giải thích kết quả.

```mermaid
flowchart LR
    A["Bản ghi thô"] --> B["Chuẩn hóa kiểu và định dạng"]
    B --> C{"Kiểm tra hợp lệ"}
    C -- "Sai hoặc thiếu bắt buộc" --> Q["Cách ly kèm mã lý do"]
    C -- "Hợp lệ" --> D{"Kiểm tra khóa trùng"}
    D -- "Lặp y hệt" --> I["Ghi nhận trùng, bỏ bản sao"]
    D -- "Xung đột" --> Q
    D -- "Duy nhất" --> F["Lọc theo quy tắc nghiệp vụ"]
    F --> J{"Join tham chiếu"}
    J -- "Thiếu tham chiếu" --> Q
    J -- "Khớp" --> G["Gom nhóm và tổng hợp"]
    G --> O["Kết quả + số liệu đối soát"]
```

Sơ đồ là **một thứ tự tham khảo** cho hợp đồng của ví dụ trong bài. Ở hệ thống có sự kiện cập nhật hoặc hủy đơn, bước chọn phiên bản và xử lý trạng thái nghiệp vụ có thể phải được thiết kế khác. Quan trọng là ghi rõ thứ tự để cùng đầu vào luôn được xử lý theo cùng quy tắc.

## 3. Phân biệt thiếu, sai và trùng

| Loại | Ví dụ | Câu hỏi cần trả lời | Nguy cơ nếu bỏ qua |
|---|---|---|---|
| **Thiếu trường** | Không có `customerId`, `status = null` | Trường đó bắt buộc hay tùy chọn? | Không thể join hoặc xác định điều kiện lọc |
| **Rỗng sau chuẩn hóa** | `orderId = "   "` | Rỗng có được coi như thiếu không? | Sinh khóa rỗng và gom nhiều đơn thành một |
| **Sai cú pháp/kiểu** | Ngày `2026-11-32`, tiền `abc` | Có thể chuyển đổi theo định dạng đã công bố không? | Lỗi parse hoặc giá trị bị hiểu sai |
| **Sai quy tắc nghiệp vụ** | Tiền bằng 0 khi hợp đồng yêu cầu lớn hơn 0 | Giá trị có đúng miền hợp lệ không? | Đưa bản ghi vô nghĩa vào tổng hợp |
| **Thiếu tham chiếu** | `customerId = C99` không có trong bảng khách | Inner join, nhóm `UNKNOWN` hay chờ bổ sung dữ liệu? | Bản ghi âm thầm biến mất sau join |
| **Trùng bản ghi y hệt** | Gửi `O-101` hai lần với cùng dữ liệu | Có phải giao hàng lại cùng một sự kiện? | Đếm doanh thu hai lần |
| **Trùng khóa nhưng khác nội dung** | `O-102` có hai số tiền khác nhau | Bản sửa có phiên bản hợp lệ hay xung đột? | Chọn ngẫu nhiên một số tiền |
| **Trùng sau chuẩn hóa** | `" o-101 "` và `"O-101"` | Khóa so sánh là giá trị thô hay đã chuẩn hóa? | Hai bản ghi nghiệp vụ giống nhau không bị nhận diện |

Một giá trị có thể **có mặt nhưng vẫn không hợp lệ**. Ví dụ `"0"` không thiếu, nhưng sai nếu hợp đồng yêu cầu `amount > 0`. Ngược lại `region` thiếu chưa chắc là lỗi nếu nghiệp vụ cho phép nhóm `UNKNOWN`. Vì vậy, không được thay thế tất cả tình huống bằng một lệnh `filter(Objects::nonNull)`.

### Phân biệt `null`, thiếu trường, chuỗi rỗng và giá trị mặc định

Trong JSON, **không có thuộc tính** và **thuộc tính có giá trị `null`** có thể biểu đạt hai trạng thái khác nhau. Trong CSV, ô trống hoặc chuỗi chỉ chứa khoảng trắng thường cần quy ước riêng. Trong Java, đối tượng sau parse có thể đều nhận `null`, làm mất khác biệt nếu không ghi lại lúc nhận dữ liệu.

- Với khóa và trường quyết định tiền, nên xem `null`, vắng mặt hoặc rỗng sau `strip()` là lỗi **thiếu bắt buộc**, trừ khi hợp đồng công bố khác.
- Với trường tùy chọn, có thể gán giá trị mặc định **chỉ khi giá trị đó không làm sai ý nghĩa nghiệp vụ**, đồng thời ghi nhận đã dùng mặc định.
- **Không gán `amount = 0` cho số tiền bị thiếu** chỉ để pipeline chạy tiếp: như vậy có thể âm thầm làm giảm tổng doanh thu.
- **Không gán ngày hiện tại cho ngày giao dịch bị thiếu**: sẽ thay đổi khóa nhóm và khiến kết quả phụ thuộc thời gian chạy.
- Nếu thiếu khu vực, phải quy định rõ có loại khỏi báo cáo, đưa vào `UNKNOWN` hay chờ dữ liệu tham chiếu; mỗi phương án có ý nghĩa thống kê khác nhau.

## 4. Mẫu hợp đồng xử lý theo trường

Trước khi viết Java, điền bảng quy tắc với tên trường, nguồn, kiểu chuẩn, điều kiện chấp nhận, hành động khi lỗi và mã lý do. Một hợp đồng minh họa cho báo cáo doanh thu:

| Trường | Chuẩn hóa và điều kiện hợp lệ | Nếu thiếu hoặc sai | Mã lỗi minh họa |
|---|---|---|---|
| `orderId` | `strip()`, chữ hoa theo `Locale.ROOT`, không rỗng; duy nhất theo đơn trong snapshot | Cách ly, không tổng hợp | `MISSING_ORDER_ID` |
| `customerId` | `strip()`, chữ hoa, không rỗng | Cách ly | `MISSING_CUSTOMER_ID` |
| `amountText` | Số thập phân dương, tối đa 2 chữ số sau dấu chấm theo định dạng nguồn đã công bố | Cách ly, không suy đoán tiền | `MISSING_AMOUNT`, `INVALID_AMOUNT` |
| `status` | `strip()`, chữ hoa, thuộc `{PAID, CANCELLED}` trong ví dụ | Cách ly nếu thiếu hoặc ngoài tập giá trị | `MISSING_STATUS`, `INVALID_STATUS` |
| `dayText` | Ngày ISO `yyyy-MM-dd`, chuyển thành `LocalDate` | Cách ly, không tự lấy ngày hệ thống | `MISSING_DAY`, `INVALID_DAY` |
| Khách hàng tham chiếu | Một `customerId` chỉ có một khu vực; tra cứu trên snapshot xác định | Cách ly đơn chưa khớp trong báo cáo này | `MISSING_CUSTOMER_REFERENCE` |

**Chính sách trùng trong ví dụ:** so sánh trên **bản ghi đã chuẩn hóa**, dùng `orderId` làm khóa nghiệp vụ. Bản xuất hiện đầu tiên mà **hợp lệ** được giữ. Bản kế tiếp giống hệt được đếm là `DUPLICATE_IDENTICAL` và không cộng lần hai; bản kế tiếp cùng khóa nhưng khác nội dung bị cách ly với `CONFLICTING_DUPLICATE`. Đây là chính sách đơn giản dành cho dữ liệu snapshot minh họa, không phải cách xử lý mọi trường hợp cập nhật đơn hàng thực tế.

### Bốn quyết định phải xuất hiện trong hợp đồng

1. **Chấp nhận:** bản ghi đáp ứng schema và điều kiện nghiệp vụ, được chuyển sang bước tiếp theo.
2. **Chuẩn hóa/sửa an toàn:** ví dụ bỏ khoảng trắng, chuyển mã định danh sang chữ hoa hoặc chuyển chuỗi ngày theo một định dạng đã biết. Cần lưu version của quy tắc để chạy lại nhất quán.
3. **Cách ly (*quarantine/dead-letter*):** giữ mã lỗi, định danh nguồn, vị trí bản ghi, thời gian nhận và thông tin đủ để sửa rồi xử lý lại. Không hiển thị dữ liệu nhạy cảm tùy tiện trong log.
4. **Dừng lô hoặc cảnh báo:** dùng khi không thể tin cậy toàn bộ kết quả, chẳng hạn schema thay đổi hàng loạt, tỷ lệ bản ghi lỗi vượt ngưỡng hoặc bảng tham chiếu bị trùng khóa nghiêm trọng.

Chỉ định thêm **người/chức năng chịu trách nhiệm sửa dữ liệu**, khoảng thời gian xử lý lại và xem bản sửa có thay thế số liệu đã công bố hay không. Quyết định nghiệp vụ này quan trọng ngang với đoạn mã lọc dữ liệu.

## 5. Thứ tự xử lý có thể làm thay đổi kết quả

Pipeline trong ví dụ sử dụng các bước:

```text
Đầu vào thô
  → chuẩn hóa, kiểm tra kiểu và giá trị
  → kiểm tra trùng theo orderId trên bản ghi hợp lệ
  → lọc trạng thái PAID
  → inner join theo customerId
  → group by (day, region)
  → count + sum(amount)
  → ghi báo cáo và đối soát với luồng cách ly
```

Thứ tự này cần được công bố vì:

- Nếu **lọc trước khi kiểm tra hợp lệ**, một đơn `CANCELLED` có số tiền sai có thể bị bỏ qua, khiến thống kê lỗi thấp hơn thực tế. Điều này có thể hợp lý nếu hợp đồng chỉ cần kiểm tra đơn `PAID`, nhưng phải chọn có chủ đích.
- Nếu **chống trùng trước chuẩn hóa**, `" o-101 "` và `"O-101"` có thể bị coi là hai khóa khác nhau.
- Nếu **join trước khi kiểm tra tính duy nhất của bảng khách hàng**, một bản ghi có thể nhân thành hai bản và doanh thu bị cộng gấp đôi.
- Nếu **gom nhóm rồi mới khử trùng**, thông tin từng `orderId` đã mất; khó trừ phần tiền được tính lặp.
- Nếu **mặc định dữ liệu thiếu thành giá trị 0/UNKNOWN không có quy tắc**, hệ thống vẫn có báo cáo nhưng báo cáo không còn cùng định nghĩa với hợp đồng.

Đối với dữ liệu có phiên bản, việc chọn bản ghi hiện hành phải xét **phiên bản hoặc thời điểm hiệu lực theo nghiệp vụ**, không dựa vào thứ tự nhận ngẫu nhiên. Một sự kiện `REFUNDED` đến sau `PAID` có thể cần bù trừ doanh thu, chứ không thể xử lý như bản sao bị bỏ.

## 6. Ví dụ Java 17: quy tắc đầy đủ cho một lô đơn hàng

Ví dụ sử dụng Java Collections và Stream API để diễn giải kết quả. Dữ liệu giả lập gồm mười bản ghi, có đủ trường hợp thiếu tiền, sai tiền, trùng y hệt, trùng xung đột và không có khách hàng tham chiếu.

**Hợp đồng của đoạn mã:** ID được chuẩn hóa bằng `strip()` và `toUpperCase(Locale.ROOT)`; số tiền là số dương, có tối đa hai chữ số thập phân; ngày theo ISO; `PAID` và `CANCELLED` là hai trạng thái được chấp nhận; trùng khóa theo `orderId` giữ bản hợp lệ đầu tiên và ghi lý do cho các bản tiếp theo. Với SQL hoặc nguồn lớn, cần giữ cùng quy tắc dù cách triển khai khác.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;

public class ProcessingContractDemo {
    record RawOrder(String orderId, String customerId, String amountText,
                    String status, String dayText) {}

    record Order(String orderId, String customerId, BigDecimal amount,
                 String status, LocalDate day) {}

    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    sealed interface Validation permits Accepted, Rejected {}
    record Accepted(Order order) implements Validation {}
    record Rejected(String code) implements Validation {}

    // Khóa và trạng thái có quy ước không phân biệt chữ hoa/thường.
    static String normalizeCode(String text) {
        return text == null ? null : text.strip().toUpperCase(Locale.ROOT);
    }

    static Validation validate(RawOrder raw) {
        if (raw == null) return new Rejected("NULL_RECORD");

        String id = normalizeCode(raw.orderId());
        String customerId = normalizeCode(raw.customerId());
        String status = normalizeCode(raw.status());

        if (id == null || id.isBlank())
            return new Rejected("MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected("MISSING_CUSTOMER_ID");
        if (raw.amountText() == null || raw.amountText().isBlank())
            return new Rejected("MISSING_AMOUNT");
        if (status == null || status.isBlank())
            return new Rejected("MISSING_STATUS");
        if (!status.equals("PAID") && !status.equals("CANCELLED"))
            return new Rejected("INVALID_STATUS");
        if (raw.dayText() == null || raw.dayText().isBlank())
            return new Rejected("MISSING_DAY");

        String moneyText = raw.amountText().strip();
        // Chỉ chấp nhận các chữ số và tùy chọn 1-2 chữ số thập phân.
        if (!moneyText.matches("[0-9]+([.][0-9]{1,2})?"))
            return new Rejected("INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(moneyText).stripTrailingZeros();
        if (amount.signum() <= 0)
            return new Rejected("INVALID_AMOUNT");

        try {
            LocalDate day = LocalDate.parse(raw.dayText().strip());
            return new Accepted(new Order(id, customerId, amount, status, day));
        } catch (DateTimeParseException ex) {
            return new Rejected("INVALID_DAY");
        }
    }

    public static void main(String[] args) {
        List<RawOrder> input = List.of(
            new RawOrder("O-101", "C01", "120000", "PAID", "2026-11-01"),
            new RawOrder("O-102", "C02", "80000", "PAID", "2026-11-01"),
            new RawOrder("O-103", "C01", "", "PAID", "2026-11-01"),
            new RawOrder("O-104", "C01", "abc", "PAID", "2026-11-01"),
            new RawOrder("O-101", "C01", "120000", "PAID", "2026-11-01"),
            new RawOrder("O-102", "C02", "90000", "PAID", "2026-11-01"),
            new RawOrder("O-105", "C99", "50000", "PAID", "2026-11-01"),
            new RawOrder("O-106", "C01", "70000", "CANCELLED", "2026-11-01"),
            new RawOrder("O-107", "C02", "30000", "PAID", "2026-11-01"),
            new RawOrder(" o-108 ", " c01 ", " 50000 ", " paid ", "2026-11-01")
        );

        Map<String, String> regionByCustomer = Map.of(
            "C01", "Bắc", "C02", "Nam"
        );

        // Dùng LinkedHashMap để thể hiện chính sách giữ bản hợp lệ đầu tiên.
        Map<String, Order> unique = new LinkedHashMap<>();
        List<String> quarantine = new ArrayList<>();
        int invalid = 0, identicalDuplicate = 0, conflictingDuplicate = 0;

        for (int i = 0; i < input.size(); i++) {
            Validation validation = validate(input.get(i));
            if (validation instanceof Rejected rejected) {
                invalid++;
                quarantine.add("row=" + (i + 1) + " code=" + rejected.code());
                continue;
            }

            Order order = ((Accepted) validation).order();
            Order previous = unique.putIfAbsent(order.orderId(), order);
            if (previous != null) {
                if (previous.equals(order)) {
                    identicalDuplicate++;
                } else {
                    conflictingDuplicate++;
                    quarantine.add("row=" + (i + 1)
                        + " code=CONFLICTING_DUPLICATE id=" + order.orderId());
                }
            }
        }

        Map<GroupKey, Totals> report = new HashMap<>();
        int notPaid = 0, unmatched = 0, included = 0;

        for (Order order : unique.values()) {
            if (!order.status().equals("PAID")) {
                notPaid++;
                continue;
            }
            String region = regionByCustomer.get(order.customerId());
            if (region == null) {
                unmatched++;
                quarantine.add("id=" + order.orderId()
                    + " code=MISSING_CUSTOMER_REFERENCE");
                continue;
            }

            included++;
            GroupKey key = new GroupKey(order.day(), region);
            report.merge(key, new Totals(1L, order.amount()),
                (a, b) -> new Totals(a.count() + b.count(),
                                      a.revenue().add(b.revenue())));
        }

        System.out.printf(
            "raw=%d valid=%d invalid=%d unique=%d identicalDuplicate=%d conflictingDuplicate=%d%n",
            input.size(), input.size() - invalid, invalid, unique.size(),
            identicalDuplicate, conflictingDuplicate);
        System.out.printf("paid=%d unmatched=%d included=%d groups=%d%n",
            unique.size() - notPaid, unmatched, included, report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) -> e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf("%s | %s | %d | %s%n",
                e.getKey().day(), e.getKey().region(),
                e.getValue().count(), e.getValue().revenue().toPlainString()));

        quarantine.forEach(System.out::println);
    }
}
```

Kết quả dự kiến:

```text
raw=10 valid=8 invalid=2 unique=6 identicalDuplicate=1 conflictingDuplicate=1
paid=5 unmatched=1 included=4 groups=2
2026-11-01 | Bắc | 2 | 170000
2026-11-01 | Nam | 2 | 110000
row=3 code=MISSING_AMOUNT
row=4 code=INVALID_AMOUNT
row=6 code=CONFLICTING_DUPLICATE id=O-102
id=O-105 code=MISSING_CUSTOMER_REFERENCE
```

Hai cách nhìn của kết quả:

**Theo số bản ghi:** `10 đầu vào = 2 không hợp lệ + 1 trùng y hệt + 1 trùng xung đột + 1 CANCELLED + 1 thiếu khách hàng + 4 được tổng hợp`. Các tập này là các nhánh xử lý theo đúng thứ tự nêu trong hợp đồng, vì thế tổng của chúng bằng số dòng ban đầu.

**Theo doanh thu:** bốn đơn đã thanh toán được chấp nhận gồm `O-101 = 120000`, `O-102 = 80000`, `O-107 = 30000`, `O-108 = 50000`. Tổng `280000`, chia thành hai nhóm `Bắc = 170000` và `Nam = 110000`. Đơn `O-105 = 50000` có status `PAID` nhưng không có khu vực tham chiếu nên không thuộc **định nghĩa báo cáo** ở đây; sự chênh lệch phải được giải thích trong số liệu đối soát.

Trong đoạn mã, `quarantine` chỉ giữ **mã lý do và thông tin định vị tối thiểu** để dễ đọc ví dụ. Hệ thống thực tế cần gắn bản ghi hoặc tham chiếu an toàn đến nguồn, thời gian, phiên bản schema và trạng thái xử lý lại. Với dữ liệu nhạy cảm, phân quyền truy cập và hạn chế ghi thông tin cá nhân vào log.

### Giới hạn có chủ đích của ví dụ

- **Bản hợp lệ đầu tiên được giữ** chỉ thích hợp cho snapshot đơn giản. Dữ liệu có cập nhật phải dùng `version`, `updatedAt`, sequence hoặc quyết định nghiệp vụ được công bố; không nên để thứ tự nhận quyết định ngẫu nhiên kết quả.
- `Map` trong JVM chỉ nhớ khóa trong **một lượt chạy**; không chống được bản gửi lặp từ lô trước, lần chạy lại hoặc consumer khác.
- Mỗi `orderId` được coi là một đơn duy nhất. Nếu nguồn gửi nhiều **event** khác nhau cho cùng một đơn, cần phân biệt `eventId` với `orderId` và ý nghĩa của từng sự kiện.
- Ví dụ dùng `Map<String, String>` làm bảng tham chiếu, nên khóa khách hàng tự nhiên là duy nhất. Join với một bảng chứa nhiều hàng cho một khách có thể làm **nhân số dòng**.
- Đây là minh họa hợp đồng xử lý, chưa thay thế kiểm thử nghiệp vụ, kiểm thử tải hay đánh giá chất lượng dữ liệu ngoài thực tế.

## 7. Chọn hành động nào khi gặp lỗi?

Quyết định không thể dựa duy nhất vào việc dữ liệu “trông có vẻ sai”. Hãy đánh giá **mức ảnh hưởng đến kết quả** và **khả năng sửa một cách xác định**:

| Tình huống | Hành động có thể hợp lý | Điều kiện kèm theo |
|---|---|---|
| Có khoảng trắng thừa trong mã | Chuẩn hóa rồi chấp nhận | Quy ước chuẩn hóa được công bố, không gây gộp nhầm hai mã khác nhau |
| Thiếu một ghi chú tùy chọn | Giữ `null` hoặc điền mặc định | Trường không tham gia phép tính hoặc mặc định có ý nghĩa nghiệp vụ rõ |
| Thiếu số tiền bắt buộc | Cách ly | Không biến thành 0 nếu không có quy tắc kế toán hợp lệ |
| Ngày không thể parse | Cách ly hoặc dừng lô nếu xảy ra hàng loạt | Không tự gán ngày chạy hệ thống |
| Trùng sự kiện giống hệt | Chống trùng, ghi số liệu | Có khóa nhận diện ổn định và phạm vi chống trùng xác định |
| Trùng khóa nhưng khác số tiền | Chọn bản có phiên bản mới nhất hoặc cách ly | Chỉ chọn mới nhất nếu có version/sequence đáng tin và quy tắc cập nhật |
| Thiếu khách hàng tham chiếu | Cách ly, chờ bổ sung hoặc nhóm `UNKNOWN` | Báo cáo phải nêu rõ lựa chọn và lượng dữ liệu bị ảnh hưởng |
| Tỷ lệ lỗi tăng đột biến hoặc schema đổi | Dừng/cảnh báo, điều tra nguồn | Có ngưỡng và người xử lý được xác định trước |

**Loại bản ghi khỏi phép tính không đồng nghĩa xóa dữ liệu vĩnh viễn.** Một luồng cách ly có thông tin đủ để truy nguyên giúp sửa và phát lại có kiểm soát. Ngược lại, bản ghi `CANCELLED` hợp lệ nhưng không thỏa điều kiện `status=PAID` được **lọc theo nghiệp vụ**, không phải lỗi dữ liệu. Cần có bộ đếm riêng để không trộn hai nguyên nhân.

## 8. Trùng bản ghi: khóa, phạm vi và phiên bản

### 8.1. Trùng theo toàn bộ nội dung hay theo khóa?

`distinct()` của Java Stream sử dụng `equals`/`hashCode`: với `record` như `Order`, mọi thành phần của record tham gia so sánh. Điều này có thể loại hai bản ghi **y hệt**, nhưng không phát hiện được **cùng `orderId`, khác `amount`**. Trong dữ liệu nghiệp vụ, thường cần khóa rõ ràng:

- `orderId`: đại diện **đơn hàng**; phù hợp khi báo cáo cần một trạng thái hiện hành cho mỗi đơn.
- `eventId`: đại diện **sự kiện**; phù hợp để xác định một thông điệp bị gửi lại.
- `(source, sourceRecordId)`: hỗ trợ phân biệt ID trùng nhau nhưng đến từ hệ thống khác nhau.
- `(orderId, version)`: thể hiện các phiên bản; khi tính trạng thái hiện hành phải xác định phiên bản được chọn và cách cộng/trừ giá trị cũ.

Nếu chính sách định danh chưa rõ, dùng `Set` hoặc `distinct()` theo cảm tính có thể làm mất giao dịch hợp lệ hoặc giữ bản ghi sai.

### 8.2. Quy tắc xung đột phải quyết định được cùng một kết quả

Các chính sách thường gặp:

1. **Reject/quarantine** toàn bộ bản trùng xung đột để điều tra; ví dụ code ở trên giữ bản đầu đã chấp nhận và cách ly bản sau.
2. **Chọn phiên bản cao nhất** bằng sequence có tính duy nhất và thứ tự đáng tin cậy; nêu cách xử lý khi hai dòng có cùng version.
3. **Chọn theo thời điểm hiệu lực nghiệp vụ** khi có timestamp đáng tin; tránh nhầm thời điểm nhập kho với thời điểm giao dịch.
4. **Gộp theo phép toán nghiệp vụ** nếu nguồn là các dòng giao dịch độc lập, ví dụ một khoản thanh toán và một khoản hoàn tiền. Khi đó cộng/trừ theo ledger có thể đúng hơn việc chọn một bản.

Với cùng tập dữ liệu nhưng thứ tự đọc khác nhau, chính sách “bản đầu tiên thắng” có thể cho kết quả khác. Trong pipeline phân tán, thứ tự đến giữa các partition cũng có thể không ổn định. Nếu cần kết quả tái lập, dùng phiên bản hoặc quy tắc thứ tự **toàn phần và xác định**; với xung đột không thể quyết định, hãy cách ly để xử lý.

### 8.3. Khử trùng trong streaming cần state có vòng đời

Trong batch, có thể kiểm tra toàn bộ tập ID của một snapshot. Trong streaming, sự kiện đến liên tục nên state các ID đã thấy sẽ tăng nếu không có giới hạn. Một cửa sổ khử trùng theo `eventId` có thể cần TTL; nhưng nếu bản sao đến sau TTL, nó vẫn có nguy cơ được tính lại. TTL là **thỏa hiệp giữa độ chính xác, lượng trạng thái và thời gian phát lại**; nó phải dựa trên đặc tính nguồn và yêu cầu nghiệp vụ.

**Event time** và **processing time** cũng ảnh hưởng đến tính đúng: một đơn thuộc cửa sổ 10:00–10:05 theo thời điểm giao dịch có thể đến lúc 10:08. Watermark và chính sách late events quyết định cửa sổ có nhận cập nhật muộn hay không. Nếu một khoản đã được cộng rồi bị hủy, hệ thống cần cơ chế **retraction**, upsert hoặc bản ghi bù; chỉ khử trùng event không đủ.

## 9. Batch, streaming và phân tán: cùng hợp đồng, khác cách thực thi

| Khía cạnh | Batch / Collections | Streaming | Phân tán |
|---|---|---|---|
| **Phạm vi chống trùng** | Trong lô hoặc snapshot xác định | Theo key và khoảng thời gian/state retention | Phải đảm bảo cùng khóa được xử lý nhất quán giữa các partition |
| **Lỗi dữ liệu** | Tạo file/bảng lỗi cùng `runId` | Dead-letter topic/side output và thông tin nguồn | Tổng hợp chỉ số lỗi từ mọi worker |
| **Chọn bản ghi hiện hành** | Có thể xem toàn bộ các phiên bản rồi sắp xếp | Cần lưu state, xử lý sự kiện đến muộn hoặc cập nhật | Phải định tuyến cùng khóa và quản lý xung đột |
| **Khôi phục** | Chạy lại trên snapshot cố định | Replay từ nguồn, khôi phục state/checkpoint | Cần nhất quán state và tiến độ giữa các nút |
| **Giới hạn tài nguyên** | Heap, GC, kích thước `Map` | State tăng theo key/window, backpressure, lag | Shuffle, skew, mạng và phân phối state |

### Chạy lại không được tạo tác động lặp

Một tác vụ có thể ghi báo cáo thành công rồi mất kết nối trước khi nhận xác nhận. Nếu chạy lại và `INSERT` thêm dòng `(day, region)`, kết quả có thể trùng dù các bước lọc và khử trùng đầu vào đều đúng. Hãy thiết kế đầu ra **idempotent**: dùng khóa duy nhất, `UPSERT` hoặc ghi đè partition/snapshot có kiểm soát, tùy mô hình dữ liệu.

Với hệ thống sự kiện, **at-least-once** có thể phát lại cùng thông điệp; **exactly-once** chỉ có nghĩa trong phạm vi cơ chế nguồn, state và sink thật sự hỗ trợ. Không nên xem khả năng khôi phục offset/checkpoint là bảo đảm rằng một API hoặc database bên ngoài sẽ không nhận yêu cầu hai lần. Hợp đồng cần nói rõ điều gì xảy ra khi lỗi giữa các bước **đọc → cập nhật state → ghi kết quả**.

### Điều tiết tải và dòng lỗi

Nếu lượng lỗi hoặc dữ liệu mới đến vượt tốc độ xử lý, hàng đợi có thể tăng. **Backpressure** giúp điều tiết tốc độ hoặc số lượng bản ghi đang xử lý; cần theo dõi lag, kích thước state, số lần retry, tốc độ ghi vào luồng cách ly. Không được để một sink lỗi quá tải làm pipeline silently drop bản ghi. Retry nên dành cho **lỗi tạm thời** (ví dụ timeout), còn lỗi định dạng xác định thường cần cách ly thay vì retry vô hạn.

## 10. Theo dõi chất lượng và kiểm chứng kết quả

Một hợp đồng xử lý hoàn chỉnh cần có **bộ đếm và phép đối soát** tương ứng từng quyết định. Với ví dụ Java:

| Chỉ số | Giá trị | Ý nghĩa |
|---|---:|---|
| `input_count` | 10 | Tổng dòng đã nhận |
| `invalid_count` | 2 | Thiếu số tiền hoặc sai định dạng số tiền |
| `identical_duplicate_count` | 1 | Bản gửi lại y hệt, đã bỏ |
| `conflicting_duplicate_count` | 1 | Cùng khóa nhưng khác nội dung, đã cách ly |
| `unique_valid_count` | 6 | Số đơn hợp lệ duy nhất còn lại |
| `business_filtered_count` | 1 | Đơn `CANCELLED` hợp lệ, không tính doanh thu |
| `unmatched_reference_count` | 1 | Đơn `PAID` không tìm được khu vực |
| `accepted_count` | 4 | Số đơn thực sự được tổng hợp |
| `report_group_count` | 2 | Số cặp `(day, region)` |
| `report_revenue` | 280000 | Tổng doanh thu sau tất cả quy tắc |

Hai đẳng thức kiểm tra rất hữu ích:

```text
input_count
  = invalid_count + identical_duplicate_count
  + conflicting_duplicate_count + business_filtered_count
  + unmatched_reference_count + accepted_count
  = 2 + 1 + 1 + 1 + 1 + 4 = 10

SUM(report.orderCount) = accepted_count = 4
SUM(report.revenue) = 170000 + 110000 = 280000
```

Các đẳng thức này đúng **vì** hợp đồng đã phân chia luồng theo nhánh và đếm bản ghi đúng một lần. Nếu dùng left join, nhiều loại lỗi trên một dòng hoặc phân nhánh một-nhiều, cần định nghĩa đẳng thức khác; không áp công thức mù quáng.

### Ngưỡng chất lượng và chính sách vận hành

Ngoài số tuyệt đối, nên theo dõi tỷ lệ `invalid_count / input_count`, `unmatched_reference_count / valid_count`, `conflicting_duplicate_count / input_count` và xu hướng theo nguồn hoặc phiên bản schema. Đặt ngưỡng **theo yêu cầu nghiệp vụ và dữ liệu thực tế**, ví dụ cảnh báo khi tỷ lệ lỗi tăng đột biến; không có một ngưỡng phần trăm phù hợp cho mọi pipeline. Quy định rõ ngưỡng nào chỉ cảnh báo, ngưỡng nào làm **không công bố báo cáo chính thức**.

Để lần chạy có thể kiểm chứng, lưu `runId`, nguồn/snapshot, version của hợp đồng, phạm vi thời gian, số dòng từng chặng, checksum hoặc tổng đối soát, trạng thái sink và vị trí tập lỗi. Khi phát lại bản ghi đã sửa, quyết định xem báo cáo cũ sẽ được **thay thế**, **hiệu chỉnh** hay **giữ nguyên cùng phiên bản**.

## 11. Checklist thiết kế hợp đồng trước khi viết code

- **Định danh:** khóa bản ghi, khóa nghiệp vụ, khóa sự kiện và phạm vi duy nhất đã rõ chưa?
- **Schema:** mỗi trường có kiểu, đơn vị, bắt buộc/tùy chọn, miền giá trị và quy tắc `null`/rỗng chưa?
- **Chuẩn hóa:** mã, tiền, ngày, múi giờ, Unicode, chữ hoa/thường và thứ tự xử lý có nhất quán không?
- **Lỗi:** có mã lỗi ổn định, cách ly an toàn, thông tin truy nguyên và người xử lý chưa?
- **Trùng:** có phân biệt lặp y hệt với xung đột/phiên bản cập nhật không? Quy tắc chọn bản ghi có tái lập được không?
- **Join:** khóa tham chiếu có duy nhất không? Bản ghi thiếu join có bị mất âm thầm không?
- **Tổng hợp:** dữ liệu được giữ/bỏ có đúng định nghĩa báo cáo không? Có đối soát số bản ghi và số tiền không?
- **Khôi phục:** chạy lại cùng snapshot hoặc replay sự kiện có làm thay đổi/nhân đôi đầu ra không?
- **Vận hành:** đã xác định giới hạn bộ nhớ, state retention, late events, backpressure và ngưỡng cảnh báo chưa?

## 12. Câu hỏi tự luyện tập

1. Trong báo cáo doanh thu, vì sao gán `amount = 0` khi thiếu dữ liệu thường nguy hiểm hơn đưa bản ghi vào luồng cách ly?
2. Hai bản ghi cùng `orderId`, một số tiền `100000` và một số tiền `120000`, được nhận theo hai thứ tự khác nhau. Chính sách “bản đầu tiên thắng” có cho kết quả tái lập không? Bạn cần thêm thông tin gì?
3. Khi nào `distinct()` trên `Stream<Order>` tương đương với khử trùng theo `orderId`? Khi nào nó không đủ?
4. Một đơn `PAID` được join với hai bản khách hàng cùng khóa. Hãy giải thích nguyên nhân doanh thu bị nhân đôi và cách kiểm tra trước khi `groupingBy`.
5. Khi một sự kiện bị phát lại sau TTL của state chống trùng, điều gì có thể xảy ra? Hợp đồng nên mô tả thời gian lưu và cách hiệu chỉnh như thế nào?
6. Một lô có `input_count = 10`, `invalid_count = 2`, `duplicate_count = 2`, nhưng chỉ bốn dòng đi vào tổng hợp. Những nhánh xử lý nào còn phải đếm và giải thích?

**Ghi nhớ:** Quy định xử lý dữ liệu thiếu, sai hoặc trùng là một phần của **hợp đồng nghiệp vụ**, không chỉ là vài phép `filter` trong Java. Hãy xác định chính xác loại lỗi, khóa định danh, chính sách chọn hoặc cách ly, thứ tự biến đổi và phép đối soát **trước khi** cộng doanh thu hay xuất báo cáo. Khi chuyển từ Java Collections/Stream API sang batch, streaming hoặc hệ thống phân tán, giữ nguyên ý nghĩa của hợp đồng và bổ sung quản lý state, cửa sổ thời gian, tải, lỗi và khôi phục để kết quả vẫn kiểm chứng được.
