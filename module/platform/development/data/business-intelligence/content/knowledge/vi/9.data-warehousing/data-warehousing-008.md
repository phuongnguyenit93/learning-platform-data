# Kiểm soát thay đổi cấu trúc và ảnh hưởng đến báo cáo phụ thuộc

## 1. Vì sao thay đổi cấu trúc kho dữ liệu là rủi ro kinh doanh?

Trong hệ thống **Business Intelligence (BI)**, dữ liệu thường đi từ hệ thống giao dịch qua tầng nạp và chuẩn hóa, vào **kho dữ liệu (data warehouse)**, qua mô hình chỉ số rồi đến bảng tính, dashboard và báo cáo định kỳ. Một thay đổi ở bảng kho dữ liệu có thể khiến cả chuỗi phía sau hỏng hoặc, nguy hiểm hơn, **vẫn chạy nhưng cho số liệu sai**.

Ví dụ, bảng doanh số ban đầu có **một dòng trên mỗi đơn hàng**, sau cải tiến chuyển thành **một dòng trên mỗi sản phẩm trong đơn**. Nếu dashboard vẫn cộng tổng tiền đơn hàng sau khi join với các dòng sản phẩm, đơn có nhiều sản phẩm sẽ bị tính nhiều lần. Câu lệnh SQL có thể hoàn toàn hợp lệ, biểu đồ vẫn hiển thị, nhưng người ra quyết định nhận giá trị doanh thu bị thổi phồng.

Bài học thuộc chương **Kho dữ liệu**, module **BUSINESS_INTELLIGENCE**, phục vụ việc chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo bằng **Excel, Power BI, Tableau hoặc Looker**. Trọng tâm là **quản lý thay đổi cấu trúc (schema change management)** đồng thời xác định và kiểm soát **ảnh hưởng đối với đối tượng phụ thuộc**.

### Kết quả học tập

Sau bài này, người học có thể:

1. Nhận diện thay đổi ở **cột, kiểu dữ liệu, khóa, độ hạt, ý nghĩa nghiệp vụ, bảng và quyền truy cập**.
2. Phân biệt **tương thích về cú pháp** với **tương thích về ngữ nghĩa và kết quả chỉ số**.
3. Lập sơ đồ phụ thuộc từ nguồn đến warehouse, semantic model, dashboard, export và cảnh báo.
4. Xây dựng **hợp đồng dữ liệu (data contract)** và bộ kiểm thử đánh giá tác động của thay đổi.
5. Lập phương án triển khai có giai đoạn **mở rộng → chuyển đổi → loại bỏ cấu trúc cũ**, có đối soát, phương án khôi phục và truyền thông.
6. Kiểm chứng bằng số liệu việc đổi **độ hạt bảng fact** có thể gây **nhân đôi doanh thu**.

## 2. “Cấu trúc” của kho dữ liệu gồm nhiều hơn tên cột

### 2.1. Những lớp cấu trúc cần xem xét

| Lớp | Ví dụ | Điều có thể thay đổi |
|---|---|---|
| **Lược đồ vật lý** | Bảng, cột, kiểu dữ liệu, precision/scale, nullability | Đổi tên cột, chuyển INT sang DECIMAL, cho phép NULL. |
| **Khóa và quan hệ** | Khóa đơn hàng, khóa ngoại cửa hàng, quan hệ fact–dimension | Một khóa không còn duy nhất; join chuyển từ 1:1 sang 1:N. |
| **Độ hạt (grain)** | Một dòng/đơn so với một dòng/sản phẩm trong đơn | Quy tắc cộng tiền và đếm đơn thay đổi. |
| **Ngữ nghĩa nghiệp vụ** | Doanh thu thuần, ngày giao hoàn tất, đơn hợp lệ | Trường cùng tên nhưng cách tính hoặc tập bản ghi đã đổi. |
| **Thời gian** | Múi giờ, thời điểm sự kiện, ngày chốt, phân vùng tháng | Số liệu chuyển sang kỳ khác dù dữ liệu không mất. |
| **Lịch sử chiều** | Vùng cửa hàng hiện tại hay vùng tại thời điểm bán | Xu hướng theo vùng bị đổi khi cập nhật danh mục. |
| **Đường truy cập** | View, schema, quyền, chính sách dòng/cột | Tài khoản làm mới dashboard không còn đọc được dữ liệu. |
| **Hợp đồng cung cấp** | Tần suất, độ mới, phạm vi, phiên bản | Dashboard chờ dữ liệu trước 08:00 nhưng bảng chỉ sẵn sàng 09:00. |

**Tăng số cột không nhất thiết là thay đổi đơn giản.** Nếu cột mới không được phép NULL và bắt buộc có giá trị cho mọi bản ghi lịch sử, ETL cũ có thể lỗi. Ngược lại, thêm một cột nullable nhưng bị công cụ tự động unpivot mọi cột còn lại cũng có thể làm số liệu thay đổi.

### 2.2. Thay đổi hình dạng và thay đổi ý nghĩa

Hai tình huống cần phân biệt:

- **Thay đổi kỹ thuật có thể bảo toàn ý nghĩa:** đổi tên cột **net_amount_vnd** thành **net_sales_vnd**, nhưng vẫn tính từ cùng bản ghi, cùng đơn vị, cùng kỳ; có thể tạo view tương thích cho báo cáo cũ.
- **Thay đổi ngữ nghĩa:** giữ tên **net_amount_vnd** nhưng từ “giá trị đơn đã thanh toán” chuyển thành “giá trị hàng đã giao sau hoàn tiền”. Công thức báo cáo không lỗi, nhưng so sánh chuỗi thời gian có thể sai.

Vì vậy, đánh giá tương thích phải trả lời cả hai câu hỏi: **người dùng còn truy vấn được không?** và **con số có còn trả lời đúng câu hỏi kinh doanh ban đầu không?**

## 3. Phân loại thay đổi và mức độ tương thích

Một cách quản lý hữu ích là phân loại theo mức rủi ro **đối với những bên tiêu thụ thực tế**, thay vì mặc định mọi thay đổi đều “an toàn” hay “phá vỡ”.

