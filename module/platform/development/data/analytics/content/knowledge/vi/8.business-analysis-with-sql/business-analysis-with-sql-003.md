# Tìm khách chưa quay lại bằng NOT EXISTS và kiểm tra khóa thiếu

> **Chương:** Bài toán kinh doanh với SQL  
> **Phạm vi:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đề xuất khuyến nghị có căn cứ.

## 1. Bài toán kinh doanh: “Khách nào chưa quay lại?”

Một nền tảng cho thuê muốn tìm những khách đã hoàn tất lần thuê đầu nhưng **chưa phát sinh lần thuê hoàn tất tiếp theo trong 30 ngày**. Danh sách này có thể giúp đội vận hành tìm hiểu trải nghiệm sau lần thuê đầu, đánh giá tỷ lệ quay lại hoặc thiết kế chiến dịch chăm sóc.

Câu hỏi tưởng đơn giản nhưng rất dễ sai vì ba nguyên nhân:

1. **“Quay lại” chưa được định nghĩa:** khách mở ứng dụng, truy cập sản phẩm, đặt đơn mới hay hoàn tất đơn thuê tiếp theo? Đây là bốn hành vi khác nhau.
2. **Phạm vi thời gian chưa chốt:** khách mới hoàn tất đơn hôm qua chưa có đủ 30 ngày để đánh giá; xếp họ vào nhóm “không quay lại” sẽ làm sai tỷ lệ.
3. **Khóa khách hàng có thể thiếu hoặc không khớp:** một đơn có customer_id NULL hoặc trỏ đến khách không tồn tại trong bảng khách. Nếu bỏ qua, hệ thống có thể đếm thiếu lượt thuê lại, hoặc loại nhầm khách ra khỏi phân tích.

Trong bài, ta quy ước **quay lại = có ít nhất một đơn thuê khác hoàn tất sau thời điểm hoàn tất đơn đầu tiên và không muộn hơn 30 ngày**. Đây là một định nghĩa nghiệp vụ để học SQL, không tự đồng nghĩa với khách **ghé thăm** ứng dụng.

Mục tiêu học tập:

- Xác định đúng **cohort khách**, đơn đầu, cửa sổ quan sát và đơn được xem là quay lại.
- Dùng **NOT EXISTS** để lọc khách không có đơn thuê tiếp theo thỏa điều kiện.
- Phân biệt **NOT EXISTS**, **NOT IN** và **LEFT JOIN ... IS NULL**, đặc biệt khi có NULL.
- Kiểm tra **khóa NULL**, **khóa mồ côi (orphan key)**, khóa trùng và rủi ro sai độ hạt dữ liệu.
- Đối soát danh sách khách chưa quay lại và diễn giải kết quả thành khuyến nghị có giới hạn rõ ràng.

## 2. Chốt định nghĩa trước khi viết truy vấn

| Thành phần | Quy tắc sử dụng trong bài | Vì sao cần chốt? |
| --- | --- | --- |
| Đơn vị phân tích | Một **customer_id** duy nhất | Không nhầm số đơn với số khách |
| Điểm khởi đầu | **Đơn hoàn tất đầu tiên trong toàn bộ lịch sử quan sát được** của khách | Một đơn đầu tháng 6 chưa chắc là đơn đầu đời |
| Cohort | Khách có thời điểm hoàn tất đơn đầu trong **tháng 6/2026** theo giờ Việt Nam | Tránh lẫn khách mới và khách cũ |
| Hành vi quay lại | Một **đơn khác** có trạng thái COMPLETED và completed_at **sau** thời điểm đơn đầu | Đơn CANCELLED hoặc PENDING không chứng minh quay lại theo định nghĩa |
| Cửa sổ quay lại | Sau thời điểm đầu đến **đúng 30 ngày sau**: \(t_1 < t_2 \le t_1+30\) ngày | Thống nhất cách xử lý hai đầu khoảng |
| Mốc dữ liệu | Bản nguồn nhất quán đã chốt ở **10/08/2026 09:00 +07** | Hai lần chạy trên dữ liệu thay đổi có thể cho kết quả khác |
| Đủ thời gian theo dõi | Chỉ khách có \(t_1+30\) ngày **không muộn hơn** mốc dữ liệu chốt | Tránh thiên lệch do cohort chưa trưởng thành |
| Khóa hợp lệ | customer_id phải không NULL và tồn tại ở bảng customers | Không tự suy danh tính của đơn thiếu khóa |
| Khách không quay lại | Khách trong cohort mà **không tồn tại** đơn COMPLETED thỏa điều kiện tiếp theo | Phù hợp với phép anti-join bằng NOT EXISTS |

**Lưu ý về thời điểm:** Trong bài, toàn bộ timestamp dùng offset **+07:00** (Asia/Ho_Chi_Minh). Khoảng tháng 6 được viết theo quy tắc nửa mở: từ **01/06/2026 00:00 +07**, bao gồm mốc đầu, đến **trước 01/07/2026 00:00 +07**. Cửa sổ quay lại lại dùng điều kiện \(>\) cho mốc đầu và \(\le\) cho mốc cuối vì đây là định nghĩa **trong vòng 30 ngày**, tính cả đúng thời điểm ngày thứ 30.

Việc cộng 30 ngày vào completed_at cũng cần được định nghĩa theo nhu cầu sản phẩm. Với múi giờ Việt Nam không có chuyển đổi giờ mùa hè, khoảng 30 ngày như trên là rõ ràng. Ở quốc gia có daylight saving time, phải phân biệt **30 × 24 giờ** và **30 ngày lịch địa phương**.

## 3. Bộ dữ liệu giả định nhất quán

Giả sử có bảng:

- **customers(customer_id, source_channel)**: một dòng/khách, customer_id là khóa chính, source_channel là kênh thu hút ban đầu.
- **rental_orders(order_id, customer_id, status, completed_at)**: một dòng/đơn trong **bản snapshot đã chốt**; order_id là khóa chính, customer_id là khóa ngoại kỳ vọng đến customers; completed_at được ghi khi đơn thực sự hoàn tất và để NULL với đơn chưa hoàn tất.

**Tất cả dữ liệu dưới đây là giả định phục vụ học tập.** Giả sử bảng lịch sử có đủ mọi đơn đã hoàn tất của các khách liên quan kể từ khi nền tảng hoạt động, không có các đơn trước đó bị bỏ sót. Trong hệ thống thật, giả định này phải được kiểm tra.

### 3.1. Danh sách khách

