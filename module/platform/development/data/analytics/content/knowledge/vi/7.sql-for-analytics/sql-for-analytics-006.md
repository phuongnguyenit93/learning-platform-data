# Chọn COUNT(*), COUNT(cột) hay COUNT(DISTINCT cột) để đếm khách mua hàng

Một câu hỏi có vẻ đơn giản như **“Tháng này có bao nhiêu khách mua hàng?”** có thể cho ba kết quả khác nhau nếu chọn ba cách đếm SQL khác nhau. Nguyên nhân thường không nằm ở phép tính sai mà ở **đơn vị đang được đếm**: dòng dữ liệu, giá trị không thiếu hay khách hàng duy nhất.

Bài thuộc chương **SQL cho phân tích** trong học phần **DATA_ANALYTICS**. Học phần hướng tới việc chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu, dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ. Ở bài này, SQL được dùng để biến câu hỏi kinh doanh về lượng khách mua thành **chỉ số được định nghĩa chính xác, có thể kiểm tra và đối soát**.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích chính xác **COUNT(*)**, **COUNT(cột)** và **COUNT(DISTINCT cột)** xử lý bản ghi, giá trị trùng và **NULL** như thế nào.
2. Chọn phép đếm tương ứng với ba câu hỏi khác nhau: **bao nhiêu dòng/đơn**, **bao nhiêu đơn có mã khách**, **bao nhiêu khách duy nhất đã mua**.
3. Xác định **grain** (một dòng đại diện cho gì), điều kiện thế nào được xem là “mua” và mốc thời gian đo.
4. Tránh đếm phóng đại sau khi JOIN bảng đơn với bảng chi tiết sản phẩm hoặc bảng khác có quan hệ một-nhiều.
5. Nhận biết vì sao kết quả theo ngày/nhóm khách không luôn cộng được thành khách duy nhất của toàn kỳ.
6. Viết SQL đếm khách mua có kiểm tra dữ liệu thiếu, khóa trùng và so sánh với nguồn nghiệp vụ.

## 2. Bắt đầu bằng câu hỏi kinh doanh và đơn vị đếm

Giả sử doanh nghiệp có bảng **orders**, mỗi dòng tương ứng **một đơn hàng**. Ba yêu cầu dưới đây khác nhau:

| Câu hỏi | Thước đo mong muốn | Đơn vị đếm |
|---|---|---|
| “Có bao nhiêu đơn đã thanh toán?” | Tổng số đơn đáp ứng trạng thái thanh toán | **Đơn** |
| “Có bao nhiêu đơn đã thanh toán có gắn mã khách?” | Số dòng đơn có customer_id không NULL | **Đơn có định danh** |
| “Có bao nhiêu khách đã thanh toán ít nhất một đơn?” | Số customer_id khác nhau trong các đơn thanh toán | **Khách duy nhất** |

Nếu một khách thanh toán ba đơn, phép đếm đơn phải ghi **3**, còn phép đếm khách duy nhất chỉ ghi **1**. Nếu có đơn thanh toán nhưng thiếu mã khách, không thể mặc định biết đó là khách mới, khách cũ hay một người hoàn toàn khác.

Trước khi viết SQL, chốt bốn điều:

- **Ai là khách?** Một **customer_id** đại diện cho một khách hay một tài khoản? Người có nhiều tài khoản có được gộp theo định danh đã được phê duyệt không?
- **Thế nào là mua?** Đơn được tạo, đã thanh toán (**paid**), hoàn tất giao hàng, hay đã trừ hoàn tiền? Bài dùng trạng thái **paid** làm quy ước minh họa.
- **Trong thời gian nào?** Tháng thanh toán, tháng tạo đơn hay tháng giao hàng? Nếu hỏi “khách mua trong tháng”, thường cần mốc thời gian của **sự kiện mua được định nghĩa**, không tự động dùng ngày tạo đơn.
- **Dữ liệu ở cấp nào?** Một dòng/đơn, một dòng/sản phẩm trong đơn, một dòng/lần đổi trạng thái, hay một dòng/khách?

**Quy ước cho ví dụ:** “Khách mua trong tháng 11/2026” là **mã khách không NULL xuất hiện trong ít nhất một đơn có status = 'paid' và paid_at thuộc tháng 11/2026**. Một đơn của cùng khách lặp lại vẫn chỉ tính một khách. Trạng thái **paid** chỉ là quy ước của dữ liệu mẫu; trong hệ thống thực phải xem xét hủy, hoàn tiền, hoàn tất và quy định nghiệp vụ.

## 3. Ba biến thể COUNT khác nhau thế nào?

| Biểu thức | Đếm gì? | Có đếm giá trị NULL của cột không? | Có loại giá trị trùng không? |
|---|---|---|---|
| **COUNT(*)** | Số **dòng** trong tập kết quả sau FROM/JOIN/WHERE | **Có đếm dòng**, kể cả dòng có cột NULL | Không |
| **COUNT(customer_id)** | Số **dòng** có customer_id **không NULL** | Không | Không |
| **COUNT(DISTINCT customer_id)** | Số **giá trị customer_id khác nhau và không NULL** | Không | Có |

