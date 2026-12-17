# Kiểm tra số truy vấn về nguồn khi người dùng tương tác với DirectQuery

Một báo cáo Power BI theo dõi doanh thu có nhiều biểu đồ, thẻ KPI và slicer. Khi người dùng chọn một chi nhánh hoặc đổi khoảng thời gian, các visual tải lại và báo cáo có cảm giác chậm. Nhóm BI cần biết thao tác đó thực sự gửi bao nhiêu truy vấn tới database, visual nào tạo nhiều truy vấn và liệu số truy vấn tăng do bộ lọc, tương tác giữa visual hay do cách thiết kế mô hình.

Trong chương **Hiệu năng Power BI** của mô-đun **Business Intelligence (BI)**, bài học này hướng dẫn đo số truy vấn nguồn khi người dùng tương tác với báo cáo ở chế độ **DirectQuery**. Người học sẽ dùng Performance Analyzer để nhận diện truy vấn và thời gian của từng visual, DAX Studio Server Timings để xem các sự kiện DirectQuery do semantic model phát ra, và công cụ trace ở database để đếm lệnh thực tế được nguồn tiếp nhận. Bài học cũng trình bày cách lập kịch bản thử nghiệm, tách truy vấn nền khỏi truy vấn do thao tác, so sánh cache nóng/lạnh, và diễn giải kết quả mà không nhầm số truy vấn với số visual hoặc số lần nhấp chuột.

> **Nguyên tắc:** Một lần tương tác có thể làm nhiều visual gửi truy vấn; một visual cũng có thể phát sinh nhiều truy vấn nguồn. Muốn biết database thực sự nhận bao nhiêu lệnh, cần đo ở phía nguồn và đối chiếu với dấu thời gian của thao tác.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vì sao DirectQuery gửi truy vấn tới nguồn khi visual cần dữ liệu.
2. Phân biệt số truy vấn DAX, số sự kiện DirectQuery và số lệnh nguồn.
3. Dùng Performance Analyzer để xác định visual và thao tác cần điều tra.
4. Dùng DAX Studio Server Timings để quan sát truy vấn DirectQuery được semantic model phát ra.
5. Dùng SQL Server Profiler hoặc Extended Events để đo lệnh tới SQL Server.
6. Thiết kế thử nghiệm riêng cho tải trang, thay đổi slicer, cross-filter, drill và xóa bộ lọc.
7. Tách truy vấn do người dùng tạo ra khỏi truy vấn metadata, refresh, nền hoặc phiên người dùng khác.
8. Đọc số truy vấn cùng thời gian, CPU, logical reads và độ trễ.
9. So sánh cache nóng/lạnh và lặp lại thử nghiệm để kết quả có ý nghĩa.
10. Đề xuất tối ưu dựa trên bằng chứng thay vì chỉ dựa vào cảm giác báo cáo chậm.

## 2. DirectQuery gửi truy vấn tới nguồn như thế nào?

Ở chế độ DirectQuery, dữ liệu chi tiết không được nhập toàn bộ vào bộ nhớ của semantic model như Import mode. Khi người dùng mở trang hoặc thay đổi bộ lọc, Power BI đánh giá measure và ngữ cảnh visual, sau đó chuyển phần truy vấn cần thiết tới nguồn dữ liệu thông qua connector.

~~~mermaid
flowchart TD
    User["Người dùng<br/>mở trang / chọn slicer"] --> Visual["Power BI visual"]
    Visual --> DAX["DAX query trên semantic model"]
    DAX --> Engine["Formula / Storage Engine"]
    Engine --> Connector["DirectQuery connector"]
    Connector --> Source["Database / nguồn dữ liệu"]
    Source --> Result["Kết quả truy vấn"]
    Result --> Visual
~~~

Các bước có thể diễn ra song song. Một trang có nhiều visual có thể phát nhiều truy vấn cùng lúc; một truy vấn DAX có thể được chuyển thành nhiều truy vấn nguồn tùy mô hình, measure, connector và cách engine tối ưu.

### 2.1. Vì sao một lần nhấp có thể tạo nhiều truy vấn?

Ví dụ người dùng chọn Branch = HCM:

- Biểu đồ doanh thu theo tháng cần dữ liệu theo tháng.
- Thẻ KPI tổng doanh thu cần một giá trị tổng.
- Bảng Top sản phẩm cần nhóm và sắp xếp theo sản phẩm.
- Visual so sánh mục tiêu cần dữ liệu từ bảng Target hoặc một nguồn khác.
- Slicer phụ thuộc có thể cần truy vấn để cập nhật danh sách lựa chọn.

