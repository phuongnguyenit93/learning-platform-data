# Công bố từ điển dữ liệu, quy tắc làm sạch và bảng kiểm tra chất lượng

Một biểu đồ đẹp không thể bù cho một cột dữ liệu không rõ nghĩa, một phép biến đổi không có dấu vết hoặc một bảng nguồn chứa bản ghi trùng. Khi người khác không biết mỗi trường đại diện cho điều gì, giá trị nào hợp lệ và vì sao một dòng bị loại, họ không thể kiểm tra kết quả phân tích hoặc tiếp tục sử dụng dữ liệu một cách an toàn.

Một bộ tài liệu dữ liệu được công bố tốt cần kết nối ba thành phần. **Từ điển dữ liệu** giải thích dữ liệu có ý nghĩa gì và được tổ chức ở grain nào. **Quy tắc làm sạch** mô tả cách phát hiện, xử lý và lưu dấu các vấn đề. **Bảng kiểm tra chất lượng** cho biết dữ liệu hiện tại đạt hay không đạt các điều kiện đã thống nhất, ai xử lý sai lệch và kết quả được công bố ở trạng thái nào.

Bài thực hành này hướng dẫn xây dựng ba thành phần đó cho một bộ dữ liệu đơn hàng giả lập. Người học sẽ định nghĩa schema và metric, viết rule có phiên bản, kiểm tra bằng SQL và Python, đưa bản ghi lỗi vào quarantine, tạo báo cáo chất lượng và chuẩn bị tài liệu để reviewer có thể kiểm tra độc lập.

Bài **“Công bố từ điển dữ liệu, quy tắc làm sạch và bảng kiểm tra chất lượng”** thuộc chương **Hồ sơ năng lực Data Analyst**, module **DATA_ANALYTICS**. Module chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Người học dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

> **Toàn bộ tên khách hàng, mã đơn, ngày, số tiền và kết quả trong bài là dữ liệu tổng hợp giả định.** Bộ ví dụ dùng VND và múi giờ Asia/Ho_Chi_Minh. Mã Python và SQL nhằm minh họa cách triển khai; chưa được thực thi trong lượt soạn bài. Không đưa dữ liệu cá nhân, dữ liệu nội bộ hoặc bí mật kinh doanh vào portfolio nếu chưa có quyền chia sẻ rõ ràng.

## 1. Mục tiêu bài học

Sau khi hoàn thành, người học có thể:

1. Xác định mục đích công bố từ điển dữ liệu, quy tắc làm sạch và bảng kiểm tra chất lượng.
2. Chốt dataset scope, grain, khóa, thời điểm chụp và chủ sở hữu.
3. Viết định nghĩa trường gồm kiểu, ý nghĩa, đơn vị, nullability và miền giá trị.
4. Phân biệt dữ liệu nguồn, dữ liệu chuẩn hóa, dữ liệu dẫn xuất và dữ liệu bị cách ly.
5. Viết quy tắc làm sạch có mã, phiên bản, điều kiện áp dụng và lý do nghiệp vụ.
6. Phân biệt lỗi có thể sửa tự động với lỗi cần người có thẩm quyền xác nhận.
7. Đánh giá completeness, uniqueness, validity, consistency, timeliness và accuracy.
8. Xây dựng kiểm tra chất lượng bằng SQL và Python.
9. Ghi lại số bản ghi đầu vào, hợp lệ, cảnh báo và quarantine.
10. Đối soát số lượng và giá trị trước/sau xử lý.
11. Đặt severity, ngưỡng chấp nhận, owner và quy trình escalation.
12. Công bố tài liệu đủ để người khác hiểu, kiểm tra và tái lập.
13. Bảo vệ dữ liệu, tránh công bố thông tin nhạy cảm và metadata không được phép.
14. Bàn giao một bộ data documentation có thể duy trì theo phiên bản.

## 2. Ba sản phẩm cần công bố

Ba tài liệu liên quan nhưng không thay thế nhau:

| Sản phẩm | Trả lời câu hỏi | Đơn vị cập nhật |
| --- | --- | --- |
| Data dictionary | Trường này nghĩa là gì? Dữ liệu có grain và miền giá trị nào? | Khi schema, metric hoặc ý nghĩa thay đổi |
| Cleaning rules | Phát hiện vấn đề nào? Xử lý theo cách nào? Vì sao? | Khi quy tắc xử lý được phê duyệt hoặc thay đổi |
| Data quality report/checklist | Lần chạy này dữ liệu có đạt yêu cầu không? Sai lệch ở đâu và ai xử lý? | Mỗi lần kiểm tra hoặc mỗi kỳ dữ liệu |

Một file README có thể liên kết đến cả ba, nhưng không nên gộp toàn bộ nội dung vào một đoạn mô tả dài. Tách tài liệu giúp người đọc biết đâu là định nghĩa ổn định, đâu là quy trình xử lý và đâu là kết quả của một lần chạy cụ thể.

### 2.1. Ví dụ về ba câu hỏi khác nhau

- Dictionary: quantity là số lượng sản phẩm trên một dòng đơn hàng, kiểu decimal, phải lớn hơn 0.
- Cleaning rule: nếu quantity bằng 0 hoặc âm thì cách ly dòng và yêu cầu nguồn xác minh; không tự đổi thành 1.
- Quality report: trong snapshot ngày 15/12 có 2 dòng quantity không hợp lệ trên tổng 10.000 dòng; hai dòng đã được cách ly, không đưa vào KPI.

Dictionary nói điều gì được mong đợi. Rule nói cách xử lý khi thực tế vi phạm. Report ghi nhận điều đã xảy ra ở một lần chạy.

## 3. Bắt đầu từ câu hỏi sử dụng dữ liệu

Không nên viết dictionary chỉ bằng cách liệt kê tên cột từ database. Trước tiên phải xác định ai dùng dữ liệu và họ cần đưa ra quyết định nào.

Ví dụ, nhóm kinh doanh muốn theo dõi giá trị đơn hoàn tất theo tháng và danh mục sản phẩm. Cần xác định:

- Dataset dùng cho báo cáo vận hành hay báo cáo tài chính?
- Một dòng đại diện cho một đơn hàng hay một dòng sản phẩm trong đơn?
- Đơn nào được tính là hoàn tất?
- Giá trị tiền là gross, net, đã trừ discount hay refund?
- Ngày dùng để gom tháng là ngày đặt, ngày hoàn tất hay ngày ghi nhận?
- Tiền tệ và múi giờ nào được áp dụng?
- Ai phê duyệt định nghĩa metric?
- Dữ liệu được cập nhật theo lịch nào?

Nếu câu hỏi chưa rõ, dictionary sẽ dễ ghi định nghĩa sai. Chẳng hạn cột revenue có thể là GMV, gross sales, net sales hoặc recognized revenue; chỉ tên cột không đủ để kết luận.

### 3.1. Data contract tối thiểu

Trước khi công bố, ghi lại:

| Thuộc tính | Ví dụ minh họa |
| --- | --- |
| Dataset | order_line_snapshot |
| Mục đích | Phân tích giá trị đơn hoàn tất theo tháng |
| Grain | Một dòng cho một dòng sản phẩm trong đơn |
| Primary key | order_line_id |
| Business key | order_id kết hợp product_id/line identity |
| Snapshot | 15/12/2026 |
| Timezone nghiệp vụ | Asia/Ho_Chi_Minh |
| Currency | VND |
| Owner nghiệp vụ | Sales Operations |
| Owner dữ liệu | Data Platform |
| Người phê duyệt metric | Finance/Data owner theo quy trình |
| SLA cập nhật | Ví dụ: hằng ngày trước 08:00 |
| Phạm vi chia sẻ | Dữ liệu tổng hợp giả lập trong portfolio |

