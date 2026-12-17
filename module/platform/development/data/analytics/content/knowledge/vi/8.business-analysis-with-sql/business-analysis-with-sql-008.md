# Dựng phễu SQL theo đúng thứ tự sự kiện trong cửa sổ chuyển đổi

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển câu hỏi kinh doanh về hành trình người dùng thành **phễu sự kiện có thứ tự**, đơn vị đo và thời hạn chuyển đổi được xác định trước.
2. Phân biệt **sự kiện xuất hiện trong phiên** với **sự kiện xảy ra sau bước trước**, tránh tính một lượt mua sai thứ tự thành chuyển đổi hợp lệ.
3. Viết SQL PostgreSQL để tìm **lần bắt đầu phễu**, **bước tiếp theo hợp lệ** và **bước hoàn tất**, với giới hạn thời gian tính từ điểm bắt đầu.
4. Tính số lượng và tỷ lệ rơi rụng đúng mẫu số, tránh đếm trùng khi người dùng thực hiện nhiều sự kiện, nhiều phiên hoặc khi JOIN tạo ra nhiều cặp.
5. Kiểm tra các trường hợp biên như sự kiện lặp, timestamp bằng nhau, phiên kéo dài qua ngày, sự kiện đến muộn, người dùng thiếu định danh và cửa sổ chưa quan sát đủ.

Trong module **DATA_ANALYTICS**, người phân tích chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo nhằm đưa ra khuyến nghị có căn cứ. SQL thường cung cấp bảng KPI hoặc dữ liệu đầu vào cho các bước đó. Trong phần **Bài toán kinh doanh với SQL**, dựng phễu đúng không chỉ là đếm ba loại sự kiện: cần xác định **ai/đơn vị nào đang đi qua phễu**, **theo thứ tự nào** và **trong bao lâu**.

## 1. Phễu có thứ tự trả lời câu hỏi gì?

Giả sử đội sản phẩm hỏi: “Trong các phiên đã xem sản phẩm, bao nhiêu phiên thêm vào giỏ rồi mua thành công trong 30 phút?”

Định nghĩa phễu:

~~~text
S1: view_product      S2: add_to_cart        S3: purchase_success
       |                       |                       |
       +---- sau S1 ---------->+---- sau S2 ---------->+
       |
       +-- Cửa sổ tối đa 30 phút tính từ S1, áp dụng cho cả S2 và S3
~~~

Quy tắc của bài học:

- **Đơn vị quan sát:** một **session_id** hợp lệ, không phải một dòng sự kiện và không phải một user_id.
- **Điểm bắt đầu (anchor):** sự kiện **view_product đầu tiên** của phiên.
- **Thứ tự:** phải có một **add_to_cart xảy ra sau view_product** và một **purchase_success xảy ra sau add_to_cart**. Ở ví dụ này, “sau” nghĩa là timestamp **lớn hơn nghiêm ngặt**, không phải bằng nhau.
- **Cửa sổ:** cả add_to_cart và purchase_success phải xảy ra **không muộn hơn 30 phút** sau anchor đầu tiên. Mốc đúng 30 phút **được tính**.
- **Mỗi phiên được đếm tối đa một lần ở mỗi bước**, kể cả khi có nhiều lượt xem, nhiều lần thêm giỏ hoặc nhiều sự kiện mua.
- **Cohort báo cáo:** phiên có anchor lần đầu trong khoảng ngày báo cáo theo UTC, lấy cả những sự kiện bước sau nằm ngoài ngày đó nếu vẫn trong 30 phút.

Đây là một **phễu bắt buộc đi qua đủ ba bước theo thứ tự**. Nó khác với hai KPI khác:

- “Có bao nhiêu phiên chứa cả ba loại sự kiện, bất kể thứ tự?” là phép kiểm tra **sự hiện diện**.
- “Có bao nhiêu phiên có mua hàng sau xem sản phẩm, không cần thêm giỏ?” là **phễu hai bước** hoặc một chỉ số khác.

Không có cách đếm nào đúng cho mọi mục tiêu. Cần thống nhất định nghĩa nghiệp vụ trước khi viết SQL.

### 1.1. Chọn grain cho dữ liệu và KPI

| Tập dữ liệu | Một dòng đại diện cho | Khóa logic |
| --- | --- | --- |
| raw_events | Một sự kiện được ghi nhận | event_id (sau khi xử lý retry/trùng nguồn) |
| first_views | Một phiên bắt đầu phễu | session_id |
| session_funnel_30m | Một phiên có trạng thái tiến triển qua phễu | session_id |
| funnel_summary | Một hàng tóm tắt của cohort/kỳ báo cáo | report_date hoặc tổ hợp kỳ × nhóm |

Một user_id có thể có **nhiều session_id**, và một session_id có thể có **nhiều sự kiện**. Nếu muốn tỷ lệ **người dùng** chuyển đổi, phải viết lại quy tắc và mẫu số ở mức người dùng, không lấy số phiên chia cho số người.

## 2. Bộ dữ liệu mẫu: tám phiên với các tình huống biên

Các sự kiện sau là **dữ liệu giả định dành cho học tập**, xảy ra trong ngày **01/11/2026 theo UTC**. Mỗi phiên có một người dùng; phiên S08 và S01 thuộc **cùng người U01** để minh họa sự khác biệt giữa đếm phiên và đếm người. Trong ví dụ, mọi event_id là duy nhất, event_ts có múi giờ và dữ liệu đã được thu thập đầy đủ.

