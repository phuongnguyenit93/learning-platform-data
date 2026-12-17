# Lập kế hoạch migration cùng checklist nghiệm thu và theo dõi

Website migration là một dự án thay đổi có kiểm soát đối với domain, URL, nền tảng, CMS, kiến trúc, thiết kế hoặc hạ tầng website. Một migration có thể cải thiện khả năng vận hành, bảo mật, tốc độ và trải nghiệm, nhưng cũng có thể làm mất traffic tìm kiếm nếu URL, nội dung, liên kết, canonical, robots hoặc redirect bị xử lý sai.

Lập kế hoạch migration cần nối ba phần: **chuẩn bị có dữ liệu, nghiệm thu bằng tiêu chí kiểm tra được, và theo dõi sau khi phát hành**. Đội dự án cần biết chính xác những gì sẽ thay đổi, URL cũ đi đâu, trang mới nào phải được crawl/index, ai có quyền quyết định go/no-go và cách xử lý nếu có lỗi nghiêm trọng.

Bài học này trình bày quy trình migration từ khởi tạo đến ổn định sau launch. Người học sẽ thực hành lập phạm vi, baseline SEO, inventory URL, mapping, redirect, kiểm thử staging, kế hoạch cutover, checklist nghiệm thu, monitoring và phương án rollback. Các ví dụ và ngưỡng trong bài mang tính minh họa; dự án thật cần điều chỉnh theo quy mô, mức độ rủi ro, mùa vụ và dữ liệu kinh doanh.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân loại migration theo domain, URL, CMS, nền tảng, thiết kế và hạ tầng.
- Xác định phạm vi, mục tiêu, stakeholder, phụ thuộc và tiêu chí thành công.
- Thu thập baseline SEO và dữ liệu vận hành trước khi thay đổi.
- Lập inventory các URL, tài nguyên và template hiện có.
- Thiết kế URL mapping và quy tắc redirect có thể kiểm tra.
- Kiểm soát nội dung, metadata, canonical, robots, sitemap, hreflang và internal links.
- Xây dựng môi trường staging và bộ kiểm thử trước launch.
- Lập kế hoạch cutover, phân vai và tiêu chí go/no-go.
- Theo dõi crawl, index, traffic, conversion và lỗi sau launch.
- Phân biệt sự cố SEO với sự cố tracking, analytics hoặc vận hành.
- Quyết định khi nào sửa nóng, rollback hoặc tiếp tục theo dõi.

## 2. Migration là gì và vì sao có rủi ro SEO?

Migration là thay đổi lớn đối với cách website được định danh, phân phối, tổ chức hoặc hiển thị. Công cụ tìm kiếm đã thu thập tín hiệu từ các URL, nội dung, liên kết và cấu trúc hiện tại. Khi website thay đổi, Google cần khám phá URL mới, hiểu quan hệ giữa URL cũ và mới, crawl lại nội dung và cập nhật hệ thống chỉ mục.

Rủi ro thường xuất hiện khi:

- URL cũ không được redirect đến đích tương đương.
- Nhiều URL cũ bị chuyển về trang chủ.
- Trang mới bị noindex hoặc bị chặn crawl.
- Canonical vẫn trỏ về domain hoặc URL cũ.
- Sitemap chứa URL cũ, URL lỗi hoặc URL không canonical.
- Nội dung quan trọng bị xóa hoặc thay đổi intent.
- Internal links tiếp tục dẫn đến URL cũ.
- Robots, hreflang, structured data hoặc pagination bị mất.
- DNS, TLS, CDN, cache hoặc server trả lỗi.
- Tracking, consent hoặc conversion events không còn hoạt động.

Không có quy trình nào bảo đảm thứ hạng và traffic sẽ không biến động. Mục tiêu của quản trị migration là giảm lỗi có thể phòng tránh, rút ngắn thời gian phát hiện và xử lý, đồng thời bảo toàn giá trị của những trang quan trọng.

## 3. Phân loại các loại migration

Trước tiên xác định thay đổi thuộc loại nào. Một dự án có thể kết hợp nhiều loại.

| Loại migration | Ví dụ | Rủi ro cần chú ý |
|---|---|---|
| Domain migration | example.vn sang example.com.vn | Tín hiệu domain, redirect, xác minh Search Console |
| Protocol migration | HTTP sang HTTPS | Redirect, canonical, tài nguyên mixed content |
| URL migration | Đổi cấu trúc thư mục hoặc slug | URL mapping, redirect, internal links |
| CMS migration | CMS cũ sang CMS mới | Nội dung, metadata, template, rendering |
| Platform/hosting migration | Hạ tầng cũ sang cloud/CDN mới | DNS, TLS, cache, status code, crawl |
| Redesign | Thay layout và component | Nội dung bị mất, heading, links, UX |
| Architecture migration | Thay phân cấp danh mục | Breadcrumb, URL, navigation, internal links |
| International migration | Thay locale hoặc domain theo thị trường | Hreflang, canonical, language mapping |
| Consolidation | Gộp nhiều website hoặc microsite | Trùng lặp, mapping, quyền sở hữu nội dung |

Không phải thay đổi giao diện nào cũng là domain migration. Nếu URL không đổi, cách kiểm tra và công cụ Search Console có thể khác với một lần chuyển domain.

## 4. Xác định phạm vi và loại trừ

Viết phạm vi rõ ràng trước khi ước lượng thời gian.

Một project scope nên nêu:

- Domain và subdomain hiện tại.
- Domain và subdomain đích.
- Những thư mục hoặc khu vực website bị ảnh hưởng.
- Có thay URL không?
- Có thay CMS, hosting, framework hoặc CDN không?
- Có thay nội dung, template, taxonomy hoặc navigation không?
- Ngôn ngữ và thị trường nào liên quan?
- Có thay luồng đăng nhập, checkout, form hoặc API không?
- Những hệ thống tích hợp cần kiểm tra.
- Nội dung hoặc khu vực nào nằm ngoài phạm vi?

Ghi rõ các thay đổi không nằm trong dự án. Ví dụ, nếu migration không bao gồm viết lại nội dung, đội dự án vẫn cần xác định nội dung nào bị mất do template hoặc quy trình import.

## 5. Xác định mục tiêu và tiêu chí thành công

Mục tiêu kỹ thuật và mục tiêu kinh doanh cần được tách biệt.

Ví dụ mục tiêu kỹ thuật:

- Tất cả URL ưu tiên có đích đến hợp lệ.
- Không có redirect loop hoặc chain ngoài thiết kế.
- Trang quan trọng trả HTTP status đúng.
- Canonical, robots và sitemap trỏ đúng môi trường.
- Các template quan trọng render nội dung chính.
- Analytics và conversion events hoạt động.

Ví dụ mục tiêu kinh doanh:

- Người dùng hoàn thành tác vụ chính.
- Lead, đơn hàng hoặc đăng ký tiếp tục được ghi nhận.
- Hệ thống hỗ trợ và nội bộ không gián đoạn ngoài mức chấp nhận.
- Traffic tìm kiếm của nhóm trang quan trọng phục hồi theo kế hoạch theo dõi.

