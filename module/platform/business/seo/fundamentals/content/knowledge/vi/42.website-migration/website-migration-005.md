# Thiết kế redirect hàng loạt một bước và xử lý URL không có trang thay thế phù hợp

Trong một đợt di chuyển website, URL cũ có thể thay đổi vì đổi domain, đổi cấu trúc thư mục, chuẩn hóa slug, hợp nhất nội dung hoặc loại bỏ sản phẩm và bài viết. Nếu URL cũ vẫn nhận lượt truy cập từ kết quả tìm kiếm, backlink, bookmark hoặc liên kết bên ngoài, website cần quyết định rõ phản hồi nào phù hợp cho từng URL.

Với URL có trang thay thế thực sự tương đương, hãy chuyển trực tiếp URL cũ đến URL đích cuối cùng bằng một redirect phù hợp. Mỗi URL cũ nên đi qua một bước chuyển hướng, không đi qua chuỗi URL trung gian. Với URL không có trang thay thế phù hợp, hãy trả trạng thái không tìm thấy hoặc đã bị gỡ bỏ (thường là HTTP 404 hoặc 410), giữ thông báo hữu ích cho người dùng và loại URL đó khỏi các nguồn liên kết nội bộ/sitemap đang được kiểm soát. Không chuyển hàng loạt URL không liên quan về trang chủ chỉ để tránh lỗi 404.

Thiết kế redirect hàng loạt bắt đầu bằng kiểm kê URL và lập bản đồ old URL → final URL. Bản đồ phải thể hiện cả trường hợp redirect, giữ nguyên URL, hợp nhất nội dung, trả 404/410 và ngoại lệ cần xử lý thủ công. Quy tắc tự động chỉ nên áp dụng khi mẫu URL và quan hệ nội dung đủ nhất quán. Những URL quan trọng, có traffic, backlink hoặc intent đặc thù cần được rà soát riêng.

Mục tiêu của bài học là giúp đội migration tạo mapping có thể kiểm tra, triển khai theo thứ tự ưu tiên, tránh redirect chain/loop, xử lý URL bị loại bỏ đúng cách và xác minh kết quả sau phát hành. Redirect là một phần của migration; chất lượng nội dung đích, internal links, canonical, sitemap, hreflang và khả năng crawl/index cũng phải được kiểm tra đồng bộ.

Sau bài học, người học có thể:

- Phân biệt redirect với phản hồi 404/410 và xác định khi nào dùng từng loại.
- Xác định URL đích tương đương dựa trên nội dung, intent và chức năng.
- Lập redirect map hàng loạt từ URL cũ đến URL cuối cùng theo nguyên tắc một bước.
- Xử lý URL không có replacement mà không tạo redirect không liên quan.
- Chuẩn hóa URL và xử lý query parameters, trailing slash, hostname, protocol và chữ hoa/thường.
- Thiết kế quy tắc redirect theo thứ tự ưu tiên, có ngoại lệ và tránh xung đột.
- Kiểm tra redirect chain, loop, soft 404, lỗi status và đích không hợp lệ.
- Triển khai, QA và monitoring redirect trên môi trường phù hợp.
- Cập nhật internal links, canonical, sitemap, hreflang và các tham chiếu liên quan.
- Lập kế hoạch rollback và đánh giá hiệu quả sau migration.

## 1. Redirect giải quyết vấn đề gì trong migration?

URL là địa chỉ mà người dùng, công cụ tìm kiếm và website khác sử dụng để truy cập tài nguyên. Khi địa chỉ thay đổi, các tham chiếu đến URL cũ không tự động biết URL mới. Redirect giúp trình duyệt và crawler được hướng đến địa chỉ thay thế.

### Những nguyên nhân làm URL thay đổi

- Chuyển từ HTTP sang HTTPS.
- Chuyển từ `www` sang non-`www` hoặc ngược lại.
- Đổi domain hoặc hợp nhất nhiều domain.
- Đổi cấu trúc thư mục, ví dụ `/blog/` sang `/resources/`.
- Chuẩn hóa slug hoặc quy tắc trailing slash.
- Hợp nhất nhiều bài viết thành một tài nguyên tốt hơn.
- Thay CMS hoặc nền tảng ecommerce.
- Loại bỏ sản phẩm, danh mục, hồ sơ hoặc nội dung không còn phục vụ.

### Nếu không xử lý URL cũ

Người dùng có thể gặp lỗi, backlink trỏ đến trang không còn tồn tại, kết quả tìm kiếm có thể dẫn đến trang lỗi và crawler tiếp tục truy cập URL cũ. Website cũng có thể mất khả năng chuyển tiếp tín hiệu và ngữ cảnh từ URL cũ sang tài nguyên thay thế phù hợp.

### Redirect không thay thế nội dung tốt

Redirect chỉ xử lý việc điều hướng từ một địa chỉ sang địa chỉ khác. Nếu trang đích không đáp ứng cùng nhu cầu, nội dung mỏng hoặc không còn phù hợp, việc redirect không tự tạo ra một replacement chất lượng. Cần đánh giá cả URL và nội dung đích.

## 2. Phân loại URL trước khi tạo redirect map

Không phải URL cũ nào cũng cần redirect. Hãy phân loại trước để không ép mọi trường hợp vào cùng một quy tắc.

| Nhóm URL cũ | Quyết định thường dùng | Điều kiện |
|---|---|---|
| Có trang mới tương đương 1:1 | Redirect vĩnh viễn đến URL mới | Nội dung, intent hoặc chức năng tương đương. |
| Nhiều trang cũ được hợp nhất thành một trang | Redirect từng URL cũ đến trang hợp nhất | Trang mới bao phủ hợp lý nhu cầu chính của các trang cũ. |
| Có trang thay thế gần nhất và vẫn đáp ứng intent | Redirect đến trang đó sau review | Mức tương đồng đủ cao, không gây hiểu lầm. |
| Không còn tài nguyên tương đương | Trả 404 hoặc 410 | Nội dung đã bị gỡ và không có replacement phù hợp. |
| URL lỗi do gõ sai hoặc chưa từng tồn tại | Trả 404 | Không tạo redirect chỉ để che lỗi. |
| URL trùng do biến thể hostname/protocol/path | Redirect đến URL chuẩn | Có một canonical URL rõ ràng. |
| URL tạm thời chuyển sang nơi khác | Redirect tạm thời | Nội dung gốc dự kiến quay lại. |
| URL vẫn hợp lệ và không đổi | Giữ nguyên, trả 200 | Không cần redirect. |

### Tạo inventory có trạng thái quyết định

Mỗi URL cần có một quyết định rõ: `REDIRECT`, `KEEP_200`, `404`, `410`, `MERGE_REDIRECT`, `REVIEW` hoặc `EXCLUDE`. Không để URL chưa phân loại bị đưa vào một regex rộng theo mặc định.

### Phân biệt URL quan trọng và URL ít giá trị

Ưu tiên rà soát thủ công URL có:

- Organic clicks/impressions đáng kể.
- Backlinks hoặc referring domains có giá trị.
- Chuyển đổi, doanh thu hoặc lead.
- Lượt truy cập trực tiếp và bookmark.
- Vị trí quan trọng trong cấu trúc website.
- Vai trò trong hreflang hoặc hành trình đa ngôn ngữ.

URL ít traffic vẫn cần được xử lý đúng, nhưng mức độ kiểm tra có thể khác nhau.

## 3. Chọn trang thay thế phù hợp

Một redirect tốt đưa người dùng đến tài nguyên đáp ứng cùng nhu cầu hoặc mục đích rõ ràng. Không chọn đích chỉ vì nó tồn tại hoặc có cùng một từ khóa trong URL.

### Các tiêu chí đánh giá replacement

1. **Chủ đề:** nội dung đích nói về cùng chủ đề hoặc cùng sản phẩm/dịch vụ.
2. **Search intent:** người dùng có thể hoàn thành cùng tác vụ sau khi được chuyển hướng không?
3. **Mức độ bao phủ:** trang mới có chứa thông tin quan trọng từ trang cũ không?
4. **Tính tương đương chức năng:** trang sản phẩm cũ có được thay bằng sản phẩm tương đương, trang tài liệu cũ bằng tài liệu phù hợp không?
5. **Thị trường/ngôn ngữ:** trang đích có đúng locale, currency và ngôn ngữ không?
6. **Tính ổn định:** URL đích có phải URL cuối cùng, canonical và trả 200 không?
7. **Chất lượng:** trang đích có hữu ích và được duy trì không?

### Ví dụ mapping phù hợp

| URL cũ | URL đích | Lý do |
|---|---|---|
| `/blog/seo-audit-guide` | `/guides/seo-audit` | Bài cũ được chuyển và cập nhật tại trang hướng dẫn mới. |
| `/products/model-a-2022` | `/products/model-a-2024` | Model mới là replacement chính thức và đáp ứng cùng nhu cầu. |
| `/category/coffee-makers` | `/coffee-machines` | Danh mục mới giữ cùng loại sản phẩm và intent. |
| `/news/old-policy` | `/resources/policy-history` | Trang mới lưu trữ và giải thích cùng chính sách. |

