# Quản lý thay đổi tên miền và công cụ thông báo khi phù hợp

Thay đổi tên miền là một dạng website migration có ảnh hưởng đến cách người dùng, công cụ tìm kiếm và các hệ thống bên ngoài nhận diện website. Doanh nghiệp có thể đổi từ domain cũ sang domain mới vì đổi thương hiệu, sáp nhập, tái cấu trúc thị trường hoặc chuyển quyền sở hữu. Nếu không chuẩn bị kỹ, các URL đang có traffic, backlink và lịch sử tìm kiếm có thể bị gián đoạn; người dùng có thể gặp lỗi truy cập; dữ liệu đo lường và các chiến dịch marketing có thể tiếp tục trỏ về địa chỉ cũ.

Quản lý thay đổi tên miền cần một kế hoạch thống nhất từ chuẩn bị, xác minh quyền sở hữu, lập bản đồ URL, thiết lập redirect, cấu hình Search Console, cập nhật các hệ thống liên quan đến cutover và theo dõi sau chuyển đổi. Công cụ Change of Address trong Google Search Console có thể giúp thông báo một số loại thay đổi tên miền cho Google khi điều kiện phù hợp. Công cụ này không thay thế redirect, không tự chuyển nội dung và không bảo đảm thứ hạng hoặc traffic được giữ nguyên.

Bài học này hướng dẫn cách phân loại thay đổi tên miền, chuẩn bị domain mới, lập kế hoạch chuyển URL, triển khai redirect, sử dụng công cụ thông báo đúng trường hợp, cập nhật hệ sinh thái kỹ thuật và marketing, xử lý ngày cutover và theo dõi kết quả. Mục tiêu là giảm gián đoạn, bảo toàn khả năng truy cập và giúp công cụ tìm kiếm hiểu mối quan hệ giữa website cũ với website mới.

## 1. Xác định chính xác loại thay đổi tên miền

Trước khi chọn công cụ hoặc viết redirect rule, cần xác định migration thực sự thay đổi thành phần nào của URL. Những thay đổi nhìn giống nhau với người dùng có thể có yêu cầu xử lý khác nhau đối với công cụ tìm kiếm.

### Các loại thay đổi phổ biến

| Loại thay đổi | Ví dụ | Cách xử lý chính |
|---|---|---|
| Đổi domain | oldbrand.com sang newbrand.com | Mapping URL, redirect, xác minh Search Console và thông báo khi phù hợp |
| Đổi subdomain | shop.example.com sang store.example.com | Mapping, redirect và kiểm tra phạm vi property |
| Đổi www/non-www | www.example.com sang example.com | Chọn host chuẩn, redirect, canonical và sitemap |
| Đổi HTTP sang HTTPS | http://example.com sang https://example.com | Cài TLS, redirect và cập nhật tài nguyên bảo mật |
| Đổi path trong cùng domain | example.com/blog/ sang example.com/guides/ | Mapping URL và redirect theo path |
| Đổi domain cùng cấu trúc URL | oldbrand.com/product/a/ sang newbrand.com/product/a/ | Redirect tương ứng, cập nhật liên kết và tài sản |
| Đổi domain cùng CMS hoặc nền tảng | Chuyển domain và CMS trong một đợt | Kiểm soát cả URL, nội dung, template, indexability và tracking |
| Hợp nhất nhiều domain | brand-a.com và brand-b.com về brand.com | Mapping riêng cho từng domain nguồn và kế hoạch chuyển tín hiệu |

### Khi nào dùng công cụ Change of Address?

Change of Address trong Google Search Console được thiết kế để thông báo với Google rằng website đang chuyển từ một domain hoặc subdomain sang một địa chỉ domain/subdomain khác trong các trường hợp được công cụ hỗ trợ.

Công cụ này thường phù hợp khi chuyển từ:

- old-domain.com sang new-domain.com;
- www.old-domain.com sang www.new-domain.com;
- subdomain cũ sang subdomain mới;
- domain cũ sang một host/domain mới theo phạm vi mà Search Console hỗ trợ.

Công cụ này không phải lựa chọn cho mọi thay đổi URL. Các trường hợp sau thường cần xử lý bằng redirect và cấu hình website, không dùng Change of Address như một thông báo thay thế:

- Chỉ chuyển HTTP sang HTTPS.
- Chỉ đổi đường dẫn trong cùng domain.
- Chỉ đổi cấu trúc thư mục hoặc slug.
- Chỉ đổi canonical giữa các URL trên cùng website.
- Chỉ thay thiết kế hoặc CMS nhưng giữ nguyên domain.

Giao diện và điều kiện hỗ trợ của Search Console có thể thay đổi. Trước khi thực hiện, kiểm tra hướng dẫn hiện hành trong tài khoản và xác nhận loại property được hỗ trợ. Không cố gửi yêu cầu nếu migration không thuộc phạm vi công cụ.

### Tách domain migration khỏi rebranding

Đổi tên miền có thể đi kèm đổi tên thương hiệu, logo, tên sản phẩm, email và thông tin pháp lý. Đây là hai luồng công việc liên quan nhưng khác nhau:

- Domain migration xử lý URL, redirect, canonical, crawl, index và tín hiệu tìm kiếm.
- Rebranding xử lý tên thương hiệu, nội dung, nhận diện, thông tin doanh nghiệp và các điểm chạm với khách hàng.

Nếu chỉ đổi domain nhưng thương hiệu không đổi, cần giữ cách gọi thương hiệu nhất quán trên website và các tài sản khác. Nếu đổi cả thương hiệu, cần lập kế hoạch nội dung và truyền thông riêng, tránh thay đồng loạt nhiều tín hiệu mà không lưu lại mốc thời gian.

## 2. Xây dựng kế hoạch chuyển domain

Một kế hoạch tốt xác định phạm vi, người sở hữu, thời điểm và điều kiện hoàn tất. Không nên để việc đổi domain chỉ là một thao tác DNS hoặc thay giá trị host trong CMS.

