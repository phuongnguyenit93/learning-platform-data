# Đo thời gian truy vấn, tải báo cáo và phản hồi tương tác

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Phân biệt thời gian truy vấn nguồn, thời gian tải báo cáo và độ trễ tương tác.
2. Xác định điểm bắt đầu/kết thúc của từng phép đo để so sánh công bằng.
3. Dùng p50, p95, số lần chạy và trạng thái cache để mô tả hiệu năng.
4. Thiết lập baseline và mục tiêu hiệu năng theo tác vụ kinh doanh.
5. Đo hiệu năng ở các lớp nguồn dữ liệu, mô hình, công cụ BI và giao diện người dùng.
6. Chẩn đoán nguyên nhân chậm từ query, join, calculation, số lượng visual, dữ liệu truyền và render.
7. Chọn biện pháp tối ưu phù hợp với Excel, Power BI, Tableau, Looker và Looker Studio.
8. Kiểm thử trước/sau tối ưu trên cùng dữ liệu và cùng điều kiện.
9. Theo dõi hiệu năng, freshness và lỗi tải như các chỉ số vận hành riêng biệt.

## 1. Hiệu năng báo cáo gồm nhiều khoảng thời gian

Khi người dùng nói “dashboard chậm”, họ có thể đang mô tả nhiều vấn đề khác nhau:

- Chờ câu truy vấn chạy xong.
- Mở báo cáo và chờ biểu đồ đầu tiên xuất hiện.
- Chờ toàn bộ biểu đồ, bộ lọc và thành phần trên trang hoàn tất.
- Chọn bộ lọc nhưng phải đợi biểu đồ cập nhật.
- Chuyển trang, mở drill-down hoặc bung chi tiết.
- Xuất dữ liệu hoặc tải file.
- Chờ dữ liệu mới được cập nhật vào báo cáo.

Các khoảng thời gian này có liên quan nhưng không đồng nghĩa. Query nhanh chưa chắc dashboard tải nhanh: trình duyệt còn phải nhận dữ liệu, xử lý, dựng biểu đồ và bố trí các thành phần. Ngược lại, dashboard có thể mở nhanh nhờ cache nhưng query nền khi cache hết hạn vẫn chậm.

Để chẩn đoán đúng, cần đo ít nhất ba lớp:

1. **Query latency:** thời gian từ lúc gửi truy vấn đến khi nguồn hoặc semantic engine trả kết quả.
2. **Report load time:** thời gian từ lúc người dùng mở trang báo cáo đến khi trang đạt trạng thái đã định nghĩa, ví dụ visual đầu tiên dùng được hoặc toàn bộ visual chính đã tải xong.
3. **Interaction latency:** thời gian từ lúc người dùng thực hiện thao tác đến khi kết quả tương ứng ổn định và có thể sử dụng.

Ngoài ra, cần theo dõi refresh duration, export duration, data freshness và error rate. Không gộp chúng thành một con số “thời gian báo cáo” vì mỗi chỉ số có nguyên nhân và cách xử lý khác nhau.

Module BUSINESS_INTELLIGENCE hướng tới: **Xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh. Chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.** Đo hiệu năng phải gắn với tác vụ ra quyết định, ví dụ mở dashboard doanh thu, lọc theo vùng hoặc xem chi tiết đơn hàng.

## 2. Định nghĩa phép đo trước khi bấm giờ

Một phép đo chỉ có ý nghĩa khi biết điểm bắt đầu, điểm kết thúc và điều kiện chạy.

| Chỉ số | Điểm bắt đầu | Điểm kết thúc | Điều cần ghi |
|---|---|---|---|
| Query latency | Query được gửi tới nguồn/engine | Kết quả query sẵn sàng | Query ID, nguồn, thời gian, bytes/rows nếu có |
| First useful visual | Người dùng mở report | Visual đầu tiên cần cho tác vụ hiển thị và dùng được | Visual nào, có cần tương tác thêm không |
| Full report load | Mở report hoặc trang | Tất cả visual quan trọng đã hoàn tất | Số visual, số data source, trạng thái cache |
| Filter response | Người dùng thay filter | Các visual liên quan cập nhật xong | Filter nào, số visual bị ảnh hưởng |
| Drill-down response | Click mark hoặc mở chi tiết | Chi tiết mong muốn hiển thị | Số mark, mức chi tiết, truy vấn phát sinh |
| Export duration | Bắt đầu export | File được tạo và sẵn sàng tải | Định dạng, số dòng, kích thước file |
| Refresh duration | Bắt đầu refresh | Dữ liệu mới được nạp và xác nhận hoàn tất | Nguồn, số dòng, trạng thái refresh |
| Data freshness | Thời điểm dữ liệu được ghi nhận tại nguồn | Thời điểm người dùng xem được dữ liệu đó | Source timestamp, refresh timestamp, cache |

