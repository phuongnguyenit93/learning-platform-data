# Xử lý thay đổi thuộc tính theo thời gian bằng SCD

Trong **Business Intelligence (BI)**, một sản phẩm có thể đổi nhóm hàng, một cửa hàng có thể chuyển vùng quản lý, một khách hàng có thể đổi phân khúc và một nhân viên có thể đổi phòng ban. Giao dịch đã phát sinh trong quá khứ vẫn giữ nguyên, nhưng **thuộc tính dùng để nhóm và lọc giao dịch** có thể đã khác ở thời điểm người dùng mở báo cáo.

Nếu mô hình dữ liệu chỉ lưu giá trị hiện tại của các thuộc tính đó, một dashboard doanh thu có thể **tự thay đổi cơ cấu theo nhóm hàng của tháng trước** dù không phát sinh giao dịch mới. Ngược lại, lưu mọi thay đổi thành bản ghi mới mà không quản lý khóa và khoảng hiệu lực có thể khiến JOIN nhân doanh thu.

**Slowly Changing Dimension (SCD)** là tập hợp kỹ thuật quản lý thay đổi thuộc tính của **bảng chiều (dimension)** theo thời gian trong mô hình dữ liệu phân tích. Tên gọi “slowly” là lịch sử của thuật ngữ; kỹ thuật vẫn có thể áp dụng với thuộc tính thay đổi thường xuyên nếu thiết kế và chi phí phù hợp.

Bài học tập trung vào cách **chọn loại SCD theo nhu cầu nghiệp vụ, thiết kế khóa và lịch sử, gắn giao dịch với đúng phiên bản dimension, xử lý dữ liệu đến muộn và kiểm tra chất lượng** khi tạo báo cáo bằng Excel, Power BI, Tableau hoặc Looker.

## 1. Vấn đề SCD giải quyết trong báo cáo BI

Giả sử ngày **05/11/2026**, sản phẩm **SP01 — Bình nước** thuộc nhóm **Phụ kiện**. Từ **01/12/2026**, bộ phận sản phẩm đổi SP01 sang nhóm **Gia dụng**.

Hai câu hỏi nghe gần giống nhưng cho kết quả khác nhau:

1. **Doanh thu tháng 11 theo nhóm hàng tại thời điểm bán là bao nhiêu?** Giao dịch ngày 05/11 của SP01 phải nằm trong **Phụ kiện**.
2. **Nếu phân loại toàn bộ lịch sử theo nhóm hàng hiện nay, doanh thu thuộc các nhóm nào?** Cũng giao dịch đó có thể được xếp vào **Gia dụng**.

Cả hai cách đều có thể hợp lý. **SCD không tự quyết định cách diễn giải nghiệp vụ**; chủ KPI phải xác nhận cách nào là chính thức, có cần xem cả hai góc nhìn không và thay đổi áp dụng từ ngày nào.

### Thay đổi thuộc tính khác với phát sinh giao dịch

Một **fact bán hàng** thường lưu sự kiện bán, số lượng, giá thực bán, chiết khấu, mã đơn và thời điểm bán. Một **dimension sản phẩm** cung cấp tên, ngành hàng, thương hiệu, trạng thái hoặc nhóm báo cáo. Khi danh mục đổi nhóm, **không nên sửa số tiền giao dịch lịch sử** chỉ để làm cho báo cáo theo nhóm nhìn có vẻ nhất quán.

Với BI, cần phân biệt:

- **Thay đổi thuộc tính dimension:** SP01 chuyển từ Phụ kiện sang Gia dụng.
- **Sửa lỗi dữ liệu:** tên sản phẩm bị gõ sai và cần sửa chính tả.
- **Thay đổi giao dịch:** hoàn tiền, hủy, điều chỉnh đơn giá, hoặc giao dịch đến muộn. Đây là thay đổi ở **fact/quy tắc nghiệp vụ**, không tự động giải quyết bằng SCD.
- **Thay đổi định nghĩa KPI:** doanh thu trước đây tính cả phí giao hàng nhưng nay tách phí; đây là vấn đề **semantic/metric version**, không chỉ là SCD của sản phẩm.

## 2. Những khái niệm phải chốt trước khi chọn SCD

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Business key (khóa nghiệp vụ)** | Định danh ổn định của một thực thể trong phạm vi nguồn đã thống nhất | source_system = CATALOG, product_id = SP01 |
| **Surrogate key (khóa thay thế)** | Khóa riêng cho **một dòng phiên bản** dimension | product_sk = 101 hoặc 205 |
| **Thuộc tính theo dõi lịch sử** | Trường được chọn để tạo phiên bản khi thay đổi | category_name |
| **Thuộc tính sửa đè** | Trường được sửa trên dòng hiện có theo chính sách | spelling_corrected_name |
| **Valid/effective time** | Khoảng thời gian thuộc tính thực sự có hiệu lực trong nghiệp vụ | Từ 01/12/2026 |
| **Load/recorded time** | Thời điểm hệ thống BI biết hoặc ghi nhận thay đổi | 03/12/2026 lúc 09:00 |
| **Grain dimension** | Một dòng dimension đại diện cho gì | Một phiên bản sản phẩm trong một khoảng hiệu lực |
| **Grain fact** | Một dòng sự kiện đại diện cho gì | Một dòng sản phẩm trong một đơn bán |
| **Current row** | Phiên bản được coi là hiện hành theo quy tắc đã định | Dòng valid_to = NULL, is_current = true |

**Business key và surrogate key không thể thay thế nhau.** SP01 đại diện cho cùng một sản phẩm qua các giai đoạn; product_sk 101 và 205 đại diện cho **hai phiên bản thuộc tính** khác nhau của SP01.

Nếu mã SP01 có thể được tái sử dụng cho sản phẩm mới hoặc trùng giữa các hệ thống, khóa nghiệp vụ phải có thêm **source_system**, mã tổ chức hoặc một mã chuẩn đủ ổn định. Không suy rằng tên SP01 là duy nhất toàn doanh nghiệp khi chưa kiểm tra.

### Quy tắc khoảng hiệu lực

Một cách mô hình hóa rõ ràng là khoảng nửa mở:

**[valid_from, valid_to)** — bao gồm thời điểm đầu, không bao gồm thời điểm cuối.

Nếu nhóm hàng mới có hiệu lực từ 01/12/2026:

- Phiên bản cũ: từ 01/01/2026 **đến trước** 01/12/2026.
- Phiên bản mới: từ 01/12/2026 và chưa có mốc kết thúc.

Với các mốc tính theo ngày kinh doanh, có thể dùng cột DATE. Nếu thuộc tính đổi **giữa ngày**, phải dùng timestamp theo cùng chuẩn múi giờ. Trong môi trường có nhiều múi giờ, nên lưu thời điểm ở UTC hoặc định dạng có offset, sau đó chuyển về ngày nghiệp vụ bằng quy tắc đã duyệt.

## 3. Các loại SCD và cách lựa chọn

| Kỹ thuật | Cách xử lý thay đổi | Có lịch sử không? | Khi nào thường phù hợp |
|---|---|---|---|
| **SCD Type 0** | Giữ giá trị ban đầu, không sửa thuộc tính đã chốt | Lưu giá trị gốc bất biến | Ngày sinh, ngày đăng ký gốc hoặc thông tin phải cố định theo định nghĩa |
| **SCD Type 1** | Ghi đè giá trị cũ bằng giá trị mới | Không lưu lịch sử của thuộc tính này trong dimension | Sửa chính tả hoặc thuộc tính chỉ cần hiện tại |
| **SCD Type 2** | Đóng phiên bản cũ, thêm dòng phiên bản mới | Lưu các khoảng hiệu lực | Nhóm hàng, vùng cửa hàng, phân khúc cần đối chiếu theo thời điểm |
| **SCD Type 3** | Thêm cột giữ một hoặc vài giá trị trước đó | Chỉ giữ lịch sử giới hạn | So sánh nhóm hiện tại với nhóm trước lần chuyển gần nhất |
| **SCD Type 4** | Bảng hiện tại riêng và bảng lịch sử riêng | Có nếu quy trình lưu lịch sử đầy đủ | Cần truy cập nhanh dữ liệu hiện hành và quản lý lịch sử ở bảng tách biệt |
| **Kỹ thuật kết hợp** | Áp dụng nhiều kiểu tùy trường hoặc nhiều góc nhìn | Theo thiết kế | Ví dụ tên sửa đè Type 1, nhóm hàng theo Type 2 |

**Type 2** là kỹ thuật chính của bài vì cho phép truy vấn theo thuộc tính có hiệu lực tại thời điểm giao dịch. Type 3 không thay thế Type 2 khi doanh nghiệp cần truy xuất tùy ý nhiều lần thay đổi trong nhiều năm. Type 4 hay các biến thể kết hợp (đôi khi gọi Type 6) cần tài liệu khóa, nguồn lịch sử và ngữ nghĩa riêng, không nên áp dụng chỉ vì muốn dùng nhiều thuật ngữ.

### Quyết định theo từng thuộc tính, không nhất thiết theo toàn bảng

Một bảng dim_product có thể quy định:

- **product_id:** business key, không đổi trong vòng đời của thực thể; nếu nguồn đổi mã, cần chính sách ánh xạ.
- **product_name:** sửa đè theo **Type 1** nếu chỉ là sửa lỗi chính tả và các bên thống nhất không cần xem tên cũ.
- **category_name:** theo **Type 2** nếu cần phân nhóm doanh thu đúng ở ngày bán.
- **original_launch_date:** giữ nguyên theo **Type 0**, trừ khi đây là bản sửa dữ liệu được cho phép.
- **current_category_name:** thuộc tính dẫn xuất theo định nghĩa “hiện hành” nếu doanh nghiệp muốn hỗ trợ cả góc nhìn lịch sử và hiện hành.

Nếu một trường thay đổi vì **sửa sai dữ liệu lịch sử**, không nên mặc định rằng mọi sửa lỗi đều tạo phiên bản Type 2. Phải phân biệt “sự kiện đổi thuộc tính thật” với “sửa thông tin từng ghi sai”.

## 4. Tình huống minh họa và số liệu đầu vào

Doanh nghiệp bán lẻ theo dõi **giá trị bán sau chiết khấu theo ngày và nhóm hàng**, chưa tính thuế, phí vận chuyển hoặc hoàn trả. Mọi số tiền trong ví dụ dùng **VND**; ngày nghiệp vụ theo **Asia/Ho_Chi_Minh**.

### 4.1. Danh mục sản phẩm và lịch sử

Danh mục có hai sản phẩm:

- **SP01 — Bình nước:** từ 01/01/2026 đến hết 30/11/2026 thuộc **Phụ kiện**; từ **01/12/2026** thuộc **Gia dụng**.
- **SP02 — Áo khoác:** thuộc **Thời trang** trong toàn bộ khoảng minh họa.

Giả định lịch sử từ 01/01/2026 đã được **nguồn danh mục xác nhận**. Nếu không có dữ liệu chứng minh mốc bắt đầu hoặc thời điểm đổi nhóm, đội BI không được tự tạo lịch sử chính xác từ bản danh mục hiện tại.

### 4.2. Các dòng bán đã thanh toán

| Dòng bán | Ngày và giờ bán (VN) | Sản phẩm | Số lượng | Đơn giá (VND) | Chiết khấu (VND) | Giá trị bán (VND) |
|---|---|---|---:|---:|---:|---:|
| B1001-1 | 05/11/2026 10:00 | SP01 | 2 | 150.000 | 20.000 | 280.000 |
| B1002-1 | 05/11/2026 15:30 | SP02 | 1 | 400.000 | 0 | 400.000 |
| B1003-1 | 03/12/2026 09:00 | SP01 | 1 | 170.000 | 10.000 | 160.000 |
| **Tổng** | | | **4** | | | **840.000** |

Giá trị bán dòng = **số lượng × đơn giá thực tế trên giao dịch − chiết khấu dòng**.

- B1001-1: 2 × 150.000 − 20.000 = **280.000 VND**.
- B1002-1: 1 × 400.000 = **400.000 VND**.
- B1003-1: 1 × 170.000 − 10.000 = **160.000 VND**.
- Tổng = **280.000 + 400.000 + 160.000 = 840.000 VND**.

