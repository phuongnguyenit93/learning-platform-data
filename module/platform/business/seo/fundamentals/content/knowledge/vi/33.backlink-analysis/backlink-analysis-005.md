# Kiểm tra liên kết mất, liên kết hỏng và thay đổi URL đích

Backlink có thể biến mất khỏi trang nguồn, trỏ đến một URL không còn tồn tại hoặc tiếp tục hoạt động qua một chuỗi chuyển hướng sau khi website đổi cấu trúc URL. Ba tình huống này trông giống nhau trong một số báo cáo công cụ SEO, nhưng nguyên nhân và cách xử lý khác nhau. Nếu chỉ nhìn thấy số backlink giảm rồi lập tức liên hệ website nguồn hoặc tạo redirect hàng loạt, đội SEO có thể tốn công vào những link không còn giá trị, bỏ sót lỗi kỹ thuật trên website hoặc chuyển người dùng đến một trang không liên quan.

Kiểm tra backlink cần bắt đầu bằng việc xác định chính xác điều gì đã thay đổi: trang đặt link có còn truy cập được không, liên kết còn xuất hiện trong nội dung không, thuộc tính của link có đổi không, URL đích trả mã HTTP nào, redirect có dẫn đến nội dung tương đương không và công cụ đang báo mất link dựa trên lần crawl nào. Một backlink bị đánh dấu Lost trong công cụ bên thứ ba chưa đủ để kết luận rằng website đã mất liên kết trong mắt Google hoặc mất giá trị xếp hạng.

Bài học này hướng dẫn cách phân biệt backlink mất, backlink hỏng và URL đích thay đổi; thu thập dữ liệu từ Search Console và công cụ backlink; xác minh trang nguồn và trang đích; phân tích mã HTTP, canonical và redirect chain; quyết định khôi phục, chuyển hướng hoặc liên hệ chủ website; ưu tiên xử lý theo giá trị thực; và xây dựng quy trình giám sát sau khi sửa.

Sau bài học này, người học có thể:

- Phân biệt link bị gỡ khỏi trang nguồn với backlink trỏ đến URL đích lỗi.
- Nhận diện trường hợp link vẫn tồn tại nhưng URL đích đã chuyển hướng.
- Đọc dữ liệu backlink mà không xem báo cáo của một công cụ là dữ liệu đầy đủ tuyệt đối.
- Xác minh trạng thái trang nguồn, thẻ link, thuộc tính rel, URL đích và redirect.
- Phân tích các mã HTTP 200, 3xx, 4xx và 5xx trong quá trình điều tra.
- Xử lý URL cũ bằng cách khôi phục nội dung, redirect đến trang thay thế tương đương hoặc trả 404/410 đúng trường hợp.
- Phát hiện redirect chain, redirect loop, soft 404 và chuyển hướng sai đích.
- Ưu tiên link cần phục hồi dựa trên mức độ liên quan, traffic giới thiệu và giá trị của trang đích.
- Liên hệ chủ website với yêu cầu cập nhật link cụ thể, có căn cứ.
- Phân biệt link nofollow, sponsored, ugc và link có khả năng truyền tín hiệu xếp hạng.
- Tránh dùng Disavow cho backlink bị mất hoặc chỉ có chỉ số chất lượng thấp.
- Lập bảng theo dõi, kiểm tra sau sửa và báo cáo kết quả.

## 1. Ba tình huống cần phân biệt

Khi một công cụ báo backlink giảm, hãy xác định tình huống thuộc nhóm nào trước khi hành động.

### Backlink bị mất (lost backlink)

Backlink bị mất là liên kết từng được phát hiện trên một trang bên ngoài nhưng ở lần kiểm tra sau, công cụ không còn xác nhận được liên kết đó theo cách nó từng ghi nhận. Có thể vì:

- Chủ website đã gỡ link.
- Trang nguồn bị xóa hoặc không truy cập được.
- Trang nguồn chuyển hướng sang URL khác.
- Trang nguồn đổi canonical hoặc trạng thái indexability.
- Redirect giữa trang nguồn hoặc URL đích bị hỏng.
- Crawler của công cụ gặp lỗi tạm thời hoặc bị chặn.

“Lost” là trạng thái theo cách ghi nhận của công cụ. Cần kiểm tra trực tiếp trước khi kết luận link đã thực sự bị gỡ.

### Backlink hỏng (broken backlink)

Backlink hỏng là liên kết vẫn được đặt trên một trang bên ngoài, nhưng URL đích của liên kết dẫn đến trang lỗi hoặc không còn nội dung phù hợp. Ví dụ:

~~~text
Trang nguồn: https://publisher.example/article/
Liên kết:    https://www.example.com/dich-vu-cu/
Kết quả:     HTTP 404 Not Found
~~~

Trong tình huống này, link vẫn tồn tại trên trang nguồn. Vấn đề nằm ở URL đích của website được liên kết.

### URL đích đã thay đổi (changed target URL)

URL đích có thể đã chuyển sang một địa chỉ mới:

~~~text
URL cũ: https://www.example.com/huong-dan-cu/
URL mới: https://www.example.com/huong-dan-moi/
~~~

Nếu URL cũ chuyển hướng 301 hoặc 308 đến URL mới có nội dung tương đương, người dùng vẫn có thể đến đúng nội dung. Backlink không nhất thiết bị hỏng, nhưng link có thể đang đi qua redirect và cần được kiểm tra.

### Trang nguồn không truy cập được

Trang đặt backlink có thể trả 404, 5xx, chuyển hướng, yêu cầu đăng nhập hoặc chặn crawler. Một công cụ có thể đánh dấu link là mất vì không thể đọc trang nguồn, dù chủ website chưa gỡ liên kết.

### Bảng phân biệt

| Tình huống | Link trên trang nguồn | URL đích | Hành động đầu tiên |
|---|---|---|---|
| Link bị gỡ | Không còn | Có thể vẫn hoạt động | Xác minh trang nguồn và thay đổi nội dung |
| Backlink hỏng | Còn | 404, 410 hoặc lỗi khác | Kiểm tra URL đích và nội dung thay thế |
| URL đích đổi | Còn, vẫn trỏ URL cũ | Redirect hoặc URL mới | Kiểm tra đích cuối và tính tương đương |
| Trang nguồn lỗi | Chưa xác định được | Có thể vẫn hoạt động | Kiểm tra HTTP và khả năng truy cập trang nguồn |
| Crawler báo mất nhầm | Có thể vẫn còn | Có thể vẫn hoạt động | Crawl lại và xác minh thủ công |

Không dùng một cách sửa cho cả năm tình huống.

## 2. Vì sao backlink thay đổi?

Một thay đổi backlink có thể xuất phát từ website nguồn, website đích hoặc hệ thống thu thập dữ liệu.

### Nguyên nhân ở trang nguồn

- Biên tập viên xóa liên kết khi cập nhật bài.
- Bài viết bị gỡ hoặc hợp nhất.
- Website đổi CMS hoặc cấu trúc URL.
- Trang nguồn trả 404/410 hoặc lỗi máy chủ.
- Trang nguồn redirect sang trang khác.
- Trang nguồn thêm noindex hoặc thay đổi canonical.
- Link chuyển sang một URL khác.
- Link vẫn còn nhưng thuộc tính rel thay đổi.
- Crawler không được phép truy cập hoặc không render được nội dung.