### Các quyết định cần chốt

- Domain nguồn và domain đích.
- Các subdomain có tham gia migration hay không.
- URL nào giữ nguyên path, URL nào thay đổi path.
- Trang nào được giữ, cập nhật, hợp nhất hoặc loại bỏ.
- Phương án redirect cho từng URL cũ.
- Thời điểm chuyển DNS và phát hành redirect.
- Ai sở hữu domain, DNS, TLS và Search Console.
- Các hệ thống bên thứ ba cần cập nhật.
- Kế hoạch rollback và người có quyền quyết định.
- Metric và ngưỡng cảnh báo sau migration.

### Lập danh sách property và host

Một website có thể sử dụng nhiều host:

| Host / property | Vai trò | Quyết định |
|---|---|---|
| oldbrand.com | Domain cũ chính | Giữ quyền kiểm soát và redirect |
| www.oldbrand.com | Host cũ phụ | Redirect về URL tương ứng trên domain mới |
| blog.oldbrand.com | Blog trên subdomain | Chuyển riêng hoặc giữ theo quyết định |
| shop.oldbrand.com | Cửa hàng | Xác định có chuyển sang domain mới hay không |
| newbrand.com | Domain đích | Xác minh, triển khai nội dung và nhận traffic |
| staging.newbrand.com | Môi trường thử nghiệm | Chặn truy cập/index theo chính sách staging |

Không mặc định mọi subdomain đều nằm trong cùng một migration. Blog, help center, checkout, CDN asset và ứng dụng có thể dùng hạ tầng hoặc chủ sở hữu khác nhau. Mỗi host cần có quyết định rõ.

### Lập timeline và người phụ trách

| Giai đoạn | Công việc | Người phụ trách chính |
|---|---|---|
| Chuẩn bị | Kiểm kê URL, baseline, mapping và tài sản | SEO, nội dung, data |
| Xác minh | Domain, DNS, TLS, Search Console và quyền truy cập | Kỹ thuật, quản trị domain |
| Staging | Kiểm thử nội dung, redirect, canonical, robots và tracking | Kỹ thuật, SEO, QA |
| Cutover | Chuyển DNS, phát hành redirect và website mới | Kỹ thuật / DevOps |
| Thông báo | Gửi Change of Address nếu phù hợp, cập nhật sitemap | SEO |
| Ổn định | Theo dõi crawl, index, traffic, lỗi và chuyển đổi | SEO, kỹ thuật, data |
| Hậu migration | Cập nhật backlink, tài sản, tài liệu và đóng dự án | Marketing, chủ sở hữu nghiệp vụ |

Ghi ngày giờ theo một múi giờ thống nhất. Nếu nhóm kỹ thuật triển khai theo UTC còn nhóm marketing báo cáo theo giờ địa phương, cần lưu cả mốc gốc và cách quy đổi.

## 3. Chuẩn bị domain mới trước khi chuyển

Domain đích cần sẵn sàng trước khi chuyển người dùng và bot. Không nên chuyển DNS trước rồi mới hoàn thiện chứng chỉ, routing, nội dung hoặc cấu hình indexability.

### Quyền sở hữu và quản trị domain

Xác nhận:

- Domain đã được đăng ký và nằm trong tài khoản quản trị của tổ chức.
- Thông tin chủ sở hữu, người liên hệ và phương thức khôi phục được cập nhật.
- Tự động gia hạn và phương thức thanh toán hoạt động.
- DNS được quản lý bởi nhóm có trách nhiệm.
- Có kiểm soát xác thực đa yếu tố và phân quyền.
- Domain cũ sẽ tiếp tục được duy trì và gia hạn trong thời gian dài sau migration.

Không để domain cũ hết hạn ngay sau khi chuyển. Người khác có thể đăng ký lại domain đó, gây rủi ro bảo mật, giả mạo thương hiệu, mất redirect và mất khả năng nhận traffic từ backlink hoặc bookmark cũ. Giữ quyền kiểm soát domain cũ ít nhất trong suốt thời gian redirect cần hoạt động; trên thực tế, duy trì lâu dài thường là lựa chọn an toàn hơn.

### DNS và chứng chỉ TLS

Chuẩn bị các bản ghi DNS cần thiết:

- A/AAAA hoặc CNAME cho website.
- CNAME/A cho các subdomain liên quan.
- MX, SPF, DKIM và DMARC nếu email dùng domain.
- Các bản ghi xác minh dịch vụ bên thứ ba.
- CAA nếu tổ chức có chính sách giới hạn nhà phát hành chứng chỉ.
- Các bản ghi cần cho CDN, WAF hoặc dịch vụ lưu trữ.

Cài chứng chỉ TLS hợp lệ cho domain mới và các host cần thiết. Kiểm tra chuỗi chứng chỉ, gia hạn tự động, redirect HTTP sang HTTPS và tài nguyên mixed content. Không để URL mới trả lỗi chứng chỉ hoặc chuyển qua lại giữa HTTP và HTTPS.

Nếu thay DNS, xem xét TTL và kế hoạch cutover. TTL thấp hơn trước thời điểm chuyển có thể giúp thay đổi được cập nhật nhanh hơn ở một số resolver, nhưng không bảo đảm mọi nơi cập nhật cùng lúc. Giữ website cũ sẵn sàng trong giai đoạn propagation.

### Website mới và môi trường staging

Trước cutover, kiểm tra domain mới:

- Các URL đích trả mã HTTP mong đợi.
- Nội dung chính và media hiển thị đầy đủ.
- Title, heading, metadata và structured data phù hợp.
- Canonical trỏ đến domain mới.
- Internal links không còn trỏ nhầm sang domain cũ nếu không có chủ đích.
- Robots.txt cho phép crawl các trang cần index.
- Meta robots và X-Robots-Tag không chứa noindex ngoài ý muốn.
- Sitemap chỉ khai báo URL chuẩn trên domain mới.
- Hreflang tham chiếu đúng các phiên bản tương ứng.
- Form, login, checkout và chức năng quan trọng hoạt động.

