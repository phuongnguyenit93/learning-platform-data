# Xây dựng bản đồ URL cũ sang URL mới theo mức tương đương

Khi di chuyển website, thay đổi domain, cấu trúc đường dẫn hoặc hợp nhất nhiều website, mỗi URL cũ cần được xử lý theo nội dung và mục đích mà nó từng phục vụ. **Bản đồ URL (URL mapping)** là danh sách xác định URL cũ nào sẽ chuyển đến URL mới nào, vì sao hai trang được xem là tương đương và cách xử lý khi không còn trang thay thế phù hợp.

Một bản đồ tốt không chỉ ghép hai URL có slug giống nhau. Nó cần giữ được chủ đề, ý định tìm kiếm, phạm vi thông tin, ngôn ngữ/thị trường và nhu cầu của người dùng. URL cũ về hướng dẫn chọn máy lọc nước nên chuyển đến hướng dẫn chọn máy lọc nước tương ứng, không phải trang chủ hoặc một trang sản phẩm bất kỳ chỉ vì cùng thuộc ngành hàng.

Bài học này hướng dẫn thu thập danh sách URL cũ, chuẩn hóa dữ liệu, đánh giá mức tương đương, xử lý quan hệ một-một/nhiều-một/một-nhiều và URL không có đích, xây dựng bảng mapping, triển khai redirect, kiểm tra trước/sau migration và theo dõi kết quả. Mục tiêu là giúp người dùng đến đúng nội dung, giúp Google hiểu vị trí mới của trang và hạn chế lỗi mất URL, redirect sai hoặc soft 404.

## 1. URL mapping là gì và vì sao quan trọng?

URL mapping là bảng liên kết từng URL nguồn (URL cũ) với đích đến phù hợp trên website mới. Bảng này là đầu vào cho cấu hình redirect, cập nhật internal links, canonical, hreflang, sitemap và kế hoạch kiểm thử.

Ví dụ đơn giản:

| URL cũ | URL mới | Quyết định |
|---|---|---|
| `https://old.example.com/blog/chon-may-loc-nuoc.html` | `https://new.example.com/huong-dan/chon-may-loc-nuoc/` | Redirect vĩnh viễn vì cùng chủ đề và intent |
| `https://old.example.com/may-loc-nuoc-ro/` | `https://new.example.com/may-loc-nuoc/` | Chỉ redirect nếu trang mới thực sự bao phủ nội dung/nhu cầu của trang RO cũ |
| `https://old.example.com/tin-khuyen-mai-2020/` | Không có | Trả 404/410 nếu nội dung đã hết hạn và không có trang tương đương |

URL mapping giúp:

- Giữ trải nghiệm cho người dùng đến từ bookmark, kết quả tìm kiếm hoặc liên kết ngoài.
- Hướng Googlebot từ URL cũ đến trang mới tương ứng.
- Hạn chế lỗi 404 không cần thiết và redirect đến nội dung không liên quan.
- Bảo toàn cơ hội chuyển đổi và giá trị từ liên kết bên ngoài.
- Tạo danh sách có thể kiểm tra, phân công và theo dõi sau khi chuyển đổi.

Google khuyến nghị chuẩn bị URL mapping trước khi bật redirect, cập nhật liên kết/canonical/hreflang và theo dõi cả website cũ lẫn mới trong quá trình di chuyển. <https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes>

## 2. Xác định phạm vi migration trước khi lập bản đồ

Không phải mọi thay đổi hạ tầng đều cần đổi URL. Trước khi tạo mapping, xác định chính xác điều gì đang thay đổi.

| Loại thay đổi | Ví dụ | Có cần mapping URL theo từng trang? |
|---|---|---|
| Đổi domain | `old.example.com` sang `new.example.com` | Có, trừ khi quy tắc đường dẫn tương đương hoàn toàn và có thể dùng redirect theo mẫu đã kiểm thử |
| HTTP sang HTTPS | `http://example.com/a` sang `https://example.com/a` | Cần xác nhận quy tắc chuyển toàn bộ URL, nhưng thường có thể dùng rule nhất quán nếu path không đổi |
| Đổi cấu trúc path | `/p?id=12` sang `/san-pham/may-loc-x/` | Có, cần ánh xạ theo nội dung hoặc ID |
| Đổi CMS | CMS cũ sang CMS mới, URL có thể đổi | Có nếu URL thay đổi; nếu giữ nguyên URL thì tập trung kiểm thử hạ tầng |
| Hợp nhất nhiều website | Hai domain thành một domain mới | Có, cần mapping riêng cho từng domain nguồn |
| Chỉ đổi hosting/CDN | URL hiển thị không đổi | Không cần URL mapping nếu URL không thay đổi; vẫn cần kiểm thử crawl, DNS, TLS và response |
| Đổi ngôn ngữ/thị trường | `/en/` sang domain hoặc path locale mới | Có, phải giữ đúng ngôn ngữ và thị trường tương đương |

Đề bài của bài học là xây dựng bản đồ URL cũ sang URL mới theo mức tương đương. Vì vậy, trọng tâm là migration có thay đổi URL hoặc có nội dung được di chuyển/hợp nhất.

## 3. Thu thập đầy đủ danh sách URL cũ

Sai lầm phổ biến là chỉ lấy URL từ sitemap cũ. Sitemap thường không bao gồm mọi URL từng có giá trị, đặc biệt là URL cũ, trang đã bỏ khỏi sitemap, file media, landing page chiến dịch và URL vẫn nhận backlink.

### 3.1. Các nguồn dữ liệu nên kết hợp

| Nguồn | Có thể tìm được | Vai trò trong mapping |
|---|---|---|
| XML sitemap cũ | URL canonical từng được khai báo | Điểm bắt đầu để kiểm kê trang quan trọng |
| CMS/database export | URL, ID, title, loại nội dung, trạng thái publish | Danh sách nội dung có hệ thống và metadata |
| Crawl website cũ | URL có thể khám phá qua internal links | Phát hiện trang, redirect, canonical và link depth |
| Search Console | Page có impressions/clicks, liên kết đến site | Ưu tiên URL có hiệu suất tìm kiếm hoặc backlink |
| Analytics | Landing page, sessions, conversions, revenue | Tìm URL có giá trị kinh doanh và traffic thực |
| Server/CDN logs | URL được request gần đây, status code, referrer, bot | Tìm URL còn được người dùng hoặc crawler truy cập |
| Backlink tools/Search Console Links | URL nhận liên kết từ website khác | Ưu tiên giữ đích cho URL có tín hiệu liên kết |
| Tài liệu marketing | Landing page quảng cáo, email, QR, social profile | Tránh làm hỏng các nguồn traffic ngoài tìm kiếm |
| Thư viện media | Ảnh, video, PDF, tài liệu tải xuống | Lập kế hoạch cho URL file được nhúng hoặc chia sẻ |

