# Triển khai JSON-LD với @id, quan hệ lồng nhau và liên kết thực thể nhất quán

Structured data giúp mô tả nội dung website bằng một ngôn ngữ có cấu trúc để công cụ tìm kiếm và ứng dụng hiểu rõ hơn trang đang nói về điều gì, ai tạo nội dung, tổ chức nào xuất bản và các đối tượng liên quan với nhau ra sao. Khi website chỉ có một vài loại dữ liệu đơn giản, một khối JSON-LD độc lập có thể đủ dùng. Nhưng khi cùng một tổ chức, tác giả, website, sản phẩm hoặc địa điểm xuất hiện trên nhiều trang, các khối dữ liệu rời rạc dễ tạo ra nhiều bản mô tả trùng lặp hoặc mâu thuẫn.

JSON-LD hỗ trợ biểu diễn các thực thể thành một đồ thị liên kết. Thuộc tính @id xác định một node; các thuộc tính như author, publisher, isPartOf, mainEntity, mainEntityOfPage, about và mentions tạo quan hệ giữa các node. Nhờ vậy, trang bài viết có thể tham chiếu đến cùng một tổ chức xuất bản và cùng một tác giả đã được mô tả trên các trang khác. Thực thể được khai báo đầy đủ ở một vị trí trong graph và được tham chiếu lại bằng @id ở những vị trí khác.

Bài học này hướng dẫn thiết kế định danh ổn định, chọn kiểu dữ liệu phù hợp, phân biệt object lồng nhau với node reference, tổ chức nhiều node bằng @graph và duy trì liên kết thực thể nhất quán trên toàn website. Trọng tâm là mô hình dữ liệu đúng với nội dung thật, có thể kiểm tra và bảo trì khi website mở rộng.

Sau bài học này, người học có thể:

- Giải thích JSON-LD graph, node, property, @context, @type và @id.
- Phân biệt URL của trang với định danh của thực thể được mô tả trên trang.
- Thiết kế quy tắc @id ổn định cho Organization, WebSite, WebPage, Person, Article, Product và các thực thể khác.
- Dùng object lồng nhau khi mô tả quan hệ cục bộ và dùng node reference khi cần tái sử dụng thực thể.
- Tổ chức nhiều node trong @graph và liên kết chúng bằng các thuộc tính Schema.org.
- Phân biệt mainEntity với mainEntityOfPage, about, mentions, url và sameAs.
- Xây dựng graph nhất quán giữa nhiều URL và nhiều template.
- Tránh duplicate node, xung đột tên/URL, định danh không ổn định và quan hệ sai ngữ nghĩa.
- Kiểm tra cú pháp, vocabulary, Google rich result eligibility và dữ liệu sau render.
- Thiết lập quy trình sinh, kiểm thử và bảo trì JSON-LD ở quy mô website.

## 1. Từ khối JSON-LD đơn lẻ đến đồ thị thực thể

### Structured data mô tả điều gì?

Một trang web có thể chứa nhiều đối tượng khác nhau:

- Website hoặc tổ chức sở hữu website.
- Trang web cụ thể đang được xem.
- Bài viết được xuất bản trên trang.
- Tác giả viết bài.
- Tổ chức xuất bản bài.
- Ảnh đại diện cho bài viết.
- Chủ đề hoặc thực thể được bài viết đề cập.
- Breadcrumb mô tả vị trí của trang trong cấu trúc website.

Nếu chỉ tạo một object Article với headline và datePublished, một số thông tin vẫn có thể được mô tả. Tuy nhiên, các quan hệ giữa Article, Person, Organization, WebSite và WebPage chưa được biểu diễn đầy đủ hoặc chưa có cách tham chiếu ổn định để tái sử dụng trên nhiều trang.

### Graph là gì?

Trong JSON-LD, graph là tập hợp các node được kết nối bằng các quan hệ. Mỗi node đại diện cho một thực thể hoặc đối tượng; mỗi property diễn tả một đặc điểm hoặc mối liên hệ.

Ví dụ:

~~~text
Organization
    |
    | publisher
    v
  WebSite
    |
    | isPartOf
    v
  WebPage
    |
    | mainEntity
    v
  Article
    |           |
    | author    | image
    v           v
  Person     ImageObject
~~~

Sơ đồ chỉ minh họa các node và quan hệ phổ biến. Trong Schema.org, một số quan hệ có thể được biểu diễn theo hướng khác tùy property. Ví dụ Article có author trỏ đến Person, còn WebPage có mainEntity trỏ đến Article.

### Node, property và value

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Node | Thực thể hoặc đối tượng được mô tả | Organization, Person, Article |
| Property | Đặc điểm hoặc quan hệ của node | name, author, publisher, isPartOf |
| Value | Giá trị của property | Tên, ngày, URL hoặc một node khác |
| @id | Định danh node | https://www.example.com/#organization |
| @type | Loại node theo vocabulary | Organization, WebPage, Article |
| @context | Ánh xạ các tên ngắn sang vocabulary | https://schema.org |
| @graph | Nhóm nhiều node trong cùng graph | Mảng các node liên quan |

JSON-LD là cách biểu diễn Linked Data bằng JSON. Schema.org cung cấp vocabulary về kiểu và property; JSON-LD cung cấp cú pháp để mô tả và liên kết các node.

## 2. Vai trò của @context, @type và @id

### @context

@context cho biết các tên ngắn trong tài liệu được hiểu theo vocabulary nào. Với Schema.org, cách khai báo thông dụng là:

~~~json
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "name": "Example Digital"
}
~~~

Nhờ @context, các property như name, url, publisher và author được diễn giải theo định nghĩa Schema.org thay vì chỉ là key JSON thông thường.

### @type

@type cho biết node thuộc loại nào. Chọn kiểu cụ thể và đúng với nội dung:

| Nội dung | Kiểu thường phù hợp |
|---|---|
| Doanh nghiệp hoặc đơn vị xuất bản | Organization hoặc subtype phù hợp |
| Cá nhân viết nội dung | Person |
| Toàn bộ website | WebSite |
| Một trang cụ thể | WebPage hoặc subtype phù hợp |
| Bài viết | Article, BlogPosting hoặc NewsArticle |
| Sản phẩm | Product |
| Ảnh có metadata | ImageObject |
| Danh sách breadcrumb | BreadcrumbList |
| Một mục trong breadcrumb | ListItem |