Không đo query latency bằng cách bấm giờ từ lúc mở trình duyệt đến lúc dashboard hiện xong. Phép đo đó là report load time, bao gồm nhiều công đoạn hơn.

### 2.1. Phân rã thời gian đầu-cuối

~~~mermaid
flowchart LR
    A[Người dùng mở hoặc thao tác] --> B[Gửi request]
    B --> C[Xác thực và lập kế hoạch]
    C --> D[Query nguồn dữ liệu]
    D --> E[Semantic model và tính toán]
    E --> F[Truyền kết quả]
    F --> G[Render visual trên client]
    G --> H[Người dùng sử dụng kết quả]
~~~

Các bước có thể chạy song song, dùng cache hoặc được tối ưu nội bộ. Vì vậy không phải lúc nào cũng cộng đơn giản thời gian từng bước để ra report load time. Hãy đo end-to-end độc lập và dùng log/profiler để tìm phần đóng góp lớn.

## 3. Dùng p50, p95 và số lần chạy

Một lần bấm giờ không đủ đại diện cho trải nghiệm người dùng. Thời gian có thể thay đổi do cache, tải máy chủ, mạng, độ lớn dữ liệu và các truy vấn đồng thời.

- **p50 (median):** 50% lần chạy có thời gian bằng hoặc thấp hơn giá trị này. Đây là trải nghiệm điển hình.
- **p95:** 95% lần chạy có thời gian bằng hoặc thấp hơn giá trị này. Đây là cách quan sát phần lớn các lượt chậm, hữu ích để đánh giá độ ổn định.
- **Maximum:** lần chạy chậm nhất trong mẫu; nhạy với ngoại lệ và không thay thế p95.
- **Error rate:** tỷ lệ lần chạy thất bại hoặc không trả kết quả hợp lệ.

Ví dụ, p50 filter response = 1,2 giây nhưng p95 = 7 giây cho thấy đa số thao tác nhanh, song vẫn có một nhóm đáng kể bị chậm. Chỉ báo cáo trung bình có thể che khuất đuôi phân phối.

### 3.1. Cách lấy mẫu nhất quán

Một quy trình benchmark đơn giản:

1. Chọn một report và một tác vụ cụ thể.
2. Ghi phiên bản report/model, nguồn dữ liệu và khoảng ngày.
3. Chạy ít nhất một lượt làm nóng nếu đang đo warm-cache performance.
4. Thực hiện 20 lần chạy với cùng bộ lọc và cùng snapshot dữ liệu.
5. Ghi thời gian từng lần, lỗi và trạng thái cache.
6. Sắp xếp thời gian tăng dần và tính p50, p95 theo một phương pháp nhất quán.
7. Lặp lại riêng với cold-cache nếu cần đo lượt mở đầu tiên.

Với phương pháp nearest-rank cho 20 mẫu, p95 là giá trị ở vị trí thứ 19 sau khi sắp xếp tăng dần. Nếu dùng PERCENTILE.INC trong Excel, hãy dùng cùng phương pháp đó cho tất cả các lần so sánh; không trộn hai phương pháp trong cùng chuỗi benchmark.

### 3.2. Tách cold cache và warm cache

- **Cold cache:** lượt chạy chưa được hưởng kết quả cache liên quan. Dùng để hiểu chi phí lần đầu, nhưng cần xác định rõ cache nào đã được làm mới.
- **Warm cache:** lượt chạy sau khi dữ liệu/query đã được truy cập. Dùng để đo trải nghiệm lặp lại.

Không so sánh cold-cache baseline với warm-cache result sau tối ưu. Ghi riêng hai nhóm để tránh kết luận sai rằng một thay đổi code đã cải thiện hiệu năng trong khi khác biệt chỉ đến từ cache.

## 4. Thiết lập baseline và mục tiêu hiệu năng

Baseline là phép đo trước khi thay đổi. Nó trả lời “hiện tại chậm ở đâu và chậm bao nhiêu?”. Mục tiêu hiệu năng trả lời “người dùng cần đợi tối đa bao lâu cho tác vụ này?”.

