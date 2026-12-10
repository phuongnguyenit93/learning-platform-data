# Phiên bản hóa quy tắc và truy vết thay đổi kết quả

Một quy tắc chất lượng dữ liệu có thể thay đổi khi yêu cầu nghiệp vụ thay đổi, khi cách tính chỉ số được sửa, hoặc khi pipeline phát hiện một lỗi triển khai. Nếu chỉ lưu kết quả “98% bản ghi hợp lệ” mà không lưu **phiên bản quy tắc, phiên bản dữ liệu và thời điểm đánh giá**, nhóm vận hành sẽ không thể biết chất lượng thực sự giảm hay chỉ là cách đánh giá đã đổi.

Bài học thuộc chương **Quy tắc chất lượng** của mô-đun **DATA_QUALITY**. Trong mô-đun này, chất lượng dữ liệu được đánh giá theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, kết hợp data profiling, kiểm tra nghiệp vụ bằng SQL/Java, phát hiện bất thường, cách ly bản ghi lỗi và giám sát pipeline. Trọng tâm ở đây là thiết kế **quy tắc có phiên bản** và **dấu vết đánh giá có thể tái lập**, để trả lời chính xác: *điều gì đã thay đổi, thay đổi ở đâu và ảnh hưởng đến quyết định phát hành dữ liệu như thế nào?*

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **định danh quy tắc**, **phiên bản logic**, **phiên bản triển khai**, **phiên bản bộ quy tắc** và **phiên bản chính sách ngưỡng**.
2. Xây dựng hợp đồng quy tắc có phạm vi, công thức, cách xử lý `NULL`, mức nghiêm trọng, chủ sở hữu và ngày hiệu lực.
3. Thiết kế dữ liệu audit liên kết **snapshot nguồn → lần đánh giá → quy tắc → kết quả → quyết định chất lượng**.
4. Dùng PostgreSQL so sánh hai phiên bản quy tắc trên **cùng một snapshot**, tách tác động thay đổi quy tắc khỏi thay đổi dữ liệu.
5. Minh họa logic đánh giá có phiên bản bằng Java 17+, cùng bộ kiểm tra các trường hợp biên.
6. Tổ chức quá trình thử nghiệm song song, phê duyệt, phát hành, chạy lại lịch sử và xử lý sự cố khi kết quả chất lượng thay đổi.

## 2. Vì sao phải phiên bản hóa quy tắc?

Giả sử bảng đơn hàng đã thanh toán có trường `amount_vnd`. Ban đầu hệ thống chấp nhận **số tiền bằng 0** để hỗ trợ một số khuyến mại. Về sau, chủ nghiệp vụ xác nhận rằng mọi dòng trong tập **đơn đã thanh toán** phải có số tiền dương:

| Quy tắc | Điều kiện bị coi là lỗi | Ý nghĩa |
|---|---|---|
| `PAID_AMOUNT_VALID` phiên bản `1.0.0` | `amount_vnd IS NULL OR amount_vnd < 0` | Số tiền bằng 0 được chấp nhận. |
| `PAID_AMOUNT_VALID` phiên bản `2.0.0` | `amount_vnd IS NULL OR amount_vnd <= 0` | Số tiền bằng 0 cũng bị từ chối. |

Nếu chạy hai quy tắc trên cùng 1.000 đơn gồm **990 số dương, 8 số bằng 0 và 2 số âm/thiếu**, kết quả là:

- Phiên bản `1.0.0`: **2/1.000 = 0,20%** dòng lỗi.
- Phiên bản `2.0.0`: **10/1.000 = 1,00%** dòng lỗi.
- Chênh lệch **8 dòng, tương ứng 0,80 điểm phần trăm**, hoàn toàn do **thay đổi quy tắc** khi đầu vào giữ nguyên.

Nếu chỉ so hai con số theo thời gian mà không biết phiên bản, đội vận hành có thể kết luận nhầm rằng hệ thống nguồn đột nhiên tạo thêm dữ liệu xấu. Cũng không nên âm thầm sửa ngược báo cáo lịch sử để xóa kết quả của phiên bản cũ.

**Nguyên tắc:** mỗi kết quả đánh giá phải trả lời được **quy tắc nào, phiên bản nào, dữ liệu nào, công cụ nào, thời điểm nào, phạm vi nào và ngưỡng quyết định nào** đã được sử dụng.

## 3. Những thành phần nào cần có phiên bản?

Không phải mọi thay đổi đều thuộc cùng một loại. Việc tách các thành phần giúp xác định nguyên nhân khi kết quả đổi.

