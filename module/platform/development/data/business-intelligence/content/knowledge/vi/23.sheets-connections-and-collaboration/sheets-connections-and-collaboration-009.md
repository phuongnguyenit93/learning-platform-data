# Kiểm soát quyền, bộ lọc, chi phí và lịch cập nhật của Connected Sheets

Một nhóm kinh doanh dùng Google Sheets để xem doanh số từ BigQuery. Nhân viên phân tích cần truy vấn chi tiết theo ngày và kênh; quản lý chỉ cần tổng hợp theo vùng; bộ phận tài chính được xem số liệu đã chốt; còn người cộng tác bên ngoài chỉ được xem một báo cáo đã tổng hợp. Nếu chỉ chia sẻ một tệp Sheets rồi cho mọi người tự lọc và làm mới, nhóm có thể vô tình để lộ dữ liệu ngoài phạm vi, chạy truy vấn quá rộng hoặc trình bày số liệu đã cũ như dữ liệu mới nhất.

**Connected Sheets** giúp Google Sheets làm việc với dữ liệu từ nguồn như **BigQuery** và **Looker**. Người dùng có thể tạo bảng tổng hợp, PivotTable, biểu đồ và phân tích trong giao diện bảng tính trong khi dữ liệu nguồn vẫn được quản lý ở hệ thống kết nối. Nhưng Connected Sheets không tự thay thế quản trị quyền truy cập, quản lý chi phí truy vấn hoặc quy trình làm mới dữ liệu.

Trong chương **Kết nối và cộng tác Sheets** của mô-đun **Business Intelligence (BI)**, bài này hướng dẫn kiểm soát bốn phần liên quan: **quyền truy cập**, **bộ lọc**, **chi phí sử dụng dữ liệu** và **lịch cập nhật**. Trọng tâm thực hành dùng BigQuery để giải thích quyền IAM và chi phí theo dữ liệu được xử lý; với nguồn Looker, quyền và chi phí còn phụ thuộc mô hình Looker cùng kho dữ liệu phía sau.

> **Nguyên tắc:** Quyền xem tệp Sheets, quyền đọc dữ liệu nguồn và quyền chạy truy vấn là các lớp khác nhau. Bộ lọc trên bảng tính phục vụ phân tích, không phải cơ chế bảo mật. Mỗi lần làm mới phải có chủ sở hữu, phạm vi dữ liệu, thời điểm và cách kiểm tra kết quả rõ ràng.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của Connected Sheets và luồng dữ liệu giữa Google Sheets với BigQuery hoặc Looker.
2. Phân biệt quyền chia sẻ tệp Google Drive với quyền truy cập dữ liệu và quyền chạy truy vấn ở nguồn.
3. Thiết kế quyền theo nguyên tắc **ít quyền nhất**, xác định ai được xem, sửa, truy vấn và làm mới.
4. Phân biệt bộ lọc hiển thị, bộ lọc truy vấn và chính sách bảo mật ở nguồn.
5. Ước lượng chi phí BigQuery theo dữ liệu được xử lý, hiểu tác động của phân vùng, clustering, cột được chọn và lịch refresh.
6. Lập lịch cập nhật theo SLA, tránh truy vấn lặp không cần thiết và xác nhận dữ liệu đã làm mới thành công.
7. Tạo checklist vận hành và đối soát để Connected Sheets phục vụ báo cáo BI an toàn, tiết kiệm và đáng tin cậy.

## 2. Connected Sheets hoạt động như thế nào?

Connected Sheets là khả năng kết nối một bảng tính Google Sheets với dữ liệu từ một nguồn được hỗ trợ. Với BigQuery, bảng tính có thể truy vấn bảng, view hoặc dữ liệu được chọn từ dự án/dataset; người dùng phân tích kết quả qua bảng tổng hợp, công thức, biểu đồ hoặc các thao tác được connector hỗ trợ.

Luồng khái quát:

~~~mermaid
flowchart LR
    A["BigQuery: bảng, view, dataset"] --> B["Connected Sheets"]
    L["Looker: model / Explore"] --> B
    B --> C["Bảng tổng hợp, Pivot, biểu đồ"]
    B --> D["Truy vấn / làm mới"]
    D --> E["Quyền nguồn và danh tính được ủy quyền"]
    E --> A
    E --> L
    F["Google Drive: quyền tệp"] --> B
    G["Lịch refresh và người sở hữu"] --> D
    H["BigQuery job history / billing"] --> D
~~~

Các lớp cần phân biệt:

| Lớp | Vai trò | Câu hỏi cần trả lời |
|---|---|---|
| **Google Sheets / Drive** | Chia sẻ workbook và kiểm soát ai xem hoặc chỉnh sửa nội dung tệp. | Ai được mở, bình luận hoặc sửa bảng tính? |
| **Connected data source** | Xác định nguồn, project/dataset/table/view hoặc model được kết nối. | Bảng tính đang đọc dữ liệu từ đâu? |
| **BigQuery IAM hoặc quyền Looker** | Quyết định danh tính nào được đọc dữ liệu và chạy truy vấn. | Ai được đọc bảng, view hoặc thực thi job? |
| **Bộ lọc và truy vấn** | Giới hạn dữ liệu cần phân tích. | Đang xem kỳ, vùng, kênh và nhóm nào? |
| **Billing / quota** | Theo dõi việc sử dụng tài nguyên nguồn. | Truy vấn chạy ở project nào, xử lý bao nhiêu dữ liệu và chịu chi phí nào? |
| **Refresh / lịch cập nhật** | Lấy kết quả mới từ nguồn theo thao tác hoặc lịch. | Ai chịu trách nhiệm, dữ liệu mới đến thời điểm nào? |

**Connected Sheets không phải bản sao đồng bộ theo thời gian thực.** Bảng tính có thể đang hiển thị kết quả của lần truy vấn trước; dữ liệu nguồn thay đổi không có nghĩa các bảng và biểu đồ trong workbook tự động đổi ngay. Người dùng cần làm mới và kiểm tra trạng thái cập nhật.

### 2.1. Kết nối BigQuery ở mức tổng quát

Trên phiên bản Google Sheets và tài khoản được hỗ trợ, quy trình thường là:

1. Mở Google Sheets và chọn **Data → Data connectors → Connect to BigQuery** hoặc mục kết nối BigQuery tương ứng.
2. Chọn project, dataset, bảng hoặc view mà tổ chức cho phép truy cập; có thể có lựa chọn truy vấn tùy chỉnh tùy connector.
3. Xác nhận kết nối và tạo bảng tổng hợp, PivotTable hoặc các phân tích cần thiết.
4. Kiểm tra danh tính được dùng để truy cập nguồn, project chạy job và quyền của người cộng tác.
5. Ghi rõ nguồn, bộ lọc, phạm vi kỳ và thời điểm dữ liệu được làm mới.

