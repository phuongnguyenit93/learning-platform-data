# Thiết kế template cho danh mục, bài viết, sản phẩm và địa điểm

Template trong CMS quyết định cách nội dung được tổ chức, hiển thị và cung cấp cho công cụ tìm kiếm. Một template tốt giúp nhóm xuất bản nhiều trang nhất quán, nhưng vẫn giữ được thông tin riêng của từng danh mục, bài viết, sản phẩm hoặc địa điểm. Nếu thiết kế quá sơ sài, hàng nghìn URL có thể cùng title, heading và nội dung chung chung. Nếu cho phép quá nhiều trường tự do, trang dễ thiếu thông tin, sai canonical, sinh URL trùng lặp hoặc tạo dữ liệu có cấu trúc không đúng với nội dung thực tế.

Thiết kế template SEO không chỉ là đặt một ô title và meta description trong CMS. Cần xây dựng content model, quy tắc URL, trường dữ liệu bắt buộc, cấu trúc nội dung, metadata, internal links, canonical, robots, structured data, khả năng render, trải nghiệm mobile và quy trình biên tập. Mỗi loại trang có mục đích khác nhau: danh mục giúp khám phá và lựa chọn, bài viết giải quyết nhu cầu thông tin, sản phẩm hỗ trợ đánh giá và mua hàng, còn trang địa điểm cung cấp thông tin chính xác về một cơ sở hoặc khu vực phục vụ.

Bài học này hướng dẫn thiết kế bốn nhóm template, phân biệt trường dùng chung và trường chuyên biệt, xây dựng quy tắc sinh metadata, kiểm soát nội dung động, quản lý biến thể và bộ lọc, thiết kế liên kết nội bộ, áp dụng dữ liệu có cấu trúc phù hợp, kiểm tra khả năng crawl/index và tổ chức QA trước khi xuất bản. Mục tiêu là tạo một hệ thống template có thể mở rộng mà vẫn tạo ra những trang hữu ích, khác biệt và đáng tin cậy.

## 1. Vai trò của template trong SEO

Template là cấu trúc trình bày và logic xuất bản được tái sử dụng cho một nhóm trang có mục đích tương tự. Nó thường kết hợp dữ liệu từ CMS, component giao diện, quy tắc URL, metadata, điều kiện hiển thị và cấu hình kỹ thuật.

### Template ảnh hưởng đến những gì?

- Nội dung nào được hiển thị và thứ tự thông tin.
- Title, meta description, heading và các trường metadata.
- URL, breadcrumb, canonical và quy tắc indexability.
- Liên kết nội bộ đến trang cha, trang con và nội dung liên quan.
- Structured data được tạo từ dữ liệu CMS.
- Hình ảnh, video, alt text và tài nguyên tải xuống.
- Nội dung được render trên mobile và desktop.
- Khả năng biên tập, duyệt và cập nhật hàng loạt.
- Tính nhất quán của tracking và đo lường.

### Template không thay thế chiến lược nội dung

Một template có thể tạo bố cục hợp lý, nhưng không thể tự tạo ra kiến thức chuyên môn, dữ liệu sản phẩm chính xác hoặc thông tin địa điểm đáng tin. Chất lượng trang vẫn phụ thuộc vào dữ liệu, nội dung, người chịu trách nhiệm và quy trình kiểm duyệt.

### Mục tiêu thiết kế

Template cần giúp người dùng hoàn thành nhiệm vụ, giúp crawler khám phá các URL quan trọng, giúp hệ thống hiểu đúng nội dung và giúp đội ngũ quản lý trang ở quy mô lớn. Không tối ưu template chỉ để chèn thêm từ khóa hoặc tạo nhiều URL.

## 2. Phân biệt bốn loại trang chính

Không nên ép danh mục, bài viết, sản phẩm và địa điểm vào cùng một mẫu nội dung. Mỗi loại có mục đích, trường dữ liệu và hành động chính khác nhau.

| Loại trang | Nhiệm vụ của người dùng | Thông tin cốt lõi | Hành động chính |
|---|---|---|---|
| Danh mục | Khám phá, lọc và so sánh nhóm lựa chọn | Mô tả nhóm, tiêu chí, sản phẩm/bài con, bộ lọc | Mở trang con, xem chi tiết |
| Bài viết | Hiểu vấn đề hoặc học cách thực hiện | Tác giả, nội dung, bằng chứng, ngày cập nhật, nguồn | Đọc tiếp, tham khảo, thực hiện |
| Sản phẩm | Đánh giá một mặt hàng cụ thể và quyết định mua | Giá, tình trạng, biến thể, thông số, ảnh, chính sách | Chọn biến thể, thêm giỏ, mua |
| Địa điểm | Tìm cơ sở hoặc xác nhận dịch vụ tại khu vực | Tên, địa chỉ, giờ, liên hệ, dịch vụ, chỉ đường | Gọi, đến nơi, đặt lịch |

### Mỗi loại trang có một content model riêng

Một trường như `title` có thể xuất hiện ở cả bốn loại trang, nhưng các trường như `author`, `price`, `stock_status` hoặc `opening_hours` chỉ phù hợp với một số loại. Hãy tái sử dụng component khi cách trình bày và ý nghĩa giống nhau; không tái sử dụng một schema dữ liệu chung đến mức làm mất ngữ nghĩa.

## 3. Bắt đầu bằng yêu cầu người dùng và search intent

Trước khi thiết kế component, hãy xác định trang phục vụ câu hỏi nào và người dùng cần thông tin gì để hoàn thành nhiệm vụ.

### Câu hỏi phân tích

- Người dùng thường tìm trang này bằng loại truy vấn nào?
- Họ cần khám phá, tìm hiểu, so sánh, mua hay đến một cơ sở?
- Thông tin nào phải xuất hiện ngay khi mở trang?
- Thông tin nào cần được mở rộng hoặc đặt ở phần phụ?
- Người dùng cần so sánh những thuộc tính nào?
- Có điều kiện, giới hạn hoặc rủi ro nào phải nêu rõ?
- Hành động tiếp theo là gì?

### Dùng dữ liệu để xác nhận

Kết hợp Search Console, tìm kiếm nội bộ, câu hỏi hỗ trợ, phỏng vấn khách hàng, dữ liệu bán hàng và quan sát SERP. Search intent có thể thay đổi theo thị trường, mùa vụ và loại sản phẩm; không suy ra toàn bộ yêu cầu từ một từ khóa đơn lẻ.

### Viết yêu cầu theo nhiệm vụ

Ví dụ với trang sản phẩm: “Người mua cần biết sản phẩm có phù hợp nhu cầu không, giá hiện tại, biến thể nào còn hàng, chi phí giao hàng và chính sách đổi trả.” Từ nhiệm vụ này, nhóm mới quyết định các trường và component cần có.

