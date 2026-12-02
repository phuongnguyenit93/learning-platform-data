# Đối chiếu số lượng đầu vào, thành công, bị loại và thất bại

> **Chương:** Xử lý theo lô  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán, đồng thời xử lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

Một batch đọc 11 giao dịch và ghi được 3 giao dịch hợp lệ ra báo cáo. Vậy 8 giao dịch còn lại đã đi đâu? Hai giao dịch có thể bị loại vì chưa thanh toán, một giao dịch là bản phát lại, năm giao dịch có thể chứa dữ liệu sai hoặc xung đột. Nếu job chỉ in `processed = 11` và `written = 3`, người vận hành không thể biết số bản ghi chênh lệch là **hành vi đúng theo quy tắc lọc** hay **thất thoát ngoài ý muốn**.

**Đối chiếu số lượng** (*record-count reconciliation*) là việc xác định một ranh giới xử lý, định nghĩa các trạng thái kết quả **không chồng lấp**, rồi kiểm chứng mọi bản ghi đi vào đã được xử lý hoặc có lý do rõ ràng vì sao chưa xử lý. Đây là một hợp đồng chất lượng dữ liệu, không chỉ là vài bộ đếm phục vụ dashboard.

Trong bài này, với một batch hoàn thành và **mỗi bản ghi đầu vào nhận đúng một quyết định cuối**, ta sử dụng bất biến:

\[
N_{\text{input}} = N_{\text{success}} + N_{\text{rejected}} + N_{\text{failed}}.
\]

Công thức đúng khi các đại lượng cùng đo **số lượt bản ghi tại cùng ranh giới**, và ba nhóm kết quả loại trừ nhau, bao phủ toàn bộ đầu vào. Khi job dừng nửa chừng, còn record chưa xử lý, hoặc join/`flatMap` làm thay đổi số dòng, **không được áp dụng máy móc** công thức trên mà phải bổ sung số chưa xử lý hay đối chiếu riêng cho từng stage.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Định nghĩa chính xác các bộ đếm `input`, `success`, `rejected` và `failed` theo một hợp đồng batch cụ thể.
2. Phân biệt **bị loại đúng chính sách** với **thất bại vì dữ liệu sai**, **lỗi kỹ thuật** và **job bị dừng khi chưa xử lý hết**.
3. Xây một `Decision` cho mỗi bản ghi, lưu reason code và kiểm chứng `input = success + rejected + failed` mà không đếm chồng.
4. Sử dụng Java 17, `record`, `Map`, `List`, `Stream API`, `Collectors.groupingBy` và `BigDecimal` để tổng hợp báo cáo đối soát.
5. Nhận diện các điểm làm đổi số dòng: `filter`, dedup, `flatMap`, join một-nhiều, group/aggregate, window và cập nhật revision.
6. Đối chiếu giữa partition, lần chạy lại, source offset/checkpoint và sink commit mà không đếm một sự kiện nhiều lần.
7. Viết kiểm thử cho trường hợp thành công, dữ liệu lỗi, xung đột, bản lặp, thiếu dữ liệu, abort, retry và các bất biến số tiền.

## 2. Trước khi đếm, phải định nghĩa **đơn vị đếm**

Số lượng có thể là số **thông điệp**, số **dòng CSV**, số **logical record**, số **event ID duy nhất**, số **giao dịch hiện hành** hoặc số **dòng kết quả join**. Những đại lượng ấy không thể cộng/trừ với nhau nếu chưa chuyển về cùng đơn vị.

| Tên số đếm | Đơn vị phải nêu rõ | Ví dụ |
| --- | --- | --- |
| `source_messages` | Số thông điệp đọc từ queue/topic | Một event phát lại hai lần tạo hai messages |
| `input_records` | Số logical record đã được nhận vào batch | Một record CSV có trường xuống dòng vẫn là **một** record |
| `unique_event_ids` | Số ID sự kiện duy nhất sau phân giải khóa | Hai messages cùng ID có thể chỉ còn một event nghiệp vụ |
| `accepted_records` | Số bản ghi được chấp nhận theo hợp đồng stage | Có thể khác số ghi thành công vào sink |
| `joined_rows` | Số dòng phát ra sau join | Join một-nhiều có thể nhân dòng |
| `aggregate_groups` | Số nhóm sau `groupingBy` | Một triệu giao dịch có thể chỉ tạo 20 vùng |
| `sink_committed_rows` | Số dòng được lưu bền và nhìn thấy sau commit | Retry có thể ghi đè cùng khóa hoặc tạo bản mới |
| `processing_attempts` | Số lượt thử xử lý, kể cả retry | Không đồng nghĩa số sự kiện duy nhất |

Ví dụ một file chứa 1.000 logical record, trong đó 40 bản là phát lại của những bản còn lại. Có thể có `input_records = 1000` nhưng `unique_event_ids = 960`. Hai số đều đúng nếu được gắn nhãn rõ. Không nên lấy `1000 - 960 = 40` rồi tự gọi tất cả là “lỗi”: theo chính sách, 40 bản ấy có thể thuộc nhóm **REJECTED_DUPLICATE**, còn bản có cùng ID nhưng payload trái nhau cần được xét là **CONFLICT**.

### Ranh giới cụ thể của bài

Trong ví dụ chính:

- **Một dòng input** được xem là **một logical record**, theo định dạng đơn giản `eventId|status|region|amount`.
- `inputCount` là số dòng được giao cho hàm xử lý; với file thật, parser phải quyết định thế nào là một record và đếm tại điểm nhận.
- Mỗi dòng nhận **một và chỉ một** quyết định: `SUCCESS`, `REJECTED` hoặc `FAILED`.
- `SUCCESS` nghĩa là bản ghi hợp lệ, được chấp nhận để đưa vào **báo cáo trong bộ nhớ** của ví dụ; chưa có sink ngoài hay transaction.
- `REJECTED` nghĩa là đã hiểu và xử lý bản ghi, nhưng nó **không được đóng góp vào doanh thu** theo chính sách đã công bố.
- `FAILED` nghĩa là không thể chấp nhận bản ghi do parse, validation hoặc xung đột dữ liệu; cần side output/quarantine/đối soát. Đây là **lỗi cấp bản ghi có thể xử lý**, không phải một lỗi khiến toàn job dừng.
- Nếu có lỗi bất ngờ làm batch phải **ABORT**, đó là **trạng thái cấp job**. Không đánh dấu mọi dòng chưa xử lý là `FAILED` chỉ để làm tròn tổng.

## 3. Ba kết quả cuối phải loại trừ nhau

Một mẫu phân loại nhất quán:

| Kết quả | Ý nghĩa | Ví dụ | Có đóng góp doanh thu trong bài? |
| --- | --- | --- | --- |
| **SUCCESS** | Bản ghi hợp lệ, qua mọi quy tắc và đủ thông tin để sử dụng | `PAID`, khóa hợp lệ, amount đã parse, không trùng | Có |
| **REJECTED** | Bản ghi được xét xong nhưng chủ động bỏ theo chính sách | `CANCELLED`, duplicate giống hệt sau chuẩn hóa | Không |
| **FAILED** | Bản ghi lỗi, mâu thuẫn hoặc không thể diễn giải theo hợp đồng | Amount sai, thiếu cột, region không hợp lệ, cùng ID nhưng payload khác | Không |

Các nhóm phải có **reason code** chi tiết, chẳng hạn:

- `SUCCESS/ACCEPTED`.
- `REJECTED/NOT_PAID`, `REJECTED/DUPLICATE`.
- `FAILED/SCHEMA`, `FAILED/BAD_AMOUNT`, `FAILED/UNKNOWN_REGION`, `FAILED/CONFLICT`.

