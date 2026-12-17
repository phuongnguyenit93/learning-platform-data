# Điều tra crawl, index, canonical, redirect và lỗi máy chủ

Khi website mất impressions hoặc clicks, cần kiểm tra xem công cụ tìm kiếm còn truy cập được những URL quan trọng hay không, có thể hiểu nội dung của chúng không và có chọn đưa chúng vào chỉ mục hay không. Một trang có nội dung tốt vẫn có thể mất khả năng hiển thị nếu máy chủ thường xuyên lỗi, robots.txt chặn nhầm, thẻ noindex xuất hiện ngoài ý muốn, canonical trỏ sai hoặc redirect đưa người dùng đến một đích không phù hợp.

Các vấn đề này thường liên quan với nhau nhưng nằm ở những bước khác nhau. Crawl là quá trình trình thu thập dữ liệu yêu cầu và tải URL. Indexing là quá trình công cụ tìm kiếm phân tích, chuẩn hóa và quyết định có đưa nội dung vào chỉ mục hay không. Canonical giúp chỉ ra URL đại diện cho một nhóm trang trùng lặp hoặc tương tự. Redirect điều hướng request từ URL này sang URL khác. Mã HTTP cho biết máy chủ đã xử lý request như thế nào.

Bài học này trình bày cách điều tra theo chuỗi từ khả năng truy cập đến lập chỉ mục, xác minh canonical và redirect, phân tích lỗi máy chủ, kết hợp Search Console với crawl và log, rồi lập kế hoạch khắc phục có thể kiểm chứng. Mục tiêu là xác định nguyên nhân gốc của vấn đề, tránh sửa sai lớp và bảo vệ những URL có giá trị tìm kiếm.

## 1. Phân biệt crawl, indexing và serving

Ba bước này thường bị gộp thành khái niệm "Google có thấy trang hay không", nhưng cần được kiểm tra riêng.

| Giai đoạn | Ý nghĩa | Câu hỏi chẩn đoán |
|---|---|---|
| Discovery | Công cụ tìm kiếm phát hiện URL qua liên kết, sitemap hoặc nguồn khác | URL đã được phát hiện chưa? |
| Crawling | Trình thu thập gửi request và lấy nội dung/tài nguyên | Bot có truy cập được URL và nhận phản hồi phù hợp không? |
| Rendering | Công cụ xử lý HTML, JavaScript và tài nguyên để hiểu nội dung hiển thị | Nội dung chính có được render và truy cập không? |
| Indexing | Công cụ phân tích, chọn canonical và quyết định có lưu trang trong chỉ mục | URL có được lập chỉ mục không, và URL chuẩn được chọn là gì? |
| Serving/ranking | Công cụ chọn kết quả phù hợp để hiển thị cho truy vấn | Trang có impressions, vị trí và clicks không? |

Một URL có thể được phát hiện nhưng chưa được crawl. URL có thể được crawl thành công nhưng chưa được lập chỉ mục. URL đã được lập chỉ mục vẫn có thể không nhận impressions nếu không phù hợp truy vấn hoặc cạnh tranh thấp.

Do đó, thông báo "URL chưa được lập chỉ mục" không tự động có nghĩa máy chủ lỗi. Tương tự, một URL trả mã 200 không chứng minh Google đã chọn lập chỉ mục URL đó.

### Sơ đồ điều tra tổng quát

    Traffic hoặc impressions giảm
        → URL quan trọng có được phát hiện?
            → Chưa: kiểm tra sitemap và internal links
            → Có: bot có crawl được?
                → Không: kiểm tra robots, DNS, HTTP, WAF và máy chủ
                → Có: nội dung có thể render và truy cập?
                    → Không: kiểm tra JavaScript, tài nguyên và quyền truy cập
                    → Có: canonical và chỉ thị index có đúng?
                        → Không: sửa canonical, noindex hoặc redirect
                        → Có: URL được lập chỉ mục?
                            → Không: kiểm tra trùng lặp, chất lượng và trạng thái báo cáo
                            → Có: phân tích truy vấn, thứ hạng, CTR và SERP

Sơ đồ là trình tự điều tra định hướng. Trong thực tế, có thể phải quay lại bước trước nếu phát hiện dữ liệu mâu thuẫn hoặc nhiều nguyên nhân cùng tồn tại.

## 2. Xác định phạm vi URL và thời điểm lỗi

Trước khi sửa, hãy xác định chính xác URL và mẫu trang bị ảnh hưởng:

- Một URL đơn lẻ hay nhiều URL cùng template?
- Một thư mục, subdomain, ngôn ngữ hay toàn domain?
- Chỉ mobile, desktop hay mọi loại thiết bị?
- Chỉ Googlebot hay cả người dùng?
- Lỗi bắt đầu từ ngày nào?
- Có thay đổi CMS, routing, CDN, DNS, robots.txt hoặc template gần thời điểm đó không?

### Chia URL theo loại

Có thể chia thành:

- Trang chủ và trang thương hiệu.
- Trang danh mục/chủ đề.
- Trang sản phẩm/dịch vụ.
- Bài viết và tài nguyên.
- Trang phân trang và bộ lọc.
- Trang tìm kiếm nội bộ.
- Trang tài khoản hoặc giao dịch.
- URL có tham số, phiên bản ngôn ngữ và URL cũ.

Không áp dụng cùng một kỳ vọng indexing cho mọi loại trang. Trang tìm kiếm nội bộ hoặc tài khoản có thể được chủ động noindex; trang danh mục quan trọng có thể cần được crawl và lập chỉ mục.

