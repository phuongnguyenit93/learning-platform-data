# Phân biệt dữ liệu hợp lệ với khả năng được hiển thị rich result

Một đoạn dữ liệu có cấu trúc có thể đúng cú pháp, dùng đúng kiểu và thuộc tính của Schema.org, nhưng vẫn không đủ điều kiện để xuất hiện dưới dạng rich result trên Google Search. Ngược lại, một trang có thể vượt qua Rich Results Test và được đánh dấu là hợp lệ nhưng kết quả tìm kiếm thực tế vẫn chỉ hiển thị dạng liên kết thông thường. Đây là hai lớp đánh giá khác nhau: tính hợp lệ của dữ liệu và khả năng đủ điều kiện cho một tính năng tìm kiếm cụ thể.

Cần phân biệt ít nhất năm câu hỏi: JSON-LD có phân tích được không; type và property có đúng theo Schema.org không; Google có hỗ trợ type đó cho rich result nào không; trang có đáp ứng yêu cầu kỹ thuật và chính sách của tính năng đó không; và Google có quyết định hiển thị tính năng trong một truy vấn cụ thể hay không. Một công cụ kiểm tra không thể trả lời thay cho toàn bộ các câu hỏi này.

Bài học này trình bày các lớp đánh giá, cách đọc kết quả của Schema Markup Validator và Rich Results Test, vai trò của URL Inspection và Search Console, ví dụ ProfilePage và Product, các nguyên nhân khiến dữ liệu hợp lệ nhưng không được hiển thị, cùng quy trình chẩn đoán và theo dõi sau triển khai.

## 1. Phân biệt tính hợp lệ, tính đủ điều kiện và hiển thị thực tế

Ba khái niệm thường bị dùng thay thế cho nhau nhưng không có cùng ý nghĩa.

### Tính hợp lệ của dữ liệu (validity)

Dữ liệu hợp lệ khi cấu trúc có thể được phân tích và các type, property, giá trị được khai báo phù hợp với từ vựng hoặc định nghĩa đang dùng.

Ví dụ:
- JSON-LD có dấu ngoặc, dấu phẩy và chuỗi hợp lệ.
- @context trỏ tới Schema.org.
- @type là một type có thật.
- Property được gắn vào type phù hợp.
- Giá trị có đúng kiểu dữ liệu.
- Quan hệ giữa các node có thể được phân tích.

Tính hợp lệ có thể được đánh giá ở cấp cú pháp và từ vựng Schema.org. Một node Person hợp lệ không có nghĩa Google sẽ tạo một kiểu kết quả tìm kiếm đặc biệt cho mọi trang có node đó.

### Tính đủ điều kiện cho rich result (eligibility)

Một trang đủ điều kiện khi:
- Type dữ liệu thuộc một tính năng mà Google Search hiện hỗ trợ.
- Đáp ứng các thuộc tính bắt buộc của tính năng đó.
- Nội dung trang đúng với dữ liệu được đánh dấu.
- Tuân thủ hướng dẫn chung và hướng dẫn riêng của tính năng.
- Trang có thể được Google crawl và đủ điều kiện lập chỉ mục.
- Không bị ảnh hưởng bởi vấn đề chính sách hoặc hành động thủ công liên quan.

Eligibility là điều kiện cần để Google có thể xem xét một dạng hiển thị. Nó không phải cam kết hiển thị.

### Hiển thị thực tế (appearance)

Google quyết định cách trình bày kết quả cho từng ngữ cảnh tìm kiếm. Một trang đủ điều kiện có thể:
- Hiển thị rich result.
- Chỉ hiển thị một phần thông tin bổ sung.
- Hiển thị dưới một dạng khác với bản xem trước.
- Không hiển thị rich result trong một truy vấn cụ thể.
- Tiếp tục xuất hiện như kết quả văn bản thông thường.

Quyết định này có thể phụ thuộc vào truy vấn, thiết bị, vị trí, ngữ cảnh, chất lượng kết quả và hệ thống hiển thị của Google.

### Bảng phân biệt

| Lớp đánh giá | Câu hỏi | Công cụ hoặc nguồn kiểm tra |
|---|---|---|
| Cú pháp | JSON-LD có phân tích được không? | JSON parser, Rich Results Test |
| Schema.org | Type và property có đúng từ vựng không? | Schema Markup Validator |
| Hỗ trợ tính năng | Google có hỗ trợ rich result tương ứng không? | Search Gallery, tài liệu từng tính năng |
| Eligibility | Trang có đủ thuộc tính, nội dung và điều kiện không? | Rich Results Test, tài liệu chính sách, kiểm tra thủ công |
| Crawl và index | Google có truy cập và lập chỉ mục URL không? | URL Inspection, Page indexing |
| Hiển thị | Google có thực sự hiển thị rich result không? | Search Console Performance, kết quả tìm kiếm thực tế |

Không nên gộp tất cả thành một kết luận “schema đúng” hoặc “schema sai”. Hãy xác định chính xác lớp nào đã được kiểm tra.

## 2. Năm lớp cần vượt qua trước khi có thể xuất hiện rich result

Có thể hình dung quá trình như một chuỗi điều kiện. Nếu một lớp không đạt, những lớp phía sau có thể không còn ý nghĩa.

### Lớp 1: Cú pháp và khả năng phân tích

Google hoặc validator phải đọc được markup. Lỗi JSON, giá trị sai kiểu hoặc cấu trúc không hoàn chỉnh có thể khiến một phần hoặc toàn bộ dữ liệu không được phân tích.

### Lớp 2: Đúng Schema.org và đúng ngữ nghĩa

Một property có thể tồn tại trong Schema.org nhưng được đặt sai type, dùng sai giá trị hoặc mô tả sai đối tượng. Validator có thể nhận ra lỗi từ vựng, nhưng người triển khai vẫn cần kiểm tra quan hệ ngữ nghĩa.

