# Ghi nhận bản ghi bị loại để phục vụ kiểm tra

## 1. Vì sao khử trùng lặp cần lưu lại quyết định loại bỏ?

Trong module **DATA_PROCESSING**, dữ liệu được đọc từ collection, tệp, truy vấn hoặc nguồn sự kiện, rồi chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API hoặc hệ thống batch/streaming phân tán. Một giao dịch có thể xuất hiện nhiều lần do nguồn gửi lại, consumer retry, chạy lại batch hoặc nhập dữ liệu chồng lấn. Nếu cộng mỗi lần xuất hiện như một giao dịch mới, doanh thu bị phóng đại.

**Khử trùng lặp** (*deduplication*) là nhận biết nhiều bản ghi đại diện cho cùng một sự kiện hoặc thực thể theo **khóa và chính sách đã định nghĩa**, rồi giữ hoặc xử lý chúng theo hợp đồng. Nhưng việc “lọc bớt” chưa đủ: nếu một bản ghi bị bỏ qua, đội phát triển và vận hành còn cần biết **bản ghi nào bị loại, tại sao, bản ghi nào được giữ, quy tắc nào đã dùng và có thể kiểm chứng điều đó ra sao**.

Xét batch gồm sáu dòng, đã được chuẩn hóa về cùng schema:

| Vị trí nguồn | eventId | customerId | amount (USD) | Phân loại |
| --- | --- | --- | ---: | --- |
| Dòng 2 | `pay-101` | `c-1` | 12.50 | Giữ làm bản ghi đại diện |
| Dòng 3 | `pay-102` | `c-2` | 3.00 | Giữ |
| Dòng 4 | `pay-101` | `c-1` | 12.50 | Trùng hoàn toàn với dòng 2 |
| Dòng 5 | `pay-101` | `c-1` | 99.00 | **Xung đột** cùng eventId nhưng khác amount |
| Dòng 6 | `pay-103` | `c-1` | 7.25 | Giữ |
| Dòng 7 | `pay-103` | `c-1` | 7.25 | Trùng hoàn toàn với dòng 6 |

Chính sách minh họa: giữ bản ghi hợp lệ xuất hiện đầu trong **thứ tự batch được xác nhận**, bỏ bản sao có nội dung nghiệp vụ tương đương và **cách ly** bản ghi có cùng ID nhưng dữ liệu mâu thuẫn.

Kết quả:

- **6 bản ghi đã đọc**, **3 bản ghi được giữ**, **2 bản sao trùng bị bỏ**, **1 bản ghi xung đột đưa vào kiểm tra**.
- Tổng tiền của ba bản ghi giữ lại là **22.75 USD**; nếu cộng cả sáu dòng, tổng sẽ sai.
- Nhật ký quyết định phải nối được dòng 4 với dòng 2, dòng 5 với dòng 2 và dòng 7 với dòng 6.

Nếu chỉ viết `stream().distinct()` rồi in “3 phần tử” thì không có đủ chứng cứ để giải thích cho người kiểm tra vì sao ba dòng khác đã biến mất. Hơn nữa, `distinct()` mặc định dựa vào `equals/hashCode`, chưa chắc đúng khóa trùng lặp nghiệp vụ.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt bản sao trùng, xung đột cùng khóa, bản cập nhật hợp lệ và bản ghi sai hợp đồng.
2. Xây dựng bản ghi kiểm toán (*audit record*) cho mỗi quyết định loại/cách ly và liên kết với bản ghi được giữ.
3. Cài đặt bộ khử trùng lặp batch bằng Java Collections, dùng Stream API để tổng hợp số liệu kiểm tra.
4. Thiết kế lưu vết đủ dùng nhưng có giới hạn dữ liệu nhạy cảm và thời hạn lưu.
5. Giải thích vì sao retry, checkpoint, TTL, partition và watermark ảnh hưởng đến tính đầy đủ của dấu vết trong streaming.
6. Xây dựng kiểm thử và phương trình đối soát để phát hiện mất bản ghi hoặc nhân đôi kết quả.

## 2. Trước hết phải định nghĩa “trùng” theo hợp đồng

Hai bản ghi trông giống nhau chưa chắc là một giao dịch, và hai bản ghi có cùng ID chưa chắc có nội dung thống nhất. Khái niệm **trùng lặp** phải nêu rõ phạm vi nguồn, khóa, thời gian và loại sự kiện.

### 2.1. Các loại trùng lặp và tình huống gần giống trùng lặp

| Tình huống | Ví dụ | Cách xử lý điển hình |
| --- | --- | --- |
| **Exact duplicate** | Cùng `eventId`, cùng nội dung nghiệp vụ sau chuẩn hóa | Giữ một, ghi lý do `EXACT_DUPLICATE` cho lần xuất hiện bị loại |
| **Conflict on key** | Cùng `eventId`, nhưng `amount` khác | Cách ly, báo `KEY_CONFLICT`; không im lặng chọn một giá trị |
| **Business duplicate** | Hai `eventId` khác nhau nhưng cùng `externalTransactionId` được nguồn bảo đảm duy nhất | Dedup theo khóa giao dịch ngoài nếu hợp đồng đã xác nhận |
| **Repeated legitimate event** | Hai lần mua cùng số tiền của một khách hàng | Đều hợp lệ khi có hai giao dịch riêng; không gộp chỉ vì cùng amount |
| **State update / CDC** | Cùng `orderId`, `revision` từ 2 lên 3 | Là cập nhật mới, không phải bản sao trùng; cần xử lý version/state |
| **Retry của cùng thao tác** | Broker phát lại cùng sự kiện sau restart | Có thể nhận diện bằng ID ổn định và cơ chế idempotency |
| **Invalid record** | Thiếu khóa, sai amount, schema không hỗ trợ | Tuyến lỗi dữ liệu; chưa đủ cơ sở để khẳng định là trùng |
| **Late event** | Sự kiện cũ đến sau sự kiện mới | Cần xem ID, event time, cửa sổ và hợp đồng; “đến muộn” không mặc định là trùng |

Một **khóa kỹ thuật** như `eventId` thích hợp nếu nguồn bảo đảm tính duy nhất trên đúng phạm vi. Nếu `eventId` chỉ duy nhất trong mỗi hệ thống con, cần một namespace, chẳng hạn `(sourceSystem, eventId)`, hoặc định nghĩa khóa nghiệp vụ khác. Ngược lại, nếu cùng sự kiện được xuất ở hai nguồn, thêm `sourceSystem` vào khóa có thể làm hệ thống **không phát hiện** hai bản sao đó. Không có một khóa đúng cho mọi kiến trúc.

