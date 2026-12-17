# Lựa chọn kiểu dữ liệu phù hợp với trang và tính năng tìm kiếm mục tiêu

Dữ liệu có cấu trúc (structured data) là cách mô tả nội dung và thực thể trên website bằng một định dạng máy có thể đọc được. Chọn đúng kiểu dữ liệu giúp công cụ tìm kiếm hiểu trang nói về điều gì, các thực thể liên quan với nhau ra sao và trang có đáp ứng điều kiện của một số tính năng hiển thị nâng cao hay không.

Việc chọn kiểu dữ liệu không bắt đầu từ câu hỏi “muốn có rich result nào?” mà bắt đầu từ **trang thực sự cung cấp nội dung gì**. Sau đó mới đối chiếu với vocabulary của Schema.org và các tính năng tìm kiếm mà công cụ tìm kiếm hỗ trợ. Một type tồn tại trong Schema.org không đồng nghĩa Google có rich result tương ứng; markup hợp lệ cũng không bảo đảm rich result sẽ xuất hiện.

Trong SEO Fundamentals, lựa chọn đúng structured data cần kết hợp mục đích trang, nội dung hiển thị, thực thể chính, tính năng tìm kiếm mục tiêu và yêu cầu kỹ thuật. Không gắn `Product` cho bài viết chỉ để thử hiển thị giá, không thêm `FAQPage` vào mọi trang có vài câu hỏi, và không khai báo dữ liệu không có thật hoặc người dùng không thể kiểm chứng trên trang.

## 1. Hiểu hai lớp: Schema.org và tính năng tìm kiếm

### 1.1. Schema.org là vocabulary mô tả dữ liệu

Schema.org định nghĩa các type, property và quan hệ để mô tả những thực thể như tổ chức, người, sản phẩm, bài viết, sự kiện, địa điểm, công thức và video.

Ví dụ:

- `Organization` mô tả một tổ chức.
- `Person` mô tả một cá nhân.
- `Article` mô tả một bài viết.
- `Product` mô tả một sản phẩm.
- `Event` mô tả một sự kiện.
- `LocalBusiness` mô tả một doanh nghiệp có địa điểm hoặc hoạt động tại địa phương.
- `BreadcrumbList` mô tả đường dẫn phân cấp của trang.

Một type có thể có ích cho việc biểu diễn dữ liệu và kết nối thực thể ngay cả khi công cụ tìm kiếm không tạo ra một rich result riêng cho type đó.

### 1.2. Google Search Gallery mô tả tính năng được hỗ trợ

Google chỉ hỗ trợ một tập con các type/property của Schema.org cho những trải nghiệm tìm kiếm cụ thể. Tài liệu Search Gallery nêu các tính năng, điều kiện, property bắt buộc/khuyến nghị và ví dụ phù hợp.

Vì vậy cần phân biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Schema.org vocabulary | Bộ từ vựng rộng để mô tả dữ liệu có cấu trúc trên web. |
| Structured data hợp lệ | Markup đúng cú pháp và quan hệ theo vocabulary/schema áp dụng. |
| Google-supported structured data | Markup thuộc loại Google có tài liệu hỗ trợ cho tính năng tìm kiếm cụ thể. |
| Eligible for rich result | Trang đáp ứng các điều kiện kỹ thuật, nội dung và chính sách để được xem xét hiển thị nâng cao. |
| Rich result thực tế | Cách Google quyết định hiển thị tại một truy vấn, thiết bị và thời điểm cụ thể. |

Các khái niệm này không đồng nghĩa. Trang có thể có Schema.org hợp lệ nhưng không đủ điều kiện cho rich result của Google. Trang đủ điều kiện vẫn có thể không được hiển thị nâng cao vì Google quyết định theo nhiều yếu tố và không bảo đảm hiển thị.

### 1.3. Structured data không phải cách khai báo thứ hạng

Structured data giúp mô tả nội dung rõ ràng và có thể tạo điều kiện cho một số kết quả nâng cao. Nó không phải tín hiệu bảo đảm thứ hạng, không thay thế nội dung hữu ích, liên kết nội bộ, khả năng crawl/index hay trải nghiệm trang.

Không nên triển khai markup chỉ để “thêm càng nhiều càng tốt”. Chọn type chính xác, đủ property có căn cứ và quan hệ rõ ràng sẽ có giá trị hơn việc gắn nhiều type không liên quan.

## 2. Quy trình chọn kiểu dữ liệu

Trước khi viết JSON-LD, hãy trả lời các câu hỏi theo thứ tự.

### Bước 1: Trang này phục vụ mục đích gì?

Xác định loại trang và nội dung chính:

- Trang giới thiệu tổ chức hoặc thương hiệu.
- Trang hồ sơ tác giả/chuyên gia.
- Trang bài viết, tin tức hoặc hướng dẫn.
- Trang chi tiết sản phẩm.
- Trang cửa hàng/chi nhánh.
- Trang sự kiện.
- Trang công thức nấu ăn.
- Trang video.
- Trang tuyển dụng.
- Trang ứng dụng phần mềm.
- Trang hỏi đáp cộng đồng hoặc diễn đàn.
- Trang dữ liệu nghiên cứu.

Chọn type theo bản chất nội dung, không theo mẫu giao diện hoặc loại CMS. Một trang có layout giống sản phẩm chưa chắc là `Product`; một trang có danh sách câu hỏi chưa chắc đáp ứng `QAPage`.

### Bước 2: Thực thể hoặc chủ đề chính là gì?

Xác định main entity của trang. Ví dụ:

- Trang chi tiết sản phẩm: sản phẩm cụ thể.
- Bài viết: bài viết và tác giả.
- Trang chi nhánh: địa điểm kinh doanh cụ thể.
- Trang sự kiện: sự kiện có thời gian và địa điểm.
- Trang tuyển dụng: một vị trí công việc cụ thể.

