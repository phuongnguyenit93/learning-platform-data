# Kiểm toán nội dung, liên kết, crawl, index và trải nghiệm

Một website có thể giảm lưu lượng tìm kiếm vì nhiều nguyên nhân cùng lúc: nội dung không còn đáp ứng nhu cầu, cấu trúc liên kết nội bộ khiến trang quan trọng khó được tìm thấy, Googlebot không thể truy cập tài nguyên, URL bị khai báo canonical hoặc noindex sai, hoặc trải nghiệm trên thiết bị di động làm người dùng khó hoàn thành mục tiêu. Nếu chỉ nhìn thứ hạng hoặc một báo cáo lỗi riêng lẻ, nhóm SEO dễ sửa triệu chứng mà bỏ sót nguyên nhân.

Kiểm toán SEO là quy trình thu thập bằng chứng, xác định phạm vi ảnh hưởng, tìm nguyên nhân, ưu tiên xử lý và kiểm tra lại kết quả. Một cuộc audit tốt không chỉ liệt kê hàng trăm lỗi kỹ thuật. Nó cần trả lời những câu hỏi quan trọng: trang nào đáng được tìm thấy, người dùng cần gì ở trang đó, công cụ tìm kiếm có thể crawl và hiểu trang không, liên kết có giúp khám phá và điều hướng không, trải nghiệm có hỗ trợ nhiệm vụ của người dùng không, và việc sửa lỗi có tạo ra tác động đo được không.

Bài học này hướng dẫn kiểm toán nội dung, liên kết nội bộ và backlink, khả năng thu thập dữ liệu, lập chỉ mục, cấu hình URL, JavaScript, hiệu suất, thiết bị di động và trải nghiệm. Bài cũng trình bày cách kết hợp Search Console, analytics, crawler, log máy chủ và kiểm tra thủ công; xây dựng ma trận ưu tiên; lập kế hoạch sửa; xác minh sau triển khai; và báo cáo cho các bên liên quan. Phạm vi bao gồm website thương mại, nội dung, dịch vụ và website nhiều URL.

## 1. Mục tiêu và phạm vi của một cuộc audit

Trước khi thu thập dữ liệu, cần xác định cuộc audit phục vụ quyết định nào. Audit toàn website có phạm vi khác với audit một nhóm trang bị giảm traffic, một lần di chuyển domain hoặc kiểm tra trước khi ra mắt website mới.

### Những mục tiêu thường gặp

- Xác định nguyên nhân giảm organic traffic hoặc chuyển đổi.
- Tìm URL quan trọng chưa được crawl hoặc index.
- Phát hiện cấu hình robots, canonical, redirect hoặc sitemap sai.
- Đánh giá chất lượng, mức độ đầy đủ và tính cập nhật của nội dung.
- Tìm trang trùng lặp, nội dung mỏng hoặc nhiều trang cạnh tranh cùng ý định.
- Kiểm tra liên kết nội bộ và backlink.
- Đánh giá trải nghiệm trên mobile, hiệu suất và khả năng sử dụng.
- Rà soát rủi ro spam, bảo mật và thay đổi kỹ thuật.
- Chuẩn bị cho migration, redesign, mở thị trường hoặc tái cấu trúc nội dung.

### Xác định ranh giới

| Thành phần | Câu hỏi phạm vi |
|---|---|
| Website | Một domain, nhiều subdomain hay nhiều quốc gia? |
| URL | Toàn bộ URL, URL canonical hay nhóm template? |
| Thời gian | So sánh tuần, tháng, quý hay giai đoạn trước/sau triển khai? |
| Thiết bị | Mobile, desktop hay cả hai? |
| Thị trường | Quốc gia, ngôn ngữ hoặc khu vực nào? |
| Loại trang | Trang chủ, danh mục, sản phẩm, bài viết, landing page, hỗ trợ? |
| Mục tiêu | Crawl/index, visibility, traffic, lead, doanh thu hay UX? |

Không nên audit mọi URL với cùng một mức độ sâu. Hãy xác định các template và nhóm trang quan trọng trước, sau đó chọn URL mẫu để kiểm tra chi tiết.

## 2. Hiểu mối quan hệ giữa crawl, index và hiển thị

Google Search hoạt động qua các giai đoạn khám phá URL, crawl, xử lý và lập chỉ mục, rồi chọn kết quả phù hợp để hiển thị. Không phải URL nào được phát hiện cũng được crawl ngay; không phải trang đã crawl nào cũng được index; và trang đã index cũng không bảo đảm xuất hiện cho mọi truy vấn.

### Phân biệt ba trạng thái

| Giai đoạn | Câu hỏi | Dấu hiệu cần kiểm tra |
|---|---|---|
| Discovery | Google có biết URL tồn tại không? | Link nội bộ, sitemap, nguồn bên ngoài, log |
| Crawling | Googlebot có truy cập và lấy được nội dung không? | robots.txt, HTTP status, server, URL Inspection |
| Indexing/serving | Trang có được chọn vào chỉ mục và có thể xuất hiện không? | Canonical, noindex, chất lượng, Search Console |

### Không nhầm lẫn các báo cáo

- Một URL không xuất hiện trong sitemap chưa chắc không được crawl.
- Một URL có trong sitemap chưa chắc đã được crawl hoặc index.
- HTTP 200 chỉ cho biết máy chủ trả nội dung thành công; không chứng minh nội dung đủ điều kiện index.
- URL Inspection báo URL đã index không bảo đảm URL sẽ xuất hiện cho một truy vấn cụ thể.
- Không tìm thấy URL bằng cú pháp tìm kiếm site: không phải phép kiểm tra index đầy đủ.

### Mục tiêu audit

Xác định URL nào nên được khám phá, crawl và index; URL nào nên được giữ ngoài chỉ mục theo chủ đích; và URL nào đang có trạng thái khác với thiết kế của website.

## 3. Chuẩn bị dữ liệu và công cụ

Không dựa vào một công cụ duy nhất. Mỗi nguồn dữ liệu cho một góc nhìn khác nhau.

| Nguồn | Dữ liệu chính | Giới hạn |
|---|---|---|
| Google Search Console | Performance, Page indexing, URL Inspection, Sitemaps, Links, Manual Actions | Một số báo cáo là mẫu hoặc có giới hạn dữ liệu |
| Analytics | Organic sessions, landing pages, engagement, conversion | Phụ thuộc tracking và consent |
| Website crawler | URL, status, title, heading, canonical, link, robots | Chỉ thấy những gì crawler được cấu hình và có thể truy cập |
| Log máy chủ/CDN | Request từ Googlebot, response, thời gian và lỗi | Cần xác minh bot thật và cấu trúc log |
| PageSpeed Insights/CrUX | Field data và lab diagnostics về trải nghiệm | Không phải mọi URL đều có dữ liệu field |
| Lighthouse | Kiểm tra hiệu suất và chất lượng kỹ thuật trong môi trường lab | Kết quả thay đổi theo thiết bị, mạng và điều kiện chạy |
| Công cụ backlink | Referring domains, source pages, anchor, lịch sử link | Cơ sở dữ liệu bên thứ ba không đầy đủ tuyệt đối |
| Kiểm tra thủ công | Ý định, độ hữu ích, tính chính xác và UX | Cần tiêu chí nhất quán và người đánh giá có chuyên môn |

### Danh sách chuẩn bị

