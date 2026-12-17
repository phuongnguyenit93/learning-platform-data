# Chọn Connected Sheets với BigQuery khi bảng dữ liệu quá lớn để nhập trực tiếp

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Nhận biết khi nào nên dùng **Connected Sheets với BigQuery** thay vì nhập toàn bộ dữ liệu lớn vào một trang tính.
2. Phân biệt **kết nối trực tiếp**, bảng tổng hợp/view, truy vấn SQL tùy chỉnh và **extract** dữ liệu sang Google Sheets.
3. Thiết kế nguồn BigQuery phù hợp cho báo cáo: xác định mức hạt, chọn cột cần dùng, lọc theo kỳ, tận dụng partition và clustering.
4. Kết nối BigQuery với Sheets, tạo PivotTable/biểu đồ và làm mới kết quả theo quy trình có kiểm soát.
5. Quản lý quyền BigQuery, quyền chia sẻ spreadsheet, bảo mật dữ liệu, chi phí truy vấn và kiểm tra chất lượng trước khi công bố báo cáo **BUSINESS_INTELLIGENCE**.

## 1. Bài toán: dữ liệu đã vượt quá quy mô phù hợp với một spreadsheet

Một doanh nghiệp bán lẻ lưu dữ liệu giao dịch trong BigQuery. Bảng fact có hàng trăm triệu dòng bán hàng, nhiều năm lịch sử và hàng chục trường như mã đơn, cửa hàng, sản phẩm, số lượng, giá, giảm giá, kênh, trạng thái, thời điểm hạch toán và thông tin nguồn.

Nhóm kinh doanh vẫn muốn dùng Google Sheets để:

- Xem doanh thu theo tháng, cửa hàng và kênh.
- Lọc theo vùng hoặc nhóm sản phẩm.
- Tạo PivotTable, biểu đồ và bảng tổng hợp để chuẩn bị cuộc họp.
- Chia sẻ kết quả cho người quản lý và nhận nhận xét.

Nếu nhập toàn bộ dữ liệu thô vào một spreadsheet, người dùng có thể gặp giới hạn số ô, thời gian tải và tính toán chậm, file khó cộng tác và khó quản lý quyền. Việc tải một tập dữ liệu rất lớn về máy người dùng cũng tạo thêm bản sao dữ liệu và rủi ro chia sẻ.

**Connected Sheets** cho phép Google Sheets kết nối tới dữ liệu BigQuery để phân tích mà không cần nhập toàn bộ bảng nguồn vào các ô của spreadsheet. Các thao tác phân tích được hỗ trợ có thể gửi truy vấn tới BigQuery; kết quả tổng hợp được hiển thị trong Sheets. Người dùng vẫn có thể làm việc với PivotTable, biểu đồ và các công cụ bảng tính trong phạm vi tính năng được hỗ trợ.

Điểm cần hiểu: **BigQuery tiếp tục lưu và xử lý dữ liệu lớn; Sheets là giao diện phân tích và cộng tác**. Đây không phải cách biến một spreadsheet thành kho dữ liệu hoặc cho phép chỉnh sửa ngược từng giao dịch BigQuery từ ô tính.

## 2. Connected Sheets, nhập dữ liệu và Extract khác nhau thế nào?

| Cách làm | Dữ liệu nằm ở đâu? | Cách phân tích | Khi phù hợp |
|---|---|---|---|
| **Nhập/copy dữ liệu vào Sheets** | Các giá trị được đưa vào ô của spreadsheet | Công thức và PivotTable xử lý trong Sheets | Tập dữ liệu nhỏ, cần chỉnh sửa trực tiếp và không vượt giới hạn trang tính |
| **Connected Sheets trực tiếp với BigQuery** | Bảng nguồn tiếp tục nằm trong BigQuery; Sheets giữ kết nối và kết quả truy vấn theo tính năng hỗ trợ | PivotTable, bộ lọc, biểu đồ hoặc truy vấn được thực thi qua kết nối | Bảng lớn, cần phân tích dữ liệu trong BigQuery từ giao diện Sheets |
| **Custom SQL qua Connected Sheets** | Dữ liệu nguồn vẫn ở BigQuery; câu SQL định nghĩa tập dữ liệu trả về | BigQuery thực thi truy vấn; Sheets nhận kết quả được truy vấn | Cần lọc, nối hoặc tổng hợp theo logic nghiệp vụ trước khi phân tích |
| **Extract từ nguồn Connected Sheets** | Một tập kết quả được sao chép vào spreadsheet | Công thức và biểu đồ trong Sheets làm việc trên phần đã trích xuất | Cần một snapshot nhỏ để tính thêm, chia sẻ hoặc thao tác ngoại tuyến trong phạm vi cho phép |
| **View/bảng tổng hợp được chuẩn bị trong BigQuery** | Logic và/hoặc dữ liệu tổng hợp được quản lý trong BigQuery | Connected Sheets đọc lớp dữ liệu đã chuẩn hóa | Nhiều báo cáo cần dùng chung định nghĩa KPI và giảm truy vấn trên bảng thô |

**Extract không phải kết nối trực tiếp.** Khi trích xuất, kết quả được đưa vào spreadsheet và chịu quyền truy cập của spreadsheet. Không được giả định rằng chính sách truy cập ở BigQuery sẽ tiếp tục bảo vệ một bản sao dữ liệu đã được đưa vào file Sheets.

