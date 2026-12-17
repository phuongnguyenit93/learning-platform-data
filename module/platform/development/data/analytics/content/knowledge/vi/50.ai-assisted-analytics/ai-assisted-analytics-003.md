# Yêu cầu AI soạn SQL đúng phương ngữ và rà soát các giả định phát sinh

Một nhà phân tích hỏi AI: “Viết SQL tính doanh thu tháng 11 theo kênh.” AI trả về một truy vấn trông rất hợp lý, dùng `DATE_TRUNC`, `COUNT_IF` và `QUALIFY`. Nhưng hệ thống đang dùng PostgreSQL, bảng đơn hàng có một dòng mỗi đơn, bảng chi tiết có nhiều dòng mỗi đơn, và “doanh thu” trong câu hỏi chưa nói rõ là tiền thanh toán gộp hay sau giảm giá/hoàn tiền. Truy vấn có thể không chạy, hoặc tệ hơn, chạy thành công nhưng nhân doanh thu do JOIN sai grain.

AI có thể giúp chuyển câu hỏi nghiệp vụ thành SQL nhanh hơn, giải thích truy vấn và đề xuất kiểm tra. Tuy nhiên, SQL do AI sinh ra chỉ là **bản nháp cần thẩm định**. Người phân tích phải cung cấp đúng phương ngữ SQL, schema, grain, định nghĩa chỉ số, thời gian và điều kiện dữ liệu; sau đó kiểm tra từng giả định mà AI tự thêm vào.

Bài thuộc chương **Phân tích có AI hỗ trợ**, module **DATA_ANALYTICS**. Nội dung hướng dẫn cách giao yêu cầu rõ ràng, yêu cầu AI dùng đúng dialect, phát hiện giả định không có căn cứ, kiểm tra cardinality và mẫu số, xác minh kết quả bằng dữ liệu mẫu và thực thi an toàn. Các bảng, số liệu và hệ thống ví dụ đều là **giả định học tập**, không phải dữ liệu doanh nghiệp thực tế.

> **Nguyên tắc:** đừng chỉ yêu cầu “viết SQL”. Hãy yêu cầu AI viết SQL cho **một engine và phiên bản cụ thể**, dựa trên **schema và hợp đồng chỉ số đã cung cấp**, liệt kê giả định còn thiếu, đưa ra cách kiểm tra, và không tự tuyên bố truy vấn đã chạy thành công.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển câu hỏi kinh doanh thành đặc tả SQL có thể kiểm tra.
2. Chỉ định rõ dialect, engine và phiên bản SQL.
3. Cung cấp schema, khóa, grain và data dictionary tối thiểu cho AI.
4. Viết prompt yêu cầu AI không tự bịa bảng, cột, enum hoặc quan hệ.
5. Phân biệt giả định do người dùng cung cấp với giả định AI suy diễn.
6. Xác định numerator, denominator, eligibility, thời gian và đơn vị tiền trước khi sinh query.
7. Nhận diện cú pháp khác nhau giữa PostgreSQL, BigQuery và Snowflake.
8. Kiểm tra cách xử lý `NULL`, `COUNT(DISTINCT)`, phép chia và timestamp.
9. Phát hiện fanout khi JOIN bảng fact với bảng detail.
10. Yêu cầu AI giải thích grain trước và sau từng JOIN.
11. Tạo truy vấn kiểm tra duplicate, missingness, boundary và reconciliation.
12. Dùng fixture nhỏ để đối chiếu kết quả kỳ vọng độc lập.
13. Yêu cầu AI review SQL như một reviewer hoài nghi.
14. Phân biệt kiểm tra cú pháp, kiểm thử logic và xác minh ý nghĩa nghiệp vụ.
15. Ước lượng rủi ro chi phí trước khi chạy query trên dữ liệu lớn.
16. Giới hạn quyền thực thi, tránh DDL/DML ngoài phạm vi được phép.
17. Lặp lại prompt có kiểm soát khi kết quả sai hoặc còn mơ hồ.
18. Ghi nhận query version, metric version, snapshot và tham số.
19. Trình bày kết quả, giới hạn và các giả định còn chưa xác minh.
20. Giải 20 bài tập có đáp án về sinh SQL bằng AI và kiểm tra giả định.

## 2. AI hỗ trợ được gì trong công việc SQL?

| Công việc | AI có thể hỗ trợ | Người phân tích vẫn phải xác minh |
| --- | --- | --- |
| **Chuyển câu hỏi thành query** | Đề xuất CTE, filter, aggregate và JOIN. | Định nghĩa nghiệp vụ, grain, population và mẫu số. |
| **Viết đúng dialect** | Chuyển một biểu thức sang cú pháp engine được chỉ định. | Engine/version thực tế và các extension được bật. |
| **Giải thích SQL** | Diễn giải CTE, window function, filter và aggregate. | Giải thích có khớp dữ liệu và ý nghĩa business không. |
| **Tìm lỗi** | Chỉ ra alias, kiểu dữ liệu, điều kiện JOIN hoặc cú pháp đáng ngờ. | Chạy test và kiểm tra output thực tế. |
| **Tối ưu** | Gợi ý predicate pushdown, partition filter, pre-aggregation. | Query plan, chi phí, workload và khả năng đọc. |
| **Tạo kiểm thử** | Đề xuất boundary tests, reconciliation và fixture. | Expected values độc lập và độ bao phủ test. |

AI không tự biết schema riêng của tổ chức, chính sách hoàn tiền, timezone nghiệp vụ hay định nghĩa KPI nếu người dùng chưa cung cấp. Nó cũng có thể tạo tên cột nghe hợp lý nhưng không tồn tại. **Câu trả lời tự tin không phải bằng chứng query đúng.**

## 3. Ba lớp cần phân biệt: câu hỏi, giả định và SQL

Trước khi viết truy vấn, tách ba lớp:

1. **Câu hỏi đã được xác nhận:** điều người ra quyết định thực sự muốn biết.
2. **Giả định cần xác minh:** chi tiết còn thiếu hoặc được đề xuất để có thể tính.
3. **Triển khai SQL:** cách cụ thể biểu diễn định nghĩa đã được chấp thuận.

Ví dụ:

| Nội dung | Trạng thái |
| --- | --- |
| “Tính AOV tháng 11 theo kênh.” | Câu hỏi đã nhận. |
| AOV = doanh thu thuần / số đơn đã thanh toán. | Chỉ là giả định cho tới khi owner xác nhận. |
| `SUM(net_paid_vnd) / COUNT(*)`. | Cách triển khai nếu grain và cột đúng. |

Nếu AI tự quyết định AOV là `SUM(gross_amount) / COUNT(DISTINCT customer_id)`, truy vấn vẫn có thể chạy nhưng trả lời một câu hỏi khác. Vì vậy cần yêu cầu AI **nêu giả định trước SQL**, không giấu định nghĩa vào công thức.

## 4. Tình huống thực hành: tính AOV theo kênh trong tháng 11

Một dịch vụ S muốn biết **giá trị thanh toán thuần trung bình trên mỗi đơn đã thanh toán** theo kênh trong tháng 11/2026. Người phân tích cần dùng dữ liệu đã chốt tại **05/12/2026 08:00, múi giờ Asia/Ho_Chi_Minh**.

Quy ước của fixture:

- Đơn vị phân tích là **order**; bảng snapshot có đúng một dòng cho mỗi `order_id` trong một `snapshot_id`.
- `order_status = 'PAID'` nghĩa là đơn đã được thanh toán; `CANCELLED` không được tính.
- Đơn vẫn có trạng thái `PAID` nếu sau đó có hoàn tiền; `net_paid_vnd` đã phản ánh giảm giá và khoản hoàn tiền được ghi nhận tới snapshot.
- `net_paid_vnd` là số tiền VND đã chuẩn hóa, không phải GMV trước giảm giá.
- AOV = tổng `net_paid_vnd` của đơn PAID / số đơn PAID.
- Tháng được xác định theo giờ địa phương `Asia/Ho_Chi_Minh`, khoảng thời gian **[01/11 00:00, 01/12 00:00)**.
- `ingested_at` phải không muộn hơn thời điểm snapshot.
- Không cộng thêm bảng `order_items`; nếu cần thuộc tính item, phải kiểm soát fanout trước.