Nếu một bản ghi vừa có `status = CANCELLED` vừa có `amount` không thể parse, nó có thể thỏa điều kiện “bị loại theo trạng thái” **và** “dữ liệu lỗi”. Để không đếm hai lần, **thứ tự đánh giá phải được định nghĩa**. Trong ví dụ, parse/schema/validation được thực hiện trước, rồi dedup/conflict, sau cùng mới áp chính sách trạng thái. Vì thế bản ghi đó là `FAILED/BAD_AMOUNT`, không đồng thời là `REJECTED/NOT_PAID`.

Đây là một lựa chọn được công bố, không phải chân lý cho mọi hệ thống. Một pipeline khác có thể lọc trước khi parse trường không cần dùng, nhưng phải có hợp đồng rõ và biết việc đó có che mất dữ liệu lỗi hay không.

### Vì sao không dùng hai bộ lọc độc lập?

Giả sử chương trình viết:

```java
long rejected = rows.stream()
    .filter(row -> !row.isPaid())
    .count();

long failed = rows.stream()
    .filter(row -> !row.isValidAmount())
    .count();
```

Một dòng vừa `!isPaid()` vừa `!isValidAmount()` sẽ được tính vào **cả hai** nhóm. Khi đó công thức `input = success + rejected + failed` không còn đúng, dù số đếm riêng của từng điều kiện không sai.

**Cách sửa:** định nghĩa một hàm quyết định có thứ tự ưu tiên, trả **một Disposition** cho mỗi record; nếu cần thống kê nhiều lỗi trên cùng record, đó là một hệ thống **multi-label diagnostics riêng**, không lấy tổng số lỗi đó làm tổng số bản ghi thất bại.

## 4. Đối chiếu theo ranh giới pipeline

Một pipeline DATA_PROCESSING có thể qua nhiều giai đoạn:

```mermaid
flowchart TD
    A["Input records / source offset"] --> B["Parse & validate"]
    B -->|Không hợp lệ| X["FAILED + reason + quarantine"]
    B -->|Hợp lệ| C["Normalize khóa / số tiền"]
    C --> D["Dedup và xử lý xung đột"]
    D -->|Trùng bản hợp lệ| Y["REJECTED / DUPLICATE"]
    D -->|Xung đột| X
    D -->|Bản ghi ứng viên| E{"Đủ điều kiện nghiệp vụ?"}
    E -->|Không| Z["REJECTED / POLICY"]
    E -->|Có| F["SUCCESS candidate"]
    F --> G["Group / aggregate theo khu vực"]
    G --> H["Validate invariant / reconcile"]
    H --> I["Commit kết quả nếu batch hoàn chỉnh"]
    X --> J["Decision ledger + metrics"]
    Y --> J
    Z --> J
    I --> J
```

Không được so `N_input` ở đầu với `N_output` ở cuối **mà bỏ qua** nơi thay đổi cardinality.

| Stage | Đặc điểm số lượng | Cách đối chiếu đúng |
| --- | --- | --- |
| Parse + validate | Một record → hợp lệ hoặc lỗi | `N_in = N_valid + N_invalid` khi phân loại hết |
| Filter theo policy | Một record hợp lệ → pass hoặc reject | `N_valid = N_pass + N_policy_reject` |
| Dedup theo ID | N bản nhận → số ứng viên duy nhất + bản lặp/xung đột | Giữ reason và phạm vi key/revision rõ |
| `map` một-một | Mỗi input tạo một output | `N_out = N_in` nếu không lỗi/phân nhánh khác |
| `flatMap` / nhiều nhãn | Một input tạo 0–nhiều output | Theo dõi số **assignment**; không kỳ vọng bằng input |
| Join many-to-one | Mỗi bản có 0 hoặc 1 match | `N_in = N_matched + N_unmatched` nếu giữ outcome |
| Join one-to-many | Một input có thể tạo nhiều output | `N_join = Σ_i matchCount(i)` (inner join) |
| Group/aggregate | N dòng thành K nhóm | `K` không phải số dòng đã xử lý; giữ `sum(countByGroup)` |
| Top-K | Lấy nhiều nhất K mục từ tập kết quả đã sort | Theo dõi số ứng viên trước/sau chọn, không gọi phần còn lại là lỗi |
| Sink | Staging/commit có thể retry/rollback | Đối soát kết quả **đã commit**, không chỉ số lần gọi write |

### Tách số đếm theo giai đoạn với số quyết định cuối

Một bản ghi có thể đi qua `PARSED_OK`, `DEDUP_OK`, `FILTER_PASSED` rồi `SUCCESS`. Đây là **bốn quan sát về cùng một bản ghi**, không phải bốn bản ghi thành công. Bộ đếm *stage throughput* có thể chồng lấp vì mục đích giám sát; bộ đếm *terminal disposition* phải loại trừ nhau để đối chiếu.

Đừng cộng `parsed_success`, `dedup_success`, `filter_success` và `sink_success` lại thành một tổng. Thay vào đó, vẽ luồng chuyển trạng thái và kiểm tra conservation tại từng nhánh.

## 5. Một tập dữ liệu minh họa gồm 11 bản ghi

Giả định: event ID có phân biệt chữ hoa/thường; region chỉ nhận `HCM` hoặc `HN` sau `strip + UPPERCASE`; amount không âm, tối đa 2 chữ số thập phân; cùng một event ID chỉ có **một payload canonical hợp lệ** trong một batch.

| Dòng | Input giản lược | Kết quả | Lý do |
| ---: | --- | --- | --- |
| 1 | `e1\|PAID\|HCM\|100.00` | SUCCESS | Thanh toán hợp lệ |
| 2 | `e2\|PAID\|HN\|50.00` | SUCCESS | Thanh toán hợp lệ |
| 3 | `e3\|CANCELLED\|HCM\|20.00` | REJECTED | `NOT_PAID` |
| 4 | `e1\|PAID\|HCM\|100.0` | REJECTED | `DUPLICATE`: tương đương sau chuẩn hóa |
| 5 | `e4\|PAID\|HCM\|oops` | FAILED | `BAD_AMOUNT` |
| 6 | `broken` | FAILED | `SCHEMA` |
| 7 | `e5\|PAID\| HCM \|0.00` | SUCCESS | Số tiền 0 hợp lệ |
| 8 | `e6\|PAID\|HN\|-5.00` | FAILED | `BAD_AMOUNT`: âm |
| 9 | `e2\|PAID\|HN\|55.00` | FAILED | `CONFLICT`: cùng ID, tiền khác |
| 10 | `e7\|CANCELLED\|HN\|0.00` | REJECTED | `NOT_PAID` |
| 11 | `e8\|PAID\|DN\|10.00` | FAILED | `UNKNOWN_REGION` |

Kết quả sau khi xét **tất cả** 11 dòng:

```text
N_input    = 11
N_success  =  3  (dòng 1, 2, 7)
N_rejected =  3  (dòng 3, 4, 10)
N_failed   =  5  (dòng 5, 6, 8, 9, 11)
Tổng       =  3 + 3 + 5 = 11
```

Doanh thu được chấp nhận (theo hợp đồng ví dụ) là `HCM = 100.00` và `HN = 50.00`; dòng `e5` có amount 0 vẫn là một SUCCESS, không biến thành missing. Các dòng lỗi và bị loại **không được cộng vào doanh thu**.

Lưu ý: `e2` đã được chấp nhận ở dòng 2 trước khi xuất hiện bản xung đột ở dòng 9. Chính sách ví dụ là **giữ bản đầu hợp lệ trong batch, đánh dấu bản đến sau xung đột là FAILED để điều tra**; đây **không phải** quy tắc phù hợp cho mọi hệ thống tài chính. Nếu xung đột cùng event ID phải làm mất hiệu lực mọi bản của khóa, cần **quarantine cả khóa**, thu hồi đóng góp đã chấp nhận và tính lại counter/output theo chính sách ấy. Không được chỉ đổi lý do của dòng 9 mà giữ nguyên doanh thu nếu policy quy định hủy cả `e2`.

