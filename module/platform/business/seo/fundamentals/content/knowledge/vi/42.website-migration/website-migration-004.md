# Lập bản đồ gộp hoặc chia tách website theo nội dung, thương hiệu và thị trường

Trong chương **Di chuyển website**, bài học này hướng dẫn quyết định nội dung nào sẽ được giữ, hợp nhất, viết lại, chuyển sang thương hiệu hoặc thị trường khác, và nội dung nào cần ngừng phục vụ khi gộp hoặc chia tách website. Kết quả quan trọng nhất là một bản đồ có thể kiểm tra được giữa từng URL nguồn và đích đến phù hợp, đi kèm lý do về nội dung, thương hiệu, thị trường và mục tiêu tìm kiếm.

Gộp hoặc chia website là thay đổi kiến trúc thông tin, quyền sở hữu nội dung và đôi khi cả tên miền. Nếu chỉ nhìn vào URL, đội dự án có thể redirect sai trang, làm mất ngữ cảnh thương hiệu, trộn các thị trường hoặc tạo ra các trang trùng lặp. Nếu chỉ nhìn vào nội dung mà bỏ qua URL, dự án có thể mất liên kết, tín hiệu tìm kiếm và đường dẫn người dùng đang sử dụng.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Lập bản đồ gộp/chia website cần kết hợp tất cả các yếu tố này để bảo toàn những trang có giá trị, đưa người dùng đến đúng nội dung và giúp công cụ tìm kiếm hiểu quan hệ giữa URL cũ và URL mới.

Sau bài học, bạn có thể:

- Phân biệt chuyển tên miền, đổi cấu trúc URL, chuyển hosting, gộp nội dung và chia website.
- Xác định website đích theo nội dung, thương hiệu, khách hàng và thị trường.
- Kiểm kê URL, nội dung, hình ảnh, tài liệu, liên kết, traffic và chuyển đổi trước migration.
- Phân loại nội dung thành giữ nguyên, hợp nhất, tách, viết lại/bản địa hóa hoặc ngừng phục vụ.
- Xây dựng bản đồ URL một-một, nhiều-một và trường hợp một-nhiều.
- Chọn cách tổ chức domain, subdomain và subdirectory theo nhu cầu vận hành.
- Thiết kế redirect, canonical, hreflang, internal links và sitemap nhất quán.
- Lập kế hoạch trước, trong và sau khi chuyển đổi.
- Phân biệt Change of Address với các loại migration khác.
- Kiểm thử, giám sát và xử lý lỗi sau khi gộp hoặc chia website.
- Đánh giá tác động theo từng thị trường, thương hiệu, nhóm trang và kết quả kinh doanh.

## 1. Phân biệt các loại thay đổi website

Từ “migration” thường được dùng cho nhiều thay đổi khác nhau. Trước khi lập bản đồ, hãy xác định chính xác điều gì đang thay đổi.

| Loại thay đổi | Ví dụ | Cần bản đồ URL? | Thay đổi domain/URL? |
|---|---|---:|---:|
| Chuyển domain | example.vn sang example.com | Có | Có |
| Đổi cấu trúc URL | /blog/bai-a sang /kien-thuc/bai-a | Có | Có |
| HTTP sang HTTPS | http:// sang https:// | Có | Có |
| Gộp website | Hai website sản phẩm nhập vào một website chính | Có | Thường có |
| Chia website | Một website chung tách thành website cho hai thương hiệu | Có | Có thể có |
| Tách thị trường | Website chung tách URL hoặc domain riêng theo quốc gia | Có | Có thể có |
| Chuyển hosting/CDN | Đổi máy chủ nhưng giữ nguyên URL người dùng nhìn thấy | Không nhất thiết cần redirect URL | Không |
| Đổi CMS hoặc template | Chuyển nền tảng nhưng giữ nguyên URL | Không nếu URL không đổi; vẫn cần kiểm kê và test | Không nhất thiết |

### 1.1. Migration có thay đổi URL

Ví dụ:
- HTTP chuyển sang HTTPS.
- Đổi tên miền.
- Chuyển một subdomain sang domain khác.
- Đổi đường dẫn.
- Gộp nhiều domain hoặc hostname.
- Chuyển nội dung từ các website cũ sang một website mới.

Những trường hợp này cần ánh xạ URL nguồn đến URL đích, kiểm tra redirect, canonical, internal links và sitemap.

### 1.2. Chuyển hạ tầng nhưng giữ nguyên URL

Nếu chỉ đổi hosting hoặc CDN và URL người dùng nhìn thấy không đổi, đây là thay đổi hạ tầng. Không tạo redirect chỉ để phục vụ việc đổi máy chủ. Cần kiểm tra:
- DNS và TLS.
- Response code.
- Khả năng truy cập từ crawler.
- Thời gian phản hồi.
- CDN cache và origin.
- Robots.txt và các header.
- Logs trước và sau chuyển đổi.

### 1.3. Gộp hoặc chia nội dung

Đây là thay đổi về cách tổ chức nội dung và quyền sở hữu:
- Nhiều bài viết tương tự được hợp nhất thành một tài liệu đầy đủ.
- Một website chung được tách thành website theo thương hiệu.
- Một nhóm trang quốc tế được chuyển sang website của từng thị trường.
- Nội dung của một danh mục được chuyển sang một đơn vị kinh doanh mới.

Ngay cả khi giữ nguyên một số URL, đội dự án vẫn phải đánh giá nội dung, intent, canonical và liên kết để tránh tạo nhiều trang trùng lặp hoặc làm mất trang đích phù hợp.

## 2. Mục tiêu của việc gộp hoặc chia website

Không nên quyết định gộp hoặc chia website chỉ vì muốn giảm số domain, đổi nhận diện hoặc thay CMS. Hãy xác định vấn đề vận hành và kết quả cần đạt.

### 2.1. Lý do thường gặp để gộp website

- Hai website cùng phục vụ một thương hiệu và một nhóm khách hàng.
- Nội dung trùng lặp hoặc chồng lấn, gây khó quản trị.
- Nhiều domain nhỏ khiến nguồn lực SEO bị phân tán.
- Doanh nghiệp hợp nhất sản phẩm hoặc đơn vị kinh doanh.
- Người dùng phải chuyển qua nhiều website để hoàn thành một hành trình.
- Muốn có một cấu trúc danh mục và nội dung thống nhất.
- Một website mới được chọn làm nền tảng chính cho nhiều website cũ.

### 2.2. Lý do thường gặp để chia website

- Hai thương hiệu cần giữ định vị, trải nghiệm và thông điệp riêng.
- Các thị trường có ngôn ngữ, quy định, giá hoặc danh mục khác nhau.
- Một đơn vị kinh doanh được tách ra hoặc chuyển quyền sở hữu.
- Một nhóm sản phẩm cần trải nghiệm hoặc nền tảng kỹ thuật riêng.
- Đội vận hành cần quyền quản trị và lịch phát hành độc lập.
- Nội dung chung đã trở nên quá rộng và không còn phục vụ tốt từng nhóm khách hàng.

### 2.3. Đặt mục tiêu có thể đo

Ví dụ mục tiêu:
- Giảm số URL trùng lặp nhưng giữ các trang có intent riêng.
- Tăng tỷ lệ URL quan trọng được index trên website đích.
- Bảo toàn organic clicks và lead/doanh thu ở cấp toàn doanh nghiệp trong quá trình chuyển đổi.
- Giữ traffic thương hiệu cho từng brand sau khi tách.
- Tăng độ phù hợp của trang đích theo quốc gia và ngôn ngữ.
- Giảm redirect chain, lỗi 404 và trang canonical sai.
- Đảm bảo người dùng tìm được nội dung cũ qua URL mới.

Không đặt mục tiêu “không có bất kỳ biến động thứ hạng nào”. Một thay đổi lớn có thể tạo biến động tạm thời khi Google crawl và xử lý lại URL.

## 3. Xác định website đích theo nội dung, thương hiệu và thị trường

Trước khi tạo URL mapping, cần xác định nội dung thuộc về website nào và vì sao.

### 3.1. Ba trục quyết định

| Trục | Câu hỏi cần trả lời | Dữ liệu cần xem |
|---|---|---|
| Nội dung | Trang giải quyết nhu cầu nào? Có trùng hoặc bổ sung cho trang khác không? | Nội dung, intent, query, internal links, traffic |
| Thương hiệu | Nội dung đại diện cho brand nào? Có cam kết, giọng điệu hoặc sản phẩm riêng không? | Brand guideline, sản phẩm, khách hàng, ownership |
| Thị trường | Trang phục vụ quốc gia/ngôn ngữ/khu vực nào? | Ngôn ngữ, giá, tiền tệ, pháp lý, logistics, SERP |

