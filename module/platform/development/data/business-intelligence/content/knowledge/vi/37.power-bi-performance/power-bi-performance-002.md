# Dùng Performance Analyzer để tách thời gian truy vấn và hiển thị

## Mục tiêu bài học

Một trang báo cáo Power BI có thể mất nhiều giây để hiển thị. Người thiết kế thường nhận xét chung rằng “báo cáo chậm”, nhưng nguyên nhân có thể nằm ở nhiều lớp khác nhau: measure DAX, truy vấn DirectQuery, visual phải vẽ quá nhiều điểm dữ liệu, hoặc các thao tác khác trong quá trình tải trang.

Performance Analyzer trong Power BI Desktop giúp ghi nhận thời gian xử lý theo từng visual và chia quá trình đó thành các thành phần để điều tra. Công cụ này giúp xác định visual nào đang tốn thời gian và phần công việc nào chiếm tỷ trọng lớn. Từ đó, người phát triển có thể chọn đúng hướng kiểm tra tiếp theo.

Bài học này hướng dẫn **dùng Performance Analyzer để tách thời gian truy vấn và hiển thị**: chuẩn bị phép đo, ghi lại tương tác, đọc các thành phần thời gian, sao chép truy vấn DAX, so sánh các lần chạy và xác nhận hiệu quả sau tối ưu.

Sau bài học, bạn có thể:

- Mở Performance Analyzer và bắt đầu ghi nhận hiệu năng trong Power BI Desktop.
- Đo thời gian tải visual và thời gian phản hồi sau thao tác lọc.
- Phân biệt DAX query, Direct query, Visual display và Other.
- Nhận diện visual chậm nhất và thành phần thời gian chi phối.
- Sao chép truy vấn DAX do visual tạo ra để kiểm tra sâu hơn.
- Thiết kế phép đo trước/sau có cùng trạng thái filter và môi trường.
- Phân biệt nút thắt ở DAX/model, nguồn DirectQuery, gateway/mạng và hiển thị visual.
- Tránh kết luận sai từ một lần chạy hoặc cộng thời gian các visual một cách máy móc.
- Dùng kết quả để ưu tiên tối ưu và kiểm chứng lại bằng cùng kịch bản.
- Biết giới hạn của Performance Analyzer và khi nào cần công cụ chuyên sâu hơn.

Bài thuộc chương **Hiệu năng Power BI** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Một trang báo cáo Sales Overview có biểu đồ doanh số theo tháng, doanh số theo sản phẩm, bảng chi tiết theo khu vực, KPI cards và slicer thời gian. Các thời gian trong bảng minh họa là số giả lập để học cách đọc Performance Analyzer, không phải kết quả đo trên một hệ thống thật.

## 1. Performance Analyzer dùng để làm gì?

### 1.1. Tách vấn đề “báo cáo chậm” thành các phần có thể điều tra

Một visual Power BI thường trải qua nhiều công việc:

1. Nhận filter context từ trang báo cáo và các tương tác.
2. Tạo và thực thi truy vấn DAX để lấy dữ liệu.
3. Nếu nguồn là DirectQuery, gửi truy vấn đến nguồn dữ liệu.
4. Nhận kết quả và chuẩn bị dữ liệu cho visual.
5. Vẽ biểu đồ, nhãn, trục, chú giải và các thành phần hiển thị khác.

Performance Analyzer ghi lại thời gian của từng visual và cung cấp các thành phần thời gian để người phát triển biết nên điều tra phần nào trước.

### 1.2. Performance Analyzer không tự sửa báo cáo

Công cụ này giúp đo và quan sát. Nó không tự động:

- Viết lại measure DAX.
- Tạo index trên SQL Server.
- Tối ưu mô hình dữ liệu.
- Rút gọn số điểm dữ liệu của biểu đồ.
- Sửa cấu hình gateway.
- Tăng tài nguyên capacity.

Người phát triển cần đọc kết quả, đưa ra giả thuyết, thay đổi một yếu tố có kiểm soát rồi đo lại.

### 1.3. Phạm vi sử dụng

Performance Analyzer được dùng phổ biến trong Power BI Desktop để phân tích visual trên trang đang mở. Có thể ghi nhận lần tải visual, thao tác slicer, chọn điểm dữ liệu hoặc tương tác khác.

Kết quả trong Desktop phản ánh môi trường đo tại thời điểm đó. Hiệu năng trên Power BI Service có thể khác do capacity, tải đồng thời, gateway, mạng, trình duyệt và vị trí nguồn dữ liệu.

## 2. Hiểu các thành phần thời gian

Performance Analyzer hiển thị thời gian theo visual. Các tên và cách trình bày có thể thay đổi đôi chút theo phiên bản Power BI Desktop, nhưng những thành phần thường gặp gồm:

| Thành phần | Ý nghĩa khái quát | Hướng điều tra ban đầu |
|---|---|---|
| DAX query | Thời gian chạy truy vấn DAX do visual gửi | Measure, filter context, mô hình, Formula/Storage Engine |
| Direct query | Thời gian xử lý phần truy vấn trực tiếp đến nguồn DirectQuery | SQL, nguồn dữ liệu, gateway, mạng, query folding |
| Visual display | Thời gian visual dựng và hiển thị kết quả | Số điểm dữ liệu, độ phức tạp visual, nhãn, trục, custom visual |
| Other | Thời gian cho các hoạt động khác trong quá trình xử lý visual | Điều phối, chờ tác vụ khác hoặc công việc không nằm trong các mục trên |

### 2.1. DAX query

DAX query là thời gian Power BI thực thi truy vấn DAX được tạo cho visual. Nếu phần này cao, cần kiểm tra:

- Measure có nhiều phép tính lồng nhau hay không.
- Filter context có tạo tập dữ liệu lớn không.
- Quan hệ giữa dimension và fact có đúng không.
- Cardinality và kích thước mô hình có quá lớn không.
- Có iterator hoặc phép tính theo từng dòng trên tập dữ liệu lớn không.
- Visual có yêu cầu nhiều nhóm hoặc nhiều cột không.

Thời gian DAX query không tự cho biết chính xác phần Formula Engine hay Storage Engine nào đang chậm. Khi cần phân tích sâu, dùng DAX Studio hoặc công cụ phù hợp để xem Server Timings và Query Plan.

### 2.2. Direct query

Direct query là thời gian liên quan đến truy vấn trực tiếp nguồn dữ liệu trong kịch bản DirectQuery. Nguồn có thể là SQL Server hoặc hệ thống khác được connector hỗ trợ.

Nếu phần này cao, xem xét:

- Câu SQL được sinh ra có hiệu quả không.
- Index và execution plan của nguồn.
- Query folding.
- Tải đồng thời trên database.
- Độ trễ mạng giữa gateway và nguồn.
- Gateway có đủ tài nguyên không.
- Truy vấn có đọc quá nhiều dòng hoặc cột không.

Với mô hình Import thuần túy, Direct query thường không phải phần chi phối vì visual đọc dữ liệu từ semantic model đã nạp. Tuy nhiên, báo cáo có thể kết hợp nhiều loại nguồn hoặc chế độ lưu trữ; hãy đọc kết quả thực tế thay vì giả định mọi visual đều giống nhau.

### 2.3. Visual display

Visual display là thời gian dựng và hiển thị kết quả trong visual. Một visual có thể có truy vấn nhanh nhưng hiển thị chậm vì:

- Có quá nhiều category hoặc data points.
- Có nhiều nhãn dữ liệu, tooltip hoặc đường tham chiếu.
- Có nhiều series và legend.
- Dùng custom visual nặng.
- Có nhiều lớp định dạng hoặc tương tác.
- Bảng hiển thị quá nhiều dòng/cột.

Nếu Visual display cao, tối ưu DAX có thể không tạo ra cải thiện đáng kể. Hãy thử giảm số điểm dữ liệu, dùng Top N có chủ đích, tổng hợp theo tháng thay vì từng giao dịch hoặc thay visual phức tạp bằng dạng đơn giản hơn.

### 2.4. Other

Other là phần thời gian còn lại được Performance Analyzer phân loại ngoài các nhóm chính. Không nên mặc định đây là “thời gian mạng” hoặc “thời gian gateway”. Nó có thể bao gồm các hoạt động điều phối hoặc chờ khác trong quá trình visual được xử lý.

Nếu Other lớn, hãy:

- Lặp lại phép đo trong cùng điều kiện.
- Xem có visual khác đang tải hoặc tương tác cùng lúc không.
- Kiểm tra custom visual và các thao tác trên trang.
- So sánh khi giảm số visual trên trang.
- Dùng công cụ bổ sung nếu cần tách nguyên nhân sâu hơn.

### 2.5. Đọc tổng thời gian đúng cách

Mỗi visual có tổng thời gian và các thành phần tương ứng trong lần ghi nhận. Dùng breakdown để xác định phần chi phối của chính visual đó.

Không cộng tất cả thời gian của mọi visual rồi coi đó là thời gian người dùng phải chờ. Nhiều visual có thể được xử lý đồng thời hoặc chồng lấn; thời gian của từng visual không nhất thiết cộng tuyến tính thành thời gian tải toàn trang.

## 3. Chuẩn bị trước khi đo

### 3.1. Chọn trang và kịch bản cần kiểm tra

Không bắt đầu bằng việc đo toàn bộ báo cáo mà chưa xác định câu hỏi. Chọn một trang có vấn đề cụ thể, ví dụ:

- Trang Sales Overview tải lâu khi mở.
- Bảng chi tiết phản hồi chậm sau khi chọn khu vực.
- Biểu đồ theo ngày chậm khi chọn khoảng thời gian dài.
- Một visual DirectQuery phản hồi chậm hơn các visual khác.

Ghi rõ thao tác tạo ra vấn đề: mở trang, chọn slicer, cross-highlight hay drill-down.

### 3.2. Chuẩn bị trạng thái filter có thể lặp lại

Ghi lại:

- Trang báo cáo.
- Giá trị slicer.
- Filter cấp visual, page và report.
- Trạng thái drill-down.
- Các lựa chọn cross-highlight.
- Thời gian dữ liệu và trạng thái refresh.
- Visual đang được chọn nếu có.

Nếu lần đo trước dùng toàn bộ năm còn lần đo sau chỉ dùng một tháng, hai kết quả không thể so sánh trực tiếp.

### 3.3. Chuẩn bị môi trường

Cố gắng giữ các điều kiện sau giống nhau:

- Cùng máy tính và phiên bản Power BI Desktop.
- Cùng file PBIX và semantic model.
- Cùng trạng thái dữ liệu.
- Cùng kết nối mạng.
- Cùng nguồn dữ liệu và gateway.
- Không chạy tác vụ nặng không liên quan trên máy trong một lần đo.
- Ghi chú nếu nguồn hoặc máy chủ đang có tải bất thường.

Nếu đo DirectQuery, tải database và mạng tại thời điểm đo có thể ảnh hưởng đáng kể đến kết quả.

### 3.4. Tạo baseline

Trước khi sửa báo cáo, ghi lại kết quả ban đầu. Baseline nên có:

| Trường cần lưu | Ví dụ |
|---|---|
| Report/page | Sales Overview |
| Scenario | Mở trang với năm 2026 |
| Visual | Sales by Product |
| DAX query | 1.250 ms |
| Direct query | 0 ms |
| Visual display | 180 ms |
| Other | 35 ms |
| Total visual time | 1.465 ms |
| Desktop version | Phiên bản đang sử dụng |
| Ghi chú | Lần chạy đầu sau khi mở file |

Các số ở ví dụ chỉ minh họa cách ghi chép.

## 4. Mở Performance Analyzer trong Power BI Desktop

### 4.1. Mở pane

Trong Power BI Desktop:

1. Mở file PBIX cần phân tích.
2. Chuyển đến trang báo cáo có visual cần kiểm tra.
3. Mở tab View.
4. Chọn Performance Analyzer.
5. Pane Performance Analyzer xuất hiện trong giao diện.

Vị trí menu có thể thay đổi theo phiên bản Desktop, nhưng Performance Analyzer thường nằm trong nhóm công cụ của tab View.

### 4.2. Nhận biết các điều khiển

Pane thường có các thao tác:

- Start recording: bắt đầu ghi nhận.
- Stop: dừng ghi nhận.
- Refresh visuals: yêu cầu làm mới các visual trên trang.
- Clear: xóa các kết quả đã ghi trong pane.
- Export: xuất kết quả ghi nhận nếu phiên bản hỗ trợ.
- Copy query: sao chép truy vấn DAX của visual.

Tên nút có thể thay đổi nhẹ theo phiên bản.

### 4.3. Bắt đầu một phiên đo sạch

1. Chọn đúng trang.
2. Đặt slicer và filter theo kịch bản.
3. Mở Performance Analyzer.
4. Clear kết quả cũ.
5. Chọn Start recording.
6. Chọn Refresh visuals để ghi nhận lần tải lại các visual.
7. Chờ các visual hoàn tất.
8. Stop recording khi đã ghi đủ thao tác.

Đừng thay đổi slicer giữa chừng nếu mục tiêu là đo lần tải ban đầu. Nếu cần đo thao tác slicer, hãy tạo một kịch bản riêng và ghi rõ lựa chọn trước/sau.

## 5. Đo thời gian tải trang và tương tác

### 5.1. Đo lần tải visual

Dùng Refresh visuals để ghi nhận các visual trên trang. Mỗi visual sẽ có một mục kết quả riêng, có thể mở rộng để xem các thành phần thời gian.

Ghi nhận:

- Visual nào có tổng thời gian cao nhất.
- DAX query có chiếm phần lớn không.
- Direct query có xuất hiện và kéo dài không.
- Visual display có lớn không.
- Other có bất thường không.

### 5.2. Đo tương tác slicer

Ví dụ:

1. Bắt đầu recording.
2. Chọn năm 2026 trong slicer.
3. Chờ các visual cập nhật.
4. Chọn Region = South.
5. Chờ cập nhật.
6. Chọn lại All.
7. Dừng recording.

Các mục ghi nhận giúp xác định visual nào phản hồi chậm sau từng thao tác. Ghi chú thao tác tương ứng với từng nhóm kết quả để tránh nhầm thời gian tải trang với thời gian tương tác.

### 5.3. Đo cross-highlight và drill-down

Thử các hành động người dùng thực tế:

- Chọn một cột trong biểu đồ.
- Chọn một hàng trong matrix.
- Drill down từ Year xuống Quarter hoặc Month.
- Mở tooltip nếu tooltip tạo truy vấn bổ sung.
- Dùng nút bookmark hoặc page navigation nếu có.

Mỗi thao tác có thể tạo truy vấn mới cho một hoặc nhiều visual. Đo riêng từng kịch bản nếu cần xác định chính xác nguồn gây chậm.

### 5.4. Đừng ghi quá nhiều thao tác trong một lần