## 6. Java 17: phân loại một lần, đối chiếu cả số lượng lẫn số tiền

Ví dụ dưới đây là một chương trình độc lập dùng Java 17. Bản ghi được parse từ định dạng học tập `eventId|status|region|amount`, không phải parser CSV tổng quát.

**Hợp đồng ví dụ:**

- Một dòng sinh đúng một `Decision`.
- Parse, validation và chuẩn hóa trước dedup.
- Trong một batch, lần xuất hiện đầu tiên của ID hợp lệ tạo bản ứng viên; bản lặp canonical được `REJECTED/DUPLICATE`; payload khác cùng ID là `FAILED/CONFLICT`.
- Bản hợp lệ có `CANCELLED` được `REJECTED/NOT_PAID`. Bản `PAID` hợp lệ, chưa trùng được `SUCCESS`.
- Chỉ `SUCCESS` mới đóng góp số tiền vào `revenueByRegion`.
- Kết quả được trả thành snapshot bất biến; map `seen` chỉ thuộc phạm vi một lần gọi.
- Batch không có sink ngoài; từ “thành công” trong code là **thành công ở bước phân loại và tổng hợp in-memory**, không phải commit giao dịch vào DB.

Lưu thành `BatchReconciliationDemo.java` và chạy trên Java 17+:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

public class BatchReconciliationDemo {
    enum Status { PAID, CANCELLED }
    enum Disposition { SUCCESS, REJECTED, FAILED }

    record Event(
        String id, Status status,
        String region, BigDecimal amount
    ) {}

    record Decision(
        int rowNumber,
        Disposition disposition,
        String reason,
        Event event
    ) {}

    record Report(
        long inputCount,
        long successCount,
        long rejectedCount,
        long failedCount,
        Map<String, Long> countByReason,
        Map<String, BigDecimal> revenueByRegion,
        List<Decision> decisions
    ) {
        Report {
            countByReason = Map.copyOf(
                Objects.requireNonNull(countByReason));
            revenueByRegion = Map.copyOf(
                Objects.requireNonNull(revenueByRegion));
            decisions = List.copyOf(
                Objects.requireNonNull(decisions));

            long classified = Math.addExact(
                Math.addExact(successCount, rejectedCount),
                failedCount
            );
            if (classified != inputCount ||
                decisions.size() != inputCount) {
                throw new IllegalArgumentException(
                    "Unreconciled batch");
            }
        }
    }

    static Event parse(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("NULL_LINE");
        }

        String[] cells = raw.split("\\|", -1);
        if (cells.length != 4) {
            throw new IllegalArgumentException("SCHEMA");
        }

        String id = cells[0].strip();
        if (!id.matches("[A-Za-z0-9-]{1,32}")) {
            throw new IllegalArgumentException("BAD_ID");
        }

        Status status;
        try {
            status = Status.valueOf(
                cells[1].strip().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException badStatus) {
            throw new IllegalArgumentException("BAD_STATUS");
        }

        String region = cells[2].strip()
            .toUpperCase(Locale.ROOT);
        if (!Set.of("HCM", "HN").contains(region)) {
            throw new IllegalArgumentException("UNKNOWN_REGION");
        }

        String amountText = cells[3].strip();
        if (amountText.length() > 20 ||
            !amountText.matches("[0-9]+(\\.[0-9]{1,2})?")) {
            throw new IllegalArgumentException("BAD_AMOUNT");
        }

        BigDecimal amount = new BigDecimal(amountText)
            .setScale(2, RoundingMode.UNNECESSARY);

        // Scale cố định để equals của record có ý nghĩa
        // với các biểu diễn "100.0" và "100.00".
        return new Event(id, status, region, amount);
    }