| Phiên | Người dùng | Trình tự sự kiện theo thời điểm UTC | Điều cần chú ý |
| --- | --- | --- | --- |
| S01 | U01 | 09:00 xem → 09:05 thêm giỏ → 09:12 mua | Hoàn tất hợp lệ. |
| S02 | U02 | 09:20 xem → 09:25 thêm giỏ | Chưa mua. |
| S03 | U03 | 10:00 xem → **10:03 mua** → 10:07 thêm giỏ | Mua xảy ra **trước** thêm giỏ, không hoàn tất phễu ba bước. |
| S04 | U04 | 10:30 xem → 10:35 thêm giỏ → **11:01 mua** | Mua ở phút 31 tính từ xem: **quá hạn**, dù chỉ cách thêm giỏ 26 phút. |
| S05 | U05 | **11:00 thêm giỏ** → 11:05 xem → 11:10 thêm giỏ → 11:15 mua | Bỏ lần thêm giỏ **trước** anchor; dùng lần sau xem. |
| S06 | U06 | 11:30 xem → 11:32 thêm giỏ → **12:00 mua** | Mua đúng phút 30: **được tính** theo quy tắc ≤ 30 phút. |
| S07 | U07 | 12:15 xem → **12:17 mua** | Có mua nhưng không có thêm giỏ: chỉ đạt bước xem. |
| S08 | U01 | 12:30 xem → 12:32 xem → 12:35 thêm giỏ → 12:40 mua | Lặp xem trong cùng phiên; anchor vẫn là **12:30**, đếm một phiên. |

### Kết quả đúng khi kiểm tra thủ công

| Phiên | Đạt bước xem S1 | Đạt bước thêm giỏ S2 | Đạt bước mua S3 | Lý do nếu không mua hợp lệ |
| --- | :---: | :---: | :---: | --- |
| S01 | Có | Có | Có | — |
| S02 | Có | Có | Không | Không có mua. |
| S03 | Có | Có | Không | Mua có trước bước thêm giỏ hợp lệ. |
| S04 | Có | Có | Không | Mua nằm ngoài cửa sổ 30 phút tính từ xem. |
| S05 | Có | Có | Có | — |
| S06 | Có | Có | Có | — |
| S07 | Có | Không | Không | Không có thêm giỏ sau xem. |
| S08 | Có | Có | Có | — |
| **Số phiên đạt** | **8** | **7** | **4** | — |

**Diễn giải quan trọng:** S03 **đã đến bước thêm giỏ** vì có add_to_cart lúc 10:07 sau view_product lúc 10:00, nhưng **không đến bước mua** vì lượt mua 10:03 không nằm sau lần thêm giỏ hợp lệ. Không tự suy luận rằng mỗi lượt mua của phiên đều phải là mua sau mọi lần thêm giỏ.

Các tỷ lệ theo **phiên**:

\[
\text{S1}\rightarrow\text{S2}=\frac{7}{8}=87{,}50\%.
\]

\[
\text{S2}\rightarrow\text{S3}=\frac{4}{7}\approx57{,}14\%.
\]

\[
\text{S1}\rightarrow\text{S3}=\frac{4}{8}=50{,}00\%.
\]

Tỷ lệ rơi giữa S1 và S2 là \(1/8=12{,}5\%\) theo mẫu số S1; giữa S2 và S3 là \(3/7\approx42{,}86\%\) theo mẫu số S2. Không cộng các **phần trăm rơi theo hai mẫu số khác nhau** để tính tỷ lệ rơi toàn phễu. Tỷ lệ không hoàn tất từ S1 tới S3 là \(1-4/8=50\%\).

## 3. Tạo dữ liệu thực hành bằng PostgreSQL

Phần còn lại dùng cú pháp **PostgreSQL**, đặc biệt là **LATERAL** và **FILTER**. Chạy các câu lệnh trong cùng một phiên PostgreSQL mới để bảng tạm và view tạm tồn tại. Với hệ quản trị khác, cần điều chỉnh cú pháp nhưng giữ nguyên quy tắc business.

~~~sql
CREATE TEMP TABLE demo_events (
    event_id    TEXT PRIMARY KEY,
    session_id  TEXT NOT NULL,
    user_id     TEXT NOT NULL,
    event_name  TEXT NOT NULL CHECK (
        event_name IN ('view_product', 'add_to_cart', 'purchase_success')
    ),
    event_ts    TIMESTAMPTZ NOT NULL
);

INSERT INTO demo_events
    (event_id, session_id, user_id, event_name, event_ts)
VALUES
    ('E01', 'S01', 'U01', 'view_product',     '2026-11-01 09:00:00+00'),
    ('E02', 'S01', 'U01', 'add_to_cart',      '2026-11-01 09:05:00+00'),
    ('E03', 'S01', 'U01', 'purchase_success', '2026-11-01 09:12:00+00'),

    ('E04', 'S02', 'U02', 'view_product',     '2026-11-01 09:20:00+00'),
    ('E05', 'S02', 'U02', 'add_to_cart',      '2026-11-01 09:25:00+00'),

    ('E06', 'S03', 'U03', 'view_product',     '2026-11-01 10:00:00+00'),
    ('E07', 'S03', 'U03', 'purchase_success', '2026-11-01 10:03:00+00'),
    ('E08', 'S03', 'U03', 'add_to_cart',      '2026-11-01 10:07:00+00'),

    ('E09', 'S04', 'U04', 'view_product',     '2026-11-01 10:30:00+00'),
    ('E10', 'S04', 'U04', 'add_to_cart',      '2026-11-01 10:35:00+00'),
    ('E11', 'S04', 'U04', 'purchase_success', '2026-11-01 11:01:00+00'),

    ('E12', 'S05', 'U05', 'add_to_cart',      '2026-11-01 11:00:00+00'),
    ('E13', 'S05', 'U05', 'view_product',     '2026-11-01 11:05:00+00'),
    ('E14', 'S05', 'U05', 'add_to_cart',      '2026-11-01 11:10:00+00'),
    ('E15', 'S05', 'U05', 'purchase_success', '2026-11-01 11:15:00+00'),

    ('E16', 'S06', 'U06', 'view_product',     '2026-11-01 11:30:00+00'),
    ('E17', 'S06', 'U06', 'add_to_cart',      '2026-11-01 11:32:00+00'),
    ('E18', 'S06', 'U06', 'purchase_success', '2026-11-01 12:00:00+00'),

    ('E19', 'S07', 'U07', 'view_product',     '2026-11-01 12:15:00+00'),
    ('E20', 'S07', 'U07', 'purchase_success', '2026-11-01 12:17:00+00'),

    ('E21', 'S08', 'U01', 'view_product',     '2026-11-01 12:30:00+00'),
    ('E22', 'S08', 'U01', 'view_product',     '2026-11-01 12:32:00+00'),
    ('E23', 'S08', 'U01', 'add_to_cart',      '2026-11-01 12:35:00+00'),
    ('E24', 'S08', 'U01', 'purchase_success', '2026-11-01 12:40:00+00');

