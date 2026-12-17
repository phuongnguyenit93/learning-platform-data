# Chạy crawl nghiệm thu ngay khi phát hành và đối chiếu lỗi với tiêu chí hoàn tác

Sau khi phát hành một đợt di chuyển website, nhóm SEO và kỹ thuật cần kiểm tra ngay website production để xác nhận các URL quan trọng hoạt động đúng như kế hoạch. Crawl nghiệm thu sau phát hành giúp phát hiện sớm các lỗi chỉ xuất hiện trên môi trường thật: redirect sai đích, trang quan trọng trả 404/5xx, robots.txt chặn nhầm, thẻ noindex còn sót, canonical trỏ về domain cũ, sitemap chứa URL cũ hoặc luồng chuyển đổi bị hỏng.

Một lần crawl chỉ có ý nghĩa khi được so sánh với baseline trước migration và với bản đồ URL cũ-mới đã phê duyệt. Nếu chỉ nhìn số lỗi tổng, nhóm có thể hoảng vì các URL cũ trả redirect hoặc các trang đã xóa trả 404 đúng chủ đích. Ngược lại, một lỗi nghiêm trọng trên toàn bộ template có thể bị che khuất giữa hàng nghìn URL hợp lệ.

Bài học này hướng dẫn chuẩn bị baseline, chạy crawl smoke ngay sau khi phát hành, kiểm tra tập URL ưu tiên và crawl toàn site, đối chiếu kết quả trước/sau, phân loại lỗi theo mức độ, thiết lập điều kiện rollback, quyết định rollback hay fix-forward và theo dõi sau khi website ổn định.

Sau bài học này, người học có thể:

- Xây dựng baseline crawl và bộ dữ liệu nghiệm thu trước migration.
- Chạy kiểm tra production ngay sau khi release.
- Chọn phạm vi crawl phù hợp với quy mô website và mức độ rủi ro.
- Kiểm tra URL cũ, URL mới, redirect, canonical, robots, noindex và sitemap.
- Phát hiện lỗi nội dung, rendering, internal links, hreflang, structured data và chuyển đổi.
- So sánh crawl trước/sau bằng URL mapping và các chỉ số nhất quán.
- Phân biệt lỗi có chủ đích với lỗi phát sinh ngoài dự kiến.
- Phân loại P0/P1/P2/P3 và gắn owner, thời hạn xử lý.
- Xây dựng rollback gates dựa trên tác động thực tế và baseline.
- Phân biệt tình huống phải rollback với tình huống nên fix-forward.
- Ghi nhận quyết định, thời điểm, bằng chứng và kết quả xác minh.
- Theo dõi Search Console, log, analytics và trải nghiệm người dùng sau release.

## 1. Crawl nghiệm thu sau phát hành là gì?

Crawl nghiệm thu (post-release acceptance crawl) là lần thu thập có kiểm soát trên website production ngay sau khi phiên bản migration được phát hành. Mục tiêu là xác nhận website đang trả nội dung, mã HTTP, chỉ thị crawl/index và liên kết theo thiết kế đã duyệt.

Khác với crawl kiểm tra trước launch trên staging, crawl nghiệm thu chạy trên hostname, CDN, server, cấu hình robots và dữ liệu đang phục vụ người dùng thật. Vì vậy, nó có thể phát hiện các vấn đề chỉ xuất hiện sau khi bật DNS, proxy, cache, redirect hoặc cấu hình production.

### Crawl nghiệm thu cần trả lời năm câu hỏi

1. Người dùng có mở được các trang và luồng quan trọng không?
2. URL cũ có dẫn đến đúng URL mới hoặc trả trạng thái gỡ bỏ đã dự kiến không?
3. URL mới có trả 200, có thể crawl/index và tự khai báo canonical đúng không?
4. Internal links, sitemap, hreflang và tài nguyên có trỏ đến cấu trúc mới không?
5. Có lỗi diện rộng đủ nghiêm trọng để dừng release hoặc kích hoạt rollback không?

### Crawl không thay thế kiểm thử chức năng

Crawler có thể phát hiện trang checkout trả 404 hoặc nút liên kết sai, nhưng không thể tự xác nhận toàn bộ thanh toán, đăng nhập, gửi form, tính phí vận chuyển hoặc tích hợp CRM. Các luồng này cần smoke test chức năng riêng, có kết quả được ghi vào cùng biên bản nghiệm thu.

### Crawl không chứng minh Google đã index

Crawl nghiệm thu kiểm tra trạng thái website tại thời điểm chạy. Google cần thời gian để crawl lại, xử lý redirect, canonical và cập nhật chỉ mục. Không dùng kết quả crawler của bên thứ ba thay cho dữ liệu Google Search Console.

## 2. Phân biệt baseline, pre-launch crawl và post-release crawl

Ba lần kiểm tra có vai trò khác nhau:

| Lần kiểm tra | Thời điểm | Mục đích |
|---|---|---|
| Baseline crawl | Trước migration trên website hiện tại | Ghi lại trạng thái URL, nội dung, liên kết, indexability và lỗi đang tồn tại |
| Pre-launch crawl | Trên staging hoặc môi trường chuẩn bị phát hành | Kiểm tra bản mới trước khi mở production |
| Post-release acceptance crawl | Ngay sau khi release trên production | Xác nhận cấu hình thực tế và so sánh với baseline/mapping |

### Không dùng staging làm baseline

Staging có thể khác production về robots.txt, xác thực, dữ liệu, CDN, redirect và tài nguyên. Baseline cần phản ánh website cũ đang phục vụ người dùng và công cụ tìm kiếm.

### Giữ cùng cấu hình crawl

Để so sánh có ý nghĩa, hãy giữ nhất quán:

- Crawler và phiên bản phần mềm.
- User-agent và chế độ render JavaScript.
- Cấu hình robots.txt.
- Giới hạn tốc độ, số kết nối và timeout.
- Phạm vi hostname và protocol.
- Danh sách URL đầu vào và quy tắc loại trừ.
- Cách chuẩn hóa URL và xử lý query parameters.

Nếu buộc phải thay đổi cấu hình, ghi rõ thay đổi để không nhầm khác biệt do công cụ với khác biệt do migration.

## 3. Xác định loại migration và phạm vi nghiệm thu

Mức độ kiểm tra phụ thuộc loại thay đổi.

### Đổi domain hoặc subdomain

Ví dụ chuyển từ old.example.com sang www.example.com, hoặc từ example.com sang domain mới. Cần kiểm tra DNS, TLS, hostname variants, URL mapping, redirect và Search Console properties.

### Chuyển HTTP sang HTTPS hoặc thay hostname chuẩn

Kiểm tra redirect từ HTTP sang HTTPS, www/non-www, chứng chỉ TLS, canonical, internal links, sitemap và tài nguyên mixed content.

### Thay cấu trúc URL hoặc CMS

Kiểm tra mapping từng URL cũ-mới, redirect, routing, template, canonical, pagination, filter, media và dữ liệu structured data.

### Thay thiết kế hoặc frontend

Ngay cả khi URL không đổi, cần kiểm tra nội dung chính, heading, internal links, rendered HTML, JavaScript, metadata, structured data và luồng chuyển đổi.

### Di chuyển một phần website

Nếu chỉ chuyển một thư mục hoặc nhóm nội dung, phạm vi crawl cần bao gồm:

- Phần đã chuyển.
- Phần chưa chuyển nhưng có liên kết với phần đó.
- URL cũ trong vùng chuyển.
- URL mới và các trang điều hướng đến chúng.

Không chỉ crawl thư mục mới nếu migration có thể ảnh hưởng điều hướng, canonical hoặc template dùng chung toàn website.

