# Thực hành Google Indexing API với JobPosting hoặc BroadcastEvent trong VideoObject, loại trừ trang sản phẩm thường

Google Indexing API cho phép website gửi thông báo trực tiếp khi một số trang được thêm, cập nhật hoặc gỡ bỏ. API được thiết kế cho các loại nội dung thay đổi nhanh, đặc biệt là tin tuyển dụng và trang video phát trực tiếp. Khi nhận thông báo hợp lệ, Google có thể lên lịch thu thập lại URL sớm hơn để cập nhật kết quả tìm kiếm.

Đây không phải API yêu cầu lập chỉ mục cho mọi URL. Google giới hạn phạm vi hỗ trợ ở trang có dữ liệu có cấu trúc JobPosting hoặc BroadcastEvent được nhúng trong VideoObject. Một trang sản phẩm thông thường, kể cả có Product structured data, không thuộc nhóm được hỗ trợ. Gửi hàng loạt URL sản phẩm qua Indexing API là sử dụng sai phạm vi; với các trang đó, website tiếp tục quản lý sitemap, liên kết nội bộ và kiểm tra URL bằng Search Console.

Bài học này hướng dẫn thực hành theo vòng đời đầy đủ: xác định URL đủ điều kiện, chuẩn bị dữ liệu có cấu trúc, thiết lập Google Cloud và Search Console, tạo thông tin xác thực, gửi thông báo URL_UPDATED hoặc URL_DELETED, đọc metadata, xử lý lỗi và đưa quy trình vào vận hành tự động. Trọng tâm là dùng API đúng loại nội dung và hiểu rõ sự khác nhau giữa việc Google nhận thông báo, thu thập lại trang và thực sự lập chỉ mục.

Sau bài học này, người học có thể:

- Xác định trang nào được phép gửi qua Google Indexing API.
- Phân biệt JobPosting, BroadcastEvent trong VideoObject và trang sản phẩm thông thường.
- Kiểm tra điều kiện dữ liệu có cấu trúc trước khi gửi thông báo.
- Thiết lập project, bật API, tạo service account và cấp quyền Search Console.
- Tạo OAuth access token đúng scope và gửi yêu cầu bằng HTTP.
- Chọn URL_UPDATED hoặc URL_DELETED theo vòng đời trang.
- Tra cứu metadata và hiểu giới hạn của kết quả API.
- Tổ chức batch, quota, retry, nhật ký và quy trình tự động an toàn.
- Đánh giá kết quả bằng crawl, URL Inspection, Page indexing và Search Console.

## 1. Google Indexing API giải quyết vấn đề gì?

### Thông báo thay đổi URL

Thông thường, Google phát hiện thay đổi qua crawl định kỳ, liên kết nội bộ, sitemap và các nguồn khám phá khác. Với nội dung có vòng đời ngắn, chờ đến lần crawl tiếp theo có thể khiến kết quả tìm kiếm hiển thị thông tin đã cũ.

Indexing API cho phép chủ website thông báo một URL đủ điều kiện đã được xuất bản, cập nhật hoặc gỡ bỏ. Google nhận thông báo và có thể lên lịch thu thập lại URL. Cơ chế này đặc biệt hữu ích với:

- Tin tuyển dụng mới cần xuất hiện khi vị trí đang mở.
- Tin tuyển dụng đã hết hạn hoặc được tuyển đủ người.
- Trang phát trực tiếp khi chương trình bắt đầu.
- Trang livestream sau khi kết thúc và dữ liệu BroadcastEvent được cập nhật.

### API không bảo đảm lập chỉ mục

Phải phân biệt ba trạng thái:

1. **Thông báo được chấp nhận:** API nhận yêu cầu hợp lệ và trả phản hồi thành công.
2. **Crawl được thực hiện:** Googlebot truy cập lại URL tại thời điểm Google quyết định.
3. **Được lập chỉ mục hoặc hiển thị:** Google đánh giá nội dung, canonical, chất lượng, chính sách và quyết định có đưa trang vào chỉ mục hoặc tính năng tìm kiếm hay không.

Phản hồi HTTP 200 từ API chỉ cho biết thông báo đã được tiếp nhận thành công. Nó không chứng minh URL đã được crawl, đã được index hoặc sẽ có thứ hạng. Việc URL đủ điều kiện dùng API cũng không đồng nghĩa trang chắc chắn được hiển thị trong Jobs hoặc Video features.

### Không phải công cụ submit URL đại trà

Indexing API có phạm vi được Google quy định rõ. Không dùng API để:

- Gửi tất cả trang sản phẩm hoặc danh mục thương mại điện tử.
- Gửi mọi bài blog, bài tin tức hoặc landing page.
- Tạo nhiều service account hoặc project để vượt quota.
- Gửi URL không có loại dữ liệu có cấu trúc được hỗ trợ.
- Gửi thông báo lặp liên tục chỉ để cố thúc đẩy thứ hạng.

Các yêu cầu gửi qua API vẫn chịu chính sách chống spam và giới hạn sử dụng của Google. Việc lạm dụng có thể khiến quyền truy cập API bị thu hồi.

## 2. Xác định URL đủ điều kiện

Đây là bước quan trọng nhất trước khi thiết lập kỹ thuật. Hãy phân loại theo nội dung thật trên trang và dữ liệu có cấu trúc được Google hỗ trợ.