## 4. Thiết kế content model trước giao diện

Content model xác định thực thể, trường dữ liệu, kiểu dữ liệu, quan hệ và quy tắc kiểm tra. Đây là nền tảng để CMS sinh trang đúng và có thể bảo trì.

### Trường dữ liệu nên mô tả

| Thuộc tính | Câu hỏi |
|---|---|
| Field name | Tên kỹ thuật là gì? |
| Label | Biên tập viên nhìn thấy tên nào? |
| Data type | Text, rich text, number, date, URL, reference hay list? |
| Required | Có bắt buộc không? |
| Validation | Định dạng, giới hạn hoặc quy tắc nào? |
| Default | Giá trị mặc định có an toàn không? |
| Localization | Có cần dịch theo ngôn ngữ/thị trường không? |
| Source of truth | CMS, PIM, ERP, CRM hay hệ thống nào quản lý? |
| Display rule | Hiển thị ở đâu và trong điều kiện nào? |
| SEO usage | Có dùng cho title, schema, alt, URL hay không? |

### Phân biệt dữ liệu gốc và dữ liệu trình bày

Ví dụ, `product_price` là dữ liệu nghiệp vụ từ PIM/ERP; `price_label` là cách trình bày cho người dùng; `meta_description` là trường biên tập hoặc được gợi ý từ nội dung. Không nên để nhiều nơi cùng ghi một giá trị mà không có quy tắc đồng bộ.

### Dữ liệu có cấu trúc

Ưu tiên kiểu dữ liệu phù hợp: số cho giá, boolean cho trạng thái, ngày giờ có timezone, danh sách cho ảnh hoặc thuộc tính, reference cho tác giả và danh mục. Dữ liệu sạch giúp giảm lỗi khi render, lọc và sinh structured data.

## 5. Phân chia trường dùng chung và trường riêng

Một content model tốt có lớp trường chung cho mọi trang và lớp trường chuyên biệt theo loại.

### Trường dùng chung có thể gồm

- Internal ID và slug.
- Tên hiển thị.
- Ngôn ngữ và thị trường.
- Trạng thái xuất bản.
- SEO title và meta description.
- Canonical override có kiểm soát.
- Robots/indexability policy.
- Ảnh đại diện và alt text.
- Breadcrumb/category references.
- Ngày tạo, cập nhật và người chịu trách nhiệm.

### Trường riêng theo loại

| Danh mục | Bài viết | Sản phẩm | Địa điểm |
|---|---|---|---|
| Category description | Author | SKU | Business/location name |
| Parent category | Reviewer | Brand | Address |
| Child categories | Published date | Price/currency | Phone |
| Filter configuration | Updated date | Availability | Opening hours |
| Featured items | Sources | Variants | Geo coordinates |
| Buying criteria | Article body | Specifications | Service area |
| Related content | Table of contents | Shipping/returns | Local services |

Không tạo một trường chung `extra_data` không có schema để chứa mọi thông tin. Cách đó khiến dữ liệu khó kiểm tra, khó tìm kiếm và khó đồng bộ.

## 6. Thiết kế quy tắc URL và slug

URL nên dễ đọc, ổn định, có cấu trúc phản ánh kiến trúc thông tin và tránh sinh vô hạn biến thể.

### Ví dụ cấu trúc

~~~text
/danh-muc/may-pha-ca-phe/
/kien-thuc/cach-chon-may-pha-ca-phe/
/san-pham/may-pha-ca-phe-model-a/
/dia-diem/ho-chi-minh/chi-nhanh-quan-1/
~~~

Đây là ví dụ cấu trúc, không phải quy tắc bắt buộc cho mọi website. Chọn cấu trúc phù hợp với sản phẩm, taxonomy, thị trường và khả năng duy trì lâu dài.

### Quy tắc slug

- Ngắn gọn, mô tả đúng nội dung.
- Dùng một quy ước nhất quán về dấu, chữ thường và dấu phân cách.
- Tránh nhồi từ khóa hoặc thêm chuỗi ID không cần thiết vào URL hiển thị.
- Không đổi slug chỉ để thay một vài từ nếu URL đang ổn định và không có lý do.
- Có quy trình redirect khi slug thay đổi.
- Tránh tạo nhiều URL cho cùng một nội dung do thứ tự tham số hoặc cách viết.

### URL là định danh ổn định

Slug không nên thay đổi mỗi khi title được biên tập. Giữ URL ổn định giúp liên kết nội bộ, bookmark, backlink và các hệ thống tích hợp không bị đứt.

## 7. Thiết kế SEO fields trong CMS

CMS cần hỗ trợ kiểm soát metadata nhưng không nên buộc biên tập viên phải nhập lại dữ liệu có thể sinh an toàn từ content model.

### Các trường thường cần

- SEO title.
- Meta description.
- Slug.
- Canonical override có kiểm soát.
- Robots directive hoặc indexability policy.
- Open Graph title/description/image nếu có quy trình quản lý.
- Hình ảnh đại diện và alt text.
- Breadcrumb parent.
- Schema type hoặc dữ liệu cần cho schema theo template.

### Quy tắc fallback

Nếu SEO title để trống, CMS có thể sinh từ title trang và tên thương hiệu theo quy tắc đã duyệt. Nếu meta description để trống, hệ thống có thể tạo snippet từ nội dung phù hợp hoặc để công cụ tìm kiếm tự chọn. Không sinh chuỗi rỗng, title lặp hàng loạt hoặc mô tả chứa placeholder.

### Override cần có lý do

Cho phép biên tập viên override title, description hoặc canonical khi cần, nhưng nên có validation, người duyệt và audit log. Không nên cho phép nhập canonical tùy ý mà không kiểm tra URL đích.

### Không đặt giới hạn ký tự như luật cứng

Có thể hiển thị gợi ý độ dài để hỗ trợ biên tập, nhưng title và snippet có thể bị cắt tùy thiết bị và truy vấn. CMS nên ưu tiên nội dung mô tả chính xác, rõ ràng và khác biệt thay vì báo lỗi chỉ vì vượt một con số cố định.

## 8. Thiết kế title và meta description theo template

Metadata tự động hữu ích khi dữ liệu nguồn đủ chất lượng và công thức tạo ra tiêu đề tự nhiên.

### Công thức title minh họa

| Loại trang | Mẫu |
|---|---|
| Danh mục | [Tên danh mục] – [Tiêu chí/lợi ích chính] – [Thương hiệu] |
| Bài viết | [Chủ đề hoặc câu hỏi chính] – [Giá trị cụ thể] – [Thương hiệu] |
| Sản phẩm | [Tên sản phẩm] [Model/biến thể cần thiết] – [Thương hiệu] |
| Địa điểm | [Tên cơ sở] tại [Khu vực] – [Dịch vụ chính] |