Staging nên được bảo vệ bằng xác thực hoặc biện pháp phù hợp; có thể dùng noindex như một lớp bổ sung nhưng không coi đó là biện pháp bảo vệ truy cập. Khi production sẵn sàng, kiểm tra để không vô tình mang chỉ thị chặn index từ staging sang domain mới.

## 4. Lập bản đồ URL cũ sang URL mới

Redirect chỉ có ý nghĩa khi URL đích phù hợp với nội dung và ý định của URL nguồn. Cần dùng inventory đã chốt để tạo mapping trước cutover.

### Các kiểu chuyển đổi

| Kiểu | Ví dụ | Hành động |
|---|---|---|
| Giữ path | oldbrand.com/category/a/ sang newbrand.com/category/a/ | Redirect 301/308 đến URL tương ứng |
| Đổi path | oldbrand.com/p/a/ sang newbrand.com/products/a/ | Mapping theo nội dung và mục đích |
| Hợp nhất | Hai bài cũ thành một bài mới | Redirect từng URL cũ đến bài hợp nhất phù hợp |
| Loại bỏ | Trang cũ không còn giá trị và không có trang thay thế | Trả 404/410 theo chính sách |
| Giữ nguyên URL đích | Một số host hoặc khu vực không chuyển | Ghi rõ phạm vi và tránh redirect ngoài ý muốn |

### Các trường trong URL mapping

| Trường | Mục đích |
|---|---|
| Old URL | URL đầy đủ trên domain cũ |
| New URL | URL đích đầy đủ trên domain mới |
| Page type | Loại trang |
| Content ID | Mã nội dung hoặc thực thể ổn định |
| Action | Keep, redirect, consolidate hoặc retire |
| HTTP expected | Mã phản hồi mong đợi |
| Canonical expected | Canonical của trang đích |
| Indexability | Có cần index hay loại trừ có chủ đích |
| Priority | P1/P2/P3 |
| Clicks / impressions | Baseline từ Search Console |
| Sessions / conversions | Baseline từ Analytics và hệ thống nghiệp vụ |
| Backlinks | Liên kết ngoài trỏ đến URL cũ |
| Owner | Người phê duyệt mapping |
| Validation | Trạng thái kiểm tra |

Mỗi URL cũ cần có một quyết định. Không để URL quan trọng thiếu đích hoặc bị redirect về homepage chỉ để tránh lỗi 404.

### Chọn đích redirect phù hợp

Ưu tiên trang mới tương đương về chủ đề, nội dung và search intent:

- Danh mục cũ chuyển đến danh mục mới cùng loại.
- Sản phẩm cũ chuyển đến sản phẩm thay thế thực sự tương đương.
- Bài hướng dẫn cũ chuyển đến bài mới đã hợp nhất nội dung tương ứng.
- Trang địa phương cũ chuyển đến trang đúng khu vực.
- Phiên bản ngôn ngữ cũ chuyển đến phiên bản cùng ngôn ngữ và thị trường.

Nếu không có trang thay thế phù hợp, xử lý 404 hoặc 410 theo quyết định. Redirect không liên quan có thể gây trải nghiệm kém và không bảo toàn giá trị của URL nguồn.

### Giữ lại tham số cần thiết

Nếu URL cũ có query parameters, xác định tham số nào cần được giữ:

- Tracking parameters có thể được xử lý riêng.
- Mã sản phẩm hoặc biến thể có thể cần để xác định đúng trang.
- Tham số ngôn ngữ hoặc khu vực có thể quyết định phiên bản đích.
- Tham số tìm kiếm hoặc bộ lọc có thể cần canonical hoặc chính sách riêng.

Không xóa mọi query string một cách máy móc. Kiểm tra các luồng quan trọng như tìm kiếm, lọc, giỏ hàng và liên kết chiến dịch.

## 5. Triển khai redirect cho domain cũ

Với một lần đổi domain, redirect là cơ chế chính để đưa người dùng và crawler từ URL cũ đến URL mới tương ứng. Redirect cần hoạt động ở cấp server, CDN hoặc nền tảng routing đáng tin cậy.

### Dùng redirect vĩnh viễn phù hợp

Thông thường dùng 301 hoặc 308 khi URL cũ đã được chuyển vĩnh viễn:

- 301 là chuyển hướng vĩnh viễn phổ biến.
- 308 cũng là chuyển hướng vĩnh viễn và giữ nguyên method theo đặc tả HTTP.

Không dùng meta refresh hoặc JavaScript redirect làm phương án chính cho migration. Những cách đó có thể tạo trải nghiệm không nhất quán và không thay thế được redirect HTTP đúng.

### Quy tắc redirect theo URL

Ví dụ về ý tưởng mapping:

| URL cũ | URL mới | Kết quả mong đợi |
|---|---|---|
| https://oldbrand.com/ | https://newbrand.com/ | 301/308 đến homepage tương ứng |
| https://oldbrand.com/category/a/ | https://newbrand.com/category/a/ | 301/308 đến danh mục A |
| https://oldbrand.com/product/x/ | https://newbrand.com/products/x/ | 301/308 đến sản phẩm X |
| https://oldbrand.com/guide/old/ | https://newbrand.com/guides/current/ | 301/308 nếu nội dung mới thay thế phù hợp |

Bảng trên chỉ minh họa. Hãy dùng mapping đã được phê duyệt của dự án.

### Tránh redirect chain và loop

Nếu old URL chuyển đến một URL trung gian rồi mới đến URL cuối, hãy cập nhật rule để chuyển trực tiếp đến đích cuối phù hợp.

Kiểm tra:

- A chuyển đến B và B trả 200.
- Không có A chuyển B, B chuyển A.
- Không có nhiều redirect nối tiếp.
- Không có redirect giữa www/non-www hoặc HTTP/HTTPS lặp qua lại.
- Redirect giữ đúng path và tham số cần thiết.
- Redirect không phụ thuộc cookie hoặc thiết bị theo cách gây khác biệt ngoài ý muốn.

### Giữ domain cũ hoạt động

Không gỡ domain cũ ngay sau khi DNS chuyển. Domain cũ cần tiếp tục nhận request để trả redirect cho:

- Người dùng dùng bookmark.
- Backlink từ website bên ngoài.
- Kết quả tìm kiếm cũ chưa cập nhật.
- Liên kết trong email, tài liệu và bài đăng cũ.
- Bot đang crawl lại URL cũ.

Giữ redirect càng lâu càng tốt; tối thiểu nên duy trì ít nhất một năm sau migration, và lâu hơn nếu còn traffic, backlink hoặc người dùng truy cập. Không để domain cũ hết hạn trong thời gian redirect còn cần thiết.

## 6. Cấu hình canonical, sitemap và internal links trên domain mới

Redirect giúp chuyển URL cũ. Các tín hiệu nội bộ của website mới cũng cần thống nhất để công cụ tìm kiếm hiểu domain đích là phiên bản chính.

### Canonical

Trên domain mới:

- Trang cần index thường khai báo canonical đến URL chuẩn trên domain mới.
- Không để canonical tự tham chiếu về domain cũ.
- Không để canonical trỏ đến URL redirect hoặc trang không tương đương.
- Không tạo nhiều canonical xung đột trong HTML và DOM render.
- Với trang được hợp nhất, canonical và redirect cần phù hợp với quyết định mapping.

Canonical là tín hiệu, không phải chỉ thị tuyệt đối. Google có thể chọn URL khác nếu các tín hiệu còn lại không nhất quán.

### Sitemap XML

Tạo sitemap cho domain mới:

- Chỉ chứa URL chuẩn cần được khám phá/index.
- Dùng URL HTTPS và host chuẩn.
- Loại URL redirect, noindex hoặc canonical sang trang khác.
- Cập nhật lastmod khi nội dung thực sự thay đổi.
- Tách sitemap theo loại trang hoặc ngôn ngữ nếu cần quản lý.
- Kiểm tra sitemap index và mọi sitemap con.

Không gửi sitemap cũ như sitemap chính của domain mới. Có thể giữ sitemap cũ trong giai đoạn chuyển đổi theo kế hoạch nếu cần phục vụ giám sát, nhưng cần phân biệt rõ sitemap cũ và sitemap mới.

### Internal links

Cập nhật liên kết nội bộ để trỏ thẳng đến domain mới:

- Navigation và footer.
- Breadcrumb.
- Liên kết trong nội dung.
- Module bài viết hoặc sản phẩm liên quan.
- CTA và form.
- Trang hub và danh mục.
- Structured data có URL tham chiếu.

Redirect vẫn cần thiết cho URL cũ, nhưng internal links không nên tiếp tục đi qua domain cũ nếu có thể cập nhật. Điều này giúp giảm redirect và giữ cấu trúc website nhất quán.

### Hreflang và structured data

Nếu website có nhiều ngôn ngữ hoặc khu vực:

- Cập nhật hreflang sang URL mới.
- Giữ tham chiếu hai chiều phù hợp giữa các phiên bản.
- Xác nhận canonical của từng ngôn ngữ trỏ đến đúng URL.
- Cập nhật URL trong structured data như Organization, WebSite, Product, Article hoặc BreadcrumbList khi phù hợp.
- Kiểm tra logo, sameAs và các URL nhận diện thương hiệu.

Không để hreflang trỏ đến domain cũ sau cutover nếu phiên bản tương ứng đã chuyển.

## 7. Sử dụng Change of Address trong Google Search Console khi phù hợp

Change of Address là công cụ trong Search Console để thông báo cho Google về việc chuyển một website từ domain hoặc subdomain cũ sang domain/subdomain mới trong các trường hợp được hỗ trợ.

Công cụ giúp Google hiểu mối quan hệ giữa site nguồn và site đích trong quá trình chuyển đổi. Nó không tự tạo redirect, không sao chép nội dung, không thay đổi DNS và không bảo đảm thứ hạng được giữ nguyên.

### Điều kiện chuẩn bị

Trước khi gửi yêu cầu, cần:

- Có quyền sở hữu đã xác minh đối với site cũ trong Search Console.
- Xác minh quyền sở hữu site mới.
- Đảm bảo cả hai property được quản lý trong tài khoản có quyền phù hợp.
- Domain mới đã hoạt động và có thể truy cập.
- Redirect từ URL cũ sang URL mới đã được triển khai và kiểm tra.
- Nội dung, canonical và sitemap trên domain mới đã sẵn sàng.
- Không có chỉ thị noindex hoặc robots chặn nhầm domain mới.
- Đã xác định đúng phạm vi migration mà công cụ hỗ trợ.

Tên property, loại xác minh và giao diện có thể thay đổi. Kiểm tra hướng dẫn Search Console hiện hành trong tài khoản trước khi thao tác.

### Quy trình sử dụng ở mức tổng quát

1. Mở Google Search Console và chọn property của domain cũ.
2. Truy cập công cụ Change of Address trong khu vực cài đặt hoặc công cụ di chuyển địa chỉ.
3. Chọn domain/site đích đã được xác minh.
4. Thực hiện các bước xác nhận mà Search Console yêu cầu, bao gồm kiểm tra quyền sở hữu và redirect nếu có.
5. Gửi yêu cầu khi công cụ xác nhận migration đủ điều kiện.
6. Lưu ngày gửi, property nguồn, property đích và người thực hiện.
7. Theo dõi trạng thái yêu cầu và các báo cáo Search Console của cả hai site.

Không gửi yêu cầu cho một domain đích sai hoặc migration chưa sẵn sàng. Nếu có nhiều domain nguồn được hợp nhất, xử lý từng site nguồn theo phạm vi và hướng dẫn của công cụ.