Không đánh dấu nhiều thực thể không liên quan làm thực thể chính chỉ vì chúng cùng xuất hiện trong một template.

### Bước 3: Có tính năng tìm kiếm mục tiêu phù hợp không?

Đối chiếu trang với các trải nghiệm được tài liệu của công cụ tìm kiếm hỗ trợ, chẳng hạn Product snippets, Merchant listings, Article, Breadcrumb, Event, Recipe, Video, Job posting hoặc Review snippet.

Nếu không có tính năng tìm kiếm phù hợp, vẫn có thể dùng Schema.org để mô tả thực thể và quan hệ, nhưng không hứa hẹn một rich result cụ thể.

### Bước 4: Nội dung và property có hiện diện, chính xác không?

Mỗi property cần có căn cứ:

- Nội dung có hiển thị hoặc được người dùng tiếp cận trên trang không?
- Giá, tình trạng còn hàng, ngày sự kiện hoặc thời lượng có đúng thực tế không?
- Tác giả, tổ chức, địa chỉ và đánh giá có được xác minh không?
- Dữ liệu có nhất quán giữa HTML, giao diện, API và structured data không?
- Có property nào chỉ được điền để đáp ứng một ví dụ nhưng thực tế không có không?

Không tạo dữ liệu giả, đánh giá giả, giá giả, ngày giả hoặc thông tin không liên quan.

### Bước 5: Kiểm tra điều kiện và chính sách

Đọc tài liệu cho đúng tính năng mục tiêu. Xác định property bắt buộc, property khuyến nghị, điều kiện URL, loại nội dung, chính sách nội dung và giới hạn áp dụng. Yêu cầu có thể thay đổi theo thời gian, vì vậy cần kiểm tra tài liệu hiện hành trước khi phát hành.

### Bước 6: Chọn cách biểu diễn và quan hệ

Chọn JSON-LD, Microdata hoặc RDFa theo kiến trúc website. JSON-LD thường dễ quản lý vì có thể đặt trong script riêng và không phải gắn từng property vào HTML. Dù dùng định dạng nào, dữ liệu vẫn phải phản ánh nội dung thật.

## 3. Ma trận chọn type theo loại trang

Bảng dưới đây là điểm bắt đầu để chọn type. Cần kiểm tra yêu cầu của tính năng mục tiêu và chính sách hiện hành trước khi triển khai.

| Loại trang | Type thường phù hợp | Tính năng/giá trị tìm kiếm có thể liên quan | Lưu ý lựa chọn |
| --- | --- | --- | --- |
| Trang chủ/giới thiệu doanh nghiệp | `Organization`, type tổ chức cụ thể nếu phù hợp, `WebSite`, `WebPage` | Hiểu tổ chức, tên website, thông tin thương hiệu | Dùng thông tin chính thức, một thực thể tổ chức nhất quán. |
| Trang hồ sơ tác giả | `ProfilePage`, `Person` | Hiểu hồ sơ cá nhân khi đủ điều kiện | Trang phải thực sự tập trung vào một người và có thông tin hồ sơ hiển thị. |
| Bài viết/tin tức | `Article`, `BlogPosting`, `NewsArticle` | Article-related search experiences | Chọn subtype theo bản chất bài; không biến nội dung quảng cáo thành tin tức. |
| Trang chi tiết sản phẩm | `Product`, `Offer`, có thể `AggregateRating`/`Review` | Product snippets, Merchant listings, Review snippets | Giá, tình trạng hàng, biến thể và đánh giá phải đúng, có trên trang. |
| Trang danh mục sản phẩm | `CollectionPage`/`WebPage`, các `Product` cho từng sản phẩm nếu cấu trúc phù hợp | Hỗ trợ hiểu trang và sản phẩm | Không gắn một `Product` giả cho cả danh mục. |
| Trang cửa hàng/chi nhánh | `LocalBusiness` hoặc subtype phù hợp | Local business information và một số trải nghiệm liên quan | Mỗi địa điểm cần địa chỉ/thông tin đúng; phân biệt thương hiệu với từng chi nhánh. |
| Trang sự kiện | `Event` | Event experiences | Phải là sự kiện cụ thể, có thời gian, địa điểm/hình thức và thông tin vé phù hợp. |
| Trang công thức | `Recipe` | Recipe rich results | Cần công thức thực tế, nguyên liệu, hướng dẫn và dữ liệu liên quan. |
| Trang video | `VideoObject` | Video results | Video phải hiện diện, xem được và có thumbnail/tài nguyên hợp lệ. |
| Trang tuyển dụng | `JobPosting` | Job posting experiences | Mỗi URL phải là một vị trí thực, đang tuyển và thông tin còn hiệu lực. |
| Trang ứng dụng | `SoftwareApplication` | Software app/review-related experiences | Mô tả phần mềm thật, nền tảng và thông tin offer/review hợp lệ. |
| Trang hỏi đáp cộng đồng | `QAPage` | Q&A experiences khi đáp ứng điều kiện | Một câu hỏi chính với câu trả lời do người dùng đóng góp; không phải FAQ do biên tập viên tự viết. |
| Chủ đề thảo luận diễn đàn | `DiscussionForumPosting` | Discussion/forum experiences khi được hỗ trợ | Phản ánh bài đăng và tác giả/thời điểm thật. |
| Trang câu hỏi thường gặp | `FAQPage` | FAQ rich results bị giới hạn mạnh | Chỉ dùng khi nội dung thực sự là FAQ; Google giới hạn hiển thị FAQ rich results cho một số website uy tín thuộc lĩnh vực chính phủ/y tế. |
| Trang dữ liệu nghiên cứu | `Dataset` | Dataset search experiences khi đủ điều kiện | Cần mô tả dataset thực, nguồn, phân phối và metadata liên quan. |
| Trang phân cấp nội dung | `BreadcrumbList` | Breadcrumb rich result | Đường dẫn phải phản ánh vị trí thực tế của trang. |

