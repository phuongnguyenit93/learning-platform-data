# Giữ bản gốc và dấu vết của thay đổi khi cần đối soát

Chuẩn hóa dữ liệu thường làm đầu vào dễ sử dụng hơn: xóa khoảng trắng thừa, thống nhất trạng thái, chuyển chuỗi tiền thành kiểu số, quy đổi thời gian về một mốc chuẩn và bổ sung thông tin từ bảng tham chiếu. Nhưng sau nhiều bước biến đổi, nếu báo cáo doanh thu bị lệch, câu hỏi khó nhất lại là: **số liệu này đã được tạo ra từ bản ghi gốc nào, áp dụng quy tắc gì, và dữ liệu đã thay đổi ở đâu?**

Ví dụ, nguồn gửi `" paid "`, hệ thống lưu `PAID`; nguồn gửi `2026-11-29T00:05:00+07:00`, hệ thống lưu `2026-11-28T17:05:00Z`. Hai phép chuẩn hóa có thể đúng, nhưng nếu chỉ còn giá trị sau xử lý, ta không dễ biết nguồn đã gửi gì, quy tắc nào được áp dụng hay vì sao một bản ghi bị cách ly. **Giữ bản gốc và dấu vết thay đổi** giúp truy vết, đối soát, tính lại kết quả sau khi sửa quy tắc và giải thích được báo cáo.

Trong chương **Chuẩn hóa dữ liệu** của module **DATA_PROCESSING**, bài này kết nối kỹ thuật chuẩn hóa với các thao tác **lọc, biến đổi, gom nhóm, join và tổng hợp** bằng Java Collections và Stream API. Cùng một nguyên tắc truy vết còn cần thiết cho xử lý **batch, streaming và phân tán** khi phải phục hồi trạng thái, xử lý cửa sổ thời gian, điều tiết tải, phát lại dữ liệu lỗi và kiểm chứng kết quả.

## 1. Phân biệt bản gốc, bản chuẩn hóa và dấu vết xử lý

Một thiết kế dễ đối soát thường phân biệt ba loại dữ liệu:

| Thành phần | Lưu điều gì? | Mục đích chính | Ví dụ |
| --- | --- | --- | --- |
| **Bản gốc (raw)** | Dữ liệu đúng như đã nhận, kèm nguồn và vị trí/phiên bản nguồn | Đối chiếu với đầu vào, điều tra lỗi, xử lý lại | Dòng `E-1, paid ,100000,2026-11-29T00:05:00+07:00` |
| **Bản chuẩn hóa (normalized/curated)** | Trường được parse, kiểm tra, thống nhất kiểu và ý nghĩa theo quy tắc | Lọc, join, group, tổng hợp ổn định | `eventId=E-1`, `status=PAID`, `amount=100000`, `eventTime=2026-11-28T17:05:00Z` |
| **Dấu vết xử lý (audit/lineage)** | Bản gốc nào sinh bản nào, phiên bản quy tắc, quyết định nhận/loại, thay đổi và lỗi | Giải thích kết quả, truy ngược và kiểm chứng các bước | `sourceRef`, `ruleVersion`, `rawHash`, `decision=ACCEPTED`, danh sách trường đã đổi |

Ba loại này **không phải ba bản sao giống hệt nhau**. Bản gốc giúp giữ bằng chứng đầu vào; bản chuẩn hóa phục vụ tính toán; dấu vết nối chúng lại với nhau bằng định danh và quyết định có thể giải thích.

```mermaid
flowchart LR
    A["Nguồn: file, API, CDC, event"] --> B["Ghi bản gốc + sourceRef"]
    B --> C["Parse và kiểm tra schema"]
    C -->|"Đạt"| D["Chuẩn hóa và biến đổi"]
    C -->|"Sai"| X["Cách ly + reasonCode"]
    D --> E["Khử trùng, lọc, join, group, sum"]
    E --> F["Kết quả có khóa + metricVersion"]
    C -.-> G["Dấu vết quyết định"]
    D -.-> G
    E -.-> G
    F -.-> G
    G -.-> B
```

Đối với hệ thống nhỏ, ba nhóm có thể là những cấu trúc dữ liệu trong một chương trình. Khi cần độ bền và đối soát sau sự cố, bản gốc, bản chuẩn hóa và dấu vết phải được ghi vào nơi lưu phù hợp, có cơ chế commit và chính sách giữ dữ liệu rõ ràng.

## 2. Vì sao không được chỉ lưu bản đã chuẩn hóa?

Hãy xét một tập đơn hàng từ đối tác. Bước chuẩn hóa đầu tiên dùng quy tắc `status.trim().toUpperCase()`, sau đó chọn `PAID` để tính doanh thu. Một tuần sau, đối tác thông báo đã gửi nhầm giá trị `PAID_BACK` nhưng hệ thống hiểu đó là trạng thái không hợp lệ. Nếu chỉ lưu kết quả cuối, ta có thể không biết **bao nhiêu bản ghi đã bị bỏ**, từ nguồn nào và cách đọc lại cho đúng.

Giữ bản gốc cho phép:

1. **Đối soát với nguồn:** so sánh số dòng, checksum, định danh và giá trị thực sự đã nhận, kể cả bản ghi sai định dạng.
2. **Giải thích quyết định:** trả lời vì sao `E-102` được giữ, `E-103` bị cách ly hoặc `E-104` bị loại khỏi doanh thu.
3. **Tái xử lý có kiểm soát (replay/reprocessing):** chạy lại tập dữ liệu gốc bằng quy tắc mới và so sánh đầu ra trước/sau.
4. **Khắc phục lỗi sau phát hành:** khôi phục dữ liệu đã bị chuẩn hóa nhầm, như mất số 0 đầu của mã định danh, đổi múi giờ sai hoặc làm tròn tiền không đúng.
5. **Chứng minh tính đầy đủ:** xác nhận không mất bản ghi giữa nơi nhận, bộ lọc, phép join, phép tổng và nơi ghi kết quả.

