# Phát hiện, ngăn ngừa và khắc phục lỗi dữ liệu

## Mục tiêu bài học

Trong module **DATA_QUALITY**, chất lượng dữ liệu được đánh giá theo **độ đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**. Một cột có đúng kiểu dữ liệu vẫn có thể chứa giá trị sai; một pipeline chạy thành công vẫn có thể giao dữ liệu không đáng tin cậy cho báo cáo và ứng dụng.

Sau bài học, người học có thể:

1. Phân biệt lỗi thực sự, giá trị bất thường và thay đổi nghiệp vụ hợp lệ.
2. Dùng **data profiling** và quy tắc đo được để phát hiện lỗi theo sáu chiều chất lượng.
3. Đặt kiểm soát tại nguồn, trong pipeline và tại nơi tiêu thụ để giảm lỗi tái diễn.
4. Cách ly, sửa, nạp lại và đối soát dữ liệu có lỗi mà vẫn giữ được dấu vết xử lý.
5. Triển khai các phép kiểm tra minh họa bằng **PostgreSQL** và **Java**, đồng thời theo dõi tỷ lệ lỗi và độ trễ.

## 1. Hiểu đúng về lỗi dữ liệu

Giả sử hệ thống thương mại điện tử chuyển đơn hàng từ dịch vụ giao dịch sang kho dữ liệu. Bản ghi có các trường: mã đơn hàng, mã khách hàng, số tiền, đơn vị tiền tệ, trạng thái, thời điểm tạo đơn và thời điểm nhận vào pipeline.

Một số tình huống thường gặp:

- Mã khách hàng rỗng khiến không thể tổng hợp doanh thu theo khách hàng.
- Số tiền bằng âm hoặc trạng thái không thuộc danh mục được phép khiến bản ghi vi phạm quy tắc nghiệp vụ.
- Mã đơn hàng xuất hiện hai lần trong cùng một lần nạp khiến tổng doanh thu có thể bị tính đôi.
- Số tiền trong đơn hàng là 70.000 VND nhưng hệ thống thanh toán xác nhận 75.000 VND: hai giá trị đều đúng định dạng nhưng ít nhất một nguồn không phản ánh đúng giao dịch.
- Sự kiện được tạo lúc 06:30 nhưng đến 09:50 mới được xử lý: dữ liệu đến muộn, ảnh hưởng đến báo cáo gần thời gian thực.

**Lỗi dữ liệu** là sự vi phạm một yêu cầu đã xác định rõ về cấu trúc, miền giá trị, quan hệ, ngữ nghĩa hoặc thời gian. **Bất thường** là dấu hiệu lệch khỏi mẫu thông thường, cần điều tra trước khi kết luận là lỗi. Ví dụ, doanh số tăng gấp ba có thể do chiến dịch khuyến mại hợp lệ.

Không có một quy tắc chất lượng chung cho mọi dữ liệu. Phải xác định dữ liệu dùng để làm gì, ai sở hữu và tiêu chuẩn chấp nhận cụ thể. Trường `customer_id` có thể bắt buộc với đơn đã thanh toán nhưng được phép rỗng với giỏ hàng của khách chưa đăng nhập. Điều kiện kiểm tra phải gắn với trạng thái nghiệp vụ tương ứng.

## 2. Sáu chiều chất lượng và cách đo

| Chiều | Câu hỏi cần trả lời | Ví dụ quy tắc | Chỉ số gợi ý |
| --- | --- | --- | --- |
| **Đầy đủ (completeness)** | Có đủ trường hoặc đủ bản ghi cần thiết không? | Đơn đã thanh toán phải có `order_id` và `customer_id`. | Tỷ lệ bản ghi thiếu trường bắt buộc; số phân vùng/ngày bị thiếu. |
| **Hợp lệ (validity)** | Giá trị có tuân thủ miền và quy tắc không? | `amount > 0`, `status` thuộc danh mục cho phép. | Tỷ lệ bản ghi vi phạm từng quy tắc. |
| **Chính xác (accuracy)** | Giá trị có phản ánh thực tế hoặc nguồn xác thực không? | Số tiền đã thanh toán khớp sổ giao dịch sau đối soát. | Tỷ lệ/số tiền chênh lệch so với nguồn có thẩm quyền. |
| **Nhất quán (consistency)** | Các dữ liệu liên quan có cùng một ý nghĩa và không mâu thuẫn không? | Mã tiền tệ, trạng thái và số dư thống nhất giữa các bảng/hệ thống tại cùng mốc thời gian. | Tỷ lệ bất đồng giữa các bảng, số vi phạm quan hệ. |
| **Duy nhất (uniqueness)** | Một thực thể có bị đếm thành nhiều bản ghi ngoài ý muốn không? | Một `order_id` chỉ có một bản ghi hiện hành trong bảng đơn hàng chuẩn hóa. | Số khóa trùng; tỷ lệ bản ghi thuộc nhóm trùng. |
| **Kịp thời (timeliness)** | Dữ liệu đến và được cập nhật đủ sớm cho nhu cầu sử dụng không? | 99% sự kiện đơn hàng được nhận trong 30 phút. | Độ trễ sự kiện → nhận (p95/p99); độ mới của bảng; số lô đến trễ. |