| customer_id | source_channel | Vai trò |
| --- | --- | --- |
| C101 | organic | Khách trong cohort tháng 6 |
| C102 | paid | Khách trong cohort tháng 6 |
| C103 | organic | Khách trong cohort tháng 6 |
| C104 | paid | Khách trong cohort tháng 6 |
| C105 | organic | Khách trong cohort tháng 6 |
| C106 | paid | Khách trong cohort tháng 6 |
| C107 | organic | Khách trong cohort tháng 6 |
| C108 | paid | Khách trong cohort tháng 6 |
| C109 | organic | Đơn đầu tháng 7, **không** thuộc cohort tháng 6 |

Bảng **customers** có chín khách với khóa đầy đủ, không trùng. Tuy vậy, nguồn **rental_orders** vẫn có thể chứa đơn với khóa khách hàng không hợp lệ; đó chính là một phần bài toán chất lượng dữ liệu.

### 3.2. Đơn thuê

Tất cả thời điểm được trình bày theo giờ Việt Nam, năm **2026**. Dấu “—” trong completed_at tương ứng **NULL**.

| order_id | customer_id | status | completed_at (ngày/tháng giờ) | Ý nghĩa |
| --- | --- | --- | --- | --- |
| R001 | C101 | COMPLETED | 02/06 10:00 | Đơn đầu |
| R002 | C101 | COMPLETED | 20/06 12:00 | Quay lại trong 30 ngày |
| R003 | C102 | COMPLETED | 04/06 09:00 | Đơn đầu |
| R004 | C102 | CANCELLED | — | Không phải đơn quay lại hợp lệ |
| R005 | C103 | COMPLETED | 07/06 11:00 | Đơn đầu |
| R006 | C103 | COMPLETED | 10/07 11:00 | Quay lại **quá 30 ngày** |
| R007 | C104 | COMPLETED | 11/06 14:00 | Đơn đầu |
| R008 | C104 | COMPLETED | 05/07 14:00 | Quay lại trong 30 ngày |
| R009 | C105 | COMPLETED | 13/06 08:00 | Đơn đầu |
| R010 | C105 | COMPLETED | 13/06 10:00 | Quay lại **cùng ngày**, sau đơn đầu |
| R011 | C106 | COMPLETED | 19/06 16:00 | Đơn đầu, không có đơn tiếp |
| R012 | C107 | COMPLETED | 26/06 09:00 | Đơn đầu |
| R013 | C107 | COMPLETED | 28/07 09:00 | Quay lại **quá 30 ngày** |
| R014 | C108 | COMPLETED | 29/06 10:00 | Đơn đầu |
| R015 | C108 | PENDING | — | Chưa chứng minh thuê lại hoàn tất |
| R016 | C109 | COMPLETED | 03/07 08:00 | Đơn đầu **ngoài cohort** |
| R017 | **NULL** | COMPLETED | 15/06 08:00 | Đơn **thiếu khóa khách** |
| R018 | **C999** | COMPLETED | 17/06 08:00 | Khóa **không có trong customers** |

Tổng có **18 đơn**. Trong đó, **16 đơn COMPLETED**, **1 đơn CANCELLED**, **1 đơn PENDING**. Có **1 đơn completed thiếu customer_id** (R017) và **1 đơn completed tham chiếu đến khách không tồn tại** (R018).

### 3.3. Kết quả mong đợi khi kiểm tra bằng tay

Chỉ xét khách C101–C108 và các đơn hoàn tất hợp lệ có khóa khách tương ứng:

| Khách | Đơn đầu hoàn tất | Có đơn COMPLETED tiếp theo trong 30 ngày? | Kết quả |
| --- | --- | --- | --- |
| C101 | 02/06 10:00 | Có, R002 ngày 20/06 | Đã quay lại |
| C102 | 04/06 09:00 | Không; R004 đã hủy | **Chưa quay lại** |
| C103 | 07/06 11:00 | Không; R006 ngày 10/07 đã quá hạn | **Chưa quay lại** |
| C104 | 11/06 14:00 | Có, R008 ngày 05/07 | Đã quay lại |
| C105 | 13/06 08:00 | Có, R010 sau 2 giờ | Đã quay lại |
| C106 | 19/06 16:00 | Không có đơn tiếp | **Chưa quay lại** |
| C107 | 26/06 09:00 | Không; R013 ngày 28/07 đã quá hạn | **Chưa quay lại** |
| C108 | 29/06 10:00 | Không; R015 chỉ PENDING | **Chưa quay lại** |

Kết quả cần khôi phục bằng SQL:

- **8** khách đủ điều kiện trong cohort tháng 6.
- **3** khách có ít nhất một lần thuê hoàn tất tiếp theo trong 30 ngày: **C101, C104, C105**.
- **5** khách chưa quay lại trong 30 ngày: **C102, C103, C106, C107, C108**.
- **Tỷ lệ chưa quay lại:** \(5/8=62{,}5\%\). **Tỷ lệ quay lại:** \(3/8=37{,}5\%\).
- **2** đơn COMPLETED có lỗi tham chiếu khách cần điều tra riêng: R017 và R018.

Kết quả **5 khách chưa quay lại** không được tăng lên **7** bằng cách coi hai đơn thiếu/không khớp khóa là hai khách chưa quay lại. Không có khóa đáng tin cậy thì ta **chưa xác định được danh tính khách**, không thể kết luận hành vi khách.

## 4. NOT EXISTS là gì và vì sao phù hợp?

**EXISTS** trả TRUE nếu truy vấn con tìm được **ít nhất một dòng** thỏa điều kiện. **NOT EXISTS** trả TRUE khi **không tìm được dòng nào**. Đây là công cụ tự nhiên cho câu hỏi “tìm các đối tượng **không có** bản ghi tương ứng”.

Công thức tư duy:

~~~sql
SELECT ...
FROM cohort AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM eligible_completed_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.completed_at > c.first_completed_at
      AND o.completed_at <= c.first_completed_at + INTERVAL '30 days'
);
~~~

Đọc từng điều kiện:

- **c** là khách trong cohort, với mốc thuê đầu.
- **o.customer_id = c.customer_id**: chỉ tìm đơn của **chính khách đang xét**. Đây là **truy vấn con tương quan** (correlated subquery).
- **o.completed_at > c.first_completed_at**: không lấy đơn đầu làm lần quay lại.
- **o.completed_at ≤ mốc đầu + 30 ngày**: giới hạn đúng cửa sổ kinh doanh.
- **NOT EXISTS**: khách được giữ lại khi **không có đơn** thỏa tất cả điều kiện.

Trong EXISTS/NOT EXISTS, **SELECT 1** là cách viết thông dụng vì chỉ quan tâm **có dòng hay không**; không cần trả về cột thật. Phép kiểm tra tồn tại không nhân số dòng của bảng khách dù một khách có nhiều đơn tiếp theo.

