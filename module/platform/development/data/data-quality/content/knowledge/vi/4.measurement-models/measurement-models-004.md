# Biểu diễn kết quả đạt, không đạt và không đủ dữ liệu đánh giá

> **Chương:** Mô hình đo lường  
> **Module:** DATA_QUALITY  
> **Mục tiêu:** Thiết kế cách ghi nhận kết quả kiểm soát chất lượng dữ liệu theo ba trạng thái **đạt** (`PASS`), **không đạt** (`FAIL`) và **không đủ dữ liệu đánh giá** (`INSUFFICIENT_DATA`); phân biệt trạng thái ở cấp bản ghi, quy tắc, chỉ số và pipeline, đồng thời thực hành biểu diễn bằng SQL/Java.

## 1. Vấn đề: không có lỗi quan sát được chưa chắc là đạt

Một pipeline nhận dữ liệu đơn hàng và thực hiện ba kiểm tra:

- `order_id` phải có giá trị.
- `total_amount_minor` không được âm.
- `status = 'PAID'` phải khớp với trạng thái đã thu tiền ở hệ thống thanh toán, sau khi nguồn đối soát cập nhật đầy đủ.

Trong một lượt chạy, hệ thống không phát hiện mã đơn rỗng, không phát hiện số tiền âm, nhưng **không đọc được bảng thanh toán**. Có thể nói toàn bộ dữ liệu `PASS` hay không?

**Không.** Hai phép kiểm đầu có thể đạt; phép đối soát thứ ba **chưa đủ bằng chứng để kết luận**. Gắn nhãn `PASS` cho cả ba làm tỷ lệ chất lượng đẹp giả; gắn `FAIL` cho phép đối soát chưa chạy lại gây nhiễu vì chưa chứng minh được dữ liệu thanh toán sai.

Một tình huống khác: câu truy vấn `COUNT(*) WHERE invalid_condition` trả 0 vì **bảng dữ liệu trống**. Nếu pipeline lẽ ra phải nhận 10.000 đơn, `0` bản ghi sai tuyệt đối không chứng minh 10.000 bản ghi đã đúng. Mô hình đo lường cần ghi cả **kết quả**, **phạm vi và mẫu số**, **mức độ đủ bằng chứng** và **lý do**.

## 2. Ba trạng thái kết luận cốt lõi

| Trạng thái | Ý nghĩa | Điều kiện để kết luận | Ví dụ |
| --- | --- | --- | --- |
| **`PASS` — Đạt** | Có đủ bằng chứng để khẳng định yêu cầu **được đáp ứng** trong phạm vi và thời điểm đã chọn. | Quy tắc áp dụng; đầu vào cần thiết hiện diện và đáng tin; phép kiểm được thực thi thành công; không có vi phạm theo tiêu chí. | `total_amount_minor = 120000` đối với rule “không âm”, khi kiểu/đơn vị tiền đã được xác nhận. |
| **`FAIL` — Không đạt** | Có đủ bằng chứng xác nhận **vi phạm** quy tắc áp dụng. | Quy tắc và dữ liệu cần thiết đủ để chứng minh phản ví dụ hoặc chỉ số vượt ngưỡng. | `total_amount_minor = -100` trong bảng tổng tiền đơn không cho phép âm. |
| **`INSUFFICIENT_DATA` — Không đủ dữ liệu đánh giá** | Không đủ cơ sở để xác nhận đạt hoặc không đạt. | Thiếu tiền đề, nguồn tham chiếu, phạm vi quan sát, mốc thời gian hoặc mẫu số cần thiết. | Đơn `PAID` chưa thể đối soát vì watermark cổng thanh toán chưa bao phủ thời điểm giao dịch. |

Ba trạng thái là **kết quả suy luận của từng phép kiểm**, không đồng nhất với trạng thái nghiệp vụ của đơn hàng, trạng thái chạy job hay việc một cột có `NULL`.

**Hai nguyên tắc cần giữ:**

1. `PASS` là **kết luận có bằng chứng**, không phải nhãn mặc định khi không chạy được kiểm tra.
2. `FAIL` là **vi phạm đã chứng minh**, không phải nhãn cho mọi tình huống bất thường hoặc dữ liệu chưa kịp về.

### 2.1. Khi nào cần thêm `NOT_APPLICABLE`?

Ba kết luận trên vẫn chưa đủ để biểu diễn trường hợp một quy tắc **không áp dụng**. Ví dụ “khách hàng đã đăng ký phải có `customer_id`” không áp dụng cho đơn mua không cần tài khoản nếu chính sách cho phép.

Nên dùng trạng thái phụ **`NOT_APPLICABLE`** (*không thuộc phạm vi*) ở cấp phép kiểm. Đây là nhãn về **phạm vi áp dụng**, không phải loại kết quả chất lượng thứ tư:

| Tình huống | Kết luận của rule “khách đã đăng ký phải có mã khách” |
| --- | --- |
| `is_guest = false`, `customer_id = 'C001'` | `PASS` |
| `is_guest = false`, `customer_id = NULL` | `FAIL` |
| `is_guest = true`, `customer_id = NULL`, chính sách khách vãng lai đã được xác nhận | `NOT_APPLICABLE` |
| `is_guest = NULL`, chưa có phân loại khách từ nguồn chuẩn | `INSUFFICIENT_DATA` |

Nếu mô hình chỉ hỗ trợ ba trạng thái, vẫn nên lưu **cờ áp dụng** (`applicable = true/false/unknown`) tách khỏi `PASS/FAIL/INSUFFICIENT_DATA`, rồi chỉ tổng hợp kết quả của các dòng đủ điều kiện. Không được gộp ngầm `NOT_APPLICABLE` vào `PASS` vì điều đó làm phình mẫu số đạt.

Tương tự, trạng thái vận hành `CHECK_ERROR` (SQL lỗi, thiếu quyền truy cập, timeout của máy thực thi) hoặc `SKIPPED` (rule chủ động chưa chạy) nên được **ghi ở trường thực thi riêng**. Chúng thường khiến kết quả chất lượng tương ứng là `INSUFFICIENT_DATA` sau khi đã kiểm tra tác động, nhưng không thể thay thế mã lỗi kỹ thuật và cơ chế cảnh báo vận hành.

## 3. Tách bốn lớp thông tin trước khi tổng hợp

Một kết quả đo lường có ích cần trả lời bốn câu hỏi khác nhau:

