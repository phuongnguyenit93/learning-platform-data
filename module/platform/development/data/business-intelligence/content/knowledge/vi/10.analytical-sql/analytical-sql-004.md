# Viết biểu thức điều kiện và phân nhóm nghiệp vụ bằng CASE

## Mục tiêu bài học

Trong **Business Intelligence (BI)**, dữ liệu thô thường không có sẵn những nhóm mà người quản lý cần xem: đơn hàng nào “đủ điều kiện”, giao dịch nào thuộc nhóm giá trị cao, kênh nào cần gộp về một danh mục chuẩn, hay chỉ số nào phải loại đơn đã hủy. SQL cung cấp biểu thức **CASE** để chuyển những quy tắc đó thành kết quả có thể truy vấn, tổng hợp và đối soát.

Bài học thuộc chủ đề **SQL phân tích**, hướng tới xây dựng báo cáo phục vụ quyết định kinh doanh. Người học có thể dùng các truy vấn CASE trong lớp chuẩn hóa dữ liệu, SQL phục vụ Excel/Power Query, mô hình Power BI, Tableau, Looker hoặc các bước phân tích trước khi đưa KPI lên dashboard.

Sau bài này, bạn có thể:

- Phân biệt **simple CASE** và **searched CASE**; hiểu thứ tự xét nhánh và vai trò của **ELSE**.
- Viết quy tắc phân nhóm nghiệp vụ từ trạng thái, kênh và khoảng giá trị.
- Kết hợp CASE với **SUM, COUNT, AVG, GROUP BY, ORDER BY** để tính KPI có điều kiện.
- Xử lý đúng **NULL**, các điều kiện chồng lấn, kiểu dữ liệu và mẫu số tỷ lệ.
- Thiết kế câu lệnh dễ bảo trì bằng **CTE** và bảng quy tắc thay vì sao chép nhiều CASE khác nhau.
- Kiểm thử kết quả với bộ dữ liệu nhỏ, kiểm tra tổng chi tiết bằng tổng toàn bộ và phát hiện thay đổi quy tắc.

> **Dữ liệu và chính sách ở bài này đều giả định để học.** “Giá trị đơn đủ điều kiện” chỉ là một chỉ số quản trị được định nghĩa trong ví dụ; nó **không tự động là doanh thu được ghi nhận theo kế toán**. Khi làm dự án thật, quy tắc trạng thái, ngưỡng phân nhóm và cách ghi nhận phải được chủ sở hữu KPI phê duyệt.

## 1. Vì sao CASE quan trọng trong SQL phân tích?

Giả sử bảng đơn hàng chứa các trạng thái kỹ thuật:

- **CONFIRMED** — đơn đã được xác nhận.
- **DELIVERED** — đơn đã được giao.
- **PENDING** — đơn đang chờ xử lý.
- **CANCELLED** — đơn đã bị hủy.
- **RETURNED** — đơn đã được trả lại.

Một quản lý kinh doanh muốn thấy:

1. Số đơn **đủ điều kiện** theo một định nghĩa đã duyệt.
2. Giá trị đơn **đủ điều kiện** chia theo kênh.
3. Tỷ lệ đơn đủ điều kiện trong tổng số đơn.
4. Phân bố đơn theo nhóm **giá trị cao, trung bình, thấp**.

CASE cho phép biểu diễn điều kiện ngay trong câu SQL và trả về **một giá trị mới trên mỗi dòng**. Giá trị này có thể dùng tiếp để lọc, phân nhóm, sắp xếp và tổng hợp.

~~~mermaid
flowchart LR
    A["Dòng dữ liệu gốc"] --> B["Điều kiện CASE"]
    B --> C["Nhãn/giá trị nghiệp vụ"]
    C --> D["GROUP BY và KPI"]
    D --> E["Báo cáo / Dashboard BI"]
    F["Quy tắc KPI được phê duyệt"] --> B
    G["Kiểm tra và đối soát"] --> D
~~~

**CASE là biểu thức trả về giá trị**, không phải một thủ tục làm thay đổi dòng dữ liệu. Nó không tự cập nhật cột nguồn hay bảo đảm quy tắc đúng về nghiệp vụ.

## 2. Cú pháp CASE cơ bản

SQL có hai dạng phổ biến: **simple CASE** so sánh một biểu thức với nhiều giá trị và **searched CASE** kiểm tra các biểu thức điều kiện tổng quát.

### 2.1. Simple CASE — ánh xạ giá trị rời rạc

~~~sql
SELECT
    order_id,
    order_status,
    CASE order_status
        WHEN 'CONFIRMED' THEN 'Da xac nhan'
        WHEN 'DELIVERED' THEN 'Da giao'
        WHEN 'PENDING'   THEN 'Cho xu ly'
        WHEN 'CANCELLED' THEN 'Da huy'
        WHEN 'RETURNED'  THEN 'Da tra hang'
        ELSE 'Chua anh xa'
    END AS status_label
FROM fact_orders;
~~~

Trong dạng này, CASE so sánh **order_status** với từng giá trị trong các nhánh **WHEN**. Dạng này thuận tiện khi ánh xạ một mã trạng thái, mã kênh hoặc loại giao dịch sang nhãn.

Lưu ý:

- Biểu thức bắt đầu bằng **CASE**, kết thúc bằng **END**.
- Mỗi **WHEN ... THEN ...** trả về một giá trị khi khớp.
- **ELSE** là kết quả khi không nhánh nào khớp. Nếu không viết ELSE, kết quả mặc định là **NULL**.
- **AS status_label** đặt tên cột kết quả; không thay đổi dữ liệu nguồn.

### 2.2. Searched CASE — điều kiện linh hoạt

~~~sql
SELECT
    order_id,
    order_amount_vnd,
    CASE
        WHEN order_amount_vnd >= 1000000 THEN 'HIGH'
        WHEN order_amount_vnd >= 500000  THEN 'MEDIUM'
        WHEN order_amount_vnd >= 0       THEN 'LOW'
        ELSE 'INVALID_OR_MISSING'
    END AS value_band
FROM fact_orders;
~~~

Dạng **searched CASE** viết từng điều kiện logic có thể chứa **>=, <, AND, OR, IS NULL, IN** và các biểu thức khác.

Đây là dạng phù hợp cho phân ngưỡng liên tục, xét nhiều cột hoặc kiểm tra ngoại lệ. Số tiền cần được chuẩn hóa thành một đơn vị (ví dụ **VND**) trước khi so với các ngưỡng VND.

### 2.3. Nguyên tắc “nhánh phù hợp đầu tiên”

CASE kiểm tra lần lượt các điều kiện WHEN và trả kết quả của **nhánh đầu tiên thỏa điều kiện**. Thứ tự nhánh vì thế có thể thay đổi kết quả.

Sai về nghiệp vụ:

~~~sql
CASE
    WHEN order_amount_vnd >= 0       THEN 'LOW'
    WHEN order_amount_vnd >= 500000  THEN 'MEDIUM'
    WHEN order_amount_vnd >= 1000000 THEN 'HIGH'
    ELSE 'INVALID'
