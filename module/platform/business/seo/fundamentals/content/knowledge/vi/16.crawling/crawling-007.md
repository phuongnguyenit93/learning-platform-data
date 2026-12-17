# Phân tích log để biết bot truy cập trang nào và với tần suất nào

Trong chương **Thu thập dữ liệu**, bài học này hướng dẫn đọc access log để hiểu trình thu thập dữ liệu của công cụ tìm kiếm đã gửi yêu cầu đến website như thế nào: bot truy cập URL nào, vào thời điểm nào, bao nhiêu lần, nhận trạng thái phản hồi gì và có gặp lỗi hoặc bị tiêu tốn lượt crawl vào những URL ít giá trị hay không. Phân tích log giúp nhìn thấy hoạt động thực tế tại máy chủ hoặc lớp hạ tầng ghi log, bổ sung cho dữ liệu crawl và báo cáo lập chỉ mục.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Log máy chủ cung cấp bằng chứng về các yêu cầu thực sự đi qua điểm ghi log. Khi kết hợp dữ liệu này với URL, loại trang, sitemap, Search Console và lịch sử phát hành, đội SEO có thể xác định trang quan trọng có được bot ghé thăm hay không, tần suất ra sao và những mẫu truy cập nào cần điều tra.

Sau bài học, bạn có thể:

- Xác định nguồn log phù hợp và hiểu phạm vi quan sát của từng nguồn.
- Đọc các trường phổ biến trong access log và chuẩn hóa dữ liệu thời gian, URL, mã phản hồi.
- Xác minh yêu cầu đến từ Googlebot hoặc bot tìm kiếm khác thay vì tin vào user-agent đơn thuần.
- Phân tích số lần truy cập theo URL, nhóm trang, bot, ngày và trạng thái HTTP.
- Đánh giá tần suất crawl, khoảng cách giữa các lần truy cập và xu hướng theo thời gian.
- Phát hiện crawl lãng phí do URL tham số, trang trùng lặp, redirect, lỗi máy chủ hoặc tài nguyên ít giá trị.
- Kết hợp log với Search Console và dữ liệu website để chẩn đoán vấn đề.
- Xây dựng báo cáo, ưu tiên hành động và kiểm tra kết quả sau khi sửa.

## 1. Access log cho biết điều gì?

Access log (nhật ký truy cập) ghi lại các yêu cầu HTTP mà một máy chủ hoặc lớp hạ tầng nhận được. Tùy cấu hình, mỗi dòng có thể cho biết địa chỉ IP gửi yêu cầu, thời gian, phương thức HTTP, URL, mã phản hồi, dung lượng phản hồi, referrer và user-agent.

Khi bot tìm kiếm truy cập một trang, yêu cầu đó có thể được ghi vào log tại web server, reverse proxy, load balancer hoặc CDN. Phân tích log cho phép trả lời những câu hỏi mà báo cáo hiệu suất tìm kiếm không thể hiện trực tiếp:

- Googlebot đã yêu cầu URL nào trong khoảng thời gian khảo sát?
- Những nhóm trang nào được ghé thăm thường xuyên?
- URL nào lâu rồi chưa thấy bot truy cập trong log?
- Bot có thường xuyên yêu cầu URL tham số, URL trùng lặp hoặc trang chuyển hướng không?
- Tỷ lệ yêu cầu nhận `200`, `3xx`, `4xx`, `5xx` là bao nhiêu?
- Có thời điểm nào bot tăng yêu cầu, giảm yêu cầu hoặc gặp lỗi hàng loạt không?
- Bot truy cập tài nguyên nội dung chính hay dành nhiều yêu cầu cho tài nguyên phụ?

Log phản ánh yêu cầu đã đến điểm ghi log. Nó không tự cho biết một URL đã được lập chỉ mục, có thứ hạng hay được người dùng nhìn thấy trong kết quả tìm kiếm hay không. Đây là điểm cần phân biệt trong suốt quá trình phân tích.

## 2. Nguồn log và phạm vi quan sát

Một website có thể ghi log ở nhiều lớp. Mỗi lớp nhìn thấy một phần khác nhau của lưu lượng.

| Nguồn | Thường ghi nhận | Điểm cần lưu ý |
|---|---|---|
| Web server (Nginx, Apache, IIS) | Yêu cầu đến máy chủ web, URL, trạng thái và thời gian | Có thể không thấy yêu cầu đã được CDN phục vụ hoàn toàn từ cache |
| CDN/edge | Yêu cầu đến mạng phân phối nội dung, cache status, edge status và quốc gia/điểm hiện diện | Thường là nơi quan sát tốt bot được phục vụ từ cache; cần biết log ghi trước hay sau cache |
| Load balancer/reverse proxy | Yêu cầu được định tuyến đến các máy chủ ứng dụng | Có thể thấy IP proxy thay vì IP khách nếu không cấu hình trường client IP đáng tin cậy |
| Application log | Hoạt động ở tầng ứng dụng, route, lỗi nghiệp vụ và một số sự kiện xử lý | Không nhất thiết ghi mọi yêu cầu tĩnh hoặc yêu cầu bị chặn trước khi vào ứng dụng |
| Object storage/static hosting | Yêu cầu đến tài nguyên được lưu trữ tĩnh | Định dạng và trường log phụ thuộc nhà cung cấp |

### 2.1. Log ở CDN và log ở origin có thể khác nhau

Nếu CDN trả HTML hoặc hình ảnh từ cache, yêu cầu của bot có thể xuất hiện trong edge log nhưng không xuất hiện trong origin log. Vì vậy, nếu chỉ phân tích log của máy chủ gốc, bạn có thể đánh giá thấp số lần bot thực sự truy cập website.

Ngược lại, một yêu cầu từ CDN đến origin có thể là yêu cầu nội bộ giữa các lớp hạ tầng chứ không phải một lần bot trực tiếp gửi yêu cầu. Cần xác định log đang ghi ở đâu, trường IP nào là IP client và trường nào là IP proxy.

### 2.2. Kiểm tra cấu hình trước khi phân tích

Hãy xác định:

- Log được ghi ở edge, proxy hay origin.
- Những hostname và subdomain nào được bao gồm.
- Có ghi cả HTTP và HTTPS không.
- Có ghi yêu cầu tĩnh như CSS, JavaScript, ảnh và font không.
- Có ghi yêu cầu bị cache, bị chặn hoặc bị từ chối không.
- Log có bị sampling, lọc bot hoặc loại bỏ một số status không.
- Thời gian được ghi theo UTC hay múi giờ khác.
- Dữ liệu được giữ trong bao lâu và có khoảng trống nào không.

Nếu log chỉ bao gồm một máy chủ trong cụm, một vùng CDN hoặc một phần thời gian, hãy ghi rõ phạm vi đó trong báo cáo. Không suy rộng kết quả của một phần hệ thống thành toàn bộ website.

## 3. Hiểu các trường phổ biến trong access log

Định dạng log có thể khác giữa Nginx, Apache, IIS, CDN và nền tảng hosting. Hãy đọc cấu hình log format hoặc tài liệu của nhà cung cấp trước khi viết bộ phân tích.

### 3.1. Các trường quan trọng

