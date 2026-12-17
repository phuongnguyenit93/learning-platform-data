# Chọn sitemap, yêu cầu thu thập lại, IndexNow hoặc Google Indexing API theo loại URL và nền tảng

Khi xuất bản, cập nhật hoặc xóa một trang, website có thể thông báo thay đổi cho công cụ tìm kiếm bằng nhiều cách. Những lựa chọn thường gặp gồm cập nhật XML sitemap, gửi yêu cầu thu thập lại trong Google Search Console, sử dụng giao thức IndexNow hoặc gọi Google Indexing API. Các phương thức này không thay thế lẫn nhau: chúng phục vụ những công cụ tìm kiếm, loại URL và quy mô công việc khác nhau.

Chọn sai phương thức dễ dẫn đến kỳ vọng không thực tế. Gửi sitemap không buộc Google index URL. Nhấn Request indexing không bảo đảm trang xuất hiện trong kết quả. IndexNow không gửi thông báo đến Google. Google Indexing API cũng không phải API index chung cho mọi bài viết, trang sản phẩm hoặc trang dịch vụ; phạm vi sử dụng được Google giới hạn cho một số loại trang cụ thể.

Bài học này giúp xác định phương thức phù hợp theo ba yếu tố: **công cụ tìm kiếm mục tiêu, loại thay đổi/URL và nền tảng website**. Trọng tâm là xây dựng quy trình thông báo đúng lúc, tránh gửi lặp không cần thiết, kiểm tra trạng thái thực tế và phân biệt việc hệ thống nhận thông báo với việc trang đã được crawl hoặc lập chỉ mục.

## 1. Phân biệt bốn phương thức thông báo URL

| Phương thức | Dùng để làm gì? | Phạm vi chính | Có bảo đảm index không? |
|---|---|---|---|
| XML sitemap | Khai báo tập URL chuẩn mà website muốn công cụ tìm kiếm khám phá | Nhiều URL, nội dung ổn định hoặc thay đổi theo đợt | Không |
| Google Search Console – Request indexing | Yêu cầu Google xem xét crawl lại một URL cụ thể | Một số URL quan trọng hoặc vừa sửa | Không |
| IndexNow | Thông báo URL mới, đã cập nhật hoặc đã xóa cho các công cụ tìm kiếm tham gia giao thức | URL thay đổi thường xuyên, tích hợp tự động | Không |
| Google Indexing API | Thông báo URL cập nhật hoặc xóa thuộc nhóm nội dung đủ điều kiện của Google | Trang tuyển dụng và trang livestream đủ điều kiện | Không |

Các phương thức có thể cùng tồn tại trong một hệ thống. Ví dụ, website thương mại điện tử có thể duy trì sitemap cho toàn bộ URL sản phẩm chuẩn, gửi IndexNow khi sản phẩm thay đổi để thông báo cho Bing và các công cụ tham gia, đồng thời dùng URL Inspection trong Search Console để kiểm tra một số URL quan trọng trên Google.

Không nên gửi mọi URL qua tất cả các phương thức chỉ vì hệ thống có thể làm được. Trước tiên cần xác định URL có nên được index, thay đổi có ý nghĩa gì và công cụ tìm kiếm nào cần nhận thông tin.

## 2. Cây quyết định chọn phương thức

Hãy bắt đầu bằng câu hỏi về loại trang và công cụ tìm kiếm:

~~~mermaid
flowchart TD
    A[URL mới, cập nhật hoặc xóa] --> B{URL có nên được index?}
    B -- Không --> C[Xử lý noindex, 404/410 hoặc redirect; loại khỏi sitemap]
    B -- Có --> D{Cần thông báo cho Google?}
    D -- Có --> E{Trang có JobPosting hoặc BroadcastEvent trong VideoObject?}
    E -- Có --> F[Google Indexing API có thể áp dụng]
    E -- Không --> G{Một vài URL quan trọng hay nhiều URL?}
    G -- Vài URL --> H[URL Inspection: Test live URL và Request indexing]
    G -- Nhiều URL --> I[Cập nhật sitemap và lastmod]
    D -- Không hoặc cần thêm công cụ khác --> J{Công cụ mục tiêu có tham gia IndexNow?}
    J -- Có --> K[Thông báo IndexNow cho URL thay đổi]
    J -- Không --> L[Dùng sitemap, công cụ quản trị hoặc phương thức riêng của nền tảng]
    I --> M[Theo dõi crawl và trạng thái index]
    H --> M
    F --> M
    K --> M
    L --> M
~~~

Đây là cây quyết định rút gọn. Trong thực tế, một website có thể thực hiện nhiều nhánh cùng lúc: sitemap duy trì độ bao phủ, IndexNow thông báo thay đổi cho hệ sinh thái tham gia và Search Console dùng để chẩn đoán Google.

## 3. Khi nào nên dùng XML sitemap?

Sitemap phù hợp khi cần thông báo hoặc duy trì danh sách URL chuẩn ở quy mô lớn. Đây thường là phương thức nền tảng cho website có nhiều bài viết, sản phẩm, danh mục, trang dịch vụ hoặc nhiều phiên bản ngôn ngữ.

### Các trường hợp nên dùng

- Website mới ra mắt và cần khai báo tập URL quan trọng.
- Có nhiều URL mới được xuất bản theo đợt.
- Website có hàng nghìn hoặc hàng triệu URL chuẩn.
- Nội dung được cập nhật định kỳ.
- Có nhiều loại nội dung hoặc nhiều thị trường cần chia sitemap.
- Cần theo dõi việc Google đọc sitemap và các lỗi xử lý trong Search Console.
- Có quy trình build/publish tự động từ CMS, database hoặc catalog.

### Điều kiện chọn URL

Một URL đưa vào sitemap thường nên:

- Là URL chuẩn mà website muốn được xem xét lập chỉ mục.
- Trả về HTTP 200 với nội dung thực.
- Không có meta robots hoặc X-Robots-Tag **noindex** ngoài chủ đích.
- Không bị robots.txt chặn nếu cần crawler truy cập.
- Không redirect sang URL khác.
- Không canonical sang URL khác không phải phiên bản đại diện.
- Không phải bản trùng hoặc URL tham số không có giá trị riêng.
- Được liên kết trong cấu trúc website khi phù hợp.

Sitemap không nên chứa bản nháp, trang riêng tư, URL đăng nhập, URL tìm kiếm nội bộ, URL redirect hoặc URL lỗi. Nếu một URL không nên xuất hiện trên kết quả tìm kiếm, hãy xử lý đúng bằng chỉ thị và trạng thái phù hợp, đồng thời loại URL đó khỏi sitemap.

