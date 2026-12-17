# Sử dụng CTE và truy vấn con để chia nhỏ logic phân tích

> **Chương:** SQL phân tích  
> **Phạm vi:** Business Intelligence (BI) phục vụ quyết định kinh doanh: chuẩn hóa chỉ số, xây dựng mô hình dữ liệu, thiết kế báo cáo Excel, Power BI, Tableau hoặc Looker, đối soát dữ liệu và tổ chức cập nhật báo cáo.

Một truy vấn SQL phục vụ dashboard thường không chỉ có `SUM()` và `GROUP BY`. Truy vấn có thể phải lọc giao dịch hợp lệ, tính số tiền thuần, tổng hợp theo cửa hàng, tính tỷ trọng trên toàn hệ thống, xếp hạng và đối chiếu với nguồn khác. Nếu dồn tất cả vào một câu lệnh dài, rất khó biết một con số sai bắt nguồn từ bước nào. **Common Table Expression (CTE) và truy vấn con (subquery)** giúp tách logic thành những kết quả trung gian có tên, có thể kiểm tra độc lập.

Mục tiêu không phải viết SQL dài hơn cho đẹp, mà là tạo một truy vấn **dễ đọc, đúng mức hạt, tái lập được và có thể kiểm chứng** khi bộ lọc của báo cáo thay đổi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa CTE, truy vấn con trong `FROM`, truy vấn con vô hướng và truy vấn con tương quan với `EXISTS`.
2. Chia một KPI thành các bước **lọc → tính trường → tổng hợp → tính tỷ lệ → hiển thị**, không thay đổi ý nghĩa nghiệp vụ.
3. Viết truy vấn có nhiều CTE liên tiếp, dùng lại kết quả trung gian và giải thích hạt dữ liệu ở mỗi bước.
4. Chọn đúng vị trí tính tử số, mẫu số, cửa hàng đứng đầu và bộ lọc để tránh KPI tổng bị thay đổi ngoài ý muốn.
5. Phát hiện fanout khi `JOIN`, tránh cộng lặp doanh thu và đếm đơn sai.
6. Đọc kết quả đối soát, xử lý `NULL`, chia cho 0, lịch thời gian, sự khác biệt giữa hệ SQL và các vấn đề hiệu năng thường gặp.

## 2. Bắt đầu từ câu hỏi kinh doanh và mức hạt

Giả sử người quản lý cần một bảng **doanh thu thuần theo cửa hàng của các đơn hoàn tất, theo tháng tạo đơn**, kèm số đơn, AOV, tỷ trọng doanh thu và thứ hạng.

Trước khi viết SQL, cần thống nhất các quy tắc trong ví dụ:

| Thuộc tính | Đặc tả dùng trong bài |
|---|---|
| Bảng nguồn | `fact_order`: một dòng cho **một đơn hàng tại một snapshot đã chốt** |
| Khóa | `order_id` duy nhất, không rỗng |
| Kỳ | Từ 01/11/2026 (bao gồm) đến 01/12/2026 (không bao gồm) |
| Ngày ghi nhận | `created_date_local`: ngày tạo đơn **đã chuẩn hóa theo Asia/Ho_Chi_Minh** từ nguồn |
| Đơn hợp lệ | `status = 'COMPLETED'`; `PENDING` và `CANCELLED` không được tính |
| Tiền tệ | VND; các trường tiền trong mẫu không rỗng, cùng đơn vị, không cần quy đổi ngoại tệ |
| Doanh thu thuần | `gross_vnd - discount_vnd - refund_vnd` cho mỗi đơn hợp lệ |
| Số đơn | Số dòng đơn hợp lệ, chỉ khi đã xác nhận một dòng/đơn |
| AOV | Tổng doanh thu thuần / tổng số đơn hợp lệ |
| Tỷ trọng cửa hàng | Doanh thu cửa hàng / tổng doanh thu của **tất cả cửa hàng trong phạm vi được phép xem** |
| Quyền dữ liệu | Truy vấn ở đây minh họa số học; kiểm soát truy cập theo người dùng phải được áp dụng riêng trước/khi truy vấn |

**Lưu ý định nghĩa:** sử dụng *tháng tạo đơn* là lựa chọn **riêng của ví dụ**, không mặc nhiên là quy tắc ghi nhận doanh thu kế toán. Trong dự án thật phải chốt mốc ngày hoàn tất, thanh toán hoặc đóng sổ nếu nghiệp vụ yêu cầu. Không dùng cột ngày theo UTC rồi gắn nhãn ngày Việt Nam mà không chuyển đổi đúng.

### 2.1. Dữ liệu thử độc lập và đáp án

| order_id | created_date_local | store_id | status | gross_vnd | discount_vnd | refund_vnd | net_vnd nếu COMPLETED |
|---|---|---|---|---:|---:|---:|---:|
| O-101 | 2026-11-02 | CH-BAC | COMPLETED | 1.000.000 | 100.000 | 0 | 900.000 |
| O-102 | 2026-11-03 | CH-BAC | COMPLETED | 600.000 | 0 | 100.000 | 500.000 |
| O-103 | 2026-11-04 | CH-NAM | COMPLETED | 400.000 | 40.000 | 0 | 360.000 |
| O-104 | 2026-11-05 | CH-NAM | CANCELLED | 500.000 | 0 | 0 | Không tính |
| O-105 | 2026-11-05 | CH-BAC | COMPLETED | 800.000 | 80.000 | 20.000 | 700.000 |
| O-106 | 2026-11-06 | CH-NAM | COMPLETED | 200.000 | 0 | 0 | 200.000 |
| O-107 | 2026-12-01 | CH-BAC | COMPLETED | 900.000 | 100.000 | 0 | Ngoài kỳ |
| O-108 | 2026-11-07 | CH-NAM | PENDING | 500.000 | 0 | 0 | Không tính |

Đáp án độc lập, chưa dùng SQL:

- Có **5 đơn COMPLETED trong tháng 11**: O-101, O-102, O-103, O-105, O-106.
- **CH-BAC:** 900.000 + 500.000 + 700.000 = **2.100.000 VND**, **3 đơn**, AOV = **700.000 VND/đơn**.
- **CH-NAM:** 360.000 + 200.000 = **560.000 VND**, **2 đơn**, AOV = **280.000 VND/đơn**.
- **Toàn bộ:** 2.100.000 + 560.000 = **2.660.000 VND**, **5 đơn**, AOV = **532.000 VND/đơn**.
- Đối soát các thành phần: tiền hàng **3.000.000** − giảm giá **220.000** − hoàn tiền **120.000** = **2.660.000 VND**.
- Tỷ trọng doanh thu: CH-BAC **78,95%**, CH-NAM **21,05%** (làm tròn hai chữ số).

Các con số này là **đáp án để kiểm tra truy vấn**, không được sửa theo kết quả SQL nếu truy vấn đang có lỗi.

## 3. CTE là gì, và nó không phải là gì?

CTE (*Common Table Expression*) là một tập kết quả tạm thời được đặt tên bằng `WITH` để tham chiếu trong **một câu lệnh SQL**:

~~~sql
WITH completed_orders AS (
    SELECT
        order_id,
        store_id,
        gross_vnd - discount_vnd - refund_vnd AS net_vnd
    FROM fact_order
    WHERE status = 'COMPLETED'
)
SELECT
    store_id,
    COUNT(*) AS order_count,
    SUM(net_vnd) AS net_revenue_vnd
FROM completed_orders
GROUP BY store_id;
~~~

Ở đây `completed_orders` là **tên kết quả trung gian**, chưa phải một bảng được tạo và lưu vĩnh viễn. SQL sẽ sử dụng dữ liệu từ CTE trong câu `SELECT` cuối của cùng câu lệnh. Dấu `)` kết thúc định nghĩa CTE; phần truy vấn chính mới quyết định kết quả trả về.

**Đặc điểm cần nhớ:**

- CTE thông thường chỉ có **phạm vi trong câu lệnh đang chạy**. Câu `SELECT` khác ở lần chạy sau không tự nhìn thấy `completed_orders`.
- Có thể viết **nhiều CTE**, phân tách bằng dấu phẩy; CTE sau có thể tham chiếu CTE trước trong các hệ SQL hỗ trợ hành vi đó.
- CTE không nhất thiết được lưu thành một bảng tạm trên đĩa. Trình tối ưu có thể **inline**, tính lại hoặc materialize tùy hệ quản trị, phiên bản và ngữ cảnh.
- CTE giúp tổ chức và kiểm thử logic; **không bảo đảm nhanh hơn** một truy vấn con tương đương.
- Một số hệ SQL yêu cầu dấu `;` trước `WITH` khi nó không phải câu đầu trong một batch; cú pháp hàm ngày, `LIMIT`, `TOP`, `QUALIFY` cũng khác nhau giữa nền tảng.

### 3.1. CTE không tự sửa lỗi nghiệp vụ

Nếu CTE `completed_orders` chứa hai dòng cho cùng một đơn vì nguồn trùng, `COUNT(*)` vẫn đếm hai dòng. Nếu CTE cộng doanh thu sau JOIN sai hạt, kết quả vẫn sai. Bởi vậy, mỗi bước phải có **đặc tả về hạt, bộ lọc và điều kiện kiểm tra**.

## 4. Quy trình nhiều CTE: từ dữ liệu gốc đến bảng KPI

Đây là truy vấn chính cho bộ dữ liệu mục 2. Cú pháp `DATE 'YYYY-MM-DD'` theo kiểu SQL phổ biến; tùy hệ quản trị có thể cần `CAST(... AS DATE)` hoặc cách truyền tham số khác.

~~~sql
WITH november_completed AS (
    -- Hạt: một dòng / đơn COMPLETED trong kỳ
    SELECT
        order_id,
        store_id,
        gross_vnd,
        discount_vnd,
        refund_vnd,
        gross_vnd - discount_vnd - refund_vnd AS net_vnd
    FROM fact_order
    WHERE created_date_local >= DATE '2026-11-01'
      AND created_date_local <  DATE '2026-12-01'
      AND status = 'COMPLETED'
),
revenue_by_store AS (
    -- Hạt: một dòng / cửa hàng
    SELECT
        store_id,
        COUNT(*) AS order_count,
        SUM(gross_vnd) AS gross_vnd,
        SUM(discount_vnd) AS discount_vnd,
        SUM(refund_vnd) AS refund_vnd,
        SUM(net_vnd) AS net_revenue_vnd
    FROM november_completed
    GROUP BY store_id
),
store_kpis AS (
    -- Vẫn một dòng / cửa hàng; thêm số đo dẫn xuất
    SELECT
        store_id,
        order_count,
        gross_vnd,
        discount_vnd,
        refund_vnd,
        net_revenue_vnd,
        1.0 * net_revenue_vnd
            / NULLIF(order_count, 0) AS aov_vnd,
        1.0 * net_revenue_vnd
            / NULLIF(SUM(net_revenue_vnd) OVER (), 0)
            AS revenue_share,
        ROW_NUMBER() OVER (
            ORDER BY net_revenue_vnd DESC, store_id
        ) AS revenue_rank
    FROM revenue_by_store
)
SELECT
    store_id,
    order_count,
    net_revenue_vnd,
    aov_vnd,
    revenue_share,
    revenue_rank
FROM store_kpis
ORDER BY revenue_rank;
~~~

**Kết quả mong đợi (tỷ trọng làm tròn để trình bày):**

| store_id | order_count | net_revenue_vnd | aov_vnd | revenue_share | revenue_rank |
|---|---:|---:|---:|---:|---:|
| CH-BAC | 3 | 2.100.000 | 700.000 | 78,95% | 1 |
| CH-NAM | 2 | 560.000 | 280.000 | 21,05% | 2 |

Mỗi bước trả lời một câu hỏi:

| CTE | Hạt đầu ra | Trách nhiệm | Kiểm tra gợi ý |
|---|---|---|---|
| `november_completed` | Một dòng/đơn hoàn tất | Chọn đúng kỳ, trạng thái và tính tiền ở mức đơn | 5 dòng, 5 `order_id` duy nhất, tổng `net_vnd` = 2.660.000 |
| `revenue_by_store` | Một dòng/cửa hàng | Cộng các thành phần và đếm số đơn | 2 cửa hàng, tổng đơn = 5, tổng tiền = 2.660.000 |
| `store_kpis` | Một dòng/cửa hàng | AOV, tỷ trọng, thứ hạng trên tổng đã tính | AOV 700.000/280.000, tỷ trọng cộng xấp xỉ 100% |
| `SELECT` cuối | Một dòng/cửa hàng | Chọn cột và thứ tự đưa vào báo cáo | Không thêm JOIN/bộ lọc làm thay số ngoài đặc tả |

