# Kiểm thử môi trường mới trước khi cho phép truy cập công khai

Trước khi chuyển website sang máy chủ, nền tảng, CMS hoặc hạ tầng mới, đội ngũ cần kiểm tra môi trường đích trong điều kiện gần với vận hành thật. Một website có thể hoạt động tốt khi mở vài trang bằng trình duyệt nhưng vẫn gặp lỗi diện rộng khi crawler truy cập: URL trả sai mã HTTP, canonical trỏ về môi trường thử nghiệm, redirect thiếu, robots.txt chặn nhầm, nội dung JavaScript không render hoặc sitemap chứa URL cũ.

Kiểm thử trước khi công khai giúp phát hiện những lỗi này khi đội ngũ còn có thể sửa và quay lại môi trường cũ với rủi ro thấp. Việc kiểm thử phải bao gồm trải nghiệm người dùng, chức năng, nội dung, khả năng crawl và các tín hiệu SEO. Cần xác định rõ môi trường nào đang được kiểm tra, URL cuối cùng dự kiến, dữ liệu nào được phép truy cập và điều kiện nào phải đạt trước khi chuyển DNS hoặc mở quyền truy cập.

Bài học này hướng dẫn cách lập kế hoạch, chuẩn bị môi trường, so sánh website hiện tại với môi trường mới, kiểm tra URL và tín hiệu SEO, kiểm thử chức năng, hiệu năng, đo lường, bảo mật truy cập, xác định tiêu chí go/no-go và chuẩn bị rollback trước khi cho phép người dùng và công cụ tìm kiếm truy cập công khai.

## 1. Mục tiêu và phạm vi kiểm thử trước khi launch

Mục tiêu không chỉ là xác nhận website mới mở được. Đội ngũ cần chứng minh môi trường mới đáp ứng những yêu cầu quan trọng của website hiện tại và những thay đổi đã được phê duyệt.

Các mục tiêu chính:

- Người dùng có thể truy cập trang quan trọng và hoàn thành tác vụ.
- URL cũ được giữ nguyên hoặc có redirect đúng đến URL thay thế tương ứng.
- Trang cần xuất hiện trong tìm kiếm có thể được crawl, render và lập chỉ mục sau khi mở công khai.
- Trang không cần xuất hiện trong tìm kiếm được kiểm soát phù hợp.
- Canonical, hreflang, robots, sitemap và internal links nhất quán với cấu trúc mới.
- Nội dung, metadata, hình ảnh và dữ liệu có cấu trúc không bị mất hoặc sai lệch ngoài kế hoạch.
- Analytics, conversion events và hệ thống log hoạt động.
- Máy chủ, CDN, DNS, TLS và WAF có thể phục vụ tải dự kiến.
- Có tiêu chí nghiệm thu, người chịu trách nhiệm và kế hoạch rollback.

### Xác định loại migration

Phạm vi kiểm thử phụ thuộc loại thay đổi:

| Loại thay đổi | Rủi ro SEO cần chú ý |
|---|---|
| Chuyển hosting hoặc hạ tầng | HTTP status, latency, TLS, CDN, cache, WAF và khả năng truy cập của bot |
| Chuyển CMS hoặc nền tảng | URL, metadata, nội dung, canonical, schema, internal links và rendering |
| Đổi domain hoặc hostname | Redirect, canonical, sitemap, hreflang, Search Console và liên kết bên ngoài |
| Thay đổi cấu trúc URL | URL mapping, redirect từng trang, internal links và URL trong sitemap |
| Thiết kế lại giao diện | Nội dung hiển thị, heading, liên kết, mobile usability và Core Web Vitals |
| Di chuyển sang kiến trúc JavaScript | HTML ban đầu, rendering, API, liên kết và nội dung crawler có thể truy cập |
| Hợp nhất hoặc loại bỏ nội dung | Quyết định giữ, hợp nhất, redirect, 404/410 và bảo toàn giá trị trang |

Một đợt migration có thể kết hợp nhiều loại thay đổi. Hãy liệt kê từng thay đổi để không bỏ sót rủi ro chỉ vì kế hoạch dự án gọi chung là "nâng cấp website".

## 2. Phân biệt staging, pre-production và production candidate

Các môi trường thường có vai trò khác nhau:

- **Development:** môi trường phát triển chức năng, có thể thiếu dữ liệu hoặc cấu hình gần production.
- **Staging:** môi trường thử nghiệm tích hợp, thường được bảo vệ và không dành cho người dùng công khai.
- **Pre-production:** môi trường mô phỏng production để kiểm tra bản phát hành cuối.
- **Production candidate:** phiên bản mới đã sẵn sàng triển khai, có thể được kiểm tra qua hostname hoặc routing nội bộ trước khi chuyển lưu lượng công khai.
- **Production:** môi trường phục vụ người dùng và crawler công khai.

Không phải dự án nào cũng có đủ các môi trường này. Điều quan trọng là biết phiên bản nào đang được kiểm tra và cấu hình nào khác với production.

### Bảo vệ staging

Staging thường chứa nội dung thật hoặc bản sao dữ liệu production. Hãy giới hạn truy cập bằng xác thực, VPN, IP allowlist hoặc cơ chế kiểm soát phù hợp. Có thể dùng noindex như lớp bảo vệ bổ sung, nhưng robots.txt đơn lẻ không phải biện pháp bảo mật: URL bị chặn vẫn có thể được phát hiện và xuất hiện với thông tin hạn chế.