### Lập timeline sự kiện

Ghi ngày và phạm vi của:

- Thay đổi robots.txt, meta robots hoặc X-Robots-Tag.
- Cập nhật canonical, sitemap hoặc cấu trúc URL.
- Di chuyển website, đổi hostname hoặc HTTPS.
- Thay đổi redirect, CDN, WAF, DNS hoặc hosting.
- Phát hành CMS, plugin, JavaScript hoặc template.
- Thay đổi nội dung, gỡ trang hoặc hợp nhất URL.
- Sự cố 4xx/5xx, tăng latency hoặc downtime.

Một thay đổi xảy ra trước thời điểm sụt giảm là manh mối, chưa phải bằng chứng nguyên nhân. Hãy đối chiếu với log, phiên bản triển khai và dữ liệu Search Console.

## 3. Sử dụng Search Console để xác định trạng thái URL

Search Console cung cấp hai nguồn thường dùng khi điều tra: Page indexing report ở cấp property và URL Inspection ở cấp URL cụ thể.

### Page indexing report

Báo cáo lập chỉ mục cho biết các nhóm URL được Google phát hiện và trạng thái lập chỉ mục theo cách Google phân loại. Những trạng thái có thể gặp gồm:

- **Indexed:** URL đã được lập chỉ mục.
- **Not indexed:** URL chưa được lập chỉ mục, kèm lý do được báo cáo.
- **Discovered - currently not indexed:** Google đã phát hiện URL nhưng chưa crawl hoặc chưa xử lý URL theo trạng thái hiện tại.
- **Crawled - currently not indexed:** Google đã crawl nhưng hiện chưa chọn lập chỉ mục.
- **Duplicate:** URL bị xem là trùng lặp hoặc Google chọn URL khác làm canonical.
- **Alternate page with proper canonical tag:** URL được xem là phiên bản thay thế và có canonical phù hợp.
- **Blocked by robots.txt:** Google không thể crawl URL do quy tắc robots.
- **Excluded by noindex:** Google đã thấy chỉ thị noindex.
- **Not found (404), Soft 404 hoặc lỗi máy chủ (5xx):** URL có vấn đề phản hồi hoặc nội dung.

Tên trạng thái và nhóm báo cáo có thể thay đổi theo thời gian. Hãy đọc mô tả trong giao diện Search Console hiện tại, không chỉ dựa vào tên trạng thái trong tài liệu cũ.

### URL Inspection

URL Inspection giúp kiểm tra một URL cụ thể:

- URL có trên Google hay chưa.
- Trạng thái lập chỉ mục được ghi nhận.
- Lần crawl gần nhất nếu có.
- Google-selected canonical và user-declared canonical.
- Khả năng crawl, render và một số tài nguyên được tải.
- Phiên bản được kiểm tra trực tiếp bằng Live Test.

Live Test kiểm tra phiên bản hiện tại mà Google có thể truy cập trong lần thử, không chứng minh URL đã được lập chỉ mục. Yêu cầu indexing cũng không bảo đảm Google sẽ lập chỉ mục URL.

### Đọc báo cáo theo nhóm thay vì chỉ một URL

Nếu một URL mẫu bị lỗi, hãy kiểm tra xem các URL cùng template có chung trạng thái không. Dùng crawl và danh sách URL từ CMS để xác định phạm vi. Search Console có thể chỉ hiển thị một số URL mẫu và có giới hạn báo cáo; không nên xem bảng ví dụ là danh sách đầy đủ.

## 4. Kiểm tra robots.txt và khả năng crawl

Robots.txt là tệp quy tắc cho phép hoặc ngăn trình thu thập dữ liệu truy cập các đường dẫn. Nó không phải cơ chế bảo mật và không bảo đảm URL bị chặn sẽ biến mất khỏi chỉ mục.

### Những lỗi robots.txt thường gặp

- Chặn nhầm toàn bộ website bằng quy tắc rộng.
- Chặn thư mục sản phẩm hoặc danh mục quan trọng.
- Chặn JavaScript/CSS cần thiết để render nội dung.
- Chặn URL nhưng vẫn kỳ vọng Google đọc được meta noindex bên trong trang.
- Quy tắc khác nhau giữa môi trường staging và production.
- Tệp robots.txt trả 5xx, redirect bất thường hoặc nội dung không hợp lệ.

Ví dụ một quy tắc chặn thư mục:

    User-agent: *
    Disallow: /private/

Quy tắc này có ý nghĩa đối với các đường dẫn khớp với /private/. Trước khi áp dụng, cần kiểm tra URL thực tế, thứ tự và phạm vi của các quy tắc cùng user-agent.

### Robots.txt và noindex khác nhau

- **Robots.txt** kiểm soát việc crawler có được yêu cầu URL hay không.
- **Noindex** là chỉ thị trên trang hoặc HTTP header yêu cầu công cụ không lập chỉ mục nội dung.

Nếu URL bị chặn bởi robots.txt, Google có thể không crawl được để nhìn thấy noindex. URL vẫn có thể được biết đến qua liên kết ngoài và xuất hiện trong chỉ mục ở dạng hạn chế thông tin. Nếu mục tiêu là loại URL khỏi chỉ mục, phải chọn cơ chế phù hợp và cho phép crawler đọc chỉ thị cần thiết.

### Cách kiểm tra