Không dùng một mục tiêu kiểu “giữ nguyên 100% thứ hạng” làm tiêu chí nghiệm thu vì thứ hạng phụ thuộc nhiều yếu tố ngoài quyền kiểm soát dự án. Thay vào đó, đặt tiêu chí có thể quan sát và xử lý, như coverage redirect, lỗi crawl, availability và conversion tracking.

## 6. Thành lập nhóm dự án và phân quyền

Migration cần phối hợp nhiều vai trò.

| Vai trò | Trách nhiệm |
|---|---|
| Project owner | Phạm vi, ngân sách, ưu tiên và quyết định go/no-go |
| SEO lead | Baseline, inventory, mapping, indexability và monitoring |
| Technical lead | Hạ tầng, routing, redirect, deploy và rollback |
| Developer | Triển khai code, template, migration scripts |
| Content lead | Nội dung, metadata, media và editorial review |
| Analytics lead | Tracking, event validation và dashboard |
| QA lead | Test plan, defect triage và nghiệm thu |
| Product/business owner | Luồng nghiệp vụ, form, checkout và acceptance |
| Support/operations | Thông báo, xử lý ticket và vận hành sau launch |

Một người có thể đảm nhận nhiều vai trò trong dự án nhỏ. Tuy nhiên, cần ghi rõ người chịu trách nhiệm cuối cùng cho mỗi quyết định. Quyền truy cập DNS, hosting, CDN, CMS, analytics và Search Console phải được kiểm tra trước ngày launch.

## 7. Xây dựng project charter và timeline

Project charter là tài liệu ngắn mô tả lý do, mục tiêu, phạm vi, owner, mốc thời gian, rủi ro và cách quyết định.

Các giai đoạn thường gặp:

1. Discovery và scope.
2. Baseline và inventory.
3. Kiến trúc đích và URL mapping.
4. Thiết kế kỹ thuật và migration scripts.
5. Content migration và template build.
6. Staging QA.
7. Rehearsal và go/no-go.
8. Cutover/launch.
9. Hypercare.
10. Hậu kiểm và đóng dự án.

Timeline phải có thời gian dự phòng để sửa lỗi và chạy lại kiểm thử. Không nên lên lịch launch chỉ dựa trên ngày hoàn thành code; cần tính cả thời gian content review, redirect validation, access approval, DNS coordination và business acceptance.

## 8. Ghi nhận baseline trước migration

Baseline giúp xác định điều gì thay đổi sau launch. Nếu không có dữ liệu trước đó, rất khó phân biệt ảnh hưởng migration với mùa vụ, campaign, thị trường hoặc thay đổi nhu cầu.

Thu thập ít nhất:

- Organic clicks, impressions, CTR và average position từ Search Console.
- Organic sessions và key events từ GA4 hoặc hệ thống analytics.
- Lead, booking, orders hoặc paid conversions từ hệ thống nghiệp vụ.
- Landing pages và query quan trọng.
- Backlinks và referring domains cho các URL có giá trị.
- Index coverage hoặc trạng thái URL quan trọng.
- Crawl errors, response codes và redirect hiện tại.
- Core Web Vitals hoặc dữ liệu hiệu năng có sẵn.
- Top pages theo traffic, conversion và doanh thu.
- Brand/non-brand, locale, device và page-type segments.

Chọn khoảng thời gian đủ đại diện. Thường cần so sánh nhiều tuần hoặc nhiều tháng nếu ngành có mùa vụ. Ghi chú các chiến dịch quảng cáo, khuyến mại, ngày lễ, thay đổi sản phẩm và sự kiện lớn trong khoảng baseline.

## 9. Lưu snapshot dữ liệu

Lưu bản xuất dữ liệu có ngày và nguồn. Ví dụ:

| Snapshot | Dữ liệu | Nguồn | Thời điểm |
|---|---|---|---|
| SEO baseline | Query, page, clicks, impressions | Search Console | Trước launch |
| Landing pages | Sessions, conversions | GA4 | Trước launch |
| URL inventory | URL, status, title, canonical | Crawler và CMS | Trước freeze |
| Backlink priority | URL đích, referring domains | Công cụ backlink | Trước launch |
| Business baseline | Lead, orders, revenue | CRM/commerce | Trước launch |
| Performance | LCP, INP, CLS, uptime | RUM/lab/monitoring | Trước launch |

Giữ nguyên timezone, phạm vi ngày và định nghĩa metric để so sánh. Không trộn dữ liệu theo ngày UTC với báo cáo theo timezone địa phương mà không ghi chú.

## 10. Thu thập URL inventory

URL inventory là danh sách URL và tài nguyên cần đánh giá trước khi migration.

Nguồn thu thập:

- Crawl website hiện tại.
- XML sitemaps.
- CMS/database export.
- Search Console landing pages.
- Analytics landing pages.
- Server logs.
- Backlink reports.
- Internal search và navigation.
- Danh sách URL do đội sản phẩm hoặc nội dung quản lý.

Crawler không nhìn thấy mọi URL. CMS có thể chứa trang không có internal links; analytics có thể có URL chỉ xuất hiện trong campaign; backlinks có thể trỏ đến URL đã bị bỏ quên. Kết hợp nhiều nguồn giúp giảm nguy cơ bỏ sót.

## 11. Các trường cần có trong inventory

Một bảng inventory có thể gồm:

| Trường | Mục đích |
|---|---|
| Old URL | URL hiện tại |
| HTTP status | Trạng thái phản hồi |
| Indexability | Có thể index hay bị loại trừ |
| Canonical | URL canonical hiện tại |
| Title/H1 | Chủ đề và nội dung trang |
| Page type | Trang sản phẩm, dịch vụ, bài viết, category |
| Organic clicks | Hiệu quả tìm kiếm |
| Conversions | Kết quả kinh doanh |
| Backlinks | Giá trị liên kết ngoài |
| Internal links | Mức độ kết nối trong site |
| Content owner | Người phụ trách |
| Keep/update/merge/remove | Quyết định nội dung |
| New URL | Đích đến dự kiến |
| Redirect type | Loại redirect |
| QA status | Trạng thái kiểm tra |

Không nhất thiết mọi trường đều có thể lấy tự động. Ghi rõ trường nào là dữ liệu quan sát, trường nào là quyết định biên tập và trường nào còn thiếu.

## 12. Phân loại URL trước khi mapping

Mỗi URL cần được gán một quyết định:

- Keep: giữ URL nếu không cần đổi.
- Move: chuyển đến URL mới tương đương.
- Update: giữ hoặc đổi URL nhưng cập nhật nội dung.
- Merge: hợp nhất với trang khác có intent tương đương.
- Remove: xóa nếu không còn giá trị và không có trang thay thế phù hợp.
- Noindex: giữ cho người dùng hoặc hệ thống nhưng không muốn xuất hiện trong tìm kiếm.
- Investigate: chưa đủ dữ liệu để quyết định.

Không redirect tất cả URL cũ về homepage. Nếu không có trang mới tương đương, một URL đã bị loại bỏ có thể trả 404 hoặc 410 phù hợp. Nếu hợp nhất nội dung, redirect đến trang mới thực sự đáp ứng nhu cầu tương tự.

## 13. Ưu tiên URL theo giá trị và rủi ro