**Câu hỏi quyết định:** trong tháng 11, mỗi kênh có bao nhiêu đơn đã thanh toán, bao nhiêu khách hàng thanh toán duy nhất, tổng tiền thuần và AOV?

## 5. Schema và grain: AI cần biết cấu trúc nào?

Giả sử bảng được cung cấp là `analytics.orders_snapshot`:

| Cột | Kiểu dữ liệu | Ý nghĩa |
| --- | --- | --- |
| `snapshot_id` | `text` | Mã snapshot bất biến. |
| `order_id` | `text` | Khóa đơn hàng; unique trong một snapshot. |
| `customer_id` | `text` | Khách hàng; có thể NULL nếu không xác định được danh tính. |
| `paid_at` | `timestamptz` | Thời điểm thanh toán thành công. |
| `order_status` | `text` | `PAID` hoặc `CANCELLED` trong fixture. |
| `channel` | `text` | `PaidSearch`, `Organic`, hoặc `Unknown`. |
| `net_paid_vnd` | `numeric(18,0)` | Tiền thuần sau giảm giá và hoàn tiền đến snapshot. |
| `ingested_at` | `timestamptz` | Thời điểm bản ghi được nạp vào snapshot. |

**Grain:** một hàng = một đơn hàng trong một snapshot. Một `customer_id` có thể xuất hiện ở nhiều đơn. Một khách hàng có thể có nhiều đơn và có thể xuất hiện ở nhiều kênh nếu quy tắc attribution cho phép.

Đối với ví dụ này, không cần thêm bảng nào. Nếu schema thực tế có nhiều dòng trên mỗi đơn, phải nêu rõ khóa và cách tổng hợp trước khi yêu cầu AI sinh SQL.

## 6. Hợp đồng chỉ số trước khi prompt

| Thành phần | Định nghĩa được cung cấp |
| --- | --- |
| Metric | `average_order_value` (AOV). |
| Numerator | `SUM(net_paid_vnd)` của đơn `PAID` trong kỳ. |
| Denominator | Số đơn `PAID`, một dòng/`order_id`. |
| Grain kết quả | Một dòng mỗi tháng địa phương × kênh. |
| Thời gian | `paid_at` theo `Asia/Ho_Chi_Minh`. |
| Biên kỳ | Bắt đầu inclusive, kết thúc exclusive. |
| Snapshot | `orders_20261205_0800`. |
| Data cutoff | `2026-12-05 08:00:00+07:00`. |
| Currency | VND, đã chuẩn hóa ở nguồn. |
| Null channel | Giữ thành nhóm `Unknown`, không tự loại. |
| Null net amount | Không tự đổi thành 0; cần QA/hold nếu xuất hiện. |
| Cancelled | Loại khỏi tử số và mẫu số. |

Hợp đồng này giúp AI viết query có thể đối soát. Nếu business owner chưa xác nhận `net_paid_vnd` đã bao gồm refund hay chưa, cần hỏi lại trước khi tạo kết quả chính thức.

## 7. Prompt ngắn: chỉ rõ dialect và mục tiêu

Một prompt tối thiểu tốt hơn nhiều so với “viết SQL doanh thu”:

~~~text
Hãy viết một truy vấn SELECT dùng PostgreSQL 15.
Câu hỏi: tính AOV theo channel cho tháng 11/2026.
Nguồn: analytics.orders_snapshot.
Grain nguồn: một dòng/order_id/snapshot_id.
Chỉ tính order_status = 'PAID'.
AOV = SUM(net_paid_vnd) / COUNT(order_id).
Thời gian: paid_at theo Asia/Ho_Chi_Minh,
  từ 2026-11-01 00:00 inclusive đến 2026-12-01 00:00 exclusive.
Snapshot: orders_20261205_0800.
Data as-of: 2026-12-05 08:00:00+07:00.
Giữ channel NULL thành 'Unknown'.
Không tự thêm bảng/cột. Nếu còn thiếu giả định,
liệt kê trước và hỏi lại thay vì tự quyết định.
Trả về SQL, giải thích grain và các kiểm tra cần chạy.
~~~

Prompt đã cung cấp **engine, version, schema, metric, grain, thời gian, snapshot và null policy**. AI vẫn có thể mắc lỗi, nhưng người dùng có cơ sở để review.

## 8. Prompt đầy đủ: yêu cầu AI công khai giả định

Mẫu có thể tái sử dụng:

~~~text
ROLE
Bạn là trợ lý viết và review SQL analytics.
Không được tự bịa schema hoặc khẳng định đã chạy query.

ENGINE
- Dialect: PostgreSQL
- Version: 15.x
- Timezone nghiệp vụ: Asia/Ho_Chi_Minh

BUSINESS QUESTION
[Viết câu hỏi cần trả lời và quyết định sẽ hỗ trợ.]

METRIC CONTRACT
- Metric ID/version:
- Numerator:
- Denominator:
- Grain:
- Eligibility/status:
- Time window và biên inclusive/exclusive:
- Null/missing policy:
- Currency/unit:

SCHEMA
[Liệt kê bảng, cột, kiểu dữ liệu, PK/FK, grain, cardinality.]

DATA CONTEXT
- Snapshot ID:
- Data as-of:
- Late-arriving event policy:
- Known exclusions:

OUTPUT
- Các cột và grain kết quả mong muốn:
- Sort order:
- Cách biểu diễn nhóm không có dữ liệu:

RULES
1. Chỉ dùng bảng/cột đã nêu.
2. Không đổi metric definition hoặc denominator.
3. Không dùng cú pháp của dialect khác.
4. Dùng khoảng thời gian nửa mở [start, end).
5. Xem xét NULL, duplicate, JOIN fanout và timezone.
6. Nếu giả định ảnh hưởng kết quả mà chưa được xác nhận,
   dừng và hỏi câu hỏi làm rõ.
7. Không tạo DDL/DML; chỉ SELECT/CTE.
8. Không dùng SELECT *.

RESPONSE FORMAT
A. Các giả định đã được cung cấp.
B. Các điểm còn thiếu hoặc cần xác nhận.
C. SQL PostgreSQL 15.
D. Giải thích grain trước/sau từng JOIN.
E. Các kiểm tra độc lập và expected result nếu có fixture.
F. Rủi ro hiệu năng và bảo mật.
~~~

Điểm quan trọng nhất là yêu cầu AI **tách dữ kiện đã cho khỏi suy luận của nó**. Nếu một giả định ảnh hưởng đến số liệu mà chưa được xác nhận, AI cần hỏi thay vì lặng lẽ điền vào.

## 9. Cách chỉ định đúng phương ngữ SQL

Không nên chỉ ghi “SQL chuẩn”. Các hệ quản trị có khác biệt về hàm ngày tháng, phép chia an toàn, lọc aggregate, window function, kiểu dữ liệu và cách định danh bảng.

| Hệ | Nên ghi trong prompt | Ví dụ đặc trưng |
| --- | --- | --- |
| **PostgreSQL** | PostgreSQL 15.x | `FILTER (WHERE ...)`, `::numeric`, `AT TIME ZONE`. |
| **BigQuery** | GoogleSQL/BigQuery Standard SQL | `COUNTIF`, `SAFE_DIVIDE`, tên bảng có backtick. |
| **Snowflake** | Snowflake SQL, nêu loại timestamp | `COUNT_IF`, `DATEADD`, `QUALIFY`. |

Nếu tổ chức dùng dialect riêng, extension hoặc UDF nội bộ, hãy cung cấp tài liệu/schema được phép dùng. AI có thể nhớ cú pháp chung nhưng không biết extension đang được bật trên cluster.

## 10. Bảng đối chiếu một số cú pháp phổ biến

