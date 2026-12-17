# Bàn giao dự án di chuyển website bằng bản đồ URL, kiểm thử redirect và đối chiếu metadata

Di chuyển website có thể thay đổi tên miền, cấu trúc URL, nền tảng CMS, giao diện, hệ thống máy chủ hoặc nhiều thành phần cùng lúc. Mỗi thay đổi đều có thể ảnh hưởng đến khả năng truy cập, thu thập dữ liệu, lập chỉ mục và hiệu suất tìm kiếm tự nhiên. Một dự án chỉ được bàn giao tốt khi đội ngũ tiếp nhận biết URL cũ đã được xử lý thế nào, URL mới trả về kết quả gì, metadata có đúng với kế hoạch hay không và còn rủi ro nào cần theo dõi.

Ba tài sản quan trọng của gói bàn giao SEO là **bản đồ URL**, **bằng chứng kiểm thử redirect** và **bảng đối chiếu metadata trước/sau**. Chúng giúp truy nguyên thay đổi từ URL nguồn đến URL đích, phát hiện trang bị mất hoặc chuyển sai, xác nhận tín hiệu SEO quan trọng và phân công người xử lý lỗi còn lại. Chỉ ghi rằng “đã cấu hình redirect” hoặc “đã chuyển dữ liệu xong” chưa đủ để xác nhận chất lượng.

Bài học này trình bày cách chuẩn bị dữ liệu trước migration, xây dựng và kiểm tra URL map, đối chiếu metadata, thực hiện kiểm tra sau cutover và bàn giao hồ sơ có thể tiếp tục sử dụng. Quy trình cần điều chỉnh theo quy mô website, loại migration và mức rủi ro của từng nhóm URL.

## 1. Xác định phạm vi migration và tiêu chí bàn giao

Trước khi kiểm tra URL, cần xác định website đang thay đổi những gì. Mỗi loại migration có rủi ro khác nhau và có thể diễn ra đồng thời.

| Loại migration | Ví dụ | Rủi ro SEO cần chú ý |
|---|---|---|
| Thay đổi tên miền | `example-old.com` sang `example-new.com` | Redirect giữa domain, xác minh thuộc tính, liên kết ngoài, canonical, sitemap và tín hiệu thương hiệu |
| Thay đổi cấu trúc URL | `/category/item` sang `/products/item` | Mapping từng URL, redirect, liên kết nội bộ, canonical và URL tham chiếu trong dữ liệu có cấu trúc |
| Chuyển nền tảng CMS | CMS cũ sang nền tảng mới | Khác biệt template, metadata, phân trang, render, robots và cách sinh URL |
| Thay đổi giao thức hoặc hostname | HTTP sang HTTPS, `www` sang non-`www` | Chuẩn hóa hostname, chứng chỉ, redirect, canonical và tài nguyên hỗn hợp |
| Thiết kế lại website | Thay template, điều hướng hoặc cấu trúc trang | Nội dung bị thiếu, heading, liên kết nội bộ, metadata, dữ liệu có cấu trúc và trải nghiệm di động |
| Hợp nhất hoặc loại bỏ nội dung | Nhiều trang cũ gộp thành một trang mới | Chọn URL thay thế phù hợp, xử lý URL không còn tương đương và tránh redirect sai đích |

Một dự án có thể kết hợp nhiều loại trên. Ghi rõ phần nào thay đổi, phần nào được giữ nguyên và nhóm URL nào nằm trong phạm vi. Nếu không có ranh giới rõ, việc nghiệm thu dễ bỏ sót subdomain, ngôn ngữ, thư mục, landing page chiến dịch hoặc URL có tham số.

### Xác định mục tiêu và điều kiện hoàn tất

Mục tiêu migration thường là duy trì khả năng truy cập và chuyển các trang, tín hiệu cùng chức năng sang cấu trúc mới. Không nên cam kết traffic hoặc thứ hạng giữ nguyên tuyệt đối vì nhu cầu, cạnh tranh và hệ thống tìm kiếm có thể thay đổi. Thay vào đó, xác định các điều kiện có thể kiểm chứng:

- [ ] Tất cả URL quan trọng trong phạm vi đã được phân loại và có phương án xử lý.
- [ ] URL cũ cần giữ giá trị có redirect trực tiếp đến trang mới tương đương.
- [ ] URL mới trả về trạng thái phù hợp, có nội dung chính và không bị chặn lập chỉ mục ngoài dự kiến.
- [ ] Canonical, robots, sitemap, liên kết nội bộ và metadata khớp với thiết kế đã duyệt.
- [ ] Không có redirect loop, chuỗi redirect không cần thiết hoặc đích chuyển hướng sai.
- [ ] Các lỗi còn lại có mức độ, người phụ trách, thời hạn và phương án xử lý rõ ràng.
- [ ] Đội ngũ nhận bàn giao có dữ liệu, quyền truy cập và tài liệu để tiếp tục giám sát.

### Phân định vai trò

| Vai trò | Trách nhiệm chính |
|---|---|
| Chủ sở hữu SEO | Xác định yêu cầu SEO, duyệt URL map, tiêu chuẩn redirect, metadata và kết quả nghiệm thu |
| Đội phát triển hoặc nền tảng | Cấu hình redirect, routing, canonical, template, robots, sitemap và xử lý lỗi kỹ thuật |
| Nội dung/biên tập | Xác nhận nội dung được giữ, cập nhật, hợp nhất hoặc loại bỏ; duyệt title, description và heading |
| Quản lý dự án | Theo dõi phụ thuộc, lịch cutover, quyết định, rủi ro và người chịu trách nhiệm |
| Đối tác migration/agency | Cung cấp dữ liệu crawl, mapping, đề xuất, kết quả kiểm thử và tài liệu bàn giao theo hợp đồng |
| Đội vận hành sau bàn giao | Theo dõi lỗi, xử lý ticket, xác nhận các mốc và lưu hồ sơ thay đổi |

Mỗi đầu việc cần một người chịu trách nhiệm cuối. Quyền triển khai redirect hoặc thay đổi cấu hình diện rộng cần được phê duyệt riêng theo quy trình phát hành của website.

## 2. Thu thập dữ liệu nền trước khi di chuyển

URL map chỉ tốt khi danh sách URL nguồn đủ đầy đủ. Không nên chỉ lấy URL từ sitemap hiện tại vì sitemap có thể thiếu trang cũ, trang đang nhận liên kết ngoài, URL có traffic hoặc URL từng được tham chiếu từ chiến dịch.