### 2.2. Chọn chính sách giữ bản ghi đại diện

Những chính sách thường gặp:

- **First-wins:** giữ lần xuất hiện đầu **theo một thứ tự nguồn được cam kết**, các bản sao sau được ghi vào audit.
- **Latest-wins:** chọn bản ghi có `revision` hoặc timestamp ưu tiên cao nhất theo hợp đồng, và ghi rõ bản ghi trước đã bị thay thế.
- **Highest-quality-wins:** ưu tiên bản ghi có chất lượng dữ liệu được đo theo quy tắc công bố, ví dụ số trường đã xác minh.
- **Reject-on-conflict:** nếu cùng ID nhưng nội dung khác, cách ly để giải quyết thủ công hoặc bằng quy trình có kiểm soát.

First-wins trên một `List` có thứ tự được cố định có thể tái hiện. First-wins dựa trên bản ghi **worker phân tán nhìn thấy trước** có thể thay đổi theo lịch mạng và tốc độ xử lý. Nếu cần kết quả tất định trong batch phân tán, hãy chỉ định thứ tự lựa chọn có tie-breaker, ví dụ theo `sourcePriority`, `eventTime`, `sourceRecordId`, rồi kiểm tra xung đột.

**Chọn bản ghi được giữ** và **ghi nhận bản ghi không được chọn** phải là hai phần của cùng quyết định. Nếu đổi chính sách từ first-wins sang latest-wins, audit cần nêu thay đổi đại diện, thay vì vẫn gọi mọi bản ghi không mới nhất là “trùng hoàn toàn”.

## 3. Phân biệt trạng thái loại bỏ với lý do loại bỏ

Để phục vụ kiểm tra, hãy tách **hành động** khỏi **mã lý do**.

| Hành động | Mã lý do | Ý nghĩa | Đích xử lý |
| --- | --- | --- | --- |
| `KEEP` | `FIRST_ACCEPTED` | Bản ghi đại diện sau validate | Pipeline chính |
| `DROP_DUPLICATE` | `EXACT_DUPLICATE` | Bản ghi trùng nội dung với đại diện | Audit loại bỏ có chỉ dẫn bản ghi được giữ |
| `QUARANTINE` | `KEY_CONFLICT` | Cùng khóa nhưng payload nghiệp vụ mâu thuẫn | Hàng kiểm tra, cảnh báo |
| `REJECT_INVALID` | `MISSING_DEDUP_KEY` | Không đủ hợp đồng để đánh giá trùng | Audit lỗi dữ liệu/quarantine |
| `RETRY_PENDING` | `DEPENDENCY_UNAVAILABLE` | Chưa thể kết luận do lỗi hạ tầng | Retry; chưa ghi là bị loại nghiệp vụ |
| `SUPERSEDED` | `NEWER_REVISION` | Một trạng thái cũ được thay thế bởi revision mới | Audit thay thế và cập nhật trạng thái |

Từ “bị loại” trong tên bài cần được hiểu là **không được đưa vào nhánh xử lý chính theo quyết định hiện tại**, nhưng bản ghi có thể bị loại vì những lý do khác nhau. Một trường `isDuplicate = true/false` không đủ để mô tả conflict, dữ liệu sai, thao tác sửa/xóa hoặc thay thế state.

### 3.1. Vì sao không tự động bỏ mọi bản ghi cùng khóa?

Nếu có bản ghi:

~~~json
{"eventId":"pay-101","amount":"12.50","currency":"USD"}
~~~

và một bản ghi khác:

~~~json
{"eventId":"pay-101","amount":"99.00","currency":"USD"}
~~~

thì việc `putIfAbsent` giữ bản đầu có thể tránh đếm trùng, nhưng **không giải quyết dữ liệu mâu thuẫn**. Việc giữ lại một giá trị không chứng minh giá trị đó đúng. Hệ thống cần ít nhất một audit với `KEY_CONFLICT`, liên kết đến bản ghi được giữ và đưa nội dung mâu thuẫn vào luồng kiểm tra theo quyền truy cập phù hợp.

Tương tự, một `UPDATE` hợp lệ của `orderId` không thể được xử lý như một bản sao chỉ vì khóa đơn hàng cũ đã tồn tại. Loại sự kiện, version và trạng thái phải nằm trong hợp đồng dedup.

## 4. Thiết kế bản ghi kiểm toán cho quyết định loại/cách ly

Một bản ghi audit tốt phải trả lời được sáu câu hỏi: **cái gì, ở đâu, khi nào, vì sao, so với bản nào, theo quy tắc nào**.

| Trường audit | Giá trị minh họa | Vai trò |
| --- | --- | --- |
| `auditId` | ID ổn định từ vị trí nguồn + phiên bản policy | Chống ghi log trùng khi retry |
| `batchId` hoặc `runId` | `payments-2026-11-29` | Nhóm kết quả một lần xử lý |
| `sourceSystem` | `gateway-a` | Truy vết nguồn |
| `sourceRecordId` | `payments.tsv:4` hoặc topic/partition/offset | Xác định lần xuất hiện bị loại |
| `eventId` / `dedupKey` | `pay-101` | Khóa được dùng khi khử trùng |
| `action` | `DROP_DUPLICATE` | Điều gì xảy ra với bản ghi |
| `reasonCode` | `EXACT_DUPLICATE` | Quy tắc phân loại |
| `retainedRecordRef` | `payments.tsv:2` | Bản ghi đại diện được giữ |
| `schemaVersion` | `payment-v2` | Chọn adapter/schema tương ứng |
| `dedupPolicyVersion` | `event-id-nfc-v1` | Có thể tái tạo quyết định |
| `observedAt` / `decisionAt` | Timestamp có múi giờ rõ ràng | Phục vụ vận hành, audit và thời hạn lưu |
| `payloadFingerprint` | HMAC/digest có version khi được phép | Hỗ trợ đối chiếu, tránh lưu payload gốc ở log phổ thông |
| `details` | `same business fields after normalization` | Mô tả ngắn, giới hạn dữ liệu nhạy cảm |

**`sourceRecordId` và `eventId` không phải một thứ.** Nhiều lần xuất hiện của cùng sự kiện có thể có một `eventId` nhưng các offset/dòng khác nhau. Muốn ghi audit cho **mỗi lần xuất hiện bị loại**, phải có định danh lần xuất hiện ổn định.

### 4.1. Minh họa audit JSON