Trong SQL thông dụng, ba biểu thức này là các **hàm tổng hợp**. Nếu không có GROUP BY, kết quả là một số đếm trên toàn bộ tập dòng đã lọc; khi GROUP BY, chúng được tính **trong từng nhóm**.

### 3.1. COUNT(*) — đếm số dòng

~~~sql
SELECT COUNT(*) AS so_dong
FROM orders;
~~~

Nếu **orders** có tám dòng, kết quả là **8** dù một số trường của từng dòng bị NULL hay một khách xuất hiện nhiều lần.

~~~sql
SELECT COUNT(*) AS so_don_da_thanh_toan
FROM orders
WHERE status = 'paid';
~~~

Câu lệnh thứ hai đếm **số dòng của các đơn thanh toán**. Nó chỉ tương đương “số đơn” nếu bảng thực sự có **một dòng cho một đơn** hoặc đã loại bản ghi trùng theo quy tắc nghiệp vụ.

### 3.2. COUNT(cột) — đếm giá trị không NULL

~~~sql
SELECT COUNT(customer_id) AS so_don_co_ma_khach
FROM orders
WHERE status = 'paid';
~~~

Nếu một khách mua hai đơn, customer_id xuất hiện ở hai dòng và **cả hai đều được tính**. Câu này **không phải** phép đếm khách duy nhất.

Lưu ý:

- Giá trị **NULL** không được tính.
- Chuỗi rỗng **''** hoặc chuỗi chỉ chứa khoảng trắng **không tự động là NULL** trong nhiều hệ quản trị; nếu tồn tại, chúng có thể bị tính như mã khách hợp lệ cho đến khi chuẩn hóa và kiểm tra chất lượng. Một số hệ quản trị, chẳng hạn Oracle, có quy tắc riêng về chuỗi rỗng.
- **COUNT(1)** trong các trường hợp thông dụng đếm dòng giống **COUNT(*)** vì **1** không NULL; nó không thay thế **COUNT(DISTINCT customer_id)**.

### 3.3. COUNT(DISTINCT cột) — đếm giá trị duy nhất, bỏ NULL

~~~sql
SELECT COUNT(DISTINCT customer_id) AS so_khach_mua_duy_nhat
FROM orders
WHERE status = 'paid';
~~~

Nếu mã khách **C01** thanh toán ba đơn và **C02** thanh toán một đơn, phép đếm cho **2** khách. Một đơn có **customer_id IS NULL** không tạo thành “một khách chưa biết” trong kết quả; giá trị NULL bị bỏ qua.

**Không nên** dùng `COUNT(DISTINCT COALESCE(customer_id, 'UNKNOWN'))` để “bổ sung khách thiếu mã”. Cách này gộp mọi dòng thiếu mã thành **một mã giả**, dễ tạo kết luận sai. Khi cần đo khách không định danh, báo riêng **số đơn thiếu customer_id** và xác định chính sách định danh với nghiệp vụ.

### 3.4. Quan hệ giữa ba phép đếm

Trên **cùng một tập dòng** và cùng một cột, nếu không xét các giới hạn của hệ quản trị với kiểu dữ liệu đặc biệt:

\[
0 \leq \operatorname{COUNT(DISTINCT\ customer\_id)}
\leq \operatorname{COUNT(customer\_id)}
\leq \operatorname{COUNT(*)}.
\]

Ba số có thể bằng nhau nếu mọi dòng đều có mã khách khác nhau, không NULL. Chúng chênh nhau khi có **NULL** hoặc mã khách xuất hiện nhiều lần.

Chính vì vậy, khi dashboard ghi “Khách hàng: 6.000” nhưng chỉ dùng **COUNT(*)**, cần xem lại **tên KPI, đơn vị và cấp dữ liệu** trước khi bàn luận xu hướng.

## 4. Dữ liệu minh họa: tám đơn hàng, ba khách đã mua có định danh

Giả sử bảng **orders** chứa tám dòng dưới đây. Tất cả thời điểm **paid_at** trong ví dụ được biểu diễn ở **ngày UTC**; đơn chưa thanh toán chưa có paid_at. Đây là **dữ liệu giả định phục vụ học SQL**, không phải dữ liệu thực tế.

| order_id | customer_id | status | paid_at (UTC) | Số dòng hàng trong đơn |
|---|---|---|---|---:|
| O01 | C01 | paid | 2026-11-02 | 2 |
| O02 | C01 | paid | 2026-11-04 | 1 |
| O03 | C02 | paid | 2026-11-05 | 3 |
| O04 | C03 | cancelled | NULL | 1 |
| O05 | NULL | paid | 2026-11-07 | 1 |
| O06 | C04 | pending | NULL | 1 |
| O07 | C02 | paid | 2026-11-09 | 1 |
| O08 | C05 | paid | 2026-11-10 | 2 |

Cột **“Số dòng hàng trong đơn”** chỉ để chuẩn bị cho ví dụ JOIN sau; bảng orders vẫn có **tám dòng, mỗi dòng một đơn**.

