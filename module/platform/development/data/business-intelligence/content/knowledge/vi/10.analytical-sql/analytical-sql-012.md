# Khoanh vùng sai lệch giữa SQL và báo cáo theo từng chiều và bộ lọc

Một truy vấn SQL cho thấy **1,4 triệu VND** tiền bán trong tháng, nhưng dashboard Power BI chỉ hiển thị **750 nghìn VND**. Hai kết quả không nhất thiết có một bên tính sai: báo cáo có thể đang lọc một kênh bán, loại các sản phẩm chưa ánh xạ, áp dụng quyền xem dữ liệu, hoặc dùng một ngày nghiệp vụ khác. Điều cần làm không phải sửa số tổng cho bằng nhau, mà là **xác định chính xác tập bản ghi và phép tính nào làm phát sinh chênh lệch**.

Trong chương **SQL phân tích** của chương trình **Business Intelligence (BI)**, bài này hướng dẫn phương pháp đối soát **SQL ↔ tập dữ liệu mô hình ↔ measure ↔ báo cáo**, dùng các chiều như kênh, khu vực, sản phẩm và thời gian để thu hẹp nguyên nhân. Phương pháp áp dụng cho bảng tính Excel, Power BI, Tableau hoặc Looker, đồng thời hỗ trợ kiểm tra chất lượng dữ liệu trước khi dùng báo cáo để ra quyết định kinh doanh.

> **Nguyên tắc:** Chỉ so sánh hai con số khi chúng có cùng **định nghĩa chỉ số, kỳ, múi giờ, đối tượng, trạng thái dữ liệu, đơn vị tiền, quyền truy cập và ngữ cảnh bộ lọc**. Sau đó đối chiếu từ tổng xuống từng chiều, từng tổ hợp chiều và cuối cùng tới khóa giao dịch.

## 1. Kết quả học tập

Sau khi học xong, bạn có thể:

1. Lập một **hợp đồng đối soát** cho KPI: tử số/mẫu số, độ hạt, thời gian, trạng thái, nguồn và điều kiện lọc.
2. Chụp lại đầy đủ **filter context** trong báo cáo, kể cả các bộ lọc ít nhìn thấy như relationship, visual interaction và row-level security.
3. Dùng SQL `GROUP BY`, `LEFT JOIN`, `FULL OUTER JOIN` và truy vấn **anti-join** để khoanh vùng chênh lệch.
4. Lập **bảng sai lệch theo chiều** và **cầu đối soát** thể hiện mỗi nguyên nhân giải thích bao nhiêu VND.
5. Phân biệt lỗi dữ liệu, lỗi mô hình/measure, khác biệt định nghĩa và khác biệt phạm vi hợp lệ; đề xuất kiểm tra hồi quy sau khi sửa.

## 2. Chênh lệch có thể xuất hiện ở lớp nào?

Luồng tạo báo cáo BI thường có nhiều lớp. Mỗi lớp có thể làm thay đổi tập bản ghi, nhóm dữ liệu hoặc cách tính.

| Lớp | Hoạt động | Dấu hiệu sai lệch thường gặp |
|---|---|---|
| **Hệ thống nguồn** | Phát sinh và điều chỉnh giao dịch. | Bản ghi bị gửi lặp, hủy/hoàn đến muộn, dữ liệu chưa chốt. |
| **ETL/ELT và bảng SQL** | Nạp, chuẩn hóa và tổng hợp dữ liệu. | Dòng bị loại khi nạp, sai múi giờ, nhân dòng sau JOIN, phiên bản cũ chưa cập nhật. |
| **Semantic model** | Quan hệ bảng, measure, vai trò ngày, định nghĩa chiều. | Sai cardinality, lọc lan truyền không mong muốn, measure khác công thức SQL. |
| **Báo cáo/trang/visual** | Slicer, bộ lọc ẩn, bookmark, drill-through, biểu đồ. | Một trang lọc WEB, biểu đồ Top N chỉ hiện nhóm lớn, bộ lọc tương tác từ visual khác. |
| **Quyền và bản phát hành** | RLS, quyền workspace, lịch refresh, cache. | Người dùng chỉ thấy một vùng, dataset chưa tải giao dịch mới, phiên bản báo cáo khác. |

Phải **định vị lớp gây khác biệt** trước khi sửa: nếu SQL nguồn và bảng phục vụ BI đã lệch nhau, sửa định dạng biểu đồ không giải quyết được; nếu dữ liệu đúng mà trang đang có bộ lọc WEB, chạy lại pipeline cũng không làm báo cáo “khớp”.

### 2.1. Phân biệt ba loại sai lệch

- **Khác biệt hợp lệ về phạm vi:** SQL tổng mọi kênh, báo cáo chỉ kênh WEB. Cần làm rõ yêu cầu, không tự coi filter là lỗi.
- **Lỗi chất lượng/mô hình:** một sản phẩm của fact bị mất vì JOIN bảng chiều không khớp, hoặc doanh thu bị nhân do khóa chiều trùng.
- **Khác biệt phương pháp tính:** SQL tính tiền trước hoàn trả, measure trừ hoàn tiền; hoặc AOV dùng số dòng thay vì số đơn. Cần thống nhất KPI và tái tính, không chỉ đổi bộ lọc.

## 3. Khóa chặt ngữ cảnh trước khi đối soát

