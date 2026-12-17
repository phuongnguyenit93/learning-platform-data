# Sử dụng bảng tổng hợp, phân vùng và làm mới tăng dần

Khi dữ liệu bán hàng tăng từ vài nghìn lên hàng trăm triệu dòng, việc truy vấn toàn bộ lịch sử cho mỗi biểu đồ hoặc nạp lại toàn bộ mô hình sau mỗi lần cập nhật sẽ tốn thời gian và tài nguyên. Ba kỹ thuật thường được kết hợp để xử lý vấn đề này là **bảng tổng hợp**, **phân vùng dữ liệu** và **làm mới tăng dần**.

Bảng tổng hợp lưu trước các chỉ số ở một grain đã chọn, ví dụ doanh thu theo ngày, khu vực và nhóm sản phẩm. Phân vùng chia bảng lớn thành các phần vật lý để truy vấn chỉ đọc phần liên quan. Làm mới tăng dần cập nhật dữ liệu mới hoặc một cửa sổ thời gian gần đây thay vì xử lý lại toàn bộ lịch sử ở mỗi lần refresh.

Ba kỹ thuật giải quyết ba bài toán khác nhau. Bảng tổng hợp giảm khối lượng phép tính lặp lại; phân vùng giảm dữ liệu cần quét; làm mới tăng dần giảm khối lượng dữ liệu cần cập nhật. Nếu thiết kế sai grain, bỏ sót dữ liệu đến muộn hoặc không xử lý bản ghi được sửa/xóa, báo cáo có thể chạy nhanh nhưng cho kết quả sai.

Bài này hướng dẫn thiết kế các kỹ thuật trên trong kho dữ liệu và cách áp dụng qua Power BI, Tableau, Looker và Excel. Ví dụ xuyên suốt là hệ thống báo cáo bán hàng có dữ liệu đơn hàng, dòng hàng, ngày giao dịch, khu vực và nhóm sản phẩm.

Trong module **BUSINESS_INTELLIGENCE**, mục tiêu là xây dựng báo cáo vừa có hiệu năng phù hợp vừa giữ được định nghĩa KPI nhất quán, có thể đối soát và vận hành theo lịch cập nhật rõ ràng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt bảng tổng hợp, materialized view, extract và cache.
2. Xác định grain phù hợp cho bảng tổng hợp.
3. Phân biệt chỉ số cộng được, bán cộng được và không cộng được.
4. Thiết kế bảng tổng hợp theo ngày, khu vực và nhóm sản phẩm.
5. Hiểu phân vùng theo ngày, tháng, thời điểm nạp hoặc khoảng số.
6. Giải thích partition pruning và cách lọc đúng cột phân vùng.
7. Phân biệt partitioning và clustering.
8. Thiết kế cửa sổ refresh tăng dần và thời gian lưu lịch sử.
9. Cấu hình Power BI incremental refresh bằng RangeStart và RangeEnd.
10. Phân biệt incremental extract refresh và full refresh trong Tableau.
11. Hiểu aggregate awareness và incremental PDT trong Looker.
12. Phân biệt refresh dữ liệu trong Excel với incremental refresh của semantic model Power BI.
13. Xử lý dữ liệu đến muộn, cập nhật và xóa bản ghi.
14. Đối soát số liệu, giám sát lịch refresh và xử lý lỗi.

## 1. Ba kỹ thuật và ba mục tiêu khác nhau

### 1.1. Bảng tổng hợp (summary/aggregate table)

Bảng tổng hợp chứa dữ liệu đã được nhóm và tính toán trước. Thay vì mỗi dashboard phải quét bảng chi tiết hàng trăm triệu dòng để tính doanh thu theo ngày và khu vực, hệ thống có thể truy vấn một bảng nhỏ hơn đã tổng hợp theo đúng các chiều cần phân tích.

Ví dụ grain của bảng tổng hợp:

**Một dòng cho mỗi ngày, khu vực và nhóm sản phẩm.**

Các cột có thể gồm:
- Order Date.
- Region.
- Category.
- Net Sales.
- Order Count.
- Units Sold.

Bảng tổng hợp phù hợp với các câu hỏi lặp lại thường xuyên, có cấu trúc nhóm ổn định.

### 1.2. Phân vùng (partitioning)

Phân vùng chia một bảng lớn thành các phần theo một khóa, thường là ngày giao dịch hoặc thời điểm nạp dữ liệu.

Ví dụ bảng Fact Sales được phân vùng theo Order Date. Khi người dùng xem dữ liệu trong tháng 12, hệ quản trị có thể chỉ đọc các phân vùng ngày thuộc tháng đó thay vì quét toàn bộ nhiều năm lịch sử.

Lợi ích phụ thuộc vào việc truy vấn có lọc đúng cột phân vùng và biểu thức lọc có cho phép hệ quản trị loại bỏ phân vùng không liên quan hay không.

### 1.3. Làm mới tăng dần (incremental refresh)

Làm mới tăng dần chỉ xử lý phần dữ liệu mới hoặc phần dữ liệu trong một cửa sổ cập nhật đã xác định.

Ví dụ:
- Lưu trữ dữ liệu 5 năm.
- Mỗi ngày chỉ refresh 7 ngày gần nhất.
- Các phân vùng lịch sử cũ hơn được giữ nguyên.

Cách làm này giảm lượng dữ liệu cần nạp lại. Tuy nhiên, nếu giao dịch của tháng trước được sửa hôm nay mà cửa sổ refresh chỉ có 7 ngày, thay đổi đó có thể bị bỏ sót.

### 1.4. So sánh nhanh

| Kỹ thuật | Tác động chính | Câu hỏi cần trả lời |
|---|---|---|
| Bảng tổng hợp | Giảm phép tính và số dòng truy vấn | Có thể tính trước chỉ số nào? |
| Phân vùng | Giảm dữ liệu vật lý phải đọc | Có thể bỏ qua phần dữ liệu nào? |
| Làm mới tăng dần | Giảm dữ liệu phải cập nhật | Chỉ cần xử lý kỳ nào? |
| Cache | Tái sử dụng kết quả đã truy vấn | Có thể dùng lại kết quả trong bao lâu? |
| Materialized view | Lưu kết quả truy vấn đã tính trước | Có thể duy trì kết quả dẫn xuất nào? |

Các kỹ thuật có thể kết hợp. Một bảng tổng hợp có thể được phân vùng theo ngày và được cập nhật tăng dần mỗi đêm.

### 1.5. Phân biệt bảng tổng hợp với cache

Cache lưu kết quả truy vấn để tái sử dụng trong một khoảng thời gian hoặc theo cơ chế của nền tảng. Bảng tổng hợp là một cấu trúc dữ liệu được thiết kế và lưu trong kho dữ liệu hoặc lớp dẫn xuất.

Cache thường được hệ thống quản lý. Bảng tổng hợp cần có định nghĩa grain, logic cập nhật, kiểm thử và owner.

## 2. Xác định grain trước khi tổng hợp

### 2.1. Grain là gì?

Grain là mức chi tiết mà mỗi dòng dữ liệu đại diện.

Ví dụ:
- Fact Orders: một dòng cho mỗi đơn hàng.
- Fact Order Lines: một dòng cho mỗi sản phẩm trong một đơn.
- Sales Daily: một dòng cho mỗi ngày, khu vực và nhóm sản phẩm.
- Sales Monthly Region: một dòng cho mỗi tháng và khu vực.