END
~~~

Với số tiền không âm, nhánh đầu **>= 0** luôn khớp, khiến hai nhánh dưới không bao giờ được chọn.

Đúng hơn:

~~~sql
CASE
    WHEN order_amount_vnd >= 1000000 THEN 'HIGH'
    WHEN order_amount_vnd >= 500000  THEN 'MEDIUM'
    WHEN order_amount_vnd >= 0       THEN 'LOW'
    ELSE 'INVALID_OR_MISSING'
END
~~~

Lập trình viên nên ghi rõ **ngưỡng có tính bằng dấu >= hay >**, cách xử lý giá trị âm và giá trị thiếu. CASE không tự biết ngưỡng nào phù hợp với công việc kinh doanh.

## 3. Bộ dữ liệu thực hành xuyên suốt

Giả sử **fact_orders** chứa đúng **một hàng trên một đơn**; khóa **order_id** là duy nhất. Cột **order_amount_vnd** là **giá trị đơn danh nghĩa đã chuẩn hóa về VND**, không âm trong bộ dữ liệu ví dụ. Chúng ta chưa có thông tin thuế, phí, bút toán kế toán hay hoàn một phần, nên không được gọi tổng này là doanh thu tài chính.

| order_id | sales_channel | order_status | order_amount_vnd |
|---|---|---|---:|
| O101 | WEB | CONFIRMED | 400.000 |
| O102 | STORE | DELIVERED | 800.000 |
| O103 | MARKETPLACE | CONFIRMED | 250.000 |
| O104 | WEB | CANCELLED | 600.000 |
| O105 | MARKETPLACE | DELIVERED | 1.200.000 |
| O106 | STORE | RETURNED | 900.000 |
| O107 | NULL | CONFIRMED | 300.000 |
| O108 | MARKETPLACE | PENDING | 150.000 |
| O109 | WEB | DELIVERED | 750.000 |
| O110 | STORE | CONFIRMED | 1.500.000 |
| **Tổng** | | **10 đơn** | **6.850.000** |

**Quy tắc chỉ số giả định cho bài học:**

- Một đơn là **đủ điều kiện** khi **order_status** thuộc **CONFIRMED** hoặc **DELIVERED**.
- Các đơn **CANCELLED**, **RETURNED**, **PENDING** **không được cộng** vào chỉ số giá trị đơn đủ điều kiện.
- Giá trị đơn không âm và tính theo **VND**. Ví dụ chưa xét hoàn một phần; nếu có, phải định nghĩa riêng.
- **sales_channel IS NULL** được ghi nhận thành nhóm **UNKNOWN** khi báo cáo theo kênh; không tự loại dòng.
- Ngưỡng phân nhóm giá trị theo đơn là **HIGH từ 1.000.000 VND**, **MEDIUM từ 500.000 đến dưới 1.000.000**, **LOW từ 0 đến dưới 500.000**. Giá trị âm hoặc thiếu được phân loại lỗi.

Tổng đủ điều kiện theo quy tắc:

~~~text
CONFIRMED:  O101 400.000 + O103 250.000
          + O107 300.000 + O110 1.500.000
          = 2.450.000 VND (4 đơn)

DELIVERED:  O102 800.000 + O105 1.200.000 + O109 750.000
          = 2.750.000 VND (3 đơn)

Tổng đủ điều kiện = 2.450.000 + 2.750.000
                  = 5.200.000 VND (7 đơn)

Tổng không đủ điều kiện = 600.000 + 900.000 + 150.000
                         = 1.650.000 VND (3 đơn)

Kiểm tra: 5.200.000 + 1.650.000 = 6.850.000 VND
~~~

Tất cả kết quả truy vấn ở các phần sau phải có khả năng đối soát về những số liệu này.

### 3.1. Cách tạo dữ liệu mẫu bằng SQL

Đoạn dưới dùng cú pháp **VALUES trong CTE** của PostgreSQL và một số hệ quản trị SQL khác. Tên kiểu/cú pháp nạp dữ liệu có thể cần điều chỉnh theo hệ bạn sử dụng. Để chạy các truy vấn sau, có thể tạo bảng thử cùng bốn cột và nạp các hàng này; **không được chạy ghi dữ liệu mẫu lên bảng production**.

~~~sql
WITH sample_orders (
    order_id, sales_channel, order_status, order_amount_vnd
) AS (
    VALUES
        ('O101', 'WEB',         'CONFIRMED',  400000),
        ('O102', 'STORE',       'DELIVERED',  800000),
        ('O103', 'MARKETPLACE', 'CONFIRMED',  250000),
        ('O104', 'WEB',         'CANCELLED',  600000),
        ('O105', 'MARKETPLACE', 'DELIVERED', 1200000),
        ('O106', 'STORE',       'RETURNED',   900000),
        ('O107', NULL,          'CONFIRMED',  300000),
        ('O108', 'MARKETPLACE', 'PENDING',    150000),
        ('O109', 'WEB',         'DELIVERED',  750000),
        ('O110', 'STORE',       'CONFIRMED', 1500000)
)
SELECT *
FROM sample_orders
ORDER BY order_id;
~~~

Các truy vấn tiếp theo dùng tên bảng **fact_orders** cho dễ theo dõi. Có thể thay tên đó bằng bảng thử đã nạp dữ liệu cùng cấu trúc, hoặc đặt truy vấn sau CTE tương ứng.

## 4. Phân loại trạng thái bằng CASE

### 4.1. Tạo nhãn phân nhóm nghiệp vụ

~~~sql
SELECT
    order_id,
    order_status,
    CASE
        WHEN order_status IN ('CONFIRMED', 'DELIVERED')
            THEN 'ELIGIBLE'
        WHEN order_status = 'PENDING'
            THEN 'WAITING'
        WHEN order_status IN ('CANCELLED', 'RETURNED')
            THEN 'EXCLUDED'
        ELSE 'UNMAPPED'
    END AS business_group
FROM fact_orders;
~~~

Kết quả từ ví dụ:

| business_group | Số đơn | Diễn giải |
|---|---:|---|
| ELIGIBLE | 7 | Đủ điều kiện theo định nghĩa ví dụ |
| WAITING | 1 | Chưa xác nhận |
| EXCLUDED | 2 | Hủy hoặc đã trả |
| UNMAPPED | 0 | Không có trạng thái lạ |
| **Tổng** | **10** | Không bỏ rơi đơn |

Việc tạo nhóm **UNMAPPED** giúp phát hiện trạng thái mới khi nguồn thay đổi. Không nên tự xếp mọi trạng thái chưa biết vào ELIGIBLE hoặc EXCLUDED nếu chưa có quyết định nghiệp vụ.

### 4.2. Tạo cờ điều kiện dạng số

Đôi khi cần một cột số **1/0** để phục vụ kiểm đếm:

~~~sql
SELECT
    order_id,
    CASE
        WHEN order_status IN ('CONFIRMED', 'DELIVERED') THEN 1
        ELSE 0
    END AS is_eligible
FROM fact_orders;
~~~

**Cảnh báo:** Cờ **0** đang bao gồm cả trạng thái không đủ điều kiện và trạng thái chưa biết nếu có. Nếu doanh nghiệp muốn **phân biệt UNMAPPED**, hãy thêm cờ chất lượng riêng hoặc cho trạng thái chưa xác minh là NULL thay vì 0, theo hợp đồng KPI.

## 5. Phân nhóm theo ngưỡng giá trị

### 5.1. Nhóm HIGH, MEDIUM, LOW

~~~sql
SELECT
    order_id,
    order_amount_vnd,
    CASE
        WHEN order_amount_vnd >= 1000000 THEN 'HIGH'
        WHEN order_amount_vnd >= 500000  THEN 'MEDIUM'
        WHEN order_amount_vnd >= 0       THEN 'LOW'
        ELSE 'INVALID'
    END AS amount_band
FROM fact_orders;
~~~

Với tập dữ liệu 10 đơn:

| amount_band | Các đơn | Số đơn | Tổng giá trị gốc (VND) |
|---|---|---:|---:|
| HIGH | O105, O110 | 2 | 2.700.000 |
| MEDIUM | O102, O104, O106, O109 | 4 | 3.050.000 |
| LOW | O101, O103, O107, O108 | 4 | 1.100.000 |
| INVALID | Không có | 0 | 0 |
| **Tổng** | | **10** | **6.850.000** |

**Đúng tại ranh giới:** Đơn có giá trị **1.000.000** thuộc HIGH; **500.000** thuộc MEDIUM; **0** thuộc LOW. Không dùng **BETWEEN 500000 AND 1000000** cho MEDIUM nếu HIGH cũng bao gồm 1.000.000: BETWEEN tính **cả hai đầu** và dễ tạo vùng chồng lấn trong định nghĩa.

### 5.2. Viết điều kiện không chồng lấn tường minh

Nếu cần biểu thức dễ tự kiểm tra, có thể ghi đầy đủ khoảng:

~~~sql
CASE
    WHEN order_amount_vnd >= 1000000 THEN 'HIGH'
    WHEN order_amount_vnd >= 500000
     AND order_amount_vnd < 1000000 THEN 'MEDIUM'
    WHEN order_amount_vnd >= 0
     AND order_amount_vnd < 500000 THEN 'LOW'
    ELSE 'INVALID'
END
~~~

Cách viết này dài hơn nhưng nêu rõ ranh giới. Cách viết chỉ dùng cận dưới ở mục 5.1 cũng đúng nhờ **thứ tự ưu tiên của CASE**. Khi nhiều người cùng bảo trì hoặc thay ngưỡng, việc viết khoảng tường minh có thể giảm nhầm lẫn.

### 5.3. Không phân nhóm tiền gốc khác loại bằng cùng ngưỡng

Nếu cột nguồn chứa cả USD và VND, **100 USD** không được so trực tiếp với ngưỡng **1.000.000 VND**. Trước khi phân nhóm, phải:

- Quy đổi về **đồng tiền báo cáo** theo tỷ giá và loại tỷ giá đã được phê duyệt; hoặc
- Dùng **ngưỡng riêng theo currency_code** nếu đó là yêu cầu nghiệp vụ.

Không để CASE vô tình đặt nhãn HIGH cho mọi số USD chỉ vì đơn vị và ngưỡng không tương đương.

## 6. CASE kết hợp GROUP BY: nhóm một lần, dùng nhiều lần

Một lỗi thường gặp là viết CASE trong **SELECT** nhưng GROUP BY lại dùng cột gốc, khiến báo cáo không tổng hợp theo nhãn mới. Một số hệ quản trị cho phép GROUP BY alias, một số không hoặc có cách giải quyết tên khác nhau.

Cách dễ đọc và ít phụ thuộc vào alias là dùng **CTE**:

~~~sql
WITH classified AS (
    SELECT
        order_id,
        order_amount_vnd,
        CASE
            WHEN order_amount_vnd >= 1000000 THEN 'HIGH'
            WHEN order_amount_vnd >= 500000  THEN 'MEDIUM'
            WHEN order_amount_vnd >= 0       THEN 'LOW'
            ELSE 'INVALID'
        END AS amount_band
    FROM fact_orders
)
SELECT
    amount_band,
    COUNT(*) AS order_count,
    SUM(order_amount_vnd) AS total_amount_vnd
FROM classified
GROUP BY amount_band
ORDER BY amount_band;
~~~

Với dữ liệu ví dụ, kết quả phải có các nhóm **HIGH 2 / 2.700.000**, **MEDIUM 4 / 3.050.000**, **LOW 4 / 1.100.000**. Vì tập mẫu không có dòng INVALID, truy vấn **không tự sinh một dòng INVALID có số 0**. Nếu dashboard phải hiển thị nhóm không phát sinh, cần một bảng danh mục nhóm chuẩn rồi LEFT JOIN vào kết quả tổng hợp.

**Lợi ích của CTE:**

- Phân nhóm được định nghĩa ở **một nơi** rồi dùng cho nhiều phép tính.
- Giảm nguy cơ SELECT và GROUP BY dùng hai quy tắc khác nhau.
- Dễ bổ sung kiểm tra dữ liệu và tên nhóm.
- Có thể thay nhãn CASE bằng bảng danh mục/bảng quy tắc khi phân loại phức tạp.

Không coi CTE là bảo đảm tăng tốc. Trình tối ưu hóa quyết định kế hoạch thực thi; nên đánh giá với khối lượng dữ liệu thực tế.

## 7. Tổng hợp có điều kiện bằng SUM và COUNT

Trong BI, CASE thường được dùng **bên trong hàm tổng hợp** để chỉ cộng hoặc đếm những dòng đáp ứng điều kiện.

### 7.1. SUM(CASE WHEN ... THEN ... ELSE 0 END)

~~~sql
SELECT
    SUM(
        CASE
            WHEN order_status IN ('CONFIRMED', 'DELIVERED')
                THEN order_amount_vnd
            ELSE 0
        END
    ) AS eligible_amount_vnd
FROM fact_orders;
~~~

Kết quả ví dụ: **5.200.000 VND**.

Ý nghĩa:

- Dòng đủ điều kiện trả về **order_amount_vnd**.
- Dòng không đủ điều kiện đóng góp **0**.
- SUM cộng các giá trị sau khi CASE được đánh giá.

Một cách viết khác là lọc bằng WHERE:

~~~sql
SELECT SUM(order_amount_vnd) AS eligible_amount_vnd
FROM fact_orders
WHERE order_status IN ('CONFIRMED', 'DELIVERED');
~~~