Hai điểm dễ nhầm:

- **Hợp lệ khác chính xác**: `amount = 70000` là số dương hợp lệ nhưng vẫn sai nếu giao dịch thực tế là 75.000.
- **Đầy đủ theo trường khác đầy đủ theo tập**: 0% giá trị `NULL` không chứng minh đã nhận đủ 10.000 đơn hàng kỳ vọng. Cần so số lượng theo nguồn, phân vùng, khoảng thời gian hoặc danh sách khóa.

Ngưỡng chất lượng phải được gắn với **mức độ ảnh hưởng**. Một giao dịch thiếu mã đơn hàng có thể là lỗi nghiêm trọng phải chặn nạp, trong khi một sự kiện đến chậm vài phút có thể chỉ cần cảnh báo. Đừng chọn ngưỡng dựa trên thói quen; hãy dựa vào yêu cầu sử dụng dữ liệu và chi phí xử lý sai.

## 3. Phát hiện lỗi bằng data profiling và kiểm tra quy tắc

### 3.1. Bắt đầu bằng hồ sơ dữ liệu (data profiling)

Trước khi viết kiểm tra, hãy quan sát dữ liệu thực tế theo **nguồn, lô, phân vùng thời gian và phiên bản schema**:

- **Cấu trúc:** kiểu cột, cột bắt buộc, các biến thể định dạng, giá trị rỗng/`NULL`.
- **Phân bố:** giá trị nhỏ nhất/lớn nhất, các giá trị phổ biến, độ lệch, sự dịch chuyển so với lịch sử.
- **Khóa và quan hệ:** số khóa phân biệt, nhóm trùng, khóa ngoại không tìm thấy đối tượng tham chiếu.
- **Khối lượng:** số bản ghi nhận được so với số bản ghi nguồn công bố; sự thiếu hụt theo giờ/ngày.
- **Thời gian:** mốc sự kiện nhỏ nhất/lớn nhất, mốc nhận mới nhất, độ trễ nhận, độ trễ cập nhật.

Đo theo từng lô giúp tránh che khuất sự cố: tỷ lệ lỗi 0,1% trong cả tháng có thể ẩn một lô hôm nay bị lỗi 50%.

### 3.2. Bộ dữ liệu thực hành

Ví dụ dưới đây sử dụng **PostgreSQL**. Các dấu thời gian đều theo **UTC** để không lẫn múi giờ; trong hệ thống thật nên sử dụng `timestamptz` và ghi rõ múi giờ, thời điểm chốt số liệu và SLA.

~~~sql
CREATE TEMP TABLE raw_orders (
    ingest_row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id      text NOT NULL,
    order_id      text,
    customer_id   text,
    amount        numeric(14, 2),
    currency      text,
    status        text,
    created_at    timestamptz,
    ingested_at   timestamptz
);

INSERT INTO raw_orders
    (batch_id, order_id, customer_id, amount, currency, status,
     created_at, ingested_at)
