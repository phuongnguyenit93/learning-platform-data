# Xuất dữ liệu và xây dựng chuỗi lịch sử phù hợp nhu cầu phân tích

Google Search Console (GSC) cung cấp dữ liệu về cách website xuất hiện và nhận tương tác từ Google Search, nhưng dữ liệu trong giao diện chỉ là một phần của hệ thống đo lường. Muốn phân tích xu hướng theo tháng, so sánh nhóm trang, phát hiện thay đổi sau khi triển khai SEO hoặc nối hiệu suất tìm kiếm với kết quả kinh doanh, nhóm cần có quy trình xuất, lưu trữ và chuẩn hóa dữ liệu có thể lặp lại.

Không phải mọi cách xuất đều phù hợp với mọi câu hỏi. Xuất bảng từ giao diện nhanh cho kiểm tra ad hoc; Search Analytics API phù hợp với truy vấn tự động và báo cáo định kỳ; Bulk Data Export sang BigQuery phù hợp với nhu cầu lưu trữ và phân tích dữ liệu lớn trong thời gian dài. Mỗi phương thức có giới hạn về phạm vi, số dòng, độ chi tiết, lịch sử, độ trễ và cách xử lý truy vấn ẩn danh. Nếu không ghi nhận các giới hạn này, chuỗi lịch sử có thể thiếu dữ liệu hoặc tạo ra xu hướng sai.

Bài học này hướng dẫn xác định nhu cầu phân tích, chọn phương thức xuất, cấu hình property và search type, chọn dimensions và metrics, hiểu giới hạn dữ liệu, thiết kế schema, lưu snapshot, xử lý cập nhật trễ, xây dựng chuỗi lịch sử, tổng hợp đúng cách và kiểm tra chất lượng. Các số liệu trong ví dụ là giả định để minh họa phương pháp, không phải số liệu của một website thực tế.

## 1. Xác định câu hỏi phân tích trước khi xuất dữ liệu

Bắt đầu bằng câu hỏi cần trả lời. Nếu chỉ xuất mọi bảng có thể có, nhóm dễ tạo nhiều file rời rạc nhưng không có định nghĩa thống nhất.

### Những câu hỏi phổ biến

- Organic clicks và impressions thay đổi thế nào theo ngày, tuần và tháng?
- Nhóm truy vấn thương hiệu và không thương hiệu đang phát triển ra sao?
- Trang sản phẩm, danh mục và bài viết có hiệu suất khác nhau thế nào?
- Một thị trường hoặc thiết bị có đang giảm hiệu suất không?
- Sau khi sửa technical SEO, impressions và clicks của nhóm URL bị ảnh hưởng có thay đổi không?
- Truy vấn mới nào đang tạo impressions nhưng CTR thấp?
- Trang nào mất clicks dù impressions tương đối ổn định?
- Search appearance hoặc loại kết quả tìm kiếm nào đang đóng góp?
- Hiệu suất của một campaign hoặc asset có thay đổi sau khi được xuất bản?
- Dữ liệu GSC có thể nối với analytics và CRM ở mức nào?

### Chuyển câu hỏi thành yêu cầu dữ liệu

| Câu hỏi | Dimensions cần có | Metrics chính | Độ hạt |
|---|---|---|---|
| Xu hướng toàn property | Date, search type | Clicks, impressions, CTR, position | Ngày |
| Hiệu suất theo landing page | Date, page, device | Clicks, impressions, position | Ngày/trang |
| Nhu cầu theo truy vấn | Date, query, country | Clicks, impressions, CTR, position | Ngày/truy vấn/quốc gia |
| Khác biệt thị trường | Date, country, page | Clicks, impressions, CTR | Ngày/quốc gia/trang |
| Thay đổi theo thiết bị | Date, device | Clicks, impressions, CTR, position | Ngày/thiết bị |
| Rich result | Date, search appearance, page | Clicks, impressions, CTR | Ngày/loại hiển thị/trang |

Không phải mọi kết hợp dimension đều có thể trả về dữ liệu đầy đủ. Một số tổ hợp tạo số dòng rất lớn hoặc chịu giới hạn báo cáo. Chỉ lấy các dimension cần cho câu hỏi.

### Xác định grain trước

Grain là cấp độ mà một dòng dữ liệu đại diện. Ví dụ:
- Một dòng mỗi ngày cho toàn property.
- Một dòng mỗi ngày và page.
- Một dòng mỗi ngày, query và country.
- Một dòng mỗi ngày, page, device và search type.

Nếu không xác định grain, dữ liệu dễ bị trộn giữa các cấp và đếm trùng khi tổng hợp.

## 2. Chọn property và xác định phạm vi website

Trước khi xuất, cần biết dữ liệu đến từ property nào và property đó bao phủ phần nào của website.

### Domain property và URL-prefix property

**Domain property** bao phủ các subdomain và giao thức thuộc domain đã xác minh theo cách GSC định nghĩa. Đây thường là lựa chọn hữu ích khi muốn quan sát toàn bộ website trên nhiều hostname.

**URL-prefix property** giới hạn theo prefix cụ thể, gồm giao thức, hostname và đường dẫn đã khai báo. Ví dụ một property chỉ dành cho https://www.example.com/blog/ không đại diện cho toàn bộ domain.

### Những sai lệch khi chọn property

- So sánh một Domain property với một URL-prefix property rồi coi số liệu cùng phạm vi.
- Cộng dữ liệu của nhiều property có phần URL chồng lặp.
- Bỏ sót subdomain hoặc locale chạy trên hostname khác.
- Trộn HTTP và HTTPS.
- Không ghi nhận thay đổi property hoặc cấu trúc domain sau migration.

### Metadata property cần lưu

Mỗi lần export nên ghi:
- Property ID hoặc property URL.
- Loại property.
- Phạm vi host và path.
- Ngày xác minh hoặc ngày bắt đầu theo dõi.
- Search type.
- Bộ lọc đã áp dụng.
- Người hoặc hệ thống thực hiện export.

Nếu website có nhiều property, duy trì một bảng mapping giữa property và segment kinh doanh để biết mỗi bản ghi bao phủ khu vực nào.

## 3. Chọn Search type và loại báo cáo

Search Console có nhiều loại kết quả và báo cáo hiệu suất. Không gộp chúng nếu câu hỏi phân tích cần phân biệt.

### Các loại dữ liệu thường gặp

- **Web:** kết quả tìm kiếm web thông thường.
- **Image:** kết quả tìm kiếm hình ảnh.
- **Video:** kết quả tìm kiếm video.
- **News:** dữ liệu tìm kiếm tin tức trong các báo cáo hỗ trợ.
- **Discover:** hiệu suất trên Google Discover.
- **Google News:** hiệu suất trong sản phẩm Google News khi property có dữ liệu và báo cáo hỗ trợ.

Tên loại dữ liệu và khả năng truy cập có thể khác nhau giữa giao diện, API và từng báo cáo. Hãy kiểm tra loại được hỗ trợ trong phương thức xuất đang dùng.

### Vì sao cần tách search type?

Một trang có thể có:
- Clicks từ Web.
- Clicks từ Image.
- Impressions từ Video.
- Lượt hiển thị trên Discover.

