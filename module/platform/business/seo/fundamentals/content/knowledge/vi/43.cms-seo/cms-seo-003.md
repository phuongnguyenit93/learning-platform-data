# Kiểm soát taxonomy, tag, archive và nội dung tự sinh

Hệ quản trị nội dung (CMS) thường tự tạo nhiều loại trang từ dữ liệu: category archive, tag archive, author archive, date archive, trang phân trang, trang tìm kiếm nội bộ, URL lọc sản phẩm, trang đính kèm media và các landing page sinh từ template. Những trang này giúp người dùng duyệt nội dung nhanh hơn, nhưng nếu không có quy tắc quản trị, chúng có thể tạo hàng nghìn URL trùng lặp, archive rỗng, trang mỏng hoặc các biến thể gần giống nhau.

Vấn đề SEO không nằm ở việc CMS tự sinh trang. Một category archive có danh sách nội dung hữu ích, mô tả rõ chủ đề và giúp người dùng khám phá tài nguyên có thể là trang đích tốt. Ngược lại, một tag archive chỉ chứa một bài viết, một trang lọc không có sản phẩm, hoặc hàng trăm landing page chỉ thay tên thành phố có thể không đem lại giá trị riêng. Điều cần kiểm soát là mục đích, chất lượng, khả năng khám phá, tính duy nhất và trạng thái crawl/index của từng loại trang.

Bài học này hướng dẫn thiết kế taxonomy, phân biệt category với tag và custom taxonomy, đánh giá archive, quản lý tag, xử lý pagination và faceted navigation, kiểm soát các trang tự sinh từ CMS, lựa chọn index/noindex/canonical/robots/redirect, kiểm tra internal links và sitemap, thiết lập quy trình quản trị nội dung và đo lường rủi ro.

Sau bài học này, người học có thể:

- Thiết kế taxonomy theo chủ đề, thực thể, nhu cầu duyệt và cấu trúc nội dung.
- Phân biệt category, tag, custom taxonomy và archive.
- Quyết định archive nào có giá trị độc lập để xuất hiện trong Search.
- Xây dựng quy tắc tạo, đặt tên, hợp nhất và ngừng sử dụng tag.
- Phân biệt archive hữu ích với trang mỏng, trùng lặp hoặc rỗng.
- Kiểm soát author archive, date archive, attachment page và internal search page.
- Quản lý URL filter, sort, pagination và các biến thể tham số.
- Hiểu tác động của robots.txt, noindex, canonical, redirect và HTTP status.
- Ngăn URL space phình to và lãng phí crawl.
- Tránh doorway abuse và scaled content abuse từ nội dung tự sinh.
- Thiết kế internal links, breadcrumb, sitemap và URL nhất quán.
- Thiết lập quy trình kiểm tra CMS trước khi xuất bản taxonomy mới.
- Dùng crawl, Search Console và dữ liệu hành vi để đánh giá archive.

## 1. Taxonomy trong CMS là gì?

Taxonomy là hệ thống phân loại nội dung theo các nhóm có ý nghĩa. Trong CMS, taxonomy giúp tổ chức bài viết, sản phẩm, tài liệu, địa điểm hoặc nội dung khác để người dùng tìm và duyệt thông tin.

Ví dụ với website thương mại:

- Category: Điện thoại, Laptop, Phụ kiện.
- Subcategory: Laptop gaming, Laptop văn phòng.
- Tag: OLED, USB-C, chống nước, pin dung lượng cao.
- Brand taxonomy: Apple, Lenovo, Samsung.
- Attribute taxonomy: Màu sắc, kích thước, chất liệu.

Ví dụ với website nội dung:

- Category: SEO, Marketing, Thương mại điện tử.
- Subcategory: Technical SEO, Content SEO.
- Tag: Google Search Console, schema markup, internal linking.
- Author taxonomy hoặc trường tác giả: người viết và chuyên gia.
- Series taxonomy: chuỗi bài học hoặc hướng dẫn theo chủ đề.

Taxonomy không chỉ là danh sách từ khóa. Nó là mô hình dữ liệu và điều hướng giúp website thể hiện mối quan hệ giữa các nội dung.

### Taxonomy và archive

Taxonomy là hệ thống phân loại. Archive là trang hiển thị các nội dung thuộc một term hoặc một nhóm điều kiện.

Ví dụ:

- Term category: SEO kỹ thuật.
- Archive: trang liệt kê các bài viết được gán category SEO kỹ thuật.
- Term tag: Google Search Console.
- Tag archive: trang liệt kê các bài viết gắn tag Google Search Console.

Một term có thể tồn tại trong dữ liệu CMS nhưng chưa chắc cần có archive công khai hoặc URL được index.

### Vì sao taxonomy ảnh hưởng SEO?

- Tạo cấu trúc duyệt nội dung và internal links.
- Giúp crawler tìm thấy nội dung sâu.
- Tạo các trang tổng hợp có thể đáp ứng nhu cầu tìm kiếm.
- Có thể tạo duplicate hoặc near-duplicate archives.
- Có thể sinh nhiều URL khi taxonomy kết hợp với filter, sort và pagination.
- Ảnh hưởng đến breadcrumb, sitemap, canonical và index coverage.

## 2. Phân biệt category, tag và custom taxonomy

Các CMS thường có sẵn category và tag, nhưng cách sử dụng khác nhau.

| Loại | Vai trò thường gặp | Ví dụ |
|---|---|---|
| Category | Phân cấp chủ đề chính, thường có quan hệ cha-con | SEO → Technical SEO |
| Tag | Nhóm nội dung theo đặc điểm hoặc chủ đề giao cắt, thường không phân cấp | Google Search Console |
| Custom taxonomy | Nhóm dữ liệu riêng theo mô hình nghiệp vụ | Brand, Author, Course level, Location |
| Attribute | Thuộc tính dùng lọc hoặc mô tả đối tượng | Màu, size, giá |

### Category

Category nên mô tả các nhóm chủ đề chính mà người dùng có thể dự đoán trước. Cấu trúc cha-con cần phản ánh quan hệ thật giữa các chủ đề, không chỉ tạo thêm cấp URL.

Ví dụ:

~~~text
SEO
├── SEO kỹ thuật
├── SEO nội dung
└── SEO địa phương
~~~

### Tag

Tag phù hợp để kết nối nội dung ở nhiều category khác nhau theo một chủ đề hoặc thuộc tính xuyên suốt.

Ví dụ tag Google Search Console có thể gắn với bài về indexing, sitemap, performance và migration.

Tag không nên được tạo chỉ vì một từ khóa xuất hiện trong bài. Nếu mỗi bài có một tag riêng, archive sẽ không tạo được hệ thống phân loại có ích.

### Custom taxonomy

Khi dữ liệu có một loại quan hệ ổn định và cần lọc/duyệt riêng, hãy cân nhắc custom taxonomy thay vì nhồi mọi thứ vào category hoặc tag.

Ví dụ website khóa học có thể dùng:

- Chủ đề khóa học.
- Cấp độ: cơ bản, trung cấp, nâng cao.
- Giảng viên.
- Kỹ năng.

Nếu một trường chỉ là dữ liệu mô tả và không cần trang duyệt riêng, có thể dùng custom field thay vì taxonomy công khai.

## 3. Thiết kế taxonomy theo người dùng và nội dung

Taxonomy tốt bắt đầu từ cách người dùng hiểu nội dung và cách doanh nghiệp quản lý nội dung, không bắt đầu từ việc liệt kê càng nhiều từ khóa càng tốt.

### Bước 1 — Xác định loại nội dung

Liệt kê content types:

- Bài viết.
- Trang dịch vụ.
- Sản phẩm.
- Danh mục sản phẩm.
- Case study.
- Tài liệu tải về.
- Khóa học.
- Địa điểm hoặc chi nhánh.

Mỗi loại nội dung có nhu cầu phân loại khác nhau.

### Bước 2 — Xác định nhóm chủ đề chính

Tạo các category phản ánh nhóm nhu cầu lớn, đủ rõ để người dùng chọn. Tránh category quá rộng đến mức không có ý nghĩa hoặc quá hẹp đến mức chỉ chứa một nội dung không có mục đích riêng.

### Bước 3 — Xác định quan hệ cha-con

Chỉ tạo cấp con khi có quan hệ phân cấp thực chất và người dùng có lợi khi duyệt theo cấp đó. Không tạo cấp chỉ để thêm từ khóa vào URL.

### Bước 4 — Xác định thuộc tính giao cắt

Các đặc điểm xuất hiện ở nhiều category có thể là tag hoặc custom taxonomy. Ví dụ: nội dung về Google Analytics có thể xuất hiện trong category SEO, Analytics và Marketing.

### Bước 5 — Kiểm tra khả năng mở rộng

Taxonomy phải hoạt động khi số nội dung tăng. Trước khi tạo term mới, kiểm tra xem đã có term tương đương, đồng nghĩa hoặc gần nghĩa chưa.

### Bước 6 — Xác định archive có cần công khai không

Một taxonomy có thể dùng nội bộ cho CMS, filter hoặc báo cáo mà không cần archive indexable. Tách quyết định phân loại dữ liệu khỏi quyết định tạo trang tìm kiếm.

## 4. Xây dựng từ điển taxonomy

Từ điển taxonomy (taxonomy dictionary) là danh sách term được quản trị thống nhất.

### Các trường nên lưu

| Trường | Ý nghĩa |
|---|---|
| Term ID | ID ổn định trong CMS |
| Display name | Tên hiển thị |
| Slug | Thành phần URL |
| Taxonomy type | Category, tag hoặc custom taxonomy |
| Parent ID | Term cha nếu có |
| Definition | Định nghĩa và phạm vi sử dụng |
| Inclusion rule | Khi nào được gán term |
| Exclusion rule | Khi nào không được gán |
| Archive policy | Index, noindex, canonical, redirect hoặc không tạo archive |
| Owner | Người chịu trách nhiệm |
| Status | Active, merged, deprecated |

### Quy tắc đặt tên

- Dùng một cách gọi thống nhất.
- Chọn dạng số ít hoặc số nhiều theo quy ước của taxonomy.
- Không tạo đồng thời các term chỉ khác viết hoa/thường.
- Xử lý nhất quán dấu tiếng Việt và cách viết không dấu trong slug.
- Hạn chế viết tắt nếu người dùng không hiểu.
- Không dùng tag làm nơi chứa campaign, trạng thái workflow hoặc ghi chú tạm.

### Quy tắc slug

- Dùng từ ngắn, mô tả đúng nội dung.
- Dùng dấu gạch nối để phân tách từ.
- Giữ quy tắc chữ hoa/thường nhất quán.
- Không đưa ID ngẫu nhiên hoặc session ID vào URL công khai.
- Không đổi slug liên tục khi chỉ sửa cách diễn đạt tên hiển thị.
- Khi buộc phải đổi slug, lập kế hoạch redirect từ URL cũ đến URL tương đương.

Google khuyến nghị URL dễ đọc, dùng từ mô tả và tránh tham số không cần thiết. URL là một phần của kiến trúc thông tin, vì vậy slug cần ổn định và nhất quán.

## 5. Khi nào category archive có giá trị SEO?

Category archive có thể là landing page hữu ích nếu nó giúp người dùng hiểu một chủ đề và chọn nội dung phù hợp.

### Dấu hiệu archive có giá trị

- Chủ đề category có nhu cầu tìm kiếm hoặc nhu cầu duyệt rõ.
- Danh sách bài/sản phẩm liên quan chặt chẽ.
- Trang có mô tả hoặc hướng dẫn giúp người dùng hiểu phạm vi category.
- Có khả năng điều hướng đến nội dung quan trọng.
- Nội dung được cập nhật và có người chịu trách nhiệm.
- Trang khác biệt thực chất với category cha, tag hoặc trang dịch vụ.

### Archive category nên có gì?

- Tên category rõ ràng.
- Giới thiệu ngắn về phạm vi.
- Nội dung hoặc sản phẩm nổi bật.
- Bộ lọc có ích nếu cần.
- Liên kết đến subcategory hoặc nội dung liên quan.
- Pagination hoạt động.
- Breadcrumb phản ánh cấu trúc.
- Title và meta description mô tả đúng trang.

Không cần viết một đoạn văn dài cho mọi category. Mô tả phải giúp người dùng chọn nội dung, không phải thêm văn bản chỉ để chứa từ khóa.

### Không có ngưỡng số bài chung

Không có quy tắc rằng category phải có tối thiểu một số bài cố định mới được index. Một category có ít nội dung nhưng có mục đích rõ và thông tin hữu ích vẫn có thể đáng giữ. Ngược lại, archive có hàng trăm bài nhưng danh sách lặp, chủ đề mơ hồ hoặc không giúp người dùng có thể không tạo giá trị riêng.

## 6. Khi nào tag archive nên được index?

Tag archive thường là nơi phát sinh nhiều URL mỏng hoặc trùng lặp vì người biên tập có thể tạo tag tự do.

### Tag archive có thể index khi

- Tag đại diện cho một chủ đề có ý nghĩa độc lập.
- Người dùng có lý do để duyệt toàn bộ nội dung theo tag.
- Các nội dung được nhóm thực sự liên quan.
- Archive có thể giúp người dùng tìm được tài nguyên họ cần.
- Trang không chỉ lặp lại category hoặc một archive khác.
- Có quy trình duy trì term và nội dung.

### Tag archive không cần index khi

- Tag chỉ xuất hiện một lần và không có mục đích duyệt riêng.
- Tag quá chung như “hay”, “mới”, “khác”.
- Tag gần như đồng nghĩa với category hiện có.
- Tag là tên chiến dịch tạm thời.
- Archive chỉ liệt kê một nội dung và không có thông tin bổ sung.
- Người dùng không có nhu cầu thực tế với trang archive đó.

### Không tự động noindex mọi tag

Không nên áp dụng một quy tắc tuyệt đối rằng tất cả tag archive đều phải noindex. Hãy đánh giá theo vai trò của taxonomy, nhu cầu người dùng, mức độ trùng lặp và khả năng duy trì. Một website chuyên ngành có thể dùng tag archive như trang tổng hợp chủ đề rất hữu ích; một blog khác có thể không cần index bất kỳ tag archive nào.

### Không tạo tag chỉ để nhắm keyword

Tag là công cụ phân loại, không phải cách nhân bản landing page cho từng biến thể từ khóa. Nếu nhiều tag khác nhau chỉ dẫn đến cùng một nhóm bài, hãy hợp nhất hoặc chọn một term chuẩn.

## 7. Quản trị tag để tránh phân mảnh nội dung

Tag tự do dễ tạo ra nhiều biến thể:

- SEO, seo, Search Engine Optimization.
- Google Search Console, GSC.
- WordPress, Wordpress.
- Core Web Vitals, Core Web Vitals update.
- Content marketing, content-marketing.

Nếu các term có cùng ý nghĩa, chúng có thể chia nhỏ một nhóm nội dung thành nhiều archive gần giống nhau.

### Quy trình tạo tag mới

