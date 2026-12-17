# Tổng hợp có điều kiện bằng CASE để tính số đơn hợp lệ và số đơn hủy

> **Chương:** SQL cho phân tích  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu; sử dụng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Bài toán: một bảng đơn hàng, nhiều chỉ số cần tính

Nhóm vận hành của một nền tảng cho thuê cần báo cáo trong tháng:

- Có bao nhiêu đơn được đưa vào phân tích?
- Bao nhiêu đơn **hợp lệ** theo quy tắc nghiệp vụ?
- Bao nhiêu đơn **đã hủy**?
- Các chỉ số đó khác nhau thế nào theo kênh thu hút?
- Tỷ trọng đơn hủy trong nhóm đã được xử lý theo các trạng thái quan tâm là bao nhiêu?

Một cách làm chậm và dễ sai là chạy từng câu SQL với bộ lọc khác nhau rồi ghép số vào bảng tính. **Tổng hợp có điều kiện (conditional aggregation)** cho phép tính nhiều chỉ số trong một truy vấn, dựa trên **cùng tập dữ liệu đầu vào**, cùng khoảng thời gian và cùng cách chia nhóm.

Cấu trúc cốt lõi là:

~~~sql
SUM(CASE WHEN <dieu_kien> THEN 1 ELSE 0 END)
~~~

Biểu thức **CASE** tạo một cờ **1** nếu dòng thỏa điều kiện, ngược lại **0**. Hàm **SUM** cộng cờ của các dòng trong nhóm. Ví dụ nếu có năm đơn đã hoàn tất/xác nhận và ba đơn hủy, hai biểu thức CASE tương ứng trả về **5** và **3** khi được tổng hợp.

Cần phân biệt ngay: **“đơn hợp lệ” là định nghĩa kinh doanh phải được xác nhận**, không phải một khái niệm SQL tự hiểu. Trong bài này, quy ước được nêu rõ và áp dụng nhất quán; ở hệ thống thật có thể còn xét thanh toán, hoàn tiền, gian lận hoặc các trạng thái trung gian.

## 2. Quy ước nghiệp vụ và dữ liệu giả định

Ta phân tích **cohort đơn hàng được tạo trong tháng 6/2026 theo giờ Việt Nam**, quan sát trạng thái của chúng trên **bản dữ liệu đã đóng băng tại 03/07/2026 09:00 +07**. Mọi số liệu dưới đây đều **giả định để học**, không phải dữ liệu sản xuất.

### 2.1. Quy định đơn vị và trạng thái

- **Đơn vị đếm:** một **order_id** duy nhất. Giả sử bảng nguồn có đúng **một dòng cho mỗi order_id** tại thời điểm trích xuất.
- **Phạm vi đầu vào:** đơn tạo từ **01/06/2026 00:00 +07** đến **trước 01/07/2026 00:00 +07**, không phải đơn thử nghiệm (**is_test = false**).
- **Đơn hợp lệ để đo KPI trong bài:** trạng thái ở lần trích xuất là **CONFIRMED** (đã xác nhận) hoặc **COMPLETED** (đã hoàn tất).
- **Đơn hủy:** trạng thái là **CANCELLED**.
- **Các trạng thái khác:** **PENDING**, **REFUNDED**, trạng thái trống hoặc mã chưa xác định cần được theo dõi riêng; không tự gộp vào hợp lệ hoặc hủy.
- **Giá trị đơn:** trường **amount_vnd** tính bằng đồng Việt Nam. Tổng giá trị đơn hợp lệ minh họa **giá trị đơn hàng**, không mặc nhiên là doanh thu kế toán đã ghi nhận.
- **Kênh trống:** gắn nhãn **unknown** khi nhóm theo kênh, giữ trong tổng chung.

Định nghĩa này gọi một đơn **CONFIRMED** là hợp lệ ở **thời điểm quan sát**, dù đơn đó có thể bị hủy sau này. Vì vậy tỷ lệ hủy tính tại mốc chốt không nhất thiết là **xác suất hủy cuối cùng** của một cohort chưa trưởng thành.

### 2.2. Mẫu dữ liệu

| order_id | Kênh | Trạng thái | is_test | amount_vnd |
| --- | --- | --- | --- | ---: |
| O101 | organic | COMPLETED | false | 500.000 |
| O102 | organic | CONFIRMED | false | 300.000 |
| O103 | organic | CANCELLED | false | 200.000 |
| O104 | organic | PENDING | false | 150.000 |
| O105 | paid | COMPLETED | false | 800.000 |
| O106 | paid | CANCELLED | false | 400.000 |
| O107 | paid | CANCELLED | false | 250.000 |
| O108 | paid | CONFIRMED | false | 600.000 |
| O109 | paid | PENDING | false | 350.000 |
| O110 | organic | COMPLETED | **true** | 900.000 |
| O111 | *(NULL)* | COMPLETED | false | 700.000 |
| O112 | organic | REFUNDED | false | 500.000 |

Mười hai dòng thô đều có ngày tạo trong tháng 6. Đơn **O110** là đơn thử nghiệm nên bị loại khỏi **mọi chỉ số trong phạm vi phân tích**, dù có trạng thái COMPLETED.

Bằng cách xét từng dòng, ta có kết quả mong đợi:

| Chỉ số sau khi loại đơn test | Kết quả | Cách tự kiểm tra |
| --- | ---: | --- |
| Tổng đơn trong phạm vi | **11** | 12 đơn trừ O110 |
| Đơn hợp lệ | **5** | O101, O102, O105, O108, O111 |
| Đơn hủy | **3** | O103, O106, O107 |
| Đơn chờ xử lý | **2** | O104, O109 |
| Đơn hoàn tiền | **1** | O112 |
| Giá trị của 5 đơn hợp lệ | **2.900.000 VND** | 500.000 + 300.000 + 800.000 + 600.000 + 700.000 |