- Xác minh đúng Search Console property và các biến thể domain cần theo dõi.
- Chọn khoảng thời gian đủ dài để nhận diện xu hướng và mùa vụ.
- Xuất dữ liệu landing page, query, quốc gia và thiết bị.
- Lấy danh sách URL từ sitemap, crawler và hệ thống CMS.
- Chuẩn bị danh sách URL quan trọng theo mục tiêu kinh doanh.
- Ghi lại ngày triển khai gần đây: migration, redesign, plugin, CDN, robots, template hoặc thay đổi nội dung.
- Thống nhất cách chuẩn hóa URL và timezone khi kết hợp dữ liệu.

## 4. Xây dựng inventory URL và phân nhóm template

Inventory là danh sách URL cùng thuộc tính cần thiết để audit. Nếu thiếu inventory, nhóm dễ bỏ qua trang orphan, URL được tạo bởi bộ lọc hoặc trang có traffic nhưng không nằm trong sitemap.

### Nguồn thu thập URL

- Sitemap XML.
- Crawl từ trang chủ và điều hướng nội bộ.
- CMS hoặc cơ sở dữ liệu sản phẩm.
- Search Console Page indexing và Performance.
- Analytics landing pages.
- Log máy chủ.
- Danh sách URL trong chiến dịch hoặc hệ thống nghiệp vụ.
- Backlink tool cho các URL được nguồn bên ngoài trỏ đến.

### Phân nhóm

- Trang chủ và trang giới thiệu.
- Trang danh mục hoặc hub.
- Trang sản phẩm/dịch vụ.
- Bài viết và tài liệu kiến thức.
- Landing page chiến dịch.
- Trang địa phương hoặc phiên bản ngôn ngữ.
- Trang tìm kiếm, lọc, sắp xếp và phân trang.
- Trang tài khoản, giỏ hàng, checkout hoặc nội bộ.

### Các trường nên lưu

| Trường | Ý nghĩa |
|---|---|
| URL | Địa chỉ chuẩn hóa |
| Template | Loại trang |
| Status code | HTTP response |
| Indexability | Có thể index theo cấu hình hiện tại không |
| Canonical | URL canonical khai báo và URL Google chọn nếu có |
| Sitemap | Có nằm trong sitemap không |
| Internal inlinks | Số và nguồn liên kết nội bộ |
| Organic clicks/impressions | Hiệu suất tìm kiếm |
| Organic sessions/conversions | Hiệu quả kinh doanh |
| Last modified | Thời điểm cập nhật nội dung thực chất |
| Priority | Mức quan trọng đối với người dùng và kinh doanh |

Không coi số URL crawler phát hiện là tổng số trang cần index. Một website có thể tạo hàng triệu URL tham số, bộ lọc hoặc phiên bản trùng lặp nhưng chỉ có một phần nhỏ là trang canonical có giá trị.

## 5. Phân tích hiệu suất tìm kiếm trước khi kết luận lỗi

Audit cần bắt đầu từ biểu hiện thực tế. Nếu traffic giảm, hãy xác định giảm ở đâu, từ khi nào và loại truy vấn nào bị ảnh hưởng.

### Phân đoạn dữ liệu

- Theo landing page.
- Theo query hoặc nhóm chủ đề.
- Theo quốc gia và ngôn ngữ.
- Theo thiết bị.
- Theo loại tìm kiếm: Web, Image, Video hoặc loại phù hợp.
- Theo thương hiệu và không thương hiệu.
- Theo template và nhóm sản phẩm.

### Những câu hỏi cần trả lời

1. Click giảm hay impression giảm?
2. CTR giảm trong khi impression ổn định hay không?
3. Vị trí trung bình thay đổi ở nhóm truy vấn nào?
4. Chỉ một template bị ảnh hưởng hay toàn website?
5. Mobile giảm mạnh hơn desktop không?
6. Thay đổi có trùng với migration, deploy, mùa vụ hoặc cập nhật thuật toán không?
7. Organic traffic giảm nhưng conversion rate có tăng không?

### Tránh kết luận vội

Vị trí trung bình là chỉ số tổng hợp và có thể thay đổi do cơ cấu truy vấn. Một đợt giảm click có thể đến từ nhu cầu tìm kiếm giảm, SERP thay đổi, đối thủ tăng, CTR giảm hoặc vấn đề kỹ thuật. Cần đối chiếu nhiều nguồn trước khi chọn nguyên nhân.

## 6. Kiểm tra khả năng crawl và khám phá URL

Googlebot cần tìm được URL qua link hoặc nguồn khám phá khác, truy cập được tài nguyên và nhận phản hồi phù hợp.

### Kiểm tra khả năng khám phá

- Trang quan trọng có link từ trang đã được khám phá không?
- Menu và breadcrumb có liên kết crawlable không?
- Trang có bị orphan, chỉ có trong sitemap nhưng không có link nội bộ không?
- Link có dùng thẻ anchor với href hợp lệ không?
- Infinite scroll có phiên bản phân trang hoặc URL có thể khám phá không?
- URL quan trọng có bị ẩn sau thao tác chỉ chạy khi click không?

Ví dụ link HTML có thể crawl:

~~~html
<a href="/danh-muc/may-loc-nuoc/">
  Máy lọc nước
</a>
~~~

Một nút chỉ gọi JavaScript để thay nội dung mà không tạo URL hoặc link có thể khám phá sẽ khó hỗ trợ crawler tìm từng trang độc lập.

### Kiểm tra trạng thái HTTP

| Mã/trạng thái | Ý nghĩa thường gặp | Hướng audit |
|---|---|---|
| 200 | Server trả nội dung | Kiểm tra nội dung thực, canonical, robots và soft 404 |
| 301/308 | Chuyển hướng vĩnh viễn | Xác nhận đích đúng và giảm redirect chain |
| 302/307 | Chuyển hướng tạm thời | Xác minh có đúng bản chất tạm thời không |
| 404 | Không tìm thấy | Kiểm tra URL còn được link hoặc sitemap không |
| 410 | Tài nguyên đã bị gỡ | Xác nhận việc loại bỏ là có chủ đích |
| 5xx | Lỗi máy chủ | Kiểm tra tần suất, phạm vi và log |
| 429 | Giới hạn request | Kiểm tra rate limit và cấu hình CDN/WAF |

### Phát hiện soft 404

Một trang có thể trả HTTP 200 nhưng nội dung thực tế cho biết sản phẩm không tồn tại, không có kết quả hoặc trang lỗi. Kiểm tra template và nội dung phản hồi, không chỉ dựa vào status code.

## 7. Kiểm tra robots.txt và khả năng truy cập tài nguyên

Robots.txt là cơ chế quản lý crawl, không phải công cụ bảo đảm loại URL khỏi chỉ mục.

### Những lỗi thường gặp

- Disallow toàn bộ website sau khi chuyển từ staging sang production.
- Chặn thư mục chứa CSS, JavaScript hoặc tài nguyên cần để render.
- Chặn URL sản phẩm hoặc danh mục quan trọng.
- Rule quá rộng vô tình chặn một nhóm URL.
- Chỉ kiểm tra robots trên domain gốc mà bỏ qua subdomain hoặc protocol.
- Quên rằng robots.txt không thay thế noindex.

Ví dụ rule chặn một khu vực không muốn crawl:

~~~text
User-agent: *
Disallow: /internal-search/
Sitemap: https://www.example.com/sitemap.xml
~~~

Đây chỉ là ví dụ minh họa. Trước khi triển khai, cần xác định URL thực tế và kiểm tra các rule cụ thể, thứ tự và phạm vi áp dụng.

### Phân biệt robots.txt và noindex