| Trường | Ý nghĩa | Dùng trong phân tích SEO |
|---|---|---|
| `remote_addr` / client IP | Địa chỉ IP gửi yêu cầu hoặc địa chỉ client được proxy ghi lại | Xác minh bot, phân biệt proxy và nhóm yêu cầu |
| `time_local` / timestamp | Thời điểm yêu cầu | Gom nhóm theo giờ, ngày, tuần và đo khoảng cách giữa lần crawl |
| `request_method` | Phương thức như GET, HEAD hoặc POST | Phân biệt yêu cầu lấy nội dung với thao tác khác |
| `request_uri` / path | Đường dẫn và có thể gồm query string | Xác định URL bot yêu cầu |
| `status` | Mã phản hồi HTTP | Phân tích thành công, redirect và lỗi |
| `body_bytes_sent` | Số byte phần thân phản hồi được gửi | Nhận biết phản hồi có nội dung hay rỗng, hỗ trợ điều tra tải dữ liệu |
| `http_referer` | URL nguồn giới thiệu nếu có | Có thể hỗ trợ ngữ cảnh, nhưng bot thường không gửi referrer |
| `http_user_agent` | Chuỗi user-agent do client gửi | Phân loại sơ bộ bot và loại trình duyệt |
| `request_time` / duration | Thời gian xử lý yêu cầu | Phát hiện phản hồi chậm hoặc tải máy chủ |
| `upstream_status` | Trạng thái từ máy chủ ứng dụng phía sau proxy | Phân biệt lỗi ở proxy và origin |
| `cache_status` | Trạng thái cache như HIT, MISS hoặc BYPASS | Hiểu yêu cầu có được phục vụ từ cache hay không |

Không phải log nào cũng có đủ các trường này. Nếu thiếu user-agent hoặc client IP, việc xác minh bot có thể không đáng tin cậy. Nếu thiếu request URI, không thể phân tích tần suất theo URL cụ thể.

### 3.2. Ví dụ Combined Log Format

Một dòng Apache/Nginx dạng combined có thể trông như sau:

```text
66.249.66.1 - - [15/Dec/2026:02:15:30 +0000] "GET /huong-dan/kiem-tra-crawl/ HTTP/1.1" 200 18432 "-" "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
```

Có thể đọc các phần chính:

- `66.249.66.1`: địa chỉ IP được ghi trong trường client.
- `15/Dec/2026:02:15:30 +0000`: thời điểm theo UTC.
- `GET`: phương thức yêu cầu.
- `/huong-dan/kiem-tra-crawl/`: path được yêu cầu.
- `200`: mã phản hồi.
- `18432`: số byte phản hồi theo cách định dạng log đang dùng.
- `-`: không có referrer được ghi.
- `Googlebot/2.1`: chuỗi user-agent tự khai báo.

Đây là dòng ví dụ minh họa. IP và user-agent trong một dòng log chưa đủ để xác nhận chắc chắn yêu cầu đến từ Googlebot; cần bước xác minh riêng.

### 3.3. Không nhầm request với pageview

Một lượt truy cập trang của người dùng có thể tạo nhiều request cho HTML, CSS, JavaScript, ảnh và API. Tương tự, bot có thể yêu cầu HTML rồi tiếp tục yêu cầu tài nguyên liên quan. Vì vậy:

- Một dòng log thường tương ứng một request, không phải một phiên truy cập.
- Số request không đồng nghĩa số URL HTML duy nhất.
- Không cộng mọi request tĩnh vào số lần bot crawl nội dung HTML.
- Cần lọc theo loại tài nguyên và mục tiêu phân tích.

Khi đo bot truy cập trang nào, thường bắt đầu với yêu cầu GET/HEAD đến URL HTML hoặc route nội dung. Phân tích ảnh, CSS, JavaScript và tài nguyên khác nên nằm ở báo cáo riêng nếu có mục tiêu kỹ thuật cụ thể.

## 4. Xác minh bot tìm kiếm, không chỉ dựa vào user-agent

User-agent là chuỗi do client gửi và có thể bị giả mạo. Một script bất kỳ có thể tự khai báo là Googlebot. Nếu đếm tất cả dòng có chữ `Googlebot`, báo cáo có thể chứa bot giả hoặc công cụ kiểm tra nội bộ.

### 4.1. Quy trình xác minh Googlebot

Google cung cấp hướng dẫn xác minh crawler bằng DNS và danh sách IP được công bố. Với phương pháp reverse DNS:

1. Lấy địa chỉ IP từ trường client IP đáng tin cậy trong log.
2. Thực hiện reverse DNS lookup để tìm hostname tương ứng.
3. Kiểm tra hostname kết thúc bằng miền được Google công bố cho loại crawler tương ứng, chẳng hạn `googlebot.com` hoặc miền được hướng dẫn chính thức nêu.
4. Thực hiện forward DNS lookup trên hostname đó.
5. Xác nhận địa chỉ IP trả về có chứa IP ban đầu.

Nếu không thỏa điều kiện, không nên phân loại yêu cầu đó là Googlebot đã xác minh chỉ vì user-agent ghi như vậy.

### 4.2. Xác minh bằng danh sách IP chính thức

Google công bố các dải IP cho một số crawler và fetcher. Có thể đối chiếu IP với danh sách chính thức phù hợp, lưu phiên bản danh sách và thời điểm kiểm tra. Danh sách có thể thay đổi, vì vậy không nên đóng cứng một vài IP trong script rồi coi đó là phương pháp duy nhất.

### 4.3. Phân biệt các loại bot và công cụ của Google

Không phải mọi yêu cầu từ Google đều là Googlebot tìm kiếm thông thường. Có thể gặp:

- Googlebot Smartphone hoặc Desktop dùng để crawl nội dung tìm kiếm.
- Googlebot Image hoặc Video cho tài nguyên hình ảnh/video.
- GoogleOther hoặc các crawler phục vụ mục đích khác.
- Google-InspectionTool được dùng trong một số hoạt động kiểm tra URL.
- AdsBot hoặc crawler phục vụ sản phẩm quảng cáo.

Phân loại đúng mục đích giúp tránh gộp hoạt động kiểm tra, quảng cáo hoặc crawl tài nguyên vào số liệu crawl tìm kiếm thông thường. Dùng tài liệu xác minh bot chính thức để nhận diện từng nhóm.

### 4.4. Phân loại bot khác

Các công cụ tìm kiếm khác, công cụ SEO, mạng xã hội và bot giám sát có thể xuất hiện trong log. Hãy tạo nhóm riêng theo danh sách user-agent và phương pháp xác minh tương ứng. Không gộp tất cả bot thành một nhóm “search engine” nếu mục tiêu là phân tích Googlebot.

### 4.5. Xử lý IP client qua proxy

Nếu web server chỉ ghi IP của CDN hoặc reverse proxy, nhiều yêu cầu có thể cùng xuất hiện dưới một IP. Chỉ dùng các header như `X-Forwarded-For` hoặc trường client IP do CDN cung cấp khi chúng được thiết lập bởi proxy tin cậy và không thể bị client bên ngoài tự ý giả mạo trong kiến trúc đó.

Không lấy IP từ một header tùy ý rồi dùng để xác minh bot nếu máy chủ cho phép người gửi tự đặt header. Cần phối hợp với đội hạ tầng để xác định trường IP chuẩn.

