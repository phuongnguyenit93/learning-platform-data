# Lập checklist phát hành, phân công trách nhiệm và điều kiện hoàn tác

Một lần di chuyển website có thể thay đổi domain, cấu trúc URL, CMS, hosting, template, dữ liệu, điều hướng và cách công cụ tìm kiếm truy cập nội dung. Ngay cả khi giao diện mới hoạt động tốt, một lỗi nhỏ trong redirect, canonical, robots.txt, sitemap hoặc dữ liệu phân tích vẫn có thể làm mất khả năng khám phá trang, khiến người dùng đi vào URL lỗi hoặc làm doanh nghiệp không đo được kết quả sau phát hành. Vì vậy, migration cần được quản lý như một đợt phát hành có rủi ro, có người chịu trách nhiệm, tiêu chí go/no-go và kế hoạch khôi phục.

Checklist phát hành không chỉ là danh sách kỹ thuật. Nó phải bao gồm dữ liệu và nội dung, mapping URL, SEO, hiệu suất, bảo mật, analytics, vận hành, truyền thông, quyền truy cập và quy trình xử lý sự cố. Mỗi hạng mục cần owner, người kiểm tra, bằng chứng hoàn thành và điều kiện chấp nhận. Kế hoạch hoàn tác phải được thiết kế trước khi cutover, xác định rõ điều kiện kích hoạt, người có quyền quyết định, cách khôi phục, dữ liệu nào có thể mất và cách xác minh hệ thống sau khi quay lại.

Bài học này hướng dẫn lập runbook migration từ giai đoạn chuẩn bị đến phát hành và giám sát sau launch; xây dựng ma trận trách nhiệm; tổ chức freeze, cutover và go/no-go; xác định trigger rollback; phân biệt rollback với forward-fix; xử lý rủi ro dữ liệu và đơn hàng; và lưu bằng chứng để đánh giá kết quả. Mục tiêu là giúp nhóm phát hành có kiểm soát, phát hiện lỗi sớm, giảm thời gian gián đoạn và bảo vệ tín hiệu tìm kiếm cũng như hoạt động kinh doanh.

## 1. Xác định loại migration và phạm vi

Trước khi lập checklist, hãy xác định chính xác những gì sẽ thay đổi. Hai dự án cùng được gọi là “redesign” có thể có mức rủi ro SEO và vận hành rất khác nhau.

### Các loại migration thường gặp

| Loại | Thay đổi chính | Rủi ro cần chú ý |
|---|---|---|
| Domain migration | Đổi domain hoặc hostname | Redirect, tín hiệu URL, Search Console, backlink |
| Protocol/host migration | HTTP sang HTTPS, www sang non-www | Canonical, redirect, mixed content, certificate |
| URL structure migration | Đổi path, slug, taxonomy | Mapping URL, 404, redirect chain, internal links |
| CMS/platform migration | Chuyển hệ quản trị hoặc nền tảng | Nội dung, metadata, rendering, dữ liệu, URL |
| Hosting/infrastructure migration | Đổi máy chủ, CDN hoặc cloud | DNS, TLS, cache, latency, firewall, availability |
| Redesign/template migration | Đổi giao diện và component | Nội dung, heading, link, mobile, performance |
| International migration | Đổi cấu trúc quốc gia/ngôn ngữ | hreflang, canonical, routing và thị trường |
| Consolidation | Gộp website, subdomain hoặc nội dung | Mapping, hợp nhất intent, redirect và quyền sở hữu |

### Ghi rõ phạm vi

- Domain, subdomain, protocol và hostname nào thay đổi?
- Những thư mục hoặc loại URL nào được di chuyển?
- Có thay đổi slug, taxonomy hoặc phân trang không?
- CMS, database, hosting, CDN hoặc DNS nào thay đổi?
- Nội dung, hình ảnh, video, file tải xuống có được chuyển không?
- Thị trường, ngôn ngữ và currency nào bị ảnh hưởng?
- Các chức năng giao dịch, tài khoản, form và API nào liên quan?
- Có chuyển analytics, tag manager, consent hoặc CRM không?

### Lập danh sách ngoài phạm vi

Ghi rõ thành phần không thay đổi để nhóm tránh sửa nhầm. Nếu một thành phần ngoài phạm vi vẫn phụ thuộc vào hệ thống mới, ghi nhận dependency và người xác nhận.

## 2. Xác định mục tiêu và tiêu chí thành công

Migration thường có nhiều mục tiêu cùng lúc. Hãy phân biệt mục tiêu bắt buộc với mục tiêu cải thiện dài hạn.

### Mục tiêu phát hành

- Người dùng truy cập được website và hoàn thành tác vụ chính.
- Nội dung và dữ liệu được chuyển đầy đủ, chính xác.
- URL cũ được chuyển đến đích phù hợp.
- URL mới có status, canonical, robots và sitemap đúng.
- Analytics, conversion tracking và tích hợp nghiệp vụ hoạt động.
- Website đạt yêu cầu bảo mật, hiệu suất và khả năng vận hành.
- Search Console và các công cụ giám sát có thể theo dõi website mới.

### Mục tiêu SEO sau migration

- Các URL canonical quan trọng có thể được khám phá và crawl.
- Redirect bảo toàn đường dẫn đến nội dung tương đương.
- Internal links trỏ trực tiếp đến URL mới.
- Sitemap chỉ chứa URL canonical cần thiết.
- Nội dung, metadata và structured data quan trọng được giữ hoặc cải thiện có chủ đích.
- Hiệu suất tìm kiếm được theo dõi theo cohort URL cũ/mới.

### Định nghĩa thành công bằng tiêu chí kiểm tra

Không đặt tiêu chí “traffic không được giảm dù chỉ một ngày” vì dữ liệu có độ trễ và nhu cầu thay đổi. Hãy đặt tiêu chí kỹ thuật ngay tại launch, tiêu chí vận hành trong các giờ/ngày đầu và tiêu chí tìm kiếm trong khoảng theo dõi dài hơn.

## 3. Thiết lập nhóm dự án và quyền quyết định

Migration cần một người điều phối xuyên suốt. Mỗi workstream có owner riêng nhưng quyết định go/no-go và rollback phải có người được chỉ định.

### Vai trò thường gặp

| Vai trò | Trách nhiệm |
|---|---|
| Migration lead / Project manager | Điều phối kế hoạch, phụ thuộc, timeline và quyết định họp |
| SEO lead | URL mapping, redirect, canonical, robots, sitemap và giám sát tìm kiếm |
| Technical lead | Kiến trúc, code, release, routing và rollback kỹ thuật |
| Developer | Triển khai ứng dụng, template, API và sửa lỗi |
| DevOps/SRE | DNS, hosting, CDN, TLS, monitoring, backup và cutover |
| Data/DB owner | Backup, migration dữ liệu, đồng bộ và tính toàn vẹn |
| Content lead | Kiểm kê, chuyển, review và xác nhận nội dung |
| UX/UI lead | Luồng người dùng, giao diện, accessibility và usability |
| QA lead | Test plan, regression, evidence và sign-off |
| Analytics lead | Tagging, events, attribution, dashboard và baseline |
| Product/Operations | Xác nhận giá, tồn kho, đơn hàng, dịch vụ và quy trình |
| Security/Legal | Quyền truy cập, dữ liệu, certificate, privacy và tuân thủ |
| Business owner | Chấp thuận rủi ro và quyết định kinh doanh cuối cùng |