| Thành phần | Định danh ví dụ | Khi nào thay đổi? | Ý nghĩa đối với so sánh |
|---|---|---|---|
| **Rule ID** | `PAID_AMOUNT_VALID` | Giữ ổn định khi câu hỏi nghiệp vụ vẫn là “tiền đơn PAID có hợp lệ không?” | Nối chuỗi lịch sử của cùng một phép kiểm tra. |
| **Rule version** | `1.0.0` → `2.0.0` | Logic `>= 0` thành `> 0`, thay miền giá trị, khóa hoặc tập dòng đủ điều kiện | Kết quả giữa các phiên bản có thể **không so trực tiếp**. |
| **Metric definition version** | `amount_invalid_rate/v1` | Đổi tử số, mẫu số, chuẩn hóa khoảng trắng, định nghĩa số dòng lỗi | Phải kiểm tra tính tương đương trước khi gộp tỷ lệ. |
| **Rule-set version** | `orders-rules-2026-12` | Thêm/bỏ quy tắc hoặc thay phiên bản của một quy tắc trong bộ dùng cho bảng/pipeline | Cho biết chính xác những rule đã chạy cùng nhau. |
| **Policy version** | `finance-gate-v3` | Đổi ngưỡng, mức `BLOCK/WARN`, phạm vi phát hành hoặc cách phê duyệt ngoại lệ | Có thể đổi quyết định dù số bản ghi lỗi giữ nguyên. |
| **Evaluator / code version** | commit SHA, image digest | Đổi code SQL/Java, chuẩn hóa đầu vào, sửa bug | Cho biết đoạn triển khai cụ thể đã tạo kết quả. |
| **Data snapshot ID** | `orders-2026-12-10-r1` | Dữ liệu nguồn, tập bản ghi hoặc một lần nạp bù thay đổi | Phải giữ cố định khi muốn đo riêng tác động của quy tắc. |
| **Reference data version** | `fx-rates-2026-12-10-v2` | Tỷ giá, từ điển trạng thái, danh mục khách hàng, khóa tham chiếu đổi | Có thể làm thay đổi tính chính xác/nhất quán dù rule không đổi. |

Không nhất thiết áp dụng Semantic Versioning cho mọi loại metadata. Nếu sử dụng dạng `MAJOR.MINOR.PATCH`, cần công bố quy ước, chẳng hạn: **MAJOR** thay đổi ý nghĩa hoặc phạm vi đánh giá; **MINOR** thêm phép đo mà không đổi định nghĩa cũ; **PATCH** sửa triển khai không chủ ý đổi hợp đồng. Dù quy ước thế nào, **mỗi lần chạy vẫn phải lưu chính xác bản build triển khai**.

Một bản vá code có thể làm thay đổi kết quả vì trước đó tồn tại bug. Khi ấy vẫn giữ bản ghi kết quả cũ để kiểm toán, ghi bản triển khai đã sửa, chạy lại có dấu `RESTATEMENT` nếu cần và mô tả chênh lệch. Không được giả vờ mọi kết quả trước đây đều được tạo bằng logic mới.

### 3.1. Khi nào nên tạo rule ID mới?

Giữ cùng `rule_id` khi vẫn kiểm tra cùng yêu cầu nghiệp vụ nhưng logic hoặc ngưỡng thay đổi. Tạo ID mới khi **đối tượng/ý nghĩa kiểm tra thực chất khác**, ví dụ tách:

- `ORDER_AMOUNT_NON_NEGATIVE`: số tiền đơn hàng có âm không?
- `PAYMENT_SETTLED_MATCH`: tiền đã thanh toán có khớp sổ thanh toán có thẩm quyền không?

Hai quy tắc này kiểm tra hai chiều khác nhau: **tính hợp lệ** và **độ chính xác/nhất quán đối soát**. Gộp cả hai trong một quy tắc khiến nguyên nhân lỗi và thời điểm thay đổi khó phân tích.

## 4. Thiết kế hợp đồng quy tắc bất biến

Trước khi triển khai bằng SQL/Java, cần thống nhất mô tả nghiệp vụ của quy tắc. Ví dụ cấu hình sau nằm trong bài học để minh họa; đây **không phải** metadata của bài:

```yaml
rule_id: PAID_AMOUNT_VALID
rule_version: "2.0.0"
dimension: validity
dataset: raw_paid_orders
grain: one_source_row_per_snapshot
scope:
  status: PAID
  snapshot_required: true
field: amount_vnd
unit: VND
predicate:
  valid_when: "amount_vnd IS NOT NULL AND amount_vnd > 0"
null_handling: invalid
metric:
  id: paid_amount_invalid_pct
  numerator: invalid_paid_order_rows
  denominator: eligible_paid_order_rows
  empty_denominator: UNKNOWN
owner: payments-data-owner
effective_from: "2026-12-10T00:00:00+07:00"
state: APPROVED
change_reason: "Đơn PAID phải có tiền dương"
implementation_ref: "git-commit-or-artifact-digest"
```