## 5. Chuẩn hóa dữ liệu log trước khi thống kê

Log thô thường chứa nhiều định dạng URL, timestamp và trường tùy chọn. Nếu thống kê trực tiếp mà không chuẩn hóa, kết quả có thể đếm trùng hoặc bỏ sót.

### 5.1. Chuẩn hóa thời gian

- Xác định múi giờ gốc của log.
- Chuyển timestamp về một chuẩn thống nhất, thường là UTC.
- Giữ lại múi giờ gốc nếu cần đối chiếu với hệ thống vận hành.
- Phân biệt ngày lịch với khoảng thời gian 24 giờ trượt.
- Kiểm tra log có bị thiếu giờ do rotate, thu thập hoặc đồng bộ thời gian không.

Ví dụ, `15/Dec/2026:02:15:30 +0000` là UTC. Nếu dashboard hiển thị theo giờ Việt Nam (UTC+7), thời điểm tương ứng là 09:15:30 ngày 15/12/2026. Không cộng thêm bảy giờ hai lần khi dữ liệu đã được chuyển múi giờ.

### 5.2. Chuẩn hóa URL

Một nội dung có thể được yêu cầu qua nhiều dạng URL:

- Có hoặc không có dấu `/` cuối.
- Chữ hoa/chữ thường trong path.
- Tham số theo dõi như `utm_source`.
- Tham số lọc, sắp xếp, phân trang hoặc session.
- Mã hóa ký tự URL.
- HTTP/HTTPS hoặc www/non-www.

Không loại bỏ mọi query string một cách máy móc. Một số tham số tạo ra nội dung khác hoặc là chức năng quan trọng; một số khác chỉ phục vụ tracking. Cần xác định quy tắc canonicalization theo cấu trúc website.

Nên giữ hai trường:

- `raw_url`: URL nguyên bản trong log để có thể truy vết.
- `normalized_url` hoặc `url_group`: URL đã chuẩn hóa theo quy tắc phân tích để gom nhóm.

Việc giữ URL gốc giúp tránh mất thông tin khi phát hiện bot liên tục truy cập một nhóm tham số cụ thể.

### 5.3. Phân loại tài nguyên

Có thể phân loại URL thành:

- HTML hoặc route nội dung.
- Ảnh, video và tài nguyên media.
- CSS, JavaScript, font.
- API và endpoint dữ liệu.
- Tài nguyên quản trị hoặc đăng nhập.
- URL tham số, tìm kiếm nội bộ và bộ lọc.

Phân loại theo phần mở rộng tệp chỉ là cách ước lượng. Một route không có đuôi `.html` vẫn có thể trả HTML; endpoint `.json` có thể chứa dữ liệu ứng dụng. Khi cần chính xác, kết hợp Content-Type, cấu hình route hoặc dữ liệu từ CMS.

### 5.4. Lọc request phù hợp

Để trả lời “bot truy cập trang nào”, thường lọc:

- Bot tìm kiếm đã xác minh.
- Hostname thuộc phạm vi website.
- Phương thức GET và HEAD nếu mục tiêu là yêu cầu đọc tài nguyên.
- Route HTML hoặc loại trang đang khảo sát.
- Khoảng thời gian đầy đủ và nhất quán.

Không loại toàn bộ request có status 3xx hoặc 4xx. Chúng là dữ liệu quan trọng để hiểu bot đã gặp chuyển hướng và lỗi nào. Hãy giữ status trong phân tích và phân nhóm riêng.

## 6. Phân tích bot truy cập URL nào

Sau khi xác minh bot và chuẩn hóa log, hãy tổng hợp request theo URL hoặc nhóm URL.

### 6.1. Bảng tổng hợp cơ bản

Một bảng theo URL có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| URL hoặc URL group | Trang hoặc nhóm trang được yêu cầu |
| Page type | Sản phẩm, danh mục, bài viết, địa phương, hệ thống... |
| Verified bot type | Googlebot Smartphone, Googlebot Desktop hoặc bot khác đã xác minh |
| Request count | Tổng số request phù hợp trong khoảng thời gian |
| Active crawl days | Số ngày có ít nhất một request |
| First seen / Last seen | Lần đầu và lần cuối xuất hiện trong log |
| Status distribution | Phân bố 2xx, 3xx, 4xx, 5xx và trạng thái khác |
| Unique URLs | Số URL khác nhau trong nhóm nếu đang thống kê theo pattern |
| Response time | Thời gian xử lý nếu log có trường này |
| Cache status | HIT, MISS hoặc trạng thái tương ứng nếu có |

### 6.2. Sắp xếp theo số request

Sắp xếp giảm dần theo request count giúp tìm URL được bot yêu cầu nhiều nhất. Tuy nhiên, số request cao không tự động là tốt.

Một URL có thể nhận nhiều request vì:

- Nội dung thay đổi thường xuyên và cần được kiểm tra lại.
- Trang là trang chủ hoặc danh mục lớn có vai trò quan trọng.
- Có nhiều liên kết nội bộ trỏ đến URL.
- URL tạo nhiều biến thể tham số.
- Trang liên tục redirect hoặc trả lỗi khiến bot thử lại.
- Một hệ thống có nhiều crawler hoặc nhiều loại Googlebot.

Hãy đọc request count cùng status, page type, URL pattern và mục tiêu trang.

### 6.3. Tìm URL ít được truy cập hoặc không thấy trong log

Đối chiếu danh sách URL chuẩn từ CMS hoặc sitemap với tập URL đã xuất hiện trong log. Các URL không xuất hiện có thể:

- Chưa được bot yêu cầu trong khoảng thời gian log.
- Chưa được phát hiện hoặc chưa có liên kết nội bộ đủ rõ.
- Bị chặn bởi robots.txt trước khi bot gửi request đến URL đó.
- Không thuộc phạm vi log hoặc được phục vụ ở một lớp hạ tầng khác.
- Có ít nhu cầu crawl do mức độ thay đổi hoặc tín hiệu ưu tiên thấp.
- Mới xuất bản hoặc vừa thay đổi sau thời điểm log kết thúc.

Không thấy URL trong log không chứng minh URL không được crawl ở mọi nơi hoặc chưa từng được crawl. Hãy kiểm tra phạm vi và thời gian dữ liệu trước khi kết luận.

### 6.4. Phân tích theo page type

Gom URL theo loại trang để xem bot phân bổ request thế nào:

- Trang chủ.
- Danh mục.
- Sản phẩm.
- Bài viết/hướng dẫn.
- Trang địa phương.
- Trang phân trang.
- URL bộ lọc và sắp xếp.
- Trang tìm kiếm nội bộ.
- URL hệ thống hoặc tài khoản.

Ví dụ, nếu phần lớn request vào URL bộ lọc và tìm kiếm nội bộ trong khi nhiều trang sản phẩm mới ít xuất hiện, hãy điều tra liệu cấu trúc liên kết có tạo quá nhiều biến thể và làm bot phải xử lý nhiều URL không cần thiết hay không.

## 7. Đo tần suất crawl theo thời gian