| Ý định | PostgreSQL | BigQuery | Snowflake |
| --- | --- | --- | --- |
| Lọc aggregate | `COUNT(*) FILTER (WHERE ok)` | `COUNTIF(ok)` | `COUNT_IF(ok)` |
| Chia an toàn | `a::numeric / NULLIF(b, 0)` | `SAFE_DIVIDE(a, b)` | `a / NULLIF(b, 0)` |
| Cộng 7 ngày vào timestamp | `ts + INTERVAL '7 days'` | `TIMESTAMP_ADD(ts, INTERVAL 7 DAY)` | `DATEADD(day, 7, ts)` |
| Lấy tháng từ DATE | `DATE_TRUNC('month', d)::date` | `DATE_TRUNC(d, MONTH)` | `DATE_TRUNC('MONTH', d)` |
| Lọc sau window | Subquery/CTE | `QUALIFY` | `QUALIFY` |
| Tên bảng | `schema.table` | `` `project.dataset.table` `` | `database.schema.table` |

Đây là bảng định hướng, không phải phép thay thế máy móc. Ví dụ `DATE_TRUNC` có thứ tự tham số khác nhau; timestamp có thể mang kiểu `DATE`, `TIMESTAMP`, `TIMESTAMP_NTZ` hoặc `TIMESTAMP_TZ`. Cần biết **kiểu cột và semantics timezone** trước khi chuyển cú pháp.

## 11. Cùng một yêu cầu, phần ngày tháng khác nhau

Giả sử cột `paid_at` trong PostgreSQL là `timestamptz`; muốn lọc tháng 11 theo giờ Việt Nam:

~~~sql
-- PostgreSQL 15
WHERE paid_at >= (
    TIMESTAMP '2026-11-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
AND paid_at < (
    TIMESTAMP '2026-12-01 00:00:00'
    AT TIME ZONE 'Asia/Ho_Chi_Minh'
)
~~~

Với BigQuery, nếu `paid_at` là `TIMESTAMP`:

~~~sql
-- BigQuery Standard SQL
WHERE paid_at >= TIMESTAMP(
    DATETIME '2026-11-01 00:00:00',
    'Asia/Ho_Chi_Minh'
)
AND paid_at < TIMESTAMP(
    DATETIME '2026-12-01 00:00:00',
    'Asia/Ho_Chi_Minh'
)
~~~

Hai đoạn thể hiện cùng khoảng thời gian địa phương nhưng không nên đổi tên hàm một cách tự động khi chưa biết kiểu dữ liệu. Nếu cột là `DATETIME` thay vì `TIMESTAMP`, semantics khác; cần nêu rõ nguồn lưu giờ địa phương hay UTC.

## 12. Ví dụ Snowflake: xác nhận kiểu timestamp trước khi chuyển

Trong Snowflake, cách chuyển timezone phụ thuộc kiểu cột. Nếu `paid_at_utc` là `TIMESTAMP_NTZ` nhưng được quy ước chứa thời gian UTC, có thể dùng:

~~~sql
-- Snowflake; paid_at_utc is TIMESTAMP_NTZ representing UTC.
CONVERT_TIMEZONE(
    'UTC',
    'Asia/Ho_Chi_Minh',
    paid_at_utc
)
~~~

Nếu cột đã là `TIMESTAMP_TZ`, cách dùng overload khác. Không nên yêu cầu AI “chuyển timezone sang Snowflake” mà bỏ qua kiểu timestamp. Hãy cung cấp **kiểu cột, timezone nguồn và timezone đích**.

## 13. Fixture nhỏ để kiểm tra query độc lập

Snapshot giả định `orders_20261205_0800` có các dòng sau:

| order_id | paid_at theo giờ Việt Nam | customer_id | channel | order_status | net_paid_vnd |
| --- | --- | --- | --- | --- | ---: |
| `O001` | 02/11/2026 09:00 | `C01` | `PaidSearch` | `PAID` | 100.000 |
| `O002` | 10/11/2026 14:00 | `C02` | `Organic` | `PAID` | 80.000 |
| `O003` | 11/11/2026 11:00 | `C03` | `PaidSearch` | `PAID` | 120.000 |
| `O004` | 20/11/2026 16:00 | `C04` | `PaidSearch` | `CANCELLED` | 0 |
| `O005` | 01/12/2026 00:00 | `C05` | `Organic` | `PAID` | 60.000 |
| `O006` | 30/11/2026 23:59 | `C06` | `Organic` | `PAID` | 100.000 |

Giả định tất cả dòng thuộc cùng snapshot, đã ingest trước cutoff. `O004` bị loại vì CANCELLED; `O005` nằm đúng đầu tháng 12 nên bị loại khỏi tháng 11. Các đơn PAID còn lại được tính.

Kết quả kỳ vọng:

| Tháng | Channel | Paid orders | Known paying customers | Orders with unknown customer | Net paid revenue | AOV |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| **2026-11** | **PaidSearch** | **2** | **2** | **0** | **220.000 VND** | **110.000 VND** |
| **2026-11** | **Organic** | **2** | **2** | **0** | **180.000 VND** | **90.000 VND** |
| **Tổng** | **All** | **4** | **4** | **0** | **400.000 VND** | **100.000 VND** |

Trong fixture, cả bốn đơn PAID đều có `customer_id`, và bốn ID khác nhau. Trong dữ liệu thật, `COUNT(DISTINCT customer_id)` **bỏ qua NULL**, vì vậy query đặt tên `known_paying_customers` và đếm riêng `orders_with_unknown_customer`. Một khách có thể có nhiều đơn; **không cộng số khách duy nhất của từng channel để suy ra số khách duy nhất toàn kỳ** nếu các tập khách có thể giao nhau.

## 14. SQL PostgreSQL 15: bản nháp đúng với hợp đồng đã cho

~~~sql
WITH params AS (
    SELECT
        'orders_20261205_0800'::text AS snapshot_id,
        TIMESTAMPTZ '2026-12-05 08:00:00+07'
            AS data_as_of,
        DATE '2026-11-01' AS start_local,
        DATE '2026-12-01' AS end_local,
        'Asia/Ho_Chi_Minh'::text AS local_tz
),
scoped_orders AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.paid_at,
        o.channel,
        o.net_paid_vnd
    FROM analytics.orders_snapshot o
    CROSS JOIN params p
    WHERE o.snapshot_id = p.snapshot_id
      AND o.ingested_at <= p.data_as_of
      AND o.order_status = 'PAID'
      AND o.paid_at >= (
          p.start_local::timestamp AT TIME ZONE p.local_tz
      )
      AND o.paid_at < (
          p.end_local::timestamp AT TIME ZONE p.local_tz
      )
)
SELECT
    DATE_TRUNC(
        'month',
        s.paid_at AT TIME ZONE p.local_tz
    )::date AS local_month,
    COALESCE(s.channel, 'Unknown') AS channel,
    COUNT(*) AS paid_orders,
    COUNT(DISTINCT s.customer_id) AS known_paying_customers,
    COUNT(*) FILTER (
        WHERE s.customer_id IS NULL
    ) AS orders_with_unknown_customer,
    SUM(s.net_paid_vnd) AS net_paid_revenue_vnd,
    SUM(s.net_paid_vnd)::numeric
        / NULLIF(COUNT(*), 0) AS aov_vnd
FROM scoped_orders s
CROSS JOIN params p
GROUP BY 1, 2
ORDER BY 1, 2;
~~~

Query này dựa trên hợp đồng: **một dòng/order/snapshot**, `net_paid_vnd` đã net, status `PAID` được tính, currency VND. `COUNT(*)` chỉ hợp lệ khi uniqueness được xác minh. Nếu bảng thực tế có nhiều dòng/order, query phải sửa grain hoặc dùng `COUNT(DISTINCT order_id)` và tổng tiền phải được tính ở grain order trước khi JOIN.

## 15. Giải thích query: AI phải nói rõ grain

