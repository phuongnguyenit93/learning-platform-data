# Mô tả tổ chức, breadcrumb, Article, NewsArticle và thông tin địa điểm

Structured data (dữ liệu có cấu trúc) giúp công cụ tìm kiếm hiểu một trang đang nói về ai, nội dung thuộc loại nào, trang nằm ở đâu trong cấu trúc website và một địa điểm kinh doanh có thông tin gì. Thay vì chỉ đọc các chuỗi văn bản rời rạc, crawler có thể nhận được những quan hệ được mô tả bằng các kiểu dữ liệu và thuộc tính có tên rõ ràng.

Trong SEO, các kiểu Organization, BreadcrumbList, Article, NewsArticle, Place và LocalBusiness thường được dùng để mô tả thương hiệu, đường dẫn điều hướng, bài viết và địa điểm. Chúng có thể giúp Google hiểu rõ thực thể và nội dung, đồng thời một số kiểu có thể hỗ trợ tính đủ điều kiện cho cách hiển thị nâng cao trong Search. Tuy nhiên, dữ liệu có cấu trúc hợp lệ không bảo đảm Google sẽ hiển thị rich result, tạo Knowledge Panel hoặc cải thiện thứ hạng.

Bài học này hướng dẫn cách chọn kiểu dữ liệu đúng, liên kết thực thể bằng JSON-LD, khai báo thông tin tổ chức, breadcrumb, bài viết và địa điểm, rồi kiểm tra tính chính xác trước khi phát hành. Trọng tâm là mô tả đúng những gì người dùng nhìn thấy và giữ các thực thể, URL, tên, ngày tháng, địa chỉ nhất quán trên toàn website.

## 1. Structured data là gì và giúp SEO như thế nào?

Structured data là cách biểu diễn thông tin trên trang theo một cấu trúc chuẩn. Một trang có thể chứa văn bản tự nhiên, hình ảnh và liên kết cho người đọc; đồng thời có một lớp dữ liệu mô tả rằng:

- Website thuộc về tổ chức nào.
- Trang hiện tại có tiêu đề và URL nào.
- Trang nằm trong đường dẫn điều hướng nào.
- Nội dung là bài viết, tin tức hay một loại nội dung khác.
- Ai là tác giả và đơn vị xuất bản.
- Địa điểm kinh doanh có tên, địa chỉ, tọa độ và giờ hoạt động nào.

Structured data thường dùng vocabulary của Schema.org. Google đọc một số kiểu và thuộc tính để hiểu nội dung hoặc xác định điều kiện cho các tính năng tìm kiếm cụ thể.

### Phân biệt ba khái niệm

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Schema.org vocabulary | Bộ kiểu và thuộc tính dùng để mô tả thực thể | Organization, Article, Place |
| Structured data markup | Dữ liệu được nhúng vào trang bằng JSON-LD, Microdata hoặc RDFa | Một đối tượng NewsArticle trong HTML |
| Google rich result | Cách hiển thị nâng cao mà Google có thể chọn trong kết quả tìm kiếm | Breadcrumb hoặc thông tin bài viết |

Schema.org định nghĩa nhiều kiểu dữ liệu hơn số kiểu Google dùng để tạo rich result. Một kiểu hợp lệ trên Schema.org không đồng nghĩa kiểu đó có một rich result riêng trong Google Search.

### Lợi ích thực tế

- Giúp công cụ tìm kiếm phân biệt tổ chức với tác giả, cửa hàng với địa điểm, bài viết với trang điều hướng.
- Giúp mô tả các thuộc tính như logo, tác giả, ngày xuất bản, địa chỉ và giờ mở cửa theo cấu trúc rõ ràng.
- Có thể giúp Google hiểu và hiển thị một số thông tin phong phú hơn khi trang đáp ứng yêu cầu của tính năng tương ứng.
- Tạo một mô hình dữ liệu nhất quán để CMS, website và hệ thống nội bộ cùng sử dụng.

Structured data không thay thế nội dung hữu ích, liên kết nội bộ, khả năng crawl hoặc index. Nó cũng không phải cách thêm từ khóa ẩn để thao túng kết quả tìm kiếm.

## 2. Chọn định dạng và tổ chức JSON-LD

Google hỗ trợ ba định dạng chính:

- **JSON-LD:** dữ liệu JavaScript được đặt trong thẻ script với type application/ld+json.
- **Microdata:** thuộc tính được gắn trực tiếp vào phần tử HTML.
- **RDFa:** thuộc tính ngữ nghĩa được gắn vào HTML theo vocabulary.

Google khuyến nghị JSON-LD khi hệ thống cho phép vì dễ triển khai, dễ bảo trì và không phải trộn thuộc tính dữ liệu vào từng thẻ hiển thị.

### Cấu trúc JSON-LD cơ bản

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "name": "Công ty Ví dụ",
  "url": "https://www.example.com/"
}
</script>
~~~

Các thành phần:

- **@context:** vocabulary được sử dụng; thông thường là https://schema.org.
- **@type:** kiểu của đối tượng, ví dụ Organization hoặc Article.
- **@id:** định danh ổn định của một thực thể trong đồ thị dữ liệu.
- **Các thuộc tính khác:** mô tả tên, URL, hình ảnh, địa chỉ, tác giả hoặc quan hệ.

JSON-LD có thể được đặt trong head hoặc body. Dữ liệu được tạo bằng JavaScript cũng có thể được Google đọc nếu được render và truy cập đúng cách, nhưng nội dung quan trọng nên được kiểm tra trong HTML mà Google thực sự nhìn thấy.

### Dùng @id để nhận diện cùng một thực thể

@id là định danh cho một thực thể. Ví dụ, tổ chức có thể dùng:

https://www.example.com/#organization

Trang chủ, bài viết và trang chi nhánh có thể tham chiếu cùng định danh này. Khi đó, website có thể mô tả tổ chức một lần trong đồ thị và liên kết các đối tượng khác đến nó.

Không dùng một @id giống nhau cho hai cửa hàng ở hai địa chỉ khác nhau. Mỗi chi nhánh là một địa điểm riêng và nên có định danh riêng, chẳng hạn URL trang chi nhánh cộng fragment #localbusiness.

### Dùng @graph để mô tả nhiều đối tượng liên quan

@graph cho phép đặt nhiều đối tượng trong cùng một tài liệu JSON-LD. Ví dụ một trang bài viết có thể mô tả tổ chức xuất bản, tác giả, trang web, breadcrumb và bài viết.

~~~json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://www.example.com/#organization",
      "name": "Nhà xuất bản Ví dụ",
      "url": "https://www.example.com/"
    },
    {
      "@type": "WebPage",
      "@id": "https://www.example.com/kien-thuc/seo/#webpage",
      "url": "https://www.example.com/kien-thuc/seo/",
      "name": "Hướng dẫn SEO",
      "publisher": {
        "@id": "https://www.example.com/#organization"
      }
    }
  ]
}
~~~

Trong ví dụ này, WebPage.publisher trỏ đến cùng một tổ chức bằng @id. Không cần lặp lại một bản Organization khác với tên hoặc URL hơi khác.

## 3. Mô tả tổ chức bằng Organization

Organization mô tả một tổ chức như công ty, thương hiệu, trường học, tổ chức phi lợi nhuận hoặc đơn vị xuất bản. Google khuyến nghị đặt dữ liệu tổ chức trên trang chủ hoặc một trang mô tả tổ chức như trang Giới thiệu. Không bắt buộc phải lặp nguyên khối Organization trên mọi URL.