Không phải URL nào cũng có cùng mức quan trọng.

Có thể ưu tiên theo:

- Organic clicks và impressions.
- Conversions hoặc revenue.
- Backlinks và referring domains.
- Mức độ quan trọng với hành trình người dùng.
- Trang chủ, danh mục và trang điều hướng.
- URL đang được liên kết từ hệ thống bên ngoài.
- Trang pháp lý, hỗ trợ hoặc luồng nghiệp vụ quan trọng.
- Rủi ro nếu trang bị mất hoặc lỗi.

Tạo nhóm P0/P1/P2 hoặc High/Medium/Low. Nhóm ưu tiên cao phải được mapping và kiểm thử thủ công; các URL còn lại có thể kiểm thử theo mẫu và tự động hóa, nhưng vẫn cần coverage báo cáo.

## 14. Thiết kế URL mapping

URL mapping nối mỗi URL cũ với quyết định và đích đến mới.

Ví dụ minh họa:

| Old URL | New URL | Quyết định |
|---|---|---|
| https://old.example.vn/ | https://new.example.com/ | Move |
| https://old.example.vn/services/seo | https://new.example.com/dich-vu/seo/ | Move |
| https://old.example.vn/blog/seo-basics | https://new.example.com/kien-thuc/seo-co-ban/ | Move |
| https://old.example.vn/blog/old-announcement | Không có trang tương đương | Remove |
| https://old.example.vn/category/seo | https://new.example.com/kien-thuc/seo/ | Merge nếu nội dung phù hợp |

Mỗi quyết định cần có lý do. URL mapping phải được review bởi SEO, content và technical owner. Tránh tạo redirect chỉ vì hai URL có cùng một từ khóa trong slug.

## 15. Quy tắc chọn đích redirect

Đích redirect tốt phải:

- Có nội dung tương đương hoặc thay thế phù hợp.
- Đáp ứng cùng nhiệm vụ tìm kiếm ở mức hợp lý.
- Trả status 200 sau khi redirect.
- Có canonical đúng.
- Không bị noindex hoặc chặn crawl ngoài ý muốn.
- Không chuyển đến trang lỗi, trang không liên quan hoặc homepage chung chung.

Nếu một bài viết được hợp nhất vào hướng dẫn lớn, redirect đến section hoặc trang hợp nhất nếu URL đó thực sự đáp ứng nội dung cũ. Không tạo redirect hàng loạt đến một trang category chỉ để tránh 404.

## 16. Triển khai redirect 301/308

Khi URL thay đổi vĩnh viễn, dùng permanent redirect phù hợp, thường là 301 hoặc 308. Lựa chọn cụ thể phụ thuộc máy chủ, framework và yêu cầu giữ method.

Các nguyên tắc:

- Một bước redirect trực tiếp từ URL cũ đến URL đích cuối.
- Tránh redirect chain.
- Không tạo vòng lặp.
- Không redirect URL đã đúng về chính nó.
- Giữ path/query cần thiết khi có lý do.
- Không giữ tham số tracking không cần thiết trong đích nếu chúng tạo duplicate.
- Kiểm tra cả HTTP và HTTPS, www và non-www.
- Xử lý trailing slash và chữ hoa/thường nhất quán.

Redirect cần được kiểm tra bằng HTTP response thực tế, không chỉ đọc file cấu hình.

## 17. Giữ redirect và xử lý URL cũ

Redirect nên được duy trì đủ lâu để công cụ tìm kiếm và người dùng có thời gian cập nhật tín hiệu, đồng thời các liên kết ngoài cũ vẫn có thể được sử dụng. Google khuyến nghị duy trì redirect càng lâu càng tốt; với migration, không nên vội gỡ sau vài tuần. Nhiều dự án dùng mốc tối thiểu một năm như một quy tắc vận hành, nhưng nhu cầu thực tế có thể dài hơn.

Cập nhật các nguồn mình kiểm soát:

- Internal links.
- Navigation và breadcrumbs.
- Canonical tags.
- XML sitemaps.
- Hreflang annotations.
- Structured data URLs.
- Feeds, email templates và campaign links.
- Partner links nếu có thể yêu cầu cập nhật.

Redirect là lớp tương thích cho URL cũ; internal links và sitemap nên dùng URL mới trực tiếp.

## 18. Migration nội dung và metadata

Đối chiếu nội dung trước và sau migration:

- Main content và heading hierarchy.
- Title và meta description.
- Image, alt text và captions.
- Video, embeds và downloadable assets.
- Structured data.
- Author, publication date và modified date khi có ý nghĩa.
- Breadcrumb và related content.
- CTA, form và contact information.
- Language và locale.
- Canonical và robots directives.

Dùng content diff hoặc crawl comparison để tìm trang mất nội dung, title trùng, heading rỗng hoặc template lỗi. Nếu redesign làm thay đổi nội dung, cần review intent và value proposition; không mặc định bản copy mới tương đương với bản cũ.

## 19. Bảo toàn nội dung và tín hiệu quan trọng

Trước khi bỏ một trang, xem xét:

- Trang có organic traffic hoặc conversions không?
- Có backlinks đáng kể không?
- Có đang được dùng trong customer journey không?
- Có câu hỏi hoặc thông tin độc nhất không?
- Có thể cập nhật hoặc hợp nhất không?
- Có yêu cầu pháp lý, lịch sử hoặc hỗ trợ không?

Không giữ nội dung lỗi thời chỉ vì có traffic. Cần cập nhật, hợp nhất hoặc loại bỏ có chủ đích. Ngược lại, không xóa nội dung chỉ vì nó không nằm trong navigation hiện tại.

## 20. Kiểm soát canonical

Canonical trên website mới cần trỏ đến URL chuẩn của phiên bản mới. Kiểm tra:

- Canonical absolute URL đúng scheme, host và path.
- Canonical không trỏ về domain cũ.
- Canonical không trỏ đến URL redirect.
- Trang đích trả 200 và có thể index.
- Không canonical tất cả trang về homepage.
- Các trang locale có canonical và hreflang tương ứng đúng.
- Canonical trong HTML và sitemap không mâu thuẫn.

Canonical là tín hiệu hợp nhất URL trùng lặp, không thay thế redirect khi một URL thực sự đã chuyển địa chỉ.

## 21. Robots, noindex và môi trường staging

Staging phải được bảo vệ để nội dung thử nghiệm không bị công khai hoặc lập chỉ mục.

Biện pháp thường dùng:

- HTTP authentication hoặc kiểm soát truy cập.
- Mạng/VPN hoặc allowlist phù hợp.
- Noindex trên môi trường test như lớp bảo vệ bổ sung.
- Không đưa staging vào sitemap production.
- Không để canonical production trỏ nhầm sang staging.
- Kiểm tra robots và meta directives ở production trước launch.

Không dùng robots.txt như cơ chế bảo mật. Nếu cần Google đọc noindex để loại URL khỏi index, URL phải crawl được; với nội dung riêng tư, dùng xác thực ở tầng server. Trước launch, gỡ mọi noindex hoặc disallow chỉ dành cho staging khỏi production và xác minh bằng crawl.

## 22. Sitemap trước và sau migration

Chuẩn bị sitemap production mới với các URL:

- Canonical.
- Trả status 200.
- Công khai.
- Có thể crawl và được dự kiến index.
- Không phải URL redirect, noindex hoặc lỗi.

Nếu website có nhiều loại nội dung, có thể tách sitemap theo page type hoặc locale để dễ chẩn đoán. Sitemap index phải trỏ đến sitemap hợp lệ. Không trộn URL staging hoặc URL cũ đã redirect vào sitemap mới.

Giữ sitemap cũ trong thời gian chuyển tiếp nếu hữu ích cho việc khám phá URL cũ, nhưng không coi đó là thay thế cho redirect mapping. Gửi sitemap mới trong Search Console sau launch và kiểm tra trạng thái xử lý.

## 23. Hreflang và website đa ngôn ngữ

Với website nhiều locale:

- Mỗi phiên bản ngôn ngữ cần URL đích rõ.
- Hreflang phải dùng mã ngôn ngữ/khu vực hợp lệ.
- Các trang tương ứng cần tham chiếu lẫn nhau khi phù hợp.
- Canonical của mỗi phiên bản thường trỏ về chính URL chuẩn của phiên bản đó.
- Sitemap hoặc HTML annotations cần nhất quán.
- Không redirect tất cả người dùng hoặc crawler sang một locale chỉ dựa trên IP mà không có lựa chọn phù hợp.
- Giữ trang chuyển ngôn ngữ nếu cần để người dùng chọn.

Migration là thời điểm dễ làm mất alternate URLs hoặc tạo hreflang trỏ về URL cũ. Cần kiểm tra bằng crawl toàn bộ cặp locale quan trọng.

## 24. Kiểm tra internal links và điều hướng

Sau migration, internal links nên dẫn thẳng đến URL mới:

- Main navigation.
- Footer.
- Breadcrumbs.
- Contextual links trong nội dung.
- Related articles.
- Product navigation.
- XML/HTML navigation nếu có.
- Link trong tài liệu hỗ trợ và các trang hệ thống.

Tìm các link nội bộ vẫn đi qua redirect. Chúng có thể vẫn hoạt động nhưng tạo độ trễ và làm việc quản trị khó hơn. Cập nhật nguồn link để trỏ thẳng đến đích cuối.

Kiểm tra anchor text, thứ bậc điều hướng và các trang quan trọng có còn đủ internal links hay không. Một URL mới tồn tại nhưng không có đường dẫn nội bộ có thể khó được khám phá.

## 25. Structured data và các tích hợp ngoài website

Kiểm tra URL trong:

- Organization, WebSite và BreadcrumbList.
- Product, Article, Service hoặc loại schema phù hợp.
- Open Graph và social metadata.
- RSS/Atom feeds.
- Email templates.
- Mobile app deep links.
- Partner integrations.
- Ads landing pages.
- Webhooks hoặc API nếu có lưu URL website.

Đảm bảo schema không chứa URL cũ, dữ liệu thử nghiệm hoặc thuộc tính không còn hiển thị. Kiểm tra các tích hợp bên thứ ba cần allowlist domain mới hoặc cập nhật callback URLs.

## 26. Analytics và conversion tracking

Migration có thể làm mất tracking dù website vẫn hoạt động.

Kiểm tra:

- Analytics tag hoặc server-side collection.
- Measurement ID và property.
- Consent management.
- Cross-domain measurement nếu luồng chuyển qua host khác.
- Referral exclusions theo cấu hình phù hợp.
- UTM parameters.
- Event names và parameters.
- Form submit, phone click, checkout và purchase.
- Ecommerce transaction ID, currency và value.
- Conversion imports vào ads/CRM.
- Cookie behavior và session continuity.

Dùng DebugView, Tag Assistant hoặc công cụ tương đương để xác minh event. So sánh số liệu thực tế với log backend; không kết luận tracking đúng chỉ vì dashboard có vài session.

## 27. Kiểm tra hiệu năng và trải nghiệm

Migration thường thay đổi frontend, asset pipeline, CDN và cache. Kiểm tra:

- Core Web Vitals: LCP, INP và CLS.
- Server response time và uptime.
- Tải font, ảnh và JavaScript.
- Lazy loading và kích thước ảnh.
- Mobile responsiveness.
- Accessibility và keyboard navigation.
- Search, filter, form và checkout.
- Cookie/consent banner.
- Error states và empty states.

Đo lab trước launch để phát hiện lỗi có thể tái hiện. Sau launch, dùng dữ liệu field khi có đủ mẫu. Một lần Lighthouse tốt không bảo đảm trải nghiệm thực tế tốt trên mọi thiết bị và mạng.

## 28. Kiểm tra server, DNS, TLS và CDN

Technical checklist cần bao gồm:

- DNS records và TTL.
- TLS certificate và hostname coverage.
- HTTP to HTTPS redirects.
- www/non-www policy.
- CDN origin và cache rules.
- Host header và routing.
- Firewall/WAF và bot rules.
- Server capacity và autoscaling.
- 4xx/5xx response handling.
- Compression và caching headers.
- Log access và alerting.
- Health checks và uptime monitoring.

Nếu domain thay đổi, xác nhận quyền quản trị DNS và chứng chỉ trước launch. Đừng đợi đến giờ cutover mới phát hiện certificate chưa được cấp hoặc CDN chưa trỏ về origin mới.

## 29. Kiểm thử staging

Staging là môi trường để xác minh bản migration trước khi người dùng và crawler truy cập production.

Cần kiểm tra:

- Template và page types.
- URL routing.
- Redirect rules.
- Canonical, robots và hreflang.
- Sitemap generation.
- Navigation và internal links.
- Nội dung và metadata.
- Structured data.
- Forms, login, search, checkout.
- Analytics events.
- Mobile, accessibility và performance.
- 404/500 pages.
- Security và access controls.

Dùng crawl staging có xác thực nếu cần. Kiểm tra rendered HTML, không chỉ DOM sau khi trang đã được thao tác. So sánh crawl cũ và mới để tìm URL thiếu, nội dung rỗng và liên kết sai.

## 30. Tạo test cases và bằng chứng nghiệm thu

Mỗi test case cần có:

| Trường | Nội dung |
|---|---|
| Test ID | Mã kiểm thử |
| Component | Thành phần |
| Preconditions | Điều kiện trước test |
| Input | URL, dữ liệu hoặc thao tác |
| Expected result | Kết quả mong đợi |
| Actual result | Kết quả thực tế |
| Status | Pass/Fail/Blocked |
| Severity | Mức độ nghiêm trọng |
| Evidence | Screenshot, response, log hoặc report |
| Owner | Người xử lý |
| Retest | Kết quả sau sửa |

Một test case “homepage hoạt động” quá chung. Tách thành HTTP 200, title đúng, canonical đúng, nội dung chính render, menu hoạt động, form submit và analytics event được ghi nhận.

## 31. Kiểm thử redirect theo coverage

Tạo bộ test từ URL mapping:

- Tất cả URL P0/P1 có đích hợp lệ.
- URL cũ trả đúng permanent redirect.
- URL mới trả 200.
- Không có loop.
- Không có chain ngoài thiết kế.
- Query parameters được giữ hoặc loại bỏ đúng quy tắc.
- Đích không bị noindex hoặc robots block.
- Redirect không chuyển đến trang không liên quan.
- HTTP/HTTPS và host variants được xử lý nhất quán.
- URL không có đích tương đương trả status phù hợp.

Coverage cần được tính trên số URL cần redirect, không phải toàn bộ URL trong crawl. Báo cáo riêng số URL chưa phân loại hoặc mapping còn trống.

## 32. Kiểm thử nội dung và indexability

Dùng crawler hoặc script QA để so sánh:

- Số lượng URL theo loại trang.
- Title và H1 bị thiếu/trùng.
- Nội dung chính bị thiếu.
- Canonical khác dự kiến.
- Meta robots sai.
- Status code ngoài dự kiến.
- Internal links 4xx/5xx.
- Hình ảnh 404.
- Structured data lỗi.
- Hreflang thiếu reciprocal links.
- Sitemap có URL không hợp lệ.
- Orphan pages hoặc trang quan trọng thiếu liên kết.

Không yêu cầu số URL mới phải bằng số URL cũ. Migration có thể hợp nhất hoặc loại bỏ trang. Cần so sánh theo quyết định mapping đã được duyệt.

## 33. Chuẩn bị kế hoạch cutover

Cutover là thời điểm chuyển traffic hoặc production sang hệ thống mới.

Một kế hoạch cutover cần nêu:

- Thời điểm và timezone.
- Người điều phối.
- Người có quyền go/no-go.
- Trình tự deploy.
- Thay đổi DNS/CDN/routing.
- Bật redirect.
- Gỡ staging protections/noindex theo kiểm soát.
- Gửi sitemap mới.
- Kiểm tra Search Console properties.
- Kiểm tra analytics và conversion.
- Smoke tests cho luồng nghiệp vụ.
- Kênh liên lạc sự cố.
- Điều kiện dừng hoặc rollback.

Chọn thời điểm có đủ người trực và đủ khả năng xử lý. Tránh launch vào giai đoạn cao điểm kinh doanh nếu chưa có lý do và phương án hỗ trợ tương xứng.

## 34. Freeze và đồng bộ dữ liệu

Với website có nội dung hoặc giao dịch thay đổi liên tục, cần kế hoạch freeze hoặc sync.

Xác định:

- Khi nào đóng băng nội dung.
- Nội dung nào vẫn được phép cập nhật.
- Có đơn hàng, lead hoặc tài khoản mới trong thời gian cutover không?
- Database nào là nguồn dữ liệu chuẩn?
- Có cần delta sync không?
- Làm sao tránh mất hoặc nhân đôi giao dịch?
- Khi nào mở lại quyền chỉnh sửa?
- Ai xác minh dữ liệu sau sync?

Không rollback database một cách tùy tiện nếu hệ thống mới đã nhận đơn hàng hoặc giao dịch. Phương án phục hồi dữ liệu phải do technical/product owner thiết kế và kiểm thử.

## 35. Go/no-go meeting

Trước launch, review các điều kiện:

**Go** khi:

- Phạm vi và owner được xác nhận.
- Baseline và inventory đã lưu.
- URL mapping được duyệt.
- Redirect test đạt tiêu chí.
- Production config đã được kiểm tra.
- Staging QA không còn blocker nghiêm trọng.
- Analytics và business events đã xác minh.
- DNS/TLS/CDN sẵn sàng.
- Monitoring và on-call đã thiết lập.
- Rollback/recovery plan đã được diễn tập hoặc review.

**No-go** khi:

- URL quan trọng không có mapping.
- Redirect loop hoặc redirect sai hàng loạt.
- Trang production có noindex hoặc robots block ngoài ý muốn.
- Canonical hoặc sitemap trỏ sai host.
- Form, login, checkout hoặc giao dịch cốt lõi bị lỗi.
- Dữ liệu có nguy cơ mất hoặc không đồng bộ.
- Không có quyền truy cập hoặc người trực xử lý sự cố.
- Lỗi bảo mật hoặc quyền riêng tư chưa được xử lý.

Không dùng điểm số tổng hợp để che một lỗi blocker. Một lỗi có thể ảnh hưởng toàn bộ traffic hoặc giao dịch cần quyền dừng launch.

## 36. Smoke test ngay sau launch

Ngay khi production chuyển sang hệ thống mới, kiểm tra nhanh các đường đi quan trọng:

1. Homepage và các trang hub.
2. URL dịch vụ/sản phẩm có traffic cao.
3. URL cũ đại diện cho từng loại redirect.
4. Trang mới có canonical đúng.
5. Sitemap mới truy cập được.
6. Robots.txt production đúng.
7. Search Console property đúng.
8. Form, phone click, checkout hoặc signup.
9. Analytics events.
10. Login, search và các luồng quan trọng.
11. Mobile layout.
12. Uptime, TLS và server errors.

Smoke test phải chạy từ mạng và trạng thái người dùng phù hợp, không chỉ từ máy developer đã đăng nhập.

## 37. Theo dõi trong 24–48 giờ đầu

Trong giai đoạn hypercare, theo dõi thường xuyên:

- Availability và HTTP 5xx.
- Redirect errors và URL đích.
- 404/soft 404 tăng bất thường.
- Robots và noindex.
- Canonical host.
- Sitemap fetch.
- Crawl activity và server logs.
- Form, orders, signups và leads.
- Analytics event volume.
- JavaScript errors và performance.
- Phản hồi từ support và sales.

Không phải mọi thay đổi trong Search Console đều cập nhật ngay. Một số báo cáo có độ trễ. Dùng log, crawl, HTTP checks và dữ liệu backend để phát hiện lỗi tức thời; dùng Search Console để quan sát quá trình Google xử lý URL theo thời gian.

## 38. Theo dõi trong 2–4 tuần và giai đoạn ổn định

Sau giai đoạn hypercare, chuyển sang báo cáo theo cohort và nhóm URL.

Theo dõi:

- URL cũ đã được Google crawl lại chưa.
- URL mới có được khám phá và index không.
- Query và landing page quan trọng thay đổi thế nào.
- Clicks/impressions theo page type.
- Conversion theo landing page.
- Redirect traffic và lỗi còn sót.
- Backlinks còn trỏ đến URL cũ hay không.
- Các trang mới có internal links đủ mạnh không.
- Hiệu năng field data khi có dữ liệu.
- Nội dung hoặc template có lỗi theo từng nhóm không.

So sánh với baseline cùng mùa và cùng thứ trong tuần. Không đánh giá migration chỉ bằng một ngày hoặc một biến động nhỏ.

## 39. Dashboard migration

Một dashboard có thể chia thành các nhóm:

| Nhóm | Chỉ số |
|---|---|
| Availability | Uptime, DNS, TLS, 5xx |
| Redirect | Coverage, loop, chain, destination status |
| Crawl | Googlebot requests, crawl errors |
| Indexing | URL mới được index, excluded reasons |
| Content | URL count by type, missing title/H1, canonical mismatch |
| Search | Clicks, impressions, CTR, query coverage |
| Business | Leads, orders, revenue, conversion rate |
| UX/performance | LCP, INP, CLS, JavaScript errors |
| Support | Ticket volume, incident category |

