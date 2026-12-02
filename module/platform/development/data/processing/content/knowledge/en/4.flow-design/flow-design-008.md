# Giữ hợp đồng dữ liệu rõ ràng giữa các công đoạn

Một pipeline có thể gồm nhiều bước độc lập: đọc dữ liệu, kiểm tra, chuẩn hóa, lọc, biến đổi, join, gom nhóm, tổng hợp rồi ghi kết quả. Nếu một bước đổi cách hiểu của trường dữ liệu mà bước tiếp theo không biết, pipeline vẫn có thể chạy và sinh ra **kết quả sai nhưng trông hợp lệ**. Ví dụ, bước A xuất `amount=1250` với nghĩa là **xu**, còn bước B hiểu là **đồng** rồi tính tổng; hoặc A phát timestamp theo UTC nhưng B lấy ngày theo giờ địa phương mà không có quy tắc chung.

Trong chương **Thiết kế luồng** của module **DATA_PROCESSING**, việc giữ hợp đồng rõ ràng nghĩa là mỗi công đoạn phải công bố **nhận gì, bảo đảm gì khi thành công, phát đi những gì, và xử lý thế nào khi đầu vào vi phạm**. Quy tắc ấy chi phối cả pipeline batch trên Java Collections/Stream API, hệ thống streaming có trạng thái/cửa sổ thời gian và xử lý phân tán có nhiều producer/consumer.

## 1. Hợp đồng dữ liệu giữa hai công đoạn là gì?

Xét hai công đoạn liên tiếp:

```text
             hợp đồng C1                 hợp đồng C2
Nguồn -----> [A: chuẩn hóa] ----------> [B: tổng hợp] -----> Kho dữ liệu
                 |                            |
              dữ liệu lỗi                 lỗi xử lý
```

**Hợp đồng của đầu ra A là điều kiện đầu vào mà B được quyền dựa vào.** Cụ thể, A không chỉ phát ra một đối tượng JSON hay record Java, mà còn cam kết ngữ nghĩa và đặc tính vận hành của các trường. B cần kiểm tra các giả định cần thiết của mình có được A cung cấp hay không.

Có thể biểu diễn một stage như một phép biến đổi có điều kiện:

```text
Stage: InputContract -> OutputContract + ErrorContract

Tiền điều kiện (precondition):
  Đầu vào tuân thủ schema, ngữ nghĩa và điều kiện mà stage chấp nhận.

Hậu điều kiện (postcondition):
  Khi thành công, đầu ra thỏa các bất biến đã công bố.

Khi thất bại:
  Phát kết quả lỗi có lý do, hoặc thất bại theo chính sách có thể quan sát.
```

Không phải lúc nào một đầu vào cũng tạo đúng một đầu ra. `filter` có thể tạo 0 hoặc 1 bản ghi; `flatMap` có thể tạo 0..n; `join` có thể tạo nhiều kết quả cho một khóa; `aggregate` có thể tạo một kết quả từ nhiều bản ghi; sink có thể không trả bản ghi nào. **Số lượng đầu ra cũng là một phần của hợp đồng.**

### Bốn lớp hợp đồng

| Lớp | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Cấu trúc (schema)** | Có trường nào, kiểu gì, tùy chọn hay bắt buộc? | `eventId: String`, `amountCents: long`, `occurredAt: Instant` |
| **Ngữ nghĩa (semantic)** | Giá trị có ý nghĩa gì, miền hợp lệ nào, đơn vị/múi giờ nào? | `amountCents > 0`, thời gian sự kiện UTC, ID phân biệt chữ hoa/thường |
| **Hành vi biến đổi (behavior)** | Stage lọc, sửa, mở rộng, gom, join như thế nào? | Mỗi sự kiện hợp lệ cho đúng một bản ghi chuẩn; bản ghi lỗi đi kênh từ chối |
| **Vận hành (operational)** | Thứ tự, trùng lặp, độ trễ, retry, checkpoint, khả năng tương thích? | Bản ghi có thể phát lại; sink upsert theo khóa; phiên bản schema hỗ trợ là 2 |

Kiểm tra schema chỉ là một lớp. Một JSON hợp lệ có `amountCents=12` vẫn sai ngữ nghĩa nếu producer đột ngột chuyển sang đơn vị tiền chính, hoặc timestamp trong trường `eventTime` chuyển từ thời điểm phát sinh sang thời điểm ingest.

## 2. Ghi hợp đồng trước khi nối các stage

Với **mỗi ranh giới giữa hai công đoạn**, nên quyết định những thuộc tính sau:

| Thuộc tính | Câu hỏi cần thống nhất |
|---|---|
| Định danh và phạm vi | `eventId` duy nhất toàn hệ thống hay chỉ trong `sourceId`? Khóa dùng cho join/group là gì? |
| Kiểu và tính bắt buộc | Trường nào phải có? `null`, chuỗi rỗng, số 0 và không có trường khác nhau thế nào? |
| Đơn vị, độ chính xác | Đơn vị tiền, khối lượng, tỉ lệ; số nguyên xu hay `BigDecimal`; quy tắc làm tròn? |
| Thời gian | Event-time, processing-time hay business-date? UTC/offset/múi giờ địa phương? |
| Miền hợp lệ | Số âm có hợp lệ không? Mã trạng thái có danh mục nào? Cho phép giá trị ngoài miền hay không? |
| Số lượng đầu ra | 1:1, 0:1, 1:n hay n:1? Có phát bản cập nhật cho cùng khóa không? |
| Trạng thái và thứ tự | Có dựa vào thứ tự sự kiện hoặc dữ liệu đã thấy không? Trạng thái hết hạn lúc nào? |
| Bảo đảm giao nhận | Có thể nhận lại cùng sự kiện không? Có thể phát trùng không? Kết quả được sửa/thu hồi không? |
| Lỗi | Đầu vào lỗi có bị từ chối, đưa vào quarantine, thử lại hay khiến cả lô thất bại? |
| Phiên bản | Producer đổi schema theo quy tắc nào? Consumer nào còn phụ thuộc trường cũ? |
| Quan sát và truy vết | Đếm đầu vào/ra/lỗi như thế nào? ID nào giúp nối log giữa các stage? |