- robots.txt ngăn crawler truy cập URL hoặc tài nguyên theo rule.
- noindex yêu cầu công cụ tìm kiếm không đưa trang vào kết quả, nhưng crawler phải truy cập được để đọc chỉ thị.
- Nếu URL bị chặn crawl trong robots.txt, Google có thể không nhìn thấy noindex trên trang.
- Nếu cần giữ nội dung riêng tư, hãy dùng xác thực hoặc kiểm soát truy cập; robots.txt không phải biện pháp bảo mật.

### Kiểm tra cả tài nguyên

CSS, JavaScript, hình ảnh hoặc API cần thiết cho nội dung chính không nên bị chặn khiến Google không thể hiểu trang như người dùng nhìn thấy.

## 8. Kiểm tra sitemap XML

Sitemap giúp thông báo URL quan trọng và thông tin cập nhật cho công cụ tìm kiếm. Sitemap là tín hiệu khám phá, không bảo đảm crawl, index hoặc tăng thứ hạng.

### Kiểm tra chất lượng sitemap

- URL trả về trạng thái thành công và đúng trang.
- Chỉ đưa URL canonical mà doanh nghiệp muốn xuất hiện trong tìm kiếm.
- Không đưa URL noindex, URL redirect hoặc URL lỗi.
- Dùng URL tuyệt đối và đúng protocol/host.
- Có phân nhóm hợp lý khi website lớn.
- Cập nhật lastmod khi nội dung thay đổi thực chất.
- Không thay lastmod tự động chỉ vì hệ thống build lại trang.
- Sitemap có thể truy cập và được khai báo trong Search Console hoặc robots.txt.

### Sitemap và inventory phải nhất quán

Đối chiếu số URL trong sitemap với CMS, crawler và Search Console. Nếu một danh mục quan trọng không có trong sitemap, hãy tìm nguyên nhân. Nếu sitemap chứa hàng nghìn URL lọc hoặc tham số không cần index, cần sửa quy tắc sinh sitemap.

### Không đặt mục tiêu index 100%

Trang trùng lặp, trang lọc không có giá trị độc lập, trang tài khoản và trang không muốn xuất hiện có thể được loại khỏi chỉ mục một cách đúng đắn. Mục tiêu là các trang canonical quan trọng được khám phá và xử lý phù hợp.

## 9. Kiểm tra canonical và nội dung trùng lặp

Canonical giúp chỉ ra phiên bản đại diện của các trang giống hoặc gần giống nhau. Đây là tín hiệu cho Google, không phải mệnh lệnh tuyệt đối.

### Những tình huống thường gặp

- HTTP và HTTPS cùng tồn tại.
- www và non-www.
- URL có tham số tracking.
- Trang lọc và sắp xếp.
- Phiên bản in hoặc phiên bản mobile riêng.
- Sản phẩm có nhiều URL từ danh mục khác nhau.
- Nội dung được phân phối trên nhiều domain.
- Trang quốc gia/ngôn ngữ có nội dung gần giống.

### Checklist canonical

- Canonical trỏ đến URL tuyệt đối và có thể truy cập.
- Trang canonical trả 200 và không bị noindex ngoài ý muốn.
- Canonical không trỏ qua redirect chain.
- Internal links và sitemap ưu tiên cùng phiên bản canonical.
- Các phiên bản tương đương có quan hệ phù hợp.
- Không khai báo canonical xung đột giữa HTML và HTTP header.
- Không canonical mọi trang trong một danh mục về trang chủ.

### Canonical không thay thế redirect

Nếu một URL đã được di chuyển vĩnh viễn và không còn cần truy cập độc lập, redirect 301/308 thường phù hợp hơn. Nếu các phiên bản vẫn cần tồn tại cho người dùng nhưng nội dung trùng, canonical có thể phù hợp.

### Duplicate content không tự động là spam

Nội dung trùng có thể phát sinh từ tham số, phiên bản URL hoặc sản phẩm được tổ chức theo nhiều danh mục. Hãy giải quyết việc chuẩn hóa và chọn URL đại diện. Không cần xóa mọi trang chỉ vì có nội dung giống nhau.

## 10. Kiểm tra redirect và URL cũ

Redirect hợp lệ giúp người dùng và crawler đến tài nguyên thay thế. Redirect sai hoặc kéo dài có thể làm mất ngữ cảnh và lãng phí tài nguyên crawl.

### Kiểm tra

- URL cũ có redirect đến trang tương đương không?
- Có redirect chain nhiều bước không?
- Có redirect loop không?
- URL đã xóa có bị đưa tất cả về trang chủ không?
- Redirect có thay đổi theo user-agent, referrer hoặc thiết bị không?
- Link nội bộ có còn trỏ qua URL cũ không?
- Sitemap có chứa URL redirect không?

### Quy tắc xử lý

- Chuyển nội dung sang URL mới: dùng redirect vĩnh viễn nếu thay đổi là lâu dài.
- Nội dung tạm thời chuyển: dùng redirect tạm thời phù hợp.
- Không có nội dung thay thế: trả 404 hoặc 410 khi tài nguyên thực sự không còn.
- Không redirect hàng loạt trang không liên quan về trang chủ.
- Cập nhật internal links và sitemap đến URL đích cuối cùng.

Sau migration, duy trì redirect đủ lâu để người dùng, website bên ngoài và crawler có thể chuyển sang URL mới; theo dõi các URL cũ còn nhận traffic hoặc backlink.

## 11. Kiểm tra trạng thái lập chỉ mục bằng Search Console

Page indexing report cung cấp góc nhìn tổng thể về các URL Google đã crawl hoặc index và lý do một số URL chưa được index. URL Inspection giúp kiểm tra từng URL.

### Page indexing report

Phân nhóm các trạng thái theo:

- Lỗi do website có thể sửa.
- Trang bị loại theo chủ đích.
- Trang trùng lặp hoặc Google chọn canonical khác.
- Trang được crawl nhưng chưa được index.
- Trang chưa được crawl hoặc chưa được khám phá.

Không coi mọi trạng thái không index là lỗi. Đọc mô tả trạng thái, nguồn phát sinh và URL mẫu để xác định việc loại khỏi chỉ mục có đúng với mục tiêu website không.

### URL Inspection

Với URL quan trọng, kiểm tra:

- Google có biết URL không.
- Lần crawl gần nhất.
- Crawl có thành công không.
- Google đọc được nội dung nào.
- Trạng thái index.
- Canonical do website khai báo.
- Canonical Google chọn.
- Sitemap liên quan.
- Trạng thái live test nếu đang kiểm tra thay đổi mới.

### Phân biệt dữ liệu index và live test

Thông tin index phản ánh phiên bản Google đã xử lý trước đó. Live test kiểm tra phiên bản hiện tại nhưng không bao phủ tất cả điều kiện index. Một live test thành công không bảo đảm trang sẽ được index hoặc xuất hiện trong kết quả.

### Xác minh theo nhóm

Không cần kiểm tra thủ công mọi URL. Hãy chọn mẫu theo template, status, canonical, robots, ngày crawl và mức quan trọng; sau đó mở rộng khi phát hiện lỗi có tính hệ thống.

## 12. Phân tích lý do URL chưa được index

Lý do trong Search Console cần được diễn giải theo thiết kế website và mục tiêu của từng nhóm URL.