Không phải mọi type trong bảng đều tạo ra rich result ở mọi thị trường hoặc mọi truy vấn. Một số type hữu ích chủ yếu để mô tả entity; một số tính năng có thể bị giới hạn, thay đổi hoặc ngừng hỗ trợ. Hãy kiểm tra Search Gallery trước khi cam kết kết quả hiển thị.

## 4. Nhóm type nền tảng để mô tả website và thực thể

### 4.1. `Organization`

Dùng cho tổ chức đứng sau website, ví dụ doanh nghiệp, tổ chức phi lợi nhuận, cơ quan hoặc thương hiệu có tư cách tổ chức phù hợp.

Property thường hữu ích:

- `name`: tên chính thức.
- `url`: website chính thức.
- `logo`: logo chính thức.
- `sameAs`: hồ sơ chính thức trên nền tảng khác.
- `contactPoint`: kênh liên hệ phù hợp.
- `address`: địa chỉ nếu phù hợp.

Ví dụ:

```json
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "@id": "https://www.example.com/#organization",
  "name": "Example Commerce",
  "url": "https://www.example.com/",
  "logo": "https://www.example.com/assets/logo.png",
  "sameAs": [
    "https://www.linkedin.com/company/example-commerce/"
  ]
}
```

Đây là dữ liệu minh họa. Chỉ khai báo hồ sơ xã hội chính thức mà tổ chức thực sự kiểm soát. Không dùng `Organization` để giả mạo một tổ chức khác hoặc tạo nhiều entity cho cùng một tổ chức mà không có lý do.

### 4.2. `Person` và `ProfilePage`

`Person` mô tả cá nhân như tác giả, chuyên gia hoặc người đại diện. `ProfilePage` mô tả trang tập trung vào một cá nhân hoặc hồ sơ. Nếu website có trang hồ sơ tác giả, có thể kết nối `ProfilePage` với `Person` bằng quan hệ phù hợp.

Không gán `Person` cho một byline không xác định hoặc dùng tên người nổi tiếng không liên quan để tăng độ tin cậy. Thông tin tác giả cần khớp nội dung hiển thị và hồ sơ thực tế.

### 4.3. `WebSite` và `WebPage`

`WebSite` mô tả website như một thực thể; `WebPage` mô tả một trang cụ thể. Chúng hữu ích làm lớp nền để kết nối trang với tổ chức, breadcrumb và thực thể chính.

Không nhầm `WebSite` với `WebPage`: website là toàn bộ site, còn mỗi URL thường đại diện một trang. Không dùng `WebSite` để mô tả mọi sản phẩm hoặc bài viết.

### 4.4. `BreadcrumbList`

`BreadcrumbList` mô tả vị trí của trang trong cấu trúc phân cấp. Mỗi mục dùng `ListItem` với `position`, `name` và `item` khi phù hợp.

Ví dụ:

```json
{
  "@context": "https://schema.org",
  "@type": "BreadcrumbList",
  "itemListElement": [
    {
      "@type": "ListItem",
      "position": 1,
      "name": "Trang chủ",
      "item": "https://www.example.com/"
    },
    {
      "@type": "ListItem",
      "position": 2,
      "name": "Điện tử",
      "item": "https://www.example.com/dien-tu/"
    },
    {
      "@type": "ListItem",
      "position": 3,
      "name": "Máy lọc không khí"
    }
  ]
}
```

Mục cuối có thể không cần `item` nếu đó là trang hiện tại. Breadcrumb trong markup phải khớp đường dẫn mà người dùng nhìn thấy; không tạo breadcrumb giả chỉ để nhồi từ khóa.

## 5. Chọn type cho bài viết và nội dung biên tập

### 5.1. `Article`, `BlogPosting` và `NewsArticle`

- `Article` là type tổng quát cho bài viết.
- `BlogPosting` phù hợp với bài đăng blog.
- `NewsArticle` phù hợp với nội dung tin tức.

Có thể chọn subtype cụ thể nếu nó phản ánh đúng bản chất nội dung. Không dùng `NewsArticle` cho landing page bán hàng hoặc bài quảng cáo chỉ vì muốn xuất hiện trong khu vực tin tức.

Property thường được sử dụng:

- `headline`.
- `image`.
- `datePublished` và `dateModified`.
- `author` và `publisher`.
- `mainEntityOfPage`.

Ví dụ:

```json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "@id": "https://www.example.com/huong-dan/chon-may-loc/#article",
  "headline": "Cách chọn máy lọc không khí cho căn hộ",
  "image": [
    "https://www.example.com/images/may-loc-cover-1200x800.jpg"
  ],
  "datePublished": "2026-05-12T08:00:00+07:00",
  "dateModified": "2026-05-15T10:30:00+07:00",
  "author": {
    "@type": "Person",
    "name": "Nguyễn An",
    "url": "https://www.example.com/tac-gia/nguyen-an/"
  },
  "publisher": {
    "@type": "Organization",
    "name": "Example Commerce",
    "url": "https://www.example.com/"
  },
  "mainEntityOfPage": "https://www.example.com/huong-dan/chon-may-loc/"
}
```

Ngày xuất bản và ngày sửa đổi phải phản ánh lịch sử thật. Không đổi `dateModified` mỗi lần build hoặc chỉ thay dấu câu để tạo tín hiệu cập nhật giả. Ảnh cần truy cập được, có chất lượng và tỷ lệ phù hợp với hướng dẫn của tính năng mục tiêu.