1. Tìm trong từ điển taxonomy xem term đã tồn tại chưa.
2. Kiểm tra từ đồng nghĩa, viết tắt và cách viết khác.
3. Xác định tag có được dùng cho nhiều nội dung hoặc có nhu cầu duyệt riêng không.
4. Viết định nghĩa và quy tắc gán tag.
5. Chọn display name và slug chuẩn.
6. Xác định archive policy trước khi public.
7. Chỉ cho phép biên tập viên tạo tag mới nếu vai trò của họ được cấp quyền.

### Quy tắc gán tag

- Chỉ gán tag phản ánh nội dung thực sự có trong trang.
- Không gán hàng loạt tag chỉ vì từ khóa xuất hiện một lần.
- Hạn chế tag trùng nghĩa.
- Không dùng tag làm trường trạng thái như draft, featured, sponsored hoặc internal review.
- Không gán tag để tạo liên kết nhân tạo giữa các nội dung không liên quan.

### Hợp nhất tag

Khi phát hiện tag trùng:

1. Chọn term chuẩn.
2. Chuyển nội dung từ tag cũ sang tag chuẩn.
3. Cập nhật internal links và bộ lọc trong CMS.
4. Quyết định URL archive cũ sẽ redirect đến archive chuẩn, canonical về trang tương đương hoặc trả 404/410 nếu không còn thay thế phù hợp.
5. Cập nhật sitemap và kiểm tra liên kết hỏng.
6. Ghi lại lịch sử term đã hợp nhất.

Không xóa tag trước khi kiểm tra URL archive, backlink và các nơi đang dùng term đó.

## 8. Quản lý category archive rỗng hoặc ít nội dung

Archive rỗng có thể xuất hiện khi term được tạo trước khi nội dung được publish, nội dung bị xóa hoặc trạng thái publish thay đổi.

### Trạng thái archive

Nên phân biệt:

- Planned: term đã được tạo nhưng chưa public.
- Active: có nội dung và có thể duyệt.
- Temporarily empty: tạm thời không có nội dung do quy trình xuất bản hoặc tồn kho.
- Deprecated: term không còn được sử dụng.
- Merged: đã hợp nhất vào term khác.

### Khi archive chưa có nội dung

Không đưa term chưa sẵn sàng vào navigation hoặc sitemap. Nếu URL chưa public, có thể giữ ở trạng thái draft hoặc yêu cầu xác thực.

Nếu URL đã được public:

- Nếu dự kiến sớm có nội dung và trang vẫn hữu ích, có thể giữ nhưng không đưa vào sitemap cho đến khi đủ điều kiện.
- Nếu không có nội dung và không có mục đích độc lập, cân nhắc noindex trong khi xử lý hoặc trả 404/410 nếu term đã bị ngừng.
- Nếu term đã được thay thế bởi một archive tương đương, dùng redirect phù hợp.

Không redirect mọi archive rỗng về trang chủ hoặc category cha nếu nội dung không tương đương.

### Không dựa vào số lượng bài đơn lẻ

Một archive ít bài có thể hữu ích nếu nội dung chất lượng và chủ đề hẹp. Một archive nhiều bài vẫn có thể rỗng về giá trị nếu danh sách không liên quan hoặc chỉ là bản lặp của category khác.

## 9. Author archive và date archive

CMS thường tự tạo trang tác giả và trang theo tháng/năm.

### Author archive

Author archive có thể hữu ích khi người dùng cần tìm bài của một tác giả hoặc chuyên gia cụ thể.

Nên cân nhắc index khi:

- Tác giả có hồ sơ rõ ràng.
- Có thông tin chuyên môn hoặc vai trò biên tập.
- Danh sách bài thể hiện lĩnh vực đóng góp.
- Trang giúp người đọc đánh giá nguồn và khám phá nội dung khác.
- Tác giả có nội dung độc lập, không chỉ là trường metadata lặp.

Có thể không cần archive indexable khi:

- Tác giả là tài khoản hệ thống hoặc admin.
- Tất cả bài chỉ được gán cho một tài khoản chung.
- Archive gần như trùng với trang blog.
- Trang không có hồ sơ hoặc giá trị duyệt riêng.

Nếu website chỉ có một tác giả và trang author archive lặp lại blog archive, có thể hợp nhất hoặc redirect về trang tác giả/blog phù hợp. Đừng tạo trang tác giả giả chỉ để có thêm landing page.

### Date archive

Archive theo tháng hoặc năm thường hữu ích cho website tin tức, tạp chí hoặc kho tư liệu có nhu cầu duyệt theo thời gian. Với blog doanh nghiệp thông thường, date archive có thể lặp lại danh sách bài theo category và không có nhu cầu tìm kiếm riêng.

Quyết định theo mục đích:

- Nếu người dùng thường tìm nội dung theo thời gian, giữ điều hướng và cân nhắc index.
- Nếu chỉ là archive kỹ thuật do CMS tạo, không cần public hoặc index nếu không có giá trị.
- Không tạo vô hạn archive tương lai hoặc archive rỗng.

## 10. Attachment page và trang media tự sinh

Một số CMS tạo trang riêng cho mỗi ảnh, video hoặc tệp đính kèm. Trang này có thể chỉ hiển thị một hình ảnh và tên tệp, trong khi nội dung chính đã xuất hiện ở bài viết hoặc sản phẩm.

### Phân biệt media asset và attachment page

- Media asset: file ảnh/video/PDF có thể có giá trị riêng và được tìm kiếm.
- Attachment page: trang HTML do CMS tạo để bao quanh một file.

Không nên chặn hoặc xóa media asset chỉ vì attachment page mỏng. Hai loại URL có mục đích khác nhau.

### Khi attachment page không có giá trị

- Không cần public attachment page.
- Có thể redirect về nội dung cha phù hợp nếu đó là trải nghiệm mong muốn.
- Có thể trả 404/410 nếu trang đã bị xóa và không có thay thế.
- Có thể noindex nếu trang cần tồn tại cho người dùng nhưng không cần xuất hiện trong Search.

### Khi media page có giá trị

Nếu trang ảnh/video có mô tả, thông tin nguồn, tác giả, nội dung giải thích hoặc chức năng riêng, đánh giá nó như một loại nội dung độc lập. Đừng áp dụng noindex hàng loạt chỉ vì URL có phần mở rộng ảnh hoặc media.

## 11. Internal search pages và kết quả tìm kiếm trong CMS

Trang kết quả tìm kiếm nội bộ thường tạo URL từ truy vấn của người dùng, ví dụ:

- /search?q=seo
- /search?q=seo&page=2
- /?s=seo

Các trang này thường không cần xuất hiện trong Google Search vì:

- Truy vấn có thể tạo vô số URL.
- Kết quả thay đổi theo thời gian hoặc người dùng.
- Nội dung có thể trùng với category/tag.
- Trang thường chỉ là danh sách kết quả, không có nội dung tổng hợp riêng.

### Cách kiểm soát

- Không tạo internal links crawlable đến mọi truy vấn tìm kiếm của người dùng.
- Không đưa URL tìm kiếm nội bộ vào sitemap.
- Dùng chính sách noindex hoặc robots phù hợp với mục tiêu crawl/index.
- Không cho truy vấn tùy ý tạo archive indexable.
- Giữ chức năng tìm kiếm cho người dùng hoạt động bình thường.

### Cần phân biệt search page với landing page biên tập

Một trang chủ đề do biên tập viên tạo có thể có nội dung hướng dẫn, lựa chọn nổi bật và mục đích rõ. Trang đó không giống một URL kết quả tìm kiếm tự động chỉ liệt kê các kết quả theo query.

## 12. Pagination trong category, tag và archive

