# Chất lượng tại nguồn và chất lượng sau biến đổi

Trong hệ thống dữ liệu, một bản ghi có thể **đúng tại nguồn nhưng sai sau khi xử lý**, hoặc đã sai từ lúc người dùng nhập liệu và tiếp tục lan truyền qua các lớp dữ liệu. Vì vậy, kiểm soát chất lượng dữ liệu (Data Quality) cần đặt tại nhiều điểm của pipeline và kiểm tra cả **ý nghĩa nghiệp vụ** lẫn cấu trúc kỹ thuật.

Bài học thuộc chương **Nền tảng** của mô-đun **DATA_QUALITY**. Chất lượng được xem xét qua sáu chiều: **đầy đủ (completeness), hợp lệ (validity), chính xác (accuracy), nhất quán (consistency), duy nhất (uniqueness) và kịp thời (timeliness)**. Người học sẽ dùng data profiling, SQL và một ví dụ Java để xác định dữ liệu lỗi, đặt chỉ số, đối soát sau biến đổi và thiết kế điểm chặn chất lượng trong pipeline.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt kiểm soát chất lượng **tại nguồn**, **ở vùng tiếp nhận** và **sau biến đổi**.
2. Viết quy tắc đo chất lượng theo hợp đồng dữ liệu và ý nghĩa của từng trường.
3. Phát hiện mất bản ghi, nhân bản do JOIN, sai quy đổi, sai ngày và độ trễ sau xử lý.
4. Đối soát đầu vào với đầu ra theo **cùng phạm vi, cùng thời điểm và cùng mức hạt dữ liệu**.
5. Quyết định trường hợp nào cần chặn pipeline, cách ly bản ghi, cảnh báo hoặc gửi lỗi về hệ thống nguồn.

## 2. Hai điểm kiểm tra trả lời hai câu hỏi khác nhau

**Chất lượng tại nguồn (source data quality)** là chất lượng của dữ liệu do hệ thống tạo ra hoặc cung cấp, trước khi các phép làm sạch và biến đổi có thể che khuất lỗi. Nguồn có thể là biểu mẫu, cơ sở dữ liệu giao dịch, API, file đối tác hay luồng sự kiện. Việc đo có thể thực hiện ngay trong ứng dụng nguồn hoặc tại vùng tiếp nhận (*landing/raw*) bằng bản sao còn giữ nguyên thông tin gốc.

**Chất lượng sau biến đổi (post-transformation data quality)** là chất lượng của tập dữ liệu đã trải qua lọc, chuẩn hóa, JOIN, ánh xạ, khử trùng lặp, quy đổi đơn vị hoặc tổng hợp. Nó cần thỏa **hợp đồng đầu ra** và các bất biến giữa đầu vào với đầu ra. Một pipeline chạy thành công về mặt kỹ thuật chưa chứng minh kết quả đúng.

| Khía cạnh | Tại nguồn | Sau biến đổi |
|---|---|---|
| Câu hỏi | Bản ghi nguồn có đủ, hợp lệ và đáng tin không? | Phép biến đổi có tạo ra kết quả đúng, đủ và không phát sinh lỗi không? |
| Đối tượng | Trường gốc, khóa nghiệp vụ, sự kiện, thời gian ghi nhận | Bảng đích, khóa và mức hạt đích, giá trị suy diễn, quan hệ giữa các bảng |
| Lỗi điển hình | Thiếu mã đơn, số tiền âm trái quy tắc, giá trị ngoài miền, sự kiện đến trễ | JOIN làm nhân dòng, lọc nhầm đơn, chuyển múi giờ sai ngày, tính tiền sai tỷ giá |
| Bằng chứng | Profiling, quy tắc nhập liệu, hợp đồng nguồn, log sự kiện | Kiểm tra schema đích, khóa, đối soát số lượng/giá trị, kiểm tra quan hệ và logic nghiệp vụ |
| Hành động | Chặn tại nguồn, gửi phản hồi, cách ly bản ghi, yêu cầu sửa từ chủ nguồn | Dừng phát hành bảng đích, sửa logic/reference data, chạy lại batch và đối soát |

Một lỗi xuất hiện ở bảng đích **không nhất thiết** do phép biến đổi gây ra. Khi điều tra, luôn lưu dấu vết từ bản ghi đích về bản ghi nguồn và các phiên bản quy tắc đã áp dụng.

