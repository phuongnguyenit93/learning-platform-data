# Truy vấn, lọc và chuẩn hóa dữ liệu đầu vào cho báo cáo

Một truy vấn SQL trả về kết quả không có nghĩa là số liệu đó đã phù hợp để đưa vào báo cáo **Business Intelligence (BI)**. Nếu cùng một dòng đơn hàng xuất hiện ở hai phiên bản, dữ liệu bị lưu theo nhiều múi giờ hoặc có cả đơn hủy và tiền tệ khác nhau, lệnh **SUM** đơn giản có thể tạo ra chỉ số sai. Bước **truy vấn, lọc và chuẩn hóa dữ liệu đầu vào** là cầu nối giữa dữ liệu vận hành và mô hình phục vụ quyết định kinh doanh.

Trong chương **SQL phân tích**, bài học này hướng dẫn xác định phạm vi dữ liệu, truy xuất đúng độ hạt, chuẩn hóa kiểu và mã, lọc theo quy tắc nghiệp vụ, xử lý phiên bản, tổng hợp kết quả và đối soát trước khi dữ liệu được sử dụng trong Excel, Power BI, Tableau hoặc Looker.

> **Nguyên tắc:** SQL để tạo báo cáo phải thể hiện rõ **đối tượng được tính, khoảng thời gian, trạng thái nghiệp vụ, đơn vị đo, quy tắc chọn bản ghi và cách xử lý ngoại lệ**. Một truy vấn chạy được nhưng không giải thích được các điều kiện này chưa phải là định nghĩa chỉ số đáng tin cậy.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định **độ hạt (grain)** và điều kiện lấy dữ liệu trước khi viết truy vấn cho một KPI.
2. Dùng các thành phần **SELECT, FROM, WHERE, JOIN, GROUP BY, HAVING, ORDER BY** và **CTE** đúng mục đích.
3. Chuẩn hóa mã định danh, ngày giờ, trạng thái, kiểu số và đơn vị tiền tệ mà không làm sai ý nghĩa dữ liệu.
4. Chọn phiên bản mới nhất của bản ghi, phát hiện bản ghi trùng/xung đột và tránh nhân dòng khi JOIN.
5. Tạo bảng tổng hợp dùng cho dashboard, kèm các kiểm tra về tính đầy đủ, số dòng và tổng tiền.

## 2. Bắt đầu bằng hợp đồng dữ liệu, không bắt đầu bằng SELECT *

Trước khi truy vấn, thống nhất câu hỏi: **“Tổng số tiền bán của các đơn đủ điều kiện trong tháng 11/2026 tại Việt Nam, phân theo kênh là bao nhiêu?”**

Một **hợp đồng dữ liệu cho báo cáo** nên mô tả:

| Nội dung | Quy tắc minh họa |
|---|---|
| **Sự kiện được đo** | Dòng hàng trong đơn bán; số tiền là tiền hàng sau giảm giá của dòng đó. |
| **Độ hạt đầu vào** | Một dòng cho một mã dòng hàng ở trạng thái hiện hành trong một hệ thống nguồn. |
| **Khóa bản ghi** | **source_system + line_id**; mã dòng chỉ duy nhất trong hệ thống nguồn. |
| **Ngày nghiệp vụ** | Thời điểm tạo đơn quy về múi giờ **Asia/Ho_Chi_Minh**. |
| **Kỳ báo cáo** | Từ **00:00 ngày 01/11/2026** đến trước **00:00 ngày 01/12/2026** theo giờ Việt Nam. |
| **Trạng thái được tính** | **PAID**, **COMPLETED** theo quy ước quản trị giả định; không tính **CANCELLED**. |
| **Tiền tệ** | Chỉ tổng hợp dữ liệu đã chuẩn hóa về **VND**. Dòng tiền tệ khác phải có tỷ giá hợp lệ hoặc được ghi là chưa quy đổi, không tự cộng. |
| **Công thức dòng** | **net_line_amount = gross_amount − discount_amount** khi số tiền, giảm giá đều hợp lệ. |
| **KPI kết quả** | Tiền bán, số dòng bán, số đơn phân biệt, tổng số lượng và tiền bán bình quân trên mỗi đơn. |
| **Ngoại lệ** | Thiếu khóa, trùng phiên bản mâu thuẫn, số tiền không hợp lệ, tỷ giá thiếu hoặc dữ liệu chưa đủ kỳ phải được kiểm tra trước khi công bố. |

**Phạm vi này chỉ minh họa tiền hàng sau giảm giá**, chưa xét thuế, phí, hoàn tiền, chiết khấu cấp đơn hay quy tắc ghi nhận doanh thu kế toán. Không tự gọi phép tính là “doanh thu thuần kế toán” nếu các thành phần và thời điểm chưa được bộ phận tài chính xác nhận.

### 2.1. Phân biệt dòng hàng, đơn hàng và lần cập nhật

Một đơn có thể chứa nhiều dòng sản phẩm. Nếu bảng dữ liệu có **một dòng/mặt hàng trong đơn**, **COUNT(*)** đo số dòng hàng chứ không đo số đơn. Để đếm đơn, dùng **COUNT(DISTINCT order_id)** sau khi chọn tập bản ghi hợp lệ. Nếu cùng mã dòng hàng có nhiều phiên bản cập nhật, phải chọn phiên bản hợp lệ trước khi đếm dòng.

Những đại lượng này không thay thế nhau:

| Đại lượng | Cách tính theo độ hạt đã chọn | Ý nghĩa |
|---|---|---|
| **Số dòng hàng** | COUNT(*) sau khi làm sạch và chọn phiên bản | Bao nhiêu dòng hàng hợp lệ. |
| **Số đơn** | COUNT(DISTINCT order_id) | Bao nhiêu đơn phân biệt có dòng hợp lệ trong tập đang xem. |
| **Số lượng bán** | SUM(quantity) | Số đơn vị sản phẩm theo **đơn vị đã chuẩn hóa**. |
| **Tiền bán** | SUM(gross_amount − discount_amount) | Tổng tiền hàng hợp lệ trong **cùng đồng tiền báo cáo**. |
| **Tiền bán bình quân/đơn** | Tổng tiền bán / số đơn phân biệt | KPI có mẫu số là **đơn**, không phải dòng hàng. |

Nếu một đơn có dòng ở hai kênh theo quy tắc nhập liệu đặc biệt, số đơn phân biệt của từng kênh **không nhất thiết cộng được** để thành số đơn toàn doanh nghiệp. Muốn có số đơn toàn doanh nghiệp, cần đếm DISTINCT trên toàn tập theo định nghĩa khóa đơn.

## 3. Bảng dữ liệu minh họa

Giả sử doanh nghiệp có bảng staging **stage_sales_lines**. Mỗi dòng là một phiên bản ghi nhận của một dòng hàng. Các cột chính:

| Cột | Kiểu dữ liệu phù hợp | Vai trò |
|---|---|---|
| **source_system, line_id, order_id** | Text | Định danh nguồn, dòng hàng và đơn. |
| **product_code, channel_code** | Text | Mã sản phẩm, mã kênh bán. |
| **ordered_at_utc, updated_at_utc** | TIMESTAMPTZ trong PostgreSQL | Thời điểm có timezone, nguồn gửi giá trị ở UTC. |
| **source_version** | Số nguyên | Phiên bản tăng dần cho một dòng hàng. |
| **status, currency_code** | Text | Trạng thái đơn và đồng tiền gốc. |
| **quantity** | NUMERIC | Số lượng hàng; cần nêu đơn vị theo sản phẩm. |
| **gross_amount, discount_amount** | NUMERIC | Giá trị tiền trước giảm giá và giảm giá, **cùng đồng tiền gốc**. |

Toàn bộ dòng dưới đây có **source_system = SALES**. Giá trị tiền ghi theo mã tiền tệ đi kèm; dữ liệu và ngày giờ đều **giả định**, không phải giao dịch thực tế.

| line_id / order_id | Thời điểm tạo (UTC) | Trạng thái | Kênh | SKU | SL | Gross | Discount | Tiền | Phiên bản |
|---|---|---|---|---|---:|---:|---:|---|---:|
| A01 / O101 | 01/11 03:00 | PAID | WEB | P01 | 2 | 400.000 | 20.000 | VND | 1 |
| A02 / O101 | 01/11 03:00 | PAID | WEB | P02 | 1 | 150.000 | 0 | VND | 1 |
| A03 / O102 | 02/11 07:00 | PAID | POS | P01 | 1 | 200.000 | 10.000 | VND | 1 |
| A03 / O102 | 02/11 07:00 | COMPLETED | POS | P01 | 1 | 200.000 | 10.000 | VND | 2 |
| A04 / O103 | 03/11 07:00 | CANCELLED | WEB | P03 | 1 | 300.000 | 0 | VND | 1 |
| A05 / O104 | 04/11 07:00 | COMPLETED | WEB | P02 | 1 | 100 | 0 | USD | 1 |
| A06 / O105 | 30/11 17:30 | COMPLETED | WEB | P01 | 1 | 200.000 | 0 | VND | 1 |
| A07 / O106 | 25/11 07:00 | COMPLETED | POS | P02 | 2 | 300.000 | 30.000 | VND | 1 |
| A08 / O107 | 27/11 07:00 | COMPLETED | WEB | P03 | 1 | 80.000 | 90.000 | VND | 1 |

Ngoài các cột hiển thị, ví dụ giả định có **updated_at_utc** và hai bản A03 được xác định theo **source_version**. Mỗi khóa/phiên bản chỉ có một nội dung; không có dữ liệu trái ngược ở cùng phiên bản. Tất cả số lượng trong bảng được quy đổi hợp lệ sang **chiếc**. Đây là **9 dòng dữ liệu thô**, trong đó A03 xuất hiện hai phiên bản.

## 4. Cấu trúc truy vấn SQL phục vụ phân tích

### 4.1. SELECT, FROM và WHERE

**SELECT** chọn trường cần trả về; **FROM** xác định bảng; **WHERE** lọc các dòng **trước khi tổng hợp**.

~~~sql
SELECT
    line_id,
    order_id,
    status,
    quantity,
    gross_amount,
    discount_amount
FROM stage_sales_lines
WHERE source_system = 'SALES'
  AND currency_code = 'VND';
~~~

Truy vấn trên mới chỉ là **khảo sát nguồn**, chưa phải doanh thu tháng 11: nó có thể chứa đơn hủy, dữ liệu ngoài tháng, số tiền giảm giá bất hợp lệ và nhiều phiên bản của một dòng hàng.

**Không nên dùng SELECT * làm hợp đồng dữ liệu cuối cùng:** khi hệ thống nguồn thêm hoặc đổi trường, bảng báo cáo có thể thay đổi mà không có quyết định của người quản trị dữ liệu. Nên chọn các cột cụ thể, đặt alias mô tả rõ đơn vị và ý nghĩa.

### 4.2. WHERE khác HAVING

**WHERE** lọc bản ghi đầu vào; **HAVING** lọc **nhóm đã được GROUP BY và tổng hợp**.

