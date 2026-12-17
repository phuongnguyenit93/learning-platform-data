# Tính tỷ lệ mua lại trong 30 ngày cho các nhóm đã đủ thời gian quan sát

## 1. Câu hỏi kinh doanh và sai lầm thường gặp

Trong **Data Analytics**, nhóm kinh doanh có thể hỏi: “Trong số khách hàng mua lần đầu, bao nhiêu phần trăm quay lại mua trong 30 ngày?” Kết quả giúp đánh giá trải nghiệm mua đầu tiên, chất lượng thu hút khách, chính sách giữ chân và khả năng tạo đơn hàng lặp lại. SQL phù hợp để xây dựng cohort, xác định lần mua đầu, phát hiện đơn tiếp theo và tổng hợp theo ngày hoặc phân khúc.

Một sai lầm rất phổ biến là tính tỷ lệ mua lại cho **tất cả khách vừa mua lần đầu**, bất kể họ đã có đủ 30 ngày để quay lại hay chưa. Ví dụ, khách mua lần đầu vào hôm qua mà chưa mua tiếp không thể được xem là một trường hợp **không mua lại trong 30 ngày**: còn 29 ngày chưa được quan sát. Nếu đưa họ vào mẫu số, tỷ lệ mua lại bị đánh thấp, đặc biệt khi sản phẩm đang thu hút nhiều khách hàng mới.

Để giải quyết đúng, cần làm rõ ba thứ:

1. **Sự kiện mua hợp lệ:** booking hay đơn hàng ở trạng thái nào được tính là một lần mua?
2. **Cửa sổ 30 ngày:** bắt đầu từ thời điểm nào, bao gồm hoặc loại trừ biên thời gian ra sao?
3. **Điều kiện đủ quan sát:** thời điểm chốt báo cáo và độ đầy đủ dữ liệu đã cho phép theo dõi trọn cửa sổ của khách hoặc nhóm hay chưa?

Mục tiêu bài học là viết SQL PostgreSQL tính **tỷ lệ mua lại trong 30 ngày trên những cohort đã đủ thời gian quan sát**, kiểm tra kết quả bằng bộ dữ liệu giả định, phân biệt trưởng thành theo từng khách với trưởng thành theo cả nhóm, và chuyển kết quả thành nhận định kinh doanh thận trọng.

## 2. Hợp đồng chỉ số: thế nào là “mua lại trong 30 ngày”?

Trước khi viết SQL, thống nhất một **metric contract**:

| Thành phần | Quy ước minh họa của bài |
| --- | --- |
| Đối tượng | Khách hàng có mã customer_id ổn định và ít nhất một đơn **confirmed** hợp lệ |
| Lần mua đầu | Đơn confirmed hợp lệ **đầu tiên trong toàn bộ lịch sử đủ bao phủ**, không phải đơn đầu tiên trong một bộ lọc thời gian tùy tiện |
| Mốc bắt đầu | Thời điểm xác nhận/ghi nhận mua hợp lệ của đơn đầu, gọi là first_purchase_at |
| Mua lại | Có **ít nhất một order_id hợp lệ khác** thuộc cùng customer_id, được mua **sau** mốc đầu và **trước** mốc đầu cộng 720 giờ |
| Cửa sổ quan sát | Khoảng thời gian mở ở đầu và cuối: \(t_0 < t < t_0 + 720\text{ giờ}\) |
| Tập đủ điều kiện | Chỉ các khách hoặc cohort đã có **đầy đủ dữ liệu đến hết cửa sổ 720 giờ** |
| Kết quả mỗi khách | 1 nếu có ít nhất một lần mua lại hợp lệ trong cửa sổ, ngược lại 0 **khi đã đủ quan sát** |
| Đơn vị tổng hợp | Khách hàng duy nhất, không phải số đơn thứ hai hoặc số sự kiện |
| Phạm vi phân khúc | Cohort theo ngày mua đầu và có thể phân tích thêm theo kênh của **lần mua đầu** |
| Mốc chốt | Một as_of_timestamp gắn với dữ liệu đã nhận và đối soát tới mốc đó |

Đây là **một định nghĩa cụ thể** cho bài học, không phải chuẩn duy nhất. Tổ chức có thể chọn ngày mua lại tính theo ngày lịch, đơn đã thanh toán, đơn hoàn tất sử dụng, hoặc mua lần thứ hai kể từ một sự kiện chiến dịch. Khi đó phải điều chỉnh SQL, mẫu số và tên chỉ số cho phù hợp.

### 30 ngày liên tục khác 30 ngày lịch

Trong bài này **30 ngày = 30 × 24 = 720 giờ** kể từ thời điểm mua đầu. Vì vậy:

- Đơn thứ hai **29 ngày 23 giờ 59 phút** sau đơn đầu: **được tính**.
- Đơn thứ hai **đúng 30 ngày** sau đơn đầu: **không tính** theo quy tắc biên trên mở.
- Đơn thứ hai **32 ngày** sau đơn đầu: **không tính**.
- Hai order_id có cùng timestamp bắt đầu được xử lý theo quy tắc thời gian đã nêu; trong bài, điều kiện sau mốc đầu là **lớn hơn nghiêm ngặt**, không tự đoán thứ tự khi đồng hồ trùng.

