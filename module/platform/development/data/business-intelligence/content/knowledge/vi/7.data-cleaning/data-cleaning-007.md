# Kiểm tra toàn vẹn tham chiếu giữa các bảng dữ liệu

Một dashboard **Business Intelligence (BI)** có thể hiển thị doanh thu thấp hơn thực tế khi nối bảng bán hàng với bảng khách hàng, hoặc cao hơn thực tế khi nối với bảng danh mục sản phẩm bị trùng mã. Cả hai vấn đề có thể xuất phát từ **toàn vẹn tham chiếu**: các bảng liên quan không đáp ứng đúng quy tắc định danh, tồn tại và quan hệ giữa bản ghi.

Trong chương **Làm sạch dữ liệu**, bài này hướng dẫn xác định quy tắc tham chiếu, kiểm tra khóa và bản ghi không tìm thấy bảng cha, phân tích nguyên nhân, lựa chọn cách xử lý và giám sát chất lượng trước khi dữ liệu đi vào Excel, Power BI, Tableau hoặc Looker. Mục tiêu cuối là bảo vệ tính đúng đắn của các chỉ số kinh doanh, mô hình dữ liệu và báo cáo phục vụ quyết định.

> **Nguyên tắc:** Không xóa một dòng giao dịch chỉ vì không tìm được khách hàng hoặc sản phẩm tham chiếu. Trước tiên phải biết khóa đó có bắt buộc hay không, lỗi nằm ở đâu và việc loại dòng sẽ tác động đến chỉ số nào.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **khóa chính (PK)**, **khóa ngoại (FK)**, khóa nghiệp vụ, khóa thay thế và **độ hạt (grain)** của bảng.
2. Phát hiện khóa cha trùng, khóa ngoại rỗng và **bản ghi mồ côi (orphan record)** bằng SQL.
3. Tính tỷ lệ tham chiếu hợp lệ với mẫu số đúng, phân biệt khóa tùy chọn với khóa bắt buộc.
4. Chỉ ra vì sao **INNER JOIN làm mất giao dịch** và **JOIN một-nhiều không kiểm soát có thể nhân doanh thu**.
5. Đề xuất cách sửa, cách ly hoặc giữ ngoại lệ có kiểm soát; thiết lập kiểm tra trong pipeline và công cụ BI.

## 2. Toàn vẹn tham chiếu là gì?

**Toàn vẹn tham chiếu (referential integrity)** là quy tắc bảo đảm giá trị tham chiếu của một bản ghi ở **bảng con** trỏ đến đúng bản ghi hợp lệ trong **bảng cha** theo quan hệ dữ liệu đã định nghĩa.

Ví dụ:

- **fact_order_line**: từng dòng hàng của đơn bán; chứa **customer_id** và **sku_id**.
- **dim_customer**: danh mục khách hàng; mỗi **customer_id** hợp lệ có một bản ghi ở mô hình khách hàng hiện hành.
- **dim_product**: danh mục sản phẩm; mỗi **sku_id** hợp lệ có một bản ghi ở mô hình sản phẩm hiện hành.

Nếu **fact_order_line.customer_id = C99**, nhưng **dim_customer** không có **C99**, dòng hàng không tìm được bản ghi khách hàng tương ứng. Đó là một **tham chiếu mồ côi** theo quy tắc vừa đặt.

### 2.1. Các loại khóa phải hiểu trước khi kiểm tra

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Khóa chính (primary key – PK)** | Định danh một dòng, duy nhất và không NULL trong bảng. | **dim_product.sku_id** trong bảng sản phẩm hiện hành. |
| **Khóa ngoại (foreign key – FK)** | Thuộc tính ở bảng con tham chiếu đến khóa duy nhất của bảng cha. | **fact_order_line.sku_id → dim_product.sku_id**. |
| **Khóa nghiệp vụ (business key)** | Mã nhận diện một đối tượng trong nghiệp vụ; có thể không duy nhất giữa nhiều hệ thống. | **order_id**, **customer_code**. |
| **Khóa thay thế (surrogate key)** | Mã do kho dữ liệu sinh để định danh một dòng chiều, thường hữu ích khi lưu lịch sử. | **customer_sk** dạng số nguyên. |
| **Khóa ghép (composite key)** | Nhiều cột cùng tạo thành định danh duy nhất. | (**source_system**, **customer_id**). |
| **Độ hạt (grain)** | Một dòng đại diện cho thực thể/sự kiện nào. | Một dòng cho một sản phẩm trong một đơn. |

Ví dụ, một đơn có ba mặt hàng sẽ có ba dòng trong **fact_order_line**. Không được kết luận các dòng này trùng vì cùng **order_id**. Khóa ở độ hạt dòng hàng có thể là (**source_system**, **order_id**, **line_id**), còn **order_id** dùng để liên kết về đơn cha.

**Điều kiện để JOIN không làm nhân dòng ở chiều nhiều-đến-một:** khóa của bảng cha phải duy nhất trong đúng phạm vi JOIN. Chẳng hạn, nếu mã khách chỉ duy nhất *trong từng hệ thống*, JOIN theo **customer_id** đơn lẻ có thể ghép nhầm khách giữa hai hệ thống; cần cả **source_system**.

