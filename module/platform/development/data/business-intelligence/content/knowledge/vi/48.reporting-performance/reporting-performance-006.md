# Lựa chọn bộ nhớ đệm, extract hoặc truy vấn trực tiếp phù hợp

> **Chương:** Hiệu năng  
> **Phạm vi:** Business Intelligence (BI) — chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và dashboard, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

Một báo cáo BI có thể phản hồi rất nhanh nhưng hiển thị dữ liệu cũ; cũng có thể luôn truy vấn dữ liệu mới nhất nhưng chậm khi nhiều người cùng mở. Cách kết nối và lưu dữ liệu ảnh hưởng trực tiếp đến độ mới, tốc độ, tải nguồn, chi phí và cách vận hành báo cáo.

Bài này giúp bạn lựa chọn giữa ba cơ chế thường gặp: **bộ nhớ đệm (cache)**, **extract/import** và **truy vấn trực tiếp (live/direct query)**. Bạn sẽ phân biệt vai trò của từng cơ chế, xem cách Power BI, Tableau, Looker và Excel triển khai, rồi dùng yêu cầu nghiệp vụ để chọn một phương án hoặc kết hợp nhiều phương án.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích cache, extract/import và live/direct query hoạt động như thế nào.
2. Phân biệt cache kết quả truy vấn với bản sao dữ liệu được lưu trong BI engine.
3. Đánh giá lựa chọn theo độ mới dữ liệu, latency, concurrency, dung lượng và chi phí.
4. Nhận biết tải truy vấn chuyển về database trong chế độ direct/live.
5. Thiết kế lịch refresh cho extract và kiểm soát dữ liệu cập nhật muộn.
6. Thiết lập cache expiration và invalidation phù hợp với ETL.
7. Hiểu thuật ngữ tương ứng trong Power BI, Tableau, Looker và Excel.
8. Nhận diện trường hợp nên dùng một cơ chế hoặc kiến trúc kết hợp.
9. Lập test case để so sánh các phương án bằng cùng dữ liệu và workload.
10. Đưa ra quyết định có căn cứ và tiêu chí theo dõi sau triển khai.

## 2. Phân biệt ba cơ chế

### 2.1. Bộ nhớ đệm — cache

Cache lưu kết quả đã được tính để có thể trả lại khi truy vấn tương ứng được chạy lại trong khoảng thời gian còn hiệu lực. Thay vì đọc và tính lại toàn bộ dữ liệu, hệ thống có thể tái sử dụng kết quả đã có.

Đặc điểm:

- Có thể giảm số truy vấn lặp lại đến nguồn dữ liệu.
- Phản hồi nhanh hơn khi có cache hit.
- Có thể trả dữ liệu cũ nếu cache chưa hết hạn hoặc chưa được làm mới sau ETL.
- Dung lượng và thời gian giữ cache thường được quản lý bằng TTL, chính sách freshness hoặc trigger.
- Cache là lớp tăng tốc, không phải bản sao dữ liệu đầy đủ để thay thế mô hình dữ liệu.

Cache có thể dùng cùng extract/import hoặc live/direct query. Vì vậy, không nên xem cache là một chế độ kết nối loại trừ hai chế độ còn lại.

### 2.2. Extract hoặc Import — lưu một bản dữ liệu trong BI

Extract/import tạo một bản sao dữ liệu từ nguồn và lưu trong công cụ BI hoặc data engine của nền tảng. Khi người dùng mở báo cáo, nhiều phép lọc và tổng hợp được thực hiện trên bản dữ liệu đã nạp.

Đặc điểm:

- Thường cho trải nghiệm tương tác nhanh vì truy vấn phân tích chạy trên engine được tối ưu cho BI.
- Giảm số truy vấn tương tác gửi trực tiếp về nguồn.
- Có thể lọc cột, dòng hoặc tổng hợp trước khi lưu để giảm dung lượng.
- Dữ liệu chỉ mới bằng lần refresh thành công gần nhất.
- Cần dung lượng lưu trữ, compute và thời gian cho refresh.
- Phải xử lý bản ghi cập nhật, xóa và dữ liệu đến muộn nếu dùng incremental refresh.

### 2.3. Truy vấn trực tiếp — live/direct query