### 4.1. Vì sao chia thành các tầng?

**Tầng lọc** giúp phát hiện vấn đề về `status`, kỳ và múi giờ. **Tầng tính tiền ở hạt đơn** giúp kiểm tra công thức hoàn tiền. **Tầng tổng hợp** trả về số đo cộng được. **Tầng KPI** mới thực hiện phép chia và xếp hạng. Nếu tỷ trọng sai nhưng doanh thu từng cửa hàng đúng, ta có thể tập trung kiểm tra **mẫu số của `store_kpis`** thay vì nghi ngờ mọi phép biến đổi trước đó.

Lưu ý `1.0 *` nhằm tránh chia số nguyên ở nhiều hệ SQL; kết quả và độ chính xác phụ thuộc kiểu dữ liệu của hệ quản trị. Với KPI tài chính, nên sử dụng `DECIMAL/NUMERIC` được định nghĩa đủ độ chính xác và chính sách làm tròn. **Lưu tỷ lệ dạng số**, chỉ định dạng phần trăm ở lớp hiển thị.

## 5. Truy vấn con trong FROM: bảng dẫn xuất (*derived table*)

Nếu chỉ có một bước trung gian đơn giản, truy vấn con trong `FROM` có thể ngắn gọn hơn một chuỗi CTE:

~~~sql
SELECT
    summary.store_id,
    summary.order_count,
    summary.net_revenue_vnd
FROM (
    SELECT
        store_id,
        COUNT(*) AS order_count,
        SUM(gross_vnd - discount_vnd - refund_vnd)
            AS net_revenue_vnd
    FROM fact_order
    WHERE created_date_local >= DATE '2026-11-01'
      AND created_date_local <  DATE '2026-12-01'
      AND status = 'COMPLETED'
    GROUP BY store_id
) AS summary
WHERE summary.net_revenue_vnd >= 1000000
ORDER BY summary.net_revenue_vnd DESC;
~~~

**Kết quả:** chỉ CH-BAC, doanh thu **2.100.000 VND**, **3 đơn**.

Truy vấn bên trong `FROM` tính một hàng/cửa hàng, rồi truy vấn bên ngoài lọc trên **số tiền đã tổng hợp**. Cách viết này đặc biệt hữu ích khi muốn lọc bằng biểu thức dẫn xuất trong một tầng SQL khác.

Ở ví dụ trên, nếu chỉ muốn điều kiện trực tiếp trên nhóm, cũng có thể dùng `HAVING` trong truy vấn tổng hợp. Nhưng khi cần dùng kết quả nhiều lần, đặt tên nhiều tầng hoặc xây thêm KPI, CTE thường giúp người đọc nhìn rõ luồng dữ liệu hơn.

**Nguyên tắc:** truy vấn con trong `FROM` là một tập kết quả có thể đặt bí danh; mỗi cấp truy vấn có **phạm vi alias** của mình. Không được tham chiếu một cột không nằm trong danh sách đầu ra của truy vấn con, dù cột đó có mặt trong bảng gốc.

## 6. Truy vấn con vô hướng: lấy một tổng tham chiếu

**Scalar subquery** là truy vấn con trả về **một hàng và một cột** để dùng như một giá trị. Có thể dùng nó làm mẫu số của tỷ trọng:

~~~sql
WITH november_completed AS (
    SELECT
        store_id,
        gross_vnd - discount_vnd - refund_vnd AS net_vnd
    FROM fact_order
    WHERE created_date_local >= DATE '2026-11-01'
      AND created_date_local <  DATE '2026-12-01'
      AND status = 'COMPLETED'
),
revenue_by_store AS (
    SELECT store_id, SUM(net_vnd) AS net_revenue_vnd
    FROM november_completed
    GROUP BY store_id
)
SELECT
    s.store_id,
    s.net_revenue_vnd,
    1.0 * s.net_revenue_vnd /
        NULLIF(
            (SELECT SUM(t.net_revenue_vnd)
             FROM revenue_by_store AS t),
            0
        ) AS revenue_share
FROM revenue_by_store AS s
ORDER BY s.store_id;
~~~

Truy vấn con `SELECT SUM(...) FROM revenue_by_store` trả **một tổng toàn bộ = 2.660.000 VND**, nên mỗi cửa hàng chia cho cùng mẫu số. Đây là cách thể hiện tương đương với `SUM(net_revenue_vnd) OVER ()` trong tình huống này.

**Cảnh báo:** Nếu vô ý viết truy vấn con chỉ chọn `net_revenue_vnd` từ nhiều cửa hàng mà không tổng hợp hay giới hạn kết quả, một scalar subquery có thể trả **hơn một hàng** và gây lỗi; nếu không có hàng, nhiều hệ SQL trả `NULL`. Không dùng `LIMIT 1` hoặc `TOP 1` tùy tiện để che lỗi nếu bài toán yêu cầu tổng.

### 6.1. Mẫu số tỷ trọng phụ thuộc vị trí bộ lọc

Giả sử chỉ muốn **hiển thị** cửa hàng doanh thu từ 1 triệu trở lên:

- Nếu tính `revenue_share` **trước**, sau đó lọc kết quả cuối: CH-BAC vẫn chiếm **78,95% của toàn hệ thống**, vì mẫu số gồm cả CH-NAM.
- Nếu **lọc CH-BAC trước khi tính tỷ trọng**, mẫu số chỉ còn CH-BAC, nên tỷ trọng thành **100% của nhóm được chọn**.

Hai kết quả có thể đều đúng nhưng trả lời **hai câu hỏi khác nhau**. Với dashboard có slicer, cần xác định KPI dùng tổng của **toàn phạm vi được cấp quyền**, tổng của **nhóm đang chọn**, hay một phạm vi tham chiếu cố định. Không tùy tiện bỏ bộ lọc quyền để lấy “tổng toàn công ty”.

Ví dụ khi giữ mẫu số toàn bộ rồi mới lọc:

~~~sql
WITH revenue_by_store AS (
    SELECT
        store_id,
        SUM(gross_vnd - discount_vnd - refund_vnd)
            AS net_revenue_vnd
    FROM fact_order
    WHERE created_date_local >= DATE '2026-11-01'
      AND created_date_local <  DATE '2026-12-01'
      AND status = 'COMPLETED'
    GROUP BY store_id
),
with_share AS (
    SELECT
        store_id,
        net_revenue_vnd,
        1.0 * net_revenue_vnd
          / NULLIF(SUM(net_revenue_vnd) OVER (), 0)
          AS revenue_share
    FROM revenue_by_store
)
SELECT *
FROM with_share
WHERE net_revenue_vnd >= 1000000;
-- CH-BAC: tỷ trọng khoảng 0.78947, không phải 1.0
~~~

## 7. Truy vấn con tương quan: EXISTS và NOT EXISTS

**Truy vấn con tương quan** (*correlated subquery*) tham chiếu một hoặc nhiều cột của truy vấn bên ngoài. Nó phù hợp khi câu hỏi là **có hoặc không có mối liên hệ**, không cần nối và nhân dòng dữ liệu.

Giả sử `dim_store` có khóa `store_id` và cột `region`; CH-BAC thuộc `NORTH`, CH-NAM thuộc `SOUTH`.

~~~sql
-- Chọn doanh thu đơn hợp lệ của cửa hàng miền Bắc
SELECT
    SUM(o.gross_vnd - o.discount_vnd - o.refund_vnd)
        AS north_revenue_vnd
FROM fact_order AS o
WHERE o.created_date_local >= DATE '2026-11-01'
  AND o.created_date_local <  DATE '2026-12-01'
  AND o.status = 'COMPLETED'
  AND EXISTS (
      SELECT 1
      FROM dim_store AS s
      WHERE s.store_id = o.store_id
        AND s.region = 'NORTH'
  );
-- Kết quả giả định: 2.100.000 VND
~~~

`EXISTS` trả điều kiện **đúng nếu có ít nhất một hàng khớp**, không cộng thêm dòng vào tập đơn. `SELECT 1` chỉ là quy ước rõ ý định: nội dung chọn bên trong không phải danh sách cột để trả ra. Trình tối ưu thường có thể chuyển loại truy vấn này thành phép **semi-join**.

`NOT EXISTS` giúp tìm những bản ghi **không có khóa tham chiếu**, chẳng hạn đơn có `store_id` chưa được định nghĩa:

~~~sql
SELECT o.order_id, o.store_id
FROM fact_order AS o
WHERE NOT EXISTS (
    SELECT 1
    FROM dim_store AS s
    WHERE s.store_id = o.store_id
);
~~~

Đây là truy vấn **kiểm tra chất lượng dữ liệu**, không nên lặng lẽ loại đơn thiếu cửa hàng khỏi tất cả KPI nếu chưa có quy tắc nghiệp vụ.

**Khi nào dùng JOIN?** Nếu cần lấy `region`, `store_name` và một dimension có khóa duy nhất, `JOIN` là hợp lý. Nếu chỉ cần biết “có thuộc nhóm này hay không”, `EXISTS` thể hiện mục đích rõ và tránh fanout ngay cả khi bảng tham chiếu vô tình có nhiều hàng khớp. Tuy nhiên `EXISTS` không thay thế nhiệm vụ kiểm tra khóa duy nhất của dimension.

### 7.1. EXISTS khác IN và NOT IN khi có NULL

`IN (SELECT ...)` và `EXISTS` có thể cho kết quả tương đương trong nhiều trường hợp lọc dương nếu các biểu thức được xây đúng. Nhưng `NOT IN` cần đặc biệt thận trọng: nếu tập truy vấn con chứa `NULL`, quy tắc logic ba giá trị của SQL có thể khiến kết quả **không như mong đợi**. Khi tìm khóa **không tồn tại** ở bảng khác, `NOT EXISTS` thường là lựa chọn dễ kiểm chứng hơn.

Không nên thay `NOT EXISTS` bằng `NOT IN` mà chưa xác minh rõ chính sách `NULL`, kiểu dữ liệu và hành vi của hệ cơ sở dữ liệu.

## 8. CTE và truy vấn con giúp đặt phép tổng hợp đúng tầng

SQL có hai nhóm điều kiện dễ nhầm:

| Điều kiện | Thường đặt ở đâu? | Ví dụ |
|---|---|---|
| Điều kiện **trên dòng** trước tổng hợp | `WHERE` trong CTE nguồn | `status = 'COMPLETED'` |
| Điều kiện **trên nhóm đã tổng hợp** | `HAVING`, hoặc `WHERE` của truy vấn ngoài | Cửa hàng có `SUM(net_vnd) >= 1000000` |
| Điều kiện **trên xếp hạng/window result** | Truy vấn ngoài/CTE kế tiếp; hoặc `QUALIFY` nếu hệ SQL hỗ trợ | Chỉ lấy `revenue_rank <= 3` |

Không thể giả định `WHERE SUM(net_vnd) > 1000000` hợp lệ trong cùng cấp truy vấn tổng hợp: `WHERE` xảy ra ở bước lọc dòng, còn `SUM` được tính ở bước nhóm. Có thể viết:

~~~sql
WITH store_totals AS (
    SELECT
        store_id,
        SUM(gross_vnd - discount_vnd - refund_vnd)
            AS net_revenue_vnd
    FROM fact_order
    WHERE created_date_local >= DATE '2026-11-01'
      AND created_date_local <  DATE '2026-12-01'
      AND status = 'COMPLETED'
    GROUP BY store_id
)
SELECT *
FROM store_totals
WHERE net_revenue_vnd >= 1000000;
~~~

Nếu cần top N:

~~~sql
WITH store_totals AS (
    SELECT
        store_id,
        SUM(gross_vnd - discount_vnd - refund_vnd)
            AS net_revenue_vnd
    FROM fact_order
    WHERE created_date_local >= DATE '2026-11-01'
      AND created_date_local <  DATE '2026-12-01'
      AND status = 'COMPLETED'
    GROUP BY store_id
),
ranked AS (
    SELECT
        store_id,
        net_revenue_vnd,
        ROW_NUMBER() OVER (
            ORDER BY net_revenue_vnd DESC, store_id ASC
        ) AS revenue_rank
    FROM store_totals
)
SELECT store_id, net_revenue_vnd, revenue_rank
FROM ranked
WHERE revenue_rank <= 1;
-- CH-BAC
~~~