Các owner và SLA trên chỉ là vai trò ví dụ. Khi áp dụng thật, thay bằng người hoặc nhóm có thẩm quyền đã xác nhận.

## 4. Xác định grain và khóa trước khi viết dictionary

Grain là ý nghĩa của một dòng dữ liệu. Đây là một trong những thông tin quan trọng nhất của dictionary vì nhiều lỗi phân tích xuất phát từ việc hiểu sai grain.

Ví dụ dataset có grain một dòng cho một dòng sản phẩm trong đơn:

| order_line_id | order_id | product_id | quantity | unit_price_vnd |
| --- | --- | --- | ---: | ---: |
| L001 | O1001 | P01 | 2 | 100.000 |
| L002 | O1001 | P02 | 1 | 50.000 |
| L003 | O1002 | P01 | 1 | 150.000 |

O1001 xuất hiện hai dòng vì đơn có hai sản phẩm. Vì vậy:

- order_line_id phải duy nhất.
- order_id được phép lặp trong bảng order lines.
- Đếm số đơn phải dùng distinct order_id hoặc tổng hợp đúng grain.
- Không cộng order-level total đã lặp trên từng dòng sản phẩm.
- Khi join với bảng payment hoặc shipment nhiều dòng, cần tổng hợp trước để tránh fanout.

### 4.1. Phân biệt các loại khóa

- **Primary key:** định danh duy nhất một bản ghi trong dataset.
- **Business key:** định danh theo nghiệp vụ, có thể gồm nhiều trường.
- **Foreign key:** liên kết đến thực thể khác.
- **Surrogate key:** khóa kỹ thuật được tạo để quản lý dữ liệu.
- **Natural key:** khóa có sẵn trong hệ thống nghiệp vụ.

Dictionary cần ghi rõ khóa nào được kiểm tra uniqueness, khóa nào chỉ dùng để liên kết và có thể null trong trường hợp nào.

### 4.2. Null không phải lúc nào cũng là lỗi

Một giá trị rỗng có thể có nhiều nghĩa:

- Không áp dụng.
- Chưa biết.
- Chưa được thu thập.
- Bị ẩn theo chính sách.
- Lỗi ingestion.
- Khách hàng không đăng ký tài khoản nên không có customer_id.

Không thay mọi null bằng chuỗi rỗng, số 0 hoặc “Unknown”. Hãy xác định ngữ nghĩa và quy tắc theo từng cột. Ví dụ customer_id có thể null với guest checkout, nhưng order_line_id không được null.

## 5. Bộ dữ liệu minh họa

Dùng bảng order lines giả lập với các trường:

| order_line_id | order_id | customer_id | order_ts | order_status | quantity | unit_price_vnd | discount_vnd | refund_vnd | currency |
| --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| L001 | O1001 | C001 | 2026-02-02 10:00+07 | completed | 2 | 100.000 | 10.000 | 0 | VND |
| L002 | O1001 | C001 | 2026-02-02 10:00+07 | completed | 1 | 50.000 | 0 | 0 | VND |
| L003 | O1002 | C002 | 2026-02-03 12:00+07 | pending | 1 | 150.000 | 0 | 0 | VND |
| L004 | O1003 | C003 | 2026-02-04 09:00+07 | completed | 1 | 200.000 | 20.000 | 30.000 | VND |
| L005 | O1004 | C004 | 2026-02-05 11:00+07 | cancelled | 1 | 80.000 | 0 | 0 | VND |
| L006 | O1005 | C005 | 2026-02-06 08:00+07 | completed | 0 | 120.000 | 0 | 0 | VND |

L006 có quantity bằng 0, vi phạm quy tắc. Các dòng còn lại hợp lệ theo những điều kiện cơ bản của ví dụ.

### 5.1. Tính giá trị dòng

Định nghĩa trong ví dụ:

\[
gross\_line = quantity \times unit\_price
\]

\[
net\_line = gross\_line - discount - refund
\]

Chỉ dùng dòng thuộc đơn completed khi tính chỉ số vận hành mang tên “giá trị thuần của dòng đơn hoàn tất”. Đây không tự động là recognized revenue theo kế toán; muốn xác định doanh thu ghi nhận cần dữ liệu nghĩa vụ thực hiện và chính sách kế toán.

Tính cho các dòng completed hợp lệ:

| Dòng | Gross | Discount | Refund | Net line |
| --- | ---: | ---: | ---: | ---: |
| L001 | 200.000 | 10.000 | 0 | 190.000 |
| L002 | 50.000 | 0 | 0 | 50.000 |
| L004 | 200.000 | 20.000 | 30.000 | 150.000 |
| **Tổng** | **450.000** | **30.000** | **30.000** | **390.000** |

L003 pending và L005 cancelled không đóng góp vào metric này. L006 bị cách ly vì quantity không hợp lệ.

### 5.2. Kết quả kỳ vọng sau xử lý

- Tổng dòng đầu vào: 6.
- Dòng hợp lệ về schema và rule minh họa: 5.
- Dòng quarantine: 1 (L006).
- Dòng completed hợp lệ: 3.
- Số order completed duy nhất: 2 (O1001, O1003).
- Giá trị thuần của dòng thuộc đơn completed: 390.000 VND.

Các con số trên là expected result của fixture. Khi code thay đổi, dùng chúng làm kiểm tra đối chiếu cho ví dụ; không dùng làm benchmark cho dữ liệu thật.

## 6. Thiết kế data dictionary

Một dictionary tốt không chỉ có tên và kiểu dữ liệu. Nên có các trường mô tả sau:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| Column name | Tên kỹ thuật trong schema |
| Business name | Tên dễ hiểu với người dùng |
| Definition | Định nghĩa nghiệp vụ chính xác |
| Data type | Kiểu lưu trữ và kiểu logic |
| Grain | Đơn vị mà trường mô tả |
| Nullable | Có được phép null không |
| Allowed values/range | Miền giá trị hoặc danh mục hợp lệ |
| Unit/currency | Đơn vị đo |
| Timezone | Quy ước thời gian nếu có |
| Source | Nguồn tạo trường |
| Transformation | Công thức hoặc logic dẫn xuất |
| Quality rule | Rule kiểm tra liên quan |
| Owner | Người/nhóm xác nhận định nghĩa |
| Sensitivity | Mức phân loại dữ liệu |
| Example | Ví dụ không nhạy cảm |

### 6.1. Dictionary cho bảng order lines

| Cột | Kiểu | Null? | Định nghĩa và quy tắc |
| --- | --- | --- | --- |
| order_line_id | string | Không | Khóa duy nhất của dòng đơn; không rỗng |
| order_id | string | Không | Mã đơn; được lặp giữa các dòng sản phẩm |
| customer_id | string | Có điều kiện | Mã khách; null được phép với guest order nếu nguồn xác nhận |
| order_ts | timestamp with timezone | Không | Thời điểm đặt đơn; chuẩn hóa timezone nghiệp vụ |
| order_status | category | Không | Trạng thái canonical: pending, confirmed, completed, cancelled |
| quantity | decimal | Không | Số lượng trên dòng; lớn hơn 0 |
| unit_price_vnd | decimal | Không | Giá đơn vị VND; không âm |
| discount_vnd | decimal | Không | Giảm giá phân bổ cho dòng; từ 0 đến gross line |
| refund_vnd | decimal | Không | Refund phân bổ lũy kế đến snapshot; không vượt giá trị sau discount nếu không có adjustment được duyệt |
| currency | string | Không | Mã tiền tệ ISO hoặc enum được thống nhất; ví dụ chỉ VND |

