# Chuyển yêu cầu nghiệp vụ thành tiêu chí chất lượng có thể kiểm chứng

Trong module **DATA_QUALITY**, chất lượng dữ liệu được đánh giá qua **độ đầy đủ, tính hợp lệ, chính xác, nhất quán, duy nhất và kịp thời**. Sáu khía cạnh này chỉ hữu ích khi gắn với một quyết định nghiệp vụ cụ thể: *dữ liệu nào phải đạt điều kiện gì, đo bằng cách nào, đến lúc nào và sai thì xử lý ra sao?*

Bài học thuộc chương **Ngữ cảnh đánh giá**. Trọng tâm là chuyển câu nói như “báo cáo phải đúng và có trước giờ họp” thành tập quy tắc mà nhóm nghiệp vụ, kỹ sư dữ liệu và hệ thống kiểm tra tự động có thể cùng xác nhận.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **mong muốn nghiệp vụ**, **định nghĩa dữ liệu**, **quy tắc chất lượng**, **chỉ số đo** và **điều kiện chấp nhận**.
2. Xác định tập bản ghi, mức hạt (grain), nguồn dữ liệu chuẩn, múi giờ, thời điểm chốt và ngoại lệ trước khi kiểm thử.
3. Viết tiêu chí có **tử số, mẫu số, ngưỡng, cửa sổ thời gian, người chịu trách nhiệm và hành động khi vi phạm**.
4. Chuyển các tiêu chí thành truy vấn SQL, kiểm tra ở tầng Java và điều kiện kiểm soát khi pipeline công bố dữ liệu.
5. Phân biệt dữ liệu **chưa đánh giá được** với dữ liệu **đã đạt**, đặc biệt khi nguồn đối chiếu vắng mặt hoặc tập dữ liệu rỗng.

## 2. Từ phát biểu mơ hồ đến câu hỏi kiểm chứng

Một yêu cầu thường được nêu bằng ngôn ngữ nghiệp vụ:

> “Số liệu thanh toán trong báo cáo sáng mai phải đầy đủ, chính xác, không trùng và sẵn sàng trước 08:00.”

Câu này chưa đủ để triển khai phép kiểm. “Đầy đủ” là đủ trường hay đủ giao dịch? “Chính xác” so với nguồn nào? “Không trùng” theo đơn hàng hay lần thanh toán? 08:00 theo múi giờ nào? Nếu không có giao dịch, báo cáo rỗng có được xem là hợp lệ?

Cần tách năm tầng thông tin:

| Tầng | Câu hỏi phải trả lời | Đầu ra |
| --- | --- | --- |
| **Mục tiêu nghiệp vụ** | Ai dùng dữ liệu để ra quyết định gì? Sai lệch gây hậu quả nào? | Mục đích sử dụng, mức độ rủi ro |
| **Hợp đồng ngữ nghĩa** | Một bản ghi biểu diễn điều gì? Tính theo ngày nào? Bao gồm và loại trừ trường hợp nào? | Phạm vi, grain, định nghĩa trường |
| **Quy tắc chất lượng** | Bản ghi hoặc tập dữ liệu phải thỏa điều kiện nào? | Mệnh đề đúng/sai có thể thực thi |
| **Phép đo và ngưỡng** | Đếm lỗi ra sao? Bao nhiêu lỗi được phép? Khi nào kiểm tra? | SQL/Java, metric, threshold, lịch |
| **Ứng xử vận hành** | Vi phạm sẽ chặn, cảnh báo, cách ly hay cần duyệt ngoại lệ? | Chủ sở hữu, mức độ, hành động, bằng chứng |

Ví dụ, “phải đầy đủ” có thể tạo **hai** quy tắc khác nhau:

- **Đầy đủ thuộc tính:** 100% giao dịch đã ghi nhận có `payment_id`, `order_id`, `amount_vnd` và `paid_at`.
- **Đầy đủ tập bản ghi:** 100% giao dịch trong nguồn đối chiếu đã chốt xuất hiện tại bảng phục vụ báo cáo.

Kiểm tra `NOT NULL` chỉ chứng minh quy tắc thứ nhất cho **những hàng đã vào bảng**. Nó không phát hiện một lô giao dịch bị pipeline bỏ sót. Đây là lý do phải xác định ngữ cảnh đánh giá trước khi viết câu SQL.

## 3. Tình huống xuyên suốt: báo cáo thanh toán

**Phát biểu đầu vào:** “Báo cáo tổng giá trị thanh toán thành công của ngày D phải đúng, không trùng giao dịch và được công bố trước 08:00 sáng D+1.”