Muốn lặp lại kết quả, ghi một **phiếu đối soát** cho cả SQL và báo cáo.

| Thuộc tính | Giá trị minh họa cần xác nhận |
|---|---|
| Tên KPI | `Tiền bán hợp lệ (VND)` — tổng tiền hàng của các dòng bán hoàn tất. |
| Công thức | `SUM(net_amount_vnd)` sau khi chọn đúng dòng hợp lệ. |
| Độ hạt nguồn | Một dòng hàng bán, khóa `line_id` trong hệ thống giả định. |
| Trạng thái | Chỉ `COMPLETED`, không tính `CANCELLED`. |
| Ngày nghiệp vụ | `business_date_vn` theo **Asia/Ho_Chi_Minh**. |
| Khoảng kỳ | `2026-11-01 <= ngày < 2026-12-01`. |
| Tiền tệ | VND đã chuẩn hóa; không cộng trực tiếp tiền nhiều loại. |
| Phạm vi tổ chức | Tất cả kênh/vùng, trừ khi bộ lọc hoặc quyền làm hẹp. |
| Phiên bản dữ liệu | Cùng lần chốt, cùng chính sách điều chỉnh dữ liệu đến muộn. |
| Nguồn SQL | Tên dataset, phiên bản SQL, schema và môi trường chạy. |
| Nguồn báo cáo | Tên báo cáo, trang, visual, measure, phiên bản phát hành và lần refresh. |
| Người kiểm tra | Người quản lý KPI và đầu mối kỹ thuật/BI xác nhận. |

Các mức thời gian cần phân biệt: **thời điểm nghiệp vụ của giao dịch**, **thời điểm cập nhật bản ghi nguồn**, **thời điểm pipeline nạp**, và **thời điểm dataset báo cáo refresh**. “Cùng xem tháng 11” chưa đủ nếu SQL đã nhận một khoản điều chỉnh trong khi báo cáo chưa làm mới.

### 3.1. Chụp filter context đầy đủ

Khi nhận báo cáo “sai số”, ghi lại trước khi thay đổi bất cứ bộ lọc nào:

1. Bộ lọc ở **toàn báo cáo**, **trang**, **visual**, slicer và các lựa chọn mặc định.
2. Bộ lọc qua **cross-filter/cross-highlight**, tương tác giữa visual, drill-through và bookmark đã lưu.
3. Bộ lọc **Top N**, điều kiện chỉ hiện bản ghi khác 0, bộ lọc trên measure, ẩn nhóm BLANK/Unknown.
4. Các trường/quan hệ **ngày** đang dùng: ngày đặt, ngày hoàn tất, ngày ghi nhận hay ngày snapshot.
5. **RLS/row-level security**, vai trò người dùng, quyền ở nguồn dữ liệu và các điều kiện mặc định từ semantic layer.
6. Lần refresh cuối của dữ liệu, phiên bản model/report, tham số của truy vấn và trạng thái cache nếu liên quan.

Đừng dựa vào một ảnh chụp con số tổng. Cần lưu **giá trị bộ lọc, tên measure, tên visual, thời điểm, người/role xem và bản xuất bảng dữ liệu** đủ chi tiết để tái hiện phép tính.

## 4. Bộ dữ liệu giả định xuyên suốt

Giả sử bảng **`fact_sales_line`** đã chuẩn hóa có **một dòng cho một dòng hàng bán**, không trùng khóa `line_id`; tiền `net_amount_vnd` là **VND**, không xét thuế/phí/hoàn trả ở ví dụ này. Để tính tiền bán tháng 11/2026, chỉ chọn **COMPLETED**, theo ngày nghiệp vụ Việt Nam.

| Dòng | Đơn | Ngày VN | Kênh | Vùng | Sản phẩm | Trạng thái | Tiền (VND) |
|---|---|---|---|---|---|---|---:|
| L01 | O01 | 04/11 | WEB | NORTH | P01 | COMPLETED | 400.000 |
| L02 | O01 | 04/11 | WEB | NORTH | P02 | COMPLETED | 200.000 |
| L03 | O02 | 05/11 | POS | SOUTH | P01 | COMPLETED | 300.000 |
| L04 | O03 | 06/11 | WEB | SOUTH | P03 | COMPLETED | 150.000 |
| L05 | O04 | 06/11 | POS | NORTH | P02 | COMPLETED | 250.000 |
| L06 | O05 | 07/11 | WEB | NORTH | P99 | COMPLETED | 100.000 |
| L07 | O06 | 08/11 | POS | SOUTH | P02 | CANCELLED | 120.000 |
| L08 | O07 | 01/12 | WEB | SOUTH | P01 | COMPLETED | 80.000 |

Trong bảng này, **NORTH/SOUTH** là mã vùng giả định, không phải dữ liệu địa lý thực. Các dòng L01–L06 là **6 dòng hàng hợp lệ** của tháng 11, thuộc **5 đơn phân biệt**; L07 là đơn hủy, L08 thuộc tháng 12 nên không tính.

**Bảng `dim_product` minh họa** có các mã duy nhất **P01, P02, P03**, **không có P99**. Trong khi đó, báo cáo đang sử dụng một view có **INNER JOIN** từ fact sang `dim_product`, và trên trang báo cáo có bộ lọc **`channel_code = 'WEB'`**.

### 4.1. Hai kết quả ban đầu