Bản hợp đồng cũng nên ghi **người đề nghị, người duyệt, thời điểm duyệt, bộ kiểm thử và liên kết yêu cầu nghiệp vụ**. Khi được phê duyệt, nội dung phiên bản đã công bố nên **bất biến**. Muốn sửa điều kiện, tạo phiên bản tiếp theo và ghi quan hệ `supersedes`; tránh sửa trực tiếp nội dung `2.0.0` trên hệ thống.

Không chạy chuỗi `valid_when` nhập từ nguồn không tin cậy như SQL động. Trong sản xuất nên ánh xạ `rule_id + version` tới code/SQL đã kiểm thử hoặc một DSL được kiểm soát; các tham số dữ liệu phải được truyền theo cách an toàn.

### 4.1. Ngưỡng không phải bản thân quy tắc

Quy tắc trả lời: **dòng nào vi phạm?** Chỉ số trả lời: **bao nhiêu dòng vi phạm trong tập nào?** Chính sách trả lời: **hành động nào được phép?**

Ví dụ chính sách báo cáo thanh toán yêu cầu `failed_rows = 0` và `BLOCK` nếu khác 0. Một dashboard thử nghiệm có thể hiển thị dữ liệu đã cách ly dòng lỗi trong phạm vi được duyệt, nhưng không vì thế làm thay đổi định nghĩa `PAID_AMOUNT_VALID v2`. Đổi `BLOCK` thành `WARN` là thay đổi **policy version**, cần được phê duyệt riêng; số dòng lỗi đo được vẫn giữ nguyên.

## 5. Dấu vết kết quả từ nguồn đến quyết định

Một lần đánh giá đầy đủ nên có đường truy vết:

```text
Snapshot dữ liệu bất biến ───────────┐
                                    ▼
Bộ rule + phiên bản ───────────► Evaluation run ◄── Build SQL/Java
                                    ▲
Reference snapshot / schema ────────┘
                                    │
                                    ▼
                           Kết quả từng rule
                      eligible, failed, UNKNOWN
                                    │
                                    ▼
                         Kết quả policy / gate
                          PASS / WARN / BLOCK
                                    │
                                    ▼
                  Báo cáo, quarantine, audit, replay
```

Thông tin tối thiểu:

| Thành phần | Trường nên lưu | Giúp trả lời |
|---|---|---|
| Snapshot nguồn | `snapshot_id`, hash/manifest, phạm vi thời gian, schema | Đầu vào có thật sự giống nhau không? |
| Run | `run_id`, `run_mode`, `evaluated_at`, pipeline build, rule-set version | Lần đánh giá nào tạo kết quả và dùng công cụ gì? |
| Rule result | `rule_id`, `rule_version`, `eligible_count`, `failed_count`, `metric_status` | Bao nhiêu dòng được đo, bao nhiêu lỗi? |
| Chi tiết vi phạm | `source_row_id`, `rule_id`, `reason_code`, mã tham chiếu run | Dòng nào đổi trạng thái và vì sao? |
| Gate result | policy version, ngưỡng, quyết định, phạm vi consumer | Vì sao cho phát hành hoặc chặn? |
| Phê duyệt/ngoại lệ | người duyệt, lý do, phạm vi, hạn hiệu lực | Ai chấp nhận rủi ro còn lại? |

Không đưa số tài khoản, email, nội dung giao dịch hoặc dữ liệu nhận dạng nhạy cảm vào nhãn metric/log phổ thông. Với chi tiết lỗi, dùng khóa vết có phân quyền, che trường nhạy cảm và đặt thời hạn lưu trữ phù hợp.

### 5.1. Tách ba mốc thời gian

- **`event_time`**: sự kiện nghiệp vụ thực sự xảy ra.
- **`effective_from`**: phiên bản quy tắc/chính sách bắt đầu áp dụng cho quy trình hoặc tập dữ liệu nào.
- **`evaluated_at`**: lúc hệ thống thực hiện phép đánh giá.

Ví dụ ngày 15/12 chạy lại dữ liệu ngày 01/12 bằng quy tắc mới `2.0.0`: `event_time` nằm trong quá khứ, `evaluated_at` ở ngày 15/12. Kết quả phải được ghi rõ là **đánh giá lại bằng phiên bản mới**, không được gán ngược làm kết quả chính thức ban đầu của ngày 01/12. Cũng cần ghi `published_at` nếu kết quả được công bố cho consumer.

## 6. Thực hành SQL: đo tác động thay đổi quy tắc trên cùng snapshot