Kiểm tra quan trọng:

\[
11 = 5\;(\text{hợp lệ})+3\;(\text{hủy})+2\;(\text{chờ})+1\;(\text{hoàn tiền}).
\]

Nếu tổng các loại không bằng 11, cần tìm **mã chưa được phân loại, trạng thái NULL, một dòng bị đếm hai lần hoặc bộ lọc không nhất quán** trước khi giải thích KPI.

## 3. CASE hoạt động như thế nào trước khi cộng?

**CASE** là biểu thức SQL trả về một giá trị dựa trên điều kiện. Dạng thường dùng cho tính chỉ số:

~~~sql
CASE
    WHEN status IN ('CONFIRMED', 'COMPLETED') THEN 1
    ELSE 0
END AS valid_flag
~~~

Với đơn O102, **valid_flag = 1**; với O103, **valid_flag = 0**. Cờ hủy tương tự:

~~~sql
CASE
    WHEN status = 'CANCELLED' THEN 1
    ELSE 0
END AS cancelled_flag
~~~

Ta có thể hình dung dữ liệu sau khi thêm các cờ:

| order_id | status | valid_flag | cancelled_flag |
| --- | --- | ---: | ---: |
| O101 | COMPLETED | 1 | 0 |
| O102 | CONFIRMED | 1 | 0 |
| O103 | CANCELLED | 0 | 1 |
| O104 | PENDING | 0 | 0 |
| O105 | COMPLETED | 1 | 0 |
| O106 | CANCELLED | 0 | 1 |
| O107 | CANCELLED | 0 | 1 |
| O108 | CONFIRMED | 1 | 0 |
| O109 | PENDING | 0 | 0 |
| O111 | COMPLETED | 1 | 0 |
| O112 | REFUNDED | 0 | 0 |
| **Tổng** |  | **5** | **3** |

Một **CASE** thông thường đánh giá các nhánh **WHEN theo thứ tự** và lấy nhánh đầu tiên phù hợp. Trong bài này, các trạng thái hợp lệ và hủy **loại trừ nhau**, nên cùng một đơn không thể vừa có valid_flag = 1 vừa có cancelled_flag = 1.

Nếu nghiệp vụ cho phép “đơn đã từng xác nhận rồi sau đó hủy”, hãy xác định KPI đo **trạng thái hiện tại** hay **đã từng đạt trạng thái**. Hai cách đo có thể chồng lấn và cần các công thức cũng như diễn giải khác nhau.

## 4. Câu SQL tổng hợp cơ bản

Giả sử bảng **rental_orders** chứa cột **order_id, created_at, channel, status, is_test, amount_vnd**. Đối với ví dụ này, bảng đã là **snapshot nhất quán tại mốc báo cáo** và mỗi order_id chỉ xuất hiện một lần.

~~~sql
-- Cú pháp minh họa: PostgreSQL.
WITH scoped_orders AS (
    SELECT
        order_id,
        channel,
        status,
        amount_vnd
    FROM rental_orders
    WHERE created_at >= TIMESTAMPTZ '2026-06-01 00:00:00+07'
      AND created_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
      AND is_test = FALSE
)
SELECT
    COUNT(*) AS total_orders,

    COALESCE(
        SUM(CASE
            WHEN status IN ('CONFIRMED', 'COMPLETED') THEN 1
            ELSE 0
        END), 0
    ) AS valid_orders,

    COALESCE(
        SUM(CASE
            WHEN status = 'CANCELLED' THEN 1
            ELSE 0
        END), 0
    ) AS cancelled_orders,

    COALESCE(
        SUM(CASE
            WHEN status = 'PENDING' THEN 1
            ELSE 0
        END), 0
    ) AS pending_orders,

    COALESCE(
        SUM(CASE
            WHEN status = 'REFUNDED' THEN 1
            ELSE 0
        END), 0
    ) AS refunded_orders,

    COALESCE(
        SUM(CASE
            WHEN status IN ('CONFIRMED', 'COMPLETED')
                THEN amount_vnd
            ELSE 0
        END), 0
    ) AS valid_order_value_vnd
FROM scoped_orders;
~~~

**Kết quả mong đợi đối với bộ dữ liệu giả định:**

| total_orders | valid_orders | cancelled_orders | pending_orders | refunded_orders | valid_order_value_vnd |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 11 | 5 | 3 | 2 | 1 | 2.900.000 |

Điểm cần chú ý:

1. **WHERE** xác định **quần thể trước khi tổng hợp**. Đơn thử nghiệm bị loại khỏi **cả mẫu số và tử số**.
2. **SUM(CASE ... THEN 1 ELSE 0 END)** cộng một đơn vị cho mỗi dòng thỏa điều kiện.
3. **SUM(CASE ... THEN amount_vnd ELSE 0 END)** cộng **giá trị tiền** của các đơn hợp lệ, không phải số lượng đơn.
4. **COALESCE(..., 0)** giúp trả về 0 khi không có dòng đầu vào, vì SUM trên tập rỗng trả về NULL. COUNT(*) tự trả 0 khi không có dòng.
5. Cửa sổ **[đầu kỳ, cuối kỳ)** tránh tính một đơn đúng 00:00 ngày 01/07 vào cả hai tháng.