Tương tự, việc tạo một PivotTable từ nguồn Connected Sheets không có nghĩa toàn bộ bảng fact đã được nhập vào trang tính. Tuy nhiên, mỗi thao tác làm mới hoặc thay đổi phân tích có thể tạo truy vấn mới; cần kiểm soát chi phí và hiệu năng ở BigQuery.

## 3. Kiến trúc đề xuất cho báo cáo BI

Một luồng dữ liệu điển hình:

~~~mermaid
flowchart LR
    A["POS / ERP / CRM"] --> B["BigQuery: Raw"]
    B --> C["BigQuery: Staging và kiểm tra chất lượng"]
    C --> D["BigQuery: Curated fact/dimension"]
    D --> E["View hoặc truy vấn tổng hợp được quản lý"]
    E --> F["Connected Sheets"]
    F --> G["PivotTable / Chart / Filter"]
    G --> H["Báo cáo cho người quản lý"]
~~~

Các lớp có trách nhiệm riêng:

- **Raw:** lưu dữ liệu nhận từ nguồn và thông tin nạp, phục vụ truy vết.
- **Staging:** chuẩn hóa kiểu dữ liệu, mã, ngày, trạng thái và xử lý trùng/lỗi.
- **Curated:** mô hình fact/dimension có mức hạt và định nghĩa trường rõ ràng.
- **View hoặc bảng tổng hợp:** cung cấp tập trường đã được phép sử dụng và logic KPI dùng chung.
- **Connected Sheets:** cung cấp giao diện phân tích linh hoạt cho người dùng nghiệp vụ.

Không nên để mỗi người tự viết một công thức doanh thu khác nhau trên dữ liệu thô nếu doanh nghiệp đã có định nghĩa KPI được phê duyệt. Hãy đưa logic dùng chung vào view, bảng tổng hợp hoặc lớp ngữ nghĩa phù hợp, rồi để Sheets tập trung vào phân tích và trình bày.

## 4. Xác định khi nào Connected Sheets là lựa chọn phù hợp

### 4.1. Dấu hiệu nên dùng

- Bảng nguồn có nhiều dòng hơn mức thực tế nên đưa vào một spreadsheet.
- Dữ liệu cần được truy vấn theo nhiều kỳ, cửa hàng, sản phẩm hoặc kênh.
- Người dùng cần PivotTable/biểu đồ nhưng dữ liệu nguồn phải tiếp tục nằm trong BigQuery.
- Nhiều người cần phân tích cùng một nguồn đã được quản trị.
- Nhóm BI muốn giới hạn dữ liệu Sheets nhận được ở kết quả tổng hợp thay vì xuất toàn bộ chi tiết.
- Tổ chức đã có BigQuery, quy trình cấp quyền và người quản trị dữ liệu.

### 4.2. Dấu hiệu nên cân nhắc giải pháp khác

- Dữ liệu chỉ có vài trăm hoặc vài nghìn dòng, thao tác trực tiếp trong Sheets đơn giản hơn.
- Người dùng cần nhập hoặc sửa từng giao dịch nguồn; Connected Sheets không phải giao diện write-back cho bảng BigQuery.
- Báo cáo cần mô hình bảo mật, điều hướng và phân phối phức tạp; Power BI, Tableau hoặc Looker có thể phù hợp hơn.
- Người dùng không có quyền truy cập BigQuery và tổ chức không thể cấp quyền cần thiết.
- Truy vấn tương tác lặp lại có chi phí cao hoặc vượt quota; cần tối ưu mô hình, tạo bảng tổng hợp hoặc dùng dashboard có cache phù hợp.
- Dữ liệu nhạy cảm không thể được chia sẻ trong spreadsheet theo chính sách hiện hành.

**Không chọn Connected Sheets chỉ vì bảng có nhiều dòng.** Trước hết phải xác định ai cần xem, họ cần trả lời câu hỏi gì, dữ liệu nào được phép lộ ra và mỗi lần phân tích sẽ tốn bao nhiêu tài nguyên.

## 5. Chuẩn bị BigQuery trước khi kết nối

### 5.1. Xác định mức hạt và định nghĩa dữ liệu

Ví dụ bảng nguồn `curated.fact_sales_line` có mức hạt **một dòng sản phẩm trong một đơn hàng**:

| Trường | Kiểu BigQuery dự kiến | Ý nghĩa |
|---|---|---|
| `line_id` | STRING | Khóa duy nhất của dòng hàng |
| `order_id` | STRING | Khóa đơn; có thể lặp giữa các dòng |
| `order_date` | DATE | Ngày hạch toán theo lịch nghiệp vụ |
| `store_id` | STRING | Mã cửa hàng |
| `channel` | STRING | Online hoặc Store |
| `product_id` | STRING | Mã sản phẩm |
| `quantity` | NUMERIC | Số lượng |
| `net_amount_vnd` | NUMERIC | Doanh thu thuần dòng, có thể âm khi hoàn trả |
| `status` | STRING | POSTED, PENDING hoặc trạng thái đã quy định |

Trước khi tạo kết nối, phải thống nhất:

