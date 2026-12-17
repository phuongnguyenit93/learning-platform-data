# Tối ưu số lượng biểu đồ và tương tác trên trang báo cáo

> **Chương:** Hiệu năng  
> **Mô-đun:** BUSINESS_INTELLIGENCE — xây dựng hệ thống báo cáo phục vụ quyết định kinh doanh; chuẩn hóa chỉ số, lập mô hình dữ liệu, thiết kế bảng tính và bảng điều khiển, kiểm tra số liệu và tổ chức cập nhật báo cáo với Excel, Power BI, Tableau hoặc Looker.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích tác động của số lượng biểu đồ, bảng, KPI card và tương tác đến hiệu năng báo cáo.
- Phân biệt thời gian tải trang, truy vấn, render và phản hồi tương tác.
- Đánh giá visual theo câu hỏi kinh doanh, mức độ cần thiết và thông tin trùng lặp.
- Thiết kế trang báo cáo có thứ tự ưu tiên và ngân sách hiệu năng.
- Giới hạn phạm vi cross-filter, highlight, drill và filter control.
- Nhận diện thao tác làm nhiều visual truy vấn lại không cần thiết.
- Tối ưu grain, join, phép tính, nguồn dữ liệu và cache.
- Đo hiệu năng trước/sau trong điều kiện có thể so sánh.
- Giữ nguyên KPI, filter context, độ mới dữ liệu và quyền truy cập sau tối ưu.

## 2. Vì sao quá nhiều biểu đồ và tương tác làm trang báo cáo chậm?

Mỗi thành phần có thể cần đọc dữ liệu, chạy truy vấn, tính toán, dựng hình và cập nhật khi người dùng thao tác. Khi trang có nhiều visual cùng truy vấn nguồn lớn hoặc cùng phản ứng với một filter, thời gian tải và phản hồi có thể tăng.

Các nguyên nhân thường gặp:

- Nhiều biểu đồ truy vấn cùng một nguồn dữ liệu.
- Mỗi biểu đồ dùng dimension, filter hoặc phép tổng hợp khác nhau.
- Bảng chi tiết trả về quá nhiều dòng.
- Nhiều filter control cùng làm mới nhiều visual.
- Cross-filter tạo chuỗi truy vấn khi người dùng nhấp liên tiếp.
- Calculated field phức tạp hoặc phép tính ở grain quá chi tiết.
- Nguồn trực tiếp phản hồi chậm hoặc bị giới hạn đồng thời.
- Blend/join làm tăng số dòng hoặc tạo truy vấn phức tạp.
- Quá nhiều nhãn, tooltip, điểm dữ liệu và định dạng khiến render tốn thời gian.

Số lượng biểu đồ là một yếu tố, nhưng không phải yếu tố duy nhất. Một bản đồ có hàng trăm nghìn điểm có thể nặng hơn vài KPI card; một bảng chi tiết không giới hạn có thể chậm hơn một biểu đồ tổng hợp. Cần đo và tìm thành phần gây chậm.

### 2.1. Biểu đồ không đồng nghĩa với một truy vấn

Không giả định mỗi visual luôn tạo đúng một truy vấn. Tùy nền tảng, connector, cache, data source dùng chung và loại visual, nhiều biểu đồ có thể chia sẻ kết quả hoặc một visual có thể cần nhiều truy vấn.

Hãy đo số request/query thực tế. Số visual là chỉ báo để rà soát độ phức tạp, không phải phép tính chính xác số truy vấn.

### 2.2. Tương tác cũng có chi phí

Ví dụ người dùng chọn Region = North:

- KPI Sales cần cập nhật.
- Sales theo tháng cần cập nhật.
- Biểu đồ Category cần cập nhật.
- Bảng Top Product cần cập nhật.
- Biểu đồ Store và các bảng khác có thể cũng chạy lại truy vấn.

Nếu một thao tác làm 10 thành phần tải lại dữ liệu dù người dùng chỉ muốn xem một câu hỏi, thời gian chờ sẽ tăng. Tối ưu tương tác nghĩa là chỉ cập nhật những thành phần thực sự cần phản ứng.

## 3. Mô hình hiệu năng của một trang báo cáo

Có thể chia trải nghiệm thành các giai đoạn:

1. **Mở trang:** tải cấu trúc báo cáo, metadata và giao diện.
2. **Lấy dữ liệu:** gửi truy vấn đến nguồn và chờ kết quả.
3. **Tính toán:** áp dụng filter, aggregation, calculated field và logic mô hình.
4. **Render:** dựng biểu đồ, nhãn, bảng, tooltip và bố cục.
5. **Tương tác:** người dùng chọn filter, nhấp biểu đồ, drill hoặc chuyển trang.
6. **Hoàn tất:** các thành phần cần thiết đã hiển thị và có thể sử dụng.

Các giai đoạn có thể chồng lấp hoặc được xử lý khác nhau theo công cụ. Mô hình này giúp khoanh vùng nguyên nhân, không khẳng định mọi nền tảng chạy theo một chuỗi kỹ thuật cố định.

### 3.1. Các chỉ số cần đo