### Chỉ định người có quyền quyết định

Trước ngày launch, ghi rõ:

- Ai có quyền tuyên bố go/no-go?
- Ai có quyền kích hoạt rollback?
- Ai có quyền dừng rollout hoặc tắt tính năng?
- Ai liên hệ nhà cung cấp và đội hỗ trợ?
- Ai cập nhật trạng thái cho các bên liên quan?
- Ai chấp thuận mất dữ liệu hoặc thời gian gián đoạn nếu có?

Không để quyền quyết định mơ hồ đến khi incident xảy ra. Trong thời gian cutover, mỗi vai trò cần một người chính và người dự phòng.

## 4. Dùng RACI để phân công trách nhiệm

RACI giúp làm rõ người thực hiện và người chịu trách nhiệm cuối cùng.

- **R – Responsible:** trực tiếp thực hiện.
- **A – Accountable:** chịu trách nhiệm cuối cùng và phê duyệt.
- **C – Consulted:** tham vấn trước quyết định.
- **I – Informed:** được cập nhật.

Mỗi hạng mục nên có một A duy nhất. Có thể có nhiều R/C/I tùy quy mô.

### Ví dụ RACI

| Hạng mục | Migration lead | SEO | Dev/DevOps | QA | Analytics | Business |
|---|---|---|---|---|---|---|
| URL mapping | A | R | C | C | I | I |
| Redirect rules | I | A/R | R | C | I | I |
| Database migration | I | I | A/R | C | I | C |
| Content validation | I | A | C | R | I | C |
| Analytics validation | I | C | C | R | A/R | I |
| Go/no-go | R | C | C | C | C | A |
| Rollback kỹ thuật | A | C | R | C | I | I |
| SEO monitoring | I | A/R | C | C | R | I |

Đây là ví dụ. Điều chỉnh theo cơ cấu thực tế và hợp đồng vendor; không sao chép bảng mà không xác nhận quyền quyết định.

## 5. Tạo master checklist và workstream

Không nên để toàn bộ migration trong một danh sách dài không có nhóm. Chia checklist thành các workstream có đầu ra rõ.

### Workstream đề xuất

1. Scope, governance và timeline.
2. URL inventory và mapping.
3. Nội dung và tài nguyên.
4. SEO technical.
5. Hạ tầng, DNS, CDN và bảo mật.
6. Dữ liệu và tích hợp nghiệp vụ.
7. UX, accessibility và performance.
8. Analytics và monitoring.
9. QA, regression và UAT.
10. Launch, cutover và rollback.
11. Post-launch validation.

### Trường dữ liệu cho checklist

| Trường | Nội dung |
|---|---|
| Item ID | Mã hạng mục |
| Workstream | Nhóm công việc |
| Task | Mô tả cụ thể |
| Scope | URL, template, hệ thống hoặc thị trường |
| Owner | Người thực hiện |
| Reviewer/Approver | Người kiểm tra hoặc duyệt |
| Due date | Hạn hoàn thành |
| Dependency | Điều kiện phụ thuộc |
| Status | Not started, in progress, blocked, done |
| Evidence | Link, ảnh, log hoặc test result |
| Risk | Rủi ro nếu chưa hoàn thành |
| Sign-off | Người xác nhận và thời điểm |

Không đánh dấu Done chỉ vì task đã được giao hoặc code đã merge. Cần bằng chứng và người có trách nhiệm xác nhận.

## 6. Lập timeline và các mốc kiểm soát

Timeline phải bao gồm thời gian chuẩn bị, freeze, cutover, kiểm tra và theo dõi sau launch.

### Các mốc quan trọng

- Scope approved.
- URL inventory frozen.
- Redirect mapping approved.
- Content/data migration rehearsal complete.
- Staging QA complete.
- Backup and restore test complete.
- Launch readiness review.
- Content/change freeze.
- Final data sync.
- DNS/CDN cutover.
- Smoke test complete.
- Go/no-go checkpoint.
- Rollback decision deadline nếu có.
- Post-launch review.

### Dùng deadline có khoảng đệm

Không đặt cutover sát giờ làm việc kết thúc nếu không có người trực và vendor hỗ trợ. Chừa thời gian cho DNS propagation, cache invalidation, kiểm tra thanh toán, sửa lỗi và quyết định rollback.

### Đồng bộ timezone

Ghi rõ timezone cho mọi mốc, nhất là khi đội dự án ở nhiều quốc gia. Tránh các cụm “sáng thứ Sáu” hoặc “cuối ngày” mà không có giờ cụ thể.

## 7. Xây dựng URL inventory trước migration

URL inventory là nguồn đầu vào quan trọng cho mapping, redirect và xác minh sau launch.

### Nguồn thu thập

- Crawl toàn website cũ.
- XML sitemaps.
- Google Search Console Performance và Page indexing.
- Analytics landing pages.
- Server logs.
- CMS/database export.
- Backlink data cho URL nhận liên kết ngoài.
- Danh sách URL trong chiến dịch, email hoặc tài liệu hỗ trợ.

### Trường nên lưu

| Trường | Mục đích |
|---|---|
| Old URL | URL hiện tại |
| Status code | Trạng thái HTTP |
| Canonical | URL đại diện hiện tại |
| Indexability | Có thể index theo cấu hình không |
| Organic clicks/impressions | Giá trị tìm kiếm |
| Organic conversions | Giá trị kinh doanh |
| Backlinks/referring domains | Tín hiệu liên kết ngoài |
| Template/content type | Loại trang |
| Topic/intent | Chủ đề và nhu cầu |
| New URL | URL đích dự kiến |
| Redirect type | 301/308 hoặc quy tắc khác |
| Mapping status | Mapped, reviewed, exception |

### Không chỉ lấy URL từ crawler

Crawler có thể bỏ sót orphan URLs, URL chỉ được biết qua sitemap, backlink hoặc lịch sử analytics. Kết hợp nhiều nguồn và ghi rõ giới hạn inventory.

## 8. Lập và duyệt URL mapping

URL mapping xác định mỗi URL cũ sẽ được xử lý như thế nào sau migration.

### Các trường hợp

- URL cũ có trang tương đương mới: redirect đến URL tương ứng.
- Nhiều URL cũ được hợp nhất thành một trang mới: redirect nếu trang mới đáp ứng cùng nhu cầu.
- Nội dung không còn và không có thay thế phù hợp: trả 404/410 theo chủ đích.
- URL tạm thời thay đổi: dùng cơ chế tạm thời phù hợp nếu bản chất thực sự là tạm thời.
- URL tham số hoặc trang lọc: xử lý theo chiến lược crawl/index và chức năng người dùng.

### Nguyên tắc mapping

- Ưu tiên quan hệ tương đương về nội dung và ý định.
- Không redirect tất cả URL cũ về trang chủ.
- Không tạo redirect chain nếu có thể trỏ trực tiếp đến URL cuối.
- Không để URL quan trọng mất mapping.
- Kiểm tra cả chữ hoa/thường, dấu, encoding và trailing slash.
- Ghi ngoại lệ và lý do.

