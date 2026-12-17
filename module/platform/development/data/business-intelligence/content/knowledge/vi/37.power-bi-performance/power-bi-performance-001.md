# Lập kịch bản đo khi mở trang, chọn bộ lọc và truy vấn trang chi tiết

## 1. Mục tiêu của kịch bản đo hiệu năng

Một báo cáo Power BI có thể mở nhanh nhưng chậm khi người dùng chọn slicer; trang tổng quan có thể phản hồi tốt nhưng trang chi tiết mất nhiều thời gian vì truy vấn quá nhiều dòng. Vì vậy, kiểm tra hiệu năng cần mô phỏng các thao tác thực tế thay vì chỉ đo một lần mở file.

Một kịch bản đo hiệu năng nên trả lời được:

- Trang đầu tiên mất bao lâu để hiển thị các visual cần thiết?
- Chọn một bộ lọc đơn lẻ hoặc kết hợp nhiều bộ lọc mất bao lâu để các visual liên quan cập nhật?
- Chuyển sang trang chi tiết hoặc drill-through mất bao lâu?
- Visual nào chiếm nhiều thời gian truy vấn hoặc dựng hình?
- Kết quả có ổn định khi chạy lại và khi có nhiều người dùng cùng truy cập không?

Trong **BUSINESS_INTELLIGENCE**, báo cáo cần được kiểm tra số liệu và tổ chức cập nhật để hỗ trợ quyết định kinh doanh. Bài học thuộc chương **Hiệu năng Power BI**, tập trung thiết kế kịch bản có thể lặp lại cho ba luồng chính: mở trang, chọn bộ lọc và truy vấn trang chi tiết.

Sau bài học, người học có thể:

1. Xác định mục tiêu, phạm vi và điều kiện của một lần đo.
2. Phân biệt kiểm tra tính đúng của số liệu với kiểm tra tốc độ.
3. Dùng Performance Analyzer để ghi nhận thời gian theo từng visual.
4. Đo riêng thao tác mở trang, thay đổi bộ lọc và mở trang chi tiết.
5. Phân biệt thời gian truy vấn DAX, DirectQuery, hiển thị visual và phần xử lý khác.
6. Ghi nhận kết quả theo nhiều lần chạy, phân biệt lần chạy đầu và lần chạy ấm cache.
7. Xác định visual hoặc thao tác cần ưu tiên tối ưu.
8. Lập tiêu chí chấp nhận và kiểm tra hồi quy sau khi thay đổi report/model.

## 2. Phân biệt kiểm tra đúng số liệu và kiểm tra hiệu năng

Hai loại kiểm tra có liên quan nhưng trả lời hai câu hỏi khác nhau:

| Loại kiểm tra | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Kiểm tra tính đúng (functional/data validation) | Kết quả có đúng không? | Lọc vùng Bắc phải ra 1.900.000 VND |
| Kiểm tra hiệu năng (performance testing) | Kết quả đúng đó xuất hiện nhanh và ổn định không? | Sau khi chọn vùng Bắc, các visual cập nhật trong thời gian mục tiêu |

Một visual hiển thị số liệu sai trong 0,5 giây vẫn là lỗi. Một visual hiển thị đúng nhưng mất 30 giây cũng có thể không đáp ứng nhu cầu sử dụng. Vì vậy, mỗi kịch bản cần có cả **kết quả nghiệp vụ mong đợi** và **chỉ số thời gian cần ghi nhận**.

Không tự điền thời gian đo nếu chưa chạy thử. Các ngưỡng trong bài là ví dụ để nhóm thống nhất tiêu chí; chúng không phải giới hạn hiệu năng chính thức do Microsoft bảo đảm.

## 3. Chuẩn bị mô hình và bộ dữ liệu kiểm thử

### 3.1. Bộ dữ liệu nhỏ để xác nhận tính đúng

Tạo bảng FactSales với mỗi dòng là một giao dịch:

```csv
OrderID,OrderDate,RegionCode,ChannelCode,Category,NetSalesVND
OD-001,2026-01-03,BAC,WEB,Electronics,500000
OD-002,2026-01-05,NAM,STORE,Furniture,800000
OD-003,2026-01-08,BAC,STORE,Electronics,300000
OD-004,2026-01-12,TRUNG,WEB,Furniture,600000
OD-005,2026-02-02,NAM,WEB,Electronics,700000
OD-006,2026-02-10,BAC,MOBILE,Furniture,400000
OD-007,2026-02-15,TRUNG,STORE,Electronics,500000
OD-008,2026-02-20,NAM,MOBILE,Furniture,200000
OD-009,2026-03-01,BAC,WEB,Furniture,450000
OD-010,2026-03-04,NAM,STORE,Electronics,550000
OD-011,2026-03-07,TRUNG,MOBILE,Furniture,350000
OD-012,2026-03-10,BAC,STORE,Electronics,250000
```

Tạo measure:

```dax
Net Sales =
SUM ( FactSales[NetSalesVND] )
```

```dax
Order Count =
DISTINCTCOUNT ( FactSales[OrderID] )
```

Kết quả kiểm soát:

| Phạm vi | Net Sales | Order Count |
| --- | ---: | ---: |
| Tất cả giao dịch | 5.600.000 | 12 |
| BAC | 1.900.000 | 5 |
| NAM | 2.250.000 | 4 |
| TRUNG | 1.450.000 | 3 |
| WEB | 2.250.000 | 4 |
| STORE | 2.400.000 | 5 |
| MOBILE | 950.000 | 3 |
| BAC + WEB | 950.000 | 2 |
| BAC + WEB + tháng 3 | 450.000 | 1 |

Tổng Order Count theo vùng, theo kênh và theo toàn bộ dữ liệu đều bằng 12. Dùng các giá trị này để xác nhận tính đúng trước khi đánh giá tốc độ.

### 3.2. Bộ dữ liệu dùng để đo tốc độ

Bộ 12 dòng ở trên đủ để kiểm tra công thức và kết quả nghiệp vụ, nhưng quá nhỏ để đại diện cho hiệu năng của một mô hình sản xuất. Khi đo tốc độ, hãy dùng bản dữ liệu kiểm thử có quy mô, phân bố và kiểu truy vấn gần với môi trường thật. Ví dụ một hồ sơ kiểm thử có thể gồm:

| Thuộc tính | Hồ sơ kiểm thử minh họa |
| --- | --- |
| FactSales | 1,2 triệu dòng giao dịch |
| Thời gian | 24 tháng |
| Vùng | 6 vùng |
| Kênh | 4 kênh |
| Ngành hàng | 20 nhóm |
| Khách hàng | 30.000 mã |
| Sản phẩm | 10.000 mã |
| Trang tổng quan | 6–8 visual |
| Trang chi tiết | Bảng giao dịch có giới hạn ngày và bộ lọc |

Các con số trên là cấu hình ví dụ, không phải yêu cầu bắt buộc. Hãy thay bằng quy mô thực tế hoặc dữ liệu đã ẩn danh nhưng giữ phân bố, cardinality và độ phức tạp tương đương. Không kết luận một báo cáo nhanh chỉ vì nó chạy nhanh trên 12 dòng dữ liệu mẫu.

### 3.3. Chuẩn hóa môi trường đo

Ghi lại trước khi chạy:

- Phiên bản Power BI Desktop hoặc Service.
- Kiểu kết nối: Import, DirectQuery hoặc composite.
- Kích thước model và số dòng fact.
- Thiết bị, RAM, CPU và kết nối mạng khi đo Desktop.
- Workspace/capacity và gateway nếu đo trên Service.
- Tài khoản/role kiểm thử, bao gồm RLS nếu có.
- Trạng thái refresh, thời điểm dữ liệu hoàn tất và filter mặc định.
- Số người dùng đồng thời nếu có kiểm thử tải.

Giữ nguyên môi trường khi so sánh trước và sau tối ưu. Nếu thay máy, capacity, gateway, dữ liệu hoặc quyền người dùng, ghi rõ thay đổi vì chúng có thể làm kết quả khác đi.