Không xác định grain rõ ràng là nguyên nhân phổ biến gây đếm trùng hoặc cộng sai chỉ số.

### 2.2. Ví dụ dữ liệu chi tiết

Bảng order_lines:

| order_line_id | order_id | order_date | region | category | quantity | net_sales |
|---:|---:|---|---|---|---:|---:|
| 1 | 1001 | 2026-12-01 | North | Device | 1 | 100 |
| 2 | 1001 | 2026-12-01 | North | Accessory | 2 | 40 |
| 3 | 1002 | 2026-12-01 | South | Device | 1 | 80 |
| 4 | 1003 | 2026-12-02 | North | Device | 1 | 120 |
| 5 | 1004 | 2026-12-02 | South | Accessory | 3 | 60 |

Một đơn có thể có nhiều dòng và nhiều category. Vì vậy:
- COUNT(*) đếm dòng hàng.
- COUNT(DISTINCT order_id) đếm đơn duy nhất trong phạm vi nhóm hiện tại.
- SUM(net_sales) cộng doanh thu từng dòng.

### 2.3. Chỉ số cộng được

Chỉ số cộng được có thể cộng qua tất cả các chiều mà không làm sai ý nghĩa.

Ví dụ:
- Net Sales.
- Units Sold.
- Số dòng hàng.

Nếu mỗi dòng hàng chỉ thuộc một nhóm và không bị nhân bởi join, tổng Net Sales theo ngày có thể cộng thành tổng theo tháng.

### 2.4. Chỉ số bán cộng được

Chỉ số bán cộng được chỉ có thể cộng qua một số chiều nhất định.

Ví dụ:
- Số dư tài khoản cuối ngày có thể cộng giữa các tài khoản, nhưng không nên cộng số dư cuối ngày của nhiều ngày để tạo số dư tháng.
- Tồn kho cuối ngày có thể cộng theo kho hoặc sản phẩm tại cùng thời điểm, nhưng không cộng qua các ngày.

Khi tổng hợp theo tháng, thường cần lấy snapshot cuối kỳ hoặc tính lại theo quy tắc nghiệp vụ.

### 2.5. Chỉ số không cộng được

Một số chỉ số không thể cộng trực tiếp:
- Average Order Value (AOV).
- Tỷ lệ chuyển đổi.
- Biên lợi nhuận phần trăm.
- Số khách hàng duy nhất.
- Tỷ lệ hoàn trả.

Không lấy trung bình đơn giản của các tỷ lệ hoặc số trung bình con nếu quy mô mỗi nhóm khác nhau.

Ví dụ AOV đúng ở cấp tổng thể:

\[
AOV = \frac{\sum Net\ Sales}{COUNT(DISTINCT\ Order\ ID)}
\]

Nếu nhóm A có AOV 100 với 10 đơn và nhóm B có AOV 200 với 2 đơn, AOV chung là:

\[
\frac{100 \times 10 + 200 \times 2}{10+2}=116.67
\]

Trung bình đơn giản của 100 và 200 là 150, không đúng.

### 2.6. Distinct count không cộng được qua các nhóm chồng lấn

Giả sử Order 1001 có cả Device và Accessory. Khi đếm distinct order theo category:
- Device có 1 đơn.
- Accessory có 1 đơn.
- Cộng hai số này thành 2 sẽ đếm trùng đơn 1001.

Vì vậy, Order Count ở bảng ngày-khu vực-category không thể luôn cộng qua Category để ra tổng Order Count của khu vực. Cần tính lại distinct count ở grain đích hoặc dùng kỹ thuật lưu trữ distinct-count phù hợp với yêu cầu chính xác.

## 3. Thiết kế bảng tổng hợp

### 3.1. Chọn câu hỏi phân tích thường dùng

Bảng tổng hợp nên phục vụ các truy vấn có tần suất cao và cấu trúc tương đối ổn định.

Ví dụ dashboard Sales Overview thường hỏi:
- Doanh thu theo ngày/tháng.
- Doanh thu theo khu vực.
- Doanh thu theo category.
- Số lượng bán theo ngày.
- Xu hướng doanh thu theo khu vực.

Từ đó có thể thiết kế bảng sales_daily_region_category với grain:

**order_date + region + category**

### 3.2. Chọn dimension và measure

| Nhóm | Trường | Vai trò |
|---|---|---|
| Dimension | order_date | Ngày giao dịch |
| Dimension | region | Khu vực |
| Dimension | category | Nhóm sản phẩm |
| Measure | net_sales | Tổng doanh thu |
| Measure | units_sold | Tổng số lượng |
| Measure | order_count | Số đơn distinct trong nhóm |

Không đưa mọi trường chi tiết vào bảng tổng hợp. Nếu bảng cần phân tích tới từng Order ID, bảng tổng hợp theo ngày-khu vực-category có thể không còn đủ dữ liệu.

### 3.3. Ví dụ SQL tạo bảng tổng hợp

~~~sql
CREATE OR REPLACE TABLE mart.sales_daily_region_category
PARTITION BY order_date
CLUSTER BY region, category AS
SELECT
  DATE(order_date) AS order_date,
  region,
  category,
  SUM(net_sales) AS net_sales,
  SUM(quantity) AS units_sold,
  COUNT(DISTINCT order_id) AS order_count
FROM warehouse.order_lines
GROUP BY
  DATE(order_date),
  region,
  category;
~~~

Ví dụ giả định hệ quản trị hỗ trợ cú pháp PARTITION BY và CLUSTER BY như BigQuery. Cần điều chỉnh kiểu ngày, schema và cú pháp theo nền tảng thực tế.

Nếu order_date là TIMESTAMP, DATE(order_date) trong BigQuery mặc định quy đổi theo UTC. Nếu báo cáo dùng ngày nghiệp vụ theo múi giờ Việt Nam, hãy chuyển timestamp sang Asia/Ho_Chi_Minh trước khi xác định grain ngày và partition key. Dùng cùng quy tắc timezone ở nguồn, summary table và semantic model.

### 3.4. Đặt tên và tài liệu cho bảng tổng hợp

Tên bảng nên thể hiện:
- Chủ đề dữ liệu.
- Grain.
- Mục đích sử dụng.

Ví dụ:
- sales_daily_region_category.
- inventory_monthly_warehouse.
- customer_weekly_cohort.

Tài liệu phải ghi:
- Grain.
- Nguồn.
- Định nghĩa từng measure.
- Thời gian cập nhật.
- Cửa sổ xử lý dữ liệu muộn.
- Quy tắc xử lý hủy/hoàn trả.
- Owner.
- Consumer chính.

### 3.5. Summary table, materialized view và extract

| Cấu trúc | Bản chất | Phù hợp |
|---|---|---|
| Summary table | Bảng được pipeline tạo và duy trì | Logic tổng hợp cần kiểm soát và tái sử dụng |
| Materialized view | Kết quả truy vấn được hệ quản trị lưu và duy trì theo tính năng của nó | Truy vấn tổng hợp có thể tận dụng cơ chế refresh của database |
| BI extract | Bản dữ liệu trích xuất cho công cụ BI | Cải thiện trải nghiệm tương tác hoặc làm việc ngoại tuyến |
| Cache | Kết quả truy vấn tạm được tái sử dụng | Giảm truy vấn lặp trong thời gian ngắn |