1. Truy cập robots.txt đúng hostname, giao thức và subdomain.
2. Kiểm tra mã HTTP và nội dung thực tế được trả về.
3. Tìm quy tắc khớp với URL cần điều tra.
4. Dùng URL Inspection hoặc công cụ kiểm tra robots phù hợp.
5. Kiểm tra tài nguyên quan trọng có bị chặn ngoài ý muốn không.
6. Sau khi sửa, kiểm tra lại URL mẫu và phạm vi liên quan.

Không chặn crawl chỉ để tiết kiệm crawl budget nếu chưa xác định URL đó thực sự không cần được crawl. Với website nhỏ và vừa, vấn đề crawl budget thường không phải ưu tiên đầu tiên; hãy tập trung vào khả năng khám phá, chất lượng URL và lỗi kỹ thuật thực tế.

## 5. Kiểm tra meta robots và X-Robots-Tag

Chỉ thị robots có thể xuất hiện trong HTML hoặc HTTP response header.

Ví dụ meta robots:

    <meta name="robots" content="noindex, follow">

Ví dụ header:

    X-Robots-Tag: noindex

### Các chỉ thị thường gặp

- **index:** cho phép lập chỉ mục; đây thường là hành vi mặc định.
- **noindex:** yêu cầu không đưa trang vào chỉ mục.
- **follow:** cho phép theo dõi liên kết; mặc định thông thường là follow.
- **nofollow:** yêu cầu không theo dõi liên kết theo chỉ thị áp dụng.
- **nosnippet:** hạn chế hiển thị snippet theo chính sách hỗ trợ.
- **noarchive:** chỉ thị liên quan bản lưu cache trong các hệ thống còn hỗ trợ.

Không phải mọi crawler đều xử lý mọi chỉ thị giống nhau. Hãy kiểm tra tài liệu của công cụ tìm kiếm mục tiêu.

### Các nguyên nhân noindex ngoài ý muốn

- Template production kế thừa cấu hình từ staging.
- CMS có checkbox "discourage indexing" được bật.
- Plugin SEO sinh noindex theo loại trang hoặc taxonomy.
- Header của CDN hoặc reverse proxy thêm X-Robots-Tag.
- Quy tắc theo query parameter hoặc trạng thái đăng nhập áp dụng sai.
- Bản render JavaScript thêm hoặc thay đổi meta robots.

### Quy trình xác minh

1. Kiểm tra HTML response ban đầu.
2. Kiểm tra DOM sau render nếu trang dùng JavaScript.
3. Kiểm tra response headers.
4. Đối chiếu cấu hình CMS và template.
5. Kiểm tra nhiều URL cùng loại và các ngoại lệ.
6. Sửa ở nguồn sinh chỉ thị, không chỉ sửa một URL nếu lỗi nằm ở template.

Một URL có noindex nhưng không có trong robots.txt có thể được crawl và sau đó loại khỏi chỉ mục. Nếu vừa chặn robots vừa đặt noindex, crawler có thể không đọc được chỉ thị noindex.

## 6. Kiểm tra canonical và lựa chọn URL chuẩn

Canonical là tín hiệu giúp công cụ tìm kiếm xác định URL đại diện khi có nhiều URL trùng lặp hoặc rất tương tự. Canonical không phải lệnh tuyệt đối; Google có thể chọn URL khác nếu các tín hiệu khác không nhất quán hoặc nội dung cho thấy URL khác phù hợp hơn.

### User-declared và Google-selected canonical

- **User-declared canonical:** URL mà website khai báo trong thẻ canonical hoặc header tương ứng.
- **Google-selected canonical:** URL Google chọn làm đại diện trong chỉ mục.

Hai giá trị khác nhau là tín hiệu cần điều tra, không tự động chứng minh lỗi. Hãy xem nội dung tương đồng, redirect, internal links, sitemap, HTTPS và các tín hiệu chuẩn hóa khác.

### Ví dụ canonical

    <link rel="canonical" href="https://example.com/category/shoes/">

Nếu URL có tham số tracking nhưng nội dung không thay đổi đáng kể, canonical có thể trỏ về URL sạch. Tuy nhiên, nếu tham số tạo nội dung khác thật sự, ví dụ một phiên bản sản phẩm hoặc trang lọc có giá trị riêng, không nên gộp mọi biến thể về cùng một URL mà chưa đánh giá.

### Các lỗi canonical phổ biến

- Canonical trỏ về trang chủ hoặc trang danh mục không tương đương.
- Canonical trỏ đến URL 404, 5xx, redirect hoặc bị noindex.
- Canonical HTTP trong khi website đã chuẩn hóa HTTPS.
- Canonical trỏ sang ngôn ngữ hoặc thị trường khác không tương đương.
- Nhiều canonical khác nhau trong HTML, header hoặc sau render.
- Canonical mâu thuẫn với sitemap và internal links.
- Trang phân trang hoặc biến thể sản phẩm tự canonical sai theo template.

### Quy trình điều tra canonical

1. Lấy URL bị ảnh hưởng và URL mà Google chọn.
2. So sánh nội dung chính, title, heading và mục đích của hai URL.
3. Kiểm tra canonical trong HTML ban đầu và sau render.
4. Kiểm tra mã HTTP, redirect và robots của URL canonical.
5. Kiểm tra sitemap và internal links.
6. Kiểm tra các URL tương tự cùng template.
7. Sửa tín hiệu mâu thuẫn và theo dõi sau lần crawl tiếp theo.