**Giá thực bán luôn lấy từ fact giao dịch.** Giá niêm yết hiện tại, ngay cả khi xuất hiện trong dimension, không được dùng để tái tính doanh thu đã ghi nhận. Thay đổi giá của sản phẩm là một nghiệp vụ khác với thay đổi nhóm hàng trong ví dụ này.

## 5. SCD Type 1: ghi đè thuộc tính và tác động

Giả sử danh mục chỉ lưu một dòng cho mỗi sản phẩm và khi SP01 chuyển nhóm, hệ thống cập nhật:

| product_id | product_name | category_name |
|---|---|---|
| SP01 | Bình nước | Gia dụng |
| SP02 | Áo khoác | Thời trang |

Báo cáo JOIN mọi dòng bán với danh mục **hiện tại** sẽ cho:

| Nhóm hàng hiện tại | Giá trị bán lịch sử gộp (VND) |
|---|---:|
| Gia dụng | 440.000 |
| Thời trang | 400.000 |
| **Tổng** | **840.000** |

B1001-1 của tháng 11 bị chuyển từ Phụ kiện sang Gia dụng khi danh mục đổi nhóm. Tổng doanh thu vẫn **840.000 VND**, nhưng **cơ cấu theo nhóm** đã thay đổi.

**Type 1 phù hợp nếu mục tiêu rõ ràng là phân tích lại toàn bộ lịch sử theo phân loại mới nhất**, hoặc khi sửa lỗi như “Áo khoac” thành “Áo khoác” không cần giữ tên sai cũ.

**Type 1 không phù hợp nếu báo cáo tháng 11 cần giữ nhóm hàng tại thời điểm bán.** Khi dùng Type 1, khả năng tái dựng nhóm cũ chỉ còn nếu nguồn hoặc một kho lịch sử độc lập vẫn giữ thay đổi trước đây.

## 6. SCD Type 2: giữ các phiên bản theo thời gian

Thay vì ghi đè category_name, mô hình tạo **một dòng mới** khi nhóm sản phẩm đổi. Mỗi phiên bản có surrogate key và thời gian hiệu lực riêng.

### 6.1. Bảng dim_product Type 2 minh họa

| product_sk | product_id | product_name | category_name | valid_from_date | valid_to_date | is_current |
|---:|---|---|---|---|---|---|
| 101 | SP01 | Bình nước | Phụ kiện | 01/01/2026 | 01/12/2026 | false |
| 205 | SP01 | Bình nước | Gia dụng | 01/12/2026 | NULL | true |
| 301 | SP02 | Áo khoác | Thời trang | 01/01/2026 | NULL | true |

**Chú ý:** valid_to_date = 01/12/2026 của bản cũ là **mốc loại trừ**. Ngày 30/11 vẫn dùng product_sk 101; ngày 01/12 dùng product_sk 205.

Trong thiết kế này, grain của dim_product là **một phiên bản thuộc tính của một sản phẩm trong một khoảng hiệu lực**. Do SP01 có hai phiên bản, không được giả định product_id là khóa duy nhất trên toàn bảng. product_sk mới là khóa của từng dòng.

Nên có thêm metadata khi vận hành thật:

| Trường bổ sung | Mục đích |
|---|---|
| source_system | Giới hạn phạm vi của business key khi gộp nhiều nguồn |
| effective_changed_at | Thời điểm thuộc tính thực sự đổi theo nguồn nếu có timestamp |
| source_updated_at | Thời điểm nguồn ghi nhận/sửa bản ghi |
| detected_at / ingested_at | Thời điểm hệ thống dữ liệu phát hiện/nhận thay đổi |
| change_reason | Phân loại lại, sáp nhập nhóm hoặc sửa lỗi |
| source_version / batch_id | Phục vụ truy vết và chạy lại |
| approved_by / approved_at | Bằng chứng phê duyệt nghiệp vụ khi bắt buộc |

**is_current chỉ là thuộc tính thuận tiện.** Cột này phải nhất quán với khoảng hiệu lực, nhưng không đủ để làm phép JOIN lịch sử. Với bảng có thể chứa phiên bản hiệu lực trong tương lai, cần phân biệt “phiên bản cuối cùng trong dữ liệu đã nạp” với “phiên bản có hiệu lực tại thời điểm hiện tại”.

### 6.2. Gắn fact vào đúng phiên bản dimension

Với ba dòng bán ở mục 4, ánh xạ tại thời điểm bán:

| Dòng bán | product_id nguồn | Ngày bán | product_sk sau ánh xạ | Nhóm tại thời điểm bán | Giá trị (VND) |
|---|---|---|---:|---|---:|
| B1001-1 | SP01 | 05/11/2026 | 101 | Phụ kiện | 280.000 |
| B1002-1 | SP02 | 05/11/2026 | 301 | Thời trang | 400.000 |
| B1003-1 | SP01 | 03/12/2026 | 205 | Gia dụng | 160.000 |

Bảng fact_sales_line lưu product_sk **101, 301, 205** sau khi ánh xạ. Khi đọc fact theo product_sk, việc danh mục SP01 đã có phiên bản mới **không tự đổi** nhóm của giao dịch tháng 11.

Kết quả báo cáo theo nhóm **tại thời điểm bán**:

| Kỳ | Nhóm hàng | Giá trị bán sau chiết khấu (VND) |
|---|---|---:|
| 11/2026 | Phụ kiện | 280.000 |
| 11/2026 | Thời trang | 400.000 |
| 12/2026 | Gia dụng | 160.000 |
| **Tổng** | **Mọi nhóm** | **840.000** |

Tổng tháng 11 = **680.000 VND**, tháng 12 = **160.000 VND**. Cả Type 1 và Type 2 đều có thể giữ tổng 840.000 VND; khác biệt nằm ở **cách phân loại lịch sử**.

### 6.3. JOIN để tìm đúng phiên bản

Giả sử bảng **stg_sales_line** có business_date là DATE theo giờ Việt Nam và bảng dim_product có valid_from_date/valid_to_date theo **cùng ngày nghiệp vụ**:

~~~sql
SELECT
    f.line_id,
    f.business_date,
    f.product_id,
    d.product_sk,
    d.category_name,
    f.sale_value_vnd
FROM stg_sales_line AS f
LEFT JOIN dim_product AS d
  ON f.product_id = d.product_id
 AND f.business_date >= d.valid_from_date
 AND (f.business_date < d.valid_to_date OR d.valid_to_date IS NULL);
~~~

Điều kiện **business_date nằm trong khoảng hiệu lực** là bắt buộc cho báo cáo lịch sử. Nếu dữ liệu gộp từ nhiều hệ thống có thể trùng mã, thêm **source_system** hoặc ánh xạ đến mã chuẩn vào điều kiện liên kết.

Ví dụ SQL này dùng **DATE** để giữ tập minh họa đơn giản. Trong hệ thống có thay đổi thuộc tính lúc 14:00, cần chuyển sang **timestamp có quy ước múi giờ** và dùng thời điểm sự kiện thực tế. Không chuyển đổi thời gian theo vùng của máy chủ một cách ngầm định.

**Không chọn bừa một dòng khi JOIN trả về hai phiên bản.** Việc chồng lấn khoảng hiệu lực có thể làm số tiền bị nhân. Cần kiểm tra cardinality **mỗi dòng fact khớp đúng một dòng dimension** trước khi lưu product_sk hoặc phát hành dữ liệu.

### 6.4. Truy vấn trên fact đã gắn surrogate key

Sau khi fact được kiểm tra và lưu product_sk:

~~~sql
SELECT
    EXTRACT(YEAR FROM f.business_date) AS nam,
    EXTRACT(MONTH FROM f.business_date) AS thang,
    p.category_name AS nhom_hang,
    SUM(f.sale_value_vnd) AS gia_tri_ban_vnd
FROM fact_sales_line AS f
JOIN dim_product AS p
  ON f.product_sk = p.product_sk
GROUP BY
    EXTRACT(YEAR FROM f.business_date),
    EXTRACT(MONTH FROM f.business_date),
    p.category_name
ORDER BY nam, thang, nhom_hang;
~~~

Fact được liên kết theo **product_sk**, vốn là khóa duy nhất của một phiên bản. Các hàm ngày có thể khác giữa hệ quản trị SQL; công cụ BI có thể thay bằng dim_date và measure tương ứng. Điều kiện lọc các giao dịch hợp lệ và công thức sale_value_vnd được giả định đã xử lý ở lớp dữ liệu trước đó.

## 7. Quy trình tải dữ liệu SCD Type 2

Một pipeline thường nhận các bản thay đổi danh mục rồi cập nhật dim_product theo **khóa nghiệp vụ và thời điểm hiệu lực**. Quy trình nên mô tả rõ để có thể chạy lại mà không tạo bản sao.

### Bước 1 — Chuẩn hóa và xác minh nguồn thay đổi

Lưu thông tin nguồn như product_id, tên, nhóm, thời điểm nguồn xác nhận có hiệu lực và phiên bản thông điệp. Chuyển kiểu, mã, múi giờ theo quy tắc đã duyệt. Phân biệt **thời điểm thay đổi có hiệu lực** với **thời điểm nhận dữ liệu**.

Nếu nguồn chỉ trả bản hiện tại và không có lịch sử, có thể bắt đầu **ghi nhận các thay đổi kể từ khi pipeline hoạt động**, nhưng không được khẳng định đã biết chính xác các mốc lịch sử trước đó.

### Bước 2 — Xác định khóa nghiệp vụ và tập thuộc tính cần theo dõi

Ví dụ khóa là (source_system, product_id). Trường **category_name** được theo dõi Type 2; trường **product_name** chỉ sửa đè Type 1 trong trường hợp sửa chính tả. Cần nhất quán cách so sánh NULL, chuỗi, Unicode và giá trị chuẩn.

Có thể tạo **hash** của tập thuộc tính Type 2 để phát hiện thay đổi nhanh, nhưng hash chỉ là kỹ thuật hỗ trợ; phải bảo đảm cùng quy tắc chuẩn hóa và xử lý trường hợp hash trùng hoặc thiếu thông tin. Không coi mỗi lần nhận lại cùng bản ghi là một thay đổi mới.

### Bước 3 — So sánh với phiên bản phù hợp

Với một product_id:

- **Chưa có sản phẩm:** tạo phiên bản đầu tiên ở thời điểm có căn cứ hợp lệ.
- **Thuộc tính Type 2 không đổi:** không tạo phiên bản mới, có thể cập nhật metadata kỹ thuật theo quy tắc.
- **Chỉ thuộc tính Type 1 đổi:** sửa những dòng cần sửa theo chính sách, không tạo khoảng thời gian mới.
- **Thuộc tính Type 2 đổi và có thời điểm hiệu lực mới:** đóng bản cũ tại mốc hiệu lực, thêm một phiên bản mới.
- **Có bản cập nhật đến muộn/hồi tố:** đánh giá lại toàn bộ lịch sử liên quan, không mặc định đóng bản hiện hành rồi nối ở cuối.

### Bước 4 — Đóng bản cũ và mở bản mới trong cùng một giao dịch logic

Ví dụ thay đổi SP01 có hiệu lực ngày 01/12:

~~~text
INPUT:
  product_id = SP01
  category_name = Gia dụng
  effective_date = 2026-12-01

CURRENT VERSION:
  product_sk = 101
  category_name = Phụ kiện
  valid_from_date = 2026-01-01
  valid_to_date = NULL

PROCESS:
  1. Kiểm tra có đúng một phiên bản bao phủ mốc đổi nhóm.
  2. Xác minh chưa tồn tại một phiên bản tương đương cho cùng
     product_id và effective_date từ một lần chạy trước.
  3. Đặt valid_to_date của phiên bản 101 thành 2026-12-01.
  4. Tạo phiên bản product_sk 205:
       category_name = Gia dụng
       valid_from_date = 2026-12-01
       valid_to_date = NULL
  5. Xác minh không trùng khoảng hiệu lực và có một bản current.
  6. Ghi mã lần nạp, trạng thái kiểm tra và lịch sử thay đổi.
~~~