### Khi nào dùng Organization?

- Website công ty muốn mô tả pháp nhân hoặc thương hiệu đứng sau website.
- Website tin tức muốn mô tả đơn vị xuất bản.
- Website thương mại điện tử muốn mô tả cửa hàng trực tuyến.
- Website giáo dục muốn mô tả trường hoặc đơn vị đào tạo.
- Website dịch vụ muốn mô tả đơn vị cung cấp dịch vụ.

Hãy chọn subtype cụ thể nhất phù hợp với tổ chức. Ví dụ, website bán hàng trực tuyến có thể dùng OnlineStore; tổ chức báo chí có thể dùng NewsMediaOrganization. Nếu không có subtype phù hợp, dùng Organization.

### Các thuộc tính thường dùng

| Thuộc tính | Mô tả | Lưu ý |
|---|---|---|
| name | Tên chính thức hoặc tên thương hiệu | Dùng tên nhất quán với website |
| alternateName | Tên viết tắt hoặc tên thường gọi | Chỉ thêm nếu thực sự được sử dụng |
| url | URL chính thức | Dùng URL chuẩn HTTPS |
| logo | Logo đại diện | Ảnh phải truy cập được và thể hiện đúng logo |
| sameAs | Hồ sơ chính thức trên nền tảng khác | Chỉ liên kết tài khoản thuộc tổ chức |
| description | Mô tả tổ chức | Phản ánh đúng hoạt động thực tế |
| address | Địa chỉ vật lý hoặc địa chỉ thư tín nếu có | Dùng PostalAddress |
| telephone | Số điện thoại | Nên có mã quốc gia |
| email | Email liên hệ | Dùng địa chỉ tổ chức công khai |
| contactPoint | Kênh liên hệ theo mục đích | Ví dụ hỗ trợ khách hàng |
| legalName | Tên pháp lý | Chỉ dùng khi có dữ liệu chính xác |
| taxID | Mã số thuế | Chỉ khai báo khi phù hợp và chính xác |

Google không yêu cầu thuộc tính bắt buộc cho Organization; hãy thêm những thuộc tính phù hợp và có thể xác minh. Logo được Google khuyến nghị có kích thước tối thiểu 112 × 112 pixel, có thể crawl và index, và hiển thị rõ trên nền trắng.

### Ví dụ Organization

~~~json
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "@id": "https://www.example.com/#organization",
  "name": "Công ty Công nghệ Ví dụ",
  "alternateName": "Ví dụ Tech",
  "url": "https://www.example.com/",
  "logo": {
    "@type": "ImageObject",
    "url": "https://www.example.com/assets/logo.png",
    "width": 512,
    "height": 512
  },
  "description": "Đơn vị cung cấp giải pháp phần mềm cho doanh nghiệp.",
  "sameAs": [
    "https://www.linkedin.com/company/example-company/",
    "https://www.facebook.com/example-company/"
  ],
  "email": "contact@example.com",
  "telephone": "+84-28-1234-5678",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "123 Đường Ví dụ",
    "addressLocality": "Thành phố Hồ Chí Minh",
    "addressCountry": "VN"
  },
  "contactPoint": {
    "@type": "ContactPoint",
    "contactType": "customer support",
    "telephone": "+84-28-1234-5678",
    "email": "support@example.com",
    "availableLanguage": [
      "vi",
      "en"
    ]
  }
}
~~~

Địa chỉ và thông tin liên hệ trong ví dụ chỉ minh họa cấu trúc. Khi triển khai, thay bằng dữ liệu thực tế; không thêm mã bưu chính, mã số thuế, địa chỉ hoặc hồ sơ mạng xã hội nếu không xác minh được.

### Tổ chức và địa điểm kinh doanh không phải cùng một đối tượng

Một doanh nghiệp có thể có một tổ chức và nhiều chi nhánh. Organization mô tả đơn vị ở cấp tổ chức; LocalBusiness mô tả một địa điểm kinh doanh cụ thể. Không nên dùng một đối tượng Organization duy nhất để giả lập tất cả chi nhánh với các địa chỉ khác nhau.

## 4. Mô tả đường dẫn điều hướng bằng BreadcrumbList

Breadcrumb là đường dẫn cho biết trang hiện tại nằm ở đâu trong cấu trúc nội dung của website. Ví dụ:

Trang chủ › Thiết bị gia dụng › Máy lọc nước › Model A

Breadcrumb giúp người dùng hiểu ngữ cảnh và di chuyển lên các cấp nội dung cao hơn. BreadcrumbList mô tả đường dẫn đó dưới dạng danh sách các ListItem.

### Các thuộc tính chính

| Thuộc tính | Ý nghĩa |
|---|---|
| itemListElement | Danh sách các cấp breadcrumb |
| ListItem.position | Vị trí của cấp, bắt đầu từ 1 |
| ListItem.name | Tên hiển thị của cấp |
| ListItem.item | URL của cấp đó |

Một BreadcrumbList cần ít nhất hai ListItem để đủ điều kiện hiển thị breadcrumb theo tài liệu Google. Với phần tử cuối cùng, có thể bỏ item; Google sẽ dùng URL của trang chứa markup. Không bắt buộc thêm một ListItem riêng cho hostname hoặc trang hiện tại.

Google khuyến nghị breadcrumb phản ánh đường đi điển hình của người dùng, không nhất thiết sao chép máy móc cấu trúc URL. Nếu một trang có nhiều đường điều hướng hợp lý, có thể mô tả nhiều breadcrumb trail.

### Ví dụ BreadcrumbList

~~~json
{
  "@context": "https://schema.org",
  "@type": "BreadcrumbList",
  "itemListElement": [
    {
      "@type": "ListItem",
      "position": 1,
      "name": "Thiết bị gia dụng",
      "item": "https://www.example.com/thiet-bi-gia-dung/"
    },
    {
      "@type": "ListItem",
      "position": 2,
      "name": "Máy lọc nước",
      "item": "https://www.example.com/thiet-bi-gia-dung/may-loc-nuoc/"
    },
    {
      "@type": "ListItem",
      "position": 3,
      "name": "Model A"
    }
  ]
}
~~~

### Đồng bộ breadcrumb hiển thị và markup

Nếu giao diện hiển thị “Thiết bị gia dụng › Máy lọc nước › Model A”, dữ liệu có cấu trúc phải mô tả đúng các cấp đó. Không tạo breadcrumb ảo với những danh mục không xuất hiện trong trải nghiệm điều hướng hoặc không có ý nghĩa đối với người dùng.

Các URL ở breadcrumb cần là URL chuẩn, hoạt động và tương ứng với cấp điều hướng. Tránh dùng URL tham số, URL redirect hoặc hostname không chuẩn.

### Breadcrumb không phải URL hierarchy bắt buộc

Một website có thể có URL ngắn như /model-a/ nhưng breadcrumb vẫn là “Thiết bị gia dụng › Máy lọc nước › Model A”. Điều này hợp lý nếu phản ánh cách người dùng tìm và khám phá sản phẩm. Ngược lại, URL có nhiều cấp không có nghĩa mọi đoạn path đều cần xuất hiện trong breadcrumb.

## 5. Mô tả bài viết bằng Article

Article là kiểu tổng quát cho nội dung bài viết. Schema.org cũng có các subtype phổ biến:

- Article: bài viết tổng quát.
- NewsArticle: bài báo hoặc nội dung tin tức.
- BlogPosting: bài đăng blog.

Google dùng Article markup để hiểu tốt hơn tiêu đề, hình ảnh, tác giả và thời gian xuất bản/cập nhật. Dữ liệu này có thể hỗ trợ cách trình bày nội dung trong một số bề mặt tìm kiếm, nhưng không phải điều kiện bắt buộc để được xuất hiện trong Google News hoặc Top stories.

### Chọn đúng kiểu

| Loại nội dung | Kiểu phù hợp |
|---|---|
| Bài hướng dẫn hoặc bài phân tích tổng quát | Article |
| Bài đăng blog | BlogPosting |
| Tin tức, phóng sự, bài báo | NewsArticle |

Không dùng NewsArticle cho trang sản phẩm, trang danh mục, trang giới thiệu hoặc landing page chỉ vì muốn trang trông giống kết quả tin tức.

### Thuộc tính nên khai báo

| Thuộc tính | Mô tả | Cách dùng |
|---|---|---|
| headline | Tiêu đề bài viết | Ngắn gọn, khớp tiêu đề hiển thị |
| image | Ảnh đại diện bài viết | Dùng ảnh liên quan và có thể crawl |
| datePublished | Ngày giờ xuất bản lần đầu | ISO 8601, có múi giờ |
| dateModified | Ngày giờ sửa đổi gần nhất | Chỉ cập nhật khi có sửa đổi thực chất |
| author | Tác giả là Person hoặc Organization | Khai báo từng tác giả riêng |
| publisher | Đơn vị xuất bản | Tham chiếu Organization |
| mainEntityOfPage | Trang chính mô tả bài viết | Tham chiếu URL chuẩn |
| articleSection | Chuyên mục nội dung | Chỉ dùng nếu có phân loại thực |
| inLanguage | Ngôn ngữ | Ví dụ vi-VN |

Google không liệt kê thuộc tính bắt buộc cho Article rich result; các thuộc tính trong tài liệu là khuyến nghị. Nên cung cấp thông tin chính xác và đầy đủ thay vì thêm các trường không có dữ liệu đáng tin cậy.

### Ngày xuất bản và ngày cập nhật

datePublished là ngày xuất bản lần đầu, không phải ngày website được migrate hoặc ngày build lại. dateModified là thời điểm nội dung được cập nhật thực chất.

Ví dụ định dạng ISO 8601:

2026-12-15T09:30:00+07:00

Không thay datePublished mỗi lần chỉnh sửa bài. Không tự động cập nhật dateModified chỉ vì CMS rebuild hoặc thay đổi một thành phần không ảnh hưởng nội dung.

### Hình ảnh bài viết

Ảnh phải đại diện cho nội dung bài, truy cập được và không bị chặn crawl. Google khuyến nghị cung cấp nhiều phiên bản ảnh chất lượng cao với tỷ lệ 16:9, 4:3 và 1:1 khi có thể. Không dùng logo tổ chức làm ảnh bài viết nếu đó không phải ảnh đại diện thực sự của bài.

### Ví dụ Article

~~~json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "@id": "https://www.example.com/kien-thuc/seo-co-ban/#article",
  "mainEntityOfPage": {
    "@type": "WebPage",
    "@id": "https://www.example.com/kien-thuc/seo-co-ban/"
  },
  "headline": "SEO cơ bản: cách xây dựng nền tảng tìm kiếm bền vững",
  "description": "Giải thích các nền tảng SEO từ nhu cầu tìm kiếm đến nội dung và kỹ thuật.",
  "image": [
    "https://www.example.com/images/seo-guide-16x9.jpg",
    "https://www.example.com/images/seo-guide-4x3.jpg",
    "https://www.example.com/images/seo-guide-1x1.jpg"
  ],
  "datePublished": "2026-12-10T08:00:00+07:00",
  "dateModified": "2026-12-15T09:30:00+07:00",
  "author": {
    "@type": "Person",
    "name": "Nguyễn Minh An",
    "url": "https://www.example.com/tac-gia/nguyen-minh-an/"
  },
  "publisher": {
    "@type": "Organization",
    "@id": "https://www.example.com/#organization",
    "name": "Nhà xuất bản Ví dụ"
  },
  "articleSection": "Kiến thức SEO",
  "inLanguage": "vi-VN"
}
~~~

Ví dụ này minh họa cách biểu diễn. Tên tác giả, ngày giờ, ảnh, URL và publisher cần khớp với trang thực tế. Nếu tổ chức đã được định nghĩa ở nơi khác trong cùng đồ thị, chỉ cần tham chiếu @id thay vì tạo một tổ chức khác với dữ liệu khác nhau.

## 6. Mô tả tin tức bằng NewsArticle

NewsArticle là subtype của Article, dùng cho nội dung có bản chất là tin tức. Nó phù hợp với:

- Bản tin thời sự.
- Tin doanh nghiệp hoặc ngành nghề được biên tập như một bài báo.
- Phóng sự, bài tường thuật và nội dung báo chí.
- Tin thể thao hoặc sự kiện được xuất bản dưới dạng bài báo.

Không phải mọi trang có ngày xuất bản đều là NewsArticle. Một bài hướng dẫn dài hạn thường phù hợp với Article hoặc BlogPosting; một thông báo marketing không tự động trở thành tin tức.

### Quy tắc về tác giả

Google khuyến nghị:

- Khai báo tất cả tác giả xuất hiện trên trang.
- Mỗi tác giả có một đối tượng riêng trong mảng author.
- Dùng Person cho cá nhân và Organization cho tổ chức.
- Dùng name và url hoặc sameAs để giúp nhận diện tác giả.
- Không gộp nhiều người thành một chuỗi tên trong một đối tượng author.

Nếu bài có hai tác giả, dùng mảng hai đối tượng Person. Nếu bài do một ban biên tập hoặc tổ chức thực sự đứng tên, dùng Organization với tên phù hợp.

### Ví dụ NewsArticle

~~~json
{
  "@context": "https://schema.org",
  "@type": "NewsArticle",
  "@id": "https://www.example.com/tin-tuc/thi-truong-ban-le/#newsarticle",
  "mainEntityOfPage": {
    "@type": "WebPage",
    "@id": "https://www.example.com/tin-tuc/thi-truong-ban-le/"
  },
  "headline": "Thị trường bán lẻ ghi nhận thay đổi trong hành vi mua sắm",
  "image": [
    "https://www.example.com/images/retail-news-16x9.jpg",
    "https://www.example.com/images/retail-news-4x3.jpg",
    "https://www.example.com/images/retail-news-1x1.jpg"
  ],
  "datePublished": "2026-12-14T07:45:00+07:00",
  "dateModified": "2026-12-15T08:10:00+07:00",
  "author": [
    {
      "@type": "Person",
      "name": "Trần Thu Hà",
      "url": "https://www.example.com/tac-gia/tran-thu-ha/"
    },
    {
      "@type": "Person",
      "name": "Lê Quốc Bảo",
      "url": "https://www.example.com/tac-gia/le-quoc-bao/"
    }
  ],
  "publisher": {
    "@type": "Organization",
    "@id": "https://www.example.com/#organization"
  },
  "inLanguage": "vi-VN"
}
~~~

### Phân biệt publisher và author