### Nguyên nhân ở website nhận link

- Trang đích bị xóa hoặc đổi slug.
- Redirect cũ bị gỡ hoặc cấu hình sai.
- URL đích trả 404, 410, 403 hoặc 5xx.
- Domain, DNS hoặc chứng chỉ TLS gặp lỗi.
- Trang đích chuyển sang nội dung khác không tương đương.
- Trang đích bị canonical sang một URL khác.
- Website chặn bot hoặc yêu cầu xác thực.
- Quy tắc rewrite, trailing slash hoặc phân biệt chữ hoa/thường thay đổi.

### Nguyên nhân do công cụ thu thập

- Crawler chưa crawl lại trang nguồn.
- Crawler bị chặn bởi firewall, CDN hoặc rate limit.
- Trang nguồn phản hồi chậm hoặc lỗi tạm thời.
- JavaScript hoặc cookie làm crawler không thấy link.
- Công cụ thay đổi chỉ mục, bộ lọc hoặc cách phân loại link.
- Dữ liệu của công cụ đã cũ so với trạng thái hiện tại.

Một backlink được công cụ đánh dấu Lost có thể quay lại sau lần crawl tiếp theo nếu nguyên nhân chỉ là lỗi tạm thời. Vì vậy cần lưu thời điểm phát hiện và thời điểm xác minh.

## 3. Nguồn dữ liệu để theo dõi backlink

Không có một công cụ duy nhất nhìn thấy toàn bộ backlink trên Internet. Mỗi nguồn có phạm vi thu thập, lịch crawl và cách chuẩn hóa URL riêng.

### Google Search Console — Links report

Links report cho biết các liên kết Google đã phát hiện đến website:

- Top linking sites.
- Top linked pages.
- Top linking text.
- Các trang nguồn liên kết đến một URL đích.
- Các URL đích được liên kết nhiều.

Có thể dùng báo cáo để đối chiếu link profile và xem trang nào đang nhận liên kết. Tuy nhiên:

- Báo cáo không phải danh sách đầy đủ mọi backlink.
- Bảng có giới hạn số dòng và có thể chỉ hiển thị mẫu.
- URL được nhóm theo canonical và có thể được chuẩn hóa.
- Dữ liệu bao gồm link Google từng tìm thấy; link có thể đã bị gỡ hoặc trang nguồn có thể không còn tồn tại.
- Báo cáo không phải công cụ giám sát real-time từng lần link được thêm hoặc gỡ.
- Báo cáo không cho biết đầy đủ thuộc tính nofollow của từng link; cần kiểm tra rel trực tiếp trên trang nguồn.

Vì vậy, không nên dùng chênh lệch giữa hai lần export làm bằng chứng duy nhất rằng backlink đã mất.

### Công cụ backlink của bên thứ ba

Các công cụ như Ahrefs, Semrush, Majestic và những crawler tương tự có thể cung cấp:

- Ngày phát hiện đầu tiên và lần crawl gần nhất.
- Trang nguồn và URL đích.
- Anchor text và ngữ cảnh.
- Thuộc tính link nếu crawler nhận diện được.
- Trạng thái lost, new hoặc broken theo taxonomy của công cụ.
- Chỉ số ước tính về domain hoặc page strength.

Các chỉ số và nhãn trạng thái là dữ liệu riêng của từng nhà cung cấp. Một công cụ báo Lost không có nghĩa Google đã xác nhận mất link.

### Server logs và analytics

Log máy chủ giúp kiểm tra yêu cầu đến URL đích, mã phản hồi, bot và thời điểm lỗi. Analytics có thể cho biết referral traffic từ một nguồn nếu dữ liệu được ghi nhận.

Các nguồn này không thay thế nhau:

| Nguồn | Trả lời tốt câu hỏi nào? | Giới hạn |
|---|---|---|
| Search Console | Google đã phát hiện những liên kết nào? | Không đầy đủ và không real-time |
| Backlink crawler | Công cụ đã thấy link ở lần crawl nào, trạng thái gì? | Phụ thuộc coverage và lịch crawl |
| Browser/manual check | Link hiện có trên trang nguồn không? | Chỉ kiểm tra được URL cụ thể |
| Server logs | URL đích đã nhận request và trả mã gì? | Không phải mọi click đều xuất hiện hoặc xác định được nguồn |
| Analytics | Có traffic giới thiệu được ghi nhận không? | Bị ảnh hưởng bởi consent, referrer và tracking |

### Tạo baseline trước khi so sánh

Khi bắt đầu audit:

1. Export dữ liệu từ nguồn đang dùng.
2. Ghi ngày export và phạm vi property.
3. Chuẩn hóa URL nguồn và URL đích.
4. Lưu lần phát hiện đầu và lần crawl cuối nếu có.
5. Ghi công cụ cung cấp trạng thái.
6. So sánh theo cùng nguồn và cùng khoảng thời gian.

Không trộn số liệu từ hai công cụ rồi kết luận số backlink tăng hoặc giảm nếu cách đếm khác nhau.

## 4. Xây dựng bảng kiểm kê backlink

Một bảng kiểm kê tốt giúp phân biệt link có vấn đề thật với trạng thái tạm thời hoặc sai lệch crawler.

### Các trường dữ liệu nên lưu

| Trường | Mục đích |
|---|---|
| Source URL | Trang đặt backlink |
| Source domain | Domain của trang nguồn |
| Target URL as linked | URL thực tế trong href |
| Final target URL | URL cuối sau redirect |
| Anchor text | Văn bản liên kết |
| Surrounding context | Đoạn văn xung quanh link |
| Link rel | follow, nofollow, sponsored, ugc nếu xác định được |
| First seen | Lần đầu công cụ phát hiện |
| Last seen | Lần cuối công cụ xác nhận |
| Source HTTP status | Mã phản hồi của trang nguồn |
| Target HTTP status | Mã phản hồi của URL đích |
| Redirect chain | Các bước chuyển hướng |
| Canonical | Canonical của trang nguồn và đích khi cần |
| Tool/status | Công cụ và nhãn trạng thái |
| Manual verification | Kết quả kiểm tra trực tiếp |
| Root cause | Nguyên nhân đã xác minh hoặc giả thuyết |
| Action | Việc cần thực hiện |
| Owner/date | Người xử lý và ngày kiểm tra |

### Không bỏ qua ngữ cảnh

Một link trong bài hướng dẫn chuyên sâu có thể hữu ích hơn một link ở footer sitewide dù chỉ số domain của nguồn thấp hơn. Lưu tiêu đề trang, đoạn văn quanh link và mục đích của liên kết để đánh giá đúng.

### Chuẩn hóa URL nhưng giữ URL gốc

Có thể tạo thêm trường normalized URL để gom:

- http/https.
- www/non-www.
- Slash cuối.
- Query parameter tracking.
- Chữ hoa/chữ thường nếu máy chủ không phân biệt.

Tuy nhiên, vẫn phải giữ URL nguyên bản từ nguồn để kiểm tra redirect và xác định link thực tế.

## 5. Xác minh backlink có thực sự bị mất

Trước khi liên hệ chủ website, hãy kiểm tra trực tiếp trang nguồn.

### Quy trình xác minh