### 5.2. Bài viết không tự động là FAQ hoặc HowTo

Một bài hướng dẫn dài có thể là `Article` hoặc `BlogPosting`. Chỉ dùng `HowTo` khi trang thực sự mô tả quy trình từng bước và đáp ứng định nghĩa type; tuy nhiên Google đã ngừng hiển thị How-to rich results trong Search. Có thể vẫn dùng vocabulary khi cần mô tả dữ liệu cho hệ thống khác, nhưng không nên hứa hẹn rich result HowTo của Google.

Tương tự, một bài có vài câu hỏi ở cuối không tự động trở thành `FAQPage`. Chọn type theo cấu trúc và mục đích chính của trang.

## 6. Chọn type cho sản phẩm, offer và đánh giá

### 6.1. `Product`

Dùng `Product` cho một sản phẩm cụ thể được bán hoặc mô tả. Trang nên có thông tin sản phẩm rõ ràng, chẳng hạn tên, hình ảnh, mô tả, thương hiệu, mã định danh hoặc offer khi có.

Các property có thể liên quan:

- `name`, `image`, `description`.
- `brand`.
- `sku`, `gtin` hoặc mã định danh phù hợp.
- `offers`.
- `aggregateRating` và `review` khi đáp ứng điều kiện.

### 6.2. `Offer` và tình trạng bán

`Offer` mô tả điều kiện chào bán. Thông tin thường gặp gồm `price`, `priceCurrency`, `availability`, `url` và các điều kiện khác khi phù hợp.

Ví dụ:

```json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy lọc không khí A100",
  "image": "https://www.example.com/images/a100.jpg",
  "description": "Máy lọc không khí dùng cho phòng gia đình.",
  "sku": "A100",
  "brand": {
    "@type": "Brand",
    "name": "Example Home"
  },
  "offers": {
    "@type": "Offer",
    "url": "https://www.example.com/san-pham/a100/",
    "priceCurrency": "VND",
    "price": "3590000",
    "availability": "https://schema.org/InStock"
  }
}
```

Giá và tồn kho phải khớp nội dung người dùng nhìn thấy và trạng thái thực tế. Nếu có nhiều biến thể như màu hoặc kích thước, cần chọn mô hình `Product`/`ProductGroup` phù hợp với cách website trình bày từng biến thể; không gộp nhiều sản phẩm khác nhau vào một thực thể mơ hồ.

### 6.3. Product snippets và Merchant listings

Đây là hai trải nghiệm sản phẩm có yêu cầu và mục tiêu khác nhau:

- Product snippets có thể hiển thị thông tin sản phẩm trong kết quả tìm kiếm.
- Merchant listings hướng đến thông tin sản phẩm có thể mua, với các yêu cầu về offer và dữ liệu thương mại cụ thể.

Không mặc định chỉ cần một `Product` tối giản là đủ cho mọi trải nghiệm. Kiểm tra yêu cầu hiện hành về dữ liệu giá, tình trạng hàng, shipping, return policy, biến thể và các property bắt buộc/khuyến nghị cho mục tiêu cụ thể.

### 6.4. `AggregateRating` và `Review`

Chỉ khai báo đánh giá khi đánh giá thực sự tồn tại, có thể xem trên trang và được thu thập theo cách đáng tin cậy. Điểm trung bình và số lượng đánh giá phải khớp dữ liệu hiển thị.

Không tự tạo rating, không đánh dấu lời khen do doanh nghiệp tự viết thành review khách hàng và không đánh dấu đánh giá bị ẩn khỏi người dùng. Google có chính sách hạn chế review tự phục vụ (self-serving reviews) đối với `Organization` và `LocalBusiness` khi tổ chức kiểm soát trang chứa markup, kể cả khi widget lấy review từ bên thứ ba.

### 6.5. Khi không nên dùng `Product`

- Trang danh mục liệt kê nhiều sản phẩm nhưng không phải một sản phẩm cụ thể.
- Bài so sánh nhiều sản phẩm không đại diện cho một sản phẩm được bán.
- Bài đánh giá biên tập không có offer hoặc trang sản phẩm tương ứng, trừ khi nội dung thực sự mô tả một sản phẩm và đáp ứng điều kiện.
- Trang dịch vụ chung không phải sản phẩm vật lý/phần mềm cụ thể theo ngữ cảnh.

## 7. Chọn type cho doanh nghiệp địa phương

### 7.1. `LocalBusiness` và subtype

`LocalBusiness` mô tả doanh nghiệp có địa điểm hoặc hoạt động địa phương. Có thể dùng subtype cụ thể khi phù hợp, chẳng hạn `Restaurant`, `Store`, `Dentist` hoặc một loại hình Schema.org thích hợp.

Property thường có ích:

- `name`, `url`, `image`, `telephone`.
- `address` với `PostalAddress`.
- `geo` với tọa độ nếu có căn cứ.
- `openingHoursSpecification`.
- `priceRange`.
- `sameAs` cho hồ sơ chính thức.

### 7.2. Một thương hiệu và nhiều chi nhánh

Phân biệt tổ chức/brand với địa điểm cụ thể. Nếu doanh nghiệp có nhiều chi nhánh, mỗi trang chi nhánh nên mô tả đúng địa điểm tương ứng, có địa chỉ, điện thoại và giờ hoạt động riêng nếu có.

Không sao chép cùng một địa chỉ cho mọi chi nhánh. Không dùng một LocalBusiness chung để giả lập nhiều cửa hàng khác nhau. Nếu trang chỉ giới thiệu thương hiệu toàn quốc, `Organization` có thể phù hợp hơn `LocalBusiness`.

### 7.3. Trang không có địa điểm tiếp khách

