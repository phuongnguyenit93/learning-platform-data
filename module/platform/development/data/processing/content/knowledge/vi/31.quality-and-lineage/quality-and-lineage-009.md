# Thiết kế khả năng giải thích vì sao một bản ghi có kết quả cụ thể

## 1. Bài toán: từ một kết quả đến lời giải thích có kiểm chứng

Trong chương **Chất lượng và truy vết** của module **DATA_PROCESSING**, một pipeline có thể đọc dữ liệu, chuẩn hóa, lọc, biến đổi, gom nhóm, join rồi tổng hợp bằng Java Collections và Stream API. Khi nhìn một bản ghi kết quả, người vận hành cần trả lời được không chỉ **“kết quả là gì?”** mà còn **“vì sao pipeline tạo ra kết quả đó?”**.

Xét hệ thống xử lý sự kiện giao dịch:

- Bản ghi `sales/0/101` được công bố với số tiền chuẩn hóa `120.50` và nhóm khách hàng `VIP`.
- Bản ghi `sales/0/102` bị loại vì thuộc tập dữ liệu thử nghiệm.
- Bản ghi `sales/0/103` bị cách ly vì thiếu `customerId`.
- Bản ghi `sales/0/104` không join được với snapshot thông tin khách hàng.

Một câu trả lời như **“do bộ lọc”** là chưa đủ. Hệ thống có khả năng giải thích (*record-level explainability*) phải chứng minh được **đầu vào nào**, **quy tắc nào**, **phiên bản nào**, **điều kiện nào**, **dữ liệu tham chiếu nào** và **kết quả hành động nào** đã dẫn đến quyết định cuối.

Đây là yêu cầu vận hành: hỗ trợ đối soát, điều tra lỗi, kiểm tra chất lượng, giải quyết khiếu nại, tái xử lý dữ liệu và đánh giá tác động sau khi thay đổi quy tắc. Nội dung không yêu cầu mô hình AI; ngay cả pipeline `filter`/`map`/`join` xác định cũng cần khả năng giải thích.

**Mục tiêu học tập:** thiết kế được hợp đồng giải thích ở mức bản ghi, mô hình dữ liệu để lưu dấu vết quyết định, ví dụ Java 17 có thể thực hiện, và cách xử lý các ngoại lệ của batch, streaming, retry, dữ liệu đến muộn hoặc biến đổi nhiều–một.

## 2. Phân biệt explainability, observability và lineage

Ba khả năng hỗ trợ lẫn nhau nhưng trả lời những câu hỏi khác nhau.

| Khả năng | Câu hỏi trả lời | Dữ liệu điển hình |
| --- | --- | --- |
| **Explainability** | Vì sao bản ghi A được công bố, loại bỏ, cách ly hoặc nhận giá trị X? | Quy tắc và phiên bản, điều kiện, bằng chứng, đường quyết định |
| **Data lineage** | Bản ghi A đến từ đâu, đi qua bước nào và ảnh hưởng đến các đầu ra nào? | Input ID, output ID, dataset/version, quan hệ input–output |
| **Observability** | Pipeline hiện hoạt động ra sao, bị chậm hoặc lỗi ở đâu? | Số đếm, throughput, latency, trace/span, log, cảnh báo |

Ví dụ, metric `input_quarantined_total=120` cho biết **bao nhiêu** bản ghi bị cách ly, nhưng không cho biết **vì sao** `sales/0/103` bị cách ly. Lineage `sales/0/103 → validate → quarantine` chỉ cho biết **đường đi**; muốn giải thích phải gắn thêm `ruleId=MISSING_CUSTOMER_ID`, kết quả điều kiện và phiên bản quy tắc.

```mermaid
flowchart LR
    I["Input sales/0/101"] --> V["Validate ruleset v7"]
    V --> N["Normalize amount v3"]
    N --> J["Join customer snapshot C42"]
    J --> W["Publish report/101"]
    V -. "Rule evaluations" .-> E["Explanation / decision trace"]
    N -. "Normalized value" .-> E
    J -. "Reference match" .-> E
    W -. "Sink acknowledgment" .-> E
    I -. "Input identity" .-> L["Input-output lineage"]
    W -. "Output identity" .-> L
```

**Truy vết kỹ thuật** (distributed tracing với trace/span ID) không tự chứng minh vì sao một rule nghiệp vụ trả về `false`. Cần gắn decision evidence vào mô hình riêng, đồng thời dùng correlation ID để nối sang trace kỹ thuật khi điều tra.

## 3. Hợp đồng giải thích tối thiểu ở mức một bản ghi

