# Định nghĩa đầu vào, đầu ra và các điều kiện phải bảo toàn

Trong một pipeline dữ liệu, việc viết được `filter`, `map`, `groupBy` hay `join` mới giải quyết **cách tính**. Muốn kết quả đáng tin, cần trả lời thêm: **dữ liệu nào được phép đi vào, kết quả phải có hình dạng và ý nghĩa gì, những điều kiện nào tuyệt đối không được vi phạm sau mỗi bước?** Tập quy tắc này tạo thành **hợp đồng xử lý dữ liệu** (*data processing contract*).

Bài thuộc chương **Hợp đồng xử lý** của module **DATA_PROCESSING**. Các ví dụ dùng Java Collections và Stream API để minh họa chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp. Sau khi nắm các hợp đồng cơ bản, ta mở rộng chúng sang batch, dữ liệu đến liên tục và xử lý phân tán, nơi trạng thái, cửa sổ thời gian, điều tiết tải, phát lại và kiểm chứng kết quả trở nên đặc biệt quan trọng.

## 1. Hợp đồng xử lý là gì?

Hợp đồng xử lý mô tả những gì **bên cung cấp dữ liệu**, **bước xử lý** và **bên nhận kết quả** cùng cam kết. Một hợp đồng đủ rõ để người khác viết kiểm thử, quan sát hệ thống khi chạy và phân biệt lỗi của nguồn, lỗi của phép biến đổi với lỗi ghi kết quả.

Có thể hình dung một bước xử lý như hàm:

```text
process: (Input, Configuration, ReferenceData) -> (AcceptedOutput, RejectedOutput, Metrics)
```

Trong đó:

- **Tiền điều kiện (preconditions):** điều phải đúng ở đầu vào hoặc cấu hình trước khi bước xử lý có thể làm việc theo cách đã công bố.
- **Hậu điều kiện (postconditions):** điều phải đúng ở kết quả nếu bước xử lý hoàn tất thành công.
- **Bất biến (invariants):** các thuộc tính phải được giữ nguyên hoặc tuân thủ xuyên suốt các phép biến đổi; có thể là tính duy nhất, cân đối số lượng, đơn vị tiền, khóa nhóm hoặc giới hạn tài nguyên.
- **Chính sách ngoại lệ:** cách xử lý khi vi phạm hợp đồng: từ chối cả lô, cách ly một bản ghi, thử lại, chờ dữ liệu tham chiếu hoặc dừng pipeline.

Ví dụ: “`amountVnd` là số tiền VND nguyên không âm” là ràng buộc đầu vào; “mỗi `(ngày, phân_khúc)` có đúng một tổng doanh thu” là hậu điều kiện; “không một `eventId` nào được cộng doanh thu hai lần” là bất biến nghiệp vụ. Các điều kiện có thể kiểm tra được bằng code, bộ dữ liệu mẫu và số liệu vận hành.

```mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["Kiểm tra hợp đồng đầu vào"]
    B -->|"Hợp lệ"| C["Chuẩn hóa, lọc, join, tổng hợp"]
    B -->|"Không hợp lệ"| D["Kết quả cách ly + lý do"]
    C --> E["Kiểm tra bất biến"]
    E -->|"Đạt"| F["Đầu ra đã công bố / ghi lưu"]
    E -->|"Vi phạm"| G["Dừng, cảnh báo hoặc bù trừ"]
```

Sơ đồ là cách chia trách nhiệm. Trong hệ thực tế, một số điều kiện được kiểm tra trước khi đọc, một số kiểm tra từng bản ghi và những điều kiện như tổng doanh thu chỉ xác minh được sau khi đã gom nhóm.

## 2. Định nghĩa hợp đồng đầu vào

Đừng dừng ở câu “đầu vào là JSON” hoặc “đầu vào là danh sách đơn hàng”. Hợp đồng cần nói rõ **schema, ý nghĩa, phạm vi, mức tin cậy và hành vi của nguồn**.

### 2.1. Cấu trúc và ý nghĩa từng trường

Giả sử pipeline tính doanh thu từ các sự kiện đơn hàng đã thanh toán. Một hợp đồng đầu vào minh họa:

| Trường | Kiểu logic | Điều kiện bắt buộc | Ý nghĩa |
| --- | --- | --- | --- |
| `eventId` | Chuỗi định danh | Không rỗng; duy nhất cho một sự kiện nghiệp vụ | Khóa chống nhận trùng/phát lại |
| `orderId` | Chuỗi định danh | Không rỗng | Tham chiếu đơn hàng; một đơn có thể có nhiều sự kiện |
| `customerId` | Chuỗi định danh | Không rỗng; có chính sách khi thiếu tham chiếu | Khóa join với thông tin khách hàng |
| `amountVnd` | Chuỗi số tiền | Không âm; giá trị nguyên tính bằng VND; không chứa dấu phân tách hàng nghìn | Giá trị tiền theo quy tắc nghiệp vụ của sự kiện |
| `status` | Enum chuỗi | Sau chuẩn hóa là `PAID` hoặc `CANCELLED` | Chỉ `PAID` đóng góp vào chỉ số doanh thu ví dụ |
| `eventTime` | ISO-8601 có offset | Parse được; xác định thời điểm nghiệp vụ | Dùng để xác định ngày hoặc cửa sổ tổng hợp |
| `schemaVersion` | Số nguyên/chuỗi phiên bản | Thuộc phiên bản được hỗ trợ | Chọn đúng cách đọc và kiểm tra schema |

Ngoài kiểu dữ liệu, cần chỉ rõ:

1. **Trường bắt buộc, `null`, chuỗi rỗng, mặc định:** ví dụ `amountVnd` thiếu là lỗi; không ngầm thay bằng `0` vì sẽ làm sai doanh thu.
2. **Đơn vị và độ chính xác:** `100000` là 100.000 VND, không phải 100.000 đồng xu hay 100.000 USD; số tiền dùng `BigDecimal`, không mặc định dùng `double`.
3. **Thời gian và múi giờ:** `eventTime` biểu diễn một thời điểm có offset; ngày báo cáo chuyển theo `Asia/Ho_Chi_Minh`. Thời gian nhận (*ingestion time*) là thông tin khác.
4. **Phạm vi của bản ghi:** chỉ có sự kiện đơn mới hay gồm cập nhật, điều chỉnh, hoàn tiền? Nếu có hoàn tiền cần quy tắc riêng, không lấy một `amount` âm bất kỳ rồi âm thầm trừ tổng.
5. **Nguồn gốc và phiên bản:** nguồn nào phát sự kiện, version schema nào, offset/file/partition nào, ngày dữ liệu nào và quyền truy cập ra sao.

`eventId` và `orderId` có ý nghĩa khác nhau. Nếu một đơn có sự kiện `ORDER_CREATED`, `PAID`, `REFUNDED`, dùng `orderId` làm khóa chống trùng cho **mọi loại sự kiện** có thể làm mất bản ghi hợp lệ. Chỉ dùng `orderId` để bảo đảm một lần ghi nhận doanh thu nếu nghiệp vụ thật sự quy định như vậy. Khóa chống trùng phải tương ứng với **đơn vị nghiệp vụ được tính**.

### 2.2. Ranh giới của tập đầu vào

Với **batch**, hợp đồng phải xác định tập dữ liệu được chốt theo gì: tên file và checksum, phiên bản snapshot, khoảng ngày, hoặc đoạn offset `[start, end)`. Cần biết một lần chạy có được đọc lại cùng nguồn và khi nào được coi là đầy đủ.

Với **streaming**, cần bổ sung: khóa định danh, thứ tự trong partition, kiểu sự kiện, khả năng nguồn gửi lại, thời gian giữ sự kiện và chính sách chấp nhận sự kiện đến muộn. “Đã nhận mọi sự kiện tới 10:00” chỉ là lời cam kết có ý nghĩa khi có cách chứng minh tiến độ nguồn, chẳng hạn offset, watermark hoặc điểm chốt do bên phát dữ liệu cung cấp.

### 2.3. Tài liệu tham chiếu dùng để join cũng có hợp đồng

Giả sử bảng `customerId -> segment` được dùng khi tổng hợp doanh thu theo phân khúc. Hợp đồng bảng này cần biết: khóa có duy nhất không, có tồn tại bản ghi cho mọi khách không, phiên bản áp dụng tại thời điểm nào và bản ghi không tìm thấy sẽ được xử lý thế nào.

Nếu bảng tham chiếu có **hai hàng cho cùng một khách**, phép join một–nhiều có thể nhân đôi giao dịch trước khi tổng hợp. Nếu phân khúc thay đổi theo thời gian, join với bảng khách hàng *hiện tại* có thể cho số liệu lịch sử khác so với join theo phiên bản tại `eventTime`. Đây là hai định nghĩa chỉ số khác nhau; phải chọn một và ghi rõ trong hợp đồng.

## 3. Định nghĩa hợp đồng đầu ra

Hợp đồng đầu ra là mô tả mà người tiêu thụ có thể dựa vào để lưu, đọc, vẽ biểu đồ hoặc kiểm chứng. Ngoài cấu trúc, phải có **ngữ nghĩa chỉ số, độ tươi và cách cập nhật**.

Với ví dụ doanh thu, một hàng kết quả có dạng:

| Trường đầu ra | Kiểu | Cam kết |
| --- | --- | --- |
| `businessDay` | `LocalDate` | Ngày theo `Asia/Ho_Chi_Minh` dựa trên `eventTime` |
| `customerSegment` | Chuỗi | Phân khúc từ bảng tham chiếu theo chính sách join đã chọn |
| `paidOrderCount` | Số nguyên không âm | Số sự kiện `PAID` hợp lệ, duy nhất, được tính trong nhóm; tên nên đổi nếu đơn vị đếm không phải đơn |
| `totalAmountVnd` | `BigDecimal` không âm | Tổng số tiền VND từ đúng tập sự kiện đã tính, không làm tròn bằng `double` |
| `metricVersion` | Phiên bản | Phiên bản quy tắc tính để giải thích thay đổi kết quả |
| `updatedAt` | Thời điểm | Thời điểm ghi/cập nhật kết quả, phân biệt với ngày nghiệp vụ |
| `isFinal` hoặc `resultStatus` | Trạng thái | Đánh dấu tạm tính/đã chốt nếu có kết quả streaming đến muộn |

Khóa nghiệp vụ của một hàng tổng hợp có thể là `(businessDay, customerSegment, metricVersion)`. Nếu hợp đồng quy định một hàng trên mỗi khóa, nơi ghi dữ liệu nên có ràng buộc duy nhất và hỗ trợ **upsert** khi tính lại, thay vì chèn thêm một hàng làm dashboard đếm trùng.

Đầu ra cần mô tả ít nhất ba luồng:

- **Kết quả chính (accepted/curated):** những bản ghi hoặc nhóm đạt mọi điều kiện được công bố.
- **Dữ liệu cách ly (rejected/quarantine):** sự kiện bị từ chối, kèm mã lý do (`INVALID_AMOUNT`, `UNKNOWN_CUSTOMER`, `CONFLICTING_EVENT_ID`…), nguồn và thời điểm nhận. Quản lý dữ liệu nhạy cảm theo quyền truy cập và thời hạn lưu.
- **Chỉ số kiểm soát (metrics/audit):** số bản ghi nhận, hợp lệ, trùng, bị loại theo nghiệp vụ, bị cách ly, số nhóm kết quả, thời gian xử lý, phiên bản quy tắc và checkpoint nếu có.

**Bản ghi bị loại theo nghiệp vụ** không nhất thiết là **bản ghi lỗi**. Ví dụ `CANCELLED` có thể hoàn toàn hợp lệ nhưng không đóng góp vào `totalAmountVnd`. Cần tách `excludedByRule` khỏi `rejectedInvalid` để thống kê và đối soát không gây hiểu nhầm.

## 4. Điều kiện phải bảo toàn qua từng phép biến đổi

Một **bất biến** chỉ có nghĩa khi nói rõ phạm vi. Không thể yêu cầu “mọi bước đều giữ nguyên số dòng” vì `filter` cố ý giảm số dòng, `join` có thể tăng số dòng nếu quan hệ một–nhiều và `groupBy` cố ý gom nhiều dòng thành một. Thay vào đó, xác định một điều kiện phù hợp cho **từng phép biến đổi**.

| Phép xử lý | Điều kiện cần bảo toàn/kiểm chứng | Lỗi thường gặp |
| --- | --- | --- |
| **Chuẩn hóa** | Cùng một giá trị nghiệp vụ phải ra cùng giá trị chuẩn; giữ được `eventId` và nguồn gốc | Đổi múi giờ nhưng làm thay đổi thời điểm thật; làm tròn số tiền |
| **Kiểm tra hợp lệ** | Mỗi đầu vào được chấp nhận hoặc bị cách ly có lý do, không biến mất âm thầm | `catch` rồi bỏ bản ghi mà không ghi metric |
| **Lọc** | Những bản ghi còn lại thỏa predicate; số bị loại theo quy tắc được đếm riêng | Nhầm bản ghi hủy hợp lệ thành dữ liệu lỗi |
| **Biến đổi (`map`)** | Giữ khóa truy vết; biểu diễn mới không làm mất ý nghĩa nghiệp vụ | Dùng `double` cho tiền, ép `null` thành `0` |
| **Join** | Khóa, phiên bản dữ liệu và bội số ghép đúng hợp đồng | Tham chiếu trùng khóa làm nhân đôi doanh thu |
| **Gom nhóm** | Mỗi bản ghi đủ điều kiện thuộc đúng nhóm theo định nghĩa | Ngày tính theo múi giờ khác; khóa nhóm chưa chuẩn hóa |
| **Tổng hợp** | Tổng/số lượng của các nhóm khớp tập đầu vào đủ điều kiện | Đếm trùng sự kiện khi retry; làm tròn sai |
| **Ghi đầu ra** | Khóa duy nhất, schema hợp lệ, lần ghi lại cho kết quả như cam kết | Chạy lại tạo thêm hàng, ghi thiếu nửa lô |

### 4.1. Bảo toàn số lượng theo quy tắc phân luồng

Giả sử mỗi bản ghi nhận được phải đi vào đúng một trong ba nhóm: bản ghi hợp lệ duy nhất, lần nhận trùng đã biết hoặc bản ghi bị cách ly. Khi đó:

```text
receivedCount = acceptedUniqueCount + duplicateDeliveryCount + rejectedCount
acceptedUniqueCount = includedByBusinessRuleCount + excludedByBusinessRuleCount
```

Đẳng thức đầu **không đúng một cách tự nhiên ở mọi thiết kế**. Nó chỉ đúng nếu đã định nghĩa rõ các nhóm loại trừ nhau, quy tắc xử lý bản ghi trùng và thời điểm thống kê. Nếu hệ thống cũng có luồng “chờ bổ sung dữ liệu tham chiếu”, cần cộng thêm `pendingCount` hoặc quyết định nhóm nào đang sở hữu bản ghi đó. Với streaming, chỉ đối soát các số đếm trong **cùng một khoảng offset/checkpoint**; không so tổng tích lũy ở các mốc khác nhau.

### 4.2. Bảo toàn giá trị khi tổng hợp

Cho tập `P` gồm các sự kiện `PAID` hợp lệ và duy nhất, số tiền `amountVnd(e)`, và hàm `group(e)` xác định đúng một nhóm. Khi không có điều chỉnh nghiệp vụ khác:

```text
sum(totalAmountVnd của tất cả nhóm) = sum(amountVnd(e) với e thuộc P)
sum(paidOrderCount của tất cả nhóm) = số phần tử của P
```

Nếu một sự kiện được phép góp vào **nhiều nhóm** (ví dụ cửa sổ trượt chồng nhau), phải điều chỉnh bất biến theo quy tắc đó. Nếu có phép quy đổi tiền tệ, phí, thuế hoặc hoàn tiền, cần nêu chính xác phép toán và điểm làm tròn; không thể mặc định tổng tiền đầu vào bằng tổng tiền sau mọi phép biến đổi.

### 4.3. Bảo toàn tính duy nhất và tính lặp lại