-- Có 24 dòng sự kiện, 8 phiên và 7 người dùng phân biệt.
SELECT
    COUNT(*) AS event_rows,
    COUNT(DISTINCT session_id) AS sessions,
    COUNT(DISTINCT user_id) AS users
FROM demo_events;
~~~

**Kết quả kỳ vọng:** event_rows = 24; sessions = 8; users = 7.

Tập dữ liệu có 24 bản ghi sự kiện, nhưng các bảng KPI sẽ đếm theo **session_id**, không theo **COUNT(*) của raw_events**. Một lượt view lặp như E22 vẫn là một sự kiện hợp lệ, nhưng không tạo thêm một “cơ hội phễu” nếu định nghĩa là **một cơ hội trên một phiên**.

## 4. Thiết kế truy vấn đúng thứ tự và đúng cửa sổ

### 4.1. Bước đầu tiên: cố định anchor của từng phiên

Để chọn view_product đầu tiên của mỗi phiên, dùng **ROW_NUMBER**. Không nên lọc một ngày trong dữ liệu **trước** khi xác định view đầu tiên nếu mục tiêu là lấy phiên có **lần xem đầu tiên từ trước tới nay** thuộc ngày báo cáo: phiên đã xem hôm trước rồi xem lại hôm nay sẽ bị gán anchor mới sai.

~~~sql
WITH ranked_views AS (
    SELECT
        session_id,
        user_id,
        event_id,
        event_ts AS view_at,
        ROW_NUMBER() OVER (
            PARTITION BY session_id
            ORDER BY event_ts ASC, event_id ASC
        ) AS rn
    FROM demo_events
    WHERE event_name = 'view_product'
)
SELECT session_id, user_id, view_at
FROM ranked_views
WHERE rn = 1
  AND view_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND view_at <  TIMESTAMPTZ '2026-11-02 00:00:00+00'
ORDER BY session_id;
~~~

Ở ví dụ có **8 anchor**, trong đó S08 lấy **12:30** chứ không lấy **12:32**. event_id được dùng để có thứ tự xác định giữa **hai view** nếu chúng có cùng timestamp; **event_id không được dùng để suy đoán thứ tự thời gian giữa các loại sự kiện** khi timestamp trùng.

**Lưu ý vận hành:** muốn chọn “view đầu tiên của phiên” thì dữ liệu đưa vào bước xếp hạng phải bao phủ **toàn bộ phần lịch sử liên quan của phiên**. Một pipeline chỉ đọc các sự kiện bắt đầu lúc 00:00 của ngày báo cáo có thể không biết phiên đã có view trước nửa đêm. Có thể thay bằng session_start đã được định nghĩa và lưu riêng nếu sản phẩm có nguồn phù hợp.

### 4.2. Bước tiếp theo: lấy add_to_cart đầu tiên *sau* anchor

Ta cần điều kiện:

\[
t_{\mathrm{view}}<t_{\mathrm{cart}}
\leq t_{\mathrm{view}}+30\text{ phút}.
\]

Không chỉ lấy **MIN(event_ts)** của mọi add_to_cart thuộc phiên, vì S05 có một lần thêm giỏ lúc 11:00 **trước** anchor view 11:05. Phải lọc theo anchor trước rồi mới chọn thời gian nhỏ nhất hợp lệ.

Trong PostgreSQL, **LEFT JOIN LATERAL** cho phép truy vấn bên phải tham chiếu trực tiếp tới phiên ở bên trái. Lấy **một dòng hợp lệ sớm nhất** bằng ORDER BY và LIMIT 1, đồng thời giữ phiên nếu không có bước tiếp theo.

### 4.3. Bước hoàn tất: lấy purchase_success đầu tiên *sau* cart hợp lệ

Với quy tắc của bài:

\[
t_{\mathrm{view}}<t_{\mathrm{cart}}
<t_{\mathrm{purchase}}
\leq t_{\mathrm{view}}+30\text{ phút}.
\]

Điều kiện cuối được neo ở **t_view**, **không phải** t_cart. Vì vậy lượt mua S04 lúc 11:01 bị loại: thời hạn là **11:00**, tính từ view lúc 10:30. S06 mua đúng **12:00** khi xem lúc 11:30 nên được tính.

### 4.4. Truy vấn phễu hoàn chỉnh

Đoạn SQL sau tạo một **TEMP VIEW** để dùng chung cho kiểm tra chi tiết và tổng hợp. View trả đúng **một dòng trên một session_id có anchor thuộc cohort ngày 01/11** trong tập dữ liệu mẫu.

~~~sql
CREATE TEMP VIEW session_funnel_30m AS
WITH ranked_views AS (
    SELECT
        session_id,
        user_id,
        event_id,
        event_ts AS view_at,
        ROW_NUMBER() OVER (
            PARTITION BY session_id
            ORDER BY event_ts ASC, event_id ASC
        ) AS rn
    FROM demo_events
    WHERE event_name = 'view_product'
),
first_views AS (
    SELECT session_id, user_id, view_at
    FROM ranked_views
    WHERE rn = 1
      AND view_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
      AND view_at <  TIMESTAMPTZ '2026-11-02 00:00:00+00'
)
SELECT
    v.session_id,
    v.user_id,
    v.view_at,
    c.cart_at,
    p.purchase_at
FROM first_views AS v
LEFT JOIN LATERAL (
    SELECT e.event_ts AS cart_at
    FROM demo_events AS e
    WHERE e.session_id = v.session_id
      AND e.event_name = 'add_to_cart'
      AND e.event_ts > v.view_at
      AND e.event_ts <= v.view_at + INTERVAL '30 minutes'
    ORDER BY e.event_ts, e.event_id
    LIMIT 1
) AS c ON TRUE
LEFT JOIN LATERAL (
    SELECT e.event_ts AS purchase_at
    FROM demo_events AS e
    WHERE e.session_id = v.session_id
      AND e.event_name = 'purchase_success'
      AND c.cart_at IS NOT NULL
      AND e.event_ts > c.cart_at
      AND e.event_ts <= v.view_at + INTERVAL '30 minutes'
    ORDER BY e.event_ts, e.event_id
    LIMIT 1
) AS p ON TRUE;