### Khi công cụ không áp dụng

Nếu chỉ đổi HTTP sang HTTPS, đổi path trong cùng domain hoặc đổi thiết kế/CMS mà không chuyển domain, không cố dùng Change of Address. Hãy triển khai redirect và các cấu hình phù hợp với loại thay đổi thực tế.

Nếu công cụ không xuất hiện hoặc từ chối yêu cầu, kiểm tra:

- Property nguồn và đích có được xác minh đúng không.
- Người thao tác có đủ quyền không.
- Redirect đã hoạt động từ domain cũ sang domain mới chưa.
- Domain đích có phải loại di chuyển được hỗ trợ không.
- Có nhầm property, host hoặc protocol không.

Thông báo từ công cụ là một tín hiệu hỗ trợ quá trình chuyển đổi, không phải điều kiện duy nhất quyết định migration thành công.

## 8. Cập nhật các hệ thống và tài sản bên ngoài

Đổi domain không chỉ ảnh hưởng website. Nhiều hệ thống tiếp tục sử dụng URL cũ trong quảng cáo, feed sản phẩm, email, ứng dụng, đối tác và hồ sơ doanh nghiệp.

### Hệ thống đo lường và quảng cáo

Rà soát:

- Google Analytics / GA4: domain, cross-domain measurement nếu hành trình đi qua nhiều domain, landing page và referral.
- Google Tag Manager: tag, trigger, consent và event.
- Google Ads: final URL, tracking template, conversion linker và landing page.
- Merchant Center: website URL, product feed và link sản phẩm.
- Meta Ads hoặc nền tảng quảng cáo khác: URL đích và pixel.
- Công cụ A/B testing, personalization và heatmap.
- Dashboard và báo cáo có lọc theo hostname.

Nếu checkout hoặc hệ thống thanh toán vẫn nằm trên domain khác, kiểm tra cross-domain measurement và luồng referral để tránh phiên bị tách hoặc nguồn truy cập bị ghi sai. Không thay đổi attribution chỉ để làm số liệu mới giống số cũ; hãy ghi lại cấu hình và kiểm tra tính liên tục của dữ liệu.

### Hồ sơ doanh nghiệp và kênh truyền thông

Cập nhật khi phù hợp:

- Google Business Profile và website link.
- Hồ sơ mạng xã hội.
- Trang giới thiệu trên đối tác và danh bạ ngành.
- Hồ sơ báo chí và trang nhà đầu tư.
- Email chữ ký và mẫu tài liệu.
- Tài liệu PDF, brochure và QR code.
- Link trong ứng dụng, deep links và thông báo đẩy.
- Link trong chiến dịch email và automation.

Nếu có đổi thương hiệu, đồng bộ tên, logo, mô tả và thông tin liên hệ theo kế hoạch rebranding. Không chỉ thay URL trong khi nội dung doanh nghiệp vẫn hiển thị thông tin cũ hoặc mâu thuẫn.

### Email và hệ thống xác thực

Nếu domain cũ đang dùng email, không xóa bản ghi MX hoặc dịch vụ mail trong quá trình migration website. Domain website và domain email có thể cùng tên nhưng vận hành độc lập.

Kiểm tra:

- MX, SPF, DKIM và DMARC.
- Địa chỉ email gửi thông báo và form.
- OAuth redirect URI và allowed domains.
- CORS allowlist.
- Callback URL của thanh toán và dịch vụ bên thứ ba.
- CSP, webhook và API endpoint.
- Cookie domain và chính sách bảo mật.

Một số thay đổi này không ảnh hưởng trực tiếp đến SEO nhưng có thể làm form, đăng nhập hoặc thanh toán hỏng, khiến chuyển đổi giảm sau migration.

## 9. Cập nhật backlink và thông báo cho đối tác

Backlink từ website bên ngoài có thể tiếp tục trỏ đến domain cũ trong thời gian dài. Redirect giúp người dùng đến trang mới, nhưng các liên kết quan trọng nên được cập nhật khi có thể.

### Ưu tiên nguồn liên kết

Ưu tiên liên hệ:

- Website báo chí và ấn phẩm chuyên ngành.
- Đối tác chiến lược.
- Hiệp hội hoặc tổ chức nghề nghiệp.
- Nhà cung cấp và đại lý.
- Website có traffic giới thiệu thực tế.
- Trang tài nguyên hoặc nghiên cứu có liên kết đến nội dung quan trọng.

Dùng inventory backlink để nối URL nguồn với URL đích mới. Không gửi yêu cầu hàng loạt thiếu chọn lọc cho mọi domain. Cần xác định link nào có giá trị và người sở hữu quan hệ đối tác.

### Nội dung thông báo đối tác

Thông báo nên cung cấp:

- Domain mới và ngày hiệu lực.
- URL mới tương ứng nếu đối tác đang liên kết đến một trang cụ thể.
- Xác nhận nội dung hoặc thương hiệu liên quan vẫn được duy trì.
- Đầu mối liên hệ khi link không hoạt động.

Không tự ý gửi email hoặc thông báo thay người dùng nếu chưa có quyền thực hiện. Đây là công việc cần chủ sở hữu quan hệ đối tác phê duyệt.

### Duy trì redirect cho backlink cũ

Ngay cả khi một số đối tác cập nhật link, vẫn còn nhiều URL cũ trên website khác, tài liệu hoặc bookmark. Giữ redirect domain cũ để phục vụ các liên kết chưa được cập nhật.

## 10. Chuẩn bị baseline và phương án giám sát

Trước khi cutover, lưu dữ liệu nền để phân biệt biến động do migration với mùa vụ, nhu cầu, SERP hoặc tracking.

### Baseline tìm kiếm

Từ Search Console, lưu:

- Clicks và impressions.
- CTR và average position.
- Query và page.
- Branded/non-branded.
- Country, device và search type.
- Nhóm URL P1/P2/P3.
- Các URL có traffic hoặc backlink quan trọng.

