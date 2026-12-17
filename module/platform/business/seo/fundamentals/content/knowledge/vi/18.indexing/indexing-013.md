# Theo dõi độ bao phủ chỉ mục theo thời gian và nhóm trang

Độ bao phủ chỉ mục (index coverage) cho biết trong số các URL mà website thực sự muốn xuất hiện trên công cụ tìm kiếm, có bao nhiêu URL đã được lập chỉ mục. Theo dõi chỉ một tổng số toàn website thường không đủ: số URL được index có thể tăng trong khi một nhóm trang sản phẩm quan trọng lại giảm; hoặc tỷ lệ index có thể tăng chỉ vì website xóa bớt nhiều URL khỏi danh sách theo dõi.

Theo dõi độ bao phủ đúng cách cần một danh sách URL mục tiêu rõ ràng, mẫu số ổn định, ảnh chụp trạng thái theo thời gian và cách phân nhóm nhất quán. Báo cáo cần cho biết URL nào nên được index, URL nào đã được index, URL nào chưa được index, lý do được báo cáo và nhóm trang nào đang chịu ảnh hưởng.

Trong SEO Fundamentals, độ bao phủ chỉ mục là một chỉ số chẩn đoán kỹ thuật. Nó giúp phát hiện vấn đề ở template, thư mục, thị trường hoặc nhóm URL mới xuất bản; từ đó ưu tiên điều tra crawl, canonical, robots, nội dung và kiến trúc URL. Được index không đồng nghĩa với có thứ hạng tốt, lượt nhấp hoặc chuyển đổi; các kết quả đó cần được theo dõi riêng.

## 1. Xác định đúng độ bao phủ chỉ mục

Trước khi tính tỷ lệ, cần xác định rõ website đang đo tập URL nào. Nếu mẫu số chứa mọi URL crawler từng biết, gồm cả tham số, trang tài khoản, biến thể trùng lặp và trang không có mục tiêu xuất hiện trên tìm kiếm, tỷ lệ sẽ thấp một cách khó diễn giải. Ngược lại, nếu loại bỏ các URL đang gặp vấn đề sau khi nhìn thấy báo cáo, tỷ lệ có thể đẹp giả tạo.

### 1.1. Định nghĩa URL mục tiêu index

URL mục tiêu index (intended indexable URL) là URL mà chủ website chủ động muốn công cụ tìm kiếm xem xét lập chỉ mục vì trang có mục đích độc lập và giá trị đối với người dùng.

Một URL thường được đưa vào tập mục tiêu khi:

- Được xác định là URL chuẩn mục tiêu trong chính sách URL của website; nếu canonical hiện tại đang sai, URL vẫn nằm trong tập mục tiêu để ghi nhận vấn đề.
- Nội dung được phép công khai và có thể truy cập.
- Không có quyết định chủ đích loại khỏi chỉ mục; nếu đang có `noindex` do cấu hình nhầm, URL vẫn thuộc tập mục tiêu.
- Không phải biến thể kỹ thuật trùng lặp cần hợp nhất về URL khác.
- Có vai trò rõ trong kiến trúc website và phục vụ nhu cầu người dùng.
- Được thiết kế để trả nội dung công khai hợp lệ khi hoạt động bình thường; lỗi kỹ thuật tạm thời không làm mất tư cách URL mục tiêu.

Đừng loại URL khỏi mẫu số chỉ vì hiện tại nó chưa được index, trả lỗi hoặc có canonical sai. Nếu đó là trang mà website vẫn muốn index, giữ nó trong danh sách mục tiêu để vấn đề được thể hiện trong báo cáo. Chỉ loại khỏi mẫu số khi có quyết định có chủ đích, được ghi nhận, chẳng hạn URL không còn là trang đích độc lập hoặc đã được hợp nhất.

### 1.2. Chọn mẫu số có thể giải thích

Một cách tính hữu ích:

\[
\text{Tỷ lệ bao phủ index} =
\frac{\text{Số URL mục tiêu đã được index}}{\text{Tổng số URL mục tiêu cần index}}\times 100\%
\]

Ví dụ giả định: website có 1.000 URL chuẩn mà nhóm SEO muốn index. Search Console và kiểm tra URL cho thấy 820 URL đã được index. Tỷ lệ bao phủ là 82%. Có 180 URL mục tiêu chưa được index cần được phân loại theo lý do và mức độ quan trọng.

Mẫu số nên được xây dựng từ nguồn quản lý URL của website như CMS, cơ sở dữ liệu sản phẩm, sitemap đã kiểm tra và crawl nội bộ. Không nên dùng riêng số URL trong sitemap làm mẫu số nếu sitemap đang chứa URL trùng, redirect, `noindex` hoặc thiếu trang quan trọng.

### 1.3. Phân biệt ba tập URL

| Tập URL | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| URL tồn tại/được hệ thống tạo | Mọi URL CMS, ứng dụng hoặc crawler có thể tạo ra | Dùng để kiểm soát quy mô URL và phát hiện biến thể. |
| URL Google biết đến | URL đã được phát hiện qua liên kết, sitemap hoặc nguồn khác | Dùng để hiểu phạm vi khám phá; không phải mẫu số index mục tiêu. |
| URL mục tiêu index | URL chuẩn có mục đích độc lập mà website muốn được lập chỉ mục | Dùng làm mẫu số chính cho tỷ lệ bao phủ. |

Một URL có thể nằm trong tập URL tồn tại và được Google biết đến nhưng không thuộc tập mục tiêu index, ví dụ tham số sắp xếp hoặc trang tài khoản. Ngược lại, một URL mục tiêu index có thể chưa được Google phát hiện hoặc crawl; vẫn cần theo dõi vì nó là trang website muốn xuất hiện trên tìm kiếm.

### 1.4. Không đồng nhất index coverage với hiệu quả SEO