Tần suất crawl mô tả mức độ bot quay lại yêu cầu một URL hoặc nhóm URL trong khoảng thời gian. Không có một tần suất tối ưu chung cho mọi trang.

### 7.1. Số request mỗi ngày

Với một URL, đếm số request đã xác minh theo ngày. Có thể biểu diễn bằng bảng:

| Ngày (UTC) | Request Googlebot đến URL `/huong-dan/` |
|---|---:|
| 12/12 | 1 |
| 13/12 | 0 |
| 14/12 | 2 |
| 15/12 | 1 |

Trong ví dụ, URL có request vào ba trong bốn ngày. Không nên diễn giải rằng bot đã crawl nội dung ba lần thành công nếu một số request trả 304, 3xx hoặc lỗi. Cần xem status từng lần.

### 7.2. Số ngày hoạt động crawl

Active crawl days là số ngày có ít nhất một request trong giai đoạn khảo sát. Chỉ số này giúp phân biệt:

- Một URL được truy cập nhiều lần trong một ngày.
- Một URL được truy cập rải rác qua nhiều ngày.

Hai URL có cùng tổng request có thể có nhịp crawl rất khác nhau.

### 7.3. Khoảng cách giữa các lần truy cập

Với từng URL, sắp xếp timestamp tăng dần và tính khoảng cách giữa các request liên tiếp. Có thể xem:

- Median interval: trung vị khoảng cách giữa các lần truy cập.
- P90/P95 interval: khoảng cách lớn ở phần đuôi phân phối.
- First seen/last seen: lần đầu và lần cuối trong giai đoạn.
- Longest gap: khoảng trống dài nhất giữa các lần request.

Trung vị thường ít bị ảnh hưởng bởi một khoảng trống bất thường hơn giá trị trung bình. Tuy nhiên, nếu URL chỉ có một request thì không có khoảng cách giữa các lần; không được gán giá trị 0 như thể bot truy cập liên tục.

### 7.4. Tần suất theo nhóm URL

Với website lớn, phân tích theo nhóm thường có ý nghĩa hơn từng URL riêng lẻ. Ví dụ:

- Sản phẩm còn hàng so với sản phẩm ngừng bán.
- Bài mới xuất bản so với bài cũ.
- Trang có cập nhật thường xuyên so với trang tĩnh.
- URL chuẩn so với URL có tham số.
- Trang có nhiều liên kết nội bộ so với trang ít liên kết.

So sánh theo nhóm giúp nhận ra pattern. Ví dụ, các bài mới có request trong vài ngày đầu nhưng trang sản phẩm không được ghé thăm trong nhiều tuần có thể cho thấy khác biệt về liên kết, sitemap hoặc mức độ thay đổi nội dung.

### 7.5. Tách theo loại bot

Googlebot Smartphone, Googlebot Desktop, Googlebot Image và các crawler khác có mục tiêu khác nhau. Không nên cộng tất cả request rồi gọi là “crawl tìm kiếm” nếu muốn hiểu hoạt động của một loại crawler cụ thể.

## 8. Phân tích mã phản hồi của bot

Mã phản hồi giúp hiểu bot nhận được gì khi yêu cầu URL. Hãy phân tích theo URL, page type và thời gian.

| Nhóm trạng thái | Diễn giải | Câu hỏi cần điều tra |
|---|---|---|
| `2xx` | Yêu cầu được xử lý thành công ở tầng HTTP | Nội dung có đúng, đầy đủ và có thể kết xuất không? |
| `3xx` | URL chuyển hướng | Chuyển hướng có cần thiết, đúng đích và có nhiều hop không? |
| `4xx` | Lỗi phía yêu cầu hoặc quyền truy cập | URL có sai, nội dung đã xóa, bị chặn hoặc crawler bị giới hạn không? |
| `5xx` | Lỗi phía máy chủ hoặc dịch vụ | Có lỗi ứng dụng, quá tải hoặc gián đoạn không? |
| `304` | Tài nguyên không thay đổi so với bản cache theo điều kiện yêu cầu | Bot đang tái xác thực tài nguyên; không có body mới được gửi trong phản hồi 304 |

### 8.1. 2xx không đồng nghĩa nội dung tốt

`200` cho biết yêu cầu thành công ở tầng HTTP. Nội dung vẫn có thể rỗng, sai chủ đề hoặc là soft 404. Hãy lấy mẫu URL và kiểm tra nội dung được trả về.

### 8.2. 3xx cho thấy bot được điều hướng

Nếu bot thường xuyên yêu cầu URL cũ rồi nhận `301` hoặc `302`, cần xem liên kết nội bộ, sitemap và canonical đã được cập nhật chưa. Redirect có thể hợp lệ nhưng request liên tục đến URL cũ có thể chỉ ra hệ thống vẫn phát ra URL lỗi thời hoặc các nguồn bên ngoài còn tham chiếu.

### 8.3. 4xx cần phân loại theo nguyên nhân

- `404` hoặc `410`: URL không còn nội dung hoặc không tồn tại.
- `403`: quyền truy cập bị từ chối; có thể là cấu hình bảo mật hoặc chặn crawler.
- `429`: giới hạn tốc độ; bot có thể giảm tần suất nếu thường xuyên gặp.
- `401`: cần xác thực; thường không phải trang nội dung công khai.

Không kết luận bot bị chặn chỉ từ một status. Hãy xem tần suất, phạm vi URL, response body và cấu hình bảo mật.

### 8.4. 5xx có thể làm gián đoạn crawl

Nếu tỷ lệ 5xx tăng đột ngột, bot có thể giảm hoặc điều chỉnh hoạt động crawl. Kiểm tra log ứng dụng, máy chủ, CDN và thời gian phản hồi để xác định lỗi. Cần phân biệt lỗi cục bộ của một URL với sự cố diện rộng.

### 8.5. 304 vẫn là một request crawl

`304 Not Modified` là phản hồi cho biết tài nguyên chưa thay đổi theo điều kiện cache. Bot vẫn đã gửi request và máy chủ đã xử lý yêu cầu, nhưng không gửi lại toàn bộ nội dung. Khi đếm số lần bot truy cập, 304 cần được tính như request; khi tính dung lượng tải nội dung, cần phân biệt nó với phản hồi 200 có body.

## 9. Phát hiện crawl lãng phí và mẫu truy cập bất thường

Phân tích log giúp nhận diện nhóm URL có thể tiêu tốn yêu cầu crawl mà không mang lại nhiều giá trị cho việc khám phá nội dung quan trọng.

### 9.1. URL tham số và bộ lọc

Ví dụ:

```text
/may-loc-khong-khi/
/may-loc-khong-khi/?sort=price-asc
/may-loc-khong-khi/?color=white
/may-loc-khong-khi/?color=white&sort=price-asc
/may-loc-khong-khi/?session=abc123
```

Nếu bot truy cập rất nhiều tổ hợp tham số, cần xác định chúng có tạo nội dung khác biệt và có giá trị tìm kiếm độc lập không. Nếu không, xem xét:

- Hạn chế sinh liên kết đến tổ hợp lọc không cần thiết.
- Chuẩn hóa URL và canonical theo chiến lược đã chọn.
- Dùng quy tắc điều hướng và crawl phù hợp.
- Tránh tạo vô hạn URL do tham số, lịch hoặc tìm kiếm nội bộ.