| Chỉ số | Ý nghĩa |
|---|---|
| Time to first useful view | Thời gian đến khi người dùng nhìn thấy thông tin quan trọng đầu tiên |
| Full page load | Thời gian đến khi các thành phần cần thiết tải xong |
| Query duration | Thời gian nguồn dữ liệu xử lý truy vấn |
| Render duration | Thời gian dựng kết quả thành biểu đồ hoặc bảng |
| Interaction latency | Thời gian từ thao tác đến khi kết quả cập nhật |
| Refresh duration | Thời gian cập nhật dữ liệu hoặc extract |
| Error/timeout rate | Tỷ lệ truy vấn hoặc thao tác thất bại |

Nếu query duration thấp nhưng full page load cao, nút thắt có thể nằm ở số visual, render hoặc mạng. Nếu query duration cao, kiểm tra SQL, mô hình và nguồn dữ liệu.

### 3.2. Đo median và p95

Một lần tải nhanh chưa đủ để kết luận trang đã tối ưu. Hãy đo nhiều lần trong điều kiện có thể so sánh:

- **Median (p50):** thời gian ở giữa các lần đo, ít bị ảnh hưởng bởi một lần bất thường.
- **p95:** 95% lần đo có thời gian bằng hoặc thấp hơn giá trị này; hữu ích để quan sát nhóm trải nghiệm chậm.
- **Error rate:** số lần lỗi hoặc timeout chia tổng số lần thử.

Ghi riêng cold cache và warm cache nếu cache ảnh hưởng kết quả. Không so sánh cold cache trước tối ưu với warm cache sau tối ưu rồi quy toàn bộ cải thiện cho thiết kế.

## 4. Xác định ngân sách hiệu năng

Ngân sách hiệu năng là mục tiêu nội bộ cho một tình huống sử dụng. Không có giới hạn số biểu đồ hoặc thời gian tải phù hợp cho mọi dashboard.

### 4.1. Định nghĩa mục tiêu theo người dùng

| Loại báo cáo | Ưu tiên |
|---|---|
| Báo cáo điều hành mở hàng ngày | KPI chính xuất hiện sớm, filter phản hồi nhanh |
| Báo cáo vận hành theo ca | Cập nhật thường xuyên, filter hẹp |
| Báo cáo phân tích chi tiết | Truy vấn sâu nhưng có kiểm soát |
| Báo cáo định kỳ xuất PDF | Bố cục, tính đúng và thời gian tạo bản xuất |
| Báo cáo tự phục vụ | Filter dễ hiểu, quyền truy cập rõ |

### 4.2. Ví dụ mục tiêu ban đầu

| Chỉ số | Mục tiêu ví dụ |
|---|---:|
| Time to first useful view, p50 | ≤ 4 giây |
| Full page load, p50 | ≤ 8 giây |
| Interaction latency, p95 | ≤ 2 giây |
| Query error/timeout rate | < 1% |
| KPI chính | Không sai lệch so với nguồn kiểm soát |

Đây chỉ là ngưỡng minh họa để lập ngân sách. Nhóm cần điều chỉnh theo dữ liệu, connector, hạ tầng, mạng, thiết bị và cam kết dịch vụ. Không giảm độ chính xác hoặc độ mới dữ liệu chỉ để đạt thời gian mục tiêu.

### 4.3. Ghi rõ điều kiện đo

Mỗi lần đo cần ghi tên báo cáo, phiên bản, nguồn dữ liệu, thời điểm refresh, người dùng/nhóm quyền, thiết bị, trình duyệt, mạng, trạng thái cache, filter mặc định, số visual, số query/request, p50, p95 và lỗi. Nếu thiếu những thông tin này, kết quả trước/sau khó so sánh.

## 5. Rà soát trang báo cáo bán hàng có 12 visual

Một trang báo cáo điều hành đang có:

| Thành phần | Nội dung | Câu hỏi hỗ trợ |
|---|---|---|
| 1 | KPI Sales | Doanh thu đạt bao nhiêu? |
| 2 | KPI Orders | Có bao nhiêu đơn? |
| 3 | KPI Profit | Lợi nhuận bao nhiêu? |
| 4 | KPI Profit Margin | Biên lợi nhuận thay đổi ra sao? |
| 5 | Sales theo tháng | Xu hướng tăng/giảm? |
| 6 | Sales theo Region | Khu vực nào đóng góp? |
| 7 | Sales theo Store | Cửa hàng nào đóng góp? |
| 8 | Sales theo Category | Nhóm hàng nào đóng góp? |
| 9 | Top Product | Sản phẩm nào dẫn đầu? |
| 10 | Bảng Product chi tiết | Sản phẩm và số liệu cụ thể? |
| 11 | Pie chart tỷ trọng Region | Tỷ trọng khu vực? |
| 12 | Heatmap Category–Month | Nhóm hàng thay đổi theo tháng? |

Một số visual trả lời câu hỏi gần giống nhau. Sales theo Region và pie chart tỷ trọng Region có thể truyền cùng thông tin. Top Product và bảng Product có thể trùng lặp nếu cùng hiển thị một danh sách. Sales theo Store có thể là bước drill từ Region thay vì luôn hiển thị.

### 5.1. Đánh giá từng visual

Với mỗi visual, hỏi:

- Nó hỗ trợ quyết định hoặc hành động cụ thể nào?
- Thông tin có trùng với visual khác không?
- Người dùng có cần thấy ngay trên trang đầu không?
- Nếu chuyển sang trang chi tiết, người dùng có tìm được dễ dàng không?