Một bản ghi giải thích nên đủ thông tin cho người đọc **không cần suy diễn từ mã nguồn hiện tại**, vì mã nguồn có thể đã thay đổi sau ngày dữ liệu được xử lý.

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `inputRecordId` | Định danh logic ổn định của đầu vào | `sales/0/101` |
| `runId` hoặc `jobId` | Lần thực thi cụ thể | `batch-2026-11-29` |
| `attemptId` (nếu retry) | Lần thử kỹ thuật, khác khóa logic của đầu vào | `attempt-02` |
| `pipelineVersion` | Phiên bản chương trình/định nghĩa pipeline | `pipeline-v5` |
| `rulesetVersion` | Phiên bản tập quy tắc và thứ tự áp dụng | `sales-rules-v7` |
| `schemaVersion` | Hợp đồng schema đầu vào | `event-v2` |
| `referenceSnapshotId` | Phiên bản dữ liệu tham chiếu dùng để join | `customer-snapshot-42` |
| `decision` | Trạng thái nghiệp vụ hoặc trạng thái công bố | `PUBLISHED`, `DISCARDED`, `QUARANTINED` |
| `reasonCode` | Mã giải thích có thể tổng hợp và tìm kiếm | `MISSING_CUSTOMER_ID` |
| `ruleEvaluations` | Các quyết định từng bước và bằng chứng tối thiểu | `customerId.present=false` |
| `outputRecordIds` | Định danh đầu ra liên quan, nếu có | `report/101` |
| `sinkCommitId` / `ackId` | Bằng chứng đầu ra được đích xác nhận | `commit-9912` |
| `evaluatedAt` / `committedAt` | Thời điểm quyết định và xác nhận | ISO-8601 UTC |

Có thể dùng `eventTime` và `ingestionTime` để giải thích cửa sổ thời gian, hoặc `tenantId` để xác định phạm vi truy cập. Tuy nhiên, chỉ lưu metadata cần thiết theo chính sách bảo mật; **không đưa toàn bộ payload, email, số tài khoản, token hoặc khóa bí mật vào log giải thích**.

### 3.1. Tách `decision` và `reasonCode`

`decision` trả lời “đã xảy ra gì”:

- `DISCARDED`: đầu vào bị loại có chủ đích theo quy tắc nghiệp vụ.
- `QUARANTINED`: đầu vào không đạt điều kiện và đã **được lưu cách ly** thành công.
- `PUBLISHED`: đầu ra đã **được đích xác nhận** theo hợp đồng ghi.
- `PENDING`, `RETRY_PENDING`, `FAILED_TECHNICAL`: chưa hoàn tất hoặc gặp lỗi kỹ thuật; không được giả mạo trạng thái thành công.

`reasonCode` trả lời “vì sao” và phải ổn định, có thể phiên bản hóa. Ví dụ `OUT_OF_SCOPE`, `MISSING_CUSTOMER_ID`, `INVALID_AMOUNT`, `REFERENCE_NOT_FOUND`, `SINK_TIMEOUT`. Không nên dùng nguyên văn `Exception.getMessage()` làm mã lý do: nội dung thường thiếu ổn định, có thể chứa dữ liệu nhạy cảm và khó dùng để nhóm số liệu.

### 3.2. Giải thích không đồng nghĩa với ghi mọi chi tiết

Giải thích tốt dựa trên **bằng chứng có cấu trúc, đủ để kiểm tra lại quyết định**. Ví dụ:

```json
{
  "inputRecordId": "sales/0/103",
  "runId": "batch-2026-11-29",
  "pipelineVersion": "pipeline-v5",
  "rulesetVersion": "sales-rules-v7",
  "referenceSnapshotId": "customer-snapshot-42",
  "decision": "QUARANTINED",
  "reasonCode": "MISSING_CUSTOMER_ID",
  "ruleEvaluations": [
    {"ruleId": "SCOPE_TEST", "outcome": "PASS"},
    {"ruleId": "REQUIRED_CUSTOMER", "outcome": "FAIL",
     "evidence": {"customerId.present": false}},
    {"ruleId": "AMOUNT_FORMAT", "outcome": "NOT_EVALUATED"}
  ],
  "outputRecordIds": [],
  "quarantineReference": "quarantine/batch-2026-11-29/sales-0-103"
}
```

Đây là **ví dụ cấu trúc**, không phải định dạng bắt buộc của mọi hệ thống. Trường `NOT_EVALUATED` rất quan trọng: nếu pipeline dừng ngay ở rule bắt buộc, không được ghi giả rằng mọi rule phía sau đều đạt hoặc không đạt.

## 4. Thiết kế dấu vết quyết định: từ đầu vào đến đầu ra

Có thể mô tả mỗi bước xử lý bằng một sự kiện *decision trace*:

```text
inputRecordId
  -> stageId
  -> ruleId + ruleVersion
  -> evaluatedFields / referenceSnapshot
  -> outcome: PASS | FAIL | SKIP | ERROR
  -> reasonCode
  -> nextStage / finalDisposition
```

Giả sử thứ tự nghiệp vụ là `scope -> required fields -> amount -> join -> publish`:

| Bước | Câu hỏi | PASS | FAIL / lỗi |
| --- | --- | --- | --- |
| `SCOPE` | Bản ghi có thuộc tập cần xử lý? | Kiểm tra tiếp | `DISCARDED: OUT_OF_SCOPE` |
| `REQUIRED_FIELDS` | `customerId` có tồn tại? | Kiểm tra tiếp | `QUARANTINED: MISSING_CUSTOMER_ID` |
| `AMOUNT_FORMAT` | Số tiền parse được và hợp đồng độ chính xác hợp lệ? | Chuẩn hóa | `QUARANTINED: INVALID_AMOUNT` |
| `POSITIVE_SALE` | Số tiền có dương theo chính sách báo cáo? | Join | `DISCARDED: NON_POSITIVE_SALE` |
| `CUSTOMER_JOIN` | Có bản ghi khách hàng trong snapshot được chọn? | Tạo đầu ra | `QUARANTINED: REFERENCE_NOT_FOUND` |
| `SINK_WRITE` | Đích xác nhận ghi? | `PUBLISHED` | `RETRY_PENDING` / lỗi kỹ thuật |

