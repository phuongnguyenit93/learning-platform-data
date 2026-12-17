# Duy trì chuyển hướng, tên miền và dữ liệu lịch sử trong giai đoạn theo dõi

Sau khi website được di chuyển, công việc SEO chưa kết thúc ở thời điểm domain mới hoạt động hoặc các URL chính trả về mã 200. Đội ngũ cần duy trì domain cũ, chuyển hướng đúng, cấu hình DNS và HTTPS ổn định, theo dõi Google xử lý URL mới, bảo toàn dữ liệu đo lường và lưu lại lịch sử để so sánh trước/sau migration. Nếu ngừng duy trì domain cũ quá sớm, xóa redirect, mất quyền kiểm soát DNS hoặc bỏ dữ liệu lịch sử, website có thể mất tín hiệu từ liên kết bên ngoài, người dùng cũ không truy cập được nội dung và nhóm SEO khó chẩn đoán biến động.

Giai đoạn theo dõi sau migration là quá trình vận hành có kế hoạch, bắt đầu ngay sau khi phát hành và tiếp tục cho đến khi các chỉ số ổn định, các lỗi quan trọng được xử lý và quy trình bảo trì dài hạn được bàn giao. Cần xem migration như một thay đổi có vòng đời: triển khai, xác minh, quan sát, điều chỉnh và duy trì. Mục tiêu là bảo toàn khả năng truy cập và tính liên tục của tín hiệu tìm kiếm, đồng thời giúp người dùng từ URL cũ đến đúng nội dung mới.

## 1. Mục tiêu của giai đoạn theo dõi

Sau migration, cần duy trì và xác minh năm nhóm kết quả:

1. **Khả năng truy cập:** domain cũ và mới phân giải ổn định, HTTPS hợp lệ, URL cũ chuyển đến URL mới tương ứng.
2. **Tính toàn vẹn URL:** redirect không bị mất, không tạo loop hoặc chain không cần thiết, đích cuối trả mã phù hợp và nội dung tương đương.
3. **Xử lý của công cụ tìm kiếm:** Googlebot có thể truy cập, crawl lại URL mới, chọn canonical phù hợp và dần xử lý các URL cũ.
4. **Tính liên tục dữ liệu:** Search Console, GA4, log, backlink, crawl snapshot và change log vẫn có thể được dùng để so sánh theo cùng phạm vi.
5. **Trải nghiệm và giá trị kinh doanh:** người dùng từ bookmark, liên kết cũ, kết quả tìm kiếm và website bên ngoài đến đúng trang, không bị mất hành trình hoặc chuyển sang nội dung không liên quan.

Migration không nhất thiết khiến mọi chỉ số trở về đúng mức trước đó ngay lập tức. Công cụ tìm kiếm cần thời gian crawl và xử lý thay đổi; nhu cầu, mùa vụ, SERP và đối thủ cũng có thể thay đổi. Vì vậy, cần đặt tiêu chí theo dõi dựa trên độ ổn định kỹ thuật, mức bao phủ URL và xu hướng hiệu suất thay vì yêu cầu một mốc traffic cố định trong vài ngày đầu.

## 2. Duy trì quyền kiểm soát domain cũ

### Không để domain cũ hết hạn

Khi đổi domain, domain cũ vẫn là một phần quan trọng của migration. Người dùng có thể truy cập từ bookmark, email cũ, tài liệu, backlink, bài viết báo chí, ứng dụng hoặc kết quả tìm kiếm đã lưu. Google và các crawler khác cũng có thể tiếp tục yêu cầu URL cũ trong một thời gian dài.

Do đó:

- Gia hạn domain cũ trước ngày hết hạn và bật tự động gia hạn nếu quy trình quản trị cho phép.
- Duy trì quyền sở hữu tại registrar và bảo vệ tài khoản quản lý domain bằng xác thực mạnh.
- Giữ thông tin liên hệ và quy trình thanh toán được cập nhật để tránh domain bị mất quyền kiểm soát.
- Ghi rõ người chịu trách nhiệm gia hạn, người dự phòng và ngày cần kiểm tra tiếp theo.
- Không chuyển domain cũ cho bên khác hoặc để domain hết hạn trong khi vẫn còn redirect, backlink hay người dùng truy cập.

Nếu domain cũ hết hạn, bên khác có thể đăng ký và kiểm soát lại domain. Khi đó, họ có thể phục vụ nội dung khác hoặc khai thác lưu lượng và liên kết vốn trỏ đến website cũ. Việc này có thể gây rủi ro thương hiệu, bảo mật và trải nghiệm người dùng, đồng thời làm mất khả năng duy trì redirect.

### Duy trì DNS và cấu hình host

Giữ các bản ghi DNS cần thiết để domain cũ tiếp tục nhận request web và chuyển hướng. Tùy kiến trúc, có thể dùng DNS trỏ đến CDN, load balancer hoặc máy chủ redirect chuyên dụng. Không xóa bản ghi cũ ngay sau khi domain mới hoạt động.

Lưu lại:

- DNS provider và tài khoản sở hữu.
- Các bản ghi A/AAAA/CNAME liên quan đến host web cũ.
- TTL và quy trình thay đổi DNS.
- Cấu hình CDN, WAF, firewall và origin redirect.
- Danh sách hostname cũ: apex, `www` và các subdomain còn được sử dụng.
- Cấu hình chứng chỉ TLS cho mọi hostname cũ cần phục vụ HTTPS redirect.

Không thay đổi MX, TXT hoặc các bản ghi phục vụ email, xác minh dịch vụ và hệ thống khác nếu chúng vẫn cần thiết. Một migration website không đồng nghĩa phải chuyển toàn bộ dịch vụ DNS cùng lúc. Trước khi xóa bất kỳ bản ghi nào, xác định dịch vụ nào còn phụ thuộc và ai chịu trách nhiệm.

### Duy trì HTTPS trên domain cũ