| Chỉ số | Trả lời câu hỏi |
| --- | --- |
| Index coverage | Bao nhiêu URL mục tiêu đã được lập chỉ mục? |
| Impressions | URL có được hiển thị trong kết quả tìm kiếm không và ở quy mô nào? |
| Clicks | Người dùng có nhấp vào kết quả không? |
| CTR | Tỷ lệ lượt nhấp trên lượt hiển thị là bao nhiêu? |
| Average position | Vị trí trung bình được báo cáo cho truy vấn và URL là bao nhiêu? |
| Organic conversions | Lưu lượng tìm kiếm tự nhiên có tạo hành động kinh doanh không? |

URL đã index có thể không nhận impression nếu không phù hợp truy vấn hoặc chưa có thứ hạng đáng kể. URL không có impression trong một khoảng thời gian ngắn cũng không chứng minh URL đã bị loại khỏi chỉ mục.

## 2. Xây dựng danh mục URL mục tiêu

Độ chính xác của báo cáo phụ thuộc vào chất lượng danh mục URL. Nên duy trì một nguồn dữ liệu có chủ sở hữu và quy tắc phân loại rõ ràng.

### 2.1. Nguồn tạo danh mục

Có thể kết hợp:

- CMS hoặc cơ sở dữ liệu sản phẩm/dịch vụ để lấy URL nội dung đang hoạt động.
- Sitemap XML để biết URL website đang khai báo cho crawler.
- Công cụ crawl website để tìm URL, mã HTTP, canonical, robots và liên kết nội bộ.
- Danh mục landing page do SEO/content owner quản lý.
- Search Console để đối chiếu URL Google đã biết và trạng thái được báo cáo.
- Log máy chủ để kiểm tra crawler đã yêu cầu URL nào.

Không nguồn nào thay thế hoàn toàn các nguồn còn lại. CMS có thể chứa URL chưa xuất bản; sitemap có thể thiếu URL; crawler chỉ thấy URL có đường dẫn hoặc được cung cấp; Search Console có giới hạn báo cáo; log chỉ phản ánh request đã đến máy chủ.

### 2.2. Chuẩn hóa URL

Trước khi đối chiếu các nguồn, cần chuẩn hóa cách biểu diễn URL:

- Thống nhất giao thức và host chuẩn (HTTP/HTTPS, www/non-www).
- Chuẩn hóa dấu `/` cuối theo quy tắc website.
- Xử lý chữ hoa/chữ thường đúng với hành vi máy chủ.
- Phân biệt query parameter có ý nghĩa với tham số tracking hoặc sắp xếp.
- Giữ nguyên các URL khác nhau về nội dung hoặc chức năng.
- Theo dõi redirect và canonical để xác định URL đại diện.
- Tránh gộp URL chỉ vì chúng có chuỗi gần giống nhau.

Không xóa query string một cách máy móc. Tham số có thể thay đổi sản phẩm, ngôn ngữ, phân trang hoặc nội dung; cần quy tắc theo từng nhóm.

### 2.3. Quản lý canonical và URL đại diện

Nếu nhiều URL cùng đại diện một nội dung, xác định URL canonical mục tiêu và theo dõi nhóm thay thế riêng. Tỷ lệ bao phủ nên tính trên URL đại diện cần index, không cộng mọi bản sao như những trang độc lập.

Ghi nhận tối thiểu:

- URL đang kiểm tra.
- Canonical do website khai báo.
- Canonical Google chọn nếu dữ liệu có sẵn.
- Trạng thái URL có phải bản đại diện mong muốn không.
- Quyết định giữ, hợp nhất, redirect hoặc loại khỏi tập mục tiêu.

Nếu Google chọn canonical khác, không tự động xem đó là lỗi. So sánh nội dung, liên kết nội bộ, sitemap, redirect và mục tiêu của nhóm URL để xác định canonical của Google có hợp lý hay không.

### 2.4. Trường dữ liệu nên lưu

| Trường | Mục đích |
| --- | --- |
| `url` | URL đang theo dõi. |
| `normalized_url` | URL sau quy tắc chuẩn hóa. |
| `canonical_target` | Canonical do website khai báo. |
| `google_selected_canonical` | URL đại diện Google chọn nếu có dữ liệu. |
| `intended_indexable` | URL có thuộc tập mục tiêu index hay không. |
| `exclusion_reason` | Lý do loại khỏi mẫu số nếu không phải URL mục tiêu. |
| `page_type` | Loại trang như sản phẩm, danh mục, bài viết hoặc địa phương. |
| `template` | Template/CMS component tạo trang. |
| `directory` | Thư mục hoặc nhóm URL. |
| `market` / `locale` | Quốc gia, thị trường và ngôn ngữ. |
| `publish_date` | Ngày xuất bản hoặc ngày URL bắt đầu hoạt động. |
| `business_priority` | Mức quan trọng theo mục tiêu kinh doanh. |
| `http_status` | Mã phản hồi ở lần kiểm tra gần nhất. |
| `robots_allowed` | URL có được phép crawl theo robots.txt không. |
| `meta_robots` | Chỉ thị robots trong HTML hoặc header. |
| `sitemap_present` | URL có nằm trong sitemap mong muốn không. |
| `internal_inlinks` | Số lượng hoặc mức độ liên kết nội bộ trỏ đến URL. |
| `inspection_status` | Trạng thái index được ghi nhận từ nguồn kiểm tra. |
| `last_crawl_time` | Thời điểm crawl gần nhất nếu nguồn dữ liệu cung cấp. |
| `snapshot_date` | Ngày chụp trạng thái. |

Không phải trường nào cũng có sẵn cho mọi URL. Ghi rõ nguồn và thời điểm dữ liệu; không tự điền trạng thái hoặc ngày crawl khi chưa xác minh.