Gộp tất cả thành một chuỗi mà không lưu search type sẽ làm mất khả năng xác định nguồn biến động. Nếu cần báo cáo tổng hợp, hãy tạo một lớp tổng hợp riêng và giữ dữ liệu gốc theo từng loại.

### Search type không đồng nghĩa channel analytics

Search Console đo hiệu suất trên bề mặt tìm kiếm của Google. GA4 đo phiên truy cập và hành vi trên website. Discover hoặc Google News không nhất thiết được phân loại giống Organic Search trong analytics. Không dùng tên channel của GA4 để thay cho search type của GSC.

## 4. Hiểu dimensions và metrics

Dimensions xác định dữ liệu được chia theo nhóm nào. Metrics đo lượng hoặc tỷ lệ trong từng nhóm.

### Dimensions thường dùng

| Dimension | Ý nghĩa |
|---|---|
| Date | Ngày ghi nhận |
| Query | Truy vấn tìm kiếm |
| Page | URL được ghi nhận trong báo cáo |
| Country | Quốc gia |
| Device | Desktop, mobile hoặc tablet |
| Search appearance | Loại hiển thị đặc biệt nếu có dữ liệu |
| Search type | Web, image, video và loại được hỗ trợ |
| Property | Property GSC được truy vấn |

Không phải mọi báo cáo đều cung cấp mọi dimension cùng lúc. Một số dimension có thể làm dữ liệu bị phân mảnh hoặc không được hỗ trợ trong tổ hợp đã chọn.

### Metrics cơ bản

- **Clicks:** số lượt nhấp từ kết quả tìm kiếm tới website theo định nghĩa GSC.
- **Impressions:** số lần kết quả của website được hiển thị theo quy tắc của loại kết quả.
- **CTR:** tỷ lệ clicks trên impressions.
- **Average position:** vị trí trung bình theo cách GSC tính cho kết quả hiển thị cao nhất của website hoặc trang trong phạm vi báo cáo.

### Lưu số gốc, tính tỷ lệ sau

Nên lưu clicks và impressions. CTR có thể tính lại:

\[
CTR = \frac{Clicks}{Impressions}\times100\%
\]

Không lấy trung bình cộng CTR của các dòng để tạo CTR tổng. Hãy cộng clicks và impressions trước, sau đó chia.

Average position cũng là một metric trung bình. Khi tổng hợp nhiều dòng, không lấy trung bình cộng đơn giản nếu các dòng có lượng impressions khác nhau. Có thể dùng trung bình có trọng số impressions để tạo chỉ số tổng hợp tham khảo, nhưng cần hiểu rằng cách tổng hợp phải phù hợp với cấp dữ liệu và định nghĩa báo cáo.

## 5. Phương thức 1: xuất trực tiếp từ giao diện GSC

Xuất từ giao diện phù hợp với kiểm tra nhanh, báo cáo ad hoc hoặc xác minh một nhóm dữ liệu nhỏ.

### Quy trình cơ bản

1. Chọn đúng property.
2. Mở báo cáo Performance phù hợp, ví dụ Search results.
3. Chọn khoảng ngày.
4. Chọn search type.
5. Thêm filter theo query, page, country, device hoặc search appearance nếu cần.
6. Chọn tab dimension muốn xem.
7. Kiểm tra chart, tổng quan và bảng dữ liệu.
8. Dùng chức năng Export để tải dữ liệu ở định dạng được giao diện hỗ trợ.
9. Lưu file gốc và metadata của lần xuất.

Giao diện có thể thay đổi theo phiên bản. Không nên xây quy trình dài hạn dựa trên vị trí nút bấm hoặc giới hạn dòng cố định mà chưa kiểm tra lại.

### Ưu điểm

- Dễ thao tác.
- Không cần viết mã.
- Thuận tiện cho kiểm tra một truy vấn hoặc một nhóm trang.
- Có thể xem chart và bảng ngay trong cùng báo cáo.
- Hữu ích để đối chiếu kết quả API hoặc BigQuery.

### Giới hạn

- Có giới hạn số dòng xuất hoặc lượng dữ liệu hiển thị trong bảng.
- Khó tự động hóa hàng ngày.
- Dễ thay đổi filter giữa các lần xuất.
- Không thuận tiện khi cần nhiều dimension kết hợp.
- Có thể không cung cấp toàn bộ dữ liệu chi tiết mà nhóm cần.
- Khó bảo đảm cùng một quy trình được lặp lại bởi nhiều người.

### Quy tắc lưu file

Dùng tên file có cấu trúc, ví dụ:

~~~text
gsc_<property>_<search-type>_<dimension>_<start-date>_<end-date>_<export-date>.csv
~~~

Không ghi đè file cũ. Lưu riêng raw export, ghi filter và ngày xuất. Nếu cần sửa file để phân tích, tạo bản làm việc riêng.

## 6. Phương thức 2: Search Analytics API

Search Analytics API phù hợp khi cần tự động lấy dữ liệu theo lịch, truy vấn nhiều tổ hợp dimension hoặc đưa dữ liệu vào pipeline nội bộ.

### API làm gì?

Một request thường xác định:
- Property cần truy vấn.
- Ngày bắt đầu và kết thúc.
- Search type.
- Dimensions.
- Filters.
- Data state hoặc trạng thái dữ liệu nếu phương thức hỗ trợ.
- Row limit.
- Start row hoặc cơ chế phân trang nếu được hỗ trợ.

Response thường chứa các dòng dữ liệu với dimension keys và metrics như clicks, impressions, CTR và position.

### Khi nên dùng API

- Cần chạy export định kỳ.
- Cần lọc theo country, device, page hoặc query.
- Cần lưu snapshot theo ngày.
- Cần kết hợp dữ liệu với hệ thống nội bộ.
- Cần tạo báo cáo tự động.
- Cần quản lý nhiều property.

### Giới hạn quan trọng

Search Analytics API không nên được xem là một endpoint trả về toàn bộ mọi bản ghi có thể tồn tại. API có giới hạn số dòng theo request, quota và khả năng trả về dữ liệu; kết quả có thể ưu tiên các dòng quan trọng theo cách hệ thống chọn. Phân trang bằng start row có thể giúp lấy thêm dòng trong giới hạn hỗ trợ, nhưng không bảo đảm truy xuất toàn bộ mọi query hoặc mọi bản ghi.

Giới hạn và quota có thể thay đổi. Khi triển khai, đọc tài liệu API hiện hành và ghi cấu hình thực tế vào pipeline, thay vì hard-code một con số từ ví dụ cũ.

### Thiết kế request

Ví dụ giả lập cấu trúc request:

~~~json
{
  "startDate": "2026-11-01",
  "endDate": "2026-11-30",
  "type": "web",
  "dimensions": ["date", "page", "device"],
  "rowLimit": 10000,
  "startRow": 0
}
~~~

Đây là ví dụ minh họa trường dữ liệu; cần xác nhận giá trị được hỗ trợ và quyền truy cập của property trước khi dùng trong ứng dụng thực tế.

### Chạy theo từng khoảng thời gian

