# Xác định biểu đồ chậm và kiểm tra truy vấn DAX tương ứng

Khi một trang Power BI tải chậm, chưa thể kết luận measure DAX nào gây ra vấn đề. Một visual có thể mất thời gian vì truy vấn DAX, truy vấn gửi đến nguồn DirectQuery, dựng hình, tương tác với visual khác, mô hình dữ liệu hoặc chính nguồn dữ liệu. Nếu sửa công thức ngay khi chưa biết thời gian nằm ở đâu, nhóm BI dễ tối ưu nhầm chỗ.

Power BI Desktop có **Performance Analyzer** để ghi lại thời gian tải của từng visual và sao chép truy vấn DAX mà visual phát ra. Có thể mở truy vấn đó trong **DAX Studio** để xem thời gian thực thi, Server Timings và Query Plan. Kết hợp hai công cụ giúp đi từ triệu chứng trên trang báo cáo đến truy vấn cụ thể cần điều tra.

Bài này dùng một trang Sales Overview có biểu đồ doanh thu theo tháng và khu vực. Người học sẽ tạo baseline, ghi lại một lần tương tác, xác định visual chậm, sao chép DAX query, phân tích trong DAX Studio và kiểm tra lại sau khi thay đổi. Với DirectQuery, bài còn chỉ ra khi nào cần xem truy vấn ở nguồn dữ liệu.

Trong module **BUSINESS_INTELLIGENCE**, báo cáo cần vừa đúng chỉ số vừa phản hồi đủ nhanh để hỗ trợ quyết định. Quy trình đo lường có thể lặp lại giúp nhóm BI ưu tiên đúng nguyên nhân, chứng minh hiệu quả tối ưu và tránh làm thay đổi kết quả nghiệp vụ khi sửa hiệu năng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt thời gian truy vấn DAX, DirectQuery, dựng visual và các hoạt động khác.
2. Tạo baseline có thể tái lập trước khi tối ưu.
3. Dùng Performance Analyzer để ghi thời gian theo từng visual.
4. Xác định visual chậm nhất và sao chép DAX query tương ứng.
5. Đọc cấu trúc truy vấn do visual tạo, gồm SUMMARIZECOLUMNS, filter và measure.
6. Mở và chạy truy vấn trong DAX Studio.
7. Đọc Server Timings và Query Plan ở mức đủ để xác định hướng điều tra.
8. Phân biệt Formula Engine, Storage Engine và thời gian truy vấn nguồn DirectQuery.
9. Liên hệ truy vấn chậm với measure, relationship, cardinality và filter context.
10. Tối ưu có kiểm soát và đo lại trên cùng điều kiện.
11. Lập ghi nhận hiệu năng để bàn giao cho BI developer, DBA hoặc data engineer.

## 1. Hiểu một visual thực thi như thế nào

### 1.1. Đường đi từ thao tác đến hình ảnh

Khi người dùng mở trang, thay đổi slicer hoặc chọn một điểm dữ liệu, Power BI có thể thực hiện chuỗi hoạt động:

~~~text
Người dùng mở trang / thay đổi filter
                |
                v
        Visual yêu cầu dữ liệu
                |
                v
        Sinh truy vấn DAX
                |
                v
       Semantic model xử lý DAX
          /             \
         v               v
  Storage Engine    Formula Engine
         |
         v
  Nguồn dữ liệu nếu cần
  (DirectQuery / Direct Lake...)
         |
         v
       Trả kết quả
                |
                v
       Visual dựng hình
                |
                v
        Người dùng xem kết quả
~~~

Sơ đồ là mô hình khái niệm. Chi tiết thực thi phụ thuộc storage mode, loại visual, cache, engine và nguồn dữ liệu.

### 1.2. Không phải mọi độ trễ đều do DAX

Một visual chậm có thể do:

- DAX query phức tạp hoặc trả về quá nhiều nhóm.
- Formula Engine phải xử lý nhiều biểu thức hoặc iterator.
- Storage Engine đọc nhiều dữ liệu hoặc phải quét nhiều segment.
- DirectQuery gửi truy vấn chậm đến SQL/database/API.
- Visual phải dựng quá nhiều điểm, nhãn hoặc hình dạng.
- Nhiều visual cùng truy vấn khi trang tải.
- Custom visual hoặc tính năng tương tác có chi phí riêng.
- Gateway, mạng hoặc capacity bị quá tải.

Performance Analyzer giúp xác định phần thời gian cần điều tra. Nó không tự chỉ ra toàn bộ nguyên nhân gốc.

### 1.3. Phân biệt truy vấn với visual

Một measure có thể chạy nhanh trong Card nhưng chậm trong Matrix vì Matrix yêu cầu tính measure cho nhiều nhóm hàng và cột. Cùng measure đó có thể nhanh khi lọc một tháng nhưng chậm khi bỏ filter ngày và hiển thị nhiều năm.

Vì vậy, hiệu năng thuộc về **truy vấn trong ngữ cảnh cụ thể**, không chỉ thuộc về tên measure. Khi ghi nhận sự cố, luôn lưu visual, filter context, slicer, lựa chọn và thao tác đã tạo ra độ trễ.

## 2. Chuẩn bị trang báo cáo và baseline

### 2.1. Mô hình ví dụ

Trang Sales Overview dùng mô hình sao:

- DimDate: một dòng cho mỗi ngày.
- DimRegion: một dòng cho mỗi khu vực.
- DimProduct: một dòng cho mỗi sản phẩm.
- FactSales: một dòng cho mỗi dòng bán hàng.

Relationship active, một-nhiều và lọc từ dimension sang FactSales.

Các measure:

~~~dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
~~~

~~~dax
Units Sold =
SUM ( FactSales[Quantity] )
~~~

~~~dax
Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )
~~~

### 2.2. Visual dùng để đo

Trang Sales Overview có:

| Visual | Nội dung |
|---|---|
| Card 1 | Net Sales |
| Card 2 | Order Count |
| Line chart | Net Sales theo YearMonth |
| Clustered bar chart | Net Sales theo Region |
| Matrix | Region, Product Category, Net Sales, Units Sold |
| Slicer | Year, Region, Product Category |

Để minh họa, giả sử Matrix theo Region và Product Category chậm hơn các Card. Mục tiêu là xác định truy vấn cụ thể của Matrix và lý do nó mất thời gian.

### 2.3. Tạo baseline

Trước khi đo:

1. Lưu bản PBIX hoặc phiên bản semantic model đang kiểm tra.
2. Ghi phiên bản Power BI Desktop và trạng thái kết nối.
3. Đóng các trang hoặc ứng dụng không cần thiết gây tải máy.
4. Chờ nguồn dữ liệu và gateway ổn định.
5. Chọn cùng một bộ lọc cho mọi lần đo.
6. Ghi trạng thái cache nếu có thể phân biệt cold run và warm run.
7. Không thay measure, model hoặc visual trong lúc đang tạo baseline.

Baseline nên có:
- Tên trang và visual.
- Bộ lọc, slicer và lựa chọn.
- Storage mode.
- Thời điểm đo.
- Thời gian từng visual.
- Số lần lặp.
- Giá trị KPI để xác nhận kết quả không thay đổi.

### 2.4. Đo nhiều lần

Một lần chạy có thể bị ảnh hưởng bởi cache, tải máy, kết nối nguồn hoặc các truy vấn khác.

Nên:
- Chạy cùng một thao tác ít nhất vài lần.
- Ghi lần đầu riêng với các lần tiếp theo.
- So sánh median hoặc xu hướng thay vì chọn duy nhất lần nhanh nhất.
- Không so sánh cold run với warm run như thể chúng cùng điều kiện.
- Ghi lại nếu có thay đổi nguồn, gateway hoặc capacity.

Không có một ngưỡng giây áp dụng cho mọi báo cáo. Mục tiêu hiệu năng phải dựa trên SLA và trải nghiệm thực tế của người dùng.

## 3. Mở Performance Analyzer

### 3.1. Mở công cụ

Trong Power BI Desktop:

1. Mở file PBIX cần kiểm tra.
2. Chọn tab View.
3. Mở Performance Analyzer.
4. Đưa pane công cụ ra vị trí dễ quan sát.
5. Chọn trang báo cáo cần đo.

Tên hoặc vị trí menu có thể thay đổi theo phiên bản Power BI Desktop.

### 3.2. Các thao tác chính

Trong Performance Analyzer, các thao tác thường dùng:

- **Start recording:** bắt đầu ghi hoạt động của visual.
- **Refresh visuals:** yêu cầu các visual tải lại để đo.
- **Stop:** dừng ghi khi đã thu đủ dữ liệu.
- **Clear:** xóa kết quả ghi trước để tạo lượt đo mới.
- **Copy query:** sao chép truy vấn DAX của một visual được ghi nhận.

Đọc giao diện hiện hành nếu tên nút thay đổi theo phiên bản.

### 3.3. Ghi một lượt tải trang

Quy trình cơ bản:

1. Mở đúng trang và đặt slicer theo baseline.
2. Xóa kết quả ghi cũ.
3. Bắt đầu recording.
4. Chọn Refresh visuals.
5. Chờ các visual hoàn tất.
6. Dừng recording.
7. Mở rộng từng visual để xem các thành phần thời gian.
8. Ghi lại visual có Total cao và thành phần nào chiếm nhiều thời gian.

Nếu mục tiêu là đo tương tác, bắt đầu recording rồi thực hiện đúng thao tác, ví dụ chọn Region = Miền Nam hoặc drill xuống tháng. Ghi rõ thao tác đó trong kết quả.

### 3.4. Đo tải trang và đo tương tác riêng

Không gộp hai kịch bản thành một số liệu:

- **Page load:** người dùng mở trang và visual tải ban đầu.
- **Filter interaction:** người dùng thay slicer hoặc filter.
- **Cross-highlight:** người dùng chọn điểm dữ liệu và visual khác phản hồi.
- **Drill:** người dùng chuyển cấp hierarchy.
- **Bookmark/navigation:** người dùng chuyển trạng thái hoặc trang.

Mỗi kịch bản có thể kích hoạt tập truy vấn khác nhau. Đo riêng giúp tìm đúng trải nghiệm đang chậm.

## 4. Đọc các thành phần thời gian trong Performance Analyzer

### 4.1. Total

Total là thời gian tổng thể được ghi nhận cho hoạt động của visual trong lượt đo. Dùng nó để tìm visual có độ trễ cao, sau đó mở rộng để xem các thành phần.