## 4. Chuẩn bị baseline trước khi phát hành

Không thể đối chiếu lỗi với tiêu chí rollback nếu chưa biết website cũ đang hoạt động ra sao.

### Thu thập URL inventory

Kết hợp các nguồn:

- Crawl toàn bộ website hiện tại.
- XML sitemap.
- CMS hoặc cơ sở dữ liệu URL đã publish.
- Search Console: trang được index, trang có impressions/clicks và trang nhận backlink.
- Analytics: landing pages có traffic hoặc chuyển đổi.
- Server logs: URL được người dùng và crawler truy cập.
- Danh sách URL quan trọng do business owner cung cấp.

### Lưu kết quả baseline

Với mỗi URL, lưu tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| Old URL | URL trước migration |
| HTTP status | Mã phản hồi hiện tại |
| Final URL | URL cuối sau redirect nếu có |
| Indexability | Có thể index hay bị noindex/blocked |
| Canonical | URL canonical khai báo |
| Title/H1 | Nội dung nhận diện trang |
| Content type | Product, category, article, location... |
| Crawl depth | Số bước từ trang bắt đầu |
| Inlinks | Số internal links trỏ đến URL |
| Sitemap | URL có nằm trong sitemap không |
| Organic/referral value | Traffic, impressions, conversions hoặc backlink quan trọng |

### Ghi nhận lỗi đã tồn tại

Không phải mọi lỗi xuất hiện sau migration đều do migration gây ra. Ghi riêng:

- 404 đã tồn tại trước release.
- Redirect cũ đã có từ lâu.
- Trang noindex có chủ đích.
- URL trùng lặp hoặc tham số không cần index.
- Lỗi tài nguyên hoặc structured data đã tồn tại.

Baseline giúp tránh quy lỗi cũ cho bản phát hành mới và giúp tập trung vào lỗi phát sinh hoặc tăng mạnh sau release.

## 5. Chuẩn bị URL mapping và bộ URL nghiệm thu

URL mapping là cầu nối giữa crawl trước và sau migration.

### Một dòng mapping nên có

| Trường | Ví dụ |
|---|---|
| old_url | https://old.example.com/guide-a/ |
| new_url | https://www.example.com/guides/guide-a/ |
| expected_action | 301 |
| content_match | Equivalent |
| priority | Critical |
| owner | SEO/Engineering |
| verified | Pending |

### Không phải URL cũ nào cũng cần redirect

Phân loại URL cũ thành:

- Chuyển sang URL mới tương đương: 301/308.
- Hợp nhất vào một trang mới có cùng mục đích: redirect đến trang hợp nhất.
- Đã xóa và không có thay thế: 404/410.
- Không còn được dùng nhưng vẫn có giá trị người dùng: xem xét trang thay thế thực sự phù hợp.
- URL sai hoặc chưa từng tồn tại: giữ trạng thái không tìm thấy hợp lệ.

Không redirect hàng loạt URL không liên quan về trang chủ. Google cảnh báo cách này có thể gây nhầm lẫn cho người dùng và bị xử lý như soft 404.

### Chọn bộ URL nghiệm thu

Tạo ít nhất ba nhóm:

1. Critical URLs: trang chủ, trang sản phẩm/dịch vụ chủ lực, danh mục quan trọng, landing page có chuyển đổi.
2. Representative URLs: mẫu đại diện cho từng template, thư mục, locale, loại nội dung và pattern URL.
3. Legacy URLs: URL cũ có traffic, backlink, impressions hoặc nằm trong mapping.

Với website lớn, bắt đầu bằng critical set và các mẫu theo template ngay khi release, sau đó chạy full crawl theo tốc độ an toàn.

## 6. Thiết lập crawl production an toàn

Production là hệ thống đang phục vụ người dùng. Crawl nghiệm thu phải đủ nhanh để phát hiện lỗi nhưng không tạo tải bất thường.

### Kiểm tra trước khi chạy

- Hostname mới phân giải DNS đúng.
- TLS certificate hợp lệ và không hết hạn.
- Production đã mở cho crawler kiểm tra được phép.
- Không còn xác thực staging hoặc mật khẩu tạm.
- Robots.txt đang là bản dự kiến cho production.
- Crawler được phép đi qua CDN/WAF.
- Có giới hạn tốc độ và số kết nối phù hợp.
- Có đầu mối hạ tầng theo dõi CPU, memory, request rate và lỗi server.

### Giữ user-agent nhất quán

Dùng cùng user-agent giữa baseline và post-release để so sánh. Nếu cần kiểm tra phản hồi dành cho Googlebot, hãy thực hiện riêng và xác minh Googlebot thật qua phương pháp xác minh của Google; thay user-agent thành chuỗi Googlebot không biến crawler bên thứ ba thành Googlebot.

### Không chạy quá tải

Với website lớn:

- Bắt đầu với danh sách critical URLs.
- Giới hạn concurrency và request rate.
- Theo dõi 429, 5xx, latency và tài nguyên máy chủ.
- Dừng hoặc giảm tốc độ nếu hệ thống có dấu hiệu quá tải.
- Chia crawl theo thư mục hoặc sitemap khi cần.

### Ghi lại cấu hình

Lưu tên crawler, phiên bản, user-agent, render mode, tốc độ, timeout, phạm vi, thời điểm bắt đầu/kết thúc và người vận hành. Đây là dữ liệu cần thiết để tái hiện kết quả.

## 7. Lịch nghiệm thu ngay sau release

Thời gian thực tế tùy quy mô website, nhưng nên xác định thứ tự kiểm tra trước khi mở release.

| Giai đoạn | Thời điểm gợi ý | Việc cần làm |
|---|---|---|
| Smoke test | 0-10 phút | Kiểm tra DNS/TLS, trang chủ, critical URLs, redirect và các luồng chuyển đổi chính |
| Critical crawl | 10-30 phút | Crawl URL ưu tiên, URL mapping quan trọng và các template chính |
| Representative crawl | 30-90 phút | Crawl mẫu đủ các thư mục, locale, loại trang và pattern |
| Full crawl | Sau smoke test, theo tốc độ an toàn | Crawl toàn bộ phạm vi production hoặc từng phần |
| Recheck | Sau khi sửa lỗi | Crawl lại các URL và nhóm chịu ảnh hưởng |

Các mốc trên là ví dụ lập kế hoạch, không phải thời hạn bắt buộc. Website lớn có thể cần chạy full crawl trong nhiều giờ; không trì hoãn kiểm tra critical URLs chỉ vì full crawl chưa hoàn tất.

### Một người điều phối quyết định

Chỉ định người điều phối release có quyền:

- Tiếp tục rollout.
- Tạm dừng rollout.
- Yêu cầu fix-forward.
- Kích hoạt rollback theo runbook đã phê duyệt.

SEO, engineering, product và operations cần cùng nhìn một bảng lỗi và cùng tiêu chí quyết định.

## 8. Các hạng mục phải kiểm tra trong crawl nghiệm thu

Không chỉ đếm mã HTTP. Một trang có thể trả 200 nhưng vẫn bị noindex, canonical sai hoặc render thiếu nội dung. Hãy kiểm tra nhiều lớp tín hiệu.

### HTTP status và khả năng truy cập

- URL mới quan trọng trả 200.
- URL cũ có mapping trả đúng 301/308 hoặc trạng thái đã dự kiến.
- Không có redirect loop.
- Không có 5xx hoặc timeout ngoài baseline.
- Không có 403/401 ngoài dự kiến.
- URL đã xóa thật trả 404/410.

### Indexability