1. Mở Source URL trong trình duyệt.
2. Xác nhận trang có truy cập được và trả nội dung dự kiến.
3. Tìm anchor text hoặc URL đích cũ.
4. Kiểm tra link trong HTML source hoặc DOM đã render.
5. Ghi lại href hiện tại.
6. Kiểm tra thuộc tính rel của thẻ a.
7. Xác định link đã bị gỡ, đổi đích hay chỉ bị thay đổi thuộc tính.
8. Kiểm tra lại bằng một lần crawl khác nếu có dấu hiệu lỗi tạm thời.

### Phân biệt link bị ẩn với link bị gỡ

Link có thể nằm trong tab, accordion hoặc nội dung tải sau khi người dùng tương tác. Cần xem HTML và DOM sau render, không chỉ tìm trong phần văn bản đang nhìn thấy.

Không phải mọi link được tạo bằng JavaScript đều bị Google bỏ qua. Cần kiểm tra link có thể được phát hiện và truy cập như thế nào, thay vì suy đoán từ cách trang hiển thị.

### Kiểm tra anchor và href

Có thể xảy ra:

- Anchor text vẫn còn nhưng href đã đổi.
- Href vẫn còn nhưng anchor text thay đổi.
- Link chuyển thành plain text.
- Link bị thêm rel=nofollow hoặc rel=sponsored.
- Link được thay bằng một URL redirect.
- Link chỉ còn trong nội dung cũ hoặc bản cache của công cụ.

Ghi nhận thay đổi cụ thể. “Link còn” chưa đủ để kết luận link giữ nguyên trạng thái.

### Khi nào cần chờ và crawl lại?

Nếu trang nguồn trả 5xx, timeout hoặc crawler bị rate limit, hãy kiểm tra lại sau khi dịch vụ ổn định. Không yêu cầu chủ website khôi phục link nếu chưa xác minh link đã bị xóa.

## 6. Đọc các trạng thái mất link trong công cụ SEO

Các nhãn dưới đây thường gặp trong công cụ backlink, nhưng tên gọi và quy tắc phân loại có thể khác nhau theo nhà cung cấp.

| Nhóm trạng thái | Ý nghĩa thường gặp | Cần xác minh |
|---|---|---|
| Link removed | Trang nguồn còn sống nhưng link không còn | Link đã bị gỡ hay đổi href? |
| Not found | Crawler không truy cập được trang nguồn | 404 thật hay lỗi tạm thời? |
| Crawl error | Trang nguồn trả mã khác 200 hoặc crawler không đọc được | HTTP status, firewall, timeout |
| 301/302 redirect | Trang nguồn chuyển sang URL khác | Trang đích redirect có còn link không? |
| Noindex | Trang nguồn được đánh dấu noindex | Nội dung và link có còn không? |
| Not canonical anymore | Trang nguồn khai báo canonical sang URL khác | Canonical mới có chứa link không? |
| Broken redirect | Chuỗi redirect đến trang đích bị lỗi | URL nào trong chain lỗi? |
| Dropped | Trang nguồn không còn trong chỉ mục crawler | Do chất lượng dữ liệu hay thay đổi thực tế? |

### Nhãn công cụ không phải phán quyết của Google

Ví dụ, một công cụ có thể coi link từ trang noindex là Lost trong hệ thống của nó. Điều đó không chứng minh rằng Google đã xóa link hoặc bỏ qua toàn bộ tín hiệu từ trang nguồn. Cần tách trạng thái trong báo cáo khỏi kết luận về tác động tìm kiếm.

### Không cộng tất cả trạng thái thành “backlink bị gỡ”

Hãy phân loại:

- Link bị gỡ thật.
- Trang nguồn lỗi.
- Redirect ở nguồn.
- URL đích lỗi.
- URL đích đã đổi.
- Thay đổi thuộc tính rel.
- Crawler không xác minh được.

Chỉ sau khi phân loại mới tính số link cần xử lý.

## 7. Kiểm tra trang nguồn và mã HTTP

Trang nguồn là nơi đặt backlink. Trạng thái của trang này có thể ảnh hưởng đến khả năng xác minh link.

### HTTP 200

Trang trả 200 và có nội dung. Tiếp tục kiểm tra HTML/DOM để xác nhận link còn hay đã bị gỡ.

### HTTP 301 hoặc 308

Trang nguồn đã chuyển vĩnh viễn. Kiểm tra URL cuối cùng:

- Trang đích mới có còn nội dung tương ứng không?
- Link cũ có được chuyển cùng nội dung không?
- Có redirect chain không?
- URL cuối có trả 200 không?

Nếu URL mới là phiên bản thay thế chính thức, crawler có thể cần thời gian để phát hiện lại link.

### HTTP 302 hoặc 307

Đây là redirect tạm thời. Kiểm tra xem thay đổi có chủ đích hay không, có thời hạn và có quay lại URL cũ không. Không tự đổi thành 301 chỉ vì muốn giữ backlink; chủ website nguồn kiểm soát redirect của họ.

### HTTP 404 hoặc 410

Trang nguồn không còn tồn tại hoặc đã bị gỡ có chủ đích. Nếu nội dung không còn, backlink từ trang đó không thể được khôi phục bằng cách sửa URL đích của website nhận link. Có thể tìm trang thay thế trên cùng website hoặc liên hệ biên tập viên nếu nội dung được chuyển.

### HTTP 5xx hoặc timeout

Lỗi máy chủ có thể tạm thời. Kiểm tra lại ở các thời điểm khác nhau, thử truy cập từ mạng khác và xem log nếu có quyền. Không kết luận link mất vĩnh viễn sau một lần 503.

### 403 hoặc bot blocked

Trang có thể chặn crawler nhưng vẫn mở được với người dùng. Xác minh bằng trình duyệt và xem liệu firewall/CDN có chặn user agent hoặc dải IP của crawler hay không. Một crawler bị chặn không chứng minh link đã bị xóa.

## 8. Kiểm tra URL đích và mã HTTP

URL đích là trang trên website của bạn mà backlink trỏ đến. Đây là nơi thường cần xử lý khi có broken backlink.

### HTTP 200

URL trả 200. Kiểm tra:

- Nội dung có đúng chủ đề link đang giới thiệu không?
- Trang có tải đầy đủ không?
- Có canonical hợp lý không?
- Có bị noindex ngoài dự kiến không?
- Người dùng có thể hoàn thành tác vụ mà link hứa hẹn không?

HTTP 200 không tự động có nghĩa trang hoạt động tốt. Một trang trả 200 nhưng chỉ hiển thị thông báo “không tìm thấy” có thể là soft 404.

### HTTP 301 và 308

Đây là redirect vĩnh viễn. Dùng khi URL thực sự đã chuyển sang một địa chỉ mới và nội dung đích tương đương hoặc thay thế phù hợp.

### HTTP 302 và 307

Đây là redirect tạm thời. Dùng khi việc chuyển hướng chỉ diễn ra trong thời gian ngắn và URL gốc dự kiến sẽ hoạt động lại.

### HTTP 404 và 410

- 404: server không tìm thấy tài nguyên tại URL.
- 410: tài nguyên đã bị gỡ và việc gỡ được xác định là có chủ đích.

Google xử lý 404 và 410 như trạng thái không còn nội dung để lập chỉ mục. Không cần tạo trang giả để tránh mã lỗi.

### HTTP 5xx

Là lỗi phía máy chủ. Kiểm tra ứng dụng, hosting, CDN, database, rate limit và log. Lỗi kéo dài có thể ảnh hưởng khả năng crawl và trải nghiệm người dùng.