Google khuyến nghị bắt đầu từ sitemap, analytics/server logs và dữ liệu liên kết; đồng thời lưu ý ảnh, video, JavaScript và CSS cũng có thể có URL cần được chuyển theo kế hoạch. <https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes>

### 3.2. Chọn khoảng thời gian cho dữ liệu traffic/log

Không nên chỉ lấy log của vài ngày gần nhất. Một số trang có tính mùa vụ hoặc chỉ nhận traffic trong một số đợt. Chọn khoảng thời gian đủ để thấy:

- URL có traffic thường xuyên.
- URL chỉ có traffic theo mùa hoặc chiến dịch.
- URL có backlink nhưng ít organic clicks.
- URL Googlebot vẫn crawl dù người dùng ít truy cập.
- URL cũ đã rời sitemap nhưng còn được truy cập.

Với website lớn, có thể ưu tiên URL theo impressions, clicks, conversions, backlinks và số lần được crawl. Tuy nhiên, không nên loại URL chỉ vì traffic kỳ gần nhất bằng 0.

### 3.3. Lấy cả URL có biến thể

Kiểm tra các biến thể có thể tạo URL riêng:

- HTTP và HTTPS.
- www và non-www.
- Chữ hoa/chữ thường trong path.
- Có/không có dấu `/` cuối đường dẫn.
- URL có query parameters.
- URL có encoding hoặc ký tự tiếng Việt.
- Phiên bản locale/ngôn ngữ.
- Trang phân trang, filter, sort và biến thể sản phẩm.
- File PDF, ảnh, video và tài nguyên được liên kết trực tiếp.

Không tự động coi mọi biến thể là một URL giống nhau. Path có phân biệt chữ hoa/chữ thường tùy máy chủ; query parameter có thể chứa ID sản phẩm hoặc bộ lọc có ý nghĩa. Chỉ chuẩn hóa khi đã xác nhận hành vi của website cũ.

## 4. Chuẩn hóa và khử trùng lặp danh sách URL

Sau khi thu thập, hợp nhất các nguồn thành một inventory duy nhất. Mỗi URL cũ cần có một bản ghi chuẩn để tránh tạo nhiều redirect rule xung đột.

### 4.1. Các bước chuẩn hóa

1. Lưu URL đầy đủ ban đầu để có thể truy ngược nguồn.
2. Tách scheme, hostname, path, query và fragment.
3. Chuẩn hóa hostname theo quy ước của migration.
4. Xác định quy tắc dấu `/` cuối path.
5. Kiểm tra percent-encoding và ký tự Unicode.
6. Phân loại query parameters: định danh nội dung, filter/sort, tracking hoặc không rõ.
7. Đối chiếu redirect hiện có và canonical cũ.
8. Khử trùng lặp theo URL chuẩn đã xác minh, nhưng giữ danh sách alias để kiểm tra.

### 4.2. Không thay đổi path một cách mù quáng

Hostname thường không phân biệt chữ hoa/chữ thường, nhưng path có thể phân biệt tùy máy chủ và ứng dụng. Ví dụ `/News/` và `/news/` có thể là hai route khác nhau trên một hệ thống. Không lowercase toàn bộ URL trước khi kiểm tra response.

Tương tự, không tự xóa mọi query string. Ví dụ:

- `?utm_source=newsletter`: tham số đo lường, thường không tạo nội dung riêng.
- `?id=123`: có thể là định danh nội dung cũ, cần dùng để xác định đúng trang mới.
- `?color=blue`: có thể là biến thể sản phẩm hoặc filter; cần kiểm tra trang mới có route tương ứng hay không.
- `?page=2`: có thể là trang phân trang có nội dung riêng.

### 4.3. Xử lý fragment/hash

Fragment như `#reviews` thường chỉ điều hướng đến một phần trong tài liệu và không được gửi trong HTTP request đến server. Nếu website cũ dùng hash-based routing, cần kiểm tra cách ứng dụng xử lý route đó. Không tạo redirect server riêng cho mọi fragment nếu server không nhận được fragment.

### 4.4. Lưu cả URL gốc và URL chuẩn

Nên có ít nhất hai cột:

- `old_url_raw`: chuỗi URL lấy từ nguồn.
- `old_url_normalized`: URL đã chuẩn hóa theo quy tắc đã xác minh.

Điều này giúp kiểm tra trường hợp một URL được ghi nhận dưới nhiều dạng nhưng cần redirect về cùng đích.

## 5. Đánh giá mức tương đương giữa trang cũ và trang mới

Tiêu chí quan trọng nhất là mức tương đương về **nội dung và mục đích người dùng**, không phải độ giống nhau của URL.

### 5.1. Năm tiêu chí chính

| Tiêu chí | Câu hỏi cần trả lời |
|---|---|
| Chủ đề/entity | Hai trang có nói về cùng sản phẩm, dịch vụ, địa điểm, chủ thể hoặc vấn đề không? |
| Search intent | Người dùng truy cập trang cũ muốn làm gì: tìm hiểu, so sánh, mua, đăng nhập, tải file hay nhận hỗ trợ? Trang mới có đáp ứng cùng mục tiêu không? |
| Content coverage | Trang mới có giữ được thông tin quan trọng, phạm vi và câu trả lời chính của trang cũ không? |
| Ngôn ngữ/thị trường | Trang mới có cùng ngôn ngữ, locale, currency, khu vực và đối tượng phục vụ không? |
| Format/use case | Trang mới có cùng loại trải nghiệm cần thiết: bài viết, danh mục, sản phẩm, tài liệu tải, video hay công cụ không? |

### 5.2. Ví dụ tương đương cao

Trang cũ `/blog/cach-ve-sinh-may-loc-nuoc/` là bài hướng dẫn từng bước vệ sinh máy lọc nước. Trang mới `/huong-dan/ve-sinh-may-loc-nuoc/` giữ cùng hướng dẫn, cảnh báo an toàn và lịch bảo dưỡng. Đây là một đích tương đương cao dù slug khác.

### 5.3. Ví dụ tương đương thấp

Trang cũ `/huong-dan-chon-may-loc-nuoc/` chuyển đến `/may-loc-nuoc/` là danh mục sản phẩm chỉ có danh sách hàng hóa, không có tiêu chí lựa chọn hoặc hướng dẫn. Hai trang cùng chủ đề nhưng intent và content coverage khác nhau. Không nên mặc định đây là đích tương đương.

### 5.4. Không dùng title hoặc slug làm tiêu chí duy nhất

Slug giống nhau có thể chứa nội dung khác sau khi redesign. Slug khác nhau có thể vẫn là cùng trang sau khi đổi taxonomy. Hãy so sánh title, H1, nội dung chính, intent, entity, locale, metadata và hành vi của người dùng.