| Loại trang | Structured data | Có thuộc phạm vi Indexing API? | Cách xử lý |
|---|---|---|---|
| Trang tuyển dụng đang mở | JobPosting | Có | Gửi URL_UPDATED khi đăng mới hoặc cập nhật |
| Trang tuyển dụng hết hạn | JobPosting trước đó | Có thể gửi thông báo gỡ theo vòng đời và điều kiện xóa | Hết hạn dữ liệu, xóa markup hoặc URL theo chính sách; gửi URL_DELETED khi đủ điều kiện |
| Trang xem livestream | VideoObject có publication chứa BroadcastEvent | Có | Gửi URL_UPDATED khi live, khi kết thúc và khi markup thay đổi |
| Trang video thông thường | Chỉ VideoObject | Không thuộc nhóm Indexing API được hỗ trợ nếu không có BroadcastEvent livestream | Sitemap, video structured data và công cụ Search Console |
| Trang sản phẩm | Product | Không | Sitemap, internal links, URL Inspection |
| Trang danh mục sản phẩm | BreadcrumbList, ItemList hoặc dữ liệu khác | Không | Sitemap và cấu trúc liên kết nội bộ |
| Bài blog hoặc trang dịch vụ | Article, WebPage hoặc dữ liệu khác | Không | Sitemap, liên kết nội bộ và crawl thông thường |

### JobPosting

Trang phải mô tả một vị trí đang tuyển thực sự, có thông tin công việc và cách ứng tuyển phù hợp. Không đánh dấu trang giới thiệu hội chợ việc làm, nội dung quảng cáo hoặc trang chỉ thu thập hồ sơ khi không có vị trí đang tuyển thành JobPosting.

Google yêu cầu dữ liệu có cấu trúc phản ánh đúng nội dung nhìn thấy trên trang. Tin tuyển dụng cần có tiêu đề công việc, mô tả đầy đủ, ngày đăng, tổ chức tuyển dụng và địa điểm làm việc theo trường hợp áp dụng. Trang phải cho người tìm việc xem thông tin công việc mà không bắt buộc đăng nhập và cần có cách ứng tuyển.

### BroadcastEvent trong VideoObject

API hỗ trợ trang livestream có BroadcastEvent được lồng trong VideoObject. Chỉ có VideoObject cho một video đã tải lên hoặc video phát lại không đủ để xếp trang vào trường hợp livestream này.

Trang cần là trang xem video thực tế, dữ liệu phải mô tả đúng chương trình đang phát hoặc đã phát. Google hướng dẫn gửi thông báo khi video bắt đầu live, khi stream kết thúc và markup được cập nhật endDate, hoặc khi có thay đổi markup cần Google biết.

### Trang sản phẩm thông thường bị loại trừ

Một sản phẩm có Product structured data hợp lệ vẫn không trở thành URL đủ điều kiện của Indexing API. Đừng thêm JobPosting hoặc BroadcastEvent giả vào trang sản phẩm để tìm cách sử dụng API. Dữ liệu có cấu trúc phải đúng loại nội dung và phản ánh nội dung thật.

Với sản phẩm, hãy:

- Đưa URL chuẩn vào sitemap phù hợp.
- Dùng liên kết nội bộ từ danh mục, bộ lọc được kiểm soát và trang liên quan.
- Bảo đảm trang trả mã HTTP phù hợp, có thể crawl và không bị chặn ngoài ý muốn.
- Kiểm tra Product structured data bằng Rich Results Test khi tính năng tương ứng được hỗ trợ.
- Dùng URL Inspection để xem Google nhận diện URL và canonical như thế nào.

## 3. Chuẩn bị JobPosting trước khi gửi

Indexing API không sửa dữ liệu có cấu trúc thay cho website. Trước khi gửi URL_UPDATED, trang phải được xuất bản với dữ liệu JobPosting chính xác và có thể truy cập. Google khuyến nghị dùng Indexing API cho URL tuyển dụng để báo thay đổi nhanh hơn so với chỉ chờ sitemap; sitemap vẫn cần cho phạm vi website nói chung.

### Các trường quan trọng

| Thuộc tính | Ý nghĩa và yêu cầu |
|---|---|
| @type | JobPosting |
| title | Tên vị trí công việc, không phải tiêu đề quảng cáo hoặc mã tuyển dụng |
| datePosted | Ngày đăng tuyển ban đầu, theo định dạng ngày/giờ ISO 8601 |
| description | Mô tả công việc đầy đủ bằng HTML, gồm trách nhiệm, kỹ năng, trình độ và kinh nghiệm |
| hiringOrganization | Tổ chức thực sự tuyển dụng |
| jobLocation | Địa điểm làm việc; cần addressCountry khi khai báo địa chỉ thực tế |
| validThrough | Thời điểm hết hạn nếu tin có ngày hết hạn |

datePosted là ngày nhà tuyển dụng đăng tin ban đầu. Khi chỉ sửa mô tả hoặc thông tin ứng tuyển, không thay datePosted thành ngày cập nhật mới.

Với việc làm hoàn toàn từ xa, có thể dùng jobLocationType và applicantLocationRequirements theo hướng dẫn của Google; jobLocation không bắt buộc nếu applicantLocationRequirements được khai báo phù hợp.

### Ví dụ JSON-LD

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "JobPosting",
  "title": "Chuyên viên SEO kỹ thuật",
  "description": "<p>Phụ trách kiểm tra khả năng crawl, lập chỉ mục và cải thiện cấu trúc website.</p><p>Yêu cầu: có kinh nghiệm SEO kỹ thuật, phân tích dữ liệu và làm việc với nhóm phát triển.</p>",
  "datePosted": "2026-12-10",
  "validThrough": "2027-01-31T23:59:59+07:00",
  "employmentType": "FULL_TIME",
  "hiringOrganization": {
    "@type": "Organization",
    "name": "Example Digital",
    "sameAs": "https://jobs.example.com"
  },
  "jobLocation": {
    "@type": "Place",
    "address": {
      "@type": "PostalAddress",
      "streetAddress": "12 Nguyễn Huệ",
      "addressLocality": "Thành phố Hồ Chí Minh",
      "addressCountry": "VN"
    }
  }
}
</script>
~~~