### HTTP 403

Server từ chối yêu cầu. Kiểm tra quyền truy cập, firewall, WAF, cấu hình CDN và các quy tắc chặn bot. Không đổi URL nếu nguyên nhân thực sự là quyền truy cập.

## 9. Xác định URL đích đã đổi

Khi URL cũ không còn là trang chính, cần tìm trang mới có vai trò tương đương.

### Nguồn để tìm URL mới

- CMS hoặc lịch sử xuất bản.
- Redirect map trong lần migration.
- Sitemap hiện tại.
- Internal links.
- Canonical tag của URL cũ nếu trang vẫn trả nội dung.
- Trang danh mục hoặc bài viết thay thế.
- Search Console URL Inspection.
- Log server ghi nhận redirect.

### Đối chiếu nội dung

Không chọn URL mới chỉ vì có cùng từ khóa. So sánh:

- Chủ đề và mục đích.
- Đối tượng người đọc.
- Thông tin hoặc sản phẩm được đề cập.
- Phạm vi nội dung.
- Hành động người dùng có thể thực hiện.

Ví dụ, bài hướng dẫn bảo dưỡng máy lạnh không nên redirect sang trang chủ chỉ vì cùng website. Trang hướng dẫn bảo dưỡng mới hoặc trang dịch vụ bảo dưỡng có thể là lựa chọn phù hợp hơn nếu thực sự đáp ứng ý định của người dùng.

### Phân biệt đổi URL với đổi nội dung

Nếu URL mới nói về một chủ đề khác, redirect có thể gây hiểu nhầm. Hãy giữ nội dung tương đương hoặc trả trạng thái gỡ bỏ đúng cách thay vì ép mọi URL cũ vào một trang không liên quan.

## 10. Kiểm tra redirect chain

Redirect chain xảy ra khi một URL đi qua nhiều bước trước khi đến trang cuối.

Ví dụ:

~~~text
https://www.example.com/old/
  -> 301 https://www.example.com/archive/old/
  -> 302 https://www.example.com/new/
  -> 200 https://www.example.com/guides/new/
~~~

Mỗi bước có thể hoạt động riêng lẻ nhưng cả chuỗi làm tăng độ trễ và thêm điểm có thể lỗi.

### Các vấn đề cần phát hiện

- Redirect chain dài.
- Redirect loop.
- Một bước trả 404 hoặc 5xx.
- Đích cuối không tương đương nội dung.
- HTTP/HTTPS hoặc www/non-www không nhất quán.
- Redirect phụ thuộc user agent, cookie hoặc referrer.
- URL cuối bị noindex hoặc canonical sang trang khác.

### Cách xử lý

Nếu URL cũ cần chuyển vĩnh viễn, cập nhật redirect trực tiếp đến URL cuối phù hợp. Google khuyến nghị hạn chế redirect chain; nếu có thể, dùng một bước chuyển hướng server-side.

### Redirect loop

Ví dụ:

~~~text
/old/ -> /new/
/new/ -> /old/
~~~

Trình duyệt không thể đến trang cuối. Sửa rule để chỉ còn một đích chuẩn.

### Kiểm tra bằng công cụ

Có thể dùng:

- Browser developer tools.
- Công cụ kiểm tra redirect.
- curl hoặc lệnh tương đương.
- Crawler SEO.
- Log máy chủ.

Ghi lại từng URL, mã phản hồi và Location header để không bỏ sót bước trung gian.

## 11. Chọn cách xử lý URL cũ

Không phải mọi URL lỗi đều nên redirect. Chọn phương án theo trạng thái nội dung và ý định của người dùng.

| Tình trạng | Hành động phù hợp |
|---|---|
| Trang bị xóa nhầm, nội dung vẫn cần | Khôi phục trang tại URL cũ |
| Nội dung chuyển sang URL mới tương đương | 301/308 đến URL mới |
| Nội dung được hợp nhất vào trang khác có cùng mục đích | Redirect đến trang hợp nhất phù hợp |
| Nội dung đã hết giá trị và không có thay thế | Trả 404 hoặc 410 |
| Trang đang lỗi máy chủ tạm thời | Sửa lỗi 5xx, không vội redirect |
| Trang bị chặn do cấu hình sai | Sửa quyền truy cập hoặc WAF |
| Trang thay thế không tương đương | Không redirect cưỡng ép; cân nhắc 404/410 |

### Khôi phục nội dung

Nếu trang bị xóa nhầm và backlink vẫn có giá trị, khôi phục đúng nội dung ở URL cũ có thể là giải pháp tốt nhất. Kiểm tra bản sao lưu, CMS revision hoặc kho nội dung trước khi viết lại.

### Redirect vĩnh viễn

Dùng 301 hoặc 308 khi URL đã chuyển vĩnh viễn. Redirect cần đến một trang thay thế có nội dung hoặc mục đích tương đương.

### Trả 404 hoặc 410

Nếu nội dung đã bị gỡ và không có thay thế phù hợp, trả 404 hoặc 410. Không redirect tất cả URL lỗi về trang chủ. Google có thể coi chuyển hướng đến trang không liên quan là soft 404.

Không chặn các URL đã gỡ bằng robots.txt chỉ để ngăn bot truy cập. Google cần crawl URL để nhìn thấy mã 404/410 và xử lý việc gỡ khỏi chỉ mục. Hãy để URL trả đúng trạng thái HTTP.

### Trang 404 hữu ích

Trang 404 tùy chỉnh nên:

- Nêu rõ nội dung không còn tồn tại.
- Giữ điều hướng chung của website.
- Có tìm kiếm nội bộ hoặc liên kết đến danh mục liên quan.
- Cho phép người dùng quay lại hoặc báo link lỗi.
- Vẫn trả mã HTTP 404 thật.

## 12. Xử lý backlink trỏ đến URL cũ sau khi migration

Khi website đổi slug, domain hoặc cấu trúc, backlink ngoài website có thể vẫn trỏ đến URL cũ.

### Lập bản đồ URL cũ và mới

Trước migration, tạo mapping:

| URL cũ | URL mới | Lý do | Trạng thái |
|---|---|---|---|
| /guide-old/ | /guides/current/ | Nội dung được chuyển | 301 |
| /product-a-old/ | /products/a/ | Đổi cấu trúc URL | 301 |
| /event-2020/ | — | Nội dung hết hạn, không thay thế | 410 |

Đây là ví dụ minh họa. Mỗi mapping thực tế phải dựa trên nội dung tương đương.

### Kiểm tra toàn bộ backlink đến URL cũ

- Xác định URL cũ nào đang nhận backlink.
- Xếp hạng mức độ quan trọng của trang nguồn và trang đích.
- Kiểm tra redirect đang hoạt động.
- Xác nhận đích cuối trả 200 và nội dung phù hợp.
- Tìm các URL cũ còn được dùng trong internal links.
- Cập nhật sitemap chỉ chứa URL canonical hiện hành.

### Có cần yêu cầu website nguồn cập nhật link không?

Nếu backlink quan trọng và chủ website có thể cập nhật, hãy yêu cầu họ trỏ trực tiếp đến URL mới. Việc này giúp bỏ qua redirect và giữ thông tin chính xác. Tuy nhiên, redirect 301/308 đúng vẫn là biện pháp cần có cho người dùng và crawler truy cập URL cũ.