Không chọn type chỉ vì muốn có một rich result. Type phải phản ánh đúng đối tượng thật trên trang. Nếu một đối tượng có nhiều loại phù hợp, có thể dùng mảng @type khi các type thực sự mô tả cùng một node.

### @id

@id là định danh của node trong graph. Nó cho phép những node khác tham chiếu đến cùng một thực thể, kể cả khi thực thể đó được mô tả ở một vị trí khác trong JSON-LD hoặc trên URL khác.

Ví dụ:

~~~json
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "@id": "https://www.example.com/#organization",
  "name": "Example Digital",
  "url": "https://www.example.com/"
}
~~~

Node Organization ở trên có định danh riêng. Các trang khác có thể tham chiếu đến cùng node bằng:

~~~json
{
  "publisher": {
    "@id": "https://www.example.com/#organization"
  }
}
~~~

Object chỉ có @id là node reference. Nó nói rằng property đang trỏ đến node có định danh đó; không cần lặp lại name, url hoặc toàn bộ thuộc tính ở mỗi nơi tham chiếu.

### @id không phải thuộc tính identifier thông thường

Hai khái niệm có vai trò khác nhau:

- @id xác định node trong graph JSON-LD.
- identifier mô tả mã định danh của đối tượng trong một hệ thống hoặc tiêu chuẩn khác, ví dụ ISBN, GTIN, SKU hoặc mã tổ chức.

Không dùng identifier thay cho @id khi cần liên kết node trong graph. Một Product có thể có @id ổn định của website và đồng thời có sku hoặc gtin13 làm identifier của sản phẩm.

## 3. Thiết kế quy tắc @id ổn định

### Định danh cần ổn định qua các lần render

Nếu cùng một tổ chức xuất hiện trên 500 trang, tất cả trang nên tham chiếu đến cùng một @id cho tổ chức đó. Không tạo một ID khác nhau cho Organization trên từng bài viết.

Một quy ước phổ biến:

| Node | Quy tắc @id minh họa |
|---|---|
| Organization | https://www.example.com/#organization |
| WebSite | https://www.example.com/#website |
| WebPage | URL chuẩn của trang + #webpage |
| Article | URL chuẩn của bài + #article |
| Person | URL hồ sơ tác giả + #person |
| ImageObject | URL trang hoặc tài nguyên + #primaryimage |
| BreadcrumbList | URL chuẩn của trang + #breadcrumb |
| Product | URL chuẩn của trang sản phẩm + #product |
| Offer | URL sản phẩm + #offer hoặc định danh offer riêng |

Đây là quy ước ví dụ, không phải cú pháp bắt buộc của Google. Website cần chọn một mẫu có thể áp dụng nhất quán.

### Dùng fragment để phân biệt các node cùng liên quan đến một URL

Một trang có thể mô tả nhiều node khác nhau. URL trang và ID của các node không nhất thiết phải giống hệt nhau:

~~~text
https://www.example.com/huong-dan/seo-ky-thuat/
https://www.example.com/huong-dan/seo-ky-thuat/#webpage
https://www.example.com/huong-dan/seo-ky-thuat/#article
https://www.example.com/huong-dan/seo-ky-thuat/#breadcrumb
https://www.example.com/huong-dan/seo-ky-thuat/#primaryimage
~~~

Các fragment giúp phân biệt WebPage, Article, BreadcrumbList và ImageObject được mô tả trong cùng tài liệu. Chúng không tạo ra những trang HTML độc lập.

### Tránh định danh tương đối thiếu kiểm soát

JSON-LD cho phép IRI tương đối được phân giải theo base IRI của tài liệu. Tuy nhiên, nếu dùng giá trị như #organization trên nhiều URL, cùng một chuỗi có thể được phân giải theo base khác nhau và tạo ra các định danh khác nhau.

Trong chiến lược SEO toàn website, nên tạo @id tuyệt đối và ổn định. Ví dụ:

~~~json
"@id": "https://www.example.com/#organization"
~~~

thay vì chỉ:

~~~json
"@id": "#organization"
~~~

### Không gắn ID vào query parameter tạm thời

Tránh tạo ID dựa trên session, tracking parameter hoặc URL có tham số lọc không ổn định. Các URL như:

~~~text
https://www.example.com/product/model-a/?session=abc123
https://www.example.com/product/model-a/?utm_source=email
~~~

không nên tạo ra những định danh thực thể khác nhau cho cùng một sản phẩm. Dùng URL chuẩn đã xác định cho node Product.

### Không tái sử dụng một @id cho hai thực thể khác nhau

Nếu ID của tác giả A bị dùng cho tác giả B hoặc ID của một sản phẩm bị dùng lại sau khi đổi sang sản phẩm khác, graph sẽ có thông tin xung đột. Khi một thực thể thay đổi danh tính thực sự, cần xem xét ID mới; khi chỉ đổi tên hiển thị hoặc cập nhật mô tả, giữ ID nếu vẫn là cùng một thực thể.

## 4. Phân biệt URL trang, @id, url, sameAs và identifier

Những trường này thường bị nhầm lẫn vì đều có thể chứa URL hoặc mã.

| Trường | Ý nghĩa | Ví dụ sử dụng |
|---|---|---|
| @id | Định danh node trong graph | https://www.example.com/#organization |
| url | URL chính thức hoặc URL của đối tượng | https://www.example.com/ |
| mainEntityOfPage | Trang mà thực thể là nội dung chính | Article tham chiếu WebPage |
| sameAs | Trang tham chiếu nhận diện cùng một thực thể | Hồ sơ công khai đã xác minh của tổ chức hoặc tác giả |
| identifier | Mã định danh bổ sung | SKU, ISBN, GTIN, mã đăng ký |

### url

url thường chỉ địa chỉ website hoặc trang đại diện của đối tượng. Với Organization, url có thể là homepage chính thức. Với Person, url có thể là trang hồ sơ tác giả.

### sameAs

sameAs thể hiện rằng một URL khác xác định cùng một thực thể. Ví dụ, nếu website có hồ sơ chính thức của một tác giả và một profile công khai khác thực sự thuộc về cùng người đó, có thể dùng sameAs để liên kết.

Chỉ dùng URL sameAs khi có căn cứ xác định đó là cùng một thực thể. Không dùng sameAs để nối:

- Hai tổ chức chỉ vì tên gần giống.
- Website của công ty với mọi website đối tác.
- Một bài viết với bài viết khác chỉ vì chủ đề tương tự.
- Trang sản phẩm với trang danh mục chứa sản phẩm.