Các URL trong bảng chỉ là ví dụ. Tên gần nhau không đủ để chứng minh hai trang tương đương.

### Khi nào trang danh mục có thể là replacement?

Trang danh mục có thể là đích hợp lý nếu URL cũ là trang sản phẩm đã ngừng bán và người dùng có ý định khám phá các sản phẩm cùng loại, đồng thời danh mục mới thực sự cung cấp lựa chọn phù hợp. Nếu URL cũ là một model cụ thể có đặc điểm, hướng dẫn hoặc lịch sử riêng mà danh mục không thể thay thế, redirect đến danh mục có thể làm mất ngữ cảnh. Cần quyết định theo intent và nội dung, không theo quy tắc “mọi sản phẩm hết hàng về category”.

### Khi nào nên hợp nhất nhiều URL?

Có thể redirect nhiều URL cũ đến một URL mới khi nội dung được hợp nhất và trang mới đáp ứng hợp lý các chủ đề/tác vụ chính của những trang cũ. Nếu các trang cũ phục vụ intent rất khác nhau, không nên gom tất cả vào một trang chỉ để giảm số lượng URL.

## 4. Xử lý URL không có trang thay thế phù hợp

Đây là quyết định quan trọng trong migration. Một URL không có replacement nên phản hồi đúng trạng thái tài nguyên, thay vì được chuyển hướng tùy tiện.

### Dùng 404 khi tài nguyên không tìm thấy

HTTP 404 phù hợp khi URL không có tài nguyên hiện tại. Ví dụ:

- URL sai hoặc không tồn tại.
- Trang đã bị gỡ và không có nội dung thay thế.
- Một URL cũ không thể xác định được tài nguyên tương ứng.

Trang 404 nên giải thích rằng nội dung không tìm thấy và cung cấp điều hướng hữu ích như tìm kiếm, danh mục hoặc liên kết đến nội dung phổ biến. Phần thân trang có thể có thiết kế thương hiệu, nhưng response HTTP phải thực sự là 404.

### Dùng 410 khi tài nguyên đã bị gỡ bỏ có chủ đích

HTTP 410 Gone thể hiện rõ tài nguyên đã bị loại bỏ và dự kiến không quay lại. Có thể dùng khi doanh nghiệp biết chắc nội dung đã bị gỡ vĩnh viễn và không có replacement. 410 không phải cách bảo đảm xóa URL khỏi chỉ mục ngay lập tức hoặc tạo lợi thế xếp hạng; nó là tín hiệu trạng thái rõ ràng cho tài nguyên đã gone.

### Không redirect mọi URL về homepage

Redirect hàng loạt URL không liên quan về trang chủ có thể khiến người dùng không đến được nội dung họ mong đợi và có thể bị xem như soft 404. Homepage không phải replacement mặc định cho sản phẩm, bài viết, hồ sơ hoặc danh mục đã bị gỡ.

### Không redirect đến trang gần giống chỉ vì muốn tránh 404

Nếu trang đích không đáp ứng intent, redirect có thể làm người dùng bối rối và không giữ được giá trị của URL cũ. Một 404/410 đúng bản chất thường tốt hơn một redirect sai đích.

### Khi nào nên giữ lại trang cũ thay vì xóa?

Trước khi chọn 404/410, hãy xem liệu trang cũ có thể:

- Cập nhật thông tin và tiếp tục phục vụ nhu cầu.
- Chuyển thành trang lưu trữ có giá trị lịch sử.
- Giữ lại hướng dẫn, tài liệu hoặc thông tin hỗ trợ người dùng.
- Thể hiện rõ sản phẩm đã ngừng bán và đề xuất lựa chọn phù hợp.

Nếu nội dung vẫn hữu ích và có thể duy trì chính xác, giữ trang 200 có thể tốt hơn xóa. Nếu nội dung không còn phù hợp, không có replacement và không có giá trị duy trì, trả 404/410.

### Soft 404 là gì?

Soft 404 xảy ra khi trang thể hiện như không tìm thấy nội dung nhưng máy chủ trả HTTP 200, hoặc URL được redirect đến trang không liên quan. Điều này gây nhầm lẫn cho người dùng và crawler. Hãy trả đúng status code cho trạng thái thực tế.

## 5. Chọn mã redirect phù hợp

Mã HTTP cho biết redirect có tính tạm thời hay vĩnh viễn và có ảnh hưởng đến cách xử lý request method.

| Mã | Ý nghĩa | Trường hợp thường dùng |
|---|---|---|
| 301 Moved Permanently | Chuyển vĩnh viễn | URL cũ được thay thế ổn định bằng URL mới. |
| 308 Permanent Redirect | Chuyển vĩnh viễn, giữ nguyên method/body | Cần semantics vĩnh viễn và giữ request method. |
| 302 Found | Chuyển tạm thời theo cách phổ biến | Nội dung tạm thời ở URL khác. |
| 307 Temporary Redirect | Chuyển tạm thời, giữ nguyên method/body | Cần giữ request method. |
| 404 Not Found | Không tìm thấy | URL không có tài nguyên hiện tại. |
| 410 Gone | Đã gỡ bỏ | Tài nguyên bị loại bỏ có chủ đích và không dự kiến quay lại. |

### Redirect vĩnh viễn

Với migration đã xác định URL cũ được thay bằng URL mới lâu dài, thường dùng 301 hoặc 308 tùy yêu cầu kỹ thuật. Đích cần là URL cuối cùng trả thành công, không phải một URL trung gian.

### Redirect tạm thời

302 hoặc 307 phù hợp khi nội dung chỉ tạm thời được phục vụ ở địa chỉ khác và URL gốc dự kiến hoạt động lại. Không dùng redirect tạm thời cho migration vĩnh viễn chỉ vì muốn “thử trước” nếu bản chất đã là thay đổi lâu dài.

### Tránh meta refresh và JavaScript redirect cho migration chính

Ưu tiên redirect HTTP ở server/CDN/application layer. Meta refresh hoặc JavaScript redirect phụ thuộc vào việc tải và xử lý trang, có thể làm trải nghiệm và khả năng crawl phức tạp hơn. Không dùng chúng thay cho quy tắc redirect HTTP rõ ràng khi di chuyển URL.

## 6. Nguyên tắc redirect một bước (one-hop)

Mỗi URL cũ nên được chuyển trực tiếp đến URL cuối cùng. Nếu URL cũ A chuyển sang B, rồi B chuyển sang C, đó là redirect chain hai bước. Với mapping migration, hãy thiết kế A → C ngay từ đầu.

### Ví dụ chain không mong muốn

```text
http://www.example.com/old-product
  -> https://www.example.com/old-product
  -> https://www.example.com/products/new-product
  -> https://example.com/products/new-product/
```

Chuỗi trên đi qua nhiều bước vì thay protocol, hostname, slug và trailing slash. Có thể lập một quy tắc cuối cùng để URL cũ đi thẳng đến URL chuẩn:

```text
http://www.example.com/old-product
  -> https://example.com/products/new-product/
```

### Lợi ích của one-hop

- Giảm độ trễ do nhiều lần request.
- Giảm nguy cơ một mắt xích bị lỗi hoặc bị xóa.
- Giúp crawler tiếp cận trang đích nhanh hơn.
- Dễ kiểm tra, debug và duy trì.
- Giảm khả năng redirect chain tích lũy qua nhiều lần migration.

### Không chỉ sửa mapping mới

Website có thể đã có redirect cũ từ các lần migration trước. Trước khi phát hành, hãy kiểm tra cả chuỗi hiện hữu và cập nhật mapping để URL lịch sử đi trực tiếp đến đích cuối cùng. Nếu URL trung gian vẫn có backlink hoặc traffic, cần giữ đường chuyển trực tiếp phù hợp.

### Đích phải là canonical cuối cùng

URL đích trong mapping nên:

- Trả HTTP 200 khi tài nguyên hợp lệ.
- Không redirect tiếp.
- Có canonical phù hợp, thường tự tham chiếu với trang độc lập.
- Không bị noindex hoặc robots block ngoài ý muốn.
- Đúng protocol, hostname, path và locale.
- Nội dung đáp ứng intent của URL cũ.

## 7. Chuẩn hóa URL trước khi lập mapping

URL cũ và mới có thể khác nhau ở hostname, protocol, chữ hoa/thường, encoding, dấu `/` cuối, query string hoặc quy tắc locale. Cần thống nhất chuẩn trước khi tạo redirect.

### Các thành phần cần kiểm tra

- Scheme: `http` hoặc `https`.
- Hostname: `www` hoặc non-`www`, domain cũ hoặc mới.
- Port nếu có.
- Path và dấu `/` cuối.
- Chữ hoa/thường.
- URL encoding của ký tự đặc biệt và Unicode.
- Query parameters.
- Fragment identifier (`#section`).