Không nên yêu cầu Google lập chỉ mục mọi URL tham số. Mục tiêu là có một URL chuẩn rõ ràng cho mỗi nội dung cần xuất hiện trong tìm kiếm.

## 7. Điều tra redirect và chuỗi chuyển hướng

Redirect đưa người dùng và crawler từ URL này sang URL khác. Nó thường được dùng khi di chuyển nội dung, đổi cấu trúc URL, chuẩn hóa hostname hoặc xử lý nội dung đã thay thế.

### Các mã redirect thường gặp

| Mã | Ý nghĩa phổ biến | Trường hợp sử dụng |
|---|---|---|
| 301 | Chuyển hướng vĩnh viễn | URL đã được thay thế lâu dài |
| 308 | Chuyển hướng vĩnh viễn, giữ nguyên method | Chuyển hướng vĩnh viễn khi cần giữ method |
| 302 | Chuyển hướng tạm thời | Đích thay thế tạm thời |
| 307 | Chuyển hướng tạm thời, giữ nguyên method | Chuyển hướng tạm thời khi cần giữ method |

Không chọn mã chỉ vì một quy tắc SEO máy móc. Hãy phản ánh đúng ý định thay đổi và hành vi ứng dụng mong muốn.

### Những lỗi redirect cần phát hiện

- Redirect loop: URL A chuyển đến B, B quay lại A.
- Redirect chain: một request phải đi qua nhiều bước trước khi đến trang cuối.
- Redirect đến trang chủ dù có nội dung thay thế tương ứng.
- Redirect HTTP sang HTTPS nhưng sau đó lại chuyển hostname nhiều lần.
- Redirect theo user-agent hoặc cookie tạo đích không nhất quán.
- Redirect tạm thời được dùng cho di chuyển vĩnh viễn hoặc ngược lại.
- Internal links và sitemap vẫn trỏ đến URL cũ.
- URL cũ bị redirect đến nội dung không liên quan chỉ để tránh 404.

### Cách kiểm tra

Với mỗi URL, ghi lại:

- URL bắt đầu.
- Mã HTTP từng bước.
- Header Location.
- URL đích cuối.
- Số bước chuyển hướng.
- Thời gian phản hồi.
- Nội dung và mức liên quan của trang đích.

Ví dụ chuỗi:

    http://www.example.com/old-page
      301 -> https://www.example.com/old-page
      301 -> https://example.com/new-page
      200 -> nội dung cuối

Chuỗi trên có thể rút gọn bằng cách cập nhật redirect trực tiếp đến URL cuối và sửa internal links để trỏ thẳng đến đích chuẩn.

### Khi nào nên trả 404 hoặc 410?

Nếu nội dung đã bị gỡ và không có trang thay thế phù hợp, trả 404 hoặc 410 có thể là lựa chọn đúng. Không cần redirect mọi URL đã mất về trang chủ. Nếu có nội dung thay thế tương đương, redirect đến trang thay thế có thể giúp người dùng và crawler tiếp tục hành trình.

Soft 404 xảy ra khi trang trả mã 200 nhưng nội dung cho biết tài nguyên không tồn tại hoặc không có giá trị nội dung tương ứng. Hãy dùng mã HTTP phù hợp với trạng thái thực tế thay vì chỉ hiển thị thông báo lỗi trong trang 200.

## 8. Phân tích mã HTTP và lỗi máy chủ

Mã HTTP cho biết máy chủ hoặc lớp trung gian đã xử lý request ra sao. Phân tích mã phản hồi giúp phân biệt URL bị xóa, bị chặn, lỗi tạm thời hay máy chủ không sẵn sàng.

### Nhóm mã quan trọng

| Mã | Ý nghĩa | Cách điều tra |
|---|---|---|
| 200 | Request thành công | Kiểm tra nội dung có đúng và không phải soft 404 |
| 204 | Thành công nhưng không có nội dung | Xác minh có phù hợp với URL HTML hay không |
| 301/308 | Redirect vĩnh viễn | Kiểm tra đích và tín hiệu URL chuẩn |
| 302/307 | Redirect tạm thời | Xác minh tính tạm thời và đích |
| 304 | Không thay đổi so với cache | Thường là phản hồi hợp lệ khi dùng conditional request |
| 400 | Request không hợp lệ | Kiểm tra URL, query string và quy tắc proxy |
| 401 | Cần xác thực | Kiểm tra quyền truy cập và nội dung có nên công khai không |
| 403 | Bị từ chối | Kiểm tra WAF, ACL, bot protection và quyền |
| 404 | Không tìm thấy | Xác minh URL đã bị xóa hay lỗi routing |
| 410 | Tài nguyên đã bị gỡ | Xác minh việc gỡ là có chủ đích |
| 429 | Quá nhiều request | Kiểm tra rate limit, WAF và cách phản hồi cho bot |
| 500 | Lỗi máy chủ nội bộ | Kiểm tra ứng dụng, exception và log |
| 502 | Gateway nhận phản hồi không hợp lệ | Kiểm tra upstream, reverse proxy và CDN |
| 503 | Dịch vụ tạm thời không sẵn sàng | Kiểm tra downtime, bảo trì và quá tải |
| 504 | Gateway timeout | Kiểm tra thời gian xử lý và hệ thống upstream |

### Lỗi 5xx và ảnh hưởng đến crawl