Định nghĩa metric, nguồn và tần suất cập nhật. Không coi “số URL indexed” là KPI độc lập nếu số trang cần index đã thay đổi có chủ đích.

## 40. Chẩn đoán sự cố sau migration

Khi phát hiện sụt giảm hoặc lỗi, khoanh vùng theo trình tự:

1. **Xác nhận dữ liệu:** Search Console, analytics và backend có cùng cho thấy thay đổi không?
2. **Xác định phạm vi:** toàn site, một host, locale, template hay một nhóm URL?
3. **Kiểm tra availability:** DNS, TLS, server, CDN và status codes.
4. **Kiểm tra routing:** redirect, chain, loop và đích.
5. **Kiểm tra indexability:** robots, noindex, canonical và sitemap.
6. **Kiểm tra rendering:** HTML, JavaScript, CSS và API.
7. **Kiểm tra nội dung:** trang mới có giữ intent và nội dung quan trọng không?
8. **Kiểm tra links:** internal links, hreflang và backlinks.
9. **Kiểm tra đo lường:** tag, consent, cross-domain và event definitions.
10. **Kiểm tra kinh doanh:** form, checkout, inventory, giờ hoạt động và quy trình sales.

Phân biệt lỗi SEO với lỗi tracking. Nếu clicks từ Search Console ổn định nhưng GA4 sessions giảm đột ngột, kiểm tra analytics trước khi kết luận organic visibility đã giảm.

## 41. Phân loại severity và xử lý incident

Một mô hình severity minh họa:

| Mức | Ví dụ | Hành động |
|---|---|---|
| SEV-1 | Toàn site không truy cập được, giao dịch cốt lõi hỏng, domain redirect loop | Kích hoạt incident lead, ưu tiên khôi phục ngay |
| SEV-2 | Nhiều URL quan trọng noindex, redirect sai diện rộng, form lead lỗi | Sửa nóng hoặc rollback theo runbook |
| SEV-3 | Một template có title/canonical sai, một nhóm link hỏng | Sửa theo ưu tiên trong hypercare |
| SEV-4 | Lỗi nhỏ về layout hoặc metadata ở trang ít quan trọng | Đưa vào backlog có owner |

Severity cần được định nghĩa trước theo tác động thực tế, không chỉ số lượng lỗi. Một trang checkout có thể quan trọng hơn hàng nghìn trang bài viết ít traffic.

## 42. Kế hoạch rollback và recovery

Rollback là đưa hệ thống trở về trạng thái trước đó hoặc chuyển sang phương án vận hành an toàn hơn. Cần xác định rõ:

- Điều kiện kích hoạt.
- Người phê duyệt.
- Hành động kỹ thuật.
- Thứ tự chuyển traffic.
- Cách khôi phục DNS/configuration.
- Cách đồng bộ dữ liệu phát sinh sau launch.
- Cách giữ redirect và URL compatibility.
- Cách xác minh sau rollback.
- Người thông báo cho stakeholder.

Không phải mọi lỗi SEO đều cần rollback toàn bộ. Nếu một template canonical sai, sửa nóng có thể ít rủi ro hơn. Nếu domain routing hoặc giao dịch cốt lõi hỏng diện rộng, rollback có thể cần thiết.

Rollback website và rollback dữ liệu là hai quyết định khác nhau. Với hệ thống nhận giao dịch, không phục hồi snapshot database cũ mà bỏ mất giao dịch mới. Cần phương án data recovery được kiểm thử.

## 43. Tiêu chí quyết định sửa nóng hay rollback

Có thể dùng ma trận:

| Tình huống | Hướng xử lý ban đầu |
|---|---|
| Một số redirect đích sai, mapping đã rõ | Sửa rule và retest |
| Toàn bộ trang production bị noindex | Sửa nóng ngay, đánh giá rollback nếu không thể khôi phục nhanh |
| DNS hoặc TLS làm site không truy cập được | Khôi phục routing/certificate theo runbook |
| Analytics tag lỗi nhưng nghiệp vụ hoạt động | Sửa tracking, ghi chú khoảng dữ liệu thiếu |
| Checkout mất giao dịch hoặc không thể thanh toán | Incident ưu tiên cao; khôi phục theo phương án đã diễn tập |
| Traffic giảm nhẹ nhưng crawl/index kỹ thuật ổn | Điều tra theo nhóm URL, query và thời gian; không rollback chỉ vì biến động ngắn hạn |

Các ngưỡng thời gian, tỷ lệ lỗi và mức doanh thu cần được thống nhất trong dự án. Không có một ngưỡng phần trăm chung phù hợp cho mọi website.

## 44. Ví dụ thực hành: chuyển domain và đổi cấu trúc URL

Tình huống giả định: một website dịch vụ chuyển từ old.example.vn sang new.example.com và đồng thời đổi cấu trúc URL. Website có 2.500 URL đã xuất bản, trong đó 300 URL tạo phần lớn organic clicks và 80 URL có chuyển đổi. Các con số chỉ dùng để mô phỏng.

Một kế hoạch hợp lý:

**Trước migration**

1. Xác minh quyền quản trị cả hai domain.
2. Lưu baseline Search Console, analytics, CRM và crawl.
3. Export 2.500 URL từ crawl, CMS, sitemap và analytics.
4. Đánh dấu 300 URL traffic cao và 80 URL conversion.
5. Duyệt quyết định keep/move/merge/remove.
6. Mapping từng URL cũ đến URL mới.
7. Viết và kiểm thử redirect rules.
8. Kiểm tra canonical, robots, hreflang và sitemap trên staging.
9. Kiểm tra form, tracking, TLS và DNS.
10. Rehearsal cutover và xác định rollback owner.

**Trong launch**

1. Deploy bản production.
2. Chuyển DNS/routing theo runbook.
3. Bật redirect permanent.
4. Kiểm tra URL P0/P1 và luồng nghiệp vụ.
5. Kiểm tra canonical, robots và sitemap.
6. Xác minh event và backend transactions.
7. Gửi sitemap mới và dùng Change of Address tool nếu thuộc trường hợp chuyển domain đủ điều kiện.
8. Bật monitoring và trực hypercare.

**Sau launch**

1. Theo dõi uptime, 5xx, redirect và 404.
2. Crawl lại toàn site và so sánh với mapping.
3. Theo dõi Googlebot và URL Inspection.
4. Phân đoạn clicks/impressions theo nhóm trang.
5. So sánh conversion với baseline.
6. Sửa mapping hoặc template có lỗi.
7. Giữ redirect và cập nhật liên kết mình kiểm soát.
8. Đóng dự án khi các tiêu chí ổn định được đáp ứng.

## 45. Ví dụ mapping và kiểm thử

Một đoạn mapping minh họa:

| Old URL | New URL | Kỳ vọng |
|---|---|---|
| /services/seo | /dich-vu/seo/ | 301 đến trang dịch vụ tương đương |
| /blog/seo-basics | /kien-thuc/seo-co-ban/ | 301 đến bài đã chuyển |
| /old-pricing | /bang-gia/ | 301 nếu trang mới giữ nội dung giá tương đương |
| /campaign/expired-offer | Không có đích thay thế | 410 hoặc 404 theo quyết định |
| /category/seo | /kien-thuc/seo/ | Chỉ redirect nếu nội dung được hợp nhất phù hợp |