-- Kiểm tra từng phiên, một dòng trên một phiên.
SELECT
    session_id,
    user_id,
    (cart_at IS NOT NULL) AS reached_cart,
    (purchase_at IS NOT NULL) AS reached_purchase,
    view_at,
    cart_at,
    purchase_at
FROM session_funnel_30m
ORDER BY session_id;
~~~

**Cách đọc:** LEFT JOIN LATERAL giữ S07 dù không có cart; cart_at của S07 sẽ là null. Ở phép LATERAL thứ hai, nếu cart_at null thì không có purchase hợp lệ, ngay cả khi phiên có sự kiện purchase_success. Mỗi nhánh dùng **ORDER BY ... LIMIT 1** nên có nhiều sự kiện khớp cũng không nhân dòng của phiên.

S03 có cart_at = 10:07 nhưng purchase_at = null. S04 có cart_at = 10:35 nhưng purchase_at = null. S05 có cart_at = 11:10, không phải 11:00. S08 vẫn có view_at = 12:30.

**Điều kiện định danh của ví dụ:** một session_id thuộc đúng một user_id. Nếu dữ liệu thực tế có nhiều user_id trên cùng session_id do đổi tài khoản, thiết bị hoặc lỗi tracking, không được mặc định dùng user_id của view đầu tiên mà không ghi rõ chính sách xác định phiên/người dùng.

## 5. Tổng hợp số phiên và tỷ lệ chuyển đổi

Vì session_funnel_30m có một dòng trên mỗi phiên trong cohort và những phiên đã qua bước tiếp theo có timestamp khác null, ta có thể tính:

~~~sql
WITH counts AS (
    SELECT
        COUNT(*) AS view_sessions,
        COUNT(cart_at) AS cart_sessions,
        COUNT(purchase_at) AS purchased_sessions
    FROM session_funnel_30m
)
SELECT
    view_sessions,
    cart_sessions,
    purchased_sessions,
    ROUND(
        100.0 * cart_sessions / NULLIF(view_sessions, 0), 2
    ) AS view_to_cart_pct,
    ROUND(
        100.0 * purchased_sessions / NULLIF(cart_sessions, 0), 2
    ) AS cart_to_purchase_pct,
    ROUND(
        100.0 * purchased_sessions / NULLIF(view_sessions, 0), 2
    ) AS end_to_end_pct
FROM counts;
~~~

Kết quả mong đợi:

| view_sessions | cart_sessions | purchased_sessions | view_to_cart_pct | cart_to_purchase_pct | end_to_end_pct |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **8** | **7** | **4** | **87,50%** | **57,14%** | **50,00%** |

**NULLIF(mẫu số, 0)** làm kết quả tỷ lệ trở thành null nếu mẫu số bằng 0, thay vì chia cho 0. Null ở đây nghĩa là **không xác định do không có cơ hội đo phù hợp**, không nên mặc định thay thành 0%.

### 5.1. Đếm rơi rụng ở đúng cấp

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE cart_at IS NULL
    ) AS dropped_before_cart,
    COUNT(*) FILTER (
        WHERE cart_at IS NOT NULL AND purchase_at IS NULL
    ) AS dropped_after_cart,
    COUNT(*) FILTER (
        WHERE purchase_at IS NOT NULL
    ) AS completed
FROM session_funnel_30m;
~~~

Trong bộ mẫu, kết quả là **1 phiên dừng trước cart**, **3 phiên có cart nhưng không có purchase hợp lệ**, **4 phiên hoàn tất**. Tổng \(1+3+4=8\), vì ba nhóm này **loại trừ nhau và phủ toàn bộ cohort**.

Không diễn giải “dropped_after_cart” là những người hoàn toàn không mua: S03 **đã có mua nhưng sai thứ tự**, còn S04 **mua sau cửa sổ**. Chỉ số trả lời cụ thể “không đạt điều kiện mua hợp lệ trong phễu đã định”.

### 5.2. Đếm người dùng khác với đếm phiên

Trong dữ liệu mẫu, U01 có hai phiên S01 và S08, đều hoàn tất. Vì vậy **4 phiên mua hợp lệ** chỉ thuộc **3 người dùng**: U01, U05 và U06.

~~~sql
SELECT
    COUNT(DISTINCT user_id) AS users_with_view_session,
    COUNT(DISTINCT user_id) FILTER (
        WHERE purchase_at IS NOT NULL
    ) AS users_with_completed_session
FROM session_funnel_30m;
~~~

Kết quả: **7 người dùng có phiên vào phễu**, **3 người dùng có ít nhất một phiên hoàn tất**. Tỷ lệ ở cấp **người dùng** là \(3/7\approx42{,}86\%\), khác tỷ lệ cấp **phiên** \(4/8=50\%\).

Đây là cách đổi đơn vị đo trên **tập phiên đã được xác minh**. Nếu định nghĩa phễu người dùng thực sự cho phép các bước xảy ra qua **nhiều phiên**, phải thiết kế lại anchor và liên kết sự kiện theo user_id hoặc một thực thể được thống nhất, không thể chỉ thay COUNT(*) bằng COUNT(DISTINCT user_id) sau khi đã xây dựng phễu riêng cho từng phiên.

## 6. Những cách viết SQL dễ cho kết quả sai

### 6.1. Đếm các sự kiện có mặt nhưng bỏ qua thứ tự

~~~sql
-- Chỉ cho biết mỗi loại sự kiện có xuất hiện trong phiên hay không.
-- KHÔNG xác nhận trình tự phễu và cửa sổ 30 phút.
SELECT
    session_id,
    BOOL_OR(event_name = 'view_product') AS has_view,
    BOOL_OR(event_name = 'add_to_cart') AS has_cart,
    BOOL_OR(event_name = 'purchase_success') AS has_purchase