Nếu người dùng hoặc crawler truy cập `https://old-example.com/`, kết nối TLS phải được thiết lập trước khi máy chủ có thể trả redirect. Vì vậy, domain cũ vẫn cần chứng chỉ hợp lệ cho các hostname HTTPS cũ.

Kiểm tra:

- Chứng chỉ bao phủ đúng apex và `www` hoặc các subdomain còn hoạt động.
- Chứng chỉ được gia hạn tự động hoặc có lịch nhắc đủ sớm.
- Chuỗi chứng chỉ và cấu hình TLS hợp lệ.
- CDN/origin không trả lỗi chứng chỉ ở một số khu vực.
- HTTP và HTTPS cũ đều được xử lý theo quy tắc chuẩn hóa đã định.

Nếu chỉ giữ redirect trên HTTP nhưng HTTPS cũ bị lỗi chứng chỉ, người dùng có bookmark hoặc backlink dùng HTTPS vẫn có thể gặp cảnh báo bảo mật trước khi đến trang mới.

### Kiểm soát tất cả biến thể hostname

Kiểm tra riêng từng biến thể cũ:

```text
http://old-example.com/path/
https://old-example.com/path/
http://www.old-example.com/path/
https://www.old-example.com/path/
```

Nếu website từng có subdomain như `shop.old-example.com` hoặc `blog.old-example.com`, xác định subdomain nào cần duy trì, redirect hoặc xử lý riêng. Không giả định quy tắc redirect trên apex tự động bao phủ `www` và mọi subdomain.

## 3. Duy trì redirect từ URL cũ đến URL mới

### Giữ redirect đủ lâu

Sau migration có thay đổi URL, nên duy trì redirect vĩnh viễn (thường là 301 hoặc 308) từ URL cũ đến URL mới tương ứng. Hướng dẫn của Google khuyến nghị giữ redirect trong thời gian dài, tối thiểu khoảng một năm sau khi di chuyển để hỗ trợ việc xử lý tín hiệu; với người dùng, backlink và bookmark, duy trì lâu dài hoặc vô thời hạn thường là lựa chọn an toàn nếu domain và hạ tầng còn được kiểm soát.

Không xem một năm là ngày tự động xóa redirect. Sau thời gian đó, vẫn có thể còn backlink, tài liệu, email hoặc người dùng truy cập URL cũ. Chỉ cân nhắc thay đổi khi đã đánh giá dữ liệu request, giá trị liên kết, rủi ro thương hiệu, chi phí vận hành và có quyết định được ghi nhận.

### Redirect đến nội dung tương đương

Mỗi URL cũ nên chuyển hướng đến URL mới có nội dung và mục đích tương đương nhất. Ví dụ:

```text
https://old-example.com/vi/dich-vu/seo/
    --301--> https://new-example.com/vi/dich-vu/seo/
```

Nếu URL cũ không có trang thay thế tương đương, cần quyết định riêng: giữ 404/410 nếu nội dung đã bị loại bỏ, hoặc chuyển đến trang gần nhất khi thực sự đáp ứng nhu cầu cũ. Không redirect hàng loạt URL không liên quan về trang chủ chỉ để giảm số lượng 404.

### Tránh chain và loop

Redirect nên đưa URL cũ trực tiếp đến URL cuối cùng. Ví dụ:

```text
Nên:
old-domain.com/a/  --301-->  new-domain.com/a/  --200

Không nên:
old-domain.com/a/  --301-->  old-domain.com/b/
                  --301-->  new-domain.com/b/
                  --301-->  new-domain.com/a/
                  --200
```

Khi thay đổi cấu trúc URL lần thứ hai, cập nhật mapping cũ để các URL lịch sử đi thẳng đến URL hiện hành. Đừng để redirect mới chỉ được thêm ở cuối chuỗi cũ.

### Giữ nguyên đường dẫn và tham số cần thiết

Với migration đổi domain nhưng giữ nguyên cấu trúc URL, có thể dùng quy tắc bảo toàn path và query string. Nếu cấu trúc thay đổi, cần dùng URL mapping rõ ràng thay vì thay host một cách máy móc.

Kiểm tra các trường hợp:

- Dấu gạch cuối và quy tắc chuẩn hóa URL.
- Chữ hoa/thường trong path nếu hệ thống phân biệt.
- Query parameter có ý nghĩa với chức năng hoặc nội dung.
- URL có mã sản phẩm, biến thể, ngôn ngữ hoặc phân trang.
- URL mã hóa ký tự đặc biệt và ký tự Unicode.
- URL có fragment; fragment thường không được gửi trong HTTP request đến máy chủ, vì vậy không thể dùng nó làm khóa redirect server-side.

Không giữ mọi query parameter vô điều kiện. Loại tham số tracking không cần thiết theo quy tắc đã thống nhất, nhưng bảo toàn tham số có ý nghĩa nghiệp vụ hoặc cần thiết để nội dung đích đúng.

### Theo dõi request đến domain cũ

Log của domain cũ là nguồn dữ liệu quan trọng để biết redirect còn được sử dụng hay không. Theo dõi:

- Số request theo ngày/tuần và xu hướng giảm.
- URL cũ được truy cập nhiều nhất.
- Referrer nếu có và được ghi nhận hợp lệ.
- User-agent và loại request, phân biệt người dùng với bot.
- Mã phản hồi và đích redirect.
- Request lỗi, URL không có mapping và redirect chain.
- Hostname hoặc locale tạo nhiều request bất thường.

Lưu ý rằng log không phải lúc nào cũng cho biết chính xác người dùng đến từ đâu; referrer có thể bị loại bỏ bởi trình duyệt, ứng dụng hoặc chính sách bảo mật. Không dùng thiếu referrer làm bằng chứng rằng URL không còn giá trị.

## 4. Theo dõi domain cũ và domain mới song song

