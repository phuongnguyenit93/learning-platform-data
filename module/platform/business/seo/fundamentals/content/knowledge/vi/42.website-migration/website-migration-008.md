# Crawl thử website mới và đối chiếu nội dung, metadata của từng URL với bản cũ trước khi ra mắt

Một website mới có thể tải tốt trên trình duyệt nhưng vẫn gây tổn thất SEO sau khi ra mắt: URL quan trọng bị mất, nội dung chính bị rút gọn, title hoặc H1 bị thay bằng mẫu chung, canonical trỏ về website cũ, robots chặn crawler, sitemap chứa URL staging, hreflang sai đích hoặc internal links vẫn dẫn về cấu trúc cũ.

Cách giảm rủi ro là crawl website đang hoạt động để tạo baseline, crawl toàn bộ môi trường staging, ghép từng URL cũ với URL mới và so sánh nội dung cùng các tín hiệu SEO trước khi chuyển traffic. Việc so sánh phải dựa trên danh sách URL đã biết, không chỉ dựa vào những trang crawler tình cờ tìm thấy qua internal links.

Bài học này hướng dẫn quy trình crawl thử website mới, lập bản đồ URL, đối chiếu nội dung và metadata, phân loại sai lệch, đặt tiêu chí Go/No-Go và chuẩn bị giám sát sau khi ra mắt. Mục tiêu là phát hiện vấn đề khi website vẫn còn ở staging để đội ngũ có thể sửa và kiểm tra lại trước thời điểm chuyển đổi.

## 1. Mục tiêu của pre-launch crawl

Pre-launch crawl là lần kiểm tra có hệ thống trên môi trường mới trước khi người dùng và công cụ tìm kiếm được chuyển sang website đó.

Cần trả lời được các câu hỏi:

- Những URL cũ nào đang có giá trị tìm kiếm, traffic hoặc backlink?
- Mỗi URL cũ sẽ được giữ nguyên, đổi địa chỉ, hợp nhất hay gỡ bỏ?
- URL mới có đúng nội dung và metadata dự kiến không?
- Các trang quan trọng có thể được crawl, render và lập chỉ mục không?
- Canonical, robots, hreflang, sitemap và structured data có trỏ đúng không?
- Internal links và điều hướng có dẫn đến URL mới không?
- Có trang, tài nguyên hoặc dữ liệu nào bị mất khi chuyển hệ thống không?
- Website có đủ khả năng phục vụ người dùng và Googlebot khi ra mắt không?

Kết quả cần là một bảng sai lệch theo từng URL, có mức độ nghiêm trọng, người phụ trách và trạng thái sửa chữa. Một báo cáo tổng số lỗi mà không chỉ ra URL cụ thể sẽ khó dùng để quyết định ra mắt.

## 2. Phân biệt các loại website migration

Cách kiểm tra phụ thuộc vào phạm vi thay đổi.

| Loại migration | Ví dụ | Nội dung cần kiểm tra |
|---|---|---|
| Domain migration | example.com sang example.net | URL mapping, redirects, canonical, Search Console properties |
| Protocol migration | HTTP sang HTTPS | HTTPS, mixed content, redirects, canonical và sitemap |
| URL structure migration | /page.php?id=1 sang /guide/topic | Mapping từng URL, redirects, internal links |
| CMS migration | WordPress sang nền tảng khác | Nội dung, metadata, template, structured data, rendering |
| Redesign | Thay giao diện và component | Nội dung, heading, link, mobile, render và metadata |
| Hosting/CDN migration | Chuyển máy chủ nhưng giữ URL | DNS, TLS, HTTP, cache, server capacity và crawlability |
| Combined migration | Đổi domain, CMS, URL và thiết kế cùng lúc | Toàn bộ các lớp trên, rủi ro và phạm vi kiểm thử cao hơn |

