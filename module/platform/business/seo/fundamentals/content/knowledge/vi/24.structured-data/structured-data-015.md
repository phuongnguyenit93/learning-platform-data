# Phân biệt từ vựng Schema.org với những loại kết quả mà Google còn hỗ trợ

Schema.org và các loại kết quả tìm kiếm nâng cao của Google có liên quan chặt chẽ, nhưng chúng không phải là một danh sách giống nhau. Schema.org cung cấp một **từ vựng chung** để mô tả thực thể, thuộc tính và mối quan hệ trong nội dung web. Google chỉ sử dụng một phần dữ liệu có cấu trúc đó cho những tính năng tìm kiếm cụ thể, theo tài liệu, điều kiện và chính sách riêng của từng tính năng.

Vì vậy, việc một loại dữ liệu tồn tại trong Schema.org không có nghĩa Google sẽ tạo rich result cho loại đó. Một trang có thể dùng đúng kiểu và thuộc tính Schema.org, được validator xác nhận hợp lệ, nhưng vẫn không đủ điều kiện cho một tính năng của Google. Ngược lại, một kiểu dữ liệu có thể giúp công cụ hiểu thực thể hoặc hỗ trợ hệ sinh thái khác mà không tạo ra phần hiển thị đặc biệt trên trang kết quả Google Search.

Bài học này phân biệt ba lớp cần đánh giá độc lập:

1. **Từ vựng:** Schema.org có định nghĩa type, property và quan hệ cần dùng hay không?
2. **Hỗ trợ tính năng:** Google có tài liệu hỗ trợ loại dữ liệu đó cho Search feature cụ thể hay không?
3. **Kết quả thực tế:** Trang có đáp ứng yêu cầu kỹ thuật, nội dung, chất lượng và điều kiện hiển thị hay Google có chọn hiển thị hay không?

Đây là kiến thức nền để lựa chọn structured data đúng mục tiêu, tránh triển khai theo danh sách schema cũ hoặc kỳ vọng rằng cứ thêm nhiều markup thì kết quả tìm kiếm sẽ phong phú hơn.

## 1. Schema.org là gì?

Schema.org là một dự án cộng đồng duy trì bộ từ vựng dùng chung để mô tả dữ liệu trên web. Bộ từ vựng này được sử dụng bởi nhiều công cụ tìm kiếm, nền tảng và ứng dụng để hiểu nội dung có cấu trúc hơn.

Một trang HTML thông thường cho trình duyệt biết cách hiển thị văn bản, liên kết, hình ảnh và các thành phần giao diện. Tuy nhiên, bản thân thẻ HTML không phải lúc nào cũng diễn đạt rõ ý nghĩa của dữ liệu. Một chuỗi chữ có thể là tên người, tên phim, tên sản phẩm hoặc tên địa điểm. Schema.org bổ sung ngữ nghĩa để máy có thể nhận diện những khái niệm đó.

Ví dụ:

- Một tên có thể mô tả một Person.
- Một địa chỉ có thể thuộc về LocalBusiness.
- Một mức giá có thể là price của Offer.
- Một bài hướng dẫn có thể được mô tả như Article hoặc một loại CreativeWork phù hợp.
- Một video có thể được mô tả bằng VideoObject.

Schema.org định nghĩa nhiều loại thực thể, thuộc tính, kiểu dữ liệu và giá trị liệt kê. Các type được tổ chức thành hệ phân cấp. Một type cụ thể có thể kế thừa thuộc tính từ type cha và liên kết với các type khác.

### Schema.org không phải là một giao diện tìm kiếm

Schema.org không quy định Google phải hiển thị một card, carousel, ngôi sao đánh giá hoặc bảng thông tin cụ thể. Nó mô tả ý nghĩa dữ liệu theo một hệ từ vựng chung. Mỗi công cụ tiêu thụ dữ liệu có thể chọn những type và property phù hợp với sản phẩm của mình.

Do đó, cần tách câu hỏi “đánh dấu dữ liệu này bằng Schema.org thế nào?” khỏi câu hỏi “Google có tính năng kết quả tìm kiếm nào sử dụng dữ liệu này?”.

## 2. Từ vựng, type, property và quan hệ

Một mô hình Schema.org thường gồm các thành phần sau:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| Vocabulary | Bộ thuật ngữ dùng chung | Schema.org |
| Type | Loại thực thể hoặc nội dung | Product, Person, Article, Event |
| Property | Thuộc tính mô tả type hoặc quan hệ đến thực thể khác | name, image, author, offers |
| Value | Giá trị của property | Tên, số, ngày, URL hoặc một thực thể lồng |
| Data type | Kiểu dữ liệu của giá trị | Text, URL, Number, Date |
| Enumeration | Tập giá trị được định nghĩa trước | ItemAvailability, EventStatusType |
| Relationship | Quan hệ giữa các thực thể | Article có author; Product có Offer |

### Type

Type trả lời câu hỏi “đây là loại đối tượng nào?”. Ví dụ, Product mô tả một sản phẩm; Organization mô tả tổ chức; Person mô tả con người; Article mô tả một bài viết.

### Property

Property trả lời câu hỏi “đối tượng có đặc điểm gì hoặc liên quan đến đối tượng nào?”. Ví dụ:

- Product có name, image, brand và offers.
- Article có headline, author, datePublished và image.
- Event có startDate, endDate, location và eventStatus.
- Organization có name, url, logo và contactPoint.

Property có thể chứa văn bản, số, URL, ngày hoặc một thực thể có cấu trúc riêng. Chẳng hạn author của Article có thể là một Person hoặc Organization thay vì chỉ là một chuỗi tên.

### Type hierarchy