### Tạo danh sách URL nguồn

Kết hợp nhiều nguồn:

- Crawl website cũ để thu thập URL nội bộ có thể khám phá được.
- Sitemap XML hiện tại và các sitemap theo ngôn ngữ, loại nội dung hoặc danh mục.
- Google Search Console: trang có lượt hiển thị, lượt nhấp và dữ liệu lập chỉ mục.
- Công cụ phân tích: landing page nhận organic sessions, chuyển đổi hoặc doanh thu.
- Log máy chủ nếu có: URL bot và người dùng thực sự truy cập, mã phản hồi và tần suất.
- Danh sách backlink hoặc URL được website khác trỏ đến.
- Danh mục nội dung trong CMS, cơ sở dữ liệu sản phẩm và các trang không được liên kết nội bộ.
- Redirect hiện có, tài liệu migration cũ và danh sách URL từ các chiến dịch quan trọng.

Mỗi nguồn có giới hạn riêng. Crawl không thấy URL mồ côi; sitemap có thể lỗi thời; Search Console có độ trễ và giới hạn dữ liệu; log cần được phân tích theo user-agent và thời gian. Hợp nhất các nguồn giúp giảm nguy cơ bỏ sót.

### Ghi lại đường cơ sở

Trước cutover, lưu dữ liệu hiệu suất và kỹ thuật theo khoảng thời gian phù hợp với mùa vụ của website. Tối thiểu nên có:

- Organic clicks, impressions và CTR theo trang hoặc nhóm trang.
- Organic sessions và các chuyển đổi quan trọng theo landing page.
- Trạng thái phản hồi HTTP, indexability, canonical và robots của URL nguồn.
- Title, meta description, H1, ngôn ngữ và dữ liệu có cấu trúc của các trang quan trọng.
- Nhóm URL nhận backlink, traffic hoặc doanh thu đáng kể.
- Các lỗi đã tồn tại trước migration để tránh quy nhầm cho bản phát hành mới.

Ghi rõ ngày bắt đầu/kết thúc, múi giờ, bộ lọc, thuộc tính Search Console, property phân tích và cách xuất dữ liệu. Nếu có thay đổi tracking, consent hoặc công cụ phân tích trong cùng đợt, đánh dấu rõ vì chúng có thể làm số liệu sau migration khác trước migration.

### Chuẩn hóa dữ liệu crawl

Trước khi ghép dữ liệu từ nhiều nguồn, thống nhất cách biểu diễn URL. Cần xác định cách xử lý:

- Giao thức HTTP/HTTPS và hostname `www`/không `www`.
- Chữ hoa/chữ thường trong path.
- Dấu gạch chéo cuối URL.
- Ký tự Unicode, dấu tiếng Việt và percent-encoding.
- Query parameters, thứ tự tham số và các tham số theo dõi.
- Fragment sau dấu `#` và URL phân trang.
- Slash kép, URL mã hóa hoặc đường dẫn có ký tự đặc biệt.

Không xóa mọi query parameter một cách máy móc. Một số tham số có thể làm thay đổi nội dung hoặc trạng thái trang; số khác chỉ dùng để theo dõi. Cần phân loại trước khi chuẩn hóa và kiểm thử.

## 3. Xây dựng bản đồ URL nguồn đến URL đích

URL map là bảng ghi nhận cách mỗi URL cũ được xử lý trong website mới. Đây là tài liệu làm việc giữa SEO, nội dung, kỹ thuật và quản lý dự án. Bản đồ cần thể hiện quyết định cho từng URL, kể cả trường hợp giữ nguyên, hợp nhất hoặc không còn trang thay thế.

### Các cột nên có

| Cột | Ý nghĩa |
|---|---|
| `source_url` | URL đầy đủ của trang trên website cũ |
| `source_status` | Mã phản hồi, indexability và trạng thái nội dung hiện tại |
| `source_type` | Bài viết, danh mục, sản phẩm, trang dịch vụ, tài nguyên hoặc loại khác |
| `source_priority` | Mức ưu tiên dựa trên traffic, chuyển đổi, backlink và vai trò kinh doanh |
| `target_url` | URL đích dự kiến trên website mới; để trống khi không có trang thay thế |
| `mapping_action` | Giữ nguyên, redirect, hợp nhất, cập nhật, 404/410 hoặc cần quyết định |
| `redirect_type` | 301, 308, 302, 307 hoặc không áp dụng |
| `reason` | Lý do chọn URL đích hoặc lý do không chuyển hướng |
| `expected_status` | Mã phản hồi mong đợi của URL nguồn và URL đích |
| `owner` | Người chịu trách nhiệm xác nhận mapping |
| `test_status` | Chưa kiểm tra, đạt, lỗi hoặc cần xem xét |
| `notes` | Điều kiện, ngoại lệ và bằng chứng liên quan |

Ví dụ dữ liệu giả định:

| URL nguồn | URL đích | Hành động | Lý do |
|---|---|---|---|
| `https://old.example.com/blog/seo-audit` | `https://new.example.com/knowledge/seo-audit` | 301 | Bài được chuyển sang đường dẫn mới, nội dung tương đương |
| `https://old.example.com/services/seo` | `https://new.example.com/seo-services` | 301 | Trang dịch vụ được thay thế và giữ cùng mục đích |
| `https://old.example.com/category/old-topic` | `https://new.example.com/guides/topic` | Cần duyệt | Cần xác nhận trang mới bao phủ đúng nội dung và ý định |
| `https://old.example.com/event-2020` | — | 410 hoặc 404 | Sự kiện đã kết thúc, không có nội dung thay thế phù hợp |
| `https://old.example.com/product/model-a` | `https://new.example.com/products/model-a` | 301 | Sản phẩm tiếp tục tồn tại trên nền tảng mới |

Các URL trong bảng chỉ là ví dụ minh họa. Đích thực tế phải được xác nhận theo nội dung và chức năng của từng trang.

### Chọn URL đích tương đương

Ưu tiên URL mới có cùng chủ đề, mục đích, đối tượng và giá trị chính với URL cũ. Khi nội dung cũ được hợp nhất, URL đích cần bao phủ phần thông tin quan trọng và đáp ứng nhu cầu người dùng tương ứng.