Live/direct query giữ dữ liệu chi tiết ở nguồn. Khi người dùng mở visual, thay filter hoặc drill-down, công cụ BI gửi truy vấn đến database hoặc warehouse để lấy kết quả.

Đặc điểm:

- Có thể thấy dữ liệu mới hơn mà không cần nhập lại toàn bộ semantic model hoặc extract.
- Không cần lưu một bản sao đầy đủ dữ liệu chi tiết trong BI engine.
- Phụ thuộc vào tốc độ nguồn, network, gateway, connection pool và khả năng xử lý truy vấn đồng thời.
- Nhiều visual hoặc nhiều người dùng có thể tạo ra một đợt truy vấn lớn.
- Có thể có cache ở công cụ BI, gateway hoặc database; direct query không đồng nghĩa mọi lần tương tác đều luôn đọc vật lý từ đĩa nguồn.

## 3. Thuật ngữ tương ứng trên các nền tảng

Tên gọi giữa các công cụ không hoàn toàn giống nhau:

| Nền tảng | Lưu dữ liệu trong BI | Truy vấn trực tiếp | Cache / tiền xử lý |
|---|---|---|---|
| Power BI | Import mode | DirectQuery; Live connection tới semantic model/Analysis Services | Query cache theo capacity/cấu hình, aggregations, composite model |
| Tableau | Extract, thường dùng Hyper | Live connection | Query cache, extract refresh, aggregate trong extract |
| Looker | Không có chế độ extract/import phía người dùng giống Power BI; có thể dùng PDT | Explore gửi SQL tới database | Query result cache, datagroup, persistent derived tables (PDT) |
| Excel | Power Query load vào worksheet hoặc Data Model | Kết nối truy vấn nguồn khi refresh; không đồng nhất với DirectQuery của Power BI | Kết quả đã nạp trong workbook, cache của nguồn và nền tảng |

**Lưu ý về Looker:** PDT là bảng dẫn xuất được lưu bền vững trong database, không phải file extract nằm trong Looker. Looker vẫn truy vấn database, có thể đọc từ PDT thay vì tính lại logic dẫn xuất từ các bảng gốc. Query result cache là một cơ chế riêng.

**Lưu ý về Power BI:** DirectQuery gửi truy vấn tới nguồn dữ liệu của model. Live connection kết nối tới một semantic model hoặc Analysis Services đã tồn tại và chuyển truy vấn tới mô hình đó; nó không đồng nghĩa với việc Power BI gửi SQL trực tiếp tới relational database. Hãy xác định đúng tầng nhận truy vấn khi đánh giá tải và quyền vận hành.

**Lưu ý về Excel:** Khi Power Query nạp dữ liệu vào worksheet hoặc Data Model, người dùng phân tích trên dữ liệu đã nạp. Việc chọn Refresh sẽ chạy lại truy vấn để cập nhật. Một connection-only query không tự biến workbook thành mô hình DirectQuery giống Power BI.

## 4. So sánh theo tiêu chí vận hành

| Tiêu chí | Cache | Extract / Import | Live / Direct query |
|---|---|---|---|
| Độ mới | Phụ thuộc TTL và invalidation | Phụ thuộc lần refresh | Phụ thuộc nguồn, cache và thời điểm truy vấn |
| Tốc độ tương tác | Rất nhanh khi cache hit | Thường ổn định và nhanh | Phụ thuộc database và network |
| Tải nguồn | Giảm truy vấn lặp | Tập trung vào thời điểm refresh | Tăng theo thao tác và concurrency |
| Lưu trữ | Lưu kết quả truy vấn | Lưu bản dữ liệu được trích xuất | Không cần bản sao đầy đủ trong BI engine |
| Dữ liệu lớn | Không lưu toàn bộ dữ liệu, nhưng phụ thuộc dung lượng cache | Bị giới hạn bởi storage/capacity và refresh | Có thể truy vấn dữ liệu lớn nếu nguồn đáp ứng |
| Cập nhật | Hết hạn hoặc bị invalidated | Full/incremental refresh | Truy vấn nguồn theo tương tác |
| Offline | Không phải mục tiêu chính | Có thể hỗ trợ khi bản extract sẵn có | Thường cần kết nối tới nguồn |
| Vận hành | Quản lý TTL, key và invalidation | Quản lý refresh, storage, schema và dữ liệu muộn | Quản lý capacity nguồn, kết nối, timeout và query plan |