### 3.1. Chốt phạm vi với bên nghiệp vụ

Giả sử sau buổi làm rõ, hai bên thống nhất:

- **Chỉ số:** tổng **giá trị các lần thu tiền thành công** (gross successful captures), tính bằng VND; đây **không phải** doanh thu kế toán. Hoàn tiền và điều chỉnh được báo cáo riêng, không âm thầm trừ khỏi chỉ số này.
- **Mức hạt:** một dòng ứng với **một lần thu tiền thành công**, nhận diện bởi `payment_id`. Nếu cổng thanh toán cho phép thu một phần nhiều lần, mỗi lần thu cần có định danh riêng; không thể dùng `order_id` làm khóa duy nhất.
- **Ngày nghiệp vụ:** ngày địa phương `Asia/Ho_Chi_Minh` của thời điểm thanh toán thành công `paid_at`. Khoảng ngày D là **[00:00 D; 00:00 D+1)** theo múi giờ này.
- **Đầu ra:** `mart.fact_payment_success`; trường ví dụ gồm `payment_id`, `order_id`, `source_event_id`, `amount_vnd` (số nguyên VND), `currency`, `status`, `paid_at` (`timestamptz`), `business_date` (`date`), `ingested_at`.
- **Nguồn đối chiếu độc lập:** `finance.gateway_captures` chứa lần thu thành công từ luồng đối soát của cổng thanh toán; `finance.gateway_daily_close` xác nhận nguồn đối soát ngày D đã chốt. Đây là các bảng **minh họa**, không phải cấu trúc bắt buộc của mọi hệ thống.
- **Hạn công bố:** trước hoặc đúng **08:00 D+1, Asia/Ho_Chi_Minh**, khi phân vùng ngày D đã đối chiếu xong. Thời điểm công bố được ghi vào metadata của pipeline; không lấy `MAX(ingested_at)` làm bằng chứng thay thế.
- **Hậu quả:** lệch số tiền, thiếu/thừa giao dịch hoặc công bố trễ ảnh hưởng báo cáo tài chính vận hành; nhóm nghiệp vụ đánh dấu đây là kiểm soát quan trọng.

Các lựa chọn này phải được **người sở hữu chỉ số xác nhận**. Ngưỡng 100% và giờ 08:00 dưới đây là **giả định của tình huống**, không phải giá trị mặc định cho mọi hệ thống.

### 3.2. Những câu hỏi cần hỏi trước khi viết quy tắc

| Câu hỏi làm rõ | Vì sao quyết định cách đo |
| --- | --- |
| “Thanh toán thành công” là được cấp phép, thu tiền hay đã quyết toán? | Tránh đếm các giao dịch chỉ mới được cho phép nhưng chưa thu tiền. |
| Một đơn hàng có thể có nhiều lần thu tiền không? | Quyết định khóa kiểm tra trùng (`payment_id` hay `capture_id`). |
| Giao dịch hoàn tiền, hủy, điều chỉnh sau ngày D được trình bày thế nào? | Ngăn báo cáo lịch sử đổi nghĩa khi trạng thái giao dịch thay đổi. |
| Ngày D theo thời điểm sự kiện hay thời điểm nạp dữ liệu? | Quyết định bộ lọc thời gian và cách bắt giao dịch đến muộn. |
| Nguồn đối chiếu nào độc lập và khi nào được xác nhận đã chốt? | Tránh gọi hai bảng do cùng một phép biến đổi tạo ra là “kiểm tra chính xác”. |
| Không phát sinh giao dịch ngày D thì kết quả rỗng có hợp lệ không? | Phân biệt **không có dữ liệu thật** với **pipeline bị rơi dữ liệu**. |
| Thế nào là chấp nhận được: không lỗi, tỉ lệ lỗi, hay dung sai tiền? | Quyết định ngưỡng, mức độ nghiêm trọng và quyền phê duyệt ngoại lệ. |

## 4. Công thức biến yêu cầu thành tiêu chí

Một tiêu chí kiểm chứng được nên mô tả theo mẫu:

> **Trên [tập dữ liệu/cửa sổ thời gian]**, các bản ghi ở **[grain và điều kiện lọc]** phải thỏa **[quy tắc]**. Đo bằng **[tử số/mẫu số hoặc sai lệch tuyệt đối]**, lấy **[nguồn tham chiếu]**, chấp nhận khi **[ngưỡng]**, đánh giá **[thời điểm]**. Nếu vi phạm, **[owner]** thực hiện **[hành động]**, ghi **[bằng chứng]**.

Ví dụ chuyển đổi một câu:

- **Yêu cầu:** “Không được trùng thanh toán.”
- **Bối cảnh:** `mart.fact_payment_success`, phân vùng `business_date = D`, một hàng trên mỗi `payment_id`.
- **Quy tắc:** một `payment_id` khác `NULL` xuất hiện tối đa một lần.
- **Chỉ số:** `duplicate_extra_rows = Σ(max(count_by_payment_id - 1, 0))`, chỉ tính ID khác `NULL`; ID rỗng được bắt bởi quy tắc đầy đủ.
- **Ngưỡng:** `duplicate_extra_rows = 0`.
- **Khi vi phạm:** `FAIL`, ngừng công bố ngày D, đưa danh sách khóa vi phạm tới nhóm vận hành dữ liệu.
- **Bằng chứng:** ngày đánh giá, truy vấn và phiên bản rule, số bản ghi, danh sách `payment_id` trùng, mã lần chạy pipeline.

Điểm thiết yếu là quy tắc phải có thể bị **bác bỏ bằng một phản ví dụ cụ thể**. “Dữ liệu cần tốt hơn” không có giá trị kiểm chứng; “số `payment_id` trùng vượt mức bằng 0” thì có.

## 5. Ma trận tiêu chí theo sáu chiều chất lượng

Bảng sau là **rule register minh họa** cho báo cáo thanh toán ngày D. Nhóm nghiệp vụ và kỹ thuật phải duyệt phạm vi cũng như ngưỡng trước khi đưa vào môi trường thật.

| Mã | Chiều chất lượng | Điều kiện kiểm chứng và cách đo | Ngưỡng chấp nhận | Ứng xử |
| --- | --- | --- | --- | --- |
| **DQ-01** | Đầy đủ thuộc tính (*completeness*) | Số hàng trong ngày D thiếu ít nhất một trường bắt buộc `payment_id`, `order_id`, `source_event_id`, `amount_vnd`, `paid_at`. | `missing_required_rows = 0` | Chặn công bố; cách ly bản ghi và truy nguyên nguồn. |
| **DQ-02** | Đầy đủ tập bản ghi (*coverage*) | So khớp tập `payment_id` từ nguồn đối soát đã chốt với bảng đích; tính cả ID **thiếu** và **thừa**. | `missing_ids = 0` và `unexpected_ids = 0` | Chặn công bố; kiểm tra lô nạp, bộ lọc và giao dịch đến muộn. |
| **DQ-03** | Duy nhất (*uniqueness*) | Tổng số dòng trùng vượt quá một bản ghi trên mỗi `payment_id` khác `NULL`. | `duplicate_extra_rows = 0` | Chặn công bố; xác minh idempotency key và phép upsert. |
| **DQ-04** | Hợp lệ (*validity*) | Với từng hàng: `amount_vnd > 0`, `currency = 'VND'`, `status = 'SUCCESS'`, giá trị tuân kiểu dữ liệu đã thống nhất. | `invalid_rows = 0` | Cách ly hàng sai; sửa nguồn hoặc phép chuyển đổi. |
| **DQ-05** | Nhất quán (*consistency*) | `business_date = (paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date`; cùng một định nghĩa ngày được dùng trong nguồn, mart và báo cáo. | `wrong_business_day_rows = 0` | Chặn công bố; sửa chuyển đổi múi giờ hoặc gán ngày. |
| **DQ-06** | Chính xác (*accuracy*) | So tiền **theo từng `payment_id`** với nguồn đối soát độc lập; tổng `amount_vnd` ngày D phải khớp tổng đã xác nhận. | `wrong_amount_ids = 0` và `abs(total_mart - total_source) = 0 VND` | Chặn công bố; đối soát chi tiết, không tự ý làm tròn chênh lệch. |
| **DQ-07** | Kịp thời (*timeliness*) | Phân vùng D đã được đánh giá, đối soát PASS và ghi nhận công bố trước hạn 08:00 D+1; nguồn cần có xác nhận đã chốt. | `published_at <= deadline` và các cổng kiểm soát bắt buộc PASS. | Nếu trễ: báo sự cố SLA; nếu nguồn chưa chốt: `NOT_EVALUABLE` và không công bố “đã đạt”. |

**Lưu ý khi phân loại:**