- **Uniqueness:** mỗi `eventId` chỉ được tính một lần trong phạm vi đã định; một khóa đầu ra có một hàng hiện hành.
- **Idempotency:** chạy lại cùng một phép ghi với cùng dữ liệu, khóa và phiên bản quy tắc không làm thay đổi hiệu ứng cuối. Ví dụ dùng `upsert` theo khóa tổng hợp thay cho chèn thêm vô điều kiện.
- **Determinism trong phạm vi đầu vào:** cùng dữ liệu, cấu hình, phiên bản code và snapshot tham chiếu cho cùng kết quả nghiệp vụ. Với phép tổng trên `double`, thứ tự cộng khác nhau có thể gây sai khác do độ chính xác; `BigDecimal` và chính sách scale/làm tròn rõ ràng giúp kiểm soát.
- **Traceability:** từ hàng kết quả có thể truy ra nguồn, thời gian xử lý, phiên bản metric và tập dữ liệu/offset đã dùng, ở mức phù hợp với yêu cầu hệ thống.

Idempotency của từng thao tác chưa đủ để bảo đảm **exactly-once effects** cho toàn pipeline: còn phải phối hợp nguồn, checkpoint/state, nơi ghi và tình huống tiến trình lỗi giữa ghi kết quả và xác nhận tiến độ.

## 5. Viết một bản hợp đồng cụ thể trước khi code

Một đặc tả gọn cho ví dụ doanh thu có thể viết như sau. Đây là hợp đồng **minh họa cho bài học**, không phải schema mặc định của mọi hệ thống:

```yaml
contract: daily_paid_revenue_by_segment
version: 1
input:
  identity: eventId
  required: [eventId, orderId, customerId, amountVnd, status, eventTime]
  amount: VND, integer, non-negative
  acceptedStatus: [PAID, CANCELLED]
  eventTime: ISO-8601 with UTC offset
  duplicatePolicy: same-eventId-same-payload => count-once
  conflictingIdPolicy: quarantine
reference:
  dataset: customerSegmentSnapshot
  customerId: unique
  missingCustomerPolicy: quarantine
processing:
  includeStatus: PAID
  businessTimezone: Asia/Ho_Chi_Minh
  groupKey: [businessDay, customerSegment]
  aggregation: [sum(amountVnd), count(events)]
output:
  uniqueKey: [businessDay, customerSegment, metricVersion]
  writeMode: upsert
  rejectedEvents: retained-with-reason
checks:
  - received = acceptedUnique + duplicateDelivery + rejected
  - acceptedUnique = included + excluded
  - sum(groupTotals) = sum(includedAmounts)
```

Với hệ thật, cần bổ sung nguồn/sink, đường dẫn schema, retention, SLA, owner, chính sách phiên bản, xử lý dữ liệu đến muộn và cách đánh dấu kết quả cuối. Hợp đồng có thể nằm trong tài liệu, schema registry, mã cấu hình hoặc kết hợp; điều quan trọng là **các bên cùng sử dụng một định nghĩa** và có cách kiểm tra tự động.

## 6. Java 17: thực thi và đối soát hợp đồng

