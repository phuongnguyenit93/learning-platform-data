# Xây dựng hướng dẫn đọc, lọc và diễn giải báo cáo

## Mục tiêu bài học

Một báo cáo BI chỉ tạo ra giá trị khi người dùng hiểu đúng thông tin và biết chuyển thông tin đó thành hành động. Dashboard có thể có KPI card, biểu đồ, bảng chi tiết và nhiều bộ lọc, nhưng người xem vẫn có thể kết luận sai nếu không biết chỉ số được tính như thế nào, dữ liệu cập nhật đến thời điểm nào, bộ lọc đang áp dụng ra sao hoặc một biểu đồ đang thể hiện tổng, trung bình hay tỷ lệ.

Hướng dẫn sử dụng báo cáo cần giúp người đọc trả lời ba câu hỏi: báo cáo đang nói về điều gì, tôi có thể thay đổi góc nhìn như thế nào và tôi nên diễn giải kết quả trong giới hạn nào. Tài liệu hướng dẫn tốt phải gắn với tác vụ thực tế của người dùng, dùng thuật ngữ nghiệp vụ, có ví dụ cụ thể và chỉ rõ những thao tác có thể làm thay đổi kết quả.

Bài học này hướng dẫn **xây dựng hướng dẫn đọc, lọc và diễn giải báo cáo**. Bạn sẽ xác định audience và mục tiêu sử dụng, giải thích bố cục và KPI, mô tả bộ lọc và tương tác, hướng dẫn drill-down, phân biệt grain và aggregation, diễn giải xu hướng và chênh lệch, nhận biết freshness và giới hạn dữ liệu, đồng thời tạo tài liệu hướng dẫn theo từng vai trò.

Sau bài học, bạn có thể:

- Xác định người dùng, quyết định và tác vụ mà báo cáo hỗ trợ.
- Viết phần giới thiệu giúp người đọc hiểu phạm vi và mục đích báo cáo.
- Giải thích KPI, đơn vị, kỳ thời gian, grain và quy tắc tổng hợp.
- Hướng dẫn sử dụng date filter, slicer, dropdown, search và cross-filter.
- Giải thích sự khác nhau giữa filter, highlight, drill-down và drill-through.
- Hướng dẫn đọc KPI card, trend chart, bar chart, table và variance.
- Diễn giải kết quả có xét đến mục tiêu, kỳ so sánh, seasonality và dữ liệu chưa đầy đủ.
- Nhận biết freshness, data quality warning và giới hạn của nguồn.
- Viết hướng dẫn cho Power BI, Tableau, Looker, Looker Studio và Excel.
- Thiết kế hướng dẫn dễ tìm, dễ đọc, có khả năng tiếp cận.
- Kiểm tra hướng dẫn bằng các tác vụ thực tế của người dùng.
- Cập nhật tài liệu khi KPI, filter, layout hoặc quyền truy cập thay đổi.

Bài thuộc chương **Tiếp nhận sử dụng** của module **BUSINESS_INTELLIGENCE**: xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh, chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo.

> **Tình huống minh họa:** Sales Performance Dashboard có KPI Net Revenue, Completed Orders và Target Attainment; người dùng có thể lọc Date, Region và Channel. Sales Director xem toàn quốc, còn Regional Manager chỉ xem khu vực được phân quyền. Hướng dẫn phải giúp cả hai nhóm biết đọc KPI, thay đổi bộ lọc, so sánh đúng kỳ và không nhầm dữ liệu đang cập nhật với dữ liệu đã hoàn tất.

## 1. Bắt đầu từ người dùng và tác vụ

### 1.1. Xác định audience

Một báo cáo có thể phục vụ nhiều nhóm với mức độ chi tiết khác nhau:

| Nhóm người dùng | Câu hỏi thường gặp | Hướng dẫn cần nhấn mạnh |
|---|---|---|
| Executive | Kết quả đang tốt hay xấu? Cần quyết định gì? | KPI tổng quan, xu hướng, mục tiêu, ngoại lệ |
| Manager | Nhóm hoặc khu vực nào cần chú ý? | Filter, so sánh, phân rã theo dimension |
| Analyst | Điều gì tạo ra biến động? | Drill-down, grain, chi tiết và giới hạn |
| Operational user | Trường hợp nào cần xử lý ngay? | Bảng chi tiết, trạng thái, sort và export |
| Finance reviewer | Số liệu có đúng kỳ và đúng định nghĩa? | Metric definition, date basis, reconciliation |

Không nên viết một tài liệu dài chứa mọi thao tác cho mọi người nếu mỗi nhóm có tác vụ khác nhau. Có thể có phần hướng dẫn chung và các mục riêng theo vai trò.

### 1.2. Viết mục tiêu sử dụng

Mục tiêu nên mô tả hành động, không chỉ tên báo cáo.

Ví dụ chưa rõ: “Báo cáo doanh thu”.

Ví dụ rõ hơn: “Giúp Sales Director xác định khu vực có Net Revenue thấp hơn mục tiêu trong kỳ, xem xu hướng so với kỳ tương đương và ưu tiên trao đổi với Regional Manager”.

Mục tiêu rõ giúp quyết định nội dung nào cần giải thích và nội dung nào có thể để ở phần tham khảo.

### 1.3. Xây dựng task list

Liệt kê những việc người dùng cần thực hiện:

- Mở báo cáo và xác định phạm vi dữ liệu.
- Chọn kỳ thời gian.
- Chọn Region hoặc Channel.
- Đọc KPI tổng quan.
- So sánh với target hoặc kỳ trước.
- Tìm nhóm đóng góp vào chênh lệch.
- Mở chi tiết giao dịch nếu có quyền.
- Xuất dữ liệu được phép.
- Kiểm tra freshness trước khi sử dụng trong cuộc họp.