## 3. Theo dõi trạng thái lập chỉ mục theo thời gian

Một ảnh chụp tại một thời điểm chỉ cho biết trạng thái hiện tại trong phạm vi dữ liệu. Muốn biết độ bao phủ đang cải thiện hay xấu đi, cần lưu các snapshot định kỳ và so sánh cùng một tập URL hoặc giải thích rõ thay đổi mẫu số.

### 3.1. Các trạng thái cần phân loại

Có thể nhóm trạng thái Search Console thành các nhóm phân tích sau. Tên hiển thị có thể thay đổi theo giao diện hoặc ngôn ngữ; nên lưu cả nhãn gốc và nhóm chuẩn hóa nội bộ.

| Nhóm phân tích | Ví dụ trạng thái | Ý nghĩa đối với báo cáo |
| --- | --- | --- |
| Đã index | URL được lập chỉ mục | Tử số của tỷ lệ bao phủ nếu URL thuộc tập mục tiêu. |
| Đã phát hiện, chưa crawl | Discovered – currently not indexed | Google biết URL nhưng chưa crawl tại thời điểm báo cáo. |
| Đã crawl, chưa index | Crawled – currently not indexed | Google đã truy cập nhưng chưa chọn đưa URL vào chỉ mục. |
| Trùng lặp/canonical | Duplicate, alternate page, Google chọn canonical khác | Kiểm tra URL đại diện và quyết định có thuộc tập mục tiêu không. |
| Bị loại có chủ đích | Excluded by `noindex`, trang redirect hoặc URL không cần index | Thường không thuộc mẫu số mục tiêu nếu quyết định loại đã được xác nhận. |
| Bị chặn | Blocked by robots.txt, unauthorized hoặc lỗi truy cập | Xác minh có phải cấu hình chủ đích hay sự cố. |
| Lỗi tài nguyên | 404, soft 404, server error hoặc lỗi khác | Phân biệt URL đã gỡ hợp lệ với URL quan trọng đang bị lỗi. |
| Khác/chưa xác định | Trạng thái chưa phân loại hoặc dữ liệu chưa đủ | Giữ riêng để điều tra, không ép vào nhóm đã hiểu. |

Không phải mọi trạng thái không index đều là lỗi. Một URL có `noindex` đúng chủ đích hoặc một trang thay thế canonical hợp lệ có thể là kết quả mong muốn. Ngược lại, một URL sản phẩm quan trọng bị `noindex` nhầm là vấn đề cần xử lý ngay.

### 3.2. Chụp snapshot đều đặn

Ở mỗi kỳ báo cáo, lưu:

- Ngày và múi giờ chụp dữ liệu.
- Tổng URL mục tiêu index.
- Số URL mục tiêu đã index.
- Số URL mục tiêu chưa index theo từng nhóm lý do.
- URL mới được thêm, URL bị gỡ và thay đổi phân loại.
- Phạm vi dữ liệu và nguồn lấy trạng thái.
- Phiên bản quy tắc chuẩn hóa và phân nhóm.

Chu kỳ có thể là hàng tuần hoặc hàng tháng tùy quy mô, tần suất xuất bản và tốc độ thay đổi. Với website có lượng URL lớn hoặc sự cố đang diễn ra, cần theo dõi thường xuyên hơn. Quan trọng là giữ lịch nhất quán để so sánh có ý nghĩa.

### 3.3. Giữ lịch sử thay vì ghi đè

Không chỉ cập nhật một cột `status` hiện tại rồi xóa trạng thái cũ. Cần lưu snapshot để trả lời:

- URL nào mới được index trong kỳ?
- URL nào mất trạng thái index?
- Nhóm lý do nào tăng hoặc giảm?
- Một template có bắt đầu gặp lỗi sau khi deploy không?
- Nhóm URL mới xuất bản cần bao lâu để được index?
- Sự cố đã được khắc phục có phục hồi theo thời gian không?

Nếu không lưu lịch sử, rất khó xác định thay đổi xảy ra trước hay sau một lần triển khai, thay đổi nội dung hoặc thay đổi cấu hình kỹ thuật.

## 4. Các chỉ số cốt lõi

Không nên chỉ báo cáo một tỷ lệ tổng. Dùng kết hợp số lượng, tỷ lệ, lý do và tốc độ thay đổi.

### 4.1. Tỷ lệ bao phủ tổng thể

\[
\text{Coverage rate} =
\frac{\text{Indexed target URLs}}{\text{All intended indexable URLs}}\times 100\%
\]

Ví dụ giả định:

| Chỉ số | Giá trị |
| --- | ---: |
| URL mục tiêu index | 1.000 |
| URL đã index | 820 |
| URL chưa index | 180 |
| Coverage rate | 82% |

Luôn hiển thị cả tử số và mẫu số. Tỷ lệ 82% trên 1.000 URL khác với 82% trên 10 triệu URL.

### 4.2. Coverage theo nhóm trang

\[
\text{Coverage}_{g} =
\frac{\text{URL mục tiêu đã index trong nhóm }g}
{\text{Tổng URL mục tiêu trong nhóm }g}\times 100\%
\]

Ví dụ giả định:

| Nhóm trang | URL mục tiêu | Đã index | Coverage |
| --- | ---: | ---: | ---: |
| Sản phẩm | 500 | 460 | 92% |
| Danh mục | 100 | 95 | 95% |
| Bài viết | 250 | 180 | 72% |
| Trang địa phương | 150 | 85 | 56,7% |
| **Tổng** | **1.000** | **820** | **82%** |

Tỷ lệ tổng có thể che khuất nhóm yếu. Trong ví dụ, trang địa phương và bài viết cần được điều tra riêng thay vì chỉ nhìn tổng thể.

### 4.3. Số URL chưa index theo lý do