| Tình huống | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| URL chưa được biết đến | Thiếu internal link, sitemap hoặc nguồn khám phá | Kiểm tra link từ trang đã biết và sitemap |
| Crawled – currently not indexed | Google đã crawl nhưng chưa chọn index | Đánh giá chất lượng, trùng lặp, giá trị và nhu cầu |
| Discovered – currently not indexed | Đã phát hiện nhưng chưa crawl | Kiểm tra cấu trúc, crawl demand, máy chủ và mức ưu tiên |
| Duplicate, Google chose different canonical | Google chọn URL đại diện khác | Kiểm tra nội dung, canonical và liên kết |
| Alternate page with proper canonical | Trang thay thế được canonical về trang khác | Xác nhận đây là chủ đích |
| Excluded by noindex | Có chỉ thị không index | Kiểm tra có chủ đích hay lỗi template |
| Blocked by robots.txt | Crawler không được phép truy cập | Kiểm tra rule và nhu cầu crawl |
| Redirect page | URL chuyển sang URL khác | Kiểm tra đích và cập nhật link/sitemap |
| Soft 404 | Trang trả 200 nhưng nội dung giống trang không tồn tại | Sửa nội dung hoặc status |
| Server error | Máy chủ trả lỗi | Đối chiếu log, CDN, hosting và thời gian |

### Không sửa theo tên trạng thái một cách máy móc

Ví dụ, Discovered – currently not indexed có thể xảy ra ở website lớn có nhiều URL lọc và không nhất thiết cần tăng crawl. Crawled – currently not indexed có thể là quyết định chất lượng hoặc trùng lặp, không phải lỗi kỹ thuật. Hãy kiểm tra trang mẫu và mục đích URL trước khi triển khai.

## 13. Kiểm tra JavaScript và nội dung được render

Website dùng JavaScript vẫn có thể được Google crawl và render, nhưng cần kiểm tra nội dung quan trọng có xuất hiện sau khi xử lý hay không.

### Những vấn đề cần tìm

- Nội dung chính chỉ xuất hiện sau thao tác click hoặc nhập liệu.
- Link điều hướng chỉ được gắn event handler, không có href crawlable.
- API lỗi hoặc bị chặn khiến nội dung không tải.
- Server trả HTML gần như trống và render phía client thất bại.
- Meta robots hoặc canonical bị JavaScript thay đổi không nhất quán.
- Nội dung mobile khác đáng kể nội dung desktop.
- Lazy-load yêu cầu tương tác người dùng.
- Route của SPA không có URL riêng cho nội dung độc lập.

### Cách kiểm tra

1. Mở URL trong trình duyệt và xác nhận nội dung.
2. Dùng URL Inspection để xem Google-indexed và live test.
3. So sánh HTML ban đầu với HTML đã render.
4. Kiểm tra console, network và lỗi API.
5. Xác nhận title, robots, canonical và structured data.
6. Kiểm tra các liên kết có thể được crawler khám phá.

### Hướng khắc phục

- Render nội dung quan trọng phía server khi phù hợp.
- Dùng URL riêng cho từng trang trong ứng dụng.
- Dùng anchor HTML có href cho điều hướng.
- Không yêu cầu tương tác để tải nội dung chính.
- Giữ metadata nhất quán giữa HTML ban đầu và bản render.
- Trả HTTP status phù hợp cho trang lỗi thay vì mọi route đều trả 200.

## 14. Kiểm tra liên kết nội bộ

Internal links giúp người dùng điều hướng, giúp crawler khám phá trang và hỗ trợ hiểu cấu trúc chủ đề. Một trang quan trọng nhưng không có đường dẫn từ những trang đã biết có thể khó được tìm thấy.

### Kiểm tra cấu trúc

- Trang quan trọng có link từ menu, hub, danh mục hoặc bài liên quan không?
- Breadcrumb có phản ánh đúng cấu trúc không?
- Anchor text có mô tả đích đến không?
- Link có dùng URL canonical không?
- Có quá nhiều link đến trang không quan trọng?
- Có trang orphan hoặc chỉ được link từ sitemap?
- Có link hỏng, redirect hoặc vòng lặp không?
- Các trang sâu có thể truy cập qua đường dẫn hợp lý không?

### Đánh giá ngữ cảnh

Liên kết nên xuất hiện nơi người đọc có lý do muốn xem thêm. Không nhồi anchor từ khóa vào mọi đoạn và không tạo danh sách liên kết không liên quan.

### Chỉ số có thể theo dõi

- Số internal inlinks theo URL.
- Số click từ điều hướng hoặc nội dung.
- Độ sâu click từ trang chủ.
- Số orphan pages.
- Tỷ lệ link trỏ qua redirect.
- Tỷ lệ link lỗi.

Không có một số click-depth tuyệt đối phù hợp mọi website. Hãy dùng dữ liệu để tìm trang quan trọng khó tiếp cận và cải thiện đường dẫn theo hành vi người dùng.

## 15. Kiểm tra outbound links và backlink

Audit liên kết cần phân biệt liên kết do website xuất bản và liên kết từ website bên ngoài.

### Outbound links

- Link có dẫn đến nguồn đáng tin và liên quan không?
- URL có còn hoạt động không?
- Nội dung nguồn có khớp với anchor không?
- Liên kết quảng cáo/tài trợ có rel phù hợp không?
- Liên kết do người dùng tạo có được quản lý không?
- Có link ẩn, anchor nhồi từ khóa hoặc widget phân phối không?

### Backlinks

- Referring domains có liên quan và có hoạt động thật không?
- Link nằm trong nội dung biên tập hay vị trí quảng cáo?
- Anchor có tự nhiên không?
- Có mẫu mua link, trao đổi quá mức hoặc tự động không?
- Có nhiều link sitewide từ một domain không?
- Link trỏ đến URL hiện tại hay URL lỗi/redirect?

Không đánh giá backlink chỉ bằng DA, DR hoặc Spam Score. Một chỉ số bên thứ ba không phải đánh giá chính thức của Google. Xem thêm URL nguồn, ngữ cảnh, quan hệ thương mại và giá trị người dùng.

### Khi nào xử lý backlink

Không disavow tự động mọi link lạ. Hãy điều tra nếu có bằng chứng doanh nghiệp hoặc agency tạo liên kết nhân tạo, lượng link vi phạm đáng kể hoặc có manual action. Với liên kết tài trợ, cần qualify bằng rel="sponsored" hoặc rel="nofollow" phù hợp.

## 16. Kiểm tra chất lượng và độ bao phủ nội dung

Audit nội dung cần xem trang có đáp ứng ý định tìm kiếm, giải quyết vấn đề và cung cấp thông tin đáng tin hay không.

### Những tiêu chí chính

- Mục đích trang rõ ràng.
- Nội dung phù hợp với truy vấn và giai đoạn hành trình.
- Thông tin chính xác, cập nhật và có nguồn khi cần.
- Có trải nghiệm, dữ liệu hoặc phân tích riêng.
- Không sao chép hoặc lặp nội dung vô ích.
- Cấu trúc giúp người đọc tìm câu trả lời.
- Tác giả/người chịu trách nhiệm được thể hiện phù hợp.
- Hình ảnh, video, bảng và công cụ hỗ trợ nhiệm vụ.
- CTA và liên kết đến bước tiếp theo có ngữ cảnh.

### Đánh giá theo loại trang