- Trang quan trọng không có noindex ngoài dự kiến.
- X-Robots-Tag không chặn nhầm.
- Robots.txt cho phép crawl các trang cần index.
- Canonical trỏ đến URL mới chuẩn.
- Trang không canonical về domain cũ hoặc môi trường staging.

### Nội dung và template

- Title, H1 và nội dung chính được giữ hoặc thay đổi đúng kế hoạch.
- Không có template rỗng hoặc nội dung placeholder.
- Ngôn ngữ và locale đúng.
- Phân trang, filter và trang danh mục hoạt động theo thiết kế.
- Nội dung quan trọng không bị ẩn khỏi rendered HTML ngoài dự kiến.

### Liên kết và điều hướng

- Internal links trỏ trực tiếp đến URL mới.
- Breadcrumb và navigation không còn trỏ đến URL cũ.
- Không có link nội bộ đến 404.
- Link trong nội dung, footer và menu không bị mất.
- Anchor text và đích liên kết phù hợp.

### Tín hiệu đa ngôn ngữ và dữ liệu có cấu trúc

- Hreflang dùng URL mới và có return links.
- Canonical không mâu thuẫn với alternate.
- Structured data không chứa domain hoặc URL cũ.
- Image/video URLs và metadata được cập nhật khi có thay đổi.

### Sitemap và robots.txt

- Sitemap chỉ chứa URL canonical mới, trả 200 và có thể index.
- Không còn URL staging hoặc URL cũ trong sitemap mới.
- Robots.txt trỏ đúng sitemap.
- Không có rule chặn toàn site hoặc thư mục quan trọng.

### Tài nguyên và hiệu năng

- CSS, JavaScript, ảnh và font tải được.
- Không có mixed content sau khi chuyển HTTPS.
- Không có lỗi JavaScript làm mất nội dung hoặc chức năng.
- Response time và tải máy chủ không vượt ngưỡng vận hành đã thống nhất.

### Chức năng kinh doanh

Kiểm tra thủ công hoặc bằng test tự động:

- Tìm kiếm nội bộ.
- Đăng nhập và đăng ký.
- Gửi form liên hệ hoặc yêu cầu tư vấn.
- Thêm giỏ hàng và checkout.
- Thanh toán ở môi trường phù hợp.
- Đăng ký newsletter.
- Theo dõi event và conversion.

## 9. Kiểm tra URL cũ và redirect mapping

Đây thường là hạng mục có rủi ro cao nhất khi URL thay đổi.

### Kiểm tra từng nhóm mapping

Với mỗi URL cũ:

1. Gửi request đến URL cũ.
2. Ghi mã HTTP và Location header.
3. Theo dõi từng bước redirect.
4. Xác nhận URL cuối là URL đã định trong mapping.
5. Xác nhận URL cuối trả 200.
6. So sánh nội dung và mục đích với trang cũ.
7. Xác nhận canonical của trang cuối tự tham chiếu hoặc đúng canonical đã định.

### Phân loại kết quả

| Kết quả | Đánh giá |
|---|---|
| 301/308 đến đúng URL mới, URL mới trả 200 | PASS |
| 301/308 đến trang không liên quan | FAIL |
| Redirect đến URL mới nhưng URL mới trả 404/5xx | FAIL |
| Redirect loop | FAIL nghiêm trọng |
| URL cũ trả 404 dù mapping yêu cầu chuyển | FAIL |
| URL cũ trả 404/410 và mapping xác nhận đã xóa không thay thế | PASS |
| URL cũ redirect nhiều bước nhưng cuối cùng đúng | Cần rút ngắn, đánh giá mức độ |

### Ưu tiên redirect server-side

Google khuyến nghị permanent server-side redirects như 301 hoặc 308 khi URL đã chuyển vĩnh viễn. Nên đưa URL cũ thẳng đến URL cuối thay vì tạo nhiều bước trung gian.

### Không chỉ kiểm tra URL trong sitemap

Backlink, lịch sử traffic, internal links cũ và các URL đã biết từ Search Console có thể tạo ra truy cập đến những URL không còn nằm trong sitemap. Bộ kiểm tra cần bao gồm danh sách legacy URLs có giá trị.

## 10. Kiểm tra canonical, robots và noindex trên URL mới

URL mới có thể trả 200 nhưng không đủ điều kiện được index.

### Canonical

Với trang được chuyển sang URL mới và cần index:

- Canonical nên trỏ đến URL mới chuẩn.
- Không trỏ ngược về URL cũ.
- Không trỏ sang domain staging.
- Không trỏ tất cả trang về trang chủ.
- Các phiên bản locale cần canonical và hreflang nhất quán.

### Robots.txt

Kiểm tra:

- File robots.txt production có truy cập được không?
- Có rule Disallow rộng hơn dự kiến không?
- Rule staging đã được gỡ chưa?
- URL tài nguyên cần render có bị chặn không?
- Sitemap được khai báo đúng chưa?

### Meta robots và X-Robots-Tag

Kiểm tra cả HTML và response headers. Một template hoặc middleware có thể thêm noindex dù meta robots trong HTML đã đúng.

### Điều kiện nghiệm thu

Mọi URL canonical thuộc nhóm critical phải:

- Crawl được.
- Trả nội dung hợp lệ.
- Không bị noindex ngoài dự kiến.
- Có canonical đúng.
- Không bị chặn bởi robots.txt.

Nếu một nhóm URL không cần index, trạng thái noindex hoặc robots cần được ghi rõ trong expected state để tránh đánh dấu nhầm lỗi.

## 11. Kiểm tra sitemap và discovery

Sitemap mới giúp Google phát hiện URL sau migration, nhưng không bảo đảm mọi URL sẽ được index.

### Kiểm tra sitemap mới

- Chỉ có URL mới canonical.
- URL trả 200.
- Không có URL redirect.
- Không có URL 404/410.
- Không có noindex hoặc URL bị robots chặn.
- Không có URL staging, preview hoặc tham số không cần index.
- lastmod phản ánh cập nhật thực tế.

### Kiểm tra sitemap cũ

Trong giai đoạn chuyển đổi, sitemap cũ có thể vẫn được dùng để theo dõi việc chuyển URL. Search Console có thể báo URL cũ redirect; đây là điều có thể dự kiến khi migration. Không giữ sitemap cũ vô thời hạn như sitemap chính của website mới.

### Kiểm tra robots.txt

Đảm bảo robots.txt của domain mới khai báo sitemap mới. Nếu website cũ còn phục vụ redirect, không chặn toàn bộ domain cũ trước khi Google và người dùng có thể theo redirect.

## 12. Kiểm tra internal links và điều hướng

Sau migration, trang mới không nên phụ thuộc vào redirect cho các liên kết nội bộ mà website có thể cập nhật trực tiếp.

### Crawl các nhóm link

- Header và footer.
- Navigation chính.
- Breadcrumb.
- Related content.
- Links trong nội dung.
- Product/category links.
- Pagination.
- Language selector.
- CTA và link đến form.

### Chỉ số cần so sánh

- Số internal links trỏ đến URL cũ.
- Số link nội bộ đến 3xx.
- Số link nội bộ đến 4xx/5xx.
- Trang mồ côi hoặc tăng crawl depth bất thường.
- Số trang quan trọng mất inlinks.

### Hành động

Thay link nội bộ bằng URL mới trực tiếp. Redirect vẫn cần duy trì để xử lý backlink và người dùng truy cập URL cũ, nhưng không nên để navigation của website mới liên tục đi qua redirect.

## 13. Kiểm tra hreflang và phiên bản locale

Nếu migration có website đa ngôn ngữ hoặc đa thị trường, cần kiểm tra hreflang như một phần nghiệm thu.