sameAs không phải công cụ thay thế canonical và không phải cách khai báo mọi backlink.

### mainEntityOfPage

mainEntityOfPage cho biết một thực thể là chủ thể chính được mô tả bởi trang nào. Ví dụ Article có mainEntityOfPage tham chiếu đến WebPage chứa bài viết.

### identifier

identifier phù hợp với mã ngoài hoặc mã nghiệp vụ như SKU, GTIN, ISBN hoặc mã định danh của tổ chức. Nếu có mã chuẩn, nên dùng đúng property chuyên biệt khi Schema.org cung cấp, đồng thời có thể khai báo identifier bổ sung khi cần.

## 5. Object lồng nhau và node reference

### Object lồng nhau là gì?

Object lồng nhau mô tả một thực thể ngay bên trong property của node cha. Ví dụ:

~~~json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Hướng dẫn SEO kỹ thuật",
  "author": {
    "@type": "Person",
    "name": "Nguyễn Lan"
  }
}
~~~

Person được mô tả trực tiếp trong property author. Cách này ngắn gọn và phù hợp khi dữ liệu nhỏ, chỉ dùng tại một chỗ hoặc không cần tái sử dụng định danh bên ngoài.

### Node reference là gì?

Nếu tác giả đã được mô tả ở nơi khác hoặc xuất hiện trên nhiều bài, có thể tham chiếu bằng @id:

~~~json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Hướng dẫn SEO kỹ thuật",
  "author": {
    "@id": "https://www.example.com/tac-gia/nguyen-lan/#person"
  }
}
~~~

Node Person có thể được mô tả đầy đủ trong cùng @graph hoặc trong JSON-LD của trang hồ sơ tác giả. Các bài viết khác tiếp tục tham chiếu cùng ID.

### Khi nào nên dùng cách nào?

| Tình huống | Cách phù hợp |
|---|---|
| Đối tượng chỉ có một vài thuộc tính và chỉ dùng một lần | Object lồng nhau |
| Đối tượng xuất hiện trên nhiều trang | Node có @id ổn định và reference |
| Cần mô tả nhiều quan hệ giữa các node | Dùng @graph hoặc các object lồng nhau có @id |
| Thông tin về thực thể cần được quản lý tập trung | Khai báo node chuẩn và tham chiếu lại |
| Một giá trị chỉ là text hoặc số, không phải thực thể | Dùng value trực tiếp |

Object lồng nhau vẫn có thể có @id. Khi đó nó vừa được mô tả tại vị trí lồng nhau, vừa có thể được tham chiếu từ nơi khác bằng cùng ID.

### Không phải object lồng nhau nào cũng tự động có ID dùng chung

Nếu một object không có @id, JSON-LD có thể xem nó là một node không có định danh công khai ổn định. Điều đó vẫn hợp lệ trong nhiều trường hợp, nhưng không phù hợp khi cần liên kết cùng thực thể giữa nhiều trang.

## 6. Dùng @graph để tổ chức nhiều node

@graph cho phép nhóm nhiều node trong cùng tài liệu và chia sẻ một @context. Mỗi node có thể khai báo @id riêng, sau đó node khác tham chiếu đến nó.

Ví dụ rút gọn:

~~~json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://www.example.com/#organization",
      "name": "Example Digital"
    },
    {
      "@type": "WebSite",
      "@id": "https://www.example.com/#website",
      "name": "Example Digital",
      "publisher": {
        "@id": "https://www.example.com/#organization"
      }
    }
  ]
}
~~~

Node WebSite tham chiếu đến Organization bằng cùng @id. Không cần lặp lại name và toàn bộ thuộc tính của Organization trong publisher.

### @graph có bắt buộc không?

Không. JSON-LD có thể dùng object lồng nhau hoặc nhiều script block. @graph là cách tổ chức thuận tiện khi có nhiều node cần liên kết và dùng chung context. Chọn cách biểu diễn dễ bảo trì, miễn graph đúng ngữ nghĩa và các reference nhất quán.

### Nhiều script block có thể tham chiếu cùng ID

Một trang có thể có nhiều thẻ script application/ld+json. Các node có @id giống nhau có thể được hiểu là mô tả cùng một thực thể. Tuy nhiên, nhiều block trùng lặp hoặc khai báo thuộc tính mâu thuẫn sẽ làm khó việc kiểm tra và bảo trì.

Với template phức tạp, thường dễ quản lý hơn nếu tạo một graph tổng hợp ở tầng render hoặc dùng các module sinh node riêng nhưng hợp nhất vào một JSON-LD output.

## 7. Mô hình quan hệ giữa Organization, WebSite và WebPage

Ba node này thường bị gộp nhầm thành một đối tượng:

- Organization là tổ chức đứng sau website.
- WebSite là toàn bộ website hoặc một website cụ thể.
- WebPage là một trang cụ thể trong website.

### Organization

Mô tả tổ chức, ví dụ tên, URL chính thức, logo và các thuộc tính phù hợp khác. ID nên ổn định và được tái sử dụng trên toàn site.

### WebSite

Mô tả website, tên, URL, ngôn ngữ và tổ chức xuất bản. WebSite thường có publisher trỏ đến Organization.

### WebPage

Mô tả một URL cụ thể. WebPage thường có:

- url: URL chuẩn của trang.
- isPartOf: WebSite mà trang thuộc về.
- name: tên hoặc tiêu đề trang.
- inLanguage: ngôn ngữ của trang.
- mainEntity: thực thể chính được trang mô tả.
- breadcrumb: BreadcrumbList nếu phù hợp.

### Quan hệ cơ bản

~~~text
Organization
   ^
   | publisher
   |
WebSite
   ^
   | isPartOf
   |
WebPage
   |
   | mainEntity
   v
Article / Product / Event / LocalBusiness
~~~

Mũi tên chỉ hướng property từ node đang khai báo đến node được tham chiếu. Vì vậy WebSite có publisher trỏ Organization, còn WebPage có isPartOf trỏ WebSite.

## 8. Mô hình quan hệ giữa Article, Person và Organization

Một bài viết thường có ít nhất ba thực thể cần phân biệt:

- Article: nội dung bài viết.
- Person hoặc Organization: tác giả.
- Organization: đơn vị xuất bản.

Tác giả và nhà xuất bản có thể là cùng một tổ chức trong một số trường hợp, nhưng không mặc định là cùng một node.