- **Đầy đủ khác hợp lệ:** có số tiền nhưng bằng 0 vẫn là lỗi hợp lệ; vắng cả giao dịch là lỗi coverage.
- **Hợp lệ khác chính xác:** `amount_vnd = 250000` có thể hợp lệ về kiểu và miền giá trị nhưng sai nếu đối soát cho thấy 280000.
- **Nhất quán khác chính xác:** hai hệ thống cùng ghi 250000 vẫn có thể cùng sai; cần một nguồn chuẩn đủ độc lập.
- **Duy nhất phụ thuộc grain:** trùng `order_id` chưa hẳn sai khi một đơn được thanh toán thành nhiều lần.
- **Kịp thời không chỉ là “có hàng”:** có thể công bố đúng giờ nhưng thiếu giao dịch. Kiểm tra lịch công bố phải kết hợp coverage và dấu xác nhận nguồn.
- **Ngưỡng khác nhau theo tác động:** lỗi sai tiền trong báo cáo vận hành quan trọng có thể yêu cầu **0 lỗi**; một trường tùy chọn phục vụ phân tích có thể có ngưỡng riêng, chẳng hạn tỉ lệ thiếu tối đa 0,5%, nếu owner phê duyệt.

### 5.1. Định nghĩa chỉ số không gây hiểu nhầm

Ký hiệu `N` là số hàng được quan sát trong phân vùng; `E` là số giao dịch kỳ vọng từ nguồn đã chốt; `M` là số ID nguồn có trong mart.

| Chỉ số | Cách tính | Trường hợp cần xử lý riêng |
| --- | --- | --- |
| Tỉ lệ hàng đủ trường bắt buộc | `(N - missing_required_rows) / N × 100%` | Nếu `N = 0`, không tự coi đạt 100%; cần đối chiếu nguồn. |
| Coverage | `M / E × 100%` | Nếu `E = 0`, phải xác minh nguồn đã chốt và chứng minh thực sự không phát sinh giao dịch. |
| Số hàng trùng vượt | `Σ(max(count(payment_id) - 1, 0))` | Chỉ nhóm ID có giá trị; `NULL` xử lý tại DQ-01. |
| Sai lệch tiền tổng | `abs(sum(amount_vnd_mart) - sum(amount_vnd_source))` | Tổng bằng nhau chưa chứng minh từng giao dịch đúng; phải kiểm DQ-02, DQ-03, DQ-06 theo khóa. |
| Độ trễ nạp một giao dịch | `ingested_at - paid_at` | Đồng hồ các hệ thống và trường hợp đến muộn cần được thống nhất trước khi đặt SLA. |

Các phép đo phải sử dụng **cùng cửa sổ thời gian và cùng khái niệm giao dịch**. Không so tổng số giao dịch ngày D của gateway với số dòng *nạp trong ngày D* của mart: hai tập này khác nhau khi có bản ghi đến muộn.

## 6. Viết đặc tả quy tắc đủ để triển khai

Một bản đặc tả tốt được quản lý như một hợp đồng có phiên bản. Ví dụ cho DQ-05:

```yaml
rule_id: DQ-05
name: payment_business_date_matches_paid_at
owner: payment-reporting
dataset: mart.fact_payment_success
grain: one_row_per_successful_capture
scope: "business_date = :report_date"
timezone: Asia/Ho_Chi_Minh
predicate: "business_date = local_date(paid_at, timezone)"
numerator: number_of_rows_with_wrong_business_date
denominator: rows_observed_in_partition
acceptance: "numerator = 0"
severity: critical
evaluate_at: "before_publish(D+1 08:00 Asia/Ho_Chi_Minh)"
on_failure: "block_publish_and_open_incident"
evidence: "run_id, report_date, rule_version, count, sample_payment_ids"
```

Đây là **mẫu diễn đạt**, không khẳng định có một hệ thống thực thi YAML với các khóa này. Khi biến thành cấu hình thật, cần ánh xạ nó vào công cụ quality gate mà dự án sử dụng.

**Ví dụ kiểm thử biên** cho DQ-05:

| `paid_at` (thời điểm thực) | `business_date` | Kỳ vọng |
| --- | --- | --- |
| `2026-12-09 23:59:59+07` | `2026-12-09` | PASS |
| `2026-12-10 00:00:00+07` | `2026-12-09` | FAIL; phải là ngày 10/12 |
| `2026-12-09 17:00:00+00` | `2026-12-10` | PASS; cùng thời điểm với 00:00 +07 ngày 10/12 |
| `NULL` | `2026-12-09` | FAIL DQ-01 và DQ-05 |
| `2026-12-09 12:00:00+07` | `NULL` | FAIL DQ-05; cần kiểm tra ở tầng nhận dữ liệu vì hàng này có thể không nằm trong phân vùng D |

Kiểm tra vùng biên quan trọng: phép biến đổi đơn thuần `DATE(paid_at)` có thể dùng múi giờ của session SQL và cho kết quả khác với ngày nghiệp vụ đã chốt.