Tên menu và khả năng kết nối có thể thay đổi theo phiên bản, loại tài khoản Google Workspace, chính sách quản trị và connector. Nếu tổ chức không bật tính năng hoặc không cấp quyền, không nên tìm cách vượt chính sách bằng cách sao chép dữ liệu sang một tệp khác.

### 2.2. BigQuery và Looker có cách quản trị khác nhau

| Nguồn | Quyền và thực thi | Cách nghĩ về chi phí |
|---|---|---|
| **BigQuery** | IAM của Google Cloud, quyền đọc dataset/table/view và quyền tạo query job trong project phù hợp. | Phụ thuộc mô hình billing BigQuery: on-demand theo bytes processed hoặc capacity/slots và cấu hình tổ chức. |
| **Looker** | Quyền người dùng, model, Explore, access filters và chính sách của instance Looker. | Truy vấn thường đi qua Looker tới warehouse; chi phí kho dữ liệu phụ thuộc hệ thống phía sau và cách Looker tạo SQL/cache. |

Không suy luận rằng người có quyền BigQuery mặc nhiên có quyền Looker, hoặc ngược lại. Với Looker, phải kiểm tra **model access, Explore access, user attributes, access filters và quyền ở warehouse** theo cấu hình thực tế.

## 3. Phân biệt quyền tệp với quyền dữ liệu nguồn

Đây là điểm kiểm soát quan trọng nhất khi cộng tác.

### 3.1. Quyền Google Sheets/Drive

Google Drive thường có các vai trò chia sẻ như:

| Vai trò | Khả năng ở cấp tệp | Ví dụ người dùng |
|---|---|---|
| **Viewer** | Xem nội dung được chia sẻ, không sửa nội dung. | Quản lý chỉ cần đọc báo cáo. |
| **Commenter** | Xem và thêm nhận xét, không chỉnh sửa ô như Editor. | Người rà soát báo cáo. |
| **Editor** | Chỉnh sửa workbook và các nội dung được phép trong tệp. | Analyst phụ trách báo cáo. |
| **Owner / người quản lý tệp** | Quản lý chia sẻ và các thiết lập thuộc quyền sở hữu theo chính sách Drive. | Chủ sở hữu báo cáo. |

Vai trò Drive trả lời **ai được truy cập workbook**, không tự xác định ai có quyền đọc mọi bảng dữ liệu trong BigQuery.

### 3.2. Quyền BigQuery

Để một danh tính có thể truy vấn BigQuery, thường cần hai nhóm quyền:

1. **Quyền tạo query job** trên project dùng để chạy job. Vai trò phổ biến là **BigQuery Job User** ở project tương ứng, hoặc quyền hẹp hơn có chứa quyền tạo job theo chính sách tổ chức.
2. **Quyền đọc dữ liệu** ở dataset, bảng hoặc view. Vai trò phổ biến là **BigQuery Data Viewer** trên phạm vi cần đọc, hoặc quyền chi tiết tương đương.

Tên vai trò thường dùng:

- **roles/bigquery.jobUser**: cho phép người dùng tạo job trong project được cấp vai trò.
- **roles/bigquery.dataViewer**: cho phép đọc dữ liệu và metadata trong phạm vi tài nguyên được cấp.

Đây là ví dụ về vai trò thường gặp, không phải yêu cầu phải cấp rộng ở cấp project. Quản trị viên có thể dùng quyền chi tiết hơn, authorized views hoặc các cấu trúc được tổ chức phê duyệt. Người học cần xác định **project tạo job**, **dataset chứa dữ liệu**, **danh tính chạy truy vấn** và **phạm vi quyền thực tế**.

### 3.3. Một người có thể mở tệp nhưng không làm mới được

Ví dụ:

- Quản lý được chia sẻ workbook ở vai trò Viewer.
- Workbook đang có kết quả đã được tạo từ lần refresh trước.
- Quản lý không có quyền đọc dataset BigQuery hoặc không có quyền tạo query job.

Người đó có thể xem phần kết quả đang hiển thị trong workbook, nhưng thao tác cần truy vấn lại nguồn có thể thất bại vì danh tính thực thi thiếu quyền. Hành vi cụ thể còn phụ thuộc connector và cơ chế ủy quyền của tổ chức; vì vậy phải thử bằng **tài khoản của người dùng mục tiêu**, không suy ra từ tài khoản chủ workbook.

### 3.4. Ma trận quyền mẫu

Một nhóm báo cáo bán hàng có thể thiết kế ma trận sau:

| Vai trò nghiệp vụ | Drive | BigQuery đọc | BigQuery tạo job | Refresh | Mục đích |
|---|---|---|---|---|---|
| **BI Analyst** | Editor | View/dataset cần thiết | Có, ở billing project được duyệt | Có | Xây và kiểm tra báo cáo. |
| **Sales Manager** | Viewer hoặc Commenter | Chỉ khi cần tự truy vấn | Chỉ khi cần refresh và được duyệt | Theo quyền nguồn | Xem số liệu vùng/kênh. |
| **Finance Reviewer** | Viewer/Commenter | View hoặc authorized view tài chính | Theo nhu cầu | Theo quy trình tài chính | Rà soát số liệu đã chốt. |
| **External Partner** | Viewer trên báo cáo riêng | Không cấp quyền nguồn mặc định | Không | Không | Chỉ xem kết quả được phép chia sẻ. |
| **Data Admin** | Theo nhu cầu | Quản trị nguồn theo vai trò | Quản trị project | Quản lý cấu hình | Quản lý IAM, billing và chính sách. |

Đây là **ma trận ví dụ**, phải điều chỉnh theo phân quyền thực tế, phân tách nhiệm vụ và chính sách dữ liệu của doanh nghiệp. Không cấp Editor hoặc quyền BigQuery rộng chỉ để giúp một người bấm Refresh.

## 4. Nguyên tắc cấp quyền ít nhất và quản lý danh tính

### 4.1. Chỉ cấp phạm vi cần thiết

Thay vì cấp quyền đọc toàn bộ project, hãy xác định:

- Người dùng cần **dataset, bảng hoặc view nào**?
- Họ có cần xem dữ liệu chi tiết hay chỉ cần số đã tổng hợp?
- Họ có cần tạo query job hay chỉ xem kết quả đã được phê duyệt?
- Họ có cần chỉnh sửa workbook, hay chỉ xem và bình luận?
- Quyền có thời hạn hay cần thu hồi khi chuyển nhóm/dự án?

Với dữ liệu nhạy cảm, ưu tiên cung cấp **authorized view hoặc bảng tổng hợp đã loại cột nhạy cảm** thay vì cấp quyền trực tiếp lên bảng gốc. View cần được kiểm tra để bảo đảm chỉ phơi bày đúng hàng và cột được phép.

### 4.2. Không coi ẩn sheet hoặc bảo vệ vùng là bảo mật dữ liệu