Power BI có thể phát truy vấn cho nhiều visual phụ thuộc vào bộ lọc. Một visual phức tạp cũng có thể cần nhiều truy vấn do measure, bảng nguồn, tổng phụ hoặc cách connector dịch biểu thức.

### 2.2. Một truy vấn DAX không nhất thiết là một truy vấn nguồn

| Lớp quan sát | Đơn vị thường thấy | Công cụ |
|---|---|---|
| Visual | Một visual và các pha xử lý của nó | Performance Analyzer |
| Semantic model | DAX query và sự kiện DirectQuery/Storage Engine | DAX Studio Server Timings |
| Database | RPC, batch hoặc lệnh SQL được nguồn tiếp nhận/hoàn tất | SQL Server Extended Events, Profiler hoặc query history |

Không được lấy số dòng trong Performance Analyzer rồi gọi đó là số lệnh SQL. Performance Analyzer tập trung vào thời gian của visual và truy vấn DAX; nó không phải bộ đếm chính xác mọi request mà database nhận được.

Tương tự, một truy vấn DAX được ghi nhận không bảo đảm chỉ tạo đúng một request ở database. Để trả lời câu hỏi “nguồn nhận bao nhiêu truy vấn”, cần xác định rõ đang đếm sự kiện DirectQuery ở semantic model hay request thực tế ở database.

## 3. Phạm vi và dữ liệu minh họa

Giả sử báo cáo bán hàng dùng mô hình:

- FactSales: giao dịch bán hàng, ở độ hạt một dòng bán hàng.
- DimDate: ngày và tháng.
- DimBranch: chi nhánh.
- DimProduct: sản phẩm.
- DimChannel: kênh bán.

FactSales được truy vấn bằng DirectQuery tới SQL Server. Các dimension có thể ở DirectQuery, Dual hoặc Import tùy thiết kế composite model. Vì vậy, một số tương tác có thể đọc bảng tổng hợp trong Import/Dual, trong khi tương tác khác phải gửi truy vấn tới FactSales.

### 3.1. Các thao tác cần kiểm tra

| Mã thử | Thao tác người dùng | Câu hỏi cần trả lời |
|---|---|---|
| T0 | Mở trang báo cáo lần đầu | Trang khởi tạo gửi bao nhiêu request nguồn? |
| T1 | Chọn một chi nhánh trên slicer | Bao nhiêu request phát sinh sau lựa chọn? |
| T2 | Chọn nhiều chi nhánh | Số request có tăng hay chỉ nội dung filter thay đổi? |
| T3 | Chọn một tháng | Các visual phụ thuộc có truy vấn lại không? |
| T4 | Chọn một cột trong biểu đồ để cross-filter | Bao nhiêu visual bị ảnh hưởng? |
| T5 | Drill-down hoặc drill-through | Truy vấn nguồn thay đổi ra sao? |
| T6 | Xóa toàn bộ bộ lọc | Trang có phát sinh truy vấn mới cho trạng thái mặc định không? |

Các thao tác là các ca độc lập. Khi chạy thử, cần đưa báo cáo về cùng trạng thái ban đầu trước mỗi ca để tránh cộng dồn bộ lọc.

## 4. Chuẩn bị môi trường đo

Một phép đo có ý nghĩa phải cô lập được thao tác người dùng và request nguồn tương ứng.

### 4.1. Ghi nhận cấu hình

Trước khi đo, ghi lại:

- Power BI Desktop hoặc Service và phiên bản sử dụng.
- Chế độ kết nối của từng bảng: DirectQuery, Import hoặc Dual.
- Loại nguồn và connector.
- Số visual trên trang và các tương tác đang bật.
- Slicer, page filter, report filter và visual filter.
- Gateway có tham gia hay không.
- Nguồn dữ liệu, database, môi trường và thời điểm thử.
- Người dùng/role đang chạy báo cáo, bao gồm RLS nếu có.

Nếu không ghi nhận cấu hình, hai lần thử có thể khác nhau vì mô hình, quyền hoặc trạng thái dữ liệu chứ không phải vì thao tác.

### 4.2. Dùng môi trường kiểm thử phù hợp