Không chặn tham số chỉ vì thấy số request cao. Một số bộ lọc có nhu cầu tìm kiếm riêng hoặc là chức năng cần thiết cho người dùng. Hãy kiểm tra trước khi thay đổi canonical, robots hoặc điều hướng.

### 9.2. Trang phân trang và lịch

Các trang phân trang, lịch sự kiện hoặc archive có thể tạo nhiều URL. Nếu hệ thống sinh đường dẫn không giới hạn, bot có thể tiếp tục khám phá trang không có nội dung mới. Kiểm tra mẫu URL và số lượng trang được tạo, sau đó xử lý điều hướng, trạng thái và khả năng crawl theo mục đích thực tế.

### 9.3. URL redirect và URL lỗi

Nếu bot thường xuyên yêu cầu URL cũ, URL 404 hoặc URL chuyển hướng nhiều bước, hãy truy nguồn liên kết:

- Liên kết nội bộ còn trỏ URL cũ.
- Sitemap vẫn chứa URL đã thay đổi.
- Module sản phẩm liên quan tạo URL lỗi.
- Redirect được cấu hình thành nhiều tầng.
- Backlink bên ngoài vẫn trỏ URL cũ.

Ưu tiên sửa các nguồn nội bộ có thể kiểm soát. Redirect cũ vẫn có thể cần thiết để xử lý tham chiếu bên ngoài.

### 9.4. Bot truy cập quá nhiều trang ít giá trị

So sánh nhóm URL được bot yêu cầu với danh sách trang chuẩn và mục tiêu kinh doanh. Nếu bot dành phần lớn request cho trang tìm kiếm nội bộ, trang lọc vô hạn hoặc biến thể không cần lập chỉ mục, hãy xem lại cách website tạo URL và liên kết.

Không gọi mọi URL ít traffic là ít giá trị. Trang hỗ trợ, chính sách hoặc trang tài khoản có thể quan trọng cho người dùng dù không cần SEO. Đánh giá theo mục đích và trạng thái indexability.

### 9.5. Bot tăng request đột biến

Một đợt tăng request có thể do:

- Website phát hành nhiều URL mới hoặc thay đổi cấu trúc.
- Sitemap hoặc liên kết nội bộ thay đổi.
- Bot tái crawl sau sự cố hoặc sau khi nội dung cập nhật.
- Một nhóm URL tham số được tạo hàng loạt.
- Bot khác hoặc scraper giả mạo user-agent.
- Log thay đổi điểm ghi nhận hoặc cấu hình thu thập.

Hãy đối chiếu thời điểm tăng với lịch phát hành, sitemap, trạng thái máy chủ, loại bot và phân bố URL trước khi kết luận.

## 10. Kết hợp log với danh sách URL chuẩn

Log chỉ cho biết URL đã được yêu cầu. Để đánh giá bot có ghé thăm đúng những trang quan trọng hay không, cần đối chiếu với một danh sách URL chuẩn.

### 10.1. Nguồn danh sách URL

Có thể kết hợp:

- URL canonical trong CMS.
- Sitemap XML.
- Danh sách URL từ crawl website.
- URL đang nhận lượt hiển thị hoặc lượt nhấp trong Search Console.
- Danh sách trang sản phẩm/dịch vụ còn hoạt động.
- Danh sách URL cần kiểm tra sau migration.

Mỗi nguồn có phạm vi khác nhau. Sitemap có thể không chứa mọi trang; CMS có thể chứa bản nháp; Search Console chỉ có dữ liệu trong phạm vi báo cáo; crawl có thể bỏ sót trang mồ côi.

### 10.2. Tạo bảng đối chiếu

| URL chuẩn | Page type | Có request bot trong kỳ? | Request count | Last seen | Status chủ yếu | Ghi chú |
|---|---|---:|---:|---|---|---|
| `/san-pham/model-a/` | Sản phẩm | Có | 8 | 15/12 | 200 | Còn hoạt động |
| `/blog/huong-dan-b/` | Bài viết | Có | 2 | 14/12 | 200 | Bài mới |
| `/danh-muc/c/` | Danh mục | Không | 0 | — | — | Cần kiểm tra phạm vi và liên kết |
| `/san-pham/model-cu/` | Sản phẩm cũ | Có | 5 | 15/12 | 301 | Còn nguồn liên kết cũ |

Các số trong bảng là dữ liệu minh họa. Với URL không có request, ghi “không thấy trong log kỳ này” thay vì “Google chưa từng crawl”.

### 10.3. Tìm trang quan trọng chưa thấy bot truy cập

Ưu tiên kiểm tra những URL:

- Mới xuất bản hoặc vừa cập nhật.
- Có giá trị kinh doanh hoặc mục tiêu tìm kiếm rõ.
- Đã được đưa vào sitemap nhưng chưa thấy request trong phạm vi log.
- Có liên kết nội bộ từ trang quan trọng nhưng chưa xuất hiện trong log.
- Đang nhận hiển thị hoặc có backlink nhưng hoạt động crawl không rõ.

Kiểm tra robots.txt, canonical, trạng thái HTTP, liên kết nội bộ, sitemap, chất lượng nội dung và phạm vi log. Không yêu cầu Google crawl lặp lại chỉ vì một URL không xuất hiện trong một khoảng thời gian ngắn.

## 11. Phương pháp phân tích bằng SQL trên dữ liệu đã chuẩn hóa

Nếu log đã được nạp vào bảng hoặc hệ thống phân tích, có thể dùng SQL để tổng hợp. Ví dụ dưới đây giả định bảng `access_logs` đã có các trường chuẩn hóa và chỉ chứa dữ liệu trong phạm vi quyền truy cập được phép.

### 11.1. Đếm request theo URL và status

```sql
SELECT
  normalized_url,
  status,
  COUNT(*) AS request_count,
  MIN(request_time_utc) AS first_seen,
  MAX(request_time_utc) AS last_seen
FROM access_logs
WHERE verified_bot = 'Googlebot'
  AND request_method IN ('GET', 'HEAD')
  AND request_time_utc >= TIMESTAMP '2026-12-01 00:00:00'
  AND request_time_utc <  TIMESTAMP '2027-01-01 00:00:00'
  AND resource_type = 'html'
GROUP BY normalized_url, status
ORDER BY request_count DESC;
```

Tên hàm và kiểu literal timestamp có thể khác giữa BigQuery, PostgreSQL, Snowflake hoặc hệ thống log analytics. Cần điều chỉnh theo nền tảng đang dùng. Trường `verified_bot` phải được tạo sau bước xác minh bot, không chỉ dựa vào chuỗi user-agent.

### 11.2. Đếm tần suất theo ngày và page type

```sql
SELECT
  DATE(request_time_utc) AS crawl_date,
  page_type,
  COUNT(*) AS requests,
  COUNT(DISTINCT normalized_url) AS unique_urls
FROM access_logs
WHERE verified_bot = 'Googlebot'
  AND resource_type = 'html'
  AND request_time_utc >= TIMESTAMP '2026-12-01 00:00:00'
  AND request_time_utc <  TIMESTAMP '2027-01-01 00:00:00'
GROUP BY crawl_date, page_type
ORDER BY crawl_date, page_type;
```