Các tính năng sau phục vụ tổ chức và hạn chế sửa nhầm, nhưng **không phải hàng rào bảo mật dữ liệu nguồn**:

- Ẩn một tab hoặc cột.
- Protect range hoặc Protect sheet.
- Tắt hiển thị một trường trong PivotTable.
- Tạo Filter view hoặc Slicer.
- Đặt bộ lọc chỉ để một vùng đang hiện.

Nếu người dùng đã có quyền đọc dữ liệu gốc hoặc dữ liệu chi tiết đã được sao chép vào workbook, các thao tác trình bày không bảo đảm họ không thể xem nội dung đó. Muốn giới hạn hàng/cột, phải kiểm soát ở **nguồn, view, model hoặc chính sách truy cập**.

### 4.3. Dữ liệu chi tiết và dữ liệu tổng hợp

Hãy phân loại dữ liệu trước khi kết nối:

| Loại dữ liệu | Ví dụ | Cách chia sẻ gợi ý |
|---|---|---|
| **Công khai trong nội bộ** | Tổng doanh số theo tháng, số đơn theo kênh. | Workbook báo cáo nội bộ theo nhóm được duyệt. |
| **Nội bộ hạn chế** | Doanh số theo từng cửa hàng, hiệu suất từng nhân viên. | Dataset/view giới hạn đối tượng và phạm vi. |
| **Nhạy cảm** | Email, số điện thoại, địa chỉ, thông tin thanh toán. | Không đưa vào workbook rộng người xem; dùng view giảm thiểu cột và kiểm soát ở nguồn. |
| **Tài chính chưa chốt** | Giá vốn, chiết khấu nội bộ, số điều chỉnh. | Quyền theo vai trò tài chính; ghi rõ trạng thái chốt và kỳ. |

### 4.4. Thu hồi quyền và rà soát định kỳ

Khi nhân sự rời dự án hoặc thay đổi vai trò:

1. Thu hồi quyền Drive trên workbook và các bản sao có liên quan theo quy trình.
2. Rà soát IAM của BigQuery ở project, dataset, bảng/view và quyền tạo job.
3. Kiểm tra các nhóm Google Groups, liên kết chia sẻ rộng và tài khoản bên ngoài.
4. Rà soát owner của lịch refresh và quyền của danh tính đang thực thi.
5. Kiểm tra lịch sử truy cập và query job theo quy trình giám sát của tổ chức.

Quyền phải được rà soát ở cả **tệp và nguồn**. Thu hồi quyền Drive không tự động thu hồi quyền BigQuery đã được cấp riêng; ngược lại, thu hồi quyền BigQuery không xóa bản dữ liệu đã được sao chép trước đó vào một workbook mà người dùng vẫn có quyền mở.

## 5. Bộ lọc trong Connected Sheets: mục đích và giới hạn

Một workbook có thể có nhiều loại bộ lọc. Không phải tất cả đều giảm dữ liệu đọc ở nguồn, và không loại nào tự trở thành chính sách bảo mật.

| Loại lọc | Tác động chính | Có bảo đảm giảm bytes truy vấn? | Có phải bảo mật? |
|---|---|---|---|
| **Bộ lọc ở query/nguồn** | Giới hạn tập dữ liệu được truy vấn từ BigQuery/nguồn. | Có thể, nếu điều kiện giúp nguồn loại bỏ partition/block hoặc giảm cột được đọc. | Không thay thế IAM/RLS. |
| **Bộ lọc PivotTable/Connected Sheets** | Giới hạn nhóm hoặc giá trị hiển thị trong bảng tổng hợp. | Tùy cách connector đẩy điều kiện về nguồn và trạng thái dữ liệu đã tải. | Không. |
| **Slicer / điều khiển lọc** | Giúp người xem chọn kênh, vùng, thời gian trong báo cáo. | Không mặc định; tùy nguồn và cách truy vấn. | Không. |
| **Filter view / bộ lọc trên sheet** | Thay đổi những hàng đang hiển thị trong bảng tính. | Thường chỉ tác động dữ liệu đang có trong sheet. | Không. |
| **Row-level security / authorized view ở nguồn** | Giới hạn dữ liệu mà danh tính được phép truy cập. | Là chính sách nguồn; không chỉ là lọc giao diện. | **Có**, khi cấu hình và kiểm thử đúng. |

### 5.1. Bộ lọc hiển thị không phải quyền hàng

Giả sử bảng tổng hợp có các vùng Bắc, Trung, Nam. Một Slicer đang chọn **Bắc** chỉ có nghĩa người xem đang xem nhóm Bắc trong ngữ cảnh hiện tại. Người dùng có thể đổi lựa chọn sang Nam nếu nguồn và workbook cho phép.

Không được coi Slicer là cách ngăn quản lý miền Bắc xem miền Nam. Nếu người dùng chỉ được phép xem một miền, cần áp dụng giới hạn ở **view, policy, Looker access filter hoặc lớp bảo mật nguồn** và kiểm tra bằng danh tính của người dùng đó.

### 5.2. Bộ lọc nguồn và partition pruning

Nếu bảng BigQuery được **partition theo order_date**, truy vấn giới hạn khoảng ngày trực tiếp trên cột phân vùng thường giúp BigQuery chỉ đọc các partition liên quan:

~~~sql
SELECT
  channel,
  SUM(net_sales_vnd) AS net_sales_vnd
FROM `analytics.sales.fact_order_lines`
WHERE order_date >= DATE '2026-11-01'
  AND order_date < DATE '2026-12-01'
GROUP BY channel
~~~

Khoảng ngày **từ 01/11/2026 đến trước 01/12/2026** bao gồm toàn bộ tháng 11. Nếu dùng cột ngày phân vùng đúng kiểu và điều kiện tương thích, BigQuery có thể loại bỏ partition ngoài phạm vi (partition pruning).

Một điều kiện lọc chỉ đặt trong Filter view trên các kết quả đã tải vào sheet **không đồng nghĩa** BigQuery chỉ đọc tháng 11. Phải xác minh truy vấn thực tế được connector gửi đi và số bytes processed trong job history.

### 5.3. Clustering và cột lọc

Nếu bảng được cluster theo **store_id** hoặc **channel**, các điều kiện lọc phù hợp có thể giúp BigQuery bỏ qua một số storage blocks. Hiệu quả phụ thuộc dữ liệu, thứ tự clustering, phân bố giá trị và kế hoạch truy vấn; không cam kết một tỷ lệ tiết kiệm cố định.

### 5.4. Không dùng LIMIT như biện pháp giảm chi phí chính

Ví dụ:

~~~sql
SELECT *
FROM `analytics.sales.fact_order_lines`
LIMIT 100
~~~

LIMIT giới hạn số hàng trả về, nhưng **không bảo đảm giảm số bytes được xử lý**. Nếu truy vấn vẫn phải quét nhiều partition và cột để tìm kết quả, chi phí có thể gần như không đổi. Muốn giảm bytes:

- Chọn đúng cột thay vì SELECT *.
- Lọc trực tiếp trên cột partition.
- Dùng bảng/view tổng hợp theo ngày, vùng hoặc kênh khi phù hợp.
- Tận dụng clustering và cấu trúc bảng.
- Kiểm tra bytes processed trước khi chạy truy vấn rộng.

## 6. Kiểm soát dữ liệu nhạy cảm trong bộ lọc và bản trích xuất

### 6.1. Tạo view có phạm vi phù hợp

Ví dụ, quản lý bán hàng chỉ cần ngày, vùng, kênh và tổng tiền:

~~~sql
CREATE OR REPLACE VIEW `analytics.reporting.v_sales_summary` AS
SELECT
  order_date,
  region,
  channel,
  SUM(net_sales_vnd) AS net_sales_vnd,
  COUNT(DISTINCT order_id) AS order_count
FROM `analytics.sales.fact_order_lines`
WHERE status = 'COMPLETED'
GROUP BY order_date, region, channel
~~~

View này minh họa việc loại thông tin khách hàng và chỉ cung cấp chỉ số cần dùng. Trong hệ thống thật, cần kiểm tra định nghĩa tiền bán, quyền tạo view, chính sách truy cập và cách cấp quyền trên view; không sao chép nguyên ví dụ mà chưa xác nhận schema và KPI.

### 6.2. Row-level security và access filters

Nếu người dùng chỉ được xem một số vùng:

- Với BigQuery, có thể sử dụng **row access policies**, authorized views hoặc mô hình bảo mật được quản trị viên phê duyệt.
- Với Looker, có thể dùng **access filters, user attributes, model/Explore permissions** tùy cấu hình.
- Với dữ liệu đã được tổng hợp, cần kiểm tra xem các nhóm có thể suy ngược thông tin nhạy cảm từ số lượng nhỏ hoặc các tổ hợp lọc hay không.

**Phải thử bằng tài khoản thực tế của từng vai trò.** Tài khoản quản trị nhìn thấy toàn bộ dữ liệu không thể chứng minh rằng tài khoản quản lý vùng chỉ thấy đúng vùng được phép.

### 6.3. Connected Sheets extracts

Một số quy trình Connected Sheets cho phép tạo **extract** hoặc vùng dữ liệu trích xuất để làm việc với một tập kết quả trong bảng tính. Extract có thể giúp thao tác thuận tiện hoặc giảm việc truy vấn lặp lại trong một số tình huống, nhưng cần hiểu:

- Dữ liệu trích xuất được lưu trong workbook hoặc vùng bảng tính theo cách connector hỗ trợ; đó là một bản dữ liệu có thể tiếp tục tồn tại sau khi nguồn thay đổi.
- Extract cần được làm mới để nhận dữ liệu mới.
- Kích thước, số dòng, cột và giới hạn phụ thuộc sản phẩm, connector và phiên bản; phải kiểm tra giới hạn hiện hành, không giả định có thể trích xuất toàn bộ bảng lớn.
- Khi chia sẻ workbook, người nhận có thể xem dữ liệu đã trích xuất theo quyền tệp, kể cả khi họ không có quyền truy vấn nguồn; hành vi cụ thể phụ thuộc cách dữ liệu được lưu và connector.
- Extract có thể tạo thêm bản sao dữ liệu, vì vậy phải kiểm soát cột nhạy cảm, người nhận và thời hạn lưu giữ.

Không trích xuất dữ liệu cá nhân hoặc dữ liệu tài chính chi tiết chỉ vì thao tác thuận tiện. Hãy trích đúng tập đã được phê duyệt, ghi rõ thời điểm và người chịu trách nhiệm làm mới.

## 7. Hiểu chi phí khi Connected Sheets truy vấn BigQuery

Connected Sheets là giao diện phân tích; khi thao tác cần đọc dữ liệu từ BigQuery, connector có thể gửi query job tới BigQuery. Chi phí thực tế phụ thuộc **mô hình billing, project, khu vực, bytes processed, cache, cấu hình capacity và các chính sách tổ chức**.

### 7.1. On-demand và capacity-based

| Mô hình | Cơ sở tính phí khái quát | Cần theo dõi |
|---|---|---|
| **On-demand** | Dữ liệu được xử lý theo mức giá áp dụng trên bytes processed; mức giá và miễn phí phụ thuộc khu vực/chính sách hiện hành. | Bytes processed/billed, project, loại truy vấn, ngân sách. |
| **Capacity / Editions / reservations** | Chi phí phụ thuộc năng lực slot/reservation và thời gian/cấu hình sử dụng theo mô hình đã mua. | Slot usage, reservation, workload, phân bổ chi phí. |

Không áp dụng một công thức chi phí duy nhất cho mọi tài khoản. Với on-demand, có thể ước lượng:

~~~text
Chi phí truy vấn ước tính
= Bytes được tính phí / 2^40 × Giá mỗi TiB áp dụng
~~~

Trong đó 2^40 là số bytes trong một TiB. Giá mỗi TiB thay đổi theo khu vực, loại dữ liệu và chính sách giá tại thời điểm sử dụng. Với capacity-based, công thức theo bytes này **không phải** cách tính hóa đơn đầy đủ.

### 7.2. Ví dụ ước lượng theo bytes processed

Giả sử một truy vấn BigQuery ở mô hình on-demand có dry run/ước lượng xử lý **180 GiB**:

~~~text
180 GiB / 1.024 = 0,17578125 TiB
Chi phí ước tính = 0,17578125 × Giá mỗi TiB hiện hành
~~~

Không ghi một số tiền cố định vào bài vì giá BigQuery thay đổi theo khu vực, thời điểm, mô hình billing và mức miễn phí. Người vận hành cần tra bảng giá hiện hành của dự án và xác nhận **billing project** thực sự chịu chi phí.

### 7.3. Lịch refresh làm thay đổi tổng mức sử dụng

Nếu giả định mỗi lần refresh đều quét **180 GiB**, không có query cache và không có thay đổi kế hoạch:

| Tần suất minh họa | Số lần trong tháng | Dữ liệu xử lý ước tính |
|---|---:|---:|
| Một lần mỗi ngày làm việc | 22 | **3.960 GiB ≈ 3,87 TiB** |
| Bốn lần mỗi ngày làm việc | 88 | **15.840 GiB ≈ 15,47 TiB** |

Đây là phép nhân minh họa, **không phải dự báo hóa đơn thực tế**. Bytes processed từng lần có thể khác do bộ lọc, query plan, partition pruning, cache hoặc dữ liệu mới. Truy vấn cache đủ điều kiện có thể không bị tính phí xử lý theo cách một truy vấn mới; không nên dựa vào cache như một biện pháp kiểm soát chi phí.

### 7.4. Kiểm tra project chịu chi phí