    static Report run(List<String> rawRecords) {
        Objects.requireNonNull(rawRecords, "rawRecords");

        // State cục bộ: không chia sẻ sang run kế tiếp.
        Map<String, Event> seen = new HashMap<>();
        List<Decision> decisions = new ArrayList<>();

        for (int index = 0; index < rawRecords.size(); index++) {
            int rowNumber = index + 1;
            Event event;

            try {
                event = parse(rawRecords.get(index));
            } catch (IllegalArgumentException badRecord) {
                decisions.add(new Decision(
                    rowNumber, Disposition.FAILED,
                    badRecord.getMessage(), null
                ));
                continue;
            }

            Event previous = seen.putIfAbsent(
                event.id(), event);

            if (previous != null) {
                if (previous.equals(event)) {
                    decisions.add(new Decision(
                        rowNumber, Disposition.REJECTED,
                        "DUPLICATE", event
                    ));
                } else {
                    decisions.add(new Decision(
                        rowNumber, Disposition.FAILED,
                        "CONFLICT", event
                    ));
                }
                continue;
            }

            if (event.status() != Status.PAID) {
                decisions.add(new Decision(
                    rowNumber, Disposition.REJECTED,
                    "NOT_PAID", event
                ));
                continue;
            }

            decisions.add(new Decision(
                rowNumber, Disposition.SUCCESS,
                "ACCEPTED", event
            ));
        }

        long success = decisions.stream()
            .filter(d -> d.disposition()
                == Disposition.SUCCESS)
            .count();
        long rejected = decisions.stream()
            .filter(d -> d.disposition()
                == Disposition.REJECTED)
            .count();
        long failed = decisions.stream()
            .filter(d -> d.disposition()
                == Disposition.FAILED)
            .count();

        Map<String, Long> reasons = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::reason,
                Collectors.counting()
            ));

        Map<String, BigDecimal> revenue = decisions.stream()
            .filter(d -> d.disposition()
                == Disposition.SUCCESS)
            .map(Decision::event)
            .collect(Collectors.toMap(
                Event::region,
                Event::amount,
                BigDecimal::add
            ));

        return new Report(
            rawRecords.size(), success, rejected, failed,
            reasons, revenue, decisions
        );
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        List<String> input = List.of(
            "e1|PAID|HCM|100.00",
            "e2|PAID|HN|50.00",
            "e3|CANCELLED|HCM|20.00",
            "e1|PAID|HCM|100.0",
            "e4|PAID|HCM|oops",
            "broken",
            "e5|PAID| HCM |0.00",
            "e6|PAID|HN|-5.00",
            "e2|PAID|HN|55.00",
            "e7|CANCELLED|HN|0.00",
            "e8|PAID|DN|10.00"
        );

        Report result = run(input);

        check(result.inputCount() == 11, "Input count");
        check(result.successCount() == 3, "Success count");
        check(result.rejectedCount() == 3, "Rejected count");
        check(result.failedCount() == 5, "Failed count");
        check(result.decisions().size() == input.size(),
            "Every input needs one decision");
        check(result.countByReason().get("DUPLICATE") == 1L,
            "Duplicate count");
        check(result.countByReason().get("CONFLICT") == 1L,
            "Conflict count");
        check(result.revenueByRegion().get("HCM").compareTo(
            new BigDecimal("100.00")) == 0,
            "Wrong HCM revenue");
        check(result.revenueByRegion().get("HN").compareTo(
            new BigDecimal("50.00")) == 0,
            "Wrong HN revenue");

        BigDecimal acceptedTotal = result.decisions().stream()
            .filter(d -> d.disposition()
                == Disposition.SUCCESS)
            .map(d -> d.event().amount())
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        BigDecimal groupedTotal = result.revenueByRegion()
            .values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        check(acceptedTotal.compareTo(groupedTotal) == 0,
            "Amount reconciliation failed");

        // Chạy lại một input cố định không thừa hưởng seen
        // hoặc số liệu từ lời gọi trước.
        check(result.equals(run(input)), "Replay mismatch");

        System.out.println(
            "INPUT=" + result.inputCount() +
            " SUCCESS=" + result.successCount() +
            " REJECTED=" + result.rejectedCount() +
            " FAILED=" + result.failedCount()
        );
        System.out.println("HCM=" +
            result.revenueByRegion().get("HCM"));
        System.out.println("HN=" +
            result.revenueByRegion().get("HN"));
        System.out.println("Reconciliation: PASS");
    }
}
```

Kết quả dự kiến:

```text
INPUT=11 SUCCESS=3 REJECTED=3 FAILED=5
HCM=100.00
HN=50.00
Reconciliation: PASS
```

### Giải thích thiết kế

1. `Decision` ghi một `rowNumber` và đúng một `Disposition`. Với dòng parse thất bại, `event = null` nhưng vẫn có reason code và vị trí dòng để điều tra; không tạo một `Event` chứa amount 0 giả.
2. `parse` xử lý mọi trường trước khi quyết định bị loại theo nghiệp vụ. `strip` và chuẩn hóa region có quy tắc; amount được đưa về `BigDecimal` với scale 2. Vì vậy `100.0` và `100.00` có cùng payload canonical.
3. `seen` cục bộ nhận bản đầu đã parse hợp lệ cho mỗi ID, kể cả khi bản ấy là `CANCELLED`. Khi xuất hiện bản cùng ID, nó được kiểm tra trước khi áp policy trạng thái; không thể lặng lẽ chọn bản đến sau.
4. Hai bản cùng ID nhưng payload khác được phân loại `FAILED/CONFLICT`. Đây là **quy tắc first-valid-seen cho ví dụ**, chịu ảnh hưởng encounter order. Nếu cần kết quả độc lập thứ tự, phải gom toàn bộ các candidate theo ID rồi phân xử bằng revision/source authority trước khi công bố.
5. `countByReason` trả số lượt theo reason, còn ba `successCount/rejectedCount/failedCount` là **ba nhóm loại trừ**. Có thể kiểm tra `sum(countByReason.values()) == inputCount` vì trong ví dụ mỗi quyết định có đúng một reason.
6. `revenueByRegion` chỉ nhận `Decision` thành công; `Collectors.toMap` với `BigDecimal::add` nêu rõ cách gộp các giao dịch cùng vùng. Nếu không có giao dịch hợp lệ ở một vùng, vùng ấy có thể **không xuất hiện** trong map, không phải lỗi null của phép cộng.
7. `Report` sao chép map và list bằng `Map.copyOf`/`List.copyOf` để bảo vệ cấu trúc báo cáo. Các thành phần `Event`, `Decision` và `BigDecimal` của ví dụ đều bất biến.
8. Một vòng chạy mới tạo `seen` và `decisions` mới, nên không nhiễm số liệu batch trước. Điều này **không** thay cho idempotency xuyên nhiều lần ghi ra sink; ví dụ chưa tương tác với sink.
9. Số lượng và tổng tiền được đối chiếu **riêng**. `inputCount` đúng không chứng minh doanh thu đúng; `BigDecimal` đúng không chứng minh không bỏ sót record.

**Giới hạn quan trọng:** chương trình thu toàn bộ `Decision` vào list nên bộ nhớ phụ tỷ lệ với số bản ghi; nó phù hợp để minh họa và audit batch nhỏ. Với batch rất lớn, có thể ghi quyết định vào side output có độ bền phù hợp và chỉ giữ counters/accumulator theo khóa, miễn cơ chế ghi quyết định và commit kết quả được phối hợp nhất quán.

## 7. Phân biệt đối chiếu số lượng với đối chiếu giá trị

Ngay cả khi:

\[
N_{\text{input}}=N_{\text{success}}+N_{\text{rejected}}+N_{\text{failed}},
\]

pipeline vẫn có thể tính sai tiền nếu chọn nhầm giá trị, làm tròn sai hoặc join nhân dòng.

Với một stage thành công mà mỗi event hợp lệ đóng góp đúng một số tiền cùng đơn vị:

\[
\sum_{\text{accepted events}}\text{amount}
=\sum_{\text{groups}}\text{amountTotal}.
\]

Nếu group theo `region` và `windowStart`, mỗi event của tumbling window thuộc **một cặp khóa**; tổng tiền theo nhóm phải bằng tổng tiền của các event được chấp nhận, sau khi áp cùng chính sách làm tròn/đơn vị.

### Không cộng tiền của FAILED như giá trị 0

Bản ghi có `amount="oops"` không phải giao dịch 0 đồng. Nếu đưa nó vào `BigDecimal.ZERO` để tránh exception, báo cáo mất thông tin về lỗi và có thể tạo nhóm sai. Cần giữ quyết định `FAILED/BAD_AMOUNT` và đo **giá trị chưa thể định lượng** nếu dữ liệu không parse được; không giả vờ tổng tiền lỗi bằng 0.

### Sửa revision có thể thay đổi tổng mà không đổi số dòng

Giả sử một order trước đó `PAID amount=100`, revision mới sửa hợp lệ thành `120`. Nếu đầu vào mang **snapshot trạng thái hiện hành**, nó vẫn chỉ là **một** giao dịch được chấp nhận, amount cuối là 120. Nếu là **event log** có sự kiện correction, không được cộng cả 100 và 120 như hai khoản doanh thu độc lập; cần upsert trạng thái cuối hoặc phát delta `+20`.

Công thức đối chiếu count và amount phải dựa trên **mô hình sự kiện** hay **mô hình trạng thái** đã xác định. Một sự kiện correction có thể tạo thao tác trừ ở nhóm cũ và cộng ở nhóm mới, nhưng đó không làm hai sự kiện đầu vào biến thành hai giao dịch nghiệp vụ cuối cùng.

## 8. Lỗi bản ghi khác lỗi cả batch

Đây là điểm dễ nhầm nhất khi vận hành.

### 8.1. Lỗi cấp bản ghi đã được xử lý

Nếu một record có số tiền không hợp lệ, code có thể ghi `Decision(FAILED, BAD_AMOUNT)`, đưa bản gốc vào quarantine, rồi tiếp tục đọc record sau. Batch **có thể hoàn thành** với một tỷ lệ failed rõ ràng nếu chính sách chấp nhận.

Ví dụ chính nhận 11, phân loại đủ 11, trong đó 5 failed. Trạng thái job có thể là `COMPLETED_WITH_RECORD_ERRORS` thay vì `FAILED_JOB` nếu yêu cầu nghiệp vụ cho phép và các quyết định/quarantine đã được commit.

### 8.2. Lỗi cấp job khiến còn dữ liệu chưa xử lý

Giả sử manifest nguồn có 100 logical records, job xử lý xong 40 rồi mất kết nối:

```text
N_expected  = 100   (từ manifest có thẩm quyền)
N_attempted = 40
N_unread    = 60
```

Giả sử trong 40 record đã thử, có 25 success, 10 rejected, 5 failed. Khi đó hai bất biến khác nhau:

\[
N_{\text{attempted}} = 25+10+5 = 40
\]

và, **chỉ nếu manifest 100 tin cậy**:

\[
N_{\text{expected}}=N_{\text{attempted}}+N_{\text{unread}}=40+60.
\]

Không được đổi 60 chưa đọc thành `FAILED`. Chúng chưa được kiểm tra, vì vậy có thể bị tính sai ở lần retry hoặc khiến người vận hành hiểu lầm chất lượng dữ liệu.

Trạng thái job lúc này là `ABORTED` hoặc `INCOMPLETE`; **không phát báo cáo final** như thể đã xử lý đủ 100. Nếu đã ghi 25 output vào staging, phải rollback/xóa staging hoặc dùng giao thức commit có thể khôi phục. `successCount=25` ở đây chỉ mô tả **quyết định đã tính**, chưa chứng minh 25 output được sink commit.

### 8.3. Trạng thái công bố và trạng thái phân loại

Một mô hình đơn giản:

| Trạng thái job | Điều kiện | Có được xem đối chiếu cuối cùng là hoàn tất? |
| --- | --- | --- |
| `RUNNING` | Còn record chưa phân loại | Không |
| `ABORTED` | Lỗi hạ tầng/cancel làm dừng | Không; báo attempted/unprocessed |
| `VALIDATED` | Đủ decision và invariant đạt | Chưa; cần commit |
| `COMMITTED` | Kết quả và ledger/metric theo giao thức đã công bố | Có, theo phạm vi commit |
| `COMMITTED_WITH_RECORD_ERRORS` | Commit thành công nhưng có record `FAILED` được quarantine đúng policy | Có, nhưng báo tỷ lệ lỗi và điều kiện cảnh báo |
| `COMMIT_UNKNOWN` | Lỗi liên lạc khiến chưa rõ sink đã commit chưa | Không tự retry cộng dồn; cần đối soát trạng thái sink |

Có những hệ thống yêu cầu `failedCount=0` mới được commit; hệ thống khác chấp nhận lỗi dưới một ngưỡng. **Ngưỡng chất lượng** là điều kiện nghiệp vụ riêng, không thay thế phương trình đối chiếu.

## 9. Cách lưu bằng chứng: decision ledger và reason code

Counters cho biết “bao nhiêu”, còn **decision ledger** cho biết “bản ghi nào và vì sao”.

Một record audit nên có thông tin thích hợp:

| Trường | Ý nghĩa |
| --- | --- |
| `runId` và `attemptId` | Phân biệt logical job và lần thử; tránh cộng lẫn retry |
| `sourceId`, partition, offset/file và row number | Truy lại vị trí gốc; row number không thay thế event ID |
| `eventId`/`revision` khi hợp lệ | Khóa nghiệp vụ và phiên bản |
| `disposition` | Đúng một trong SUCCESS/REJECTED/FAILED |
| `reasonCode` | `ACCEPTED`, `DUPLICATE`, `BAD_AMOUNT`, `CONFLICT`... |
| `policyVersion`, `schemaVersion` | Giải thích cách phân loại; có thể replay |
| `referenceVersion` | Bảng tham chiếu sử dụng khi join/enrich |
| `processedAt` và event time | Theo dõi độ trễ; không dùng processing time làm revision |
| `outputId` hoặc commit marker | Liên kết decision với kết quả đã công bố |
| `qualityDetails` | Lỗi schema/field, đủ cho triage nhưng không ghi dữ liệu nhạy cảm bừa bãi |

Không nhất thiết lưu nguyên payload lỗi ở log công khai. Có thể giữ ID, fingerprint, vị trí nguồn, reason và con trỏ đến bản gốc được quản lý quyền truy cập.

### Reason là thuộc tính phụ, không phải disposition thứ hai

Nếu một bản ghi vừa thiếu currency vừa có amount sai, bạn có thể lưu **nhiều mã chẩn đoán** để hỗ trợ sửa nguồn. Tuy nhiên, bảng tổng cuối vẫn cần **một disposition chính**. Khi thống kê nhiều reason trên cùng record, `sum(reason_count)` có thể lớn hơn `failedCount`; phải ghi rõ metric ấy đếm **số lỗi** chứ không phải **số record**.

### Đối chiếu metric bằng reason

Với mô hình chỉ một reason trên một decision như ví dụ Java:

\[
N_{\text{failed}}=
N_{\text{SCHEMA}}+N_{\text{BAD\_AMOUNT}}
+N_{\text{UNKNOWN\_REGION}}+N_{\text{CONFLICT}}
+\cdots
\]

và tương tự cho REJECTED. Để công thức đúng, reason phải có mapping rõ ràng đến disposition, không dùng chung một mã cho hai trạng thái khác nhau.

## 10. Khi nào `filter`, dedup và join làm lệch số dòng?

### Filter

```java
List<Event> paid = events.stream()
    .filter(event -> event.status() == Status.PAID)
    .toList();