Không giả định mọi backlink ngoài website sẽ được cập nhật. Hãy bảo đảm redirect của chính website hoạt động ổn định.

## 13. Liên hệ chủ website để khôi phục hoặc cập nhật link

Chỉ liên hệ sau khi đã xác minh link bị gỡ hoặc đang trỏ đến URL cũ. Một yêu cầu rõ ràng và lịch sự có cơ hội được xử lý tốt hơn email hàng loạt.

### Chuẩn bị trước khi liên hệ

- URL trang nguồn.
- Vị trí hoặc đoạn nội dung có link cũ.
- URL cũ và URL mới nếu có.
- Lý do URL mới phù hợp hơn.
- Bằng chứng nội dung thay thế đang hoạt động.
- Tên người nhận hoặc bộ phận biên tập nếu xác định được.

### Mẫu email

~~~text
Subject: Cập nhật liên kết trong bài viết của bạn

Chào anh/chị,

Tôi đang xem lại bài viết tại [URL trang nguồn] và nhận thấy liên kết
đến [URL cũ] hiện không còn dẫn đến nội dung phù hợp.

Nội dung tương ứng hiện được chuyển sang:
[URL mới]

Nếu anh/chị thấy phù hợp với ngữ cảnh bài viết, anh/chị có thể cập nhật
liên kết sang URL mới để người đọc tiếp tục truy cập tài liệu.

Cảm ơn anh/chị đã dành thời gian kiểm tra.

Trân trọng,
[Tên]
~~~

### Nguyên tắc outreach

- Nêu đúng vấn đề và URL.
- Không yêu cầu anchor text tối ưu từ khóa một cách gượng ép.
- Không gây áp lực hoặc gửi lặp lại liên tục.
- Không đề nghị trả tiền để khôi phục link nhằm thao túng thứ hạng.
- Tôn trọng quyết định biên tập của chủ website.

Nếu link bị gỡ vì nội dung không còn phù hợp, hãy tìm hiểu lý do trước khi đề nghị đặt lại.

## 14. Đánh giá giá trị backlink trước khi xử lý

Không phải mọi backlink mất đều đáng phục hồi. Ưu tiên dựa trên giá trị đối với người dùng và website.

### Các yếu tố đánh giá

1. **Mức độ liên quan:** trang nguồn và ngữ cảnh link có liên quan đến chủ đề website không?
2. **Traffic giới thiệu:** link có mang người dùng thật đến website không?
3. **Giá trị trang đích:** URL nhận link có quan trọng với sản phẩm, dịch vụ hoặc kiến thức cốt lõi không?
4. **Độ tin cậy nguồn:** trang nguồn có nội dung biên tập, danh tiếng và chất lượng tốt không?
5. **Tính độc lập:** đây là một nguồn liên kết riêng hay hàng trăm link sitewide từ cùng một template?
6. **Ngữ cảnh anchor:** anchor có mô tả đúng nội dung và hữu ích không?
7. **Khả năng khôi phục:** có thể sửa URL đích hoặc liên hệ chủ website không?

### Không dựa vào một chỉ số bên thứ ba

Domain Rating, Domain Authority, Trust Flow hoặc các chỉ số tương tự là chỉ số ước tính của từng công cụ, không phải điểm xếp hạng chính thức của Google. Không loại bỏ một backlink chỉ vì chỉ số này thấp hoặc phục hồi một link chỉ vì chỉ số cao.

### Ma trận ưu tiên

| Mức | Dấu hiệu | Hành động |
|---|---|---|
| Cao | Nguồn liên quan, link biên tập, có referral traffic hoặc trang đích quan trọng | Xác minh ngay, sửa đích và liên hệ nếu cần |
| Trung bình | Nguồn phù hợp nhưng ít traffic hoặc link trỏ URL cũ có redirect | Kiểm tra mapping và cập nhật khi có thể |
| Thấp | Link lặp sitewide, ngữ cảnh yếu, nguồn ít liên quan, không có referral | Ghi nhận, không ưu tiên outreach |
| Cần xử lý spam | Có bằng chứng link scheme hoặc manual action liên quan | Điều tra theo chính sách Google, không gộp vào quy trình khôi phục link |

## 15. Kiểm tra thuộc tính rel và anchor text

Một link có thể vẫn xuất hiện nhưng thuộc tính hoặc ngữ cảnh đã thay đổi.

### rel=nofollow

Nofollow là gợi ý cho Google về mối quan hệ với trang được liên kết. Link vẫn có thể giúp người dùng truy cập và tạo referral traffic. Không nên coi việc đổi từ follow sang nofollow là link bị gỡ hoàn toàn.

### rel=sponsored

Được dùng để nhận diện liên kết quảng cáo, tài trợ hoặc quan hệ thương mại. Link trả phí nên được qualify phù hợp thay vì mua link nhằm thao túng thứ hạng.

### rel=ugc

Được dùng cho liên kết trong nội dung do người dùng tạo, ví dụ bình luận hoặc bài đăng diễn đàn.

### Anchor text thay đổi

Anchor text có thể thay đổi do biên tập viên sửa nội dung. Đánh giá:

- Anchor mới có còn mô tả đúng trang đích không?
- Link còn nằm trong ngữ cảnh phù hợp không?
- Anchor có bị thay bằng URL trần hoặc hình ảnh không?
- Hình ảnh có alt text phù hợp nếu ảnh là link không?

Không yêu cầu chủ website thay mọi anchor thành exact-match keyword. Anchor tự nhiên và phù hợp với người đọc quan trọng hơn việc lặp từ khóa.

## 16. Phân biệt backlink mất với thay đổi canonical của trang nguồn

Trang nguồn có thể còn tồn tại nhưng khai báo canonical sang một URL khác. Một số công cụ backlink sẽ phân loại link theo canonical hoặc không còn tính trang nguồn cũ là phiên bản chính.

### Cần kiểm tra

- Trang nguồn có trả 200 không?
- Canonical trỏ đến URL nào?
- URL canonical có nội dung tương đương không?
- URL canonical có chứa backlink không?
- Trang nguồn có còn được index hoặc crawl không?
- Link có nằm trong nội dung chính hay chỉ ở bản trùng lặp?

### Không kết luận chỉ từ canonical tag

Canonical là tín hiệu hợp nhất URL trùng lặp, không đồng nghĩa trang nguồn đã bị xóa. Nếu trang nguồn redirect hoặc canonical sang một trang khác, hãy kiểm tra URL cuối và nội dung trước khi đánh dấu link mất.

### Trường hợp trang nguồn được hợp nhất

Nếu bài cũ được hợp nhất vào bài mới và link vẫn tồn tại trên bài mới, có thể chỉ cần cập nhật dữ liệu kiểm kê. Nếu link không còn, đánh giá liệu trang mới có phù hợp để đặt link hay không.

## 17. Phân biệt backlink mất với trang nguồn noindex hoặc bị chặn

Noindex, robots.txt và chặn crawler là những trạng thái khác nhau.

### Trang nguồn có noindex

Trang có thể vẫn truy cập được nhưng được yêu cầu không xuất hiện trong kết quả tìm kiếm. Một số công cụ sẽ đánh dấu link từ trang này là lost hoặc giảm giá trị theo quy tắc riêng. Link vẫn có thể hiển thị cho người dùng và tạo referral traffic.