| Thay đổi | Rủi ro đối với báo cáo | Điều cần xác minh |
|---|---|---|
| **Thêm cột nullable** | Thường thấp với truy vấn chọn cột cụ thể, nhưng có thể ảnh hưởng SELECT *, auto-unpivot, export cố định. | Consumer có suy schema hoặc chọn mọi cột không? |
| **Đổi tên cột/bảng** | Truy vấn, DAX, calculated field, LookML, Power Query có thể báo không tìm thấy trường. | Có view/alias và danh sách tham chiếu để chuyển đổi không? |
| **Xóa cột** | Báo cáo đang dùng trường bị hỏng; có thể mất thông tin kiểm tra. | Trường có đang dùng ở KPI, bộ lọc, phân quyền hoặc xuất file không? |
| **Đổi kiểu INT → BIGINT/DECIMAL** | Có thể tương thích ở một số phép tính, nhưng ảnh hưởng làm tròn, định dạng và connector. | Precision/scale, giá trị âm, NULL và khả năng đọc của công cụ. |
| **Thu hẹp kiểu/độ dài** | Cắt dữ liệu, overflow, lỗi load hoặc đổi khóa. | Toàn bộ giá trị thực tế có còn hợp lệ không? |
| **Đổi đơn vị** | Số không lỗi cú pháp nhưng có thể sai hệ số 1.000 hoặc tỷ giá. | VND, nghìn VND hay triệu VND; nguồn tỷ giá và ngày quy đổi. |
| **Đổi khóa/độ hạt** | Join tạo fanout hoặc phép đếm số đơn sai. | Một dòng hiện biểu thị gì? Khóa nào duy nhất? |
| **Đổi giá trị trạng thái** | Bộ lọc cũ loại nhầm các đơn hợp lệ. | Mapping mã trạng thái và ngày có hiệu lực. |
| **Đổi ngày ghi nhận/múi giờ** | Số tháng/quý khác nhau dù tổng toàn kỳ bằng nhau. | Sự kiện nào quyết định kỳ, UTC hay giờ địa phương? |
| **Đổi bảng chiều lịch sử** | Báo cáo các kỳ cũ đổi phân nhóm. | Cần thuộc tính tại thời điểm phát sinh hay thuộc tính hiện tại? |
| **Đổi quyền/schema kết nối** | Refresh thất bại hoặc lộ dữ liệu ngoài phạm vi. | Tài khoản dịch vụ, RLS, masking, quyền export và hợp đồng dùng dữ liệu. |
| **Đổi thời gian công bố** | Dashboard có số cũ ngay trước cuộc họp. | SLA/freshness, lịch refresh phụ thuộc và cảnh báo trễ. |

**“Backward compatible” là nhận định có điều kiện**: thay đổi được xem là tương thích ngược khi **các consumer cũ trong phạm vi đã xác định** vẫn chạy và giữ ý nghĩa/kết quả kỳ vọng. Không thể kết luận chỉ từ việc câu lệnh CREATE/ALTER TABLE thực hiện thành công.

## 4. Hợp đồng dữ liệu và chuẩn gốc trước thay đổi

### 4.1. Hợp đồng dữ liệu (*data contract*) cần nói gì?

Hợp đồng dữ liệu là thỏa thuận có thể kiểm tra giữa **bên cung cấp** và **bên sử dụng** một tập dữ liệu. Một bản ghi tối thiểu có:

| Trường | Ví dụ cho bảng đơn hàng |
|---|---|
| **dataset_id** | wh.fact_order |
| **Mục đích** | Cung cấp giá trị đơn đã hoàn tất cho phân tích bán hàng. |
| **Chủ sở hữu** | Chủ dữ liệu đơn hàng; chủ metric doanh thu; nhóm kho dữ liệu. |
| **Độ hạt** | Một dòng cho một đơn hàng ở trạng thái hiện hành tại mốc chốt. |
| **Khóa duy nhất** | order_id, bắt buộc và duy nhất. |
| **Các trường trọng yếu** | order_id, store_id, completed_at, status, net_amount_vnd. |
| **Định nghĩa số tiền** | Giá trị đã được nghiệp vụ phê duyệt, đơn vị VND; không tự đồng nhất với doanh thu kế toán. |
| **Điều kiện lọc KPI** | Chỉ đơn thuộc tập trạng thái hợp lệ và kỳ ghi nhận đã thống nhất. |
| **Kiểu dữ liệu/ràng buộc** | Kiểu số đủ độ chính xác cho VND; khóa và ngày có ràng buộc rõ. |
| **Mốc thời gian** | Múi giờ và thời điểm chốt báo cáo đã công bố. |
| **Độ mới** | Dữ liệu được kiểm chứng trước hạn phục vụ quyết định. |
| **Phân quyền** | Vai trò được đọc dữ liệu chi tiết, vai trò chỉ được xem tổng hợp. |
| **Phiên bản** | v1; định nghĩa có ngày hiệu lực và lịch sử thay đổi. |
| **Kiểm thử chấp nhận** | Số khóa, tổng tiền theo kỳ/cửa hàng, kết quả KPI mẫu. |

Hợp đồng có thể nằm trong hệ thống metadata hoặc tệp đặc tả do tổ chức quản lý, nhưng bài học này **không yêu cầu tạo thêm tệp cấu hình**. Điều quan trọng là những ràng buộc đủ rõ để nhóm cung cấp không thay đổi âm thầm.

### 4.2. Thiết lập chuẩn đối chiếu (*baseline*)

Trước khi đổi cấu trúc, ghi lại trên cùng một mốc chốt và cùng phạm vi:

1. **Schema:** tên cột, kiểu, nullability, khóa, quan hệ, phân vùng và quyền.
2. **Số lượng:** số dòng, số khóa nghiệp vụ duy nhất, số khóa lỗi/trùng, số dòng từng kỳ.
3. **Giá trị:** tổng tiền, số đơn, tử số/mẫu số các tỷ lệ KPI, phân bố theo các chiều chính.
4. **Chất lượng:** tỷ lệ NULL, giá trị ngoài miền hợp lệ, dữ liệu đến trễ, kỳ chưa chốt.
5. **Phụ thuộc:** các bảng/view/measure, công việc lịch, dashboard, export hoặc ứng dụng liên quan.
6. **Hiệu năng:** thời gian nạp/refresh, chi phí truy vấn và mức tải nguồn trong kỳ đặc trưng.
7. **Phiên bản:** mã thay đổi, chủ sở hữu, phiên bản nguồn và quy tắc biến đổi.

Baseline là bằng chứng so sánh; chỉ chụp ảnh dashboard mà không giữ **tập khóa và kỳ dữ liệu** sẽ không giúp giải thích chính xác nguyên nhân chênh lệch.

## 5. Nhận diện báo cáo phụ thuộc bằng dòng dữ liệu

Một thay đổi tại warehouse có thể ảnh hưởng **trực tiếp** hoặc **gián tiếp** đến nhiều lớp.

~~~mermaid
flowchart LR
    A["Nguồn đơn hàng"] --> B["Staging/biến đổi"]
    B --> C["Warehouse: fact_order"]
    C --> D["View báo cáo"]
    C --> E["Semantic model / KPI"]
    E --> F["Dashboard Power BI"]
    E --> G["Báo cáo Tableau / Looker"]
    D --> H["Excel / CSV định kỳ"]
    E --> I["Cảnh báo và email"]
    F --> J["Quyết định kinh doanh"]
    G --> J
    H --> J
    I --> J