| Mức | Ý nghĩa | Hành động |
|---|---|---|
| Bắt buộc | Trả lời câu hỏi chính hoặc KPI trọng yếu | Giữ trên trang chính |
| Hữu ích | Cần phân tích nhưng không phải lúc nào cũng cần | Chuyển sang drill/tab/trang chi tiết |
| Trùng lặp | Cùng thông tin, không tạo quyết định mới | Gộp hoặc loại bỏ |
| Ít dùng | Chưa có người dùng hoặc quyết định rõ | Xác nhận owner trước khi bỏ |

Không xóa visual chỉ vì ít người xem trong một giai đoạn ngắn. Xác nhận với chủ sở hữu báo cáo và kiểm tra nhu cầu định kỳ.

## 6. Thiết kế trang chính gọn hơn

Với báo cáo điều hành bán hàng, có thể giữ 8 visual:

| Thành phần | Vai trò |
|---|---|
| 4 KPI card: Sales, Orders, Profit, Profit Margin | Tóm tắt hiệu quả |
| Sales theo tháng | Nhận diện xu hướng |
| Sales theo Region | So sánh khu vực |
| Sales theo Category | So sánh nhóm hàng |
| Bảng Top Product | Xác định sản phẩm cần chú ý |

Phân tích Store, chi tiết Product và heatmap có thể chuyển sang trang chi tiết hoặc mở qua drill. Pie chart Region được gộp vì trùng với biểu đồ Sales theo Region.

Đây là cấu hình minh họa, không phải giới hạn bắt buộc. Nếu người dùng cần Store để ra quyết định hàng ngày, hãy giữ biểu đồ đó và chuyển một thành phần ít quan trọng hơn.

### 6.1. Ưu tiên theo thứ tự đọc

1. Hàng đầu: filter thời gian và các filter chính.
2. Vùng đầu trang: KPI trọng yếu.
3. Vùng giữa: xu hướng và so sánh chính.
4. Vùng cuối: bảng chi tiết hoặc nội dung cần đọc sâu.
5. Trang/tab khác: phân tích chuyên sâu và danh sách bản ghi.

Người dùng nên thấy câu trả lời chính trước khi phải cuộn hoặc mở thêm nội dung.

### 6.2. Gộp thông tin khi vẫn giữ khả năng đọc

Có thể cân nhắc:

- Gộp KPI liên quan vào một scorecard group nếu công cụ hỗ trợ.
- Dùng small multiples thay cho nhiều biểu đồ cùng trục và cùng phép đo.
- Dùng drill Region → Store thay cho hiển thị đồng thời cả hai cấp.
- Dùng bảng có conditional formatting thay cho nhiều biểu đồ nhỏ trùng thông tin.
- Dùng tab hoặc trang chi tiết cho nội dung chỉ một nhóm người dùng cần.

Không gộp chỉ số khác đơn vị hoặc thang đo vào cùng một trục nếu làm người xem hiểu sai. Một visual quá nhiều series, nhãn hoặc category có thể khó đọc và chậm hơn hai visual rõ ràng.

## 7. Thiết kế tương tác có phạm vi rõ ràng

Mỗi tương tác cần có lý do nghiệp vụ. Xác định visual nguồn, visual đích và hành vi mong đợi.

### 7.1. Ma trận tương tác ví dụ

| Nguồn thao tác | Thành phần đích | Hành vi | Lý do |
|---|---|---|---|
| Date range | KPI và biểu đồ trên trang | Filter | Mọi chỉ số cùng kỳ |
| Region chart | KPI, Category, Product table, Trend | Filter | Xem chi tiết một khu vực |
| Category chart | KPI và Product table | Filter | Xem sản phẩm thuộc nhóm |
| Product table | Trang Product Detail | Drill/navigation | Xem chi tiết sản phẩm |
| KPI card | Không có | No interaction | KPI là kết quả, không phải bộ chọn |
| Nút Reset | Các filter được quản lý | Reset | Khôi phục trạng thái mặc định |

Ma trận giúp tránh việc một click làm thay đổi mọi biểu đồ dù không cần thiết.

### 7.2. Phân biệt Filter, Highlight và Drill

- **Filter:** loại dữ liệu không thuộc lựa chọn khỏi kết quả của thành phần đích.
- **Highlight:** nhấn mạnh phần liên quan nhưng giữ phần còn lại để so sánh.
- **Drill:** chuyển sang cấp chi tiết hoặc trang khác.
- **Navigation:** chuyển sang trang hoặc nội dung khác.
- **No interaction:** không phản ứng với thao tác trên visual nguồn.

Chọn đúng hành vi. Khi chọn Region để xem riêng doanh thu khu vực, Filter thường phù hợp. Khi so sánh một Region với các Region còn lại, Highlight có thể giữ ngữ cảnh tốt hơn.

### 7.3. Tránh tương tác dây chuyền và vòng lặp

Nếu A lọc B, B lọc C và C lại lọc A, người dùng khó dự đoán trạng thái sau nhiều lần nhấp. Một số cấu hình còn khiến nhiều truy vấn liên tiếp được kích hoạt.

Nên:

- Chỉ bật tương tác từ visual có ý nghĩa làm bộ chọn.
- Xác định rõ visual đích nhận filter.
- Tránh chuỗi tương tác vòng tròn.
- Có nút reset hoặc cách xóa lựa chọn dễ thấy.
- Hiển thị trạng thái filter đang hoạt động.
- Kiểm tra thao tác liên tiếp nhanh và thao tác xóa lựa chọn.

KPI card thường để đọc kết quả. Không cần biến KPI thành bộ lọc nếu không có hành động nghiệp vụ rõ ràng.

## 8. Giảm số lần cập nhật do filter control

Filter hữu ích nhưng nhiều control làm trang phức tạp và tạo nhiều trạng thái cần kiểm thử.

### 8.1. Chọn filter theo quyết định

Ưu tiên các filter người dùng thường xuyên cần: khoảng thời gian, Region/Business Unit, Store nếu vai trò cần xem đến cấp cửa hàng và Category nếu quyết định phụ thuộc nhóm hàng.

Không đưa mọi dimension vào trang chính. Filter hiếm dùng có thể đặt ở trang chi tiết hoặc khu vực filter nâng cao.

### 8.2. Tránh nhiều filter cùng điều khiển một chiều

Nếu đã có Region filter control, biểu đồ Region cũng có thể tạo filter thứ hai cho cùng dimension. Hai cách chọn có thể hợp lý, nhưng phải làm rõ chúng kết hợp theo AND hay thay thế nhau và cách reset.

Nếu một control đủ đáp ứng, tránh tạo control trùng chức năng.

### 8.3. Giới hạn phạm vi áp dụng

Một filter có thể tác động toàn trang, một nhóm biểu đồ, một biểu đồ cụ thể hoặc một data source tùy nền tảng. Chỉ áp dụng đến nơi cần thiết.

Nếu biểu đồ ngân sách không được phép thay đổi theo filter Product, hãy cấu hình rõ và ghi trong định nghĩa báo cáo.

### 8.4. Giá trị mặc định

- Đặt date range mặc định phù hợp, ví dụ 90 ngày gần nhất nếu đó là nhu cầu vận hành.
- Chọn Region mặc định chỉ khi có lý do nghiệp vụ hoặc phân quyền.
- Không tải sẵn tổ hợp filter quá rộng nếu báo cáo chỉ dùng cho một khu vực.
- Không ẩn filter đang có hiệu lực; người dùng phải hiểu vì sao số liệu hiển thị như vậy.

Giá trị mặc định cần được thống nhất với owner và không được dùng để che giấu dữ liệu.

## 9. Tối ưu nguồn dữ liệu và truy vấn

Giảm visual chỉ xử lý phần giao diện. Nếu nguồn dữ liệu hoặc truy vấn chậm, trang vẫn có thể chậm dù chỉ còn vài biểu đồ.

### 9.1. Chọn đúng grain cho trang

Trang điều hành thường cần tổng hợp theo ngày, tuần, tháng, Region hoặc Category. Không nhất thiết truy vấn hàng triệu dòng order item nếu người dùng chỉ xem xu hướng theo tháng.

Có thể tạo bảng tổng hợp ở grain Month–Region–Category:

~~~sql
SELECT
  DATE_TRUNC('month', order_date) AS sales_month,
  region,
  category,
  SUM(net_sales) AS net_sales,
  SUM(profit) AS profit,
  COUNT(DISTINCT order_id) AS distinct_orders
FROM fact_order_items
WHERE order_date >= DATE '2025-01-01'
GROUP BY 1, 2, 3;
~~~

Cú pháp DATE_TRUNC và kiểu literal có thể cần điều chỉnh theo database. Distinct order count ở grain Month–Region–Category không được cộng tùy tiện qua Category hoặc Region nếu một đơn có thể chứa nhiều nhóm hàng hoặc nhiều vùng.

Nếu báo cáo cần drill đến đơn hàng, giữ nguồn chi tiết riêng cho trang drill thay vì bắt mọi visual trên trang chính truy vấn ở grain thấp nhất.

### 9.2. Chỉ truy vấn field cần thiết

- Loại dimension không dùng khỏi query.
- Tránh lấy toàn bộ cột chỉ để hiển thị vài chỉ số.
- Dùng date range và filter có chọn lọc.
- Hạn chế bảng chi tiết hàng chục nghìn dòng trên trang đầu.
- Đặt row limit phù hợp cho Top N hoặc bảng xem nhanh.
- Tách truy vấn chi tiết khỏi truy vấn tổng hợp nếu nhu cầu khác nhau.

### 9.3. Tối ưu join và mô hình

- Kiểm tra khóa và cardinality.
- Tránh nối nhiều fact khác grain vào cùng truy vấn.
- Phát hiện fanout trước khi phát hành.
- Chuẩn hóa dimension dùng chung.
- Tạo aggregate table cho truy vấn lặp lại có grain ổn định.
- Kiểm tra query plan và index/partition theo khả năng database.

Không tạo aggregate table trước khi biết truy vấn nào chậm và người dùng cần drill đến đâu.

### 9.4. Filter sớm và có kiểm soát

Đưa điều kiện ngày, trạng thái hoặc đơn vị kinh doanh vào truy vấn nguồn khi phù hợp để giảm dữ liệu cần xử lý. Filter phải giữ đúng định nghĩa KPI và quyền truy cập. Không loại dữ liệu lịch sử nếu người dùng vẫn cần so sánh.