Không chỉ nhìn Total của cả trang. Một visual duy nhất có thể là điểm nghẽn dù các visual khác tải nhanh.

### 4.2. DAX query

DAX query thể hiện thời gian liên quan đến việc thực thi truy vấn DAX của visual trên semantic model.

Nếu phần này lớn:
- Sao chép truy vấn.
- Kiểm tra measure được gọi.
- Kiểm tra số nhóm mà visual yêu cầu.
- Kiểm tra filter context.
- Mở truy vấn trong DAX Studio để xem Server Timings và Query Plan.

DAX query duration không có nghĩa toàn bộ thời gian chỉ do một measure. Một truy vấn có thể gọi nhiều measure và tạo nhiều nhóm kết quả.

### 4.3. Direct query (DirectQuery)

Trong Performance Analyzer, thành phần này có thể được hiển thị là Direct query. Với model dùng DirectQuery, thời gian này phản ánh hoạt động truy vấn nguồn liên quan đến visual.

Nếu phần này lớn:
- Kiểm tra truy vấn được gửi đến nguồn.
- Kiểm tra thời gian phản hồi của database/API.
- Xem số truy vấn và khả năng truy vấn lặp.
- Kiểm tra gateway, network và tải nguồn.
- Dùng công cụ của hệ quản trị dữ liệu để xem execution plan khi cần.

DAX query và DirectQuery có thể cùng xuất hiện. Đừng cộng hoặc diễn giải các thành phần như những giai đoạn hoàn toàn độc lập nếu giao diện và kiến trúc có hoạt động chồng lấp.

### 4.4. Visual display

Visual display là thời gian dựng và hiển thị kết quả trong visual. Nếu thời gian này lớn trong khi DAX query thấp, hãy kiểm tra:

- Số điểm dữ liệu hoặc hàng/cột.
- Số nhãn, tooltip và định dạng có điều kiện.
- Custom visual.
- Số series và legend.
- Visual quá dày hoặc quá nhiều trường.
- Tương tác giữa các visual.

Giảm số lượng dữ liệu hiển thị có thể cải thiện render, nhưng phải giữ đủ chi tiết cho mục tiêu nghiệp vụ.

### 4.5. Other

Other là thời gian cho các hoạt động khác trong quá trình visual xử lý mà không được phân vào các nhóm cụ thể còn lại.

Nếu Other lớn:
- Đo lại để xác nhận tính ổn định.
- Kiểm tra tương tác giữa các visual và trạng thái trang.
- Xem có visual nào khác hoặc tác vụ nào chạy đồng thời không.
- Kiểm tra custom visual, xử lý giao diện và môi trường máy.

Không suy ra nguyên nhân chính xác chỉ từ nhãn Other.

### 4.6. Bảng định hướng điều tra

| Thành phần nổi bật | Hướng điều tra đầu tiên |
|---|---|
| DAX query | DAX Studio, measure, filter context, model |
| Direct query | Query nguồn, database, gateway, network |
| Visual display | Số điểm, số hàng, custom visual, định dạng |
| Other | Tương tác, môi trường, visual khác, tác vụ đồng thời |
| Total cao nhưng nhiều thành phần vừa phải | Lặp lại phép đo và xem toàn bộ luồng |

## 5. Xác định visual chậm cần điều tra

### 5.1. Xếp hạng theo Total

Sau khi Refresh visuals:
1. So sánh Total của từng visual.
2. Mở rộng visual có Total cao nhất.
3. Xác định thành phần chiếm nhiều thời gian.
4. Ghi tên visual và filter context.
5. Lặp lại phép đo để xác nhận.

Không mặc định visual có nhiều cột hoặc nhiều màu là visual chậm nhất. Chỉ số đo mới là cơ sở ưu tiên.

### 5.2. Kiểm tra visual có truy vấn lặp

Một trang có thể tạo nhiều lượt truy vấn do:
- Nhiều visual sử dụng cùng measure.
- Slicer tác động tới nhiều visual.
- Cross-filter hoặc cross-highlight.
- Tooltip page.
- Visual yêu cầu dữ liệu bổ sung.
- Tương tác hoặc custom visual.

Nếu một thao tác làm nhiều visual cùng chạy, xác định visual nào chậm và visual nào chỉ đang phản hồi theo tương tác.

### 5.3. Kiểm tra số lượng kết quả

Matrix với hàng nghìn tổ hợp Region × Product × Month có thể tạo kết quả lớn. Dù measure đơn giản, visual vẫn cần tính và hiển thị nhiều nhóm.

Hãy kiểm tra:
- Số hàng và cột trả về.
- Số nhóm thực tế sau filter.
- Có đang hiển thị cấp chi tiết quá sâu không?
- Có thể dùng Top N hoặc filter hợp lý không?
- Có cần hiển thị tất cả nhóm trên cùng trang không?

Giới hạn dữ liệu phải phù hợp với nhu cầu phân tích, không loại bỏ nhóm quan trọng chỉ để làm visual nhanh hơn.

## 6. Sao chép DAX query của visual

### 6.1. Dùng Copy query

Trong Performance Analyzer:

1. Tìm visual đã ghi nhận.
2. Mở rộng phần chi tiết của visual.
3. Chọn Copy query.
4. Dán truy vấn vào trình soạn thảo văn bản tạm hoặc trực tiếp vào DAX Studio.
5. Ghi tên visual và bộ lọc đã dùng cùng truy vấn.

