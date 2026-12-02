# Phân biệt phép biến đổi mất thông tin với phép có thể đảo ngược

> **Biến đổi dữ liệu · DATA_PROCESSING** — Trong một pipeline, dữ liệu đi qua các phép **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** trước khi trở thành báo cáo. Mỗi phép có thể thay đổi cách biểu diễn, cấu trúc hoặc lượng thông tin. Có phép **khôi phục được giá trị đầu vào**, có phép **chỉ khôi phục được nếu kèm thông tin bổ sung**, và có phép **mất thông tin nên không thể suy ra dữ liệu gốc từ đầu ra**. Hiểu sự khác biệt này giúp thiết kế pipeline Java Collections/Stream API có thể kiểm chứng, chạy lại và mở rộng sang batch, streaming hoặc xử lý phân tán.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tính **đảo ngược** (*reversibility*), tính **một-một** (*injectivity*) và sự khác nhau giữa *khôi phục dữ liệu* với *tính lại kết quả*.
2. Phân loại các thao tác thường gặp: đổi kiểu, chuẩn hóa chuỗi, làm tròn, lọc, chiếu cột, làm phẳng, khử trùng, join, gom nhóm, sắp xếp và tổng hợp.
3. Thiết kế hợp đồng dữ liệu cho phép biến đổi có thể đảo ngược trong **miền đầu vào được công bố**.
4. Dùng `BigDecimal` và `long` để chuyển đổi số tiền theo đơn vị nhỏ nhất mà không làm tròn ngoài ý muốn; nhận ra phép chuyển chuỗi thô sang giá trị chuẩn hóa có thể mất định dạng gốc.
5. Viết pipeline Java 17 sử dụng `List`, `Map`, `Stream API` và lưu thông tin đối soát khi các bước làm giảm số bản ghi.
6. Xác định khi nào cần **giữ bản ghi gốc, lineage, phiên bản, side output hoặc changelog** để khôi phục/truy vết trong batch, streaming và xử lý phân tán.

## 2. “Đảo ngược” chính xác nghĩa là gì?

Gọi một phép biến đổi là \(T: X \to Y\). Trong một miền dữ liệu đã chọn, phép biến đổi **có thể đảo ngược về mặt thông tin** khi tồn tại phép \(R\) sao cho:

\[
R(T(x)) = x \quad \text{với mọi } x \in X
\]

Nói cách khác, từ **đầu ra** có thể khôi phục **đúng đầu vào đã quy định**, không phải chỉ tạo ra một đầu vào nào đó có cùng kết quả. Điều kiện cần là \(T\) phải **một-một** trên miền \(X\): hai đầu vào khác nhau không được tạo cùng một đầu ra.

Ví dụ một phép đổi đơn vị trên số nguyên:

```text
Đầu vào:  250 cent
Biến đổi: cent -> giá trị USD theo thập phân
Đầu ra:   2.50 USD
Đảo:      2.50 USD -> 250 cent
```

Nếu cả hai phía đều tuân thủ **cùng đơn vị, giới hạn giá trị và độ chính xác**, có thể chuyển đổi ngược. Nhưng phép `trim` hay `strip` không thể từ `" A "` khôi phục được chuỗi ban đầu khi đầu ra chỉ còn `"A"`: chuỗi `"A"` và `" A "` đã nhập thành cùng một giá trị.

### Ba câu hỏi trước khi kết luận có thể đảo ngược

- **Miền dữ liệu là gì?** Phép `toUpperCase` có thể đảo ngược bằng chính nó nếu đầu vào **đã bị giới hạn ở chữ hoa chuẩn**, nhưng không đảo ngược được chữ hoa/thường tùy ý.
- **Cần khôi phục những gì?** Khôi phục **giá trị số tiền** có thể khả thi dù không khôi phục được **cách viết chuỗi nguồn**, ví dụ `"0100.50"` so với `"100.50"`.
- **Có được dùng metadata hoặc dữ liệu đã lưu thêm không?** Khi biết bản ghi gốc từ một kho lưu trữ khác, ta có thể **tra lại nguồn**; điều đó không chứng minh phép biến đổi tự nó có phép đảo từ đầu ra đơn lẻ.

Một phép có thể đảo ngược trong phạm vi hẹp hơn so với phạm vi tổng quát. Ví dụ `square(x) = x*x` không một-một trên mọi số nguyên vì `-3` và `3` cùng cho `9`, nhưng có thể đảo ngược khi miền đầu vào chỉ gồm **số nguyên không âm** và giá trị đủ lớn để không tràn.

## 3. Bảng phân loại các phép biến đổi thường dùng