~~~json
{
  "auditId": "payments-2026-11-29:line-4:dedup-v1",
  "batchId": "payments-2026-11-29",
  "sourceRecordId": "payments.tsv:4",
  "dedupKey": "pay-101",
  "action": "DROP_DUPLICATE",
  "reasonCode": "EXACT_DUPLICATE",
  "retainedRecordRef": "payments.tsv:2",
  "schemaVersion": "payment-v1",
  "dedupPolicyVersion": "dedup-v1",
  "eventTime": "2026-11-29T10:00:00Z",
  "decisionAt": "2026-11-29T10:10:00Z"
}
~~~

Đây là dữ liệu mẫu, không phải định dạng bắt buộc. `decisionAt` là metadata cho audit: không nên dùng thời điểm chạy lại để quyết định bản ghi đại diện nếu chính sách yêu cầu kết quả bất biến.

Nếu có hai bản ghi cùng `sourceRecordId` vì quá trình export không ổn định, phải sửa hợp đồng định danh nguồn trước khi dùng trường này làm khóa audit. Không dựa vào số dòng một cách mơ hồ khi tệp có thể được tạo lại với thứ tự khác.

### 4.2. Giữ thông tin đủ để kiểm tra mà không lộ dữ liệu

Không nên ghi toàn bộ thẻ thanh toán, số điện thoại, thông tin nhận dạng hay payload nhạy cảm vào log ứng dụng chỉ vì cần debug dedup. Có thể sử dụng:

- Khóa tham chiếu đến bản gốc nằm trong kho được kiểm soát quyền.
- Mã lý do, schema/policy version và metadata vị trí.
- Checksum/HMAC của **biểu diễn canonical có phiên bản** nếu mục tiêu là so sánh dữ liệu; quản lý khóa HMAC và kiểm soát truy cập phù hợp.
- Dữ liệu đã che hoặc rút gọn trong dashboard, còn payload gốc chỉ truy xuất qua quy trình có phân quyền.
- Chính sách retention theo mục đích kiểm tra, pháp lý và nghiệp vụ; xóa an toàn khi hết hạn.

**Hash không mặc nhiên ẩn danh dữ liệu.** Nếu đầu vào có miền giá trị nhỏ hoặc chứa định danh dễ đoán, hash không khóa có thể bị suy ngược bằng dò đoán. Đồng thời, hai fingerprint khác nhau có thể do thay đổi quy tắc canonicalization; cần ghi phiên bản tạo fingerprint để đối chiếu đúng.

## 5. Vị trí đặt bộ khử trùng và audit trong pipeline

Một chuỗi xử lý điển hình:

~~~mermaid
flowchart LR
    A["Collection / file / DB / event"] --> B["Parse + xác định schema"]
    B --> C["Validate + normalize"]
    C --> D{"Khóa đã tồn tại?"}
    D -->|Chưa| E["Giữ bản ghi + xử lý tiếp"]
    D -->|Có| F{"Nội dung canonical khớp?"}
    F -->|Có| G["DROP_DUPLICATE"]
    F -->|Không| H["QUARANTINE: KEY_CONFLICT"]
    G --> I["Audit: bản bị loại -> bản giữ"]
    H --> I
    B --> J["Dữ liệu không đọc được"]
    C --> J
    J --> K["Lỗi dữ liệu / quarantine"]
    E --> L["Filter, join, group, aggregate"]
    L --> M["Sink + đối soát"]
~~~

Lưu ý trình tự có thể khác theo nghiệp vụ. Để phát hiện trùng có ý nghĩa, **các trường tham gia so sánh phải được chuẩn hóa về cùng mô hình**: Unicode, schema version, kiểu số, đơn vị tiền và timestamp. Nhưng thay đổi biểu diễn không được làm mất khác biệt nghiệp vụ hợp lệ.

Một ví dụ dễ sai: `BigDecimal("12.5").equals(BigDecimal("12.50"))` là `false` vì `BigDecimal.equals` còn xét scale. Nếu hợp đồng xác nhận hai giá trị là cùng 12.50 USD, bộ so sánh cần đưa cả hai về scale chuẩn 2 trước khi so. Mặt khác, nếu đơn vị tiền khác hoặc một giá trị là cent, phép biến đổi phải xác định **đơn vị** trước, không chỉ đổi scale.

### 5.1. Chọn khóa trùng theo từng loại dữ liệu

- **Sự kiện thanh toán:** khóa `eventId` duy nhất theo hợp đồng; so sánh payload canonical của cùng sự kiện.
- **Dòng đơn hàng:** khóa `(orderId, lineNumber, revision)` nếu yêu cầu xác định một phiên bản dòng.
- **Bản ghi CDC:** khóa tùy ngữ nghĩa `(table, primaryKey, sourceLogPosition)` cho việc phát lại cùng thay đổi; `primaryKey` riêng thường không đủ vì nhiều update hợp lệ.
- **Nhật ký cảm biến:** có thể dùng `(deviceId, measurementId)`, không mặc nhiên dùng `(deviceId, eventTime)` nếu thiết bị có thể gửi nhiều phép đo cùng thời điểm.
- **Import tệp:** có thể cần `(fileId, rowId)` cho idempotency import, nhưng khóa đó chỉ nhận diện **lần xuất hiện trong tệp**, chưa chắc nhận diện cùng sự kiện qua nhiều tệp.

**Khóa khử trùng**, **khóa trạng thái**, **khóa partition** và **khóa audit** có quan hệ nhưng không nhất thiết trùng nhau. Phải công bố phạm vi của từng khóa.

## 6. Triển khai Java 17: giữ bản ghi và ghi audit

Ví dụ sau dùng Java 17, `record`, `Map`, `List` và Stream API. Đầu vào là một **List đã cố định thứ tự**, các `Payment` đã được parse, validate và chuẩn hóa trước theo hợp đồng:

- `eventId` không null/không trống, duy nhất cho một sự kiện nghiệp vụ.
- `amount` là `BigDecimal` USD có scale 2 và không âm; mọi bản ghi đều có `currency="USD"`.
- `eventTime` là `Instant` đúng thời điểm nguồn ghi nhận.
- `sourcePosition` xác định duy nhất lần xuất hiện trong batch; bản đầu trong List là đại diện theo chính sách **first-wins**.