Các bước đóng/mở cần được **thực hiện nguyên tử** hoặc có cơ chế công bố an toàn, để báo cáo không nhìn thấy trạng thái đã đóng bản cũ nhưng chưa có bản mới. Với nhiều thay đổi trong cùng một lô, xử lý theo **thứ tự thời gian hiệu lực**, đồng thời phân giải các thông điệp trùng/sai thứ tự theo chính sách nguồn.

### Bước 5 — Gắn hoặc tính lại khóa của fact

Khi fact mới vào hệ thống, tra dimension theo business key và **thời điểm giao dịch**, lưu product_sk tương ứng. Nếu sau đó thêm phiên bản hồi tố, phải xác định các dòng fact nằm trong khoảng vừa thay đổi và **tính lại product_sk cho đúng**, rồi đối soát giá trị phân nhóm trước/sau.

### Bước 6 — Kiểm tra, công bố và lưu vết

Đối soát tổng số sản phẩm, số phiên bản, số dòng hiện hành, khoảng hiệu lực, số fact chưa ánh xạ và cơ cấu KPI. Ghi phiên bản pipeline, mã lần chạy, thay đổi nào đã áp dụng và lịch sử phát hành để giải thích việc dashboard đổi nhóm.

**Idempotency:** khi xử lý lại đúng một bản thay đổi đã nhận, pipeline phải cho cùng tập phiên bản và khóa logic sau khi hoàn tất. Thao tác “mỗi lần tải thêm một dòng mới” không đảm bảo yêu cầu này.

## 8. Kiểm tra tính đúng đắn của SCD Type 2

Nên biến thiết kế thành các quy tắc kiểm thử có kết quả rõ ràng.

| Quy tắc | Kỳ vọng |
|---|---|
| product_sk duy nhất, không NULL | Một khóa đại diện đúng một phiên bản |
| Business key có phạm vi xác định | Không gộp sản phẩm khác nguồn vì trùng mã |
| valid_from không NULL | Mỗi phiên bản có mốc bắt đầu |
| valid_to là NULL hoặc lớn hơn valid_from | Không có khoảng đảo hoặc rỗng vô nghĩa |
| Không chồng lấn các khoảng hiệu lực của cùng business key | Một giao dịch chỉ có tối đa một phiên bản hợp lệ tại một thời điểm |
| Đúng một phiên bản hiện hành theo chính sách | Không có hai bản current cùng sản phẩm |
| Fact có đúng một khóa dimension phù hợp | Không mất dòng hoặc nhân tiền khi liên kết |
| Quy tắc phân loại theo thời gian nhất quán | Giao dịch tháng 11 của SP01 vào Phụ kiện; tháng 12 vào Gia dụng |
| Đối soát tổng fact trước/sau thay đổi | Tiền và số lượng gốc không đổi chỉ vì sửa nhóm |
| Có thể replay | Nạp lại cùng thay đổi không tạo thêm phiên bản trùng |

### 8.1. Tìm các khoảng hiệu lực chồng lấn

Ví dụ SQL tổng quát với valid_to_date = NULL biểu thị khoảng đang mở:

~~~sql
SELECT
    a.product_id,
    a.product_sk AS version_a,
    b.product_sk AS version_b
FROM dim_product AS a
JOIN dim_product AS b
  ON a.product_id = b.product_id
 AND a.product_sk < b.product_sk
 AND a.valid_from_date < COALESCE(b.valid_to_date, DATE '9999-12-31')
 AND b.valid_from_date < COALESCE(a.valid_to_date, DATE '9999-12-31');
~~~

Kết quả kỳ vọng **không có dòng**, nếu product_id đã là business key duy nhất trong phạm vi bảng. Nếu cần source_system thì bắt buộc thêm vào điều kiện JOIN. Với dữ liệu dùng timestamp thay vì DATE, kiểm tra phải dùng cùng kiểu và chuẩn thời gian.

### 8.2. Tìm fact thiếu hoặc trùng ánh xạ theo ngày

~~~sql
SELECT
    f.line_id,
    COUNT(d.product_sk) AS matched_versions
FROM stg_sales_line AS f
LEFT JOIN dim_product AS d
  ON f.product_id = d.product_id
 AND f.business_date >= d.valid_from_date
 AND (f.business_date < d.valid_to_date OR d.valid_to_date IS NULL)
GROUP BY f.line_id
HAVING COUNT(d.product_sk) <> 1;
~~~

- **0 phiên bản:** thiếu sản phẩm, thiếu lịch sử hoặc giao dịch đến trước khoảng hiệu lực đầu tiên.
- **Nhiều hơn 1:** dimension có khoảng chồng lấn hoặc business key chưa đủ phạm vi.
- **Đúng 1:** vượt qua kiểm tra số lượng phiên bản; vẫn cần kiểm tra mã, thời gian, thuộc tính và quyền sử dụng có hợp lệ không.

**Điều kiện tiên quyết:** line_id trong truy vấn chỉ được dùng nếu là khóa duy nhất của dòng staging. Trong hệ thống có nhiều nguồn, nhóm theo **source_system + line_id** hoặc khóa giao dịch đủ phân biệt. Nếu staging đã chứa trùng dòng, phải xử lý trùng trước khi đánh giá cardinality.

### 8.3. Đối soát doanh thu khi thay đổi nhóm

Trước và sau khi xử lý SCD:

- **Giá trị bán nguồn:** 840.000 VND.
- **Tổng fact đã công bố:** 840.000 VND.
- **Tổng theo các nhóm khi phân tích theo thời điểm bán:** Phụ kiện 280.000 + Thời trang 400.000 + Gia dụng 160.000 = **840.000 VND**.
- **Số dòng fact bán:** 3; **số đơn bán minh họa:** 3; **số lượng sản phẩm bán:** 4 (cùng đơn vị chiếc).

Nếu JOIN sau khi thêm SCD làm tổng tiền thành 1.120.000 VND vì B1001-1 bị nhân thêm 280.000 VND, cần kiểm tra **lỗi nối theo product_id mà không xét khoảng hiệu lực**.

## 9. Xử lý sự kiện, danh mục đến muộn và thay đổi hồi tố