```

Cách viết trên chỉ cho số lượng **còn lại**. Nếu báo cáo cần lý do dòng biến mất, phải phân loại chúng ở bước lọc hoặc đối chiếu tại ranh giới có lưu count:

\[
N_{\text{afterValidate}} =
N_{\text{paid}} + N_{\text{filteredByPolicy}}.
\]

Nếu một dòng không thể parse status, nó thuộc lỗi parse trước filter; đừng tự coi nó là `NOT_PAID`.

### Dedup

Một `HashSet` hoặc `distinct` có thể loại bản lặp theo identity/equals; nhưng **same key** và **same payload** là hai điều khác nhau. Nếu hai dòng cùng `eventId` nhưng số tiền khác nhau, xử lý bằng “first wins” sẽ che một xung đột. Cần reason `CONFLICT` hoặc cơ chế version đáng tin cậy.

Nếu một bản phát lại xuất hiện 3 lần, theo số **lượt input**, có thể 1 accepted và 2 rejected duplicate. Theo số **unique business events**, chỉ có 1 ID. Việc một bản lặp bị loại không đồng nghĩa bản ghi nguồn đã thất bại.

### Join

Một giao dịch có thể match 3 dòng trong bảng tham chiếu, tạo 3 dòng kết quả. Nếu đối chiếu trực tiếp `N_input= N_joined` thì sai theo đặc tính join. Với inner join:

\[
N_{\text{joined}}=\sum_{i=1}^{N_{\text{input}}}m_i,
\]

trong đó `m_i` là số match của bản ghi đầu vào thứ `i`. Với many-to-one đã kiểm tra uniqueness, `m_i` chỉ có thể là 0 hoặc 1; có thể đối chiếu `matched + unmatched = input` theo **input record**.

Nếu pipeline hợp đồng many-to-one mà thấy một input sinh 3 dòng, đó là dấu hiệu bảng tham chiếu có khóa trùng và có thể nhân doanh thu. Cần kiểm chứng cardinality trước khi aggregate, không “chữa” bằng cách giảm counter.

### Group và tổng hợp

`groupingBy(region, counting())` biến `N` giao dịch thành `K` nhóm. `K` không cần bằng `N`. Bất biến phù hợp là:

\[
\sum_{g\in\text{groups}}\operatorname{count}(g)
= N_{\text{accepted}},
\]

nếu mỗi accepted record chỉ thuộc **một** nhóm và không có phép mở rộng dòng trước đó.

Với nhiều nhãn/`flatMap`, mỗi record có thể đóng góp vào nhiều nhóm; lúc đó tổng số lượt gắn nhãn lớn hơn accepted count và cần metric riêng `assignmentCount`, `uniqueAssignedCount`.

## 11. Thiết kế đối chiếu theo partition và file trong batch lớn

Một batch có thể gồm nhiều file hoặc partition; mỗi phần giữ một bộ đếm cùng định nghĩa:

| Partition | Input | Success | Rejected | Failed | Đối chiếu |
| --- | ---: | ---: | ---: | ---: | --- |
| part-0 | 1.000 | 900 | 70 | 30 | 1.000 = 900 + 70 + 30 |
| part-1 | 500 | 430 | 50 | 20 | 500 = 430 + 50 + 20 |
| part-2 | 750 | 700 | 40 | 10 | 750 = 700 + 40 + 10 |
| **Tổng** | **2.250** | **2.030** | **160** | **60** | **2.250 = 2.030 + 160 + 60** |

Tổng toàn batch đúng **không chứng minh** từng partition đúng. Ví dụ một partition thiếu 10 dòng và partition khác đếm thừa 10 dòng có thể khiến tổng số vẫn khớp. Do đó cần kiểm tra **từng nguồn/partition** rồi mới cộng toàn job.

### Ranh giới cần ghi rõ

- **Input snapshot**: tập file/offset nào thuộc batch? Nếu source thay đổi khi job chạy, một metric đầu vào đơn giản có thể không ổn định.
- **Logical record**: có parser nào biến một message thành nhiều record hoặc nhiều message thành một record không?
- **Partition ownership**: một record có thể bị hai worker đọc khi rebalancing/retry; metric thuộc attempt nào?
- **Unique event ID**: nếu dedup mang tính toàn cục, các partition cần phân giải cùng khóa; local dedup không tự bảo đảm global uniqueness.
- **Dữ liệu lỗi**: quarantine record có được lưu thành công hay chỉ tăng counter trong RAM?
- **Output commit**: quyết định đã count có tương ứng với output committed không?

### Đừng đếm cộng mọi attempt khi retry

Giả sử `part-1` có 500 input. Attempt A xử lý 300 dòng rồi crash; attempt B chạy lại toàn bộ 500 và commit. Nếu cộng counters từ cả A và B, dashboard có thể báo `input=800` dù logical partition chỉ có 500 record.

Cần phân biệt:

- **Attempt metrics**: dùng để đo công xử lý/chi phí/độ ổn định, cho phép lớn hơn số record logical.
- **Committed logical metrics**: chỉ tính attempt đã được chọn commit hoặc hợp nhất bằng giao thức exactly-once/idempotent phù hợp.

Một báo cáo final nên gắn `jobId`, `inputSnapshotId`, `attemptId` và commit/version để biết mỗi bộ đếm đến từ đâu. Attempt thất bại vẫn có log chẩn đoán, nhưng không bị cộng lẫn vào kết quả nghiệp vụ đã cam kết.

## 12. Batch commit: đối chiếu trước hay sau khi ghi sink?

Tùy hệ thống, một batch có thể:

1. Ghi quyết định và kết quả vào **staging**.
2. Kiểm tra phương trình số lượng, tổng tiền, schema, duplicate và ngưỡng chất lượng.
3. Commit/publish đầu ra chính thức bằng transaction hoặc manifest.
4. Chỉ khi commit xác nhận thành công mới phát metric `committed_success` và trạng thái `COMPLETED`.

Nếu đánh dấu `SUCCESS` ngay sau khi parse rồi job crash trước khi DB ghi, số success **trong bộ nhớ** vẫn tăng, nhưng chưa có output đã commit. Muốn đối chiếu end-to-end phải có **hai tầng số liệu**: quyết định xử lý và kết quả công bố.

### Mô hình hai tầng

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Classification reconciliation** | Mỗi input đã được phân loại đúng một lần chưa? | `11 = 3 + 3 + 5` |
| **Publication reconciliation** | Các output được chấp nhận/quarantine có được commit đúng số không? | 3 accepted result và 5 quarantine decision tồn tại theo policy |

Nếu chương trình lưu cả rejected audit, số dòng lưu ở audit có thể nhiều hơn 3; không được gọi tổng số dòng ở tất cả sink là “successful records”. Mỗi sink phục vụ một mục tiêu và có đơn vị đo riêng.

### Đừng xóa ledger cần đối soát sau cleanup

Khi job hoàn tất, scratch file có thể xóa. Nhưng decision ledger, metric theo partition, checkpoint liên quan và manifest kết quả có thể cần lưu theo retention. Quản lý tài nguyên đúng phải phân biệt **dữ liệu tạm có thể tái tạo** với **bằng chứng nghiệp vụ và trạng thái đã commit**.

## 13. Khi lượng lỗi vượt ngưỡng chấp nhận

Đối chiếu đúng không đồng nghĩa batch đủ chất lượng để công bố. Có thể định nghĩa hai ngưỡng độc lập:

- **Error rate:** `failedCount / inputCount` theo lượt bản ghi.
- **Reject rate:** `rejectedCount / inputCount`, có thể chủ động cao nếu chính sách filter chọn tập nhỏ.

Với tập minh họa, error rate là `5 / 11`, khoảng **45,45%**; reject rate là `3 / 11`, khoảng **27,27%**. Một hệ thống tài chính có thể không chấp nhận tỷ lệ failed như vậy dù phương trình count khớp hoàn toàn.

Không tự đặt ngưỡng “5% lỗi” như một chuẩn áp dụng cho mọi pipeline. Ngưỡng phụ thuộc nghiệp vụ, loại dữ liệu, mức nhạy cảm, nguồn, rủi ro và quy định tổ chức. Cần chỉ rõ:

- Điều kiện nào **block toàn batch**.
- Điều kiện nào cho phép `COMMITTED_WITH_RECORD_ERRORS`.
- Loại lỗi nào bắt buộc quarantine và điều tra thủ công.
- Khi một nguồn tham chiếu quan trọng lỗi, nên dừng batch hay dùng snapshot đã được duyệt trước đó.
- Khi lỗi được sửa và replay, báo cáo mới là **thay thế**, **hiệu chỉnh**, hay **một batch version khác**.

### Mẫu số phải ổn định

Nếu 100.000 record raw gồm 20.000 bản bị filter trước bước parse amount, tỷ lệ bad amount tính trên 80.000 bản có thể khác khi tính trên 100.000. Hai metric đều có thể hợp lệ, nhưng tên và mẫu số phải công bố rõ: `bad_amount_rate_among_parsed_candidates` khác `bad_amount_rate_of_raw_input`.

## 14. Streaming và micro-batch: cửa sổ đối chiếu vẫn cần ranh giới

Trong streaming, nguồn có thể chạy vô hạn nên không có một `N_input` cuối cùng cho toàn lịch sử. Có thể đối chiếu theo **micro-batch**, **source offset range**, **checkpoint epoch** hoặc **event-time window đã đóng theo policy**.

Ví dụ mỗi checkpoint xử lý một tập offset xác định:

```text
source offsets [1000, 1500)
    -> 500 message được phân loại
    -> 420 SUCCESS, 50 REJECTED, 30 FAILED
    -> sink commit checkpoint-17