Archive dài thường được chia thành nhiều trang:

- Trang đầu: /category/seo/
- Trang 2: /category/seo/page/2/
- Trang 3: /category/seo/page/3/

### Mỗi trang cần URL riêng

Các trang phân trang hiển thị các tập nội dung khác nhau cần URL riêng, ổn định và có thể truy cập. Không dùng URL fragment để thay đổi tập nội dung mà Google cần crawl.

### Canonical cho pagination

Nếu mỗi trang chứa các mục khác nhau, không canonical tất cả page 2, page 3 về page 1 chỉ vì chúng thuộc cùng archive. Hãy để URL mỗi trang thể hiện đúng nội dung của nó và dùng canonical phù hợp.

### Internal links

- Dùng thẻ anchor có href đến trang tiếp theo/trước đó.
- Có thể dùng nút “Xem thêm” cho người dùng nhưng cần có URL crawlable hoặc cơ chế tải nội dung có thể truy cập.
- Không chỉ dựa vào sự kiện JavaScript không tạo URL.
- Bảo đảm crawler có thể tìm được nội dung ở các trang sâu.

### Pagination không phải archive riêng

Trang 2 và trang 3 là các phần của cùng một chuỗi duyệt. Không tạo title/description giống hệt nhau mà không có ngữ cảnh. Nếu cần index các trang phân trang, title có thể phân biệt bằng số trang hoặc nội dung phù hợp.

### Trang phân trang không tồn tại

Nếu page number vượt phạm vi dữ liệu, trả 404 đúng cách. Không trả 200 với danh sách rỗng hoặc redirect đến trang đầu một cách máy móc.

## 13. Faceted navigation: filter, sort và tổ hợp thuộc tính

Faceted navigation cho phép người dùng lọc danh sách theo màu, kích thước, giá, thương hiệu, chất liệu hoặc thuộc tính khác.

Ví dụ URL:

- /laptop?brand=acme
- /laptop?brand=acme&ram=16gb
- /laptop?brand=acme&ram=16gb&sort=price-asc

Mỗi tổ hợp filter có thể tạo một URL. Khi số thuộc tính và giá trị tăng, số tổ hợp có thể tăng rất nhanh, khiến crawler tiêu tốn tài nguyên vào các URL ít giá trị.

### Phân loại filter

1. Filter có nhu cầu tìm kiếm và tạo tập nội dung đủ khác biệt, ví dụ laptop gaming hoặc giày chạy bộ nữ.
2. Filter tiện ích để người dùng sắp xếp danh sách, ví dụ sort theo giá hoặc thứ tự mới nhất.
3. Filter tổ hợp rất hẹp, ít hoặc không có nhu cầu tìm kiếm.
4. Filter không có kết quả hoặc tổ hợp không hợp lệ.

Không phải mọi filter đều cần index. Chọn một tập landing pages có giá trị và kiểm soát các tổ hợp còn lại.

### Khi filter cần được crawl/index

- Có nhu cầu tìm kiếm rõ.
- Tập kết quả đủ khác biệt và ổn định.
- URL dễ hiểu và bền vững.
- Nội dung trang có thể giải thích bộ lọc.
- Có liên kết nội bộ hợp lý.
- Có canonical và sitemap nhất quán.
- Có kiểm soát tổ hợp để tránh URL explosion.

### Khi filter không cần crawl

Nếu URL filter không cần xuất hiện trong Search, Google khuyến nghị có thể dùng robots.txt để ngăn crawl các URL đó và tập trung crawl trang danh sách chính cùng trang sản phẩm. Cần thiết kế rule chính xác để không chặn nhầm trang cần index.

### Canonical và nofollow không phải công cụ kiểm soát crawl mạnh nhất

Canonical có thể giúp hợp nhất tín hiệu và theo thời gian giảm crawl các URL không canonical. Nofollow trên link filter có thể hữu ích, nhưng mọi liên kết trỏ đến URL đó cần được đánh dấu phù hợp. Google lưu ý các cách này kém hiệu quả lâu dài hơn quy tắc robots.txt khi mục tiêu là ngăn crawl URL filter không cần thiết.

## 14. Quy tắc URL cho taxonomy và filter

URL nên ổn định, dễ hiểu và nhất quán.

### URL taxonomy

Ví dụ:

- /seo/
- /seo/technical-seo/
- /tag/google-search-console/
- /brands/acme/

Không cần nhồi toàn bộ category cha vào slug nếu điều đó làm URL dài và dễ thay đổi. Hãy chọn cấu trúc phản ánh quan hệ nội dung và giữ ổn định.

### URL parameters

Khi dùng query parameters:

- Dùng dạng key=value.
- Dùng dấu & để nối nhiều tham số.
- Tránh lặp cùng một key không cần thiết.
- Tránh session ID, tracking code và giá trị thay đổi theo thời gian.
- Không tạo nhiều URL khác nhau cho cùng một nội dung.
- Duy trì thứ tự filter ổn định nếu filter được biểu diễn trong path.

### Filter không có kết quả

Google khuyến nghị trả HTTP 404 cho tổ hợp filter không có kết quả, filter trùng hoặc không hợp lệ, và URL pagination không tồn tại. Không redirect tất cả các URL rỗng về một trang “không tìm thấy” chung hoặc trang chủ.

### URL fragments

Google Search nhìn chung không dùng URL fragment để thay đổi nội dung trang trong crawl/index. Nếu một filter cần có URL có thể được crawl/index, hãy dùng URL path hoặc query parameter phù hợp thay vì dựa vào fragment.

## 15. Chọn đúng biện pháp crawl và index

Các công cụ robots.txt, noindex, canonical, redirect và HTTP status giải quyết những vấn đề khác nhau. Chọn sai biện pháp có thể khiến URL tiếp tục xuất hiện trong Search hoặc làm crawler không đọc được chỉ thị cần thiết.

| Biện pháp | Tác dụng chính | Dùng khi |
|---|---|---|
| robots.txt Disallow | Ngăn crawler truy cập URL | Không muốn crawler tiêu tốn tài nguyên vào nhóm URL, ví dụ filter không cần crawl |
| meta robots noindex | Cho phép crawl nhưng yêu cầu không đưa trang vào chỉ mục | Trang cần truy cập được nhưng không cần xuất hiện trong Search |
| X-Robots-Tag noindex | Chỉ thị noindex qua HTTP header | Dùng cho HTML hoặc tài nguyên không phải HTML |
| rel=canonical | Báo URL đại diện cho nội dung trùng/tương tự | Có nhiều URL tương đương và muốn hợp nhất tín hiệu |
| 301/308 redirect | Chuyển vĩnh viễn người dùng và crawler sang URL mới | URL đã chuyển hoặc term đã hợp nhất |
| 404/410 | Báo tài nguyên không tồn tại hoặc đã bị gỡ | URL không có nội dung/thay thế phù hợp |

### Robots.txt và noindex không thay thế nhau

Nếu robots.txt chặn URL, Google có thể không crawl trang để đọc meta noindex. URL vẫn có thể xuất hiện trong Search nếu Google phát hiện URL từ liên kết hoặc nguồn khác, dù không thể lấy nội dung trang.

Nếu cần loại một URL đang được index bằng noindex, phải cho phép Google crawl để đọc chỉ thị. Nếu mục tiêu là ngăn crawl các tổ hợp filter không cần thiết, robots.txt có thể phù hợp hơn. Không đồng thời chặn crawl và kỳ vọng Google đọc được noindex.

### Canonical là tín hiệu, không phải lệnh