Nếu doanh nghiệp muốn tính **cả đúng thời điểm hết 30 ngày**, có thể chuyển sang biên trên đóng; nhưng phải nói rõ và áp dụng nhất quán giữa SQL, dashboard và kiểm thử.

### Lần mua đầu phải là lần mua đầu thật sự

Một câu truy vấn chỉ lấy đơn trong tháng 11 rồi dùng ROW_NUMBER để tìm “lần đầu” có thể gán nhầm khách từng mua trong tháng 10 thành khách mới của tháng 11. Để đo **mua lại sau lần mua đầu**, dữ liệu lịch sử phải đủ sâu để xác định lần đầu thật; nếu lịch sử trước một mốc không có, cần khai báo **left-censoring** hoặc đổi tên metric thành “mua lại sau đơn đầu tiên quan sát được”.

Trong sản phẩm thật, cũng phải xác định tác động của đơn hủy, hoàn tiền, đơn giả, đơn được tạo thủ công, thay đổi ID người dùng và chính sách gộp tài khoản. Các quyết định đó làm thay đổi khách được tính là mới và đơn nào được tính mua lại.

## 3. Tỷ lệ và điều kiện trưởng thành của cửa sổ

Ký hiệu:

- \(t_i\): thời điểm khách \(i\) mua lần đầu hợp lệ.
- \(W\): thời điểm xa nhất mà nguồn dữ liệu đã được xác nhận đầy đủ (source-complete watermark).
- \(r_i=1\) nếu tồn tại đơn hợp lệ tiếp theo cùng khách với \(t_i<t<t_i+720\text{ giờ}\); ngược lại \(r_i=0\).
- \(e_i=1\) nếu \(t_i+720\text{ giờ}\le W\), tức khách đã có đủ 30 ngày dữ liệu.

Tỷ lệ mua lại trong 30 ngày trên tập khách **đủ thời gian quan sát** là:

\[
\text{Repeat Rate}_{30} =
\frac{\sum_i e_i r_i}{\sum_i e_i}\times100\%,
\qquad \sum_i e_i>0.
\]

Mẫu số bằng 0 có nghĩa **chưa có khách đủ điều kiện**, không có nghĩa tỷ lệ mua lại là 0%.

**Điểm cần phân biệt:** một mốc as_of do người dùng chọn **không tự chứng minh nguồn đã đầy đủ** tới mốc đó. Nếu pipeline thanh toán chưa nhận xong sự kiện hoặc có backfill, \(W\) phải dựa trên manifest, watermark và đối soát nguồn. Khi cần, sử dụng mốc hiệu dụng sớm hơn giữa thời điểm báo cáo và mốc nguồn đã đầy đủ.

## 4. Hai cách nói “nhóm đã đủ thời gian quan sát”

Trong thực hành, từ **cohort** thường chỉ nhóm khách có lần mua đầu trong **cùng ngày, tuần hoặc tháng**, nhưng điều kiện trưởng thành có thể áp dụng ở hai cấp khác nhau.

### 4.1. Trưởng thành ở cấp từng khách

Lọc khách có \(t_i+720\text{ giờ}\le W\), rồi tổng hợp theo kênh, thiết bị hoặc tháng. Cách này hợp lệ nếu tên chỉ số nói rõ **“trong số khách đã đủ 30 ngày quan sát”**.

Tuy nhiên, một cohort tháng mới có thể chỉ có những người mua **đầu tháng** được tính; người mua cuối tháng chưa được tính. Tỷ lệ khi ấy đại diện cho **phần khách đã đủ thời gian trong tháng**, chưa đại diện cho toàn bộ cohort tháng. Nếu nhóm đầu tháng và cuối tháng có hành vi khác nhau, so sánh với cohort tháng đã hoàn chỉnh có thể sai lệch.

### 4.2. Trưởng thành của toàn bộ cohort ngày/tuần/tháng

Nếu muốn công bố chỉ số cho **toàn bộ cohort ngày**, cần đợi đến khi **người mua muộn nhất có thể thuộc ngày đó** cũng đã có trọn cửa sổ 30 ngày. Với một cohort theo ngày tại múi giờ nghiệp vụ, chọn mốc chặt chẽ:

\[
\text{cohort\_ready\_at} =
\text{đầu ngày kế tiếp theo giờ địa phương}
+720\text{ giờ}.
\]

Chỉ công bố cohort khi \(\text{cohort\_ready\_at}\le W\). Đây là cách **bảo thủ, dễ kiểm chứng**: ngày 15/11 chỉ được coi trưởng thành toàn bộ khi mọi lần mua có thể xảy ra đến sát 00:00 ngày 16/11 đã qua 720 giờ.

Tương tự, cohort tháng 11 chỉ được coi **đủ toàn tháng** khi cửa sổ 30 ngày tính từ **đầu tháng 12** đã được quan sát đầy đủ. Tránh so sánh một cohort tháng chưa trưởng thành với một tháng trước đã có đủ thời gian.

Trong bài, truy vấn chính dùng **cohort ngày đã trưởng thành toàn bộ**. Sau đó ta so sánh với cách lọc khách đã trưởng thành để thấy hai mẫu số khác nhau.

## 5. Bộ dữ liệu giả định: chín khách, nhiều lần đặt thuê