Thay vì truy vấn một khoảng nhiều năm với hàng triệu tổ hợp, có thể:
- Chạy theo ngày hoặc tuần.
- Tách theo search type.
- Tách theo segment URL hoặc country.
- Chỉ yêu cầu dimension cần thiết.
- Ghi lại start row, số dòng trả về và trạng thái hoàn tất.
- Retry có kiểm soát khi lỗi tạm thời.

Không retry vô hạn. Dùng backoff, ghi lỗi và cảnh báo khi một ngày hoặc segment không được thu thập.

## 7. Phương thức 3: Bulk Data Export sang BigQuery

Bulk Data Export phù hợp khi cần lưu dữ liệu hiệu suất ở quy mô lớn, phân tích nhiều chiều và xây dựng lịch sử dài hạn.

### Cách hoạt động ở mức khái quát

Sau khi cấu hình xuất hàng loạt cho property, Search Console ghi dữ liệu hiệu suất theo lịch vào dataset BigQuery của dự án đã kết nối. Dữ liệu được tổ chức thành các bảng theo loại bản ghi và cấu trúc schema do dịch vụ cung cấp.

Trong các triển khai phổ biến, có thể gặp các bảng dữ liệu ở cấp site impression và URL impression cùng bảng log xuất. Tên bảng, cột và schema cụ thể cần được xác minh trong dataset thực tế vì sản phẩm có thể thay đổi.

### Ưu điểm

- Phù hợp với khối lượng dữ liệu lớn.
- Hỗ trợ truy vấn SQL.
- Dễ kết hợp với dữ liệu analytics, CRM hoặc dữ liệu nội bộ.
- Có thể lưu lịch sử lâu dài theo chính sách dataset.
- Thuận tiện xây dashboard và data mart.
- Giảm phụ thuộc vào thao tác export thủ công.

### Giới hạn

- Cần quyền và cấu hình Google Cloud/BigQuery.
- Có chi phí lưu trữ và truy vấn.
- Dữ liệu không tự động có lịch sử trước thời điểm bật export.
- Có thể có độ trễ giữa ngày tìm kiếm và ngày dữ liệu xuất hiện.
- Truy vấn ẩn danh không được cung cấp đầy đủ như dữ liệu query có thể hiển thị.
- Cần quản lý schema, partition, quyền truy cập và chi phí.

Bulk export không phải bản sao tuyệt đối mọi dữ liệu mà người dùng có thể nhìn thấy ở tất cả báo cáo. Hãy đối chiếu với định nghĩa và giới hạn của Search Console.

### Kế hoạch lưu trữ

- Tạo project và dataset riêng theo chính sách tổ chức.
- Chọn location phù hợp với yêu cầu quản trị dữ liệu.
- Cấp quyền tối thiểu cho tài khoản dịch vụ.
- Bật export cho đúng property.
- Theo dõi bảng và partition mới.
- Kiểm tra ngày dữ liệu đầu tiên.
- Thiết lập chính sách retention và chi phí.
- Lưu schema version hoặc metadata của bảng.

## 8. So sánh ba phương thức xuất

| Tiêu chí | Giao diện GSC | Search Analytics API | BigQuery Bulk Export |
|---|---|---|---|
| Mục đích | Kiểm tra nhanh | Tự động hóa có kiểm soát | Phân tích dữ liệu lớn |
| Thiết lập | Thấp | Trung bình | Cao |
| Lặp lại theo lịch | Thủ công hoặc bán tự động | Có | Có |
| Kiểm soát filter | Qua giao diện | Qua request | Qua SQL |
| Quy mô dữ liệu | Có giới hạn giao diện | Có giới hạn request/quota | Phù hợp khối lượng lớn |
| Lịch sử dài hạn | Cần tự lưu file | Cần tự lưu | Lưu trong dataset |
| Phân tích kết hợp | Thủ công | Qua pipeline | Mạnh với SQL |
| Vận hành | Dễ bắt đầu | Cần giám sát API | Cần quản trị cloud/data |

### Chọn theo nhu cầu

- Audit nhỏ hoặc kiểm tra một trang: giao diện.
- Báo cáo định kỳ với một số dimension: API.
- Website lớn, nhiều property hoặc phân tích sâu: BigQuery.
- Dự án chuyển đổi hoặc migration: có thể kết hợp UI, API và BigQuery để đối chiếu.

Không cần dùng BigQuery chỉ vì có thể dùng. Chọn phương thức phù hợp với quy mô, kỹ năng và chi phí vận hành.

## 9. Hiểu độ trễ và trạng thái dữ liệu

Dữ liệu gần đây trong Search Console có thể chưa hoàn tất. Nếu pipeline lấy dữ liệu quá sớm rồi coi đó là số cuối cùng, chuỗi lịch sử sẽ ghi nhận các giá trị thấp giả.

### Các trạng thái dữ liệu

Tùy báo cáo và phương thức, dữ liệu có thể được phân biệt theo:
- Dữ liệu đã hoàn tất (final).
- Dữ liệu gần đây hoặc tạm thời (fresh/preliminary).
- Dữ liệu đang được cập nhật hoặc điều chỉnh.

Tên field và trạng thái cụ thể phụ thuộc API hoặc schema export. Cần lưu trạng thái nếu nguồn cung cấp.

### Chính sách thu thập gợi ý

- Thu thập dữ liệu gần đây để theo dõi nhanh nếu cần.
- Đánh dấu dữ liệu gần đây là provisional.
- Chạy lại một cửa sổ ngày gần nhất sau một khoảng chờ.
- Ghi snapshot mới và so sánh với snapshot trước.
- Chỉ đóng băng số liệu báo cáo khi đạt điều kiện final nội bộ.

Khoảng chờ phải dựa trên độ trễ thực tế của property và pipeline, không giả định mọi ngày đều hoàn tất cùng lúc.

### Không ghi đè mất lịch sử thay đổi

Nếu một ngày được cập nhật từ 100 clicks lên 106 clicks, hãy giữ được:
- Giá trị snapshot ban đầu.
- Giá trị sau cập nhật.
- Thời điểm cập nhật.
- Trạng thái dữ liệu.
- Lý do hoặc nguồn cập nhật nếu biết.

Điều này giúp phân biệt thay đổi thực tế với việc nguồn dữ liệu hoàn thiện muộn.

## 10. Hiểu thời gian lưu trữ và bắt đầu chuỗi lịch sử

Báo cáo hiệu suất trong giao diện Search Console thường cung cấp lịch sử tối đa khoảng 16 tháng. Giới hạn và phạm vi hiển thị có thể thay đổi theo báo cáo hoặc sản phẩm; cần kiểm tra property thực tế.

### Hệ quả với phân tích dài hạn

Nếu doanh nghiệp chỉ bắt đầu lưu dữ liệu hôm nay, một năm sau vẫn có thể phân tích xu hướng đã lưu, nhưng không thể tái tạo chi tiết dữ liệu cũ đã hết thời gian hiển thị nếu chưa có bản lưu riêng.

Bulk Data Export sang BigQuery bắt đầu tạo dữ liệu sau khi được cấu hình; không nên giả định dịch vụ tự backfill toàn bộ lịch sử trước ngày bật. Hãy xác minh ngày đầu tiên thực tế trong dataset.

### Việc cần làm khi bắt đầu