Trong giai đoạn chuyển tiếp, cả hai domain đều cần được giám sát. Domain cũ giúp xác nhận redirect còn hoạt động và ghi nhận request lịch sử; domain mới giúp theo dõi khả năng crawl, index, canonical và hiệu suất hiện tại.

### Các nhóm kiểm tra trên domain cũ

- DNS và TLS còn hoạt động.
- Các hostname cũ đều được xử lý theo kế hoạch.
- URL mapping không bị mất hoặc ghi đè.
- Redirect đến đúng URL mới và trả mã vĩnh viễn phù hợp.
- Không còn trang cũ phục vụ nội dung khác nhau ngoài kế hoạch.
- Không có redirect loop, chain hoặc đích lỗi.
- Log và request volume được lưu để phân tích.

### Các nhóm kiểm tra trên domain mới

- DNS, TLS, uptime và phản hồi HTTP ổn định.
- URL quan trọng trả 200 và không bị robots/noindex ngoài ý muốn.
- Canonical trỏ đến URL mới chuẩn.
- Hreflang trỏ đến phiên bản mới tương ứng.
- Sitemap chứa URL mới đủ điều kiện.
- Internal links dẫn trực tiếp đến URL mới.
- Googlebot có thể crawl và nội dung được render đúng.
- Page indexing và URL Inspection được theo dõi theo mẫu quan trọng.

### Bảng giám sát hai domain

| Hạng mục | Domain cũ | Domain mới |
|---|---|---|
| DNS/TLS | Duy trì để nhận request và redirect | Duy trì để phục vụ website chính |
| HTTP status | URL cũ chuyển hướng hoặc trả 404/410 có chủ đích | URL chuẩn trả 200; trang đã loại bỏ xử lý đúng |
| Canonical | Không phục vụ bản nội dung cũ ngoài kế hoạch | Canonical trỏ URL mới chuẩn |
| Robots | Không chặn nhầm request cần redirect; robots cũ không thay thế redirect | Cho phép crawl URL cần thiết |
| Sitemap | Không tiếp tục gửi sitemap cũ như sitemap chính sau migration; giữ dữ liệu lịch sử để đối chiếu | Gửi sitemap mới chứa URL chuẩn |
| Search Console | Giữ property để theo dõi dữ liệu và URL cũ | Theo dõi index, crawl và hiệu suất mới |
| Logs | Đo request, redirect, URL lỗi và referrer | Đo request, lỗi máy chủ, crawl và hành vi |

Không nên chặn toàn bộ domain cũ bằng robots.txt khi mục tiêu là để Googlebot crawl redirect. Nếu crawler không truy cập được URL cũ, nó không thể nhìn thấy redirect từ URL đó.

## 5. Theo dõi Google xử lý URL sau migration

### Giữ Search Console properties

Giữ quyền truy cập cả property cũ và mới. Với migration đổi domain, property cũ cung cấp góc nhìn về dữ liệu và URL cũ; property mới giúp theo dõi hiệu suất, lập chỉ mục và crawl của website mới.

Việc cần làm:

- Xác minh domain mới trong Search Console trước hoặc ngay khi migration.
- Giữ property cũ và quyền truy cập của người phụ trách.
- Gửi sitemap mới trên property phù hợp.
- Nếu là thay đổi domain đủ điều kiện, dùng Change of Address theo hướng dẫn hiện hành của Google.
- Theo dõi Page indexing, Crawl stats, URL Inspection và Performance ở cả hai property.
- Ghi chú ngày gửi sitemap, ngày dùng Change of Address và các lần thay đổi mapping.

Change of Address là công cụ hỗ trợ thông báo một số trường hợp chuyển domain; nó không thay thế redirect từng URL, cập nhật canonical, sitemap, internal links hoặc kiểm tra sau migration. Không phải mọi thay đổi URL như đổi path hoặc chuyển HTTP sang HTTPS đều cần dùng công cụ này.

### Theo dõi URL cũ và URL mới

Chọn một tập URL đại diện gồm:

- Trang chủ và các landing page quan trọng.
- URL có clicks/impressions cao trước migration.
- Trang có doanh thu hoặc lead quan trọng.
- URL có backlink chất lượng.
- Mẫu từng template và từng locale.
- URL có mapping phức tạp hoặc đã từng gặp lỗi.

Với mỗi URL cũ, xác nhận redirect và đích cuối. Với URL mới, dùng URL Inspection để kiểm tra khả năng fetch, indexability, canonical khai báo và canonical Google chọn khi dữ liệu đã có. Không gửi yêu cầu lập chỉ mục lặp lại cho hàng loạt URL trước khi khắc phục nguyên nhân kỹ thuật.

### Hiểu độ trễ crawl và index

Sau migration, Google có thể cần thời gian để truy cập URL cũ, theo redirect, crawl URL mới và xử lý tín hiệu. Việc URL mới trả 200 ngay sau deploy không có nghĩa URL đã được lập chỉ mục. Tương tự, URL cũ vẫn xuất hiện trong báo cáo hoặc kết quả tìm kiếm một thời gian không nhất thiết chứng minh redirect sai.

Theo dõi xu hướng theo nhóm URL và mốc thời gian thay vì kỳ vọng mọi URL đổi trạng thái cùng lúc. Nếu URL cũ tiếp tục được crawl, đó có thể là hoạt động bình thường khi Google kiểm tra redirect hoặc các liên kết còn tồn tại trên web.

## 6. Bảo toàn dữ liệu lịch sử trước và sau migration

### Lưu snapshot trước migration

Trước khi thay đổi, lưu các dữ liệu đủ để tái dựng trạng thái cũ:

- Crawl export: URL, status code, canonical, robots, title, hreflang, internal links và redirect.
- Sitemap và robots.txt phiên bản cũ.
- URL mapping cũ-mới cùng ngày tạo và phiên bản.
- Search Console: clicks, impressions, CTR, average position theo page/query/country/device/search type khi có thể xuất.
- GA4: sessions, landing pages, source/medium, key events và revenue theo phạm vi phù hợp.
- Backlink/referring domains và các URL nguồn quan trọng.
- Server/CDN logs trong khoảng thời gian có ích và theo chính sách lưu trữ.
- Change log, release ID, cấu hình redirect và thời điểm deploy.
- Baseline về uptime, 4xx/5xx, response time và Core Web Vitals nếu đang theo dõi.

Ghi lại ngày xuất, múi giờ, property, bộ lọc, Search type, khoảng thời gian và giới hạn dữ liệu. Một file CSV không có metadata về cách xuất có thể khó so sánh hoặc diễn giải sau này.

### Giữ lịch sử Search Console

Không xóa property cũ hoặc mất quyền truy cập sau migration. Dữ liệu của domain cũ và domain mới được xem trong các property tương ứng; khi so sánh cần map URL cũ sang URL mới và thống nhất phạm vi ngày.

Không cộng clicks của hai property một cách đơn giản nếu cùng một lượt tìm kiếm có thể được ghi nhận ở các URL hoặc thời điểm khác nhau. Trong giai đoạn chuyển tiếp, có thể cần báo cáo song song:

- Hiệu suất URL cũ trước migration.
- Hiệu suất URL mới sau migration.
- Tổng hiệu suất theo URL mapping đã chuẩn hóa.
- Tỷ lệ URL cũ còn nhận clicks và tỷ lệ URL mới bắt đầu nhận impressions.

Khi URL cũ và mới cùng xuất hiện trong dữ liệu, giữ mapping để tránh đếm trùng hoặc bỏ sót. Chú thích các trường hợp mapping một-nhiều, hợp nhất nhiều URL cũ vào một URL mới hoặc URL không có trang thay thế.

### Giữ lịch sử GA4 và tracking

Nếu website đổi domain nhưng vẫn dùng cùng GA4 property và cấu hình measurement phù hợp, dữ liệu lịch sử có thể tiếp tục trong cùng property. Tuy nhiên, cần kiểm tra cấu hình cross-domain, unwanted referrals, cookie, consent và page location để tránh session bị chia hoặc nguồn bị ghi nhận sai.

Thực hiện:

- Giữ GA4 property và data stream hiện hành nếu kiến trúc đo lường vẫn phù hợp.
- Cập nhật danh sách domain/cross-domain measurement theo hành trình mới.
- Kiểm tra referral từ domain cũ không làm đứt session ngoài ý muốn.
- Kiểm tra page_view, landing page và event trên domain mới.
- Giữ quy ước UTM nhất quán cho chiến dịch marketing.
- Ghi nhận thời điểm thay đổi tag, consent, event hoặc channel grouping.
- Không tạo property mới chỉ vì đổi domain nếu không có lý do đo lường rõ ràng.

Nếu cần tách property mới vì thay đổi tổ chức hoặc kiến trúc dữ liệu, phải lưu mốc chuyển đổi và kế hoạch báo cáo song song. Không so sánh trực tiếp số liệu giữa hai property khi định nghĩa event, timezone, consent hoặc attribution khác nhau.

### Lưu trữ log và dữ liệu nhạy cảm

Log có thể chứa IP, query string, identifier hoặc dữ liệu cá nhân. Chỉ lưu trong thời hạn cần thiết, giới hạn quyền truy cập, loại bỏ hoặc ẩn danh trường nhạy cảm theo chính sách bảo mật và pháp luật áp dụng. Không đưa token, cookie, mật khẩu hoặc thông tin xác thực vào snapshot, ticket hay change log.

## 7. Theo dõi backlink và cập nhật liên kết bên ngoài

Redirect giúp bảo toàn đường dẫn cho các backlink hiện có, nhưng liên kết trực tiếp đến domain và URL mới sẽ giảm phụ thuộc vào redirect và giúp người dùng đến đích nhanh hơn.

### Ưu tiên backlink cần cập nhật

Lập danh sách referring domains và URL nguồn quan trọng dựa trên:

- Mức độ liên quan của website nguồn.
- Uy tín và khả năng mang lại người dùng thực.
- Số lượng hoặc chất lượng liên kết đến URL cũ.
- Giá trị của trang đích trong kinh doanh.
- Khả năng liên hệ và cập nhật của bên sở hữu website nguồn.
- Tình trạng URL nguồn còn hoạt động và link còn tồn tại hay không.

Ưu tiên cập nhật các liên kết từ đối tác, hiệp hội, nhà cung cấp, hồ sơ doanh nghiệp, trang báo chí, tài liệu chính thức và các website có liên quan. Không cần cố cập nhật mọi backlink trong cơ sở dữ liệu bên thứ ba; nhiều liên kết có thể đã mất, không còn giá trị hoặc không có cách liên hệ.

### Cập nhật các nguồn liên kết do doanh nghiệp kiểm soát

Rà soát:

- Hồ sơ doanh nghiệp và danh bạ địa điểm.
- Website đối tác, nhà cung cấp và khách hàng.
- Social profile và trang giới thiệu thương hiệu.
- Email template, newsletter và tài liệu tải xuống.
- Ứng dụng, QR code, mã chiến dịch và liên kết trong tài liệu bán hàng.
- Quảng cáo, chiến dịch PR và landing page đang hoạt động.
- Trang hỗ trợ, knowledge base và website con.

Với liên kết do doanh nghiệp kiểm soát, cập nhật trực tiếp URL mới thay vì tiếp tục dựa vào redirect. Với liên kết do bên ngoài kiểm soát, giữ redirect và chỉ yêu cầu cập nhật khi lợi ích đủ rõ.

### Theo dõi backlink sau migration

Định kỳ kiểm tra:

- Backlink mới có trỏ đến domain mới không?
- Các backlink quan trọng đến domain cũ có còn được redirect đúng không?
- Có backlink nào dẫn đến URL cũ không có mapping?
- Có trang nguồn nào thay đổi hoặc xóa liên kết sau migration không?
- Referring domains và landing pages có biến động bất thường không?