### Review mapping

SEO xác nhận relevance; developer xác nhận khả năng triển khai; content/product xác nhận đích đến có nội dung phù hợp; QA kiểm tra mẫu và toàn bộ rule có thể tự động hóa.

## 9. Chuẩn bị redirect rules

Redirect vĩnh viễn thường dùng khi URL được chuyển lâu dài. Tùy hạ tầng, có thể dùng 301 hoặc 308; điều quan trọng là quy tắc nhất quán và đích đến đúng.

### Checklist redirect

- [ ] Mỗi URL cũ quan trọng có mapping.
- [ ] Redirect đến URL mới tương đương.
- [ ] Không có loop.
- [ ] Không có chain nhiều bước không cần thiết.
- [ ] Đích cuối trả 200.
- [ ] Query parameters cần thiết được xử lý.
- [ ] HTTP/HTTPS và host chuẩn nhất quán.
- [ ] Redirect hoạt động ở edge/CDN và origin theo thiết kế.
- [ ] URL cũ không bị redirect hàng loạt về trang chủ.
- [ ] Có test cho URL có dấu, encoding và ký tự đặc biệt.

### Kiểm tra redirect chain

Ví dụ không tốt:

~~~text
/old-page/ -> /category/ -> /new-page/
~~~

Tốt hơn nếu mapping cho phép:

~~~text
/old-page/ -> /new-page/
~~~

### Giữ redirect đủ lâu

Không xóa redirect ngay sau khi launch. Người dùng, website bên ngoài, bookmark và crawler có thể tiếp tục truy cập URL cũ trong thời gian dài. Thời gian duy trì cần dựa trên traffic, backlink, yêu cầu nghiệp vụ và chính sách vận hành.

## 10. Bảo toàn nội dung và metadata

Migration không nên vô tình làm mất các thành phần quan trọng của trang.

### Nội dung cần kiểm kê

- Title và meta description.
- H1, headings và nội dung chính.
- Hình ảnh, alt text và caption.
- Video, transcript và thumbnail.
- Tài liệu tải xuống.
- Breadcrumb và internal links.
- Tác giả, ngày xuất bản/cập nhật và nguồn.
- Structured data.
- Ngôn ngữ và thông tin địa phương.
- CTA, giá, tồn kho và điều kiện dịch vụ.

### Kiểm tra chuyển đổi nội dung

- Nội dung cũ có được chuyển đầy đủ không?
- Encoding tiếng Việt và ký tự đặc biệt có đúng không?
- HTML có bị lồng sai hoặc mất cấu trúc không?
- Ảnh có URL mới và kích thước phù hợp không?
- Link nội bộ có trỏ đến URL mới không?
- Nội dung mobile có đầy đủ như desktop không?
- Các trường dynamic có render đúng dữ liệu không?

### Không giữ nội dung lỗi thời chỉ để bảo toàn

Nếu nội dung cũ sai hoặc không còn phù hợp, hãy cập nhật có chủ đích và lưu change log. Phân biệt nội dung bị mất do lỗi migration với nội dung được thay đổi theo chiến lược biên tập.

## 11. Kiểm tra canonical, robots và meta directives

Đây là nhóm lỗi có thể ảnh hưởng nhiều URL cùng lúc.

### Canonical

- Canonical trên URL mới trỏ đến URL đại diện mới.
- Không còn canonical về domain hoặc URL cũ ngoài chủ đích.
- Canonical không trỏ đến redirect, 404 hoặc URL noindex.
- Sitemap và internal links ưu tiên canonical.
- Canonical HTML và HTTP header không mâu thuẫn.

### Robots

- Production không bị Disallow toàn site ngoài chủ đích.
- Trang quan trọng không có noindex ngoài ý muốn.
- CSS/JavaScript cần thiết cho render có thể truy cập.
- X-Robots-Tag được kiểm tra trên HTML và file tài nguyên khi cần.
- Staging được bảo vệ bằng xác thực hoặc cấu hình phù hợp; không dựa vào robots.txt như biện pháp bảo mật.

### Kiểm tra sau cutover

Test cả URL trang chủ, danh mục, sản phẩm, bài viết, phân trang, trang địa phương và các template đặc biệt. Không chỉ mở một URL để xác nhận toàn site.

## 12. Chuẩn bị XML sitemap mới

Sitemap mới cần phản ánh URL canonical mà website muốn công cụ tìm kiếm khám phá.

### Checklist

- [ ] Sitemap dùng domain/protocol mới.
- [ ] Chỉ chứa URL canonical cần thiết.
- [ ] URL trả 200.
- [ ] Không chứa URL redirect, noindex hoặc lỗi.
- [ ] lastmod phản ánh thay đổi nội dung thực chất.
- [ ] Sitemap index và phân nhóm hoạt động.
- [ ] robots.txt trỏ đến sitemap mới nếu phù hợp.
- [ ] Sitemap cũ được xử lý theo kế hoạch, không tạo tín hiệu mâu thuẫn.
- [ ] Search Console property mới đã được chuẩn bị.

Sitemap hỗ trợ khám phá URL nhưng không bảo đảm crawl hoặc index. Đừng dùng số URL trong sitemap như bằng chứng mọi trang đã được lập chỉ mục.

## 13. Kiểm tra hreflang và cấu trúc quốc tế

Nếu migration có nhiều ngôn ngữ hoặc thị trường, cần kiểm tra quan hệ giữa các phiên bản.

### Checklist hreflang

- Mỗi phiên bản có URL riêng và nội dung đúng ngôn ngữ/thị trường.
- Mã ngôn ngữ/quốc gia đúng định dạng.
- Các URL có quan hệ reciprocal phù hợp.
- URL khai báo có thể truy cập và canonical đúng.
- Không trỏ hreflang đến URL redirect hoặc lỗi.
- x-default được dùng khi có trang mặc định phù hợp.
- Redirect theo IP/ngôn ngữ không ngăn người dùng và crawler truy cập phiên bản khác.

### Tránh gộp ngôn ngữ không tương đương

Không redirect tất cả trang quốc gia về một trang tiếng Anh nếu có nội dung địa phương tương đương. Kiểm tra currency, giá, chính sách, địa chỉ và phạm vi phục vụ sau migration.

## 14. Kiểm tra structured data và rich results

Structured data cần phản ánh đúng nội dung hiển thị trên URL mới.

### Kiểm tra

- Loại schema phù hợp với trang.
- URL, hình ảnh và định danh được cập nhật.
- Giá, tồn kho, đánh giá và thông tin tổ chức chính xác.
- Không còn domain hoặc URL cũ trong thuộc tính liên quan.
- Markup không mâu thuẫn với nội dung hiển thị.
- Không thêm dữ liệu không có thật.

Dùng Rich Results Test và các báo cáo Search Console phù hợp để kiểm tra. Markup hợp lệ không bảo đảm rich result sẽ xuất hiện.

## 15. Kiểm tra internal links và điều hướng

Sau migration, internal links nên trỏ trực tiếp đến URL mới để giảm redirect và giúp crawler khám phá.

### Checklist