Giả sử PostgreSQL 15+ có bảng nguồn bất biến cho mỗi snapshot:

```sql
-- Lược đồ minh họa, không yêu cầu tạo bảng nếu nguồn đã có.
CREATE TABLE raw_paid_orders (
    snapshot_id TEXT NOT NULL,
    source_row_id TEXT NOT NULL,
    status TEXT,
    amount_vnd NUMERIC(18, 2),
    PRIMARY KEY (snapshot_id, source_row_id)
);
```

Đối tượng quy tắc là **dòng có `status = 'PAID'` trong một snapshot**. Việc trạng thái bị thiếu/ngoài tập cho phép phải do quy tắc `STATUS_VALID` riêng đo; không coi việc bỏ qua các dòng không thuộc `PAID` là bằng chứng chúng hợp lệ.

### 6.1. Chạy song song v1 và v2 trên tập đầu vào cố định

Tham số `$1` là `snapshot_id` đã chốt:

```sql
WITH eligible AS (
    SELECT source_row_id, amount_vnd
    FROM raw_paid_orders
    WHERE snapshot_id = $1
      AND status = 'PAID'
),
row_comparison AS (
    SELECT
        source_row_id,
        (amount_vnd IS NULL OR amount_vnd < 0) AS bad_v1,
        (amount_vnd IS NULL OR amount_vnd <= 0) AS bad_v2
    FROM eligible
)
SELECT
    COUNT(*) AS eligible_rows,
    COUNT(*) FILTER (WHERE bad_v1) AS failed_v1,
    COUNT(*) FILTER (WHERE bad_v2) AS failed_v2,
    COUNT(*) FILTER (
        WHERE NOT bad_v1 AND bad_v2
    ) AS newly_failed_in_v2,
    COUNT(*) FILTER (
        WHERE bad_v1 AND NOT bad_v2
    ) AS newly_passed_in_v2,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE bad_v1)
        / NULLIF(COUNT(*), 0), 4
    ) AS failed_v1_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE bad_v2)
        / NULLIF(COUNT(*), 0), 4
    ) AS failed_v2_pct
FROM row_comparison;
```

Trong tình huống 1.000 dòng ở phần mở đầu, kết quả kỳ vọng:

| eligible_rows | failed_v1 | failed_v2 | newly_failed_in_v2 | newly_passed_in_v2 | failed_v1_pct | failed_v2_pct |
|---:|---:|---:|---:|---:|---:|---:|
| 1.000 | 2 | 10 | 8 | 0 | 0,2000 | 1,0000 |

Nếu `eligible_rows = 0`, tỷ lệ là `NULL`; phải ghi trạng thái **UNKNOWN/NOT_MEASURED** thay vì 0% lỗi. Nếu chênh lệch không đúng kỳ vọng, cần kiểm tra snapshot, tập lọc `PAID`, phiên bản SQL và đầu vào đã bị sửa hay chưa.

### 6.2. Truy ra những dòng đổi phân loại

```sql
WITH eligible AS (
    SELECT source_row_id, amount_vnd
    FROM raw_paid_orders
    WHERE snapshot_id = $1 AND status = 'PAID'
)
SELECT source_row_id, amount_vnd,
       'PASS' AS v1_result,
       'FAIL' AS v2_result
FROM eligible
WHERE amount_vnd = 0
ORDER BY source_row_id;
```

Trong trường hợp thay đổi duy nhất là `>= 0` sang `> 0`, đúng các dòng có tiền bằng 0 chuyển từ `PASS` sang `FAIL`. Với thay đổi phức tạp hơn (mở rộng khóa, JOIN reference, điều kiện ngày), cần lưu hoặc tính **tập khóa của từng loại chênh lệch**: `PASS→FAIL`, `FAIL→PASS` và `UNKNOWN`. Không suy luận nguyên nhân từ mỗi chênh lệch phần trăm.

### 6.3. Không gộp chỉ số khác mẫu số

Nếu v2 còn đổi tập đủ điều kiện (ví dụ chỉ kiểm tra đơn có trạng thái `SETTLED`), mẫu số cũng đổi. Khi đó chênh lệch tỷ lệ phản ánh **thay đổi phạm vi đo** lẫn thay đổi logic. Phải báo riêng:

- số dòng tồn tại ở **cả hai tập đủ điều kiện**;
- số dòng chỉ có trong tập cũ hoặc tập mới;
- số dòng chuyển `PASS/FAIL` trên **phần giao**;
- tỷ lệ theo mỗi mẫu số cùng giải thích vì sao khác nhau.

Không lấy trung bình phần trăm giữa các batch có số dòng khác nhau. Nếu cùng định nghĩa rule và các nhóm không giao nhau, tỷ lệ gộp bằng **`SUM(failed_count) / SUM(eligible_count) × 100`**.