## 10. Tối ưu phép tính, render và cache

### 10.1. Tính ở đúng tầng

Nếu phép tính đơn giản và lặp lại trên nhiều báo cáo, cân nhắc chuẩn hóa ở warehouse hoặc semantic layer. Nếu phép tính phụ thuộc filter context, giữ logic ở measure của công cụ BI khi phù hợp.

Tránh lặp cùng một phép biến đổi phức tạp trong nhiều chart calculated field mà không có định nghĩa dùng chung.

### 10.2. Hạn chế high-cardinality

Dimension có hàng chục nghìn giá trị như Order ID hoặc Customer ID có thể tạo bảng/biểu đồ rất lớn. Trên trang tổng quan:

- Dùng Top N thay cho liệt kê toàn bộ.
- Dùng search hoặc drill cho danh sách chi tiết.
- Chỉ hiển thị khóa giao dịch khi thực sự cần.
- Đặt giới hạn dòng và thông báo rõ khi kết quả bị giới hạn.

### 10.3. Kiểm soát nhãn và tooltip

Nhiều nhãn, data label, tooltip tùy chỉnh, conditional formatting và marker có thể tăng chi phí render hoặc làm biểu đồ khó đọc.

- Chỉ bật data label khi cần đọc trực tiếp.
- Dùng tooltip cho thông tin phụ.
- Giới hạn số series và category.
- Tránh định dạng điều kiện phức tạp trên hàng nghìn dòng.
- Dùng màu nhất quán để giảm chú giải lặp lại.

### 10.4. Cache và độ mới dữ liệu

Cache có thể giảm thời gian phản hồi truy vấn lặp lại, nhưng phải phù hợp yêu cầu freshness. Xác định dữ liệu cần cập nhật theo phút, giờ hay ngày; thời gian cache tối đa; khi nào cần refresh; ai kiểm tra timestamp; và hành vi khi cache hết hạn hoặc nguồn lỗi.

Không tăng thời gian cache chỉ để làm báo cáo nhanh nếu điều đó khiến người dùng nhìn thấy dữ liệu cũ hơn mức nghiệp vụ cho phép.

## 11. Bố cục và cảm nhận tốc độ

Hiệu năng kỹ thuật và cảm nhận người dùng có liên quan nhưng không giống nhau. Người dùng có thể bắt đầu đọc KPI trước khi bảng chi tiết tải xong nếu bố cục và công cụ hỗ trợ hiển thị từng phần.

### 11.1. Đưa thông tin quan trọng lên trước

- KPI chính ở vùng đầu.
- Xu hướng chính ngay sau KPI.
- Phân tích theo Region/Category ở vùng tiếp theo.
- Chi tiết giao dịch ở trang riêng hoặc drill.
- Tránh để bảng rất lớn chặn khả năng đọc thông tin chính.

### 11.2. Tránh canvas quá dày

Một trang có nhiều thành phần nhỏ khiến người dùng phải dò tìm và trình duyệt phải dựng nhiều nội dung. Dùng khoảng trắng, nhóm theo câu hỏi và tiêu đề có ý nghĩa.

### 11.3. Dùng trang chi tiết thay cho tải mọi thứ cùng lúc

Có thể tách theo nhiệm vụ:

- Trang Executive: kết quả tổng và xu hướng.
- Trang Region: so sánh vùng và cửa hàng.
- Trang Product: danh mục và sản phẩm.
- Trang Transactions: danh sách giao dịch có filter.

Chuyển trang hoặc drill chỉ tải phần dữ liệu người dùng yêu cầu nếu nền tảng hỗ trợ. Kiểm tra thực tế vì một số nền tảng có thể tải trước hoặc giữ trạng thái các trang khác.

### 11.4. Trạng thái tải và lỗi

- Hiển thị loading state rõ ràng nếu công cụ hỗ trợ.
- Không để dữ liệu cũ trông như kết quả mới.
- Phân biệt “đang tải”, “không có dữ liệu” và “lỗi truy vấn”.
- Cung cấp cách thử lại hoặc liên hệ owner.
- Không che lỗi bằng số 0 mặc định.

## 12. Công cụ đo theo nền tảng

Cách gọi menu có thể thay đổi theo phiên bản. Dùng công cụ chẩn đoán có sẵn trong môi trường triển khai.

### 12.1. Power BI

- Dùng Performance Analyzer trong Power BI Desktop để ghi thời gian tải visual và truy vấn liên quan.
- Kiểm tra visual nào tốn thời gian nhất.
- Dùng Edit interactions để xác định visual nào filter, highlight hoặc không tương tác.
- Rà soát số visual trên mỗi page, slicer và custom visual.
- Kiểm tra DAX measure, relationship và mô hình star schema.
- Đối chiếu DirectQuery với Import/aggregation theo yêu cầu freshness và kiến trúc.

So sánh thời gian từng visual trước và sau; không chỉ đếm visual rồi kết luận tối ưu.

### 12.2. Tableau

- Dùng Performance Recording để ghi thời gian mở dashboard và tương tác.
- Kiểm tra query, layout, rendering và sự kiện chậm.
- Rà soát dashboard actions và phạm vi Apply to Worksheets.
- Hạn chế quick filter dư thừa và high-cardinality.
- Cân nhắc extract hoặc aggregate theo yêu cầu freshness.
- Kiểm tra số marks và độ phức tạp worksheet.