Một phiên ghi quá dài làm khó xác định thao tác nào tạo ra kết quả nào. Nên chia thành các kịch bản ngắn:

- Kịch bản A: tải trang.
- Kịch bản B: thay đổi slicer thời gian.
- Kịch bản C: lọc khu vực.
- Kịch bản D: drill-down biểu đồ.

## 6. Đọc kết quả trong pane

### 6.1. Sắp xếp visual theo thời gian

Sau khi ghi, xem danh sách visual và tìm các mục có thời gian lớn. Tập trung vào visual chiếm thời gian cao hoặc thường xuyên được người dùng tương tác.

Một visual chậm nhất không phải lúc nào cũng là ưu tiên duy nhất. Hãy cân nhắc tần suất sử dụng, số người bị ảnh hưởng và vai trò của visual trong quyết định kinh doanh.

### 6.2. Mở rộng từng visual

Chọn mũi tên mở rộng của visual để xem breakdown. Ghi lại các thành phần:

- DAX query.
- Direct query.
- Visual display.
- Other.

Nếu có nhiều dòng DAX query hoặc Direct query trong một lần xử lý, đọc từng mục và xem tổng thời gian của visual. Không bỏ qua những visual khác có tổng thời gian thấp hơn nhưng xuất hiện trên mọi thao tác.

### 6.3. Ví dụ bảng kết quả giả lập

Giả sử ghi nhận trang Sales Overview có kết quả:

| Visual | DAX query | Direct query | Visual display | Other | Tổng |
|---|---:|---:|---:|---:|---:|
| Sales by Month | 220 ms | 0 ms | 95 ms | 20 ms | 335 ms |
| Sales by Product | 1.180 ms | 0 ms | 170 ms | 25 ms | 1.375 ms |
| Sales Detail Matrix | 850 ms | 0 ms | 620 ms | 30 ms | 1.500 ms |
| Sales KPI Cards | 90 ms | 0 ms | 35 ms | 10 ms | 135 ms |

Các số liệu trên chỉ để minh họa cách diễn giải.

Nhận xét:

- Sales Detail Matrix có tổng cao nhất; cả DAX query và Visual display đều đáng chú ý.
- Sales by Product có DAX query cao; cần kiểm tra measure, model và lượng nhóm.
- Sales KPI Cards có thời gian thấp; chưa phải ưu tiên.
- Vì đây là ví dụ Import, Direct query bằng 0 là phù hợp với giả định dữ liệu đã được nạp vào semantic model.

### 6.4. Tỷ trọng thành phần giúp định hướng, không thay thế điều tra

Nếu DAX query chiếm phần lớn thời gian, ưu tiên kiểm tra DAX/model. Nếu Visual display chiếm phần lớn, ưu tiên giảm độ phức tạp hiển thị. Nếu Direct query chiếm phần lớn, cần kiểm tra nguồn và kết nối.

Không áp một ngưỡng phần trăm cứng cho mọi báo cáo. Một visual có DAX query 500 ms có thể chấp nhận được trong báo cáo phức tạp, nhưng một visual KPI đơn giản có cùng thời gian có thể cần điều tra.

## 7. Sao chép truy vấn DAX của visual

### 7.1. Copy query

Trong kết quả Performance Analyzer:

1. Mở rộng visual cần kiểm tra.
2. Tìm mục DAX query.
3. Chọn Copy query.
4. Dán truy vấn vào trình soạn thảo phù hợp, chẳng hạn DAX Studio hoặc công cụ truy vấn DAX được hỗ trợ.
5. Giữ nguyên filter context và các biến truy vấn để tái hiện phép đo.

Truy vấn được sao chép phản ánh truy vấn do visual tạo ra trong lần ghi nhận. Nó có thể chứa các biểu thức và filter phức tạp do visual, slicer hoặc hierarchy tạo ra.

### 7.2. Không nhầm truy vấn được sao chép với measure gốc

DAX query trong Performance Analyzer thường là truy vấn mà visual gửi để lấy dữ liệu. Nó có thể chứa SUMMARIZECOLUMNS, TREATAS, TOPN hoặc các biểu thức truy vấn khác.

Measure gốc vẫn nằm trong model. Query được sao chép là cách gọi measure trong một ngữ cảnh cụ thể, không phải mã định nghĩa measure cần thay thế.

### 7.3. Dùng DAX Studio để phân tích sâu hơn

Khi cần điều tra DAX query:

- Chạy query trong cùng model và trạng thái dữ liệu.
- Dùng Server Timings để quan sát thời gian Formula Engine và Storage Engine.
- Xem Query Plan nếu cần xác định phần xử lý tốn kém.
- So sánh số lần Storage Engine request và lượng dữ liệu được quét.
- Kiểm tra cache effects giữa lần chạy đầu và các lần chạy sau.

DAX Studio cung cấp thông tin sâu hơn Performance Analyzer. Cần giữ cùng query và điều kiện lọc để kết quả có thể so sánh.

### 7.4. Kiểm tra query có tái hiện được không

Nếu query chạy trong DAX Studio nhanh hơn hoặc chậm hơn đáng kể, kiểm tra:

- Model và dữ liệu có giống nhau không.
- Cache đang ở trạng thái nào.
- Có thay đổi slicer/filter không.
- Desktop và DAX Studio có cùng phiên bản model không.
- Có khác biệt về máy, tải CPU hoặc kết nối không.

Không kết luận chỉ dựa vào một lần chạy query ở công cụ khác.

## 8. Xuất và lưu kết quả đo

### 8.1. Export kết quả

Nếu phiên bản Power BI Desktop có nút Export trong Performance Analyzer, xuất kết quả ghi nhận để lưu lại và so sánh. Kết quả thường được lưu dưới dạng dữ liệu JSON.

Tên và vị trí file do người dùng chọn. Đặt tên theo báo cáo, trang, kịch bản và thời điểm, ví dụ:

- SalesOverview_Baseline_PageLoad.json
- SalesOverview_After_DAX_Change_PageLoad.json
- SalesOverview_Slicer_Region.json

Không ghi dữ liệu nhạy cảm hoặc truy vấn chứa thông tin không được phép chia sẻ vào kho công khai.

### 8.2. Lập bảng theo dõi trước/sau

| Kịch bản | Visual | Trước tối ưu | Sau tối ưu | Thay đổi |
|---|---|---:|---:|---:|
| Page load | Sales by Product | 1.375 ms | 520 ms | -62,2% |
| Page load | Sales Detail Matrix | 1.500 ms | 980 ms | -34,7% |
| Region slicer | Sales by Product | 1.100 ms | 480 ms | -56,4% |

Các giá trị là ví dụ giả lập. Phần trăm cải thiện được tính:

\[
Improvement\% = \frac{Before - After}{Before} \times 100\%
\]

Chỉ so sánh nếu kịch bản, filter, dữ liệu và môi trường tương đương.

### 8.3. Lưu cả bối cảnh đo

Kết quả thời gian không đủ nếu thiếu bối cảnh. Nên lưu:

- File/report version.
- Ngày giờ đo.
- Desktop version.
- Tên trang.
- Kịch bản và filter.
- Import/DirectQuery/Composite mode.
- Máy đo và môi trường nguồn.
- Kết quả Performance Analyzer.
- Thay đổi đã thực hiện.
- Kết quả kiểm tra tính đúng của dữ liệu.

## 9. Chẩn đoán khi DAX query chiếm phần lớn thời gian

### 9.1. Kiểm tra measure

Xem measure có:

- Nhiều phép tính lặp lại không cần thiết.
- Iterator trên bảng fact rất lớn.
- FILTER trên toàn bộ fact khi có thể lọc dimension.
- Hàm chuyển đổi context lặp lại.
- Các phép tính lồng nhau khó kiểm soát.
- Logic có thể đơn giản hóa bằng measure nền.

Không phải cứ dùng SUMX hoặc CALCULATE là chậm. Cần đo query thực tế và xem kế hoạch thực thi trước khi viết lại.

### 9.2. Kiểm tra mô hình dữ liệu

- Ưu tiên star schema rõ ràng.
- Dùng khóa dimension ổn định.
- Giảm cột không sử dụng.
- Giảm cardinality khi có thể mà không làm mất ý nghĩa nghiệp vụ.
- Tránh quan hệ many-to-many không cần thiết.
- Kiểm tra hướng lọc và đường truyền filter.
- Tránh lặp mô tả dài trong fact nếu có thể chuyển sang dimension.

### 9.3. Kiểm tra lượng dữ liệu visual yêu cầu

Một biểu đồ có hàng nghìn sản phẩm hoặc hàng trăm nghìn ngày có thể yêu cầu quá nhiều nhóm. Cân nhắc:

- Tổng hợp theo tháng hoặc quý.
- Top N có giải thích.
- Drill-through sang trang chi tiết.
- Slicer để giới hạn phạm vi.
- Dùng matrix chi tiết khi người dùng chủ động mở rộng.
- Loại bỏ trường không cần khỏi visual.

### 9.4. Dùng DAX Studio khi cần

Performance Analyzer cho biết visual nào và DAX query nào tốn thời gian. DAX Studio giúp đi sâu hơn vào engine:

- Server Timings.
- Formula Engine vs Storage Engine.
- Query Plan.
- Cache behavior.

Không cố đoán phần engine chỉ từ tổng DAX query trong Performance Analyzer.

## 10. Chẩn đoán khi Direct query chiếm phần lớn thời gian

### 10.1. Kiểm tra truy vấn nguồn

Với SQL Server:

- Lấy câu SQL thực tế nếu công cụ/connector cho phép.
- Kiểm tra execution plan.
- Kiểm tra index và statistics.
- Tránh quét toàn bảng không cần thiết.
- Chỉ lấy cột và dòng cần thiết.
- Kiểm tra view, join và filter.
- Kiểm tra query folding trong Power Query.

### 10.2. Kiểm tra gateway và mạng

- Gateway có online và đủ tài nguyên không?
- Nguồn SQL có phản hồi chậm không?
- Mạng giữa gateway và database có độ trễ cao không?
- Có nhiều refresh hoặc DirectQuery đồng thời không?
- Có timeout ở nguồn, gateway hoặc connector không?