Không có lựa chọn luôn nhanh nhất. Một extract quá lớn có thể refresh rất lâu; một direct query trên warehouse được tối ưu có thể phản hồi nhanh; cache có thể không giúp ích nếu người dùng liên tục đổi filter khiến hầu hết truy vấn đều là cache miss.

## 5. Các câu hỏi cần trả lời trước khi lựa chọn

### 5.1. Người dùng cần dữ liệu mới đến mức nào?

Hãy hỏi nghiệp vụ cần dữ liệu:

- Theo ngày hoặc theo ca.
- Theo giờ hoặc mỗi 15 phút.
- Trong vài phút.
- Gần thời gian thực.

Độ mới phải tính từ thời điểm dữ liệu được ghi nhận ở nguồn, qua ingestion, refresh hoặc cache đến khi người dùng xem. Chỉ đặt lịch refresh mỗi 15 phút không bảo đảm dữ liệu luôn mới tối đa 15 phút nếu pipeline nguồn còn trễ.

### 5.2. Người dùng cần phản hồi nhanh đến mức nào?

Xác định thời gian phản hồi cho:

- Mở dashboard lần đầu.
- Đổi filter.
- Drill-down.
- Chuyển trang.
- Export dữ liệu.

Dùng P95 hoặc P99 cho workload có đủ mẫu, không chỉ dùng thời gian trung bình. Đặt ngưỡng theo thao tác cụ thể, ví dụ P95 mở dashboard dưới 5 giây.

### 5.3. Có bao nhiêu người dùng đồng thời?

Ước lượng số phiên cùng mở báo cáo, số visual trên mỗi trang và số truy vấn có thể phát sinh cho mỗi thao tác. Direct query chuyển phần lớn công việc tương tác về nguồn; cần kiểm tra nguồn có chịu được burst truy vấn hay không.

### 5.4. Nguồn có thể phục vụ workload BI không?

Nguồn OLTP thường ưu tiên giao dịch ứng dụng. Truy vấn tổng hợp nhiều tháng, join nhiều bảng và nhiều người dùng cùng lúc có thể ảnh hưởng giao dịch. Nếu dùng direct query, cân nhắc warehouse, read replica, workload isolation, aggregate table hoặc giới hạn concurrency.

### 5.5. Có đủ dung lượng và ngân sách cho extract không?

Tính cả:

- Kích thước dữ liệu sau khi nén.
- Số bản extract/semantic model cần lưu.
- Dung lượng tăng theo thời gian.
- Compute và thời gian full/incremental refresh.
- Gateway hoặc dịch vụ kết nối nguồn.
- Chi phí của các lần refresh và xử lý dữ liệu lịch sử.

## 6. Cây quyết định lựa chọn

Có thể dùng trình tự sau:

~~~text
Bắt đầu từ yêu cầu báo cáo
          |
          v
Dữ liệu phải mới gần tức thời?
       /       \
     Có         Không
     |            |
     v            v
Nguồn chịu       Có thể chấp nhận
được query?      refresh theo lịch?
   /   \             /   \
 Có    Không        Có    Không
 |       |           |      |
 v       v           v      v
Live/   Read       Extract/  Đánh giá
Direct  replica,   Import    lại SLA và
        aggregate  + cache   kiến trúc
          |
          v
Có nhiều truy vấn lặp lại?
          |
          v
Thêm cache nếu TTL không
vi phạm yêu cầu freshness
~~~

Cây quyết định chỉ giúp thu hẹp phương án. Cần kiểm chứng bằng workload thực tế, vì một nguồn có thể đáp ứng live query ở 5 người dùng nhưng suy giảm rõ rệt ở 50 người dùng.

## 7. Khi nào nên ưu tiên cache?

Cache phù hợp khi:

- Nhiều người dùng chạy cùng truy vấn hoặc cùng bộ lọc.
- Báo cáo có mẫu truy vấn lặp lại theo giờ/ngày.
- Nguồn dữ liệu không cần thay đổi sau mỗi thao tác.
- Có thể chấp nhận một khoảng trễ được xác định.
- Có cơ chế invalidation rõ ràng sau khi ETL hoàn tất.

Không nên kéo dài TTL chỉ để tăng cache hit nếu người dùng cần dữ liệu mới. TTL phải nằm trong ngân sách freshness của báo cáo.