Canonical giúp chỉ ra URL đại diện cho nội dung trùng hoặc rất tương tự. Google có thể chọn URL khác nếu các tín hiệu không nhất quán. Canonical không phải cách hợp nhất hai trang khác chủ đề và không bảo đảm mọi URL alternate sẽ biến mất ngay khỏi crawl.

### Không canonical mọi tag về category

Chỉ dùng canonical khi hai URL có nội dung trùng hoặc rất tương tự. Nếu tag archive có mục đích, danh sách và nội dung khác thực chất với category, canonical tag về category có thể không phù hợp.

### Không redirect URL rỗng đến trang không liên quan

URL tag đã xóa có thể redirect đến tag tương đương đã hợp nhất. Nếu không có trang thay thế tương đương, trả 404/410 có thể đúng hơn. Không chuyển mọi tag cũ về trang chủ chỉ để tránh lỗi 404.

## 16. Quyết định archive policy bằng ma trận

Mỗi loại trang cần có một chính sách rõ ràng. Chính sách có thể khác nhau giữa các taxonomy hoặc giữa các term trong cùng taxonomy.

| Loại URL | Có thể index khi | Thường không cần index khi | Hành động có thể dùng |
|---|---|---|---|
| Category archive | Chủ đề rõ, nội dung hữu ích, có nhu cầu duyệt | Archive trùng, rỗng hoặc không có mục đích | Index, noindex hoặc merge |
| Tag archive | Tag đại diện chủ đề riêng và nhóm nội dung liên quan | Tag đơn lẻ, chung chung hoặc trùng category | Index, noindex, merge/redirect |
| Author archive | Hồ sơ và nội dung tác giả tạo giá trị | Tài khoản hệ thống hoặc archive lặp blog | Index, noindex hoặc redirect |
| Date archive | Có nhu cầu duyệt theo thời gian | Chỉ là archive kỹ thuật lặp lại nội dung | Index hoặc noindex |
| Internal search | Trang biên tập riêng được tạo từ nhu cầu tìm kiếm | Query tự do từ người dùng | Thường noindex hoặc kiểm soát crawl |
| Filter landing page | Có nhu cầu tìm kiếm và tập kết quả ổn định | Tổ hợp filter/sort vô hạn | Index có chọn lọc hoặc Disallow |
| Pagination | Trang chứa tập nội dung khác và hỗ trợ khám phá | Trang vượt phạm vi hoặc rỗng | URL riêng, 404 nếu không tồn tại |
| Attachment page | Có thông tin và chức năng riêng | Chỉ lặp lại một file trong bài | Index, redirect hoặc noindex |
| Campaign archive | Có giá trị lâu dài và nội dung riêng | Campaign tạm thời, trang chỉ phục vụ tracking | Noindex, redirect hoặc 404/410 |

### Các câu hỏi quyết định

1. Người dùng có lý do rõ ràng để mở trang này không?
2. Trang có nhóm nội dung thực sự liên quan không?
3. Trang có khác biệt thực chất với archive khác không?
4. Trang có tồn tại lâu dài hay chỉ phục vụ một thao tác tạm thời?
5. Có thể duy trì nội dung và dữ liệu của trang không?
6. Trang có cần được khám phá qua Google Search không?
7. Có thể kiểm soát số lượng URL được sinh ra không?

Nếu câu trả lời về giá trị người dùng, tính khác biệt và khả năng duy trì đều yếu, không nên tạo archive indexable chỉ để mở rộng số trang.

## 17. Nội dung tự sinh từ CMS và rủi ro trang mỏng

CMS có thể tự tạo trang từ dữ liệu có sẵn. Việc tự sinh không tự động là xấu; rủi ro xuất hiện khi trang không có giá trị riêng hoặc được tạo hàng loạt chủ yếu để thao túng thứ hạng.

### Các loại nội dung tự sinh phổ biến

- Category và tag archives.
- Trang theo tác giả hoặc ngày.
- Landing page theo thuộc tính sản phẩm.
- Trang địa điểm theo thành phố/quận.
- Trang kết quả tìm kiếm nội bộ.
- Trang lọc hoặc tổ hợp filter.
- Trang sản phẩm/biến thể.
- Trang series hoặc nội dung liên quan.

### Trang mỏng

Một trang có ít chữ không nhất thiết là trang kém chất lượng. Trang danh mục sản phẩm có thể hữu ích nhờ danh sách sản phẩm, bộ lọc và thông tin lựa chọn. Trang mỏng là trang không đáp ứng mục đích người dùng, thiếu nội dung hoặc chức năng cần thiết, hoặc chỉ lặp lại thông tin ở nơi khác.

### Kiểm tra giá trị archive

- Danh sách có liên quan đúng chủ đề không?
- Có đủ dữ liệu để người dùng lựa chọn hoặc tìm hiểu không?
- Có mô tả, bộ lọc, thông tin chuyên môn hoặc nội dung biên tập giúp phân biệt không?
- Trang có dẫn đến tài nguyên phù hợp không?
- Có nội dung lỗi thời, rỗng hoặc lặp lại không?
- Trang có tồn tại chỉ vì một term được tạo trong CMS không?

Không đặt một số từ tối thiểu hoặc số bài tối thiểu áp dụng cho mọi archive. Đánh giá giá trị theo mục đích trang và nhu cầu người dùng.

## 18. Scaled content abuse và doorway abuse

Google phân biệt nội dung tự sinh hữu ích với việc tạo hàng loạt trang nhằm thao túng kết quả tìm kiếm.

### Scaled content abuse

Scaled content abuse là việc tạo nhiều trang với mục đích chính thao túng thứ hạng và không giúp người dùng. Google nêu ví dụ gồm:

- Tạo hàng loạt trang bằng AI mà không bổ sung giá trị.
- Scrape feed hoặc kết quả tìm kiếm rồi tạo nhiều trang gần như không có giá trị riêng.
- Ghép nội dung từ nhiều nguồn nhưng không tạo lợi ích mới.
- Tạo nhiều trang có nội dung vô nghĩa hoặc chỉ chứa từ khóa.

Vấn đề không phải công cụ tạo nội dung là tự động hay AI. Điều quan trọng là mục đích, tính nguyên bản và giá trị mà trang mang lại.

### Doorway abuse

Doorway abuse có thể xảy ra khi website tạo nhiều trang nhắm các truy vấn tương tự, nhưng các trang chỉ là bước trung gian đưa người dùng đến cùng một đích. Ví dụ: hàng trăm trang thành phố chỉ thay tên địa danh nhưng không có thông tin hoặc dịch vụ thực sự khác nhau.

### Ví dụ trang địa phương tự sinh

Một website dịch vụ tạo:

- Dịch vụ SEO tại Hà Nội.
- Dịch vụ SEO tại Đà Nẵng.
- Dịch vụ SEO tại Cần Thơ.

Nếu mỗi trang chỉ thay tên thành phố, cùng một nội dung, cùng một địa chỉ phục vụ và cùng một CTA, các trang có thể không tạo giá trị riêng. Nếu doanh nghiệp thật sự có đội ngũ, địa chỉ, case study, phạm vi phục vụ và thông tin địa phương khác nhau, mỗi trang có thể có lý do tồn tại.

### Kiểm soát trước khi xuất bản

- Không tạo page chỉ vì có keyword hoặc địa danh mới.
- Yêu cầu dữ liệu và thông tin riêng có thể xác minh.
- Không copy một template rồi chỉ thay tên.
- Kiểm tra trang có giúp người dùng hoàn thành mục đích không.
- Nếu không có giá trị riêng, hợp nhất hoặc không xuất bản.

## 19. Chất lượng nội dung trong archive template