Giả sử một nền tảng đặt thuê coi một booking có trạng thái **confirmed** là một đơn mua hợp lệ phục vụ metric trong bài. Các timestamp đều theo **UTC+07:00**, đơn có order_id duy nhất; người mua có customer_id ổn định. Đây là dữ liệu **hoàn toàn giả định**, độc lập với hệ thống thực.

Mốc xem báo cáo và mốc dữ liệu đã được xác nhận đầy đủ đều là **15/12/2026 12:00 UTC+07:00**. Ta giả định nguồn đã được đối soát và không còn sự kiện hợp lệ bị thiếu trước mốc này.

| Khách | Đơn đầu confirmed | Đơn tiếp theo hoặc tình trạng | Kết quả trong 720 giờ |
| --- | --- | --- | --- |
| **U01** | 01/11 09:00, O01, Web | 04/11 15:00, O02 | **Có** |
| **U02** | 01/11 11:00, O03, App | Một đơn khác O18 bị cancelled | **Không** (đơn hủy không hợp lệ) |
| **U03** | 08/11 10:00, O04, Web | 10/12 10:00, O05 | **Không** (sau 32 ngày) |
| **U04** | 14/11 14:00, O06, App | 14/12 13:59, O07 | **Có** (trước hạn 1 phút) |
| **U05** | 15/11 09:00, O08, Web | 15/12 08:59, O09 | **Có**, nhưng **ngày 15/11 chưa trưởng thành toàn bộ** |
| **U06** | 15/11 18:00, O10, App | 18/11 12:00, O11 | **Chưa đủ quan sát** ở cấp khách |
| **U07** | 20/11 09:00, O12, Web | 22/11 10:00, O13 | **Chưa đủ quan sát** ở cấp khách |
| **U08** | 01/12 09:00, O14, App | 03/12 09:00, O15 | **Chưa đủ quan sát** ở cấp khách |
| **U09** | 14/11 20:00, O16, Web | 14/12 20:00, O17 | **Không** (đúng biên 720 giờ) |

**Đừng đưa U06, U07, U08 vào mẫu số** chỉ vì họ chưa có thời gian chờ đủ 30 ngày. Dù U06/U07/U08 **đã xuất hiện đơn lặp lại**, nếu quy tắc báo cáo yêu cầu cohort đã trưởng thành, vẫn phải áp dụng điều kiện đồng đều cho mọi khách, thay vì **chỉ giữ người mua lại sớm**. Nếu chỉ giữ khách lặp lại sớm và loại khách chưa lặp lại, tỷ lệ sẽ bị thiên lệch tăng.

### Đối soát thủ công trước khi viết SQL

Ở mốc 15/12 12:00:

- **Ngày 01/11 trưởng thành:** U01 (có), U02 (không) → **1/2 = 50%**.
- **Ngày 08/11 trưởng thành:** U03 (không) → **0/1 = 0%**.
- **Ngày 14/11 trưởng thành:** U04 (có), U09 (không) → **1/2 = 50%**.
- **Ngày 15/11 chưa trưởng thành toàn bộ:** U05 đã có 720 giờ sau lần đầu lúc 09:00, nhưng U06 mua lần đầu lúc 18:00, đến 12:00 vẫn **chưa đủ**. Vì thế không xuất bản tỷ lệ **toàn cohort ngày 15/11**.
- **Ngày 20/11 và 01/12 chưa trưởng thành**, dù đã có khách mua lại.

Như vậy, trong các **cohort ngày hoàn chỉnh**, có \(2+1+2=5\) khách, \(1+0+1=2\) khách mua lại, tỷ lệ tổng trên nhóm đã trưởng thành là **2/5 = 40%**.

Nếu chỉ áp dụng **đủ thời gian ở cấp khách** thay vì đủ cả cohort ngày, sẽ có thêm U05 (đã đủ 720 giờ và có mua lại): **3/6 = 50%**. Hai kết quả **không mâu thuẫn**; chúng dùng **hai tập khách khác nhau** và phải được đặt tên đúng để tránh so sánh nhầm.

## 6. SQL PostgreSQL tự chứa: chỉ công bố cohort ngày đã trưởng thành

Truy vấn dưới đây có thể đặt vào một trình chạy **PostgreSQL** và dùng dữ liệu giả định khai báo ngay trong các CTE. Nó chỉ tính đơn có trạng thái confirmed, chọn đơn đầu theo lịch sử đầy đủ của bộ ví dụ, lọc ngày cohort trưởng thành và dùng **EXISTS** để mỗi khách được đánh dấu mua lại tối đa một lần.

~~~sql
WITH
params AS (
    SELECT
        TIMESTAMPTZ '2026-12-15 12:00:00+07' AS as_of_ts,
        TIMESTAMPTZ '2026-12-15 12:00:00+07' AS complete_through
),