Đây là dữ liệu minh họa. Khi triển khai, thay tên tổ chức, địa chỉ, ngày đăng, thời hạn và mô tả bằng dữ liệu tuyển dụng thật. Không sao chép cùng một JobPosting cho nhiều URL nếu các trang không đại diện cho những vị trí độc lập.

### Điều kiện nội dung

- Vị trí phải đang tuyển và có cách ứng tuyển thực tế.
- Mô tả phải đầy đủ, chính xác và khớp nội dung hiển thị.
- Không dùng một trang danh mục tuyển dụng chứa nhiều vị trí làm một JobPosting chung nếu mỗi vị trí cần URL riêng.
- Không để tin hết hạn tiếp tục được trình bày như vị trí đang mở.
- Nếu tin có hạn, validThrough phải phản ánh đúng ngày hết hạn.
- Khi vị trí được tuyển đủ trước hạn, phải cập nhật trạng thái sớm.

### Kiểm tra trước khi gửi

1. Mở URL công khai và xác nhận người dùng có thể xem tin.
2. Kiểm tra mã phản hồi, robots.txt, meta robots và yêu cầu đăng nhập.
3. Kiểm tra JSON-LD có cú pháp hợp lệ và khớp nội dung.
4. Dùng Rich Results Test và URL Inspection.
5. Chỉ gửi Indexing API sau khi trang đã được triển khai thực tế.

## 4. Chuẩn bị BroadcastEvent trong VideoObject

Đối với livestream, BroadcastEvent phải được lồng trong thuộc tính publication của VideoObject. Các trường của BroadcastEvent mô tả trạng thái và thời gian phát.

### Các thuộc tính quan trọng

| Thuộc tính | Ý nghĩa |
|---|---|
| VideoObject.name | Tên video |
| VideoObject.thumbnailUrl | URL ảnh thumbnail riêng của video |
| VideoObject.uploadDate | Ngày/giờ video được xuất bản lần đầu |
| VideoObject.embedUrl hoặc contentUrl | Đường dẫn nhúng hoặc nội dung video theo yêu cầu phù hợp |
| publication | Một BroadcastEvent hoặc danh sách các BroadcastEvent |
| publication.isLiveBroadcast | Boolean cho biết nội dung là chương trình phát trực tiếp |
| publication.startDate | Thời điểm bắt đầu hoặc dự kiến bắt đầu, ISO 8601 |
| publication.endDate | Thời điểm kết thúc hoặc dự kiến kết thúc, ISO 8601 |

Khi livestream kết thúc, cần cập nhật endDate thành thời điểm thực tế. Nếu chưa biết chính xác thời điểm kết thúc trước khi phát, có thể cung cấp thời điểm dự kiến; sau khi kết thúc phải cập nhật.

### Ví dụ JSON-LD

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "VideoObject",
  "name": "Livestream giới thiệu sản phẩm mới",
  "description": "Chương trình phát trực tiếp giới thiệu tính năng và hướng dẫn sử dụng.",
  "thumbnailUrl": "https://video.example.com/images/live-thumbnail.jpg",
  "uploadDate": "2026-12-15T08:30:00+07:00",
  "embedUrl": "https://video.example.com/watch/live-launch",
  "publication": {
    "@type": "BroadcastEvent",
    "isLiveBroadcast": true,
    "startDate": "2026-12-15T09:00:00+07:00",
    "endDate": "2026-12-15T10:30:00+07:00"
  }
}
</script>
~~~

Đây là ví dụ cấu trúc. URL thumbnail, trang xem, thời gian và nội dung phải là dữ liệu thật. Không khai báo isLiveBroadcast là true cho một video tải lên thông thường không có sự kiện phát trực tiếp.

### Sự kiện gửi thông báo

| Sự kiện | Thay đổi trên trang | Thông báo API |
|---|---|---|
| Trang livestream được xuất bản và chương trình bắt đầu | VideoObject và BroadcastEvent đã có, isLiveBroadcast true, startDate đúng | URL_UPDATED |
| Livestream kết thúc nhưng trang vẫn giữ video phát lại | Cập nhật endDate thực tế và trạng thái markup | URL_UPDATED |
| Thay đổi metadata livestream có ý nghĩa | Cập nhật markup hiển thị trên trang | URL_UPDATED |
| Trang livestream bị xóa hoàn toàn hoặc được noindex theo quy trình loại bỏ | Trang đáp ứng điều kiện gỡ URL | URL_DELETED |

Một livestream kết thúc không nhất thiết đồng nghĩa phải xóa trang. Nếu trang tiếp tục cung cấp video phát lại hữu ích, cập nhật dữ liệu và gửi URL_UPDATED để Google biết nội dung đã thay đổi.

## 5. Thiết lập Google Cloud và Search Console

Trước khi gửi yêu cầu, cần thiết lập project và quyền xác thực. API sử dụng OAuth access token, không phải chỉ thêm API key vào URL.

### Bước 1: Tạo project và bật Indexing API

1. Đăng nhập Google Cloud Console bằng tài khoản được phép quản lý project.
2. Tạo project mới hoặc chọn project phù hợp.
3. Mở API Library.
4. Tìm Indexing API và bật API cho project.
5. Kiểm tra project đang chọn đúng trước khi tạo thông tin xác thực.

### Bước 2: Tạo service account

1. Mở trang Service Accounts của project.
2. Tạo service account với tên mô tả rõ mục đích, ví dụ indexing-notifier.
3. Tạo key JSON nếu quy trình triển khai cần dùng private key.
4. Lưu key trong secret manager hoặc kho bí mật được kiểm soát.

File JSON chứa private key. Không commit vào Git, không gửi qua email/chat, không ghi nội dung key vào log và không đặt trong thư mục public của website. Nếu key bị lộ, cần thu hồi/rotate và rà soát việc sử dụng.