### Quy tắc chuẩn hóa

Chọn một URL format chuẩn cho site mới. Ví dụ:

```text
https://example.com/category/air-purifiers/
```

Sau đó đảm bảo mapping đưa các biến thể cũ đến đúng URL chuẩn này, thay vì để mỗi biến thể đi qua nhiều quy tắc khác nhau.

### Chữ hoa/thường

Path có thể phân biệt chữ hoa/thường tùy server và nền tảng. Không tự chuyển toàn bộ path sang lowercase nếu hệ thống cũ có URL phân biệt case hoặc slug chứa dữ liệu nhạy case. Kiểm kê các biến thể thực tế và kiểm tra routing của nền tảng.

### Trailing slash

Chọn một chuẩn có hoặc không có dấu `/` cuối cho từng loại URL. Nếu cả hai dạng đều truy cập được, một dạng nên redirect trực tiếp đến canonical form. Không để URL cũ redirect qua một dạng trung gian rồi mới đến URL chuẩn.

### URL encoding

Kiểm tra ký tự có dấu, khoảng trắng, dấu `%`, ký tự Unicode và dấu phân cách. Tránh decode/encode nhiều lần khiến path không còn khớp hoặc query bị thay đổi.

### Query parameters

Phân loại query parameters:

- Tham số nội dung thực sự làm thay đổi tài nguyên.
- Tham số lọc/sắp xếp.
- Tham số tracking như UTM.
- Tham số session hoặc kỹ thuật.
- Tham số không hợp lệ hoặc không còn hỗ trợ.

Quyết định rõ tham số nào cần giữ, bỏ hoặc chuẩn hóa. Không loại bỏ mọi query string một cách máy móc nếu chúng đại diện cho biến thể nội dung quan trọng. Ngược lại, không giữ các tham số session/tracking không cần thiết trong URL đích nếu chúng tạo URL trùng lặp hoặc làm hỏng canonical.

### Fragment identifier

Phần sau dấu `#` thường không được gửi trong HTTP request đến server. Vì vậy server-side redirect không thể dựa vào fragment như một query parameter thông thường. Nếu cần giữ vị trí nội dung, thiết kế URL đích và hành vi phía trình duyệt phù hợp; không giả định server nhìn thấy fragment.

## 8. Thiết kế redirect map

Redirect map là tài liệu trung tâm mô tả cách xử lý từng URL cũ. Nó phải có thể review, kiểm tra tự động và dùng trực tiếp cho triển khai.

### Các cột đề xuất

| Cột | Mô tả |
|---|---|
| old_url | URL cũ đầy đủ hoặc path theo quy ước đã thống nhất. |
| new_url | URL đích cuối cùng; để trống nếu 404/410/keep. |
| action | REDIRECT, KEEP_200, 404, 410, REVIEW hoặc EXCLUDE. |
| status_code | 301, 308, 302, 307, 404 hoặc 410 theo quyết định. |
| reason | Lý do chọn đích hoặc không redirect. |
| content_match | Exact, strong, partial, none hoặc manual review. |
| priority | Critical, high, medium, low. |
| source_type | Product, category, article, location, resource... |
| old_clicks | Dữ liệu Search Console của URL cũ. |
| old_ref_domains | Số referring domains hoặc chỉ báo backlink. |
| old_conversions | Chuyển đổi nếu có. |
| reviewer | Người rà soát mapping. |
| qa_status | Pending, passed, failed hoặc exception. |

### Ví dụ redirect map

```csv
old_url,new_url,action,status_code,reason,content_match,priority
/blog/seo-basics,/guides/seo-basics,REDIRECT,301,Content moved,exact,high
/products/model-a-2022,/products/model-a-2024,REDIRECT,301,Official successor,strong,high
/category/coffee-makers,/coffee-machines/,REDIRECT,301,Category renamed,exact,high
/old-campaign-summer,,410,410,Campaign expired with no replacement,none,low
/legacy-profile/123,,404,404,Profile removed and no public replacement,none,medium
/help/shipping,/support/delivery,REDIRECT,301,Support article moved,strong,high
```

Đây là dữ liệu minh họa. Trong file thực tế, cột `action` và `status_code` phải khớp nhau; không để URL đích rỗng cho một dòng redirect.

### Một URL cũ có nhiều ứng viên đích

Ghi danh sách ứng viên, đánh giá intent/content match và chọn một đích duy nhất sau review. Không triển khai nhiều redirect cho cùng một source path dựa trên quy tắc chồng lấn không xác định.

### Một URL đích nhận nhiều URL cũ

Điều này có thể hợp lý khi nhiều trang cũ được hợp nhất. Kiểm tra từng source có thực sự được trang đích bao phủ hay không. Không gom hàng trăm URL không liên quan về một trang chỉ vì nó là trang đang hoạt động.

### URL cũ trùng hoặc alias

Chuẩn hóa source URL trước khi kiểm tra trùng. Nếu nhiều dòng có cùng old URL nhưng khác new URL, phải xử lý xung đột trước khi deploy.

## 9. Ưu tiên mapping thủ công và mapping tự động

Migration lớn có thể có hàng chục nghìn hoặc hàng triệu URL. Cần kết hợp review thủ công với quy tắc tự động, nhưng không để automation tạo mapping sai hàng loạt.

### Nhóm cần review thủ công

- URL có traffic, backlinks hoặc conversion cao.
- URL có nhiều ứng viên replacement.
- Nội dung đã hợp nhất hoặc chia nhỏ.
- Sản phẩm ngừng bán không có model thay thế rõ ràng.
- URL đa ngôn ngữ hoặc đa thị trường.
- URL có query parameters làm thay đổi nội dung.
- URL lịch sử có giá trị tham khảo.
- URL có redirect hiện hữu hoặc canonical đặc biệt.

### Có thể tự động hóa khi

- Quy tắc slug cũ/mới có quan hệ xác định.
- Cùng một ID tài nguyên được giữ qua nền tảng mới.
- Path pattern có ánh xạ 1:1 rõ ràng.
- Nội dung đích đã được xác minh tồn tại và trả 200.
- Các ngoại lệ đã được tách ra trước.

### Không tự động suy replacement chỉ từ chuỗi URL

Hai slug có cùng từ khóa không có nghĩa nội dung tương đương. Ví dụ `/blog/seo-audit` không nhất thiết thay thế được `/services/seo-audit`; một bài hướng dẫn và một trang dịch vụ phục vụ intent khác nhau.

### Dùng confidence score có review

Có thể phân loại mức tương đồng:

- Exact: cùng tài nguyên, URL đổi.
- Strong: nội dung được chuyển/cập nhật và vẫn đáp ứng cùng intent.
- Partial: chỉ một phần nhu cầu được đáp ứng, cần review.
- None: không có replacement.

Chỉ exact/strong mới nên được cân nhắc tự động sau kiểm tra. Partial cần review thủ công; none nên được xử lý 404/410 hoặc giữ lại trang cũ nếu còn giá trị.

## 10. Quy tắc redirect hàng loạt và thứ tự ưu tiên

Redirect map có thể được triển khai bằng danh sách exact matches, quy tắc pattern, regex, routing trong application hoặc CDN/server config. Dù dùng cách nào, thứ tự xử lý phải rõ ràng.

### Thứ tự ưu tiên gợi ý

1. Ngoại lệ bảo mật/pháp lý hoặc URL cần giữ nguyên.
2. Exact mapping cho URL quan trọng.
3. Mapping theo ID tài nguyên hoặc slug có quan hệ 1:1.
4. Mapping theo pattern đã được kiểm tra.
5. Quy tắc chuẩn hóa hostname/protocol/path.
6. Xử lý URL không có replacement bằng 404/410.
7. Fallback 404 cho URL không xác định.

Thứ tự thực tế phụ thuộc kiến trúc. Điểm cốt lõi là exact exceptions phải được xử lý trước quy tắc rộng và fallback không được biến URL không liên quan thành redirect.

### Exact mapping

Exact mapping là cách an toàn nhất cho URL quan trọng và các trường hợp có quan hệ nội dung riêng. Mỗi source có một destination cụ thể.

### Pattern mapping

Pattern phù hợp khi toàn bộ nhóm URL tuân theo một quy tắc chuyển đổi nhất quán. Ví dụ:

```text
/old-products/{slug}
    -> /products/{slug}/
```

Chỉ áp dụng nếu slug được giữ nguyên, URL đích tồn tại và nội dung thực sự tương đương. Cần kiểm tra các ngoại lệ như slug đổi, sản phẩm bị xóa hoặc ID khác.

### Regex và wildcard

Regex mạnh nhưng có thể tạo redirect sai nếu biểu thức quá rộng. Trước khi deploy:

- Chạy pattern trên danh sách URL cũ thực tế.
- Xem cả URL match và URL không nên match.
- Kiểm tra capture groups và encoding.
- Kiểm tra thứ tự rule.
- Kiểm tra destination có tồn tại.
- Test các trường hợp rỗng, dấu gạch, ký tự đặc biệt và path gần giống.

### Tránh quy tắc redirect quá rộng

Không dùng quy tắc kiểu “mọi URL không tồn tại chuyển đến `/`”. Fallback nên trả 404/410, trừ khi có một quy tắc mapping rõ ràng.

## 11. Tránh redirect chain và redirect loop

Redirect chain là một URL phải qua nhiều lần chuyển hướng mới đến trang cuối. Redirect loop là chuỗi chuyển hướng quay lại URL đã đi qua, khiến trình duyệt không thể hoàn tất.

### Ví dụ redirect chain

```text
/old-category
  -> /category-new
  -> /shop/category-new/
  -> https://example.com/shop/category-new/
```

Mapping nên được rút gọn:

```text
/old-category
  -> https://example.com/shop/category-new/
```

### Ví dụ redirect loop

```text
/old-a -> /old-b
/old-b -> /old-a
```

### Nguyên nhân thường gặp

- Nhiều lớp redirect ở CDN, web server và application.
- Quy tắc hostname/protocol chồng lấn.
- Trailing slash rule xung đột với slug mapping.
- URL đích vẫn nằm trong danh sách source của rule khác.
- Redirect map được tạo từ mapping cũ chưa được resolve đến final destination.
- Query string làm rule match lặp.

### Cách kiểm tra

- Resolve từng source đến URL cuối cùng.
- Ghi lại mọi hop và status code.
- Từ chối mapping có hơn một hop nếu mục tiêu là one-step.
- Phát hiện cycle trong đồ thị redirect.
- Kiểm tra URL đích không redirect ngược về source.
- Kiểm tra cả HTTP/HTTPS và www/non-www variants.

### Không chỉ kiểm tra URL mới

Một URL cũ có thể đã có redirect từ trước migration. Kiểm tra đường đi từ các source lịch sử, không chỉ từ path mới nhất trong file mapping.

## 12. Xử lý query parameters và URL variants

Query parameters có thể thay đổi nội dung, lọc sản phẩm, sắp xếp, phân trang hoặc chỉ phục vụ tracking. Redirect map phải có chính sách rõ ràng cho từng nhóm.

### Giữ tham số khi cần

Ví dụ `?variant=blue` có thể xác định biến thể sản phẩm. Nếu trang mới hỗ trợ cùng biến thể, giữ hoặc chuyển tham số tương ứng.

### Loại tham số tracking khi phù hợp

Các tham số UTM hoặc click identifiers có thể được giữ để đo lường nếu hệ thống cần, hoặc được loại theo chính sách. Quyết định cần nhất quán và không làm mất dữ liệu attribution ngoài ý muốn.

### Không gộp mọi filter URL

Một số filter tạo landing page có giá trị; một số khác tạo vô số URL không cần index. Cần phân biệt URL filter có search demand và nội dung độc lập với các biến thể không có giá trị. Redirect hoặc canonical hóa theo chính sách faceted navigation đã xác định.

### Query parameter order

Nếu thứ tự tham số không làm thay đổi nội dung, có thể chuẩn hóa. Nhưng đừng giả định mọi hệ thống đều coi thứ tự hoặc encoding giống nhau; kiểm tra ứng dụng và cache key.

### Session IDs

Không đưa session ID cũ vào URL đích nếu không cần. Session identifiers trong URL có thể gây duplicate URLs và rủi ro privacy.

## 13. Xử lý URL đa ngôn ngữ và đa thị trường

Website đa locale cần ánh xạ đúng phiên bản ngôn ngữ/thị trường. Không chuyển mọi URL cũ sang homepage của ngôn ngữ mặc định.

### Mapping theo locale

Ví dụ:

```text
/en/products/air-purifier-a
    -> /en-us/products/air-purifier-a/

/vi/san-pham/may-loc-khong-khi-a
    -> /vi/san-pham/may-loc-khong-khi-a/
```

Chỉ redirect chéo locale nếu nội dung tương đương và chính sách thị trường yêu cầu. Người dùng ở locale Việt Nam không nên bị chuyển sang trang tiếng Anh không liên quan chỉ vì URL cũ không có bản dịch mới.

### Kiểm tra hreflang

Sau migration:

- Hreflang trên trang mới phải trỏ đến URL mới hợp lệ.
- Các phiên bản locale cần tham chiếu lẫn nhau theo cấu hình đúng.
- URL cũ không nên còn nằm trong hreflang nếu đã redirect.
- Canonical và hreflang cần nhất quán theo phiên bản trang.
- Xử lý `x-default` nếu website dùng.

### Locale không có replacement

Nếu một phiên bản ngôn ngữ bị ngừng và không có trang tương đương, quyết định giữ trang thông báo, trả 404/410 hoặc chuyển đến một trang cùng locale thực sự hữu ích. Không tự động chuyển mọi URL sang locale khác.

## 14. Xử lý URL sản phẩm và ecommerce

Ecommerce có nhiều trường hợp sản phẩm hết hàng, ngừng bán, thay model hoặc biến thể bị loại bỏ.

### Sản phẩm tạm hết hàng

Nếu sản phẩm dự kiến quay lại, giữ trang hoạt động và cung cấp thông tin hết hàng, thời gian dự kiến hoặc lựa chọn thay thế. Không redirect chỉ vì hết hàng tạm thời.

### Sản phẩm ngừng bán có model kế nhiệm

Redirect đến model kế nhiệm nếu model mới thực sự thay thế và đáp ứng nhu cầu tương tự. Cập nhật thông tin về khác biệt nếu người dùng cần biết.

### Sản phẩm ngừng bán không có replacement

Các lựa chọn:

- Giữ trang lưu trữ nếu có giá trị hướng dẫn, thông số, hỗ trợ hoặc lịch sử.
- Redirect đến danh mục phù hợp nếu danh mục đáp ứng intent khám phá chung.
- Trả 404/410 nếu không còn nội dung hữu ích và không có replacement phù hợp.

Không redirect tất cả sản phẩm đã ngừng bán về homepage hoặc một danh mục chung không liên quan.

### Biến thể sản phẩm

Kiểm tra URL biến thể, màu sắc, kích thước, SKU và tham số. Nếu biến thể chuyển sang URL khác, mapping cần giữ đúng biến thể; nếu không còn, xử lý theo chính sách sản phẩm và trải nghiệm.

### Category và filter

Khi đổi taxonomy, mapping category cũ đến category mới tương đương. Các filter URL cần được đánh giá riêng về indexability, canonical và mục tiêu tìm kiếm.

## 15. Xử lý bài viết, tài liệu và nội dung biên tập

Nội dung biên tập thường có nhiều URL gần chủ đề nhưng khác intent.

### Bài được chuyển nguyên vẹn

Redirect trực tiếp từ URL cũ đến URL mới, cập nhật internal links và giữ nội dung tương đương.

### Nhiều bài được hợp nhất

Chọn một trang mới bao phủ nội dung chính, hợp nhất thông tin quan trọng, rồi redirect từng URL cũ liên quan đến trang hợp nhất. Không hợp nhất các bài chỉ vì cùng chủ đề rộng.

### Bài lỗi thời nhưng còn giá trị lịch sử

Có thể giữ lại với nhãn lưu trữ, ngày cập nhật và giải thích bối cảnh. Nếu cần, thêm liên kết đến hướng dẫn hiện hành. Không nhất thiết phải redirect mọi nội dung cũ.

### Bài lỗi thời và không còn hữu ích

Nếu không có replacement phù hợp, trả 404/410. Có thể dùng trang lỗi hữu ích để giúp người dùng tiếp tục tìm kiếm.

### Tài liệu và file tải xuống

Kiểm tra PDF, hình ảnh, video, tài liệu hỗ trợ và URL attachment. Nếu file có phiên bản mới tương đương, redirect đến file mới hoặc trang mô tả phù hợp. Nếu file bị gỡ và không có replacement, trả trạng thái thích hợp; đừng redirect mọi file về homepage.

## 16. Cập nhật internal links và tham chiếu nội bộ

Redirect là mạng lưới dự phòng cho những tham chiếu cũ còn tồn tại. Website mới vẫn nên liên kết trực tiếp đến URL cuối cùng.

### Các vị trí cần cập nhật

- Navigation và footer.
- Breadcrumbs.
- Internal links trong nội dung.
- Related articles/products.
- CTA và banner.
- Product/category feeds.
- Structured data URLs.
- Canonical tags.
- Hreflang annotations.
- XML sitemaps.
- RSS feeds hoặc tài liệu nội bộ công khai.

### Vì sao cần cập nhật internal links?

Nếu internal link vẫn trỏ đến URL cũ, mỗi lần người dùng hoặc crawler đi theo link có thể phải qua redirect. Điều này làm cấu trúc website kém sạch và tăng độ phức tạp khi bảo trì.