- Một dòng biểu thị giao dịch, dòng đơn hàng hay sự kiện gì?
- Doanh thu đã trừ giảm giá và hoàn trả chưa?
- Trạng thái nào được tính vào KPI đã ghi nhận?
- Ngày dùng để phân kỳ là ngày đặt hàng, ngày giao hàng hay ngày hạch toán?
- `order_id` có thể lặp không; số đơn phải dùng COUNT hay COUNT DISTINCT?
- Đơn vị tiền và múi giờ được quy định ra sao?

Nếu chưa thống nhất những điểm này, kết quả BigQuery có thể chạy nhanh nhưng vẫn không trả lời đúng câu hỏi kinh doanh.

### 5.2. Dùng partition và clustering có chủ đích

Với bảng fact lớn, có thể:

- **Partition theo ngày hạch toán** (`order_date`) để truy vấn một khoảng thời gian không phải đọc toàn bộ lịch sử khi thiết kế và bộ lọc phù hợp.
- **Cluster theo trường thường lọc hoặc nhóm** như `store_id`, `product_id` hoặc `channel`, tùy phân bố dữ liệu và workload.
- Chỉ chọn các cột cần thiết; tránh `SELECT *` trên bảng có nhiều trường lớn.
- Luôn đặt điều kiện kỳ trên cột partition khi báo cáo chỉ cần một số tháng.
- Tạo bảng tổng hợp hoặc materialized view khi cùng một phép tổng hợp được sử dụng thường xuyên và phù hợp với yêu cầu cập nhật.

Partition và clustering không tự làm mọi truy vấn rẻ hơn. BigQuery còn phụ thuộc thiết kế bảng, bộ lọc, phân bố dữ liệu, cách truy vấn và mô hình tính phí. Cần dùng dry run hoặc công cụ ước lượng bytes processed và kiểm tra lịch sử truy vấn thực tế.

### 5.3. Chọn table, view hay custom query

| Nguồn kết nối | Ưu điểm | Cần kiểm tra |
|---|---|---|
| **Table** | Truy cập bảng dữ liệu đã tồn tại | Có nhiều cột không cần thiết, mức hạt quá chi tiết hoặc chứa trường nhạy cảm không? |
| **View** | Tập trung logic lọc, đổi tên trường và KPI dùng chung | View có đọc nguồn đúng, có hiệu năng và quyền truy cập phù hợp không? |
| **Custom SQL** | Chủ động lọc kỳ, nối bảng, tổng hợp và định nghĩa output | SQL có lọc partition, không nhân dòng do JOIN và không đưa trường không cần thiết không? |
| **Bảng aggregate** | Kết quả đã tổng hợp, dễ tái sử dụng và có thể giảm lượng dữ liệu truy vấn | Lịch cập nhật, độ trễ, quy tắc tổng hợp và quyền đọc có rõ không? |

Với người dùng nghiệp vụ, **view đã được quản trị** hoặc **bảng tổng hợp được phê duyệt** thường dễ duy trì hơn việc mỗi spreadsheet có một bản SQL riêng.

## 6. Kết nối Google Sheets với BigQuery

Tên menu có thể thay đổi theo phiên bản giao diện, loại tài khoản và chính sách Google Workspace. Luồng phổ biến:

1. Mở một Google Sheets mới hoặc workbook được dùng cho báo cáo.
2. Chọn **Data → Data connectors → Connect to BigQuery** (nếu tính năng được bật cho tài khoản).
3. Chọn project và nguồn dữ liệu được phép truy cập.
4. Chọn table/view hoặc cung cấp truy vấn SQL tùy chỉnh nếu luồng kết nối hỗ trợ.
5. Xem trước trường, kiểu dữ liệu và phạm vi kết quả.
6. Tạo PivotTable hoặc bảng phân tích được kết nối.
7. Thêm trường vào Rows, Columns, Values và bộ lọc; kiểm tra phép tổng hợp.
8. Tạo biểu đồ hoặc các góc nhìn phục vụ quyết định.
9. Thiết lập và kiểm thử thao tác refresh theo quy trình vận hành.

Nếu không thấy mục Data connectors hoặc BigQuery, kiểm tra khả năng sử dụng của phiên bản/tài khoản Workspace, chính sách quản trị viên và quyền BigQuery. Không nên tự suy luận rằng tài khoản có Google Sheets đồng nghĩa đã có quyền Connected Sheets.

### 6.1. Bắt đầu bằng một tập dữ liệu nhỏ và có kiểm soát

Không bắt đầu bằng toàn bộ bảng fact hàng trăm triệu dòng. Hãy thử:

- Một view hoặc custom query chỉ trả các trường cần dùng.
- Một khoảng thời gian ngắn đã chốt.
- Một vài cửa hàng đại diện.
- Một bộ chỉ số đã có số đối soát độc lập.

Sau khi kết quả khớp, mở rộng kỳ hoặc phạm vi. Cách này giúp phát hiện lỗi kiểu dữ liệu, quyền và logic trước khi truy vấn lớn.

## 7. Ví dụ SQL: tổng hợp doanh thu trước khi đưa vào Sheets

### 7.1. Tình huống mẫu

Giả sử bảng `curated.fact_sales_line` có hàng trăm triệu dòng. Người quản lý chỉ cần doanh thu đã ghi nhận theo tháng và cửa hàng trong năm 2026. Dữ liệu có thể chứa:

- Nhiều dòng hàng cho một đơn.
- Giao dịch POSTED và PENDING.
- Khoản hoàn trả có giá trị âm.
- Ngày hạch toán được lưu bằng DATE.

SQL BigQuery Standard SQL:

~~~sql
SELECT
  FORMAT_DATE('%Y-%m', order_date) AS month_key,
  store_id,
  SUM(net_amount_vnd) AS net_revenue_vnd,
  COUNT(DISTINCT order_id) AS order_count,
  COUNT(*) AS sales_line_count
FROM `my_project.curated.fact_sales_line`
WHERE order_date >= DATE '2026-01-01'
  AND order_date < DATE '2027-01-01'
  AND status = 'POSTED'
GROUP BY month_key, store_id
ORDER BY month_key, store_id;
~~~

Trong môi trường thực tế, thay `my_project` bằng project được quản trị; không dùng tên project minh họa như thể đó là project thật.

Truy vấn này:

1. Chỉ lấy trường cần phân tích.
2. Lọc theo khoảng ngày trên `order_date` để tận dụng partition nếu bảng được partition theo trường này.
3. Chỉ lấy trạng thái POSTED.
4. Cộng doanh thu thuần, giữ nguyên khoản âm hợp lệ.
5. Đếm đơn duy nhất bằng `COUNT(DISTINCT order_id)` vì một đơn có thể có nhiều dòng hàng.
6. Đếm dòng hàng riêng để hỗ trợ kiểm soát mức hạt.

### 7.2. Không đếm đơn bằng COUNT(*) khi mức hạt là dòng hàng

Nếu một đơn O101 có ba dòng sản phẩm, `COUNT(*)` đóng góp **3 dòng**, còn `COUNT(DISTINCT order_id)` đóng góp **1 đơn**. Hai chỉ tiêu trả lời hai câu hỏi khác nhau.

Đối với KPI doanh thu, `SUM(net_amount_vnd)` chỉ đúng nếu trường đã được định nghĩa là **doanh thu thuần ở cấp dòng**, không phải đơn giá hoặc tổng đơn bị lặp trên từng dòng.

### 7.3. Nếu cần phân tích theo kênh

Thêm `channel` vào kết quả:

~~~sql
SELECT
  FORMAT_DATE('%Y-%m', order_date) AS month_key,
  store_id,
  channel,
  SUM(net_amount_vnd) AS net_revenue_vnd,
  COUNT(DISTINCT order_id) AS order_count
FROM `my_project.curated.fact_sales_line`
WHERE order_date >= DATE '2026-11-01'
  AND order_date < DATE '2026-12-01'
  AND status = 'POSTED'
GROUP BY month_key, store_id, channel
ORDER BY store_id, channel;
~~~

Không JOIN dimension chỉ để lấy tên nếu JOIN có thể nhân dòng do khóa không duy nhất. Nếu cần tên cửa hàng, kiểm tra bảng dimension có đúng **một bản ghi cho mỗi store_id trong phạm vi hiệu lực** hoặc dùng view đã kiểm chứng.

## 8. Dữ liệu giả định để đối soát kết quả

Để người học có thể tự kiểm tra kết quả truy vấn, dùng bộ dữ liệu nhỏ sau. Đây là **dữ liệu giả định minh họa**, không phải bảng BigQuery thực. Đơn vị tiền là VND; mỗi dòng là một đơn trong ví dụ đơn giản này.

| OrderID | Ngày hạch toán | Store | Channel | NetRevenueVND | Status |
|---|---|---|---|---:|---|
| O101 | 01/11/2026 | A | Online | 120.000.000 | POSTED |
| O102 | 02/11/2026 | A | Store | 80.000.000 | POSTED |
| O103 | 03/11/2026 | B | Online | 200.000.000 | POSTED |
| O104 | 04/11/2026 | B | Store | 150.000.000 | POSTED |
| O105 | 05/11/2026 | C | Online | 300.000.000 | POSTED |
| O106 | 06/11/2026 | C | Store | 100.000.000 | POSTED |
| O107 | 07/11/2026 | A | Online | **−20.000.000** | POSTED |
| O108 | 08/11/2026 | B | Online | 50.000.000 | PENDING |
| O109 | 01/12/2026 | A | Online | 90.000.000 | POSTED |
| O110 | 02/12/2026 | C | Store | 110.000.000 | POSTED |

### 8.1. Kết quả tháng 11 đã ghi nhận

Chỉ lấy POSTED và ngày từ 01/11 đến trước 01/12:

| Store | Doanh thu tháng 11 (VND) | Số đơn |
|---|---:|---:|
| A | 120.000.000 + 80.000.000 − 20.000.000 = **180.000.000** | 3 |
| B | 200.000.000 + 150.000.000 = **350.000.000** | 2 |
| C | 300.000.000 + 100.000.000 = **400.000.000** | 2 |
| **Tổng** | **930.000.000** | **7** |

O108 là PENDING nên **50.000.000 VND không nằm trong doanh thu đã ghi nhận**. Khoản hoàn O107 có dấu âm và phải được giữ trong tổng thuần.

### 8.2. Kết quả tháng 12 và tổng hai tháng

| Store | Doanh thu tháng 12 (VND) | Số đơn |
|---|---:|---:|
| A | **90.000.000** | 1 |
| C | **110.000.000** | 1 |
| **Tổng tháng 12** | **200.000.000** | **2** |