Theo dõi số lượng và tỷ trọng từng lý do trong tập URL mục tiêu:

\[
\text{Tỷ trọng lý do }r =
\frac{\text{URL mục tiêu chưa index có lý do }r}
{\text{Tổng URL mục tiêu chưa index}}\times 100\%
\]

Chỉ tính lý do được xác định từ dữ liệu có nguồn. Nếu URL chưa có trạng thái rõ, đưa vào nhóm “chưa xác định” thay vì suy đoán.

### 4.4. Tỷ lệ index của cohort URL mới

Cohort là nhóm URL có cùng mốc bắt đầu, thường là tuần hoặc tháng xuất bản. Theo dõi cohort giúp so sánh khả năng index của các đợt xuất bản mà không bị trộn với URL cũ.

Ví dụ:

| Cohort xuất bản | URL mục tiêu | Đã index sau 30 ngày | Tỷ lệ index sau 30 ngày |
| --- | ---: | ---: | ---: |
| Tháng 1 | 100 | 78 | 78% |
| Tháng 2 | 120 | 66 | 55% |
| Tháng 3 | 90 | 72 | 80% |

Các số liệu chỉ mang tính minh họa. Chọn cửa sổ 7, 14, 30 hoặc 60 ngày theo chu kỳ nội dung và baseline thực tế; không dùng một mốc chung cho mọi website.

### 4.5. Thời gian đến khi được index

Nếu có dữ liệu đủ tin cậy về ngày xuất bản và lần đầu quan sát thấy URL đã index, có thể tính thời gian đến index. Nên báo cáo trung vị và p75/p90 thay vì chỉ trung bình vì một số URL có thể chờ rất lâu.

Lưu ý: Search Console không phải lúc nào cũng cung cấp thời điểm index đầu tiên chính xác cho mọi URL. Nếu chỉ có snapshot định kỳ, thời điểm index thực tế nằm trong khoảng giữa hai lần quan sát. Ghi rõ đây là thời gian ước tính từ snapshot, không phải timestamp chính xác do Google xác nhận.

### 4.6. Tỷ lệ mất index và phục hồi

- **Deindexation rate:** số URL đã index ở kỳ trước nhưng không còn index ở kỳ này, chia cho số URL đã index ở kỳ trước và vẫn thuộc tập mục tiêu ở kỳ này.
- **Recovery rate:** số URL chưa index ở kỳ trước nhưng đã index ở kỳ này, chia cho số URL chưa index ở kỳ trước và vẫn thuộc tập mục tiêu ở kỳ này.
- **Net indexed change:** số URL mục tiêu đã index ở snapshot hiện tại trừ snapshot trước.

Khi tính mất index, chỉ so sánh URL tồn tại trong cả hai kỳ hoặc tách riêng URL mới/gỡ bỏ. Nếu mẫu số thay đổi mạnh, cần giải thích phần tăng giảm do thay đổi danh mục chứ không phải thay đổi quyết định index.

### 4.7. Chỉ số vận hành bổ trợ

- Tỷ lệ URL mục tiêu có trong sitemap.
- Tỷ lệ URL mục tiêu có ít nhất một liên kết nội bộ crawlable.
- Tỷ lệ URL trả mã HTTP thành công.
- Tỷ lệ URL có canonical đúng kỳ vọng.
- Tỷ lệ URL có `noindex` hoặc bị robots chặn ngoài chủ đích.
- Tỷ lệ URL mục tiêu có trạng thái Search Console được kiểm tra gần đây.

Các chỉ số này giúp tìm nguyên nhân, nhưng không thay thế coverage rate.

## 5. Phân nhóm URL để tìm vấn đề

Phân nhóm giúp xác định vấn đề có tính hệ thống hay chỉ xảy ra ở một vài URL. Mỗi chiều phân nhóm cần có định nghĩa ổn định và không mâu thuẫn.

### 5.1. Theo loại trang

- Trang chủ.
- Trang danh mục/hub.
- Trang sản phẩm/dịch vụ.
- Bài viết/hướng dẫn.
- Trang địa phương/chi nhánh.
- Trang so sánh/đánh giá.
- Trang hỗ trợ/tài liệu.
- Trang landing page chiến dịch nếu có chủ đích index.

Loại trang nên phản ánh mục tiêu và cấu trúc nội dung. Không gom mọi URL trong một thư mục vào một loại nếu thư mục chứa nhiều template khác nhau.

### 5.2. Theo template hoặc hệ thống tạo trang

Đây là chiều phân nhóm quan trọng để phát hiện lỗi diện rộng. Ví dụ, nếu mọi trang sản phẩm dùng một template đều bị Google chọn canonical sang trang danh mục, nguyên nhân có thể nằm trong thẻ canonical hoặc cấu trúc nội dung của template.

Ghi nhận:

- Tên template và phiên bản.
- Ngày triển khai phiên bản.
- CMS component hoặc hệ thống tạo URL.
- Chủ sở hữu kỹ thuật.
- Nhóm trang chịu ảnh hưởng.

### 5.3. Theo thư mục và cấu trúc URL

Phân nhóm theo thư mục (`/products/`, `/guides/`, `/locations/`) giúp xác định vùng website có vấn đề. Tuy nhiên, cấu trúc URL không phải lúc nào cũng phản ánh đúng loại trang hoặc chủ sở hữu; nên kết hợp với metadata CMS.

### 5.4. Theo thị trường và ngôn ngữ

Với website đa quốc gia, theo dõi riêng theo locale, quốc gia và phiên bản ngôn ngữ. Các nhóm có thể khác nhau về:

- Nhu cầu tìm kiếm và mức độ ưu tiên.
- Số lượng URL được xuất bản.
- Chất lượng bản dịch và nội dung bản địa hóa.
- `hreflang`, canonical và cấu trúc host/thư mục.
- Tốc độ máy chủ và khả năng crawl theo vùng.