### Bước 3: Xác minh website trong Search Console

1. Xác minh quyền sở hữu website bằng một Search Console property.
2. Có thể dùng Domain property hoặc URL-prefix property phù hợp với phạm vi URL.
3. Trong danh sách Verified owners, thêm email service account làm delegated owner.
4. Đảm bảo property bao phủ URL mà hệ thống sẽ gửi.

Chỉ có service account trong Google Cloud chưa đủ. Nếu service account chưa được cấp quyền owner cho Search Console property phù hợp, yêu cầu có thể bị từ chối.

### Bước 4: Tạo OAuth access token

Các yêu cầu Indexing API cần scope:

~~~text
https://www.googleapis.com/auth/indexing
~~~

Token được tạo từ thông tin xác thực service account và có thời hạn. Thư viện xác thực của Google có thể tự làm mới token khi cần. Không tự lưu token dài hạn trong source code.

## 6. Gửi thông báo URL_UPDATED

URL_UPDATED dùng khi trang đủ điều kiện được xuất bản mới hoặc nội dung của trang đã thay đổi và cần Google xem xét crawl lại.

### Endpoint và payload

HTTP method: POST

~~~text
https://indexing.googleapis.com/v3/urlNotifications:publish
~~~

Header:

~~~http
Authorization: Bearer ACCESS_TOKEN
Content-Type: application/json
~~~

Body:

~~~json
{
  "url": "https://jobs.example.com/jobs/seo-specialist",
  "type": "URL_UPDATED"
}
~~~

URL phải là địa chỉ đầy đủ của trang cần thông báo. Không gửi URL trang chủ hoặc URL sản phẩm thông thường chỉ vì muốn Google crawl nhanh hơn.

### Ví dụ Python dùng google-auth

Cài thư viện cần thiết:

~~~bash
pip install google-auth requests
~~~

Mã gửi một thông báo:

~~~python
from google.oauth2 import service_account
from google.auth.transport.requests import AuthorizedSession

SCOPES = ["https://www.googleapis.com/auth/indexing"]
KEY_FILE = "secrets/indexing-service-account.json"
ENDPOINT = "https://indexing.googleapis.com/v3/urlNotifications:publish"

credentials = service_account.Credentials.from_service_account_file(
    KEY_FILE,
    scopes=SCOPES,
)
session = AuthorizedSession(credentials)

payload = {
    "url": "https://jobs.example.com/jobs/seo-specialist",
    "type": "URL_UPDATED",
}

response = session.post(
    ENDPOINT,
    json=payload,
    timeout=30,
)
response.raise_for_status()
print(response.json())
~~~

Ví dụ dùng URL giả định và đường dẫn key minh họa. Trong production, cấu hình vị trí secret theo môi trường triển khai và không ghi thông tin xác thực ra log.

### Khi nào gửi URL_UPDATED?

- Khi một tin tuyển dụng đủ điều kiện được xuất bản.
- Khi tiêu đề, mô tả, địa điểm, mức lương, cách ứng tuyển hoặc trạng thái tuyển dụng thay đổi thực chất.
- Khi trang livestream bắt đầu phát.
- Khi livestream kết thúc và BroadcastEvent được cập nhật endDate.
- Khi dữ liệu có cấu trúc của livestream thay đổi và cần Google biết.

Không cần gửi thông báo chỉ vì thay đổi một dấu câu hoặc chỉnh CSS không ảnh hưởng dữ liệu trang.

## 7. Gửi thông báo URL_DELETED

URL_DELETED dùng để thông báo URL đủ điều kiện đã được gỡ khỏi Google Search. Yêu cầu này không tự xóa trang trên máy chủ và cũng không tự thêm noindex.

### Điều kiện trước khi gửi

Theo tài liệu sử dụng API, trước khi gửi yêu cầu loại bỏ, URL phải:

- Trả mã 404 hoặc 410; hoặc
- Có chỉ thị meta robots noindex mà crawler có thể đọc.

Với tin tuyển dụng, cần xử lý trạng thái hết hạn theo hướng dẫn JobPosting. Có thể đặt validThrough trong quá khứ, xóa trang để trả 404/410 hoặc gỡ dữ liệu JobPosting khỏi trang. Nếu mục tiêu là loại toàn bộ URL khỏi chỉ mục, cần đáp ứng điều kiện xóa URL của Indexing API, chẳng hạn trả 404/410 hoặc noindex.

Không để trang tiếp tục thể hiện vị trí đã tuyển đủ người như một công việc đang mở.

### Payload

~~~json
{
  "url": "https://jobs.example.com/jobs/seo-specialist",
  "type": "URL_DELETED"
}
~~~

Gửi đến cùng endpoint publish bằng HTTP POST và OAuth token hợp lệ.

### Vòng đời tin tuyển dụng

1. Tin được duyệt và xuất bản với JobPosting hợp lệ.
2. Gửi URL_UPDATED.
3. Khi có thay đổi, cập nhật trang và dữ liệu có cấu trúc rồi gửi URL_UPDATED.
4. Khi vị trí hết hạn hoặc được tuyển đủ, cập nhật validThrough, gỡ JobPosting hoặc gỡ trang theo chính sách.
5. Nếu yêu cầu URL rời khỏi chỉ mục, bảo đảm trang đáp ứng điều kiện 404/410 hoặc noindex rồi gửi URL_DELETED.
6. Kiểm tra metadata thông báo và theo dõi trạng thái URL bằng Search Console.

### Vòng đời livestream

1. Xuất bản trang xem video với VideoObject và BroadcastEvent đúng.
2. Khi chương trình bắt đầu, gửi URL_UPDATED.
3. Khi chương trình kết thúc, cập nhật endDate và các trạng thái liên quan.
4. Gửi URL_UPDATED để Google nhận biết markup đã thay đổi.
5. Nếu trang phát lại vẫn hữu ích, giữ trang hoạt động và dữ liệu video phù hợp.
6. Chỉ gửi URL_DELETED nếu trang thực sự bị gỡ hoặc được noindex theo điều kiện loại bỏ.