Không để môi trường thử nghiệm có thể được lập chỉ mục ngoài ý muốn. Đồng thời, không dùng robots.txt chặn toàn bộ staging rồi dựa vào đó để kết luận crawler có thể đọc nội dung, canonical hoặc tài nguyên. Khi cần kiểm tra, dùng truy cập có kiểm soát và công cụ phù hợp.

### Không mang cấu hình staging sang production

Trước launch, phải có bước xác nhận loại bỏ hoặc thay thế:

- HTTP authentication và IP restriction chỉ dành cho staging.
- Noindex hoặc X-Robots-Tag được dùng để bảo vệ staging.
- Robots.txt chặn crawl trên môi trường thử nghiệm.
- Canonical trỏ nhầm sang hostname staging.
- API endpoint, analytics property hoặc form test.
- Dữ liệu mẫu, banner bảo trì và nội dung placeholder.

Mỗi mục cần có owner và tiêu chí xác nhận. Không dựa vào trí nhớ của người triển khai để loại bỏ cấu hình thử nghiệm.

## 3. Lập kế hoạch kiểm thử và danh sách URL chuẩn

Trước khi bắt đầu, xác định phạm vi URL cần kiểm tra và cách chọn mẫu. Với website lớn, không thể chỉ mở vài trang ngẫu nhiên rồi coi toàn bộ migration đã an toàn.

### Tạo danh sách URL nguồn

Thu thập URL từ các nguồn phù hợp:

- Sitemap hiện tại.
- Crawl website cũ.
- Search Console và các landing page có clicks/impressions.
- Analytics và trang có conversions.
- CMS hoặc cơ sở dữ liệu nội dung.
- Danh sách URL được liên kết từ bên ngoài nếu doanh nghiệp có dữ liệu.
- Danh sách URL quan trọng do chủ sở hữu nội dung và sản phẩm xác nhận.

Chuẩn hóa URL và loại bỏ bản ghi trùng trước khi đối chiếu. Giữ các URL có tham số hoặc biến thể khi chúng có vai trò riêng; không loại bỏ hàng loạt chỉ vì URL không giống dạng chuẩn.

### Phân nhóm mẫu kiểm thử

Nên bao phủ:

- Trang chủ.
- Trang danh mục và trang chủ đề.
- Trang sản phẩm/dịch vụ.
- Bài viết và tài nguyên.
- Trang phân trang, bộ lọc và tìm kiếm nội bộ.
- Trang địa phương hoặc từng ngôn ngữ.
- Trang đăng nhập, giỏ hàng, thanh toán và biểu mẫu.
- URL có tham số, URL cũ, URL redirect và URL đã bị gỡ.

Ưu tiên kiểm tra toàn bộ URL có giá trị cao nếu khả thi. Với phần còn lại, chọn mẫu theo template, thư mục, ngôn ngữ, trạng thái và độ phức tạp; ghi rõ phương pháp lấy mẫu.

### Xác định URL đích và quyết định migration

Mỗi URL nguồn cần có một quyết định:

| Trạng thái nội dung | Quyết định dự kiến |
|---|---|
| Giữ nguyên URL và nội dung | URL mới tiếp tục trả nội dung tương ứng |
| Đổi URL, nội dung tương đương | Redirect vĩnh viễn đến URL mới |
| Hợp nhất nhiều trang | Chọn trang đích phù hợp nhất, cập nhật internal links |
| Gỡ nội dung không có trang thay thế | Trả 404 hoặc 410 phù hợp |
| Nội dung tạm thời không sẵn sàng | Xác định cách xử lý theo vòng đời và thời gian |
| Trang chức năng không cần index | Giữ kiểm soát truy cập hoặc chỉ thị index phù hợp |

Không redirect tất cả URL không tìm thấy về trang chủ. Đích chuyển hướng cần giúp người dùng tiếp tục đúng nhu cầu.

## 4. Thiết lập môi trường mới để kiểm thử gần production

Kết quả chỉ đáng tin nếu môi trường mới gần với cấu hình sẽ được công khai.

### Kiểm tra các thành phần hạ tầng

- Phiên bản ứng dụng, CMS, plugin và runtime.
- Cấu hình web server, reverse proxy và routing.
- DNS hoặc cơ chế phân giải hostname dùng cho kiểm thử.
- Chứng chỉ TLS và chuỗi chứng chỉ.
- CDN, cache rules và origin.
- WAF, firewall, rate limit và bot protection.
- Database, API và dịch vụ bên thứ ba.
- Biến môi trường và secrets.
- Cấu hình ngôn ngữ, locale và timezone.

Không sao chép secrets hoặc dữ liệu cá nhân vào môi trường kiểm thử nếu không cần thiết. Dùng dữ liệu đã được giảm định danh hoặc dữ liệu thử nghiệm phù hợp với yêu cầu bảo mật.

### Kiểm tra hostname và cách truy cập

Nếu dùng hostname staging, xác nhận URL nội bộ, canonical và liên kết có chủ đích. Nếu kiểm tra production candidate dưới hostname production bằng hosts file hoặc private DNS, bảo đảm request được định tuyến đến origin mới nhưng không làm thay đổi DNS công khai.

Khi dùng phương pháp ánh xạ nội bộ:

1. Ghi lại hostname và IP đích của môi trường mới.
2. Chỉ áp dụng trên máy kiểm thử được phép.
3. Xác minh chứng chỉ TLS vẫn hợp lệ cho hostname.
4. Kiểm tra redirect không đưa request về môi trường cũ.
5. Xóa cấu hình tạm sau khi hoàn tất và xác minh máy kiểm thử phân giải bình thường.

### Kiểm tra cấu hình theo môi trường

Lập bảng đối chiếu những biến có thể làm thay đổi hành vi:

| Thành phần | Staging | Production candidate | Giá trị cần đạt khi public |
|---|---|---|---|
| Hostname | Host thử nghiệm | Host đích | Host công khai đã phê duyệt |
| Robots/noindex | Bảo vệ môi trường thử nghiệm | Cấu hình mô phỏng launch | Cho phép crawl trang cần index |
| Canonical | Có thể trỏ URL chuẩn công khai | URL chuẩn dự kiến | URL chuẩn công khai chính xác |
| Sitemap | Có thể dùng sitemap thử nghiệm riêng | Sitemap candidate | Sitemap production |
| Analytics | Property hoặc chế độ test | Cấu hình kiểm tra | Property production đúng |
| Form/payment | Sandbox hoặc dữ liệu test | Kiểm thử có kiểm soát | Endpoint production an toàn |
| Cache/CDN | Có thể tắt hoặc cấu hình riêng | Gần cấu hình thật | Cấu hình production đã kiểm thử |

Không áp dụng một giá trị mặc định cho mọi dự án. Ghi rõ giá trị thực tế và người xác nhận.

## 5. Kiểm tra khả năng truy cập và mã HTTP

Mỗi URL quan trọng phải được kiểm tra trên môi trường mới, cả bằng trình duyệt và công cụ crawl hoặc HTTP phù hợp.

### Mã phản hồi cần xác minh

| Kết quả mong đợi | Cách diễn giải |
|---|---|
| 200 | Trang hoạt động và trả nội dung đúng |
| 301/308 | Chuyển hướng vĩnh viễn đến URL thay thế tương ứng |
| 302/307 | Chỉ dùng khi chuyển hướng thực sự tạm thời |
| 404/410 | Nội dung không còn tồn tại và không có trang thay thế phù hợp |
| 401/403 | Truy cập cần xác thực hoặc bị từ chối; phải đúng với mục đích môi trường |
| 429 | Có giới hạn request; cần xác minh không chặn nhầm bot hợp lệ |
| 5xx | Lỗi máy chủ hoặc dịch vụ; không chấp nhận trên URL công khai trọng yếu |

Mã 200 không đủ để kết luận trang đạt. Hãy kiểm tra nội dung có đúng, không phải trang lỗi hiển thị dưới mã 200, và không có redirect bằng JavaScript ngoài dự kiến.

### Kiểm tra trên nhiều điều kiện

- Truy cập trực tiếp URL.
- Truy cập qua internal link.
- Truy cập URL có và không có dấu gạch cuối nếu hệ thống chuẩn hóa.
- Kiểm tra hostname www/non-www và HTTP/HTTPS.
- Kiểm tra query parameters được hỗ trợ.
- Kiểm tra phản hồi theo thiết bị và khu vực nếu có CDN hoặc routing địa lý.
- Kiểm tra trạng thái đăng nhập cho các luồng chức năng.

Ghi lại status code, URL cuối, thời gian phản hồi và nội dung hiển thị. Nếu cùng URL cho kết quả khác nhau giữa người dùng và crawler, điều tra WAF, cache, cookie và logic theo user-agent.

## 6. Kiểm thử URL mapping và redirect

URL mapping là tài liệu đối chiếu URL cũ với URL mới và quyết định xử lý. Đây là một trong những tài sản quan trọng nhất của migration có thay đổi cấu trúc URL.

### Trường cần có trong URL mapping

| Trường | Mô tả |
|---|---|
| Old URL | URL nguồn trên website cũ |
| New URL | URL đích trên môi trường mới |
| Page type | Loại trang hoặc template |
| Decision | Giữ, redirect, hợp nhất, 404/410 hoặc ngoại lệ |
| Expected status | Mã HTTP dự kiến |
| Canonical target | URL chuẩn dự kiến |
| Priority | Mức quan trọng theo traffic/chuyển đổi |
| Test result | Kết quả kiểm thử |
| Owner | Người phụ trách mapping |

### Kiểm tra redirect

- URL cũ chuyển đến đúng trang mới tương đương.
- Redirect vĩnh viễn dùng mã phù hợp cho thay đổi lâu dài.
- Không có vòng lặp hoặc chuỗi chuyển hướng dài không cần thiết.
- URL đích trả mã 200 và nội dung đúng.
- Redirect không đưa trang sản phẩm về trang chủ nếu có trang thay thế.
- Internal links và sitemap trên website mới dùng URL chuẩn, không tiếp tục dẫn qua URL cũ.
- Các biến thể HTTP, HTTPS, www và non-www được chuẩn hóa nhất quán.

### Kiểm tra URL không có trong mapping

Chạy crawl và so sánh với URL inventory để tìm:

- URL cũ chưa có quyết định.
- URL mới không có nguồn hoặc mục đích rõ.
- URL bị redirect sai.
- URL bị mất nội dung.
- URL mới tạo ra biến thể trùng lặp.

Không tự động tạo redirect cho mọi URL ngoài mapping. Xác định nội dung, giá trị và đích thay thế trước khi quyết định.

## 7. Kiểm tra robots.txt, meta robots và khả năng lập chỉ mục

Môi trường staging và production candidate thường cần cấu hình khác nhau. Đây là điểm dễ gây sự cố nếu cấu hình bảo vệ staging được mang nguyên sang production.

### Kiểm tra robots.txt

Trên môi trường thử nghiệm, có thể hạn chế crawl bằng xác thực hoặc biện pháp kiểm soát truy cập. Nếu dùng robots.txt làm lớp phụ, phải ghi rõ quy tắc cần thay đổi khi launch.

Trước khi public:

- robots.txt production trả nội dung đúng trên hostname công khai.
- Không còn Disallow rộng chặn trang quan trọng.
- Không chặn CSS/JS cần thiết để render.
- Các quy tắc cho crawler được chủ đích và kiểm tra đúng phạm vi.
- Không nhầm robots.txt với cơ chế bảo mật.

### Kiểm tra meta robots và X-Robots-Tag

Với các trang cần lập chỉ mục, kiểm tra không còn noindex ngoài ý muốn trong HTML hoặc response header. Với trang không cần lập chỉ mục, xác nhận chỉ thị đúng và không mâu thuẫn với robots.

Một số lỗi cần tìm:

- Noindex từ biến môi trường staging còn sót lại.
- X-Robots-Tag được thêm bởi CDN hoặc reverse proxy.
- CMS áp dụng noindex cho toàn bộ loại trang.
- Nội dung render thêm meta robots khác với HTML ban đầu.
- Trang quan trọng bị chặn crawl nên Google không thể đọc chỉ thị.

### Kiểm tra URL Inspection khi phù hợp

Trước launch, nếu production candidate chưa công khai hoặc được bảo vệ, URL Inspection có thể không truy cập được. Dùng crawl, HTTP, HTML và kiểm thử nội bộ để xác nhận cấu hình. Sau khi mở công khai, dùng URL Inspection để kiểm tra phiên bản Google có thể truy cập và theo dõi indexing.

Không yêu cầu lập chỉ mục cho hostname staging. Sau launch, chỉ yêu cầu kiểm tra URL production chuẩn khi cần; việc gửi yêu cầu không bảo đảm lập chỉ mục ngay.

## 8. Kiểm tra canonical, hreflang và tín hiệu URL chuẩn

Các tín hiệu chuẩn hóa phải phản ánh hostname, giao thức, ngôn ngữ và cấu trúc URL dự kiến sau migration.

### Canonical

Với trang cần lập chỉ mục, kiểm tra:

- Canonical trỏ đến URL production chuẩn.
- URL canonical trả mã 200.
- Canonical không trỏ đến staging, hostname cũ hoặc URL redirect.
- Không có canonical mâu thuẫn giữa HTML, header và bản render.
- Canonical nhất quán với internal links và sitemap.
- Trang có nội dung tương đương với URL canonical.

Trong staging dùng hostname riêng, canonical có thể được cấu hình hướng về URL production dự kiến. Nếu dùng production hostname qua private routing, canonical có thể tự tham chiếu đúng URL cuối. Hãy ghi rõ cách kiểm tra để tránh kết luận sai do hostname thử nghiệm.

### Hreflang

Với website đa ngôn ngữ hoặc đa thị trường, kiểm tra:

- Mã ngôn ngữ và khu vực hợp lệ.
- Mỗi phiên bản có liên kết đến các phiên bản tương ứng.
- Các URL hreflang đều là URL production chuẩn, truy cập được.
- Không trỏ đến staging hoặc URL redirect.
- Canonical của từng phiên bản phù hợp với chính URL đó khi các trang là bản địa hóa độc lập.
- x-default được dùng khi có trang mặc định phù hợp.

Không gộp canonical của mọi ngôn ngữ về một trang nếu nội dung là các phiên bản địa phương hóa có mục đích riêng.

### Các tín hiệu URL khác

Kiểm tra Open Graph, structured data, link trong nội dung, feed và các URL được sinh từ CMS để tránh hostname cũ hoặc staging còn sót. Các tín hiệu này có thể không trực tiếp quyết định canonical nhưng ảnh hưởng trải nghiệm, chia sẻ và tính nhất quán dữ liệu.

## 9. Kiểm tra nội dung, metadata và cấu trúc trang

Migration có thể làm mất hoặc biến đổi nội dung ngay cả khi URL và mã HTTP đúng.

### So sánh nội dung cũ và mới

Với mỗi template và URL quan trọng, so sánh:

- Title và meta description.
- H1, heading phụ và nội dung chính.
- Hình ảnh, alt text, video và nội dung nhúng.
- Bảng, danh sách, thông tin sản phẩm và dữ liệu giá.
- Breadcrumb và internal links.
- Tác giả, ngày xuất bản, ngày cập nhật và nguồn tham khảo.
- Nội dung theo ngôn ngữ hoặc thị trường.

Một thay đổi thiết kế có thể làm nội dung bị ẩn, chuyển xuống dưới hoặc chỉ tải sau tương tác. Hãy kiểm tra nội dung mà người dùng và crawler thực sự nhận được.

### Kiểm tra metadata tự động

Crawl toàn bộ hoặc mẫu đại diện để phát hiện:

- Title rỗng, trùng hoặc bị template ghép sai.
- Meta description rỗng hoặc lặp.
- Nhiều H1 ngoài chủ đích hoặc thiếu heading chính.
- Canonical thiếu hoặc sai.
- Robots meta sai.
- Open Graph và dữ liệu chia sẻ trỏ URL cũ.
- Structured data bị mất hoặc chứa dữ liệu môi trường test.

Không yêu cầu mọi trang có title và description hoàn toàn khác nhau bằng cách thêm từ khóa máy móc. Metadata phải chính xác và phù hợp vai trò trang.

### Kiểm tra dữ liệu có cấu trúc

- JSON-LD hoặc microdata còn tồn tại đúng loại trang.
- Giá, tiền tệ, tình trạng hàng, rating và thông tin tổ chức chính xác.
- URL ảnh và URL sản phẩm dùng hostname công khai.
- Không còn dữ liệu giả lập hoặc đánh giá test.
- Markup phù hợp nội dung hiển thị và chính sách của loại rich result.