```

Đó là đối chiếu của **500 lượt message thuộc phạm vi offset**. Không được tự cộng toàn bộ attempt bị replay sau crash như những message mới của checkpoint kế tiếp.

### Event time khác processing time

Một event có event time 01:03 nhưng đến processing time 01:12 vẫn thuộc cửa sổ 01:00–01:05 nếu chính sách window theo event time. Vì vậy có ít nhất hai chiều đếm:

1. **Số record đã đọc/xử lý tại checkpoint hiện tại** — theo tiến độ nguồn và thời gian xử lý.
2. **Số event đóng góp vào từng cửa sổ event time** — theo thời gian sự kiện và logic lateness.

Một late event xử lý ở checkpoint 17 có thể cập nhật doanh thu cửa sổ đã phát ở checkpoint 12. **Không nên chuyển số input của checkpoint 17 về checkpoint 12** chỉ để công thức “trông khớp”; phải dùng một hệ thống quyết định đầu vào và một hệ thống cập nhật aggregate có lineage riêng.

### Watermark, TTL và record bị loại do trễ

Watermark giúp ước lượng tiến độ event time và quyết định khi nào phát kết quả; không bảo đảm tuyệt đối rằng mọi event cũ đã đến. Nếu sự kiện đến muộn hơn allowed lateness và bị bỏ, hãy phân loại `REJECTED/LATE_EVENT` (nếu đây là policy chủ động) hoặc một reason phù hợp, không để nó biến mất âm thầm.

Nếu source có retry sau TTL dedup, cùng ID có thể đi qua lần nữa; một dashboard kiểm tra input vs disposition có thể vẫn khớp nhưng **aggregate bị double count**. Do đó ngoài số lượng, cần kiểm chứng state/retention và idempotency end-to-end.

### Backpressure

Nếu tốc độ nhận lớn hơn tốc độ xử lý, `N_received`, `N_attempted` và `N_committed` trong cùng một thời điểm có thể khác nhau do hàng đợi:

\[
N_{\text{received}} =
N_{\text{classified}}+N_{\text{queued/unprocessed}}
\]

theo một snapshot **nhất quán**, nếu không có các nhánh khác. Đếm ở nhiều thời điểm khác nhau có thể khiến công thức sai tạm thời dù hệ thống đang hoạt động đúng. Với streaming, nên dùng phạm vi offset/checkpoint rõ và giám sát thêm queue depth, processing lag, event-time lag, số cửa sổ sống và checkpoint duration.

## 15. Xử lý phân tán: merge counters đúng nhưng chưa đủ

Về mặt số học, các count là phép cộng nên có thể gộp qua partition:

\[
N_{\text{success,total}}=\sum_p N_{\text{success},p}.
\]

Nhưng phép cộng chỉ tạo kết quả chính xác nếu **mỗi logical input được phân loại đúng một lần trong tập attempt được commit**, không thiếu hoặc trùng partition. Cần đảm bảo:

1. Partition không bị chồng phạm vi offset/file, hoặc có dedup/commit chống trùng phù hợp.
2. Reason/disposition policy giống nhau giữa các worker (cùng `schemaVersion`, `normalizationVersion`, `referenceVersion`).
3. Counter theo attempt bị lỗi không nhập vào final committed count.
4. Xung đột ID qua nhiều partition được phân xử ở nơi nhìn thấy tất cả candidate của key.
5. Một worker chưa kết thúc không bị coi là đã xử lý xong chỉ vì báo cáo partial.
6. Với join/`flatMap`, output cardinality có metric riêng thay vì gộp vào input count.
7. Nếu có correction/retraction, sink và aggregate theo window được cập nhật đúng một lần.

### Hot key và phân bố lỗi

Một partition có thể chứa nhiều bản ghi sai cùng một nguồn, trong khi các partition khác gần như không lỗi. Báo cáo tổng thể có thể che khuất bất thường ấy. Nên có metric theo `sourceId`/partition/reason, nhưng tránh để nhãn metric có cardinality không giới hạn như mọi `eventId` riêng lẻ làm hệ thống quan sát quá tải.

Nếu 99% lỗi `BAD_AMOUNT` đến từ một thiết bị, điều quan trọng không chỉ là tổng failed, mà là phân bố nguyên nhân và thời điểm xuất hiện. Đây là đầu vào cho cảnh báo chất lượng và phối hợp với đội cung cấp dữ liệu.

## 16. Phân tích độ phức tạp và chi phí đối chiếu

Đối chiếu phải đủ đáng tin mà không biến thành điểm nghẽn mới.

| Thành phần | Chi phí dự kiến | Tài nguyên cần chú ý |
| --- | --- | --- |
| Phân loại một record | Gần `O(1)` ngoài chi phí parse/policy/lookup | CPU, regex, chuẩn hóa khóa |
| Duyệt N record | Thường `O(N)` theo số record | I/O, throughput, backpressure |
| Tăng 3 bộ đếm | `O(1)` mỗi decision | Bộ đếm `long`, xử lý tràn |
| Gom count theo reason R loại | Trung bình `O(N)` với hash map | `O(R)` state, nếu reason bounded |
| Dedup D ID trong batch | Trung bình `O(N)` lookup/update | `O(D)` bộ nhớ |
| Giữ toàn bộ decision ledger trong RAM | `O(N)` | Heap/GC có thể lớn |
| Ghi decision ra audit sink | Theo N và số byte được ghi | Network/disk/transaction |
| Tổng tiền theo K region | Trung bình `O(N)` | `O(K)` accumulator |
| Merge count của P partition | Theo số partition và loại metric | Cần chống nhập trùng attempt |
| Đối soát theo nhiều cửa sổ | Theo số cặp key-window còn sống | TTL, watermark, checkpoint state |

Trong ví dụ Java, `seen` chứa nhiều nhất `D` ID của các record parse hợp lệ; `decisions` chứa đúng `N` phần tử. Đọc đi đọc lại `decisions` bằng vài Stream để tạo metric vẫn giữ tổng thời gian `O(N)` theo số lượt hữu hạn, nhưng tăng chi phí thực tế. Với batch lớn, có thể cập nhật các counter ngay khi tạo decision rồi xuất sổ quyết định ra streaming sink; cần đảm bảo các counter và side output được commit nhất quán.

Không dùng `int` cho counter có thể vượt miền số nguyên 32-bit; `long` rộng hơn nhưng vẫn có giới hạn, và `Math.addExact` giúp phát hiện tràn. Bộ đếm phải ghi rõ lúc nào reset, ví dụ mỗi batch hoặc mỗi checkpoint, và không được giữ một `static AtomicLong` vô tình cộng xuyên nhiều run.

## 17. Kiểm thử bất biến đối chiếu

Một bộ kiểm thử có ích không chỉ kiểm tra công thức tổng mà còn kiểm tra **tính đúng của từng quyết định**.

| Trường hợp | Dữ liệu | Kết quả cần đạt |
| --- | --- | --- |
| Batch rỗng | Không có dòng | `0 = 0 + 0 + 0`; không lỗi |
| Tất cả thành công | N bản PAID hợp lệ, ID khác nhau | `success = N` |
| Tất cả bị loại | N bản CANCELLED hợp lệ | `rejected = N` |
| Tất cả lỗi | Mọi dòng sai schema | `failed = N` và có reason |
| Trùng canonical | `100.0` và `100.00` cùng ID | Một accepted, một rejected duplicate |
| Xung đột cùng ID | Payload khác ở bản thứ hai | FAIL/CONFLICT theo policy ví dụ |
| Lỗi và policy cùng đúng | CANCELLED nhưng amount không parse được | Một FAILED, không đồng thời REJECTED |
| Số tiền bằng 0 | PAID amount 0 | SUCCESS hợp lệ, không coi là missing |
| Region alias/chữ hoa | `" hcm "` | Nhóm HCM nếu quy tắc cho phép |
| Số tiền âm / sai format | `-5.00`, `oops` | FAILED/BAD_AMOUNT |
| Filter thay đổi | Đổi policy PAID/CANCELLED | Reason và tổng được tính lại đúng, có rule version |
| Join nhiều dòng | Một event khớp nhiều reference | Metric input và join output có đơn vị riêng |
| Chạy lại cùng input | Hai lần gọi `run(input)` | Kết quả bằng nhau trong phạm vi batch ví dụ |
| Job lỗi ở 40/100 | Đọc/đánh giá được 40, còn 60 | Trạng thái INCOMPLETE, không đánh 60 là FAILED |
| Retry partition | Attempt cũ crash, attempt mới commit | Final metric chỉ tính attempt committed |
| Late event | Event tới sau window trigger | REJECTED/LATE hoặc correction theo policy |
| Conflict cần quarantine toàn key | Hai payload cùng ID trái nhau | Thu hồi/loại contribution cũ nếu policy yêu cầu |
| Sink thất bại giữa commit | Một phần staging đã ghi | Không công bố `COMPLETED` giả |
| Metric cùng reason nhiều lỗi | Một record có hai lỗi diagnostic | Terminal disposition vẫn chỉ một |
| Input manifest không khớp | File thiếu 1 record | Báo thiếu theo snapshot/file, không tự tạo bản ghi giả |

### Các bất biến bổ sung nên kiểm tra

**Bất biến phân hoạch cuối:**

\[
N_{\mathrm{input}}=
N_{\mathrm{success}}+N_{\mathrm{rejected}}+N_{\mathrm{failed}}
\]

khi batch hoàn chỉnh và mọi record có một disposition.

**Bất biến lý do (mỗi record một reason):**

\[
N_{\mathrm{input}}=\sum_r N_{\mathrm{reason}=r}.
\]

Nếu một record có nhiều diagnostic, công thức này không áp dụng cho **số lần xuất hiện lỗi**.

**Bất biến tổng hợp:**

\[
\sum_g \mathrm{groupCount}(g)=N_{\mathrm{success}},
\]

nếu mỗi successful record tạo đúng một contribution và không bị join nhân dòng.

**Bất biến số tiền:**

\[
\sum_g \mathrm{groupAmount}(g)=
\sum_{\mathrm{success\ records}}\mathrm{amount},
\]

với cùng đơn vị, scale và chính sách xử lý correction.

**Bất biến manifest:**

\[
N_{\mathrm{expected}}=
N_{\mathrm{attempted}}+N_{\mathrm{unprocessed}}
\]

chỉ khi số expected được nguồn đáng tin xác nhận và snapshot đang được xét nhất quán.

**Bất biến committed attempt:** không có hai attempt cùng một logical partition cùng đóng góp vào bảng kết quả cuối, trừ khi có cơ chế hợp nhất idempotent đã được chứng minh đúng.

### Property-based testing

Sinh dữ liệu ngẫu nhiên từ các nhóm hợp lệ, không hợp lệ, duplicate và conflict. Kiểm tra mọi input tạo một decision, reason/disposition không mâu thuẫn, count được cộng đúng. Khi hoán vị input, **không tự đòi cùng winner** nếu policy là first-valid-seen; thay vào đó, thử một resolver theo revision/source authority nếu nghiệp vụ đòi độc lập thứ tự đầu vào.

Có thể sinh các bộ dữ liệu mà mọi ID đều duy nhất để kiểm tra việc hoán vị **không đổi** count và doanh thu theo khu vực. Sau đó sinh dữ liệu có conflict để kiểm tra ảnh hưởng của chính sách phân xử đã được chọn.

## 18. Các sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ đếm input và output | Không biết chênh lệch do filter, duplicate hay lỗi | Phân loại reason/disposition |
| Cộng các bộ đếm từ nhiều stage | Đếm chồng một record nhiều lần | Tách stage metrics và terminal decisions |
| Một record vừa rejected vừa failed | `success + rejected + failed > input` | Quy tắc ưu tiên, một disposition cuối |
| Biến missing thành amount 0 | Che lỗi dữ liệu | Giữ FAILED/quarantine, 0 chỉ cho giá trị thật |
| Gọi bản phát lại là lỗi source | Phóng đại tỷ lệ failed | REJECTED_DUPLICATE riêng theo policy |
| Chọn bản đầu của conflict mà không báo | Dữ liệu mâu thuẫn bị che | Resolver theo version hoặc CONFLICT rõ |
| Đếm số nhóm `K` như số successful records | Báo cáo sai quy mô | Tổng `count` theo nhóm |
| So input trực tiếp với join output | Báo thiếu/nhân giả khi join một-nhiều | Theo dõi cardinality `m_i` |
| Đánh dấu mọi dòng chưa đọc là FAILED | Bịa lỗi chất lượng khi job crash | Nêu attempted/unprocessed, ABORTED |
| Cộng counter của retry attempt | Double count logical batch | Chỉ commit một attempt hoặc merge idempotent |
| Count success trước khi sink commit rồi gọi final | Báo cáo kết quả chưa bền | Phân biệt classified success và committed output |
| Dùng `static Map`/counter qua nhiều run | Batch sau kế thừa số liệu cũ | State per-run/partition/window |
| Không ghi rule/reference version | Replay thay số lượng, khó giải trình | Metadata/version cho mọi quyết định |
| Bỏ audit các dòng bị filter | Không chứng minh conservation | Side output, reason và kiểm chứng theo input |
| Giữ mọi decision trong RAM với N rất lớn | Hết heap dù thuật toán tuyến tính | Stream audit ra sink, giữ counter/key state có giới hạn |

## 19. Bài tập vận dụng

Một hệ thống thanh toán xử lý batch từ 20 file trong object store, mỗi file chứa từ 100.000 đến 1.000.000 bản ghi. Mỗi record gồm `tenantId`, `eventId`, `revision`, `status`, `region`, `currency`, `amount`, `eventTime` và `sourcePosition`.

Pipeline:

```text
manifest / input snapshot
   → parse + normalize
   → dedup và resolve revision
   → join bảng tham chiếu region/currency
   → filter giao dịch PAID
   → group theo (region, businessDay)
   → aggregate amount/count
   → validate kết quả
   → commit accepted / rejected / quarantine / metrics