### author

author trỏ đến Person hoặc Organization thực sự tạo nội dung. Nếu có nhiều tác giả, dùng một mảng các node riêng, mỗi node mô tả một tác giả. Không ghép tên nhiều tác giả vào một chuỗi.

### publisher

publisher trỏ đến tổ chức chịu trách nhiệm xuất bản nội dung. Đây thường là cùng Organization node được WebSite sử dụng.

### mainEntityOfPage và mainEntity

Article có thể dùng mainEntityOfPage trỏ đến WebPage. WebPage có thể dùng mainEntity trỏ ngược về Article. Hai property diễn đạt hai hướng nhìn của cùng quan hệ:

- Article là nội dung chính của WebPage.
- WebPage là trang mà Article được mô tả.

Không bắt buộc phải khai báo cả hai nếu một hướng đã đủ rõ cho mục tiêu triển khai, nhưng nếu dùng cả hai thì phải tham chiếu cùng cặp node.

### about và mentions

about mô tả chủ đề hoặc thực thể mà nội dung tập trung nói đến. mentions mô tả các thực thể được nhắc đến trong nội dung nhưng không nhất thiết là chủ đề chính.

Ví dụ bài viết chính về SEO kỹ thuật có thể có:

- about: SEO kỹ thuật.
- mentions: Google Search Console, robots.txt, sitemap.

Không đưa tất cả từ khóa vào about hoặc mentions nếu nội dung không thực sự đề cập.

## 9. Ví dụ hoàn chỉnh: graph cho một trang bài viết

Giả sử website Example Digital có trang bài viết:

~~~text
https://www.example.com/huong-dan/seo-ky-thuat/
~~~

Trang hiển thị bài viết “Hướng dẫn SEO kỹ thuật”, do Nguyễn Lan viết và Example Digital xuất bản. Trang có ảnh đại diện, breadcrumb và chủ đề SEO kỹ thuật.

### JSON-LD sử dụng @graph

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://www.example.com/#organization",
      "name": "Example Digital",
      "url": "https://www.example.com/",
      "logo": {
        "@type": "ImageObject",
        "@id": "https://www.example.com/#logo",
        "url": "https://www.example.com/assets/logo.png",
        "contentUrl": "https://www.example.com/assets/logo.png"
      }
    },
    {
      "@type": "WebSite",
      "@id": "https://www.example.com/#website",
      "url": "https://www.example.com/",
      "name": "Example Digital",
      "publisher": {
        "@id": "https://www.example.com/#organization"
      },
      "inLanguage": "vi-VN"
    },
    {
      "@type": "Person",
      "@id": "https://www.example.com/tac-gia/nguyen-lan/#person",
      "name": "Nguyễn Lan",
      "url": "https://www.example.com/tac-gia/nguyen-lan/",
      "worksFor": {
        "@id": "https://www.example.com/#organization"
      }
    },
    {
      "@type": "ImageObject",
      "@id": "https://www.example.com/huong-dan/seo-ky-thuat/#primaryimage",
      "url": "https://www.example.com/images/seo-ky-thuat.jpg",
      "contentUrl": "https://www.example.com/images/seo-ky-thuat.jpg",
      "caption": "Minh họa quy trình SEO kỹ thuật"
    },
    {
      "@type": "Thing",
      "@id": "https://www.example.com/topics/seo-ky-thuat/#topic",
      "name": "SEO kỹ thuật",
      "description": "Các hoạt động tối ưu khả năng thu thập dữ liệu, lập chỉ mục và hạ tầng website."
    },
    {
      "@type": "BreadcrumbList",
      "@id": "https://www.example.com/huong-dan/seo-ky-thuat/#breadcrumb",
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
          "name": "Hướng dẫn",
          "item": "https://www.example.com/huong-dan/"
        },
        {
          "@type": "ListItem",
          "position": 3,
          "name": "Hướng dẫn SEO kỹ thuật",
          "item": "https://www.example.com/huong-dan/seo-ky-thuat/"
        }
      ]
    },
    {
      "@type": "WebPage",
      "@id": "https://www.example.com/huong-dan/seo-ky-thuat/#webpage",
      "url": "https://www.example.com/huong-dan/seo-ky-thuat/",
      "name": "Hướng dẫn SEO kỹ thuật",
      "isPartOf": {
        "@id": "https://www.example.com/#website"
      },
      "breadcrumb": {
        "@id": "https://www.example.com/huong-dan/seo-ky-thuat/#breadcrumb"
      },
      "mainEntity": {
        "@id": "https://www.example.com/huong-dan/seo-ky-thuat/#article"
      },
      "inLanguage": "vi-VN"
    },
    {
      "@type": "Article",
      "@id": "https://www.example.com/huong-dan/seo-ky-thuat/#article",
      "url": "https://www.example.com/huong-dan/seo-ky-thuat/",
      "headline": "Hướng dẫn SEO kỹ thuật",
      "description": "Tìm hiểu cách cải thiện crawl, index và cấu trúc kỹ thuật của website.",
      "datePublished": "2026-10-10T09:00:00+07:00",
      "dateModified": "2026-12-01T14:30:00+07:00",
      "inLanguage": "vi-VN",
      "mainEntityOfPage": {
        "@id": "https://www.example.com/huong-dan/seo-ky-thuat/#webpage"
      },
      "author": {
        "@id": "https://www.example.com/tac-gia/nguyen-lan/#person"
      },
      "publisher": {
        "@id": "https://www.example.com/#organization"
      },
      "image": {
        "@id": "https://www.example.com/huong-dan/seo-ky-thuat/#primaryimage"
      },
      "about": {
        "@id": "https://www.example.com/topics/seo-ky-thuat/#topic"
      },
      "isPartOf": {
        "@id": "https://www.example.com/#website"
      }
    }
  ]
}
</script>
~~~

Ví dụ dùng dữ liệu giả định để minh họa mô hình. Khi triển khai thật, thay URL, tên tác giả, nội dung, ngày và ảnh bằng thông tin thực tế; bảo đảm các node và quan hệ được thể hiện đúng trên trang.

### Đọc graph theo từng node