## 7. Thực thi SQL: profiling trước, rule sau

Các ví dụ dùng cú pháp **PostgreSQL**; tên bảng và cột mang tính minh họa. Trước khi triển khai thật cần kiểm tra schema, kiểu dữ liệu và quyền truy cập của hệ thống cụ thể.

### 7.1. Profiling một phân vùng

Query sau trả về bằng chứng ban đầu cho DQ-01, DQ-03, DQ-04 và DQ-05, thay vì chỉ cho một nhãn “đạt/không đạt” thiếu thông tin.

```sql
WITH day_rows AS (
    SELECT *
    FROM mart.fact_payment_success
    WHERE business_date = DATE '2026-12-09'
),
profile AS (
    SELECT
        COUNT(*) AS total_rows,
        COUNT(*) FILTER (
            WHERE payment_id IS NULL
               OR order_id IS NULL
               OR source_event_id IS NULL
               OR amount_vnd IS NULL
               OR paid_at IS NULL
        ) AS missing_required_rows,
        COUNT(*) FILTER (
            WHERE amount_vnd IS NULL OR amount_vnd <= 0
               OR currency IS DISTINCT FROM 'VND'
               OR status IS DISTINCT FROM 'SUCCESS'
        ) AS invalid_rows,
        COUNT(*) FILTER (
            WHERE paid_at IS NULL
               OR (paid_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
                    IS DISTINCT FROM business_date
        ) AS wrong_business_day_rows
    FROM day_rows
),
duplicates AS (
    SELECT COALESCE(SUM(c - 1), 0)::bigint AS duplicate_extra_rows
    FROM (
        SELECT payment_id, COUNT(*) AS c
        FROM day_rows
        WHERE payment_id IS NOT NULL
        GROUP BY payment_id
        HAVING COUNT(*) > 1
    ) AS repeated_ids
)
SELECT
    p.total_rows,
    p.missing_required_rows,
    p.invalid_rows,
    p.wrong_business_day_rows,
    d.duplicate_extra_rows,
    CASE
        WHEN p.total_rows = 0 THEN NULL
        ELSE ROUND(
            100.0 * (p.total_rows - p.missing_required_rows)
                  / p.total_rows,
            2
        )
    END AS required_fields_complete_pct
FROM profile AS p
CROSS JOIN duplicates AS d;
```

Diễn giải:

- `total_rows = 0` dẫn đến tỉ lệ `NULL` (“chưa đủ cơ sở”), **không phải 100%**.
- `duplicate_extra_rows` chỉ đo phần dư của các khóa trùng; thiếu khóa được báo riêng.
- `invalid_rows` và `missing_required_rows` có thể cùng đếm một hàng, do đó **không cộng hai chỉ số để suy tổng số hàng lỗi**.
- Truy vấn lọc `business_date = D` **không thể nhìn thấy** bản ghi bị nạp sai sang ngày khác hoặc bị thiếu `business_date`. DQ-02 đối chiếu nguồn theo ngày thực của sự kiện mới tìm ra khoảng thiếu này.
- Đếm lỗi chưa đủ để kết luận nguyên nhân: profiling thêm phân bố theo ngày, merchant, nguồn nhận, giá trị cực trị, tỉ lệ `NULL` và biến động so với 30 ngày gần nhất giúp phân biệt lỗi biến đổi với sự kiện kinh doanh khác thường.

### 7.2. Đối soát theo từng giao dịch, tránh tổng bằng nhau giả

Giả sử `finance.gateway_captures` là nguồn **độc lập** đã chuẩn hóa về grain một lần thu tiền. Phải bảo đảm khóa `payment_id` duy nhất ở **cả hai phía** trước khi chạy truy vấn này; nếu không phép join có thể nhân bản dòng và che dấu lỗi.

```sql
WITH expected AS (
    SELECT payment_id, amount_vnd
    FROM finance.gateway_captures
    WHERE business_date = DATE '2026-12-09'
      AND status = 'SUCCESS'
),
observed AS (
    SELECT payment_id, amount_vnd
    FROM mart.fact_payment_success
    WHERE business_date = DATE '2026-12-09'
)
SELECT
    COALESCE(e.payment_id, o.payment_id) AS payment_id,
    e.amount_vnd AS source_amount_vnd,
    o.amount_vnd AS mart_amount_vnd,
    CASE
        WHEN e.payment_id IS NULL THEN 'UNEXPECTED_IN_MART'
        WHEN o.payment_id IS NULL THEN 'MISSING_FROM_MART'
        ELSE 'WRONG_AMOUNT'
    END AS issue
FROM expected AS e
FULL OUTER JOIN observed AS o
    ON e.payment_id = o.payment_id
WHERE e.payment_id IS NULL
   OR o.payment_id IS NULL
   OR e.amount_vnd IS DISTINCT FROM o.amount_vnd;
```