- [ ] Menu và footer trỏ đến URL mới.
- [ ] Breadcrumb dùng URL canonical mới.
- [ ] Link trong nội dung đã được cập nhật.
- [ ] Related content và product recommendations hoạt động.
- [ ] Pagination và filter có URL/behavior đúng.
- [ ] Không có link đến staging hoặc domain cũ.
- [ ] Không có orphan pages quan trọng.
- [ ] Anchor text mô tả đúng trang đích.

### Kiểm tra bằng crawler

Xuất danh sách inlinks, outlinks, redirect và broken links. Đối chiếu với inventory để phát hiện URL quan trọng không còn đường dẫn nội bộ.

## 16. Kiểm tra hình ảnh, video và tài nguyên

Tài nguyên bị mất có thể làm trang hiển thị sai, giảm trải nghiệm và ảnh hưởng các loại tìm kiếm hình ảnh/video.

### Hình ảnh

- URL ảnh trả về 200.
- Kích thước và định dạng phù hợp.
- Alt text được giữ hoặc cập nhật đúng.
- Ảnh quan trọng không bị chặn crawl ngoài ý muốn.
- CDN và cache trả nội dung đúng.
- Open Graph/social preview dùng URL mới nếu cần.

### Video

- Video, thumbnail và transcript còn truy cập.
- Structured data và video sitemap cập nhật.
- Embed và player hoạt động.
- URL nguồn không trỏ sang môi trường cũ.

### File và tài liệu

- PDF, file tải xuống và tài nguyên hỗ trợ được chuyển.
- Link cũ có mapping hoặc xử lý 404/410 phù hợp.
- Quyền truy cập và nội dung nhạy cảm được bảo vệ.

## 17. Chuẩn bị hạ tầng, DNS, TLS và CDN

Một migration có thể thất bại ngay cả khi code và nội dung đã sẵn sàng nếu hạ tầng không phục vụ đúng.

### DNS

- Xác nhận record A/AAAA/CNAME và target.
- Kiểm tra TTL trước cutover theo kế hoạch.
- Xác định nhà cung cấp DNS và người có quyền thay đổi.
- Chuẩn bị giá trị cũ để khôi phục nếu cần.
- Kiểm tra DNS propagation từ nhiều vùng.

### TLS/HTTPS

- Certificate hợp lệ cho hostname mới.
- Chain certificate đầy đủ.
- Không có mixed content.
- HTTP redirect đến HTTPS đúng.
- Auto-renewal được cấu hình.

### CDN/cache/WAF

- Origin mới được khai báo.
- Cache key và purge rules đúng.
- WAF không chặn người dùng hoặc Googlebot ngoài ý muốn.
- Rate limiting không gây 429 diện rộng.
- Header, compression và content type chính xác.
- Có log và quyền truy cập để điều tra.

### Hosting và capacity

- Tải dự kiến được kiểm tra.
- Database connection và API hoạt động.
- Autoscaling/health checks có cấu hình.
- Monitoring uptime, latency và 5xx sẵn sàng.
- Nhà cung cấp có escalation contact.

## 18. Kiểm tra JavaScript, rendering và chức năng

Nếu website phụ thuộc JavaScript, phải kiểm tra cả HTML ban đầu và nội dung sau render.

### Kiểm tra

- Nội dung chính xuất hiện sau render.
- Link điều hướng có href crawlable.
- Title, meta robots và canonical nhất quán.
- API không lỗi hoặc trả dữ liệu rỗng.
- Route của SPA trả status phù hợp.
- Lazy loading không yêu cầu tương tác không cần thiết.
- Mobile và desktop nhận nội dung tương đương.
- Không có lỗi console/network nghiêm trọng.

### Chức năng người dùng

- Đăng ký/đăng nhập.
- Tìm kiếm nội bộ.
- Bộ lọc và sắp xếp.
- Form liên hệ/đăng ký.
- Giỏ hàng và checkout.
- Thanh toán.
- Tài khoản và lịch sử giao dịch.
- Email/SMS xác nhận.
- API đối tác và tích hợp CRM.

Ưu tiên các luồng tạo doanh thu hoặc dữ liệu quan trọng. Một trang chủ mở được chưa chứng minh hệ thống giao dịch hoạt động.

## 19. Kiểm tra mobile, accessibility và hiệu suất

### Mobile

- Nội dung chính không bị thiếu.
- Menu, form và bộ lọc thao tác được.
- CTA có thể chạm dễ dàng.
- Không có overlay che nội dung quan trọng.
- Font, hình ảnh và bảng hiển thị phù hợp.

### Accessibility

- Có label cho form controls.
- Điều hướng bàn phím hoạt động.
- Focus state nhìn thấy được.
- Heading và landmark hợp lý.
- Contrast và alt text phù hợp.
- Lỗi form được thông báo rõ.

### Performance

- Kiểm tra LCP, INP và CLS.
- Đo TTFB và thời gian tải tài nguyên.
- Tối ưu ảnh hero và font.
- Kiểm tra JavaScript bundle và third-party scripts.
- Đo lab trước launch và field data sau launch khi đủ dữ liệu.

Không coi một điểm Lighthouse là bằng chứng đầy đủ về trải nghiệm thực tế. Lưu baseline và kiểm tra trên thiết bị/mạng phù hợp.

## 20. Kiểm tra analytics, consent và conversion tracking

Migration thường làm thay đổi domain, tag, data layer, route hoặc consent. Nếu không kiểm tra, nhóm có thể mất dữ liệu đúng lúc cần đánh giá launch.

### Checklist analytics

- [ ] GA4 property và data stream đúng.
- [ ] Measurement ID và tag được triển khai.
- [ ] Cross-domain tracking được cấu hình nếu cần.
- [ ] Referral exclusions phù hợp.
- [ ] Channel grouping và attribution không thay đổi ngoài ý muốn.
- [ ] Consent banner và consent mode được kiểm tra.
- [ ] Page_view không bị gửi trùng hoặc thiếu.
- [ ] Event names và parameters được giữ.
- [ ] Conversion/key events được ghi nhận.
- [ ] Ecommerce events và transaction ID hoạt động.
- [ ] CRM/lead integration nhận dữ liệu.
- [ ] UTM parameters được bảo toàn qua redirect khi cần.

### Kiểm tra bằng dữ liệu thực

Thực hiện test transaction hoặc lead có kiểm soát, xác minh từ browser/network đến analytics và CRM. Không chỉ dựa vào tag đã xuất hiện trong mã nguồn.

### Bảo vệ dữ liệu và quyền riêng tư

Không đưa thông tin cá nhân hoặc dữ liệu thanh toán vào URL, query string hay analytics parameters. Kiểm tra consent, retention và quyền truy cập theo chính sách áp dụng.

## 21. Backup, restore và tính toàn vẹn dữ liệu

Rollback chỉ khả thi nếu có bản sao phù hợp và đã kiểm tra khả năng khôi phục.

### Những gì cần backup

- Database.
- File uploads và media.
- CMS content và metadata.
- Cấu hình ứng dụng.
- Redirect rules.
- DNS/CDN/WAF configuration.
- Secrets và environment configuration theo quy trình bảo mật.
- Analytics/tag configuration.
- Search-related configuration như robots và sitemap.

### Kiểm tra backup