| Node | Vai trò | Quan hệ quan trọng |
|---|---|---|
| Organization | Đơn vị sở hữu/xuất bản | WebSite.publisher, Article.publisher, Person.worksFor |
| WebSite | Website | WebSite.publisher trỏ đến Organization |
| Person | Tác giả | Article.author, Organization.worksFor |
| ImageObject | Ảnh đại diện | Article.image |
| Thing | Chủ đề bài viết | Article.about |
| BreadcrumbList | Điều hướng phân cấp | WebPage.breadcrumb |
| WebPage | Trang HTML cụ thể | isPartOf WebSite, mainEntity Article |
| Article | Nội dung bài viết | author, publisher, image, about, mainEntityOfPage |

### Vì sao không lặp thông tin Organization?

Organization được mô tả đầy đủ bằng một node có @id. WebSite, Article và Person chỉ tham chiếu ID đó. Khi tên hiển thị hoặc logo chính thức thay đổi, hệ thống có thể cập nhật node chuẩn và các trang khác vẫn liên kết đến cùng thực thể.

### Vì sao WebPage và Article có hai ID?

WebPage là trang HTML có URL cụ thể. Article là nội dung bài viết được trình bày trên trang đó. Chúng liên quan chặt chẽ nhưng không phải cùng một khái niệm. Dùng hai ID giúp biểu diễn rõ:

- WebPage.mainEntity trỏ đến Article.
- Article.mainEntityOfPage trỏ đến WebPage.

## 10. Ví dụ tái sử dụng cùng thực thể trên nhiều trang

Giả sử Example Digital xuất bản 200 bài viết. Mỗi bài có WebPage và Article riêng, nhưng cùng tổ chức và nhiều bài do cùng tác giả viết.

### ID dùng chung

~~~text
Organization:
https://www.example.com/#organization

WebSite:
https://www.example.com/#website

Person Nguyễn Lan:
https://www.example.com/tac-gia/nguyen-lan/#person
~~~

### Trang bài viết thứ nhất

~~~json
{
  "@type": "Article",
  "@id": "https://www.example.com/huong-dan/seo-ky-thuat/#article",
  "author": {
    "@id": "https://www.example.com/tac-gia/nguyen-lan/#person"
  },
  "publisher": {
    "@id": "https://www.example.com/#organization"
  }
}
~~~

### Trang bài viết thứ hai

~~~json
{
  "@type": "Article",
  "@id": "https://www.example.com/huong-dan/keyword-research/#article",
  "author": {
    "@id": "https://www.example.com/tac-gia/nguyen-lan/#person"
  },
  "publisher": {
    "@id": "https://www.example.com/#organization"
  }
}
~~~

Hai bài viết có ID riêng vì là hai nội dung khác nhau. Cả hai cùng trỏ đến một Person và một Organization. Không cần tạo person ID mới theo từng bài.

### Trang hồ sơ tác giả

Trang hồ sơ tác giả có thể mô tả Person đầy đủ:

~~~json
{
  "@context": "https://schema.org",
  "@type": "ProfilePage",
  "@id": "https://www.example.com/tac-gia/nguyen-lan/#webpage",
  "url": "https://www.example.com/tac-gia/nguyen-lan/",
  "mainEntity": {
    "@type": "Person",
    "@id": "https://www.example.com/tac-gia/nguyen-lan/#person",
    "name": "Nguyễn Lan",
    "url": "https://www.example.com/tac-gia/nguyen-lan/",
    "worksFor": {
      "@id": "https://www.example.com/#organization"
    }
  }
}
~~~

ID Person trong ProfilePage phải giống ID được Article tham chiếu. ProfilePage và Person là hai node khác nhau: một node là trang hồ sơ, một node là con người được mô tả.

## 11. Liên kết Product, Brand, Organization và Offer

Với website thương mại điện tử, cùng nguyên tắc áp dụng cho Product:

- Product là mặt hàng cụ thể.
- Brand là thương hiệu.
- Organization có thể là nhà sản xuất hoặc người bán.
- Offer là đề nghị bán với giá và tình trạng còn hàng.
- WebPage là trang sản phẩm trên website bán lẻ.

### Mô hình quan hệ

~~~text
WebPage
  |
  | mainEntity
  v
Product
  |          |
  | brand    | offers
  v          v
Brand       Offer
               |
               | seller
               v
           Organization
~~~

### Ví dụ rút gọn

~~~json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebPage",
      "@id": "https://shop.example.com/san-pham/model-a/#webpage",
      "url": "https://shop.example.com/san-pham/model-a/",
      "name": "Máy lọc nước Model A",
      "mainEntity": {
        "@id": "https://shop.example.com/san-pham/model-a/#product"
      }
    },
    {
      "@type": "Brand",
      "@id": "https://manufacturer.example/brands/aqua/#brand",
      "name": "Aqua"
    },
    {
      "@type": "Organization",
      "@id": "https://shop.example.com/#organization",
      "name": "Example Shop",
      "url": "https://shop.example.com/"
    },
    {
      "@type": "Product",
      "@id": "https://shop.example.com/san-pham/model-a/#product",
      "name": "Máy lọc nước Model A",
      "sku": "MODEL-A-001",
      "mainEntityOfPage": {
        "@id": "https://shop.example.com/san-pham/model-a/#webpage"
      },
      "brand": {
        "@id": "https://manufacturer.example/brands/aqua/#brand"
      },
      "offers": {
        "@type": "Offer",
        "@id": "https://shop.example.com/san-pham/model-a/#offer",
        "url": "https://shop.example.com/san-pham/model-a/",
        "priceCurrency": "VND",
        "price": "4590000",
        "availability": "https://schema.org/InStock",
        "seller": {
          "@id": "https://shop.example.com/#organization"
        }
      }
    }
  ]
}
~~~

Ví dụ chỉ minh họa liên kết graph. Khi dùng cho Google Product rich results, phải kiểm tra tài liệu Product hiện hành và bổ sung các thuộc tính bắt buộc/phù hợp như image, description, offers và các dữ liệu thực tế khác. Không tạo giá, tồn kho, đánh giá hoặc thương hiệu không khớp nội dung hiển thị.

### Sản phẩm có nhiều biến thể

Nếu mỗi biến thể là một sản phẩm riêng với mã, thuộc tính và URL riêng, cần mô hình hóa đúng quan hệ giữa ProductGroup và Product theo hướng dẫn Schema.org/Google tương ứng. Không dùng cùng một @id cho nhiều SKU khác nhau chỉ vì chúng cùng một dòng sản phẩm.

## 12. Mô hình quan hệ trong nhiều ngôn ngữ và nhiều domain