Mỗi task quan trọng cần có hướng dẫn, kết quả mong đợi và lưu ý.

### 1.4. Phân biệt tác vụ phổ biến và tác vụ nâng cao

Đưa thao tác thường dùng lên trước. Các thao tác nâng cao như tạo calculated field, chỉnh model hoặc sửa connection không thuộc hướng dẫn viewer nếu người dùng không có quyền thực hiện.

## 2. Cấu trúc một hướng dẫn đọc báo cáo

### 2.1. Phần mở đầu

Nên nêu:

- Tên báo cáo.
- Mục đích và quyết định hỗ trợ.
- Đối tượng sử dụng.
- Phạm vi dữ liệu và thời gian.
- Owner và kênh hỗ trợ.
- Link tới glossary hoặc metric catalogue.
- Ngày cập nhật hướng dẫn và phiên bản báo cáo.

### 2.2. Bản đồ bố cục

Giải thích các khu vực trên trang:

1. Header: tên báo cáo, thời điểm dữ liệu và phạm vi.
2. Filter panel: kỳ thời gian, Region, Channel hoặc các lựa chọn khác.
3. KPI summary: kết quả chính.
4. Trend section: diễn biến theo thời gian.
5. Breakdown: phân tích theo dimension.
6. Detail table: các dòng chi tiết.
7. Footer/help: định nghĩa, nguồn, owner và ghi chú.

Tên và vị trí thực tế phải khớp giao diện hiện tại. Không mô tả nút hoặc menu không tồn tại trong report.

### 2.3. Sử dụng ảnh chụp màn hình

Ảnh minh họa nên:

- Chụp từ đúng phiên bản report.
- Dùng dữ liệu mẫu hoặc đã được phép chia sẻ.
- Đánh số vùng và chú giải.
- Không để lộ thông tin cá nhân hoặc dữ liệu nhạy cảm.
- Có caption giải thích người dùng cần nhìn vào đâu.
- Được cập nhật khi giao diện thay đổi.

Ảnh chụp không thay thế mô tả bằng văn bản. Người dùng dùng screen reader hoặc không xem được ảnh vẫn cần hiểu thao tác.

### 2.4. Cấu trúc hướng dẫn theo tác vụ

Một hướng dẫn ngắn nên có mẫu:

- Mục đích: bạn muốn trả lời câu hỏi nào?
- Trước khi bắt đầu: quyền và phạm vi cần có.
- Các bước: thao tác theo thứ tự.
- Kết quả mong đợi: giao diện hoặc số liệu thay đổi ra sao?
- Lưu ý: lỗi thường gặp hoặc giới hạn.
- Tiếp theo: cách đào sâu hoặc nơi yêu cầu hỗ trợ.

## 3. Hướng dẫn đọc KPI và thẻ chỉ số

### 3.1. Không đọc số mà bỏ qua định nghĩa

Mỗi KPI cần được giải thích bằng ngôn ngữ nghiệp vụ:

- KPI đo điều gì?
- Đơn vị là gì?
- Kỳ dữ liệu là gì?
- Grain nguồn và grain hiển thị?
- Công thức hoặc quy tắc tính?
- Bao gồm và loại trừ những trạng thái nào?
- Nguồn và owner là ai?

Ví dụ Net Revenue có thể được định nghĩa là giá trị bán hàng sau discount và refund theo chính sách Finance. Không tự suy ra rằng Net Revenue là tiền đã thu hoặc giá trị hóa đơn.

### 3.2. Hướng dẫn đọc KPI card

KPI card thường có:

- Giá trị hiện tại.
- Nhãn và đơn vị.
- So sánh với target hoặc kỳ trước.
- Mức thay đổi tuyệt đối hoặc phần trăm.
- Màu/trạng thái.
- Kỳ thời gian đang áp dụng.

Người hướng dẫn cần giải thích rõ số chính là gì, con số phụ so sánh với mốc nào và màu sắc biểu thị điều gì.

Ví dụ:

| Thành phần | Giá trị minh họa | Cách đọc |
|---|---:|---|
| Net Revenue | 12,5 tỷ VND | Doanh thu thuần trong kỳ lọc |
| Target Revenue | 14,0 tỷ VND | Mục tiêu cùng phạm vi và kỳ |
| Target Attainment | 89,3% | Net Revenue chia Target Revenue |
| Gap to Target | -1,5 tỷ VND | Net Revenue thấp hơn mục tiêu |

Nếu dashboard hiển thị phần trăm tăng trưởng, hướng dẫn phải nêu rõ kỳ gốc và công thức. Không để người dùng đoán màu xanh luôn là tốt hoặc màu đỏ luôn là xấu; với chi phí, tồn kho hoặc tỷ lệ lỗi, chiều tốt/xấu có thể khác.

### 3.3. Đọc đơn vị và định dạng

Giải thích:

- VND, USD hoặc currency khác.
- Đồng, nghìn, triệu hay tỷ.
- Số lượng, phần trăm, ngày hoặc giờ.
- Làm tròn và số chữ số thập phân.
- Dấu âm, dấu ngoặc và giá trị null.
- Quy tắc chuyển đổi tiền tệ nếu có.

Ví dụ 12,5 tỷ VND không đồng nghĩa 12,5 triệu VND. Đơn vị cần xuất hiện trên card hoặc trong chú giải, không chỉ nằm trong tài liệu dài.

### 3.4. Giá trị rỗng và không áp dụng

Phân biệt:

- 0: có dữ liệu và giá trị bằng 0.
- Blank/NULL: không có giá trị hoặc chưa tính được.
- N/A: phép tính không áp dụng.
- Suppressed: bị ẩn theo chính sách.
- Pending: chưa hoàn tất cập nhật.