### 2.2. Ràng buộc ở cơ sở dữ liệu và kiểm tra trong kho BI

Một hệ quản trị quan hệ có thể thực thi khóa ngoại để ngăn ghi giá trị FK không tồn tại. Tuy nhiên, dữ liệu đi vào hệ thống BI thường qua CSV, API, bản chụp, vùng staging, nhiều nguồn và nhiều thời điểm. Một số kho dữ liệu không thực thi toàn bộ ràng buộc PK/FK theo cách người thiết kế mong đợi; một số mô hình chỉ khai báo quan hệ để phục vụ tối ưu/trình bày.

Vì thế, **có sơ đồ quan hệ hoặc khai báo PK/FK chưa đủ để khẳng định dữ liệu đúng**. Cần kiểm tra thực tế, lưu kết quả và theo dõi ngoại lệ ở từng đợt nạp.

## 3. Chốt hợp đồng tham chiếu trước khi viết SQL

Với mỗi cặp bảng, người xây dựng BI phải ghi rõ:

| Nội dung | Câu hỏi cần trả lời |
|---|---|
| Bảng cha/con | Bản ghi nào sở hữu khóa, bản ghi nào đang tham chiếu? |
| Phạm vi duy nhất | Khóa có duy nhất toàn công ty hay chỉ trong một hệ thống, cửa hàng, công ty con? |
| Độ hạt | Một dòng cha/con biểu diễn điều gì? Quan hệ kỳ vọng là 1–1, nhiều–1 hay nhiều–nhiều? |
| Trường tham chiếu | Dùng **customer_id**, **sku_id**, khóa ghép hay surrogate key? |
| Bắt buộc hay tùy chọn | Khách mua không đăng nhập có được để **customer_id = NULL** không? |
| Thời gian hiệu lực | Chỉ cần tồn tại hiện nay, hay phải tồn tại và hợp lệ **tại ngày giao dịch**? |
| Vòng đời | Có khách hợp nhất mã, sản phẩm ngừng bán, bản ghi bị xóa mềm hoặc sự kiện đến muộn không? |
| Xử lý ngoại lệ | Chặn dữ liệu, dùng nhóm “Chưa xác định”, bổ sung dữ liệu cha hay cách ly? Ai phê duyệt? |
| Ngưỡng chấp nhận | Nguồn nào phải đạt 100%? Với ngoại lệ có chủ đích, tính tỷ lệ như thế nào? |

**NULL không đồng nghĩa với orphan.** Nếu khách mua lẻ không tạo tài khoản và quy tắc cho phép **customer_id** rỗng, đây là tình trạng **không áp dụng/không có định danh khách**. Ngược lại, **customer_id = C99** khi C99 không tồn tại trong danh mục là một tham chiếu không giải quyết được. Nếu **sku_id** bắt buộc mà bị NULL thì đó là lỗi thiếu khóa, khác với khóa có giá trị nhưng không tìm thấy sản phẩm.

## 4. Ví dụ dữ liệu bán hàng để kiểm tra

Giả sử doanh nghiệp A có bảng **fact_order_line** theo độ hạt **một dòng sản phẩm của một đơn hoàn tất**, đã loại giao dịch thử nghiệm. Mỗi dòng có số tiền thuần bằng **VND**, và các bảng chiều được xem là danh mục **hiện hành**, mỗi mã xuất hiện một lần. Dữ liệu giả định:

| line_id | order_id | customer_id | sku_id | net_amount_vnd |
|---|---|---|---|---:|
| L101 | O100 | C01 | P01 | 200.000 |
| L102 | O100 | C01 | P02 | 300.000 |
| L103 | O101 | C02 | P01 | 150.000 |
| L104 | O102 | C99 | P03 | 250.000 |
| L105 | O103 | C03 | P99 | 100.000 |
| L106 | O104 | NULL | P02 | 120.000 |

**dim_customer** chỉ có các mã **C01, C02, C03**; khách **NULL** được phép vì có giao dịch khách lẻ. **dim_product** chỉ có **P01, P02, P03**; mọi dòng bán hàng bắt buộc có mã sản phẩm.

### 4.1. Phân loại từng dòng

| Dòng | Kiểm tra khách hàng | Kiểm tra sản phẩm | Quyết định sơ bộ |
|---|---|---|---|
| L101, L102, L103 | Khớp khách | Khớp sản phẩm | Hợp lệ theo hai tham chiếu. |
| L104 | **C99 không tồn tại** | Khớp P03 | Orphan khách hàng; cần xác minh mã và nguồn. |
| L105 | Khớp C03 | **P99 không tồn tại** | Orphan sản phẩm; cần bổ sung/xác minh danh mục. |
| L106 | **NULL hợp lệ do khách lẻ** | Khớp P02 | Ghi nhận là khách không định danh, không coi là orphan. |

Kiểm đếm:

- **6 dòng hàng**, **5 đơn phân biệt** (O100 có hai dòng).
- **Tổng tiền gốc = 1.120.000 VND**.
- Có **5 dòng có customer_id**, trong đó **4 dòng khớp**, **1 dòng orphan**, **1 dòng khách lẻ NULL hợp lệ**.
- Có **6 dòng có sku_id**, trong đó **5 dòng khớp**, **1 dòng orphan**.

Các con số này được dùng xuyên suốt bài để thấy tác động của phép nối bảng và để đối chiếu SQL.

## 5. Quy trình kiểm tra toàn vẹn tham chiếu bằng SQL

Ví dụ sử dụng cú pháp SQL tương đối phổ biến; có thể cần chỉnh đôi chút cho hệ quản trị cụ thể. Giả định **dim_customer.customer_id** và **dim_product.sku_id** phải duy nhất, khác NULL; **fact_order_line.line_id** là khóa duy nhất trong phạm vi ví dụ.

### Bước 1 – Kiểm tra bảng cha trước

Nếu bảng cha có mã trùng, một dòng ở bảng con có thể JOIN thành **nhiều dòng**. Vì thế, phải kiểm tra khóa cha trước khi đếm orphan bằng phép JOIN thông thường.

~~~sql
-- Mã khách trùng hoặc NULL trong bảng chiều hiện hành
SELECT
    customer_id,
    COUNT(*) AS row_count
FROM dim_customer
GROUP BY customer_id
HAVING COUNT(*) > 1 OR customer_id IS NULL;

-- Mã sản phẩm trùng hoặc NULL
SELECT
    sku_id,
    COUNT(*) AS row_count
FROM dim_product
GROUP BY sku_id
HAVING COUNT(*) > 1 OR sku_id IS NULL;
~~~

**Kết quả kỳ vọng:** cả hai truy vấn trả về **0 dòng**. Nếu có lỗi, cần xác định đó là bản ghi bị nạp trùng, dữ liệu nhiều phiên bản hay vì khóa thiếu phạm vi hệ thống. Không tự xóa một bản ghi bất kỳ nếu chưa biết bản nào có thẩm quyền.

Đồng thời kiểm tra độ hạt của fact:

~~~sql
SELECT line_id, COUNT(*) AS row_count
FROM fact_order_line
GROUP BY line_id
HAVING COUNT(*) > 1 OR line_id IS NULL;
~~~

Trường hợp mã dòng hàng chỉ duy nhất trong một đơn, thay **line_id** bằng khóa ghép **(order_id, line_id)** và thêm **source_system** khi cần.

### Bước 2 – Tìm các mã FK có giá trị nhưng không tìm thấy bảng cha

**NOT EXISTS** là cách diễn đạt rõ cho kiểm tra này:

~~~sql
-- Dòng có mã khách không rỗng nhưng không tồn tại trong danh mục khách
SELECT f.line_id, f.order_id, f.customer_id, f.net_amount_vnd
FROM fact_order_line AS f
WHERE f.customer_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dim_customer AS c
      WHERE c.customer_id = f.customer_id
  );

-- Dòng có mã sản phẩm không rỗng nhưng không tồn tại trong danh mục sản phẩm
SELECT f.line_id, f.order_id, f.sku_id, f.net_amount_vnd
FROM fact_order_line AS f
WHERE f.sku_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1
      FROM dim_product AS p
      WHERE p.sku_id = f.sku_id
  );
~~~

Với dữ liệu ví dụ, truy vấn thứ nhất trả **L104 (C99)**; truy vấn thứ hai trả **L105 (P99)**. Truy vấn khách không trả **L106** vì NULL đã được loại khỏi phép kiểm tra orphan; tính hợp lệ của NULL được đánh giá ở phép kiểm tra riêng.

**Tránh NOT IN khi tập con có thể chứa NULL.** SQL sử dụng logic ba giá trị: một NULL trong tập con có thể khiến điều kiện **NOT IN** cho kết quả không như mong đợi. **NOT EXISTS** rõ ràng hơn cho mục đích tìm FK không tồn tại.

### Bước 3 – Kiểm tra FK rỗng theo đúng chính sách

~~~sql
SELECT
    SUM(CASE WHEN customer_id IS NULL THEN 1 ELSE 0 END)
        AS lines_without_customer,
    SUM(CASE WHEN sku_id IS NULL THEN 1 ELSE 0 END)
        AS lines_without_sku
FROM fact_order_line;
~~~

Kết quả ví dụ là **1 dòng không có customer_id** và **0 dòng thiếu sku_id**. Dòng không có khách cần được phân loại là **khách lẻ hợp lệ**; không mặc nhiên kết luận là lỗi. Nếu một nguồn yêu cầu mọi giao dịch phải có khách định danh, chính dữ liệu ấy sẽ bị đánh dấu không hợp lệ theo quy tắc khác.

### Bước 4 – Đếm và đo mức độ khớp

Truy vấn sau đếm theo **dòng hàng**, không phụ thuộc vào số dòng trùng ở bảng cha; vẫn phải kiểm tra tính duy nhất của khóa cha ở bước 1 để bảo vệ phép JOIN:

~~~sql
SELECT
    COUNT(*) AS total_lines,
    SUM(CASE WHEN f.customer_id IS NULL THEN 1 ELSE 0 END)
        AS optional_guest_lines,
    SUM(CASE
        WHEN f.customer_id IS NOT NULL
         AND NOT EXISTS (
             SELECT 1 FROM dim_customer AS c
             WHERE c.customer_id = f.customer_id
         )
        THEN 1 ELSE 0 END) AS orphan_customer_lines,
    SUM(CASE
        WHEN f.sku_id IS NOT NULL
         AND NOT EXISTS (
             SELECT 1 FROM dim_product AS p
             WHERE p.sku_id = f.sku_id
         )
        THEN 1 ELSE 0 END) AS orphan_product_lines,
    SUM(CASE WHEN f.sku_id IS NULL THEN 1 ELSE 0 END)
        AS missing_required_sku_lines
FROM fact_order_line AS f;
~~~

Kỳ vọng: **total_lines = 6**, **optional_guest_lines = 1**, **orphan_customer_lines = 1**, **orphan_product_lines = 1**, **missing_required_sku_lines = 0**.

Tùy mục đích, có thể định nghĩa:

**Tỷ lệ khớp khách trên dòng có mã khách = Số dòng có customer_id và tìm thấy khách / Số dòng có customer_id.**

Ở ví dụ: **4/5 = 80%**; tỷ lệ orphan tương ứng **1/5 = 20%**. Dòng khách lẻ hợp lệ không nằm trong mẫu số kiểm tra mã khách.

**Tỷ lệ khớp sản phẩm trên dòng có mã SKU = Số dòng có sku_id và tìm thấy sản phẩm / Số dòng có sku_id = 5/6 ≈ 83,33%.**

Nếu đánh giá **độ đầy đủ của trường bắt buộc**, mẫu số có thể là **toàn bộ dòng đủ điều kiện**; một mã SKU rỗng cũng phải tính là lỗi. Phải ghi rõ tên KPI chất lượng, phạm vi và mẫu số, không chỉ trình bày một tỷ lệ “match rate” chung.

### Bước 5 – Đối soát sau khi JOIN

Với các bảng chiều hiện hành có khóa cha duy nhất, thử:

~~~sql
SELECT
    COUNT(*) AS joined_lines,
    SUM(f.net_amount_vnd) AS joined_net_amount_vnd
FROM fact_order_line AS f
LEFT JOIN dim_customer AS c
    ON f.customer_id = c.customer_id
LEFT JOIN dim_product AS p
    ON f.sku_id = p.sku_id;
~~~

Kết quả kỳ vọng với dữ liệu chuẩn là **6 dòng và 1.120.000 VND**. Đây là **LEFT JOIN** nên giữ dòng fact khi không tìm thấy chiều. Tuy nhiên, nó **không bảo vệ khỏi nhân dòng do khóa chiều trùng**; việc kiểm tra khóa duy nhất ở bước 1 là bắt buộc.

## 6. Hai lỗi JOIN gây sai KPI dù công thức doanh thu đúng

### 6.1. INNER JOIN âm thầm loại giao dịch

Nếu dùng **INNER JOIN cả khách lẫn sản phẩm**, chỉ còn các dòng **L101, L102, L103**. Tổng doanh thu được tính:

**200.000 + 300.000 + 150.000 = 650.000 VND.**

So với tổng ban đầu **1.120.000 VND**, báo cáo mất **470.000 VND**, gồm:

- **250.000 VND** từ L104: khách C99 không có trong danh mục.
- **100.000 VND** từ L105: sản phẩm P99 không có trong danh mục.
- **120.000 VND** từ L106: khách lẻ hợp lệ không có mã khách.

Đây là lý do khi cần **bảo toàn tổng giá trị fact**, thường chọn LEFT JOIN từ fact sang bảng chiều có khóa duy nhất, đồng thời gắn cờ tình trạng khớp. Nếu báo cáo chỉ xét khách định danh thì việc loại khách lẻ có thể là chủ ý, nhưng phải nêu đúng **phạm vi KPI** và đối soát ảnh hưởng.

### 6.2. LEFT JOIN vẫn có thể nhân doanh thu

Giả sử vì lỗi nạp, **dim_product** có **hai bản ghi cùng sku_id = P02**. Trong fact, L102 có **300.000 VND** và L106 có **120.000 VND** liên quan P02. Sau LEFT JOIN sản phẩm, mỗi dòng này khớp hai lần.

Khi đó:

- Số dòng kết quả: **8**, thay vì 6.
- Tổng tiền kết quả: **1.540.000 VND**, tăng **420.000 VND** do P02 bị ghép thêm lần nữa.

Đừng dùng **SUM(DISTINCT net_amount_vnd)** để “chữa” vấn đề: hai giao dịch thật có thể có cùng số tiền và sẽ bị mất. Cách xử lý đúng là xác định **độ hạt/khóa chiều**, giải quyết bản ghi chiều trùng hoặc sử dụng phép ghép đã được thiết kế để tạo **đúng một** bản ghi chiều cho mỗi dòng fact.