Nếu refund được lưu thành nhiều sự kiện, nên có bảng refund event riêng và dictionary riêng cho bảng đó. Trường refund_vnd trong fixture là tổng refund đã phân bổ vào dòng tại snapshot, không thay thế sổ sự kiện gốc.

### 6.2. Dictionary cho trường dẫn xuất

| Trường dẫn xuất | Công thức | Điều kiện |
| --- | --- | --- |
| gross_line_vnd | quantity × unit_price_vnd | Quantity và price hợp lệ |
| net_line_vnd | gross − discount − refund | Refund/discount đã được phân bổ và xác nhận |
| order_month | Tháng của order_ts theo timezone nghiệp vụ | Timestamp hợp lệ |
| completed_net_line_vnd | net_line_vnd nếu order_status=completed, ngược lại 0/không tính | Trạng thái canonical và policy metric |

Nên phân biệt “không tính” với giá trị 0. Nếu pending order có net line amount tiềm năng nhưng chưa được tính vào metric completed, đừng ghi nó như một giao dịch hoàn tất có doanh thu bằng 0. Có thể giữ trường net_line_vnd riêng và filter status trong metric query.

## 7. Viết dictionary có thể công bố

Một file Markdown dễ đọc phù hợp với reviewer. Với schema lớn, có thể lưu nguồn cấu trúc dạng YAML/JSON/CSV và sinh trang Markdown từ nguồn đó. Dù dùng định dạng nào, cần một nguồn định nghĩa chuẩn để tránh hai bản dictionary lệch nhau.

Mẫu:

~~~markdown
# Data Dictionary — order_line_snapshot

## Dataset overview
- Purpose:
- Grain:
- Primary key:
- Snapshot/as-of:
- Source:
- Owner:
- Time zone:
- Currency:
- Sharing classification:

## Columns

| Column | Type | Nullable | Definition | Rule | Owner |
| --- | --- | --- | --- | --- | --- |
| order_line_id | string | No | Unique order line key | Unique and non-null | Data owner |
| order_id | string | No | Parent order key | Non-null | Sales Ops |
| quantity | decimal | No | Units on this line | Greater than zero | Sales Ops |

## Derived metrics
- gross_line_vnd:
- net_line_vnd:
- completed_net_line_vnd:

## Known limitations
- ...

## Change history
- Version:
- Effective date:
- Approved by:
~~~

Không để dấu ba chấm hoặc placeholder trong bản công bố cuối. Điền nội dung thực tế, ghi rõ “chưa xác định” nếu thiếu thông tin và chỉ publish khi owner chấp nhận trạng thái đó.

### 7.1. Không dùng dictionary để thay thế metric contract

Dictionary giải thích cột. Metric contract còn cần population, numerator, denominator, time window, filters, aggregation grain, exclusions và owner. Ví dụ conversion rate phải nói rõ người đủ điều kiện, người chuyển đổi, cửa sổ tính và cách xử lý người dùng trùng.

## 8. Quy tắc làm sạch cần có cấu trúc

Mỗi rule nên có các trường:

- Rule ID và version.
- Dataset/table/column áp dụng.
- Mô tả vấn đề.
- Điều kiện phát hiện.
- Severity.
- Cách xử lý.
- Có tự động sửa hay cần review.
- Ảnh hưởng đến metric.
- Owner phê duyệt.
- Ngày hiệu lực và lịch sử thay đổi.

Ví dụ:

| Rule ID | Điều kiện | Severity | Xử lý |
| --- | --- | --- | --- |
| ORD-001 | order_line_id null | Critical | Quarantine; không tạo khóa giả |
| ORD-002 | order_line_id duplicate | Critical | Quarantine các dòng liên quan, điều tra ingestion |
| ORD-003 | order_ts không parse được | High | Quarantine; không tự đoán ngày |
| ORD-004 | quantity ≤ 0 | High | Quarantine và yêu cầu nguồn xác minh |
| ORD-005 | unit_price_vnd < 0 | High | Quarantine hoặc xử lý adjustment theo contract |
| ORD-006 | discount < 0 hoặc discount > gross | High | Quarantine; kiểm tra phân bổ |
| ORD-007 | refund < 0 hoặc refund > amount after discount | High | Review refund event và allocation |
| ORD-008 | currency không thuộc danh mục | High | Quarantine; không cộng khác currency |
| ORD-009 | order_status có khoảng trắng/khác hoa thường | Low | Chuẩn hóa chuỗi nếu mapping đã phê duyệt |
| ORD-010 | customer_id null với guest order | Informational | Giữ null nếu nguồn xác nhận guest checkout |
| ORD-011 | order_status không thuộc canonical enum | High | Quarantine và xác minh mapping với owner nguồn |
| ORD-012 | Trường bắt buộc khác bị null | High | Quarantine theo contract và báo owner nguồn |

### 8.1. Không “sửa cho đẹp” dữ liệu

Một số cách làm nguy hiểm:

- Thay quantity bằng 1 khi gặp 0.
- Thay giá âm thành 0 mà không biết đó là refund hay adjustment.
- Gán ngày hiện tại cho timestamp thiếu.
- Điền customer_id bằng một mã chung rồi đếm thành một khách hàng.
- Xóa duplicate mà không xác định bản ghi nào đúng.
- Chuyển mọi status lạ thành completed.
- Loại outlier chỉ vì làm biểu đồ khó nhìn.

Làm sạch phải giữ được ý nghĩa nghiệp vụ. Nếu không thể xác định giá trị đúng, cách an toàn thường là cách ly, gắn reason và yêu cầu chủ nguồn xác minh.

### 8.2. Phân loại cách xử lý

| Disposition | Khi sử dụng | Có thay đổi dữ liệu gốc? |
| --- | --- | --- |
| Normalize | Biến thể định dạng đã có mapping được duyệt, ví dụ trim whitespace | Không; tạo cột chuẩn hóa |
| Derive | Tạo cột mới từ công thức được định nghĩa | Không |
| Correct | Sửa theo nguồn có thẩm quyền hoặc quy tắc được duyệt | Có ở lớp curated, lưu audit |
| Quarantine | Không đủ căn cứ để dùng | Không; giữ bản ghi và reason |
| Exclude from metric | Bản ghi hợp lệ nhưng không thuộc population/metric | Không xóa khỏi dataset gốc |
| Accept with warning | Sai lệch nhỏ trong tolerance được duyệt | Không sửa ngầm |

Không ghi đè raw. Mọi correction cần lưu giá trị trước/sau, rule, timestamp và actor hoặc process version.

## 9. Severity và ngưỡng chấp nhận

Severity giúp xác định phản ứng khi một rule thất bại:

- **Critical:** có thể làm sai khóa, nhân bản dữ liệu, lộ thông tin hoặc khiến kết quả không dùng được. Chặn publish cho đến khi xử lý.
- **High:** ảnh hưởng đáng kể đến metric hoặc population. Cách ly, cảnh báo owner và yêu cầu phê duyệt.
- **Medium:** ảnh hưởng có giới hạn; có thể publish với cảnh báo nếu owner chấp nhận và tác động được lượng hóa.
- **Low:** vấn đề định dạng hoặc metadata không làm thay đổi kết quả; chuẩn hóa có kiểm soát.
- **Informational:** ghi nhận tình huống hợp lệ như guest customer hoặc trường không áp dụng.