Không nên để một trục tự quyết định mọi trường hợp. Ví dụ hai trang có nội dung gần giống nhưng phục vụ hai thị trường có giá, chính sách và tồn kho khác nhau; việc hợp nhất có thể làm mất thông tin cần thiết. Ngược lại, hai bài cùng thương hiệu và cùng thị trường nhưng khác cách diễn đạt có thể hợp nhất nếu cùng intent và một trang mới đáp ứng đầy đủ cả hai nhu cầu.

Khi có thể, hãy tách migration URL khỏi các thay đổi lớn khác như đổi CMS, thiết kế lại toàn bộ giao diện hoặc thay đổi hệ thống nội dung. Thay đổi từng nhóm một giúp xác định nguyên nhân nếu traffic, crawl hoặc chuyển đổi gặp vấn đề.

### 3.2. Xác định vai trò của từng thương hiệu

Với mỗi brand, ghi:
- Tên và nhận diện đang sử dụng.
- Sản phẩm/dịch vụ thuộc brand.
- Nhóm khách hàng.
- Thị trường phục vụ.
- Thông điệp và lời hứa thương hiệu.
- Trang chủ, trang giới thiệu và trang hỗ trợ.
- Tài sản nội dung mang tên brand.
- Domain/subdomain hiện tại.
- Quyền sở hữu và đơn vị chịu trách nhiệm.

Khi gộp nhiều brand vào một website, vẫn có thể giữ trang giới thiệu và landing page riêng cho từng thương hiệu. Gộp domain không đồng nghĩa phải xóa bản sắc thương hiệu.

Khi chia một website thành nhiều brand, xác định nội dung nào:
- Chỉ thuộc một brand.
- Là nội dung dùng chung cho nhiều brand.
- Là nội dung so sánh hoặc giải thích quan hệ giữa các brand.
- Cần được viết lại theo giọng điệu và sản phẩm riêng.

### 3.3. Xác định phạm vi thị trường

Không đồng nhất ngôn ngữ với quốc gia. Một ngôn ngữ có thể được sử dụng ở nhiều thị trường, trong khi một thị trường có thể có nhiều ngôn ngữ.

Với mỗi nhóm trang, ghi:
- Quốc gia/khu vực mục tiêu.
- Ngôn ngữ nội dung.
- Đơn vị tiền tệ.
- Giá và điều kiện giao hàng.
- Phạm vi sản phẩm hoặc dịch vụ.
- Chính sách bảo hành, đổi trả.
- Quy định pháp lý và nội dung bắt buộc.
- Địa chỉ, giờ hoạt động và thông tin địa phương.
- SERP và đối thủ của thị trường.

Nếu chỉ dịch nội dung nhưng giữ sai giá, chính sách hoặc thông tin địa phương, website mới có thể không đáp ứng nhu cầu người dùng dù URL và hreflang đúng.

### 3.4. Ma trận quyết định website đích

| Loại nội dung | Thương hiệu | Thị trường | Quyết định thường phù hợp |
|---|---|---|---|
| Bài hướng dẫn chung, cùng intent | Dùng chung | Một thị trường | Giữ hoặc hợp nhất tại website chính |
| Trang sản phẩm riêng | Brand A | Việt Nam | Đưa vào website/nhánh Brand A tại Việt Nam |
| Trang sản phẩm riêng | Brand B | Việt Nam | Đưa vào website/nhánh Brand B tại Việt Nam |
| Nội dung cùng chủ đề nhưng giá/chính sách khác | Một brand | Nhiều quốc gia | Giữ các phiên bản thị trường phù hợp và liên kết bằng hreflang khi đủ điều kiện |
| Bài trùng lặp giữa hai domain | Cùng brand | Cùng thị trường | Chọn trang đại diện, hợp nhất nội dung và redirect URL cũ nếu phù hợp |
| Bài về quy định địa phương | Một brand | Một quốc gia | Giữ ở phiên bản thị trường tương ứng |
| Nội dung cũ không còn giá trị hoặc thay thế | Không còn phù hợp | Không còn phục vụ | Trả 404/410 hoặc redirect nếu có trang thay thế thực sự tương ứng |

### 3.5. Chọn mô hình domain

Có ba cách phổ biến để tổ chức website theo brand hoặc market:

| Mô hình | Ví dụ | Phù hợp khi |
|---|---|---|
| Subdirectory | example.com/vn/, example.com/brand-a/ | Muốn dùng chung nền tảng, quản trị và cấu trúc domain |
| Subdomain | vn.example.com, brand-a.example.com | Có yêu cầu kỹ thuật, vận hành hoặc quyền quản trị độc lập |
| Domain riêng | example.vn, branda.com | Thương hiệu/thị trường có định vị, pháp lý hoặc quyền sở hữu độc lập |

Không có mô hình nào tự động xếp hạng tốt hơn trong mọi trường hợp. Hãy chọn dựa trên:
- Cấu trúc thương hiệu.
- Mức độc lập của đội ngũ.
- Khả năng quản trị CMS và hạ tầng.
- Quyền sở hữu domain.
- Nhu cầu bản địa hóa.
- Ngân sách vận hành.
- Khả năng duy trì redirect, analytics và Search Console.
- Kế hoạch phát triển dài hạn.

Không tạo domain riêng cho từng thị trường nếu không đủ nguồn lực để duy trì nội dung, kỹ thuật, liên kết và chăm sóc người dùng ở từng website.

## 4. Kiểm kê trước khi lập bản đồ

Bản đồ không thể đầy đủ nếu chỉ lấy URL từ sitemap. Hãy tổng hợp các nguồn để tìm cả URL đang có giá trị lẫn URL ít được biết đến.

### 4.1. Nguồn kiểm kê

| Nguồn | Thông tin cần lấy |
|---|---|
| XML sitemaps | URL canonical đang được khai báo |
| Website crawler | URL nội bộ, status code, title, canonical, hreflang, internal links |
| CMS/database | ID nội dung, loại trang, brand, market, trạng thái publish |
| Search Console | Clicks, impressions, queries, index status, backlinks |
| Analytics | Sessions, conversions, revenue, landing pages |
| Server logs | URL được truy cập, crawler requests, response code |
| Backlink tools/Search Console Links | Trang nhận liên kết ngoài và nguồn liên kết |
| Sales/CRM | Lead, đơn hàng, trang hỗ trợ hành trình mua |
| Media library | Ảnh, video, PDF, tài liệu tải về |
| Campaigns | Landing pages đang dùng trong quảng cáo, email và social |
| Legal/compliance | Trang điều khoản, quyền riêng tư, thông tin pháp lý |

### 4.2. Không bỏ sót tài sản ngoài HTML

Lập danh sách:
- Ảnh sản phẩm và ảnh nội dung.
- Video và trang video.
- PDF, catalogue và tài liệu hướng dẫn.
- File tải xuống.
- Feed sản phẩm.
- JavaScript/CSS được host trên domain cũ nếu có URL công khai.
- Trang AMP hoặc phiên bản đặc biệt nếu website còn sử dụng.
- File xác minh Search Console.
- Các endpoint hoặc trang hỗ trợ có traffic từ tìm kiếm.

Google lưu ý tài sản nhúng như ảnh, video, JavaScript và CSS cũng cần được tính đến trong kế hoạch di chuyển. Nếu chỉ chuyển trang HTML mà bỏ tài nguyên được tìm thấy hoặc liên kết bên ngoài, người dùng có thể gặp lỗi và kết quả tìm kiếm hình ảnh/video bị ảnh hưởng.

### 4.3. Thu thập giá trị SEO và kinh doanh

Với từng URL, ghi:
- Organic clicks và impressions.
- Truy vấn quan trọng.
- Vị trí trung bình theo Search Console nếu có.
- Organic sessions.
- Leads, orders, revenue hoặc assisted conversions.
- Backlinks và referring domains.
- Internal links.
- Trạng thái index/canonical.
- Mức độ cập nhật nội dung.
- Tình trạng sản phẩm hoặc dịch vụ.
- Mùa vụ và thời điểm có traffic.

Không dùng một metric duy nhất để xếp hạng giá trị URL. Một trang ít clicks nhưng có nhiều backlink chất lượng hoặc hỗ trợ chuyển đổi có thể rất quan trọng.