### Lớp 3: Google hỗ trợ tính năng tương ứng

Google chỉ có thể tạo rich result cho những tính năng mà Search hỗ trợ và theo tài liệu của từng tính năng. Schema.org có nhiều type không đồng nghĩa tất cả đều có dạng hiển thị riêng trên Google.

### Lớp 4: Trang và dữ liệu tuân thủ yêu cầu

Ngay cả khi type được hỗ trợ, trang vẫn cần đáp ứng:
- Thuộc tính bắt buộc.
- Hướng dẫn nội dung.
- Tính liên quan.
- Tính đầy đủ.
- Khả năng truy cập và crawl.
- Chính sách chống spam và chính sách riêng của tính năng.

### Lớp 5: Quyết định hiển thị của Google

Sau khi đủ điều kiện, Google vẫn quyết định có hiển thị rich result hay không và hiển thị theo dạng nào. Việc này không thể được ép buộc bằng cách thêm nhiều property hoặc chạy test nhiều lần.

~~~mermaid
flowchart TD
    A["Markup được tạo"] --> B{"Cú pháp đọc được?"}
    B -- "Không" --> X["Sửa lỗi parse và JSON"]
    B -- "Có" --> C{"Đúng Schema.org?"}
    C -- "Không" --> Y["Sửa type, property và giá trị"]
    C -- "Có" --> D{"Google hỗ trợ tính năng?"}
    D -- "Không" --> Z["Dữ liệu vẫn có thể hữu ích, nhưng không có rich result tương ứng"]
    D -- "Có" --> E{"Đủ yêu cầu và chính sách?"}
    E -- "Không" --> W["Sửa thuộc tính, nội dung hoặc khả năng truy cập"]
    E -- "Có" --> F{"Trang được crawl và index?"}
    F -- "Không" --> V["Khắc phục crawl, index hoặc canonical"]
    F -- "Có" --> G["Đủ điều kiện để Google xem xét"]
    G --> H["Google quyết định cách hiển thị theo ngữ cảnh"]
~~~

## 3. Schema.org hợp lệ không đồng nghĩa Google hỗ trợ rich result

Schema.org là một từ vựng mở để mô tả thực thể, nội dung và quan hệ. Google sử dụng một số phần của dữ liệu có cấu trúc cho các tính năng tìm kiếm, nhưng không triển khai mọi type và property của Schema.org thành rich result.

### Một type có thể hữu ích mà không tạo kết quả đặc biệt

Website có thể dùng các type như Person, Organization, WebPage hoặc quan hệ bổ sung để mô tả thực thể và cấu trúc nội dung. Dữ liệu đó có thể giúp hệ thống hiểu trang, nhưng không nên mặc định rằng mỗi type đều có một giao diện rich result riêng.

Ví dụ, một node Person đơn lẻ có thể hợp lệ theo Schema.org. Muốn xem xét tính năng Profile page của Google, trang phải đáp ứng hướng dẫn riêng cho ProfilePage, bao gồm đối tượng chính, nội dung trang và các yêu cầu liên quan.

### Kiểm tra Search Gallery trước khi triển khai

Search Gallery là danh sách các tính năng structured data mà Google Search công bố hỗ trợ. Hãy kiểm tra danh sách hiện hành trước khi đầu tư vào một loại markup.

Một số nhóm tính năng được tài liệu Google liệt kê gồm:
- Article.
- Breadcrumb.
- Product và merchant listings.
- Profile page.
- Event.
- Recipe.
- Video.
- Job posting.
- Local business.
- Discussion forum.
- Dataset.
- Một số tính năng khác theo Search Gallery.

Danh sách và cách trình bày có thể thay đổi. Không lấy một bài viết cũ, plugin SEO hoặc danh sách type trong Schema.org làm nguồn duy nhất để kết luận Google đang hỗ trợ một rich result.

### Đừng tạo markup chỉ vì type tồn tại

Quy trình phù hợp:
1. Xác định mục tiêu hiển thị hoặc thông tin cần mô tả.
2. Kiểm tra Search Gallery có tính năng tương ứng không.
3. Đọc tài liệu riêng của tính năng.
4. Xác nhận trang thực sự thuộc trường hợp sử dụng được hỗ trợ.
5. Sau đó mới chọn type và property để triển khai.

Nếu không có rich result tương ứng, dữ liệu vẫn có thể hữu ích cho mô hình ngữ nghĩa, nhưng không nên hứa hẹn một dạng hiển thị mà Google không công bố hỗ trợ.

## 4. Phân biệt Schema Markup Validator và Rich Results Test

Hai công cụ này có mục tiêu khác nhau. Dùng đúng công cụ giúp tránh kết luận sai.

### Schema Markup Validator

Schema Markup Validator tại validator.schema.org kiểm tra markup dựa trên từ vựng Schema.org. Công cụ có thể:
- Phân tích JSON-LD, Microdata hoặc RDFa.
- Nhận diện type và property.
- Hiển thị cấu trúc graph.
- Báo lỗi hoặc cảnh báo liên quan tới dữ liệu Schema.org.

Công cụ này không kiểm tra riêng điều kiện rich result của Google. Một graph được validator chấp nhận vẫn có thể dùng type không được Google hỗ trợ cho rich result, thiếu property bắt buộc hoặc vi phạm chính sách nội dung.

### Rich Results Test

Rich Results Test là công cụ của Google để kiểm tra những rich result type mà Google hỗ trợ. Công cụ có thể:
- Phát hiện các loại structured data hỗ trợ trên trang.
- Kiểm tra lỗi và cảnh báo theo tính năng.
- Kiểm tra khả năng truy cập trang trong lần test.
- Xem HTML đã render mà công cụ đọc được.
- Cho xem trước một số cách trình bày.

Công cụ chỉ đánh giá những loại rich result được hỗ trợ. Nó không phải validator tổng quát cho toàn bộ Schema.org.

### So sánh công cụ