Truy vấn này cho biết số request và số URL khác nhau theo ngày/loại trang. Một URL có thể được yêu cầu nhiều lần trong ngày nên `requests` và `unique_urls` không giống nhau.

### 11.3. Tính số ngày có crawl

```sql
SELECT
  normalized_url,
  COUNT(DISTINCT DATE(request_time_utc)) AS active_crawl_days,
  COUNT(*) AS total_requests,
  MAX(request_time_utc) AS last_seen
FROM access_logs
WHERE verified_bot = 'Googlebot'
  AND resource_type = 'html'
GROUP BY normalized_url
ORDER BY active_crawl_days DESC, total_requests DESC;
```

Đây là chỉ số tóm tắt tần suất theo ngày. Để tính khoảng cách giữa các lần request, dùng hàm window như `LAG()` trên timestamp đã sắp xếp theo URL. Không nên tính khoảng cách giữa request của các URL khác nhau.

### 11.4. Tính khoảng cách giữa các lần crawl

Ví dụ SQL theo cú pháp gần với PostgreSQL:

```sql
WITH ordered_requests AS (
  SELECT
    normalized_url,
    request_time_utc,
    LAG(request_time_utc) OVER (
      PARTITION BY normalized_url
      ORDER BY request_time_utc
    ) AS previous_request
  FROM access_logs
  WHERE verified_bot = 'Googlebot'
    AND resource_type = 'html'
)
SELECT
  normalized_url,
  request_time_utc,
  previous_request,
  EXTRACT(EPOCH FROM (request_time_utc - previous_request)) / 3600.0
    AS hours_since_previous_request
FROM ordered_requests
WHERE previous_request IS NOT NULL;
```

Truy vấn chỉ tạo khoảng cách khi URL có ít nhất hai request. Khi tổng hợp thành median hoặc percentile, cần chọn hàm thống kê tương ứng với hệ quản trị dữ liệu.

## 12. Quy trình phân tích log thực tế

```mermaid
flowchart TD
    A[Thu thập log từ CDN/proxy/origin] --> B[Kiểm tra phạm vi và tính đầy đủ]
    B --> C[Parse và chuẩn hóa trường]
    C --> D[Xác minh bot và client IP]
    D --> E[Lọc request HTML theo thời gian]
    E --> F[Gom theo URL, page type và status]
    F --> G[Đo request count và crawl frequency]
    G --> H[Đối chiếu CMS, sitemap và Search Console]
    H --> I[Phát hiện lỗi và nhóm crawl lãng phí]
    I --> J[Ưu tiên hành động]
    J --> K[Sửa và crawl/log kiểm tra lại]
```

### Bước 1: Xác định câu hỏi và phạm vi

Ví dụ: “Trong 28 ngày gần nhất, Googlebot Smartphone truy cập nhóm trang sản phẩm còn hoạt động với tần suất nào và bao nhiêu request trả 3xx/4xx/5xx?”

Một câu hỏi rõ giúp chọn nguồn log, trường dữ liệu và cách tổng hợp phù hợp.

### Bước 2: Thu thập log đầy đủ

Lấy dữ liệu từ các lớp cần thiết, xác định khoảng thời gian, hostname, múi giờ và khoảng trống. Nếu dùng cả CDN và origin, tránh cộng trùng request cùng một giao dịch nếu kiến trúc log có thể ghi nhận ở cả hai lớp.

### Bước 3: Parse và kiểm tra chất lượng dữ liệu

Kiểm tra số dòng đọc được, dòng lỗi định dạng, timestamp không hợp lệ, trường bị thiếu và tỷ lệ dữ liệu theo ngày. Nếu một ngày có số dòng giảm bất thường, xác minh log rotation hoặc pipeline thu thập trước khi phân tích xu hướng.

### Bước 4: Xác minh bot

Phân loại user-agent, xác minh IP theo tài liệu chính thức và tách crawler theo mục đích. Lưu trạng thái xác minh cùng thời điểm kiểm tra để có thể tái lập báo cáo.

### Bước 5: Chuẩn hóa URL và phân loại page type

Giữ URL thô, tạo URL nhóm theo quy tắc đã định, nối dữ liệu page type từ CMS hoặc crawl. Kiểm tra các trường hợp tham số, redirect và URL đa ngôn ngữ.

### Bước 6: Tạo bảng tổng hợp

Tính request count, unique URL, active days, first/last seen, status distribution, response time và cache status khi có dữ liệu.

### Bước 7: Đối chiếu URL quan trọng

So sánh danh sách URL chuẩn từ CMS/sitemap với các URL bot đã yêu cầu. Xem URL quan trọng không xuất hiện, URL cũ vẫn được yêu cầu và nhóm tham số có request bất thường.

### Bước 8: Chẩn đoán nguyên nhân

Kết hợp log với robots.txt, canonical, liên kết nội bộ, sitemap, Search Console, lịch phát hành và nhật ký máy chủ. Không suy nguyên nhân chỉ từ số request.

### Bước 9: Ưu tiên và thực hiện thay đổi

Ưu tiên lỗi máy chủ, URL quan trọng bị lỗi, crawl lãng phí ở quy mô lớn và vấn đề do template. Mỗi hành động cần có chủ sở hữu và tiêu chí xác minh.

### Bước 10: Đo lại sau khi sửa

So sánh các khoảng thời gian có độ dài tương đương và ghi rõ thay đổi triển khai. Xác nhận bot truy cập URL chuẩn, status ổn định và request được phân bổ hợp lý hơn.

## 13. Ví dụ thực tế: bot dành nhiều request cho URL tham số

Một website thương mại điện tử có 12.000 URL sản phẩm chuẩn trong CMS. Trong 28 ngày, log edge đã xác minh Googlebot ghi nhận:

- 42.000 request đến URL HTML.
- 18.000 request đến URL có tham số lọc/sắp xếp.
- 4.500 request đến URL trả 3xx.
- 1.200 request đến URL trả 4xx.
- 350 request đến URL trả 5xx.
- 8.400 URL chuẩn trong CMS có ít nhất một request; 3.600 URL không thấy request trong phạm vi log.

Các số liệu trên là tình huống học tập minh họa, không phải benchmark áp dụng cho mọi website.

### 13.1. Đọc dữ liệu ban đầu

Tỷ lệ request đến URL có tham số là 18.000 trên tổng 42.000 request HTML, tương đương khoảng 42,9%. Đây là tỷ lệ đáng để điều tra, nhưng chưa đủ để kết luận crawl budget bị lãng phí. Cần biết các URL tham số có giá trị tìm kiếm độc lập hay không, có tạo nội dung khác biệt và có được liên kết nội bộ hay không.

Nhóm 4xx và 5xx cũng cần được phân loại theo URL, thời gian và nguyên nhân. Một số 4xx có thể là URL bị xóa hợp lệ; một số 5xx có thể là sự cố ngắn hạn.

### 13.2. Các bước điều tra