- Mỗi URL locale trỏ đến URL mới chuẩn.
- Mỗi phiên bản có self-reference.
- Các phiên bản có return links.
- Tập alternate nhất quán trong cùng cluster.
- x-default trỏ đến fallback hợp lệ nếu được dùng.
- Không còn URL locale cũ hoặc hostname staging.
- Canonical của từng phiên bản không mâu thuẫn với hreflang.

### Lỗi phổ biến

- Chỉ đổi URL tiếng Việt nhưng quên URL tiếng Anh.
- Hreflang trên trang mới vẫn trỏ domain cũ.
- Trang en-GB trỏ đến URL redirect của phiên bản cũ.
- Thiếu return link sau khi một locale được chuyển riêng.
- x-default vẫn trỏ về language selector cũ đã bị xóa.

## 14. Kiểm tra rendering, JavaScript và tài nguyên

Một crawl chỉ đọc HTML ban đầu có thể không phát hiện nội dung bị mất sau khi JavaScript render.

### So sánh HTML và rendered DOM

Với các template phụ thuộc JavaScript:

- Crawl ở chế độ render phù hợp.
- So sánh title, H1 và nội dung chính.
- Kiểm tra link được tạo sau render.
- Kiểm tra nội dung không bị thay bằng loading placeholder.
- Xác nhận dữ liệu quan trọng không chỉ có trong event phía client.

### Kiểm tra tài nguyên

- CSS và JavaScript không trả 404/403.
- Ảnh quan trọng không bị mất hoặc trỏ URL cũ.
- Font và API cần thiết tải được.
- Không có mixed content khi chuyển HTTPS.
- Không có lỗi CORS hoặc CSP ngoài dự kiến.

### Khi nào cần rollback?

Nếu JavaScript lỗi khiến phần lớn trang quan trọng trắng, mất nội dung hoặc không thể dùng, đây có thể là lỗi nghiêm trọng. Nếu chỉ một widget không thiết yếu bị lỗi và có thể tắt hoặc sửa nhanh, fix-forward thường phù hợp hơn.

## 15. Kiểm tra structured data và metadata

Migration có thể làm structured data tiếp tục dùng URL cũ hoặc mất các trường quan trọng.

### Kiểm tra

- URL trong JSON-LD dùng domain và path mới.
- Breadcrumb item trỏ đến URL chuẩn.
- Product, Article, Organization và LocalBusiness có dữ liệu phù hợp.
- Logo, image và sameAs không trỏ đến tài nguyên đã xóa.
- Không có duplicate ID hoặc lỗi cú pháp.
- Metadata title, description, Open Graph và canonical nhất quán.

### Phân loại lỗi

Lỗi structured data không phải lúc nào cũng là lý do rollback. Nếu trang vẫn hoạt động, canonical đúng và chỉ một trường schema bị thiếu, có thể xử lý sau release. Nếu schema hỏng do template khiến toàn bộ sản phẩm hoặc bài viết mất thông tin thiết yếu trong trải nghiệm, cần đánh giá mức độ theo nhóm trang.

## 16. Kiểm tra analytics và luồng chuyển đổi

Một website có thể crawl tốt nhưng mất khả năng đo lường hoặc tạo doanh thu.

### Analytics

- Tag hoặc container mới được tải.
- Pageview không bị gửi hai lần.
- Hostname và page path được ghi nhận đúng.
- Cross-domain measurement hoạt động nếu có.
- Consent mode và cookie banner theo đúng cấu hình.
- Không có dữ liệu staging trộn vào production.

### Conversion events

Kiểm tra các sự kiện quan trọng:

- Form submit.
- Lead confirmation.
- Add to cart.
- Begin checkout.
- Purchase hoặc payment confirmation.
- Phone/email click nếu được theo dõi.

### Kiểm tra end-to-end

Thực hiện một giao dịch hoặc lead test có kiểm soát. Xác nhận dữ liệu xuất hiện ở hệ thống nhận lead hoặc order, không chỉ ở giao diện trình duyệt.

### Lưu ý khi so sánh

Không so sánh doanh thu theo phút trước và sau release nếu lưu lượng thấp hoặc có yếu tố giờ trong ngày. Hãy xác nhận tracking kỹ thuật ngay, sau đó phân tích conversion theo cửa sổ thời gian phù hợp.

## 17. Đối chiếu crawl trước và sau migration

So sánh cần dựa trên cùng một tập URL hoặc mapping tương ứng, không chỉ so tổng số URL crawl được.

### Chuẩn hóa dữ liệu

Trước khi diff:

- Chuẩn hóa host, protocol và URL encoding.
- Xử lý trailing slash theo quy tắc website.
- Tách query parameters có ý nghĩa khỏi tracking parameters.
- Giữ cả old URL và new URL để kiểm tra mapping.
- Không gộp các URL thực sự là trang khác nhau.

### Các chỉ số nên so sánh

| Nhóm | Chỉ số |
|---|---|
| URL mapping | Tỷ lệ URL cũ có expected action và URL đích đúng |
| HTTP | Tỷ lệ 200, 3xx, 4xx, 5xx ngoài dự kiến |
| Redirect | Tỷ lệ redirect đúng đích, số hop, loop |
| Indexability | Số URL critical bị noindex hoặc robots block |
| Canonical | Tỷ lệ URL mới tự canonical đúng |
| Internal links | Số link còn trỏ URL cũ hoặc URL lỗi |
| Sitemap | Số URL redirect, lỗi hoặc non-canonical trong sitemap mới |
| Content | Thay đổi title, H1, nội dung chính và template |
| Performance | TTFB/response time và lỗi tải tài nguyên |
| Conversion | Sự kiện và hành trình quan trọng hoạt động |

### Tính tỷ lệ mapping thành công

Với nhóm URL cũ được kỳ vọng redirect:

~~~text
Redirect success rate =
Số URL redirect đến đúng URL cuối và trả trạng thái mong đợi
/ Tổng số URL trong nhóm được kỳ vọng redirect
* 100%
~~~

Ví dụ: có 2.000 URL cũ được kỳ vọng redirect, trong đó 1.960 URL đến đúng đích và 200 ở URL cuối. Tỷ lệ thành công là 98%. Hai mươi URL còn lại phải được phân loại theo nguyên nhân như sai mapping, URL đích 404, redirect loop hoặc lỗi máy chủ.

Không đưa URL được dự kiến trả 404/410 vào mẫu số redirect success rate. Theo dõi riêng tỷ lệ expected-status pass của nhóm URL đã xóa.

### So sánh theo nhóm

Gom kết quả theo:

- Template.
- Thư mục.
- Locale.
- Loại thiết bị hoặc render mode.
- Hostname.
- Nhóm URL cũ-mới.
- Mức độ quan trọng.

Một lỗi xảy ra trên toàn template cần được xử lý ở template; không tạo hàng trăm ticket riêng cho từng URL nếu cùng nguyên nhân.

## 18. Phân loại mức độ lỗi sau release

Mỗi lỗi cần có severity, phạm vi, tác động, owner và thời hạn xử lý. Dùng cùng một hệ thống phân loại để SEO, developer và operations không đánh giá một lỗi theo những tiêu chuẩn khác nhau.

### P0 — Critical: dừng rollout hoặc kích hoạt rollback

Lỗi làm website hoặc chức năng cốt lõi không thể phục vụ người dùng, hoặc gây rủi ro diện rộng cho khả năng crawl/index:

- Domain production không truy cập được, DNS/TLS lỗi diện rộng.
- Phần lớn trang quan trọng trả 5xx hoặc timeout kéo dài.
- Redirect loop hoặc redirect sai khiến người dùng không thể đến nội dung chính.
- Robots.txt hoặc noindex chặn nhầm toàn bộ website hay phần lớn URL canonical quan trọng.
- Template phát hành khiến phần lớn trang quan trọng trả nội dung rỗng hoặc lỗi.
- Checkout, thanh toán, gửi lead hoặc đăng nhập cốt lõi bị hỏng diện rộng.
- Canonical hoặc redirect toàn site trỏ về hostname sai, staging hoặc domain không thuộc quyền kiểm soát.

### P1 — High: sửa ngay, thường ưu tiên fix-forward

Lỗi ảnh hưởng một nhóm quan trọng nhưng website vẫn hoạt động:

- Một template sản phẩm/dịch vụ trả 404 hoặc noindex ngoài dự kiến.
- Một cụm URL cũ có traffic hoặc backlink redirect sai.
- Sitemap mới chứa nhiều URL lỗi hoặc URL không canonical.
- Một locale quan trọng thiếu hreflang hoặc canonical sai.
- Internal links của một thư mục lớn vẫn trỏ đến URL cũ.
- Một luồng chuyển đổi phụ bị lỗi nhưng có phương án thay thế.

### P2 — Medium: xử lý trong đợt sửa kế tiếp

- Metadata thiếu ở một số trang.
- Structured data có lỗi không làm hỏng nội dung hoặc chức năng.
- Một số internal links không quan trọng đi qua redirect.
- Một nhóm ảnh phụ tải chậm hoặc thiếu.
- Một số URL ít giá trị chưa được đưa vào sitemap đúng cách.

### P3 — Low: ghi backlog

- Khác biệt nhỏ về thứ tự heading hoặc metadata không ảnh hưởng mục đích.
- Một vài URL cũ ít giá trị còn được tham chiếu ở trang bên ngoài.
- Cải thiện hiệu năng nhỏ không tạo regression đáng kể.
- Lỗi hiển thị không ảnh hưởng khả năng đọc hoặc hoàn thành tác vụ.

### Severity không chỉ dựa vào số URL

Một lỗi noindex trên 10 landing pages tạo doanh thu có thể nghiêm trọng hơn 10.000 URL filter vốn không cần index. Hãy xét mức độ quan trọng, phạm vi, khả năng tái hiện, tác động người dùng và khả năng khôi phục.

## 19. Thiết lập rollback gates trước ngày phát hành

Rollback gate là điều kiện đã thống nhất trước release để quyết định tiếp tục, tạm dừng hoặc quay lại phiên bản trước. Không nên nghĩ ra tiêu chí trong lúc sự cố đang diễn ra.

### Gate 1 — Availability

- DNS và TLS hoạt động trên hostname production.
- Trang chủ và critical URLs trả phản hồi hợp lệ.
- Không có lỗi 5xx diện rộng hoặc timeout kéo dài.
- Hạ tầng chịu được lưu lượng người dùng và crawl.

### Gate 2 — URL migration

- Critical old URLs có expected action rõ ràng.
- URL cũ chuyển đến đúng URL mới hoặc trả 404/410 theo mapping.
- Không có redirect loop.
- URL đích mới trả 200 và có nội dung tương đương.
- Không có redirect hàng loạt đến trang chủ hoặc trang không liên quan.

### Gate 3 — Crawl và indexability

- Critical new URLs crawl được.
- Không có noindex hoặc robots block ngoài dự kiến.
- Canonical trên trang mới dùng URL chuẩn.
- Sitemap mới không chứa lỗi diện rộng.
- Các locale quan trọng không trỏ về URL cũ hoặc staging.

### Gate 4 — Nội dung và trải nghiệm

- Trang quan trọng hiển thị nội dung chính.
- Menu, navigation và breadcrumb hoạt động.
- Form, checkout, đăng nhập và các hành trình trọng yếu đạt smoke test.
- Không có lỗi JavaScript diện rộng làm trang trắng hoặc mất nội dung.

### Gate 5 — Đo lường và vận hành

- Analytics ghi nhận pageview đúng.
- Conversion events chính được gửi.
- Log máy chủ và alert hoạt động.
- Có người trực và quyền truy cập runbook.
- Có bản phát hành trước đó và cấu hình có thể khôi phục.

Nếu một gate P0 thất bại, không tiếp tục mở rộng rollout cho đến khi incident commander quyết định fix-forward hoặc rollback.

## 20. Chọn ngưỡng số để quyết định

Không có một tỷ lệ lỗi chung do Google quy định để bắt buộc rollback mọi migration. Ngưỡng phải dựa trên baseline, quy mô, loại website, độ quan trọng của URL và khả năng chịu lỗi của hệ thống.

### Ví dụ ngưỡng nội bộ

Bảng dưới đây chỉ là mẫu để nhóm dự án hiệu chỉnh và phê duyệt trước release:

| Chỉ số | Điều kiện nghiệm thu ví dụ | Hành động nếu vượt ngưỡng |
|---|---|---|
| Critical URLs trả 200 hoặc expected status | 100% | Dừng rollout; xử lý P0/P1 |
| Critical URLs bị noindex/robots block ngoài dự kiến | 0 | P0 nếu diện rộng hoặc ảnh hưởng template quan trọng |
| Critical redirects đúng mapping | 100% | Dừng rollout; sửa redirect hoặc rollback |
| Redirect loop trên URL quan trọng | 0 | P0 |
| 5xx trên critical set | 0 trong hai lần kiểm tra liên tiếp | P0 nếu không khắc phục tức thời |
| URL mapping lỗi trong toàn bộ tập ưu tiên | Ví dụ dưới 0,5% và không có URL P0 | Vượt ngưỡng thì dừng rollout và phân tích |
| Core conversion flows | 100% smoke tests pass | P0 nếu checkout/lead chính bị hỏng |
| Internal links đến old URL | Giảm theo mục tiêu đã định; không còn ở navigation/critical templates | P1 nếu ảnh hưởng diện rộng |

Các con số như 0,5% là ngưỡng nội bộ minh họa, không phải tiêu chuẩn Google. Nếu website nhỏ, một URL lỗi có thể là toàn bộ landing page tạo doanh thu; nếu website lớn, tỷ lệ thấp vẫn có thể tương ứng hàng nghìn URL. Luôn kết hợp tỷ lệ với danh sách URL critical và tác động thực tế.

### Dùng baseline để xác định regression

So sánh:

- Số lỗi mới sau release.
- Số lỗi đã có từ baseline.
- Tỷ lệ lỗi theo cùng nhóm URL.
- Tác động đến URL có traffic, backlink và chuyển đổi.
- Sự khác biệt giữa các template và hostname.

Không đặt rollback gate dựa trên số 404 tổng nếu nhiều URL cũ được dự kiến trả redirect hoặc 404/410.

### Đặt thời gian quan sát

Với lỗi có thể gián đoạn, kiểm tra lại sau một khoảng ngắn để loại trừ lỗi mạng tạm thời. Tuy nhiên, không chờ hai lần kiểm tra nếu P0 đã rõ ràng, ví dụ toàn bộ domain không truy cập được hoặc checkout ngừng hoạt động.

## 21. Khi nào rollback và khi nào fix-forward?

Rollback và fix-forward là hai cách khôi phục khác nhau.

### Rollback

Quay lại phiên bản code, cấu hình hoặc routing trước release khi thay đổi mới gây ra lỗi nghiêm trọng và bản trước có thể khôi phục an toàn.

Phù hợp khi:

- Release làm toàn site không hoạt động.
- Một thay đổi cấu hình gây noindex/robots block diện rộng và không thể sửa an toàn trong thời gian cho phép.
- Template hoặc ứng dụng mới làm hỏng phần lớn trang và không thể khắc phục nhanh.
- Luồng thanh toán hoặc tạo lead cốt lõi ngừng hoạt động.
- Có redirect hoặc DNS rule sai trên diện rộng, cần khôi phục cấu hình đã biết là ổn định.

### Fix-forward

Giữ release và sửa trực tiếp lỗi tại cấu hình, redirect, template hoặc dữ liệu mà không quay lại toàn bộ phiên bản.

Phù hợp khi:

- Một nhóm mapping sai có thể sửa bằng redirect rule.
- Một số trang bị noindex do cấu hình nhỏ.
- Sitemap hoặc canonical có thể cập nhật nhanh.
- Một internal link template còn trỏ URL cũ.
- Một structured data field bị thiếu.
- Lỗi chỉ ảnh hưởng một số URL và không làm hỏng hệ thống cốt lõi.

### Quyết định theo phạm vi và thời gian phục hồi

Hỏi:

1. Lỗi có đang ảnh hưởng người dùng hoặc URL quan trọng ngay lúc này không?
2. Có phải lỗi do bản phát hành mới gây ra không?
3. Phạm vi là một URL, một template hay toàn website?
4. Có cách fix-forward đã được kiểm chứng và hoàn tất trong thời gian khôi phục mục tiêu không?
5. Rollback có thực sự khôi phục trạng thái tốt hơn không, hay sẽ gây lỗi dữ liệu/redirect mới?
6. Ai có quyền ra quyết định và ai chịu trách nhiệm thực hiện?

### Không rollback chỉ vì thứ hạng dao động tức thời

Google cho biết khả năng hiển thị trong Search có thể dao động tạm thời khi chuyển website; việc xử lý và chuyển tín hiệu có thể mất vài tuần với website nhỏ/vừa và lâu hơn với website lớn. Một ngày giảm impressions hoặc một số URL mới chưa được index không tự động là lý do rollback nếu crawl, redirect và trải nghiệm đều đạt.

## 22. Runbook rollback an toàn

Rollback phải được chuẩn bị và diễn tập trước migration. Không ứng biến bằng cách tắt toàn bộ redirect hoặc đổi DNS liên tục.

### Trước release

- Lưu artifact hoặc image của phiên bản hiện tại.
- Lưu cấu hình server, CDN, DNS và redirect đang hoạt động.
- Lưu bản URL mapping đã duyệt.
- Lưu bản robots.txt, sitemap và cấu hình canonical trước/sau.
- Xác định bước khôi phục database nếu schema thay đổi.
- Xác định ai có quyền phê duyệt và thực hiện rollback.
- Kiểm tra rollback có tương thích với dữ liệu mới được ghi hay không.
- Đặt RTO và RPO theo khả năng vận hành của doanh nghiệp.

### Khi kích hoạt rollback

1. Ghi thời điểm, lỗi, phạm vi và người ra quyết định.
2. Dừng rollout hoặc dừng chuyển traffic đến phần đang lỗi.
3. Khôi phục artifact/configuration đã biết là ổn định theo runbook.
4. Khôi phục routing/DNS nếu đây là nguyên nhân và kế hoạch cho phép.
5. Kiểm tra dữ liệu phát sinh trong thời gian release để tránh mất đơn hàng hoặc lead.
6. Chạy smoke test và critical crawl trên trạng thái đã khôi phục.
7. Kiểm tra URL cũ, URL mới, canonical, robots và sitemap.
8. Thông báo trạng thái cho các nhóm liên quan và mở incident record.

### Không xóa URL mapping hoặc redirect lịch sử

Khi rollback ứng dụng, vẫn cần giữ bản mapping và ghi nhận redirect đang được áp dụng. Nếu migration URL đã được Google hoặc người dùng nhìn thấy, xóa redirect hoặc đảo chiều thiếu kiểm soát có thể tạo loop và làm URL cũ/mới liên tục thay đổi.

### Xác nhận rollback thành công

Rollback chỉ được coi là hoàn tất sau khi:

- Critical URLs hoạt động.
- Các luồng kinh doanh chính hoạt động.
- Không còn lỗi P0.
- Canonical/robots không bị sai do cấu hình khôi phục.
- Analytics và logs ghi nhận bình thường.
- Người điều phối ký xác nhận trạng thái ổn định.

## 23. Runbook fix-forward

Fix-forward cần có phạm vi sửa rõ và kiểm tra hồi quy.

### Quy trình

1. Tạo danh sách URL và template bị ảnh hưởng.
2. Xác định một nguyên nhân gốc.
3. Chọn thay đổi nhỏ nhất có thể khắc phục lỗi.
4. Kiểm tra thay đổi trên staging hoặc một tập canary nếu khả thi.
5. Phát hành bản sửa.
6. Crawl lại URL mẫu và các URL liên quan.
7. Chạy lại smoke test chức năng.
8. Cập nhật severity và trạng thái ticket.
9. Chỉ đóng incident khi acceptance gates đạt.

### Sửa một lần, kiểm tra cả nhóm

Nếu lỗi do template canonical, hãy crawl nhiều URL cùng template sau khi sửa. Không chỉ kiểm tra một URL đã hết lỗi rồi đóng toàn bộ ticket.

### Tránh thay đổi nhiều biến cùng lúc

Khi vừa sửa redirect, canonical, robots và sitemap trong một đợt, rất khó biết thay đổi nào giải quyết hoặc tạo ra lỗi. Ưu tiên tách các sửa đổi theo nguyên nhân và ghi lại kết quả.

## 24. Ví dụ thực hành: crawl nghiệm thu sau đổi cấu trúc URL

Một website dịch vụ chuyển từ domain cũ sang domain mới và thay path. Trước release, nhóm đã lưu baseline và URL mapping. Sau khi mở production, crawl critical set ghi nhận:

| Nhóm kiểm tra | Kết quả sau release | Đánh giá ban đầu |
|---|---|---|
| Trang chủ domain mới | 200, TLS hợp lệ | PASS |
| 40 trang dịch vụ quan trọng | 38 trang 200; 2 trang 404 dù mapping yêu cầu 301 | P1 |
| URL cũ trong mapping ưu tiên | 96% redirect đúng; 4% sai đích | P1, vượt ngưỡng ví dụ 0,5% |
| Robots/canonical | 1 template trang dịch vụ có noindex ngoài dự kiến | P0 hoặc P1 tùy phạm vi và khả năng sửa ngay |
| Internal navigation | Menu chính vẫn trỏ về domain cũ | P1 |
| Sitemap mới | Chứa 30 URL redirect và 12 URL cũ | P1 |
| Checkout/lead form | Gửi lead thành công | PASS |
| Server | 5xx dưới mức baseline và không tập trung vào URL critical | Theo dõi |

### Dữ kiện cần xác minh

- Hai trang 404 có phải do URL mapping sai hay do nội dung đã bị gỡ?
- 4% mapping sai có tập trung vào một pattern redirect không?
- Template noindex ảnh hưởng bao nhiêu URL canonical quan trọng?
- Menu chính còn trỏ domain cũ ở mọi trang hay chỉ một template?
- Sitemap được sinh từ dữ liệu cũ hay có cache chưa cập nhật?
- Các trang 5xx có tương quan với tải máy chủ sau release không?

### Quyết định mẫu

Nếu template noindex chỉ ảnh hưởng một nhóm có thể sửa ngay bằng cấu hình đã kiểm chứng, nhóm có thể tạm dừng rollout, fix-forward và crawl lại toàn template. Nếu noindex hoặc robots block bao phủ phần lớn URL quan trọng và không thể sửa chắc chắn trong thời gian khôi phục đã thống nhất, kích hoạt rollback cấu hình hoặc release theo runbook.