Doanh nghiệp phục vụ online hoặc tại địa chỉ khách hàng không nhất thiết phải khai báo như cửa hàng có địa chỉ công khai. Chọn type và property phản ánh mô hình hoạt động thực tế, tuân thủ yêu cầu hiển thị địa chỉ và điều kiện của tính năng mục tiêu.

## 8. Chọn type cho sự kiện, công thức và video

### 8.1. `Event`

Dùng cho sự kiện cụ thể có lịch diễn ra, như hội thảo, buổi biểu diễn, lớp học có lịch, giải đấu hoặc sự kiện cộng đồng.

Thông tin thường cần:

- Tên và mô tả sự kiện.
- `startDate`, `endDate` với múi giờ rõ ràng.
- `eventStatus`.
- `eventAttendanceMode`.
- `location` hoặc thông tin sự kiện trực tuyến phù hợp.
- `organizer` và `offers` khi có.

Không dùng `Event` cho trang danh mục liệt kê nhiều sự kiện mà không mô tả một sự kiện cụ thể. Nếu sự kiện bị hoãn, hủy hoặc đổi địa điểm, cập nhật dữ liệu có cấu trúc cùng nội dung hiển thị.

### 8.2. `Recipe`

Dùng khi trang thực sự cung cấp một công thức nấu ăn. Nội dung có thể gồm nguyên liệu, hướng dẫn, thời gian chuẩn bị/nấu, hình ảnh, tác giả và thông tin dinh dưỡng nếu có.

Không đánh dấu bài nhà hàng, bài kể chuyện ẩm thực hoặc trang danh mục món ăn thành Recipe nếu không có công thức thực tế. Các bước hướng dẫn phải khớp nội dung hiển thị và có thứ tự rõ.

### 8.3. `VideoObject`

Dùng để mô tả video cụ thể. Các property thường có gồm `name`, `description`, `thumbnailUrl`, `uploadDate`, `duration`, `contentUrl` hoặc `embedUrl` phù hợp.

Video cần thực sự hiện diện trên trang, xem được và không chỉ là hình ảnh tĩnh hoặc liên kết đến một video không có trong nội dung. Thumbnail và URL video phải truy cập được. Với trang có nhiều video, xác định video chính và cấu trúc từng video đúng cách.

## 9. Chọn type cho tuyển dụng, phần mềm, hỏi đáp và dữ liệu

### 9.1. `JobPosting`

Dùng trên trang chi tiết của một vị trí tuyển dụng thực tế. Nội dung cần có thông tin công việc rõ ràng, tổ chức tuyển dụng, ngày đăng và thời hạn còn hiệu lực khi phù hợp, hình thức làm việc và địa điểm.

Không dùng `JobPosting` cho trang danh sách việc làm, trang tư vấn nghề nghiệp hoặc vị trí đã hết hạn nhưng vẫn đánh dấu đang tuyển. Khi vị trí đóng, cập nhật hoặc gỡ markup và xử lý URL phù hợp.

### 9.2. `SoftwareApplication`

Dùng để mô tả một ứng dụng/phần mềm cụ thể. Có thể cần tên, category, operating system, offer và đánh giá khi thực sự có. Không gắn type này cho mọi landing page dịch vụ công nghệ nếu trang không mô tả một ứng dụng cụ thể.

### 9.3. `QAPage`, `FAQPage` và `DiscussionForumPosting`

Ba type này không thể dùng thay thế nhau:

- `QAPage`: một trang tập trung vào một câu hỏi chính, thường có câu trả lời do người dùng đóng góp hoặc bình chọn.
- `FAQPage`: trang chứa các câu hỏi thường gặp và câu trả lời do website cung cấp.
- `DiscussionForumPosting`: một bài đăng/chủ đề trong diễn đàn hoặc cộng đồng thảo luận.

Không dùng `QAPage` cho danh sách FAQ do biên tập viên viết. Không dùng `FAQPage` cho diễn đàn nơi người dùng tự trả lời. Google đã giới hạn FAQ rich results chủ yếu cho các website chính phủ và y tế có uy tín; do đó phần lớn website không nên kỳ vọng FAQ rich result dù markup đúng. Hãy kiểm tra eligibility hiện hành.

### 9.4. `Dataset`

Dùng cho bộ dữ liệu có thể được mô tả như một dataset, chẳng hạn dữ liệu nghiên cứu, dữ liệu thống kê hoặc bộ dữ liệu công khai. Cần mô tả nguồn, chủ sở hữu, phạm vi, định dạng phân phối và thông tin cần thiết để người dùng hiểu dataset.

Không dùng `Dataset` cho mọi bảng dữ liệu hoặc infographic. Trang cần thực sự cung cấp hoặc mô tả một bộ dữ liệu có thể nhận diện.

## 10. Kết nối nhiều type bằng `@graph` và `@id`

Một trang có thể liên quan đến nhiều thực thể. Ví dụ trang bài viết có thể có `WebPage`, `Article`, `Person` (tác giả), `Organization` (nhà xuất bản) và `BreadcrumbList`. Điều đó không có nghĩa cần tạo nhiều bản sao của cùng một entity.

### 10.1. Dùng `@id` ổn định

`@id` giúp định danh một thực thể để các node tham chiếu cùng một đối tượng. Có thể dùng URL tuyệt đối kèm fragment ổn định, ví dụ:

- `https://www.example.com/#organization`
- `https://www.example.com/huong-dan/chon-may-loc/#webpage`
- `https://www.example.com/huong-dan/chon-may-loc/#article`

Không tạo `@id` mới tùy tiện ở mỗi lần render nếu đó là cùng một thực thể.

### 10.2. Ví dụ graph cho bài viết