## 5. Phân loại nội dung trước khi mapping

Mỗi URL nguồn cần có một quyết định rõ ràng. Dùng các nhóm sau:

| Disposition | Ý nghĩa | Hành động |
|---|---|---|
| Keep | Nội dung và vai trò vẫn phù hợp | Chuyển nguyên trạng hoặc giữ URL |
| Merge | Nhiều trang cùng intent/chủ đề được hợp nhất | Tạo trang đích đầy đủ, redirect các URL cũ phù hợp |
| Split | Một trang bao gồm nhiều chủ đề/brand/market cần tách | Tạo các trang mới và quyết định cách xử lý URL cũ |
| Rewrite/localize | Chủ đề còn phù hợp nhưng nội dung cần cập nhật | Viết lại theo brand/market/intent |
| Retire | Nội dung không còn nhu cầu hoặc thay thế phù hợp | 404/410 hoặc quy trình retire |
| Redirect | URL cũ có trang đích tương ứng | Redirect đến URL đích cụ thể |

### 5.1. Keep: giữ nội dung

Giữ khi:
- Nội dung vẫn chính xác.
- Intent và audience vẫn phù hợp.
- Brand và market ownership rõ.
- URL có traffic, backlinks hoặc vai trò điều hướng.
- Không có nội dung khác tốt hơn để hợp nhất.

Có thể giữ URL cũ nếu cấu trúc URL không cần đổi. Nếu chuyển domain hoặc path, vẫn tạo redirect từ URL cũ đến URL mới tương ứng.

### 5.2. Merge: hợp nhất nội dung

Hợp nhất khi:
- Nhiều URL phục vụ cùng intent.
- Nội dung trùng lặp hoặc chồng lấn đáng kể.
- Một trang mới có thể trả lời đầy đủ các câu hỏi quan trọng của các trang cũ.
- Có thể giữ lại thông tin hữu ích và bằng chứng riêng từ từng trang.

Ví dụ:
- Website A có bài “Cách chọn máy lọc không khí cho phòng ngủ”.
- Website B có bài “Chọn máy lọc không khí theo diện tích phòng”.
- Hai bài cùng phục vụ intent chọn sản phẩm theo không gian.
- Website đích tạo một hướng dẫn tổng hợp có nội dung thực sự bao quát cả hai.
- Hai URL cũ được redirect về bài tổng hợp đó.

Chỉ hợp nhất khi trang đích thực sự thay thế được nội dung và nhiệm vụ của các trang nguồn. Không gộp hai bài khác intent chỉ vì cùng nhắc đến một sản phẩm.

### 5.3. Split: tách nội dung

Tách khi một URL cũ bao gồm nhiều nhu cầu hoặc nhiều đối tượng khác nhau, ví dụ:
- Một trang giới thiệu hai thương hiệu có định vị khác nhau.
- Một bài hướng dẫn chung chứa quy trình riêng cho hai thị trường.
- Một trang danh mục trộn sản phẩm B2B và B2C.
- Một trang sản phẩm chứa thông tin cho nhiều quốc gia với giá và chính sách khác nhau.

Tách nội dung có thể tạo nhiều URL mới. Tuy nhiên, một request đến URL cũ chỉ có thể nhận một đích redirect. Không thể dùng một redirect HTTP để chuyển cùng một URL cũ đồng thời đến nhiều trang mới.

Các cách xử lý:
- Nếu URL cũ là trang tổng quan có giá trị, giữ URL đó thành hub và liên kết đến các trang mới.
- Nếu URL cũ chủ yếu đại diện cho một nhánh, redirect đến trang mới phù hợp nhất với intent chính.
- Nếu nội dung cũ không còn đại diện cho một nhu cầu thống nhất và không có đích tương ứng, trả 404/410 sau khi đánh giá giá trị người dùng và liên kết.
- Không redirect mọi URL nguồn đến trang chủ chỉ vì có nhiều trang mới.

### 5.4. Rewrite/localize: viết lại hoặc bản địa hóa

Dùng khi:
- Thị trường mới có quy định hoặc thông tin khác.
- Brand mới cần giọng điệu và thông điệp riêng.
- Sản phẩm có thông số hoặc gói dịch vụ khác.
- Bản dịch cũ không tự nhiên hoặc không đúng thuật ngữ địa phương.
- Intent trong SERP của thị trường mới khác.

Không dùng một bản dịch máy giống nhau cho mọi thị trường rồi chỉ thay tên quốc gia. Cần xác minh thông tin, đơn vị, tiền tệ, chính sách và khả năng phục vụ.

### 5.5. Retire: ngừng phục vụ

Giữ 404 hoặc 410 khi nội dung đã bị xóa và không có trang thay thế phù hợp. Nếu có trang thay thế thật sự tương ứng, có thể redirect đến trang đó.

Không dùng redirect về trang chủ để che các URL đã xóa. Redirect không liên quan có thể gây nhầm lẫn cho người dùng và bị xem là soft 404.

## 6. Quy tắc lập bản đồ URL

Bản đồ URL phải trả lời ba câu hỏi:
1. URL nguồn đại diện cho nội dung và intent nào?
2. Nội dung đó sẽ thuộc website, brand và market nào?
3. Người truy cập URL cũ sẽ đến trang nào hoặc nhận status nào?

### 6.1. Mapping một-một

Một URL cũ chuyển sang một URL mới có nội dung tương ứng.

| URL nguồn | URL đích | Hành động |
|---|---|---|
| a.example.com/products/filter-x | shop.example.com/filters/filter-x | 301 |
| a.example.com/guides/clean-filter | shop.example.com/guides/clean-filter | 301 |
| b.example.net/support/warranty | support.example.com/warranty | 301 |

Đây là trường hợp dễ kiểm tra nhất. Đảm bảo trang đích trả 200, có nội dung phù hợp và canonical tự tham chiếu.

### 6.2. Mapping nhiều-một

Nhiều URL cũ cùng chuyển đến một URL mới khi nội dung đã được hợp nhất thực chất.

| URL nguồn | URL đích | Lý do |
|---|---|---|
| old-a.example.com/guide/filter | new.example.com/guides/air-filter | Nội dung được hợp nhất |
| old-b.example.com/how-to/replace-filter | new.example.com/guides/air-filter | Trang mới bao quát đúng chủ đề thay lõi |
| old-c.example.com/filter-maintenance | new.example.com/guides/air-filter | Cùng intent và thông tin đã được tích hợp |

Trước khi triển khai, xác minh trang đích:
- Bao gồm thông tin quan trọng từ các trang nguồn.
- Phù hợp với intent chính.
- Không bỏ mất nội dung có giá trị riêng.
- Không tạo redirect đến trang chỉ có liên quan chung chung.

### 6.3. Mapping một-nhiều

Một URL cũ có nội dung được tách thành nhiều URL mới.

Ví dụ:
- URL cũ: /brands/air-care/
- URL mới:
  - /brand-a/air-care/
  - /brand-b/air-care/

Không thể redirect URL cũ đồng thời sang cả hai URL. Chọn một trong các cách:

**Giữ URL cũ làm hub**
- URL cũ tiếp tục trả 200.
- Nội dung được viết lại thành trang chọn thương hiệu hoặc trang tổng quan.
- Liên kết rõ đến các trang mới.
- Chỉ dùng nếu trang hub có ích cho người dùng và có vai trò độc lập.

**Redirect đến nhánh chính**
- Chỉ khi một nhánh là đích thay thế phù hợp nhất với nhu cầu cũ.
- Cập nhật nội dung để phản ánh brand/market đích.
- Không redirect chỉ vì nhánh đó có traffic hoặc doanh thu cao hơn.

**Retire URL cũ**
- Khi nội dung cũ không còn nhu cầu độc lập và không có đích thay thế phù hợp.
- Trả status phù hợp thay vì tạo redirect giả.

### 6.4. Mapping nhiều-nhiều

Một website có thể gộp và chia đồng thời:
- Hai domain nguồn chuyển nội dung sang ba website đích.
- Một số URL được hợp nhất.
- Một số URL được giữ.
- Một số URL được tách thành hub và trang con.
- Một số URL được retire.

Hãy quản trị theo từng dòng URL nguồn. Mỗi URL nguồn cần có một kết quả rõ ràng: một đích redirect, giữ nguyên/hub hoặc status retire. Một trang đích có thể nhận nhiều URL nguồn nếu nội dung đã được hợp nhất.

### 6.5. Mẫu bảng mapping