Khi kết nối BigQuery, cần xác nhận project dùng để chạy job/billing. Một workbook có thể đọc bảng ở một project nhưng query job chạy và được tính phí ở project khác theo cấu hình kết nối. Hãy kiểm tra:

- Project ID của nguồn dữ liệu.
- Project ID được dùng để tạo query job.
- Billing account và mô hình billing liên quan.
- Người hoặc nhóm sở hữu ngân sách.
- Job history để xác nhận truy vấn Connected Sheets thực sự chạy ở đâu.

Không giả định project chứa bảng dữ liệu luôn là project chịu chi phí truy vấn.

## 8. Các biện pháp giảm chi phí và tránh truy vấn không cần thiết

### 8.1. Chọn cột cần dùng

Không truy vấn toàn bộ cột nếu báo cáo chỉ cần bốn trường:

~~~sql
SELECT
  order_date,
  region,
  channel,
  net_sales_vnd
FROM `analytics.sales.fact_order_lines`
WHERE order_date >= DATE '2026-11-01'
  AND order_date < DATE '2026-12-01'
~~~

Tránh SELECT * khi bảng có nhiều cột lớn như JSON, mô tả dài hoặc thông tin không cần thiết. Giảm số cột đọc có thể giảm bytes processed trong mô hình on-demand.

### 8.2. Dùng bộ lọc partition

Nếu bảng partition theo ngày, đưa khoảng ngày vào truy vấn nguồn. Ưu tiên điều kiện trực tiếp trên cột partition với kiểu tương thích, ví dụ:

~~~sql
WHERE order_date >= DATE '2026-11-01'
  AND order_date < DATE '2026-12-01'
~~~

Tránh viết truy vấn rộng không có điều kiện thời gian nếu mục tiêu chỉ là báo cáo một tháng. Khi nguồn là timestamp, phải xác định múi giờ và chuyển đổi ngày nghiệp vụ đúng cách.

### 8.3. Dùng view hoặc bảng tổng hợp phù hợp

Nếu nhiều người thường xuyên xem doanh số theo ngày × kênh × vùng, một view hoặc bảng tổng hợp được quản trị tốt có thể giảm lượng dữ liệu phải truy vấn so với bảng chi tiết. Tuy nhiên:

- Bảng tổng hợp phải giữ đúng định nghĩa KPI và độ hạt.
- Phải có quy trình làm mới/đối soát với bảng fact.
- Không tổng hợp trước theo chiều khiến người dùng mất khả năng phân tích cần thiết.
- Không dùng bảng tổng hợp để che dữ liệu sai hoặc thiếu.

### 8.4. Ước lượng trước khi truy vấn lớn

Với truy vấn tùy chỉnh hoặc thay đổi phạm vi đáng kể:

1. Xem SQL hoặc truy vấn thực tế mà connector gửi (nếu công cụ cho phép).
2. Chạy **dry run** hoặc xem estimated bytes processed trong BigQuery UI/console khi phù hợp.
3. Kiểm tra partition pruning, cột được chọn và điều kiện lọc.
4. So với ngân sách/quota của project.
5. Chỉ chạy truy vấn rộng sau khi có phê duyệt phù hợp.

Không phải mọi thao tác trong giao diện Connected Sheets đều cho người dùng xem trước SQL hoặc dry run. Khi không thấy thông tin đó, dùng BigQuery job history/console và quy trình quản trị để xác minh.

### 8.5. Tránh refresh lặp

Một số thao tác thay đổi PivotTable, filter hoặc extract có thể yêu cầu đọc lại dữ liệu nguồn, tùy connector và trạng thái dữ liệu. Để tránh chạy lặp:

- Thống nhất một lịch refresh chung cho workbook chính.
- Dùng một bản báo cáo chuẩn thay vì nhiều bản sao cùng truy vấn một bảng lớn.
- Không refresh liên tục để kiểm tra một thay đổi nhỏ nếu chưa cần dữ liệu mới.
- Khi chỉ cần đổi cách hiển thị kết quả đã tải, xác nhận thao tác có cần query lại nguồn không.
- Theo dõi số job và bytes processed theo workbook/nhóm người dùng nếu hệ thống có thể phân loại.

## 9. Thiết kế bộ lọc phục vụ người dùng mà vẫn giữ ngữ cảnh

### 9.1. Chọn ít bộ lọc có ý nghĩa

Một dashboard doanh số thường chỉ cần:

| Bộ lọc | Giá trị ví dụ | Lý do |
|---|---|---|
| **Kỳ báo cáo** | Tháng 11/2026 | Giới hạn phạm vi thời gian. |
| **Vùng** | Bắc / Trung / Nam / Tất cả | Phân tích theo địa bàn. |
| **Kênh** | WEB / POS / APP / Tất cả | So sánh kênh bán. |
| **Trạng thái** | COMPLETED | Giữ đúng định nghĩa KPI. |

Không thêm bộ lọc không có người sử dụng hoặc không có định nghĩa rõ. Quá nhiều bộ lọc làm tăng khả năng người xem chọn một tập dữ liệu không thể so sánh với kỳ trước.

### 9.2. Ghi rõ trạng thái lọc trên báo cáo

Thẻ KPI cần cho biết phạm vi:

~~~text
Tiền bán sau giảm: 1.520.000.000 VND
Kỳ: 01/11/2026–30/11/2026
Vùng: Tất cả
Kênh: WEB
Trạng thái: COMPLETED
Dữ liệu làm mới lúc: 01/12/2026 06:30 (giờ Việt Nam)
~~~

Các con số ở trên chỉ minh họa cách trình bày, không phải dữ liệu nguồn thực. Nếu không hiển thị điều kiện lọc, người xem có thể hiểu nhầm doanh số một kênh thành tổng doanh số toàn doanh nghiệp.

### 9.3. Bộ lọc mặc định và nút đặt lại

Nên chọn giá trị mặc định có chủ đích:

- Kỳ báo cáo mặc định là kỳ đã chốt gần nhất.
- Vùng/kênh mặc định là Tất cả nếu KPI tổng cần được ưu tiên.
- Trạng thái giao dịch mặc định tuân theo định nghĩa KPI.
- Có cách **reset filter** hoặc chỉ dẫn để quay về phạm vi chuẩn.
- Hiển thị rõ nếu một bộ lọc đang loại dữ liệu khỏi tổng.

Không để một lựa chọn cũ của người dùng tiếp tục tác động đến dashboard sau khi họ mở lại mà không có dấu hiệu nhận biết.

## 10. Lập lịch refresh và SLA dữ liệu

Lịch refresh nên dựa trên **thời điểm nguồn hoàn tất**, không chỉ dựa vào mong muốn có số liệu sớm.

### 10.1. Quy trình cập nhật mẫu

Giả sử báo cáo doanh số ngày hôm trước cần sẵn sàng trước 07:30:

| Thời điểm minh họa (giờ Việt Nam) | Công việc | Chủ sở hữu |
|---|---|---|
| 05:00 | Hệ thống giao dịch hoàn tất nạp dữ liệu ngày trước. | Data Engineering |
| 05:30 | Kiểm tra số dòng, trạng thái, tổng tiền và partition ngày. | Data Quality |
| 06:00 | Connected Sheets refresh dữ liệu tổng hợp. | BI Report Owner |
| 06:15 | Đối soát KPI và kiểm tra lỗi refresh. | BI Analyst |
| 07:00 | Quản lý nhận báo cáo đã xác nhận. | Business Owner |
| 07:30 | Hạn hoàn thành SLA. | Report Owner |

Đây là **lịch mẫu**; tổ chức phải điều chỉnh theo giờ nạp dữ liệu, múi giờ, ngày nghỉ và SLA thực tế.

### 10.2. Thiết lập lịch trong Connected Sheets

Với những nguồn và phiên bản hỗ trợ, có thể tìm tùy chọn trong vùng **Data → Data connectors → Refresh options / Refresh schedule** hoặc giao diện quản lý lịch tương ứng. Các nhãn và chu kỳ khả dụng phụ thuộc connector, quyền và chính sách Workspace/Cloud.

Khi thiết lập:

1. Chọn tần suất phù hợp với SLA và khả năng nguồn đã hoàn tất nạp.
2. Chọn múi giờ/khung giờ theo cách giao diện và tổ chức hỗ trợ.
3. Xác định người chịu trách nhiệm lịch và danh tính được ủy quyền.
4. Kiểm tra quyền đọc nguồn, quyền chạy job và billing project.
5. Chạy thử một lần và xác minh dữ liệu được cập nhật.
6. Ghi lại lịch, người sở hữu, thời điểm refresh thành công và cách xử lý khi lỗi.

**Không giả định lịch refresh là real-time.** Một lịch hằng ngày chỉ làm mới theo các thời điểm đã cấu hình; dữ liệu nguồn thay đổi ngay sau lần refresh sẽ chưa xuất hiện cho tới lần kế tiếp.

### 10.3. Chọn tần suất phù hợp

| Loại báo cáo | Tần suất gợi ý | Điều kiện |
|---|---|---|
| **Báo cáo điều hành ngày** | Một lần sau khi ETL hoàn tất; thêm lần kiểm tra nếu SLA yêu cầu. | Dữ liệu ngày trước đã được chốt. |
| **Theo dõi vận hành trong ngày** | Theo giờ hoặc theo chu kỳ được nguồn hỗ trợ. | Có nhu cầu ra quyết định trong ngày và ngân sách phù hợp. |
| **Báo cáo tài chính tháng** | Sau khi kỳ được đóng và có kiểm tra; có thể thêm refresh sau điều chỉnh. | Có trạng thái kỳ và owner xác nhận. |
| **Phân tích ad hoc** | Làm mới thủ công khi cần. | Người phân tích chịu trách nhiệm phạm vi và chi phí. |

Refresh thường xuyên hơn không tự động làm báo cáo tốt hơn. Nếu nguồn chỉ cập nhật một lần mỗi ngày, làm mới mỗi vài phút có thể chỉ tạo truy vấn lặp mà không tăng độ mới của dữ liệu.

### 10.4. Quyền và vòng đời người sở hữu lịch

Lịch có thể phụ thuộc vào người tạo, người quản lý hoặc danh tính được ủy quyền tùy cơ chế kết nối. Do đó:

- Không để lịch quan trọng phụ thuộc duy nhất vào tài khoản cá nhân sắp rời công ty.
- Có người thay thế và quy trình bàn giao.
- Khi owner nghỉ việc hoặc mất quyền, xác minh lịch còn hoạt động hay không.
- Không chia sẻ thông tin đăng nhập hoặc service account key trong ô Sheets.
- Nếu tổ chức dùng danh tính dịch vụ/ủy quyền tập trung, cấu hình phải do quản trị viên phê duyệt và lưu theo chính sách.

## 11. Theo dõi trạng thái refresh và chất lượng dữ liệu

Một lịch đã được tạo chưa có nghĩa là mọi lần chạy đều thành công.

### 11.1. Trạng thái cần ghi nhận

| Trường theo dõi | Ví dụ | Ý nghĩa |
|---|---|---|
| **Nguồn** | BigQuery: analytics.sales.v_sales_summary | Xác định nguồn dữ liệu. |
| **Kỳ dữ liệu** | Đến hết 30/11/2026 | Phạm vi dữ liệu đã nạp. |
| **Scheduled time** | 01/12/2026 06:00 | Lịch dự kiến. |
| **Last successful refresh** | 01/12/2026 06:04 | Lần làm mới thành công gần nhất. |
| **Refresh status** | Success / Failed / Delayed | Trạng thái. |
| **Rows returned** | 120 nhóm | Số dòng kết quả được trả về, không nhất thiết là số dòng nguồn. |
| **Bytes processed** | 180 GiB (ví dụ) | Mức dữ liệu truy vấn xử lý, nếu nguồn cung cấp. |
| **Reconciliation** | PASS / REVIEW | Kết quả đối soát. |
| **Owner** | BI Report Owner | Người chịu trách nhiệm. |

Có thể lưu các thông tin này ở một tab vận hành riêng hoặc hệ thống giám sát được tổ chức phê duyệt. Không ghi thông tin bí mật, token hoặc khóa truy cập vào workbook.

### 11.2. Đối soát sau refresh

Sau khi dữ liệu được làm mới:

1. Xác nhận thời điểm dữ liệu nguồn mới nhất đã đến kỳ cần báo cáo.
2. Kiểm tra số dòng kết quả, tổng tiền, số đơn và các dimension chính.
3. So sánh với bảng nguồn hoặc bảng tổng hợp chuẩn trong cùng phạm vi.
4. Kiểm tra ngày đầu/cuối kỳ và các bộ lọc đang áp dụng.
5. Kiểm tra nhóm (Blank), giá trị bất thường hoặc dữ liệu bị thiếu.
6. Ghi PASS/REVIEW và người xác nhận.

Không dùng số dòng kết quả Connected Sheets thay cho số dòng nguồn nếu bảng đã được GROUP BY hoặc Pivot.

### 11.3. Xử lý refresh thất bại

Khi refresh thất bại:

- Kiểm tra lỗi quyền nguồn, quyền tạo job và trạng thái tài khoản được ủy quyền.
- Kiểm tra nguồn có bị đổi tên, di chuyển, xóa hoặc thay schema không.
- Kiểm tra query có vượt quota, giới hạn hoặc ngân sách không.
- Kiểm tra job history và lỗi ở connector.
- Xác định dữ liệu đang hiển thị là **kết quả cũ** và đánh dấu rõ.
- Chỉ chạy lại sau khi đã xác định nguyên nhân và phạm vi cần chạy.

