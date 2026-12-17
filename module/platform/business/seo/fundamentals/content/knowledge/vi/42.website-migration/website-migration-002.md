# Lập danh sách URL, nội dung, liên kết và dữ liệu nền trước chuyển đổi

Di chuyển website có thể thay đổi domain, cấu trúc URL, CMS, nền tảng thương mại điện tử, giao diện, hệ thống hosting hoặc cách render nội dung. Dù mục tiêu là cải thiện hiệu năng và trải nghiệm, một migration thiếu chuẩn bị có thể làm mất URL đang có giá trị tìm kiếm, bỏ sót trang quan trọng, đứt liên kết nội bộ, mất nội dung, thay đổi canonical hoặc khiến đội ngũ không còn dữ liệu đủ tốt để đánh giá kết quả sau chuyển đổi.

Trước khi thay đổi hệ thống, cần tạo một **bản kiểm kê có thể đối chiếu** gồm URL hiện tại, nội dung, liên kết, trạng thái kỹ thuật và dữ liệu hiệu suất nền. Bản kiểm kê này là cơ sở để quyết định trang nào được giữ, cập nhật, hợp nhất, chuyển hướng hoặc loại bỏ; xây dựng bản đồ URL cũ sang URL mới; xác định các liên kết cần sửa; và so sánh hiệu quả trước/sau migration.

Bài học này hướng dẫn cách thu thập và chuẩn hóa inventory, đánh giá giá trị của từng URL, kiểm kê nội dung và liên kết, lưu dữ liệu SEO và kinh doanh làm baseline, thiết kế mapping, kiểm tra tính đầy đủ và chốt snapshot trước khi chuyển đổi. Phạm vi tập trung vào công việc chuẩn bị trước migration để đội SEO, nội dung, kỹ thuật và chủ sở hữu nghiệp vụ cùng sử dụng một nguồn dữ liệu thống nhất.

## 1. Xác định phạm vi migration và mục tiêu kiểm kê

Trước khi thu thập dữ liệu, cần hiểu migration sẽ thay đổi phần nào của website. Phạm vi ảnh hưởng quyết định nguồn dữ liệu cần lấy, cách phân loại URL và những chỉ số cần lưu.

### Các loại migration thường gặp

| Loại chuyển đổi | Ví dụ | Rủi ro SEO cần chuẩn bị |
|---|---|---|
| Đổi domain | example-old.com sang example-new.com | URL mới, redirect, xác minh Search Console, liên kết và tín hiệu domain |
| Đổi giao thức hoặc host | HTTP sang HTTPS, www sang non-www | Chuẩn hóa URL, redirect, canonical, sitemap |
| Đổi cấu trúc URL | /category/a/ sang /shop/a/ | Mapping URL, redirect, internal links, canonical |
| Đổi CMS | Hệ thống CMS cũ sang CMS mới | Mất nội dung, metadata, schema, URL hoặc chức năng render |
| Đổi nền tảng thương mại điện tử | Nền tảng cửa hàng cũ sang nền tảng mới | Product ID, biến thể, danh mục, bộ lọc, tồn kho, URL sản phẩm |
| Thiết kế lại website | Thay template, navigation và bố cục | Nội dung, heading, liên kết, rendering và trải nghiệm |
| Hợp nhất nhiều website | Nhiều domain về một domain chính | Mapping nội dung, quyết định hợp nhất, redirect và phân bổ tín hiệu |
| Tách website hoặc thị trường | Một site thành nhiều site theo ngôn ngữ/khu vực | Phân chia URL, hreflang, canonical và dữ liệu thị trường |

Một dự án có thể kết hợp nhiều loại. Ví dụ, đổi CMS cùng lúc với đổi domain và cấu trúc URL tạo ra nhiều điểm cần kiểm soát hơn một lần đổi giao diện đơn thuần. Hãy ghi rõ những gì thay đổi và những gì được giữ nguyên.

### Xác định mục tiêu kiểm kê

Inventory cần trả lời được các câu hỏi:

1. Hiện có những URL nào và URL nào có thể được tìm thấy từ nhiều nguồn?
2. URL nào cần tiếp tục tồn tại và có giá trị tìm kiếm hoặc kinh doanh?
3. Nội dung, metadata, media và dữ liệu có cấu trúc nào cần được bảo toàn?
4. Liên kết nội bộ và liên kết từ website bên ngoài đang trỏ đến đâu?
5. URL cũ sẽ được giữ, đổi, hợp nhất, chuyển hướng hay loại bỏ?
6. Hiệu suất SEO và kinh doanh trước migration đang ở mức nào?
7. Sau migration, dùng dữ liệu nào để xác minh không bỏ sót trang và đánh giá biến động?

### Xác định người sở hữu dữ liệu

| Nhóm | Trách nhiệm |
|---|---|
| SEO | Xác định URL cần index, giá trị tìm kiếm, canonical, redirect và baseline |
| Nội dung | Kiểm tra nội dung, metadata, media, tác giả và quyết định biên tập |
| Kỹ thuật | Crawl, export URL, trạng thái HTTP, routing, CMS và mapping |
| Analytics / Data | Lưu clicks, sessions, conversions, doanh thu và định nghĩa metric |
| Marketing | Cung cấp chiến dịch, landing page và tài sản đang hoạt động |
| Sản phẩm / Kinh doanh | Xác nhận sản phẩm, dịch vụ, danh mục và trạng thái kinh doanh |
| Quản lý dự án | Chốt phạm vi, deadline, phiên bản dữ liệu và phê duyệt |

Một URL có thể thuộc nhiều nhóm. Cần có một người chịu trách nhiệm cuối cùng cho quyết định của URL đó để tránh bỏ sót hoặc xử lý mâu thuẫn.

## 2. Thu thập URL từ nhiều nguồn

Không nên chỉ lấy danh sách URL từ sitemap. Sitemap có thể thiếu URL đang nhận traffic, chứa URL cũ hoặc không phản ánh hết các trang có liên kết từ bên ngoài. Cần kết hợp nhiều nguồn để xây dựng tập URL toàn diện.

### Các nguồn URL cần thu thập