Ví dụ dưới đây là một chương trình Java 17 độc lập. Nó nhận một **batch hữu hạn** các sự kiện, chuẩn hóa đầu vào, kiểm tra tham chiếu khách hàng, phát hiện trùng và xung đột `eventId`, cách ly bản ghi lỗi, rồi dùng **Stream API** để lọc, gom nhóm và tổng hợp. Mỗi quyết định được thể hiện bằng biến hoặc điều kiện rõ ràng, giúp kiểm tra các bất biến cuối chương trình.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class ProcessingContractDemo {
    record RawOrder(String eventId, String orderId, String customerId,
                    String amountVnd, String status, String eventTime) {}

    record Order(String eventId, String orderId, String customerId,
                 BigDecimal amountVnd, String status, Instant eventTime,
                 LocalDate businessDay) {}

    record Key(LocalDate businessDay, String segment)
            implements Comparable<Key> {
        @Override
        public int compareTo(Key other) {
            int byDay = businessDay.compareTo(other.businessDay);
            return byDay != 0 ? byDay : segment.compareTo(other.segment);
        }
    }

    record Aggregate(BigDecimal totalAmountVnd, long paidEventCount) {
        static Aggregate combine(Aggregate left, Aggregate right) {
            return new Aggregate(left.totalAmountVnd.add(right.totalAmountVnd),
                                 left.paidEventCount + right.paidEventCount);
        }
    }

    record Rejected(String eventId, String reason) {}

    record Result(Map<Key, Aggregate> totals, List<Rejected> rejected,
                  int acceptedUnique, int duplicateDelivery,
                  long excludedByRule) {}

    private static final ZoneId REPORT_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static String required(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_" + field);
        }
        return value.trim();
    }

    static Order normalize(RawOrder raw) {
        String id = required(raw.eventId(), "eventId");
        String orderId = required(raw.orderId(), "orderId");
        String customerId = required(raw.customerId(), "customerId");
        String moneyText = required(raw.amountVnd(), "amountVnd");

        // Ví dụ nhận số VND nguyên: 100000 hoặc 100000.00.
        // Không chấp nhận dấu hàng nghìn, số âm hoặc phần thập phân khác 0.
        if (!moneyText.matches("[0-9]+(?:\\.0+)?")) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }
        BigDecimal amount = new BigDecimal(moneyText).setScale(0);

        String status = required(raw.status(), "status")
            .toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("INVALID_STATUS");
        }

        // Bắt buộc có offset để xác định đúng thời điểm nghiệp vụ.
        Instant occurredAt = OffsetDateTime.parse(
            required(raw.eventTime(), "eventTime")).toInstant();
        LocalDate day = occurredAt.atZone(REPORT_ZONE).toLocalDate();
        return new Order(id, orderId, customerId, amount, status,
                         occurredAt, day);
    }

    static Result process(List<RawOrder> received,
                          Map<String, String> customerSegments) {
        Map<String, Order> acceptedById = new HashMap<>();
        List<Rejected> rejected = new ArrayList<>();
        int duplicateDelivery = 0;

        for (RawOrder raw : received) {
            Order order;
            try {
                order = normalize(raw);
            } catch (IllegalArgumentException | DateTimeParseException ex) {
                rejected.add(new Rejected(raw.eventId(),
                                          "INVALID_INPUT: " + ex.getMessage()));
                continue;
            }

            if (!customerSegments.containsKey(order.customerId())) {
                rejected.add(new Rejected(order.eventId(), "UNKNOWN_CUSTOMER"));
                continue;
            }

            Order previous = acceptedById.putIfAbsent(order.eventId(), order);
            if (previous != null) {
                if (previous.equals(order)) {
                    duplicateDelivery++;
                } else {
                    rejected.add(new Rejected(order.eventId(),
                                              "CONFLICTING_EVENT_ID"));
                }
            }
        }

        long excludedByRule = acceptedById.values().stream()
            .filter(order -> !order.status().equals("PAID"))
            .count();

        // Mỗi sự kiện hợp lệ, duy nhất, PAID góp vào đúng một nhóm.
        Map<Key, Aggregate> totals = acceptedById.values().stream()
            .filter(order -> order.status().equals("PAID"))
            .collect(Collectors.groupingBy(
                order -> new Key(order.businessDay(),
                    customerSegments.get(order.customerId())),
                TreeMap::new,
                Collectors.reducing(
                    new Aggregate(BigDecimal.ZERO, 0),
                    order -> new Aggregate(order.amountVnd(), 1),
                    Aggregate::combine
                )
            ));

        return new Result(totals, List.copyOf(rejected),
            acceptedById.size(), duplicateDelivery, excludedByRule);
    }

    public static void main(String[] args) {
        Map<String, String> segments = Map.of(
            "C-1", "Thân thiết", "C-2", "Mới"
        ); // Snapshot tham chiếu, mỗi customerId có đúng một segment.

        List<RawOrder> received = List.of(
            new RawOrder("E-101", "O-101", "C-1", "100000", "paid",
                         "2026-11-28T09:01:00+07:00"),
            new RawOrder("E-102", "O-102", "C-2", "50000", "PAID",
                         "2026-11-28T10:00:00+07:00"),
            new RawOrder("E-103", "O-103", "C-1", "30000", "CANCELLED",
                         "2026-11-28T10:30:00+07:00"),
            new RawOrder("E-104", "O-104", "C-1", "20000", "PAID",
                         "2026-11-29T09:00:00+07:00"),
            new RawOrder("E-102", "O-102", "C-2", "50000", "PAID",
                         "2026-11-28T10:00:00+07:00"), // nhận trùng
            new RawOrder("E-105", "O-105", "C-9", "25000", "PAID",
                         "2026-11-29T10:00:00+07:00"), // khách chưa rõ
            new RawOrder("E-106", "O-106", "C-2", "-1000", "PAID",
                         "2026-11-29T11:00:00+07:00"), // tiền không hợp lệ
            new RawOrder("E-104", "O-104", "C-1", "22000", "PAID",
                         "2026-11-29T09:00:00+07:00")  // cùng ID, khác tiền
        );

        Result result = process(received, segments);
        result.totals().forEach((key, aggregate) ->
            System.out.printf("%s | %s | %s VND | %d event%n",
                key.businessDay(), key.segment(),
                aggregate.totalAmountVnd().toPlainString(),
                aggregate.paidEventCount()));

        long included = result.totals().values().stream()
            .mapToLong(Aggregate::paidEventCount).sum();
        BigDecimal revenue = result.totals().values().stream()
            .map(Aggregate::totalAmountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Kiểm chứng hai bất biến số lượng theo cách phân luồng đã định nghĩa.
        if (received.size() != result.acceptedUnique()
                + result.duplicateDelivery() + result.rejected().size()) {
            throw new IllegalStateException("Vi phạm cân đối đầu vào");
        }
        if (result.acceptedUnique() != included + result.excludedByRule()) {
            throw new IllegalStateException("Vi phạm cân đối lọc nghiệp vụ");
        }

        System.out.printf("received=%d accepted=%d duplicate=%d rejected=%d "
                + "excluded=%d included=%d totalVnd=%s%n",
            received.size(), result.acceptedUnique(),
            result.duplicateDelivery(), result.rejected().size(),
            result.excludedByRule(), included, revenue.toPlainString());
    }
}
```

Kết quả dự kiến:

```text
2026-11-28 | Mới | 50000 VND | 1 event
2026-11-28 | Thân thiết | 100000 VND | 1 event
2026-11-29 | Thân thiết | 20000 VND | 1 event
received=8 accepted=4 duplicate=1 rejected=3 excluded=1 included=3 totalVnd=170000
```

Ý nghĩa các số đếm:

- Có **8 lần nhận** từ nguồn, trong đó **4 sự kiện hợp lệ duy nhất** (`E-101` đến `E-104`).
- Có **1 lần nhận trùng** (`E-102`) và **3 lần bị cách ly**: khách tham chiếu không tồn tại, tiền âm, cùng `eventId` nhưng payload khác.
- Trong 4 sự kiện hợp lệ duy nhất, có **3 `PAID`** được tính và **1 `CANCELLED`** bị loại khỏi chỉ số theo nghiệp vụ.
- Tổng của ba nhóm kết quả là **170.000 VND**. Đây cũng là tổng `100000 + 50000 + 20000` của các sự kiện đủ điều kiện.

Để dễ học, chương trình giữ bản ghi hợp lệ, bản ghi lỗi và bảng tham chiếu trong RAM. Nó giả định snapshot phân khúc nhất quán và sự kiện gốc không thay đổi sau khi đã nhận. Một pipeline sản xuất còn cần schema/version thực tế, logging có cấu trúc, lưu cách ly bền vững, bảo vệ dữ liệu nhạy cảm, transaction, cơ chế retry, quan sát offset và kiểm tra phiên bản đầu ra. Trong ví dụ `paidEventCount` đếm **sự kiện**, không tự khẳng định mỗi đơn chỉ có một sự kiện thanh toán; nếu muốn đếm số **đơn hàng**, hợp đồng phải quy định khóa `orderId` và nghiệp vụ đếm riêng.

## 7. Xử lý batch và streaming thay đổi hợp đồng như thế nào?

Các bất biến nghiệp vụ có thể giữ nguyên trong hai cách xử lý. Tuy nhiên, *thời điểm* được quyền kết luận đúng hay sai khác nhau đáng kể.

| Thành phần hợp đồng | Batch hữu hạn | Streaming liên tục |
| --- | --- | --- |
| Phạm vi kiểm chứng | Snapshot/file/offset có đầu và cuối cụ thể | Một khoảng offset, một checkpoint hoặc một cửa sổ thời gian |
| Tính hoàn chỉnh | Kết thúc khi đã đọc hết tập đầu vào đã chốt | Kết quả thường cập nhật dần; cần chính sách “tạm tính/đã chốt” |
| Chống trùng | Có thể khử trùng trong toàn bộ tập đã nạp | Giữ trạng thái khử trùng đủ lâu để chịu phát lại |
| Join | Snapshot tham chiếu xác định | Phải chọn snapshot, phiên bản lịch sử hoặc temporal join |
| Tổng hợp | Group sau khi đã có tập đầu vào | Giữ tổng theo khóa/window và cập nhật từng sự kiện |
| Khôi phục | Có thể chạy lại cả lô theo snapshot/điểm chốt | Khôi phục state và đọc lại từ checkpoint/offset phù hợp |
| Ghi kết quả | Ghi theo batch/partition, commit nhất quán | Upsert, changelog hoặc bản cập nhật có định danh rõ |

### 7.1. Hợp đồng về thời gian và cửa sổ

Với streaming, hợp đồng phải nói rõ:

1. **Event time:** thời điểm nghiệp vụ được ghi trong sự kiện; khác *ingestion time* (lúc nhận) và *processing time* (lúc xử lý).
2. **Định nghĩa window:** chẳng hạn tumbling 5 phút `[10:00, 10:05)` và `[10:05, 10:10)`; biên cuối không bao gồm để một sự kiện nằm trong đúng một cửa sổ tumbling.
3. **Watermark và độ trễ cho phép:** engine dùng chính sách nào để ước lượng tiến độ của thời gian sự kiện; điều kiện nào cho phép phát kết quả cuối.
4. **Sự kiện đến muộn:** bỏ/cách ly, cập nhật lại cửa sổ hay tính bù ở batch; số liệu đã hiển thị được sửa thế nào.
5. **Vòng đời state:** trạng thái tổng hợp và tập ID đã thấy được giữ trong bao lâu, xóa lúc nào, khôi phục ra sao.

Ví dụ, cửa sổ 10:00–10:05 tính theo `eventTime` có thể đã phát tổng tạm tính lúc 10:06; một sự kiện xảy ra 10:03 nhưng đến 10:08 phải được xử lý theo chính sách đến muộn. Watermark **không bảo đảm tuyệt đối** không còn sự kiện cũ. Nếu thiết kế cho phép cập nhật, kết quả cần khóa ổn định cùng phiên bản và cơ chế ghi thay thế để không nhân đôi số liệu trên dashboard.

### 7.2. Hợp đồng về phát lại và idempotency

Giả sử worker đã ghi kết quả nhưng lỗi trước khi xác nhận offset. Khi khởi động lại, cùng một sự kiện có thể được gửi lần nữa. Hợp đồng phải nói rõ **dấu vết xử lý được lưu ở đâu** và một lần phát lại tác động tới kết quả thế nào.

| Bảo đảm hệ thống | Ý nghĩa thực tế đối với hợp đồng |
| --- | --- |
| **At-most-once** | Theo cơ chế chuyển giao, có thể mất dữ liệu khi lỗi; chỉ dùng khi nghiệp vụ cho phép |
| **At-least-once** | Có thể nhận lại; cần chống trùng ở state hoặc thiết kế ghi idempotent |
| **Exactly-once effects** | Kết quả ghi bên ngoài có hiệu ứng đúng một lần nhờ phối hợp nguồn, state, sink và commit thích hợp |

Không nên suy ra “exactly once” chỉ vì code xử lý một sự kiện một lần ở trạng thái bình thường. Ngoài ra, **không phải mọi phép toán đều giao hoán**: tính tổng các `BigDecimal` là phép cộng có tính chất phù hợp để gom từng phần, còn lấy “bản ghi cuối cùng” cần thứ tự xác định; join theo dữ liệu thay đổi theo thời gian phải quản lý phiên bản.

### 7.3. Hợp đồng về điều tiết tải và trạng thái

Đầu vào liên tục có thể vượt khả năng xử lý. Ngoài hợp đồng schema, cần thêm **hợp đồng vận hành**: tốc độ mục tiêu, độ trễ cho phép, số phần tử tối đa đang chờ, thời hạn giữ dữ liệu, thời gian khôi phục và cách ứng xử khi quá tải.

Ví dụ, nếu sự kiện đến **12.000/giây** nhưng nơi ghi chỉ chịu **8.000/giây** trong thời gian dài, backlog tăng khoảng **4.000/giây** nếu không có cơ chế giảm nguồn, giảm tải hoặc mở rộng. Một hàng đợi không giới hạn trong RAM vi phạm điều kiện về bộ nhớ dù dữ liệu nghiệp vụ vẫn có schema hợp lệ. Backpressure cần truyền tín hiệu giảm tốc, giới hạn đồng thời, dùng buffer có giới hạn và/hoặc mở rộng tài nguyên theo thiết kế. Không được âm thầm bỏ sự kiện tài chính chỉ để đạt mục tiêu throughput.

## 8. Phân tán: hợp đồng phải đúng khi chia dữ liệu ra nhiều nút

Trong xử lý phân tán, nhiều worker có thể xử lý độc lập các partition rồi hợp nhất kết quả. Muốn bất biến toàn cục vẫn đúng, cần xác định:

- **Khóa phân vùng:** những bản ghi cùng khóa nhóm có đi đến cùng nơi không? Nếu không, bước cuối phải kết hợp các tổng cục bộ theo đúng khóa.
- **Bội số join:** join phân tán có làm nhân bản hoặc mất bản ghi do phân vùng không nhất quán không?
- **Tính kết hợp và thứ tự:** `sum`/`count` phù hợp cho phép cộng gộp, trong khi `median`, “latest event” hoặc các phép phụ thuộc thứ tự đòi hỏi cấu trúc/trình tự riêng.
- **Ranh giới checkpoint:** state, offset nguồn và kết quả ghi có được chốt nhất quán qua worker khi lỗi hoặc rebalance không?
- **Độ nghiêng khóa (skew):** một khóa quá nóng có thể làm một partition chậm và dẫn đến phát kết quả muộn, dù tổng năng lực cluster còn dư.

Chẳng hạn, với nhóm theo `(businessDay, segment)`, nếu các worker cộng tổng cục bộ bằng `BigDecimal`, ta có thể cộng các tổng cục bộ **khi các tập sự kiện không chồng nhau** và mỗi sự kiện được đưa vào đúng một partition. Nếu cùng sự kiện đi vào hai partition, việc cộng tổng cục bộ vẫn “chạy đúng code” nhưng vi phạm tính duy nhất. Bất biến có thể được kiểm tra bằng số sự kiện hợp lệ duy nhất, danh sách ID mẫu và việc đối soát với tập nguồn đã chốt.

## 9. Kiểm thử hợp đồng bằng ví dụ, thuộc tính và đối soát

Kiểm thử hợp đồng cần nhiều hơn một vài trường hợp đầu vào đẹp. Nên kiểm tra **đường hợp lệ**, **biên**, **dữ liệu lỗi**, **dữ liệu đến lại** và **lỗi hệ thống**.

| Tình huống | Điều mong đợi theo hợp đồng |
| --- | --- |
| `status = " paid "` | Chuẩn hóa thành `PAID` trước khi lọc |
| `amountVnd = "100000.00"` | Chấp nhận, quy về `BigDecimal` ở scale 0 |
| `amountVnd = "100000.50"` hoặc `"-1000"` | Cách ly `INVALID_AMOUNT`; không âm thầm làm tròn |
| `eventTime` không có offset hoặc sai định dạng | Cách ly vì không xác định được thời điểm chuẩn |
| `customerId` không có trong bảng tra cứu | Cách ly `UNKNOWN_CUSTOMER` theo hợp đồng minh họa |
| Cùng `eventId`, cùng nội dung, nhận hai lần | Chỉ tính một lần và tăng metric nhận trùng |
| Cùng `eventId`, nội dung khác | Cách ly `CONFLICTING_EVENT_ID` và điều tra nguồn |
| `CANCELLED` hợp lệ | Vẫn được nhận vào tập hợp lệ, nhưng không cộng doanh thu |
| Một sự kiện ở đúng 10:05 | Với window `[10:00,10:05)` và `[10:05,10:10)`, thuộc window thứ hai |
| Sự kiện đến muộn sau khi phát kết quả | Tuân chính sách late event và phát bản cập nhật nếu được phép |
| Chạy lại cùng snapshot hoặc phát lại offset | Kết quả cuối không nhân đôi; các phép đếm đối soát có phạm vi rõ |
| Worker lỗi sau khi ghi sink nhưng trước commit nguồn | Khôi phục và phát lại không làm sai tổng cuối |

### 9.1. Những tính chất có thể kiểm chứng tự động

Với một tập dữ liệu đã chốt và cùng phiên bản quy tắc, có thể đưa các mệnh đề sau vào bài kiểm thử:

```text
received = acceptedUnique + duplicateDelivery + rejected
acceptedUnique = includedByRule + excludedByRule
sum(group.paidEventCount) = includedByRule
sum(group.totalAmountVnd) = sum(amountVnd của các event được tính)
all(group.totalAmountVnd >= 0)  # trong mô hình tiền không âm của ví dụ
all(group keys are unique)
reprocess(same input, same reference snapshot) => same business output
```

Cần tránh nhầm **kiểm thử một lô** với **kiểm thử trạng thái đang chuyển động**. Với streaming, hãy ghi mốc offset và watermark, rồi kiểm tra trạng thái và output tại mốc đó. Nếu có kết quả tạm tính, kiểm tra cả các bản cập nhật và kết quả sau khi chốt. Khi làm so sánh số tiền bằng `BigDecimal`, dùng `compareTo(...) == 0` để so **giá trị số** nếu scale khác nhau có thể được biểu diễn hợp lệ; `equals()` của `BigDecimal` còn xét cả scale.

### 9.2. Kiểm tra chất lượng như một phần của vận hành

Theo dõi liên tục số nhận, số lỗi schema, số không tìm được dữ liệu tham chiếu, số trùng và xung đột ID, độ trễ sự kiện, thời điểm checkpoint, dung lượng state, backlog và độ tươi kết quả. Đặt cảnh báo khi tỷ lệ cách ly tăng bất thường, tổng đầu vào/đầu ra lệch ngoài quy tắc hoặc kết quả cập nhật quá chậm. Log nên có định danh truy vết nhưng tránh ghi thông tin nhạy cảm không cần thiết.

Nếu hợp đồng thay đổi, ví dụ cho phép thêm `REFUNDED` hoặc đổi cách tính ngày, hãy tăng `metricVersion`/schema version, lập kế hoạch tương thích cho consumer và xác định có cần tính lại dữ liệu lịch sử không. Đừng để việc thêm một trường hoặc sửa một enum âm thầm thay đổi ý nghĩa biểu đồ hiện có.

## 10. Những lỗi thiết kế hợp đồng thường gặp

| Cách làm dễ gây lỗi | Hậu quả | Điều nên định nghĩa lại |
| --- | --- | --- |
| “Bất kỳ JSON nào cũng được” | Schema thay đổi làm code lỗi hoặc đọc sai | Trường, kiểu, version và chính sách tương thích |
| `null` tiền được thay bằng `0` | Báo cáo doanh thu có thể bị thiếu mà không phát hiện | Cách ly hoặc bổ sung hợp lệ theo quy tắc rõ |
| Đếm bản ghi sau join nhiều–nhiều | Đếm trùng doanh thu | Khóa duy nhất và bội số join dự kiến |
| Lọc tất cả lỗi mà không ghi lại | Không biết dữ liệu mất ở đâu | Rejected output, reason code, audit metrics |
| Dùng ngày máy chủ thay vì `eventTime` | Số liệu theo ngày biến động khi retry hoặc có độ trễ | Múi giờ và loại thời gian cho chỉ số |
| Luôn `INSERT` tổng hợp khi retry | Tạo nhiều bản ghi của cùng khóa báo cáo | Upsert/idempotency và phiên bản kết quả |
| Giữ toàn bộ khóa/window trong RAM vĩnh viễn | Hết bộ nhớ ở pipeline dài hạn | TTL, watermark, state backend và checkpoint |
| Chỉ kiểm tra code chạy thành công | Vẫn có thể tổng sai hoặc mất bản ghi | Bất biến và đối soát dữ liệu nguồn–đích |

## 11. Bài tập ứng dụng

**Bối cảnh:** một hệ thống nhận sự kiện thanh toán qua message broker, khách hàng có thể ở nhiều múi giờ, bảng phân khúc khách cập nhật mỗi ngày. Dashboard cần doanh thu theo **ngày Việt Nam × phân khúc** trong vòng khoảng một phút sau khi giao dịch xảy ra. Nguồn có thể phát lại sự kiện, có bản ghi đến muộn tối đa theo giả định vận hành và đôi khi dữ liệu tham chiếu thiếu.

Hãy tự viết một hợp đồng gồm: (1) schema và khóa định danh đầu vào, (2) tiêu chí tính doanh thu, (3) phiên bản bảng phân khúc được join, (4) schema/khóa đầu ra và cách ghi lại, (5) ít nhất bốn bất biến có thể đối soát, (6) chính sách cho sự kiện trùng, sai, đến muộn và quá tải.

**Gợi ý tự đối chiếu:** bắt đầu bằng `eventId`, `orderId`, `amountVnd`, `status`, `eventTime`; chọn `eventTime` và `Asia/Ho_Chi_Minh` để chia ngày; nói rõ join phân khúc theo snapshot hiện tại hay theo phiên bản lịch sử; dùng khóa kết quả ổn định để upsert; tách metric `rejected`, `duplicateDelivery` và `excludedByRule`; lưu offset/checkpoint và chống trùng khi replay; quyết định thời hạn cập nhật kết quả trễ; giới hạn backlog và quan sát độ trễ. Phần “đến muộn tối đa” phải được kiểm chứng từ thực tế nguồn, không tự suy ra từ tốc độ xử lý trung bình.

### Ghi nhớ

**Đầu vào** cần schema, ý nghĩa trường, khóa, đơn vị, thời gian, nguồn và chính sách khi vi phạm. **Đầu ra** cần schema, ý nghĩa chỉ số, khóa duy nhất, phiên bản, độ tươi và cách cập nhật. **Điều kiện phải bảo toàn** phải được phát biểu theo từng phép chuẩn hóa, lọc, join, gom nhóm, tổng hợp và ghi dữ liệu, kèm công thức hoặc phép kiểm tra quan sát được.

Hợp đồng xử lý không dừng ở kết quả của một hàm Java: khi đi từ Collections và Stream API sang batch, streaming hoặc phân tán, vẫn phải xác định phạm vi đầu vào, tính duy nhất, thời gian/cửa sổ, trạng thái, checkpoint, điều tiết tải và cách đối soát sau lỗi. Một pipeline có thể chạy nhanh và không ném exception nhưng vẫn sai; **hợp đồng giúp nói chính xác thế nào là đúng và chứng minh kết quả đáp ứng điều đó**.