Các công cụ backlink bên thứ ba có độ trễ và cơ sở dữ liệu riêng. Không coi việc một công cụ chưa cập nhật liên kết là bằng chứng redirect hoặc backlink đã mất. Xác minh trực tiếp URL nguồn và URL đích khi cần.

## 8. Lịch theo dõi theo giai đoạn

Lịch dưới đây là khung tham khảo. Quy mô website, số URL, loại migration, tốc độ crawl và mức độ rủi ro có thể yêu cầu tần suất khác nhau.

| Giai đoạn | Tần suất gợi ý | Trọng tâm |
|---|---|---|
| Ngày phát hành đến 72 giờ | Nhiều lần mỗi ngày hoặc theo mức critical | Uptime, DNS/TLS, redirect, robots, noindex, canonical, sitemap, URL mẫu và lỗi server |
| Tuần 1–2 | Hằng ngày | Redirect coverage, crawl/index, URL lỗi, sitemap processing, traffic theo nhóm URL và log domain cũ |
| Tuần 3–6 | Vài lần mỗi tuần | Xu hướng index/canonical, clicks/impressions, URL mới nhận traffic, backlink và lỗi tái diễn |
| Tháng 2–3 | Hằng tuần hoặc theo rủi ro | Hiệu suất theo template/locale, ổn định redirect, dữ liệu lịch sử và các URL cũ còn request |
| Sau giai đoạn ổn định | Hằng tháng/quý và theo incident | Gia hạn domain/TLS, redirect integrity, backlink quan trọng, dữ liệu lịch sử và kiểm tra thay đổi hệ thống |

Không áp dụng lịch cứng cho mọi website. Với website nhỏ, có thể giảm tần suất sau khi các chỉ số ổn định; với website lớn, nhiều thị trường hoặc có doanh thu phụ thuộc organic cao, nên duy trì giám sát tự động và quy trình trực sự cố lâu dài.

### Ngày phát hành đến 72 giờ

Ưu tiên lỗi có thể gây mất khả năng truy cập diện rộng:

- Domain cũ và mới phân giải DNS, TLS hợp lệ.
- Redirect từ các URL mẫu hoạt động đúng.
- Không có robots `Disallow: /` hoặc noindex ngoài ý muốn trên template chính.
- URL mới quan trọng trả 200, canonical và hreflang đúng.
- Sitemap mới truy cập được.
- Không có spike 5xx, timeout hoặc redirect loop.
- GA4 và tracking ghi nhận page_view, landing page và key events.

### Tuần 1–2

Mở rộng kiểm tra từ URL mẫu sang nhóm template và locale. Theo dõi Googlebot truy cập domain cũ và mới, URL Inspection, Page indexing, sitemap status và các URL có mapping phức tạp. Phân tích clicks/impressions theo URL mapping thay vì chỉ nhìn tổng domain.

### Tuần 3–6

Tìm các lỗi còn sót: URL cũ không mapping, canonical Google chọn khác dự kiến, hreflang trỏ sai, sitemap thiếu URL mới, internal links vẫn qua redirect hoặc trang quan trọng trở thành orphan. Kiểm tra backlink quan trọng và cập nhật nguồn liên kết do doanh nghiệp kiểm soát.

### Tháng 2–3 và dài hạn

Đánh giá xu hướng theo template, locale, truy vấn và thị trường. Khi dữ liệu đủ ổn định, chuyển một phần kiểm tra thủ công sang monitoring định kỳ. Tiếp tục duy trì domain cũ, chứng chỉ và redirect theo chính sách dài hạn; không xóa chúng chỉ vì traffic trực tiếp đến domain cũ đã giảm.

## 9. KPI và ngưỡng theo dõi sau migration

Không có một KPI duy nhất chứng minh migration thành công. Nên kết hợp chỉ số kỹ thuật, crawl/index, tìm kiếm, hành vi và vận hành.

| Nhóm | KPI hoặc tín hiệu | Cách diễn giải |
|---|---|---|
| Redirect | Tỷ lệ URL cũ có mapping đúng; tỷ lệ đích trả 200; số loop/chain | Đo tính toàn vẹn của đường dẫn cũ-mới |
| Availability | Uptime, 5xx rate, DNS/TLS failures | Đo khả năng truy cập của cả hai domain |
| Crawl | Googlebot requests, response codes, host status | Xác định bot có thể truy cập và xử lý redirect/URL mới không |
| Index | URL mới được lập chỉ mục, canonical Google chọn, nhóm URL bị loại trừ | Theo dõi tiến trình xử lý URL mới và lỗi indexability |
| Search performance | Clicks, impressions, CTR, position theo URL mapping | Đánh giá hiệu suất tìm kiếm theo trang, truy vấn, locale và thiết bị |
| Analytics | Organic sessions, key events, revenue, landing pages | Đánh giá hành vi sau khi người dùng vào website |
| Backlinks | Referring domains quan trọng, URL nguồn và đích redirect | Bảo toàn đường dẫn từ website bên ngoài |
| Data continuity | Tỷ lệ dữ liệu có thể đối chiếu, sự kiện tracking hợp lệ | Đảm bảo so sánh trước/sau có ý nghĩa |
| Operations | MTTD, MTTR, incident recurrence, unresolved mapping | Đánh giá chất lượng vận hành migration |

### Theo dõi redirect coverage

\[
\text{Redirect coverage} =
\frac{\text{Số URL cũ cần redirect có mapping và đích hợp lệ}}{\text{Tổng URL cũ được xác định cần redirect}}\times 100\%
\]

Mẫu số cần loại trừ URL được quyết định trả 404/410 có chủ đích hoặc URL giữ nguyên, nhưng phải ghi rõ quy tắc loại trừ. Không tính URL không có mapping như đã hoàn tất.

