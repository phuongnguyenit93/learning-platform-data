# Thiết lập cảnh báo lỗi máy chủ, robots, noindex và redirect

Trong SEO Fundamentals, giám sát tìm kiếm cần phát hiện sớm những thay đổi kỹ thuật có thể khiến Google không truy cập được website, không đọc được nội dung hoặc xử lý sai URL. Bốn nhóm cần theo dõi thường xuyên là lỗi máy chủ, thay đổi `robots.txt`, chỉ thị `noindex` và chuyển hướng URL. Một quy tắc sai ở cấp template hoặc host có thể ảnh hưởng hàng nghìn trang trong thời gian ngắn, trong khi báo cáo tìm kiếm thường có độ trễ trước khi thể hiện hậu quả.

Thiết lập cảnh báo hiệu quả không chỉ là gửi thông báo khi một URL trả về 5xx. Cần xác định URL nào quan trọng, trạng thái nào là hợp lệ với từng loại trang, tín hiệu nào đủ tin cậy, ngưỡng nào cần cảnh báo và ai sẽ xử lý. Cảnh báo nên giúp đội ngũ phân biệt sự cố diện rộng với lỗi đơn lẻ, lỗi tạm thời với lỗi kéo dài, và thay đổi có chủ đích với thay đổi ngoài ý muốn.

## 1. Mục tiêu và phạm vi của hệ thống cảnh báo

Hệ thống cảnh báo SEO kỹ thuật cần phát hiện ít nhất bốn loại rủi ro:

- **Khả năng truy cập máy chủ:** website hoặc một phần host trả lỗi 5xx, timeout, DNS/TLS failure hoặc phản hồi bất thường.
- **Khả năng thu thập dữ liệu:** `robots.txt`, WAF, firewall hoặc cấu hình truy cập ngăn crawler hợp lệ đọc URL cần thiết.
- **Khả năng lập chỉ mục:** trang cần xuất hiện trong tìm kiếm bị gắn `noindex`, bị canonical sai hoặc bị loại khỏi phạm vi theo dõi ngoài ý muốn.
- **Tính toàn vẹn của URL:** redirect loop, redirect chain dài, đích 404/5xx, chuyển hướng sai thị trường hoặc thay đổi hàng loạt ngoài kế hoạch.

Không phải mọi phản hồi 4xx, mọi `noindex` hay mọi redirect đều là lỗi. Trang đăng nhập, trang tìm kiếm nội bộ, URL lọc không có giá trị độc lập hoặc trang đã ngừng cung cấp có thể được loại khỏi chỉ mục một cách có chủ đích. Hệ thống phải biết trạng thái mong đợi của từng nhóm URL để không tạo cảnh báo giả.

### Xác định đối tượng cần bảo vệ

Trước khi viết quy tắc, lập danh sách hoặc quy tắc nhận diện:

- Domain chính và các subdomain phục vụ nội dung SEO.
- Host theo thị trường/ngôn ngữ, ví dụ `vi.example.com` hoặc `/vi-vn/`.
- Nhóm trang quan trọng: trang chủ, danh mục, sản phẩm, dịch vụ, địa phương, bài viết và trang hỗ trợ.
- Template hoặc hệ thống tạo URL: CMS, PIM, landing page builder, API, CDN và nền tảng redirect.
- URL cần lập chỉ mục, URL không cần lập chỉ mục và URL được phép chuyển hướng.
- Những thời điểm deploy, migration, bảo trì hoặc chiến dịch có thể làm thay đổi trạng thái dự kiến.

Ưu tiên cảnh báo theo giá trị và mức độ phụ thuộc của website vào tìm kiếm tự nhiên. Một lỗi trên trang sản phẩm chủ lực có thể cần xử lý nhanh hơn lỗi ở một trang lưu trữ cũ. Tuy nhiên, một quy tắc `noindex` hoặc `Disallow` sai ở cấp host có thể ảnh hưởng toàn bộ website và cần được xem là rủi ro nghiêm trọng.

## 2. Thiết kế kiến trúc giám sát nhiều lớp

Không có một nguồn dữ liệu duy nhất đủ để phát hiện mọi sự cố. Nên kết hợp kiểm tra chủ động, log máy chủ, crawler và dữ liệu từ công cụ tìm kiếm.

| Lớp giám sát | Nguồn dữ liệu | Phát hiện phù hợp |
|---|---|---|
| Uptime và HTTP probe | Công cụ kiểm tra định kỳ từ bên ngoài | Website không truy cập được, timeout, mã HTTP bất thường, lỗi DNS/TLS |
| Synthetic URL checks | Danh sách URL quan trọng được kiểm tra theo lịch | Trang chủ, danh mục, sản phẩm hoặc trang dịch vụ trả lỗi, redirect sai hoặc có chỉ thị ngoài dự kiến |
| Server/CDN logs | Log request, response code, latency, host và user-agent | Tỷ lệ 5xx/429 tăng, Googlebot gặp lỗi, redirect bất thường, truy cập robots.txt |
| Robots monitor | Snapshot và so sánh nội dung `robots.txt` | Quy tắc mới chặn thư mục hoặc toàn host, tệp không truy cập được hoặc cú pháp thay đổi |
| HTML/header monitor | Crawl URL mẫu hoặc toàn bộ template | `meta robots`, `X-Robots-Tag`, canonical và nội dung render thay đổi |
| Redirect monitor | Kiểm tra URL nguồn và chuỗi đích | Loop, chain, đích không phù hợp, redirect sang host hoặc thị trường sai |
| Google Search Console | Crawl stats, Page indexing, URL Inspection, Manual Actions | Tín hiệu Google báo cáo về crawl, index và xử lý URL |
| Change/deploy log | Release, CMS publish, cấu hình CDN và ticket | Đối chiếu sự cố với thời điểm thay đổi và phạm vi triển khai |

### Kiểm tra chủ động và giám sát thụ động

**Kiểm tra chủ động (synthetic monitoring)** gửi request đến URL theo lịch từ một hoặc nhiều vị trí. Cách này giúp phát hiện sự cố ngay cả khi chưa có người dùng hoặc Googlebot truy cập. Nên dùng một nhóm URL đại diện cho template và thị trường, không chỉ kiểm tra trang chủ.

**Giám sát thụ động (log/real-user monitoring)** quan sát request thực tế từ người dùng, bot và hệ thống. Log cho biết lỗi đã xảy ra với request nào, tại thời điểm nào và trên phạm vi nào. Dữ liệu thực tế giúp xác định sự cố có ảnh hưởng đến Googlebot hoặc người dùng hay chỉ xuất hiện trong môi trường kiểm tra.