Không hướng dẫn người dùng coi mọi ô trống là số 0.

## 4. Hướng dẫn đọc biểu đồ và bảng

### 4.1. Trend chart

Khi đọc biểu đồ theo thời gian, kiểm tra:

- Trục thời gian và mức hạt: ngày, tuần, tháng hay quý.
- Trục giá trị và đơn vị.
- Khoảng thời gian đang lọc.
- Điểm dữ liệu thiếu.
- Đường target hoặc benchmark.
- Kỳ hiện tại đã hoàn tất hay chưa.

Nếu tháng hiện tại mới đi qua 15 ngày, không so trực tiếp doanh thu month-to-date với toàn bộ tháng trước mà không chuẩn hóa kỳ so sánh.

### 4.2. Bar chart

Hướng dẫn người dùng:

- Đọc tên dimension trên trục.
- Kiểm tra thứ tự sort.
- Xem đơn vị trên trục giá trị.
- Phân biệt bar tuyệt đối và bar tỷ trọng.
- Xác nhận filter đang áp dụng.
- Kiểm tra có Top N hoặc giới hạn số nhóm không.

Nếu biểu đồ chỉ hiển thị Top 10 Region, tổng các cột không đại diện cho toàn bộ doanh thu.

### 4.3. Stacked chart

Biểu đồ stacked giúp xem tổng và thành phần. Người dùng cần biết:

- Chiều cao tổng thể hiện đại lượng nào.
- Màu sắc đại diện nhóm nào.
- Các thành phần có cùng đơn vị không.
- Nhóm nào bị loại khỏi chart.
- Tỷ trọng có được chuẩn hóa về 100% hay không.

Không so sánh độ cao một segment giữa các cột nếu tổng mỗi cột khác nhau mà không xét tỷ trọng.

### 4.4. Table và matrix

Giải thích:

- Mỗi dòng đại diện cho một đối tượng hoặc grain nào.
- Cột nào là dimension, cột nào là measure.
- Tổng/subtotal được tính ra sao.
- Sort và pagination có thể thay đổi thứ tự hiển thị.
- Có cột bị ẩn hoặc dữ liệu bị mask không.
- Export có bao gồm tất cả dòng hay chỉ phần đang hiển thị.

### 4.5. KPI trend và variance

Khi đọc variance, phải xác định:

- Actual so với Target hay Previous Period?
- Chênh lệch tuyệt đối hay phần trăm?
- Chiều tốt/xấu của KPI.
- Target có được phân bổ cùng grain không?
- Kỳ so sánh đã hoàn tất chưa?

Ví dụ Actual thấp hơn target 1,5 tỷ là gap âm. Điều đó không tự giải thích nguyên nhân; cần drill-down theo Region, Channel, Product hoặc các driver phù hợp.

## 5. Hướng dẫn sử dụng bộ lọc

### 5.1. Date filter

Giải thích:

- Bộ lọc chọn một ngày, khoảng ngày hay relative period.
- Ngày bắt đầu và kết thúc có được bao gồm không.
- Timezone được dùng.
- Date field là Order Date, Ship Date hay Accounting Date.
- Kỳ mặc định là gì.
- Cách reset về phạm vi mặc định.

Không chỉ viết “chọn ngày cần xem”. Phải nói rõ chọn ngày nào sẽ ảnh hưởng KPI nào và ngày đó đại diện cho sự kiện gì.

### 5.2. Single-select và multi-select

- Single-select: chỉ chọn một giá trị.
- Multi-select: chọn nhiều giá trị cùng lúc.
- Select all: áp dụng toàn bộ giá trị được phép.
- Search: tìm giá trị trong danh sách.
- Include/exclude: thêm hoặc loại một nhóm nếu report hỗ trợ.

Hướng dẫn phải nói rõ lựa chọn có thay thế filter cũ hay bổ sung vào filter hiện tại.

### 5.3. Filter hierarchy

Ví dụ hierarchy Region → Province → Store:

1. Chọn Region.
2. Danh sách Province thu hẹp theo Region.
3. Chọn Province.
4. Store chỉ hiển thị các cửa hàng thuộc Province đó.

Nếu report dùng cascading filter, cần giải thích thứ tự chọn và cách xóa lựa chọn cấp dưới khi đổi cấp trên.

### 5.4. Filter mặc định và trạng thái lưu

Người dùng cần biết:

- Report mở với filter mặc định nào.
- Có lưu trạng thái filter theo cá nhân không.
- Bookmark hoặc saved view có giữ lựa chọn không.
- Mở link chia sẻ có giữ filter của người gửi không.
- Reset có xóa mọi lựa chọn hay chỉ filter trên trang.

Không giả định mọi công cụ BI có hành vi lưu filter giống nhau.

### 5.5. Filter interaction

Một lựa chọn có thể ảnh hưởng nhiều visual. Hướng dẫn cần nêu:

- Visual nào cross-filter visual khác.
- Visual nào chỉ highlight.
- Visual nào không bị ảnh hưởng.
- Có filter ở page, report hoặc data source level không.
- Bộ lọc nào không thể thay đổi do quyền hoặc thiết kế.

Ví dụ chọn một cột Region trên bar chart có thể lọc KPI card và detail table. Nếu người dùng không biết, họ có thể nghĩ số tổng đã thay đổi do dữ liệu mới.

## 6. Drill-down, drill-through và tương tác

### 6.1. Drill-down

Drill-down chuyển từ mức tổng hợp sang mức chi tiết hơn trong cùng hierarchy, ví dụ Year → Quarter → Month → Day.