| Kết quả | Phạm vi thật sự được tính | Tiền bán |
|---|---|---:|
| **SQL chuẩn trên fact** | COMPLETED, tháng 11, **mọi kênh**, kể cả P99. | **1.400.000 VND** |
| **Báo cáo BI** | COMPLETED, tháng 11, **WEB**, chỉ sản phẩm tìm thấy `dim_product`. | **750.000 VND** |
| **Sai lệch: BI − SQL** | Chênh lệch giữa hai tập chưa đồng nhất phạm vi. | **−650.000 VND** |

Đây là **bài toán có hai nguyên nhân độc lập**. Mục tiêu không phải quyết định báo cáo 750.000 là sai chỉ bằng phép trừ; mục tiêu là chỉ ra **điều kiện nào loại 550.000** và **JOIN nào loại thêm 100.000**.

## 5. Bước đầu: xác nhận số tổng SQL từ bảng fact

Ví dụ SQL dưới đây sử dụng cú pháp **PostgreSQL**. Bảng đã có cột `business_date_vn` kiểu **DATE** theo đúng giờ Việt Nam; `net_amount_vnd` là kiểu **NUMERIC** đã được kiểm tra và quy đổi; khóa dòng không trùng; báo cáo dùng cùng phiên bản dữ liệu.

~~~sql
SELECT
    COUNT(*) AS sale_lines,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(net_amount_vnd) AS sql_amount_vnd
FROM fact_sales_line
WHERE business_date_vn >= DATE '2026-11-01'
  AND business_date_vn <  DATE '2026-12-01'
  AND status = 'COMPLETED';
~~~

Kết quả kỳ vọng:

| sale_lines | distinct_orders | sql_amount_vnd |
|---:|---:|---:|
| **6** | **5** | **1.400.000** |

Đừng dùng `COUNT(*)` như số đơn: đơn O01 có hai dòng. Nếu một mã đơn có thể trùng giữa các hệ thống, cần đếm **khóa đơn ghép** đã chuẩn hóa, không chỉ `order_id`.

**Cẩn thận với đồng tiền và dấu:** nếu nguồn chứa cả tiền VND và USD chưa chuẩn hóa, `SUM(net_amount_vnd)` theo thiết kế ở trên sẽ không hợp lệ. Nếu `net_amount_vnd` đã chứa khoản hoàn âm hay quy tắc giảm trừ, phải ghi đúng định nghĩa KPI trước khi dùng số tổng để đối chiếu.

## 6. Khoanh vùng theo từng chiều và tổ hợp chiều

Một phép so sánh tổng chỉ cho biết **có chênh lệch**, chưa cho biết chênh ở đâu. Hãy giữ nguyên hợp đồng thời gian, trạng thái, tiền tệ rồi **GROUP BY** theo các chiều có thể gây khác biệt.

### 6.1. Theo kênh bán

~~~sql
SELECT
    channel_code,
    COUNT(*) AS sale_lines,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(net_amount_vnd) AS amount_vnd
FROM fact_sales_line
WHERE business_date_vn >= DATE '2026-11-01'
  AND business_date_vn < DATE '2026-12-01'
  AND status = 'COMPLETED'
GROUP BY channel_code
ORDER BY channel_code;
~~~

| Kênh | Dòng | Đơn phân biệt | Tiền SQL |
|---|---:|---:|---:|
| WEB | 4 | 3 | **850.000 VND** |
| POS | 2 | 2 | **550.000 VND** |
| **Tổng** | **6** | **5** | **1.400.000 VND** |

Báo cáo chỉ hiển thị **WEB**. Nếu bỏ POS khỏi SQL đúng như filter của báo cáo, số chuẩn của SQL giảm từ **1.400.000 còn 850.000 VND**. **550.000 VND** trong tổng sai lệch ban đầu là **khác biệt phạm vi kênh**, chưa phải bằng chứng lỗi cộng tiền.

### 6.2. Theo khu vực

Nếu đối soát theo vùng trước khi lọc kênh, ta được:

| Vùng | SQL toàn bộ kênh |
|---|---:|
| NORTH | **950.000 VND** |
| SOUTH | **450.000 VND** |
| **Tổng** | **1.400.000 VND** |

Điểm quan trọng: nếu báo cáo còn lọc WEB, việc so sánh **NORTH 950.000** của SQL với **NORTH 600.000** của báo cáo là so hai tập khác phạm vi. Một chiều đơn lẻ có thể che giấu các nguyên nhân chồng lên nhau; cần tiếp tục phân tích **kênh × vùng**.

### 6.3. Ma trận kênh × vùng: bản đồ sai lệch

~~~sql
SELECT
    channel_code,
    region_code,
    COUNT(*) AS sale_lines,
    SUM(net_amount_vnd) AS amount_vnd
FROM fact_sales_line
WHERE business_date_vn >= DATE '2026-11-01'
  AND business_date_vn < DATE '2026-12-01'
  AND status = 'COMPLETED'
GROUP BY channel_code, region_code
ORDER BY channel_code, region_code;
~~~

Giả sử xuất **bảng dữ liệu đang hiển thị** của báo cáo (không tự bổ sung nhóm bị ẩn). Bảng đối soát:

| Kênh | Vùng | SQL gốc | BI xuất ra | BI − SQL |
|---|---|---:|---:|---:|
| WEB | NORTH | 700.000 | 600.000 | **−100.000** |
| WEB | SOUTH | 150.000 | 150.000 | 0 |
| POS | NORTH | 250.000 | *Không có nhóm* | **−250.000*** |
| POS | SOUTH | 300.000 | *Không có nhóm* | **−300.000*** |
| **Tổng** | | **1.400.000** | **750.000** | **−650.000** |

*Hai giá trị chênh lệch ở dòng POS được tính bằng cách quy ước **nhóm không hiện trong bản xuất BI đóng góp 0 vào tổng đang hiển thị**. “Không có nhóm” không đồng nghĩa với **measure bằng 0** hoặc **dữ liệu nguồn bằng 0**; phải giữ cờ phân biệt khi kiểm tra.*

Ma trận này chỉ ra:

- Toàn bộ hai nhóm **POS** không xuất hiện → kiểm tra **bộ lọc kênh, quyền RLS hoặc điều kiện loại POS**.
- **WEB/SOUTH khớp hoàn toàn** → không có dấu hiệu lệch ở tổ hợp này trong ví dụ.
- **WEB/NORTH thiếu 100.000** → cần đối chiếu tiếp **sản phẩm và khóa dòng** trong chính tổ hợp WEB/NORTH.

**Không cộng các sai lệch trên những lát cắt chồng lấn.** Chênh lệch theo vùng NORTH và chênh lệch theo kênh WEB có thể cùng chứa dòng L06. Chỉ cộng các phần khi chúng tạo thành **phân hoạch không trùng**, như từng ô duy nhất của ma trận kênh × vùng, hoặc như các bước loại trừ tuần tự ở cầu đối soát.

## 7. Tìm chênh lệch ở cấp sản phẩm và dòng giao dịch

### 7.1. Dò sản phẩm không khớp bảng chiều

Giữ đúng **WEB/NORTH** là phạm vi đang lệch. Dùng anti-join:

~~~sql
SELECT
    f.line_id,
    f.order_id,
    f.product_code,
    f.net_amount_vnd
FROM fact_sales_line AS f
WHERE f.business_date_vn >= DATE '2026-11-01'
  AND f.business_date_vn < DATE '2026-12-01'
  AND f.status = 'COMPLETED'
  AND f.channel_code = 'WEB'
  AND f.region_code = 'NORTH'
  AND NOT EXISTS (
      SELECT 1
      FROM dim_product AS p
      WHERE p.product_code = f.product_code
  );
~~~

Kết quả:

| line_id | order_id | product_code | net_amount_vnd |
|---|---|---|---:|
| **L06** | **O05** | **P99** | **100.000** |

SQL gốc giữ dòng L06, nhưng view của báo cáo dùng **INNER JOIN dim_product** chỉ có P01, P02, P03 nên **loại L06**. Đó là nguyên nhân của **100.000 VND còn thiếu** sau khi đồng nhất bộ lọc kênh.

### 7.2. Tái hiện chính xác logic báo cáo bằng SQL

~~~sql
SELECT
    COUNT(*) AS report_lines,
    COUNT(DISTINCT f.order_id) AS report_orders,
    SUM(f.net_amount_vnd) AS report_amount_vnd
FROM fact_sales_line AS f
INNER JOIN dim_product AS p
    ON p.product_code = f.product_code
WHERE f.business_date_vn >= DATE '2026-11-01'
  AND f.business_date_vn < DATE '2026-12-01'
  AND f.status = 'COMPLETED'
  AND f.channel_code = 'WEB';
~~~

Kết quả đúng với báo cáo giả định: **3 dòng hàng**, **2 đơn phân biệt**, **750.000 VND** (L01, L02, L04).

Truy vấn này **giải thích được kết quả**, nhưng không chứng minh rằng việc loại P99 là hợp lệ cho KPI. Nếu nhiệm vụ là đo toàn bộ tiền bán WEB, nên **bảo toàn fact** bằng LEFT JOIN sang bảng chiều có khóa duy nhất, gắn nhãn **Chưa ánh xạ** và mở lỗi chất lượng dữ liệu; chỉ loại nhóm nếu KPI quy định rõ và owner phê duyệt.

### 7.3. Đối soát tăng/giảm số dòng qua phép JOIN

Trước khi sửa INNER JOIN thành LEFT JOIN, kiểm tra khóa bảng chiều:

~~~sql
SELECT product_code, COUNT(*) AS row_count
FROM dim_product
GROUP BY product_code
HAVING COUNT(*) > 1 OR product_code IS NULL;
~~~

Nếu bảng chiều có mã trùng, ngay cả **LEFT JOIN** cũng có thể **nhân tiền bán**. Cần bảo đảm quan hệ nhiều–một đúng độ hạt, hoặc tìm phiên bản chiều phù hợp theo ngày hiệu lực nếu là **SCD Type 2**.

Trong ví dụ: **6 dòng fact đủ điều kiện**; INNER JOIN dim_product ở tất cả kênh còn **5 dòng, 1.300.000 VND**; sau lọc WEB còn **3 dòng, 750.000 VND**. Nếu phép nối tạo số dòng **lớn hơn** fact thì phải kiểm tra trùng khóa chiều hoặc quan hệ nhiều–nhiều, không dùng `SUM(DISTINCT amount)` để che lỗi.

## 8. Dùng SQL so khớp hai bảng kết quả theo cùng khóa