### 6.3. Cẩn thận khi nối nhiều bảng một-nhiều

Giả sử đơn O100 có **2 dòng hàng** và **3 thanh toán một phần**. Nếu JOIN cả dòng hàng và thanh toán vào đơn chỉ theo **order_id**, kết quả có thể thành **2 × 3 = 6 dòng**. Tổng tiền hàng và tổng tiền thanh toán đều có nguy cơ bị nhân.

Nếu cần tổng theo đơn, hãy **tổng hợp dòng hàng theo order_id** và **tổng hợp thanh toán theo order_id** trước khi JOIN ở độ hạt một dòng/một đơn. Nếu cần phân tích giao dịch chi tiết, phải xác định rõ độ hạt của kết quả và tránh cộng lặp đại lượng nằm ở bảng cha.

## 7. Truy nguyên nguyên nhân của tham chiếu không hợp lệ

Một bản ghi mồ côi không nhất thiết do nhân viên nhập sai mã:

| Nguyên nhân | Dấu hiệu | Cách xác minh |
|---|---|---|
| **Bảng cha cập nhật chậm** | Khách/sản phẩm mới xuất hiện trong giao dịch trước khi đồng bộ danh mục. | So sánh thời điểm tạo ở nguồn, lịch nạp bảng chiều và fact. |
| **Mã bị biến đổi thiếu nhất quán** | **P001** ở fact, **001** ở danh mục; chữ hoa/thường, ký tự khoảng trắng khác nhau. | So sánh giá trị nguồn, quy tắc chuẩn hóa, kiểu dữ liệu và mã vùng. |
| **Sai phạm vi khóa** | Hai nguồn đều có mã khách **C01**, hoặc cùng SKU được dùng ở nhiều công ty. | Thử kiểm tra bằng khóa ghép có **source_system/company_id**. |
| **Xóa hoặc ngừng hiệu lực bảng cha** | Giao dịch lịch sử trỏ đến khách đã ngừng sử dụng hoặc sản phẩm ngừng bán. | Kiểm tra cơ chế xóa mềm, lưu lịch sử chiều và ngày hiệu lực. |
| **Giao dịch cập nhật/đến muộn** | Fact xuất hiện trước danh mục hoặc được nạp lại với mã thay đổi. | Soát event time, load time, version và khoảng dữ liệu đọc bù. |
| **Sai độ hạt / JOIN** | Dòng fact tăng sau JOIN, cùng một FK khớp nhiều dòng cha. | Kiểm tra uniqueness và loại quan hệ 1–n/n–n. |
| **Thiếu khóa thật** | Nguồn gửi NULL/giá trị mặc định không có ý nghĩa. | Xác nhận FK có bắt buộc hay cho phép tình huống khách lẻ. |

**Không tự động xóa những dòng không khớp**: hành động đó thường làm giảm doanh thu, số đơn hoặc số lượng tồn kho mà không giải thích được chênh lệch. Cần giữ khóa gốc, dữ liệu gốc và phân loại nguyên nhân.

## 8. Quy trình xử lý ngoại lệ có kiểm soát

Một quy trình làm sạch nên tách **phát hiện**, **phân loại**, **khắc phục** và **công bố**:

~~~mermaid
flowchart TD
    A[Fact và bảng chiều đã nạp] --> B[Kiểm tra khóa cha và độ hạt]
    B --> C{Khóa cha duy nhất?}
    C -- Không --> D[Cách ly lỗi bảng chiều, sửa khóa hoặc phiên bản]
    C -- Có --> E[Kiểm tra NULL, FK không tồn tại và hiệu lực]
    E --> F{Tham chiếu hợp lệ theo quy tắc?}
    F -- Có --> G[Đối soát số dòng và tổng KPI]
    F -- Không --> H[Phân loại ngoại lệ và gán đơn vị xử lý]
    H --> I[Khắc phục hoặc áp dụng chính sách unknown]
    I --> G
    G --> J{Đạt ngưỡng và đối soát?}
    J -- Không --> K[Cảnh báo, chưa công bố thay đổi]
    J -- Có --> L[Công bố dataset cho BI]
~~~

### 8.1. Các cách xử lý thường dùng

| Trường hợp | Hướng xử lý phù hợp | Điều không nên làm |
|---|---|---|
| Bảng cha chưa được nạp nhưng có dữ liệu nguồn đáng tin | Nạp/bổ sung bảng cha rồi chạy lại kiểm tra. | Xóa dòng fact để hết báo lỗi. |
| Mã nguồn có khác biệt định dạng được xác nhận | Chuẩn hóa cùng quy tắc ở cả hai phía và giữ bản gốc để truy vết. | Tự bỏ số 0 đầu nếu chúng có ý nghĩa trong mã. |
| Mã khách để trống hợp lệ | Giữ fact; gắn nhóm **Khách lẻ/không định danh** trong phân tích khi cần. | Đánh đồng NULL hợp lệ với mã khách không tồn tại. |
| Mã FK không hợp lệ và chưa xác định nguyên nhân | Gắn cờ, cách ly luồng xuất bản nhạy cảm; chuyển chủ nguồn xác minh. | Gán bừa sang một khách hoặc sản phẩm có thật. |
| Khách/sản phẩm đã ngừng hiệu lực nhưng có giao dịch cũ | Giữ danh mục lịch sử hoặc phép nối theo ngày hiệu lực. | Xóa bản ghi lịch sử khiến toàn bộ đơn cũ thành orphan. |
| Cần báo cáo tạm thời khi thiếu chiều | Dùng **unknown member** có quản lý, ghi số lượng/tổng tiền chưa phân loại và quy trình sửa lại. | Dùng “Unknown” để che tỷ lệ lỗi mà không theo dõi. |
| Một mã cha xuất hiện nhiều lần trái quy tắc | Sửa dữ liệu nguồn hoặc chọn bản hiện hành theo quy tắc duy nhất được xác nhận. | Chọn ngẫu nhiên bản ghi đầu tiên bằng DISTINCT. |