Hợp đồng phải có **chủ sở hữu rõ ràng**: producer chịu trách nhiệm thực hiện điều đã công bố; consumer công bố các giả định mình cần; cả hai xác nhận thay đổi có thể ảnh hưởng đến nhau. Nếu schema được quản lý tập trung, nên lưu hợp đồng cùng phiên bản triển khai, có ví dụ dữ liệu hợp lệ/không hợp lệ và bài kiểm thử dùng được trong CI.

Đừng biến mọi kỳ vọng thành câu “dữ liệu sạch”. Một hợp đồng kiểm chứng được sẽ viết: “`amountCents` là `long` dương; `eventTime` là `Instant`; `customerId` không rỗng; bản ghi lỗi đi kênh `rejected` kèm mã lỗi; không tự làm tròn tiền”.

## 3. Ví dụ xuyên suốt: luồng xử lý thanh toán

Giả sử hệ thống cần thống kê **tổng số tiền thanh toán thành công theo khách hàng và cửa sổ năm phút**. Dữ liệu nguồn đến dưới dạng văn bản, cần chuẩn hóa trước khi tính.

```text
Nguồn thanh toán
    |
    v
[1. Decode + validate] ---> [Rejected records]
    |
    v
[2. Normalize] ----------> [Rejected records]
    |
    v
[3. Deduplicate] --------> [Duplicate events / metrics]
    |
    v
[4. Filter success]
    |
    v
[5. Group + event-time window]
    |
    v
[6. Upsert result] ------> [Retry / dead-letter / alarm]
    |
    v
Kho báo cáo
```

Trong thực tế, decode, validate và normalize có thể gộp thành một operator; các hộp trên **tách theo trách nhiệm hợp đồng** để dễ thiết kế, kiểm tra và vận hành.

Ví dụ đầu vào dạng JSON:

```json
{
  "schemaVersion": 1,
  "sourceId": "gateway-A",
  "eventId": "evt-001",
  "customerId": "KH01",
  "amountUsd": "125.50",
  "currency": "USD",
  "status": "SUCCESS",
  "occurredAt": "2026-11-29T02:03:15Z"
}
```

Đây là **hợp đồng minh họa**: trường `amountUsd` là chuỗi thập phân dùng dấu chấm, không có dấu nhóm nghìn và tối đa hai chữ số sau dấu chấm; `currency` là `USD`; `occurredAt` là UTC dạng ISO-8601 kết thúc bằng `Z`. Theo quy ước này, `125.50 USD` được biểu diễn nội bộ thành `12550 cent`. Việc dùng hai chữ số thập phân được xác nhận **riêng cho USD trong ví dụ này**; không được mặc định mọi đồng tiền có cùng số chữ số thập phân hoặc cùng quy tắc làm tròn. Trường `schemaVersion` được kiểm ở công đoạn decode; ví dụ Java phần sau bắt đầu từ đối tượng đã decode theo phiên bản phù hợp.

Hợp đồng trung gian có thể định nghĩa:

```text
CanonicalPayment V1
  key:      (sourceId, eventId)
  fields:   sourceId: non-blank String
            eventId: non-blank String
            customerId: non-blank String
            amountCents: positive long
            currency: "USD"
            status: SUCCESS | FAILED
            eventTime: Instant
  meaning:  amountCents là số cent của giao dịch, không phải USD nguyên
  order:    không bảo đảm thứ tự toàn cục
  replay:   cùng (sourceId, eventId) có thể được phát lại
  invalid:  trả lỗi có mã, không phát CanonicalPayment
```

Một bản ghi có `eventId=evt-001` từ hai nguồn khác nhau có thể không cùng giao dịch. Bởi vậy khóa chống trùng là **cặp `(sourceId, eventId)`**, trừ khi nguồn đã bảo đảm ID duy nhất toàn cầu.

### Bảng cam kết trên từng ranh giới

| Stage | Điều kiện nhận | Kết quả được phép phát | Bất biến và lỗi |
|---|---|---|---|
| Decode | Dòng JSON theo schema hỗ trợ | RawPayment hoặc lỗi parse | JSON lỗi không đi sang normalize |
| Validate + normalize | RawPayment có định danh, thời gian, tiền, trạng thái | CanonicalPayment hoặc RejectedPayment | `amountCents` dương; `eventTime` xác định; không làm tròn âm thầm |
| Deduplicate | CanonicalPayment có khóa ổn định | Mỗi khóa phát một bản đại diện trong phạm vi trạng thái | Dữ liệu trùng không cộng tiền hai lần; trùng nhưng khác nội dung cần chính sách xung đột |
| Filter | Trạng thái đã nằm trong danh mục | Chỉ sự kiện `SUCCESS` | Sự kiện `FAILED` không đóng góp doanh thu |
| Group + window | Bản ghi đã chuẩn hóa, không trùng theo chính sách | `(customerId, windowStart, windowEnd, totalCents, revision)` | Không cộng khác currency; cửa sổ là `[start, end)` theo event-time UTC |
| Upsert sink | Khóa kết quả + phiên bản/giá trị | Bản ghi báo cáo hoặc xác nhận ghi | Retry không nhân đôi tổng; không ghi phiên bản cũ đè bản mới |