### Trang nguồn bị robots.txt chặn

Crawler có thể không đọc được nội dung trang. Không thể suy ra rằng link đã bị gỡ chỉ từ việc bot không truy cập được.

### Trang nguồn yêu cầu đăng nhập

Link có thể chỉ hiển thị với thành viên hoặc người có quyền truy cập. Xác định đây có phải trang công khai có giá trị giới thiệu hay một tài nguyên riêng tư.

### Trang nguồn chặn user agent

Nếu crawler bên thứ ba bị WAF hoặc CDN chặn, dữ liệu backlink có thể không cập nhật. Xác minh bằng trình duyệt, response header và lần crawl khác.

Không yêu cầu chủ website bỏ noindex hoặc robots rule chỉ để phục hồi một backlink. Họ có thể có lý do hợp lệ về nội dung hoặc quyền riêng tư.

## 18. Xử lý redirect khi URL đích thay đổi

Khi một trang được chuyển sang URL mới, hãy chọn redirect theo tính chất thay đổi.

### Redirect vĩnh viễn

Dùng HTTP 301 hoặc 308 khi URL đã chuyển vĩnh viễn. Google khuyến nghị redirect server-side và dùng permanent redirect khi thay đổi URL lâu dài.

### Redirect tạm thời

Dùng 302 hoặc 307 khi thay đổi chỉ tạm thời và URL gốc dự kiến sẽ được sử dụng lại.

### Không dùng redirect cho mọi trường hợp

- URL bị xóa và không có nội dung thay thế: trả 404/410.
- URL bị lỗi do máy chủ: sửa lỗi máy chủ.
- URL có nội dung chuyển sang trang tương đương: redirect.
- URL có nội dung mới hoàn toàn khác: cân nhắc giữ URL cũ với thông tin phù hợp hoặc trả trạng thái gỡ bỏ.

### Redirect phải đến trang có ý nghĩa

Không redirect URL cũ về:

- Trang chủ chỉ vì dễ cấu hình.
- Trang danh mục không liên quan.
- Một trang đang trả 404.
- URL có chuỗi redirect dài.
- Trang đích khác ngôn ngữ hoặc khác mục đích mà người dùng không mong đợi.

Google có thể coi chuyển hướng đến trang không liên quan là soft 404.

## 19. Phát hiện soft 404 và trang đích không hữu ích

Soft 404 xảy ra khi server trả HTTP 200 nhưng nội dung cho biết trang không tồn tại hoặc không có nội dung hữu ích.

### Dấu hiệu

- Trang chỉ hiển thị “không tìm thấy” nhưng status là 200.
- Trang rỗng hoặc chỉ có thông báo hết hàng không có nội dung thay thế.
- URL cũ redirect đến một trang chung không tương đương.
- Trang tìm kiếm nội bộ không có kết quả nhưng trả 200.

### Cách kiểm tra

1. Xem HTTP status.
2. Đọc nội dung thực tế.
3. Kiểm tra canonical.
4. Dùng URL Inspection khi cần xác định Google nhìn thấy gì.
5. So sánh nội dung với mục đích của backlink nguồn.

### Cách sửa

- Nếu nội dung vẫn cần: khôi phục nội dung.
- Nếu đã chuyển: redirect đến trang thay thế tương đương.
- Nếu đã gỡ: trả 404/410.
- Nếu chỉ là lỗi template: sửa trang và trả status đúng.

## 20. Phân biệt thay đổi backlink với link spam

Audit backlink không đồng nghĩa phải tìm cách giữ mọi liên kết bằng mọi giá.

### Dấu hiệu link scheme

Google xem link spam là việc tạo link đến hoặc từ website chủ yếu để thao túng thứ hạng. Ví dụ:

- Mua hoặc bán link để truyền tín hiệu xếp hạng.
- Trao đổi link quá mức.
- Dùng chương trình tự động tạo link.
- Bài advertorial hoặc guest post có link tối ưu anchor nhằm truyền ranking credit.
- Link sitewide hoặc widget được phát tán rộng để thao túng.
- Directory chất lượng thấp hoặc link không liên quan.

### Khi link bị gỡ do biên tập

Nếu chủ website loại bỏ link vì bài viết đã thay đổi, hãy tôn trọng quyết định đó. Không tạo hàng loạt link thay thế hoặc trả tiền để khôi phục link nhằm thao túng thứ hạng.

### Link trả phí hoặc tài trợ

Link quảng cáo, tài trợ hoặc affiliate cần được đánh dấu phù hợp, thường là rel=sponsored hoặc nofollow. Mục tiêu là minh bạch quan hệ thương mại, không cố biến link quảng cáo thành link biên tập.

## 21. Khi nào dùng Disavow?

Disavow không phải công cụ sửa backlink mất, backlink hỏng hoặc URL đích 404.

### Trường hợp không nên dùng

- Công cụ báo một backlink bị mất.
- URL đích của backlink trả 404.
- Link trỏ đến URL cũ đang redirect đúng.
- Một domain có chỉ số DR/DA thấp.
- Link không mang referral traffic.
- Link có anchor text không đẹp nhưng không có dấu hiệu link scheme.

### Trường hợp Google khuyến nghị cân nhắc

Google xem Disavow là công cụ nâng cao và khuyến nghị chỉ cân nhắc khi:

1. Website có số lượng đáng kể link spam, artificial hoặc chất lượng thấp.
2. Các link đó đã gây manual action hoặc có khả năng dẫn đến manual action.

Trước tiên nên cố gắng yêu cầu gỡ các link vi phạm. Nếu không thể gỡ, mới đánh giá việc disavow URL hoặc domain liên quan.

### Rủi ro

Disavow sai có thể làm hại hiệu suất tìm kiếm. Không tải toàn bộ danh sách backlink vào disavow chỉ vì một công cụ đánh dấu nhiều link là toxic. Chỉ số toxic của công cụ không phải kết luận vi phạm của Google.

### Tách quy trình

- Lost/broken backlink: xử lý URL, redirect, nội dung và nguồn link.
- Link spam/manual action: xử lý theo spam policy, Manual Actions report và hướng dẫn Disavow.

## 22. Ưu tiên xử lý và lập kế hoạch phục hồi

Khi có hàng trăm hoặc hàng nghìn link thay đổi, cần chọn việc mang lại lợi ích rõ ràng.

### Mô hình chấm điểm nội bộ

Có thể dùng thang 1-5 cho các yếu tố:

| Yếu tố | 1 điểm | 5 điểm |
|---|---|---|
| Liên quan chủ đề | Rất thấp | Rất cao |
| Referral traffic | Không ghi nhận | Có traffic đều và có giá trị |
| Giá trị trang đích | Trang phụ, ít quan trọng | Trang dịch vụ/sản phẩm/nội dung cốt lõi |
| Chất lượng ngữ cảnh | Link lạc đề hoặc template | Link biên tập trong nội dung phù hợp |
| Khả năng phục hồi | Không có thay thế hoặc nguồn không hoạt động | Có URL tương đương và nguồn liên hệ rõ |

Tổng điểm chỉ là công cụ sắp xếp công việc nội bộ, không phải công thức xếp hạng của Google.

### Thứ tự xử lý gợi ý