### 5.5. Đánh giá theo nội dung cũ và đích mới

Với từng URL:

1. Đọc title, H1 và mô tả cũ.
2. Xác định mục tiêu chính của trang.
3. Ghi các chủ đề/thuộc tính bắt buộc phải giữ.
4. Tìm ứng viên trên website mới theo nội dung và taxonomy.
5. So sánh trang mới có đáp ứng đầy đủ nhu cầu không.
6. Ghi lý do chọn hoặc loại ứng viên.
7. Đưa trường hợp không rõ vào hàng chờ review thủ công.

## 6. Các kiểu quan hệ giữa URL cũ và URL mới

Mỗi URL cũ chỉ có thể chuyển hướng đến một đích cụ thể trong một response redirect. Quan hệ nội dung giữa tập URL cũ và mới có thể có nhiều dạng; cần nhận diện trước khi viết rule.

### 6.1. Một URL cũ sang một URL mới (1:1)

Đây là trường hợp rõ nhất: nội dung được chuyển nguyên vẹn hoặc cập nhật nhưng vẫn giữ cùng chủ đề, intent và đối tượng.

| URL cũ | URL mới | Quyết định |
|---|---|---|
| `/blog/chon-may-loc-nuoc.html` | `/huong-dan/chon-may-loc-nuoc/` | 301/308 trực tiếp |
| `/san-pham/may-loc-x-123` | `/may-loc-nuoc/model-x-123/` | 301/308 trực tiếp nếu đúng sản phẩm |

### 6.2. Nhiều URL cũ về một URL mới (N:1)

Có thể xảy ra khi nội dung trùng lặp hoặc nhiều trang cũ được hợp nhất thành một trang mới. Redirect nhiều URL cũ về một trang mới chỉ hợp lý khi trang đích thực sự bao phủ nhu cầu/nội dung chính của từng trang nguồn.

Ví dụ hai trang cũ về máy lọc nước RO và Nano được hợp nhất thành một trang hướng dẫn so sánh RO/Nano có đầy đủ nội dung của cả hai. Nếu trang mới chỉ là danh mục chung không có phần so sánh, mapping này có thể không tương đương.

### 6.3. Một URL cũ được tách thành nhiều URL mới (1:N)

Redirect không thể gửi cùng một URL cũ đến nhiều URL mới cùng lúc. Nếu một bài tổng hợp cũ được tách thành nhiều bài chi tiết:

1. Tạo một trang tổng quan/hub mới giữ lại chủ đề và mục đích chính của bài cũ.
2. Trang hub tóm lược nội dung quan trọng và liên kết đến các bài chi tiết.
3. Map URL cũ đến trang hub nếu trang này là đích tương đương nhất.
4. Nếu không thể tạo trang tổng quan có giá trị, giữ trang cũ hoặc chọn một đích duy nhất có mức tương đương cao nhất; không redirect ngẫu nhiên đến một bài con.

Ví dụ bài cũ `/huong-dan-bao-tri-dieu-hoa/` được tách thành bài vệ sinh, thay lọc, kiểm tra gas và xử lý lỗi. Trang mới `/huong-dan-bao-tri-dieu-hoa/` nên đóng vai trò tổng quan, liên kết đến bốn bài chi tiết.

### 6.4. Không có trang tương đương (1:0)

Nếu nội dung đã bị loại bỏ và không có trang mới phục vụ cùng nhu cầu:

- Trả `404 Not Found` nếu URL không còn tồn tại.
- Trả `410 Gone` nếu nội dung đã bị xóa có chủ đích và không có kế hoạch khôi phục.
- Không redirect hàng loạt về homepage, trang chủ đề rộng hoặc một trang không liên quan.

404/410 là cách thể hiện nội dung không còn có sẵn. Nếu trang đã được hợp nhất thực sự vào một trang mới, có thể redirect đến trang hợp nhất đó.

### 6.5. URL mới không có URL cũ tương ứng (0:1)

Trang mới được tạo trong quá trình tái cấu trúc có thể không có nguồn cũ. Không cần tạo redirect giả cho URL mới. Hãy đưa URL mới vào internal links, sitemap và cấu trúc điều hướng phù hợp.

### 6.6. Quan hệ N:N cần được giải quyết thành từng dòng

Một cụm nội dung có thể được tái cấu trúc thành nhiều cụm khác. Tuy nhiên, bảng mapping cuối cùng vẫn cần quyết định rõ cho từng URL cũ: một đích duy nhất, một quy tắc có thể xác định duy nhất, hoặc không redirect. Không để một dòng có nhiều destination không có quy tắc lựa chọn.

## 7. Quy trình tìm URL mới tương đương

### Bước 1 — Phân loại URL cũ

Gắn loại trang: homepage, category, product, article, local landing page, support, account, campaign, media, PDF, video hoặc utility page.

### Bước 2 — Xác định intent và thuộc tính bắt buộc

Ví dụ:

- Trang sản phẩm: đúng model/SKU, biến thể, giá trị sử dụng và availability.
- Trang danh mục: đúng loại sản phẩm và phạm vi danh mục.
- Bài hướng dẫn: đúng câu hỏi, chủ đề và mức độ chi tiết.
- Trang địa phương: đúng địa điểm và dịch vụ.
- Trang hỗ trợ: đúng vấn đề hoặc quy trình hỗ trợ.
- PDF/tài liệu: đúng phiên bản tài liệu và mục đích tải xuống.

### Bước 3 — Tìm ứng viên theo nhiều tín hiệu

- ID nội dung hoặc SKU trong CMS/database.
- Redirect rule hiện có.
- Slug và title.
- H1, topic và entity.
- Breadcrumb/category cũ và mới.
- Internal links trỏ đến trang.
- Query, landing page và conversion data.
- Ngôn ngữ/locale và thị trường.

### Bước 4 — So sánh nội dung và intent

Đọc trang đích mới, không chỉ xem URL. Kiểm tra nội dung cũ có được chuyển đủ không, trang mới có phục vụ cùng nhiệm vụ không và có thông tin nào bị mất.

### Bước 5 — Chọn loại quan hệ

Gắn nhãn `ONE_TO_ONE`, `MANY_TO_ONE`, `ONE_TO_MANY_HUB`, `NO_EQUIVALENT` hoặc `NEW_ONLY`. Ghi rõ lý do.

### Bước 6 — Review thủ công các trường hợp rủi ro

Ưu tiên review URL có traffic, backlink, conversion, chủ đề nhạy cảm, locale quan trọng, query parameters phức tạp hoặc nhiều ứng viên tương đương.

### Bước 7 — Chốt đích cuối cùng