## 8. Kiểm tra trạng thái thông báo bằng getMetadata

Indexing API có phương thức metadata để xem thời điểm Google nhận thông báo cập nhật hoặc xóa gần nhất cho một URL.

### Endpoint

~~~text
https://indexing.googleapis.com/v3/urlNotifications/metadata
~~~

HTTP method: GET

Tham số bắt buộc là URL được URL-encode:

~~~text
GET https://indexing.googleapis.com/v3/urlNotifications/metadata?url=https%3A%2F%2Fjobs.example.com%2Fjobs%2Fseo-specialist
~~~

### Ví dụ Python

~~~python
METADATA_ENDPOINT = (
    "https://indexing.googleapis.com/v3/urlNotifications/metadata"
)

url = "https://jobs.example.com/jobs/seo-specialist"

response = session.get(
    METADATA_ENDPOINT,
    params={"url": url},
    timeout=30,
)
response.raise_for_status()
metadata = response.json()
print(metadata)
~~~

Thư viện HTTP tự mã hóa tham số URL khi dùng params.

### Cách đọc metadata

Phản hồi có thể chứa:

~~~json
{
  "url": "https://jobs.example.com/jobs/seo-specialist",
  "latest_update": {
    "type": "URL_UPDATED",
    "notify_time": "2026-12-15T02:30:00Z"
  },
  "latest_remove": {
    "type": "URL_DELETED",
    "notify_time": "2026-12-20T10:00:00Z"
  }
}
~~~

Các giá trị thời gian trong ví dụ chỉ minh họa. Metadata cho biết lần thông báo gần nhất mà Google nhận được. Nó không cho biết Google đã crawl xong, đã index hay đã xóa URL khỏi chỉ mục. Muốn kiểm tra trạng thái lập chỉ mục, tiếp tục dùng URL Inspection và báo cáo Page indexing.

## 9. Batch request và quota

### Gửi nhiều thông báo trong một batch

Google hỗ trợ gộp tối đa 100 request vào một HTTP multipart batch:

~~~text
https://indexing.googleapis.com/batch
~~~

Mỗi phần trong batch là một HTTP request độc lập, có method, URL, header và body riêng. Batch giúp giảm số kết nối HTTP, nhưng không làm giảm số lượng request tính quota.

Ví dụ, gộp 20 URL trong một batch vẫn tính là 20 request publish.

### Quota mặc định được công bố

Tại tài liệu Google cập nhật ngày 07/11/2026, quota mặc định được công bố như sau:

| Loại quota | Mặc định |
|---|---:|
| Publish request mỗi project mỗi ngày | 200 |
| Metadata request mỗi project mỗi phút | 180 |
| Tổng request mỗi project mỗi phút trên các endpoint | 380 |

Quota publish tính cả URL_UPDATED và URL_DELETED. Quota ngày reset theo nửa đêm Pacific Time. Google có thể thay đổi hạn mức; cần xem quota thực tế trong Google API Console của project.

Indexing API hiện được cung cấp không thu phí, nhưng vẫn chịu quota và chính sách chống spam.

### Quản lý hàng đợi

Với website có nhiều tin tuyển dụng hoặc livestream, nên tạo hàng đợi sự kiện:

- Mỗi sự kiện có URL, loại nội dung, loại thông báo và thời điểm phát sinh.
- Chỉ cho phép URL có loại dữ liệu được hỗ trợ vào hàng đợi.
- Gộp các thay đổi gần nhau để tránh gửi trùng.
- Theo dõi quota còn lại trước khi gửi.
- Giới hạn tốc độ và batch theo quota.
- Lưu phản hồi API, mã lỗi và thời gian thử lại.

Không tạo nhiều project hoặc tài khoản để vượt giới hạn. Việc cố tình lách quota có thể khiến quyền truy cập bị thu hồi.

## 10. Thiết kế quy trình tự động trong hệ thống nội dung

Indexing API phù hợp với workflow dựa trên sự kiện. Không nên chạy một cron job gửi toàn bộ URL trong database mỗi ngày.

### Luồng xuất bản tin tuyển dụng

~~~text
Tin tuyển dụng được duyệt
        |
        v
Kiểm tra trang công khai và JobPosting
        |
        v
Validate structured data
        |
        v
Đưa URL đủ điều kiện vào queue
        |
        v
Gửi URL_UPDATED
        |
        v
Lưu response và notification metadata
        |
        v
Theo dõi crawl/index trong Search Console
~~~

### Luồng cập nhật trạng thái

Khi CMS nhận sự kiện job_updated, job_expired hoặc job_removed:

1. Tìm URL canonical của tin.
2. Kiểm tra tin vẫn đủ điều kiện sử dụng API.
3. Cập nhật nội dung và structured data trước khi gửi.
4. Nếu tin vẫn mở, gửi URL_UPDATED.
5. Nếu tin hết hạn, xử lý validThrough, JobPosting markup và trạng thái HTTP/noindex.
6. Khi đáp ứng điều kiện loại bỏ, gửi URL_DELETED.
7. Lưu trạng thái và kết quả xử lý vào nhật ký.

### Luồng livestream

CMS hoặc hệ thống phát video có thể phát các sự kiện:

- livestream_started
- livestream_ended
- livestream_metadata_changed
- livestream_page_removed

Ánh xạ:

| Event | Hành động trên trang | API notification |
|---|---|---|
| livestream_started | Xác nhận trang xem và BroadcastEvent đã công khai | URL_UPDATED |
| livestream_ended | Cập nhật endDate và trạng thái phát | URL_UPDATED |
| livestream_metadata_changed | Cập nhật markup đúng với video | URL_UPDATED |
| livestream_page_removed | Xóa trang hoặc thêm noindex theo kế hoạch | URL_DELETED sau khi đủ điều kiện |