## 4. Thiết kế báo cáo cần đo

Tạo hai trang:

**Trang Tổng quan**

- Card `[Net Sales]`.
- Card `[Order Count]`.
- Biểu đồ doanh thu theo vùng.
- Biểu đồ doanh thu theo kênh.
- Biểu đồ doanh thu theo tháng.
- Slicer vùng, kênh và khoảng ngày.

**Trang Chi tiết**

- Table gồm OrderID, OrderDate, RegionCode, ChannelCode, Category và NetSalesVND.
- Slicer hoặc bộ lọc ngày.
- Bộ lọc vùng/kênh được giữ từ thao tác điều hướng nếu dùng drill-through.
- Nút quay lại trang Tổng quan.

Trang chi tiết nên có mục đích rõ ràng: xem các giao dịch thuộc một nhóm đã chọn. Tránh hiển thị hàng trăm nghìn dòng cùng lúc; hãy yêu cầu người dùng lọc theo thời gian, vùng hoặc nhóm nghiệp vụ trước khi mở chi tiết. Nếu cần danh sách rất lớn, cân nhắc xuất dữ liệu hoặc một quy trình truy vấn chuyên biệt phù hợp.

## 5. Xác định ba luồng kiểm thử chính

Mỗi luồng cần ghi rõ thao tác bắt đầu, trạng thái filter, điểm kết thúc, kết quả nghiệp vụ và thời gian đo.

| Mã | Luồng | Thao tác | Kết quả kiểm soát |
| --- | --- | --- | --- |
| PERF-OPEN-01 | Mở trang | Mở báo cáo và chờ trang Tổng quan hiển thị đủ visual | Net Sales 5.600.000; 12 giao dịch |
| PERF-FILTER-01 | Chọn bộ lọc | Chọn Region = BAC | Net Sales 1.900.000; 5 giao dịch |
| PERF-FILTER-02 | Kết hợp bộ lọc | Chọn Region = BAC và Channel = WEB | Net Sales 950.000; 2 giao dịch |
| PERF-DETAIL-01 | Trang chi tiết | Drill-through từ BAC + WEB sang trang Chi tiết | 2 giao dịch, 950.000 VND |
| PERF-DETAIL-02 | Chi tiết theo tháng | Thêm tháng 03/2026 vào BAC + WEB | 1 giao dịch, 450.000 VND |
| PERF-RESET-01 | Đặt lại | Reset slicer/filter về mặc định | Net Sales 5.600.000; 12 giao dịch |

Không gộp tất cả thao tác thành một lần đo duy nhất. Nếu trang chi tiết chậm, cần biết chậm do điều hướng, do filter được truyền sang hay do truy vấn bảng giao dịch.

## 6. Chuẩn bị Performance Analyzer

Performance Analyzer trong Power BI Desktop giúp ghi nhận thời gian các visual cần để truy vấn và hiển thị. Tên vị trí mở có thể thay đổi theo phiên bản; thường tìm trong **View** hoặc nhóm công cụ **Optimize**.

Quy trình cơ bản:

1. Mở PBIX bằng Power BI Desktop.
2. Mở trang cần đo và xác nhận model đã load.
3. Mở **Performance Analyzer**.
4. Chọn **Start recording**.
5. Thực hiện đúng thao tác của kịch bản, ví dụ chuyển trang hoặc chọn slicer.
6. Chờ các visual liên quan hoàn tất cập nhật.
7. Đọc thời gian theo từng visual và mở rộng chi tiết sự kiện.
8. Dùng **Copy query** khi cần lấy DAX query của visual để điều tra sâu hơn.
9. Export kết quả nếu phiên bản hỗ trợ, hoặc ghi lại vào bảng theo dõi.
10. Dừng ghi và xóa bản ghi cũ trước kịch bản tiếp theo.

Nút **Refresh visuals** có thể yêu cầu visual chạy lại để thu thập thời gian. Thao tác này không đồng nghĩa đã xóa toàn bộ cache của Desktop, semantic model, gateway hoặc nguồn dữ liệu.