Test case ví dụ:

| Test | Input | Expected |
|---|---|---|
| R-001 | /services/seo | 301, Location đúng URL mới |
| R-002 | URL đích | 200, canonical tự tham chiếu |
| R-003 | URL cũ không có thay thế | 404/410, không redirect homepage |
| R-004 | Sitemap mới | Chỉ chứa URL chuẩn được duyệt |
| R-005 | Production robots | Không chặn khu vực cần crawl |
| R-006 | Form lead | Event được ghi nhận và lead vào backend |
| R-007 | Trang locale | Hreflang và canonical đúng |
| R-008 | URL P0 | Nội dung, metadata, links và CTA đầy đủ |

## 46. Checklist nghiệm thu trước launch

### Quản trị dự án

- [ ] Scope và loại migration đã được duyệt.
- [ ] Project owner và technical owner đã xác định.
- [ ] RACI hoặc trách nhiệm từng hạng mục rõ.
- [ ] Timeline có rehearsal và thời gian dự phòng.
- [ ] Stakeholder và kênh incident đã sẵn sàng.
- [ ] Tiêu chí go/no-go và rollback đã được thống nhất.

### Baseline và inventory

- [ ] Baseline Search Console đã lưu.
- [ ] Baseline analytics và conversion đã lưu.
- [ ] URL inventory kết hợp crawl, CMS, sitemap và dữ liệu khác.
- [ ] URL quan trọng được đánh dấu ưu tiên.
- [ ] Backlinks và landing pages quan trọng đã rà soát.
- [ ] Quyết định keep/move/merge/remove đã được duyệt.

### URL và redirect

- [ ] URL mapping không còn URL P0/P1 chưa quyết định.
- [ ] Mỗi redirect có đích tương đương.
- [ ] Redirect permanent đúng loại.
- [ ] Không có loop.
- [ ] Không có chain ngoài thiết kế.
- [ ] URL đích trả 200.
- [ ] URL không có thay thế trả status phù hợp.
- [ ] Query parameters được xử lý đúng.
- [ ] Host và protocol variants nhất quán.

### Nội dung và technical SEO

- [ ] Nội dung chính và metadata đã được so sánh.
- [ ] Title/H1 quan trọng không bị mất.
- [ ] Canonical trỏ đúng host và path.
- [ ] Robots/noindex production đúng.
- [ ] Sitemap mới chỉ chứa URL chuẩn.
- [ ] Hreflang và locale mapping đúng.
- [ ] Internal links và breadcrumbs trỏ đến URL mới.
- [ ] Structured data không còn URL cũ.
- [ ] Ảnh, file tải xuống và media hoạt động.
- [ ] 404/500 và soft 404 được kiểm tra.

### Hạ tầng và trải nghiệm

- [ ] DNS và TTL được chuẩn bị.
- [ ] TLS certificate hợp lệ.
- [ ] CDN/origin/cache rules được kiểm tra.
- [ ] Uptime và server capacity sẵn sàng.
- [ ] Mobile và responsive được kiểm tra.
- [ ] Core Web Vitals và accessibility đã được đánh giá.
- [ ] Login, search, forms, checkout và API hoạt động.

### Analytics và vận hành

- [ ] Analytics tag và consent hoạt động.
- [ ] Cross-domain tracking được xác minh nếu cần.
- [ ] Conversion events được kiểm tra với backend.
- [ ] Dashboard migration đã sẵn sàng.
- [ ] On-call và incident severity đã xác định.
- [ ] Rollback/recovery đã được review hoặc rehearsal.
- [ ] Người trực sau launch và thời gian hypercare đã xác nhận.

## 47. Checklist theo dõi sau launch

### 0–48 giờ

- [ ] Homepage và URL P0/P1 trả status đúng.
- [ ] DNS, TLS, uptime và server errors ổn định.
- [ ] Redirect không loop và đích trả 200.
- [ ] Không có noindex hoặc robots block ngoài ý muốn.
- [ ] Canonical production đúng host.
- [ ] Sitemap mới fetch được.
- [ ] Form, checkout, signup và phone click hoạt động.
- [ ] Analytics events và backend records khớp.
- [ ] Crawl lại nhóm URL quan trọng.
- [ ] Incident được ghi nhận và phân công.

### Ngày 3–14

- [ ] Crawl coverage và Googlebot logs được xem xét.
- [ ] URL Inspection được dùng cho URL quan trọng.
- [ ] Trang mới được khám phá và index theo thời gian.
- [ ] 404/soft 404 và redirect errors được rà soát.
- [ ] Clicks/impressions được phân đoạn theo page type.
- [ ] Conversion được so sánh với baseline.
- [ ] Internal links cũ và backlink quan trọng được rà soát.
- [ ] Các lỗi template hoặc locale được xử lý.

### Tuần 3–8 và giai đoạn ổn định

- [ ] Xu hướng query và landing page được đánh giá.
- [ ] Nhóm URL có hiệu suất giảm được chẩn đoán.
- [ ] Backlinks trỏ URL cũ vẫn được phục vụ bằng redirect.
- [ ] Redirect rules tiếp tục được duy trì.
- [ ] Nội dung và metadata thiếu được cập nhật.
- [ ] Performance field data được xem xét khi đủ mẫu.
- [ ] Conversion và chất lượng lead được đánh giá.
- [ ] Báo cáo hậu migration và bài học kinh nghiệm được hoàn tất.

## 48. Mẫu báo cáo trạng thái migration

Một báo cáo ngắn nên có:

| Trường | Ví dụ |
|---|---|
| Project | Website migration Q3 |
| Reporting window | 7 ngày sau launch |
| Overall status | Green / Amber / Red |
| URLs inventoried | Số URL đã phân loại |
| Redirect coverage | Số URL đã kiểm tra / cần redirect |
| Redirect defects | Loop, chain, wrong target |
| Crawl/index issues | Số URL và nhóm lỗi |
| Organic trend | Clicks/impressions theo page type |
| Business trend | Leads/orders/revenue |
| Analytics health | Event coverage và tracking gaps |
| Top incidents | Severity, owner, ETA |
| Decisions needed | Go/no-go hoặc ưu tiên |
| Next actions | Công việc, owner, deadline |

Mọi con số trong báo cáo cần có nguồn và khoảng thời gian. Ghi rõ dữ liệu Search Console có thể trễ và dữ liệu analytics phụ thuộc consent hoặc cấu hình tracking.

## 49. Bài tập thực hành: lập kế hoạch migration

Dùng tình huống giả định sau:

Một website nội dung và dịch vụ có 1.200 URL đang hoạt động. Doanh nghiệp chuyển sang domain mới và CMS mới. Một số danh mục được đổi tên; 40 bài viết cũ sẽ được hợp nhất thành 15 hướng dẫn mới; 12 landing pages dịch vụ phải giữ nguyên intent; website có hai ngôn ngữ. Hệ thống form tiếp tục gửi lead vào CRM hiện tại.

Hãy thực hiện:

**Phần A — Scope và baseline**