Ưu tiên database và semantic model dành cho kiểm thử hiệu năng. Trace ở nguồn có thể thu thập SQL text, tên ứng dụng, người dùng kết nối và thông tin truy vấn. Cần tuân thủ quyền truy cập, chính sách bảo mật và quy trình của DBA.

Không bật trace chi tiết hoặc xóa cache trên hệ thống production nếu chưa được người quản trị cho phép. Việc bật execution plan chi tiết, thu thập nhiều SQL text hoặc chạy thử lặp lại có thể tạo tải bổ sung.

### 4.3. Tách các phiên chạy

- Chỉ dùng một phiên báo cáo kiểm thử nếu muốn quy kết request cho một thao tác.
- Tạm dừng refresh hoặc tác vụ nền không thuộc kịch bản.
- Đóng các tab báo cáo khác có thể cùng truy cập semantic model.
- Không để người kiểm thử khác thay đổi slicer trong lúc đo.
- Ghi thời điểm bắt đầu và kết thúc từng thao tác.

Nếu không thể cô lập người dùng khác, cần lọc trace bằng database, login, application name, client host hoặc session ID khi các thuộc tính đó khả dụng.

## 5. Đo ở cấp visual bằng Performance Analyzer

Performance Analyzer là bước đầu để tìm visual chậm và truy vấn DAX liên quan.

### 5.1. Cách thực hiện

Trong Power BI Desktop:

1. Mở report cần kiểm thử.
2. Chọn View → Performance Analyzer.
3. Chọn Start recording.
4. Dùng Refresh visuals để ghi lại thời gian tải trang.
5. Mở từng mục visual để xem các pha thời gian.
6. Thực hiện một thao tác, ví dụ chọn Branch = HCM, rồi ghi lại kết quả.
7. Dùng Copy query nếu cần lưu DAX query của visual để phân tích sâu hơn.
8. Dừng recording sau khi hoàn thành ca thử.

### 5.2. Các pha thời gian

| Pha | Ý nghĩa |
|---|---|
| DAX query | Thời gian thực thi truy vấn DAX của visual |
| Direct query | Thời gian liên quan đến truy vấn nguồn trong trường hợp DirectQuery |
| Visual display | Thời gian dựng và hiển thị visual |
| Other | Các công việc khác của visual, ví dụ xử lý nội bộ hoặc chờ |

Tên và cách phân rã pha có thể khác theo phiên bản và loại visual. Dùng chúng để xác định nơi cần điều tra, không cộng cơ học mọi pha thành số request database.

### 5.3. Performance Analyzer trả lời câu hỏi gì?

Performance Analyzer giúp trả lời:

- Visual nào tốn nhiều thời gian nhất?
- DAX query của visual nào chậm?
- Pha DirectQuery có chiếm nhiều thời gian không?
- Sau một thao tác, visual nào phải chạy lại?
- Có thể sao chép DAX query để kiểm tra bằng DAX Studio không?

Nó không tự cho biết chính xác database đã nhận bao nhiêu RPC hoặc batch. Để đếm request thực tế, cần thêm DAX Studio hoặc trace ở nguồn.

## 6. Bắt truy vấn report và phân tích bằng DAX Studio

DAX Studio có các chức năng phục vụ hai mục đích khác nhau:

- **All Queries:** ghi nhận các DAX query được gửi tới semantic model, bao gồm query phát sinh khi người dùng tương tác với report đang kết nối.
- **Server Timings:** phân tích thời gian của một DAX query được chạy trong DAX Studio, bao gồm thời gian Formula Engine, Storage Engine và các DirectQuery event mà engine phát ra khi connector cung cấp thông tin.

Không dùng hai chức năng này thay thế cho database trace. All Queries ghi nhận truy vấn ở semantic model; Server Timings giúp phân tích một truy vấn; database trace mới xác nhận request thực tế được nguồn nhận.

### 6.1. Dùng All Queries để bắt tương tác report

1. Mở PBIX trong Power BI Desktop.
2. Mở DAX Studio và kết nối tới model đang chạy.
3. Chọn All Queries để bắt các truy vấn gửi tới model.
4. Quay lại report và thực hiện đúng một thao tác, ví dụ chọn Branch = HCM.
5. Quay lại DAX Studio, dừng trace sau khi các visual ổn định.
6. Lọc các DAX query theo thời điểm và nội dung để nhận diện truy vấn do thao tác vừa tạo.
7. Lưu truy vấn hoặc timestamp cần phân tích tiếp.