Các type được sắp xếp theo quan hệ tổng quát và cụ thể. Thing là type tổng quát ở gốc của nhiều loại thực thể. Một số type cụ thể kế thừa thuộc tính từ type cha. Ví dụ LocalBusiness có quan hệ với Place và Organization.

Kế thừa giúp mô tả ngữ nghĩa nhất quán. Tuy nhiên, việc một type con kế thừa property từ type cha không tự động làm type con đủ điều kiện cho một rich result của Google. Điều kiện của Google được quy định theo từng tính năng.

## 3. Schema.org là từ vựng, JSON-LD là định dạng

Một lỗi khái niệm thường gặp là gọi JSON-LD là một loại schema. Thực tế, Schema.org và JSON-LD giải quyết hai vấn đề khác nhau:

- Schema.org cung cấp các thuật ngữ và ý nghĩa để mô tả dữ liệu.
- JSON-LD là một định dạng biểu diễn dữ liệu có liên kết bằng JSON.

Google cũng hỗ trợ Microdata và RDFa cho structured data. Trong hướng dẫn chung của Google Search, JSON-LD được khuyến nghị; Microdata và RDFa cũng là các định dạng được hỗ trợ.

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Schema.org | Từ vựng/ngữ nghĩa | Product, Offer, price, availability |
| JSON-LD | Định dạng biểu diễn | Một đối tượng JSON trong script application/ld+json |
| Microdata | Cách gắn dữ liệu vào HTML bằng thuộc tính | itemscope, itemtype, itemprop |
| RDFa | Cách gắn dữ liệu có ngữ nghĩa vào HTML | vocab, typeof, property |

Cùng một nội dung Product có thể được biểu diễn bằng JSON-LD, Microdata hoặc RDFa. Nếu mô hình dữ liệu và giá trị giống nhau, định dạng khác nhau không làm thay đổi ý nghĩa của type và property.

### Ví dụ JSON-LD

~~~json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy lọc nước Model A",
  "image": "https://example.com/images/model-a.jpg",
  "brand": {
    "@type": "Brand",
    "name": "Example"
  }
}
~~~

Trong ví dụ:

- @context xác định từ vựng được sử dụng.
- @type cho biết thực thể là Product.
- name và image là các property.
- brand là một thực thể lồng kiểu Brand.

Đây là ví dụ mô tả ngữ nghĩa cơ bản. Nó chưa phải một triển khai hoàn chỉnh cho Product rich result của Google, vì từng tính năng có thể yêu cầu thêm property và điều kiện riêng.

## 4. Google hỗ trợ một tập con có mục đích

Google có tài liệu riêng liệt kê các loại structured data có thể được dùng trong những tính năng tìm kiếm. Danh sách này nhỏ hơn và có mục tiêu khác với toàn bộ Schema.org.

Một số type Schema.org tồn tại để mô tả dữ liệu cho nhiều ứng dụng. Google có thể đọc hoặc hiểu một số dữ liệu nhưng không có rich result chuyên biệt cho mọi type. Google cũng có thể thay đổi, giới hạn hoặc ngừng hỗ trợ một tính năng khi giao diện tìm kiếm thay đổi.

Vì vậy:

- Không dùng toàn bộ danh sách type Schema.org làm danh sách rich result.
- Không lấy một bài hướng dẫn cũ làm nguồn duy nhất về khả năng hỗ trợ của Google.
- Kiểm tra Search Gallery và tài liệu chi tiết của tính năng trước khi triển khai.
- Kiểm tra ngày cập nhật và thông báo ngừng hỗ trợ.
- Phân biệt Google Search, Google Images, Google Dataset Search và các sản phẩm khác của Google.

### Ba phạm vi cần phân biệt

| Phạm vi | Câu hỏi | Ví dụ |
|---|---|---|
| Schema.org vocabulary | Có thể mô tả thực thể bằng type nào? | MedicalEntity, Book, Product, Person |
| Google Search feature | Google có tính năng Search nào dùng markup này? | Product rich result, Breadcrumb, Article |
| Sản phẩm Google khác | Markup có thể dùng trong sản phẩm khác không? | Dataset Search, Google Images metadata |

Một type có thể hữu ích trong phạm vi Schema.org hoặc một sản phẩm khác mà không tạo rich result trong kết quả web thông thường.

## 5. Phân biệt hợp lệ theo Schema.org và đủ điều kiện theo Google

Đây là điểm cốt lõi của bài học.

Một validator Schema.org kiểm tra markup theo từ vựng và mô hình dữ liệu Schema.org. Nó có thể giúp phát hiện type hoặc property không tồn tại, lỗi cấu trúc hoặc cách dùng dữ liệu không đúng kỳ vọng của vocabulary.

Rich Results Test tập trung vào các loại kết quả nâng cao mà Google hỗ trợ. Công cụ này kiểm tra những yêu cầu kỹ thuật và property cần thiết của các tính năng được hỗ trợ. Một type Schema.org không có rich result tương ứng có thể không được công cụ này xác nhận như một rich result.

| Tình huống | Schema.org Validator | Rich Results Test | Ý nghĩa |
|---|---|---|---|
| Type và property hợp lệ, Google có feature tương ứng | Có thể hợp lệ | Có thể phát hiện feature | Vẫn phải đáp ứng guideline và điều kiện hiển thị |
| Type hợp lệ nhưng Google không có rich result tương ứng | Có thể hợp lệ | Không có rich result tương ứng để xác nhận | Markup vẫn có thể phục vụ ngữ nghĩa hoặc ứng dụng khác |
| Type có feature nhưng thiếu property bắt buộc | Có thể hợp lệ về vocabulary | Báo lỗi hoặc không đủ điều kiện | Cần bổ sung theo tài liệu feature |
| Cú pháp JSON-LD lỗi | Không thể phân tích đúng | Có thể báo lỗi parse | Sửa cú pháp trước |
| Dữ liệu sai nội dung hoặc gây hiểu nhầm | Có thể vẫn hợp lệ về cú pháp | Có thể không phát hiện hết | Có nguy cơ vi phạm quality guidelines |