Với **tất cả đơn, không lọc trạng thái**:

- **COUNT(*) = 8** vì có tám dòng đơn.
- **COUNT(customer_id) = 7** vì O05 không có mã khách.
- **COUNT(DISTINCT customer_id) = 5** vì các mã hiện diện là C01, C02, C03, C04, C05.

Với **chỉ đơn status = 'paid' trong tháng 11/2026**:

- Có **6 dòng đơn paid**: O01, O02, O03, O05, O07, O08.
- Có **5 đơn paid có mã khách**, vì O05 thiếu customer_id.
- Có **3 khách mua duy nhất có mã**: C01, C02, C05.

| Câu SQL trên tập đơn paid | Kết quả | Ý nghĩa |
|---|---:|---|
| **COUNT(*)** | **6** | Sáu đơn đã thanh toán |
| **COUNT(customer_id)** | **5** | Năm đơn đã thanh toán gắn mã khách |
| **COUNT(DISTINCT customer_id)** | **3** | Ba mã khách khác nhau đã thanh toán |

Có **một đơn paid thiếu mã khách**. Vì vậy, 3 chỉ là **số khách đã mua có thể xác định bằng customer_id**, không khẳng định toàn bộ khách thực tế chỉ có ba người.

### 4.1. SQL tự chạy trong PostgreSQL

Khối SQL dưới đây tự tạo dữ liệu mẫu bằng **CTE + VALUES** và trả về ba phép đếm; có thể chạy trong **PostgreSQL** mà không cần tạo bảng vật lý.

~~~sql
WITH orders (order_id, customer_id, status, paid_at) AS (
    VALUES
      ('O01', 'C01', 'paid',      DATE '2026-11-02'),
      ('O02', 'C01', 'paid',      DATE '2026-11-04'),
      ('O03', 'C02', 'paid',      DATE '2026-11-05'),
      ('O04', 'C03', 'cancelled', NULL::date),
      ('O05', NULL,  'paid',      DATE '2026-11-07'),
      ('O06', 'C04', 'pending',   NULL::date),
      ('O07', 'C02', 'paid',      DATE '2026-11-09'),
      ('O08', 'C05', 'paid',      DATE '2026-11-10')
)
SELECT
    COUNT(*) AS so_don_paid,
    COUNT(customer_id) AS so_don_paid_co_ma_khach,
    COUNT(DISTINCT customer_id) AS so_khach_mua_duy_nhat,
    COUNT(*) - COUNT(customer_id) AS so_don_paid_thieu_ma_khach
FROM orders
WHERE status = 'paid'
  AND paid_at >= DATE '2026-11-01'
  AND paid_at <  DATE '2026-12-01';
~~~

**Kết quả mong đợi:** `so_don_paid = 6`, `so_don_paid_co_ma_khach = 5`, `so_khach_mua_duy_nhat = 3`, `so_don_paid_thieu_ma_khach = 1`.

Ở hệ thống thực, **paid_at** thường là timestamp chứ không phải DATE. Khi phân tích theo ngày/tháng kinh doanh, cần thống nhất **múi giờ** trước khi đặt cận thời gian. Dùng khoảng **đầu kỳ bao gồm, cuối kỳ không bao gồm** (`>=` và `<`) để tránh đếm trùng thời điểm đúng giao ranh giữa các kỳ.

### 4.2. Nhìn từng khách để hiểu sự khác nhau

Để thấy vì sao năm đơn có mã khách chỉ ứng với ba khách, có thể nhóm theo customer_id:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS so_don_paid
FROM orders
WHERE status = 'paid'
  AND paid_at >= DATE '2026-11-01'
  AND paid_at <  DATE '2026-12-01'
  AND customer_id IS NOT NULL
GROUP BY customer_id
ORDER BY customer_id;
~~~

Câu lệnh này giả định **orders** là bảng thật có dữ liệu tương ứng ví dụ; khi muốn chạy độc lập, khai báo CTE **orders** như mục 4.1 trước câu SELECT.

| customer_id | so_don_paid |
|---|---:|
| C01 | 2 |
| C02 | 2 |
| C05 | 1 |

Tổng số đơn có mã là **2 + 2 + 1 = 5**; số hàng trong kết quả nhóm là **3**, tương ứng ba khách. Đó là cách kiểm tra trực quan khi còn nghi ngờ phép đếm DISTINCT.

## 5. Tránh đếm phóng đại sau JOIN một-nhiều

Một lỗi hay gặp khi làm SQL phân tích là JOIN **orders** (một dòng/đơn) với **order_items** (nhiều dòng/sản phẩm trong đơn). Sau JOIN, **grain thay đổi**: mỗi dòng kết quả đại diện cho một dòng sản phẩm trong đơn, không còn là một đơn.

Trong bộ dữ liệu minh họa:

- O01 có **2** dòng hàng;
- O02 có **1** dòng;
- O03 có **3** dòng;
- O05 có **1** dòng;
- O07 có **1** dòng;
- O08 có **2** dòng.