| Lớp thông tin | Nội dung phải ghi | Ví dụ |
| --- | --- | --- |
| **Phạm vi** | Rule áp dụng cho tập nào, grain, khoảng thời gian, tenant/source, điều kiện loại trừ | Đơn đã đăng ký trong snapshot ngày 10/12; khách vãng lai được loại khỏi rule mã khách. |
| **Bằng chứng** | Dữ liệu đã đọc, độ mới/watermark, nguồn chuẩn, version dữ liệu, mẫu số | 998 bản ghi có phân loại khách; 2 bản ghi chưa được làm giàu. |
| **Kết luận** | `PASS`, `FAIL`, `INSUFFICIENT_DATA` hoặc `NOT_APPLICABLE` theo từng rule | Một bản ghi thiếu mã khách đã đăng ký là `FAIL`. |
| **Vận hành** | Job có chạy thành công không, retry, chủ sở hữu, hạn xác minh, cảnh báo | Luồng đối soát thanh toán timeout; cần chạy lại trước thời hạn báo cáo. |

Việc tách lớp ngăn hai nhầm lẫn: **kỹ thuật chạy thành công nhưng dữ liệu sai**, và **dữ liệu có thể đúng nhưng kiểm tra chưa đủ điều kiện kết luận**.

Ví dụ một bản ghi `customer_id = NULL` có thể:

- `FAIL` trong rule **đầy đủ** nếu hợp đồng xác nhận mã này bắt buộc cho đơn đã đăng ký.
- `NOT_APPLICABLE` trong rule mã khách đăng ký nếu đơn là khách vãng lai được miễn.
- `INSUFFICIENT_DATA` trong rule có điều kiện nếu cờ `is_guest` chưa được làm giàu.

Do đó, hãy lưu **một kết quả cho mỗi cặp bản ghi/quy tắc/lần đánh giá**, thay vì chỉ lưu một cờ `is_valid` chung cho mọi dữ liệu.

## 4. Ví dụ xuyên suốt: rule mã khách theo loại đơn

Giả sử dữ liệu nguồn là bảng `stg_orders`:

| Cột | Kiểu dự kiến | Ý nghĩa |
| --- | --- | --- |
| `order_id` | text | Mã đơn, bắt buộc trong một rule độc lập. |
| `is_guest` | boolean, có thể `NULL` khi đang làm giàu | `true`: khách vãng lai; `false`: khách đăng ký; `NULL`: chưa biết loại khách. |
| `customer_id` | text | Mã tài khoản khách hàng; bắt buộc nếu `is_guest = false`. |
| `ingested_at` | timestamptz | Thời điểm nhận bản ghi, dùng để theo dõi thời hạn làm giàu. |

**Rule `REGISTERED_CUSTOMER_ID_V1`:** nếu đơn được xác định là khách đã đăng ký, `customer_id` không được rỗng hoặc chỉ gồm khoảng trắng. Nếu `is_guest = true`, rule không áp dụng; nếu `is_guest` chưa có thì chưa thể xác định phạm vi.

Mẫu dữ liệu để tự tính:

| `order_id` | `is_guest` | `customer_id` | Kết quả của rule | Lý do |
| --- | --- | --- | --- | --- |
| O101 | `false` | C01 | `PASS` | Đúng đối tượng, đã có mã. |
| O102 | `false` | `NULL` | `FAIL` | Mã bắt buộc bị thiếu. |
| O103 | `true` | `NULL` | `NOT_APPLICABLE` | Khách vãng lai. |
| O104 | `NULL` | `NULL` | `INSUFFICIENT_DATA` | Chưa biết loại khách. |
| O105 | `false` | C05 | `PASS` | Đúng đối tượng, đã có mã. |
| O106 | `true` | C06 | `NOT_APPLICABLE` | Có hay không có mã cũng không làm rule này áp dụng. |
| O107 | `NULL` | C07 | `INSUFFICIENT_DATA` | Loại khách chưa xác định; chưa thể gán nhãn áp dụng. |
| O108 | `false` | Chuỗi rỗng | `FAIL` | Chuỗi rỗng không được coi là mã. |

Trong **tám** bản ghi trên, kết quả gồm 2 `PASS`, 2 `FAIL`, 2 `INSUFFICIENT_DATA` và 2 `NOT_APPLICABLE`.

Chú ý O107: vì `customer_id` có mặt, bản ghi có thể thỏa yêu cầu **nếu** nó là khách đăng ký, nhưng rule vẫn chưa xác định được mình có áp dụng hay không. Đây là một lựa chọn mô hình **bảo thủ và nhất quán**, giúp không giả định cờ phân loại. Nếu hợp đồng định nghĩa mục tiêu chỉ là “mọi đơn không vãng lai hoặc chưa phân loại mà có mã khách đều đạt”, cần viết một rule khác với phạm vi và logic khác.

Đồng thời, thiếu `is_guest` có thể được đánh dấu `FAIL` ở **một rule đầy đủ độc lập** sau khi quá hạn làm giàu. `FAIL` của rule SLA không tự chứng minh đơn là khách đăng ký hay khách vãng lai.

## 5. Cách thiết kế một phép kiểm ba trạng thái

Một rule có thể mô tả bởi bộ thành phần:

| Thành phần | Câu hỏi | Giá trị minh họa |
| --- | --- | --- |
| `rule_id`, `rule_version` | Kiểm tra nào, định nghĩa nào? | `REGISTERED_CUSTOMER_ID`, `1.0` |
| `scope` | Rule áp dụng khi nào? | `is_guest IS FALSE` |
| `required_evidence` | Cần biết gì để xác định phạm vi và kết quả? | `is_guest` và `customer_id` trong snapshot đang xét |
| `predicate` | Điều kiện đạt khi đã đủ bằng chứng? | `NULLIF(BTRIM(customer_id), '') IS NOT NULL` |
| `evaluation_time` | Đánh giá tại thời điểm nào? | Thời điểm đóng batch có thể tái lập |
| `outcome_policy` | Thiếu bằng chứng, ngoại lệ hay vi phạm được xử lý ra sao? | Đợi làm giàu; ghi `INSUFFICIENT_DATA` nếu chưa xác định `is_guest` |
| `owner` và `action` | Ai sửa hoặc xác minh? | Nhóm dữ liệu khách hàng, theo lịch làm giàu |

Quy trình ra kết luận cho **một rule**:

```mermaid
flowchart TD
    A["Nhận bản ghi, rule và mốc đánh giá"] --> B{"Xác định được phạm vi áp dụng?"}
    B -->|Chắc chắn không áp dụng| C["NOT_APPLICABLE"]
    B -->|Thiếu tiền đề| D["INSUFFICIENT_DATA"]
    B -->|Áp dụng| E{"Đủ bằng chứng để kiểm điều kiện?"}
    E -->|Không| D
    E -->|Có| F{"Điều kiện đạt?"}
    F -->|Có| G["PASS"]
    F -->|Không| H["FAIL"]
    D --> I["Ghi reason, owner, recheck_at"]
```