-- Một order_id đại diện một đơn nghiệp vụ duy nhất trong ví dụ.
order_rows(order_id, customer_id, placed_at, first_channel, status) AS (
    VALUES
      ('O01', 'U01', TIMESTAMPTZ '2026-11-01 09:00:00+07', 'web', 'confirmed'),
      ('O02', 'U01', TIMESTAMPTZ '2026-11-04 15:00:00+07', 'web', 'confirmed'),
      ('O03', 'U02', TIMESTAMPTZ '2026-11-01 11:00:00+07', 'app', 'confirmed'),
      ('O04', 'U03', TIMESTAMPTZ '2026-11-08 10:00:00+07', 'web', 'confirmed'),
      ('O05', 'U03', TIMESTAMPTZ '2026-12-10 10:00:00+07', 'web', 'confirmed'),
      ('O06', 'U04', TIMESTAMPTZ '2026-11-14 14:00:00+07', 'app', 'confirmed'),
      ('O07', 'U04', TIMESTAMPTZ '2026-12-14 13:59:00+07', 'app', 'confirmed'),
      ('O08', 'U05', TIMESTAMPTZ '2026-11-15 09:00:00+07', 'web', 'confirmed'),
      ('O09', 'U05', TIMESTAMPTZ '2026-12-15 08:59:00+07', 'web', 'confirmed'),
      ('O10', 'U06', TIMESTAMPTZ '2026-11-15 18:00:00+07', 'app', 'confirmed'),
      ('O11', 'U06', TIMESTAMPTZ '2026-11-18 12:00:00+07', 'app', 'confirmed'),
      ('O12', 'U07', TIMESTAMPTZ '2026-11-20 09:00:00+07', 'web', 'confirmed'),
      ('O13', 'U07', TIMESTAMPTZ '2026-11-22 10:00:00+07', 'web', 'confirmed'),
      ('O14', 'U08', TIMESTAMPTZ '2026-12-01 09:00:00+07', 'app', 'confirmed'),
      ('O15', 'U08', TIMESTAMPTZ '2026-12-03 09:00:00+07', 'app', 'confirmed'),
      ('O16', 'U09', TIMESTAMPTZ '2026-11-14 20:00:00+07', 'web', 'confirmed'),
      ('O17', 'U09', TIMESTAMPTZ '2026-12-14 20:00:00+07', 'web', 'confirmed'),
      ('O18', 'U02', TIMESTAMPTZ '2026-11-03 09:00:00+07', 'app', 'cancelled')
),

valid_orders AS (
    SELECT o.order_id, o.customer_id, o.placed_at, o.first_channel
    FROM order_rows AS o
    CROSS JOIN params AS p
    WHERE o.status = 'confirmed'
      AND o.order_id IS NOT NULL
      AND o.customer_id IS NOT NULL
      AND o.placed_at <= p.complete_through
),

ranked_orders AS (
    SELECT
        v.*,
        ROW_NUMBER() OVER (
            PARTITION BY v.customer_id
            ORDER BY v.placed_at, v.order_id
        ) AS order_rank
    FROM valid_orders AS v
),

first_orders AS (
    SELECT
        customer_id,
        order_id AS first_order_id,
        placed_at AS first_purchase_at,
        first_channel
    FROM ranked_orders
    WHERE order_rank = 1
),

cohorts AS (
    SELECT
        f.*,
        (f.first_purchase_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
            AS cohort_date,
        (
            (
                ((f.first_purchase_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date + 1)
                ::timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh'
            ) + INTERVAL '720 hours'
        ) AS cohort_day_ready_at
    FROM first_orders AS f
),

-- Chỉ giữ NGÀY có toàn bộ cửa sổ 720 giờ đã được quan sát.
matured_day_buyers AS (
    SELECT c.*
    FROM cohorts AS c
    CROSS JOIN params AS p
    WHERE c.cohort_day_ready_at <= p.complete_through
      AND c.first_purchase_at <= p.as_of_ts
),

repeat_flags AS (
    SELECT
        m.customer_id,
        m.cohort_date,
        m.first_channel,
        EXISTS (
            SELECT 1
            FROM valid_orders AS v
            WHERE v.customer_id = m.customer_id
              AND v.order_id <> m.first_order_id
              AND v.placed_at > m.first_purchase_at
              AND v.placed_at < m.first_purchase_at + INTERVAL '720 hours'
        ) AS repeat_within_30d
    FROM matured_day_buyers AS m
)

SELECT
    cohort_date,
    COUNT(*) AS first_buyers,
    COUNT(*) FILTER (WHERE repeat_within_30d) AS repeat_buyers_30d,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE repeat_within_30d)
        / NULLIF(COUNT(*), 0),
        2
    ) AS repeat_rate_pct
FROM repeat_flags
GROUP BY cohort_date
ORDER BY cohort_date;
~~~

**Kết quả dự kiến của bộ ví dụ:**

| cohort_date | first_buyers | repeat_buyers_30d | repeat_rate_pct |
| --- | ---: | ---: | ---: |
| 2026-11-01 | 2 | 1 | 50,00 |
| 2026-11-08 | 1 | 0 | 0,00 |
| 2026-11-14 | 2 | 1 | 50,00 |

Không xuất hiện ngày 15/11, 20/11 hay 01/12 vì các **cohort ngày** chưa trưởng thành toàn bộ tại mốc chốt. Không được điền 0% cho những ngày ấy: đó là **chưa đủ dữ liệu để công bố tỷ lệ**, chứ không phải tất cả khách đều không mua lại.

### Giải thích các CTE