Dùng Rich Results Test cho những loại kết quả Google hỗ trợ và kiểm tra schema.org khi cần. Markup hợp lệ không bảo đảm Google sẽ hiển thị rich result.

## 10. Kiểm thử rendering, liên kết và tài nguyên

Website mới có thể thay đổi framework hoặc cách tải nội dung. Cần kiểm tra cả HTML ban đầu và phiên bản đã render.

### Rendering

- Nội dung chính có xuất hiện mà không cần đăng nhập hoặc thao tác không phù hợp không?
- JavaScript có lỗi runtime hoặc hydration không?
- API có trả dữ liệu đúng và ổn định không?
- Nội dung quan trọng có bị trì hoãn quá lâu không?
- Tài nguyên CSS/JS/ảnh có thể tải được không?
- Có tài nguyên bị chặn bởi robots, CORS hoặc WAF không?

### Internal links

- Liên kết điều hướng đến URL production chuẩn.
- Không còn link đến hostname staging hoặc domain cũ ngoài chủ đích.
- Không có link hỏng, redirect chain hoặc vòng lặp.
- Trang quan trọng có đường dẫn nội bộ phù hợp.
- Breadcrumb, pagination và bộ lọc hoạt động đúng.
- Liên kết có thể được crawler khám phá theo cách phù hợp.

### Tài nguyên và media

- Ảnh trả về đúng định dạng và kích thước.
- Không có mixed content trên HTTPS.
- Video, file PDF và tài nguyên tải xuống còn truy cập.
- URL ảnh trong sitemap hoặc structured data không trỏ staging.
- Lazy loading không làm mất nội dung hoặc liên kết quan trọng.

## 11. Kiểm tra trải nghiệm, hiệu năng và khả năng phục vụ tải

Môi trường mới cần đáp ứng mức hiệu năng phù hợp với người dùng và tải dự kiến. Một lần tải trang nhanh trên máy phát triển không đủ để chứng minh production ổn định.

### Kiểm tra Core Web Vitals và hiệu năng

Các chỉ số thường được theo dõi:

- LCP: thời gian hiển thị phần tử nội dung lớn nhất.
- INP: độ trễ phản hồi của trang trước tương tác người dùng.
- CLS: mức dịch chuyển bố cục ngoài dự kiến.

Trước launch, dùng lab testing và kiểm thử thiết bị thực để tìm lỗi có thể tái hiện. Field data trong Search Console hoặc CrUX chỉ phản ánh dữ liệu người dùng thực tế và cần thời gian sau khi website hoạt động để cập nhật.

Kiểm tra riêng mobile và desktop, trang chủ, danh mục, sản phẩm, bài viết và các luồng chuyển đổi quan trọng.

### Kiểm tra tải và ổn định

- Thử tải phù hợp với lưu lượng dự kiến và đỉnh truy cập.
- Theo dõi CPU, RAM, database, connection pool và queue.
- Kiểm tra latency của origin và CDN.
- Kiểm tra cache hit/miss và quy tắc cache cho HTML, CSS, JS, ảnh.
- Kiểm tra rate limit, WAF và phản hồi đối với bot hợp lệ.
- Kiểm tra khả năng phục hồi khi một dịch vụ phụ thuộc bị chậm hoặc lỗi.

Không dùng một bài stress test vượt xa điều kiện production mà không có kế hoạch và sự phối hợp với nhóm hạ tầng. Xác định ngưỡng, thời gian, người giám sát và điều kiện dừng trước khi thử tải.

## 12. Kiểm tra chức năng và hành trình người dùng

SEO migration không chỉ bảo toàn lượt truy cập. Website mới phải cho phép người dùng hoàn thành các tác vụ quan trọng.

### Các luồng cần kiểm tra

- Tìm kiếm nội bộ và bộ lọc.
- Điều hướng danh mục và trang chi tiết.
- Đăng nhập, đăng xuất và khôi phục mật khẩu.
- Đăng ký, gửi biểu mẫu và nhận xác nhận.
- Thêm giỏ, cập nhật giỏ và thanh toán nếu có.
- Đặt lịch, gọi điện hoặc yêu cầu tư vấn.
- Tải file, xem video và truy cập tài nguyên.
- Chọn ngôn ngữ, thị trường và khu vực.

Với mỗi luồng, ghi bước thực hiện, kết quả mong đợi, kết quả thực tế và bằng chứng. Dùng tài khoản và dữ liệu thử nghiệm; không tạo giao dịch thật ngoài kế hoạch.

### Kiểm tra liên kết từ landing page

Đặc biệt xem những trang có traffic hoặc conversion cao:

- CTA có hiển thị và hoạt động không?
- Form có gửi đúng endpoint không?
- Thông báo thành công và lỗi có rõ ràng không?
- Link đến sản phẩm hoặc dịch vụ có đúng URL không?
- Nội dung có bị mất trên mobile không?

Một migration có thể giữ nguyên thứ hạng nhưng làm hỏng form hoặc checkout. Vì vậy, kiểm tra hành trình là một phần của nghiệm thu SEO và kinh doanh.

## 13. Kiểm tra analytics, conversion và server logs

Sau migration, dữ liệu đo lường phải tiếp tục nhất quán để đội ngũ có thể phát hiện sự cố và đánh giá kết quả.

### Analytics

- Đúng property và measurement ID production.
- Không gửi dữ liệu production vào property test hoặc ngược lại.
- Pageview và landing page được ghi nhận đúng.
- Source/medium và referral không bị mất do redirect hoặc thay đổi domain.
- Consent mode và cài đặt quyền riêng tư hoạt động theo thiết kế.
- Key events/conversions được ghi nhận một lần, không trùng.
- Internal traffic và traffic thử nghiệm được lọc phù hợp.