| Loại trang | Nội dung cần kiểm tra |
|---|---|
| Trang danh mục | Giải thích danh mục, bộ lọc hữu ích, sản phẩm và tiêu chí chọn |
| Trang sản phẩm | Thông số, giá, tình trạng, ảnh, đánh giá, giao hàng và bảo hành |
| Trang dịch vụ | Phạm vi, quy trình, đối tượng, chi phí, bằng chứng và liên hệ |
| Bài hướng dẫn | Các bước, điều kiện, ví dụ, lỗi thường gặp và nguồn |
| Bài so sánh | Tiêu chí, phương pháp, cập nhật, giới hạn và đối tượng phù hợp |
| Trang địa phương | Địa chỉ, khu vực phục vụ, giờ hoạt động và thông tin riêng có thật |
| Trang hỗ trợ | Câu trả lời rõ, chính xác và đường dẫn đến hỗ trợ khi cần |

### Không dùng độ dài làm thước đo chất lượng

Trang dài không mặc nhiên tốt hơn trang ngắn. Hãy đánh giá nội dung có trả lời đủ câu hỏi, có thông tin cần thiết và có giúp người dùng hoàn thành mục tiêu không.

## 17. Tìm nội dung mỏng, trùng lặp và cạnh tranh nội bộ

### Nội dung mỏng

Các dấu hiệu:

- Trang chỉ có vài dòng chung chung.
- Nhiều URL dùng cùng một đoạn mô tả.
- Trang danh mục chỉ liệt kê ảnh mà thiếu ngữ cảnh cần thiết.
- Trang địa phương chỉ thay tên thành phố nhưng không có thông tin địa phương.
- Bài viết không có ví dụ, dữ liệu hoặc hướng dẫn thực chất.

### Nội dung trùng lặp

- Nhiều URL gần như cùng nội dung.
- Phiên bản tham số hoặc sắp xếp tạo bản sao.
- Sản phẩm xuất hiện ở nhiều đường dẫn.
- Phiên bản ngôn ngữ/khu vực không được phân biệt rõ.

### Cannibalization

Nhiều URL cùng nhắm đến một ý định có thể làm tín hiệu và trải nghiệm bị phân tán. Tuy nhiên, nhiều trang cùng xuất hiện cho một từ khóa không tự động là cannibalization. Cần xem truy vấn, ý định, URL được chọn, nội dung và kết quả kinh doanh.

### Cách xử lý

- Hợp nhất trang khi có cùng mục đích và nội dung trùng.
- Giữ riêng nếu mỗi trang phục vụ một nhu cầu khác biệt.
- Cập nhật hoặc bổ sung bằng chứng cho trang còn giá trị.
- Redirect URL đã hợp nhất khi phù hợp.
- Canonical cho phiên bản trùng hoặc gần trùng theo thiết kế.
- Noindex những trang không có giá trị tìm kiếm và cần tồn tại cho chức năng người dùng.
- Xóa trang khi không còn nhu cầu hoặc giá trị và không có thay thế phù hợp.

## 18. Kiểm tra on-page và khả năng hiểu nội dung

Các yếu tố on-page giúp người dùng và công cụ tìm kiếm hiểu chủ đề của trang.

### Checklist

- Title duy nhất, mô tả đúng nội dung và không gây hiểu nhầm.
- Meta description tóm tắt hữu ích, không nhồi từ khóa.
- H1 và heading phân cấp hợp lý.
- Nội dung chính có thể đọc được, không bị che hoặc thiếu sau render.
- Ảnh có alt phù hợp với mục đích.
- Anchor nội bộ mô tả rõ đích đến.
- Ngôn ngữ trang được khai báo phù hợp.
- Structured data đúng với nội dung hiển thị nếu có sử dụng.
- Không có chỉ thị robots hoặc canonical ngoài ý muốn.

### Không biến checklist thành công thức

Không cần nhồi từ khóa vào mọi heading hoặc lặp lại chính xác một cụm từ theo mật độ cố định. Hãy dùng thuật ngữ mà người đọc cần và bảo đảm trang trả lời đúng ý định.

## 19. Kiểm tra mobile và khả năng sử dụng

Google sử dụng phiên bản mobile của nội dung để crawl và index theo mobile-first indexing. Audit cần xem nội dung, metadata và liên kết trên mobile có đầy đủ và có thể truy cập không.

### Kiểm tra

- Nội dung chính có giống và đầy đủ so với desktop không?
- Robots meta có giống nhau không?
- Hình ảnh, video và tài nguyên quan trọng có truy cập được không?
- Lazy loading có cho phép nội dung được tải khi cần không?
- Menu, bộ lọc, form và nút thao tác có dễ dùng không?
- Font và khoảng cách có hỗ trợ đọc không?
- Popup hoặc interstitial có che nội dung không?
- Có thao tác nào chỉ hoạt động bằng hover hoặc chuột không?

### Kiểm tra trên thiết bị thật

Emulator hữu ích nhưng không thay thế việc thử trên điện thoại với mạng và trình duyệt phổ biến. Hãy kiểm tra các tác vụ thực tế như tìm sản phẩm, lọc danh mục, gửi biểu mẫu, gọi điện và thanh toán.

## 20. Kiểm tra Core Web Vitals và hiệu suất

Core Web Vitals đo trải nghiệm thực tế về tải trang, khả năng phản hồi và ổn định bố cục.

| Chỉ số | Đo lường | Mức tốt nên hướng tới |
|---|---|---:|
| LCP | Thời gian hiển thị nội dung lớn nhất | ≤ 2,5 giây |
| INP | Độ trễ tương tác đến lần vẽ tiếp theo | < 200 ms |
| CLS | Mức dịch chuyển bố cục bất ngờ | < 0,1 |

Các ngưỡng này được đánh giá ở phân vị thứ 75 của lượt truy cập thực tế, phân đoạn theo thiết bị khi có dữ liệu.

### Field data và lab data

- Field data phản ánh người dùng thật trong điều kiện thực tế.
- Lab data đo trong môi trường thử nghiệm có kiểm soát.
- Lighthouse giúp chẩn đoán nguyên nhân nhưng không đại diện đầy đủ trải nghiệm của mọi người dùng.
- Search Console Core Web Vitals report nhóm URL theo dữ liệu trải nghiệm khi có đủ dữ liệu.

### Nguyên nhân phổ biến

- Ảnh hero hoặc ảnh sản phẩm quá lớn.
- Font và CSS chặn hiển thị.
- JavaScript nặng hoặc chạy lâu trên main thread.
- Third-party scripts và quảng cáo.
- Thiếu kích thước ảnh khiến layout dịch chuyển.
- Widget hoặc nội dung tải muộn làm bố cục nhảy.
- Máy chủ phản hồi chậm hoặc cache chưa phù hợp.

### Không chỉ tối ưu một điểm Lighthouse

Hãy xác định vấn đề có ảnh hưởng đến người dùng thật, template nào bị ảnh hưởng và sửa nguyên nhân ở cấp hệ thống. Một điểm lab cao không đảm bảo field data tốt.

## 21. Kiểm tra trải nghiệm và khả năng hoàn thành nhiệm vụ

Trải nghiệm tốt không chỉ là tốc độ. Người dùng cần hiểu trang nói gì, biết bước tiếp theo và hoàn thành tác vụ mà không bị cản trở.

### Các nhóm cần kiểm tra

- Điều hướng và cấu trúc thông tin.
- Khả năng đọc và phân cấp nội dung.
- Form, tìm kiếm nội bộ và bộ lọc.
- Hiển thị giá, tồn kho, phí và điều kiện.
- Thông tin liên hệ và hỗ trợ.
- Thanh toán, đăng ký hoặc yêu cầu tư vấn.
- Thông báo lỗi và cách khôi phục.
- Khả năng tiếp cận với bàn phím và công nghệ hỗ trợ.