1. **params:** cố định as_of và complete_through. Trên dữ liệu thật, complete_through phải lấy từ nguồn xác nhận độ đầy đủ, không tự mặc định bằng thời điểm hiện tại.
2. **order_rows:** dữ liệu nguồn giả định, gồm cả một đơn cancelled để minh họa bộ lọc hợp lệ.
3. **valid_orders:** chỉ giữ đơn được định nghĩa là lần mua thực sự, có ID và thời điểm hợp lệ.
4. **ranked_orders:** chọn đơn đầu theo khách bằng ROW_NUMBER; thứ tự phụ order_id giúp kết quả xác định khi timestamp bằng nhau.
5. **first_orders:** một dòng trên khách mua lần đầu, lưu cả **kênh mua đầu** để phân khúc sau này.
6. **cohorts:** gán ngày mua đầu theo giờ Việt Nam và tính mốc mà **cả ngày** đã có đủ 720 giờ quan sát.
7. **matured_day_buyers:** chỉ cho phép các khách thuộc **ngày cohort đã hoàn chỉnh**.
8. **repeat_flags:** dùng EXISTS thay vì JOIN đếm trực tiếp; khách mua lại ba lần vẫn chỉ có cờ 1, không bị đếm thành ba khách mua lại.
9. **SELECT cuối:** chia số **khách** mua lại cho số **khách** mua đầu thuộc nhóm đủ điều kiện, sau đó nhân 100%.

**Ghi chú múi giờ:** phép tính 720 giờ dùng cho một cửa sổ thời gian liên tục; ngày cohort được xác định bằng Asia/Ho_Chi_Minh. Đây là múi giờ không có chuyển giờ mùa hè. Với thị trường có DST, phải giữ quy tắc **giờ liên tục** khác với “30 ngày lịch” thật rõ ràng.

## 7. Đủ thời gian ở cấp từng khách: phép tính khác nhưng cũng hợp lệ

Nếu mục tiêu là theo dõi **những khách đã qua trọn 30 ngày** tại mốc chốt, thay điều kiện trưởng thành của cả ngày bằng điều kiện cho từng người:

~~~sql
-- Thay CTE matured_day_buyers của truy vấn chính:
matured_day_buyers AS (
    SELECT c.*
    FROM cohorts AS c
    CROSS JOIN params AS p
    WHERE c.first_purchase_at + INTERVAL '720 hours'
          <= p.complete_through
      AND c.first_purchase_at <= p.as_of_ts
),
~~~

Với cách này, U05 đủ điều kiện vì lần mua đầu 15/11 09:00 đã có đủ 720 giờ tại 15/12 09:00; U06 chưa đủ vì lần đầu 15/11 18:00. Kết quả tổng **6 người đủ quan sát, 3 người mua lại = 50%**.

**Không được gọi tỷ lệ này là “tỷ lệ của toàn bộ cohort 15/11”**. Nó chỉ tính **phần khách đủ 30 ngày** tại thời điểm chốt. Khi gộp nhóm theo tháng, cần ghi rõ cohort tháng **chưa trưởng thành toàn bộ**, nếu không dễ so sánh một nhóm đầu tháng với tháng trước đã đủ người.

Nếu chỉ có nhu cầu báo cáo **tỷ lệ theo tháng của những cohort hoàn chỉnh**, hãy đặt điều kiện trưởng thành ở **đầu tháng kế tiếp + 720 giờ**. Cách này có thể làm báo cáo trễ hơn, nhưng cho phép so sánh các cohort tháng với cửa sổ quan sát nhất quán.

## 8. Phân rã tỷ lệ theo kênh và tránh thay đổi mẫu số

Có thể thay phần SELECT cuối của truy vấn chính bằng truy vấn nhóm theo first_channel:

~~~sql
-- Sử dụng các CTE của truy vấn chính, thay SELECT cuối bằng:
SELECT
    first_channel,
    COUNT(*) AS eligible_first_buyers,
    COUNT(*) FILTER (WHERE repeat_within_30d) AS repeat_buyers_30d,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE repeat_within_30d)
        / NULLIF(COUNT(*), 0), 2
    ) AS repeat_rate_pct
FROM repeat_flags
GROUP BY first_channel
ORDER BY first_channel;
~~~

Kết quả từ **các cohort ngày đã trưởng thành**:

| Kênh của lần mua đầu | Khách đủ điều kiện | Khách mua lại | Tỷ lệ |
| --- | ---: | ---: | ---: |
| App | 2 (U02, U04) | 1 (U04) | **50,00%** |
| Web | 3 (U01, U03, U09) | 1 (U01) | **33,33%** |
| **Tổng** | **5** | **2** | **40,00%** |

Tổng tỷ lệ phải tính từ **tổng tử số/tổng mẫu số** \(2/5\), không lấy trung bình cộng 50% và 33,33% thành 41,67%, bởi hai nhóm có kích thước khác nhau.

Thống nhất phân khúc theo **kênh của lần mua đầu** nếu hỏi khách đến từ kênh nào. Dùng kênh của lần mua thứ hai làm biến phân nhóm sẽ khiến khách **không mua lại** không có nhóm tương ứng, tạo bias và trả lời một câu hỏi khác.

Với phân khúc nhỏ, 0/1 và 1/2 không phải bằng chứng mạnh rằng nhóm này “kém hơn” nhóm kia. Cần báo **số khách**, khoảng bất định khi thích hợp, đánh giá độ ổn định theo các cohort và kiểm tra liệu khác biệt có đáng tin hay không trước khi hành động.

