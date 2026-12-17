# Xác định điểm nghẽn tại nguồn dữ liệu, mô hình và giao diện

## Mục tiêu bài học

Một báo cáo BI chậm không nhất thiết do database yếu. Thời gian người dùng chờ có thể đến từ truy vấn nguồn, SQL do công cụ BI sinh ra, phép tính trong mô hình ngữ nghĩa, truyền kết quả qua mạng, gateway hoặc quá trình dựng biểu đồ trên giao diện. Nếu chỉ tối ưu một tầng mà không đo đúng nguyên nhân, nhóm có thể tốn công nhưng thời gian tải gần như không đổi.

Bài học này hướng dẫn **xác định điểm nghẽn tại nguồn dữ liệu, mô hình và giao diện** theo một quy trình đo lường có kiểm soát. Bạn sẽ phân rã thời gian từ lúc người dùng thao tác đến khi báo cáo sẵn sàng, thu thập bằng chứng ở từng tầng, đọc dấu hiệu của truy vấn nguồn chậm, mô hình tính toán nặng và giao diện dựng quá nhiều nội dung, sau đó chọn biện pháp tối ưu và xác nhận kết quả bằng phép đo trước/sau.

Sau bài học, bạn có thể:

- Phân biệt độ trễ do nguồn dữ liệu, mô hình, mạng/gateway và giao diện.
- Đo thời gian tải báo cáo bằng cùng bộ lọc, dữ liệu và quyền truy cập.
- Phân biệt thời gian chạy SQL với thời gian xử lý và hiển thị trong công cụ BI.
- Đọc các dấu hiệu cơ bản từ query plan, bytes scanned, row count và query history.
- Nhận diện full scan, thiếu partition pruning, join fanout và truy vấn lặp.
- Phát hiện measure, calculated field hoặc quan hệ mô hình gây tính toán nặng.
- Đánh giá số lượng visual, mark, điểm dữ liệu và tương tác làm chậm trang.
- Sử dụng công cụ đo phù hợp trong Power BI, Tableau, Looker, Looker Studio và Excel.
- Xây dựng giả thuyết, thay đổi từng yếu tố và đo lại có kiểm soát.
- Ưu tiên tối ưu theo tác động, chi phí và rủi ro.
- Ghi nhận baseline, SLA và kết quả nghiệm thu hiệu năng.

Bài thuộc chương **Hiệu năng** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Dashboard Sales Overview mất nhiều thời gian mới tương tác được. Nhóm cần xác định phần chờ nằm ở truy vấn BigQuery, mô hình tính toán doanh thu hay số lượng biểu đồ và bộ lọc trên trang. Các thời gian trong bài là số liệu giả lập để thực hành phương pháp chẩn đoán, không phải ngưỡng hiệu năng chung cho mọi hệ thống.

## 1. Phân rã thời gian người dùng cảm nhận

### 1.1. Thời gian tải không chỉ là thời gian database

Từ lúc người dùng mở trang hoặc thay đổi bộ lọc đến lúc báo cáo sẵn sàng, hệ thống có thể thực hiện nhiều công việc:

1. Giao diện gửi yêu cầu.
2. Công cụ BI kiểm tra quyền, filter và model.
3. Công cụ sinh SQL hoặc truy vấn tới semantic engine.
4. Database hoặc nguồn dữ liệu thực thi truy vấn.
5. Kết quả được truyền qua connector, gateway hoặc mạng.
6. Công cụ BI tính các phép tính còn lại và chuẩn bị dữ liệu cho visual.
7. Trình duyệt hoặc ứng dụng dựng biểu đồ, nhãn, bảng và tương tác.

Có thể dùng mô hình chẩn đoán gần đúng:

\[
T_{user} \approx T_{model/query} + T_{source} + T_{transfer} + T_{render}
\]

Đây là cách phân loại thời gian trên đường xử lý chính, không phải công thức cộng bắt buộc trong mọi công cụ. Một số truy vấn hoặc visual có thể chạy song song; cache có thể bỏ qua một số bước; thời gian chờ queue có thể nằm trong thời gian query được ghi nhận.

### 1.2. Ý nghĩa từng thành phần

| Thành phần | Nội dung | Bằng chứng cần tìm |
|---|---|---|
| Model/query preparation | Kiểm tra model, sinh SQL, lập kế hoạch truy vấn, tính toán trong BI engine | Generated SQL, query plan, DAX/query diagnostics |
| Source execution | Database hoặc API thực thi truy vấn | Query history, execution plan, duration, bytes scanned |
| Transfer | Truyền dữ liệu qua mạng, connector hoặc gateway | Row count, payload size, gateway logs, network latency |
| Render | Dựng chart, table, labels, marks và controls | Visual display time, layout/render events, browser trace |

Một truy vấn nguồn chạy nhanh vẫn có thể tạo trang chậm nếu trả về quá nhiều dòng hoặc quá nhiều biểu đồ. Ngược lại, giao diện đơn giản vẫn chậm nếu database phải quét một bảng rất lớn.