Archive không nhất thiết phải có bài viết dài như một bài blog. Tuy nhiên, template cần giúp người dùng hiểu trang đang nhóm những gì và cách tiếp tục.

### Thành phần nên cân nhắc

- Heading mô tả đúng category hoặc tag.
- Đoạn giới thiệu ngắn khi cần ngữ cảnh.
- Danh sách bài/sản phẩm phù hợp.
- Ảnh hoặc thông tin bổ sung có ý nghĩa.
- Bộ lọc và sort hữu ích.
- Liên kết đến nhóm con hoặc nội dung liên quan.
- Breadcrumb.
- Pagination hoặc cơ chế tải thêm có URL crawlable.

### Không tạo mô tả hàng loạt chỉ thay tên term

Mẫu như “Khám phá các bài viết về [TAG] mới nhất tại website của chúng tôi” trên hàng nghìn archive không tự tạo khác biệt. Nếu cần mô tả, nội dung phải giúp người dùng hiểu chủ đề, phạm vi và lựa chọn.

### Tách nội dung template khỏi dữ liệu term

CMS nên cho phép:

- Mô tả riêng cho term quan trọng.
- Trường biên tập bổ sung khi archive cần landing page.
- Ẩn phần mô tả nếu không có nội dung hữu ích.
- Không tự tạo paragraph keyword stuffing từ tên category/tag.

## 20. Internal links và điều hướng taxonomy

Archive có thể hỗ trợ SEO bằng cách kết nối các nội dung liên quan và giúp crawler khám phá trang quan trọng.

### Liên kết crawlable

Dùng anchor HTML có href trỏ đến URL thực. Không chỉ dùng sự kiện JavaScript hoặc phần tử không phải anchor để điều hướng.

### Anchor text

- Mô tả đúng nội dung trang đích.
- Ngắn gọn và tự nhiên.
- Không nhồi nhiều biến thể từ khóa.
- Đặt link trong ngữ cảnh có ích.

### Liên kết từ archive

- Category cha liên kết đến category con.
- Archive liên kết đến bài/sản phẩm phù hợp.
- Nội dung có thể liên kết đến category hoặc tag thực sự hữu ích.
- Breadcrumb giúp người dùng quay lại cấp cao hơn.
- Trang quan trọng không nên trở thành orphan page.

### Không biến tag cloud thành hàng trăm link

Tag cloud với mọi term có thể tạo nhiều liên kết yếu và làm giao diện rối. Chỉ hiển thị taxonomy phục vụ điều hướng thực tế; không cần đưa toàn bộ tag trong database ra mọi trang.

## 21. Breadcrumb và dữ liệu có cấu trúc

Breadcrumb nên phản ánh cấu trúc điều hướng mà người dùng có thể hiểu.

Ví dụ:

~~~text
Trang chủ > SEO > SEO kỹ thuật > Crawl budget
~~~

### Quy tắc

- Breadcrumb trỏ đến URL canonical.
- Tên cấp phản ánh taxonomy thật.
- Không tạo breadcrumb giả theo từ khóa.
- Trang con có thể liên kết về category cha.
- Dữ liệu BreadcrumbList phải khớp với nội dung hiển thị.

Nếu một bài được gán nhiều category, cần xác định category chính để breadcrumb nhất quán. Không thay breadcrumb tùy theo nguồn truy cập nếu điều đó tạo nhiều cấu trúc khó hiểu.

## 22. Sitemap cho category, tag và archive

XML sitemap nên giúp Google phát hiện URL canonical quan trọng.

### Có thể đưa vào sitemap

- Category archive có giá trị và được index.
- Tag/custom taxonomy archive được chọn index.
- Author archive có hồ sơ và giá trị riêng.
- Landing page filter được chọn index.
- Các trang phân trang hoặc nội dung quan trọng theo chiến lược sitemap phù hợp.

### Không nên đưa vào sitemap

- Archive noindex.
- Tag rỗng hoặc đã deprecated.
- URL internal search.
- URL filter không cần index.
- URL redirect.
- URL lỗi 4xx/5xx.
- URL duplicate không phải canonical.

### Đồng bộ ba tín hiệu

Với trang indexable, giữ nhất quán:

1. Internal links trỏ đến URL canonical.
2. Canonical khai báo đúng URL.
3. Sitemap liệt kê URL canonical.

Nếu ba tín hiệu khác nhau, Google có thể hiểu sai URL đại diện hoặc bỏ qua sitemap entry.

## 23. Cấu hình SEO trong CMS

CMS nên có cấu hình tập trung để kiểm soát từng loại trang thay vì cho phép mỗi plugin hoặc template tự quyết định không nhất quán.

### Các cấu hình nên có

- Archive policy theo taxonomy type.
- Index/noindex theo term hoặc nhóm term.
- Canonical template.
- Title và meta description template.
- Mô tả archive và nội dung bổ sung.
- Pagination URL và canonical.
- Quy tắc sitemap inclusion.
- Quy tắc robots meta và X-Robots-Tag.
- Quyền tạo term mới và quyền sửa slug.
- Redirect khi hợp nhất hoặc đổi slug.

### Không để plugin ghi đè lẫn nhau

Một CMS có thể có nhiều thành phần cùng quản lý metadata: theme, SEO plugin, custom code, CDN hoặc middleware. Cần xác định nguồn cấu hình chính và kiểm tra HTML/response thực tế để bảo đảm chỉ có một kết quả rõ ràng.

### Kiểm tra output thực tế

Không chỉ tin vào checkbox trong giao diện CMS. Crawl hoặc kiểm tra URL để xác nhận:

- Meta robots đúng.
- X-Robots-Tag đúng.
- Canonical đúng.
- Title/H1 đúng.
- Internal links đúng.
- Sitemap phản ánh chính sách mới.
- HTTP status đúng với trạng thái nội dung.

## 24. Quy trình quản trị taxonomy

Taxonomy cần có người sở hữu và quy trình thay đổi giống như các thành phần quan trọng khác của website.

### Khi tạo term mới

1. Người đề xuất nêu mục đích và đối tượng sử dụng.
2. Kiểm tra term tương đương trong từ điển.
3. Chọn taxonomy type phù hợp.
4. Viết định nghĩa, inclusion rule và exclusion rule.
5. Xác định archive policy.
6. Kiểm tra slug và URL.
7. Chỉ public khi trang có nội dung hoặc chức năng đúng mục đích.
8. Ghi owner và lịch rà soát.

### Khi đổi tên hoặc slug

- Kiểm tra URL cũ có đang index hoặc có backlink không.
- Kiểm tra internal links, sitemap và breadcrumb.
- Nếu URL thay đổi, tạo redirect đến URL tương đương.
- Cập nhật canonical và các link nội bộ.
- Crawl lại để phát hiện redirect chain hoặc link lỗi.

### Khi hợp nhất term

- Chọn term chuẩn.
- Chuyển nội dung sang term chuẩn.
- Cập nhật filter, navigation và internal links.
- Redirect URL cũ nếu có trang tương đương.
- Xóa hoặc đánh dấu deprecated term cũ trong CMS.
- Kiểm tra sitemap và Search Console sau khi Google crawl lại.

### Khi xóa term

Không xóa term chỉ vì hiện tại ít nội dung. Xem xét:

- Term có giá trị tìm kiếm hoặc backlink không?
- Nội dung có thể chuyển sang term khác không?
- Có archive tương đương để redirect không?
- Có cần giữ URL cho người dùng hoặc hệ thống khác không?

Nếu không có nội dung thay thế phù hợp, 404/410 có thể là kết quả đúng.

## 25. Đo lường sức khỏe taxonomy và archive