Tổng POSTED cả hai tháng:

~~~text
Tháng 11 = 930.000.000 VND
Tháng 12 = 200.000.000 VND
Tổng     = 1.130.000.000 VND

Số đơn POSTED = 7 + 2 = 9
Số dòng nguồn = 10
Số dòng PENDING = 1
~~~

Nếu cộng cả PENDING, tổng sẽ thành **1.180.000.000 VND**. Đây là tổng khác phạm vi, không phải tổng đúng cho KPI doanh thu đã ghi nhận.

### 8.3. SQL cho ví dụ nhỏ

~~~sql
SELECT
  FORMAT_DATE('%Y-%m', order_date) AS month_key,
  store,
  SUM(net_revenue_vnd) AS net_revenue_vnd,
  COUNT(DISTINCT order_id) AS order_count
FROM `my_project.curated.sales_example`
WHERE order_date >= DATE '2026-11-01'
  AND order_date < DATE '2027-01-01'
  AND status = 'POSTED'
GROUP BY month_key, store
ORDER BY month_key, store;
~~~

Khi tạo PivotTable trong Connected Sheets, có thể đặt `month_key` vào Columns hoặc Rows, `store` vào Rows, `net_revenue_vnd` vào Values với phép **SUM**, và `order_count` vào Values nếu nguồn trả sẵn chỉ số phù hợp. Nếu dữ liệu đã được tổng hợp trong SQL, không được cộng lặp một giá trị đếm đơn ở cấp nhóm qua một phép JOIN làm nhân dòng.

## 9. Tạo PivotTable và biểu đồ trong Connected Sheets

Sau khi kết nối một bảng/view hoặc truy vấn đã được kiểm tra:

1. Chọn nguồn dữ liệu kết nối và tạo **Pivot table** theo tùy chọn Connected Sheets.
2. Đưa `month_key` vào Columns hoặc bộ lọc; đưa `store` vào Rows.
3. Đưa `net_revenue_vnd` vào Values và xác nhận phép tổng hợp là **SUM**.
4. Đưa `order_count` vào Values nếu nguồn có trường đếm đã được định nghĩa đúng; chọn cách tổng hợp phù hợp với mức hạt kết quả.
5. Lọc tháng 11/2026, đối chiếu tổng **930.000.000 VND** và 7 đơn.
6. Tạo biểu đồ cột so doanh thu A/B/C; tiêu đề và trục thể hiện rõ đơn vị VND, kỳ và trạng thái.
7. Thêm bộ lọc hoặc slicer nếu được hỗ trợ trong cấu hình Connected Sheets; kiểm tra từng trạng thái lọc có cho kết quả đúng.
8. Làm mới dữ liệu theo lịch và kiểm tra mốc dữ liệu mới nhất trước khi gửi báo cáo.

### 9.1. Chọn đúng phép tổng hợp

| Trường | Cách tổng hợp dự kiến | Cảnh báo |
|---|---|---|
| `net_revenue_vnd` ở mức dòng giao dịch | SUM | Giữ khoản âm hợp lệ; không dùng COUNT |
| `order_id` ở mức dòng | COUNT DISTINCT nếu cần số đơn | COUNT thường đếm số dòng, có thể đếm trùng đơn |
| `sales_line_count` đã tổng hợp theo tháng/cửa hàng | SUM nếu mỗi nhóm là phân vùng không chồng lặp | Không cộng nếu kết quả bị lặp qua JOIN |
| `month_key` | Nhóm/lọc | Không cộng như số |
| `store`, `channel` | Rows/Columns/Filter | Chuẩn hóa mã và nhãn trước khi nhóm |

Nếu nguồn là **bảng tổng hợp đã nhóm theo tháng/cửa hàng**, một PivotTable tiếp tục nhóm theo tháng và cộng doanh thu có thể hợp lệ nếu các nhóm không chồng lặp. Nhưng nếu trường `order_count` là số đơn đã đếm ở nhiều nhóm chồng lặp, cộng lại có thể đếm một đơn nhiều lần. Cần hiểu mức hạt của từng cột đầu ra.

### 9.2. Làm mới và độ mới dữ liệu

Connected Sheets cung cấp thao tác làm mới nguồn dữ liệu/kết quả kết nối; lịch và khả năng tự động làm mới phụ thuộc loại kết nối, cấu hình và chính sách tổ chức. Khi báo cáo quan trọng, cần:

- Biết lần nạp thành công gần nhất ở BigQuery.
- Biết thời điểm chốt dữ liệu nghiệp vụ (cutoff).
- Biết lần truy vấn hoặc refresh Connected Sheets.
- Thử refresh sau khi nguồn có bản ghi mới để xác nhận quy trình.
- Ghi nhãn kỳ, thời điểm và trạng thái dữ liệu trên báo cáo.

**Thời điểm refresh Sheets không nhất thiết bằng thời điểm dữ liệu nguồn được chốt.** Một kết nối vừa refresh có thể vẫn đọc dữ liệu nguồn chỉ được nạp đến ngày hôm trước.

## 10. Quyền truy cập và bảo mật

### 10.1. Quyền Google Sheets và quyền BigQuery là hai lớp