| Tiêu chí | Schema Markup Validator | Rich Results Test |
|---|---|---|
| Phạm vi | Từ vựng Schema.org nói chung | Tính năng rich result Google hỗ trợ |
| Kiểm tra cú pháp | Có | Có |
| Kiểm tra type/property Schema.org | Có | Trong phạm vi các loại được hỗ trợ |
| Kiểm tra yêu cầu Google feature | Không | Có |
| Phát hiện type không có rich result | Có thể phân tích Schema.org | Không nhất thiết hiển thị như rich result |
| Xem kết quả render theo Google | Không phải mục tiêu chính | Có |
| Bảo đảm hiển thị trên SERP | Không | Không |

### Cách dùng kết hợp

1. Dùng Schema Markup Validator để kiểm tra graph và từ vựng.
2. Dùng Rich Results Test để kiểm tra tính năng Google hỗ trợ.
3. Dùng URL Inspection để xem Google truy cập và render URL ra sao.
4. Dùng Search Console để theo dõi trạng thái sau khi Google crawl và index.

Không yêu cầu mọi công cụ phải đưa ra cùng một nhãn trạng thái vì chúng đang đánh giá những lớp khác nhau.

## 5. Đọc đúng kết quả của Rich Results Test

Kết quả Rich Results Test cần được đọc theo từng item và từng lỗi, không chỉ nhìn màu xanh hoặc dòng tổng kết.

### Các trạng thái thường gặp

Tùy kết quả, công cụ có thể cho biết:
- Phát hiện item hợp lệ.
- Phát hiện item hợp lệ nhưng có cảnh báo.
- Có item không hợp lệ.
- Không phát hiện item.
- Không thể crawl URL.
- Có lỗi cú pháp hoặc dữ liệu không thể phân tích.

Tên và cách hiển thị trạng thái của công cụ có thể thay đổi theo phiên bản. Hãy mở chi tiết từng item để biết lỗi nằm ở node nào và property nào.

### Valid item không có nghĩa chắc chắn hiển thị

Một item được công cụ báo hợp lệ có nghĩa dữ liệu đáp ứng các kiểm tra kỹ thuật mà công cụ thực hiện cho loại rich result tương ứng. Nó không chứng minh:
- Nội dung không vi phạm chính sách.
- Mọi dữ liệu đều đúng với trang.
- Trang đã được lập chỉ mục.
- Google sẽ chọn URL đó làm canonical.
- Rich result sẽ xuất hiện cho mọi truy vấn.
- Kết quả sẽ giữ nguyên trên mọi thiết bị và vị trí.

### Phân biệt error và warning

**Error** thường cho biết một yêu cầu quan trọng hoặc cấu trúc cần thiết chưa đạt. Với thuộc tính bắt buộc, item có thể không đủ điều kiện cho rich result.

**Warning** thường liên quan tới property được khuyến nghị hoặc dữ liệu bổ sung. Item có thể vẫn hợp lệ, nhưng kết quả có thể thiếu thông tin hoặc ít đầy đủ hơn.

Không nên thêm dữ liệu giả chỉ để xóa warning. Nếu một thuộc tính không áp dụng hoặc website không có thông tin đáng tin cậy, hãy bỏ qua thay vì tạo giá trị không đúng.

### Không phát hiện item

“No items detected” không nhất thiết có nghĩa toàn bộ Schema.org trên trang sai. Có thể:
- Trang chỉ chứa type không thuộc nhóm rich result được công cụ kiểm tra.
- Markup chưa được xuất vào HTML công khai.
- JavaScript chưa tạo dữ liệu trong lần render.
- URL được test khác URL triển khai.
- Script JSON-LD bị lỗi parse.
- Công cụ không truy cập được trang hoặc tài nguyên.

Dùng Schema Markup Validator và kiểm tra HTML render để tìm nguyên nhân.

## 6. Ví dụ: Person hợp lệ nhưng cần ProfilePage để xét tính năng hồ sơ

Một trang có thể khai báo Person với tên và URL. Đây là dữ liệu mô tả thực thể, nhưng riêng node Person không chứng minh trang đáp ứng tính năng Profile page của Google.

### Ví dụ node Person độc lập

~~~json
{
  "@context": "https://schema.org",
  "@type": "Person",
  "name": "Nguyễn Linh",
  "url": "https://www.example.com/tac-gia/nguyen-linh/"
}
~~~

Đoạn này minh họa một node Person. Nó có thể hợp lệ về Schema.org nếu dữ liệu và ngữ cảnh phù hợp. Tuy nhiên, muốn xét tính năng Profile page, cần xem trang có thực sự tập trung vào một cá nhân hoặc tổ chức gắn với website và có cấu trúc ProfilePage phù hợp hay không.

### Ví dụ ProfilePage tối thiểu theo cấu trúc tính năng

~~~json
{
  "@context": "https://schema.org",
  "@type": "ProfilePage",
  "mainEntity": {
    "@type": "Person",
    "name": "Nguyễn Linh"
  }
}
~~~

Đây là ví dụ rút gọn để minh họa quan hệ và các trường bắt buộc trong tài liệu Profile page. Khi triển khai thực tế, cần bổ sung dữ liệu phù hợp, có căn cứ và hiển thị trên trang; đồng thời kiểm tra các yêu cầu mới nhất của Google.

### Nội dung trang cũng phải đúng trường hợp sử dụng

Trường hợp phù hợp có thể gồm:
- Trang hồ sơ người dùng trên diễn đàn hoặc mạng xã hội.
- Trang tác giả trên website tin tức.
- Trang “Giới thiệu tôi” trên blog.
- Trang nhân viên trên website doanh nghiệp.

Trường hợp không phù hợp có thể gồm:
- Trang chủ cửa hàng có nhiều nội dung sản phẩm và điều hướng.
- Trang đánh giá một tổ chức không có quan hệ liên kết với website.
- Trang danh sách nhiều tác giả không tập trung vào một người cụ thể.