| Trường | Ý nghĩa |
|---|---|
| source_site | Website nguồn |
| source_url | URL nguồn tuyệt đối |
| source_status | HTTP status hiện tại |
| source_brand | Thương hiệu hiện tại |
| source_market | Thị trường hiện tại |
| source_language | Ngôn ngữ |
| source_content_type | Loại trang |
| source_intent | Ý định tìm kiếm |
| source_clicks | Organic clicks trong kỳ baseline |
| source_impressions | Impressions trong kỳ baseline |
| source_conversions | Kết quả kinh doanh |
| source_backlinks | Số lượng/chất lượng liên kết |
| content_disposition | Keep, Merge, Split, Rewrite, Retire |
| destination_site | Website đích |
| destination_url | URL đích hoặc URL hub |
| destination_brand | Thương hiệu đích |
| destination_market | Thị trường đích |
| destination_language | Ngôn ngữ đích |
| redirect_type | 301, 308, 302 hoặc none |
| canonical_target | URL canonical mong muốn |
| hreflang_group | Nhóm URL ngôn ngữ/thị trường |
| rationale | Lý do quyết định |
| priority | Mức ưu tiên |
| owner | Người chịu trách nhiệm |
| test_status | Trạng thái kiểm thử |
| launch_status | Trạng thái triển khai |

Không phải dự án nào cũng cần toàn bộ cột. Nhưng tối thiểu phải có source URL, disposition, destination URL/action, rationale, owner và trạng thái kiểm thử.

### 6.6. Ví dụ mapping gộp và chia theo brand/market

Giả sử có hai website:
- shop-old.example: bán thiết bị gia dụng tại Việt Nam.
- airbrand-old.example: nội dung hướng dẫn cho thương hiệu AirPure tại Việt Nam.

Dự án tái cấu trúc thành:
- shop.example: cửa hàng đa thương hiệu tại Việt Nam.
- airpure.example: website thương hiệu AirPure tại Việt Nam.

| URL nguồn | Nội dung | Website đích | URL đích | Quyết định |
|---|---|---|---|---|
| shop-old.example/airpure-a300 | Trang bán model A300 | shop.example | /airpure/a300 | Giữ nội dung sản phẩm, redirect 301 |
| shop-old.example/airpure-filter | Trang danh mục lõi lọc AirPure | shop.example | /airpure/filters | Giữ danh mục bán hàng, redirect 301 |
| airbrand-old.example/how-to-clean | Hướng dẫn vệ sinh thiết bị | airpure.example | /support/cleaning | Giữ nội dung thương hiệu, redirect 301 |
| airbrand-old.example/about-airpure | Giới thiệu thương hiệu | airpure.example | /about | Giữ nội dung, redirect 301 |
| shop-old.example/guide/choose-purifier | Hướng dẫn chọn máy lọc nhiều brand | shop.example | /guides/choose-air-purifier | Giữ ở website bán hàng, redirect 301 |
| shop-old.example/brand-overview | Hub giới thiệu nhiều brand | shop.example | /brands | Giữ hub tại URL đích, redirect 301 |

Bảng trên minh họa cách phân chia theo vai trò nội dung. Trong thực tế, cần kiểm tra URL, intent, liên kết, quyền sở hữu và nội dung đích trước khi quyết định.

## 7. Xử lý nội dung trùng và tín hiệu canonical

Khi gộp/chia website, nhiều trang có thể cùng nội dung hoặc cùng ý định. Phải xác định trang đại diện và tín hiệu tìm kiếm nhất quán.

### 7.1. Khi hợp nhất duplicate

Nếu hai trang thực sự được hợp nhất:
- Tạo một trang đích có nội dung đầy đủ.
- Redirect URL cũ phù hợp về URL mới.
- Đặt canonical tự tham chiếu trên trang mới.
- Cập nhật internal links đến URL mới.
- Cập nhật sitemap.
- Kiểm tra các canonical hoặc hreflang cũ không còn trỏ sai.

Redirect là tín hiệu mạnh về việc URL đã chuyển. Không cần giữ canonical cross-domain từ URL cũ nếu URL cũ đã redirect đến URL mới; trên trang đích nên dùng canonical tự tham chiếu.

### 7.2. Khi nội dung giống nhau nhưng phục vụ thị trường khác

Nếu các trang là phiên bản quốc gia/ngôn ngữ:
- Mỗi URL thị trường có thể có canonical tự tham chiếu khi đó là trang độc lập và đủ điều kiện index.
- Dùng hreflang để chỉ ra các phiên bản tương đương cho ngôn ngữ/quốc gia khác nhau.
- Các URL hreflang phải tham chiếu qua lại.
- Dùng mã ngôn ngữ/quốc gia hợp lệ.
- Không canonical tất cả phiên bản về một URL mặc định nếu muốn các phiên bản địa phương được index riêng.

Hreflang không thay thế canonical và không phải công cụ gộp nội dung duplicate tùy ý. Nó giúp Google hiểu quan hệ giữa các phiên bản dành cho người dùng ở ngôn ngữ/khu vực khác nhau.

### 7.3. Khi brand khác nhau nhưng sản phẩm tương tự

Nếu hai brand có:
- Định vị khác.
- Bảo hành khác.
- Nội dung sản phẩm khác.
- Thông tin nhà sản xuất khác.
- Đối tượng hoặc kênh phân phối khác.

Không gộp các trang thành một trang chung chỉ vì tên loại sản phẩm giống nhau. Giữ trang riêng nếu chúng trả lời nhu cầu riêng. Có thể tạo trang so sánh nếu người dùng cần lựa chọn giữa các brand.

### 7.4. Kiểm tra canonical sau migration

Với từng URL đích:
- Trả 200.
- Có thể crawl.
- Không có noindex ngoài ý muốn.
- Canonical trỏ về chính URL đích nếu đó là trang đại diện.
- Sitemap chứa URL canonical.
- Internal links dùng URL canonical.
- Hreflang chỉ đến URL đúng và có liên kết hai chiều.
- Không có redirect chain hoặc loop.
- Không có canonical chéo giữa các brand/market không tương đương.

## 8. Redirect strategy cho gộp và chia website

Redirect cho người dùng và crawler biết một URL đã chuyển đến đâu. Chọn loại redirect theo tính chất thay đổi.

### 8.1. Redirect vĩnh viễn 301 hoặc 308

Dùng khi:
- URL đã chuyển vĩnh viễn.
- Domain đã thay đổi.
- Trang cũ đã được hợp nhất vào trang mới.
- Đường dẫn mới thay thế đường dẫn cũ.
- Nội dung đã chuyển sang website/brand/market đích.

Ưu tiên redirect phía máy chủ. Google hỗ trợ redirect vĩnh viễn như 301 và 308; không nên dùng redirect tạm thời cho một migration đã xác định là vĩnh viễn.

Google cho biết redirect 301 và các redirect vĩnh viễn khác không làm mất PageRank. Điều đó không bảo đảm thứ hạng hoặc traffic sẽ giữ nguyên ngay lập tức: Google vẫn cần crawl và xử lý URL mới, đồng thời nội dung, canonical, khả năng index và mức phù hợp của trang đích vẫn ảnh hưởng kết quả.

### 8.2. Redirect tạm thời 302 hoặc 307

Chỉ dùng khi thay đổi thực sự tạm thời và URL cũ sẽ được khôi phục. Không dùng 302 như mặc định cho việc gộp domain hoặc chuyển nội dung vĩnh viễn.

### 8.3. Tránh redirect chain và loop

Ví dụ chain không tốt:

~~~text
old.example/a
    -> middle.example/a
    -> new.example/guides/a
    -> new.example/content/a
~~~

Nên redirect trực tiếp:

~~~text
old.example/a
    -> new.example/content/a
~~~

Google có thể theo dõi nhiều bước redirect nhưng khuyến nghị giữ chain ngắn và redirect trực tiếp đến đích cuối. Chain dài làm tăng độ trễ, gây lỗi với một số client và khó kiểm thử.

### 8.4. Không redirect mọi thứ về trang chủ

Các trường hợp không phù hợp:
- Bài hướng dẫn cũ chuyển về trang chủ.
- Trang sản phẩm hết hàng chuyển về trang chủ dù có trang thay thế cụ thể.
- Nội dung của brand A chuyển về trang chủ brand B.
- Trang quốc gia cũ chuyển về trang chủ của quốc gia khác.

Nếu không có đích tương ứng, giữ 404/410. Nếu nội dung đã được hợp nhất, redirect đến trang hợp nhất thật sự bao quát nội dung.