Người dùng cần quyền mở spreadsheet theo vai trò Viewer/Commenter/Editor phù hợp. Để truy vấn hoặc làm mới dữ liệu BigQuery, họ còn cần quyền BigQuery tương ứng theo cơ chế xác thực và cấu hình kết nối của tổ chức.

Một cấu hình quyền tối thiểu thường cần xem xét:

- Quyền tạo/chạy truy vấn job trong project thanh toán hoặc project chạy truy vấn; vai trò BigQuery Job User (`roles/bigquery.jobUser`) là một ví dụ thường dùng cho nhiệm vụ này.
- Quyền đọc bảng/view được phép; BigQuery Data Viewer (`roles/bigquery.dataViewer`) có thể được cấp ở phạm vi dataset hoặc tài nguyên phù hợp.
- Nếu người dùng cần tạo view, bảng hoặc thay đổi dữ liệu, đó là quyền khác và không nên tự động cấp chỉ vì họ dùng Connected Sheets.

**Vai trò cụ thể phải được quản trị viên xác minh theo cách kết nối, quyền truy cập dữ liệu, API và chính sách tổ chức.** Không cấp quyền Owner hoặc Editor toàn project chỉ để người dùng xem một báo cáo.

### 10.2. Xác định danh tính truy vấn

Khi thiết kế Connected Sheets, cần làm rõ truy vấn chạy theo danh tính/quyền nào trong cấu hình đang dùng. Không giả định:

- Có quyền mở spreadsheet là tự động có quyền đọc BigQuery.
- Người tạo kết nối cấp quyền thay cho tất cả người dùng trong mọi tình huống.
- Người xem spreadsheet luôn có thể refresh nguồn.

Hãy kiểm thử bằng tài khoản thực tế đại diện cho từng nhóm. Xác minh người chỉ được xem báo cáo có cần quyền BigQuery hay chỉ được xem kết quả đã công bố, và quyền đó có đúng với thiết kế dữ liệu không.

### 10.3. Row-level security và dữ liệu trích xuất

BigQuery có thể áp dụng các cơ chế quản trị như **row access policies**, **column-level security**, policy tags hoặc authorized views. Nếu báo cáo cần giới hạn người dùng theo vùng, cửa hàng hoặc trường dữ liệu, nên đặt kiểm soát tại nguồn hoặc lớp view được quản trị, đồng thời kiểm thử bằng danh tính người dùng thực.

Tuy nhiên:

- Filter trong PivotTable hoặc filter view trong Sheets không phải cơ chế phân quyền theo dòng.
- Ẩn tab hoặc bảo vệ range không thay thế quyền BigQuery hay quyền chia sẻ file.
- Khi dùng **Extract**, dữ liệu đã trích xuất trở thành nội dung trong spreadsheet; người có quyền xem spreadsheet có thể xem phần dữ liệu đó theo quyền file.
- Chính sách ở BigQuery không tự thu hồi những bản sao đã được xuất ra ngoài trước đó.

Nếu quản lý vùng Bắc không được xem dữ liệu Nam, hãy tạo view hoặc tập dữ liệu đầu ra đã giới hạn đúng phạm vi, hoặc dùng cơ chế bảo mật phù hợp. Không chia sẻ một extract chứa cả Bắc và Nam rồi dựa vào slicer để che một vùng.

## 11. Chi phí, quota và hiệu năng truy vấn

Connected Sheets giúp tránh đưa toàn bộ dữ liệu lớn vào spreadsheet, nhưng **không làm cho truy vấn BigQuery miễn phí hoặc không giới hạn**. Chi phí và hiệu năng phụ thuộc mô hình tính phí, bytes processed, slots, cache, cấu trúc bảng, cách viết SQL và số lần truy vấn.

### 11.1. Những nguyên tắc giảm chi phí

1. **Lọc partition:** nếu bảng partition theo `order_date`, luôn lọc trực tiếp khoảng ngày phù hợp.
2. **Chọn trường cần thiết:** không dùng `SELECT *` nếu chỉ cần cửa hàng, tháng, doanh thu và số đơn.
3. **Tổng hợp trước khi đưa lên Sheets:** không kéo hàng triệu dòng chi tiết nếu quản lý chỉ cần một bảng theo tháng/cửa hàng.
4. **Dùng view/bảng tổng hợp được quản trị:** tránh để mỗi workbook chạy một truy vấn gần giống nhưng khác định nghĩa.
5. **Tận dụng clustering:** lọc theo các trường phù hợp với thiết kế cluster; đo hiệu quả thực tế.
6. **Kiểm tra truy vấn trước khi chạy lớn:** dùng dry run/ước lượng bytes processed trong BigQuery khi thích hợp.
7. **Giảm refresh không cần thiết:** quy định lịch và người chịu trách nhiệm; tránh nhiều người refresh liên tục cùng một báo cáo.
8. **Theo dõi lịch sử và chi phí:** dùng công cụ giám sát BigQuery để xem query nào tiêu thụ nhiều tài nguyên.

### 11.2. Vì sao không nên pivot trực tiếp toàn bộ fact?

Nếu quản lý chỉ cần 36 tổ hợp **12 tháng × 3 vùng**, truy vấn tổng hợp ở BigQuery có thể trả một tập nhỏ. Đưa toàn bộ 300 triệu dòng giao dịch vào Sheets vừa không cần thiết vừa có thể vượt giới hạn bảng tính.