~~~sql
SELECT
    channel_code,
    COUNT(*) AS line_count,
    SUM(gross_amount) AS gross_amount_in_source_currency
FROM stage_sales_lines
WHERE status IN ('PAID', 'COMPLETED')
GROUP BY channel_code
HAVING COUNT(*) >= 2
ORDER BY line_count DESC;
~~~

**Đây chỉ là ví dụ cú pháp**: không sử dụng **gross_amount_in_source_currency** làm KPI tiền ở bài này, vì dữ liệu nguồn vẫn có cả VND lẫn USD, phiên bản A03 lặp và các dòng chưa kiểm tra. Việc đưa một phép tính vào SQL không đồng nghĩa giá trị đó đã đủ điều kiện nghiệp vụ.

### 4.3. Các bước xử lý theo logic

Đọc một truy vấn tổng hợp theo thứ tự logic giúp tránh nhầm lẫn:

1. **FROM/JOIN** xác định tập bản ghi và quan hệ.
2. **WHERE** loại những dòng không thuộc phạm vi.
3. **GROUP BY** tạo các nhóm.
4. **HAVING** loại nhóm không đáp ứng điều kiện.
5. **SELECT** tính biểu thức/cột đầu ra cho các dòng hoặc nhóm.
6. **ORDER BY** sắp xếp đầu ra; **LIMIT/FETCH** giới hạn số dòng để xem.

Thứ tự thực thi vật lý do bộ tối ưu hóa quyết định có thể khác, nhưng cách đọc logic này đủ để giải thích **WHERE** và **HAVING**. **ORDER BY** quyết định trật tự hiển thị, không bảo đảm dữ liệu “mới nhất” nếu truy vấn không có định nghĩa phiên bản và thứ tự rõ ràng.

## 5. Chuẩn hóa dữ liệu nguồn trước khi lọc

### 5.1. Chuẩn hóa mã và xử lý khoảng trắng

Trong thực tế, kênh **web**, **WEB** và ** WEB ** có thể cùng nghĩa. Nếu mã được tổ chức chuẩn hóa theo chữ hoa:

~~~sql
SELECT
    NULLIF(TRIM(line_id), '') AS line_id,
    NULLIF(TRIM(order_id), '') AS order_id,
    NULLIF(UPPER(TRIM(channel_code)), '') AS channel_code,
    NULLIF(UPPER(TRIM(status)), '') AS status,
    NULLIF(UPPER(TRIM(currency_code)), '') AS currency_code
FROM stage_sales_lines;
~~~

- **TRIM** loại khoảng trắng đầu/cuối; **UPPER** thống nhất chữ hoa; **NULLIF(..., '')** chuyển chuỗi trống thành NULL để phát hiện thiếu dữ liệu.
- **Không áp dụng TRIM/UPPER máy móc cho mọi mã nghiệp vụ.** Nếu mã sản phẩm phân biệt chữ hoa–thường hoặc khoảng trắng là một phần mã, việc biến đổi có thể gộp sai hai thực thể.
- **Không tự bỏ số 0 đầu** trong mã như 00123: nếu chuyển sang số, có thể mất khóa tham chiếu.
- Cần có **bảng ánh xạ mã nguồn → mã chuẩn** khi hai hệ thống có các mã khác nhau cho cùng một đối tượng; UPPER không giải quyết được vấn đề danh mục.

### 5.2. Kiểu dữ liệu số và NULL

Nên lưu **quantity, gross_amount, discount_amount** dưới kiểu **NUMERIC/DECIMAL** có độ chính xác phù hợp, không để dạng text như “1.200.000 đ”. Nguồn xuất CSV có thể dùng dấu phẩy hoặc dấu chấm theo địa phương; phải xác định **dấu thập phân và dấu phân tách hàng nghìn** trước khi ép kiểu.

Ví dụ cách tính **khi dữ liệu đã có kiểu số hợp lệ**:

~~~sql
SELECT
    line_id,
    gross_amount,
    discount_amount,
    gross_amount - discount_amount AS net_line_amount
FROM stage_sales_lines
WHERE gross_amount >= 0
  AND discount_amount >= 0
  AND discount_amount <= gross_amount
  AND quantity > 0;
~~~

**NULL cần được xử lý có lý do.** Nếu hợp đồng nguồn quy định **discount_amount NULL nghĩa là không giảm giá**, có thể dùng **COALESCE(discount_amount, 0)**. Nếu NULL có nghĩa là **chưa biết khoản giảm giá**, thay bằng 0 sẽ thổi phồng tiền bán; phải để NULL/đưa ngoại lệ cho đến khi xác minh. Tương tự, **COALESCE(amount, 0)** không phù hợp khi dữ liệu tiền bị thiếu thật.

Khi chuyển text sang NUMERIC, cần **kiểm tra giá trị không hợp lệ trước**; một biểu thức CAST trực tiếp có thể làm cả truy vấn lỗi. Hàm chuyển kiểu an toàn như **TRY_CAST/SAFE_CAST** tùy thuộc hệ quản trị; PostgreSQL tiêu chuẩn không có hàm TRY_CAST tích hợp như một số hệ khác. Không sao chép công thức xử lý text của một nền tảng sang nền tảng khác mà không kiểm tra.

### 5.3. Chọn kiểu thời gian đúng và thống nhất múi giờ

Nếu nguồn lưu thời gian ở **UTC** và cột PostgreSQL có kiểu **TIMESTAMPTZ**, có thể hiển thị thời gian nghiệp vụ Việt Nam:

~~~sql
SELECT
    line_id,
    ordered_at_utc,
    ordered_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS ordered_at_vn
FROM stage_sales_lines;
~~~

Với ví dụ, **A06 lúc 17:30 UTC ngày 30/11** tương ứng **00:30 ngày 01/12** tại Việt Nam, nên **không thuộc tháng 11** theo quy ước báo cáo.

**Không lấy ngày UTC trước rồi mới đổi sang giờ Việt Nam**: làm như vậy có thể gắn sai tháng cho các sự kiện gần nửa đêm. Nếu cột nguồn là **TIMESTAMP không kèm timezone** nhưng giá trị thực sự biểu thị UTC, phải xác nhận và gắn timezone nguồn trước khi chuyển; biểu thức SQL sẽ khác với trường hợp TIMESTAMPTZ.

### 5.4. Khoảng thời gian nửa mở

Lọc theo ngày/giờ bằng khoảng **[bắt đầu, kết thúc)**:

~~~sql
WHERE ordered_at_vn >= TIMESTAMP '2026-11-01 00:00:00'
  AND ordered_at_vn <  TIMESTAMP '2026-12-01 00:00:00'
~~~

Cách này tránh phải đoán thời khắc cuối tháng là **23:59:59**, **23:59:59.999** hay độ chính xác khác của timestamp. Khi dùng trong truy vấn nguồn lớn, cũng có thể chuyển **hai mốc địa phương sang UTC trước** rồi lọc trực tiếp trên cột thời gian gốc để tận dụng chỉ mục/phân vùng, miễn là kết quả đúng cùng một phạm vi.

## 6. Lọc trạng thái và chọn phiên bản: thứ tự rất quan trọng

Bản ghi **A03** xuất hiện hai lần: phiên bản 1 có trạng thái PAID, phiên bản 2 là COMPLETED. Cả hai đều mô tả **cùng một dòng hàng**, không phải hai dòng cần cộng.

Một cách chọn phiên bản hiện hành là dùng **ROW_NUMBER**:

~~~sql
WITH ranked AS (
    SELECT
        source_system,
        line_id,
        order_id,
        status,
        source_version,
        updated_at_utc,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, line_id
            ORDER BY source_version DESC, updated_at_utc DESC
        ) AS rn
    FROM stage_sales_lines
)
SELECT *
FROM ranked
WHERE rn = 1;
~~~

Trong điều kiện nguồn có **source_version tăng dần và đáng tin**, kết quả giữ **A03 phiên bản 2**. **Chọn bản hiện hành trước khi áp dụng bộ lọc trạng thái**: nếu lọc PAID trước, bạn có thể giữ một trạng thái cũ dù nguồn đã hủy hoặc cập nhật đơn.

**Điều kiện kiểm soát cần kiểm tra riêng trước ROW_NUMBER:**

- Khóa **source_system + line_id** không bị NULL hoặc trống.
- **source_version** hợp lệ, không tự tăng lùi theo nghiệp vụ.
- Hai bản ghi có **cùng khóa, cùng version nhưng nội dung khác nhau** phải được phát hiện và cách ly; ROW_NUMBER sẽ chọn tùy thuộc thứ tự nếu chỉ có tiêu chí hòa không ổn định.
- Nếu nguồn chỉ có thời gian cập nhật, không có phiên bản đáng tin, phải thống nhất cách xác định bản mới nhất, xử lý timestamp bằng nhau và trường hợp cập nhật đến muộn.
- Với bảng **event log** cần giữ nhiều sự kiện hợp lệ, không dùng một dòng hiện hành cho mỗi đơn; chọn khóa ở đúng **độ hạt** sự kiện.

Truy vấn dò các nhóm cần xem xét:

~~~sql
SELECT
    source_system,
    line_id,
    source_version,
    COUNT(*) AS records_at_same_version
FROM stage_sales_lines
GROUP BY source_system, line_id, source_version
HAVING COUNT(*) > 1;
~~~

Kết quả có dòng **không tự chứng minh đó là lỗi**: có thể là cùng thông điệp được phát lại. Cần đối chiếu các trường nghiệp vụ hoặc checksum để phân biệt **trùng hoàn toàn** với **xung đột cùng phiên bản**.

## 7. Truy vấn hoàn chỉnh: chuẩn hóa rồi tổng hợp theo kênh

Truy vấn dưới đây dùng **PostgreSQL** và các cột đã mô tả tại mục 3. Giả định staging đã được kiểm tra **kiểu dữ liệu, tính hợp lệ của timestamp và version, tính nhất quán của đồng tiền trên từng dòng, không có xung đột cùng version**. Cột **ordered_at_utc** có kiểu TIMESTAMPTZ. Mã nguồn có thể có khoảng trắng/chữ thường nên chuẩn hóa trước khi phân phiên bản.