**Unknown member** là một bản ghi kỹ thuật có khóa riêng, chẳng hạn **customer_sk = 0** với nhãn “Chưa xác định”, giúp giữ các giá trị fact trong tổng. Cần phân biệt ít nhất ba trạng thái: **không áp dụng hợp lệ**, **thiếu dữ liệu cần bổ sung**, **mã không hợp lệ**. Không nên gộp hết thành một loại nếu dẫn tới hiểu sai chất lượng dữ liệu hoặc KPI.

### 8.2. Lưu danh sách lỗi để sửa tận gốc

Một bảng ngoại lệ có thể chứa:

| Trường | Mục đích |
|---|---|
| **check_id, run_id, checked_at** | Biết quy tắc nào và đợt nạp nào phát hiện lỗi. |
| **source_system, dataset, line_id** | Truy được về dòng nguồn và phạm vi. |
| **fk_column, fk_value, expected_parent** | Chỉ rõ khóa nào không giải quyết được. |
| **error_type** | Phân biệt **MISSING_REQUIRED**, **ORPHAN**, **DUPLICATE_PARENT**, **TEMPORAL_MISMATCH**. |
| **amount_affected_vnd** | Ước lượng tác động tiền với cách quy đổi đã thống nhất, nếu phù hợp. |
| **owner, severity, status, resolution** | Phân công, ưu tiên, cập nhật kết quả xử lý và quyết định công bố. |

Ghi nhật ký và số tổng hợp lỗi theo chính sách phân quyền; không đưa thông tin cá nhân nhạy cảm hoặc bí mật kết nối vào bảng cảnh báo.

## 9. Kiểm tra tham chiếu theo thời gian trong mô hình chiều lịch sử

Với chiều **Slowly Changing Dimension Type 2 (SCD Type 2)**, cùng một **khóa nghiệp vụ** có thể xuất hiện nhiều lần với các phiên bản hợp lệ trong những khoảng thời gian khác nhau. Ví dụ SKU P01 trước ngày 01/11 thuộc nhóm “Hàng gia dụng”, từ 01/11 thuộc nhóm “Thiết bị nhà bếp”.

Trong trường hợp đó:

- **sku_id** không còn duy nhất trong bảng lịch sử nên không được JOIN chỉ theo **sku_id** rồi SUM doanh thu.
- Mỗi phiên bản có **surrogate key** riêng và khoảng hiệu lực như **valid_from**, **valid_to**.
- Tại **thời điểm giao dịch**, phải xác định được **đúng một phiên bản** của SKU, hoặc fact lưu **product_sk** trỏ đến phiên bản đã chọn.
- Cần kiểm tra không có **hai khoảng hiệu lực chồng lấn** cho cùng mã và không có **khoảng trống ngoài chính sách**.

Ví dụ truy vấn tìm phiên bản sản phẩm tại thời điểm giao dịch:

~~~sql
SELECT
    f.line_id,
    f.sku_id,
    f.completed_at,
    p.product_sk,
    p.product_group
FROM fact_order_line AS f
LEFT JOIN dim_product_history AS p
    ON p.sku_id = f.sku_id
   AND f.completed_at >= p.valid_from
   AND (
       f.completed_at < p.valid_to
       OR p.valid_to IS NULL
   );
~~~

Đây là ví dụ **join theo khoảng hiệu lực nửa mở [valid_from, valid_to)**; **valid_to = NULL** biểu thị chưa có ngày kết thúc. Sau JOIN phải kiểm tra mỗi **line_id** khớp **đúng một** phiên bản theo quy tắc dữ liệu: **0** là thiếu lịch sử hợp lệ; **nhiều hơn 1** là vùng hiệu lực chồng lấn hoặc khóa chưa đầy đủ. Nếu sản phẩm tại giao dịch không bắt buộc có lịch sử hoặc có ngoại lệ được duyệt, ghi rõ tiêu chí áp dụng.

**Lưu ý:** Ngày cần dùng là ngày có ý nghĩa theo nghiệp vụ đang phân tích (ngày hoàn tất, ngày bán hay ngày đặt). Đừng ghép lịch sử theo ngày nạp chỉ vì đó là thời gian sẵn có. Trong bài SQL ở mục 5, **dim_product** được giả định là bảng hiện hành có một dòng/SKU; không áp dụng nguyên xi truy vấn đó cho bảng SCD Type 2.