Khi chênh lệch lớn, nên xuất một bảng đối soát có **cùng grain, cùng chiều và cùng đơn vị**. Ví dụ có hai tập:

- **SQL gốc:** tổng tiền theo `channel_code, region_code`, mọi kênh.
- **Bản xuất báo cáo:** các tổ hợp `channel_code, region_code` đang được hiển thị ở visual, với tiền VND chưa làm tròn.

Truy vấn PostgreSQL sau dùng `VALUES` mô phỏng **bản xuất của báo cáo** để có thể thực hành không cần hệ thống BI. Trong dự án, thay CTE `report_export` bằng bảng snapshot đã trích xuất từ đúng visual và cùng thời điểm.

~~~sql
WITH sql_result AS (
    SELECT
        channel_code,
        region_code,
        SUM(net_amount_vnd) AS sql_amount_vnd
    FROM fact_sales_line
    WHERE business_date_vn >= DATE '2026-11-01'
      AND business_date_vn < DATE '2026-12-01'
      AND status = 'COMPLETED'
    GROUP BY channel_code, region_code
),
report_export(channel_code, region_code, report_amount_vnd) AS (
    VALUES
        ('WEB', 'NORTH', 600000::numeric),
        ('WEB', 'SOUTH', 150000::numeric)
)
SELECT
    COALESCE(s.channel_code, r.channel_code) AS channel_code,
    COALESCE(s.region_code, r.region_code) AS region_code,
    s.sql_amount_vnd,
    r.report_amount_vnd,
    COALESCE(r.report_amount_vnd, 0)
        - COALESCE(s.sql_amount_vnd, 0) AS delta_vnd,
    CASE
        WHEN r.channel_code IS NULL THEN 'MISSING_IN_REPORT'
        WHEN s.channel_code IS NULL THEN 'ONLY_IN_REPORT'
        ELSE 'BOTH'
    END AS presence_status
FROM sql_result AS s
FULL OUTER JOIN report_export AS r
  ON s.channel_code = r.channel_code
 AND s.region_code = r.region_code
ORDER BY channel_code, region_code;
~~~

**Vì sao FULL OUTER JOIN?** INNER JOIN giữa hai kết quả chỉ giữ những nhóm **cùng xuất hiện** và có thể làm biến mất cả kênh POS, chính là phần chênh lệch lớn nhất. FULL OUTER JOIN giữ cả **nhóm thiếu ở một phía**.

**Vì sao giữ cả cột số gốc và cờ hiện diện?** Hàm `COALESCE(..., 0)` ở đây **chỉ dùng để tính delta hiển thị của nhóm không có trong bản xuất**, không phải gán 0 cho dữ liệu bị thiếu về nghiệp vụ. Nếu thiếu là do dữ liệu chưa tải, tổng báo cáo cần được đánh dấu **chưa đầy đủ**, không xem là bằng 0. Truy vấn giả định khóa nhóm khác NULL; với chiều có NULL hợp lệ phải chuẩn hóa khóa hoặc dùng phép so khớp NULL tương thích.

**Kiểm tra thêm tính duy nhất của bảng kết quả:** mỗi phía phải có **tối đa một dòng trên một bộ `channel_code, region_code`**. Nếu bản xuất báo cáo còn chia theo tháng, ngành hàng hoặc một chiều ẩn mà chưa được tổng hợp về đúng grain, FULL OUTER JOIN vẫn có thể nhân dòng và báo sai delta.

## 9. Cầu đối soát: lượng hóa từng nguyên nhân

Khi đã xác định nguyên nhân, trình bày một **reconciliation bridge** theo các bước *không chồng lấn*:

| Bước | Phép biến đổi từ SQL gốc | Tác động | Số còn lại |
|---|---|---:|---:|
| 1 | Tiền bán SQL: mọi kênh, COMPLETED, tháng 11. | — | **1.400.000 VND** |
| 2 | Áp dụng đúng bộ lọc WEB của báo cáo: loại các dòng POS. | **−550.000 VND** | **850.000 VND** |
| 3 | Áp dụng INNER JOIN sản phẩm như view của báo cáo: loại WEB/P99 (L06). | **−100.000 VND** | **750.000 VND** |
| 4 | So với số BI xuất ra. | **0 VND chưa giải thích** | **750.000 VND** |

Tổng chênh lệch **−650.000 VND = −550.000 − 100.000**. Từ đây, hai hành động hoàn toàn khác nhau:

- **Bộ lọc WEB:** xác nhận với người yêu cầu liệu báo cáo vốn phải hiển thị một kênh hay toàn doanh nghiệp. Nếu là báo cáo WEB, cần so SQL cùng bộ lọc, không bỏ lọc chỉ để hai số bằng nhau.
- **Sản phẩm P99:** xác minh dữ liệu danh mục và yêu cầu của KPI. Nếu cần giữ tất cả tiền bán hợp lệ, chỉnh mô hình/đường JOIN để không đánh mất dòng P99, kèm cảnh báo nhóm chưa ánh xạ.

**Đừng dùng “điều chỉnh số cuối” để triệt chênh lệch.** Cầu đối soát phải dựa trên **tập khóa dòng và điều kiện biến đổi có thể tái chạy**, không dựa trên hệ số cân bằng thủ công.

## 10. Những nguyên nhân cần kiểm tra nếu ma trận chưa giải thích hết