Mỗi URL cũ có một destination cuối cùng đã được xác nhận, hoặc quyết định không redirect. Đừng để rule chuyển đến URL trung gian rồi lại phải chuyển tiếp.

## 8. Mô hình chấm điểm hỗ trợ review

Với website lớn, có thể dùng rubric nội bộ để sắp xếp các ứng viên. Đây là công cụ quản lý chất lượng mapping, không phải thang điểm của Google.

Chấm từng tiêu chí từ 0 đến 2:

| Tiêu chí | 0 điểm | 1 điểm | 2 điểm |
|---|---|---|---|
| Chủ đề/entity | Khác chủ đề | Liên quan rộng | Cùng chủ đề/entity |
| Intent | Khác mục đích | Đáp ứng một phần | Cùng mục đích |
| Content coverage | Không giữ nội dung chính | Giữ một phần | Bao phủ nội dung cần thiết |
| Locale/audience | Sai ngôn ngữ/thị trường | Gần tương đương | Đúng locale và đối tượng |
| Format/use case | Khác loại trải nghiệm | Có thể dùng thay thế một phần | Phục vụ cùng tác vụ |

Diễn giải nội bộ gợi ý:

- **8–10 điểm:** ứng viên mạnh, vẫn cần kiểm tra URL và nội dung đích.
- **5–7 điểm:** cần review thủ công hoặc bổ sung nội dung để đạt tương đương.
- **0–4 điểm:** thường không nên redirect; tìm ứng viên khác hoặc xử lý 404/410.

Điểm cao không tự động cho phép redirect. Đích đến vẫn phải trả response phù hợp, truy cập được, canonical/indexability đúng và không tạo vòng lặp.

## 9. Thiết kế cấu trúc bảng URL mapping

Nên lưu bảng ở CSV hoặc spreadsheet có kiểm soát phiên bản. Một dòng đại diện cho một URL cũ chuẩn hóa.

### 9.1. Các cột khuyến nghị

| Cột | Ý nghĩa |
|---|---|
| `old_url_raw` | URL nguyên bản từ nguồn |
| `old_url_normalized` | URL cũ sau chuẩn hóa |
| `old_page_type` | Loại trang cũ |
| `old_title` | Title hoặc tên nội dung cũ |
| `old_intent` | Intent chính của URL cũ |
| `old_clicks` / `old_impressions` | Hiệu suất tìm kiếm nền nếu có |
| `old_sessions` / `old_conversions` | Giá trị analytics nếu có |
| `old_backlinks` | Số lượng hoặc mức ưu tiên backlink |
| `new_url_candidate` | URL mới được đề xuất |
| `new_url_final` | URL đích đã duyệt |
| `relationship_type` | 1:1, N:1, 1:N hub, no-match... |
| `equivalence_score` | Điểm review nội bộ nếu dùng |
| `decision_reason` | Lý do chọn đích hoặc không redirect |
| `redirect_type` | 301, 308, 302, 307 hoặc none |
| `query_policy` | Giữ, bỏ hoặc chuyển đổi query parameters |
| `owner` | Người chịu trách nhiệm review |
| `mapping_status` | Trạng thái xử lý |
| `test_status` | Kết quả kiểm tra sau triển khai |
| `notes` | Ngoại lệ và thông tin bổ sung |

### 9.2. Trạng thái quản lý gợi ý

- `DISCOVERED`: URL được tìm thấy trong inventory.
- `CANDIDATE`: đã có URL mới tiềm năng.
- `NEEDS_REVIEW`: chưa đủ bằng chứng về tương đương.
- `APPROVED`: đích đã được duyệt.
- `NO_EQUIVALENT`: không có trang thay thế phù hợp.
- `IMPLEMENTED`: redirect/rule đã triển khai.
- `VERIFIED`: đã kiểm tra response và đích cuối.
- `EXCEPTION`: cần xử lý riêng hoặc đang chờ quyết định.

Không dùng một trạng thái chung như “Done” cho cả mapping, triển khai và kiểm thử; ba việc này có thể hoàn thành ở các thời điểm khác nhau.

### 9.3. Ví dụ bảng mapping

```csv
old_url,new_url,relationship_type,redirect_type,decision_reason,mapping_status
https://old.example.com/blog/chon-may-loc.html,https://new.example.com/huong-dan/chon-may-loc/,ONE_TO_ONE,301,Cùng intent hướng dẫn lựa chọn,APPROVED
https://old.example.com/ro/,https://new.example.com/may-loc-nuoc/,MANY_TO_ONE,301,Trang mới bao phủ danh mục RO,NEEDS_REVIEW
https://old.example.com/nano/,https://new.example.com/may-loc-nuoc/,MANY_TO_ONE,301,Trang mới bao phủ danh mục Nano,NEEDS_REVIEW
https://old.example.com/promo-2020/, ,NO_EQUIVALENT,NONE,Chiến dịch đã kết thúc và không có nội dung thay thế,NO_EQUIVALENT
```

Đây là dữ liệu giả định. Hai dòng `ro/` và `nano/` chỉ được duyệt khi nội dung trang đích thật sự bao phủ intent và thông tin quan trọng của cả hai trang cũ.

## 10. Ưu tiên URL cần mapping trước

Không phải mọi URL đều có mức rủi ro như nhau. Ưu tiên review theo tác động nếu URL bị mất hoặc redirect sai.

### 10.1. Nhóm ưu tiên cao

- URL tạo nhiều organic clicks/impressions.
- Landing page có nhiều conversions hoặc doanh thu.
- Trang có nhiều backlink chất lượng hoặc referral traffic.
- Trang thương hiệu, danh mục cốt lõi, sản phẩm chủ lực.
- URL có traffic theo mùa nhưng sắp bước vào mùa cao điểm.
- Trang có vai trò trong cấu trúc nội bộ hoặc điều hướng chính.
- Trang locale/thị trường quan trọng.

### 10.2. Nhóm ưu tiên trung bình

- Trang có traffic ổn định ở mức vừa.
- Nội dung hỗ trợ hành trình người dùng.
- Trang có backlink hoặc impressions nhưng ít conversions.
- Trang có thể hợp nhất vào hub mới nếu giữ đủ nội dung.

### 10.3. Nhóm cần xem xét riêng

- Trang đăng nhập, tài khoản, thanh toán hoặc dữ liệu cá nhân.
- URL chứa token, session hoặc tham số nhạy cảm.
- Nội dung pháp lý, chính sách, tài liệu phiên bản cũ.
- Trang có nghĩa vụ lưu trữ hoặc yêu cầu tuân thủ.
- File media được nhúng trong website hoặc liên kết trực tiếp.

Không redirect trang tài khoản hoặc giao dịch sang trang nội dung chung nếu làm thay đổi chức năng người dùng cần. Với nội dung nhạy cảm, phối hợp chủ sở hữu sản phẩm/pháp lý trước khi quyết định giữ, chuyển hoặc xóa.