1. Tách URL tham số theo tên tham số và tổ hợp tham số.
2. Xác định tham số tracking, sắp xếp, lọc, session và tham số chức năng.
3. Kiểm tra canonical và trạng thái indexability của từng nhóm.
4. Crawl trang danh mục để tìm liên kết tạo ra các tổ hợp tham số.
5. Đối chiếu URL tham số với danh sách trang có lượt hiển thị trong Search Console.
6. Kiểm tra 3xx, 4xx, 5xx theo URL và thời điểm.
7. Đối chiếu 3.600 URL chưa thấy request với ngày xuất bản, sitemap và phạm vi log.

### 13.3. Đề xuất xử lý

- Giữ những bộ lọc có nhu cầu và nội dung hữu ích, với chiến lược URL/canonical phù hợp.
- Hạn chế sinh liên kết đến tổ hợp lọc không cần thiết.
- Loại tham số tracking khỏi các liên kết nội bộ nếu không cần thiết.
- Sửa liên kết nội bộ đến URL cũ và redirect chain.
- Khắc phục nguyên nhân 5xx ở máy chủ hoặc ứng dụng.
- Kiểm tra các URL chuẩn không thấy request thay vì yêu cầu crawl hàng loạt ngay lập tức.

### 13.4. Đo lường sau xử lý

Theo dõi tỷ lệ request đến URL tham số, request đến URL chuẩn, tỷ lệ 4xx/5xx, số URL chuẩn được bot yêu cầu và tình trạng crawl/index. Mục tiêu không phải giảm mọi request tham số bằng mọi giá; mục tiêu là giúp bot truy cập hiệu quả các URL có giá trị và giảm những yêu cầu không cần thiết.

## 14. Hiểu crawl budget và giới hạn của việc diễn giải log

Crawl budget là khái niệm liên quan đến lượng tài nguyên crawl mà Google dành cho một website. Nó thường đáng quan tâm hơn với website rất lớn, có nhiều URL hoặc thay đổi nội dung thường xuyên. Không phải mọi website nhỏ đều cần tối ưu crawl budget như một dự án riêng.

### 14.1. Log không trực tiếp cho biết crawl budget còn bao nhiêu

Log ghi lại các request đã xảy ra. Nó không cho biết một con số “ngân sách crawl còn lại” hay lý do chính xác Google quyết định crawl một URL. Dùng log để quan sát mẫu hoạt động và tìm vấn đề có thể tác động đến crawl, không dùng nó như đồng hồ đo một hạn mức cố định.

### 14.2. Tần suất cao không luôn tốt

Một trang được crawl nhiều lần không đồng nghĩa nội dung được đánh giá cao, xếp hạng tốt hoặc được lập chỉ mục. Bot có thể quay lại vì nội dung thay đổi, vì URL có nhiều liên kết, vì redirect hoặc vì hệ thống đang yêu cầu nhiều biến thể.

### 14.3. Tần suất thấp không luôn xấu

Trang ít thay đổi, ít quan trọng hoặc không cần lập chỉ mục có thể được crawl ít. Nếu trang có giá trị tìm kiếm và cần được cập nhật, tần suất thấp có thể là dấu hiệu để điều tra liên kết, sitemap, chất lượng và khả năng truy cập.

### 14.4. Không thấy request không chứng minh chưa từng crawl

Log có thể thiếu dữ liệu, chỉ bao gồm một lớp hạ tầng hoặc không giữ đủ lịch sử. Bot có thể đã crawl trước khoảng thời gian khảo sát hoặc yêu cầu được ghi ở nơi khác. Hãy mô tả kết luận trong giới hạn dữ liệu.

### 14.5. Crawl không đồng nghĩa index

Bot yêu cầu URL không có nghĩa URL được lập chỉ mục. Sau khi crawl, công cụ tìm kiếm còn đánh giá nội dung, canonical, chỉ thị, chất lượng và nhiều tín hiệu khác. Để kiểm tra index, cần dùng Search Console và các phương pháp kiểm tra URL phù hợp.

## 15. Bảo mật, quyền riêng tư và quản trị dữ liệu log

Log có thể chứa IP, URL có token, query string, email, mã định danh, referrer hoặc thông tin nhạy cảm khác. Chỉ thu thập và sử dụng trường cần thiết cho mục tiêu phân tích.

### 15.1. Hạn chế dữ liệu nhạy cảm

- Không đưa token, session ID, mật khẩu hoặc dữ liệu cá nhân vào báo cáo.
- Kiểm tra URL có chứa email, số điện thoại hoặc mã khách hàng không.
- Che hoặc loại bỏ query string nhạy cảm trước khi chia sẻ.
- Hạn chế quyền truy cập log thô theo vai trò.
- Tuân thủ chính sách lưu trữ và thời hạn giữ log của tổ chức.

### 15.2. Bảo vệ log và pipeline

- Lưu log trong hệ thống có kiểm soát truy cập.
- Truyền dữ liệu qua kênh an toàn.
- Theo dõi lỗi thu thập và mất dữ liệu.
- Ghi lại thay đổi schema hoặc log format.
- Không đưa log thô lên công cụ công khai hoặc dịch vụ không được phê duyệt.

### 15.3. Ghi rõ giới hạn trong báo cáo

Mỗi báo cáo nên nêu nguồn log, lớp hạ tầng, khoảng thời gian, múi giờ, hostname, loại bot, phương pháp xác minh, quy tắc lọc và những trường bị thiếu. Điều này giúp người đọc hiểu kết quả có thể đại diện đến đâu.

## 16. Checklist phân tích log crawl

### Nguồn và chất lượng dữ liệu

- [ ] Đã xác định log đến từ CDN, proxy, origin hay ứng dụng.
- [ ] Đã kiểm tra phạm vi hostname, máy chủ và khoảng thời gian.
- [ ] Đã biết log có sampling, lọc bot hoặc cache hay không.
- [ ] Đã xác định múi giờ và chuẩn hóa timestamp.
- [ ] Đã kiểm tra log rotation, khoảng trống và dòng lỗi parse.
- [ ] Đã xác định trường IP client đáng tin cậy.

### Xác minh và phân loại bot

- [ ] Không phân loại bot chỉ dựa trên user-agent.
- [ ] Đã xác minh Googlebot bằng DNS hoặc dải IP chính thức.
- [ ] Đã tách các loại crawler theo mục đích.
- [ ] Đã loại hoặc phân nhóm bot giả, crawler SEO và bot khác.

### Phân tích URL và tần suất

- [ ] Đã giữ URL thô và tạo URL chuẩn hóa theo quy tắc rõ ràng.
- [ ] Đã phân loại HTML, tài nguyên tĩnh, API và URL hệ thống.
- [ ] Đã thống kê request theo URL, page type, bot và ngày.
- [ ] Đã tính active crawl days và last seen.
- [ ] Đã kiểm tra khoảng cách giữa các lần request khi có đủ dữ liệu.
- [ ] Đã phân tích status 2xx, 3xx, 4xx, 5xx và 304 riêng.
- [ ] Đã kiểm tra nhóm tham số, redirect và URL lỗi.

### Đối chiếu và hành động

- [ ] Đã đối chiếu URL chuẩn từ CMS/sitemap với log.
- [ ] Đã kiểm tra URL quan trọng không thấy trong log.
- [ ] Đã kết hợp Search Console và dữ liệu crawl khi cần.
- [ ] Đã xác minh nguyên nhân trước khi đề xuất robots/canonical/redirect.
- [ ] Đã ưu tiên theo tác động và phạm vi ảnh hưởng.
- [ ] Đã có baseline, người phụ trách và cách đo lại sau sửa.