Không phải mọi materialized view đều hỗ trợ mọi kiểu join, aggregation hoặc cập nhật. Cần kiểm tra giới hạn của hệ quản trị.

### 3.6. Tính lại chỉ số tỷ lệ từ thành phần

Thay vì lưu AOV và sau đó lấy AVG(AOV) ở báo cáo tổng, hãy lưu:
- Tổng Net Sales.
- Số Order ID distinct hoặc thành phần cần thiết để tính đúng.
- Sau đó tính AOV tại grain cần hiển thị.

Với tỷ lệ chuyển đổi, lưu numerator và denominator để tính lại tỷ lệ tổng hợp. Không cộng hoặc lấy trung bình các tỷ lệ phần trăm theo nhóm.

## 4. Phân vùng dữ liệu

### 4.1. Phân vùng theo thời gian

Phân vùng theo ngày/tháng phù hợp khi:
- Dữ liệu tăng theo thời gian.
- Truy vấn thường lọc theo khoảng ngày.
- Cần xóa hoặc lưu trữ dữ liệu theo kỳ.
- Pipeline nạp dữ liệu theo ngày/tháng.

Ví dụ:
- Partition theo transaction_date.
- Partition theo event_date.
- Partition theo ingestion date nếu không có thời gian nghiệp vụ đáng tin cậy.

Chọn partition key dựa trên truy vấn thực tế và cách dữ liệu đến, không chỉ dựa trên tên cột có sẵn.

### 4.2. Partition pruning

Partition pruning là việc hệ quản trị bỏ qua các phân vùng không liên quan đến điều kiện truy vấn.

Ví dụ bảng partition theo order_date:

~~~sql
SELECT
  region,
  SUM(net_sales) AS net_sales
FROM mart.sales_daily_region_category
WHERE order_date >= DATE '2026-12-01'
  AND order_date < DATE '2027-01-01'
GROUP BY region;
~~~

Điều kiện lọc trực tiếp trên order_date cho phép hệ quản trị xác định các phân vùng cần đọc. Trong BigQuery, lọc đúng partition column giúp giảm bytes scanned và chi phí truy vấn.

### 4.3. Không làm biến đổi partition column trong điều kiện lọc nếu gây mất pruning

Ví dụ có thể không tối ưu:

~~~sql
WHERE CAST(order_date AS STRING) LIKE '2026%'
~~~

Cách viết khoảng ngày rõ ràng trên partition column thường dễ giúp hệ quản trị loại phân vùng:

~~~sql
WHERE order_date >= DATE '2026-01-01'
  AND order_date < DATE '2027-01-01'
~~~

Khả năng pruning còn phụ thuộc database và biểu thức được hỗ trợ. Dùng query plan hoặc dry run để xác minh thay vì giả định.

### 4.4. Phân vùng theo thời điểm nạp

Nếu event time có thể đến muộn hoặc bị thiếu, có thể cân nhắc partition theo ingestion time để theo dõi dữ liệu mới nạp.

Tuy nhiên, ingestion time không thay thế business event time. Nếu dashboard lọc theo ngày giao dịch, cần giữ cột event/order date và xử lý chênh lệch giữa thời điểm giao dịch với thời điểm nạp.

### 4.5. Partitioning và clustering

Partitioning chia bảng theo các phân vùng vật lý. Clustering sắp xếp dữ liệu trong phạm vi bảng/phân vùng theo các cột được chọn để truy vấn lọc hoặc join hiệu quả hơn.

Ví dụ:
- Partition: order_date.
- Cluster: region, category.

Không dùng clustering như thể nó thay thế partitioning. Chọn clustering theo bộ lọc và join thường gặp.

### 4.6. Chọn granularity của partition

| Kiểu dữ liệu | Granularity có thể cân nhắc |
|---|---|
| Hàng trăm triệu sự kiện mỗi ngày | Hour hoặc Day tùy hệ quản trị |
| Dữ liệu bán hàng trung bình | Day |
| Báo cáo tài chính theo tháng | Month |
| Snapshot tồn kho | Day hoặc Month theo yêu cầu |

Phân vùng quá nhỏ có thể tạo nhiều partition với ít dữ liệu. Phân vùng quá lớn làm truy vấn vẫn phải đọc nhiều dữ liệu. Đo bằng workload thực tế.

### 4.7. Require partition filter

Một số hệ quản trị cho phép yêu cầu truy vấn phải có điều kiện lọc partition. Ví dụ BigQuery có tùy chọn Require partition filter.

Lợi ích:
- Giảm truy vấn vô tình quét toàn bảng.
- Bảo vệ chi phí.
- Khuyến khích dashboard có date filter.

Cần kiểm tra các truy vấn, view và công cụ BI đều truyền được filter phù hợp trước khi bật yêu cầu này.

## 5. Làm mới tăng dần: nguyên lý chung

### 5.1. Full refresh và incremental refresh

**Full refresh**
- Đọc lại toàn bộ phạm vi dữ liệu.
- Thay thế hoặc xây lại mô hình/extract.
- Dễ bảo đảm đồng bộ toàn lịch sử nếu nguồn ổn định.
- Có thể tốn thời gian và tài nguyên.

**Incremental refresh**
- Lần đầu có thể cần nạp toàn bộ lịch sử trong phạm vi lưu trữ.
- Những lần sau chỉ xử lý phần dữ liệu mới hoặc cửa sổ cập nhật.
- Giảm lượng dữ liệu phải đọc và ghi.
- Cần cơ chế xử lý dữ liệu đến muộn, bản ghi sửa và bản ghi xóa.

Incremental refresh không có nghĩa là chỉ append dữ liệu mới trong mọi nền tảng. Một số nền tảng cho phép refresh lại cửa sổ thời gian gần đây.

### 5.2. Ba khoảng thời gian cần phân biệt

1. **Archive/retention period:** giữ bao nhiêu lịch sử trong mô hình.
2. **Refresh period:** bao nhiêu thời gian gần nhất được xử lý lại mỗi lần refresh.
3. **Late-arriving window:** khoảng thời gian cần quay lại để bắt dữ liệu đến muộn hoặc thay đổi.

Ví dụ:
- Giữ lịch sử 5 năm.
- Mỗi lần refresh lại 7 ngày gần nhất.
- Dữ liệu có thể đến muộn trong vòng 3 ngày.

Khi đó refresh window 7 ngày bao phủ late-arriving window 3 ngày và có thêm vùng an toàn.

### 5.3. Dữ liệu đến muộn

Giả sử giao dịch ngày 01/12 được nạp vào warehouse ngày 04/12. Nếu incremental job chỉ lấy ngày hiện tại, giao dịch ngày 01/12 sẽ bị bỏ sót.

Giải pháp:
- Reprocess một cửa sổ ngày gần nhất.
- Dùng watermark theo thời điểm cập nhật thay vì chỉ ngày sự kiện.
- Dùng CDC hoặc audit timestamp để nhận biết bản ghi sửa.
- Rebuild các partition bị ảnh hưởng.
- Chạy đối soát sau khi nạp.

### 5.4. Bản ghi bị sửa hoặc xóa

Append-only incremental refresh không tự xử lý mọi bản ghi cũ bị sửa/xóa.

Cần quyết định:
- Bản ghi sửa có cập nhật trong refresh window không?
- Bản ghi xóa là hard delete hay soft delete?
- Có cột updated_at để phát hiện thay đổi không?
- Có CDC/change log không?
- Khi xóa, pipeline có xóa hoặc rebuild partition đích không?