### Dedupe và idempotency ở tầng ứng dụng

API không thay thế việc quản lý sự kiện trong CMS. Hệ thống nên:

- Dùng URL chuẩn làm khóa nhóm thông báo.
- Lưu loại sự kiện và thời điểm gửi gần nhất.
- Không gửi nhiều thông báo giống nhau khi cùng một lần xuất bản phát nhiều webhook.
- Giữ trạng thái pending, sent, failed và retry_scheduled.
- Ghi lại payload đã gửi nhưng không ghi access token hoặc private key.
- Có cách phát lại sự kiện thất bại sau khi nguyên nhân được sửa.

## 11. Xử lý lỗi API

Không phải mọi lỗi đều nên retry ngay. Trước tiên hãy phân biệt lỗi cấu hình, quyền, dữ liệu và quota.

| HTTP status | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| 400 Bad Request | JSON sai, thiếu url/type, URL không hợp lệ hoặc request sai cấu trúc | Kiểm tra payload, Content-Type và endpoint |
| 401 Unauthorized | Token thiếu, hết hạn hoặc không hợp lệ | Tạo/làm mới OAuth token và kiểm tra Authorization header |
| 403 Forbidden | API chưa bật, service account thiếu quyền Search Console hoặc project bị hạn chế | Kiểm tra API enablement, delegated owner và project |
| 404 Not Found | Endpoint sai hoặc tài nguyên/đường dẫn API không đúng | Kiểm tra URL endpoint và method |
| 429 Too Many Requests | Vượt quota hoặc tốc độ request | Giảm tốc độ, chờ theo Retry-After nếu có và dùng exponential backoff |
| 5xx | Sự cố tạm thời phía dịch vụ | Retry có giới hạn, backoff và ghi log |

### Exponential backoff

Khi gặp lỗi tạm thời như 429 hoặc 5xx, có thể thử lại với thời gian chờ tăng dần:

~~~text
Lần 1: chờ 2 giây
Lần 2: chờ 4 giây
Lần 3: chờ 8 giây
Lần 4: chờ 16 giây
~~~

Đây là ví dụ minh họa. Trong production, đặt giới hạn số lần retry, thêm jitter để tránh nhiều worker gửi lại cùng lúc và tôn trọng Retry-After nếu response có cung cấp.

Không retry vô hạn lỗi 400 hoặc 403. Sửa payload/quyền trước rồi mới đưa sự kiện trở lại queue.

### Nhật ký lỗi nên có gì?

- URL đã chuẩn hóa.
- Loại nội dung: JobPosting hoặc livestream.
- Loại thông báo: URL_UPDATED hoặc URL_DELETED.
- Thời điểm gửi và response status.
- Mã lỗi và thông điệp đã loại bỏ dữ liệu nhạy cảm.
- Số lần retry và thời điểm retry tiếp theo.
- Trạng thái structured data và HTTP tại thời điểm gửi.

## 12. Kiểm tra kết quả sau khi gửi

### Kiểm tra phản hồi API

Sau khi gửi, xác nhận:

- HTTP status là 200.
- Response body có metadata tương ứng.
- URL trong response khớp URL gửi.
- Loại notification và thời điểm được ghi nhận.

### Kiểm tra getMetadata

Tra cứu metadata để xác nhận Google đã nhận notification. Nếu chưa có metadata mong đợi, kiểm tra request, quyền, project và URL đã gửi.

### Kiểm tra URL Inspection

Trong Search Console:

- Kiểm tra URL có thể truy cập hay không.
- Kiểm tra lần crawl gần nhất khi có dữ liệu.
- Kiểm tra canonical Google chọn.
- Kiểm tra trạng thái lập chỉ mục.
- Kiểm tra trang có bị robots, noindex hoặc yêu cầu đăng nhập chặn không.

### Kiểm tra tính năng tìm kiếm

Với JobPosting, theo dõi báo cáo Enhancements/Job posting và cảnh báo liên quan trong Search Console nếu có. Với livestream, kiểm tra structured data video và khả năng hiển thị LIVE badge theo hướng dẫn.

Một URL có thể được crawl nhưng không xuất hiện trong rich result nếu structured data thiếu, nội dung không đáp ứng chính sách, video không đủ điều kiện hoặc Google chọn cách hiển thị khác.

### Không đánh giá chỉ bằng thời gian gửi

Không đặt SLA nội bộ kiểu “API trả 200 là URL phải index trong 5 phút”. Google chỉ nói có thể lên lịch crawl sớm hơn. Thời gian crawl, xử lý và index phụ thuộc hệ thống tìm kiếm, chất lượng nội dung và nhiều điều kiện khác.

## 13. Ví dụ thực hành A: xuất bản và cập nhật JobPosting

Một website tuyển dụng có URL:

~~~text
https://jobs.example.com/jobs/seo-specialist
~~~

Trang mô tả vị trí Chuyên viên SEO kỹ thuật, có ngày đăng, tổ chức tuyển dụng, địa điểm, mô tả công việc và cách ứng tuyển. Trang đã được kiểm tra và có JobPosting hợp lệ.

### Khi đăng tin

1. CMS xuất bản trang và dữ liệu JSON-LD.
2. Kiểm tra trang trả 200 và không bị chặn.
3. Chạy Rich Results Test và URL Inspection.
4. Gửi URL_UPDATED.
5. Lưu response và thời điểm gửi.

Payload:

~~~json
{
  "url": "https://jobs.example.com/jobs/seo-specialist",
  "type": "URL_UPDATED"
}
~~~

### Khi thay đổi mô tả và hạn ứng tuyển