### 10.1. Sai ngày, kỳ hoặc múi giờ

SQL có thể dùng `order_created_at` trong UTC, trong khi báo cáo dùng `completed_at` theo giờ Việt Nam. Một giao dịch ở **17:30 UTC ngày 30/11/2026** là **00:30 ngày 01/12/2026** tại Việt Nam; ở hai cách tính tháng, bản ghi thuộc kỳ khác nhau.

Kiểm tra:

1. Cột thời gian được dùng cho KPI là **ngày nào của quy trình**?
2. Mốc bắt đầu/cuối kỳ có dạng **[đầu kỳ, cuối kỳ)** không?
3. Cả hai phía dùng cùng timezone và cùng lịch tháng/năm tài chính?
4. Bộ lọc ngày trên visual có lan tới **đúng quan hệ thời gian** trong mô hình nhiều vai trò ngày hay không?
5. Một trong hai nguồn có dữ liệu bổ sung sau ngày chốt không?

Khi đối soát, chia tiếp theo **ngày** để tìm điểm lệch tập trung ở ranh giới kỳ hoặc vào ngày nguồn cập nhật muộn.

### 10.2. Measure khác công thức SQL

| Loại sai khác | Dấu hiệu | Cách thử |
|---|---|---|
| Gross so với Net | SQL cộng trước giảm giá, BI cộng sau giảm giá/hoàn tiền. | Đối chiếu từng thành phần gross, discount, refund với quy tắc kỳ. |
| Số đơn và số dòng hàng | SQL COUNT(*), BI DISTINCTCOUNT(order_id). | Chốt grain và đếm song song hai số. |
| Tỷ lệ, AOV | Hai phía cùng tổng tiền nhưng bình quân/tỷ lệ khác. | So **tử số, mẫu số** độc lập; chia sau khi tổng hợp theo tập lọc. |
| Null và zero | Báo cáo hiển thị 0 vì COALESCE, SQL trả NULL. | Kiểm tra nguồn bị thiếu hay thực sự bằng 0. |
| Định dạng/đơn vị | SQL trả VND, biểu đồ ghi **triệu VND** hoặc làm tròn. | So giá trị thô đã xuất, không chỉ nhãn trên trục. |
| Tiền tệ | SQL cộng VND, BI quy đổi từ USD theo tỷ giá khác. | Kiểm tra đồng tiền gốc, loại và ngày tỷ giá, hướng quy đổi. |

**Ví dụ AOV:** Tập SQL đầy đủ trong ví dụ có **5 đơn**, nên `1.400.000 / 5 = 280.000 VND/đơn`. Báo cáo chỉ có **2 đơn** sau lọc WEB và mất P99 nên `750.000 / 2 = 375.000 VND/đơn`. Đây không phải bằng chứng công thức AOV sai; **hai tập đơn khác nhau**. Không lấy bình quân đơn giản các AOV theo vùng để suy ra AOV toàn công ty.

### 10.3. Khác độ hạt hoặc cardinality của phép nối

Một đơn có ba dòng hàng, còn bảng thanh toán có hai dòng giao dịch thanh toán; JOIN hai bảng theo `order_id` tạo **3 × 2 = 6 dòng**. Nếu tiền đơn bị lặp, số tiền tăng mà số đơn DISTINCT có thể vẫn đúng.

Kiểm tra **số dòng trước/sau JOIN**, số khóa bị khớp 0/1/nhiều lần, bảng cha có khóa duy nhất không và có cần **tổng hợp mỗi bảng về một dòng/đơn trước khi ghép**. Với SCD Type 2, phải JOIN theo **surrogate key phiên bản** hoặc **ngày hiệu lực**, không theo mã sản phẩm đơn lẻ.

### 10.4. RLS, quyền, slicer và tương tác visual

Nếu chỉ một người hoặc một vai trò thấy chênh, kiểm tra **RLS/dynamic security**, bộ lọc truy vấn của tài khoản kết nối và quyền truy cập. Nếu chỉ một visual lệch, kiểm tra **visual-level filter, Top N, cross-highlight, measure lọc BLANK, bookmark**. Nếu toàn bộ báo cáo lệch nhưng SQL khớp bảng nguồn, kiểm tra **semantic model, refresh và bộ lọc trang/báo cáo**.

**Không cố vượt RLS để “làm SQL bằng dashboard”.** Phải đối chiếu bằng cùng phạm vi quyền được cấp hoặc nhờ chủ sở hữu dữ liệu hỗ trợ kiểm tra trên tập được phép. RLS có thể là nguyên nhân chênh lệch **hoàn toàn hợp lệ**.

### 10.5. Bản dữ liệu khác thời điểm hoặc phiên bản

Nếu SQL mới nhất có đơn đến muộn nhưng dataset báo cáo chưa refresh, kết quả sẽ lệch theo **thời điểm nạp**, thường tập trung ở những ngày gần hiện tại. Cần đối chiếu **data as-of**, thời điểm refresh, số phiên chạy và lịch sử cập nhật lại kỳ cũ; không sửa measure khi vấn đề thực chất là hai ảnh chụp dữ liệu khác nhau.

## 11. Quy trình khoanh vùng có thể tái sử dụng