| Phần | Grain/ý nghĩa |
| --- | --- |
| `params` | Một hàng tham số cho snapshot, cutoff, timezone và kỳ báo cáo. |
| `scoped_orders` | Một dòng/order PAID trong kỳ, đã lọc snapshot và ingestion cutoff. |
| `DATE_TRUNC` | Gắn tháng địa phương cho mỗi đơn. |
| `COALESCE(channel, 'Unknown')` | Giữ nhóm thiếu channel, không xóa khỏi tổng. |
| `COUNT(*)` | Số đơn nếu uniqueness order đã được kiểm tra. |
| `COUNT(DISTINCT customer_id)` | Số khách xác định duy nhất trong nhóm. |
| `SUM(net_paid_vnd)` | Tổng tiền thuần của các đơn trong nhóm. |
| `SUM / COUNT` | AOV theo định nghĩa đã cho. |

Yêu cầu AI giải thích từng CTE và grain trước/sau aggregate. Nếu AI không thể mô tả một dòng trong `scoped_orders` đại diện cho điều gì, chưa nên tin phép tính.

## 16. Rà soát giả định về trạng thái đơn hàng

`PAID`, `COMPLETED`, `FULFILLED`, `REFUNDED` có thể mang ý nghĩa khác nhau giữa các hệ thống. AI không thể suy ra:

- Đơn `REFUNDED` có bị loại hoàn toàn hay vẫn giữ số đơn trong mẫu số.
- Đơn `PAID` có thể có refund một phần hay không.
- `net_paid_vnd` đã trừ discount, voucher, shipping và refund hay chưa.
- Đơn chargeback có được tính là doanh thu âm hay bị loại.
- Một đơn nhiều lần thanh toán có được tính một hay nhiều lần.

Trong fixture, định nghĩa đã xác nhận `PAID` và `net_paid_vnd` đã net theo snapshot. Với hệ thống khác, hãy yêu cầu AI liệt kê các status hiện có từ data dictionary và hỏi business owner khi chưa rõ.

## 17. Rà soát giả định về `NULL`, zero và Unknown

Ba trạng thái không giống nhau:

- **Zero:** có quan sát và giá trị thực sự bằng 0.
- **NULL:** không có/không biết giá trị.
- **Unknown category:** có hàng nhưng chưa phân loại được dimension.

Ví dụ `channel IS NULL` được giữ thành nhóm `Unknown` trong fixture. Nhưng `net_paid_vnd IS NULL` không nên tự động đổi thành 0: có thể là lỗi nạp hoặc chưa tính hoàn tiền. Nếu null amount xuất hiện, query cần **QA/hold** hoặc chính sách được owner xác nhận.

AI thường dùng `COALESCE(amount, 0)` để tránh null. Cú pháp chạy được nhưng có thể biến “không biết” thành “không có doanh thu”, làm sai tổng.

## 18. Rà soát grain và khóa JOIN

Giả sử `orders` có một dòng/order, còn `order_items` có nhiều dòng/order. JOIN trực tiếp rồi cộng `order_total` sẽ nhân doanh thu theo số item.

Ví dụ:

| order_id | order_total_vnd | item_id |
| --- | ---: | --- |
| `O001` | 100.000 | `I01` |
| `O001` | 100.000 | `I02` |
| `O002` | 80.000 | `I03` |

Tổng đúng ở grain order là **180.000 VND**. Sau JOIN, `SUM(order_total_vnd)` cho **280.000 VND**, vì đơn O001 bị nhân đôi.

Trước mỗi JOIN, hỏi:

1. Grain bên trái là gì?
2. Grain bên phải là gì?
3. Khóa JOIN có unique ở bên nào?
4. Quan hệ one-to-one, one-to-many hay many-to-many?
5. Sau JOIN, số dòng có thể tăng bao nhiêu?
6. Measure nào bị nhân bản?

## 19. Cách JOIN an toàn hơn: aggregate detail trước

Nếu cần số item trên đơn, hãy tổng hợp detail về một dòng/order trước khi JOIN:

~~~sql
WITH item_per_order AS (
    SELECT
        order_id,
        COUNT(*) AS item_lines,
        SUM(quantity) AS total_quantity
    FROM analytics.order_items_snapshot
    WHERE snapshot_id = 'orders_20261205_0800'
    GROUP BY order_id
)
SELECT
    o.order_id,
    o.net_paid_vnd,
    COALESCE(i.item_lines, 0) AS item_lines,
    COALESCE(i.total_quantity, 0) AS total_quantity
FROM analytics.orders_snapshot o
LEFT JOIN item_per_order i
    ON i.order_id = o.order_id
WHERE o.snapshot_id = 'orders_20261205_0800';
~~~

Truy vấn giả định `order_items_snapshot` có cùng snapshot semantics và một dòng/item line. `item_per_order` có một dòng/order, vì vậy JOIN không làm tăng grain của bảng order. Nếu item có trạng thái, void hoặc quantity âm, cần thêm định nghĩa tương ứng trước khi cộng.

## 20. BigQuery: chuyển query nhưng giữ nguyên semantics

Ví dụ BigQuery Standard SQL cho cùng hợp đồng:

~~~sql
-- BigQuery Standard SQL
WITH scoped_orders AS (
  SELECT
    order_id,
    customer_id,
    paid_at,
    channel,
    net_paid_vnd
  FROM `project.analytics.orders_snapshot`
  WHERE snapshot_id = 'orders_20261205_0800'
    AND ingested_at <= TIMESTAMP(
      DATETIME '2026-12-05 08:00:00',
      'Asia/Ho_Chi_Minh'
    )
    AND order_status = 'PAID'
    AND paid_at >= TIMESTAMP(
      DATETIME '2026-11-01 00:00:00',
      'Asia/Ho_Chi_Minh'
    )
    AND paid_at < TIMESTAMP(
      DATETIME '2026-12-01 00:00:00',
      'Asia/Ho_Chi_Minh'
    )
)
SELECT
  DATE_TRUNC(
    DATE(paid_at, 'Asia/Ho_Chi_Minh'), MONTH
  ) AS local_month,
  COALESCE(channel, 'Unknown') AS channel,
  COUNT(*) AS paid_orders,
  COUNT(DISTINCT customer_id) AS known_paying_customers,
  COUNTIF(customer_id IS NULL) AS orders_with_unknown_customer,
  SUM(net_paid_vnd) AS net_paid_revenue_vnd,
  SAFE_DIVIDE(SUM(net_paid_vnd), COUNT(*)) AS aov_vnd
FROM scoped_orders
GROUP BY local_month, channel
ORDER BY local_month, channel;
~~~

Điểm khác so với PostgreSQL: tên bảng được đặt trong backtick theo dạng project/dataset/table; `DATE(timestamp, timezone)` lấy ngày địa phương; `SAFE_DIVIDE` trả NULL khi mẫu số bằng 0. Trước khi dùng, phải xác minh `paid_at` là kiểu `TIMESTAMP`, `net_paid_vnd` là kiểu số phù hợp và snapshot thực sự bất biến.

## 21. Snowflake: chú ý kiểu timestamp

Nếu `paid_at` là `TIMESTAMP_TZ`, có thể biểu diễn phần chuyển tháng địa phương như sau:

~~~sql
-- Snowflake; paid_at is TIMESTAMP_TZ.
DATE_TRUNC(
    'MONTH',
    CONVERT_TIMEZONE('Asia/Ho_Chi_Minh', paid_at)
)::DATE AS local_month
~~~

Phép chia an toàn:

~~~sql
SUM(net_paid_vnd)::NUMBER(38, 6)
    / NULLIF(COUNT(*), 0) AS aov_vnd
~~~

Snowflake có `COUNT_IF(condition)` và `QUALIFY`, nhưng cú pháp chuyển timezone khác với trường hợp `TIMESTAMP_NTZ` chứa giờ UTC. Prompt cần nêu rõ kiểu timestamp và quy ước dữ liệu, không chỉ ghi tên hệ quản trị.

## 22. Các dấu hiệu AI đang dùng nhầm dialect