Chỉ xét sáu đơn paid, JOIN với các dòng hàng cho **2 + 1 + 3 + 1 + 1 + 2 = 10 dòng**.

~~~mermaid
flowchart LR
    A["orders: 6 đơn paid"] --> J["JOIN theo order_id"]
    B["order_items: mỗi đơn có 1-3 dòng hàng"] --> J
    J --> C["10 dòng sản phẩm trong đơn"]
    C --> D["COUNT(*) = 10 dòng"]
    C --> E["COUNT(DISTINCT order_id) = 6 đơn"]
    C --> F["COUNT(DISTINCT customer_id) = 3 khách có mã"]
~~~

### 5.1. Truy vấn dễ sai

~~~sql
-- Dễ sai nếu mục tiêu là đếm số ĐƠN:
SELECT COUNT(*) AS so_don
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.status = 'paid';
~~~

Trong ví dụ, truy vấn trả về **10**. Con số 10 là số **dòng kết quả sau JOIN**, không phải sáu đơn. Dùng **COUNT(o.order_id)** cũng vẫn cho **10**, vì cùng mã đơn được lặp trên mỗi dòng sản phẩm và không NULL.

### 5.2. Chọn cách đếm theo ý nghĩa

~~~sql
SELECT
    COUNT(*) AS so_dong_sau_join,
    COUNT(DISTINCT o.order_id) AS so_don_paid,
    COUNT(DISTINCT o.customer_id) AS so_khach_mua_duy_nhat
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.status = 'paid';
~~~

Với giả định mọi đơn paid đều có ít nhất một dòng hàng hợp lệ:

| Kết quả | Giá trị |
|---|---:|
| so_dong_sau_join | 10 |
| so_don_paid | 6 |
| so_khach_mua_duy_nhat | 3 |

**Chú ý:** `COUNT(DISTINCT)` chỉ loại trùng trong **tập đã JOIN**. Nếu một đơn paid **không có dòng hàng**, INNER JOIN loại hẳn đơn đó; khi ấy `COUNT(DISTINCT o.order_id)` vẫn có thể đếm thiếu so với bảng orders. Chọn bảng gốc và loại JOIN theo câu hỏi; khi chỉ đếm khách mua và không cần điều kiện trên sản phẩm, nên truy vấn **trực tiếp bảng đơn** để tránh làm sai mẫu đếm.

Nếu cần lọc đơn có sản phẩm thuộc danh mục cụ thể, có thể dùng **EXISTS** để kiểm tra sự tồn tại mà không nhân số dòng:

~~~sql
SELECT COUNT(DISTINCT o.customer_id) AS so_khach_mua_danh_muc_a
FROM orders AS o
WHERE o.status = 'paid'
  AND o.paid_at >= DATE '2026-11-01'
  AND o.paid_at <  DATE '2026-12-01'
  AND EXISTS (
      SELECT 1
      FROM order_items AS i
      WHERE i.order_id = o.order_id
        AND i.category = 'A'
  );
~~~

Truy vấn trên minh họa **mẫu SQL**, không có kết quả số cụ thể vì dữ liệu minh họa chưa cung cấp `category`. Nếu dùng `COUNT(DISTINCT o.customer_id)`, khách đã mua nhiều đơn thuộc danh mục A vẫn chỉ tính một lần.

### 5.3. Một lỗi khác: JOIN khách với đơn bằng LEFT JOIN

Giả sử bảng **customers** có sáu khách C01–C06; C03 chỉ có đơn hủy, C04 chỉ có đơn pending, C06 chưa có đơn. Nếu cần giữ **tất cả khách** trong kết quả, có thể LEFT JOIN với đơn paid:

~~~sql
SELECT
    COUNT(*) AS so_dong_sau_left_join,
    COUNT(c.customer_id) AS so_dong_co_ma_khach,
    COUNT(o.order_id) AS so_don_paid_co_ma_khach,
    COUNT(DISTINCT c.customer_id) AS so_khach_trong_danh_sach,
    COUNT(DISTINCT CASE
        WHEN o.order_id IS NOT NULL THEN c.customer_id
    END) AS so_khach_da_mua
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'paid'
 AND o.paid_at >= DATE '2026-11-01'
 AND o.paid_at <  DATE '2026-12-01';
~~~

Với **customers** gồm C01–C06 và dữ liệu đơn ở mục 4, LEFT JOIN tạo:

- **8 dòng**: C01 có 2 đơn, C02 có 2 đơn, C05 có 1 đơn, C03/C04/C06 mỗi khách có 1 dòng phía đơn NULL.
- `COUNT(c.customer_id) = 8`: mã khách từ bảng trái hiện diện ở cả dòng không mua.
- `COUNT(o.order_id) = 5`: năm đơn paid có mã khách khớp bảng customers.
- `COUNT(DISTINCT c.customer_id) = 6`: số khách **trong danh sách**, không phải khách đã mua.
- `COUNT(DISTINCT CASE WHEN o.order_id IS NOT NULL THEN c.customer_id END) = 3`: đúng ba khách có ít nhất một đơn paid khớp JOIN.