Không tự thay thông báo lỗi bằng **0 doanh số**. Refresh thất bại có nghĩa dữ liệu chưa được cập nhật, không có nghĩa không có giao dịch.

## 12. Quản lý cộng tác trên workbook Connected Sheets

### 12.1. Một bản chuẩn, owner rõ ràng

Với báo cáo quan trọng, nên có:

- **Report Owner** chịu trách nhiệm định nghĩa, quyền và lịch cập nhật.
- **Data Owner** chịu trách nhiệm nguồn và chất lượng dữ liệu.
- **BI Analyst** quản lý query, filter, bảng tổng hợp và đối soát.
- **Business Reviewer** xác nhận KPI phù hợp nhu cầu ra quyết định.

Dùng một workbook chuẩn làm nguồn chia sẻ nội bộ. Các bản xuất tĩnh hoặc bản gửi bên ngoài cần có tên, thời điểm, phạm vi và người phê duyệt; tránh nhiều bản sao không biết bản nào là bản chính.

### 12.2. Bảo vệ cấu trúc và công thức

Protected ranges có thể giúp tránh sửa nhầm:

- Bảo vệ ô công thức, vùng tham số chuẩn và nhãn KPI.
- Cho phép đúng nhóm chỉnh vùng nhập dữ liệu hoặc ghi chú.
- Đặt tên tab và vùng theo mục đích.
- Dùng version history để xem thay đổi khi cần.

Nhưng **bảo vệ ô không thay thế bảo mật nguồn**. Nếu workbook chứa dữ liệu chi tiết, người có quyền xem tệp có thể vẫn tiếp cận dữ liệu đó theo khả năng của Sheets; không dùng protected ranges để che cột nhạy cảm.

### 12.3. Hướng dẫn người dùng về bộ lọc

Trong workbook nên có hướng dẫn ngắn:

- Bộ lọc nào tác động đến toàn bộ PivotTable/biểu đồ?
- Phạm vi mặc định là gì?
- Cách reset về phạm vi chuẩn?
- Số liệu có tính dữ liệu hủy/hoàn hay không?
- Thời điểm refresh gần nhất là khi nào?
- Ai liên hệ khi cần thêm quyền hoặc báo lỗi?

Người dùng không nên phải đoán tại sao KPI thay đổi sau khi bấm một Slicer.

## 13. Kịch bản thực hành: thiết kế báo cáo doanh số Connected Sheets

Một doanh nghiệp giả định có bảng BigQuery **analytics.sales.fact_order_lines**:

- **Độ hạt:** một dòng sản phẩm trong một đơn hàng.
- **Các trường cần báo cáo:** order_date, order_id, region, channel, status, net_sales_vnd.
- **Partition:** order_date theo ngày.
- **Clustering:** region và channel.
- **Kích thước bảng:** khoảng 2 TiB dữ liệu cho phạm vi lưu trữ minh họa.
- **Báo cáo cần xem:** tiền bán và số đơn COMPLETED theo ngày, vùng và kênh trong tháng 11/2026.
- **Người dùng:** BI Analyst, Sales Manager, Finance Reviewer và External Partner.

Các dung lượng, tên bảng và vai trò trong tình huống là **giả định để học**, không phải thông tin của một hệ thống thật.

### 13.1. Thiết kế quyền

Hãy lập ma trận cho bốn vai trò:

| Vai trò | Yêu cầu |
|---|---|
| BI Analyst | Tạo báo cáo, truy vấn dữ liệu được duyệt và làm mới. |
| Sales Manager | Xem số liệu vùng của mình, không xem vùng khác nếu chính sách yêu cầu hạn chế. |
| Finance Reviewer | Xem dữ liệu tài chính theo phạm vi được duyệt và rà soát kỳ. |
| External Partner | Chỉ xem báo cáo tổng hợp đã được phê duyệt. |

Gợi ý:

- Chia sẻ workbook theo vai trò Drive.
- Dùng view hoặc row-level security ở BigQuery cho Sales Manager.
- Finance Reviewer dùng view phù hợp và chỉ được làm mới nếu có quyền nguồn.
- External Partner nhận workbook/báo cáo đã loại dữ liệu nhạy cảm; không cấp quyền trực tiếp lên bảng fact nếu không có nhu cầu và phê duyệt.

### 13.2. Thiết kế truy vấn và bộ lọc

Truy vấn nguồn minh họa:

~~~sql
SELECT
  order_date,
  region,
  channel,
  SUM(net_sales_vnd) AS net_sales_vnd,
  COUNT(DISTINCT order_id) AS order_count
FROM `analytics.sales.fact_order_lines`
WHERE order_date >= DATE '2026-11-01'
  AND order_date < DATE '2026-12-01'
  AND status = 'COMPLETED'
GROUP BY order_date, region, channel
~~~

**Lưu ý về số đơn:** COUNT(DISTINCT order_id) được tính trong từng nhóm ngày × vùng × kênh. Nếu một đơn có thể xuất hiện ở nhiều ngày, vùng hoặc kênh, không cộng các số đơn phân biệt của từng nhóm để suy ra tổng đơn toàn tháng; phải tính DISTINCTCOUNT lại trên toàn tập theo khóa đơn đã chuẩn hóa.

Báo cáo trong Sheets dùng:

- Kỳ: tháng 11/2026.
- Vùng: theo quyền và nhu cầu người xem.
- Kênh: WEB/POS/APP.
- KPI: tổng net_sales_vnd và số đơn phân biệt.
- Thời điểm refresh: hiển thị rõ trên trang tổng quan.

Trước khi sử dụng truy vấn, xác minh order_id có duy nhất theo đơn trong toàn bộ tập hoặc cần khóa ghép; xác minh net_sales_vnd đã theo định nghĩa KPI được phê duyệt.

### 13.3. Ước lượng chi phí

Giả định dry run của truy vấn lọc tháng 11 xử lý **180 GiB**:

| Tần suất | Lượt/tháng | Tổng xử lý giả định |
|---|---:|---:|
| Một lần mỗi ngày làm việc | 22 | 3.960 GiB ≈ 3,87 TiB |
| Bốn lần mỗi ngày làm việc | 88 | 15.840 GiB ≈ 15,47 TiB |

Người học cần biểu diễn chi phí on-demand bằng **TiB được tính phí × giá hiện hành mỗi TiB** và giải thích rằng capacity-based có cách tính khác. Không tự điền đơn giá nếu chưa tra bảng giá của khu vực và billing model.

### 13.4. Thiết kế lịch

Chọn lịch sau khi dữ liệu nạp xong, ví dụ refresh một lần lúc 06:00 và xác minh trước 07:00. Nếu dữ liệu nguồn hoàn tất lúc 08:00, lịch 06:00 không đáp ứng SLA; phải đổi thời điểm hoặc đổi cam kết báo cáo.

### 13.5. Yêu cầu đối soát