Tuy nhiên, giữ bản gốc **không có nghĩa lưu vô hạn mọi dữ liệu**. Hợp đồng cần cân bằng thời hạn đối soát với quyền riêng tư, dung lượng, yêu cầu xóa dữ liệu và quyền truy cập. Bản gốc có thể chứa thông tin nhạy cảm chưa được che hoặc chuẩn hóa, nên cần được bảo vệ chặt hơn dữ liệu báo cáo.

### 2.1. “Nguyên vẹn” cần được định nghĩa chính xác

Giữ một đối tượng đã parse thành JSON mới **không hẳn tương đương** giữ payload gốc: thứ tự trường, khoảng trắng, cách viết số, encoding hoặc trường không được nhận diện có thể đã thay đổi.

- Nếu cần đối chiếu byte-for-byte, lưu **chuỗi byte nhận được**, định dạng/encoding, checksum và thông tin nguồn. Chuyển từ bytes sang `String` có thể đã làm mất khác biệt về encoding nếu giải mã lỗi.
- Nếu hợp đồng chỉ yêu cầu đối chiếu ý nghĩa của bản ghi, có thể lưu biểu diễn được chuẩn hóa có kiểm soát; vẫn phải nêu rõ không giữ được mọi byte gốc.
- Nếu file có thể bị thay thế, `fileName + lineNumber` **chưa phải địa chỉ bền vững**. Nên gắn phiên bản file, object version hoặc content hash của snapshot, cộng vị trí dòng/byte.
- Với broker, `(topic, partition, offset)` định danh **vị trí trong log**, còn `eventId` định danh sự kiện nghiệp vụ theo hợp đồng nguồn. Hai khóa này phục vụ hai cách truy vết khác nhau.

Khi nguồn có chữ ký số hoặc checksum, cần ghi rõ **thuật toán, phạm vi byte được băm/ký và nơi tin cậy để đối chiếu**. Một hash trùng khớp giúp kiểm tra tính toàn vẹn, nhưng **hash tự tính và tự lưu ở cùng một nơi không tự chứng minh nguồn phát dữ liệu đáng tin hoặc dữ liệu chưa bị sửa có chủ ý**.

## 3. Những metadata nào cần đi cùng bản gốc?

Một dấu vết tốt bắt đầu từ lúc thu thập, trước khi biết bản ghi có hợp lệ hay không.

| Metadata | Ví dụ | Dùng để làm gì? |
| --- | --- | --- |
| `sourceSystem` | `payment-partner-A` | Xác định hệ thống phát dữ liệu |
| `sourceRef` | `file-version=42, line=17` hoặc `(topic, partition, offset)` | Tìm đúng vị trí đầu vào đã nhận |
| `ingestedAt` | `2026-11-29T03:15:00Z` | Đo lúc nhận, phân biệt với lúc giao dịch xảy ra |
| `rawHash` | SHA-256 trên payload gốc | Kiểm tra nội dung raw còn khớp không |
| `schemaVersion` | `payment-event.v2` | Biết cách parse và giải thích trường |
| `eventId`/`businessKey` | `E-101`/`(tenant, orderId)` | Phát hiện gửi trùng và nối về thực thể nghiệp vụ |
| `runId`/`attempt` | `batch-20261129-01`/`2` | Phân biệt một lần chạy và lần thử lại |
| `ruleVersion` | `normalize-v3` | Biết bộ quy tắc biến đổi đã dùng |
| `referenceSnapshot` | `customers@2026-11-28` | Tái tạo phép join với dữ liệu tham chiếu cùng phiên bản |
| `decision`/`reasonCode` | `REJECTED / INVALID_AMOUNT` | Giải thích dữ liệu đi đâu và vì sao |
| `outputKey`/`metricVersion` | `(day, segment)`/`v5` | Liên kết đến kết quả hoặc phiên bản chỉ số |

Không nhất thiết ghi mọi trường cho mọi hệ thống. Cần chọn những trường **đủ để tái dựng quyết định** trong phạm vi nghiệp vụ. `runId` là lần chạy, `eventId` là định danh logic; **không lấy `runId` làm khóa chống trùng** vì cùng sự kiện có thể được xử lý lại ở nhiều run khác nhau.

### 3.1. Dấu vết thay đổi ở mức bản ghi và mức trường

**Lineage mức bản ghi** trả lời “bản ghi kết quả này đến từ những bản ghi gốc nào?”. **Lineage mức trường** trả lời “trường này được tính từ trường nguồn nào, theo quy tắc nào?”. Ví dụ:

| Giá trị gốc | Giá trị chuẩn | Quy tắc | Cần lưu gì? |
| --- | --- | --- | --- |
| `" paid "` | `PAID` | `trim`, `toUpperCase(Locale.ROOT)` | `field=status`, before/after hoặc mã quy tắc |
| `" 100000 "` | `BigDecimal("100000")` | Xóa khoảng trắng, parse số tiền nguyên VND | Trường nguồn, đơn vị và phiên bản quy tắc |
| `2026-11-29T00:05:00+07:00` | `2026-11-28T17:05:00Z` | `OffsetDateTime -> Instant` | Giữ event time gốc và zone/offset |
| `customerId=C1` | `segment=VIP` | Join snapshot phân khúc | Khóa join và phiên bản bảng tham chiếu |