Kết quả mong đợi: **0 dòng vi phạm**, sau khi `finance.gateway_daily_close` xác nhận ngày D đã chốt. Nếu nguồn có các sự kiện gửi lại, cần chuẩn hóa và khử lặp theo định danh sự kiện/capture đã thỏa thuận trước bước đối soát. Tuyệt đối không tự loại bản ghi “bất tiện” ở bên mart rồi coi coverage đạt.

Ví dụ hai giao dịch bị ghi sai `+10.000` và `-10.000` VND cho tổng chênh lệch 0 nhưng **cả hai đều sai**. So theo khóa phát hiện được tình huống mà đối chiếu tổng bỏ qua.

### 7.3. Cổng kịp thời cần bằng chứng công bố

Để đánh giá DQ-07, hệ thống phải lưu `business_date`, `run_id`, `published_at` và trạng thái các quality gate của phân vùng trong metadata. Một phép kiểm như sau cần diễn ra tại hoặc sau hạn chốt:

```text
deadline(D) = 08:00 ngày D+1 theo Asia/Ho_Chi_Minh

Nếu nguồn đối soát chưa xác nhận đã chốt:
    NOT_EVALUABLE, không tuyên bố PASS
Nếu chất lượng hoặc đối soát theo ID không PASS:
    FAIL, chặn công bố
Nếu không có bản ghi công bố hoặc published_at > deadline(D):
    FAIL, báo vi phạm SLA
Ngược lại:
    PASS
```

Nguồn chưa chốt không có nghĩa là dữ liệu đã sai về nội dung; nó có nghĩa **chưa đủ bằng chứng xác nhận**. Việc phân loại riêng `NOT_EVALUABLE` giúp dashboard không âm thầm hiển thị màu xanh khi pipeline hoặc nguồn đối chiếu gặp sự cố.

## 8. Kiểm tra ngay trong Java và giới hạn của kiểm tra từng hàng

SQL phù hợp với ràng buộc toàn tập như trùng khóa, coverage và đối soát. Java có thể kiểm tra các điều kiện **trên một bản ghi** ngay sau khi đọc sự kiện, trước khi ghi vào mart.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.ArrayList;
import java.util.List;

record PaymentRow(
    String paymentId,
    String orderId,
    Long amountVnd,
    String currency,
    String status,
    Instant paidAt,
    LocalDate businessDate
) {}

final class PaymentQualityRules {
    private static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");