### 1.3. Phân biệt thời gian chờ và thời gian thực thi

Người dùng có thể chờ lâu vì:

- Truy vấn đang xếp hàng chờ tài nguyên.
- Kết nối tới nguồn chậm hoặc hết connection.
- Gateway đang xử lý nhiều yêu cầu.
- Query đã xong nhưng kết quả lớn đang được truyền.
- Một visual nặng đang dựng sau khi các visual khác đã hoàn tất.
- Dashboard tự động chạy nhiều truy vấn khi mở trang.

Khi đọc log, cần biết timer bắt đầu và kết thúc ở đâu. Không so sánh hai số đo có định nghĩa khác nhau.

## 2. Quy trình chẩn đoán có kiểm soát

### 2.1. Ghi nhận hiện tượng trước khi sửa

Ghi lại:

- Tên report, trang và visual chậm.
- Thao tác kích hoạt: mở trang, đổi date range, chọn Region, drill down hay refresh.
- Người dùng và phạm vi quyền.
- Bộ lọc, khoảng ngày và trạng thái dữ liệu.
- Thời gian bắt đầu, thời gian hoàn tất và số lần thử.
- Kết quả có chậm ở lần đầu, lần sau hay cả hai.

Một dashboard có thể chậm khi mở lần đầu do cache lạnh nhưng nhanh hơn ở lần tiếp theo. Phải ghi rõ trạng thái cache khi so sánh.

### 2.2. Thiết lập baseline

Chọn một kịch bản lặp lại được, ví dụ:

- Cùng report và cùng trang.
- Date range cố định: tháng 01/2026.
- Region = All.
- Cùng tài khoản và quyền.
- Cùng trạng thái dữ liệu nguồn.
- Cùng kích thước cửa sổ và thiết bị.
- Không thay đổi report trong lúc đo.

Đo nhiều lần và ghi median, đồng thời lưu giá trị cao bất thường. Với hệ thống phục vụ nhiều người dùng, có thể theo dõi thêm p90 hoặc p95 để hiểu trải nghiệm ở giờ cao điểm.

### 2.3. Tách cache lạnh và cache ấm

Thực hiện hai nhóm đo:

- **Cold run:** lần chạy khi cache chưa có kết quả phù hợp, nếu có thể tạo điều kiện kiểm tra an toàn.
- **Warm run:** chạy lại cùng truy vấn khi cache có thể được sử dụng.

Không xóa cache production tùy tiện chỉ để đo. Dùng môi trường thử nghiệm hoặc cơ chế được quản trị. Ghi rõ phép đo có sử dụng cache hay không.

### 2.4. Dùng nguyên tắc một thay đổi mỗi lần

Quy trình:

1. Đặt giả thuyết, ví dụ truy vấn quét quá nhiều partition.
2. Thu thập bằng chứng hiện trạng.
3. Thay đổi đúng một yếu tố.
4. Chạy lại cùng kịch bản.
5. So sánh thời gian và số liệu.
6. Kiểm tra kết quả nghiệp vụ có còn đúng.
7. Giữ thay đổi nếu cải thiện có thể lặp lại và không gây sai số.

Nếu đồng thời giảm số visual, thay SQL và đổi model, sẽ khó xác định thay đổi nào tạo ra cải thiện.

## 3. Nhận diện điểm nghẽn tại nguồn dữ liệu

### 3.1. Dấu hiệu nguồn hoặc database chậm

Các dấu hiệu thường gặp:

- SQL do BI sinh ra chạy lâu ngay cả khi chạy trực tiếp trên database.
- Query history ghi nhận execution duration cao.
- Bytes scanned hoặc số dòng đọc lớn bất thường.
- Query plan có full table scan trên bảng lớn.
- Không sử dụng partition pruning hoặc index phù hợp.
- Có sort, shuffle, spill hoặc join lớn.
- Query phải chờ tài nguyên do concurrency hoặc workload khác.
- Nhiều truy vấn giống nhau cùng chạy vào thời điểm dashboard mở.

Một dấu hiệu riêng lẻ chưa đủ kết luận. Ví dụ full scan có thể là hợp lý nếu truy vấn cần đọc gần như toàn bộ bảng.

### 3.2. Kiểm tra SQL được công cụ BI sinh ra

Bắt đầu từ SQL thực tế, không chỉ nhìn công thức hiển thị trên report.

Kiểm tra:

- Có lấy tất cả cột trong bảng không?
- Filter ngày có đẩy xuống nguồn không?
- Có hàm trên cột partition làm mất khả năng pruning không?
- Có join không cần thiết không?
- Có GROUP BY ở grain quá chi tiết không?
- Có subquery hoặc CTE lặp lại không?
- Có chuyển kiểu dữ liệu ở điều kiện join không?
- Có sort toàn bộ dữ liệu dù chỉ cần Top N không?

Ví dụ truy vấn rộng:

~~~sql
SELECT *
FROM analytics.orders;
~~~

Truy vấn có phạm vi rõ hơn:

~~~sql
SELECT
  order_date,
  region,
  SUM(net_revenue) AS net_revenue
FROM analytics.orders
WHERE order_date >= DATE '2026-01-01'
  AND order_date < DATE '2026-02-01'
GROUP BY order_date, region;
~~~

Ví dụ thứ hai chỉ chọn các trường cần dùng, giới hạn thời gian và tổng hợp ở grain phục vụ dashboard. Hiệu quả thực tế phụ thuộc partition, clustering, thống kê và engine của database.

### 3.3. Đọc query plan

Dùng EXPLAIN hoặc công cụ query plan phù hợp với database để xem:

- Scan type và partition pruning.
- Số dòng ước tính và số dòng thực tế nếu có.
- Join order và join algorithm.
- Sort, aggregate và exchange/shuffle.
- Spill ra disk.
- Các bước tốn nhiều thời gian hoặc tài nguyên.

EXPLAIN ANALYZE có thể thực thi truy vấn thật trên một số hệ quản trị. Chỉ chạy trên môi trường và workload được phép; truy vấn nặng có thể ảnh hưởng hệ thống production.

### 3.4. Tối ưu theo loại nguồn

| Nguồn | Điểm cần kiểm tra | Hướng xử lý có thể thử |
|---|---|---|
| Data warehouse dạng columnar | Bytes scanned, partition pruning, clustering, shuffle | Chọn cột cần thiết, lọc partition, pre-aggregate, tối ưu join |
| Database quan hệ | Index, statistics, execution plan, lock và I/O | Index phù hợp với filter/join, cập nhật statistics, giảm sort và lookup lặp |
| API/connector | Rate limit, pagination, latency, số lần gọi | Giảm số request, phân trang hợp lý, lưu staging hoặc extract khi phù hợp |
| Google Sheets / Excel file | Dung lượng, số công thức, vùng dữ liệu, connector refresh | Chuẩn hóa bảng, giảm cột/dòng không dùng, chuyển dữ liệu lớn sang warehouse |
| File extract | Kích thước extract, refresh duration, lịch cập nhật | Chỉ giữ trường cần thiết, lọc trước, chia lịch refresh hợp lý |

Không thêm index một cách máy móc vào warehouse dạng columnar. Các engine khác nhau dùng partition, clustering, sort key hoặc index theo cách khác nhau.

### 3.5. Phân biệt query chậm với queue chậm

Nếu query duration dài, kiểm tra xem thời gian nằm ở:

- Queue/wait trước khi được thực thi.
- Thời gian CPU/I/O thực tế.
- Blocking hoặc lock.
- Thời gian truyền kết quả.

Tăng kích thước warehouse có thể giảm thời gian thực thi nhưng không giải quyết SQL kém, query bị nhân bản hoặc gateway quá tải. Trước khi tăng tài nguyên, xác định thành phần thực sự đang chiếm thời gian.

## 4. Nhận diện điểm nghẽn tại mô hình dữ liệu

### 4.1. Dấu hiệu mô hình gây chậm

Nguồn có thể truy vấn nhanh khi chạy độc lập nhưng báo cáo vẫn chậm do:

- Join quá nhiều bảng hoặc join sai grain.
- Quan hệ many-to-many không được kiểm soát.
- Fanout làm tăng số dòng trung gian.
- Dimension có cardinality cao.
- Mô hình quá rộng, chứa nhiều cột không cần thiết.
- Measure phải tính lại logic phức tạp nhiều lần.
- Calculated column hoặc custom calculation xử lý trên lượng dữ liệu lớn.
- Filter propagation đi qua nhiều quan hệ.
- Nhiều truy vấn tương tự được tạo cho các visual khác nhau.

### 4.2. Kiểm tra cardinality và fanout

Trước tiên xác định grain từng bảng. Nếu Orders có một dòng mỗi đơn, Order Lines có nhiều dòng mỗi đơn và Payments có nhiều giao dịch mỗi đơn, join trực tiếp hai bảng con có thể nhân bản dòng.

Đếm row count và tổng measure trước/sau join. Nếu số dòng tăng theo tích số giữa hai bảng con, cần aggregate từng bảng về grain chung hoặc dùng dimension/bridge phù hợp.

Không dùng COUNT DISTINCT để che mọi lỗi fanout: phép đếm khóa có thể đúng trong khi SUM doanh thu vẫn bị nhân lên.

### 4.3. Dùng star schema khi phù hợp

Mô hình phổ biến cho phân tích:

- Fact table chứa giao dịch hoặc sự kiện ở grain rõ.
- Dimension table chứa thuộc tính mô tả có khóa duy nhất.
- Quan hệ dimension-to-fact có hướng lọc dễ hiểu.
- Các fact khác grain được giữ riêng và dùng dimension chung.

Star schema không tự bảo đảm hiệu năng, nhưng giúp kiểm soát đường lọc, grain và phép tổng hợp dễ hơn.

### 4.4. Kiểm tra measure và calculated field

Đối với mỗi measure:

- Xác định phép tính có thể được đẩy xuống database hay chạy trong BI engine.
- Kiểm tra biểu thức có lặp logic không.
- Kiểm tra iterator hoặc phép tính theo từng dòng trên bảng lớn.
- Kiểm tra filter context và row context trong DAX.
- Kiểm tra LOD, table calculation và level of detail trong Tableau.
- Kiểm tra LookML measure type, relationship và symmetric aggregates.
- Kiểm tra calculated field trong Data Studio có đang lặp lại cùng biểu thức ở nhiều chart không.

Nếu logic ổn định và dùng lại nhiều lần, cân nhắc chuẩn hóa tại warehouse hoặc semantic model. Không chuyển mọi phép tính sang ETL nếu chúng cần thay đổi theo ngữ cảnh tương tác.

### 4.5. Giảm dữ liệu phải xử lý

- Loại cột không dùng khỏi model.
- Dùng kiểu dữ liệu phù hợp.
- Giảm cardinality của trường phân loại khi có thể.
- Tổng hợp ở grain phù hợp với trang overview.
- Tách bảng chi tiết khỏi trang tổng quan.
- Dùng incremental refresh hoặc extract khi phù hợp với yêu cầu freshness.
- Không đưa cột văn bản dài hoặc khóa kỹ thuật lên visual nếu không cần.

## 5. Nhận diện điểm nghẽn tại giao diện báo cáo

### 5.1. Dấu hiệu render chậm

Nếu query đã hoàn tất nhanh nhưng người dùng vẫn phải chờ, kiểm tra:

- Quá nhiều chart trên một trang.
- Mỗi chart tạo một truy vấn riêng.
- Bảng có hàng nghìn dòng hoặc nhiều cột.
- Biểu đồ có quá nhiều marks hoặc data points.
- Dùng nhiều dimension cardinality cao.
- Map, custom visual hoặc extension nặng.
- Quá nhiều slicer, control và filter tương tác.
- Nhiều chart cross-filter lẫn nhau.
- Nhãn, tooltip và định dạng phức tạp.
- Trang có nhiều thành phần hoặc hình ảnh lớn.

### 5.2. Đếm visual và truy vấn

Lập danh sách chart trên trang:

| Visual | Số lượng | Mục đích | Có cần tải ngay? |
|---|---:|---|---|
| KPI card | 5 | Tổng quan chỉ tiêu | Có |
| Trend chart | 2 | Xu hướng theo thời gian | Có |
| Region table | 1 | So sánh khu vực | Có |
| Product detail table | 1 | Tra cứu chi tiết | Chỉ khi cần |
| Map | 1 | Phân bố địa lý | Có thể chuyển sang trang riêng |

Mục tiêu không phải áp dụng một giới hạn số visual chung cho mọi công cụ. Hãy xác định visual nào tạo nhiều query, trả nhiều dòng hoặc tốn thời gian render nhất.

### 5.3. Giảm mark và dữ liệu hiển thị

Một chart với hàng chục nghìn marks có thể tốn thời gian tạo, truyền và vẽ. Có thể:

- Hiển thị Top N theo metric có ý nghĩa.
- Nhóm các danh mục nhỏ thành Other nếu nghiệp vụ cho phép.
- Dùng overview theo tháng thay vì từng giao dịch.
- Chuyển bảng chi tiết sang trang drill-through hoặc trang tra cứu riêng.
- Dùng filter để người dùng chọn phạm vi.
- Chỉ hiển thị cột cần thiết.

Không cắt dữ liệu tùy tiện nếu người dùng cần tổng chính xác hoặc cần phát hiện ngoại lệ.

### 5.4. Tối ưu tương tác

Kiểm tra:

- Một filter có kích hoạt lại tất cả chart không?
- Cross-filter có cần thiết cho mọi visual không?
- Có chart phụ thuộc vào chart khác nhưng ít dùng không?
- Control có danh sách giá trị quá lớn không?
- Trang có tự chạy quá nhiều truy vấn khi mở không?

Có thể chuyển phần chi tiết sang tab khác, tắt tương tác không cần thiết hoặc dùng drill-through để chỉ tải khi người dùng yêu cầu.

## 6. Đo và chẩn đoán theo công cụ

### 6.1. Power BI

Có thể dùng Performance Analyzer trong Power BI Desktop để ghi thời gian các visual và tách những phần như DAX query, DirectQuery và visual display theo loại visual/cấu hình.

Quy trình:

1. Mở Performance Analyzer.
2. Bắt đầu recording.
3. Refresh visual hoặc thực hiện thao tác cần đo.
4. Xem visual nào có thời gian cao.
5. Copy query nếu cần kiểm tra DAX/SQL sinh ra.
6. Dùng DAX Studio hoặc công cụ phù hợp để phân tích server timings/query plan khi có quyền và môi trường hỗ trợ.
7. Với Power Query, dùng Query Diagnostics để điều tra bước biến đổi và truy vấn nguồn nếu phù hợp.

Cách đọc:

- DAX query cao: xem measure, relationship, filter context và Storage Engine/Formula Engine.
- DirectQuery cao: xem SQL, database, gateway và network.
- Visual display cao: xem số lượng điểm, custom visual, định dạng và layout.

### 6.2. Tableau

Tableau Performance Recording có thể ghi nhận các sự kiện như query execution, compiling query, connecting to data source, computing layout và extract generation.

Quy trình:

1. Bật Start Performance Recording.
2. Thực hiện thao tác gây chậm.
3. Dừng recording.
4. Mở workbook recording.
5. Xem timeline và nhóm event.
6. Xác định worksheet hoặc dashboard object có thời gian lớn.
7. Kiểm tra query và database nếu query execution chiếm nhiều thời gian.
8. Kiểm tra marks, labels, layout và container nếu phần hiển thị chiếm nhiều thời gian.

Không mặc định mọi event cộng tuần tự thành tổng thời gian; xem timeline để nhận biết công việc chồng lấn.

### 6.3. Looker

Với Looker, có thể:

- Mở SQL tab trong Explore để xem SQL được sinh ra.
- Dùng History hoặc System Activity phù hợp để kiểm tra query duration, user, Explore và lỗi.
- Kiểm tra query history ở database để tách thời gian nguồn.
- Dùng LookML validation và kiểm tra relationship, primary key, measure type.
- Đối chiếu thời gian PDT nếu báo cáo phụ thuộc Persistent Derived Table.

Nếu SQL chạy nhanh trong database nhưng Explore vẫn chậm, tiếp tục kiểm tra truyền kết quả, số hàng, xử lý của Looker và dashboard. Không kết luận do LookML chỉ từ việc report chậm.

### 6.4. Looker Studio (Data Studio)

Với Looker Studio:

- Xác định chart hoặc control kích hoạt truy vấn chậm.
- Kiểm tra connector, data source, data freshness và nguồn có bị giới hạn API không.
- Giảm số trường và phạm vi dữ liệu chart cần đọc.
- Kiểm tra data blend, join keys và grain.
- Đối chiếu query ở BigQuery hoặc nguồn tương ứng nếu có quyền.
- Tách thời gian connector trả dữ liệu với thời gian chart hiển thị nếu công cụ và connector cung cấp đủ thông tin.

Không phải connector nào cũng cung cấp query plan hoặc thời gian chi tiết như database warehouse.

### 6.5. Excel và Power Pivot

Trong Excel:

- Xác định workbook mở chậm, refresh chậm hay tính toán công thức chậm.
- Kiểm tra Data > Queries & Connections và trạng thái refresh.
- Kiểm tra Power Query Applied Steps để tìm bước biến đổi nặng.
- Kiểm tra Data Model, relationship và measure trong Power Pivot.
- Dùng Calculation Options và đánh giá công thức volatile hoặc công thức mảng trên vùng lớn.
- Kiểm tra PivotTable có đang tải quá nhiều chi tiết hoặc refresh nhiều lần không.

Không gộp thời gian mở workbook, refresh query và tính toán công thức thành một số đo duy nhất nếu cần tìm đúng nguyên nhân.

## 7. Ví dụ phân tích một dashboard chậm

### 7.1. Baseline

Dashboard Sales Overview có thời gian median từ lúc mở đến khi sẵn sàng tương tác là 18 giây. Nhóm đo được một đường xử lý chính gần đúng:

| Thành phần | Trước tối ưu |
|---|---:|
| Source query | 9,0 giây |
| Model/query preparation | 3,5 giây |
| Transfer | 1,5 giây |
| Render | 4,0 giây |
| **Tổng đường xử lý minh họa** | **18,0 giây** |

Đây là phép phân rã minh họa; trong hệ thống thực tế một số bước có thể chạy song song.

### 7.2. Bằng chứng thu thập

- Query history cho thấy truy vấn doanh thu quét nhiều partition hơn khoảng ngày người dùng chọn.
- Generated SQL lấy một số cột không được dùng trên trang.
- Một visual chi tiết truy vấn theo Product ID có cardinality cao.
- Trang overview có 12 visual, trong đó 4 visual chi tiết chỉ được dùng thỉnh thoảng.

Từ bằng chứng này, nhóm xác định có cả điểm nghẽn ở nguồn, model/query và giao diện.

### 7.3. Thay đổi được thử nghiệm

**Nguồn dữ liệu**

- Lọc theo partition order_date.
- Chỉ chọn các cột cần dùng.
- Tổng hợp theo ngày và khu vực cho trang overview.

**Mô hình**

- Dùng measure đã chuẩn hóa.
- Loại join không cần thiết.
- Xác nhận quan hệ một-nhiều và khóa dimension duy nhất.

**Giao diện**

- Chuyển bảng Product Detail sang trang drill-through.
- Giảm visual không cần tải ở trang đầu.
- Giảm số marks và cột hiển thị.

### 7.4. Kết quả sau tối ưu