`ROW_NUMBER()` đánh số duy nhất sau khi sắp xếp; thêm `store_id` để ổn định khi hai cửa hàng bằng doanh thu. Nếu nghiệp vụ muốn **đồng hạng** khi bằng tiền, cân nhắc `RANK()` hoặc `DENSE_RANK()`, rồi kiểm tra quy tắc chọn top N khi có hòa điểm.

## 9. Tránh JOIN fanout: đúng hạt trước khi tổng hợp

Giả sử `fact_order_line` chứa nhiều dòng sản phẩm cho một đơn. Trong dữ liệu mẫu, O-101 có **2 dòng hàng**; O-102, O-103, O-105 và O-106 mỗi đơn có **1 dòng hàng**.

Nếu nối trực tiếp bảng đơn với dòng hàng rồi cộng **tiền toàn đơn**:

~~~sql
-- SAI: Một đơn có nhiều dòng hàng bị cộng doanh thu nhiều lần
SELECT
    SUM(o.gross_vnd - o.discount_vnd - o.refund_vnd)
        AS wrong_net_vnd
FROM fact_order AS o
JOIN fact_order_line AS l
  ON l.order_id = o.order_id
WHERE o.created_date_local >= DATE '2026-11-01'
  AND o.created_date_local <  DATE '2026-12-01'
  AND o.status = 'COMPLETED';
~~~

Tổng sai là **3.560.000 VND**: doanh thu của O-101 (900.000) bị tính hai lần, các đơn khác một lần. Tổng chuẩn ở hạt đơn chỉ **2.660.000 VND**. Dùng `COUNT(DISTINCT o.order_id)` có thể vẫn cho số đơn **5**, nhưng **không sửa được** `SUM` doanh thu đã nhân dòng.

**Giải pháp 1 — Không JOIN nếu KPI không cần dữ liệu dòng hàng.** Với doanh thu theo cửa hàng, lấy trực tiếp từ fact đơn đã kiểm tra khóa.

**Giải pháp 2 — Tổng hợp bảng phụ về đúng hạt trước khi JOIN.** Ví dụ nếu cần số dòng sản phẩm nhưng vẫn giữ một dòng/đơn:

~~~sql
WITH line_count_by_order AS (
    SELECT
        order_id,
        COUNT(*) AS line_count
    FROM fact_order_line
    GROUP BY order_id
),
november_completed AS (
    SELECT
        order_id,
        store_id,
        gross_vnd - discount_vnd - refund_vnd AS net_vnd
    FROM fact_order
    WHERE created_date_local >= DATE '2026-11-01'
      AND created_date_local <  DATE '2026-12-01'
      AND status = 'COMPLETED'
)
SELECT
    o.store_id,
    COUNT(*) AS orders,
    SUM(o.net_vnd) AS net_revenue_vnd,
    SUM(COALESCE(l.line_count, 0)) AS order_line_count
FROM november_completed AS o
LEFT JOIN line_count_by_order AS l
  ON l.order_id = o.order_id
GROUP BY o.store_id;
~~~

`line_count_by_order` phải có đúng **một dòng/order_id**. Bản ghi thiếu chi tiết sản phẩm được tính `0` **chỉ ở số dòng hàng**, không đồng nghĩa tự cho doanh thu đơn bằng 0; đây là chính sách minh họa cần xác nhận tùy nghiệp vụ. Nếu cần phân tích doanh thu theo sản phẩm, phải sử dụng số tiền ở **hạt dòng sản phẩm** hoặc quy tắc phân bổ có thể đối soát, không sao chép toàn bộ tiền đơn vào mỗi dòng.

### 9.1. CTE không thay thế kiểm tra uniqueness

Nếu `fact_order` có hai dòng cho cùng `order_id` do retry hoặc lịch sử cập nhật, ngay từ CTE đầu số tiền đã bị lặp. Phải **phát hiện và xử lý trùng theo quy tắc nguồn** trước; `SELECT DISTINCT *` hay `SUM(DISTINCT net_vnd)` không phải cách sửa tổng doanh thu đáng tin, vì hai đơn khác nhau có thể có số tiền giống nhau.

## 10. Chuỗi CTE kết hợp window function cho xu hướng nhiều kỳ

Để xây dashboard xu hướng, có thể chia thành ba tầng: tính tiền hợp lệ theo dòng → tổng theo tháng và cửa hàng → tính tổng lũy kế.