### Tag và event

Kiểm tra các sự kiện quan trọng:

- Form start và form submit.
- Lead hoặc yêu cầu tư vấn thành công.
- Add to cart, begin checkout và purchase.
- Click gọi điện, email hoặc chỉ đường.
- Download hoặc đăng ký nhận tài liệu.

Xác minh event chỉ được gửi khi hành động thực sự xảy ra. Một trang cảm ơn được tải lại không nên tạo nhiều conversion nếu định nghĩa chỉ cho phép đếm một lần.

### Server logs và monitoring

- Log ghi đúng hostname và request URL.
- Có thể phân biệt request đến CDN, proxy và origin khi cần.
- Theo dõi status code, latency và lỗi 5xx.
- Có cảnh báo downtime, DNS, TLS và tỷ lệ lỗi.
- Có thể xác minh crawler hợp lệ thay vì chỉ dựa vào user-agent.
- Không ghi secrets hoặc dữ liệu cá nhân không cần thiết vào log.

Chuẩn bị dashboard hoặc cảnh báo cho thời điểm cutover để phát hiện lỗi sớm.

## 14. Kiểm tra sitemap, feed và các điểm tích hợp bên ngoài

Môi trường mới có thể tạo sitemap đúng cú pháp nhưng chứa URL sai. Hãy xác nhận:

- Sitemap index và các sitemap con truy cập được.
- Chỉ chứa URL chuẩn cần được khám phá.
- URL trả 200, không redirect và không bị noindex ngoài ý muốn.
- Không có hostname staging, domain cũ hoặc URL test.
- Lastmod phản ánh thay đổi thực tế.
- Hình ảnh hoặc video sitemap dùng URL công khai hợp lệ nếu có.

Kiểm tra thêm:

- RSS/Atom feed nếu website sử dụng.
- Hreflang trong HTML hoặc sitemap.
- Product feed, merchant feed và feed cho nền tảng bên ngoài.
- Link trong email, ứng dụng, tài liệu và chiến dịch đang hoạt động.
- Callback URL hoặc webhook cần cập nhật domain.
- Search Console properties và các công cụ giám sát domain.

Không xóa sitemap cũ hoặc ngừng theo dõi property cũ trước khi migration hoàn tất và dữ liệu cần thiết đã được lưu. Với đổi domain, duy trì theo dõi cả property cũ và mới theo hướng dẫn của nền tảng tìm kiếm.

## 15. Xây dựng tiêu chí nghiệm thu go/no-go

Trước khi cho phép truy cập công khai, nhóm dự án cần thống nhất điều kiện bắt buộc và điều kiện có thể theo dõi sau launch.

### Tiêu chí bắt buộc

- Không có lỗi 5xx diện rộng hoặc lỗi truy cập trên URL trọng yếu.
- Không có robots/noindex ngoài ý muốn trên trang cần lập chỉ mục.
- Canonical của URL quan trọng trỏ đúng URL production chuẩn.
- Redirect của URL quan trọng hoạt động và không có loop.
- URL mapping đã xử lý hết các trang có giá trị cao.
- Nội dung, metadata và dữ liệu quan trọng được bảo toàn hoặc thay đổi có phê duyệt.
- Luồng đăng nhập, form và giao dịch trọng yếu hoạt động.
- TLS, DNS, CDN và WAF sẵn sàng.
- Analytics và conversion events cốt lõi được kiểm tra.
- Có backup, rollback plan, owner và người trực launch.

### Tiêu chí có thể theo dõi sau launch

- Tất cả URL cũ đã được crawler xử lý lại.
- Google-selected canonical đã cập nhật cho toàn bộ URL.
- Field data Core Web Vitals phản ánh môi trường mới.
- Tất cả truy vấn mục tiêu đã phục hồi vị trí.
- Traffic và conversions đã ổn định qua chu kỳ đủ dài.

Những chỉ số này có độ trễ và không thể xác nhận hoàn toàn trước khi public. Hãy đặt baseline, ngưỡng cảnh báo và thời điểm đánh giá sau launch.

### Bảng go/no-go

| Hạng mục | Điều kiện GO | Điều kiện NO-GO |
|---|---|---|
| URL trọng yếu | Truy cập đúng, mã và nội dung đạt | Lỗi 4xx/5xx ngoài kế hoạch hoặc sai đích |
| Crawl/index | Không có chặn/noindex ngoài ý muốn | Robots/noindex chặn diện rộng |
| Canonical/redirect | Tín hiệu chuẩn và redirect đúng | Canonical/redirect sai trên trang quan trọng |
| Nội dung | Nội dung chính được bảo toàn | Mất hoặc sai nội dung có giá trị |
| Chức năng | Tác vụ kinh doanh cốt lõi hoạt động | Form, login, checkout hoặc tác vụ trọng yếu lỗi |
| Hạ tầng | DNS/TLS/CDN/WAF và tải đạt | Không ổn định hoặc không có phương án phục hồi |
| Đo lường | Event cốt lõi được xác nhận | Không thể theo dõi sự cố hoặc conversion quan trọng |
| Vận hành | Có owner, monitoring và rollback | Không có người chịu trách nhiệm hoặc phương án quay lại |

Quyết định GO cần có người có thẩm quyền phê duyệt. Nếu có ngoại lệ, ghi rõ rủi ro chấp nhận, người phê duyệt và thời hạn xử lý.