### Cập nhật lastmod đúng cách

Khi nội dung của URL thay đổi đáng kể, cập nhật trường **lastmod** theo thời điểm thay đổi thực chất. Không thay toàn bộ lastmod mỗi lần build sitemap nếu nội dung không đổi. Google có thể dùng lastmod như tín hiệu về thời điểm cập nhật, nhưng dữ liệu không đáng tin sẽ làm giảm giá trị của trường này.

Ví dụ:

~~~xml
<url>
  <loc>https://example.com/kien-thuc/huong-dan-moi/</loc>
  <lastmod>2026-12-14T10:30:00+07:00</lastmod>
</url>
~~~

### Gửi sitemap cho Google

Có thể:

1. Gửi sitemap hoặc sitemap index trong báo cáo Sitemaps của Google Search Console.
2. Khai báo đường dẫn sitemap trong robots.txt.
3. Dùng Search Console Sitemaps API để gửi sitemap bằng quy trình tự động.

Việc gửi sitemap chỉ là một tín hiệu/hint. Google có thể đọc sitemap nhưng không crawl mọi URL ngay, và cũng không index tất cả URL được khai báo. Với số lượng lớn URL, sitemap thường phù hợp hơn việc gửi từng yêu cầu Request indexing.

## 4. Khi nào nên dùng Request indexing trong Google Search Console?

Request indexing là chức năng trong URL Inspection của Google Search Console. Người có quyền phù hợp với property có thể kiểm tra URL và yêu cầu Google xem xét crawl lại URL đó.

### Trường hợp phù hợp

- Một bài viết quan trọng vừa xuất bản.
- Một trang dịch vụ vừa được cập nhật nội dung đáng kể.
- Một URL sản phẩm chiến lược vừa thay đổi thông tin chính.
- Đã sửa lỗi kỹ thuật khiến một URL không thể crawl hoặc index.
- Cần kiểm tra nhanh một URL cụ thể sau khi phát hành.

Đây là công cụ cho một số URL, không phải cơ chế gửi hàng loạt. Google đặt giới hạn số yêu cầu theo property và việc gửi lặp cùng một URL không khiến URL được crawl nhanh hơn. Với nhiều URL, Google khuyến nghị gửi sitemap và cập nhật lastmod.

### Quy trình sử dụng

1. Mở đúng property trong Google Search Console.
2. Dán URL đầy đủ vào URL Inspection.
3. Đọc trạng thái phiên bản đã được Google ghi nhận.
4. Nếu vừa sửa lỗi, chọn Test live URL để kiểm tra phiên bản hiện tại.
5. Xem kết quả fetch, robots, khả năng index và trang đã render nếu công cụ cung cấp.
6. Chỉ sau khi xử lý các lỗi quan trọng, chọn Request indexing nếu URL đủ điều kiện.
7. Theo dõi trạng thái sau đó trong URL Inspection hoặc Page Indexing report.

### Phân biệt Live Test với trạng thái trong chỉ mục

URL Inspection có thể hiển thị hai góc nhìn:

- **Indexed version:** dữ liệu từ lần Google xử lý URL gần nhất. Nó có thể cũ hơn nội dung đang chạy trên website.
- **Live Test:** kiểm tra URL hiện tại tại thời điểm yêu cầu. Kết quả giúp phát hiện một số lỗi truy cập hoặc xử lý, nhưng không kiểm tra toàn bộ điều kiện index.

Một kết quả Live Test tốt không bảo đảm Google sẽ index URL. Trang vẫn cần đáp ứng các điều kiện khác như nội dung hữu ích, tính độc đáo, canonical phù hợp và không có vấn đề về chính sách hoặc bảo mật.

### Khi nào không nên gửi Request indexing?

- URL đang bị **noindex** theo chủ đích.
- URL bị robots.txt chặn và chưa sửa cấu hình.
- URL trả về lỗi hoặc redirect không đúng.
- Canonical đang trỏ đến URL khác mà đó là chủ đích.
- Trang chưa hoàn tất nội dung hoặc đang ở môi trường staging.
- Nhiều URL cùng template chưa được sửa lỗi gốc.
- Đã gửi yêu cầu nhiều lần mà không có thay đổi mới.

Request indexing không sửa lỗi crawl, canonical hoặc chất lượng nội dung. Hãy sửa nguyên nhân trước rồi mới yêu cầu Google xem xét lại.

## 5. Khi nào nên dùng IndexNow?

IndexNow là giao thức thông báo URL thay đổi cho các công cụ tìm kiếm tham gia. Website có thể gửi URL mới, URL vừa cập nhật hoặc URL đã xóa để các công cụ này biết nội dung có thay đổi và cân nhắc crawl lại.

IndexNow phù hợp với website có nội dung thay đổi thường xuyên, đặc biệt khi cần thông báo nhanh cho Bing và các công cụ tìm kiếm tham gia giao thức.

### Trường hợp phù hợp

- Sản phẩm mới được xuất bản hoặc ngừng bán.
- Giá, tình trạng hoặc thông tin sản phẩm quan trọng thay đổi.
- Bài viết mới được xuất bản hoặc cập nhật đáng kể.
- Trang địa phương thay đổi giờ hoạt động hoặc thông tin dịch vụ.
- Trang bị xóa hoặc chuyển sang URL thay thế.
- Website có CMS hoặc catalog phát sinh sự kiện publish/update/delete tự động.

### IndexNow không gửi thông báo đến Google

Google hiện không tham gia IndexNow. Gửi URL qua IndexNow không thay thế sitemap hoặc URL Inspection nếu mục tiêu là Google. Với Google, hãy dùng sitemap, liên kết nội bộ và Request indexing cho một số URL quan trọng.

### Điều kiện tích hợp

Thông thường, website cần:

1. Tạo một key theo định dạng của IndexNow.
2. Đặt tệp key ở vị trí có thể truy cập trên host để xác minh quyền sở hữu.
3. Tạo yêu cầu gửi URL mới, cập nhật hoặc xóa.
4. Gửi qua endpoint IndexNow phù hợp.
5. Theo dõi phản hồi và trạng thái tiếp nhận trong công cụ quản trị được hỗ trợ.

Key là chuỗi xác minh quyền sở hữu host và tệp chứa key phải được công khai ở vị trí mà crawler có thể truy cập theo giao thức. Đây không phải mật khẩu đăng nhập. Nên quản lý việc tạo, thay đổi và sử dụng key tập trung ở backend, đồng thời tránh ghi request đầy đủ chứa key vào log không cần thiết.

### Gửi một URL