All Queries không phải bộ đếm SQL ở database. Một DAX query được ghi nhận có thể không gửi request mới nếu cache hoặc aggregation đáp ứng được; cũng có thể tạo nhiều truy vấn nguồn.

### 6.2. Dùng Server Timings để phân tích một DAX query

1. Sao chép DAX query từ Performance Analyzer hoặc All Queries.
2. Mở query trong cửa sổ truy vấn DAX Studio.
3. Chọn Server Timings.
4. Chạy query.
5. Xem thời gian Formula Engine, Storage Engine và DirectQuery event.
6. Nếu có SQL text, kiểm tra truy vấn được chuyển xuống nguồn.

Kết quả Server Timings cho biết query đó được engine xử lý ra sao. Khi muốn đếm request phát sinh từ thao tác report, cần dùng All Queries để nhận diện DAX query và trace nguồn để xác nhận số RPC/batch thực tế. Không cộng query tự chạy trong DAX Studio vào số liệu của thao tác report.

### 6.3. Cách diễn giải

- Một DAX query có thể tạo nhiều DirectQuery event.
- Một DirectQuery event có thể được gửi tới nguồn dưới dạng RPC hoặc batch tùy connector.
- Cache hoặc aggregation có thể làm một truy vấn DAX không cần gửi lệnh tới nguồn.
- Nhiều visual có thể phát event song song.
- DAX Studio đo ở lớp semantic model/engine; trace database xác nhận request nguồn.

## 7. Đếm request thực tế ở SQL Server

Với SQL Server, có thể dùng Extended Events hoặc SQL Server Profiler. Extended Events thường phù hợp hơn cho trace có kiểm soát vì có thể chọn event, action, filter và target.

### 7.1. Event cần quan sát

| Event | Khi nào hữu ích |
|---|---|
| rpc_completed | Ghi nhận RPC hoàn tất; nhiều lệnh từ connector có thể được gửi qua RPC, ví dụ gọi sp_executesql |
| sql_batch_completed | Ghi nhận batch SQL hoàn tất |
| rpc_starting / sql_batch_starting | Hữu ích khi cần xem thời điểm bắt đầu; tránh đếm đồng thời cả starting và completed thành hai request |
| attention | Hỗ trợ nhận biết request bị hủy hoặc timeout trong một số trường hợp |

Không nên chỉ thu thập sql_batch_completed nếu connector gửi truy vấn chủ yếu dưới dạng RPC; khi đó số request sẽ bị đếm thiếu. Ngược lại, không cộng mù mọi event start và completed vì một request có thể xuất hiện ở cả hai giai đoạn.

### 7.2. Các trường nên thu thập

- Timestamp bắt đầu/kết thúc nếu event cung cấp.
- Database name.
- Client application name.
- Client host name.
- Session ID.
- Login hoặc principal theo chính sách bảo mật.
- SQL text hoặc statement.
- Duration.
- CPU time.
- Logical reads và writes nếu event có cung cấp.
- Error/result code nếu event có cung cấp.

Chỉ thu thập những trường cần thiết. SQL text có thể chứa literal hoặc dữ liệu nhạy cảm; áp dụng quyền xem, thời hạn lưu và chính sách che dữ liệu của tổ chức.

### 7.3. Cấu hình trace theo nguyên tắc

Khi tạo Extended Events session:

1. Chọn rpc_completed và sql_batch_completed phù hợp với cách connector gửi lệnh.
2. Thêm action để xác định database, application, host và session.
3. Lọc vào database kiểm thử và client liên quan nếu có thể.
4. Ghi ra event file hoặc target được DBA phê duyệt.
5. Bật trace ngay trước ca thử và dừng sau ca thử.
6. Đọc số event hoàn tất, SQL text, thời gian và tài nguyên.

Nếu dùng SQL Server Profiler, chọn các event RPC:Completed và SQL:BatchCompleted; tránh chọn thêm các event bắt đầu rồi cộng chúng vào tổng hoàn tất. Profiler có thể tạo overhead đáng kể nếu trace rộng, nên giới hạn thời gian và bộ lọc.

### 7.4. Không nhầm số event với số statement

Một RPC có thể gọi sp_executesql với một statement SQL; một batch có thể chứa nhiều statement. Vì vậy, cần ghi rõ định nghĩa đếm:

- **Request count:** số RPC/batch hoàn tất được nguồn nhận.
- **Statement count:** số statement SQL thực thi bên trong các request.
- **DirectQuery event count:** số event DirectQuery ở lớp semantic model.