Copy query lấy truy vấn DAX mà visual phát ra trong ngữ cảnh đã ghi. Đây là điểm bắt đầu để tái hiện truy vấn, không phải toàn bộ định nghĩa semantic model.

### 6.2. Truy vấn có thể chứa gì?

Truy vấn do visual tạo có thể gồm:
- DEFINE hoặc VAR để khai báo filter.
- TREATAS để áp giá trị slicer.
- SUMMARIZECOLUMNS để tạo nhóm kết quả.
- Measure đang được visual gọi.
- TOPN hoặc logic giới hạn kết quả.
- ORDER BY để sắp xếp.

Truy vấn thực tế có thể dài và phức tạp hơn ví dụ minh họa. Giữ nguyên truy vấn được sao chép khi cần tái hiện chính xác.

### 6.3. Ví dụ truy vấn DAX đơn giản

Một truy vấn tương đương về mục tiêu với biểu đồ Net Sales theo tháng và Region có thể như sau:

~~~dax
EVALUATE
SUMMARIZECOLUMNS (
    DimDate[YearMonth],
    DimRegion[Region],
    TREATAS (
        { "2026-11" },
        DimDate[YearMonth]
    ),
    "Net Sales", [Net Sales],
    "Order Count", [Order Count]
)
ORDER BY
    DimDate[YearMonth],
    DimRegion[Region]
~~~

Đây là ví dụ tự viết để minh họa cấu trúc. Truy vấn sao chép từ visual có thể có filter, biến và cách giới hạn kết quả khác.

### 6.4. Không sửa truy vấn gốc trước khi tái hiện

Đầu tiên chạy đúng truy vấn đã copy. Nếu sửa filter, bỏ measure hoặc thay đổi SUMMARIZECOLUMNS ngay, bạn không còn đo cùng yêu cầu mà visual ban đầu phát ra.

Quy trình tốt:
1. Lưu bản gốc.
2. Chạy bản gốc và đo.
3. Tạo bản thử nghiệm riêng.
4. Thay đổi một yếu tố mỗi lần.
5. So sánh kết quả và thời gian.
6. Xác nhận kết quả nghiệp vụ vẫn đúng.

### 6.5. Truy vấn DAX không chứa toàn bộ trạng thái giao diện

DAX query thể hiện truy vấn dữ liệu, nhưng không nhất thiết chứa:
- Cách visual dựng hình.
- Toàn bộ định dạng.
- Mọi tương tác giao diện.
- Tất cả trạng thái bookmark hoặc tooltip.
- Quyền truy cập và cấu hình môi trường.

Do đó, chạy query trong DAX Studio giúp điều tra phần truy vấn nhưng không thay thế phép đo visual trong Power BI Desktop.

## 7. Mở truy vấn trong DAX Studio

### 7.1. Kết nối model đang mở

Quy trình phổ biến:

1. Mở PBIX trong Power BI Desktop.
2. Mở DAX Studio.
3. Chọn kết nối đến model Power BI Desktop đang chạy.
4. Xác nhận đúng model và database.
5. Dán truy vấn đã copy.
6. Chạy truy vấn.
7. Ghi thời gian và kết quả.

Tên lựa chọn kết nối có thể thay đổi theo phiên bản DAX Studio. Nếu không thấy model, kiểm tra Power BI Desktop còn mở, quyền truy cập và cấu hình kết nối.

### 7.2. Kiểm tra truy vấn có chạy đúng

Trước khi phân tích hiệu năng:
- Query chạy không lỗi.
- Trả cùng nhóm và giá trị như visual.
- Cùng bộ lọc ngày, vùng, sản phẩm.
- Đúng model.
- Không vô tình bỏ TREATAS hoặc filter quan trọng.

Nếu kết quả khác, hãy kiểm tra filter context trước khi so sánh thời gian.

### 7.3. Chạy lặp có kiểm soát

Ghi lại:
- Lần chạy đầu.
- Các lần chạy tiếp theo.
- Cache được giữ hay đã xóa theo kịch bản thử.
- Thời gian trung vị.
- Số dòng kết quả.
- Máy và model đang dùng.

Không so sánh một lần chạy cold cache với một lần warm cache rồi kết luận tối ưu.

### 7.4. Giới hạn của việc chạy độc lập

DAX Studio chạy truy vấn trực tiếp trên semantic model. Nó không dựng visual giống Power BI Desktop. Vì vậy:
- Dùng DAX Studio để nghiên cứu truy vấn và engine.
- Dùng Performance Analyzer để đo visual trong report.
- Sau thay đổi, quay lại Performance Analyzer để xác nhận trải nghiệm người dùng.

### 7.5. Bật trace trước khi chạy

Trong DAX Studio, trước khi thực thi truy vấn:

1. Mở tab hoặc nhóm công cụ có các tùy chọn Server Timings và Query Plan.
2. Bật Server Timings để thu thời gian engine và các sự kiện Storage Engine được công cụ hỗ trợ.
3. Bật Query Plan nếu cần xem Logical/Physical Query Plan.
4. Xóa kết quả trace cũ nếu đang có dữ liệu từ truy vấn trước.
5. Chạy truy vấn gốc đã copy.
6. Mở tab kết quả Server Timings và Query Plan để đọc trace của đúng lượt chạy.