Ví dụ minh họa cấu trúc request; thay host, URL và key bằng dữ liệu thật của website:

~~~text
https://api.indexnow.org/indexnow?url=https%3A%2F%2Fexample.com%2Fsan-pham%2Fmodel-a&key=YOUR_INDEXNOW_KEY
~~~

URL cần được mã hóa đúng quy tắc. Không gửi URL của host khác với host đã xác minh bằng key.

### Gửi nhiều URL

IndexNow hỗ trợ gửi danh sách URL theo JSON. Giao thức cho phép tối đa 10.000 URL trong một request dạng batch:

~~~http
POST /indexnow HTTP/1.1
Host: api.indexnow.org
Content-Type: application/json; charset=utf-8

{
  "host": "example.com",
  "key": "YOUR_INDEXNOW_KEY",
  "urlList": [
    "https://example.com/san-pham/model-a",
    "https://example.com/san-pham/model-b",
    "https://example.com/kien-thuc/bai-moi"
  ]
}
~~~

Không gửi danh sách URL không thay đổi chỉ để lặp thông báo. Chỉ gửi khi trang được thêm, cập nhật hoặc xóa. Gửi lặp quá thường xuyên có thể dẫn đến throttling hoặc phản hồi 429.

### Hiểu đúng phản hồi

| HTTP status | Ý nghĩa thường gặp | Việc cần làm |
|---|---|---|
| 200 | URL đã được nhận thành công | Ghi nhận request; theo dõi crawl và index riêng |
| 202 | Đã nhận nhưng xác minh key còn chờ xử lý | Kiểm tra key file và theo dõi kết quả xác minh |
| 400 | Request sai định dạng | Kiểm tra URL, JSON và encoding |
| 403 | Key không hợp lệ hoặc không tìm thấy | Kiểm tra file key và quyền sở hữu host |
| 422 | URL không thuộc host hoặc key không đúng quy tắc | Kiểm tra host, URL và định dạng key |
| 429 | Quá nhiều yêu cầu | Giảm tần suất, loại bỏ request trùng và gửi lại khi phù hợp |

HTTP 200 chỉ xác nhận request được tiếp nhận theo giao thức; nó không chứng minh công cụ tìm kiếm đã crawl hoặc index URL. Mỗi công cụ tham gia vẫn tự quyết định thời điểm crawl và việc đưa trang vào chỉ mục.

## 6. Khi nào được dùng Google Indexing API?

Google Indexing API là API thông báo URL cập nhật hoặc xóa cho Google. Phạm vi sử dụng được Google giới hạn: API chỉ dùng cho trang có dữ liệu có cấu trúc **JobPosting** hoặc **BroadcastEvent** được nhúng trong **VideoObject** để mô tả livestream.

Điều này có nghĩa:

- Trang tuyển dụng có JobPosting đủ điều kiện có thể sử dụng API.
- Trang livestream có BroadcastEvent trong VideoObject đủ điều kiện có thể sử dụng API.
- Bài blog thông thường không thuộc phạm vi.
- Trang sản phẩm thương mại điện tử thông thường không thuộc phạm vi.
- Trang danh mục, trang dịch vụ, trang địa phương hoặc trang giới thiệu không thuộc phạm vi chỉ vì website có Search Console.

Không dùng Google Indexing API như một mẹo tăng tốc index cho toàn bộ website. Google nêu rõ API chỉ hỗ trợ các loại trang đủ điều kiện nói trên.

### Hai loại thông báo chính

- **URL_UPDATED:** thông báo URL mới hoặc nội dung tại URL đã được cập nhật.
- **URL_DELETED:** thông báo URL đã bị xóa hoặc không còn đủ điều kiện hiển thị theo quy trình tương ứng.

Ví dụ payload cập nhật:

~~~json
{
  "url": "https://example.com/viec-lam/ky-su-seo",
  "type": "URL_UPDATED"
}
~~~

Chỉ gửi URL đủ điều kiện và thuộc property/website mà tài khoản có quyền quản lý. Việc xác thực, service account, quyền truy cập và cấu hình API cần được thiết lập theo hướng dẫn chính thức.

### Phản hồi thành công không có nghĩa đã index

HTTP 200 từ Indexing API xác nhận Google nhận thông báo. Google có thể thử crawl URL sớm hơn, nhưng response không khẳng định URL đã được đưa vào chỉ mục. API cũng có thể cung cấp metadata về lần Google nhận thông báo; dữ liệu đó không phải trạng thái index cuối cùng. Dùng URL Inspection hoặc báo cáo lập chỉ mục để kiểm tra trạng thái thực tế.

### Không lách phạm vi sử dụng

Không gắn dữ liệu JobPosting hoặc BroadcastEvent giả chỉ để dùng API. Structured data phải mô tả đúng nội dung hiển thị và tuân thủ hướng dẫn của loại kết quả tương ứng. Gửi URL không đủ điều kiện hoặc lạm dụng API có thể khiến quyền sử dụng bị thu hồi.

## 7. Phân biệt các API của Google Search Console

Tên gọi “Google Indexing API” và “Search Console API” dễ bị dùng lẫn. Đây là các dịch vụ khác nhau.

| Công cụ/API | Chức năng | Có yêu cầu Google index lại URL không? |
|---|---|---|
| URL Inspection trong giao diện Search Console | Kiểm tra URL và có nút Request indexing | Có thể gửi yêu cầu cho một số URL |
| URL Inspection API | Đọc trạng thái URL trong chỉ mục Google | Không; API này dùng để kiểm tra trạng thái |
| Search Console Sitemaps API | Gửi, liệt kê, lấy thông tin hoặc xóa sitemap đã khai báo | Gửi sitemap, không gửi yêu cầu index từng URL |
| Google Indexing API | Thông báo URL cập nhật/xóa thuộc loại nội dung đủ điều kiện | Có thông báo crawl cho phạm vi trang được phép |

### URL Inspection API

URL Inspection API trả về dữ liệu về phiên bản URL mà Google đang lưu trong chỉ mục, chẳng hạn trạng thái index, robots, lần crawl gần nhất, canonical và một số thông tin liên quan. API hiện không cung cấp chức năng Request indexing cho URL đang hoạt động.

### Search Console Sitemaps API

Sitemaps API hỗ trợ quản lý sitemap trong property: submit, list, get và delete. API phù hợp với hệ thống muốn tự động gửi sitemap sau khi build hoặc kiểm tra trạng thái các sitemap đã khai báo. Nó không tương đương Google Indexing API và không gửi một yêu cầu crawl riêng cho từng URL.

### Quyết định theo nhu cầu