- author: người hoặc tổ chức chịu trách nhiệm tạo nội dung.
- publisher: đơn vị xuất bản hoặc phát hành nội dung.

Một bài có thể do phóng viên viết (author) và được xuất bản bởi một tòa soạn (publisher). Không gán tên website vào author nếu website không phải tác giả thực tế.

### Không thao túng ngày và tính thời sự

Ngày trong structured data cần khớp với thông tin hiển thị trên trang. Không thay ngày xuất bản để làm bài cũ trông như tin mới. Nếu cập nhật nội dung, hãy giữ ngày xuất bản ban đầu và cập nhật ngày sửa đổi khi phù hợp.

NewsArticle markup không bảo đảm được xuất hiện trong Google News, Top stories hoặc một vị trí nổi bật. Các bề mặt này còn phụ thuộc hệ thống xếp hạng, chính sách nội dung và nhiều yếu tố khác.

## 7. Phân biệt Place, PostalAddress và GeoCoordinates

Place là kiểu Schema.org mô tả một thực thể có phạm vi vật lý tương đối cố định, ví dụ tòa nhà, công viên, cửa hàng hoặc một địa điểm. PostalAddress mô tả địa chỉ; GeoCoordinates mô tả tọa độ địa lý.

Ba kiểu này có quan hệ nhưng không thể thay thế nhau:

| Kiểu | Dùng để mô tả | Ví dụ thuộc tính |
|---|---|---|
| Place | Địa điểm vật lý | name, address, geo, containedInPlace |
| PostalAddress | Địa chỉ bưu chính | streetAddress, addressLocality, addressRegion, postalCode, addressCountry |
| GeoCoordinates | Vị trí địa lý | latitude, longitude |

### PostalAddress

Các thuộc tính thường dùng:

- streetAddress: số nhà, đường, đơn vị hoặc phần địa chỉ chi tiết.
- addressLocality: thành phố hoặc địa phương.
- addressRegion: tỉnh, bang hoặc vùng hành chính nếu có.
- postalCode: mã bưu chính nếu có và xác minh được.
- addressCountry: quốc gia; Google khuyến nghị mã ISO 3166-1 alpha-2, ví dụ VN.

Cách chia địa chỉ giữa locality, region và postal code phụ thuộc hệ thống địa chỉ từng quốc gia. Không sao chép máy móc ví dụ của quốc gia khác. Nếu một trường không áp dụng hoặc không có dữ liệu chính xác, có thể bỏ trường đó.

### GeoCoordinates

GeoCoordinates thường gồm:

- latitude: vĩ độ.
- longitude: kinh độ.

Với LocalBusiness rich result, Google khuyến nghị tọa độ có độ chính xác ít nhất năm chữ số thập phân. Tọa độ phải đúng với địa điểm thực tế, không lấy tọa độ trung tâm thành phố rồi gán cho mọi chi nhánh.

### Ví dụ Place

~~~json
{
  "@context": "https://schema.org",
  "@type": "Place",
  "@id": "https://www.example.com/dia-diem/trung-tam-trien-lam/#place",
  "name": "Trung tâm triển lãm Ví dụ",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "123 Đường Ví dụ",
    "addressLocality": "Thành phố Hồ Chí Minh",
    "addressCountry": "VN"
  },
  "geo": {
    "@type": "GeoCoordinates",
    "latitude": 10.00000,
    "longitude": 106.00000
  }
}
~~~

Tọa độ trong ví dụ là số giả định để minh họa định dạng, không đại diện cho một địa điểm thật. Khi triển khai, chỉ dùng tọa độ đã xác minh.

Place mô tả địa điểm theo vocabulary Schema.org. Nếu đó là cửa hàng, nhà hàng, phòng khám hoặc một doanh nghiệp có địa điểm phục vụ khách hàng, hãy cân nhắc subtype LocalBusiness cụ thể hơn để đáp ứng hướng dẫn của Google cho Local Business rich result.

## 8. Mô tả doanh nghiệp địa phương bằng LocalBusiness

LocalBusiness là subtype của Organization, mô tả một doanh nghiệp có địa điểm vật lý. Google khuyến nghị dùng subtype cụ thể nhất phù hợp, ví dụ:

- Store cho cửa hàng.
- Restaurant cho nhà hàng.
- Dentist cho phòng khám nha khoa.
- Hotel cho khách sạn.
- AutoRepair cho cơ sở sửa chữa ô tô.

Nếu không có subtype phù hợp, có thể dùng LocalBusiness.

### Thuộc tính bắt buộc cho Google LocalBusiness rich result

Google yêu cầu hai thuộc tính:

1. name: tên doanh nghiệp.
2. address: địa chỉ vật lý, khai báo bằng PostalAddress.

Các thuộc tính khuyến nghị khác có thể gồm:

- url: trang chính thức của địa điểm.
- telephone: số điện thoại của chi nhánh.
- image: ảnh đại diện địa điểm hoặc cơ sở kinh doanh.
- geo: tọa độ.
- openingHoursSpecification: giờ hoạt động.
- priceRange: khoảng giá nếu có.
- department: bộ phận hoặc đơn vị trực thuộc có thông tin riêng.

### Ví dụ LocalBusiness

~~~json
{
  "@context": "https://schema.org",
  "@type": "Store",
  "@id": "https://www.example.com/cua-hang/chi-nhanh-trung-tam/#localbusiness",
  "name": "Cửa hàng Ví dụ - Chi nhánh Trung tâm",
  "url": "https://www.example.com/cua-hang/chi-nhanh-trung-tam/",
  "image": [
    "https://www.example.com/images/store-front.jpg",
    "https://www.example.com/images/store-interior.jpg"
  ],
  "telephone": "+84-28-1234-5678",
  "address": {
    "@type": "PostalAddress",
    "streetAddress": "123 Đường Ví dụ",
    "addressLocality": "Thành phố Hồ Chí Minh",
    "addressCountry": "VN"
  },
  "geo": {
    "@type": "GeoCoordinates",
    "latitude": 10.00000,
    "longitude": 106.00000
  },
  "openingHoursSpecification": [
    {
      "@type": "OpeningHoursSpecification",
      "dayOfWeek": [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday"
      ],
      "opens": "08:30",
      "closes": "18:00"
    },
    {
      "@type": "OpeningHoursSpecification",
      "dayOfWeek": "Saturday",
      "opens": "09:00",
      "closes": "16:00"
    }
  ],
  "priceRange": "$$"
}
~~~

Tên, địa chỉ, số điện thoại, tọa độ, giờ mở cửa và khoảng giá trong ví dụ đều là dữ liệu minh họa. Không đưa dữ liệu giả vào website thật.

### Giờ hoạt động

openingHoursSpecification dùng một hoặc nhiều đối tượng OpeningHoursSpecification:

- dayOfWeek: ngày trong tuần.
- opens: giờ mở cửa theo định dạng giờ.
- closes: giờ đóng cửa.
- validFrom và validThrough: thời gian áp dụng cho lịch theo mùa hoặc giai đoạn đặc biệt.

Nếu chi nhánh đóng cửa vào một ngày, có thể biểu diễn theo hướng dẫn của Google với opens và closes cùng là 00:00. Với giờ qua nửa đêm, khai báo một khoảng giờ liên tục theo đúng hướng dẫn thay vì tách thành hai khoảng không chính xác.

Giờ hoạt động trong markup phải phản ánh thông tin thật và đồng bộ với trang chi nhánh. Không dùng giờ của trụ sở cho tất cả chi nhánh nếu từng nơi có lịch khác nhau.

