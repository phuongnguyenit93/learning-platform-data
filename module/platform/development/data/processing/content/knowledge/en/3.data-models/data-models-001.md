# Bản ghi, thuộc tính, kiểu dữ liệu và lược đồ

> **Mô hình dữ liệu · DATA_PROCESSING** — Khi thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, `join` và tổng hợp, trước hết phải trả lời: **mỗi bản ghi đại diện cho điều gì, có những thuộc tính nào, kiểu dữ liệu ra sao và lược đồ bảo đảm những điều kiện gì?** Trong Java, Collections và Stream API giúp diễn đạt các phép xử lý. Nhưng nếu mô hình dữ liệu thiếu rõ ràng, cùng một đoạn `filter` hay `groupingBy` vẫn có thể tạo báo cáo sai. Bài này đặt nền tảng cho cả xử lý `batch`, `streaming` lẫn xử lý phân tán.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **bản ghi** (*record*), **thuộc tính** (*field/attribute*), **kiểu dữ liệu** (*data type*), **lược đồ** (*schema*) và **giá trị thực tế**.
2. Thiết kế một lược đồ có kiểu và điều kiện hợp lệ rõ ràng cho đầu vào, dữ liệu sau chuẩn hóa, dữ liệu sau `join` và đầu ra tổng hợp.
3. Ánh xạ các kiểu dữ liệu thường gặp giữa JSON/CSV, Java 17 và cơ sở dữ liệu; chọn `BigDecimal` cho tiền, `LocalDate` cho ngày và `Instant` cho thời điểm.
4. Xác định khóa định danh, thuộc tính bắt buộc hoặc tùy chọn, quy tắc `null`, miền giá trị và quan hệ giữa các bảng/bản ghi.
5. Nhận ra thay đổi lược đồ ảnh hưởng thế nào đến bộ lọc, phép `join`, cửa sổ thời gian, trạng thái lưu giữ và khả năng chạy lại pipeline.
6. Viết và kiểm tra ví dụ Java Collections/Stream API dựa trên hợp đồng dữ liệu có thể đối soát.

## 2. Bản ghi và thuộc tính là gì?

**Bản ghi** là một đơn vị dữ liệu có ý nghĩa trong ngữ cảnh bài toán: một đơn hàng, một khách hàng, một giao dịch hoặc một sự kiện thanh toán. **Thuộc tính** là một thông tin được đặt tên trong bản ghi, chẳng hạn `orderId`, `amount`, `status`. **Giá trị** là nội dung cụ thể của thuộc tính trong một bản ghi.

Ví dụ một thông điệp đơn hàng thô ở dạng JSON:

```json
{
  "orderId": " o-101 ",
  "customerId": " c01 ",
  "amountText": "150000",
  "status": " paid ",
  "occurredAt": "2026-11-01T01:00:00Z",
  "promoCode": null
}
```

Trong ví dụ này:

- **Một bản ghi**: toàn bộ đối tượng JSON nói về một đơn hàng.
- **Tên thuộc tính**: `orderId`, `customerId`, `amountText`, `status`, `occurredAt`, `promoCode`.
- **Giá trị**: `" o-101 "` là giá trị thô của `orderId`; `"150000"` là chuỗi, chưa phải số tiền được kiểm tra.
- **Kiểu dữ liệu ở biểu diễn nguồn**: `amountText` hiện là chuỗi JSON; sau chuẩn hóa có thể trở thành `BigDecimal` trong Java.
- **Quy tắc nghiệp vụ**: `orderId` không được rỗng; `status` chỉ nhận những giá trị đã công bố; tiền phải hợp lệ; ngày báo cáo phải có múi giờ xác định.

Cùng bản ghi đó có thể xuất hiện dưới nhiều biểu diễn:

| Biểu diễn | Bản ghi thường xuất hiện như | Thuộc tính thường xuất hiện như |
|---|---|---|
| JSON | Một object | Các cặp khóa/giá trị |
| CSV | Một dòng theo quy ước header | Các ô/cột; nhiều giá trị được đọc ban đầu là chuỗi |
| Bảng SQL | Một hàng (*row*) | Các cột có kiểu và ràng buộc |
| Java | Đối tượng, ví dụ một `record` hoặc class | Các thành phần `record`, trường hoặc getter |
| Event log | Một thông điệp/sự kiện có khóa và metadata | Trường payload cùng timestamp, offset hoặc các thuộc tính khác |

**Cần phân biệt hai nghĩa của “record”:** *record dữ liệu* là khái niệm chung; `record` trong Java là một cấu trúc ngôn ngữ để khai báo lớp mang dữ liệu. Bản ghi nguồn không bắt buộc phải được mô hình hóa bằng Java `record`.

### Bản ghi thực thể và bản ghi sự kiện

Hai bản ghi có vẻ giống nhau nhưng có ý nghĩa rất khác:

- **Thực thể/ảnh chụp trạng thái**: một hàng `orders` mô tả trạng thái hiện hành của đơn `O-101`.
- **Sự kiện**: một thông điệp `OrderPaid` nói rằng đơn `O-101` đã thanh toán tại thời điểm xác định.