FROM demo_events
GROUP BY session_id;
~~~

Với truy vấn này, S03 và S04 đều có đủ ba loại sự kiện, nên nếu coi ba cờ true là “hoàn tất phễu”, cả hai sẽ bị tính sai. S05 cũng có add_to_cart trước view; chỉ khi chọn lần add **sau view** mới xác nhận được trình tự hợp lệ.

### 6.2. Lấy MIN thời gian từng loại sự kiện một cách độc lập

~~~sql
-- Không dùng làm phễu ba bước đúng thứ tự.
SELECT
    session_id,
    MIN(event_ts) FILTER (
        WHERE event_name = 'view_product'
    ) AS first_view,
    MIN(event_ts) FILTER (
        WHERE event_name = 'add_to_cart'
    ) AS first_cart_anytime,
    MIN(event_ts) FILTER (
        WHERE event_name = 'purchase_success'
    ) AS first_purchase_anytime
FROM demo_events
GROUP BY session_id;
~~~

Kết quả dễ đánh lừa:

- S05 có **first_cart_anytime = 11:00** trước first_view = 11:05. Nếu dùng nó làm bước hai, nhà phân tích có thể **loại nhầm** một phiên thực sự hoàn tất vì vẫn còn add hợp lệ lúc 11:10.
- S03 có **first_purchase_anytime = 10:03** trước first_cart_anytime = 10:07. Ba timestamp hiện diện nhưng **không tạo đường đi hợp lệ**.
- S04 có purchase cách add 26 phút nhưng cách view 31 phút. Dùng cửa sổ tính lại từ mỗi bước sẽ **nới dài phễu** ngoài hợp đồng.

Giải pháp là **tìm từng bước có điều kiện từ bước đã xác định trước**, và luôn so sánh với cùng một mốc anchor nếu cửa sổ được định nghĩa từ anchor.

### 6.3. JOIN sự kiện một–nhiều rồi COUNT(*) trực tiếp

Khi một phiên có nhiều view, nhiều add hoặc nhiều purchase, JOIN ba tập sự kiện theo session_id có thể tạo **tích số tổ hợp**. S08 có hai view, một add, một purchase: ít nhất hai dòng ghép nếu không rút về một view anchor trước. Đếm COUNT(*) sẽ thành **số tổ hợp sự kiện**, không phải số phiên.

~~~sql
-- Minh họa nguy cơ fanout, không dùng để tính số phiên chuyển đổi:
SELECT
    v.session_id,
    COUNT(*) AS joined_event_combinations
FROM demo_events AS v
JOIN demo_events AS a
    ON a.session_id = v.session_id
   AND a.event_name = 'add_to_cart'
JOIN demo_events AS p
    ON p.session_id = v.session_id
   AND p.event_name = 'purchase_success'
WHERE v.event_name = 'view_product'
GROUP BY v.session_id;
~~~

Ngoài ra, truy vấn này không kiểm tra thời gian hoặc trình tự. **COUNT(DISTINCT session_id)** có thể sửa **một phép đếm phiên**, nhưng không tự giải quyết chọn sai thứ tự hay tính sai tiền từ các dòng bị nhân bản.

### 6.4. Đưa điều kiện bước sau vào WHERE của LEFT JOIN

Trong truy vấn phễu, cần **giữ cả phiên chưa đạt bước tiếp theo** để có mẫu số và số rơi. Viết điều kiện bắt buộc c.cart_at khác null ở WHERE của truy vấn cuối sẽ loại tất cả phiên dừng trước cart, biến bảng cohort thành tập người đã đạt bước hai. Khi đó COUNT(*) không còn đếm toàn bộ phiên bắt đầu phễu.

Nếu cần lọc tập người chuyển đổi, hãy làm **sau khi đã dựng bảng trạng thái phễu** và lưu bảng cohort đầy đủ để tính các mẫu số gốc.

### 6.5. Nhầm cửa sổ theo từng bước với cửa sổ từ anchor

Hai định nghĩa dưới đây khác nhau:

| Định nghĩa | Điều kiện cuối | S04 có đạt không? |
| --- | --- | --- |
| **Cửa sổ 30 phút từ view đầu tiên** | purchase_at ≤ view_at + 30 phút | **Không**, vì mua ở phút 31. |
| **Mỗi chặng tối đa 30 phút** | cart_at ≤ view_at + 30; purchase_at ≤ cart_at + 30 | **Có** ở ví dụ, vì chặng view→cart 5 phút và cart→mua 26 phút. |

Bài này sử dụng **định nghĩa thứ nhất**. Cần ghi rõ loại cửa sổ trong báo cáo, không được đổi giữa chừng khi thấy tỷ lệ chuyển đổi thấp.

## 7. Trường hợp biên trong dữ liệu sản xuất

### 7.1. Timestamp bằng nhau và thứ tự thực sự của sự kiện

Bài học dùng **event_ts > thời điểm bước trước**. Nếu view và cart cùng timestamp đến giây, ta **không tự suy ra** cart xảy ra sau chỉ vì event_id có thứ tự chữ cái lớn hơn.

Nếu nguồn cung cấp **event_sequence** có ý nghĩa thứ tự và ổn định trong cùng phiên, có thể định nghĩa thứ tự theo cặp **(event_ts, event_sequence)**, hoặc quy tắc thứ tự đáng tin khác. Khi đó cần sửa điều kiện SQL theo **định nghĩa trình tự mới** và kiểm tra các lần trùng timestamp.

Ngược lại, nếu timestamp bị làm tròn và không có sequence đáng tin, cần ghi rõ **không xác định thứ tự ở độ phân giải hiện có**. Tùy rủi ro quyết định, nhóm có thể loại khỏi suy luận xác nhận, phân loại riêng hoặc dùng một định nghĩa có xử lý tie được phê duyệt. Không biến thứ tự kỹ thuật tùy ý thành bằng chứng hành vi.

### 7.2. Một phiên có nhiều vòng thêm giỏ và mua