- Cần biết URL đã index chưa: dùng URL Inspection hoặc URL Inspection API.
- Cần yêu cầu Google xem xét một URL: dùng URL Inspection trên giao diện Search Console.
- Cần gửi sitemap tự động: dùng Sitemaps API.
- Có trang JobPosting hoặc livestream đủ điều kiện: cân nhắc Google Indexing API.

## 8. Chọn phương thức theo loại URL

| Loại URL/thay đổi | Google | Bing và công cụ tham gia IndexNow | Lưu ý |
|---|---|---|---|
| Bài viết mới | Sitemap; Request indexing cho một số URL quan trọng | IndexNow nếu cần thông báo nhanh | Không dùng Google Indexing API |
| Bài viết cập nhật đáng kể | Cập nhật lastmod; có thể Request indexing nếu quan trọng | Gửi IndexNow | Không gửi lại nếu chỉ sửa lỗi trình bày nhỏ |
| Trang sản phẩm mới | Sitemap; Request indexing có chọn lọc | IndexNow | API Google không áp dụng cho trang sản phẩm thông thường |
| Giá/tồn kho thay đổi | Cập nhật trang và dữ liệu sitemap khi thay đổi có ý nghĩa | IndexNow nếu thay đổi đáng thông báo | Không gửi từng thay đổi nhỏ, liên tục không có giá trị |
| Sản phẩm bị xóa | Xử lý 404/410 hoặc redirect phù hợp; cập nhật sitemap | IndexNow URL đã xóa | Không để URL cũ trong sitemap |
| Trang tuyển dụng có JobPosting | Sitemap; Google Indexing API đủ điều kiện | IndexNow nếu cần | Cập nhật khi đăng, sửa hoặc xóa tin |
| Livestream có BroadcastEvent trong VideoObject | Sitemap; Google Indexing API đủ điều kiện | IndexNow nếu cần | Cập nhật thời điểm và trạng thái livestream |
| Trang danh mục | Sitemap; Request indexing khi có thay đổi lớn và cần kiểm tra | IndexNow nếu được hỗ trợ | Đánh giá nội dung, bộ lọc và canonical |
| Trang tìm kiếm nội bộ | Thường không index; không đưa vào sitemap | Không gửi IndexNow như trang cần index | Kiểm soát crawl và trạng thái index đúng mục tiêu |
| Trang địa phương | Sitemap; Request indexing có chọn lọc | IndexNow | Chỉ giữ trang có dịch vụ và thông tin thực |
| URL redirect | Không đưa URL redirect vào sitemap; cập nhật URL đích | Chỉ thông báo URL mới/xóa khi phù hợp | Dùng redirect trực tiếp và sửa internal links |
| URL noindex | Không đưa vào sitemap; không yêu cầu index | Không gửi như URL cần index | Đảm bảo crawler đọc được noindex |

Một URL có thể xuất hiện trong nhiều quy trình nếu có lý do. Ví dụ trang tuyển dụng đủ điều kiện có thể nằm trong sitemap và đồng thời nhận thông báo qua Google Indexing API. Việc dùng nhiều phương thức không làm thay đổi yêu cầu về nội dung, robots, canonical và chất lượng.

## 9. Chọn phương thức theo nền tảng website

Nền tảng quyết định cách tự động hóa, nguồn dữ liệu và mức độ kiểm soát kỹ thuật.

### CMS lưu trữ hoặc hosted CMS

Một số nền tảng CMS có thể tự tạo sitemap và tự thông báo khi xuất bản. Trước khi cài thêm tích hợp:

- Kiểm tra sitemap mặc định và cách cập nhật lastmod.
- Kiểm tra CMS có tự gửi sitemap hoặc hỗ trợ Search Console không.
- Kiểm tra có tích hợp IndexNow chính thức hoặc được nhà cung cấp hỗ trợ không.
- Xác định cách nền tảng xử lý redirect, canonical, noindex và nội dung đã xóa.
- Tránh cài nhiều plugin cùng gửi một URL theo các lịch khác nhau.

Với Google, dùng sitemap mặc định cho độ bao phủ và URL Inspection cho một vài URL cần kiểm tra. Với Bing, bật IndexNow nếu nền tảng hỗ trợ và có nhu cầu thông báo thay đổi.

### WordPress hoặc CMS có plugin

Quy trình gợi ý:

1. Xác nhận plugin SEO/CMS đang tạo sitemap nào và URL nào được đưa vào.
2. Kiểm tra sitemap có chứa canonical URL, không có URL noindex hoặc URL redirect.
3. Nếu dùng plugin IndexNow, xác nhận key, host và loại sự kiện được gửi.
4. Kiểm tra plugin có gửi khi publish/update/delete và có tránh gửi lặp không.
5. Chỉ giữ một nguồn chịu trách nhiệm chính cho mỗi loại thông báo.
6. Dùng Search Console để theo dõi Google và Bing Webmaster Tools để theo dõi IndexNow phía Bing.

Không cài plugin chỉ vì tên có chữ “instant indexing”. Kiểm tra plugin thực sự gọi dịch vụ nào, gửi đến công cụ tìm kiếm nào và có tuân thủ phạm vi sử dụng của API hay không. Một plugin không thể biến Google Indexing API thành API hợp lệ cho bài blog thông thường.

### Nền tảng thương mại điện tử SaaS

Website bán hàng thường có nhiều sản phẩm, biến thể và thay đổi tồn kho. Nên:

- Dùng sitemap do nền tảng tạo cho URL sản phẩm/danh mục chuẩn.
- Kiểm tra cách nền tảng xử lý sản phẩm hết hàng và ngừng bán.
- Không đưa mọi URL bộ lọc, sắp xếp hoặc tham số vào sitemap.
- Tích hợp IndexNow nếu nền tảng hỗ trợ và thay đổi sản phẩm có ý nghĩa.
- Đồng bộ URL sản phẩm với canonical và liên kết nội bộ.
- Dùng Google URL Inspection cho một số URL quan trọng hoặc khi chẩn đoán.

Không gửi thông báo cho mỗi lần cập nhật số lượng tồn kho nếu thay đổi đó không tạo ra nội dung hoặc trạng thái có ý nghĩa với tìm kiếm. Tần suất sự kiện cần được thiết kế để tránh spam và throttling.

### Headless CMS hoặc static site generator

Với kiến trúc headless hoặc static:

- Sinh sitemap trong bước build hoặc publish.
- Dùng CMS webhook để xác định URL vừa tạo, cập nhật hoặc xóa.
- Cập nhật lastmod từ lịch sử nội dung, không phải thời gian build.
- Gửi IndexNow từ backend/server-side khi URL thay đổi nếu cần.
- Dùng Search Console Sitemaps API để gửi sitemap index mới hoặc cập nhật.
- Dùng URL Inspection API để đọc trạng thái index khi cần kiểm tra trong phạm vi quota.