~~~sql
WITH normalized AS (
    SELECT
        NULLIF(UPPER(TRIM(source_system)), '') AS source_system,
        NULLIF(TRIM(line_id), '') AS line_id,
        NULLIF(TRIM(order_id), '') AS order_id,
        NULLIF(TRIM(product_code), '') AS product_code,
        NULLIF(UPPER(TRIM(channel_code)), '') AS channel_code,
        NULLIF(UPPER(TRIM(status)), '') AS status,
        NULLIF(UPPER(TRIM(currency_code)), '') AS currency_code,
        quantity,
        gross_amount,
        discount_amount,
        source_version,
        updated_at_utc,
        ordered_at_utc AT TIME ZONE 'Asia/Ho_Chi_Minh'
            AS ordered_at_vn
    FROM stage_sales_lines
),
ranked AS (
    SELECT
        n.*,
        ROW_NUMBER() OVER (
            PARTITION BY source_system, line_id
            ORDER BY source_version DESC, updated_at_utc DESC
        ) AS rn
    FROM normalized AS n
),
latest AS (
    SELECT *
    FROM ranked
    WHERE rn = 1
),
eligible AS (
    SELECT
        source_system,
        line_id,
        order_id,
        product_code,
        channel_code,
        ordered_at_vn,
        quantity,
        gross_amount - discount_amount AS net_amount_vnd
    FROM latest
    WHERE source_system IS NOT NULL
      AND line_id IS NOT NULL
      AND order_id IS NOT NULL
      AND product_code IS NOT NULL
      AND channel_code IS NOT NULL
      AND ordered_at_vn >= TIMESTAMP '2026-11-01 00:00:00'
      AND ordered_at_vn <  TIMESTAMP '2026-12-01 00:00:00'
      AND status IN ('PAID', 'COMPLETED')
      AND currency_code = 'VND'
      AND quantity > 0
      AND gross_amount >= 0
      AND discount_amount >= 0
      AND discount_amount <= gross_amount
)
SELECT
    channel_code,
    COUNT(*) AS sale_line_count,
    COUNT(DISTINCT order_id) AS order_count,
    SUM(quantity) AS sold_qty,
    SUM(net_amount_vnd) AS net_sales_amount_vnd
FROM eligible
GROUP BY channel_code
ORDER BY channel_code;
~~~

**Vì sao chia thành CTE?** Mỗi CTE mang một trách nhiệm có thể kiểm thử: **normalized** làm sạch mã/thời gian, **ranked** xác định thứ tự phiên bản, **latest** chọn một phiên bản, **eligible** áp quy tắc nghiệp vụ, bước cuối mới tính chỉ số. Với môi trường dữ liệu lớn, kiến trúc này có thể được triển khai thành các bước ELT/vật hóa phù hợp; CTE giúp diễn giải logic chứ không mặc định giúp truy vấn nhanh hơn.

### 7.1. Đáp án dữ liệu mẫu

Sau khi lấy phiên bản hiện hành, lọc theo **tháng địa phương, trạng thái, đồng tiền và điều kiện hợp lệ**, còn **4 dòng**: A01, A02, A03 phiên bản 2 và A07.

| Kênh | Dòng hợp lệ | Đơn phân biệt | Số chiếc | Tiền bán VND |
|---|---:|---:|---:|---:|
| **POS** | 2 | 2 | 3 | **460.000** |
| **WEB** | 2 | 1 | 3 | **530.000** |
| **Toàn tập** | **4** | **3** | **6** | **990.000** |

Chi tiết:

- A01: **400.000 − 20.000 = 380.000 VND**.
- A02: **150.000 − 0 = 150.000 VND**.
- A03 phiên bản 2: **200.000 − 10.000 = 190.000 VND**.
- A07: **300.000 − 30.000 = 270.000 VND**.
- **Tổng tiền bán = 990.000 VND**; **tiền bán bình quân/đơn = 990.000 / 3 = 330.000 VND/đơn**; **tiền bán/chiếc = 990.000 / 6 = 165.000 VND/chiếc**.

**Năm lý do loại trừ/không nhân thêm:**

1. Bản **A03 phiên bản 1** bị thay thế bởi phiên bản 2, không cộng hai lần.
2. **A04** bị hủy, không thuộc tập đơn đủ điều kiện.
3. **A05** là **USD**, chưa có tỷ giá VND được xác nhận; không cộng 100 vào tiền VND.
4. **A06** thuộc **ngày 01/12 giờ Việt Nam**, nằm ngoài tháng 11.
5. **A08** có **discount_amount = 90.000 > gross_amount = 80.000**, không đạt điều kiện kiểm tra tiền; cần đưa vào luồng xử lý ngoại lệ.

**Lưu ý quan trọng:** Kết quả 990.000 VND là **tổng trên tập dữ liệu hợp lệ hiện có**, không phải khẳng định toàn bộ giao dịch của doanh nghiệp đã được đối soát hoàn chỉnh. Dòng A05 và A08 cần được ghi rõ tình trạng nếu báo cáo muốn bao phủ **mọi giao dịch đủ điều kiện của tất cả tiền tệ**. Không gọi việc loại chúng là “đã sửa dữ liệu” hoặc ngầm hiển thị tổng là đã đầy đủ.

### 7.2. Tách đối soát tổng khỏi tổng theo kênh

Nếu muốn tổng toàn bộ kỳ, nên tính **trực tiếp trên tập eligible**, không mặc định cộng số đơn phân biệt theo các kênh khi một đơn có thể gắn nhiều kênh:

~~~sql
-- Chạy ở phạm vi WITH ... eligible như truy vấn mục 7
SELECT
    COUNT(*) AS sale_line_count,
    COUNT(DISTINCT order_id) AS distinct_orders,
    SUM(quantity) AS sold_qty,
    SUM(net_amount_vnd) AS net_sales_amount_vnd
FROM eligible;
~~~

Trong dữ liệu mẫu, mỗi đơn chỉ có một kênh nên số đơn nhóm cộng lại bằng số đơn toàn tập. Đây là **đặc điểm của bộ dữ liệu minh họa**, không phải định luật của COUNT(DISTINCT).

## 8. JOIN dữ liệu để làm giàu báo cáo mà không làm sai tổng

Khi thêm ngành hàng vào dòng bán, có thể JOIN với **dim_product**. Nhưng trước đó phải xác nhận bảng chiều chứa **một dòng trên một product_code** trong phạm vi đang dùng:

~~~sql
SELECT
    product_code,
    COUNT(*) AS row_count
FROM dim_product
GROUP BY product_code
HAVING COUNT(*) > 1 OR product_code IS NULL;
~~~

Nếu kết quả không rỗng, phải tìm hiểu bảng này có bản ghi nhân đôi, nhiều phiên bản lịch sử hay khóa thực sự là khóa ghép. **Không lấy ngẫu nhiên một bản ghi** để khiến JOIN “hết lỗi”.

Ví dụ JOIN sau khi đã chuẩn hóa và bảo đảm khóa duy nhất:

~~~sql
SELECT
    e.channel_code,
    p.category_name,
    COUNT(*) AS sale_lines,
    SUM(e.net_amount_vnd) AS net_sales_amount_vnd
FROM eligible_sales AS e
LEFT JOIN dim_product AS p
  ON p.product_code = e.product_code
GROUP BY e.channel_code, p.category_name;
~~~

Ở đây **eligible_sales** là bảng hoặc view đã được tạo từ logic làm sạch trong mục 7, không phải bảng thô. **LEFT JOIN** giữ dòng bán nếu thiếu sản phẩm; cần gắn nhãn **Chưa ánh xạ** và kiểm tra tỷ lệ thiếu chiều, chứ không âm thầm coi NULL là một danh mục hợp lệ. Nếu **dim_product** chứa nhiều dòng trên một mã, **LEFT JOIN vẫn làm nhân doanh thu**.

Với bảng sản phẩm **SCD Type 2**, mã nghiệp vụ có thể có nhiều phiên bản lịch sử. Lúc đó phải JOIN bằng **surrogate key phiên bản** hoặc theo **khoảng thời gian hiệu lực không chồng lấn** phù hợp với ngày nghiệp vụ, chứ không dùng JOIN theo product_code đơn lẻ.

## 9. Những kiểm tra chất lượng phải chạy trước khi xuất bản

Tạo **bảng báo cáo không chỉ là một truy vấn SELECT**. Tập đầu vào phải có dấu vết về số liệu bị loại và nguyên nhân.

### 9.1. Các nhóm kiểm tra nên có

| Kiểm tra | Ví dụ điều kiện | Hành động khi vi phạm |
|---|---|---|
| **Khóa nguồn** | source_system và line_id không rỗng; cùng khóa có quy tắc phiên bản rõ. | Cách ly, xác nhận lại định danh. |
| **Xung đột phiên bản** | Không có hai bản cùng khóa/version nhưng khác nội dung. | Chặn chọn dòng tùy ý; yêu cầu nguồn xác minh. |
| **Kiểu số** | quantity và tiền có thể chuyển thành NUMERIC; lượng > 0 ở tập bán. | Không ép text sai thành 0; báo lỗi nhập/định dạng. |
| **Số tiền** | 0 ≤ discount_amount ≤ gross_amount theo hợp đồng nghiệp vụ. | Tách ngoại lệ như A08; không mặc định thành tiền bán âm nếu không có quy tắc. |
| **Trạng thái** | Mã thuộc từ điển; điều kiện PAID/COMPLETED được owner phê duyệt. | Phân loại mã lạ; không tự xem là đã thanh toán. |
| **Kỳ và múi giờ** | Ngày nghiệp vụ sau chuyển timezone và khoảng kỳ không chồng lấn. | Đối chiếu bản ghi sát ranh giới kỳ như A06. |
| **Tiền tệ** | Không cộng USD và VND chưa quy đổi; tỷ giá có nguồn, ngày hiệu lực và hướng. | Gắn cờ chưa quy đổi; không xuất bản tổng đa tiền tệ thiếu dữ liệu. |
| **Tham chiếu** | product_code và channel_code hợp lệ trong bảng chuẩn. | Gắn cờ unmapped; xem xét chặn phân tích theo chiều. |
| **Tính đầy đủ** | Có dữ liệu đủ kênh, kỳ, nguồn; pipeline cập nhật trong mức trễ cho phép. | Cảnh báo dữ liệu thiếu hoặc chưa chốt. |
| **Đối soát** | Số dòng, số đơn, tổng tiền trước/sau JOIN khớp theo quy tắc. | Điều tra mất/nhân dòng trước công bố. |

### 9.2. Mô hình theo dõi dòng bị loại

Không cần một lý do duy nhất cho mỗi dòng: một dòng có thể đồng thời sai tiền tệ và thiếu mã. Nếu làm bảng **số lượng theo lý do**, tổng số lỗi theo lý do có thể **lớn hơn số dòng bị loại duy nhất**. Nên lưu cả:

- **Mã dòng nguồn và phiên bản** bị ảnh hưởng, khóa liên kết để truy vết.
- **Danh sách mã lỗi**, ví dụ INVALID_AMOUNT, UNCONVERTED_CURRENCY, OUTSIDE_PERIOD, INELIGIBLE_STATUS, DUPLICATE_VERSION.
- **Số tiền gốc, mã tiền, thời điểm nghiệp vụ** và lý do lọc nếu dữ liệu cho phép.
- **Run ID/batch ID, thời gian kiểm tra, người chịu trách nhiệm, quyết định xử lý**.
- **Số dòng và tổng giá trị nằm ngoài KPI** vì cố ý lọc phạm vi, tách biệt với số dòng **bị lỗi chất lượng**.