Không có một công cụ tự động nào thay thế được việc đối chiếu nội dung thực tế, chính sách và tính phù hợp của markup.

### Ví dụ

Một trang y tế có thể mô tả thực thể MedicalCondition bằng vocabulary Schema.org. Markup này có thể hợp lệ theo Schema.org. Tuy nhiên, không được suy ra rằng Google sẽ tạo một rich result riêng cho MedicalCondition chỉ vì type đó tồn tại.

Ngược lại, Product là type trong Schema.org và có tài liệu Product structured data của Google. Nhưng để đủ điều kiện, trang vẫn phải đáp ứng property, nội dung, hình ảnh, giá, tình trạng hàng và các quy định cụ thể của tính năng.

## 6. Điều kiện để một markup trở thành ứng viên rich result

Để một trang có cơ hội xuất hiện với một tính năng nâng cao, cần đi qua nhiều điều kiện. Không chỉ cần type đúng.

### Điều kiện về tính năng

Google phải có tài liệu hỗ trợ loại nội dung và tính năng tương ứng. Nếu type không nằm trong tài liệu feature hiện hành, không thể giả định sẽ có rich result chuyên biệt.

### Điều kiện kỹ thuật

- Cú pháp và định dạng được hỗ trợ.
- Có đủ property bắt buộc.
- Giá trị đúng kiểu và đúng định dạng.
- URL, hình ảnh và tài nguyên có thể được Google truy cập.
- Trang không bị chặn crawl hoặc noindex ngoài ý muốn.
- Structured data gắn với đúng trang và đúng thực thể.

### Điều kiện nội dung và chất lượng

- Markup phản ánh nội dung chính của trang.
- Thông tin được đánh dấu có thể nhìn thấy hoặc tiếp cận được với người dùng theo hướng dẫn của feature.
- Nội dung chính xác, cập nhật và không gây hiểu nhầm.
- Không khai báo đánh giá, giá, tình trạng hàng, tác giả hoặc sự kiện giả.
- Tuân thủ chính sách spam và nội dung của Google.
- Đáp ứng quy định riêng của từng loại rich result.

### Điều kiện về quyết định hiển thị

Ngay cả khi mọi kiểm tra đều đạt, Google vẫn quyết định có hiển thị rich result hay không. Kết quả có thể phụ thuộc truy vấn, thiết bị, vị trí, ngữ cảnh và hệ thống lựa chọn kết quả của Google. Một tính năng có thể đủ điều kiện nhưng không xuất hiện trong mọi lần tìm kiếm.

Do đó, “eligible” có nghĩa đủ điều kiện xem xét, không có nghĩa được đảm bảo hiển thị.

## 7. Các nhóm tính năng Google đang liệt kê

Google Search Central duy trì một Search Gallery cho các loại structured data và tính năng liên quan. Danh sách có thể thay đổi theo thời gian. Khi học hoặc triển khai, cần xem đây là danh mục được Google công bố tại thời điểm kiểm tra, không phải danh sách bất biến.

Theo Search Gallery được kiểm tra ngày 15/12/2026 (trang ghi lần cập nhật 16/10/2026), các mục được liệt kê gồm:

| Nhóm tính năng | Mục trong tài liệu Google | Vai trò khái quát |
|---|---|---|
| Nội dung biên tập | Article | Thông tin bài báo, tin tức hoặc bài blog |
| Điều hướng | Breadcrumb | Thể hiện vị trí trang trong cấu trúc website |
| Danh sách/khám phá | Carousel | Hiển thị một danh sách hoặc bộ sưu tập theo điều kiện của tính năng |
| Giáo dục | Course list | Danh sách khóa học từ cùng nhà cung cấp |
| Dữ liệu nghiên cứu | Dataset | Dữ liệu lớn cho Google Dataset Search |
| Nội dung cộng đồng | Discussion forum | Nội dung thảo luận do người dùng tạo |
| Giáo dục | Education Q&A | Nội dung hỏi đáp giáo dục và flashcard |
| Tuyển dụng | Employer aggregate rating | Đánh giá tổng hợp về nhà tuyển dụng |
| Sự kiện | Event | Thông tin sự kiện có thời gian và địa điểm |
| Hình ảnh | Image metadata | Thông tin tác giả, quyền sử dụng và ghi công ảnh trong Google Images |
| Tuyển dụng | Job posting | Thông tin việc làm |
| Doanh nghiệp địa phương | Local business | Thông tin doanh nghiệp, giờ hoạt động và các chi tiết liên quan |
| Giáo dục | Math solver | Dữ liệu bài toán và lời giải theo tính năng hỗ trợ |
| Giải trí | Movie | Thông tin phim trong tính năng khám phá phim |
| Tổ chức | Organization | Thông tin pháp lý và nhận diện tổ chức |
| Thương mại | Product | Giá, tình trạng hàng và thông tin sản phẩm |
| Hồ sơ | Profile page | Trang hồ sơ của một người hoặc tổ chức liên quan đến website |
| Hỏi đáp | Q&A | Trang hỏi đáp với câu hỏi và câu trả lời |
| Ẩm thực | Recipe | Công thức nấu ăn |
| Đánh giá | Review snippet | Đoạn trích đánh giá hoặc xếp hạng cho các loại nội dung được hỗ trợ |
| Phần mềm | Software app | Thông tin ứng dụng và xếp hạng |
| Nội dung tin tức | Speakable | Đánh dấu phần nội dung phù hợp cho trải nghiệm đọc thành tiếng |
| Nội dung có thu phí | Subscription and paywalled content | Giúp Google hiểu nội dung đăng ký hoặc bị khóa phí |
| Du lịch | Vacation rental | Thông tin nơi lưu trú nghỉ dưỡng |
| Video | Video | Thông tin video, hình thu nhỏ và các chi tiết liên quan |