Nếu không có cơ chế phát hiện thay đổi lịch sử, phải chạy full refresh định kỳ hoặc rebuild các kỳ bị tác động.

### 5.5. Watermark

Watermark là mốc thời gian hoặc khóa dùng để xác định dữ liệu đã xử lý tới đâu.

Ví dụ:
- last_successful_order_date.
- last_updated_at.
- source_change_version.

Watermark chỉ nên tiến lên sau khi dữ liệu đã ghi thành công và kiểm tra đạt. Nếu cập nhật watermark trước khi ghi xong, lần chạy sau có thể bỏ qua dữ liệu chưa được nạp.

## 6. Thiết kế pipeline incremental cho bảng tổng hợp

### 6.1. Quy trình tổng quát

~~~text
Nguồn giao dịch
      |
      v
Xác định watermark / cửa sổ ngày
      |
      v
Đọc dữ liệu mới + dữ liệu cần reprocess
      |
      v
Kiểm tra schema và loại trùng
      |
      v
Tổng hợp theo grain đã chọn
      |
      v
Ghi/replace các partition đích
      |
      v
Đối soát count, sum và khóa
      |
      v
Cập nhật watermark
      |
      v
Dashboard / Semantic model
~~~

### 6.2. Chọn chiến lược ghi dữ liệu

Các cách phổ biến:

- **Append:** thêm dòng mới; chỉ an toàn khi dữ liệu bất biến và khóa không lặp.
- **MERGE/upsert:** cập nhật dòng đã có và thêm dòng mới theo khóa.
- **Partition overwrite:** thay toàn bộ partition trong cửa sổ reprocess.
- **Delete + insert:** xóa phạm vi partition rồi nạp lại dữ liệu chuẩn.
- **Full rebuild:** xây lại toàn bảng khi quy mô cho phép hoặc khi cần phục hồi.

Với bảng tổng hợp theo ngày-khu vực-category, khóa logic có thể là:

**order_date + region + category**

Mỗi lần refresh lại 7 ngày gần nhất, có thể xóa hoặc thay các partition tương ứng rồi tính lại từ bảng chi tiết để tránh cộng trùng.

### 6.3. Ví dụ SQL thay thế partition gần đây

~~~sql
DECLARE refresh_start DATE DEFAULT DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY);
DECLARE refresh_end DATE DEFAULT CURRENT_DATE();

DELETE FROM mart.sales_daily_region_category
WHERE order_date >= refresh_start
  AND order_date < refresh_end;

INSERT INTO mart.sales_daily_region_category (
  order_date,
  region,
  category,
  net_sales,
  units_sold,
  order_count
)
SELECT
  DATE(order_date),
  region,
  category,
  SUM(net_sales),
  SUM(quantity),
  COUNT(DISTINCT order_id)
FROM warehouse.order_lines
WHERE order_date >= refresh_start
  AND order_date < refresh_end
GROUP BY
  DATE(order_date),
  region,
  category;
~~~

Ví dụ này xử lý bảy ngày hoàn chỉnh trước ngày hiện tại vì refresh_end là CURRENT_DATE() và điều kiện kết thúc không bao gồm ngày đó. Đây là ví dụ minh họa cho hệ quản trị hỗ trợ cú pháp tương tự BigQuery. Trong production, nên dùng transaction hoặc quy trình atomic partition replacement phù hợp để tránh dashboard đọc bảng giữa lúc DELETE và INSERT.

### 6.4. Idempotency

Một job incremental nên có tính idempotent: chạy lại cùng một cửa sổ dữ liệu không làm nhân đôi kết quả.

Ví dụ:
- Append lại cùng file hai lần có thể nhân đôi dòng.
- Replace partition rồi insert lại cùng dữ liệu tạo cùng kết quả.
- MERGE theo khóa duy nhất có thể cập nhật thay vì nhân bản.

Thiết kế retry cần bảo đảm lần chạy lại không làm sai KPI.

### 6.5. Đối soát trước khi tiến watermark

Chỉ cập nhật watermark khi:
- Job ghi dữ liệu hoàn tất.
- Số dòng hợp lý.
- Không có khóa trùng ngoài dự kiến.
- Tổng doanh thu khớp với nguồn.
- Các partition trong cửa sổ đã tồn tại.
- Không có lỗi chất lượng dữ liệu nghiêm trọng.

## 7. Cấu hình Incremental Refresh trong Power BI

### 7.1. Nguyên lý

Power BI incremental refresh cho semantic model dùng các tham số Power Query có tên chính xác:
- RangeStart.
- RangeEnd.

Các tham số này lọc cột Date/DateTime. Sau khi publish và refresh lần đầu, Power BI Service tạo các partition theo policy. Những lần refresh sau chỉ cập nhật refresh window được cấu hình.

Partition do Power BI tạo trong semantic model là một lớp phân vùng riêng với partition vật lý của bảng trong warehouse. Policy Power BI không tự tạo partition trong database nguồn. Muốn giảm dữ liệu nguồn phải đọc, filter RangeStart/RangeEnd cần fold xuống nguồn hoặc query nguồn phải tận dụng được partition key của database.

### 7.2. Chuẩn bị nguồn dữ liệu

Nguồn nên có:
- Cột ngày hoặc DateTime đáng tin cậy.
- Dữ liệu đủ lịch sử theo retention policy.
- Khả năng lọc theo cột ngày ở phía nguồn nếu muốn query folding.
- Quy tắc rõ về cập nhật và xóa bản ghi.

Nếu filter không fold về nguồn, Power Query có thể phải đọc nhiều dữ liệu trước khi lọc, làm mất lợi ích hiệu năng.

### 7.3. Tạo RangeStart và RangeEnd

Trong Power BI Desktop:

1. Chọn Transform data.
2. Mở Power Query Editor.
3. Chọn Manage Parameters.
4. Tạo parameter RangeStart.
5. Chọn Type là Date/Time.
6. Tạo parameter RangeEnd.
7. Chọn Type là Date/Time.
8. Đặt giá trị mẫu sao cho RangeStart nhỏ hơn RangeEnd.

Tên tham số phân biệt chữ hoa/chữ thường. Không đặt tên khác nếu muốn dùng incremental refresh policy tích hợp.

### 7.4. Lọc dữ liệu bằng hai tham số

Ví dụ Power Query M:

~~~powerquery
let
    Source = Sql.Database("server", "warehouse"),
    Sales = Source{[Schema="dbo", Item="FactSales"]}[Data],
    FilteredRows = Table.SelectRows(
        Sales,
        each [OrderDate] >= RangeStart and [OrderDate] < RangeEnd
    )
in
    FilteredRows
~~~

Dùng điều kiện lớn hơn hoặc bằng cho RangeStart và nhỏ hơn cho RangeEnd để hai khoảng liên tiếp không bị trùng biên.

### 7.5. Kiểm tra query folding

Sau khi thêm filter:
- Kiểm tra View Native Query nếu connector hỗ trợ.
- Kiểm tra query được gửi tới nguồn.
- Kiểm tra số dòng đọc.
- So sánh thời gian refresh trước/sau filter.
- Kiểm tra filter không bị đẩy về xử lý local sau một bước không fold.

Nếu query folding bị phá vỡ, incremental refresh có thể không mang lại hiệu quả như dự kiến.

### 7.6. Cấu hình policy