## 9. Mô hình hóa tổ chức có nhiều chi nhánh

Một thương hiệu có thể có nhiều cửa hàng hoặc cơ sở. Mô hình dữ liệu nên tách:

- Một thực thể tổ chức đại diện thương hiệu hoặc doanh nghiệp.
- Một thực thể LocalBusiness cho mỗi địa điểm cụ thể.
- Một URL riêng cho mỗi chi nhánh khi người dùng cần thông tin, chỉ đường hoặc giờ hoạt động riêng.

### Ví dụ quan hệ

~~~mermaid
flowchart TD
    O[Organization: Thương hiệu Ví dụ]
    O --> B1[LocalBusiness: Chi nhánh A]
    O --> B2[LocalBusiness: Chi nhánh B]
    O --> B3[LocalBusiness: Chi nhánh C]
    B1 --> A1[Địa chỉ và giờ mở cửa A]
    B2 --> A2[Địa chỉ và giờ mở cửa B]
    B3 --> A3[Địa chỉ và giờ mở cửa C]
~~~

Mỗi chi nhánh có:

- @id duy nhất.
- Tên địa điểm thực tế.
- Địa chỉ và tọa độ riêng.
- Số điện thoại riêng nếu có.
- Giờ hoạt động riêng.
- URL trang chi nhánh.
- Ảnh đại diện phù hợp với địa điểm.

Có thể dùng parentOrganization để liên kết chi nhánh với tổ chức mẹ. Nếu có phòng ban trong cùng một cửa hàng, department có thể mô tả từng bộ phận khi tên hoặc giờ hoạt động khác nhau.

### Không gộp nhiều chi nhánh vào một LocalBusiness

Không tạo một đối tượng LocalBusiness với nhiều địa chỉ rồi dùng cùng một tọa độ và giờ hoạt động cho tất cả. Nếu mỗi cơ sở có vị trí riêng, hãy khai báo mỗi địa điểm như một thực thể riêng. Điều này giúp tránh nhầm lẫn giữa thương hiệu, địa điểm và thông tin vận hành.

## 10. Liên kết Organization, Article, Breadcrumb và LocalBusiness bằng @id

Các đối tượng không nên tồn tại như những mẩu JSON-LD rời rạc không có quan hệ. Hãy liên kết chúng theo thực thể:

- Article có publisher tham chiếu Organization.
- Article có author tham chiếu Person hoặc Organization.
- WebPage có breadcrumb tham chiếu BreadcrumbList.
- LocalBusiness có thể tham chiếu Organization mẹ qua parentOrganization.
- WebPage có mainEntity trỏ đến đối tượng chính của trang.

### Ví dụ đồ thị trên trang bài viết

~~~json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://www.example.com/#organization",
      "name": "Nhà xuất bản Ví dụ",
      "url": "https://www.example.com/",
      "logo": "https://www.example.com/assets/logo.png"
    },
    {
      "@type": "Person",
      "@id": "https://www.example.com/tac-gia/nguyen-minh-an/#person",
      "name": "Nguyễn Minh An",
      "url": "https://www.example.com/tac-gia/nguyen-minh-an/"
    },
    {
      "@type": "WebPage",
      "@id": "https://www.example.com/kien-thuc/seo-co-ban/#webpage",
      "url": "https://www.example.com/kien-thuc/seo-co-ban/",
      "name": "SEO cơ bản",
      "breadcrumb": {
        "@id": "https://www.example.com/kien-thuc/seo-co-ban/#breadcrumb"
      },
      "mainEntity": {
        "@id": "https://www.example.com/kien-thuc/seo-co-ban/#article"
      },
      "publisher": {
        "@id": "https://www.example.com/#organization"
      }
    },
    {
      "@type": "BreadcrumbList",
      "@id": "https://www.example.com/kien-thuc/seo-co-ban/#breadcrumb",
      "itemListElement": [
        {
          "@type": "ListItem",
          "position": 1,
          "name": "Kiến thức",
          "item": "https://www.example.com/kien-thuc/"
        },
        {
          "@type": "ListItem",
          "position": 2,
          "name": "SEO cơ bản"
        }
      ]
    },
    {
      "@type": "Article",
      "@id": "https://www.example.com/kien-thuc/seo-co-ban/#article",
      "mainEntityOfPage": {
        "@id": "https://www.example.com/kien-thuc/seo-co-ban/#webpage"
      },
      "headline": "SEO cơ bản",
      "datePublished": "2026-12-10T08:00:00+07:00",
      "dateModified": "2026-12-15T09:30:00+07:00",
      "author": {
        "@id": "https://www.example.com/tac-gia/nguyen-minh-an/#person"
      },
      "publisher": {
        "@id": "https://www.example.com/#organization"
      },
      "image": "https://www.example.com/images/seo-co-ban.jpg"
    }
  ]
}
~~~

Đây là một mô hình minh họa. WebPage, mainEntity, breadcrumb, publisher và mainEntityOfPage nên được dùng đúng ngữ nghĩa và khớp với nội dung thực. Nếu hệ thống CMS đã tạo Organization hoặc BreadcrumbList, hãy kiểm tra và tái sử dụng định danh thay vì tạo bản sao xung đột.

## 11. Chọn markup theo loại trang

Không phải mọi trang đều cần tất cả các kiểu dữ liệu. Hãy chọn đối tượng chính phản ánh mục đích của trang.

| Loại trang | Kiểu dữ liệu thường phù hợp | Có thể kết hợp |
|---|---|---|
| Trang chủ | Organization hoặc subtype phù hợp | WebSite, WebPage |
| Trang Giới thiệu | Organization | WebPage |
| Bài viết kiến thức | Article hoặc BlogPosting | BreadcrumbList, Organization, Person |
| Trang tin tức | NewsArticle | BreadcrumbList, Organization, Person |
| Trang danh mục | CollectionPage hoặc WebPage | BreadcrumbList |
| Trang chi nhánh | LocalBusiness hoặc subtype cụ thể | BreadcrumbList, Organization |
| Trang địa điểm không phải doanh nghiệp | Place | WebPage |
| Trang liên hệ của doanh nghiệp địa phương | LocalBusiness | Organization, WebPage |

### Nguyên tắc chọn

1. Xác định nội dung chính mà trang mô tả.
2. Chọn kiểu cụ thể nhất phù hợp với thực thể đó.
3. Chỉ thêm các kiểu phụ có quan hệ thật với nội dung.
4. Liên kết các thực thể bằng @id.
5. Không thêm một kiểu dữ liệu chỉ vì nó đang phổ biến hoặc có thể tạo một hình thức hiển thị khác.

## 12. Dữ liệu hiển thị phải khớp với markup

Một nguyên tắc quan trọng của Google là structured data phải mô tả nội dung người dùng có thể thấy trên trang. Nếu JSON-LD ghi một địa chỉ, giờ mở cửa, tác giả hoặc ngày xuất bản nhưng trang không thể hiện thông tin đó hoặc thông tin thực tế khác, markup có thể bị xem là gây hiểu nhầm.

### Những dữ liệu cần đối chiếu