### Baseline truy cập và kinh doanh

Từ Analytics và hệ thống nghiệp vụ, lưu:

- Organic sessions và users.
- Landing pages.
- Key events / conversions.
- Đơn hàng, doanh thu, lead hoặc booking.
- Conversion rate và attribution.
- Referral traffic từ domain đối tác.
- Các metric theo thị trường và thiết bị.

Ghi rõ múi giờ, bộ lọc, cửa sổ dữ liệu, định nghĩa conversion và ngày xuất. Nếu migration đồng thời đổi tag hoặc consent, tạo một mốc riêng cho thay đổi tracking.

### Baseline kỹ thuật

Lưu:

- Tổng số URL theo template.
- HTTP status và redirect chain.
- Canonical và robots.
- Indexability mong đợi.
- Sitemap membership.
- Internal links và crawl depth.
- Crawl errors và server logs.
- Tốc độ phản hồi và Core Web Vitals nếu có.
- Hreflang và structured data.

Giữ danh sách URL cụ thể, không chỉ số tổng. Sau migration, cần xác định URL nào bị thiếu, redirect sai hoặc mất index.

## 11. Kịch bản cutover tên miền

Cutover là thời điểm chuyển người dùng và crawler sang domain mới. Cần có checklist rõ, người chịu trách nhiệm và cách xử lý nếu một bước không đạt.

### Trước cutover

- Hoàn tất URL mapping và được chủ sở hữu phê duyệt.
- Domain mới đã được xác minh và có TLS hợp lệ.
- Website mới đã được crawl trên staging.
- Redirect rules đã được kiểm tra bằng URL mẫu và tập URL quan trọng.
- Canonical, robots, sitemap và hreflang đã sẵn sàng.
- Internal links trỏ đến domain mới.
- Tracking và conversion event đã được kiểm thử.
- DNS record và TTL được chuẩn bị.
- Search Console property mới đã được xác minh.
- Dashboard và alert theo dõi đã sẵn sàng.
- Có bản backup và kế hoạch rollback.

### Trong cutover

1. Chuyển DNS hoặc routing theo kế hoạch.
2. Xác nhận domain mới phân giải và TLS hoạt động.
3. Kiểm tra homepage, URL P1 và các luồng nghiệp vụ.
4. Phát hành redirect từ domain cũ.
5. Kiểm tra redirect theo mapping, gồm query parameters cần giữ.
6. Crawl nhanh domain mới và một tập URL cũ.
7. Kiểm tra robots, canonical, sitemap và tracking.
8. Xác nhận không có staging noindex hoặc robots block bị phát hành nhầm.
9. Ghi thời điểm hoàn tất và người xác nhận từng bước.

### Sau cutover ngay lập tức

- Kiểm tra từ nhiều mạng hoặc resolver nếu DNS đang propagation.
- Kiểm tra mã HTTP và đích redirect.
- Kiểm tra form, đăng nhập, checkout và thanh toán.
- Xác nhận Analytics nhận event và hostname đúng.
- Kiểm tra Search Console không có lỗi xác minh hoặc sitemap.
- Theo dõi log bot và lỗi máy chủ.
- Ghi lại mọi hotfix và thay đổi phát sinh.

Không đánh giá migration thành công chỉ vì homepage domain mới mở được. Cần kiểm tra các nhóm URL và hành trình quan trọng.

## 12. Theo dõi Search Console sau khi thông báo

Sau khi gửi Change of Address nếu phù hợp, tiếp tục quản lý cả property cũ và mới.

### Việc cần theo dõi

- Trạng thái yêu cầu Change of Address.
- Xác minh quyền sở hữu hai site.
- Sitemaps của domain mới.
- Page indexing và trạng thái URL quan trọng.
- URL Inspection cho mẫu URL P1.
- Crawl stats và lỗi crawl nếu có báo cáo.
- Performance report của domain cũ và domain mới.
- Manual actions và security issues.

Đừng xóa property cũ ngay sau khi chuyển. Property cũ giúp theo dõi URL nguồn, redirect và dữ liệu còn lại trong giai đoạn chuyển đổi. Tiếp tục xác minh và duy trì quyền truy cập.

### Theo dõi cả hai phía

Domain cũ có thể tiếp tục nhận impressions hoặc clicks trong một khoảng thời gian khi kết quả tìm kiếm chưa cập nhật hết. Domain mới có thể tăng dần khi Google crawl và xử lý URL mới.

Cần đối chiếu:

- URL cũ có redirect đúng không?
- URL mới có được crawl và index không?
- Google-selected canonical có trỏ đến domain mới khi phù hợp không?
- Sitemap mới có được xử lý không?
- Clicks và impressions chuyển dịch giữa hai property ra sao?
- Có URL quan trọng nào biến mất khỏi cả hai phía không?

Không cộng đơn giản clicks của hai property mà không xử lý trùng lặp, bộ lọc và giai đoạn chuyển đổi. Ghi riêng dữ liệu theo property và theo cohort URL.

## 13. Theo dõi hiệu suất và phát hiện sự cố

Một số biến động sau migration là bình thường trong quá trình crawl và xử lý lại. Tuy nhiên, cần phát hiện nhanh các lỗi có thể khắc phục.

### Các tín hiệu cảnh báo