~~~mermaid
flowchart TD
    A[Chụp KPI, SQL, report, quyền và thời điểm] --> B[Đồng nhất công thức, kỳ, đơn vị, trạng thái]
    B --> C[Đối soát số tổng trên cùng snapshot]
    C --> D{Còn lệch?}
    D -- Không --> E[Ghi nhận khác biệt do phạm vi/ngữ cảnh trước đó]
    D -- Có --> F[GROUP BY từng chiều quan trọng]
    F --> G[So sánh tổ hợp chiều bằng FULL OUTER JOIN]
    G --> H[Drill xuống khóa dòng, anti-join và phiên bản]
    H --> I[Xác định nguyên nhân ở nguồn, model hoặc filter]
    I --> J[Lập cầu đối soát và kiểm tra số dư chưa giải thích]
    J --> K[Sửa đúng lớp, đối soát lại và lưu kiểm thử hồi quy]
~~~

Một thứ tự làm việc cụ thể:

1. **Đóng băng bối cảnh**: lưu truy vấn SQL, snapshot kết quả xuất từ báo cáo, thời điểm refresh, các bộ lọc, quyền, phiên bản model.
2. **Đồng nhất hợp đồng KPI**: xem trạng thái, múi giờ, tiền tệ, kỳ, grain và các khoản giảm trừ.
3. **Kiểm tra tổng** trên đúng cùng nguồn/chốt dữ liệu. Nếu tổng không lệch, vẫn kiểm tra lát cắt quan trọng vì **sai lệch dương ở nhóm này có thể bù sai lệch âm ở nhóm khác**.
4. **Chia theo từng chiều**: ngày, kênh, vùng, sản phẩm, trạng thái; so các nhóm có cùng định nghĩa và nguồn gốc.
5. **Chia tiếp theo tổ hợp chiều** như kênh × vùng hoặc ngày × trạng thái. Chọn lát cắt giải thích được nhiều sai lệch nhất, không cắt vô hạn định.
6. **Drill tới mã bản ghi** ở các ô lệch; so danh sách khóa chỉ có ở SQL, chỉ có ở báo cáo, khớp khóa nhưng khác tiền.
7. **Kiểm tra logic lọc và JOIN** ở từng lớp; một thay đổi một lần để lượng hóa tác động.
8. **Lập cầu đối soát** và xác nhận `sai lệch ban đầu = tổng tác động đã xác định + phần chưa giải thích`.
9. **Sửa đúng chủ sở hữu**: dữ liệu nguồn, ETL, mô hình, measure hay cấu hình báo cáo. Phân biệt sửa lỗi với thay đổi phạm vi có chủ đích.
10. **Tạo kiểm thử hồi quy** ở tổng, theo chiều, theo tổ hợp chiều và một số khóa ngoại lệ, rồi thông báo thay đổi KPI nếu ảnh hưởng số đã công bố.

## 12. Mẫu bảng theo dõi sự cố số liệu

| Trường | Ý nghĩa |
|---|---|
| **incident_id, detected_at** | Mã và thời điểm phát hiện. |
| **metric_name, metric_contract_version** | Đúng chỉ số và phiên bản định nghĩa đang đối soát. |
| **sql_dataset, sql_query_version, data_as_of** | Bảng nguồn, truy vấn, lần dữ liệu chốt. |
| **report_name, page, visual, measure** | Vị trí có thể tái hiện kết quả báo cáo. |
| **filters, role, report_refresh_at** | Ngữ cảnh lọc, vai trò quyền, thời điểm refresh. |
| **dimension_grain** | Ngày/kênh/vùng/sản phẩm đang so và khóa nhóm. |
| **sql_value, bi_value, delta, unit** | Cùng đơn vị, cùng quy ước dấu **BI − SQL**. |
| **root_cause, affected_keys, impact** | Nguyên nhân, tập khóa bị ảnh hưởng và độ lớn sai lệch. |
| **owner, status, resolution** | Đơn vị xử lý, trạng thái điều tra, cách khắc phục và ngày xác nhận. |

Đối với dữ liệu nhạy cảm, chỉ lưu các mã tham chiếu và thông tin tối thiểu cần điều tra trong nơi được cấp quyền; không đưa toàn bộ thông tin cá nhân, token hay khóa truy cập vào file đối soát.

### 12.1. Tiêu chí “đã xử lý xong”

Không đóng sự cố chỉ vì hai thẻ số tổng đã bằng nhau. Ít nhất cần:

- **Tái chạy được** truy vấn đối soát với đúng snapshot và phạm vi.
- **Giải thích được toàn bộ sai lệch**: phần do phạm vi hợp lệ và phần do lỗi chất lượng/mô hình; nếu còn phần chưa giải thích, giữ trạng thái mở.
- **Số dòng và giá trị trước/sau JOIN không bị nhân/mất trái quy tắc**, các nhóm Unknown/NULL được quản lý rõ.
- **Kiểm tra theo ít nhất hai chiều độc lập và một tổ hợp chiều**, hoặc theo các chiều thực sự quyết định KPI; không chỉ kiểm tra tổng.
- **Xác nhận từ data owner/KPI owner** nếu phải đổi định nghĩa, nguồn có thẩm quyền hoặc chính sách công bố số quá khứ.
- **Có kiểm thử hồi quy và cảnh báo** để lỗi không tái diễn ở các lần refresh sau.

## 13. Bài thực hành có đáp án