### Công thức meta description

Mô tả ngắn gọn nội dung thực có trên trang, điểm khác biệt và thông tin giúp người dùng quyết định. Không dùng cùng một câu cho hàng trăm trang chỉ thay tên danh mục.

### Kiểm tra đầu ra

- Không để `undefined`, `null`, chuỗi rỗng hoặc dấu phân cách thừa.
- Không lặp tên thương hiệu nhiều lần.
- Không tạo title giống hệt nhau cho các trang khác nội dung.
- Không đưa giá hoặc tồn kho vào title nếu dữ liệu không cập nhật đáng tin cậy.
- Không dùng lời hứa không có trên trang.
- Có quy tắc xử lý tên dài, biến thể và trường thiếu.

### Preview chỉ là hỗ trợ

SERP preview trong CMS giúp biên tập viên hình dung cách hiển thị, nhưng không thể bảo đảm Google sẽ dùng chính xác title hoặc meta description đã nhập. Công cụ tìm kiếm có thể tạo title link và snippet khác dựa trên truy vấn và nội dung trang.

## 9. Thiết kế cấu trúc heading và nội dung

Heading cần phản ánh cấu trúc thông tin, không chỉ là vị trí để chèn từ khóa.

### Nguyên tắc

- Mỗi trang có tiêu đề chính dễ nhận biết.
- Hệ thống heading có thứ bậc logic.
- Nội dung chính xuất hiện rõ và dễ truy cập.
- Component không tự sinh heading chỉ để trang có nhiều từ khóa.
- Heading mô tả đúng nội dung phần bên dưới.
- Không dùng heading làm cách định dạng chữ lớn khi không có ý nghĩa cấu trúc.

### Kiểm tra theo loại trang

- Danh mục: heading nêu nhóm lựa chọn và các tiêu chí quan trọng.
- Bài viết: heading chia nội dung thành các bước hoặc câu hỏi.
- Sản phẩm: heading tổ chức thông số, mô tả, đánh giá và chính sách.
- Địa điểm: heading giúp tìm dịch vụ, giờ, hướng dẫn và thông tin liên hệ.

## 10. Template danh mục: mục tiêu và cấu trúc

Trang danh mục giúp người dùng khám phá một tập hợp lựa chọn. Template cần hỗ trợ tìm kiếm, lọc, so sánh và điều hướng đến trang chi tiết.

### Các thành phần gợi ý

1. Breadcrumb.
2. H1 và tên danh mục.
3. Đoạn giới thiệu ngắn có giá trị.
4. Tiêu chí lựa chọn hoặc nội dung hướng dẫn.
5. Danh sách sản phẩm hoặc danh mục con.
6. Bộ lọc và sắp xếp.
7. Phân trang hoặc cơ chế tải thêm có thể khám phá.
8. Nội dung hỗ trợ quyết định.
9. Liên kết đến hướng dẫn liên quan.
10. FAQ nếu thực sự hữu ích và có câu trả lời trên trang.

### Phần giới thiệu danh mục

Nên giúp người dùng hiểu danh mục gồm gì, cách chọn và khác biệt giữa các nhóm. Tránh đoạn văn tự động chỉ lặp tên danh mục và từ khóa. Nếu nội dung dài, ưu tiên phần tóm tắt hữu ích phía trên và hướng dẫn chi tiết ở vị trí phù hợp.

### Danh sách sản phẩm

Mỗi card nên có tên, ảnh, thông tin phân biệt và liên kết đến trang chi tiết. Giá, tồn kho hoặc đánh giá chỉ hiển thị khi dữ liệu đáng tin và cập nhật. Không làm cho card có thể click nhưng thiếu liên kết HTML có thể crawl.

## 11. Quản lý bộ lọc, sắp xếp và URL tham số

Bộ lọc giúp người dùng tìm đúng sản phẩm nhưng có thể tạo ra số lượng URL rất lớn.

Phân loại tham số:

- Tham số chỉ thay đổi thứ tự sắp xếp.
- Tham số lọc thuộc tính như màu, kích thước hoặc thương hiệu.
- Tham số phân trang.
- Tham số tracking.
- Tham số phiên hoặc trạng thái giao diện.

Không phải mọi kết hợp bộ lọc đều tạo ra một trang tìm kiếm có giá trị độc lập. Chỉ cho phép index những landing page lọc có nhu cầu thực, nội dung phù hợp và quy tắc canonical rõ. Các biến thể còn lại cần được quản lý để tránh crawl traps và nội dung gần trùng.

Checklist:

- URL tham số có quy tắc chuẩn hóa.
- Thứ tự tham số không sinh nhiều URL tương đương.
- Tracking parameters không tạo bản sao indexable.
- Bộ lọc không tạo liên kết vô hạn.
- Trang lọc quan trọng có nội dung và canonical phù hợp.
- Sắp xếp không tạo các bản sao cần index.
- Trạng thái lọc có thể chia sẻ khi phù hợp với trải nghiệm.

Chặn crawl có thể ngăn crawler nhìn thấy nội dung hoặc directive trên URL. Hãy chọn chiến lược crawl/index dựa trên kiến trúc, canonical, liên kết và mục tiêu người dùng; không coi robots.txt là giải pháp thay thế cho mọi vấn đề trùng lặp.

## 12. Phân trang và tải thêm nội dung

Danh mục dài cần cơ chế giúp người dùng và crawler khám phá các trang tiếp theo.

- Có URL riêng cho trang phân trang khi phù hợp.
- Các trang tiếp theo có liên kết HTML crawlable.
- Nội dung sản phẩm không chỉ xuất hiện sau một thao tác không thể truy cập.
- URL trang 2 không canonical về trang 1 một cách máy móc nếu nội dung khác nhau và cần được khám phá.
- Trạng thái phân trang không tạo vòng lặp.
- Các sản phẩm không bị mất khỏi cấu trúc liên kết.

Nếu dùng infinite scroll, cần có URL phân trang hoặc cơ chế tương đương để từng phần nội dung có thể truy cập. Đảm bảo liên kết và nội dung không phụ thuộc hoàn toàn vào sự kiện cuộn mà crawler không thực hiện.

## 13. Template bài viết: mục tiêu và cấu trúc

Trang bài viết cần giúp người đọc hiểu vấn đề, đánh giá độ tin cậy và tìm được câu trả lời hoặc bước tiếp theo.

Các thành phần gợi ý:

1. Breadcrumb hoặc chuyên mục.
2. H1 và phần giới thiệu.
3. Tác giả, người duyệt hoặc chuyên gia khi phù hợp.
4. Ngày xuất bản và ngày cập nhật chính xác.
5. Ảnh đại diện hoặc media hỗ trợ.
6. Mục lục cho nội dung dài.
7. Nội dung chính theo cấu trúc logic.
8. Ví dụ, dữ liệu, hình ảnh và nguồn.
9. Thông tin về phương pháp hoặc giới hạn khi cần.
10. Bài viết liên quan và bước tiếp theo.

Tác giả và reviewer cần liên kết đến hồ sơ thật nếu website công bố hồ sơ. Không tự tạo chuyên môn, chứng chỉ hoặc kinh nghiệm không có bằng chứng. Với chủ đề yêu cầu chuyên môn cao, quy trình review cần phản ánh đúng trách nhiệm.

Chỉ cập nhật ngày khi nội dung có thay đổi thực chất hoặc theo quy trình biên tập đã định. Không thay ngày liên tục chỉ để làm trang trông mới. Nếu hiển thị ngày, đảm bảo dữ liệu có timezone và định dạng nhất quán.

## 14. Quản lý nội dung bài viết trong CMS

Rich text editor cần giúp biên tập viên tạo nội dung có cấu trúc, dễ đọc và có thể kiểm tra.

Các block hữu ích:

- Paragraph và heading.
- Ordered/unordered lists.
- Table có header rõ.
- Image, caption và alt text.
- Video/embed có kiểm soát.
- Quote hoặc callout có ngữ cảnh.
- Code block nếu nội dung cần.
- Citation/source link.
- Related content.
- CTA.

Validation nội dung cần kiểm tra có H1 và nội dung chính; không có heading rỗng hoặc cấp heading nhảy vô lý; link có đích hợp lệ; ảnh có alt text phù hợp khi ảnh truyền tải thông tin; bảng có cấu trúc truy cập được; nội dung không chứa placeholder; nguồn và tuyên bố cần kiểm chứng đã được duyệt.

Không ép mọi bài viết có cùng số heading, số từ hoặc số ảnh. Template cung cấp cấu trúc; biên tập viên cần đáp ứng nhu cầu thực của từng chủ đề.

## 15. Template sản phẩm: mục tiêu và cấu trúc

Trang sản phẩm cần cung cấp thông tin đủ để người dùng đánh giá mặt hàng, hiểu điều kiện mua và đưa ra quyết định.

Các thành phần thường cần:

1. Breadcrumb.
2. Tên sản phẩm và model.
3. Ảnh, video và gallery.
4. Giá, currency và tình trạng còn hàng.
5. Biến thể như kích thước, màu hoặc cấu hình.
6. Mô tả và lợi ích thực tế.
7. Thông số kỹ thuật.
8. Hướng dẫn sử dụng hoặc tài liệu.
9. Vận chuyển, bảo hành và đổi trả.
10. Đánh giá nếu là đánh giá thật và được thu thập hợp lệ.
11. Sản phẩm liên quan hoặc phụ kiện tương thích.
12. CTA mua hàng hoặc liên hệ.

Tên, giá, currency, availability, SKU, GTIN/MPN nếu có và biến thể cần đồng bộ giữa trang, structured data, feed sản phẩm và hệ thống nghiệp vụ. Không để schema hiển thị còn hàng trong khi trang nói hết hàng.

Mô tả cần nêu thông số, điều kiện sử dụng và giới hạn thực tế. Tránh chỉ lặp tên sản phẩm, cụm từ quảng cáo hoặc nội dung nhà cung cấp mà không kiểm tra.

## 16. Quản lý biến thể sản phẩm

Biến thể có thể là màu, kích thước, dung lượng, cấu hình hoặc gói dịch vụ. Quyết định cách biểu diễn URL phụ thuộc vào khác biệt thực tế và hành vi tìm kiếm.

Câu hỏi thiết kế:

- Biến thể có nhu cầu tìm kiếm riêng không?
- Nội dung và thông số có khác đáng kể không?
- Giá và tồn kho có độc lập không?
- Người dùng cần chia sẻ một biến thể cụ thể không?
- Có cần URL riêng cho từng biến thể không?
- URL tham số hay path phù hợp hơn với kiến trúc?

Các mô hình có thể dùng:

- Một URL sản phẩm với lựa chọn biến thể trong trang.
- URL riêng cho biến thể có giá trị độc lập.
- URL tham số để giữ trạng thái lựa chọn nhưng canonical về sản phẩm đại diện khi phù hợp.

Không có một mô hình đúng cho mọi catalog. Cần tránh tạo hàng trăm URL gần như giống nhau mà không có giá trị tìm kiếm độc lập.

Khi có URL riêng, mỗi URL cần hiển thị đúng biến thể, ảnh, giá, availability và dữ liệu có cấu trúc tương ứng. Liên kết nội bộ và sitemap phải tuân theo chiến lược canonical đã chọn.

## 17. Template địa điểm: mục tiêu và cấu trúc

Trang địa điểm giúp người dùng xác định cơ sở có thật, dịch vụ tại đó và cách liên hệ hoặc đến nơi.

Các thành phần:

1. Tên cơ sở.
2. Địa chỉ đầy đủ và thông tin khu vực.
3. Số điện thoại hoặc phương thức liên hệ.
4. Giờ hoạt động và ngày đặc biệt.
5. Dịch vụ hoặc sản phẩm có tại cơ sở.
6. Ảnh thật và mô tả địa điểm.
7. Bản đồ hoặc hướng dẫn đường đi.
8. Khu vực phục vụ nếu là doanh nghiệp dịch vụ.
9. Cách đặt lịch hoặc liên hệ.
10. Thông tin đỗ xe, tiếp cận hoặc tiện ích nếu có.

Chỉ tạo trang riêng khi có cơ sở, đội ngũ hoặc phạm vi dịch vụ thực tế và thông tin hữu ích khác biệt. Không sinh hàng loạt trang thay tên phường/xã nhưng cùng nội dung để nhắm mọi biến thể địa danh.

Đồng bộ địa chỉ, số điện thoại, giờ hoạt động và trạng thái cơ sở giữa website, hồ sơ doanh nghiệp và hệ thống vận hành. Khi đóng cửa hoặc đổi địa chỉ, cần cập nhật nội dung, schema, redirect hoặc trạng thái trang theo tình huống.

## 18. Tránh doorway pages và trang địa phương mỏng

Trang địa điểm hoặc trang khu vực chỉ có ích khi đáp ứng một nhu cầu thực.

Dấu hiệu trang kém giá trị:

- Hàng trăm URL chỉ thay tên thành phố.
- Không có địa chỉ, đội ngũ, dịch vụ hoặc bằng chứng hoạt động tại khu vực.
- Nội dung gần như giống hệt nhau.
- CTA dẫn tất cả về một địa chỉ không liên quan.
- Trang được tạo chỉ để chuyển người dùng đến một trang khác.

Cách thiết kế tốt hơn:

- Chỉ tạo trang cho cơ sở hoặc khu vực thực sự phục vụ.
- Cung cấp thông tin riêng có thể xác minh.
- Nêu rõ phạm vi phục vụ và điều kiện.
- Hiển thị phương thức liên hệ phù hợp.
- Hợp nhất trang không có nội dung hoặc giá trị riêng.
- Không dùng tên địa danh để tạo nội dung không đúng sự thật.

## 19. Thiết kế breadcrumb và phân cấp nội dung

Breadcrumb giúp người dùng hiểu vị trí hiện tại và quay về cấp cao hơn.

- Cấu trúc phản ánh taxonomy thực tế.
- Mỗi breadcrumb có link đến URL hợp lệ.
- Trang hiện tại được thể hiện rõ.
- Không tạo đường dẫn chỉ dựa trên slug nếu quan hệ cha-con khác.
- Breadcrumb desktop/mobile nhất quán.
- Structured data BreadcrumbList khớp với breadcrumb hiển thị.

Nếu một sản phẩm nằm trong nhiều danh mục, chọn một đường dẫn chính nhất quán hoặc quy tắc breadcrumb theo ngữ cảnh. Không để cùng một URL tạo nhiều breadcrumb mâu thuẫn trong các lần render.

## 20. Thiết kế internal linking theo từng template

Template có thể tự động tạo liên kết hữu ích nếu quan hệ nội dung được quản lý đúng.

| Loại trang | Liên kết phù hợp |
|---|---|
| Danh mục | Danh mục cha/con, hướng dẫn lựa chọn, sản phẩm tiêu biểu, danh mục liên quan |
| Bài viết | Bài nền tảng, bài chuyên sâu, danh mục/sản phẩm liên quan, nguồn đáng tin |
| Sản phẩm | Danh mục, phụ kiện tương thích, hướng dẫn sử dụng, chính sách và hỗ trợ |
| Địa điểm | Khu vực/chi nhánh liên quan, dịch vụ tại cơ sở, hướng dẫn đặt lịch |

Related content nên dựa trên chủ đề, quan hệ sản phẩm, khu vực hoặc nhiệm vụ người dùng. Tránh danh sách link ngẫu nhiên hoặc anchor text lặp lại máy móc. Không sinh liên kết chỉ để tăng số lượng.

## 21. Chọn structured data phù hợp với loại trang

Structured data giúp mô tả thực thể và nội dung theo định dạng máy có thể hiểu. Nó không thay thế nội dung hiển thị và không bảo đảm kết quả nâng cao.

| Loại trang | Loại dữ liệu có thể phù hợp |
|---|---|
| Danh mục | BreadcrumbList; ItemList khi nội dung và cách triển khai phù hợp |
| Bài viết | Article, BlogPosting hoặc NewsArticle theo bản chất |
| Sản phẩm | Product, Offer và dữ liệu biến thể theo hướng dẫn hiện hành |
| Địa điểm | LocalBusiness hoặc subtype phù hợp; PostalAddress, OpeningHoursSpecification |

Nguyên tắc chung:

- Markup phản ánh nội dung người dùng nhìn thấy.
- Không khai báo thuộc tính không có dữ liệu.
- Không tự tạo đánh giá hoặc rating.
- Giá và availability phải đồng bộ.
- URL, image và ID phải nhất quán.
- Structured data phải hợp lệ theo schema và chính sách của Google.
- Không thêm nhiều loại schema chỉ vì muốn có rich result.

Dùng Schema Markup Validator để kiểm tra cú pháp và Rich Results Test để xem các loại kết quả nâng cao được hỗ trợ. Kiểm tra thêm báo cáo phù hợp trong Search Console sau khi triển khai.

## 22. Quản lý hình ảnh và media trong CMS

Media là một phần của nội dung và trải nghiệm, không chỉ là tệp đính kèm.

Trường ảnh có thể gồm file hoặc asset ID, alt text, caption, credit/licence, kích thước và tỷ lệ, focal point nếu CMS hỗ trợ crop, ngôn ngữ hoặc thị trường nếu cần.

Alt text mô tả chức năng hoặc thông tin của ảnh trong ngữ cảnh. Ảnh trang trí có thể dùng alt rỗng theo chuẩn accessibility. Không nhồi từ khóa vào alt text và không dùng tên file làm nội dung thay thế.

Tối ưu media:

- Sinh kích thước responsive.
- Dùng định dạng phù hợp.
- Không tải ảnh lớn hơn kích thước hiển thị nhiều lần.
- Giữ kích thước để tránh layout shift.
- Lazy-load ảnh ngoài vùng nhìn đầu tiên khi phù hợp.
- Không lazy-load ảnh hero quan trọng theo cách làm chậm LCP.
- Kiểm tra CDN, cache và URL sau migration.

## 23. Quy tắc indexability theo loại trang

Không phải mọi URL CMS tạo ra đều cần được index.

Trang thường có thể index khi có nội dung hữu ích và mục đích rõ, là URL canonical, trả trạng thái HTTP phù hợp, không có noindex ngoài ý muốn, có thể được khám phá qua sitemap hoặc internal links và không phải bản sao hoặc trang lọc vô giá trị.

Trang thường cần xem xét không index hoặc hợp nhất:

- Trang preview/staging.
- Trang kết quả tìm kiếm nội bộ.
- URL session hoặc tracking.
- Bộ lọc tạo bản sao không có nhu cầu độc lập.
- Trang rỗng, hết hàng lâu dài không có nội dung thay thế hoặc giá trị riêng.
- Bản in hoặc biến thể giao diện trùng lặp.

Không áp dụng một rule cho mọi loại. Một trang sản phẩm hết hàng vẫn có thể hữu ích nếu sản phẩm sẽ quay lại, có thông tin và lựa chọn thay thế. Một trang danh mục có ít sản phẩm vẫn có thể phục vụ nhu cầu cụ thể. Quyết định indexability cần xét mục đích, nội dung và trải nghiệm thay vì chỉ dựa trên số lượng item.

## 24. Thiết kế canonical và xử lý bản sao

Canonical giúp chỉ ra URL đại diện trong các trường hợp có nhiều URL tương tự hoặc trùng nội dung. Đây là tín hiệu, không phải lệnh tuyệt đối.

Quy tắc template:

- Trang nội dung độc lập thường có canonical tự tham chiếu phù hợp.
- URL tham số không tạo nội dung độc lập có thể canonical về URL đại diện.
- Biến thể sản phẩm cần quy tắc theo mức độ độc lập.
- Trang phân trang không tự động canonical tất cả về trang đầu.
- URL redirect không nên là canonical đích.
- Sitemap và internal links nên ưu tiên URL canonical.

Kiểm tra canonical là URL tuyệt đối; đích truy cập được và trả 200; không có chuỗi canonical mâu thuẫn; canonical HTML và HTTP header không xung đột. Không canonical các trang có nội dung hoặc ý định khác nhau về một URL chung chỉ để giảm số URL.

## 25. Kiểm soát render và HTML có thể crawl

Template phải cung cấp nội dung và liên kết cần thiết trong trạng thái crawler có thể xử lý.

Kiểm tra HTML:

- Title, meta description và canonical được render đúng.
- H1 và nội dung chính xuất hiện.
- Link điều hướng dùng phần tử liên kết có `href` hợp lệ.
- Ảnh có URL và thuộc tính cần thiết.
- Nội dung không phụ thuộc vào click hoặc đăng nhập không cần thiết.
- API không làm trang rỗng khi lỗi.
- Không có nhiều bản H1/heading do component lặp ngoài ý muốn.

SSR hoặc prerender có thể giúp nội dung chính xuất hiện sớm, nhưng điều quan trọng là kết quả cuối cùng có thể truy cập và render đúng. Với ứng dụng JavaScript, kiểm tra cả HTML ban đầu, rendered HTML, console và network requests.

Ví dụ một liên kết HTML rõ ràng:

~~~html
<a href="/san-pham/may-pha-ca-phe-model-a/">Xem sản phẩm</a>
~~~

Một nút chỉ có JavaScript handler mà không có URL liên kết có thể không cung cấp đường dẫn khám phá tương đương cho crawler.

## 26. Thiết kế component dùng chung mà không làm mất khác biệt

Tái sử dụng component giúp giảm chi phí phát triển và bảo trì. Tuy nhiên, component chung cần nhận dữ liệu và quy tắc phù hợp với ngữ cảnh.

Component có thể dùng chung: breadcrumb, SEO metadata renderer, image gallery, related content, CTA, review summary, location/contact block khi đúng ngữ nghĩa và pagination.

Component cần cấu hình theo template: heading và nội dung giới thiệu; product card so với article card; price/availability so với author/date; local contact details so với shipping details; schema mapping và internal link modules.

Một component dùng chung không nên buộc trang bài viết hiển thị giá sản phẩm hoặc trang địa điểm hiển thị trường tác giả. Tái sử dụng giao diện khi hành vi giống nhau; giữ content model và semantic markup riêng khi ý nghĩa khác nhau.

## 27. Xây dựng workflow biên tập và quyền kiểm soát

CMS cần giúp người tạo nội dung hiểu trường nào bắt buộc, dữ liệu lấy từ đâu và ai phải duyệt.

Workflow mẫu:

1. Draft.
2. Content review.
3. Subject-matter review khi cần.
4. SEO review.
5. Legal/product review nếu có tuyên bố hoặc thông tin nghiệp vụ.
6. QA preview.
7. Scheduled/published.
8. Monitoring và cập nhật.

Quyền theo vai trò:

- Biên tập viên sửa nội dung trong phạm vi được phép.
- SEO lead quản lý quy tắc metadata và indexability.
- Product/PIM quản lý dữ liệu sản phẩm gốc.
- Operations quản lý giá, tồn kho và giờ hoạt động.
- Developer quản lý template và logic render.
- Approver duyệt những trường có rủi ro cao.

Không nên để một biên tập viên có thể thay canonical, robots và schema bất kỳ mà không có validation hoặc audit log.

## 28. Validation và quy tắc chất lượng dữ liệu

CMS nên phát hiện lỗi trước khi xuất bản thay vì để lỗi lan rộng trên hàng nghìn URL.

Validation bắt buộc có thể gồm:

- Slug không trùng trong phạm vi URL.
- Title không rỗng và có fallback hợp lệ.
- URL canonical hợp lệ.
- Trường ngày đúng định dạng.
- Giá là số và có currency.
- Availability thuộc tập giá trị cho phép.
- Địa chỉ có trường cần thiết theo loại cơ sở.
- Giờ hoạt động có cấu trúc nhất quán.
- Ảnh có asset hợp lệ.
- Reference đến tác giả/danh mục tồn tại.

Validation cảnh báo có thể phát hiện title hoặc meta description trùng; bài viết thiếu tác giả hoặc nguồn khi chủ đề yêu cầu; sản phẩm thiếu ảnh hoặc thông số quan trọng; địa điểm thiếu giờ hoặc thông tin liên hệ; danh mục có quá ít nội dung giới thiệu; trang không có internal links.

Không biến mọi cảnh báo thành lỗi chặn xuất bản. Phân biệt trường bắt buộc vì tính chính xác, trường cần theo nghiệp vụ và gợi ý biên tập.

## 29. Quản lý trang rỗng, mỏng và hết hàng

Template phải có hành vi rõ khi dữ liệu chưa đầy đủ hoặc không còn tồn tại.

### Trang danh mục rỗng

Kiểm tra có nội dung hướng dẫn hoặc lựa chọn thay thế hữu ích không, có nên giữ URL để phục vụ nhu cầu tương lai không, có phải lỗi đồng bộ dữ liệu không và có thể hợp nhất với danh mục khác không.

### Bài viết thiếu nội dung

Không xuất bản chỉ vì có title và vài câu mô tả. Có thể lưu draft hoặc noindex nội bộ đến khi đạt yêu cầu biên tập. Không dùng template để tự tạo hàng loạt trang mỏng.

### Sản phẩm hết hàng

Hiển thị trạng thái chính xác, thời gian dự kiến nếu có cơ sở, lựa chọn thay thế và thông tin hỗ trợ. Giữ trang nếu còn hữu ích hoặc có nhu cầu; cân nhắc hợp nhất/redirect khi sản phẩm ngừng vĩnh viễn và có trang thay thế phù hợp.

### Địa điểm đóng cửa

Thông báo trạng thái và ngày đóng cửa. Nếu có chi nhánh thay thế, cung cấp đường dẫn phù hợp. Không giữ thông tin giờ hoạt động cũ hoặc redirect mọi địa điểm đã đóng về trang chủ.

## 30. Tối ưu template cho thị trường và ngôn ngữ

Một template dùng cho nhiều thị trường cần hỗ trợ khác biệt thực tế về ngôn ngữ, giá, đơn vị, chính sách và dịch vụ.

Các trường có thể cần bản địa hóa:

- Tên và mô tả.
- Currency và định dạng giá.
- Đơn vị đo.
- Địa chỉ và định dạng số điện thoại.
- Giờ hoạt động và timezone.
- Phí giao hàng, thuế và đổi trả.
- Availability theo thị trường.
- CTA và phương thức thanh toán.
- Hình ảnh và ví dụ phù hợp văn hóa.

Tên pháp lý, địa chỉ, mã sản phẩm và chứng nhận cần được giữ đúng. Những trường mô tả có thể dịch nhưng phải được người có năng lực kiểm tra.

Mỗi phiên bản ngôn ngữ/thị trường cần URL riêng phù hợp, canonical đúng phiên bản và khai báo hreflang nhất quán khi các trang thực sự tương đương. Không dùng hreflang để che nội dung không phù hợp giữa các thị trường.

## 31. Thiết kế template cho khả năng mở rộng

CMS có thể tăng nhanh số URL khi thêm sản phẩm, danh mục, bài viết và chi nhánh. Template cần hỗ trợ tăng quy mô mà không làm giảm chất lượng.

Các nguyên tắc:

- Component có trách nhiệm rõ.
- Content model có version.
- Quy tắc URL và metadata được kiểm soát tập trung.
- Trường dữ liệu có nguồn gốc.
- Có API hoặc export để kiểm tra hàng loạt.
- Có audit log cho thay đổi nhạy cảm.
- Có quy trình migration schema.
- Có cơ chế preview theo role và market.
- Có kiểm thử cho template trước rollout.

Kết hợp facet, tag, search query, location và biến thể có thể tạo số lượng URL khổng lồ. Hãy xác định URL nào có nhu cầu độc lập và giới hạn các kết hợp còn lại. Tính mở rộng phải đi cùng khả năng kiểm soát crawl và chất lượng nội dung.

## 32. Ví dụ content model và template pseudocode

Ví dụ dưới đây minh họa cách tách dữ liệu CMS khỏi quy tắc render. Đây không phải cấu hình bắt buộc cho một nền tảng cụ thể.

### Model danh mục

~~~yaml
type: Category
fields:
  name: required_string
  slug: unique_slug
  description: rich_text
  parent: optional_reference
  child_categories: reference_list
  featured_products: product_reference_list
  buying_guide: optional_article_reference
  seo_title: optional_string
  meta_description: optional_string
  index_policy: enum
~~~

### Model bài viết

~~~yaml
type: Article
fields:
  title: required_string
  slug: unique_slug
  body: structured_rich_text
  author: required_reference
  reviewer: optional_reference
  published_at: datetime
  updated_at: optional_datetime
  sources: reference_list
  related_articles: reference_list
  seo_title: optional_string
  meta_description: optional_string
~~~

### Model sản phẩm

~~~yaml
type: Product
fields:
  name: required_string
  slug: unique_slug
  sku: required_string
  brand: reference
  price: decimal
  currency: currency_code
  availability: enum
  images: asset_list
  variants: product_variant_list
  specifications: attribute_list
  shipping_policy: reference
  return_policy: reference
~~~

### Model địa điểm

~~~yaml
type: Location
fields:
  name: required_string
  slug: unique_slug
  address: structured_address
  phone: optional_phone
  geo: optional_coordinates
  opening_hours: schedule
  services: service_list
  service_area: optional_area_list
  photos: asset_list
  status: enum
~~~

### Pseudocode render SEO metadata

~~~text
function buildSeoMetadata(page):
    title = page.seoTitle
        ?? templateTitleFor(page)
    description = page.metaDescription
        ?? approvedDescriptionFallback(page)
    canonical = canonicalPolicyFor(page)

    return {
        title: cleanEmptyTokens(title),
        description: cleanEmptyTokens(description),
        canonical: validateCanonical(canonical),
        robots: indexPolicyFor(page)
    }
~~~

Nếu trường bắt buộc thiếu hoặc canonical không hợp lệ, hệ thống cần báo lỗi hoặc đưa trang vào trạng thái cần review. Không nên âm thầm sinh metadata từ những trường không liên quan.

## 33. Kiểm thử template trước khi phát hành

Kiểm thử một URL mẫu không đủ để xác nhận template hoạt động với mọi dữ liệu.

Với mỗi template, chọn bộ dữ liệu gồm:

- Trang có dữ liệu đầy đủ.
- Trang thiếu trường tùy chọn.
- Tên rất dài.
- Nội dung có ký tự đặc biệt/tiếng Việt.
- Giá trị bằng 0 hoặc giá chưa xác định nếu hợp lệ về nghiệp vụ.
- Sản phẩm hết hàng hoặc có nhiều biến thể.
- Địa điểm đóng cửa/ngày lễ.
- Bài viết chưa có ngày cập nhật.
- URL có tham số và phân trang.

Các lớp kiểm thử:

1. Content model validation.
2. Unit test cho metadata/URL rules.
3. Component rendering.
4. Crawl và HTML inspection.
5. Structured data validation.
6. Accessibility và mobile.
7. Performance.
8. Analytics events.
9. Regression trên template hiện hữu.

Chạy crawler hoặc script kiểm tra trên một mẫu đại diện và truy vấn toàn bộ dữ liệu để phát hiện title trùng, canonical sai, noindex ngoài ý muốn, link lỗi và trường rỗng. Báo cáo cần cho biết số URL đã kiểm tra và tỷ lệ lỗi.

## 34. Theo dõi template sau khi xuất bản

Template có thể hoạt động tốt ở staging nhưng phát sinh lỗi khi dữ liệu thật tăng hoặc một hệ thống tích hợp thay đổi.

### Chỉ số kỹ thuật

- HTTP status và 5xx.
- Crawl discovery và crawl response.
- URL indexability theo template.
- Canonical được khai báo và được chọn.
- Redirect và broken links.
- JavaScript/render errors.
- Core Web Vitals theo nhóm URL.

### Chỉ số tìm kiếm

- Clicks và impressions theo template.
- Query coverage và query mix.
- CTR và vị trí theo nhóm truy vấn.
- Landing pages có biến động.
- Branded/non-branded nếu phù hợp.

### Chỉ số người dùng/kinh doanh

- Conversion rate.
- Qualified leads hoặc đơn hàng.
- Form/checkout errors.
- Tỷ lệ hết hàng.
- Hành động gọi/đặt lịch trên trang địa điểm.

Ghi version, ngày deploy, danh sách template và cohort URL. Khi có biến động, so sánh nhóm dùng phiên bản mới với nhóm chưa cập nhật nếu thiết kế cho phép.