Trong Power BI Desktop:
1. Chọn bảng cần incremental refresh.
2. Mở Incremental refresh.
3. Bật Incrementally refresh this table.
4. Chọn thời gian lưu trữ lịch sử (Archive data).
5. Chọn khoảng thời gian refresh gần nhất.
6. Có thể bật Detect data changes nếu nguồn có cột audit/update phù hợp.
7. Kiểm tra policy và publish semantic model.

Tên tùy chọn có thể thay đổi theo phiên bản Power BI Desktop.

### 7.7. Archive period và refresh period

Ví dụ:
- Store rows from the last 5 years.
- Refresh rows from the last 7 days.

Khi refresh lần đầu trong Service, hệ thống phải tạo các partition lịch sử theo archive period. Lần đầu có thể lâu hơn đáng kể so với những lần refresh sau.

Sau đó, các partition nằm ngoài refresh period được giữ lại và không refresh thường xuyên.

### 7.8. Detect data changes

Nếu nguồn có cột LastModifiedAt hoặc UpdatedAt:
- Power BI có thể kiểm tra giá trị thay đổi theo từng period.
- Chỉ refresh period có dấu hiệu thay đổi theo policy.

Cột phát hiện thay đổi nên được lưu và cập nhật đáng tin cậy. Không dùng cùng cột partition date nếu thiết kế nguồn không đáp ứng yêu cầu.

Lưu ý: cơ chế detect data changes không phát hiện hard delete chỉ bằng việc dòng biến mất khỏi nguồn. Cần soft delete có updated timestamp, CDC hoặc cách xử lý riêng.

### 7.9. Initial refresh và subsequent refresh

**Lần đầu:**
- Tạo các partition lịch sử.
- Nạp toàn bộ archive range.
- Có thể mất nhiều thời gian và cần tài nguyên lớn.

**Các lần sau:**
- Refresh các partition trong refresh period.
- Giữ các partition lịch sử cũ.
- Có thể refresh lại một số ngày gần nhất để nhận cập nhật muộn.

Không kết luận incremental refresh lỗi chỉ vì lần đầu mất nhiều thời gian hơn những lần tiếp theo.

## 8. Incremental Extract Refresh trong Tableau

### 8.1. Extract là gì?

Tableau extract là bản dữ liệu được lưu riêng để hỗ trợ hiệu năng hoặc tính năng không được nguồn gốc hỗ trợ đầy đủ.

Extract có thể được:
- Full refresh: thay toàn bộ dữ liệu bằng dữ liệu hiện tại từ nguồn.
- Incremental refresh: thêm dòng mới hoặc refresh một khoảng thời gian gần đây theo cấu hình được hỗ trợ.

### 8.2. Append-only incremental refresh

Nếu dữ liệu chỉ tăng thêm và bản ghi cũ không thay đổi:
- Chọn cột tăng dần hoặc khóa phù hợp.
- Xác định mốc cuối đã extract.
- Mỗi lần refresh chỉ thêm dòng mới.

Cách này nhanh, nhưng không tự xử lý thay đổi trong các dòng đã extract trước đó.

### 8.3. Refresh một khoảng thời gian gần đây

Nếu dữ liệu cũ có thể được cập nhật:
- Chọn time period refresh nếu phiên bản và connector hỗ trợ.
- Xác định cửa sổ đủ dài để bao phủ dữ liệu đến muộn.
- Refresh lại dữ liệu trong khoảng đó thay vì chỉ append.

Ví dụ dữ liệu giao dịch có thể sửa trong 3 ngày, cấu hình refresh 7 ngày gần nhất để có vùng an toàn.

### 8.4. Khi nào cần Full Refresh?

Cân nhắc full refresh khi:
- Có thay đổi lịch sử nằm ngoài incremental window.
- Nguồn sửa/xóa nhiều bản ghi cũ.
- Thay đổi logic tính toán làm toàn bộ lịch sử phải tính lại.
- Schema hoặc extract definition thay đổi lớn.
- Không thể xác định phạm vi dữ liệu bị ảnh hưởng.

Một số tùy chọn incremental refresh không tương thích với aggregation hoặc một số cấu hình extract. Kiểm tra giới hạn theo data source và phiên bản Tableau.

### 8.5. Quy trình kiểm tra extract

1. Xác nhận workbook đang dùng extract hay live connection.
2. Xem cấu hình incremental refresh.
3. Xác nhận cột hoặc khoảng thời gian dùng để cập nhật.
4. Chạy refresh.
5. Kiểm tra số dòng mới.
6. Kiểm tra các kỳ có cập nhật muộn.
7. So sánh extract với nguồn.
8. Kiểm tra lịch refresh trên Tableau Server/Cloud nếu đã publish.

## 9. Aggregate Awareness và Incremental PDT trong Looker

### 9.1. Aggregate awareness

Looker có thể chọn bảng tổng hợp nhỏ hơn trong database để trả lời truy vấn nếu bảng đó đáp ứng dimensions, measures và điều kiện của truy vấn.

Cơ chế này gọi là aggregate awareness. Developer tạo aggregate table trong LookML Explore và cấu hình persistence để bảng được lưu trong database.

Lợi ích:
- Giảm truy vấn vào fact table lớn.
- Tái sử dụng tổng hợp cho nhiều dashboard.
- Giữ người dùng truy vấn qua cùng Explore.
- Looker chọn aggregate table khi có thể đáp ứng chính xác truy vấn.

### 9.2. Ví dụ cấu trúc aggregate table

~~~lookml
explore: orders {
  aggregate_table: sales_daily {
    query: {
      dimensions: [
        orders.order_date,
        orders.region,
        orders.category
      ]
      measures: [
        orders.total_sales,
        orders.units_sold
      ]
    }

    materialization: {
      datagroup_trigger: sales_refresh_group
    }
  }
}
~~~

Đây là ví dụ cấu trúc. Các field và persistence trigger phải tồn tại trong project thật. Aggregate table cần được persist trong database để Looker dùng cho aggregate awareness.

### 9.3. Incremental PDT

PDT (Persistent Derived Table) là bảng dẫn xuất được Looker tạo và lưu trong scratch schema của database.

Incremental PDT bổ sung dữ liệu mới theo increment key thay vì build lại toàn bộ bảng mỗi lần. Lần build đầu tiên vẫn phải tạo toàn bộ dữ liệu trong phạm vi PDT.

Các tham số chính:
- increment_key: dimension thời gian xác định kỳ dữ liệu mới.
- increment_offset: số kỳ trước đó được build lại khi cập nhật.
- Persistence strategy: xác định khi nào PDT được rebuild, ví dụ datagroup trigger.

increment_key và increment_offset quyết định phạm vi dữ liệu được cập nhật khi incremental build chạy; persistence strategy quyết định thời điểm build được kích hoạt. Đặt offset lớn hơn không tự làm PDT chạy thường xuyên hơn.

### 9.4. Dữ liệu đến muộn với increment_offset

Ví dụ:
- increment_key = event_date.
- increment_offset = 3.
- Mỗi lần incremental build, Looker xử lý kỳ mới và dựng lại ba kỳ trước đó.

Điều này giúp nhận dữ liệu đến muộn trong ba kỳ gần nhất. Nếu dữ liệu cũ hơn ba kỳ bị sửa, cần rebuild rộng hơn hoặc full rebuild theo kế hoạch.

### 9.5. Ví dụ LookML-based incremental PDT