~~~

Nếu thay bảng **fact_order**, phải xem cả các consumer dùng **view** hoặc **measure** trung gian. Câu lệnh của dashboard có thể không tham chiếu trực tiếp bảng fact nhưng vẫn phụ thuộc theo chuỗi.

### 5.1. Tìm phụ thuộc bằng những bằng chứng nào?

| Nguồn bằng chứng | Có thể tìm được gì? | Hạn chế |
|---|---|---|
| Metadata warehouse | View, khóa ngoại, bảng phụ thuộc, cột và các đối tượng đã khai báo. | Không phải công cụ nào cũng ghi đủ phụ thuộc cột. |
| Mã ETL/ELT và truy vấn | SQL tạo fact, view, dataset, công thức chỉ số. | SQL động, tham số và logic nằm ngoài kho có thể bị bỏ sót. |
| Catalog/lineage | Đường đi từ nguồn đến tập dữ liệu và báo cáo. | Metadata có thể cũ hoặc chỉ ghi ở mức bảng. |
| Semantic model | Measure, calculated field, quan hệ, hierarchy và bộ lọc. | Một số phép tính nằm ở cấp từng workbook/dashboard. |
| Lịch refresh/orchestration | Job chạy sau khi bảng được cập nhật, phụ thuộc theo thời gian. | Không cho biết đầy đủ người tiêu thụ thủ công. |
| Nhật ký truy vấn có quyền | Tài khoản, query và bảng thực tế được sử dụng. | Không thấy báo cáo ít dùng hoặc truy vấn chưa chạy trong kỳ quan sát. |
| Danh mục người dùng báo cáo | Chủ dashboard, người nhận email, nơi tải CSV/Excel. | Có thể thiếu bản copy ngoài luồng hoặc báo cáo thử. |

**Không có một nguồn metadata nào bảo đảm nhìn thấy mọi consumer.** Cần kết hợp truy vết tự động và xác minh với chủ báo cáo, đặc biệt với tệp Excel có công thức, các bản xuất CSV gửi ra ngoài và những câu SQL cá nhân.

### 5.2. Lập danh sách ảnh hưởng theo mức ưu tiên

| Đối tượng | Phụ thuộc đang dùng | Kiểu ảnh hưởng giả định | Chủ xử lý | Hành động |
|---|---|---|---|---|
| KPI doanh thu thuần | SUM(net_amount_vnd) | Có thể nhân số khi đổi độ hạt | Chủ metric + BI | Đối soát lại trên cùng tập đơn. |
| KPI số đơn | COUNT(*) của fact_order | Biến từ đếm đơn sang đếm dòng sản phẩm | BI | Đổi sang số khóa đơn duy nhất hoặc nguồn fact đơn riêng. |
| Báo cáo vùng | Join fact_order với dim_store | Có thể đổi phép gộp và phân quyền | Chủ dashboard vùng | Kiểm tra dòng, tổng và bộ lọc. |
| Export Excel mỗi sáng | Cột và thứ tự cột cố định | Lỗi import hoặc sai công thức tham chiếu | Chủ xuất báo cáo | Duy trì schema export cũ hoặc nâng phiên bản. |
| Cảnh báo không đạt kế hoạch | Metric doanh thu và target | Phát cảnh báo giả hoặc bỏ sót | Chủ KPI | So thử trạng thái đạt/ngưỡng trước-sau. |
| Data refresh | View/connector bị đổi tên | Job thất bại, dữ liệu bị trễ | Nhóm vận hành | Thử quyền, phụ thuộc và lịch refresh. |

Mức ưu tiên nên phản ánh **tác động quyết định, số người dùng, thời hạn và khả năng phát hiện sai**, không chỉ số dòng mã bị thay đổi.

## 6. Ví dụ xuyên suốt: thay đổi độ hạt làm nhân doanh thu

### 6.1. Cấu trúc cũ — một dòng trên mỗi đơn

Giả sử kho dữ liệu đang có bảng **fact_order**, một dòng cho mỗi đơn hợp lệ đã hoàn tất. Mọi số tiền trong tình huống là **VND**; doanh thu ở đây là thước đo vận hành đã được giả định thống nhất, không phải mặc nhiên số liệu kế toán.

| order_id | store_id | net_amount_vnd | Trạng thái |
|---|---|---:|---|
| O101 | S01 | 1.200.000 | COMPLETED |
| O102 | S01 | 800.000 | COMPLETED |
| O103 | S02 | 600.000 | COMPLETED |

Tại một mốc chốt cố định, KPI cần tính:

~~~text
Số đơn hợp lệ                     = 3
Tổng giá trị đơn hợp lệ           = 1.200.000 + 800.000 + 600.000
                                  = 2.600.000 VND
Giá trị bình quân đơn (AOV)       = 2.600.000 / 3
                                  = 866.666,67 VND/đơn (làm tròn hiển thị)
~~~

Với cấu trúc này, **COUNT(*)** trên đúng bảng và đúng bộ lọc phản ánh số đơn, còn **SUM(net_amount_vnd)** phản ánh tổng giá trị đơn hợp lệ.

### 6.2. Cấu trúc mới — một dòng trên mỗi dòng hàng

Doanh nghiệp bổ sung phân tích theo sản phẩm, tạo bảng **fact_order_line** có **một dòng trên mỗi sản phẩm/dòng hàng của đơn**:

| order_id | line_id | net_line_amount_vnd |
|---|---|---:|
| O101 | L101-1 | 700.000 |
| O101 | L101-2 | 500.000 |
| O102 | L102-1 | 800.000 |
| O103 | L103-1 | 400.000 |
| O103 | L103-2 | 200.000 |

Giả định toàn bộ tiền của từng đơn được phân bổ đầy đủ cho các dòng, không có phí cấp đơn cần phân bổ thêm, không có dòng trùng, tất cả vẫn thuộc cùng kỳ chốt.

**Tổng đúng** ở bảng mới:

~~~text
O101: 700.000 + 500.000 = 1.200.000
O102: 800.000             =   800.000
O103: 400.000 + 200.000 =   600.000
Tổng tiền dòng hàng       = 2.600.000 VND
Số dòng sản phẩm          = 5
Số đơn duy nhất           = 3
AOV                       = 2.600.000 / 3 = 866.666,67 VND/đơn
~~~

Ở mức dòng hàng, **COUNT(*) = 5** là số dòng sản phẩm, **không phải** số đơn. Cần giữ độ hạt trong data contract và semantic model để công thức dashboard không vô tình đổi nghĩa.

### 6.3. Cách join sai tạo ra 4,4 triệu VND