Tên nút và vị trí có thể thay đổi theo phiên bản DAX Studio. Chỉ bật những trace cần thiết vì thu thập thêm thông tin có thể làm quá trình điều tra phức tạp hơn.

## 8. Đọc Server Timings

### 8.1. Server Timings dùng để làm gì?

Server Timings trong DAX Studio cho biết thông tin thời gian của truy vấn ở engine, thường giúp phân biệt hoạt động Formula Engine và Storage Engine.

Thông tin hiển thị phụ thuộc phiên bản công cụ, engine và loại model. Không phải mọi trường đều xuất hiện trong mọi kết nối.

### 8.2. Formula Engine

Formula Engine xử lý logic DAX và điều phối kết quả từ các hoạt động Storage Engine.

Dấu hiệu cần điều tra:
- Thời gian Formula Engine chiếm tỷ trọng lớn.
- Nhiều phép tính theo từng dòng hoặc iterator trên tập lớn.
- Biểu thức lồng nhau hoặc filter phức tạp.
- Truy vấn tạo nhiều nhóm trung gian.
- Measure lặp lại logic hoặc yêu cầu tính toán khó tối ưu.

Hướng kiểm tra:
- Đọc measure được gọi.
- Xem có iterator nào chạy trên bảng lớn không.
- Xem FILTER có quét bảng rộng không.
- Kiểm tra cách dùng CALCULATE và context transition.
- Kiểm tra cardinality của tập được lặp.

Không kết luận cứ có SUMX hoặc FILTER là chậm. Phải đo trên truy vấn thực tế.

### 8.3. Storage Engine

Storage Engine xử lý việc lấy và tổng hợp dữ liệu từ VertiPaq hoặc nguồn phù hợp với kiến trúc model.

Dấu hiệu cần điều tra:
- Số lượng Storage Engine query cao.
- Nhiều dữ liệu được quét hoặc trả về.
- Query lặp nhiều lần.
- Bộ lọc không được đẩy xuống hiệu quả.
- Cardinality cao hoặc model có nhiều cột không cần thiết.

Hướng kiểm tra:
- Mô hình sao và relationship.
- Kiểu dữ liệu và cardinality.
- Cột không dùng trong model.
- Khả năng nén VertiPaq.
- Filter và group-by của truy vấn.
- Cách measure yêu cầu dữ liệu.

### 8.4. Storage Engine query và xmSQL

Trong một số kết nối Import/VertiPaq, DAX Studio có thể hiển thị truy vấn Storage Engine dưới dạng xmSQL hoặc thông tin tương ứng.

xmSQL là biểu diễn truy vấn nội bộ của VertiPaq Storage Engine, không phải câu SQL có thể mặc định chạy trực tiếp trên SQL Server.

Dùng nó để hiểu engine đang yêu cầu cột, filter và phép tổng hợp nào. Không copy xmSQL sang SSMS như một truy vấn SQL thông thường.

### 8.5. Số lượng truy vấn và thời gian

Một truy vấn DAX có thể tạo nhiều Storage Engine requests. Một measure được đánh giá trên nhiều nhóm có thể phát sinh hoạt động lặp.

Hãy xem cùng lúc:
- Tổng thời gian.
- Formula Engine duration.
- Storage Engine duration.
- Số Storage Engine queries.
- Dữ liệu được quét/trả về nếu công cụ cung cấp.
- Kết quả và số dòng đầu ra.

Không dùng một chỉ số đơn lẻ để kết luận. Ví dụ số SE queries cao chưa chắc chậm nếu mỗi truy vấn rất nhỏ và có cache tốt.

## 9. Đọc Query Plan

### 9.1. Mục đích

Query Plan cho thấy các bước hoặc toán tử engine dùng để thực thi truy vấn. DAX Studio có thể cung cấp Logical Query Plan và Physical Query Plan tùy kết nối.

Dùng Query Plan để:
- Xem các phép toán được tạo.
- Nhận diện xử lý theo dòng ở Formula Engine.
- Xem những phần được đẩy xuống Storage Engine.
- Tìm iterator hoặc nhánh tính toán có chi phí đáng chú ý.
- Liên hệ với biểu thức DAX và mô hình.

### 9.2. Đọc từ ngoài vào trong

Không cần hiểu mọi node ngay từ đầu. Hãy:
1. Xác định measure và biểu thức liên quan.
2. Tìm các nhánh có nhiều bước hoặc hoạt động lặp.
3. Xem phần nào được thực hiện bởi Storage Engine.
4. Xem Formula Engine cần xử lý thêm gì.
5. Đối chiếu với Server Timings để xác định nhánh đáng điều tra.

Query Plan không phải bảng xếp hạng trực tiếp từng dòng DAX theo thời gian. Kết hợp nó với Server Timings và phép thử có kiểm soát.

### 9.3. Không suy luận từ hình dạng plan đơn thuần

Một plan dài hơn không nhất thiết chậm hơn. Engine có thể tối ưu, cache hoặc thực thi song song. Chỉ kết luận sau khi:
- Có thời gian đo.
- Có baseline so sánh.
- Có truy vấn tái hiện.
- Có hiểu biết về lượng dữ liệu và filter context.

## 10. Từ truy vấn chậm đến nguyên nhân trong mô hình

### 10.1. Kiểm tra measure