Chẳng hạn **A04 CANCELLED** là một dòng *ngoài phạm vi KPI đã phê duyệt*, không nhất thiết là lỗi dữ liệu. **A08** mới là lỗi theo điều kiện tiền trong ví dụ. **A05** là giao dịch ngoại tệ **chưa được xử lý để quy đổi**, không mặc định là dữ liệu nguồn sai.

### 9.3. Kiểm tra đối soát mẫu

Với tập đã làm sạch **eligible_sales**:

~~~sql
-- Kiểm tra trùng khóa ở bảng dữ liệu dành cho báo cáo
SELECT
    source_system,
    line_id,
    COUNT(*) AS row_count
FROM eligible_sales
GROUP BY source_system, line_id
HAVING COUNT(*) > 1;

-- Tổng số dòng/đơn/tiền trong một phạm vi báo cáo
SELECT
    COUNT(*) AS line_count,
    COUNT(DISTINCT order_id) AS order_count,
    SUM(quantity) AS sold_qty,
    SUM(net_amount_vnd) AS net_amount_vnd
FROM eligible_sales;
~~~

Trong ví dụ, kiểm tra khóa trùng trả về **0 dòng** và truy vấn tổng trả **4 dòng, 3 đơn, 6 chiếc, 990.000 VND**. Khi bản ghi nguồn được sửa hoặc nạp lại, phải kiểm tra các thay đổi được giải thích theo **đúng phiên bản, quy tắc thời gian và thay đổi nghiệp vụ**.

## 10. Đưa kết quả SQL vào các công cụ BI

### Excel và Power Query

Đưa bảng đã được làm sạch/chuẩn hóa vào Power Query hoặc dữ liệu nguồn bảng tính. Xác định kiểu ngày/số và đơn vị tiền trước khi tạo PivotTable. Khi thực hiện Merge với bảng danh mục, kiểm tra số dòng trước/sau Expand; tránh lấy dữ liệu thô có nhiều phiên bản rồi tính SUM trực tiếp.

### Power BI

Ưu tiên một fact có **grain, khóa, loại tiền và mốc thời gian rõ ràng**. Measure nên dùng tổng của trường đã chuẩn hóa, chẳng hạn **SUM(net_amount_vnd)** khi nguồn đã được xác nhận đầy đủ, cùng định nghĩa. Để tính bình quân/đơn, chia tổng tiền cho **DISTINCTCOUNT(order_id)** ở đúng phạm vi lọc, có xử lý mẫu số bằng 0; không lấy trung bình số tiền của các dòng hàng.

### Tableau và Looker

Công bố trường dữ liệu/measure ở semantic layer với mô tả rõ **tập trạng thái đủ điều kiện, ngày nghiệp vụ, tiền tệ và ngoại lệ**. Với các phép JOIN, khai báo và kiểm tra quan hệ nhiều–một ở bảng chiều; đừng nhầm khả năng tự tổng hợp của công cụ với việc dữ liệu đầu vào đã sạch.

### Làm mới định kỳ

Quy trình nên lưu **thời điểm chạy, kỳ dữ liệu, phiên bản truy vấn, kiểm tra chất lượng, tỷ lệ bản ghi bị loại và thời điểm công bố**. Khi nạp bù kỳ cũ, tránh **append cộng thêm dữ liệu đã có**. Sử dụng khóa hợp lệ và UPSERT/thay thế phân vùng phù hợp, rồi đối soát lại KPI trước khi công bố kết quả mới.

## 11. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Lọc theo ngày UTC nhưng dashboard dùng ngày Việt Nam | Lệch kỳ ở ranh giới ngày/tháng. | Chọn ngày nghiệp vụ, timezone và khoảng nửa mở nhất quán. |
| Lọc trạng thái trước khi chọn bản ghi mới nhất | Giữ đơn đã hủy/cập nhật theo phiên bản cũ. | Chọn phiên bản hợp lệ trước, rồi đánh giá trạng thái. |
| SUM tiền từ nhiều đồng tiền nguồn | Tổng vô nghĩa dù cú pháp SQL đúng. | Quy đổi theo tỷ giá đã xác nhận hoặc tách theo currency_code. |
| COUNT(*) sau JOIN với dòng hàng/chiều trùng | Đếm nhầm dòng hàng thành đơn, nhân doanh thu. | Chốt grain; kiểm tra khóa duy nhất của chiều và COUNT(DISTINCT) khi đúng định nghĩa. |
| Dùng DISTINCT để che dữ liệu lặp | Có thể loại giao dịch hợp lệ giống hệt hoặc bỏ sót bản cập nhật. | Chống trùng theo khóa nghiệp vụ, event ID và phiên bản. |
| COALESCE mọi NULL thành 0 | Che dấu nguồn bị thiếu và làm sai KPI. | Quy định trường hợp NULL hợp lệ và ngoại lệ bắt buộc kiểm tra. |
| Chỉ nhìn tổng sau khi lọc | Không biết thiếu bao nhiêu đơn/tiền vì loại ngoại lệ. | Duy trì bảng chất lượng và báo cáo số lượng theo lý do. |
| ORDER BY trong SELECT rồi nghĩ dữ liệu đã cố định | Kết quả phân phiên bản không ổn định hoặc thiếu khi chạy lại. | Thứ tự có khóa và version đáng tin; xử lý trường hợp hòa. |

## 12. Bài thực hành: cập nhật báo cáo sau khi nguồn phát lại

Sử dụng **toàn bộ quy tắc và bộ dữ liệu giả định ở mục 2–3**. Giả sử sau khi chốt phiên nạp đầu, nguồn gửi thêm ba dòng sau (cùng **source_system = SALES**):