Google công bố Profile page là một loại tính năng được hỗ trợ. Nhưng chỉ thêm type ProfilePage vào trang không đúng mục đích không khiến trang đủ điều kiện.

## 7. Ví dụ: Product đúng Schema.org nhưng chưa chắc đủ điều kiện merchant listing

Product là một type phổ biến trên website thương mại điện tử. Tuy nhiên, Google phân biệt các trải nghiệm và loại trang sản phẩm.

### Hai nhóm tình huống chính

- Product snippet: thường áp dụng cho trang sản phẩm nơi người dùng không thể mua trực tiếp, chẳng hạn trang đánh giá hoặc biên tập sản phẩm.
- Merchant listing: áp dụng cho trang nơi khách hàng có thể mua sản phẩm từ website; có thể dùng thêm dữ liệu về giá, tình trạng, vận chuyển và chính sách trả hàng.

Hai nhóm có một phần yêu cầu giao nhau nhưng không hoàn toàn giống nhau. Cần chọn theo chức năng thật của trang và đọc hướng dẫn cho từng tính năng.

### Ví dụ markup không tự chứng minh khả năng hiển thị

Một node Product chỉ có name và description có thể là dữ liệu Schema.org hợp lệ trong ngữ cảnh phù hợp. Nhưng nó chưa chứng minh trang có đầy đủ thông tin cần thiết cho product snippet hoặc merchant listing.

Đối với trang bán hàng, hãy xác định:
- Sản phẩm cụ thể và biến thể.
- Offer và giá nếu áp dụng.
- Tiền tệ.
- Availability.
- Tình trạng và điều kiện bán.
- Review hoặc aggregateRating nếu có dữ liệu hợp lệ.
- Thông tin vận chuyển hoặc trả hàng khi áp dụng.
- URL và hình ảnh truy cập được.

Không tạo giá, đánh giá hoặc tình trạng còn hàng giả để làm markup trông đầy đủ.

### Dữ liệu phải khớp với giao diện

Nếu JSON-LD ghi giá 4.500.000 đồng nhưng trang hiển thị 4.900.000 đồng, dữ liệu không phản ánh nội dung người dùng nhìn thấy. Nếu schema ghi “Còn hàng” trong khi trang cho biết đã hết hàng, markup gây hiểu lầm.

Hãy lấy dữ liệu từ cùng nguồn hệ thống đang hiển thị sản phẩm và đồng bộ thời điểm cập nhật.

## 8. Điều kiện nội dung và chất lượng ngoài cú pháp

Một công cụ tự động không thể đánh giá toàn bộ tính trung thực và mức độ phù hợp của nội dung. Đây là lý do markup có thể hợp lệ nhưng vẫn không được dùng.

### Nội dung phải hiển thị cho người dùng

Dữ liệu có cấu trúc phải mô tả nội dung có trên trang. Không đánh dấu:
- Review không xuất hiện với người đọc.
- Rating được tạo tự động nhưng không có đánh giá thật.
- Sự kiện không diễn ra hoặc không có trên trang.
- Sản phẩm không được bán hoặc không được giới thiệu.
- Người hoặc tổ chức không liên quan tới nội dung.
- Thông tin được giấu trong markup chỉ nhằm tạo rich result.

Một số trường hợp paywall hoặc nội dung đăng ký có hướng dẫn riêng; hãy theo đúng chính sách cho tính năng đó thay vì xem nội dung bị hạn chế là lý do để đánh dấu tùy ý.

### Tính liên quan

Type và property phải phản ánh mục đích chính của trang. Ví dụ:
- Trang hướng dẫn làm món ăn có thể phù hợp Recipe.
- Trang bán sản phẩm có thể phù hợp Product.
- Trang hồ sơ tác giả có thể phù hợp ProfilePage.
- Trang chỉ nói về một sự kiện trong bài viết không tự động trở thành Event page.

Không gắn nhiều type không liên quan chỉ để thử tạo nhiều kiểu rich result.

### Tính đầy đủ và cập nhật

- Cung cấp đầy đủ thuộc tính bắt buộc.
- Bổ sung thuộc tính khuyến nghị khi có dữ liệu thật.
- Cập nhật giá, tình trạng, ngày giờ và trạng thái khi chúng thay đổi.
- Đảm bảo toàn bộ review hiển thị được phản ánh đúng khi tính năng yêu cầu.
- Không khai báo thông tin lỗi thời cho nội dung có tính thời điểm.

### Tính nguyên bản và chống gây hiểu lầm

Tuân thủ chính sách chống spam của Google Search. Không:
- Giả mạo đánh giá hoặc xếp hạng.
- Tự nhận là một tổ chức hoặc cá nhân khác.
- Khai báo quan hệ sở hữu hoặc liên kết không có thật.
- Dùng dữ liệu có cấu trúc không liên quan tới nội dung chính.
- Đánh dấu nội dung do người dùng không thể nhìn thấy.
- Dùng markup để trình bày thông tin khác với thực tế.

### Ảnh và tài nguyên liên quan

Ảnh trong structured data cần:
- Liên quan tới nội dung.
- Truy cập được bởi crawler.
- Có định dạng được hỗ trợ.
- Không yêu cầu đăng nhập hoặc cookie riêng tư.
- Không bị chặn bởi robots.txt ngoài ý muốn.

URL ảnh tồn tại trong CMS chưa đủ; cần kiểm tra response công khai và quyền truy cập.

## 9. Điều kiện crawl, index và canonical

Một markup đúng nhưng nằm trên trang không thể crawl hoặc không được lập chỉ mục thì không thể tạo rich result cho URL đó.

### Trang phải truy cập được

Kiểm tra:
- DNS và TLS hoạt động.
- URL trả phản hồi hợp lệ.
- Không yêu cầu đăng nhập để xem nội dung công khai.
- Robots.txt không chặn crawler.
- Không có noindex ngoài ý muốn.
- HTML và tài nguyên cần thiết có thể tải.
- Googlebot có thể render nội dung và structured data.