~~~lookml
view: daily_sales_incremental {
  derived_table: {
    increment_key: "event_date"
    increment_offset: 3
    datagroup_trigger: sales_refresh_group

    explore_source: orders {
      column: event_date {
        field: orders.event_date
      }
      column: region {
        field: orders.region
      }
      column: total_sales {
        field: orders.total_sales
      }
    }
  }

  dimension: event_date {
    type: date
    sql: ${TABLE}.event_date ;;
  }

  dimension: region {
    type: string
    sql: ${TABLE}.region ;;
  }

  dimension: total_sales {
    type: number
    sql: ${TABLE}.total_sales ;;
  }
}
~~~

Trong ví dụ, event_date là dimension của view và là cơ sở cho increment_key. Các dimension phải ánh xạ tới cột mà explore_source tạo ra. Ví dụ cần được điều chỉnh theo dialect và cấu trúc Explore. Incremental PDT chỉ được hỗ trợ trên các database dialect tương thích. Với SQL-based PDT, còn cần cấu hình incrementcondition phù hợp; không thể chỉ thêm increment_key vào bất kỳ câu SQL nào.

### 9.6. Aggregate table cũng có thể incremental

Aggregate table của Looker là một loại PDT. Khi database dialect hỗ trợ, có thể dùng increment_key và increment_offset trong materialization để cập nhật aggregate table tăng dần.

Phải kiểm tra:
- Dialect có hỗ trợ incremental PDT không?
- Dimension làm increment key có phải time dimension hợp lệ không?
- Dữ liệu mới có tăng theo thời gian đó không?
- Offset có đủ cho dữ liệu đến muộn không?
- Persistence trigger có chạy đúng lịch không?

## 10. Excel, Power Query và PivotTable

### 10.1. Refresh dữ liệu trong Excel

Excel có thể kết nối với nguồn ngoài qua Power Query, PivotTable và Data Model.

Các thao tác thường gặp:
- Refresh một query.
- Refresh tất cả kết nối.
- Refresh PivotTable.
- Refresh khi mở file hoặc theo cấu hình connection.
- Làm mới dữ liệu từ nguồn trước khi cập nhật PivotTable.

Refresh trong Excel thường lấy dữ liệu theo cấu hình query/connection. Không mặc định xem nó là chính sách incremental partition refresh giống Power BI semantic model.

### 10.2. Dùng bảng tổng hợp cho PivotTable

Có thể tạo PivotTable từ:
- Bảng chi tiết trong worksheet.
- Data Model.
- Bảng tổng hợp được chuẩn bị trong warehouse.

Nếu người dùng thường phân tích doanh thu theo tháng và khu vực, một bảng tổng hợp ở grain phù hợp có thể giảm lượng dữ liệu phải tải vào workbook.

### 10.3. Power Query và lọc sớm

Trong Power Query:
- Chỉ giữ cột cần thiết.
- Lọc ngày và trạng thái càng sớm càng tốt.
- Kiểm tra query folding nếu nguồn hỗ trợ.
- Tránh tải bảng chi tiết lớn vào worksheet nếu chỉ cần KPI tổng hợp.
- Dùng Data Model khi cần nhiều bảng và quan hệ.

### 10.4. Khi nào cần chuyển sang Power BI hoặc warehouse?

Nếu workbook cần:
- Lịch sử rất lớn.
- Nhiều người dùng đồng thời.
- Incremental partition refresh có policy.
- Quản lý quyền dữ liệu tập trung.
- Lịch refresh tự động và giám sát.
- Nhiều dashboard dùng chung semantic model.

Hãy cân nhắc chuyển xử lý tổng hợp và incremental refresh sang warehouse hoặc Power BI semantic model, sau đó dùng Excel để phân tích ad hoc hoặc kết nối tới mô hình đã được quản trị.

## 11. Kết hợp summary table, partition và incremental refresh

### 11.1. Kiến trúc mẫu

~~~text
OLTP / Files / APIs
        |
        v
Raw / Landing tables
        |
        v
Cleaned fact and dimensions
        |
        +---- Partition by event/order date
        |
        v
Incremental transformation
        |
        +---- Reprocess late-arriving window
        |
        v
Summary / Aggregate tables
        |
        +---- Partition by summary date
        |
        v
Semantic model
   |       |        |
   v       v        v
Power BI Tableau  Looker
   |
   v
Excel / Ad hoc analysis
~~~

### 11.2. Ví dụ lịch cập nhật

| Thành phần | Lịch | Cửa sổ xử lý |
|---|---|---|
| Raw orders | Mỗi 15 phút | Dữ liệu mới |
| Cleaned fact | Mỗi giờ | 3 ngày gần nhất |
| Sales daily summary | Hằng ngày 06:00 | 7 ngày gần nhất |
| Power BI semantic model | Sau summary job | 7 ngày gần nhất |
| Tableau extract | Sau summary job | 7 ngày gần nhất |
| Looker incremental PDT | Theo datagroup trigger | 3 kỳ gần nhất |

Bảng là ví dụ minh họa. Lịch thực tế phải khớp SLA, độ trễ nguồn, giới hạn connector và khả năng xử lý của warehouse.

### 11.3. Đồng bộ thứ tự phụ thuộc

Không refresh dashboard trước khi bảng tổng hợp hoàn tất. Dùng dependency orchestration:
1. Raw ingestion thành công.
2. Cleaned fact hoàn tất.
3. Summary partitions được cập nhật.
4. Data quality checks đạt.
5. Semantic model hoặc extract refresh.
6. Dashboard smoke test hoặc thông báo hoàn tất.

Nếu refresh BI chạy trước summary job, người dùng có thể thấy dữ liệu của kỳ trước dù report refresh timestamp mới.

### 11.4. Quản lý SLA freshness

Đặt SLA rõ:
- Nguồn cập nhật lúc nào?
- Summary table hoàn tất lúc nào?
- Semantic model refresh xong lúc nào?
- Người dùng được kỳ vọng thấy dữ liệu đến thời điểm nào?

Freshness của dashboard là kết quả của toàn chuỗi, không chỉ thời gian refresh cuối cùng ở công cụ BI.

## 12. Kiểm thử và đối soát

### 12.1. Kiểm tra grain và khóa

- Grain bảng tổng hợp được ghi rõ.
- Khóa logic không trùng.
- Không nhân dòng khi join dimension.
- Distinct count không bị cộng sai qua các nhóm chồng lấn.
- Tỷ lệ được tính lại từ numerator và denominator.

### 12.2. Đối soát nguồn và bảng tổng hợp

Theo cùng phạm vi ngày:
- COUNT(*) nguồn sau dedup.
- SUM(net_sales).
- SUM(quantity).
- COUNT(DISTINCT order_id).
- Số nhóm ngày-khu vực-category.
- Min/max order_date.
- Số dòng bị loại do status hoặc chất lượng.

Không so sánh hai tập dữ liệu có filter hoặc timezone khác nhau.

### 12.3. Kiểm tra partition

- Partition mới nhất đã được tạo.
- Partition cũ không bị mất ngoài retention policy.
- Query lọc đúng partition key.
- Partition pruning thực sự xảy ra.
- Không có khoảng ngày bị thiếu.
- Partition overwrite không để lại dữ liệu trùng.

### 12.4. Kiểm tra incremental refresh