## 3. Tình huống xuyên suốt: pipeline đơn hàng

Một hệ thống bán hàng cung cấp ảnh chụp các đơn hàng cho pipeline:

```text
Ứng dụng bán hàng
    │
    ▼
raw_orders ──[kiểm tra tại nguồn]──► quarantine_orders (bản ghi lỗi)
    │                                   └─► phản hồi chủ dữ liệu nguồn
    ▼
stg_orders_accepted ──[JOIN tỷ giá, chuẩn hóa ngày, quy đổi tiền]
    │
    ▼
fact_orders ──[kiểm tra sau biến đổi]──► báo cáo / dashboard
    │
    └──► nếu không đạt: giữ bản phát hành trước, cảnh báo, sửa và chạy lại
```

**Hợp đồng dữ liệu của ví dụ**:

- `raw_orders(order_id, customer_id, amount, currency, order_ts, updated_at, ingested_at, status)` lưu ảnh chụp của **một kỳ xử lý**; mỗi `order_id` hợp lệ chỉ có một bản ghi. Nếu thực tế dùng CDC nhiều phiên bản đơn, phải đổi khóa kiểm tra tại nguồn thành khóa sự kiện/phiên bản phù hợp, rồi xác định rõ quy tắc chọn phiên bản mới nhất.
- `amount` là số tiền đơn hàng gốc kiểu `NUMERIC`, không âm; `currency` thuộc `VND` hoặc `USD`; `order_ts` là thời điểm có múi giờ (`TIMESTAMPTZ`). Hoàn tiền được lưu bằng nghiệp vụ riêng, nên không dùng số tiền âm để biểu diễn hoàn tiền trong ví dụ.
- `fx_rates(currency, rate_date, vnd_per_unit)` chứa tỷ giá VND cho mỗi đơn vị tiền, có đúng **một** dòng trên mỗi cặp `(currency, rate_date)`; tỷ giá VND/VND bằng 1. Ngày áp tỷ giá là ngày đơn hàng theo múi giờ `Asia/Ho_Chi_Minh`.
- `stg_orders_accepted` chỉ gồm đơn hợp lệ, đã qua kiểm tra và trong cùng kỳ xử lý; có một dòng trên mỗi `order_id`.
- `fact_orders(order_id, customer_id, order_date, amount_vnd, status, source_updated_at, loaded_at)` có một dòng trên mỗi đơn được chấp nhận, tiền ở VND làm tròn hai chữ số thập phân.

Hợp đồng này là **giả định nghiệp vụ cho bài thực hành**, không phải quy tắc phổ quát cho mọi hệ thống thương mại điện tử. Các điều kiện về trạng thái đơn, hoàn tiền, hủy đơn và lịch tỷ giá phải được chủ nghiệp vụ xác nhận trong hệ thống thật.

## 4. Đánh giá chất lượng tại nguồn

### 4.1. Profiling trước khi đặt ngưỡng

Data profiling giúp hiểu phân bố dữ liệu, tỷ lệ thiếu, giá trị khác thường, trùng khóa và độ mới. Ví dụ sau dùng cú pháp **PostgreSQL 15+**; bảng `raw_orders` chứa dữ liệu của kỳ đang kiểm tra:

```sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR btrim(order_id) = ''
    ) AS missing_order_id,
    COUNT(*) FILTER (
        WHERE customer_id IS NULL OR btrim(customer_id) = ''
    ) AS missing_customer_id,
    COUNT(*) FILTER (
        WHERE amount IS NULL OR amount < 0
    ) AS invalid_amount,
    COUNT(*) FILTER (
        WHERE currency IS NULL OR currency NOT IN ('VND', 'USD')
    ) AS invalid_currency,
    COUNT(*) FILTER (
        WHERE order_ts IS NULL OR updated_at IS NULL
    ) AS missing_business_time,
    MIN(amount) AS min_amount,
    MAX(amount) AS max_amount,
    MAX(ingested_at) AS latest_ingested_at
FROM raw_orders;
```

Đây là **số lỗi theo từng quy tắc**, có thể cùng đếm một dòng nhiều lần. Muốn tính *tỷ lệ bản ghi bị lỗi*, cần gom các điều kiện thành một cờ cho mỗi dòng rồi đếm các dòng có ít nhất một lỗi. Với mẫu số bằng 0, không được mặc định xem tỷ lệ lỗi là 0%; cần đánh dấu kỳ không có dữ liệu để kiểm tra riêng.