### 4.1. Viết mục tiêu theo tác vụ

Ví dụ mục tiêu nội bộ có thể được mô tả:

- Dashboard điều hành: p95 full report load dưới ngưỡng được nhóm nghiệp vụ thống nhất.
- Lọc Region hoặc Month: p95 interaction response trong giới hạn phù hợp với thao tác phân tích.
- Truy vấn ad hoc: có giới hạn thời gian hoặc cảnh báo khi query vượt ngân sách.
- Export dữ liệu lớn: hiển thị tiến trình hoặc thông báo phạm vi/thời gian dự kiến.
- Refresh dữ liệu: hoàn tất trước thời điểm báo cáo cần được sử dụng.

Không có một ngưỡng giây áp dụng đúng cho mọi dashboard. Một KPI card dùng cho họp điều hành cần phản hồi nhanh hơn một truy vấn phân tích lịch sử hàng triệu dòng. Hãy thống nhất ngưỡng với người dùng, phân loại mức quan trọng và ghi rõ điều kiện đo.

### 4.2. Bảng baseline

Lưu ít nhất:

| Trường | Ví dụ |
|---|---|
| Report / page | Sales Overview / Executive |
| Tác vụ | Mở trang, lọc Region, drill-down |
| Khoảng thời gian | 2026-01-01 đến 2026-03-31 |
| Filter context | Region = North, Status = complete |
| Data snapshot | 2026-04-01 06:00 |
| Cache state | Cold hoặc warm |
| Lần chạy | 1...20 |
| Query latency | Giây |
| End-to-end latency | Giây |
| Bytes processed / rows returned | Nếu nguồn hỗ trợ |
| Kết quả | Thành công/thất bại |
| Ghi chú | Phiên bản report, thay đổi môi trường |

Baseline phải đủ chi tiết để người khác lặp lại. Ghi “dashboard chậm 10 giây” mà không có filter, cache, dữ liệu và tác vụ thì khó dùng để điều tra.

## 5. Ví dụ benchmark trước và sau tối ưu

Đây là số liệu minh họa cho một dashboard bán hàng, không phải cam kết hiệu năng của bất kỳ sản phẩm nào.

Điều kiện thử:

- Fact table có khoảng 1,2 triệu dòng.
- Report ban đầu có 18 visual và 7 nguồn dữ liệu.
- Bộ lọc: 90 ngày, một Region, Status = complete.
- Warm-cache benchmark gồm 20 lần chạy cùng snapshot dữ liệu.
- p50 và p95 được tính trên cùng phương pháp cho cả hai phiên bản.

| Phép đo | Trước tối ưu p50 | Trước tối ưu p95 | Sau tối ưu p50 | Sau tối ưu p95 |
|---|---:|---:|---:|---:|
| Full report load | 8,4 giây | 12,6 giây | 3,7 giây | 5,2 giây |
| Filter response | 3,2 giây | 5,1 giây | 1,1 giây | 1,8 giây |
| Source query | 4,9 giây | 8,0 giây | 1,6 giây | 2,4 giây |
| Export | 15 giây | 22 giây | 8 giây | 11 giây |

Bytes processed của truy vấn BigQuery trong ví dụ giảm từ 18 GB xuống 3,2 GB, tức giảm khoảng 82%. Data freshness vẫn là 15 phút ở cả hai phiên bản; tối ưu truy vấn không tự làm dữ liệu mới hơn.

Các thay đổi minh họa:

- Thay query quét toàn bộ lịch sử bằng bộ lọc partition date.
- Chỉ chọn các cột cần dùng.
- Tạo bảng tổng hợp theo ngày và Region cho các KPI tổng quan.
- Giảm số visual trùng lặp và bỏ một số chart ít được sử dụng.
- Giảm số lần blend nguồn dữ liệu trong trang chính.
- Dùng drill-through để mở chi tiết khi người dùng thực sự cần.

Không kết luận chỉ từ một con số. Nếu query latency giảm nhưng report load không đổi, phần chậm có thể nằm ở render, mạng hoặc số lượng visual. Nếu bytes processed giảm nhưng thời gian không giảm, cần kiểm tra slot contention, concurrency, cache và phần xử lý phía client.

## 6. Chẩn đoán theo từng lớp

### 6.1. Lớp nguồn dữ liệu

Dấu hiệu:

- Query duration cao.
- Bytes processed lớn.
- Query plan có bước scan/join/aggregate tốn nhiều tài nguyên.
- Một truy vấn chạy chậm ngay cả khi chỉ gọi từ SQL console.