**Khi chuyển stage, phải truyền tiếp thông tin mà stage sau còn cần.** Nếu normalize bỏ `sourceId` trước khi deduplicate, các sự kiện trùng ID từ hai nguồn có thể bị coi là một. Nếu bỏ `eventTime` trước phép window, downstream không thể tính cửa sổ dựa trên thời gian phát sinh. Nếu aggregate bỏ `windowStart`, sink không còn khóa để cập nhật đúng phiên báo cáo.

## 4. Định nghĩa bất biến và tiền/hậu điều kiện có thể kiểm tra

### 4.1. Bất biến cấu trúc và ngữ nghĩa

Một stage làm sạch thanh toán có thể cam kết:

- Mọi `CanonicalPayment` đều có `sourceId`, `eventId` và `customerId` khác rỗng.
- `amountCents` thuộc miền `1..Long.MAX_VALUE`; không phát số âm hoặc số tiền không biểu diễn chính xác.
- `eventTime` là một `Instant` đã parse thành công từ UTC, không suy diễn timezone.
- `currency` ở ví dụ này chỉ là `USD`; tiền khác phải được xử lý theo hợp đồng chuyển đổi riêng hoặc bị từ chối.
- Mỗi RawPayment đầu vào dẫn tới **đúng một** kết quả phân loại: `Accepted` hoặc `Rejected`.

Những bất biến đó có thể được biểu diễn bằng kiểu dữ liệu, constructor có validation và kiểm thử. **Kiểu Java không đủ thay cho ràng buộc nghiệp vụ**: `long` có thể âm, `String` có thể trống, `Instant` không cho biết timestamp là thời gian giao dịch hay thời gian ingest.

### 4.2. Bất biến về số lượng và thất thoát dữ liệu

Nếu validate phân luồng từng đầu vào vào đúng một trong hai kênh:

```text
count(input) = count(accepted) + count(rejected)
```

Đây là bất biến cho bước phân loại **không phát trùng** trong một lượt xử lý hữu hạn. Trong streaming có replay hoặc at-least-once delivery, các bộ đếm phải định nghĩa rõ đang đếm **lượt xử lý** hay **sự kiện duy nhất**, và thống nhất phạm vi checkpoint trước khi dùng phép cân bằng này.

Với bước lọc, phép cân bằng tương tự chỉ đúng nếu có đo các bản ghi bị lọc:

```text
count(valid) = count(kept) + count(filtered_out)
```

Với join và flatMap, **không** được mặc định số bản ghi đầu ra bằng số đầu vào. Cần công bố quy tắc cardinality và lý do một đầu vào có thể tạo ra 0, 1 hoặc nhiều kết quả.

### 4.3. Bất biến số học

Nếu tổng tiền dùng `long` là đơn vị cent, phép cộng phải phát hiện tràn số, ví dụ `Math.addExact`. Nếu dùng `BigDecimal`, phải quy định tỷ lệ thập phân và làm tròn. Nếu có nhiều currency, hãy nhóm theo currency hoặc quy đổi có hợp đồng tỷ giá; không cộng `USD` với `EUR` trực tiếp.

Đặc biệt, thay đổi kích thước lô ghi từ 100 sang 1000 **không được làm thay đổi tổng nghiệp vụ** của cùng tập sự kiện hợp lệ. Nếu kết quả thay đổi, có thể lô đang bị dùng nhầm làm ranh giới nghiệp vụ, hoặc cơ chế retry làm trùng/mất dữ liệu.

## 5. Java 17: khiến ranh giới được biểu diễn bằng kiểu rõ ràng

Trong Java Collections/Stream API, một cách hữu ích là có **kiểu đầu vào thô** và **kiểu chuẩn hóa riêng**. Stage sau nhận `CanonicalPayment` thay vì phải lặp lại cách giải mã chuỗi tiền hay thời gian.

Ví dụ sau cố ý sử dụng đồng tiền `USD` và lượng tiền tính theo **cent**. Trường `amountUsd` phải có dạng chữ số thập phân dùng dấu chấm, tối đa hai chữ số sau dấu chấm; dữ liệu thiếu trường, sai đơn vị, thời điểm sai hoặc vượt miền `long` được phân loại là lỗi:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.List;

record RawPayment(
    String sourceId,
    String eventId,
    String customerId,
    String amountUsd,
    String currency,
    String status,
    String occurredAt
) {}

record CanonicalPayment(
    String sourceId,
    String eventId,
    String customerId,
    long amountCents,
    String currency,
    String status,
    Instant eventTime
) {}

sealed interface ValidationResult permits Accepted, Rejected {}
record Accepted(CanonicalPayment payment) implements ValidationResult {}
record Rejected(String eventId, String errorCode) implements ValidationResult {}

class PaymentNormalizer {
    private static boolean present(String text) {
        return text != null && !text.isBlank();
    }