Nếu thứ tự thay đổi, bản ghi vừa nằm ngoài phạm vi vừa thiếu `customerId` có thể đổi mã lý do từ `OUT_OF_SCOPE` sang `MISSING_CUSTOMER_ID`. Vì vậy cần lưu **phiên bản quy tắc cùng thứ tự ưu tiên**, và xác định kết quả là **lý do đầu tiên** hay **tập tất cả lý do**.

Hai chính sách thường dùng:

- **Fail-fast:** dừng khi đạt điều kiện kết thúc; ít chi phí, nhưng không có kết quả kiểm tra những rule còn lại.
- **Collect-all:** chạy tất cả kiểm tra độc lập để thu nhiều lý do; phù hợp màn hình sửa dữ liệu, nhưng tốn tài nguyên và một số kiểm tra chỉ có ý nghĩa sau khi dữ liệu đã hợp lệ.

Dù chọn cách nào, trường `ruleEvaluations` phải thể hiện trung thực phần đã được đánh giá. Với quy tắc liên quan đến quyền truy cập, không nên để việc “thu thập mọi lý do” tiết lộ thông tin về tài nguyên mà người gọi không được phép biết.

## 5. Ví dụ Java 17: tạo bằng chứng cho từng bản ghi

Đoạn Java dưới đây chạy độc lập trên **Java 17+**. Nguồn dữ liệu là `List`, dữ liệu khách hàng tham chiếu là `Map`, nơi công bố và cách ly là các `Map` trong bộ nhớ để minh họa. Trong ứng dụng thật cần thay bằng nguồn/sink có xác nhận, transaction, idempotency và lưu dấu vết bền vững.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.EnumMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public class RecordExplanationDemo {
    record RawSale(String source, int partition, long offset,
                   String customerId, String amountText, boolean test) {
        String inputId() {
            return source + "/" + partition + "/" + offset;
        }
    }

    record Customer(String id, String segment) {}

    record Context(String runId, String pipelineVersion,
                   String rulesetVersion, String referenceSnapshotId) {}

    enum Decision { DISCARDED, QUARANTINED, PUBLISHED }

    record RuleStep(String stage, String ruleId,
                    String outcome, String evidence) {}

    record PublishedRow(String outputId, String inputId,
                        String segment, BigDecimal amount) {}

    record QuarantineRow(String inputId, String reasonCode) {}

    record Explanation(
        String inputId,
        String runId,
        String pipelineVersion,
        String rulesetVersion,
        String referenceSnapshotId,
        Decision decision,
        String reasonCode,
        String outputId,
        List<RuleStep> steps
    ) {
        Explanation {
            steps = List.copyOf(steps); // Không sửa trace sau khi hoàn tất.
        }
    }

    record Result(Explanation explanation, PublishedRow row) {}

    static Result finish(RawSale raw, Context context,
                         Decision decision, String reason,
                         PublishedRow row, List<RuleStep> steps) {
        Explanation explanation = new Explanation(
            raw.inputId(), context.runId(), context.pipelineVersion(),
            context.rulesetVersion(), context.referenceSnapshotId(),
            decision, reason,
            row == null ? null : row.outputId(),
            steps
        );
        return new Result(explanation, row);
    }

    static Result process(
            RawSale raw, Context context,
            Map<String, Customer> customerSnapshot,
            Map<String, PublishedRow> publishedSink,
            Map<String, QuarantineRow> quarantineSink) {

        List<RuleStep> steps = new ArrayList<>();
        steps.add(new RuleStep(
            "INGEST", "SOURCE_ID", "PASS", "input=" + raw.inputId()));

        if (raw.test()) {
            steps.add(new RuleStep(
                "FILTER", "SCOPE_TEST", "FAIL", "test=true"));
            return finish(raw, context, Decision.DISCARDED,
                "OUT_OF_SCOPE", null, steps);
        }
        steps.add(new RuleStep(
            "FILTER", "SCOPE_TEST", "PASS", "test=false"));

        if (raw.customerId() == null || raw.customerId().isBlank()) {
            steps.add(new RuleStep(
                "VALIDATE", "REQUIRED_CUSTOMER", "FAIL",
                "customerId.present=false"));
            // Chỉ tăng trạng thái QUARANTINED sau ghi thành công.
            quarantineSink.putIfAbsent(raw.inputId(),
                new QuarantineRow(raw.inputId(), "MISSING_CUSTOMER_ID"));
            steps.add(new RuleStep(
                "QUARANTINE", "WRITE", "COMMITTED",
                "key=" + raw.inputId()));
            return finish(raw, context, Decision.QUARANTINED,
                "MISSING_CUSTOMER_ID", null, steps);
        }
        steps.add(new RuleStep(
            "VALIDATE", "REQUIRED_CUSTOMER", "PASS",
            "customerId.present=true"));

        BigDecimal amount;
        try {
            if (raw.amountText() == null) {
                throw new NumberFormatException("missing amount");
            }
            amount = new BigDecimal(raw.amountText().strip())
                .setScale(2, RoundingMode.UNNECESSARY);
        } catch (NumberFormatException | ArithmeticException error) {
            steps.add(new RuleStep(
                "VALIDATE", "AMOUNT_FORMAT", "FAIL",
                "amount.formatValid=false"));
            quarantineSink.putIfAbsent(raw.inputId(),
                new QuarantineRow(raw.inputId(), "INVALID_AMOUNT"));
            steps.add(new RuleStep(
                "QUARANTINE", "WRITE", "COMMITTED",
                "key=" + raw.inputId()));
            return finish(raw, context, Decision.QUARANTINED,
                "INVALID_AMOUNT", null, steps);
        }
        steps.add(new RuleStep(
            "NORMALIZE", "AMOUNT_FORMAT", "PASS",
            "scale=2"));

        if (amount.signum() <= 0) {
            steps.add(new RuleStep(
                "FILTER", "POSITIVE_SALE", "FAIL",
                "amount.positive=false"));
            return finish(raw, context, Decision.DISCARDED,
                "NON_POSITIVE_SALE", null, steps);
        }
        steps.add(new RuleStep(
            "FILTER", "POSITIVE_SALE", "PASS",
            "amount.positive=true"));

        Customer customer = customerSnapshot.get(raw.customerId());
        if (customer == null) {
            steps.add(new RuleStep(
                "JOIN", "CUSTOMER_LOOKUP", "FAIL",
                "reference.matched=false"));
            quarantineSink.putIfAbsent(raw.inputId(),
                new QuarantineRow(raw.inputId(), "REFERENCE_NOT_FOUND"));
            steps.add(new RuleStep(
                "QUARANTINE", "WRITE", "COMMITTED",
                "key=" + raw.inputId()));
            return finish(raw, context, Decision.QUARANTINED,
                "REFERENCE_NOT_FOUND", null, steps);
        }
        steps.add(new RuleStep(
            "JOIN", "CUSTOMER_LOOKUP", "PASS",
            "snapshot=" + context.referenceSnapshotId()));

        // Output key ổn định theo input, giúp tránh thêm bản ghi
        // mới khi cùng input được gửi lại trong ví dụ.
        String outputId = "report/" + raw.inputId();
        PublishedRow row = new PublishedRow(
            outputId, raw.inputId(), customer.segment(), amount);

        // putIfAbsent chỉ mô phỏng một sink ghi thành công.
        publishedSink.putIfAbsent(outputId, row);
        steps.add(new RuleStep(
            "PUBLISH", "SINK_WRITE", "COMMITTED",
            "outputId=" + outputId));
        return finish(raw, context, Decision.PUBLISHED,
            "ACCEPTED", row, steps);
    }

    public static void main(String[] args) {
        Context context = new Context(
            "batch-2026-11-29", "pipeline-v5",
            "sales-rules-v7", "customer-snapshot-42");

        Map<String, Customer> customers = Map.of(
            "C01", new Customer("C01", "VIP"),
            "C02", new Customer("C02", "STANDARD")
        );
        Map<String, PublishedRow> published = new LinkedHashMap<>();
        Map<String, QuarantineRow> quarantined = new LinkedHashMap<>();

        List<RawSale> input = List.of(
            new RawSale("sales", 0, 101, "C01", "120.50", false),
            new RawSale("sales", 0, 102, "C02", "8.00", true),
            new RawSale("sales", 0, 103, "", "15.00", false),
            new RawSale("sales", 0, 104, "C99", "30.00", false),
            new RawSale("sales", 0, 105, "C02", "0.00", false),
            new RawSale("sales", 0, 106, "C02", "abc", false)
        );

        List<Result> results = input.stream()
            .map(raw -> process(
                raw, context, customers, published, quarantined))
            .toList();

        results.forEach(result -> {
            Explanation e = result.explanation();
            System.out.printf("%s -> %s (%s)%n",
                e.inputId(), e.decision(), e.reasonCode());
        });

        Map<Decision, Long> counts = results.stream()
            .collect(Collectors.groupingBy(
                result -> result.explanation().decision(),
                () -> new EnumMap<>(Decision.class),
                Collectors.counting()
            ));
        System.out.println(counts);

        Explanation first = results.get(0).explanation();
        System.out.println("Explain " + first.inputId()
            + ": " + first.steps());
    }
}
```

Đầu ra chính (thứ tự in `EnumMap` theo thứ tự enum):

```text
sales/0/101 -> PUBLISHED (ACCEPTED)
sales/0/102 -> DISCARDED (OUT_OF_SCOPE)
sales/0/103 -> QUARANTINED (MISSING_CUSTOMER_ID)
sales/0/104 -> QUARANTINED (REFERENCE_NOT_FOUND)
sales/0/105 -> DISCARDED (NON_POSITIVE_SALE)
sales/0/106 -> QUARANTINED (INVALID_AMOUNT)
{DISCARDED=2, QUARANTINED=3, PUBLISHED=1}
```

Dòng `Explain sales/0/101: ...` tiếp theo hiển thị danh sách `RuleStep` với thứ tự ingest → filter → validate → normalize → join → publish. Khác với một bộ đếm tổng, danh sách này trả lời **từng bước đã đạt điều kiện nào**.

### Những lựa chọn thiết kế trong ví dụ

1. `inputId = source/partition/offset` là định danh ổn định **trong phạm vi nguồn minh họa**. Với file thay thế, snapshot mới hoặc offset có thể tái sử dụng, cần thêm `sourceVersion`, file checksum hoặc định danh khác để tránh nhầm hai bản ghi.
2. `rulesetVersion` và `referenceSnapshotId` được lưu trong `Explanation`; chúng là hợp đồng truy vết. Ví dụ dùng `Map` tĩnh, còn thực tế phải xác định rõ snapshot tham chiếu nào đã được đọc.
3. `RuleStep` ghi **bằng chứng tối thiểu** như `customerId.present=false` thay vì in giá trị định danh khách hàng. Dữ liệu nhạy cảm cần chính sách bảo vệ và quyền truy cập riêng.
4. `List.copyOf(steps)` tạo bản sao không sửa được của danh sách dấu vết, tránh code phía sau đổi lời giải thích đã ghi.
5. `PublishedRow` ghi `inputId` để hỗ trợ truy ngược. `outputId` không thay đổi giữa các lần xử lý lại cùng bản ghi theo chính sách ví dụ.
6. `putIfAbsent` trên `LinkedHashMap` chỉ an toàn trong luồng **tuần tự** của ví dụ; không phải giải pháp ghi bền hoặc đồng thời. Trong sản xuất phải dùng sink/transaction với khóa idempotency thích hợp.
7. Việc `process` trả về `PUBLISHED` giả định thao tác `putIfAbsent` đã thành công. Với DB, broker hoặc API bất đồng bộ, chỉ ghi `PUBLISHED` sau khi có xác nhận thực sự, và xử lý trạng thái chưa xác định khi timeout.
8. Cách tạo `Result` là fail-fast. Muốn thu đủ mọi lỗi nhập liệu, cần tách nhóm validation độc lập và quy định thứ tự/lý do ưu tiên.

Ví dụ minh họa cách **tạo lý do quyết định**; độ tin cậy của lời giải thích trong hệ thống thật còn phụ thuộc việc lưu bằng chứng bền vững, nguyên tử và bảo vệ dữ liệu.

## 6. Đường giải thích khi kết quả bị thay đổi

Nếu cùng bản ghi `sales/0/101` từng được xử lý ở `ruleset-v6` rồi được chạy lại ở `ruleset-v7`, kết quả có thể thay đổi dù payload không đổi. Một bản giải thích có thể tái kiểm chứng cần đóng băng hoặc trỏ rõ đến:

- **Input:** payload/schema ban đầu hoặc tham chiếu bất biến và checksum; dữ liệu nguồn có thể bị cập nhật theo thời gian.
- **Transformation:** phiên bản pipeline, mã hóa các rule, thứ tự kiểm tra, chính sách làm tròn và mặc định cho giá trị null.
- **Reference datasets:** snapshot dùng cho join, kể cả trường hợp không tìm thấy hàng.
- **Execution parameters:** timezone, locale, event-time cutoff, window definition, feature flags.
- **Outcome:** kết quả quyết định, định danh đầu ra, trạng thái ghi, sink commit/ack.

Hai lần chạy có thể tạo hai `Explanation` liên quan cùng `inputRecordId` nhưng khác `runId` và phiên bản. **Không ghi đè lịch sử quyết định** bằng quyết định mới nếu còn yêu cầu truy vết.

Ví dụ biểu diễn so sánh:

| Thành phần | Run A | Run B | Ý nghĩa |
| --- | --- | --- | --- |
| `inputRecordId` | `sales/0/101` | `sales/0/101` | Cùng bản ghi logic |
| `rulesetVersion` | `v6` | `v7` | Quy tắc thay đổi |
| `referenceSnapshotId` | `C41` | `C42` | Dữ liệu tham chiếu thay đổi |
| `decision` | `QUARANTINED` | `PUBLISHED` | Phải giải thích được chuyển trạng thái |
| `reasonCode` | `REFERENCE_NOT_FOUND` | `ACCEPTED` | Run B có thể join được |

Đừng khẳng định chuyển trạng thái **chỉ vì** ruleset thay đổi nếu snapshot tham chiếu cũng khác. Muốn xác định nguyên nhân, thử replay có kiểm soát: giữ nguyên một yếu tố, thay đổi yếu tố còn lại, so các rule evaluation và kết quả. Replay không tự động tái lập kết quả nếu các bước phụ thuộc thời gian thực, random, gọi dịch vụ ngoài hoặc trạng thái không được chụp lại.

## 7. Từ giải thích bản ghi sang truy vấn drill-down

Để người vận hành có thể hỏi **“Vì sao `sales/0/104` bị cách ly?”**, lưu decision trace theo cấu trúc có thể tra cứu. Một thiết kế logic gồm:

```text
processing_run
  run_id (PK), pipeline_version, ruleset_version,
  reference_snapshot_id, started_at, completed_at