Hướng kiểm tra:

- Có lọc theo partition column không?
- Có SELECT * trong query không?
- Có join làm tăng số dòng ngoài dự kiến không?
- Có GROUP BY trên grain quá chi tiết không?
- Có tính lại cùng một phép tổng hợp cho nhiều chart không?
- Có thể dùng bảng tổng hợp, materialized view hoặc incremental pipeline không?

### 6.2. Lớp mô hình và semantic layer

Dấu hiệu:

- Một measure chậm hơn rõ rệt so với các measure khác.
- Thêm dimension hoặc join khiến truy vấn tăng đột biến.
- Một dashboard có nhiều phép tính lặp lại.
- Kết quả sai hoặc chậm khi filter theo dimension đặc thù.

Hướng kiểm tra:

- Cardinality và relationship có đúng không?
- Có fanout do join một-nhiều không?
- Measure có tính ở grain phù hợp không?
- Có calculated field lồng nhiều lớp hoặc table calculation tốn kém không?
- Có thể chuẩn hóa metric ở semantic model để tái sử dụng không?
- Có cần aggregate awareness hoặc bảng tổng hợp ở grain báo cáo không?

### 6.3. Lớp report và visual

Dấu hiệu:

- Query riêng lẻ nhanh nhưng trang tải lâu.
- Một trang có quá nhiều chart hoặc chart có quá nhiều marks.
- Mỗi thao tác filter làm nhiều visual không liên quan cùng chạy lại.
- Dashboard có nhiều blend hoặc nhiều data source.

Hướng kiểm tra:

- Visual nào thực sự phục vụ quyết định?
- Có biểu đồ nào thể hiện cùng thông tin?
- Có thể chuyển chart chi tiết sang trang drill-down?
- Filter có áp dụng đến tất cả visual cần thiết không?
- Có thể giảm số marks, cột, series hoặc dimension trong một chart?
- Có thể giảm số data source hoặc chuẩn hóa về một model?

### 6.4. Lớp truyền dữ liệu và trình duyệt

Dấu hiệu:

- Query đã hoàn tất nhưng visual vẫn chờ.
- Report nặng khi có nhiều bảng, hình ảnh, custom visualization hoặc thành phần nhúng.
- Tốc độ thay đổi theo mạng, thiết bị hoặc trình duyệt.

Hướng kiểm tra:

- Số lượng dòng và cột trả về có lớn không?
- Có gửi trường chi tiết không cần thiết tới client?
- Có quá nhiều visual render cùng lúc?
- Có custom visualization hoặc nội dung nhúng gây tải bổ sung?
- So sánh trên cùng thiết bị, trình duyệt và mạng.

## 7. Tối ưu truy vấn BigQuery

### 7.1. Lọc partition và chọn cột cần thiết

Nếu bảng phân vùng theo order_date, hãy giới hạn khoảng ngày trực tiếp trên trường partition:

~~~sql
SELECT
  order_date,
  region,
  SUM(revenue) AS revenue,
  SUM(cost) AS cost
FROM bi_prod.reporting.sales_fact
WHERE order_date >= DATE '2026-01-01'
  AND order_date < DATE '2026-04-01'
GROUP BY order_date, region
~~~

Tránh SELECT * nếu dashboard chỉ cần bốn trường. Chỉ chọn các cột cần thiết giúp giảm lượng dữ liệu đọc và truyền.

### 7.2. Kiểm tra query plan và job metadata

Khi query chậm:

1. Mở query details trong BigQuery.
2. Xem execution details/query plan.
3. Xác định stage scan, join, shuffle hoặc aggregate tốn thời gian.
4. So sánh bytes processed, slot milliseconds, rows read và rows output nếu có.
5. Kiểm tra partition pruning và clustering.
6. Thử query rút gọn trên cùng phạm vi dữ liệu.

Bytes processed là lượng dữ liệu được xử lý, không phải thời gian query. Slot milliseconds phản ánh mức sử dụng tài nguyên tính toán theo thời gian; cũng không thể thay thế latency mà người dùng cảm nhận.

### 7.3. Tạo lớp tổng hợp phù hợp

Nếu dashboard tổng quan chỉ cần doanh thu theo ngày và Region, không nhất thiết truy vấn hàng triệu dòng order line mỗi lần. Có thể tạo bảng tổng hợp:

~~~sql
SELECT
  order_date,
  region,
  SUM(revenue) AS revenue,
  SUM(cost) AS cost,
  SUM(revenue - cost) AS profit,
  COUNT(DISTINCT order_id) AS order_count
FROM bi_prod.reporting.sales_fact
GROUP BY order_date, region
~~~

Bảng tổng hợp cần có lịch cập nhật và quy tắc xử lý late-arriving data, hoàn tiền và đơn bị cập nhật trạng thái. Không thay bảng fact bằng aggregate table nếu dashboard cần drill-down đến dòng giao dịch.

### 7.4. Đừng tối ưu query bằng cách làm sai KPI

Các biện pháp như bỏ join, đổi COUNT DISTINCT thành COUNT hoặc cộng tỷ lệ có thể làm query nhanh nhưng kết quả sai. Mỗi thay đổi query/model phải chạy lại test tính đúng đắn và đối soát tổng trước khi benchmark.

## 8. Tối ưu mô hình và phép tính

### 8.1. Giữ grain và quan hệ rõ ràng

- Dùng star schema khi phù hợp: fact ở grain giao dịch và dimension ở grain mô tả.
- Đảm bảo khóa dimension duy nhất ở phía one của quan hệ.
- Tránh many-to-many hoặc bidirectional filter nếu chưa cần thiết.
- Kiểm tra join fanout trước khi tính SUM.
- Dùng distinct count khi KPI định nghĩa số đối tượng duy nhất.

### 8.2. Tính trước khi cần thiết

Các phép tính được lặp lại trên hàng triệu dòng có thể được chuẩn hóa ở warehouse hoặc semantic model. Ví dụ:

- Revenue = Quantity × Unit Price − Discount.
- Profit = Revenue − Cost.
- Ngày kinh doanh theo múi giờ chuẩn.
- Phân loại đơn hoàn tất.

Tuy nhiên, chỉ tính trước khi quy tắc ổn định và có chủ sở hữu. Nếu tính trước sai grain hoặc làm mất khả năng lọc cần thiết, báo cáo sẽ nhanh nhưng khó dùng hoặc sai.

### 8.3. Giảm cardinality và độ phức tạp

Các trường có rất nhiều giá trị riêng biệt như transaction ID, timestamp tới mili giây hoặc chuỗi mô tả dài có thể làm mô hình nặng hơn. Chỉ đưa vào model và visual khi có nhu cầu nghiệp vụ.

Không xóa key cần thiết cho join hoặc drill-down chỉ để giảm cardinality. Hãy tách trường kỹ thuật khỏi các dimension hiển thị cho người dùng và chỉ cung cấp khi cần.

## 9. Tối ưu theo công cụ

### 9.1. Power BI

Các bước đo:

1. Mở Performance Analyzer trong Power BI Desktop.
2. Bắt đầu recording.
3. Refresh visual hoặc thao tác slicer/filter.
4. Ghi duration của từng visual.
5. Kiểm tra DAX query và thời gian hiển thị visual.
6. Copy query hoặc dùng công cụ phân tích DAX phù hợp để điều tra sâu.

Hướng tối ưu:

- Dùng star schema và relationship rõ ràng.
- Giảm cột không sử dụng và cardinality không cần thiết.
- Dùng measure thay cho calculated column khi phép tính cần phản hồi theo filter context và phù hợp với mô hình.
- Kiểm tra DAX có lặp iterator trên tập lớn hoặc tạo context transition không cần thiết.
- Dùng incremental refresh cho fact lớn khi chính sách lưu trữ và cập nhật cho phép.
- Tránh quá nhiều visual trên một trang; kiểm tra visual nào tạo truy vấn chậm.

Incremental refresh chủ yếu giảm công việc refresh dữ liệu; nó không tự động làm mọi truy vấn tương tác nhanh hơn.

### 9.2. Tableau

Các bước đo:

1. Bật Performance Recording từ menu Help hoặc chức năng ghi hiệu năng tương ứng trong phiên bản đang dùng.
2. Mở workbook và thực hiện tác vụ cần đo.
3. Dừng recording.
4. Mở workbook ghi hiệu năng để xem các sự kiện như query execution, layout và rendering.
5. Xác định worksheet hoặc truy vấn chiếm nhiều thời gian.

Hướng tối ưu:

- Giảm số marks và dimension không cần thiết.
- Tránh dashboard có quá nhiều worksheet cùng truy vấn một nguồn.
- Dùng extract khi phù hợp với yêu cầu freshness và vận hành.
- Giảm số quick filter hoặc action gây truy vấn lại nhiều lần.
- Tối ưu LOD/table calculations sau khi xác nhận kết quả.
- Chuyển phần chi tiết lớn sang worksheet hoặc dashboard drill-down.

Extract có thể tăng tốc một số workload nhưng cần lịch refresh, dung lượng lưu và kiểm soát độ mới. Live connection phù hợp khi cần dữ liệu gần thời gian thực và nguồn đủ khả năng phục vụ query.

### 9.3. Looker và Looker Studio

Không nhầm hai sản phẩm:

- **Looker:** nền tảng BI có LookML, Explore, model và query history.
- **Looker Studio:** công cụ báo cáo với data source connector, chart và dashboard.

Với Looker:

- Dùng Explore history/System Activity để xác định query chậm và tần suất chạy.
- Kiểm tra SQL sinh ra, join, symmetric aggregates và grain.
- Tối ưu LookML, derived table, persistent derived table hoặc aggregate table khi phù hợp.
- Không thêm join vào Explore nếu dashboard không cần.

Với Looker Studio:

- Kiểm tra thời gian tải report và từng chart.
- Giảm số chart, blend và data source không cần thiết.
- Tối ưu query ở nguồn BigQuery hoặc bảng/view cung cấp cho connector.
- Kiểm tra data freshness, cache và credentials.
- Hạn chế trả quá nhiều dòng chi tiết nếu dashboard chỉ cần số tổng hợp.

### 9.4. Excel

Đo riêng hai hoạt động:

- Thời gian mở workbook và tính toán công thức.
- Thời gian refresh Power Query, connection, PivotTable hoặc Data Model.

Hướng tối ưu:

- Dùng Excel Table và structured references thay vì tham chiếu toàn cột không cần thiết trong công thức phức tạp.
- Hạn chế công thức volatile như INDIRECT, OFFSET, NOW, TODAY khi chúng làm tính toán lại quá nhiều.
- Tránh lặp cùng một phép tính nặng ở nhiều ô; dùng helper columns hoặc LET khi phù hợp.
- Hạn chế conditional formatting áp dụng lên vùng quá lớn.
- Dùng Power Query để biến đổi dữ liệu thay vì hàng nghìn công thức lặp.
- Giảm số pivot cache hoặc bảng tổng hợp trùng lặp khi workbook lớn.
- Dùng Manual Calculation chỉ như biện pháp kiểm soát có chủ đích; phải tính lại trước khi phát hành để tránh số liệu cũ.

## 10. Cache, refresh và data freshness

Ba khái niệm thường bị nhầm:

- **Cache:** kết quả đã tính được giữ lại để phục vụ request tương tự nhanh hơn.
- **Refresh:** thao tác yêu cầu hệ thống cập nhật dữ liệu hoặc tính lại.
- **Data freshness:** độ mới của dữ liệu so với nguồn hoặc thời điểm nghiệp vụ.

Dashboard tải nhanh nhờ cache không có nghĩa dữ liệu đã mới nhất. Refresh hoàn tất cũng không bảo đảm report nhanh nếu query và render vẫn nặng.

Khi kiểm tra cache:

1. Ghi rõ benchmark là cold hay warm.
2. Không thay đổi filter giữa các lần so sánh nếu mục tiêu là đo cùng một query.
3. Ghi thời điểm refresh và data snapshot.
4. Kiểm tra cache invalidation sau khi dữ liệu thay đổi.
5. Đánh giá cả trải nghiệm sau cache expiry nếu đó là tình huống người dùng thường gặp.

Chọn refresh cadence theo nhu cầu nghiệp vụ. Báo cáo doanh thu ngày có thể chỉ cần cập nhật theo lịch; dashboard vận hành trực tiếp có thể cần độ mới cao hơn. Không đặt refresh quá dày nếu nguồn dữ liệu, chi phí hoặc người dùng không cần.

## 11. Thiết kế dashboard để giảm tải tương tác

Một dashboard hiệu quả không cần hiển thị mọi phân tích trên một trang.

Nguyên tắc:

- Đưa KPI quan trọng và xu hướng chính lên đầu.
- Giữ số visual vừa đủ cho một câu hỏi kinh doanh.
- Dùng filter mặc định hợp lý, ví dụ 90 ngày gần nhất thay vì toàn bộ lịch sử.
- Tránh filter action khiến nhiều trang hoặc nhiều visual không liên quan cùng chạy lại.
- Dùng drill-down hoặc trang chi tiết cho các phân tích sâu.
- Hạn chế bảng hiển thị hàng nghìn dòng khi người dùng chỉ cần tổng hợp.
- Hiển thị trạng thái tải hoặc thông báo khi một thao tác cần thời gian.
- Không tự refresh liên tục nếu không có yêu cầu nghiệp vụ.

Đừng loại bỏ một biểu đồ quan trọng chỉ để đạt một con số benchmark. Hãy đo giá trị sử dụng của visual và chi phí hiệu năng của nó, rồi chọn cách trình bày phù hợp.

## 12. Quy trình tối ưu và xác nhận sau thay đổi

1. **Xác định tác vụ:** người dùng đang mở trang, lọc, drill-down, refresh hay export?
2. **Định nghĩa phép đo:** start, end, p50/p95, cold/warm, dữ liệu và filter.
3. **Ghi baseline:** lưu kết quả trước thay đổi và phiên bản report/model.
4. **Tách lớp chậm:** query, semantic model, truyền dữ liệu, render hay refresh.
5. **Chọn một thay đổi có giả thuyết:** ví dụ lọc partition sẽ giảm bytes processed.
6. **Giữ nguyên dữ liệu và filter:** chỉ thay đổi yếu tố đang thử nghiệm.
7. **Chạy lại test hiệu năng:** cùng số lần, cùng cache state, cùng môi trường.
8. **Chạy lại test tính đúng:** tổng tiền, số đơn, tỷ lệ và các edge cases.
9. **So sánh p50/p95 và lỗi:** không chỉ so sánh một lần chạy tốt nhất.
10. **Ghi trade-off:** freshness, chi phí, khả năng drill-down, bảo trì và quyền truy cập.
11. **Triển khai có kiểm soát:** lưu phiên bản, thông báo thay đổi và theo dõi sau phát hành.
12. **Đặt lịch rà soát:** đo lại khi dữ liệu tăng, model thay đổi hoặc người dùng phản ánh chậm.

## 13. Bài thực hành: chẩn đoán dashboard bán hàng chậm

Một dashboard Sales Overview có:

- Fact table 1,2 triệu dòng.
- 18 visual trên một trang.
- 7 data sources, trong đó có nhiều blend.
- Bộ lọc mặc định toàn bộ lịch sử.
- Một chart chi tiết hiển thị Order ID và Customer ID.
- Người dùng phản ánh mở trang chậm và mỗi lần đổi Region phải chờ.

Nhóm BI thực hiện benchmark warm-cache với 20 lần chạy cùng snapshot dữ liệu.

| Phép đo | Baseline p50 | Baseline p95 |
|---|---:|---:|
| Full report load | 8,4 giây | 12,6 giây |
| Filter response | 3,2 giây | 5,1 giây |
| Source query | 4,9 giây | 8,0 giây |
| Export | 15 giây | 22 giây |
| BigQuery bytes processed | 18 GB | 18 GB |

Sau khi tối ưu query partition, tạo bảng tổng hợp theo ngày/Region, giảm visual trùng lặp và chuyển bảng chi tiết sang trang drill-down:

| Phép đo | Sau tối ưu p50 | Sau tối ưu p95 |
|---|---:|---:|
| Full report load | 3,7 giây | 5,2 giây |
| Filter response | 1,1 giây | 1,8 giây |
| Source query | 1,6 giây | 2,4 giây |
| Export | 8 giây | 11 giây |
| BigQuery bytes processed | 3,2 GB | 3,2 GB |

Data freshness vẫn là 15 phút. Các số liệu trên là kết quả giả định của bài tập, không phải chuẩn hiệu năng bắt buộc.

**Yêu cầu:**

1. Xác định ba lớp phép đo chính và giải thích chúng khác nhau thế nào.
2. Tính phần trăm giảm bytes processed.
3. Chỉ ra ít nhất ba giả thuyết giải thích vì sao query chậm.
4. Chỉ ra ít nhất ba giả thuyết giải thích vì sao report load chậm ngoài query.
5. Đề xuất hai thay đổi ở nguồn dữ liệu, hai thay đổi ở semantic model và hai thay đổi ở dashboard.
6. Nêu điều kiện cần giữ cố định để so sánh trước/sau công bằng.
7. Giải thích vì sao data freshness không tự thay đổi khi query nhanh hơn.
8. Xác định các test tính đúng phải chạy lại sau khi tạo bảng tổng hợp.
9. Đề xuất một SLO p95 phù hợp với tác vụ và giải thích cách thống nhất với người dùng.