### 6.1. Hiểu các loại thời gian

Performance Analyzer có thể hiển thị các thành phần như:

| Thành phần | Ý nghĩa khi điều tra |
| --- | --- |
| DAX query | Thời gian thực thi truy vấn DAX cho visual |
| Direct query | Thời gian liên quan tới truy vấn nguồn khi model dùng DirectQuery |
| Visual display | Thời gian dựng và hiển thị visual sau khi có dữ liệu |
| Other | Thời gian cho các hoạt động khác không nằm trong các nhóm trên |

Không cộng máy móc thời gian của mọi visual để suy ra thời gian tải toàn trang. Các visual có thể chạy song song hoặc phụ thuộc lẫn nhau. Hãy ghi cả tổng thời gian thao tác quan sát được và chi tiết từng visual.

Nếu DAX query cao, kiểm tra measure, quan hệ, cardinality và lượng dữ liệu cần quét. Nếu Direct query cao, xem nguồn dữ liệu, gateway, mạng và truy vấn SQL. Nếu Visual display cao, xem số điểm dữ liệu, loại visual, nhãn, định dạng và lượng đối tượng cần dựng. Nếu Other cao, kiểm tra các thao tác nền và tương tác khác trong report.

## 7. Kịch bản PERF-OPEN-01: đo khi mở trang Tổng quan

### 7.1. Mục tiêu và điều kiện bắt đầu

Mục tiêu là đo thời gian từ lúc người dùng mở báo cáo đến khi các visual chính của trang Tổng quan sẵn sàng để đọc.

Điều kiện:

- Đã publish hoặc mở đúng phiên bản báo cáo cần kiểm thử.
- Không có slicer thử nghiệm còn sót lại.
- Filter mặc định được ghi rõ.
- Refresh model đã hoàn tất.
- Ghi nhận người dùng, role và trạng thái cache gần đúng.

### 7.2. Các bước thực hiện

1. Đóng report hoặc mở một phiên mới theo cách thống nhất.
2. Bắt đầu đồng hồ ở thời điểm người kiểm thử mở report.
3. Chờ Card, biểu đồ vùng, kênh và tháng hoàn tất hiển thị.
4. Dừng đồng hồ khi không còn visual chính nào đang tải và người dùng có thể tương tác.
5. Ghi thời gian mở trang đầu tiên.
6. Dùng Performance Analyzer ghi lại truy vấn/hiển thị của từng visual bằng thao tác refresh visuals hoặc điều hướng theo quy trình thống nhất.
7. Chạy lại để đo lần ấm cache và ghi riêng kết quả.

Thời gian mở report từ Service bao gồm cả các yếu tố như trình duyệt, tải report, xác thực, mạng và capacity. Performance Analyzer trong Desktop chủ yếu giúp phân tích thời gian theo visual; không xem hai số đo này là một chỉ số hoàn toàn giống nhau.

### 7.3. Kết quả mong đợi

- Không có visual lỗi hoặc hiển thị trạng thái tải vô hạn.
- Net Sales = 5.600.000 VND.
- Order Count = 12.
- Filter mặc định đúng như thiết kế.
- Ghi riêng thời gian mở đầu tiên và thời gian mở lại.

## 8. Kịch bản PERF-FILTER: đo khi chọn bộ lọc

### 8.1. Chọn một bộ lọc

1. Mở trang Tổng quan ở trạng thái mặc định.
2. Bắt đầu ghi Performance Analyzer.
3. Chọn Region = BAC trên slicer.
4. Chờ Card và các biểu đồ chịu tương tác hoàn tất.
5. Ghi thời gian từng visual cập nhật và thời gian phản hồi tổng thể quan sát được.
6. Xác nhận Net Sales = 1.900.000 VND và Order Count = 5.

### 8.2. Chọn kết hợp nhiều bộ lọc

1. Giữ Region = BAC.
2. Chọn thêm Channel = WEB.
3. Chờ visual cập nhật.
4. Ghi lại thời gian và xác nhận Net Sales = 950.000 VND, Order Count = 2.
5. Thêm khoảng ngày chỉ trong tháng 03/2026.
6. Xác nhận Net Sales = 450.000 VND và Order Count = 1.