Danh mục trên là các mục trong tài liệu Search Gallery, không có nghĩa mỗi mục đều tạo một kiểu hiển thị giống nhau trên trang kết quả web. Một số mục phục vụ Google Images, Dataset Search, knowledge panels, trải nghiệm tuyển dụng hoặc các sản phẩm tìm kiếm chuyên biệt.

### Một số mục cần đọc đúng ngữ cảnh

- **Organization:** dữ liệu tổ chức có thể hỗ trợ thông tin nhận diện, attribution hoặc knowledge panel; không nên mặc định nó tạo một rich result độc lập như Product.
- **Image metadata:** phục vụ thông tin trong Google Images, không phải một card rich result thông thường trên web search.
- **Dataset:** Google Search Central phân biệt rõ dữ liệu này phục vụ Google Dataset Search, không phải rich result của Google Search.
- **Subscription and paywalled content:** mục tiêu là giúp Google phân biệt nội dung thu phí với cloaking, không phải tạo huy hiệu trả phí cho mọi trang.
- **Speakable:** mô tả vùng nội dung phù hợp với trải nghiệm đọc thành tiếng; không phải một dạng snippet phổ biến cho mọi truy vấn.
- **Carousel:** là một kiểu trình bày kết quả kết hợp với những loại nội dung được tài liệu chỉ định, không nên coi Carousel như một type độc lập để gắn tùy ý.

## 8. Phân biệt tên type Schema.org với tên feature của Google

Tên trong Schema.org và tên hiển thị trong Search Gallery không phải lúc nào cũng giống nhau. Một tính năng có thể dùng một hoặc nhiều type, còn một type có thể tham gia nhiều ngữ cảnh.

| Từ vựng Schema.org | Tên feature hoặc cách dùng của Google | Điểm cần hiểu |
|---|---|---|
| Article, NewsArticle, BlogPosting | Article | Google mô tả nhiều dạng bài viết bằng các subtype phù hợp |
| BreadcrumbList, ListItem | Breadcrumb | Feature thể hiện cấu trúc điều hướng |
| Product, Offer, AggregateOffer | Product | Cần mô tả sản phẩm và offer theo hướng dẫn cụ thể |
| LocalBusiness và các subtype | Local business | Type cụ thể phải phù hợp loại doanh nghiệp |
| Organization | Organization | Dùng để mô tả tổ chức; cách xuất hiện tùy ngữ cảnh |
| VideoObject | Video | Cần tài nguyên video và metadata phù hợp |
| Recipe | Recipe | Phải là nội dung công thức thực sự |
| Event | Event | Phải mô tả sự kiện có thật và thông tin thời gian/địa điểm |
| Review, AggregateRating | Review snippet | Không phải mọi review đều đủ điều kiện hiển thị |
| Course, CourseInstance | Course list | Cần phân biệt tính năng Course list hiện hành với Course Info cũ |
| QAPage, Question, Answer | Q&A | Cấu trúc và loại trang phải đáp ứng định nghĩa Q&A |
| DiscussionForumPosting | Discussion forum | Dành cho nội dung thảo luận do người dùng tạo |

Không chỉ dựa vào tên. Cần mở tài liệu feature để biết Google yêu cầu type nào, property nào và áp dụng cho loại trang nào.

## 9. Một type có thể hữu ích dù không có rich result riêng

Không nên đánh giá giá trị của Schema.org chỉ bằng việc có rich result hay không.

Structured data có thể giúp:

- Mô tả thực thể và mối quan hệ trên website.
- Làm rõ tác giả, nhà xuất bản, thương hiệu và sản phẩm.
- Chuẩn hóa dữ liệu giữa nhiều hệ thống.
- Cung cấp dữ liệu cho các công cụ và ứng dụng khác.
- Hỗ trợ hiểu ngữ nghĩa trong hệ thống quản lý nội dung.
- Tạo mô hình dữ liệu có thể tái sử dụng cho nhiều kênh.

Ví dụ, Person có thể mô tả tác giả của một bài viết; Organization có thể mô tả đơn vị xuất bản; MedicalEntity có thể mô tả một khái niệm y học; Place có thể mô tả địa điểm. Những mô tả này vẫn có ý nghĩa ngay cả khi không có rich result riêng cho từng type.

Tuy nhiên, không nên gắn markup tràn lan cho mọi thực thể chỉ để tăng số lượng schema. Chỉ đánh dấu dữ liệu thực sự liên quan, có căn cứ và phản ánh nội dung người dùng nhìn thấy.

## 10. Những ví dụ dễ nhầm lẫn

### Review và Review snippet

Review là một type trong Schema.org. Review snippet là tên một loại hiển thị mà Google có thể tạo cho một số loại nội dung được hỗ trợ, như Book, Recipe, Movie, Product, Software App hoặc LocalBusiness theo tài liệu tương ứng.

Không phải mọi trang có Review đều đủ điều kiện cho review snippet. Cần kiểm tra loại đối tượng được đánh giá, nguồn đánh giá, quy định về self-serving reviews và property bắt buộc.

### AggregateRating không phải là rich result type

AggregateRating là type mô tả điểm đánh giá tổng hợp. Nó có thể được dùng như một phần của Product hoặc một đối tượng phù hợp. Google có thể dùng dữ liệu này trong Review snippet khi đáp ứng yêu cầu, nhưng bản thân AggregateRating không phải tên một feature độc lập trong Search Gallery.