Nếu chỉ thay hosting hoặc CDN và URL người dùng không đổi, vẫn cần crawl và kiểm tra kỹ thuật. Tuy nhiên, đây không phải trường hợp cần dùng Change of Address trong Search Console. Google có hướng dẫn riêng cho migration không thay đổi URL. Với thay đổi domain hoặc subdomain, quy trình và công cụ Change of Address có điều kiện riêng. [Google Search Central – Site moves](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes) và [Search Console – Change of Address](https://support.google.com/webmasters/answer/9370220).

## 3. Vì sao cần crawl cả website cũ và website staging?

Crawl website cũ tạo ra baseline về trạng thái đang hoạt động. Crawl staging cho biết hệ thống mới đang tạo ra những gì. So sánh hai lần crawl giúp phát hiện:

- URL cũ không còn trang tương ứng.
- Trang mới bị thiếu nội dung.
- Title, meta description hoặc heading bị thay đổi ngoài dự kiến.
- Canonical và robots directive bị cấu hình sai.
- Internal links vẫn trỏ về domain hoặc path cũ.
- Ảnh, video, file tải xuống hoặc tài nguyên bị mất.
- Trang bị chuyển thành redirect, 404, 5xx hoặc soft 404.
- Các trang mới ngoài kế hoạch được tạo thêm.
- Độ sâu crawl hoặc cấu trúc điều hướng thay đổi.

Nếu chỉ crawl website mới, bạn có thể thấy trang mới hợp lệ nhưng không biết một trang cũ có traffic và backlink đã bị bỏ quên. Nếu chỉ so sánh vài URL mẫu, các lỗi theo template hoặc nhóm URL hiếm có thể không được phát hiện.

## 4. Giữ staging riêng tư trong quá trình kiểm thử

Staging thường chứa nội dung chưa hoàn thiện hoặc bản sao website đang hoạt động. Không nên để staging cạnh tranh trong kết quả tìm kiếm với website chính.

Các biện pháp có thể dùng:

- HTTP authentication hoặc đăng nhập bắt buộc.
- Kiểm soát truy cập qua VPN, IP allowlist hoặc mạng nội bộ.
- Noindex như một lớp bảo vệ bổ sung khi crawler có thể truy cập.
- Không quảng bá URL staging trong sitemap hoặc internal links công khai.
- Kiểm tra các hostname staging cũ và bản preview còn tồn tại.

Xác thực ở cấp server là cách bảo vệ staging hiệu quả vì crawler tìm kiếm không thể truy cập nội dung nếu không có thông tin đăng nhập. Crawler kiểm thử nội bộ có thể được cấp credentials hoặc allowlist phù hợp.

Nếu robots.txt chặn toàn bộ staging, crawler SEO cũng có thể chỉ nhìn thấy URL bị chặn thay vì nội dung. Khi cần kiểm thử, cấu hình crawler được phép bỏ qua robots.txt hoặc dùng quy tắc riêng cho user-agent của công cụ kiểm thử. Không mở staging công khai chỉ để crawler có thể truy cập. [Screaming Frog – How to crawl a staging website](https://www.screamingfrog.co.uk/seo-spider/tutorials/how-to-crawl-a-staging-website/).

## 5. Phân biệt robots.txt và noindex ở staging

Hai cơ chế có mục đích khác nhau:

- robots.txt điều khiển crawler có được phép tải URL hay không.
- noindex yêu cầu công cụ tìm kiếm không đưa trang vào chỉ mục sau khi đã đọc được chỉ thị.

Nếu robots.txt chặn URL, Googlebot không thể tải trang để đọc meta robots hoặc X-Robots-Tag. Vì vậy, không nên dựa vào noindex ở một URL mà vẫn chặn crawler bằng robots.txt rồi kỳ vọng Google sẽ đọc được cả hai.

Trong môi trường staging, ưu tiên bảo vệ bằng authentication hoặc access control. Nếu dùng noindex, hãy bảo đảm crawler kiểm thử được phép truy cập để kiểm tra chỉ thị. Trước khi ra mắt, cần có bước xác nhận rằng website production không còn các rule noindex hoặc robots block chỉ dành cho môi trường thử nghiệm.

## 6. Thu thập danh sách URL cũ trước khi crawl

Không nên chỉ lấy URL từ sitemap hiện tại. Một website có thể có URL đang nhận traffic hoặc backlink nhưng không còn nằm trong sitemap hoặc không có internal links.

Kết hợp các nguồn sau:

| Nguồn | URL có thể tìm được |
|---|---|
| Crawl website cũ | URL đang được liên kết nội bộ |
| XML sitemaps | URL website đã khai báo cho công cụ tìm kiếm |
| Google Search Console | Trang có impressions, clicks và dữ liệu liên kết |
| GA4 / analytics | Landing page có traffic |
| Server logs | URL đã được người dùng hoặc crawler truy cập |
| CMS/database export | Trang, bài viết, sản phẩm và taxonomy đang lưu |
| Backlink reports | URL có liên kết từ website bên ngoài |
| Danh sách chiến dịch | Landing page dùng trong email, quảng cáo hoặc social |
| Danh sách tài nguyên | Ảnh, video, PDF, CSS, JavaScript và file tải xuống |

Ưu tiên URL có traffic, impressions, chuyển đổi, backlink, nội dung quan trọng hoặc vai trò trong điều hướng. Đồng thời giữ danh sách đầy đủ để không bỏ sót các trang ít traffic nhưng có giá trị.

Google khuyến nghị dùng sitemap, analytics, server logs, dữ liệu liên kết trong Search Console và CMS để lập danh sách URL cũ. [Google Search Central – Prepare URL mapping](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes).

## 7. Chuẩn hóa danh sách URL trước khi đối chiếu

Hai URL chỉ được xem là cùng một địa chỉ khi quy tắc chuẩn hóa cho phép. Cần thống nhất cách xử lý:

- HTTP và HTTPS.
- www và non-www.
- Chữ hoa và chữ thường trong path.
- Dấu gạch cuối URL.
- URL encoding.
- Query parameters.
- Tracking parameters.
- Fragment.
- Slash kép hoặc path bất thường.
- Biến thể ngôn ngữ và khu vực.

Không tự xóa mọi query parameter. Một số tham số có thể thay đổi nội dung thực tế, ví dụ biến thể sản phẩm hoặc bộ lọc có index policy riêng. Hãy phân loại tham số tracking, session và tham số nội dung trước khi chuẩn hóa.

Lưu cả URL gốc và URL chuẩn hóa để có thể truy vết lỗi.

## 8. Lập bản đồ URL cũ sang URL mới

URL mapping là bảng xác định địa chỉ tương ứng của từng trang trước và sau migration.

Một bảng mapping cơ bản:

| Old URL | New URL | Mapping type | Expected action |
|---|---|---|---|
| /blog/seo-basics | /guides/seo-basics | 1:1 | 301 |
| /products/shoe-a | /products/shoe-a | 1:1 | Giữ URL |
| /old-guide-1 | /guides/combined-guide | Consolidated | 301 |
| /campaign-expired | — | Removed | 404/410 nếu không có thay thế |
| /category/shoes?page=2 | /shoes?page=2 | Pattern | Redirect đúng trang tương ứng |

Mỗi URL cũ phải có quyết định rõ ràng:

- Giữ nguyên.
- Chuyển sang URL mới tương đương.
- Hợp nhất vào một trang mới có nội dung bao quát phù hợp.
- Gỡ bỏ và trả 404 hoặc 410 khi không còn nội dung thay thế.
- Giữ URL nhưng thay đổi nội dung theo kế hoạch đã duyệt.

Không để URL quan trọng ở trạng thái “chưa biết”. Các URL có traffic hoặc backlink cần được xử lý trước khi ra mắt.

## 9. Các loại mapping và cách đánh giá

### 1:1 mapping

Một URL cũ tương ứng với một URL mới. Đây là trường hợp dễ kiểm thử nhất.

### Many-to-one mapping

Nhiều URL cũ được hợp nhất vào một URL mới. Chỉ hợp lý khi nội dung mới thực sự bao quát hoặc thay thế nhu cầu của các trang cũ.

### One-to-many mapping

Một trang cũ được tách thành nhiều trang mới. Cần xác định trang nào là đích redirect chính, hoặc giữ lại một trang tổng hợp có giá trị để tránh chuyển người dùng đến đích không tương đương.

### Removed URL

Trang bị loại bỏ và không có nội dung thay thế. Phải có quyết định HTTP status rõ ràng; không tạo redirect về trang chủ chỉ để giảm số lỗi 404.

### New URL

Trang mới không có URL cũ tương ứng. Cần xác nhận nội dung, canonical, indexability và internal links theo kế hoạch xuất bản.

## 10. Thiết kế cấu trúc bảng đối chiếu

Một bảng kiểm thử nên có các trường:

| Nhóm | Trường dữ liệu |
|---|---|
| Identity | Old URL, New URL, Mapping ID, Template |
| Crawl | HTTP status, final URL, redirect hops, crawlability |
| Indexability | Robots allowed, meta robots, X-Robots-Tag, canonical |
| Metadata | Title, meta description, H1, language, Open Graph/Twitter preview metadata |
| Content | Main content, headings, text length, content hash hoặc similarity |
| Links | Internal links, outbound links, broken links |
| International | hreflang, language-region mapping |
| Structured data | Schema types, required properties, validation result |
| Media | Image/video URLs, alt text, file status |
| Result | Difference type, severity, owner, status, evidence |

Mỗi URL cần có kết quả kiểm thử có thể truy vết. Nếu phát hiện lỗi, người xử lý phải biết URL nào, trường nào sai và giá trị mong đợi là gì.

## 11. Cấu hình crawl website cũ

Trước khi crawl, lưu cấu hình để lần crawl staging có thể dùng lại.

Các thiết lập quan trọng:

- Chọn user-agent phù hợp.
- Crawl HTML và các tài nguyên cần kiểm tra.
- Bật JavaScript rendering nếu website dùng nội dung render phía client.
- Crawl internal links và sitemap.
- Thu thập title, description, H1, canonical, robots, hreflang và structured data.
- Lưu HTML hoặc dữ liệu trích xuất để so sánh nội dung.
- Giới hạn tốc độ crawl phù hợp với server.
- Ghi nhận thời điểm crawl và cấu hình.

Cần lưu kết quả crawl cũ thành baseline. Không chạy lại website cũ sau khi đã thay đổi mà ghi đè baseline trước khi hoàn tất so sánh.

## 12. Cấu hình crawl staging

Dùng cùng công cụ, user-agent, rendering mode và các trường thu thập như crawl website cũ để giảm sai lệch.

Nếu staging cần đăng nhập:

- Cấu hình Basic/Digest authentication hoặc form-based authentication trong crawler.
- Nếu có IP allowlist, xác nhận IP crawler được cho phép.
- Nếu robots.txt staging chặn toàn bộ, cấu hình crawler bỏ qua hoặc áp dụng custom robots phù hợp.
- Kiểm tra crawler thực sự tải được nội dung trang, không chỉ trang đăng nhập.
- Theo dõi giới hạn tài nguyên vì staging có thể yếu hơn production.

Crawl staging phải kiểm tra nội dung đã render nếu nội dung chính phụ thuộc JavaScript. Một trang chỉ trả khung HTML nhưng không render được dữ liệu sản phẩm hoặc nội dung chính là một lỗi cần xử lý trước khi ra mắt.

## 13. Crawl bằng danh sách URL và crawl theo liên kết

Nên dùng kết hợp hai cách.

### Crawl theo liên kết

Bắt đầu từ trang chủ hoặc các trang điều hướng để tìm URL thông qua internal links. Cách này giúp phát hiện cấu trúc site, độ sâu crawl và trang không còn liên kết.

### Crawl theo danh sách (List Mode)

Nạp toàn bộ danh sách URL đã thu thập từ sitemap, CMS, Search Console, analytics, logs và URL mapping. Cách này giúp kiểm tra những URL không thể tìm thấy qua internal links.

Nếu chỉ crawl theo liên kết, trang orphan hoặc URL đã bị gỡ khỏi menu có thể không xuất hiện. Nếu chỉ crawl danh sách, bạn có thể bỏ lỡ các URL mới phát sinh từ điều hướng, filter hoặc component.

## 14. Ghép URL cũ và mới bằng URL mapping

Nếu domain hoặc path thay đổi, không thể so sánh bằng cách khớp chuỗi URL đơn giản.

Ví dụ:

- Old: https://old.example.com/blog/seo-guide
- New staging: https://staging.example.net/guides/seo-guide
- Final production: https://www.example.net/guides/seo-guide

Dùng bảng mapping hoặc quy tắc URL mapping để xác định hai trang tương ứng. Regex có thể giúp ghép hostname hoặc path khi quy tắc thay đổi đồng nhất, nhưng phải kiểm tra các trường hợp ngoại lệ.

Công cụ crawl comparison có thể dùng URL mapping để so sánh hai hostname, thư mục hoặc cấu trúc URL khác nhau. Screaming Frog hỗ trợ so sánh crawl, change detection và URL mapping; các công cụ khác cũng có thể thực hiện quy trình tương tự. [Screaming Frog – How to compare crawls](https://www.screamingfrog.co.uk/seo-spider/tutorials/how-to-compare-crawls/).

## 15. So sánh trạng thái HTTP và URL cuối cùng

Mỗi URL mới cần được kiểm tra:

- HTTP status ban đầu.
- URL cuối sau redirect.
- Số redirect hop.
- Redirect type.
- Redirect loop.
- Thời gian phản hồi nếu công cụ hỗ trợ.

Đối với trang nội dung cần index, trạng thái thường phải là 200 ở URL canonical cuối cùng. Trang đã chuyển vĩnh viễn cần có redirect phù hợp từ URL cũ đến URL mới.

Không nhầm việc staging trả 200 với việc migration đã hoàn tất. Staging có thể dùng hostname riêng; việc redirect từ old production sang new production chỉ được xác nhận sau khi cấu hình migration thực tế được triển khai hoặc được kiểm thử trong môi trường tương đương.

## 16. So sánh title và meta description

Đây là các trường cần đối chiếu ở từng URL.

| Trường | Điều cần kiểm tra |
|---|---|
| Title | Có giữ chủ đề và ý định tìm kiếm chính không? |
| Meta description | Có mô tả đúng nội dung và lời hứa của trang không? |
| Title uniqueness | Có bị trùng hàng loạt do template không? |
| Description uniqueness | Có bị thay bằng mô tả chung không? |
| Character/display length | Có nguy cơ bị cắt hoặc mất phần quan trọng không? |
| Language | Có đúng ngôn ngữ và thị trường không? |

Không bắt buộc title và description mới phải giống từng ký tự với bản cũ nếu có thay đổi biên tập đã được duyệt. Điều quan trọng là không làm mất chủ đề, intent, thương hiệu hoặc thông tin cần thiết.

Meta description không phải cam kết Google sẽ dùng nguyên văn làm snippet và không phải tín hiệu xếp hạng trực tiếp. Hãy so sánh để phát hiện nội dung bị mất hoặc thay đổi ngoài ý muốn, không đặt mục tiêu giữ nguyên từng ký tự bằng mọi giá. Nếu website dùng Open Graph hoặc Twitter Card, kiểm tra og:title, og:description, og:image và twitter:card để link preview trên các nền tảng chia sẻ vẫn đúng.

## 17. So sánh H1, headings và cấu trúc nội dung

Kiểm tra:

- H1 có tồn tại và mô tả đúng chủ đề không?
- Có H1 bị lặp hoặc thay bằng tên site không?
- H2/H3 có giữ được cấu trúc nội dung quan trọng không?
- Thứ tự heading có hợp lý không?
- Các section quan trọng có bị mất khi chuyển template không?
- Nội dung tab, accordion hoặc modal có còn được render và truy cập không?

Không cần ép cấu trúc heading mới giống hệt cũ. Nhưng nếu một bài hướng dẫn mất toàn bộ các bước chính hoặc trang sản phẩm mất thông số quan trọng, đây là thay đổi nội dung có ảnh hưởng thực tế.

## 18. So sánh nội dung chính thay vì toàn bộ HTML thô

HTML của website mới có thể khác rất nhiều vì component, CSS class, script, header, footer và tracking code thay đổi.

Không nên dùng byte-by-byte HTML diff làm tiêu chí duy nhất.

Nên so sánh:

- Main content hoặc vùng nội dung chính.
- Các heading và đoạn văn quan trọng.
- Danh sách, bảng, FAQ và thông tin sản phẩm.
- Giá, thông số, chính sách và dữ liệu động.
- Nội dung có trong tab/accordion.
- Link trong nội dung.
- Tài liệu tải xuống và hình ảnh minh họa.

Có thể chuẩn hóa văn bản bằng cách loại bỏ khoảng trắng dư, menu lặp, timestamp động, session ID và nội dung template trước khi tính độ tương đồng. Giữ lại bản HTML đầy đủ để điều tra khi cần.

## 19. Dùng content similarity để tìm thay đổi lớn

Một số crawler có chức năng so sánh độ tương đồng nội dung giữa hai lần crawl. Kết quả có thể giúp tìm trang bị rút gọn hoặc thay đổi mạnh.

Ví dụ:

| URL pair | Similarity | Cách xử lý |
|---|---:|---|
| Trang A cũ / mới | 96% | Kiểm tra thay đổi nhỏ |
| Trang B cũ / mới | 72% | Xem section nào đã thay đổi |
| Trang C cũ / mới | 28% | Kiểm tra nguy cơ mất nội dung |
| Trang D cũ / mới | 0% | Xác nhận mapping hoặc template |

Các tỷ lệ chỉ là ví dụ. Không có ngưỡng similarity chung phù hợp mọi website. Trang sản phẩm có giá và tồn kho thay đổi thường xuyên sẽ khác trang hướng dẫn ổn định. Cần đặt ngưỡng theo loại template và vùng nội dung được so sánh.

## 20. Kiểm tra ảnh, video và tài liệu tải xuống

Migration có thể làm mất URL tài nguyên hoặc thay đổi cách nhúng media.

Kiểm tra:

- URL ảnh có tải được không?
- Ảnh có bị chuyển sang file chất lượng thấp hoặc sai phiên bản không?
- Alt text có bị mất không?
- Kích thước và responsive image có hoạt động không?
- Video embed hoặc video file có đúng không?
- Poster, thumbnail và transcript có được giữ không?
- PDF và file tải xuống có còn truy cập được không?
- Tài nguyên quan trọng có bị robots hoặc firewall chặn không?

Google khuyến nghị đưa cả URL ảnh, video, JavaScript và CSS vào kế hoạch migration khi các tài nguyên này có URL riêng cần di chuyển. [Google Search Central – Determine old URLs](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes).

## 21. So sánh canonical của từng URL

Trong website mới, mỗi trang cần có canonical phù hợp với URL chuẩn dự kiến.

Kiểm tra:

- Canonical có trỏ về URL production mới không?
- Có còn trỏ về domain cũ không?
- Có trỏ nhầm sang staging hostname không?
- Trang mới có self-referencing canonical khi phù hợp không?
- Các trang phân trang hoặc biến thể có canonical theo đúng chiến lược không?
- Canonical có trỏ đến URL redirect, 404, noindex hoặc không tương đương không?

Canonical là tín hiệu ưu tiên, không phải lệnh tuyệt đối. Redirect, canonical annotation và sitemap có thể phối hợp để củng cố lựa chọn URL chuẩn. Google coi redirect là tín hiệu mạnh, rel=canonical là tín hiệu mạnh và sitemap là tín hiệu yếu hơn. [Google Search Central – Canonicalization](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls).

## 22. Kiểm tra robots và indexability

Với mỗi URL mới, kiểm tra:

- Robots.txt có cho phép crawl không?
- Meta robots có noindex ngoài ý muốn không?
- HTTP X-Robots-Tag có chặn index không?
- Trang có cần được index theo chiến lược không?
- URL có trả nội dung chính cho crawler không?
- Có bị chặn bởi authentication hoặc firewall sau khi ra mắt không?

Một số trang như login, cart, account, filter hoặc preview có thể chủ đích không index. Không nên coi tất cả URL non-indexable là lỗi; cần so sánh với expected indexability trong mapping.

Lỗi nghiêm trọng là trang quan trọng cần index nhưng bị noindex, robots block hoặc yêu cầu đăng nhập.

## 23. Kiểm tra hreflang và các phiên bản ngôn ngữ

Với website đa ngôn ngữ hoặc đa khu vực, migration cần cập nhật tất cả URL trong hreflang.

Kiểm tra:

- Mỗi phiên bản ngôn ngữ có URL mới đúng không?
- Hreflang có trỏ đến domain cũ không?
- Các phiên bản có tham chiếu hai chiều phù hợp không?
- Có khai báo self-reference trong nhóm alternate không?
- Mã ngôn ngữ/khu vực có hợp lệ không?
- Canonical của mỗi phiên bản có trỏ đến trang cùng ngôn ngữ hoặc lựa chọn phù hợp không?
- x-default có trỏ đúng trang mặc định không?

Nếu website dùng thư mục như /vi/, /en/, /ja/ hoặc subdomain theo thị trường, hãy kiểm tra mapping theo cặp ngôn ngữ chứ không chỉ đổi hostname bằng regex. Google khuyến nghị URL riêng cho từng ngôn ngữ và dùng hreflang để giúp hiển thị phiên bản phù hợp. [Google Search Central – Managing multi-regional and multilingual sites](https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites).

## 24. Kiểm tra structured data

Structured data cần được đối chiếu với nội dung người dùng nhìn thấy và URL mới.

Các trường cần kiểm tra:

- Loại schema và các property quan trọng.
- URL trong thuộc tính url, @id, mainEntityOfPage.
- Image URL.
- Breadcrumb URLs.
- Product identifiers, price và availability nếu có.
- Organization, author hoặc publisher information.
- Structured data có bị mất khi chuyển template không?
- JSON-LD có hợp lệ và không chứa dữ liệu sai không?

Không chỉ kiểm tra cú pháp JSON-LD. Một đoạn schema hợp lệ nhưng mô tả dữ liệu không còn đúng trên trang vẫn là vấn đề. URL trong structured data cần phản ánh URL mới theo thiết kế.

## 25. So sánh internal links và điều hướng

Internal links là một trong những phần dễ bị bỏ sót khi thay URL hoặc CMS.

Kiểm tra:

- Menu và footer có trỏ đến URL mới không?
- Breadcrumb có đúng không?
- Contextual links trong nội dung có còn trỏ về URL cũ không?
- Link đến sản phẩm, danh mục, bài viết liên quan có hoạt động không?
- Có internal links đến redirect hoặc 404 không?
- Trang quan trọng có bị tăng crawl depth quá nhiều không?
- Có trang orphan không có internal links?
- Anchor text có còn mô tả đúng trang đích không?

Website mới nên liên kết trực tiếp đến URL canonical mới, thay vì để người dùng và crawler đi qua redirect cho các liên kết nội bộ. Google cũng khuyến nghị cập nhật internal links theo URL mapping khi bắt đầu site move. [Google Search Central – Update URL details](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes).

## 26. Kiểm tra sitemap của website mới

Sitemap production mới nên chứa URL chuẩn dự kiến được index.

Kiểm tra:

- Tất cả URL đều thuộc domain production mới.
- URL trả 200.
- URL không redirect.
- URL không có noindex.
- Canonical trùng với URL trong sitemap.
- Không có staging URL.
- Không có URL cũ.
- Không có URL lỗi, tham số hoặc biến thể không cần thiết.
- lastmod phản ánh thay đổi thực chất.
- Sitemap index và các sitemap con tải được.

Không dùng sitemap staging như sitemap production. Nếu website mới có nhiều sitemap theo danh mục, kiểm tra từng file và số URL trong mỗi file.

## 27. Kiểm tra robots.txt và quy tắc môi trường

Cần so sánh robots.txt của staging với cấu hình dự kiến trên production.

Ví dụ một staging có thể được bảo vệ bằng authentication và robots rule chặn crawl toàn bộ. Khi ra mắt, production cần một robots.txt phù hợp với nội dung công khai, cho phép crawler truy cập các tài nguyên cần thiết và không chặn nhầm thư mục nội dung.

Đừng sao chép robots.txt staging sang production một cách máy móc.

Cần kiểm tra:

- User-agent rules.
- Disallow/Allow.
- Sitemap directive.
- Đường dẫn tài nguyên CSS/JS cần crawl.
- Thư mục search, cart, account và URL không cần index.
- Các rule theo môi trường hoặc hostname.

Lưu file production dự kiến và kiểm tra trước khi chuyển DNS hoặc mở quyền truy cập.

## 28. Kiểm tra JavaScript rendering và nội dung sau render

Nếu website mới dùng JavaScript nhiều hơn, hãy crawl bằng chế độ render phù hợp.

So sánh:

- HTML ban đầu.
- DOM sau render.
- Screenshot.
- Main content.
- Title và meta description sau render.
- Canonical sau render.
- Internal links được sinh động.
- Structured data sau render.
- API và tài nguyên tải lỗi.

Nếu nội dung chính chỉ xuất hiện sau một thao tác mà crawler không thực hiện, hoặc API yêu cầu token/cookie riêng, nội dung có thể không được xử lý như mong muốn.

Không chỉ dựa vào screenshot. Cần kiểm tra DOM và nội dung HTML đã render để xác nhận văn bản và liên kết thực sự có mặt.

## 29. Kiểm tra mobile và page experience

Crawl desktop có thể không phát hiện lỗi trên mobile.

Kiểm tra:

- Responsive layout.
- Nội dung chính có bị ẩn không?
- Menu mobile có truy cập được không?
- Accordion và tab có hoạt động không?
- Pop-up có che nội dung không?
- Form và nút chuyển đổi có hoạt động không?
- Font và hình ảnh có hiển thị đúng không?
- Các thành phần có gây layout shift lớn không?
- Trang có lỗi tương tác hoặc JavaScript riêng trên mobile không?

Nếu website mới thay đổi layout, cần kiểm thử bằng trình duyệt và thiết bị thực tế cho các template quan trọng. Crawl giúp phát hiện dữ liệu và cấu trúc; QA giao diện giúp phát hiện lỗi người dùng nhìn thấy.

## 30. Kiểm tra hiệu suất và năng lực server

Staging có thể dùng máy chủ khác production, vì vậy kết quả tốc độ staging không nhất thiết đại diện cho production. Tuy nhiên, vẫn cần kiểm tra lỗi tải tài nguyên, cấu hình cache và các điểm nghẽn rõ ràng.

Đánh giá:

- Thời gian phản hồi server.
- Tỷ lệ 5xx/429.
- Tốc độ tải tài nguyên lớn.
- Cache headers.
- CDN và TLS.
- Core Web Vitals trên dữ liệu thực tế sau khi có.
- Khả năng chịu tải khi crawler và người dùng truy cập tăng.
- API, database và dịch vụ bên thứ ba.

Google có thể crawl website mới nhiều hơn trong giai đoạn migration do các URL cũ redirect sang URL mới và crawler tiếp tục khám phá trang mới. Hạ tầng cần đủ khả năng xử lý tải tăng thêm. [Google Search Central – Site move troubleshooting](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes).

## 31. Kiểm tra analytics và conversion tracking

Migration có thể làm mất dữ liệu phân tích dù website vẫn hoạt động.

Kiểm tra:

- GA4 tag hoặc analytics tag có được cài trên mọi template không?
- Measurement ID đúng không?
- Consent banner có hoạt động theo cấu hình không?
- Cross-domain checkout có giữ nguồn phiên không?
- Event purchase, generate_lead và các key events có gửi đúng không?
- Transaction ID có bị trùng hoặc mất không?
- UTM parameters có bị loại bỏ ngoài ý muốn không?
- Form và conversion event có hoạt động trên mobile không?
- Tag manager có chạy đúng môi trường production không?

Dùng DebugView hoặc công cụ kiểm thử tag để xác nhận. Không gửi dữ liệu thử nghiệm vào báo cáo doanh thu thực tế mà không đánh dấu và lọc được.

## 32. Phân biệt thay đổi có chủ đích và sai lệch ngoài ý muốn

Không phải mọi khác biệt giữa website cũ và mới đều là lỗi.

Ví dụ thay đổi có chủ đích:

- Viết lại title theo chiến lược nội dung mới.
- Hợp nhất hai bài trùng lặp.
- Gỡ sản phẩm đã ngừng bán.
- Cải thiện nội dung hướng dẫn.
- Chuyển cấu trúc URL.
- Thay đổi template nhưng giữ nội dung chính.

Ví dụ sai lệch ngoài ý muốn:

- Title bị thay bằng tên website.
- Meta description bị mất.
- Canonical trỏ về domain cũ.
- H1 biến mất.
- Ảnh sản phẩm không tải.
- Nội dung chính bị rỗng do API.
- Robots chặn trang quan trọng.
- Internal links trỏ đến staging.

Mỗi khác biệt nên được đối chiếu với change request hoặc migration specification. Nếu không có quyết định biên tập rõ ràng, hãy xem thay đổi lớn về nội dung là mục cần xác minh.

## 33. Ví dụ bảng đối chiếu trước khi ra mắt

Giả sử website cũ có các URL sau:

| Old URL | New URL | HTTP mới | Title | Canonical | Main content | Kết quả |
|---|---|---:|---|---|---|---|
| /blog/seo-guide | /guides/seo-guide | 200 | Đã giữ chủ đề | URL mới | Đủ nội dung | PASS |
| /product/a | /products/a | 200 | Bị mất tên sản phẩm | URL mới | Đủ | FIX |
| /category/tools | /tools | 200 | Đúng | Trỏ về domain cũ | Đủ | FIX |
| /old-review | — | 404 | — | — | Không có thay thế | REVIEW |
| /help/shipping | /support/shipping | 200 | Đúng | URL mới | Thiếu phần chính sách | FIX |
| /en/guide | /en/guides/guide | 200 | Đúng | URL mới | Đủ | PASS |

Bảng này cho thấy một URL trả 200 vẫn có thể FAIL do title, canonical hoặc nội dung sai. Ngược lại, một URL trả 404 có thể đúng nếu trang đã bị loại bỏ và không có nội dung thay thế, nhưng quyết định đó phải được duyệt và mapping phải ghi rõ.

## 34. Phân loại mức độ nghiêm trọng của sai lệch

| Mức độ | Ví dụ | Cách xử lý |
|---|---|---|
| Critical | Trang quan trọng noindex, robots block, canonical sai hàng loạt, nội dung chính rỗng, URL mapping mất | Không ra mắt cho đến khi sửa |
| High | Redirect sai, 5xx, title/H1 mất, trang sản phẩm thiếu dữ liệu quan trọng, sitemap sai | Sửa và crawl lại |
| Medium | Meta description trùng, internal links đi qua redirect, structured data thiếu một số field | Lập kế hoạch sửa trước hoặc ngay sau launch tùy tác động |
| Low | Thay đổi nhỏ về wording, thứ tự section hoặc metadata không ảnh hưởng mục tiêu | Ghi nhận và theo dõi |

Mức độ ưu tiên phụ thuộc vào giá trị URL, lượng traffic, conversion, backlink, mức độ indexability và phạm vi ảnh hưởng. Một lỗi nhỏ trên hàng nghìn URL có thể trở thành lỗi lớn do tính hệ thống.

## 35. Đặt tiêu chí Go/No-Go trước khi ra mắt

Không nên chờ đến ngày launch mới quyết định thế nào là đủ tốt.

Một bộ tiêu chí có thể gồm:

### Go

- Toàn bộ URL quan trọng đã được mapping.
- Không có lỗi critical chưa xử lý.
- Các trang trọng yếu trả 200 và render nội dung đúng.
- Canonical và indexability đúng theo kế hoạch production.
- Redirect rules đã được kiểm thử trong môi trường tương đương.
- Sitemap production và robots.txt production đã được rà soát.
- Internal links không còn trỏ sai hàng loạt.
- Các trang ngôn ngữ và hreflang đã được kiểm tra.
- Analytics và conversion tracking hoạt động.
- Đội ngũ có kế hoạch rollback và giám sát.

### Conditional Go

Chỉ còn lỗi có mức ảnh hưởng thấp, có người phụ trách, thời hạn và kế hoạch theo dõi rõ ràng. Các lỗi này không được làm mất khả năng crawl, index hoặc chuyển đổi của URL quan trọng.

### No-Go

- Chưa có URL mapping cho nhóm trang trọng yếu.
- Trang quan trọng bị noindex hoặc robots block.
- Canonical hàng loạt trỏ sai.
- Redirect đưa người dùng đến trang không liên quan.
- Nhiều URL trả 5xx hoặc nội dung rỗng.
- Sitemap production chứa staging hoặc URL sai.
- Chưa thể xác nhận dữ liệu analytics/conversion quan trọng.
- Không có phương án phục hồi khi launch lỗi.

## 36. Quy trình crawl comparison với công cụ

Một quy trình thực tế bằng crawler như Screaming Frog SEO Spider:

1. Chọn chế độ lưu crawl có thể so sánh.
2. Crawl website production cũ và lưu kết quả.
3. Crawl staging với credentials hoặc allowlist.
4. Dùng cùng cấu hình crawl và rendering.
5. Mở Compare mode.
6. Chọn crawl cũ và crawl staging.
7. Cấu hình URL Mapping để ghép hai cấu trúc URL.
8. Bật change detection cho title, description, H1, word count, internal links, structured data và content.
9. Xem danh sách URL added, missing, removed và changed.
10. Xuất báo cáo chi tiết và gán trạng thái xử lý.

Một số tính năng so sánh phụ thuộc phiên bản hoặc license của công cụ. Nếu không có chức năng compare, có thể xuất CSV từ hai lần crawl rồi join theo URL mapping trong spreadsheet hoặc hệ thống dữ liệu. [Screaming Frog – Crawl comparison](https://www.screamingfrog.co.uk/seo-spider/tutorials/how-to-compare-crawls/).

## 37. So sánh bằng spreadsheet hoặc dữ liệu tự động

Nếu dùng spreadsheet, mỗi dòng đại diện cho một URL pair.

Các cột có thể gồm:

- old_url
- new_url
- mapping_type
- old_status
- new_status
- old_title
- new_title
- title_changed
- old_meta_description
- new_meta_description
- old_h1
- new_h1
- old_canonical
- new_canonical
- old_robots
- new_robots
- old_content_length
- new_content_length
- content_similarity
- old_internal_links
- new_internal_links
- structured_data_changed
- hreflang_changed
- severity
- owner
- status

Có thể dùng công thức hoặc script để đánh dấu các giá trị khác nhau. Tuy nhiên, so sánh văn bản phải loại bỏ phần động và template lặp trước khi đánh giá similarity. Các URL chưa được ghép tự động cần được đưa vào danh sách review thủ công.

## 38. Kiểm thử thủ công các template và URL quan trọng

Crawl tự động không thay thế việc mở trang như người dùng.

Chọn các URL đại diện cho:

- Homepage.
- Category/listing.
- Product/detail.
- Article/blog.
- Landing page.
- Search/filter page.
- Pagination.
- Form/contact.
- Account/checkout nếu nằm trong phạm vi.
- Các trang đa ngôn ngữ.
- Trang có structured data hoặc media đặc biệt.

Với từng template, kiểm tra desktop và mobile, trạng thái tải, điều hướng, nội dung, hình ảnh, CTA, form và dữ liệu động. Ngoài mẫu đại diện, các URL có traffic/backlink cao vẫn cần được kiểm tra riêng.

## 39. Kiểm tra các URL không có mapping hoặc mapping bất thường

Các trường hợp sau cần được review:

- URL cũ không có URL mới.
- Nhiều URL cũ trỏ về cùng một URL mới.
- URL mới không có nguồn gốc hoặc không có nội dung.
- URL cũ redirect về homepage.
- URL mới bị redirect ngược về URL cũ.
- URL đích trả 404/5xx.
- URL đích có canonical sang trang khác.
- URL cũ quan trọng nhưng không có redirect hoặc quyết định gỡ bỏ.

Không redirect tất cả URL cũ về trang chủ. Google cảnh báo redirect hàng loạt đến một trang không liên quan có thể gây nhầm lẫn và bị xử lý như soft 404. Chỉ hợp nhất khi trang đích thực sự thay thế nội dung cũ. [Google Search Central – Start the site move](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes).

## 40. Chuẩn bị redirect test trước launch

Dù bài học tập trung crawl và so sánh nội dung, URL mapping cần được kiểm thử cùng redirect plan.

Với mỗi URL cũ:

- Redirect đến đúng URL mới tương đương.
- Ưu tiên permanent server-side redirects như 301 hoặc 308 khi chuyển vĩnh viễn.
- Tránh redirect chain.
- Không tạo redirect loop.
- Không redirect đến URL staging.
- Không redirect đến URL đích lỗi.
- Giữ nguyên hoặc xử lý query parameters theo quy tắc rõ ràng.
- Kiểm tra slash, protocol, hostname và casing.

Google khuyến nghị redirect trực tiếp đến URL đích cuối cùng, tránh chain; redirect nên giữ trong thời gian đủ dài, thường ít nhất một năm. [Google Search Central – Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/301-redirects) và [Site move guidance](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes).

## 41. Quy trình kiểm tra cuối trước thời điểm chuyển đổi

Một trình tự kiểm thử có thể thực hiện như sau:

1. Đóng băng nội dung và cấu hình migration trong thời gian kiểm thử.
2. Crawl website cũ và lưu baseline.
3. Crawl staging toàn bộ URL đã biết.
4. Ghép URL cũ và mới.
5. So sánh HTTP, indexability, metadata, nội dung và links.
6. Kiểm tra sitemap, robots, canonical, hreflang và structured data.
7. Kiểm tra rendering, mobile, media và analytics.
8. Sửa lỗi theo mức độ ưu tiên.
9. Crawl lại staging sau khi sửa.
10. Chạy lại báo cáo diff và xác nhận lỗi đã đóng.
11. Kiểm thử redirect mapping trong môi trường phù hợp.
12. Chốt Go/No-Go với các nhóm SEO, kỹ thuật, nội dung và vận hành.

Mỗi lần sửa cần có người chịu trách nhiệm và bằng chứng kiểm tra lại. Không đánh dấu PASS chỉ vì developer đã báo “đã sửa”.

## 42. Các việc cần thực hiện ngay khi launch

Khi chuyển website sang production:

- Mở quyền truy cập công khai trên domain production.
- Gỡ authentication staging khỏi production.
- Xóa noindex chỉ dành cho môi trường staging.
- Xác nhận robots.txt production không chặn trang cần index.
- Bật redirects từ URL cũ sang URL mới.
- Cập nhật canonical và hreflang theo URL production.
- Cập nhật internal links và sitemap.
- Kiểm tra HTTPS, DNS, TLS và CDN.
- Kiểm tra trang chủ và một số URL trọng yếu ngay sau khi chuyển.
- Kiểm tra analytics và conversion events.

Nếu domain thay đổi, Change of Address được dùng sau khi website đã được chuyển và redirects đã hoạt động, với điều kiện property cũ và mới đáp ứng yêu cầu xác minh. Công cụ này dành cho chuyển giữa domain hoặc subdomain; không dùng cho HTTP sang HTTPS, www sang non-www trong cùng domain hoặc thay đổi path nội bộ. [Search Console – Change of Address](https://support.google.com/webmasters/answer/9370220).

## 43. Giám sát sau migration

Sau launch, theo dõi website cũ và mới song song.

### Search Console

- Verify property cũ và mới.
- Submit sitemap mới.
- Theo dõi Page indexing và Sitemaps reports.
- Kiểm tra URL Inspection cho các URL quan trọng.
- Theo dõi clicks, impressions, CTR và query/page.
- Kiểm tra lỗi crawl, 404 và 5xx.
- Dùng Change of Address khi migration thuộc phạm vi công cụ.

### Analytics

- So sánh sessions trên domain cũ và mới.
- Kiểm tra landing pages.
- Theo dõi conversions, purchases và leads.
- Xác nhận attribution và cross-domain tracking.

### Server và crawler

- Theo dõi redirect requests.
- Kiểm tra Googlebot crawl.
- Xem server logs và lỗi 429/5xx.
- Theo dõi tải server và CDN.
- Crawl lại production để phát hiện URL mới, lỗi link và canonical sai.

Thông thường traffic ở website cũ giảm và website mới tăng trong quá trình chuyển đổi. Biến động tạm thời có thể xảy ra khi Google crawl và xử lý lại từng URL. Thời gian phụ thuộc số lượng URL, tốc độ server và khả năng crawl. Không có ngày hoàn tất cố định cho mọi website.

## 44. Các lỗi migration thường gặp

| Lỗi | Tác động | Cách phát hiện |
|---|---|---|
| Staging bị index | Nội dung staging cạnh tranh với production | Search Console, kiểm tra SERP |
| Noindex còn trên production | Trang không được index | Crawl và URL Inspection |
| Robots chặn thư mục quan trọng | Crawler không tải được nội dung | Robots tester và crawl |
| Canonical trỏ về domain cũ | Google nhận tín hiệu URL chuẩn sai | Crawl canonical report |
| Redirect sai đích | Người dùng và bot vào trang không liên quan | URL mapping và redirect crawl |
| Redirect chain | Tăng latency và phức tạp crawl | Redirect hops report |
| Sitemap chứa URL cũ/staging | Discovery không nhất quán | Sitemap crawl |
| Internal links còn URL cũ | Tăng redirect và crawl waste | Internal links report |
| Hreflang cũ | Người dùng vào sai ngôn ngữ/khu vực | Hreflang report |
| Nội dung bị rút gọn | Mất thông tin và khả năng đáp ứng intent | Content diff |
| Structured data bị mất | Có thể mất eligibility cho rich results | Schema validation |
| Analytics không chạy | Không đo được traffic/conversion đúng | DebugView/tag testing |
| Server quá tải | Crawl và trải nghiệm bị gián đoạn | Logs, monitoring, status codes |
| URL quan trọng bị bỏ sót | Mất traffic/backlink | Đối chiếu GSC, logs, CMS, backlinks |

## 45. Tình huống thực hành: title và H1 bị thay bằng tên website

Tình huống:

Một website có 1.200 bài hướng dẫn được chuyển sang CMS mới. Crawl staging cho thấy 1.050 trang có title giống nhau, chỉ chứa tên website. H1 của nhiều trang cũng bị thay bằng tên danh mục.

### Phân tích

Đây có thể là lỗi template hoặc field mapping trong CMS. Nội dung bài viết vẫn còn nhưng metadata không còn phản ánh chủ đề từng URL.

### Hành động

1. Xuất danh sách URL bị ảnh hưởng.
2. So sánh old title, new title, old H1 và new H1.
3. Kiểm tra template và mapping field.
4. Sửa quy tắc sinh title/H1.
5. Crawl lại toàn bộ nhóm trang.
6. Kiểm tra thủ công các template khác.
7. Chỉ đóng lỗi khi title/H1 được sinh đúng trên production build.

## 46. Tình huống thực hành: staging canonical trỏ về website cũ

Tình huống:

Website mới dùng hostname staging. Các trang trả 200 và nội dung đầy đủ, nhưng cấu hình canonical cuối cùng vẫn trỏ về domain production cũ.

### Phân tích

Cấu hình base URL hoặc canonical generator chưa được cập nhật theo migration. Một số staging có thể cố ý đặt canonical về website đang hoạt động để tránh tạo bản trùng trong lúc thử nghiệm; điều đó cần được ghi rõ như một ngoại lệ theo môi trường. Tuy nhiên, phải kiểm tra bản production build hoặc cấu hình URL cuối cùng để xác nhận canonical sẽ trỏ đến URL chuẩn trên domain mới. Nếu đưa nguyên canonical cũ lên production mới, Google có thể tiếp tục nhận tín hiệu ưu tiên URL cũ.

### Hành động

1. Xác định URL production mới dự kiến.
2. Kiểm tra canonical được tạo từ CMS hoặc template.
3. Cấu hình canonical theo hostname production mới.
4. Crawl lại staging với cấu hình production URL.
5. Kiểm tra canonical của từng URL quan trọng.
6. Sau launch, xác nhận self-canonical hoặc canonical dự kiến trên domain mới.

## 47. Tình huống thực hành: trang cũ không có URL mới

Tình huống:

Một URL hướng dẫn cũ có traffic và backlink nhưng không xuất hiện trong crawl staging. CMS export cho thấy trang đã bị loại khỏi cấu trúc mới.

### Phân tích

Có thể trang bị bỏ sót hoặc đã được hợp nhất. Cần kiểm tra nội dung mới có thay thế đúng nhu cầu cũ hay không.

### Hành động

1. Kiểm tra Search Console, analytics và backlink.
2. Xác định nội dung tương đương trên website mới.
3. Nếu có trang thay thế phù hợp, thêm mapping và redirect.
4. Nếu nội dung đã gỡ và không có thay thế, quyết định 404/410.
5. Cập nhật internal links và sitemap.
6. Kiểm tra URL sau khi mapping được bổ sung.

## 48. Tình huống thực hành: nội dung chính không render trên staging

Tình huống:

Crawler nhận HTTP 200 nhưng nội dung sản phẩm chỉ hiển thị khung trang. API cung cấp tên, giá và thông số sản phẩm trả lỗi xác thực.

### Phân tích

Staging có thể không được cấp quyền truy cập API hoặc môi trường render không có cookie/token phù hợp. Nội dung HTML ban đầu không chứa dữ liệu chính.

### Hành động

1. Kiểm tra HTML ban đầu và DOM sau render.
2. Xem JavaScript console và network requests.
3. Xác nhận API staging hoạt động.
4. Kiểm tra authentication và CORS.
5. Render lại bằng crawler sau khi sửa.
6. So sánh tên, giá và thông số với website cũ.
7. Kiểm tra trên mobile và production-like environment.

## 49. Tình huống thực hành: redirect hàng loạt về homepage

Tình huống:

Đội phát triển dùng một rule để redirect tất cả URL cũ không tìm thấy sang homepage mới.

### Phân tích

Người dùng từ một bài hướng dẫn hoặc sản phẩm cũ bị đưa về trang không liên quan. Google có thể xem nhiều trường hợp như soft 404; tín hiệu và trải nghiệm của từng trang không được chuyển đúng đích.

### Hành động

1. Xuất toàn bộ URL đang redirect về homepage.
2. Đối chiếu với URL mapping.
3. Tìm trang thay thế thực sự tương đương.
4. Tạo redirect 1:1 hoặc many-to-one khi nội dung được hợp nhất.
5. Giữ 404/410 cho nội dung đã gỡ mà không có thay thế.
6. Crawl lại toàn bộ redirect source và destination.

## 50. Mẫu báo cáo pre-launch crawl

Một báo cáo bàn giao nên có:

| Trường | Mô tả |
|---|---|
| Migration ID | Mã đợt migration |
| Crawl timestamp | Thời điểm crawl cũ và staging |
| Old property | Website cũ |
| New environment | Staging hoặc production-like |
| URL inventory | Số URL từ từng nguồn |
| Mapping coverage | Tỷ lệ URL cũ có mapping |
| Content changes | URL có thay đổi nội dung lớn |
| Metadata changes | Title, description, H1 |
| Indexability issues | Robots, noindex, canonical |
| Redirect issues | Wrong target, loop, chain |
| Internal link issues | Broken, old host, orphan |
| International issues | hreflang/language |
| Structured data | Missing, invalid, URL mismatch |
| Media/resource issues | Image, video, PDF, JS, CSS |
| Severity summary | Critical/High/Medium/Low |
| Go/No-Go | Kết luận ra mắt |
| Owners | Người chịu trách nhiệm |
| Retest evidence | Kết quả crawl sau khi sửa |

Báo cáo phải lưu được hai bản crawl và file URL mapping để sau này có thể so sánh với production sau launch.

## 51. Checklist tổng thể trước khi ra mắt

### URL inventory và mapping

- [ ] Đã thu thập URL từ crawl, sitemap, CMS, Search Console, analytics và logs.
- [ ] Đã xem xét URL có backlink.
- [ ] Mỗi URL quan trọng có mapping hoặc quyết định gỡ bỏ.
- [ ] Mapping 1:1, many-to-one và removed được phân loại.
- [ ] Không có URL quan trọng bị bỏ quên.
- [ ] URL staging và query parameters được xử lý đúng.

### Crawl và nội dung

- [ ] Đã crawl website cũ và staging.
- [ ] Dùng cùng cấu hình crawl.
- [ ] Crawler truy cập được staging bằng credentials hoặc allowlist.
- [ ] Đã crawl theo link và danh sách URL.
- [ ] Main content được render đầy đủ.
- [ ] Title, description, H1 và headings được đối chiếu.
- [ ] Nội dung chính và media không bị mất.
- [ ] Các template quan trọng được kiểm tra thủ công.

### Metadata và kỹ thuật

- [ ] Canonical đúng URL production mới.
- [ ] Robots và noindex đúng theo mục tiêu.
- [ ] Hreflang trỏ đến URL mới.
- [ ] Structured data hợp lệ và dữ liệu đúng.
- [ ] Internal links không trỏ về URL cũ/staging.
- [ ] Redirect mapping được kiểm thử.
- [ ] Không có redirect loop hoặc chain không cần thiết.
- [ ] Sitemap chỉ chứa URL chuẩn cần index.
- [ ] Robots.txt production đã được rà soát.
- [ ] CSS/JS và tài nguyên quan trọng tải được.

### Launch readiness

- [ ] Analytics và conversion tracking hoạt động.
- [ ] Mobile và template quan trọng đã QA.
- [ ] Server/CDN đủ khả năng chịu tải.
- [ ] Không còn lỗi Critical chưa xử lý.
- [ ] Lỗi còn lại có owner và thời hạn.
- [ ] Có kế hoạch rollback.
- [ ] Có lịch giám sát Search Console, analytics và logs.
- [ ] Có kế hoạch cập nhật internal/external links.

## 52. Kết luận

Crawl thử website mới và đối chiếu với bản cũ là bước kiểm soát trước migration giúp phát hiện URL bị bỏ sót, nội dung bị thay đổi, metadata sai, canonical/robots/hreflang không nhất quán, redirect lỗi và tài nguyên không thể tải. Quy trình cần bắt đầu bằng inventory URL từ nhiều nguồn, lập mapping từng URL, crawl website cũ và staging với cấu hình nhất quán, rồi so sánh HTTP, indexability, title, description, headings, main content, links, structured data và media. Các khác biệt phải được phân loại theo mức độ nghiêm trọng và đối chiếu với thay đổi đã được duyệt. Chỉ ra mắt khi URL quan trọng đã được mapping, lỗi nghiêm trọng được xử lý, production robots/canonical/sitemap/redirect đã sẵn sàng và analytics có thể đo đúng. Sau launch, tiếp tục theo dõi cả website cũ và mới trong Search Console, analytics và server logs; giữ redirect đủ lâu và cập nhật các liên kết quan trọng. Migration được kiểm soát tốt khi mỗi URL có quyết định rõ ràng, mỗi sai lệch có bằng chứng và mỗi lỗi đã sửa đều được crawl lại để xác nhận.

## Tài liệu tham khảo chính thức và hướng dẫn công cụ

- [Google Search Central – Site moves with URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes): chuẩn bị website mới, crawl/test, URL mapping, redirect, Search Console và monitoring.
- [Google Search Central – Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/301-redirects): loại redirect, permanent redirect và cách Google xử lý redirect.
- [Google Search Central – Canonicalization](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): tín hiệu canonical, redirect, sitemap và rel=canonical.
- [Google Search Central – Managing multi-regional and multilingual sites](https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites): URL riêng cho ngôn ngữ/khu vực và hreflang.
- [Google Search Console Help – Change of Address tool](https://support.google.com/webmasters/answer/9370220): phạm vi, điều kiện và giới hạn khi chuyển domain/subdomain.
- [Screaming Frog – How to crawl a staging website](https://www.screamingfrog.co.uk/seo-spider/tutorials/how-to-crawl-a-staging-website/): crawl staging có authentication, robots.txt và cấu hình crawler.
- [Screaming Frog – How to compare crawls](https://www.screamingfrog.co.uk/seo-spider/tutorials/how-to-compare-crawls/): crawl comparison, URL mapping và change detection.

*Các ví dụ URL và dữ liệu trong bài là giả định. Công cụ crawl có thể khác nhau về cách trích xuất, rendering và tính năng so sánh. Hãy lưu cấu hình crawl, thời điểm lấy dữ liệu và định nghĩa trường để kết quả old/new có thể so sánh nhất quán.*