Khi gặp cùng `eventId`, nếu mọi trường của `Payment` giống nhau theo `record.equals`, coi là bản sao trùng; nếu khác, đưa vào nhóm xung đột để kiểm tra.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class DuplicateAuditExample {

    record Payment(
        String eventId,
        String customerId,
        BigDecimal amount,
        String currency,
        Instant eventTime
    ) {}

    record SourceRecord(
        String sourcePosition,
        Payment payment
    ) {}

    enum Disposition {
        DROP_DUPLICATE,
        QUARANTINE_CONFLICT
    }

    enum Reason {
        EXACT_DUPLICATE,
        KEY_CONFLICT
    }

    record AuditRecord(
        String eventId,
        String rejectedSourcePosition,
        String keptSourcePosition,
        Disposition disposition,
        Reason reason,
        String policyVersion
    ) {}

    record DedupResult(
        List<SourceRecord> kept,
        List<AuditRecord> audits
    ) {}

    static DedupResult deduplicate(List<SourceRecord> inputs) {
        Map<String, SourceRecord> firstByEventId = new HashMap<>();
        List<SourceRecord> kept = new ArrayList<>();
        List<AuditRecord> audits = new ArrayList<>();

        for (SourceRecord current : inputs) {
            Objects.requireNonNull(current, "source record");
            Objects.requireNonNull(
                current.sourcePosition(), "sourcePosition");
            Payment payment = Objects.requireNonNull(
                current.payment(), "payment");
            String eventId = Objects.requireNonNull(
                payment.eventId(), "eventId");
            if (eventId.isBlank()) {
                throw new IllegalArgumentException("Blank eventId");
            }

            SourceRecord previous = firstByEventId.get(eventId);
            if (previous == null) {
                firstByEventId.put(eventId, current);
                kept.add(current);
                continue;
            }

            boolean sameBusinessPayload =
                previous.payment().equals(payment);

            audits.add(new AuditRecord(
                eventId,
                current.sourcePosition(),
                previous.sourcePosition(),
                sameBusinessPayload
                    ? Disposition.DROP_DUPLICATE
                    : Disposition.QUARANTINE_CONFLICT,
                sameBusinessPayload
                    ? Reason.EXACT_DUPLICATE
                    : Reason.KEY_CONFLICT,
                "dedup-v1"
            ));
        }

        return new DedupResult(
            List.copyOf(kept),
            List.copyOf(audits)
        );
    }

    static SourceRecord row(
            String sourcePosition, String eventId,
            String customerId, String amountText, Instant time) {
        return new SourceRecord(
            sourcePosition,
            new Payment(
                eventId, customerId,
                new BigDecimal(amountText), "USD", time
            )
        );
    }

    public static void main(String[] args) {
        Instant t1 = Instant.parse("2026-11-29T10:00:00Z");
        Instant t2 = Instant.parse("2026-11-29T10:01:00Z");
        Instant t3 = Instant.parse("2026-11-29T10:02:00Z");

        List<SourceRecord> inputs = List.of(
            row("payments.tsv:2", "pay-101", "c-1", "12.50", t1),
            row("payments.tsv:3", "pay-102", "c-2", "3.00", t2),
            row("payments.tsv:4", "pay-101", "c-1", "12.50", t1),
            row("payments.tsv:5", "pay-101", "c-1", "99.00", t1),
            row("payments.tsv:6", "pay-103", "c-1", "7.25", t3),
            row("payments.tsv:7", "pay-103", "c-1", "7.25", t3)
        );

        DedupResult result = deduplicate(inputs);

        Map<Disposition, Long> auditsByType =
            result.audits().stream().collect(Collectors.groupingBy(
                AuditRecord::disposition,
                Collectors.counting()
            ));

        BigDecimal acceptedTotal = result.kept().stream()
            .map(row -> row.payment().amount())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        System.out.println("Input: " + inputs.size()); // 6
        System.out.println("Kept: " + result.kept().size()); // 3
        System.out.println("Exact duplicates: "
            + auditsByType.getOrDefault(
                Disposition.DROP_DUPLICATE, 0L)); // 2
        System.out.println("Conflicts: "
            + auditsByType.getOrDefault(
                Disposition.QUARANTINE_CONFLICT, 0L)); // 1
        System.out.println("Accepted total: "
            + acceptedTotal); // 22.75
    }
}
~~~

### 6.1. Những gì ví dụ minh họa đúng

- **`firstByEventId`** giữ bản ghi đầu theo thứ tự `List`; `kept` là nhánh để đi tiếp.
- **`AuditRecord`** giữ cả vị trí bản ghi bị loại và vị trí bản đại diện, với `reason` và `policyVersion`.
- **`Disposition`** tách bản sao có thể bỏ khỏi trường hợp dữ liệu mâu thuẫn cần kiểm tra.
- **`List.copyOf`** trả về kết quả không cho sửa cấu trúc, hạn chế thay đổi ngoài ý muốn sau khi phân loại.
- **`Collectors.groupingBy`** chỉ được dùng để tạo thống kê audit theo loại; nó không tự chứng minh tính bền vững của việc ghi log.
- Tổng tiền chỉ lấy từ `kept`, tránh cộng cả bản sao hoặc bản ghi có xung đột.

### 6.2. Giới hạn cần nhớ khi đưa vào sản xuất

Mã trên là **mô phỏng batch trong bộ nhớ**. Nó chưa ghi audit ra kho bền vững, chưa có transaction, chưa xử lý input invalid ngoài một số tiền điều kiện và chưa bảo đảm đúng khi nhiều worker cùng xử lý.

Nếu `Payment` chưa được chuẩn hóa theo cùng schema/đơn vị, `record.equals` có thể coi hai bản ghi tương đương là khác nhau hoặc bỏ sót khác biệt quan trọng. Với event có một số metadata thay đổi mỗi lần retry (như `ingestTime`), đừng đưa metadata thay đổi ấy vào phép so payload nghiệp vụ. Cần một **canonical projection** gồm những trường được hợp đồng coi là bất biến của cùng sự kiện.

Để có quyết định ổn định khi batch chạy lại, phải bảo đảm **thứ tự `inputs` cố định**. Nếu đọc từ `HashSet`, kết quả database không `ORDER BY`, hoặc nhiều worker nhận record song song không có thứ tự toàn cục, first-wins có thể chọn bản đại diện khác sau mỗi lần chạy.

### 6.3. Một cách dùng Stream API cho thống kê kiểm tra

Sau khi đã ghi đầy đủ các `AuditRecord`, có thể lọc theo reason hoặc nhóm theo nguồn:

~~~java
Map<Reason, Long> reasons = result.audits().stream()
    .collect(Collectors.groupingBy(
        AuditRecord::reason,
        Collectors.counting()
    ));

List<AuditRecord> conflicts = result.audits().stream()
    .filter(a -> a.reason() == Reason.KEY_CONFLICT)
    .toList();
~~~

Đoạn trích thuộc phạm vi lớp `DuplicateAuditExample` ở trên, nơi `Reason`, `AuditRecord` và `result` đã được định nghĩa. Không nên viết `filter(isNotDuplicate)` rồi đánh mất mọi bản ghi bị loại. Nếu input rất lớn, nên phát audit ngay đến sink hoặc xử lý theo lô có giới hạn, thay vì gom tất cả `AuditRecord` vào một `List`.