Nếu có preview/staging, phải bảo đảm các URL preview không lọt vào sitemap production và không được thông báo như URL công khai.

### Website tùy biến hoặc quy mô lớn

Với hệ thống có nhiều nguồn dữ liệu:

- Tạo một dịch vụ quản lý URL chuẩn làm nguồn sự thật.
- Phát sự kiện **published**, **meaningfully_updated**, **redirected** hoặc **deleted**.
- Phân loại sự kiện theo công cụ tìm kiếm và loại URL.
- Gom batch IndexNow theo giới hạn giao thức.
- Sinh sitemap theo nhóm nội dung và sitemap index.
- Gửi thông báo Google Indexing API chỉ với URL đủ điều kiện.
- Lưu request ID, thời gian, response code và URL liên quan.
- Theo dõi lỗi, retry có giới hạn và tránh gửi trùng.

Không nên để từng microservice tự gửi URL theo cách riêng mà không có quy tắc chung. Điều đó dễ tạo request lặp, URL không chuẩn và khó truy vết khi có lỗi.

### Nền tảng tuyển dụng hoặc livestream

Nếu website có tin tuyển dụng hoặc livestream:

- Xác nhận structured data đúng loại và phản ánh nội dung đang hiển thị.
- Dùng Google Indexing API cho URL đủ điều kiện.
- Duy trì sitemap cho các URL cần khám phá và các nội dung khác.
- Cập nhật thông báo khi tin được đăng, sửa hoặc xóa.
- Theo dõi trạng thái thực tế bằng Search Console.

Không sử dụng API này cho các trang blog hoặc trang sản phẩm nằm cùng website chỉ vì website đã được cấp quyền API.

## 10. Quy trình xử lý URL mới

Khi một trang mới được xuất bản:

1. Kiểm tra trang đã public và trả về HTTP 200.
2. Xác nhận URL chuẩn, canonical, robots và nội dung.
3. Kiểm tra trang không nằm trong staging hoặc khu vực riêng tư.
4. Thêm URL vào sitemap phù hợp và cập nhật lastmod.
5. Bảo đảm trang có liên kết nội bộ từ khu vực liên quan.
6. Nếu cần thông báo cho Bing/công cụ tham gia, gửi IndexNow.
7. Nếu là JobPosting hoặc livestream đủ điều kiện, gửi Google Indexing API.
8. Nếu là URL quan trọng cần kiểm tra sớm trên Google, dùng URL Inspection và Request indexing khi phù hợp.
9. Ghi lại sự kiện và theo dõi crawl/index.

Không cần gửi Request indexing cho mọi URL mới. Với số lượng lớn, sitemap là cách quản lý bền vững hơn.

## 11. Quy trình xử lý URL cập nhật

Không phải mọi thay đổi đều cần thông báo. Hãy phân biệt thay đổi nội dung có ý nghĩa với thay đổi kỹ thuật nhỏ.

### Thay đổi đáng kể

Ví dụ:

- Bổ sung hoặc viết lại phần nội dung chính.
- Thay đổi giá trị sản phẩm hoặc thông số quan trọng.
- Cập nhật điều kiện tuyển dụng.
- Thay đổi thời gian hoặc trạng thái livestream.
- Sửa thông tin địa chỉ, phạm vi dịch vụ hoặc chính sách.
- Sửa lỗi kỹ thuật ảnh hưởng đến crawl hoặc index.

Quy trình:

1. Xác nhận thay đổi đã được publish.
2. Cập nhật lastmod theo thời điểm nội dung thay đổi.
3. Kiểm tra URL vẫn là URL chuẩn và indexable.
4. Gửi IndexNow nếu cần thông báo đến các công cụ tham gia.
5. Gửi Google Indexing API chỉ nếu trang thuộc loại đủ điều kiện.
6. Dùng URL Inspection Request indexing cho một vài URL Google quan trọng khi có lý do.
7. Theo dõi lần crawl tiếp theo và kết quả trong chỉ mục.

### Thay đổi nhỏ

Sửa khoảng trắng, lỗi dấu câu nhỏ, thay đổi CSS hoặc thành phần giao diện không ảnh hưởng nội dung thường không cần gửi một thông báo riêng. Nếu website cập nhật sitemap hoặc sự kiện IndexNow cho mọi thay đổi nhỏ, cần đánh giá lại bộ lọc sự kiện.

## 12. Quy trình xử lý URL bị xóa hoặc chuyển hướng

Xóa URL cần xử lý cả trạng thái HTTP, sitemap, liên kết nội bộ và thông báo cho công cụ tìm kiếm.

### URL bị xóa và không có trang thay thế

- Trả về 404 hoặc 410 phù hợp.
- Gỡ URL khỏi sitemap.
- Gỡ các liên kết nội bộ không còn cần thiết.
- Gửi IndexNow URL đã xóa nếu website dùng giao thức này.
- Với trang JobPosting hoặc livestream đủ điều kiện, có thể gửi thông báo xóa qua Google Indexing API theo hướng dẫn.
- Theo dõi trạng thái sau khi crawler xử lý.

### URL chuyển sang trang thay thế

- Dùng redirect phù hợp, thường là 301 cho thay đổi vĩnh viễn.
- Cập nhật sitemap chỉ chứa URL đích chuẩn.
- Sửa internal links trỏ trực tiếp đến URL mới.
- Gửi IndexNow cho URL mới hoặc thay đổi cần thông báo.
- Chỉ dùng Google Indexing API nếu URL thuộc phạm vi được phép.
- Kiểm tra redirect không tạo vòng lặp hoặc chuỗi dài.

### Phân biệt thông báo xóa với công cụ Removals

Gửi thông báo URL đã xóa qua IndexNow hoặc Google Indexing API không giống với yêu cầu ẩn URL tạm thời trong Google Search Console Removals. Removals là công cụ xử lý hiển thị theo cơ chế riêng, thường dùng khi cần ẩn nhanh; nó không thay thế việc trả về trạng thái HTTP phù hợp, noindex hoặc bảo vệ nội dung riêng tư.

Nếu nội dung cần được loại bỏ vĩnh viễn, hãy xử lý URL và quyền truy cập ở website. Không dựa riêng vào yêu cầu ẩn tạm thời.

## 13. Thiết kế pipeline tự động hóa

Một pipeline tốt lấy sự kiện từ nguồn nội dung, kiểm tra URL, chọn phương thức và ghi nhận kết quả. Không để API quyết định thay cho quy tắc xuất bản.