### 8.3. Điều cần quan sát

- Visual nào được slicer tác động; visual nào được đặt Edit interactions = None.
- Một lựa chọn có làm nhiều visual truy vấn lại không.
- Visual có truy vấn lặp hoặc truy vấn lâu bất thường không.
- Filter kết hợp có làm số dòng giảm nhưng thời gian tăng mạnh không.
- Có visual nào hiển thị kết quả cũ hoặc không đồng bộ với Card không.

Không chỉ ghi thời gian của Card. Một slicer có thể làm Card phản hồi nhanh nhưng biểu đồ chi tiết hoặc bảng giao dịch trở thành nút thắt.

## 9. Kịch bản PERF-DETAIL: truy vấn trang chi tiết

### 9.1. Điều hướng sang trang Chi tiết

Thực hiện từ trạng thái Region = BAC và Channel = WEB:

1. Ghi nhận filter context hiện tại.
2. Dùng nút điều hướng hoặc drill-through theo đúng luồng người dùng.
3. Bắt đầu đo tại thời điểm kích hoạt điều hướng.
4. Chờ Table visual tải xong và có thể tương tác.
5. Ghi thời gian điều hướng, thời gian truy vấn của Table và các visual khác.
6. Xác nhận bảng chỉ có OD-001 và OD-009, tổng 950.000 VND.

Nếu dùng drill-through, xác nhận trường vùng/kênh được đưa vào Drill-through filters và tùy chọn giữ các bộ lọc khác được cấu hình đúng. Nếu dùng nút điều hướng thông thường, không mặc định rằng mọi filter context sẽ được truyền sang trang khác; cần kiểm tra trạng thái slicer đồng bộ, bookmark và filter page/report.

### 9.2. Truy vấn chi tiết theo tháng

Thêm bộ lọc tháng 03/2026 trong khi vẫn giữ BAC + WEB:

- Chỉ còn OD-009.
- Net Sales = 450.000 VND.
- Order Count = 1.

Ghi thời gian cập nhật của Table và các visual liên quan. Nếu bảng chi tiết tải chậm, kiểm tra số cột hiển thị, cột có cardinality cao, sort, conditional formatting và số dòng được trả về.

### 9.3. Giới hạn truy vấn chi tiết

- Yêu cầu người dùng chọn khoảng ngày hoặc nhóm dữ liệu trước khi mở chi tiết nếu nguồn lớn.
- Chỉ hiển thị các cột thực sự cần cho quyết định.
- Tránh thêm nhiều cột text dài hoặc cột có giá trị duy nhất cho từng dòng nếu không cần.
- Không đưa toàn bộ giao dịch lên trang đầu chỉ để người dùng tìm kiếm.
- Nếu nghiệp vụ cần xuất lượng dữ liệu lớn, dùng quy trình export hoặc truy vấn chuyên biệt đã được kiểm soát.

## 10. Ghi nhận và phân tích kết quả

### 10.1. Mẫu nhật ký kiểm thử

Ghi một dòng cho mỗi lần chạy:

| Trường | Ví dụ nội dung |
| --- | --- |
| Test ID | PERF-FILTER-02 |
| Report/build | Sales Overview v1.4 |
| Ngày giờ | 2026-03-12 10:30 |
| Nền tảng | Desktop hoặc Service |
| Kết nối | Import / DirectQuery / Composite |
| Cache | Lần đầu / chạy lại |
| Người dùng/role | Analyst / RLS role |
| Filter state | BAC + WEB |
| Hành động | Chọn Channel = WEB |
| Thời gian tổng quan sát được | Điền số đo thực tế |
| Visual chậm nhất | Tên visual |
| DAX query / Direct query | Điền thời gian theo analyzer |
| Visual display / Other | Điền thời gian theo analyzer |
| Kết quả dữ liệu | 950.000 VND; 2 giao dịch |
| Lỗi/ghi chú | Timeout, visual error hoặc không có |