## 7. Lưu run, kết quả và quyết định theo phiên bản

Một thiết kế lưu trữ đơn giản có thể dùng hai bảng sau. Lược đồ ví dụ chỉ biểu diễn phần cốt lõi; hệ thống thật có thể cần bảng danh mục rule, bảng violation và bảng quyết định gate riêng.

```sql
CREATE TABLE dq_evaluation_run (
    run_id TEXT PRIMARY KEY,
    data_snapshot_id TEXT NOT NULL,
    source_manifest_hash TEXT NOT NULL,
    rule_set_version TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    evaluator_build TEXT NOT NULL,
    pipeline_version TEXT NOT NULL,
    reference_snapshot_id TEXT,
    run_mode TEXT NOT NULL, -- ORIGINAL / SHADOW / REPLAY / RESTATEMENT
    evaluated_at TIMESTAMPTZ NOT NULL,
    run_status TEXT NOT NULL
);

CREATE TABLE dq_rule_result (
    run_id TEXT NOT NULL REFERENCES dq_evaluation_run(run_id),
    rule_id TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    eligible_count BIGINT,
    failed_count BIGINT,
    measurement_status TEXT NOT NULL,
    PRIMARY KEY (run_id, rule_id),
    CHECK (measurement_status IN ('MEASURED', 'UNKNOWN')),
    CHECK (
        (
            measurement_status = 'MEASURED'
            AND eligible_count > 0
            AND failed_count BETWEEN 0 AND eligible_count
        )
        OR (
            measurement_status = 'UNKNOWN'
            AND eligible_count IS NULL
            AND failed_count IS NULL
        )
    )
);
```

Tình huống không có dòng đủ điều kiện có thể lưu `eligible_count=0` ở bảng phụ để chẩn đoán, nhưng **`dq_rule_result` ở thiết kế này đánh dấu UNKNOWN** (hai cột count bằng `NULL`). Cần thống nhất một cách biểu diễn, không để nửa hệ thống coi 0 dòng là `PASS` còn nửa kia coi không đo được.

Muốn so kết quả của cùng quy tắc trên cùng đầu vào:

```sql
SELECT
    r.run_id,
    r.data_snapshot_id,
    r.rule_set_version,
    rr.rule_id,
    rr.rule_version,
    rr.eligible_count,
    rr.failed_count,
    CASE
      WHEN rr.measurement_status = 'MEASURED'
      THEN ROUND(
          100.0 * rr.failed_count / rr.eligible_count, 4
      )
      ELSE NULL
    END AS failure_pct,
    rr.measurement_status,
    r.evaluator_build,
    r.evaluated_at
FROM dq_evaluation_run AS r
JOIN dq_rule_result AS rr ON rr.run_id = r.run_id
WHERE r.data_snapshot_id = $1
  AND rr.rule_id = 'PAID_AMOUNT_VALID'
ORDER BY r.evaluated_at, rr.rule_version;
```

Để kết luận **“cùng dữ liệu”**, không chỉ dựa vào chuỗi `data_snapshot_id`: xác minh thêm hash/manifest, trạng thái bất biến của snapshot, phiên bản schema và các bảng tham chiếu. Nếu cùng dữ liệu và cùng rule nhưng kết quả khác nhau, kiểm tra `evaluator_build`, lỗi không tất định, thay đổi config, timezone, reference data hoặc bug trước khi khẳng định chất lượng biến động.

Trong thực tế, cần ràng buộc **bộ quy tắc đầy đủ**: mỗi run phải có kết quả cho mọi rule bắt buộc theo `rule_set_version`; một rule bị bỏ khỏi kết quả không được tự hiểu là `PASS`. Các bản ghi kết quả audit nên được ghi kiểu **append-only**, quản lý thay thế bằng `supersedes_run_id`/quan hệ liên kết thay vì ghi đè bản cũ.

## 8. Tách thay đổi do quy tắc khỏi thay đổi do dữ liệu

Xem hai snapshot dữ liệu `S0` và `S1`, hai phiên bản rule `R1` và `R2`. Chạy ma trận bốn lần trên cùng cách chuẩn hóa:

| | Rule R1 | Rule R2 |
|---|---|---|
| **Snapshot S0** | `E(S0,R1)` | `E(S0,R2)` |
| **Snapshot S1** | `E(S1,R1)` | `E(S1,R2)` |

Cách diễn giải:

- So **`E(S0,R1)` với `E(S0,R2)`**: tác động thay đổi quy tắc trên đầu vào S0.
- So **`E(S0,R2)` với `E(S1,R2)`**: thay đổi quan sát của dữ liệu theo cùng logic R2, với điều kiện hai cohort và thời gian có thể so sánh.
- So **`E(S1,R1)` với `E(S1,R2)`**: tác động thay đổi quy tắc trên dữ liệu mới.
- So chéo **`E(S0,R1)` với `E(S1,R2)`**: có **nhiều yếu tố đồng thời**, không được kết luận đó là toàn bộ “chất lượng giảm”.

Với chỉ số có mẫu số khác nhau, thay đổi rule có thể tương tác với thay đổi nguồn. Không mặc định rằng các chênh lệch phần trăm có thể cộng/trừ để phân chia nguyên nhân. Đối với tập khóa ổn định, việc so danh sách dòng đổi trạng thái thường đáng tin hơn chỉ xem giá trị trung bình.

### 8.1. Ví dụ minh họa tác động từng yếu tố

- Ngày A, snapshot `S0`: R1 báo **2/1.000 lỗi**, R2 báo **10/1.000 lỗi**. Chênh lệch **+8 dòng** đến từ đổi rule.
- Ngày B, snapshot `S1`: R2 báo **15/1.000 lỗi**, với cùng định nghĩa phạm vi và cohort. Chênh lệch **+5 dòng** so với `S0/R2` là thay đổi được quan sát ở dữ liệu mới, nhưng vẫn cần điều tra biến động hoạt động bình thường hay sự cố.
- Nếu chính sách `finance-gate-v1` yêu cầu **0 lỗi**, cả ba kết quả đều có thể là `BLOCK`. Đổi quyết định `BLOCK/WARN` là vấn đề **policy version**, không thể suy ra từ việc rule đổi alone.

Để xác nhận lỗi tại nguồn hay do pipeline, cần đối chiếu dữ liệu từ raw → staging → bảng đích, tra log, manifest, quarantined rows và các lần nạp lại. Phiên bản hóa **giúp giải thích được sự khác biệt**; nó không tự phát hiện nguyên nhân nghiệp vụ chính xác của mỗi lỗi.

## 9. Triển khai rule mới an toàn trong pipeline

Một quy trình thay đổi rõ ràng có thể gồm:

1. **Đề xuất:** ghi điều kiện cũ/mới, mục đích sử dụng, trường dữ liệu, mức hạt, rủi ro, chủ sở hữu và ví dụ đúng/sai.
2. **Thẩm định:** thống nhất cách xử lý `NULL`, số âm/0, bản ghi đến trễ, CDC đa phiên bản, phạm vi nguồn, ngưỡng và quyết định cho từng consumer.
3. **Kiểm thử:** có mẫu `PASS`, `FAIL`, `UNKNOWN`; thử boundary values, chuỗi rỗng, trùng khóa, thiếu reference, sai timezone, không có dữ liệu.
4. **Chạy song song (shadow/dual-run):** đóng băng snapshot và chạy cả rule cũ lẫn mới; phân tích danh sách khóa chuyển trạng thái, tỷ lệ và ảnh hưởng tài chính/vận hành.
5. **Phê duyệt và phát hành:** phê duyệt bởi chủ dữ liệu/nghiệp vụ, gán phiên bản, thời gian hiệu lực, rule-set/policy tương ứng; phát hành cùng build có thể kiểm chứng.
6. **Theo dõi sau chuyển đổi:** kiểm tra metric, tỷ lệ cách ly, kết quả gate và cảnh báo theo nhóm dữ liệu; liên kết incident với phiên bản.
7. **Khôi phục hoặc chạy lại:** khi bản mới có lỗi, chuyển consumer về bản đã duyệt theo quy trình; không xóa lịch sử run đã dùng bản lỗi, ghi rõ lý do và phạm vi ảnh hưởng.

**Shadow run** có thể tạo kết quả thử nghiệm cho cùng snapshot mà chưa ảnh hưởng sản phẩm; cần đánh dấu `run_mode = SHADOW` để dashboard hoặc hệ thống phát hành không lấy nhầm bản thử nghiệm. Nếu phải đánh giá lại lịch sử bằng bản mới, tạo một run mới kiểu `RESTATEMENT` và nêu rõ đây là báo cáo điều chỉnh, không âm thầm thay thế giá trị đã công bố.

### 9.1. Chế độ lỗi và cách xử lý