Không nên lặp vô điều kiện **toàn bộ giá trị gốc** vào audit log: vừa tốn dung lượng vừa làm tăng nơi chứa dữ liệu nhạy cảm. Một cách thường dùng là lưu `sourceRef`, định danh, mã quy tắc và giá trị trước/sau **chỉ ở những trường cần giải thích**; giữ payload gốc tại vùng dữ liệu có kiểm soát truy cập. Với dữ liệu nhạy cảm, nhật ký có thể chỉ lưu tên trường, loại thay đổi và định danh tham chiếu.

### 3.2. Nhật ký xử lý nên bổ sung, không âm thầm sửa lịch sử

Nếu một lần chạy cũ đã ghi quyết định `REJECTED` và lần chạy mới chấp nhận cùng bản ghi sau khi sửa quy tắc, hãy giữ được **cả hai quyết định theo phiên bản/run**. Việc cập nhật trạng thái hiện hành của bản ghi là cần thiết, nhưng không nên xóa mất thông tin “đã từng bị từ chối vì sao”. Có thể dùng audit log theo kiểu append-only hoặc phiên bản hóa thích hợp, tùy yêu cầu truy vết và chính sách lưu trữ.

## 4. Hợp đồng chuẩn hóa phải bảo toàn điều gì?

Các thao tác làm sạch có thể thay đổi cách biểu diễn, nhưng không được tự ý đổi **ý nghĩa**.

| Bước xử lý | Điều cần giữ hoặc kiểm chứng | Rủi ro khi không có dấu vết |
| --- | --- | --- |
| **Parse schema** | Có thể xác định nguồn, vị trí bản ghi; báo lỗi khi thiếu trường | Mất bản ghi lỗi mà không biết nguồn |
| **Chuẩn hóa chuỗi** | Giữ nguyên định danh nếu ID phân biệt hoa/thường; chỉ chuẩn hóa enum theo hợp đồng | Gộp nhầm hai khách hoặc hai đơn khác nhau |
| **Chuẩn hóa số** | Đơn vị tiền và độ chính xác; không tự làm tròn khoản tiền không hợp lệ | Tổng doanh thu không khớp nguồn |
| **Chuẩn hóa thời gian** | Giữ cùng một `Instant`, tách event/ingestion/processing time | Giao dịch bị chuyển sai ngày báo cáo |
| **Lọc** | Đếm riêng bản ghi hợp lệ nhưng không thuộc chỉ số và bản ghi lỗi | Không thể giải thích chênh lệch số lượng |
| **Chống trùng** | Cùng logical event chỉ góp kết quả một lần, nhận biết xung đột cùng ID | Retry làm tăng doanh thu |
| **Join** | Chọn đúng khóa, bội số join và phiên bản tham chiếu | Một giao dịch nhân đôi khi bảng dimension trùng khóa |
| **Group, aggregate** | Mỗi đóng góp thuộc nhóm được định nghĩa; tổng nhóm khớp tổng đầu vào đủ điều kiện | Không thể truy về giao dịch làm lệch một nhóm |
| **Ghi kết quả** | Khóa nhóm và phiên bản ổn định; retry không tạo thêm giá trị | Hai lần tính lại tạo hai hàng cùng chỉ số |

Với một lần nhận dữ liệu, có thể định nghĩa **các nhánh loại trừ nhau**: `ACCEPTED_UNIQUE`, `DUPLICATE_DELIVERY`, `REJECTED`. Khi đó, trong cùng một phạm vi nguồn/offset/run:

```text
receivedCount = acceptedUniqueCount + duplicateDeliveryCount + rejectedCount
acceptedUniqueCount = includedByRuleCount + excludedByRuleCount
sum(groupTotals) = sum(amount của các sự kiện hợp lệ, duy nhất, đủ điều kiện)
```

Đây là **hợp đồng minh họa**, không phải công thức bất biến cho mọi pipeline. Nếu có trạng thái `PENDING_REFERENCE`, `RETRYING` hay cửa sổ vẫn mở, phải bổ sung các nhánh vào phép đối soát. Khi nhóm theo sliding window chồng nhau, một sự kiện có thể đóng góp vào nhiều cửa sổ; tổng các cửa sổ có thể khác tổng duy nhất của các sự kiện và cần kiểm chứng theo đúng quy tắc cửa sổ.

## 5. Ví dụ Java 17: giữ raw, ghi audit và đối soát kết quả

Ta xét một nguồn CSV tối giản gồm bốn trường `eventId,status,amountVnd,eventTime`. Bài toán: chuẩn hóa trạng thái, số tiền VND và thời gian, chống trùng theo `eventId` của **một nguồn duy nhất**, chỉ tính `PAID`, rồi gom doanh thu theo ngày Việt Nam. Mỗi dòng nhận được luôn có một mục audit, kể cả khi parse thất bại.

Quy tắc của ví dụ:

- Chuỗi input được giữ nguyên trong `RawRow`. `sourceRef` là `source#lineNumber`, mô phỏng một file đã chốt phiên bản.
- Chuẩn hóa ID bằng `trim` theo hợp đồng ví dụ; ID phân biệt chữ hoa/thường. `status` được `trim` và viết hoa.
- `amountVnd` phải là số nguyên không âm, dùng `BigDecimal`. `eventTime` phải có offset và được chuyển thành `Instant`.
- Cùng `eventId`, cùng toàn bộ giá trị chuẩn hóa: lần gửi trùng. Cùng `eventId`, giá trị chuẩn hóa khác: cách ly **lần nhận xung đột**, giữ sự kiện đã được nhận trước theo chính sách ví dụ.
- `CANCELLED` là trạng thái hợp lệ nhưng không góp vào doanh thu. Bản ghi sai schema, tiền âm hoặc timestamp không rõ offset vào nhánh `REJECTED`.
- Audit lưu mã quyết định, lý do, danh sách trường thay đổi và **SHA-256 của chuỗi raw đã nhận**. Dùng hash để đối chiếu tính toàn vẹn; không coi hash là cách ẩn danh.

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class NormalizationTraceDemo {
    record RawRow(String source, int lineNumber, String payload) {
        String sourceRef() { return source + "#" + lineNumber; }
    }

    record Change(String field, String before, String after, String rule) {}

    record Event(String id, String status, BigDecimal amountVnd,
                 Instant eventTime) {}

    record Candidate(Event event, List<Change> changes) {}

    record Audit(String sourceRef, String rawSha256, String ruleVersion,
                 String eventId, String decision, String reason,
                 List<Change> changes) {}

    static final String RULE_VERSION = "normalize-v1";
    static final ZoneId REPORT_ZONE = ZoneId.of("Asia/Ho_Chi_Minh");

    static String rawHash(String payload) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(payload.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(hash);
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }

    static String required(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_FIELD");
        }
        return value.trim();
    }

    static void addChange(List<Change> changes, String field,
                          String before, String after, String rule) {
        if (!Objects.equals(before, after)) {
            changes.add(new Change(field, before, after, rule));
        }
    }

    static Candidate normalize(RawRow raw) {
        // Chỉ là CSV đơn giản không chứa dấu phẩy được quote.
        String[] fields = raw.payload().split(",", -1);
        if (fields.length != 4) {
            throw new IllegalArgumentException("COLUMN_COUNT");
        }
        List<Change> changes = new ArrayList<>();

        String id = required(fields[0]);
        addChange(changes, "eventId", fields[0], id, "TRIM_ID");

        String status = required(fields[1]).toUpperCase(Locale.ROOT);
        addChange(changes, "status", fields[1], status, "NORMALIZE_STATUS");
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("UNKNOWN_STATUS");
        }

        String amountText = required(fields[2]);
        if (!amountText.matches("[0-9]+")) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(amountText);
        addChange(changes, "amountVnd", fields[2],
                  amount.toPlainString(), "PARSE_INTEGER_VND");

        String timeText = required(fields[3]);
        Instant when = OffsetDateTime.parse(timeText).toInstant();
        addChange(changes, "eventTime", fields[3],
                  when.toString(), "TO_INSTANT_UTC");

        return new Candidate(
            new Event(id, status, amount, when), List.copyOf(changes));
    }

    public static void main(String[] args) {
        List<RawRow> rawStore = List.of(
            new RawRow("orders.csv@v1", 1,
                " E-1 , paid , 100000 ,2026-11-28T17:05:00Z"),
            new RawRow("orders.csv@v1", 2,
                "E-2,CANCELLED,40000,2026-11-28T10:00:00+07:00"),
            new RawRow("orders.csv@v1", 3,
                "E-1,PAID,100000,2026-11-29T00:05:00+07:00"),
            new RawRow("orders.csv@v1", 4,
                "E-3,PAID,-1000,2026-11-29T12:00:00+07:00"),
            new RawRow("orders.csv@v1", 5,
                "E-4,PAID,25000,2026-11-28T23:50:00+07:00"),
            new RawRow("orders.csv@v1", 6,
                "E-1,PAID,110000,2026-11-29T00:05:00+07:00"),
            new RawRow("orders.csv@v1", 7,
                "E-5, paid,30000,2026-11-29T13:00:00+07:00")
        );

        Map<String, Event> acceptedById = new LinkedHashMap<>();
        List<Audit> auditLog = new ArrayList<>();

        for (RawRow raw : rawStore) {
            String sha256 = rawHash(raw.payload());
            try {
                Candidate candidate = normalize(raw);
                Event event = candidate.event();
                Event previous = acceptedById.putIfAbsent(event.id(), event);

                String decision;
                String reason;
                if (previous == null) {
                    decision = "ACCEPTED";
                    reason = "VALID_UNIQUE_EVENT";
                } else if (previous.equals(event)) {
                    decision = "DUPLICATE";
                    reason = "SAME_NORMALIZED_EVENT";
                } else {
                    decision = "REJECTED";
                    reason = "CONFLICTING_EVENT_ID";
                }
                auditLog.add(new Audit(raw.sourceRef(), sha256,
                    RULE_VERSION, event.id(), decision, reason,
                    candidate.changes()));
            } catch (IllegalArgumentException | DateTimeException ex) {
                auditLog.add(new Audit(raw.sourceRef(), sha256,
                    RULE_VERSION, null, "REJECTED",
                    "INVALID_INPUT: " + ex.getMessage(), List.of()));
            }
        }

        // Chỉ tổng hợp các sự kiện đã nhận hợp lệ, duy nhất và PAID.
        Map<LocalDate, BigDecimal> revenueByDay = acceptedById.values()
            .stream().filter(e -> e.status().equals("PAID"))
            .collect(Collectors.groupingBy(
                e -> e.eventTime().atZone(REPORT_ZONE).toLocalDate(),
                TreeMap::new,
                Collectors.reducing(BigDecimal.ZERO,
                    Event::amountVnd, BigDecimal::add)
            ));

        long duplicates = auditLog.stream()
            .filter(a -> a.decision().equals("DUPLICATE")).count();
        long rejected = auditLog.stream()
            .filter(a -> a.decision().equals("REJECTED")).count();
        long excluded = acceptedById.values().stream()
            .filter(e -> !e.status().equals("PAID")).count();
        long included = acceptedById.size() - excluded;

        BigDecimal expected = acceptedById.values().stream()
            .filter(e -> e.status().equals("PAID"))
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
        BigDecimal actual = revenueByDay.values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Cân đối theo phạm vi một file/snapshot đã nhận.
        if (rawStore.size() != auditLog.size()
                || rawStore.size() != acceptedById.size() + duplicates + rejected
                || acceptedById.size() != included + excluded
                || actual.compareTo(expected) != 0) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueByDay.forEach((day, total) -> System.out.printf(
            "%s | %s VND%n", day, total.toPlainString()));
        System.out.printf("received=%d accepted=%d duplicate=%d rejected=%d "
                + "included=%d excluded=%d total=%s VND%n",
            rawStore.size(), acceptedById.size(), duplicates,
            rejected, included, excluded, actual.toPlainString());

        // Tra ngược bản ghi có quyết định từ chối.
        auditLog.stream().filter(a -> a.decision().equals("REJECTED"))
            .forEach(a -> System.out.printf("%s -> %s%n",
                a.sourceRef(), a.reason()));
    }
}
```

Kết quả dự kiến (các dòng đã sắp theo ngày bởi `TreeMap`):

```text
2026-11-28 | 25000 VND
2026-11-29 | 130000 VND
received=7 accepted=4 duplicate=1 rejected=2 included=3 excluded=1 total=155000 VND
orders.csv@v1#4 -> INVALID_INPUT: INVALID_AMOUNT
orders.csv@v1#6 -> CONFLICTING_EVENT_ID
```

**Cách đọc kết quả:**

1. `E-1` xuất hiện ở hai chuỗi timestamp khác nhau nhưng cùng `Instant`, cùng số tiền và cùng trạng thái sau chuẩn hóa. Lần ở dòng 3 được ghi `DUPLICATE` dù **raw hash khác** dòng 1. Hash của raw kiểm tra nội dung đầu vào; quyết định trùng được dựa vào **định danh và ngữ nghĩa chuẩn hóa** theo hợp đồng.
2. Dòng 6 dùng cùng `eventId=E-1` nhưng số tiền khác, nên được ghi `CONFLICTING_EVENT_ID`. Ví dụ giữ lần đầu đã chấp nhận và cách ly lần xung đột; hệ thống tài chính có thể cần chính sách nghiêm hơn như tạm dừng công bố cả khóa cho đến khi xử lý.
3. `E-2` hợp lệ nhưng `CANCELLED`, nằm trong `accepted` và `excluded`, **không nằm trong tổng doanh thu**. `E-3` có tiền âm nên bị cách ly trước khi tính.
4. `E-4` được tính vào ngày **28/11**, `E-1` và `E-5` vào ngày **29/11** theo `Asia/Ho_Chi_Minh`. Tổng là **25.000 + 100.000 + 30.000 = 155.000 VND**.
5. Có **7 bản ghi raw và 7 dòng audit**. Bất biến số lượt nhận là `7 = 4 unique + 1 duplicate + 2 rejected`; bất biến số sự kiện hợp lệ là `4 = 3 included + 1 excluded`.

Trong ví dụ này, raw chỉ được mô phỏng bằng `List`, hash dùng UTF-8 của **chuỗi đã giải mã**, audit cũng nằm trong RAM. Điều đó giúp thấy rõ logic nhưng **không chứng minh lưu bền vững, lưu đúng byte gốc hay bảo đảm không mất dữ liệu khi crash**. Với CSV sản xuất, hãy dùng parser hỗ trợ quoting/escape; với nguồn nhiều hệ thống, cần khóa sự kiện ghép như `(sourceId, eventId)` thay cho `eventId` đơn lẻ. `List<Change>` minh họa dấu vết trường, có thể cần thay bằng reason code và quy tắc biến đổi để hạn chế ghi dữ liệu nhạy cảm.

## 6. Truy ngược từ báo cáo về bản ghi nguồn

Một hàng báo cáo như `2026-11-29 | 130000 VND` là kết quả **nhiều–một**: không thể chỉ nhìn tổng rồi biết nó gồm những sự kiện nào. Muốn có khả năng giải trình, cần tạo đường dẫn truy vết qua các bước:

```text
ReportKey / metricVersion
  -> runId hoặc checkpoint + outputVersion
    -> groupKey / ruleVersion / referenceSnapshot
      -> EventKey của các đóng góp hoặc tập input range có thể tái dựng
        -> sourceRef -> raw object version -> original bytes