Một dashboard cũ vẫn lấy tiền từ bảng đầu đơn và ghép thêm bảng dòng hàng để lọc sản phẩm:

~~~sql
-- Ví dụ SAI nếu muốn tổng doanh thu cấp đơn sau khi join 1:N:
SELECT SUM(h.net_amount_vnd) AS wrong_total_vnd
FROM fact_order AS h
JOIN fact_order_line AS l
  ON h.order_id = l.order_id
WHERE h.status = 'COMPLETED';
~~~

Mỗi đơn **O101** khớp hai dòng, **O102** khớp một dòng, **O103** khớp hai dòng. Do đó:

~~~text
O101 bị cộng 2 lần: 1.200.000 × 2 = 2.400.000
O102 bị cộng 1 lần:   800.000 × 1 =   800.000
O103 bị cộng 2 lần:   600.000 × 2 = 1.200.000
TỔNG SAI                              = 4.400.000 VND
TỔNG ĐÚNG                             = 2.600.000 VND
CHÊNH LỆCH                            = 1.800.000 VND
MỨC THỔI PHỒNG                        ≈ 69,23% so với tổng đúng
~~~

**Đây là lỗi fanout do join 1:N**. Không khắc phục bằng **SUM(DISTINCT net_amount_vnd)**: nếu hai đơn khác nhau có cùng số tiền, hàm SUM(DISTINCT) có thể cộng thiếu.

### 6.4. Cách tính đúng và cách thiết kế an toàn

Khi số tiền dòng hàng **đã được định nghĩa để cộng lại đúng số tiền đơn**, tính tổng trên **fact_order_line**:

~~~sql
-- Số tiền và số đơn theo độ hạt dòng hàng:
SELECT
    SUM(l.net_line_amount_vnd) AS total_vnd,
    COUNT(DISTINCT l.order_id) AS order_count
FROM fact_order_line AS l;
~~~

Trên bộ dữ liệu minh họa, kết quả là **2.600.000 VND** và **3 đơn**. Tuy nhiên COUNT(DISTINCT) trên bảng dòng hàng có thể **bỏ sót đơn không có dòng hàng hợp lệ**, vì vậy định nghĩa nghiệp vụ vẫn phải xác nhận tập đơn đủ điều kiện. Nếu mục đích là đếm tất cả đơn ở bảng đầu đơn, cần tính từ **fact_order** hoặc bộ khóa đơn đã được duyệt.

Một phương án mô hình bền vững:

- Giữ **fact_order** ở độ hạt một đơn cho KPI cấp đơn và các giá trị chỉ tồn tại ở đầu đơn.
- Thêm **fact_order_line** ở độ hạt một dòng hàng để phân tích theo sản phẩm.
- Có khóa đơn ổn định và quan hệ rõ; **không cộng số tiền cấp đơn trên bảng đã nở dòng**.
- Nếu phí vận chuyển, giảm giá toàn đơn hoặc hoàn tiền cần phân tích theo sản phẩm, thiết kế **quy tắc phân bổ** và kiểm tra tổng trọng số trước khi sử dụng.
- So sánh **tổng tiền của các dòng theo mỗi order_id** với tiền đơn cùng thời điểm và phạm vi, ghi rõ những trường hợp hợp lệ không khớp.

### 6.5. Kết luận về mức tương thích

Về mặt kỹ thuật, bảng mới có thêm cột và nhiều dòng; về mặt nghiệp vụ, **đơn vị quan sát đã thay đổi**. Vì vậy không thể tuyên bố một dashboard còn tương thích chỉ vì các cột có tên giống cũ.

Các báo cáo cần được phân loại:

| Báo cáo | Phép đo cũ | Sau đổi cấu trúc |
|---|---|---|
| Doanh thu toàn vùng | SUM tiền trên fact đơn | Giữ fact cấp đơn hoặc cộng tiền dòng đã phân bổ đúng; kiểm tra parity. |
| Số đơn | COUNT dòng fact đơn | Không dùng COUNT(*) trên fact dòng hàng; chọn đúng tập mã đơn duy nhất. |
| Doanh thu theo sản phẩm | Không đủ độ chi tiết | Dùng fact dòng hàng với quy tắc tiền phân bổ và sản phẩm. |
| AOV | Tổng tiền / số đơn | Giữ tử số và mẫu số đúng tập; không trung bình AOV các nhóm thiếu trọng số. |
| Theo dõi đạt target | Doanh thu và kế hoạch cùng kỳ/vùng | Kiểm tra công thức mới, phân quyền và không nhân target khi join fact dòng hàng. |

## 7. Đường triển khai tương thích: mở rộng, chuyển đổi, loại bỏ

### 7.1. Nguyên tắc expand → migrate → contract

~~~mermaid
flowchart TD
    A["Định nghĩa cũ đang phục vụ báo cáo"] --> B["EXPAND: thêm cấu trúc mới, giữ giao diện cũ"]
    B --> C["Backfill và kiểm tra dữ liệu mới"]
    C --> D{"Đối soát đạt?"}
    D -- "Không" --> E["Sửa nguồn/mapping, chưa chuyển người dùng"]
    E --> C
    D -- "Có" --> F["MIGRATE: thử và chuyển từng consumer"]
    F --> G{"Báo cáo/KPI/refresh đạt?"}
    G -- "Không" --> H["Trở về phiên bản đã duyệt, điều tra"]
    H --> F
    G -- "Có" --> I["CONTRACT: ngừng giao diện cũ theo kế hoạch"]
~~~

**Expand:** thêm bảng, view hoặc trường mới nhưng tiếp tục đáp ứng hợp đồng cũ trong thời gian chuyển tiếp. Không nên xóa/đổi tên trường cũ trước khi thống kê hết consumer.

**Migrate:** cập nhật ETL, semantic model, dashboard và export theo thứ tự có kiểm soát. Thử trên dữ liệu mẫu, lịch sử và tình huống biên; đối soát phiên bản cũ và mới ở cùng phạm vi.

**Contract:** khi đã xác minh các consumer trong phạm vi chuyển đổi không còn sử dụng giao diện cũ, thông báo và loại bỏ nó theo chính sách. Một view cũ có thể tiếp tục tồn tại nếu cần tương thích, nhưng phải có người sở hữu và ngày xem xét lại.

### 7.2. View tương thích có thể giúp nhưng không phải lúc nào cũng đủ

Nếu vẫn giữ bảng đầu đơn hoặc có thể tái dựng một dòng/đơn từ bảng mới, có thể cung cấp một **view tương thích**. Ví dụ logic SQL giả định với **order_header** giữ trạng thái và **fact_order_line** giữ số tiền đã phân bổ:

~~~sql
-- Logic minh họa; chỉ hợp lệ khi đã kiểm tra quan hệ và
-- tất cả dòng cần thiết của mỗi đơn đã có đủ.
WITH line_totals AS (
    SELECT
        order_id,
        SUM(net_line_amount_vnd) AS net_amount_vnd
    FROM fact_order_line
    GROUP BY order_id
)
SELECT
    h.order_id,
    h.store_id,
    h.completed_at,
    h.status,
    t.net_amount_vnd
FROM order_header AS h
LEFT JOIN line_totals AS t
  ON h.order_id = t.order_id;
~~~

**LEFT JOIN không tự biến NULL thành số 0.** Khi đơn có đầu đơn mà thiếu dòng hàng, **t.net_amount_vnd** có thể NULL và cần phát hiện như một ngoại lệ; thay bằng 0 chỉ khi hợp đồng nghiệp vụ xác nhận đơn đó có giá trị thật bằng 0.

View trên chỉ đủ tương thích nếu đáp ứng **mọi trường, kiểu, độ hạt, thời điểm chốt, điều kiện quyền và ngữ nghĩa** mà consumer cũ cần. Nếu thông tin cũ không còn có thể tái dựng chính xác, không nên giả vờ tương thích; phải tạo phiên bản metric/báo cáo khác và thông báo điểm đứt gãy chuỗi thời gian.

### 7.3. Không coi dual-write là bảo đảm nhất quán

Trong giai đoạn chuyển đổi, đôi khi cần cập nhật cả cấu trúc cũ và mới (**dual-write**). Cách này có thể giúp so sánh nhưng cũng phát sinh sai lệch khi một phía ghi thành công, phía kia thất bại. Nếu sử dụng, phải có **nguồn sự thật, cơ chế replay hoặc phục hồi và phép đối soát rõ ràng**.

Có thể thay dual-write bằng việc sinh hai giao diện dữ liệu từ **cùng một tầng chuẩn hóa**, nếu kiến trúc và hợp đồng nguồn cho phép. Không nên chọn phương án chỉ vì dễ triển khai trong một công cụ mà bỏ qua tính đúng của toàn luồng.

## 8. Kiểm thử hợp đồng, chất lượng và tác động trước khi công bố

### 8.1. Ma trận kiểm thử nhiều lớp

| Lớp | Nội dung kiểm thử | Ví dụ tiêu chí đạt |
|---|---|---|
| **Schema contract** | Cột, kiểu, nullability, khóa, đơn vị, tên và đường truy cập. | Báo cáo cũ truy vấn qua view tương thích mà không lỗi trường. |
| **Độ hạt và khóa** | Mỗi order_id duy nhất trong fact đầu đơn; mỗi line_id duy nhất trong fact dòng hàng. | 3 đơn, 5 dòng; không có line_id trùng. |
| **Khớp cấp đơn** | Tổng giá trị dòng của từng đơn bằng giá trị đơn theo quy tắc hợp lệ. | O101 1,2 triệu; O102 0,8 triệu; O103 0,6 triệu. |
| **Đối soát KPI** | So tổng tiền, đếm đơn, tỷ lệ, target và phân nhóm. | Toàn tập 2,6 triệu VND, 3 đơn, AOV ≈ 866.666,67 VND. |
| **Tính đúng lịch sử** | Cùng kỳ, múi giờ, mốc chốt, bản ghi muộn và điều chỉnh. | Tổng theo kỳ trước/sau chỉ khác khi có điều chỉnh đã giải thích. |
| **Quyền và bảo mật** | RLS, masking, quyền export, tài khoản làm mới. | Người dùng vùng A không thấy vùng B; refresh không đòi quyền quá rộng. |
| **Tích hợp công cụ** | DAX, Power Query, Tableau calculated field, LookML, Excel tham chiếu. | Các báo cáo được kiểm thử trong phạm vi đều cho số kỳ vọng. |
| **Hiệu năng** | Thời gian truy vấn, refresh, số dòng và chi phí sau thay đổi. | Đáp ứng SLA và giới hạn nguồn đã duyệt. |
| **Vận hành và khôi phục** | Job lỗi giữa batch, retry, checkpoint, rollback/restore. | Không công bố dữ liệu dở; quay về phiên bản hợp lệ. |

Không chỉ so **một tổng toàn công ty**. Hai lỗi khác chiều có thể triệt tiêu nhau. Cần kiểm tra theo **kỳ, cửa hàng, sản phẩm, trạng thái đơn** và một số khóa gốc có kết quả kỳ vọng độc lập.

### 8.2. Cảnh báo khi “schema không đổi nhưng ý nghĩa đổi”

Công cụ kiểm thử schema tự động có thể không phát hiện thay đổi ý nghĩa cột, ví dụ:

- Cột **order_date** từ ngày tạo đơn chuyển thành ngày thanh toán.
- Trường **net_amount_vnd** bắt đầu trừ hoàn tiền phát sinh ở kỳ khác.
- Tỷ lệ chuyển đổi dùng số người dùng thay vì số phiên làm mẫu số.
- **status = DONE** được dùng thay **COMPLETED**, còn bộ lọc chỉ chấp nhận trạng thái cũ.
- Bảng **dim_store** từ thuộc tính hiện tại chuyển thành lịch sử nhiều dòng/cửa hàng.

Với các trường hợp này, cần có **người sở hữu metric nghiệp vụ phê duyệt**, ví dụ đối chứng và kiểm tra biến động lịch sử. Chạy hết các phép kiểm tra kiểu dữ liệu vẫn chưa đủ.

### 8.3. Kiểm thử hồi quy bằng bộ dữ liệu chuẩn

Có thể lưu những tình huống mẫu đã được chủ dữ liệu xác nhận:

1. Một đơn có **hai dòng hàng** để phát hiện fanout.
2. Hai đơn khác nhau có **cùng số tiền** để chứng minh SUM(DISTINCT amount) không phải giải pháp.
3. Một đơn **không có dòng hàng** để xem LEFT JOIN và xử lý NULL.
4. Một đơn có **hoàn/chiết khấu cấp đơn** để kiểm tra phân bổ và kỳ ghi nhận.
5. Dòng dữ liệu đến **muộn hoặc đổi trạng thái** để đánh giá tính lại lịch sử.
6. Cửa hàng **chuyển vùng** để kiểm tra dimension lịch sử và lọc quyền.
7. Một người dùng hạn chế quyền và một bản export để xác nhận không lộ dữ liệu.

Tập mẫu cần có **kết quả kỳ vọng độc lập** được nghiệp vụ duyệt, không chỉ lấy kết quả hiện tại của dashboard làm chuẩn rồi tự xác nhận dashboard đúng.

## 9. Tác động riêng của Excel, Power BI, Tableau và Looker