## 16. Chuẩn bị cutover và rollback

Cutover là thời điểm chuyển lưu lượng công khai sang môi trường mới, thường thông qua DNS, load balancer hoặc cấu hình routing. Trước cutover, cần có checklist theo trình tự và người chịu trách nhiệm cho từng bước.

### Checklist trước cutover

1. Đóng băng thay đổi ngoài kế hoạch trên website cũ và mới.
2. Chạy crawl cuối trên production candidate.
3. Kiểm tra lại URL mapping, redirect, canonical, robots và sitemap.
4. Xác nhận backup database, file và cấu hình có thể khôi phục.
5. Kiểm tra DNS TTL và kế hoạch thay đổi.
6. Xác nhận chứng chỉ TLS, CDN, WAF và origin.
7. Kiểm tra analytics, conversion events và monitoring.
8. Xác nhận owner, kênh liên lạc, thời điểm và điều kiện rollback.
9. Ghi lại baseline của Search Console, analytics và log.

### Trong cutover

- Thực hiện thay đổi theo thứ tự đã phê duyệt.
- Kiểm tra DNS/routing và URL trọng yếu từ nhiều mạng hoặc vị trí phù hợp.
- Kiểm tra status code, redirect và TLS.
- Chạy smoke test cho trang chủ, danh mục, sản phẩm và luồng chuyển đổi.
- Kiểm tra robots.txt production và các chỉ thị index.
- Theo dõi log, latency, 4xx/5xx và analytics realtime.

### Khi nào rollback?

Điều kiện rollback cần được xác định trước, ví dụ:

- Website không truy cập ổn định.
- URL quan trọng trả lỗi diện rộng.
- Redirect hoặc routing làm người dùng không đến được nội dung.
- Checkout, form hoặc đăng nhập cốt lõi bị lỗi.
- Lỗi dữ liệu hoặc bảo mật nghiêm trọng.
- Cấu hình robots/noindex/canonical gây rủi ro diện rộng và không thể sửa an toàn trong cửa sổ launch.

Rollback có thể gồm chuyển routing về môi trường cũ, khôi phục cấu hình hoặc database theo kế hoạch. Cần đánh giá thay đổi dữ liệu phát sinh sau cutover để tránh mất đơn hàng, đăng ký hoặc nội dung mới. Không mặc định rằng quay DNS lại sẽ hoàn tác mọi thay đổi ứng dụng.

## 17. Theo dõi sau khi mở công khai

Sau khi launch, cần tiếp tục giám sát theo nhiều mốc:

### Ngay sau cutover

- Trang chủ và URL trọng yếu truy cập được.
- HTTP status, redirect, TLS và DNS đúng.
- Robots.txt và meta robots đúng cho production.
- Canonical, hreflang và internal links dùng URL chuẩn.
- Form, checkout và conversion events hoạt động.
- Không có lỗi 5xx, timeout hoặc chặn bot bất thường.

### Những ngày đầu

- Crawl lại website và so sánh với baseline.
- Kiểm tra server logs để xác nhận bot truy cập URL quan trọng.
- Theo dõi Search Console indexing và URL Inspection.
- Kiểm tra sitemap được truy cập và xử lý.
- Theo dõi clicks, impressions, sessions và conversions theo nhóm trang.
- Xử lý redirect, canonical hoặc URL mapping sai ngay khi phát hiện.

### Những tuần tiếp theo

- Theo dõi URL cũ được chuyển hướng và URL mới được khám phá.
- Theo dõi Google-selected canonical.
- Đánh giá traffic theo truy vấn, thiết bị, quốc gia và nhóm nội dung.
- So sánh cùng kỳ hoặc cùng nhóm đối chứng khi phù hợp.
- Theo dõi Core Web Vitals khi có đủ field data.
- Rà soát liên kết ngoài, sitemap và tài nguyên bị lỗi.

Không kết luận migration thất bại chỉ từ dao động vài giờ đầu. Một số thay đổi cần thời gian để crawler truy cập, cập nhật canonical và xử lý lại URL. Tuy nhiên, lỗi truy cập, robots/noindex sai hoặc redirect hỏng cần được xử lý ngay, không chờ dữ liệu traffic.

## 18. Mẫu checklist và nhật ký kiểm thử

Mỗi lần kiểm thử nên có hồ sơ để truy vết:

| Trường | Nội dung |
|---|---|
| Test ID | Mã kiểm thử |
| Environment | Development, staging, pre-production hoặc production candidate |
| Hostname/build | Hostname và phiên bản được kiểm tra |
| Test scope | URL, template, chức năng hoặc thị trường |
| Expected result | Kết quả mong đợi |
| Actual result | Kết quả quan sát |
| Evidence | Crawl export, screenshot, log hoặc kết quả test |
| Severity | Mức độ ảnh hưởng |
| Owner | Người xử lý |
| Status | Pass, Fail, Blocked hoặc Waived |
| Retest | Ngày và kết quả kiểm tra lại |

### Ví dụ test case

| Test case | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| Trang danh mục chính | Request trực tiếp và crawl | 200, nội dung đúng, canonical production |
| URL cũ đã đổi | Request URL cũ | Redirect vĩnh viễn đến trang tương đương |
| Trang cần index | Kiểm tra robots, meta và header | Không có chặn/noindex ngoài ý muốn |
| Staging | Truy cập từ mạng không được phép | Bị bảo vệ theo chính sách môi trường |
| Sitemap | Tải và crawl URL trong sitemap | URL chuẩn, hoạt động, không chứa staging |
| Hreflang | Crawl các phiên bản ngôn ngữ | URL hợp lệ, liên kết tương ứng và nhất quán |
| Form tư vấn | Gửi dữ liệu thử nghiệm | Thành công, event được ghi nhận đúng |
| Mobile product page | Kiểm tra thiết bị và tương tác | Nội dung, ảnh, CTA và bố cục hoạt động |
| Máy chủ | Theo dõi request trong test tải | Không có lỗi vượt ngưỡng đã thống nhất |