### 8.5. Giữ redirect trong bao lâu?

Google khuyến nghị giữ redirect càng lâu càng tốt, thường ít nhất một năm để hệ thống có thời gian crawl lại và chuyển các tín hiệu đến URL mới. Từ góc độ người dùng, có thể giữ lâu hơn nếu URL cũ còn được sử dụng trong bookmark, tài liệu hoặc liên kết ngoài.

Trong thời gian đó:
- Cập nhật internal links để không tiếp tục đi qua redirect.
- Cập nhật sitemap.
- Cập nhật quảng cáo, email, social và tài liệu tải về.
- Liên hệ các website liên kết quan trọng để cập nhật URL mới khi khả thi.

## 9. Tổ chức thị trường và hreflang sau khi chia website

Khi một website chung được tách thành nhiều thị trường, cần giữ quan hệ giữa các phiên bản địa phương.

### 9.1. Phân biệt ngôn ngữ và thị trường

Ví dụ:
- Tiếng Việt tại Việt Nam.
- Tiếng Anh tại Singapore.
- Tiếng Anh tại Hoa Kỳ.
- Tiếng Pháp tại Canada.

Các trang cùng ngôn ngữ vẫn có thể khác giá, chính sách, sản phẩm và nội dung. Không dùng ngôn ngữ đơn lẻ để đại diện cho toàn bộ thị trường nếu có phiên bản quốc gia cụ thể.

### 9.2. Hreflang reciprocal

Nếu hai URL là phiên bản tương đương:
- Trang A trỏ hreflang đến trang B.
- Trang B cũng trỏ hreflang về trang A.
- Mỗi trang tự tham chiếu trong cụm.
- URL phải là phiên bản canonical và có thể truy cập.
- Không đưa URL redirect, noindex hoặc lỗi vào cụm.

Ví dụ minh họa:

~~~html
<link rel="alternate" hreflang="vi-VN"
      href="https://example.com/vi-vn/may-loc/" />
<link rel="alternate" hreflang="en-SG"
      href="https://example.com/en-sg/air-purifiers/" />
<link rel="alternate" hreflang="x-default"
      href="https://example.com/choose-market/" />
~~~

Đây là ví dụ minh họa cấu trúc. Chỉ dùng x-default khi thực sự có trang mặc định hoặc trang chọn thị trường phù hợp.

### 9.3. Không dùng redirect địa lý bắt buộc cho mọi người dùng

Một người đang ở nước ngoài vẫn có thể muốn xem phiên bản thị trường khác. Nên:
- Gợi ý phiên bản phù hợp khi cần.
- Cho phép người dùng tự đổi thị trường/ngôn ngữ.
- Giữ URL rõ ràng.
- Không chặn crawler truy cập phiên bản khác.
- Không dựa vào IP để luôn chuyển hướng khiến người dùng không thể truy cập URL mong muốn.

### 9.4. Thị trường không có trang tương đương

Không tạo hreflang chỉ vì hai trang cùng chủ đề. Nếu một thị trường không có sản phẩm hoặc nội dung tương ứng, đừng khai báo một URL không đáp ứng nhu cầu như phiên bản thay thế. Chỉ liên kết các trang thực sự là phiên bản tương đương.

## 10. Kế hoạch trước khi launch

Một migration tốt bắt đầu từ giai đoạn chuẩn bị. Đừng chờ đến khi domain mới hoạt động mới kiểm tra URL mapping.

### 10.1. Chốt phạm vi

Ghi:
- Các website nguồn.
- Các website đích.
- Brand và market liên quan.
- Loại migration.
- URL có thay đổi hay không.
- Số lượng URL.
- Nhóm nội dung được giữ/hợp nhất/tách/retire.
- Ngày dự kiến.
- Owner kỹ thuật, SEO, nội dung, analytics và kinh doanh.

### 10.2. Tạo baseline

Lưu dữ liệu trước migration:
- Organic clicks và impressions theo site, market và page group.
- Queries quan trọng.
- Organic sessions.
- Leads, orders, revenue.
- Top landing pages.
- Backlinks.
- Indexing status.
- Crawl requests và response code.
- Core Web Vitals hoặc performance baseline nếu liên quan.
- SERP snapshots cho query set chiến lược.

Giữ cùng kỳ so sánh và ghi rõ mùa vụ. Nếu có nhiều website nguồn, lưu baseline riêng cho từng site và tổng hợp ở cấp doanh nghiệp.

### 10.3. Chuẩn bị URL inventory và mapping

- Crawl tất cả website nguồn.
- Lấy URL từ sitemap và CMS.
- Bổ sung URL từ analytics, logs và backlink data.
- Kiểm kê ảnh, video và tài liệu.
- Phân loại content disposition.
- Gán website/brand/market đích.
- Gán URL đích hoặc trạng thái retire.
- Xác định redirect type.
- Xác định canonical và hreflang.
- Ghi lý do và owner.

Ưu tiên kiểm tra thủ công các URL có traffic, backlinks, doanh thu hoặc vai trò chiến lược cao.

### 10.4. Chuẩn bị website đích

- Nội dung đã được chuyển và rà soát.
- URL đích trả 200.
- Canonical đúng.
- Hreflang đúng nếu có.
- Internal links trỏ URL mới.
- Sitemap chứa URL canonical mới.
- Robots.txt cho phép crawl phần cần index.
- Gỡ noindex staging khi launch.
- TLS hợp lệ.
- Ảnh, video, PDF và tài nguyên được chuyển.
- Analytics và conversion tracking hoạt động.
- Search Console verification sẵn sàng.
- Server đủ khả năng xử lý crawl tăng sau migration.

### 10.5. Kiểm tra staging

Nếu staging bị password, robots hoặc noindex chặn:
- Giữ các biện pháp bảo vệ trong giai đoạn thử nghiệm.
- Ghi rõ cấu hình production cần bật khi launch.
- Kiểm tra trước khi phát hành để tránh quên robots/noindex.
- Không đưa staging URL vào sitemap production.
- Không để canonical production trỏ sang staging.

## 11. Launch và chuyển đổi

### 11.1. Chọn thời điểm

Nếu có thể:
- Chọn giai đoạn traffic thấp.
- Tránh thời điểm cao điểm mùa vụ hoặc chiến dịch lớn.
- Có đủ nhân sự kỹ thuật/SEO theo dõi.
- Thông báo cho các nhóm liên quan.
- Có phương án khôi phục cấu hình nếu phát sinh lỗi hệ thống.

### 11.2. Chuyển toàn bộ hay theo từng phần?

Google gợi ý:
- Website nhỏ và vừa thường nên chuyển tất cả URL cùng lúc để người dùng có trải nghiệm nhất quán và hệ thống nhận biết migration nhanh hơn.
- Website lớn có thể chuyển theo từng phần để dễ giám sát và sửa lỗi.

Nếu thử nghiệm một phần website lớn, chọn nhóm ổn định, ít bị ảnh hưởng bởi sự kiện hoặc thay đổi thường xuyên. Kết quả của nhóm thử nghiệm không chắc đại diện cho toàn bộ website.

### 11.3. Trình tự launch

1. Phát hành website đích.
2. Xác minh URL đích trả đúng status và nội dung.
3. Bật redirect từ URL nguồn đến URL đích theo mapping.
4. Kiểm tra canonical, robots và noindex.
5. Kiểm tra hreflang.
6. Cập nhật internal links.
7. Gửi sitemap mới.
8. Kiểm tra analytics và tracking.
9. Kiểm tra Search Console.
10. Kiểm tra mẫu URL quan trọng và crawl hàng loạt.

### 11.4. Search Console Change of Address

Change of Address là công cụ dành cho việc chuyển một website từ domain hoặc subdomain nguồn sang domain đích, sau khi đã triển khai redirect. Đích có thể là một domain hoặc một path trên domain khác; property nguồn vẫn phải ở cấp domain, không phải một path riêng.

Không dùng công cụ này cho:
- HTTP sang HTTPS.
- Chuyển www/non-www trên cùng domain.
- Chuyển một số path bên trong cùng website.
- Một thay đổi hosting không làm URL hiển thị thay đổi.

Công cụ hoạt động ở cấp domain property và áp dụng cho toàn bộ phạm vi của property nguồn. Nếu chỉ tách một phần URL từ một domain sang nhiều website đích, Change of Address không thể mô tả từng nhánh mapping đó. Khi đó cần xử lý từng URL/nhóm URL bằng mapping và redirect phù hợp. Có thể dùng công cụ khi toàn bộ website thuộc property nguồn được chuyển đến một đích thống nhất, kể cả khi đích là một path trên domain khác.