Nếu một đơn có hai sự kiện khác nhau thì **hai sự kiện hợp lệ** có thể cùng `orderId`. Vì vậy, khóa `orderId` có thể là duy nhất ở bảng trạng thái đơn hàng, nhưng **không nhất thiết duy nhất ở luồng sự kiện**. Event thường cần `eventId` riêng, `eventType`, thời điểm xảy ra và có thể có `version` hoặc số thứ tự.

Khi quyết định “khử trùng”, “đếm số đơn”, “cập nhật trạng thái” hoặc “tổng hợp doanh thu”, phải ghi rõ đang tính trên **đơn**, **sự kiện** hay **dòng giao dịch tài chính**.

## 3. Kiểu dữ liệu: hình dạng và ý nghĩa

Kiểu dữ liệu mô tả những giá trị có thể biểu diễn và các phép toán hợp lệ. Tuy nhiên, **đúng kiểu chưa đủ để đúng nghiệp vụ**: số `-100` có thể hợp lệ với kiểu số, nhưng không hợp lệ nếu trường `amount` yêu cầu số tiền dương.

| Ý nghĩa | Java thường dùng | SQL/nguồn thường gặp | Lưu ý |
|---|---|---|---|
| Khóa định danh | `String`, đôi khi `UUID` | `VARCHAR`, `UUID` tùy DB | Là mã, không phải đại lượng để cộng/trừ |
| Số lượng/đếm | `int`, `long` | `INTEGER`, `BIGINT` | Kiểm tra giới hạn và nguy cơ tràn số |
| Tiền | `BigDecimal` | `DECIMAL(p,s)` / `NUMERIC` | Đơn vị tiền, scale, quy tắc làm tròn phải rõ |
| Tỷ lệ/xác suất | `BigDecimal` hoặc `double` theo yêu cầu | `DECIMAL` / `DOUBLE` | `double` là xấp xỉ nhị phân; cần cân nhắc độ chính xác |
| Trạng thái hữu hạn | Java `enum` | `VARCHAR` + `CHECK` hoặc enum DB | Giá trị lạ phải có chính sách xử lý |
| Ngày theo lịch | `LocalDate` | `DATE` | Không tự mang múi giờ hay giờ trong ngày |
| Thời điểm tuyệt đối | `Instant` | Timestamp có thông tin múi giờ theo DB | Cần quy ước định dạng, độ chính xác và cách chuyển ngày |
| Boolean | `boolean`/`Boolean` | `BOOLEAN` | `Boolean` có thể `null`, `boolean` không |
| Dữ liệu tùy chọn | Kiểu tham chiếu có thể `null`, hoặc mô hình riêng | Cột nullable | Thiếu, rỗng, `null` và không áp dụng có thể khác nghĩa |
| Danh sách/đối tượng lồng | `List<T>`, lớp/`record` | JSON/ARRAY/STRUCT tùy engine | Cần mô hình hóa kiểu phần tử, bậc lồng và giá trị thiếu |

### 3.1. Vì sao tiền cần `BigDecimal`?

Ví dụ:

```java
BigDecimal a = new BigDecimal("0.10");
BigDecimal b = new BigDecimal("0.20");
BigDecimal total = a.add(b); // 0.30
```

`double` thường không biểu diễn chính xác nhiều số thập phân, nên có thể gây sai lệch khi cộng hoặc so sánh tiền. Ngược lại, `BigDecimal` lưu giá trị thập phân nhưng vẫn cần công bố **đơn vị tiền**, **số chữ số thập phân chấp nhận** và **quy tắc làm tròn**.

Trong bài thực hành bên dưới, `amount` là **VND nguyên đơn vị**, do đó chuỗi hợp lệ chỉ gồm chữ số và giá trị phải lớn hơn 0. Đây là quy tắc **của ví dụ**, không phải quy tắc áp dụng cho mọi giao dịch tiền tệ. Nếu hệ thống nhận nhiều loại tiền tệ, `currency` phải là một thuộc tính bắt buộc và không được cộng trực tiếp các loại tiền khác nhau.

### 3.2. `Instant` khác `LocalDate` thế nào?

`Instant` biểu diễn một mốc thời gian trên trục UTC, ví dụ `2026-11-01T01:00:00Z`. `LocalDate` là một ngày lịch như `2026-11-01`, không chứa giờ hoặc múi giờ. Khi tính báo cáo theo ngày tại Việt Nam:

```java
Instant occurredAt = Instant.parse("2026-11-01T17:30:00Z");
LocalDate businessDate = occurredAt
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate();
// businessDate = 2026-11-02
```

Nếu lấy ngày UTC trực tiếp, kết quả là `2026-11-01`, khác ngày kinh doanh tại Việt Nam. Việc chọn múi giờ ảnh hưởng đến **khóa nhóm**, **cửa sổ thời gian** và số liệu báo cáo.

### 3.3. Kiểu dữ liệu nguồn không phải kiểu dữ liệu đã xác minh

Một giá trị JSON `"150000"` là chuỗi dù nhìn giống số. CSV cũng có thể chứa `"00123"` — có thể đó là **mã bưu chính**, không phải số 123. Vì vậy, chuyển kiểu phải dựa trên lược đồ và ý nghĩa trường, không dựa vào việc một chuỗi “trông giống số”.

Quy tắc chuẩn hóa cần quyết định rõ khi nào được tự sửa khoảng trắng hoặc chữ hoa/thường, khi nào phải trả lỗi. Đặc biệt, không tự chuyển ngày sai thành ngày hiện tại hoặc tiền sai thành `0` chỉ để pipeline chạy tiếp.