Nếu cột **is_test** có thể NULL, điều kiện **is_test = FALSE** sẽ **loại cả NULL** theo logic ba giá trị của SQL. Đó có thể là chủ ý hoặc không; cần đặt quy tắc xử lý bản ghi thiếu cờ test trước khi chốt báo cáo.

### Vì sao không lọc chỉ hai trạng thái trong WHERE?

Một truy vấn như:

~~~sql
SELECT COUNT(*)
FROM rental_orders
WHERE status IN ('CONFIRMED', 'COMPLETED', 'CANCELLED');
~~~

có thể dùng để đo **số đơn thuộc ba trạng thái này** khi kèm đủ bộ lọc phạm vi, nhưng không cho biết còn bao nhiêu PENDING, REFUNDED hoặc trạng thái lạ. Nếu đưa điều kiện ấy vào **WHERE** rồi tính **total_orders**, mẫu số sẽ **không còn là toàn bộ đơn phi test của tháng**.

Khi cần cả số hợp lệ, số hủy và các trạng thái khác, hãy giữ tập đầu vào chung rồi dùng nhiều CASE trong phần SELECT. Chỉ lọc trạng thái ở WHERE nếu định nghĩa **quần thể KPI** đã chủ đích loại các trạng thái còn lại.

## 5. Một ví dụ SQL tự chứa để người học chạy lại

Có thể thử ngay trên PostgreSQL mà không cần bảng thật. Đoạn SQL sau tạo **12 dòng minh họa** bằng VALUES rồi tổng hợp trong cùng câu lệnh:

~~~sql
WITH rental_orders (
    order_id, channel, status, is_test, amount_vnd, created_at
) AS (
    VALUES
        ('O101', 'organic', 'COMPLETED', FALSE, 500000,
         TIMESTAMPTZ '2026-06-02 09:00:00+07'),
        ('O102', 'organic', 'CONFIRMED', FALSE, 300000,
         TIMESTAMPTZ '2026-06-04 09:00:00+07'),
        ('O103', 'organic', 'CANCELLED', FALSE, 200000,
         TIMESTAMPTZ '2026-06-06 09:00:00+07'),
        ('O104', 'organic', 'PENDING', FALSE, 150000,
         TIMESTAMPTZ '2026-06-08 09:00:00+07'),
        ('O105', 'paid', 'COMPLETED', FALSE, 800000,
         TIMESTAMPTZ '2026-06-11 09:00:00+07'),
        ('O106', 'paid', 'CANCELLED', FALSE, 400000,
         TIMESTAMPTZ '2026-06-12 09:00:00+07'),
        ('O107', 'paid', 'CANCELLED', FALSE, 250000,
         TIMESTAMPTZ '2026-06-15 09:00:00+07'),
        ('O108', 'paid', 'CONFIRMED', FALSE, 600000,
         TIMESTAMPTZ '2026-06-18 09:00:00+07'),
        ('O109', 'paid', 'PENDING', FALSE, 350000,
         TIMESTAMPTZ '2026-06-20 09:00:00+07'),
        ('O110', 'organic', 'COMPLETED', TRUE, 900000,
         TIMESTAMPTZ '2026-06-22 09:00:00+07'),
        ('O111', NULL, 'COMPLETED', FALSE, 700000,
         TIMESTAMPTZ '2026-06-25 09:00:00+07'),
        ('O112', 'organic', 'REFUNDED', FALSE, 500000,
         TIMESTAMPTZ '2026-06-29 09:00:00+07')
),
scoped AS (
    SELECT *
    FROM rental_orders
    WHERE created_at >= TIMESTAMPTZ '2026-06-01 00:00:00+07'
      AND created_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
      AND is_test = FALSE
)
SELECT
    COUNT(*) AS total_orders,
    SUM(CASE
        WHEN status IN ('CONFIRMED', 'COMPLETED') THEN 1 ELSE 0
    END) AS valid_orders,
    SUM(CASE
        WHEN status = 'CANCELLED' THEN 1 ELSE 0
    END) AS cancelled_orders,
    SUM(CASE
        WHEN status NOT IN (
            'CONFIRMED', 'COMPLETED', 'CANCELLED'
        ) OR status IS NULL THEN 1 ELSE 0
    END) AS other_orders,
    SUM(CASE
        WHEN status IN ('CONFIRMED', 'COMPLETED')
            THEN amount_vnd ELSE 0
    END) AS valid_order_value_vnd
FROM scoped;
~~~

Đầu ra dự kiến: **total_orders = 11**, **valid_orders = 5**, **cancelled_orders = 3**, **other_orders = 3**, **valid_order_value_vnd = 2.900.000**. Ba đơn khác là hai PENDING và một REFUNDED.

Chỉ định **status IS NULL** trong điều kiện “khác” là có chủ ý: theo SQL, **NULL NOT IN (...)** cho kết quả **UNKNOWN**, không phải TRUE. Nếu bỏ phần **OR status IS NULL**, các đơn thiếu trạng thái có thể biến mất khỏi bảng đối soát.

Trong ví dụ VALUES có ít nhất một dòng hợp lệ nên SUM trả về số. Với dữ liệu thật có thể không có dòng trong kỳ; nếu báo cáo yêu cầu 0 thay vì NULL, dùng **COALESCE(SUM(...), 0)** như mục 4.

## 6. Tổng hợp theo kênh bằng GROUP BY

Khi thêm **GROUP BY**, các biểu thức CASE được tính **riêng trên từng nhóm**. Vẫn dùng cùng điều kiện tính hợp lệ và hủy:

~~~sql
WITH scoped AS (
    SELECT
        order_id,
        COALESCE(channel, 'unknown') AS channel,
        status,
        amount_vnd
    FROM rental_orders
    WHERE created_at >= TIMESTAMPTZ '2026-06-01 00:00:00+07'
      AND created_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
      AND is_test = FALSE
)
SELECT
    channel,
    COUNT(*) AS total_orders,
    SUM(CASE
        WHEN status IN ('CONFIRMED', 'COMPLETED') THEN 1 ELSE 0
    END) AS valid_orders,
    SUM(CASE
        WHEN status = 'CANCELLED' THEN 1 ELSE 0
    END) AS cancelled_orders,
    SUM(CASE
        WHEN status NOT IN (
            'CONFIRMED', 'COMPLETED', 'CANCELLED'
        ) OR status IS NULL THEN 1 ELSE 0
    END) AS other_orders,
    SUM(CASE
        WHEN status IN ('CONFIRMED', 'COMPLETED')
            THEN amount_vnd ELSE 0
    END) AS valid_order_value_vnd
FROM scoped
GROUP BY channel
ORDER BY channel;
~~~

Kết quả mong đợi:

| channel | total_orders | valid_orders | cancelled_orders | other_orders | valid_order_value_vnd |
| --- | ---: | ---: | ---: | ---: | ---: |
| organic | 5 | 2 | 1 | 2 | 800.000 |
| paid | 5 | 2 | 2 | 1 | 1.400.000 |
| unknown | 1 | 1 | 0 | 0 | 700.000 |
| **Tổng kiểm tra** | **11** | **5** | **3** | **3** | **2.900.000** |

Không loại kênh unknown chỉ để làm bảng đẹp. Nếu **WHERE channel IS NOT NULL** được thêm vào mà không giải thích, toàn bộ KPI theo kênh sẽ thiếu đơn O111; tổng các nhóm chỉ còn 10 thay vì 11.

### Cần bảo đảm các nhóm không chồng lấn

Trong ví dụ mỗi đơn có đúng một kênh ở cùng thời điểm, nên **tổng các nhóm = tổng chung**. Nếu đơn có nhiều nhãn hoặc JOIN với bảng đa kênh, một đơn có thể bị tính vào nhiều nhóm. Khi đó, tổng theo nhóm **không mặc nhiên** bằng số đơn duy nhất toàn hệ thống.

Ngoài ra, một bảng không có dòng thuộc một kênh nào đó sẽ **không tự tạo một hàng 0** cho kênh đó. Nếu dashboard phải luôn hiển thị organic, paid và unknown, cần một bảng danh mục kênh và LEFT JOIN kết quả tổng hợp vào danh mục; lúc ấy phải dùng COALESCE đúng vị trí.

## 7. Tính tỷ trọng hủy: chọn mẫu số trước khi viết công thức

Với cùng tập đơn, có ít nhất hai tỷ lệ **khác ý nghĩa**:

### 7.1. Tỷ trọng đơn hủy trên tất cả đơn phi test

\[
\text{Cancelled share of all}
=\frac{\text{số đơn CANCELLED}}{\text{toàn bộ đơn phi test}}
=\frac{3}{11}\approx27{,}27\%.
\]

Chỉ số này có mẫu số bao gồm **PENDING** và **REFUNDED**. Nó trả lời: “Tại mốc quan sát, có bao nhiêu phần trăm toàn bộ đơn trong cohort đang ở trạng thái CANCELLED?”

### 7.2. Tỷ trọng hủy trong nhóm trạng thái hợp lệ hoặc hủy

\[
\text{Cancelled share among selected statuses}
=\frac{\text{số đơn CANCELLED}}
{\text{số đơn hợp lệ}+\text{số đơn CANCELLED}}
=\frac{3}{5+3}=37{,}5\%.
\]

Đây là tỷ trọng trong **8 đơn thuộc hai tập trạng thái được chọn**. Không nên gọi nó là xác suất hủy cuối cùng nếu nhóm CONFIRMED còn có thể đổi trạng thái trong tương lai.

Một truy vấn có thể tính tỷ trọng bằng cách tổng hợp số đếm trước, rồi chia:

~~~sql
WITH scoped AS (
    SELECT
        COALESCE(channel, 'unknown') AS channel,
        status
    FROM rental_orders
    WHERE created_at >= TIMESTAMPTZ '2026-06-01 00:00:00+07'
      AND created_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
      AND is_test = FALSE
),
counts AS (
    SELECT
        channel,
        COUNT(*) AS total_orders,
        SUM(CASE
            WHEN status IN ('CONFIRMED', 'COMPLETED')
                THEN 1 ELSE 0
        END) AS valid_orders,
        SUM(CASE
            WHEN status = 'CANCELLED'
                THEN 1 ELSE 0
        END) AS cancelled_orders
    FROM scoped
    GROUP BY channel
)
SELECT
    channel,
    total_orders,
    valid_orders,
    cancelled_orders,
    ROUND(
        100.0 * cancelled_orders
        / NULLIF(total_orders, 0), 2
    ) AS cancelled_of_all_pct,
    ROUND(
        100.0 * cancelled_orders
        / NULLIF(valid_orders + cancelled_orders, 0), 2
    ) AS cancelled_of_selected_pct
FROM counts
ORDER BY channel;
~~~

| channel | cancelled_of_all_pct | cancelled_of_selected_pct |
| --- | ---: | ---: |
| organic | 20,00% | 33,33% |
| paid | 40,00% | 50,00% |
| unknown | 0,00% | 0,00% |