### 7.1. Chọn TTL theo ngân sách độ mới

Độ cũ dữ liệu có thể được xem như tổng các độ trễ:

- Độ trễ ghi nhận ở nguồn.
- Độ trễ ingestion và xử lý.
- Độ trễ refresh hoặc cache.
- Độ trễ phân phối đến người dùng.

Có thể ước lượng:

\[
\text{Data age} \approx
\text{Source lag} + \text{Pipeline lag} +
\text{Refresh/cache age} + \text{Delivery lag}
\]

Ví dụ báo cáo phải phản ánh dữ liệu trong vòng 15 phút. Nếu pipeline nguồn đã mất 8 phút, cache không thể được giữ thêm 15 phút. Ngân sách còn lại cho cache và phân phối chỉ khoảng 7 phút.

### 7.2. Invalidation quan trọng hơn chỉ đặt thời gian hết hạn

Nếu ETL hoàn tất lúc 06:30, cache của truy vấn chạy lúc 06:25 cần được làm mới hoặc invalidated theo chính sách. Nếu chỉ dùng TTL 1 giờ, người dùng có thể thấy dữ liệu trước batch mới đến gần 07:25.

Với lịch ETL ổn định, nên liên kết cache với trạng thái pipeline hoặc datagroup nếu nền tảng hỗ trợ. Trong Looker, datagroup có thể đồng bộ cache expiration với ETL trigger; persist_for phù hợp cho chính sách thời gian đơn giản hơn.

## 8. Khi nào nên ưu tiên extract/import?

Extract/import phù hợp khi:

- Báo cáo cập nhật theo lịch và không cần phản ánh từng giao dịch ngay lập tức.
- Nhiều người dùng thường xuyên tương tác với cùng mô hình dữ liệu.
- Database nguồn không nên nhận các truy vấn phân tích lặp lại.
- Dữ liệu có thể lọc hoặc tổng hợp trước khi nạp.
- BI engine có đủ dung lượng và thời gian refresh đáp ứng SLA.

### 8.1. Full refresh và incremental refresh

**Full refresh** thay thế toàn bộ dữ liệu đã lưu bằng bản mới. Cách này đơn giản về logic nhưng có thể tốn thời gian và compute khi dữ liệu lớn.

**Incremental refresh** chỉ nạp phần dữ liệu được xác định là mới hoặc thay đổi. Cách này giảm khối lượng công việc nhưng cần trường watermark đáng tin cậy và quy tắc xử lý dữ liệu đến muộn.

Trước khi chọn incremental refresh, kiểm tra:

1. Có cột xác định bản ghi mới hoặc cập nhật không?
2. Bản ghi lịch sử có thể bị sửa không?
3. Có giao dịch bị xóa hoặc chuyển trạng thái không?
4. Có cần refresh lại một cửa sổ ngày gần nhất không?
5. Có quy trình full refresh định kỳ để đối chiếu không?

Nếu chỉ append dữ liệu mới, một đơn chuyển từ pending sang paid có thể không được cập nhật trong extract. Dashboard khi đó vẫn nhanh nhưng sai.

### 8.2. Giảm dung lượng extract

- Chỉ lấy các cột được báo cáo sử dụng.
- Lọc bỏ lịch sử ngoài phạm vi nghiệp vụ.
- Tổng hợp trước nếu người dùng không cần grain chi tiết.
- Dùng kiểu dữ liệu phù hợp.
- Tách bảng fact lớn khỏi các bảng ít thay đổi khi kiến trúc cho phép.
- Kiểm tra dung lượng sau khi nén và thời gian refresh thực tế.

Không loại bỏ trường chỉ vì chưa thấy xuất hiện trên dashboard hiện tại nếu trường đó cần cho drill-down, filter, kiểm toán hoặc báo cáo khác.

## 9. Khi nào nên ưu tiên live/direct query?

Live/direct query phù hợp khi:

- Dữ liệu phải mới hơn khoảng refresh extract có thể đáp ứng.
- Database hoặc warehouse được tối ưu cho truy vấn phân tích.
- Nguồn có đủ compute và connection cho concurrency dự kiến.
- Truy vấn có thể được push xuống nguồn hiệu quả.
- Doanh nghiệp không muốn lưu thêm một bản sao dữ liệu chi tiết trong BI.

Cần kiểm tra:

- Query plan và index/partition.
- Network latency và gateway.
- Số truy vấn do mỗi dashboard page tạo ra.
- Connection pool, queue và timeout.
- Tải đồng thời với workload giao dịch khác.
- Truy vấn rộng, filter có cardinality cao và export lớn.

Nếu nguồn là database giao dịch, không nên mặc định cho phép hàng chục dashboard chạy truy vấn tổng hợp trực tiếp trên primary. Hãy dùng warehouse hoặc read replica phù hợp nếu cần cách ly workload.

## 10. Cách các công cụ triển khai

### 10.1. Power BI

- **Import:** dữ liệu được nạp vào semantic model. Visual truy vấn dữ liệu đã import; cần refresh để thấy thay đổi ở nguồn.
- **DirectQuery:** visual truy vấn nguồn khi người dùng tương tác. Tốc độ phụ thuộc nguồn và các giới hạn của connector/Power BI.
- **Composite model:** có thể kết hợp bảng Import, DirectQuery và Dual để cân bằng dữ liệu lịch sử, dữ liệu mới và hiệu năng.
- **Cache:** query cache có thể giảm thời gian cho truy vấn lặp lại khi được capacity/cấu hình hỗ trợ; cần kiểm tra freshness và chính sách cache thực tế.

Live connection tới semantic model/Analysis Services là một chế độ kết nối riêng. Khi dùng chế độ này, kiểm thử cả hiệu năng của semantic model upstream và đường truyền từ Power BI tới mô hình đó.

Nếu dùng Import, thiết kế lịch refresh và incremental refresh theo watermark. Nếu dùng DirectQuery, kiểm tra query folding, số truy vấn, thời gian phản hồi và capacity của nguồn.

### 10.2. Tableau

- **Extract:** bản snapshot dữ liệu được lưu trong Tableau Data Engine, thường ở định dạng Hyper. Có thể cấu hình filter, aggregation, full refresh hoặc incremental refresh.
- **Live:** Tableau gửi truy vấn đến database và hiển thị kết quả trả về.
- **Cache:** có thể giúp truy vấn lặp lại nhanh hơn, kể cả với live connection, tùy chính sách cache và trạng thái dữ liệu.
- **Published data source:** có thể là live hoặc extract; cần xác nhận kiểu kết nối thực tế khi bàn giao.

Khi incremental refresh, xác định cột dùng làm watermark và cách xử lý bản ghi cũ bị sửa. Nếu Tableau Cloud không truy cập được nguồn private, đánh giá Tableau Bridge hoặc kiến trúc extract phù hợp.

### 10.3. Looker

Looker thường truy vấn database qua SQL khi người dùng chạy Explore. Có hai cơ chế cần phân biệt:

- **Query result cache:** giữ kết quả truy vấn theo chính sách persist_for hoặc datagroup.
- **Persistent Derived Table (PDT):** bảng dẫn xuất được lưu trong database để tránh tính lại một phép biến đổi nặng cho mỗi truy vấn.

Datagroup có thể dùng SQL trigger hoặc interval trigger để đồng bộ cache expiration và lịch rebuild PDT với ETL. PDT không phải extract được tải vào bộ nhớ của Looker; nó là bảng được lưu ở database.

Ví dụ LookML rút gọn cho cache gắn với trạng thái ETL:

~~~lookml
datagroup: sales_refresh {
  sql_trigger: SELECT MAX(completed_at)
               FROM warehouse.etl_audit ;;
  max_cache_age: "1 hour"
}

persist_with: sales_refresh
~~~

Tên bảng, trường và connection cần thay bằng mô hình thực tế. Chỉ dùng trigger khi trường kiểm soát thực sự thay đổi sau batch thành công; nếu không, cache có thể không được invalidated đúng lúc.

### 10.4. Excel và Power Query

Power Query có thể:

- Nạp dữ liệu vào worksheet.
- Nạp dữ liệu vào Excel Data Model.
- Tạo connection-only query để tái sử dụng trong các query khác.
- Refresh thủ công, khi mở workbook hoặc theo cơ chế refresh được nền tảng hỗ trợ.

Nếu người dùng mở workbook và phân tích trên dữ liệu đã nạp, workbook đang dùng bản dữ liệu tại lần refresh gần nhất. Không gọi connection-only query là live report nếu người dùng vẫn đang xem bảng dữ liệu đã nạp từ trước.