Không ghi một con số duy nhất mà bỏ qua trạng thái cache, môi trường, role và filter state. Nếu thiếu các điều kiện này, kết quả giữa hai lần chạy khó so sánh.

### 10.2. Số lần chạy và cách tổng hợp

- Chạy mỗi kịch bản ít nhất 5 lần trong giai đoạn kiểm tra ban đầu.
- Ghi riêng lần chạy đầu và các lần chạy tiếp theo; không trộn cold-start và warm-cache vào một nhóm.
- Dùng median để mô tả mức điển hình khi số lần chạy còn ít.
- Nếu cần p95 đáng tin cậy, thu thập đủ nhiều mẫu (thường ít nhất vài chục lần) và giữ điều kiện đo ổn định.
- Ghi cả lần chạy lỗi hoặc timeout; không loại bỏ chỉ vì kết quả xấu.

Để so sánh trước/sau tối ưu, dùng cùng dữ liệu, cùng report state, cùng role, cùng capacity và cùng quy trình. Nếu một điều kiện thay đổi, ghi rõ và tránh quy toàn bộ chênh lệch cho thay đổi DAX.

### 10.3. Phân biệt cold và warm cache

Lần mở đầu tiên có thể chịu ảnh hưởng của tải report, xác thực, cache ứng dụng, cache semantic model hoặc cache nguồn. Lần chạy sau có thể nhanh hơn vì một số dữ liệu hoặc metadata đã được giữ trong cache.

Ghi rõ trạng thái:

- **Cold-start gần đúng:** phiên ứng dụng/trình duyệt mới theo quy trình thử đã định. Điều này không bảo đảm mọi cache phía Service hoặc nguồn đã bị xóa.
- **Warm-cache:** lặp lại cùng thao tác trong cùng môi trường sau khi lần đầu hoàn tất.

Nút Refresh visuals trong Performance Analyzer yêu cầu visual truy vấn/dựng lại nhưng không chứng minh cache ở mọi lớp đã được xóa. Nếu cần phép đo cold-cache thực sự, phải có quy trình kiểm soát cache phù hợp với quyền và kiến trúc của môi trường.

## 11. Tiêu chí chấp nhận và hướng điều tra nút thắt

### 11.1. Đặt ngưỡng theo nhu cầu người dùng

Nhóm BI cần thống nhất ngưỡng trước khi chạy. Ví dụ minh họa:

| Kịch bản | Ngưỡng mục tiêu ví dụ |
| --- | ---: |
| Mở trang Tổng quan | ≤ 8 giây |
| Chọn một slicer | ≤ 3 giây |
| Kết hợp hai slicer | ≤ 4 giây |
| Mở trang Chi tiết đã có filter | ≤ 5 giây |
| Visual chính không lỗi | 100% |
| Kết quả KPI khớp số kiểm soát | 100% |

Đây là ngưỡng minh họa cho một báo cáo nội bộ; nhóm cần hiệu chỉnh theo thiết bị, capacity, độ phức tạp dữ liệu và kỳ vọng người dùng. Có thể đặt SLO khác nhau cho Desktop và Service.

### 11.2. Dựa vào dấu hiệu để chọn hướng tối ưu

| Dấu hiệu | Khu vực cần điều tra |
| --- | --- |
| DAX query cao | Measure, iterator, filter context, quan hệ, cardinality, kích thước fact |
| Direct query cao | SQL/source query, index, gateway, network, concurrency tại nguồn |
| Visual display cao | Số điểm dữ liệu, số cột, loại visual, nhãn, định dạng, conditional formatting |
| Mở trang chậm nhưng từng visual không quá chậm | Số visual chạy đồng thời, tài nguyên máy/capacity, tải report và kết nối |
| Trang chi tiết chậm hơn nhiều | Bảng trả quá nhiều dòng/cột, sort hoặc truy vấn chi tiết thiếu điều kiện |
| Chỉ chậm với một role | RLS, quyền truy cập, đường truy vấn hoặc phân vùng dữ liệu theo role |