### Kiểm tra theo nhiệm vụ

Thay vì chỉ hỏi “trang có đẹp không?”, hãy yêu cầu người kiểm tra thực hiện nhiệm vụ:

1. Tìm một sản phẩm theo tiêu chí.
2. So sánh hai lựa chọn.
3. Tìm chính sách giao hàng hoặc bảo hành.
4. Gửi biểu mẫu hoặc liên hệ.
5. Tìm câu trả lời trong bài hướng dẫn.

Ghi lại điểm gây nhầm lẫn, thao tác không hoạt động, thông tin thiếu và bước người dùng bỏ cuộc.

## 22. Kiểm tra bảo mật, mã độc và nội dung bị chèn

Audit SEO cần xem xét các dấu hiệu website bị xâm nhập vì nội dung spam, trang lạ hoặc redirect độc hại có thể ảnh hưởng đến người dùng và khả năng hiển thị tìm kiếm.

### Dấu hiệu

- URL lạ xuất hiện trong index hoặc log.
- Nội dung từ khóa không thuộc ngành được chèn vào trang.
- Link ẩn hoặc link ra website không rõ nguồn.
- Redirect khác nhau theo user-agent, referrer hoặc thiết bị.
- JavaScript lạ được thêm vào template.
- Trang phishing hoặc nội dung giả mạo.
- Sitemap có URL không được tạo bởi CMS.

### Cách xử lý

- Kiểm tra Search Console Security Issues và Manual Actions.
- Đối chiếu file, database và lịch sử deploy.
- Kiểm tra tài khoản quản trị, plugin và quyền truy cập.
- Phối hợp developer/security để làm sạch nguồn gốc.
- Xóa nội dung bị chèn và sửa lỗ hổng.
- Kiểm tra redirect, robots, sitemap và URL đã index.
- Yêu cầu xem xét lại nếu có cảnh báo bảo mật sau khi khắc phục.

Không chỉ xóa các URL spam mà bỏ qua lỗ hổng khiến chúng được tạo lại.

## 23. Kiểm tra dữ liệu có cấu trúc và kết quả nâng cao

Structured data có thể giúp Google hiểu nội dung và làm trang đủ điều kiện cho một số kết quả nâng cao. Nó không bảo đảm kết quả nâng cao sẽ xuất hiện và không thay thế nội dung hữu ích.

### Kiểm tra

- Loại schema có phù hợp nội dung hiển thị không?
- Dữ liệu có chính xác và cập nhật không?
- Có trường bắt buộc bị thiếu hoặc sai kiểu không?
- Nội dung trong markup có khớp nội dung người dùng thấy không?
- Có khai báo trùng hoặc mâu thuẫn không?
- URL, hình ảnh và định danh có hợp lệ không?

### Công cụ

- Rich Results Test cho loại kết quả được hỗ trợ.
- URL Inspection để xem trang và một số thông tin structured data.
- Search Console enhancement reports khi có báo cáo tương ứng.

Không thêm review, rating, price, availability hoặc thông tin tổ chức không có thật để cố đạt rich result.

## 24. Đánh giá rủi ro chính sách tìm kiếm

Audit nội dung và liên kết cần tìm những hoạt động có thể vi phạm Search Essentials hoặc spam policies.

### Những dấu hiệu cần kiểm tra

- Keyword stuffing.
- Nội dung tạo hàng loạt không có giá trị bổ sung.
- Cloaking hoặc nội dung khác nhau nhằm đánh lừa.
- Sneaky redirects.
- Hidden text hoặc hidden links.
- Doorway pages.
- Site reputation abuse hoặc các hình thức lạm dụng danh tiếng website.
- Link spam.
- Scraped hoặc nội dung sao chép thiếu giá trị.
- Trang bị hack hoặc nội dung bị chèn.

### Phân biệt lỗi chất lượng với vi phạm

Một trang ít traffic, nội dung ngắn hoặc có backlink yếu không tự động là spam. Cần xác định hành vi có mục đích đánh lừa người dùng hoặc thao túng hệ thống tìm kiếm hay không. Nếu Search Console có manual action, đọc đúng loại và phạm vi trước khi xử lý.

## 25. Xác định nguyên nhân gốc thay vì sửa triệu chứng

Khi tìm thấy vấn đề, hãy đi từ dấu hiệu đến nguyên nhân có thể kiểm chứng.

### Ví dụ

| Dấu hiệu | Giả thuyết | Bằng chứng cần có |
|---|---|---|
| Nhiều trang quan trọng không index | Template phát sinh noindex | HTML, header và URL Inspection |
| Crawl giảm sau deploy | CDN/WAF chặn Googlebot | Log, status code, firewall events |
| Trang sản phẩm bị canonical sang danh mục | Canonical template sai | HTML và canonical Google chọn |
| Traffic mobile giảm | Nội dung mobile thiếu hoặc UX lỗi | So sánh mobile/desktop và Search Console |
| Trang danh mục mất impression | Bộ lọc tạo URL trùng hoặc nội dung thay đổi | URL inventory, canonical, SERP |
| 404 tăng sau migration | Mapping redirect thiếu | Danh sách URL cũ/mới và log |
| Conversion giảm nhưng click ổn định | Checkout hoặc form lỗi | Analytics funnel, test tác vụ |
| Nhiều URL bị crawl nhưng chưa index | Nội dung trùng hoặc ít giá trị | So sánh nội dung và nhóm URL |

### Quy trình xác minh

1. Xác định thời điểm và nhóm URL bị ảnh hưởng.
2. Kiểm tra thay đổi deploy, CMS, CDN hoặc cấu hình.
3. So sánh URL bị ảnh hưởng với URL bình thường cùng template.
4. Thu thập dữ liệu Search Console, crawler, log và analytics.
5. Kiểm tra trực tiếp bằng trình duyệt và URL Inspection.
6. Xác nhận nguyên nhân trước khi sửa diện rộng.

## 26. Ưu tiên vấn đề theo tác động, phạm vi và độ chắc chắn

Không phải lỗi nào cũng có cùng mức độ khẩn cấp. Một canonical sai trên hàng nghìn trang quan trọng có thể đáng xử lý trước một title chưa tối ưu trên một URL ít traffic.

### Mô hình ưu tiên nội bộ

Có thể chấm từng tiêu chí từ 1 đến 5:

- **Impact:** ảnh hưởng đến traffic, chuyển đổi, doanh thu hoặc người dùng.
- **Scope:** số URL, template hoặc thị trường bị ảnh hưởng.
- **Confidence:** độ chắc chắn của bằng chứng và nguyên nhân.
- **Effort:** công sức và rủi ro triển khai.

Một công thức sắp xếp đơn giản:

`Priority = Impact × Scope × Confidence / Effort`

Đây là công thức quản trị nội bộ, không phải công thức xếp hạng của Google. Với vấn đề bảo mật, quyền riêng tư hoặc vi phạm pháp lý, cần xử lý theo mức độ nghiêm trọng và quy trình chuyên trách, không chờ điểm ưu tiên SEO.

### Nhóm ưu tiên

| Mức | Ví dụ | Hành động |
|---|---|---|
| P0 – Khẩn cấp | Website bị hack, redirect độc hại, toàn site noindex ngoài ý muốn | Phối hợp xử lý ngay |
| P1 – Cao | Template canonical sai, crawl bị chặn, trang giao dịch lỗi | Lập kế hoạch sửa ưu tiên |
| P2 – Trung bình | Internal links yếu, nội dung trùng, UX kém ở một nhóm trang | Xử lý theo sprint |
| P3 – Cải thiện | Title, heading, hình ảnh hoặc nội dung cần bổ sung | Đưa vào backlog tối ưu |