## 10. Đưa kiểm tra tham chiếu vào pipeline và dashboard

### 10.1. Vị trí kiểm tra trong luồng dữ liệu

1. **Khi nhận nguồn:** xác minh các cột khóa, kiểu dữ liệu và phạm vi nguồn; không ép kiểu khiến mất số 0 đầu hoặc mã hóa định danh.
2. **Sau chuẩn hóa và trước JOIN:** kiểm tra khóa cha duy nhất, khóa con hợp lệ, bộ quy tắc khử trùng và phiên bản.
3. **Sau JOIN/biến đổi:** đối chiếu số dòng theo độ hạt và các tổng cộng được như doanh thu, số lượng; kiểm tra số chiều được giải quyết.
4. **Trước công bố:** so sánh KPI với nguồn theo cùng định nghĩa và kỳ; chặn hoặc gắn cảnh báo dữ liệu nếu chưa đạt ngưỡng phê duyệt.
5. **Sau công bố:** giám sát xu hướng tỷ lệ lỗi, tính kịp thời, lần kiểm tra gần nhất và tác động khi dữ liệu bị sửa hồi tố.

**Các lần nạp lại phải ổn định:** cùng dữ liệu đầu vào không tạo thêm bản ghi chiều trùng hoặc ghi nhận lặp ngoại lệ. Nếu danh mục được bổ sung sau đó, nên có bước đối chiếu lại và phân loại lại các dòng “chưa xác định”.

### 10.2. Ngưỡng chất lượng phải gắn với nghiệp vụ

Ví dụ quy ước giả định:

| Kiểm tra | Ngưỡng minh họa | Hành động khi không đạt |
|---|---|---|
| Khóa khách trong bảng chiều hiện hành | 0 mã trùng/NULL | Chặn JOIN và yêu cầu sửa chiều. |
| Khóa sản phẩm trong dòng bán | 100% có giá trị, khớp danh mục theo quy tắc | Đưa ngoại lệ để xử lý; tạm dừng KPI phân tích theo sản phẩm nếu vượt ngưỡng. |
| Khách lẻ hợp lệ | Có thể NULL theo quy tắc được phê duyệt | Giữ số bán và gắn nhãn nhóm, không coi là orphan. |
| Số dòng sau JOIN ở quan hệ nhiều–1 | Bằng số dòng fact đủ điều kiện | Chặn công bố nếu tăng/giảm ngoài dự kiến. |
| Tổng doanh thu trước/sau JOIN làm giàu chiều | Chênh lệch 0 VND, khi không có biến đổi số tiền | Kiểm tra mất dòng hoặc nhân dòng. |

Các ngưỡng là **minh họa**, không phải chuẩn bắt buộc. Bộ phận sở hữu KPI và nguồn dữ liệu phải xác nhận ngưỡng, cách tính và quy trình xử lý. Một báo cáo có thể bảo toàn doanh thu tổng bằng cách hiển thị nhóm “Chưa xác định”, nhưng phải nói rõ **doanh thu chưa gán được khách/sản phẩm** là bao nhiêu.

### 10.3. Lưu ý theo công cụ BI

- **Excel / Power Query:** sau Merge Queries, kiểm tra số dòng trước/sau Expand; xem dòng không khớp qua **Left Anti Join**; tránh mở rộng một bảng tra cứu có khóa trùng.
- **Power BI:** mô hình thường kỳ vọng bảng chiều ở phía **one** của quan hệ nhiều–một. Kiểm tra tính duy nhất ở phía one, giá trị blank/unknown và tỷ lệ khớp; tạo measure cảnh báo số fact không có chiều. Không xem khai báo relationship là phép bảo đảm tính đúng đắn của dữ liệu nguồn.
- **Tableau:** xác định rõ grain và loại quan hệ hoặc phép join vật lý; kiểm tra số bản ghi/kết quả tổng hợp, đặc biệt khi thêm chiều từ nguồn khác.
- **Looker:** định nghĩa đúng join keys và quan hệ cardinality trong mô hình; kiểm tra các aggregate và cảnh báo khi dimension bị trùng khóa. Các cơ chế hỗ trợ tổng hợp không thay thế kiểm thử chất lượng nguồn.

Trong mọi công cụ, một bảng điều khiển **“Tỷ lệ gắn mã sản phẩm hợp lệ theo ngày nạp”** hoặc **“Doanh thu chưa phân loại theo khách hàng”** sẽ giúp nhóm BI phát hiện vấn đề trước khi người dùng ra quyết định.

## 11. Bài thực hành: tìm lỗi và bảo toàn doanh thu

Giả sử bảng **sales_line** có một dòng/một mặt hàng; số tiền là **nghìn VND**, chưa có khoản giảm trừ bổ sung. **customer_id** được phép NULL cho khách lẻ, còn **sku_id** là bắt buộc.