Ở đây **100.0** giữ phép chia trên thang số có phần thập phân trong PostgreSQL; **NULLIF(mẫu_số, 0)** tránh phép chia cho 0. Nếu không có đơn thuộc nhóm trạng thái được chọn, tỷ lệ thứ hai là **NULL (không xác định)**, không nên tự gán là 0% vì 0% gợi ý đã có một mẫu số hợp lệ và không xảy ra hủy.

**Lưu ý:** Các tỷ lệ theo kênh trên là mô tả trên mẫu giả định; tỷ lệ paid cao hơn organic không đủ chứng minh chính kênh paid **gây ra** việc hủy. Muốn giải thích nguyên nhân phải xét cơ cấu người dùng, loại sản phẩm, thời gian quan sát và thiết kế nghiên cứu phù hợp.

## 8. SUM(CASE ...), COUNT(CASE ...) và FILTER khác nhau ra sao?

Nhiều cách viết nhìn giống nhau nhưng có khác biệt quan trọng về xử lý NULL.

| Biểu thức | Ý nghĩa | Nhận xét |
| --- | --- | --- |
| **SUM(CASE WHEN P THEN 1 ELSE 0 END)** | Cộng 1 cho mỗi dòng thỏa P | Thông dụng, dễ thấy cả TRUE/FALSE |
| **COUNT(CASE WHEN P THEN 1 END)** | Đếm giá trị **khác NULL** chỉ khi P đúng | Cho cùng số đếm trên nhóm có dữ liệu |
| **COUNT(CASE WHEN P THEN 1 ELSE 0 END)** | Đếm gần như **mọi dòng** | **Sai** nếu muốn đếm dòng thỏa P, vì 0 cũng khác NULL |
| **SUM(CASE WHEN P THEN 1 END)** | Cộng 1 khi P đúng | Có thể trả về **NULL** khi không có dòng nào thỏa |
| **COUNT(*) FILTER (WHERE P)** | Đếm dòng thỏa P, cú pháp PostgreSQL | Gọn, nhưng cần kiểm tra hỗ trợ của hệ CSDL |

Ví dụ với 11 đơn phi test:

~~~sql
WITH scoped_orders AS (
    SELECT status
    FROM rental_orders
    WHERE created_at >= TIMESTAMPTZ '2026-06-01 00:00:00+07'
      AND created_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
      AND is_test = FALSE
)
SELECT
    SUM(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END)
        AS correct_sum,
    COUNT(CASE WHEN status = 'CANCELLED' THEN 1 END)
        AS correct_count,
    COUNT(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END)
        AS wrong_count,
    COUNT(*) FILTER (WHERE status = 'CANCELLED')
        AS postgres_filter_count
FROM scoped_orders;
~~~

**Kết quả:** correct_sum = 3, correct_count = 3, **wrong_count = 11**, postgres_filter_count = 3.

Lỗi này xuất hiện do **COUNT(expression)** đếm mọi biểu thức **khác NULL**; giá trị **0 vẫn được đếm**. Nếu dùng COUNT với CASE, hãy **bỏ ELSE** hoặc dùng **ELSE NULL**.

### CASE có thể trả về số tiền thay vì số cờ

~~~sql
SUM(CASE
    WHEN status IN ('CONFIRMED', 'COMPLETED')
        THEN amount_vnd
    ELSE 0
END) AS valid_order_value_vnd
~~~

Đây là tổng **giá trị** của các đơn hợp lệ, không phải số đơn. Nếu amount_vnd bị NULL, SUM sẽ bỏ qua giá trị NULL; điều đó có thể che giấu thiếu dữ liệu quan trọng. Trước khi công bố tổng tiền, cần thêm kiểm tra **số đơn hợp lệ thiếu amount_vnd** và xác định liệu phải chặn báo cáo hay không.

Với một **giá trị bình quân**, không lấy **SUM(value) / COUNT(*)** nếu mẫu số đúng phải là **số đơn hợp lệ có giá trị tiền hợp lệ**. Có thể dùng:

~~~sql
AVG(CASE
    WHEN status IN ('CONFIRMED', 'COMPLETED')
        THEN amount_vnd
END) AS avg_valid_order_value_vnd
~~~

AVG bỏ qua NULL, nên mẫu số ở đây là **số đơn hợp lệ có amount_vnd không NULL**. Cần đặt quy tắc riêng nếu muốn tính thiếu giá trị thành 0, vì hành động đó thay đổi ý nghĩa kết quả.

## 9. Lỗi làm nhân số đơn: JOIN một–nhiều trước khi tổng hợp

Giả sử bảng **rental_orders** có một dòng/đơn, còn bảng **order_items** chứa nhiều mặt hàng trên mỗi đơn. Nếu JOIN rồi đếm:

~~~sql
-- RỦI RO: một đơn có ba items sẽ thành ba dòng!
SELECT
    SUM(CASE
        WHEN o.status IN ('CONFIRMED', 'COMPLETED')
            THEN 1 ELSE 0
    END) AS valid_orders
FROM rental_orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id;
~~~

Một đơn hợp lệ có **3 item** sẽ bị đếm thành **3 đơn hợp lệ**. INNER JOIN còn làm mất đơn **không có item**. Kết quả có thể rất khác dù điều kiện CASE hoàn toàn đúng.

### Cách xử lý ưu tiên