1. Xuất dữ liệu lịch sử còn truy cập được từ giao diện hoặc API.
2. Ghi rõ phạm vi và giới hạn của dữ liệu lịch sử.
3. Bật phương thức thu thập định kỳ phù hợp.
4. Lưu ngày bắt đầu chính thức.
5. Không ghép dữ liệu cũ và mới mà không ghi nguồn.
6. Theo dõi các khoảng ngày bị thiếu.
7. Lập lịch kiểm tra retention và khả năng truy xuất.

### Phân biệt lịch sử nguồn và lịch sử nội bộ

- **Source history:** dữ liệu còn được GSC cung cấp tại thời điểm truy vấn.
- **Internal history:** snapshot doanh nghiệp đã lưu.
- **Backfilled history:** dữ liệu cũ được nhập lại từ file hoặc hệ thống trước đó.
- **Reconstructed history:** dữ liệu ước tính hoặc tổng hợp từ nguồn khác.

Không trình bày dữ liệu tái dựng như dữ liệu GSC gốc.

## 11. Chọn dimensions phù hợp và kiểm soát độ phình dữ liệu

Số tổ hợp tăng rất nhanh khi thêm nhiều dimension. Ví dụ, kết hợp date, query, page, country và device có thể tạo hàng triệu dòng.

### Thiết kế theo lớp dữ liệu

Có thể duy trì các dataset riêng:
- Property daily: date và search type.
- Page daily: date, page và search type.
- Query daily: date, query và search type.
- Query-country: date, query, country và search type.
- Page-device: date, page, device và search type.
- Search appearance: date, page, appearance và search type.

Không nhất thiết xuất mọi tổ hợp mỗi ngày. Chọn theo câu hỏi kinh doanh và khả năng lưu trữ.

### Tránh tạo một bảng khổng lồ cho mọi dimension

Một bảng có mọi dimension có thể:
- Tăng số dòng rất lớn.
- Làm nhiều trường null hoặc không có ý nghĩa.
- Khó xác định grain.
- Dễ join sai.
- Tạo chi phí truy vấn cao.
- Gây hiểu nhầm khi tổng hợp.

Tách bảng theo grain và giữ mapping giữa các lớp.

### Ghi rõ dimension bị lược bỏ

Nếu một báo cáo chỉ có date và page, không thể suy ra hiệu suất query của từng trang. Nếu một bảng query không có page dimension, không thể dùng nó để xác định URL nào xếp hạng cho query đó. Không tự suy diễn dimension không được xuất.

## 12. Giới hạn query ẩn danh và dữ liệu không hiển thị

Google có thể ẩn một số truy vấn để bảo vệ quyền riêng tư. Điều này làm bảng query không bao gồm toàn bộ dữ liệu, ngay cả khi chart tổng quan hiển thị tổng clicks và impressions cao hơn.

### Vì sao query table không khớp chart?

- Một số query có thể bị ẩn danh.
- Bảng có giới hạn số dòng.
- Filter hoặc dimension khác nhau.
- Cấp tổng hợp property và page khác nhau.
- Dữ liệu được cập nhật ở thời điểm khác nhau.
- Search type hoặc date range không giống nhau.

### Cách diễn giải đúng

Nếu tổng clicks trong chart lớn hơn tổng clicks của các query hiển thị, phần chênh lệch không nhất thiết là lỗi export. Nó có thể đến từ truy vấn ẩn danh hoặc các giới hạn dữ liệu khác.

Không cố suy ngược query ẩn danh từ các bảng khác. Không ghép dữ liệu ngoài để nhận dạng người tìm kiếm. Khi báo cáo, ghi:
- Tổng clicks/impressions ở cấp báo cáo.
- Tổng của các query hiển thị.
- Phần chênh lệch chưa thể phân bổ.
- Filter và thời điểm export.

### Không coi query table là mẫu đại diện hoàn hảo

Các query được hiển thị có thể thiên về lượng tìm kiếm cao. Phân tích long-tail cần hiểu rằng một phần truy vấn nhỏ có thể không xuất hiện trong dữ liệu chi tiết.

## 13. Giới hạn số dòng và cách phân trang

Giao diện, API và các báo cáo có thể giới hạn số dòng trả về. Việc xuất file không bảo đảm mọi tổ hợp dữ liệu đã được cung cấp.

### Giao diện

Bảng trong giao diện thường chỉ hiển thị hoặc xuất một tập dòng giới hạn. Hãy xem tổng quan chart và metadata filter, không giả định file export là toàn bộ dữ liệu.

### API

API có giới hạn row per request và quota. Có thể dùng start row hoặc phân đoạn request khi endpoint hỗ trợ, nhưng:
- Dữ liệu trả về có thể chỉ là các dòng hàng đầu theo cách hệ thống chọn.
- Phân trang không nhất thiết biến API thành bản xuất đầy đủ mọi query.
- Nhiều request có thể tạo dữ liệu trùng nếu ranh giới thời gian/filter không nhất quán.
- Quota có thể bị tiêu thụ nhanh khi truy vấn nhiều tổ hợp.

### Cách giảm rủi ro

- Chỉ yêu cầu dimension cần thiết.
- Chia theo ngày hoặc segment.
- Lưu số dòng trả về và trạng thái phân trang.
- Ghi lại filter.
- Kiểm tra xem ngày nào đạt row cap.
- Đối chiếu với BigQuery nếu có.
- Gắn cờ các tập dữ liệu có khả năng bị cắt.

Không đặt cờ complete chỉ vì API trả HTTP 200.

## 14. Hiểu aggregation type và khác biệt page/property

Search Console có thể tổng hợp dữ liệu ở cấp property hoặc page tùy báo cáo và dimensions được chọn. Điều này ảnh hưởng tới cách đếm impressions và clicks.

### Property-level

Ở cấp property, dữ liệu phản ánh hiệu suất của property theo cách Search Console tổng hợp. Khi nhiều URL của cùng website xuất hiện cho một truy vấn, cách đếm property-level có thể khác với tổng các bản ghi page-level.

### Page-level

Ở cấp page, mỗi URL được ghi nhận theo quy tắc của báo cáo. Nếu nhiều URL từ cùng property xuất hiện, tổng page-level có thể khác tổng property-level.

### Hệ quả

- Không cộng page-level rows rồi so trực tiếp với property-level total mà không xét aggregation.
- Không join hai bảng khác grain rồi sum metrics.
- Ghi aggregation type trong metadata nếu nguồn cung cấp.
- Giữ riêng các bảng property và page.
- Khi cần báo cáo tổng, chọn một grain làm nguồn chính.

### Canonical URL

Dimension page trong GSC thường phản ánh URL được hệ thống quy về theo cách xử lý canonical của Google, không nhất thiết là URL mà người dùng đã nhập hoặc URL trong một liên kết cụ thể. Khi điều tra migration hoặc canonicalization, cần giữ mapping giữa URL quan sát được và URL chuẩn nội bộ.

## 15. Thiết kế schema lưu trữ dữ liệu GSC

Schema rõ ràng giúp dữ liệu có thể tái sử dụng và truy vết.

### Trường dữ liệu khuyến nghị