## 27. Lập kế hoạch khắc phục và quản lý thay đổi

Một phát hiện chỉ có giá trị khi chuyển thành việc cụ thể có người phụ trách.

### Mẫu remediation log

| Trường | Nội dung |
|---|---|
| Issue ID | Mã vấn đề |
| Finding | Phát hiện |
| Evidence | URL, ảnh, log, báo cáo hoặc mẫu |
| Root cause | Nguyên nhân đã xác minh hoặc giả thuyết |
| Affected scope | URL/template/thị trường |
| Impact | Ảnh hưởng dự kiến |
| Priority | P0–P3 |
| Recommendation | Cách sửa |
| Owner | Người phụ trách |
| Due date | Hạn xử lý |
| Validation | Cách kiểm tra sau sửa |
| Status | Open, in progress, fixed, validated |

### Chia việc theo nhóm

- Kỹ thuật: robots, canonical, redirect, server, render, sitemap.
- Nội dung: hợp nhất, cập nhật, bổ sung, xóa hoặc tái cấu trúc.
- Liên kết: điều hướng nội bộ, outbound, backlink và rel.
- UX/performance: mobile, Core Web Vitals, form và luồng chuyển đổi.
- Chính sách/bảo mật: spam, nội dung bị hack, manual action.

### Tránh sửa quá nhiều biến cùng lúc

Nếu thay đổi nhiều yếu tố trên cùng một template mà không lưu baseline, rất khó biết yếu tố nào tạo ra kết quả. Có thể chia theo template hoặc đợt triển khai, ghi lại ngày release và URL mẫu để xác minh.

## 28. Xác minh sau khi sửa

Không đóng một issue chỉ vì developer báo đã deploy. Cần kiểm tra cả cấu hình, trạng thái crawl và kết quả người dùng.

### Kiểm tra kỹ thuật ngay sau deploy

- URL trả status code mong muốn.
- Robots và meta robots đúng.
- Canonical đúng và nhất quán.
- Redirect đi đến URL cuối cùng.
- Internal links và sitemap đã cập nhật.
- HTML/render có nội dung chính.
- Mobile hiển thị và thao tác được.
- Không phát sinh lỗi JavaScript hoặc API.
- Structured data hợp lệ khi có.

### Kiểm tra bằng Search Console

- Chạy live test cho URL mẫu.
- Xem Google-selected canonical sau khi crawl lại.
- Theo dõi Page indexing report.
- Kiểm tra sitemap được xử lý.
- Theo dõi Manual Actions hoặc Security Issues nếu liên quan.
- Yêu cầu indexing cho một số URL quan trọng khi phù hợp; không gửi yêu cầu lặp lại cho mọi URL.

### Kiểm tra sau một khoảng thời gian

Crawl và index cần thời gian, không có cam kết URL sẽ được cập nhật ngay. Theo dõi log, trạng thái index, impression, click, conversion và phản hồi người dùng. Xác định trước thời gian đánh giá phù hợp với loại thay đổi và tốc độ crawl của website.

## 29. Xây dựng lịch kiểm toán định kỳ

Audit không nên chỉ thực hiện sau khi traffic giảm. Một lịch kiểm tra giúp phát hiện vấn đề trước khi chúng ảnh hưởng rộng.

### Hằng tuần

- Kiểm tra cảnh báo Manual Actions và Security Issues.
- Theo dõi lỗi server, crawl và URL quan trọng.
- Kiểm tra sitemap và các đợt deploy lớn.
- Xem biến động hiệu suất bất thường.

### Hằng tháng

- Rà soát Page indexing và URL Inspection mẫu.
- Kiểm tra link hỏng, redirect và orphan pages.
- Theo dõi Core Web Vitals và funnel chuyển đổi.
- Đánh giá nhóm nội dung giảm hiệu suất.
- Kiểm tra backlink mới đáng nghi nếu có chiến dịch liên quan.

### Hằng quý hoặc sau thay đổi lớn

- Crawl toàn website hoặc toàn bộ template.
- Đánh giá content gap, trùng lặp và nội dung lỗi thời.
- Rà soát kiến trúc internal linking.
- Kiểm tra cấu hình quốc tế, canonical và migration.
- Đánh giá chất lượng nguồn liên kết và chính sách.
- Xem lại mục tiêu, KPI và backlog.

Lịch thực tế cần phù hợp quy mô, tốc độ cập nhật và rủi ro của website. Website thương mại có nhiều thay đổi tồn kho có thể cần kiểm tra template thường xuyên hơn website giới thiệu ít cập nhật.

## 30. Mẫu báo cáo kiểm toán SEO

Một báo cáo tốt cần giúp người ra quyết định hiểu tình trạng, rủi ro và việc cần làm.

### Cấu trúc đề xuất

1. Mục tiêu, phạm vi và thời gian audit.
2. Tóm tắt tình trạng SEO và hiệu suất.
3. Phạm vi URL và template được kiểm tra.
4. Phát hiện về crawl và discovery.
5. Phát hiện về index, canonical và sitemap.
6. Phát hiện về nội dung và on-page.
7. Phát hiện về internal links, outbound links và backlinks.
8. Phát hiện về JavaScript và render.
9. Phát hiện về mobile, hiệu suất và UX.
10. Rủi ro chính sách, bảo mật và manual action.
11. Nguyên nhân gốc đã xác minh.
12. Danh sách ưu tiên P0–P3.
13. Kế hoạch remediation, owner và deadline.
14. Phương pháp validation và KPI sau sửa.

### Viết một phát hiện có thể hành động

**Chưa tốt:** “Website có nhiều trang chưa index.”

**Tốt hơn:** “Template trang lọc tạo URL có tham số nhưng không có nội dung độc lập. Trong mẫu kiểm tra, các URL này xuất hiện trong internal links và sitemap trong khi canonical trỏ về trang danh mục. Cần điều chỉnh quy tắc sinh URL và sitemap, sau đó xác minh nhóm URL mẫu trong Search Console.”

Phát hiện tốt nêu dấu hiệu, phạm vi, bằng chứng, nguyên nhân và hành động. Nếu nguyên nhân chưa chắc chắn, ghi rõ đó là giả thuyết cần kiểm tra.

## 31. Ví dụ thực hành: traffic giảm sau khi thay đổi template

Một website thương mại thay đổi template danh mục. Sau triển khai, impression và click của nhóm trang danh mục giảm; trang sản phẩm gần như ổn định.

### Dữ kiện cần thu thập

- Thời điểm release và danh sách template bị thay đổi.
- URL danh mục trước và sau triển khai.
- Search Console Performance theo page và query.
- Page indexing và URL Inspection của URL mẫu.
- HTML, canonical, robots và internal links trước/sau.
- Log Googlebot và lỗi server.
- Dữ liệu mobile/desktop.

### Các giả thuyết

- Template thêm noindex hoặc canonical sai.
- Nội dung danh mục bị rút gọn khiến trang không còn đáp ứng nhu cầu.
- Internal links từ menu hoặc trang chủ bị thay đổi.
- JavaScript khiến nội dung hoặc link không được render.
- Trang mobile thiếu nội dung hoặc điều hướng.

### Cách kết luận

Không chọn một nguyên nhân chỉ vì nó xuất hiện cùng thời điểm traffic giảm. Kiểm tra URL mẫu, so sánh với template sản phẩm và xác minh dữ liệu trước khi sửa diện rộng.