Nếu nguồn đặt tại chỗ, thời gian Direct query có thể bao gồm ảnh hưởng của đường kết nối qua gateway. Dùng log và công cụ phía nguồn để xác định lớp gây chậm.

### 10.3. Kiểm tra workload nguồn

Một truy vấn có thể nhanh khi chạy một mình nhưng chậm khi database đang chịu tải. So sánh:

- Giờ thấp điểm và giờ cao điểm.
- Số phiên đồng thời.
- CPU, memory và I/O database.
- Lock hoặc blocking.
- Query plan thay đổi.
- Lịch refresh có trùng thời gian sử dụng báo cáo không.

Không tăng timeout để che một truy vấn kém hiệu quả nếu nguyên nhân là scan lớn hoặc blocking.

## 11. Chẩn đoán khi Visual display chiếm phần lớn thời gian

### 11.1. Giảm số điểm dữ liệu

Một visual có hàng chục nghìn điểm có thể mất thời gian dựng và tương tác. Có thể:

- Dùng aggregation theo tháng thay vì ngày.
- Giới hạn số category có ý nghĩa.
- Dùng Top N với tiêu chí rõ.
- Chuyển chi tiết sang drill-through.
- Tránh hiển thị mọi giao dịch trong một matrix lớn.

### 11.2. Đơn giản hóa visual

Kiểm tra:

- Số series và legend.
- Data labels trên mọi điểm.
- Conditional formatting phức tạp.
- Tooltip page nặng.
- Custom visual bên ngoài.
- Nhiều đường tham chiếu hoặc error bars.
- Nhiều visual chồng lớp trên cùng trang.

Tắt từng thành phần để đo tác động, không xóa hàng loạt mà chưa biết thành phần nào gây chậm.

### 11.3. Giảm số visual trên trang

Nhiều visual cùng tải có thể tạo tải tổng và làm trang khó sử dụng. Cân nhắc:

- Chia trang theo câu hỏi kinh doanh.
- Dùng bookmark hoặc navigation cho nhóm nội dung.
- Đưa chi tiết sang trang drill-through.
- Tránh lặp cùng một thông tin ở nhiều visual.
- Giữ visual quan trọng ở trang đầu.

## 12. Chẩn đoán khi Other cao

Other không phải nhãn nguyên nhân cụ thể. Khi phần này lớn:

1. Lặp lại cùng kịch bản nhiều lần.
2. So sánh lần đầu và lần chạy tiếp theo.
3. Ghi lại số visual đang cùng tải.
4. Thử trang với ít visual hơn.
5. Tắt tạm custom visual hoặc tooltip page để so sánh.
6. Kiểm tra tương tác chéo và trạng thái visual.
7. Nếu vẫn chưa rõ, thu thập log hoặc dùng công cụ chuyên sâu phù hợp.

Không kết luận gateway hoặc DAX là nguyên nhân chỉ vì Other lớn. Cần bằng chứng từ nguồn, gateway logs, engine timings hoặc phép đo lặp lại.

## 13. Phân biệt cold cache và warm cache

### 13.1. Lần chạy đầu và lần chạy sau

Lần chạy đầu có thể chịu ảnh hưởng của việc nạp dữ liệu vào cache, khởi tạo visual hoặc thiết lập kết nối. Những lần chạy sau có thể nhanh hơn vì một phần kết quả đã được cache.

Điều này không có nghĩa người dùng mới nào cũng nhận được thời gian như lần chạy nhanh nhất.

### 13.2. Cách đo công bằng

Khi so sánh trước/sau:

- Ghi riêng lần chạy đầu.
- Ghi một số lần chạy tiếp theo.
- So sánh cùng loại cache state nếu có thể.
- Không chỉ chọn lần nhanh nhất.
- Báo cáo median hoặc khoảng thời gian nếu có nhiều lần đo.
- Ghi chú nếu đã refresh cache hoặc khởi động lại Desktop.

Không dùng thao tác xóa cache hoặc thay đổi cấu hình không kiểm soát giữa hai lần đo. Nếu cần cold-cache test, hãy xác định rõ cách thực hiện và áp dụng giống nhau cho baseline lẫn lần sau.

### 13.3. Lấy mẫu nhiều lần

Ví dụ thời gian của cùng một visual qua năm lần chạy:

| Lần | Thời gian |
|---|---:|
| 1 | 1.450 ms |
| 2 | 720 ms |
| 3 | 690 ms |
| 4 | 710 ms |
| 5 | 700 ms |

Lần đầu khác biệt rõ. Median của năm lần là 710 ms. Khi báo cáo kết quả, ghi cả lần đầu và median để không che mất khác biệt cold/warm cache.

## 14. Tối ưu theo thứ tự có bằng chứng

Một quy trình hữu ích:

1. Chọn visual chậm và kịch bản tái hiện.
2. Ghi baseline bằng Performance Analyzer.
3. Xác định thành phần thời gian chi phối.
4. Tạo giả thuyết nguyên nhân.
5. Chọn một thay đổi nhỏ có thể kiểm chứng.
6. Đo lại cùng kịch bản.
7. Kiểm tra kết quả nghiệp vụ không đổi.
8. Ghi lại cải thiện và tác động phụ.
9. Tiếp tục với nút thắt tiếp theo.

Ví dụ:

| Quan sát | Giả thuyết | Thử nghiệm |
|---|---|---|
| DAX query cao | Measure lặp phép tính trên fact lớn | Tách measure nền, kiểm tra model và query plan |
| Direct query cao | Truy vấn nguồn quét nhiều dòng | Kiểm tra SQL plan, index và folding |
| Visual display cao | Matrix hiển thị quá nhiều dòng | Giới hạn cấp tổng hợp, drill-through chi tiết |
| Other cao | Nhiều hoạt động visual đồng thời | Đo lại với ít visual và tương tác đơn giản |

Không thực hiện nhiều thay đổi cùng lúc nếu mục tiêu là xác định nguyên nhân. Nếu thay measure, model và visual trong một lần, sẽ khó biết thay đổi nào tạo ra cải thiện.

## 15. Giới hạn của Performance Analyzer

Performance Analyzer rất hữu ích nhưng không phải công cụ đo mọi lớp hệ thống.

Nó không thay thế:

- DAX Studio cho phân tích sâu truy vấn DAX.
- SQL Profiler, Query Store hoặc execution plan cho điều tra SQL Server.
- Gateway logs và công cụ giám sát máy chủ cho gateway.
- Capacity Metrics app hoặc công cụ quản trị capacity cho tải Power BI Service/Fabric.
- Browser developer tools cho vấn đề tải giao diện web.
- Kiểm thử tải đồng thời cho kịch bản nhiều người dùng.

Một phép đo Desktop không đại diện đầy đủ cho trải nghiệm của tất cả người dùng trong Service. Khi báo cáo chạy trên shared capacity hoặc dedicated capacity, tải nền và giới hạn capacity có thể ảnh hưởng kết quả.

## 16. Quy trình đo và nghiệm thu hiệu năng

### 16.1. Checklist trước khi đo

- [ ] Chọn trang và visual cần phân tích.
- [ ] Ghi lại slicer, filter và drill state.
- [ ] Xác nhận dữ liệu đã refresh.
- [ ] Ghi phiên bản Desktop.
- [ ] Xác nhận nguồn Import, DirectQuery hay Composite.
- [ ] Đóng tác vụ không liên quan nếu có thể.
- [ ] Xác định số lần chạy và cách xử lý cache.

### 16.2. Checklist khi ghi nhận

- [ ] Clear kết quả cũ.
- [ ] Start recording.
- [ ] Refresh visuals hoặc thực hiện đúng thao tác cần đo.
- [ ] Chờ visual hoàn tất.
- [ ] Mở rộng visual chậm.
- [ ] Ghi DAX query, Direct query, Visual display và Other.
- [ ] Copy query nếu cần điều tra sâu.
- [ ] Export kết quả nếu phiên bản hỗ trợ.
- [ ] Stop recording.

### 16.3. Checklist sau tối ưu

- [ ] Dùng lại cùng kịch bản và filter.
- [ ] Đo nhiều lần.
- [ ] So sánh cùng trạng thái cache.
- [ ] Kiểm tra visual không bị mất dữ liệu.
- [ ] Đối chiếu tổng KPI và số dòng.
- [ ] Kiểm tra tương tác slicer/drill-through.
- [ ] Ghi cải thiện theo từng visual.
- [ ] Xác nhận không tạo lỗi ở visual khác.

## 17. Bài tập thực hành

Dùng tình huống Sales Overview với các visual:

- Sales by Month.
- Sales by Product.
- Sales Detail Matrix.
- Sales KPI Cards.

Kết quả giả lập ban đầu:

| Visual | DAX query | Direct query | Visual display | Other |
|---|---:|---:|---:|---:|
| Sales by Month | 220 ms | 0 ms | 95 ms | 20 ms |
| Sales by Product | 1.180 ms | 0 ms | 170 ms | 25 ms |
| Sales Detail Matrix | 850 ms | 0 ms | 620 ms | 30 ms |
| Sales KPI Cards | 90 ms | 0 ms | 35 ms | 10 ms |

### Bài 1 — Đọc breakdown

1. Visual nào có tổng thời gian cao nhất?
2. Visual nào có DAX query cao nhất?
3. Visual nào có Visual display đáng chú ý?
4. Nêu hướng điều tra cho từng visual.

### Bài 2 — Chọn đúng công cụ

Với từng tình huống, chọn bước điều tra tiếp theo:

- DAX query cao.
- Direct query cao.
- Visual display cao.
- Other cao.

Giải thích vì sao Performance Analyzer chưa đủ để xác định nguyên nhân cuối cùng.

### Bài 3 — Lập kịch bản đo

Thiết kế kịch bản đo tải trang và thao tác slicer Region. Ghi rõ filter, thao tác, thời điểm bắt đầu/dừng và các trường kết quả cần lưu.