## 11. Kết hợp các cơ chế

Ba cơ chế có thể kết hợp:

| Kiến trúc | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Import/Extract + Cache | Nạp dữ liệu theo lịch, cache kết quả visual/truy vấn lặp | Báo cáo quản trị nhiều người dùng, dữ liệu cập nhật theo batch |
| Direct/Live + Cache ngắn | Truy vấn nguồn, tái sử dụng kết quả trong một khoảng ngắn | Dữ liệu cập nhật thường xuyên nhưng vẫn có truy vấn lặp |
| Direct/Live + Aggregate | Truy vấn bảng tổng hợp hoặc view đã tối ưu | Dữ liệu lớn, cần freshness cao, truy vấn chi tiết quá tốn kém |
| Import lịch sử + Direct dữ liệu mới | Lịch sử lưu trong BI, dữ liệu gần nhất truy vấn trực tiếp | Cần vừa phân tích lịch sử dài vừa theo dõi dữ liệu mới |
| Looker PDT + Query Cache | Tiền xử lý bảng dẫn xuất trong database và cache kết quả Explore | Truy vấn lặp lại trên logic biến đổi nặng |

Không phải mọi nền tảng đều có cùng tính năng hybrid. Ví dụ Power BI có composite model và storage mode; Tableau cho phép chuyển data source giữa Live và Extract; Looker phối hợp PDT, datagroup và query cache theo mô hình riêng.

## 12. Ví dụ lựa chọn cho hai báo cáo

### 12.1. Dashboard doanh thu cho cuộc họp buổi sáng

Yêu cầu:

- Dữ liệu cập nhật một lần mỗi ngày.
- Người dùng chấp nhận độ trễ tối đa khoảng 2 giờ.
- Có 50 quản lý truy cập trong giờ cao điểm.
- Dashboard có nhiều biểu đồ và filter.
- Database giao dịch đang phục vụ ứng dụng bán hàng.

Lựa chọn hợp lý để thử nghiệm:

- Nạp dữ liệu vào warehouse và dùng Import/Extract cho báo cáo.
- Dùng incremental refresh nếu có watermark đáng tin cậy.
- Làm mới sau khi batch ETL và kiểm tra chất lượng hoàn tất.
- Warm cache cho các dashboard phổ biến trước giờ họp.
- Kiểm tra quyền và tổng KPI sau refresh.

Lý do: workload đọc lặp lại và số người dùng đồng thời cao; không cần truy vấn trực tiếp database giao dịch cho mỗi visual.

### 12.2. Dashboard tồn kho cho vận hành

Yêu cầu:

- Dữ liệu cần mới trong vòng 1 phút.
- Có 10 nhân viên vận hành truy cập.
- Warehouse có read replica và capacity cho truy vấn tương tác.
- Người dùng cần xem trạng thái tồn kho gần hiện tại.

Lựa chọn có thể phù hợp:

- Dùng live/direct query tới warehouse hoặc read replica.
- Tối ưu truy vấn theo sản phẩm, kho và thời gian.
- Chỉ dùng cache ngắn nếu tổng độ trễ vẫn nằm trong ngân sách freshness.
- Nếu yêu cầu dưới 1 phút là nghiêm ngặt, có thể phải giảm TTL hoặc buộc truy vấn mới theo cơ chế được nền tảng hỗ trợ.
- Đo tải khi nhiều người cùng lọc và drill-down.

Lý do: extract theo lịch có thể không đáp ứng độ mới; live query phù hợp nếu nguồn đủ sức xử lý tải.

## 13. Ước lượng tải truy vấn và tác động cache

Một dashboard có 8 visual và 50 người dùng cùng mở. Nếu mỗi visual cần một truy vấn riêng, đợt mở đầu có thể tạo tối đa khoảng:

\[
50 \times 8 = 400 \text{ lượt truy vấn}
\]

Đây là ước lượng trên để hình dung burst, không phải số truy vấn cố định. Công cụ có thể gộp truy vấn, tái sử dụng kết quả hoặc tạo thêm truy vấn phụ cho filter và metadata.

- Với direct query, phần lớn truy vấn tương tác có thể đi tới nguồn nếu không có cache hit.
- Với extract/import, nguồn chủ yếu chịu tải trong lúc refresh; thao tác người dùng được xử lý trên BI engine.
- Với cache, truy vấn giống nhau có thể được tái sử dụng trong thời gian còn hiệu lực, nhưng filter, quyền hoặc ngữ cảnh khác nhau có thể làm kết quả không thể dùng chung.