1. Liệt kê các thay đổi trong phạm vi.
2. Xác định stakeholder và owner.
3. Chọn baseline SEO, analytics và business.
4. Xác định các nguồn URL inventory.
5. Chọn nhóm URL P0/P1.

**Phần B — Mapping**

1. Xây bảng old URL, new URL, decision và reason.
2. Xác định 12 landing pages cần giữ intent.
3. Mapping 40 bài cũ vào 15 hướng dẫn mới.
4. Xác định bài không có đích thay thế.
5. Đặt quy tắc redirect và test cases.

**Phần C — Technical QA**

1. Kiểm tra canonical, robots, sitemap và hreflang.
2. Kiểm tra staging access và noindex.
3. Kiểm tra internal links, breadcrumbs và structured data.
4. Kiểm tra forms, CRM và analytics.
5. Kiểm tra DNS, TLS và CDN.

**Phần D — Launch và monitoring**

1. Lập timeline cutover.
2. Đặt go/no-go criteria.
3. Xây checklist smoke test.
4. Xác định dashboard 0–48 giờ, ngày 3–14 và tuần 3–8.
5. Viết tiêu chí sửa nóng và rollback.
6. Nêu người chịu trách nhiệm từng incident.

Không giả định traffic hoặc ranking sẽ giữ nguyên. Mục tiêu là tạo quy trình có bằng chứng, kiểm tra được và có người chịu trách nhiệm.

## 50. Rubric đánh giá kế hoạch migration

Có thể dùng thang 100 điểm:

| Tiêu chí | Điểm | Bằng chứng |
|---|---:|---|
| Scope, mục tiêu và governance | 10 | Charter, stakeholder, owner, timeline |
| Baseline và inventory | 15 | Snapshot, URL list, priority |
| URL mapping và redirect | 20 | Mapping có lý do, test coverage |
| Technical SEO | 20 | Canonical, robots, sitemap, hreflang, links |
| QA và cutover | 15 | Test cases, evidence, go/no-go |
| Monitoring và incident response | 15 | Dashboard, severity, rollback |
| Data integrity và analytics | 5 | CRM, event validation, data sync |

Một kế hoạch đạt yêu cầu phải cho phép người khác thực hiện và nghiệm thu mà không cần suy đoán. Những mục chưa biết cần được ghi thành dependency hoặc blocker, không tự điền giả định.

## 51. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ crawl website một lần | Bỏ sót URL từ CMS, analytics hoặc backlinks | Kết hợp nhiều nguồn |
| Redirect mọi URL về homepage | Mất quan hệ nội dung và trải nghiệm | Mapping đến trang tương đương |
| Chỉ test homepage | Lỗi ở template hoặc locale bị bỏ sót | Test theo page type và URL ưu tiên |
| Launch khi staging còn noindex/robots sai | Trang mới không được crawl/index đúng | Có production config gate |
| Quên canonical cũ | Tín hiệu trỏ sai URL | Crawl và validate canonical |
| Sitemap vẫn chứa URL cũ | Google nhận danh sách URL không đúng | Sinh sitemap mới từ URL chuẩn |
| Không cập nhật internal links | Người dùng và crawler đi qua redirect | Sửa link nguồn |
| Không lưu baseline | Không xác định được mức thay đổi | Snapshot trước migration |
| Chỉ xem Search Console trong vài giờ đầu | Kết luận sớm khi dữ liệu còn trễ | Kết hợp logs, crawl, analytics và backend |
| Rollback database không có kế hoạch | Mất giao dịch mới | Thiết kế data recovery riêng |
| Gỡ redirect quá sớm | Backlinks và người dùng gặp URL cũ | Duy trì redirect lâu dài |
| Không có người trực | Incident kéo dài | Lập on-call và severity trước launch |

## 52. Đóng dự án và cải tiến quy trình

Chỉ đóng dự án khi:

- Các blocker đã xử lý hoặc được chấp nhận bằng quyết định có owner.
- Redirect coverage và technical checks đạt tiêu chí.
- Business flows và analytics hoạt động.
- Monitoring đã chuyển từ hypercare sang vận hành bình thường.
- Các lỗi còn lại có backlog, mức độ ưu tiên và deadline.
- Tài liệu mapping, runbook và dashboard được lưu ở nơi đội vận hành truy cập.
- Stakeholder nhận báo cáo hậu migration.
- Các bài học được đưa vào checklist cho lần triển khai tiếp theo.

Giữ URL mapping và redirect rules như tài liệu vận hành lâu dài. Một năm sau, đội ngũ vẫn có thể cần hiểu tại sao URL cũ được chuyển đến URL hiện tại.

## 53. Kết luận

Một migration thành công cần được quản trị như dự án thay đổi có rủi ro, không chỉ là thao tác deploy. Bắt đầu bằng scope, owner và baseline; thu thập URL từ nhiều nguồn; phân loại keep, move, merge và remove; lập mapping đến trang tương đương; kiểm tra redirect, canonical, robots, sitemap, hreflang, nội dung, analytics và hạ tầng trên staging. Chỉ launch khi tiêu chí go/no-go đạt và có người trực xử lý. Sau launch, theo dõi availability, crawl, index, redirect, traffic, conversion và dữ liệu nghiệp vụ theo các khoảng thời gian đã định. Khi có sự cố, khoanh vùng theo bằng chứng và chọn sửa nóng hoặc rollback theo runbook đã chuẩn bị. Quản lý migration tốt không hứa hẹn biến động bằng không; nó giúp đội dự án biết điều gì phải đúng, phát hiện điều gì sai và khôi phục hoạt động có kiểm soát.

## Tài liệu tham khảo chính thức

- [Google Search Central – Site moves with URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes): quy trình chuyển website khi URL thay đổi.
- [Google Search Central – Site moves with no URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-no-url-changes): các lưu ý khi đổi hạ tầng nhưng giữ URL.
- [Google Search Central – Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/redirects): cách Google xử lý redirect và lựa chọn redirect.
- [Google Search Central – How to specify a canonical URL](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): hợp nhất URL trùng lặp và canonical.
- [Google Search Central – Introduction to robots.txt](https://developers.google.com/search/docs/crawling-indexing/robots/intro): kiểm soát crawl bằng robots.txt.
- [Google Search Central – Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap): xây dựng và gửi sitemap.
- [Google Search Central – Managing multi-regional and multilingual sites](https://developers.google.com/search/docs/specialty/international/managing-multi-regional-sites): URL locale và hreflang.
- [Google Search Console Help – Change of Address tool](https://support.google.com/webmasters/answer/9370220): sử dụng công cụ Change of Address trong trường hợp chuyển site phù hợp.
- [Google Search Console Help – URL Inspection tool](https://support.google.com/webmasters/answer/9012289): kiểm tra cách Google nhìn nhận URL.

*Các ngưỡng ưu tiên, severity, thời gian hypercare và số liệu tình huống là ví dụ để học tập. Hãy điều chỉnh theo quy mô website, yêu cầu kinh doanh, khả năng trực vận hành và dữ liệu thực tế. Việc gửi sitemap hoặc dùng redirect không bảo đảm Google sẽ lập chỉ mục hay giữ nguyên thứ hạng của mọi URL.*