Website đa ngôn ngữ có thể có cùng tổ chức và tác giả nhưng nhiều WebSite hoặc WebPage theo ngôn ngữ.

Ví dụ:

~~~text
Organization:
https://www.example.com/#organization

WebSite tiếng Việt:
https://www.example.com/vi/#website

WebSite tiếng Anh:
https://www.example.com/en/#website

WebPage tiếng Việt:
https://www.example.com/vi/huong-dan/seo/#webpage

WebPage tiếng Anh:
https://www.example.com/en/guides/seo/#webpage
~~~

Tổ chức có thể dùng chung một ID nếu thực sự là cùng pháp nhân/thương hiệu. WebSite và WebPage cần ID riêng theo website và trang tương ứng.

### Ngôn ngữ

Khai báo inLanguage phù hợp với nội dung trang, ví dụ vi-VN hoặc en. Không dùng cùng một WebPage ID cho hai URL ngôn ngữ khác nhau.

### Canonical và hreflang

Canonical và hreflang là tín hiệu kỹ thuật riêng. @id không thay thế rel=canonical hoặc hreflang. Mỗi phiên bản ngôn ngữ nên có URL chuẩn phù hợp, còn các node thực thể dùng chung có thể được tham chiếu bằng ID nhất quán khi chúng đại diện cho cùng tổ chức hoặc cùng tác giả.

### Nhiều domain

Nếu tổ chức sở hữu nhiều domain, không tự động tạo nhiều Organization ID hoặc gộp tất cả vào một ID. Cần xác định:

- Có phải cùng một tổ chức pháp lý không?
- Có phải các thương hiệu hoặc công ty con riêng không?
- Domain nào là website chính thức của thực thể?
- Nội dung nào được xuất bản bởi tổ chức nào?

Chọn ID theo danh tính thực tế, không theo số lượng domain.

## 13. Quy tắc nhất quán giữa các node và trang

Một graph tốt cần bảo đảm các thuộc tính quan hệ cùng mô tả một sự thật.

### Nhất quán ID

- Một Organization dùng cùng @id trên các template.
- Một Person dùng cùng @id trong profile và bài viết.
- Mỗi Article có @id riêng theo URL nội dung chuẩn.
- Mỗi WebPage có @id riêng.
- Một ImageObject chỉ được dùng lại nếu đó thực sự là cùng ảnh.

### Nhất quán thuộc tính

Nếu Organization node khai báo tên là Example Digital, các trang khác không nên tạo một Organization node cùng ID nhưng tên khác như Example Media nếu đó không phải tên thay thế có căn cứ.

Nếu tác giả là Nguyễn Lan trên trang, JSON-LD không nên khai báo một người khác hoặc gộp tác giả với publisher.

### Nhất quán URL

- Dùng HTTPS nếu website chuẩn dùng HTTPS.
- Dùng đúng hostname chuẩn.
- Chuẩn hóa dấu slash theo URL canonical.
- Tránh query parameter tracking trong @id.
- Không trỏ URL property đến trang không liên quan.
- Kiểm tra redirect và canonical trước khi tạo ID.

### Nhất quán quan hệ

| Quan hệ | Kiểm tra |
|---|---|
| WebSite.publisher | Tổ chức thực sự xuất bản hoặc sở hữu website |
| WebPage.isPartOf | Website chứa trang |
| WebPage.mainEntity | Thực thể chính được mô tả |
| Article.author | Người/tổ chức tạo bài |
| Article.publisher | Đơn vị xuất bản bài |
| Article.mainEntityOfPage | Trang chứa bài viết |
| Product.brand | Thương hiệu thật của sản phẩm |
| Offer.seller | Người bán thực tế |
| Person.worksFor | Quan hệ công việc có căn cứ |

Không thêm property chỉ vì nó có vẻ hợp lý về mặt ngôn ngữ. Phải kiểm tra định nghĩa và domain/range của property trong Schema.org cũng như yêu cầu riêng của Google nếu nhắm rich result.

## 14. Những lỗi thường gặp khi dùng @id và @graph

### Mỗi trang tạo một Organization ID khác nhau

Ví dụ:

~~~text
/article-a/#organization
/article-b/#organization
/article-c/#organization
~~~

Nếu cả ba node đều mô tả cùng một tổ chức, các ID này làm graph khó nhận diện tính nhất quán. Dùng một ID ổn định cấp website cho Organization.

### Một ID đại diện cho nhiều thực thể

Nếu cùng ID được dùng cho hai tác giả hoặc hai sản phẩm khác nhau, các mô tả có thể bị nhập làm một node. Xây dựng ID từ hệ thống định danh nội bộ hoặc URL hồ sơ chuẩn.

### Chỉ dùng URL trang làm ID cho mọi node

Một URL có thể đại diện cho WebPage, Article, BreadcrumbList và ImageObject. Nếu dùng cùng ID cho tất cả, graph không phân biệt được các loại node. Dùng fragment hoặc quy ước ID riêng.

### Nhầm url với @id

url chỉ ra địa chỉ của đối tượng hoặc website. @id định danh node trong graph. Chúng có thể liên quan nhưng không nhất thiết phải giống nhau.

### Dùng sameAs cho trang có liên quan

Trang cùng chủ đề hoặc có liên kết đến nhau không có nghĩa là cùng một thực thể. sameAs chỉ dành cho trang nhận diện cùng đối tượng.

### Dùng mainEntity và about lẫn lộn

mainEntity là đối tượng chính của trang. about có thể liệt kê nhiều chủ đề mà trang nói đến. Không đưa mọi nhân vật, sản phẩm hoặc từ khóa được nhắc đến thành mainEntity.

### Khai báo node reference nhưng không có node mô tả

Một @id reference có thể trỏ đến node được mô tả ở nơi khác. Tuy nhiên, nếu ID sai chính tả hoặc node đích không tồn tại ở bất kỳ nguồn nào, liên kết sẽ không giúp làm rõ thực thể. Kiểm tra mọi reference trong graph và các nguồn dữ liệu liên quan.

### Lặp node với dữ liệu mâu thuẫn

Hai block có cùng @id nhưng một block khai báo tên, URL hoặc type khác nhau có thể gây mơ hồ. Hợp nhất node hoặc đồng bộ nguồn dữ liệu trước khi xuất JSON-LD.

### Dữ liệu không khớp nội dung hiển thị