**Lưu ý:** Trong ví dụ, chỉ bảng đơn hoàn tất mới được đưa vào truy vấn con, vì **PENDING/CANCELLED không tính là quay lại**. Nếu viết NOT EXISTS trên **mọi đơn**, C102 và C108 sẽ bị loại nhầm khỏi danh sách chưa quay lại.

## 5. Truy vấn PostgreSQL có thể chạy độc lập

Để người học tự kiểm chứng, đoạn SQL sau dùng **VALUES** tạo dữ liệu giả định bên trong một câu lệnh; không yêu cầu có bảng sản xuất. Nếu dùng dữ liệu thực, thay hai CTE đầu bằng nguồn đã được chuẩn hóa và có phiên bản chốt.

~~~sql
WITH
customers(customer_id, source_channel) AS (
    VALUES
        ('C101', 'organic'),
        ('C102', 'paid'),
        ('C103', 'organic'),
        ('C104', 'paid'),
        ('C105', 'organic'),
        ('C106', 'paid'),
        ('C107', 'organic'),
        ('C108', 'paid'),
        ('C109', 'organic')
),
rental_orders(order_id, customer_id, status, completed_at) AS (
    VALUES
        ('R001', 'C101', 'COMPLETED', TIMESTAMPTZ '2026-06-02 10:00:00+07'),
        ('R002', 'C101', 'COMPLETED', TIMESTAMPTZ '2026-06-20 12:00:00+07'),
        ('R003', 'C102', 'COMPLETED', TIMESTAMPTZ '2026-06-04 09:00:00+07'),
        ('R004', 'C102', 'CANCELLED', NULL::timestamptz),
        ('R005', 'C103', 'COMPLETED', TIMESTAMPTZ '2026-06-07 11:00:00+07'),
        ('R006', 'C103', 'COMPLETED', TIMESTAMPTZ '2026-07-10 11:00:00+07'),
        ('R007', 'C104', 'COMPLETED', TIMESTAMPTZ '2026-06-11 14:00:00+07'),
        ('R008', 'C104', 'COMPLETED', TIMESTAMPTZ '2026-07-05 14:00:00+07'),
        ('R009', 'C105', 'COMPLETED', TIMESTAMPTZ '2026-06-13 08:00:00+07'),
        ('R010', 'C105', 'COMPLETED', TIMESTAMPTZ '2026-06-13 10:00:00+07'),
        ('R011', 'C106', 'COMPLETED', TIMESTAMPTZ '2026-06-19 16:00:00+07'),
        ('R012', 'C107', 'COMPLETED', TIMESTAMPTZ '2026-06-26 09:00:00+07'),
        ('R013', 'C107', 'COMPLETED', TIMESTAMPTZ '2026-07-28 09:00:00+07'),
        ('R014', 'C108', 'COMPLETED', TIMESTAMPTZ '2026-06-29 10:00:00+07'),
        ('R015', 'C108', 'PENDING', NULL::timestamptz),
        ('R016', 'C109', 'COMPLETED', TIMESTAMPTZ '2026-07-03 08:00:00+07'),
        ('R017', NULL::text, 'COMPLETED', TIMESTAMPTZ '2026-06-15 08:00:00+07'),
        ('R018', 'C999', 'COMPLETED', TIMESTAMPTZ '2026-06-17 08:00:00+07')
),
params AS (
    SELECT
        TIMESTAMPTZ '2026-06-01 00:00:00+07' AS cohort_start,
        TIMESTAMPTZ '2026-07-01 00:00:00+07' AS cohort_end,
        TIMESTAMPTZ '2026-08-10 09:00:00+07' AS data_as_of
),
-- Chỉ giữ đơn thực sự hoàn tất và có khóa khách không NULL.
completed_orders AS (
    SELECT order_id, customer_id, completed_at
    FROM rental_orders
    WHERE status = 'COMPLETED'
      AND completed_at IS NOT NULL
      AND customer_id IS NOT NULL
),
-- Tìm đơn hoàn tất đầu tiên trên TOÀN BỘ lịch sử.
first_completed AS (
    SELECT
        customer_id,
        MIN(completed_at) AS first_completed_at
    FROM completed_orders
    GROUP BY customer_id
),
-- Cohort phải có khách trong bảng master và đủ 30 ngày theo dõi.
cohort AS (
    SELECT
        c.customer_id,
        c.source_channel,
        f.first_completed_at
    FROM first_completed AS f
    JOIN customers AS c
      ON c.customer_id = f.customer_id
    CROSS JOIN params AS p
    WHERE f.first_completed_at >= p.cohort_start
      AND f.first_completed_at <  p.cohort_end
      AND f.first_completed_at + INTERVAL '30 days' <= p.data_as_of
),
classified AS (
    SELECT
        c.customer_id,
        c.source_channel,
        c.first_completed_at,
        EXISTS (
            SELECT 1
            FROM completed_orders AS r
            WHERE r.customer_id = c.customer_id
              AND r.completed_at > c.first_completed_at
              AND r.completed_at
                    <= c.first_completed_at + INTERVAL '30 days'
        ) AS returned_30d
    FROM cohort AS c
)
SELECT
    COUNT(*) AS cohort_customers,
    COUNT(*) FILTER (WHERE returned_30d) AS returned_customers,
    COUNT(*) FILTER (WHERE NOT returned_30d) AS not_returned_customers,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE NOT returned_30d)
        / NULLIF(COUNT(*), 0), 2
    ) AS not_returned_pct
FROM classified;
~~~

**Đầu ra mong đợi:**

| cohort_customers | returned_customers | not_returned_customers | not_returned_pct |
| ---: | ---: | ---: | ---: |
| **8** | **3** | **5** | **62,50** |

### Lấy danh sách khách chưa quay lại

Để in **danh sách khách**, giữ nguyên toàn bộ các CTE của truy vấn trên và **thay phần SELECT cuối** bằng:

~~~sql
SELECT
    customer_id,
    source_channel,
    first_completed_at
FROM classified
WHERE NOT returned_30d
ORDER BY customer_id;
~~~

Kết quả dự kiến có **C102, C103, C106, C107, C108** theo thứ tự. Câu lệnh rút gọn này là phần tiếp nối của CTE trong ví dụ tự chứa, **không phải câu SQL độc lập** nếu chỉ sao chép riêng đoạn SELECT.

### Viết NOT EXISTS trực tiếp thay vì cờ EXISTS

Có thể bỏ CTE classified nếu mục tiêu chỉ là lọc:

~~~sql
-- Dùng các CTE completed_orders và cohort đã định nghĩa ở trên.
SELECT
    c.customer_id,
    c.source_channel,
    c.first_completed_at