## 4. Lược đồ là một hợp đồng dữ liệu

**Lược đồ (schema)** mô tả cấu trúc dự kiến của bản ghi: tên trường, kiểu, bắt buộc/tùy chọn, đôi khi cả trường lồng nhau. Trong một pipeline đáng tin cậy, **hợp đồng dữ liệu** còn ghi rõ ý nghĩa nghiệp vụ, miền hợp lệ, khóa, quy tắc chuẩn hóa, cách xử lý lỗi và phiên bản.

Có thể phân thành ba cấp độ bổ sung cho nhau:

1. **Lược đồ nguồn:** dữ liệu đến từ JSON/CSV/SQL có những trường nào và được mã hóa ra sao.
2. **Lược đồ logic:** ứng dụng hiểu dữ liệu theo nghĩa nào, ví dụ `amount: BigDecimal` theo VND, `occurredAt: Instant` theo UTC.
3. **Lược đồ vật lý/đầu ra:** cấu trúc bảng, record, partition, index, hoặc kết quả `(businessDate, region, orderCount, revenue)`.

Ví dụ hợp đồng **sau chuẩn hóa** cho thực thể đơn hàng:

| Thuộc tính | Kiểu logic | Bắt buộc? | Ràng buộc và ý nghĩa |
|---|---|---|---|
| `orderId` | `String` | Có | Không rỗng; chuẩn hóa mã; duy nhất theo đơn trong snapshot |
| `customerId` | `String` | Có | Không rỗng; dùng làm khóa tra cứu khách hàng |
| `amount` | `BigDecimal` | Có | Số VND nguyên dương; không cộng khi chưa được xác minh |
| `status` | `Status` enum | Có | Trong ví dụ chỉ `PAID` hoặc `CANCELLED` |
| `occurredAt` | `Instant` | Có | Thời điểm xảy ra theo UTC; dùng quy tắc múi giờ khi tạo ngày báo cáo |
| `promoCode` | `String` hoặc `null` | Không | `null` nghĩa là không có mã khuyến mại; không ảnh hưởng phép cộng |

Bảng này là **schema + các điều kiện ngữ nghĩa**, chứ không chỉ danh sách tên cột.

### 4.1. Bắt buộc, `null`, vắng mặt và rỗng

Các trường hợp này cần được mô tả riêng khi nguồn hỗ trợ phân biệt:

- **Vắng mặt:** JSON không có khóa `promoCode`.
- **`null`:** JSON chứa `"promoCode": null`.
- **Chuỗi rỗng:** `"promoCode": ""`.
- **Khoảng trắng:** `"promoCode": "   "`.
- **Giá trị thật:** `"promoCode": "SALE10"`.

Nếu hợp đồng quy định cả bốn tình huống đầu đều có nghĩa **không áp dụng khuyến mại**, có thể chuẩn hóa thành `null`. Nhưng không nên áp dụng quy tắc đó cho `orderId` hoặc `amount` vì sẽ làm mất định danh hoặc tiền giao dịch.

Lưu ý: một số hệ quản trị dữ liệu xử lý chuỗi rỗng và `NULL` khác nhau; trình đọc CSV/JSON cũng có chính sách mặc định riêng. Pipeline phải công bố cách chuyển đổi để tránh cho cùng dữ liệu nhiều kết quả.

### 4.2. Cấp độ ràng buộc

Ràng buộc nên được phân loại để tránh trộn nhiệm vụ:

| Loại | Ví dụ | Vị trí thường kiểm tra |
|---|---|---|
| **Cấu trúc** | Có `orderId`, `amountText`; kiểu nguồn hợp lệ | Parser, schema validator |
| **Miền giá trị** | `amount > 0`, `status ∈ {PAID, CANCELLED}` | Validate sau parse |
| **Khóa** | `orderId` duy nhất trong bảng trạng thái đơn | Bộ chống trùng, ràng buộc bảng |
| **Tham chiếu** | `customerId` tồn tại trong tập khách hàng chọn làm chuẩn | `JOIN`/lookup hoặc ràng buộc DB |
| **Liên trường** | `refundedAmount ≤ paidAmount` nếu mô hình có hoàn tiền | Kiểm tra nghiệp vụ |
| **Thời gian** | `occurredAt` có thể diễn giải; cửa sổ dùng event time | Ingestion và window logic |
| **Đầu ra** | Một nhóm duy nhất cho mỗi `(businessDate, region)` | Aggregator và sink |

Lược đồ không thể luôn tự bảo đảm tất cả ràng buộc: một khai báo `String customerId` không chứng minh khách hàng tồn tại. Cần kiểm tra ở đúng tầng xử lý.

## 5. Bản ghi biến đổi qua từng chặng của pipeline

Một pipeline thường không dùng **cùng một lược đồ** từ đầu đến cuối. Mỗi phép toán tạo nên một lớp dữ liệu với điều kiện mạnh hơn hoặc hình dạng khác.

```mermaid
flowchart LR
    R["RawOrder<br/>chuỗi nguồn"] --> V["ValidatedOrder<br/>kiểu và quy tắc hợp lệ"]
    V --> F["PAID<br/>lọc theo nghiệp vụ"]
    F --> J["EnrichedOrder<br/>thêm khu vực bằng join"]
    J --> G["GroupKey + Totals<br/>ngày, khu vực, số đơn, doanh thu"]
    V -->|không hợp lệ| E["Dòng lỗi + mã lý do"]
    J -->|thiếu tham chiếu| E
```