Không khai báo tác giả, giá, đánh giá, sản phẩm, logo hoặc chủ đề mà người dùng không thể xác nhận từ trang. Google yêu cầu structured data phản ánh nội dung thật và không gây hiểu nhầm.

## 15. Quy trình thiết kế graph cho một website

Có thể xây dựng quy trình theo từng bước:

1. **Liệt kê template:** homepage, category, product, article, author profile, event, local business và các trang khác.
2. **Xác định node:** mỗi template có WebPage và những thực thể chính nào?
3. **Chọn type:** dùng type Schema.org cụ thể và phù hợp.
4. **Đặt quy tắc ID:** xác định mẫu @id cho từng loại node.
5. **Xác định quan hệ:** author, publisher, mainEntity, about, isPartOf, brand, offers và các property liên quan.
6. **Tách node chuẩn:** Organization, WebSite, Person, Brand và các thực thể tái sử dụng.
7. **Sinh graph:** dùng @graph hoặc object lồng nhau có ID.
8. **Đối chiếu nội dung:** tên, ngày, ảnh, giá và quan hệ phải khớp trang.
9. **Kiểm tra reference:** mỗi @id trỏ đến đúng node và không bị trùng sai.
10. **Kiểm tra cú pháp và vocabulary:** JSON hợp lệ, property đúng, type phù hợp.
11. **Kiểm tra Google eligibility:** dùng Rich Results Test cho feature được hỗ trợ.
12. **Kiểm tra URL thực tế:** URL Inspection, rendered HTML và Search Console.
13. **Triển khai theo template:** thử trên nhóm URL nhỏ rồi mở rộng.
14. **Giám sát:** phát hiện thay đổi ID, lỗi validation và dữ liệu mâu thuẫn.

### Xây dựng registry ID

Website lớn nên duy trì một registry hoặc hàm tạo ID tập trung:

| Entity key nội bộ | Schema type | @id chuẩn |
|---|---|---|
| organization.primary | Organization | https://www.example.com/#organization |
| website.vi | WebSite | https://www.example.com/vi/#website |
| author.123 | Person | https://www.example.com/tac-gia/nguyen-lan/#person |
| product.456 | Product | https://www.example.com/san-pham/model-a/#product |

Registry giúp các template không tự sinh ID theo cách riêng. Khi slug hoặc URL thay đổi, cần có chính sách chuyển ID và kiểm tra các tham chiếu phụ thuộc.

### Sinh JSON-LD từ dữ liệu nguồn

Không nên nhập tay cùng một Organization trên hàng trăm template. Dùng một nguồn dữ liệu chuẩn cho:

- Tên tổ chức.
- Website chính thức.
- Logo.
- Hồ sơ tác giả.
- ID sản phẩm.
- URL canonical.
- Quan hệ publisher/author/seller.

Mỗi template lấy dữ liệu cần thiết và tạo node/reference theo registry.

## 16. Kiểm tra và xác thực JSON-LD

Không có một công cụ duy nhất kiểm tra được tất cả các lớp chất lượng. Cần dùng nhiều cách kiểm tra bổ sung.

### Bước 1: Kiểm tra cú pháp JSON

Đảm bảo:

- Dấu ngoặc nhọn và ngoặc vuông cân bằng.
- Dấu phẩy đặt đúng.
- Chuỗi dùng dấu nháy kép.
- Không có comment JavaScript trong JSON.
- Không có trailing comma.
- Không có giá trị undefined hoặc NaN.

JSON-LD phải là JSON hợp lệ trước khi kiểm tra vocabulary.

### Bước 2: Kiểm tra JSON-LD graph

Kiểm tra:

- @context có đúng không?
- @type có phù hợp không?
- @id có tuyệt đối và ổn định không?
- Reference có trỏ đến node đúng không?
- Các quan hệ có đúng hướng và đúng ý nghĩa không?
- Các node có cùng ID có bị khai báo mâu thuẫn không?

Có thể dùng JSON-LD Playground để xem cách tài liệu được expand hoặc biểu diễn graph.

### Bước 3: Schema.org Markup Validator

Schema.org Validator giúp kiểm tra type và property theo vocabulary Schema.org rộng hơn. Nó phù hợp để xem graph có những node nào và các property được nhận diện ra sao.

Validator không bảo đảm trang đủ điều kiện cho một rich result cụ thể của Google.

### Bước 4: Google Rich Results Test

Rich Results Test kiểm tra các loại dữ liệu mà Google hỗ trợ cho rich result. Công cụ có thể báo lỗi, cảnh báo hoặc các trường được nhận diện.

Một graph hợp lệ theo Schema.org không đồng nghĩa mọi type đều tạo rich result trên Google. Hãy đối chiếu Search Gallery và tài liệu của đúng feature.

### Bước 5: URL Inspection

Kiểm tra URL đã triển khai:

- Google có thể crawl URL không?
- JSON-LD có xuất hiện trong HTML mà Google xử lý không?
- Nội dung được markup có hiển thị cho người dùng không?
- Canonical Google chọn có phù hợp không?
- Có lỗi render hoặc tài nguyên bị chặn không?

Nếu JSON-LD được tạo bằng JavaScript, cần xác minh dữ liệu có xuất hiện sau render. Với dữ liệu quan trọng, xuất sẵn trong HTML nguồn thường dễ kiểm soát và chẩn đoán hơn.

### Bước 6: Kiểm tra ở quy mô template

Một URL hợp lệ không chứng minh mọi trang cùng template đều đúng. Lấy mẫu:

- Trang có một tác giả và nhiều tác giả.
- Trang có ảnh và không có ảnh.
- Trang có nội dung cập nhật và nội dung cũ.
- Sản phẩm còn hàng và hết hàng.
- URL có redirect hoặc canonical khác.
- Trang đa ngôn ngữ.

Kiểm tra cả trường hợp thiếu dữ liệu để tránh generator tạo node rỗng hoặc quan hệ sai.

## 17. JSON-LD hợp lệ không bảo đảm rich result hoặc thứ hạng

Cần phân biệt ba lớp:

1. **JSON hợp lệ:** cú pháp không lỗi.
2. **Schema.org graph hợp lệ và có ý nghĩa:** type, property và quan hệ mô tả đúng thực thể.
3. **Google rich result eligibility:** dữ liệu đáp ứng tài liệu feature, chính sách nội dung và điều kiện kỹ thuật của Google.