## 32. Ví dụ thực hành: URL chưa index trong website lớn

Một website có hàng trăm nghìn URL do bộ lọc, sắp xếp và phân trang. Page indexing report cho thấy nhiều URL chưa index.

### Phân loại

- Trang danh mục canonical cần index.
- Trang lọc có nội dung hoặc nhu cầu độc lập.
- Trang lọc chỉ thay đổi thứ tự hoặc tổ hợp bộ lọc.
- URL tham số tracking.
- Trang kết quả tìm kiếm nội bộ.
- Trang hết hàng hoặc sản phẩm đã ngừng bán.

### Cách xử lý

Không cố index mọi URL. Xác định các landing page có giá trị, tạo internal links và sitemap phù hợp, kiểm soát URL tham số, canonical hoặc noindex theo mục tiêu, đồng thời giữ trải nghiệm lọc cho người dùng.

Đo kết quả bằng khả năng crawl các URL quan trọng, trạng thái canonical, impression/click và chuyển đổi của landing page chính.

## 33. Checklist kiểm toán SEO tổng thể

### Phạm vi và dữ liệu

- [ ] Mục tiêu và phạm vi audit đã rõ.
- [ ] Đã xác định template và nhóm URL quan trọng.
- [ ] Đã kết hợp Search Console, analytics, crawler và log khi phù hợp.
- [ ] Đã ghi lại migration, deploy và thay đổi gần đây.
- [ ] Đã chuẩn hóa URL và khoảng thời gian dữ liệu.

### Crawl và discovery

- [ ] Trang quan trọng có đường dẫn nội bộ crawlable.
- [ ] Không có trang orphan quan trọng.
- [ ] Robots.txt không chặn nhầm nội dung/tài nguyên.
- [ ] Status code và redirect hợp lý.
- [ ] Không có lỗi 5xx/429 ảnh hưởng diện rộng.
- [ ] Sitemap chứa URL canonical quan trọng.

### Index và canonical

- [ ] Meta robots và X-Robots-Tag đúng.
- [ ] Canonical nhất quán.
- [ ] URL trùng lặp được xử lý có chủ đích.
- [ ] URL Inspection đã kiểm tra cho mẫu quan trọng.
- [ ] Lý do không index được phân biệt đúng.
- [ ] Không đặt mục tiêu index 100% URL.

### Nội dung và liên kết

- [ ] Nội dung đáp ứng ý định tìm kiếm.
- [ ] Trang có thông tin chính xác, hữu ích và cập nhật.
- [ ] Nội dung mỏng/trùng/cạnh tranh nội bộ được rà soát.
- [ ] Internal links và breadcrumb hỗ trợ điều hướng.
- [ ] Outbound links và rel được kiểm tra.
- [ ] Backlink được đánh giá theo ngữ cảnh, không chỉ điểm số.

### Trải nghiệm và kỹ thuật

- [ ] Nội dung mobile đầy đủ và truy cập được.
- [ ] JavaScript render đúng nội dung và link.
- [ ] LCP, INP và CLS được theo dõi.
- [ ] Form, tìm kiếm, bộ lọc và checkout hoạt động.
- [ ] Trang dễ đọc và có khả năng tiếp cận phù hợp.
- [ ] Không có nội dung bị hack hoặc redirect độc hại.
- [ ] Structured data đúng với nội dung hiển thị.

### Khắc phục và đo lường

- [ ] Mỗi issue có bằng chứng và phạm vi ảnh hưởng.
- [ ] Nguyên nhân gốc được xác minh hoặc ghi rõ giả thuyết.
- [ ] Có mức ưu tiên, owner và deadline.
- [ ] Có bước validation sau deploy.
- [ ] Có baseline và KPI theo dõi.
- [ ] Đã lưu lịch sử thay đổi và kết quả.

## 34. Tài liệu tham khảo và nguyên tắc cập nhật

Google Search Central và Search Console Help có thể cập nhật giao diện, tên báo cáo và hướng dẫn. Khi audit thực tế, hãy đối chiếu tài liệu hiện hành:

- Google Search Central, In-depth guide to how Google Search works: https://developers.google.com/search/docs/fundamentals/how-search-works
- Google Search Central, SEO guide for developers: https://developers.google.com/search/docs/fundamentals/get-started-developers
- Google Search Central, Crawling and indexing: https://developers.google.com/search/docs/crawling-indexing
- Google Search Console Help, Page indexing report: https://support.google.com/webmasters/answer/7440203
- Google Search Console Help, URL Inspection tool: https://support.google.com/webmasters/answer/9012289
- Google Search Central, Robots.txt introduction: https://developers.google.com/search/docs/crawling-indexing/robots/intro
- Google Search Central, Sitemaps overview: https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview
- Google Search Central, Canonicalization: https://developers.google.com/search/docs/crawling-indexing/canonicalization
- Google Search Central, JavaScript SEO basics: https://developers.google.com/search/docs/crawling-indexing/javascript/javascript-seo-basics
- Google Search Central, Core Web Vitals: https://developers.google.com/search/docs/appearance/core-web-vitals
- Google Search Central, Spam policies: https://developers.google.com/search/docs/essentials/spam-policies

Các nguyên tắc cần nhớ:

- Crawl, index và serving là các giai đoạn khác nhau; không đồng nhất lỗi ở giai đoạn này với giai đoạn khác.
- Sitemap hỗ trợ khám phá URL, không bảo đảm index hoặc thứ hạng.
- Robots.txt kiểm soát crawl; noindex kiểm soát khả năng xuất hiện trong chỉ mục khi crawler đọc được chỉ thị.
- Canonical là tín hiệu chọn URL đại diện; phải nhất quán với redirect, sitemap và internal links.
- Không cần index mọi URL; tập trung vào trang canonical có giá trị.
- Đánh giá nội dung theo ý định, độ chính xác, giá trị và khả năng giải quyết nhu cầu.
- Kiểm tra liên kết ở cấp URL, ngữ cảnh và quan hệ thương mại.
- Mobile, render JavaScript, Core Web Vitals và khả năng hoàn thành tác vụ đều cần được kiểm tra.
- Mỗi phát hiện cần bằng chứng, phạm vi, nguyên nhân, người phụ trách và cách xác minh.
- Đo kết quả sau sửa bằng dữ liệu crawl/index, hiệu suất tìm kiếm và chuyển đổi.

## Kết luận

Kiểm toán SEO hiệu quả là một quy trình ra quyết định dựa trên bằng chứng. Hãy bắt đầu bằng mục tiêu và inventory URL, phân tích hiệu suất theo trang, truy vấn, thiết bị và thị trường, sau đó kiểm tra lần lượt discovery, crawl, index, canonical, nội dung, liên kết và trải nghiệm. Mỗi báo cáo cần phân biệt lỗi thực sự với trạng thái được loại khỏi chỉ mục theo chủ đích, đồng thời tránh đặt mục tiêu index mọi URL.

Khi phát hiện vấn đề, hãy xác định phạm vi và nguyên nhân gốc, ưu tiên theo tác động và độ chắc chắn, giao người phụ trách và quy định cách xác minh. Sau triển khai, kiểm tra kỹ thuật ngay, theo dõi Search Console, log, analytics và hành vi người dùng theo thời gian. Một cuộc audit tốt không kết thúc ở danh sách lỗi; nó kết thúc khi những thay đổi quan trọng được xác minh và website phục vụ người dùng cũng như công cụ tìm kiếm tốt hơn.