- Lần đầu nạp đủ archive range.
- Lần sau chỉ xử lý refresh window.
- Dữ liệu đến muộn trong window được cập nhật.
- Bản ghi sửa được phản ánh.
- Bản ghi xóa được xử lý theo quy tắc.
- Retry không tạo duplicate.
- Watermark chỉ tiến sau khi job thành công.
- Lịch BI chạy sau pipeline summary.

### 12.5. Kiểm tra hiệu năng

So sánh trước và sau:
- Bytes scanned.
- Query duration.
- Rows read.
- Rows returned.
- Model refresh duration.
- Extract size.
- PDT build time.
- Dashboard first render time.
- Chi phí truy vấn hoặc tài nguyên compute.

Không kết luận thành công chỉ vì thời gian chạy giảm; số liệu vẫn phải đối soát.

## 13. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chọn grain quá thô | Không phân tích được chiều cần thiết | Xác định câu hỏi và dimension trước khi tổng hợp |
| Chọn grain quá chi tiết | Bảng tổng hợp gần như bảng gốc | Tổng hợp theo workload thường gặp |
| Cộng distinct count giữa nhóm chồng lấn | Đếm trùng khách hàng/đơn | Tính distinct ở grain đích hoặc dùng kỹ thuật phù hợp |
| Lấy trung bình của các AOV | KPI tổng sai | Chia tổng doanh thu cho tổng đơn distinct |
| Dùng partition key không có trong filter | Vẫn quét nhiều partition | Lọc trực tiếp cột partition |
| Dùng EXTRACT trên partition column | Có thể không pruning | Dùng khoảng ngày bắt đầu/kết thúc |
| Partition quá nhỏ | Nhiều partition ít dữ liệu | Chọn granularity theo volume và workload |
| Incremental chỉ append | Bản ghi cũ sửa/xóa không được cập nhật | MERGE, replace window hoặc CDC |
| Refresh window quá ngắn | Bỏ sót dữ liệu đến muộn | Đo late-arriving window và tăng offset |
| Watermark cập nhật trước khi ghi | Dữ liệu bị bỏ qua khi retry | Chỉ commit watermark sau khi đối soát |
| Power BI filter không query fold | Desktop/Service đọc quá nhiều dữ liệu | Kiểm tra query folding và bước Power Query |
| RangeStart/RangeEnd đặt sai | Trùng hoặc thiếu dòng ở biên | Dùng >= RangeStart và < RangeEnd |
| Detect data changes không xử lý hard delete | Dòng đã xóa vẫn tồn tại trong model | Soft delete/CDC hoặc refresh partition/full |
| Tableau incremental append nhưng lịch sử bị sửa | Extract cũ không cập nhật | Refresh cửa sổ thời gian hoặc full refresh |
| Looker increment_offset quá nhỏ | Bỏ sót dữ liệu cũ đến muộn | Tăng offset hoặc rebuild phạm vi bị ảnh hưởng |
| Dùng Excel refresh như incremental partition refresh | Kỳ vọng sai cơ chế | Dùng warehouse/Power BI policy khi cần incremental partitioning |
| Dashboard refresh trước summary job | Người dùng thấy kỳ dữ liệu cũ | Orchestrate theo dependency |
| Bảng summary không có owner | Không rõ ai sửa logic | Gán owner và tài liệu metric |

## 14. Tình huống thực hành: doanh thu theo ngày

Một doanh nghiệp có bảng order_lines gồm 100 triệu dòng trong 3 năm. Mỗi dòng có:
- order_line_id.
- order_id.
- order_date.
- region.
- category.
- quantity.
- net_sales.
- updated_at.

Đơn hàng có thể chứa nhiều dòng và nhiều category. Dữ liệu của 3 ngày gần nhất có thể được cập nhật lại do hoàn trả hoặc sửa đơn.

Yêu cầu:
- Dashboard xem doanh thu theo ngày, tháng, khu vực và category.
- Giữ 3 năm lịch sử.
- Pipeline nạp dữ liệu hằng ngày.
- Chỉ xử lý lại 7 ngày gần nhất ở bảng tổng hợp.
- Bảng tổng hợp cần có partition theo ngày.
- KPI AOV phải đúng khi tổng hợp qua nhiều nhóm.

### 14.1. Thiết kế summary table

Grain: một dòng cho mỗi order_date, region, category.

Trường:
- order_date.
- region.
- category.
- net_sales.
- units_sold.
- order_count.

Ghi chú: order_count ở cấp category có thể trùng khi cộng qua category vì một order có thể mua nhiều loại sản phẩm. Dashboard tổng Order Count phải tính distinct ở grain tổng thể hoặc truy vấn nguồn phù hợp.

### 14.2. Thiết kế partition

Partition theo order_date. Query dashboard nên lọc khoảng ngày trực tiếp trên order_date.

Có thể cluster theo region và category nếu workload thường xuyên lọc hoặc nhóm theo hai trường này.

### 14.3. Thiết kế incremental job

Mỗi lần job chạy:
1. Tính refresh_start = ngày hiện tại trừ 7 ngày.
2. Xác định refresh_end.
3. Xóa hoặc replace partition summary trong khoảng.
4. Tổng hợp lại từ order_lines.
5. Kiểm tra count, sum và khóa.
6. Commit watermark sau khi đạt.
7. Kích hoạt refresh semantic model.

### 14.4. Kiểm tra dữ liệu đến muộn

Tạo một giao dịch ngày D-5 nhưng nạp vào ngày D. Xác nhận job ngày D tính lại partition D-5 và doanh thu xuất hiện đúng.

Sửa net_sales của một dòng ngày D-2. Xác nhận summary ngày D-2 được thay thế bằng kết quả mới, không cộng thêm một lần nữa.

Xóa một dòng hàng ngày D-3 theo cơ chế soft delete hoặc CDC. Xác nhận summary phản ánh việc xóa.

### 14.5. Đối soát KPI

Với mỗi ngày/khu vực/category:
- SUM(net_sales) khớp nguồn sau filter.
- SUM(quantity) khớp nguồn.
- COUNT DISTINCT(order_id) khớp khi truy vấn cùng grain.
- AOV được tính lại từ tổng doanh thu và số đơn ở grain đích.
- Tổng doanh thu toàn kỳ khớp giữa nguồn và summary.

## 15. Bài tập thực hành

Dùng tình huống doanh thu theo ngày ở mục 14.

**Câu 1.** Phân biệt summary table, partitioning và incremental refresh.

**Câu 2.** Vì sao phải xác định grain trước khi thiết kế bảng tổng hợp?

**Câu 3.** Một đơn hàng có nhiều dòng và nhiều category. Vì sao không thể cộng Order Count theo category để ra Order Count toàn doanh nghiệp?

**Câu 4.** Vì sao không nên lấy trung bình AOV của từng khu vực để ra AOV toàn công ty?

**Câu 5.** Partition pruning là gì? Điều kiện lọc nào giúp BigQuery bỏ qua partition không liên quan?

**Câu 6.** Phân biệt partitioning và clustering.

**Câu 7.** Archive period 3 năm, refresh period 7 ngày có nghĩa gì?

**Câu 8.** Dữ liệu ngày D-5 đến muộn vào ngày D. Cơ chế nào giúp summary cập nhật lại?

**Câu 9.** Vì sao append-only incremental job không đủ khi bản ghi lịch sử bị sửa hoặc xóa?