## 7. Ghi audit bền vững và chống ghi trùng khi retry

Một hàm khử trùng lặp có thể cho kết quả đúng trong RAM nhưng pipeline vẫn sai nếu **ghi nhánh chính thành công còn ghi audit thất bại**, hoặc ngược lại.

### 7.1. Quy tắc “ghi kết quả và chứng cứ”

Đối với một lần xuất hiện đã được xử lý, hệ thống nên duy trì tính nhất quán giữa:

1. Bản ghi đã được giữ hoặc trạng thái dedup tương ứng.
2. Audit về lần xuất hiện bị bỏ/cách ly và tham chiếu bản được giữ.
3. Checkpoint hoặc dấu tiến độ đã xử lý nguồn.

**Không commit tiến độ nguồn trước khi các đầu ra cần thiết được ghi bền vững.** Nếu consumer ghi số tiền vào sink nhưng lỗi trước khi ghi audit, lần chạy lại cần nhận diện được quyết định cũ và hoàn thiện audit mà không cộng lại tiền.

Một thiết kế trong **cùng cơ sở dữ liệu** có thể dùng transaction để ghi bảng kết quả và bảng audit cùng lúc. Nếu nhiều sink độc lập, cần chọn giải pháp phù hợp như outbox, ghi tạm theo batch và công bố sau đối soát, hoặc idempotent upsert cho từng sink cộng với quy trình bù trừ. Không có transaction phân tán tự động chỉ nhờ dùng Java Stream API.

### 7.2. Khóa idempotency của bản ghi audit

Mỗi lần xuất hiện của nguồn nên có ID ổn định, ví dụ:

~~~text
auditKey = (datasetId, sourceRecordId, dedupPolicyVersion)
~~~

Nếu một bản ghi được xử lý lại nhiều lần vì retry, **cùng quyết định logic** dùng cùng khóa audit để upsert, tránh tạo nhiều dòng audit cho cùng lần xuất hiện. Nếu nghiệp vụ cần lưu mọi lần thử, hãy có **bảng attempt riêng** thay vì dùng bảng decision duy nhất để đếm số lần xử lý.

`runId` có thể thay đổi mỗi lần thử; không nên tự đưa `runId` mới vào khóa audit logic rồi làm xuất hiện nhiều quyết định giống nhau. Nếu thay đổi policyVersion, phải xác định đó là quyết định mới có chủ đích hay một lần replay của policy cũ.

### 7.3. Ví dụ thiết kế bảng audit

Một schema tham khảo:

~~~sql
CREATE TABLE dedup_audit (
    audit_key VARCHAR(300) PRIMARY KEY,
    dataset_id VARCHAR(120) NOT NULL,
    source_record_id VARCHAR(200) NOT NULL,
    dedup_key VARCHAR(200),
    retained_record_ref VARCHAR(200),
    disposition VARCHAR(40) NOT NULL,
    reason_code VARCHAR(60) NOT NULL,
    schema_version VARCHAR(40),
    policy_version VARCHAR(40) NOT NULL,
    decision_at TIMESTAMP WITH TIME ZONE NOT NULL
);
~~~

Cú pháp SQL cụ thể và khả năng `TIMESTAMP WITH TIME ZONE` phụ thuộc hệ quản trị. Bảng audit nên được bổ sung chỉ mục theo `dataset_id`, `dedup_key` hoặc `reason_code` theo nhu cầu tra cứu và chính sách dữ liệu. Để bảo vệ payload nhạy cảm, ưu tiên lưu tham chiếu thay vì sao chép mọi trường đầu vào vào bảng audit.

Nếu dùng thao tác `INSERT ... ON CONFLICT DO NOTHING` như trong PostgreSQL, cần xác định lý do trùng khóa audit có thật sự là cùng quyết định. Nếu lần ghi mới có cùng `audit_key` nhưng nội dung khác, hệ thống phải báo **xung đột kiểm toán**, không âm thầm bỏ qua.

## 8. Batch: đối soát trước khi đánh dấu hoàn tất

Trong batch, mọi lần xuất hiện đầu vào đã parse và phân loại phải đi đến đúng một kết quả:

\[
N_{\mathrm{input\_classified}}
= N_{\mathrm{kept}}
+ N_{\mathrm{exact\_duplicate}}
+ N_{\mathrm{key\_conflict}}
\]

Theo ví dụ:

\[
6 = 3 + 2 + 1
\]

Nếu có bản ghi đọc sai schema, công thức cần mở rộng bằng `N_{\mathrm{invalid}}`, và cần ghi rõ `input\_classified` có bao gồm chúng hay không. Nếu lỗi hạ tầng chưa cho phép phân loại, phải có số `pending` và chưa được đánh dấu batch hoàn tất.

Những đối soát quan trọng khác:

- Số bản ghi **được giữ** phải tương ứng với số khóa hợp lệ không xung đột được chọn làm đại diện theo hợp đồng.
- Mỗi audit `EXACT_DUPLICATE` phải liên kết được với một bản ghi đã giữ có nội dung tương đương.
- Mỗi audit `KEY_CONFLICT` phải có chứng cứ về sự khác biệt theo schema/policy và được chuyển đến nơi kiểm tra.
- Tổng tiền, số giao dịch theo currency/customer/time window sau dedup phải khớp tập dữ liệu chuẩn.
- Số audit được ghi bền vững phải khớp số quyết định loại/cách ly đã được commit, không bị nhân đôi vì retry.

Không thể chỉ dùng `count(distinct eventId)` để chứng minh khử trùng chính xác: cùng ID nhưng payload mâu thuẫn có thể bị che giấu trong phép đếm này.

### 8.1. Thứ tự xử lý batch phải cố định

Nếu chính sách là first-wins, có thể cố định thứ tự theo manifest file và `lineNumber` (kiểu số), hoặc truy vấn SQL với `ORDER BY` đủ cột để phân biệt. Không giả định thứ tự liệt kê file, thứ tự duyệt `HashMap` hay thứ tự trả về của SQL không `ORDER BY` là ổn định.

Nếu chạy batch phân tán theo nhiều partition, có thể thay first-wins bằng chính sách chọn đại diện **tất định** theo khóa ưu tiên và tie-breaker. Khi đó audit phải nêu lý do bản nào được ưu tiên, và bảo đảm có cách giải quyết trường hợp hai bản ghi có cùng thứ tự ưu tiên nhưng nội dung khác nhau.