### Quy tắc đóng lỗi

Một lỗi chỉ được đóng khi:

- Nguyên nhân đã được xử lý hoặc có ngoại lệ được phê duyệt.
- Kiểm thử lại trên đúng môi trường và phiên bản.
- Bằng chứng PASS được lưu.
- Phạm vi liên quan đã được kiểm tra.
- Không còn tác động phụ nghiêm trọng.

Không chuyển trạng thái lỗi sang Pass chỉ vì bản sửa đã được merge hoặc deploy.

## 19. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Chỉ mở trang chủ để kiểm tra | Bỏ sót lỗi theo template hoặc loại URL | Kiểm tra theo URL inventory và page type |
| Dùng robots.txt làm bảo mật staging | URL vẫn có thể bị phát hiện | Dùng authentication, VPN hoặc IP restriction |
| Để noindex staging sót trên production | Trang mới không được lập chỉ mục | Kiểm tra HTML và header trên production candidate |
| Canonical trỏ về hostname staging | Tín hiệu URL chuẩn sai | Crawl và xác nhận canonical theo URL production cuối |
| Chỉ kiểm tra redirect trang chủ | URL sâu có thể 404 hoặc chuyển sai | Kiểm tra URL mapping theo từng nhóm |
| Redirect mọi URL lỗi về trang chủ | Người dùng đến nội dung không liên quan | Chọn redirect tương đương hoặc giữ 404/410 |
| Chỉ kiểm tra HTML, bỏ qua render | Nội dung JavaScript hoặc API có thể bị thiếu | So sánh HTML ban đầu và DOM sau render |
| Không kiểm tra form và conversion | Mất lead/giao dịch dù traffic vẫn có | Chạy test end-to-end và xác minh event |
| Không đối chiếu sitemap và internal links | Crawler tiếp tục nhận URL cũ hoặc sai | Crawl và chuẩn hóa mọi nguồn URL |
| Không có rollback plan | Sự cố kéo dài và khó phục hồi | Xác định trigger, owner và cách khôi phục trước launch |
| Đánh giá migration chỉ bằng traffic ngày đầu | Bỏ qua độ trễ crawl/indexing và biến động thường ngày | Theo dõi kỹ thuật ngay, hiệu suất theo chu kỳ phù hợp |

## 20. Checklist tổng hợp trước khi cho phép truy cập công khai

Phạm vi và môi trường:

- [ ] Đã xác định loại migration, hostname, build và môi trường đang kiểm thử.
- [ ] Đã có URL inventory, URL mapping và danh sách trang ưu tiên.
- [ ] Staging được bảo vệ và không thể truy cập ngoài phạm vi cho phép.
- [ ] Đã ghi cấu hình khác nhau giữa staging và production.

URL và crawl:

- [ ] URL quan trọng trả mã HTTP đúng và nội dung chính xác.
- [ ] Redirect map đầy đủ, đúng đích, không loop hoặc chain không cần thiết.
- [ ] Không có lỗi 4xx/5xx ngoài kế hoạch trên URL trọng yếu.
- [ ] Robots.txt production không chặn nhầm.
- [ ] Meta robots và X-Robots-Tag đúng với mục tiêu index.
- [ ] Canonical và hreflang trỏ đúng URL production.
- [ ] Sitemap và internal links dùng URL chuẩn.
- [ ] Nội dung JavaScript và tài nguyên cần thiết được render.

Nội dung và trải nghiệm:

- [ ] Title, description, heading, nội dung và media được bảo toàn.
- [ ] Dữ liệu có cấu trúc chính xác với nội dung hiển thị.
- [ ] Mobile, desktop, navigation và CTA hoạt động.
- [ ] Form, đăng nhập, giỏ hàng hoặc thanh toán đã được kiểm thử.
- [ ] Hiệu năng và khả năng chịu tải đạt ngưỡng đã thống nhất.

Đo lường và vận hành:

- [ ] Analytics production và conversion events được cấu hình đúng.
- [ ] Log, monitoring và cảnh báo hoạt động.
- [ ] DNS, TLS, CDN, WAF và origin sẵn sàng.
- [ ] Backup và rollback plan đã được kiểm tra.
- [ ] Có owner, lịch cutover và người trực xử lý sự cố.
- [ ] Quyết định GO/NO-GO và các ngoại lệ đã được phê duyệt.

Sau launch:

- [ ] Đã smoke test URL và chức năng ngay sau cutover.
- [ ] Đã kiểm tra crawl, log bot và trạng thái Search Console.
- [ ] Đã theo dõi traffic, conversion và lỗi theo nhóm trang.
- [ ] Đã lưu bằng chứng, issue còn mở và kế hoạch xử lý.

Kiểm thử môi trường mới trước khi cho phép truy cập công khai giúp phát hiện lỗi khi phạm vi còn được kiểm soát. Khi kết hợp URL mapping, crawl, kiểm tra HTTP, canonical, redirect, robots, nội dung, chức năng và hạ tầng trong cùng một quy trình nghiệm thu, đội ngũ có thể chuyển đổi có căn cứ, bảo vệ khả năng tìm kiếm và sẵn sàng xử lý sự cố nếu kết quả thực tế khác dự kiến.