record_decision
  run_id, input_record_id, decision, reason_code,
  output_record_id, evidence_ref, decided_at,
  PRIMARY KEY (run_id, input_record_id)

record_rule_evaluation
  run_id, input_record_id, step_seq, stage_id,
  rule_id, rule_version, outcome, evidence_code,
  PRIMARY KEY (run_id, input_record_id, step_seq)

input_output_lineage
  run_id, input_record_id, output_record_id,
  relationship_type, contribution_role
```

Đây là schema **khái niệm**, cần bổ sung tenant/partition, attempt và mô hình dữ liệu thực tế. Nếu một đầu vào có nhiều quyết định theo các giai đoạn, `record_decision` có thể là trạng thái hiện tại của một run, kèm bảng sự kiện chuyển trạng thái bất biến.

Ví dụ truy vấn ý tưởng:

```sql
SELECT
    d.input_record_id,
    d.decision,
    d.reason_code,
    r.step_seq,
    r.rule_id,
    r.outcome,
    r.evidence_code
FROM record_decision d
JOIN record_rule_evaluation r
  ON r.run_id = d.run_id
 AND r.input_record_id = d.input_record_id
WHERE d.run_id = :run_id
  AND d.input_record_id = :input_record_id
ORDER BY r.step_seq;
```

Tham số `:run_id`, `:input_record_id` phải được **bind qua prepared statement**; giao diện truy vấn cần kiểm tra quyền theo tenant và phạm vi dữ liệu trước khi trả lời. Tập bằng chứng trong `evidence_ref` cần chính sách retention và kiểm soát truy cập, không mặc định hiển thị raw payload.

Bảng giải thích tối thiểu có thể cung cấp:

```text
Input: sales/0/104
Decision: QUARANTINED
Reason: REFERENCE_NOT_FOUND
Ruleset: sales-rules-v7
Customer reference: customer-snapshot-42