Ba chỉ số này có thể khác nhau. Với mục tiêu đo tải request lên database, hãy dùng request count và thống nhất cách xử lý batch chứa nhiều statement.

## 8. Quy trình thử nghiệm theo từng tương tác

Để so sánh số truy vấn giữa các thao tác, mỗi ca thử cần cùng điểm bắt đầu và cùng cách đo.

### 8.1. Bước chuẩn bị

1. Mở trang báo cáo ở trạng thái mặc định.
2. Ghi lại bộ lọc hiện tại và danh sách visual.
3. Bật Performance Analyzer nếu cần phân tích visual.
4. Bật DAX Studio Server Timings nếu cần phân tích DirectQuery event.
5. Bắt đầu database trace và xác nhận trace ghi được event.
6. Ghi timestamp bắt đầu của ca thử.
7. Thực hiện đúng một thao tác, không nhấp liên tục.
8. Chờ tất cả visual ổn định.
9. Ghi timestamp kết thúc, dừng hoặc đánh dấu trace.
10. Lặp lại từ trạng thái ban đầu cho ca tiếp theo.

### 8.2. Ma trận thử nghiệm

| Ca | Hành động | Kết quả cần ghi |
|---|---|---|
| T0 | Mở trang mặc định | Request nguồn khi khởi tạo các visual |
| T1 | Chọn một chi nhánh | Request phát sinh trong khoảng thao tác |
| T2 | Chọn thêm chi nhánh thứ hai | Request tăng thêm hay thay đổi theo tập filter |
| T3 | Chọn một tháng | Request cho visual theo thời gian và KPI |
| T4 | Cross-filter từ biểu đồ | Số visual bị kích hoạt và request tương ứng |
| T5 | Drill-down hoặc drill-through | Request mới cho cấp chi tiết |
| T6 | Clear all filters | Request cần để khôi phục trạng thái mặc định |

Để biết ảnh hưởng của một visual cụ thể, có thể tạm tắt interaction giữa visual đó và các visual khác rồi chạy lại cùng kịch bản. Ghi lại thay đổi cấu hình vì kết quả chỉ có giá trị trong đúng cấu hình được thử.

### 8.3. Đếm trong cửa sổ thời gian

Với mỗi thao tác:

- Đếm request hoàn tất trong khoảng từ lúc bắt đầu thao tác đến khi các visual ổn định.
- Loại các request ngoài database hoặc ngoài client đã xác định.
- Ghi riêng request lỗi, timeout hoặc bị hủy; không gộp chúng vào số request thành công nếu báo cáo KPI định nghĩa riêng.
- Nếu có truy vấn nền hoặc phiên khác trong cùng khoảng, đánh dấu ca thử bị nhiễu và chạy lại.

Một tương tác có thể phát nhiều request đồng thời. Không cần giả định thứ tự hoàn tất giống thứ tự visual trên trang.

## 9. Ví dụ bảng ghi kết quả

Giả sử nhóm BI đo trong môi trường thử nghiệm và trace chỉ ghi các request liên quan đến phiên Power BI. Bảng sau là số liệu minh họa để thực hành cách đọc, không phải định mức cho mọi báo cáo:

| Ca | Thao tác | Request nguồn hoàn tất | DirectQuery event | DAX query trong All Queries |
|---|---|---:|---:|---:|
| T0 | Mở trang lần đầu | 8 | 6 | 5 |
| T1 | Chọn HCM | 5 | 4 | 4 |
| T2 | Chọn thêm Hanoi | 5 | 4 | 4 |
| T3 | Chọn tháng 01 | 4 | 3 | 3 |
| T4 | Cross-filter từ biểu đồ | 6 | 5 | 4 |
| T5 | Drill-down | 4 | 3 | 3 |
| T6 | Clear all filters | 5 | 4 | 4 |

Trong ví dụ này, T0 có 5 DAX query nhưng 6 DirectQuery event và 8 request nguồn. Chênh lệch minh họa rằng các lớp đo không có quan hệ một-một: một DAX query có thể tạo nhiều DirectQuery event; một event có thể được connector chuyển thành nhiều RPC/batch hoặc được xử lý qua cơ chế cache/batching. Đây không phải tỷ lệ cố định cho mọi trang.

### 9.1. Tính request tăng thêm do thao tác

Nếu T0 là tải trang ban đầu, không cộng T0 vào request tăng thêm của T1. Ghi riêng:

- **Initial load requests:** request khi tải trang mặc định.
- **Interaction requests:** request phát sinh do một thao tác cụ thể.
- **Total session requests:** tổng request trong cả phiên, bao gồm tải trang và mọi thao tác.

Tách ba số này giúp tránh kết luận sai rằng thao tác chọn slicer tạo ra toàn bộ request của trang.

### 9.2. Đo lặp lại

Mỗi ca nên được chạy nhiều lần trong cùng điều kiện. Báo cáo:

- Số request trung vị hoặc phân bố.
- Tổng duration.
- P50/P95 duration nếu có đủ mẫu.
- CPU time và logical reads.
- Số request lỗi/timeout.

Nếu số request giống nhau nhưng duration tăng mạnh, nút thắt có thể nằm ở hiệu năng truy vấn nguồn hoặc tải đồng thời. Nếu số request tăng, cần tìm visual hoặc thao tác làm phát sinh thêm truy vấn.

## 10. Cache, aggregation và các yếu tố làm thay đổi số đếm

### 10.1. Cache nóng và cache lạnh

Kết quả truy vấn có thể được phục vụ từ cache ở một số lớp:

- Cache của Power BI/semantic model.
- Cache hoặc cơ chế tái sử dụng kết quả ở connector/gateway.
- Cache dữ liệu và execution plan ở database.

Khi cache còn hiệu lực, cùng một thao tác có thể không tạo request nguồn mới hoặc tạo ít request hơn. Vì vậy, cần ghi rõ đang đo cold run hay warm run.

Không xóa cache production chỉ để tạo cold run. Nếu cần đo cache lạnh, thực hiện trên môi trường kiểm thử và phối hợp DBA để biết chính xác cache nào được làm sạch. Làm sạch cache ở một lớp không đồng nghĩa mọi lớp cache đều lạnh.

### 10.2. Aggregation và Dual storage mode

Trong composite model:

- Một truy vấn có thể được trả từ bảng aggregation ở Import mode.
- Một dimension ở Dual có thể hoạt động như Import hoặc DirectQuery tùy truy vấn.
- Truy vấn cần chi tiết không có trong aggregation có thể đi tới fact DirectQuery.

Do đó, không phải mọi tương tác trên trang có bảng DirectQuery đều bắt buộc gửi truy vấn tới nguồn. Kiểm tra storage mode của từng bảng và đường đi thực tế của query.

### 10.3. Parallelism

Nhiều visual có thể gửi truy vấn song song. Tổng thời gian tải trang không nhất thiết bằng tổng duration của tất cả request. Một số request chạy đồng thời, trong khi visual cuối cùng phải chờ request chậm nhất hoặc các bước dựng hiển thị.

Khi báo cáo:

- Đếm tổng request.
- Ghi duration từng request.
- Ghi thời gian từ thao tác đến khi trang ổn định.
- Không cộng duration song song rồi gọi đó là thời gian người dùng phải chờ.

### 10.4. Metadata và request nền

Trace có thể chứa request không phải dữ liệu visual, ví dụ metadata, schema discovery, kiểm tra kết nối, truy vấn phụ trợ hoặc hoạt động của phiên khác. Xác định phạm vi KPI trước:

- Chỉ request truy vấn dữ liệu visual?
- Tất cả request từ Power BI client tới database?
- Chỉ request thành công hay bao gồm lỗi/hủy?

Sau đó dùng application name, session, database, timestamp và SQL text để phân loại. Đừng loại request chỉ vì câu lệnh trông lạ nếu chưa xác định được vai trò của nó.

## 11. Từ số truy vấn đến nguyên nhân hiệu năng

Số truy vấn cao không tự động có nghĩa mô hình kém; một số truy vấn nhỏ, song song có thể nhanh hơn một truy vấn khổng lồ. Cần đọc số lượng cùng độ phức tạp và tài nguyên.