| Nguồn | URL có thể tìm thấy | Điểm cần lưu ý |
|---|---|---|
| Crawl toàn website | URL có thể truy cập qua liên kết nội bộ | Phụ thuộc cấu hình crawl, JavaScript và giới hạn crawl |
| XML sitemap | URL website khai báo muốn khám phá | Có thể thiếu URL hoặc chứa URL không chuẩn |
| Google Search Console | URL có impressions/clicks hoặc được báo cáo | Dữ liệu có giới hạn và độ trễ; không phải danh sách đầy đủ mọi URL |
| Google Analytics | Landing page từng nhận traffic | Cần chuẩn hóa path, query parameters và phân loại nguồn |
| CMS export | Bài viết, trang, sản phẩm và bản ghi nội dung | Có thể chứa draft, trang ẩn hoặc URL chưa xuất bản |
| Server logs | URL bot và người dùng thực sự yêu cầu | Cần lọc request hợp lệ, bot giả mạo và tài nguyên tĩnh |
| Backlink tools | URL đích từng nhận liên kết bên ngoài | Dữ liệu bên thứ ba có thể thiếu hoặc cũ |
| Danh mục sản phẩm / dịch vụ | URL gắn với mã sản phẩm và trạng thái kinh doanh | Cần nối với URL hiện tại và tình trạng còn bán |
| Redirect list | URL cũ đã chuyển hướng | Cần kiểm tra đích cuối và redirect chain |
| Search nội bộ / feed | URL hoặc thực thể được hệ thống tham chiếu | Có thể chứa URL tham số hoặc URL không index |

### Dùng nhiều nguồn để tăng độ bao phủ

Một quy trình thu thập cơ bản:

1. Crawl website hiện tại từ trang chủ, navigation và các trang hub.
2. Xuất toàn bộ sitemap index và các sitemap con.
3. Xuất trang và query từ Search Console trong khoảng thời gian đủ dài.
4. Xuất landing page từ Analytics với các metric cần thiết.
5. Lấy danh sách nội dung và sản phẩm từ CMS.
6. Lấy log máy chủ trong khoảng thời gian đại diện nếu có thể.
7. Thu thập URL đích của backlink từ công cụ phù hợp.
8. Gộp các danh sách vào một tập inventory, giữ lại nguồn xuất hiện của từng URL.

Không xóa URL chỉ vì nó không xuất hiện trong crawl hoặc sitemap. Một URL cũ có thể không còn liên kết nội bộ nhưng vẫn có backlink hoặc traffic. Một trang có thể không nhận traffic trong kỳ gần đây nhưng vẫn là trang pháp lý, hỗ trợ khách hàng hoặc trang chiến lược cần duy trì.

### Chọn cửa sổ dữ liệu

Cửa sổ thu thập cần đủ để bao quát mùa vụ và chu kỳ kinh doanh. Với website có mùa vụ, nên lưu cả kỳ gần đây và cùng kỳ năm trước nếu dữ liệu sẵn có. Với trang mới, cần ghi rõ thời gian tồn tại ngắn để tránh so sánh không công bằng.

Ghi lại:

- Ngày bắt đầu và kết thúc của mỗi nguồn.
- Múi giờ.
- Property hoặc view được dùng.
- Bộ lọc quốc gia, thiết bị và loại tìm kiếm.
- Ngày xuất dữ liệu.
- Các giới hạn hoặc mẫu bị thiếu.

Không giả định mọi nguồn có cùng thời gian lưu trữ, độ trễ hoặc mức chi tiết. Hãy lưu metadata để người dùng sau này biết dữ liệu nào có thể so sánh trực tiếp.

## 3. Chuẩn hóa và hợp nhất danh sách URL

Khi gộp dữ liệu, một trang có thể xuất hiện dưới nhiều biến thể. Nếu không chuẩn hóa, inventory sẽ đếm trùng hoặc gán traffic và backlink sai URL.

### Các biến thể phổ biến

- HTTP và HTTPS.
- www và non-www.
- Có hoặc không có dấu gạch chéo cuối.
- Chữ hoa và chữ thường trong path.
- URL có query parameters.
- URL có tracking parameters như UTM.
- Fragment sau dấu #.
- URL có ký tự được encode và decode.
- Trang phân trang hoặc bộ lọc.
- URL redirect sang một địa chỉ khác.
- URL có canonical trỏ đến một địa chỉ khác.

### Quy tắc chuẩn hóa

Cần xác định quy tắc theo hành vi thực tế của website và server, không tự động xóa mọi phần khác nhau trong URL.

| Thành phần | Cách xử lý trong inventory |
|---|---|
| Scheme và host | Lưu URL gốc và host chuẩn dự kiến |
| Path | Giữ đúng phân biệt chữ hoa/thường nếu server phân biệt |
| Trailing slash | Chuẩn hóa theo quy tắc routing thực tế |
| Tracking parameters | Có thể tách khỏi URL nội dung, nhưng giữ bản gốc để truy vết |
| Filter/sort parameters | Xác định URL có giá trị độc lập hay canonical về trang khác |
| Pagination | Xác định chính sách index và vai trò trong khám phá nội dung |
| Fragment | Không coi fragment là một URL tài liệu độc lập trong đa số trường hợp |
| Redirect | Giữ URL nguồn và ghi đích cuối cùng, không xóa lịch sử |
| Canonical | Lưu riêng URL khai báo và URL chuẩn được chọn nếu có dữ liệu |

Không loại bỏ query parameter một cách máy móc. Một số tham số có thể tạo trang nội dung thực sự khác nhau, ví dụ mã ngôn ngữ, mã sản phẩm hoặc trạng thái cấu hình. Ngược lại, tham số tracking thường không tạo nội dung mới.

### Giữ cả URL gốc và URL chuẩn hóa

Nên lưu ít nhất ba trường:

- **source_url:** URL đúng như xuất hiện trong nguồn dữ liệu.
- **normalized_url:** URL sau quy tắc chuẩn hóa nội bộ.
- **canonical_url:** URL canonical khai báo hoặc được xác định là đại diện.

Không ghi đè URL gốc. Khi có tranh chấp hoặc cần điều tra redirect, dữ liệu nguyên bản giúp truy ngược nguồn.

### Hợp nhất nhưng không làm mất nguồn

Nếu một URL xuất hiện trong Search Console, Analytics, sitemap và backlink tool, hãy giữ thông tin tất cả nguồn. Điều này giúp xác định độ tin cậy và giải thích vì sao URL được đưa vào inventory.

Một cấu trúc có thể lưu danh sách nguồn trong trường riêng hoặc bảng quan hệ:

| URL chuẩn | Nguồn phát hiện |
|---|---|
| /category/laptop/ | Crawl, sitemap, Search Console, Analytics |
| /old-guide/ | Search Console, backlink tool, server log |
| /product/model-a?color=blue | CMS, crawl, Analytics |
| /campaign/summer/ | Analytics, marketing campaign, backlink |

Không dùng một nguồn làm tiêu chí duy nhất để loại bỏ URL.

## 4. Lưu trạng thái kỹ thuật của từng URL

Inventory không chỉ là danh sách địa chỉ. Cần ghi trạng thái hiện tại để sau migration có thể phát hiện URL nào thay đổi ngoài dự kiến.

### Các trường kỹ thuật quan trọng

| Trường | Ý nghĩa |
|---|---|
| HTTP status | Mã phản hồi hiện tại |
| Final URL | URL cuối sau redirect |
| Redirect chain | Các bước chuyển hướng nếu có |
| Indexability | URL có được phép index theo cấu hình hiện tại không |
| Meta robots | Chỉ thị robots trong HTML |
| X-Robots-Tag | Chỉ thị index trong HTTP header |
| Robots.txt status | Bot có được phép crawl URL không |
| Canonical declared | Canonical khai báo trên trang |
| Google-selected canonical | URL Google chọn nếu Search Console cung cấp |
| Sitemap membership | URL có trong sitemap nào |
| Crawl depth | Số bước liên kết từ điểm bắt đầu crawl |
| Internal inlinks | Số và nguồn liên kết nội bộ |
| Last crawl | Ngày crawl gần nhất nếu có dữ liệu |
| Render status | Nội dung chính có xuất hiện sau render không |

### Phân biệt trạng thái mong đợi và trạng thái thực tế

Một trang có noindex không nhất thiết là lỗi. Trang tìm kiếm nội bộ hoặc URL tham số có thể được chủ động loại khỏi chỉ mục. Vì vậy, lưu hai trường:

- **expected_indexability:** indexable hoặc intentionally excluded.
- **observed_indexability:** trạng thái phát hiện từ crawl hoặc Search Console.

Sự khác biệt giữa hai trường tạo ra danh sách cần điều tra. Tương tự, lưu canonical mong đợi và canonical thực tế để tránh coi mọi canonical khác tự tham chiếu là lỗi.

### Ghi nhận thời điểm và công cụ

Mỗi trạng thái kỹ thuật có thể thay đổi. Lưu checked_at, nguồn kiểm tra và phiên bản crawler hoặc cấu hình crawl. Không dùng dữ liệu crawl cũ để khẳng định trạng thái hiện tại.

Nếu có nhiều lần crawl, nên lưu snapshot theo thời gian hoặc giữ lịch sử thay đổi để so sánh trước/sau. Tránh ghi đè dữ liệu cũ khi chưa lưu bản snapshot.

## 5. Kiểm kê nội dung và tài sản trên trang

Migration thường là cơ hội hợp nhất hoặc cải thiện nội dung. Tuy nhiên, nếu chỉ chuyển phần văn bản chính mà bỏ metadata, media, cấu trúc nội dung hoặc dữ liệu nghiệp vụ, trang mới có thể mất giá trị tìm kiếm và trải nghiệm.

### Những thành phần cần kiểm kê

| Thành phần | Trường cần lưu | Lý do |
|---|---|---|
| Nội dung chính | Content ID, body, trạng thái xuất bản | Bảo toàn thông tin và mapping |
| Title | SEO title hiện tại | Theo dõi snippet và chủ đề |
| Meta description | Mô tả hiện tại | Giữ dữ liệu tham chiếu và nội dung hiển thị |
| H1 / heading | Cấu trúc heading | Đối chiếu cấu trúc và nội dung |
| Tác giả | Tác giả, thông tin chuyên môn nếu có | Bảo toàn attribution và ngữ cảnh |
| Ngày xuất bản/cập nhật | Ngày gốc và ngày sửa | Giữ lịch sử nội dung |
| Hình ảnh | URL, tên file, alt, caption | Tránh mất media và ngữ cảnh |
| Video / tài liệu | URL, loại file, caption hoặc transcript | Bảo toàn tài nguyên hữu ích |
| Structured data | Loại schema và dữ liệu | Đối chiếu markup sau chuyển đổi |
| Ngôn ngữ | Language, locale, hreflang | Bảo toàn phiên bản thị trường |
| Taxonomy | Category, tag, parent ID | Duy trì cấu trúc và quan hệ nội dung |
| CTA / form | Loại hành động và đích gửi | Bảo toàn chuyển đổi |
| Trạng thái nghiệp vụ | Active, discontinued, archived... | Quyết định giữ, cập nhật hoặc loại bỏ |

### Đánh giá giá trị nội dung

Không nên giữ hoặc xóa nội dung chỉ dựa trên số lượt truy cập. Hãy kết hợp:

- Clicks và impressions từ tìm kiếm.
- Organic sessions và conversions.
- Backlinks và referring domains.
- Vai trò trong internal linking.
- Mức độ phù hợp với sản phẩm/dịch vụ hiện tại.
- Tính chính xác, độ mới và khả năng đáp ứng search intent.
- Giá trị pháp lý, hỗ trợ, thương hiệu hoặc khách hàng.
- Mức độ trùng lặp với trang khác.

Có thể dùng các quyết định nội dung sau:

| Quyết định | Khi phù hợp | Hành động migration |
|---|---|---|
| Keep | Nội dung còn chính xác và có giá trị | Chuyển nguyên trạng, kiểm tra render và metadata |
| Update | Nội dung có giá trị nhưng cần bổ sung/sửa | Chuyển và cập nhật theo kế hoạch |
| Consolidate | Nhiều trang cùng ý định, nội dung trùng hoặc bổ trợ nhau | Hợp nhất thành trang đích phù hợp và mapping các URL nguồn |
| Redirect | URL cũ được thay bằng trang tương đương | Chuyển hướng đến đích liên quan |
| Retire | Không còn nhu cầu hoặc giá trị và không có đích thay thế phù hợp | Xử lý mã phản hồi theo chính sách, không redirect hàng loạt về trang chủ |

Không nên redirect mọi URL đã xóa về homepage. Redirect chỉ hợp lý khi có trang thay thế phù hợp về nội dung và mục đích. Nếu không có thay thế, có thể trả 404 hoặc 410 theo quyết định nghiệp vụ và chính sách website.