1. URL đích quan trọng đang trả 404 nhưng có trang thay thế tương đương.
2. Redirect chain hoặc loop ảnh hưởng nhiều backlink.
3. Link biên tập có giá trị bị gỡ do lỗi nội dung hoặc migration.
4. Trang nguồn lỗi tạm thời cần kiểm tra lại.
5. Các link ít liên quan hoặc không có giá trị giới thiệu.

### Không ưu tiên chỉ vì số lượng

Một trang có 100 link sitewide từ một domain không nhất thiết quan trọng hơn một backlink biên tập duy nhất từ trang có liên quan và có người đọc thật.

## 23. Quy trình xử lý từ phát hiện đến xác nhận

### Bước 1 — Phát hiện

Thu thập danh sách link mới, link mất, broken backlink hoặc thay đổi URL từ Search Console và crawler.

### Bước 2 — Chuẩn hóa

Chuẩn hóa URL để so sánh, nhưng giữ nguyên URL nguồn. Gộp bản ghi trùng theo source page và target URL.

### Bước 3 — Xác minh trang nguồn

Kiểm tra HTTP, nội dung, href, anchor và rel. Xác định link còn, bị gỡ hay trang nguồn không truy cập được.

### Bước 4 — Xác minh trang đích

Kiểm tra status, canonical, robots, nội dung và redirect chain.

### Bước 5 — Xác định nguyên nhân

Ghi nguyên nhân đã xác minh. Nếu chưa rõ, dùng trạng thái “chưa xác định” thay vì gán nguyên nhân theo nhãn công cụ.

### Bước 6 — Chọn hành động

- Restore nội dung.
- Redirect đến URL tương đương.
- Sửa redirect chain.
- Sửa lỗi server hoặc quyền truy cập.
- Liên hệ chủ website cập nhật link.
- Ghi nhận không cần xử lý.

### Bước 7 — Kiểm tra sau sửa

Kiểm tra URL nguồn, href, URL đích, HTTP status và final destination. Ghi ngày xác nhận.

### Bước 8 — Theo dõi

Chờ crawler cập nhật và kiểm tra lại trong lần crawl kế tiếp. Không đánh dấu “recovered” chỉ vì đã gửi email hoặc đã tạo redirect.

## 24. Ví dụ thực hành: backlink trỏ đến URL dịch vụ cũ

Ví dụ dưới đây dùng dữ liệu giả định để minh họa quy trình.

### Bối cảnh

Một website dịch vụ có trang:

~~~text
URL cũ: https://www.example.com/dich-vu/bao-tri-may-lanh/
~~~

Sau khi thay đổi cấu trúc, URL cũ trả 404. Có ba trang bên ngoài từng liên kết đến URL này:

| Trang nguồn | Ngữ cảnh | Trạng thái công cụ |
|---|---|---|
| Bài hướng dẫn bảo dưỡng trên trang chuyên ngành | Link trong đoạn giải thích quy trình | Lost |
| Trang đối tác kỹ thuật | Link trong danh sách dịch vụ | Broken backlink |
| Bài blog cũ | Link trong phần tài nguyên tham khảo | Lost |

### Bước 1 — Kiểm tra URL đích

URL cũ trả 404. CMS cho biết nội dung đã được chuyển đến:

~~~text
https://www.example.com/huong-dan/bao-tri-may-lanh/
~~~

Trang mới vẫn giải thích cùng quy trình và phục vụ cùng mục đích. Đây là ứng viên thay thế phù hợp.

### Bước 2 — Kiểm tra trang nguồn

- Trang chuyên ngành vẫn trả 200, nhưng link đã bị gỡ trong lần cập nhật gần nhất.
- Trang đối tác vẫn trả 200 và link còn trỏ URL cũ.
- Blog cũ trả 503 tại lần kiểm tra đầu tiên.

### Bước 3 — Phân loại

| Trang nguồn | Phân loại đúng | Hành động |
|---|---|---|
| Trang chuyên ngành | Link bị gỡ thật | Kiểm tra ngữ cảnh và liên hệ nếu nội dung vẫn phù hợp |
| Trang đối tác | Backlink còn nhưng đích 404 | Sửa URL cũ bằng redirect 301 đến trang mới; yêu cầu cập nhật link trực tiếp nếu có thể |
| Blog cũ | Chưa xác minh do 503 | Crawl lại sau khi trang hoạt động |

### Bước 4 — Sửa URL đích

Tạo redirect 301 từ URL cũ đến trang hướng dẫn mới vì nội dung tương đương. Kiểm tra:

- URL cũ trả 301.
- Location trỏ đúng URL mới.
- URL mới trả 200.
- Không có redirect chain.
- Canonical của trang mới tự tham chiếu phù hợp.

### Bước 5 — Liên hệ nguồn có link bị gỡ

Nếu trang chuyên ngành vẫn có nội dung phù hợp, gửi email ngắn nêu URL cũ và URL mới, đề nghị cập nhật nếu biên tập viên thấy hữu ích. Không yêu cầu họ phải khôi phục link.

### Bước 6 — Theo dõi

Ghi nhận:

- Redirect đã hoạt động.
- Backlink từ đối tác truy cập được qua URL cũ.
- Trạng thái trang blog sau khi 503 được xử lý.
- Link từ trang chuyên ngành có được khôi phục hay không.
- Referral traffic và trạng thái crawl ở lần kiểm tra tiếp theo.

Không gộp ba trường hợp thành một lỗi “mất ba backlink”.

## 25. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Tin ngay nhãn Lost của công cụ | Có thể xử lý nhầm lỗi crawler tạm thời | Xác minh trang nguồn và URL đích |
| Gọi mọi backlink trỏ 404 là link đã bị gỡ | Sai nguyên nhân | Phân biệt link còn trên nguồn và đích hỏng |
| Redirect mọi URL lỗi về trang chủ | Soft 404, trải nghiệm kém | Chỉ redirect đến nội dung tương đương |
| Redirect đến trang chỉ cùng từ khóa | Người dùng không nhận được nội dung mong đợi | So sánh mục đích và nội dung |
| Để redirect chain dài | Tăng độ trễ và nguy cơ lỗi | Chuyển thẳng đến URL cuối |
| Dùng 301 cho thay đổi tạm thời | Tín hiệu chuyển vĩnh viễn không phù hợp | Chọn 302/307 khi thực sự tạm thời |
| Xóa URL nhưng vẫn giữ trong sitemap | Sitemap chứa URL không còn hợp lệ | Cập nhật sitemap và internal links |
| Chặn URL 404 bằng robots.txt | Google không đọc được mã 404/410 | Cho phép crawl URL đã gỡ để Google thấy status |
| Đánh giá backlink chỉ bằng DR/DA | Bỏ qua relevance và referral | Xem ngữ cảnh, traffic và trang đích |
| Disavow link mất hoặc link chỉ số thấp | Tạo rủi ro không cần thiết | Chỉ xem xét Disavow theo điều kiện Google |
| Gửi email hàng loạt yêu cầu đặt link | Làm giảm uy tín và có thể thành spam | Outreach có chọn lọc, nêu URL và lý do |
| Đánh dấu recovered ngay sau khi gửi yêu cầu | Báo cáo sai kết quả | Xác minh link và đích sau khi xử lý |

## 26. Checklist kiểm tra backlink mất và URL đích

### Dữ liệu ban đầu