Trước khi gửi báo cáo:

- Kiểm tra ngày đầu/cuối tháng, status COMPLETED và các bộ lọc.
- So tổng tiền với bảng tổng hợp chuẩn cùng phạm vi.
- So số đơn DISTINCTCOUNT với số đơn từ nguồn.
- Xác minh người dùng Sales Manager không thể truy cập dữ liệu ngoài vùng được cấp.
- Xác nhận job chạy đúng billing project và bytes processed nằm trong ngân sách.
- Ghi last successful refresh và trạng thái đối soát.

## 14. Bài thực hành có đáp án

### Yêu cầu

1. Giải thích tại sao một người có quyền Viewer trên Google Sheets vẫn có thể không làm mới được Connected Sheets.
2. Nêu hai nhóm quyền BigQuery thường cần để đọc dữ liệu và tạo query job. Vai trò IAM ví dụ nào tương ứng?
3. Quản lý vùng Bắc đang dùng Slicer chọn Bắc. Vì sao thao tác này không chứng minh họ không thể xem dữ liệu vùng Nam?
4. Bảng BigQuery partition theo order_date. So sánh tác động chi phí tiềm năng của filter ngày ở query nguồn với Filter view trên các kết quả đã tải vào sheet.
5. Một truy vấn ước tính xử lý 180 GiB mỗi lần. Tính tổng bytes processed giả định cho 22 lần và 88 lần trong tháng; biểu diễn theo TiB.
6. Vì sao LIMIT 100 không phải biện pháp giảm chi phí đáng tin cậy?
7. Đề xuất lịch refresh cho báo cáo ngày nếu nguồn chỉ hoàn tất nạp lúc 05:30 và báo cáo cần sẵn sàng trước 07:30.
8. Khi refresh thất bại nhưng workbook vẫn hiện số liệu cũ, cần thông báo và kiểm tra những gì?

### Đáp án tự đối chiếu

**1. Quyền Viewer:** Drive Viewer chỉ cho phép xem workbook. Refresh có thể cần danh tính thực thi được quyền đọc nguồn và tạo job; quyền tệp không tự cấp IAM BigQuery.

**2. Quyền BigQuery:** quyền đọc dữ liệu (ví dụ roles/bigquery.dataViewer trên phạm vi phù hợp) và quyền tạo query job (ví dụ roles/bigquery.jobUser trên project chạy job). Phải xác định đúng project, dataset và danh tính được ủy quyền.

**3. Slicer:** Slicer chỉ giới hạn ngữ cảnh hiển thị/phân tích; người dùng có thể đổi lựa chọn nếu workbook và nguồn cho phép. Muốn hạn chế vùng phải áp dụng row-level security, authorized view hoặc access filter ở lớp nguồn/model và kiểm thử bằng tài khoản mục tiêu.

**4. Filter ngày:** điều kiện nguồn trên cột partition có thể giúp loại partition không liên quan và giảm bytes processed. Filter view thường chỉ ẩn hàng trong kết quả đã tải, không bảo đảm giảm truy vấn nguồn.

**5. Bytes processed:**

- 22 × 180 GiB = **3.960 GiB ≈ 3,87 TiB**.
- 88 × 180 GiB = **15.840 GiB ≈ 15,47 TiB**.

Đây là phép tính giả định không có cache và mỗi job quét cùng lượng dữ liệu. Hóa đơn thực tế phụ thuộc billing model, cache, query plan và giá hiện hành.

**6. LIMIT:** LIMIT giới hạn số hàng trả về, nhưng BigQuery có thể vẫn phải quét dữ liệu/cột để tìm các hàng đó. Nên chọn cột cần thiết và lọc partition trước.

**7. Lịch:** có thể đặt refresh sau 05:30, ví dụ 06:00, dành thời gian kiểm tra đến 07:00 và hoàn thành trước 07:30. Cần kiểm tra nguồn đã hoàn tất thật, không chỉ dựa vào giờ dự kiến.

**8. Refresh thất bại:** gắn nhãn dữ liệu cũ/chưa cập nhật, hiển thị last successful refresh, kiểm tra quyền nguồn, job history, quota/billing, thay đổi schema và lỗi connector. Không đổi KPI thành 0 và không gửi báo cáo như dữ liệu mới.

## 15. Checklist vận hành Connected Sheets

- [ ] Tệp có **owner** và nhóm người xem/chỉnh sửa được xác định.
- [ ] Quyền Drive được rà soát riêng với quyền BigQuery/Looker.
- [ ] Danh tính refresh có quyền đọc nguồn và quyền tạo job phù hợp.
- [ ] Project chạy job và project chịu chi phí đã được xác nhận.
- [ ] Dữ liệu nhạy cảm được giảm thiểu qua view/model; không dựa vào ẩn sheet hoặc protected range.
- [ ] Slicer, Pivot filter và Filter view được mô tả là điều khiển phân tích, không phải cơ chế bảo mật.
- [ ] Nếu cần giới hạn theo hàng, đã dùng chính sách ở nguồn/model và thử bằng tài khoản của người dùng mục tiêu.
- [ ] Truy vấn chỉ chọn cột cần thiết, có điều kiện partition phù hợp và được kiểm tra bytes processed.
- [ ] Không dùng LIMIT như biện pháp chính để giảm bytes scanned.
- [ ] Tần suất refresh phù hợp SLA, thời điểm nạp dữ liệu và ngân sách.
- [ ] Có owner chính, người thay thế và quy trình bàn giao lịch.
- [ ] Trạng thái refresh, thời điểm dữ liệu, phạm vi kỳ và người xác nhận được ghi rõ.
- [ ] Sau refresh đã đối soát tổng tiền, số đơn, số dòng/nhóm và các bộ lọc.
- [ ] Khi refresh thất bại, báo dữ liệu cũ/chưa xác minh thay vì hiển thị 0.
- [ ] Extracts hoặc bản sao dữ liệu được kiểm soát người nhận, cột nhạy cảm và thời hạn lưu giữ.
- [ ] Quyền truy cập và chi phí được rà soát định kỳ.

**Kết luận:** Connected Sheets giúp người dùng phân tích dữ liệu nguồn ngay trong Google Sheets, nhưng báo cáo đáng tin cậy đòi hỏi quản trị đồng thời **quyền tệp, quyền nguồn, bộ lọc, chi phí và lịch refresh**. Bộ lọc giao diện không bảo vệ dữ liệu; refresh thường xuyên không đồng nghĩa dữ liệu tốt hơn; và một workbook mở được không chứng minh người dùng có quyền truy vấn nguồn. Khi phân quyền theo nguyên tắc ít quyền nhất, lọc đúng ở nguồn, theo dõi bytes processed và gắn trách nhiệm rõ cho lịch cập nhật, Connected Sheets có thể trở thành một phần an toàn và hiệu quả của hệ thống báo cáo BI.