Nếu chuyển toàn bộ domain:
- Xác minh cả website cũ và mới.
- Xác minh các biến thể www/non-www và protocol cần thiết.
- Nếu gộp nhiều domain nguồn vào một domain đích, gửi yêu cầu riêng cho từng domain nguồn được chuyển toàn bộ; xác minh cả các subdomain nguồn cần di chuyển.
- Dùng cùng tài khoản có quyền owner.
- Gửi Change of Address sau khi redirect đã hoạt động.
- Theo dõi thông báo và trạng thái trong Search Console.

### 11.5. Cập nhật sitemap

Sitemap mới chỉ nên chứa URL:
- Trả 200.
- Canonical.
- Có thể index.
- Thuộc website đích.
- Không redirect.
- Không noindex.

Sau khi chuyển, gửi sitemap mới trong Search Console. Với website nguồn, giữ các redirect và theo dõi quá trình chuyển đổi; không đưa URL redirect vào sitemap mới.

## 12. Kiểm thử bản đồ và redirect

Không chỉ kiểm tra vài URL trang chủ. Cần kiểm tra theo mẫu và theo nhóm rủi ro.

### 12.1. Kiểm tra mapping

Với mỗi URL nguồn:
- Có đúng một hành động cuối cùng?
- Có URL đích hoặc lý do retire?
- Đích có cùng intent hoặc thay thế nội dung?
- Có đúng brand và market?
- Có bị trỏ sang URL không liên quan?
- Có bị bỏ sót URL quan trọng?
- Có mapping trùng hoặc xung đột?
- Có URL đích nhận quá nhiều nguồn không hợp lý?

### 12.2. Kiểm tra redirect

Với URL nguồn:
- Response code là 301/308 nếu chuyển vĩnh viễn.
- Location header trỏ đúng URL đích.
- Không có redirect loop.
- Không có chain không cần thiết.
- Đích trả 200.
- Đích không noindex.
- Đích có canonical đúng.
- Đích không bị robots.txt chặn.
- Không redirect qua một domain trung gian không liên quan.

### 12.3. Kiểm tra nội dung và brand

- Tiêu đề và nội dung có đúng brand không?
- Giá và chính sách có đúng market không?
- Thông tin liên hệ có đúng không?
- Trang đích có trả lời intent cũ không?
- Nội dung hợp nhất có giữ thông tin quan trọng không?
- Bản dịch có tự nhiên và chính xác không?
- Trang mới có internal links phù hợp không?

### 12.4. Kiểm tra nhóm URL đặc biệt

- URL có query parameters.
- URL có dấu gạch cuối hoặc biến thể chữ hoa/thường.
- URL phân trang.
- URL lọc/sắp xếp.
- URL sản phẩm hết hàng.
- URL đã xóa.
- PDF, ảnh, video.
- URL có backlink mạnh.
- URL được dùng trong quảng cáo/email.
- URL nhiều ngôn ngữ.
- URL có nhiều canonical hoặc hreflang cũ.

### 12.5. Mẫu báo cáo kiểm thử

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Source URL | Có trong inventory |
| Mapping action | Keep, Redirect, Hub hoặc Retire |
| Redirect status | 301/308 khi chuyển vĩnh viễn |
| Destination response | 200 |
| Destination canonical | Self-referencing khi là trang đại diện |
| Robots/index | Crawl được và không bị noindex ngoài ý muốn |
| Hreflang | Đúng cặp, reciprocal, URL hợp lệ |
| Internal links | Dùng URL mới |
| Sitemap | Chỉ chứa URL đích canonical |
| Content | Đúng intent, brand và market |
| Analytics | Pageview và conversion event hoạt động |

## 13. Theo dõi sau migration

Migration không kết thúc khi redirect đã bật. Google cần crawl và xử lý từng URL cũ/mới; tốc độ phụ thuộc số lượng URL và khả năng phục vụ của máy chủ.

### 13.1. Theo dõi Search Console

Theo dõi từng property cũ và mới:
- Page indexing.
- Sitemaps.
- URL Inspection cho URL mẫu.
- Performance.
- Crawl Stats khi có.
- Manual Actions và Security Issues.
- Change of Address nếu đã dùng.

Các tín hiệu cần quan sát:
- URL cũ giảm dần khỏi index.
- URL mới được phát hiện, crawl và index.
- Redirect error hoặc Not found tăng bất thường.
- Canonical được Google chọn đúng.
- Sitemap được đọc.
- Clicks và impressions chuyển dần từ URL cũ sang URL mới.

### 13.2. Theo dõi tổng hợp ở cấp doanh nghiệp

Nếu gộp nhiều website, không chỉ xem website đích. Tổng hợp:
- Organic clicks của tất cả site nguồn và đích.
- Organic sessions.
- Leads/orders/revenue.
- Visibility của query set chung.
- Hiệu suất theo brand.
- Hiệu suất theo market.
- Hiệu suất theo loại nội dung.

Nếu chia website, đo cả từng nhánh và tổng hợp các nhánh để biết giá trị tìm kiếm của toàn bộ hoạt động có được duy trì không.

### 13.3. Theo dõi server logs

Kiểm tra:
- Googlebot còn crawl URL cũ không.
- Redirect có được truy cập không.
- URL đích có trả 200 không.
- Có 5xx hoặc timeout không.
- Crawl tăng có làm quá tải máy chủ không.
- Bot có bị WAF hoặc CDN chặn không.

Sau migration, Google có thể crawl website mới nhiều hơn bình thường do phải theo redirect và khám phá URL mới. Hãy chuẩn bị tài nguyên máy chủ phù hợp.

### 13.4. Theo dõi Analytics và chuyển đổi

Kiểm tra:
- Session được ghi nhận trên domain mới.
- Cross-domain measurement nếu hành trình đi qua nhiều domain.
- Organic channel grouping.
- Conversion events.
- Referral exclusions và attribution.
- Consent và tracking scripts.
- Landing page report.

Đừng so sánh sessions giữa hai domain nếu cấu hình analytics đã thay đổi mà không ghi chú. Kiểm tra tracking trước khi kết luận traffic thực tế giảm.

### 13.5. Thời gian kỳ vọng

Google cho biết với website vừa, việc thay URL cũ bằng URL mới trong kết quả tìm kiếm có thể mất vài tuần hoặc lâu hơn; website lớn có thể mất nhiều thời gian hơn. Không có lịch crawl cố định cho từng URL.

Trong quá trình đó:
- Visibility có thể dao động tạm thời.
- URL cũ và mới có thể cùng xuất hiện trong một giai đoạn.
- Việc chuyển đổi diễn ra theo từng URL.
- Sitemap giúp Google phát hiện URL mới nhưng không bảo đảm index ngay.
- Không nên đánh giá toàn bộ migration chỉ từ một vài ngày dữ liệu.

## 14. Chẩn đoán vấn đề sau khi gộp hoặc chia

### 14.1. URL mới không được index

Kiểm tra:
- Robots.txt có chặn không?
- Noindex có còn từ staging không?
- Canonical có trỏ về URL cũ không?
- URL đích có trả 200 không?
- Nội dung có bị thiếu sau chuyển đổi không?
- Sitemap đã cập nhật chưa?
- Internal links có trỏ đến URL mới không?
- Googlebot có truy cập được server/CDN không?

### 14.2. Redirect dẫn đến trang sai

Dấu hiệu:
- 404 tăng.
- Soft 404 tăng.
- Trang đích không cùng intent.
- Người dùng thoát nhanh hoặc không hoàn thành tác vụ.
- URL đích không có nội dung tương ứng.

Hành động:
- Đối chiếu lại mapping.
- Sửa redirect đến trang phù hợp.
- Nếu không có trang thay thế, trả 404/410.
- Không redirect mọi URL về trang chủ.
- Kiểm tra cả URL có query và biến thể.

### 14.3. Traffic giảm trên một brand hoặc market

Kiểm tra:
- URL của brand/market đó có bị đưa nhầm sang website khác không?
- Nội dung bản địa hóa có bị mất không?
- Canonical có gộp nhầm phiên bản?
- Hreflang có thiếu hoặc sai reciprocal?
- Giá, sản phẩm và chính sách có đúng thị trường?
- Trang mới có được index không?
- Query set của brand/market có bị thay đổi?