## 11. Quy tắc xử lý URL parameters và biến thể

Query parameters là một nguồn lỗi mapping phổ biến vì cùng một path có thể đại diện cho nội dung hoặc trạng thái khác nhau.

### 11.1. Phân loại parameters

| Loại parameter | Ví dụ | Cách xử lý gợi ý |
|---|---|---|
| Content identifier | `?id=123` | Dùng ID để tìm đúng trang mới; có thể bỏ parameter khi redirect đến path mới |
| Tracking | `?utm_source=email` | Thường không cần tạo đích nội dung riêng; quyết định giữ/bỏ theo yêu cầu attribution |
| Sort | `?sort=price` | Thường không cần redirect riêng nếu trạng thái sort không phải nội dung độc lập |
| Filter | `?color=blue` | Kiểm tra có trang filter hữu ích và được giữ lại hay không |
| Pagination | `?page=2` | Xác định nội dung trang 2 có tương đương và còn tồn tại không |
| Variant/SKU | `?variant=123` | Phải giữ đúng biến thể sản phẩm nếu nó thay đổi nội dung hoặc lựa chọn mua |
| Search query | `?q=...` | Không mặc định chuyển tất cả tìm kiếm nội bộ về một trang cố định |

### 11.2. Không làm mất ID trước khi tìm đích

Nếu URL cũ `/product.php?id=123` được chuẩn hóa thành `/product.php`, thông tin để xác định sản phẩm đã mất. Hãy dùng ID để tra cứu destination trước, sau đó mới tạo URL đích cuối cùng.

### 11.3. Tránh tạo vô hạn URL redirect

Nếu website có hàng triệu biến thể filter/sort, không nhất thiết tạo một dòng mapping cho mọi tổ hợp. Có thể dùng rule theo mẫu đã kiểm thử, nhưng phải bảo đảm:

- Rule chỉ áp dụng cho nhóm URL dự kiến.
- Parameter có ý nghĩa được giữ hoặc chuyển đúng.
- Parameter không hợp lệ không tạo redirect loop.
- Không biến URL filter không có đích thành trang danh mục sai intent.
- Không làm mất các query quan trọng cho chức năng người dùng.

### 11.4. Quyết định trailing slash và encoding

Chọn một quy tắc URL canonical trên website mới, ví dụ luôn có dấu `/` cuối cho page path. Đảm bảo redirect đi thẳng đến dạng canonical đó. Kiểm tra URL có dấu tiếng Việt, ký tự `%20`, dấu `+`, dấu `&` và ký tự Unicode để tránh encode/decode sai.

## 12. Xử lý ngôn ngữ, quốc gia và hreflang

Với website đa ngôn ngữ, trang tương đương phải phục vụ đúng ngôn ngữ và thị trường. Không redirect mọi URL cũ sang phiên bản tiếng Anh hoặc homepage mới.

### 12.1. Mapping theo locale

Ví dụ:

| URL cũ | URL mới | Đánh giá |
|---|---|---|
| `/vi/huong-dan/chon-may/` | `/vi/huong-dan/chon-may-loc/` | Cùng tiếng Việt và intent |
| `/en/guides/water-filter/` | `/en/guides/choosing-a-water-filter/` | Cùng tiếng Anh và intent |
| `/fr/guides/filtre-eau/` | `/en/guides/choosing-a-water-filter/` | Không tương đương ngôn ngữ; cần tìm bản tiếng Pháp hoặc quyết định khác |

### 12.2. Cập nhật hreflang

Sau migration, cập nhật mọi annotation hreflang để trỏ đến URL mới tương ứng. Kiểm tra các URL trong cluster có tham chiếu hai chiều và đúng mã ngôn ngữ/quốc gia. Canonical và hreflang cần nhất quán với URL đích.

### 12.3. Không redirect theo IP một cách máy móc

Không ép tất cả người dùng hoặc crawler sang một locale chỉ dựa trên IP nếu điều đó khiến họ không thể truy cập phiên bản khác. Duy trì liên kết chọn ngôn ngữ rõ ràng và đảm bảo crawler có thể truy cập các URL locale cần thiết.

## 13. Xử lý nội dung hợp nhất, xóa hoặc thay thế

### 13.1. Hợp nhất nội dung trùng lặp

Khi nhiều bài cũ được hợp nhất:

1. Xác định chủ đề/intent chung.
2. Bảo đảm trang mới bao phủ thông tin quan trọng từ từng bài.
3. Loại nội dung trùng nhưng giữ các phần độc đáo còn giá trị.
4. Chọn một URL canonical mới.
5. Redirect từng URL cũ đến URL hợp nhất nếu trang mới thực sự tương đương.
6. Cập nhật internal links và sitemap.

### 13.2. Nội dung đã hết hạn nhưng có trang thay thế

Ví dụ trang thông báo lịch bảo trì năm cũ có thể được thay bằng trang thông tin bảo trì hiện hành nếu intent của người dùng vẫn là tìm lịch/quy trình bảo trì. Đánh giá xem trang mới có trả lời nhu cầu cũ hay chỉ cùng chủ đề.

### 13.3. Nội dung đã xóa và không có thay thế

Trả 404 hoặc 410 đúng nghĩa. Không cần tạo trang giả chỉ để tránh 404. Nếu người dùng cần giải thích, trang lỗi có thể cung cấp điều hướng hữu ích nhưng response HTTP vẫn cần phản ánh trạng thái không tìm thấy nếu URL thực sự không tồn tại.

### 13.4. Sản phẩm ngừng bán

Không có một quyết định chung cho mọi sản phẩm:

- Nếu có model kế nhiệm thực sự tương đương, có thể redirect đến trang sản phẩm thay thế và giải thích quan hệ.
- Nếu sản phẩm vẫn có nhu cầu hỗ trợ/tài liệu, cân nhắc giữ trang lưu trữ với trạng thái hết hàng và link đến sản phẩm thay thế.
- Nếu trang không còn nội dung hữu ích và không có đích tương đương, dùng 404/410.

Không redirect sản phẩm ngừng bán đến homepage hoặc một sản phẩm khác chỉ vì cùng danh mục.

## 14. Từ bản đồ URL đến redirect strategy

Sau khi mapping được duyệt, mới chuyển nó thành redirect rules.

### 14.1. Redirect vĩnh viễn

Với URL đã chuyển hẳn, ưu tiên server-side permanent redirect như `301` hoặc `308`. Google dùng redirect vĩnh viễn như một tín hiệu cho biết đích mới nên được xem là canonical. <https://developers.google.com/search/docs/crawling-indexing/301-redirects>

### 14.2. Redirect tạm thời