| Tín hiệu | Vấn đề có thể có | Kiểm tra |
|---|---|---|
| URL cũ trả 404 thay vì redirect | Thiếu rule hoặc mapping | Redirect list, server/CDN |
| URL mới trả 5xx | Lỗi hạ tầng hoặc ứng dụng | Log, uptime, CDN và server |
| Canonical domain mới vẫn trỏ domain cũ | Template hoặc cấu hình cũ | HTML/DOM và CMS |
| Domain mới có noindex hoặc bị robots chặn | Cấu hình staging còn sót | Robots, meta và response headers |
| Sitemap mới chứa URL cũ | Sitemap chưa cập nhật | CMS và sitemap generator |
| Internal links vẫn trỏ domain cũ | Nội dung hoặc template chưa thay | Crawl internal links |
| Google chọn canonical cũ | Tín hiệu chuyển đổi chưa nhất quán hoặc chưa xử lý | Redirect, canonical, internal links, sitemap |
| Clicks giảm ở nhóm P1 | Mất index, redirect sai hoặc biến động SERP | Query/page segmentation và URL Inspection |
| Sessions giảm nhưng clicks ổn định | Tracking hoặc landing page lỗi | GA4, GTM, consent, redirect |
| Conversions giảm nhưng sessions ổn định | Form, checkout hoặc trải nghiệm lỗi | Event, backend và funnel |

### So sánh theo cohort URL

Nhóm URL theo page type hoặc Content ID để đối chiếu trước/sau. Không chỉ so sánh tổng domain vì traffic có thể chuyển dịch giữa các nhóm và thị trường.

Theo dõi riêng:

- P1, P2 và P3.
- Danh mục, sản phẩm, bài viết và dịch vụ.
- Branded và non-branded.
- Quốc gia, ngôn ngữ và thiết bị.
- URL giữ nguyên path và URL đổi path.
- URL có backlink và URL không có backlink.

### Phân biệt biến động bình thường với lỗi

Một số URL có thể mất index tạm thời trong quá trình chuyển đổi, nhưng lỗi noindex, redirect sai, canonical sai hoặc 5xx cần được xử lý ngay khi xác nhận. Không chờ toàn bộ traffic giảm mới điều tra.

Nếu clicks giảm đồng thời impressions giảm ở nhiều thị trường, kiểm tra nhu cầu và biến động SERP. Nếu chỉ URL nhận redirect sai giảm, ưu tiên sửa mapping. Nếu clicks ổn định nhưng sessions giảm, kiểm tra tracking và luồng truy cập.

## 14. Xử lý khi migration không diễn ra như kế hoạch

Kế hoạch cần có tiêu chí escalation và rollback. Không nên rollback chỉ vì traffic dao động ngắn hạn; cần phân biệt lỗi có thể sửa tại chỗ với thay đổi nền tảng không thể vận hành.

### Các tình huống cần xử lý ưu tiên

**Domain mới không truy cập được:** kiểm tra DNS, TLS, routing, WAF và hosting. Giữ domain cũ hoạt động nếu có thể.

**Redirect sai diện rộng:** tạm dừng rule lỗi, sửa mapping và kiểm tra URL P1 trước khi triển khai lại.

**Robots/noindex chặn domain mới:** sửa cấu hình ngay, xác minh bằng crawl và response headers.

**Canonical trỏ về domain cũ:** sửa template hoặc cấu hình CMS, crawl lại các nhóm URL.

**Sitemap không đúng:** phát hành sitemap chuẩn và kiểm tra lại trong Search Console.

**Tracking mất dữ liệu:** khôi phục tag và event, đối soát với backend để tránh báo cáo conversion sai.

**Checkout hoặc form lỗi:** ưu tiên khôi phục chức năng kinh doanh, kiểm tra callback và domain allowlist.

### Khi nào cân nhắc rollback?

Có thể cân nhắc rollback hoặc chuyển tạm routing về phiên bản ổn định khi:

- Domain mới không thể phục vụ phần lớn người dùng.
- URL P1 trả lỗi diện rộng và không có hotfix an toàn.
- Redirect gây vòng lặp hoặc đưa người dùng đến nội dung sai trên diện rộng.
- Robots/noindex chặn toàn bộ website mới và không thể sửa nhanh.
- Thanh toán, đăng nhập hoặc chức năng kinh doanh cốt lõi bị hỏng.
- Có rủi ro bảo mật hoặc mất dữ liệu nghiêm trọng.

Rollback DNS không phải lúc nào cũng tức thời do cache và propagation. Nếu có thể, hotfix redirect hoặc cấu hình ở server/CDN thường kiểm soát được hơn. Kế hoạch rollback phải được thử và hiểu trước cutover.

Không quay domain mới về cũ một cách tùy tiện khi Google đã bắt đầu xử lý migration. Mọi quyết định đảo chiều cần đánh giá URL, redirect, canonical, Search Console và khả năng vận hành.

## 15. Duy trì domain cũ và xử lý giai đoạn chuyển tiếp

Domain cũ vẫn có vai trò sau khi migration:

- Nhận request từ backlink và bookmark.
- Chuyển người dùng đến URL mới.
- Giúp bot phát hiện mối quan hệ giữa URL cũ và mới.
- Nhận email hoặc dịch vụ còn phụ thuộc domain cũ nếu chưa chuyển.
- Hỗ trợ xử lý các tài liệu và chiến dịch chưa được cập nhật.

### Thời gian duy trì redirect

Giữ redirect càng lâu càng tốt. Mốc tối thiểu thường được khuyến nghị là ít nhất một năm sau khi chuyển, nhưng không nên coi một năm là ngày tự động tắt. Nếu domain cũ vẫn nhận request, có backlink hoặc được sử dụng trong tài liệu, tiếp tục duy trì redirect.

### Kiểm soát bảo mật domain cũ

- Gia hạn domain.
- Giữ tài khoản registrar an toàn.
- Kiểm soát DNS và chứng chỉ TLS.
- Không để người không có thẩm quyền thay redirect.
- Giám sát thay đổi DNS và trạng thái domain.
- Xác định rõ domain cũ còn dùng cho email hay dịch vụ nào.

Domain cũ hết hạn có thể bị bên khác đăng ký, tạo nguy cơ giả mạo, chiếm traffic hoặc nhận thông tin người dùng gửi đến địa chỉ cũ.

## 16. Ví dụ: đổi domain khi tái định vị thương hiệu