~~~sql
WITH valid_orders AS (
    SELECT
        store_id,
        EXTRACT(YEAR FROM created_date_local) AS report_year,
        EXTRACT(MONTH FROM created_date_local) AS report_month,
        gross_vnd - discount_vnd - refund_vnd AS net_vnd
    FROM fact_order
    WHERE status = 'COMPLETED'
),
monthly_store AS (
    SELECT
        store_id,
        report_year,
        report_month,
        SUM(net_vnd) AS monthly_net_vnd
    FROM valid_orders
    GROUP BY store_id, report_year, report_month
),
with_running_total AS (
    SELECT
        store_id,
        report_year,
        report_month,
        monthly_net_vnd,
        SUM(monthly_net_vnd) OVER (
            PARTITION BY store_id
            ORDER BY report_year, report_month
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS running_net_vnd
    FROM monthly_store
)
SELECT *
FROM with_running_total
ORDER BY store_id, report_year, report_month;
~~~

Với dữ liệu mẫu, CH-BAC có **tháng 11: 2.100.000** và **tháng 12: 800.000 VND**, nên tổng lũy kế sau tháng 12 là **2.900.000 VND** (giả sử chỉ có hai tháng trong dữ liệu). CH-NAM chỉ có tháng 11 **560.000 VND**; truy vấn không tự sinh dòng tháng 12 bằng 0 nếu tháng đó không có đơn hợp lệ.

**Chú ý về kỳ thiếu:** nếu cần biểu đồ có đủ các tháng, hãy dùng bảng lịch (*calendar spine*) để tạo tháng không phát sinh; sau đó `LEFT JOIN` số liệu theo đúng hạt và quy định `NULL` so với `0`. Nếu báo cáo có nhiều năm, không được nhóm chỉ theo tháng `11` vì sẽ trộn tháng 11 của các năm khác nhau.

**Chú ý về phạm vi lũy kế:** nếu lọc chỉ năm 2026 **trước** CTE window, tổng lũy kế là trong năm 2026; nếu tính window trên tất cả dữ liệu rồi lọc ngoài, con số có thể bao gồm các năm trước. Đây là một quyết định KPI, không đơn thuần là khác vị trí `WHERE`.

## 11. Lựa chọn CTE hay truy vấn con

| Nhu cầu | CTE | Truy vấn con |
|---|---|---|
| Nhiều bước chuyển đổi có tên và hạt rõ | **Ưu tiên**: dễ chia từng tầng và bàn giao | Có thể lồng sâu gây khó đọc |
| Một phép tổng hợp ngắn cần lọc ở tầng ngoài | Hợp lệ | **Derived table** trong `FROM` thường gọn |
| Lấy đúng một giá trị tổng tham chiếu | Hợp lệ nếu cần tái sử dụng | **Scalar subquery** thường rõ mục đích |
| Kiểm tra có/không có liên hệ theo một hàng ngoài | Có thể dựng tập khóa rồi JOIN | **EXISTS/NOT EXISTS** thường phù hợp |
| Cần áp dụng thứ hạng hoặc tỷ trọng trước khi lọc kết quả | Dễ thêm tầng `ranked`/`with_share` | Truy vấn ngoài trên derived table cũng tương đương |
| Cần kết quả được lưu giữa nhiều câu SQL hoặc qua nhiều lần chạy | Không phù hợp nếu chỉ là CTE thường | Truy vấn con cũng không lưu kết quả; cần bảng/vật thể khác |

**Không có quy tắc “CTE luôn nhanh hơn subquery” hoặc ngược lại.** Trình tối ưu của mỗi hệ có thể tạo kế hoạch giống nhau hoặc khác nhau. Chọn cấu trúc dễ kiểm soát **đúng nghiệp vụ**, sau đó đo hiệu năng thực tế với dữ liệu và công cụ đang dùng.

### 11.1. Khi nào nên dùng bảng tạm, view hoặc mô hình BI dùng chung?

- **View:** có thể đóng gói công thức, nhưng bản thân view thông thường không đồng nghĩa dữ liệu đã lưu vật lý; phụ thuộc hệ quản trị.
- **Bảng tạm:** hữu ích khi cần chia nhiều câu SQL, kiểm tra từng bước hoặc tái sử dụng kết quả trong một phiên; cần quản lý vòng đời và khối lượng dữ liệu.
- **Bảng tổng hợp/materialized view:** phù hợp khi nhiều dashboard cùng dùng kết quả và cần thời gian phản hồi thấp; phải có lịch refresh, đối soát và quy định dữ liệu trễ.
- **Semantic layer:** lưu định nghĩa KPI dùng chung trong Power BI/Tableau/Looker hoặc tầng warehouse để tránh mỗi báo cáo viết một công thức khác.

CTE là **kỹ thuật cấu trúc truy vấn**, không thay thế quyết định về kiến trúc dữ liệu, mô hình fact/dimension hoặc phiên bản KPI.

## 12. Hiệu năng và tính an toàn khi triển khai

Một truy vấn dễ đọc vẫn có thể chậm hoặc làm sai số nếu vận hành chưa đúng. Khi chuyển từ ví dụ nhỏ lên kho dữ liệu lớn:

1. **Lọc sớm khi không làm đổi nghĩa KPI.** Giới hạn kỳ và trạng thái từ nguồn để giảm dòng xử lý; không lọc sớm nếu mục tiêu là tính mẫu số toàn phạm vi trước khi lọc hiển thị.
2. **Chọn cột cần thiết.** Hạn chế `SELECT *` ở pipeline lớn; chỉ lấy trường phục vụ KPI, khóa và đối soát. Việc dùng `SELECT *` trong vài ví dụ nhỏ là để minh họa tầng kết quả.
3. **Kiểm tra hạt và join cardinality.** Đếm dòng/khóa trước và sau JOIN, đặc biệt với lịch sử dimension, bridge nhiều–nhiều và dữ liệu khách hàng.
4. **Đọc execution plan.** Dùng `EXPLAIN` hoặc công cụ kế hoạch truy vấn của hệ thống để nhận diện scan, sort, shuffle, join lớn hoặc tính lại CTE nhiều lần.
5. **Cân nhắc chỉ mục/phân vùng và khả năng tối ưu điều kiện ngày.** Ví dụ có thể phân vùng theo ngày, hoặc dùng cột ngày đã chuẩn hóa để lọc; hàm biến đổi trực tiếp trên cột lọc đôi khi khiến hệ thống khó tận dụng index/partition.
6. **Không mặc định CTE materialize.** Một CTE dùng nhiều lần có thể được thực thi khác nhau giữa PostgreSQL, SQL Server, BigQuery, Snowflake hoặc các công cụ khác.
7. **Dùng tham số** cho ngày, cửa hàng hoặc điều kiện từ người dùng; không ghép chuỗi SQL từ dữ liệu nhập tự do.
8. **Áp dụng phân quyền ở lớp dữ liệu/truy vấn.** `WHERE store_id = ...` do người dùng sửa trên giao diện không phải cơ chế bảo mật đầy đủ.
9. **Ghi phiên bản và snapshot.** Cùng truy vấn có thể ra số khác nếu dữ liệu cập nhật; cần `snapshot_id`, mốc refresh, phiên bản công thức và kết quả đối soát để tái lập.
10. **Đánh giá kết quả và chi phí cùng nhau.** Một truy vấn nhanh nhưng bỏ sót hoàn tiền, nhân bản đơn hoặc mất quyền truy cập không phải tối ưu thành công.

### 12.1. NULL, số âm, mẫu số bằng 0

Trong SQL, `gross_vnd - discount_vnd - refund_vnd` sẽ trở thành `NULL` khi một thành phần là `NULL` ở nhiều hệ quản trị. Khi dùng `SUM()`, `NULL` thường bị bỏ qua, có thể khiến doanh thu thiếu mà không có cảnh báo.

Do đó:

- Nếu dữ liệu nghiệp vụ khẳng định trường không thể thiếu, **kiểm tra NOT NULL và chặn bản ghi lỗi**; không tự coi `NULL` là 0.
- Chỉ `COALESCE(refund_vnd, 0)` khi đã có quy tắc nguồn rằng `NULL` có nghĩa **không phát sinh hoàn tiền**, không phải “chưa nhận thông tin”.
- Trường tiền âm có thể hợp lệ do điều chỉnh, nhưng cần biết KPI có cho phép âm và AOV/tỷ trọng sẽ diễn giải thế nào.
- Dùng `NULLIF(denominator, 0)` hoặc hàm chia an toàn phù hợp; với 0 đơn, **AOV không xác định**, không tự hiển thị 0 VND/đơn.
- Làm tròn để **hiển thị**, không làm tròn tiền/tỷ lệ trung gian tùy tiện rồi mới cộng.

### 12.2. Thời gian và tính nhất quán khi refresh

Trong bài, `created_date_local` đã là ngày theo giờ Việt Nam. Nếu dữ liệu thực ở `created_at_utc`, phải thống nhất phép chuyển sang `Asia/Ho_Chi_Minh` trước khi tạo ngày báo cáo; không đơn giản cộng `+7` bằng cách cố định cho **mọi múi giờ**. Khi dùng timestamp UTC cho khoảng tháng 11 ở Việt Nam, hai biên tương ứng là **2026-10-31 17:00:00 UTC** (bao gồm) và **2026-11-30 17:00:00 UTC** (không bao gồm).

Với báo cáo cập nhật định kỳ, cần đọc dữ liệu từ một snapshot nhất quán, hoặc xác định điểm cắt thích hợp. Nếu CTE nguồn đọc dữ liệu đang thay đổi trong lúc truy vấn, cách bảo đảm tính nhất quán phụ thuộc hệ quản trị và cơ chế transaction/snapshot isolation. Khi BI tạo bản phát hành, lưu **ID snapshot và kết quả đối soát** thay vì chỉ ghi ngày chạy.

## 13. Quy trình kiểm thử truy vấn theo từng tầng

Không nên chỉ so hình dashboard với cảm giác “con số có vẻ hợp lý”. Hãy có đáp án độc lập và chạy từng bước:

| Mã kiểm tra | Đầu vào/thao tác | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Lọc kỳ 11/2026 và `COMPLETED` tại CTE đầu | Đúng **5 dòng**, 5 `order_id` khác nhau; loại O-104, O-107, O-108 |
| **AC-02** | Tính `net_vnd` cho O-101 và O-105 | Lần lượt **900.000** và **700.000 VND** |
| **AC-03** | Tổng doanh thu từ CTE đơn hợp lệ | **2.660.000 VND**; đối soát tổng gross 3.000.000 − discount 220.000 − refund 120.000 |
| **AC-04** | Nhóm theo cửa hàng | CH-BAC **3 đơn/2.100.000 VND**, CH-NAM **2 đơn/560.000 VND** |
| **AC-05** | Tính AOV từng cửa hàng và toàn bộ | CH-BAC **700.000**, CH-NAM **280.000**, toàn bộ **532.000 VND/đơn** |
| **AC-06** | Tính tỷ trọng trên tất cả cửa hàng được phép xem | CH-BAC khoảng **78,95%**, CH-NAM khoảng **21,05%**; tổng tỷ trọng khoảng **100%** sau làm tròn |
| **AC-07** | Tính tỷ trọng rồi chỉ hiển thị cửa hàng có doanh thu ≥ 1 triệu | CH-BAC vẫn khoảng **78,95%** nếu mẫu số giữ toàn hệ thống; không tự thành 100% |
| **AC-08** | Thay `JOIN` đơn/dòng hàng chưa tổng hợp vào KPI | Nhận diện doanh thu sai **3.560.000 VND**; truy vấn không được dùng làm KPI chính thức |
| **AC-09** | Truy vấn `EXISTS` cửa hàng thuộc NORTH | Kết quả **2.100.000 VND** theo giả định dimension, không nhân số dòng đơn |
| **AC-10** | Giả lập `NULL` ở một thành phần tiền và kỳ không có đơn | Báo lỗi dữ liệu thiếu theo chính sách; kỳ không có mẫu số trả AOV/tỷ lệ **NULL/N/A** |
| **AC-11** | Xếp hạng hai cửa hàng theo doanh thu | CH-BAC **hạng 1**, CH-NAM **hạng 2**; nếu hòa điểm có quy tắc thứ tự rõ |
| **AC-12** | Chạy lại trên cùng snapshot, cùng quyền, cùng định nghĩa KPI | Số dòng, doanh thu, thứ hạng, AOV và tỷ trọng **không đổi**; có bằng chứng để tái lập |

Mỗi lần thử nên ghi **mã KPI, SQL/rule version, snapshot, bộ lọc, ngữ cảnh quyền, đáp án độc lập, kết quả thực tế, trạng thái PASS/FAIL và người kiểm tra**. Kiểm tra cả **tổng phụ** và **grand total**: dòng tổng AOV phải là tổng doanh thu / tổng số đơn, không phải trung bình đơn giản của hai AOV cửa hàng.

### 13.1. Cách tách truy vấn để gỡ lỗi

Khi kết quả sai, thay `SELECT` cuối bằng một câu truy vấn thử ở **tầng đang nghi ngờ**, ví dụ:

~~~sql
WITH november_completed AS (
    SELECT
        order_id,
        store_id,
        gross_vnd - discount_vnd - refund_vnd AS net_vnd
    FROM fact_order
    WHERE created_date_local >= DATE '2026-11-01'
      AND created_date_local <  DATE '2026-12-01'
      AND status = 'COMPLETED'
)
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT order_id) AS unique_order_count,
    SUM(net_vnd) AS check_net_vnd