`302` hoặc `307` phù hợp khi thay đổi thực sự chỉ tạm thời và URL nguồn dự kiến được dùng lại. Không dùng redirect tạm thời cho migration vĩnh viễn chỉ vì muốn “thử trước” sau khi cutover.

### 14.3. Một bước đến đích cuối

Tránh redirect chain:

```text
old URL A -> old URL B -> new URL C
```

Ưu tiên:

```text
old URL A -> new URL C
```

Nếu domain và path cùng thay đổi, rule nên chuyển trực tiếp URL cũ đầy đủ đến URL mới cuối cùng thay vì chuyển domain trước rồi mới đổi path. Redirect chain làm tăng latency và có thể khiến một số client không theo hết.

### 14.4. Không redirect hàng loạt về homepage

Redirect nhiều URL cũ không liên quan về một trang homepage hoặc trang danh mục rộng có thể gây nhầm lẫn cho người dùng và bị xem như soft 404. Chỉ redirect nhiều URL về một trang mới khi nội dung đã được hợp nhất thật sự và trang mới đáp ứng nhu cầu của các URL cũ.

### 14.5. Thời gian giữ redirect

Google khuyến nghị giữ redirect càng lâu càng tốt, thường ít nhất một năm để crawler có thời gian xử lý và các liên kết ngoài được chuyển tín hiệu. Nếu dùng Change of Address tool, tài liệu Help quy định thời gian tối thiểu riêng của công cụ; hãy tuân thủ hướng dẫn công cụ và giữ redirect lâu hơn khi vẫn còn traffic/backlink đến URL cũ. <https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes>

## 15. Cập nhật URL trên website mới

Mapping chỉ là một phần của migration. Sau khi xác định URL đích, cần đồng bộ mọi tín hiệu trên website mới.

### 15.1. Canonical

Mỗi trang mới nên có canonical tự tham chiếu đến URL canonical mới. Không để canonical trỏ ngược về URL cũ sau khi migration hoàn tất.

### 15.2. Internal links

Cập nhật navigation, breadcrumb, contextual links, related products/articles, footer và link trong nội dung để trỏ trực tiếp đến URL mới. Không phụ thuộc vào redirect cho mọi lần điều hướng nội bộ.

### 15.3. Sitemap

Sitemap mới nên chứa URL mới canonical, truy cập được và đủ điều kiện index. Không đưa URL redirect, 404, noindex hoặc URL trùng lặp vào sitemap mới.

### 15.4. Hreflang

Thay mọi URL cũ trong hreflang bằng URL mới tương ứng, kiểm tra mã ngôn ngữ/khu vực và liên kết hai chiều.

### 15.5. Structured data và metadata

Kiểm tra `url`, `@id`, `mainEntityOfPage`, breadcrumb, product URL, image URL và các trường tham chiếu domain/path cũ trong structured data. Cập nhật Open Graph, social metadata, feed, email template và các link tải file khi cần.

### 15.6. Robots và noindex

Xác nhận website mới không còn robots.txt hoặc `noindex` được bật chỉ để chặn môi trường staging. Kiểm tra các trang mới quan trọng có thể crawl và index theo mục tiêu. Không chặn URL cũ trước khi Google có thể truy cập redirect.

## 16. Kiểm thử bản đồ và redirect trước khi launch

Không chỉ kiểm tra một vài URL đại diện. Mapping cần có kiểm thử tự động và review thủ công theo mức rủi ro.

### 16.1. Kiểm tra tính đầy đủ của mapping

- Mọi URL cũ trong inventory đều có quyết định.
- Không có URL cũ trùng lặp với hai destination khác nhau nếu không có rule phân biệt rõ.
- Không có destination để trống khi trạng thái là APPROVED.
- Mỗi destination mới tồn tại và trả response dự kiến.
- URL không có tương đương được đánh dấu NO_EQUIVALENT, không bị bỏ quên.
- Các URL có traffic/backlink quan trọng đã được review.

### 16.2. Kiểm tra redirect

Với mỗi URL cũ hoặc toàn bộ tập URL nếu có thể, xác minh:

1. Request URL cũ trả status `301` hoặc `308` cho migration vĩnh viễn.
2. Header `Location` trỏ đúng URL mới đã duyệt.
3. URL mới trả `200 OK`.
4. URL mới không tiếp tục redirect sang URL khác.
5. Không có loop hoặc chain.
6. Trang đích có nội dung tương đương, canonical đúng và không bị noindex/robots chặn ngoài ý muốn.
7. Query parameters được giữ/bỏ/chuyển đúng quy tắc.
8. URL không có đích phù hợp trả 404/410 như quyết định.

### 16.3. Kiểm tra mẫu theo nhóm

Review mẫu URL theo:

- Template: product, category, article, local, support.
- Relationship: 1:1, N:1, 1:N hub, no-match.
- Locale/language.
- Query parameters.
- URL có traffic/backlink cao.
- Rule wildcard/regex.

Các URL quan trọng nên được kiểm tra toàn bộ. Với rule theo mẫu, kiểm tra cả trường hợp khớp và trường hợp không được phép khớp để tránh redirect nhầm.

### 16.4. Kiểm thử bằng command line

Ví dụ dùng `curl` để xem header và redirect chain:

```bash
curl -sS -I -L --max-redirs 10 https://old.example.com/blog/chon-may-loc-nuoc.html
```

Khi kiểm tra, đọc toàn bộ chuỗi response và URL cuối cùng, không chỉ xem status cuối. Với danh sách lớn, có thể dùng crawler hoặc script đọc CSV mapping, gửi request và xuất kết quả theo từng dòng. Giới hạn tốc độ request để không gây tải không cần thiết lên máy chủ.

### 16.5. Kiểm tra thủ công trải nghiệm người dùng

Mở một số URL cũ từ bookmark hoặc link ngoài để xác nhận người dùng được đưa đến nội dung phù hợp. Kiểm tra mobile, ngôn ngữ, đăng nhập, biến thể sản phẩm và file download khi có liên quan.

## 17. Ví dụ xây dựng bản đồ cho một website thương mại điện tử

Một website cũ có các URL sau. Website mới thay đổi cấu trúc từ `/blog/` và `/category/` sang `/huong-dan/` và `/san-pham/`. Các dữ liệu dưới đây là giả định.

### 17.1. Inventory cũ

| URL cũ | Nội dung/intent | Dữ liệu nền |
|---|---|---|
| `/blog/chon-may-loc-nuoc.html` | Hướng dẫn chọn máy lọc nước | 2.400 organic clicks/năm, backlink |
| `/category/may-loc-ro/` | Danh mục máy lọc RO | 1.800 organic clicks/năm |
| `/category/may-loc-nano/` | Danh mục máy lọc Nano | 1.100 organic clicks/năm |
| `/blog/bao-tri-may-loc-nuoc.html` | Hướng dẫn bảo trì tổng hợp | 900 organic clicks/năm |
| `/promo/tet-2022/` | Landing page khuyến mãi đã hết hạn | Không còn conversion, không có thay thế |
| `/files/huong-dan-model-x.pdf` | PDF hướng dẫn sử dụng model X | Có backlink từ trang hỗ trợ |