**Đừng đặt điều kiện `o.status = 'paid'` trong WHERE** nếu vẫn muốn giữ khách chưa mua: điều kiện ở WHERE sẽ loại dòng có `o.status IS NULL` và biến hành vi gần như INNER JOIN cho mục đích đó. Đặt điều kiện ở **ON** giúp giữ đối tượng từ bảng trái.

Còn đơn O05 thiếu customer_id sẽ **không JOIN được với một khách đã định danh**, cho thấy hai cách tính “đơn paid toàn hệ thống” và “đơn paid của khách có mã” trả lời hai phạm vi khác nhau.

## 6. Đếm khách theo thời gian và phân khúc

### 6.1. Khách duy nhất trong ngày không cộng thành khách duy nhất trong tháng

Một khách có thể mua ở hai ngày khác nhau. Vì thế:

\[
\text{Khách duy nhất tháng} \ne
\sum_{\text{ngày trong tháng}} \text{Khách duy nhất ngày}
\]

trừ khi không có khách nào mua trong hơn một ngày của tháng.

Trong ví dụ, năm đơn paid có customer_id nằm ở **năm ngày riêng biệt**; nếu tính khách duy nhất từng ngày rồi cộng, kết quả là **5**. Nhưng khách duy nhất của **cả tháng** chỉ là **3** vì C01 và C02 mua hai lần ở hai ngày khác nhau.

~~~sql
-- Đếm khách duy nhất theo ngày thanh toán.
SELECT
    paid_at,
    COUNT(DISTINCT customer_id) AS khach_mua_trong_ngay
FROM orders
WHERE status = 'paid'
  AND paid_at >= DATE '2026-11-01'
  AND paid_at <  DATE '2026-12-01'
GROUP BY paid_at
ORDER BY paid_at;
~~~

Với ví dụ đang dùng **DATE** và múi giờ UTC, câu trên nhóm trực tiếp theo paid_at. Với timestamp trong hệ thống thật, cần chuẩn hóa sang **ngày kinh doanh** rồi mới GROUP BY. Không nên lấy tổng daily distinct từ bảng tổng hợp làm monthly distinct khi không còn mã khách để loại trùng xuyên ngày.

### 6.2. Khách theo phân khúc cũng có thể chồng lấn

Một khách có thể mua cả sản phẩm nhóm A lẫn nhóm B, hoặc mua qua nhiều kênh. Nếu đếm `COUNT(DISTINCT customer_id)` riêng từng danh mục, **tổng các danh mục có thể lớn hơn số khách duy nhất toàn bộ**.

Nếu mục tiêu là phân bổ mỗi khách vào **một nhóm duy nhất**, cần có **quy tắc gán nhóm** (ví dụ nhóm khách ở thời điểm đầu kỳ), sau đó mới cộng được các nhóm. Không tự cộng các tập khách có phần giao nhau.

### 6.3. “Khách mới” khác “khách có mua trong kỳ”

`COUNT(DISTINCT customer_id)` trong tháng trả lời **khách có mua trong tháng**, bao gồm cả khách cũ. Để tính **khách mua lần đầu**, cần có lịch sử đủ dài để xác định **đơn paid đầu tiên** của khách:

~~~sql
WITH first_paid AS (
    SELECT
        customer_id,
        MIN(paid_at) AS first_paid_at
    FROM orders
    WHERE status = 'paid'
      AND customer_id IS NOT NULL
    GROUP BY customer_id
)
SELECT COUNT(*) AS so_khach_mua_lan_dau_trong_thang
FROM first_paid
WHERE first_paid_at >= DATE '2026-11-01'
  AND first_paid_at <  DATE '2026-12-01';
~~~

Không thể suy số khách mới chính xác nếu bảng chỉ lưu tháng 11 và khách đã có thể mua từ các tháng trước. Khi không có đủ lịch sử, cần gọi chỉ số là **“khách có giao dịch đầu tiên trong dữ liệu hiện có”**, không khẳng định “lần đầu từ trước tới nay”.

## 7. Bảng ra quyết định: chọn COUNT nào?

| Nhu cầu phân tích | Gợi ý SQL | Điều kiện để ý nghĩa đúng |
|---|---|---|
| Bao nhiêu dòng dữ liệu được nạp? | `COUNT(*)` | Một dòng là một bản ghi cần đếm; nếu đếm bản ghi nguồn cần biết tình trạng trùng |
| Bao nhiêu đơn paid? | `COUNT(*)` sau lọc trên bảng một dòng/đơn; hoặc `COUNT(DISTINCT order_id)` khi phù hợp | Trạng thái và kỳ đúng; khóa đơn đáng tin |
| Bao nhiêu đơn paid có mã khách? | `COUNT(customer_id)` sau lọc | Một dòng/đơn; NULL được hiểu là thiếu mã; chuỗi rỗng đã được xử lý |
| Bao nhiêu khách mua duy nhất? | **`COUNT(DISTINCT customer_id)`** sau lọc paid và thời gian | customer_id định danh được khách, dữ liệu thiếu được báo riêng |
| Bao nhiêu khách mua trong từng khu vực? | `GROUP BY region`, `COUNT(DISTINCT customer_id)` | Gán khu vực rõ ràng; các nhóm có thể chồng lấn |
| Bao nhiêu khách mua ít nhất một sản phẩm A? | `COUNT(DISTINCT o.customer_id)` với `EXISTS` sản phẩm A | Điều kiện sản phẩm đúng; không làm mất đơn do JOIN |
| Bao nhiêu khách ở danh sách CRM có mua? | LEFT JOIN khách với đơn; `COUNT(DISTINCT CASE WHEN o.order_id IS NOT NULL THEN c.customer_id END)` | Tập khách và kỳ được xác định, điều kiện đơn paid đặt trong ON |
| Có bao nhiêu khách mua lần đầu? | `MIN(paid_at)` theo customer_id rồi đếm khách có first_paid trong kỳ | Đủ lịch sử và định nghĩa paid nhất quán |