| Thành phần | Trước | Sau |
|---|---:|---:|
| Source query | 9,0 giây | 4,0 giây |
| Model/query preparation | 3,5 giây | 2,5 giây |
| Transfer | 1,5 giây | 1,2 giây |
| Render | 4,0 giây | 2,5 giây |
| **Tổng đường xử lý minh họa** | **18,0 giây** | **10,2 giây** |

Mức cải thiện:

\[
\frac{18.0 - 10.2}{18.0} \times 100 \approx 43.3\%
\]

Kết quả chỉ được chấp nhận khi phép đo lặp lại trên cùng kịch bản, số liệu vẫn đối soát đúng và không làm mất thông tin người dùng cần.

## 8. Phân biệt ba trường hợp dễ nhầm

### 8.1. SQL chạy nhanh, dashboard vẫn chậm

Khả năng cần kiểm tra:

- Truyền quá nhiều dòng hoặc cột.
- Nhiều visual gọi query riêng.
- Model thực hiện thêm phép tính sau query.
- Render nhiều marks, labels hoặc custom visuals.
- Dashboard chạy lại truy vấn do filter interactions.

Bước tiếp theo: đo số dòng trả về, thời gian transfer và visual display; tắt thử một visual hoặc chuyển nó sang trang khác để so sánh.

### 8.2. SQL chạy chậm cả ngoài BI

Khả năng cần kiểm tra:

- Query plan không hiệu quả.
- Partition pruning hoặc index không phù hợp.
- Join lớn, shuffle hoặc spill.
- Database thiếu tài nguyên hoặc có queue.
- Nguồn API/connector bị rate limit.

Bước tiếp theo: chạy query có kiểm soát trên môi trường được phép, đọc plan và query history, rồi tối ưu nguồn hoặc truy vấn.

### 8.3. Một visual chậm, các visual khác nhanh

Khả năng cần kiểm tra:

- Measure riêng của visual đó.
- Dimension cardinality cao.
- Query trả về nhiều dòng.
- Join hoặc blend riêng của visual.
- Custom visual hoặc layout nặng.

Bước tiếp theo: cô lập visual, giữ nguyên filter và measure, rồi thay lần lượt dimension, measure và loại chart để tìm yếu tố gây chậm.

## 9. Ưu tiên biện pháp tối ưu

| Điểm nghẽn | Biện pháp thường đáng thử trước | Rủi ro cần kiểm tra |
|---|---|---|
| Query quét dữ liệu quá rộng | Lọc sớm, partition pruning, chọn cột cần thiết | Có thể loại nhầm dữ liệu nếu filter sai |
| Join tốn kém | Sửa join key, aggregate trước, giảm bảng tham gia | Có thể thay đổi grain hoặc mất dòng |
| Model tính toán nặng | Chuẩn hóa measure, giảm cột, đơn giản hóa relationship | Có thể thay đổi ngữ nghĩa KPI |
| Truyền nhiều dữ liệu | Tổng hợp, giới hạn chi tiết, giảm payload | Người dùng có thể mất khả năng tra cứu |
| Render chậm | Giảm visual/marks, chuyển chi tiết sang drill-through | Có thể giảm khả năng khám phá |
| Gateway/API chậm | Kiểm tra concurrency, quota, pagination và lịch refresh | Có thể tăng độ trễ dữ liệu |
| Refresh/extract chậm | Incremental refresh hoặc lịch refresh phù hợp | Dữ liệu đến muộn có thể bị bỏ sót |

Không tối ưu tốc độ bằng cách âm thầm bỏ bộ lọc bảo mật, giảm độ chính xác hoặc bỏ qua dữ liệu cần thiết cho quyết định.

## 10. Thiết kế phép đo trước và sau

### 10.1. Chỉ số nên lưu

| Chỉ số | Ý nghĩa |
|---|---|
| Median load time | Thời gian tải điển hình |
| p95 load time | Trải nghiệm ở nhóm lần chạy chậm |
| Source query duration | Thời gian nguồn thực thi |
| Queue/wait time | Thời gian chờ tài nguyên |
| Rows returned | Số dòng trả về |
| Bytes scanned/processed | Khối lượng dữ liệu xử lý nếu có |
| Visual render duration | Thời gian dựng visual nếu công cụ cung cấp |
| Error/timeout rate | Tỷ lệ truy vấn lỗi hoặc timeout |
| Freshness lag | Độ trễ dữ liệu nguồn so với thời điểm đo |

Không phải công cụ nào cũng cung cấp mọi chỉ số. Ghi rõ chỉ số nào có sẵn và cách đo.

### 10.2. Công thức cải thiện

\[
Improvement\ (\%) =
\frac{T_{before} - T_{after}}{T_{before}} \times 100
\]

Nếu thời gian tăng, kết quả âm thể hiện hiệu năng xấu đi. So sánh median với median và p95 với p95; không so một lần chạy tốt nhất với một lần chạy tệ nhất.

### 10.3. Kiểm tra tính đúng sau tối ưu

Sau khi sửa:

- Đối chiếu tổng KPI với nguồn.
- Kiểm tra filter và quyền truy cập.
- Kiểm tra số dòng và grain.
- Kiểm tra dữ liệu mới nhất.
- Kiểm tra các dashboard phụ thuộc.
- Kiểm tra các khoảng thời gian và vùng khác.
- Xác nhận không có lỗi hoặc timeout mới.

Một báo cáo nhanh hơn nhưng trả số sai không phải là tối ưu thành công.

## 11. Checklist nghiệm thu hiệu năng

### Nguồn dữ liệu

- [ ] SQL thực tế đã được thu thập.
- [ ] Query duration và queue time đã được phân biệt.
- [ ] Scan, partition pruning, index/statistics hoặc API quota đã được kiểm tra.
- [ ] Join và aggregation tại nguồn có grain rõ.
- [ ] Không còn truy vấn hoặc cột không cần thiết.

### Mô hình

- [ ] Grain của từng bảng đã được ghi.
- [ ] Primary key và relationship được kiểm tra.
- [ ] Không có fanout ngoài dự kiến.
- [ ] Measure và calculated field có định nghĩa rõ.
- [ ] Filter propagation đúng.
- [ ] Số dòng trung gian và số dòng trả về hợp lý.

### Giao diện

- [ ] Visual chậm đã được cô lập.
- [ ] Số visual và truy vấn khi mở trang đã được ghi.
- [ ] Mark count, row count và cột hiển thị phù hợp.
- [ ] Filter/control không kích hoạt truy vấn không cần thiết.
- [ ] Chart chi tiết được tải khi người dùng cần.

### Nghiệm thu

- [ ] Kịch bản đo trước/sau giống nhau.
- [ ] Cache lạnh và cache ấm được ghi riêng.
- [ ] Median và p95 được lưu khi phù hợp.
- [ ] KPI khớp baseline.
- [ ] Freshness và quyền truy cập vẫn đúng.
- [ ] Owner và thời điểm review tiếp theo được ghi nhận.

## 12. Quy trình xử lý một báo cáo chậm

1. **Ghi nhận triệu chứng:** report, trang, visual, thao tác và thời điểm.
2. **Tạo baseline:** cố định filter, user, dữ liệu, cache state và thiết bị.
3. **Đo toàn trang:** ghi median, p95 và thời gian sẵn sàng tương tác.
4. **Cô lập visual:** xác định visual hoặc thao tác gây chậm.
5. **Thu thập query:** lấy SQL/DAX/query history và query ID nếu có.
6. **Kiểm tra nguồn:** execution plan, scan, queue, I/O và connector.
7. **Kiểm tra model:** grain, relationship, fanout, measure và filter.
8. **Kiểm tra transfer:** số dòng, payload, gateway và network.
9. **Kiểm tra render:** marks, visual count, labels, controls và interactions.
10. **Đặt giả thuyết:** nêu rõ bằng chứng và tầng nghi ngờ.
11. **Thử một thay đổi:** ghi lại cấu hình trước/sau.
12. **Đo lại:** cùng kịch bản, tách cache lạnh/ấm.
13. **Đối soát:** xác nhận KPI, filter, freshness và quyền.
14. **Ghi kết quả:** cải thiện, giới hạn, rủi ro và người chịu trách nhiệm.

## 13. Bài tập thực hành

Dùng tình huống Dashboard Sales Overview ở mục 7.

### Bài 1 — Phân loại điểm nghẽn

Giải thích sự khác nhau giữa source execution, model/query preparation, transfer và render. Cho một dấu hiệu có thể quan sát cho từng tầng.

### Bài 2 — Chẩn đoán nguồn

Một query quét 800 GB để hiển thị doanh thu 7 ngày. Nêu các kiểm tra cần làm trước khi tăng tài nguyên database.

### Bài 3 — Chẩn đoán mô hình

Orders có một dòng mỗi Order ID; Order Lines và Payments đều có nhiều dòng mỗi Order ID. Vì sao join hai bảng con trực tiếp có thể làm SUM sai? Nêu hai cách xử lý.

### Bài 4 — Chẩn đoán giao diện

SQL hoàn tất trong 1,2 giây nhưng dashboard mất 9 giây mới tương tác được. Nêu các yếu tố giao diện và transfer cần kiểm tra.

### Bài 5 — Đo trước/sau

Baseline 18 giây, sau tối ưu 10,2 giây. Tính phần trăm cải thiện. Nêu vì sao phải so sánh cùng loại thống kê và cùng kịch bản.

### Bài 6 — Chọn công cụ

Chọn công cụ phù hợp để điều tra:

1. Visual Power BI có DAX query lâu.
2. Tableau dashboard có layout/render event cao.
3. Looker Explore sinh SQL chậm.
4. Looker Studio chart từ BigQuery trả dữ liệu cũ hoặc chậm.
5. Excel workbook refresh Power Query lâu.

### Bài 7 — Thiết kế thử nghiệm

Một trang có 12 visual. Hãy thiết kế thử nghiệm để xác định liệu chuyển 4 visual chi tiết sang trang riêng có cải thiện thời gian tải hay không mà vẫn giữ nguyên KPI.