### BreadcrumbList và Breadcrumb

BreadcrumbList là type Schema.org mô tả các cấp điều hướng. Breadcrumb là feature của Google thể hiện đường dẫn vị trí trang. Tài liệu Google xác định cách cấu trúc ListItem, position, name và item.

### Course và Course list

Course là type Schema.org. Course list là một tính năng được Google liệt kê cho danh sách khóa học từ cùng nhà cung cấp. Course Info là tên của một tính năng structured data cũ đã được đưa vào lộ trình ngừng hỗ trợ. Không nên nhầm Course list hiện hành với Course Info cũ.

### Dataset và Google Search

Dataset là type Schema.org và Google có hỗ trợ dữ liệu cho Google Dataset Search. Tuy nhiên, tài liệu cập nhật của Google nêu rõ Dataset structured data chỉ được dùng trong Dataset Search, không phải Google Search. Đây là ví dụ điển hình cho việc cùng một vocabulary có thể phục vụ sản phẩm Google khác nhau.

### Book và Book Actions

Book là type trong Schema.org và có thể là đối tượng của Review snippet theo tài liệu. Book Actions là một tính năng/feed riêng cho nhà cung cấp sách có danh mục đủ rộng và được Google onboarding. Feed dùng Book cùng ReadAction hoặc BorrowAction để cung cấp liên kết mua hoặc mượn sách; thông tin có thể xuất hiện trong knowledge panel và các bề mặt Google liên quan. Đây không phải là một rich result chung mà mọi trang Book đều có thể tự bật bằng JSON-LD trên trang. Không nên suy ra rằng mọi trang Book đều đủ điều kiện Book Actions hoặc rằng Book Actions đồng nghĩa Review snippet.

## 11. Những thay đổi hỗ trợ cần biết

Danh sách tính năng Google có thể thay đổi. Khi xây dựng quy trình SEO, cần theo dõi thông báo chính thức thay vì duy trì một danh sách type bất biến trong tài liệu nội bộ.

Một số thay đổi gần đây minh họa rõ điều này:

| Loại hoặc tính năng | Thay đổi được Google công bố | Cách hiểu khi triển khai |
|---|---|---|
| Book Actions | Google từng thông báo thay đổi hỗ trợ, sau đó làm rõ vẫn có tính năng sử dụng markup này | Xem tài liệu Book Actions riêng; không đồng nhất với Book review snippet |
| Course Info | Được đưa vào nhóm tính năng ngừng hỗ trợ | Không triển khai theo hướng dẫn cũ chỉ để kỳ vọng rich result Course Info |
| Claim Review | Được đưa vào nhóm tính năng ngừng hỗ trợ | Type Schema.org và khả năng hiển thị Google là hai vấn đề khác nhau |
| Estimated Salary | Được đưa vào nhóm tính năng ngừng hỗ trợ | Không xem markup cũ là feature còn được bảo đảm |
| Learning Video | Được đưa vào nhóm tính năng ngừng hỗ trợ | Kiểm tra các hướng dẫn Video hiện hành thay vì dùng tài liệu cũ |
| Special Announcement | Được đưa vào nhóm tính năng ngừng hỗ trợ | Không dựa vào markup này để lập kế hoạch hiển thị |
| Vehicle Listing | Được đưa vào nhóm tính năng ngừng hỗ trợ | Cần kiểm tra feature hiện tại cho ngành ô tô |
| Practice Problem | Google thông báo loại bỏ hỗ trợ trong Search và báo cáo/công cụ liên quan từ tháng 1/2026 | Không coi đây là rich result hiện hành |
| Dataset | Google làm rõ chỉ dùng cho Dataset Search, không dùng cho Google Search | Phân biệt Search và Dataset Search |
| Course list | Vẫn được liệt kê trong Search Gallery | Không nhầm với Course Info đã ngừng hỗ trợ |

Các mốc và trạng thái trên cần được kiểm tra lại khi bắt đầu một dự án mới. Thông báo ngừng hỗ trợ một feature không nhất thiết có nghĩa type Schema.org tương ứng bị xóa khỏi vocabulary. Nó chỉ có nghĩa một sản phẩm hoặc cách hiển thị cụ thể không còn được hỗ trợ theo phạm vi đã công bố.

## 12. Google có thể hiểu dữ liệu mà không hiển thị rich result

Cần phân biệt “Google đọc được structured data” và “Google hiển thị rich result”.

Một trang có thể được crawl, render và hiểu dữ liệu có cấu trúc. Dữ liệu có thể giúp Google nhận diện một Product, Article hoặc Organization. Tuy nhiên, Google không cam kết hiển thị một giao diện nâng cao chỉ vì markup tồn tại.

Các lý do có thể gồm:

- Không có feature tương ứng cho type đó.
- Trang thiếu property bắt buộc của feature.
- Nội dung không đại diện cho chủ đề chính.
- Dữ liệu bị ẩn hoặc không phù hợp với nội dung hiển thị.
- Nội dung không còn cập nhật hoặc không còn liên quan.
- Trang không đáp ứng chính sách hoặc hướng dẫn chất lượng.
- Google chọn kiểu kết quả khác phù hợp hơn với truy vấn.
- URL chưa được crawl hoặc index.
- Tính năng không có sẵn trong ngữ cảnh, khu vực hoặc thiết bị tương ứng.

Do đó, không dùng rich result xuất hiện hay không xuất hiện làm phép thử duy nhất cho chất lượng SEO tổng thể.

## 13. Structured data không phải cách bảo đảm tăng thứ hạng