### 8.2. Chạy lại batch có sửa dữ liệu nguồn

Giả sử tệp đầu vào được thay sau lần xử lý đầu. Nếu vẫn giữ `datasetId` cũ nhưng nội dung file hoặc số dòng đổi, hệ thống có thể gán nhầm audit cho dữ liệu khác. Cần định danh **phiên bản dataset** bằng manifest ID, checksum hoặc bản snapshot bất biến, và lưu rõ lineage.

Một batch backfill được chủ ý chạy lại với policy mới có thể tạo kết quả dedup khác; nên xuất bản một **phiên bản kết quả** và so sánh trước/sau, tránh ghi đè lịch sử mà không có vết giải thích.

## 9. Streaming: sự kiện phát lại, state, TTL và late data

Streaming khác batch ở chỗ nguồn có thể tiếp tục vô hạn, bản ghi đến không theo event time và một sự kiện có thể được phát lại sau nhiều giờ. Bộ xử lý phải ghi audit mà vẫn giữ tính đúng đắn khi **replay**, **rebalance** hoặc **checkpoint recovery**.

### 9.1. Lưu state theo khóa dedup

Một state tối thiểu có thể là:

~~~text
state[dedupKey] = {
    retainedRecordRef,
    canonicalFingerprint,
    schemaVersion,
    policyVersion,
    firstSeenAt,
    expiresAt
}
~~~

Khi sự kiện mới đến:

~~~text
nếu parse/validate thất bại:
    gửi lỗi dữ liệu và metadata sang quarantine
ngược lại nếu dedupKey chưa có state:
    tạo state, ghi bản đại diện
ngược lại nếu payload canonical tương đương:
    ghi audit EXACT_DUPLICATE, không ghi lại kết quả nghiệp vụ
ngược lại:
    ghi audit KEY_CONFLICT, chuyển hồ sơ sang kiểm tra
sau khi các đầu ra và state đã bền vững:
    tiến hành checkpoint/commit nguồn theo cơ chế hệ thống
~~~

Đây là **mô hình logic**, không phải đoạn mã đủ để khẳng định giao nhận exactly-once. Các framework như Kafka Streams, Flink hoặc Spark có cơ chế state và checkpoint khác nhau; cần kiểm tra hợp đồng của cả sink đích.

### 9.2. TTL và phạm vi chống trùng

Không thể giữ khóa của mọi sự kiện mãi mãi trong RAM nếu luồng không giới hạn. Thường phải chọn **cửa sổ dedup** hoặc thời hạn lưu state phù hợp với khả năng phát lại và yêu cầu nghiệp vụ.

Ví dụ: chỉ giữ khóa đã thấy trong 24 giờ. Một bản sao `pay-101` đến sau 25 giờ có thể được coi là bản ghi mới nếu không có tầng bảo vệ khác. Do đó, “dedup trong 24 giờ” **không tương đương** “không bao giờ xử lý trùng”. Nếu nguồn có thể replay 90 ngày, cần nâng thời hạn hoặc sử dụng một kho định danh bền vững/sink có unique constraint phù hợp.

Cần phân biệt:

- **TTL theo processing time**: state hết hạn sau khoảng thời gian xử lý; đơn giản hơn nhưng nhạy với thời gian đến muộn và replay.
- **Window theo event time**: nhóm theo thời điểm nghiệp vụ và kết hợp watermark/allowed lateness; yêu cầu định nghĩa rõ chính sách sự kiện ngoài cửa sổ.
- **Khóa duy nhất bền vững ở sink**: bảo vệ các nghiệp vụ phải chống trùng lâu dài, thường dùng cùng ID từ nguồn và thao tác ghi nguyên tử.

Khi state đã hết hạn, audit nên ghi khả năng không xác minh được trùng do quá hạn nếu hợp đồng yêu cầu, thay vì chắc chắn tuyên bố mọi ID mới là sự kiện chưa từng xử lý.

### 9.3. Partition và race condition

Nếu hai worker đồng thời thấy `eventId=pay-101` nhưng bộ nhớ riêng đều chưa có khóa, cả hai có thể quyết định KEEP. Để chống điều này, cần một trong các cơ chế:

- Route cùng dedupKey về một partition/owner có thứ tự xử lý nhất quán.
- Dùng state store hoặc database có thao tác **insert-if-absent** nguyên tử theo khóa.
- Sử dụng giao dịch/unique constraint để chỉ một bản đại diện được commit.
- Đưa xung đột đồng thời vào quy trình retry và audit có thể truy nguyên.

Khóa partition phải **cùng quy tắc chuẩn hóa** với khóa dedup. Nếu thay quy tắc mã hóa/Unicode sau khi state đã có dữ liệu, cần kế hoạch di trú state, repartition hoặc backfill; nếu không, cùng sự kiện có thể được coi là khóa khác.

### 9.4. Replay và checkpoint

Trong cơ chế at-least-once, consumer có thể:

1. Nhận bản ghi tại offset N.
2. Phân loại trùng và ghi audit hoặc kết quả nghiệp vụ.
3. Gặp sự cố trước khi commit offset N.
4. Nhận lại đúng bản ghi sau restart.

Cần bảo đảm **audit không bị nhân đôi** và **sự kiện đã được ghi thành công không được cộng lại vào aggregate**. Một audit key theo vị trí nguồn và policyVersion hỗ trợ upsert idempotent. Nếu source offset thay đổi khi re-publish cùng sự kiện, dedupKey nghiệp vụ vẫn cần phát hiện trùng giữa các lần phát.

Không nên tự gọi việc ghi audit + checkpoint là “exactly-once” nếu chúng không nằm trong cùng phạm vi transaction hoặc không có giao thức đảm bảo tương đương. Thước đo là **hành vi thực của toàn đường dữ liệu**, gồm sink và khôi phục lỗi.

### 9.5. Backpressure và luồng kiểm tra chậm

Audit và quarantine cũng là các nhánh đầu ra cần tài nguyên. Nếu luồng audit chậm hoặc đầy nhưng pipeline vẫn commit bản ghi nguồn, có thể mất chứng cứ loại bỏ. Cần buffer giới hạn, retry có backoff, metric lag và quy tắc tạm dừng/giảm tốc. Không giữ payload vô hạn trong RAM hoặc bỏ audit vì “chỉ là log” khi chính sách yêu cầu audit đầy đủ.

## 10. Quy trình kiểm tra và xử lý lại bản ghi bị loại

Audit có giá trị khi đội vận hành có thể dùng nó để tìm nguyên nhân và thực hiện hành động phù hợp.

### 10.1. Từ audit đến hồ sơ điều tra