Lỗi 5xx cho biết máy chủ không thể hoàn tất request. Nếu xảy ra thường xuyên hoặc kéo dài, công cụ tìm kiếm có thể giảm tốc độ crawl và các URL có thể gặp khó khăn trong việc được cập nhật hoặc lập chỉ mục.

Các nguyên nhân thường gặp:

- Quá tải CPU, RAM, database hoặc connection pool.
- Timeout khi gọi API hoặc dịch vụ bên thứ ba.
- Lỗi ứng dụng sau khi deploy.
- CDN hoặc reverse proxy không kết nối được origin.
- DNS hoặc mạng không ổn định.
- WAF hoặc hệ thống bảo vệ chặn nhầm crawler.
- Tác vụ bảo trì hoặc giới hạn tốc độ không được cấu hình phù hợp.

Không nên chỉ tăng timeout hoặc mở rộng tài nguyên mà chưa xác định điểm nghẽn. Hãy xem log ứng dụng, metrics hạ tầng, thời gian phản hồi và request cụ thể.

### Xử lý 429 và 503

429 thường biểu thị rate limit. 503 thường biểu thị dịch vụ tạm thời không sẵn sàng. Nếu cần tạm ngừng phục vụ trong thời gian bảo trì, 503 có thể phù hợp; có thể dùng Retry-After để gợi ý thời điểm thử lại nếu hệ thống hỗ trợ.

Không dùng 503 kéo dài như cách chặn crawler. Nếu WAF giới hạn bot hợp lệ, cần kiểm tra quy tắc, xác minh bot và điều chỉnh ngưỡng phù hợp.

### Phân biệt lỗi máy chủ với lỗi trang

Một URL trả 404 có thể là nội dung đã bị gỡ có chủ đích, trong khi 500 thường là lỗi xử lý máy chủ. Cần kiểm tra tính đúng đắn của trạng thái:

- URL còn tồn tại trong CMS không?
- Có route tương ứng trong ứng dụng không?
- Lỗi có xảy ra theo vùng, thiết bị hoặc thời điểm không?
- Người dùng thật có gặp cùng lỗi không?
- Bot tìm kiếm có bị đối xử khác do WAF hoặc user-agent không?

## 9. Xác minh Googlebot và đọc server logs

Log máy chủ ghi lại request thực tế đến hạ tầng được ghi log. Nó giúp biết bot yêu cầu URL nào, vào thời điểm nào và nhận phản hồi gì. Tuy nhiên, chuỗi user-agent có thể bị giả mạo.

### Không tin user-agent đơn lẻ

Một request có user-agent chứa "Googlebot" chưa đủ chứng minh đó là Googlebot thật. Khi cần xác minh, sử dụng phương pháp chính thức của Google, chẳng hạn kiểm tra reverse DNS của IP rồi kiểm tra forward DNS để xác nhận IP trả về phù hợp. Với crawler khác, dùng phương thức xác minh tương ứng của nhà cung cấp.

Phân loại riêng:

- Googlebot đã xác minh.
- Bot tự nhận là Googlebot nhưng chưa xác minh.
- Crawler bên thứ ba.
- Bot giám sát hoặc bảo mật.
- Người dùng hoặc client chưa xác định.

### Trường log hữu ích

- Timestamp và múi giờ.
- Client IP hoặc IP được proxy chuyển tiếp.
- HTTP method.
- Request URL và query string.
- Status code.
- Response size.
- User-agent.
- Referrer nếu có.
- Request duration hoặc upstream latency.
- Hostname và node phục vụ request.

Một website dùng CDN, load balancer và origin server có thể cần ghép nhiều lớp log để biết request bị lỗi ở đâu. Nếu chỉ xem origin log, có thể bỏ qua request bị CDN hoặc WAF chặn trước khi đến origin.

### Chỉ số log nên tổng hợp

- Số request bot đã xác minh theo ngày.
- Số URL duy nhất được yêu cầu.
- Tỷ lệ 2xx, 3xx, 4xx và 5xx.
- Tỷ lệ 429 hoặc 403 đối với bot hợp lệ.
- Request đến URL quan trọng so với URL tham số.
- Last verified crawl theo nhóm URL.
- Thời gian phản hồi và số timeout.

Ví dụ:

    Tỷ lệ 5xx của bot =
    Request từ bot đã xác minh nhận 5xx
    / Tổng request từ bot đã xác minh × 100%

Luôn nêu rõ bộ lọc bot, khoảng thời gian và mẫu số. Tổng request không đồng nghĩa số URL duy nhất đã crawl; một URL có thể được yêu cầu nhiều lần.

## 10. Kết hợp crawl với sitemap và internal links

Google phát hiện URL qua nhiều nguồn, trong đó có sitemap và liên kết. Nếu URL quan trọng không được phát hiện hoặc ít được crawl, hãy kiểm tra cách website dẫn bot đến trang.

### Sitemap

Sitemap nên ưu tiên URL chuẩn mà website muốn công cụ tìm kiếm khám phá. Kiểm tra:

- URL có trả 200 không?
- Có canonical tự tham chiếu hoặc canonical đúng không?
- Có noindex hoặc robots block ngoài ý muốn không?
- Có redirect sang URL khác không?
- Sitemap có chứa URL cũ hoặc tham số không cần thiết không?
- Lastmod có phản ánh thay đổi thực tế không?

URL trong sitemap không được bảo đảm sẽ được lập chỉ mục. Sitemap hỗ trợ discovery và cung cấp thông tin, không thay thế chất lượng nội dung hoặc các tín hiệu chuẩn hóa.