Không redirect tất cả URL lỗi hoặc bị xóa về trang chủ. Nếu đích không liên quan, người dùng có thể gặp nội dung không đúng kỳ vọng và công cụ tìm kiếm có thể xem đó là soft 404. Với nội dung đã loại bỏ và không có trang thay thế phù hợp, có thể trả về 404 hoặc 410 theo quyết định sản phẩm và chính sách lưu trữ.

Nếu trang chỉ đổi URL nhưng nội dung không đổi, mapping thường trực tiếp. Nếu một trang cũ được chia thành nhiều trang mới, cần quyết định URL nào là đích phù hợp nhất và cập nhật nội dung điều hướng để người đọc tìm được phần còn lại. Không tạo nhiều redirect đích chỉ vì một URL cũ có nhiều từ khóa.

### Quy tắc cho redirect

- Dùng redirect vĩnh viễn như 301 hoặc 308 khi URL thực sự được thay thế lâu dài.
- Dùng 302 hoặc 307 cho thay đổi tạm thời có chủ đích; không dùng tạm thời như cấu hình mặc định cho migration vĩnh viễn.
- Ưu tiên redirect trực tiếp từ URL cũ đến URL cuối cùng, tránh chuỗi nhiều bước.
- Không tạo vòng lặp redirect.
- Giữ lại query parameter có ý nghĩa; loại bỏ tham số theo dõi chỉ khi đã xác nhận an toàn.
- Xử lý riêng các biến thể hostname, giao thức, slash và chữ hoa/thường.
- Đảm bảo URL đích trả về mã 200 và nội dung phù hợp.
- Cập nhật liên kết nội bộ để trỏ thẳng đến URL mới thay vì phụ thuộc redirect.

Redirect 301 và 308 đều thể hiện chuyển hướng vĩnh viễn; 308 giữ nguyên phương thức HTTP, còn 301 có thể có hành vi thay đổi phương thức ở một số client. Với trang web thông thường dùng GET, 301 là lựa chọn phổ biến. Việc chọn mã cụ thể cần phù hợp với kiến trúc ứng dụng và phương thức được sử dụng.

### Xử lý URL không có mapping rõ ràng

Đánh dấu các trường hợp chưa đủ dữ liệu thành `NEEDS_REVIEW` hoặc trạng thái tương đương. Không tự động chọn trang chủ làm đích. Người phụ trách nội dung và SEO cần xác định:

1. Trang cũ còn giá trị hoặc có người dùng cần truy cập không?
2. Có trang mới nào thực sự thay thế được nội dung hoặc chức năng không?
3. Có thể hợp nhất nội dung và bổ sung phần còn thiếu không?
4. Nếu không có trang thay thế, nên trả 404, 410 hay giữ một trang thông báo hữu ích?
5. Các liên kết nội bộ, sitemap, backlink quan trọng hoặc tham chiếu chiến dịch cần cập nhật thế nào?

## 4. Kiểm tra chất lượng URL map trước cutover

URL map cần được kiểm tra trước khi đội kỹ thuật triển khai. Sai mapping có thể tạo lỗi hàng loạt và rất khó phát hiện nếu chỉ kiểm tra một vài URL mẫu.

### Kiểm tra tính đầy đủ

- Mỗi URL nguồn trong phạm vi có một hành động rõ ràng.
- URL quan trọng từ traffic, chuyển đổi, backlink và sitemap đã được đối chiếu.
- Không có URL nguồn bị bỏ trống target hoặc action mà chưa ghi lý do.
- URL đích tồn tại hoặc đã được xác nhận sẽ tạo trước cutover.
- Không có nhiều URL cũ vô tình bị dồn vào một đích không liên quan.
- Các URL có query parameter, phân trang, ngôn ngữ hoặc biến thể cần xử lý riêng đã được nhận diện.

### Kiểm tra tính hợp lệ

- URL nguồn và đích phải đầy đủ, đúng hostname, giao thức và đường dẫn.
- URL đích không trỏ về chính URL nguồn trong trường hợp cần redirect.
- URL đích không tạo chuỗi redirect đã biết.
- URL đích không bị chặn bởi robots hoặc noindex ngoài chủ đích.
- URL đích có nội dung đúng với mapping và canonical dự kiến.
- Các mapping trùng lặp hoặc xung đột đã được xử lý theo quy tắc ưu tiên.

### Kiểm tra bằng quy tắc và kiểm tra thủ công

Có thể dùng bảng tính hoặc script để phát hiện URL trùng, target trùng bất thường, ô trống, sai hostname, mapping tự trỏ và các pattern không hợp lệ. Sau kiểm tra tự động, cần duyệt thủ công các URL có traffic hoặc chuyển đổi cao, trang quan trọng về kinh doanh và các trường hợp hợp nhất nội dung.

Không chỉ lấy mẫu ngẫu nhiên. Mẫu kiểm tra cần bao gồm các nhóm URL khác nhau, các pattern redirect, các trường hợp có tham số, các URL đã đổi cấu trúc và các trang có rủi ro cao. Với website lớn, kiểm tra tự động toàn bộ danh sách và kiểm tra thủ công theo mức ưu tiên.

### Quản lý phiên bản URL map

Mỗi phiên bản cần có ngày, người chỉnh sửa, người duyệt và mô tả thay đổi. Khi kỹ thuật cập nhật redirect rule, cần ghi lại mapping nào đã triển khai, mapping nào bị thay đổi và lý do. Không để file spreadsheet cá nhân trở thành bản duy nhất mà đội vận hành không thể tìm thấy.

## 5. Kiểm thử redirect trên môi trường staging và production

Redirect cần được kiểm tra ở hai thời điểm: trước cutover trên môi trường có thể thử nghiệm và sau cutover trên domain thật. Staging có thể dùng hostname hoặc xác thực riêng; kết quả staging không thay thế việc kiểm tra production vì cấu hình CDN, DNS, proxy và cache có thể khác.

### Kiểm tra trước cutover

Trên staging hoặc môi trường kiểm thử tương đương, xác nhận:

- Các rule redirect được nạp đúng và không xung đột với routing của CMS.
- URL đích tồn tại, nội dung tải được và trả mã dự kiến.
- Không có loop, chuỗi redirect hoặc lỗi 5xx.
- Các biến thể hostname, HTTP/HTTPS, slash và query parameter được xử lý đúng.
- URL không có mapping được xử lý theo quyết định 404/410 hoặc trang thay thế.
- Các redirect rule không ảnh hưởng nhầm đến đường dẫn mới.