Không gộp tất cả phiên bản ngôn ngữ thành một tỷ lệ nếu mục tiêu và quy mô khác nhau. Kiểm tra cả quan hệ canonical và hreflang để tránh đánh giá sai URL đại diện.

### 5.5. Theo thời gian xuất bản (cohort)

Chia URL theo tuần/tháng xuất bản hoặc cập nhật lớn. Cohort giúp trả lời liệu các trang mới có được index chậm hơn trước hay không, đồng thời tránh việc các trang cũ đã index lâu làm tỷ lệ chung trông tốt.

### 5.6. Theo mức ưu tiên kinh doanh

Có thể chia thành P1/P2/P3 dựa trên vai trò doanh thu, nhu cầu tìm kiếm, mùa vụ và mục tiêu chiến lược. Một trang có ít lượt tìm kiếm nhưng là trang dịch vụ cốt lõi vẫn có thể được ưu tiên cao.

Không dùng traffic hiện tại làm tiêu chí duy nhất vì URL chưa index có thể chưa có traffic chính là vấn đề cần tìm.

### 5.7. Giữ taxonomy ổn định

Mỗi URL nên có một giá trị chuẩn cho các chiều chính như page type, template, locale và business priority. Khi đổi taxonomy, lưu phiên bản và ánh xạ cũ-mới để chuỗi thời gian không bị đứt.

Tránh tạo quá nhiều phân đoạn nhỏ khiến mỗi nhóm chỉ có vài URL và khó kết luận. Chỉ mở rộng phân tích khi có tín hiệu đáng kể hoặc câu hỏi cụ thể.

## 6. Nguồn dữ liệu và giới hạn của Search Console

Search Console là nguồn quan trọng để hiểu trạng thái Google báo cáo, nhưng không phải cơ sở dữ liệu hoàn chỉnh của toàn bộ URL trên website.

### 6.1. Page Indexing report

Báo cáo Page Indexing cho biết các nhóm URL Google ghi nhận trong phạm vi property và lý do index/không index theo cách phân loại của Google. Có thể dùng để:

- Theo dõi xu hướng số URL đã index và chưa index.
- Xem lý do loại trừ và ví dụ URL.
- So sánh nhóm trạng thái theo thời gian.
- Mở URL Inspection để kiểm tra URL quan trọng.
- Xuất dữ liệu từ giao diện khi cần lưu snapshot hoặc phân tích mẫu.

Không giả định các URL mẫu được hiển thị hoặc xuất từ báo cáo là danh sách đầy đủ tất cả URL có trạng thái đó. Báo cáo có thể có giới hạn mẫu, độ trễ và cách tổng hợp riêng.

### 6.2. URL Inspection

URL Inspection phù hợp để kiểm tra từng URL hoặc tập URL ưu tiên. Nó có thể cung cấp trạng thái index, thông tin crawl gần nhất, canonical do website khai báo và canonical Google chọn nếu có.

Live Test kiểm tra khả năng truy cập hiện tại; nó không thay thế trạng thái trong chỉ mục. Yêu cầu lập chỉ mục chỉ yêu cầu Google xem xét lại URL, không bảo đảm URL được crawl ngay hoặc được index.

### 6.3. API và giới hạn dữ liệu hàng loạt

URL Inspection API cho phép kiểm tra trạng thái của từng URL theo yêu cầu và có hạn mức sử dụng. Không nên giả định API này trả toàn bộ cơ sở dữ liệu Page Indexing của property hoặc có thể truy vấn vô hạn mọi URL.

Search Analytics API chủ yếu cung cấp dữ liệu hiệu suất tìm kiếm như clicks, impressions, CTR và position; không phải API xuất toàn bộ trạng thái Page Indexing. Bulk data export của Search Console cũng phục vụ dữ liệu hiệu suất, không phải bản sao đầy đủ của báo cáo bao phủ chỉ mục.

Vì vậy, thiết kế hệ thống theo dõi nên kết hợp snapshot báo cáo Page Indexing, kiểm tra URL Inspection có chọn lọc, danh mục URL nội bộ, crawl website và log máy chủ. Ghi rõ nguồn nào tạo ra mỗi trường dữ liệu.

Indexing API của Google không phải công cụ yêu cầu index chung cho mọi loại trang. Nó chỉ áp dụng cho các loại nội dung đủ điều kiện theo tài liệu của Google; không dùng để gửi hàng loạt trang sản phẩm hoặc bài viết thông thường.

### 6.4. Search performance report

Dữ liệu hiệu suất giúp hiểu tác động kinh doanh sau khi URL được index. Phân tích clicks, impressions, CTR và position theo trang, truy vấn, quốc gia và thiết bị.

Không dùng dữ liệu hiệu suất để suy ra trạng thái index cho từng URL. Một URL không có impression có thể đã index nhưng chưa xuất hiện cho truy vấn trong phạm vi dữ liệu, có lượng tìm kiếm thấp hoặc chưa có vị trí đáng kể.

### 6.5. Nguồn dữ liệu nội bộ

Kết hợp CMS, sitemap, crawl nội bộ và log để tạo bức tranh đầy đủ hơn:

- CMS: URL được xuất bản, ngày xuất bản, loại trang, template và trạng thái nội dung.
- Sitemap: URL website khai báo để hỗ trợ khám phá.
- Crawl nội bộ: mã HTTP, canonical, meta robots, liên kết và độ sâu.
- Log máy chủ: request crawler, phản hồi, latency và thời điểm.
- Search Console: trạng thái index, ví dụ URL và hiệu suất tìm kiếm.

Mỗi nguồn cần được gắn timestamp. Dữ liệu crawl hôm nay không nhất thiết phản ánh trạng thái Google đã ghi nhận trong lần crawl trước.