Không chỉ xem tổng traffic. Một website tổng thể có thể ổn định trong khi một brand hoặc thị trường cụ thể bị giảm mạnh.

### 14.4. Backlinks và URL có giá trị bị bỏ sót

Kiểm tra:
- Trang nguồn có backlink chất lượng nhưng không có mapping?
- Redirect có trỏ đến trang đích đúng?
- Website liên kết ngoài có thể cập nhật URL mới không?
- Internal links có còn trỏ URL cũ?
- Tài liệu, social profiles và chiến dịch có URL cũ?

Ưu tiên các liên kết có referral traffic và giá trị thực. Redirect giúp người dùng và crawler đến URL mới, nhưng cập nhật liên kết nguồn vẫn cải thiện trải nghiệm và giảm phụ thuộc vào redirect.

### 14.5. Nhiều trang mới bị gộp thành một canonical ngoài ý muốn

Kiểm tra:
- Các trang mới có nội dung khác biệt đủ rõ không?
- Canonical có trỏ sai?
- Internal links và sitemap có mâu thuẫn?
- Hreflang có trỏ nhầm?
- Có redirect hoặc template rule dùng chung không?
- Trang có thực sự phục vụ cùng intent?

Sửa tín hiệu canonical và làm rõ nội dung riêng khi cần. Không cố giữ nhiều URL index nếu chúng không có giá trị độc lập.

## 15. Kế hoạch rollback và quản lý rủi ro

Rollback phải được thiết kế trước khi launch, đặc biệt khi thay đổi domain, DNS hoặc hệ thống redirect.

### 15.1. Chuẩn bị trước

- Backup dữ liệu CMS và cấu hình.
- Lưu mapping đã phê duyệt.
- Lưu cấu hình redirect cũ/mới.
- Giữ khả năng truy cập website nguồn.
- Ghi DNS và TLS settings.
- Có người chịu trách nhiệm quyết định.
- Có ngưỡng sự cố cần xử lý ngay.
- Có kế hoạch khôi phục analytics và tracking.

### 15.2. Khi nào cần rollback hoặc sửa khẩn cấp?

Ví dụ:
- Website đích trả 5xx diện rộng.
- Hàng loạt URL quan trọng redirect sai.
- Robots/noindex chặn toàn bộ trang cần index.
- Canonical hàng loạt trỏ sang domain sai.
- Người dùng không thể mua hàng hoặc gửi form.
- Hreflang hoặc routing khiến thị trường bị chuyển nhầm.
- Dữ liệu sản phẩm hoặc thông tin pháp lý sai nghiêm trọng.

Một đợt dao động ranking ngắn hạn không tự động là lý do rollback. Trước tiên cần xác định lỗi kỹ thuật, mapping hoặc dữ liệu. Nếu rollback, phải đồng bộ redirect, canonical, sitemap và trạng thái domain để tránh hai hệ thống cùng chỉ đến nhau hoặc tạo loop.

## 16. Những lỗi thường gặp khi lập bản đồ migration

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ dựa vào sitemap | Bỏ sót URL có traffic/backlinks | Kết hợp crawl, CMS, logs, analytics và GSC |
| Chọn domain đích chỉ theo lượng traffic | Mất brand/market fit | Đánh giá nội dung, brand, thị trường và ownership |
| Redirect mọi trang về trang chủ | Soft 404, trải nghiệm kém | Mapping đến trang tương ứng hoặc 404/410 |
| Gộp các trang khác intent | Mất nhu cầu tìm kiếm cụ thể | Giữ riêng hoặc tạo trang mới đáp ứng cả hai |
| Một URL cũ redirect tới nhiều URL | Không thể xác định đích HTTP | Giữ hub hoặc chọn một đích phù hợp |
| Copy cùng nội dung sang nhiều domain | Duplicate và tín hiệu không rõ | Bản địa hóa, phân biệt vai trò hoặc canonical đúng |
| Canonical mọi market về một trang mặc định | Phiên bản địa phương khó được index | Self-canonical và hreflang khi là phiên bản tương đương |
| Quên internal links | Người dùng và crawler đi qua redirect | Cập nhật link sang URL mới |
| Giữ sitemap URL cũ | Khai báo URL redirect | Gửi sitemap chỉ gồm URL canonical mới |
| Quên gỡ noindex/robots staging | URL mới không được crawl/index | Kiểm tra cấu hình production lúc launch |
| Redirect chain dài | Tăng độ trễ và lỗi | Redirect trực tiếp đến đích cuối |
| Xóa domain cũ quá sớm | Mất redirect và người dùng từ link cũ | Giữ redirect lâu dài, tối thiểu theo khuyến nghị |
| Dùng Change of Address cho đổi path | Dùng sai công cụ | Chỉ dùng cho domain/subdomain move phù hợp |
| Chỉ đo website đích | Không thấy mất traffic ở nhánh khác | Theo dõi cả source, destination và tổng doanh nghiệp |

## 17. Checklist gộp hoặc chia website

### Chiến lược và phạm vi
- [ ] Đã xác định lý do gộp/chia.
- [ ] Đã xác định website nguồn và đích.
- [ ] Đã phân biệt domain move, URL move, content merge và hosting move.
- [ ] Đã xác định brand ownership.
- [ ] Đã xác định market, language và khu vực phục vụ.
- [ ] Đã có mục tiêu SEO và business.

### Inventory và content disposition
- [ ] Đã crawl website nguồn.
- [ ] Đã lấy URL từ sitemap và CMS.
- [ ] Đã bổ sung URL từ GSC, analytics, logs và backlinks.
- [ ] Đã kiểm kê ảnh, video, PDF và tài nguyên.
- [ ] Mỗi URL có disposition.
- [ ] Nội dung merge có đích bao quát thật sự.
- [ ] Nội dung split có hub/đích xử lý URL cũ.
- [ ] Nội dung retire có status phù hợp.

### URL mapping và kỹ thuật
- [ ] Mỗi URL nguồn có một hành động cuối cùng.
- [ ] URL đích đúng intent, brand và market.
- [ ] Redirect 301/308 cho thay đổi vĩnh viễn.
- [ ] Không có chain/loop.
- [ ] Không redirect hàng loạt về trang chủ.
- [ ] Canonical của URL mới đúng.
- [ ] Hreflang đúng và reciprocal.
- [ ] Internal links đã cập nhật.
- [ ] Sitemap mới chỉ chứa URL canonical.

### Launch
- [ ] Staging được bảo vệ khỏi index.
- [ ] Production đã gỡ noindex/robots block ngoài ý muốn.
- [ ] TLS, DNS và server capacity sẵn sàng.
- [ ] Search Console cũ/mới đã xác minh.
- [ ] Change of Address được dùng đúng trường hợp.
- [ ] Analytics và conversion tracking hoạt động.
- [ ] Mapping và redirect đã được test.
- [ ] Có người trực theo dõi và phương án rollback.

### Sau launch
- [ ] Page indexing và sitemap được theo dõi.
- [ ] URL cũ redirect đúng.
- [ ] URL mới được crawl/index.
- [ ] 404, 5xx, soft 404 và redirect errors được kiểm tra.
- [ ] Canonical và hreflang được xác minh.
- [ ] Traffic được theo dõi theo brand/market.
- [ ] Leads, orders và revenue được theo dõi.
- [ ] Logs và crawl được kiểm tra.
- [ ] Backlinks và internal links quan trọng được cập nhật.
- [ ] Redirect được duy trì đủ lâu.

## 18. Bài tập tự kiểm tra

Một doanh nghiệp có hai website tại Việt Nam:

- **HomeHub:** website thương mại điện tử đa thương hiệu, có danh mục sản phẩm và trang bán hàng.
- **PureAir:** website thương hiệu máy lọc không khí, có trang giới thiệu thương hiệu, hướng dẫn sử dụng và hỗ trợ sau mua.

Doanh nghiệp quyết định tổ chức lại thành:
- **HomeHub:** tiếp tục bán nhiều thương hiệu.
- **PureAir:** website chính thức của thương hiệu PureAir, mở rộng thêm phiên bản tiếng Anh cho thị trường Singapore.

Các URL nguồn:

| ID | Website nguồn | URL | Vai trò |
|---|---|---|---|
| A | HomeHub | /pureair/model-a300 | Trang bán model A300 |
| B | HomeHub | /pureair/filters | Danh mục lõi lọc PureAir |
| C | HomeHub | /guides/choose-air-purifier | Hướng dẫn chọn máy lọc nhiều thương hiệu |
| D | PureAir | /about | Giới thiệu thương hiệu |
| E | PureAir | /support/clean-filter | Hướng dẫn vệ sinh bộ lọc |
| F | PureAir | /support/warranty-vn | Chính sách bảo hành tại Việt Nam |
| G | PureAir | /products/a300 | Trang giới thiệu model A300 |
| H | PureAir | /blog/air-quality | Bài kiến thức chất lượng không khí |