| Công cụ | Điểm thường phụ thuộc vào schema | Cách kiểm tra khi thay đổi |
|---|---|---|
| **Excel** | Power Query steps, tên cột import, PivotTable, công thức tham chiếu, thứ tự cột của CSV. | Refresh thử từ bản dữ liệu mới; kiểm tra cột mất/đổi, tổng và file xuất cho người nhận. |
| **Power BI** | Power Query M, quan hệ mô hình, calculated columns, DAX measures, RLS, lịch refresh. | Thử model và refresh trên staging; xem ngữ cảnh lọc, cardinality, kết quả measure theo các chiều. |
| **Tableau** | Data source, relationships/joins, calculated fields, LOD expressions, extracts và lịch cập nhật. | Kiểm tra field mapping, extract, phép tổng hợp sau join và quyền dữ liệu. |
| **Looker** | LookML views/explores, dimension/measure, khóa chính, khai báo quan hệ, lịch nội dung. | Kiểm tra field bị đổi, fanout, bộ lọc, LookML validation và đối soát explore/dashboard. |

Một thay đổi warehouse có thể không phá truy vấn SQL trực tiếp nhưng khiến **extract cũ** tiếp tục hiển thị số khác với truy vấn live. Cần ghi rõ **dataset version, thời điểm refresh và mốc dữ liệu chốt** ở cả các hình thức phân phối.

Đừng mặc định công cụ BI sẽ tự xử lý fanout cho mọi phép tính. Những tính năng hỗ trợ quan hệ hoặc tổng hợp đúng phụ thuộc cấu hình khóa/quan hệ, cách viết metric và ngữ cảnh lọc. Người triển khai cần dùng phép kiểm thử cụ thể cho số liệu quan trọng.

## 10. Kế hoạch triển khai thay đổi có kiểm soát

### Bước 1 — Tạo yêu cầu thay đổi

Ghi **lý do kinh doanh**, cấu trúc trước/sau, ngày muốn áp dụng, phạm vi nguồn, dữ liệu lịch sử, target/KPI liên quan và người sở hữu. Một yêu cầu “đổi bảng để tối ưu truy vấn” vẫn cần mô tả hệ quả đối với báo cáo.

### Bước 2 — Phân loại và tìm phụ thuộc

Xác định thay đổi có thể **phá cú pháp, ngữ nghĩa, độ hạt, quyền, độ mới hoặc hiệu năng**. Truy lineage, metadata, code, refresh và chủ báo cáo; lập danh sách cả báo cáo không chạy hằng ngày.

### Bước 3 — Thống nhất data contract mới và phương án tương thích

Chốt khóa, độ hạt, tên/kiểu cột, logic tiền, kỳ ghi nhận, quy tắc loại trừ và phiên bản. Quyết định giữ view cũ, chuyển sang view mới, song song trong bao lâu và điều kiện ngừng phiên bản cũ.

### Bước 4 — Backfill và thử với dữ liệu thực tế được phép

Tải đủ lịch sử/partition cần dùng vào vùng thử được kiểm soát. Đối soát số khóa và số tiền từng kỳ, xử lý NULL/trùng, thay đổi trạng thái và lệch do đơn vị. Không nạp lại toàn bộ lịch sử nếu nguồn hoặc điều kiện sử dụng không cho phép.

### Bước 5 — Chuyển đổi consumer theo nhóm

Ưu tiên nhóm báo cáo có chủ sở hữu và bộ kiểm thử đầy đủ. Triển khai canary/pilot nếu có thể; đối chiếu bản cũ–mới **cùng dữ liệu tại cùng thời điểm**. Chuyển một dashboard nhưng vẫn để các export liên quan dùng nguồn sai phiên bản là chưa hoàn tất.

### Bước 6 — Chốt cổng công bố (*release gate*)

Chỉ công bố khi:

- Schema contract mới và các view tương thích đều đạt kiểm tra bắt buộc.
- KPI quan trọng đạt kết quả kỳ vọng, các sai lệch đã được giải thích/phê duyệt.
- Người sở hữu báo cáo xác nhận tình huống sử dụng, thời gian cập nhật và phân quyền.
- Có kế hoạch giám sát, thông báo người dùng và khôi phục nếu thay đổi gây lỗi.
- Những mục không đạt có **quyết định dừng hoặc xử lý có điều kiện rõ ràng**, không mặc định bỏ qua.

### Bước 7 — Giám sát và loại bỏ cấu trúc cũ

Sau phát hành, theo dõi lỗi query/refresh, trạng thái dữ liệu, thời gian chạy, lượng đọc của view cũ, phản hồi người dùng và các chỉ số bất thường. Chỉ xóa cấu trúc cũ khi hết thời hạn thông báo, có bằng chứng không còn consumer phụ thuộc trong phạm vi quản lý và có phương án truy vết số lịch sử.

## 11. Phương án khôi phục khi thay đổi gây lỗi

**Rollback cấu trúc** không luôn đơn giản như chạy lệnh đổi tên cột ngược lại: dữ liệu có thể đã chuyển kiểu mất chính xác, đổi độ hạt hoặc thay đổi quyền. Kế hoạch khôi phục cần phân biệt:

| Trường hợp | Phương án khả thi | Điều kiện |
|---|---|---|
| Lỗi view/semantic model | Chuyển consumer về định nghĩa/view phiên bản đã duyệt. | View cũ và dữ liệu nguồn vẫn đủ để trả kết quả. |
| Lỗi dữ liệu mới | Ngừng công bố phiên bản mới, phục hồi snapshot/checkpoint hợp lệ. | Có bản sao, kiểm soát phiên bản và quyền truy cập. |
| Backfill thiếu hoặc nhân dòng | Dừng chuyển đổi, sửa mapping, nạp lại idempotent rồi đối soát. | Có khóa/phiên bản và logic chạy lại an toàn. |
| Đổi kiểu làm mất giá trị | Khôi phục từ nguồn gốc/bản sao trước chuyển đổi và đánh giá lại kiểu. | Chưa xóa bằng chứng dữ liệu gốc. |
| Consumer đã nâng phiên bản | Có thể cần triển khai lại model/dashboard cũ hoặc giữ song song API/view. | Có gói triển khai và mẫu kiểm thử rollback. |
| Số sai đã đến người dùng | Thông báo phạm vi ảnh hưởng và bản thay thế, xem lại quyết định đã dùng số. | Có danh sách báo cáo/người nhận và dấu vết công bố. |

Nếu dữ liệu mới **không thể đảo ngược**, phải có phương án khôi phục từ **snapshot, bản xuất hợp lệ hoặc tái tạo từ nguồn**, đã được thử trước khi thay đổi lớn. Mục tiêu không chỉ “job chạy xanh” mà là **khôi phục độ tin cậy cho báo cáo**.