### Bài 4 — So sánh trước/sau

Một visual giảm từ 1.375 ms xuống 520 ms. Tính phần trăm cải thiện và nêu điều kiện cần có để so sánh này đáng tin.

### Bài 5 — Cold cache và warm cache

Một visual có năm lần đo: 1.450, 720, 690, 710 và 700 ms.

1. Vì sao lần đầu khác các lần sau?
2. Median của năm lần là bao nhiêu?
3. Vì sao không chỉ báo cáo lần nhanh nhất?
4. Cần ghi chú gì khi so sánh baseline và after?

### Bài 6 — Tránh kết luận sai

Một visual có Other = 900 ms. Có thể kết luận gateway chậm không? Nêu các bước kiểm tra tiếp theo.

### Bài 7 — DirectQuery

Một báo cáo DirectQuery có Direct query time cao. Liệt kê các lớp cần kiểm tra từ SQL, index, query folding, gateway, mạng đến tải nguồn.

### Bài 8 — Nghiệm thu

Lập checklist để xác nhận tối ưu không làm sai dữ liệu và cải thiện được trải nghiệm ở cùng kịch bản người dùng.

## 18. Gợi ý tự đối chiếu

### Bài 1

- Sales Detail Matrix có tổng minh họa 1.500 ms.
- Sales by Product có DAX query cao nhất: 1.180 ms.
- Sales Detail Matrix có Visual display 620 ms, cần xem số dòng, cột và độ phức tạp matrix.
- Sales KPI Cards có thời gian thấp nhất, chưa phải ưu tiên.

### Bài 2

- DAX query cao: sao chép query, kiểm tra measure/model, dùng DAX Studio khi cần.
- Direct query cao: kiểm tra truy vấn nguồn, execution plan, index, query folding, gateway và mạng.
- Visual display cao: giảm điểm dữ liệu, nhãn, series, custom visual hoặc độ phức tạp matrix.
- Other cao: đo lặp lại, giảm visual đồng thời, kiểm tra tương tác và dùng log/công cụ bổ sung. Không suy ra gateway chỉ từ Other.

### Bài 3

Một kịch bản có thể gồm:

1. Chọn trang Sales Overview.
2. Chọn Year = 2026 và Region = All.
3. Clear kết quả cũ.
4. Start recording.
5. Refresh visuals.
6. Chờ hoàn tất và ghi kết quả.
7. Chọn Region = South.
8. Chờ visual cập nhật và ghi kết quả tương tác.
9. Stop recording.
10. Lưu filter, thời điểm, visual và breakdown.

Tạo phiên riêng nếu muốn đo thao tác drill-down.

### Bài 4

\[
(1.375 - 520) / 1.375 \times 100\% = 62,18\%
\]

Cần cùng visual, cùng filter, cùng dữ liệu, cùng môi trường, cùng thao tác và trạng thái cache có thể so sánh. Đo nhiều lần để tránh kết luận từ một lần chạy bất thường.

### Bài 5

Lần đầu có thể chịu chi phí khởi tạo hoặc cache lạnh. Median là 710 ms. Không chỉ chọn lần nhanh nhất vì đó có thể là trường hợp thuận lợi bất thường. Ghi riêng lần đầu, các lần tiếp theo, median và trạng thái cache.

### Bài 6

Không. Other là nhóm thời gian còn lại, không chỉ ra gateway. Đo lại, kiểm tra các visual đang tải đồng thời, custom visual, tương tác và trạng thái trang. Nếu cần, đối chiếu gateway logs, nguồn dữ liệu và công cụ chuyên sâu.

### Bài 7

Kiểm tra SQL query và execution plan; index/statistics; số dòng/cột đọc; query folding; tải database; blocking; gateway online và CPU/RAM; độ trễ mạng; concurrency; timeout; lịch refresh có chồng với truy vấn người dùng không.

### Bài 8

Dùng lại kịch bản baseline, đo nhiều lần, so sánh các thành phần, kiểm tra số dòng và tổng KPI, kiểm tra slicer/drill-through, xác nhận không có visual khác bị chậm hơn đáng kể, lưu kết quả và ghi rõ môi trường.

## Ghi nhớ để áp dụng

Performance Analyzer giúp tách thời gian của từng visual thành **DAX query, Direct query, Visual display và Other**. DAX query cao hướng đến điều tra measure và mô hình; Direct query cao hướng đến nguồn, gateway và mạng; Visual display cao hướng đến số điểm dữ liệu và độ phức tạp hiển thị. Other cần đo lặp và kiểm tra thêm, không phải nhãn nguyên nhân cụ thể.

Muốn tối ưu có căn cứ, hãy **ghi baseline, giữ nguyên kịch bản, xác định thành phần chi phối, thay đổi từng yếu tố, đo lại và kiểm tra tính đúng của dữ liệu**. Dùng DAX Studio, công cụ SQL, gateway logs hoặc capacity metrics khi cần đi sâu hơn. Không kết luận hiệu năng của Power BI Service chỉ từ một lần đo trong Desktop.