SCD Type 2 dễ sai khi thời gian **nguồn ghi nhận thay đổi**, **thời gian BI nhận thay đổi** và **thời gian thay đổi có hiệu lực** không trùng nhau.

### Trường hợp A — Danh mục đổi nhóm nhưng thông báo đến trễ

Nguồn xác nhận SP01 bắt đầu thuộc Gia dụng lúc **00:00 ngày 01/12/2026** (giờ Việt Nam), nhưng BI chỉ nhận thông báo lúc **09:00 ngày 03/12/2026**.

- Thời điểm **hiệu lực nghiệp vụ** của bản Gia dụng vẫn là **01/12**, không phải 03/12.
- Nếu fact của ngày 01–02/12 đã được gắn nhầm vào bản Phụ kiện, cần xác định và xử lý lại những dòng bị ảnh hưởng.
- Bản báo cáo công bố trước khi nhận thông báo có thể thay đổi phân bổ nhóm; ghi log và phiên bản điều chỉnh.

Không được thay effective date thành ngày nạp để tránh việc xử lý lại nếu nghiệp vụ đã xác nhận hiệu lực từ ngày trước.

### Trường hợp B — Fact đến trước dimension

Một giao dịch bán SP03 xuất hiện trong POS nhưng danh mục chuẩn chưa có SP03. Có thể:

1. **Cách ly** fact cho đến khi có danh mục nếu báo cáo chính thức yêu cầu phân nhóm đầy đủ.
2. Dùng **dimension kỹ thuật “Chưa xác định”** và lưu mã nguồn cùng trạng thái chưa ánh xạ, nếu chủ nghiệp vụ chấp thuận giữ tổng tiền; sau đó ánh xạ lại khi danh mục cập nhật.

Không coi mã Unknown là sản phẩm thật hoặc xóa mất business key. Khi thay bằng product_sk thật, phải giữ tính idempotent, kiểm tra fact bị ảnh hưởng và lưu lịch sử công bố.

### Trường hợp C — Nguồn sửa hồi tố một khoảng lịch sử

Giả sử đến ngày 10/12, chủ danh mục xác nhận SP01 thực ra đã chuyển sang Gia dụng từ **25/11/2026**, không phải 01/12 như thông báo trước đó.

Đây là **điều chỉnh có hiệu lực hồi tố**, không phải sự kiện đổi nhóm mới ngày 10/12. Cần:

- Xác minh bằng chứng và phê duyệt ngày 25/11.
- Điều chỉnh **khoảng hiệu lực** của phiên bản Phụ kiện và Gia dụng theo ngày 25/11.
- Xem lại các fact từ 25/11 đến trước 01/12, cập nhật surrogate key nếu hiện đang gắn bản cũ.
- Đối soát tổng tiền không đổi nhưng phân bổ giữa các nhóm thay đổi, công bố bản sửa có giải thích.

Nếu dữ liệu nguồn chỉ có trạng thái hiện tại mà không lưu lịch sử thay đổi, **không thể khẳng định chính xác thời điểm quá khứ** chỉ từ snapshot mới nhất.

### Valid time và system time

SCD Type 2 chủ yếu trả lời: **“Thuộc tính có hiệu lực trong nghiệp vụ vào khi nào?”** Một số doanh nghiệp còn cần trả lời: **“Tại thời điểm chúng ta phát hành báo cáo ngày X, chúng ta *đã biết và đang tin* dữ liệu nào?”**

Khi yêu cầu tái hiện chính xác các phiên bản đã công bố hoặc phục vụ kiểm toán, cân nhắc lưu thêm **system/recorded time** hoặc mô hình **bitemporal** với hai trục thời gian, cùng version và nhật ký công bố. Một dimension Type 2 chỉ lưu valid_from/valid_to có thể chưa đủ để tái dựng toàn bộ lịch sử *những gì hệ thống từng biết* sau nhiều lần sửa hồi tố.

## 10. Chọn góc nhìn lịch sử và góc nhìn hiện hành cho báo cáo

Một mô hình BI có thể cần cung cấp **hai measure hoặc hai chiều phân tích khác nhau**:

| Góc nhìn | Câu hỏi | Cách triển khai |
|---|---|---|
| **As-was / tại thời điểm phát sinh** | Khi bán, sản phẩm thuộc nhóm nào? | Fact tham chiếu product_sk của phiên bản Type 2 đúng tại ngày bán |
| **As-is / nhóm hiện hành** | Nếu xem lại lịch sử theo nhóm hiện nay thì sao? | Join qua business key tới **đúng một dòng hiện hành** hoặc một dimension/current bridge riêng |
| **Snapshot đã công bố** | Báo cáo tháng trước lúc được ký duyệt đã hiển thị gì? | Lưu phiên bản phát hành, snapshot hoặc dữ liệu hệ thống theo mốc ghi nhận, nếu được yêu cầu |

**Không dùng nhầm sản phẩm hiện hành trên quan hệ fact → product_sk lịch sử.** Để có góc nhìn hiện hành, cần thiết kế chủ động đường liên kết theo business key và kiểm tra mỗi business key có đúng một phân loại hiện hành. Không JOIN fact với tất cả phiên bản rồi chỉ hy vọng bộ lọc dashboard xử lý đúng.

Nếu sản phẩm đổi nhóm, góc nhìn hiện hành có thể làm biến động lại cơ cấu doanh thu cũ. Dashboard phải **đặt nhãn rõ “theo nhóm hiện tại” hoặc “theo nhóm tại thời điểm bán”** để người xem không so sánh hai số khác định nghĩa.

### Trường hợp hoàn hàng

Nếu giao dịch hoàn phát sinh tháng 12 liên quan đến đơn bán tháng 11 của SP01, có hai cách phân loại cần chốt:

- **Theo nhóm tại ngày hoàn:** dùng nhóm có hiệu lực khi hoàn.
- **Theo nhóm tại ngày bán gốc:** hoàn được quy về nhóm của dòng bán ban đầu để đối soát hiệu quả nhóm ở thời điểm bán.