| Phép xử lý | Ví dụ | Có thể đảo ngược khi nào? | Thông tin có nguy cơ mất |
|---|---|---|---|
| **Đổi biểu diễn chính xác** | Số cent `long` ↔ `BigDecimal` theo scale cố định | Hai chiều giữ đủ miền giá trị, đơn vị và không làm tròn | Không mất **giá trị**, nhưng có thể mất cách viết ban đầu |
| **Đổi thứ tự cột** | `(id, amount) → (amount, id)` | Vẫn giữ đầy đủ các trường và ánh xạ xác định | Không mất nếu không bỏ trường |
| **Đổi tên trường** | `customerId → customer_id` | Có mapping tên và không trùng trường đích | Tên gốc nếu không lưu quy tắc |
| **Chuẩn hóa chuỗi** | `" a1 " → "A1"` | Chỉ khi miền đầu vào đã ở dạng chuẩn hoặc giữ chuỗi thô | Khoảng trắng, chữ hoa/thường, biểu diễn gốc |
| **Làm tròn/cắt số** | `10.245 → 10.25` | Thường không từ kết quả đơn lẻ | Phần thập phân đã làm tròn |
| **Cắt thời gian** | `Instant → LocalDate` | Không, trừ khi giữ thêm thời gian/múi giờ đủ để phục hồi | Giờ, phút, giây, độ chính xác, múi giờ |
| **Chọn trường (projection)** | `(id, region, amount) → (region, amount)` | Chỉ nếu trường bị bỏ suy ra duy nhất được trên miền đã định nghĩa | `id` và các thuộc tính bị bỏ |
| **Lọc** | Chỉ giữ `PAID` | Không từ đầu ra đơn lẻ nếu có bản ghi bị loại | Bản ghi không thỏa điều kiện |
| **Khử trùng** | Hai bản ghi cùng `eventId` → một | Không từ đầu ra đơn lẻ nếu cần biết số lần và nội dung lặp | Số bản sao, thứ tự và các phiên bản xung đột |
| **Làm phẳng** | Một `Order` có `items` → nhiều `Line` | Cần khóa cha, thứ tự và cách biểu diễn collection rỗng để ghép lại | Quan hệ cha–con, thứ tự, cha không có item |
| **Join** | `orders JOIN customers` | Tùy kiểu join, tính duy nhất của khóa và trường giữ lại | Bản ghi không khớp, trường nguồn, bản sao do join nhiều-một/một-nhiều |
| **Sắp xếp** | `[B,A] → [A,B]` | Nếu chỉ giữ mảng đã sắp thì không biết thứ tự cũ; cần chỉ số gốc | Thứ tự ban đầu |
| **Gom nhóm/tổng hợp** | `(day,region) → COUNT,SUM` | Nói chung không, trừ khi vẫn giữ đủ chi tiết để tái tạo | Các bản ghi góp vào từng nhóm |
| **Băm một chiều** | `id → hash(id)` | Không phải phép đảo tổng quát từ giá trị hash | Giá trị gốc, do nhiều đầu vào có thể cùng mã băm |

Cần phân biệt **thuộc tính của phép toán** với **cách một hệ thống hiện thực nó**. Một phép lọc vẫn mất thông tin dù được viết bằng `Stream.filter`, SQL `WHERE` hay operator của Apache Flink. Ngược lại, đổi đơn vị chính xác có thể giữ nguyên giá trị trong Java, SQL hoặc trong một bước pipeline phân tán nếu mọi nơi cùng dùng hợp đồng đơn vị/độ chính xác.

## 4. Chuẩn hóa dữ liệu: đúng nghiệp vụ nhưng có thể mất biểu diễn nguồn

Giả sử nguồn gửi những mã sau:

```text
Raw: " c01 "   "C01"   "c01"
Normalize: strip() + uppercase(Locale.ROOT)
Clean: "C01"   "C01"   "C01"
```

Khi ba giá trị thô trở thành một giá trị chuẩn, không có hàm nào chỉ nhận `"C01"` rồi xác định được đầu vào là dòng nào. Tính **mất thông tin** này thường **có chủ đích**: hệ thống quan tâm mã khách hàng chuẩn, không quan tâm khoảng trắng dư.

Tuy nhiên, quy tắc chuẩn hóa cần định nghĩa:

1. **Kiểu và miền giá trị:** mã định danh là chuỗi, không được tự chuyển `"00123"` thành số `123`.
2. **Quy tắc chuyển đổi:** `strip`, chuẩn hóa Unicode, chữ hoa/thường, `Locale` cụ thể.
3. **Va chạm khóa:** nếu hai giá trị nguồn khác nhau chuẩn hóa thành cùng khóa, chúng là bản lặp hay hai thực thể hợp lệ bị gộp nhầm?
4. **Thông tin truy nguyên:** nếu cần xử lý khiếu nại hoặc sửa dữ liệu, giữ raw value hoặc tham chiếu tới bản ghi gốc.
5. **Version:** thay đổi thuật toán chuẩn hóa có thể thay đổi khóa join hoặc kết quả khử trùng.

Tương tự, `LocalDate` không thể lưu lại giờ giao dịch đã bỏ. Ví dụ `2026-11-01T00:05:00Z` và `2026-11-01T18:05:00Z` có thể cùng hoặc khác ngày theo múi giờ kinh doanh, nhưng khi chỉ giữ ngày thì không đủ dữ liệu để tái tạo `Instant` gốc. **Event time** cần giữ dưới dạng timestamp nếu pipeline streaming còn phải nhóm theo cửa sổ phút/giây.

### Phân biệt khôi phục ý nghĩa và khôi phục byte

```text
Raw text:  "00100.50"
Parsed value: BigDecimal(100.50)
Cents:    10050
Reformatted text: "100.50"
```

Giá trị tiền vẫn được bảo toàn, nhưng các ký tự `"00"` ban đầu đã mất. Nếu yêu cầu là báo cáo doanh thu, điều này thường chấp nhận được. Nếu yêu cầu là **chứng minh file nguồn nguyên văn** hoặc kiểm tra chữ ký của payload, phải lưu dữ liệu thô, không thể tái dựng từ `BigDecimal`.

## 5. Một phép đổi đơn vị chính xác có thể đảo ngược

Với tiền có đúng **hai chữ số thập phân**, ta có thể quy định miền đầu vào là **số tiền có thể biểu diễn thành số nguyên cent trong `long`**. Khi đó:

\[
\text{amount} = \frac{\text{minorUnits}}{100}
\]

Ví dụ Java 17:

```java
import java.math.BigDecimal;

static BigDecimal fromCents(long cents) {
    return BigDecimal.valueOf(cents, 2);
}

static long toCents(BigDecimal value) {
    return value.movePointRight(2).longValueExact();
}

// Đầu vào chính xác.
long original = 10050L;
BigDecimal amount = fromCents(original); // 100.50
long restored = toCents(amount);         // 10050

if (restored != original) {
    throw new AssertionError("Lost value");
}
```

`longValueExact()` từ chối các giá trị không thể biểu diễn thành số nguyên `long` sau khi nhân 100; ví dụ `10.005` không thể đổi sang cent nguyên theo hợp đồng này. Điều này **tốt hơn làm tròn âm thầm** khi hệ thống cần giữ đúng giá trị.

Cần chú ý:

- Đây là **đổi giá trị số học**, không bảo đảm phục hồi chuỗi nguyên văn `"0100.50"`.
- `BigDecimal.equals` còn xét scale; `100.5` và `100.50` có thể không `equals` nhưng **bằng nhau về mặt số học** theo `compareTo`. Khả năng đảo ngược phải nói rõ đang so sánh **giá trị** hay **biểu diễn**.
- Nếu tiền tệ không có hai chữ số thập phân, hoặc giá trị đã bao gồm thuế/phí với nhiều chữ số hơn, không được áp dụng scale 2 theo thói quen.
- `long` có giới hạn; khi tổng tiền lớn phải dùng phép cộng kiểm tra tràn hoặc một kiểu có miền lớn hơn. Hợp đồng cần mô tả cả **đơn vị** lẫn **giới hạn giá trị**.

### Làm tròn là mất thông tin

```java
BigDecimal a = new BigDecimal("10.241");
BigDecimal b = new BigDecimal("10.244");

BigDecimal ra = a.setScale(2, java.math.RoundingMode.HALF_UP);
BigDecimal rb = b.setScale(2, java.math.RoundingMode.HALF_UP);

// ra = rb = 10.24
```

Cả hai đầu vào khác nhau đều cho kết quả `10.24`. Không thể biết đã làm tròn từ `10.241` hay `10.244` nếu chỉ có kết quả. Nếu nghiệp vụ cần kiểm toán, nên giữ **giá trị trước làm tròn**, quy tắc làm tròn và thời điểm áp dụng; tránh làm tròn từng dòng rồi cộng khi chính sách yêu cầu **cộng chính xác trước, làm tròn một lần cuối**.

## 6. Lọc và projection: những gì không còn trong đầu ra

### 6.1. `filter` giữ một tập con

Cho ba đơn:

```text
O-101: PAID      100
O-102: CANCELLED  50
O-103: PAID      200
```

Sau `filter(status == PAID)`, đầu ra là `O-101` và `O-103`. Không thể suy ra nội dung `O-102` từ hai bản ghi còn lại. Nếu cần khôi phục **tập nguồn đầy đủ**, có thể:

- Ghi **nhánh được giữ** và **nhánh bị loại** cùng bản ghi đầy đủ, có mã lý do.
- Lưu **vị trí hoặc thứ tự gốc** để ghép lại đúng thứ tự nếu đó là một phần hợp đồng.
- Lưu snapshot nguồn có định danh, version và thời gian đủ để đọc lại.
- Xác định rõ hành vi khi có bản ghi thay đổi giữa hai lần đọc.

Ở đây, toàn bộ quá trình **chia hai nhánh và giữ đủ thông tin** có thể cho phép tái dựng dữ liệu gốc. Nhưng phép `filter` riêng lẻ không vì thế trở thành phép đảo ngược.

### 6.2. Projection làm mất trường

Từ `Order(orderId, customerId, amount)` thành `RevenueInput(customerId, amount)`, thuộc tính `orderId` đã bị bỏ. Nếu một khách có nhiều đơn cùng số tiền, không thể suy ra đơn nào từ đầu ra.

Đôi khi một trường bị bỏ có thể **suy ra duy nhất** nhờ ràng buộc nghiệp vụ, ví dụ có một bảng ánh xạ bất biến một-một đã được đưa vào hợp đồng. Khi đó việc khôi phục **phụ thuộc vào nguồn tham chiếu bổ sung**, tính duy nhất và đúng phiên bản của nó. Không được giả định mọi lookup hoặc join đều khôi phục lại được thuộc tính đã mất.

### 6.3. Khử trùng cũng có thể mất thông tin

`distinct()` trên `Stream<Record>` dựa vào `equals`/`hashCode` của bản ghi. Nó chỉ giữ một phần tử đại diện cho mỗi nhóm giá trị bằng nhau theo tiêu chí đó. Sau khi khử trùng, không thể biết bản ghi ban đầu xuất hiện một, hai hay mười lần.

Chống trùng theo `eventId` trong hệ thống có replay thường là yêu cầu đúng đắn để tránh cộng doanh thu hai lần. Tuy nhiên, nếu cần kiểm toán cần giữ **số lượt nhận**, nguồn và thời điểm nhận hoặc lưu event log nguyên gốc. Với cùng `eventId` nhưng payload khác nhau, phải quy định cách xử lý **xung đột**, thay vì lặng lẽ chọn một bản ghi theo thứ tự đến.

## 7. Làm phẳng, join và tổng hợp: khi nào có thể quay lại dữ liệu chi tiết?

### 7.1. Làm phẳng collection

```text
Order O-101: items = [A, B]
Order O-102: items = []
     ↓ flatMap(items)
O-101 / A
O-101 / B
```