### Internal links

Kiểm tra trang quan trọng có liên kết nội bộ crawlable từ những trang liên quan không. Nếu URL chỉ tồn tại trong sitemap mà không có liên kết nội bộ, cấu trúc khám phá có thể yếu.

Các lỗi thường gặp:

- Liên kết nội bộ trỏ đến URL redirect.
- Trang quan trọng quá sâu trong kiến trúc.
- Liên kết chỉ được tạo sau thao tác JavaScript mà crawler khó khám phá.
- Trang orphan không có internal links.
- Menu hoặc phân trang bị chặn hay không tạo liên kết HTML phù hợp.

Sửa internal links để trỏ trực tiếp đến URL chuẩn và bảo đảm trang quan trọng có đường dẫn khám phá hợp lý.

## 11. Kiểm tra rendering và tài nguyên phụ thuộc

Một URL có thể trả mã 200 nhưng nội dung chính không xuất hiện trong phiên bản được render. Điều này có thể xảy ra khi nội dung phụ thuộc JavaScript, API, cookie hoặc tài nguyên bị chặn.

### Các dấu hiệu cần kiểm tra

- HTML ban đầu gần như rỗng, nội dung được tạo hoàn toàn bằng JavaScript.
- API trả 401, 403, 429 hoặc 5xx.
- CSS/JS quan trọng bị chặn bởi robots.txt.
- Nội dung chỉ xuất hiện sau tương tác hoặc đăng nhập.
- Lỗi hydration hoặc exception khiến ứng dụng không render.
- Nội dung chính được tải sau thời gian dài hoặc phụ thuộc script bên thứ ba.

### Quy trình kiểm tra

1. So sánh HTML response ban đầu với DOM sau render.
2. Dùng URL Inspection Live Test để xem trang Google có thể truy cập.
3. Kiểm tra ảnh chụp hoặc thông tin tài nguyên nếu công cụ cung cấp.
4. Kiểm tra console và network trong trình duyệt.
5. Xác minh API và tài nguyên cần thiết trả mã phù hợp.
6. Đảm bảo nội dung quan trọng không chỉ xuất hiện sau hành động người dùng mà crawler không thực hiện.

Không phải website dùng JavaScript đều gặp vấn đề SEO. Cần xác định nội dung nào không được render và URL nào bị ảnh hưởng.

## 12. Ma trận chẩn đoán theo dấu hiệu

| Dấu hiệu | Nguyên nhân có thể | Nguồn xác minh | Hướng xử lý |
|---|---|---|---|
| URL quan trọng không được phát hiện | Thiếu internal links, sitemap thiếu hoặc URL không có nguồn discovery | Crawl, sitemap, Search Console | Bổ sung đường dẫn và cập nhật sitemap |
| Discovered - currently not indexed | Google đã phát hiện nhưng chưa crawl/đưa vào chỉ mục | Page indexing, URL Inspection, log | Kiểm tra chất lượng URL, ưu tiên crawl và lỗi máy chủ |
| Crawled - currently not indexed | Đã crawl nhưng chưa chọn lập chỉ mục | URL Inspection, nội dung, canonical | Kiểm tra trùng lặp, chất lượng và mục đích trang |
| Blocked by robots.txt | Quy tắc robots chặn URL | robots.txt, URL Inspection | Sửa quy tắc nếu chặn nhầm |
| Excluded by noindex | Meta/header noindex | HTML, response headers, CMS | Gỡ chỉ thị nếu URL cần lập chỉ mục |
| Google chọn canonical khác | Tín hiệu canonical không nhất quán hoặc nội dung tương tự | URL Inspection, crawl, sitemap, links | Chuẩn hóa canonical và các tín hiệu liên quan |
| URL trả 3xx nhiều bước | Redirect chain hoặc routing nhiều lớp | Crawl, HTTP headers, log | Rút gọn đến đích cuối và sửa links |
| URL trả 404/410 | Nội dung bị xóa hoặc route sai | CMS, crawl, log | Giữ mã nếu gỡ có chủ đích; khôi phục hoặc redirect khi có trang thay thế phù hợp |
| URL trả 5xx/timeout | Máy chủ, CDN, API hoặc WAF lỗi | Logs, metrics, URL Inspection | Sửa nguyên nhân hạ tầng/ứng dụng |
| URL trả 200 nhưng không có nội dung | Soft 404 hoặc lỗi render | HTML, DOM render, nội dung | Sửa nội dung hoặc trạng thái HTTP |
| Clicks giảm nhưng URL vẫn indexed | Vị trí, CTR, truy vấn hoặc SERP thay đổi | Search Console Performance, SERP | Điều tra khả năng cạnh tranh và nhu cầu |

Ma trận giúp chọn hướng điều tra, không thay thế việc xác minh URL và thời điểm cụ thể. Một URL có thể đồng thời gặp canonical sai và lỗi máy chủ.

## 13. Quy trình điều tra một sự cố diện rộng

Khi nhiều URL cùng mất impressions hoặc chuyển sang trạng thái chưa lập chỉ mục, nên điều tra theo thứ tự:

1. **Khoanh vùng:** xác định thư mục, template, ngôn ngữ, hostname và thời điểm bắt đầu.
2. **Kiểm tra trạng thái Search Console:** chọn nhóm URL đại diện, xem lý do chưa lập chỉ mục và Google-selected canonical.
3. **Crawl mẫu URL:** kiểm tra mã HTTP, redirect, robots, noindex, canonical, sitemap và liên kết nội bộ.
4. **Đọc log:** xác minh bot, request, status code, latency và phạm vi node/CDN.
5. **Kiểm tra cấu hình:** xem lịch sử deploy, CMS, routing, WAF, DNS và robots.
6. **Tìm nguyên nhân chung:** xác định template, quy tắc hoặc thành phần hạ tầng tạo lỗi cho nhiều URL.
7. **Đánh giá phạm vi tác động:** số URL quan trọng, clicks/impressions lịch sử, chuyển đổi và thị trường.
8. **Sửa có kiểm soát:** thử trên nhóm nhỏ nếu rủi ro cao, kiểm tra trước khi mở rộng.
9. **Xác minh:** crawl lại, kiểm tra live URL, log và Search Console.
10. **Theo dõi:** ghi ngày sửa và quan sát kết quả sau khi crawler xử lý lại.

### Ví dụ: deploy làm toàn bộ trang danh mục bị noindex

Một website phát hành template mới. Sau đó, nhiều trang danh mục giảm impressions. Search Console cho thấy một nhóm URL chuyển sang trạng thái Excluded by noindex.

Điều tra:

- Crawl xác nhận các trang danh mục trả 200 nhưng có meta robots noindex.
- HTML response cho thấy thẻ được sinh từ template.
- CMS không có cấu hình noindex riêng cho từng trang.
- Lịch sử deploy cho thấy biến môi trường production kế thừa cấu hình staging.

Nguyên nhân gốc là template sinh chỉ thị noindex trên production. Hành động:

1. Sửa cấu hình môi trường và template.
2. Kiểm tra HTML của nhiều URL danh mục.
3. Xác minh robots.txt không chặn các URL cần đọc lại.
4. Chạy crawl lại và dùng URL Inspection Live Test.
5. Theo dõi Page indexing report sau khi Google crawl lại.

Không cần viết lại nội dung danh mục nếu nguyên nhân đã được xác minh là chỉ thị noindex sai.

## 14. Ưu tiên khắc phục và kiểm soát rủi ro

Ưu tiên nên dựa trên tác động, phạm vi, độ chắc chắn và khả năng khắc phục.

| Mức | Ví dụ | Hành động |
|---|---|---|
| P1 – Khẩn cấp | Robots chặn toàn site hoặc thư mục trọng yếu; nhiều 5xx; chứng chỉ hoặc DNS khiến website không truy cập | Xử lý ngay, phối hợp kỹ thuật/hạ tầng và xác minh sau sửa |
| P2 – Cao | Canonical/noindex sai trên template quan trọng; redirect diện rộng đến đích sai | Sửa nguyên nhân gốc và kiểm tra mẫu URL |
| P3 – Trung bình | Redirect chain, internal links đến URL cũ, sitemap có URL không chuẩn | Đưa vào sprint kỹ thuật phù hợp |
| P4 – Thấp | URL ít giá trị, vấn đề đơn lẻ không ảnh hưởng mục tiêu | Theo dõi hoặc xử lý khi có nguồn lực |

### Các tiêu chí đánh giá

- Giá trị tìm kiếm và kinh doanh của URL.
- Số URL và template bị ảnh hưởng.
- Thời gian lỗi đã tồn tại.
- Mức độ chắc chắn của nguyên nhân.
- Tác động đến người dùng và chuyển đổi.
- Khả năng sửa và rủi ro phát sinh lỗi mới.
- Phụ thuộc vào release, nhà cung cấp hoặc hạ tầng.

Không xóa hàng loạt URL hoặc chặn tham số chỉ để làm giảm số cảnh báo crawler. Một thay đổi diện rộng có thể làm mất những trang vẫn có nhu cầu và giá trị.

### Chuẩn bị rollback

Với thay đổi robots, canonical, redirect hoặc routing, cần lưu cấu hình cũ và xác định cách khôi phục. Kiểm tra trên môi trường staging khi có thể, sau đó triển khai theo phạm vi nhỏ và xác minh trước khi mở rộng.

## 15. Xác minh sau khắc phục

Một thay đổi được triển khai thành công về kỹ thuật chưa có nghĩa Google đã cập nhật chỉ mục. Cần phân biệt:

- **Kiểm tra tức thời:** HTML, headers, HTTP status, redirect, robots, canonical và rendering sau khi deploy.
- **Kiểm tra crawl:** log cho thấy bot đã truy cập phiên bản mới và nhận phản hồi phù hợp.
- **Kiểm tra indexing:** Search Console cập nhật trạng thái URL hoặc canonical sau khi Google xử lý lại.
- **Kiểm tra hiệu suất:** impressions, clicks, CTR và conversions thay đổi theo thời gian.

### Checklist xác minh theo loại sửa

| Thay đổi | Kiểm tra tức thời | Theo dõi tiếp |
|---|---|---|
| Robots.txt | Quy tắc và URL test | Crawl log, Page indexing |
| Noindex | HTML và X-Robots-Tag | URL Inspection, trạng thái index |
| Canonical | User-declared canonical, sitemap, links | Google-selected canonical |
| Redirect | Mã HTTP, Location, số bước và đích cuối | Crawl, indexing, clicks |
| Lỗi 5xx | Status, latency, log ứng dụng và CDN | Request bot, uptime và indexing |
| Rendering | DOM, API, tài nguyên và ảnh chụp live test | Crawl và khả năng hiểu nội dung |