## 12. Quản trị thay đổi: vai trò, phiên bản và truyền thông

### 12.1. Ai chịu trách nhiệm?

| Vai trò | Trách nhiệm |
|---|---|
| **Chủ dữ liệu nguồn** | Thông báo thay đổi nguồn, xác nhận phạm vi/ý nghĩa dữ liệu và thời điểm hiệu lực. |
| **Data warehouse engineer** | Phân tích schema, xây migration/view, bảo đảm nạp và khôi phục được. |
| **Data steward/quản trị dữ liệu** | Kiểm tra chất lượng, khóa, dòng dữ liệu, hợp đồng và quy tắc lịch sử. |
| **Chủ metric/KPI nghiệp vụ** | Phê duyệt ý nghĩa số liệu, các phép đối chiếu và ngưỡng sai lệch được chấp nhận. |
| **Chủ semantic model/dashboard** | Cập nhật measure, quan hệ, bộ lọc, bản xuất và kiểm thử người dùng. |
| **Chủ vận hành báo cáo** | Điều phối lịch refresh, giám sát, cảnh báo và truyền thông sự cố. |
| **Người quyết định phát hành** | Chốt GO/NO-GO dựa trên bằng chứng theo thẩm quyền của tổ chức. |

Trách nhiệm có thể gộp ở nhóm nhỏ nhưng không nên để một thay đổi quan trọng **không có người phê duyệt ý nghĩa nghiệp vụ**.

### 12.2. Đặt phiên bản cho điều gì?

- **Schema version:** cấu trúc bảng/view, kiểu cột, khóa.
- **Transformation version:** quy tắc ETL/ELT, mapping, phân bổ và khử trùng.
- **Metric definition version:** tử số/mẫu số, tập bản ghi, kỳ ghi nhận và hướng đánh giá.
- **Dataset version/as-of:** phiên bản dữ liệu thực tế được công bố ở mốc nào.
- **Report/semantic model version:** bộ báo cáo đang sử dụng định nghĩa và dữ liệu nào.

Không có một con số phiên bản duy nhất nào luôn mô tả đầy đủ tất cả những lớp này. Nếu người dùng hỏi vì sao doanh thu tháng trước đổi, cần truy được **dữ liệu, quy tắc, thời điểm và báo cáo** cụ thể.

### 12.3. Thông báo thay đổi tới người dùng

Một thông báo ngắn nên nêu **cái gì đổi, vì sao, ai bị ảnh hưởng, ngày áp dụng, số liệu có đổi không, điểm đứt gãy trong chuỗi lịch sử, thời gian cần làm mới và cách gửi phản hồi**.

Ví dụ: “Từ kỳ chốt 01/12/2026, dữ liệu sản phẩm được tách thành bảng dòng hàng; KPI doanh thu cấp đơn giữ công thức và tổng đã đối soát. Báo cáo theo sản phẩm sẽ dùng số tiền phân bổ theo dòng. File xuất cũ tiếp tục có sẵn đến ngày chuyển đổi đã được duyệt.” Các thời điểm trên là **minh họa**, không phải lịch phát hành thực tế.

## 13. Mẫu hồ sơ yêu cầu và biên bản đánh giá tác động

~~~text
CHANGE_ID:
Người yêu cầu / ngày yêu cầu:
Lý do kinh doanh:
Dataset, bảng, view bị đổi:
Cấu trúc trước (schema, grain, keys, units, time semantics):
Cấu trúc sau (schema, grain, keys, units, time semantics):
Phân loại: additive / breaking / semantic / security / performance:
Phiên bản định nghĩa và ngày hiệu lực:
Nguồn dữ liệu, kỳ lịch sử, phương thức backfill:
Danh sách consumer trực tiếp và gián tiếp:
- semantic model / measures / joins
- dashboard / báo cáo Excel / CSV / API
- alert / scheduled jobs / phân quyền
Người sở hữu từng consumer:
Phương án tương thích và lịch deprecation:
Kiểm thử contract và kết quả kỳ vọng:
Baseline count, distinct key, sum, KPI, freshness:
Sai lệch được phép và người phê duyệt:
Kế hoạch migration/canary/rollback:
Tác động đến dữ liệu lịch sử, target và ngưỡng:
Kế hoạch thông báo người dùng:
GO / CONDITIONAL / NO-GO:
Người duyệt / thời điểm duyệt:
Kết quả theo dõi sau phát hành:
~~~

Các mục **chưa biết** phải được đánh dấu chưa xác nhận và giao người phụ trách. Không nên ghi “không ảnh hưởng” nếu chưa tìm đủ consumer hoặc chưa kiểm tra các phép tính quan trọng.

## 14. Các lỗi phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ tìm nơi tham chiếu tên cột | Bỏ qua metric sai nghĩa dù không lỗi câu lệnh. | Kiểm tra hợp đồng ngữ nghĩa, độ hạt, bộ lọc và kỳ. |
| Đổi grain nhưng giữ SUM/COUNT cũ | Nhân doanh thu và nhầm số dòng thành số đơn. | Xác định khóa, grain và công thức trên từng fact. |
| Dùng SUM(DISTINCT amount) để xử lý join trùng | Hai đơn có cùng tiền có thể bị gộp sai. | Sửa quan hệ/độ hạt; tổng hợp đúng theo khóa nghiệp vụ. |
| Đổi đơn vị mà giữ tên cột | Báo cáo sai 1.000 lần hoặc cộng lẫn tiền tệ. | Ghi đơn vị trong contract, đổi tên/version, kiểm tra giá trị mẫu. |
| Chỉ kiểm thử tổng toàn công ty | Lỗi phân bổ vùng/sản phẩm triệt tiêu nhau. | Kiểm tra theo khóa, kỳ, vùng và tập bản ghi biên. |
| Thêm cột rồi tin là “an toàn” | Auto-unpivot hoặc export SELECT * bất ngờ đổi cấu trúc. | Kiểm kê consumer và kiểm thử schema tự động. |
| Đổi kiểu bằng chuyển đổi mất chính xác | Số tiền tròn sai, tràn hoặc bị cắt. | Chọn precision/scale đúng và thử giá trị biên. |
| Xóa view cũ ngay khi phát hành | Excel/refresh ít dùng bất ngờ ngừng chạy. | Giữ giai đoạn chuyển tiếp và bằng chứng hết phụ thuộc. |
| Chỉ chuyển Power BI, bỏ quên file xuất | Người dùng nhận hai bộ số khác nhau. | Kiểm kê Excel/CSV/email/alert, chuyển theo kế hoạch. |
| Không phân biệt NULL và 0 | Dữ liệu chưa nhận bị hiểu là doanh thu bằng 0. | Có trạng thái đầy đủ và quy tắc xử lý NULL. |
| Không thử phân quyền sau migration | Người xem thấy dữ liệu ngoài phạm vi. | Kiểm thử RLS/masking/export với vai trò thực. |
| Không có rollback | Không thể phục hồi phiên bản đã duyệt khi đổi cấu trúc lỗi. | Duy trì snapshot/view cũ và diễn tập khôi phục phù hợp. |