Đầu ra đã không còn dấu vết của `O-102`, nên không thể khôi phục danh sách đơn nguồn đầy đủ. Ngoài ra, nếu bỏ `orderId`, `lineId` và vị trí item, không thể xác định A/B thuộc đơn nào hoặc thứ tự ra sao.

Để có thể tái tạo cấu trúc gốc, thường cần **giữ đủ khóa cha, thứ tự phần tử, metadata của bản ghi cha và thông tin về các cha có collection rỗng**. Ngay cả khi có những thứ này, cần thêm quy tắc cho item trùng và bản ghi cha có `null` khác collection rỗng.

### 7.2. Join có thể làm mất hoặc nhân dữ liệu

- **Inner join** giữa đơn và khách hàng sẽ loại những đơn không khớp khóa. Nếu chỉ giữ kết quả join, không thể khôi phục các đơn không khớp.
- **Left join** có thể giữ đơn không khớp nhưng không nhất thiết cho biết đầy đủ dữ liệu tham chiếu đã có.
- **Join một-nhiều** có thể nhân một dòng thành nhiều dòng. Nếu sau đó cộng doanh thu mà không kiểm soát khóa tham chiếu, tiền có thể bị nhân lên.
- **Projection sau join** có thể bỏ trường hoặc ID cần thiết để tái tạo hai tập nguồn.

Một số phép join có thể được thiết kế để **khôi phục được những bản ghi ở phía được giữ** nếu ta duy trì khóa duy nhất, tất cả trường cần thiết và ngữ nghĩa `null`. Nhưng không thể kết luận rằng phép join tổng quát luôn đảo ngược được.

### 7.3. `groupingBy` và `SUM` làm mất chi tiết

Hai tập sau cho **cùng tổng doanh thu**:

```text
Tập A: [100, 200]
Tập B: [150, 150]

SUM(A) = SUM(B) = 300
COUNT(A) = COUNT(B) = 2
```

Ngay cả khi giữ cả `SUM` lẫn `COUNT`, vẫn không thể từ `(count=2, sum=300)` suy ra tập nào là đầu vào. `AVG`, `MIN`, `MAX` hay `COUNT(DISTINCT ...)` cũng không tự phục hồi mọi bản ghi nguồn.

**Đầu ra tổng hợp là dữ liệu mới có ý nghĩa khác**, chẳng hạn một dòng trên mỗi cặp `(day, region)`, thay cho một dòng trên mỗi giao dịch. Nó phù hợp để làm báo cáo nhưng không thay thế được event log hay bảng chi tiết khi phải điều tra hoặc tính lại theo quy tắc mới.

## 8. Thiết kế pipeline Java 17: chuyển kiểu chính xác, rồi cố ý giảm thông tin

Ví dụ sau minh họa cả hai loại phép biến đổi trong một luồng xử lý `DATA_PROCESSING`:

- **Phần đổi kiểu chính xác:** `BigDecimal` ↔ `long` cent theo một hợp đồng không làm tròn.
- **Phần chuẩn hóa/lọc/khử trùng/join/tổng hợp:** giảm thông tin hoặc đổi cấu trúc. Pipeline lưu các bộ đếm và nhánh lỗi để người vận hành biết dữ liệu nào không xuất hiện trong báo cáo.
- **Dữ liệu thời gian:** giữ `Instant` cho sự kiện, chỉ tạo `LocalDate` ở khóa báo cáo theo `Asia/Ho_Chi_Minh`; báo cáo theo ngày không còn đủ để khôi phục timestamp gốc.