Giải thích cách mở cấp tiếp theo, quay lên cấp trước và xác định cấp hiện tại đang xem.

### 6.2. Drill-through

Drill-through mở một trang hoặc báo cáo chi tiết theo ngữ cảnh được chọn, ví dụ từ Region đến danh sách đơn hàng.

Hướng dẫn cần nêu:

- Chọn đối tượng nào trước.
- Cách mở trang chi tiết.
- Những filter nào được truyền theo.
- Cách quay lại.
- Quyền nào cần có.
- Dữ liệu chi tiết có thể bị giới hạn hoặc masking không.

### 6.3. Cross-filter và highlight

Cross-filter làm các visual khác tính lại theo lựa chọn. Highlight chỉ nhấn phần liên quan trong visual khác nhưng có thể vẫn giữ nền tổng.

Người dùng cần biết hai hành vi này khác nhau để tránh hiểu nhầm giá trị đã được lọc hoàn toàn.

### 6.4. Tooltip

Tooltip có thể cung cấp metric bổ sung, định nghĩa hoặc ngữ cảnh. Nêu cách mở tooltip và giải thích rằng nội dung tooltip có thể chỉ là một lát cắt của điểm dữ liệu đang trỏ tới.

### 6.5. Reset và quay lại trạng thái ban đầu

Hướng dẫn cách:

- Clear một filter.
- Reset toàn bộ filter.
- Quay lại bookmark.
- Trở về trang overview.
- Đóng drill-through.
- Mở lại report ở trạng thái mặc định.

Đưa các thao tác phục hồi trạng thái lên gần phần hướng dẫn filter để người dùng dễ tìm.

## 7. Diễn giải xu hướng và so sánh

### 7.1. Đọc biến động theo thời gian

Khi KPI tăng hoặc giảm, kiểm tra:

1. Kỳ hiện tại đã đầy đủ chưa?
2. Kỳ so sánh có cùng độ dài không?
3. Có ngày nghỉ, mùa vụ hoặc chiến dịch đặc biệt không?
4. Có thay đổi định nghĩa metric không?
5. Có late-arriving data hoặc restatement không?
6. Filter và timezone có giống nhau không?

Không kết luận hiệu quả tăng/giảm chỉ từ hai con số nếu kỳ dữ liệu không tương đương.

### 7.2. Absolute change và percentage change

Absolute change = Current − Previous.

Percentage change = (Current − Previous) / Previous × 100%, khi Previous khác 0 và phép so sánh có ý nghĩa.

Ví dụ doanh thu tăng từ 11,8 tỷ lên 12,5 tỷ:

- Chênh lệch tuyệt đối: 0,7 tỷ.
- Tăng trưởng xấp xỉ 5,9%.

Nếu kỳ trước bằng 0, phần trăm tăng trưởng không xác định theo công thức thông thường. Báo cáo nên hiển thị N/A hoặc cách diễn giải đã được thống nhất.

### 7.3. Actual versus target

Tách ba câu hỏi:

- Actual là bao nhiêu?
- Target là bao nhiêu?
- Gap và attainment là bao nhiêu?

Target Attainment = Actual / Target × 100%, nếu Target khác 0.

Không suy luận rằng đạt 89% mục tiêu nghĩa là kết quả giảm 11% so với kỳ trước. Đây là hai phép so sánh khác nhau.

### 7.4. Đọc contribution và mix

Khi phân tích đóng góp theo Region hoặc Channel:

- Tổng contribution có khớp total không?
- Có nhóm Other hoặc Unknown không?
- Các nhóm có loại trừ lẫn nhau không?
- Dimension có bị thiếu hoặc mapping sai không?
- Tỷ trọng đang tính trên tổng nào?

Một Channel có tỷ trọng cao không nhất thiết có tăng trưởng cao. Contribution và growth trả lời hai câu hỏi khác nhau.

### 7.5. Tránh nhầm tương quan với nguyên nhân

Dashboard có thể cho thấy doanh thu giảm cùng thời điểm chi phí quảng cáo giảm. Điều này không đủ chứng minh chi phí quảng cáo là nguyên nhân. Cần thêm phân tích, kiểm tra các yếu tố khác và kiến thức nghiệp vụ trước khi kết luận nhân quả.

## 8. Đọc freshness, chất lượng và giới hạn dữ liệu

### 8.1. Data-as-of và refresh time

Giải thích rõ:

- Data As Of: dữ liệu được xác nhận đầy đủ đến thời điểm nào.
- Last Successful Batch: batch thành công gần nhất hoàn tất khi nào.
- Model Refresh: model hoặc extract được làm mới lúc nào.
- Report Opened/Query Time: báo cáo được mở hoặc truy vấn lúc nào.

Các mốc này không thay thế lẫn nhau. Dashboard vừa mở không có nghĩa nguồn đã được cập nhật đến thời điểm đó.

### 8.2. Freshness status

Hướng dẫn ý nghĩa nhãn theo SLA của report, ví dụ:

| Trạng thái | Ý nghĩa cho người dùng |
|---|---|
| FRESH | Trong ngưỡng cập nhật đã cam kết |
| AGING | Sắp vượt ngưỡng; thận trọng khi dùng |
| STALE | Quá hạn; kiểm tra trước khi ra quyết định |
| UNKNOWN | Không xác định được watermark |
| PARTIAL | Một phần nguồn hoặc bước xử lý chưa hoàn tất |

Nếu report có trạng thái khác, phải dùng đúng định nghĩa trong tài liệu vận hành.

### 8.3. Data quality warning

Giải thích cảnh báo như:

- Thiếu dữ liệu ở một nguồn.
- Có bản ghi chưa được phân loại.
- Kỳ đang được restate.
- Một dimension có giá trị Unknown.
- Số liệu đang chờ đối soát.
- Một phần dữ liệu bị loại theo policy.

Người dùng cần biết cảnh báo ảnh hưởng KPI hoặc trang nào và có được phép dùng số liệu cho mục đích hiện tại không.

### 8.4. Known limitations

Ghi các giới hạn như:

- Dữ liệu lịch sử chỉ có từ một ngày nhất định.
- Một số nguồn cập nhật hàng ngày, không phải realtime.
- Target chỉ có ở cấp tháng và Region.
- Dữ liệu khách hàng chi tiết bị giới hạn theo quyền.
- Currency conversion dùng tỷ giá theo ngày chốt.
- Một số visual chỉ hiển thị Top N.

Hướng dẫn nên nêu cách xử lý hoặc kênh hỏi khi giới hạn ảnh hưởng câu hỏi của người dùng.

## 9. Quyền truy cập và chia sẻ báo cáo

### 9.1. Report permission và data permission

Người dùng có thể được quyền mở report nhưng chỉ thấy một phần dữ liệu theo RLS. Ngược lại, quyền truy cập nguồn không tự động đồng nghĩa người đó có quyền xem mọi report.

Giải thích rõ:

- Ai có thể xem report.
- Ai có thể chỉnh sửa hoặc chia sẻ.
- Dữ liệu được lọc theo user/group nào.
- Export/download có được phép không.
- Drill-through có thể hiển thị trường nào.
- Ai phê duyệt quyền bổ sung.

### 9.2. Row-Level Security

Nếu Regional Manager chỉ xem Region được gán, hướng dẫn nên cho biết họ sẽ thấy dữ liệu trong phạm vi nào và cần liên hệ ai khi phân quyền sai.

Không hướng dẫn người dùng tìm cách bỏ RLS hoặc dùng tài khoản người khác để xem dữ liệu ngoài quyền.

### 9.3. Chia sẻ link và export

Nêu:

- Cách chia sẻ report theo nhóm được phép.
- Khác biệt giữa chia sẻ link và cấp quyền.
- Quy tắc export PDF/Excel/CSV.
- Cách xử lý file tải xuống.
- Không gửi file chứa dữ liệu nhạy cảm qua kênh chưa được duyệt.
- Bản export có thể cũ hơn report hiện tại.

## 10. Hướng dẫn theo công cụ BI

### 10.1. Power BI

Hướng dẫn người dùng:

- Dùng slicer và filter pane.
- Phân biệt visual-level, page-level và report-level filters.
- Dùng drill-down, drill-through và tooltip.
- Reset về trạng thái mặc định.
- Đọc KPI card và conditional formatting.
- Kiểm tra thông tin refresh hoặc Data As Of được công bố trong report.
- Dùng Analyze/Export theo quyền được cấp.
- Kiểm tra role khi report sử dụng RLS.

Tên nút và vị trí menu có thể thay đổi theo phiên bản Power BI và giao diện web/desktop. Hướng dẫn phải chụp đúng môi trường mà người dùng sử dụng.

### 10.2. Tableau

Hướng dẫn người dùng:

- Dùng filter card và quick filter.
- Chọn single value hoặc multiple values.
- Dùng hierarchy drill-down.
- Dùng highlight và filter actions.
- Đọc tooltip và View Data theo quyền.
- Dùng dashboard reset hoặc revert nếu workbook hỗ trợ.
- Hiểu khác biệt giữa live connection và extract.
- Kiểm tra thông tin extract refresh/data freshness.

Nếu workbook có dashboard action tùy chỉnh, mô tả hành vi thực tế thay vì giả định mọi chart đều filter lẫn nhau.

### 10.3. Looker

Hướng dẫn người dùng:

- Chọn Explore và field phù hợp.
- Dùng filters và custom filters theo quyền.
- Xác định dimension, measure và timeframe.
- Chạy query và đọc kết quả theo limit.
- Dùng pivot, sort và drill vào chi tiết nếu được phép.
- Lưu Look hoặc dashboard theo quyền.
- Phân biệt query result với dữ liệu nguồn mới nhất.
- Đọc mô tả metric và field trong semantic layer.

Không hướng dẫn người dùng cộng measure non-additive hoặc thay đổi logic metric bằng thao tác Explore không được phê duyệt.

### 10.4. Looker Studio

Hướng dẫn người dùng:

- Sử dụng date range control.
- Chọn dropdown/list control.
- Hiểu filter áp dụng cho một chart, một page hay toàn report.
- Dùng cross-filter nếu chart hỗ trợ.
- Reset control và date range.
- Đọc scorecard, chart và table.
- Hiểu freshness/cache của connector.
- Kiểm tra quyền report và data source.

Cần giải thích rõ report có dùng Owner's credentials hay Viewer's credentials nếu điều này ảnh hưởng phạm vi dữ liệu.

### 10.5. Excel

Hướng dẫn người dùng:

- Dùng Table filter và Sort.
- Dùng slicer cho PivotTable/PivotChart.
- Dùng Timeline cho trường ngày nếu có.
- Phân biệt filter ở bảng nguồn với filter trong PivotTable.
- Refresh query, PivotTable hoặc Data Model theo hướng dẫn.
- Đọc subtotal và grand total.
- Kiểm tra trạng thái refresh và thời điểm nguồn dữ liệu.
- Tránh sửa trực tiếp vùng dữ liệu được Power Query tạo ra nếu quy trình yêu cầu refresh lại.

Workbook có thể chứa snapshot hoặc cache cũ. Người dùng cần biết lúc nào phải refresh và cách xác nhận dữ liệu đã cập nhật.

## 11. Ví dụ diễn giải Sales Performance Dashboard