FROM november_completed;
-- 5, 5, 2.660.000
~~~

Sau khi tầng này PASS, mới kiểm tra tầng nhóm, rồi tầng chia tỷ lệ và xếp hạng. Không cần sao chép cả truy vấn sang một bản sửa thủ công không được quản lý; có thể lưu câu SQL thử nghiệm kèm ID kiểm thử trong hệ thống quản lý mã/kiểm thử của nhóm.

## 14. Bài tập tự thực hành: nhiều tầng SQL cho báo cáo cửa hàng

**Tình huống và dữ liệu độc lập**, không cộng với ví dụ mục 2. Bảng `practice_orders` cũng có một dòng/đơn và cột `created_date_local` đã chuẩn hóa theo giờ Việt Nam. Doanh thu thuần = `gross_vnd - discount_vnd - refund_vnd`. Chỉ tính đơn `COMPLETED` trong tháng 11/2026.

| order_id | created_date_local | store_id | status | gross_vnd | discount_vnd | refund_vnd |
|---|---|---|---|---:|---:|---:|
| T-01 | 2026-11-02 | CH-A | COMPLETED | 700.000 | 100.000 | 0 |
| T-02 | 2026-11-04 | CH-A | COMPLETED | 300.000 | 0 | 0 |
| T-03 | 2026-11-05 | CH-B | COMPLETED | 500.000 | 50.000 | 50.000 |
| T-04 | 2026-11-07 | CH-B | CANCELLED | 200.000 | 0 | 0 |
| T-05 | 2026-11-09 | CH-A | COMPLETED | 200.000 | 0 | 0 |
| T-06 | 2026-11-14 | CH-B | COMPLETED | 300.000 | 0 | 0 |
| T-07 | 2026-12-01 | CH-A | COMPLETED | 100.000 | 0 | 0 |