FROM cohort AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM completed_orders AS r
    WHERE r.customer_id = c.customer_id
      AND r.completed_at > c.first_completed_at
      AND r.completed_at <= c.first_completed_at + INTERVAL '30 days'
)
ORDER BY c.customer_id;
~~~

Đây là mẫu **anti-join bằng NOT EXISTS**. Nó biểu diễn trực tiếp điều kiện phủ định của bài toán: **không tồn tại đơn quay lại hợp lệ trong cửa sổ**.

## 6. Vì sao phải tách tập “đơn đủ điều kiện” và “khách thuộc cohort”?

Một sai lầm phổ biến là lọc **đơn hoàn tất tháng 6** trước khi tìm đơn đầu:

~~~sql
-- SAI nếu cần đơn đầu trong toàn bộ lịch sử của khách:
SELECT customer_id, MIN(completed_at)
FROM rental_orders
WHERE status = 'COMPLETED'
  AND completed_at >= TIMESTAMPTZ '2026-06-01 00:00:00+07'
  AND completed_at <  TIMESTAMPTZ '2026-07-01 00:00:00+07'
GROUP BY customer_id;
~~~

Câu SQL này chỉ tìm **đơn hoàn tất đầu tiên trong tháng 6**, không chứng minh đó là **đơn đầu đời**. Một khách thuê từ tháng 3 rồi lại thuê tháng 6 sẽ bị nhầm thành khách mới.

Quy trình đúng:

1. Từ lịch sử hoàn tất đầy đủ, xác định **first_completed_at trên tất cả các kỳ**.
2. Chỉ **sau đó** lọc những khách có first_completed_at trong tháng 6.
3. Kiểm tra mỗi khách có đủ cửa sổ **30 ngày sau đơn đầu**.
4. Trên cùng lịch sử hoàn tất, tìm đơn tiếp theo ở đúng cửa sổ.
5. Giữ khách **không có đơn phù hợp** bằng NOT EXISTS.

Nếu lịch sử chỉ bắt đầu từ ngày khởi chạy hệ thống mới, phải ghi rõ giới hạn **left truncation**: một khách có đơn cũ trước thời điểm thu thập sẽ không được nhận diện là khách đã từng thuê. Có thể cần nhập lịch sử cũ hoặc đổi định nghĩa cohort thành “đơn hoàn tất đầu tiên **quan sát được** kể từ ngày X” và không gọi đó là khách thuê lần đầu toàn đời.

**Không đánh đồng** khách chưa quay lại với khách không có tài khoản, không mở ứng dụng, không thanh toán hoặc churn dài hạn. Bài chỉ đo **không có đơn COMPLETED tiếp theo trong 30 ngày**, theo tập dữ liệu và quy tắc đã chốt.

## 7. Kiểm tra khóa thiếu, khóa mồ côi và khóa trùng

NOT EXISTS không thể sửa sự thiếu hụt định danh. Nếu một đơn quay lại có customer_id NULL, truy vấn con không thể nối nó với khách thật; người đó có thể bị phân loại sai thành “chưa quay lại”. Vì vậy phải kiểm tra chất lượng khóa **trước khi tin danh sách kết quả**.

### 7.1. Đơn thiếu customer_id

~~~sql
SELECT
    order_id,
    status,
    completed_at
FROM rental_orders
WHERE customer_id IS NULL
ORDER BY order_id;
~~~

Với bộ mẫu, kết quả là **R017**. Đơn này **không nên được coi là một khách mới**, cũng không nên tự gán về một customer_id dựa trên trùng ngày, số tiền hay kênh.

Trong môi trường thực, có thể dùng quy trình liên kết danh tính đã được phê duyệt để sửa khóa; mỗi phép khôi phục định danh cần bằng chứng và lịch sử kiểm toán. Nếu không đủ bằng chứng, giữ trạng thái **UNRESOLVED** và báo mức ảnh hưởng tới KPI.

### 7.2. Đơn trỏ tới khách không tồn tại (orphan key)

~~~sql
SELECT
    o.order_id,
    o.customer_id,
    o.status,
    o.completed_at
FROM rental_orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.customer_id IS NULL
ORDER BY o.order_id;
~~~

Bộ mẫu trả về **R018 / C999**. Điều kiện **o.customer_id IS NOT NULL** tách **khóa mồ côi** khỏi **khóa NULL**. Điều kiện **c.customer_id IS NULL** là dấu hiệu không tìm được bản ghi phù hợp phía customers, với giả định customer_id của customers là khóa chính **không NULL**.

Một orphan có thể do tải dữ liệu bảng khách chưa đủ, thứ tự đồng bộ, xóa khách hoặc lỗi tích hợp. Không được tự khẳng định mọi orphan là đơn gian lận hay “khách không tồn tại về mặt nghiệp vụ”.

### 7.3. Thống kê vấn đề khóa trong một lần

~~~sql
SELECT
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (
        WHERE o.customer_id IS NULL
    ) AS null_customer_key,
    COUNT(*) FILTER (
        WHERE o.customer_id IS NOT NULL
          AND c.customer_id IS NULL
    ) AS orphan_customer_key
FROM rental_orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id;
~~~

Đầu ra mong đợi là **18 đơn, 1 khóa NULL, 1 khóa mồ côi**. Truy vấn này giả định bảng customers đã được kiểm tra khóa duy nhất; nếu customers trùng customer_id, phép JOIN có thể nhân số dòng và khiến tổng 18 không còn chính xác.

Nếu chỉ kiểm tra **đơn COMPLETED**, bộ mẫu cũng có **1 NULL và 1 orphan**; khi báo tỷ lệ lỗi cần ghi rõ mẫu số dùng **toàn bộ đơn** hay chỉ đơn hoàn tất.

### 7.4. Kiểm tra khóa trùng và đơn mất khóa định danh

~~~sql
-- Bảng khách: customer_id phải duy nhất và không NULL.
SELECT customer_id, COUNT(*) AS row_count
FROM customers
GROUP BY customer_id
HAVING customer_id IS NULL OR COUNT(*) > 1;

-- Bảng đơn: một order_id phải có một dòng trong snapshot hiện tại.
SELECT order_id, COUNT(*) AS row_count
FROM rental_orders
GROUP BY order_id
HAVING order_id IS NULL OR COUNT(*) > 1;
~~~

Nếu hai bảng sử dụng **khóa chính và khóa ngoại đúng nghĩa**, cơ sở dữ liệu giao dịch có thể ngăn phần lớn lỗi này. Tuy nhiên, trong kho phân tích, dữ liệu CDC, bảng lịch sử hoặc lúc đồng bộ chưa xong, vẫn có thể có bản ghi trùng, bản ghi NULL hoặc tham chiếu thiếu. Quy tắc cần được kiểm tra tại **lớp dữ liệu thực sự dùng cho KPI**.