### Bảo toàn nội dung có cấu trúc

Một trang sản phẩm có thể chứa tên, mã SKU, giá, tình trạng còn hàng, biến thể, đánh giá và thông số. Một trang dịch vụ có thể chứa khu vực phục vụ, điều kiện, bảng giá và form. Inventory cần ghi các trường quan trọng để xác nhận dữ liệu sau migration không bị thiếu hoặc sai.

Với structured data, lưu loại schema, các thuộc tính quan trọng và mối quan hệ với nội dung hiển thị. Không chỉ lưu JSON-LD rồi coi như hoàn tất; sau migration, markup cần tiếp tục phản ánh chính xác nội dung người dùng nhìn thấy.

## 6. Kiểm kê liên kết nội bộ

Internal links giúp người dùng và crawler khám phá trang, hiểu quan hệ chủ đề và điều hướng qua website. Migration có thể làm liên kết hỏng nếu URL đích đổi, cấu trúc navigation thay đổi hoặc module liên kết không được chuyển.

### Những loại liên kết cần ghi nhận

- Navigation chính và menu phụ.
- Breadcrumb.
- Liên kết trong nội dung.
- Module bài viết liên quan.
- Liên kết danh mục cha/con.
- Liên kết sản phẩm liên quan.
- Footer và khu vực hỗ trợ.
- CTA dẫn đến form, giỏ hàng hoặc trang liên hệ.
- Liên kết từ landing page chiến dịch.
- Liên kết trong sitemap HTML nếu có.

### Trường dữ liệu cho internal link

| Trường | Ý nghĩa |
|---|---|
| Source URL | Trang đặt liên kết |
| Destination URL | URL đích hiện tại |
| Anchor text | Văn bản neo |
| Link location | Navigation, body, breadcrumb, footer... |
| Follow attribute | rel và các thuộc tính liên quan |
| Link type | HTML link, button, script hoặc thành phần khác |
| Destination status | HTTP status của URL đích |
| Destination canonical | URL chuẩn của đích |
| Priority | Mức độ quan trọng của liên kết |
| New destination | URL đích sau migration |

Không chỉ đếm tổng số liên kết. Một liên kết từ trang hub hoặc navigation có thể quan trọng hơn nhiều liên kết từ trang ít được truy cập. Cần lưu vị trí và ngữ cảnh của liên kết.

### Xác định liên kết cần cập nhật

Sau khi có URL mapping, tạo danh sách liên kết nội bộ cần thay đổi:

- Link đang trỏ đến URL cũ có redirect.
- Link trỏ đến URL 404 hoặc trang bị loại bỏ.
- Link trỏ đến URL tham số không chuẩn.
- Breadcrumb còn dùng slug cũ.
- Module liên quan dẫn đến trang không còn phù hợp.
- Link từ trang quan trọng đến trang đích mới chưa được cập nhật.

Dù redirect giúp chuyển người dùng và bot, internal links nên trỏ thẳng đến URL mới để giảm redirect chain và duy trì cấu trúc rõ ràng.

### Giữ quan hệ phân cấp

Nếu migration thay đổi taxonomy, cần lưu parent_category, child_category, content_cluster hoặc quan hệ tương đương. Không chỉ mapping từng URL riêng lẻ mà bỏ qua cấu trúc. Ví dụ, trang danh mục cha được đổi URL nhưng breadcrumb và menu của hàng trăm trang con vẫn trỏ đến địa chỉ cũ.

## 7. Kiểm kê backlink và liên kết bên ngoài

Backlink là nguồn giới thiệu người dùng và tín hiệu liên kết bên ngoài. Một URL cũ có thể không còn traffic trong Analytics nhưng vẫn có liên kết từ báo chí, đối tác, cộng đồng hoặc website chuyên ngành.

### Dữ liệu backlink nên lưu

- URL đích trên website hiện tại.
- Domain nguồn và URL trang nguồn.
- Anchor text.
- Loại liên kết nếu công cụ cung cấp.
- Trạng thái URL nguồn và URL đích.
- Ngày phát hiện hoặc lần cập nhật gần nhất.
- Chỉ số chất lượng do công cụ cung cấp, nếu dùng.
- Trang đích sau migration.
- Trạng thái redirect dự kiến.
- Mức độ ưu tiên xử lý.

Không coi các chỉ số authority do công cụ bên thứ ba cung cấp là điểm đánh giá chính thức của Google. Dùng chúng như tín hiệu tham khảo để sắp xếp công việc.

### Ưu tiên backlink quan trọng

Ưu tiên kiểm tra các URL có:

- Backlink từ nguồn có liên quan đến lĩnh vực.
- Liên kết từ trang báo, tổ chức, đối tác hoặc tài nguyên chuyên môn.
- Nhiều referring domains độc lập.
- Anchor text mô tả thương hiệu, sản phẩm hoặc chủ đề.
- Traffic giới thiệu thực tế.
- Giá trị kinh doanh hoặc thương hiệu.

Nếu URL đích đổi, redirect từ URL cũ đến trang mới tương đương. Với backlink quan trọng từ đối tác có thể liên hệ, cân nhắc yêu cầu cập nhật trực tiếp URL đích sau khi migration ổn định. Không yêu cầu thay mọi backlink khi redirect đã xử lý tốt và chi phí liên hệ không tương xứng.

### Phân biệt backlink và internal link

Internal links do website kiểm soát, có thể cập nhật trực tiếp trong CMS hoặc template. Backlinks nằm trên website bên ngoài, không thể tự sửa. Vì vậy, inventory cần có trường phân loại nguồn và kế hoạch xử lý khác nhau.

## 8. Xây dựng bản đồ URL cũ sang URL mới

URL mapping là tài liệu liên kết mỗi URL hiện tại với hành động và đích tương ứng sau migration. Đây là một trong những sản phẩm quan trọng nhất của giai đoạn chuẩn bị.

### Các kiểu mapping

| Kiểu mapping | Ví dụ | Hành động |
|---|---|---|
| 1:1 | /old-category/ sang /shop/category/ | Redirect URL cũ đến URL mới tương đương |
| 1:n | Một trang hub cũ được tách thành nhiều trang chủ đề | Chọn trang đích chính phù hợp; dùng internal links và điều hướng để dẫn đến các trang con |
| n:1 | Nhiều bài trùng lặp được hợp nhất | Redirect các URL cũ về trang hợp nhất phù hợp |
| Keep same | URL không đổi | Giữ URL và xác nhận nội dung, canonical, tracking |
| Retire | Trang không còn giá trị và không có đích tương đương | Trả 404/410 theo quyết định |
| New URL | Trang mới được tạo | Kiểm tra indexability, sitemap, internal links và nội dung |