### Theo dõi index coverage của URL mới

\[
\text{Index observation rate} =
\frac{\text{Số URL mới được xác nhận đã lập chỉ mục}}{\text{Số URL mới đủ điều kiện trong tập đo}}\times 100\%
\]

Đây là chỉ số theo mẫu/tập đo đã xác định, không nhất thiết bằng tỷ lệ index toàn website trong báo cáo Search Console. URL mới có thể chưa được crawl hoặc chưa đủ thời gian xử lý; ghi rõ ngày kiểm tra và nguồn dữ liệu.

### Theo dõi hiệu suất theo URL mapping

So sánh clicks/impressions của nhóm URL cũ trước migration với nhóm URL mới tương ứng sau migration. Với mapping một-nhiều hoặc nhiều-một, cần định nghĩa cách tổng hợp. Không so sánh một URL cũ với toàn bộ domain mới nếu phạm vi nội dung khác nhau.

Nếu clicks giảm nhưng impressions ổn định, điều tra CTR, vị trí và SERP. Nếu impressions giảm mạnh, kiểm tra crawl/index, canonical, nhu cầu và độ phủ truy vấn. Nếu GSC clicks ổn định nhưng GA4 sessions giảm, kiểm tra tracking và hành trình sau click.

## 10. Quản lý dữ liệu lịch sử và khả năng kiểm toán

### Tạo kho lưu trữ migration

Nên lưu một bộ hồ sơ có cấu trúc:

```text
migration-2026/
  00-plan/
    migration-brief.md
    url-mapping-v1.csv
    scope-and-exclusions.md
  01-before/
    crawl-before.csv
    sitemap-before.xml
    robots-before.txt
    gsc-performance-before.csv
    ga4-landing-pages-before.csv
    backlink-snapshot.csv
  02-deploy/
    release-records.md
    redirect-config-version.txt
    change-log.csv
  03-after/
    crawl-after.csv
    sitemap-after.xml
    gsc-performance-after.csv
    ga4-landing-pages-after.csv
    validation-results.md
  04-incidents/
    incident-log.md
    unresolved-mappings.csv
  05-decisions/
    monitoring-review.md
    long-term-maintenance.md
```

Đây là cấu trúc minh họa. Dùng hệ thống lưu trữ và quyền truy cập hiện hành của tổ chức. Lưu version, timestamp, người xuất và định nghĩa bộ lọc; không để dữ liệu quan trọng chỉ nằm trong máy cá nhân của một thành viên.

### Ghi nhận quyết định và thay đổi sau migration

Mọi thay đổi redirect, canonical, sitemap, robots, tracking hoặc URL mapping sau ngày phát hành cần có change record. Ghi rõ:

- Ngày/giờ và múi giờ.
- URL hoặc nhóm URL bị ảnh hưởng.
- Trạng thái trước và sau.
- Lý do thay đổi.
- Người phê duyệt và người triển khai.
- Kết quả kiểm tra.
- Tác động quan sát được và phần chưa thể kết luận.

Nếu thay mapping do phát hiện URL cũ không có trang thay thế, cập nhật phiên bản mapping và giữ lịch sử. Không ghi đè file gốc khiến nhóm không thể biết quyết định ban đầu là gì.

### Bảo đảm khả năng tái lập báo cáo

Mỗi báo cáo so sánh nên ghi:

- Property và nguồn dữ liệu.
- Khoảng thời gian, timezone và ngày xuất.
- Search type, bộ lọc và dimension.
- Quy tắc mapping URL cũ-mới và phiên bản mapping.
- Định nghĩa KPI và mẫu số.
- URL bị loại khỏi phân tích cùng lý do.
- Giới hạn dữ liệu hoặc thay đổi tracking.

Nhờ vậy, người khác có thể tái lập báo cáo và giải thích tại sao số liệu ở hai lần phân tích khác nhau.

## 11. Ví dụ thực tế: duy trì domain cũ sau khi đổi domain

Một website dịch vụ đã chuyển từ `old-example.com` sang `new-example.com`. Sau ngày phát hành, website mới hoạt động và phần lớn URL cũ đã được redirect. Ba tháng sau, nhóm nhận thấy request đến domain cũ vẫn còn, một số backlink quan trọng tiếp tục trỏ đến URL cũ và traffic organic trên domain mới chưa ổn định ở một vài nhóm trang.

### Tình trạng ban đầu

| Hạng mục | Quan sát |
|---|---|
| Domain cũ | Vẫn có request hằng ngày từ bookmark, backlink và bot |
| DNS/TLS | DNS còn hoạt động nhưng chứng chỉ `www` sắp hết hạn |
| Redirect | 96% URL trong mapping đi đến URL mới; một số URL cũ không có đích |
| Search Console | Domain mới có impressions tăng dần; một số URL cũ vẫn được crawl |
| GA4 | Cùng property nhưng một số phiên qua domain cũ bị ghi nhận referral ngoài dự kiến |
| Backlink | Một số đối tác và trang hồ sơ doanh nghiệp vẫn liên kết đến domain cũ |

### Phân tích

Nhóm xác định request đến domain cũ vẫn có giá trị và không nên tắt redirect. Chứng chỉ `www` cần được gia hạn để người dùng không gặp lỗi TLS. Các URL không có đích trong mapping được phân loại: một số có trang thay thế tương đương, một số nội dung đã ngừng cung cấp và không nên redirect về trang chủ.

Với GA4, nhóm kiểm tra cross-domain và referral configuration để xác định liệu việc chuyển domain có làm đứt session hoặc thay đổi attribution. Nhóm cũng cập nhật URL mới cho các đối tác có thể chỉnh sửa backlink.

### Kế hoạch xử lý