```

Không phải hệ thống nào cũng lưu **danh sách hàng triệu eventId cho từng ô tổng**. Có thể lưu phạm vi offset, snapshot dữ liệu, khóa partition, phiên bản phép tính và dùng truy vấn/tái dựng để tìm các bản ghi đóng góp. Điều kiện là nguồn và phiên bản tham chiếu phải còn khả dụng và cách xử lý phải đủ xác định để chạy lại.

Với phép **join**, dấu vết phải chỉ ra bảng tham chiếu nào đã dùng. Ví dụ cùng `customerId=C1` nhưng phân khúc thay đổi từ `VIP` sang `NEW`, việc tính lại từ raw với **snapshot hiện tại** sẽ đưa giao dịch vào nhóm khác dù raw không thay đổi. Do đó, để tái lập kết quả, phải chọn đúng **phiên bản dữ liệu tham chiếu và chính sách join theo thời gian**.

Với phép **lọc**, cần phân biệt ba trường hợp: bản ghi không parse được (`REJECTED`), bản ghi hợp lệ nhưng không đủ điều kiện chỉ số (`EXCLUDED_BY_RULE`), và bản ghi bị trùng (`DUPLICATE`). Nếu chỉ báo “đầu vào 7, tổng hợp 3” mà không có các nhóm quyết định, số liệu chênh lệch bốn bản ghi sẽ khó giải thích.

## 7. Tái xử lý khi quy tắc chuẩn hóa thay đổi

Giả sử quy tắc `normalize-v1` từ chối chuỗi tiền `"100000.00"` vì chỉ chấp nhận số nguyên không có phần thập phân. Sau khi xác nhận với nguồn rằng `.00` là biểu diễn hợp lệ của số VND nguyên, ta có thể triển khai `normalize-v2` và **chạy lại raw đã lưu**. Khi đó cần:

1. **Giữ nguyên tập đầu vào:** cùng raw snapshot hoặc cùng các khoảng offset, có hash/phiên bản để đối chiếu.
2. **Ghi phiên bản code và cấu hình:** quy tắc parse, timezone, logic lọc, các bảng tham chiếu và cách tính chỉ số.
3. **Chạy thành một đợt có định danh riêng:** không âm thầm ghi đè audit của lần chạy cũ.
4. **So sánh sự khác biệt:** số accepted/rejected, số nhóm, số tiền, những ID đổi trạng thái hoặc đổi khóa nhóm.
5. **Công bố kết quả mới theo khóa/phiên bản:** ghi upsert, thay thế snapshot hoặc xuất bản phiên bản metric mới theo hợp đồng; tránh tạo bản ghi nhóm trùng.
6. **Lưu quyết định chuyển đổi:** ai/chương trình nào áp dụng quy tắc mới, khi nào và phạm vi nào được tính lại, trong mức truy vết được phép.

Nếu chỉ lưu raw mà **không lưu phiên bản bảng join hoặc bản cấu hình xử lý**, phép tái xử lý có thể cho kết quả khác dù code không đổi. Nếu chỉ lưu audit mà **không còn raw**, có thể giải thích một số quyết định nhưng không chắc tái dựng được toàn bộ nội dung bản ghi. Hai loại dữ liệu bổ trợ nhau.

### Đối chiếu kết quả trước và sau khi sửa quy tắc

| Chỉ số so sánh | Câu hỏi cần trả lời |
| --- | --- |
| `acceptedCount` | Có thêm hoặc mất bản ghi hợp lệ không? Vì sao? |
| `rejectedByReason` | Mã lỗi nào giảm/tăng? Bản ghi nào chuyển trạng thái? |
| `duplicateCount` | Cách xác định trùng có thay đổi không? |
| `sumByGroup` | Nhóm ngày/khách hàng nào thay đổi tổng và thay đổi bao nhiêu? |
| `lineageCompleteness` | Các kết quả mới có nguồn tham chiếu truy ngược đầy đủ không? |
| `referenceVersion` | Có dùng đúng cùng bảng tham chiếu khi so sánh không? |
| `outputVersion` | Người dùng dashboard đang xem bộ kết quả nào? |

Thay đổi quy tắc không phải lúc nào cũng cần sửa số liệu đã công bố. Quyết định **tái tính lịch sử hay chỉ áp dụng cho dữ liệu mới** là một phần của hợp đồng nghiệp vụ, cần ghi rõ để người đọc báo cáo hiểu ý nghĩa các thời kỳ.

## 8. Batch, streaming và phân tán cần dấu vết khác nhau ở đâu?

| Mô hình | Phạm vi đối soát chính | Dấu vết đặc biệt cần có |
| --- | --- | --- |
| **Batch hữu hạn** | Một file/snapshot hoặc tập offset có đầu-cuối | `runId`, input snapshot, checksum, số nhận–hợp lệ–lỗi, output version |
| **Streaming liên tục** | Từng checkpoint, partition/offset, window hoặc chu kỳ công bố | event ID, checkpoint/state version, watermark, allowed lateness, cập nhật output |
| **Xử lý phân tán** | Nhiều partition/worker và bước shuffle/join | khóa partition, task attempt, trạng thái commit, phiên bản dữ liệu chung |

### 8.1. Streaming: cùng sự kiện có thể được xử lý nhiều lần

Một consumer ghi kết quả rồi crash trước khi commit offset có thể nhận lại cùng sự kiện lúc khởi động. Nếu audit ghi thêm một dòng `RECEIVED` cho lần thứ hai, đó có thể là **hai lần nhận** nhưng chỉ **một logical event**. Hãy phân biệt:

- **Delivery/processing attempt:** mỗi lần nhận hay xử lý, phục vụ đo retry và truy vết lỗi vận hành.
- **Logical event identity:** khóa dùng để xác định hiệu ứng nghiệp vụ đã được áp dụng chưa.
- **State/checkpoint/output commit:** tiến độ và hiệu ứng cuối cùng được bảo toàn thế nào khi crash.

Hệ thống cần idempotency, transaction hoặc giao thức ghi/commit phù hợp để ngăn việc một sự kiện được cộng hai lần. Một audit log đầy đủ **không tự bảo đảm** rằng tổng doanh thu là chính xác; nó chỉ tạo bằng chứng để kiểm tra. Tương tự, một `HashSet` trong RAM không bảo đảm chống trùng sau khi worker restart.

### 8.2. Window và sự kiện đến muộn

Giả sử sự kiện xảy ra lúc 10:03, đến lúc 10:12 và thuộc cửa sổ event-time `[10:00, 10:05)`. Nếu kết quả cửa sổ đã công bố lúc 10:08, phải có chính sách rõ ràng: giữ state để cập nhật muộn, phát một **bản sửa theo khóa window**, cách ly nếu quá thời hạn hoặc tính bù từ raw bằng batch.

Watermark cho biết tiến độ thời gian sự kiện theo giả định của engine, **không chứng minh tuyệt đối nguồn không còn sự kiện cũ**. Dấu vết của bản cập nhật nên chỉ ra `windowKey`, `previousResultVersion`, `newResultVersion`, thời điểm cập nhật và lý do `LATE_EVENT`. Nếu lưu theo `upsert`, tránh coi mọi phiên bản kết quả như các hàng doanh thu độc lập rồi cộng cả hai.

Với **cửa sổ trượt chồng nhau**, một sự kiện có thể góp vào nhiều window theo hợp đồng. Dấu vết phải phản ánh số lượng đóng góp được phép thay vì áp dụng cứng công thức một sự kiện tương ứng một nhóm.

### 8.3. Trạng thái, TTL và điều tiết tải

Các bảng `seenEventIds`, tổng theo window, bộ đệm join và checkpoint cũng cần vòng đời. Giữ tất cả `eventId` mãi mãi làm state tăng không giới hạn; xóa quá sớm có thể khiến sự kiện phát lại sau thời hạn TTL bị tính lại. Quy tắc TTL phải phù hợp thời hạn phát lại, allowed lateness và yêu cầu tái tính.

Khi đầu vào nhanh hơn năng lực xử lý, **backpressure** và hàng đợi có giới hạn giúp tránh hết bộ nhớ. Dấu vết cần ghi được lúc nhận, lúc xử lý, độ trễ, backlog, lần thử lại và quyết định cách ly để phân biệt “nguồn chưa gửi” với “đã nhận nhưng đang chờ”. Không được thay `eventTime` bằng `processingTime` để che đi độ trễ thực tế.

### 8.4. Phân tán: kiểm soát phiên bản và lần thử lại của worker

Ở hệ nhiều worker, các phân vùng có thể hoàn tất ở các thời điểm khác nhau hoặc một task được chạy lại. Cần đủ metadata để phân biệt **kết quả chính thức đã commit** với đầu ra tạm của attempt thất bại; nếu cộng cả hai, kết quả có thể bị nhân đôi. Đồng thời, các worker phải dùng cùng quy tắc chuẩn hóa, schema, timezone và phiên bản dữ liệu join khi tính một kết quả thống nhất.

Đối soát phân tán thường gồm **số lượng theo partition**, **tổng cục bộ**, **tổng sau shuffle**, **số bản ghi bị loại khi join** và **tập output đã commit**. Có thể cộng các tổng cục bộ khi các tập đóng góp không chồng nhau và phép tổng được định nghĩa rõ; với số tiền, `BigDecimal` và chính sách làm tròn nhất quán giúp tránh lệch do thứ tự cộng.

## 9. Giữ dấu vết nhưng vẫn bảo vệ dữ liệu và hiệu năng

Khả năng đối soát có chi phí vận hành. Đừng biến audit thành bản sao không kiểm soát của tất cả thông tin cá nhân và payload:

| Quyết định | Hướng áp dụng |
| --- | --- |
| **Phân quyền** | Giới hạn người/hệ được xem raw; dữ liệu tổng hợp có thể có phạm vi truy cập khác |
| **Mã hóa và quản lý khóa** | Bảo vệ raw, audit và backup khi lưu/truyền; kiểm soát người có quyền giải mã |
| **Giảm dữ liệu trong log** | Ưu tiên `sourceRef`, mã lỗi, phiên bản quy tắc; che trường nhạy cảm khi có thể |
| **Thời hạn lưu** | Gắn retention theo mục đích đối soát và yêu cầu pháp lý; có quy trình xóa phù hợp |
| **Tính toàn vẹn** | Hash/manifest, kiểm soát ghi và lịch sử thay đổi ở nơi lưu; ghi nhận version |
| **Chi phí và truy vấn** | Phân vùng raw/audit theo ngày và nguồn, index định danh truy vết, tránh lưu mọi quan hệ đóng góp nếu có thể tái dựng |
| **Khả năng phát lại** | Lưu nguồn và metadata ở dạng có thể đọc lại đúng version, nêu rõ giới hạn thời gian replay |

**Hash không thay thế ẩn danh hoặc mã hóa**: người biết tập giá trị đầu vào có thể thử băm để suy đoán nội dung, nhất là dữ liệu có không gian giá trị nhỏ. Nếu cần chứng minh tính toàn vẹn chống sửa đổi có chủ ý, phải có **điểm tin cậy** ngoài bản ghi tự khai, chẳng hạn manifest được ký hoặc hệ lưu không cho phép tùy ý sửa lịch sử, theo yêu cầu hệ thống.

## 10. Kiểm thử và đối soát xuyên suốt pipeline

Một bài kiểm thử hữu ích cần **đầu vào gốc**, **kết quả dự kiến**, **quy tắc đã sử dụng** và **bằng chứng vì sao một bản ghi được/không được tính**.

| Tình huống | Điều cần xác minh |
| --- | --- |
| Chuỗi `" paid "` chuẩn hóa thành `PAID` | Raw giữ nguyên; audit có mã quy tắc hoặc dấu vết trường đã đổi |
| Cùng timestamp, offset khác nhau | Parse về cùng `Instant`; vẫn phân biệt sự kiện bằng `eventId` |
| Hai lần gửi cùng event ID và cùng nội dung chuẩn | Chỉ một đóng góp doanh thu; audit lưu một lần nhận trùng |
| Cùng event ID nhưng payload nghiệp vụ khác | Ghi xung đột rõ ràng; không âm thầm ghi đè dữ liệu đã được tính |
| Bản ghi thiếu offset, sai tiền, sai enum | Raw vẫn truy xuất được; audit có reason code, kết quả không bị ô nhiễm |
| `CANCELLED` hợp lệ | Đếm ở `excludedByRule`, không đếm là `rejected` |
| Join dimension có hai hàng trùng khóa | Kiểm tra bội số join và phiên bản nguồn, tránh nhân đôi tổng |
| Re-run cùng snapshot và quy tắc | Cùng kết quả nghiệp vụ, cùng số lỗi; không nhân đôi bảng đầu ra |
| Chạy lại bằng quy tắc mới | So sánh có định danh rõ các bản ghi đổi trạng thái và nhóm đổi tổng |
| Crash giữa ghi sink và commit offset | Sau phát lại, hiệu ứng cuối đúng; audit phân biệt attempt và logical event |
| Cửa sổ có sự kiện đến muộn | Có bản cập nhật hoặc cách ly đúng chính sách, truy được các phiên bản kết quả |

### Công thức kiểm tra cốt lõi

Với một snapshot đầu vào được chốt và các nhánh xử lý **loại trừ nhau**, ta có:

```text
rawReceived = acceptedUnique + duplicateDeliveries + rejected
acceptedUnique = includedByRule + excludedByRule
sum(groupTotals) = sum(amount của các bản ghi duy nhất được tính)
count(auditRows) = rawReceived                # nếu hợp đồng ghi 1 audit mỗi lượt nhận
```

Nếu hệ thống còn bản ghi `PENDING`, hãy đưa chúng vào công thức theo đúng trạng thái hiện tại. Nếu dữ liệu chảy liên tục, so sánh ở **cùng checkpoint/offset và phiên bản kết quả**; không so số đếm đầu vào mới nhất với tổng của một cửa sổ đã chốt từ trước. Nếu tiền dùng `BigDecimal`, so giá trị bằng `compareTo(...) == 0` khi chênh lệch scale không mang ý nghĩa nghiệp vụ.

Đối soát cũng phải kiểm tra **sự đầy đủ của lineage**: một hàng output có liên kết đến rule/version, input snapshot/offset và reference snapshot; một bản ghi rejected có `sourceRef` và reason; một bản cập nhật window có previous/new result version. Các chỉ số vận hành như số lỗi mỗi nguồn, backlog, độ trễ, số lần retry và mức sử dụng state giúp phát hiện sự mất cân đối trước khi dashboard bị sai đáng kể.

## 11. Bài tập vận dụng

**Bài 1 — Truy vết lỗi chuẩn hóa.** Nguồn gửi `E-17, paid ,100000.00,2026-11-28T17:05:00Z`. Quy tắc v1 chỉ cho phép số tiền nguyên không có phần `.00`; v2 chấp nhận `.00` và chuẩn hóa về `BigDecimal` scale 0. Hãy liệt kê những dữ liệu và phiên bản cần giữ để chứng minh v1 đã từ chối, v2 đã nhận và kết quả báo cáo thay đổi thế nào.

**Bài 2 — Cân đối số lượng.** Một lô nhận 1.000 dòng: 900 bản ghi hợp lệ duy nhất, 40 lượt gửi trùng, 35 bản ghi sai schema và 25 bản ghi thiếu dữ liệu tham chiếu. Trong 900 bản ghi hợp lệ duy nhất có 100 bản ghi `CANCELLED`. Hãy lập công thức cân đối và nêu rõ 25 bản ghi thiếu tham chiếu được tính là `REJECTED`, `PENDING` hay nhóm khác theo hợp đồng.

**Bài 3 — Truy ngược tổng doanh thu.** Dashboard hiển thị 500.000 VND cho ngày 29/11 và phân khúc VIP, nhưng bản đối soát từ raw chỉ được 470.000 VND. Hãy nêu thứ tự kiểm tra: khóa chống trùng, điều kiện lọc, `eventTime` và timezone, phiên bản bảng phân khúc, bội số join, kết quả ghi lại và phiên bản chỉ số.

**Bài 4 — Streaming và phát lại.** Worker xử lý `E-20`, cập nhật tổng cửa sổ rồi crash trước khi commit offset. Sau restart, `E-20` được nhận lại. Hãy phân biệt hai lần nhận với một sự kiện logic; thiết kế dấu vết cần những khóa/metadata gì và phải kiểm tra điều gì để tổng cuối không tăng hai lần?

**Gợi ý tự đối chiếu:** Bài 1 cần raw snapshot, sourceRef/hash, schema/rule version, quyết định lỗi và version đầu ra; Bài 2 phải định nghĩa các nhánh loại trừ nhau trước khi cộng số lượng, `CANCELLED` là excluded hợp lệ; Bài 3 đối chiếu theo cùng input và reference version; Bài 4 cần event identity ổn định, checkpoint và cơ chế ghi idempotent hoặc phối hợp giao dịch, vì chỉ có audit log chưa đủ.

### Ghi nhớ

- **Bản gốc** giữ dữ liệu đã nhận để đối chiếu và tái xử lý; **bản chuẩn hóa** phục vụ tính toán; **dấu vết** giải thích sự liên hệ và quyết định giữa hai bên.
- Giữ `sourceRef`, phiên bản raw, định danh nghiệp vụ, `ruleVersion`, `referenceSnapshot`, reason code và khóa/phiên bản kết quả theo mức truy vết cần thiết.
- Phân biệt **bản ghi lỗi**, **bản ghi hợp lệ bị loại theo nghiệp vụ** và **lượt nhận trùng** khi đối soát; mọi phép lọc, join, group và aggregate đều phải có bất biến phù hợp.
- Với batch, streaming và phân tán, phải xét **retry, checkpoint, trạng thái, cửa sổ, watermark, dữ liệu đến muộn, backpressure và phiên bản kết quả**; dấu vết giúp tìm sai lệch nhưng phải đi cùng thiết kế ghi đúng.
- Khả năng kiểm toán cần đi cùng **quyền truy cập, mã hóa, retention và hạn chế dữ liệu nhạy cảm**. Giữ được bằng chứng chỉ có giá trị khi bằng chứng còn toàn vẹn, truy cập được theo quyền và gắn với đúng quy tắc xử lý.