Hãy thiết kế dữ liệu theo **câu hỏi cần trả lời**:

| Câu hỏi | Dữ liệu nên đưa vào Sheets |
|---|---|
| Doanh thu theo tháng/cửa hàng | Một dòng cho mỗi tháng và cửa hàng |
| Doanh thu theo ngày/kênh | Một dòng cho mỗi ngày và kênh trong phạm vi |
| Top sản phẩm tháng hiện tại | Danh sách sản phẩm và chỉ số cần xếp hạng, đã lọc kỳ |
| Kiểm tra một số giao dịch cụ thể | Tập chi tiết nhỏ theo mã hoặc khoảng thời gian, chỉ khi có quyền |

### 11.3. Quota và giới hạn

Connected Sheets, BigQuery và Google Sheets đều có giới hạn theo sản phẩm, loại tài khoản, cấu hình và thời điểm. Giới hạn có thể áp dụng cho kích thước kết quả, số lần refresh, thời gian truy vấn, tài nguyên xử lý hoặc dung lượng spreadsheet.

Không nên dựa vào một con số giới hạn cũ trong tài liệu nội bộ nếu chưa xác minh. Trước khi phát hành, kiểm tra **giới hạn hiện hành của Google Workspace/Connected Sheets và BigQuery** cho đúng tài khoản, region, project và loại kết nối đang dùng.

## 12. Vận hành và cộng tác với Connected Sheets

Một quy trình báo cáo có thể tổ chức như sau:

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu dữ liệu | Định nghĩa trường, trạng thái, kỳ và chất lượng nguồn |
| BigQuery/Data Engineer | Nạp dữ liệu, mô hình fact/dimension, partition, view và theo dõi hiệu năng |
| BI Analyst | Viết SQL/định nghĩa KPI, kiểm thử số liệu, thiết kế Connected Sheets |
| Người quản lý nghiệp vụ | Xác nhận ý nghĩa chỉ số, phạm vi và quyết định cần hỗ trợ |
| Workspace/Cloud Admin | Cấp quyền, chính sách chia sẻ và kiểm soát bảo mật |

### 12.1. Tách nguồn, đầu ra và ghi chú

- Giữ logic chuẩn trong BigQuery view hoặc bảng aggregate.
- Spreadsheet báo cáo chỉ chứa các trường cần cho phân tích.
- Ghi rõ nguồn BigQuery, tên view/bảng, kỳ dữ liệu và thời điểm refresh.
- Tách bảng ghi chú/phản hồi khỏi vùng kết quả kết nối nếu thao tác nhập liệu có thể xung đột.
- Không cho nhiều người chỉnh sửa cấu trúc kết nối nếu họ chỉ cần xem.

### 12.2. Khi cần trích xuất dữ liệu

Extract phù hợp nếu người dùng cần thao tác trên một tập kết quả nhỏ hoặc tạo công thức ngoài khả năng của kết nối trực tiếp. Trước khi trích xuất:

1. Lọc đúng kỳ và phạm vi.
2. Chỉ chọn các cột cần thiết.
3. Kiểm tra dữ liệu nhạy cảm và quyền chia sẻ spreadsheet.
4. Ghi thời điểm trích xuất và nguồn.
5. Xác định cách refresh hoặc thay thế extract khi dữ liệu nguồn thay đổi.
6. Thu hồi hoặc xóa bản trích xuất khi hết mục đích sử dụng theo chính sách lưu trữ.

**Không xem extract là bản sao tự đồng bộ theo thời gian thực.** Phải xác định lịch cập nhật và ai chịu trách nhiệm kiểm tra độ mới.

## 13. Checklist nghiệm thu Connected Sheets

### Dữ liệu và mô hình

- [ ] Đã xác định mức hạt của bảng nguồn.
- [ ] Trạng thái POSTED/PENDING và cách xử lý hoàn trả đã được định nghĩa.
- [ ] Kiểu ngày, tiền, khóa và đơn vị được chuẩn hóa.
- [ ] JOIN không nhân dòng; khóa dimension duy nhất theo quy tắc.
- [ ] View/SQL chỉ trả trường cần thiết và phạm vi được phép.
- [ ] Partition/clustering phù hợp với truy vấn thực tế.

### Kết nối và báo cáo

- [ ] Tài khoản có quyền BigQuery phù hợp và kết nối đúng project/dataset.
- [ ] PivotTable dùng đúng phép SUM/COUNT DISTINCT theo mức hạt.
- [ ] Kết quả khớp số đối soát độc lập.
- [ ] Khoản âm và trạng thái chưa ghi nhận được xử lý đúng.
- [ ] Biểu đồ ghi rõ đơn vị, kỳ và trạng thái.
- [ ] Refresh đã được thử với dữ liệu mới.

### Quyền và vận hành

- [ ] Quyền spreadsheet và BigQuery được rà soát riêng.
- [ ] Danh tính thực thi truy vấn đã được xác nhận.
- [ ] Row/column security được thử bằng tài khoản đại diện.
- [ ] Extract chỉ chứa dữ liệu được phép chia sẻ.
- [ ] Chi phí/bytes processed và tần suất refresh đã được xem xét.
- [ ] Có chủ sở hữu nguồn, chủ sở hữu báo cáo và lịch rà soát quyền.

## 14. Bài thực hành: chọn Connected Sheets cho bảng fact lớn