1. Cập nhật nội dung thật trên trang.
2. Cập nhật description và validThrough trong JSON-LD.
3. Kiểm tra lại structured data.
4. Gửi URL_UPDATED.
5. Tra cứu metadata và theo dõi URL Inspection.

### Khi vị trí được tuyển đủ

Giả sử vị trí đóng trước ngày validThrough. Đội ngũ cần cập nhật trạng thái ngay:

- Không tiếp tục thể hiện vị trí đang mở.
- Cập nhật validThrough về thời điểm đã hết hiệu lực hoặc gỡ JobPosting markup theo phương án nội dung.
- Nếu trang được giữ lại làm tài liệu lưu trữ nhưng cần rời chỉ mục, thêm noindex và bảo đảm crawler đọc được.
- Nếu xóa trang, trả 404 hoặc 410.
- Khi đáp ứng điều kiện loại bỏ của API, gửi URL_DELETED.
- Kiểm tra metadata và theo dõi trạng thái URL.

Đây là ví dụ vận hành; chính sách và dữ liệu thực tế phải theo từng tin tuyển dụng.

## 14. Ví dụ thực hành B: thông báo cho livestream

Một website tổ chức livestream công khai giới thiệu sản phẩm. Trang xem video có VideoObject và BroadcastEvent.

### Trước khi live

- Trang xem đã được xuất bản.
- VideoObject có name, thumbnailUrl và uploadDate.
- BroadcastEvent có isLiveBroadcast true, startDate và endDate dự kiến.
- URL không bị robots hoặc noindex chặn.
- Trang có thể truy cập và xem video.

### Khi chương trình bắt đầu

Hệ thống phát video gửi sự kiện livestream_started. Ứng dụng gửi URL_UPDATED cho URL xem livestream.

### Khi chương trình kết thúc

Hệ thống cập nhật endDate thực tế và trạng thái chương trình. Sau khi markup mới được triển khai, gửi URL_UPDATED lần nữa.

### Sau sự kiện

Nếu trang vẫn chứa bản phát lại, giữ URL và cập nhật nội dung video phù hợp. Nếu trang bị gỡ, xử lý status 404/410 hoặc noindex theo mục tiêu, sau đó gửi URL_DELETED khi đáp ứng điều kiện.

Không gửi URL_DELETED chỉ vì luồng video trực tiếp đã dừng nếu trang xem vẫn còn nội dung hữu ích.

## 15. Ví dụ phân loại: trang sản phẩm thông thường

Một website thương mại điện tử có trang:

~~~text
https://shop.example.com/may-loc-nuoc/model-a
~~~

Trang có Product structured data, giá, tình trạng hàng, hình ảnh và đánh giá. Đây là trang sản phẩm thông thường.

### Vì sao không gửi Indexing API?

- Product không phải JobPosting.
- Trang không phải livestream có BroadcastEvent lồng trong VideoObject.
- API không được Google hỗ trợ cho loại trang này.
- Gửi URL_UPDATED không biến trang thành URL đủ điều kiện.

### Cách xử lý phù hợp

1. Đảm bảo trang sản phẩm trả mã 200 và nội dung chính có thể crawl.
2. Dùng canonical phù hợp cho biến thể sản phẩm.
3. Đưa URL chuẩn vào sitemap.
4. Cập nhật lastmod khi nội dung quan trọng thực sự thay đổi.
5. Duy trì liên kết từ danh mục, bộ sưu tập và nội dung liên quan.
6. Dùng Rich Results Test để kiểm tra Product markup.
7. Dùng URL Inspection khi cần yêu cầu Google xem xét URL.

Không tạo JobPosting hoặc BroadcastEvent giả trên trang sản phẩm để sử dụng Indexing API.

## 16. Checklist vận hành an toàn

### Trước khi gửi

- [ ] URL thuộc JobPosting hoặc BroadcastEvent trong VideoObject.
- [ ] Nội dung thật trên trang khớp dữ liệu có cấu trúc.
- [ ] URL công khai và có thể truy cập.
- [ ] Trang không bị robots.txt, noindex hoặc đăng nhập chặn ngoài ý muốn.
- [ ] Google Cloud project đã bật Indexing API.
- [ ] Service account đã được thêm làm owner của Search Console property phù hợp.
- [ ] OAuth scope là https://www.googleapis.com/auth/indexing.
- [ ] Secret được lưu an toàn và không ghi vào log.
- [ ] Chọn đúng URL_UPDATED hoặc URL_DELETED.

### Sau khi gửi

- [ ] API trả HTTP 200.
- [ ] Response metadata được lưu.
- [ ] getMetadata phản ánh notification mong đợi khi tra cứu.
- [ ] URL Inspection được kiểm tra cho URL quan trọng.
- [ ] Page indexing hoặc báo cáo rich result được theo dõi.
- [ ] Lỗi 4xx, 403, 429 và 5xx được phân loại.
- [ ] Retry có giới hạn và không vượt quota.
- [ ] Không gửi trang sản phẩm hoặc URL không đủ điều kiện.