**Thứ tự là có chủ đích:** trước tiên làm rõ rule **có áp dụng không**, sau đó mới kiểm **đủ bằng chứng không**, cuối cùng mới kết luận **đúng hay sai**. Một rule khác, chẳng hạn `order_id` bắt buộc, được chạy riêng và vẫn có thể trả `FAIL` trên cùng bản ghi.

### 5.1. `NULL` không mặc nhiên là `INSUFFICIENT_DATA`

Hãy phân biệt hai rule cùng đọc `total_amount_minor`:

| Rule | Giá trị `total_amount_minor = NULL` | Lý do |
| --- | --- | --- |
| `AMOUNT_REQUIRED`: số tiền **phải có** | **`FAIL`** | Thiếu trường chính là điều kiện vi phạm đã biết. |
| `AMOUNT_NON_NEGATIVE`: số tiền đã có **phải không âm** | **`INSUFFICIENT_DATA`** | Chưa có số để quyết định có âm hay không. |
| `AMOUNT_NON_NEGATIVE`: số tiền = `0` | **`PASS`** | 0 không âm, nếu rule không cấm giá trị 0. |
| `AMOUNT_NON_NEGATIVE`: số tiền = `-1` | **`FAIL`** | Có phản ví dụ xác nhận. |

Một bản ghi có thể đồng thời `FAIL` ở `AMOUNT_REQUIRED` và `INSUFFICIENT_DATA` ở `AMOUNT_NON_NEGATIVE`. Điều này chính xác hơn cách gộp “hễ `NULL` là lỗi tất cả” hoặc “`NULL` nào cũng chờ”.

### 5.2. SQL ba giá trị logic không tự tạo ra kết quả ba trạng thái

SQL hỗ trợ các giá trị logic `TRUE`, `FALSE`, `UNKNOWN` khi so sánh với `NULL`. Nhưng kết quả `UNKNOWN` của biểu thức SQL **không đồng nhất về nghiệp vụ** với `INSUFFICIENT_DATA`.

```sql
-- Khi total_amount_minor IS NULL:
SELECT total_amount_minor >= 0 AS non_negative
FROM stg_orders;
-- Biểu thức có thể trả NULL (SQL UNKNOWN).

-- Đếm vi phạm bằng điều kiện này sẽ bỏ qua dòng NULL:
SELECT COUNT(*)
FROM stg_orders
WHERE total_amount_minor < 0;
```

Lệnh `WHERE` chỉ giữ những dòng có điều kiện là `TRUE`; `FALSE` và `UNKNOWN` đều bị loại. Vì vậy, `COUNT(*) WHERE amount < 0 = 0` có thể chỉ chứng minh **không có giá trị âm trong các giá trị đủ để so sánh**, chưa chứng minh tất cả dòng đều hợp lệ hay đủ dữ liệu.

Để biểu diễn kết quả có thể kiểm toán, cần **`CASE` tường minh theo định nghĩa rule**, lưu mã kết quả và lý do riêng.

## 6. Thực hành SQL PostgreSQL: trả kết quả rõ ràng

Những ví dụ dưới đây sử dụng **PostgreSQL** và bảng `stg_orders` theo cấu trúc đã nêu. Khi chạy ở hệ thống khác, cần điều chỉnh hàm xử lý chuỗi, timestamp và cách truyền tham số theo engine.

### 6.1. Phân loại từng bản ghi theo một rule

```sql
SELECT
    order_id,
    is_guest,
    customer_id,
    CASE
        WHEN is_guest IS TRUE THEN 'NOT_APPLICABLE'
        WHEN is_guest IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN NULLIF(BTRIM(customer_id), '') IS NULL THEN 'FAIL'
        ELSE 'PASS'
    END AS assessment,
    CASE
        WHEN is_guest IS TRUE THEN 'GUEST_EXEMPT'
        WHEN is_guest IS NULL THEN 'GUEST_CLASSIFICATION_MISSING'
        WHEN NULLIF(BTRIM(customer_id), '') IS NULL
            THEN 'REGISTERED_CUSTOMER_ID_MISSING'
        ELSE 'REGISTERED_CUSTOMER_ID_PRESENT'
    END AS reason_code
FROM stg_orders;
```

Trong mẫu này, `BTRIM` chuẩn hóa chuỗi chỉ gồm khoảng trắng thành chuỗi rỗng; có thể cần thêm chuẩn hóa mã theo **hợp đồng dữ liệu**. Không tự chuyển chữ hoa/thường nếu mã khách phân biệt chữ hoa/thường.

Đây là một **rule có điều kiện**. Nó không kiểm tra khóa `order_id`, thời hạn làm giàu, `currency_code` hoặc tính duy nhất. Những quy tắc khác cần chạy độc lập, mỗi rule có trạng thái và lý do riêng.

### 6.2. Đếm đầy đủ các trạng thái và mẫu số

```sql
WITH evaluated AS (
    SELECT CASE
        WHEN is_guest IS TRUE THEN 'NOT_APPLICABLE'
        WHEN is_guest IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN NULLIF(BTRIM(customer_id), '') IS NULL THEN 'FAIL'
        ELSE 'PASS'
    END AS result_code
    FROM stg_orders
),
counts AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (WHERE result_code = 'PASS') AS pass_rows,
        COUNT(*) FILTER (WHERE result_code = 'FAIL') AS fail_rows,
        COUNT(*) FILTER (
            WHERE result_code = 'INSUFFICIENT_DATA'
        ) AS insufficient_rows,
        COUNT(*) FILTER (
            WHERE result_code = 'NOT_APPLICABLE'
        ) AS not_applicable_rows
    FROM evaluated
)
SELECT
    total_rows,
    pass_rows, fail_rows, insufficient_rows, not_applicable_rows,
    pass_rows + fail_rows + insufficient_rows AS candidate_rows,
    pass_rows + fail_rows AS decided_rows,
    ROUND(
        100.0 * (pass_rows + fail_rows) /
        NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 2
    ) AS decision_coverage_pct,
    ROUND(
        100.0 * fail_rows /
        NULLIF(pass_rows + fail_rows + insufficient_rows, 0), 2
    ) AS confirmed_fail_lower_bound_pct,
    CASE
        WHEN total_rows = 0 THEN 'INSUFFICIENT_DATA'
        WHEN pass_rows + fail_rows + insufficient_rows = 0
            THEN 'NOT_APPLICABLE'
        WHEN fail_rows > 0 THEN 'FAIL'
        WHEN insufficient_rows > 0 THEN 'INSUFFICIENT_DATA'
        ELSE 'PASS'
    END AS zero_tolerance_rule_status
FROM counts;
```