Ngưỡng không nên đặt tùy ý. Ví dụ duplicate primary key có thể yêu cầu 0; tỷ lệ missing optional customer_id có thể được chấp nhận tùy business process. Mỗi threshold cần lý do, owner và phạm vi áp dụng.

### 9.1. Ma trận hành động

| Severity | Hành động mặc định | Publish? |
| --- | --- | --- |
| Critical | Dừng pipeline, quarantine, escalation | Không |
| High | Cách ly bản ghi, thông báo owner, đánh giá ảnh hưởng | Chỉ khi có phê duyệt ngoại lệ rõ |
| Medium | Báo cáo ảnh hưởng và xin chấp nhận | Có điều kiện |
| Low | Normalize theo mapping đã duyệt, ghi log | Có |
| Informational | Theo dõi và báo cáo | Có |

Nếu có ngoại lệ được chấp nhận, ghi người phê duyệt, thời hạn, phạm vi, ảnh hưởng và ngày cần review lại. Không biến ngoại lệ tạm thời thành rule vĩnh viễn mà không xem xét.

## 10. Các chiều chất lượng dữ liệu

Chất lượng không phải một điểm số duy nhất. Một dataset có thể đầy đủ nhưng sai giá trị, hoặc đúng từng dòng nhưng cập nhật quá muộn.

| Chiều | Câu hỏi | Ví dụ kiểm tra |
| --- | --- | --- |
| Completeness | Trường bắt buộc có bị thiếu? | order_id, order_ts không null |
| Uniqueness | Khóa có bị lặp? | order_line_id unique |
| Validity | Giá trị có đúng miền hợp lệ? | quantity > 0, status thuộc enum |
| Consistency | Các trường/bảng có mâu thuẫn? | status nhất quán trong cùng order |
| Timeliness | Dữ liệu có đến đúng SLA? | Snapshot cập nhật trước 08:00 |
| Accuracy | Giá trị có phản ánh đúng thực tế nguồn? | Đối soát chứng từ/hệ thống chủ |
| Integrity | Quan hệ khóa có hợp lệ? | order_id tồn tại trong orders |
| Conformity | Format/đơn vị có thống nhất? | currency, timezone, decimal precision |

Accuracy khó chứng minh chỉ bằng kiểm tra nội bộ. Một giá trị có thể hợp lệ theo format nhưng vẫn sai so với thực tế. Muốn đánh giá accuracy cần đối chiếu nguồn có thẩm quyền, chứng từ, xác nhận nghiệp vụ hoặc quy trình audit.

### 10.1. Không gộp các chiều thành một tỷ lệ duy nhất

Nếu 99,9% trường không null nhưng toàn bộ timestamp bị lệch timezone, dữ liệu vẫn có thể làm sai báo cáo tháng. Hãy công bố từng dimension, các critical failures và phạm vi ảnh hưởng. Nếu dùng composite score, phải giải thích trọng số và không để điểm trung bình che lỗi nghiêm trọng.

## 11. Bảng kiểm tra chất lượng

Một quality report theo lần chạy nên ghi:

| Trường | Ý nghĩa |
| --- | --- |
| run_id | Mã lần chạy |
| dataset | Dataset được kiểm tra |
| snapshot/as_of | Thời điểm dữ liệu |
| rule_id/version | Quy tắc được áp dụng |
| severity | Mức độ |
| rows_scanned | Số dòng được kiểm tra |
| failed_rows | Số dòng vi phạm |
| failure_rate | Tỷ lệ lỗi trên denominator được định nghĩa |
| disposition | Số dòng giữ, sửa, loại metric hoặc quarantine |
| status | PASS, WARN hoặc FAIL |
| owner | Người xử lý |
| reviewed_at | Thời điểm review |
| exception_id | Mã ngoại lệ nếu được chấp nhận |

Ví dụ kết quả với fixture:

| Rule | Kiểm tra | Kết quả | Status |
| --- | --- | ---: | --- |
| ORD-001 | order_line_id null | 0/6 | PASS |
| ORD-002 | Duplicate order_line_id | 0/6 | PASS |
| ORD-003 | order_ts không hợp lệ | 0/6 | PASS |
| ORD-004 | quantity ≤ 0 | 1/6 | FAIL |
| ORD-005 | unit price âm | 0/6 | PASS |
| ORD-006 | Discount vượt gross | 0/6 | PASS |
| ORD-007 | Refund vượt sau discount | 0/6 | PASS |
| ORD-008 | Currency không hợp lệ | 0/6 | PASS |
| ORD-009 | Status cần chuẩn hóa định dạng | 0/6 | PASS |
| ORD-011 | Trạng thái ngoài canonical enum | 0/6 | PASS |
| ORD-012 | Trường bắt buộc khác bị null | 0/6 | PASS |

Vì ORD-004 có severity High trong ví dụ, dòng L006 được cách ly. Tập curated có 5 dòng. Pipeline có thể tiếp tục tạo metric nếu rule cho phép xử lý theo quarantine và không có Critical failure; quality report vẫn phải thể hiện High failure và số dòng bị loại.

### 11.1. Định nghĩa denominator

Failure rate phải ghi rõ mẫu số. Ví dụ:

- Số dòng có quantity không hợp lệ / tổng số dòng được kiểm tra.
- Số order_id orphan / số payment rows.
- Số customer_id null / số order lines.
- Số ngày trễ SLA / số ngày có lịch chạy.

Không dùng một denominator chung cho mọi rule. Không so tỷ lệ giữa hai kỳ nếu population hoặc cách tính mẫu số đã thay đổi mà không giải thích.

## 12. SQL: kiểm tra schema, khóa và miền giá trị

Ví dụ PostgreSQL. Bảng nguồn được giả định là order_lines_raw; các tên cột và enum chỉ dùng cho fixture.

### Ô 1 — Kiểm tra completeness và uniqueness

~~~sql
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE order_line_id IS NULL
    ) AS missing_line_id,
    COUNT(*) FILTER (
        WHERE order_id IS NULL
    ) AS missing_order_id,
    COUNT(*) FILTER (
        WHERE order_ts IS NULL
    ) AS missing_order_ts
FROM order_lines_raw;

SELECT
    order_line_id,
    COUNT(*) AS row_count
FROM order_lines_raw
GROUP BY order_line_id
HAVING order_line_id IS NULL
    OR COUNT(*) > 1;
~~~

### Ô 2 — Kiểm tra miền giá trị và phép tính

~~~sql
SELECT
    order_line_id,
    quantity,
    unit_price_vnd,
    discount_vnd,
    refund_vnd,
    currency
FROM order_lines_raw
WHERE quantity IS NULL
   OR quantity <= 0
   OR unit_price_vnd IS NULL
   OR unit_price_vnd < 0
   OR discount_vnd IS NULL
   OR discount_vnd < 0
   OR refund_vnd IS NULL
   OR refund_vnd < 0
   OR discount_vnd > quantity * unit_price_vnd
   OR refund_vnd > (
       quantity * unit_price_vnd - discount_vnd
   )
   OR currency <> 'VND';
~~~

### Ô 3 — Kiểm tra trạng thái và tính nhất quán trong đơn