Một quy trình tham khảo:

1. Dashboard phát hiện tỷ lệ `EXACT_DUPLICATE` hoặc `KEY_CONFLICT` tăng bất thường.
2. Người kiểm tra lọc theo `datasetId`, `reasonCode`, `dedupPolicyVersion` và thời gian.
3. Hệ thống truy vết `sourceRecordId` của bản ghi bị loại và `retainedRecordRef`.
4. Người có quyền xem phần payload cần thiết tại kho nguồn/quarantine và so sánh theo canonical schema.
5. Xác nhận đó là retry hợp lệ, nguồn gửi dữ liệu mâu thuẫn, lỗi chuẩn hóa, khóa dedup sai hoặc bản cập nhật nghiệp vụ thực sự.
6. Ghi quyết định điều tra, phiên bản sửa lỗi và kế hoạch reprocess nếu có.
7. Chạy lại có kiểm soát, đối soát kết quả và đóng hồ sơ.

Một **bản sao trùng hoàn toàn** thường chỉ cần chứng cứ và metric. **Xung đột cùng khóa** cần mức ưu tiên kiểm tra cao hơn, đặc biệt nếu khác amount/currency hoặc trạng thái thanh toán.

### 10.2. Không “phục hồi” bản bị loại một cách mù quáng

Nếu phát hiện bộ khử trùng lặp chọn sai bản đại diện, việc đơn giản phát lại toàn bộ các bản ghi bị loại có thể tạo **giao dịch trùng** mới. Cần xác định quyết định cũ đã ghi xuống sink nào, có thể **retract/correction/upsert** hay phải backfill lại từ snapshot.

Quá trình reprocess nên có:

- `reprocessId` và `policyVersion` mới khi quy tắc thay đổi.
- Phạm vi nguồn cần tính lại, bao gồm bản đại diện lẫn bản từng bị loại.
- Cơ chế tránh ghi trùng và so sánh trước/sau theo khóa nghiệp vụ.
- Dấu vết ai/hệ thống nào phê duyệt, thời gian và kết quả đối soát.
- Khả năng rollback hoặc phát hành phiên bản kết quả mới nếu tác động rộng.

Nếu cùng `eventId` có hai amount khác nhau, một bên không thể mặc nhiên được coi là đúng chỉ vì ghi trước. Cần giải quyết xung đột theo nguồn dữ liệu có thẩm quyền hoặc quy trình nghiệp vụ.

## 11. Các chỉ số theo dõi và cảnh báo

Phân biệt rõ số bản ghi nguồn, số lần xử lý, số bản ghi giữ lại và số quyết định audit.

| Chỉ số | Ý nghĩa |
| --- | --- |
| `source_records_read` | Số lần xuất hiện được đọc trong phạm vi batch/offset xác định |
| `records_validated`, `records_invalid` | Số bản ghi qua bước kiểm tra hợp đồng hoặc bị loại vì dữ liệu sai |
| `dedup_kept` | Số bản ghi đại diện được giữ |
| `dedup_exact_dropped` | Số bản sao trùng hoàn toàn bị bỏ |
| `dedup_key_conflict` | Số bản ghi cùng khóa có payload không tương đương |
| `dedup_audit_written` | Số quyết định audit đã ghi bền vững |
| `dedup_audit_write_failures` | Số lỗi ghi audit cần retry/cảnh báo |
| `unique_dedup_keys` | Số khóa khác nhau trong phạm vi xử lý |
| `dedup_state_size`, `dedup_state_evictions` | Chi phí và mức rủi ro hết hạn state |
| `late_duplicates`, `replay_attempts` | Bản sao đến muộn và số lượt xử lý lại |
| `aggregate_total_after_dedup` | Tổng hợp nghiệp vụ sau khử trùng, phải tách currency |
| `conflict_review_backlog` | Số hồ sơ xung đột đang chờ xử lý |

**Ví dụ cảnh báo:** tỷ lệ duplicate tăng đột ngột từ 1% lên 25% sau một đợt triển khai có thể là producer đang retry quá mức hoặc consumer sai commit offset. Tỷ lệ conflict tăng cao có thể chỉ ra khóa dedup quá rộng hoặc schema normalization sai. Ngưỡng cảnh báo phải dựa trên baseline thật, không sử dụng các tỷ lệ minh họa như chuẩn chung.

Cần tách metric của **attempt** và **unique source occurrence**: một bản ghi bị retry ba lần có thể tạo ba lần thực thi nhưng chỉ một quyết định audit logic khi sink hỗ trợ idempotency.

## 12. Ma trận kiểm thử chức năng và phục hồi

| Trường hợp kiểm thử | Đầu vào / tình huống | Kỳ vọng |
| --- | --- | --- |
| T01 | Một sự kiện hợp lệ | KEEP, không tạo audit loại bỏ |
| T02 | Hai bản sao cùng ID, cùng nội dung canonical | 1 KEEP, 1 `EXACT_DUPLICATE`, có tham chiếu bản giữ |
| T03 | Cùng ID nhưng amount khác | 1 KEEP theo chính sách, 1 `KEY_CONFLICT` cách ly |
| T04 | Hai giao dịch khác ID, cùng amount và khách hàng | Giữ cả hai nếu hợp đồng dùng eventId |
| T05 | Thiếu eventId | Nhánh lỗi dữ liệu; không coi là duplicate |
| T06 | `12.5` và `12.50` USD | Cùng payload nếu schema xác nhận chuẩn hóa scale 2 |
| T07 | `12.50 USD` và `12.50 EUR` | Xung đột nội dung nếu cùng ID; không coi là cùng tiền |
| T08 | Unicode NFC và NFD trong khóa | Kết quả đúng theo chính sách normalization được công bố |
| T09 | Một eventId xuất hiện qua hai nguồn | Dedupe hoặc không tùy phạm vi khóa đã được xác nhận |
| T10 | Cùng `orderId`, revision 2 và revision 3 | Xử lý update hợp lệ, không loại như exact duplicate |
| T11 | Batch ví dụ sáu dòng | KEEP=3, EXACT=2, CONFLICT=1, tổng USD=22.75 |
| T12 | Đổi thứ tự List khi dùng first-wins | Bản đại diện có thể đổi; test làm rõ yêu cầu snapshot/thứ tự |
| T13 | File được sửa nhưng dùng lại datasetId | Phát hiện bất nhất phiên bản nguồn/checksum |
| T14 | Ghi kết quả chính xong, ghi audit thất bại | Không commit batch; retry có thể hoàn thiện audit mà không nhân đôi kết quả |
| T15 | Audit sink nhận cùng quyết định hai lần | Một audit logic nhờ unique key/upsert |
| T16 | Hai worker cùng thấy khóa chưa tồn tại | Chỉ một KEEP được commit theo cơ chế atomic/partition |
| T17 | Kafka replay sau checkpoint lỗi | Không cộng doanh thu trùng, audit không bị nhân đôi |
| T18 | Bản sao đến sau TTL state | Hành vi theo cửa sổ đã công bố; cảnh báo nguy cơ ngoài phạm vi chống trùng |
| T19 | Hai payload mâu thuẫn nhưng cùng audit key | Báo lỗi tính nhất quán, không im lặng bỏ một quyết định |
| T20 | Xử lý lại bằng policyVersion mới | Có dấu vết policy mới, đối soát và không ghi đè lịch sử mơ hồ |