    static ValidationResult normalize(RawPayment raw) {
        if (raw == null) {
            return new Rejected(null, "NULL_INPUT");
        }

        String id = raw.eventId();
        if (!present(raw.sourceId()) || !present(id)
                || !present(raw.customerId()) || !present(raw.amountUsd())
                || !present(raw.currency()) || !present(raw.status())
                || !present(raw.occurredAt())) {
            return new Rejected(id, "MISSING_FIELD");
        }

        // Hợp đồng này chỉ nhận USD; các loại tiền khác xử lý riêng.
        if (!"USD".equals(raw.currency())) {
            return new Rejected(id, "UNSUPPORTED_CURRENCY");
        }
        if (!"SUCCESS".equals(raw.status())
                && !"FAILED".equals(raw.status())) {
            return new Rejected(id, "INVALID_STATUS");
        }

        String numericText = raw.amountUsd().strip();
        if (!numericText.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            return new Rejected(id, "INVALID_AMOUNT_FORMAT");
        }
        String timeText = raw.occurredAt().strip();
        if (!timeText.endsWith("Z")) {
            return new Rejected(id, "UTC_TIME_REQUIRED");
        }

        try {
            long cents = new BigDecimal(numericText)
                .movePointRight(2)
                .longValueExact();
            Instant eventTime = Instant.parse(timeText);
            if (cents <= 0) {
                return new Rejected(id, "NON_POSITIVE_AMOUNT");
            }
            return new Accepted(new CanonicalPayment(
                raw.sourceId().strip(),
                id.strip(),
                raw.customerId().strip(),
                cents, "USD", raw.status(), eventTime
            ));
        } catch (ArithmeticException | DateTimeParseException ex) {
            return new Rejected(id, "INVALID_AMOUNT_OR_TIME");
        }
    }

    static List<ValidationResult> normalizeAll(List<RawPayment> input) {
        return input.stream().map(PaymentNormalizer::normalize).toList();
    }
}
```

**Cách đọc hợp đồng của code:**

1. `RawPayment` vẫn giữ văn bản và chi tiết nguồn; `CanonicalPayment` dùng kiểu `long`/`Instant` để stage sau không phải tự parse.
2. `Accepted` và `Rejected` là hai kết quả tách biệt. Không dùng một đối tượng có cả `payment` và `error` rồi để downstream tự đoán trạng thái.
3. Regex giới hạn dạng số; `BigDecimal` chuyển chính xác sang cent; `longValueExact()` từ chối giá trị không biểu diễn được bằng `long`.
4. Mã lỗi ổn định để giám sát và điều hướng. Bản ghi lỗi trong thực tế cần thêm `sourceId`, ID truy vết, tên trường lỗi và tham chiếu dữ liệu gốc theo chính sách bảo mật/lưu trữ.
5. Ví dụ **chưa** giải quyết khử trùng sự kiện. Hai RawPayment trùng `(sourceId, eventId)` vẫn tạo hai `Accepted`; đó là trách nhiệm của stage deduplicate tiếp theo.

Ví dụ đầu vào và kết quả:

| `amountUsd` | `occurredAt` | Kết quả |
|---|---|---|
| `"12.50"` | `"2026-11-29T02:03:15Z"` | `Accepted(amountCents=1250)` |
| `"12,50"` | Timestamp hợp lệ | `Rejected(INVALID_AMOUNT_FORMAT)` |
| `"12.345"` | Timestamp hợp lệ | `Rejected(INVALID_AMOUNT_FORMAT)` |
| `"12.50"` | `"2026-11-29T09:03:15"` | `Rejected(UTC_TIME_REQUIRED)` |
| `"0"` | Timestamp hợp lệ | `Rejected(NON_POSITIVE_AMOUNT)` |

Với một tập đầu vào hữu hạn, downstream có thể tách các kết quả:

```java
import java.util.List;

class PaymentRouting {
    static List<CanonicalPayment> accepted(List<ValidationResult> results) {
        return results.stream()
            .filter(Accepted.class::isInstance)
            .map(Accepted.class::cast)
            .map(Accepted::payment)
            .toList();
    }

    static List<Rejected> rejected(List<ValidationResult> results) {
        return results.stream()
            .filter(Rejected.class::isInstance)
            .map(Rejected.class::cast)
            .toList();
    }
}
```

Trong pipeline thật, không nhất thiết phải giữ toàn bộ `List<ValidationResult>` trong RAM; có thể xử lý từng phần tử, tách hai nhánh kết quả hoặc ghi vào queue. **Thứ tự và điều kiện cam kết của hai nhánh phải được mô tả**: một nhánh ghi thất bại có thể khiến kiểm toán số lượng không khớp nếu upstream đã xác nhận xử lý.

## 6. Hợp đồng cho filter, group, join và aggregate

### 6.1. Filter: sự kiện không còn ở đầu ra đi đâu?

Nếu chỉ thống kê thanh toán thành công, bước filter có thể dùng:

```java
List<CanonicalPayment> successful = payments.stream()
    .filter(p -> "SUCCESS".equals(p.status()))
    .toList();
```

Hợp đồng cần phân biệt **bản ghi không đủ điều kiện nghiệp vụ** (`FAILED` đã biết, được loại theo chủ ý) với **bản ghi lỗi dữ liệu** (status lạ phải bị từ chối từ bước validate). Đếm riêng `filtered_failed` và `rejected_invalid_status` giúp giải thích vì sao doanh thu không bao gồm một sự kiện.

### 6.2. Group: khóa được định nghĩa chính xác

Một phép tổng đơn giản trên tập **đã khử trùng, cùng USD**:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

class PaymentAggregation {
    static Map<String, Long> totalCentsByCustomer(
            List<CanonicalPayment> successfulUniquePayments) {
        return successfulUniquePayments.stream().collect(
            Collectors.groupingBy(
                CanonicalPayment::customerId,
                Collectors.reducing(
                    0L, CanonicalPayment::amountCents, Math::addExact
                )
            )
        );
    }
}
```