Cần đo query count thực tế bằng lịch sử truy vấn và telemetry, không dùng phép nhân trên làm dự báo dung lượng cuối cùng.

## 14. Kiểm thử trước khi chốt phương án

So sánh các lựa chọn trên cùng snapshot, cùng KPI, cùng filter và cùng workload.

| ID | Kiểm thử | Điều cần xác nhận |
|---|---|---|
| MODE-01 | Đối chiếu số liệu giữa các chế độ | Total, Paid Revenue và các KPI khớp |
| MODE-02 | Đo direct/live cache lạnh | Thời gian truy vấn nguồn và P95 |
| MODE-03 | Đo cache nóng | Cache hit, latency và số truy vấn nguồn giảm |
| MODE-04 | Thay filter | Cache key/invalidation và kết quả đúng |
| MODE-05 | Cập nhật dữ liệu nguồn | Thời gian dữ liệu mới xuất hiện ở từng chế độ |
| MODE-06 | Full extract refresh | Thời gian, dung lượng và ảnh hưởng người dùng |
| MODE-07 | Incremental refresh | Bản ghi mới, cập nhật, xóa và late-arriving data |
| MODE-08 | Load nhiều người dùng | P95, P99, queue, error rate và source CPU |
| MODE-09 | Refresh đồng thời truy vấn | Không vượt SLA hoặc làm nghẽn nguồn |
| MODE-10 | Kiểm tra RLS | Không rò rỉ dữ liệu giữa người dùng |
| MODE-11 | Cache invalidation sau ETL | Không trả kết quả cũ ngoài ngân sách |
| MODE-12 | Đo chi phí | Compute, storage, refresh và query workload |

Một phương án chỉ được chấp nhận khi đồng thời đạt tính đúng, freshness, hiệu năng và bảo mật. Không chọn extract chỉ vì dashboard nhanh nếu refresh không kịp; cũng không chọn direct query chỉ vì dữ liệu mới nếu nguồn không chịu được tải.

## 15. Ma trận quyết định tham khảo

| Điều kiện chính | Ưu tiên thử | Cần kiểm soát |
|---|---|---|
| Dữ liệu cập nhật theo ngày, nhiều người dùng, truy vấn lặp | Import/Extract + Cache | Refresh window, dung lượng, late updates |
| Dữ liệu cập nhật từng phút, nguồn khỏe | Live/Direct + Cache ngắn hoặc không cache | Source capacity, latency, query concurrency |
| Cùng truy vấn chạy lặp lại, freshness cho phép trễ | Cache | TTL, invalidation, bảo mật |
| Dữ liệu rất lớn, không thể import toàn bộ | Direct/Live hoặc mô hình hybrid | Aggregate, partition, source capacity |
| Biến đổi nặng được dùng lại nhiều lần | PDT/materialized table + cache | Rebuild trigger, storage và thời gian build |
| Dữ liệu lịch sử ổn định, dữ liệu mới cần cập nhật nhanh | Hybrid nếu nền tảng hỗ trợ | Ranh giới thời gian và nhất quán giữa hai phần |

## 16. Quy trình lựa chọn trong dự án

1. Phân loại báo cáo theo mức độ freshness: gần thời gian thực, theo phút, theo giờ hay theo ngày.
2. Thu thập workload: số người dùng, visual, filter, drill và export.
3. Đo hiệu năng nguồn với truy vấn đại diện.
4. Ước lượng dung lượng extract/import và thời gian refresh.
5. Xác định cache policy, TTL và sự kiện invalidation.
6. Kiểm tra quyền truy cập, RLS và dữ liệu nhạy cảm ở mọi chế độ.
7. Dựng thử ít nhất hai phương án có khả năng đáp ứng yêu cầu.
8. Chạy cùng bộ test và so sánh P95, freshness, tải nguồn, storage và chi phí.
9. Chọn phương án đáp ứng SLA với vận hành đơn giản và có thể giám sát.
10. Ghi rõ lý do lựa chọn, giới hạn và điều kiện phải đánh giá lại.