Hai phương pháp bổ trợ nhau. Probe có thể phát hiện trang bị lỗi dù không có traffic; log giúp tìm nguyên nhân và mức độ ảnh hưởng. Một lần probe thành công không chứng minh website không có lỗi ngẫu nhiên, còn log không đầy đủ có thể bỏ sót request bị chặn trước khi đến origin.

## 3. Thiết lập giám sát lỗi máy chủ

### Những trạng thái cần theo dõi

| Trạng thái | Ý nghĩa thường gặp | Cách đánh giá SEO |
|---|---|---|
| 200 | Request thành công | Vẫn cần kiểm tra nội dung, canonical, robots và render; 200 không bảo đảm trang được lập chỉ mục |
| 301/308 | Chuyển hướng vĩnh viễn | Kiểm tra đích cuối, mapping và việc liên kết nội bộ đã cập nhật chưa |
| 302/307 | Chuyển hướng tạm thời | Kiểm tra tính tạm thời và đích; không để quy tắc tạm thời tồn tại vô thời hạn ngoài ý muốn |
| 404 | Không tìm thấy URL | Có thể hợp lệ với nội dung đã xóa; cảnh báo khi URL quan trọng hoặc có liên kết nội bộ vẫn trỏ đến |
| 410 | Tài nguyên đã bị loại bỏ | Có thể là trạng thái chủ đích khi nội dung không còn tồn tại |
| 401/403 | Không được xác thực hoặc bị từ chối | Kiểm tra quyền truy cập, WAF, firewall và bot hợp lệ có bị chặn không |
| 429 | Quá nhiều request hoặc bị rate limit | Kiểm tra giới hạn tốc độ, tải crawler và cấu hình chống lạm dụng |
| 5xx | Máy chủ hoặc gateway gặp lỗi | Cần phát hiện tỷ lệ, thời lượng, phạm vi host/URL và bot/người dùng bị ảnh hưởng |
| Timeout/DNS/TLS failure | Không thể hoàn tất kết nối | Kiểm tra DNS, chứng chỉ, mạng, CDN, origin và thời gian xảy ra |

Không nên cảnh báo mọi 404 như một sự cố nghiêm trọng. Hãy cảnh báo khi URL thuộc tập cần hoạt động, đang được liên kết nội bộ, có giá trị tìm kiếm hoặc nằm trong sitemap nhưng trả 404 ngoài dự kiến. Tương tự, một số 5xx đơn lẻ có thể là lỗi thoáng qua; tỷ lệ lỗi tăng kéo dài hoặc ảnh hưởng nhóm URL quan trọng mới cần nâng mức độ.

### Theo dõi tỷ lệ lỗi thay vì chỉ đếm số lỗi

Số lượng 5xx tuyệt đối dễ gây hiểu nhầm nếu traffic thay đổi. Nên theo dõi cả tỷ lệ:

\[
\text{5xx rate} = \frac{\text{Số request trả về 5xx}}{\text{Tổng request hợp lệ trong cùng phạm vi}} \times 100\%
\]

Tính theo các chiều phù hợp:

- Tổng website hoặc từng host.
- URL quan trọng và nhóm template.
- Request của người dùng và request của crawler đã xác minh.
- Theo phút/5 phút/giờ để phát hiện spike và xu hướng kéo dài.
- Theo CDN edge và origin nếu hệ thống có cả hai lớp.

Một website có thể có tỷ lệ 5xx toàn site thấp nhưng toàn bộ trang sản phẩm đang lỗi. Vì vậy, thêm quy tắc theo nhóm URL quan trọng và không chỉ dựa vào tỷ lệ tổng.

### Ngưỡng cảnh báo ban đầu

Ngưỡng cần được hiệu chỉnh theo baseline của website. Bảng dưới đây chỉ là ví dụ khởi điểm, không phải tiêu chuẩn của Google:

| Mức | Ví dụ điều kiện | Hành động |
|---|---|---|
| P1 — Khẩn cấp | Host chính không truy cập được từ nhiều probe; hoặc 5xx tăng mạnh trên nhóm URL doanh thu trong nhiều lần kiểm tra liên tiếp | Gọi người trực vận hành và engineering ngay; mở incident |
| P2 — Cao | Tỷ lệ 5xx hoặc 429 cao hơn baseline trong một khoảng thời gian; một template quan trọng lỗi lặp lại | Tạo cảnh báo cho owner, xác định nguyên nhân trong thời gian xử lý đã thống nhất |
| P3 — Theo dõi | Một vài URL không quan trọng lỗi đơn lẻ hoặc lỗi chỉ xuất hiện một lần | Ghi nhận, thử lại và đưa vào báo cáo nếu tái diễn |

Ví dụ ngưỡng kỹ thuật nội bộ có thể là tỷ lệ 5xx trên nhóm URL quan trọng vượt 2% trong 10 phút, hoặc ba probe liên tiếp không truy cập được host chính. Các con số này cần dựa trên baseline, quy mô traffic, SLA và khả năng chịu lỗi; không áp dụng máy móc cho mọi website.

### Phân biệt lỗi origin, CDN và lỗi ứng dụng

Khi phát hiện lỗi, xác định request bị lỗi ở lớp nào:

- DNS không phân giải hoặc trỏ sai địa chỉ.
- TLS/chứng chỉ hết hạn hoặc cấu hình sai.
- CDN/WAF từ chối request hoặc trả lỗi gateway.
- Origin server quá tải, timeout hoặc không phản hồi.
- Ứng dụng/CMS/API phát sinh exception.
- Database hoặc dịch vụ phụ thuộc không sẵn sàng.

So sánh status và latency ở edge với origin, kiểm tra log theo request ID và timestamp. Nếu CDN trả 200 với trang lỗi được cache, chỉ nhìn mã HTTP có thể bỏ sót soft error. Nếu ứng dụng trả 200 nhưng nội dung chính rỗng, cần kiểm tra nội dung render hoặc dấu hiệu soft 404.

## 4. Thiết lập cảnh báo cho robots.txt

### Những gì cần theo dõi

Robots.txt là tệp hướng dẫn crawler những đường dẫn nào được phép hoặc không được phép truy cập. Nó không phải cơ chế bảo mật và không bảo đảm URL bị chặn sẽ biến mất khỏi chỉ mục.

Theo dõi các yếu tố:

- URL robots.txt của từng host có thể truy cập được không.
- Mã HTTP, thời gian phản hồi và nội dung tệp.
- Quy tắc `User-agent`, `Disallow`, `Allow` và các nhóm áp dụng.
- Các thư mục quan trọng có bị chặn ngoài dự kiến không.
- Có thay đổi đột ngột so với phiên bản đã duyệt không.
- Sitemap directive có còn trỏ đến sitemap hợp lệ không.
- Có khác biệt giữa robots.txt ở production và môi trường staging không.

Với website đa host, cần kiểm tra robots.txt của từng host riêng. Quy tắc trên `www.example.com` không tự động đại diện cho `shop.example.com` hoặc host theo quốc gia.

### Phát hiện thay đổi nguy hiểm

Các thay đổi cần được cảnh báo ngay nếu không nằm trong kế hoạch:

```text
User-agent: *
Disallow: /
```

Quy tắc này chặn crawler áp dụng nhóm khỏi toàn bộ đường dẫn trên host. Nó có thể phù hợp ở môi trường staging, nhưng nếu xuất hiện trên production sẽ gây rủi ro nghiêm trọng cho khả năng crawl.

Những thay đổi khác cần kiểm tra:

- `Disallow` mới bao phủ thư mục sản phẩm, dịch vụ hoặc nội dung chính.
- Quy tắc `Allow` bị xóa khiến một phần tài nguyên cần thiết không thể truy cập.
- Robots.txt trả về 5xx hoặc timeout.
- Robots.txt bị trả HTML trang lỗi thay vì nội dung text hợp lệ.
- Tệp bị thay bằng phiên bản staging hoặc phiên bản cũ.
- Sitemap directive bị xóa hoặc trỏ đến URL sai.

Không cảnh báo mọi thay đổi nội dung robots.txt như sự cố. Có thể dùng snapshot/diff và danh sách quy tắc được phê duyệt để phân biệt thay đổi hợp lệ với thay đổi ngoài kế hoạch.

### Kiểm tra tác động của robots.txt

Khi một quy tắc thay đổi:

1. Lưu bản cũ và bản mới cùng timestamp.
2. Xác định host và user-agent chịu ảnh hưởng.
3. Đối chiếu từng pattern với danh sách URL quan trọng.
4. Kiểm tra bằng công cụ kiểm tra robots phù hợp hoặc kiểm tra thủ công các URL mẫu.
5. Xác minh môi trường production đang phục vụ đúng nội dung tệp.
6. Nếu đã chặn nhầm, khôi phục quy tắc đã duyệt và kiểm tra lại.
7. Theo dõi Crawl stats và log sau khi Googlebot có cơ hội đọc lại robots.txt.

Robots.txt có thể ảnh hưởng đến việc Google tải tài nguyên như CSS và JavaScript. Tuy nhiên, không cần mở mọi tài nguyên; chỉ điều chỉnh khi tài nguyên bị chặn thực sự cần thiết để hiểu nội dung hoặc render trang.

### Lưu ý về lỗi robots.txt

Hành vi của crawler khi robots.txt không truy cập được phụ thuộc loại phản hồi và quy tắc của từng công cụ tìm kiếm. Với Google, lỗi máy chủ hoặc lỗi mạng khi tải robots.txt có thể khiến hoạt động crawl bị hạn chế; phản hồi 4xx có cách xử lý khác và có ngoại lệ như 429. Không nên suy diễn một quy tắc chung cho mọi status code.

Vì robots.txt có vai trò ở cấp host, hãy coi lỗi tải tệp là tín hiệu cần kiểm tra nhanh. Đối chiếu phản hồi thực tế, Crawl stats, log và tài liệu chính thức hiện hành của công cụ tìm kiếm trước khi kết luận tác động chính xác.

## 5. Cảnh báo noindex ngoài ý muốn

### Những nguồn có thể tạo chỉ thị noindex

Chỉ thị loại URL khỏi chỉ mục có thể xuất hiện ở nhiều lớp:

- Thẻ meta trong HTML: `<meta name="robots" content="noindex">`.
- Thẻ meta dành cho bot cụ thể, chẳng hạn `googlebot`.
- HTTP response header: `X-Robots-Tag: noindex`.
- Cấu hình CMS hoặc plugin SEO.
- Template hoặc component dùng chung.
- Cấu hình môi trường staging bị đưa nhầm lên production.
- JavaScript hoặc middleware thay đổi nội dung/header sau một thao tác deploy.

Crawler phải truy cập được URL để đọc chỉ thị `noindex` trong HTML hoặc header. Nếu robots.txt chặn URL, bot có thể không đọc được `noindex`; URL vẫn có khả năng được biết đến qua liên kết bên ngoài hoặc nguồn khác.

### Xây dựng danh sách URL cần index và không cần index

Để tránh cảnh báo giả, phân loại URL theo trạng thái mong đợi:

| Nhóm URL | Trạng thái thường mong đợi | Điều cần cảnh báo |
|---|---|---|
| Trang chủ, danh mục, sản phẩm/dịch vụ đang hoạt động | Có thể crawl và được phép lập chỉ mục nếu nội dung đủ điều kiện | `noindex`, robots block hoặc canonical sai ngoài dự kiến |
| Bài viết/hướng dẫn có giá trị | Có thể crawl và được phép lập chỉ mục | `noindex` mới xuất hiện, nội dung chính bị thiếu hoặc URL chuyển hướng ngoài ý muốn |
| Trang tìm kiếm nội bộ, giỏ hàng, tài khoản | Thường không cần lập chỉ mục | Chỉ cảnh báo nếu thay đổi làm lộ dữ liệu hoặc tạo URL crawl vô hạn |
| Trang lọc/tham số | Tùy chiến lược; có trang cần index, có trang không | Thay đổi noindex/canonical/robots trái với quy tắc đã duyệt |
| Staging, preview, bản nháp | Thường không được lập chỉ mục và cần kiểm soát truy cập | Bị mở công khai hoặc bị index ngoài ý muốn |
| Trang đã xóa hoặc thay thế | Có thể 404/410 hoặc redirect đến nội dung tương đương | Trạng thái không nhất quán với mapping và mục tiêu nội dung |

Không đặt mục tiêu xóa hết `noindex`. Chỉ thị này cần thiết với nhiều loại trang. Mục tiêu là phát hiện `noindex` xuất hiện trên URL lẽ ra cần được lập chỉ mục, hoặc thiếu `noindex` trên URL cần được loại trừ.

### Phát hiện thay đổi meta robots và X-Robots-Tag

Đối với URL mẫu và crawl định kỳ, lưu:

- Meta robots trong HTML thô và HTML render.
- Header `X-Robots-Tag` trong response.
- Canonical được khai báo.
- Mã HTTP và trạng thái redirect.
- Template, locale, CMS record và thời điểm deploy.

So sánh với trạng thái mong đợi. Ví dụ, template sản phẩm đang hoạt động được phép index nhưng đột ngột trả `X-Robots-Tag: noindex` thì cần cảnh báo. Nếu trang tìm kiếm nội bộ vốn có `noindex` và không thay đổi, không cần gửi cảnh báo mỗi lần crawl.

### Phân biệt noindex với canonical

`noindex` yêu cầu công cụ tìm kiếm không lập chỉ mục trang; canonical gợi ý URL đại diện cho các trang trùng lặp hoặc tương tự. Hai cơ chế có mục đích khác nhau và không thay thế nhau.

Không tự động bỏ `noindex` chỉ vì canonical trỏ về chính URL. Cần xác định trang có nên xuất hiện trong tìm kiếm không. Nếu URL cần index nhưng canonical trỏ sang trang khác không tương đương, đó là một vấn đề riêng. Cảnh báo nên mô tả chính xác chỉ thị sai, không gộp mọi vấn đề thành “indexing error”.

## 6. Thiết lập cảnh báo redirect

### Những loại redirect cần kiểm tra

| Loại | Mã phổ biến | Ý nghĩa | Cảnh báo khi |
|---|---|---|---|
| Chuyển hướng vĩnh viễn | 301, 308 | URL đã được thay thế lâu dài | Đích sai, mất mapping, loop hoặc nhiều URL quan trọng cùng chuyển về một trang không liên quan |
| Chuyển hướng tạm thời | 302, 307 | Thay đổi tạm thời | Tồn tại quá lâu ngoài kế hoạch, đích lỗi hoặc dùng nhầm cho migration vĩnh viễn |
| Meta refresh/JavaScript redirect | Không nhất thiết là 3xx HTTP | Trình duyệt chuyển hướng sau khi nhận nội dung | Dùng thay server redirect cho URL SEO quan trọng hoặc tạo hành vi khác nhau khó kiểm soát |
| Redirect chain | Nhiều bước 3xx liên tiếp | URL đi qua nhiều đích trước URL cuối | Chuỗi dài, phát sinh vòng lặp hoặc làm chậm truy cập |
| Redirect loop | Các URL chuyển hướng qua lại | Không có đích cuối | Người dùng và crawler không thể tải nội dung |

Redirect là hành vi bình thường trong migration, chuẩn hóa host, thay đổi slug hoặc xử lý URL cũ. Không nên cảnh báo mọi mã 3xx như lỗi. Cần kiểm tra đích cuối, loại chuyển hướng, số bước và tính tương đương của nội dung.

### Kiểm tra chuỗi và vòng lặp

Một phép kiểm tra redirect nên ghi lại:

- URL nguồn.
- Từng status code và URL `Location`.
- Số bước chuyển hướng.
- URL cuối cùng và status code của đích.
- Thời gian hoàn tất toàn chuỗi.
- Có khác biệt theo user-agent, cookie, quốc gia hoặc thiết bị không.

Ví dụ:

```text
Tốt:
/old-service/  --301-->  /services/seo/  --200

Cần kiểm tra:
/old-service/  --302-->  /temporary/  --301-->  /services/seo/  --200

Lỗi:
/a/  --301-->  /b/  --301-->  /a/  --301-->  ...
```

Không có một giới hạn số bước chính thức áp dụng cho mọi hệ thống, nhưng với URL quan trọng nên chuyển trực tiếp đến đích cuối để giảm độ trễ và tránh lỗi. Nếu một URL nguồn có nhiều bước do lịch sử migration, cập nhật mapping và liên kết nội bộ để trỏ thẳng đến URL chuẩn.

### Kiểm tra đích redirect

Cảnh báo khi:

- URL đích trả 404, 410 hoặc 5xx ngoài dự kiến.
- Nhiều URL không liên quan bị chuyển về trang chủ.
- Trang sản phẩm cũ chuyển sang danh mục chung dù có sản phẩm thay thế tương đương cụ thể.
- URL thị trường/ngôn ngữ bị chuyển sang phiên bản sai.
- Redirect làm mất query parameter cần thiết cho chức năng hoặc đo lường.
- Redirect phụ thuộc IP/cookie và ngăn người dùng hoặc crawler truy cập phiên bản mong muốn.

Không giữ query parameter không cần thiết chỉ vì URL cũ có chúng. Xác định tham số nào có ý nghĩa nghiệp vụ, tham số nào chỉ dùng tracking và cách xử lý nhất quán.

### Phân biệt redirect với canonical

Redirect đưa request từ URL nguồn sang URL đích; canonical là chỉ dẫn trong HTML/header về URL đại diện. Một trang canonical sang URL khác vẫn có thể trả 200. Không dùng cảnh báo redirect để mô tả một vấn đề canonical, và không tự động thay canonical bằng redirect nếu trang nguồn vẫn cần tồn tại cho người dùng.

## 7. Xác định ngưỡng và mức độ cảnh báo

Ngưỡng cần dựa trên baseline và mức ảnh hưởng của URL. Có thể dùng các mức sau:

| Mức | Tình huống minh họa | Người nhận |
|---|---|---|
| P1 — Critical | Host chính down; robots.txt production chặn toàn site; template chính phát `noindex`; redirect loop diện rộng; 5xx tăng mạnh trên nhóm URL doanh thu | Người trực kỹ thuật, SEO lead, owner sản phẩm và người quản lý incident |
| P2 — High | Một thư mục quan trọng bị chặn; một nhóm URL chính bị `noindex`; redirect đích lỗi trên template; tỷ lệ 5xx tăng kéo dài | SEO owner và nhóm kỹ thuật phụ trách hệ thống |
| P3 — Medium | Một số URL có trạng thái không khớp; redirect chain mới ở nhóm nhỏ; robots diff chưa rõ tác động | Owner nội dung/kỹ thuật, theo dõi trong giờ làm việc |
| P4 — Low/Info | Thay đổi đã duyệt, URL cũ đã loại bỏ đúng kế hoạch hoặc lỗi đơn lẻ đã tự phục hồi | Ghi log, không cần thông báo khẩn |

### Kết hợp tỷ lệ, số lượng và thời gian

Một quy tắc tốt thường có ba thành phần:

1. **Mức độ:** loại lỗi nào xảy ra, ví dụ 5xx, noindex hoặc redirect loop.
2. **Phạm vi:** bao nhiêu URL/host/template bị ảnh hưởng và có thuộc nhóm quan trọng không.
3. **Thời gian:** lỗi tồn tại bao lâu hoặc xuất hiện bao nhiêu lần liên tiếp.

Ví dụ điều kiện cảnh báo nội bộ:

- P1: bất kỳ trang chủ production nào không truy cập được từ ít nhất hai probe độc lập trong ba lần kiểm tra liên tiếp.
- P1: robots.txt production chứa `Disallow: /` không có change record được duyệt.
- P1: hơn 20% URL trong template sản phẩm quan trọng trả `noindex` ngoài dự kiến sau một deploy.
- P2: tỷ lệ 5xx của nhóm danh mục vượt baseline đã thiết lập trong 10 phút.
- P2: hơn 5% URL trong một sitemap quan trọng chuyển đến đích 4xx.
- P3: một URL quan trọng có redirect chain mới hoặc trạng thái canonical/noindex không khớp.

Các con số trên chỉ là ví dụ để thiết kế quy tắc. Cần hiệu chỉnh theo traffic, số URL, độ nhạy của hệ thống, lịch sử lỗi và SLA nội bộ. Không dùng tỷ lệ phần trăm mà bỏ qua số lượng tuyệt đối: 20% của 5 URL và 20% của 500.000 URL có ý nghĩa vận hành khác nhau.

### Dùng baseline động khi phù hợp

Với hệ thống có traffic biến động theo giờ/ngày, có thể so sánh tỷ lệ lỗi với baseline theo cùng khung giờ hoặc ngày trong tuần. Ví dụ, lưu lượng bot tăng trong một đợt cập nhật nội dung có thể làm số request tăng nhưng không phải sự cố. Tỷ lệ 5xx, response time và số URL quan trọng lỗi sẽ giúp nhận diện tình huống tốt hơn.

Baseline cần cập nhật có kiểm soát. Không để một sự cố kéo dài tự trở thành mức bình thường mới. Ghi nhận giai đoạn bất thường và loại trừ hoặc chú thích khi tính baseline.

## 8. Ví dụ quy tắc cảnh báo và dữ liệu theo dõi

Các mẫu dưới đây minh họa cấu trúc logic. Tên metric, cú pháp truy vấn và cách gửi thông báo cần điều chỉnh theo công cụ monitoring thực tế.

### Mẫu cấu hình theo loại cảnh báo

```yaml
alerts:
  - id: production_host_unavailable
    severity: P1
    scope: primary_production_hosts
    condition:
      probe_failures: 3
      independent_locations: 2
      window_minutes: 5
    notify:
      - on_call_engineering
      - seo_lead
    runbook: /runbooks/host-unavailable

  - id: robots_block_important_paths
    severity: P1
    scope: production_robots_txt
    condition:
      unexpected_rule_change: true
      protected_path_match: true
    notify:
      - seo_lead
      - web_platform
    runbook: /runbooks/robots-change

  - id: unexpected_noindex_on_indexable_template
    severity: P1
    scope: indexable_url_templates
    condition:
      unexpected_noindex_rate_percent: 20
      minimum_urls: 10
      deploy_window_hours: 2
    notify:
      - seo_owner
      - engineering_owner
    runbook: /runbooks/noindex-regression

  - id: important_redirect_destination_error
    severity: P2
    scope: critical_redirect_map
    condition:
      destination_status_in: [404, 410, 500, 502, 503, 504]
      consecutive_checks: 2
    notify:
      - seo_owner
      - web_platform
    runbook: /runbooks/redirect-destination
```

Đây không phải cấu hình có thể nạp trực tiếp vào một nền tảng cụ thể. Cần chuyển logic sang hệ thống đang dùng, kiểm tra cú pháp, xác định nguồn dữ liệu và thử cảnh báo trong môi trường staging trước khi bật production.

### Mẫu truy vấn logic

Ví dụ logic để tính tỷ lệ 5xx theo nhóm URL:

```text
5xx_rate(scope, window) =
  count(requests where status_code >= 500 and status_code < 600
        and request matches scope during window)
  /
  count(requests where request matches scope during window)
```

Ví dụ logic để phát hiện noindex ngoài dự kiến:

```text
unexpected_noindex(url) =
  url.expected_indexable == true
  AND (
    html_meta_robots contains "noindex"
    OR response_x_robots_tag contains "noindex"
  )
```

Ví dụ logic để phát hiện redirect loop:

```text
redirect_problem(url) =
  redirect_chain_has_cycle(url)
  OR final_destination_status not in expected_success_statuses
  OR redirect_destination_not_in_approved_mapping(url)
```

Hệ thống cần chuẩn hóa cách đọc header và directive, vì `X-Robots-Tag` có thể chứa nhiều chỉ thị, user-agent cụ thể hoặc nhiều giá trị. Cần kiểm tra directive áp dụng cho crawler mục tiêu, không chỉ tìm chuỗi `noindex` mà bỏ qua ngữ cảnh.

## 9. Thiết kế luồng thông báo và chống cảnh báo giả

Một cảnh báo tốt cần trả lời ngay: điều gì xảy ra, ở đâu, bắt đầu khi nào, ảnh hưởng bao nhiêu URL, bằng chứng nào và ai cần hành động.

### Nội dung thông báo

Thông báo nên có:

- Tên cảnh báo và severity.
- Host, URL hoặc template bị ảnh hưởng.
- Thời điểm bắt đầu, thời gian kéo dài và múi giờ.
- Tỷ lệ/số lượng request hoặc URL liên quan.
- Trạng thái trước đó và baseline.
- Bằng chứng: HTTP status, response header, robots diff, redirect chain hoặc log mẫu.
- Change ID/deploy gần nhất nếu xác định được.
- Link đến dashboard và runbook.
- Owner và thời hạn phản hồi.

Không gửi một email chỉ ghi “SEO health critical”. Người nhận cần biết họ phải mở URL nào, xem log ở đâu và kiểm tra gì trước.

### Dùng debounce, deduplication và suppression

- **Debounce:** yêu cầu lỗi tồn tại qua một số lần kiểm tra hoặc một khoảng thời gian trước khi gửi cảnh báo, trừ các điều kiện P1 rõ ràng.
- **Deduplication:** gộp nhiều URL cùng lỗi template thành một sự cố, kèm số URL và mẫu đại diện.
- **Suppression có kiểm soát:** tạm ngưng cảnh báo trong cửa sổ bảo trì đã duyệt, nhưng vẫn ghi nhận sự kiện và không che lỗi vượt ngưỡng nghiêm trọng.
- **Recovery notification:** gửi thông báo khi sự cố đã phục hồi và có bằng chứng xác minh.
- **Escalation:** nâng mức hoặc chuyển owner nếu không có người nhận xác nhận trong thời gian quy định.