Hai cách cho cùng kết quả khi **cùng tập dữ liệu và quy tắc**. Tuy nhiên, **WHERE** loại bỏ dòng trước khi tổng hợp, còn CASE có thể giữ lại mọi dòng để tính **nhiều chỉ số khác nhau trong một truy vấn**.

### 7.2. Tính nhiều KPI trong một lần GROUP BY

~~~sql
SELECT
    COUNT(*) AS all_orders,
    SUM(
        CASE WHEN order_status IN ('CONFIRMED', 'DELIVERED')
             THEN 1 ELSE 0 END
    ) AS eligible_orders,
    SUM(
        CASE WHEN order_status IN ('CONFIRMED', 'DELIVERED')
             THEN order_amount_vnd ELSE 0 END
    ) AS eligible_amount_vnd,
    SUM(
        CASE WHEN order_status = 'PENDING'
             THEN 1 ELSE 0 END
    ) AS pending_orders,
    SUM(
        CASE WHEN order_status IN ('CANCELLED', 'RETURNED')
             THEN 1 ELSE 0 END
    ) AS excluded_orders
FROM fact_orders;
~~~

Kết quả:

| all_orders | eligible_orders | eligible_amount_vnd | pending_orders | excluded_orders |
|---:|---:|---:|---:|---:|
| 10 | 7 | 5.200.000 | 1 | 2 |

**Đối soát:** 7 + 1 + 2 = **10**. Nếu xuất hiện trạng thái chưa biết, phép cộng ba nhóm có thể nhỏ hơn tổng 10; hãy thêm chỉ số **unmapped_orders** để không bỏ sót.

### 7.3. COUNT(CASE WHEN ... THEN 1 END)

Một cách đếm khác:

~~~sql
SELECT
    COUNT(
        CASE
            WHEN order_status IN ('CONFIRMED', 'DELIVERED') THEN 1
        END
    ) AS eligible_orders
FROM fact_orders;
~~~

COUNT(expression) chỉ đếm **giá trị khác NULL**. Vì CASE không viết ELSE trả NULL khi không khớp, kết quả là **7**.

**Lỗi dễ mắc:**

~~~sql
COUNT(
    CASE WHEN order_status IN ('CONFIRMED', 'DELIVERED')
         THEN 1 ELSE 0 END
)
~~~

Ở truy vấn sai trên, cả **1** lẫn **0** đều **khác NULL**, nên COUNT trả **10**, không phải 7.

Cách nhớ:

- **SUM(CASE ... THEN 1 ELSE 0 END)**: cộng cờ 1/0.
- **COUNT(CASE ... THEN 1 END)**: đếm số lần giá trị được trả về khác NULL.
- **COUNT(*)**: đếm tất cả các hàng sau WHERE/GROUP BY, kể cả hàng chứa NULL.

### 7.4. SUM và NULL

Trong SQL, **SUM bỏ qua NULL**. Do đó:

~~~sql
SUM(CASE WHEN condition THEN amount END)
~~~

cho **NULL** nếu nhóm không có giá trị số nào để cộng; trong khi:

~~~sql
SUM(CASE WHEN condition THEN amount ELSE 0 END)
~~~

cho **0** khi có hàng nhưng không hàng nào khớp. **Nếu tập đầu vào hoàn toàn không có hàng, SUM vẫn trả NULL**, kể cả có ELSE 0. Nếu nghiệp vụ cần hiển thị 0, có thể dùng:

~~~sql
COALESCE(
    SUM(CASE WHEN condition THEN amount ELSE 0 END),
    0
)
~~~

Tuy nhiên, cần cân nhắc: **không có dữ liệu** có thể khác **số tiền bằng 0**. Với báo cáo quan trọng, nên có thêm chỉ số độ đầy đủ hoặc trạng thái nguồn thay vì tự gộp mọi tình huống vào 0.

## 8. Phân nhóm kênh và đối soát tổng

Giả sử cần tính giá trị đơn đủ điều kiện theo kênh, đồng thời không làm mất dòng thiếu kênh.

~~~sql
SELECT
    CASE
        WHEN sales_channel IS NULL THEN 'UNKNOWN'
        ELSE sales_channel
    END AS channel_group,
    COUNT(*) AS all_orders,
    SUM(
        CASE WHEN order_status IN ('CONFIRMED', 'DELIVERED')
             THEN 1 ELSE 0 END
    ) AS eligible_orders,
    SUM(
        CASE WHEN order_status IN ('CONFIRMED', 'DELIVERED')
             THEN order_amount_vnd ELSE 0 END
    ) AS eligible_amount_vnd
FROM fact_orders
GROUP BY
    CASE
        WHEN sales_channel IS NULL THEN 'UNKNOWN'
        ELSE sales_channel
    END
ORDER BY channel_group;
~~~

Trong một số hệ quản trị, thay biểu thức GROUP BY bằng CTE sẽ gọn hơn và tránh viết CASE hai lần.

Kết quả đối chiếu:

| channel_group | Tổng đơn | Đơn đủ điều kiện | Giá trị đủ điều kiện (VND) |
|---|---:|---:|---:|
| WEB | 3 | 2 | 1.150.000 |
| STORE | 3 | 2 | 2.300.000 |
| MARKETPLACE | 3 | 2 | 1.450.000 |
| UNKNOWN | 1 | 1 | 300.000 |
| **Tổng** | **10** | **7** | **5.200.000** |

Kiểm tra:

~~~text
WEB         = 400.000 + 750.000         = 1.150.000
STORE       = 800.000 + 1.500.000       = 2.300.000
MARKETPLACE = 250.000 + 1.200.000       = 1.450.000
UNKNOWN     = 300.000                   =   300.000

Tổng = 1.150.000 + 2.300.000 + 1.450.000 + 300.000
     = 5.200.000 VND
~~~

**Không lọc sales_channel IS NOT NULL** chỉ để dashboard không có nhóm UNKNOWN. Làm vậy sẽ mất **300.000 VND**, khiến tổng theo kênh không khớp KPI toàn công ty.

Nếu nguồn còn giá trị **" web "** hoặc **"Website"**, cần chuẩn hóa/ánh xạ kênh theo hợp đồng nguồn trước khi phân nhóm. CASE có thể áp ánh xạ nhỏ, nhưng với bảng mã lớn hoặc hay đổi, nên dùng dimension/bảng ánh xạ có owner.

## 9. Tính tỷ lệ và giá trị trung bình đúng mẫu số

### 9.1. Tỷ lệ đơn đủ điều kiện

KPI giả định là:

~~~text
Tỷ lệ đơn đủ điều kiện (%)
= Số đơn đủ điều kiện / Tổng số đơn × 100
= 7 / 10 × 100 = 70%
~~~

SQL có thể viết:

~~~sql
SELECT
    100.0 *
    SUM(
        CASE WHEN order_status IN ('CONFIRMED', 'DELIVERED')
             THEN 1 ELSE 0 END
    ) / NULLIF(COUNT(*), 0) AS eligible_rate_pct
FROM fact_orders;
~~~

Giải thích:

- **100.0** giúp thể hiện ý định dùng số thập phân; cách ép kiểu cụ thể còn phụ thuộc hệ quản trị.
- **NULLIF(COUNT(*), 0)** tránh chia cho 0 nếu viết công thức mở rộng cho trường hợp mẫu số có thể bằng 0.
- Mẫu số phải đúng **tập đơn nằm trong phạm vi KPI**; nếu KPI yêu cầu loại đơn thử nghiệm hoặc thời gian khác thì cần thống nhất trước.

Không dùng **SUM(eligible_amount_vnd) / SUM(all_amount_vnd)** và gọi đó là “tỷ lệ đơn đủ điều kiện”. Đó là **tỷ trọng giá trị**, có mẫu số và ý nghĩa khác.

### 9.2. Tính tỷ lệ theo từng kênh

Với dữ liệu ví dụ:

| Kênh | Đơn đủ điều kiện / tổng đơn | Tỷ lệ |
|---|---|---:|
| WEB | 2/3 | ≈ 66,67% |
| STORE | 2/3 | ≈ 66,67% |
| MARKETPLACE | 2/3 | ≈ 66,67% |
| UNKNOWN | 1/1 | 100% |
| **Toàn bộ** | **7/10** | **70%** |

**Không lấy trung bình đơn giản** bốn tỷ lệ kênh: (66,67% + 66,67% + 66,67% + 100%)/4 ≈ 75%, **không phải tỷ lệ toàn bộ**. Phải tính từ **tổng tử số / tổng mẫu số**: 7/10 = **70%**.

### 9.3. AVG(CASE ...) và khác biệt giữa NULL với 0

Đơn đủ điều kiện có tổng **5.200.000 VND**, số đơn đủ điều kiện **7**:

~~~text
Giá trị đơn trung bình đủ điều kiện
= 5.200.000 / 7
≈ 742.857,14 VND/đơn
~~~

Truy vấn:

~~~sql
SELECT
    AVG(
        CASE
            WHEN order_status IN ('CONFIRMED', 'DELIVERED')
                THEN order_amount_vnd
        END
    ) AS eligible_aov_vnd
FROM fact_orders;
~~~

AVG chỉ tính những giá trị khác NULL nên kết quả là **khoảng 742.857,14 VND** nếu kiểu dữ liệu cho phép phần thập phân.

Nếu viết **ELSE 0**, AVG sẽ tính 10 hàng và cho **520.000 VND**, không phải trung bình trên 7 đơn đủ điều kiện.

**Cách kiểm tra rõ nhất:** Tính **SUM giá trị đủ điều kiện / COUNT đơn đủ điều kiện** theo đúng định nghĩa AOV; tránh phụ thuộc vào việc người viết CASE có thêm ELSE 0 hay không.

## 10. CASE kết hợp điều kiện nhiều cột

Nhiều quy tắc nghiệp vụ không chỉ dựa trên một cột. Ví dụ phân loại xử lý:

- Chỉ đơn **PENDING** và **giá trị từ 1.000.000 VND** trở lên cần ưu tiên rà soát.
- Đơn **CANCELLED/RETURNED** được xếp nhóm ngoại lệ nghiệp vụ.
- Những đơn còn lại là nhóm thông thường.

~~~sql
SELECT
    order_id,
    order_status,
    order_amount_vnd,
    CASE
        WHEN order_status = 'PENDING'
         AND order_amount_vnd >= 1000000 THEN 'PRIORITY_REVIEW'
        WHEN order_status IN ('CANCELLED', 'RETURNED')
            THEN 'EXCEPTION'
        WHEN order_status IN ('CONFIRMED', 'DELIVERED', 'PENDING')
            THEN 'STANDARD'
        ELSE 'UNMAPPED'
    END AS handling_group
FROM fact_orders;
~~~

Theo bộ dữ liệu hiện tại, O108 là PENDING nhưng giá trị chỉ **150.000 VND**, nên thuộc STANDARD; không có đơn nào thuộc PRIORITY_REVIEW.

Nếu yêu cầu đặt **đơn hủy phải ưu tiên bất kể số tiền**, cần đưa nhánh trạng thái hủy lên trước nhánh ưu tiên theo giá trị. Thứ tự CASE cần theo **thứ tự ưu tiên quy tắc**, không chỉ theo thói quen viết điều kiện dài trước.

### 10.1. Cẩn trọng với AND, OR và dấu ngoặc

Ví dụ một điều kiện cần “đơn PENDING giá trị cao hoặc đơn DELIVERED ở kênh chưa xác định”:

~~~sql
CASE
    WHEN (order_status = 'PENDING' AND order_amount_vnd >= 1000000)
      OR (order_status = 'DELIVERED' AND sales_channel IS NULL)
    THEN 'REVIEW'
    ELSE 'NORMAL'
END
~~~

Việc thêm dấu ngoặc giúp người đọc không nhầm ưu tiên **AND** và **OR**. Không viết điều kiện dài mà người bảo trì phải suy đoán cách nhóm.

## 11. Xử lý NULL và logic ba giá trị của SQL

Trong SQL, so sánh với NULL thường cho kết quả **UNKNOWN**, không phải TRUE hay FALSE. Điều này đặc biệt quan trọng khi CASE dựa trên cột tùy chọn.

### 11.1. Dùng IS NULL, không dùng = NULL

**Sai:**

~~~sql
CASE
    WHEN sales_channel = NULL THEN 'UNKNOWN'
    ELSE sales_channel
END
~~~

Với NULL, biểu thức **sales_channel = NULL** không trả TRUE; do đó không đi vào nhánh UNKNOWN.

**Đúng:**

~~~sql
CASE
    WHEN sales_channel IS NULL THEN 'UNKNOWN'
    ELSE sales_channel
END
~~~

Với nhóm mặc định đơn giản, có thể dùng **COALESCE(sales_channel, 'UNKNOWN')**, nhưng cần lưu ý **chuỗi rỗng** và **chuỗi chỉ có khoảng trắng** không nhất thiết là NULL. Quy tắc chuẩn hóa phải được xác định trước.

### 11.2. Simple CASE và NULL

Không nên dùng:

~~~sql
CASE sales_channel
    WHEN NULL THEN 'UNKNOWN'
    ELSE sales_channel
END
~~~

Simple CASE so sánh bằng; **WHEN NULL** không khớp NULL theo phép so sánh SQL thông thường. Hãy dùng **searched CASE với IS NULL**.

### 11.3. Điều kiện phủ định và NULL

Biểu thức:

~~~sql
WHERE order_status NOT IN ('CANCELLED', 'RETURNED')
~~~

sẽ **không tự giữ dòng có order_status NULL**, vì điều kiện với NULL thành UNKNOWN. Nếu nghiệp vụ cần giữ cả trạng thái chưa biết để kiểm tra, phải ghi rõ:

~~~sql
WHERE order_status NOT IN ('CANCELLED', 'RETURNED')
   OR order_status IS NULL
~~~