## 17. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Dùng API cho mọi URL trong sitemap | Sử dụng sai phạm vi và có thể vi phạm chính sách | Chỉ gửi JobPosting hoặc livestream BroadcastEvent trong VideoObject |
| Gửi trang sản phẩm có Product markup | Nhầm Product với loại nội dung API hỗ trợ | Dùng sitemap và Search Console cho trang sản phẩm |
| Nghĩ HTTP 200 nghĩa là URL đã index | Đánh giá sai kết quả | Hiểu 200 là notification được nhận; kiểm tra index riêng |
| Gửi URL_UPDATED trước khi cập nhật trang | Google có thể crawl phiên bản cũ | Triển khai nội dung và structured data trước rồi mới gửi |
| Gửi URL_DELETED khi trang vẫn trả 200 và không noindex | Không đáp ứng điều kiện loại bỏ | Xử lý trang bằng 404/410 hoặc noindex trước |
| Không cập nhật validThrough cho job hết hạn | Tin cũ có thể tiếp tục được xem như còn tuyển | Cập nhật hạn, gỡ markup hoặc gỡ trang đúng quy trình |
| Xóa trang livestream ngay khi kết thúc | Mất nội dung phát lại vẫn có giá trị | Cập nhật endDate và gửi URL_UPDATED nếu giữ trang |
| Dùng API key thay OAuth service account | Request thiếu cơ chế xác thực được yêu cầu | Dùng OAuth token với scope Indexing |
| Service account chưa là owner trong Search Console | API có thể trả 403 | Cấp delegated owner cho property đúng |
| Gửi batch để né quota | Quota vẫn tính theo từng URL | Quản lý queue và quota đúng quy định |
| Lưu private key trong Git hoặc log | Rò rỉ thông tin xác thực | Dùng secret manager, giới hạn quyền và rotate key |
| Retry mọi lỗi liên tục | Tăng lỗi, lãng phí quota và có thể bị hạn chế | Phân loại lỗi và dùng backoff có giới hạn |

## 18. Bài tập tự kiểm tra

Một website có bốn URL:

**URL A:** tin tuyển dụng Chuyên viên SEO, có JobPosting hợp lệ, vừa được xuất bản và đang nhận hồ sơ.

**URL B:** trang sản phẩm máy lọc nước, có Product structured data, vừa thay đổi giá và tồn kho.

**URL C:** trang livestream công khai, có VideoObject với BroadcastEvent, vừa bắt đầu phát.

**URL D:** tin tuyển dụng đã tuyển đủ người. Trang hiện vẫn trả 200, JobPosting markup còn tồn tại và validThrough là tuần trước.

Hãy tự trả lời:

1. URL nào được gửi qua Indexing API? Vì sao?
2. Loại notification nào phù hợp với URL A và URL C?
3. URL B nên được cập nhật bằng cơ chế nào?
4. Cần xử lý gì trên URL D trước khi gửi thông báo xóa?
5. HTTP 200 từ API chứng minh điều gì và không chứng minh điều gì?
6. getMetadata có thể xác nhận URL đã index hay chưa không?

**Gợi ý đối chiếu:** URL A và C thuộc hai nhóm nội dung được hỗ trợ, nên có thể gửi URL_UPDATED sau khi xác minh trang và markup. URL B không thuộc phạm vi API dù có Product structured data; cập nhật sitemap, lastmod khi phù hợp, liên kết nội bộ và dùng URL Inspection. URL D phải được đánh dấu hết hạn đúng cách: giữ validThrough ở quá khứ hoặc gỡ JobPosting markup; nếu muốn URL rời chỉ mục, đáp ứng điều kiện 404/410 hoặc noindex trước khi gửi URL_DELETED. HTTP 200 chứng minh API nhận thông báo, không chứng minh crawl, index hay hiển thị. getMetadata chỉ cho biết thời điểm Google nhận notification, không phải trạng thái index.

## 19. Ghi nhớ

- Google Indexing API chỉ hỗ trợ JobPosting và livestream có BroadcastEvent lồng trong VideoObject.
- Trang sản phẩm thông thường không thuộc phạm vi API, kể cả có Product structured data.
- Nội dung và structured data phải được xuất bản trước khi gửi thông báo.
- URL_UPDATED dùng khi trang đủ điều kiện được thêm hoặc cập nhật.
- URL_DELETED dùng khi trang được gỡ và đáp ứng điều kiện xóa URL của Google.
- Service account cần project đã bật API, quyền owner trên Search Console property và OAuth scope Indexing.
- getMetadata xác nhận lịch sử thông báo, không xác nhận trạng thái index.
- Batch tối đa 100 request nhưng quota vẫn tính theo từng URL.
- Quản lý quota, secret, retry và log như một workflow production.
- Đo kết quả bằng Search Console và URL Inspection, không chỉ bằng HTTP 200 từ API.

## Tài liệu tham khảo

Các tài liệu dưới đây là hướng dẫn chính thức của Google Search Central và Google Cloud. Hạn mức và giao diện có thể thay đổi; kiểm tra tài liệu hiện hành trước khi triển khai:

1. [Google Search Central: Indexing API Quickstart](https://developers.google.com/search/apis/indexing-api/v3/quickstart) — phạm vi hỗ trợ và các bước tổng quan.
2. [Google Search Central: Prerequisites for the Indexing API](https://developers.google.com/search/apis/indexing-api/v3/prereqs) — tạo project, service account, cấp quyền Search Console và OAuth token.
3. [Google Search Central: Using the Indexing API](https://developers.google.com/search/apis/indexing-api/v3/using-api) — URL_UPDATED, URL_DELETED, getMetadata và batch requests.
4. [Google Search Central: Indexing API Quota and Pricing](https://developers.google.com/search/apis/indexing-api/v3/quota-pricing) — quota mặc định, chu kỳ reset và chi phí.
5. [Google Search Central: Job Posting Structured Data](https://developers.google.com/search/docs/appearance/structured-data/job-posting) — điều kiện JobPosting, validThrough và xử lý tin tuyển dụng hết hạn.
6. [Google Search Central: Video Structured Data](https://developers.google.com/search/docs/appearance/structured-data/video) — VideoObject, BroadcastEvent và thời điểm gửi thông báo cho livestream.
7. [Google Search Central: Build and Submit a Sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap) — cách dùng sitemap cho phạm vi URL toàn website.
8. [Google Search Central: URL Inspection Tool](https://support.google.com/webmasters/answer/9012289) — kiểm tra cách Google nhìn nhận URL và trạng thái lập chỉ mục.