**Tiền điều kiện:** danh sách chỉ chứa thanh toán `SUCCESS`, duy nhất theo khóa giao dịch đã thỏa thuận, đồng tiền `USD` và `amountCents > 0`. **Hậu điều kiện:** mỗi customerId có tổng bằng tổng các giá trị đầu vào cùng khóa; tràn `long` làm thất bại rõ ràng. Hàm trên không nhận biết các tiền điều kiện bằng hệ thống type ở runtime, vì vậy phải được kiểm chứng bằng hợp đồng với stage trước.

Để tổng hợp theo cửa sổ năm phút, khóa không chỉ là `customerId` mà là `(customerId, windowStart, windowEnd, currency)`. Nếu tất cả bản ghi đã được bảo đảm dùng `USD`, trường currency có thể được giữ ở metadata của kết quả, nhưng **không được đánh mất ngữ nghĩa đồng tiền**. Tập `List` hữu hạn có thể phân cửa sổ trong Java; nguồn liên tục cần runtime có trạng thái, watermark và quản lý kết quả đến muộn.

### 6.3. Join: cardinality và hiệu lực thời gian

Một join giữa payment và bảng khách hàng phải quy định:

- Khóa `customerId` được chuẩn hóa theo cùng quy tắc ở hai phía và có miền giá trị giống nhau.
- Quan hệ dữ liệu dự kiến là 1:1, 1:n hay n:n. Nếu một ID có nhiều dòng tham chiếu thì join có thể làm **nở số lượng bản ghi**.
- Không tìm được dòng tham chiếu sẽ bị từ chối, giữ bản ghi với trường tùy chọn, hay chờ dữ liệu tham chiếu? Hành vi phải xác định.
- Dữ liệu tham chiếu có thay đổi theo thời gian không? Nếu có, join phải dùng **bản ghi có hiệu lực tại `eventTime`** hoặc snapshot đã chốt.

Ví dụ, bảng gói giá có nhiều bản ghi hiệu lực theo thời gian: join chỉ bằng `productId` có thể lấy nhầm giá hiện tại cho giao dịch lịch sử. Hợp đồng phải có `validFrom`/`validTo`, quy tắc ranh giới như `[from, to)` và cách giải quyết trường hợp khoảng thời gian trùng/thiếu.

## 7. Batch, streaming và phân tán: hợp đồng còn có thời gian và trạng thái

### Batch: khi nào biết tập dữ liệu đã hoàn tất?

Với batch từ file hoặc snapshot, hợp đồng nên ghi rõ:

1. **Ranh giới lô:** file nào, ngày nào, snapshot/version nào, bản ghi tăng thêm hay toàn bộ dữ liệu?
2. **Điều kiện hoàn tất:** file có marker hoàn thành/manifest hay chỉ dựa vào việc “đọc đến EOF”? Nếu nguồn vẫn đang ghi file, EOF tạm thời không chứng minh dữ liệu đã đủ.
3. **Idempotency:** chạy lại cùng lô có được ghi đè/upsert theo khóa cố định không? Có side effect ngoài DB cần xử lý riêng không?
4. **Lô lỗi một phần:** transaction nguyên tử, retry các phần tử lỗi hay fail cả batch? Khi nào công bố báo cáo cuối?

Ví dụ batch tổng hợp doanh thu ngày 29/11 chỉ nên được coi là **chốt sổ** nếu nguồn xác nhận snapshot hoàn chỉnh và timezone/ngày nghiệp vụ đã thống nhất. Thay đổi kích thước `INSERT batch` chỉ là điều chỉnh vận hành; không được đổi phạm vi bản ghi thuộc ngày.

### Streaming: khi nào một kết quả được xem là cuối cùng?

Với nguồn liên tục, hợp đồng còn cần:

| Quy định | Nội dung cần công bố |
|---|---|
| Event-time | Trường timestamp phản ánh lúc sự kiện xảy ra, không nhất thiết lúc nhận |
| Window | Loại cửa sổ, kích thước, mốc căn chỉnh, ranh giới `[start, end)`, timezone |
| Watermark | Quy tắc xác định tiến độ event-time và thời điểm có thể phát kết quả |
| Late events | Được cập nhật lại cửa sổ bao lâu, đi nhánh bổ sung hay loại ra ngoài? |
| Output mode | Mỗi cửa sổ phát một kết quả, hay nhiều lần `upsert/retraction`? |
| State retention | Giữ khóa và trạng thái trong bao lâu, điều kiện dọn và giới hạn bộ nhớ |
| Checkpoint | Khôi phục được trạng thái, tiến độ nguồn và kết quả ghi đích ở mức bảo đảm nào |

Watermark là thông tin tiến triển **ước lượng**, không phải chứng nhận rằng sẽ không còn sự kiện đến muộn. Một kết quả được đóng theo watermark vẫn có thể bị cập nhật nếu hệ thống cho phép late updates; lúc ấy sink phải chấp nhận nhiều phiên bản trên cùng khóa và có quy tắc không ghi ngược phiên bản cũ.

**`java.util.stream.Stream` không tự cung cấp** event-time window, checkpoint, backpressure hoặc exactly-once cho hệ thống phân tán. Những khả năng này đòi hỏi thiết kế runtime và hạ tầng thích hợp; các ví dụ `Stream API` trong bài chỉ minh họa phép biến đổi trên tập dữ liệu hữu hạn.

### Phân tán: khóa, partition và sự nhất quán

Khi các bản ghi được chia cho nhiều worker, cần thêm các cam kết:

- **Khóa phân vùng:** các sự kiện thuộc cùng khóa nhóm/cửa sổ phải có cách hội tụ để tính tổng đúng.
- **Thứ tự:** chỉ cam kết thứ tự ở phạm vi được hệ thống hỗ trợ (ví dụ trong một partition); không hứa thứ tự toàn cục nếu không có cơ chế.
- **Tái phân phối:** thay đổi số partition hoặc restart không được khiến một sự kiện được tính hai lần nếu đầu ra cam kết chống trùng.
- **Phiên bản:** mọi worker phải dùng quy tắc chuẩn hóa, schema và dữ liệu tham chiếu tương thích.
- **Tài nguyên:** buffer/trạng thái có giới hạn; nếu sink chậm, upstream phải được điều tiết tải hoặc hệ thống có chiến lược lưu/đẩy tải an toàn.

Không phải phép tổng hợp nào cũng có thể ghép kết quả con bằng mọi thứ tự. `sum` số nguyên có thể gộp theo phép cộng (nhưng phải xử lý tràn và dữ liệu trùng), còn phép chọn “bản ghi đầu tiên” đòi hỏi định nghĩa thứ tự/tie-break. Với `double`, sai số làm phép cộng không kết hợp chính xác tuyệt đối; nếu yêu cầu kết quả tái lập theo từng bit, thứ tự gộp hoặc phương pháp số học phải được cố định.

## 8. Lỗi, retry, duplicate và tính nhất quán đầu ra

Một hợp đồng lỗi hữu ích phải phân biệt:

| Loại lỗi | Ví dụ | Cách xử lý minh họa |
|---|---|---|
| **Dữ liệu không hợp lệ** | Thiếu customerId, amount sai grammar, timestamp không có UTC | Rejected/quarantine có mã lỗi; sửa từ nguồn |
| **Thiếu dữ liệu tham chiếu** | Không có gói giá tại eventTime | Chờ hoặc phát lỗi nghiệp vụ theo thời hạn đã định |
| **Lỗi tạm thời** | Timeout khi gọi DB, rate limit | Retry có backoff, giới hạn số lần, đo đạc |
| **Lỗi cố định** | Schema không tương thích, trường bắt buộc bị xóa | Dừng/đánh dấu lỗi triển khai; không retry vô hạn |
| **Lỗi ghi một phần** | Sink lưu 50 trong 100 dòng rồi mất kết nối | Upsert/idempotency hoặc transaction; đối soát phần đã ghi |
| **Xung đột dữ liệu trùng** | Cùng eventId nhưng amount khác nhau | Báo xung đột hoặc quy tắc version hóa; không âm thầm chọn ngẫu nhiên |

### At-least-once không tương đương exactly-once end-to-end

Trong hệ thống **at-least-once**, cùng một sự kiện có thể được xử lý lại sau khi lỗi. Nếu downstream chỉ làm `total += amount`, replay sẽ khiến doanh thu tăng sai. Có thể đạt kết quả không đếm trùng bằng một trong các thiết kế phù hợp:

- Deduplicate theo khóa định danh ổn định với trạng thái đủ lâu so với cửa sổ replay.
- Ghi `upsert` theo khóa kết quả cố định thay vì append kết quả mỗi lần tính lại.
- Dùng giao dịch/checkpoint phối hợp giữa trạng thái xử lý và sink nếu hạ tầng hỗ trợ.
- Dùng phiên bản/revision để sink không nhận update cũ hơn giá trị đã được công bố.

Từ “exactly-once” chỉ có ý nghĩa khi chỉ rõ **phạm vi**: chỉ trong state của processor, đến queue kế tiếp hay bao gồm cả side effect của sink ngoài hệ thống. Đừng ghi hợp đồng “không bao giờ trùng” nếu nguồn/giao nhận chưa có bảo đảm ấy.

### Một quy tắc cho việc xác nhận tiến độ

Chỉ xác nhận đã xử lý thành công sau khi những hậu quả bắt buộc của bản ghi đã bền vững **theo cơ chế bảo đảm được chọn**. Nếu đã commit offset mà kênh lỗi chưa lưu được một bản ghi bị từ chối, bản ghi có thể mất vĩnh viễn khi restart. Nếu ghi sink đã thành công nhưng chưa xác nhận offset, replay có thể khiến thao tác thực hiện lại; sink phải xử lý trùng an toàn.

Đây là lý do hợp đồng không chỉ mô tả JSON giữa hai stage, mà còn mô tả việc **ai sở hữu trách nhiệm khi một bước thất bại giữa chừng**.

## 9. Phiên bản hóa và thay đổi hợp đồng không gây bất ngờ

Một công đoạn có thể được nâng cấp trước công đoạn kế tiếp. Do đó, khi thay đổi dữ liệu, phải đánh giá **tương thích với consumer đang hoạt động** và với các sự kiện cũ có thể được replay.

| Thay đổi | Đánh giá ban đầu | Điều cần kiểm tra |
|---|---|---|
| Thêm trường tùy chọn không đổi trường cũ | Thường tương thích | Consumer có bỏ qua trường chưa biết không? |
| Thêm giá trị enum | Có thể phá vỡ | Consumer có dùng `switch` bao phủ hết enum hay từ chối giá trị lạ? |
| Đổi `amountCents` từ cent sang USD, giữ tên | **Phá vỡ ngữ nghĩa** | Phải đổi contract/schema, chuyển đổi ở ranh giới |
| Đổi tên/xóa trường bắt buộc | Thường phá vỡ | Có consumer cũ còn phụ thuộc? |
| Đổi nullable thành bắt buộc | Có thể phá vỡ phía producer | Dữ liệu cũ hay nguồn hiện tại có thể thiếu không? |
| Đổi timestamp từ event-time sang ingestion-time | **Phá vỡ ngữ nghĩa** | Aggregate theo cửa sổ còn đúng không? |
| Đổi chính sách late update | Có thể phá vỡ | Sink có hỗ trợ revision/retraction và key ổn định? |