### 12.1. Kiểm tra bất biến

Với ví dụ sáu bản ghi đã parse, phân loại thành công và chưa có lỗi kỹ thuật:

\[
N_{\text{input}} =
N_{\text{kept}} + N_{\text{duplicate}} + N_{\text{conflict}}
\]

Với mỗi bản ghi audit trùng, bất biến kiểm tra là:

\[
\text{dedupKey}_{\text{discarded}}
=
\text{dedupKey}_{\text{retained}}
\]

và với `EXACT_DUPLICATE`, payload canonical phải tương đương theo chính sách. Với `KEY_CONFLICT`, phải có ít nhất một khác biệt được hợp đồng coi là có ý nghĩa và hồ sơ cần kiểm tra.

Tránh lập phương trình đơn giản `sum(input amounts) - sum(duplicates) = sum(output)` khi trong input có `KEY_CONFLICT`, đa tiền tệ, hoàn tiền hoặc sự kiện cập nhật; cần định nghĩa rõ cách tính và phạm vi dữ liệu.

## 13. Bài tập thực hành: kiểm tra trùng giao dịch qua hai nguồn

Một hệ thống thanh toán nhận:

- **File batch** gồm giao dịch lịch sử, có thể được chạy lại.
- **Topic sự kiện** phát giao dịch mới, đôi lúc phát lại sau reconnect.
- **Database** lưu kết quả tổng hợp theo `customerId` và `currency`.

Hợp đồng dự kiến: `eventId` duy nhất trên toàn hệ thống và không tái sử dụng, `amount` là decimal theo currency, `eventTime` là thời gian nghiệp vụ. Có tình huống file lịch sử và topic chứa cùng giao dịch.

Yêu cầu:

1. Định nghĩa khóa dedup và phép so payload canonical, nêu rõ trường nào không tham gia so sánh (ví dụ thời điểm ingest).
2. Thiết kế audit gồm định danh lần xuất hiện, lý do loại, bản ghi đại diện và policyVersion.
3. Viết hàm phân loại theo batch bằng Java `Map`, rồi dùng Stream API tổng hợp số bản ghi theo reason.
4. Chứng minh một bản sao exact không làm tăng tổng tiền; xung đột amount được đưa vào nơi kiểm tra.
5. Đề xuất một cơ chế chống trùng giữa file và topic khi hai nguồn chạy song song.
6. Xử lý sự cố ghi vào database thành công nhưng ghi audit thất bại; xác định khi nào được commit offset/batch.
7. Chọn phạm vi dedup state và retention để có thể replay lịch sử 30 ngày.
8. Xây dựng cảnh báo cho tỷ lệ duplicate và conflict tăng đột biến.

**Gợi ý giải:**

- Nếu `eventId` thật sự duy nhất toàn hệ thống, có thể dùng cùng namespace cho hai nguồn; nếu không, phải xác nhận lại khóa nghiệp vụ thay thế.
- `sourceRecordId` cần phân biệt sự xuất hiện ở file (fileId + rowId) và sự xuất hiện ở topic (topic + partition + offset).
- Dùng unique key/idempotent upsert cho đại diện sự kiện và audit. Nếu không có transaction chung, cân nhắc outbox hoặc quy trình ghi bù với checkpoint an toàn.
- Với replay 30 ngày, TTL state 24 giờ không đủ để tuyên bố chống trùng toàn bộ phạm vi; cần mở rộng state hoặc có lớp khóa bền vững ở sink.
- Có thể phát hiện và giải quyết xung đột sau khi so bản ghi giữ với bản bị cách ly, rồi backfill có kiểm soát nếu thay đổi đại diện.

## 14. Checklist trước khi vận hành

- [ ] Đã công bố khóa dedup, phạm vi duy nhất, schema và chính sách so sánh canonical.
- [ ] Phân biệt exact duplicate, key conflict, update hợp lệ, invalid record và sự kiện đến muộn.
- [ ] Quy tắc chọn bản đại diện rõ ràng, có tie-breaker nếu cần xử lý phân tán.
- [ ] Mỗi bản ghi bị loại/cách ly có audit chỉ rõ sourceRecordId, dedupKey, reasonCode và retainedRecordRef.
- [ ] Audit lưu phiên bản schema, phiên bản chính sách, thời điểm quyết định và dữ liệu lineage đủ để tái hiện.
- [ ] Không ghi payload nhạy cảm vào log mở; có quyền truy cập, retention và cách truy xuất bản gốc.
- [ ] Đã có idempotent key cho bản ghi nghiệp vụ và bản ghi audit khi retry.
- [ ] Có cơ chế đảm bảo ghi các đầu ra cần thiết trước khi commit batch/offset.
- [ ] Đã xác định TTL, cửa sổ dedup, watermark, xử lý late data và phạm vi chống trùng.
- [ ] Đã kiểm thử replay, concurrency, crash giữa các sink, xử lý lỗi audit và xung đột cùng khóa.
- [ ] Có đối soát số bản ghi giữ, số bản bị loại, số xung đột và tổng hợp sau dedup.
- [ ] Có quy trình kiểm tra, sửa lỗi, reprocess và ghi dấu vết quyết định mới.

**Kết luận:** Trong khử trùng lặp, việc không đưa một bản ghi vào nhánh xử lý chính là **một quyết định dữ liệu cần giải thích được**. Ghi nhận lý do, vị trí nguồn, bản đại diện, phiên bản chính sách và chứng cứ liên quan giúp pipeline DATA_PROCESSING tránh tính trùng, phát hiện xung đột và kiểm chứng kết quả khi batch hoặc streaming được chạy lại. Java Collections và Stream API hỗ trợ cài đặt phân loại và thống kê, còn hệ thống vận hành phải bổ sung audit bền vững, idempotency, kiểm soát state và đối soát để bảo đảm tính đúng đắn đầu cuối.