**Quy tắc thực hành:** nếu câu hỏi chứa **“bao nhiêu khách”** và dữ liệu nằm ở cấp **đơn hoặc dòng hàng**, trước hết xem xét `COUNT(DISTINCT customer_id)`, sau đó xác minh tình trạng định danh, trạng thái, thời gian và JOIN. Đừng sử dụng DISTINCT theo phản xạ nếu nghiệp vụ thực sự muốn **số đơn**, **số lần mua** hoặc **số bản ghi**.

## 8. Kiểm tra chất lượng và đối soát trước khi công bố KPI

Một truy vấn SQL chạy thành công chưa chắc cho KPI đúng. Nên có kiểm tra tối thiểu:

### 8.1. Kiểm tra grain và khóa đơn

~~~sql
SELECT
    COUNT(*) AS so_dong,
    COUNT(DISTINCT order_id) AS so_ma_don_duy_nhat,
    COUNT(*) - COUNT(DISTINCT order_id) AS chenh_so_dong_ma_don
FROM orders;
~~~

Nếu một dòng/đơn là quy tắc nguồn và **order_id không được NULL**, chênh lệch phải bằng **0**. Khi có NULL, `COUNT(DISTINCT order_id)` bỏ NULL nên chênh lệch còn bao gồm dòng thiếu khóa; cần kiểm tra riêng để không gọi toàn bộ chênh lệch là “số đơn bị trùng”.

~~~sql
SELECT
    COUNT(*) - COUNT(order_id) AS dong_thieu_order_id,
    COUNT(*) - COUNT(customer_id) AS dong_thieu_customer_id
FROM orders;
~~~

Trong ví dụ, có **0 dòng thiếu order_id** và **1 dòng thiếu customer_id**. Nếu khóa đơn bị trùng, cần xác minh bảng là **snapshot một dòng/đơn** hay **lịch sử sự kiện nhiều dòng/đơn** trước khi tự động xóa trùng.

### 8.2. Kiểm tra số đơn và số khách cùng một bộ lọc

~~~sql
SELECT
    COUNT(*) AS so_dong_paid,
    COUNT(DISTINCT order_id) AS so_ma_don_paid,
    COUNT(customer_id) AS so_dong_paid_co_ma_khach,
    COUNT(DISTINCT customer_id) AS so_khach_paid,
    COUNT(*) - COUNT(customer_id) AS so_dong_paid_thieu_ma_khach
FROM orders
WHERE status = 'paid'
  AND paid_at >= DATE '2026-11-01'
  AND paid_at <  DATE '2026-12-01';
~~~

Nếu bảng một dòng/đơn hợp lệ như ví dụ, **so_dong_paid = so_ma_don_paid = 6**, **so_dong_paid_co_ma_khach = 5**, **so_khach_paid = 3**, **so_dong_paid_thieu_ma_khach = 1**.

Nên ghi rõ trong báo cáo: **“3 khách có mã định danh đã thanh toán trong tháng 11/2026; 1 đơn paid chưa xác định khách”**. Cách trình bày này trung thực hơn việc chỉ báo “3 khách” mà không nêu phần thiếu dữ liệu.

### 8.3. Chú ý dữ liệu định danh

- **Khách có nhiều tài khoản:** COUNT DISTINCT theo account_id đếm tài khoản, không nhất thiết đếm người. Cần chính sách gộp định danh đã được cho phép.
- **Mã khách không chuẩn hóa:** `'C01'`, `'c01'`, `'C01 '` có thể được coi là khác nhau tùy hệ quản trị và kiểu so sánh. Xác thực quy tắc mã trước khi chuẩn hóa; không tự `LOWER/TRIM` nếu mã phân biệt chữ hoa/chữ thường là có ý nghĩa.
- **Đơn thanh toán không có khách:** không tạo mã giả làm sai KPI; báo tỷ lệ thiếu và hướng khắc phục nguồn.
- **Trùng dữ liệu do đồng bộ:** DISTINCT customer_id đôi khi **che giấu** trùng bản ghi vì khách vẫn đếm một, trong khi doanh thu và số đơn bị phóng đại. Cần đối soát cả số đơn và giá trị.
- **Trạng thái đơn thay đổi:** bảng lịch sử có nhiều trạng thái cho một đơn; cần chọn trạng thái có hiệu lực phù hợp hoặc chuẩn hóa một dòng/đơn trước khi đếm.
- **Hủy, hoàn, chargeback:** định nghĩa “đã mua” có thể thay đổi nếu loại đơn hoàn tiền. Không tự đổi câu hỏi từ “đã trả tiền” sang “đơn có doanh thu ròng dương”.