```json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://www.example.com/#organization",
      "name": "Example Commerce",
      "url": "https://www.example.com/"
    },
    {
      "@type": "Person",
      "@id": "https://www.example.com/tac-gia/nguyen-an/#person",
      "name": "Nguyễn An",
      "url": "https://www.example.com/tac-gia/nguyen-an/"
    },
    {
      "@type": "WebPage",
      "@id": "https://www.example.com/huong-dan/chon-may-loc/#webpage",
      "url": "https://www.example.com/huong-dan/chon-may-loc/",
      "name": "Cách chọn máy lọc không khí cho căn hộ",
      "mainEntity": {
        "@id": "https://www.example.com/huong-dan/chon-may-loc/#article"
      },
      "isPartOf": {
        "@id": "https://www.example.com/#website"
      }
    },
    {
      "@type": "WebSite",
      "@id": "https://www.example.com/#website",
      "name": "Example Commerce",
      "url": "https://www.example.com/",
      "publisher": {
        "@id": "https://www.example.com/#organization"
      }
    },
    {
      "@type": "Article",
      "@id": "https://www.example.com/huong-dan/chon-may-loc/#article",
      "headline": "Cách chọn máy lọc không khí cho căn hộ",
      "author": {
        "@id": "https://www.example.com/tac-gia/nguyen-an/#person"
      },
      "publisher": {
        "@id": "https://www.example.com/#organization"
      },
      "mainEntityOfPage": {
        "@id": "https://www.example.com/huong-dan/chon-may-loc/#webpage"
      }
    }
  ]
}
```

Ví dụ minh họa cách liên kết entity. Khi triển khai thực tế, bổ sung property phù hợp với nội dung và yêu cầu tính năng; không sao chép dữ liệu mẫu nếu website không có tác giả, tổ chức hoặc quan hệ tương ứng.

### 10.3. Khi nào dùng `mainEntity`, `mainEntityOfPage` và `about`?

- `mainEntity`: thực thể chính được trang mô tả.
- `mainEntityOfPage`: trang chính đại diện cho một thực thể.
- `about`: chủ đề hoặc thực thể mà nội dung nói đến.

Chọn quan hệ theo ý nghĩa thực tế. Không dùng các property này như từ khóa để nhồi tên sản phẩm hoặc chủ đề không phải trọng tâm.

## 11. JSON-LD, Microdata và RDFa

### 11.1. JSON-LD

JSON-LD thường được khuyến nghị vì:

- Tách dữ liệu có cấu trúc khỏi markup trình bày.
- Dễ tạo từ CMS hoặc dữ liệu backend.
- Dễ kiểm tra và bảo trì.
- Hỗ trợ biểu diễn nhiều node qua `@graph`.