| Dấu hiệu | Nguyên nhân cần kiểm tra |
|---|---|
| Một thao tác làm số request tăng mạnh | Nhiều visual phụ thuộc, slicer tương tác rộng hoặc measure tạo nhiều truy vấn |
| Request ít nhưng duration cao | Join lớn, scan nhiều dòng, thiếu index, biểu thức nguồn tốn CPU |
| Request lặp lại cùng SQL text | Nhiều visual hỏi dữ liệu tương tự hoặc engine không gộp được truy vấn |
| Nhiều request nhỏ chạy song song | Trang có nhiều visual hoặc visual cần nhiều phép tính |
| Slicer mất nhiều thời gian | Danh sách giá trị phụ thuộc nguồn lớn hoặc truy vấn distinct tốn kém |
| Request tăng khi drill-down | Độ hạt chi tiết làm tăng dữ liệu nhóm hoặc số phép tính |
| Kết quả chỉ chậm ở lần đầu | Cache lạnh, khởi tạo kết nối hoặc compile plan |
| Kết quả chậm sau thời gian tải cao | Database concurrency, gateway hoặc giới hạn nguồn |

### 11.1. Các hướng tối ưu cần thử

- Giảm số visual không phục vụ quyết định trên cùng một trang.
- Giảm số trường và độ hạt không cần thiết trong visual.
- Tránh slicer có hàng chục nghìn giá trị nếu không cần thiết.
- Đơn giản hóa measure và giảm phép tính lặp.
- Tạo index phù hợp với cột lọc và join ở nguồn, sau khi DBA đánh giá.
- Dùng aggregation table cho truy vấn tổng hợp phổ biến.
- Xem xét Dual mode cho dimension dùng chung nếu phù hợp mô hình composite.
- Chuyển một số bảng nhỏ, ổn định sang Import nếu yêu cầu dữ liệu cho phép.
- Giảm interaction không cần thiết giữa các visual.

Sau mỗi thay đổi, chạy lại đúng ma trận thử nghiệm cũ để so sánh. Không thay nhiều yếu tố cùng lúc vì sẽ khó xác định nguyên nhân cải thiện.

## 12. Lỗi thường gặp khi đo số truy vấn DirectQuery

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Lấy số visual làm số query | Đếm thiếu hoặc thừa. | Đếm DirectQuery event hoặc request tại nguồn. |
| Dùng Performance Analyzer làm bộ đếm SQL | Nhầm thời gian DAX/visual với số request database. | Dùng Performance Analyzer để định vị; trace nguồn để xác nhận request. |
| Chỉ trace sql_batch_completed | Bỏ sót truy vấn gửi dưới dạng RPC. | Thu thập cả RPC và batch phù hợp với connector. |
| Cộng event starting và completed | Một request có thể bị đếm hai lần. | Đếm một loại event hoàn tất hoặc ghép start/end theo request. |
| Không lọc database/client | Đếm cả ứng dụng khác và tác vụ nền. | Lọc theo database, host, application, session và thời gian. |
| Thao tác nhiều slicer cùng lúc | Không biết hành động nào gây request tăng. | Mỗi ca chỉ thay đổi một yếu tố. |
| Không khôi phục trạng thái ban đầu | Ca sau bị ảnh hưởng bởi filter trước. | Reset slicer và visual trước mỗi lần chạy. |
| Chỉ chạy một lần | Kết quả bị ảnh hưởng bởi cache hoặc tải nhất thời. | Lặp lại và báo cáo phân bố. |
| So sánh cold run với warm run | Kết luận sai về thay đổi hiệu năng. | Tách hai loại lần chạy. |
| Không tính request bị hủy | Đánh giá thấp tải nguồn do người dùng thao tác nhanh. | Ghi riêng completed, canceled và failed. |
| Coi tổng duration là thời gian tải trang | Bỏ qua truy vấn chạy song song. | Ghi wall-clock time và duration từng request. |
| Bật trace quá rộng trên production | Tạo overhead và thu thập dữ liệu nhạy cảm. | Dùng môi trường test, filter hẹp và thời gian ngắn. |

## 13. Bài thực hành có đáp án

Một trang báo cáo DirectQuery có bốn visual:

1. Doanh thu theo tháng.
2. Doanh thu theo chi nhánh.
3. Top 10 sản phẩm.
4. Thẻ tổng doanh thu.

Nhóm BI chạy trace ở SQL Server và thu được số request hoàn tất trong từng ca thử:

| Ca | Hành động | Request nguồn |
|---|---|---:|
| T0 | Mở trang mặc định | 6 |
| T1 | Chọn chi nhánh HCM | 4 |
| T2 | Chọn tháng 01/2025 | 3 |
| T3 | Cross-filter từ biểu đồ chi nhánh | 5 |
| T4 | Clear all filters | 4 |

Các ca được chạy độc lập; số liệu là request phát sinh trong khoảng thao tác, không cộng dồn các ca.