## 7. Thiết kế dashboard độ bao phủ chỉ mục

Dashboard cần giúp người xem trả lời ba câu hỏi: toàn website đang thay đổi ra sao, nhóm nào tạo ra thay đổi và URL nào cần hành động.

### 7.1. Khu vực tổng quan

Nên hiển thị:

- Tổng URL mục tiêu index.
- Số URL đã index và coverage rate.
- Số URL mục tiêu chưa index.
- Thay đổi so với snapshot trước và cùng kỳ trước.
- Số URL mới thêm, URL bị gỡ và URL đổi phân loại.
- Thời điểm dữ liệu gần nhất và nguồn dữ liệu.

Luôn đặt tỷ lệ cạnh số lượng. Nếu tỷ lệ tăng do mẫu số giảm, người xem cần thấy điều đó ngay.

### 7.2. Biểu đồ xu hướng

Theo dõi theo tuần hoặc tháng:

- Coverage rate tổng thể.
- Số URL mục tiêu đã index.
- Số URL chưa index theo nhóm lý do.
- Số URL mục tiêu mới được thêm.
- Số URL mất index và được index lại.

Đánh dấu ngày triển khai template, thay đổi robots/canonical, migration, đợt xuất bản lớn và sự cố máy chủ. Các mốc này giúp đối chiếu xu hướng với sự kiện.

### 7.3. Bảng phân đoạn

Ví dụ cấu trúc:

| Nhóm | URL mục tiêu | Đã index | Coverage | Chưa index nhiều nhất | Xu hướng |
| --- | ---: | ---: | ---: | --- | --- |
| Sản phẩm |  |  |  |  |  |
| Danh mục |  |  |  |  |  |
| Bài viết |  |  |  |  |  |
| Địa phương |  |  |  |  |  |
| Locale vi-VN |  |  |  |  |  |
| Template mới |  |  |  |  |  |

Cho phép lọc theo page type, template, directory, locale, cohort và business priority. Không đặt quá nhiều biểu đồ nếu người xem không thể chuyển từ tín hiệu sang danh sách URL cần xử lý.

### 7.4. Danh sách URL hành động

Mỗi dòng nên có URL, nhóm trang, mức ưu tiên, trạng thái, lý do, canonical, mã HTTP, ngày xuất bản, lần crawl gần nhất nếu có, chủ sở hữu và hành động tiếp theo.

Dashboard không nên chỉ hiển thị con số tổng. Cần cho phép đi từ một biến động ở nhóm trang đến các URL mẫu và dữ liệu kỹ thuật liên quan.

## 8. Quy trình theo dõi định kỳ

### Bước 1: Cập nhật danh mục URL mục tiêu

Lấy URL mới xuất bản, URL cập nhật, URL đã gỡ và thay đổi canonical từ CMS/cơ sở dữ liệu. Áp dụng quy tắc chuẩn hóa và phân loại hiện hành.

### Bước 2: Xác nhận mẫu số

Đối chiếu sitemap và crawl nội bộ. Kiểm tra các URL không còn mục tiêu index, URL trùng lặp và URL quan trọng bị thiếu. Ghi lý do cho mọi thay đổi trong mẫu số.

### Bước 3: Thu thập trạng thái Google

Lưu snapshot Page Indexing report và kiểm tra URL Inspection cho các URL quan trọng hoặc nhóm có biến động. Không suy đoán trạng thái của URL chưa được kiểm tra.

### Bước 4: Chuẩn hóa lý do

Ánh xạ nhãn báo cáo về nhóm nội bộ như chưa crawl, đã crawl chưa index, canonical/trùng lặp, noindex, robots, lỗi HTTP hoặc chưa xác định. Giữ nhãn gốc để truy xuất.

### Bước 5: Tính chỉ số

Tính coverage tổng thể, coverage theo nhóm, phân bố lý do, cohort mới, URL mất index và phục hồi. Hiển thị cả số lượng và tỷ lệ.

### Bước 6: Phát hiện bất thường

So sánh với snapshot trước, cùng kỳ, baseline và mức biến động bình thường. Tách thay đổi do thêm/xóa URL khỏi thay đổi trạng thái index.

### Bước 7: Điều tra nhóm bị ảnh hưởng

Chọn URL mẫu và kiểm tra URL Inspection, canonical, robots, noindex, HTTP, sitemap, liên kết nội bộ, nội dung render và log crawler. Tìm nguyên nhân chung theo template hoặc đợt triển khai.

### Bước 8: Giao hành động và theo dõi

Ghi owner, mức ưu tiên, hành động, thời hạn và tiêu chí hoàn thành. Ở kỳ sau, kiểm tra URL đã sửa và cập nhật trạng thái phục hồi.

## 9. Chẩn đoán xu hướng theo nhóm trang

Một thay đổi tổng thể cần được phân rã để tìm nguồn gốc. Bảng sau gợi ý hướng điều tra, không phải kết luận tự động.