VALUES
    ('b001', 'ORD-001', 'CUS-01', 120000, 'VND', 'PAID',
     '2026-12-10T08:00:00Z', '2026-12-10T08:05:00Z'),
    ('b001', 'ORD-002', 'CUS-02', -50000, 'VND', 'PAID',
     '2026-12-10T08:10:00Z', '2026-12-10T08:11:00Z'),
    ('b001', 'ORD-003', 'CUS-03', 80000, 'VND', 'UNKNOWN',
     '2026-12-10T08:12:00Z', '2026-12-10T08:14:00Z'),
    ('b001', 'ORD-001', 'CUS-01', 120000, 'VND', 'PAID',
     '2026-12-10T08:00:00Z', '2026-12-10T08:05:00Z'),
    ('b001', 'ORD-004', '', 300000, 'VND', 'PAID',
     '2026-12-10T08:20:00Z', '2026-12-10T08:21:00Z'),
    ('b001', 'ORD-005', 'CUS-05', 100000, 'VND', 'PAID',
     '2026-12-10T06:30:00Z', '2026-12-10T09:50:00Z'),
    ('b001', 'ORD-006', 'CUS-06', 200000, 'VND', 'PAID',
     '2026-12-10T11:00:00Z', '2026-12-10T09:55:00Z'),
    ('b001', NULL, 'CUS-07', 90000, 'VND', 'PAID',
     '2026-12-10T09:00:00Z', '2026-12-10T09:02:00Z'),
    ('b001', 'ORD-007', 'CUS-08', 70000, 'VND', 'PAID',
     '2026-12-10T09:30:00Z', '2026-12-10T09:35:00Z');
~~~

Từ bảng nguồn thô, chạy profiling để biết mức độ thiếu dữ liệu, miền giá trị và độ phủ khóa:

~~~sql
SELECT
    batch_id,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(order_id), '') IS NULL
    ) AS missing_order_id,
    COUNT(*) FILTER (
        WHERE NULLIF(BTRIM(customer_id), '') IS NULL
    ) AS missing_customer_id,
    COUNT(*) FILTER (
        WHERE amount IS NULL OR amount <= 0
    ) AS invalid_amount,
    COUNT(DISTINCT NULLIF(UPPER(BTRIM(order_id)), ''))
        AS distinct_nonblank_order_ids,
    MIN(created_at) AS oldest_event_time,
    MAX(ingested_at) AS latest_ingest_time
FROM raw_orders
GROUP BY batch_id;
~~~

Kết quả profiling là **tín hiệu** để thiết kế luật, không phải phán quyết tự động. Ví dụ, số khóa phân biệt nhỏ hơn tổng số dòng có thể do cập nhật đơn hàng theo mô hình CDC (*change data capture*), chứ không nhất thiết là trùng lỗi. Cần định nghĩa hạt dữ liệu (*grain*): một dòng là **một đơn hàng hiện hành**, **một phiên bản đơn**, hay **một sự kiện thay đổi**?

### 3.3. Tạo bộ kiểm tra có mã lỗi rõ ràng

Với bài thực hành, ta quy ước mỗi `order_id` chỉ xuất hiện **một lần trong lô b001**; trạng thái hợp lệ gồm `NEW`, `PAID`, `CANCELLED`; bản ghi đến sau sự kiện trên 30 phút là đến muộn; thời điểm sự kiện đi trước thời điểm chốt quá 5 phút là bất thường đồng hồ.

~~~sql
CREATE TEMP VIEW order_violations AS
WITH tagged AS (
    SELECT
        r.*,
        COUNT(*) OVER (
            PARTITION BY batch_id, NULLIF(UPPER(BTRIM(order_id)), '')
        ) AS copies_in_batch
    FROM raw_orders r
)
SELECT ingest_row_id, batch_id, order_id, 'MISSING_ORDER_ID' AS rule_code
FROM tagged
WHERE NULLIF(BTRIM(order_id), '') IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'MISSING_CUSTOMER_ID'
FROM tagged
WHERE NULLIF(BTRIM(customer_id), '') IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'INVALID_AMOUNT'
FROM tagged
WHERE amount IS NULL OR amount <= 0

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'INVALID_STATUS'
FROM tagged
WHERE status IS NULL OR status NOT IN ('NEW', 'PAID', 'CANCELLED')

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'DUPLICATE_ORDER_ID'
FROM tagged
WHERE NULLIF(BTRIM(order_id), '') IS NOT NULL
  AND copies_in_batch > 1

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'MISSING_EVENT_TIME'
FROM tagged
WHERE created_at IS NULL OR ingested_at IS NULL

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'EVENT_IN_FUTURE'
FROM tagged
WHERE created_at > TIMESTAMPTZ '2026-12-10 10:05:00+00'

UNION ALL
SELECT ingest_row_id, batch_id, order_id, 'LATE_ARRIVAL'
FROM tagged
WHERE ingested_at - created_at > INTERVAL '30 minutes';
~~~

Một dòng có thể vi phạm nhiều luật, nên **số vi phạm** và **số dòng bị lỗi** là hai đại lượng khác nhau. Đếm cả hai:

~~~sql
SELECT rule_code, COUNT(*) AS violations
FROM order_violations
GROUP BY rule_code
ORDER BY violations DESC, rule_code;

WITH total AS (
    SELECT COUNT(*) AS row_count FROM raw_orders
),
bad AS (
    SELECT COUNT(DISTINCT ingest_row_id) AS bad_row_count
    FROM order_violations
)
SELECT
    total.row_count,
    bad.bad_row_count,
    ROUND(100.0 * bad.bad_row_count / NULLIF(total.row_count, 0), 2)
        AS bad_row_percent
FROM total CROSS JOIN bad;
~~~

Trong dữ liệu mẫu, quy tắc trùng mã gắn cờ **2 dòng**, sáu quy tắc `MISSING_ORDER_ID`, `MISSING_CUSTOMER_ID`, `INVALID_AMOUNT`, `INVALID_STATUS`, `EVENT_IN_FUTURE` và `LATE_ARRIVAL` mỗi quy tắc gắn cờ **1 dòng**. Tổng cộng **8/9 dòng** bị ít nhất một lỗi theo các luật trong view. Quy tắc `MISSING_EVENT_TIME` chưa phát hiện lỗi ở lô này.

Một giá trị bất thường theo thời gian có thể do đồng hồ lệch, sự kiện được gửi lại hoặc dữ liệu hồi tố. Đặc biệt với dữ liệu streaming, sự kiện đến muộn không đồng nghĩa phải bỏ đi: có thể cần cho phép cửa sổ cập nhật và tính lại kết quả.

### 3.4. Đối soát để phát hiện lỗi chính xác

Không thể kiểm tra **accuracy** chỉ bằng `NOT NULL`, biểu thức chính quy hoặc phạm vi số. Cần một nguồn xác thực độc lập và đối soát đúng **khóa nghiệp vụ, thời điểm, loại tiền, đơn vị đo và trạng thái**.

Giả sử sổ giao dịch đã xác nhận hai số tiền thanh toán:

~~~sql
WITH payment_ledger(order_id, verified_paid_amount, currency) AS (
    VALUES
        ('ORD-001', 120000::numeric, 'VND'),
        ('ORD-007', 75000::numeric, 'VND')
)
SELECT
    r.ingest_row_id,
    r.order_id,
    r.amount AS order_amount,
    l.verified_paid_amount
FROM raw_orders AS r
JOIN payment_ledger AS l
  ON r.order_id = l.order_id
WHERE r.status = 'PAID'
  AND r.currency = l.currency
  AND r.amount IS DISTINCT FROM l.verified_paid_amount;
~~~

Truy vấn trả về `ORD-007` vì bảng đơn ghi 70.000 VND còn sổ xác nhận 75.000 VND. Đây là minh họa **không chính xác**, dù bản ghi vượt qua các kiểm tra về kiểu và miền giá trị.

Trong thực tế phải xác nhận sổ giao dịch là nguồn có thẩm quyền tại mốc đối soát. Một phép `INNER JOIN` chỉ so được những khóa khớp; cần có **kiểm tra riêng cho giao dịch không tìm thấy đối tượng đối soát** (thường dùng `LEFT JOIN`/`FULL OUTER JOIN`) và xử lý khác biệt do hoàn tiền, phí, thanh toán từng phần hoặc độ trễ đồng bộ.

## 4. Ngăn ngừa lỗi trước khi ảnh hưởng đến người dùng

Ngăn ngừa hiệu quả đòi hỏi kiểm soát theo nhiều lớp, với quy tắc **được định nghĩa một lần và áp dụng phù hợp tại từng điểm**.

| Điểm kiểm soát | Cách làm | Mục đích |
| --- | --- | --- |
| **Nơi phát sinh** | Kiểm tra dữ liệu nhập, schema, miền giá trị; dùng khóa và ràng buộc DB. | Chặn dữ liệu sai ngay khi tạo. |
| **Kết nối/ingest** | Xác thực schema/version, trường bắt buộc, định dạng thời gian; lưu metadata nguồn và batch. | Nhận biết thay đổi hợp đồng và sự cố vận chuyển. |
| **Raw/staging** | Lưu dữ liệu gốc có thể truy vết, chạy profiling và luật; ghi lỗi theo `rule_code`. | Giữ bằng chứng và phân loại lỗi trước khi biến đổi. |
| **Transform/curated** | Chuẩn hóa đơn vị, khóa, múi giờ; đối chiếu tham chiếu; khử trùng theo chính sách nghiệp vụ. | Tạo dữ liệu đáng tin cho sử dụng. |
| **Trước công bố** | Quality gate theo mức độ nghiêm trọng; đối soát số lượng, tiền, dữ liệu theo partition. | Tránh công bố kết quả lỗi. |
| **Sau công bố** | Theo dõi độ mới, phân bố, tỷ lệ vi phạm; cảnh báo và quy trình xử lý. | Phát hiện lỗi phát sinh muộn hoặc lọt qua kiểm tra. |