Với mapping 1:n, không redirect mọi URL cũ đến một trang đích chung nếu đích đó không đáp ứng đúng mục đích cũ. Có thể giữ một URL đại diện và dẫn người dùng đến các trang mới bằng liên kết trong nội dung hoặc trang hub.

### Cấu trúc bảng URL mapping

| Trường | Mục đích |
|---|---|
| Old URL | URL hiện tại |
| New URL | URL đích sau migration |
| Action | Keep, 301/308, consolidate, retire, new |
| Content ID | Mã nội dung hoặc thực thể |
| Page type | Loại trang |
| Expected status | HTTP status mong đợi |
| Expected canonical | Canonical dự kiến |
| Indexability | Indexable hoặc intentionally excluded |
| SEO priority | P1, P2, P3 |
| Clicks baseline | Clicks trước migration |
| Conversions baseline | Conversion trước migration |
| Backlinks | Số hoặc mức độ backlink |
| Internal links | Số và nguồn liên kết nội bộ |
| Owner | Người phê duyệt mapping |
| Reason | Lý do chọn hành động |
| Validation | Trạng thái kiểm thử |

Mỗi URL cũ cần có hành động rõ ràng. Không để trống URL đích hoặc hành động cho trang quan trọng. Với URL bị loại, ghi lý do và cách xử lý.

### Nguyên tắc chọn trang đích

Trang đích nên tương đương về chủ đề, nội dung và ý định người dùng. Ví dụ:

- Trang danh mục cũ chuyển đến danh mục mới cùng nhóm sản phẩm.
- Trang sản phẩm cũ chuyển đến sản phẩm thay thế thực sự tương đương nếu sản phẩm ngừng bán.
- Bài hướng dẫn cũ được hợp nhất vào bài mới có nội dung bao phủ nhu cầu tương ứng.
- URL thị trường cũ chuyển đến phiên bản thị trường phù hợp nếu nội dung và ngôn ngữ tương ứng.

Không redirect mọi URL lỗi về trang chủ hoặc một trang danh mục chung. Redirect không liên quan có thể gây trải nghiệm kém và không bảo toàn mục đích của URL nguồn.

### Ưu tiên redirect trực tiếp

Nếu URL cũ A chuyển đến B và B lại chuyển đến C, hãy cập nhật mapping để A chuyển thẳng đến C khi C là đích cuối phù hợp. Tránh chuỗi redirect dài và vòng lặp.

Với nhiều lần migration nối tiếp, cần kiểm tra các redirect cũ đang tồn tại. Một URL từ hai lần chuyển đổi trước có thể đang đi qua nhiều bước trước khi đến URL mới nhất.

## 9. Thu thập dữ liệu hiệu suất nền từ Search Console

Baseline là ảnh chụp hiệu suất trước migration để so sánh với giai đoạn sau chuyển đổi. Search Console cung cấp dữ liệu tìm kiếm hữu ích ở cấp query, page, country, device và search appearance trong phạm vi báo cáo.

### Metric cần lưu

- Clicks.
- Impressions.
- CTR.
- Average position.
- Query và landing page.
- Country.
- Device.
- Search type.
- Search appearance nếu phù hợp.

Nên lưu dữ liệu ở cấp URL và phân đoạn quan trọng. Tổng toàn site giúp nhìn bức tranh chung nhưng không đủ để phát hiện một nhóm trang bị mất traffic.

### Phân tách branded và non-branded

Truy vấn thương hiệu có thể biến động do PR, quảng cáo, mùa vụ hoặc mức độ nhận biết. Tách branded và non-branded giúp hiểu migration có ảnh hưởng đến khả năng thu hút nhu cầu tìm kiếm chung hay không.

Lưu quy tắc phân loại brand terms, bao gồm biến thể tên thương hiệu và lỗi chính tả thường gặp. Không thay đổi danh sách brand giữa kỳ trước và sau mà không ghi nhận.

### Lưu theo nhóm URL

Có thể tổng hợp:

- Trang chủ.
- Danh mục.
- Sản phẩm.
- Bài viết.
- Trang dịch vụ.
- Trang địa điểm.
- Landing page chiến dịch.
- Phiên bản ngôn ngữ hoặc thị trường.

Nếu cấu trúc URL thay đổi sau migration, nhóm trang nên dựa trên page type hoặc Content ID ổn định, không chỉ dựa vào prefix URL cũ.

### Giới hạn dữ liệu cần ghi

Search Console có thể không hiển thị mọi query, dữ liệu có độ trễ và một số phép tổng hợp có thể khác khi xem theo page hoặc query. Lưu ngày xuất, bộ lọc và phương pháp tổng hợp. Không giả định tổng các hàng query luôn bằng tổng clicks theo page.

## 10. Thu thập dữ liệu nền từ Analytics và hệ thống kinh doanh

Search Console đo hiệu suất trên kết quả tìm kiếm. Để hiểu traffic sau click và kết quả kinh doanh, cần lưu thêm Analytics, CRM và hệ thống đơn hàng.

### Dữ liệu Analytics

- Organic sessions.
- Organic users.
- Landing page.
- Engagement hoặc chỉ số tương tác được tổ chức sử dụng.
- Key events / conversions.
- Revenue nếu có ecommerce.
- Device, country, language và source/medium.
- New vs returning users nếu cần.
- Attribution model và cửa sổ chuyển đổi.

Cần thống nhất cách phân loại organic và quy tắc landing page. Nếu consent, tag hoặc attribution được thay đổi trong migration, hãy ghi lại như một thay đổi đo lường riêng.

### Dữ liệu kinh doanh

| Mô hình | Dữ liệu nên lưu |
|---|---|
| Ecommerce | Đơn hàng, doanh thu, giá trị đơn, hoàn tiền, trạng thái sản phẩm |
| Lead generation | Lead mới, lead hợp lệ, lead đủ điều kiện, cơ hội bán hàng |
| Đặt lịch | Số lịch xác nhận, hủy, hoàn tất |
| Dịch vụ địa phương | Yêu cầu liên hệ, cuộc gọi, đặt chỗ hoặc lượt đến nếu đo được |
| Nội dung trả phí | Đăng ký, thanh toán, gia hạn hoặc hủy |