Chiến lược triển khai thường gồm: công bố schema mới có version, hỗ trợ song song trong thời gian chuyển tiếp, điều chỉnh consumer trước khi chấm dứt trường cũ, kiểm thử với sự kiện lịch sử và chỉ ngừng tương thích khi đã xác nhận các consumer liên quan. **Không mặc định mọi trường mới đều an toàn**: thêm field có thể thay đổi kích thước payload, phép serialize hay cấu trúc ràng buộc.

Nên lưu trong repository hoặc schema registry, tùy hạ tầng:

```text
contracts/
  canonical-payment-v1.schema.json
  canonical-payment-v1.md
  accepted-examples.jsonl
  rejected-examples.jsonl
```

Đường dẫn trên là **ví dụ tổ chức hợp đồng**, không phải hướng dẫn tạo thêm file cho bài học này. Điều quan trọng là producer và consumer cùng thấy **một hợp đồng được quản lý phiên bản**.

## 10. Kiểm chứng hợp đồng tại từng ranh giới

Kiểm thử hợp đồng khác kiểm thử “mỗi hàm chạy không lỗi”. Cần kiểm cả **dữ liệu sai** và **tác động của thay đổi lên consumer**.

| Phép kiểm chứng | Đầu vào/tình huống | Hậu điều kiện cần giữ |
|---|---|---|
| Schema | Thiếu `eventId`, trường sai kiểu, enum lạ | Từ chối có lý do, không âm thầm chèn giá trị mặc định |
| Tiền | `"12.50"`, `"12,50"`, `"12.345"`, số vượt `long` | Chỉ dạng hợp lệ ra `1250` cent; sai bị từ chối |
| Thời gian | UTC có `Z`, thời gian thiếu offset, sát biên năm phút | Không suy đoán timezone; cửa sổ đúng `[start, end)` |
| Số lượng | 10 bản ghi, trong đó 2 không hợp lệ | `accepted + rejected = 10` trong lượt thử hữu hạn |
| Filter | `SUCCESS`, `FAILED`, trạng thái không biết | Chỉ `SUCCESS` được cộng; enum lạ lỗi rõ ràng |
| Deduplicate | Hai bản ghi cùng `(sourceId, eventId)` | Chỉ đóng góp một lần trong phạm vi đã quy định |
| Xung đột duplicate | Cùng ID, amount khác | Không chọn ngẫu nhiên; phát xung đột theo chính sách |
| Join | Một khóa không tìm thấy; khóa tham chiếu có hai dòng | Đúng quy tắc không khớp và cardinality |
| Thay lô | Chạy cùng tập dữ liệu với lô 1/100/500 | Tổng cuối không đổi, không bỏ sót lô cuối |
| Replay/restart | Sink ghi thành công rồi processor restart | Kết quả sink không nhân đôi |
| Late event | Sự kiện cũ đến sau watermark | Đúng chính sách cập nhật, bỏ hoặc đối soát |
| Nâng version | Producer mới, consumer cũ; replay sự kiện cũ | Tương thích đúng như tuyên bố hoặc thất bại có kiểm soát |

### Kiểm thử consumer-driven

Giả sử stage **B** chỉ dùng các trường `customerId`, `amountCents` và `eventTime`. Hợp đồng consumer-driven nên khẳng định B cần:

- `customerId` là khóa ổn định, không rỗng;
- `amountCents` là số cent dương;
- `eventTime` là thời gian sự kiện, đủ độ chính xác;
- có quy tắc rõ cho duplicate/replay.

Stage **A** khi thay đổi chỉ được coi là tương thích với B nếu A tiếp tục bảo đảm các điều ấy, **kể cả khi bộ kiểm tra JSON schema vẫn báo PASS**. Ví dụ chuyển `amountCents` sang tiền đơn vị chính với cùng kiểu `long` phải thất bại trong kiểm thử ngữ nghĩa.

### Kiểm tra những tính chất của pipeline

Ngoài fixture đầu vào/đầu ra, có thể kiểm tra các tính chất tổng quát:

1. **Determinism:** cùng đầu vào, cùng schema/config/reference version và cùng quy tắc thứ tự sẽ cho cùng kết quả.
2. **Conservation:** mỗi bản ghi được ghi nhận đúng vào nhánh accepted/rejected/filtered theo hợp đồng.
3. **Partition/batch independence:** thay kích thước lô hay cách chia partition không làm đổi kết quả nghiệp vụ cuối khi phép toán cho phép gộp.
4. **Idempotency:** xử lý lại sự kiện không thay đổi giá trị cuối nếu đã được tính; cập nhật version cũ không ghi đè version mới.
5. **Boundary correctness:** sự kiện tại đúng `10:05:00` đi vào cửa sổ sau nếu dùng `[10:00, 10:05)`.
6. **Resource bounds:** tải đột biến, khóa nóng hoặc sink chậm không khiến buffer vô hạn; hệ thống có tín hiệu backlog/backpressure.

Những kiểm tra này phải phù hợp với bảo đảm thực tế. Ví dụ `parallelStream()` không cấp bảo đảm thứ tự tương đương luồng tuần tự cho mọi thao tác có trạng thái; không nên viết phép biến đổi có side effect rồi kết luận chỉ từ một lần chạy.