Một doanh nghiệp chuyển từ oldbrand.com sang newbrand.com để thống nhất thương hiệu trên nhiều thị trường. Cấu trúc URL phần lớn giữ nguyên, nhưng một số trang sản phẩm và bài viết được cập nhật.

### Chuẩn bị

- Kiểm kê URL, traffic, conversions và backlinks.
- Xác định các host cũ: domain gốc, www và subdomain blog.
- Xác minh quyền sở hữu domain mới.
- Cài TLS, DNS và website mới.
- Lập mapping từng URL cũ sang URL mới.
- Cập nhật canonical, internal links, hreflang và sitemap.
- Kiểm tra GA4, GTM, Google Ads và Merchant Center.
- Chuẩn bị redirect 301/308 theo từng URL.

### Cutover

- Chuyển DNS theo lịch.
- Xác nhận domain mới hoạt động.
- Phát hành redirect từ các host cũ.
- Kiểm tra URL P1, product, category và article.
- Crawl domain mới và kiểm tra đích redirect.
- Gửi Change of Address trong Search Console vì đây là thay đổi domain thuộc trường hợp công cụ hỗ trợ.
- Gửi sitemap mới và theo dõi hai property.

### Theo dõi

Trong giai đoạn đầu, clicks trên domain cũ có thể còn xuất hiện trong báo cáo. Đội SEO theo dõi URL cũ và URL mới theo cùng nhóm Content ID, đồng thời kiểm tra canonical, index, redirect và conversions.

Nếu một nhóm URL mới chưa index, kiểm tra khả năng crawl, nội dung, canonical và sitemap. Nếu sessions giảm trong khi clicks không đổi, kiểm tra tracking hoặc luồng chuyển hướng. Không quy toàn bộ biến động cho việc đổi tên miền nếu còn chiến dịch marketing hoặc thay đổi nội dung diễn ra cùng lúc.

## 17. Checklist quản lý thay đổi tên miền

### Trước khi chuyển

| Hạng mục | Điều kiện xác nhận |
|---|---|
| Phạm vi | Đã phân biệt đổi domain, host, protocol và path |
| Domain mới | Đã đăng ký, xác minh quyền quản trị và gia hạn |
| Domain cũ | Có kế hoạch duy trì quyền kiểm soát và redirect |
| DNS / TLS | Bản ghi và chứng chỉ đã sẵn sàng |
| URL mapping | Mọi URL quan trọng có đích hoặc quyết định rõ |
| Nội dung | Trang mới giữ nội dung, metadata và media cần thiết |
| Canonical | Trang mới khai báo URL chuẩn trên domain mới |
| Robots | Domain mới không bị chặn hoặc noindex ngoài ý muốn |
| Sitemap | Sitemap mới chứa URL chuẩn |
| Internal links | Liên kết nội bộ trỏ đến domain mới |
| Hreflang | Phiên bản ngôn ngữ tham chiếu đúng |
| Redirect | Redirect vĩnh viễn hoạt động, không chain/loop |
| Search Console | Hai site được xác minh và đủ điều kiện dùng công cụ khi phù hợp |
| Analytics | Tracking, attribution và conversion được kiểm tra |
| Hệ thống ngoài | Ads, Merchant Center, Business Profile, email, OAuth và đối tác được rà soát |
| Baseline | Dữ liệu SEO, kinh doanh và kỹ thuật đã lưu |
| Rollback | Điều kiện, người quyết định và phương án đã được chuẩn bị |

### Trong và sau cutover

| Hạng mục | Điều kiện xác nhận |
|---|---|
| DNS | Domain mới phân giải đúng |
| TLS | HTTPS hợp lệ trên các host |
| Website | Homepage và URL quan trọng trả nội dung đúng |
| Redirect | URL cũ chuyển đến trang tương ứng |
| HTTP | Không có 4xx/5xx diện rộng ngoài dự kiến |
| Canonical | Không còn tham chiếu nhầm domain cũ |
| Robots | Không có chỉ thị chặn index ngoài ý muốn |
| Sitemap | Sitemap mới truy cập và được gửi |
| Search Console | Change of Address được gửi nếu phù hợp |
| Crawl | Crawl mẫu và danh sách URL quan trọng đạt |
| Tracking | Sessions và conversion event được ghi nhận |
| Kinh doanh | Form, checkout, đăng nhập và thanh toán hoạt động |
| Monitoring | Có dashboard, cảnh báo và người trực |
| Domain cũ | Redirect tiếp tục hoạt động và domain được gia hạn |
| Báo cáo | Mốc cutover, sự cố, hotfix và kết quả được lưu |

## 18. Nguyên tắc duy trì migration tên miền an toàn

Thay đổi tên miền cần được quản lý như một dự án chuyển đổi có kiểm soát. Domain mới phải sẵn sàng trước cutover; URL cũ phải được mapping đến trang mới tương đương; redirect phải hoạt động ở cấp HTTP; canonical, sitemap, internal links và hreflang phải thống nhất; các hệ thống đo lường, quảng cáo và nghiệp vụ cần được cập nhật.

Change of Address trong Search Console hữu ích khi chuyển domain hoặc subdomain thuộc phạm vi công cụ hỗ trợ. Hãy xác minh cả hai site, hoàn tất redirect và gửi thông báo theo hướng dẫn hiện hành. Với thay đổi protocol hoặc path trong cùng domain, xử lý bằng cấu hình và redirect tương ứng thay vì dùng công cụ sai mục đích.

Sau chuyển đổi, tiếp tục duy trì domain cũ, theo dõi cả Search Console cũ và mới, kiểm tra URL P1, crawl, index, canonical, clicks, sessions và conversions. Một migration chỉ được xem là ổn định khi người dùng đến được trang đúng, công cụ tìm kiếm hiểu được URL mới và các chức năng kinh doanh vẫn hoạt động. Không có công cụ thông báo nào thay thế được việc chuẩn bị dữ liệu, triển khai redirect chính xác và theo dõi có hệ thống.