### Luồng đề xuất

~~~mermaid
flowchart TD
    A[CMS/catalog phát sinh sự kiện] --> B[Chuẩn hóa URL]
    B --> C[Kiểm tra public, status, canonical, robots]
    C --> D{URL có nên index?}
    D -- Không --> E[Không đưa vào sitemap; xử lý noindex/404/redirect]
    D -- Có --> F[Đưa vào sitemap và cập nhật lastmod]
    F --> G{Có cần IndexNow?}
    G -- Có --> H[Gửi IndexNow cho URL thay đổi]
    G -- Không --> I[Tiếp tục]
    H --> J{Google Indexing API đủ điều kiện?}
    I --> J
    J -- Có --> K[Gửi Google Indexing API]
    J -- Không --> L[Không gọi Google Indexing API]
    K --> M[Ghi log và theo dõi]
    L --> M
    M --> N[Search Console/Index report kiểm tra trạng thái]
~~~

### Các sự kiện nên phân biệt

| Event | Ý nghĩa | Xử lý thường gặp |
|---|---|---|
| **created** | URL mới được xuất bản | Kiểm tra indexability, thêm sitemap, IndexNow nếu cần |
| **meaningfully_updated** | Nội dung chính thay đổi | Cập nhật lastmod, IndexNow; Google Request indexing nếu chọn lọc |
| **minor_updated** | Sửa trình bày nhỏ | Thường không cần thông báo riêng |
| **redirected** | URL chuyển sang URL khác | Cập nhật sitemap/internal links, kiểm tra redirect |
| **deleted** | URL không còn tồn tại | Loại khỏi sitemap, 404/410 hoặc redirect; thông báo nếu phù hợp |
| **noindex_enabled** | URL chủ động không index | Loại khỏi sitemap, cho crawler đọc noindex |
| **restored** | URL được xuất bản lại | Kiểm tra trạng thái, thêm sitemap và thông báo theo mục tiêu |

### Pseudocode chọn phương thức

~~~text
on_url_event(event, page):
    url = normalize(page.canonical_url)

    if not page.is_public:
        stop_notifications()
        return

    if event == "deleted":
        remove_from_sitemap(url)
        set_http_status_or_redirect(page)
        if indexnow_enabled:
            notify_indexnow(url, "deleted")
        if page.is_google_indexing_api_eligible:
            notify_google_indexing_api(url, "URL_DELETED")
        return

    if not page.should_be_indexed:
        remove_from_sitemap(url)
        ensure_crawler_can_read_noindex(url)
        return

    if page.http_status != 200 or page.has_noindex:
        stop_notifications()
        return

    update_sitemap(url, page.last_meaningful_update)

    if indexnow_enabled and event in ["created", "meaningfully_updated"]:
        notify_indexnow(url, "changed")

    if page.is_google_indexing_api_eligible:
        notify_google_indexing_api(url, "URL_UPDATED")

    if page.is_priority_google_url and needs_manual_review:
        queue_for_url_inspection(url)
~~~

Đây là logic minh họa, không phải mã triển khai hoàn chỉnh. Hệ thống thực tế cần xác định trạng thái redirect, canonical, robots và URL xóa từ nguồn dữ liệu có thẩm quyền; đồng thời có retry, idempotency và log.

## 14. Kiểm tra điều kiện trước khi gửi thông báo

Không gửi URL chỉ vì CMS vừa phát sinh sự kiện. Trước khi gọi API hoặc cập nhật sitemap, kiểm tra:

### Trạng thái trang

- URL công khai và không yêu cầu đăng nhập.
- Trang trả về HTTP 200 nếu là trang đang hoạt động.
- URL không nằm trên môi trường staging.
- Không có CAPTCHA hoặc firewall chặn crawler hợp lệ.
- Nội dung chính đã được render và có thể truy cập.

### Chỉ thị lập chỉ mục

- Không có noindex ngoài chủ đích.
- Robots.txt không chặn URL cần crawl.
- Canonical trỏ đến URL đại diện đúng.
- Sitemap không chứa URL redirect hoặc URL lỗi.
- Internal links và hreflang không tạo tín hiệu mâu thuẫn.

### Chất lượng nội dung

- Nội dung đã hoàn tất và có giá trị với người dùng.
- Không phải trang trùng lặp hoặc trang tự động rỗng.
- Title và nội dung phản ánh đúng URL.
- Structured data đúng với nội dung hiển thị nếu dùng Google Indexing API.

Nếu URL chưa đủ điều kiện, hãy sửa trang trước. Thông báo URL không thể thay thế việc làm cho trang có thể crawl và index.

## 15. Quản lý quota, retry và tránh gửi trùng

Các công cụ có giới hạn hoặc cơ chế chống lạm dụng. Một hệ thống tự động cần kiểm soát số lần gửi, retry và tính trùng lặp.

### Google Search Console Request indexing

- Có quota theo property.
- Không gửi lặp cùng URL với kỳ vọng tăng tốc crawl.
- Dùng cho một số URL cần kiểm tra hoặc cập nhật quan trọng.
- Dùng sitemap cho số lượng lớn URL.
- Ghi nhận người gửi và thời điểm yêu cầu nếu quy trình cần audit.

### IndexNow

- Chỉ gửi URL mới, cập nhật hoặc xóa.
- Tránh gửi lại các URL không thay đổi.
- Gom batch theo giới hạn giao thức.
- Xử lý phản hồi 429 bằng backoff và giảm tần suất.
- Không retry vô hạn khi key hoặc URL sai.

### Google Indexing API

- Chỉ gửi URL đủ điều kiện.
- Tuân thủ quota và chính sách của Google.
- Không dùng nhiều project/account để vượt giới hạn.
- Theo dõi lỗi xác thực, quyền truy cập và phản hồi API.
- Phân biệt thông báo đã nhận với trạng thái URL trong chỉ mục.

### Idempotency và deduplication

Nếu cùng một URL được cập nhật nhiều lần trong vài phút, hệ thống có thể gộp các sự kiện thành một thông báo sau khi phiên bản cuối đã được publish. Dùng khóa sự kiện hoặc URL + loại thay đổi + phiên bản nội dung để tránh gửi trùng.

Không gộp sự kiện xóa với cập nhật sau đó một cách tùy tiện. Nếu URL đã bị xóa rồi được khôi phục, phải xử lý theo trạng thái cuối cùng và xác nhận URL thực tế.

## 16. Đo lường kết quả sau khi gửi

Mỗi phương thức có loại phản hồi khác nhau. Không dùng response code làm chỉ số thay thế cho crawl hoặc index.