Không suppression vô thời hạn cho một lỗi tái diễn. Nếu cảnh báo thường xuyên bị bỏ qua, cần điều chỉnh logic, loại URL hoặc ngưỡng thay vì tắt toàn bộ cảnh báo.

### Tránh cảnh báo giả

Các nguyên nhân thường gặp:

- Probe chỉ chạy từ một khu vực bị lỗi mạng cục bộ.
- Crawler bị rate limit do tốc độ crawl quá cao.
- URL được kiểm tra là staging hoặc trang không cần lập chỉ mục.
- Cache chưa cập nhật sau deploy.
- URL có redirect hợp lệ nhưng công cụ chỉ cảnh báo mã 3xx.
- Trang đã bị xóa có chủ đích và trả 404/410 đúng thiết kế.
- Header noindex áp dụng cho bot khác hoặc một môi trường thử nghiệm.
- Robots.txt thay đổi hợp lệ theo change request đã duyệt.

Kết hợp nhiều probe, xác nhận môi trường/host, kiểm tra trạng thái mong đợi và đối chiếu change log trước khi mở incident. Tuy nhiên, với các quy tắc có thể chặn toàn site như `Disallow: /` hoặc `noindex` trên template chính, nên cảnh báo ngay và xác minh song song thay vì chờ quá lâu.

## 10. Quy trình xử lý khi cảnh báo được kích hoạt

### Bước 1: Xác nhận sự cố

Kiểm tra cảnh báo từ một nguồn độc lập nếu có. Mở URL mẫu, kiểm tra mã HTTP, header, nội dung và thời gian phản hồi. Xác định lỗi đang xảy ra ở production hay môi trường khác.

### Bước 2: Xác định phạm vi

Phân nhóm theo host, template, thư mục, locale và URL quan trọng. Xem lỗi chỉ ảnh hưởng một URL, một cohort rollout hay toàn website. Đối chiếu số URL với tập URL cần index hoặc redirect map đã được duyệt.

### Bước 3: Đối chiếu thay đổi gần nhất

Kiểm tra deploy, CMS publish, thay đổi robots, cấu hình CDN/WAF, redirect rules, plugin SEO và thay đổi dữ liệu. Ghi nhận Change ID và người phụ trách. Không rollback mù quáng nếu chưa biết thay đổi nào gây lỗi hoặc có phụ thuộc liên quan.

### Bước 4: Khắc phục nguyên nhân gốc

| Loại sự cố | Hành động ban đầu |
|---|---|
| 5xx/timeout | Kiểm tra origin, CDN, database, API, tải máy chủ và log; khôi phục dịch vụ và xác minh URL quan trọng |
| Robots chặn nhầm | Khôi phục quy tắc production đã duyệt; xác minh host và các pattern URL quan trọng |
| Noindex ngoài ý muốn | Xác định nguồn directive trong CMS/template/header; bỏ chỉ thị sai và kiểm tra HTML/header thực tế |
| Redirect loop/đích lỗi | Sửa mapping, loại vòng lặp, trỏ trực tiếp đến đích phù hợp và cập nhật internal links/sitemap |
| WAF/firewall chặn bot | Xác minh bot hợp lệ và điều chỉnh quy tắc có kiểm soát; không mở quyền truy cập rộng tùy tiện |

### Bước 5: Xác minh sau sửa

- Chạy lại probe từ các vị trí độc lập.
- Crawl lại URL mẫu và nhóm URL cùng template.
- Kiểm tra robots.txt, meta robots và `X-Robots-Tag`.
- Theo dõi redirect chain đến đích cuối.
- Đối chiếu log máy chủ và CDN để xác nhận request nhận phản hồi đúng.
- Dùng URL Inspection hoặc báo cáo Search Console khi cần theo dõi cách Google xử lý sau đó.

### Bước 6: Theo dõi phục hồi và đóng sự cố

Ghi thời điểm lỗi bắt đầu, thời điểm khắc phục, thời điểm xác minh và phần còn chưa phục hồi. Google có thể cần thời gian crawl lại và xử lý URL; việc website đã trả 200 hoặc bỏ `noindex` không có nghĩa trạng thái index lập tức thay đổi. Chỉ đóng incident khi dịch vụ và cấu hình đã được xác minh, người phụ trách chấp nhận kết quả và có kế hoạch theo dõi sau sự cố.

## 11. Runbook cho bốn nhóm cảnh báo

### Runbook A — Máy chủ trả 5xx hoặc không truy cập được

1. Xác nhận lỗi từ ít nhất hai probe hoặc một probe và log thực tế.
2. Xác định host, URL, status code, latency và thời điểm bắt đầu.
3. Kiểm tra CDN/edge trước, sau đó đối chiếu origin và request ID.
4. Kiểm tra deploy, tải CPU/memory, database, API và timeout.
5. Khôi phục dịch vụ hoặc rollback release theo quy trình incident.
6. Kiểm tra lại trang chủ, URL quan trọng và các template đại diện.
7. Theo dõi tỷ lệ 5xx, Crawl stats và log Googlebot sau khi phục hồi.

### Runbook B — Robots.txt thay đổi hoặc không tải được

1. Lấy nội dung robots.txt production và so sánh với snapshot đã duyệt.
2. Xác định thay đổi `User-agent`, `Disallow`, `Allow` và Sitemap.
3. Đối chiếu pattern với URL quan trọng theo từng host.
4. Kiểm tra mã HTTP, body, DNS/CDN và log request.
5. Khôi phục phiên bản đúng hoặc sửa rule theo change request.
6. Kiểm tra các URL mẫu và xác nhận bot có thể truy cập.
7. Theo dõi Crawl stats sau khi Google đọc lại robots.txt.

### Runbook C — Noindex xuất hiện trên URL cần index

1. Xác nhận URL thuộc nhóm `expected_indexable`.
2. Kiểm tra HTML thô, HTML render và response header.
3. Xác định nguồn tạo directive: CMS, plugin, template, middleware hay CDN.
4. Đối chiếu deploy và thay đổi gần nhất.
5. Sửa nguồn tạo directive, không chỉ xóa một thẻ trong một URL nếu lỗi thuộc template.
6. Crawl lại nhóm URL đại diện và xác nhận directive đã mất.
7. Dùng URL Inspection để theo dõi crawl/index sau khi Google xử lý lại.