Ví dụ đặt trong HTML:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "WebPage",
  "name": "Trang giới thiệu"
}
</script>
```

Script JSON-LD cần chứa JSON hợp lệ. Không để comment JavaScript, dấu phẩy thừa hoặc giá trị `undefined` trong JSON.

### 11.2. Microdata và RDFa

Microdata và RDFa gắn metadata trực tiếp vào HTML element. Chúng có thể phù hợp với hệ thống hiện có, nhưng dễ bị sai khi template thay đổi hoặc nội dung được render từ nhiều component.

Không cần chuyển định dạng chỉ vì một định dạng khác phổ biến hơn. Điều quan trọng là markup hợp lệ, nội dung chính xác, được công cụ tìm kiếm hỗ trợ và có thể duy trì.

### 11.3. Không khai báo dữ liệu hai lần mâu thuẫn

Nếu website tạo JSON-LD từ backend và đồng thời có Microdata từ template cũ, hãy kiểm tra hai bản có mô tả cùng thực thể và cùng giá trị không. Hai khai báo xung đột về giá, tên, canonical hoặc ngày có thể khiến công cụ tìm kiếm khó xác định dữ liệu đúng.

## 12. Những nguyên tắc chất lượng bắt buộc

### 12.1. Phản ánh nội dung nhìn thấy

Structured data phải mô tả nội dung mà người dùng có thể tìm thấy trên trang. Không đánh dấu:

- Giá hoặc tồn kho không hiển thị.
- Đánh giá bị ẩn hoặc không có thật.
- FAQ không tồn tại trong nội dung.
- Sự kiện không có lịch diễn ra.
- Công thức không có nguyên liệu/hướng dẫn.
- Video không thể xem trên trang.
- Tác giả hoặc tổ chức không liên quan.

### 12.2. Chọn type cụ thể nhất nhưng đúng

Nếu nội dung là một nhà hàng, subtype `Restaurant` có thể mô tả cụ thể hơn `LocalBusiness`. Nếu là bài blog, `BlogPosting` có thể cụ thể hơn `Article`. Tuy nhiên, không chọn subtype cụ thể nếu nó không đúng bản chất.

### 12.3. Không lạm dụng property

Chỉ điền property có dữ liệu đáng tin cậy. Property khuyến nghị không phải lý do để bịa dữ liệu. Nếu thiếu một trường tùy chọn, bỏ qua hoặc cải thiện nguồn dữ liệu thay vì điền giá trị giả.

### 12.4. Dữ liệu phải cập nhật

Giá, tình trạng hàng, lịch sự kiện, việc làm còn tuyển, giờ mở cửa và thông tin khác có thể thay đổi. Cần đồng bộ markup khi dữ liệu nguồn thay đổi; không để schema mô tả một trạng thái đã lỗi thời.

### 12.5. Không dùng structured data để che giấu hoặc thao túng

Không tạo markup khác với nội dung người dùng nhìn thấy nhằm tạo lợi thế cho crawler. Không đánh dấu nội dung không liên quan, spam review, keyword stuffing hoặc giả mạo tổ chức/người dùng.

### 12.6. Một URL, một nội dung chính rõ ràng

Nếu trang có nhiều thành phần, hãy xác định thực thể chính và các thực thể hỗ trợ. Một trang sản phẩm có thể chứa tổ chức, breadcrumb và sản phẩm; sản phẩm vẫn là thực thể chính của trang chi tiết. Không biến tất cả thực thể phụ thành các đối tượng ngang hàng không có quan hệ.

## 13. Tính năng tìm kiếm và các giới hạn cần nhớ

### 13.1. Không phải type nào cũng có rich result

Schema.org có nhiều type không được Google dùng để tạo rich result. Có thể chúng vẫn hữu ích cho semantic web, hệ thống khác hoặc mô tả nội dung, nhưng không nên gắn kỳ vọng hiển thị nâng cao.

### 13.2. Một số tính năng bị giới hạn hoặc ngừng hỗ trợ

- FAQ rich results của Google bị giới hạn chủ yếu cho các website chính phủ và y tế có uy tín; website thông thường không nên kỳ vọng được hiển thị.
- How-to rich results đã bị Google loại bỏ khỏi Search. Type `HowTo` vẫn có thể tồn tại trong Schema.org nhưng không nên triển khai với kỳ vọng có How-to rich result của Google.
- Một tính năng có thể thay đổi yêu cầu, phạm vi quốc gia, thiết bị hoặc cách hiển thị.

Vì vậy, không lấy bài hướng dẫn cũ hoặc plugin SEO làm nguồn duy nhất. Kiểm tra Search Gallery và tài liệu chính thức vào thời điểm triển khai.

### 13.3. Structured data không bảo đảm hiển thị

Ngay cả khi markup hợp lệ và trang đủ điều kiện:

- Google có thể chọn không hiển thị rich result.
- Truy vấn hoặc thiết bị có thể không kích hoạt tính năng.
- Nội dung có thể không đáp ứng chính sách hoặc chất lượng.
- Hệ thống có thể chưa crawl lại sau cập nhật.
- Tính năng có thể không khả dụng ở thị trường hoặc giao diện cụ thể.

Không cam kết với khách hàng hoặc stakeholder rằng thêm schema chắc chắn tạo star rating, giá, FAQ hoặc rich result.

## 14. Quy trình kiểm tra trước khi phát hành

### Bước 1: Lập bản đồ loại trang

Nhóm URL theo template và mục đích: product detail, category, article, local location, event, job, video hoặc loại khác. Chọn URL mẫu cho từng template.

### Bước 2: Xác định type và tính năng mục tiêu

Ghi rõ:

- Trang nói về thực thể nào?
- Type Schema.org nào phản ánh chính xác?
- Google có tính năng tương ứng không?
- Tính năng cần property/điều kiện nào?
- Nếu không có rich result, structured data còn mang giá trị mô tả nào?

### Bước 3: Đối chiếu nội dung và nguồn dữ liệu

Kiểm tra từng property với CMS, database hoặc nguồn nghiệp vụ. Xác minh nội dung hiển thị, URL chuẩn, ảnh, ngày, giá, địa chỉ, trạng thái và quan hệ.

### Bước 4: Sinh markup từ nguồn chuẩn

Ưu tiên tạo JSON-LD từ cùng nguồn dữ liệu tạo giao diện. Tránh hard-code giá, tồn kho, ngày sự kiện hoặc thông tin tuyển dụng trong template.

### Bước 5: Kiểm tra cú pháp và tính hợp lệ

- JSON parse thành công.
- `@context`, `@type` và property đúng cấu trúc.
- URL và ngày ở định dạng hợp lệ.
- `@id` và quan hệ không xung đột.
- Không có duplicate entity hoặc giá trị mâu thuẫn.

### Bước 6: Kiểm tra bằng công cụ

- Rich Results Test: kiểm tra những loại structured data Google hỗ trợ cho rich results.
- Schema Markup Validator: kiểm tra vocabulary Schema.org rộng hơn.
- URL Inspection: xác minh trang được crawl/index và dữ liệu Google nhìn thấy khi phù hợp.
- Search Console enhancement reports: theo dõi lỗi/cảnh báo cho các tính năng được hỗ trợ và có báo cáo.

Một công cụ không phát hiện lỗi không đồng nghĩa markup chắc chắn được hiển thị. Mỗi công cụ có phạm vi kiểm tra riêng.

### Bước 7: Kiểm tra trên URL thực tế

Kiểm tra HTML được triển khai, không chỉ JSON trong môi trường local. Xác minh trang trả mã HTTP phù hợp, canonical đúng, tài nguyên cần thiết truy cập được và structured data xuất hiện trong rendered page khi cần.

### Bước 8: Theo dõi và cập nhật

Theo dõi Search Console, cảnh báo, lỗi dữ liệu và thay đổi nghiệp vụ. Khi giá, tồn kho, giờ mở cửa, lịch sự kiện hoặc việc làm thay đổi, cập nhật schema cùng dữ liệu hiển thị.

## 15. Ví dụ lựa chọn theo tình huống

### 15.1. Website bán lẻ có trang danh mục và trang sản phẩm

**Trang danh mục:** có danh sách nhiều sản phẩm, bộ lọc và mô tả nhóm. Dùng `CollectionPage`/`WebPage` để mô tả trang; các sản phẩm được liên kết bằng HTML crawlable. Không gắn một `Product` chung với tên danh mục.

**Trang chi tiết sản phẩm:** mô tả một sản phẩm, có giá và tình trạng hàng. Chọn `Product` cùng `Offer`, và thêm rating/review chỉ khi có đánh giá thật. Nếu có biến thể, xác định cấu trúc `ProductGroup`/`Product` phù hợp.

### 15.2. Website tin tức

Trang bài viết tin tức dùng `NewsArticle` nếu thực sự là bài báo. Tác giả, publisher, ngày xuất bản, ngày cập nhật và ảnh cần khớp giao diện. Trang chủ có thể mô tả `Organization` và `WebSite`; mỗi bài viết có `WebPage`/`Article` riêng.

### 15.3. Doanh nghiệp có nhiều chi nhánh

Trang giới thiệu thương hiệu mô tả `Organization`. Trang từng chi nhánh dùng `LocalBusiness` hoặc subtype phù hợp với địa chỉ và giờ hoạt động riêng. Không sao chép cùng một `LocalBusiness` với địa chỉ tổng đài lên tất cả URL địa phương.

### 15.4. Website tổ chức hội thảo

Trang của một hội thảo cụ thể dùng `Event`, với thời gian, múi giờ, địa điểm hoặc hình thức trực tuyến, trạng thái và thông tin vé nếu có. Trang lịch tổng hợp nhiều hội thảo không nên được đánh dấu như một sự kiện duy nhất.

### 15.5. Blog có phần hỏi đáp cuối bài

Nếu trang chính là bài hướng dẫn và cuối trang có vài câu hỏi do biên tập viên trả lời, type chính thường vẫn là `Article`/`BlogPosting`. Không đổi sang `QAPage`. Chỉ xem xét `FAQPage` nếu cấu trúc thật sự là FAQ, đồng thời hiểu rõ giới hạn rich result hiện tại của Google.

## 16. Những lỗi lựa chọn và triển khai thường gặp

- **Chọn type theo rich result mong muốn thay vì nội dung thật:** tạo markup không phù hợp.
- **Nhầm Schema.org hợp lệ với Google rich result eligibility:** kỳ vọng sai về hiển thị.
- **Gắn `Product` cho trang danh mục:** mô tả sai thực thể chính.
- **Gắn `NewsArticle` cho nội dung quảng cáo:** sai bản chất biên tập.
- **Dùng `QAPage` cho FAQ:** nhầm mô hình câu hỏi cộng đồng với FAQ do website quản lý.
- **Dùng FAQ/HowTo chỉ để lấy rich result:** bỏ qua giới hạn hoặc tính năng đã ngừng hỗ trợ.
- **Tạo review/rating giả:** vi phạm tính chính xác và chính sách.
- **Đánh dấu dữ liệu không hiển thị:** structured data không phản ánh trải nghiệm thực.
- **Dùng cùng địa chỉ cho mọi chi nhánh:** tạo thực thể địa phương sai.
- **Để giá/tồn kho/ngày sự kiện lỗi thời:** dữ liệu không còn khớp thực tế.
- **Tạo nhiều entity trùng nhau:** không có `@id` hoặc quan hệ nhất quán.
- **Hard-code markup trong template:** dữ liệu không cập nhật khi nguồn nghiệp vụ đổi.
- **Chỉ kiểm tra JSON local:** bỏ qua lỗi khi triển khai, render hoặc cache.
- **Coi Rich Results Test là chứng nhận hiển thị:** công cụ chỉ kiểm tra trong phạm vi của nó.
- **Thêm mọi type vào mọi trang:** tăng phức tạp nhưng không tăng độ chính xác.

## 17. Checklist nghiệm thu lựa chọn structured data

### Lựa chọn type

- [ ] Đã xác định mục đích và loại nội dung chính của trang.
- [ ] Đã xác định thực thể chính và các thực thể liên quan.
- [ ] Type phản ánh đúng nội dung thực tế và chọn subtype cụ thể khi phù hợp.
- [ ] Đã phân biệt Schema.org vocabulary với tính năng Google hỗ trợ.
- [ ] Đã kiểm tra điều kiện hiện hành của tính năng tìm kiếm mục tiêu.

### Chất lượng dữ liệu

- [ ] Mọi property đều có nguồn dữ liệu đáng tin cậy.
- [ ] Markup phản ánh nội dung người dùng nhìn thấy.
- [ ] Giá, tồn kho, rating, ngày, địa chỉ và trạng thái còn hiệu lực.
- [ ] Không có dữ liệu giả, review tự tạo hoặc nội dung không liên quan.
- [ ] Các entity và `@id` được kết nối nhất quán.

### Kỹ thuật và vận hành

- [ ] JSON-LD/Microdata/RDFa hợp lệ và không có khai báo xung đột.
- [ ] Đã kiểm tra bằng công cụ phù hợp với mục tiêu.
- [ ] Đã kiểm tra URL thực tế và rendered page.
- [ ] Canonical, robots và khả năng crawl không cản trở trang.
- [ ] Có quy trình cập nhật schema khi dữ liệu nghiệp vụ thay đổi.
- [ ] Theo dõi lỗi và enhancement report sau khi triển khai.
- [ ] Không cam kết rich result hoặc thứ hạng chỉ dựa trên việc thêm markup.

## Kết luận

Chọn kiểu dữ liệu bằng cách xác định đúng nội dung và thực thể chính của trang, sau đó đối chiếu với Schema.org và tính năng tìm kiếm được hỗ trợ. Dùng `Product` cho trang sản phẩm thật, `Article` cho bài viết, `LocalBusiness` cho địa điểm kinh doanh, `Event` cho sự kiện, `Recipe` cho công thức, `VideoObject` cho video và các type khác khi nội dung đáp ứng định nghĩa. Phân biệt markup hợp lệ với eligibility và rich result thực tế; kiểm tra property, chính sách, dữ liệu hiển thị và URL đã triển khai. Structured data chính xác giúp công cụ tìm kiếm hiểu nội dung và có thể mở ra trải nghiệm nâng cao, nhưng không bảo đảm hiển thị hay thứ hạng.