### 8.4. COUNT DISTINCT có giới hạn nào?

`COUNT(DISTINCT customer_id)` trên nhiều bản ghi có thể tốn tài nguyên vì hệ thống phải xác định tập giá trị duy nhất. Cần chọn bảng ở **grain đúng**, giảm dữ liệu bằng bộ lọc thời gian/trạng thái hợp lệ, và cân nhắc bảng tổng hợp hoặc thuật toán xấp xỉ khi dữ liệu rất lớn.

Một số hệ quản trị có hàm đếm duy nhất **xấp xỉ** (ví dụ dựa trên HyperLogLog). Nếu sử dụng, phải ghi rõ **“ước lượng”**, sai số chấp nhận được và khác biệt so với `COUNT(DISTINCT)` chính xác. Không thay thước đo chuẩn dùng quyết toán hay kiểm tra trọng yếu bằng số xấp xỉ mà không có quy định.

Cú pháp SQL cho **timestamp, CTE, điều kiện lọc và COUNT DISTINCT nhiều cột** có thể khác giữa PostgreSQL, BigQuery, MySQL, SQL Server hoặc các hệ khác. Ví dụ SQL tự chạy của bài dùng cú pháp **PostgreSQL**; các truy vấn theo bảng vật lý minh họa cú pháp SQL thông dụng, cần đối chiếu phương ngữ đang dùng.

## 9. Các lỗi thường gặp

| Câu lệnh hoặc kết luận | Vấn đề | Cách sửa |
|---|---|---|
| `COUNT(*)` trên orders được đặt tên “khách mua” | Một khách có thể có nhiều đơn | Dùng `COUNT(DISTINCT customer_id)` sau lọc đơn mua hợp lệ |
| `COUNT(customer_id)` được gọi là khách duy nhất | Chỉ loại NULL, **không loại trùng** | Thêm DISTINCT nếu muốn đếm mã khách khác nhau |
| `COUNT(DISTINCT order_id)` để đo khách | Đếm mã đơn duy nhất | DISTINCT theo **định danh khách**, không theo đơn |
| `COUNT(*)` sau JOIN với order_items | Một đơn sinh nhiều dòng hàng | Đếm ở bảng orders hoặc COUNT DISTINCT khóa phù hợp |
| `COUNT(DISTINCT c.customer_id)` sau LEFT JOIN toàn bộ CRM | Đếm cả người chưa mua | Chỉ đếm khách có đơn đạt điều kiện bằng CASE/EXISTS |
| Lọc `o.status='paid'` ở WHERE của LEFT JOIN | Loại dòng khách không có đơn | Đặt điều kiện ở ON khi cần giữ cả khách chưa mua |
| Cộng distinct khách theo ngày thành tháng | Khách có thể mua nhiều ngày | Tính lại DISTINCT trên toàn kỳ |
| `COUNT(DISTINCT COALESCE(customer_id, 'UNKNOWN'))` | Gộp tất cả khách thiếu mã thành một “khách” giả | Báo riêng đơn thiếu mã và xử lý định danh tại nguồn |
| Chỉ lọc trạng thái paid, không lọc thời gian | Trả về khách đã từng mua, không phải trong kỳ | Xác định mốc thanh toán và khoảng thời gian |
| Đếm khách mua lần đầu từ một tháng dữ liệu | Không có lịch sử mua trước đó | Cần toàn bộ lịch sử phù hợp hoặc nêu giới hạn |

## 10. Bài tập tự luyện

Dùng **bảng tám đơn của mục 4**, với quy ước khách mua là người có mã không NULL và ít nhất một đơn paid trong tháng 11/2026. Không cần dữ liệu bên ngoài.

### Đề bài

1. Trên **toàn bộ orders chưa lọc**, tính `COUNT(*)`, `COUNT(customer_id)` và `COUNT(DISTINCT customer_id)`. Giải thích vì sao ba kết quả khác nhau.
2. Khi lọc `status='paid'`, vì sao `COUNT(customer_id)=5` nhưng số khách chỉ là 3?
3. Nếu JOIN sáu đơn paid với order_items đúng số dòng sản phẩm ở bảng mẫu, `COUNT(*)` trả về bao nhiêu? Cần đếm đơn và khách bằng biểu thức nào?
4. Nếu tổng khách distinct của từng ngày trong tháng là 5, có thể báo tổng khách distinct tháng là 5 không? Vì sao?
5. Với LEFT JOIN từ bảng customers C01–C06 sang đơn paid, hãy phân biệt `COUNT(DISTINCT c.customer_id)` với `COUNT(DISTINCT CASE WHEN o.order_id IS NOT NULL THEN c.customer_id END)`.
6. Viết truy vấn cho câu hỏi: **“Tháng 11 có bao nhiêu khách có mã thanh toán ít nhất một đơn, và có bao nhiêu đơn paid thiếu mã khách?”** Nêu giả định về thời gian.
7. Nếu O05 không có customer_id, có nên gán **'UNKNOWN'** rồi tính `COUNT(DISTINCT customer_id)` để công bố bốn khách mua? Giải thích mức độ chắc chắn của số này.
8. Nếu người quản lý đổi câu hỏi thành **“Bao nhiêu khách mua lần đầu trong tháng?”**, cần thêm điều kiện dữ liệu nào?