### 11.1. Bối cảnh

Người dùng chọn kỳ 01–15/12/2026, Region North và tất cả Channel. Dashboard hiển thị:

- Net Revenue: 12,5 tỷ VND.
- Target Revenue cùng kỳ: 14,0 tỷ VND.
- Target Attainment: 89,3%.
- Net Revenue kỳ so sánh tương đương: 11,8 tỷ VND.
- Data As Of: 15/12/2026 08:00 ICT.
- Freshness: FRESH theo SLA 2 giờ.

Các số liệu là dữ kiện giả lập cho bài học. Hướng dẫn cần nói rõ target đã được phân bổ cho cùng khoảng 01–15/12; nếu target là cả tháng thì phép so sánh này không hợp lệ.

### 11.2. Diễn giải

- Net Revenue hiện tại là 12,5 tỷ VND.
- So với target 14,0 tỷ, gap là âm 1,5 tỷ.
- Target Attainment là khoảng 89,3%.
- So với kỳ tương đương 11,8 tỷ, doanh thu tăng 0,7 tỷ, tương đương khoảng 5,9%.
- Doanh thu tăng so với kỳ trước nhưng vẫn thấp hơn mục tiêu.

Hai kết luận cuối không mâu thuẫn vì một kết quả so với kỳ trước, kết quả còn lại so với target.

### 11.3. Các bước lọc và đào sâu

1. Chọn Date range 01–15/12/2026.
2. Chọn Region North.
3. Để Channel ở All.
4. Đọc Net Revenue, Target và Attainment.
5. So sánh với kỳ tương đương.
6. Chọn từng Channel để xem đóng góp.
7. Drill-down theo Product hoặc Sales Team nếu có.
8. Kiểm tra Data As Of và freshness trước khi trích dẫn số liệu.

### 11.4. Những điều không nên kết luận

- Không kết luận doanh thu giảm; số liệu ví dụ đang tăng so với kỳ tương đương.
- Không kết luận đã đạt mục tiêu; attainment mới 89,3%.
- Không kết luận một Channel gây ra gap nếu chưa xem breakdown và kiểm tra mix.
- Không gọi số liệu là realtime; report chỉ xác nhận dữ liệu đến 08:00 ICT.
- Không suy rộng kết quả Region North thành kết quả toàn quốc.

## 12. Viết hướng dẫn theo tác vụ

### 12.1. Mẫu hướng dẫn ngắn

Một hướng dẫn task-based nên gồm:

**Tên tác vụ:** So sánh doanh thu theo Region.

**Mục đích:** Xác định khu vực có Net Revenue thấp hơn target.

**Trước khi bắt đầu:** Mở Sales Performance Dashboard bằng tài khoản được cấp quyền.

**Các bước:**
1. Chọn date range cần phân tích.
2. Chọn Region hoặc All Regions.
3. Giữ Channel ở All nếu muốn xem tổng.
4. Đọc Net Revenue, Target Revenue và Target Attainment.
5. Chọn Region trên chart để xem breakdown.
6. Kiểm tra Data As Of trước khi dùng số liệu.

**Kết quả mong đợi:** KPI và các visual liên quan được lọc theo phạm vi đã chọn.

**Lưu ý:** Nếu target không cùng kỳ hoặc freshness không đạt SLA, không dùng tỷ lệ attainment như kết quả chính thức.

**Hỗ trợ:** Liên hệ report owner hoặc kênh hỗ trợ BI.

### 12.2. Dùng ngôn ngữ hướng hành động

Nên viết:

- “Chọn Region North để lọc toàn bộ trang theo khu vực North.”
- “Chọn Reset để trở về phạm vi mặc định.”
- “Đọc nhãn Data As Of trước khi trích số vào cuộc họp.”

Tránh viết:

- “Thao tác với filter phù hợp.”
- “Phân tích dữ liệu như mong muốn.”
- “Chọn các trường liên quan.”

Người dùng cần biết chính xác thao tác và kết quả mong đợi.

### 12.3. Hướng dẫn lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| KPI thay đổi sau khi chọn chart | Cross-filter đang hoạt động | Kiểm tra selection và reset |
| Không thấy một Region | RLS hoặc filter khác | Kiểm tra quyền và filter đang áp dụng |
| Tổng khác tổng các dòng | Grain hoặc aggregation | Đọc metric definition và subtotal rule |
| Không có dữ liệu | Kỳ lọc, quyền hoặc nguồn chưa có dữ liệu | Kiểm tra date range, access và freshness |
| Export khác dashboard | Export scope, filter hoặc cache | Kiểm tra filter và thời điểm export |
| Số liệu cũ | Cache hoặc refresh chưa hoàn tất | Kiểm tra Data As Of và refresh status |

Không khẳng định một nguyên nhân duy nhất khi chưa điều tra. Bảng chỉ đưa ra hướng kiểm tra đầu tiên.

## 13. Khả năng tiếp cận và trải nghiệm đọc

### 13.1. Dùng chữ bên cạnh màu

Không chỉ dùng màu xanh, vàng, đỏ để giải thích trạng thái. Kèm nhãn như Đúng hạn, Sắp quá hạn hoặc Quá hạn.

### 13.2. Tên và chú giải rõ nghĩa

- Dùng tên KPI theo glossary.
- Ghi đơn vị và currency.
- Không dùng acronym chưa giải thích.
- Chú giải màu nhất quán.
- Tránh viết tắt khó hiểu.
- Dùng định dạng số nhất quán.

### 13.3. Nội dung ảnh và điều khiển