1. SCOPE_TEST          PASS
2. REQUIRED_CUSTOMER   PASS
3. AMOUNT_FORMAT       PASS
4. POSITIVE_SALE       PASS
5. CUSTOMER_LOOKUP     FAIL (reference.matched=false)
6. QUARANTINE_WRITE    COMMITTED
```

Lời giải thích này xác định **điều kiện không thỏa**, **snapshot đã dùng** và **bằng chứng kết thúc ở quarantine**; không cần tiết lộ nội dung tham chiếu khách hàng không được phép truy cập.

## 8. Khi một đầu vào tạo ra nhiều đầu ra hoặc nhiều đầu vào tạo một kết quả

Ví dụ Java ở trên có quan hệ **một–một**. Pipeline thực tế thường có join, fan-out hoặc `groupingBy` tạo quan hệ **một–nhiều** và **nhiều–một**.

### 8.1. Join một–nhiều

Một đơn hàng có thể join với 3 dòng sản phẩm, tạo 3 đầu ra. Giải thích **vì sao một dòng xuất hiện** cần biết ít nhất:

- Đầu vào đơn hàng và dòng sản phẩm nào tham gia join.
- Khóa join và phiên bản bảng/snapshot tham chiếu.
- Loại join (inner, left, ...) và cách xử lý khóa không khớp.
- Quy tắc lọc trước/sau join có thể làm một dòng bị mất.
- Tập `outputRecordId` do một `inputRecordId` tạo ra.

Không được mặc định chỉ có một `outputRecordId` trong cấu trúc giải thích. Có thể lưu bảng liên kết `(inputRecordId, outputRecordId, relationshipType)` hoặc manifest theo partition cho tập lớn.

### 8.2. Grouping và tổng hợp nhiều–một

Ví dụ tổng hợp doanh thu theo khách hàng:

```java
Map<String, BigDecimal> totals = publishedRows.stream()
    .collect(Collectors.groupingBy(
        PublishedRow::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            PublishedRow::amount,
            BigDecimal::add
        )
    ));