### Runbook D — Redirect sai hoặc loop

1. Ghi URL nguồn, từng status code và `Location`.
2. Xác định URL đích cuối, nội dung và status.
3. So sánh với redirect map được duyệt và thị trường/ngôn ngữ dự kiến.
4. Tìm quy tắc xung đột ở CDN, server, CMS hoặc JavaScript.
5. Sửa mapping, bỏ vòng lặp và cập nhật internal links/sitemap.
6. Kiểm tra từ nhiều user-agent/khu vực nếu redirect có điều kiện.
7. Crawl lại các URL nguồn và đích, xác nhận không còn chain/loop ngoài dự kiến.

## 12. Ví dụ tổng hợp: deploy gây noindex và redirect sai

Một website thương mại điện tử triển khai template mới cho danh mục. Sau deploy, dashboard phát hiện hai tín hiệu: tỷ lệ URL danh mục trả `noindex` tăng và một nhóm URL cũ chuyển hướng đến trang chủ.

### Dữ kiện ban đầu

| Tín hiệu | Quan sát | Mức nghi vấn |
|---|---|---|
| Meta/header | 18% URL danh mục trong cohort mới có `noindex` | Cao vì nhóm này được thiết kế để index |
| Redirect | 42 URL danh mục cũ chuyển đến trang chủ thay vì danh mục tương đương | Cao vì đích không phù hợp |
| Server | Không có spike 5xx đáng kể | Chưa thấy dấu hiệu lỗi hạ tầng diện rộng |
| Robots | Robots.txt không thay đổi | Chưa có bằng chứng bị chặn crawl ở cấp host |

### Điều tra

Nhóm SEO kiểm tra HTML và response header của URL mẫu, xác nhận `noindex` được thêm từ cấu hình CMS dùng chung cho template preview. Nhóm kỹ thuật phát hiện redirect mapping của migration thiếu bảng ánh xạ cho một số slug danh mục, nên quy tắc fallback chuyển chúng về trang chủ.

### Hành động

1. Tạm dừng rollout template mới cho các cohort chưa triển khai.
2. Sửa cấu hình CMS để production không kế thừa `noindex` của preview.
3. Bổ sung mapping URL cũ sang danh mục tương đương; URL không có nội dung thay thế phù hợp được xử lý riêng.
4. Crawl lại toàn bộ URL trong cohort và kiểm tra mẫu theo từng template.
5. Chỉ tiếp tục rollout khi noindex và redirect checks đạt tiêu chí nghiệm thu.

### Kiểm tra sau sửa

Dashboard xác nhận tỷ lệ noindex ngoài dự kiến trở về 0 trong tập URL đã triển khai; các redirect quan trọng đi thẳng đến đích tương đương. Nhóm theo dõi Googlebot recrawl, URL Inspection và Page indexing sau đó. Không tuyên bố toàn bộ danh mục đã được lập chỉ mục ngay tại thời điểm deploy sửa lỗi.

## 13. Quản trị thay đổi và lịch sử cảnh báo

Mỗi cảnh báo cần gắn với change log hoặc incident record. Ghi tối thiểu:

- Alert ID và thời điểm kích hoạt.
- Host, URL, template, locale và số lượng URL bị ảnh hưởng.
- Tín hiệu và ngưỡng đã vượt.
- Bằng chứng request/response, robots diff, header hoặc redirect chain.
- Change ID/deploy gần nhất và người sở hữu.
- Severity, người nhận, thời gian xác nhận và thời gian khắc phục.
- Nguyên nhân gốc và hành động sửa.
- Kết quả kiểm tra lại, trạng thái phục hồi và phần còn tồn đọng.
- Bài học và thay đổi cần bổ sung vào test/deploy pipeline.

Sau sự cố, xem lại vì sao hệ thống phát hiện được hoặc không phát hiện được lỗi. Có thể bổ sung kiểm tra `noindex` trong CI/CD, robots diff approval, redirect map validation hoặc synthetic probe cho URL chủ lực. Đừng chỉ tăng số lượng cảnh báo; hãy giảm thời gian phát hiện và giảm khả năng tái diễn.

## 14. Kiểm tra tự động trong quy trình deploy

Các lỗi nghiêm trọng nên được phát hiện trước khi phát hành production. Có thể thêm bước kiểm tra:

- Robots.txt production không chứa quy tắc chặn toàn site ngoài kế hoạch.
- URL mẫu của từng template có status mong đợi.
- URL cần index không có meta `noindex` hoặc `X-Robots-Tag: noindex` ngoài dự kiến.
- URL không cần index vẫn giữ trạng thái loại trừ phù hợp.
- Canonical trỏ đến URL hợp lệ theo quy tắc.
- Redirect map không có vòng lặp, đích 4xx/5xx hoặc mapping ngoài danh sách duyệt.
- URL quan trọng không bị chuyển sang host hoặc locale sai.
- Staging có bảo vệ phù hợp và không vô tình phát hành cấu hình chặn sang production.

Ví dụ checklist triển khai:

```text
PRE-DEPLOY
- [ ] Robots diff được duyệt
- [ ] Noindex policy theo template được xác nhận
- [ ] Redirect map không có loop
- [ ] URL mẫu trả status dự kiến
- [ ] Sitemap không chứa URL redirect/404 ngoài chủ đích

POST-DEPLOY
- [ ] Probe production đạt từ các vị trí kiểm tra
- [ ] URL mẫu trả status và header đúng
- [ ] Robots.txt đúng phiên bản production
- [ ] Indexable templates không phát noindex ngoài dự kiến
- [ ] Redirect destinations đúng và không có loop
- [ ] Log không có spike 4xx/5xx bất thường
```

Các bước tự động không thay thế kiểm tra thủ công đối với thay đổi lớn, nhưng giúp ngăn lỗi phổ biến trước khi ảnh hưởng diện rộng.

## 15. Chỉ số đánh giá chất lượng hệ thống cảnh báo