Đoạn trên chọn **chính sách không dung sai lỗi** (*zero tolerance*) ở cấp tập dữ liệu: chỉ cần một vi phạm đã xác nhận thì `FAIL`; nếu không có vi phạm nhưng còn bản ghi chưa thể đánh giá thì `INSUFFICIENT_DATA`; chỉ khi tất cả bản ghi có thể áp dụng đã được kết luận đạt mới trả `PASS`.

Khi tất cả dòng là khách vãng lai, kết quả của **riêng rule mã khách đăng ký** là `NOT_APPLICABLE`. Khi bảng hoàn toàn rỗng, kết quả là `INSUFFICIENT_DATA` với lý do `NO_ROWS_TO_EVALUATE`, trừ khi có bằng chứng nghiệp vụ riêng xác nhận **tập dữ liệu trống là kỳ vọng**. Dù vậy, việc bảng rỗng vẫn nên có một phép kiểm completeness/freshness độc lập.

Với tám bản ghi ví dụ:

| Chỉ số | Kết quả |
| --- | ---: |
| `total_rows` | 8 |
| `pass_rows` | 2 |
| `fail_rows` | 2 |
| `insufficient_rows` | 2 |
| `not_applicable_rows` | 2 |
| `candidate_rows` | 6 |
| `decided_rows` | 4 |
| `decision_coverage_pct` | 66,67% |
| `confirmed_fail_lower_bound_pct` | 33,33% |
| `zero_tolerance_rule_status` | `FAIL` |

**Không được nói “50% đạt” chỉ vì `2 / 4` dòng có kết luận cuối cùng là đạt.** Đây là tỷ lệ đạt **trong phần đã quyết định**, còn 2 dòng chưa quyết định vẫn phải được báo cáo. Cũng không thể lấy `2 / 8` rồi gọi 25% là tỷ lệ đạt trong nhóm **khách đã đăng ký** vì 2 dòng khách vãng lai đã được loại khỏi phạm vi.

### 6.3. Kiểm completeness và validity độc lập

```sql
SELECT
    order_id,
    CASE
        WHEN total_amount_minor IS NULL THEN 'FAIL'
        ELSE 'PASS'
    END AS amount_required_result,
    CASE
        WHEN total_amount_minor IS NULL THEN 'INSUFFICIENT_DATA'
        WHEN total_amount_minor < 0 THEN 'FAIL'
        ELSE 'PASS'
    END AS amount_non_negative_result
FROM stg_orders;
```

Sự khác nhau giữa hai cột kết quả cho thấy **trạng thái không nằm sẵn trong giá trị đầu vào**; nó phụ thuộc định nghĩa và bằng chứng yêu cầu của từng rule.

### 6.4. Không nhận được dữ liệu là một phép đo riêng

Lỗi phổ biến khi giám sát pipeline:

```sql
-- Kết quả bằng 0 không chứng minh tập dữ liệu đầy đủ:
SELECT COUNT(*) AS invalid_rows
FROM stg_orders
WHERE total_amount_minor < 0;
```

Phải kết hợp với kiểm số lượng, lịch cấp dữ liệu, watermark nguồn và trạng thái ingest. Ví dụ một batch hợp đồng dự kiến có dữ liệu:

```sql
SELECT
    COUNT(*) AS observed_rows,
    MAX(ingested_at) AS latest_ingested_at,
    CASE
        WHEN COUNT(*) = 0 THEN 'INSUFFICIENT_DATA'
        ELSE 'DATA_PRESENT'
    END AS observation_status
FROM stg_orders;
```

`DATA_PRESENT` ở truy vấn trên **chưa phải `PASS` về độ mới**. Cần thêm lịch chạy được kỳ vọng, watermark nguồn, độ trễ cho phép và mốc so sánh. Với nguồn có những ngày hợp lệ không phát sinh bản ghi, `COUNT(*) = 0` có thể phù hợp; phải dùng **ngữ cảnh nguồn** để phân biệt `NOT_APPLICABLE`, `PASS` với `INSUFFICIENT_DATA` hoặc `FAIL` về SLA cấp dữ liệu.

## 7. Thiết kế chỉ số khi còn dữ liệu chưa thể kết luận

Giả sử một rule đã xác định tập cần xem xét gồm:

- `P`: số bản ghi `PASS`.
- `F`: số bản ghi `FAIL`.
- `U`: số bản ghi `INSUFFICIENT_DATA`.
- `A`: số bản ghi `NOT_APPLICABLE`.

Đối với cách phân loại đầy đủ một dòng chỉ vào một trạng thái, tổng số dòng đầu vào là `T = P + F + U + A`. Đặt `N = P + F + U` là **tập ứng viên chưa bị loại khỏi phạm vi**, và `D = P + F` là số bản ghi **đã có kết luận**. Nếu `N = 0`, không thể tính các tỷ lệ dùng `N` làm mẫu số.

| Chỉ số | Công thức khi mẫu số hợp lệ | Cách dùng |
| --- | --- | --- |
| **Độ bao phủ quyết định** | `D / N` | Có bao nhiêu bản ghi ứng viên được phân loại dứt điểm? |
| **Tỷ lệ chưa đủ dữ liệu** | `U / N` | Phần chưa đủ cơ sở cần theo dõi, điều tra và đánh giá lại. |
| **Tỷ lệ lỗi đã xác nhận trên ứng viên** | `F / N` | Cận dưới bảo thủ của tỷ lệ lỗi, nếu các trường hợp `U` chưa xác định. |
| **Tỷ lệ lỗi trong phần đã kết luận** | `F / D` | Chỉ phản ánh dữ liệu có đủ bằng chứng; không đại diện chắc chắn cho toàn bộ ứng viên. |
| **Tỷ lệ không áp dụng trên toàn bộ đầu vào** | `A / T` | Giúp thấy quy tắc đang bao phủ bao nhiêu phần dữ liệu thực tế. |

Với dữ liệu ứng viên chưa kết luận, tỷ lệ lỗi cuối cùng có thể nằm trong khoảng **bảo thủ**:

```text
lower_bound = F / N
upper_bound = (F + U) / N
```

Khoảng này giả định mỗi trường hợp chưa xác định có thể trở thành đạt, không đạt hoặc không áp dụng; khi đó nó là một khoảng **bao hàm các khả năng hợp lý**, không phải khoảng tin cậy thống kê. Không được coi các bản ghi chưa rõ là lỗi thật chỉ để tính cận trên, cũng không coi chúng là đạt để tính cận dưới.

**Ví dụ:** trong 1.000 bản ghi ứng viên, `P = 970`, `F = 8`, `U = 22`. Tỷ lệ lỗi có thể nằm trong khoảng `0,8%–3,0%`. Báo “0,8% lỗi” mà không nêu 22 trường hợp chưa kết luận có thể khiến người dùng nghĩ ngưỡng chất lượng 1% đã được đáp ứng chắc chắn.