## 11. Giám sát hợp đồng khi vận hành

Ngay cả khi kiểm thử qua hết, dữ liệu nguồn và phân phối tải có thể thay đổi. Hãy theo dõi các dấu hiệu vi phạm hợp đồng theo **từng stage**:

| Tín hiệu | Giúp phát hiện |
|---|---|
| `input_count`, `accepted_count`, `rejected_count` | Lỗi decode/validate, mất dòng, tỷ lệ dữ liệu lỗi |
| `rejection_count{reason}` | Trường bắt buộc thiếu, định dạng hoặc đơn vị thay đổi |
| `filtered_count{reason}` | Thay đổi cơ cấu trạng thái nghiệp vụ |
| `duplicate_count` và `duplicate_conflict_count` | Replay bất thường, xung đột event ID |
| `join_miss_count` và cardinality histogram | Dữ liệu tham chiếu thiếu hoặc join nở dòng |
| `event_lag`, `watermark_lag`, `late_event_count` | Nguồn trễ, xử lý quá muộn |
| `state_size`, `buffer_size`, `sink_retry_count` | Nguy cơ quá tải, backpressure |
| `output_upsert_count`, `revision_count` | Số lần sửa kết quả và tác động của late event |

Trong metric, không đưa trực tiếp `eventId`, `customerId` làm nhãn nếu chúng có số lượng giá trị rất lớn; cardinality cao có thể gây quá tải hệ thống giám sát. Dùng mã stage, mã lỗi, source loại và version làm nhãn có kiểm soát; ID chi tiết thuộc log/tracing theo chính sách bảo vệ dữ liệu.

Với mỗi kết quả quan trọng, duy trì khả năng truy vết từ output về **version hợp đồng, nguồn dữ liệu, khóa nghiệp vụ, cửa sổ thời gian và bản tham chiếu**. Một tổng doanh thu có thể đúng hôm nay nhưng cần giải thích được vì sao ngày mai chạy lại ra con số khác: nguồn bổ sung sự kiện muộn, thay đổi quy tắc tỷ giá, hay lỗi join.

## 12. Mẫu hợp đồng giao tiếp giữa hai stage

Có thể dùng mẫu ngắn dưới đây cho mỗi cạnh trong sơ đồ pipeline. Các giá trị là **ví dụ thiết kế**, cần được thống nhất với yêu cầu thực tế.

| Mục | Mô tả mẫu: Normalize → Deduplicate |
|---|---|
| Producer / consumer | `payment-normalize-v1` → `payment-dedup-v1` |
| Schema đầu ra | `CanonicalPayment V1` |
| Khóa định danh | Cặp `(sourceId, eventId)` không rỗng, phân biệt chữ hoa/thường |
| Trường tiền | `amountCents: long > 0`, tiền `USD`; không làm tròn âm thầm |
| Thời gian | `eventTime: Instant`, lấy từ `occurredAt` UTC; không thay bằng ingestion-time |
| Cardinality producer | Một RawPayment → một Accepted **hoặc** một Rejected |
| Đầu vào consumer | Chỉ nhận Accepted có CanonicalPayment hợp lệ |
| Trùng lặp | Đầu vào consumer có thể chứa replay; consumer chịu trách nhiệm phát hiện theo khóa |
| Xung đột | Cùng khóa nhưng payload khác được báo và xử lý riêng |
| Lỗi | Rejected gửi kênh quarantine với `errorCode` và ID truy vết |
| Thứ tự | Không cam kết thứ tự toàn cục |
| Version | Hỗ trợ `CanonicalPayment V1`; thay đổi đơn vị hoặc ý nghĩa trường cần bản mới |
| Chỉ số | Accepted, rejected, duplicate, duplicate conflict theo từng nguồn/version |
| Phép thử | Fixtures hợp lệ, thiếu trường, sai số, sai UTC, duplicate, restart/replay |

### Những câu hỏi tự kiểm tra

1. Một producer vẫn xuất `amount: long` nhưng đổi đơn vị từ cent sang USD. Vì sao consumer có thể cho kết quả sai dù schema không đổi?
2. Vì sao `filter`, `join` và `aggregate` không thể dùng chung giả định “số bản ghi đầu ra bằng số bản ghi đầu vào”?
3. Nếu bỏ `sourceId` khỏi pipeline trước bước deduplicate thì có thể xảy ra sai lệch gì?
4. Khi stage ghi sink xong nhưng chưa commit offset rồi restart, hợp đồng nào phải giúp tránh cộng tiền hai lần?
5. Một luồng tính tổng theo event-time nhận sự kiện đến muộn. Consumer có cần nhận `revision` hoặc thao tác upsert/retraction không? Điều đó phụ thuộc điều kiện nào?
6. Cần kiểm thử gì khi thay đổi quy tắc join từ bảng giá tại thời điểm xử lý sang bảng giá có hiệu lực tại `eventTime`?
7. Khi xử lý phân tán, tại sao hợp đồng phải nói rõ partition key, phạm vi thứ tự và thời hạn giữ trạng thái?

Một hợp đồng rõ ràng giúp pipeline có thể phát hiện **dữ liệu sai ngay tại ranh giới**, bảo toàn ý nghĩa qua các phép biến đổi và giải thích kết quả cuối cùng. Khi mỗi stage công bố tiền điều kiện, hậu điều kiện, đường lỗi, khóa, thời gian và bảo đảm vận hành, các công đoạn có thể được phát triển, kiểm thử và nâng cấp độc lập mà vẫn cùng tuân theo một định nghĩa dữ liệu.