| Dấu hiệu | Giả thuyết cần kiểm tra | Dữ liệu ưu tiên |
| --- | --- | --- |
| Coverage toàn site giảm đột ngột | Thay đổi robots, noindex, canonical, máy chủ hoặc migration | Ngày triển khai, crawl, HTTP, URL Inspection và nhóm lý do. |
| Chỉ một template giảm | Lỗi template tạo canonical/noindex sai hoặc nội dung render thiếu | Phiên bản template, HTML, header, URL mẫu cùng loại. |
| Trang sản phẩm mới index chậm | URL ít liên kết, dữ liệu sản phẩm thiếu, nhiều biến thể hoặc máy chủ/API chậm | Cohort xuất bản, sitemap, internal links, log và crawl stats. |
| Một locale giảm trong khi locale khác ổn định | Vấn đề bản địa hóa, canonical/hreflang, host hoặc máy chủ theo vùng | Locale, host, hreflang, canonical, log và nguồn nội dung. |
| Crawled-not-indexed tăng ở bài viết | Nội dung trùng, thiếu giá trị riêng hoặc mục tiêu trang không rõ | So sánh nội dung, ý định tìm kiếm, canonical và URL tương tự. |
| Discovered-not-indexed tăng ở URL mới | Khả năng khám phá, crawl demand, quy mô URL hoặc năng lực crawl | Liên kết nội bộ, sitemap, log, server response và cohort. |
| URL từng index chuyển sang canonical khác | Thay đổi nội dung, redirect, liên kết hoặc canonical | Canonical khai báo/Google chọn, redirect, sitemap và nội dung. |
| Số URL index tăng cùng lúc mẫu số tăng mạnh | Có thể nhiều URL mới được index nhưng tỷ lệ không đổi hoặc giảm | Số tuyệt đối, coverage rate và thay đổi mẫu số. |

### 9.1. Phân biệt thay đổi thực và thay đổi mẫu số

Giả sử kỳ trước có 1.000 URL mục tiêu, 900 URL index (90%). Kỳ này website thêm 300 URL mới, trong đó 150 URL đã index. Tổng số là 1.300 URL mục tiêu và 1.050 URL index (80,8%).

Số URL index tăng 150 nhưng coverage giảm hơn 9 điểm phần trăm vì mẫu số tăng nhanh hơn tử số. Đây không nhất thiết là mất index; vấn đề có thể nằm ở tốc độ index của cohort mới. Báo cáo cần tách URL cũ, URL mới và tỷ lệ index của cohort.

### 9.2. Phân biệt mất index và URL bị gỡ có chủ đích

Nếu CMS xóa 100 sản phẩm đã ngừng kinh doanh và các URL được loại khỏi tập mục tiêu, số URL index có thể giảm nhưng đây không nhất thiết là sự cố. Cần ghi nhận quyết định gỡ, redirect hoặc 404/410 và cập nhật mẫu số đúng kỳ.

Ngược lại, nếu 100 URL sản phẩm vẫn hoạt động và vẫn thuộc tập mục tiêu nhưng Google không còn index, đó là biến động cần điều tra.

## 10. Ví dụ thực hành: theo dõi coverage theo template và cohort

Tình huống sau dùng số liệu giả định để minh họa cách đọc dashboard.

Một website thương mại điện tử theo dõi ba nhóm: sản phẩm, danh mục và bài hướng dẫn. Sau một lần triển khai template sản phẩm mới, tỷ lệ index của cohort sản phẩm xuất bản trong tháng giảm.

### 10.1. Snapshot tổng quan

| Kỳ | URL mục tiêu | Đã index | Coverage |
| --- | ---: | ---: | ---: |
| Tháng A | 5.000 | 4.500 | 90% |
| Tháng B | 5.400 | 4.650 | 86,1% |
| Tháng C | 5.600 | 4.760 | 85% |

Số URL index vẫn tăng, nhưng coverage giảm. Cần kiểm tra mẫu số tăng do xuất bản URL mới hay do URL cũ mất index.

### 10.2. Phân đoạn theo template

| Nhóm | URL mục tiêu | Đã index | Coverage |
| --- | ---: | ---: | ---: |
| Sản phẩm - template cũ | 3.000 | 2.850 | 95% |
| Sản phẩm - template mới | 600 | 360 | 60% |
| Danh mục | 500 | 475 | 95% |
| Bài hướng dẫn | 1.500 | 1.075 | 71,7% |

Template mới có coverage thấp hơn rõ rệt. Đây là tín hiệu để lấy mẫu URL và so sánh canonical, robots, mã HTTP, nội dung render và liên kết nội bộ giữa template cũ/mới.

### 10.3. Chẩn đoán

Giả sử kiểm tra mẫu cho thấy template mới vô tình tạo canonical trỏ đến URL danh mục cha. Một số trang cũng thiếu nội dung mô tả do API sản phẩm tải lỗi.

Hành động:

1. Sửa template để canonical phản ánh URL sản phẩm chuẩn.
2. Khôi phục dữ liệu mô tả trong HTML hoặc đảm bảo nội dung được render ổn định.
3. Kiểm tra sitemap và liên kết nội bộ trỏ đến URL sản phẩm chuẩn.
4. Kiểm tra lại các URL mẫu và theo dõi cohort sau khi Google crawl lại.
5. Ghi ngày triển khai và so sánh tỷ lệ phục hồi theo snapshot.

Không kết luận template mới là nguyên nhân chỉ từ tương quan. Cần xác minh lỗi canonical/API thực tế trước khi triển khai sửa diện rộng.

## 11. Thiết lập cảnh báo và ngưỡng theo dõi

Không có một tỷ lệ index chuẩn áp dụng cho mọi website. Mức phù hợp phụ thuộc loại trang, quy mô, tốc độ xuất bản, nhu cầu tìm kiếm, mùa vụ và mục tiêu kinh doanh.

### 11.1. Xây dựng baseline

Thu thập một khoảng lịch sử đủ đại diện cho hoạt động bình thường. Tính biến động theo tuần/tháng và theo từng nhóm trang. Với website mới hoặc vừa migration, baseline có thể chưa ổn định; ghi rõ thời gian quan sát và tránh đặt ngưỡng quá chặt.

### 11.2. Điều kiện cảnh báo có thể dùng

- Coverage của nhóm P1 giảm vượt ngưỡng đã thống nhất.
- Số URL mục tiêu bị `noindex` hoặc robots chặn tăng bất thường.
- Tỷ lệ 5xx/soft 404 tăng trên template quan trọng.
- Canonical Google chọn khác canonical mong muốn tăng theo nhóm.
- Cohort URL mới có tỷ lệ index thấp hơn baseline sau cửa sổ theo dõi đã chọn.
- URL đã index trước đó chuyển sang trạng thái chưa index với quy mô đáng kể.
- Một locale hoặc thư mục có biến động khác thường so với các nhóm còn lại.