Kiểm tra trùng khóa nghiệp vụ bằng một truy vấn riêng, tránh đếm giá trị `NULL` như một khóa hợp lệ:

```sql
SELECT order_id, COUNT(*) AS occurrences
FROM raw_orders
WHERE order_id IS NOT NULL AND btrim(order_id) <> ''
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, order_id;
```

Khi đánh giá **chính xác**, không thể chỉ kiểm tra `amount >= 0` rồi kết luận số tiền đúng. Cần so với nguồn có thẩm quyền như chứng từ thanh toán hoặc tổng chi tiết đơn hàng, đồng thời định nghĩa rõ thuế, phí vận chuyển và giảm giá được tính ở đâu.

### 4.2. Kiểm tra độ mới và bối cảnh nghiệp vụ

`ingested_at` đo thời điểm bản ghi đến vùng tiếp nhận; `updated_at` phản ánh thời điểm nguồn cập nhật. Hai trường này trả lời hai câu hỏi khác nhau:

```sql
SELECT
    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MAX(ingested_at))) / 60
        AS minutes_since_last_ingest,
    EXTRACT(EPOCH FROM (CURRENT_TIMESTAMP - MAX(updated_at))) / 60
        AS minutes_since_last_source_update
FROM raw_orders;
```

Nếu nguồn không phát sinh đơn mới, thời gian từ lần cập nhật cuối tăng lên **không tự động** có nghĩa pipeline trễ. Trong trường hợp đó, dùng heartbeat/manifest của nguồn, lịch kỳ xử lý hoặc watermark sự kiện được thỏa thuận. Đồng thời phân biệt *thời điểm sự kiện xảy ra* (`order_ts`), *nguồn cập nhật* (`updated_at`) và *pipeline nhận được* (`ingested_at`), vì chúng phục vụ SLA khác nhau.

## 5. Kiểm soát chất lượng sau biến đổi

Một bản ghi nguồn hợp lệ vẫn có thể trở thành dữ liệu đích sai do logic xử lý. Ví dụ:

- Một đơn USD có tỷ giá khớp hai dòng → `JOIN` sinh hai đơn ở bảng đích.
- Pipeline dùng UTC để lấy `order_date`, trong khi nghiệp vụ dùng ngày Việt Nam → đơn gần nửa đêm bị ghi sai ngày.
- `INNER JOIN` với bảng tỷ giá thiếu ngày → đơn bị mất âm thầm.
- Pipeline làm tròn trước khi nhân tỷ giá, hoặc lấy tỷ giá ngày chạy thay vì ngày đơn → số tiền VND sai.
- Một bộ lọc `status` thay đổi nhưng không được cập nhật trong hợp đồng → số đơn chấp nhận giảm bất thường.

### 5.1. Kiểm tra bảng tham chiếu trước JOIN

```sql
-- Mỗi (currency, rate_date) phải có đúng một tỷ giá.
SELECT currency, rate_date, COUNT(*) AS matches
FROM fx_rates
GROUP BY currency, rate_date
HAVING COUNT(*) <> 1;

-- Không có dòng tỷ giá tương ứng thì phải báo lỗi/cách ly,
-- không âm thầm bỏ đơn bằng INNER JOIN.
SELECT s.order_id, s.currency, s.order_ts
FROM stg_orders_accepted AS s
LEFT JOIN fx_rates AS r
    ON r.currency = s.currency
   AND r.rate_date =
       (s.order_ts AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
WHERE r.currency IS NULL;
```

Trong sản xuất, nên có ràng buộc `UNIQUE(currency, rate_date)` và điều kiện `vnd_per_unit > 0` ở bảng tỷ giá, cộng với chính sách xác thực nguồn tỷ giá. JOIN đúng số dòng không đảm bảo tỷ giá bản thân nó chính xác.

### 5.2. Kiểm tra khóa, trường bắt buộc và số lượng

```sql
SELECT
    COUNT(*) AS target_rows,
    COUNT(*) FILTER (
        WHERE order_id IS NULL OR customer_id IS NULL
           OR order_date IS NULL OR amount_vnd IS NULL
    ) AS incomplete_rows,
    COUNT(order_id) - COUNT(DISTINCT order_id)
        AS duplicate_non_null_order_ids,
    COUNT(*) FILTER (WHERE amount_vnd < 0) AS negative_amount_rows
FROM fact_orders;
```