**Không khắc phục bằng COALESCE(customer_id, 'UNKNOWN') rồi coi mọi đơn NULL thuộc cùng một khách.** Cách đó biến nhiều khách không xác định thành một người giả và làm hỏng đếm distinct, lịch sử quay lại và mọi phép so sánh.

## 8. Bẫy NULL: NOT IN khác NOT EXISTS

Hai cách viết sau **không tương đương** khi truy vấn con có thể trả về NULL.

### 8.1. NOT IN có thể trả kết quả rỗng bất ngờ

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM rental_orders AS o
    WHERE o.status = 'COMPLETED'
);
~~~

Với tập mẫu, truy vấn con chứa **NULL** do đơn R017. Khi xét một customer_id không khớp với bất kỳ giá trị khác NULL nào, biểu thức **NOT IN** có kết quả **UNKNOWN** thay vì TRUE. Trong WHERE, cả FALSE và UNKNOWN đều **không được giữ lại**. Vì thế truy vấn có thể trả về **0 khách**, dù nhiều khách không khớp với tập đang kiểm tra.

Lưu ý: SQL này còn sai mục đích kinh doanh vì chưa có cohort và cửa sổ 30 ngày. Nó chỉ dùng để **minh họa bẫy NULL**.

Để thấy lỗi một cách không phụ thuộc việc các khách mẫu đều đã có ít nhất một đơn đầu, giả sử xét khóa thử **C200**, vốn không xuất hiện ở bảng đơn:

~~~sql
SELECT
    'C200' NOT IN (
        SELECT customer_id
        FROM rental_orders
        WHERE status = 'COMPLETED'
    ) AS not_in_result,
    NOT EXISTS (
        SELECT 1
        FROM rental_orders
        WHERE status = 'COMPLETED'
          AND customer_id = 'C200'
    ) AS not_exists_result;
~~~

Vì truy vấn con của NOT IN chứa **NULL** từ R017, **not_in_result là NULL/UNKNOWN**, còn **not_exists_result là TRUE**. Khóa C200 chỉ là giá trị minh họa logic, **không được thêm vào cohort** hay suy ra là một khách thật trong tập dữ liệu.

### 8.2. NOT EXISTS xét quan hệ theo từng khách

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM rental_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'COMPLETED'
);
~~~

Dòng có **o.customer_id NULL** không thỏa điều kiện **o.customer_id = c.customer_id** cho một khóa khách hợp lệ. Vì vậy sự hiện diện của NULL trong bảng đơn **không làm toàn bộ kết quả NOT EXISTS trở thành UNKNOWN** như NOT IN.

Câu SQL này cũng mới chỉ kiểm tra “không có đơn hoàn tất bất kỳ”, chưa phải định nghĩa chưa quay lại 30 ngày. Muốn trả lời bài toán cần **cột first_completed_at và điều kiện thời gian** trong mục 5.

### 8.3. Có thể làm NOT IN an toàn hơn không?

Có thể thêm **customer_id IS NOT NULL** vào truy vấn con và bảo đảm giá trị phía ngoài cũng không NULL. Tuy nhiên, phải giữ nhiều giả định và vẫn dễ sai với khóa nhiều cột hoặc ràng buộc thời gian theo từng khách. Đối với bài toán “không tồn tại đơn phù hợp với khách đang xét”, **NOT EXISTS thường thể hiện đúng ý và xử lý NULL dễ kiểm soát hơn**.

**Điểm then chốt:** NOT EXISTS **không làm dữ liệu khóa thiếu trở thành dữ liệu tốt**. Nó chỉ tránh một bẫy trong logic SQL. Đơn có customer_id NULL vẫn chưa thể được gắn chính xác vào khách nào, do đó kết quả cần đi kèm báo cáo chất lượng khóa.

## 9. So sánh NOT EXISTS với LEFT JOIN ... IS NULL

Một anti-join đôi khi cũng được viết bằng **LEFT JOIN**:

~~~sql
-- Chỉ là phần SELECT; cần các CTE cohort và completed_orders.
SELECT
    c.customer_id,
    c.first_completed_at
FROM cohort AS c
LEFT JOIN completed_orders AS r
  ON r.customer_id = c.customer_id
 AND r.completed_at > c.first_completed_at
 AND r.completed_at <= c.first_completed_at + INTERVAL '30 days'
WHERE r.order_id IS NULL
ORDER BY c.customer_id;
~~~

Ý tưởng:

1. Giữ mọi khách trong cohort bằng LEFT JOIN.
2. Nếu có đơn quay lại hợp lệ, cột r.order_id có giá trị.
3. Nếu **không có** bản ghi ghép, các cột phía r là NULL.
4. WHERE **r.order_id IS NULL** chọn những khách không ghép được.

Với giả định r.order_id là khóa chính **không NULL**, phép anti-join này có thể cho cùng danh sách với NOT EXISTS.

### Lỗi phổ biến: đưa điều kiện của bảng phải xuống WHERE

~~~sql
-- SAI: điều kiện r.status trong WHERE làm mất các hàng không ghép.
SELECT c.customer_id
FROM cohort AS c
LEFT JOIN rental_orders AS r
  ON r.customer_id = c.customer_id
WHERE r.status = 'COMPLETED'
  AND r.order_id IS NULL;
~~~

Nếu không có bản ghi ghép, **r.status NULL** nên điều kiện **r.status = 'COMPLETED'** không đúng. Nếu có bản ghi ghép với status COMPLETED, r.order_id lại không NULL. Vì vậy truy vấn này không thể hiện mục tiêu anti-join và có thể trả về rỗng.

Khi dùng LEFT JOIN để tìm **không có bản ghi phù hợp**, đặt các điều kiện của bản ghi phải (trạng thái, thời gian, loại sự kiện) vào **ON**, rồi kiểm tra một cột khóa phía phải **không NULL theo hợp đồng dữ liệu** trong WHERE.

**Lợi ích của NOT EXISTS:** điều kiện tìm đơn quay lại được gom trong một truy vấn con tương quan, tránh nhiều lỗi đặt điều kiện JOIN và ít rủi ro nhân dòng khi một khách có nhiều đơn.

## 10. Các tình huống biên cần kiểm tra