```

Đoạn trên là **mẫu minh họa** khi `PublishedRow` có các accessor `customerId()`, `amount()`; không dùng trực tiếp với record `PublishedRow` của ví dụ ở mục 5 vì record đó chứa `segment()` thay cho `customerId()`. Nếu dùng model mục 5, thay khóa grouping bằng `PublishedRow::segment` để tổng hợp theo nhóm khách hàng.

Nếu tổng `VIP=800.00`, một lời giải thích tốt cần nêu:

```text
Output: summary/VIP/2026-11-29
Aggregation: SUM(amount), scale=2
Group key: segment=VIP
Window: [2026-11-29T00:00Z, 2026-11-30T00:00Z)
Input count accepted: 12
Input set reference: manifest/VIP/2026-11-29/v1
Excluded input count and reasons: see decision audit
Reference snapshot: customer-snapshot-42
```

Khi nhóm rất lớn, không nhất thiết nhúng hàng triệu ID trực tiếp trong một document. Nên lưu **manifest hoặc index có thể truy vấn** kèm checksum và số lượng để truy ra những đầu vào đã đóng góp. Khi một bản ghi bị loại vì filter, dấu vết quyết định của chính nó giải thích vì sao **không nằm trong nhóm**, thay vì bắt hệ thống suy đoán từ việc thiếu liên kết.

### 8.3. Kết quả theo cửa sổ thời gian

Streaming theo cửa sổ phải lưu thêm `windowStart`, `windowEnd`, loại thời gian (event time/processing time), watermark, trạng thái cửa sổ và chính sách sự kiện đến muộn. Một sự kiện ở ranh giới `[start, end)` thuộc cửa sổ theo quy tắc nửa mở; nếu bị bỏ vì đến muộn, phải ghi mã lý do và mốc watermark/cutoff liên quan.

Một kết quả tổng hợp có thể được **cập nhật nhiều lần**. Khi đó cần phân biệt phiên bản đầu ra hoặc `revision`, giá trị trước/sau và quan hệ thay thế `supersedes`, thay vì xem bản cập nhật là một bản ghi đầu ra hoàn toàn độc lập.

## 9. Batch, streaming và xử lý phân tán: điều gì thay đổi?

| Vấn đề | Batch | Streaming | Phân tán |
| --- | --- | --- | --- |
| Phạm vi đầu vào | File, snapshot, batch ID hữu hạn | Partition/offset, event time, cửa sổ | Task/partition/shard và thế hệ phân công |
| Điểm chốt kết quả | Commit batch, ghi manifest | Checkpoint/ack/cửa sổ đóng | Commit theo partition hoặc transaction phối hợp |
| Dữ liệu đến muộn | Thường nằm ở batch kế tiếp | Watermark và policy late event | Tùy cơ chế phối hợp state/checkpoint |
| Retry | Chạy lại batch hoặc bản ghi | Message redelivery/at-least-once | Worker failover, task replay |
| Giải thích cần thêm | Batch snapshot, input manifest | Offset, checkpoint, window, revision | Task attempt, worker, ownership epoch |

Trong mọi trường hợp, tách rõ ba định danh:

1. **`inputRecordId`:** thực thể logic đang được xử lý, dùng để đối soát và chống xử lý trùng.
2. **`runId`:** một lần chạy hoặc phạm vi xử lý; dùng để tìm bộ quy tắc và snapshot.
3. **`attemptId`:** một lần thực thi kỹ thuật có thể thất bại và được thử lại.

Không dùng `attemptId` làm `inputRecordId`, vì mỗi retry sẽ trông như một bản ghi mới. Có thể ghi nhiều sự kiện `ATTEMPT_STARTED`, `WRITE_TIMED_OUT`, `RETRY_SCHEDULED`, nhưng chỉ một quyết định cuối đang có hiệu lực cho cùng khóa logic trong phạm vi hợp đồng.

**Trạng thái kỹ thuật khác quyết định nghiệp vụ:** sau khi quy tắc trả về `ACCEPTED`, nếu sink chưa ack thì chưa được ghi `PUBLISHED`. Có thể trạng thái `READY_TO_PUBLISH` hoặc `PUBLISH_PENDING`; khi timeout, đánh dấu `UNKNOWN_COMMIT_STATE` và đối soát sink theo idempotency key trước khi retry. Việc timeout future không bảo đảm thao tác ghi đã được hủy ở downstream.

Với pipeline nhiều worker, phải xác định quyền sở hữu bản ghi, giao thức checkpoint, cách xử lý bản ghi gửi lặp và tính nguyên tử của cập nhật audit với tác vụ ghi dữ liệu. Nếu lưu audit ở DB khác sink, có thể xảy ra **sink thành công nhưng audit chưa ghi**; cần cơ chế reconciliation hoặc transactional outbox phù hợp. Không thể khẳng định exactly-once chỉ bằng một `AtomicLong` hoặc `CompletableFuture`.

## 10. Thiết kế hệ thống giải thích không làm nghẽn pipeline

Bằng chứng chi tiết có chi phí. Lưu toàn bộ giá trị của từng biến trung gian cho hàng tỷ bản ghi sẽ gây quá tải I/O, lưu trữ và có thể làm lộ dữ liệu. Một thiết kế thực tế có thể phân tầng:

- **Bắt buộc cho mọi bản ghi:** định danh, trạng thái cuối, reason code, phiên bản, tham chiếu đầu ra/quarantine, các trường lineage cần thiết.
- **Bằng chứng tối thiểu có cấu trúc:** kết quả của rule quyết định; có thể thu đầy đủ cho bản ghi bị lỗi hoặc cho lớp nghiệp vụ trọng yếu.
- **Chi tiết nâng cao khi điều tra:** snapshot đầu vào được kiểm soát, rule evaluation đầy đủ, dữ liệu tham chiếu/chứng cứ được trích xuất có quyền.
- **Log và distributed tracing:** phục vụ điều tra lỗi hạ tầng; có correlation ID tới bản ghi giải thích mà không đưa dữ liệu cá nhân vào metric label.

Mọi quyết định giảm mức chi tiết phải nhất quán với yêu cầu kiểm toán. Nếu sampling chỉ giữ trace cho 1% trường hợp thành công, **không thể** cam kết giải thích đầy đủ từng bản ghi thành công còn lại. Cần nêu giới hạn công khai hoặc tăng mức lưu đủ cho nhóm có yêu cầu nghiệp vụ.

### Các mối nguy cần kiểm soát

| Vấn đề | Hậu quả | Cách thiết kế |
| --- | --- | --- |
| Không lưu `rulesetVersion` | Mã hiện tại không tái hiện được quyết định lịch sử | Gắn version/hash của quy tắc và cấu hình |
| Không lưu snapshot join | Cùng input chạy lại ra kết quả khác khó giải thích | Gắn reference snapshot và retention phù hợp |
| Bỏ qua các rule `SKIP` | Người dùng tưởng toàn bộ điều kiện đã kiểm tra | Ghi trace theo semantics fail-fast hoặc collect-all |
| Lưu raw payload và thông tin bí mật vào trace | Rủi ro rò rỉ dữ liệu và truy cập trái phép | Evidence tối thiểu, masking, encryption, RBAC |
| Chỉ lưu `PUBLISHED` khi gọi API ghi | Báo thành công dù sink thất bại | Ack/commit và trạng thái trung gian |
| Ghi audit và sink riêng mà không đối soát | Chênh lệch khi crash giữa hai thao tác | Transaction/outbox/idempotency/reconciliation |
| Dùng `HashMap` mutable toàn cục với `parallelStream()` | Race condition và giải thích bị gán nhầm bản ghi | Trace cục bộ bất biến rồi persist qua cơ chế an toàn |
| Dùng output ID từ timestamp ngẫu nhiên khi retry | Khó nhận ra bản ghi công bố trùng | Khóa output ổn định và version/revision có chủ đích |

Khi chạy song song bằng Java Stream API hoặc executor, nên tạo `Explanation` **riêng cho mỗi bản ghi** và tránh chia sẻ `ArrayList<RuleStep>` mutable giữa worker. Khi cần đo số lỗi, dùng collector hoặc metric thread-safe; dữ liệu giải thích có khóa logic rõ ràng và thao tác ghi có xác nhận.

## 11. Kiểm thử khả năng giải thích

Một pipeline giải thích được phải được kiểm tra cả **kết quả** lẫn **bằng chứng dẫn đến kết quả**:

1. **Phân loại đúng:** test đầu vào hợp lệ, thiếu trường, sai định dạng, ngoài phạm vi, không join được; `decision` và `reasonCode` chính xác.
2. **Đúng thứ tự rule:** khi một bản ghi cùng lúc sai nhiều điều kiện, trace thể hiện đúng rule được kiểm tra và các rule bị bỏ qua theo chính sách.
3. **Đúng phiên bản:** xử lý lại trên ruleset/snapshot khác phải giữ riêng hai explanation, không ghi đè quyết định lịch sử.
4. **Đúng lineage:** mỗi output có thể truy ngược các input đóng góp, kể cả sau join, group hoặc window; input bị loại/cách ly có thể tìm được lý do không đóng góp.
5. **Đúng trạng thái ghi:** giả lập sink thất bại hoặc timeout; bản ghi chưa ack không được ghi `PUBLISHED`.
6. **Retry và failover:** chạy lại cùng `inputRecordId` không tạo output trùng; các attempt được theo dõi riêng.
7. **Đúng quyền truy cập:** người không được phép xem tenant khác không đọc được payload, bằng chứng hay kết quả liên quan.
8. **Đúng khả năng khôi phục:** sau restart, audit và sink vẫn có thể đối chiếu dựa trên khóa idempotency, checkpoint và commit marker.

Một số *invariant* có thể kiểm tra tự động:

```text
decision == PUBLISHED  => outputRecordId != null && sinkAckExists
decision == QUARANTINED => quarantineRecordExists
decision == DISCARDED => reasonCode != null
failed rule => trace chứa ruleId, ruleVersion và evidenceCode
same input + same pinned versions + deterministic rules
    => same decision và cùng nội dung kết quả logic