| Dữ liệu trong markup | Nơi cần đối chiếu |
|---|---|
| Organization.name | Header, trang Giới thiệu, footer và tài liệu thương hiệu |
| Organization.logo | Logo hiển thị và file ảnh thực tế |
| sameAs | Hồ sơ chính thức do tổ chức sở hữu |
| BreadcrumbList | Breadcrumb hiển thị và điều hướng thực tế |
| Article.headline | H1 hoặc tiêu đề bài viết |
| Article.author | Byline và trang hồ sơ tác giả |
| datePublished/dateModified | Ngày hiển thị và lịch sử biên tập |
| Article.image | Ảnh đại diện bài viết |
| LocalBusiness.address | Trang chi nhánh và thông tin địa điểm công khai |
| telephone | Số điện thoại đang hoạt động |
| openingHoursSpecification | Lịch mở cửa thực tế |
| geo | Tọa độ đúng vị trí cơ sở |

### Thông tin địa điểm và NAP

NAP là Name, Address, Phone. Với doanh nghiệp địa phương, tên, địa chỉ và số điện thoại nên nhất quán giữa:

- Trang chi nhánh trên website.
- Structured data.
- Hồ sơ doanh nghiệp trên nền tảng bản đồ hoặc danh bạ.
- Thông tin liên hệ công khai.

Nếu có nhiều chi nhánh, cần giữ thông tin theo từng cơ sở. Không dùng số điện thoại tổng đài cho mọi địa điểm nếu số đó không phải kênh liên hệ của từng chi nhánh.

### Không đánh dấu dữ liệu không nhìn thấy

Không thêm:

- Địa chỉ giả để đủ thuộc tính LocalBusiness.
- Giờ mở cửa không đúng thực tế.
- Tác giả không tham gia viết bài.
- Đánh giá hoặc điểm sao tự tạo.
- Logo, ảnh hoặc thông tin không liên quan đến trang.
- Nội dung ẩn chỉ dành cho crawler.

## 13. Triển khai structured data trong CMS và website

### Tạo dữ liệu từ nguồn có thẩm quyền

Tốt nhất là lấy dữ liệu từ cùng một nguồn mà giao diện đang sử dụng:

- Organization từ cấu hình thương hiệu.
- Article từ CMS và hồ sơ tác giả.
- Breadcrumb từ cây nội dung.
- LocalBusiness từ hồ sơ từng chi nhánh.

Không nhập tên, ngày tháng, địa chỉ hoặc giờ mở cửa thủ công ở nhiều nơi nếu có thể đồng bộ từ một nguồn dữ liệu chuẩn.

### Template JSON-LD

~~~javascript
function buildArticleJsonLd(article, organization) {
  return {
    "@context": "https://schema.org",
    "@type": article.isNews ? "NewsArticle" : "Article",
    "@id": article.canonicalUrl + "#article",
    "mainEntityOfPage": {
      "@type": "WebPage",
      "@id": article.canonicalUrl
    },
    "headline": article.title,
    "datePublished": article.publishedAt,
    "dateModified": article.modifiedAt,
    "author": article.authors.map(function (author) {
      return {
        "@type": "Person",
        "name": author.name,
        "url": author.profileUrl
      };
    }),
    "publisher": {
      "@id": organization.id
    },
    "image": article.images
  };
}
~~~

Đây là pseudocode JavaScript. Trước khi render, cần xác thực dữ liệu đầu vào, định dạng ngày ISO 8601, URL tuyệt đối, danh sách tác giả và hình ảnh. Không tạo dateModified bằng thời gian build nếu nội dung không thay đổi.

### Không hard-code dữ liệu theo từng URL

Một template Article có thể phục vụ hàng nghìn bài. Nếu tên tác giả, canonical hoặc ngày được hard-code, dữ liệu sẽ sai trên các URL khác. Hãy lấy giá trị từ đối tượng nội dung hiện tại và kiểm tra các trường thiếu trước khi sinh markup.

### Tránh nhiều plugin tạo markup trùng lặp

Một số CMS hoặc plugin SEO có thể tự sinh Organization, Article và BreadcrumbList. Nếu thêm một plugin khác hoặc viết JSON-LD thủ công, trang có thể xuất hiện:

- Hai Organization khác @id nhưng cùng tên.
- Hai BreadcrumbList với thứ tự khác nhau.
- Article và NewsArticle cùng mô tả một bài.
- Hai publisher với logo hoặc URL khác nhau.
- LocalBusiness lặp lại với địa chỉ cũ.

Hãy kiểm kê markup do theme, CMS, plugin và ứng dụng custom tạo ra. Chọn một nguồn chịu trách nhiệm chính cho mỗi đối tượng và hợp nhất dữ liệu khi cần.

## 14. Các lỗi JSON-LD và lỗi ngữ nghĩa thường gặp

| Lỗi | Vì sao có vấn đề | Cách sửa |
|---|---|---|
| Sai dấu phẩy hoặc dấu ngoặc JSON | Parser không đọc được dữ liệu | Kiểm tra cú pháp JSON |
| Dùng sai @type | Mô tả sai bản chất nội dung | Chọn type phù hợp nhất |
| Dùng Organization cho cá nhân | Sai kiểu thực thể | Dùng Person |
| NewsArticle cho trang sản phẩm | Nội dung không phải tin tức | Dùng Product hoặc kiểu phù hợp |
| Breadcrumb thiếu position hoặc trùng position | Thứ tự điều hướng không rõ | Dùng position liên tiếp từ 1 |
| Breadcrumb không khớp giao diện | Dữ liệu gây hiểu nhầm | Đồng bộ breadcrumb hiển thị |
| Article dùng ngày build làm dateModified | Ngày cập nhật không phản ánh nội dung | Dùng lịch sử sửa đổi thực |
| Nhiều tác giả gộp thành một chuỗi | Khó nhận diện từng người | Tạo từng Person riêng |
| Publisher trùng author | Quan hệ tạo và xuất bản bị nhầm | Phân biệt đúng vai trò |
| Ảnh không crawl được | Google không truy cập được ảnh | Kiểm tra URL và quyền truy cập |
| LocalBusiness thiếu địa chỉ vật lý | Không đáp ứng yêu cầu rich result | Khai báo địa chỉ thật hoặc không dùng LocalBusiness |
| Một LocalBusiness cho nhiều chi nhánh | Dữ liệu địa điểm nhập nhằng | Mỗi địa điểm có thực thể riêng |
| Tọa độ lấy từ trung tâm thành phố | Không đại diện cho cơ sở | Dùng tọa độ đã xác minh |
| Giờ mở cửa không cập nhật | Người dùng nhận thông tin sai | Đồng bộ lịch hoạt động |
| sameAs trỏ đến hồ sơ không chính thức | Nhận diện tổ chức không đáng tin | Chỉ dùng hồ sơ xác thực |
| Lặp markup từ nhiều plugin | Có dữ liệu xung đột | Hợp nhất nguồn sinh |
| Thêm thuộc tính không có dữ liệu | Markup thiếu chính xác | Chỉ khai báo thông tin có thật |

## 15. Quy trình kiểm tra và xác thực

Kiểm tra structured data cần nhiều bước. Công cụ báo không có lỗi cú pháp không có nghĩa dữ liệu đúng với nội dung hoặc chắc chắn xuất hiện trong Search.

### Bước 1: Kiểm tra JSON

- Kiểm tra dấu ngoặc, dấu phẩy và dấu nháy.
- Kiểm tra chuỗi URL tuyệt đối.
- Kiểm tra ngày tháng và múi giờ.
- Kiểm tra kiểu dữ liệu của từng thuộc tính.
- Kiểm tra @id có duy nhất và nhất quán.