Structured data giúp mô tả nội dung theo định dạng máy có thể hiểu. Nó có thể làm trang đủ điều kiện cho một số trải nghiệm tìm kiếm nâng cao, nhưng không nên xem việc thêm markup là một thủ thuật tăng thứ hạng trực tiếp.

Cần tách biệt:

- **Hiểu nội dung:** máy nhận diện type, property và quan hệ.
- **Đủ điều kiện hiển thị:** trang đáp ứng yêu cầu của feature.
- **Hiển thị:** Google quyết định trình bày feature trong một ngữ cảnh tìm kiếm.
- **Xếp hạng:** hệ thống xếp hạng web đánh giá nội dung và nhiều tín hiệu khác.

Một structured data manual action có thể làm mất eligibility của rich result nhưng không đồng nghĩa trang bị hạ thứ hạng web thông thường. Nếu traffic giảm, cần chẩn đoán cả nội dung, crawl, index, canonical, thay đổi thuật toán và nhu cầu tìm kiếm; không quy mọi biến động cho markup.

## 14. Chọn type theo nội dung thật của trang

Không nên chọn type chỉ vì nó có rich result hấp dẫn. Hãy bắt đầu từ nội dung và mục đích trang.

| Nội dung chính của trang | Type có thể phù hợp | Điều cần xác minh |
|---|---|---|
| Trang chi tiết một sản phẩm | Product | Trang có thông tin sản phẩm, offer và điều kiện hiển thị thật không? |
| Bài viết tin tức hoặc blog | Article, NewsArticle, BlogPosting | Trang có headline, tác giả, ngày và nội dung tương ứng không? |
| Trang doanh nghiệp | Organization hoặc LocalBusiness phù hợp | Địa chỉ, danh tính và loại hình có chính xác không? |
| Trang sự kiện | Event | Sự kiện có thật, ngày, địa điểm và trạng thái rõ ràng không? |
| Công thức nấu ăn | Recipe | Có nguyên liệu, hướng dẫn và dữ liệu cần thiết không? |
| Video chính trên trang | VideoObject | Video có thể truy cập, có thumbnail và metadata đúng không? |
| Trang hỏi đáp cộng đồng | QAPage hoặc DiscussionForumPosting theo cấu trúc | Trang là một câu hỏi có câu trả lời hay một chủ đề thảo luận? |
| Trang hồ sơ | ProfilePage và Person/Organization phù hợp | Trang có tập trung vào một hồ sơ thực thể không? |

Một trang có thể chứa nhiều thực thể và nhiều loại dữ liệu có cấu trúc. Ví dụ, bài công thức có thể có Recipe, VideoObject và BreadcrumbList. Google có thể hiểu nhiều item nếu quan hệ giữa chúng được mô tả đúng.

Không tạo nhiều type mâu thuẫn cho cùng một nội dung chỉ để thử nhiều tính năng.

## 15. Quy trình lựa chọn và triển khai structured data

### Bước 1: Xác định nội dung chính

Ghi rõ trang mô tả thực thể nào, mục đích người dùng là gì và thông tin nào thực sự xuất hiện trên trang.

### Bước 2: Chọn type Schema.org phù hợp

Tra cứu type trong Schema.org. Xem type cha, type con, property có sẵn, expected type và quan hệ giữa các thực thể. Chọn type cụ thể nhất mà nội dung thực sự đáp ứng.

### Bước 3: Kiểm tra Google Search Gallery

Tìm xem Google có feature tương ứng hay không. Nếu có, mở tài liệu chi tiết để kiểm tra:

- Type được chấp nhận.
- Property bắt buộc.
- Property khuyến nghị.
- Quy tắc nội dung.
- Điều kiện trang.
- Khả năng có sẵn theo khu vực hoặc sản phẩm.

Nếu không có feature tương ứng, có thể vẫn dùng Schema.org cho mục tiêu ngữ nghĩa hoặc hệ thống khác, nhưng không hứa hẹn rich result.

### Bước 4: Thiết kế dữ liệu

Xác định nguồn dữ liệu có thẩm quyền cho tên, mô tả, ảnh, giá, ngày, tác giả, trạng thái và URL. Không nhập các giá trị khác nhau giữa nội dung HTML và JSON-LD.

### Bước 5: Triển khai bằng định dạng phù hợp

Ưu tiên JSON-LD khi kiến trúc website cho phép. Giữ dữ liệu đồng bộ với nội dung render và quản lý vòng đời khi chuyển route hoặc cập nhật dữ liệu động.

### Bước 6: Kiểm tra hai lớp

- Dùng Schema.org Validator để kiểm tra vocabulary và mô hình dữ liệu tổng quát.
- Dùng Rich Results Test để kiểm tra các tính năng Google hỗ trợ.

### Bước 7: Kiểm tra URL đã crawl

Dùng URL Inspection để xem Google có truy cập được trang, có thể render và đọc dữ liệu phù hợp hay không. Kiểm tra Search Console reports khi feature có báo cáo tương ứng.

### Bước 8: Theo dõi sau triển khai

Theo dõi lỗi structured data, rich result impressions/clicks khi báo cáo có sẵn, URL bị loại khỏi eligibility và các thay đổi trong tài liệu Google.

## 16. Dùng đúng công cụ xác thực

| Công cụ | Phạm vi kiểm tra | Không nên dùng để kết luận |
|---|---|---|
| Schema.org Validator | Cấu trúc và vocabulary Schema.org | Không chứng minh Google có rich result tương ứng |
| Rich Results Test | Những rich result mà Google hỗ trợ và các yêu cầu kỹ thuật của chúng | Không bảo đảm Google sẽ hiển thị |
| Search Console enhancement reports | Vấn đề và trạng thái của các feature có báo cáo | Không phải mọi type Schema.org đều có report |
| URL Inspection | Crawl, index và kết quả render của một URL | Không phải công cụ kiểm tra toàn bộ chất lượng nội dung |
| Search Gallery | Danh mục feature được Google công bố | Không thay thế tài liệu chi tiết từng feature |