### Kiểm tra canonical

Nếu URL có canonical trỏ sang một trang khác, Google có thể chọn URL canonical làm đại diện. Hãy bảo đảm:
- URL được đánh dấu dữ liệu phù hợp với nội dung.
- Canonical trỏ tới URL dự kiến.
- Dữ liệu structured data nhất quán trên các bản sao khi cần.
- Không dùng canonical để ép hợp nhất những trang có nội dung khác nhau.

### Trang đã index chưa?

URL Inspection có thể cho biết trạng thái của phiên bản Google đã biết và kết quả kiểm tra trực tiếp. Cần phân biệt:
- Google đã crawl URL.
- Google đã lập chỉ mục URL.
- Google chọn URL canonical nào.
- Structured data có được phát hiện trong HTML render không.
- Trang có đủ điều kiện cho rich result không.

Một URL được index không đồng nghĩa structured data hợp lệ. Một structured data hợp lệ cũng không đồng nghĩa URL được index.

### Tài nguyên bị chặn

Nếu JSON-LD được tạo bởi JavaScript hoặc cần dữ liệu từ API, hãy kiểm tra Google có thể render trang và truy cập các tài nguyên quan trọng không. Đừng dựa vào nội dung chỉ xuất hiện sau đăng nhập hoặc thao tác mà crawler không thể thực hiện.

## 10. Phân biệt lỗi kỹ thuật với vi phạm chính sách

Đây là một trong những nguyên nhân phổ biến khiến đội SEO đọc sai kết quả test.

### Lỗi kỹ thuật

Ví dụ:
- JSON không hợp lệ.
- Thiếu property bắt buộc.
- Giá trị sai kiểu.
- URL ảnh 404.
- Script JSON-LD không được render.
- Trang bị chặn crawl.
- Markup nằm trên URL sai.

Những lỗi này thường có thể phát hiện qua công cụ hoặc kiểm tra HTTP.

### Vấn đề chất lượng hoặc chính sách

Ví dụ:
- Review không có thật.
- Dữ liệu không hiển thị trên trang.
- Markup không liên quan tới nội dung.
- Tổ chức hoặc cá nhân bị mô tả sai.
- Nội dung không đáp ứng hướng dẫn riêng của tính năng.
- Dữ liệu lỗi thời hoặc gây hiểu nhầm.

Các vấn đề này không phải lúc nào cũng được Rich Results Test phát hiện. Cần kiểm tra thủ công và đối chiếu chính sách.

### Structured data manual action

Google có thể áp dụng manual action liên quan tới dữ liệu có cấu trúc nếu website vi phạm chính sách. Khi đó, dữ liệu có thể bị bỏ qua và trang mất eligibility cho rich result. Theo hướng dẫn Google, manual action về structured data không làm thay đổi thứ hạng kết quả web thông thường của trang.

Kiểm tra Manual Actions report trong Search Console. Sau khi sửa nguyên nhân, làm theo quy trình yêu cầu xem xét lại nếu báo cáo có hướng dẫn đó.

Không nhầm manual action structured data với một hình phạt thứ hạng tổng quát. Cũng không bỏ qua vấn đề chỉ vì URL vẫn có thể xuất hiện dưới dạng kết quả văn bản.

## 11. Quy trình kiểm tra theo từng công cụ

Mỗi công cụ trả lời một câu hỏi cụ thể. Dùng chúng theo thứ tự giúp tiết kiệm thời gian và tránh kiểm tra sai lớp.

### Bước 1: Kiểm tra Schema.org

Dùng Schema Markup Validator:
1. Nhập URL công khai hoặc dán markup.
2. Kiểm tra các node được phát hiện.
3. Mở từng node.
4. Kiểm tra type, property, giá trị và quan hệ.
5. Sửa lỗi từ vựng hoặc cấu trúc.
6. Kiểm tra lại sau khi sửa.

Nếu validator báo hợp lệ, chỉ kết luận dữ liệu phù hợp ở lớp Schema.org mà công cụ kiểm tra; chưa kết luận Google rich result.

### Bước 2: Kiểm tra tính năng Google

Dùng Rich Results Test:
1. Chọn URL để kiểm tra trang công khai hoặc Code để kiểm tra snippet.
2. Chọn user agent phù hợp nếu cần so sánh mobile và desktop.
3. Xem những loại rich result được phát hiện.
4. Mở chi tiết từng item.
5. Sửa lỗi bắt buộc.
6. Đánh giá cảnh báo và property khuyến nghị.
7. Xem rendered source và vấn đề crawl nếu có.
8. Chạy lại sau khi triển khai.

Kiểm tra snippet hữu ích trong lúc phát triển, nhưng không chứng minh trang thật có thể crawl, index hoặc hiển thị. Cần chạy test URL trên môi trường công khai sau triển khai.

### Bước 3: Kiểm tra Google nhìn thấy URL thế nào

Dùng URL Inspection trong Search Console:
- Kiểm tra trạng thái index.
- Xem canonical do website khai báo và canonical Google chọn.
- Kiểm tra lần crawl gần nhất.
- Chạy live test khi cần.
- Xem trang được tải và render ra sao.
- Kiểm tra lỗi truy cập hoặc tài nguyên bị chặn.

Live test cho biết trạng thái tại thời điểm kiểm tra; nó không tự cập nhật ngay toàn bộ dữ liệu đã lập chỉ mục.

### Bước 4: Theo dõi báo cáo rich result

Nếu tính năng có báo cáo tương ứng trong Search Console:
- Theo dõi số item hợp lệ.
- Theo dõi item không hợp lệ.
- Xem lỗi và cảnh báo.
- Kiểm tra thay đổi sau khi cập nhật template.
- Yêu cầu xác thực lại sau khi sửa theo hướng dẫn của báo cáo.