### Bước 2: Dùng Rich Results Test

Dùng Google Rich Results Test để xem Google có nhận diện các loại rich result được hỗ trợ trên URL hoặc đoạn mã hay không:

https://search.google.com/test/rich-results

Lưu ý:

- Công cụ chỉ kiểm tra các loại rich result mà Google hỗ trợ.
- Một số kiểu Schema.org hợp lệ nhưng không có rich result riêng.
- Không có lỗi kỹ thuật không đồng nghĩa đủ điều kiện chất lượng.
- Công cụ không thể xác minh mọi thông tin có đúng với doanh nghiệp hoặc nội dung hay không.

### Bước 3: Dùng Schema Markup Validator

Dùng Schema Markup Validator để kiểm tra vocabulary Schema.org rộng hơn, kể cả những kiểu không có rich result của Google:

https://validator.schema.org/

Rich Results Test và Schema Markup Validator có mục tiêu khác nhau; có thể dùng cả hai khi cần.

### Bước 4: Kiểm tra URL Inspection

Sau khi triển khai lên môi trường công khai:

1. Mở URL Inspection trong Google Search Console.
2. Kiểm tra URL có thể crawl và index không.
3. Kiểm tra HTML được render.
4. Xác nhận structured data xuất hiện trong phiên bản Google nhìn thấy.
5. Kiểm tra lỗi tài nguyên, robots và canonical.
6. Yêu cầu crawl lại nếu cần sau khi đã sửa.

### Bước 5: Theo dõi Search Console

Theo dõi các báo cáo rich result tương ứng nếu Google cung cấp, lỗi dữ liệu có cấu trúc không phân tích được và Manual Actions. Sau khi sửa, xác nhận lại bằng công cụ và theo dõi khi Google crawl lại.

## 16. Quy trình triển khai theo từng loại đối tượng

### Organization

1. Xác định tên chính thức và tên thương hiệu.
2. Chọn subtype phù hợp.
3. Xác định URL và logo chính thức.
4. Kiểm tra địa chỉ, điện thoại, email và hồ sơ sameAs.
5. Tạo một @id ổn định.
6. Đặt markup trên trang chủ hoặc trang Giới thiệu.
7. Kiểm tra không có plugin tạo một Organization khác xung đột.

### BreadcrumbList

1. Xác định đường dẫn điều hướng điển hình.
2. Đối chiếu với breadcrumb hiển thị.
3. Tạo ListItem theo thứ tự.
4. Bắt đầu position từ 1.
5. Dùng URL chuẩn cho các cấp trung gian.
6. Kiểm tra trang cuối và số lượng phần tử.
7. Kiểm tra nhiều template để bảo đảm thứ tự nhất quán.

### Article và NewsArticle

1. Phân loại nội dung là bài tổng quát, blog hay tin tức.
2. Lấy headline, ảnh và URL chuẩn từ CMS.
3. Lấy tác giả từ hồ sơ thực.
4. Lấy publisher từ Organization.
5. Lấy ngày xuất bản lần đầu và ngày sửa đổi thực.
6. Kiểm tra timezone và định dạng ISO 8601.
7. Kiểm tra markup khớp byline và nội dung hiển thị.

### Place và LocalBusiness

1. Xác định đối tượng là địa điểm chung hay doanh nghiệp có cơ sở.
2. Chọn Place hoặc subtype LocalBusiness cụ thể.
3. Xác minh tên và địa chỉ vật lý.
4. Lấy tọa độ chính xác nếu có.
5. Xác minh số điện thoại, giờ hoạt động và URL.
6. Tạo một thực thể riêng cho mỗi chi nhánh.
7. Kiểm tra trang chi nhánh có hiển thị cùng thông tin.

## 17. Ví dụ thực hành: website tin tức

Một website tin tức có trang chủ, trang chuyên mục và các bài viết do phóng viên xuất bản.

### Mô hình đề xuất

- Trang chủ: Organization hoặc NewsMediaOrganization.
- Trang chuyên mục: CollectionPage/WebPage và BreadcrumbList.
- Trang bài viết: NewsArticle, BreadcrumbList, Person author và Organization publisher.
- Trang hồ sơ tác giả: Person hoặc ProfilePage nếu phù hợp.

### Các dữ liệu cần đồng bộ

- Tên tòa soạn trên trang Giới thiệu và Organization.
- Logo chính thức.
- URL hồ sơ tác giả và byline.
- Headline và ảnh đại diện.
- DatePublished và DateModified.
- Canonical của bài viết.
- Breadcrumb phản ánh chuyên mục.

Không dùng NewsArticle cho trang chủ hoặc trang danh mục. Không khai báo một phóng viên là publisher nếu tòa soạn là đơn vị phát hành.

## 18. Ví dụ thực hành: doanh nghiệp có nhiều chi nhánh

Một thương hiệu bán lẻ có một tổ chức mẹ và ba cửa hàng ở các khu vực khác nhau.

### Mô hình đề xuất

- Trang chủ: Organization hoặc OnlineStore mô tả thương hiệu.
- Trang danh sách cửa hàng: CollectionPage hoặc WebPage.
- Mỗi trang chi nhánh: một LocalBusiness hoặc subtype phù hợp.
- Mỗi chi nhánh có địa chỉ, tọa độ, số điện thoại và giờ hoạt động riêng.
- Mỗi LocalBusiness tham chiếu tổ chức mẹ qua parentOrganization nếu quan hệ đó đúng.

### Kiểm tra nhất quán

| Dữ liệu | Tổ chức mẹ | Chi nhánh A | Chi nhánh B |
|---|---|---|---|
| Tên | Tên thương hiệu | Tên cửa hàng A | Tên cửa hàng B |
| URL | Trang chủ | Trang chi nhánh A | Trang chi nhánh B |
| Địa chỉ | Trụ sở nếu có | Địa chỉ A | Địa chỉ B |
| Điện thoại | Tổng đài nếu có | Số A | Số B |
| Giờ mở cửa | Không nhất thiết có | Lịch A | Lịch B |
| @id | Organization ID | ID A riêng | ID B riêng |

Không dùng một địa chỉ văn phòng đăng ký làm địa chỉ cho mọi cửa hàng nếu địa điểm phục vụ khách hàng nằm ở nơi khác.

## 19. Đo lường và xử lý khi rich result không xuất hiện

Nếu markup hợp lệ nhưng rich result chưa xuất hiện, kiểm tra theo thứ tự:

1. Kiểu dữ liệu có được Google hỗ trợ cho rich result mong muốn không?
2. Trang có đủ thuộc tính bắt buộc theo tài liệu của kiểu đó không?
3. Trang có được index và crawl bình thường không?
4. Structured data có nằm trên trang mô tả đối tượng không?
5. Dữ liệu có khớp nội dung hiển thị không?
6. Ảnh và URL có truy cập được không?
7. Có lỗi chính sách hoặc Manual Action không?
8. Google đã crawl lại sau khi cập nhật chưa?
9. Rich result có đang được hiển thị cho truy vấn, thiết bị hoặc khu vực đó không?

Google có quyền quyết định cách hiển thị kết quả. Ngay cả khi Rich Results Test không báo lỗi, Google vẫn có thể chọn hiển thị kết quả văn bản thông thường. Structured data cho phép đủ điều kiện; nó không buộc công cụ tìm kiếm phải hiển thị một kiểu kết quả cụ thể.