    static List<String> validate(PaymentRow row) {
        List<String> violations = new ArrayList<>();

        if (row.paymentId() == null || row.paymentId().isBlank()
                || row.orderId() == null || row.orderId().isBlank()
                || row.amountVnd() == null || row.paidAt() == null) {
            violations.add("DQ-01: missing required value");
        }

        if (row.amountVnd() == null || row.amountVnd() <= 0
                || !"VND".equals(row.currency())
                || !"SUCCESS".equals(row.status())) {
            violations.add("DQ-04: invalid payment fields");
        }

        if (row.paidAt() == null || row.businessDate() == null
                || !LocalDate.ofInstant(row.paidAt(), BUSINESS_ZONE)
                    .equals(row.businessDate())) {
            violations.add("DQ-05: inconsistent business date");
        }

        return List.copyOf(violations);
    }
}
```

Mẫu Java lược bỏ `source_event_id` để tập trung vào cách kiểm tra; trong hệ thống thật, cần bổ sung trường bắt buộc và quy tắc DQ-01 tương ứng với schema đã ký. Kết quả là **mã quy tắc vi phạm**, có thể gắn với bản ghi tại vùng cách ly (*quarantine*), không chỉ là một exception không có ngữ cảnh.

Lưu ý:

- Hàm kiểm tra từng hàng **không thể tự chứng minh** uniqueness, coverage, đối soát liên hệ giữa hai hệ thống hoặc SLA công bố. Những phần này phải kiểm soát ở mức tập dữ liệu và lần chạy pipeline.
- Không tự “sửa” giá trị âm thành giá trị tuyệt đối, thay `NULL` bằng 0 hoặc tự thay ngày để qua kiểm tra; các thao tác ấy có thể che giấu lỗi thực.
- Nếu dữ liệu đến muộn hoặc dữ liệu lịch sử được nạp lại, phải xác định rõ đang đánh giá chất lượng của **sự kiện**, **ảnh chụp tại thời điểm công bố** hay **phiên bản đã hiệu chỉnh**.

## 9. Quyết định ngưỡng, ngoại lệ và mức độ nghiêm trọng

Đặt ngưỡng theo hậu quả nghiệp vụ và năng lực kiểm soát, không chỉ dựa vào số liệu hiện tại:

1. **Lỗi không được chấp nhận:** sai số tiền đã chốt, mất giao dịch, trùng lần thu, vi phạm khóa trong báo cáo cần đối soát. Với tình huống này, ngưỡng là **0** và mức xử lý là **critical**.
2. **Sai lệch có thể dung sai:** trường phục vụ phân nhóm tiếp thị, dữ liệu mô tả không bắt buộc. Có thể dùng tỉ lệ `NULL` tối đa được phê duyệt, đo theo ngày và theo nguồn.
3. **Cảnh báo xu hướng:** tỉ lệ `NULL` đột ngột tăng, độ trễ p95 cao hơn nền, số tiền giao dịch có phân bố khác thường. Đây là **anomaly** cần điều tra, chưa đủ để kết luận dữ liệu sai.
4. **Ngoại lệ hợp lệ:** giao dịch thử nghiệm được nhận diện bằng tập khóa/flag chuẩn và loại trừ theo định nghĩa của chỉ số; không thêm ngoại lệ tùy tiện sau khi thấy rule FAIL.

Để hiệu chỉnh ngưỡng cảnh báo, có thể profiling dữ liệu lịch sử trong 30–60 ngày, phân tầng theo merchant, loại giao dịch và ngày trong tuần. Nhưng **tỉ lệ lỗi lịch sử cao không tự biến một vi phạm tài chính thành hợp lệ**. Đề xuất thay đổi rule/threshold cần có owner phê duyệt, lý do, ngày hiệu lực và phiên bản.

Một tiêu chí tốt còn cần **cơ chế điều tra**: cùng `run_id` phải truy lại được bảng nguồn, phân vùng, mã quy tắc, số lỗi, mẫu ID lỗi (được kiểm soát truy cập), ngày giờ đánh giá và phiên bản code. Nếu cần hiển thị chỉ số cho nhiều nhóm, bảo vệ dữ liệu nhạy cảm trong các mẫu lỗi thay vì xuất toàn bộ thông tin khách hàng.

## 10. Đưa quy tắc vào pipeline và xử lý sự cố

Một luồng vận hành có thể tổ chức như sau:

```mermaid
flowchart TD
    A["Sự kiện từ gateway"] --> B["Profiling và rule trên từng hàng"]
    B --> C{"Bản ghi hợp lệ?"}
    C -- "Không" --> Q["Quarantine + mã rule + dữ liệu truy vết"]
    C -- "Có" --> D["Nạp mart theo khóa bất biến"]
    D --> E["Kiểm tra trùng, coverage, consistency"]
    E --> F["Đối soát từng ID với nguồn đã chốt"]
    F --> G{"Tất cả rule critical PASS?"}
    G -- "Không / chưa đánh giá được" --> H["Chặn công bố + cảnh báo owner"]
    G -- "Có" --> I["Ghi published_at và công bố phân vùng"]
    I --> J["Theo dõi SLA, sai lệch và lần nạp lại"]