### Bài 8 — Nghiệm thu

Lập checklist ngắn để xác nhận báo cáo sau tối ưu vừa nhanh hơn, vừa giữ đúng số liệu, quyền truy cập và freshness.

## 14. Gợi ý tự đối chiếu

### Bài 1

- Source execution: database/API thực thi; kiểm tra query history và execution duration.
- Model/query preparation: BI sinh SQL và tính measure; kiểm tra generated SQL, DAX/query diagnostics hoặc model.
- Transfer: kết quả đi qua connector/gateway/network; kiểm tra row count, payload và gateway.
- Render: dựng visual; kiểm tra visual display time, layout event, marks và số thành phần.

### Bài 2

- Kiểm tra query có filter ngày đúng dạng để partition pruning không.
- Chỉ chọn các cột cần thiết.
- Xem execution plan và bytes scanned.
- Kiểm tra join, sort, aggregate và dữ liệu trung gian.
- Kiểm tra query có bị chạy lặp bởi nhiều visual không.
- Đối chiếu với truy vấn tổng hợp theo ngày/khu vực nếu dashboard không cần từng giao dịch.
- Chỉ cân nhắc tăng tài nguyên sau khi xác định workload và concurrency.

### Bài 3

Mỗi Order có thể có nhiều Order Lines và nhiều Payments. Join hai bảng con theo Order ID tạo tích số số dòng hàng × số giao dịch thanh toán, khiến measure của cả hai bảng lặp.

Hai cách xử lý:

1. Aggregate Order Lines và Payments về một dòng mỗi Order ID trước khi join.
2. Giữ hai fact table riêng và phân tích qua dimension dùng chung hoặc semantic relationship được thiết kế đúng.

### Bài 4

Kiểm tra số dòng/cột trả về, kích thước payload, gateway/network, số visual, marks, labels, custom visual, filter interactions và việc nhiều chart chạy đồng thời. Cô lập từng visual để xác định phần render nặng.

### Bài 5

\[
\frac{18 - 10.2}{18} \times 100 \approx 43.3\%
\]

Cần dùng cùng report, filter, user, dữ liệu, thiết bị và trạng thái cache. So median với median để tránh kết luận từ một lần chạy may mắn.

### Bài 6

1. Power BI: Performance Analyzer; khi cần xem sâu DAX dùng DAX Studio hoặc công cụ phù hợp.
2. Tableau: Performance Recording.
3. Looker: Explore SQL tab, History/System Activity và database query history.
4. Looker Studio: chart/data source diagnostics có sẵn và query history của BigQuery nếu có quyền.
5. Excel: Queries & Connections, Power Query diagnostics và kiểm tra refresh của Data Model.

### Bài 7

- Ghi baseline median và p95 của trang 12 visual.
- Ghi query count, thời gian từng visual và số dòng trả về.
- Tạo bản thử nghiệm chuyển 4 visual chi tiết sang trang riêng.
- Giữ nguyên measure, filter và quyền.
- Đo lại cùng kịch bản và cache state.
- So sánh thời gian trang đầu, số query và thời gian truy cập trang chi tiết.
- Đối soát tổng KPI trước/sau.
- Chỉ phát hành nếu cải thiện lặp lại và người dùng vẫn truy cập được dữ liệu chi tiết.

### Bài 8

Checklist:

- [ ] Baseline và phép đo sau tối ưu dùng cùng kịch bản.
- [ ] Median/p95 được so sánh đúng loại.
- [ ] Query source và model không còn điểm nghẽn chưa xử lý.
- [ ] Row count và grain được kiểm tra.
- [ ] KPI khớp nguồn.
- [ ] Filter, quyền và freshness giữ đúng.
- [ ] Dashboard không có lỗi hoặc timeout mới.
- [ ] Visual chi tiết vẫn truy cập được.
- [ ] Kết quả và giới hạn được ghi lại.

## Ghi nhớ để áp dụng

Muốn tối ưu báo cáo, trước hết phải biết người dùng đang chờ ở đâu. Đo riêng truy vấn nguồn, xử lý mô hình, truyền kết quả và render; dùng SQL/query history để kiểm tra nguồn, kiểm tra grain/relationship/measure ở model, rồi cô lập visual và tương tác ở giao diện.

Luôn giữ nguyên kịch bản đo, tách cache lạnh và cache ấm, thay đổi từng yếu tố và đối soát KPI sau tối ưu. Không có một ngưỡng thời gian hoặc số visual đúng cho mọi công cụ. Mục tiêu là tìm điểm nghẽn bằng bằng chứng, cải thiện trải nghiệm lặp lại được và giữ nguyên tính đúng, freshness cùng quyền truy cập của báo cáo.

Trước khi phát hành, hãy xác nhận: **đã đo được tầng gây chậm chưa? SQL và model có đúng grain không? kết quả trả về có quá lớn không? visual nào gây render chậm? phép đo sau tối ưu có cùng điều kiện không? KPI và freshness vẫn khớp không?**