Sử dụng dữ liệu **L01–L08, bảng chiều sản phẩm và quy tắc tháng 11/2026** ở mục 4. Giả sử người dùng mở thêm một bản báo cáo có **bộ lọc `channel_code = 'WEB'` và `region_code = 'NORTH'`**, vẫn dựa trên view **INNER JOIN dim_product**.

**Yêu cầu:**

1. Tính tiền bán SQL **toàn công ty**, SQL chỉ **WEB**, SQL chỉ **WEB/NORTH**, và số mà báo cáo mới hiển thị.
2. Lập cầu đối soát từ **1.400.000 VND** xuống số báo cáo mới, theo thứ tự lọc kênh → lọc vùng → JOIN sản phẩm. Ghi rõ tác động của từng bước.
3. Xác định **line_id** gây sai lệch giữa SQL `WEB/NORTH` và báo cáo `WEB/NORTH`.
4. Nếu sau đó bảng `dim_product` có thêm **một dòng trùng P02**, báo cáo WEB toàn vùng dùng INNER JOIN sẽ hiển thị bao nhiêu VND khi chưa sửa lỗi trùng khóa? Tại sao?
5. Giải thích vì sao hai truy vấn có **cùng tổng tiền** vẫn cần so theo chiều, và cách giữ thông tin “nhóm không hiện” khác với “nhóm hiện có số 0”.

### Đáp án tự đối chiếu

1. **SQL toàn công ty = 1.400.000 VND**; **SQL WEB = 850.000 VND**; **SQL WEB/NORTH = 700.000 VND** (L01, L02, L06); **báo cáo WEB/NORTH = 600.000 VND** (chỉ L01, L02).
2. Cầu đối soát: **1.400.000 − 550.000** (loại POS) **− 150.000** (loại WEB/SOUTH là L04) **− 100.000** (không khớp P99) **= 600.000 VND**. Sai lệch tổng là **−800.000 VND**, không có số dư chưa giải thích.
3. Dòng **L06 / O05 / P99 / 100.000 VND** khớp phạm vi WEB/NORTH nhưng không có sản phẩm trong chiều nên bị INNER JOIN loại.
4. Với bộ lọc **WEB toàn vùng** (không phải WEB/NORTH), view vốn hiển thị **750.000 VND** từ L01 (400.000), L02 (200.000), L04 (150.000). P02 bị trùng ở chiều khiến **L02 nhân đôi**; tổng hiển thị thành **950.000 VND**. Đây là lỗi JOIN/cardinality, không phải một giao dịch bán mới.
5. Hai nhóm có thể lệch **+100.000** và **−100.000**, làm tổng vẫn đúng nhưng phân tích theo vùng/sản phẩm sai. Dùng **FULL OUTER JOIN** và cờ hiện diện (`ONLY_IN_SQL`, `ONLY_IN_REPORT`, `BOTH`); không tự biến thiếu nhóm thành dữ liệu gốc bằng 0.

**Mở rộng:** nếu dashboard sử dụng RLS khiến người xem chỉ thấy NORTH, hãy đề xuất cách đối soát **cùng phạm vi quyền** mà không vô hiệu hóa chính sách bảo mật. Nêu những thông tin cần giữ trong phiếu đối soát để người khác có thể tái hiện kết quả.

## 14. Checklist trước khi kết luận SQL và báo cáo đã khớp

- [ ] KPI có **công thức, trạng thái, mẫu số/tử số, đơn vị, nguồn và phiên bản** rõ ràng.
- [ ] Kỳ, múi giờ, lịch tài chính và **ngày nghiệp vụ** được chọn giống nhau.
- [ ] Hai phía dùng **cùng data as-of, kỳ refresh và phạm vi quyền**; nếu khác phải ghi rõ.
- [ ] Đã ghi mọi filter ở cấp báo cáo/trang/visual, slicer, bookmark, Top N, cross-filter và RLS.
- [ ] Đã so **số dòng, khóa phân biệt và tiền** ở cấp phù hợp; không nhầm dòng hàng thành đơn.
- [ ] Đã đối soát theo **chiều đơn lẻ** và **tổ hợp chiều**, không dựa riêng vào số tổng.
- [ ] Các nhóm không có ở bản xuất được giữ **cờ hiện diện**, không tự coi là số 0 hợp lệ.
- [ ] Đã kiểm tra **khóa chiều duy nhất, orphan, SCD, cardinality và fanout** của JOIN.
- [ ] Đã tách các khoản chênh lệch do **phạm vi đúng chủ ý** khỏi lỗi dữ liệu hoặc KPI.
- [ ] Cầu đối soát giải thích được sai lệch, không cộng lặp các lát cắt chồng lấn.
- [ ] Sau sửa đã kiểm tra hồi quy, phân công owner và ghi nhận ảnh hưởng tới số liệu đã xuất bản.

**Kết luận:** Muốn khoanh vùng chênh lệch giữa SQL và dashboard, hãy đi từ **hợp đồng KPI và filter context**, sau đó **tổng → chiều → tổ hợp chiều → khóa giao dịch → phép JOIN/measure**. Khi từng khoản chênh được định lượng và giải thích, nhóm BI có thể quyết định nên sửa dữ liệu, mô hình, định nghĩa chỉ số hay chỉ điều chỉnh cách trình bày bộ lọc — thay vì làm hai số bằng nhau mà không biết nguyên nhân.