### 12.3. Looker Studio

- Kiểm tra thời gian tải report/chart và phản hồi filter trong điều kiện sử dụng thực tế.
- Xem connector, data freshness, cache và blend.
- Rà soát số chart dùng nguồn trực tiếp và calculated field phức tạp.
- Kiểm tra cross-filtering và phạm vi filter control.
- Cân nhắc Extract Data hoặc bảng tổng hợp nếu phù hợp giới hạn cập nhật/dung lượng.
- Dùng công cụ network/browser hoặc log nguồn dữ liệu khi cần xác định request chậm; khả năng quan sát phụ thuộc connector.

### 12.4. Looker

- Kiểm tra SQL sinh ra trong Explore.
- Dùng lịch sử truy vấn hoặc System Activity để tìm query chậm nếu có quyền.
- Rà soát dashboard tiles, filters, merged results và drill.
- Kiểm tra caching, aggregate awareness và mô hình LookML.
- Tách Explore/dashboard theo chủ đề nếu nhiều tile truy vấn các fact khác nhau.
- Đảm bảo filter dashboard không tạo truy vấn quá rộng.

### 12.5. Excel

- Kiểm tra thời gian Refresh All, Power Query và PivotTable.
- Rà soát số PivotTable, slicer và kết nối dữ liệu.
- Tránh công thức volatile hoặc công thức mảng lặp trên vùng dữ liệu lớn khi không cần.
- Giảm conditional formatting trên toàn cột/hàng nếu gây chậm.
- Dùng Data Model hoặc PivotTable cho dữ liệu lớn khi phù hợp.
- Tách sheet tổng quan và sheet chi tiết thay vì đặt mọi dữ liệu trên một màn hình.

## 13. Đo trước và sau khi tối ưu

Một thay đổi chỉ được xem là cải thiện khi số đo có thể so sánh và nội dung báo cáo vẫn đúng.

### 13.1. Ví dụ kết quả đo minh họa

Một nhóm BI đo dashboard bán hàng trong cùng môi trường, cùng bộ dữ liệu và filter mặc định. Số dưới đây là dữ liệu giả định để học phương pháp, không phải cam kết hiệu năng của sản phẩm.

| Chỉ số | Trước | Sau | Thay đổi |
|---|---:|---:|---:|
| Visual trên trang chính | 12 | 8 | Giảm 33,3% |
| Query/request quan sát được | 10 | 6 | Giảm 40,0% |
| Time to first useful view, p50 | 6,8 giây | 3,9 giây | Giảm 42,6% |
| Full page load, p50 | 14,2 giây | 8,1 giây | Giảm 43,0% |
| Interaction latency, p95 | 3,2 giây | 1,2 giây | Giảm 62,5% |

Cách tính phần trăm giảm:

~~~text
Reduction % = (Before - After) / Before * 100
~~~

Ví dụ first useful view:

(6,8 − 3,9) / 6,8 × 100 = 42,65%, làm tròn 42,6%.

### 13.2. Điều kiện so sánh

- Cùng phiên bản dữ liệu.
- Cùng người dùng hoặc nhóm quyền.
- Cùng filter mặc định.
- Cùng thiết bị, trình duyệt và mạng nếu có thể.
- Cùng trạng thái cache hoặc tách riêng cold/warm.
- Cùng cách đo và số lần chạy.
- Cùng định nghĩa KPI và logic phân quyền.

### 13.3. Không đánh đổi độ đúng để lấy tốc độ

Sau tối ưu, xác nhận tổng KPI, filter, grand total, subtotal, drill, hierarchy, quyền truy cập và freshness vẫn đúng. Không có visual quan trọng bị bỏ sót. Nếu chấp nhận một trade-off, phải ghi rõ owner phê duyệt và tác động đến người dùng.

## 14. Quy trình tối ưu theo từng vòng

1. Ghi baseline và mục tiêu hiệu năng.
2. Đếm visual, filter control, interaction và query/request thực tế.
3. Xác định visual chậm nhất và visual trùng lặp.
4. Xác nhận với owner câu hỏi nào bắt buộc trên trang chính.
5. Gộp, chuyển trang hoặc bỏ visual trùng lặp đã được xác nhận.
6. Giới hạn phạm vi cross-filter và loại tương tác không cần thiết.
7. Kiểm tra filter mặc định và phạm vi áp dụng.
8. Tối ưu query, grain, join, calculated field và nguồn dữ liệu.
9. Đo lại bằng cùng phương pháp và điều kiện.
10. Chạy regression test cho KPI, filter, drill và quyền.
11. Ghi kết quả, trade-off và owner phê duyệt.
12. Theo dõi sau phát hành để phát hiện dữ liệu tăng hoặc truy vấn chậm trở lại.

Không thay đổi số visual, filter scope và mô hình dữ liệu cùng lúc nếu mục tiêu là xác định chính xác nguyên nhân cải thiện. Chia thành nhiều vòng thay đổi nhỏ.