**Yêu cầu thực hành:**

1. Viết CTE `valid_orders` lọc đúng tháng 11 và trạng thái hoàn tất, tính `net_vnd`.
2. Viết CTE `store_summary` tính tổng doanh thu, số đơn, AOV và xếp hạng theo doanh thu. Nêu **hạt đầu ra** của từng CTE.
3. Tính tỷ trọng doanh thu theo cửa hàng bằng **một trong hai cách**: scalar subquery trên tổng của `store_summary`, hoặc `SUM(...) OVER ()`. Giải thích lý do không lấy trung bình tỷ trọng.
4. Thêm truy vấn ngoài chỉ lấy cửa hàng có doanh thu **ít nhất 800.000 VND**, nhưng vẫn hiển thị tỷ trọng trên toàn bộ doanh thu hợp lệ của tháng 11.
5. Nếu bảng dòng sản phẩm chứa **hai dòng cho T-01**, một dòng cho mỗi đơn hợp lệ còn lại, dự đoán doanh thu sai khi JOIN trực tiếp và cộng tiền toàn đơn; đề xuất cách sửa.
6. Đề xuất hai AC: một AC kiểm tra `COUNT(*) = COUNT(DISTINCT order_id)` trong lớp đơn; một AC kiểm tra tổng doanh thu và quyền truy cập sau khi bổ sung bộ lọc cửa hàng.

### Gợi ý tự đối chiếu

- Tập đơn hợp lệ là **T-01, T-02, T-03, T-05, T-06** (5 đơn). Doanh thu thuần lần lượt: **600.000, 300.000, 400.000, 200.000, 300.000 VND**.
- **CH-A:** 600.000 + 300.000 + 200.000 = **1.100.000 VND**, **3 đơn**, AOV ≈ **366.666,67 VND/đơn**.
- **CH-B:** 400.000 + 300.000 = **700.000 VND**, **2 đơn**, AOV = **350.000 VND/đơn**.
- **Toàn bộ:** **1.800.000 VND**, **5 đơn**, AOV = **360.000 VND/đơn**.
- Tỷ trọng toàn bộ: CH-A **61,11%**, CH-B **38,89%**. Thứ hạng CH-A = 1, CH-B = 2.
- Điều kiện doanh thu ≥ 800.000 chỉ hiển thị **CH-A**; tỷ trọng của CH-A vẫn là **61,11%** nếu mẫu số tính trước khi lọc hiển thị, không phải 100%.
- Nếu T-01 bị lặp một lần sau JOIN, tổng sai là **1.800.000 + 600.000 = 2.400.000 VND**. Sửa bằng cách tính KPI ở bảng đơn trước khi JOIN, hoặc tổng hợp bảng dòng hàng về đúng một dòng/đơn.

## 15. Checklist khi đưa truy vấn vào báo cáo BI

- [ ] Mỗi CTE/truy vấn con có **mục đích rõ** và biết **một dòng đầu ra đại diện cho gì**?
- [ ] Trạng thái, kỳ, mốc thời gian, múi giờ, đơn vị và ngoại lệ KPI đã được chốt?
- [ ] Khóa gốc duy nhất và JOIN không làm nhân số đo ở hạt không phù hợp?
- [ ] Các phép `SUM`, `COUNT`, `DISTINCT`, `GROUP BY`, `HAVING`, `WHERE` được dùng ở đúng tầng?
- [ ] Truy vấn con vô hướng trả đúng **một giá trị**; truy vấn tương quan dùng `EXISTS`/`NOT EXISTS` theo đúng câu hỏi?
- [ ] Tử số và mẫu số của tỷ lệ/AOV được tổng hợp trong cùng phạm vi; có xử lý mẫu số 0 và `NULL`?
- [ ] Bộ lọc **trước/sau** phép tính tỷ trọng và window function đã phản ánh đúng ý nghĩa báo cáo?
- [ ] Có số liệu thử và đáp án độc lập cho từng tầng, tổng phụ, grand total và tình huống JOIN lỗi?
- [ ] Đã kiểm tra phiên bản dữ liệu, snapshot, quyền xem/xuất, kết quả khi refresh và khi thay bộ lọc?
- [ ] Với dữ liệu thật, đã kiểm tra execution plan và hiệu năng thay vì giả định CTE luôn nhanh?
- [ ] Có lưu SQL/rule version và bằng chứng đối soát để tái lập số liệu sau khi báo cáo được công bố?

**Ghi nhớ:** CTE giúp chia một câu hỏi kinh doanh thành những bước SQL có tên; truy vấn con giúp bọc một phép tính, một bảng dẫn xuất hoặc một điều kiện tồn tại ngay nơi cần dùng. Chúng chỉ làm báo cáo đáng tin cậy khi mỗi bước giữ đúng **mức hạt, định nghĩa KPI, phạm vi bộ lọc và quan hệ dữ liệu**. Trong BI, mục tiêu cuối cùng không phải truy vấn ngắn nhất mà là **con số có thể giải thích, đối soát và lặp lại**.