### Internal links đến URL bị xóa

Xóa hoặc thay link đến URL trả 404/410. Nếu có nội dung liên quan phù hợp, cập nhật link đến tài nguyên đó. Không để menu, breadcrumb hoặc bài viết chủ động trỏ đến URL đã bị gỡ.

## 17. Canonical, sitemap và các tín hiệu khác

Redirect map phải đồng bộ với các tín hiệu URL khác trên site mới.

### Canonical

- Trang đích cần canonical hợp lệ.
- Trang mới độc lập thường dùng self-referencing canonical.
- Không để canonical của trang đích trỏ về URL cũ đã redirect.
- Không dùng canonical thay cho redirect khi URL đã được di chuyển vĩnh viễn.

### XML sitemap

- Chỉ đưa URL canonical cuối cùng, hợp lệ và dự kiến index vào sitemap.
- Không đưa URL redirect hoặc URL 404/410 vào sitemap chính.
- Cập nhật sitemap index và sitemap theo locale/template.
- Kiểm tra sitemap phản ánh URL thực tế sau deploy.

### Hreflang

Thay các URL cũ bằng URL locale mới và kiểm tra tham chiếu hai chiều. Không để hreflang trỏ đến redirect hoặc trang không tồn tại.

### Structured data

Kiểm tra `url`, `@id`, `mainEntityOfPage`, `sameAs`, product URLs và các tham chiếu đến tài nguyên đã đổi. Không để structured data tiếp tục khai báo URL cũ nếu entity đã chuyển.

### Internal search và feed

Kiểm tra search index, recommendation feed, product feed và các nguồn sinh URL tự động. Nếu không cập nhật nguồn gốc, URL cũ có thể tiếp tục được phát sinh sau migration.

## 18. Xây dựng quy trình kiểm tra mapping tự động

Trước khi deploy, redirect map cần qua kiểm tra cấu trúc và kiểm tra HTTP.

### Kiểm tra cấu trúc dữ liệu

- Không có old URL trùng lặp với destination khác.
- Mọi dòng `REDIRECT` có `new_url`.
- Mọi `new_url` là URL hợp lệ theo quy ước.
- Status code phù hợp với action.
- Không có self-redirect.
- Không có source/destination bị trống ngoài trường hợp được phép.
- Không có ký tự xuống dòng hoặc khoảng trắng ngoài ý muốn.
- Có reason và reviewer cho mapping quan trọng.

### Kiểm tra đích

- Destination trả 200 hoặc status được chấp nhận rõ ràng.
- Destination không redirect tiếp.
- Destination không noindex ngoài ý muốn.
- Destination không bị robots block ngoài ý muốn.
- Canonical trỏ đúng URL chuẩn.
- Nội dung thực sự tồn tại và phù hợp.

### Kiểm tra chain và loop

Mô phỏng toàn bộ rule set trên tập URL source. Với mỗi source, ghi hop count và final URL. Từ chối loop và chain ngoài chính sách one-hop.

### Kiểm tra URL không replacement

Xác minh các URL `404`/`410` thật sự trả status tương ứng, không bị rule fallback chuyển về homepage hoặc trang chung.

### Kiểm tra ngoài danh sách

Thử URL hợp lệ không nằm trong map để bảo đảm rule rộng không redirect nhầm. Test path gần giống, slug có dấu, query parameters, trailing slash và chữ hoa/thường.

## 19. Triển khai redirect theo lớp hạ tầng

Redirect có thể được xử lý ở CDN, web server, application router hoặc CMS. Chọn một nơi có thể quản lý, quan sát và rollback rõ ràng.

### CDN/edge

Ưu điểm là xử lý gần người dùng và trước application. Cần kiểm tra cache, rule precedence, giới hạn số lượng rule, logging và khả năng rollback.

### Web server

Phù hợp khi redirect được quản lý tập trung ở tầng HTTP server. Cần review thứ tự rule, regex, reload/restart và kiểm tra cấu hình trước khi áp dụng production.

### Application/router

Hữu ích khi mapping phụ thuộc dữ liệu CMS, product IDs hoặc logic nghiệp vụ. Cần bảo đảm redirect không bị tạo vòng lặp trong router và không gây truy vấn nặng cho mỗi request.

### CMS/plugin

Có thể thuận tiện với số lượng vừa phải, nhưng cần kiểm tra hiệu năng, xung đột plugin, giới hạn mapping và tính nhất quán giữa staging/production.

### Tránh nhiều lớp cùng xử lý một URL

Nếu CDN redirect protocol, web server redirect hostname và application redirect slug, một request có thể qua nhiều hop. Phối hợp các lớp để URL cũ đi thẳng đến final destination. Ghi rõ owner và thứ tự xử lý.

## 20. Ví dụ cấu hình minh họa

Ví dụ dưới đây chỉ mô tả ý tưởng. Cú pháp thực tế cần điều chỉnh theo nền tảng, phiên bản server và thứ tự rule hiện có.

### Bảng exact mapping

```text
/old-guide       -> 301 -> https://example.com/guides/new-guide/
/old-category    -> 301 -> https://example.com/shop/category/
/retired-item    -> 410
/unknown-path    -> 404
```

### Pseudocode

```text
for each request:
    normalized = normalize_source(request.url)

    if normalized in explicit_exceptions:
        return exception_response(normalized)

    if normalized in exact_redirect_map:
        return permanent_redirect(final_url(normalized))

    if normalized matches a validated_pattern:
        destination = build_final_destination(normalized)
        if destination_is_approved_and_live(destination):
            return permanent_redirect(destination)

    if normalized in known_gone_urls:
        return 410

    return 404
```

Pseudocode không phải cấu hình có thể copy trực tiếp. Trong hệ thống thật, không nên gọi một truy vấn kiểm tra destination từ xa cho mỗi request; hãy validate mapping trước và dùng bảng/rule đã được kiểm tra.

### Nguyên tắc triển khai

- Exact exceptions được xét trước pattern rộng.
- Mỗi source có một quyết định duy nhất.
- Destination là final URL.
- Không redirect URL không xác định về homepage.
- Có logging và rollback.
- Có test cả request GET và các method khác nếu website hỗ trợ endpoint ngoài nội dung.

## 21. Kiểm thử trên staging và trước production

Không nên chờ đến khi deploy mới phát hiện hàng nghìn URL bị redirect sai.

### Test unit cho mapping

Với mỗi dòng mapping:

- Source khớp đúng rule.
- Status code đúng.
- Location header đúng final URL.
- Destination không quay lại source.
- Hop count đạt yêu cầu.

### Test integration

- URL cũ trên staging hoặc môi trường mô phỏng trả đúng phản hồi.
- Destination render đúng nội dung.
- Query parameters được giữ/bỏ đúng chính sách.
- Redirect không ảnh hưởng URL mới hợp lệ.
- URL 404/410 trả đúng status và trang thông báo.
- Canonical, hreflang và internal links đúng.

### Test mẫu theo rủi ro

Không chỉ lấy mẫu ngẫu nhiên. Chọn:

- URL có traffic/backlinks cao.
- Mỗi template hoặc pattern.
- Mỗi loại action (301, 308, 404, 410, keep).
- URL có query string.
- URL đa ngôn ngữ.
- URL có dấu, encoding và trailing slash.
- URL từng có redirect cũ.
- URL đích bị thay đổi slug.

### Test negative cases

Kiểm tra URL không nên redirect: path gần giống, slug lạ, ID không tồn tại, query không hợp lệ và URL mới hợp lệ. Đây là cách phát hiện regex quá rộng.

## 22. Triển khai theo batch và ưu tiên

Với migration lớn, chia mapping thành các batch có thể kiểm soát.

### Gợi ý phân batch

1. Domain/protocol/hostname canonicalization.
2. URL có traffic, backlinks và conversion cao.
3. Nhóm template hoặc taxonomy chính.
4. Nội dung biên tập và tài nguyên hỗ trợ.
5. URL sản phẩm/category cũ.
6. URL không có replacement: 404/410.
7. URL ít traffic và ngoại lệ còn lại.

Thứ tự cần phù hợp với kiến trúc thực tế. Nếu hostname/protocol được xử lý ở CDN, cần phối hợp để không tạo hop bổ sung.

### Canary release

Triển khai một tập nhỏ đại diện trước khi áp dụng toàn bộ. Chọn URL ở nhiều pattern và mức ưu tiên, kiểm tra status, final destination, logs và phản hồi người dùng.

### Batch theo template

Nếu một template có mapping phức tạp, triển khai theo nhóm nhỏ để phát hiện lỗi pattern. Không nên chia batch ngẫu nhiên nếu một quy tắc toàn cục có thể ảnh hưởng toàn site.

### Freeze window

Đặt khoảng thời gian hạn chế thay đổi URL, content và redirect ngoài kế hoạch trong lúc migration để giảm xung đột. Ghi rõ quy trình emergency change.

## 23. Checklist go-live cho redirect