~~~sql
SELECT
    order_line_id,
    order_status
FROM order_lines_raw
WHERE LOWER(BTRIM(order_status)) NOT IN (
    'pending',
    'confirmed',
    'completed',
    'cancelled'
)
   OR order_status IS NULL;

SELECT
    order_line_id,
    order_status AS raw_status,
    LOWER(BTRIM(order_status)) AS normalized_status
FROM order_lines_raw
WHERE order_status IS NOT NULL
  AND order_status <> LOWER(BTRIM(order_status));

SELECT
    order_id,
    COUNT(DISTINCT order_status) AS status_count
FROM order_lines_raw
GROUP BY order_id
HAVING COUNT(DISTINCT order_status) > 1;
~~~

Nếu hệ thống có trạng thái ở cấp dòng sản phẩm, nhiều status trong cùng order có thể hợp lệ. Chỉ áp dụng rule consistency nếu data contract xác nhận order_status là thuộc tính cấp đơn được lặp lại trên các dòng. Không biến giả định của ví dụ thành quy tắc chung.

## 13. Python: kiểm tra và cách ly bản ghi lỗi

Đoạn code dưới đây dùng pandas để minh họa. Nó giữ DataFrame raw, tạo các cột chuẩn hóa, xác định lỗi và chia dữ liệu thành valid/quarantine. Không ghi đè file nguồn.

### Ô 4 — Tạo fixture và chuẩn hóa kiểu

~~~python
import pandas as pd
import numpy as np

raw = pd.DataFrame(
    [
        ("L001", "O1001", "C001", "2026-02-02T10:00:00+07:00",
         "completed", 2, 100000, 10000, 0, "VND"),
        ("L002", "O1001", "C001", "2026-02-02T10:00:00+07:00",
         "completed", 1, 50000, 0, 0, "VND"),
        ("L003", "O1002", "C002", "2026-02-03T12:00:00+07:00",
         "pending", 1, 150000, 0, 0, "VND"),
        ("L004", "O1003", "C003", "2026-02-04T09:00:00+07:00",
         "completed", 1, 200000, 20000, 30000, "VND"),
        ("L005", "O1004", "C004", "2026-02-05T11:00:00+07:00",
         "cancelled", 1, 80000, 0, 0, "VND"),
        ("L006", "O1005", "C005", "2026-02-06T08:00:00+07:00",
         "completed", 0, 120000, 0, 0, "VND"),
    ],
    columns=[
        "order_line_id",
        "order_id",
        "customer_id",
        "order_ts",
        "order_status",
        "quantity",
        "unit_price_vnd",
        "discount_vnd",
        "refund_vnd",
        "currency",
    ],
)

df = raw.copy()

numeric_columns = [
    "quantity",
    "unit_price_vnd",
    "discount_vnd",
    "refund_vnd",
]

for column in numeric_columns:
    df[column] = pd.to_numeric(df[column], errors="coerce")

df["order_ts"] = pd.to_datetime(
    df["order_ts"],
    errors="coerce",
    utc=True,
)

status_raw = df["order_status"].astype("string")
df["order_status"] = (
    df["order_status"]
    .astype("string")
    .str.strip()
    .str.lower()
)
df["status_normalized"] = (
    status_raw.notna()
    & status_raw.str.strip().str.lower().ne(df["order_status"])
)

df["currency"] = (
    df["currency"]
    .astype("string")
    .str.strip()
    .str.upper()
)

assert len(raw) == 6
assert raw["order_line_id"].is_unique
~~~

### Ô 5 — Tạo các cờ kiểm tra

~~~python
allowed_statuses = {
    "pending",
    "confirmed",
    "completed",
    "cancelled",
}

df["gross_line_vnd"] = (
    df["quantity"] * df["unit_price_vnd"]
)

issues = pd.DataFrame(index=df.index)

required_columns = [
    "order_line_id",
    "order_id",
    "order_ts",
    "order_status",
    "quantity",
    "unit_price_vnd",
    "discount_vnd",
    "refund_vnd",
    "currency",
]

issues["missing_line_id"] = df["order_line_id"].isna()
other_required_columns = [
    column for column in required_columns
    if column != "order_line_id"
]
issues["missing_other_required"] = (
    df[other_required_columns].isna().any(axis=1)
)
issues["duplicate_line_id"] = (
    df["order_line_id"].duplicated(keep=False)
)
issues["invalid_status"] = (
    ~df["order_status"].isin(allowed_statuses)
)
issues["invalid_quantity"] = (
    df["quantity"].isna() | df["quantity"].le(0)
)
issues["invalid_unit_price"] = (
    df["unit_price_vnd"].isna()
    | df["unit_price_vnd"].lt(0)
)
issues["invalid_discount"] = (
    df["discount_vnd"].isna()
    | df["discount_vnd"].lt(0)
    | df["discount_vnd"].gt(df["gross_line_vnd"])
)
issues["invalid_refund"] = (
    df["refund_vnd"].isna()
    | df["refund_vnd"].lt(0)
    | df["refund_vnd"].gt(
        df["gross_line_vnd"] - df["discount_vnd"]
    )
)
issues["invalid_currency"] = df["currency"].ne("VND")
issues["invalid_timestamp"] = df["order_ts"].isna()

df["quality_pass"] = ~issues.any(axis=1)
df["quality_reason"] = issues.apply(
    lambda row: ", ".join(
        row.index[row].tolist()
    ),
    axis=1,
)

valid = df.loc[df["quality_pass"]].copy()
quarantine = df.loc[~df["quality_pass"]].copy()

assert len(valid) == 5
assert len(quarantine) == 1
assert quarantine["order_line_id"].tolist() == ["L006"]
~~~

Trong hệ thống thật, cần thêm rule kiểm tra status consistency theo order nếu contract quy định trạng thái cấp đơn. Nếu customer_id được phép null với guest checkout, không đưa customer_id vào required_columns; thay vào đó tạo rule riêng để đo tỷ lệ guest order.

### Ô 6 — Tạo metric và đối soát

~~~python
completed = valid.loc[
    valid["order_status"].eq("completed")
].copy()

completed["net_line_vnd"] = (
    completed["gross_line_vnd"]
    - completed["discount_vnd"]
    - completed["refund_vnd"]
)

completed["order_ts_local"] = (
    completed["order_ts"]
    .dt.tz_convert("Asia/Ho_Chi_Minh")
)

completed["order_month"] = (
    completed["order_ts_local"]
    .dt.tz_localize(None)
    .dt.to_period("M")
    .dt.to_timestamp()
)

summary = {
    "input_rows": len(raw),
    "valid_rows": len(valid),
    "quarantine_rows": len(quarantine),
    "completed_lines": len(completed),
    "completed_orders": completed["order_id"].nunique(),
    "completed_net_value_vnd": completed["net_line_vnd"].sum(),
}

assert summary["input_rows"] == 6
assert summary["valid_rows"] == 5
assert summary["quarantine_rows"] == 1
assert summary["completed_lines"] == 3
assert summary["completed_orders"] == 2
assert np.isclose(
    summary["completed_net_value_vnd"],
    390000,
)

print(summary)
~~~

### Ô 7 — Tạo quality report theo rule