## 9. Vì sao không được đánh dấu “không mua lại” quá sớm?

Nếu tính mua lại trên tập gồm khách chưa đủ thời gian, sẽ gặp hiện tượng **right-censoring**: kết quả tương lai chưa quan sát được. Điều này khác với việc khách đã đủ 30 ngày và **thực sự không có đơn tiếp theo trong cửa sổ**.

~~~mermaid
flowchart TD
    A["Một khách có đơn đầu hợp lệ tại t0"] --> B{"Nguồn đã đủ dữ liệu đến t0 + 720 giờ?"}
    B -->|"Chưa"| C["Chưa đủ quan sát: loại khỏi tỷ lệ đã chốt"]
    B -->|"Rồi"| D{"Có đơn hợp lệ khác với t0 < t < t0 + 720 giờ?"}
    D -->|"Có"| E["repeat_30d = 1"]
    D -->|"Không"| F["repeat_30d = 0"]
    E --> G["Gộp theo cohort/phân khúc đủ điều kiện"]
    F --> G
~~~

**Bẫy lọc thiên lệch:** không nên chỉ giữ những khách chưa đủ 30 ngày **nhưng đã mua lại sớm** rồi gọi họ là thành công, đồng thời loại người cùng cohort chưa mua lại. Điều kiện đủ quan sát phải được áp dụng **không phụ thuộc vào kết quả mua lại**, không phải kiểm tra sau khi thấy kết quả.

Nếu doanh nghiệp cần ước lượng hành vi lặp lại **trước khi cohort trưởng thành**, có thể xem xét các phương pháp phân tích sống còn (survival analysis) xử lý quan sát bị kiểm duyệt, với giả định rõ ràng và kiểm tra tính phù hợp. Tuy nhiên đó là **ước lượng theo mô hình**, không thay thế tỷ lệ thực quan sát từ cohort đã đủ 30 ngày.

## 10. Dữ liệu thật: xác minh chất lượng trước khi tin vào SQL

### 10.1. Một dòng có đúng là một đơn duy nhất?

Hệ thống có thể lưu nhiều trạng thái của cùng order_id, nhiều payment attempt, retry từ webhook hoặc lịch sử sửa đơn. Nếu ROW_NUMBER chạy trên bảng event thô, một đơn có thể xuất hiện nhiều lần và bị nhầm thành đơn mua lại.

Cần chuẩn hóa về **một dòng cho mỗi đơn hợp lệ** theo quy tắc nghiệp vụ, khử bản sao thông điệp, đối soát order_id với nguồn chuẩn và xác nhận điều kiện đơn hợp lệ. Không phải mọi bản ghi có cùng customer_id và timestamp khác nhau đều đại diện cho các đơn khác nhau.

### 10.2. “Đã mua” có thể đổi ý nghĩa sau hủy/hoàn tiền

Trong ví dụ dùng status confirmed. Nếu mục tiêu thực là **mua lặp lại mang lại doanh thu**, có thể phải loại đơn hủy, hoàn tiền toàn phần hoặc kiểm tra thanh toán đã được đối soát. Khi một đơn từng confirmed rồi bị hủy, dữ liệu chỉ lưu **trạng thái hiện tại** có thể làm mất lịch sử đã xảy ra. Hãy thống nhất đo **từng được xác nhận**, **còn hiệu lực** hay **đã hoàn tất** rồi dùng bảng lịch sử phù hợp.

### 10.3. Thời gian sự kiện và độ trễ nguồn

Phân biệt placed_at/confirmed_at (thời điểm nghiệp vụ), ingested_at (thời điểm vào pipeline), as_of (thời điểm xem báo cáo) và complete_through (mốc nguồn đã xác nhận đầy đủ). Một đơn được xác nhận trước hạn 720 giờ nhưng webhook đến muộn vẫn phải được xử lý theo chính sách backfill và tái công bố.

Nếu một báo cáo chạy mỗi sáng nhưng dữ liệu cần 48 giờ mới hoàn chỉnh, **không lấy now() làm watermark**. Nên dùng mốc nguồn/partition đã hoàn thành đối soát hoặc một quy tắc dữ liệu chốt có kiểm chứng.

### 10.4. Khách mới và định danh khách

Khách có nhiều tài khoản, người dùng ẩn danh được gộp sau, hoặc tài khoản được tạo lại có thể gây đánh giá sai “lần đầu”. Nếu customer_id thay đổi theo thời gian, cần quy tắc identity stitching được phê duyệt và kiểm tra hệ quả quyền riêng tư. Mỗi quyết định gộp ID cần nhất quán giữa các kỳ để phân tích cohort không bị biến động giả.

### 10.5. Cỡ mẫu, sai lệch chọn mẫu và ảnh hưởng chiến dịch

Chỉ số mua lại 30 ngày là một **mô tả hành vi của nhóm đã quan sát đủ**, không tự chứng minh chiến dịch giữ chân đã tạo ra hành vi đó. Nếu nhóm App và Web có cơ cấu người dùng, mùa vụ hoặc ưu đãi khác nhau, chênh lệch tỷ lệ chưa chứng minh kênh gây ra sự khác biệt. Cần phân khúc, kiểm định giả thuyết hoặc thử nghiệm được thiết kế phù hợp trước khi khuyến nghị ngân sách.