- Xác định **grain của mỗi bảng** và **đơn vị phân tích** trước JOIN.
- Nếu KPI chỉ cần trạng thái đơn, **tổng hợp ngay trên bảng đơn**, chưa cần JOIN item.
- Nếu cần thêm thông tin item, tạo bảng con **một dòng/order_id** hoặc dùng EXISTS khi chỉ kiểm tra điều kiện có item.
- Nếu dữ liệu bị nhân dòng, **COUNT(DISTINCT CASE WHEN ... THEN order_id END)** có thể cứu **số đơn duy nhất**, nhưng không tự sửa được **SUM(amount_vnd)** bị nhân bản.

Ví dụ cách đếm distinct khi thực sự phải JOIN:

~~~sql
COUNT(DISTINCT CASE
    WHEN o.status IN ('CONFIRMED', 'COMPLETED')
        THEN o.order_id
END) AS valid_distinct_orders,

COUNT(DISTINCT CASE
    WHEN o.status = 'CANCELLED'
        THEN o.order_id
END) AS cancelled_distinct_orders
~~~

Cách này chỉ đúng khi **order_id** là định danh ổn định và cùng một đơn không bị mang **các trạng thái không nhất quán** do JOIN. Nếu một order_id xuất hiện ở cả hai tập trạng thái, hai COUNT DISTINCT riêng có thể đều đếm nó. Lúc đó phải chuẩn hóa **trạng thái chính xác cho từng đơn tại mốc báo cáo** trước khi tổng hợp.

## 10. Trạng thái hiện tại và lịch sử chuyển trạng thái

**CASE** chỉ phân loại đúng những giá trị nó nhận được. Một bảng **order_status_events** thường có nhiều dòng theo thời gian cho cùng order_id:

~~~text
order_id   effective_at        status
O101       02/06 09:00         PENDING
O101       03/06 10:00         CONFIRMED
O101       05/06 17:00         COMPLETED
~~~

Nếu tổng hợp trực tiếp trên bảng sự kiện, ta đang đếm **số lần xuất hiện trạng thái**, không phải **số đơn có trạng thái đó tại mốc chốt**. Cùng một đơn có thể đồng thời được tính vào pending, confirmed và completed.

Để trả lời **“mỗi đơn có trạng thái gì tại cuối kỳ?”**, cần phục hồi trạng thái cuối hợp lệ theo thứ tự thời gian. Một mẫu truy vấn dùng hàm cửa sổ:

~~~sql
-- Minh họa: bảng sự kiện bất biến, event_id duy nhất và thứ tự
-- effective_at/event_id xác định trạng thái cuối đáng tin cậy.
WITH ranked_events AS (
    SELECT
        e.order_id,
        e.status,
        ROW_NUMBER() OVER (
            PARTITION BY e.order_id
            ORDER BY e.effective_at DESC, e.event_id DESC
        ) AS rn
    FROM order_status_events AS e
    WHERE e.effective_at < TIMESTAMPTZ '2026-07-03 09:00:00+07'
      AND e.ingested_at < TIMESTAMPTZ '2026-07-03 09:00:00+07'
),
status_at_cutoff AS (
    SELECT order_id, status
    FROM ranked_events
    WHERE rn = 1
)
SELECT
    SUM(CASE
        WHEN status IN ('CONFIRMED', 'COMPLETED')
            THEN 1 ELSE 0
    END) AS valid_orders,
    SUM(CASE
        WHEN status = 'CANCELLED'
            THEN 1 ELSE 0
    END) AS cancelled_orders
FROM status_at_cutoff;
~~~

**Đây chỉ là phác thảo về lịch sử trạng thái**. Để phân tích cohort đơn tạo trong tháng 6, còn cần JOIN với tập order_id đủ điều kiện đã lọc ngày tạo và loại đơn test; không coi kết quả từ mọi order_id trong sự kiện là KPI tháng 6.

Hai điều kiện thời gian trong ví dụ giúp minh họa:

- **effective_at:** trạng thái có hiệu lực về mặt nghiệp vụ.
- **ingested_at:** thời điểm sự kiện được hệ thống ghi nhận, phục vụ câu hỏi “tại mốc trích xuất đã biết gì?”.

Nếu log có **sự kiện sửa ngược, thu hồi, trạng thái cùng thời điểm, sự kiện đến muộn hoặc ghi đè**, cần logic phiên bản đầy đủ hơn. Nếu chỉ còn bảng trạng thái hiện tại, việc thêm điều kiện ngày vào nó **không tự tái tạo trạng thái trong quá khứ**. Phải có snapshot hoặc lịch sử có thể truy xuất.

Đối với KPI “đơn được tạo trong tháng 6 và hiện bị hủy”, cần chọn theo **created_at** ở cohort đầu vào, rồi dùng **trạng thái tại mốc chốt**. Nếu hỏi “đơn bị hủy **trong tháng 6**”, lại cần lọc theo **thời điểm sự kiện hủy**. Đó là hai chỉ số khác nhau, không được đổi qua lại chỉ vì đều có chữ “đơn hủy”.

## 11. Các kiểm tra chất lượng trước khi tin số liệu

Một phép tổng hợp có điều kiện đúng cú pháp vẫn có thể đưa ra chỉ số sai. Nên kiểm tra:

| Kiểm tra | Truy vấn/ý tưởng | Lỗi có thể phát hiện |
| --- | --- | --- |
| Dữ liệu đầu vào | COUNT(*) và COUNT(DISTINCT order_id) | Trùng đơn, sai grain |
| Phân loại đủ loại | Tổng hợp tất cả trạng thái, gồm NULL/mã lạ | Thiếu trạng thái trong CASE |
| Đối soát | total = valid + cancelled + other | Điều kiện chồng lấn, bỏ sót |
| Phân khúc | SUM số đơn theo kênh = tổng, nếu kênh loại trừ nhau | Mã kênh NULL, JOIN nhân bản |
| Trạng thái nguồn | Danh sách trạng thái theo thời gian/phiên bản | Mã mới hoặc đổi định nghĩa |
| Ngày và múi giờ | Kiểm tra giao dịch sát 00:00 đầu/cuối kỳ | Đếm trùng/thiếu giữa hai tháng |
| Tiền | Đơn vị, null, tiền âm, số dòng | Tổng tiền sai hoặc thiếu |
| Trích xuất | Snapshot/version và độ trễ nguồn | Hai lần chạy cùng kỳ ra số khác |
| Đơn test | Quy tắc FALSE, TRUE và NULL | Mẫu số có lẫn đơn test |
| Kết quả theo thời gian | Kỳ gần nhất đủ trưởng thành chưa? | Tỷ lệ hủy thấp giả vì còn nhiều PENDING |

Có thể tạo cột **other_orders** từ các mã ngoài tập chuẩn:

~~~sql
SUM(CASE
    WHEN status IS NULL
      OR status NOT IN ('CONFIRMED', 'COMPLETED', 'CANCELLED')
        THEN 1
    ELSE 0
END) AS other_orders
~~~

Nhưng đối với dashboard vận hành, nên phân rã thêm **PENDING**, **REFUNDED**, **UNKNOWN_STATUS**. Không dùng “other” để che giấu sự xuất hiện của một mã mới có ý nghĩa nghiệp vụ quan trọng.

### Truy vấn kiểm tra bất biến của bộ chỉ số

Với CASE có các tập trạng thái loại trừ nhau:

\[
\text{total\_orders}
=
\text{valid\_orders}
+\text{cancelled\_orders}
+\text{other\_orders}.
\]

Nếu hai tập điều kiện chồng lấn, phương trình có thể sai ngay cả khi không thiếu dòng; khi đó cần định nghĩa **thứ tự ưu tiên phân loại** hoặc đo các chỉ số chồng lấn một cách có chủ ý.

## 12. Tối ưu và tổ chức truy vấn cho báo cáo thực tế

Khi dữ liệu lên đến hàng triệu đơn, cần giữ tính đúng trước khi tối ưu hiệu năng.

- **Lọc phạm vi sớm:** ngày, môi trường, sản phẩm, đơn test và điều kiện đủ mẫu được đặt trong CTE nguồn có ý nghĩa.
- **Dùng khoảng thời gian nửa mở:** hạn chế viết **DATE(created_at) = ...** trên cột timestamp nếu có thể lọc bằng trực tiếp timestamp; cách sau thường thuận lợi hơn cho chỉ mục và partition pruning.
- **Tổng hợp ở đúng grain:** một dòng/order_id trước khi JOIN bảng nhiều dòng.
- **Tách lớp định nghĩa:** chuẩn hóa trạng thái và danh mục ở một lớp dùng lại, tránh mỗi dashboard tự chọn tập mã khác nhau.
- **Tính nhiều KPI từ cùng scoped dataset:** tránh một KPI lọc ngày tạo, KPI khác lọc ngày hoàn tất mà cùng ghi “tháng 6”.
- **Đối soát với nguồn:** số dòng, tổng theo trạng thái, kênh và đơn vị tiền.
- **Đọc plan khi cần:** EXPLAIN/EXPLAIN ANALYZE trên môi trường phù hợp để đánh giá hiệu năng; không tự chạy thử nghiệm nặng trên hệ thống giao dịch đang chịu tải.

Các CTE trong ví dụ được dùng để **làm rõ bước phân tích**. Không nên mặc định mọi CTE luôn được materialize hoặc luôn nhanh hơn câu SQL lồng nhau: hành vi tối ưu phụ thuộc phiên bản và hệ quản trị CSDL.

Ngoài PostgreSQL, các hệ quản trị có thể khác cú pháp lọc thời gian, BOOLEAN, FILTER, làm tròn hoặc kiểu timestamp. **CASE và tổng hợp theo nhóm** là ý tưởng SQL phổ biến, nhưng hãy điều chỉnh cú pháp cho hệ CSDL đang dùng và kiểm tra kết quả trên bộ dữ liệu nhỏ trước.

## 13. Từ SQL đến câu hỏi kinh doanh

Sau khi tính được số đơn hợp lệ và hủy, bước tiếp theo không chỉ là trang trí dashboard mà là xác định **quyết định được hỗ trợ**:

| Câu hỏi | Kết quả SQL hỗ trợ | Điều không thể khẳng định chỉ từ kết quả |
| --- | --- | --- |
| Trong cohort tháng 6 có bao nhiêu đơn hợp lệ? | valid_orders = 5 | Không nói được vì sao số lượng cao/thấp |
| Có bao nhiêu đơn ở trạng thái hủy? | cancelled_orders = 3 | Chưa đo được toàn bộ các đơn **đã từng hủy** nếu chỉ có snapshot trạng thái |
| Kênh nào có tỷ trọng hủy cao hơn? | Trong ví dụ paid 50%, organic 33,33% trên mẫu số đã chọn | Không chứng minh kênh paid **gây ra** hủy |
| Vì sao KPI tháng này đổi so với lần chạy trước? | Đối soát snapshot, trạng thái, đơn mới/đến muộn | Không xác định nguyên nhân chỉ bằng phép SUM |
| Có nên can thiệp giảm hủy cho paid? | Số liệu gợi ý nhóm cần điều tra | Cần phân tích cơ cấu, đủ mẫu, chi phí, và thử nghiệm để xác nhận tác động |