| line_id / order_id | Thời điểm tạo (UTC) | Trạng thái | Kênh | SKU | SL | Gross | Discount | Tiền | Phiên bản |
|---|---|---|---|---|---:|---:|---:|---|---:|
| A09 / O108 | 12/11 08:00 | COMPLETED | POS | P02 | 1 | 120.000 | 0 | VND | 1 |
| A02 / O101 | 01/11 03:00 | PAID | WEB | P02 | 1 | 150.000 | 0 | VND | 1 |
| A03 / O102 | 02/11 07:00 | PAID | POS | P01 | 1 | 200.000 | 10.000 | VND | 1 |

Hai dòng A02 và A03 cuối bảng là **bản phát lại giống hệt các bản đã có**; giả định không có xung đột cùng khóa/version, chỉ có một dòng A09 mới hợp lệ. Mọi mốc đều chuyển về ngày tháng Việt Nam theo quy tắc.

**Câu hỏi:**

1. Sau khi nhận ba dòng mới, có bao nhiêu **dòng bán hợp lệ duy nhất**, **đơn phân biệt**, **số lượng chiếc** và **tổng tiền bán VND**?
2. Doanh thu theo kênh **POS** và **WEB** thay đổi thế nào so với bảng ở mục 7?
3. Tính tiền bán bình quân trên đơn trong toàn tập mới và nói rõ mẫu số.
4. Vì sao **không thể cộng 150.000 và 190.000 VND** từ hai bản phát lại vào tổng?
5. Nếu **A09** lại xuất hiện với **source_version = 1** nhưng **gross_amount = 140.000 VND**, phải xử lý như thế nào trước khi công bố?

### Đáp án tự đối chiếu

1. Bản A09 thêm **1 dòng/1 đơn/1 chiếc/120.000 VND** vào kết quả cũ. Tổng mới là **5 dòng bán hợp lệ duy nhất**, **4 đơn**, **7 chiếc**, **1.110.000 VND**.
2. **POS** tăng từ **460.000 lên 580.000 VND**; **WEB** giữ **530.000 VND**. Tổng **580.000 + 530.000 = 1.110.000 VND**.
3. **AOV minh họa = 1.110.000 / 4 = 277.500 VND/đơn**. Mẫu số là **4 order_id phân biệt** trong tập hợp lệ, không phải 5 dòng hàng.
4. **A02 cùng khóa/version/nội dung** là phát lại và không tạo dòng mới; **A03 phiên bản 1** cũ hơn phiên bản 2, nên không được ghi đè trạng thái hoặc cộng lại tiền.
5. Hai bản A09 cùng khóa và **cùng version nhưng khác tiền** là **xung đột**, không phải bản trùng hoàn toàn. Phải cách ly, truy vết nguồn và yêu cầu phát hành phiên bản hợp lệ hoặc quyết định sửa dữ liệu rõ ràng; không tùy tiện giữ bản đến trước hay đến sau.

**Thử mở rộng:** thay yêu cầu thành “tổng tiền bán của **tất cả tiền tệ** theo VND”. Khi đó, để đưa A05 vào cần **mã tiền, tỷ giá VND/USD có hiệu lực, loại tỷ giá, chiều quy đổi và chính sách thời điểm**. Không thể tự tính A05 từ một tỷ giá thị trường bất kỳ hoặc đơn giản giữ nguyên **100 USD** trong tổng VND.

## 13. Checklist trước khi dùng SQL làm nguồn báo cáo

- [ ] Xác định câu hỏi kinh doanh, phạm vi và **độ hạt** của tập dữ liệu.
- [ ] Ghi rõ khóa dòng, khóa đơn, phiên bản và cơ chế xử lý bản ghi bị phát lại.
- [ ] Chuẩn hóa mã trạng thái, kênh, sản phẩm theo từ điển được xác nhận; không đổi mã làm mất định danh.
- [ ] Xác định kiểu số, đơn vị đo, đơn vị tiền, ý nghĩa của NULL và xử lý giá trị bất hợp lệ.
- [ ] Chọn **ngày nghiệp vụ, múi giờ và khoảng [đầu kỳ, cuối kỳ)** chính xác.
- [ ] Chọn phiên bản hợp lệ **trước** khi lọc trạng thái; phát hiện xung đột cùng version.
- [ ] Lọc rõ đơn đủ điều kiện, giao dịch ngoài kỳ, tiền chưa quy đổi và dữ liệu lỗi.
- [ ] Trước JOIN, kiểm tra khóa chiều duy nhất, phạm vi join và độ hạt của kết quả.
- [ ] Kiểm tra **COUNT(*)**, **COUNT(DISTINCT)**, tổng số lượng và tổng tiền theo cùng một tập điều kiện.
- [ ] Đưa dòng ngoại lệ vào nhật ký có mã, nguyên nhân, thời điểm và đơn vị chịu trách nhiệm.
- [ ] Bảo đảm làm mới/nạp lại không nhân đôi số liệu và có khả năng đối soát với dữ liệu nguồn.
- [ ] Đặt tên measure, ghi chú phạm vi KPI và trạng thái đầy đủ dữ liệu trên dashboard.

Một truy vấn SQL tốt cho BI không chỉ **lấy được dữ liệu** mà còn biến dữ liệu thành tập quan sát có **ý nghĩa, phạm vi, đơn vị và độ tin cậy rõ ràng**. Khi các điều kiện lọc, chuẩn hóa, chọn phiên bản và đối soát được xác định ngay ở đầu vào, người dùng Excel, Power BI, Tableau hay Looker mới có cơ sở tin tưởng các số liệu phục vụ quyết định kinh doanh.