- Ảnh có caption và mô tả.
- Các bước không chỉ phụ thuộc màu sắc hoặc vị trí.
- Có hướng dẫn bàn phím nếu nền tảng hỗ trợ.
- Bảng có header rõ.
- Không dùng chữ quá nhỏ.
- Trạng thái lỗi có mô tả và hành động tiếp theo.

### 13.4. Ngôn ngữ phù hợp

Viết theo thuật ngữ người dùng hiểu. Nếu cần dùng từ kỹ thuật như grain, drill-through hoặc semantic model, giải thích lần đầu và liên kết tới glossary.

## 14. Kiểm thử hướng dẫn với người dùng

### 14.1. Task-based usability test

Chọn người đại diện audience và yêu cầu họ thực hiện tác vụ mà không được hướng dẫn miệng từng bước.

Ví dụ:

- Tìm Net Revenue của Region North trong nửa đầu tháng.
- Xác định chênh lệch so với target.
- Tìm Channel đóng góp lớn nhất.
- Kiểm tra dữ liệu đã cập nhật đến lúc nào.
- Quay lại trạng thái filter ban đầu.

Quan sát nơi người dùng dừng lại, hiểu sai hoặc cần hỏi.

### 14.2. Tiêu chí đánh giá

Có thể đo:

- Task completion rate.
- Thời gian hoàn thành.
- Số lần thao tác sai.
- Số câu hỏi cần trợ giúp.
- Tỷ lệ hiểu đúng KPI.
- Tỷ lệ chọn đúng kỳ so sánh.
- Khả năng nhận biết freshness warning.

Không đánh giá hướng dẫn chỉ bằng việc người viết tự đọc thấy rõ ràng.

### 14.3. Cập nhật sau kiểm thử

Ghi nhận:

- Câu nào gây hiểu nhầm.
- Ảnh nào đã lỗi thời.
- Tên filter có khác giao diện.
- Bước nào thiếu kết quả mong đợi.
- KPI nào cần giải thích thêm.
- User role nào chưa được hướng dẫn.
- Lỗi nào thuộc report chứ không phải tài liệu.

Sửa hướng dẫn và kiểm tra lại task quan trọng.

## 15. Quản lý và duy trì tài liệu hướng dẫn

### 15.1. Owner và version

Mỗi hướng dẫn cần có:

- Report ID và tên.
- Audience.
- Owner.
- Version.
- Ngày cập nhật.
- Phiên bản report tương ứng.
- Link glossary và support.
- Trạng thái Draft, Reviewed, Published hoặc Deprecated.

### 15.2. Khi nào cần cập nhật?

Cập nhật hướng dẫn khi:

- KPI hoặc công thức thay đổi.
- Thêm, xóa hoặc đổi tên filter.
- Layout và interaction thay đổi.
- Quyền truy cập hoặc RLS thay đổi.
- Freshness SLA hoặc nguồn dữ liệu thay đổi.
- Nền tảng thay đổi vị trí điều khiển.
- Người dùng phản ánh hướng dẫn khó hiểu.

### 15.3. Source of truth

Đặt tài liệu ở nơi người dùng có thể tìm và truy cập theo quyền. Tránh nhiều bản PDF hoặc file đính kèm khác nhau cùng được xem là bản chính thức.

Nếu xuất PDF, ghi version và link về bản hướng dẫn gốc.

### 15.4. Theo dõi mức độ sử dụng

Có thể theo dõi:

- Số lượt mở hướng dẫn.
- Tỷ lệ task hoàn thành.
- Câu hỏi lặp lại.
- Ticket do hiểu nhầm KPI hoặc filter.
- Tỷ lệ người dùng tự giải quyết tác vụ.
- Feedback và mức độ hài lòng.

Mục tiêu là giảm thời gian tìm hiểu và lỗi diễn giải, không phải chỉ tăng lượt xem tài liệu.

## 16. Checklist xây dựng hướng dẫn

### Nội dung

- [ ] Mục đích và audience được xác định.
- [ ] Các tác vụ chính được liệt kê.
- [ ] Bố cục report có giải thích.
- [ ] KPI có định nghĩa, đơn vị, grain và owner.
- [ ] Date field và kỳ so sánh được mô tả.
- [ ] Filter và interaction được hướng dẫn.
- [ ] Drill-down, drill-through và reset được giải thích.
- [ ] Freshness và data quality warning được nêu.
- [ ] Known limitations và support contact có sẵn.

### Tính chính xác

- [ ] Ảnh chụp đúng phiên bản report.
- [ ] Tên control khớp giao diện.
- [ ] Ví dụ số liệu đã kiểm tra.
- [ ] Không nhầm filter với RLS.
- [ ] Không nhầm refresh time với data-as-of.
- [ ] Không hướng dẫn thao tác vượt quyền.
- [ ] Export và sharing tuân thủ policy.

### Khả năng sử dụng

- [ ] Hướng dẫn theo task và có kết quả mong đợi.
- [ ] Ngôn ngữ dễ hiểu, acronym được giải thích.
- [ ] Có nội dung thay thế cho hình ảnh.
- [ ] Trạng thái không chỉ dựa vào màu.
- [ ] Người dùng đại diện đã thử nghiệm.
- [ ] Có owner, version và ngày cập nhật.

## 17. Bài tập thực hành

Dùng tình huống Sales Performance Dashboard ở mục 11.

### Bài 1 — Xác định audience

Viết mục tiêu sử dụng cho Sales Director và Regional Manager. Nêu điểm khác nhau trong hướng dẫn của hai nhóm.

### Bài 2 — Viết phần giải thích KPI

Viết mô tả cho Net Revenue, Target Revenue và Target Attainment gồm đơn vị, công thức, kỳ và giới hạn diễn giải.

### Bài 3 — Hướng dẫn filter