## 20. Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| Có Schema.org là chắc chắn có rich result | Google chỉ hỗ trợ một số tính năng và có quyền quyết định hiển thị |
| Organization phải xuất hiện trên mọi trang | Google khuyến nghị trang chủ hoặc một trang mô tả tổ chức |
| Breadcrumb phải giống URL | Nên phản ánh đường đi người dùng |
| Mọi bài có ngày xuất bản đều là NewsArticle | Chọn type theo bản chất nội dung |
| Author và publisher là một | Author tạo nội dung; publisher phát hành |
| Có Place là đủ cho LocalBusiness rich result | Cần dùng LocalBusiness phù hợp và các trường bắt buộc |
| Một LocalBusiness có thể mô tả nhiều chi nhánh | Mỗi địa điểm cần thực thể riêng |
| Tọa độ có thể lấy gần đúng | Tọa độ cần đại diện cho vị trí thật |
| Có thể khai báo dữ liệu không hiển thị | Markup phải phản ánh nội dung người dùng thấy |
| Rich Results Test không lỗi nghĩa là SEO hoàn hảo | Cần kiểm tra chất lượng, chính sách, crawl và index |

## 21. Checklist kiểm tra structured data

### Mô hình dữ liệu

- [ ] Đã xác định đúng thực thể chính của trang.
- [ ] Đã chọn type cụ thể và đúng ngữ nghĩa.
- [ ] Đã dùng @context Schema.org.
- [ ] Đã tạo @id ổn định cho các thực thể dùng lại.
- [ ] Đã liên kết Organization, WebPage, Article và LocalBusiness khi phù hợp.
- [ ] Không có đối tượng trùng hoặc xung đột từ nhiều plugin.

### Organization

- [ ] Tên và tên thay thế chính xác.
- [ ] URL và logo là chính thức.
- [ ] sameAs chỉ trỏ đến hồ sơ chính thức.
- [ ] Địa chỉ và thông tin liên hệ có thể xác minh.
- [ ] Markup nằm trên trang phù hợp.

### BreadcrumbList

- [ ] Có ít nhất hai ListItem.
- [ ] position bắt đầu từ 1 và tăng liên tục.
- [ ] name khớp breadcrumb hiển thị.
- [ ] item dùng URL chuẩn cho cấp trung gian.
- [ ] Phần tử cuối có thể bỏ item nếu phù hợp.

### Article và NewsArticle

- [ ] Chọn đúng Article, BlogPosting hoặc NewsArticle.
- [ ] Headline khớp tiêu đề.
- [ ] Author dùng Person hoặc Organization phù hợp.
- [ ] Tất cả tác giả hiển thị đều có trong markup.
- [ ] Publisher tham chiếu đúng Organization.
- [ ] datePublished là ngày xuất bản lần đầu.
- [ ] dateModified phản ánh lần sửa đổi thực chất.
- [ ] Ảnh liên quan và có thể crawl.
- [ ] Canonical và mainEntityOfPage thống nhất.

### Place và LocalBusiness

- [ ] Đã phân biệt Place với LocalBusiness.
- [ ] LocalBusiness có name và địa chỉ vật lý.
- [ ] Dùng subtype cụ thể nếu có.
- [ ] Mỗi chi nhánh có @id riêng.
- [ ] Tọa độ chính xác.
- [ ] Số điện thoại và giờ mở cửa đúng thực tế.
- [ ] Trang chi nhánh hiển thị cùng dữ liệu.

### Kiểm thử và vận hành

- [ ] JSON-LD parse hợp lệ.
- [ ] Rich Results Test đã được chạy khi có rich result phù hợp.
- [ ] Schema Markup Validator đã được dùng khi cần kiểm tra vocabulary rộng.
- [ ] URL Inspection xác nhận Google nhìn thấy markup.
- [ ] Không bị robots.txt, noindex hoặc login chặn.
- [ ] Có quy trình cập nhật dữ liệu khi tổ chức, tác giả hoặc địa điểm thay đổi.
- [ ] Có người chịu trách nhiệm và lịch rà soát.

## 22. Tài liệu tham khảo và nguyên tắc cập nhật

Tài liệu của Google và Schema.org có thể thay đổi theo thời gian. Trước khi triển khai, hãy đối chiếu các nguồn chính thức:

- Google Search Central, Organization structured data: https://developers.google.com/search/docs/appearance/structured-data/organization
- Google Search Central, Breadcrumb structured data: https://developers.google.com/search/docs/appearance/structured-data/breadcrumb
- Google Search Central, Article structured data: https://developers.google.com/search/docs/appearance/structured-data/article
- Google Search Central, LocalBusiness structured data: https://developers.google.com/search/docs/appearance/structured-data/local-business
- Google Search Central, General structured data guidelines: https://developers.google.com/search/docs/appearance/structured-data/sd-policies
- Google Search Central, Introduction to structured data: https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data
- Schema.org, Organization: https://schema.org/Organization
- Schema.org, BreadcrumbList: https://schema.org/BreadcrumbList
- Schema.org, Article: https://schema.org/Article
- Schema.org, NewsArticle: https://schema.org/NewsArticle
- Schema.org, Place: https://schema.org/Place
- Schema.org, LocalBusiness: https://schema.org/LocalBusiness
- Schema.org, PostalAddress: https://schema.org/PostalAddress
- Google Rich Results Test: https://search.google.com/test/rich-results
- Schema Markup Validator: https://validator.schema.org/

Các nguyên tắc cần nhớ:

- Chọn kiểu dữ liệu đúng với thực thể và mục đích trang.
- JSON-LD là định dạng Google khuyến nghị trong đa số trường hợp.
- Organization không có thuộc tính bắt buộc cho Google; LocalBusiness rich result yêu cầu name và address.
- BreadcrumbList cần ít nhất hai ListItem và thứ tự position rõ ràng.
- Article và NewsArticle cần mô tả đúng tiêu đề, tác giả, publisher, ảnh và ngày tháng.
- Place mô tả địa điểm chung; LocalBusiness mô tả cơ sở kinh doanh.
- Mỗi chi nhánh cần dữ liệu và định danh riêng.
- Structured data phải khớp nội dung hiển thị và không được gây hiểu nhầm.
- Kiểm thử cú pháp, rich result, URL thực tế và chính sách là các bước riêng.

## Kết luận

Mô tả tổ chức, breadcrumb, bài viết và địa điểm bằng structured data giúp công cụ tìm kiếm hiểu rõ các thực thể và quan hệ trên website. Organization đại diện tổ chức hoặc thương hiệu; BreadcrumbList mô tả đường dẫn điều hướng; Article và NewsArticle mô tả nội dung biên tập; Place và LocalBusiness mô tả địa điểm và cơ sở kinh doanh.

Hãy chọn đúng type, dùng JSON-LD và @id để liên kết thực thể, đồng thời lấy dữ liệu từ nguồn có thẩm quyền. Tên, logo, tác giả, ngày xuất bản, địa chỉ, tọa độ và giờ hoạt động phải chính xác và khớp với nội dung người dùng nhìn thấy. Sau khi triển khai, kiểm tra JSON, Rich Results Test, Schema Markup Validator, URL Inspection và các báo cáo Search Console. Dữ liệu có cấu trúc tốt giúp làm rõ thông tin, nhưng quyết định hiển thị rich result vẫn thuộc về Google.