Gắn dữ liệu với URL hoặc Content ID nếu hệ thống cho phép. Không gửi dữ liệu cá nhân như email, số điện thoại hoặc thông tin nhận dạng vào tham số Analytics.

### Theo dõi conversion theo landing page

Một chuyển đổi có thể xảy ra sau nhiều phiên hoặc nhiều ngày kể từ lần truy cập organic đầu tiên. Vì vậy, ghi rõ mô hình attribution, cửa sổ thời gian và cách gắn conversion với landing page. Không so sánh số liệu trước/sau nếu định nghĩa conversion thay đổi mà không có điều chỉnh hoặc ghi chú.

## 11. Lưu dữ liệu crawl, index và hiệu năng kỹ thuật làm baseline

Dữ liệu hiệu suất cần được bổ sung bằng ảnh chụp kỹ thuật. Nếu sau migration traffic giảm, nhóm cần biết đó là do URL mất index, lỗi crawl, redirect, canonical hay thay đổi nội dung.

### Baseline crawl và index

Lưu:

- Số URL trong từng loại trang.
- Số URL trả 200, 3xx, 4xx, 5xx.
- Số URL indexable và intentionally excluded.
- Canonical declared và canonical được Google chọn nếu có.
- URL trong sitemap.
- URL có noindex hoặc bị robots chặn.
- Redirect chain và redirect target.
- Internal links và crawl depth.
- Các lỗi render hoặc soft 404.
- Last crawl hoặc log crawler nếu có.

Không chỉ lưu số lượng tổng. Giữ danh sách URL cụ thể để sau migration có thể xác định trang nào biến mất hoặc thay đổi trạng thái.

### Baseline hiệu năng

Có thể lưu các chỉ số kỹ thuật phù hợp:

- Core Web Vitals hoặc dữ liệu trải nghiệm người dùng hiện có.
- Tốc độ phản hồi máy chủ.
- Thời gian tải và lỗi tài nguyên.
- Tỷ lệ lỗi HTTP.
- Tỷ lệ trang render thành công.
- Tỷ lệ request bot gặp lỗi nếu log có dữ liệu.

Phân biệt dữ liệu lab và dữ liệu field. Không so sánh kết quả Lighthouse đơn lẻ với dữ liệu trải nghiệm người dùng tổng hợp như thể chúng có cùng phương pháp đo.

### Lưu cấu hình quan trọng

Chụp lại hoặc xuất cấu hình hiện tại của:

- Robots.txt.
- XML sitemap.
- Redirect rules.
- Canonical generation.
- Meta robots và X-Robots-Tag.
- Hreflang.
- Structured data.
- Navigation và breadcrumb.
- Analytics, GTM và consent.
- DNS, CDN, cache và WAF nếu migration có thay đổi hạ tầng.

Không nhất thiết mọi cấu hình đều nằm trong inventory URL. Có thể lưu đường dẫn đến phiên bản cấu hình hoặc mã thay đổi trong trường tham chiếu để truy xuất sau này.

## 12. Xếp hạng URL theo mức độ ưu tiên migration

Khi inventory lớn, không thể xử lý mọi URL cùng mức độ chi tiết. Cần có quy tắc ưu tiên minh bạch.

### Các tiêu chí gợi ý

| Tiêu chí | Dấu hiệu giá trị |
|---|---|
| Traffic organic | Clicks, impressions hoặc sessions cao |
| Chuyển đổi | Đơn hàng, lead hoặc doanh thu |
| Backlinks | Nhiều liên kết chất lượng hoặc nguồn giới thiệu quan trọng |
| Internal links | Trang hub, navigation hoặc liên kết từ nhiều trang |
| Vai trò chiến lược | Trang chủ, danh mục chính, trang dịch vụ cốt lõi |
| Indexability | Trang cần index và đang có trạng thái tốt |
| Rủi ro kỹ thuật | URL phức tạp, redirect cũ, tham số hoặc nhiều biến thể |
| Mức thay đổi | Trang có nội dung, template hoặc URL thay đổi đáng kể |

Có thể tạo điểm ưu tiên nội bộ, nhưng cần công bố cách tính. Ví dụ, điểm có thể kết hợp chuẩn hóa clicks, conversions, backlink và vai trò chiến lược. Không dùng một công thức tùy tiện rồi coi điểm đó là giá trị SEO khách quan.

### Phân tầng P1/P2/P3

- **P1:** trang tạo doanh thu/lead lớn, trang chủ, danh mục chiến lược, URL có backlink quan trọng hoặc có traffic rất cao.
- **P2:** trang có traffic ổn định, nội dung hữu ích, danh mục phụ, sản phẩm quan trọng hoặc bài hỗ trợ.
- **P3:** trang ít traffic và ít vai trò chiến lược, biến thể có thể hợp nhất hoặc trang cần xem xét lại.

P3 không đồng nghĩa có thể xóa tự động. Một trang ít traffic có thể có giá trị pháp lý, hỗ trợ hoặc phục vụ nhóm khách hàng hẹp. Cần người sở hữu nội dung/nghiệp vụ xác nhận.

### Ưu tiên theo rủi ro và giá trị

Một trang traffic thấp nhưng có backlink mạnh có thể cần ưu tiên hơn trang traffic cao nhưng không có giá trị độc lập. Ngược lại, một trang P1 có rủi ro URL mapping cao cần được kiểm tra sớm hơn. Vì vậy, nên xem cả giá trị và rủi ro, không chỉ xếp hạng theo traffic.

## 13. Kiểm tra tính đầy đủ và chất lượng inventory

Trước khi chốt danh sách, cần kiểm tra xem các nguồn đã được hợp nhất đúng và có bỏ sót nhóm URL nào không.

### Các phép kiểm tra

**Đối chiếu sitemap với crawl:** tìm URL có trong sitemap nhưng crawler không tìm thấy, và URL crawler tìm thấy nhưng không nằm trong sitemap.

**Đối chiếu Search Console với inventory:** tìm URL có clicks hoặc impressions nhưng không xuất hiện trong danh sách hiện tại.

**Đối chiếu Analytics với inventory:** tìm landing page từng nhận sessions hoặc conversions nhưng chưa có quyết định xử lý.