Không yêu cầu lập chỉ mục lại liên tục nếu URL chưa được sửa hoặc vẫn bị chặn. Gửi yêu cầu indexing không thay thế việc khắc phục nguyên nhân và không bảo đảm thời gian lập chỉ mục.

### Ghi lại trước và sau

Lưu:

- URL mẫu và danh sách URL thuộc phạm vi.
- Cấu hình trước/sau.
- Ngày giờ triển khai.
- Người thực hiện.
- Kết quả crawl và HTTP.
- Log bot trước/sau nếu có.
- Trạng thái Search Console và ngày kiểm tra.
- Chỉ số hiệu suất sau thời gian phù hợp.

Nếu vấn đề vẫn tồn tại, kiểm tra xem Google đã crawl lại chưa, có cache hoặc CDN cũ không, và lỗi có còn ở các URL khác cùng template không.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Đồng nhất crawl thành indexing | Kết luận sai khi URL trả 200 nhưng chưa được chọn index | Tách trạng thái crawl, rendering và indexing |
| Dùng robots.txt để loại URL khỏi chỉ mục trong mọi trường hợp | Crawler có thể không đọc được noindex | Chọn cơ chế theo mục tiêu và tài liệu chính thức |
| Coi canonical là lệnh bắt buộc | Bỏ qua tín hiệu khác và nội dung thực tế | Xem canonical là tín hiệu, đối chiếu Google-selected |
| Redirect mọi URL lỗi về trang chủ | Tạo đích không liên quan và soft 404 | Giữ 404/410 khi không có trang thay thế; redirect khi tương đương |
| Chỉ kiểm tra URL mẫu | Bỏ sót lỗi ở các biến thể/template khác | Kiểm tra mẫu đại diện và phạm vi toàn nhóm |
| Tin user-agent để xác định Googlebot | Log có thể chứa bot giả mạo | Xác minh IP/DNS theo hướng dẫn chính thức |
| Chỉ xem origin log | Bỏ qua lỗi tại CDN, WAF hoặc proxy | Kết hợp log các lớp hạ tầng |
| Sửa nội dung khi lỗi do noindex hoặc 5xx | Không giải quyết nguyên nhân gốc | Chẩn đoán đúng lớp trước khi hành động |
| Nhấn request indexing ngay sau khi phát hiện lỗi | URL chưa sửa vẫn không thể được lập chỉ mục | Sửa, kiểm tra live URL rồi mới yêu cầu |
| Coi không có dữ liệu là trạng thái tốt | Bỏ qua URL chưa đủ dữ liệu hoặc ngoài phạm vi báo cáo | Ghi rõ unknown/no data và kiểm tra nguồn khác |

## 17. Checklist điều tra crawl, index, canonical, redirect và lỗi máy chủ

Khoanh vùng:

- [ ] Đã xác định URL, nhóm trang, hostname, thị trường và thời điểm lỗi.
- [ ] Đã phân biệt discovery, crawling, rendering, indexing và serving.
- [ ] Đã lập timeline thay đổi website và sự cố hạ tầng.

Kiểm tra crawl và indexing:

- [ ] Đã xem Page indexing report và URL Inspection.
- [ ] Đã kiểm tra robots.txt và quy tắc khớp với URL.
- [ ] Đã kiểm tra meta robots và X-Robots-Tag.
- [ ] Đã kiểm tra sitemap và internal links.
- [ ] Đã xác minh nội dung chính được render và truy cập.

Kiểm tra canonical và redirect:

- [ ] Đã so sánh user-declared với Google-selected canonical.
- [ ] Đã kiểm tra canonical có trỏ đến URL hợp lệ, tương đương.
- [ ] Đã kiểm tra redirect code, Location, chain và loop.
- [ ] Đã xác minh đích cuối phù hợp và internal links trỏ trực tiếp đến URL chuẩn.
- [ ] Đã giữ 404/410 khi nội dung bị gỡ có chủ đích và không có trang thay thế phù hợp.

Kiểm tra máy chủ:

- [ ] Đã phân tích 4xx, 429, 5xx và timeout theo URL/thời điểm.
- [ ] Đã kiểm tra DNS, CDN, WAF, reverse proxy và origin khi cần.
- [ ] Đã xác minh bot tìm kiếm thay vì chỉ tin user-agent.
- [ ] Đã đối chiếu log request, status code và latency.

Khắc phục và theo dõi:

- [ ] Đã xác định nguyên nhân gốc và phạm vi ảnh hưởng.
- [ ] Đã chọn mức ưu tiên và owner.
- [ ] Đã lưu cấu hình trước sửa và kế hoạch rollback.
- [ ] Đã kiểm tra tức thời sau deploy bằng crawl/HTTP/Live Test.
- [ ] Đã theo dõi log bot, trạng thái indexing và hiệu suất sau đó.
- [ ] Đã ghi lại bằng chứng, ngày sửa và giới hạn còn lại.

Điều tra crawl, index, canonical, redirect và lỗi máy chủ theo đúng thứ tự giúp đội ngũ phân biệt URL không được phát hiện, không thể crawl, không thể render, không được chọn lập chỉ mục và không được hiển thị cho truy vấn. Khi kết hợp Search Console, crawl, log và lịch sử triển khai, nhóm có thể tìm nguyên nhân gốc, sửa đúng lớp và xác minh kết quả thay vì xử lý triệu chứng bằng những thay đổi rời rạc.