- Có timestamp và owner.
- Có vị trí lưu và quyền truy cập.
- Có mã hóa và chính sách retention phù hợp.
- Có checksum hoặc cách xác minh tính toàn vẹn.
- Đã thử restore trên môi trường an toàn.
- Biết thời gian khôi phục dự kiến.
- Biết điểm dữ liệu có thể mất (RPO) và thời gian khôi phục (RTO).

### Dữ liệu phát sinh trong thời gian cutover

Với website có đơn hàng, lead hoặc tài khoản, dữ liệu mới có thể được ghi vào hệ thống sau khi chuyển. Rollback database cũ có thể làm mất giao dịch phát sinh. Cần thiết kế dual-write, delta sync, read-only window hoặc quy trình hòa giải dữ liệu phù hợp; không mặc định restore snapshot là an toàn.

## 22. Chuẩn bị môi trường staging và kiểm thử trước launch

Staging phải đủ giống production để phát hiện lỗi nhưng không làm lộ dữ liệu hoặc bị index ngoài ý muốn.

### Staging checklist

- Có authentication hoặc kiểm soát truy cập.
- Không chứa dữ liệu cá nhân thật ngoài phạm vi được phép.
- Không gửi email, thanh toán hoặc webhook production ngoài ý muốn.
- Robots/noindex được kiểm tra nhưng không thay thế bảo vệ truy cập.
- Cấu hình domain và asset phản ánh production.
- API, CDN và feature flags có môi trường rõ ràng.
- Search Console không nhầm staging với production.

### Test plan

- Crawl toàn bộ staging theo cấu hình gần production.
- So sánh old/new URL mapping.
- Kiểm tra template và nội dung mẫu.
- Test redirects.
- Test robots/canonical/sitemap.
- Test structured data.
- Test mobile và performance.
- Test analytics ở môi trường phù hợp.
- Test form, checkout và integrations.
- Test backup/restore và rollback.

### Regression

Kiểm tra các chức năng đang hoạt động trước migration để bảo đảm thay đổi mới không làm hỏng tính năng cũ. Lưu test cases và kết quả thay vì chỉ ghi “QA passed”.

## 23. Diễn tập migration và cutover rehearsal

Không nên lần đầu thực hiện các bước chuyển đổi trong ngày launch.

### Diễn tập

1. Dùng bản sao dữ liệu đại diện.
2. Thực hiện migration theo runbook.
3. Đo thời gian từng bước.
4. Kiểm tra dữ liệu và URL mapping.
5. Thử DNS/route switch trong môi trường kiểm soát.
6. Chạy smoke test.
7. Thử rollback.
8. Ghi lỗi, thời gian và người thực hiện.
9. Cập nhật runbook.

### Kiểm tra khả năng lặp lại

Nếu migration script chạy lần thứ hai tạo dữ liệu trùng hoặc trạng thái không nhất quán, cần sửa trước khi launch. Các bước cần idempotent hoặc có cơ chế kiểm soát để tránh chạy lặp ngoài ý muốn.

## 24. Thiết lập change freeze

Change freeze giảm rủi ro khi nhóm đang chuẩn bị snapshot, mapping và kiểm thử cuối.

### Phạm vi freeze

- Nội dung và URL.
- Code/template.
- Plugin và cấu hình.
- Redirect, robots và canonical.
- Giá, danh mục hoặc taxonomy nếu ảnh hưởng mapping.
- Analytics/tag manager.
- DNS/CDN và hạ tầng.

### Ngoại lệ

Sửa lỗi bảo mật, thông tin sai hoặc vấn đề gây hại không nên bị trì hoãn chỉ vì freeze. Mọi ngoại lệ cần owner phê duyệt, ghi change log và đánh giá lại tác động đến test.

### Khi freeze bắt đầu

Thông báo phạm vi, giờ bắt đầu/kết thúc, người duyệt ngoại lệ và cách ghi nhận thay đổi. Nếu có thay đổi sau freeze, phải xác định lại hạng mục QA bị ảnh hưởng.

## 25. Lập kế hoạch cutover

Cutover là quá trình chuyển lưu lượng hoặc quyền phục vụ từ hệ thống cũ sang hệ thống mới.

### Các bước thường gặp

1. Xác nhận go/no-go.
2. Bật change freeze.
3. Tạo backup cuối và xác minh.
4. Đồng bộ dữ liệu delta.
5. Đưa hệ thống cũ vào chế độ phù hợp nếu cần.
6. Triển khai phiên bản mới.
7. Cập nhật DNS, load balancer hoặc routing.
8. Purge cache theo kế hoạch.
9. Xác minh TLS và domain.
10. Chạy smoke tests.
11. Kiểm tra redirect, robots, canonical và sitemap.
12. Kiểm tra analytics và giao dịch.
13. Mở lưu lượng theo tỷ lệ nếu hỗ trợ canary.
14. Theo dõi và quyết định tiếp tục hoặc rollback.

### Canh giờ và người trực

Chọn thời gian có traffic phù hợp, ít giao dịch rủi ro hơn nếu nghiệp vụ cho phép, nhưng vẫn có đủ người phụ trách và vendor hỗ trợ. Không chọn giờ thấp điểm nếu không có người có quyền xử lý.

### DNS và cache

TTL thấp hơn trước cutover có thể giúp thay đổi DNS được nhận nhanh hơn, nhưng không bảo đảm mọi resolver cập nhật ngay. Chuẩn bị kiểm tra từ nhiều mạng/vùng và giữ cấu hình cũ trong khoảng cần thiết.

## 26. Checklist Go/No-Go

Go/no-go là điểm quyết định chính thức trước khi chuyển lưu lượng.

### Điều kiện bắt buộc

- Scope và timeline được phê duyệt.
- URL inventory và mapping đã review.
- Redirect rules đã test.
- Nội dung/dữ liệu quan trọng đã đối chiếu.
- Robots, canonical và sitemap production đã kiểm tra.
- DNS, TLS, CDN và origin sẵn sàng.
- Backup và restore test đạt.
- Analytics/conversion tracking được xác minh.
- Smoke test và regression đạt.
- Rollback plan có owner và đã diễn tập.
- Đội trực, liên hệ và quyền truy cập sẵn sàng.
- Không còn blocker nghiêm trọng chưa có quyết định chấp nhận rủi ro.

### Quyết định

| Quyết định | Điều kiện |
|---|---|
| GO | Tất cả gate bắt buộc đạt; rủi ro còn lại được chấp thuận |
| CONDITIONAL GO | Chỉ còn hạng mục không trọng yếu, có workaround và owner/deadline |
| NO-GO | Có blocker về dữ liệu, bảo mật, giao dịch, URL, redirect, crawl hoặc khả năng rollback |

Không biến Conditional Go thành cách bỏ qua lỗi nghiêm trọng. Mỗi ngoại lệ cần mô tả tác động, biện pháp giảm thiểu, người phê duyệt và thời hạn.

## 27. Phân biệt rollback, roll forward và mitigation

Không phải lỗi nào cũng nên hoàn tác toàn bộ migration.

### Rollback

Quay lại phiên bản hoặc cấu hình trước đó khi thay đổi mới gây lỗi nghiêm trọng và hệ thống cũ vẫn có thể phục vụ an toàn.