**Đối chiếu CMS với crawl:** tìm nội dung đã xuất bản nhưng không crawl được, hoặc URL crawl được nhưng không có bản ghi CMS tương ứng.

**Đối chiếu backlink với mapping:** tìm URL có backlink nhưng chưa có redirect hoặc quyết định giữ/loại rõ ràng.

**Đối chiếu log với inventory:** tìm URL bot hoặc người dùng thường truy cập nhưng chưa có trong danh sách.

### Kiểm tra dữ liệu thiếu và trùng

- URL không có page type.
- URL thiếu canonical mong đợi.
- URL thiếu quyết định migration.
- URL có nhiều mapping đích.
- URL đích bị trùng cho nhiều nguồn không cùng ý định.
- URL có redirect chain hoặc vòng lặp.
- URL không có chủ sở hữu.
- Metric baseline bị rỗng hoặc không rõ nguồn.
- Một nguồn dữ liệu có ngày export không phù hợp.

Một URL không có clicks trong kỳ không có nghĩa là không tồn tại hoặc không quan trọng. Hãy phân biệt giá trị bằng 0 với dữ liệu thiếu. Dùng 0, null hoặc trạng thái “not available” nhất quán, không thay ô trống bằng 0 khi chưa biết dữ liệu có được thu thập hay không.

### Lấy mẫu kiểm tra thủ công

Lấy mẫu theo từng template và nhóm rủi ro:

- Trang có traffic cao.
- Trang có backlink quan trọng.
- Trang nhiều tham số.
- Trang đa ngôn ngữ.
- Trang có redirect.
- Trang có canonical khác URL.
- Trang có nội dung động hoặc JavaScript.
- Trang từng gặp lỗi index.

Kiểm tra mẫu giúp phát hiện lỗi trong logic crawl hoặc export trước khi áp dụng trên toàn bộ inventory.

## 14. Chốt snapshot trước chuyển đổi

Snapshot là phiên bản dữ liệu được đóng băng tại một thời điểm để làm mốc so sánh. Cần xác định rõ khi nào inventory được chốt và thay đổi nào sau thời điểm đó phải được ghi nhận bổ sung.

### Nội dung snapshot

Một snapshot có thể gồm:

1. Danh sách URL hợp nhất và nguồn phát hiện.
2. Trạng thái HTTP, robots, canonical và indexability.
3. Nội dung, metadata, media và Content ID.
4. Internal links và backlink quan trọng.
5. URL mapping dự kiến.
6. Search Console baseline.
7. Analytics và conversion baseline.
8. Dữ liệu đơn hàng/CRM phù hợp.
9. Crawl, log và hiệu năng kỹ thuật.
10. Changelog và các giả định/ngoại lệ.

### Ghi metadata snapshot

| Trường | Ví dụ |
|---|---|
| Snapshot ID | MIG-SEO-BASELINE-01 |
| Captured at | Ngày giờ và múi giờ |
| Website | Domain hoặc property |
| Migration scope | Domain, CMS, URL structure hoặc platform |
| Source coverage | Các nguồn đã lấy |
| Date range | Cửa sổ dữ liệu của từng nguồn |
| Export owner | Người chịu trách nhiệm |
| Inventory version | Phiên bản danh sách URL |
| Mapping version | Phiên bản URL mapping |
| Known gaps | Nguồn thiếu hoặc giới hạn |
| Approval | Người xác nhận snapshot |

Không dùng tên ví dụ làm mã thực tế nếu dự án đã có quy ước riêng. Điều quan trọng là snapshot có thể nhận diện, tái lập và truy xuất.

### Quản lý thay đổi sau snapshot

Nếu nội dung hoặc URL tiếp tục thay đổi trước ngày migration, cập nhật inventory theo phiên bản mới hoặc ghi delta. Không âm thầm ghi đè snapshot ban đầu vì nó là mốc lịch sử. Mỗi thay đổi cần có ngày, người sở hữu và lý do.

## 15. Ví dụ: kiểm kê website thương mại điện tử trước khi đổi nền tảng

Một cửa hàng trực tuyến chuyển từ nền tảng A sang nền tảng B. Cấu trúc URL sản phẩm và danh mục dự kiến thay đổi. Đội SEO cần chuẩn bị inventory để giữ các trang đang có giá trị.

### Bối cảnh giả định

- Website có 8.000 URL được CMS ghi nhận.
- Crawl phát hiện 7.200 URL có thể truy cập qua liên kết nội bộ.
- Sitemap chứa 6.900 URL.
- Search Console có 5.400 URL từng nhận impressions trong cửa sổ dữ liệu được chọn.
- Analytics có 3.800 landing page nhận organic sessions.
- Backlink tool ghi nhận 420 URL đích có liên kết bên ngoài.

Các con số trên chỉ là dữ kiện minh họa cho quy trình, không phải tiêu chuẩn hoặc ngưỡng áp dụng chung. Các tập URL có thể chồng lấn; không cộng chúng thành tổng số URL duy nhất.

### Thu thập và hợp nhất

Đội dự án gộp URL từ CMS, crawl, sitemap, Search Console, Analytics và backlink tool. Mỗi URL giữ source_url, normalized_url, canonical_url và danh sách nguồn phát hiện.

Sau khi chuẩn hóa, một URL có thể được xác nhận là cùng tài liệu dù xuất hiện ở nhiều nguồn. Các biến thể tham số sản phẩm được giữ riêng cho đến khi xác định chúng có nội dung độc lập hay canonical về sản phẩm chính.

### Phân loại nội dung

| Nhóm | Quyết định mẫu | Lý do |
|---|---|---|
| Danh mục chính | Keep và cập nhật template | Có traffic, internal links và vai trò điều hướng |
| Sản phẩm đang bán | Keep, mapping theo Product ID | Cần bảo toàn URL và dữ liệu sản phẩm |
| Sản phẩm ngừng bán có sản phẩm thay thế | Redirect đến sản phẩm tương đương | Duy trì hành trình phù hợp |
| Bài hướng dẫn có traffic và backlink | Keep hoặc Update | Có giá trị tìm kiếm và giới thiệu |
| Trang lọc trùng lặp | Giữ chính sách canonical/noindex phù hợp | Không tạo URL index không cần thiết |
| Landing page chiến dịch đã kết thúc | Đánh giá theo backlink, traffic và giá trị lưu trữ | Không xóa hàng loạt theo ngày hết chiến dịch |