Không để staging vô tình được lập chỉ mục. Khi dùng cơ chế chặn staging, phải có checklist gỡ chặn hoặc thay cấu hình tương ứng khi production được mở. Không sao chép nguyên chỉ thị noindex của staging sang website mới.

### Kiểm tra sau cutover

1. Kiểm tra DNS, TLS/chứng chỉ, hostname và khả năng truy cập trang chủ.
2. Chạy danh sách URL cũ quan trọng và kiểm tra mã redirect, URL cuối cùng và nội dung đích.
3. Crawl website mới để tìm liên kết nội bộ còn trỏ đến domain hoặc đường dẫn cũ.
4. Kiểm tra các URL mới có mã 200, canonical đúng và không bị noindex ngoài ý muốn.
5. Kiểm tra sitemap XML, robots.txt, hreflang nếu có và điều hướng chính.
6. Kiểm tra các trang có doanh thu, chuyển đổi, backlink và traffic lớn trước.
7. Ghi nhận lỗi, thời điểm, URL bị ảnh hưởng, bằng chứng và người xử lý.

### Kiểm tra mã phản hồi và đích cuối

Có thể dùng `curl` để xem chuỗi redirect. Ví dụ:

```bash
curl -sS -L -o /dev/null -w "status=%{http_code} final=%{url_effective} redirects=%{num_redirects}\n" "https://old.example.com/old-path"
```

Lệnh này cho biết mã phản hồi cuối, URL cuối cùng và số lần chuyển hướng. Để xem header của phản hồi đầu tiên, có thể dùng:

```bash
curl -sS -D - -o /dev/null "https://old.example.com/old-path"
```

Khi kiểm tra, cần dùng GET hoặc cách gửi request tương thích với ứng dụng. Một số máy chủ xử lý HEAD khác GET, nên kết quả chỉ từ `curl -I` có thể không phản ánh đầy đủ hành vi người dùng. Cũng cần kiểm tra qua trình duyệt hoặc công cụ crawl để xác nhận nội dung cuối cùng.

### Những lỗi redirect thường gặp

| Lỗi | Biểu hiện | Cách xử lý |
|---|---|---|
| Redirect loop | URL chuyển qua lại giữa hai hoặc nhiều địa chỉ | Kiểm tra thứ tự rule, hostname, slash và canonicalization |
| Redirect chain | URL cũ qua nhiều URL trung gian mới đến trang cuối | Cập nhật mapping để chuyển trực tiếp đến URL cuối |
| Sai đích | Bài cũ chuyển đến trang chủ hoặc nội dung không tương đương | Chọn lại URL đích hoặc trả 404/410 nếu không có thay thế phù hợp |
| Đích trả 404/5xx | Redirect hoạt động nhưng trang cuối không dùng được | Khôi phục nội dung, sửa routing hoặc cập nhật mapping |
| Redirect tạm thời ngoài ý muốn | URL cũ trả 302/307 dù migration là vĩnh viễn | Xác nhận yêu cầu và đổi sang redirect vĩnh viễn phù hợp |
| URL mới tự redirect | URL đích tiếp tục chuyển hướng do rule chuẩn hóa khác | Gộp rule và cập nhật URL map đến đích cuối |
| Mất query parameter | Trang đích thiếu tham số có ý nghĩa | Điều chỉnh rule và kiểm tra từng loại tham số |
| Redirect nhầm trang mới | Rule pattern áp dụng cả đường dẫn mới | Giới hạn pattern theo hostname hoặc prefix nguồn |
| Soft 404 | Trang đích trả 200 nhưng không có nội dung tương đương | Bổ sung nội dung phù hợp hoặc dùng trạng thái không tìm thấy |

## 6. Đối chiếu metadata trước và sau migration

Metadata và các tín hiệu on-page giúp xác nhận trang mới giữ đúng mục đích, nội dung và khả năng được xử lý như dự kiến. Đối chiếu không có nghĩa mọi giá trị phải giống hệt bản cũ. Một số trường cần giữ nguyên, một số trường có thể được cải thiện theo brief; mọi khác biệt quan trọng cần có lý do và người duyệt.

### Các trường cần so sánh

| Trường | Nội dung kiểm tra | Nguyên tắc bàn giao |
|---|---|---|
| Title | Tiêu đề trang trong HTML | Giữ ý nghĩa và chủ đề; thay đổi phải có lý do biên tập/SEO |
| Meta description | Mô tả trang | Bảo đảm phản ánh nội dung mới và không bị mất trường ngoài ý muốn |
| H1 | Heading chính | Xác nhận chủ đề và cấu trúc trang; không để trống hoặc sinh lặp bất thường |
| Canonical | URL chuẩn được khai báo | Trỏ đến URL chuẩn trên domain mới theo chiến lược đã duyệt |
| Robots meta / X-Robots-Tag | Chỉ thị index/noindex và follow/nofollow | Không để noindex hoặc chặn index sót từ staging |
| Hreflang | Quan hệ giữa các phiên bản ngôn ngữ/khu vực | Các URL tham chiếu phải hợp lệ, tương ứng và có liên kết hai chiều khi áp dụng |
| Open Graph / social metadata | Tiêu đề, mô tả và ảnh chia sẻ | Cập nhật URL và ảnh theo domain mới, giữ nội dung đúng |
| Structured data | Loại schema, thuộc tính và URL tham chiếu | Khớp nội dung hiển thị, URL mới và hướng dẫn áp dụng |
| Breadcrumb | Nhãn và đường dẫn phân cấp | Trỏ đúng các trang hiện hành, không còn URL cũ |
| Nội dung chính | Đoạn văn, heading, bảng, media và CTA | Không mất nội dung quan trọng hoặc thay đổi sai ngữ cảnh |
| Ngôn ngữ và thuộc tính trang | `lang`, URL ngôn ngữ, khu vực | Khớp phiên bản nội dung và chiến lược quốc tế hóa |

### Lập bảng metadata diff

Mỗi URL cần một dòng so sánh trước/sau. Với website lớn, có thể tách các trường thành nhiều cột để lọc và tạo báo cáo tự động.