### Roll forward

Sửa lỗi trực tiếp trên phiên bản mới bằng hotfix hoặc cấu hình thay thế. Phù hợp khi rollback không an toàn, dữ liệu đã thay đổi hoặc lỗi có thể sửa nhanh.

### Mitigation

Giảm tác động trong khi điều tra, ví dụ tắt một feature flag, chuyển một route về hệ thống cũ hoặc đưa checkout vào chế độ bảo trì có thông báo.

### Chọn phương án

Đánh giá mức độ lỗi, khả năng khôi phục, tính tương thích dữ liệu, thời gian sửa, rủi ro mất giao dịch và tác động của việc quay lại URL cũ. Quyết định phải do người có quyền chịu trách nhiệm.

## 28. Xác định điều kiện kích hoạt rollback

Rollback trigger cần được viết trước launch, có thể quan sát và gắn với mức độ nghiêm trọng.

### Trigger kỹ thuật

- Website hoặc các trang giao dịch chính không truy cập được.
- Lỗi 5xx vượt ngưỡng vận hành đã định trong khoảng thời gian xác nhận.
- Redirect loop hoặc mapping sai trên diện rộng.
- Robots/noindex chặn nhóm URL quan trọng ngoài ý muốn.
- Database corruption hoặc mất dữ liệu.
- Checkout, thanh toán hoặc xác thực không hoạt động.
- TLS/security issue khiến người dùng không thể truy cập an toàn.

### Trigger SEO

- Toàn bộ hoặc một nhóm lớn URL canonical quan trọng bị noindex ngoài ý muốn.
- Robots.txt chặn nhầm phần lớn nội dung cần crawl.
- Redirect hàng loạt đến URL không tương đương hoặc trang chủ.
- Canonical sai trên template trọng yếu.
- Sitemap/URL routing lỗi ở mức hệ thống và không thể hotfix trong thời gian chấp nhận.

### Trigger kinh doanh

- Đơn hàng/lead không thể ghi nhận hoặc bị mất.
- Giá, tồn kho hoặc điều kiện hiển thị sai nghiêm trọng.
- Tích hợp CRM/ERP hỏng làm gián đoạn quy trình cốt lõi.
- Tỷ lệ lỗi giao dịch vượt ngưỡng được business owner chấp thuận.

### Không dùng traffic drop đơn lẻ làm trigger tự động

Organic clicks có thể giảm vì mùa vụ, độ trễ dữ liệu hoặc biến động SERP. Một mức giảm traffic cần được xác minh theo thời gian, phạm vi và nguyên nhân. Nếu có lỗi kỹ thuật trực tiếp như noindex toàn site, không cần chờ traffic giảm mới xử lý.

## 29. Đặt ngưỡng và thời gian xác nhận trigger

Ngưỡng phải dựa trên baseline, mức rủi ro và khả năng phát hiện. Không sao chép một con số phần trăm cho mọi website.

### Ví dụ ngưỡng vận hành

| Metric | Trigger minh họa | Điều kiện xác nhận |
|---|---|---|
| HTTP 5xx | Vượt ngưỡng SLO đã định | Liên tục trong cửa sổ xác nhận |
| Checkout failure | Tăng vượt ngưỡng được business duyệt | Kiểm tra giao dịch thực và hệ thống thanh toán |
| URL canonical quan trọng bị noindex | Bất kỳ lỗi diện rộng nào vượt ngưỡng QA | Xác minh HTML/header và phạm vi template |
| Redirect loop | Phát hiện ở route quan trọng | Tái hiện trên production |
| Database integrity | Checksum/constraint hoặc transaction sai | Data owner xác nhận |
| Organic clicks | Giảm mạnh trong nhiều kỳ dữ liệu hoàn chỉnh | Điều tra, không rollback tự động |

Các ngưỡng số cụ thể phải được xác định trong dự án. Với lỗi bảo mật hoặc mất dữ liệu, có thể cần dừng ngay theo chính sách tổ chức mà không chờ cửa sổ xác nhận.

### Phân biệt trigger và alert

Alert yêu cầu điều tra. Trigger là điều kiện đã được thống nhất để kích hoạt một hành động như dừng rollout, tắt feature hoặc rollback. Không phải alert nào cũng là trigger.

## 30. Kiểm tra khả năng rollback trước ngày launch

Một rollback plan chưa được diễn tập chỉ là giả định.

### Nội dung phải có

- Phiên bản/configuration đích để quay lại.
- Người có quyền kích hoạt.
- Các bước thực hiện theo thứ tự.
- Thời gian dự kiến cho từng bước.
- Phụ thuộc DNS, CDN, database và vendor.
- Xử lý dữ liệu phát sinh sau cutover.
- Cách giữ đơn hàng/lead không bị mất.
- Cách khôi phục redirect và URL.
- Test sau rollback.
- Thông báo cho người dùng và các nhóm liên quan.

### Diễn tập

- Thực hiện trên staging hoặc môi trường tương đương.
- Đo thời gian phục hồi.
- Kiểm tra database và file sau restore.
- Xác minh DNS/route/certificate.
- Kiểm tra URL cũ, URL mới và redirect.
- Test login, form, checkout và API.
- Ghi lại lỗi và cập nhật runbook.

Nếu rollback không thể hoàn thành trong RTO yêu cầu, cần phương án mitigation hoặc forward-fix đã được phê duyệt.

## 31. Xử lý database và giao dịch khi rollback

Đây là rủi ro lớn của migration nền tảng hoặc database.

### Những câu hỏi cần trả lời

- Database schema cũ có tương thích với code mới không?
- Có thay đổi schema không thể đảo ngược không?
- Đơn hàng/lead mới được ghi ở đâu?
- Có dual-write hoặc delta sync không?
- Có thể đưa hệ thống cũ về read-only không?
- Có cơ chế replay giao dịch không?
- Có nguy cơ duplicate order hoặc mất event không?

### Backward-compatible migration

Khi có thể, triển khai thay đổi schema theo nhiều bước tương thích:

1. Thêm trường/bảng mới mà code cũ vẫn hoạt động.
2. Deploy code có thể đọc cả cấu trúc cũ và mới.
3. Đồng bộ dữ liệu.
4. Chuyển dần traffic.
5. Chỉ xóa cấu trúc cũ sau khi không còn cần rollback.

### Không restore snapshot mù quáng

Restore database cũ có thể xóa đơn hàng, tài khoản hoặc lead phát sinh sau snapshot. Cần hòa giải dữ liệu và phê duyệt từ data/business owner trước khi thao tác.

## 32. Quy trình rollback mẫu

1. Incident owner xác nhận trigger và mở incident.
2. Dừng rollout hoặc ngăn thêm traffic vào phiên bản lỗi.
3. Thông báo decision maker và các owner.
4. Chọn rollback, roll forward hay mitigation.
5. Kiểm tra trạng thái giao dịch và dữ liệu mới.
6. Thực hiện chuyển route/version theo runbook.
7. Khôi phục cấu hình DNS/CDN nếu cần.
8. Xác minh TLS, status code, redirects và chức năng.
9. Kiểm tra dữ liệu, đơn hàng và analytics.
10. Thông báo trạng thái và thời điểm cập nhật tiếp.
11. Theo dõi ổn định trước khi đóng incident.
12. Lưu timeline, nguyên nhân và hành động tiếp theo.