## 11. SQL tối ưu và đối soát trong môi trường thực tế

Truy vấn tự chứa ở trên phù hợp để học. Với dữ liệu lớn, hãy cân nhắc:

- Xây **bảng đơn chuẩn hóa** một dòng/order_id, lọc trạng thái và thời gian nhất quán; bảo đảm không đếm payment attempt như một đơn.
- Lưu hoặc tính ổn định **first_purchase_at**, first_order_id và kênh mua đầu từ **lịch sử đủ sâu**; ghi phiên bản logic khách mới.
- Truy vấn tiếp theo có thể dùng **EXISTS** để dừng ở đơn mua lại đầu tiên, tránh nhân dòng cho khách có nhiều đơn.
- Sử dụng chỉ mục/phân vùng phù hợp với workload, ví dụ khóa customer_id và placed_at, đồng thời kiểm tra kế hoạch thực thi bằng EXPLAIN trên hệ thống thực.
- Không lọc đơn lịch sử theo khoảng cohort **trước khi** xác định đơn đầu, vì sẽ gán nhầm khách cũ thành khách mới.
- Tách pipeline **tính cờ ở cấp khách** khỏi bước tổng hợp cohort để có thể kiểm tra ai được tính vào tử/mẫu.
- Ghi **cohort_date, ready_at, as_of, complete_through, metric_version** và trạng thái đầy đủ để kết quả truy vết được.

### Những phép đối soát quan trọng

| Kiểm tra | Vì sao cần | Kỳ vọng ở dữ liệu ví dụ |
| --- | --- | --- |
| order_id duy nhất trên bảng đơn chuẩn | Chặn đếm trùng đơn do retry/trạng thái | 18 bản ghi order_id khác nhau, trong đó 17 confirmed và 1 cancelled |
| Một dòng đơn đầu/khách | Đảm bảo mẫu số theo khách | 9 khách mua hợp lệ |
| Khách đủ 720 giờ ở cấp cá nhân | Kiểm tra điều kiện quan sát | 6 khách |
| Khách thuộc **cohort ngày đã đủ 720 giờ** | Kiểm tra đối tượng của truy vấn chính | 5 khách |
| Cờ mua lại chỉ 0 hoặc 1 | Không đếm khách lặp lại nhiều lần thành nhiều khách | 2 khách có cờ 1 trong 5 khách của truy vấn chính |
| Mốc biên | Bắt lỗi < so với <= | U09 mua đúng biên 720 giờ **không** được tính |
| Đơn cancelled | Không tính một đơn không hợp lệ thành mua lại | O18 không làm U02 có cờ mua lại |
| Tính nhất quán tổng | Tổng các nhóm bằng tổng toàn bộ theo cùng phạm vi | App: 1/2, Web: 1/3, tổng: 2/5 |
| Nguồn/ingestion đã hoàn tất | Tránh gán “không mua lại” khi còn đơn chưa tới | Complete-through trong ví dụ bằng mốc báo cáo |

**Nếu truy vấn không khớp các số đối chiếu**, hãy xem định nghĩa đơn hợp lệ, dữ liệu gốc, timestamp, cửa sổ quan sát, JOIN/grain và điều kiện trưởng thành trước khi dùng kết quả để ra quyết định.

## 12. Các lỗi diễn giải thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Đưa khách mới hôm qua vào mẫu số 30 ngày | Hạ tỷ lệ mua lại giả | Chỉ dùng người/cả cohort đã đủ 720 giờ |
| Cho người mua lại sớm vào mẫu số nhưng loại người chưa mua lại trong cùng cohort | Tăng tỷ lệ giả | Áp dụng eligibility độc lập với outcome |
| Lấy đơn đầu trong kỳ lọc thay cho đơn đầu toàn lịch sử | Lẫn khách cũ vào khách mới | Tính first_purchase trên lịch sử đủ bao phủ |
| COUNT các đơn thứ hai thay vì khách mua lại | Khách mua nhiều lần bị đếm nhiều | Dùng EXISTS, một cờ per customer |
| Không kiểm tra order_id trùng | Một đơn có thể bị coi thành hai | Chuẩn hóa grain và khử retry đúng khóa |
| Đếm đúng thời điểm +720 giờ dù metric dùng biên mở | Sai trường hợp ở ranh giới | Ghi rõ điều kiện > và < |
| Xem tháng chưa trưởng thành là tháng hoàn chỉnh | So sánh cohort không đồng nhất | Lọc theo mốc kết thúc cả cohort + 720 giờ |
| Coi không thấy giao dịch là không mua lại dù pipeline trễ | Sai tử số do dữ liệu thiếu | Dùng source-complete watermark và đối soát |
| Group theo kênh của đơn thứ hai | Người không mua lại không có nhóm | Gắn phân khúc từ lần mua đầu |
| Lấy trung bình không trọng số của tỷ lệ phân khúc | Tổng tỷ lệ không khớp | Tổng số khách mua lại chia tổng khách đủ điều kiện |
| Suy chênh lệch tỷ lệ là tác động nhân quả của chiến dịch | Phân bổ ngân sách thiếu căn cứ | Kiểm soát đặc điểm nhóm, thiết kế thử nghiệm và xét độ bất định |

## 13. Bài tập thực hành

### Đề bài