Đọc measure mà query gọi:
- Có iterator trên bảng fact lớn không?
- Có CALCULATE lồng nhiều tầng không?
- Có FILTER trên toàn bộ bảng khi chỉ cần lọc một cột không?
- Có lặp cùng một biểu thức không?
- Có measure gọi measure khác nhiều cấp không?
- Có chuyển đổi kiểu dữ liệu hoặc xử lý text tốn kém không?

Đây là danh sách câu hỏi điều tra, không phải quy tắc cấm dùng các hàm đó.

### 10.2. Kiểm tra filter context

Một visual có thể yêu cầu nhiều tổ hợp:
- YearMonth × Region.
- Category × Product.
- Customer × Order.
- Nhiều slicer cùng lúc.

Số nhóm tăng có thể làm truy vấn tốn thời gian ngay cả khi measure đơn giản.

Thử:
1. Chạy visual với filter hẹp.
2. Bỏ từng slicer một.
3. Giữ một dimension tại một thời điểm.
4. So sánh số nhóm và thời gian.
5. Xác định filter hoặc tổ hợp nào làm truy vấn tăng mạnh.

Không bỏ filter trong report production nếu filter đó có ý nghĩa nghiệp vụ hoặc bảo mật.

### 10.3. Kiểm tra relationship

Relationship sai hoặc mô hình không rõ grain có thể tạo truy vấn phức tạp và kết quả không đúng.

Kiểm tra:
- Cardinality.
- Active/inactive relationship.
- Cross-filter direction.
- Dimension key có duy nhất không.
- Fact có khóa không khớp không.
- Có many-to-many ngoài dự kiến không.
- Có đường lọc mơ hồ không.

Không chuyển mọi relationship sang Both chỉ để sửa một visual chậm.

### 10.4. Kiểm tra cardinality và kích thước model

Các cột text có cardinality cao, khóa kỹ thuật không cần thiết và cột không dùng có thể làm model lớn hơn.

Đánh giá:
- Cột nào thật sự cần cho báo cáo?
- Có thể dùng integer surrogate key không?
- Có thể bỏ cột không dùng không?
- Có thể giảm độ chính xác hoặc kiểu dữ liệu phù hợp không?
- Fact có đang chứa dữ liệu ở grain quá chi tiết so với nhu cầu không?

Không giảm độ chính xác số hoặc xóa dữ liệu nếu ảnh hưởng báo cáo, đối soát hay yêu cầu lưu trữ.

## 11. Điều tra visual DirectQuery

### 11.1. Vì sao cần tách DAX và nguồn dữ liệu?

Với DirectQuery, visual vẫn gửi truy vấn DAX đến semantic model, sau đó engine có thể chuyển yêu cầu thành truy vấn tới nguồn.

Một visual chậm có thể do:
- DAX tạo yêu cầu phức tạp.
- Nhiều truy vấn nguồn được gửi.
- Database thiếu index hoặc query plan kém.
- Network/gateway chậm.
- Nguồn bị giới hạn concurrency hoặc rate limit.

### 11.2. Quy trình điều tra

Nếu DirectQuery duration nổi bật:

1. Dùng Performance Analyzer để xác định visual và thao tác.
2. Copy DAX query để lưu ngữ cảnh truy vấn.
3. Kiểm tra nguồn dữ liệu, gateway và network.
4. Dùng công cụ phù hợp của database để xem truy vấn thực tế và execution plan.
5. So sánh thời gian nguồn với thời gian visual.
6. Kiểm tra query folding và khả năng đẩy filter xuống nguồn.
7. Đối soát kết quả trước và sau tối ưu.

DAX Studio có thể cung cấp thêm thông tin tùy loại kết nối và cấu hình trace. Với truy vấn SQL thực tế, dùng công cụ của hệ quản trị dữ liệu như SQL Server tooling, Query Store hoặc công cụ tương ứng của nguồn.

### 11.3. Tránh nhầm DirectQuery với Import

Trong Import, DAX query chủ yếu đọc dữ liệu đã nạp vào model. Trong DirectQuery, truy vấn có thể phát sinh hoạt động ở nguồn khi visual tương tác.

Tối ưu DAX ở semantic model không thay thế tối ưu SQL, index, view, network hoặc gateway.

## 12. Tối ưu và đo lại có kiểm soát

### 12.1. Thay đổi một yếu tố mỗi lần

Ví dụ:
- Bản A: measure ban đầu.
- Bản B: thay một biểu thức DAX.
- Bản C: thay đổi mô hình hoặc relationship.
- Bản D: giảm số nhóm hiển thị.

Không thay measure, model, filter và visual cùng lúc. Nếu thời gian cải thiện, bạn cần biết thay đổi nào tạo ra khác biệt.

### 12.2. Giữ nguyên yêu cầu nghiệp vụ

Trước và sau tối ưu, kiểm tra:
- Tổng doanh thu.
- Số đơn.
- Số lượng.
- Kết quả theo Region.
- Kết quả theo tháng.
- Trường hợp BLANK/0.
- RLS và các bộ lọc liên quan.

Một truy vấn nhanh hơn nhưng trả thiếu nhóm hoặc thay đổi mẫu số không phải tối ưu thành công.

### 12.3. Đo lại cùng kịch bản

Lặp lại đúng:
- Trang.
- Visual.
- Filter và slicer.
- Thao tác.
- Storage mode.
- Trạng thái cache.
- Môi trường và thời điểm phù hợp.