| Tình huống | Cách phản ứng |
|---|---|
| Thiếu phiên bản quy tắc bắt buộc hoặc build không xác định | Chặn/đánh dấu `UNKNOWN` theo chính sách; bổ sung bằng chứng cấu hình. |
| Snapshot nguồn bị thay thế nhưng giữ cùng ID | Báo vi phạm tính bất biến; dùng hash/manifest, tạo phiên bản snapshot mới và chạy lại. |
| Reference data thiếu hoặc đổi | Lưu reference version, cách ly/đối soát các dòng ảnh hưởng, không suy diễn `PASS`. |
| Kết quả `NULL` vì không có dòng đủ điều kiện | Báo `NOT_MEASURED/UNKNOWN`, kiểm tra kỳ vọng về dữ liệu và mẫu số. |
| Rule mới tăng mạnh tỷ lệ lỗi | So cùng snapshot R1/R2; tra danh sách `PASS→FAIL` và kiểm tra yêu cầu nghiệp vụ. |
| Rule và code giữ nguyên nhưng kết quả đổi trên snapshot giống nhau | Điều tra code không tất định, config, timezone, schema, truy vấn ngoài snapshot, môi trường và dữ liệu tham chiếu. |
| Một số bản ghi được cho phép dùng có ngoại lệ | Ghi phê duyệt, phạm vi, hạn hiệu lực, rủi ro còn lại và kết quả gate có điều kiện. |

## 10. Ví dụ Java 17+: đánh giá hai phiên bản rule