| Trường | Ý nghĩa |
|---|---|
| property_id | Property được truy vấn |
| property_scope | Domain hoặc URL-prefix |
| data_date | Ngày dữ liệu tìm kiếm |
| extracted_at | Thời điểm hệ thống lấy dữ liệu |
| source_method | UI, API hoặc BigQuery |
| search_type | Web, image, video hoặc loại khác |
| dimension_grain | Cấp độ dimensions của bản ghi |
| query | Truy vấn nếu có và được cung cấp |
| page | URL page nếu có |
| country | Quốc gia nếu có |
| device | Thiết bị nếu có |
| search_appearance | Loại hiển thị nếu có |
| clicks | Số clicks |
| impressions | Số impressions |
| ctr | CTR nguồn nếu được cung cấp |
| position | Average position nguồn nếu được cung cấp |
| data_state | Final, fresh hoặc trạng thái tương ứng nếu có |
| aggregation_type | Property/page hoặc loại aggregation |
| filter_signature | Mã hóa cấu hình filter |
| export_run_id | ID của lần thu thập |
| schema_version | Phiên bản schema nội bộ |

Không phải nguồn nào cũng có đủ tất cả trường. Dùng null hoặc trường metadata riêng, không tự điền giá trị giả.

### Tách raw, normalized và mart

**Raw layer:** lưu dữ liệu đúng như nguồn xuất, không sửa trực tiếp.

**Normalized layer:** chuẩn hóa kiểu dữ liệu, date, URL, dimension và key.

**Analytics mart:** bảng phục vụ báo cáo theo grain đã định nghĩa.

Cách phân lớp này giúp có thể sửa quy tắc chuẩn hóa mà không phải thu thập lại mọi dữ liệu.

### Lưu provenance

Mỗi dòng hoặc mỗi batch cần truy được:
- Nguồn.
- Property.
- Ngày dữ liệu.
- Thời điểm export.
- Filter.
- Search type.
- Công cụ hoặc phiên bản pipeline.
- Trạng thái hoàn tất.

Không xóa metadata khi hợp nhất dữ liệu.

## 16. Thiết kế khóa dữ liệu và tránh trùng lặp

Cần xác định một bản ghi được nhận diện bằng những dimension nào.

### Ví dụ khóa theo grain

Property daily:

~~~text
property_id + data_date + search_type
~~~

Page daily:

~~~text
property_id + data_date + search_type + page
~~~

Query daily:

~~~text
property_id + data_date + search_type + query
~~~

Query-country-page:

~~~text
property_id + data_date + search_type + query + country + page
~~~

Đây là khóa logic minh họa. Nếu nguồn có thêm dimension hoặc aggregation type, phải đưa chúng vào khóa hoặc tách bảng.

### Idempotent ingestion

Pipeline nên chạy lại cùng một ngày mà không tạo bản ghi trùng. Có thể:
- Dùng MERGE theo khóa logic.
- Xóa và nạp lại partition trong phạm vi kiểm soát.
- Lưu từng snapshot theo export_run_id.
- Giữ raw history để so sánh.
- Ghi trạng thái batch thành công/thất bại.

Không append dữ liệu lặp mà không có deduplication.

### URL normalization

Nếu chuẩn hóa URL:
- Giữ raw page URL.
- Tạo normalized page URL riêng.
- Ghi quy tắc xử lý host, protocol, query và trailing slash.
- Không gộp URL khác nội dung.
- Giữ mapping redirect/canonical khi cần.

Việc chuẩn hóa không được làm mất khả năng truy ngược dữ liệu nguồn.

## 17. Xây dựng chuỗi lịch sử theo ngày

Daily grain là nền tảng linh hoạt cho phần lớn phân tích xu hướng. Từ dữ liệu ngày có thể tổng hợp tuần, tháng và quý.

### Vì sao nên giữ dữ liệu ngày?

- Phát hiện sự cố bắt đầu từ ngày nào.
- So sánh trước và sau deploy.
- Kiểm tra mùa vụ và ngày trong tuần.
- Phân tích biến động theo campaign.
- Tổng hợp theo nhiều khoảng thời gian khác nhau.
- Tránh mất chi tiết khi chỉ lưu số tháng.

### Các lớp lịch sử

Có thể duy trì:
- Daily property summary.
- Daily page performance.
- Daily query performance.
- Daily country/device breakdown.
- Daily search appearance.
- Daily export metadata.

Không cần lưu mọi tổ hợp nếu chi phí quá lớn. Hãy ưu tiên các bảng có thể phục vụ câu hỏi phân tích cốt lõi.

### Lịch thu thập

Một quy trình thường gồm:
1. Lấy dữ liệu ngày gần nhất khi có thể.
2. Gắn trạng thái provisional nếu chưa final.
3. Chạy lại cửa sổ ngày gần đây để nhận cập nhật.
4. Upsert vào bảng normalized.
5. Lưu snapshot raw.
6. Kiểm tra ngày thiếu và số dòng bất thường.
7. Đánh dấu ngày hoàn tất theo quy tắc nội bộ.

## 18. Cập nhật trễ, backfill và snapshot

Dữ liệu GSC có thể được cập nhật sau lần thu thập đầu tiên. Pipeline cần xử lý late-arriving data.

### Ba thời điểm cần phân biệt

- data_date: ngày hiệu suất tìm kiếm xảy ra.
- extracted_at: thời điểm dữ liệu được lấy.
- finalized_at: thời điểm nhóm coi ngày đó đã ổn định theo quy tắc nội bộ.

Không dùng extracted_at làm ngày tìm kiếm.

### Cửa sổ backfill

Có thể chạy lại một số ngày gần nhất theo lịch. Ví dụ, pipeline mỗi ngày tải lại 7 ngày gần nhất để cập nhật dữ liệu mới. Số ngày là tham số vận hành cần điều chỉnh theo độ trễ quan sát được, không phải quy tắc bắt buộc của Google.

### Lưu snapshot thay đổi

Ví dụ cùng ngày 2026-11-10:
- Snapshot đầu: 95 clicks, extracted_at 2026-11-12.
- Snapshot sau: 101 clicks, extracted_at 2026-11-14.
- Giá trị nội bộ được chọn: 101 clicks sau khi đạt điều kiện ổn định.

Giữ cả hai snapshot để biết dữ liệu đã được điều chỉnh. Nếu chỉ ghi đè mà không lưu lịch sử, nhóm không thể giải thích vì sao báo cáo tuần trước khác báo cáo hiện tại.

### Backfill lịch sử cũ

Khi nhập dữ liệu từ CSV hoặc hệ thống cũ:
- Ghi source_method là historical import.
- Ghi khoảng ngày và property.
- Lưu filter và dimension nếu biết.
- Ghi giới hạn dòng hoặc dữ liệu bị thiếu.
- Không ghép với dữ liệu API như thể hai tập có độ bao phủ giống nhau.

## 19. Quản lý timezone và lịch báo cáo

Thời điểm dữ liệu trong GSC có thể khác timezone của GA4, CRM hoặc hệ thống nội bộ. Nếu không chuẩn hóa, so sánh ngày có thể lệch.

### Những gì cần ghi