| line_id | order_id | customer_id | sku_id | amount_thousand_vnd |
|---|---|---|---|---:|
| A1 | A | C01 | P01 | 100 |
| A2 | A | C01 | P02 | 150 |
| B1 | B | C02 | P02 | 200 |
| C1 | C | C77 | P01 | 120 |
| D1 | D | NULL | P88 | 80 |

Danh mục **customer** có **C01, C02**; danh mục **product** có **P01, P02**. Các bảng chiều lúc đầu không trùng khóa.

**Yêu cầu:**

1. Xác định dòng mồ côi theo khách, dòng mồ côi theo sản phẩm và dòng có khách lẻ NULL hợp lệ. Có bao nhiêu **dòng hàng** và **đơn hàng phân biệt**?
2. Tính **tỷ lệ khớp khách** trên các dòng có customer_id và **tỷ lệ khớp sản phẩm** trên toàn bộ dòng có sku_id. Nêu rõ mẫu số.
3. Nếu dùng INNER JOIN cả hai bảng chiều, còn bao nhiêu dòng, bao nhiêu nghìn VND và chênh lệch bao nhiêu so với tổng gốc?
4. Nếu vô tình thêm một dòng **P02 thứ hai** vào bảng product, chỉ LEFT JOIN product theo sku_id rồi SUM số tiền thì được kết quả nào? Vì sao?
5. Đề xuất cách giữ được tổng doanh thu nhưng vẫn đánh dấu những dòng có tham chiếu cần xử lý.

### Đáp án tự đối chiếu

1. Có **5 dòng hàng**, **4 đơn phân biệt** (A, B, C, D). **C1/C77** là orphan khách; **D1/P88** là orphan sản phẩm; **D1/customer_id NULL** là khách lẻ hợp lệ, không phải orphan khách.
2. Khách: **3/4 = 75%** (A1, A2, B1 khớp trong 4 dòng có mã khách); sản phẩm: **4/5 = 80%** (chỉ D1 không khớp sản phẩm).
3. INNER JOIN hai chiều chỉ giữ **A1, A2, B1**: **3 dòng, 450 nghìn VND**. Tổng gốc là **100 + 150 + 200 + 120 + 80 = 650 nghìn VND**, nên thiếu **200 nghìn VND**.
4. P02 xuất hiện ở **A2 (150)** và **B1 (200)**; khi product có P02 trùng, JOIN sinh thêm hai dòng và thêm **350 nghìn VND**. Số dòng từ 5 thành **7**; tổng mới **1.000 nghìn VND**.
5. Dùng LEFT JOIN từ bảng giao dịch sang bảng chiều **đã bảo đảm khóa duy nhất**; gắn nhãn khách lẻ, orphan khách và orphan sản phẩm riêng; giữ tổng tiền theo fact, lập danh sách lỗi để owner xác minh và chặn những KPI phân tích không đủ chất lượng.

**Thử thêm:** nếu người quản lý hỏi “tỷ lệ đơn có khách hợp lệ” thay vì “tỷ lệ dòng hàng có khách hợp lệ”, mẫu số và tử số sẽ đổi. Đơn A có hai dòng cùng khách; vì thế **không được dùng 3/4 ở câu 2 như tỷ lệ đơn** mà không tính lại trên **order_id phân biệt**.

## 12. Checklist trước khi sử dụng dữ liệu đã JOIN trong báo cáo

- [ ] Xác định rõ **bảng cha, bảng con, grain và khóa** của từng quan hệ.
- [ ] Kiểm tra **khóa bảng cha duy nhất và không NULL** tại đúng phạm vi định danh.
- [ ] Phân biệt **FK NULL bắt buộc**, **FK NULL hợp lệ** và **FK có giá trị nhưng không có cha**.
- [ ] Kiểm tra **tham chiếu theo ngày hiệu lực** nếu có SCD Type 2 hoặc danh mục đã ngừng sử dụng.
- [ ] Dùng truy vấn chống khớp như **NOT EXISTS/anti join** để lấy danh sách orphan.
- [ ] Định nghĩa **tỷ lệ khớp và mẫu số** theo dòng, đơn hay đối tượng duy nhất; không nhập nhằng.
- [ ] Đối chiếu **số dòng và số tiền trước/sau JOIN**, tìm cả hiện tượng **mất dòng** lẫn **nhân dòng**.
- [ ] Giữ dữ liệu và khóa nguồn đủ để truy vết, phân loại lỗi, gán owner và xử lý ngoại lệ.
- [ ] Thống nhất ngưỡng chất lượng, quyết định công bố và cảnh báo trên báo cáo.
- [ ] Kiểm tra lại sau khi nạp lại, bổ sung bảng chiều hoặc cập nhật lịch sử để bảo đảm lỗi không tái phát.

Một phép JOIN chạy thành công về kỹ thuật chưa có nghĩa là dữ liệu **đủ tin cậy để ra quyết định**. Kiểm tra toàn vẹn tham chiếu giúp giữ đúng số lượng giao dịch, tránh thổi phồng doanh thu và bảo đảm mọi chỉ số theo khách hàng, sản phẩm hoặc thời gian đều có thể giải thích và truy vết về nguồn.