Trong định nghĩa một cơ hội trên một phiên, lấy **cart hợp lệ sớm nhất** và **purchase hợp lệ sớm nhất sau cart** là đủ để xác định phiên **có đường đi ba bước hay không**. Nếu phiên có ba lần add sau view và một purchase sau một trong các lần add, purchase đó cũng sẽ nằm sau lần add hợp lệ sớm nhất.

Nhưng nếu câu hỏi là “mua đúng **sản phẩm đã thêm vào giỏ**” hoặc “checkout của **giỏ hàng cụ thể**”, cần giữ và nối theo **product_id, cart_id, checkout_id hoặc order_id**. Chỉ cùng session_id và đúng thứ tự thời gian **không chứng minh quan hệ nhân quả hoặc liên hệ nghiệp vụ** giữa hai sự kiện.

Đối với nhiều đơn thành công trong cùng phiên, phễu **theo phiên** vẫn đếm một lần. Muốn số đơn hoặc doanh thu, phải chuyển sang bảng **một dòng trên mỗi order_id** và quy tắc gán đơn cho một lượt phễu, tránh nhân tiền khi JOIN với nhiều sự kiện.

### 7.3. Retry, sự kiện trùng và sự kiện thiếu

Sự kiện có thể được gửi lại do mạng chậm, client retry hoặc pipeline chạy backfill. Cần phân biệt:

- **Hai bản ghi trùng cùng source_event_id** do nạp lại: cần khử trùng theo khóa nguồn, chọn bản hợp lệ và giữ log.
- **Hai hành động thực sự khác nhau trong cùng phiên**: có thể là hai event_id khác nhau và cần giữ, dù event_name giống nhau.
- **Một bước bị mất tracking**: người dùng có thể đã thêm giỏ nhưng không có sự kiện. Theo định nghĩa đo lường, phiên đó chưa có **bằng chứng** đạt bước hai; không thể coi tỷ lệ quan sát là tỷ lệ hành vi thật nếu mất dữ liệu có hệ thống.

Các biểu đồ có thể bị méo nếu một phiên bản ứng dụng không gửi add_to_cart, trong khi các phiên bản khác gửi đầy đủ. Nên theo dõi tỷ lệ thiếu, số sự kiện và thay đổi định nghĩa tracking theo **app_version, thiết bị, nguồn truy cập và thời gian**.

### 7.4. Event time khác ingest time

**event_ts** nên phản ánh thời gian hành vi (theo nguồn đã được xác thực). **ingested_at** phản ánh thời gian kho nhận được sự kiện. Một purchase xảy ra 09:12 nhưng chỉ được ingest 10:00 vẫn thuộc cửa sổ 30 phút tính từ view 09:00 **theo event time**, nếu còn hợp lệ và đã có dữ liệu khi tính báo cáo.

Nếu dùng **ingested_at để sắp xếp hành vi**, một purchase đến muộn có thể bị đặt sau những sự kiện xảy ra thực tế về sau, khiến thứ tự phễu sai. Ngược lại, nếu báo cáo cần tái tạo **những gì đã biết tại thời điểm T**, cần áp **điều kiện dữ liệu có sẵn trước T** như một ràng buộc riêng, không thay event_ts bằng ingested_at.

### 7.5. Chưa quan sát đủ cửa sổ chuyển đổi

Với cohort gồm các phiên có anchor trong ngày 01/11/2026 UTC:

- Một phiên xem lúc **23:59** có thể mua hợp lệ đến **00:29 ngày 02/11**.
- Nếu báo cáo chốt ngay 00:00 ngày 02/11, phiên đó chưa có đủ 30 phút quan sát, nên dễ bị gắn sai là “không chuyển đổi”.
- Nếu pipeline cho phép sự kiện đến muộn thêm **10 phút** sau khi xảy ra, để chốt toàn cohort cần thời gian ít nhất đến **00:39 ngày 02/11**, và còn phải xem watermark/chất lượng thực tế có bảo đảm đầy đủ hay không.

Không nên chỉ lọc **mọi sự kiện** theo ngày 01/11; lọc **anchor** trong ngày là một việc, còn thu thập sự kiện sau anchor đủ 30 phút có thể vượt sang ngày khác là việc khác.

Trong báo cáo chưa hoàn tất cửa sổ, có thể gắn **pending observation** cho phiên chưa đủ thời gian theo dõi hoặc dùng phương pháp thống kê phù hợp với kiểm duyệt thời gian; không mặc định chúng là rơi rụng cuối cùng.

### 7.6. Session có chất lượng định danh kém

Nếu session_id bị tái sử dụng, user_id thay đổi giữa các bản ghi trong cùng session, hoặc nhiều thiết bị bị gộp nhầm một phiên, phễu có thể ghép các hành động không thuộc cùng hành trình. Kiểm tra:

~~~sql
-- Trong dữ liệu mẫu, truy vấn không trả dòng nào.
SELECT
    session_id,
    COUNT(DISTINCT user_id) AS distinct_users
FROM demo_events
GROUP BY session_id
HAVING COUNT(DISTINCT user_id) <> 1;

-- Bảng phễu cuối kỳ vọng một dòng trên session_id.
SELECT session_id, COUNT(*) AS rows_per_session
FROM session_funnel_30m
GROUP BY session_id
HAVING COUNT(*) <> 1;
~~~

Trong hệ thống thật còn cần kiểm tra **user_id/session_id null**, sự kiện không có timestamp, trùng event_id, session vượt thời lượng bất thường và độ phủ sự kiện từ nguồn; dữ liệu mẫu chỉ minh họa một số tình huống.

## 8. Các phép đối soát trước khi đưa phễu lên dashboard

Trước khi tin tỷ lệ, có thể kiểm tra các bất biến logic:

1. **Một phiên một dòng:** số dòng bảng phễu bằng số session_id duy nhất trong cohort.
2. **Tính lồng nhau:** bước ba không thể nhiều hơn bước hai, bước hai không thể nhiều hơn bước một.
3. **Đúng trình tự:** cart_at lớn hơn view_at; purchase_at lớn hơn cart_at.
4. **Đúng cửa sổ:** cả cart_at và purchase_at không vượt quá view_at + 30 phút.
5. **Đủ dữ liệu:** kỳ báo cáo đã qua hạn quan sát + độ trễ dữ liệu, có kiểm tra source event completeness.
6. **Định nghĩa nhất quán:** mọi phân khúc dùng cùng logic, mẫu số, múi giờ và phiên bản sự kiện.