- Timezone dùng trong báo cáo nguồn.
- Timezone dùng trong analytics.
- Timezone của warehouse.
- Quy tắc chuyển ngày.
- Ngày bắt đầu và kết thúc theo nguồn.
- Thời điểm dữ liệu được xem là final.

Báo cáo GSC thường dùng mốc ngày theo Pacific Time; GA4 có thể dùng timezone được cấu hình cho property. Cần xác minh cấu hình hiện hành và không mặc định hai hệ thống có cùng ranh giới ngày.

### Không dịch ngày tùy tiện

Nếu dữ liệu GSC có date 2026-11-01, giữ nguyên data_date nguồn. Nếu cần quy đổi để so với GA4, tạo trường reporting_date hoặc bảng mapping riêng, đồng thời lưu date gốc.

### So sánh đúng kỳ

- So cùng số ngày.
- So cùng ngày trong tuần khi cần.
- Dùng cùng timezone hoặc ghi rõ khác biệt.
- Xem xét ngày lễ và mùa vụ.
- Không so một tháng đã đủ dữ liệu với tháng hiện tại mới có một phần dữ liệu.

## 20. Tổng hợp tuần, tháng và quý đúng cách

Tổng hợp từ daily data cần tuân thủ quy tắc của từng metric.

### Clicks và impressions

Có thể cộng theo khoảng thời gian nếu:
- Cùng property.
- Cùng search type.
- Cùng grain.
- Cùng filter và phạm vi.
- Không có duplicate records.

### CTR

Tính lại từ tổng:

\[
CTR_{period} =
\frac{\sum Clicks}{\sum Impressions}\times100\%
\]

Không lấy trung bình CTR ngày nếu mỗi ngày có lượng impressions khác nhau.

### Average position

Nếu cần tạo trung bình có trọng số, có thể tính:

\[
Position_{weighted} =
\frac{\sum(Position_i \times Impressions_i)}
{\sum Impressions_i}
\]

Chỉ dùng khi các dòng có cùng định nghĩa và grain tương thích. Đây là phép tổng hợp tham khảo; không cộng hoặc lấy trung bình position từ những bảng có aggregation khác nhau.

### So sánh kỳ

Ví dụ:
- Clicks tăng 12%.
- Impressions tăng 5%.
- CTR tăng từ 2,50% lên 2,67%, tương đương tăng 0,17 điểm phần trăm.

Phân biệt:
- Tăng 0,17 điểm phần trăm.
- Tăng tương đối khoảng 6,7% so với CTR ban đầu.

Hai cách biểu diễn khác nhau và cần ghi đúng.

## 21. Những lỗi tổng hợp thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
|---|---|---|
| Cộng property và page totals | Khác aggregation, có thể đếm trùng | Giữ grain riêng |
| Cộng query rows để khớp chart | Query ẩn danh hoặc row limit | Ghi phần chênh lệch |
| Trung bình cộng CTR | Mỗi dòng có mẫu số khác | Tính clicks / impressions |
| Trung bình position không trọng số | Dòng ít impressions có trọng lượng ngang dòng lớn | Dùng phương pháp có trọng số khi phù hợp |
| Join page với query chỉ bằng date | Tạo many-to-many và nhân metrics | Join theo khóa đúng hoặc tạo mart riêng |
| Gộp search types | Mất khác biệt bề mặt tìm kiếm | Giữ search_type |
| Gộp property khác scope | Đếm chồng lặp hoặc thiếu URL | Mapping và dedup theo phạm vi |
| Coi query table là đầy đủ | Bỏ qua query ẩn danh và giới hạn | Ghi coverage caveat |
| Dùng extraction date thay data date | Xu hướng bị lệch ngày | Lưu hai trường riêng |
| Ghi đè snapshot | Mất lịch sử cập nhật trễ | Lưu raw snapshots và upsert normalized |

## 22. Ví dụ thực hành: xây chuỗi lịch sử từ dữ liệu ngày

Giả sử nhóm xuất dữ liệu query-level cho một search type và một property. File chỉ có các query được hiển thị trong báo cáo, không bao gồm mọi truy vấn ẩn danh.

### Dữ liệu giả định

| Query | Clicks | Impressions | CTR | Average position |
|---|---:|---:|---:|---:|
| seo audit | 120 | 4.000 | 3,00% | 5,0 |
| technical seo audit | 30 | 1.000 | 3,00% | 8,0 |
| seo crawl | 20 | 500 | 4,00% | 6,0 |
| **Tổng các dòng hiển thị** | **170** | **5.500** | — | — |

### Tính CTR tổng của các dòng hiển thị

\[
CTR = \frac{170}{5500}\times100\% \approx 3.09\%
\]

### Tính average position có trọng số impressions

\[
Position =
\frac{(4000\times5)+(1000\times8)+(500\times6)}{5500}
\]

\[
Position = \frac{31000}{5500}\approx5.64
\]

Đây là chỉ số tổng hợp của ba dòng query trong ví dụ, không phải tổng position chính thức của toàn property.

### Đối chiếu với chart

Giả sử chart property-level trong cùng ngày hiển thị:
- 200 clicks.
- 6.000 impressions.

Query table chỉ có 170 clicks và 5.500 impressions. Phần chênh lệch có thể liên quan tới query ẩn danh, giới hạn dòng hoặc khác biệt aggregation/filter. Không tự tạo thêm một query “unknown” rồi phân bổ clicks vào các nhóm từ khóa.

### Lưu lịch sử

Lưu:
- Snapshot query rows.
- Property daily totals riêng.
- Date và search type.
- Filter signature.
- Extracted_at.
- Ghi chú rằng query rows không đầy đủ.

Không cộng query table vào property summary. Đây là hai grain phục vụ hai câu hỏi khác nhau.

## 23. Ví dụ phân tích xu hướng theo tháng

Giả sử bảng property daily đã được chuẩn hóa và tổng hợp theo cùng search type, property và timezone nguồn.

### Dữ liệu giả định

| Tháng | Clicks | Impressions | CTR | Average position tổng hợp |
|---|---:|---:|---:|---:|
| Tháng 11 | 10.000 | 400.000 | 2,50% | 8,2 |
| Tháng 12 | 11.200 | 420.000 | 2,67% | 7,9 |

### Tính thay đổi

Clicks:

\[
\frac{11200-10000}{10000}\times100\%=12\%
\]

Impressions:

\[
\frac{420000-400000}{400000}\times100\%=5\%
\]

CTR:
- Tháng 11: 2,50%.
- Tháng 12: 2,67%.
- Chênh lệch: +0,17 điểm phần trăm.

Average position giảm từ 8,2 xuống 7,9, tức vị trí trung bình cải thiện theo cách diễn giải của metric này. Không nên kết luận toàn bộ tăng trưởng đến từ SEO nếu còn thay đổi mùa vụ, nội dung, SERP hoặc tracking.

### Phân tích sâu hơn

Tiếp tục phân rã theo:
- Branded và non-branded query.
- Page type.
- Country.
- Device.
- Search appearance.
- Nhóm trang đã triển khai thay đổi.
- Nhóm trang đối chứng hoặc không thay đổi.

Giữ các dimension riêng để tìm nguồn tăng trưởng thay vì chỉ nhìn tổng property.