| Dấu hiệu | Vấn đề có thể gặp |
| --- | --- |
| PostgreSQL query có `COUNTIF(condition)` | Hàm này không phải cú pháp aggregate chuẩn của PostgreSQL; dùng `FILTER` hoặc `SUM(CASE...)`. |
| PostgreSQL query có `SAFE_DIVIDE(a,b)` | Hàm quen thuộc của BigQuery; PostgreSQL thường dùng `a::numeric / NULLIF(b,0)`. |
| Query có `QUALIFY` trên PostgreSQL 15 | PostgreSQL không hỗ trợ `QUALIFY`; dùng subquery/CTE để lọc window result. |
| BigQuery dùng `::numeric` | Cast shorthand này không phải cú pháp GoogleSQL thông dụng; dùng `CAST(x AS NUMERIC)`. |
| BigQuery dùng `DATE_TRUNC('month', ts)` | Thứ tự tham số và kiểu đầu vào không đúng; kiểm tra `DATE_TRUNC(date, MONTH)` hoặc `TIMESTAMP_TRUNC`. |
| Snowflake dùng `DATEADD(day, 7, ts)` nhưng AI giả định kiểu DATE | Kết quả/kiểu có thể khác kỳ vọng nếu input là timestamp hoặc timezone. |
| Dùng dấu quote không đúng cho tên bảng | BigQuery dùng backtick cho fully-qualified table; quote identifier khác quote string. |

Nếu AI tạo SQL không đúng dialect, đừng chỉ yêu cầu “sửa syntax”. Hãy nhắc lại engine/version và yêu cầu **giữ nguyên contract, grain, filter, boundary và output**, rồi giải thích mọi thay đổi cú pháp.

## 23. Cách yêu cầu AI chuyển dialect mà không đổi ý nghĩa

~~~text
Chuyển query sau từ BigQuery Standard SQL sang PostgreSQL 15.
Chỉ chuyển cú pháp, không thay đổi:
- grain đầu vào/đầu ra;
- numerator, denominator và eligibility;
- snapshot ID và data as-of;
- timezone và khoảng [start, end);
- quy tắc NULL và status;
- thứ tự, tên và kiểu logic của các cột output.

Trước khi trả lời:
1. Liệt kê từng hàm/cú pháp cần thay.
2. Nêu các điểm phụ thuộc kiểu dữ liệu.
3. Giữ nguyên semantics và đánh dấu phần chưa thể xác nhận.
4. Trả query PostgreSQL 15 hoàn chỉnh.
5. Đưa test đối chiếu số dòng, tổng tiền và AOV.
Không thêm bảng hoặc cột mới.
~~~

Sau khi chuyển, so sánh **cùng fixture** trên cả hai engine nếu có môi trường phù hợp. Hai query trông tương đương chưa chắc xử lý timezone, numeric precision, collation hoặc NULL giống nhau.

## 24. Yêu cầu AI liệt kê giả định trước khi sinh SQL

Một prompt review giả định:

~~~text
Trước khi viết SQL, hãy tạo bảng:
- Giả định;
- Dữ kiện nào trong prompt hỗ trợ;
- Tác động nếu giả định sai;
- Cách kiểm chứng bằng schema hoặc dữ liệu;
- Có cần người dùng xác nhận không?

Phân loại mỗi dòng:
CONFIRMED / INFERRED / UNKNOWN.
Không được biến INFERRED hoặc UNKNOWN thành CONFIRMED.
Nếu thiếu thông tin làm thay đổi numerator, denominator,
grain, status, timezone, currency hoặc attribution,
hãy hỏi lại trước khi viết query cuối.
~~~

Ví dụ bảng:

| Giả định | Trạng thái | Nếu sai | Kiểm tra |
| --- | --- | --- | --- |
| Một dòng/order/snapshot | **CONFIRMED trong fixture** | `COUNT(*)` đếm trùng đơn. | Unique test theo `snapshot_id, order_id`. |
| `net_paid_vnd` đã trừ refund | **CONFIRMED trong fixture** | Revenue bị tính cao/thấp. | Metric dictionary và đối soát Finance. |
| `PAID` là status cần tính | **CONFIRMED trong fixture** | Sai population. | Status mapping/owner xác nhận. |
| `Unknown` được giữ riêng | **CONFIRMED trong fixture** | Mất traffic chưa phân loại. | Kiểm tra NULL channel. |
| `paid_at` là `timestamptz` | **CONFIRMED trong schema ví dụ** | Sai timezone/boundary. | Kiểm tra catalog/schema thật. |

Trong dữ liệu thực, không gắn `CONFIRMED` chỉ vì AI đã nhắc lại một giả định. Trạng thái này phải xuất phát từ thông tin người dùng, schema đã kiểm tra hoặc owner có thẩm quyền.

## 25. AI có thể bịa schema: cách phát hiện

Các dấu hiệu:

- Tự thêm `orders.total_revenue` trong khi schema chỉ có `net_paid_vnd`.
- Giả định `customers.customer_segment` tồn tại nhưng chưa được cung cấp.
- Tạo quan hệ `orders.customer_id = users.id` mà không có khóa/lineage.
- Tự dùng `is_deleted`, `is_test` hoặc `refund_status` không có trong data dictionary.
- Tự suy diễn `channel` luôn khác NULL.
- Tự tạo bảng `dim_calendar` hoặc UDF nội bộ.

Quy tắc review:

1. Đối chiếu mọi tên bảng/cột với schema được cấp.
2. Đối chiếu mọi JOIN với khóa và cardinality đã xác minh.
3. Yêu cầu AI đánh dấu tên chưa biết là **placeholder**, không viết như đối tượng có thật.
4. Nếu thiếu cột bắt buộc, dừng và hỏi schema owner.
5. Không cấp quyền truy cập chỉ để “thử xem AI có đoán đúng không”.

## 26. Rà soát `COUNT`, `COUNT(DISTINCT)` và tỷ lệ

Ba cách đếm có nghĩa khác nhau:

- `COUNT(*)`: số dòng ở grain hiện tại.
- `COUNT(order_id)`: số dòng có `order_id` không NULL.
- `COUNT(DISTINCT order_id)`: số đơn duy nhất.

Trong fixture, do mỗi dòng là một đơn PAID duy nhất nên `COUNT(*)` bằng `COUNT(DISTINCT order_id)`. Nếu có duplicate, hai kết quả khác nhau; nhưng thay `COUNT(*)` bằng `COUNT(DISTINCT)` **không sửa được** tổng doanh thu đã bị nhân bản.

Với tỷ lệ, yêu cầu AI nêu rõ:

\[
\mathrm{AOV}=\frac{\sum \text{net paid amount}}
{\#\text{paid orders}}.
\]

Không lấy trung bình AOV của từng nhóm để tính AOV tổng. AOV toàn kỳ phải được tính lại từ **tổng amount / tổng order count**.

## 27. Rà soát thời gian và biên kỳ

Các câu hỏi cần đặt:

1. Cột là `DATE`, `TIMESTAMP` hay `TIMESTAMPTZ`?
2. Thời gian nguồn được lưu UTC hay local?
3. Kỳ tháng được xác định theo timezone nào?
4. Biên cuối inclusive hay exclusive?
5. Dùng `paid_at`, `created_at` hay `completed_at`?
6. Snapshot và ingestion cutoff là thời điểm nào?
7. Refund/late event được tính vào tháng phát sinh đơn hay tháng ghi nhận?

Khoảng nửa mở `[start, end)` tránh lỗi phải đoán “giây cuối cùng” của ngày cuối tháng. Với tháng 11 theo giờ Việt Nam, query dùng từ **01/11 00:00 inclusive** đến **01/12 00:00 exclusive**.

## 28. Rà soát đơn vị tiền và làm tròn

AI có thể cộng VND với USD, hoặc chia integer làm mất phần thập phân nếu engine/cast không như mong đợi. Hãy cung cấp:

- Currency gốc và currency chuẩn hóa.
- Tỷ giá, ngày tỷ giá và nguồn nếu có quy đổi.
- Amount là integer minor unit, decimal hay floating-point.
- Giá trị gross/net và các thành phần đã trừ.
- Quy tắc rounding cho từng đơn hay sau aggregate.

Trong fixture, `net_paid_vnd` là `numeric(18,0)` đã chuẩn hóa VND. AOV có thể là số nguyên VND hoặc giữ decimal theo quy tắc báo cáo; **không tự làm tròn trước khi tính tổng**.

## 29. Rà soát CTE và alias

CTE giúp tách các bước:

1. Tham số.
2. Lọc snapshot và cohort.
3. Chuẩn hóa trạng thái.
4. Aggregate theo grain.
5. Tính metric cuối.

Yêu cầu alias mô tả rõ như `paid_orders`, `net_paid_revenue_vnd`, `aov_vnd`. Tránh alias `total`, `value`, `count1` nếu query có nhiều metric. Một CTE tốt có grain được ghi trong comment, ví dụ `-- one row per order_id`.

Không cần tạo 12 CTE cho một truy vấn đơn giản. Mục tiêu là giúp reviewer thấy rõ bước biến đổi và kiểm tra cardinality.

## 30. Hiệu năng: yêu cầu AI giải thích chi phí

Một query đúng logic vẫn có thể quá tốn kém. Cung cấp thông tin về:

- Dung lượng bảng và số partition.
- Partition key/cluster key.
- Index nếu engine dùng index.
- Số dòng ước lượng sau filter.
- Join key và cardinality.
- Giới hạn chi phí/slot/warehouse.
- SLA và tần suất chạy.

Yêu cầu AI:

~~~text
Đề xuất tối ưu nhưng giữ nguyên semantics.
Nêu rõ:
- Filter nào có thể push down?
- Có thể aggregate trước JOIN ở grain nào?
- Có predicate nào làm mất partition pruning?
- Có sort/distinct/window nào tốn kém?
- Có cách nào giảm scan mà vẫn giữ đủ population?
Không bỏ điều kiện snapshot, as-of hoặc eligibility
chỉ để query chạy nhanh hơn.
~~~

Không chấp nhận tối ưu bằng cách bỏ `snapshot_id`, rút ngắn cửa sổ thời gian hoặc loại nhóm NULL mà không có phê duyệt.

## 31. Bảo mật: không gửi bí mật hoặc dữ liệu định danh vào prompt

Khi dùng AI, chỉ cung cấp schema và fixture đã được phép chia sẻ. Không đưa vào prompt:

- Password, API key, token, connection string.
- Email, số điện thoại, địa chỉ hoặc định danh khách hàng.
- Dòng dữ liệu giao dịch có thể nhận diện cá nhân.
- Bảng nội bộ hạn chế truy cập.
- Thông tin hợp đồng, chính sách hoặc dữ liệu nhạy cảm chưa được phép xử lý.

Thay bằng schema rút gọn, dữ liệu tổng hợp hoặc fixture giả lập. Nếu dùng môi trường AI được tổ chức phê duyệt, vẫn phải tuân thủ quyền truy cập và chính sách dữ liệu.

## 32. Thực thi an toàn: xem xét trước khi chạy

Một query do AI sinh nên đi qua các bước:

1. Đọc SQL như code, không xem như câu trả lời văn bản.
2. Xác minh dialect, bảng, cột, quyền và metric contract.
3. Chạy parser/linter nếu có.
4. Chạy trên fixture hoặc môi trường dev/staging.
5. Kiểm tra output và đối soát độc lập.
6. Xem query plan/cost estimate.
7. Chỉ chạy trên production theo quyền read-only và quy trình được duyệt.

Trong bài học này chỉ cần `SELECT`/CTE. Không yêu cầu AI sinh `DROP`, `DELETE`, `UPDATE`, `INSERT`, `TRUNCATE`, `CREATE OR REPLACE` hay stored procedure có side effect. Nếu có yêu cầu thay đổi dữ liệu, đó là một workflow khác cần review và authorization riêng.

## 33. Kiểm tra duplicate và grain trước aggregate

SQL kiểm tra khóa đơn trong snapshot:

~~~sql
SELECT
    order_id,
    COUNT(*) AS row_count
FROM analytics.orders_snapshot
WHERE snapshot_id = 'orders_20261205_0800'
GROUP BY order_id
HAVING COUNT(*) > 1;
~~~

Kỳ vọng fixture: **không có dòng nào**. Nếu có kết quả, chưa được dùng `COUNT(*)` làm paid orders. Điều tra snapshot key, nguồn duplicate hoặc quy tắc dedup trước.

Kiểm tra null amount:

~~~sql
SELECT
    COUNT(*) AS row_count,
    COUNT(*) FILTER (WHERE net_paid_vnd IS NULL)
        AS missing_net_amount,
    COUNT(*) FILTER (WHERE channel IS NULL)
        AS unknown_channel
FROM analytics.orders_snapshot
WHERE snapshot_id = 'orders_20261205_0800';
~~~

`unknown_channel` có thể được giữ thành nhóm `Unknown`; `missing_net_amount` cần policy riêng. Không dùng `COALESCE(net_paid_vnd, 0)` nếu chưa có xác nhận.

## 34. Đối soát kết quả với fixture

Một bảng kết quả cần tự kiểm:

| Kiểm tra | Expected |
| --- | ---: |
| PaidSearch orders | **2** |
| PaidSearch net revenue | **220.000 VND** |
| PaidSearch AOV | **110.000 VND** |
| Organic orders | **2** |
| Organic net revenue | **180.000 VND** |
| Organic AOV | **90.000 VND** |
| Tổng paid orders | **4** |
| Tổng net revenue | **400.000 VND** |
| Tổng AOV | **100.000 VND** |

Nếu query cho 5 đơn, có thể đã tính cả cancelled hoặc nhầm biên tháng. Nếu cho 4 đơn nhưng doanh thu 500.000, có thể đã tính cả đơn O005 tháng 12 hoặc dùng gross thay vì net. Nếu số đơn đúng mà AOV sai, kiểm tra numerator, currency, rounding và null amount.

## 35. Yêu cầu AI tạo truy vấn kiểm thử riêng

Không chỉ yêu cầu AI kiểm tra chính query của nó. Hãy yêu cầu một query độc lập để kiểm tra:

~~~text
Hãy tạo các câu SELECT kiểm tra kết quả truy vấn AOV:
1. Duplicate order_id trong snapshot.
2. Order status và số đơn bị loại.
3. Số bản ghi trước/sau filter thời gian.
4. NULL net_paid_vnd và NULL channel.
5. Tổng paid orders và net revenue theo channel.
6. Đối soát tổng các channel với toàn bộ population.
7. Boundary order đúng đầu tháng và đúng đầu tháng kế tiếp.

Không sửa query chính. Mỗi test cần ghi expected behavior
và cách diễn giải nếu test fail.
~~~

Kiểm thử độc lập giúp phát hiện trường hợp query chính và lời giải thích của AI cùng mắc một lỗi.

## 36. Review SQL như reviewer hoài nghi

Prompt review:

~~~text
Hãy review query sau như reviewer khó tính.
Không mặc định query đúng và không tự bịa schema.
Kiểm tra lần lượt:
- Dialect và engine version;
- Bảng/cột có trong schema;
- Grain từng CTE và cardinality từng JOIN;
- Numerator, denominator, status, eligibility;
- COUNT, DISTINCT và fanout;
- NULL, zero, duplicate và unknown;
- Timezone, window và boundary;
- Currency, discount/refund và rounding;
- Snapshot, ingestion cutoff và late data;
- Filter, partition pruning và chi phí;
- Quyền truy cập và side effects.

Với mỗi phát hiện, trả:
SEVERITY (BLOCKER/HIGH/MEDIUM/LOW),
đoạn SQL liên quan, lý do, tác động có thể xảy ra,
cách xác minh và đề xuất sửa.
Nếu không đủ dữ kiện, ghi UNKNOWN.
Không nói query đã được thực thi.
~~~

Reviewer AI là một góc nhìn bổ sung. Người review cần kiểm chứng từng phát hiện và vẫn chịu trách nhiệm về việc duyệt.

## 37. Lặp prompt có kiểm soát khi query sai

Một vòng lặp tốt:

1. Cung cấp prompt có schema và metric contract.
2. Nhận query cùng assumption list.
3. Kiểm tra dialect và grain.
4. Chạy test trên fixture.
5. Đưa lỗi cụ thể cho AI, không chỉ nói “kết quả sai”.
6. Yêu cầu sửa đúng phần lỗi, giữ nguyên các định nghĩa đã chốt.
7. Chạy lại toàn bộ regression tests.
8. Ghi lại phiên bản query và thay đổi.

Ví dụ feedback:

> “Query trả 280.000 VND cho PaidSearch nhưng expected là 220.000. `order_items` có hai dòng cho O001; query đang JOIN trước khi SUM order amount. Hãy aggregate detail về một dòng/order trước JOIN. Giữ nguyên metric, snapshot, timezone và filter status. Trả thêm test chứng minh mỗi order chỉ xuất hiện một lần sau JOIN.”

Feedback này chỉ rõ sai lệch, nguyên nhân và ràng buộc cần giữ.

## 38. Khi nào AI phải hỏi lại thay vì viết SQL?

Các thiếu sót không nên tự suy đoán:

- “Doanh thu” là gross, net, paid, recognized hay cash received?
- AOV tính theo order, customer hay session?
- Refund trừ vào tháng đặt đơn hay tháng hoàn tiền?
- Status nào được tính là thành công?
- Kênh attribution là first-touch, last-touch hay channel lúc thanh toán?
- Timezone của cohort là UTC hay local?
- `NULL` channel có bị loại không?
- Có cần tính cả đơn pending?
- Dữ liệu đã đủ maturity chưa?
- Currency đã chuẩn hóa hay còn nhiều loại?

Nếu câu trả lời làm thay đổi numerator, denominator, grain hoặc population, AI nên dừng và hỏi. Có thể đưa một **bản nháp với giả định được đánh dấu** cho mục đích thảo luận, nhưng không được gọi đó là kết quả chính thức.

## 39. Lưu dấu vết prompt, query và kết quả

Một lần dùng AI để soạn SQL nên lưu:

| Trường | Mục đích |
| --- | --- |
| `request_id` | Nhận diện yêu cầu phân tích. |
| `business_question` | Câu hỏi đã được owner xác nhận. |
| `metric_id/version` | Định nghĩa chỉ số. |
| `dialect/engine_version` | Phương ngữ và engine mục tiêu. |
| `schema_reference` | Schema/data dictionary được cung cấp. |
| `prompt_version` | Mẫu prompt hoặc hướng dẫn đã dùng. |
| `generated_query_hash` | Nhận diện query đã sinh và review. |
| `review_notes` | Giả định, lỗi và quyết định xử lý. |
| `snapshot_id/data_as_of` | Trạng thái dữ liệu. |
| `test_results` | Fixture, QA và reconciliation. |
| `approver` | Người duyệt query và metric. |

Không lưu prompt chứa PII hoặc secret. Có thể lưu bản prompt đã loại bỏ dữ liệu nhạy cảm cùng query đã được review.

## 40. Những sai lầm thường gặp

1. Chỉ ghi “SQL” mà không nêu dialect và engine version.
2. Cung cấp câu hỏi nhưng không cung cấp schema.
3. Không nêu grain của bảng nguồn.
4. Để AI tự chọn numerator hoặc denominator.
5. Để AI tự suy status nào là đơn hợp lệ.
6. Dùng hàm đúng ở BigQuery nhưng sai ở PostgreSQL.
7. Dùng `COUNT(*)` sau JOIN one-to-many.
8. Dùng `COUNT(DISTINCT)` để che fanout trong tổng tiền.
9. Dùng `COALESCE(amount, 0)` mà không có null policy.
10. Lọc NULL channel và vô tình loại một phần population.
11. Dùng `BETWEEN` cho timestamp mà không hiểu biên cuối.
12. Không chuyển timestamp sang timezone nghiệp vụ trước khi gắn tháng.
13. Không cố định snapshot/as-of.
14. Trộn gross và net revenue.
15. Cộng tiền khác currency.
16. Làm tròn từng dòng trước khi tổng hợp.
17. Dùng alias hoặc tên cột AI tự tạo.
18. Chạy query lớn ngay trên production.
19. Không kiểm tra query plan/cost.
20. Tin AI đã chạy query dù nó chỉ sinh văn bản.
21. Chỉ kiểm tra cú pháp mà không kiểm tra business meaning.
22. Không tạo fixture và expected result độc lập.
23. Sửa query để khớp expected mà không tìm nguyên nhân.
24. Không yêu cầu AI nêu giả định và UNKNOWN.
25. Không lưu query version, prompt và snapshot.
26. Đưa dữ liệu cá nhân hoặc credential vào prompt.
27. Dùng AI review như người phê duyệt cuối cùng.
28. Tự động thực thi DDL/DML do AI sinh mà không có quy trình kiểm soát.

## 41. Bài tập vận dụng

**Bài 1–16** dùng fixture `orders_snapshot` tháng 11/2026: một dòng/order/snapshot; snapshot `orders_20261205_0800`; cutoff **05/12/2026 08:00+07**; timezone `Asia/Ho_Chi_Minh`; status PAID được tính; net amount đã trừ discount/refund đến snapshot; AOV = net revenue / paid orders. Sáu dòng: **O001 PaidSearch PAID 100.000 ngày 02/11**, **O002 Organic PAID 80.000 ngày 10/11**, **O003 PaidSearch PAID 120.000 ngày 11/11**, **O004 PaidSearch CANCELLED 0 ngày 20/11**, **O005 Organic PAID 60.000 đúng 01/12 00:00**, **O006 Organic PAID 100.000 ngày 30/11 23:59**. Mọi dòng cùng snapshot và ingest trước cutoff. **Bài 17–20** là tình huống review độc lập; không cộng dữ liệu ngoài fixture vào phép tính.

1. Viết một prompt yêu cầu AI tạo SQL PostgreSQL 15 tính AOV tháng 11 theo channel, có đủ metric contract.
2. Tính paid orders và net revenue của PaidSearch.
3. Tính paid orders và net revenue của Organic.
4. Tính AOV từng channel và AOV tổng.
5. Vì sao O004 và O005 bị loại?
6. Nếu AI dùng `COUNTIF(order_status='PAID')` trong PostgreSQL, cần phản hồi gì?
7. Nếu AI dùng `SAFE_DIVIDE` trong PostgreSQL, chuyển sang cách nào?
8. Nếu AI JOIN order_items trước khi SUM net revenue, điều gì có thể xảy ra?
9. Nêu ba câu hỏi cần hỏi khi AI tự giả định refund được trừ vào tháng nào.
10. Viết điều kiện timestamp nửa mở cho tháng 11 theo `Asia/Ho_Chi_Minh` trong PostgreSQL.
11. Nếu channel NULL, theo fixture nên xử lý thế nào? Còn net amount NULL thì sao?
12. Viết SQL kiểm tra duplicate `order_id` trong snapshot.
13. Nếu query trả PaidSearch revenue 280.000, hãy chẩn đoán nguyên nhân có thể và đề xuất kiểm tra.
14. Chuyển ý tưởng tính AOV sang BigQuery: nêu ít nhất ba khác biệt cú pháp cần chú ý.
15. Nếu `paid_at` là `TIMESTAMP_NTZ` trong Snowflake, cần hỏi thông tin gì trước khi chuyển timezone?
16. Liệt kê tối thiểu tám trường nên lưu để tái lập một lần AI hỗ trợ viết SQL.
17. **Tình huống độc lập:** AI tự thêm `customer_segment` không có trong schema và viết query hoàn chỉnh. Hãy viết review comment và cách xử lý.
18. **Tình huống độc lập:** Query chạy thành công nhưng total revenue cao hơn Finance 12%. Nêu trình tự điều tra grain, refund, currency và snapshot.
19. **Tình huống độc lập:** Người dùng yêu cầu AI sinh `DELETE` để xóa đơn trùng. Vì sao không nên thực thi trực tiếp, và cần quy trình nào?
20. Viết memo **5–7 câu** cho quản lý giải thích vì sao SQL do AI sinh cần đúng dialect, metric contract, assumption review và validation trước khi dùng trong dashboard.

### Tự đối chiếu

1. Prompt mẫu cần nêu PostgreSQL 15; bảng và schema; grain một dòng/order/snapshot; AOV = SUM(net_paid_vnd)/COUNT(order_id); status PAID; tháng địa phương `[01/11, 01/12)`; timezone; snapshot ID; as-of; null channel thành Unknown; chỉ SELECT/CTE; AI phải liệt kê giả định và validation queries.
2. PaidSearch gồm O001 và O003; **2 đơn**, \(100.000+120.000=\boxed{220.000\text{ VND}}\).
3. Organic gồm O002 và O006; **2 đơn**, \(80.000+100.000=\boxed{180.000\text{ VND}}\).
4. PaidSearch AOV \(220.000/2=\boxed{110.000}\); Organic \(180.000/2=\boxed{90.000}\); tổng \(400.000/4=\boxed{100.000\text{ VND}}\).
5. O004 bị loại vì `CANCELLED`; O005 nằm đúng mốc **01/12 00:00**, là biên kết thúc exclusive của tháng 11.
6. `COUNTIF` là cú pháp quen thuộc của BigQuery, không phải cú pháp PostgreSQL 15. Dùng `COUNT(*) FILTER (WHERE order_status='PAID')` hoặc `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` tùy query và dialect.
7. PostgreSQL dùng `a::numeric / NULLIF(b, 0)` hoặc `CAST(a AS numeric) / NULLIF(b,0)` để tránh chia cho 0 và tránh integer division.
8. Mỗi đơn có thể lặp theo số item; `SUM(net_paid_vnd)` bị nhân theo số dòng detail. Aggregate order_items về một dòng/order trước JOIN hoặc tính metric ở grain order riêng.
9. Hỏi: refund được ghi nhận theo ngày đặt đơn hay ngày refund? Refund partial/full có làm đổi order status không? `net_paid_vnd` đã trừ refund tới snapshot nào và late refund được restate ra sao?
10. `paid_at >= (TIMESTAMP '2026-11-01 00:00:00' AT TIME ZONE 'Asia/Ho_Chi_Minh') AND paid_at < (TIMESTAMP '2026-12-01 00:00:00' AT TIME ZONE 'Asia/Ho_Chi_Minh')`.
11. Channel NULL được giữ thành nhóm **Unknown** bằng `COALESCE`. Net amount NULL không tự đổi 0; cần QA/hold hoặc policy được owner xác nhận.
12. `SELECT order_id, COUNT(*) FROM analytics.orders_snapshot WHERE snapshot_id='orders_20261205_0800' GROUP BY order_id HAVING COUNT(*)>1;` Fixture kỳ vọng không có dòng.
13. Kiểm tra JOIN fanout, duplicate order_id, status filter, snapshot và refund. Đối chiếu số dòng trước/sau JOIN, tổng tiền tại grain order và từng channel; PaidSearch expected **220.000 VND** trong fixture.
14. BigQuery dùng backtick cho fully qualified table, `DATE(timestamp, timezone)` và `DATE_TRUNC(date, MONTH)`, `SAFE_DIVIDE` thay cho `NULLIF` division; cũng cần kiểm tra TIMESTAMP vs DATETIME.
15. Hỏi timestamp NTZ đại diện UTC hay giờ địa phương; timezone nguồn; timezone đích; quy tắc DST nếu có; snapshot và cutoff. Không tự giả định NTZ là UTC.
16. Ví dụ: business question, metric ID/version, dialect/engine version, schema reference, prompt version, generated query hash, snapshot ID, data as-of, parameter/timezone, review notes, test results, approver.
17. Review comment: “`customer_segment` không có trong schema được cung cấp. Không được tự giả định cột hoặc JOIN dimension. Hãy bỏ cột đó hoặc yêu cầu schema/data dictionary và khóa JOIN được xác minh; đánh dấu UNKNOWN và không phát hành query cuối cho tới khi làm rõ.”
18. Bắt đầu kiểm tra cùng snapshot/as-of và currency; xác minh order grain/duplicate và fanout; đối soát status/eligibility; kiểm tra net vs gross, refund timing/partial/full; xác minh timezone và biên tháng; đối chiếu tổng theo order với ledger Finance; chỉ sửa sau khi tìm được nguyên nhân và ghi lại.
19. Không thực thi DML do AI sinh trực tiếp vì có thể xóa nhầm dữ liệu, sai khóa hoặc thiếu điều kiện transaction/backup. Cần xác định owner, duplicate rule, preview SELECT, transaction/rollback plan, backup, staging test, peer review và quyền phê duyệt; nếu không có authorization thì không chạy.
20. Ví dụ: “AI có thể rút ngắn thời gian soạn SQL, nhưng truy vấn chỉ đáng tin khi dùng đúng dialect và schema của hệ thống. Trước khi sinh query, cần khóa grain, numerator, denominator, status, timezone và snapshot. AI phải công khai giả định và không tự tạo bảng/cột chưa được xác nhận. Người phân tích cần kiểm tra JOIN fanout, NULL, duplicate, boundary và đối soát với fixture hoặc nguồn độc lập. Query phải được review và chạy an toàn trong môi trường phù hợp trước khi đưa vào dashboard. Kết quả cần lưu dialect, metric version, query version và snapshot để tái lập.”

## 42. Checklist phát hành SQL có AI hỗ trợ

| Hạng mục | Điều kiện đạt |
| --- | --- |
| **Business question** | Câu hỏi và quyết định cần hỗ trợ rõ ràng. |
| **Dialect** | Engine, version và kiểu timestamp đã xác nhận. |
| **Schema** | Bảng, cột, PK/FK, grain và cardinality có nguồn. |
| **Metric contract** | Numerator, denominator, eligibility, status và null policy rõ. |
| **Time** | Timezone, window, boundary, snapshot và as-of rõ. |
| **AI assumptions** | CONFIRMED/INFERRED/UNKNOWN được tách. |
| **SQL review** | Syntax, alias, JOIN, NULL, duplicate và division được kiểm. |
| **Fixture** | Expected result độc lập đã đối chiếu. |
| **Validation** | QA queries, reconciliation và query plan đạt. |
| **Security** | Prompt không chứa secret/PII; query chỉ có quyền cần thiết. |
| **Execution** | Đã thử trong môi trường phù hợp và được duyệt. |
| **Reproducibility** | Query, prompt, metric version, snapshot và reviewer được ghi. |

Nếu một mục quan trọng chưa đạt, giữ query ở trạng thái draft; không biến output AI thành KPI chính thức.

## Ghi nhớ

**AI chỉ nên là trợ lý soạn SQL và rà soát giả định; người phân tích chịu trách nhiệm về ý nghĩa và tính đúng của kết quả.** Hãy chỉ rõ dialect/engine version, schema, grain, metric contract, timezone, snapshot và null policy trước khi yêu cầu query. Trong fixture PostgreSQL 15, AOV tháng 11 là **110.000 VND cho PaidSearch**, **90.000 VND cho Organic** và **100.000 VND toàn kỳ**; O004 bị loại vì CANCELLED, O005 bị loại vì nằm đúng biên đầu tháng 12. Luôn kiểm tra cú pháp đặc thù dialect, tên cột AI tự thêm, `COUNT`/`DISTINCT`, JOIN fanout, refund, currency, NULL và biên thời gian. Yêu cầu AI liệt kê giả định, hỏi lại khi thiếu dữ kiện làm đổi metric, tạo validation query và không tự tuyên bố đã chạy thành công. Chỉ thực thi sau khi review, test trên fixture/staging, xem chi phí và xác nhận quyền truy cập. Lưu query/prompt version, metric version, snapshot, tham số và kết quả kiểm thử để truy lại. **Một query chạy được chưa chắc trả lời đúng câu hỏi kinh doanh.**