### Trước deploy

- [ ] Có inventory URL cũ và nguồn dữ liệu.
- [ ] Từng URL được phân loại action.
- [ ] URL quan trọng đã review replacement.
- [ ] URL không có replacement được đánh dấu 404/410 hoặc giữ lại.
- [ ] Redirect map có old URL, final URL, status và reason.
- [ ] Không có source trùng với destination mâu thuẫn.
- [ ] Exact exceptions và pattern rules có thứ tự rõ.
- [ ] Đã kiểm tra chain, loop và self-redirect.
- [ ] Destination tồn tại, trả status phù hợp và đáp ứng intent.
- [ ] Query, locale, case và trailing slash có chính sách.
- [ ] Internal links, canonical, sitemap và hreflang đã được chuẩn bị.
- [ ] Có backup config và rollback plan.
- [ ] Staging/negative tests đã đạt.

### Trong deploy

- [ ] Ghi release ID và timestamp.
- [ ] Triển khai theo batch/canary nếu phù hợp.
- [ ] Kiểm tra sample URL ngay sau khi áp dụng.
- [ ] Theo dõi 4xx/5xx, redirect volume và latency.
- [ ] Xác minh các URL mới hợp lệ không bị rule rộng bắt nhầm.
- [ ] Xác nhận 404/410 không bị redirect về homepage.

### Sau deploy

- [ ] Crawl lại tập URL cũ và URL mới.
- [ ] Xác minh one-hop đến final destination.
- [ ] Kiểm tra canonical, robots, sitemap và hreflang.
- [ ] Cập nhật internal links.
- [ ] Theo dõi server logs và Search Console.
- [ ] Kiểm tra soft 404 và not found spikes.
- [ ] Lưu mapping thực tế đã deploy và các exception.
- [ ] Có owner xử lý lỗi và ngày review.

## 24. Monitoring sau migration

Redirect không kết thúc ở thời điểm deploy. Cần theo dõi request thực tế và cách crawler xử lý URL cũ/mới.

### Server/CDN logs

Theo dõi:

- Số request đến URL cũ.
- Tỷ lệ redirect thành công.
- Status code và destination.
- Redirect latency.
- 404/410 tăng đột biến.
- 5xx hoặc timeout.
- Googlebot requests đến URL cũ và URL mới.
- Những URL cũ có traffic nhưng chưa được map.

### Search Console

Quan sát:

- Clicks/impressions của nhóm trang mới.
- Indexing status và các URL bị loại.
- Soft 404 hoặc redirect errors nếu được báo cáo.
- Sitemap processing.
- Biến động theo page/query/country/device.

Search Console có độ trễ và dữ liệu được tổng hợp; không dùng một báo cáo đơn lẻ làm bằng chứng duy nhất.

### Analytics và business metrics

- Organic landing sessions.
- Conversion, leads, transactions và revenue.
- Landing pages có tỷ lệ thoát khỏi hành trình cao.
- Chênh lệch giữa clicks và sessions.
- Referral/direct traffic đến URL cũ hoặc mới.

### 404/410 monitoring

Một số 404 là bình thường do URL gõ sai hoặc bot truy cập path ngẫu nhiên. Ưu tiên URL cũ đã có traffic/backlinks, URL được liên kết nội bộ và URL nằm trong sitemap. Không tạo redirect chỉ để làm dashboard 404 bằng 0.

### Giữ redirect trong thời gian phù hợp

Với URL đã di chuyển vĩnh viễn, duy trì redirect lâu dài khi có thể, đặc biệt nếu URL cũ còn được tham chiếu bên ngoài. Không xóa redirect theo một mốc ngắn tùy tiện; đánh giá traffic, backlinks, crawl và khả năng bảo trì trước khi thay đổi.

## 25. Đánh giá redirect có đang hoạt động đúng không

Một redirect thành công về mặt HTTP chưa chắc đúng về mặt nội dung.

### Các lớp kiểm tra

1. **Protocol:** response code có đúng không?
2. **Destination:** Location có phải URL cuối cùng không?
3. **Content:** trang đích có đáp ứng intent không?
4. **Indexability:** destination có thể crawl/index theo mục tiêu không?
5. **Internal references:** website có liên kết trực tiếp đến destination không?
6. **Business outcome:** traffic và conversion có được duy trì hợp lý không?

### Chỉ số vận hành

- Redirect success rate.
- One-hop compliance rate.
- Chain/loop count.
- Invalid destination count.
- 404/410 accuracy.
- 5xx rate.
- Median/p95 redirect latency.

### Chỉ số SEO/kinh doanh

- Clicks và impressions của nhóm URL đích.
- Organic sessions đến landing pages mới.
- Backlink referrals đến URL mới.
- Conversions/revenue của nhóm trang di chuyển.
- Số URL cũ quan trọng còn được gọi nhưng chưa map.

Không nên tối ưu một chỉ số duy nhất. Ví dụ giảm số 404 bằng redirect homepage có thể làm dashboard đẹp hơn nhưng chất lượng migration xấu đi.

## 26. Xử lý sự cố redirect sau go-live

Khi phát hiện lỗi, phân loại phạm vi và mức độ trước khi sửa.

### Redirect loop

- Xác định lớp tạo loop: CDN, server hay application.
- Tạm vô hiệu hóa rule gây loop nếu cần.
- Kiểm tra protocol, hostname, slash và rule precedence.
- Test lại cả source variants.
- Ghi incident và xác minh production.

### Redirect chain

- Resolve destination cuối.
- Cập nhật mapping để source cũ đi thẳng đến final URL.
- Cập nhật internal links để trỏ trực tiếp.
- Kiểm tra các redirect lịch sử.

### Redirect sai trang

- Xác định source và đích thực tế.
- Kiểm tra mapping, pattern và content match.
- Sửa exact exception hoặc rule.
- Nếu không có replacement, trả 404/410.
- Kiểm tra các URL khác bị ảnh hưởng bởi cùng pattern.

### 404 spike

- Phân biệt URL cũ đã dự kiến xóa với URL cũ cần redirect.
- Kiểm tra URL có traffic/backlinks hoặc internal links.
- Kiểm tra source URL bị thiếu trong inventory.
- Không redirect tất cả URL 404 về homepage.

### 5xx hoặc latency tăng

- Kiểm tra tải bảng redirect hoặc regex quá nặng.
- Kiểm tra cache, CDN và application logs.
- Rollback rule mới nếu ảnh hưởng diện rộng.
- Kiểm tra destination có đang hoạt động.

### Search performance giảm

- Kiểm tra redirect mapping và final destinations.
- Kiểm tra canonical, robots, sitemap và internal links.
- Phân đoạn theo template, country, device và query.
- Đối chiếu release, seasonality, demand và SERP changes.
- Chỉ rollback khi bằng chứng chỉ ra thay đổi gây lỗi hoặc có rủi ro cần xử lý.

## 27. Lập kế hoạch rollback

Redirect migration thường có tác động lớn, vì vậy phải có phương án khôi phục trước go-live.

### Nội dung rollback plan

- Phiên bản redirect map trước triển khai.
- Backup cấu hình CDN/server/application.
- Người có quyền rollback.
- Trigger và ngưỡng kích hoạt.
- Cách tắt batch hoặc revert rule.
- Thời gian dự kiến.
- Test sau rollback.
- Cách ghi lại các request và lỗi trong thời gian sự cố.

### Khi nào rollback?

- Redirect loop diện rộng.
- Nhiều URL quan trọng chuyển sai đích.
- URL mới hợp lệ bị bắt nhầm bởi rule rộng.
- 5xx hoặc latency tăng nghiêm trọng do cấu hình redirect.
- URL quan trọng bị trả 404/410 ngoài dự kiến.
- Mapping làm mất khả năng truy cập nội dung hoặc gây lỗi chức năng.

### Khi nào không cần rollback toàn bộ?

Nếu lỗi chỉ nằm ở một pattern hoặc một nhóm URL, có thể rollback batch/rule liên quan và giữ phần còn lại nếu được cô lập an toàn. Tránh revert toàn bộ khi một sửa đổi chính xác có thể khắc phục nhanh hơn, nhưng phải ưu tiên khôi phục khả năng truy cập.

### Sau rollback

- Xác nhận URL quan trọng hoạt động.
- Kiểm tra chain/loop và status.
- Đảm bảo cache không giữ rule cũ.
- Ghi incident, root cause và mapping cần sửa.
- Lập kế hoạch triển khai lại sau QA.

## 28. Ví dụ thực hành: mapping cho một migration ecommerce

### Bối cảnh giả định

Một cửa hàng trực tuyến chuyển từ domain `shop-old.example` sang `shop-new.example` và đổi một phần cấu trúc URL. Đội migration có inventory gồm các URL sau:

| URL cũ | Thông tin nội dung | Traffic/backlink | Trạng thái trên site mới |
|---|---|---|---|
| `https://shop-old.example/products/model-a` | Sản phẩm Model A | Cao | Model A có URL mới `/products/model-a/` |
| `https://shop-old.example/products/model-b-2020` | Model B đời 2020 | Trung bình | Có Model B 2024 được xác nhận là kế nhiệm |
| `https://shop-old.example/products/limited-gift` | Quà tặng giới hạn đã ngừng | Thấp | Không có replacement, không còn nội dung hỗ trợ |
| `https://shop-old.example/category/coffee` | Danh mục máy pha cà phê | Cao | Danh mục mới `/coffee-machines/` |
| `https://shop-old.example/blog/coffee-cleaning` | Hướng dẫn vệ sinh máy | Trung bình | Bài mới `/guides/cleaning-coffee-machine/` bao phủ cùng tác vụ |
| `https://shop-old.example/blog/old-event-2018` | Bài sự kiện năm 2018 | Thấp | Không có nội dung thay thế; có thể giữ archive nếu còn giá trị lịch sử |
| `https://shop-old.example/profile/retired-123` | Hồ sơ đã xóa theo yêu cầu | Không đáng kể | Không có trang công khai thay thế |
| `https://shop-old.example/category/coffee?sort=price` | Danh mục sắp xếp theo giá | Thấp | Trang danh mục mới hỗ trợ sort bằng query parameter |

Yêu cầu: mọi URL có replacement phải đi trực tiếp đến URL cuối cùng trên domain mới. URL không có replacement cần quyết định giữ archive, 404 hoặc 410. Không chuyển tất cả URL cũ về homepage.

### Nhiệm vụ

1. Chọn action và status code cho từng URL.
2. Xác định URL đích cuối cùng và lý do content match.
3. Quyết định xử lý query `sort=price`.
4. Phân biệt trường hợp giữ archive với trường hợp trả 410.
5. Thiết kế thứ tự exact mapping và pattern rule.
6. Nêu cách kiểm tra one-hop, loop và destination status.
7. Liệt kê internal links, canonical, sitemap và structured data cần cập nhật.
8. Xác định nhóm URL cần ưu tiên QA thủ công.
9. Viết tiêu chí go-live và rollback.

### Sản phẩm cần nộp

- Redirect map có old URL, new URL, action, status code và reason.
- Danh sách URL giữ 200, 404 hoặc 410.
- Bộ quy tắc pattern và ngoại lệ.
- Checklist QA one-hop/loop/destination.
- Kế hoạch monitoring và rollback.

### Gợi ý tự đối chiếu

- Model A: redirect 301 trực tiếp đến URL mới của Model A.
- Model B 2020: có thể redirect 301 đến Model B 2024 nếu quan hệ kế nhiệm và nhu cầu tương đương được xác nhận.
- Limited gift: 410 nếu chắc chắn đã gỡ vĩnh viễn và không có replacement; 404 cũng có thể phù hợp nếu hệ thống không phân biệt trạng thái gone.
- Category coffee: redirect 301 đến danh mục mới tương đương.
- Coffee cleaning: redirect 301 đến hướng dẫn mới bao phủ cùng tác vụ.
- Event 2018: giữ 200 nếu nội dung lịch sử còn hữu ích và có thể duy trì; nếu đã gỡ và không có replacement thì 404/410.
- Retired profile: 410 nếu tài nguyên đã bị gỡ có chủ đích; không chuyển sang homepage.
- Sort parameter: giữ hoặc chuyển tham số nếu URL mới hỗ trợ cùng chức năng; kiểm tra canonical và chính sách indexability của filter.

## 29. Ví dụ thực hành: xử lý URL cũ không có replacement

### Bối cảnh giả định

Một website nội dung di chuyển CMS và rà soát 50.000 URL cũ. Có 1.200 URL không tìm thấy trang tương đương trong CMS mới. Trong đó:

- 120 URL có backlinks từ website bên ngoài.
- 80 URL từng có organic clicks trong 12 tháng.
- 200 URL là nội dung sự kiện đã qua nhưng còn giá trị lịch sử.
- 300 URL là trang thử nghiệm hoặc campaign đã hết hạn.
- 500 URL là path sai, spam hoặc URL chưa từng tồn tại.

Đội migration cần quyết định giữ lại, redirect, 404 hoặc 410 theo bản chất từng nhóm. Dữ liệu backlink/traffic là tín hiệu ưu tiên review, không tự động chứng minh cần redirect.

### Nhiệm vụ

1. Xây quy tắc phân loại 1.200 URL.
2. Xác định nhóm cần review thủ công.
3. Quyết định khi nào giữ archive 200.
4. Phân biệt 404 và 410 cho campaign hết hạn, trang thử nghiệm và path sai.
5. Xác định cách xử lý URL có backlink nhưng không có replacement.
6. Kiểm tra internal links và sitemap còn tham chiếu URL bị gỡ.
7. Đề xuất cách monitoring 404/410 sau go-live.

### Sản phẩm cần nộp

- Taxonomy action cho từng nhóm URL.
- Quy tắc review URL có traffic/backlink.
- Danh sách giữ 200, redirect, 404 và 410.
- Kế hoạch cập nhật internal references.
- Báo cáo monitoring và exception log.

### Gợi ý tự đối chiếu

Nội dung sự kiện còn giá trị có thể giữ archive 200 nếu được trình bày rõ là nội dung lịch sử. Campaign hết hạn không có replacement có thể trả 410 nếu được gỡ vĩnh viễn; path sai/spam thường trả 404. URL có backlink hoặc traffic cần review kỹ, nhưng nếu không có trang tương đương thì không nên redirect sang trang không liên quan. Có thể giữ một tài nguyên lưu trữ hữu ích nếu phù hợp; nếu không, trả 404/410 và bảo đảm các internal links/sitemap không còn trỏ đến URL đó.

## 30. Quy trình thiết kế và triển khai redirect hàng loạt

1. Thu thập URL từ sitemap, crawler, Search Console, analytics, server logs, backlink data và CMS.
2. Chuẩn hóa định dạng và loại duplicate trong inventory.
3. Phân loại URL theo template, intent, locale, trạng thái và giá trị.
4. Xác định population URL quan trọng và các ngoại lệ.
5. Tìm replacement theo ID, nội dung, chức năng và intent.
6. Gán action: redirect, keep 200, 404, 410 hoặc review.
7. Chọn status code và final destination cho từng redirect.
8. Tạo exact mappings trước, sau đó mới tạo pattern rules đã xác minh.
9. Kiểm tra duplicate source, xung đột, self-redirect, chain và loop.
10. Kiểm tra destination status, canonical, robots, content và locale.
11. QA staging, negative cases và các URL ưu tiên.
12. Backup cấu hình và triển khai canary/batch.
13. Cập nhật internal links, sitemap, canonical, hreflang và structured data.
14. Crawl lại, kiểm tra logs và Search Console.
15. Theo dõi 404/410, redirect errors, traffic và business outcomes.
16. Sửa ngoại lệ, rollback khi cần và lưu mapping cuối cùng.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A[Thu thập URL cũ] --> B[Chuẩn hóa và deduplicate]
    B --> C[Phân loại và ưu tiên URL]
    C --> D{Có replacement phù hợp?}
    D -->|Có| E[Chọn final destination]
    D -->|Không| F{Còn giá trị để giữ?}
    F -->|Có| G[Giữ trang 200 hoặc archive]
    F -->|Không| H[Chọn 404 hoặc 410]
    E --> I[Tạo exact map và pattern rules]
    I --> J[Kiểm tra chain, loop, status và content]
    J --> K{QA đạt?}
    K -->|Không| L[Sửa mapping/rule]
    L --> J
    K -->|Có| M[Deploy canary/batch]
    G --> N[Cập nhật internal references]
    H --> N
    M --> N
    N --> O[Crawl và monitoring sau migration]
    O --> P{Có lỗi nghiêm trọng?}
    P -->|Có| Q[Rollback hoặc sửa exception]
    P -->|Không| R[Lưu mapping và đóng migration]
    Q --> O