## 24. Kết hợp GSC với GA4 và dữ liệu kinh doanh

GSC và GA4 đo những giai đoạn khác nhau của hành trình. Việc nối dữ liệu hữu ích nhưng không nên kỳ vọng clicks bằng sessions.

### Khác biệt chính

| GSC | GA4 |
|---|---|
| Click từ kết quả tìm kiếm | Session và event trên website |
| Query và search appearance | Source/medium, landing page, event |
| Impression | Không có metric tương đương trực tiếp |
| Average position | Không có metric tương đương trực tiếp |
| Data date theo quy tắc GSC | Date theo timezone property |
| Có thể ẩn một số query | Có thể thiếu dữ liệu do consent/tracking |

### Vì sao clicks và sessions không bằng nhau?

- Người dùng có thể nhấp nhưng trang không tải xong.
- Một click có thể không tạo session được ghi nhận.
- Consent hoặc ad blocker có thể chặn analytics.
- Redirect hoặc cross-domain có thể thay đổi attribution.
- Một session có thể phát sinh từ nhiều tương tác.
- Timezone và ranh giới ngày khác nhau.
- GSC và GA4 có định nghĩa cùng phạm vi khác nhau.

### Nối dữ liệu ở cấp page và date

Có thể so sánh theo:
- Page hoặc landing page sau khi chuẩn hóa URL.
- Date đã ghi rõ timezone.
- Search type và channel mapping.
- Country/device khi có cùng định nghĩa.
- Segment URL.

Không join query-level GSC với mọi event GA4 chỉ bằng date. GA4 thường không cung cấp query tìm kiếm tự nhiên tương ứng để nối từng người dùng với từng truy vấn.

### Nối với CRM

Nếu mục tiêu là lead hoặc doanh thu:
- Dùng landing page, campaign ID hoặc asset ID khi phù hợp.
- Đồng bộ trạng thái lead bằng ID nội bộ.
- Giữ chính sách quyền riêng tư.
- Không đưa thông tin cá nhân vào query hoặc UTM.
- Phân biệt conversion được quan sát với kết quả được quy kết.

## 25. Thiết kế pipeline thu thập định kỳ

Một pipeline đáng tin cậy cần có lịch chạy, retry, kiểm tra, lưu raw và khả năng chạy lại.

### Luồng xử lý đề xuất

**Bước 1: Lập lịch**

Chọn giờ chạy dựa trên độ trễ dữ liệu và thời gian xử lý.

**Bước 2: Xác định ngày cần lấy**

Lấy ngày mới và một cửa sổ backfill gần nhất theo chính sách nội bộ.

**Bước 3: Truy vấn theo property và search type**

Giữ cấu hình dimension và filter cố định cho từng dataset.

**Bước 4: Lưu raw response**

Lưu response hoặc export gốc cùng metadata.

**Bước 5: Kiểm tra dữ liệu**

Kiểm tra ngày, số dòng, schema, metrics âm hoặc bất thường, lỗi request và quota.

**Bước 6: Chuẩn hóa**

Chuyển kiểu dữ liệu, chuẩn hóa URL, dimension keys và data state.

**Bước 7: Upsert vào warehouse**

Dùng khóa theo grain để tránh duplicate.

**Bước 8: Cập nhật mart**

Tạo bảng ngày, tuần, tháng và dashboard.

**Bước 9: Phát cảnh báo**

Thông báo khi thiếu ngày, row count thay đổi bất thường, export thất bại hoặc schema thay đổi.

~~~mermaid
flowchart TD
    A["Chọn property, search type và khoảng ngày"] --> B["Gọi UI/API hoặc nhận BigQuery export"]
    B --> C["Lưu raw snapshot và metadata"]
    C --> D["Kiểm tra schema, ngày, số dòng và trạng thái"]
    D --> E{"Dữ liệu hợp lệ?"}
    E -- "Không" --> F["Ghi lỗi, cảnh báo và retry có kiểm soát"]
    F --> B
    E -- "Có" --> G["Chuẩn hóa dimensions và metrics"]
    G --> H["Upsert theo grain và khóa logic"]
    H --> I["Tạo daily/weekly/monthly marts"]
    I --> J["Dashboard và phân tích"]
~~~

### Nguyên tắc vận hành

- Không để lỗi một property làm dừng mọi property nếu có thể tách batch.
- Retry có backoff và giới hạn.
- Ghi trạng thái từng ngày và search type.
- Lưu cấu hình filter có version.
- Không thay đổi schema âm thầm.
- Có thể chạy lại mà không nhân đôi dữ liệu.
- Theo dõi chi phí API và warehouse.

## 26. Kiểm tra chất lượng và tính đầy đủ của chuỗi lịch sử

Dữ liệu được xuất thành công vẫn có thể sai về phạm vi hoặc thiếu dimension.

### Kiểm tra kỹ thuật

- Property đúng.
- Search type đúng.
- Date range đúng.
- Timezone được ghi.
- Filter signature nhất quán.
- Schema đúng phiên bản.
- Data type hợp lệ.
- Không duplicate theo key.
- Không thiếu partition hoặc ngày ngoài dự kiến.
- Trạng thái dữ liệu được lưu.

### Kiểm tra logic metrics

- Clicks và impressions không âm.
- CTR trong khoảng hợp lệ theo định nghĩa nguồn.
- Position có giá trị hợp lệ khi có impressions.
- Dòng không có impressions không được diễn giải CTR như một tỷ lệ có ý nghĩa.
- Tổng theo thời gian không bị nhân đôi.
- Tỷ lệ được tính lại từ tổng metrics gốc.

### Kiểm tra đối chiếu

Chọn một số ngày và filter đại diện:
- So property totals với giao diện GSC.
- So một số page rows.
- So search type.
- So query table và chart, ghi phần chênh lệch.
- So API với BigQuery nếu có cả hai.
- Kiểm tra ngày vừa được cập nhật.

Không yêu cầu mọi bảng phải cộng lại thành một tổng duy nhất khi chúng khác grain hoặc có dữ liệu ẩn danh.

## 27. Quản trị thay đổi schema và quy trình export

Giao diện, API và schema BigQuery có thể thay đổi. Pipeline cần phát hiện thay đổi thay vì âm thầm làm hỏng dữ liệu.

### Những thay đổi cần theo dõi

- Field mới hoặc bị loại.
- Kiểu dữ liệu thay đổi.
- Dimension mới.
- Tên bảng hoặc cột thay đổi.
- Search type mới hoặc thay đổi hỗ trợ.
- Thay đổi quota hoặc giới hạn request.
- Thay đổi lịch xuất.
- Thay đổi quyền truy cập.
- Thay đổi property scope sau migration.

### Schema versioning

Mỗi lần thay đổi:
1. Ghi phiên bản schema.
2. Lưu mẫu raw mới.
3. Kiểm tra tương thích.
4. Cập nhật transformation.
5. Chạy lại test trên mẫu.
6. Ghi ngày áp dụng.
7. Không xóa dữ liệu cũ nếu chưa có kế hoạch migration.

### Lưu cấu hình truy vấn