Không chỉ đo số archive được index. Cần đo chất lượng, khả năng khám phá và mức độ trùng lặp.

### Chỉ số inventory

- Tổng số category, tag và custom terms đang active.
- Số archive public.
- Số archive indexable.
- Số archive rỗng hoặc ít nội dung.
- Số term trùng hoặc gần trùng.
- Số archive không có owner.

### Chỉ số crawl

- Số URL archive được crawl.
- Số URL filter/sort được phát hiện.
- Crawl depth của nội dung quan trọng.
- Số URL nội bộ trỏ đến redirect hoặc 4xx.
- Số URL duplicate/canonical khác.
- Tỷ lệ URL sitemap trả 200 và canonical đúng.

### Chỉ số tìm kiếm

- Impressions và clicks theo loại archive.
- Queries dẫn đến category/tag/landing page.
- Organic landing sessions.
- Conversion hoặc assisted conversion nếu phù hợp.
- Tỷ lệ archive có impressions nhưng không tạo tương tác.

### Chỉ số chất lượng và vận hành

- Tỷ lệ archive có nội dung giới thiệu được duyệt.
- Tỷ lệ term có định nghĩa và owner.
- Thời gian xử lý yêu cầu tạo/hợp nhất term.
- Số lỗi taxonomy phát sinh sau deploy.
- Số URL mới được tạo từ một lần import hoặc campaign.

### Đọc dữ liệu theo nhóm

Phân tích riêng category, tag, author, date, search, filter và pagination. Nếu gộp tất cả thành “archive pages”, nhóm có thể bỏ sót loại URL tạo phần lớn crawl waste.

## 26. Crawl audit cho taxonomy và nội dung tự sinh

Định kỳ crawl website để kiểm tra những URL được CMS tạo ra.

### Phạm vi crawl

- Trang category và subcategory.
- Tag archive.
- Custom taxonomy archive.
- Author/date archive.
- Internal search URLs.
- Pagination.
- Filter/sort URLs.
- Attachment pages.
- Landing pages sinh từ template.

### Trường cần thu thập

| Trường | Câu hỏi |
|---|---|
| URL | URL thuộc loại archive nào? |
| HTTP status | Trang có trả mã đúng không? |
| Indexability | Có bị noindex hoặc robots block không? |
| Canonical | URL canonical có phù hợp không? |
| Title/H1 | Có trùng lặp hoặc quá chung không? |
| Content count | Archive chứa bao nhiêu mục? |
| Content relevance | Các mục có cùng chủ đề không? |
| Inlinks | Trang có được điều hướng đến không? |
| Sitemap | Có nằm trong sitemap không? |
| Search metrics | Có impressions/clicks không? |

### Cách phát hiện bất thường

- Một tag chỉ có một bài nhưng vẫn index.
- Nhiều tag khác slug nhưng có cùng danh sách bài.
- Archive không có nội dung vẫn trả 200.
- Filter sort tạo hàng nghìn URL.
- Trang 2/3 canonical về trang 1 dù nội dung khác.
- Sitemap chứa URL noindex hoặc redirect.
- Internal search query xuất hiện trong crawl.
- URL category không có internal links.

### Đối chiếu với Search Console

Page indexing report giúp nhận diện duplicate, crawled currently not indexed, soft 404 và các URL bị loại. URL Inspection giúp kiểm tra một URL cụ thể. Search Console không thay thế crawl inventory nội bộ vì báo cáo chỉ phản ánh URL Google đã biết.

## 27. Ví dụ thực hành: dọn taxonomy cho website thương mại

Một website bán thiết bị công nghệ có các loại URL:

| Nhóm URL | Số lượng | Tình trạng |
|---|---:|---|
| Category archive | 85 | 60 có nội dung và điều hướng rõ; 25 ít hoặc không có sản phẩm |
| Tag archive | 1.400 | Nhiều tag chỉ có 1 sản phẩm hoặc trùng category |
| Brand archive | 120 | Có thương hiệu hoạt động và trang tổng hợp sản phẩm |
| Filter URLs | 48.000 | Kết hợp brand, color, RAM, price và sort |
| Internal search URLs | 9.500 | Sinh từ truy vấn khách hàng |
| Pagination URLs | 1.100 | Trang 2 trở đi chứa các tập sản phẩm khác |

Đây là dữ liệu giả định để thực hành, không phải benchmark chung cho mọi website.

### Nhiệm vụ

1. Nhóm nào có thể giữ indexable?
2. Nhóm nào nên kiểm soát crawl hoặc noindex?
3. Cần xử lý tag trùng như thế nào?
4. Có nên canonical mọi trang pagination về trang đầu không?
5. URL filter nào có thể trở thành landing page riêng?
6. Cần kiểm tra gì trước khi cập nhật robots.txt và sitemap?

### Gợi ý tự đối chiếu

- Category có nội dung và điều hướng rõ có thể tiếp tục index nếu chủ đề và mục đích phù hợp. 25 category ít sản phẩm cần xem dữ liệu có tạm thời hết hàng hay term không còn được sử dụng.
- Tag archive không tự động noindex toàn bộ. Hợp nhất tag trùng category, tag đồng nghĩa và tag không có mục đích duyệt. Chỉ giữ index các tag có giá trị độc lập.
- Brand archive có thể là landing page tốt nếu thương hiệu là thực thể có nhu cầu duyệt, sản phẩm liên quan và dữ liệu còn hoạt động.
- 48.000 filter URLs cần phân loại. Giữ một số tổ hợp có nhu cầu tìm kiếm và tập sản phẩm ổn định; kiểm soát sort và tổ hợp hẹp không cần crawl.
- 9.500 internal search URLs thường không cần index; không đưa vào sitemap và không tạo link crawlable cho mọi query.
- Pagination có tập sản phẩm khác cần URL riêng; không canonical tất cả về trang đầu chỉ vì cùng category.
- Trước khi cập nhật robots.txt, lập danh sách pattern chính xác, xác nhận không chặn URL landing page cần index, kiểm tra noindex và canonical, rồi crawl lại các mẫu.

## 28. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm phù hợp |
|---|---|---|
| Tạo tag cho mọi từ khóa | Hàng nghìn archive mỏng | Dùng từ điển taxonomy và quy trình phê duyệt |
| Mặc định mọi tag đều index | Duplicate và crawl waste | Đánh giá từng loại term và giá trị archive |
| Mặc định mọi tag đều noindex | Có thể bỏ lỡ archive hữu ích | Chọn theo nhu cầu duyệt và nội dung riêng |
| Dùng category và tag cho cùng một nhóm | Hai archive cạnh tranh và lặp nội dung | Chọn một taxonomy chuẩn hoặc định nghĩa vai trò khác nhau |
| Đặt số bài tối thiểu cứng | Loại nhầm archive hữu ích hoặc giữ archive kém | Đánh giá giá trị thực tế, không chỉ số lượng |
| Canonical page 2/3 về page 1 | Có thể bỏ qua các mục chỉ xuất hiện ở trang sâu | Dùng URL riêng và canonical phù hợp |
| Noindex đồng thời robots disallow | Google không đọc được noindex | Chọn biện pháp theo mục tiêu crawl/index |
| Dùng canonical cho hai chủ đề khác nhau | Canonical không phù hợp | Chỉ canonical nội dung trùng/tương tự |
| Redirect archive rỗng về trang chủ | Tạo đích không liên quan và có thể soft 404 | Redirect tương đương hoặc trả 404/410 |
| Cho phép filter sinh vô hạn URL | Crawl budget bị tiêu hao | Chọn landing filter và kiểm soát tổ hợp |
| Dùng tag cloud toàn bộ term | Navigation rối và link kém giá trị | Chỉ hiển thị term có ích |
| Tạo hàng loạt trang địa phương chỉ thay tên | Rủi ro doorway abuse | Yêu cầu dữ liệu và giá trị địa phương thực |
| Tạo nội dung hàng loạt không bổ sung giá trị | Rủi ro scaled content abuse | Biên tập, kiểm chứng và tạo lợi ích thực |
| Chỉ kiểm tra checkbox CMS | Output thực tế có thể khác | Crawl HTML, headers, canonical và sitemap |