Tuy nhiên, **giữ dòng NULL để kiểm tra** khác với **coi nó đủ điều kiện KPI**. Đừng biến dữ liệu chưa biết thành trạng thái hợp lệ chỉ vì cần tránh mất dòng.

### 11.4. Tránh pha trộn kiểu trả về

Các nhánh THEN/ELSE của CASE cần trả kiểu dữ liệu **có thể được hệ quản trị chuyển đổi tương thích**. Không nên trộn số nguyên với chuỗi văn bản tùy tiện:

~~~sql
-- Minh họa điều nên tránh:
CASE
    WHEN order_status = 'CONFIRMED' THEN 1
    ELSE 'Khong hop le'
END
~~~

Một số hệ sẽ báo lỗi hoặc ép kiểu ngoài ý muốn. Tốt hơn tạo **cột cờ số** (1/0/NULL) và **cột nhãn văn bản** riêng, với tên dễ hiểu.

## 12. Sắp xếp nhóm nghiệp vụ bằng ORDER BY CASE

Nếu muốn dashboard hiển thị theo thứ tự **HIGH → MEDIUM → LOW → INVALID**, sắp xếp chữ cái mặc định không đủ.

~~~sql
WITH classified AS (
    SELECT
        order_id,
        order_amount_vnd,
        CASE
            WHEN order_amount_vnd >= 1000000 THEN 'HIGH'
            WHEN order_amount_vnd >= 500000  THEN 'MEDIUM'
            WHEN order_amount_vnd >= 0       THEN 'LOW'
            ELSE 'INVALID'
        END AS amount_band
    FROM fact_orders
)
SELECT
    amount_band,
    COUNT(*) AS order_count,
    SUM(order_amount_vnd) AS total_amount_vnd
FROM classified
GROUP BY amount_band
ORDER BY
    CASE amount_band
        WHEN 'HIGH'    THEN 1
        WHEN 'MEDIUM'  THEN 2
        WHEN 'LOW'     THEN 3
        ELSE 99
    END;
~~~

CASE ở **ORDER BY** chỉ tạo khóa sắp xếp, không làm thay đổi số lượng hay tổng tiền.

Khi phân nhóm được dùng ở nhiều báo cáo, nên lưu **band_code**, **band_label**, **sort_order** trong bảng danh mục hoặc lớp ngữ nghĩa. Không nên để từng dashboard tự đặt thứ tự và ngưỡng khác nhau.

## 13. CASE trong WHERE, HAVING và hàm cửa sổ

### 13.1. Dùng WHERE hay CASE để lọc?

Khi mục tiêu là **chỉ lấy đơn đủ điều kiện**, WHERE thường dễ hiểu:

~~~sql
SELECT order_id, order_amount_vnd
FROM fact_orders
WHERE order_status IN ('CONFIRMED', 'DELIVERED');
~~~

CASE phù hợp hơn khi cần **giữ nhiều nhóm đồng thời** hoặc điều kiện lọc phụ thuộc vào trạng thái và ngưỡng. Đừng viết CASE phức tạp trong WHERE nếu logic AND/OR bình thường đã đủ rõ.

### 13.2. HAVING để lọc nhóm sau tổng hợp

Ví dụ chỉ giữ các kênh có tổng giá trị đủ điều kiện **từ 1.000.000 VND**:

~~~sql
WITH classified AS (
    SELECT
        COALESCE(sales_channel, 'UNKNOWN') AS channel_group,
        CASE
            WHEN order_status IN ('CONFIRMED', 'DELIVERED')
                THEN order_amount_vnd
            ELSE 0
        END AS eligible_amount_vnd
    FROM fact_orders
)
SELECT
    channel_group,
    SUM(eligible_amount_vnd) AS eligible_total_vnd
FROM classified
GROUP BY channel_group
HAVING SUM(eligible_amount_vnd) >= 1000000
ORDER BY eligible_total_vnd DESC;
~~~

Kết quả: **STORE 2.300.000**, **MARKETPLACE 1.450.000**, **WEB 1.150.000**. **UNKNOWN 300.000** không xuất hiện do tiêu chí HAVING; đây là **lọc nhóm có chủ đích**, không phải mất dòng do dữ liệu lỗi.

Phân biệt:

- **WHERE** lọc dòng **trước** tổng hợp.
- **HAVING** lọc nhóm **sau** tổng hợp.

### 13.3. CASE trong window function

Khi cần giữ từng dòng nhưng vẫn tính tổng đủ điều kiện theo kênh, có thể dùng hàm cửa sổ:

~~~sql
SELECT
    order_id,
    COALESCE(sales_channel, 'UNKNOWN') AS channel_group,
    order_amount_vnd,
    SUM(
        CASE
            WHEN order_status IN ('CONFIRMED', 'DELIVERED')
                THEN order_amount_vnd
            ELSE 0
        END
    ) OVER (
        PARTITION BY COALESCE(sales_channel, 'UNKNOWN')
    ) AS eligible_channel_total_vnd
FROM fact_orders;
~~~

Mỗi dòng thuộc cùng kênh sẽ hiển thị **cùng một tổng kênh**, nhưng **số dòng gốc vẫn được giữ**. Đừng lấy bảng kết quả cửa sổ rồi **SUM lại cột tổng kênh** theo từng dòng; như vậy sẽ đếm lặp tổng.

## 14. Quản trị và kiểm thử quy tắc CASE

CASE thường bắt đầu là vài nhánh ngắn, nhưng khi quy tắc đổi nhiều lần, việc nhúng SQL riêng trong mỗi báo cáo sẽ tạo ra **nhiều phiên bản của cùng một KPI**.

### 14.1. Một nguồn định nghĩa KPI

Ví dụ “đơn đủ điều kiện” nên có:

- **Tên KPI:** Giá trị đơn đủ điều kiện.
- **Grain:** Một đơn.
- **Điều kiện:** order_status IN ('CONFIRMED', 'DELIVERED').
- **Đơn vị:** VND, giá trị đơn danh nghĩa đã chuẩn hóa.
- **Loại trừ:** PENDING, CANCELLED, RETURNED trong mô hình ví dụ.
- **Ngày:** Mốc nghiệp vụ đã chọn khi thêm lọc theo thời gian.
- **Owner:** Bộ phận phê duyệt định nghĩa.
- **Version/hiệu lực:** Khi thay điều kiện, có lịch sử và tác động báo cáo.

Khi đã có định nghĩa, có thể đưa phép tính vào **view, mô hình ngữ nghĩa hoặc lớp dữ liệu chuẩn** thay vì sao chép CASE vào từng báo cáo Excel, Power BI, Tableau, Looker.

### 14.2. Khi nào dùng bảng ánh xạ thay CASE?

CASE phù hợp với vài nhánh **ổn định, không quá phức tạp**. Khi danh mục trạng thái, kênh hay phân nhóm thay đổi thường xuyên, nên cân nhắc bảng ánh xạ:

| source_status | business_group | effective_from | effective_to_exclusive |
|---|---|---|---|
| CONFIRMED | ELIGIBLE | 2026-01-01 | 9999-12-31 |
| DELIVERED | ELIGIBLE | 2026-01-01 | 9999-12-31 |
| PENDING | WAITING | 2026-01-01 | 9999-12-31 |
| CANCELLED | EXCLUDED | 2026-01-01 | 9999-12-31 |
| RETURNED | EXCLUDED | 2026-01-01 | 9999-12-31 |

Khi JOIN bảng ánh xạ theo trạng thái và ngày hiệu lực, **mỗi bản ghi nguồn phải khớp đúng một quy tắc**. Bảng ánh xạ trùng hiệu lực sẽ nhân dòng; không có ánh xạ cần được phát hiện, không để đơn âm thầm biến mất.

Với ngưỡng HIGH/MEDIUM/LOW thay đổi theo kỳ, bảng ngưỡng có thể lưu min_inclusive, max_exclusive, version và ngày hiệu lực. Cần kiểm tra **không chồng lấn và không có khoảng trống** trong miền giá trị được hỗ trợ.

### 14.3. Kiểm thử đối soát

Một bộ kiểm tra tối thiểu:

| Kiểm tra | Kết quả mong đợi trong ví dụ |
|---|---:|
| Số dòng nguồn | 10 |
| Số order_id duy nhất | 10 |
| Số ELIGIBLE | 7 |
| Số WAITING | 1 |
| Số EXCLUDED | 2 |
| Tổng danh nghĩa mọi đơn | 6.850.000 VND |
| Tổng đủ điều kiện | 5.200.000 VND |
| Tổng không đủ điều kiện | 1.650.000 VND |
| Tổng đủ điều kiện theo kênh | 5.200.000 VND |
| Tổng mọi đơn theo band | 6.850.000 VND |
| Số đơn chưa ánh xạ trạng thái | 0 |
| Số đơn thiếu kênh | 1 |

Nhớ kiểm tra các giá trị biên: đúng **500.000**, đúng **1.000.000**, **0**, âm, NULL, trạng thái mới, mã kênh chưa ánh xạ.

### 14.4. Một kiểm tra trạng thái chưa ánh xạ

~~~sql
SELECT
    COUNT(*) AS unmapped_status_count
FROM fact_orders
WHERE order_status IS NULL
   OR order_status NOT IN (
       'CONFIRMED', 'DELIVERED', 'PENDING', 'CANCELLED', 'RETURNED'
   );
~~~

Nếu con số này lớn hơn 0, cần xem lại dữ liệu nguồn và quy tắc trước khi xác nhận KPI. **Không tự coi trường hợp chưa ánh xạ là “đã hủy”**.

### 14.5. Những lưu ý về hiệu năng

- Tránh lặp một CASE dài hàng chục lần trong nhiều subquery; có thể dùng CTE, view hoặc bảng danh mục.
- Tách điều kiện **lọc dữ liệu lớn** ở WHERE khi hợp lý, thay vì buộc hệ thống tính CASE trên mọi dòng không cần thiết.
- Kiểm tra kế hoạch thực thi và khả năng tận dụng chỉ mục theo nền tảng; biểu thức trên cột trong WHERE/JOIN có thể làm giảm khả năng tối ưu.
- Trong phân tích lớn, ưu tiên phân nhóm theo **mã số ổn định** rồi tra nhãn thay vì nhóm theo biểu thức văn bản phức tạp không cần thiết.
- Nếu CASE chứa phép chuyển đổi không an toàn, không nên dựa vào giả định “nhánh kia chắc chắn không được chạy” để né lỗi. SQL engine có thể tối ưu/tính trước một số biểu thức con; cách an toàn là **kiểm tra điều kiện và chuyển đổi dữ liệu đúng cách trước khi tổng hợp**.

Hiệu năng quan trọng, nhưng **đúng ý nghĩa nghiệp vụ và có thể đối soát** luôn là điều kiện trước tiên.

## 15. Các lỗi thường gặp

### 15.1. Thiếu ELSE và làm mất nhóm

CASE không có ELSE trả NULL khi không khớp. Nếu sau đó WHERE **business_group IS NOT NULL**, các trạng thái chưa biết bị loại mà không được ghi nhận. Khi dùng cho KPI chính thức, nên có nhóm **UNMAPPED** để phát hiện thay đổi nguồn.

### 15.2. Viết nhánh quá rộng trước nhánh cụ thể

**WHEN amount >= 0** trước **WHEN amount >= 1000000** khiến mọi số không âm rơi vào cùng nhóm. Kiểm tra thứ tự và vùng điều kiện.

### 15.3. Dùng COUNT với ELSE 0

**COUNT(CASE ... THEN 1 ELSE 0 END)** đếm cả dòng sai điều kiện vì 0 khác NULL. Dùng SUM cờ 1/0 hoặc COUNT với ELSE NULL.

### 15.4. Nhầm mẫu số tỷ lệ

**7/10 = 70%** là tỷ lệ đơn đủ điều kiện. **5,2/6,85 ≈ 75,91%** là tỷ trọng giá trị đủ điều kiện trong tổng danh nghĩa; không thể gọi hai đại lượng cùng một tên KPI.

### 15.5. Không phân biệt NULL và chuỗi UNKNOWN

**NULL** nghĩa là thiếu/chưa xác định trong dữ liệu; chuỗi **'UNKNOWN'** có thể là nhãn hiển thị do báo cáo tạo ra. Nếu nguồn thực sự dùng mã UNKNOWN hợp lệ, phải có danh mục rõ để tránh trộn hai trường hợp.

### 15.6. Phân nhóm giá trị ở sai đơn vị

Một ngưỡng VND không thể áp trực tiếp cho số USD. Tương tự, doanh thu theo “nghìn đồng” không thể so với ngưỡng tính bằng “đồng” mà không chuyển đơn vị.

### 15.7. GROUP BY không cùng mức với SELECT

Nếu SELECT phân loại theo kênh nhưng GROUP BY lại thêm order_status, mỗi kênh có thể xuất hiện thành nhiều hàng và người dùng tưởng dữ liệu trùng. Xác định grain đầu ra: **một dòng mỗi kênh**, hay **một dòng mỗi kênh–trạng thái**.

### 15.8. JOIN nhiều–nhiều trước khi CASE

CASE đúng không sửa được lỗi nhân bản do JOIN. Khi fact một dòng/đơn bị nối vào bảng trạng thái lịch sử nhiều dòng/đơn, SUM(CASE...) có thể tăng giả. Cần kiểm tra **số dòng và khóa trước/sau JOIN**.

### 15.9. Sao chép CASE mỗi báo cáo một kiểu

Excel dùng CONFIRMED, Power BI dùng CONFIRMED/DELIVERED, Looker loại thêm RETURNED: các số không thể đối soát. Cần một lớp định nghĩa KPI và lịch sử thay đổi được quản lý.

## 16. Bài tập thực hành