SQL giúp phát hiện trường hợp vi phạm thứ tự hoặc cửa sổ:

~~~sql
SELECT
    session_id,
    view_at,
    cart_at,
    purchase_at
FROM session_funnel_30m
WHERE
    (cart_at IS NOT NULL AND (
        cart_at <= view_at
        OR cart_at > view_at + INTERVAL '30 minutes'
    ))
    OR
    (purchase_at IS NOT NULL AND (
        cart_at IS NULL
        OR purchase_at <= cart_at
        OR purchase_at > view_at + INTERVAL '30 minutes'
    ));
~~~

Trong dữ liệu mẫu, câu truy vấn phải **không trả dòng nào**. Nó kiểm tra kết quả đã dựng, không thay thế kiểm tra chất lượng đầu vào. Nếu timestamp đã sai ngay ở nguồn hoặc sự kiện bị mất, các bất biến vẫn có thể qua mà KPI chưa phản ánh đủ hành vi thực tế.

### 8.1. Phân đoạn theo thiết bị hoặc nguồn truy cập

Muốn báo tỷ lệ theo **device, acquisition_channel hay experiment_variant**, cần gắn các thuộc tính đó vào **một dòng trên mỗi phiên tại thời điểm anchor** hoặc theo quy tắc hợp lệ đã định. Nếu JOIN bảng sự kiện thuộc tính có nhiều dòng trên một session_id, sẽ làm nhân lại các phiên.

Ví dụ phễu đã hoàn tất có một dòng/session_id và bảng session_attributes cũng có đúng một dòng/session_id. Khi ấy JOIN N:1 rồi GROUP BY phân khúc có thể giữ đúng mẫu số. Nếu một phiên có nhiều kênh, cần chọn quy tắc gán kênh trước khi phân tích; không thể cộng tỷ lệ các nhóm chồng lắp để có tỷ lệ tổng.

### 8.2. Phễu mô tả không tự giải thích nguyên nhân

Nếu tỷ lệ từ cart sang purchase thấp, bản thân bảng phễu **không chứng minh** nguyên nhân do giá, hiệu năng thanh toán, hành vi thiết bị hay chất lượng khách hàng. Có thể tiếp tục:

- Khám phá theo thiết bị, phiên bản ứng dụng, nguồn truy cập, vị trí lỗi và thời gian tải.
- Kiểm tra chất lượng tracking và độ trễ giữa các nhóm.
- Hình thành giả thuyết có khả năng bác bỏ và kiểm định trên dữ liệu/thiết kế phù hợp, ví dụ thử nghiệm A/B với KPI và cửa sổ chốt trước.

Nếu thử nghiệm ngẫu nhiên hóa theo **người dùng**, không được mặc định **mỗi phiên độc lập** khi tính sai số chuẩn. Cần phân tích theo đơn vị ngẫu nhiên hóa hoặc sử dụng phương pháp suy luận phù hợp với cụm người dùng.

## 9. Checklist thiết kế phễu SQL

| Câu hỏi kiểm tra | Quy tắc cần ghi trước khi chạy SQL |
| --- | --- |
| **Đơn vị là gì?** | User, session, order, checkout hay lần thử? |
| **Bước bắt đầu?** | Sự kiện nào là anchor; lấy lần đầu hay mỗi lần thử hợp lệ? |
| **Thứ tự?** | Bắt buộc các bước xuất hiện theo trình tự nào; xử lý timestamp bằng nhau ra sao? |
| **Cửa sổ?** | Tính từ anchor hay từ mỗi chặng, biên đầu/cuối có bao gồm không? |
| **Tính một lần hay nhiều lần?** | Có cho phép nhiều lượt hoàn tất trên một đơn vị không, khóa nào tránh trùng? |
| **Liên kết sự kiện?** | Chỉ cùng session, hay phải cùng giỏ, sản phẩm hoặc order_id? |
| **Cohort?** | Chọn theo ngày bắt đầu hay ngày kết thúc, múi giờ và cách chốt kỳ? |
| **Tính sẵn sàng dữ liệu?** | Event time, ingest time, watermark và late arrivals đã được xét chưa? |
| **Mẫu số?** | Chuyển đổi từng bước chia cho số đạt bước trước; end-to-end chia cho số bắt đầu. |
| **Kiểm chứng?** | Đối soát một dòng/đơn vị, tính lồng nhau, các ca biên và dữ liệu nguồn. |

Tài liệu hóa các quyết định này giúp người khác tái lập cùng KPI bằng Python, R hoặc một công cụ dashboard khác mà không vô tình thay đổi câu hỏi kinh doanh.

## 10. Bài tập thực hành

### Bài A — Tính phễu từ dữ liệu mẫu

Sử dụng **24 sự kiện trong tám phiên** của mục 2–3, với cửa sổ 30 phút neo tại lần view đầu tiên:

1. Tìm những phiên đạt bước thêm giỏ, những phiên đạt bước mua và những phiên dừng ở từng bước.
2. Tính ba tỷ lệ: xem→giỏ, giỏ→mua, xem→mua.
3. Giải thích vì sao S03 và S04 không được coi là hoàn tất, trong khi S05 và S06 được coi là hoàn tất.
4. Tính tỷ lệ người dùng có **ít nhất một phiên** hoàn tất và giải thích tại sao khác tỷ lệ phiên hoàn tất.

### Bài B — Cửa sổ khác và sự kiện lặp

Một sản phẩm khác dùng phễu **view → add → purchase** trong **20 phút tính từ view đầu tiên** của mỗi phiên, với thứ tự timestamp nghiêm ngặt. Đây là **tình huống riêng**, không gộp với bộ mẫu ở mục 2.