### Gợi ý tự đối chiếu

1. Toàn bảng: **8 dòng, 7 dòng có mã khách, 5 mã khách duy nhất**. Một dòng thiếu mã; C01 và C02 có nhiều đơn.
2. Có năm **đơn paid gắn mã khách**: C01 có hai, C02 có hai, C05 có một. Tổng `COUNT(customer_id)` là **5**; `COUNT(DISTINCT customer_id)` là **3**.
3. JOIN thành **10 dòng**. Nếu mọi đơn paid đều có dòng hàng hợp lệ, `COUNT(DISTINCT o.order_id)=6` đơn và `COUNT(DISTINCT o.customer_id)=3` khách. Với đơn không có dòng hàng, INNER JOIN có thể làm mất đơn; cần xem lại bảng gốc.
4. **Không**. C01 và C02 xuất hiện ở hai ngày khác nhau; cộng distinct ngày thành **5**, nhưng distinct cả tháng vẫn **3**.
5. Biểu thức đầu đếm **6 khách trong CRM**. Biểu thức thứ hai đếm **3 khách có đơn paid** thỏa điều kiện, vì CASE bỏ những khách không có đơn.
6. Có thể dùng:

   ~~~sql
   SELECT
       COUNT(DISTINCT customer_id) AS khach_mua_co_ma,
       COUNT(*) - COUNT(customer_id) AS don_paid_thieu_ma
   FROM orders
   WHERE status = 'paid'
     AND paid_at >= DATE '2026-11-01'
     AND paid_at <  DATE '2026-12-01';
   ~~~

   Kết quả: **3 khách có mã** và **1 đơn paid thiếu mã**. Cần xác nhận `paid_at` biểu diễn ngày thanh toán theo múi giờ đã thỏa thuận.

7. **Không**: UNKNOWN là nhãn dữ liệu thiếu, không phải bằng chứng có đúng một khách nữa. Số **3** là khách có mã quan sát được; số khách thực tế cần chính sách nhận diện và làm sạch dữ liệu bổ sung.
8. Cần **lịch sử paid trước tháng 11** cho mỗi khách và quy tắc định danh ổn định để lấy **thời điểm thanh toán đầu tiên**. Không thể khẳng định mua lần đầu nếu chỉ có dữ liệu của một tháng.

## 11. Checklist trước khi báo cáo “số khách mua”

- [ ] Xác định rõ **khách** là người, tài khoản hay customer_id và cách xử lý nhiều tài khoản.
- [ ] Xác định rõ **mua** là đơn tạo, paid, hoàn tất hay mua sau hoàn tiền.
- [ ] Chọn **mốc thời gian phù hợp** và thống nhất múi giờ, đầu/cuối kỳ.
- [ ] Biết **mỗi dòng dữ liệu đại diện cho gì** trước khi đếm.
- [ ] Dùng **COUNT(*)** khi muốn số dòng; **COUNT(cột)** khi muốn số giá trị không NULL; **COUNT(DISTINCT cột)** khi muốn số giá trị không NULL duy nhất.
- [ ] Kiểm tra khách mua nhiều đơn, đơn thiếu customer_id, khóa đơn NULL/trùng.
- [ ] Kiểm tra **JOIN** có làm nhân dòng hoặc loại mất đơn không.
- [ ] Không cộng số khách distinct từ ngày/phân khúc chồng lấn thành tổng kỳ.
- [ ] Không tự biến mã khách thiếu thành một khách hợp lệ hoặc tự gộp định danh.
- [ ] Đối soát số đơn, số khách, tỷ lệ thiếu mã và phạm vi được dùng của KPI.
- [ ] Khi công bố, ghi tên chỉ số và giới hạn như **“khách có mã đã thanh toán trong kỳ”** nếu định danh chưa đầy đủ.

**Ghi nhớ:** `COUNT(*)` đếm **dòng**, `COUNT(customer_id)` đếm **dòng có mã khách**, còn `COUNT(DISTINCT customer_id)` đếm **mã khách duy nhất không NULL**. Muốn đếm khách mua hàng đúng, phải kết hợp phép đếm với **định nghĩa mua hàng, khoảng thời gian, grain của bảng, điều kiện JOIN và chất lượng định danh**. Một KPI được định nghĩa rõ mới đủ tin cậy để phục vụ phân tích và quyết định kinh doanh.