```

Cần phân biệt bốn trạng thái vận hành:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| `PASS` | Đã đo đủ, thỏa mọi điều kiện bắt buộc. | Cho công bố nếu còn trong hạn. |
| `WARN` | Chỉ số theo dõi xu hướng vượt ngưỡng cảnh báo, chưa vi phạm gate bắt buộc. | Ghi nhận và điều tra theo ưu tiên. |
| `FAIL` | Có phản ví dụ hoặc vượt ngưỡng chấp nhận. | Chặn công bố, mở sự cố và xử lý dữ liệu lỗi. |
| `NOT_EVALUABLE` | Thiếu nguồn chuẩn, thiếu metadata hoặc phép đo chưa đủ mẫu số. | Giữ phân vùng ở trạng thái chờ và cảnh báo; không tự coi PASS. |

Khi FAIL, đội vận hành cần phân loại nguyên nhân: lỗi schema/parse, trùng do retry, sai chuyển đổi múi giờ, lọc nhầm trạng thái, rơi dữ liệu khi phân trang, nguồn chưa hoàn tất hay lỗi logic đối soát. Hướng xử lý thường là **sửa nguồn hoặc transform, nạp lại có tính idempotent, đánh giá lại đúng phiên bản và chỉ công bố sau khi PASS**. Nếu đã có báo cáo bị ảnh hưởng, ghi nhận phiên bản cập nhật và thông báo tới người phụ trách chỉ số.

Chỉ số nên theo dõi lâu dài bao gồm số hàng lỗi theo rule, tỉ lệ theo nguồn, số phân vùng bị chặn, độ trễ pipeline, số lần phát sinh dữ liệu đến muộn, thời gian khắc phục và xu hướng drift. Điều này biến kiểm tra định dạng đơn lẻ thành quản trị chất lượng có thể quan sát.

## 11. Bài thực hành tự đánh giá

**Đề bài:** Bộ phận chăm sóc khách hàng yêu cầu: “Mọi yêu cầu hoàn tiền thành công phải xuất hiện trên dashboard trong vòng 30 phút, có mã giao dịch gốc và không ghi trùng khi webhook được gửi lại.”

Hãy đặc tả ít nhất ba rule, nêu rõ grain, cách đo, ngưỡng và phản ứng khi vi phạm. Trước khi làm, cần hỏi: “thành công” theo hệ thống nào; 30 phút tính từ sự kiện nào; ngày nào dùng cho báo cáo; webhook gửi lại có cùng mã sự kiện không?

**Đáp án tham khảo:**

| Rule | Phạm vi và cách đo | Ngưỡng/ứng xử |
| --- | --- | --- |
| `RF-01` — Đầy đủ | Với mọi `refund_id` thành công từ nguồn đã chốt, có đúng một hàng dashboard có `original_payment_id` không rỗng. Đo số ID nguồn thiếu trong đích và số hàng thiếu mã gốc. | Cả hai bằng 0; FAIL thì chặn hoặc cảnh báo dashboard tùy quyết định của owner. |
| `RF-02` — Duy nhất | Grain một lần hoàn tiền; đếm số hàng dư theo `refund_id`, không dùng số lần nhận webhook làm grain. | 0 hàng trùng; xử lý idempotent theo khóa hoàn tiền. |
| `RF-03` — Kịp thời | Với mỗi `refund_id`, lấy `first_visible_at - refund_succeeded_at`; đồng thời kiểm coverage để tránh bỏ qua giao dịch chưa hiển thị. | 100% giao dịch đã đến hạn phải hiển thị trong ≤ 30 phút; vi phạm sinh cảnh báo SLA và truy vết pipeline. |

Nếu yêu cầu thực tế cho phép một tỷ lệ nhỏ hiển thị muộn, owner phải ghi cụ thể **tỷ lệ**, **cửa sổ đánh giá**, **loại trừ hợp lệ** và liệu các giao dịch chưa hiển thị có được đưa vào mẫu số hay không. Đo p95 độ trễ của **chỉ các giao dịch đã hiển thị** sẽ bỏ sót trường hợp tệ nhất: giao dịch không bao giờ xuất hiện.

## 12. Checklist trước khi chốt tiêu chí với nghiệp vụ

- [ ] Chỉ số gắn với quyết định và người sở hữu rõ ràng.
- [ ] Có định nghĩa grain, tập cần đo, bộ lọc, khóa, múi giờ, cửa sổ D và thời điểm chốt.
- [ ] Có nguồn dữ liệu chuẩn hoặc nguồn đối chiếu đủ độc lập; ghi rõ độ tin cậy và thời điểm nguồn hoàn tất.
- [ ] Bao phủ cả sáu chiều chất lượng **khi phù hợp với nghiệp vụ**, không đồng nhất đầy đủ thuộc tính với đủ tập bản ghi.
- [ ] Mỗi rule có ID, predicate, tử số/mẫu số hoặc cách đối chiếu, ngưỡng, mức độ, owner và lịch đánh giá.
- [ ] Có test PASS/FAIL tại biên ngày, `NULL`, trùng, trường hợp dữ liệu rỗng, dữ liệu đến muộn và nguồn đối chiếu vắng mặt.
- [ ] Có trạng thái `NOT_EVALUABLE`, cơ chế chặn/cách ly, truy vết lỗi, nạp lại và quản lý ngoại lệ.
- [ ] Kết quả đánh giá gắn phiên bản quy tắc và lần chạy để người khác có thể tái lập.

**Điểm cần nhớ:** Một yêu cầu chất lượng chỉ trở thành tiêu chí kiểm chứng được khi đã cố định **đối tượng đo + ngữ nghĩa + phép đo + nguồn sự thật + ngưỡng + thời hạn + hành động**. SQL và Java thực thi những điều kiện đó; sự đồng thuận về định nghĩa nghiệp vụ quyết định chúng có thực sự đo đúng vấn đề hay không.