Trong phân tích bằng Python hoặc R, bảng SQL thường là **đầu vào** cho EDA, phân khúc, kiểm định và dự báo. Nếu mẫu số bị thay đổi bởi WHERE hoặc JOIN, mọi biểu đồ và kiểm định phía sau đều kế thừa sai lệch đó.

## 14. Bài tập thực hành

### Đề bài

Cho bộ 12 đơn ở mục 2, cùng quy định loại **is_test = true** và chỉ đếm đơn tạo trong tháng 6.

1. Viết CASE để đánh dấu **đơn hợp lệ** và **đơn hủy**.
2. Sau khi loại đơn test, tính **total_orders**, **valid_orders**, **cancelled_orders**, **other_orders**.
3. Tính **tổng giá trị** của đơn hợp lệ.
4. Tính số hợp lệ/hủy theo **organic, paid, unknown**.
5. Tính **cancelled_of_all_pct** và **cancelled_of_selected_pct** trên toàn bộ mẫu; giải thích vì sao hai tỷ lệ khác nhau.
6. Một người viết **COUNT(CASE WHEN status = 'CANCELLED' THEN 1 ELSE 0 END)**. Kết quả là bao nhiêu? Sai ở đâu?
7. Nếu JOIN bảng item khiến đơn O105 xuất hiện **3 dòng**, biểu thức **SUM(CASE WHEN status IN (...) THEN 1 ELSE 0 END)** có thể sai như thế nào?
8. Nếu nhóm vận hành yêu cầu **số đơn bị hủy trong tháng 6**, tại sao không thể chỉ lọc đơn tạo trong tháng 6 rồi đếm status hiện tại?

### Tự đối chiếu

| Câu | Kết quả / lời giải |
| --- | --- |
| 1 | valid_flag = 1 khi status thuộc **CONFIRMED/COMPLETED**; cancelled_flag = 1 khi status = **CANCELLED**; ngoài ra 0. |
| 2 | **11** đơn trong phạm vi; **5** hợp lệ; **3** hủy; **3** khác (2 PENDING, 1 REFUNDED). |
| 3 | **2.900.000 VND** = 500.000 + 300.000 + 800.000 + 600.000 + 700.000. |
| 4 | organic: **2 hợp lệ, 1 hủy**; paid: **2 hợp lệ, 2 hủy**; unknown: **1 hợp lệ, 0 hủy**. |
| 5 | Hủy trên tất cả đơn: \(3/11\approx27{,}27\%\). Hủy trong nhóm trạng thái được chọn: \(3/(5+3)=37{,}5\%\). Mẫu số khác nhau. |
| 6 | Trả về **11** vì COUNT đếm cả giá trị **0** không NULL; dùng SUM(CASE ... ELSE 0 END) hoặc COUNT(CASE ... THEN 1 END). |
| 7 | O105 được tính **ba lần** thay vì một, khiến số hợp lệ tăng sai thêm **2** nếu các dòng khác không đổi; tổng tiền của O105 cũng có thể bị nhân ba. |
| 8 | Đây là **luồng sự kiện hủy trong tháng 6**, phải dựa trên **cancelled_at**/lịch sử hủy và định nghĩa sự kiện; status hiện tại của cohort đơn tạo trong tháng trả lời câu hỏi khác. |

Nếu dữ liệu thực không đảm bảo một dòng/order_id, hãy xử lý độ hạt **trước khi làm bài** và không coi các tổng nêu trên là kết quả mặc định của một phép JOIN.

## 15. Mẫu checklist trước khi phát hành truy vấn CASE tổng hợp

~~~text
[ ] Câu hỏi: đếm đơn theo trạng thái tại mốc chốt hay sự kiện trong kỳ?
[ ] Có định nghĩa bằng văn bản cho "hợp lệ", "hủy", "khác".
[ ] Đơn vị đếm là order_id duy nhất; bảng nguồn đúng grain.
[ ] Dùng cùng tập scoped_orders cho tất cả KPI muốn đối chiếu.
[ ] Khoảng ngày [start, end), múi giờ và trường thời gian đã chốt.
[ ] Quy tắc loại đơn test, đơn null, đơn gian lận được làm rõ.
[ ] CASE có ELSE phù hợp; COUNT(CASE ...) xử lý NULL đúng.
[ ] Các nhóm trạng thái có loại trừ nhau hoặc giải thích chồng lấn.
[ ] Không làm mất mã status/channel chưa xác định một cách im lặng.
[ ] GROUP BY giữ nhóm unknown; tổng các nhóm khớp tổng chung nếu rời nhau.
[ ] Mẫu số của mỗi tỷ lệ được giải thích và tránh chia cho 0.
[ ] Số liệu tổng, theo kênh, theo ngày đã được đối soát.
[ ] Kiểm tra JOIN một–nhiều, COUNT DISTINCT và SUM tiền.
[ ] Trạng thái được lấy tại cùng source snapshot hoặc version.
[ ] Khi so kỳ, KPI giữ cùng định nghĩa và cohort đủ thời gian quan sát.
~~~

**Ghi nhớ:** SQL **CASE** chuyển điều kiện nghiệp vụ thành cờ hoặc giá trị để các hàm **SUM**, **COUNT** và **GROUP BY** tính ra chỉ số trên cùng một tập dữ liệu. Chất lượng kết luận phụ thuộc vào **định nghĩa trạng thái, grain một dòng/đơn, thời gian quan sát và mẫu số**, chứ không chỉ cú pháp SQL. Luôn đối soát tổng trước khi dùng số đơn hợp lệ hoặc số đơn hủy để phân tích kinh doanh.