- [ ] Ghi nguồn dữ liệu và ngày export.
- [ ] Lưu Source URL và Target URL nguyên bản.
- [ ] Ghi anchor, ngữ cảnh và rel nếu có.
- [ ] Lưu first seen, last seen và tên công cụ.
- [ ] Chuẩn hóa URL nhưng không xóa dữ liệu gốc.

### Xác minh trang nguồn

- [ ] Trang nguồn truy cập được.
- [ ] HTTP status đã được kiểm tra.
- [ ] Link còn trong HTML hoặc DOM.
- [ ] Href hiện tại được ghi nhận.
- [ ] Anchor text và rel được kiểm tra.
- [ ] Redirect hoặc canonical của trang nguồn được xem xét.

### Xác minh trang đích

- [ ] URL đích trả mã HTTP phù hợp.
- [ ] Redirect chain đã được kiểm tra.
- [ ] Final destination trả 200 nếu còn nội dung.
- [ ] Nội dung cuối tương đương với mục đích link.
- [ ] Canonical, robots và noindex hợp lý.
- [ ] Không có soft 404, redirect loop hoặc lỗi máy chủ kéo dài.

### Hành động

- [ ] Chọn restore, redirect, sửa server, outreach hoặc không xử lý.
- [ ] Chỉ redirect đến trang thay thế tương đương.
- [ ] URL đã gỡ không có thay thế trả 404/410 đúng cách.
- [ ] Không redirect hàng loạt về trang chủ.
- [ ] Không dùng Disavow cho backlink mất hoặc chỉ số thấp.

### Xác nhận

- [ ] Kiểm tra lại HTTP và URL cuối.
- [ ] Kiểm tra link trên trang nguồn sau khi cập nhật.
- [ ] Ghi người xử lý và ngày hoàn thành.
- [ ] Theo dõi crawler ở lần crawl tiếp theo.
- [ ] Đo referral traffic và hành động của người dùng nếu có dữ liệu.

## 27. Bài tập tự kiểm tra

Một website thương mại điện tử vừa thay cấu trúc URL. Trong lần kiểm tra backlink, nhóm SEO nhận được bốn bản ghi:

| Mã | Trang nguồn | URL đích trong link | Kết quả ban đầu |
|---|---|---|---|
| A | Bài đánh giá sản phẩm trên blog chuyên ngành | /san-pham/may-loc-a/ | Link còn, URL trả 301 đến /products/may-loc-a/ |
| B | Trang tài nguyên của đối tác | /huong-dan/bao-tri-cu/ | Link còn, URL trả 404; CMS có trang mới tương đương |
| C | Bài tin tức cũ | /dich-vu/sua-chua/ | Công cụ báo Lost; trang nguồn trả 503 |
| D | Trang danh bạ | /san-pham/may-loc-b/ | Link còn, URL trả 200 nhưng nội dung đích là trang không liên quan |

Hãy tự trả lời:

1. Bản ghi nào là link bị gỡ thật?
2. Bản ghi nào là backlink hỏng do URL đích?
3. Bản ghi nào cần chờ xác minh lại?
4. Với A, có cần sửa redirect không và có nên yêu cầu cập nhật href trực tiếp?
5. Với B, khi nào nên dùng 301 đến trang mới?
6. Với D, HTTP 200 có đủ để kết luận backlink hoạt động tốt không?
7. Những dữ liệu nào cần lưu để xác nhận sau xử lý?

### Gợi ý tự đối chiếu

- A: link vẫn còn và URL cũ chuyển đến trang mới. Kiểm tra đích cuối, tính tương đương và redirect chain; có thể đề nghị nguồn cập nhật trực tiếp URL mới nhưng redirect vẫn cần hoạt động.
- B: link vẫn còn nhưng URL đích 404. Nếu trang mới có cùng mục đích và nội dung tương đương, dùng 301; nếu không, cần tìm phương án phù hợp thay vì redirect tùy tiện.
- C: chưa thể xác nhận link bị gỡ vì trang nguồn trả 503. Kiểm tra lại khi nguồn hoạt động.
- D: URL trả 200 nhưng nội dung không liên quan. Đây là link đích sai nội dung; chỉ gọi là soft 404 nếu trang trả 200 nhưng thực chất thông báo không tồn tại hoặc không có nội dung hữu ích. Cần sửa mapping nếu có trang thay thế phù hợp.
- Lưu source URL, href, anchor, rel, status, redirect chain, final URL, canonical, ngày kiểm tra, root cause và action.

## 28. Ghi nhớ

- Lost backlink, broken backlink và changed target URL là ba trạng thái khác nhau.
- Nhãn Lost của công cụ chỉ phản ánh lần crawl và quy tắc phân loại của công cụ đó.
- Search Console Links report hữu ích nhưng không phải danh sách đầy đủ hoặc công cụ real-time.
- Luôn kiểm tra trang nguồn, href, anchor, rel và URL đích trước khi xử lý.
- 301/308 dùng cho thay đổi vĩnh viễn; 302/307 dùng cho thay đổi tạm thời.
- Chỉ redirect đến nội dung tương đương; không chuyển mọi URL lỗi về trang chủ.
- URL đã gỡ và không có nội dung thay thế có thể trả 404/410.
- 5xx hoặc crawler bị chặn cần được kiểm tra lại trước khi kết luận link mất.
- Redirect chain nên ngắn và đi thẳng đến URL cuối.
- Đánh giá backlink theo relevance, referral traffic, ngữ cảnh và giá trị trang đích, không chỉ DR/DA.
- Nofollow, sponsored và ugc không đồng nghĩa link không có ích cho người dùng.
- Disavow chỉ dành cho tình huống link spam nghiêm trọng theo hướng dẫn Google, không phải công cụ sửa link hỏng.
- Chỉ đánh dấu recovered sau khi xác minh link hoặc URL đích đã hoạt động đúng.

## Tài liệu tham khảo

Các báo cáo backlink và trạng thái crawl thay đổi theo nhà cung cấp. Dùng tài liệu chính thức để xác định hành vi Google, và tài liệu công cụ để hiểu nhãn dữ liệu của chính công cụ đó:

1. [Google Search Console Help: Links report](https://support.google.com/webmasters/answer/9049606) — phạm vi dữ liệu, top linking sites, top linked pages, anchor text và giới hạn báo cáo.
2. [Google Search Central: Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/301-redirects) — redirect vĩnh viễn/tạm thời và cách Google xử lý URL chuyển hướng.
3. [Google Search Central: Site moves with URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes) — mapping URL, redirect server-side và hạn chế redirect chain.
4. [Google Search Central: Troubleshoot crawling errors](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors) — 404, 410, soft 404, 5xx và cách xử lý URL đã gỡ.
5. [Google Search Central: Spam policies for Google Web Search](https://developers.google.com/search/docs/essentials/spam-policies) — link spam và cách qualify link quảng cáo/tài trợ.
6. [Google Search Console Help: Disavow links to your site](https://support.google.com/webmasters/answer/2648487) — điều kiện cân nhắc, rủi ro và cách dùng Disavow.
7. [Ahrefs Help: Understanding link lost reasons](https://help.ahrefs.com/en/articles/920461-understanding-link-lost-reasons) — ví dụ về taxonomy lost-link theo crawler của Ahrefs.
8. [Ahrefs Help: What are broken backlinks?](https://help.ahrefs.com/en/articles/72842-what-are-broken-backlinks) — cách nhận diện backlink trỏ đến URL đích 404.