4% mapping sai vượt ngưỡng minh họa nên cần dừng mở rộng rollout và sửa pattern redirect. Hai URL 404 phải được phân loại lại theo mapping, không tự động redirect về trang chủ. Menu và sitemap có thể fix-forward nếu phạm vi rõ. Không rollback chỉ vì số URL mới chưa được index trong vài giờ.

### Điều kiện nghiệm thu lại

- 40/40 URL dịch vụ quan trọng trả đúng expected status.
- URL cũ trong tập ưu tiên đi đến đúng URL cuối hoặc trạng thái đã định.
- Template dịch vụ không còn noindex ngoài dự kiến.
- Menu chính trỏ trực tiếp đến domain mới.
- Sitemap chỉ còn URL canonical mới trả 200.
- Luồng lead vẫn hoạt động sau bản sửa.
- Crawl diff không còn lỗi P0/P1 chưa có owner hoặc kế hoạch xử lý.

## 25. Theo dõi sau khi nghiệm thu

Một lần crawl ngay sau release chỉ là cổng kiểm tra đầu tiên. Migration còn cần được theo dõi trong các ngày và tuần tiếp theo.

### Trong giờ đầu

- Theo dõi availability, 4xx/5xx và latency.
- Theo dõi traffic người dùng và Googlebot.
- Theo dõi năng lực máy chủ vì Google có thể crawl website mới nhiều hơn bình thường sau migration.
- Kiểm tra URL critical và conversion.
- Kiểm tra redirect và log lỗi.
- Chạy lại crawl sau mỗi bản sửa quan trọng.

### Trong 24-72 giờ

- Crawl lại toàn bộ hoặc nhóm URL còn rủi ro.
- Kiểm tra Search Console Page indexing và URL Inspection cho URL quan trọng.
- Theo dõi sitemap mới và tỷ lệ URL được phát hiện.
- So sánh organic landing pages và referral traffic.
- Kiểm tra old host và new host trong logs.

### Trong các tuần tiếp theo

- Theo dõi số URL cũ giảm dần và URL mới được index tăng dần.
- Theo dõi query, impressions, clicks và landing page URL mới.
- Kiểm tra lỗi crawl mới phát sinh.
- Theo dõi referral/backlink đến URL cũ.
- Cập nhật các external links quan trọng nếu có thể.

### Duy trì redirect

Với site move có thay đổi URL, Google khuyến nghị giữ redirect càng lâu càng tốt, thông thường ít nhất một năm để hệ thống có thời gian crawl lại và chuyển tín hiệu. Với người dùng, giữ redirect lâu hơn có thể tiếp tục hữu ích nếu URL cũ còn được truy cập.

## 26. Search Console và các nguồn dữ liệu sau migration

### Search Console

Theo dõi:

- Xác minh property của cả website cũ và mới, bao gồm các biến thể hostname/protocol đang dùng.
- Sitemaps: gửi sitemap URL mới; có thể giữ sitemap URL cũ trong giai đoạn theo dõi chuyển đổi. Cảnh báo URL cũ redirect có thể là điều dự kiến trong migration.
- Page indexing: lỗi crawl/index mới và xu hướng URL cũ/mới.
- URL Inspection: kiểm tra URL quan trọng và canonical được Google chọn.
- Performance: impressions, clicks, queries và landing pages trên domain mới.
- Change of Address: chỉ dùng cho trường hợp chuyển domain đủ điều kiện, không dùng cho chuyển HTTP sang HTTPS hoặc thay path trên cùng domain.

### Server logs

Theo dõi:

- Googlebot crawl URL cũ và URL mới.
- Mã HTTP của từng request.
- Redirect destination.
- 5xx, 429 và timeout.
- Tải máy chủ và thời điểm spike.

### Analytics và hệ thống kinh doanh

Theo dõi:

- Organic sessions và landing pages.
- Referral traffic.
- Leads, orders và revenue.
- Tỷ lệ chuyển đổi theo thiết bị và thị trường.
- Sự kiện tracking bị thiếu hoặc gửi trùng.

### Không kết luận quá sớm

Search Console không cập nhật tức thời theo từng request. Số URL indexed và query performance có thể cần thời gian để phản ánh migration. Dùng crawl và logs cho kiểm tra kỹ thuật tức thời; dùng Search Console và analytics cho theo dõi quá trình chuyển đổi.

## 27. Mẫu biên bản nghiệm thu và quyết định rollback

Mỗi lần release cần một record có thể kiểm tra lại.

### Thông tin release

| Trường | Giá trị cần ghi |
|---|---|
| Migration ID | Mã đợt migration |
| Release version | Phiên bản hoặc commit |
| Release time | Thời điểm mở production và múi giờ |
| Old host / New host | Hostname trước và sau |
| Scope | Toàn site hoặc nhóm URL |
| Crawl config | Tool, version, user-agent, render, rate |
| Baseline reference | ID hoặc đường dẫn kết quả baseline |
| URL mapping reference | Bản mapping đã phê duyệt |
| Incident commander | Người quyết định |

### Kết quả nghiệm thu

| Hạng mục | Expected | Actual | Severity | Owner | Status |
|---|---|---|---|---|---|
| Critical URLs | 200 hoặc expected status | Kết quả crawl | P0/P1/P2 | Người phụ trách | Open/Pass |
| Old URL mapping | Đúng URL cuối | Kết quả redirect | P0/P1 | Người phụ trách | Open/Pass |
| Indexability | Không có block ngoài ý muốn | Robots/noindex | P0/P1 | Người phụ trách | Open/Pass |
| Canonical | URL mới chuẩn | Canonical thực tế | P1/P2 | Người phụ trách | Open/Pass |
| Sitemap | URL mới canonical | URL thực tế | P1/P2 | Người phụ trách | Open/Pass |
| Conversion | Luồng chính thành công | Smoke test | P0/P1 | Product/QA | Open/Pass |

### Quyết định

- Continue rollout.
- Pause rollout and fix-forward.
- Rollback application/configuration.
- Rollback routing/DNS theo runbook.

Ghi rõ lý do, bằng chứng, người phê duyệt, thời điểm quyết định và kết quả sau hành động. Không chỉ ghi “SEO issue” hoặc “traffic dropped”.

## 28. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm đúng |
|---|---|---|
| Không lưu baseline | Không biết lỗi nào mới phát sinh | Crawl và lưu dữ liệu trước migration |
| Chỉ crawl staging | Bỏ sót DNS, CDN, TLS và robots production | Crawl production ngay sau release |
| Chỉ xem tổng số lỗi | Bỏ sót lỗi critical giữa nhiều URL hợp lệ | Phân tích theo URL mapping và template |
| Coi mọi 404 là lỗi | Redirect nhầm các URL đã xóa đúng chủ đích | So sánh với expected action |
| Redirect mọi URL về trang chủ | Soft 404 và sai ý định người dùng | Redirect đến trang tương đương hoặc 404/410 |
| Chạy crawler quá nhanh | Tạo tải và phát sinh lỗi do chính bài kiểm tra | Giới hạn rate và theo dõi hạ tầng |
| Dùng chuỗi user-agent Googlebot rồi kết luận là Googlebot | Nhầm crawler giả lập với bot thật | Xác minh Googlebot qua phương pháp chính thức |
| Rollback chỉ vì thứ hạng giảm vài giờ | Tạo thêm biến động và đảo migration thiếu căn cứ | Dùng technical gates và cửa sổ theo dõi |
| Không có rollback runbook | Mất thời gian và có thể làm lỗi nặng hơn | Diễn tập rollback trước release |
| Xóa redirect khi rollback | URL cũ/mới có thể tạo loop hoặc mất đích | Giữ mapping và kiểm soát routing |
| Chỉ kiểm tra crawl, bỏ qua checkout | Website SEO ổn nhưng không tạo doanh thu | Smoke test chức năng song song |
| Đóng incident sau một URL mẫu | Lỗi template vẫn còn trên hàng trăm URL | Crawl lại toàn bộ nhóm liên quan |