Ở bảng dữ liệu chuẩn hóa, một số bất biến có thể được khóa bằng constraint. Ví dụ bảng lưu **mỗi đơn hàng hiện hành đúng một dòng**:

~~~sql
CREATE TABLE clean_orders (
    order_id    text PRIMARY KEY,
    customer_id text NOT NULL CHECK (BTRIM(customer_id) <> ''),
    amount      numeric(14, 2) NOT NULL CHECK (amount > 0),
    currency    text NOT NULL CHECK (currency = 'VND'),
    status      text NOT NULL
                CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    created_at  timestamptz NOT NULL,
    ingested_at timestamptz NOT NULL
);
~~~

Đây là constraint cho **bảng chuẩn hóa của ví dụ**, không áp nguyên xi vào bảng raw: raw cần giữ được cả dòng lỗi để điều tra. `PRIMARY KEY` giúp chống trùng ở đích, nhưng nguồn vẫn phải được xử lý trùng trước khi ghi (đặc biệt nếu cùng một lệnh upsert chứa nhiều phiên bản của một khóa).

Các biện pháp phòng ngừa đáng áp dụng:

1. **Data contract có phiên bản:** định nghĩa tên, kiểu, tính bắt buộc, tập giá trị, ý nghĩa đơn vị, khóa nghiệp vụ, chủ sở hữu và quy trình thông báo khi schema thay đổi.
2. **Chính sách dữ liệu thiếu:** quyết định trường nào có thể suy ra, trường nào được phép rỗng và trường nào bắt buộc yêu cầu nguồn sửa. Không tự điền giá trị giả để làm đẹp tỷ lệ đầy đủ.
3. **Nạp lặp an toàn (idempotent):** gắn `event_id` hoặc khóa nguồn + phiên bản; xử lý retry không tạo thêm đơn hàng. Với CDC, xác định phiên bản mới nhất theo thứ tự sự kiện và quy tắc xóa/cập nhật, thay vì xóa mọi khóa trùng.
4. **Chuẩn hóa có kiểm soát:** chuẩn hóa khoảng trắng, mã tiền, múi giờ và định danh theo quy tắc; vẫn giữ giá trị gốc để đối chiếu.
5. **Quality gate theo mức độ nghiêm trọng:** chặn xuất bản khi lỗi then chốt, cảnh báo khi sai lệch nhỏ trong ngưỡng được duyệt, và theo dõi xu hướng kể cả khi vẫn cho phép chạy.

Ví dụ chính sách cho hệ thống này, cần hiệu chỉnh theo SLA thực tế:

| Luật/nhóm luật | Ngưỡng minh họa | Hành động |
| --- | --- | --- |
| Thiếu `order_id` hoặc `amount <= 0` ở đơn thanh toán | **0 dòng lỗi** | Cách ly bản ghi, chặn nạp vào bảng doanh thu đáng tin. |
| Khóa đơn hàng trùng ngoài mô hình phiên bản hợp lệ | **0 khóa trùng** | Chặn tính toán có nguy cơ đếm đôi, điều tra nguyên nhân. |
| Sự kiện đến sau 30 phút | **< 1%** theo cửa sổ giám sát | Cảnh báo, đo lại độ trễ; quyết định có tính lại báo cáo hay không. |
| Độ mới của dữ liệu công bố | **≤ 10 phút** trong giờ hoạt động | Cảnh báo pipeline dừng/chậm hoặc không có dữ liệu mới. |

Tỷ lệ đạt chuẩn có thể tính là `1 - số dòng lỗi phân biệt / tổng dòng được kiểm tra`. Khi thiết lập gate, phân biệt lỗi bắt buộc chặn, cảnh báo và vấn đề cần điều tra; không nên gom tất cả vào một điểm chất lượng làm mất thông tin.

## 5. Kiểm tra sớm bằng Java trong pipeline

Có thể kiểm tra bản ghi ở lớp Java trước khi ghi vào curated, sử dụng mã lỗi ổn định để đẩy cùng một dạng sự kiện chất lượng sang hệ thống giám sát.