### Mapping và kiểm tra

Với mỗi URL cũ, đội dự án xác định URL mới, hành động, HTTP status mong đợi, canonical, indexability, owner và lý do. Các URL P1 được kiểm tra thủ công. Những URL có backlink hoặc conversion được ưu tiên mapping và xác minh đích.

Internal links được cập nhật để trỏ thẳng đến URL mới. Backlink bên ngoài được giữ nguyên trong inventory và dùng redirect phù hợp; các đối tác quan trọng có thể được liên hệ để cập nhật đích sau khi chuyển đổi ổn định.

### Baseline trước migration

Đội dự án lưu clicks, impressions, CTR, vị trí, organic sessions, purchase, revenue, trạng thái index, canonical, HTTP và số lượng URL theo template. Các bộ lọc và cửa sổ thời gian được ghi kèm.

Sau migration, có thể so sánh:

- URL cũ có redirect đúng sang URL mới không?
- URL mới có trả 200 và canonical phù hợp không?
- Các URL P1 có được crawl và index không?
- Clicks và impressions của nhóm URL có biến động bất thường không?
- Internal links còn trỏ đến URL cũ không?
- Backlink quan trọng có đến được trang tương đương không?
- Conversions và doanh thu có thay đổi theo cùng định nghĩa không?

## 16. Mẫu cấu trúc inventory tổng hợp

Một bảng tổng hợp có thể có các cột sau. Dự án có thể tách thành nhiều bảng quan hệ nếu inventory lớn, nhưng cần giữ khóa liên kết ổn định.

| Nhóm trường | Các cột gợi ý |
|---|---|
| Nhận diện | URL ID, Source URL, Normalized URL, Canonical URL |
| Nội dung | Content ID, Page Type, Title, H1, Language, Content Owner |
| Trạng thái | HTTP, Redirect, Robots, Indexability, Sitemap |
| Liên kết | Internal Inlinks, Anchor Sources, Backlink Count, Referring Domains |
| Hiệu suất tìm kiếm | Clicks, Impressions, CTR, Position, Query Groups |
| Hiệu suất kinh doanh | Sessions, Conversions, Revenue, Lead Quality |
| Migration | Old URL, New URL, Action, Expected Status, Expected Canonical |
| Quản trị | Priority, Owner, Reason, Last Checked, Snapshot Version |

Nếu lưu inventory trong nhiều bảng, có thể tổ chức:

- **URL master:** một dòng cho mỗi URL chuẩn.
- **URL sources:** nhiều nguồn phát hiện cho một URL.
- **Content assets:** nội dung, media và metadata.
- **Internal links:** quan hệ nguồn-đích và anchor.
- **Backlinks:** domain nguồn và URL đích.
- **Performance baseline:** metric theo ngày/tuần và chiều phân đoạn.
- **URL mapping:** hành động chuyển đổi và URL đích.
- **Change log:** lịch sử thay đổi và phiên bản snapshot.

Cách tách bảng tránh việc một URL có hàng trăm backlink hoặc nhiều query làm lặp dữ liệu hiệu suất. Dùng URL ID hoặc Content ID ổn định để nối các bảng.

## 17. Checklist nghiệm thu trước khi khóa dữ liệu

| Hạng mục | Điều kiện xác nhận |
|---|---|
| Phạm vi | Loại migration, domain, CMS và URL structure đã được xác định |
| Nguồn URL | Crawl, sitemap, GSC, Analytics, CMS, logs và backlinks đã được xem xét |
| Chuẩn hóa | Quy tắc URL và cách giữ biến thể được ghi rõ |
| Nguồn gốc | Mỗi URL giữ được nguồn phát hiện |
| Trạng thái kỹ thuật | HTTP, robots, canonical, indexability và sitemap được lưu |
| Nội dung | Metadata, body, media, schema và Content ID được kiểm kê |
| Internal links | Nguồn, đích, anchor và vị trí liên kết được ghi |
| Backlinks | URL có backlink quan trọng được xác định và mapping |
| Quyết định | Mỗi URL có Keep, Update, Consolidate, Redirect hoặc Retire phù hợp |
| URL mapping | URL cũ có hành động và đích rõ ràng |
| Baseline GSC | Clicks, impressions, CTR, position và bộ lọc được lưu |
| Baseline Analytics | Sessions, landing page, conversions và attribution được lưu |
| Baseline kinh doanh | Đơn hàng, doanh thu, lead hoặc lịch hẹn có định nghĩa rõ |
| Dữ liệu kỹ thuật | Crawl, index, log và hiệu năng được lưu |
| Chất lượng | URL trùng, thiếu dữ liệu và mapping xung đột được xử lý |
| Snapshot | ID, ngày giờ, phiên bản và người phê duyệt được ghi |
| Chủ sở hữu | URL quan trọng và ngoại lệ có người chịu trách nhiệm |

Chỉ chốt inventory khi các URL quan trọng có quyết định rõ và những khoảng trống dữ liệu đã được ghi nhận. Nếu một nguồn chưa thể xuất dữ liệu, ghi rõ giới hạn thay vì giả định không có URL hoặc không có traffic.

## 18. Nguyên tắc duy trì inventory trong suốt migration

Inventory không phải danh sách lập một lần rồi bỏ đó. Từ lúc chốt baseline đến khi chuyển đổi hoàn tất, nội dung, sản phẩm, URL và chiến dịch có thể tiếp tục thay đổi. Cần quản lý phiên bản và ghi delta để biết dữ liệu nào thuộc thời điểm nào.

Trước migration, hãy thu thập URL từ nhiều nguồn, giữ nguồn gốc, chuẩn hóa mà không làm mất URL gốc, kiểm kê nội dung và liên kết, xác định trạng thái kỹ thuật, xây dựng mapping và lưu dữ liệu hiệu suất nền. Với mỗi URL, cần biết nó có giá trị gì, trạng thái hiện tại ra sao và sau chuyển đổi sẽ được xử lý thế nào.

Một inventory tốt giúp đội SEO và kỹ thuật thực hiện redirect chính xác, bảo toàn nội dung và liên kết quan trọng, phát hiện URL bị bỏ sót và đánh giá kết quả sau migration bằng cùng định nghĩa dữ liệu. Đây là nền tảng để giảm rủi ro mất traffic và giữ được khả năng giải thích mọi thay đổi sau khi website chuyển sang hệ thống mới.