## 29. Checklist nghiệm thu sau migration

### Trước release

- [ ] Có baseline crawl và URL inventory.
- [ ] Có URL mapping cũ-mới được duyệt.
- [ ] Phân loại URL chuyển, hợp nhất và xóa.
- [ ] Xác định critical URLs và representative URLs.
- [ ] Ghi nhận lỗi đã tồn tại trước migration.
- [ ] Chuẩn bị crawl config và tốc độ an toàn.
- [ ] Kiểm tra rollback artifact, redirect và routing runbook.
- [ ] Thống nhất severity và rollback thresholds.
- [ ] Chỉ định incident commander và người trực.

### Ngay sau release

- [ ] Kiểm tra DNS, TLS và trang chủ.
- [ ] Crawl critical URLs.
- [ ] Kiểm tra URL cũ và redirect mapping.
- [ ] Kiểm tra URL mới trả 200 và canonical đúng.
- [ ] Kiểm tra robots.txt, noindex và X-Robots-Tag.
- [ ] Kiểm tra sitemap mới.
- [ ] Kiểm tra internal links và navigation.
- [ ] Kiểm tra hreflang, structured data và tài nguyên.
- [ ] Kiểm tra rendering và JavaScript.
- [ ] Smoke test form, login, checkout và conversion.
- [ ] So sánh lỗi với baseline.
- [ ] Phân loại P0/P1/P2/P3 và gán owner.

### Quyết định và xác nhận

- [ ] Đối chiếu các rollback gates đã phê duyệt.
- [ ] Chọn continue, pause, fix-forward hoặc rollback.
- [ ] Ghi bằng chứng và người ra quyết định.
- [ ] Chạy lại crawl sau mỗi bản sửa quan trọng.
- [ ] Không còn P0 và có kế hoạch rõ cho P1.
- [ ] Kiểm tra lại luồng kinh doanh.
- [ ] Theo dõi logs, Search Console và analytics.
- [ ] Giữ redirect theo kế hoạch migration.

## 30. Bài tập tự kiểm tra

Một website thương mại có 12.000 URL trước migration. Sau khi đổi CMS và cấu trúc URL, nhóm chạy crawl nghiệm thu production. Kết quả đầu tiên:

| Hạng mục | Kết quả |
|---|---|
| Critical URLs | 98/100 trả 200; 2 URL dịch vụ trả 404 |
| Legacy URL mapping | 97% đúng đích; 3% chuyển về trang chủ |
| Indexability | 1 template sản phẩm thêm noindex ngoài dự kiến |
| Robots.txt | Cho phép crawl toàn bộ trang public |
| Canonical | Một số trang danh mục vẫn canonical về hostname cũ |
| Sitemap | Chứa 500 URL cũ và 120 URL redirect |
| Internal links | 18% menu/footer links vẫn trỏ hostname cũ |
| Conversion | Checkout và lead form hoạt động |
| Server | 5xx tăng nhẹ trong 10 phút đầu rồi trở về baseline |

Hãy tự trả lời:

1. Những vấn đề nào là P0, P1 hoặc P2?
2. Có đủ căn cứ rollback toàn bộ release không?
3. Lỗi nào nên fix-forward ngay?
4. Vì sao không thể redirect 3% URL sai về trang chủ?
5. Cần crawl lại những nhóm nào sau khi sửa?
6. Dữ liệu nào cần theo dõi trong 24-72 giờ tiếp theo?

### Gợi ý tự đối chiếu

- Hai URL dịch vụ 404 là P1 nếu mapping yêu cầu chuyển và trang vẫn quan trọng; nếu đã xóa có chủ đích thì kiểm tra mapping trước khi kết luận.
- 3% redirect về trang chủ là lỗi mapping đáng kể, cần dừng rollout và sửa pattern. Chỉ rollback nếu lỗi không thể sửa an toàn trong thời gian khôi phục hoặc còn các lỗi P0 khác.
- Template sản phẩm noindex có thể là P0 nếu ảnh hưởng phần lớn trang sản phẩm canonical; nếu phạm vi nhỏ và có thể sửa cấu hình nhanh, tạm dừng rollout và fix-forward, sau đó crawl toàn template.
- Canonical hostname cũ và sitemap chứa URL cũ/redirect là P1; cập nhật template, sitemap và internal links.
- 18% menu/footer links trỏ host cũ cần sửa tại template; redirect vẫn cần giữ cho external/legacy traffic.
- 5xx chỉ tăng ngắn rồi trở về baseline cần tiếp tục theo dõi logs và tải máy chủ; không tự động rollback nếu không còn lỗi và critical flows đạt.
- Crawl lại URL dịch vụ, toàn bộ template sản phẩm, trang danh mục, menu/footer, URL mapping sai và sitemap mới.
- Theo dõi 5xx, redirect, Googlebot logs, Page indexing, URL Inspection, impressions/clicks và conversion theo cửa sổ thời gian phù hợp.

## 31. Ghi nhớ

- Crawl nghiệm thu phải chạy trên production ngay sau release, song song với smoke test chức năng.
- Baseline crawl trước migration là cơ sở để xác định regression.
- URL mapping là nguồn sự thật để đánh giá redirect và expected status.
- Không phải mọi URL cũ đều cần redirect; URL đã xóa có thể trả 404/410 đúng chủ đích.
- Kiểm tra HTTP, redirect, canonical, robots, noindex, sitemap, internal links, hreflang, rendering và conversion.
- Dùng critical set trước, sau đó representative/full crawl theo tốc độ an toàn.
- So sánh theo URL và template, không chỉ so tổng số lỗi.
- P0/P1/P2/P3 cần dựa trên tác động, không chỉ số lượng URL.
- Rollback gates phải được thống nhất trước release và gắn với baseline.
- Rollback phù hợp với lỗi nghiêm trọng diện rộng; lỗi cô lập có thể fix-forward.
- Không rollback chỉ vì thứ hạng hoặc số URL index dao động tức thời.
- Rollback phải có runbook, artifact, cấu hình và người phê duyệt.
- Sau sửa phải crawl lại toàn bộ nhóm chịu ảnh hưởng và kiểm tra luồng kinh doanh.
- Theo dõi Search Console, logs và analytics trong nhiều ngày/tuần.
- Với migration đổi URL, giữ redirect lâu dài; Google thường khuyến nghị ít nhất một năm.

## Tài liệu tham khảo

1. [Google Search Central: Site moves with URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes) — URL mapping, redirects, cập nhật canonical/hreflang/internal links, sitemap, giám sát Search Console và logs, lỗi thường gặp sau migration.
2. [Google Search Central: Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/301-redirects) — các loại redirect và cách Google xử lý.
3. [Google Search Central: Troubleshoot crawling errors](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors) — lỗi 4xx/5xx, soft 404 và URL đã chuyển.
4. [Google Search Console Help: URL Inspection tool](https://support.google.com/webmasters/answer/9012289) — kiểm tra trạng thái crawl và phiên bản live của URL.
5. [Google Search Console Help: Page indexing report](https://support.google.com/webmasters/answer/7440203) — theo dõi URL được index, lý do không index và xác minh sửa lỗi.