Không phải mọi Schema.org type hoặc mọi tính năng đều có báo cáo riêng. Không có báo cáo không đồng nghĩa markup chắc chắn không tồn tại.

### Bước 5: Kiểm tra Manual Actions

Nếu rich result biến mất trên diện rộng:
- Mở Manual Actions report.
- Kiểm tra có hành động thủ công liên quan structured data không.
- Xem phạm vi URL hoặc loại vi phạm.
- Sửa dữ liệu và nội dung theo chính sách.
- Gửi yêu cầu xem xét lại nếu có manual action và đã khắc phục.

## 12. Chẩn đoán khi test hợp lệ nhưng SERP không hiển thị rich result

Khi Rich Results Test báo hợp lệ nhưng kết quả tìm kiếm không có phần mở rộng, không nên lập tức thêm property hoặc thay plugin. Hãy kiểm tra theo trình tự.

### Kiểm tra tính năng có còn được hỗ trợ

- Xác nhận type có trong Search Gallery hiện hành.
- Đọc hướng dẫn riêng của tính năng.
- Kiểm tra thay đổi gần đây về quốc gia, thiết bị hoặc loại trang.
- Xác định mục tiêu là rich result trong Search, Google Images, Google Shopping hay tính năng khác.

Một type Schema.org có thể hợp lệ nhưng không có rich result mà nhóm đang kỳ vọng.

### Kiểm tra item và property cụ thể

- Rich Results Test phát hiện đúng type chưa?
- Có item nào không hợp lệ không?
- Có property bắt buộc nào thiếu không?
- Warning có phải chỉ là property khuyến nghị?
- Dữ liệu có đúng kiểu và giá trị không?
- Có node trùng lặp hoặc xung đột không?

### Kiểm tra nội dung và chính sách

- Dữ liệu có hiển thị cho người đọc không?
- Nội dung có liên quan tới trang không?
- Giá, rating, ngày giờ và trạng thái có đúng không?
- Review có thực và được trình bày theo chính sách không?
- Trang có đáp ứng trường hợp sử dụng cụ thể không?
- Có thông tin gây hiểu lầm hoặc dữ liệu giả không?

### Kiểm tra crawl, index và canonical

- URL có được index không?
- Google chọn canonical nào?
- Robots.txt hoặc noindex có chặn không?
- Trang có yêu cầu đăng nhập không?
- Ảnh và tài nguyên có truy cập được không?
- Google đã crawl phiên bản mới chưa?

### Kiểm tra ngữ cảnh tìm kiếm

Một rich result không nhất thiết xuất hiện cho mọi truy vấn. Hãy so sánh:
- Truy vấn có ý định phù hợp với tính năng không?
- Kết quả trên mobile và desktop có khác nhau không?
- Vị trí và ngôn ngữ có ảnh hưởng không?
- SERP đang hiển thị loại tính năng nào?
- Trang có cạnh tranh với những kết quả phù hợp hơn không?

### Chờ crawl và theo dõi dữ liệu

Sau khi sửa, Google cần crawl và xử lý lại URL. Có thể yêu cầu lập chỉ mục lại qua Search Console khi phù hợp, nhưng không có cam kết về thời gian hoặc kết quả hiển thị. Theo dõi báo cáo và hiệu suất thay vì kiểm tra một truy vấn duy nhất nhiều lần.

## 13. Phân biệt lỗi của một URL với lỗi template

Nếu nhiều trang cùng mất rich result sau một lần cập nhật, nguyên nhân có thể nằm ở template hoặc hệ thống sinh dữ liệu.

### Lỗi cấp URL

Có thể gồm:
- Một trang thiếu nội dung hiển thị.
- Giá của một sản phẩm không đồng bộ.
- Một ảnh không truy cập được.
- Một hồ sơ tác giả bị xóa.
- Một URL có canonical hoặc noindex sai.

### Lỗi cấp template

Có thể gồm:
- Plugin cập nhật làm mất JSON-LD.
- Template đổi tên trường dữ liệu.
- Một biến thể sản phẩm dùng chung giá sai.
- JavaScript render markup không ổn định.
- Nhiều plugin tạo các node trùng lặp.
- Một thay đổi robots hoặc canonical áp dụng cho toàn bộ thư mục.

### Lập mẫu kiểm tra

Chọn:
- Một URL hợp lệ trước thay đổi.
- Một URL bị lỗi sau thay đổi.
- Một URL cùng template nhưng không bị lỗi.
- Một URL ở template khác để đối chiếu.

So sánh HTML render, structured data, canonical, response, ngày crawl và phiên bản triển khai. Nếu cùng lỗi xuất hiện ở nhiều URL cùng template, ưu tiên kiểm tra nguồn tạo markup.

## 14. Theo dõi hiệu quả và tác động thực tế

Mục tiêu của rich result là cung cấp thông tin hữu ích hơn trên Search, nhưng cần đo kết quả theo dữ liệu thực thay vì chỉ đếm số schema hợp lệ.

### Các chỉ số cần theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Valid items | Số item được báo hợp lệ trong báo cáo tương ứng |
| Invalid items | Số item có lỗi ảnh hưởng eligibility |
| Rich result impressions | Số lần hiển thị có dạng rich result khi dữ liệu có sẵn |
| Clicks | Số lượt nhấp từ kết quả tìm kiếm |
| CTR | Tỷ lệ nhấp |
| Average position | Vị trí trung bình theo báo cáo |
| Organic sessions | Phiên truy cập organic tới landing page |
| Conversion | Đăng ký, đơn hàng, lead hoặc mục tiêu kinh doanh |

Không coi valid items là KPI cuối cùng. Một template có thể tạo hàng nghìn item hợp lệ nhưng không tạo thêm lượt hiển thị hoặc chuyển đổi có ý nghĩa.

### Dùng Search Console Performance