### 7.1. Ra quyết định theo ngưỡng, không chỉ đếm lỗi

Giả sử mục tiêu của phép đo là **tỷ lệ lỗi cuối cùng không quá 1%** và yêu cầu **độ bao phủ quyết định ít nhất 99%**. Với các giá trị `P/F/U` nói trên, có ba trường hợp:

| Kịch bản | `P` | `F` | `U` | Khoảng lỗi bảo thủ | Độ bao phủ | Kết luận |
| --- | ---: | ---: | ---: | --- | ---: | --- |
| A | 970 | 8 | 22 | 0,8%–3,0% | 97,8% | **`INSUFFICIENT_DATA`**: có thể vượt ngưỡng, chưa đủ coverage. |
| B | 966 | 12 | 22 | 1,2%–3,4% | 97,8% | **`FAIL`**: ngay cận dưới đã vượt ngưỡng. |
| C | 995 | 2 | 3 | 0,2%–0,5% | 99,7% | **`PASS` ở cấp mục tiêu tỷ lệ**: ngay cận trên cũng không vượt ngưỡng và coverage đạt. |

Ở kịch bản C, vẫn tồn tại **ba dòng `INSUFFICIENT_DATA`** ở cấp bản ghi. `PASS` ở đây có nghĩa **mục tiêu tỷ lệ lỗi của tập dữ liệu chắc chắn được thỏa**, không có nghĩa mọi bản ghi riêng lẻ đều đã kết luận đạt. Nếu hợp đồng còn yêu cầu **100% bản ghi quan trọng phải có kết luận**, thì kịch bản C **chưa đạt điều kiện đủ bằng chứng** cho hợp đồng đó. Mỗi mục tiêu cần quy tắc kết luận riêng.

Một thuật toán bảo thủ:

```text
if N == 0:
    result = INSUFFICIENT_DATA  # Hoặc NOT_APPLICABLE nếu có bằng chứng ngoài phạm vi
elif F / N > max_error_rate:
    result = FAIL
elif (F + U) / N <= max_error_rate
     and (P + F) / N >= min_decision_coverage:
    result = PASS
else:
    result = INSUFFICIENT_DATA
```

Nên ghi riêng **ngưỡng**, **phiên bản chính sách**, **mẫu số**, **cận dưới/cận trên** và **số lượng chưa đủ dữ liệu** trong cùng kết quả đo. Nếu chỉ lưu một cờ `quality_passed`, người điều tra không biết chỉ số đã đạt vì dữ liệu thực sự tốt hay vì nhóm chưa đánh giá đã bị bỏ khỏi tính toán.

### 7.2. Những trường hợp phải xử lý mẫu số đặc biệt

- **Không có bản ghi đầu vào (`T = 0`):** phải xác minh nguồn có dự kiến phát sinh dữ liệu hay không; không mặc định 0% lỗi là 100% chất lượng.
- **Tất cả đều không áp dụng (`A = T`, `T > 0`):** rule cụ thể là `NOT_APPLICABLE`, không phải `PASS`. Vẫn có thể có các rule khác áp dụng cho tập này.
- **Không có bản ghi đã quyết định (`D = 0`, `U > 0`):** `F / D` không xác định; không thay `NULL` bằng 0 để báo 0% lỗi.
- **Thiếu cả batch ngoài tập đã nạp:** `T` của bảng quan sát không chứa những dòng chưa đến; mọi tỷ lệ ở trên có thể quá lạc quan. Cần chỉ số completeness/freshness ở cấp luồng và so với watermark/kỳ vọng nguồn.
- **Mẫu lấy ngẫu nhiên hoặc lấy mẫu tiện lợi:** các tỷ lệ chỉ phản ánh phạm vi mẫu; muốn suy rộng đến toàn bộ tập cần thiết kế lấy mẫu và diễn giải độ bất định thống kê phù hợp.

## 8. Tổng hợp từ bản ghi lên rule, dataset và pipeline

Kết luận ở một cấp **không tự động** trở thành kết luận ở cấp tiếp theo. Chẳng hạn, một bản ghi có thể `FAIL` rule uniqueness nhưng `PASS` rule validity của số tiền. Pipeline có thể chạy thành công trong khi một rule chất lượng quan trọng `FAIL`.

```mermaid
flowchart LR
    A["Kết quả bản ghi × rule"] --> B["Số liệu rule theo batch"]
    B --> C["Trạng thái mục tiêu / ngưỡng"]
    C --> D["Kết quả dataset theo chính sách"]
    D --> E["Quyết định phát hành / cảnh báo pipeline"]
    F["Run status, watermark, completeness"] --> D
    F --> E
```

Ví dụ chính sách tổng hợp **rule bắt buộc và ngưỡng không dung sai**:

| Các kết quả rule bắt buộc | Trạng thái tổng hợp | Lý do |
| --- | --- | --- |
| Tất cả `PASS` | `PASS` | Đủ bằng chứng cho mọi yêu cầu bắt buộc. |
| Có ít nhất một `FAIL` | `FAIL` | Đã có vi phạm được xác nhận, dù các rule khác chưa đủ dữ liệu. |
| Không có `FAIL`, có `INSUFFICIENT_DATA` | `INSUFFICIENT_DATA` | Chưa thể xác nhận toàn bộ yêu cầu đều đạt. |
| Có `NOT_APPLICABLE` và các rule còn lại `PASS` | `PASS` nếu những rule không áp dụng được loại đúng theo chính sách | Không coi `NOT_APPLICABLE` là một lần kiểm đạt. |
| Tất cả rule đều `NOT_APPLICABLE` | Cần trạng thái phạm vi riêng | Không có rule nào chứng minh chất lượng phần dữ liệu này. |
| Một rule chưa chạy vì job lỗi | Kết quả chất lượng liên quan là `INSUFFICIENT_DATA`; ghi `CHECK_ERROR` cho thực thi | Không biến lỗi chạy test thành bằng chứng dữ liệu sai. |

Chính sách thực tế có thể phân cấp **critical/warning**, có tỷ lệ lỗi cho phép và cơ chế ghi nhận ngoại lệ. Ví dụ một rule `WARNING` `FAIL` có thể cho phép phát hành với cảnh báo, còn rule khóa nghiệp vụ `CRITICAL` `FAIL` sẽ chặn. Vì vậy nên lưu **`quality_result`** tách khỏi **`release_decision`**: dữ liệu vẫn có thể `FAIL` về một tiêu chí dù quyết định phát hành theo chính sách là `ALLOW_WITH_WARNING`.

### 8.1. Tránh che mất nhiều vi phạm trên cùng bản ghi