Viết các bước lọc Date 01–15/12/2026, Region North và Channel All. Nêu cách reset và kiểm tra filter context.

### Bài 4 — Diễn giải kết quả

Với Net Revenue 12,5 tỷ, Target 14,0 tỷ và kỳ so sánh 11,8 tỷ, tính gap, attainment và growth. Viết kết luận không vượt quá dữ kiện.

### Bài 5 — Đọc freshness

Data As Of là 08:00 ICT và SLA 2 giờ. Nêu cách giải thích trạng thái cho người dùng và điều cần kiểm tra trước khi trích số.

### Bài 6 — Xử lý hiểu nhầm

Người dùng thấy KPI tăng sau khi chọn một Region và cho rằng dữ liệu vừa được cập nhật. Nêu các khả năng và cách hướng dẫn kiểm tra.

### Bài 7 — Viết task guide

Viết hướng dẫn ngắn để tìm Channel có Net Revenue lớn nhất trong Region North, gồm mục đích, bước, kết quả mong đợi và lưu ý.

### Bài 8 — Kiểm thử tài liệu

Thiết kế một usability test với ba tác vụ, tiêu chí hoàn thành và cách ghi nhận điểm người dùng gặp khó khăn.

## 18. Gợi ý tự đối chiếu

### Bài 1

Sales Director cần hướng dẫn xem tổng quan toàn quốc, so sánh mục tiêu và xác định Region cần chú ý. Regional Manager cần hướng dẫn filter theo phạm vi được cấp, drill-down và xem chi tiết trong Region. Quyền RLS vẫn được áp dụng độc lập với filter mà người dùng chọn.

### Bài 2

- Net Revenue: giá trị bán hàng sau discount/refund theo policy Finance; đơn vị VND; aggregation theo grain hợp lệ.
- Target Revenue: mục tiêu theo kỳ và dimension đã phê duyệt; cần xác định cách phân bổ.
- Target Attainment: Net Revenue / Target Revenue × 100%; chỉ có ý nghĩa khi hai thành phần cùng kỳ, currency và grain.

### Bài 3

Chọn date range 01–15/12/2026; chọn Region North; giữ Channel ở All; kiểm tra nhãn filter và KPI; dùng Reset để trở về mặc định. Xác nhận date field là ngày nghiệp vụ được report sử dụng.

### Bài 4

- Gap = 12,5 − 14,0 = -1,5 tỷ VND.
- Attainment = 12,5 / 14,0 × 100% ≈ 89,3%.
- Growth = (12,5 − 11,8) / 11,8 × 100% ≈ 5,9%.

Kết luận: doanh thu tăng khoảng 5,9% so với kỳ tương đương nhưng vẫn thấp hơn target 1,5 tỷ VND. Không kết luận nguyên nhân từ các số tổng này.

### Bài 5

Data As Of 08:00 ICT cho biết dữ liệu được xác nhận đến mốc đó. Với SLA 2 giờ, cần so sánh thời điểm hiện tại theo timezone và trạng thái freshness được công bố. Trước khi trích số, kiểm tra freshness status, pipeline status và cảnh báo chất lượng. Không gọi 08:00 là thời điểm dashboard được mở.

### Bài 6

KPI có thể đổi vì cross-filter hoặc filter context, không nhất thiết vì nguồn vừa refresh. Kiểm tra Region đang chọn, các filter khác, Data As Of, latest refresh và trạng thái pipeline. Reset filter để xác nhận giá trị mặc định.

### Bài 7

- Chọn Date range cần phân tích.
- Chọn Region North.
- Giữ các filter khác ở phạm vi mong muốn.
- Xem chart Net Revenue theo Channel.
- Kiểm tra sort giảm dần và Top N.
- Chọn Channel có giá trị lớn nhất.
- Kiểm tra tổng và filter context trước khi ghi nhận.

Kết quả cần nêu Channel đứng đầu trong phạm vi filter hiện tại, không suy rộng thành toàn quốc hoặc mọi thời kỳ.

### Bài 8

Ví dụ ba tác vụ: lọc Region và kỳ; tính gap với target; tìm Channel đóng góp lớn nhất và kiểm tra freshness. Ghi task completion, thời gian, lỗi thao tác, câu hỏi, kết luận người dùng và đề xuất sửa hướng dẫn. Thử lại sau khi cập nhật.

## Ghi nhớ để áp dụng

Hướng dẫn đọc báo cáo cần bắt đầu từ audience và quyết định mà báo cáo hỗ trợ. Giải thích bố cục, KPI, đơn vị, grain, date basis và kỳ so sánh trước khi hướng dẫn filter. Mỗi thao tác cần nêu bước thực hiện, kết quả mong đợi và cách quay lại trạng thái ban đầu.

Khi diễn giải, tách Actual, Target, Gap và Growth; kiểm tra kỳ tương đương, filter context, freshness và data quality. Phân biệt cross-filter với refresh, filter giao diện với RLS và dashboard query time với data-as-of watermark. Không suy luận nguyên nhân chỉ từ tương quan hoặc một con số tổng.

Tài liệu cần có owner, version, ảnh đúng phiên bản, hướng dẫn theo tác vụ, giới hạn dữ liệu và kênh hỗ trợ. Hãy kiểm thử bằng người dùng thật và cập nhật khi KPI, filter, quyền hoặc giao diện thay đổi.

Trước khi phát hành hướng dẫn, hãy xác nhận: **người dùng biết báo cáo trả lời câu hỏi gì không? họ hiểu KPI và kỳ so sánh không? filter và drill có được mô tả đúng không? freshness và giới hạn có rõ không? ví dụ số liệu có được kiểm tra không? người dùng đại diện đã thử làm theo chưa?**