| URL cũ | URL mới | Trường | Giá trị trước | Giá trị sau | Kết quả | Ghi chú |
|---|---|---|---|---|---|---|
| `/blog/seo-audit` | `/knowledge/seo-audit` | Title | Hướng dẫn audit SEO | Hướng dẫn kiểm tra SEO website | Đã duyệt | Điều chỉnh theo brief |
| `/blog/seo-audit` | `/knowledge/seo-audit` | Canonical | URL cũ | URL mới | Đạt | Canonical tự tham chiếu |
| `/blog/seo-audit` | `/knowledge/seo-audit` | Robots | `index,follow` | `index,follow` | Đạt | Không đổi chỉ thị |
| `/blog/seo-audit` | `/knowledge/seo-audit` | H1 | Audit SEO website | Kiểm tra SEO website | Cần duyệt | Xác nhận phù hợp nội dung |

Các giá trị trong bảng là minh họa. Cần so sánh URL tuyệt đối và dữ liệu thực tế của website, không chỉ so sánh path nếu migration thay domain hoặc giao thức.

### Đánh giá khác biệt có chủ đích

Phân loại kết quả metadata thành:

- **Giữ nguyên:** giá trị cần bảo toàn và đã khớp.
- **Thay đổi đã duyệt:** giá trị khác bản cũ nhưng phù hợp brief hoặc cải tiến đã được phê duyệt.
- **Sai khác ngoài dự kiến:** thay đổi không có lý do, có thể ảnh hưởng nội dung hoặc SEO.
- **Thiếu dữ liệu:** trường bị mất, không đọc được hoặc chưa có người xác nhận.
- **Không áp dụng:** trường không có trên loại trang đó hoặc không thuộc phạm vi.

Không đánh dấu mọi khác biệt là lỗi. Ví dụ, title có thể được biên tập lại để chính xác hơn; nhưng canonical trỏ về domain cũ hoặc robots bị đổi sang noindex ngoài kế hoạch là lỗi cần xử lý. Bảng diff phải giữ cả giá trị trước và sau để người duyệt thấy chính xác điều gì thay đổi.

### Kiểm tra metadata trên HTML thực tế

Đối chiếu source HTML hoặc rendered HTML tùy cách website tạo nội dung. Với trang phụ thuộc JavaScript, kiểm tra cả nội dung sau render và cách công cụ tìm kiếm có thể truy cập. Không chỉ dựa vào nội dung hiển thị trong CMS vì template có thể ghi đè title, canonical hoặc robots.

Kiểm tra các trường có thể xuất hiện nhiều lần như title, canonical hoặc robots meta. Một trang có nhiều canonical hoặc chỉ thị mâu thuẫn cần được xử lý. Với metadata được sinh theo template, lấy mẫu theo từng loại trang và crawl toàn bộ để phát hiện pattern lỗi.

## 7. Đối chiếu nội dung và cấu trúc trang

Metadata đúng vẫn chưa đủ nếu nội dung chính bị mất hoặc thay đổi không được duyệt. Khi chuyển CMS hoặc template, cần xác nhận trang mới giữ được nội dung và chức năng mà người dùng cần.

### Các thành phần nên đối chiếu

- Nội dung chính, đoạn mở đầu và các heading.
- Bảng, danh sách, hình ảnh, video, tệp tải và chú thích.
- CTA, biểu mẫu, nút liên hệ và các thành phần tương tác.
- Liên kết nội bộ, breadcrumb, menu và phân trang.
- Thông tin tác giả, ngày xuất bản, ngày cập nhật và nguồn.
- Dữ liệu có cấu trúc và các URL được nhúng trong dữ liệu đó.
- Nội dung theo ngôn ngữ hoặc khu vực.

Không so sánh nội dung chỉ bằng số ký tự. Cần xác nhận phần thông tin cốt lõi, chức năng và ngữ cảnh được giữ hoặc thay đổi đúng kế hoạch. Một số trang có thể được viết lại; trong trường hợp đó, người duyệt cần xác nhận nội dung mới đáp ứng cùng nhu cầu hoặc có chủ đích thay thế rõ ràng.

### Kiểm tra theo template

Nếu hàng nghìn URL dùng chung template, kiểm tra theo nhóm như trang sản phẩm, danh mục, bài viết, trang dịch vụ, trang tác giả và trang ngôn ngữ. Mỗi template cần có mẫu đại diện và các trường hợp ngoại lệ. Một lỗi trong template có thể ảnh hưởng hàng loạt URL, vì vậy cần kiểm tra pattern chứ không chỉ từng trang riêng lẻ.

### Xác nhận liên kết nội bộ

Sau migration, crawl website mới để tìm:

- Liên kết nội bộ còn trỏ về domain cũ hoặc URL cũ.
- Liên kết dẫn đến redirect thay vì URL đích cuối.
- Liên kết hỏng, trang mồ côi hoặc trang quan trọng không còn được điều hướng đến.
- Menu, breadcrumb, related content và CTA dùng URL không đúng.
- Liên kết trong nội dung, structured data, canonical hoặc hreflang chưa cập nhật.

Ưu tiên sửa liên kết nội bộ tại nguồn. Redirect vẫn cần tồn tại cho người dùng và liên kết ngoài truy cập URL cũ, nhưng website mới nên liên kết trực tiếp đến URL chuẩn.

## 8. Kiểm tra các tín hiệu kỹ thuật liên quan

URL map, redirect và metadata phải được đặt trong bức tranh kỹ thuật đầy đủ. Một URL mới đúng vẫn không có cơ hội hoạt động như mong muốn nếu sitemap, robots, canonical hoặc cấu hình render sai.

### Robots và indexability

- Kiểm tra `robots.txt` của domain mới và các thư mục quan trọng.
- Kiểm tra robots meta và `X-Robots-Tag` trên response.
- Đảm bảo staging hoặc môi trường kiểm thử không bị mở index ngoài chủ đích.
- Xác nhận các trang quan trọng không bị `noindex` hoặc chặn crawl do cấu hình dùng chung.
- Phân biệt chặn crawl với yêu cầu không lập chỉ mục; hai cơ chế có tác dụng khác nhau.

### Canonical và sitemap XML

- Canonical của trang mới trỏ đến URL chuẩn trên website mới.
- Không để canonical tự trỏ về domain cũ sau khi migration hoàn tất, trừ ngoại lệ được phê duyệt.
- Sitemap chỉ chứa URL chuẩn, có thể lập chỉ mục và trả trạng thái phù hợp.
- Sitemap không còn URL cũ, URL redirect hoặc URL lỗi.
- Khai báo sitemap trong robots.txt và công cụ quản trị tìm kiếm được cập nhật theo quy trình.

### Hreflang và phiên bản quốc tế