Tối ưu từng nguyên nhân có bằng chứng. Không xóa slicer hoặc bỏ measure nghiệp vụ chỉ để làm báo cáo nhanh hơn nếu điều đó làm thay đổi yêu cầu phân tích.

### 11.3. Kiểm tra hồi quy sau tối ưu

Sau khi thay đổi DAX, model hoặc visual:

1. Chạy lại PERF-OPEN-01.
2. Chạy lại PERF-FILTER-01 và PERF-FILTER-02.
3. Chạy lại PERF-DETAIL-01 và PERF-DETAIL-02.
4. Chạy PERF-RESET-01 để xác nhận trạng thái mặc định.
5. So sánh thời gian và kết quả KPI với baseline.
6. Xác nhận không có visual mới lỗi hoặc mất tương tác.

Một thay đổi chỉ được xem là cải thiện khi giảm thời gian trong điều kiện so sánh tương đương và vẫn giữ kết quả nghiệp vụ đúng.

## 12. Bài thực hành: lập kịch bản đo cho báo cáo bán hàng

**Tình huống:** nhóm BI có báo cáo hai trang Tổng quan và Chi tiết. Dữ liệu kiểm thử gồm 12 giao dịch ở phần 3 để đối chiếu số liệu; môi trường hiệu năng sử dụng một bản dữ liệu đại diện có quy mô gần hệ thống thật. Người dùng thường mở trang Tổng quan, chọn vùng/kênh rồi drill-through sang giao dịch.

**Yêu cầu:**

1. Tạo hai trang Tổng quan và Chi tiết cùng các measure `[Net Sales]`, `[Order Count]`.
2. Xác nhận số liệu toàn bộ, BAC, BAC + WEB và BAC + WEB + tháng 3 theo bảng kiểm soát.
3. Viết điều kiện bắt đầu/kết thúc cho PERF-OPEN-01.
4. Viết thao tác và kết quả mong đợi cho PERF-FILTER-01 và PERF-FILTER-02.
5. Viết thao tác và kết quả mong đợi cho PERF-DETAIL-01 và PERF-DETAIL-02.
6. Mở Performance Analyzer, ghi thời gian từng visual và lưu truy vấn DAX của visual chậm nhất.
7. Chạy mỗi kịch bản ít nhất 5 lần; tách lần đầu và warm-cache.
8. Điền nhật ký đo với nền tảng, kết nối, role, filter state và kết quả KPI.
9. So kết quả với ngưỡng do nhóm tự thống nhất; chỉ rõ visual hoặc thao tác cần điều tra.
10. Sau khi tối ưu một điểm, chạy lại toàn bộ luồng để kiểm tra hồi quy.

### 12.1. Phần tự đối chiếu

- PERF-OPEN-01: Net Sales **5.600.000 VND**, Order Count **12**.
- PERF-FILTER-01 (BAC): **1.900.000 VND**, **5** giao dịch.
- PERF-FILTER-02 (BAC + WEB): **950.000 VND**, **2** giao dịch.
- PERF-DETAIL-01: trang chi tiết có **2** giao dịch, tổng **950.000 VND**.
- PERF-DETAIL-02 (BAC + WEB + tháng 3): **450.000 VND**, **1** giao dịch.
- PERF-RESET-01: trở về **5.600.000 VND**, **12** giao dịch.
- Thời gian thực tế phải lấy từ môi trường chạy thử; không suy ra từ dữ liệu mẫu và không điền số giả định vào nhật ký.

**Ghi nhớ:** Một bài kiểm tra hiệu năng hữu ích mô phỏng đúng luồng người dùng: mở trang, thay đổi bộ lọc và truy vấn chi tiết. Xác nhận số liệu trước, đo thời gian sau; ghi rõ môi trường, cache, role và filter state; dùng Performance Analyzer để tìm visual chậm; chạy lặp lại và kiểm tra hồi quy sau tối ưu. Bộ dữ liệu nhỏ giúp xác nhận logic, còn kết luận hiệu năng phải dựa trên dữ liệu và môi trường đại diện.