~~~python
quality_report = pd.DataFrame(
    {
        "rule_id": [
            "ORD-001",
            "ORD-002",
            "ORD-003",
            "ORD-004",
            "ORD-005",
            "ORD-006",
            "ORD-007",
            "ORD-008",
            "ORD-009",
            "ORD-011",
            "ORD-012",
        ],
        "failed_rows": [
            int(issues["missing_line_id"].sum()),
            int(issues["duplicate_line_id"].sum()),
            int(issues["invalid_timestamp"].sum()),
            int(issues["invalid_quantity"].sum()),
            int(issues["invalid_unit_price"].sum()),
            int(issues["invalid_discount"].sum()),
            int(issues["invalid_refund"].sum()),
            int(issues["invalid_currency"].sum()),
            0,
            int(issues["invalid_status"].sum()),
            int(issues["missing_other_required"].sum()),
        ],
        "normalized_rows": [
            0, 0, 0, 0, 0, 0, 0, 0,
            int(df["status_normalized"].sum()),
            0, 0,
        ],
    }
)

quality_report["rows_scanned"] = len(df)
quality_report["failure_rate"] = (
    quality_report["failed_rows"]
    / quality_report["rows_scanned"]
)

quality_report["status"] = np.select(
    [
        quality_report["failed_rows"].gt(0),
        quality_report["normalized_rows"].gt(0),
    ],
    ["FAIL", "WARN"],
    default="PASS",
)

assert quality_report.loc[
    quality_report["rule_id"].eq("ORD-004"),
    "failed_rows",
].iloc[0] == 1

print(quality_report)
~~~

Đây là báo cáo minh họa đơn giản. Trong production, failed_rows cần đếm theo định nghĩa rõ: số bản ghi vi phạm rule, không phải số ô lỗi. Nếu một dòng vi phạm ba rule, tổng failed_rows giữa các rule có thể lớn hơn số dòng quarantine. Báo cáo cần thêm run_id, snapshot, rule_version, severity, disposition, owner và review status.

Với rule normalize như ORD-009, theo dõi số dòng đã chuẩn hóa riêng trong normalized_rows. Nếu có chuẩn hóa tự động đã được phê duyệt, báo WARN khi số dòng đó lớn hơn0; không tính chúng là quarantine chỉ vì khác định dạng ban đầu.

## 14. Lưu cleaning log và quarantine

Quarantine không phải thùng rác. Nó là vùng giữ bản ghi không đủ điều kiện dùng, kèm lý do và khả năng truy vết.

Một cleaning log nên có:

| Trường | Ý nghĩa |
| --- | --- |
| run_id | Mã lần xử lý |
| source_record_id | Khóa bản ghi nguồn |
| source_snapshot | Snapshot hoặc batch nguồn |
| rule_id/version | Rule phát hiện |
| issue_code | Mã lỗi |
| raw_value | Giá trị gốc nếu được phép lưu |
| normalized_value | Giá trị chuẩn hóa nếu có |
| disposition | normalize, correct, quarantine, exclude, warning |
| reason | Lý do xử lý |
| processed_at | Thời điểm |
| process_version | Phiên bản code/pipeline |
| reviewed_by | Người review nếu cần |
| exception_id | Ngoại lệ được phê duyệt nếu có |

Không lưu raw_value nhạy cảm trong log công khai. Với dữ liệu nội bộ, chỉ lưu thông tin cần thiết theo quyền truy cập và retention policy. Portfolio có thể dùng mã giả và reason tổng hợp.

### 14.1. Quarantine lifecycle

1. Pipeline phát hiện vi phạm và tạo issue record.
2. Bản ghi được giữ nguyên trong vùng cách ly có kiểm soát.
3. Owner nguồn hoặc data steward điều tra.
4. Nếu xác định được giá trị đúng, correction được ghi với audit trail.
5. Nếu không xác định được, bản ghi tiếp tục bị loại khỏi metric hoặc xử lý theo quyết định được duyệt.
6. Quality report được cập nhật theo run mới; lịch sử run cũ vẫn giữ.

Không sửa bản ghi quarantine trực tiếp mà không lưu giá trị trước/sau và người hoặc process thực hiện.

## 15. Đối soát trước và sau làm sạch

Đối soát giúp phát hiện trường hợp pipeline vô tình làm mất dữ liệu hoặc nhân bản giá trị.

Với fixture:

| Kiểm tra | Giá trị |
| --- | ---: |
| Input rows | 6 |
| Valid rows | 5 |
| Quarantine rows | 1 |
| Valid + quarantine | 6 |
| Completed lines | 3 |
| Completed distinct orders | 2 |
| Completed net value | 390.000 VND |

Các bất biến:

\[
input\_rows = valid\_rows + quarantine\_rows
\]

\[
completed\_net =
\sum (quantity \times unit\_price - discount - refund)
\]

trên các dòng hợp lệ thuộc đơn completed.

### 15.1. Kiểm tra tổng tiền

Không phải lúc nào tổng raw cũng bằng tổng curated vì có dòng bị loại hoặc điều chỉnh. Hãy đối chiếu theo từng nhóm:

- Gross value trước làm sạch.
- Discount và refund.
- Giá trị của dòng hợp lệ.
- Giá trị của dòng quarantine.
- Giá trị không thuộc metric do status.
- Giá trị bị loại theo filter có chủ đích.

Giải thích mọi chênh lệch. Không chỉ ghi “sau làm sạch tổng giảm” mà không chỉ ra dòng nào và rule nào gây ra thay đổi.

## 16. Công bố bảng kiểm tra chất lượng

Một quality report nên trình bày cả summary và chi tiết:

### 16.1. Summary

- Dataset, snapshot, run_id và schema version.
- Tổng số dòng và số dòng quarantine.
- Số rule PASS/WARN/FAIL.
- Critical/high issues đang mở.
- Tình trạng SLA và độ trễ dữ liệu.
- Quyết định publish: approved, approved with warning hoặc blocked.

### 16.2. Chi tiết theo rule

Mỗi rule ghi:

- Rule ID/version.
- Severity và điều kiện kiểm tra.
- Denominator và failed rows.
- Failure rate.
- Sample lỗi đã được bảo vệ.
- Disposition.
- Owner và due date.
- Exception/approval nếu có.

### 16.3. Trạng thái publish

| Trạng thái | Điều kiện |
| --- | --- |
| APPROVED | Không còn Critical/High failure; các rule bắt buộc đạt |
| APPROVED_WITH_WARNING | Có Medium/Low issue đã lượng hóa, owner chấp nhận |
| BLOCKED | Có Critical failure hoặc High issue chưa được xử lý/duyệt |
| PRELIMINARY | Dữ liệu chưa đủ maturity hoặc backfill chưa hoàn tất |

Không dùng PASS tổng thể nếu có Critical failure bị che bởi nhiều rule khác đạt. Nên hiển thị rõ số lượng và mức độ issue, không chỉ một điểm chất lượng tổng hợp.

## 17. Quản lý phiên bản dictionary và cleaning rules

Schema và nghiệp vụ thay đổi theo thời gian. Cần lưu phiên bản để biết báo cáo nào dùng định nghĩa nào.

Một thay đổi có thể là:

- Thêm cột mới.
- Đổi kiểu dữ liệu.
- Đổi enum trạng thái.
- Thay đổi grain.
- Đổi timezone hoặc quy tắc lấy tháng.
- Thay đổi công thức net amount.
- Thay đổi severity hoặc ngưỡng chất lượng.

Mỗi thay đổi nên có:

| Trường | Nội dung |
| --- | --- |
| Version | Phiên bản dictionary/rule |
| Effective date | Ngày bắt đầu áp dụng |
| Change | Mô tả thay đổi |
| Reason | Lý do nghiệp vụ/kỹ thuật |
| Impact | Dataset, metric, report bị ảnh hưởng |
| Owner | Người đề xuất |
| Approver | Người phê duyệt |
| Migration/backfill | Có cần chạy lại dữ liệu lịch sử không? |
| Compatibility | Có phá vỡ consumer hiện tại không? |

Nếu công thức metric thay đổi, không âm thầm ghi đè định nghĩa cũ. Tạo version mới và xác định báo cáo lịch sử có được tính lại hay giữ theo định nghĩa tại thời điểm công bố.

## 18. Bảo vệ dữ liệu khi công bố

Data dictionary và quality report có thể vô tình tiết lộ thông tin nhạy cảm. Tên trường, ví dụ giá trị, số lượng lỗi hiếm hoặc mẫu bản ghi có thể làm lộ hệ thống và người dùng.

Nguyên tắc:

- Chỉ công bố metadata cần thiết cho người đọc.
- Dùng dữ liệu giả lập hoặc dữ liệu công khai có giấy phép phù hợp.
- Không đưa email, số điện thoại, địa chỉ, token, account ID hoặc dữ liệu định danh vào ví dụ.
- Không công bố đường dẫn nội bộ, tên bảng production hoặc thông tin hạ tầng nhạy cảm.
- Không hiển thị sample lỗi chứa dữ liệu cá nhân trong quality report công khai.
- Giới hạn quyền truy cập vào quarantine và cleaning log.
- Xác định retention period và quy trình xóa.
- Review license và quyền chia sẻ trước khi publish.

Ẩn tên hoặc thay ID bằng mã khác chưa chắc đã ẩn danh. Tổ hợp ngày, địa điểm, giá trị và hành vi hiếm vẫn có thể tái nhận diện. Nếu không chắc, dùng dữ liệu tổng hợp.

## 19. Mẫu tài liệu có thể đưa vào portfolio

Một repository portfolio có thể tổ chức phần data documentation như sau:

~~~text
project/
├── README.md
├── docs/
│   ├── data-dictionary.md
│   ├── cleaning-rules.md
│   ├── data-quality-report.md
│   ├── metric-contract.md
│   └── change-log.md
├── schemas/
│   └── order-line-schema.yml
├── sql/
│   └── quality-checks.sql
├── src/
│   └── validate_data.py
├── tests/
│   └── test_quality_rules.py
└── data/
    └── sample/
        └── orders-synthetic.csv
~~~

Chỉ tạo những file thực sự có nội dung và được duy trì. Không cần tạo file rỗng để làm repository trông đầy đủ. Với dự án nhỏ, có thể gộp metric contract vào dictionary; với dự án nhiều consumer, nên tách riêng.

### 19.1. Mẫu schema YAML

~~~yaml
dataset:
  name: order_line_snapshot
  version: "1.0.0"
  grain: one row per order line
  primary_key:
    - order_line_id
  owner: sales_operations
  timezone: Asia/Ho_Chi_Minh
  currency: VND

columns:
  - name: order_line_id
    type: string
    nullable: false
    description: Unique identifier for an order line
    rules:
      - ORD-001
      - ORD-002

  - name: quantity
    type: decimal
    nullable: false
    unit: item
    description: Quantity on the order line
    rules:
      - ORD-004

  - name: order_status
    type: string
    nullable: false
    allowed_values:
      - pending
      - confirmed
      - completed
      - cancelled
    rules:
      - ORD-009
~~~

Đây là cấu trúc minh họa. Nếu schema được sinh tự động, phải kiểm tra file sinh ra và đảm bảo dictionary có đủ định nghĩa nghiệp vụ, không chỉ phản ánh kiểu cột trong database.

## 20. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dictionary chỉ có tên và kiểu cột | Không biết ý nghĩa, grain, đơn vị | Bổ sung definition, grain, nullability, owner |
| Không định nghĩa khóa | Đếm trùng và join sai | Ghi primary/business/foreign key |
| Coi mọi null là lỗi | Làm mất trường hợp hợp lệ | Định nghĩa null semantics từng cột |
| Xóa duplicate tùy tiện | Có thể loại bản ghi đúng | Xác định khóa và quy tắc survivorship |
| Điền giá trị thiếu bằng 0 | Làm thay đổi metric | Phân biệt missing, zero và not applicable |
| Sửa raw trực tiếp | Mất lineage | Giữ raw bất biến, tạo curated output |
| Không có cleaning log | Không biết dòng bị thay đổi vì sao | Lưu rule, reason, before/after |
| Chỉ báo cáo một quality score | Che Critical failure | Báo theo rule và severity |
| Threshold không có owner | Không ai chịu trách nhiệm khi thay đổi | Ghi approver và lý do |
| Không đối soát trước/sau | Mất hoặc nhân bản dữ liệu | Reconciliation theo grain và metric |
| Dùng status chưa canonical | KPI không nhất quán | Mapping trạng thái được phê duyệt |
| Công bố sample production | Rủi ro privacy và quyền dữ liệu | Dùng synthetic/public data |
| Không version dictionary | Không giải thích được số liệu lịch sử | Version, effective date và change log |
| Gọi accuracy bằng validity | Giá trị hợp lệ vẫn có thể sai thực tế | Đối chiếu nguồn có thẩm quyền |

## 21. Bài tập thực hành

**Bài 1 — Grain.** Một đơn hàng có ba sản phẩm và do đó có ba dòng trong order_lines. Xác định grain, primary key và vì sao order_id không unique trong bảng này.

**Bài 2 — Data dictionary.** Viết định nghĩa cho quantity, unit_price_vnd, discount_vnd và refund_vnd. Ghi kiểu, đơn vị, nullability và rule kiểm tra.

**Bài 3 — Null semantics.** customer_id null ở guest checkout có nên quarantine không? Nêu điều kiện để chấp nhận.

**Bài 4 — Cleaning rules.** Viết rule cho quantity bằng 0, duplicate order_line_id và order_ts không parse được. Chọn severity và disposition.

**Bài 5 — Data quality dimensions.** Phân loại các kiểm tra: order_id null, quantity âm, order_id không tồn tại trong bảng orders, snapshot đến trễ và giá trị khác chứng từ.

**Bài 6 — Tính giá trị thuần.** Tính gross và net cho L001, L002, L004; xác định tổng net value của completed lines.

**Bài 7 — SQL.** Viết truy vấn tìm dòng có discount lớn hơn gross hoặc refund lớn hơn giá trị sau discount.

**Bài 8 — Python.** Tạo quality flags cho quantity, status và currency; đưa bản ghi vi phạm vào quarantine.

**Bài 9 — Đối soát.** Chứng minh input_rows bằng valid_rows cộng quarantine_rows. Nêu các chỉ số cần đối soát ngoài row count.

**Bài 10 — Severity.** Duplicate primary key có nên chỉ WARN không? Giải thích ảnh hưởng và điều kiện chặn publish.

**Bài 11 — Quality report.** Thiết kế một dòng báo cáo có run_id, rule_id, denominator, failed_rows, failure_rate, status và owner.

**Bài 12 — Versioning.** Nếu công thức net_line_vnd thay đổi để xử lý refund theo sự kiện thay vì snapshot tổng, cần cập nhật tài liệu và báo cáo lịch sử thế nào?

**Bài 13 — Accuracy.** Vì sao kiểm tra quantity > 0 không chứng minh quantity chính xác? Cần đối chiếu nguồn nào?