Bài toán: doanh thu đã thanh toán theo **ngày kinh doanh và khu vực**, với bảng tham chiếu `customerId → region`. Trong dữ liệu mẫu, mã sự kiện trùng y hệt chỉ được tính một lần; xung đột payload cùng `eventId` làm dừng tính toán để tránh chọn giá trị tùy ý.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class ReversibilityDemo {
    record RawRow(String eventId, String orderId, String customerId,
                  String amountText, String statusText, String occurredAtText) {}

    enum Status { PAID, CANCELLED }

    record CleanRow(String eventId, String orderId, String customerId,
                    long amountCents, Status status, Instant occurredAt) {}

    record Enriched(LocalDate day, String region,
                    String eventId, long amountCents) {}

    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, long amountCents) {}

    sealed interface ParseResult permits Good, Bad {}
    record Good(CleanRow value) implements ParseResult {}
    record Bad(String eventId, String reason) implements ParseResult {}

    static String normalize(String raw) {
        return raw == null ? null : raw.strip().toUpperCase(Locale.ROOT);
    }

    // Cặp chuyển đổi chính xác trong miền cent biểu diễn bằng long.
    static BigDecimal fromCents(long cents) {
        return BigDecimal.valueOf(cents, 2);
    }

    static long toCents(BigDecimal amount) {
        return amount.movePointRight(2).longValueExact();
    }

    static ParseResult parse(RawRow raw) {
        if (raw == null) return new Bad("?", "NULL_ROW");

        String eventId = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String statusText = normalize(raw.statusText());

        if (eventId == null || eventId.isBlank())
            return new Bad("?", "MISSING_EVENT_ID");
        if (orderId == null || orderId.isBlank())
            return new Bad(eventId, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Bad(eventId, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(statusText) && !"CANCELLED".equals(statusText))
            return new Bad(eventId, "INVALID_STATUS");
        if (raw.amountText() == null || raw.amountText().isBlank())
            return new Bad(eventId, "MISSING_AMOUNT");
        if (raw.occurredAtText() == null || raw.occurredAtText().isBlank())
            return new Bad(eventId, "MISSING_TIMESTAMP");

        long cents;
        try {
            cents = toCents(new BigDecimal(raw.amountText().strip()));
        } catch (NumberFormatException | ArithmeticException ex) {
            return new Bad(eventId, "INVALID_AMOUNT");
        }
        if (cents <= 0) return new Bad(eventId, "INVALID_AMOUNT");

        try {
            Instant occurredAt = Instant.parse(raw.occurredAtText().strip());
            return new Good(new CleanRow(
                eventId, orderId, customerId, cents,
                Status.valueOf(statusText), occurredAt));
        } catch (DateTimeParseException ex) {
            return new Bad(eventId, "INVALID_TIMESTAMP");
        }
    }

    public static void main(String[] args) {
        List<RawRow> raw = List.of(
            new RawRow(" e01 ", " O-01 ", " c01 ", "100.50", " paid ",
                "2026-11-01T01:05:00Z"),
            new RawRow("E02", "O-02", "C01", "200.25", "PAID",
                "2026-11-01T02:10:00Z"),
            new RawRow("E03", "O-03", "C02", "50.00", "PAID",
                "2026-11-01T03:00:00Z"),
            new RawRow("E04", "O-04", "C01", "80.00", "CANCELLED",
                "2026-11-01T03:10:00Z"),
            new RawRow("E05", "O-05", "C99", "30.00", "PAID",
                "2026-11-01T03:20:00Z"),
            new RawRow("E06", "O-06", "C02", "bad", "PAID",
                "2026-11-01T04:00:00Z"),
            new RawRow("E02", "O-02", "C01", "200.25", "PAID",
                "2026-11-01T02:10:00Z")
        );

        Map<String, String> regionByCustomer = Map.of(
            "C01", "Bắc", "C02", "Nam"
        );
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

        List<CleanRow> valid = new ArrayList<>();
        List<Bad> invalid = new ArrayList<>();
        for (RawRow row : raw) {
            ParseResult outcome = parse(row);
            if (outcome instanceof Good good) {
                valid.add(good.value());
            } else if (outcome instanceof Bad bad) {
                invalid.add(bad);
            }
        }

        // Chống trùng theo eventId: bản y hệt bị bỏ;
        // bản cùng ID nhưng khác nội dung là xung đột, không đoán bản đúng.
        Map<String, CleanRow> uniqueByEvent = new LinkedHashMap<>();
        int duplicates = 0;
        for (CleanRow row : valid) {
            CleanRow old = uniqueByEvent.putIfAbsent(row.eventId(), row);
            if (old != null) {
                if (!old.equals(row)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID: " + row.eventId());
                }
                duplicates++;
            }
        }

        List<CleanRow> paid = uniqueByEvent.values().stream()
            .filter(row -> row.status() == Status.PAID)
            .toList();

        List<CleanRow> unmatched = paid.stream()
            .filter(row -> !regionByCustomer.containsKey(row.customerId()))
            .toList();

        List<Enriched> enriched = paid.stream()
            .flatMap(row -> Optional.ofNullable(
                    regionByCustomer.get(row.customerId()))
                .map(region -> new Enriched(
                    row.occurredAt().atZone(zone).toLocalDate(),
                    region, row.eventId(), row.amountCents()))
                .stream())
            .toList();

        Map<GroupKey, Totals> report = enriched.stream().collect(
            Collectors.groupingBy(
                row -> new GroupKey(row.day(), row.region()),
                Collectors.reducing(
                    new Totals(0L, 0L),
                    row -> new Totals(1L, row.amountCents()),
                    (a, b) -> new Totals(
                        Math.addExact(a.count(), b.count()),
                        Math.addExact(a.amountCents(), b.amountCents()))
                )
            )
        );

        // Chuyển đổi đơn vị có thể đảo trong miền hợp lệ.
        long cents = 10050L;
        if (toCents(fromCents(cents)) != cents) {
            throw new AssertionError("Money round-trip failed");
        }

        System.out.printf(
            "raw=%d valid=%d invalid=%d unique=%d duplicates=%d paid=%d unmatched=%d included=%d groups=%d%n",
            raw.size(), valid.size(), invalid.size(), uniqueByEvent.size(),
            duplicates, paid.size(), unmatched.size(),
            enriched.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(entry -> System.out.printf(
                "%s | %s | count=%d | revenue=%s%n",
                entry.getKey().day(), entry.getKey().region(),
                entry.getValue().count(),
                fromCents(entry.getValue().amountCents()).toPlainString()));

        invalid.forEach(e -> System.out.println(
            "REJECT " + e.eventId() + " " + e.reason()));
        unmatched.forEach(e -> System.out.println(
            "UNMATCHED " + e.eventId()));
    }
}
```

Kết quả dự kiến:

```text
raw=7 valid=6 invalid=1 unique=5 duplicates=1 paid=4 unmatched=1 included=3 groups=2
2026-11-01 | Bắc | count=2 | revenue=300.75
2026-11-01 | Nam | count=1 | revenue=50.00
REJECT E06 INVALID_AMOUNT
UNMATCHED E05
```

### 8.1. Điều gì bảo toàn được, điều gì không?

- **Bảo toàn giá trị tiền trong miền hợp lệ:** `amountCents=10050` ↔ `BigDecimal("100.50")`; chương trình kiểm tra `round-trip`. Các giá trị khác vẫn cần kiểm tra miền và tràn số.
- **Mất biểu diễn gốc:** `eventId=" e01 "` được chuẩn hóa thành `"E01"`, không thể từ `"E01"` suy ra khoảng trắng và chữ thường ban đầu.
- **Mất bản ghi sai:** `E06` không xuất hiện trong các bước tiếp theo, nhưng được giữ ở danh sách lỗi có mã nguyên nhân.
- **Mất bản trùng từ tập duy nhất:** `E02` xuất hiện hai lần ở nguồn nhưng chỉ một lần ở `uniqueByEvent`; nếu chỉ có map này sẽ không biết từng có hai bản sao.
- **Mất đơn ngoài báo cáo:** `E04` hợp lệ nhưng `CANCELLED` nên không vào `paid`.
- **Mất bản ghi thiếu tham chiếu:** `E05` có `C99` không có khu vực, bị loại khỏi inner join; `unmatched` ghi nhận và giữ bản ghi tương ứng.
- **Mất chi tiết sau tổng hợp:** hai giao dịch của Bắc (`100.50` và `200.25`) thành một dòng `count=2, revenue=300.75`. Không thể phân giải thành hai giao dịch ban đầu chỉ từ dòng tổng hợp.

### 8.2. Đối soát là yêu cầu bắt buộc khi giảm thông tin

Các đẳng thức:

```text
raw = invalid + duplicates + unique
    = 1 + 1 + 5 = 7

unique = notPaid + paid
       = 1 + 4 = 5

paid = unmatched + included
     = 1 + 3 = 4

SUM(report.count) = included = 3

SUM(report.revenue) = 300.75 + 50.00 = 350.75

PAID hợp lệ trước join: 100.50 + 200.25 + 50.00 + 30.00 = 380.75
Chênh lệch: 380.75 - 350.75 = 30.00 (E05 không khớp khu vực)
```

Những công thức này đúng cho **chính sách và tập dữ liệu ví dụ**: mỗi bản ghi hợp lệ chỉ rơi vào một nhánh phân loại, mỗi `eventId` có tối đa một bản được tính, và `regionByCustomer` có một khu vực cho mỗi khóa. Nếu join một-nhiều, cho phép một giao dịch thuộc nhiều nhóm hoặc xử lý sự kiện thay đổi/hủy, cần định nghĩa cách đối soát khác.

## 9. Phục hồi dữ liệu và tái tính kết quả là hai việc khác nhau

**Phục hồi dữ liệu gốc** yêu cầu lấy lại thông tin trước biến đổi. **Tái tính báo cáo** yêu cầu chạy lại một logic từ dữ liệu nguồn được lưu. Hai khả năng khác nhau:

| Cơ chế | Có thể làm gì? | Giới hạn |
|---|---|---|
| Lưu toàn bộ bản ghi thô với ID, vị trí, version | Khôi phục nguyên liệu để tính lại hoặc kiểm tra nguồn | Cần retention, quyền truy cập và bảo vệ dữ liệu |
| Chỉ lưu bảng đã chuẩn hóa | Tính lại nhiều báo cáo từ giá trị đã chuẩn hóa | Không phục hồi định dạng/thuộc tính đã bỏ trong chuẩn hóa |
| Chỉ lưu `SUM/COUNT` | Xem kết quả tổng hợp đã công bố | Không phục hồi danh sách giao dịch |
| Giữ dòng được lọc và dòng bị loại | Có thể ghép lại nếu đủ nội dung và thứ tự | Phải kiểm soát trùng, ID và chính sách phân nhánh |
| Giữ changelog sự kiện cùng phiên bản | Có thể phát lại để xây dựng trạng thái | Phụ thuộc tính đầy đủ/retention và ngữ nghĩa của từng sự kiện |
| Giữ checkpoint state | Khôi phục trạng thái xử lý tại một thời điểm | Không phải bản sao đầy đủ của mọi bản ghi lịch sử |
| Ghi lineage `sourceId/runId/contractVersion` | Truy vết nguồn và quy tắc đã tạo kết quả | Chỉ các ID không tự đủ để tái tạo dữ liệu nếu nguồn đã mất |

Nếu mục tiêu là **khôi phục đúng chuỗi nguồn**, phải giữ chuỗi hoặc bản gốc ở nơi lưu bền vững phù hợp; chỉ lưu mã băm kiểm tra toàn vẹn không giúp phục hồi nội dung. Nếu mục tiêu là **giải thích vì sao kết quả khác nhau**, metadata về snapshot, schema version, múi giờ, thứ tự xử lý và quy tắc join có thể quan trọng không kém bản ghi chi tiết.

## 10. Quyết định mức độ mất thông tin trong thiết kế pipeline

Một pipeline có thể giảm dữ liệu để tiết kiệm mạng, bộ nhớ hoặc tạo báo cáo nhanh hơn. Trước khi loại bất kỳ thuộc tính hoặc bản ghi nào, nên hỏi:

1. **Kết quả được dùng để làm gì?** Báo cáo quản trị, đối soát tài chính, hiển thị tạm thời và huấn luyện mô hình có yêu cầu truy nguyên khác nhau.
2. **Có cần sửa lại kết quả cũ không?** Nếu một đơn được hoàn tiền hoặc một bản ghi đến muộn, báo cáo có cho phép hiệu chỉnh?
3. **Nếu mất trường này, còn tính được phép mới không?** Ví dụ bỏ `orderId` trước khi cần `COUNT(DISTINCT orderId)` sẽ gây khó khăn.
4. **Có phải làm tròn trước khi cần kết quả chính xác không?** Phải giữ giá trị đủ độ chính xác cho phép cộng và phân bổ.
5. **Khóa định danh và thứ tự đã đủ chưa?** Nếu dữ liệu bị làm phẳng hoặc sắp xếp, cần biết cách tái dựng quan hệ cha–con hoặc thứ tự khi có yêu cầu.
6. **Có lưu nguyên liệu để tính lại không?** Nếu có, phải xác định version, retention, thay đổi schema và quyền truy cập.
7. **Số lượng bản ghi sau từng bước có thể giải thích không?** Đặc biệt với filter, dedup, join và flatMap.
8. **Kết quả có cần ổn định giữa các lần chạy không?** Tránh chọn bản ghi tùy tiện theo thứ tự nhận khi dữ liệu đến phân tán.

### Thiết kế có hai tầng: dữ liệu chi tiết và dữ liệu phục vụ truy vấn

Một kiến trúc thường gặp:

```mermaid
flowchart LR
    A["Nguồn: sự kiện / file / DB"] --> B["Raw + metadata<br/>snapshot, ID, version"]
    B --> C["Chuẩn hóa, kiểm tra, dedup"]
    C --> D["Chi tiết đã xác minh"]
    C --> E["Lỗi + lý do"]
    D --> F["Lọc + join + group"]
    F --> G["Báo cáo tổng hợp<br/>COUNT, SUM theo khóa"]
    G --> H["Dashboard / API"]
    B -. "tái tính khi đổi quy tắc" .-> C
```

Báo cáo `G` thường mất chi tiết, nhưng có thể **tái tính** từ raw/validated detail trong phạm vi lưu trữ và version còn tồn tại. Đây không phải “đảo ngược” phép `SUM`; kiến trúc **giữ một bản dữ liệu bổ sung** để có thể chạy lại phép tính.

Nếu phải giảm lưu trữ, cần chọn retention dựa trên yêu cầu nghiệp vụ và quy định áp dụng. Không nên giữ vô hạn dữ liệu nhạy cảm chỉ vì “sau này có thể cần đảo ngược”.

## 11. Batch, streaming và xử lý phân tán

### 11.1. Batch: giữ snapshot để chạy lại

Với batch, ta thường xử lý một tập dữ liệu hữu hạn ở thời điểm đã định. Nếu có `sourceSnapshotId` và phiên bản hợp đồng `contractVersion`, việc **tái tính** báo cáo có thể đáng tin hơn khi sử dụng cùng tập đầu vào.

Tuy nhiên, nếu bản ghi sai đã bị bỏ và hệ thống không lưu luồng lỗi hoặc dữ liệu gốc, batch **không thể khôi phục** bản ghi đã mất từ bảng kết quả. Khi ghi lại báo cáo, dùng khóa duy nhất và chính sách `UPSERT`/ghi đè có kiểm soát để tránh nhân số dòng khi chạy lại.

Nếu xử lý file lớn hơn RAM, có thể tính theo từng chunk. Các phép tổng hợp có tính kết hợp như `SUM`/`COUNT` có thể được kết hợp ở cuối, miễn là cùng kiểu dữ liệu, khóa nhóm và quy tắc làm tròn. Việc chia nhỏ tập không giúp `SUM` tự lưu lại chi tiết đã bị bỏ.

### 11.2. Streaming: đầu ra có thể bị hiệu chỉnh sau khi công bố

Trong streaming, sự kiện có thể đến muộn, đến trùng, đến sai thứ tự hoặc là một bản cập nhật trạng thái. Khi gom theo cửa sổ năm phút:

- Cần giữ **event time** trong bản ghi trước khi tạo khóa cửa sổ; chỉ giữ `LocalDate` thì đã mất thời gian quá cần cho cửa sổ phút.
- **Watermark** và chính sách late events cho biết khi nào công bố/cập nhật kết quả cửa sổ; watermark không bảo đảm tuyệt đối không còn sự kiện cũ.
- State `SUM/COUNT` không thể suy ra đầy đủ những giao dịch đã góp vào nó. Nếu cần rút lại một khoản tiền, phải có dữ liệu đủ để biết **giá trị cũ cần trừ** hoặc dùng changelog, transaction ID, ledger.
- Khi nguồn hỗ trợ **at-least-once**, bản trùng có thể bị xử lý lại. Chống trùng cần khóa ổn định, retention phù hợp và liên hệ tới tiến độ đọc.
- Checkpoint giúp khôi phục state/tiến độ theo khả năng engine; không tự phục hồi payload đã bị bỏ nếu nguồn cũng không giữ.

Một **retraction** hoặc bút toán bù có thể làm tổng trở lại đúng sau cập nhật, nhưng không có nghĩa phép tổng hợp ban đầu có thể đảo ngược để lấy lại mọi bản ghi. Trong ví dụ, nếu đã cộng `200.25` rồi nhận sự kiện hoàn tiền cho đơn tương ứng, hệ thống cần biết `eventId`/`orderId` và số tiền đã đóng góp để điều chỉnh phù hợp.

### 11.3. Phân tán: cùng phép, đúng quy tắc trên mọi nút

Xử lý phân tán thường chia dữ liệu theo partition, thực hiện biến đổi cục bộ rồi `shuffle` để gom theo khóa. Cần chú ý:

- **Phép chuyển đổi chính xác:** mọi nút dùng cùng đơn vị tiền, miền giá trị, schema và timezone.
- **Phép kết hợp:** `COUNT` và `SUM` tính theo từng partition rồi kết hợp được khi dùng accumulator và giới hạn số chính xác; tránh làm tròn sớm từng phần.
- **Khử trùng:** cùng `eventId` phải được xử lý nhất quán; nếu khóa rải qua nhiều partition mà không điều phối, cùng sự kiện có thể được đếm nhiều lần.
- **Join:** kiểm tra tính duy nhất và version của bảng tham chiếu, vì join lệch phiên bản tạo kết quả khó đối soát.
- **Fan-out:** `flatMap` và join một-nhiều có thể nhân số bản ghi, tăng tải mạng và memory; cần theo dõi kích thước dữ liệu trước/sau.
- **Backpressure:** khi nguồn nhanh hơn sink, hệ thống phải giới hạn lượng dữ liệu đang xử lý, giám sát lag và kích thước state.

`parallelStream()` trong Java có thể tăng tính song song trong một JVM nhưng không tự cung cấp event log, checkpoint, giao thức commit hoặc khả năng chạy phân tán. Các yêu cầu về mất thông tin và phục hồi dữ liệu vẫn phải được thiết kế ở mức pipeline.

## 12. Những sai lầm dễ xảy ra

- **Nghĩ đổi kiểu là luôn đảo ngược:** `String → BigDecimal` có thể mất chữ số 0 đầu và định dạng nguồn.
- **Nghĩ chuẩn hóa không mất thông tin:** `trim`, `strip` hoặc `toUpperCase` có thể gom nhiều giá trị thô thành cùng một giá trị.
- **Dùng `double` cho tiền rồi kỳ vọng khôi phục thập phân chính xác:** biểu diễn nhị phân có sai số trên nhiều số thập phân.
- **Làm tròn trước khi tổng hợp:** tổng các khoản đã làm tròn có thể khác việc tổng hợp chính xác rồi làm tròn cuối.
- **Dùng `distinct` để xóa bản ghi mà không lưu phạm vi và lý do:** làm mất lượt nhận và dữ liệu xung đột.
- **Bỏ `orderId` trước khi cần đếm số đơn phân biệt:** tổng số dòng và tổng số đơn không giống nhau.
- **Làm phẳng mà bỏ khóa cha:** mất quan hệ cha–con và khó dựng lại JSON ban đầu.
- **Coi `GROUP BY` là bước nén có thể giải nén:** `COUNT`/`SUM` không chứa mọi giao dịch gốc.
- **Cho rằng checkpoint là lịch sử dữ liệu đầy đủ:** checkpoint thường phục vụ khôi phục trạng thái, không thay raw event log.
- **Cho rằng replay luôn có thể tính lại:** còn phụ thuộc thời hạn lưu nguồn, schema, dữ liệu tham chiếu và tính xác định của quy tắc.
- **Bỏ qua dữ liệu đến muộn:** báo cáo cửa sổ đã công bố có thể cần cập nhật bù hoặc từ chối có thống kê.
- **Khẳng định kết quả giống nhau khi khác snapshot:** sự khác biệt có thể do nguồn hoặc hợp đồng thay đổi, không phải lỗi của phép cộng.

## 13. Bài tập tự kiểm tra

1. Xét phép `strip().toUpperCase(Locale.ROOT)` trên chuỗi bất kỳ. Hãy đưa ra hai đầu vào khác nhau có cùng đầu ra và giải thích vì sao không đảo ngược được.
2. Hai nhóm giao dịch `[100,200]` và `[150,150]` có cùng `SUM` và `COUNT`. Hãy chỉ ra điều kiện bổ sung nào mới giúp kiểm tra đúng từng giao dịch.
3. Tại sao chuyển `BigDecimal("10.005")` sang cent nguyên bằng `longValueExact()` phải từ chối? Điều gì xảy ra nếu tự dùng `setScale(2, HALF_UP)`?
4. Một bảng lưu mỗi `orderId` và `amount`; sau projection chỉ còn `amount`. Có thể phục hồi `orderId` không nếu nhiều đơn cùng số tiền?
5. Một đơn có danh sách `items=[]` biến mất sau `flatMap`. Hãy đề xuất metadata hoặc side output tối thiểu để khôi phục đủ các đơn kể cả đơn không có item.
6. Sau inner join, `paidCount=100` nhưng `joinedCount=96`. Cần thu thập những thông tin gì để giải thích bốn bản ghi bị mất?
7. Một bản `PAID` đến hai lần trong streaming, nhưng chỉ được đếm một lần. Đầu ra báo cáo có cho biết có hai lượt gửi không? Làm sao lưu bằng chứng?
8. Một cửa sổ đã công bố doanh thu, sau đó nhận sự kiện hoàn tiền. Vì sao không thể suy ra đơn cần trừ chỉ từ tổng doanh thu của cửa sổ?
9. Nếu cần bảo toàn nguyên vẹn payload để kiểm tra chữ ký, bạn có thể chỉ lưu đối tượng Java đã parse rồi serialize lại không? Vì sao?
10. Hãy phân loại các bước trong pipeline của `ReversibilityDemo` thành **bảo toàn giá trị**, **mất thông tin**, hoặc **phụ thuộc dữ liệu bổ sung**, và đề xuất bộ đếm đối soát cho từng bước.

**Ghi nhớ:** Phép biến đổi **có thể đảo ngược** chỉ khi đầu ra chứa đủ thông tin để khôi phục đầu vào **trong một miền và mức độ chính xác đã định nghĩa**. `map` đổi đơn vị chính xác có thể đáp ứng điều đó; chuẩn hóa, lọc, khử trùng, làm phẳng, join, group và aggregate thường làm mất thông tin nếu không giữ metadata hoặc nguồn chi tiết. Với `DATA_PROCESSING`, hãy thiết kế hợp đồng dữ liệu, tính chính xác, lineage, bộ đếm và chính sách chạy lại ngay từ đầu để pipeline vẫn kiểm chứng được trong Java Collections/Stream API, batch, streaming và xử lý phân tán.