## 29. Checklist quản trị taxonomy và archive

### Trước khi tạo taxonomy hoặc term

- [ ] Xác định nhu cầu duyệt của người dùng.
- [ ] Chọn đúng loại category, tag hoặc custom taxonomy.
- [ ] Kiểm tra term trùng và từ đồng nghĩa.
- [ ] Có định nghĩa và quy tắc gán.
- [ ] Chọn slug ổn định.
- [ ] Xác định archive policy.
- [ ] Xác định owner và quy trình rà soát.

### Trước khi cho archive index

- [ ] Chủ đề có mục đích rõ.
- [ ] Nội dung/danh sách liên quan.
- [ ] Trang có giá trị riêng so với archive khác.
- [ ] Không phải trang rỗng hoặc trang mỏng chỉ để nhắm từ khóa.
- [ ] Title, H1, canonical và robots đúng.
- [ ] Internal links và breadcrumb hợp lý.
- [ ] Sitemap chỉ chứa URL canonical indexable.

### Khi quản lý filter và pagination

- [ ] Chọn landing filter có nhu cầu tìm kiếm.
- [ ] Kiểm soát tổ hợp filter và sort.
- [ ] URL parameters ổn định, không có session/tracking IDs.
- [ ] Filter không kết quả trả 404 đúng URL.
- [ ] Pagination có URL riêng và link crawlable.
- [ ] Không canonical tất cả trang phân trang về trang đầu nếu nội dung khác.
- [ ] Robots.txt không chặn nhầm URL cần index.

### Khi hợp nhất hoặc xóa term

- [ ] Kiểm tra URL cũ, traffic và backlink.
- [ ] Chọn term chuẩn hoặc URL thay thế tương đương.
- [ ] Chuyển nội dung và cập nhật internal links.
- [ ] Cấu hình redirect hoặc 404/410 phù hợp.
- [ ] Cập nhật canonical và sitemap.
- [ ] Crawl lại và theo dõi Search Console.

## 30. Bài tập tự kiểm tra

Một blog chuyên ngành có:

| Loại trang | Ví dụ | Vấn đề |
|---|---|---|
| Category | /seo/technical/ | Có 35 bài chuyên sâu |
| Tag | /tag/google/ | Có 18 bài liên quan |
| Tag | /tag/google-search-console/ | Có 4 bài, gần trùng với tag Google |
| Author | /author/admin/ | Là tài khoản kỹ thuật, không có hồ sơ |
| Date | /2025/04/ | Lặp lại danh sách category |
| Search | /?s=canonical | Sinh theo truy vấn người dùng |
| Pagination | /seo/technical/page/2/ | Chứa các bài khác page 1 |
| Filter | /products?brand=x&sort=price | Chỉ thay đổi thứ tự sản phẩm |

Hãy tự trả lời:

1. Archive nào có thể index và vì sao?
2. Có nên hợp nhất hai tag Google và Google Search Console không?
3. Nên xử lý author archive admin và date archive thế nào?
4. Trang search nội bộ nên có chính sách gì?
5. Trang pagination page 2 có nên canonical về page 1 không?
6. Filter sort theo giá có cần index không?
7. Cần cập nhật những thành phần nào sau khi hợp nhất tag?

### Gợi ý tự đối chiếu

- Category technical có thể index nếu danh sách và chủ đề thực sự hữu ích, không chỉ dựa vào số 35 bài.
- Tag Google và Google Search Console cần xem ngữ nghĩa. Nếu tag Google Search Console là một chủ đề con rõ ràng và có nhu cầu duyệt riêng, có thể giữ; nếu chỉ là biến thể tên và danh sách gần trùng, hợp nhất về term chuẩn.
- Author admin thường không cần archive indexable; có thể noindex, redirect hoặc không public tùy chức năng CMS. Date archive chỉ nên index nếu người dùng có nhu cầu duyệt theo thời gian.
- Search nội bộ thường không cần index vì URL query có thể tăng vô hạn.
- Page 2 chứa bài khác page 1 nên có URL riêng và canonical phù hợp, không mặc định canonical về page 1.
- Sort theo giá thường là tiện ích; nếu không tạo nhu cầu tìm kiếm và trang độc lập, không cần index. Có thể kiểm soát crawl theo chính sách faceted navigation.
- Sau khi hợp nhất tag, cập nhật assignments, navigation, internal links, redirect/canonical, sitemap và crawl audit.

## 31. Ghi nhớ

- Taxonomy là hệ thống phân loại; archive là trang hiển thị nội dung theo term hoặc điều kiện.
- Category thường mô tả chủ đề chính; tag kết nối nội dung theo đặc điểm giao cắt; custom taxonomy phục vụ mô hình dữ liệu riêng.
- Không tạo tag chỉ vì một từ khóa xuất hiện trong bài.
- Category/tag archive có thể index nếu có mục đích và giá trị riêng; không có luật tất cả tag phải index hoặc noindex.
- Không có số bài tối thiểu chung cho mọi archive.
- Author, date, attachment và internal search pages cần được đánh giá theo mục đích.
- Pagination cần URL riêng khi chứa tập nội dung khác; không canonical tất cả trang về trang đầu.
- Faceted navigation có thể tạo không gian URL gần như vô hạn; chọn landing filter có giá trị và kiểm soát phần còn lại.
- Robots.txt ngăn crawl; noindex ngăn index khi crawler đọc được chỉ thị; canonical báo URL đại diện; redirect chuyển URL; 404/410 báo tài nguyên không còn.
- Không chặn robots.txt rồi kỳ vọng Google đọc được noindex.
- Nội dung tự sinh không tự động là spam; rủi ro là tạo trang hàng loạt không có giá trị để thao túng Search.
- Tránh doorway pages chỉ thay tên thành phố hoặc từ khóa.
- Duy trì internal links, breadcrumb, canonical và sitemap nhất quán.
- Quản trị taxonomy bằng từ điển term, owner, quy trình tạo/hợp nhất/xóa và crawl audit định kỳ.

## Tài liệu tham khảo

1. [Google Crawling Infrastructure: Managing crawling of faceted navigation URLs](https://developers.google.com/crawling/docs/faceted-navigation) — kiểm soát crawl filter, URL space, robots.txt, canonical và quy tắc URL filter không có kết quả.
2. [Google Search Central: URL structure best practices](https://developers.google.com/search/docs/crawling-indexing/url-structure) — URL dễ đọc, parameters, session IDs, filter và các vấn đề tạo URL không cần thiết.
3. [Google Search Central: Spam policies for Google web search](https://developers.google.com/search/docs/essentials/spam-policies) — scaled content abuse, doorway abuse và nội dung tạo hàng loạt không có giá trị.
4. [Google Search Central: Link best practices](https://developers.google.com/search/docs/crawling-indexing/links-crawlable) — liên kết crawlable, anchor text và internal links.
5. [Google Search Central: Designing a URL structure for ecommerce websites](https://developers.google.com/search/docs/specialty/ecommerce/designing-a-url-structure-for-ecommerce-sites) — URL sản phẩm, biến thể, pagination, parameters và canonical.