### Không tự ý rollback riêng lẻ

Nếu DNS, application, database và redirect phụ thuộc nhau, một nhóm tự hoàn tác một thành phần có thể tạo trạng thái không nhất quán. Thực hiện theo runbook chung và có incident owner điều phối.

## 33. Checklist phát hành theo giai đoạn

### Trước launch

- [ ] Scope, mục tiêu và rủi ro được phê duyệt.
- [ ] RACI, owner và decision maker được xác nhận.
- [ ] URL inventory đa nguồn đã hoàn thành.
- [ ] URL mapping được review.
- [ ] Redirect rules được test tự động và thủ công.
- [ ] Nội dung, metadata, media và structured data được đối chiếu.
- [ ] Canonical, robots, hreflang và sitemap được kiểm tra.
- [ ] Internal links trỏ đến URL đích.
- [ ] DNS, TLS, CDN, WAF và capacity sẵn sàng.
- [ ] Database/file backup và restore test đạt.
- [ ] Analytics, consent và conversion tracking được kiểm tra.
- [ ] Staging QA, regression và UAT đạt.
- [ ] Performance/mobile/accessibility được kiểm tra.
- [ ] Rollback/forward-fix plan đã diễn tập.
- [ ] Monitoring và incident contacts sẵn sàng.
- [ ] Change freeze và ngoại lệ được thống nhất.
- [ ] Go/no-go review đã có sign-off.

### Trong cutover

- [ ] Xác nhận đúng release và commit.
- [ ] Tạo backup cuối và xác minh.
- [ ] Đồng bộ dữ liệu delta.
- [ ] Chuyển DNS/route theo runbook.
- [ ] Purge cache có kiểm soát.
- [ ] Xác minh certificate và hostname.
- [ ] Chạy smoke test theo URL và chức năng.
- [ ] Kiểm tra redirect, robots, canonical và sitemap.
- [ ] Test form, login, checkout và payment.
- [ ] Kiểm tra analytics events.
- [ ] Theo dõi 4xx/5xx, latency và logs.
- [ ] Ghi kết quả go/no-go sau cutover.

### Sau launch

- [ ] Crawl website mới và so sánh URL mapping.
- [ ] Kiểm tra URL quan trọng bằng URL Inspection.
- [ ] Gửi sitemap mới trong Search Console phù hợp.
- [ ] Xác nhận Change of Address nếu là domain move đủ điều kiện.
- [ ] Theo dõi redirect, 404, 5xx và crawl errors.
- [ ] Kiểm tra canonical Google chọn.
- [ ] Theo dõi clicks, impressions, CTR và conversions.
- [ ] Kiểm tra analytics và CRM.
- [ ] Kiểm tra mobile, performance và UX.
- [ ] Duy trì redirect cũ.
- [ ] Ghi lỗi, owner, deadline và validation.

## 34. Phân công trách nhiệm theo checklist

Một checklist chỉ hữu ích khi từng mục có người chịu trách nhiệm.

| Hạng mục | Owner chính | Reviewer/Approver | Bằng chứng hoàn thành |
|---|---|---|---|
| Scope và timeline | Migration lead | Business owner | Project plan đã duyệt |
| URL inventory | SEO analyst | SEO lead | Export và nguồn dữ liệu |
| Redirect mapping | Technical SEO | SEO lead + Developer | Mapping file và test result |
| Content migration | Content lead | Subject expert | Content diff và sign-off |
| Database migration | Data owner | Technical lead | Migration log và reconciliation |
| DNS/TLS/CDN | DevOps | Technical lead | Config diff và health checks |
| Robots/canonical/sitemap | Technical SEO | SEO lead | Crawl report và URL tests |
| Analytics | Analytics lead | Product/Marketing | Event validation và test transaction |
| UX/UAT | QA/UX lead | Product owner | Test cases và sign-off |
| Go/no-go | Migration lead | Business owner | Decision record |
| Rollback | DevOps/Technical lead | Incident commander | Rehearsal và rollback log |
| Post-launch SEO | SEO lead | Migration lead | Monitoring report |

Nếu có vendor, ghi rõ ai cung cấp bằng chứng, ai xác nhận và ai có quyền thao tác production. Không giao trách nhiệm bằng câu “team kỹ thuật xử lý” mà không có owner cụ thể.

## 35. Kế hoạch giám sát sau launch

Giám sát cần tăng cường trong giai đoạn đầu, sau đó chuyển sang lịch ổn định.

### 0–2 giờ đầu

- Uptime, TLS, DNS và routing.
- 5xx/4xx, redirect loop và latency.
- Homepage, landing pages quan trọng.
- Login, search, form, checkout và payment.
- Robots, canonical và nội dung render trên mẫu URL.
- Analytics events và transaction test.

### 24–72 giờ

- Crawl website mới.
- Đối chiếu old/new URL mapping.
- Kiểm tra redirect coverage và URL lỗi.
- Theo dõi Googlebot logs và crawl errors.
- Kiểm tra sitemap và Search Console.
- Xem dữ liệu clicks/impressions sơ bộ nhưng ghi rõ độ trễ.
- Theo dõi conversion và business operations.

### 1–4 tuần và sau đó

- Theo dõi indexability và canonical theo cohort.
- Theo dõi URL cũ còn nhận traffic/backlink.
- Phân tích organic clicks, impressions, CTR và conversion.
- Kiểm tra query và landing page bị giảm.
- So sánh với baseline và mùa vụ.
- Duy trì redirect và sửa internal links còn sót.
- Đóng issue chỉ khi validation đạt.

Khoảng thời gian trên là gợi ý vận hành. Tần suất thực tế phụ thuộc quy mô, rủi ro và lượng dữ liệu của website.

## 36. Mẫu Go/No-Go record

~~~text
MIGRATION ID:
WEBSITE:
PLANNED CUTOVER:
TIMEZONE:
MIGRATION LEAD:
DECISION MAKER:

RELEASE:
Version/commit:
Environment:
Scope:

REQUIRED GATES:
- URL mapping:
- Redirect QA:
- Content/data validation:
- Robots/canonical/sitemap:
- DNS/TLS/CDN:
- Backup/restore:
- Analytics/conversion:
- Security:
- UAT/regression:
- Monitoring:
- Rollback rehearsal:

OPEN ISSUES:
Issue:
Impact:
Mitigation:
Owner:
Approver:

DECISION:
GO / CONDITIONAL GO / NO-GO

RATIONALE:
Accepted risks:
Conditions:

SIGN-OFF:
Migration lead:
Technical lead:
SEO lead:
QA lead:
Business owner:
Timestamp/timezone:
~~~

## 37. Mẫu rollback decision record

~~~text
INCIDENT ID:
DETECTED AT:
TIMEZONE:
INCIDENT OWNER:
SEVERITY:

TRIGGER:
Observed metric/behavior:
Threshold:
Evidence:
Affected scope:

IMPACT:
Users:
Orders/leads/data:
SEO URLs:
Markets:

OPTIONS:
Rollback:
Forward-fix:
Mitigation:

DATA SAFETY:
Backup/snapshot:
Transactions after cutover:
Delta sync/reconciliation:
Potential data loss:

DECISION:
Chosen action:
Decision maker:
Reason:

EXECUTION:
Owner:
Start/end:
Steps completed:
Errors:

VALIDATION:
Availability:
Redirect/status:
Data integrity:
Analytics:
SEO:
Business functions:

FOLLOW-UP:
Next review:
Communication owner:
Postmortem owner:
~~~

## 38. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Không xác định loại migration | Bỏ sót dependency | Ghi scope và loại thay đổi từ đầu |
| Chỉ crawl website cũ | Bỏ sót orphan URL và backlink | Kết hợp GSC, analytics, logs, CMS |
| Redirect mọi URL về trang chủ | Mất relevance và trải nghiệm | Mapping đến nội dung tương đương |
| Chỉ test vài URL | Bỏ sót lỗi template | Kiểm thử theo template và rule |
| Quên canonical/robots | Trang mới không index như mong muốn | Có gate riêng và QA sau launch |
| Sitemap chứa URL redirect/noindex | Tín hiệu khám phá không nhất quán | Sinh sitemap từ URL canonical |
| Quên analytics/consent | Không đo được kết quả | Test event và giao dịch đầu cuối |
| Không kiểm tra restore | Rollback không thực hiện được | Diễn tập backup/restore |
| Rollback database không xét giao dịch mới | Mất đơn hàng/lead | Delta sync và reconciliation |
| Không có decision maker | Chậm xử lý incident | Chỉ định quyền trước cutover |
| Rollback vì traffic giảm một ngày | Tạo thêm thay đổi và nhiễu | Dựa trên trigger kỹ thuật/kinh doanh đã định |
| Không giữ redirect đủ lâu | Người dùng và bot gặp URL cũ | Duy trì theo traffic/backlink/rủi ro |
| Đóng issue khi deploy xong | Bỏ sót lỗi production | Validation bằng bằng chứng |
| Không ghi change log | Không truy ra nguyên nhân | Lưu release, timestamp và owner |

## 39. Checklist tổng hợp cuối cùng

### Governance

- [ ] Có migration lead và business owner.
- [ ] RACI và decision authority rõ.
- [ ] Timeline, timezone và change freeze được thống nhất.
- [ ] Checklist có owner, reviewer, deadline và evidence.

### SEO và nội dung

- [ ] URL inventory đủ nguồn.
- [ ] Mapping có review.
- [ ] Redirect đúng và không có loop/chain không cần thiết.
- [ ] Canonical, robots, hreflang và sitemap đúng.
- [ ] Internal links trỏ URL mới.
- [ ] Nội dung, metadata, media và structured data được xác minh.
- [ ] Staging không bị index ngoài ý muốn.

### Hạ tầng và dữ liệu

- [ ] DNS, TLS, CDN, WAF và capacity sẵn sàng.
- [ ] Backup có thể restore.
- [ ] Database migration được rehearsal.
- [ ] Delta sync và tính toàn vẹn giao dịch được xác định.
- [ ] Monitoring và log hoạt động.

### Sản phẩm và đo lường

- [ ] Mobile, accessibility và performance được kiểm tra.
- [ ] Search, form, login, checkout và payment hoạt động.
- [ ] Analytics, consent, attribution và CRM được kiểm tra.
- [ ] Có baseline và dashboard sau launch.

### Launch và rollback

- [ ] Go/no-go record được ký.
- [ ] Người trực và escalation contact sẵn sàng.
- [ ] Rollback trigger được định nghĩa.
- [ ] Rollback đã diễn tập.
- [ ] Có phương án forward-fix/mitigation.
- [ ] Sau cutover có smoke test và quyết định tiếp tục.

### Post-launch

- [ ] Crawl và URL mapping được xác minh.
- [ ] Search Console properties và sitemap được cập nhật.
- [ ] Redirect cũ được duy trì.
- [ ] Có lịch monitoring 0–2h, 24–72h và các tuần tiếp theo.
- [ ] Issue có owner và validation.
- [ ] Postmortem và bài học được lưu.

## 40. Tài liệu tham khảo và nguyên tắc cập nhật

Khi lập kế hoạch migration, đối chiếu hướng dẫn chính thức hiện hành:

- Google Search Central, Site moves with URL changes: https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes
- Google Search Central, Site moves without URL changes: https://developers.google.com/search/docs/crawling-indexing/site-move-no-url-changes
- Google Search Central, Change of Address tool: https://support.google.com/webmasters/answer/9370220
- Google Search Central, Redirects and Google Search: https://developers.google.com/search/docs/crawling-indexing/redirects
- Google Search Central, Canonicalization: https://developers.google.com/search/docs/crawling-indexing/canonicalization
- Google Search Central, Robots.txt introduction: https://developers.google.com/search/docs/crawling-indexing/robots/intro
- Google Search Central, Sitemaps overview: https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview
- Google Search Console Help, URL Inspection: https://support.google.com/webmasters/answer/9012289
- Google Search Central, Core Web Vitals: https://developers.google.com/search/docs/appearance/core-web-vitals

Các nguyên tắc cần nhớ:

- Xác định loại và phạm vi migration trước khi lập checklist.
- Mỗi task cần owner, reviewer, deadline và bằng chứng.
- URL mapping phải dẫn đến nội dung tương đương, không redirect hàng loạt về trang chủ.
- Canonical, robots, sitemap, hreflang và internal links phải nhất quán.
- Backup phải có restore test; dữ liệu phát sinh sau cutover cần được bảo vệ.
- Go/no-go dựa trên gate kỹ thuật, dữ liệu, nghiệp vụ và khả năng rollback.
- Trigger rollback phải được định nghĩa trước và dựa trên lỗi có thể xác minh.
- Không rollback tự động chỉ vì organic traffic biến động ngắn hạn.
- Tách rollback, forward-fix và mitigation.
- Giám sát kỹ thuật ngay sau launch; đánh giá SEO theo thời gian crawl/index và dữ liệu đầy đủ.
- Lưu timeline, quyết định, bằng chứng và postmortem để cải thiện lần sau.

## Kết luận

Một lần migration an toàn cần runbook có thể thực thi, không chỉ một danh sách việc cần làm. Hãy xác định phạm vi, lập URL inventory và mapping, phân công owner, kiểm thử nội dung, SEO, hạ tầng, dữ liệu, analytics và các luồng nghiệp vụ. Trước cutover, cần freeze có kiểm soát, backup đã thử restore, rehearsal, go/no-go và người có quyền quyết định rõ ràng.

Rollback phải có trigger, phạm vi, trình tự, owner và cách bảo vệ dữ liệu phát sinh. Chỉ kích hoạt khi lỗi nghiêm trọng được xác minh hoặc ngưỡng vận hành đã định bị vi phạm; biến động traffic đơn lẻ không đủ làm điều kiện tự động. Sau launch, xác minh URL, redirect, canonical, robots, sitemap, analytics và giao dịch, rồi tiếp tục theo dõi crawl, index và hiệu suất tìm kiếm. Khi mọi quyết định và bằng chứng được lưu, nhóm có thể xử lý sự cố nhanh hơn và rút kinh nghiệm cho các lần phát hành tiếp theo.