### Khi Schema.org Validator báo hợp lệ nhưng Rich Results Test không nhận feature

Trước tiên kiểm tra type đó có nằm trong Search Gallery hay không. Nếu không, kết quả này có thể hoàn toàn bình thường: markup mô tả hợp lệ theo Schema.org nhưng không có rich result tương ứng.

### Khi Rich Results Test báo hợp lệ nhưng Search không hiển thị

Kiểm tra guideline nội dung, chính sách, khả năng crawl/index, tính cập nhật, truy vấn, thiết bị và ngữ cảnh. Đừng mặc định công cụ đã bỏ sót lỗi hoặc Google đang gặp sự cố.

## 17. Ví dụ: Product có rich result và Product chỉ mô tả ngữ nghĩa

Giả sử một cửa hàng có trang chi tiết máy lọc nước.

### Trường hợp A: Trang sản phẩm đủ dữ liệu

Trang hiển thị tên, hình ảnh, mô tả, thương hiệu, giá và tình trạng hàng. Có thể dùng Product và Offer để mô tả sản phẩm cùng đề nghị bán.

~~~json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy lọc nước Model A",
  "image": [
    "https://example.com/images/model-a.jpg"
  ],
  "description": "Máy lọc nước gia đình Model A.",
  "brand": {
    "@type": "Brand",
    "name": "Example"
  },
  "offers": {
    "@type": "Offer",
    "url": "https://example.com/san-pham/model-a/",
    "price": "5900000",
    "priceCurrency": "VND",
    "availability": "https://schema.org/InStock"
  }
}
~~~

Ví dụ này minh họa cách dùng vocabulary. Để đủ điều kiện Product rich result, cần kiểm tra toàn bộ yêu cầu hiện hành của Google cho loại trang và biến thể sản phẩm tương ứng.

### Trường hợp B: Chỉ có tên sản phẩm trong một trang danh sách

Nếu trang chỉ liệt kê tên và ảnh thumbnail của nhiều sản phẩm, không nên mặc định mỗi card là một trang chi tiết Product đủ điều kiện rich result. Có thể mô tả các item theo cấu trúc phù hợp, nhưng không được khai báo Offer hoặc đánh giá không tồn tại.

Type đúng phải đi cùng ngữ cảnh đúng. Dùng Product không tự biến một trang danh mục thành trang chi tiết sản phẩm.

## 18. Ví dụ: MedicalEntity hợp lệ nhưng không có rich result riêng

Một website y khoa có thể mô tả một khái niệm bệnh học bằng type phù hợp trong nhóm MedicalEntity của Schema.org. Điều này có thể giúp tổ chức dữ liệu ngữ nghĩa và liên kết khái niệm.

Tuy nhiên, việc MedicalEntity tồn tại trong Schema.org không có nghĩa Google có một rich result riêng cho mọi trang mô tả bệnh lý. Nếu Search Gallery không liệt kê feature tương ứng, không nên dự báo một kiểu hiển thị đặc biệt chỉ dựa trên type.

Đối với nội dung y tế, cần ưu tiên tính chính xác, nguồn chuyên môn, tác giả/đơn vị chịu trách nhiệm và trải nghiệm người dùng. Markup không thay thế chất lượng nội dung hoặc các yêu cầu tin cậy.

## 19. Ví dụ: Course list khác Course Info

Một nền tảng đào tạo có thể có trang giới thiệu khóa học. Schema.org có type Course để mô tả khóa học. Google hiện liệt kê Course list trong Search Gallery, với mục tiêu hiển thị danh sách khóa học từ cùng nhà cung cấp theo điều kiện tài liệu.

Course Info là một tính năng structured data cũ đã được đưa vào nhóm ngừng hỗ trợ. Vì vậy, khi thiết kế dữ liệu giáo dục, cần kiểm tra chính xác tên feature và tài liệu hiện hành, không chỉ tìm từ khóa “Course” trong một bài hướng dẫn cũ.

## 20. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách xử lý |
|---|---|---|
| Cho rằng mọi type Schema.org đều tạo rich result | Vocabulary rộng hơn các feature Google hỗ trợ | Kiểm tra Search Gallery |
| Gọi JSON-LD là Schema.org | Một bên là định dạng, một bên là từ vựng | Phân biệt vocabulary và serialization |
| Chỉ chạy Schema.org Validator | Validator không xác nhận Google feature eligibility | Chạy thêm Rich Results Test khi có feature |
| Nghĩ test hợp lệ đồng nghĩa chắc chắn hiển thị | Google không bảo đảm hiển thị | Theo dõi Search Console và kết quả thực tế |
| Dùng type chỉ vì tên gần giống nội dung | Type có thể không đúng ngữ nghĩa | Chọn type theo nội dung thật |
| Dùng property không đúng kiểu | Máy có thể hiểu sai hoặc báo lỗi | Kiểm tra expected type và ví dụ |
| Đánh dấu nội dung ẩn hoặc giả | Có thể vi phạm quality guidelines | Chỉ đánh dấu dữ liệu đúng và phù hợp với người dùng |
| Dùng giá hoặc rating không hiển thị | Dữ liệu không đại diện cho nội dung trang | Đồng bộ markup với nội dung thực |
| Triển khai theo bài viết cũ | Feature có thể đã bị giới hạn hoặc retire | Kiểm tra ngày cập nhật và changelog |
| Nhầm Dataset với Google Search | Dataset structured data phục vụ Dataset Search | Phân biệt sản phẩm và bề mặt tìm kiếm |
| Nhầm Course list với Course Info | Đây là các tính năng khác nhau | Theo đúng tên feature hiện hành |
| Nhầm Review với Review snippet | Một type và một feature không đồng nghĩa | Đọc yêu cầu theo đối tượng được đánh giá |
| Thêm schema thật nhiều để tăng thứ hạng | Số lượng markup không phải mục tiêu SEO | Đánh dấu dữ liệu liên quan và hữu ích |
| Bỏ qua chính sách nội dung | Lỗi chất lượng có thể khiến mất eligibility | Kiểm tra guideline chung và riêng |