Một nền tảng khác sử dụng cùng định nghĩa **720 giờ, biên trên mở**, đã xác nhận nguồn đầy đủ tới **20/12/2026 12:00 UTC+07:00**. Đây là **tình huống luyện tập độc lập**, không cộng với dữ liệu U01–U09.

| Khách | Mua đầu | Lần mua tiếp theo |
| --- | --- | --- |
| A | 19/11 09:00 | 20/11 08:00 |
| B | 19/11 13:00 | 19/12 13:00 |
| C | 19/11 16:00 | Không có |
| D | 20/11 08:00 | 21/11 10:00 |
| E | 20/11 20:00 | Không có |

Hãy tự thực hiện:

1. Đánh dấu mỗi khách **đã đủ 720 giờ ở cấp cá nhân** hay chưa.
2. Tính tỷ lệ mua lại 30 ngày nếu chỉ dùng **khách đã đủ thời gian cá nhân**.
3. Cohort **ngày 19/11** đã trưởng thành toàn bộ chưa? Cohort **ngày 20/11** đã trưởng thành toàn bộ chưa?
4. Tính tỷ lệ chỉ trên những **cohort ngày trưởng thành hoàn toàn**.
5. Giải thích vì sao hai tỷ lệ có thể khác nhau và nêu điều kiện SQL quan trọng nhất để tránh sai.

### Tự đối chiếu

- A, B, C đã đủ thời gian; D mua đầu 20/11 08:00 nên tròn 720 giờ vào **20/12 08:00** và cũng đủ; E mua đầu 20/11 20:00 nên phải tới **20/12 20:00**, chưa đủ.
- A mua lại trong cửa sổ; B mua đúng mốc +720 giờ nên **không** tính; C không mua lại; D mua lại. Tập đủ cá nhân gồm **4 khách, 2 mua lại → 2/4 = 50%**.
- Cohort ngày **19/11** trưởng thành khi bắt đầu ngày 20/11 cộng 720 giờ, tức **20/12 00:00**, nên đã đủ. Cohort ngày **20/11** chỉ trưởng thành toàn bộ khi bắt đầu ngày 21/11 cộng 720 giờ, tức **21/12 00:00**, nên chưa đủ.
- Chỉ công bố cohort ngày 19/11: A có, B không, C không → **1/3 = 33,33%**. Không công bố 0% cho ngày 20/11.
- Hai tỷ lệ dùng **mẫu số khác nhau**: 4 khách đủ cá nhân so với 3 khách thuộc cohort ngày trưởng thành. Điều kiện cốt lõi là so sánh **mốc hết cửa sổ với mốc nguồn đã đầy đủ**, và lọc toàn bộ cohort theo một chính sách nhất quán trước khi đếm outcome.

## 14. Checklist trước khi bàn giao tỷ lệ mua lại 30 ngày

- [ ] Đã định nghĩa **đơn mua hợp lệ**, đơn đầu, đơn mua lại, chính sách hủy/hoàn tiền và grain.
- [ ] Đã xác nhận **lịch sử đủ sâu** để nhận diện lần mua đầu, tránh left-censoring.
- [ ] Đã thống nhất 30 ngày là **720 giờ liên tục** hay ngày lịch, cùng quy tắc ranh giới.
- [ ] Có mốc **as_of** và **source-complete watermark** được đối soát, không giả định now() đồng nghĩa dữ liệu đủ.
- [ ] Không cho khách chưa đủ thời gian vào mẫu số của chỉ số đã chốt.
- [ ] Không giữ riêng khách mua lại sớm thuộc nhóm chưa trưởng thành.
- [ ] Đã chọn rõ **đủ theo cá nhân** hay **đủ toàn cohort** và ghi tên báo cáo tương ứng.
- [ ] Dùng **customer_id duy nhất** cho tử số/mẫu số; mỗi khách có cờ mua lại tối đa một lần.
- [ ] Đã xử lý timestamp, timezone, sự kiện đến muộn, retry và order_id trùng.
- [ ] Đã kiểm tra nhóm theo kênh/thiết bị là thuộc tính tại **lần mua đầu**, không phát sinh bias do kết quả.
- [ ] Có số khách đầu, số khách mua lại và tỷ lệ, không chỉ một phần trăm thiếu mẫu số.
- [ ] Những nhóm chưa trưởng thành hoặc không có mẫu được ghi **chưa đủ dữ liệu/không xác định**, không ghi 0%.
- [ ] Kết quả tổng bằng tỷ lệ có trọng số từ các nhóm, đối soát được với bản ghi cấp khách.
- [ ] Kết luận kinh doanh phân biệt **mô tả mua lại** với **tác động nhân quả của một can thiệp**.

**Ghi nhớ:** Chỉ số mua lại 30 ngày không đo “ai đã kịp mua lại trước lúc ta mở dashboard”, mà đo **ai mua lại trong một cửa sổ bằng nhau, với dữ liệu đã đủ để biết cả thành công lẫn không thành công**. SQL đúng phải chốt sự kiện mua hợp lệ, lần mua đầu, ranh giới 720 giờ và điều kiện trưởng thành **trước khi tính tỷ lệ**; khi đó các cohort mới có thể so sánh, kiểm định và dùng cho khuyến nghị kinh doanh một cách có căn cứ.