**Câu 10.** Nêu các bước cấu hình Power BI incremental refresh bằng RangeStart và RangeEnd.

**Câu 11.** Vì sao cần kiểm tra query folding trong Power BI?

**Câu 12.** Phân biệt Tableau incremental append và refresh một time period.

**Câu 13.** increment_key và increment_offset của Looker incremental PDT có vai trò gì?

**Câu 14.** Vì sao Excel Refresh không nên được mặc định xem là incremental partition refresh?

**Câu 15.** Nêu thứ tự dependency để refresh dashboard sau khi summary table cập nhật.

**Câu 16.** Lập các kiểm tra để chứng minh job incremental không bỏ sót dữ liệu hoặc nhân đôi số liệu.

### Gợi ý tự đối chiếu

1. Summary table lưu chỉ số đã nhóm; partitioning chia dữ liệu vật lý; incremental refresh chỉ cập nhật phần dữ liệu cần thiết.
2. Grain xác định một dòng đại diện cho gì và quyết định phép tổng hợp, khóa và khả năng drill.
3. Một order có thể xuất hiện ở nhiều category; distinct count trong các nhóm bị chồng lấn.
4. AOV phải tính từ tổng doanh thu chia tổng số đơn distinct, không lấy trung bình các tỷ lệ con.
5. Partition pruning bỏ qua phân vùng không khớp điều kiện; lọc trực tiếp trên partition column bằng khoảng ngày phù hợp.
6. Partitioning chia dữ liệu thành phân vùng; clustering sắp xếp dữ liệu trong bảng/phân vùng theo các cột khác.
7. Giữ 3 năm lịch sử trong model nhưng mỗi lần chỉ xử lý lại 7 ngày gần nhất.
8. Reprocess 7 ngày gần nhất và replace partition D-5.
9. Append không cập nhật hoặc xóa dòng đã tồn tại; cần MERGE, replace partition, CDC hoặc rebuild.
10. Tạo hai DateTime parameters đúng tên; lọc cột ngày bằng >= RangeStart và < RangeEnd; kiểm tra folding; cấu hình archive/refresh policy; publish và refresh lần đầu.
11. Nếu không fold, nguồn có thể phải đọc quá nhiều dữ liệu trước khi lọc, làm mất lợi ích incremental.
12. Append chỉ thêm dòng mới; time-period refresh xử lý lại một cửa sổ để nhận thay đổi lịch sử gần đây.
13. increment_key xác định kỳ mới; increment_offset chỉ định số kỳ trước đó được dựng lại để nhận dữ liệu đến muộn.
14. Excel refresh lấy lại dữ liệu theo connection/query; không tự cung cấp cùng policy partition và lịch sử incremental như Power BI semantic model.
15. Raw ingestion → clean fact → summary partitions → data quality → semantic model/extract refresh → dashboard smoke test.
16. Kiểm tra watermark, khóa, count, sum, distinct count, ngày biên, dữ liệu đến muộn, sửa/xóa, retry và đối soát nguồn.

### Checklist nghiệm thu bảng tổng hợp, partition và incremental refresh

- [ ] Đã xác định workload và câu hỏi phân tích thường gặp.
- [ ] Đã ghi grain của bảng nguồn và bảng tổng hợp.
- [ ] Đã phân loại additive, semi-additive và non-additive measures.
- [ ] Đã kiểm tra distinct count qua các nhóm chồng lấn.
- [ ] AOV/tỷ lệ được tính lại từ numerator và denominator.
- [ ] Summary table có tên, schema, owner và định nghĩa measure.
- [ ] Đã chọn partition key theo workload.
- [ ] Query lọc trực tiếp partition column.
- [ ] Đã xác minh partition pruning bằng query plan/dry run.
- [ ] Clustering được chọn theo filter/join thường gặp.
- [ ] Archive/retention period được xác định.
- [ ] Refresh period bao phủ late-arriving window.
- [ ] Có cơ chế xử lý update và delete.
- [ ] Job incremental có tính idempotent.
- [ ] Watermark chỉ cập nhật sau khi ghi và đối soát thành công.
- [ ] Power BI RangeStart/RangeEnd đúng kiểu và đúng tên nếu áp dụng.
- [ ] Query folding đã được kiểm tra trong Power BI.
- [ ] Tableau extract refresh mode phù hợp với dữ liệu bất biến hay có sửa đổi.
- [ ] Looker incremental PDT có dialect support và offset phù hợp.
- [ ] Excel refresh được phân biệt với incremental partition policy.
- [ ] Pipeline và BI refresh chạy đúng thứ tự dependency.
- [ ] Count, sum, distinct count và ngày biên được đối soát.
- [ ] Đã thử dữ liệu đến muộn, sửa, xóa và retry.
- [ ] Đã đo thời gian refresh, bytes scanned, extract size và dashboard render.
- [ ] Có lịch giám sát và owner xử lý lỗi.

## 16. Tài liệu tham khảo chính thức

- [Microsoft Learn — Configure incremental refresh and real-time data for Power BI semantic models](https://learn.microsoft.com/en-us/power-bi/connect-data/incremental-refresh-overview): nguyên lý partition, archive period, refresh period, RangeStart/RangeEnd và detect data changes.
- [Microsoft Learn — Configure incremental refresh](https://learn.microsoft.com/en-us/power-bi/connect-data/incremental-refresh-configure): các bước tạo parameters, lọc dữ liệu, cấu hình policy và publish.
- [Tableau Help — Refresh Extracts](https://help.tableau.com/current/pro/desktop/en-us/extracting_refresh.htm): full refresh, incremental refresh và refresh theo khoảng thời gian.
- [Tableau Help — Extract Your Data](https://help.tableau.com/current/pro/desktop/en-us/extracting_data.htm): cấu hình extract, incremental refresh và các giới hạn.
- [Google Cloud — Aggregate awareness in Looker](https://docs.cloud.google.com/looker/docs/aggregate_awareness): aggregate tables, materialization và lựa chọn bảng tổng hợp.
- [Google Cloud — Incremental PDTs](https://docs.cloud.google.com/looker/docs/incremental-pdts): increment_key, increment_offset và cách cập nhật PDT.
- [Google Cloud — increment_key parameter](https://docs.cloud.google.com/looker/docs/reference/param-view-increment-key): điều kiện của increment key và ví dụ incremental aggregate table.
- [Google Cloud — Introduction to partitioned tables in BigQuery](https://docs.cloud.google.com/bigquery/docs/partitioned-tables): phân vùng, clustering và partition pruning.
- [Google Cloud — Query partitioned tables](https://docs.cloud.google.com/bigquery/docs/querying-partitioned-tables): điều kiện lọc và cách tối ưu truy vấn partition.
- [Google Cloud — Create materialized views](https://docs.cloud.google.com/bigquery/docs/materialized-views-create): materialized view, partition và clustering.

**Ghi nhớ:** Bảng tổng hợp giảm phép tính lặp; partitioning giảm dữ liệu phải quét; incremental refresh giảm dữ liệu phải cập nhật. Thiết kế đúng cần grain rõ ràng, phân biệt chỉ số cộng được với distinct count và tỷ lệ, lọc đúng partition key, reprocess đủ cửa sổ dữ liệu đến muộn và xử lý cả bản ghi sửa/xóa. Sau mỗi lần refresh, hãy đối soát số dòng, tổng chỉ số, khóa và kỳ biên trước khi để dashboard sử dụng dữ liệu mới.