### Yêu cầu

1. Tải trang ban đầu tạo bao nhiêu request nguồn?
2. Thao tác chọn HCM tạo thêm bao nhiêu request?
3. Tổng request của một phiên thực hiện T0 rồi T1 là bao nhiêu, nếu không có request nền khác?
4. Vì sao T1 có thể tạo 4 request dù chỉ có một lần nhấp slicer?
5. Công cụ nào giúp xác định visual nào chậm?
6. Công cụ nào giúp quan sát DirectQuery event do semantic model phát ra?
7. Công cụ nào xác nhận số RPC/batch thực tế database nhận?
8. Nếu Performance Analyzer hiển thị một DAX query nhưng trace database có ba RPC, có nhất thiết là sai lệch không?
9. Nêu ba điều kiện phải giữ giống nhau khi so sánh hai lần đo.

### Đáp án tự đối chiếu

**1. T0:** 6 request nguồn.

**2. T1:** 4 request nguồn phát sinh trong thao tác chọn HCM.

**3. Tổng phiên T0 rồi T1:** 6 + 4 = **10 request**, giả định không có cache hit làm thay đổi số đếm và không có request nền.

**4. Một lần nhấp tạo nhiều request:** Bộ lọc HCM làm nhiều visual phụ thuộc phải tính lại; một visual cũng có thể phát nhiều truy vấn nguồn.

**5. Visual chậm:** Performance Analyzer.

**6. DAX query phát sinh từ thao tác report:** DAX Studio All Queries; phân tích một query cụ thể bằng Server Timings.

**7. Request thực tế ở SQL Server:** Extended Events hoặc SQL Server Profiler với event RPC/batch phù hợp.

**8. Một DAX query nhưng ba RPC:** Không nhất thiết sai. Một DAX query có thể được engine chuyển thành nhiều truy vấn nguồn; cần đối chiếu DirectQuery event, SQL text, session và thời điểm.

**9. Điều kiện so sánh:** Cùng trạng thái filter, cùng phiên bản model/report và nguồn, cùng trạng thái cache hoặc loại lần chạy; đồng thời phải cô lập session và cùng phạm vi thời gian đo.

## 14. Checklist đo và báo cáo số truy vấn nguồn

- [ ] Xác định bảng nào dùng DirectQuery, Import hoặc Dual.
- [ ] Chốt định nghĩa đang đếm: DAX query, DirectQuery event, RPC/batch hay statement.
- [ ] Ghi phiên bản Power BI, connector, nguồn và cấu hình gateway.
- [ ] Xác định visual và thao tác trong từng ca thử.
- [ ] Cô lập phiên người dùng và hạn chế tác vụ nền.
- [ ] Bật Performance Analyzer để tìm visual và DAX query liên quan.
- [ ] Dùng DAX Studio All Queries để bắt DAX query do tương tác report tạo ra.
- [ ] Dùng Server Timings để phân tích một DAX query đã chọn.
- [ ] Dùng database trace để xác nhận request thực tế ở nguồn.
- [ ] Thu thập timestamp, database, application, session và SQL text phù hợp.
- [ ] Chỉ đếm event hoàn tất hoặc quy tắc request đã thống nhất; không đếm trùng start/end.
- [ ] Tách request thành công, lỗi, timeout và bị hủy.
- [ ] Mỗi ca chỉ thay đổi một thao tác và reset về trạng thái ban đầu.
- [ ] Phân biệt cold run và warm run.
- [ ] Lặp lại phép đo và báo cáo số request cùng duration, CPU và logical reads.
- [ ] Đánh giá ảnh hưởng của cache, aggregation, parallelism và metadata query.
- [ ] Lưu trace, kịch bản, thời điểm và cấu hình để có thể lặp lại.
- [ ] Chạy lại cùng kịch bản sau mỗi tối ưu để xác nhận kết quả.

**Kết luận:** Đo số truy vấn nguồn trong DirectQuery cần kết hợp quan sát ở cấp visual, semantic model và database. Performance Analyzer chỉ ra visual và pha xử lý chậm; DAX Studio giúp thấy các sự kiện DirectQuery; database trace xác nhận request mà nguồn thực sự nhận. Một lần tương tác có thể tạo nhiều request, vì vậy hãy thử từng thao tác trong điều kiện kiểm soát, tách cache và request nền, rồi đọc số lượng cùng duration và tài nguyên nguồn trước khi quyết định tối ưu.