Nếu tính năng có Search appearance filter hoặc báo cáo phù hợp:
- Lọc theo dạng hiển thị.
- So sánh clicks và impressions.
- Phân tích truy vấn.
- Phân tách thiết bị và quốc gia.
- So sánh các giai đoạn tương đương.
- Đối chiếu với thay đổi nội dung và mùa vụ.

Một số dạng rich result không có bộ lọc hoặc báo cáo riêng. Hãy sử dụng những dữ liệu thực sự được Search Console cung cấp.

### Đánh giá trước và sau

Để tránh kết luận sai:
1. Chọn nhóm URL có nội dung tương đối ổn định.
2. Ghi dữ liệu nền trước khi triển khai.
3. Thêm markup và xác nhận Google phát hiện.
4. Chờ crawl và dữ liệu đủ để so sánh.
5. Theo dõi impressions, clicks, CTR và chuyển đổi.
6. So sánh với trang hoặc giai đoạn phù hợp.
7. Ghi lại yếu tố khác có thể ảnh hưởng như mùa vụ, giá, thứ hạng và thay đổi SERP.

Không khẳng định structured data làm tăng thứ hạng chỉ vì traffic tăng sau triển khai. Cần phân biệt tác động của cách hiển thị với các yếu tố SEO khác.

## 15. Các tình huống thực tế

### Tình huống A: Schema Markup Validator hợp lệ, Rich Results Test không phát hiện item

Có thể:
- Type được dùng không thuộc danh sách rich result Google hỗ trợ.
- Markup chỉ mô tả một thực thể phụ.
- JSON-LD có trong CMS nhưng không xuất ra HTML.
- Script được tạo sau một tương tác không được test thực hiện.

Cách xử lý:
1. Xem type có trong Search Gallery không.
2. Kiểm tra HTML render.
3. Kiểm tra loại item mà Rich Results Test hỗ trợ.
4. Xác định có thực sự cần rich result hay chỉ cần mô tả ngữ nghĩa.

### Tình huống B: Rich Results Test báo valid nhưng không thấy trên Google

Có thể:
- Trang chưa được index.
- Google chọn canonical khác.
- Truy vấn không kích hoạt dạng hiển thị đó.
- Google chọn kết quả văn bản.
- Trang chưa được crawl lại sau triển khai.
- Nội dung không đáp ứng đầy đủ chính sách chất lượng.

Cách xử lý:
1. URL Inspection.
2. Kiểm tra canonical và index.
3. Đọc chính sách tính năng.
4. Kiểm tra Manual Actions.
5. Theo dõi Search Console sau khi crawl lại.

### Tình huống C: Item hợp lệ nhưng có warning

Nếu warning là property khuyến nghị:
- Xem property đó có áp dụng không.
- Nếu có dữ liệu thật, bổ sung.
- Nếu không có, không tạo giá trị giả.
- Kiểm tra lại trải nghiệm và tính đầy đủ của thông tin.

Không nhất thiết phải xóa mọi warning mới được eligibility.

### Tình huống D: Markup có rating nhưng không có review hiển thị

Đây là vấn đề nội dung và chính sách, không chỉ là lỗi cú pháp. Xóa dữ liệu rating không có căn cứ, đồng bộ với review thật và kiểm tra lại hướng dẫn Review snippet hoặc Product tương ứng.

### Tình huống E: Rich result giảm sau khi đổi template

Kiểm tra:
- JSON-LD có còn được render không.
- Tên property có bị đổi không.
- Plugin có phát hai graph không.
- URL canonical có thay đổi không.
- Template mới có làm nội dung bị ẩn không.
- Search Console có tăng invalid items hoặc giảm valid items không.

## 16. Những lỗi tư duy thường gặp

| Nhận định sai | Cách hiểu đúng |
|---|---|
| JSON-LD hợp lệ thì Google phải hiển thị | Cú pháp chỉ là một lớp điều kiện |
| Schema.org có type nào thì Google cũng tạo rich result cho type đó | Chỉ các tính năng Google công bố hỗ trợ mới có hướng dẫn eligibility |
| Schema Markup Validator báo đúng là đủ | Validator không kiểm tra Google-specific feature requirements |
| Rich Results Test báo valid là chắc chắn lên SERP | Test xác nhận kỹ thuật trong phạm vi công cụ, không bảo đảm hiển thị |
| Warning nào cũng khiến item không hợp lệ | Cần phân biệt property bắt buộc và khuyến nghị |
| Càng nhiều property càng tốt | Chỉ thêm dữ liệu đúng, liên quan và có căn cứ |
| Thêm structured data sẽ tăng thứ hạng | Không xem markup là cam kết tăng ranking |
| Trang đã index thì rich result phải xuất hiện | Indexability và rich result appearance là hai lớp khác nhau |
| Markup ẩn vẫn có thể dùng nếu JSON đúng | Dữ liệu phải phản ánh nội dung phù hợp với người đọc |
| Chỉ cần kiểm tra một URL đại diện | Lỗi template có thể chỉ ảnh hưởng một số loại trang |
| Manual action structured data đồng nghĩa toàn site bị phạt ranking | Manual action này làm mất eligibility rich result; kết quả web thông thường có thể vẫn xuất hiện |
| Không thấy báo cáo riêng nghĩa là không có structured data | Không phải mọi type đều có báo cáo rich result riêng |

## 17. Quy trình nghiệm thu trước và sau triển khai

**Bước 1: Xác định tính năng mục tiêu**

Chọn rich result cụ thể trong Search Gallery. Đọc tài liệu riêng và xác nhận trang thuộc trường hợp sử dụng được hỗ trợ.

**Bước 2: Kiểm tra dữ liệu nguồn**

Đối chiếu CMS, nội dung hiển thị, giá, rating, ngày, ảnh và các thông tin liên quan. Loại dữ liệu không có căn cứ.

**Bước 3: Kiểm tra Schema.org**

Dùng Schema Markup Validator để xác nhận cú pháp, type, property và quan hệ graph.

**Bước 4: Kiểm tra Google feature**