Ghi lại median hoặc phân bố thời gian, không chỉ một lần tốt nhất.

### 12.4. Ví dụ bảng so sánh

Các số sau chỉ minh họa cách ghi nhận:

| Chỉ số | Trước tối ưu | Sau tối ưu |
|---|---:|---:|
| Matrix Total | 8,2 giây | 3,1 giây |
| DAX query | 6,7 giây | 2,0 giây |
| Visual display | 1,0 giây | 0,9 giây |
| Other | 0,5 giây | 0,2 giây |
| Net Sales | 2.050.000 | 2.050.000 |
| Order Count | 4 | 4 |

Kết quả nghiệp vụ không đổi trong ví dụ. Trong thực tế, các thành phần thời gian có thể không cộng chính xác vì cách đo và hoạt động chồng lấp; dùng chúng để so sánh cùng công cụ và cùng kịch bản.

## 13. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tối ưu measure trước khi đo | Sửa nhầm nguyên nhân | Bắt đầu bằng Performance Analyzer |
| Chỉ xem Total của trang | Không biết visual nào chậm | Mở rộng và xếp hạng từng visual |
| Đo một lần duy nhất | Kết luận bị ảnh hưởng bởi cache/tải máy | Lặp lại cùng kịch bản |
| Không ghi filter context | Không tái hiện được truy vấn | Lưu slicer, filter và thao tác |
| Copy query rồi sửa ngay | Mất khả năng tái hiện bản gốc | Lưu và chạy bản gốc trước |
| Chỉ nhìn DAX query | Bỏ qua DirectQuery hoặc visual display | So sánh tất cả thành phần thời gian |
| Thấy nhiều SE query và kết luận lỗi | Có thể hiểu sai hoạt động engine | Kết hợp duration, Query Plan và lượng dữ liệu |
| Coi xmSQL là SQL Server query | Dùng sai công cụ kiểm tra | Phân biệt xmSQL với SQL nguồn |
| Chạy query DAX Studio rồi kết luận visual nhanh | Không đo phần render | Quay lại Performance Analyzer |
| So sánh cold cache với warm cache | Kết luận không công bằng | Ghi và giữ trạng thái cache |
| Bỏ filter để tăng tốc | Có thể đổi ý nghĩa KPI hoặc quyền | Giữ logic nghiệp vụ và RLS |
| Tối ưu DAX nhưng bỏ qua database | DirectQuery vẫn chậm | Kiểm tra nguồn, execution plan và network |
| Chỉnh nhiều yếu tố cùng lúc | Không xác định được tác động | Thay đổi từng yếu tố |
| Kết quả nhanh hơn nhưng sai số liệu | Tối ưu không đạt yêu cầu | Đối soát KPI trước/sau |

## 14. Tình huống thực hành: Matrix doanh thu theo Region và Category chậm

Trang Sales Overview có Matrix:
- Rows: Region, Product Category.
- Values: Net Sales, Units Sold, Order Count.
- Slicer: Year = 2026, Month = November.
- Storage mode: Import.

Sau khi ghi Performance Analyzer, Matrix có Total cao nhất. Thành phần DAX query chiếm phần lớn thời gian; Visual display thấp hơn đáng kể.

Quy trình điều tra:

1. Lặp lại thao tác Refresh visuals để xác nhận Matrix vẫn là visual chậm.
2. Ghi filter context: Year 2026, Month 11, tất cả Region và Category.
3. Chọn Copy query của Matrix.
4. Dán truy vấn gốc vào DAX Studio.
5. Xác nhận kết quả khớp Matrix trong report.
6. Bật Server Timings và chạy truy vấn.
7. Xem Formula Engine, Storage Engine duration và số truy vấn.
8. Mở Query Plan để tìm nhánh tính toán hoặc iterator đáng chú ý.
9. Kiểm tra measure, relationship, số tổ hợp Region × Category và số dòng kết quả.
10. Thay một yếu tố trong bản thử nghiệm rồi chạy lại.
11. Quay lại Power BI Desktop, đo lại cùng visual và đối soát KPI.

Nếu thay đổi giúp giảm DAX query nhưng Visual display trở thành thành phần lớn nhất, bước tiếp theo có thể là giảm số điểm hiển thị hoặc thiết kế lại Matrix. Nếu DirectQuery duration mới là phần lớn, chuyển hướng điều tra sang nguồn dữ liệu.

## 15. Bài tập thực hành

Dùng trang Sales Overview có Card Net Sales, Line chart theo YearMonth, Bar chart theo Region và Matrix theo Region × Product Category. Measure gồm Net Sales, Units Sold và Order Count.

**Câu 1.** Vì sao không thể kết luận measure DAX gây chậm chỉ từ việc một trang tải lâu?

**Câu 2.** Mô tả cách tạo baseline có thể tái lập trước khi tối ưu.

**Câu 3.** Mở Performance Analyzer và ghi lại lượt tải trang. Cần lưu những thông tin nào?

**Câu 4.** Phân biệt DAX query, Direct query, Visual display, Other và Total.

**Câu 5.** Một Matrix có Total 8 giây, DAX query 6 giây, Visual display 1,5 giây và Other 0,5 giây. Hướng điều tra đầu tiên là gì?

**Câu 6.** Mô tả cách Copy query từ một visual trong Performance Analyzer.