| Dữ liệu | Cho biết điều gì? | Không chứng minh điều gì? |
|---|---|---|
| Sitemap submitted/read | Sitemap được gửi hoặc đọc | Mọi URL đã được crawl/index |
| Request indexing accepted | Google nhận yêu cầu trong hàng đợi | URL chắc chắn sẽ được index |
| IndexNow HTTP 200 | Endpoint nhận URL theo giao thức | Công cụ đã crawl hoặc index |
| Google Indexing API HTTP 200 | Google nhận thông báo URL đủ điều kiện | URL đã xuất hiện trong kết quả |
| URL Inspection indexed status | Trạng thái phiên bản Google đã xử lý | Trang sẽ có thứ hạng hoặc traffic |
| Search performance | Impressions, clicks, CTR và truy vấn | Mọi thay đổi đều do một lần submit URL gây ra |

### Chỉ số nên theo dõi

- Số URL mới/cập nhật/xóa theo loại nội dung.
- Số URL đủ điều kiện được gửi theo từng phương thức.
- Tỷ lệ request thành công và lỗi theo endpoint.
- Thời gian từ publish đến lần crawl được ghi nhận.
- Trạng thái index theo nhóm URL và template.
- Số URL canonical được chọn khác với canonical khai báo.
- Impressions, clicks và truy vấn sau khi trang được xử lý.

Không có thời gian cố định bảo đảm URL sẽ được crawl hoặc index sau khi gửi. Tốc độ phụ thuộc vào công cụ tìm kiếm, website, chất lượng nội dung, khả năng truy cập và các yếu tố khác.

## 17. Chẩn đoán khi gửi thành công nhưng URL chưa được index

Nếu endpoint trả về thành công nhưng URL chưa xuất hiện trên Google hoặc Bing, đừng gửi lặp ngay. Kiểm tra theo thứ tự:

1. URL có đang public và trả về trạng thái phù hợp không?
2. Crawler có bị robots.txt, firewall hoặc xác thực chặn không?
3. Có meta robots hoặc X-Robots-Tag noindex không?
4. Canonical có trỏ đến URL khác không?
5. URL có redirect hoặc soft 404 không?
6. Nội dung có đủ hữu ích và khác biệt không?
7. URL có được liên kết nội bộ và nằm trong sitemap phù hợp không?
8. Đã có thời gian để công cụ tìm kiếm crawl và xử lý chưa?
9. Phương thức gửi có đúng công cụ tìm kiếm mục tiêu không?
10. URL có thuộc phạm vi của API được sử dụng không?

### Các tình huống cụ thể

**IndexNow nhận 200 nhưng Google không thấy URL:** Đây là kết quả bình thường vì Google không tham gia IndexNow. Dùng sitemap hoặc URL Inspection cho Google.

**Google Indexing API nhận 200 nhưng trang sản phẩm không index:** Trang sản phẩm thông thường không thuộc phạm vi API. Dừng gửi API cho URL đó và dùng sitemap/URL Inspection phù hợp.

**Request indexing được nhận nhưng URL vẫn chưa index:** Kiểm tra canonical, chất lượng, nội dung trùng, robots và trạng thái crawl. Yêu cầu được nhận không bảo đảm index.

**Sitemap được đọc nhưng nhiều URL chưa index:** Phân nhóm URL theo trạng thái, xem các trang có nên index không và kiểm tra nguyên nhân như noindex, canonical khác, crawl chưa diễn ra hoặc nội dung chưa đủ giá trị.

## 18. Ví dụ thực hành theo nền tảng

### Ví dụ A: Website WordPress xuất bản bài viết mới

Một biên tập viên xuất bản bài hướng dẫn mới.

Quy trình:

1. CMS xuất bản URL và trả về 200.
2. Plugin SEO cập nhật sitemap bài viết.
3. Website thêm liên kết từ trang chuyên mục hoặc bài liên quan.
4. Nếu tích hợp IndexNow, backend gửi URL mới đến giao thức này cho Bing và công cụ tham gia.
5. Với Google, sitemap hỗ trợ khám phá; URL Inspection có thể được dùng nếu bài đặc biệt quan trọng và cần yêu cầu crawl.
6. Không gọi Google Indexing API vì bài blog thông thường không đủ điều kiện.

### Ví dụ B: Cửa hàng SaaS có 20.000 sản phẩm

Một đợt nhập catalog tạo 500 sản phẩm mới và cập nhật 2.000 sản phẩm.

Quy trình:

1. Catalog xác định URL canonical của từng sản phẩm.
2. Bộ lọc loại sản phẩm nháp, URL tham số, URL noindex và URL redirect.
3. Sitemap sản phẩm được cập nhật theo batch; lastmod lấy từ thời điểm dữ liệu sản phẩm thay đổi thực chất.
4. IndexNow gửi batch các URL mới/cập nhật đáng kể cho công cụ tham gia.
5. Google được thông báo qua sitemap; đội SEO chọn một số URL chiến lược để kiểm tra bằng URL Inspection.
6. Không gửi 2.500 yêu cầu Request indexing thủ công và không gọi Google Indexing API cho trang sản phẩm.

### Ví dụ C: Job board cập nhật tin tuyển dụng

Một tin tuyển dụng mới có structured data JobPosting.

Quy trình:

1. Kiểm tra nội dung tuyển dụng đang hiển thị, ngày hết hạn và dữ liệu có cấu trúc.
2. Thêm URL vào sitemap việc làm.
3. Gửi Google Indexing API với URL_UPDATED nếu URL đáp ứng hướng dẫn.
4. Khi tin hết hạn hoặc bị xóa, cập nhật trạng thái trang, sitemap và thông báo xóa qua API theo điều kiện.
5. Dùng URL Inspection để kiểm tra trạng thái Google đã ghi nhận.

### Ví dụ D: Website livestream

Một trang phát trực tiếp có BroadcastEvent nhúng trong VideoObject.

Quy trình:

1. Kiểm tra trang livestream và structured data đúng với trạng thái thực tế.
2. Đưa URL vào sitemap phù hợp.
3. Gửi Google Indexing API khi livestream được công bố hoặc có thay đổi đủ điều kiện.
4. Khi livestream kết thúc hoặc trang bị xóa, cập nhật nội dung và thông báo theo hướng dẫn.
5. Theo dõi trạng thái URL và dữ liệu video trong Search Console.

Ví dụ này không áp dụng cho trang video thông thường không có cấu trúc livestream đủ điều kiện.