```

Invariant cuối chỉ hợp lệ khi **mọi phụ thuộc** được cố định và phép tính có tính xác định. Nếu kết quả dựa vào đồng hồ hiện tại, random, dữ liệu tham chiếu sống hoặc thứ tự sự kiện không được kiểm soát, phải bổ sung những yếu tố đó vào hợp đồng giải thích.

## 12. Bài tập thực hành

**Bài tập A — Tìm nguyên nhân từ trace:** mở rộng ví dụ Java 17 để in riêng `RuleStep` của `sales/0/104`. Viết lời giải thích ngắn gọn gồm trạng thái, reason code, snapshot tham chiếu và các bước đã đạt trước khi thất bại. Không suy ra mã khách hàng nào tồn tại ngoài dữ liệu đã được phép xem.

**Bài tập B — Đổi quy tắc:** giả định đổi quy tắc tiền tệ từ `scale=2` thành `scale=3`. Thêm một sự kiện có giá trị `7.005`, chạy hai phiên bản và lưu hai explanation với version khác nhau. Giải thích vì sao kết quả thay đổi.

**Bài tập C — Kết quả tổng hợp:** dùng Java Collections và Stream API để nhóm 20 giao dịch theo `segment`, tính tổng `BigDecimal`. Thiết kế bảng `input_output_lineage` cho mỗi hàng tổng hợp; một đầu vào bị lọc phải có reason code và không được đưa vào tập input đóng góp.

**Bài tập D — Streaming với retry:** thiết kế chuỗi trạng thái `READ -> VALIDATED -> PUBLISH_PENDING -> PUBLISHED`. Khi sink timeout trước ack, ghi `UNKNOWN_COMMIT_STATE` và đối soát theo output key trước khi retry. Chỉ tạo quyết định công bố cuối sau khi xác minh thành công.

**Tự kiểm tra:** một câu trả lời “vì sao bản ghi này có kết quả X?” đạt yêu cầu khi truy ra được **đầu vào**, **quy tắc đã đánh giá**, **bằng chứng và thứ tự**, **phiên bản và dữ liệu tham chiếu**, **định danh kết quả**, cùng **xác nhận hành động cuối**. Thiết kế đó biến pipeline DATA_PROCESSING thành hệ thống có thể kiểm chứng và giải thích, kể cả khi chuẩn hóa, join, tổng hợp, xử lý bất đồng bộ hoặc chạy phân tán.