1. Gia hạn chứng chỉ và xác nhận DNS của cả apex và `www`.
2. Sửa các mapping còn thiếu, giữ 404/410 cho URL không có nội dung thay thế phù hợp.
3. Duy trì redirect trực tiếp đến URL mới và tiếp tục log request cũ.
4. Điều chỉnh GA4 để hành trình qua domain được ghi nhận nhất quán.
5. Cập nhật liên kết trên website đối tác và hồ sơ doanh nghiệp quan trọng.
6. Theo dõi Search Console hai domain, URL Inspection và hiệu suất theo nhóm URL mapping.
7. Lưu snapshot, change record và ngày đánh giá tiếp theo.

### Tiêu chí hoàn tất giai đoạn ổn định

- Domain cũ được gia hạn và có người sở hữu trách nhiệm.
- Tất cả URL cũ trong tập cần redirect có mapping và đích đã xác minh.
- Không có loop hoặc lỗi TLS/DNS trên hostname cũ.
- URL mới quan trọng có canonical, hreflang, sitemap và internal links đúng.
- Tracking ghi nhận phiên và key events nhất quán.
- Các lỗi index/crawl nghiêm trọng đã được xử lý hoặc có owner và kế hoạch.
- Dữ liệu trước/sau và quyết định migration được lưu trong kho hồ sơ.

Ba tháng không phải thời điểm tự động tắt redirect. Nhóm tiếp tục duy trì domain cũ và rà soát định kỳ theo lượng request, backlink, chi phí và rủi ro.

## 12. Khi nào có thể giảm tần suất theo dõi?

Có thể giảm tần suất kiểm tra thủ công khi:

- Domain cũ và mới ổn định về DNS, TLS và uptime.
- Redirect coverage đạt tiêu chí đã thống nhất, các URL quan trọng không có loop/đích lỗi.
- Canonical, hreflang, sitemap và internal links nhất quán trên các template/locale.
- Google đã crawl phần lớn nhóm URL quan trọng và trạng thái index không còn biến động bất thường ngoài dự kiến.
- Clicks/impressions theo nhóm URL mapping không còn có xu hướng giảm bất thường do lỗi migration.
- GA4 và các hệ thống analytics ghi nhận dữ liệu liên tục, không còn vấn đề attribution nghiêm trọng.
- Backlink quan trọng được cập nhật hoặc vẫn được redirect đúng.
- Không còn incident P1/P2 chưa xử lý và các lỗi còn lại có owner rõ ràng.
- Quy trình gia hạn domain, chứng chỉ và bảo trì redirect đã được bàn giao.

Giảm tần suất không đồng nghĩa ngừng giám sát. Chuyển các kiểm tra quan trọng sang lịch tự động, giữ cảnh báo cho DNS/TLS, uptime, redirect và lỗi URL. Domain cũ tiếp tục được duy trì theo chính sách dài hạn.

## 13. Những tình huống cần mở lại điều tra

Ngay cả khi migration đã ổn định, cần mở lại điều tra nếu:

- Domain cũ đột ngột tăng 404, 5xx hoặc không còn phân giải.
- Chứng chỉ TLS hết hạn hoặc DNS bị thay đổi.
- Redirect bị xóa, ghi đè hoặc bắt đầu tạo chain/loop.
- Domain mới thay đổi canonical, robots, hreflang hoặc sitemap ngoài kế hoạch.
- Search Console ghi nhận nhiều URL mới bị loại khỏi index hoặc canonical Google chọn thay đổi bất thường.
- Một thị trường/ngôn ngữ mất traffic trong khi các phiên bản khác ổn định.
- Backlink quan trọng bị mất hoặc đích redirect không còn phù hợp.
- GA4 xuất hiện referral spike, direct tăng bất thường hoặc page_view giảm sau deploy.
- Website thực hiện một migration tiếp theo hoặc đổi cấu trúc URL lần nữa.

Khi có migration tiếp theo, rà soát toàn bộ redirect chain lịch sử và cập nhật trực tiếp đến URL cuối cùng. Không để domain cũ thứ nhất redirect sang domain thứ hai rồi mới sang domain thứ ba nếu có thể chuẩn hóa mapping.

## 14. Mẫu runbook theo dõi dài hạn

```text
MIGRATION ID:
OLD DOMAIN:
NEW DOMAIN:
GO-LIVE DATE:
OWNER:
BACKUP OWNER:

1. DOMAIN AND INFRASTRUCTURE
- Registrar / renewal date:
- DNS provider / records:
- TLS certificate expiry:
- CDN / WAF / redirect service:
- Hostnames covered:

2. REDIRECT HEALTH
- Total old URLs requiring redirect:
- URLs mapped and verified:
- Redirect coverage:
- Destination 200 rate:
- 404/410 intentional URLs:
- Redirect loops/chains:
- Old-domain requests trend:

3. SEARCH ENGINE PROCESSING
- Old property status:
- New property status:
- Sitemap last read/status:
- Important URLs crawled again:
- New URL index observations:
- Canonical mismatches:
- Hreflang errors:

4. MEASUREMENT AND HISTORY
- GA4 property/data stream:
- Cross-domain/referral checks:
- GSC export dates and filters:
- Baseline and comparison windows:
- URL mapping version:
- Logs/archive location:

5. EXTERNAL REFERENCES
- Priority backlinks updated:
- Important profiles/directories updated:
- Outstanding external links:
- Old URLs still receiving requests:

6. INCIDENTS AND ACTIONS
- Alert/incident ID:
- Evidence:
- Root cause:
- Owner/deadline:
- Verification result:
- Next review date:

7. LONG-TERM DECISION
- Redirect maintenance policy:
- Domain renewal owner:
- Certificate renewal owner:
- Monitoring frequency:
- Open risks and exceptions:
```

## 15. Sai lầm thường gặp trong giai đoạn theo dõi

**Hủy domain cũ sau khi website mới hoạt động.** Domain cũ vẫn có thể nhận request, backlink và bookmark. Giữ quyền kiểm soát, DNS, TLS và redirect theo chính sách dài hạn.