Một doanh nghiệp có bảng BigQuery `curated.fact_sales_line` với **180 triệu dòng** trong 3 năm. Bảng có các trường `line_id`, `order_id`, `order_date`, `store_id`, `region`, `channel`, `product_id`, `net_amount_vnd` và `status`. Bảng được partition theo `order_date` và cluster theo `store_id`, `product_id`. Doanh thu thuần đã trừ chiết khấu; khoản hoàn hợp lệ mang giá trị âm. Một đơn có thể có nhiều dòng hàng.

Người quản lý cần:

- Báo cáo 12 tháng gần nhất theo tháng và vùng.
- Xem doanh thu thuần và số đơn duy nhất.
- Chỉ tính dòng `POSTED`.
- Không cần sửa dữ liệu giao dịch.
- Chia sẻ kết quả cho nhóm quản lý vùng; mỗi vùng chỉ được xem dữ liệu trong phạm vi được phê duyệt.

**Yêu cầu:**

1. Giải thích vì sao nhập toàn bộ 180 triệu dòng vào Sheets không phù hợp; đề xuất luồng Connected Sheets.
2. Viết SQL BigQuery lọc 12 tháng đã xác định, chỉ chọn trường cần thiết, tổng hợp theo tháng và vùng, tính doanh thu và số đơn duy nhất.
3. Nêu vì sao phải dùng `COUNT(DISTINCT order_id)` thay cho `COUNT(*)` để đếm đơn.
4. Đề xuất partition/clustering và cách kiểm tra bytes processed trước khi chạy.
5. Phân biệt kết nối trực tiếp với extract; khi nào extract có thể tạo rủi ro chia sẻ dữ liệu?
6. Đề xuất quyền BigQuery và quyền spreadsheet theo nguyên tắc tối thiểu; giải thích vì sao Viewer trên Sheets không tự cấp quyền truy vấn BigQuery.
7. Nêu cách bảo đảm quản lý vùng Bắc không xem được dữ liệu Nam; filter view có đủ không?
8. Thiết kế ít nhất năm phép đối soát trước khi công bố và cách ghi thời điểm chốt dữ liệu.

### Gợi ý tự đối chiếu

- **180 triệu dòng** là bảng fact lớn; Sheets chỉ nên nhận kết quả đã lọc/tổng hợp hoặc một extract nhỏ. Dữ liệu thô tiếp tục được lưu và xử lý trong BigQuery.
- SQL mẫu:

~~~sql
SELECT
  FORMAT_DATE('%Y-%m', order_date) AS month_key,
  region,
  SUM(net_amount_vnd) AS net_revenue_vnd,
  COUNT(DISTINCT order_id) AS order_count,
  COUNT(*) AS sales_line_count
FROM `my_project.curated.fact_sales_line`
WHERE order_date >= DATE '2025-12-01'
  AND order_date < DATE '2026-12-01'
  AND status = 'POSTED'
GROUP BY month_key, region
ORDER BY month_key, region;
~~~

- `COUNT(*)` đếm dòng hàng; `COUNT(DISTINCT order_id)` đếm đơn không trùng trong từng nhóm. Nếu một đơn có nhiều dòng, hai số khác nhau.
- Partition theo `order_date` để lọc kỳ; clustering theo `region/store_id/product_id` tùy truy vấn thường dùng và phân bố dữ liệu. Kiểm tra dry run/bytes processed và lịch sử query.
- Kết nối trực tiếp phù hợp khi cần tương tác với BigQuery; extract tạo bản sao kết quả trong spreadsheet, nên người có quyền xem file có thể xem phần đã trích xuất.
- Người truy vấn cần quyền chạy job và đọc view/table theo chính sách BigQuery; spreadsheet Viewer chỉ cấp quyền mở file, không tự cấp quyền BigQuery. Vai trò cụ thể cần admin xác minh theo cách xác thực kết nối.
- Filter view không phải row-level security. Dùng view/đầu ra riêng đã giới hạn vùng hoặc nền tảng có cơ chế RLS; kiểm thử bằng tài khoản quản lý Bắc và Nam.
- Phép đối soát: số dòng nguồn trong kỳ; số POSTED/PENDING; tổng doanh thu có dấu âm; số đơn distinct; tổng theo vùng cộng về tổng chung; so với báo cáo đã phê duyệt; kiểm tra không nhân dòng sau JOIN; xác nhận cutoff, lần nạp BigQuery và lần refresh Sheets.

## Ghi nhớ

**Khi bảng dữ liệu quá lớn để nhập trực tiếp, hãy để BigQuery lưu và xử lý dữ liệu, còn Connected Sheets cung cấp giao diện phân tích cho người dùng nghiệp vụ.** Chọn table/view hoặc SQL đã được quản trị, lọc partition và chỉ trả các trường cần thiết, rồi tạo PivotTable/biểu đồ trên kết quả. Kết nối trực tiếp khác với extract; quyền BigQuery khác quyền chia sẻ spreadsheet; chi phí truy vấn và thời điểm refresh phải được kiểm soát. Khi mức hạt, định nghĩa KPI, bảo mật và tổng kiểm soát đều rõ ràng, Connected Sheets có thể hỗ trợ báo cáo BI linh hoạt mà không biến một bảng tính thành nơi chứa toàn bộ dữ liệu thô.