Dùng **10 đơn O101–O110 ở mục 3**, quy tắc trạng thái và ngưỡng phân nhóm đã công bố. Không tự thêm đơn hay đổi định nghĩa.

### Bài 1 — Đọc và viết CASE

1. Viết simple CASE đổi **CONFIRMED → Đã xác nhận**, **DELIVERED → Đã giao**, **PENDING → Chờ**, các trạng thái khác thành **Khác**.
2. Viết searched CASE phân nhóm giá trị HIGH từ 1.000.000 VND, MEDIUM từ 500.000 đến dưới 1.000.000, LOW từ 0 đến dưới 500.000; âm hoặc NULL là INVALID.
3. Vì sao đặt điều kiện **>= 0** ở đầu chuỗi CASE là sai?

### Bài 2 — Tổng hợp có điều kiện

1. Tính số đơn đủ điều kiện và giá trị đủ điều kiện.
2. Tính số đơn PENDING và số đơn CANCELLED/RETURNED.
3. Vì sao COUNT(CASE ... THEN 1 ELSE 0 END) có thể trả 10 thay vì 7?
4. Truy vấn nào phù hợp nếu chỉ cần đúng tập đơn đủ điều kiện: CASE hay WHERE? Giải thích.

### Bài 3 — GROUP BY và đối soát

1. Tính giá trị đơn đủ điều kiện theo WEB, STORE, MARKETPLACE và UNKNOWN.
2. Tổng các kênh có bằng tổng toàn doanh nghiệp không?
3. Nếu loại sales_channel NULL, số tiền bị thiếu là bao nhiêu?
4. Chỉ số nào nên dùng để cảnh báo khi xuất hiện order_status mới?

### Bài 4 — Ngưỡng phân nhóm

1. Đếm số đơn HIGH, MEDIUM, LOW.
2. Tính tổng giá trị danh nghĩa mỗi nhóm.
3. Nếu đơn có giá trị đúng **500.000 VND**, nhóm nào? Nếu đúng **1.000.000 VND**, nhóm nào?
4. Vì sao cần quy tắc riêng cho số âm hoặc NULL?

### Bài 5 — Tỷ lệ và trung bình

1. Tính tỷ lệ **số đơn** đủ điều kiện trên tổng số đơn.
2. Tính giá trị trung bình của một đơn đủ điều kiện.
3. Nếu lấy trung bình tỷ lệ đủ điều kiện của bốn kênh, kết quả có bằng tỷ lệ toàn công ty không? Vì sao?
4. Phân biệt “tỷ lệ số đơn đủ điều kiện” với “tỷ trọng giá trị đủ điều kiện”.

### Bài 6 — Thiết kế có thể bảo trì

Một doanh nghiệp muốn đổi định nghĩa **ELIGIBLE** từ CONFIRMED/DELIVERED sang chỉ DELIVERED kể từ một ngày được phê duyệt. Hãy nêu các bước cần làm để số liệu lịch sử và các báo cáo hiện hành vẫn có thể giải thích, đối soát.

### Gợi ý tự đối chiếu

**Bài 1:**

~~~sql
CASE order_status
    WHEN 'CONFIRMED' THEN 'Da xac nhan'
    WHEN 'DELIVERED' THEN 'Da giao'
    WHEN 'PENDING'   THEN 'Cho'
    ELSE 'Khac'
END AS status_label

CASE
    WHEN order_amount_vnd >= 1000000 THEN 'HIGH'
    WHEN order_amount_vnd >= 500000  THEN 'MEDIUM'
    WHEN order_amount_vnd >= 0       THEN 'LOW'
    ELSE 'INVALID'
END AS value_band
~~~

Nhánh >= 0 nếu đứng đầu sẽ bắt tất cả các số không âm trước khi tới MEDIUM/HIGH.

**Bài 2:** Có **7 đơn đủ điều kiện**, **5.200.000 VND**; **1 PENDING**, **2 CANCELLED/RETURNED**. COUNT đếm **mọi giá trị không NULL**, kể cả 0; dùng SUM(CASE THEN 1 ELSE 0 END) hoặc COUNT(CASE THEN 1 END). WHERE phù hợp khi muốn **chỉ giữ dòng đủ điều kiện**; CASE hữu ích khi tính nhiều nhóm/KPI trên cùng tập.

**Bài 3:** WEB **1.150.000**, STORE **2.300.000**, MARKETPLACE **1.450.000**, UNKNOWN **300.000** VND; tổng **5.200.000 VND**. Nếu bỏ UNKNOWN thiếu **300.000 VND**. Cần kiểm tra số dòng **UNMAPPED** hoặc trạng thái không nằm trong danh mục đã công bố.

**Bài 4:** HIGH **2 đơn / 2.700.000 VND**; MEDIUM **4 đơn / 3.050.000 VND**; LOW **4 đơn / 1.100.000 VND**. Đúng 500.000 là **MEDIUM**, đúng 1.000.000 là **HIGH**. Âm/NULL cần nhóm kiểm tra riêng, không được tùy ý đưa vào LOW.

**Bài 5:** Tỷ lệ đơn đủ điều kiện **7/10 = 70%**; trung bình giá trị đủ điều kiện **5.200.000/7 ≈ 742.857,14 VND**. Trung bình đơn giản bốn tỷ lệ theo kênh ≈ **75%** nên sai do các kênh có quy mô khác nhau; phải cộng tử/mẫu. Tỷ trọng giá trị là **5.200.000/6.850.000 ≈ 75,91%**, không phải tỷ lệ số đơn.

**Bài 6:** Ghi **owner phê duyệt, ngày hiệu lực, định nghĩa cũ/mới**; phân tích các báo cáo/KPI phụ thuộc; chọn cần **tái tính lịch sử** hay giữ báo cáo theo định nghĩa tại từng thời điểm; kiểm thử so sánh và đối soát; triển khai trong view/lớp ngữ nghĩa hoặc bảng quy tắc có phiên bản; công bố thay đổi, chú giải dashboard và lưu khả năng tái hiện số cũ.

## Ghi nhớ để áp dụng

**CASE** giúp đưa quy tắc nghiệp vụ vào SQL dưới dạng giá trị có thể tính toán. Nhưng CASE chỉ đúng khi **điều kiện, thứ tự nhánh, xử lý NULL, kiểu kết quả và ngữ nghĩa KPI** đều rõ ràng.

Khi dùng CASE cho một báo cáo BI, hãy kiểm tra theo chuỗi: **Quy tắc nghiệp vụ đã được xác nhận chưa? → Mỗi dòng thuộc đúng nhóm chưa? → Có trạng thái chưa ánh xạ không? → Tổng chi tiết có khớp tổng nguồn không? → Tỷ lệ có đúng tử số/mẫu số không? → Định nghĩa có được dùng nhất quán ở Excel, Power BI, Tableau và Looker không?** Đó là nền tảng để phân nhóm hữu ích và ra quyết định đáng tin cậy.