**Xóa redirect sau vài tuần hoặc vài tháng.** Google và người dùng có thể tiếp tục truy cập URL cũ. Duy trì redirect lâu dài; không dùng mốc một năm như ngày tự động xóa.

**Chỉ redirect trang chủ.** Người dùng từ URL cũ cần đến nội dung tương ứng. Dùng mapping theo từng URL hoặc nhóm URL có quan hệ rõ.

**Chặn domain cũ bằng robots.txt.** Điều này có thể ngăn Googlebot đọc redirect. Hãy để crawler truy cập URL cũ để thấy phản hồi chuyển hướng.

**Bỏ chứng chỉ HTTPS cũ.** Trình duyệt cần thiết lập TLS trước khi nhận redirect. Duy trì chứng chỉ cho hostname cũ còn sử dụng.

**Xóa Search Console property cũ.** Mất khả năng theo dõi dữ liệu cũ và kiểm tra xử lý migration. Giữ property và quyền truy cập phù hợp.

**Tạo GA4 property mới mà không có kế hoạch đối chiếu.** Dữ liệu lịch sử có thể bị chia và định nghĩa metric khác nhau. Duy trì tính liên tục hoặc ghi rõ mốc chuyển đổi.

**Coi URL mới trả 200 là đã index.** HTTP 200 chỉ xác nhận request thành công. Dùng URL Inspection và báo cáo index để theo dõi xử lý.

**Coi traffic domain cũ giảm là có thể tắt redirect.** Request ít vẫn có thể đến từ backlink quan trọng hoặc người dùng quay lại. Kiểm tra cả giá trị và rủi ro, không chỉ volume.

**Không lưu mapping và snapshot.** Không thể giải thích URL nào được chuyển, hợp nhất hoặc loại bỏ. Lưu phiên bản và metadata của dữ liệu.

**Không cập nhật liên kết bên ngoài quan trọng.** Redirect tiếp tục hoạt động nhưng tạo phụ thuộc không cần thiết. Cập nhật những nguồn do doanh nghiệp kiểm soát và backlink có giá trị.

## 16. Checklist duy trì sau migration

**Domain và hạ tầng**

- [ ] Domain cũ còn quyền sở hữu và có lịch gia hạn.
- [ ] DNS của apex, `www` và subdomain liên quan còn hoạt động.
- [ ] TLS hợp lệ cho mọi hostname cũ cần redirect.
- [ ] Không xóa nhầm bản ghi DNS phục vụ email hoặc hệ thống khác.
- [ ] Domain mới ổn định về uptime, DNS và TLS.

**Redirect**

- [ ] Redirect cũ được duy trì theo chính sách dài hạn.
- [ ] URL cũ chuyển đến URL mới tương đương.
- [ ] Không có loop, chain không cần thiết hoặc đích 4xx/5xx ngoài chủ đích.
- [ ] Query parameter quan trọng được xử lý đúng.
- [ ] Robots không chặn Googlebot truy cập URL cũ cần thấy redirect.
- [ ] Log domain cũ được theo dõi và lưu trữ phù hợp.

**Search Console và index**

- [ ] Giữ property cũ và property mới.
- [ ] Sitemap mới được gửi và theo dõi.
- [ ] URL Inspection được dùng trên nhóm URL quan trọng.
- [ ] Page indexing, Crawl stats và canonical được rà soát.
- [ ] Theo dõi URL cũ và mới theo URL mapping.

**Analytics và dữ liệu lịch sử**

- [ ] GA4 tracking, cross-domain và referral được kiểm tra.
- [ ] Baseline GSC/GA4 trước migration được lưu.
- [ ] Crawl snapshot, sitemap, robots, redirect map và change log có phiên bản.
- [ ] Báo cáo ghi rõ timezone, bộ lọc, property và cách tổng hợp URL.
- [ ] Log được lưu theo chính sách bảo mật và thời hạn phù hợp.

**Backlink và vận hành dài hạn**

- [ ] Backlink và nguồn liên kết quan trọng được ưu tiên cập nhật.
- [ ] Hồ sơ doanh nghiệp, đối tác và tài liệu do doanh nghiệp quản lý dùng URL mới.
- [ ] Có owner và backup owner cho domain, TLS, DNS và redirect.
- [ ] Có lịch review định kỳ và cảnh báo khi cấu hình thay đổi.
- [ ] Các incident còn mở có người phụ trách và mốc xử lý.
- [ ] Quyết định giảm tần suất theo dõi có bằng chứng và được ghi lại.

## Tài liệu tham khảo chính thức

- [Google Search Central — Site moves with URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes)
- [Google Search Central — Change a site's URL with redirects](https://developers.google.com/search/docs/crawling-indexing/301-redirects)
- [Google Search Console — Change of Address tool](https://support.google.com/webmasters/answer/9370220)
- [Google Search Central — Consolidate duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls)
- [Google Analytics — Cross-domain measurement](https://support.google.com/analytics/answer/10071811)

## Kết luận

Giai đoạn theo dõi sau migration cần duy trì domain cũ, DNS, TLS và redirect trong thời gian dài; theo dõi song song domain cũ và mới; giữ Search Console, GA4, log, backlink và snapshot lịch sử; đồng thời cập nhật các liên kết bên ngoài quan trọng. Đo redirect coverage, trạng thái crawl/index, canonical, clicks, impressions, sessions và chuyển đổi theo URL mapping để hiểu quá trình chuyển đổi thực tế. Chỉ giảm tần suất kiểm tra khi các nhóm URL quan trọng ổn định, lỗi đã được xử lý và trách nhiệm bảo trì dài hạn được bàn giao. Việc duy trì đúng các tài nguyên và dữ liệu này giúp người dùng tiếp tục đến đúng nội dung, bảo toàn giá trị liên kết và giúp đội SEO có đủ bằng chứng để đánh giá migration sau khi phát hành.