## 17. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Dashboard nhanh nhưng số liệu cũ | Cache TTL quá dài hoặc extract chưa refresh | Kiểm tra watermark, refresh history và invalidation |
| Dashboard chậm khi nhiều người mở | Direct query dồn tải về nguồn | Kiểm tra concurrency, query plan, replica hoặc extract |
| Extract refresh mất nhiều giờ | Full refresh quá lớn hoặc nguồn chậm | Lọc cột/dòng, incremental refresh, partition và compute |
| Incremental extract thiếu thay đổi lịch sử | Chỉ lấy bản ghi có ID mới | Dùng updated_at, refresh cửa sổ gần nhất hoặc full refresh định kỳ |
| Cache hit thấp | Filter và tham số truy vấn khác nhau liên tục | Phân tích query history, nhóm workload và chuẩn hóa filter phổ biến |
| Cache trả dữ liệu cũ sau ETL | Cache không được invalidated theo batch | Đồng bộ datagroup hoặc sự kiện refresh |
| Looker PDT rebuild quá lâu | Derived table lớn hoặc trigger không hợp lý | Xem SQL, persistence strategy và dependency |
| Direct query bị timeout | Nguồn thiếu capacity hoặc truy vấn không tối ưu | Tối ưu SQL, aggregate, partition và giới hạn concurrency |
| Người dùng khác quyền thấy kết quả bất thường | Cache/security context không được kiểm thử | Kiểm tra access filters, RLS và thử bằng tài khoản thực |
| Chi phí tăng dù dashboard ít người dùng | Refresh quá thường xuyên hoặc truy vấn nền lớn | Đo riêng compute refresh, query và cache hit |

## 18. Tiêu chí nghiệm thu và checklist

Trước khi phát hành, xác nhận:

- [ ] Đã xác định freshness requirement và SLA cho từng báo cáo?
- [ ] Đã phân biệt cache kết quả với extract/import?
- [ ] Đã đánh giá live/direct query có làm quá tải nguồn không?
- [ ] Đã đo workload và số người dùng đồng thời?
- [ ] Đã chọn TTL phù hợp với ngân sách freshness?
- [ ] Cache được invalidated sau ETL hoặc sự kiện cập nhật?
- [ ] Extract có full/incremental refresh và quy tắc xử lý dữ liệu muộn?
- [ ] Đã kiểm tra dung lượng, thời gian refresh và chi phí?
- [ ] Đã kiểm tra cache lạnh/nóng và P95/P99?
- [ ] Đã kiểm tra RLS, access filter và export?
- [ ] Đã so sánh KPI trên cùng snapshot giữa các phương án?
- [ ] Đã kiểm tra refresh đồng thời với workload người dùng?
- [ ] Đã ghi lại lý do lựa chọn và giới hạn vận hành?
- [ ] Có người chịu trách nhiệm theo dõi freshness, refresh và hiệu năng?

**Ghi nhớ:** Cache giúp tái sử dụng kết quả truy vấn; extract/import lưu một bản dữ liệu trong BI engine; live/direct query gửi truy vấn đến nguồn khi người dùng tương tác. Cache có thể kết hợp với hai phương án còn lại. Hãy lựa chọn dựa trên freshness, workload, năng lực nguồn, dung lượng và chi phí; sau đó kiểm chứng bằng cùng dữ liệu và hành vi người dùng thực tế.

**Tài liệu tham khảo chính thức:**

- [Power BI: Use DirectQuery in Power BI Desktop](https://learn.microsoft.com/power-bi/connect-data/desktop-use-directquery)
- [Power BI: Data refresh and storage modes](https://learn.microsoft.com/power-bi/connect-data/refresh-data)
- [Tableau: Extract Your Data](https://help.tableau.com/current/pro/desktop/en-us/extracting_data.htm)
- [Tableau: Test Your Data and Use Extracts](https://help.tableau.com/current/pro/desktop/en-us/perf_extracts.htm)
- [Tableau: Refresh Data Sources](https://help.tableau.com/current/pro/desktop/en-us/refreshing_data.htm)
- [Looker: Caching queries and datagroups](https://docs.cloud.google.com/looker/docs/caching-and-datagroups)
- [Looker: Derived tables and persistent derived tables](https://docs.cloud.google.com/looker/docs/derived-tables)
- [Looker: persist_for for models](https://docs.cloud.google.com/looker/docs/reference/param-model-persist-for)