Đối soát **trên cùng một kỳ dữ liệu**, giả sử `stg_orders_accepted` và `fact_orders` đều chỉ chứa snapshot hiện tại và mỗi đơn hợp lệ phải xuất hiện đúng một lần ở đích:

```sql
WITH expected AS (
    SELECT COUNT(*) AS n FROM stg_orders_accepted
),
actual AS (
    SELECT COUNT(*) AS n,
           COUNT(DISTINCT order_id) AS unique_n
    FROM fact_orders
)
SELECT
    expected.n AS accepted_orders,
    actual.n AS target_rows,
    actual.unique_n AS distinct_target_orders,
    actual.n - expected.n AS row_count_difference
FROM expected CROSS JOIN actual;
```

Đếm dòng bằng nhau **chưa đủ**: một đơn bị mất có thể được bù bởi một đơn bị lặp. Cần kiểm tra tập khóa hai chiều:

```sql
-- Có ở đầu vào hợp lệ nhưng thiếu ở đầu ra.
SELECT s.order_id
FROM stg_orders_accepted AS s
LEFT JOIN fact_orders AS f ON f.order_id = s.order_id
WHERE f.order_id IS NULL;

-- Có ở đầu ra nhưng không có ở đầu vào hợp lệ.
SELECT f.order_id
FROM fact_orders AS f
LEFT JOIN stg_orders_accepted AS s ON s.order_id = f.order_id
WHERE s.order_id IS NULL;
```

Nếu bảng đích lưu lịch sử nhiều kỳ, phải lọc bằng `batch_id`/watermark hoặc khoảng thời gian đã chốt trước khi đối soát. Không so số dòng toàn bộ lịch sử với một kỳ dữ liệu đầu vào.

### 5.3. Kiểm tra công thức, tính nhất quán và tính kịp thời

Kiểm tra giá trị VND với công thức đã được chủ nghiệp vụ duyệt: **tiền VND = ROUND(tiền gốc × tỷ giá tại ngày đơn hàng theo giờ Việt Nam, 2)**.

```sql
SELECT
    f.order_id,
    f.amount_vnd AS actual_vnd,
    ROUND(s.amount * r.vnd_per_unit, 2) AS expected_vnd
FROM fact_orders AS f
JOIN stg_orders_accepted AS s ON s.order_id = f.order_id
JOIN fx_rates AS r
    ON r.currency = s.currency
   AND r.rate_date =
       (s.order_ts AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
WHERE f.amount_vnd IS DISTINCT FROM
      ROUND(s.amount * r.vnd_per_unit, 2);
```

Truy vấn trên phải đi cùng các kiểm tra **khóa đích, tỷ giá duy nhất và tỷ giá không thiếu** ở những mục trước; nếu không, JOIN có thể che khuất những bản ghi không có đối sánh. Để xác minh độ chính xác thực sự, tỷ giá tham chiếu cũng cần được đối chiếu định kỳ với nguồn có thẩm quyền độc lập.

Kiểm tra ngày bằng so sánh `fact_orders.order_date` với ngày tính từ `order_ts` theo múi giờ được quy định. Kiểm tra độ trễ dữ liệu trực tiếp từ hai dấu thời gian:

```sql
SELECT
    COUNT(*) FILTER (
        WHERE source_updated_at IS NULL OR loaded_at IS NULL
    ) AS missing_timestamps,
    COUNT(*) FILTER (
        WHERE loaded_at - source_updated_at > INTERVAL '15 minutes'
    ) AS late_rows
FROM fact_orders;
```

Mốc **15 phút chỉ là ví dụ SLA**, thích hợp cho pipeline gần thời gian thực có đồng hồ nguồn tin cậy. Khi nạp dữ liệu lịch sử (*backfill*) hoặc xử lý sự kiện đến muộn theo thiết kế, cần SLA, watermark và cách tách số liệu riêng để tránh cảnh báo sai.

## 6. Minh họa xử lý bản ghi lỗi bằng Java