### Bảo mật và báo cáo

- [ ] Đã loại bỏ dữ liệu nhạy cảm không cần thiết.
- [ ] Quyền truy cập log phù hợp với vai trò.
- [ ] Báo cáo ghi rõ phạm vi, phương pháp xác minh và giới hạn.
- [ ] Không diễn giải crawl thành index hoặc ranking.

## 17. Bài tập tự kiểm tra

Một website nội dung có 6.000 URL chuẩn trong CMS. Nhóm SEO lấy được log origin trong 14 ngày và thấy:

- 2.400 URL HTML có ít nhất một request từ Googlebot đã xác minh.
- 1.100 URL có query string xuất hiện trong log.
- 700 request trả `301` hoặc `302`.
- 90 request trả `404`.
- 45 request trả `503` trong một đợt kéo dài 20 phút.
- Một số URL không xuất hiện trong origin log nhưng CDN báo cache HIT.
- 180 URL bài viết mới được xuất bản trong 14 ngày; 120 URL trong số đó có request bot.

**Yêu cầu:**

1. Nêu những kết luận có thể rút ra và những kết luận chưa đủ bằng chứng.
2. Giải thích vì sao số URL có request trong origin log có thể thấp hơn số URL bot thực tế đã yêu cầu.
3. Đề xuất cách phân tích 1.100 URL có query string.
4. Nêu cách điều tra nhóm 503 và nhóm 404.
5. Đánh giá dữ liệu crawl của 180 bài mới và đề xuất bước kiểm tra tiếp theo.
6. Xây dựng các chỉ số cần theo dõi trong 14 ngày tiếp theo.

**Gợi ý tự đối chiếu:**

- Có thể kết luận 2.400 URL HTML chuẩn xuất hiện trong origin log trong 14 ngày; chưa thể kết luận các URL còn lại chưa từng được crawl vì log origin có thể không ghi yêu cầu CDN cache HIT.
- Cần lấy edge log hoặc dữ liệu đầy đủ từ CDN để đánh giá request ở lớp edge và tránh cộng trùng với origin.
- Tách query string theo tên và tổ hợp tham số, phân biệt tracking, lọc, phân trang, session và chức năng thực tế; đối chiếu canonical và liên kết nội bộ.
- Với 503, xác định timestamp, URL, phạm vi máy chủ, response time và nhật ký ứng dụng; đợt 20 phút cần được so với thời gian deploy hoặc sự cố.
- Với 404, xem URL còn được liên kết từ đâu, có đổi slug hay đã bị xóa hợp lệ.
- 120/180 bài mới có request trong kỳ; 60 bài còn lại cần kiểm tra ngày xuất bản, liên kết nội bộ, sitemap, robots và phạm vi log. Không yêu cầu crawl hàng loạt chỉ dựa trên số liệu này.
- Theo dõi request đến URL chuẩn, active crawl days, last seen, tỷ lệ 3xx/4xx/5xx, request tham số, cache HIT/MISS và trạng thái index trong Search Console.

### Câu hỏi củng cố

**Câu 1.** Vì sao không thể xác nhận Googlebot chỉ bằng chuỗi user-agent?

**Gợi ý trả lời:** User-agent do client gửi và có thể bị giả mạo. Cần xác minh IP bằng reverse/forward DNS hoặc dải IP chính thức phù hợp.

**Câu 2.** Một URL không xuất hiện trong origin log có chắc chắn Googlebot chưa truy cập không?

**Gợi ý trả lời:** Không. Yêu cầu có thể được CDN phục vụ từ cache và chỉ xuất hiện trong edge log; hoặc nằm ngoài phạm vi log/thời gian khảo sát.

**Câu 3.** Khi tính số lần bot truy cập trang, có nên cộng request ảnh, CSS và JavaScript vào số lần crawl HTML không?

**Gợi ý trả lời:** Không nên gộp nếu mục tiêu là số lần bot yêu cầu trang HTML. Tài nguyên tĩnh cần được phân tích riêng.

**Câu 4.** 304 có được tính là một request không?

**Gợi ý trả lời:** Có. Bot đã gửi yêu cầu và máy chủ đã phản hồi; tuy nhiên 304 không gửi lại toàn bộ body như phản hồi 200 thông thường.

**Câu 5.** Tần suất crawl cao có chứng minh trang có thứ hạng tốt không?

**Gợi ý trả lời:** Không. Log phản ánh hoạt động yêu cầu URL, không đo trực tiếp chất lượng, index hoặc thứ hạng.

## 18. Nguồn tham khảo

- **Google Search Central – Verify Googlebot and other Google crawlers:** https://developers.google.com/search/docs/crawling-indexing/verifying-googlebot — cách xác minh crawler của Google bằng DNS và dải IP.
- **Google Search Central – Google crawler overview:** https://developers.google.com/search/docs/crawling-indexing/google-common-crawlers — các crawler và fetcher phổ biến của Google.
- **Google Search Central – Crawl budget management for large sites:** https://developers.google.com/search/docs/crawling-indexing/large-site-managing-crawl-budget — khái niệm crawl budget và hướng dẫn cho website lớn.
- **Google Search Central – HTTP status codes, and network and DNS errors:** https://developers.google.com/search/docs/crawling-indexing/http-network-errors — cách Google xử lý mã HTTP và lỗi mạng.
- **Google Search Central – Introduction to robots.txt:** https://developers.google.com/search/docs/crawling-indexing/robots/intro — vai trò và giới hạn của robots.txt.
- **Nginx – Log module:** https://nginx.org/en/docs/http/ngx_http_log_module.html — cấu hình access log và log format.
- **Apache HTTP Server – Log Files:** https://httpd.apache.org/docs/2.4/logs.html — cách Apache ghi nhận access log và error log.

Tài liệu của Google giải thích cách xác minh crawler và quản lý crawl; tài liệu Nginx/Apache mô tả cách log được tạo. Cấu trúc trường thực tế phụ thuộc cấu hình máy chủ, proxy và CDN của website. Hãy đọc schema hoặc log format đang dùng trước khi áp dụng truy vấn và công thức trong bài.

## Kết luận

Phân tích access log giúp biết bot đã gửi yêu cầu đến URL nào, vào thời điểm nào, với tần suất ra sao và nhận trạng thái phản hồi gì trong phạm vi hệ thống ghi log. Để có kết quả đáng tin cậy, cần xác định đúng nguồn log, chuẩn hóa thời gian và URL, xác minh bot bằng IP/DNS hoặc danh sách chính thức, tách request HTML khỏi tài nguyên khác và thống kê theo URL, page type, status và thời gian. Khi đối chiếu với CMS, sitemap, Search Console và lịch sử phát hành, log giúp phát hiện trang quan trọng chưa thấy request, nhóm tham số được crawl quá nhiều, redirect và lỗi máy chủ. Hãy diễn giải kết quả trong giới hạn dữ liệu: crawl không đồng nghĩa index hay ranking, và không thấy request trong một tập log không chứng minh URL chưa từng được bot truy cập.