```

## 31. Những sai lầm thường gặp

- **Redirect tất cả URL cũ về homepage:** đích không tương đương và có thể tạo soft 404. Chọn replacement theo intent hoặc trả 404/410.
- **Chọn đích chỉ dựa trên slug:** từ khóa giống nhau không bảo đảm nội dung tương đương. Review nội dung và chức năng.
- **Redirect sản phẩm hết hàng tạm thời:** làm mất trang còn hữu ích. Giữ trang nếu sản phẩm dự kiến quay lại.
- **Redirect sản phẩm đã ngừng đến category bất kỳ:** có thể sai intent. Chỉ dùng category nếu đáp ứng nhu cầu khám phá tương ứng.
- **Không phân biệt 404 và 410:** làm trạng thái tài nguyên thiếu rõ ràng. Chọn theo bản chất và khả năng quay lại.
- **Trả 200 cho trang không tìm thấy:** tạo soft 404. Trả đúng status.
- **Dùng 301 cho chuyển tạm thời:** tín hiệu không đúng với kế hoạch. Chọn 302/307 khi thực sự tạm thời.
- **Dùng meta refresh thay server redirect:** phụ thuộc tải trang và khó kiểm soát. Ưu tiên HTTP redirect.
- **Để redirect chain:** tăng hop và độ trễ. Map thẳng đến final URL.
- **Tạo redirect loop:** người dùng không đến được trang. Mô phỏng graph và test variants.
- **Regex quá rộng:** bắt nhầm URL mới hoặc URL không liên quan. Test positive/negative cases.
- **Không xử lý redirect lịch sử:** URL cũ đi qua chain đã tồn tại. Resolve tất cả source về đích cuối.
- **Đích tiếp tục redirect:** mapping không one-hop. Chỉ dùng final destination trả 200.
- **Bỏ query parameters không phân loại:** mất biến thể hoặc chức năng. Xây policy theo nhóm tham số.
- **Không xử lý locale:** chuyển người dùng sang ngôn ngữ không phù hợp. Mapping theo locale và kiểm tra hreflang.
- **Không cập nhật internal links:** website tự tạo request redirect. Trỏ trực tiếp đến URL mới.
- **Sitemap chứa URL redirect/404:** tín hiệu sitemap không sạch. Chỉ đưa URL canonical cuối cùng dự kiến index.
- **Canonical trỏ về URL cũ:** mâu thuẫn với migration. Cập nhật canonical trên destination.
- **Chỉ QA vài URL dễ:** bỏ sót pattern và exception. Lấy mẫu theo risk/template/action.
- **Không test URL ngoài map:** regex có thể bắt nhầm. Test negative cases.
- **Deploy toàn bộ mà không canary:** khó khoanh vùng sự cố. Dùng batch theo risk.
- **Xóa redirect quá sớm:** backlink và bookmark vẫn có thể trỏ URL cũ. Duy trì khi có giá trị và khả năng.
- **Dùng số 404 bằng 0 làm KPI:** khuyến khích redirect sai. Đo độ chính xác và trải nghiệm thay vì triệt tiêu 404.
- **Không có rollback plan:** sự cố kéo dài. Chuẩn bị backup, owner và trigger.

## 32. Checklist nghiệm thu redirect map

### Mapping và quyết định

- [ ] Có inventory URL từ nhiều nguồn.
- [ ] URL được chuẩn hóa và deduplicate.
- [ ] Mỗi URL có action rõ ràng.
- [ ] Replacement được đánh giá theo intent/content/function.
- [ ] URL không có replacement được giữ, trả 404 hoặc 410 đúng bản chất.
- [ ] URL quan trọng có review thủ công.
- [ ] Mapping có reason, priority và reviewer.
- [ ] Không có source trùng với nhiều destination xung đột.

### One-hop và kỹ thuật

- [ ] Mỗi redirect trỏ trực tiếp đến final URL.
- [ ] Không có chain ngoài chính sách.
- [ ] Không có loop hoặc self-redirect.
- [ ] Destination trả status mong đợi.
- [ ] Không có destination bị noindex/robots block ngoài ý muốn.
- [ ] Query parameters được xử lý theo policy.
- [ ] Locale, hostname, protocol và trailing slash nhất quán.
- [ ] Regex/pattern có positive và negative tests.
- [ ] URL không map không bị redirect về homepage.

### Đồng bộ website

- [ ] Internal links trỏ trực tiếp đến URL mới.
- [ ] Canonical trỏ đúng URL cuối.
- [ ] Sitemap chỉ chứa URL hợp lệ.
- [ ] Hreflang trỏ đến URL locale hợp lệ.
- [ ] Structured data và feeds đã cập nhật.
- [ ] Search/navigation/recommendation không sinh URL cũ.

### Go-live và monitoring

- [ ] Có backup config và redirect map version.
- [ ] Có canary/batch và owner.
- [ ] QA staging và production sample đạt.
- [ ] Có log và alert cho 4xx/5xx/loop/latency.
- [ ] Theo dõi Search Console và analytics.
- [ ] Có quy trình xử lý URL quan trọng bị 404.
- [ ] Có rollback trigger và validation.
- [ ] Lưu mapping cuối và exception log.

## 33. Tự kiểm tra kiến thức

1. Redirect giải quyết vấn đề gì khi URL thay đổi?
2. Vì sao không nên redirect tất cả URL không còn tồn tại về homepage?
3. Tiêu chí nào xác định một trang là replacement phù hợp?
4. Khi nào dùng 301/308 và khi nào dùng 302/307?
5. Khi nào nên trả 404 và khi nào nên trả 410?
6. Soft 404 là gì?
7. Redirect chain và redirect loop khác nhau thế nào?
8. Vì sao cần map URL cũ thẳng đến final destination?
9. Những thành phần nào của URL cần chuẩn hóa?
10. Query parameters nào nên giữ hoặc bỏ?
11. Vì sao server không xử lý fragment như query parameter?
12. Redirect map cần những trường nào?
13. Khi nào có thể dùng pattern/regex và khi nào cần exact mapping?
14. Vì sao cần test URL không nằm trong redirect map?
15. Cách xử lý sản phẩm hết hàng tạm thời khác sản phẩm ngừng bán thế nào?
16. Vì sao cần cập nhật internal links, canonical, sitemap và hreflang?
17. Làm thế nào xử lý URL đa ngôn ngữ không có replacement?
18. Cần kiểm tra gì trước khi deploy hàng loạt?
19. Những chỉ số nào cần theo dõi sau migration?
20. Khi nào nên rollback toàn bộ hoặc chỉ rollback một batch?

Người học đạt yêu cầu khi có thể phân loại URL cũ, chọn replacement có căn cứ, tạo mapping one-hop, xử lý đúng URL không có replacement, phát hiện chain/loop và lập kế hoạch QA/monitoring/rollback.

## 34. Nguyên tắc áp dụng vào website migration

Hãy thu thập URL cũ từ sitemap, crawler, Search Console, analytics, logs, backlink data và CMS. Chuẩn hóa inventory, deduplicate và phân loại từng URL theo trạng thái, intent, template, locale và giá trị. Chỉ redirect khi có trang đích thực sự tương đương hoặc hợp nhất nội dung có căn cứ. Mỗi source phải đi thẳng đến URL cuối cùng; destination cần tồn tại, trả status phù hợp và đáp ứng nhu cầu của người dùng.

Với URL không có replacement, quyết định giữ trang 200 nếu còn giá trị, hoặc trả 404/410 nếu tài nguyên đã không còn. 410 có thể diễn đạt việc gỡ bỏ có chủ đích; 404 phù hợp cho tài nguyên không tìm thấy. Không chuyển URL không liên quan về homepage và không tạo redirect chỉ để làm giảm số lượng 404.

Ưu tiên exact mapping cho URL quan trọng, dùng pattern chỉ khi quy tắc đồng nhất và đã được test. Kiểm tra duplicate source, xung đột, self-redirect, chain, loop, query parameters, locale và đích cuối. Đồng bộ internal links, canonical, sitemap, hreflang, structured data và feed. Triển khai có backup, canary/batch, log và rollback plan; sau go-live theo dõi status, destination, crawl, Search Console, analytics và business outcomes.

Một redirect map tốt không phải bản danh sách càng ít 404 càng tốt. Nó là quyết định có căn cứ cho từng URL: chuyển đến đúng replacement, giữ lại nội dung còn giá trị hoặc kết thúc URL đúng trạng thái khi không còn tài nguyên phù hợp. Chất lượng migration được đánh giá bằng khả năng truy cập, tính nhất quán kỹ thuật, mức độ đáp ứng intent và khả năng kiểm soát sau triển khai.

## 35. Tài liệu tham khảo

- Google Search Central, [Redirects and Google Search](https://developers.google.com/search/docs/crawling-indexing/redirects): lựa chọn và triển khai redirect, xử lý thay đổi URL.
- Google Search Central, [Site moves with URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes): lập kế hoạch di chuyển website có thay đổi URL và theo dõi sau migration.
- Google Search Central, [Site moves with no URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-no-url-changes): các bước khi di chuyển hạ tầng nhưng giữ nguyên URL.
- Google Search Central, [How to specify a canonical URL](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): quản lý canonical và URL trùng lặp.
- Google Search Central, [Build and submit a sitemap](https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap): tạo và gửi sitemap với URL chuẩn.
- Google Search Central, [HTTP status codes, and network and DNS errors](https://developers.google.com/search/docs/crawling-indexing/http-network-errors): cách Google xử lý các status code HTTP phổ biến.
- Google Search Central, [Debugging drops in Google Search traffic](https://developers.google.com/search/docs/monitor-debug/debugging-search-traffic-drops): điều tra biến động Search traffic sau khi triển khai.
- Google Search Console Help, [Change of Address tool](https://support.google.com/webmasters/answer/9370220): thông báo chuyển domain trong trường hợp phù hợp.