Google không bảo đảm dữ liệu có cấu trúc sẽ xuất hiện dưới dạng rich result ngay cả khi Rich Results Test không báo lỗi. Google có thể chọn cách hiển thị khác dựa trên truy vấn, thiết bị, vị trí và hệ thống tìm kiếm.

Structured data giúp Google hiểu nội dung và có thể hỗ trợ một số tính năng tìm kiếm. Nó không phải công cụ bảo đảm thứ hạng, không thay thế nội dung chất lượng, crawlability, canonical hoặc indexability.

### Các nguyên tắc nội dung

- Markup phải phản ánh nội dung chính trên trang.
- Không khai báo thông tin bị ẩn hoặc không có căn cứ.
- Không tạo review, rating, giá hoặc quan hệ giả.
- Dữ liệu phải cập nhật và nhất quán.
- Trang cần truy cập được bởi Googlebot.
- Tuân thủ chính sách chung và hướng dẫn riêng của từng rich result.

## 18. Checklist vận hành và bài tập thực hành

### Checklist thiết kế graph

- [ ] Mỗi node có type đúng.
- [ ] Các thực thể dùng chung có @id ổn định.
- [ ] WebPage và Article/Product có ID riêng.
- [ ] Organization và WebSite không bị gộp nhầm.
- [ ] author và publisher trỏ đúng đối tượng.
- [ ] mainEntity/mainEntityOfPage thể hiện đúng quan hệ.
- [ ] about và mentions không bị dùng như danh sách từ khóa.
- [ ] sameAs chỉ trỏ đến nguồn xác nhận cùng thực thể.
- [ ] url, canonical và @id không bị nhầm lẫn.
- [ ] Không có node cùng ID với thuộc tính mâu thuẫn.
- [ ] Dữ liệu khớp nội dung hiển thị.
- [ ] JSON-LD được kiểm tra bằng validator phù hợp.
- [ ] Rich Results Test được dùng khi nhắm feature Google hỗ trợ.
- [ ] URL Inspection xác nhận dữ liệu đã triển khai có thể được Google đọc.

### Bài tập

Một website có các trang:

- Trang chủ Example Digital.
- Trang hồ sơ tác giả Nguyễn Lan.
- Bài viết “Hướng dẫn SEO kỹ thuật” do Nguyễn Lan viết.
- Bài viết “Nghiên cứu từ khóa” cũng do Nguyễn Lan viết.
- Trang sản phẩm máy lọc nước Model A do Example Shop bán.

Hãy tự thiết kế:

1. @id ổn định cho Organization, WebSite và Person.
2. @id riêng cho từng WebPage và Article.
3. Quan hệ giữa WebPage, Article, Person và Organization.
4. Cách để cả hai bài viết tham chiếu cùng Person và publisher.
5. Quan hệ giữa Product, Brand, Offer và seller.
6. Cách phân biệt URL trang, @id, url và sameAs.
7. Những công cụ cần dùng để kiểm tra graph sau khi triển khai.

### Gợi ý tự đối chiếu

- Example Digital có một Organization node dùng chung nếu đó là cùng tổ chức trên toàn website.
- WebSite có ID riêng và publisher trỏ Organization.
- Trang hồ sơ tác giả có WebPage hoặc ProfilePage node; Person được mô tả bằng ID ổn định.
- Hai Article có ID khác nhau nhưng author trỏ cùng Person ID và publisher trỏ cùng Organization ID.
- Trang sản phẩm có Product node riêng; brand trỏ Brand, offers trỏ Offer, seller trỏ Organization thực sự bán hàng.
- sameAs chỉ dùng khi có trang công khai xác nhận cùng thực thể.
- Dùng JSON-LD Playground/Schema.org Validator để kiểm tra graph, Rich Results Test cho feature Google hỗ trợ và URL Inspection để kiểm tra URL đã triển khai.

## 19. Ghi nhớ

- JSON-LD biểu diễn Linked Data dưới dạng graph gồm node và quan hệ.
- @context xác định vocabulary; @type xác định loại node; @id xác định node.
- Node reference có thể chỉ chứa @id và trỏ đến node được mô tả ở nơi khác.
- ID nên tuyệt đối, ổn định và duy nhất cho từng thực thể.
- Organization, WebSite, WebPage, Article, Person và Product là các node khác nhau, dù có quan hệ chặt chẽ.
- Object lồng nhau phù hợp với dữ liệu cục bộ; node reference phù hợp với thực thể được tái sử dụng.
- @graph giúp tổ chức nhiều node và các reference trong cùng tài liệu.
- mainEntity, mainEntityOfPage, about, mentions, url, sameAs và identifier có ý nghĩa khác nhau.
- Cùng một thực thể phải dùng cùng ID trên các trang; các thực thể khác nhau phải có ID khác nhau.
- JSON hợp lệ, Schema.org hợp lệ và Google rich result eligibility là các lớp kiểm tra riêng.
- Structured data phải khớp nội dung thật và không bảo đảm rich result hoặc thứ hạng.

## Tài liệu tham khảo

Các tài liệu dưới đây là đặc tả và hướng dẫn chính thức. Vocabulary Schema.org và chính sách Google có thể được cập nhật; kiểm tra tài liệu hiện hành khi triển khai:

1. [W3C: JSON-LD 1.1](https://www.w3.org/TR/json-ld/) — đặc tả @context, @id, node reference, @graph và mô hình Linked Data.
2. [Schema.org: Data Model](https://schema.org/docs/datamodel.html) — mô hình type/property, mainEntity, mainEntityOfPage, about, sameAs, url và identifier.
3. [Google Search Central: General Structured Data Guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies) — yêu cầu kỹ thuật, chất lượng và nội dung của structured data.
4. [Google Search Central: Article Structured Data](https://developers.google.com/search/docs/appearance/structured-data/article) — cách mô tả Article, tác giả, publisher, ảnh và ngày xuất bản/cập nhật.
5. [Google Search Central: ProfilePage Structured Data](https://developers.google.com/search/docs/appearance/structured-data/profile-page) — mô tả trang hồ sơ và Person là thực thể chính.
6. [Schema.org Validator](https://validator.schema.org/) — kiểm tra vocabulary và graph Schema.org.
7. [Google Rich Results Test](https://search.google.com/test/rich-results) — kiểm tra các loại structured data được Google hỗ trợ cho rich result.
8. [Google Search Central: Introduction to Structured Data](https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data) — tổng quan format và cách structured data hỗ trợ Google hiểu trang.