Hai cách có thể khác nhau nếu sản phẩm đổi nhóm giữa hai ngày. Cần ghi quy tắc KPI và liên kết **return_line → original_sale_line** khi muốn phân loại hoàn theo ngày bán gốc. Không tự giả định SCD sẽ quyết định chính sách ghi nhận hoàn.

## 11. Những lỗi triển khai SCD thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| JOIN fact với dimension Type 2 chỉ theo product_id | Một fact khớp nhiều phiên bản, nhân tiền | Gắn product_sk chính xác hoặc JOIN theo khoảng hiệu lực |
| Dùng ngày nạp làm valid_from | Giao dịch giữa ngày hiệu lực thật và ngày nạp bị gắn sai | Lưu effective time của nghiệp vụ và ingestion time riêng |
| Khoảng hiệu lực hai phiên bản chồng nhau | Một giao dịch có nhiều ứng viên dimension | Ràng buộc không chồng lấn, kiểm tra cardinality |
| Khoảng hiệu lực bị hở không giải thích | Fact không tìm thấy dimension | Đối soát độ đầy đủ lịch sử và xử lý Unknown có kiểm soát |
| Tạo dòng mới mỗi lần nạp cùng snapshot | Dimension tăng vô hạn, trùng phiên bản | So sánh thuộc tính, version, idempotency và quy tắc xử lý lặp |
| Sử dụng is_current thay cho thời điểm bán | Mọi fact quá khứ bị phân nhóm theo hiện tại | Giữ as-of và as-is thành hai góc nhìn rõ ràng |
| Dùng product_id làm khóa chính của Type 2 | Không lưu được nhiều phiên bản của cùng sản phẩm | Dùng surrogate key cho từng phiên bản |
| Sửa lỗi tên nhưng tạo Type 2 vô ích | Nhiều phiên bản không mang ý nghĩa nghiệp vụ | Chốt chính sách SCD theo từng thuộc tính |
| Nạp thay đổi hồi tố mà không rekey fact | Dimension đúng nhưng fact vẫn gắn nhầm phiên bản | Xác định tập giao dịch ảnh hưởng, chạy lại và đối soát |
| Không quản lý nhóm hàng lịch sử từ nguồn | Tự tạo mốc hiệu lực chưa có bằng chứng | Ghi giới hạn lịch sử và yêu cầu xác nhận nguồn |
| Đổi nhóm nhưng không giải thích biến động báo cáo | Người dùng tưởng doanh thu thay đổi | Ghi version, tác động phân nhóm và mốc công bố |

## 12. Ứng dụng trong Excel, Power BI, Tableau và Looker

### Excel và Power Query

Với bảng nhỏ, có thể lưu **fact_sales_line** và **dim_product** thành các bảng riêng; Power Query xử lý logic ghép theo business key và khoảng hiệu lực trong bước chuẩn hóa. Nếu dùng phép Merge chỉ theo product_id rồi Expand, phải lọc đúng thời gian và kiểm tra **một dòng bán chỉ khớp một bản dimension** trước khi tổng hợp PivotTable.

Khi cần truy vấn lịch sử thường xuyên, nên tạo sẵn fact chứa **product_sk đã xác minh** trong data mart thay vì đặt toàn bộ logic SCD vào từng file Excel, vì nhiều bản sao công thức dễ lệch nhau.

### Power BI

Đưa **dim_product** với product_sk duy nhất và **fact_sales_line** có product_sk vào mô hình; quan hệ phía dimension là **một**, phía fact là **nhiều**. Có thể dùng measure cộng giá trị bán:

~~~text
GiaTriBanVND = SUM(fact_sales_line[sale_value_vnd])
~~~

Sau đó phân nhóm theo dim_product[category_name] để ra góc nhìn **theo nhóm tại thời điểm bán**. Đảm bảo product_sk đã được gắn đúng ở pipeline; DAX SUM không tự phát hiện sai lệch SCD nếu fact liên kết nhầm.

Muốn báo cáo theo nhóm **hiện hành**, cần mô hình hoặc dimension riêng thể hiện business key hiện tại và quan hệ không mơ hồ, tránh nhiều đường lọc gây đếm trùng.

### Tableau và Looker

Cả hai có thể dùng fact/dimension đã xây trong warehouse hoặc semantic model. Cần định nghĩa **JOIN tới surrogate key** và kiểm tra quan hệ, tránh nối business key trực tiếp vào toàn bộ lịch sử SCD. Các measure như doanh thu hoặc số đơn vẫn dựa trên **grain của fact**; Type 2 chỉ quyết định thuộc tính phân nhóm phù hợp.

Trong Looker hoặc một lớp semantic tập trung, nên ghi mô tả rõ chiều **category_at_sale** khác **category_current**. Trong Tableau, bộ lọc và nguồn dữ liệu xuất bản cũng cần duy trì cùng quy tắc.

## 13. Quy trình nghiệm thu thay đổi SCD

Một thay đổi phân loại sản phẩm chỉ nên được coi là hoàn tất khi đã kiểm chứng:

1. **Chủ nghiệp vụ xác nhận:** thuộc tính nào đổi, từ giá trị nào sang giá trị nào, thời điểm hiệu lực, xem lịch sử theo cách nào.
2. **Chủ dữ liệu nguồn xác nhận:** mã sản phẩm ổn định, thời điểm thay đổi có bằng chứng, dữ liệu đến muộn hoặc sửa hồi tố được thông báo thế nào.
3. **Đội dữ liệu xác minh:** không có hai phiên bản chồng lấn hoặc hai dòng current; có thể replay mà không thêm bản trùng.
4. **Fact được gắn đúng khóa:** giao dịch trước mốc hiệu lực vào bản cũ, giao dịch sau mốc vào bản mới, trường hợp biên đúng.
5. **KPI được đối soát:** tổng bán không đổi do chỉ thay nhóm; phân bổ thay đổi theo quy tắc đã duyệt.
6. **Báo cáo được ghi nhãn:** as-was hay as-is, phiên bản dữ liệu và mốc công bố; nếu ảnh hưởng số đã phát hành thì có giải thích.
7. **Kiểm tra quyền và lịch chạy:** người dùng chỉ xem dữ liệu được phép, số liệu hoàn tất đúng hạn để phục vụ quyết định.