| Tình huống | Cách xử lý theo định nghĩa bài | Vì sao? |
| --- | --- | --- |
| Khách có đơn PENDING sau đơn đầu | Vẫn **chưa quay lại** theo KPI này | Chưa có đơn thuê hoàn tất |
| Khách có đơn CANCELLED sau đơn đầu | Vẫn **chưa quay lại** | Không xem hủy là thuê hoàn tất |
| Khách hoàn tất đơn khác 2 giờ sau đơn đầu | **Đã quay lại** | Thỏa \(t_2>t_1\), dù cùng ngày |
| Khách hoàn tất lại đúng thời điểm \(t_1+30\) ngày | **Đã quay lại** | Mốc cuối được bao gồm bằng \(\le\) |
| Khách hoàn tất lại sau 31 ngày | **Chưa quay lại trong 30 ngày** | Có quay lại sau cửa sổ không thay đổi KPI 30 ngày |
| Khách đầu đời ở tháng 5, có đơn tháng 6 | **Không thuộc cohort tháng 6** | Cohort là tháng của đơn đầu, không phải tháng có bất kỳ đơn nào |
| Khách vừa hoàn tất đơn đầu hôm qua | **Chưa đủ điều kiện đánh giá** | Cửa sổ 30 ngày chưa chín |
| Đơn quay lại có customer_id NULL | **Không ghép được**, phải điều tra | Không thể suy danh tính từ NULL |
| Đơn quay lại có khóa trỏ tới khách không có trong master | **Cảnh báo orphan** | Có thể thiếu đồng bộ master hoặc lỗi khóa |
| Một khách có ba đơn quay lại hợp lệ | Tính **một khách đã quay lại** | KPI ở cấp người, EXISTS chỉ xét có hay không |
| Hai đơn hoàn tất cùng một timestamp | **Chưa rõ thứ tự** nếu thời gian không đủ chính xác | Cần quy tắc tie-break hoặc dữ liệu sự kiện chính xác hơn |

### Trùng timestamp và mã định danh đơn

Truy vấn ở mục 5 dùng **MIN(completed_at)** làm thời điểm đầu và tìm đơn với **completed_at lớn hơn**. Điều này phù hợp với mẫu giả định vì mỗi khách có các thời điểm hoàn tất phân biệt.

Nếu hai đơn có cùng completed_at, phải làm rõ mục đích:

- Nếu xem “quay lại” là **lần hoạt động độc lập sau lần đầu**, hai bản ghi cùng timestamp có thể không đủ chứng minh thứ tự.
- Nếu dữ liệu có thứ tự sự kiện đáng tin cậy, có thể xác định **đơn đầu bằng ROW_NUMBER()** theo completed_at và một khóa thứ tự có ý nghĩa. **order_id dạng chữ tự nó không chứng minh thứ tự nghiệp vụ**.
- Có thể kiểm tra nhóm (customer_id, completed_at) có **COUNT(*) > 1** để tìm bản ghi cần rà soát.

Không tự đếm bản sao hoặc đơn hoàn tất cùng giây thành lượt quay lại nếu chưa có quy tắc được phê duyệt.

## 11. Phân tích theo kênh: không đánh đồng mô tả với tác động

Danh sách chưa quay lại có thể được tổng hợp theo **source_channel** trong bảng khách. Kết quả mẫu:

| Kênh thu hút | Khách cohort | Đã quay lại | Chưa quay lại | Tỷ lệ chưa quay lại |
| --- | ---: | ---: | ---: | ---: |
| organic | 4 | 2 | 2 | 50% |
| paid | 4 | 1 | 3 | 75% |
| **Tổng** | **8** | **3** | **5** | **62,5%** |

Để tính theo kênh, dùng phần CTE **classified** của truy vấn hoàn chỉnh ở mục 5 rồi **thay SELECT cuối**:

~~~sql
SELECT
    COALESCE(source_channel, 'unknown') AS channel,
    COUNT(*) AS cohort_customers,
    COUNT(*) FILTER (WHERE returned_30d) AS returned_customers,
    COUNT(*) FILTER (WHERE NOT returned_30d) AS not_returned_customers,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE NOT returned_30d)
        / NULLIF(COUNT(*), 0), 2
    ) AS not_returned_pct
FROM classified
GROUP BY COALESCE(source_channel, 'unknown')
ORDER BY channel;
~~~

Đây là **so sánh mô tả** trên mẫu giả định nhỏ. Không được kết luận “kênh paid gây ra tỷ lệ chưa quay lại cao hơn” vì nguồn khách, loại sản phẩm, giá và đặc điểm nhu cầu có thể khác nhau. Nếu muốn đánh giá tác động của **chiến dịch nhắc thuê lại**, cần thiết kế đối chứng hoặc thử nghiệm phù hợp, định trước KPI và phân tích độ bất định.

### Sử dụng cho vận hành

- Nếu danh sách dùng để **chăm sóc khách**, cần kiểm tra khách có đồng ý nhận liên hệ, đã nhận chiến dịch khác hay đã có trạng thái hỗ trợ đặc biệt chưa.
- Nếu phân khúc paid có tỷ lệ chưa quay lại cao hơn, đó là **tín hiệu điều tra** chứ không phải lý do tự động tăng ngân sách hoặc gán nguyên nhân.
- Nếu đơn thiếu khóa tập trung ở một kênh, so sánh theo kênh có thể bị **thiên lệch đo lường**; trước tiên cần xử lý nguyên nhân tracking/đồng bộ.

## 12. Tối ưu hóa NOT EXISTS trên dữ liệu lớn

Khi bảng rental_orders có hàng triệu dòng, việc tìm đơn tiếp theo cần truy vấn đủ hiệu quả mà vẫn giữ đúng định nghĩa.

**Gợi ý kỹ thuật:**

1. **Lọc trạng thái và thời gian đúng từ đầu:** chỉ đưa đơn COMPLETED với completed_at hợp lệ vào dữ liệu dùng để tìm hành vi quay lại.
2. **Chỉ chọn những cột cần dùng:** order_id, customer_id, completed_at; tránh mang thông tin khách nhạy cảm không cần thiết vào danh sách.
3. **Có chỉ mục theo khách và thời gian:** điều kiện tương quan tìm đơn của một khách trong cửa sổ thời gian.
4. **Tránh nhân dòng do JOIN 1–n:** nếu chỉ cần biết có đơn hay không, dùng EXISTS/NOT EXISTS thay vì JOIN rồi GROUP BY tùy tiện.
5. **Cân nhắc bảng đơn đã chuẩn hóa:** mỗi order_id một dòng, status nhất quán tại một snapshot.
6. **Sử dụng kế hoạch thực thi:** xem EXPLAIN/EXPLAIN ANALYZE trên môi trường phù hợp; không giả định NOT EXISTS luôn nhanh hơn LEFT JOIN ở mọi hệ quản trị.
7. **Giới hạn quyền truy cập:** chỉ dùng cột thực sự cần cho bài toán, vì dữ liệu khách hàng có thể nhạy cảm.