Dùng Rich Results Test. Xử lý lỗi bắt buộc; xem xét warning dựa trên việc property có áp dụng và có dữ liệu thật hay không.

**Bước 5: Kiểm tra URL công khai**

Đảm bảo URL truy cập được, không bị chặn, không noindex ngoài ý muốn, canonical phù hợp và tài nguyên quan trọng có thể tải.

**Bước 6: Kiểm tra bằng URL Inspection**

Xem Google có thể crawl và render trang, kiểm tra trạng thái index và canonical được chọn.

**Bước 7: Triển khai theo mẫu nhỏ**

Đưa markup lên một nhóm URL đại diện trước. Kiểm tra không có lỗi ở các template khác nhau.

**Bước 8: Theo dõi Search Console**

Theo dõi báo cáo rich result nếu có, lỗi không phân tích được, manual actions và Performance report.

**Bước 9: Đánh giá hiển thị và hiệu quả**

So sánh impressions, clicks, CTR và conversion theo truy vấn, thiết bị và thời gian phù hợp.

**Bước 10: Duy trì**

Kiểm tra lại khi thay CMS, plugin, template, nguồn dữ liệu hoặc khi Google cập nhật Search Gallery và tài liệu tính năng.

## 18. Checklist phân biệt valid và eligible

### Schema.org và cú pháp

- [ ] JSON-LD hoặc định dạng markup có cú pháp hợp lệ.
- [ ] @context và @type đúng.
- [ ] Type và property phù hợp với Schema.org.
- [ ] Giá trị có đúng kiểu dữ liệu.
- [ ] Quan hệ giữa các node không mâu thuẫn.
- [ ] Schema Markup Validator đã được dùng khi cần.

### Google rich result

- [ ] Tính năng mục tiêu có trong Search Gallery hiện hành.
- [ ] Trang thuộc trường hợp sử dụng được hỗ trợ.
- [ ] Đã đọc tài liệu riêng cho type.
- [ ] Đủ property bắt buộc.
- [ ] Property khuyến nghị được thêm khi có dữ liệu thật.
- [ ] Rich Results Test phát hiện đúng item.
- [ ] Đã phân biệt error và warning.
- [ ] Không có dữ liệu giả hoặc không liên quan.

### Nội dung và chính sách

- [ ] Dữ liệu phản ánh nội dung hiển thị.
- [ ] Thông tin cập nhật và chính xác.
- [ ] Review, rating, giá và trạng thái có căn cứ.
- [ ] Ảnh liên quan, truy cập được và có thể crawl.
- [ ] Nội dung tuân thủ chính sách chung và chính sách riêng.
- [ ] Không có hành động thủ công liên quan structured data chưa xử lý.

### Crawl và index

- [ ] URL công khai truy cập được.
- [ ] Robots.txt không chặn ngoài ý muốn.
- [ ] Không có noindex ngoài ý muốn.
- [ ] Không yêu cầu đăng nhập cho nội dung cần crawl.
- [ ] Canonical phù hợp.
- [ ] Google render được nội dung và markup.
- [ ] URL Inspection đã được kiểm tra.
- [ ] Đã cho thời gian để crawl và xử lý lại.

### Theo dõi kết quả

- [ ] Đã kiểm tra báo cáo rich result nếu có.
- [ ] Đã theo dõi invalid items và valid items.
- [ ] Đã xem Manual Actions report.
- [ ] Đã theo dõi Performance report và Search appearance nếu có.
- [ ] Đã so sánh impressions, clicks, CTR và conversion.
- [ ] Đã ghi rõ kết quả kỹ thuật khác với kết quả hiển thị.
- [ ] Có lịch kiểm tra lại khi thay template hoặc chính sách.

## Tài liệu chính thức nên kiểm tra

- Google Search Gallery – danh sách tính năng structured data được hỗ trợ: https://developers.google.com/search/docs/appearance/structured-data/search-gallery
- General structured data guidelines – hướng dẫn chung và lý do rich result có thể không xuất hiện: https://developers.google.com/search/docs/appearance/structured-data/sd-policies
- Rich Results Test – công cụ và cách đọc kết quả: https://support.google.com/webmasters/answer/7445569
- Schema Markup Validator – kiểm tra từ vựng Schema.org: https://validator.schema.org/
- Profile page structured data – ví dụ và yêu cầu riêng: https://developers.google.com/search/docs/appearance/structured-data/profile-page
- Product structured data – phân biệt product snippets và merchant listings: https://developers.google.com/search/docs/appearance/structured-data/product

Các danh sách tính năng, thuộc tính bắt buộc và chính sách có thể thay đổi. Khi triển khai hoặc audit, hãy ưu tiên tài liệu chính thức hiện hành của đúng tính năng thay vì sao chép nguyên mẫu từ một bài hướng dẫn cũ.

## Kết luận

Dữ liệu có cấu trúc hợp lệ chỉ xác nhận rằng markup có thể được phân tích và phù hợp với từ vựng được kiểm tra. Khả năng hiển thị rich result còn phụ thuộc vào việc Google có hỗ trợ tính năng tương ứng, trang có đáp ứng thuộc tính bắt buộc và chính sách chất lượng hay không, URL có thể crawl và được lập chỉ mục hay không, và quyết định hiển thị của Google trong từng ngữ cảnh tìm kiếm.

Hãy dùng Schema Markup Validator để kiểm tra Schema.org, Rich Results Test để kiểm tra tính năng Google hỗ trợ, URL Inspection để xem Google truy cập và xử lý URL, rồi dùng Search Console để theo dõi báo cáo và hiệu suất. Không đồng nhất nhãn valid với kết quả đã hiển thị; không thêm dữ liệu giả để xóa warning; và không xem structured data là cam kết tăng thứ hạng. Quy trình tốt cần xác minh cả dữ liệu, nội dung, chính sách, crawl/index và kết quả tìm kiếm thực tế.