Một phiếu thay đổi có thể lưu: **business key, thuộc tính, old_value, new_value, valid_from, nguồn/bằng chứng, người duyệt, batch_id, phạm vi fact ảnh hưởng, số tiền phân bổ trước/sau và ngày công bố lại**.

## 14. Bài tập thực hành

### Bài 1 — Chọn loại SCD theo yêu cầu

Đối với dimension cửa hàng, doanh nghiệp có bốn thuộc tính:

1. **store_opened_date:** ngày cửa hàng khai trương ban đầu, nghiệp vụ muốn giữ nguyên.
2. **store_display_name:** tên hiển thị bị sai chính tả, nghiệp vụ chỉ muốn sửa.
3. **sales_region:** vùng bán hàng của cửa hàng; cần xem doanh thu theo vùng **tại thời điểm bán** trong ba năm.
4. **current_manager_name:** quản lý hiện tại; người dùng chỉ cần biết tên mới nhất để liên hệ.

Chọn kiểu SCD phù hợp cho từng trường và giải thích vì sao không cần dùng Type 2 cho tất cả.

### Bài 2 — Tính theo Type 1 và Type 2

Dùng bảng giao dịch và danh mục ở mục 4:

1. Tính tổng giá trị bán của ba dòng và tổng theo tháng.
2. Với Type 1 chỉ giữ **nhóm hiện tại**, giá trị bán theo Gia dụng là bao nhiêu?
3. Với Type 2 **theo nhóm tại thời điểm bán**, Phụ kiện, Thời trang và Gia dụng lần lượt bao nhiêu?
4. Vì sao hai cách có cùng tổng mà biểu đồ cơ cấu khác nhau?

### Bài 3 — Kiểm tra khoảng hiệu lực

Một bảng Type 2 cho SP10 có hai dòng:

| product_sk | product_id | category_name | valid_from_date | valid_to_date |
|---:|---|---|---|---|
| 501 | SP10 | Phụ kiện | 01/10/2026 | 10/11/2026 |
| 502 | SP10 | Gia dụng | 09/11/2026 | NULL |

Giả định khoảng **[from, to)** và mỗi giao dịch chỉ được có một nhóm. Hãy xác định ngày bị chồng lấn, hậu quả với dòng bán ngày đó và cách khắc phục.

### Bài 4 — Dữ liệu đến muộn

SP01 đổi nhóm có hiệu lực từ **01/12/2026**, nhưng BI chỉ nhận được thông báo ngày **03/12/2026**. Fact bán của ngày 02/12 đã được gắn product_sk 101 (Phụ kiện).

Hãy mô tả bước sửa dimension/fact, đối soát cần chạy và hai loại dấu thời gian nên lưu để không nhầm ngày hiệu lực với ngày nhận tin.

### Bài 5 — Thiết kế hai góc nhìn

Bộ phận kinh doanh muốn báo cáo theo **nhóm hàng tại thời điểm bán**, còn ban kế hoạch muốn phân loại **toàn bộ lịch sử theo nhóm hiện hành**. Hãy đề xuất mô hình và nhãn dashboard để cả hai có thể dùng mà không nhầm nhau. Nêu một trường hợp mà SCD Type 2 đơn thuần vẫn chưa đủ để tái hiện báo cáo đã được phát hành trong quá khứ.

### Gợi ý đối chiếu

- **Bài 1:** store_opened_date thường dùng **Type 0** theo định nghĩa bất biến; sửa lỗi chính tả store_display_name dùng **Type 1**; sales_region dùng **Type 2** để theo dõi lịch sử; current_manager_name có thể dùng **Type 1** khi chỉ cần hiện tại. Nếu quy định người quản lý theo lịch sử doanh thu, cần xem xét Type 2 thay vì Type 1 cho trường quản lý.
- **Bài 2:** Tổng **840.000 VND**; tháng 11 **680.000 VND**, tháng 12 **160.000 VND**. Type 1 nhóm hiện tại: Gia dụng **440.000**, Thời trang **400.000**. Type 2 tại lúc bán: Phụ kiện **280.000**, Thời trang **400.000**, Gia dụng **160.000**. Số tiền giao dịch không thay, chỉ **cách gắn nhóm lịch sử** khác.
- **Bài 3:** Ngày **09/11/2026** là ngày nằm trong cả hai khoảng; giao dịch ngày này có thể JOIN tới hai product_sk và nhân doanh thu. Cần xác minh mốc chuyển nhóm chính xác, sửa valid_to hoặc valid_from để các khoảng liên tiếp **không chồng lấn**, rồi chạy kiểm tra lại.
- **Bài 4:** Đóng bản Phụ kiện tại **01/12**, tạo bản Gia dụng hiệu lực từ đó; tính lại product_sk cho các fact từ ngày 01/12 bị ánh xạ sai, kiểm tra một phiên bản/fact và đối soát tổng tiền cùng phân bổ nhóm. Lưu **effective time** và **ingestion/recorded time** riêng; có thể cần version báo cáo.
- **Bài 5:** Fact gắn product_sk lịch sử để xem **category_at_sale**; tạo current dimension/bridge theo business key để xem **category_current**, kiểm tra một mã chỉ có một dòng hiện hành. Ghi nhãn riêng cho hai biểu đồ. Khi một mốc hiệu lực được **sửa hồi tố**, valid-time Type 2 hiện hành chưa chắc tái hiện được đúng phiên bản dữ liệu mà dashboard đã phát hành trước khi sửa; cần lưu snapshot/version hoặc lịch sử system-time nếu nghiệp vụ yêu cầu.

**Ghi nhớ:** SCD là cách biến thay đổi thuộc tính thành quy tắc dữ liệu **có thời gian và có thể kiểm chứng**. Với yêu cầu phân tích theo bối cảnh lúc phát sinh nghiệp vụ, Type 2 cần **business key ổn định, surrogate key theo phiên bản, khoảng hiệu lực không chồng lấn và ánh xạ fact theo thời điểm sự kiện**. Việc sửa thuộc tính không được tự làm thay đổi số tiền giao dịch; mọi tác động lên phân nhóm, số liệu lịch sử và báo cáo đã công bố phải được đối soát, ghi phiên bản và giải thích rõ.