Thông tin bổ sung:
- A và G cùng nói về model A300 nhưng HomeHub có giá bán/tồn kho, PureAir có thông số và nội dung chính thức từ nhà sản xuất.
- B là danh mục bán hàng, không phải trang hỗ trợ.
- E có backlinks và organic clicks ổn định.
- F chỉ áp dụng cho Việt Nam.
- Doanh nghiệp muốn giữ trang hướng dẫn chọn máy đa thương hiệu trên HomeHub.
- PureAir Singapore có giá, chính sách và đơn vị đo có thể khác Việt Nam.

**Yêu cầu:**

1. Xác định website nào giữ nội dung bán hàng, nội dung thương hiệu và nội dung hỗ trợ.
2. Phân loại A–H thành Keep, Merge, Split, Rewrite/Localize hoặc Retire.
3. Quyết định URL A và G có nên hợp nhất hay giữ riêng; giải thích khác biệt intent và vai trò.
4. Lập URL mapping cho các URL nguồn và nêu redirect/status phù hợp.
5. Xác định URL nào cần giữ ở HomeHub và URL nào chuyển sang PureAir.
6. Đề xuất cấu trúc URL cho PureAir Việt Nam và Singapore.
7. Nêu canonical và hreflang cần có cho các phiên bản tương đương.
8. Giải thích vì sao không nên redirect mọi trang PureAir về HomeHub.
9. Xác định trường hợp có thể dùng Change of Address và trường hợp không dùng.
10. Nêu baseline, kiểm tra trước launch và metric theo dõi sau launch.

**Gợi ý tự đối chiếu:**
- A là trang bán hàng nên có thể tiếp tục ở HomeHub; G là trang sản phẩm/nguồn thông tin chính thức của PureAir nên có thể giữ riêng ở PureAir. Hai trang có thể liên kết qua lại nếu giúp người dùng, nhưng không mặc định duplicate vì mục đích khác nhau.
- B thuộc HomeHub vì là danh mục thương mại; có thể liên kết đến hướng dẫn chính thức trên PureAir.
- C tiếp tục ở HomeHub vì phục vụ lựa chọn giữa nhiều thương hiệu.
- D và E thuộc PureAir; E cần bảo toàn backlinks và organic clicks bằng mapping chính xác.
- F giữ ở phiên bản Việt Nam; tạo nội dung riêng cho Singapore nếu có chính sách tương ứng, không copy nguyên chính sách.
- H có thể giữ ở PureAir nếu nội dung còn phù hợp; cần xem intent và thị trường trước khi bản địa hóa.
- Nếu URL cũ chuyển domain/path, redirect vĩnh viễn đến URL tương ứng. Nếu nội dung không có đích thay thế, dùng 404/410 thay vì trang chủ.
- Với PureAir Việt Nam và Singapore, dùng URL riêng, self-canonical và hreflang reciprocal cho các trang thực sự tương đương. Không dùng hreflang cho trang bảo hành không có nội dung tương ứng ở Singapore.
- Change of Address chỉ dùng cho full domain/subdomain move đáp ứng điều kiện, không dùng để thông báo một vài URL được tách từ website nguồn sang nhiều domain đích.
- Theo dõi GSC, analytics, logs, index status, redirect errors, canonical/hreflang, organic clicks, leads và doanh thu theo từng brand/market.

### Câu hỏi củng cố

**Câu 1.** Vì sao phải xác định nội dung, thương hiệu và thị trường trước khi redirect?

**Gợi ý trả lời:** Ba yếu tố xác định trang đích có đúng nhu cầu và đối tượng hay không. Redirect chỉ dựa trên URL hoặc lượng traffic có thể chuyển người dùng đến nội dung sai.

**Câu 2.** Khi nào nhiều URL cũ có thể redirect về một URL mới?

**Gợi ý trả lời:** Khi nội dung đã được hợp nhất thực chất và trang đích bao quát đúng intent, thông tin quan trọng của các trang nguồn.

**Câu 3.** Có thể redirect một URL cũ đến nhiều URL mới không?

**Gợi ý trả lời:** Không. Một request URL chỉ nhận một đích redirect. Có thể giữ URL cũ làm hub hoặc chọn một đích phù hợp nhất.

**Câu 4.** Hreflang có thay thế canonical không?

**Gợi ý trả lời:** Không. Canonical chọn URL đại diện trong nhóm duplicate; hreflang thể hiện quan hệ giữa các phiên bản ngôn ngữ/khu vực tương đương.

**Câu 5.** Khi nào dùng Change of Address?

**Gợi ý trả lời:** Khi chuyển toàn bộ website từ một domain/subdomain nguồn sang một domain hoặc path đích phù hợp và đã triển khai redirect. Không dùng cho HTTP sang HTTPS hoặc chuyển một số path trong cùng site.

**Câu 6.** Vì sao không nên redirect mọi URL không còn tồn tại về trang chủ?

**Gợi ý trả lời:** Trang chủ thường không thay thế intent của URL cũ; người dùng bị chuyển sai và Google có thể xem là soft 404.

**Câu 7.** Vì sao cần theo dõi cả website nguồn và đích sau migration?

**Gợi ý trả lời:** Để xác nhận URL cũ được xử lý đúng, URL mới được crawl/index và traffic/chuyển đổi chuyển đúng sang website đích.

**Câu 8.** Một đợt giảm thứ hạng ngắn sau migration có đồng nghĩa migration thất bại không?

**Gợi ý trả lời:** Không. Có thể có dao động tạm thời khi Google crawl và xử lý lại URL. Cần kiểm tra lỗi kỹ thuật, mapping và xu hướng đủ dài trước khi kết luận.

## 19. Nguồn tham khảo

- **Google Search Central – Site Moves and Migrations (with URL changes):** https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes — chuẩn bị website mới, inventory, URL mapping, canonical, hreflang, redirects, sitemap, Change of Address và giám sát.
- **Google Search Central – Changing Your Web Hosting and SEO (no URL changes):** https://developers.google.com/search/docs/crawling-indexing/site-move-no-url-changes — quy trình chuyển hosting/CDN khi URL người dùng nhìn thấy không đổi.
- **Google Search Central – Redirects and Google Search:** https://developers.google.com/search/docs/crawling-indexing/301-redirects — redirect trong chuyển domain, gộp website và thay URL.
- **Google Search Console Help – Change of Address tool:** https://support.google.com/webmasters/answer/9370220 — phạm vi và điều kiện dùng công cụ Change of Address.
- **Google Search Central – Tell Google about localized versions of your page:** https://developers.google.com/search/docs/specialty/international/localized-versions — cách triển khai hreflang và quan hệ giữa các phiên bản địa phương.
- **Google Search Central – How to specify a canonical URL:** https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls — canonical và cách xử lý URL trùng lặp.

Tài liệu Google mô tả cách chuyển URL và cấu hình tín hiệu kỹ thuật trong migration. Quyết định nội dung thuộc brand hoặc market nào vẫn cần dựa trên chiến lược, quyền sở hữu, intent, thông tin sản phẩm và khả năng phục vụ của doanh nghiệp. Không có một cấu trúc domain duy nhất phù hợp với mọi mô hình.

## Kết luận

Lập bản đồ gộp hoặc chia website phải bắt đầu từ nội dung, thương hiệu và thị trường, sau đó mới quyết định website đích và URL đích. Kiểm kê cả URL, tài sản media, traffic, chuyển đổi và backlinks; phân loại nội dung thành giữ, hợp nhất, tách, viết lại/bản địa hóa hoặc retire. Mỗi URL nguồn cần một hành động rõ ràng. Nhiều URL có thể chuyển về một trang khi nội dung đã được hợp nhất thực chất; một URL không thể redirect đồng thời đến nhiều trang, nên cần giữ hub hoặc chọn một đích phù hợp. Sau khi mapping, đồng bộ redirect, canonical, hreflang, internal links và sitemap; kiểm thử trước launch và giám sát Search Console, analytics cùng logs sau launch. Đánh giá theo từng brand, market và tổng kết quả kinh doanh để phát hiện nơi bị mất nội dung hoặc traffic trong quá trình chuyển đổi.