Nếu website có nhiều ngôn ngữ hoặc khu vực, kiểm tra từng cặp URL tương ứng. Hreflang cần trỏ đến URL hợp lệ, đúng ngôn ngữ/khu vực và phản hồi phù hợp. Kiểm tra tính nhất quán giữa các phiên bản và URL canonical. Không chỉ thay domain trong chuỗi hreflang nếu cấu trúc ngôn ngữ đã thay đổi.

### Dữ liệu có cấu trúc

Kiểm tra URL trong các thuộc tính như `url`, `@id`, `image`, `mainEntityOfPage`, breadcrumb và các tham chiếu đến tổ chức hoặc sản phẩm. Dữ liệu có cấu trúc phải khớp với nội dung thực tế và URL mới. Không giữ dữ liệu của sản phẩm, tác giả hoặc trang đã bị loại bỏ.

### Hiệu suất và khả năng render

Kiểm tra các trang mẫu trên thiết bị di động, trạng thái tải, lỗi tài nguyên, JavaScript và các chỉ số hiệu suất liên quan. Nếu migration thay nền tảng hoặc CDN, cần xác nhận hình ảnh, CSS, JS và API cần thiết không bị chặn hoặc lỗi. Một trang trả 200 nhưng không hiển thị nội dung chính vẫn là lỗi cần xử lý.

## 9. Tổ chức cutover và bàn giao theo giai đoạn

Migration nên có các cổng kiểm soát trước, trong và sau cutover. Cần xác định ai có quyền ra quyết định tiếp tục, tạm dừng hoặc rollback khi xuất hiện lỗi nghiêm trọng.

```mermaid
flowchart TD
    A[Thu thập URL và baseline website cũ] --> B[Hoàn thiện URL map và metadata baseline]
    B --> C[Kiểm tra mapping và cấu hình trên staging]
    C --> D{Pre-launch QA đạt?}
    D -- Không --> E[Sửa lỗi và kiểm tra lại]
    E --> C
    D -- Có --> F[Phê duyệt cutover]
    F --> G[Triển khai website mới và redirect]
    G --> H[Kiểm tra URL, metadata và tín hiệu kỹ thuật]
    H --> I{Post-launch QA đạt?}
    I -- Không --> J[Phân loại lỗi, khắc phục hoặc rollback]
    J --> H
    I -- Có --> K[Bàn giao hồ sơ và theo dõi]
    K --> L[Đánh giá hiệu suất và đóng các việc còn lại]
```

### Trước cutover

- Khóa phiên bản URL map và metadata baseline đã được duyệt.
- Xác nhận bản backup, kế hoạch khôi phục và người có quyền kích hoạt.
- Hoàn thành redirect rule trên môi trường kiểm thử.
- Kiểm tra URL đích, template, nội dung, metadata và liên kết.
- Chuẩn bị sitemap, robots, canonical và các cấu hình domain mới.
- Lập danh sách URL ưu tiên cao và kịch bản smoke test.
- Chốt lịch, người trực, kênh liên lạc và tiêu chí quyết định cutover.

### Trong cutover

- Ghi lại thời điểm bắt đầu, phiên bản phát hành và người thực hiện.
- Triển khai theo thứ tự phụ thuộc đã thống nhất.
- Xác nhận DNS, TLS, hostname và khả năng truy cập.
- Kiểm tra URL cũ và mới theo danh sách smoke test.
- Theo dõi mã phản hồi, lỗi máy chủ, redirect và các trang quan trọng.
- Ghi lại mọi thay đổi ngoài kế hoạch và quyết định liên quan.

### Sau cutover

- Crawl domain mới và kiểm tra URL nguồn từ danh sách cũ.
- So sánh redirect với URL map đã duyệt.
- Đối chiếu metadata, nội dung và liên kết nội bộ.
- Kiểm tra robots, canonical, sitemap, hreflang và structured data.
- Kiểm tra dữ liệu Search Console và phân tích sau khi hệ thống có dữ liệu.
- Ghi lỗi theo mức độ, người phụ trách, thời hạn và bằng chứng xác nhận.

### Điều kiện xem xét rollback

Rollback cần được quyết định theo rủi ro và khả năng khôi phục, không chỉ dựa vào một biến động traffic ngắn. Có thể xác định trước ngưỡng kích hoạt khi xảy ra lỗi nghiêm trọng như website không truy cập được, redirect diện rộng sai đích, trang quan trọng bị noindex, nội dung chính bị mất hoặc lỗi dữ liệu làm hệ thống không thể vận hành.

Kế hoạch rollback phải nêu rõ thành phần nào được khôi phục, ai thực hiện, dữ liệu nào có thể bị ảnh hưởng và cách giữ nhất quán giữa redirect, DNS, CMS và nội dung. Không rollback tùy tiện nếu nó tạo ra trạng thái URL hoặc dữ liệu khó kiểm soát hơn. Mọi quyết định cần có log và người phê duyệt.

## 10. Bộ hồ sơ bàn giao cần có

Một gói bàn giao tốt giúp đội tiếp nhận hiểu hiện trạng và tiếp tục công việc mà không phải tái dựng toàn bộ quyết định. Tối thiểu nên gồm:

| Tài liệu | Nội dung | Người sở hữu sau bàn giao |
|---|---|---|
| URL map đã duyệt | Danh sách URL nguồn/đích, hành động, lý do, ưu tiên và trạng thái kiểm thử | SEO và vận hành website |
| Redirect rules | Cấu hình đã triển khai, phạm vi, thứ tự rule và phiên bản | Đội kỹ thuật |
| Redirect test results | URL đã kiểm tra, mã phản hồi, đích cuối, số lần redirect, thời điểm và kết quả | SEO/QA |
| Metadata diff | Giá trị trước/sau, khác biệt, lý do và trạng thái phê duyệt | SEO và biên tập |
| Crawl trước/sau | Cấu hình crawl, danh sách URL, lỗi và kết quả so sánh | SEO/technical SEO |
| Baseline hiệu suất | Dữ liệu traffic, truy vấn, chuyển đổi và nhóm URL quan trọng | SEO và phân tích |
| Danh sách lỗi còn mở | Mức độ, bằng chứng, người phụ trách, thời hạn và phương án | Người tiếp nhận dự án |
| Kế hoạch giám sát | Chỉ số, nhịp kiểm tra, cảnh báo và đầu mối xử lý | SEO và vận hành |
| Quyết định và ngoại lệ | Các mapping đặc biệt, thay đổi phạm vi, phê duyệt và lý do | Quản lý dự án/SEO |
| Quyền truy cập và tài sản | Tài khoản, quyền, tài liệu, công cụ và thông tin bàn giao an toàn | Chủ sở hữu hệ thống |