Đoạn code độc lập sau minh họa một cách ánh xạ rule version vào logic kiểm tra; giữ nguyên input và sinh danh sách `source_row_id` lỗi cho mỗi phiên bản. Dùng `BigDecimal` để tránh sai khác do số thực nhị phân khi xét tiền:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class PaidAmountRuleDemo {
    enum RuleVersion {
        V1("1.0.0"),
        V2("2.0.0");

        final String code;
        RuleVersion(String code) { this.code = code; }
    }

    record PaidOrder(String sourceRowId, BigDecimal amountVnd) {}
    record Result(String ruleId, String ruleVersion,
                  long checked, long failed, List<String> failedRowIds) {}

    static Result evaluate(List<PaidOrder> rows, RuleVersion version) {
        Objects.requireNonNull(rows);
        Objects.requireNonNull(version);

        List<String> failedIds = new ArrayList<>();

        for (PaidOrder row : rows) {
            if (row == null || row.sourceRowId() == null)
                throw new IllegalArgumentException("Missing source row ID");

            BigDecimal amount = row.amountVnd();
            boolean invalid = amount == null
                || amount.compareTo(BigDecimal.ZERO) < 0
                || (version == RuleVersion.V2
                    && amount.compareTo(BigDecimal.ZERO) == 0);

            if (invalid) failedIds.add(row.sourceRowId());
        }

        return new Result("PAID_AMOUNT_VALID", version.code,
                          rows.size(), failedIds.size(),
                          List.copyOf(failedIds));
    }

    public static void main(String[] args) {
        // Cùng một snapshot, chỉ đổi phiên bản quy tắc.
        List<PaidOrder> snapshot = List.of(
            new PaidOrder("r1", new BigDecimal("100.00")),
            new PaidOrder("r2", BigDecimal.ZERO),
            new PaidOrder("r3", null)
        );

        System.out.println(evaluate(snapshot, RuleVersion.V1));
        System.out.println(evaluate(snapshot, RuleVersion.V2));
    }
}
```

Kết quả cần hiểu: `r3` lỗi trong cả hai phiên bản; `r2` hợp lệ ở v1 nhưng lỗi ở v2; `r1` luôn hợp lệ. Vì vậy v1 có **1/3** dòng lỗi, v2 có **2/3** dòng lỗi. Nếu đổi đầu vào hoặc áp một bộ lọc khác giữa hai lần chạy, phép so sẽ mất ý nghĩa.

Hàm trên minh họa một rule đơn lẻ, **chưa thay thế** hệ thống rule engine sản xuất. Cần bổ sung snapshot ID/manifest, lưu run ID, kiểm tra khóa trùng, trạng thái đo `UNKNOWN` khi không có dữ liệu đủ điều kiện, chính sách ngưỡng và nguồn đối soát cho các chiều chính xác/nhất quán.

## 11. Bộ kiểm thử cần có khi thay phiên bản

| Trường hợp | v1 (`>= 0`) | v2 (`> 0`) | Kết luận |
|---|---|---|---|
| `amount_vnd = 100000` | PASS | PASS | Số tiền dương hợp lệ. |
| `amount_vnd = 0` | PASS | FAIL | Thay đổi hành vi được chủ nghiệp vụ yêu cầu. |
| `amount_vnd = -1` | FAIL | FAIL | Số âm luôn sai. |
| `amount_vnd = NULL` | FAIL | FAIL | Không được lặng lẽ bỏ qua giá trị thiếu. |
| Không có dòng `PAID` đủ điều kiện | UNKNOWN | UNKNOWN | Không tự báo tỷ lệ lỗi 0%. |
| Dòng `CANCELLED` nằm ngoài tập `raw_paid_orders` được xét | Không đo bằng rule này | Không đo bằng rule này | Cần rule riêng nếu nghiệp vụ yêu cầu. |

Ngoài ví dụ đơn hàng, việc thay quy tắc **duy nhất** phải thử khóa composite, chuẩn hóa chữ hoa/thường, CDC và nguồn đa hệ thống; thay quy tắc **kịp thời** phải thử múi giờ, watermark và backfill; thay quy tắc **chính xác** phải đóng băng nguồn tham chiếu và thời điểm chốt. Bộ kiểm thử nên được lưu cùng quy tắc và được chạy trước khi công bố phiên bản.

## 12. Bài thực hành

Bạn có snapshot `S-001` gồm **5.000** dòng `PAID`, trong đó **4.970** dòng tiền dương, **18** dòng tiền bằng 0 và **12** dòng tiền âm hoặc `NULL`. Đội dữ liệu đổi rule `PAID_AMOUNT_VALID` từ `v1: amount >= 0` thành `v2: amount > 0` (cả hai yêu cầu không `NULL`).

Ngày tiếp theo snapshot `S-002` cũng có 5.000 dòng thuộc cùng cohort và được đánh giá bằng `v2`, có **42** dòng vi phạm. Chính sách hiện hành yêu cầu **0 dòng lỗi** với dữ liệu phục vụ thanh toán.

Hãy trả lời:

1. Tỷ lệ lỗi của v1 và v2 trên **cùng snapshot S-001** là bao nhiêu? Bao nhiêu dòng đổi từ PASS sang FAIL?
2. Chênh lệch nào phản ánh tác động đổi rule; chênh lệch nào có thể phản ánh thay đổi dữ liệu khi giữ nguyên v2?
3. Nếu chỉ biết “tỷ lệ lỗi từ 0,24% tăng lên 0,84%” giữa hai ngày nhưng bỏ qua rule version, kết luận nào sẽ sai?
4. Cần lưu ít nhất sáu trường metadata nào để chứng minh kết quả có thể tái lập?
5. Nếu đội tài chính muốn tiếp tục sử dụng dữ liệu dù v2 có lỗi, phải xử lý thế nào để không che giấu rủi ro?

### Đáp án tham khảo

1. `S-001/R1`: `12/5.000 × 100 = 0,24%`. `S-001/R2`: `(12+18)/5.000 × 100 = 0,60%`. Có **18 dòng PASS→FAIL**, tương ứng **+0,36 điểm phần trăm**, do đổi rule trên cùng input.
2. `S-001/R1` so `S-001/R2` đo tác động rule. `S-001/R2` so `S-002/R2`: `42/5.000 × 100 = 0,84%`, tăng **12 dòng / 0,24 điểm phần trăm** khi cùng logic; muốn kết luận đây là sự cố phải kiểm tra nguồn, mùa vụ và tính tương đương của cohort.
3. Sai nếu kết luận **mọi phần tăng 0,60 điểm phần trăm đều do dữ liệu nguồn xấu đi**. Một phần của chênh lệch do phiên bản rule thay đổi.
4. Ví dụ: `snapshot_id`, hash/manifest, `run_id`, `rule_id`, `rule_version`, `rule_set_version`, `evaluator_build`, `reference_snapshot_id`, `evaluated_at`, `eligible_count`, `failed_count`, `policy_version` và kết quả gate.
5. **Không hạ số lỗi hay sửa lịch sử** để cho báo cáo thành PASS. Cần sửa/cách ly dòng lỗi và chạy lại, hoặc trình ngoại lệ đúng thẩm quyền nếu chính sách cho phép; ngoại lệ phải có phạm vi, thời hạn, người phê duyệt, phương án kiểm soát và rủi ro còn lại. Quy tắc bắt buộc về tài chính vẫn có thể không cho phép ngoại lệ.

## 13. Ghi nhớ

Phiên bản hóa quy tắc là cách **giữ nguyên ý nghĩa và bằng chứng** của mỗi lần đánh giá: một rule có ID ổn định, logic và phạm vi có phiên bản, triển khai và tham chiếu có dấu vết, snapshot được chốt, kết quả và quyết định gate được lưu bất biến. Khi chỉ số chất lượng thay đổi, hãy so **cùng dữ liệu với hai rule**, **cùng rule với hai tập dữ liệu**, rồi kiểm tra thêm phiên bản code, reference và policy. Nhờ đó nhóm vận hành phân biệt được thay đổi nghiệp vụ, lỗi triển khai và vấn đề dữ liệu thực tế, thay vì phản ứng với một con số thiếu ngữ cảnh.