**Câu 7.** Vì sao phải chạy truy vấn gốc trước khi sửa nó trong DAX Studio?

**Câu 8.** Viết một DAX query dùng SUMMARIZECOLUMNS để trả Net Sales theo YearMonth và Region trong tháng 11/2026.

**Câu 9.** Phân biệt Formula Engine và Storage Engine. Khi Formula Engine chiếm phần lớn thời gian, cần xem gì?

**Câu 10.** xmSQL có phải câu SQL có thể chạy trực tiếp trên SQL Server không? Giải thích.

**Câu 11.** Nếu DirectQuery duration cao, cần phối hợp công cụ và vai trò nào?

**Câu 12.** Đề xuất cách kiểm tra filter context và cardinality khi Matrix có nhiều nhóm.

**Câu 13.** Thiết kế một phép thử trước/sau tối ưu mà vẫn bảo đảm kết quả nghiệp vụ không đổi.

**Câu 14.** Nêu các trường hợp cần kiểm tra lại RLS, BLANK, 0 và filter sau khi tối ưu.

### Gợi ý tự đối chiếu

1. Độ trễ có thể do DAX, nguồn DirectQuery, render, gateway, network, model hoặc tương tác; cần đo từng thành phần.
2. Lưu PBIX/model, trang, visual, filter context, storage mode, trạng thái cache, số lần chạy, thời gian và KPI.
3. Ghi tên visual, thao tác, slicer, filter, Total và các thành phần thời gian.
4. DAX query là phần truy vấn semantic model; Direct query là hoạt động truy vấn nguồn liên quan trong model DirectQuery; Visual display là dựng hình; Other là hoạt động khác; Total là thời gian tổng thể của visual.
5. Kiểm tra truy vấn DAX trước vì thành phần này chiếm phần lớn; copy query và phân tích trong DAX Studio.
6. Start recording, Refresh visuals hoặc thao tác tương tác, mở rộng visual, chọn Copy query và lưu cùng filter context.
7. Để tái hiện đúng truy vấn do visual phát ra và có baseline trước khi thay đổi.
8. Có thể viết:

~~~dax
EVALUATE
SUMMARIZECOLUMNS (
    DimDate[YearMonth],
    DimRegion[Region],
    TREATAS ( { "2026-11" }, DimDate[YearMonth] ),
    "Net Sales", [Net Sales]
)
ORDER BY
    DimDate[YearMonth],
    DimRegion[Region]
~~~
9. Formula Engine xử lý logic DAX và điều phối; Storage Engine lấy/tổng hợp dữ liệu. Kiểm iterator, filter, measure lồng, cardinality và query plan.
10. Không. xmSQL là biểu diễn truy vấn nội bộ của VertiPaq Storage Engine, không phải SQL Server query thông thường.
11. Kiểm DAX query và nguồn; dùng DAX Studio khi phù hợp, database tooling/Query Store/Execution Plan cho SQL nguồn, phối hợp DBA, gateway admin và data engineer.
12. Bỏ từng filter trong môi trường thử nghiệm, ghi số nhóm và số dòng kết quả, so sánh thời gian nhưng giữ RLS và logic nghiệp vụ.
13. Chạy cùng truy vấn, cùng filter, cùng cache và môi trường; thay một yếu tố, đo nhiều lần, so sánh median và đối soát KPI.
14. Kiểm role RLS, filter dimension, BLANK và 0, mẫu số, trường hợp không có dữ liệu, kết quả theo nhóm và tổng.

### Checklist nghiệm thu phân tích hiệu năng visual

- [ ] Đã xác định trang, visual và thao tác gây chậm.
- [ ] Có baseline với filter context và storage mode rõ.
- [ ] Đã đo nhiều lần và ghi trạng thái cache.
- [ ] Đã dùng Performance Analyzer để ghi lượt tải.
- [ ] Đã so sánh Total và các thành phần thời gian.
- [ ] Đã xác định visual cần ưu tiên điều tra.
- [ ] Đã Copy query và lưu bản gốc.
- [ ] DAX query chạy được trong DAX Studio và trả kết quả khớp.
- [ ] Đã kiểm tra Server Timings.
- [ ] Đã xem Query Plan khi cần.
- [ ] Đã phân biệt Formula Engine và Storage Engine.
- [ ] Đã xem xét DirectQuery, gateway và thời gian nguồn khi phù hợp.
- [ ] Đã kiểm tra measure, filter context, relationship và cardinality.
- [ ] Chỉ thay đổi một yếu tố trong mỗi phép thử.
- [ ] Đã đo lại cùng kịch bản.
- [ ] KPI, tổng, RLS và filter vẫn đúng.
- [ ] Đã ghi lại kết quả trước/sau và giới hạn của phép đo.
- [ ] Có thông tin đủ để bàn giao cho BI developer hoặc DBA.

**Ghi nhớ:** Performance Analyzer cho biết visual nào chậm và thời gian nằm ở phần nào; Copy query đưa truy vấn DAX cụ thể sang DAX Studio để phân tích Server Timings và Query Plan. DAX Studio không thay thế việc đo visual trong report. Hãy giữ nguyên truy vấn gốc, tái lập filter context, phân biệt DAX với DirectQuery và render, thay đổi từng yếu tố rồi đối soát KPI trước khi kết luận tối ưu thành công.