SQL phù hợp để đo và đối soát tập dữ liệu; kiểm tra ngay tại dịch vụ tiếp nhận bằng Java giúp phản hồi sớm cho bản ghi không hợp lệ. Đoạn sau dùng **Java 17+** và trả về danh sách mã lỗi; không tự âm thầm sửa dữ liệu gốc:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public final class OrderQuality {
    public record RawOrder(
        String orderId,
        String customerId,
        BigDecimal amount,
        String currency,
        Instant orderTs
    ) {}

    public static List<String> validateSource(RawOrder row) {
        List<String> errors = new ArrayList<>();
        if (row.orderId() == null || row.orderId().isBlank())
            errors.add("ORDER_ID_REQUIRED");
        if (row.customerId() == null || row.customerId().isBlank())
            errors.add("CUSTOMER_ID_REQUIRED");
        if (row.amount() == null
                || row.amount().compareTo(BigDecimal.ZERO) < 0)
            errors.add("INVALID_AMOUNT");
        if (row.currency() == null
                || !Set.of("VND", "USD").contains(row.currency()))
            errors.add("UNSUPPORTED_CURRENCY");
        if (row.orderTs() == null)
            errors.add("ORDER_TIME_REQUIRED");
        return errors;
    }
}
```

Mỗi lần kiểm tra nên lưu `batch_id`/`event_id`, `rule_id`, mã nguồn bản ghi, lý do lỗi, phiên bản quy tắc và thời gian phát hiện vào vùng cách ly có phân quyền. Tránh ghi toàn bộ dữ liệu cá nhân vào log. Việc loại bỏ, sửa hoặc nạp lại bản ghi cần có quy tắc rõ ràng: ví dụ `INVALID_AMOUNT` gửi về chủ nguồn xác nhận, còn thiếu tỷ giá cần khắc phục bảng tham chiếu rồi chạy lại phép JOIN.

## 7. Chỉ số, ngưỡng và điểm chặn chất lượng

| Chỉ số | Cách tính hoặc điều kiện | Vị trí | Phản ứng ví dụ |
|---|---|---|---|
| Tỷ lệ bản ghi nguồn không hợp lệ | Số dòng vi phạm ít nhất một quy tắc / tổng dòng nguồn | Raw / tiếp nhận | Cách ly và gửi lỗi về chủ nguồn; cảnh báo nếu vượt ngưỡng |
| Tỷ lệ khóa nguồn trùng | Số dòng dư theo khóa đã thống nhất / số dòng có khóa hợp lệ | Nguồn | Chặn kỳ dữ liệu nếu hợp đồng yêu cầu khóa duy nhất |
| Mức phủ tỷ giá | Số đơn hợp lệ tìm được đúng một tỷ giá / số đơn hợp lệ cần quy đổi | Trước hoặc sau JOIN | Chặn phát hành nếu thiếu hay có nhiều tỷ giá |
| Độ bảo toàn bản ghi | Số đơn đích so với số đơn được chấp nhận, kèm đối chiếu tập khóa | Sau biến đổi | Chặn khi thiếu, thừa hoặc lặp khóa |
| Tỷ lệ sai tiền quy đổi | Số đơn đích lệch công thức chuẩn / số đơn đã đối soát | Sau biến đổi | Chặn dữ liệu phục vụ báo cáo tài chính |
| Độ trễ từ nguồn đến đích | `loaded_at - source_updated_at`, đo p95/p99 và tỷ lệ vượt SLA | Sau biến đổi | Cảnh báo/vượt ngưỡng theo hợp đồng |

Những ngưỡng như **0 bản ghi trùng** hay **0 đơn sai tiền** có thể là yêu cầu bắt buộc của fact tài chính; ngưỡng cảnh báo độ trễ hoặc tỷ lệ thiếu trường tùy độ rủi ro và thỏa thuận với chủ nghiệp vụ. Không lấy một con số cho tất cả nguồn dữ liệu.

Quy trình tại mỗi điểm kiểm tra nên là:

1. **Định nghĩa hợp đồng:** chủ sở hữu, mức hạt, khóa, trường bắt buộc, thời gian, quy tắc nghiệp vụ, SLA và ngưỡng.
2. **Đo trước và sau:** lưu số liệu theo kỳ/batch, tên nguồn, phiên bản pipeline, phiên bản quy tắc; lấy đường cơ sở để nhận diện đột biến.
3. **Phân loại:** lỗi bắt buộc phải dừng, lỗi cách ly từng dòng, hoặc cảnh báo có thể phát hành; ghi rõ ai phê duyệt ngoại lệ.
4. **Sửa đúng lớp:** sửa nguồn nếu dữ liệu đầu vào sai; sửa logic, bảng tham chiếu hoặc lịch xử lý nếu lỗi do biến đổi.
5. **Chạy lại có kiểm soát:** đảm bảo nạp lại idempotent, không tạo bản ghi trùng; kiểm tra lại các bất biến và ghi nhận kết quả.

Nên theo dõi dashboard theo thời gian để thấy tỷ lệ lỗi tăng đột ngột, thiếu dữ liệu theo từng nguồn/nhóm khách hàng, drift schema, lịch nạp thất bại và độ trễ. Mỗi cảnh báo nên có **rule ID, kỳ dữ liệu, số bản ghi ảnh hưởng, liên kết tới run và người chịu trách nhiệm** để điều tra được.

## 8. Ví dụ điều tra: nguồn đạt nhưng đầu ra không đạt

Trong một kỳ xử lý có **1.000** bản ghi nguồn: **10** bản ghi vi phạm quy tắc nguồn và được cách ly; **990** bản ghi vào `stg_orders_accepted`. Vì bảng `fx_rates` có hai dòng cho cùng một cặp tiền tệ/ngày, hai đơn hàng mỗi đơn khớp hai tỷ giá. Kết quả `fact_orders` có **992 dòng** nhưng chỉ **990 `order_id` khác nhau**.

Kết quả chẩn đoán:

- Kiểm tra nguồn phát hiện và cách ly 10 bản ghi lỗi như thiết kế.
- Kiểm tra sau biến đổi phát hiện `target_rows = 992` khác `accepted_orders = 990` và có hai bản ghi dư theo khóa.
- Truy vấn tính duy nhất của `fx_rates` chỉ ra cặp tỷ giá bị lặp, từ đó xác định nguyên nhân JOIN làm nhân bản.
- Cách khắc phục là sửa/xác thực bảng tỷ giá, bổ sung ràng buộc khóa, xây lại đúng kỳ dữ liệu theo cách idempotent và chạy lại đối soát số lượng, tập khóa, số tiền.

Không nên giải quyết bằng `SELECT DISTINCT` ở bảng đích một cách tùy tiện: hai dòng đã nhân bản có thể khác tiền quy đổi, và cách đó che giấu vấn đề của dữ liệu tham chiếu.

## 9. Bài thực hành tự kiểm tra

Giả sử hệ thống có ba đơn hợp lệ trong `stg_orders_accepted`:

| order_id | amount | currency | order_ts (UTC) |
|---|---:|---|---|
| O-101 | 100.00 | USD | 2026-11-10 16:30:00+00 |
| O-102 | 200000.00 | VND | 2026-11-10 08:00:00+00 |
| O-103 | 50.00 | USD | 2026-11-10 17:30:00+00 |

Bảng `fx_rates` có tỷ giá USD ngày **10/11/2026** là **25.000 VND/USD**, ngày **11/11/2026** là **25.100 VND/USD**, và VND ở cả hai ngày là **1**. Hãy xác định `order_date` và `amount_vnd` cho từng đơn; sau đó tưởng tượng tỷ giá USD ngày 11/11 bị lặp thành hai dòng và nêu hai kiểm tra nào phát hiện lỗi.

<details>
<summary>Đáp án và giải thích</summary>

Múi giờ Việt Nam là UTC+7: O-101 có ngày địa phương 10/11 và tiền **2.500.000 VND**; O-102 có ngày 10/11 và tiền **200.000 VND**; O-103 rơi vào **00:30 ngày 11/11**, nên tiền là **1.255.000 VND**. Nếu tỷ giá USD ngày 11/11 bị lặp, truy vấn `GROUP BY currency, rate_date HAVING COUNT(*) > 1` phát hiện tại bảng tham chiếu; kiểm tra số dòng/khóa duy nhất của `fact_orders` phát hiện đơn O-103 bị nhân đôi sau JOIN.

</details>

## 10. Ghi nhớ khi thiết kế hệ thống

**Tại nguồn**, hãy kiểm tra hợp đồng đầu vào và giữ bằng chứng về dữ liệu gốc. **Sau biến đổi**, hãy kiểm tra hợp đồng đầu ra và các bất biến xuyên suốt như tính bảo toàn bản ghi, duy nhất, công thức tiền và múi giờ. Một lớp kiểm tra không thay thế cho lớp kia. Chất lượng dữ liệu thực sự chỉ được kiểm soát khi mỗi lỗi có chỉ số phát hiện, nguồn gốc truy vết, người chịu trách nhiệm và quy trình sửa/chạy lại được xác minh.