| Phiên | Chuỗi sự kiện trong cùng ngày | Ghi chú |
| --- | --- | --- |
| T01 | 08:00 view; 08:10 add; 08:20 purchase | Purchase đúng biên 20 phút. |
| T02 | 09:00 view; 09:03 purchase; 09:05 add; 09:10 view; 09:25 purchase | Purchase đầu sai thứ tự; purchase sau vượt 20 phút từ **view đầu**. |
| T03 | 10:00 view; 10:02 add; 10:03 purchase | Đường đi hợp lệ. |
| T04 | 10:30 view; 10:35 purchase | Thiếu bước add. |

Hãy xác định số phiên của mỗi bước và ba tỷ lệ chuyển đổi. Nếu T02 có một view lặp lúc 09:10, có nên âm thầm đổi anchor sang 09:10 để tính purchase lúc 09:25 không? Vì sao?

### Bài C — Phát hiện sai trong truy vấn

Một đồng nghiệp tính:

~~~sql
SELECT session_id,
       MIN(event_ts) FILTER (WHERE event_name = 'view_product') AS v,
       MIN(event_ts) FILTER (WHERE event_name = 'add_to_cart') AS a,
       MIN(event_ts) FILTER (WHERE event_name = 'purchase_success') AS p
FROM demo_events
GROUP BY session_id;
~~~

Họ tiếp tục đếm mọi dòng có v, a, p khác null là phiên hoàn tất. Hãy:

1. Chỉ ra **ít nhất ba** lý do kết quả có thể sai.
2. Đề xuất điều kiện thời gian để chọn add và purchase đúng thứ tự.
3. Cho biết nên dùng COUNT(*) hay COUNT(DISTINCT user_id) nếu KPI được định nghĩa là “phần trăm người có ít nhất một phiên hoàn tất”.

### Bài D — Dữ liệu đến muộn

Đội vận hành chốt báo cáo cohort ngày 01/11 lúc **00:00 ngày 02/11 UTC**, trong khi cửa sổ chuyển đổi là 30 phút và nguồn có thể đến muộn 10 phút. Giải thích:

1. Vì sao thời điểm chốt đó chưa an toàn cho toàn cohort?
2. Cần theo dõi **event_ts** và **ingested_at** với vai trò khác nhau như thế nào?
3. Nêu một cách báo cáo các phiên còn **chưa đủ thời gian quan sát** mà không coi chúng là đã rơi cuối cùng.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài A:** S1 gồm **8 phiên**; S2 gồm **S01, S02, S03, S04, S05, S06, S08** = **7**; S3 gồm **S01, S05, S06, S08** = **4**. S07 dừng trước giỏ; S02, S03, S04 dừng sau giỏ theo định nghĩa. Các tỷ lệ là **7/8 = 87,50%**, **4/7 ≈ 57,14%**, **4/8 = 50%**. S03 mua trước add, S04 mua sau phút 30 từ view, S05 có lần add hợp lệ sau view, S06 mua đúng biên 30 phút. Trong bảy người dùng, U01, U05, U06 có phiên hoàn tất: **3/7 ≈ 42,86%**.

**Bài B:** T01, T02, T03, T04 đều có view: **4 phiên**. T01, T02, T03 có add hợp lệ: **3 phiên**. T01 và T03 có purchase đúng thứ tự trong 20 phút: **2 phiên**. Các tỷ lệ lần lượt là **3/4 = 75%**, **2/3 ≈ 66,67%**, **2/4 = 50%**. Không được tự dời anchor T02 từ 09:00 sang 09:10 vì hợp đồng xác định **view đầu tiên**, trừ khi định nghĩa rõ mỗi lượt view mới mở một cơ hội/phễu mới và thiết kế lại đơn vị đếm.

**Bài C:** MIN của từng loại được tính độc lập, không áp thứ tự; S05 có add trước anchor, S03 có purchase trước add; S04 có purchase ngoài cửa sổ. Điều kiện đúng là **view_at < cart_at ≤ view_at + window** rồi **cart_at < purchase_at ≤ view_at + window**. Nếu KPI theo người, có thể đếm **COUNT(DISTINCT user_id)** trong tập người có ít nhất một phiên đạt S3 và chia cho **COUNT(DISTINCT user_id)** của toàn bộ tập người có phiên vào S1; không lấy số phiên chia số người.

**Bài D:** Phiên bắt đầu lúc 23:59 ngày 01 có thể mua hợp lệ lúc 00:29 ngày 02; sự kiện đó có thể chỉ đến kho lúc 00:39. Chốt lúc 00:00 sẽ đánh dấu rơi nhầm. Dùng **event_ts** để kiểm tra thứ tự/cửa sổ hành vi, **ingested_at** để đánh giá thời điểm dữ liệu đã sẵn sàng, kết hợp watermark/cam kết độ trễ. Có thể tạm gắn trạng thái **pending** cho phiên chưa đủ cửa sổ hoặc chỉ công bố cohort đã hoàn tất thời gian theo dõi.

</details>

## Ghi nhớ

- **Phễu đúng không chỉ kiểm tra ba loại sự kiện có mặt.** Mỗi bước phải xảy ra **sau bước trước** trên cùng đơn vị hành trình, trong **cửa sổ đã thống nhất**.
- **Cửa sổ neo tại anchor khác cửa sổ tính lại ở mỗi bước**; không tự đổi mốc khi truy vấn.
- **Chọn từng sự kiện hợp lệ sau bước trước**, ví dụ bằng LEFT JOIN LATERAL và LIMIT 1, để giữ mọi phiên vào phễu và không nhân dòng khi có sự kiện lặp.
- **Đếm đúng grain và mẫu số:** phiên khác người; chuyển đổi từng bước khác chuyển đổi từ đầu đến cuối; một sự kiện mua không đủ chứng minh đã đi qua mọi bước bắt buộc.
- **Phải xét chất lượng sự kiện, thứ tự timestamp, late arrivals và độ hoàn tất cửa sổ** trước khi đưa KPI vào dashboard hoặc dùng làm bằng chứng cho giả thuyết kinh doanh.

Một phễu SQL đáng tin bắt đầu từ câu hỏi: **“Ai bước vào phễu, đi qua các bước theo thứ tự nào, trong bao lâu và ta đã quan sát đủ dữ liệu để kết luận họ chuyển đổi hay chưa?”**