## 21. Checklist đánh giá trước khi triển khai

### Vocabulary và mô hình dữ liệu

- [ ] Type phản ánh đúng nội dung chính.
- [ ] Property thuộc type hoặc quan hệ phù hợp.
- [ ] Expected type và kiểu dữ liệu đã được kiểm tra.
- [ ] Quan hệ giữa các thực thể được mô tả rõ.
- [ ] Không tạo thực thể trùng hoặc mâu thuẫn.
- [ ] URL và định danh thực thể ổn định khi cần.

### Google feature

- [ ] Đã kiểm tra Search Gallery.
- [ ] Đã mở tài liệu chi tiết của feature.
- [ ] Đã xác nhận feature chưa bị retire.
- [ ] Đã phân biệt Google Search với Google Images, Dataset Search và sản phẩm khác.
- [ ] Đã kiểm tra property bắt buộc và khuyến nghị.
- [ ] Đã kiểm tra tính sẵn có theo khu vực/ngữ cảnh nếu có.

### Nội dung và chất lượng

- [ ] Markup khớp nội dung người dùng nhìn thấy.
- [ ] Dữ liệu chính xác và cập nhật.
- [ ] Không có review, rating, giá hoặc trạng thái giả.
- [ ] Không đánh dấu nội dung không liên quan.
- [ ] Trang đáp ứng chính sách và guideline của Google.
- [ ] Tài nguyên ảnh/video có thể crawl khi feature yêu cầu.

### Kiểm thử và theo dõi

- [ ] Schema.org Validator đã được dùng khi phù hợp.
- [ ] Rich Results Test đã được dùng khi có feature.
- [ ] URL Inspection xác nhận Google có thể truy cập và render.
- [ ] Search Console được theo dõi sau crawl.
- [ ] Đã lưu ngày kiểm tra và phiên bản tài liệu Google.
- [ ] Có quy trình rà soát khi Google thay đổi hỗ trợ.

## 22. Cách theo dõi thay đổi trong tương lai

Danh sách feature không nên được sao chép vĩnh viễn vào tài liệu kỹ thuật mà không có ngày kiểm tra. Để giữ implementation đúng:

1. Đặt Search Gallery làm nguồn kiểm tra đầu tiên.
2. Theo dõi Google Search Central documentation updates.
3. Mở trang hướng dẫn riêng trước khi thêm hoặc sửa markup.
4. Ghi ngày và feature được xác nhận.
5. Rà soát các type đang dùng khi Google thông báo deprecation hoặc retirement.
6. Kiểm tra lại Rich Results Test và Search Console sau thay đổi.
7. Cập nhật tài liệu nội bộ và kế hoạch triển khai khi trạng thái hỗ trợ thay đổi.

Một type Schema.org bị Google ngừng dùng cho rich result không nhất thiết biến mất khỏi vocabulary. Nếu dữ liệu vẫn có ích cho website hoặc hệ thống khác, có thể tiếp tục sử dụng đúng mục tiêu, miễn là không trình bày sai về khả năng hiển thị trên Google.

## 23. Kết luận

Schema.org là bộ từ vựng mở để mô tả thực thể, thuộc tính và quan hệ trên web. Google Search chỉ hỗ trợ một tập tính năng cụ thể dựa trên một số loại structured data và quy định riêng. Vì vậy, cần đánh giá riêng tính hợp lệ theo Schema.org, khả năng được Google hỗ trợ và điều kiện hiển thị thực tế. Hãy chọn type theo nội dung thật, kiểm tra Search Gallery và tài liệu feature hiện hành, xác thực bằng đúng công cụ, rồi theo dõi sau crawl. Việc hiểu đúng ranh giới này giúp tránh triển khai schema lỗi thời, tránh kỳ vọng sai về rich results và xây dựng dữ liệu có cấu trúc phục vụ đúng người dùng cùng các hệ thống tiêu thụ dữ liệu.

## Tài liệu tham khảo chính thức

- [Schema.org – Getting started](https://schema.org/docs/gs.html): khái niệm vocabulary, type, property và các định dạng Microdata, RDFa, JSON-LD.
- [Schema.org – Schemas](https://schema.org/docs/schemas.html): hệ phân cấp type và property của Schema.org.
- [Google Search Central – Structured data markup that Google Search supports](https://developers.google.com/search/docs/appearance/structured-data/search-gallery): Search Gallery và các feature Google công bố.
- [Google Search Central – Book actions (Book) structured data](https://developers.google.com/search/docs/appearance/structured-data/book): tính năng riêng dành cho nhà cung cấp sách và feed ReadAction/BorrowAction.
- [Google Search Central – General structured data guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies): yêu cầu kỹ thuật, nội dung, chất lượng và giới hạn hiển thị.
- [Google Search Central – Documentation updates](https://developers.google.com/search/updates): thông báo cập nhật, thay đổi và ngừng hỗ trợ tính năng.

*Danh sách feature trong bài được đối chiếu ngày 15/12/2026; Search Gallery ghi lần cập nhật 16/10/2026. Hãy kiểm tra lại tài liệu Google tại thời điểm triển khai.*