| Chặng | Bản ghi mang theo | Điều kiện cần giữ |
|---|---|---|
| **Nguồn** `RawOrder` | Các chuỗi và thông tin như xuất hiện từ nguồn | Chưa kết luận là hợp lệ |
| **Chuẩn hóa/kiểm tra** `ValidatedOrder` | ID chuẩn hóa; tiền, trạng thái, thời điểm đã có kiểu | Không có trường bắt buộc bị thiếu/sai |
| **Lọc** | Chỉ các `ValidatedOrder` thỏa `status = PAID` | Không biến bản ghi hợp lệ nhưng bị lọc thành “bản ghi lỗi” |
| **Join** `EnrichedOrder` | Bổ sung `region` từ khách hàng tham chiếu | Khóa join đúng; số bản ghi thay đổi phải giải thích được |
| **Gom nhóm/tổng hợp** `(GroupKey, Totals)` | `businessDate`, `region`, `orderCount`, `revenue` | Một dòng cho mỗi khóa nhóm; không đếm nhầm hoặc cộng sai |

### 5.1. Khóa và lực lượng quan hệ (*cardinality*)

Mỗi `orderId` có thể định danh một đơn duy nhất; nhiều đơn có thể thuộc cùng `customerId`. Khi nối đơn với khu vực:

```text
orders.customerId  --(n:1 dự kiến)--> customers.customerId
       nhiều đơn                          một khách
```

Nếu bảng khách hàng có **hai dòng** cho cùng mã và thực hiện join một-nhiều, một đơn có thể sinh **hai dòng sau join**, làm tổng tiền bị nhân lên. Nếu khóa khách không khớp trong `inner join`, đơn sẽ biến mất khỏi báo cáo. Trước khi cộng tiền, cần xác định số dòng trước/sau join, tỷ lệ không khớp và tính duy nhất của khóa tham chiếu.

Với dữ liệu khách hàng có lịch sử thay đổi khu vực, chỉ join theo `customerId` có thể chưa đủ: cần quy định dùng khu vực hiện tại hay khu vực **có hiệu lực tại `occurredAt`**. Đó là thay đổi về **ngữ nghĩa mô hình dữ liệu**, không chỉ thay cú pháp SQL/Java.

### 5.2. Đầu ra cũng cần schema riêng

Ví dụ báo cáo doanh thu theo ngày và khu vực:

```text
GroupKey:
  businessDate : LocalDate  (ngày theo Asia/Ho_Chi_Minh)
  region       : String     (không rỗng)

Totals:
  orderCount   : long       (>= 0)
  revenue      : BigDecimal (VND, >= 0)
```

**Khóa duy nhất đầu ra** thường là `(businessDate, region)`, có thể kèm `runId`, `snapshotId` hoặc phiên bản nếu báo cáo cho phép lưu lịch sử nhiều lần chạy. Khi ghi vào database, khóa này liên quan trực tiếp đến xử lý chạy lại an toàn (`UPSERT` hoặc ghi đè phiên bản đúng).

## 6. Thực hành Java 17: dùng kiểu dữ liệu để bảo vệ hợp đồng

Ví dụ này dùng **Java Collections và Stream API** để triển khai một phần pipeline `DATA_PROCESSING`. Mỗi lần biến đổi tạo một kiểu bản ghi rõ ràng.