Khi đánh giá độc lập:

- `AMOUNT_REQUIRED = FAIL` vì số tiền rỗng.
- `AMOUNT_NON_NEGATIVE = INSUFFICIENT_DATA` vì thiếu số để so sánh.
- `ORDER_ID_REQUIRED = PASS` vì có mã đơn.

Không nên lưu duy nhất `overall_status = FAIL` rồi xóa kết quả phụ. Có thể tổng hợp `overall_status = FAIL` cho điều phối, nhưng cần giữ đầy đủ **phát hiện theo rule**, bằng chứng, phân loại nguyên nhân và các rule còn thiếu.

## 9. Java 17: mô hình hóa kết quả có kiểu rõ ràng

Trong Java, nên dùng `enum` cho trạng thái và `record` cho kết quả đánh giá để tránh truyền quanh các chuỗi `"ok"`, `"error"`, `"unknown"` không thống nhất.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class OrderQualityRules {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record OrderRow(
        String orderId,
        Boolean isGuest,
        String customerId,
        Long totalAmountMinor
    ) {}

    public record Evaluation(
        String ruleId,
        String ruleVersion,
        String recordKey,
        Outcome outcome,
        String reasonCode,
        Instant evaluatedAt
    ) {}

    public static List<Evaluation> evaluate(
        OrderRow row, Instant evaluationTime
    ) {
        Objects.requireNonNull(row, "row");
        Objects.requireNonNull(evaluationTime, "evaluationTime");
        List<Evaluation> results = new ArrayList<>();

        String key = row.orderId(); // Có thể null; log cần ID ingest độc lập.

        results.add(new Evaluation(
            "ORDER_ID_REQUIRED", "1.0", key,
            isBlank(key) ? Outcome.FAIL : Outcome.PASS,
            isBlank(key) ? "ORDER_ID_MISSING" : "ORDER_ID_PRESENT",
            evaluationTime
        ));

        Outcome customerOutcome;
        String customerReason;
        if (Boolean.TRUE.equals(row.isGuest())) {
            customerOutcome = Outcome.NOT_APPLICABLE;
            customerReason = "GUEST_EXEMPT";
        } else if (row.isGuest() == null) {
            customerOutcome = Outcome.INSUFFICIENT_DATA;
            customerReason = "GUEST_CLASSIFICATION_MISSING";
        } else if (isBlank(row.customerId())) {
            customerOutcome = Outcome.FAIL;
            customerReason = "REGISTERED_CUSTOMER_ID_MISSING";
        } else {
            customerOutcome = Outcome.PASS;
            customerReason = "REGISTERED_CUSTOMER_ID_PRESENT";
        }
        results.add(new Evaluation(
            "REGISTERED_CUSTOMER_ID", "1.0", key,
            customerOutcome, customerReason, evaluationTime
        ));

        Outcome requiredAmount = row.totalAmountMinor() == null
            ? Outcome.FAIL : Outcome.PASS;
        results.add(new Evaluation(
            "AMOUNT_REQUIRED", "1.0", key, requiredAmount,
            requiredAmount == Outcome.FAIL
                ? "AMOUNT_MISSING" : "AMOUNT_PRESENT",
            evaluationTime
        ));

        Outcome nonNegative = row.totalAmountMinor() == null
            ? Outcome.INSUFFICIENT_DATA
            : row.totalAmountMinor() < 0
                ? Outcome.FAIL : Outcome.PASS;
        results.add(new Evaluation(
            "AMOUNT_NON_NEGATIVE", "1.0", key, nonNegative,
            nonNegative == Outcome.INSUFFICIENT_DATA
                ? "AMOUNT_NOT_AVAILABLE"
                : nonNegative == Outcome.FAIL
                    ? "AMOUNT_NEGATIVE" : "AMOUNT_NON_NEGATIVE",
            evaluationTime
        ));
        return List.copyOf(results);
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }
}
```

Đoạn mã chỉ minh họa **đánh giá theo bản ghi**. Trong ứng dụng thực tế cần một `record_key` kỹ thuật được cấp tại điểm ingest để truy vết cả dòng thiếu `order_id`, tránh dùng `null` làm khóa log. Kiểm trùng khóa, freshness, tính nhất quán liên bảng và đối soát accuracy còn cần xử lý tập dữ liệu hoặc dịch vụ tham chiếu.

Với kết quả trong `List<Evaluation>`, có thể tổng hợp ở cấp rule theo lô bằng cách nhóm `ruleId + ruleVersion + runId`, đếm từng `Outcome`, sau đó áp chính sách ngưỡng. Không dùng câu lệnh “chỉ cần không thấy `FAIL` thì `PASS`” vì sẽ đánh rơi `INSUFFICIENT_DATA`.

### 9.1. Mô hình lưu kết quả giúp tái lập đánh giá

Một bản ghi kết quả minh họa:

```yaml
run_id: "dq-20261210-1000"
dataset: "sales.orders_snapshot"
dataset_version: "snapshot-20261210-0955"
rule_id: "REGISTERED_CUSTOMER_ID"
rule_version: "1.0"
record_key: "O104"
outcome: "INSUFFICIENT_DATA"
reason_code: "GUEST_CLASSIFICATION_MISSING"
execution_status: "SUCCEEDED"
evaluated_at: "2026-12-10T10:00:00+07:00"
source_watermark: "2026-12-10T09:55:00+07:00"
evidence:
  is_guest: null
  customer_id: null