Ví dụ chỉ mục hỗ trợ PostgreSQL, **chỉ mang tính minh họa DDL**:

~~~sql
CREATE INDEX idx_rental_orders_completed_customer_time
ON rental_orders (customer_id, completed_at)
WHERE status = 'COMPLETED'
  AND completed_at IS NOT NULL;
~~~

Trong hệ thống thực, cần đánh giá kích thước bảng, tần suất ghi/cập nhật, phân vùng và chiến lược chỉ mục sẵn có trước khi tạo thêm chỉ mục. Không tự chạy DDL trên môi trường sản xuất chỉ vì ví dụ bài học.

### Bẫy hiệu năng liên quan đến thời gian

Tránh lọc toàn bộ tập đơn rồi dùng phép chuyển DATE trên cột ở mọi điều kiện nếu có thể so trực tiếp timestamp. Với dữ liệu phân vùng theo ngày, điều kiện thời gian nửa mở thường giúp hệ tối ưu loại trừ phân vùng tốt hơn. Đồng thời, **đừng lọc lịch sử đơn chỉ còn tháng 6 trước khi tính first_completed_at**; làm vậy có thể nhanh hơn nhưng sai nghiệp vụ.

## 13. Các phép đối soát trước khi báo cáo

Một danh sách chưa quay lại chỉ đáng tin khi tổng số và các nhóm được đối soát.

| Kiểm tra | Kỳ vọng với bộ mẫu | Nguy cơ nếu không đạt |
| --- | --- | --- |
| Số khóa trong customers | **9** ID duy nhất, không NULL | Trùng người hoặc không có định danh |
| Số order_id | **18** đơn, không trùng | Đếm lặp đơn hoặc mất dữ liệu |
| Đơn COMPLETED | **16** | Quy tắc trạng thái thiếu hoặc sai nguồn |
| Completed thiếu customer_id | **1** (R017) | Không nối được hành vi khách |
| Completed có customer_id không tồn tại | **1** (R018) | Thiếu master hoặc quan hệ khóa lỗi |
| Khách có đơn đầu trong tháng 6 và đủ 30 ngày | **8** | Sai cohort, thiếu lịch sử hoặc chưa trưởng thành |
| Đã quay lại 30 ngày | **3** | Nhầm đơn đầu với đơn quay lại |
| Chưa quay lại 30 ngày | **5** | Sai khoảng thời gian hoặc tính CANCELLED/PENDING |
| Đối soát cohort | \(8=3+5\) | Phân loại bỏ sót hoặc nhân dòng |
| Đối soát phân khúc | \(4+4=8\) và \(2+3=5\) chưa quay lại | Nhóm chồng lấn/mã thiếu |
| Danh sách chưa quay lại | C102, C103, C106, C107, C108 | Thiếu khóa hay điều kiện khác giữa hai truy vấn |

### Kiểm tra trạng thái COMPLETED nhưng thiếu thời điểm hoàn tất

~~~sql
SELECT
    COUNT(*) AS completed_without_timestamp
FROM rental_orders
WHERE status = 'COMPLETED'
  AND completed_at IS NULL;
~~~

Kỳ vọng **0** trong mẫu. Nếu số này khác 0 ở dữ liệu thật, việc loại những đơn ấy khỏi completed_orders có thể khiến khách bị xếp nhầm. Cần kiểm tra nguồn, không chỉ bỏ bản ghi im lặng.

### Kiểm tra đơn đầu trùng timestamp

~~~sql
SELECT
    customer_id,
    completed_at,
    COUNT(*) AS n_orders
FROM rental_orders
WHERE status = 'COMPLETED'
  AND customer_id IS NOT NULL
  AND completed_at IS NOT NULL
GROUP BY customer_id, completed_at
HAVING COUNT(*) > 1;
~~~

Kỳ vọng **không có hàng nào** trong mẫu. Nếu có, xem xét chất lượng timestamp, trùng bản ghi hoặc các đơn độc lập có cùng thời điểm trước khi định nghĩa thứ tự.

### Ghi nhận giới hạn chất lượng dữ liệu

Khi phát hành KPI, có thể báo:

> Cohort tháng 6 có 8 khách định danh hợp lệ và đủ 30 ngày theo dõi; 5 khách chưa hoàn tất lượt thuê tiếp trong cửa sổ 30 ngày, tương đương 62,5%. Bản nguồn còn 1 đơn hoàn tất có khóa khách NULL và 1 đơn tham chiếu đến khách không có trong bảng master; hai trường hợp được cách ly để đối soát. Kết quả có thể thay đổi nếu sửa các khóa thiếu và xác nhận chúng liên quan tới khách trong cohort.

**Không kết luận rằng hai đơn lỗi khóa chắc chắn làm thay đổi kết quả 5/8.** Có thể chúng không thuộc khách nào trong cohort; phải tìm bằng chứng trước khi điều chỉnh.

## 14. Các lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Dùng NOT IN với tập customer_id có NULL | Có thể trả kết quả rỗng sai | Dùng NOT EXISTS với điều kiện tương quan; vẫn báo lỗi khóa |
| Đặt điều kiện thời gian của bảng phải trong WHERE sau LEFT JOIN | Biến mất hàng không khớp | Đặt điều kiện bản ghi phải trong ON; hoặc dùng NOT EXISTS |
| Tìm MIN(completed_at) chỉ ở tháng 6 | Khách cũ bị coi là mới | Tính đơn đầu từ lịch sử hoàn tất đủ dài |
| Tính PENDING hoặc CANCELLED là quay lại | Tỷ lệ quay lại bị tăng | Chỉ xét hành vi được định nghĩa, ở đây là COMPLETED |
| Xếp khách mới hoàn tất hôm qua vào nhóm không quay lại | Tỷ lệ chưa quay lại bị phóng đại | Chỉ đánh giá cohort đã đủ 30 ngày |
| Quên điều kiện t2 > t1 | Đơn đầu có thể được tính là lượt quay lại | Đặt điều kiện thứ tự thời gian |
| JOIN đơn hàng rồi COUNT(*) | Một khách có nhiều đơn bị nhân dòng | Dùng EXISTS hoặc distinct ở đúng grain |
| COALESCE khóa NULL thành một khách giả | Hỏng lịch sử và distinct | Giữ NULL, cách ly và điều tra nguồn |
| Bỏ orphan mà không cảnh báo | Không rõ tỷ lệ bao phủ dữ liệu | Báo số lỗi khóa và đối soát master |
| Chỉ dùng bảng trạng thái hiện tại cho báo cáo lịch sử | Kết quả kỳ cũ đổi khi trạng thái bị sửa | Lưu snapshot/phiên bản dữ liệu đã chốt |
| Gộp dữ liệu từ nhiều nguồn chưa cùng mốc | Thiếu/hơn đơn quay lại | Kiểm tra watermark và phiên bản từng nguồn |
| Dùng DISTINCT để che mọi lỗi JOIN | Có thể che nhân dòng nhưng không sửa số tiền/timing | Khôi phục grain và quan hệ khóa thật |
| Gọi “khách không quay lại 30 ngày” là “khách đã churn” | Diễn giải vượt dữ liệu | Ghi đúng hành vi, kỳ và giới hạn suy luận |