**Chính sách của ví dụ:** ID được `strip()` và viết hoa; số tiền là VND nguyên dương; thời gian nguồn là ISO-8601 UTC; trạng thái có hai giá trị; `promoCode` là tùy chọn. Đơn thiếu khóa khách hàng tham chiếu không được tính vào báo cáo và phải được đối soát riêng. Dữ liệu ví dụ không chứa `orderId` trùng; ở dữ liệu thực, cần thêm hợp đồng chống trùng/phiên bản trước khi tổng hợp.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class DataModelDemo {
    record RawOrder(String orderId, String customerId, String amountText,
                    String status, String occurredAt, String promoCode) {}

    enum Status { PAID, CANCELLED }

    record ValidatedOrder(String orderId, String customerId,
                          BigDecimal amount, Status status,
                          Instant occurredAt, String promoCode) {}

    record EnrichedOrder(LocalDate businessDate, String region,
                         BigDecimal amount) {}

    record GroupKey(LocalDate businessDate, String region) {}

    record Totals(long orderCount, BigDecimal revenue) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(ValidatedOrder order) implements ParseResult {}
    record Rejected(String reason) implements ParseResult {}

    static String normalizeCode(String value) {
        if (value == null || value.isBlank()) return null;
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawOrder raw) {
        if (raw == null) return new Rejected("NULL_RECORD");

        String orderId = normalizeCode(raw.orderId());
        String customerId = normalizeCode(raw.customerId());
        String statusText = normalizeCode(raw.status());
        String promoCode = normalizeCode(raw.promoCode()); // có thể null

        if (orderId == null) return new Rejected("MISSING_ORDER_ID");
        if (customerId == null) return new Rejected("MISSING_CUSTOMER_ID");
        if (statusText == null
                || !(statusText.equals("PAID")
                     || statusText.equals("CANCELLED"))) {
            return new Rejected("INVALID_STATUS");
        }
        if (raw.amountText() == null) return new Rejected("MISSING_AMOUNT");

        // Ví dụ quy định VND nguyên đơn vị; các đồng tiền khác cần schema khác.
        String money = raw.amountText().strip();
        if (!money.matches("[0-9]+"))
            return new Rejected("INVALID_AMOUNT");
        BigDecimal amount = new BigDecimal(money);
        if (amount.signum() <= 0)
            return new Rejected("INVALID_AMOUNT");

        if (raw.occurredAt() == null || raw.occurredAt().isBlank())
            return new Rejected("MISSING_TIMESTAMP");
        try {
            Instant timestamp = Instant.parse(raw.occurredAt().strip());
            return new Accepted(new ValidatedOrder(
                orderId, customerId, amount,
                Status.valueOf(statusText), timestamp, promoCode));
        } catch (DateTimeParseException ex) {
            return new Rejected("INVALID_TIMESTAMP");
        }
    }

    public static void main(String[] args) {
        List<RawOrder> input = List.of(
            new RawOrder(" o-101 ", " c01 ", "150000", " paid ",
                "2026-11-01T01:00:00Z", ""),
            new RawOrder("O-102", "C02", "90000", "PAID",
                "2026-11-01T01:05:00Z", null),
            new RawOrder("O-103", "C01", "200000", "CANCELLED",
                "2026-11-01T01:10:00Z", "FALL"),
            new RawOrder("O-104", "C99", "40000", "PAID",
                "2026-11-01T01:15:00Z", null),
            new RawOrder("O-105", "C02", "abc", "PAID",
                "2026-11-01T01:20:00Z", null),
            new RawOrder("O-106", "C02", "60000", "PAID",
                "not-a-timestamp", null)
        );

        Map<String, String> regionByCustomer = Map.of(
            "C01", "Bắc", "C02", "Nam"
        );
        List<ValidatedOrder> valid = new ArrayList<>();
        List<String> rejected = new ArrayList<>();

        // Parse và kiểm tra từng bản ghi, giữ mã lỗi để đối soát.
        for (int i = 0; i < input.size(); i++) {
            ParseResult result = parse(input.get(i));
            if (result instanceof Accepted accepted) {
                valid.add(accepted.order());
            } else if (result instanceof Rejected error) {
                rejected.add("row=" + (i + 1) + " " + error.reason());
            }
        }

        List<ValidatedOrder> paid = valid.stream()
            .filter(order -> order.status() == Status.PAID)
            .toList();

        ZoneId reportingZone = ZoneId.of("Asia/Ho_Chi_Minh");
        List<EnrichedOrder> joined = paid.stream()
            .filter(order -> regionByCustomer.containsKey(order.customerId()))
            .map(order -> new EnrichedOrder(
                order.occurredAt().atZone(reportingZone).toLocalDate(),
                regionByCustomer.get(order.customerId()),
                order.amount()))
            .toList();

        Map<GroupKey, Totals> report = joined.stream().collect(
            Collectors.groupingBy(
                row -> new GroupKey(row.businessDate(), row.region()),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    row -> new Totals(1L, row.amount()),
                    (a, b) -> new Totals(
                        a.orderCount() + b.orderCount(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        System.out.printf(
            "raw=%d valid=%d invalid=%d paid=%d joined=%d unmatched=%d groups=%d%n",
            input.size(), valid.size(), rejected.size(), paid.size(),
            joined.size(), paid.size() - joined.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().businessDate())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | %d | %s%n",
                entry.getKey().businessDate(),
                entry.getKey().region(),
                entry.getValue().orderCount(),
                entry.getValue().revenue().toPlainString()));

        rejected.forEach(System.out::println);
    }
}
```

**Kết quả dự kiến:**

```text
raw=6 valid=4 invalid=2 paid=3 joined=2 unmatched=1 groups=2
2026-11-01 | Bắc | 1 | 150000
2026-11-01 | Nam | 1 | 90000
row=5 INVALID_AMOUNT
row=6 INVALID_TIMESTAMP
```

Nhìn theo các lược đồ kế tiếp:

- `RawOrder` chứa sáu bản ghi; nhiều thuộc tính vẫn ở dạng chuỗi chưa được xác minh.
- `ValidatedOrder` chứa bốn bản ghi. `O-105` sai kiểu/định dạng tiền, `O-106` sai thời gian nên được ghi nhận vào danh sách lỗi.
- Lọc trạng thái giữ ba bản ghi `PAID`; `O-103` là đơn hợp lệ nhưng không thuộc báo cáo này.
- `EnrichedOrder` có hai bản ghi sau `join`; `O-104` không có `customerId=C99` trong dữ liệu tham chiếu và được đếm là `unmatched=1`.
- `Map<GroupKey, Totals>` có hai nhóm: Bắc `150000` VND và Nam `90000` VND.

**Đối soát số lượng**: `6 = 2 bản ghi lỗi + 1 đơn không PAID + 1 thiếu tham chiếu + 2 đơn được tổng hợp`. **Đối soát doanh thu**: `SUM(revenue) = 150000 + 90000 = 240000`. Số tiền `40000` của `O-104` chưa được tính vì hợp đồng ví dụ dùng `inner join` với khu vực có tham chiếu. Trong sản phẩm thật, bản ghi thiếu tham chiếu cần được ghi vào luồng lỗi hoặc nhóm chờ xử lý, kèm thông tin truy nguyên.

**Giới hạn:** `record` Java là lớp mang dữ liệu tiện lợi nhưng không tự thực thi đầy đủ các ràng buộc schema. `ValidatedOrder` chỉ an toàn khi được tạo thông qua hàm `parse` hoặc một factory/constructor có kiểm tra; mã khác vẫn có thể gọi constructor trực tiếp với giá trị không hợp lệ. Ở hệ thống sản xuất, cần bảo đảm bất biến tại ranh giới tạo đối tượng, tránh cho code bỏ qua validation.

## 7. Khi dữ liệu không khớp lược đồ

Các bất thường cần được xử lý **trước khi** phép tính làm mất dấu bản ghi:

| Trường hợp | Ví dụ | Hành động có thể chọn | Tác động cần ghi nhận |
|---|---|---|---|
| Thiếu bắt buộc | `orderId=null` | Cách ly, trả mã lỗi | Không nhận diện được đơn |
| Sai định dạng | `amountText="abc"` | Cách ly, không tự gán `0` | Có thể mất doanh thu nếu âm thầm bỏ |
| Giá trị ngoài miền | `status="UNKNOWN"` | Cách ly hoặc mở rộng schema có kiểm soát | Tránh lọc nhầm trạng thái |
| Trùng khóa | Hai bản cùng `orderId` | Chống trùng/chọn version theo hợp đồng | Không cộng hai lần một đơn |
| Thiếu tham chiếu | `C99` chưa có trong bảng khách | Cách ly hoặc nhóm `UNKNOWN` nếu hợp đồng cho phép | `inner join` có thể làm giảm số dòng |
| Cột mới ở nguồn | Có thêm `currency` | Kiểm tra tương thích, cập nhật parser | Có thể đổi ý nghĩa tiền và cách tổng hợp |
| Thời gian có định dạng mới | ISO UTC sang chuỗi giờ địa phương | Nâng phiên bản parser và quy tắc múi giờ | Nguy cơ sai ngày/cửa sổ |

Không nên gom mọi lỗi vào một hàm trả `null` rồi bỏ đi bằng `filter(Objects::nonNull)` mà không có số liệu. Với dữ liệu lớn, nên giữ **mã lỗi**, định danh nguồn, thời điểm nhận, phiên bản schema, vị trí bản ghi và chính sách phát lại. Luồng lỗi phải được giám sát; việc bỏ dữ liệu có thể làm số liệu báo cáo khác thực tế.

## 8. Tiến hóa lược đồ và tương thích phiên bản

Lược đồ có thể thay đổi khi nghiệp vụ mở rộng. Ví dụ phiên bản đầu chỉ xử lý VND; phiên bản tiếp theo cần trường `currency`.

```text
Schema v1:
  orderId, customerId, amount, status, occurredAt

Schema v2:
  orderId, customerId, amount, currency, status, occurredAt, promoCode?
```

Đây không chỉ là “thêm cột”: nếu `amount` bây giờ có thể là USD và VND, pipeline **không được `SUM(amount)` qua nhiều đơn vị tiền** nếu chưa đổi hoặc chuẩn hóa đơn vị theo tỷ giá và thời điểm quy định. Đối với bản ghi v1, chỉ có thể gán `currency=VND` mặc định nếu hợp đồng v1 **bảo đảm toàn bộ số tiền trước đó đều là VND**.

| Thay đổi | Rủi ro | Phương án kiểm soát |
|---|---|---|
| Thêm trường tùy chọn | Consumer cũ không nhận trường mới hoặc parser nghiêm ngặt từ chối | Kiểm tra khả năng bỏ qua trường lạ, dùng default phù hợp |
| Thêm trường bắt buộc | Bản ghi cũ thiếu trường và không parse được | Mở phiên bản, migration hoặc giai đoạn chuyển tiếp |
| Đổi tên trường | Consumer vẫn tìm tên cũ | Thêm alias/adapter hoặc triển khai song song theo phiên bản |
| Đổi kiểu `String` → `Decimal` | Dữ liệu cũ có dấu phân cách, chuỗi sai định dạng | Chuẩn hóa được kiểm soát, thống kê lỗi chuyển đổi |
| Đổi ý nghĩa của trường | Tên/kiểu không đổi nhưng số tiền chuyển từ đơn vị đồng sang xu | Cần version hợp đồng và migration rõ ràng |
| Đổi khóa nhóm | Báo cáo trước và sau có số nhóm khác nhau | Version hóa kết quả và giải thích kỳ so sánh |

**Backward compatibility** và **forward compatibility** là quan hệ giữa **phiên bản schema, writer và reader**, không thể kết luận chỉ từ việc có thêm hoặc bớt một trường. Với JSON, Avro, Protobuf, schema registry hoặc SQL, chi tiết tương thích phụ thuộc định dạng, quy tắc default và cấu hình của hệ thống. Phải kiểm tra **consumer thực tế**, không chỉ kiểm tra file schema cú pháp hợp lệ.

Trong luồng streaming chạy lâu, có thể tồn tại **nhiều phiên bản thông điệp cùng lúc** vì sự kiện cũ còn trong log. Consumer cần biết cách đọc dữ liệu theo version hoặc có giai đoạn chuyển đổi, tránh crash khi replay. Khi viết lại kết quả batch, nên ghi `schemaVersion` và `contractVersion` để nhận diện quy tắc nào đã tạo báo cáo.

## 9. Mô hình dữ liệu trong batch, streaming và xử lý phân tán

**Cùng một bản ghi và lược đồ logic** có thể được vận hành theo những cách khác nhau. Mỗi môi trường bổ sung ràng buộc riêng:

| Khía cạnh | Batch | Streaming | Phân tán |
|---|---|---|---|
| **Đầu vào** | Tập hữu hạn, thường theo file/snapshot | Sự kiện đến liên tục, có thể mang nhiều phiên bản | Dữ liệu được phân vùng qua nhiều worker/nút |
| **Khóa bản ghi** | Khử trùng theo snapshot đã chọn | Phân biệt `eventId` và khóa thực thể; phải quản lý replay | Cần định tuyến cùng khóa nhất quán |
| **Thời gian** | Chọn phạm vi ngày của lô, xác định snapshot | Event time, processing time, window, dữ liệu đến trễ | Phải thống nhất múi giờ, clock và cửa sổ giữa các nút |
| **Trạng thái** | Có thể giữ `Map` trong một lần chạy | State theo khóa và cửa sổ; cần retention/checkpoint | State chia theo partition; cần khôi phục và xử lý skew |
| **Lỗi** | Tập bản ghi sai cho mỗi `runId` | Side output/dead-letter, retry, replay | Gom báo cáo lỗi từ các phân vùng |
| **Tính đúng** | Kết quả tái lập với cùng snapshot/schema | Xử lý sự kiện trùng và kết quả cập nhật muộn | Kết hợp kết quả phải giữ đúng phép cộng/đếm và khóa nhóm |

### 9.1. Event time và cửa sổ

Nếu muốn tính doanh thu mỗi năm phút, cần ghi trong schema đầu vào trường thời gian đáng tin cậy như `occurredAt`. Một bản ghi có `occurredAt=08:59` nhưng được xử lý lúc `09:03` nên thuộc cửa sổ `[08:55,09:00)` khi dùng **event time**, không tự động thuộc cửa sổ của thời điểm xử lý.

**Watermark** và chính sách *late events* xác định điều kiện công bố, cập nhật hoặc loại dữ liệu đến muộn. `LocalDate` đơn thuần không đủ để chia cửa sổ năm phút; phải có timestamp đủ độ chính xác và múi giờ/giờ hệ thống nhất quán.

### 9.2. State và backpressure

Một `Map<GroupKey, Totals>` tăng theo số nhóm, không nhất thiết theo số bản ghi. Tuy nhiên, khi số khách hàng/khóa/cửa sổ tăng liên tục, state có thể lớn đến mức vượt giới hạn RAM. Streaming engine có thể dùng state backend, checkpoint hoặc lưu trữ ngoài bộ nhớ; chính sách TTL có thể loại state cũ nhưng cũng thay đổi khả năng xử lý sự kiện trễ.

Nếu sự kiện đến nhanh hơn tốc độ validate/join/aggregate, hệ thống cần **backpressure hoặc điều tiết nguồn**, theo dõi queue lag, độ trễ xử lý, số khóa trạng thái và tỷ lệ lỗi. Một API Java `Stream<T>` hoặc `parallelStream()` tự nó không có cơ chế phân phối checkpoint, replay và state qua nhiều máy.

### 9.3. Kiểu dữ liệu quyết định phép tổng hợp phân tán

Các phép tổng hợp như `COUNT` và cộng `BigDecimal` có thể tính từng phần rồi kết hợp, miễn là các nút dùng **cùng đơn vị, quy tắc lọc, khóa nhóm và độ chính xác**. Nếu một nút dùng UTC còn nút khác dùng giờ Việt Nam, kết quả nhóm ngày có thể sai dù mỗi nút tính đúng tại chỗ.

Với `AVG`, cần truyền **(sum, count)** để hợp nhất, thay vì lấy trung bình các giá trị trung bình của từng partition khi kích thước partition khác nhau. Với join lớn, dữ liệu thường phải shuffle theo khóa và cần kiểm tra khóa tham chiếu không nhân bản dòng.

## 10. Kiểm chứng mô hình dữ liệu trước khi xuất kết quả

Để báo cáo có thể giải thích và chạy lại, nên kiểm tra cả **schema**, **ý nghĩa bản ghi** và **bất biến của pipeline**:

1. **Kiểu trường:** parse `amount`, `occurredAt` và `status` theo quy tắc; thử `null`, rỗng, sai định dạng và ngoài miền giá trị.
2. **Định danh:** `orderId`, `eventId` và `customerId` có phạm vi duy nhất được công bố; thống kê bản ghi trùng hoặc xung đột phiên bản.
3. **Múi giờ:** thử thời điểm sát nửa đêm UTC và Việt Nam để xác minh `businessDate`.
4. **Sau filter:** bản ghi được giữ đều thỏa `PAID`; bản hợp lệ không PAID được đếm riêng.
5. **Sau join:** thống kê số khóa không khớp và có nhiều kết quả; số tiền biến mất hoặc nhân lên phải giải thích được.
6. **Sau group:** tổng `orderCount` bằng số bản ghi đã đưa vào tổng hợp; tổng `revenue` bằng tổng tiền trên chính tập bản ghi ấy.
7. **Phiên bản:** thử bản ghi theo schema cũ/mới; đọc và replay được dữ liệu đã lưu.
8. **Ghi đầu ra:** khóa nhóm duy nhất, lựa chọn `UPSERT`/ghi đè phù hợp, không nhân đôi kết quả khi chạy lại.
9. **Vận hành:** theo dõi `input_count`, `invalid_count`, `unmatched_count`, lag, state size, backpressure và lỗi sink; gắn với `runId`/snapshot/schema version.

Ví dụ ở phần Java có các đẳng thức:

```text
raw_count = invalid_count + valid_count
          = 2 + 4 = 6

valid_count = not_paid_count + paid_count
            = 1 + 3 = 4

paid_count = unmatched_count + joined_count
           = 1 + 2 = 3

SUM(output.orderCount) = joined_count = 2
SUM(output.revenue) = 150000 + 90000 = 240000 VND
```

Các phép kiểm trên đúng theo hợp đồng ví dụ vì `join` là n:1 với khóa khách hàng duy nhất và các nhánh xử lý không chồng nhau. Nếu dùng `left join`, join một-nhiều hoặc tách một đơn thành nhiều dòng, công thức đối soát phải thay đổi theo mô hình.

## 11. Các lỗi mô hình dữ liệu dễ gặp

- **Chỉ mô tả trường mà không mô tả ý nghĩa:** `amount` là số nhưng không rõ VND hay USD, số trước hay sau thuế.
- **Lấy kiểu nguồn làm kiểu chuẩn:** giữ ngày và tiền ở dạng `String` suốt pipeline khiến lỗi chỉ lộ ra khi tổng hợp.
- **Nhầm khóa sự kiện với khóa đơn hàng:** khử trùng mọi bản ghi theo `orderId` có thể làm mất các sự kiện cập nhật hợp lệ.
- **Tự thay thiếu bằng mặc định:** biến giá trị `null` của tiền thành `0` làm báo cáo thiếu doanh thu.
- **Bỏ qua `NULL` trong join:** inner join có thể làm mất bản ghi mà không có cảnh báo.
- **Trộn thời điểm và ngày:** nhóm `Instant` theo ngày UTC trong khi yêu cầu báo cáo theo giờ địa phương.
- **Đổi schema mà không đổi hợp đồng:** thêm tiền tệ hoặc thay ý nghĩa trường nhưng tiếp tục `SUM` như cũ.
- **Mặc định dữ liệu cùng khóa chỉ có một dòng:** join với bảng tham chiếu không duy nhất có thể nhân doanh thu.
- **Cho rằng kiểu Java bảo vệ mọi bất biến:** constructor, nguồn dữ liệu khác hoặc serialization có thể tạo trạng thái chưa qua kiểm tra.
- **Quên lưu phiên bản nguồn và lược đồ:** không thể giải thích vì sao hai lần chạy cho số liệu khác nhau.

## 12. Câu hỏi và bài tập

1. Phân biệt **bản ghi**, **thuộc tính**, **giá trị**, **kiểu dữ liệu** và **lược đồ** bằng ví dụ đơn hàng có `orderId=O-101`.
2. Một nguồn gửi `amountText="00123"` và `customerId="00123"`. Vì sao hai chuỗi có cùng ký tự nhưng nên được xử lý thành các kiểu/ý nghĩa khác nhau?
3. `"promoCode": null` khác gì JSON thiếu hẳn `promoCode`? Trong hoàn cảnh nào có thể chuẩn hóa cả hai về cùng một trạng thái?
4. Tại sao `2026-11-01T17:30:00Z` thuộc ngày `2026-11-02` khi báo cáo theo giờ Việt Nam?
5. Nếu bảng tham chiếu chứa hai bản khách hàng có cùng `customerId`, phép join và doanh thu sẽ thay đổi thế nào? Cần bổ sung ràng buộc nào?
6. Nếu schema v2 bổ sung `currency`, pipeline v1 đang cộng toàn bộ `amount` cần sửa những hợp đồng và phép kiểm nào?
7. Một hệ thống streaming nhận lại sự kiện sau khi checkpoint. Phải phân biệt `eventId`, `orderId` và phiên bản ra sao để vừa tránh đếm trùng vừa không bỏ cập nhật hợp lệ?
8. Viết thêm một trường `sourceId` cho `RawOrder`, cập nhật hợp đồng và mô tả cách thống kê lỗi theo từng nguồn mà không làm thay đổi số tiền hợp lệ.

**Ghi nhớ:** **Bản ghi** là đơn vị dữ liệu; **thuộc tính** là thông tin của bản ghi; **kiểu dữ liệu** quy định cách biểu diễn; **lược đồ** quy định cấu trúc và là nền tảng để đặt **hợp đồng xử lý**. Mỗi bước chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp có thể đổi lược đồ hoặc điều kiện hợp lệ. Dù dùng Java Collections/Stream API, batch, streaming hay hệ thống phân tán, hãy giữ nguyên định nghĩa nghiệp vụ, quản lý phiên bản và kiểm chứng kết quả theo từng ranh giới dữ liệu.