## 19. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách xử lý |
|---|---|---|
| Nghĩ sitemap là yêu cầu index | Sitemap chỉ là tín hiệu khám phá | Theo dõi crawl/index riêng |
| Gửi Request indexing cho hàng nghìn URL | Có quota và không phù hợp số lượng lớn | Cập nhật sitemap |
| Gửi IndexNow để báo Google | Google không tham gia IndexNow | Dùng sitemap/URL Inspection |
| Dùng Google Indexing API cho bài blog | URL không thuộc phạm vi API | Dùng sitemap và Request indexing có chọn lọc |
| Dùng Google Indexing API cho sản phẩm | Trang sản phẩm thông thường không đủ điều kiện | Dùng sitemap và quy trình crawl thông thường |
| Xem HTTP 200 là đã index | Response chỉ xác nhận thông báo được nhận | Kiểm tra trạng thái trong công cụ quản trị |
| Gửi lại URL không thay đổi liên tục | Có thể bị throttling hoặc lãng phí quota | Chỉ gửi sự kiện thay đổi thực chất |
| Đưa URL noindex vào sitemap | Tín hiệu mâu thuẫn | Loại URL khỏi sitemap |
| Gửi URL redirect thay vì URL cuối | Không phản ánh URL chuẩn | Cập nhật sitemap và internal links |
| Cài nhiều plugin gửi cùng URL | Tạo request trùng và khó truy vết | Chọn một nguồn phát thông báo |
| Không xử lý lỗi trước khi submit | API không sửa robots, canonical hoặc server | Sửa trang trước khi gửi |
| Dùng API để lách chất lượng nội dung | Thông báo không bảo đảm index | Cải thiện nội dung và cấu trúc |

## 20. Mẫu quy chuẩn chọn phương thức

Có thể dùng bảng này khi thiết kế quy trình cho một website:

| Câu hỏi | Nếu có | Phương thức ưu tiên |
|---|---|---|
| Có nhiều URL chuẩn cần được khám phá hoặc cập nhật theo đợt? | Có | XML sitemap |
| Chỉ có một vài URL Google quan trọng vừa thay đổi? | Có | URL Inspection Request indexing sau khi kiểm tra |
| Website cần thông báo URL mới/cập nhật/xóa cho Bing và các engine tham gia? | Có | IndexNow |
| URL có JobPosting hoặc BroadcastEvent trong VideoObject? | Có | Cân nhắc Google Indexing API |
| Cần đọc trạng thái index hàng loạt trong phạm vi API? | Có | URL Inspection API |
| Cần tự động gửi hoặc quản lý sitemap trong Search Console? | Có | Sitemaps API |
| URL không nên index? | Có | Xử lý noindex/404/redirect và loại khỏi sitemap; không gửi như URL cần index |

## 21. Checklist triển khai trước khi chọn phương thức

### Xác định mục tiêu

- [ ] Đã xác định công cụ tìm kiếm cần thông báo.
- [ ] Đã xác định URL mới, cập nhật, xóa hay chuyển hướng.
- [ ] Đã xác định URL có nên được lập chỉ mục hay không.
- [ ] Đã xác định số lượng URL và mức độ khẩn cấp thực tế.

### Kiểm tra URL

- [ ] URL public và trả về trạng thái phù hợp.
- [ ] Canonical trỏ đến URL đại diện đúng.
- [ ] Không có noindex ngoài chủ đích.
- [ ] robots.txt không chặn crawler cần thiết.
- [ ] Nội dung hoàn tất, hữu ích và không phải bản trùng.
- [ ] Internal links và sitemap dùng URL chuẩn.

### Chọn phương thức

- [ ] Sitemap được dùng cho tập URL cần khám phá ở quy mô lớn.
- [ ] Request indexing chỉ dùng cho một số URL Google quan trọng.
- [ ] IndexNow chỉ dùng khi cần thông báo cho các công cụ tham gia giao thức.
- [ ] Google Indexing API chỉ dùng cho JobPosting hoặc BroadcastEvent trong VideoObject đủ điều kiện.
- [ ] URL Inspection API được hiểu là API kiểm tra trạng thái, không phải API yêu cầu index.
- [ ] Sitemaps API được dùng để quản lý/gửi sitemap, không nhầm với Indexing API.

### Vận hành và theo dõi

- [ ] Có cơ chế deduplicate và giới hạn retry.
- [ ] Có log request, response, URL và thời điểm.
- [ ] Không gửi URL không thay đổi lặp lại.
- [ ] Có cách xử lý lỗi key, quota, 429 và xác thực.
- [ ] Theo dõi crawl/index sau khi gửi.
- [ ] Không xem response thành công là bằng chứng URL đã index.
- [ ] Có owner chịu trách nhiệm và lịch rà soát.

## 22. Tài liệu tham khảo chính thức

Các giới hạn và phạm vi API có thể được cập nhật. Trước khi triển khai, hãy kiểm tra tài liệu chính thức:

- Google Search Central, Ask Google to recrawl your URLs: https://developers.google.com/search/docs/crawling-indexing/ask-google-to-recrawl
- Google Search Console Help, URL Inspection tool: https://support.google.com/webmasters/answer/9012289
- Google Search Central, Indexing API Quickstart: https://developers.google.com/search/apis/indexing-api/v3/quickstart
- Google Search Central, Using the Indexing API: https://developers.google.com/search/apis/indexing-api/v3/using-api
- IndexNow, Documentation: https://www.indexnow.org/documentation
- IndexNow, FAQ: https://www.indexnow.org/faq
- Google Search Console API, Sitemaps: https://developers.google.com/webmaster-tools/v1/sitemaps
- Google Search Console API, URL Inspection: https://developers.google.com/webmaster-tools/v1/urlInspection.index/inspect

## Kết luận

Chọn phương thức thông báo URL theo đúng công cụ tìm kiếm, loại nội dung, quy mô và nền tảng sẽ giúp quy trình xuất bản hiệu quả và dễ kiểm soát. Sitemap phù hợp để khai báo tập URL chuẩn ở quy mô lớn; Request indexing dành cho một số URL Google quan trọng; IndexNow thông báo thay đổi cho các công cụ tìm kiếm tham gia nhưng không gửi đến Google; Google Indexing API chỉ dành cho trang tuyển dụng và livestream đáp ứng điều kiện cụ thể.

Trước khi gửi, hãy xác nhận URL công khai, trạng thái HTTP, canonical, robots, noindex và chất lượng nội dung. Sau khi gửi, theo dõi trạng thái crawl và index bằng công cụ tương ứng. Phản hồi thành công chỉ cho biết thông báo đã được nhận; quyết định crawl, lập chỉ mục và hiển thị vẫn thuộc về từng công cụ tìm kiếm.