## 15. Bài tập thực hành

### Đề bài

Dùng bộ dữ liệu giả định ở mục 3 và giả định snapshot đã chốt ở **10/08/2026 09:00 +07**. Định nghĩa quay lại là **ít nhất một đơn COMPLETED khác trong vòng 30 ngày sau đơn đầu**.

1. Viết điều kiện SQL để tìm đơn hoàn tất đầu tiên **trên toàn bộ lịch sử** của từng khách.
2. Viết NOT EXISTS để lấy danh sách khách trong cohort tháng 6 **chưa quay lại**.
3. Nêu chính xác **5 customer_id** trong danh sách.
4. Tính số khách đã quay lại, chưa quay lại và tỷ lệ chưa quay lại.
5. Khách C103 có R006 hoàn tất ngày 10/07. Tại sao vẫn thuộc danh sách chưa quay lại 30 ngày?
6. Khách C108 có một đơn PENDING tháng 7. Tại sao không được tính đã quay lại?
7. Đơn R017 và R018 gặp hai loại lỗi khóa nào? Có được cộng chúng vào số khách chưa quay lại không?
8. Một truy vấn dùng NOT IN trên customer_id của mọi đơn hoàn tất và trả kết quả rỗng. Giải thích cơ chế lỗi.
9. Nếu dữ liệu nguồn bị cắt, chỉ còn lịch sử từ 01/06/2026, việc chọn “đơn đầu” có còn chắc chắn đúng không?
10. Nếu muốn đo **khách mở ứng dụng trở lại** thay vì thuê lại hoàn tất, bạn cần thay đổi phần dữ liệu và định nghĩa nào?

### Tự đối chiếu

1. Từ các đơn **COMPLETED, completed_at không NULL, customer_id hợp lệ**, lấy **MIN(completed_at)** theo customer_id trên **toàn lịch sử**, rồi mới lọc cohort tháng 6.
2. Dùng NOT EXISTS tương quan theo customer_id, chỉ xét đơn COMPLETED với **completed_at lớn hơn lần đầu** và **không quá lần đầu + 30 ngày**.
3. **C102, C103, C106, C107, C108**.
4. Cohort **8**, đã quay lại **3**, chưa quay lại **5**; tỷ lệ chưa quay lại **62,5%**.
5. R006 xảy ra **sau 30 ngày** tính từ 07/06 11:00; khách có quay lại sau đó nhưng vẫn **không quay lại trong cửa sổ 30 ngày**.
6. PENDING không thỏa định nghĩa **thuê hoàn tất**; nếu KPI là **đặt đơn mới** thì phải định nghĩa khác.
7. R017 **customer_id NULL**; R018 có **orphan key C999**. Chưa đủ danh tính và bằng chứng nên **không** cộng thành hai khách chưa quay lại.
8. NULL trong tập của NOT IN khiến kết quả đối với khóa không khớp có thể là **UNKNOWN**, và WHERE loại UNKNOWN.
9. **Không.** Có thể khách từng hoàn tất đơn trước 01/06 mà dữ liệu đã mất; cần lịch sử đầy đủ hoặc đổi tên cohort theo dữ liệu quan sát.
10. Cần bảng **session/app event** có định danh khách, event time, quy tắc ghép danh tính và định nghĩa “mở ứng dụng hợp lệ”; vẫn phải kiểm tra khóa, thời gian và trưởng thành cohort.

## 16. Checklist trước khi dùng danh sách cho quyết định

~~~text
ĐỊNH NGHĨA
[ ] “Quay lại” là thuê hoàn tất, đặt đơn hay hoạt động ứng dụng?
[ ] Đơn đầu được tìm từ lịch sử đủ dài, không chỉ kỳ báo cáo.
[ ] Đã chốt cohort, timezone, khoảng đầu/cuối và cửa sổ 30 ngày.
[ ] Mỗi khách đã đủ thời gian quan sát hoặc được ghi chưa trưởng thành.

KHÓA VÀ ĐỘ HẠT
[ ] customers.customer_id không NULL, không trùng.
[ ] rental_orders.order_id không NULL, không trùng trong snapshot.
[ ] Đã kiểm tra đơn có customer_id NULL và orphan key.
[ ] Đã kiểm tra completed_at NULL và các timestamp trùng.
[ ] Không COALESCE khóa thiếu thành một khách giả.
[ ] Mỗi khách được đếm một lần, dù có nhiều đơn tiếp.

TRUY VẤN
[ ] NOT EXISTS tương quan theo customer_id đúng.
[ ] Chỉ dùng status COMPLETED cho hành vi quy ước.
[ ] Điều kiện thời gian sau đơn đầu và trong cửa sổ được nêu rõ.
[ ] Không dùng NOT IN với tập chứa NULL.
[ ] Không làm hỏng LEFT JOIN anti bằng điều kiện WHERE sai.
[ ] Dữ liệu lấy từ cùng phiên bản nguồn/snapshot.

ĐỐI SOÁT VÀ KHUYẾN NGHỊ
[ ] Cohort = đã quay lại + chưa quay lại.
[ ] Danh sách customer_id khớp tổng hợp và phân khúc.
[ ] Lỗi khóa được báo riêng; không tự suy hành vi thiếu định danh.
[ ] Có mô tả giới hạn suy luận và tác động đến KPI.
[ ] Nếu triển khai can thiệp, kiểm tra quyền liên hệ và thiết kế đánh giá tác động.
~~~

**Ghi nhớ:** **NOT EXISTS** giúp tìm chính xác các khách **không có** đơn quay lại thỏa điều kiện khi cohort, trạng thái và cửa sổ thời gian đã được định nghĩa rõ. Nhưng một truy vấn đúng logic vẫn có thể cho kết quả sai nếu **khóa khách hàng bị thiếu, khóa mồ côi, dữ liệu lịch sử không đầy đủ hoặc cohort chưa đủ 30 ngày theo dõi**. Luôn kiểm tra và báo cáo các lỗi khóa trước khi biến danh sách “chưa quay lại” thành kết luận kinh doanh.