## 15. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Trang ít chart nhưng vẫn chậm | Một query nặng hoặc nguồn trực tiếp chậm | Đo query, kiểm tra SQL và query plan |
| Nhiều chart cùng tải lại khi chọn Region | Cross-filter scope quá rộng | Giới hạn visual đích theo ma trận tương tác |
| Filter control làm trang chậm | Nhiều control hoặc mỗi thay đổi kích hoạt nhiều truy vấn | Giữ filter thường dùng, nhóm filter nâng cao |
| Bảng chi tiết tải lâu | Quá nhiều dòng/high-cardinality | Giới hạn Top N, phân trang hoặc drill |
| KPI tải nhanh nhưng chart khác chậm | Query và render có chi phí khác nhau | Đo từng visual |
| Cache nhanh nhưng dữ liệu cũ | TTL hoặc lịch refresh không phù hợp | Thống nhất freshness và thời gian cache |
| Gộp chart khiến khó đọc | Quá nhiều series hoặc đơn vị khác nhau | Tách theo câu hỏi và thang đo |
| Bỏ chart làm mất thông tin | Chưa xác nhận với owner/người dùng | Khôi phục hoặc chuyển sang trang chi tiết |
| Cross-filter gây kết quả bất ngờ | Filter và highlight bị nhầm | Xác định rõ hành vi và kiểm thử |
| Dashboard có vòng lặp tương tác | Nhiều visual lọc qua lại | Đơn giản hóa hướng tương tác và có reset |
| Aggregate làm KPI sai | Grain không phù hợp hoặc distinct count bị cộng | Xác định grain và quy tắc non-additive |
| Query ít hơn nhưng p95 xấu hơn | Query còn lại nặng hoặc cache khác | Đo từng query và cùng trạng thái cache |
| Trang nhanh trên máy phát triển nhưng chậm với người dùng | Khác mạng, quyền, tải đồng thời hoặc nguồn | Đo trong môi trường gần thực tế |
| Visual không phản ứng với filter | Interaction đặt None hoặc filter scope sai | Kiểm tra cấu hình nguồn–đích |
| Reset không khôi phục trạng thái | Filter action hoặc bookmark còn giữ lựa chọn | Kiểm thử reset toàn bộ trạng thái |

## 16. Bài tập thực hành độc lập

Một doanh nghiệp có dashboard điều hành bán hàng với 12 visual, nhiều filter và tương tác. Người dùng phản ánh trang mở chậm và mỗi lần chọn Region phải chờ.

### 16.1. Thông tin hiện trạng

| Chỉ số | Kết quả đo ban đầu |
|---|---:|
| Visual | 12 |
| Query/request quan sát được | 10 |
| First useful view, p50 | 6,8 giây |
| Full page load, p50 | 14,2 giây |
| Interaction latency, p95 | 3,2 giây |

Dashboard có 4 KPI card, 4 biểu đồ phân nhóm, 1 trend chart, 1 Top Product, 1 product detail table và 1 heatmap. Biểu đồ Region và pie chart tỷ trọng Region truyền tải thông tin trùng nhau; Top Product và bảng Product cũng hiển thị cùng một tập sản phẩm.

### 16.2. Yêu cầu thực hành

1. Phân loại 12 visual theo mức bắt buộc, hữu ích, trùng lặp và ít dùng.
2. Đề xuất bố cục trang chính tối đa 8 visual, nêu lý do giữ hoặc chuyển từng thành phần.
3. Vẽ ma trận nguồn–đích cho Region, Category, Date và Product.
4. Chỉ rõ visual nào Filter, Highlight, Drill hoặc No interaction.
5. Xác định filter nào dùng chung toàn trang và filter nào chỉ áp dụng trang chi tiết.
6. Đề xuất cách giảm truy vấn khi người dùng chọn Region.
7. Xác định dữ liệu nào nên tổng hợp theo Month–Region–Category và dữ liệu nào phải giữ ở grain order item.
8. Đề xuất cách kiểm tra cache và freshness.
9. Lập kế hoạch đo lại p50, p95, query count và error rate.
10. Chạy regression test để xác nhận KPI và quyền không thay đổi.

### 16.3. Kết quả tự đối chiếu

Một phương án hợp lý:

- Giữ 4 KPI card, Sales theo tháng, Sales theo Region, Sales theo Category và Top Product: 8 visual.
- Gộp pie chart Region vào biểu đồ Region hoặc bỏ vì trùng thông tin.
- Chuyển Store và product detail table sang trang chi tiết hoặc drill.
- Chuyển heatmap sang trang phân tích xu hướng nếu có nhóm người dùng cần.
- Date filter tác động toàn bộ visual chính.
- Region filter tác động KPI, trend, Category và Top Product.
- Category filter tác động KPI và Top Product.
- Product table không lọc ngược toàn bộ trang; dùng drill/navigation.
- Tổng hợp dữ liệu ở grain phù hợp trang tổng quan; giữ nguồn chi tiết cho drill.
- Đo lại với cùng filter, dữ liệu, cache và môi trường.

Nếu dùng số đo minh họa ở mục 13, kết quả là 8 visual, 6 query/request, first useful view 3,9 giây, full load 8,1 giây và interaction p95 1,2 giây. Đây là kết quả giả định để luyện phương pháp; người học phải đo trong môi trường của mình.

Bài tập đạt yêu cầu khi người học giải thích được mỗi thay đổi giảm chi phí nào, ảnh hưởng đến người dùng nào và cách chứng minh KPI vẫn đúng.