Ví dụ sau chạy với **Java 17+**, chỉ dùng thư viện chuẩn. Thời gian đầu vào là `Instant` (UTC); quy tắc nằm trong hàm thuần, thuận tiện để kiểm tra lại khi replay:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public class OrderQualityRules {
    record Order(
        String orderId,
        String customerId,
        BigDecimal amount,
        String status,
        Instant createdAt,
        Instant ingestedAt
    ) {}

    record Issue(String code, String explanation) {}

    private static final Set<String> ALLOWED_STATUS =
        Set.of("NEW", "PAID", "CANCELLED");

    static List<Issue> validate(Order order, Instant checkedAt) {
        List<Issue> issues = new ArrayList<>();

        if (order.orderId() == null || order.orderId().isBlank()) {
            issues.add(new Issue("MISSING_ORDER_ID", "Thiếu mã đơn"));
        }
        if (order.customerId() == null || order.customerId().isBlank()) {
            issues.add(new Issue("MISSING_CUSTOMER_ID", "Thiếu mã khách"));
        }
        if (order.amount() == null
                || order.amount().compareTo(BigDecimal.ZERO) <= 0) {
            issues.add(new Issue("INVALID_AMOUNT", "Số tiền phải lớn hơn 0"));
        }
        if (order.status() == null
                || !ALLOWED_STATUS.contains(order.status())) {
            issues.add(new Issue("INVALID_STATUS", "Trạng thái không hợp lệ"));
        }
        if (order.createdAt() == null || order.ingestedAt() == null) {
            issues.add(new Issue("MISSING_EVENT_TIME", "Thiếu thời điểm"));
        } else {
            if (order.createdAt().isAfter(
                    checkedAt.plus(Duration.ofMinutes(5)))) {
                issues.add(new Issue("EVENT_IN_FUTURE", "Thời điểm sự kiện bất thường"));
            }
            if (Duration.between(order.createdAt(), order.ingestedAt())
                    .compareTo(Duration.ofMinutes(30)) > 0) {
                issues.add(new Issue("LATE_ARRIVAL", "Sự kiện đến muộn"));
            }
        }
        return List.copyOf(issues);
    }

    public static void main(String[] args) {
        Order sample = new Order(
            "ORD-002", "CUS-02", new BigDecimal("-50000"), "PAID",
            Instant.parse("2026-12-10T08:10:00Z"),
            Instant.parse("2026-12-10T08:11:00Z")
        );
        System.out.println(validate(
            sample, Instant.parse("2026-12-10T10:00:00Z")
        ));
    }
}
~~~

Kết quả có một `Issue` mang mã `INVALID_AMOUNT`. Trong hệ thống thật, cần **kiểm tra theo tập** để phát hiện khóa trùng và **đối soát giữa nguồn** để phát hiện sai lệch số tiền; hàm kiểm tra từng bản ghi không đủ làm hai việc đó.

Đừng phụ thuộc vào thông báo tiếng người để xử lý tự động: dùng **mã quy tắc**, **phiên bản quy tắc**, **mã bản ghi**, **batch/run ID** và **bằng chứng**. Luồng dữ liệu phải quyết định được bản ghi nào được chấp nhận, bản ghi nào vào quarantine và bản ghi nào chỉ tạo cảnh báo.

## 6. Khắc phục lỗi mà không đánh mất dấu vết

Khi phát hiện dữ liệu lỗi, thao tác xóa hay sửa trực tiếp trên bảng phân tích có thể che mất nguyên nhân và gây lệch số liệu về sau. Một quy trình có thể kiểm toán gồm các bước:

1. **Phân loại và đánh giá tác động.** Xác định quy tắc vi phạm, nguồn phát sinh, batch, các bảng/báo cáo bị ảnh hưởng, mức nghiêm trọng và người phụ trách dữ liệu (*data owner/steward*).
2. **Cách ly có truy vết (quarantine).** Lưu tham chiếu hoặc bản sao bất biến của payload gốc cùng `source_system`, `ingest_row_id`, `batch_id`, `rule_code`, thời điểm phát hiện và phiên bản luật. Không âm thầm bỏ bản ghi.
3. **Xác nhận nguyên nhân.** Kiểm tra nguồn, hợp đồng, phép biến đổi, retry, clock skew, thay đổi schema và lịch sử các lần chạy. Phân biệt lỗi nhập liệu, lỗi xử lý, thay đổi nghiệp vụ và lệch đồng bộ tạm thời.
4. **Chọn cách xử lý.** Ưu tiên sửa tại nguồn có thẩm quyền rồi nhận lại dữ liệu. Chỉ chuẩn hóa tự động khi phép sửa có tính xác định và được duyệt; với số tiền hoặc định danh không xác minh được, chuyển người có trách nhiệm xử lý.
5. **Nạp lại an toàn.** Replay từ raw/quarantine theo batch hoặc phân vùng bị ảnh hưởng; nạp idempotent, áp dụng cùng phiên bản luật phù hợp và tránh tính hai lần.
6. **Đối soát hậu sửa.** Kiểm tra lại tỷ lệ lỗi, số dòng theo nguồn, tổng tiền, khóa liên quan và báo cáo downstream. Ghi ai sửa, sửa gì, vì sao và kết quả trước/sau.
7. **Phòng ngừa tái diễn.** Bổ sung constraint, data contract, test hoặc cảnh báo cho nguyên nhân gốc; theo dõi trong những lần chạy tiếp theo.

Ví dụ xử lý từng trường hợp:

| Phát hiện | Hành động phù hợp | Hành động cần tránh |
| --- | --- | --- |
| `ORD-002` có số tiền âm nhưng không thuộc giao dịch hoàn tiền | Cách ly; xác minh loại giao dịch và yêu cầu nguồn phát lại đúng loại/số tiền. | Ép số âm thành dương bằng `ABS`. |
| `ORD-001` xuất hiện hai lần | Kiểm tra retry/CDC, khóa và phiên bản; loại bản sao lặp theo quy tắc có chứng cứ trước khi ghi curated. | Xóa tùy ý một dòng khi chưa biết mô hình dữ liệu. |
| `ORD-005` đến muộn | Giữ bản ghi, điều tra backlog; tính lại cửa sổ báo cáo nếu thời gian trễ nằm ngoài watermark cho phép. | Bỏ dữ liệu vì đã quá ngưỡng thời gian. |
| `ORD-007` lệch sổ thanh toán | Xác nhận cùng giao dịch, tiền tệ và kỳ chốt; sửa ở nguồn có thẩm quyền, replay và đối soát lại. | Chọn đại một trong hai con số hoặc âm thầm ghi đè. |

Có thể quản lý vòng đời bản ghi lỗi bằng các trạng thái **DETECTED → QUARANTINED → INVESTIGATING → CORRECTED → REPROCESSED → VERIFIED**; một số trường hợp kết thúc ở **ACCEPTED_EXCEPTION** sau khi được phê duyệt và có thời hạn. Đặt lịch sử chuyển trạng thái, chủ sở hữu và bằng chứng cùng một nơi để kiểm toán.

## 7. Giám sát chất lượng trong pipeline

Kiểm tra một lô thành công chưa bảo đảm dữ liệu ngày hôm sau vẫn tốt. Giám sát nên ghi **cùng tên metric và cùng quy tắc tính** cho từng nguồn, tập dữ liệu, batch, phân vùng và thời điểm:

- **Volume:** số dòng nguồn, số dòng đã nhận/đã công bố và độ chênh. Cảnh báo khi cả pipeline không nhận bản ghi nào dù nguồn dự kiến có dữ liệu.
- **Rule failures:** số lỗi theo `rule_code`, số dòng lỗi phân biệt, tỷ lệ lỗi và mức nghiêm trọng. Giữ mẫu bản ghi có kiểm soát để điều tra.
- **Freshness:** thời điểm cập nhật/nhận mới nhất so với thời điểm kiểm tra. Đây là độ mới của **tập dữ liệu**.
- **Latency:** chênh lệch giữa `created_at` và `ingested_at` của **từng sự kiện**, nên theo dõi p50/p95/p99 thay vì chỉ trung bình.
- **Completeness by period:** các ngày/giờ/partition hoặc khóa dự kiến nhưng chưa đến; số dòng mỗi khoảng thời gian.
- **Drift và reconciliation:** thay đổi bất thường về tỷ lệ rỗng, phân bố, danh mục giá trị, tổng tiền và số bản ghi khớp liên hệ giữa các hệ thống.

Ví dụ tính độ mới tính theo phút tại thời điểm chốt giả định 10:00 UTC:

~~~sql
SELECT
    EXTRACT(EPOCH FROM (
        TIMESTAMPTZ '2026-12-10 10:00:00+00' - MAX(ingested_at)
    )) / 60.0 AS freshness_minutes