owner: "customer-data"
recheck_at: "2026-12-10T10:10:00+07:00"
```

Đây là **định dạng ví dụ**, không phải một đặc tả YAML chuẩn bắt buộc. `recheck_at` cần được tính theo SLA nguồn và thời điểm đã nhận dữ liệu; ở đây giả định nhóm vận hành hẹn đánh giá lại sau 10 phút. Tránh ghi dữ liệu cá nhân nhạy cảm trực tiếp vào log; chỉ lưu bằng chứng thực sự cần cho điều tra với quyền truy cập phù hợp.

Một bản tổng hợp theo rule còn nên có `total_rows`, `candidate_rows`, `decided_rows`, `pass_count`, `fail_count`, `insufficient_count`, `not_applicable_count`, `threshold`, `decision_coverage`, `result`, `error_reason` và thời gian đo. Lưu thêm mô tả **mẫu số** giúp so sánh giữa các lần chạy mà không đánh đồng hai phép đo khác phạm vi.

## 10. Mô hình đo lường cho sáu chiều chất lượng

| Chiều chất lượng | Ví dụ `PASS` | Ví dụ `FAIL` | Ví dụ `INSUFFICIENT_DATA` |
| --- | --- | --- | --- |
| **Đầy đủ** | Trường bắt buộc đã có giá trị trên bản ghi thuộc phạm vi. | `order_id` bắt buộc nhưng rỗng. | Chưa nhận đủ tập bản ghi kỳ vọng để đo completeness cấp batch; thiếu mẫu số nguồn. |
| **Hợp lệ** | `amount >= 0` với giá trị đã biết. | `amount = -1` khi tiền đơn phải không âm. | `amount = NULL` đối với riêng rule không âm; completeness rule sẽ đánh giá khác. |
| **Chính xác** | Đối soát khớp nguồn chuẩn cùng định nghĩa, đơn vị và thời điểm. | Sai khác đã xác nhận bằng nguồn chuẩn. | Nguồn chuẩn chưa cập nhật hoặc chưa thống nhất cách tính. |
| **Nhất quán** | Trạng thái đơn và sự kiện thanh toán khớp sau khi đã chốt watermark. | Hai hệ thống mâu thuẫn sau khi đồng bộ và xét ngoại lệ. | Một hệ thống chưa cung cấp dữ liệu tới mốc cần so. |
| **Duy nhất** | Toàn bộ snapshot trong phạm vi đã chốt không có khóa trùng. | Cặp khóa lặp ở snapshot đã chuẩn hóa. | Chỉ mới khảo sát một phần dữ liệu hoặc chưa xác nhận grain/khóa. |
| **Kịp thời** | Batch đến trong SLA, biết rõ lịch và mốc phát sinh. | Batch đến trễ hơn SLA được xác nhận. | Chưa có watermark/lịch nguồn để xác định batch có bị trễ hay không. |

Phải diễn giải theo **mục đích sử dụng**. Ví dụ tổng tiền đơn hàng 0 có thể hợp lệ; không thể mặc định 0 là lỗi. Ngược lại, một trường toàn số dương vẫn có thể sai do tính nhầm chiết khấu; phép kiểm validity `PASS` không chứng minh accuracy `PASS`.

## 11. Vận hành và giám sát trạng thái chưa đủ dữ liệu

`INSUFFICIENT_DATA` phải tạo ra **hành động tiếp theo**, nếu không đó chỉ là một nhãn che giấu dữ liệu chưa được kiểm:

1. **Ghi lý do cụ thể**: `SOURCE_NOT_READY`, `MISSING_SCOPE_FLAG`, `NO_ROWS_TO_EVALUATE`, `UNKNOWN_DENOMINATOR`, `REFERENCE_WATERMARK_BEHIND`, `RULE_EXECUTION_FAILED`... Mã lý do mô tả vấn đề, không thay kết quả.
2. **Xác định chủ sở hữu**: đội producer, dữ liệu tham chiếu, pipeline ingest, người phê duyệt ngữ nghĩa hay hệ thống thực thi rule.
3. **Ghi thời điểm đánh giá lại** dựa trên lịch nhận dữ liệu, sự kiện cập nhật hoặc thời hạn dịch vụ; áp dụng giới hạn retry và cơ chế cảnh báo quá hạn.
4. **Giữ lịch sử**: mỗi lần chạy phải ghi dữ liệu/phiên bản và lý do cũ, trạng thái mới, thời gian chuyển trạng thái. Không ghi đè mất bằng chứng về lỗi nguồn.
5. **Escalate đúng đối tượng khi hết hạn**: nguồn chưa về sau SLA có thể là `FAIL` của **rule kịp thời**, trong khi rule accuracy vẫn `INSUFFICIENT_DATA` vì chưa có dữ liệu đối soát.

### 11.1. Dashboard nên hiển thị gì?

| Nhóm chỉ số | Cách diễn giải |
| --- | --- |
| `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` theo `rule_id` | Biểu đồ hoặc bảng số lượng và tỷ lệ **với mẫu số rõ** theo run, nguồn và thời điểm. |
| Độ bao phủ quyết định | `(P + F) / (P + F + U)`, không ẩn nhóm chưa xác định. |
| Tuổi của trạng thái `INSUFFICIENT_DATA` | Khoảng thời gian từ lần phát hiện đến hiện tại; số trường hợp quá hạn và nguyên nhân. |
| Tỷ lệ chuyển trạng thái sau recheck | Bao nhiêu kết luận sau này thành `PASS`, `FAIL`, `NOT_APPLICABLE`; đo thời gian xử lý. |
| Sức khỏe thực thi kiểm tra | Số rule chạy thành công, timeout, bị bỏ qua; không gộp lỗi job với vi phạm chất lượng. |
| Độ đầy đủ quan sát | Số dòng mong đợi/nhận được, watermark, latest ingest và tuổi dữ liệu. |
| Xu hướng ngưỡng | Ngưỡng theo version, cận trên/cận dưới tỷ lệ lỗi và tỷ lệ coverage. |

Một lần chạy không có dòng lỗi nhưng cũng không có bản ghi đầu vào nên xuất hiện rõ **`NO_DATA` hoặc `INSUFFICIENT_DATA`**, cùng trạng thái pipeline; không vẽ nó như một điểm 100% đạt.

### 11.2. Chọn hành động theo kết luận

| Kết luận | Hành động đề xuất |
| --- | --- |
| `PASS` | Ghi bằng chứng và chỉ số; cho bước tiếp theo xử lý theo chính sách phát hành. |
| `FAIL` | Ghi rule, bản ghi/nhóm lỗi, ảnh hưởng, chủ sở hữu; chặn/cách ly/cảnh báo theo mức nghiêm trọng; sửa nguồn hoặc tái xử lý. |
| `INSUFFICIENT_DATA` | Chỉ ra thiếu gì, chờ/đối soát/thu thập dữ liệu, lên lịch đánh giá lại; không coi là đạt trước khi có bằng chứng. |
| `NOT_APPLICABLE` | Ghi điều kiện loại khỏi phạm vi, phiên bản chính sách; không đưa vào mẫu số đang đánh giá. |

Lưu ý ngoại lệ nghiệp vụ hợp lệ không đồng nghĩa miễn trừ tất cả quy tắc. Khách vãng lai có thể `NOT_APPLICABLE` với rule mã tài khoản nhưng vẫn phải `PASS` các rule về khóa, số tiền và timestamp, hoặc bị `FAIL` nếu vi phạm.

## 12. Bài thực hành

### Bài 1 — Phân loại kết quả theo rule

Với bốn tình huống dưới đây, hãy ghi `PASS`, `FAIL`, `INSUFFICIENT_DATA` hoặc `NOT_APPLICABLE` theo **đúng rule được nêu**:

1. `total_amount_minor = NULL`; rule kiểm `amount >= 0`.
2. `total_amount_minor = NULL`; rule bắt buộc phải có `amount`.
3. `is_guest = true`, `customer_id = NULL`; rule mã khách bắt buộc **chỉ cho người dùng đăng ký**.
4. `status = PAID`; nguồn thanh toán chưa đến mốc đối soát; rule yêu cầu xác nhận `CAPTURED` bằng nguồn chuẩn.

**Đáp án:** (1) `INSUFFICIENT_DATA`, (2) `FAIL`, (3) `NOT_APPLICABLE`, (4) `INSUFFICIENT_DATA`. Trạng thái thay đổi vì **định nghĩa và phạm vi của rule**, không chỉ vì giá trị `NULL`.

### Bài 2 — Tính tỷ lệ đúng mẫu số

Một lần chạy có 500 bản ghi, trong đó `PASS = 400`, `FAIL = 20`, `INSUFFICIENT_DATA = 30`, `NOT_APPLICABLE = 50`. Hãy tính:

- Số bản ghi ứng viên và số đã kết luận.
- Độ bao phủ quyết định.
- Tỷ lệ lỗi đã xác nhận trên ứng viên và tỷ lệ lỗi trên phần đã kết luận.
- Cận trên bảo thủ của tỷ lệ lỗi.
- Kết luận của chính sách không dung sai lỗi.

**Đáp án:** `N = 450`, `D = 420`; coverage `420/450 ≈ 93,33%`; tỷ lệ lỗi đã xác nhận trên ứng viên `20/450 ≈ 4,44%`; trong phần quyết định `20/420 ≈ 4,76%`; cận trên `(20+30)/450 ≈ 11,11%`. Với zero tolerance, kết luận `FAIL` vì đã có 20 trường hợp vi phạm. Vẫn phải công bố 30 trường hợp chưa quyết định.

### Bài 3 — Phân biệt đạt cấp rule và đạt cấp mục tiêu

Một mục tiêu yêu cầu **tỷ lệ lỗi không quá 2%** và **coverage ít nhất 98%**. Tập ứng viên có `P = 980`, `F = 5`, `U = 15`.

**Đáp án:** `N = 1000`, cận dưới `0,5%`, cận trên `2,0%`, coverage `98,5%`. Theo chính sách mục tiêu này, kết quả cấp mục tiêu là `PASS` (ngưỡng cho phép **bằng** 2%). Tuy nhiên **15 bản ghi vẫn là `INSUFFICIENT_DATA`**, và một rule bắt buộc khác có thể đòi kết luận cho 100% bản ghi.

Nếu thay ngưỡng thành **nhỏ hơn 2%** (nghiêm ngặt), chưa thể xác nhận đạt vì cận trên đúng 2%. Khi đó kết luận `INSUFFICIENT_DATA` nếu chưa có bằng chứng chắc chắn vượt ngưỡng.

### Bài 4 — Bổ sung SQL/Java

1. Sửa SQL ở mục 6.1 để nhận một tham số `evaluation_time` cố định theo `run_id` thay cho thời gian hệ thống khi quy tắc phụ thuộc thời gian.
2. Viết thêm rule `IS_GUEST_REQUIRED`: `is_guest IS NULL` là `FAIL` nếu đã quá hạn làm giàu, còn trong hạn có thể `INSUFFICIENT_DATA` theo chính sách công bố.
3. Thêm phép kiểm uniqueness trên toàn snapshot bằng `GROUP BY order_id HAVING COUNT(*) > 1`; kiểm riêng `order_id IS NULL`.
4. Tạo dữ liệu có `amount IS NULL`; xác minh Java trả `FAIL` ở `AMOUNT_REQUIRED` và `INSUFFICIENT_DATA` ở `AMOUNT_NON_NEGATIVE`.
5. Chạy truy vấn tổng hợp với bảng không có dòng và bảng toàn khách vãng lai; giải thích vì sao kết quả của rule không thể được gọi là `PASS` trong hai trường hợp nếu chưa có chính sách phạm vi rõ.

### Bài 5 — Phát hiện lỗi thiết kế

Đánh giá các phát biểu sau:

| Phát biểu | Đúng/Sai | Giải thích |
| --- | --- | --- |
| “Không có dòng trả về từ `WHERE amount < 0` nghĩa là tất cả dòng đạt.” | **Sai** | Giá trị `NULL` bị loại khi lọc; bảng có thể rỗng; chưa đo đủ mẫu số. |
| “Một bản ghi không được phép đồng thời `FAIL` và `INSUFFICIENT_DATA`.” | **Sai** | Có thể `FAIL` ở rule bắt buộc và chưa đủ dữ liệu ở rule khác. |
| “`NOT_APPLICABLE` nên được cộng vào số `PASS` để tỷ lệ đạt cao hơn.” | **Sai** | Nó nằm ngoài phạm vi rule, phải công bố riêng. |
| “Nếu có vi phạm đã xác nhận ở rule zero tolerance thì kết quả rule là `FAIL`, dù còn dòng chưa đánh giá.” | **Đúng** | Đã đủ bằng chứng bác bỏ yêu cầu không dung sai lỗi. |
| “Có thể trả `PASS` cho mục tiêu tỷ lệ lỗi dù vẫn có dòng chưa xác định.” | **Đúng, có điều kiện** | Khi cận trên lỗi vẫn nằm trong ngưỡng và coverage đạt, theo chính sách đã công bố. |
| “Job chạy thành công luôn có nghĩa dữ liệu đạt chất lượng.” | **Sai** | Trạng thái thực thi và kết quả chất lượng là hai phép đo khác nhau. |

## 13. Ghi nhớ

- **`PASS`** đòi bằng chứng đáp ứng yêu cầu; **`FAIL`** đòi bằng chứng vi phạm; **`INSUFFICIENT_DATA`** nghĩa là chưa thể kết luận. `NOT_APPLICABLE` biểu diễn **ngoài phạm vi**, nên được ghi tách biệt.
- Trạng thái phụ thuộc **rule, grain, thời điểm, phạm vi và nguồn đối soát**. Một giá trị `NULL` có thể là `FAIL` của completeness nhưng là `INSUFFICIENT_DATA` của validity.
- Đo chất lượng phải ghi **tử số, mẫu số, độ bao phủ quyết định, nhóm chưa xác định và ngưỡng**; không báo 0% lỗi hay 100% đạt khi chưa có đủ quan sát.
- Hãy giữ **kết luận theo từng rule**, tách khỏi trạng thái job và quyết định phát hành; các trường hợp chưa đủ dữ liệu cần có lý do, chủ sở hữu, thời hạn và bước đánh giá lại.
- SQL và Java giúp thực thi quy tắc, nhưng tính tin cậy đến từ **ngữ nghĩa đúng, profiling, đối soát nguồn chuẩn, xử lý lỗi và giám sát pipeline** xuyên suốt vòng đời dữ liệu.