### Gợi ý tự đối chiếu

- Query latency là thời gian query; report load time là thời gian tải trang theo mốc đã định nghĩa; interaction latency là thời gian từ thao tác tới kết quả ổn định.
- Bytes processed giảm từ 18 GB xuống 3,2 GB, giảm khoảng **82,2%**.
- Query có thể chậm do quét toàn lịch sử, SELECT *, join fanout, group by quá chi tiết hoặc tính lặp.
- Report có thể chậm do 18 visual, 7 nguồn/blend, nhiều marks, dữ liệu trả về lớn, render hoặc mạng.
- Giữ nguyên snapshot, khoảng ngày, filter, thiết bị, trình duyệt, môi trường và cache state.
- Refresh cadence 15 phút không đổi nên freshness vẫn là 15 phút dù query nhanh hơn.
- Sau khi tổng hợp, kiểm tra lại Revenue, Cost, Profit, Order Count, Customer Count, distinct count theo Region/Month và các trường hợp đơn nhiều dòng.
- SLO cần do người dùng và nhóm BI thống nhất; không lấy ngưỡng minh họa của bài tập làm chuẩn chung.

## 14. Checklist trước khi bàn giao

### Định nghĩa và phép đo

- [ ] Đã phân biệt query latency, report load time và interaction latency.
- [ ] Start/end của từng phép đo được ghi rõ.
- [ ] Đã tách cold-cache và warm-cache.
- [ ] Đã đo đủ số lần và báo cáo p50/p95.
- [ ] Đã ghi filter, data snapshot, thiết bị và phiên bản report.
- [ ] Data freshness và refresh duration được theo dõi riêng.

### Chẩn đoán và tối ưu

- [ ] Đã xác định lớp gây chậm bằng profiler/log phù hợp.
- [ ] Query được kiểm tra partition, bytes processed, join và query plan.
- [ ] Semantic model được kiểm tra grain, cardinality và fanout.
- [ ] Dashboard được kiểm tra số visual, marks, filters và data sources.
- [ ] Đã đánh giá cache và refresh cadence.
- [ ] Các tối ưu không làm thay đổi định nghĩa KPI hoặc quyền truy cập.

### Xác nhận và vận hành

- [ ] Benchmark trước/sau dùng cùng điều kiện.
- [ ] p50/p95 và error rate được so sánh.
- [ ] Test tính đúng của KPI đã chạy lại.
- [ ] Trade-off về freshness, chi phí và drill-down được ghi nhận.
- [ ] SLO được thống nhất theo tác vụ kinh doanh.
- [ ] Có baseline, người phụ trách và lịch rà soát sau phát hành.

## Ghi nhớ

**Query nhanh, dashboard tải nhanh và thao tác phản hồi nhanh là ba mục tiêu liên quan nhưng khác nhau.** Đo riêng từng lớp, dùng p50/p95, kiểm soát cache và giữ nguyên điều kiện benchmark. Chẩn đoán từ nguồn dữ liệu tới semantic model, report, truyền dữ liệu và render; tối ưu đúng nút thắt rồi chạy lại cả test hiệu năng lẫn test tính đúng. Theo dõi data freshness và refresh riêng để dashboard BUSINESS_INTELLIGENCE vừa nhanh vừa đáng tin cậy.

## Tài liệu tham khảo

- [Google Cloud — BigQuery query performance overview](https://cloud.google.com/bigquery/docs/best-practices-performance-overview)
- [Google Cloud — Optimize query computation](https://cloud.google.com/bigquery/docs/best-practices-performance-compute)
- [Microsoft Learn — Use Performance Analyzer in Power BI Desktop](https://learn.microsoft.com/power-bi/create-reports/desktop-performance-analyzer)
- [Microsoft Learn — Understand star schema and the importance for Power BI](https://learn.microsoft.com/power-bi/guidance/star-schema)
- [Tableau Help — Performance Recording](https://help.tableau.com/current/pro/desktop/en-us/perf_record_create.htm)
- [Tableau Help — Optimize Workbook Performance](https://help.tableau.com/current/pro/desktop/en-us/perf_workbooks.htm)
- [Looker documentation — System Activity](https://cloud.google.com/looker/docs/system-activity)
- [Looker Studio — Improve report performance](https://cloud.google.com/looker/docs/studio/improve-report-performance)