**Bài 14 — Publish review.** Dataset có 1% customer_id null hợp lệ do guest checkout và một Critical duplicate line key chưa xử lý. Có thể publish không? Nêu lý do và trạng thái.

## 22. Đáp án tự đối chiếu

1. **Bài 1:** Grain là một dòng sản phẩm trong đơn. order_line_id là primary key duy nhất. order_id lặp vì một đơn có nhiều sản phẩm; dùng COUNT(DISTINCT order_id) khi đếm đơn.

2. **Bài 2:** quantity là decimal/number of items, bắt buộc lớn hơn0; unit_price_vnd là decimal VND không âm; discount_vnd là số tiền giảm phân bổ trên dòng, từ0 đến gross; refund_vnd là tổng refund được phân bổ đến snapshot, không vượt giá trị sau discount nếu không có adjustment được duyệt. Mọi trường phải có currency và owner rõ.

3. **Bài 3:** Không nhất thiết. Nếu nguồn xác nhận guest checkout hợp lệ, customer_id nullable và cần báo tỷ lệ guest. Nếu contract yêu cầu mọi đơn có customer_id, đó là lỗi cần điều tra. Không tự tạo một customer giả dùng chung.

4. **Bài 4:** quantity=0: High, quarantine và xác minh nguồn; duplicate primary key: Critical, quarantine các dòng liên quan và dừng publish; timestamp không parse: High, quarantine, không tự đoán ngày.

5. **Bài 5:** order_id null là completeness; quantity âm là validity; order_id không tồn tại là integrity; snapshot đến trễ là timeliness; giá trị khác chứng từ là accuracy.

6. **Bài 6:** L001 gross200.000, net190.000; L002 gross50.000, net50.000; L004 gross200.000, net150.000. Tổng completed net value390.000 VND.

7. **Bài 7:** Tính gross=quantity*unit_price_vnd rồi lọc discount_vnd>gross hoặc refund_vnd>(gross-discount_vnd). Bổ sung kiểm tra null và số âm; không chỉ lọc giá trị vượt.

8. **Bài 8:** Tạo boolean flags từ quantity<=0, status không thuộc enum và currency khác VND. Kết hợp các cờ thành quality_pass; giữ dòng lỗi cùng rejection reason trong quarantine, không xóa raw.

9. **Bài 9:** Fixture có6 dòng,5 valid,1 quarantine nên6=5+1. Ngoài row count, đối soát distinct order, gross, discount, refund, net amount, số dòng theo status và giá trị bị cách ly.

10. **Bài 10:** Không. Duplicate primary key có thể làm nhân bản hoặc ghi đè dữ liệu, ảnh hưởng join và metric; thường là Critical, phải chặn publish đến khi xác định bản ghi đúng và xử lý có audit trail.

11. **Bài 11:** Ví dụ: run_id=Q-2026-12-15-01; rule_id=ORD-004; denominator=6 rows; failed_rows=1; failure_rate=16,67%; status=FAIL; owner=Sales Operations/Data Steward. Ghi thêm severity, disposition và due date.

12. **Bài 12:** Tạo version dictionary/rule mới, ghi effective date và lý do; cập nhật code, tests, data dictionary, metric contract và report. Đánh giá backfill có cần thiết không; nếu tính lại lịch sử, lưu version và phân biệt số cũ/mới.

13. **Bài 13:** Quantity=2 là giá trị hợp lệ theo miền nhưng có thể sai so với phiếu xuất hoặc hệ thống kho. Cần đối chiếu nguồn có thẩm quyền như order source, fulfillment record hoặc chứng từ nghiệp vụ.

14. **Bài 14:** Không publish. 1% guest customer_id null có thể được chấp nhận nếu contract cho phép; Critical duplicate primary key chưa xử lý vẫn làm dataset không an toàn. Trạng thái BLOCKED đến khi xử lý và chạy lại kiểm tra.

## 23. Checklist công bố

### Từ điển dữ liệu
- [ ] Dataset có purpose, grain, owner, snapshot và timezone.
- [ ] Primary key và foreign key được định nghĩa.
- [ ] Mỗi cột có business definition, type, unit và nullability.
- [ ] Enum, range và format được ghi.
- [ ] Derived fields có công thức và điều kiện.
- [ ] Metric có population, window, filter và aggregation grain.
- [ ] Sensitivity/classification và phạm vi chia sẻ được review.

### Quy tắc làm sạch
- [ ] Mỗi rule có ID, version, condition và severity.
- [ ] Có disposition: normalize, correct, quarantine, exclude hoặc warning.
- [ ] Raw được giữ nguyên.
- [ ] Correction có before/after và audit trail.
- [ ] Null, duplicate, outlier và timestamp có ngữ nghĩa rõ.
- [ ] Owner/approver và effective date được ghi.
- [ ] Ngoại lệ có lý do, phạm vi và ngày hết hạn/review.

### Bảng kiểm tra chất lượng
- [ ] Mỗi run có run_id, dataset và snapshot.
- [ ] Denominator và failure rate được định nghĩa.
- [ ] Có kết quả theo từng rule và severity.
- [ ] Critical/High failure không bị che bởi điểm tổng.
- [ ] Valid + quarantine khớp input theo quy tắc.
- [ ] Có reconciliation row count và monetary metrics.
- [ ] Owner, due date, disposition và approval được ghi.
- [ ] Publish status là approved, warning, blocked hoặc preliminary.

### Công bố và duy trì
- [ ] Dữ liệu sample được phép chia sẻ và không chứa thông tin nhận diện.
- [ ] Không lộ credential, đường dẫn hoặc metadata nhạy cảm.
- [ ] Dictionary, rules và report có version.
- [ ] README liên kết tới tài liệu liên quan.
- [ ] Reviewer có thể tái lập kiểm tra.
- [ ] Có change log và quy trình cập nhật.

## 24. Ghi nhớ

- Data dictionary giải thích ý nghĩa, grain, kiểu, đơn vị, nullability và owner của dữ liệu.
- Cleaning rules ghi rõ điều kiện phát hiện, severity, disposition và lý do xử lý.
- Quality report mô tả kết quả của một lần chạy, không thay thế định nghĩa dữ liệu.
- Grain và khóa phải được chốt trước khi tính metric hoặc join bảng.
- Null có thể là một trạng thái hợp lệ; không tự động thay bằng0 hoặc “Unknown”.
- Giữ raw bất biến; tạo dữ liệu chuẩn hóa, dữ liệu dẫn xuất và quarantine riêng.
- Không tự đoán giá trị sai; correction cần nguồn có thẩm quyền và audit trail.
- Completeness, uniqueness, validity, consistency, timeliness và accuracy là các chiều khác nhau.
- Một quality score tổng hợp không được che Critical failure.
- Đối soát cả số dòng, khóa, trạng thái và giá trị tiền trước/sau làm sạch.
- Công bố phải có version, owner, effective date và phạm vi chia sẻ.
- Chỉ dùng dữ liệu được phép công bố; fixture giả lập là lựa chọn tốt cho portfolio.

Quy trình **“chốt mục đích và grain → viết dictionary → phê duyệt cleaning rules → chạy quality checks → quarantine và lưu log → đối soát → review severity → công bố version → duy trì change log”** giúp DATA_ANALYTICS tạo ra tài liệu dữ liệu rõ nghĩa, minh bạch và đủ tin cậy để người khác kiểm tra, tái lập và sử dụng.