### 17.2. Nội dung mới

Website mới có:

- `/huong-dan/chon-may-loc-nuoc/`: bài hướng dẫn chọn máy lọc nước.
- `/san-pham/may-loc-nuoc/`: trang danh mục tổng hợp.
- `/san-pham/may-loc-nuoc-ro/`: danh mục RO.
- `/san-pham/may-loc-nuoc-nano/`: danh mục Nano.
- `/huong-dan/bao-tri-may-loc-nuoc/`: trang tổng quan bảo trì có liên kết đến các bài vệ sinh/thay lõi/xử lý lỗi.
- `/tai-lieu/model-x/huong-dan-su-dung.pdf`: PDF mới.

### 17.3. Bảng mapping đề xuất

| URL cũ | URL mới | Quan hệ | Quyết định và lý do |
|---|---|---|---|
| `/blog/chon-may-loc-nuoc.html` | `/huong-dan/chon-may-loc-nuoc/` | 1:1 | Cùng intent và nội dung hướng dẫn |
| `/category/may-loc-ro/` | `/san-pham/may-loc-nuoc-ro/` | 1:1 | Đúng danh mục RO |
| `/category/may-loc-nano/` | `/san-pham/may-loc-nuoc-nano/` | 1:1 | Đúng danh mục Nano |
| `/blog/bao-tri-may-loc-nuoc.html` | `/huong-dan/bao-tri-may-loc-nuoc/` | 1:1/hub | Trang tổng quan mới giữ intent và dẫn đến bài chi tiết |
| `/promo/tet-2022/` | Không có | 1:0 | Chiến dịch đã kết thúc, không có nội dung thay thế; trả 410 hoặc 404 theo chính sách lưu trữ |
| `/files/huong-dan-model-x.pdf` | `/tai-lieu/model-x/huong-dan-su-dung.pdf` | 1:1 | Cùng tài liệu và model; giữ đúng file đích |

### 17.4. Vì sao không map mọi URL danh mục vào trang tổng hợp?

Hai trang RO và Nano có đích mới tương ứng nên mapping trực tiếp giữ được intent cụ thể. Nếu redirect cả hai về `/san-pham/may-loc-nuoc/`, người dùng phải tìm lại loại sản phẩm họ cần và trang đích có thể không giữ đầy đủ ngữ cảnh cũ. Chỉ hợp nhất khi website mới thực sự loại bỏ danh mục con và trang tổng hợp có đủ nội dung/điều hướng để đáp ứng hai nhu cầu đó.

## 18. Rollout migration và kiểm soát thay đổi

### 18.1. Trước ngày launch

- Hoàn tất inventory và mapping đã duyệt.
- Đóng băng các URL cũ/new URL cuối trong bảng mapping.
- Test redirect rules trên staging hoặc môi trường kiểm thử.
- Kiểm tra TLS, DNS, host capacity, robots.txt và noindex.
- Chuẩn bị sitemap mới, Search Console properties và analytics.
- Sao lưu website và cấu hình redirect hiện tại.
- Chuẩn bị dashboard lỗi và người phụ trách xử lý.

### 18.2. Chọn cách rollout

Với website nhỏ/vừa, có thể chuyển toàn bộ URL cùng lúc để giữ trải nghiệm nhất quán. Với website lớn, có thể di chuyển theo từng section nếu việc đó giúp phát hiện và sửa lỗi sớm. Chọn section ít thay đổi và ít chịu ảnh hưởng bởi sự kiện khó dự đoán để thử trước.

Không nên đồng thời đổi domain, CMS, thiết kế, nội dung và taxonomy nếu có thể tách thành các giai đoạn. Khi quá nhiều yếu tố thay đổi cùng lúc, khó xác định nguyên nhân nếu traffic/indexing biến động.

### 18.3. Trong ngày launch

1. Bật redirect rules theo mapping đã duyệt.
2. Xác nhận URL mới trả 200 và có thể crawl.
3. Xác nhận URL cũ chuyển trực tiếp đến URL cuối.
4. Kiểm tra robots/noindex staging đã được gỡ đúng nơi.
5. Submit sitemap mới trong Search Console.
6. Kiểm tra property và verification của cả website cũ/mới.
7. Theo dõi server logs, 4xx/5xx và traffic thực tế.

### 18.4. Change of Address

Change of Address trong Search Console chỉ dùng khi chuyển từ domain hoặc subdomain này sang domain/subdomain khác. Không dùng cho HTTP sang HTTPS, www sang non-www trong cùng domain hoặc đổi path trong cùng site. Trước khi gửi yêu cầu, cần xác minh quyền sở hữu cả hai property và đã triển khai redirect phù hợp. <https://support.google.com/webmasters/answer/9370220>

## 19. Theo dõi sau migration

Migration được xử lý theo từng URL, không phải một sự kiện tức thời. Thứ hạng và traffic có thể dao động tạm thời trong khi Google crawl và xử lý lại các URL. Không có thời gian cố định cho mọi website; quy mô URL và khả năng phục vụ của máy chủ ảnh hưởng tốc độ xử lý.

### 19.1. Theo dõi URL cũ và URL mới

Trong Search Console, theo dõi riêng property cũ và mới:

- Clicks và impressions của URL cũ giảm dần.
- Clicks và impressions của URL mới tăng dần.
- Số URL mới được index tăng.
- URL cũ có redirect được nhận diện đúng.
- Lỗi Not found, Soft 404, Redirect error hoặc Server error.

### 19.2. Theo dõi redirect và server logs

- Tỷ lệ URL cũ trả đúng redirect.
- Số redirect chain/loop.
- URL mới trả 200 hay phát sinh 4xx/5xx.
- Googlebot có crawl URL mới không.
- Máy chủ có đủ capacity khi crawl tăng không.
- Người dùng có tiếp tục truy cập URL cũ qua backlink/bookmark không.

### 19.3. Theo dõi analytics và chuyển đổi

So sánh landing page cũ/mới, sessions, engagement, conversions và revenue. Đảm bảo cross-domain/cookie/consent và tracking vẫn hoạt động. Chú ý người dùng có thể đi vào từ URL cũ rồi được redirect sang URL mới; cần phân tích landing page cuối cùng.

### 19.4. Kiểm tra mapping theo lỗi thực tế

Khi thấy URL cũ có traffic nhưng không có URL mới tương ứng:

1. Kiểm tra URL đó có nằm trong inventory không.
2. Kiểm tra mapping đã duyệt và rule có áp dụng không.
3. Xác minh status/Location header.
4. Xem destination có 404, noindex, canonical sai hoặc nội dung không liên quan không.
5. Sửa mapping/rule và kiểm tra lại toàn bộ URL thuộc cùng pattern.

### 19.5. Giữ redirect và cập nhật nguồn liên kết

Giữ redirect vĩnh viễn trong thời gian dài, thông thường ít nhất một năm theo hướng dẫn migration của Google; cân nhắc duy trì lâu hơn khi URL cũ còn nhận traffic hoặc backlink. Cập nhật internal links, profile links, campaign links và liên hệ các website có backlink quan trọng để họ trỏ thẳng đến URL mới.

## 20. Những lỗi thường gặp khi lập bản đồ URL

- **Chỉ dùng sitemap cũ:** bỏ sót URL có traffic, backlink, media hoặc landing page.
- **Ghép theo slug:** bỏ qua nội dung và intent thực tế.
- **Redirect mọi URL về homepage:** tạo đích không liên quan và nguy cơ soft 404.
- **Redirect nhiều trang về một category rộng:** làm mất intent cụ thể nếu trang đích không bao phủ nội dung cũ.
- **Không xử lý URL 1:N:** redirect một bài tổng hợp đến một bài con ngẫu nhiên.
- **Không có quyết định cho URL đã xóa:** bỏ sót response 404/410 hoặc để URL lỗi không được kiểm soát.
- **Xóa query parameter trước khi tra ID:** mất thông tin xác định trang đích.
- **Lowercase mọi path:** có thể làm sai URL trên máy chủ phân biệt chữ hoa/thường.
- **Không giữ locale:** redirect trang tiếng Việt sang trang tiếng Anh hoặc sai thị trường.
- **Tạo redirect chain:** tăng latency và khó kiểm soát lỗi.
- **Để canonical trỏ về URL cũ:** làm tín hiệu canonical mâu thuẫn.
- **Không cập nhật internal links/hreflang:** website mới vẫn điều hướng qua URL cũ hoặc tham chiếu sai locale.
- **Để URL redirect trong sitemap mới:** sitemap không phản ánh URL canonical cuối cùng.
- **Quên bỏ noindex/robots staging:** Google không thể crawl/index trang mới như dự kiến.
- **Chỉ test một vài URL:** bỏ sót lỗi theo template, locale hoặc query parameter.
- **Gộp migration với redesign lớn:** khó chẩn đoán biến động.
- **Xóa redirect quá sớm:** người dùng và crawler vẫn có thể truy cập URL cũ qua backlink.
- **Không theo dõi sau launch:** không phát hiện URL quan trọng mất traffic hoặc redirect sai.

## 21. Checklist xây dựng và kiểm tra URL mapping

### Inventory

- [ ] Thu thập URL từ sitemap, CMS, crawl, Search Console, analytics, logs và backlink.
- [ ] Bao gồm URL media/PDF/video quan trọng.
- [ ] Chọn khoảng thời gian đủ để bao phủ traffic mùa vụ.
- [ ] Lưu URL raw và URL normalized.
- [ ] Kiểm tra biến thể host, protocol, path và query parameters.

### Tương đương nội dung

- [ ] Xác định page type và search intent của URL cũ.
- [ ] So sánh topic/entity và content coverage.
- [ ] Giữ đúng ngôn ngữ, locale và thị trường.
- [ ] Phân loại 1:1, N:1, 1:N hub hoặc no-match.
- [ ] Không redirect đến trang chỉ cùng chủ đề nhưng khác mục đích.
- [ ] Review thủ công URL quan trọng hoặc mơ hồ.

### Bảng mapping

- [ ] Mỗi URL cũ có một quyết định rõ ràng.
- [ ] Destination là URL cuối cùng, không phải URL trung gian.
- [ ] Có relationship type và decision reason.
- [ ] Có owner, trạng thái mapping và test status.
- [ ] Không có hai destination xung đột cho cùng URL cũ.
- [ ] URL no-match được đánh dấu và xử lý 404/410 phù hợp.

### Redirect và website mới

- [ ] Dùng 301/308 cho thay đổi vĩnh viễn.
- [ ] Tránh chain và loop.
- [ ] Không redirect hàng loạt về homepage.
- [ ] Trang mới trả 200, có nội dung và canonical đúng.
- [ ] Cập nhật internal links, hreflang, sitemap và structured data.
- [ ] Gỡ robots/noindex staging đúng thời điểm.
- [ ] Chuẩn bị Change of Address nếu chuyển domain/subdomain và đủ điều kiện.

### Validation và monitoring

- [ ] Test toàn bộ URL quan trọng và các rule theo mẫu.
- [ ] Kiểm tra status code, Location và destination cuối.
- [ ] Kiểm tra query parameters, locale và file media.
- [ ] Theo dõi Search Console cũ/mới, index status và sitemap.
- [ ] Theo dõi logs, Googlebot, 4xx/5xx và server capacity.
- [ ] Theo dõi analytics, conversions và landing pages.
- [ ] Duy trì redirect đủ lâu và cập nhật backlink quan trọng.

## 22. Tài liệu chính thức nên tham khảo

- [Google Search Central — Site Moves and Migrations](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes): chuẩn bị URL mapping, chuyển trang, redirect, sitemap và theo dõi.
- [Google Search Central — Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/301-redirects): khác biệt permanent/temporary redirects và triển khai server-side.
- [Search Console Help — Change of Address tool](https://support.google.com/webmasters/answer/9370220): điều kiện và phạm vi sử dụng Change of Address.
- [Google Search Central — Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap): cách tạo sitemap cho URL canonical.
- [Google Search Central — How to specify a canonical URL](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): canonical và xử lý URL trùng lặp.

## Kết luận

Bản đồ URL cũ sang URL mới cần phản ánh mức tương đương thực sự giữa nội dung, intent, ngôn ngữ và trải nghiệm. Hãy bắt đầu bằng inventory từ nhiều nguồn, chuẩn hóa URL mà không làm mất thông tin query quan trọng, đánh giá từng ứng viên và phân loại quan hệ 1:1, N:1, 1:N hoặc không có đích. Mỗi URL cũ cần một destination cuối cùng đã duyệt hoặc một quyết định 404/410 có lý do. Sau đó triển khai redirect vĩnh viễn trực tiếp, cập nhật canonical/internal links/hreflang/sitemap và kiểm thử response trước launch. Theo dõi URL cũ lẫn mới sau migration để phát hiện mapping sai, lỗi crawl/index và traffic chưa được chuyển. Một URL mapping tốt giữ người dùng ở đúng hành trình và giúp công cụ tìm kiếm hiểu chính xác trang nào tiếp tục phục vụ nhu cầu cũ.