```

Thử giải quyết các yêu cầu:

1. Định nghĩa **đơn vị đếm** `N_input` (message, logical record hay unique event), phạm vi batch, manifest và dữ liệu nguồn có quyền thay đổi hay không.
2. Xây bảng quyết định cho `SUCCESS`, `REJECTED` và `FAILED`. Trong đó phân biệt duplicate giống nhau, xung đột cùng revision, source region không tồn tại, amount không hợp lệ và status không được tính doanh thu.
3. Thiết kế `Decision` có đúng một disposition, reason code, sourcePosition và policyVersion; mô tả các nhánh phụ nếu một record có nhiều diagnostic.
4. Chọn hai bộ đếm khác nhau cho **đã phân loại** và **đã commit**. Khi sink trả timeout sau lệnh commit, trạng thái final được quyết định thế nào?
5. Đề xuất cách đối chiếu từ `inputCount` tới số kết quả sau join, rồi từ số contribution thành công tới số nhóm, không so hai cardinality khác đơn vị.
6. Viết Java 17 dùng `Collectors.groupingBy` hoặc accumulator cục bộ để tạo `countByReason` và `amountByRegion` từ các decision thành công.
7. Với 100 record trong manifest, 60 đã thử, trong đó 40 success, 15 rejected, 5 failed, giải thích trạng thái của 40 record chưa đọc khi job bị hủy.
8. Thiết kế cơ chế retry cho một partition đã ghi partial staging, bảo đảm counters của attempt lỗi không bị cộng vào final report.
9. Nêu chính sách khi hai payload của cùng event ID có số tiền khác và revision không xác thực: có quarantine cả key không, và nếu đã cộng tiền trước đó thì rút lại ra sao?
10. Đề xuất metric cho từng file/partition/source và cảnh báo theo reason; tránh gắn eventId làm nhãn metric có cardinality vô hạn.
11. Tạo ít nhất mười test bao gồm all-success, all-rejected, all-failed, parse lỗi trước filter, duplicate canonical, conflict, late event, join one-to-many, retry, abort và correction đổi nhóm.
12. Giải thích ngưỡng cho phép lỗi của batch nếu source hôm nay có tỷ lệ FAILED tăng mạnh, và cách lưu bằng chứng để chạy lại theo cùng input/rule/reference version.

**Tiêu chí hoàn thành:** reviewer có thể truy từng logical record đến **một quyết định cuối**, tái tạo số liệu từng partition rồi toàn batch, giải thích mọi chênh lệch trước/sau join/group, và xác nhận rằng chỉ số đã công bố phản ánh kết quả **được commit**, không phải dữ liệu dở dang từ attempt lỗi.

## Ghi nhớ

**Đối chiếu batch không phải việc lấy input trừ output rồi gọi phần chênh lệch là lỗi.** Muốn kết luận số liệu đúng, phải định nghĩa cùng đơn vị đếm, cùng ranh giới, đúng một disposition cho mỗi bản ghi và reason code giải thích được. Khi batch hoàn chỉnh, bất biến `input = success + rejected + failed` là một công cụ mạnh; khi job dừng, cần ghi thêm attempted/unprocessed và trạng thái chưa commit.

Trong DATA_PROCESSING, các phép `filter`, dedup, `flatMap`, join, group, aggregate và top-K làm số dòng thay đổi theo những cách khác nhau. Hãy đối chiếu tại từng điểm đổi cardinality, kiểm tra cả số tiền, tách metric theo attempt khỏi metric logical committed, quản lý retry/checkpoint/window và giữ decision ledger để audit. **Một batch đáng tin là batch có thể giải thích mọi record đi đâu, có được dùng không, vì sao và đã được công bố thành công hay chưa.**