Ngưỡng nên kết hợp tỷ lệ và số URL tuyệt đối. Ví dụ, giảm 10 điểm phần trăm ở nhóm chỉ có 10 URL có ý nghĩa khác giảm 2 điểm ở nhóm có 100.000 URL; tuy nhiên một URL P1 duy nhất cũng có thể đáng cảnh báo nếu đó là trang kinh doanh cốt lõi.

### 11.3. Tránh cảnh báo giả

- Không cảnh báo chỉ vì số URL index thay đổi khi website xuất bản hoặc gỡ nội dung theo kế hoạch.
- Không coi URL có `noindex` đúng chủ đích là lỗi coverage.
- Không so sánh các snapshot có mẫu số hoặc quy tắc phân loại khác nhau mà không hiệu chỉnh.
- Không dùng dữ liệu Search Console chưa cập nhật như bằng chứng sự cố mới.
- Không kích hoạt cảnh báo từ một URL mẫu nếu chưa xác minh phạm vi ảnh hưởng.

## 12. Những sai lầm thường gặp

- **Dùng tổng số URL trong sitemap làm mẫu số:** sitemap có thể chứa URL không chuẩn hoặc thiếu URL mục tiêu.
- **Đưa mọi URL tồn tại vào mẫu số:** làm tỷ lệ bị pha loãng bởi tham số, tài khoản và biến thể không cần index.
- **Loại URL lỗi khỏi mẫu số sau khi thấy báo cáo:** che giấu chính vấn đề cần theo dõi.
- **Chỉ xem coverage toàn website:** bỏ sót template, locale hoặc nhóm trang quan trọng bị giảm.
- **Chỉ báo cáo phần trăm:** không thấy quy mô thực và thay đổi mẫu số.
- **Không lưu snapshot:** không biết URL nào mới index hoặc mất index.
- **Coi mọi URL chưa index là lỗi:** một số URL không nên xuất hiện trong kết quả tìm kiếm.
- **Đồng nhất crawl với index:** URL được crawl vẫn có thể không được lập chỉ mục.
- **Dùng Search Analytics để xác định index:** hiệu suất tìm kiếm không phải trạng thái index của từng URL.
- **Coi URL Inspection là dữ liệu hàng loạt đầy đủ:** công cụ/API kiểm tra URL cụ thể và có giới hạn.
- **Dùng Indexing API cho mọi trang:** API này không dành cho mọi loại nội dung website.
- **Bỏ qua canonical Google chọn:** có thể đếm trùng hoặc hiểu nhầm URL đại diện.
- **So sánh cohort không cùng tuổi:** nhóm URL mới chưa có cùng thời gian được Google xử lý.
- **Kết luận nguyên nhân từ tương quan:** biến động coverage cần được xác minh bằng HTML, header, log và cấu hình.
- **Không ghi nhận thay đổi taxonomy:** làm đứt chuỗi thời gian và so sánh nhóm không chính xác.

## 13. Checklist nghiệm thu báo cáo index coverage

### Danh mục URL và mẫu số

- [ ] Đã xác định URL mục tiêu index và lý do từng nhóm thuộc tập này.
- [ ] Mẫu số dựa trên URL chuẩn có mục tiêu độc lập, không chỉ dựa vào sitemap.
- [ ] URL bị lỗi nhưng vẫn là mục tiêu chưa bị loại khỏi mẫu số một cách tùy tiện.
- [ ] URL trùng lặp/alternate được xử lý theo canonical và quyết định rõ ràng.
- [ ] Quy tắc chuẩn hóa URL và taxonomy có phiên bản.

### Dữ liệu và chỉ số

- [ ] Có snapshot định kỳ và lưu lịch sử trạng thái.
- [ ] Hiển thị tử số, mẫu số, tỷ lệ và thay đổi theo kỳ.
- [ ] Phân loại lý do chưa index và giữ nhóm chưa xác định.
- [ ] Có coverage theo loại trang, template, thư mục, locale và cohort phù hợp.
- [ ] Theo dõi URL mới, mất index, được index lại và thay đổi mẫu số.
- [ ] Nguồn, thời điểm và giới hạn của dữ liệu được ghi rõ.

### Điều tra và hành động

- [ ] Xác định nhóm bị ảnh hưởng trước khi chọn URL mẫu.
- [ ] Kiểm tra URL Inspection, canonical, robots, noindex và HTTP.
- [ ] Kiểm tra sitemap, liên kết nội bộ, crawl và log khi cần.
- [ ] Đánh giá nội dung/render cho nhóm đã crawl nhưng chưa index.
- [ ] Ghi owner, mức ưu tiên, hành động và tiêu chí hoàn thành.
- [ ] Theo dõi phục hồi ở snapshot sau và xác minh nguyên nhân.

## Kết luận

Theo dõi độ bao phủ chỉ mục cần bắt đầu từ tập URL chuẩn mà website thực sự muốn index. Hãy lưu snapshot theo thời gian, hiển thị cả số lượng và tỷ lệ, phân tích lý do chưa index, rồi phân đoạn theo loại trang, template, thư mục, thị trường, cohort và mức ưu tiên. Search Console cung cấp tín hiệu quan trọng nhưng có giới hạn về mẫu, độ trễ và khả năng truy xuất hàng loạt; cần kết hợp danh mục URL nội bộ, crawl website, URL Inspection và log. Khi mẫu số ổn định, taxonomy nhất quán và mỗi biến động được điều tra theo nhóm, dashboard sẽ giúp phát hiện vấn đề sớm và ưu tiên đúng trang cần xử lý.