## 15. Bài tập vận dụng: hợp nhất bảng đơn và dòng hàng

**Tình huống độc lập.** Một công ty triển khai warehouse mới. Bảng cũ **fact_order** có hai đơn hoàn tất, mỗi đơn là một dòng. Tất cả số tiền là **VND**, cùng kỳ chốt và không có hoàn tiền, thuế hay phí cần phân bổ:

| order_id | net_order_vnd |
|---|---:|
| K201 | 900.000 |
| K202 | 600.000 |

Bảng mới **fact_order_line** lưu số tiền đã phân bổ theo dòng hàng:

| order_id | line_id | net_line_vnd |
|---|---|---:|
| K201 | L1 | 400.000 |
| K201 | L2 | 500.000 |
| K202 | L3 | 100.000 |
| K202 | L4 | 200.000 |
| K202 | L5 | 300.000 |

Một báo cáo hiện dùng tổng **net_order_vnd** và **COUNT(*)** trên bảng đơn. Nhóm thay đổi muốn ghép bảng đầu đơn với dòng hàng để thêm bộ lọc sản phẩm. Đồng thời, nhà cung cấp dự định đổi tên cột **net_order_vnd** thành **net_order_thousand_vnd**, chứa giá trị **900** và **600** theo đơn vị **nghìn VND**.

### Yêu cầu

1. Cho biết **độ hạt** của hai bảng, số dòng mới và số đơn duy nhất.
2. Tính **tổng tiền đúng**, **AOV đúng** và **tổng tiền sai** nếu sau join 1:N vẫn SUM cột tiền ở đầu đơn.
3. Tính **chênh lệch tuyệt đối** và **tỷ lệ thổi phồng** của tổng tiền sai so với tổng tiền đúng.
4. Phân tích ít nhất **ba loại thay đổi** trong tình huống: đổi độ hạt, đổi tên/đơn vị và tác động đến phép đếm.
5. Nêu tối thiểu **bốn đối tượng phụ thuộc** phải kiểm tra và **năm phép kiểm thử** trước khi chuyển báo cáo.
6. Đề xuất một cách duy trì tương thích cho báo cáo cũ trong giai đoạn chuyển đổi. Có nên bỏ cột cũ ngay khi bảng mới đã nạp xong không?

### Gợi ý tự đối chiếu

1. **fact_order:** một dòng/đơn; **fact_order_line:** một dòng hàng. Bảng mới có **5 dòng**, gồm **2 đơn duy nhất**.
2. Tổng đúng = 900.000 + 600.000 = **1.500.000 VND**. AOV = 1.500.000 / 2 = **750.000 VND/đơn**. Join đầu đơn với các dòng làm K201 xuất hiện hai lần và K202 ba lần, nên tổng sai = 900.000 × 2 + 600.000 × 3 = **3.600.000 VND**.
3. Chênh tuyệt đối = 3.600.000 − 1.500.000 = **2.100.000 VND**; mức thổi phồng = 2.100.000 / 1.500.000 × 100% = **140%**.
4. **Độ hạt/khóa** đổi làm SUM đầu đơn và COUNT(*) mất ý nghĩa cũ. **Tên cột** đổi có thể khiến trường không còn tìm thấy. **Đơn vị** chuyển VND → nghìn VND: nếu lấy 900 + 600 = 1.500 mà coi là VND thì số sẽ thấp **1.000 lần**; phải quy đổi 1.500 × 1.000 = 1.500.000 VND và ghi rõ quy tắc.
5. Kiểm tra **semantic measure/KPI**, dashboard, Power Query/Excel extract, cảnh báo và job refresh; các phép thử có thể gồm kiểm tra schema, khóa duy nhất, số đơn, tổng theo từng order_id, tổng toàn kỳ, đơn vị tiền, phân quyền và thời gian cập nhật.
6. Giữ **fact_order hoặc view tương thích** cung cấp một dòng/đơn, tên cột và đơn vị VND như cũ trong khi thử báo cáo mới; thông báo lịch ngừng theo danh sách consumer. Không bỏ giao diện cũ chỉ vì bảng mới nạp xong; cần đối soát và xác nhận chuyển đổi.

## 16. Checklist trước khi chấp thuận thay đổi warehouse

- [ ] Đã mô tả chính xác **cấu trúc và ngữ nghĩa trước/sau**, bao gồm grain, keys, units và thời gian.
- [ ] Có chủ dữ liệu, chủ KPI và người quyết định GO/NO-GO rõ ràng.
- [ ] Đã tìm phụ thuộc trực tiếp/gián tiếp ở warehouse, semantic layer, dashboard, Excel/export, cảnh báo và job lịch.
- [ ] Đã phân loại thay đổi kỹ thuật, ngữ nghĩa, quyền và vận hành.
- [ ] Có **data contract** và phiên bản/ngày hiệu lực được phê duyệt.
- [ ] Đã đối soát số dòng, khóa, tổng tiền, tử số/mẫu số và kết quả KPI trên cùng tập/kỳ.
- [ ] Có kiểm thử tình huống biên: fanout, NULL, trùng khóa, dữ liệu đến muộn, đổi đơn vị và phân quyền.
- [ ] Có giai đoạn tương thích và kế hoạch chuyển từng consumer, không xóa cấu trúc cũ quá sớm.
- [ ] Lịch nạp/refresh và hiệu năng đáp ứng được hạn ra quyết định.
- [ ] Có bản khôi phục/snapshot, phương án rollback và khả năng chạy lại an toàn.
- [ ] Có thông báo cho người dùng về số liệu lịch sử, kỳ hiệu lực và kênh báo lỗi.
- [ ] Chỉ công bố phiên bản sau khi kiểm tra đạt và còn dấu vết phục vụ đối soát.

**Ghi nhớ:** Kiểm soát thay đổi kho dữ liệu không chỉ là giữ cho câu lệnh SQL tiếp tục chạy. Mục tiêu là bảo vệ **ý nghĩa chỉ số, tính đúng của phép tổng hợp, quyền truy cập và sự liên tục của quyết định kinh doanh**. Mọi thay đổi cấu trúc cần được truy vết qua các báo cáo phụ thuộc, kiểm thử trên số liệu có kết quả kỳ vọng, triển khai theo phiên bản và có phương án khôi phục trước khi loại bỏ giao diện cũ.