Không lưu mật khẩu hoặc khóa truy cập trực tiếp trong URL map hay bảng bàn giao. Dùng hệ thống quản lý bí mật và quy trình cấp quyền của doanh nghiệp.

### Mẫu bảng kiểm thử redirect

| URL nguồn | URL đích mong đợi | URL cuối thực tế | Mã nguồn | Số redirect | Kết quả | Bằng chứng |
|---|---|---|---:|---:|---|---|
| `https://old.example.com/a` | `https://new.example.com/a` | `https://new.example.com/a` | 301 | 1 | PASS | Log hoặc ảnh chụp kiểm tra |
| `https://old.example.com/b` | `https://new.example.com/b` | `https://new.example.com/` | 301 | 1 | FAIL | Mapping sai đích |
| `https://old.example.com/c` | `https://new.example.com/c` | `https://new.example.com/c` | 301 | 2 | REVIEW | Có chuỗi redirect |

Các kết quả trên chỉ minh họa cách ghi nhận. Một redirect có hai bước có thể vẫn truy cập được nhưng nên được sửa để đi trực tiếp đến đích cuối.

### Mẫu bảng nghiệm thu metadata

| URL mới | Title | Description | H1 | Canonical | Robots | Kết quả |
|---|---|---|---|---|---|---|
| `/knowledge/a` | Khớp bản duyệt | Khớp bản duyệt | Đúng nội dung | Tự tham chiếu | Index, follow | PASS |
| `/knowledge/b` | Bị mất | Khác bản duyệt | Đúng nội dung | Trỏ domain cũ | Noindex ngoài ý muốn | FAIL |

Gắn link đến bản diff chi tiết hoặc lưu giá trị trước/sau trong các cột riêng. Không chỉ ghi PASS/FAIL mà thiếu bằng chứng và người xác nhận.

## 11. Theo dõi sau bàn giao và chẩn đoán biến động

Migration không kết thúc ngay khi website mới hoạt động. Cần có giai đoạn giám sát để phát hiện lỗi phát sinh khi bot thu thập dữ liệu, người dùng truy cập hoặc cache được cập nhật.

### Theo dõi kỹ thuật

- Mã phản hồi 4xx/5xx và thay đổi bất thường theo nhóm URL.
- Redirect sai, redirect chain, loop và URL đích không tồn tại.
- URL mới bị noindex hoặc bị chặn crawl ngoài dự kiến.
- Canonical được khai báo và canonical mà công cụ tìm kiếm chọn.
- Sitemap được đọc và URL quan trọng được phát hiện.
- Liên kết nội bộ hỏng, trang mồ côi và tài nguyên không tải.
- Log crawl hoặc truy cập bot nếu có thể sử dụng.

### Theo dõi hiệu suất

Phân đoạn dữ liệu theo URL cũ/mới, loại trang, thư mục, thị trường, thiết bị và nhóm truy vấn. Theo dõi:

- Clicks, impressions, CTR và truy vấn trong Search Console.
- Organic sessions, chuyển đổi và doanh thu trong hệ thống phân tích.
- Mức độ lập chỉ mục của nhóm URL quan trọng.
- Hiệu suất của trang có traffic, backlink hoặc chuyển đổi cao trước migration.

Không chỉ nhìn tổng traffic toàn website. Một nhóm trang có thể giảm mạnh trong khi nhóm khác tăng, khiến tổng số che khuất lỗi mapping. So sánh với baseline tương ứng và cân nhắc mùa vụ, nhu cầu, thay đổi tracking và các chiến dịch đồng thời.

### Phân loại nguyên nhân

| Dấu hiệu | Hướng kiểm tra |
|---|---|
| Nhiều URL cũ không chuyển đến URL mới | URL map, redirect rule, hostname, DNS và thứ tự cấu hình |
| URL mới trả 200 nhưng không được lập chỉ mục | Robots, canonical, chất lượng/nội dung, liên kết nội bộ và tín hiệu lập chỉ mục |
| Clicks giảm ở một nhóm thư mục | Mapping, template, metadata, nội dung, sitemap và nhu cầu tìm kiếm của nhóm đó |
| Impressions còn nhưng CTR giảm | Title, snippet, ý định truy vấn, SERP và mức phù hợp của trang mới |
| Traffic giảm nhưng tracking cũng thay đổi | Consent, tag, cấu hình phân tích, domain referral và cách phân bổ nguồn |
| Trang mới nhận traffic nhưng chuyển đổi giảm | Nội dung, CTA, biểu mẫu, điều hướng, tốc độ và sự phù hợp của landing page |
| Nhiều trang có canonical về một URL | Template, cấu hình CMS, quy tắc canonical và mapping nội dung |

Các dấu hiệu chỉ gợi ý hướng điều tra, không tự chứng minh nguyên nhân. Cần đối chiếu dữ liệu kỹ thuật và dữ liệu hiệu suất trước khi kết luận.

### Giữ redirect và tài liệu lâu dài

Redirect từ URL cũ đến URL thay thế nên được duy trì đủ lâu để người dùng, bot và các liên kết bên ngoài có thể tiếp tục đến nội dung mới. Không xóa redirect ngay sau khi dự án đóng. Với migration đổi domain, tiếp tục duy trì quyền kiểm soát domain cũ, chứng chỉ và cấu hình cần thiết theo chính sách tổ chức.

Nếu sau này thay đổi URL mới lần nữa, cập nhật redirect cũ để đi thẳng đến URL cuối cùng và chỉnh URL map. Lưu lịch sử thay đổi để tránh tạo chuỗi redirect qua nhiều lần migration.

## 12. Ví dụ thực hành: bàn giao migration từ website cũ sang website mới

Giả sử một website nội dung chuyển từ domain `old.example.com` sang `new.example.com` và đồng thời đổi cấu trúc một số đường dẫn. Nhóm dự án đã crawl website cũ, xuất dữ liệu hiệu suất và thống kê backlink. Sau khi hợp nhất dữ liệu, họ tạo URL map và phân loại các URL theo mức ưu tiên.

### Trước cutover

Nhóm phát hiện ba nhóm chính:

1. URL giữ nguyên path nhưng đổi domain.
2. URL đổi path do chuyển danh mục hoặc CMS.
3. URL cũ không còn nội dung tương đương.

Nhóm 1 được xử lý bằng redirect trực tiếp sang domain mới. Nhóm 2 được mapping theo nội dung và chức năng. Nhóm 3 được biên tập viên xác nhận có hoặc không có trang thay thế; URL không có đích tương đương sẽ không bị chuyển đại trà về trang chủ.

Metadata baseline được lưu cho các URL quan trọng. Đội SEO và biên tập duyệt các thay đổi title, description và H1; đội kỹ thuật xác nhận canonical, robots và sitemap trên staging. Các URL có query parameter được kiểm tra riêng để tránh làm mất chức năng tìm kiếm hoặc lọc sản phẩm.

### Sau cutover

Đội QA chạy toàn bộ URL map qua bộ kiểm thử redirect, kiểm tra mã phản hồi và URL cuối. Một nhóm URL chuyển qua hai lần redirect do rule chuẩn hóa hostname và rule đổi path; đội kỹ thuật gộp rule để chuyển trực tiếp. Một số URL đích có canonical trỏ về domain cũ do template chưa cập nhật; lỗi được ghi ticket và xác nhận lại sau khi sửa.

Bảng metadata diff phát hiện một nhóm trang bị mất meta description và một template đặt noindex ngoài dự kiến. Các lỗi này được phân loại theo mức ảnh hưởng, gán người xử lý và kiểm tra lại trên production. Sau đó nhóm crawl lại toàn website và lưu kết quả làm bằng chứng nghiệm thu.

### Bàn giao

Gói bàn giao gồm URL map đã duyệt, redirect test results, metadata diff, crawl trước/sau, baseline hiệu suất, danh sách lỗi còn mở và lịch theo dõi. Chủ sở hữu SEO nhận các tài liệu và đầu mối kỹ thuật; đội vận hành tiếp tục kiểm tra lỗi 4xx/5xx, canonical, sitemap và hiệu suất theo nhóm URL.

Ví dụ cho thấy migration không thể nghiệm thu chỉ bằng việc domain mới mở được. Cần chứng minh từng nhóm URL được xử lý theo quyết định, trang đích hoạt động đúng và các tín hiệu quan trọng khớp với kế hoạch.

## 13. Checklist bàn giao dự án migration

### Dữ liệu và URL map

- [ ] Đã thu thập URL từ crawl, sitemap, Search Console, analytics, backlink và nguồn phù hợp.
- [ ] Đã lưu baseline và cấu hình dữ liệu trước migration.
- [ ] Đã chuẩn hóa URL theo quy tắc được thống nhất.
- [ ] Mỗi URL nguồn có action và lý do rõ ràng.
- [ ] URL đích tương đương về nội dung hoặc chức năng.
- [ ] Các URL không có đích thay thế được xử lý có chủ đích.
- [ ] URL map có phiên bản, người duyệt và lịch sử thay đổi.

### Redirect

- [ ] Redirect vĩnh viễn/tạm thời được chọn đúng mục đích.
- [ ] Không có loop hoặc chain không cần thiết.
- [ ] URL cuối trả mã phù hợp và nội dung đúng.
- [ ] Query parameter, hostname, giao thức và slash đã được kiểm tra.
- [ ] Không redirect hàng loạt URL không liên quan về trang chủ.
- [ ] Redirect đã được kiểm tra trên staging và production.
- [ ] Bằng chứng kiểm thử có URL, mã phản hồi, đích cuối và thời điểm.

### Metadata và nội dung

- [ ] Title, description, H1 và canonical đã được đối chiếu.
- [ ] Robots meta và X-Robots-Tag đúng theo mục tiêu indexability.
- [ ] Hreflang, Open Graph, breadcrumb và structured data đã được kiểm tra khi áp dụng.
- [ ] Nội dung chính, hình ảnh, CTA, liên kết và thông tin tác giả được giữ hoặc thay đổi có duyệt.
- [ ] Khác biệt ngoài dự kiến có ticket và người chịu trách nhiệm.

### Kỹ thuật và phát hành

- [ ] DNS, TLS, hostname và website mới hoạt động ổn định.
- [ ] Robots.txt, sitemap, canonical và indexability được xác nhận.
- [ ] Liên kết nội bộ trỏ đến URL mới trực tiếp.
- [ ] Không có lỗi render hoặc tài nguyên nghiêm trọng.
- [ ] Kế hoạch cutover, rollback và người phê duyệt được lưu.
- [ ] URL quan trọng đã được smoke test sau phát hành.

### Hồ sơ và giám sát

- [ ] URL map, redirect rules, test results và metadata diff đã bàn giao.
- [ ] Crawl trước/sau và baseline hiệu suất được lưu ở vị trí dùng chung.
- [ ] Danh sách lỗi còn mở có mức độ, người phụ trách và hạn xử lý.
- [ ] Quyền truy cập và tài sản đã được chuyển giao theo quy trình.
- [ ] Có lịch theo dõi kỹ thuật và hiệu suất sau migration.
- [ ] Redirect từ URL cũ được duy trì theo kế hoạch.

## 14. Nguyên tắc đóng dự án

Chỉ đóng dự án khi URL map đã được duyệt, redirect được kiểm tra, metadata và nội dung đã được đối chiếu, các lỗi nghiêm trọng được xử lý và hồ sơ bàn giao có thể sử dụng. Những lỗi chưa thể xử lý ngay phải được ghi rõ ảnh hưởng, lý do, người phụ trách, thời hạn và cách theo dõi.

Đội tiếp nhận cần biết nơi lưu từng tài liệu, cách đọc trạng thái kiểm thử, ai có quyền thay đổi redirect và cách báo sự cố. Mọi cập nhật sau migration cần tiếp tục được ghi nhận trong URL map hoặc hệ thống quản lý thay đổi để tránh mất dấu các quyết định ban đầu.

Một dự án migration được bàn giao tốt khi đội ngũ có thể lần theo từng URL từ nguồn đến đích, xác nhận redirect bằng dữ liệu thực tế, nhìn thấy khác biệt metadata có chủ đích và tiếp tục theo dõi website mới bằng một đường cơ sở rõ ràng. Đây là nền tảng để bảo vệ khả năng truy cập và giảm rủi ro SEO trong suốt quá trình chuyển đổi.