Mỗi dataset nên có:
- Dataset name.
- Property.
- Search type.
- Dimensions.
- Filters.
- Date window.
- Source method.
- Row/pagination settings.
- Schedule.
- Owner.
- Schema version.

Cấu hình được lưu trong hệ thống quản lý phù hợp, không phụ thuộc trí nhớ của người chạy export.

## 28. Bảo mật, quyền truy cập và chi phí dữ liệu

Dữ liệu Search Console có thể tiết lộ chiến lược nội dung, nhu cầu tìm kiếm và hiệu suất kinh doanh. Cần quản lý quyền truy cập như dữ liệu nội bộ.

### Quyền truy cập

- Chỉ cấp quyền property cần thiết.
- Dùng service account hoặc OAuth theo chính sách tổ chức.
- Không chia sẻ token trong file hoặc chat.
- Thu hồi quyền khi không còn sử dụng.
- Giới hạn quyền BigQuery theo dataset/table.
- Ghi log hoạt động truy vấn và export.
- Tránh đưa dữ liệu nhạy cảm vào dashboard công khai.

### Chi phí BigQuery

- Lưu ý storage và query processing.
- Dùng partition pruning theo ngày.
- Chỉ chọn cột cần thiết.
- Tránh SELECT * trên bảng lớn.
- Tổng hợp mart cho dashboard thường dùng.
- Theo dõi bytes processed.
- Đặt budget hoặc cảnh báo chi phí nếu tổ chức hỗ trợ.

### Chính sách retention

Giữ raw và normalized theo thời hạn phù hợp mục tiêu, chi phí và chính sách tổ chức. Không mặc định phải lưu vô thời hạn mọi dữ liệu chi tiết. Ghi rõ dữ liệu nào được giữ, dữ liệu nào được tổng hợp và khi nào được xóa.

## 29. Những sai lầm thường gặp khi xuất và lưu lịch sử GSC

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ lưu file UI export | Thiếu tính lặp lại và dễ mất lịch sử | Lưu raw, metadata và lịch định kỳ |
| Coi UI export là toàn bộ dữ liệu | Bỏ sót rows ngoài giới hạn | Ghi giới hạn và đối chiếu nguồn |
| Coi API là full dump | Thiếu query hoặc rows | Dùng API đúng giới hạn, xem xét bulk export |
| Bật BigQuery rồi kỳ vọng backfill | Thiếu dữ liệu trước ngày bật | Xuất lịch sử còn có thể truy cập trước đó |
| Trộn property khác scope | Tổng sai hoặc đếm trùng | Mapping property và segment |
| Gộp search types | Mất nguồn biến động | Giữ search_type |
| Không ghi dimensions | Không biết grain | Lưu dimension signature |
| Cộng query rows để khớp chart | Diễn giải sai query ẩn danh | Ghi phần chênh lệch |
| Trung bình CTR | Sai tỷ lệ tổng | Tính từ tổng clicks/impressions |
| Trung bình position tùy tiện | Sai trọng số | Tổng hợp theo impressions khi phù hợp |
| Join bảng khác grain | Nhân đôi metrics | Thiết kế khóa và mart riêng |
| Dùng extract date thay data date | Lệch xu hướng | Lưu cả hai thời điểm |
| Không xử lý late data | Lịch sử không ổn định | Backfill cửa sổ gần nhất |
| So GSC clicks với GA4 sessions như nhau | Kết luận tracking sai | Hiểu khác biệt định nghĩa |
| Không ghi timezone | So sánh ngày lệch | Lưu timezone và quy tắc chuyển |
| Ghi đè snapshot | Mất dấu cập nhật | Lưu snapshot và upsert |
| Không quản lý schema version | Pipeline hỏng âm thầm | Schema validation và versioning |
| Lưu credential trong script | Rủi ro bảo mật | Secret manager và quyền tối thiểu |

## 30. Checklist nghiệm thu chuỗi lịch sử Search Console

### Phạm vi và phương thức

- [ ] Đã xác định câu hỏi phân tích.
- [ ] Đã chọn đúng property và scope.
- [ ] Đã ghi search type.
- [ ] Đã chọn UI, API hoặc BigQuery theo nhu cầu.
- [ ] Đã ghi filter và dimensions.
- [ ] Đã kiểm tra giới hạn dòng, quota và query anonymization.
- [ ] Đã xác định ngày bắt đầu lưu lịch sử.
- [ ] Đã kiểm tra khả năng backfill.

### Schema và lịch sử

- [ ] Có data_date và extracted_at riêng.
- [ ] Có property_id và search_type.
- [ ] Có grain và dimension signature.
- [ ] Có raw layer và normalized layer.
- [ ] Có khóa logic chống duplicate.
- [ ] Có snapshot hoặc lịch sử cập nhật.
- [ ] Có data state khi nguồn cung cấp.
- [ ] Có timezone và quy tắc ngày.
- [ ] Có schema version.

### Tổng hợp và phân tích

- [ ] CTR được tính từ tổng clicks/impressions.
- [ ] Position được tổng hợp có trọng số khi phù hợp.
- [ ] Property-level và page-level được giữ riêng.
- [ ] Query table không bị coi là đầy đủ.
- [ ] Search types không bị gộp ngoài ý muốn.
- [ ] GSC clicks và GA4 sessions được diễn giải đúng.
- [ ] Weekly/monthly mart dùng cùng phạm vi và grain.
- [ ] Có thể tái tạo báo cáo từ raw data.

### Vận hành và quản trị

- [ ] Pipeline có retry và cảnh báo.
- [ ] Có kiểm tra ngày thiếu và row count bất thường.
- [ ] Có theo dõi schema và quota.
- [ ] Quyền truy cập được giới hạn.
- [ ] Credential được quản lý an toàn.
- [ ] Có theo dõi chi phí warehouse.
- [ ] Có chính sách retention.
- [ ] Có owner và lịch kiểm tra định kỳ.

## Kết luận

Xuất dữ liệu Search Console và xây dựng chuỗi lịch sử là công việc quản trị dữ liệu, không chỉ là tải một bảng CSV. Hãy bắt đầu từ câu hỏi phân tích, xác định property, search type, dimensions và grain, sau đó chọn giao diện, Search Analytics API hoặc BigQuery Bulk Export theo quy mô và nhu cầu. Mỗi phương thức có giới hạn về dòng, quota, query ẩn danh, lịch sử và độ trễ; cần ghi rõ thay vì coi dữ liệu trả về là toàn bộ dữ liệu tìm kiếm.

Lưu raw snapshots cùng metadata, chuẩn hóa ở lớp riêng, xác định khóa theo grain và xử lý cập nhật trễ bằng backfill có kiểm soát. Khi tổng hợp, cộng clicks và impressions, tính lại CTR, xử lý average position có trọng số khi phù hợp và giữ property-level khác page-level. Ghi timezone, ngày dữ liệu và ngày trích xuất; đối chiếu GSC với GA4 theo đúng định nghĩa; quản lý schema, quyền truy cập và chi phí. Một chuỗi lịch sử đáng tin cậy phải có thể tái lập, giải thích được phần dữ liệu thiếu và hỗ trợ quyết định SEO qua nhiều kỳ, thay vì chỉ tạo ra những con số trông có vẻ liên tục.