FROM raw_orders;
~~~

Lô mẫu có bản ghi được nhận gần nhất lúc 09:55 UTC, nên độ mới là **5 phút**. Tuy vậy vẫn có sự kiện đến muộn hơn 3 giờ. **Freshness tốt không có nghĩa latency của mọi sự kiện đều tốt.** Nếu bảng không có dòng, `MAX` trả về `NULL`: hệ thống cảnh báo phải xử lý riêng tình huống không có dữ liệu.

Một quy trình giám sát hữu ích:

1. Khi batch bắt đầu, ghi `run_id`, nguồn, mốc thời gian kỳ vọng và tổng số dòng được báo ở nguồn.
2. Sau ingest và trước publish, chạy rule set có phiên bản; lưu báo cáo số lượng, lỗi theo luật và đối soát.
3. Gate dựa vào mức nghiêm trọng và ngưỡng theo từng dataset; lưu quyết định **PASS / WARN / BLOCK** với lý do.
4. Gửi cảnh báo có người chịu trách nhiệm, run/batch bị ảnh hưởng và đường dẫn bằng chứng. Chống gửi lặp cảnh báo, ưu tiên sự cố ảnh hưởng dữ liệu công bố.
5. Theo dõi nguyên nhân, thời gian xử lý và tỷ lệ tái phát; bổ sung test/contract sau mỗi sự cố đáng kể.

Không đưa mã khách hàng, payload cá nhân hoặc các giá trị có độ đa dạng quá cao vào nhãn metric: điều đó làm tăng cardinality và có thể lộ dữ liệu. Đặt khóa chi tiết trong kho bằng chứng có phân quyền; dashboard chỉ cần số tổng hợp theo nguồn, luật, mức nghiêm trọng và lô.

## 8. Bài thực hành và tiêu chí hoàn thành

Sử dụng bảng `raw_orders` và view `order_violations` ở phần 3:

1. Chạy profiling và liệt kê từng quy tắc cùng số bản ghi vi phạm; giải thích vì sao có hai dòng được gắn cờ trùng mã `ORD-001`.
2. Tính tỷ lệ **dòng lỗi phân biệt** và giải thích sự khác nhau với **tổng số vi phạm**.
3. Chạy truy vấn đối soát để tìm đơn có số tiền lệch sổ thanh toán. Nêu lý do vì sao luật `amount > 0` không phát hiện được lỗi này.
4. Đề xuất một quality gate cho đơn thanh toán và quyết định lô `b001` nên **PASS, WARN hay BLOCK**; ghi rõ điều kiện, lý do và số liệu.
5. Với `ORD-005`, giải thích cách xử lý khi báo cáo có watermark 30 phút; nêu bảng/phân vùng cần tính lại nếu chính sách cho phép sự kiện đến muộn.
6. Thử thay `created_at` của một dòng bằng `NULL` và kiểm tra các luật của SQL/Java. Sau đó đề xuất cách bổ sung kiểm tra **đầy đủ theo số dòng nguồn** để phát hiện mất cả một partition.

**Kết quả tham chiếu:** trước đối soát số tiền, có **9 dòng nguồn**, **8 dòng bị ít nhất một quy tắc trong view gắn cờ**, trong đó **2 dòng thuộc nhóm trùng `ORD-001`**. Đối soát độc lập phát hiện thêm sai lệch số tiền của `ORD-007`. Với chính sách lỗi khóa/số tiền nghiêm trọng phải bằng 0, lô này **không được công bố nguyên trạng** vào bảng doanh thu đáng tin.

Để hoàn thành bài, người học cần phân biệt được **giá trị hợp lệ và giá trị chính xác**, biết đo **chất lượng theo cả dòng lẫn tập**, đưa ra **hành động xử lý theo mức độ nghiêm trọng**, và mô tả được cách **quarantine → sửa nguồn → replay → đối soát → giám sát**.

## Ghi nhớ

Chất lượng dữ liệu không phải một lần chạy kiểm tra định dạng. Đây là chu trình liên tục: **xác định kỳ vọng → profiling → kiểm tra và đo lường → ngăn lỗi lọt vào đích → khắc phục có dấu vết → giám sát và cải tiến**. Quy tắc tốt phải gắn với ngữ nghĩa nghiệp vụ, đo được, có người chịu trách nhiệm và có cách xử lý cụ thể khi vi phạm.