Đánh giá hệ thống dựa trên khả năng phát hiện và hỗ trợ xử lý, không chỉ số lượng alert.

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Mean Time to Detect (MTTD) | Thời gian trung bình từ khi sự cố bắt đầu đến khi được phát hiện | Đánh giá tốc độ phát hiện |
| Mean Time to Acknowledge (MTTA) | Thời gian từ khi alert được gửi đến khi owner xác nhận | Đánh giá luồng thông báo và trách nhiệm |
| Mean Time to Resolve (MTTR) | Thời gian từ khi sự cố bắt đầu/được xác nhận đến khi khắc phục theo định nghĩa nội bộ | Đánh giá năng lực xử lý; cần thống nhất cách tính |
| False positive rate | Tỷ lệ cảnh báo không phản ánh lỗi cần hành động | Đánh giá chất lượng rule và ngưỡng |
| Missed incident rate | Sự cố được phát hiện qua nguồn khác nhưng không có alert phù hợp | Tìm lỗ hổng giám sát |
| Recurrence rate | Tỷ lệ lỗi tái diễn sau khi đóng incident | Đánh giá xử lý nguyên nhân gốc |
| Coverage of critical URLs | Tỷ lệ URL/nhóm template quan trọng nằm trong phạm vi probe hoặc kiểm tra | Đánh giá độ phủ giám sát |

Không nên tối ưu MTTD bằng cách gửi cảnh báo quá nhạy khiến false positive tăng mạnh. Một hệ thống tốt cần cân bằng tốc độ phát hiện, độ chính xác, mức độ ưu tiên và khả năng hành động của người nhận.

## 16. Sai lầm thường gặp khi thiết lập cảnh báo SEO

**Cảnh báo mọi mã 4xx hoặc 3xx.** Nhiều URL 404, 410 và redirect là trạng thái hợp lệ. Xác định trạng thái mong đợi theo URL và mục đích.

**Chỉ kiểm tra trang chủ.** Lỗi có thể chỉ xuất hiện trên template sản phẩm, danh mục hoặc một locale. Dùng URL mẫu theo nhóm quan trọng.

**Chỉ dựa vào Search Console.** Báo cáo có độ trễ và không thay thế giám sát uptime, log hoặc kiểm tra chủ động. Kết hợp nhiều nguồn.

**Coi robots.txt là bảo mật.** Robots.txt không bảo vệ dữ liệu riêng tư và không bảo đảm URL bị chặn sẽ không được biết đến hoặc lập chỉ mục.

**Coi mọi noindex là lỗi.** Nhiều trang không cần lập chỉ mục. Cảnh báo phải dựa trên trạng thái mong đợi.

**Chỉ tìm meta robots mà bỏ qua X-Robots-Tag.** Chỉ thị có thể nằm trong HTTP header hoặc được tạo bởi middleware/CDN.

**Cảnh báo mọi redirect.** Redirect là một phần bình thường của vận hành website. Kiểm tra đích, loại, chain và loop.

**Dùng ngưỡng cố định cho mọi host.** Website có quy mô và baseline khác nhau. Hiệu chỉnh theo nhóm URL, traffic và SLA.

**Không gắn cảnh báo với deploy/change log.** Thiếu bối cảnh khiến việc điều tra mất thời gian và khó xác định nguyên nhân.

**Tắt alert vì quá nhiều thông báo.** Cần deduplicate, phân severity và sửa rule; không tắt giám sát rủi ro trọng yếu.

**Đóng incident khi probe xanh trở lại.** Cần kiểm tra URL thực tế, template, log, cấu hình và theo dõi crawl/index sau đó.

## 17. Checklist triển khai

**Phạm vi và baseline**

- [ ] Đã xác định host, locale, template và URL quan trọng.
- [ ] Đã phân biệt URL cần index, không cần index và URL dự kiến redirect.
- [ ] Đã lưu baseline uptime, HTTP status, 5xx rate, robots, noindex và redirect.
- [ ] Đã gắn owner cho từng nhóm hệ thống.

**Máy chủ và truy cập**

- [ ] Có probe từ nhiều vị trí cho host quan trọng.
- [ ] Theo dõi 5xx, 429, timeout, DNS và TLS.
- [ ] Phân tích tỷ lệ lỗi theo host/template và bot/người dùng khi phù hợp.
- [ ] Có đối chiếu CDN/edge với origin logs.

**Robots và noindex**

- [ ] Robots.txt được snapshot và so sánh diff.
- [ ] Có cảnh báo khi production bị chặn đường dẫn quan trọng hoặc toàn host ngoài kế hoạch.
- [ ] Theo dõi mã HTTP và nội dung robots.txt.
- [ ] Kiểm tra meta robots và `X-Robots-Tag` trên URL/template cần index.
- [ ] Có danh sách trạng thái index mong đợi để tránh cảnh báo giả.

**Redirect**

- [ ] Kiểm tra mã 301/308 và 302/307 theo mục đích.
- [ ] Phát hiện redirect loop, chain và đích 4xx/5xx.
- [ ] Xác minh đích tương đương và đúng thị trường/ngôn ngữ.
- [ ] Internal links và sitemap được cập nhật sau migration.

**Vận hành và cải tiến**

- [ ] Alert có severity, bằng chứng, owner, dashboard và runbook.
- [ ] Có debounce, deduplication, suppression có kiểm soát và recovery notification.
- [ ] Đã thử cảnh báo trong staging hoặc chế độ quan sát trước khi bật production.
- [ ] Có quy trình xác nhận, khắc phục, xác minh và đóng incident.
- [ ] Đã theo dõi MTTD, MTTA, MTTR và false positive rate.
- [ ] Bài học sau sự cố được chuyển thành kiểm tra tự động hoặc cập nhật quy trình deploy.

## Tài liệu tham khảo chính thức

- [Google Search Central — Robots.txt introduction](https://developers.google.com/search/docs/crawling-indexing/robots/intro)
- [Google Search Central — Block Search indexing with noindex](https://developers.google.com/search/docs/crawling-indexing/block-indexing)
- [Google Search Central — Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/301-redirects)
- [Google Search Console — Crawl stats report](https://support.google.com/webmasters/answer/9679690)
- [Google Search Central — HTTP status codes and network errors](https://developers.google.com/search/docs/crawling-indexing/http-network-errors)

## Kết luận

Hệ thống cảnh báo SEO cần kết hợp uptime probe, HTTP status, log máy chủ, snapshot robots.txt, kiểm tra meta/header noindex, redirect monitoring và dữ liệu Search Console. Xác định trạng thái mong đợi cho từng URL/template, đặt ngưỡng theo baseline và mức ảnh hưởng, phân severity rõ ràng rồi gắn mỗi alert với bằng chứng, owner và runbook. Khi có sự cố, xác minh phạm vi, đối chiếu deploy, sửa nguyên nhân gốc và kiểm tra lại URL thực tế; tiếp tục theo dõi crawl/index vì Google cần thời gian xử lý. Cách giám sát này giúp phát hiện sớm lỗi có thể làm mất khả năng tìm kiếm mà không biến các trạng thái hợp lệ thành cảnh báo nhiễu.