## 35. Các lỗi thiết kế template thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Một template cho mọi loại trang | Thiếu trường và sai ngữ nghĩa | Tách content model theo loại |
| Title tự động giống nhau | Trang khó phân biệt trên SERP | Dùng dữ liệu riêng và fallback có kiểm tra |
| Meta description chỉ thay tên | Nội dung lặp và ít giá trị | Mô tả lợi ích/nội dung thực tế |
| Tạo nhiều trang địa phương giả | Trang mỏng hoặc doorway | Chỉ tạo trang có cơ sở thực |
| Mọi filter URL đều index | Crawl waste và bản sao | Phân loại URL và index policy |
| Canonical tất cả trang về trang đầu | Mất đại diện cho nội dung khác nhau | Canonical theo mục đích từng URL |
| Phân trang chỉ tải bằng JS | Khó khám phá nội dung tiếp | Cung cấp URL/link phân trang |
| Sản phẩm thiếu giá/tồn kho chính xác | Sai trải nghiệm và schema | Đồng bộ PIM/ERP |
| Địa điểm có giờ cũ | Người dùng đến sai thời điểm | Nguồn dữ liệu và workflow cập nhật |
| Schema tự sinh không khớp trang | Dữ liệu có cấu trúc sai | Sinh từ dữ liệu đã kiểm chứng |
| Component dùng chung không có ngữ cảnh | Nội dung sai loại | Cấu hình theo template |
| Không có preview/QA | Lỗi hàng loạt sau publish | Validation và test trước phát hành |
| Không có version/audit log | Khó tìm nguyên nhân | Ghi lịch sử thay đổi |

## 36. Checklist thiết kế template

### Mục tiêu và content model

- [ ] Xác định search intent và nhiệm vụ người dùng.
- [ ] Có content model riêng cho danh mục, bài viết, sản phẩm và địa điểm.
- [ ] Trường dữ liệu có kiểu, nguồn và validation.
- [ ] Phân biệt trường bắt buộc, tùy chọn và được sinh tự động.
- [ ] Có quy tắc localization khi phục vụ nhiều thị trường.

### SEO và kiến trúc

- [ ] URL/slug ổn định và có quy tắc.
- [ ] Title và meta description có fallback an toàn.
- [ ] Heading phản ánh cấu trúc nội dung.
- [ ] Canonical và robots có policy rõ.
- [ ] Sitemap chỉ chứa URL phù hợp.
- [ ] Filter, sorting và pagination được kiểm soát.
- [ ] Internal links và breadcrumb hoạt động.
- [ ] Structured data đúng loại và dữ liệu hiển thị.

### Trải nghiệm và dữ liệu

- [ ] Nội dung chính hiển thị và dễ đọc trên mobile.
- [ ] Hình ảnh có kích thước và alt phù hợp.
- [ ] Giá, tồn kho, địa chỉ và giờ hoạt động đồng bộ.
- [ ] Form, CTA và chức năng chính hoạt động.
- [ ] Accessibility và performance được kiểm tra.

### Workflow và QA

- [ ] Có người tạo, reviewer và approver.
- [ ] Có preview và validation trước publish.
- [ ] Có audit log và version.
- [ ] Có test dữ liệu thiếu, dài và ngoại lệ.
- [ ] Có crawl/HTML/schema QA.
- [ ] Có monitoring sau deploy.
- [ ] Có owner cho lỗi template diện rộng.

## 37. Tài liệu tham khảo và nguyên tắc cập nhật

Khi triển khai CMS và template, đối chiếu tài liệu chính thức hiện hành:

- Google Search Central, SEO Starter Guide: https://developers.google.com/search/docs/fundamentals/seo-starter-guide
- Google Search Central, Ecommerce site structure: https://developers.google.com/search/docs/specialty/ecommerce/designing-a-url-structure-for-ecommerce-sites
- Google Search Central, Pagination and incremental page loading: https://developers.google.com/search/docs/specialty/ecommerce/pagination-and-incremental-page-loading
- Google Search Central, Canonicalization: https://developers.google.com/search/docs/crawling-indexing/canonicalization
- Google Search Central, Robots.txt introduction: https://developers.google.com/search/docs/crawling-indexing/robots/intro
- Google Search Central, Title links: https://developers.google.com/search/docs/appearance/title-link
- Google Search Central, Snippets: https://developers.google.com/search/docs/appearance/snippet
- Google Search Central, Structured data introduction: https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data
- Google Search Central, Product structured data: https://developers.google.com/search/docs/appearance/structured-data/product
- Google Search Central, Local business structured data: https://developers.google.com/search/docs/appearance/structured-data/local-business
- Google Search Central, Article structured data: https://developers.google.com/search/docs/appearance/structured-data/article

Các nguyên tắc cần nhớ:

- Thiết kế template theo nhiệm vụ và search intent của từng loại trang.
- Tách content model theo ngữ nghĩa; tái sử dụng component có kiểm soát.
- Metadata tự động phải có dữ liệu nguồn và fallback an toàn.
- URL, canonical, robots, sitemap và internal links phải nhất quán.
- Bộ lọc, sắp xếp và phân trang cần được thiết kế để tránh URL vô hạn.
- Structured data phải khớp dữ liệu thực và nội dung hiển thị.
- Trang địa điểm phải đại diện cho cơ sở hoặc dịch vụ thực, không tạo doorway pages.
- Giá, tồn kho, giờ hoạt động và dữ liệu nghiệp vụ cần có source of truth.
- CMS cần validation, workflow, version và audit log.
- Kiểm thử nhiều trường hợp dữ liệu và theo dõi template sau khi xuất bản.

## Kết luận

Thiết kế template SEO trong CMS là việc kết hợp content model, trải nghiệm, kiến trúc URL và quy tắc kỹ thuật. Danh mục cần hỗ trợ khám phá và lựa chọn; bài viết cần truyền đạt thông tin có cấu trúc và đáng tin; sản phẩm cần dữ liệu mua hàng chính xác; địa điểm cần thông tin cơ sở thực tế và hữu ích. Mỗi loại trang cần trường dữ liệu, metadata, internal links và structured data phù hợp với mục đích riêng.

Hãy bắt đầu từ nhiệm vụ người dùng, xây dựng content model rõ nguồn và validation, sau đó mới thiết kế component và quy tắc render. Kiểm soát URL tham số, canonical, robots, phân trang và nội dung địa phương để tránh tạo bản sao hoặc trang mỏng. Cuối cùng, kiểm thử trên nhiều mẫu dữ liệu, xác minh HTML và dữ liệu có cấu trúc, rồi theo dõi hiệu suất theo template sau khi phát hành. Một CMS tốt giúp xuất bản nhanh hơn mà vẫn giữ được chất lượng, tính chính xác và khả năng kiểm soát ở quy mô lớn.