## 17. Bộ kiểm thử nghiệm thu

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| **AC-01** | Đếm visual trên trang | Có danh sách chart, table, KPI và map |
| **AC-02** | Rà soát visual trùng lặp | Có lý do giữ, gộp hoặc chuyển trang |
| **AC-03** | Trang chính sau tối ưu | Chỉ giữ visual cần cho quyết định chính |
| **AC-04** | Đo first useful view | Có p50 và điều kiện đo |
| **AC-05** | Đo full page load | Có p50 và điều kiện đo |
| **AC-06** | Đo interaction latency | Có p95 cho thao tác quan trọng |
| **AC-07** | Đo query/request | Ghi số quan sát được, không suy từ số chart |
| **AC-08** | Chọn Region | Chỉ visual trong phạm vi cấu hình cập nhật |
| **AC-09** | Chọn Category | KPI và Product Detail phản ứng đúng |
| **AC-10** | Chọn Date range | KPI chính dùng cùng phạm vi ngày |
| **AC-11** | Drill Product | Mở đúng trang/chi tiết, giữ filter cần thiết |
| **AC-12** | KPI card được nhấp | Không tương tác nếu không có nghiệp vụ |
| **AC-13** | Cross-filter | Filter scope đúng theo ma trận |
| **AC-14** | Highlight | Giữ ngữ cảnh các nhóm còn lại |
| **AC-15** | No interaction | Visual đích không đổi theo thiết kế |
| **AC-16** | Chuỗi thao tác nhiều filter | Không giữ trạng thái cũ ngoài dự kiến |
| **AC-17** | Reset | Khôi phục đúng filter mặc định |
| **AC-18** | Bảng chi tiết lớn | Có row limit/phân trang/drill phù hợp |
| **AC-19** | Aggregate table | Grain đáp ứng trang tổng quan |
| **AC-20** | Distinct count qua aggregate | Không cộng sai qua nhóm chồng lấn |
| **AC-21** | Join nhiều fact | Không tạo fanout ngoài ý muốn |
| **AC-22** | Cache | Đạt freshness đã thỏa thuận |
| **AC-23** | Dữ liệu mới được refresh | Timestamp và kết quả cập nhật đúng |
| **AC-24** | Cold cache và warm cache | Đo riêng, so sánh cùng điều kiện |
| **AC-25** | Query chậm | Xác định visual/query gây chậm |
| **AC-26** | Quyền truy cập | Không mở rộng dữ liệu sau tối ưu |
| **AC-27** | Regression KPI | Tổng và tỷ lệ khớp baseline |
| **AC-28** | Regression filter | Filter đơn, kết hợp và reset vẫn đúng |
| **AC-29** | Regression hierarchy/drill | Đường đi chi tiết không bị mất |
| **AC-30** | So sánh trước/sau | Có số đo, trade-off, owner và kết luận |

Mỗi ca cần lưu phiên bản báo cáo, nguồn dữ liệu, filter state, trạng thái cache, thiết bị/trình duyệt, số visual, query/request, p50/p95, expected result, actual result và bằng chứng.

## 18. Checklist trước khi phát hành và ghi nhớ

### 18.1. Checklist

| Hạng mục | Điều kiện đạt |
|---|---|
| **Business purpose** | Mỗi visual gắn với câu hỏi hoặc quyết định cụ thể |
| **Visual inventory** | Có danh sách chart, KPI, table và map |
| **Redundancy** | Visual trùng lặp đã được xử lý |
| **Page structure** | Thông tin quan trọng xuất hiện sớm |
| **Visual count** | Phù hợp ngân sách hiệu năng |
| **Query count** | Đo thực tế, không suy từ số chart |
| **Interaction matrix** | Có nguồn, đích và hành vi rõ |
| **Filter scope** | Chỉ cập nhật thành phần cần thiết |
| **Reset** | Khôi phục đúng trạng thái |
| **Query/model** | Grain, join và aggregate phù hợp |
| **Calculations** | KPI và non-additive measures vẫn đúng |
| **Cache/freshness** | Đáp ứng yêu cầu cập nhật |
| **Rendering** | Nhãn, tooltip và số marks hợp lý |
| **Measurement** | Có p50, p95, query duration và error rate |
| **Regression** | KPI, filter, drill và quyền đã được kiểm tra |
| **Evidence** | Có số đo trước/sau và người phê duyệt |

### 18.2. Ghi nhớ

Tối ưu trang báo cáo bắt đầu từ câu hỏi kinh doanh: mỗi biểu đồ phải hỗ trợ một quyết định hoặc thao tác cụ thể. Loại bỏ hoặc chuyển visual trùng lặp, ưu tiên thông tin chính và đưa phân tích sâu sang trang chi tiết khi phù hợp. Không có giới hạn số biểu đồ đúng cho mọi báo cáo; phải đo số query, thời gian tải và độ phức tạp thực tế.

Tương tác cần có phạm vi rõ ràng. Filter, highlight, drill và navigation có hành vi khác nhau; chỉ cập nhật những visual cần phản ứng với thao tác. Tối ưu tiếp ở nguồn dữ liệu, grain, join, phép tính, cache và render, đồng thời giữ đúng KPI, filter context, freshness và quyền truy cập.

**Chỉ phát hành trang báo cáo sau khi hiệu năng được đo trong điều kiện sử dụng thực tế và toàn bộ KPI, filter, drill cùng quyền truy cập vẫn đạt kiểm thử.**