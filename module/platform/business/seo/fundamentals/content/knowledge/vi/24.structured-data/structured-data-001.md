# Vai trò của schema và structured data trong mô tả nội dung

Một trang web có thể trình bày rất rõ với người đọc nhưng công cụ tìm kiếm vẫn cần suy luận xem trang nói về đối tượng nào, thông tin nào là tên sản phẩm, ai là tác giả, doanh nghiệp nào xuất bản nội dung và các thành phần có quan hệ ra sao. Structured data (dữ liệu có cấu trúc) bổ sung một lớp mô tả có định dạng để máy có thể hiểu những thực thể, thuộc tính và mối quan hệ được thể hiện trên trang.

Schema.org cung cấp một bộ từ vựng chung gồm các loại thực thể (types), thuộc tính (properties) và quan hệ để mô tả nội dung như Organization, Person, Article, Product, Offer, Event, Recipe và BreadcrumbList. Website có thể biểu diễn dữ liệu này bằng JSON-LD, Microdata hoặc RDFa. Google khuyến nghị JSON-LD trong nhiều trường hợp vì dễ triển khai và bảo trì, nhưng điều quan trọng vẫn là dữ liệu phải chính xác, phù hợp với nội dung người dùng nhìn thấy và tuân thủ chính sách của tính năng tìm kiếm liên quan.

Structured data giúp công cụ tìm kiếm hiểu ngữ nghĩa của trang và có thể làm trang đủ điều kiện hiển thị một số dạng kết quả nhiều thông tin (rich results). Việc thêm schema không bảo đảm trang được lập chỉ mục, không bảo đảm rich result sẽ xuất hiện và không tự động nâng thứ hạng. Google quyết định hiển thị dựa trên nhiều yếu tố như truy vấn, thiết bị, vị trí, chất lượng trang, dữ liệu hợp lệ và chính sách hiển thị.

Trong SEO, structured data cần được xem như một phần của kiến trúc nội dung và quản trị dữ liệu. Một trang sản phẩm nên mô tả đúng sản phẩm, thương hiệu và offer hiện hành; một bài viết nên xác định đúng headline, tác giả, ngày xuất bản và nhà xuất bản; một website nên định danh tổ chức nhất quán. Khi dữ liệu thay đổi, schema phải được cập nhật cùng nội dung thật để tránh thông tin sai lệch.

Sau bài học, người học có thể:

- Giải thích schema.org, structured data, schema markup và rich results.
- Phân biệt thực thể, loại, thuộc tính và mối quan hệ.
- Hiểu vai trò của `@context`, `@type`, `@id` và `@graph` trong JSON-LD.
- Phân biệt JSON-LD, Microdata và RDFa.
- Chọn schema phù hợp với nội dung và mục tiêu trang.
- Mô tả Organization, Person, WebPage, Article, Product, Offer và BreadcrumbList.
- Liên kết các thực thể bằng định danh ổn định và thuộc tính phù hợp.
- Bảo đảm dữ liệu có cấu trúc khớp với nội dung người dùng nhìn thấy.
- Kiểm tra cú pháp, tính hợp lệ và điều kiện đủ tiêu chuẩn rich results.
- Theo dõi lỗi và hiệu suất sau triển khai.
- Tránh spam markup, dữ liệu giả và kỳ vọng sai về tác động SEO.

## 1. Structured data là gì?

Structured data là dữ liệu được tổ chức theo một cấu trúc xác định để phần mềm có thể phân tích và hiểu ý nghĩa của các trường. Trong website, dữ liệu có cấu trúc thường mô tả những gì trang đang nói đến, chẳng hạn một tổ chức, một người, một sản phẩm, một bài viết hoặc một sự kiện.

### Văn bản thông thường và dữ liệu có cấu trúc

Giả sử trang có đoạn văn:

> Công ty Minh An thành lập năm 2012 và cung cấp thiết bị lọc nước cho gia đình. Bài viết này do Nguyễn Hà biên soạn và cập nhật ngày 10 tháng 5 năm 2026.

Người đọc có thể hiểu đoạn văn, nhưng phần mềm cần xác định:

- “Công ty Minh An” là một Organization.
- “Nguyễn Hà” là một Person và có vai trò tác giả.
- “10 tháng 5 năm 2026” là ngày cập nhật.
- Bài viết có quan hệ với tổ chức xuất bản và người viết.

Structured data thể hiện các thông tin này bằng những trường có tên và kiểu dữ liệu rõ ràng. Ví dụ, `dateModified` biểu thị ngày cập nhật, còn `author` liên kết đến người viết.

### Structured data không phải là nội dung thay thế

Schema bổ sung mô tả có cấu trúc cho nội dung trang. Nó không thay thế tiêu đề, phần giải thích, thông số sản phẩm, hình ảnh, liên kết hoặc trải nghiệm thật mà người dùng cần. Một trang có markup phong phú nhưng nội dung mỏng, không chính xác hoặc không đáp ứng ý định tìm kiếm vẫn là một trang yếu.

### Ba khái niệm cần phân biệt

| Khái niệm | Ý nghĩa |
|---|---|
| Schema.org | Bộ từ vựng dùng để mô tả các loại thực thể, thuộc tính và quan hệ. |
| Structured data | Dữ liệu được tổ chức theo cấu trúc có thể đọc bằng máy; schema.org là một bộ từ vựng phổ biến để mô tả dữ liệu web. |
| Rich result | Cách trình bày nâng cao trên trang kết quả tìm kiếm mà một số loại structured data có thể giúp trang đủ điều kiện tham gia. |

Một trang có thể dùng schema.org hợp lệ nhưng không đủ điều kiện cho rich result của Google. Ngược lại, rich result chỉ là một trong các cách công cụ tìm kiếm có thể sử dụng dữ liệu có cấu trúc.

## 2. Vai trò của schema.org trong mô tả nội dung

Schema.org tạo ra một từ vựng chung để website, công cụ tìm kiếm và các hệ thống khác mô tả thông tin theo cách nhất quán. Thay vì chỉ đọc một chuỗi chữ, phần mềm có thể nhận biết kiểu thực thể và ý nghĩa của từng thuộc tính.

### Type – loại thực thể

Type xác định đối tượng được mô tả. Ví dụ:

- `Organization`: doanh nghiệp hoặc tổ chức.
- `Person`: cá nhân.
- `WebSite`: website.
- `WebPage`: trang web cụ thể.
- `Article` hoặc `BlogPosting`: bài viết.
- `Product`: sản phẩm.
- `Offer`: lời chào bán với giá và điều kiện.
- `LocalBusiness`: doanh nghiệp có hoạt động tại địa điểm cụ thể.
- `Event`: sự kiện.
- `Recipe`: công thức nấu ăn.
- `BreadcrumbList`: cấu trúc breadcrumb.

Chọn type mô tả đúng đối tượng chính. Không chọn một loại chỉ vì nó có vẻ đem lại kết quả tìm kiếm hấp dẫn.

### Property – thuộc tính

Property mô tả đặc điểm hoặc thông tin của một thực thể. Ví dụ:

| Type | Property ví dụ | Ý nghĩa |
|---|---|---|
| Organization | `name`, `url`, `logo`, `sameAs` | Tên, website, logo và hồ sơ nhận diện liên quan. |
| Person | `name`, `url`, `sameAs` | Tên và định danh công khai của cá nhân. |
| Article | `headline`, `datePublished`, `dateModified`, `author` | Tiêu đề, ngày xuất bản/cập nhật và tác giả. |
| Product | `name`, `image`, `description`, `brand`, `sku` | Tên, hình ảnh, mô tả, thương hiệu và mã sản phẩm. |
| Offer | `price`, `priceCurrency`, `availability`, `url` | Giá, tiền tệ, tình trạng cung cấp và URL mua. |
| BreadcrumbList | `itemListElement` | Danh sách các cấp điều hướng. |

Property phải có giá trị đúng kiểu và phản ánh dữ liệu thật. Không điền một chuỗi tùy ý vào thuộc tính cần URL, ngày hoặc một thực thể có kiểu xác định.

### Relationship – mối quan hệ

Structured data có thể mô tả quan hệ giữa các thực thể. Ví dụ:

- Một Article có `author` là Person.
- Một Article có `publisher` là Organization.
- Một WebPage có `mainEntity` là Product.
- Một Product có `brand` là Brand.
- Một Product có `offers` là Offer.
- Một trang có `breadcrumb` mô tả vị trí trong cấu trúc website.

Quan hệ giúp công cụ hiểu các thông tin thuộc về ai hoặc đối tượng nào. Nếu tên tác giả chỉ là một chuỗi văn bản trong schema, mối liên hệ đến hồ sơ Person có thể kém rõ ràng hơn khi định danh tác giả được mô tả nhất quán.

### Vocabulary và điều kiện của từng công cụ tìm kiếm

Schema.org định nghĩa từ vựng rộng. Google chỉ hỗ trợ rich results cho một tập loại và thuộc tính nhất định, kèm yêu cầu riêng. Do đó, có ba lớp cần kiểm tra:

1. Cú pháp biểu diễn có hợp lệ không?
2. Type và property có tồn tại, đúng ngữ nghĩa theo schema.org không?
3. Dữ liệu có đáp ứng yêu cầu và chính sách của tính năng tìm kiếm cụ thể không?

Không đồng nhất “được schema.org chấp nhận” với “đủ điều kiện hiển thị rich result”.

## 3. Structured data giúp công cụ tìm kiếm hiểu gì?

Một trang web có thể chứa nhiều đối tượng cùng lúc. Ví dụ, trang bài viết có một website, một tổ chức xuất bản, một tác giả, một bài viết, một trang web và một breadcrumb. Structured data giúp tách những đối tượng đó và biểu diễn quan hệ giữa chúng.

### Nhận diện thực thể

Tên “Apple” có thể chỉ một thương hiệu công nghệ, một loại trái cây hoặc một tổ chức trong ngữ cảnh khác nhau. Type, mô tả, website chính thức và các định danh liên quan giúp giảm sự mơ hồ.

Định danh cần dựa trên nguồn đáng tin cậy. Không gắn `sameAs` đến một trang chỉ vì trang đó có tên giống nhau; liên kết phải thực sự nói về cùng một thực thể.

### Mô tả thuộc tính cụ thể

Với sản phẩm, schema có thể tách tên, thương hiệu, mã SKU, hình ảnh và offer. Với bài viết, schema có thể xác định tiêu đề, tác giả, nhà xuất bản và ngày. Điều này giúp hệ thống đọc được thông tin theo trường thay vì suy luận hoàn toàn từ văn bản tự do.

### Thể hiện quan hệ giữa nội dung và website

Một Article thuộc một WebPage, được xuất bản trên một WebSite, có tác giả và nhà xuất bản. Khi các thực thể được liên kết bằng `@id`, website có thể tái sử dụng định danh thay vì tạo nhiều bản mô tả rời rạc cho cùng một đối tượng.

### Bổ sung ngữ cảnh cho cấu trúc website

BreadcrumbList thể hiện thứ bậc điều hướng; Organization xác định tổ chức; LocalBusiness mô tả một doanh nghiệp địa phương khi phù hợp. Các thông tin này bổ sung ngữ cảnh cho trang và có thể hỗ trợ những trải nghiệm tìm kiếm được công cụ hỗ trợ.

### Những điều schema không thể làm

Structured data không thể:

- Bắt Google index một URL.
- Ép Google hiển thị rich result.
- Bảo đảm một trang xếp hạng cao hơn.
- Thay thế nội dung hoặc bằng chứng thực tế.
- Sửa canonical, robots hoặc lỗi crawl.
- Làm thông tin sai trở thành đúng chỉ vì đã khai báo trong JSON-LD.

## 4. Những định dạng phổ biến: JSON-LD, Microdata và RDFa

Schema.org có thể được biểu diễn bằng nhiều cú pháp. Ba định dạng thường gặp là JSON-LD, Microdata và RDFa.

### JSON-LD

JSON-LD đặt dữ liệu trong một khối JSON, thường dùng thẻ `script` với kiểu `application/ld+json`. Dữ liệu thường nằm trong `head` hoặc `body` của HTML.

Ưu điểm:

- Tách dữ liệu khỏi cấu trúc hiển thị HTML.
- Dễ sinh từ CMS hoặc backend.
- Dễ đọc, kiểm thử và bảo trì.
- Có thể mô tả nhiều thực thể trong `@graph`.

Ví dụ tối giản:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "name": "Công ty Minh An",
  "url": "https://www.example.com/"
}
</script>
```

Đây là ví dụ minh họa; website cần thay bằng thông tin tổ chức thật và URL thuộc quyền quản lý của mình.

### Microdata

Microdata gắn thuộc tính schema trực tiếp vào HTML element thông qua các thuộc tính như `itemscope`, `itemtype` và `itemprop`.

```html
<div itemscope itemtype="https://schema.org/Organization">
  <span itemprop="name">Công ty Minh An</span>
  <a itemprop="url" href="https://www.example.com/">Website</a>
</div>
```

Microdata giúp liên kết markup với nội dung hiển thị ngay tại element, nhưng có thể làm HTML phức tạp khi trang có nhiều thực thể lồng nhau.

### RDFa

RDFa dùng thuộc tính trong HTML như `vocab`, `typeof`, `property` và `resource` để biểu diễn dữ liệu có cấu trúc.

```html
<div vocab="https://schema.org/" typeof="Organization">
  <span property="name">Công ty Minh An</span>
  <a property="url" href="https://www.example.com/">Website</a>
</div>
```

RDFa có khả năng biểu diễn quan hệ ngữ nghĩa trong HTML và thường gặp ở một số hệ thống nội dung hoặc nền tảng đã dùng RDF.

### So sánh định dạng

| Tiêu chí | JSON-LD | Microdata | RDFa |
|---|---|---|---|
| Vị trí | Khối script JSON trong HTML | Thuộc tính trên HTML element | Thuộc tính trên HTML element |
| Mức tách biệt khỏi giao diện | Cao | Thấp | Thấp đến trung bình |
| Khả năng mô tả nhiều thực thể | Thuận tiện với `@graph` | Có thể lồng nhiều scope | Có thể mô tả quan hệ bằng thuộc tính RDFa |
| Bảo trì | Thường dễ quản lý tập trung | Có thể phức tạp khi markup lồng sâu | Phụ thuộc kiến trúc HTML |
| Lựa chọn của Google | Được khuyến nghị trong nhiều trường hợp | Được hỗ trợ ở các trường hợp phù hợp | Được hỗ trợ ở các trường hợp phù hợp |

Không nên triển khai nhiều định dạng trùng lặp cho cùng một nội dung nếu không có lý do rõ ràng. Nếu nhiều khối markup mô tả cùng một thực thể nhưng giá trị khác nhau, hệ thống có thể nhận tín hiệu mâu thuẫn.

## 5. Cấu trúc cơ bản của JSON-LD

JSON-LD là định dạng JSON có ngữ cảnh liên kết. Một khối JSON-LD thường bắt đầu bằng `@context` để xác định bộ từ vựng và `@type` để xác định loại thực thể.

### `@context`

`@context` cho biết cách diễn giải các từ khóa và property. Với schema.org, giá trị phổ biến là:

```json
"@context": "https://schema.org"
```

Không tự thay đổi context sang một URL không xác định hoặc một vocabulary không phù hợp.

### `@type`

`@type` xác định loại thực thể:

```json
"@type": "Article"
```

Type phải phản ánh đối tượng thực tế. Không khai báo một trang danh mục là Product nếu trang đó không đại diện cho một sản phẩm cụ thể.

### `@id`

`@id` là định danh của một node trong graph. Website thường dùng URI ổn định, có thể là URL trang kèm fragment:

```json
"@id": "https://www.example.com/#organization"
```

Một định danh nhất quán cho Organization giúp nhiều trang tham chiếu cùng một tổ chức. Fragment như `#organization` là một cách tổ chức ID; điều quan trọng là dùng ổn định và không tạo ID khác nhau tùy tiện cho cùng một thực thể.

### Property và giá trị

Ví dụ:

```json
{
  "@context": "https://schema.org",
  "@type": "Person",
  "name": "Nguyễn Hà",
  "url": "https://www.example.com/tac-gia/nguyen-ha/"
}
```

`name` là chuỗi, `url` là URL. Các property có thể nhận kiểu dữ liệu khác nhau như Text, URL, Date, Number, Boolean hoặc một node thực thể khác.

### `@graph`

`@graph` chứa nhiều node có quan hệ với nhau. Ví dụ một trang có thể khai báo Organization, WebSite, WebPage, Article và BreadcrumbList trong cùng một graph. Các node tham chiếu nhau bằng `@id`.

```json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://www.example.com/#organization",
      "name": "Công ty Minh An",
      "url": "https://www.example.com/"
    },
    {
      "@type": "WebSite",
      "@id": "https://www.example.com/#website",
      "url": "https://www.example.com/",
      "publisher": {
        "@id": "https://www.example.com/#organization"
      }
    }
  ]
}
```

Ví dụ này cho thấy WebSite được xuất bản bởi Organization đã định danh. Khi triển khai thật, dữ liệu cần khớp với thông tin trên website và không được tạo node giả chỉ để làm graph trông đầy đủ.

### Quy tắc JSON cần nhớ

- Tên property và chuỗi dùng dấu ngoặc kép.
- Không có dấu phẩy thừa sau phần tử cuối.
- Không chèn comment kiểu JavaScript vào JSON.
- Mảng dùng `[]`; object dùng `{}`.
- Giá trị ngày và URL cần đúng định dạng.
- Ký tự đặc biệt trong chuỗi phải được escape đúng.
- Không để CMS xuất `null`, chuỗi rỗng hoặc placeholder nếu dữ liệu không có.

JSON hợp lệ chỉ là bước đầu; ngữ nghĩa và chính sách vẫn phải được kiểm tra.

## 6. Mô hình hóa thực thể và định danh nhất quán

Website thường lặp lại cùng một tổ chức, tác giả hoặc thương hiệu trên nhiều URL. Nếu mỗi trang mô tả thực thể theo cách khác nhau, dữ liệu trở nên khó kết nối.

### Dùng ID ổn định

Ví dụ website có thể dùng:

| Thực thể | ID minh họa |
|---|---|
| Organization | `https://www.example.com/#organization` |
| WebSite | `https://www.example.com/#website` |
| Person – tác giả | `https://www.example.com/tac-gia/nguyen-ha/#person` |
| WebPage | `https://www.example.com/huong-dan/bao-duong/#webpage` |
| Article | `https://www.example.com/huong-dan/bao-duong/#article` |

Các ID trên là ví dụ. Hãy chọn quy ước phù hợp với kiến trúc URL và duy trì lâu dài.

### Tham chiếu node thay vì lặp toàn bộ

Khi Article có publisher là Organization, có thể tham chiếu:

```json
"publisher": {
  "@id": "https://www.example.com/#organization"
}
```

Điều này thể hiện publisher là cùng thực thể Organization đã định danh ở nơi khác trong graph. Có thể khai báo thêm thuộc tính trực tiếp nếu cần, nhưng phải bảo đảm dữ liệu không mâu thuẫn.

### `sameAs` dùng để làm gì?

`sameAs` có thể liên kết một thực thể đến các trang nhận diện khác nói về chính thực thể đó, ví dụ hồ sơ tổ chức chính thức trên một nền tảng đáng tin cậy. Không dùng `sameAs` cho:

- Trang có tên gần giống nhưng thuộc tổ chức khác.
- Một bài viết chỉ nhắc đến tổ chức.
- Trang tìm kiếm nội bộ hoặc kết quả tìm kiếm.
- URL không xác minh được danh tính.

Liên kết nhận diện sai có thể tạo ngữ cảnh sai cho thực thể.

### Entity không đồng nghĩa với keyword

Một entity là đối tượng hoặc khái niệm được mô tả. Keyword là cụm từ người dùng tìm kiếm. Một sản phẩm có thể được gọi bằng nhiều từ khóa, nhưng không vì vậy mà tạo nhiều Product entity cho cùng một sản phẩm. Hãy định danh đối tượng thật và để nội dung tự nhiên đáp ứng cách gọi của người dùng.

## 7. Chọn schema theo loại nội dung

Không có một schema duy nhất phù hợp cho mọi trang. Chọn loại theo đối tượng chính và chức năng thực tế của URL.

### Organization

Organization mô tả tổ chức đứng sau website hoặc thương hiệu. Thuộc tính thường dùng gồm:

- `name`: tên tổ chức.
- `url`: website chính thức.
- `logo`: logo phù hợp.
- `sameAs`: hồ sơ nhận diện chính thức.
- `contactPoint`: thông tin liên hệ nếu có và phù hợp.
- `address`: địa chỉ khi cần mô tả tổ chức có địa điểm.

Không khai báo thông tin liên hệ, logo hoặc mạng xã hội không thuộc tổ chức. Dữ liệu nên nhất quán với trang giới thiệu, trang liên hệ và các nguồn chính thức.

### Person

Person phù hợp để mô tả tác giả, chuyên gia hoặc cá nhân được đề cập khi có thông tin nhận diện rõ. Các property có thể gồm `name`, `url`, `image`, `jobTitle`, `worksFor` và `sameAs`.

Không gán chuyên môn, chứng chỉ hoặc vai trò không có căn cứ. Nếu tác giả chỉ được hiển thị bằng tên, không tự tạo hồ sơ chi tiết giả.

### WebSite và WebPage

WebSite mô tả website như một thực thể. WebPage mô tả một trang cụ thể. Các property thường gặp gồm `url`, `name`, `inLanguage`, `isPartOf`, `mainEntity` và `breadcrumb`.

WebPage không thay thế Article hoặc Product. Một trang sản phẩm có thể là WebPage mà mainEntity là Product.

### Article và BlogPosting

Article phù hợp với bài báo, bài hướng dẫn hoặc nội dung biên tập có cấu trúc bài viết. BlogPosting là loại cụ thể hơn của Article khi nội dung thực sự là bài blog.

Các property thường dùng:

- `headline`.
- `image`.
- `datePublished`.
- `dateModified`.
- `author`.
- `publisher`.
- `mainEntityOfPage`.
- `inLanguage`.

Ngày xuất bản và cập nhật phải phản ánh lịch sử thực tế. Không đổi `dateModified` mỗi lần crawl hoặc render nếu nội dung không được chỉnh sửa có ý nghĩa.

### Product và Offer

Product mô tả sản phẩm; Offer mô tả điều kiện chào bán như giá, tiền tệ và tình trạng cung cấp. Một sản phẩm có thể có nhiều offer/biến thể, nhưng dữ liệu cần phản ánh chính xác cách trang trình bày.

Property thường gặp:

- Product: `name`, `image`, `description`, `sku`, `brand`, `gtin` nếu có.
- Offer: `price`, `priceCurrency`, `availability`, `url`, `itemCondition`.

Không khai báo giá hoặc tồn kho cũ. Nếu có nhiều biến thể với giá khác nhau, cần chọn cách mô hình hóa phù hợp với nội dung và yêu cầu rich result hiện hành.

### BreadcrumbList

BreadcrumbList mô tả vị trí trang trong hệ thống điều hướng. Nó có thể giúp công cụ hiểu cấu trúc phân cấp và đủ điều kiện cho cách hiển thị breadcrumb được hỗ trợ.

Các thành phần gồm `itemListElement`, mỗi phần tử là ListItem với `position`, `name` và `item`.

### LocalBusiness, Event, Recipe và các type khác

Chỉ dùng khi nội dung thực sự mô tả loại đối tượng đó:

- LocalBusiness: doanh nghiệp có địa điểm hoặc hoạt động địa phương.
- Event: sự kiện có thời gian, địa điểm và thông tin phù hợp.
- Recipe: công thức nấu ăn có thành phần và hướng dẫn.
- VideoObject: video có metadata tương ứng.
- Course: khóa học khi trang mô tả khóa học thực tế và đáp ứng yêu cầu liên quan.

Không thêm một type chỉ vì thấy đối thủ sử dụng. Trước khi triển khai, kiểm tra tài liệu chính thức của schema.org và yêu cầu rich result hiện tại của Google.

## 8. Ví dụ JSON-LD cho Organization và WebSite

Ví dụ sau mô tả một tổ chức và website của tổ chức đó. Tên miền và dữ liệu đều là placeholder để minh họa cấu trúc.

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://www.example.com/#organization",
      "name": "Công ty Minh An",
      "url": "https://www.example.com/",
      "logo": {
        "@type": "ImageObject",
        "url": "https://www.example.com/images/logo.png"
      },
      "sameAs": [
        "https://www.linkedin.com/company/example/",
        "https://www.youtube.com/@example"
      ]
    },
    {
      "@type": "WebSite",
      "@id": "https://www.example.com/#website",
      "url": "https://www.example.com/",
      "name": "Minh An",
      "publisher": {
        "@id": "https://www.example.com/#organization"
      },
      "inLanguage": "vi-VN"
    }
  ]
}
</script>
```

Khi áp dụng:

- Thay tên, logo và URL bằng dữ liệu chính thức.
- Chỉ thêm `sameAs` khi tài khoản thực sự thuộc tổ chức.
- Dùng một ID ổn định cho Organization trên các trang.
- Đảm bảo website và thông tin tổ chức trên giao diện không mâu thuẫn.
- Không sao chép nguyên ví dụ với tên miền placeholder lên production.

## 9. Ví dụ JSON-LD cho Article và tác giả

Một bài hướng dẫn có thể được mô tả bằng Article hoặc BlogPosting nếu phù hợp với bản chất nội dung.

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "@id": "https://www.example.com/huong-dan/bao-duong/#article",
  "mainEntityOfPage": {
    "@type": "WebPage",
    "@id": "https://www.example.com/huong-dan/bao-duong/"
  },
  "headline": "Cách bảo dưỡng máy lọc nước tại nhà",
  "description": "Hướng dẫn kiểm tra và bảo dưỡng máy lọc nước định kỳ.",
  "image": [
    "https://www.example.com/images/bao-duong-1x1.jpg",
    "https://www.example.com/images/bao-duong-4x3.jpg",
    "https://www.example.com/images/bao-duong-16x9.jpg"
  ],
  "datePublished": "2026-05-10T09:00:00+07:00",
  "dateModified": "2026-05-12T14:30:00+07:00",
  "author": {
    "@type": "Person",
    "@id": "https://www.example.com/tac-gia/nguyen-ha/#person",
    "name": "Nguyễn Hà",
    "url": "https://www.example.com/tac-gia/nguyen-ha/"
  },
  "publisher": {
    "@id": "https://www.example.com/#organization"
  },
  "inLanguage": "vi-VN"
}
</script>
```

Lưu ý:

- `headline` nên khớp với tiêu đề bài viết hiển thị.
- `datePublished` là ngày xuất bản thực tế; `dateModified` là ngày cập nhật có ý nghĩa.
- Ảnh phải tồn tại, truy cập được và đại diện cho nội dung.
- Author phải là người hoặc tổ chức thực sự chịu trách nhiệm nội dung.
- Publisher cần tham chiếu đúng tổ chức.
- Không khai báo ngày trong tương lai hoặc thay ngày chỉ để làm nội dung trông mới.

Các thuộc tính và yêu cầu hiển thị của Article rich result có thể thay đổi; cần kiểm tra tài liệu Google tại thời điểm triển khai.

## 10. Ví dụ JSON-LD cho Product và Offer

Trang sản phẩm có thể mô tả Product cùng một Offer nếu trang thực sự hiển thị thông tin chào bán tương ứng.

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Product",
  "@id": "https://www.example.com/san-pham/may-loc-a/#product",
  "name": "Máy lọc nước A",
  "image": [
    "https://www.example.com/images/may-loc-a-front.jpg",
    "https://www.example.com/images/may-loc-a-side.jpg"
  ],
  "description": "Máy lọc nước dùng cho gia đình với hệ thống lọc nhiều cấp.",
  "sku": "MLA-001",
  "brand": {
    "@type": "Brand",
    "name": "Minh An"
  },
  "offers": {
    "@type": "Offer",
    "url": "https://www.example.com/san-pham/may-loc-a/",
    "priceCurrency": "VND",
    "price": "5900000",
    "availability": "https://schema.org/InStock",
    "itemCondition": "https://schema.org/NewCondition"
  }
}
</script>
```

Đây là dữ liệu giả định. Khi triển khai:

- Giá phải khớp với giá người dùng nhìn thấy và đơn vị tiền tệ.
- `availability` phải khớp tình trạng thực tế.
- Không đánh dấu InStock nếu sản phẩm hết hàng.
- SKU/GTIN chỉ dùng khi có dữ liệu xác thực.
- Hình ảnh phải đại diện cho sản phẩm và có thể truy cập.
- Không thêm aggregateRating hoặc review giả.

Một số trải nghiệm Product và Merchant listings có yêu cầu khác nhau. Không mặc định một bộ property áp dụng cho mọi trang bán hàng; kiểm tra tài liệu sản phẩm của Google và dữ liệu đang hiển thị.

## 11. Ví dụ JSON-LD cho BreadcrumbList

Breadcrumb mô tả đường dẫn phân cấp từ trang chủ đến trang hiện tại.

```html
<script type="application/ld+json">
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
      "name": "Thiết bị gia dụng",
      "item": "https://www.example.com/thiet-bi-gia-dung/"
    },
    {
      "@type": "ListItem",
      "position": 3,
      "name": "Máy lọc nước",
      "item": "https://www.example.com/thiet-bi-gia-dung/may-loc-nuoc/"
    },
    {
      "@type": "ListItem",
      "position": 4,
      "name": "Máy lọc nước A",
      "item": "https://www.example.com/san-pham/may-loc-a/"
    }
  ]
}
</script>
```

Vị trí bắt đầu từ 1 và tăng theo thứ tự. Tên và URL phải khớp breadcrumb thực tế. Không thêm cấp phân loại không tồn tại trong điều hướng chỉ để tăng độ sâu.

## 12. Kết nối các node bằng `@graph`

Một trang thường có nhiều thực thể có liên quan. `@graph` cho phép mô tả chúng trong một cấu trúc thống nhất.

### Ví dụ graph cho một bài viết

```json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://www.example.com/#organization",
      "name": "Công ty Minh An",
      "url": "https://www.example.com/"
    },
    {
      "@type": "WebSite",
      "@id": "https://www.example.com/#website",
      "url": "https://www.example.com/",
      "publisher": {
        "@id": "https://www.example.com/#organization"
      }
    },
    {
      "@type": "Person",
      "@id": "https://www.example.com/tac-gia/nguyen-ha/#person",
      "name": "Nguyễn Hà",
      "url": "https://www.example.com/tac-gia/nguyen-ha/"
    },
    {
      "@type": "WebPage",
      "@id": "https://www.example.com/huong-dan/bao-duong/#webpage",
      "url": "https://www.example.com/huong-dan/bao-duong/",
      "isPartOf": {
        "@id": "https://www.example.com/#website"
      },
      "mainEntity": {
        "@id": "https://www.example.com/huong-dan/bao-duong/#article"
      }
    },
    {
      "@type": "Article",
      "@id": "https://www.example.com/huong-dan/bao-duong/#article",
      "headline": "Cách bảo dưỡng máy lọc nước tại nhà",
      "mainEntityOfPage": {
        "@id": "https://www.example.com/huong-dan/bao-duong/#webpage"
      },
      "author": {
        "@id": "https://www.example.com/tac-gia/nguyen-ha/#person"
      },
      "publisher": {
        "@id": "https://www.example.com/#organization"
      }
    }
  ]
}
```

Trong graph:

- Organization xuất bản WebSite.
- WebSite chứa WebPage.
- WebPage có Article là nội dung chính.
- Article được viết bởi Person và xuất bản bởi Organization.

Đây là ví dụ minh họa quan hệ, không phải yêu cầu phải khai báo tất cả node cho mọi trang. Chỉ thêm node khi website có thông tin thật và có thể duy trì nhất quán.

### Tách định danh của trang và nội dung

Một URL có thể đại diện cho WebPage, còn nội dung chính là Article hoặc Product. Dùng ID riêng giúp phân biệt trang chứa nội dung với chính đối tượng nội dung. Không tạo nhiều ID cho cùng một node trong cùng graph.

### Kiểm soát xung đột giữa nhiều plugin

CMS hoặc plugin SEO có thể tự sinh Organization, WebSite, WebPage, Article và BreadcrumbList. Nếu một plugin khác cũng sinh graph riêng, kiểm tra:

- Có ID trùng nhưng thuộc tính khác nhau không?
- Có hai Organization đại diện cùng một doanh nghiệp không?
- Canonical URL và `@id` có thống nhất không?
- Publisher/author có bị gán nhầm không?
- Có nhiều Product markup khác nhau trên cùng trang không?

Mục tiêu là graph rõ ràng, không phải số lượng node nhiều nhất.

## 13. Structured data phải khớp với nội dung hiển thị

Một nguyên tắc quan trọng là markup phải mô tả nội dung mà người dùng có thể tiếp cận trên trang. Không khai báo thông tin không tồn tại hoặc che giấu nội dung trong schema chỉ để tạo rich result.

### Tính nhất quán của thông tin

Đối chiếu các trường:

- Tên và mô tả trong schema với nội dung trang.
- Giá, tiền tệ và tồn kho với thông tin đang hiển thị.
- Ngày xuất bản/cập nhật với lịch sử biên tập.
- Tác giả và nhà xuất bản với thông tin thực tế.
- Địa chỉ, giờ hoạt động và số điện thoại với thông tin doanh nghiệp.
- Breadcrumb với đường dẫn điều hướng.
- Hình ảnh với nội dung và đối tượng được mô tả.

Nếu dữ liệu thay đổi, cập nhật schema trong cùng quy trình cập nhật nội dung hoặc dữ liệu sản phẩm.

### Nội dung ẩn và nội dung có thể mở rộng

Nội dung trong accordion hoặc tab có thể vẫn là một phần của trang nếu người dùng có thể mở và truy cập. Tuy nhiên, không được đưa vào schema những đánh giá, câu hỏi, câu trả lời, giá hoặc thuộc tính không tồn tại trong nội dung thực tế.

### Đánh giá và review

Không tạo review, rating hoặc aggregateRating giả. Không lấy điểm đánh giá tổng từ một nguồn khác rồi trình bày như đánh giá của website nếu không có căn cứ. Một số loại đánh giá tự phục vụ (self-serving reviews) cho chính Organization hoặc LocalBusiness có thể không đủ điều kiện cho review snippet của Google. Kiểm tra chính sách hiện hành trước khi triển khai.

### Giá và tồn kho

Giá khuyến mãi, giá niêm yết và tồn kho có thể thay đổi theo biến thể, khu vực hoặc tài khoản. Chỉ đánh dấu dữ liệu mà người dùng có thể thấy và có thể xác minh. Nếu giá phụ thuộc lựa chọn biến thể, không gán một giá chung sai cho mọi biến thể.

### Dữ liệu cá nhân và dữ liệu nhạy cảm

Không đưa email cá nhân, số điện thoại riêng, dữ liệu khách hàng, token hoặc thông tin không cần thiết vào JSON-LD. Structured data nằm trong HTML có thể được đọc công khai; chỉ xuất bản dữ liệu mà website có quyền và lý do hợp lệ để công khai.

## 14. Điều kiện đủ tiêu chuẩn rich results

Google hỗ trợ một số trải nghiệm rich result dựa trên structured data. Mỗi loại có yêu cầu riêng về type, property, nội dung, khả năng truy cập và chính sách.

### Schema hợp lệ chưa chắc có rich result

Một validator có thể xác nhận cú pháp JSON-LD và type/property đúng. Tuy nhiên, trang vẫn có thể không đủ điều kiện rich result nếu:

- Thiếu thuộc tính bắt buộc của tính năng.
- Giá trị không khớp nội dung hiển thị.
- Nội dung vi phạm chính sách.
- Trang không thể crawl hoặc index.
- Loại schema không được Google hỗ trợ rich result.
- Google quyết định không hiển thị rich result cho truy vấn hoặc ngữ cảnh cụ thể.

### Nội dung và chính sách

Structured data cần:

- Phản ánh nội dung chính của trang.
- Không gây hiểu nhầm.
- Không đánh dấu nội dung không hiển thị hoặc không liên quan.
- Không giả mạo đánh giá, giá, tổ chức hoặc tác giả.
- Tuân thủ chính sách chung và chính sách riêng của rich result.

### Rich result có thể thay đổi theo thời gian

Google có thể thêm, sửa hoặc ngừng hỗ trợ một số dạng hiển thị. Vì vậy, không xây chiến lược schema dựa trên một danh sách cũ hoặc ảnh chụp SERP của đối thủ. Trước khi triển khai, kiểm tra tài liệu Search Gallery và yêu cầu hiện hành.

### Không cam kết thứ hạng hoặc CTR

Rich result có thể làm kết quả nổi bật hơn trong một số ngữ cảnh, nhưng không bảo đảm CTR tăng. Mức độ hiển thị còn phụ thuộc truy vấn, vị trí, thiết bị, đối thủ, ý định tìm kiếm và cách Google trình bày SERP.

## 15. Triển khai structured data trong website

Structured data có thể được sinh từ template, CMS, backend hoặc JavaScript. Cần chọn nơi triển khai phù hợp với nguồn dữ liệu và bảo đảm kết quả có thể được crawler đọc.

### Sinh JSON-LD từ dữ liệu có cấu trúc sẵn

Tốt nhất là lấy schema từ cùng nguồn dữ liệu dùng để render nội dung. Ví dụ Product JSON-LD nên được sinh từ bản ghi sản phẩm, giá và tồn kho đã được kiểm tra, không duy trì một bản giá riêng trong template.

### Server-side rendering

Server-side rendering có thể đưa JSON-LD vào HTML response ban đầu. Cách này giúp markup có sẵn cùng trang và dễ kiểm tra bằng View Source.

### Client-side rendering

Google có thể xử lý một số structured data được thêm bằng JavaScript, nhưng website cần bảo đảm script chạy ổn định và markup xuất hiện trong DOM đã render. Nếu dữ liệu phụ thuộc API lỗi hoặc hydration, structured data có thể thiếu hoặc sai. Với thông tin quan trọng, nên ưu tiên sinh markup từ dữ liệu đáng tin cậy và kiểm tra rendered HTML.

### Không để schema và nội dung tách nguồn

Ví dụ, CMS hiển thị giá 5.900.000 VND nhưng JSON-LD được hardcode giá 5.500.000 VND. Hai nguồn đã lệch nhau. Hãy dùng cùng một trường dữ liệu và kiểm thử sau khi thay đổi giá, tồn kho, biến thể hoặc ngôn ngữ.

### Nhiều trang dùng chung template

Template có thể sinh schema theo loại trang, nhưng phải kiểm tra dữ liệu từng bản ghi. Không xuất Product markup cho trang danh mục chỉ vì template có component sản phẩm. Không xuất Article markup cho trang tác giả hoặc trang tag nếu chúng không phải bài viết.

### Quản lý phiên bản và thay đổi

Ghi nhận:

- Loại schema được triển khai.
- Template và nhóm URL áp dụng.
- Nguồn dữ liệu.
- Người phụ trách.
- Ngày triển khai.
- Phiên bản plugin hoặc code.
- Các thay đổi chính sách/tính năng có thể ảnh hưởng.

Điều này giúp xác định nguyên nhân khi lỗi xuất hiện sau một lần deploy hoặc cập nhật CMS.

## 16. Kiểm tra cú pháp và tính hợp lệ

Kiểm tra structured data cần nhiều bước. Không nên chỉ dùng một công cụ rồi kết luận toàn bộ triển khai đã đúng.

### Rich Results Test

Rich Results Test của Google giúp kiểm tra các loại structured data được hỗ trợ cho rich results, các trường hợp lỗi và cảnh báo. Công cụ có thể kiểm tra URL hoặc đoạn code.

Sử dụng để:

- Xác định Google có phát hiện loại markup được hỗ trợ không.
- Tìm trường bắt buộc bị thiếu hoặc sai.
- Kiểm tra URL sau khi render.
- Xem markup có vấn đề ảnh hưởng điều kiện đủ tiêu chuẩn không.

Kết quả hợp lệ không bảo đảm rich result sẽ được hiển thị.

### Schema Markup Validator

Schema Markup Validator của schema.org kiểm tra markup theo vocabulary schema.org, kể cả các type/property không nhất thiết có rich result của Google.

Dùng công cụ này để kiểm tra ngữ nghĩa và cấu trúc schema rộng hơn. Không thay nó bằng Rich Results Test khi cần kiểm tra điều kiện của một tính năng Google cụ thể.

### View Source và rendered DOM

Kiểm tra JSON-LD trong HTML response ban đầu và DOM sau khi JavaScript chạy. Nếu markup chỉ xuất hiện sau một API call, xác minh request và quá trình render. Dùng URL Inspection để xem Google có thể truy cập trang và nội dung liên quan hay không.

### Google Search Console

Search Console có thể cung cấp báo cáo về một số loại structured data hoặc rich result được hỗ trợ khi website có dữ liệu phù hợp. Báo cáo giúp theo dõi lỗi và cảnh báo theo nhóm URL.

Không phải mọi type schema.org đều có báo cáo riêng. Việc không có enhancement report không đồng nghĩa mọi markup sai; cũng không có nghĩa tất cả schema đều được Google sử dụng.

### Kiểm tra JSON độc lập

Có thể kiểm tra cú pháp JSON bằng parser hoặc linter. Bước này phát hiện dấu phẩy thừa, dấu ngoặc thiếu, chuỗi sai định dạng. Tuy nhiên, JSON parse thành công không xác nhận schema đúng.

### Phân biệt Error và Warning

- **Error:** thường ngăn công cụ hiểu hoặc đánh giá markup cho tính năng tương ứng; cần xử lý.
- **Warning:** có thể là thuộc tính khuyến nghị bị thiếu hoặc vấn đề chưa làm mất khả năng nhận diện; cần đánh giá theo mục tiêu.

Đọc thông báo cụ thể và tài liệu chính thức. Không sửa warning bằng cách điền dữ liệu giả.

## 17. Quy trình triển khai và kiểm tra theo từng bước

### Bước 1: Xác định đối tượng chính của URL

Trang đang mô tả một bài viết, sản phẩm, tổ chức, doanh nghiệp địa phương hay sự kiện? Chọn type theo nội dung thực tế.

### Bước 2: Kiểm tra tính phù hợp của rich result

Xem loại schema có được Google hỗ trợ cho trải nghiệm tìm kiếm nào không. Nếu không có rich result tương ứng, schema vẫn có thể hữu ích như mô tả ngữ nghĩa, nhưng không nên đặt mục tiêu hiển thị không có căn cứ.

### Bước 3: Lập bản đồ dữ liệu

Liệt kê property, nguồn dữ liệu, kiểu dữ liệu và nơi người dùng nhìn thấy thông tin đó. Xác định trường nào bắt buộc, khuyến nghị hoặc tùy chọn theo tài liệu hiện hành.

### Bước 4: Xác định ID và quan hệ

Chọn ID ổn định cho Organization, WebSite, WebPage, Article/Product và các thực thể liên quan. Dùng tham chiếu nhất quán khi cần.

### Bước 5: Sinh JSON-LD

Sinh từ dữ liệu thật của CMS/backend. Tránh hardcode giá, ngày, tồn kho hoặc tác giả có thể thay đổi.

### Bước 6: Kiểm tra cú pháp

Parse JSON và kiểm tra cấu trúc. Đảm bảo không có placeholder, giá trị null hoặc property sai kiểu.

### Bước 7: Kiểm tra vocabulary và rich result

Dùng Schema Markup Validator để kiểm tra schema.org và Rich Results Test để kiểm tra loại Google hỗ trợ.

### Bước 8: Kiểm tra trang thực tế

Mở URL, xem HTML/DOM, đối chiếu nội dung hiển thị, canonical, robots, status và khả năng crawl. Kiểm tra desktop/mobile nếu markup được sinh khác nhau.

### Bước 9: Triển khai theo nhóm URL

Thử trên một số URL đại diện cho template. Kiểm tra nhiều bản ghi, biến thể, ngôn ngữ và trạng thái dữ liệu trước khi mở rộng.

### Bước 10: Theo dõi sau phát hành

Theo dõi Search Console, lỗi structured data, log, thay đổi dữ liệu và rich result thực tế. Ghi lại thời điểm triển khai để so sánh.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A[Chọn URL và đối tượng nội dung chính] --> B[Chọn type schema phù hợp]
    B --> C[Đối chiếu yêu cầu rich result nếu có]
    C --> D[Lập bản đồ property và nguồn dữ liệu]
    D --> E[Thiết kế ID và quan hệ thực thể]
    E --> F[Sinh JSON-LD từ dữ liệu thật]
    F --> G[Parse JSON và kiểm tra Schema.org]
    G --> H[Kiểm tra Rich Results Test]
    H --> I[Đối chiếu HTML/DOM và nội dung hiển thị]
    I --> J[Triển khai theo nhóm template]
    J --> K[Theo dõi Search Console và rich result]
    K --> L{Có lỗi hoặc dữ liệu lệch?}
    L -->|Có| M[Sửa nguồn dữ liệu hoặc markup]
    M --> G
    L -->|Không| N[Ghi nhận và giám sát định kỳ]
```

## 18. Các lỗi structured data thường gặp

### Chọn sai type

Ví dụ đánh dấu trang danh mục là Product, trang giới thiệu là Article hoặc trang tìm kiếm là LocalBusiness. Hãy xác định đối tượng chính trước khi chọn type.

### Thiếu property hoặc sai kiểu dữ liệu

Ví dụ `datePublished` chứa văn bản tự do không phải ngày hợp lệ, `image` dùng đường dẫn không truy cập được hoặc `offers` là chuỗi thay vì một Offer node. Kiểm tra schema và tài liệu rich result.

### JSON không hợp lệ

Các lỗi thường gặp:

- Thiếu dấu ngoặc kép.
- Dấu phẩy thừa.
- Thiếu dấu ngoặc đóng.
- Escape ký tự sai.
- Chèn comment vào JSON.
- CMS sinh chuỗi HTML không được escape.

### Schema không khớp nội dung

Ví dụ markup ghi giá 5.900.000 VND nhưng trang hiển thị 6.200.000 VND; bài viết ghi ngày cập nhật mới nhưng không có thay đổi; schema liệt kê review không tồn tại trên trang. Đây là vấn đề chất lượng và chính sách, không chỉ là lỗi cú pháp.

### Dữ liệu placeholder hoặc rỗng

Không xuất `name: "Product name"`, `price: "0"`, `image: ""` hoặc tác giả mặc định khi dữ liệu thật chưa có. Nếu thiếu dữ liệu, bỏ property tùy chọn hoặc xử lý theo logic template.

### ID không nhất quán

Một Organization có thể bị mô tả bằng nhiều ID khác nhau trên mỗi trang. Chọn quy ước ID ổn định và tái sử dụng.

### Trùng markup từ plugin

Nhiều plugin có thể tạo các graph khác nhau. Kiểm tra cả markup trong source và DOM; gỡ cấu hình trùng hoặc điều chỉnh nguồn sinh dữ liệu.

### Markup chỉ có trên desktop

Nếu mobile là phiên bản được dùng để index, structured data chỉ có trên desktop có thể không được phát hiện. Bảo đảm markup và nội dung cần thiết có trên phiên bản mobile.

### Schema bị thêm sau khi tương tác

Nếu JSON-LD chỉ được tạo sau click hoặc thao tác, crawler có thể không nhận được trong quá trình render. Hãy cung cấp markup cùng trang hoặc bảo đảm nó xuất hiện ổn định mà không cần tương tác khó mô phỏng.

### Kỳ vọng sai về rich results

Markup hợp lệ không đảm bảo Google hiển thị. Không mở rộng markup hoặc tạo nội dung giả để cố ép hiển thị.

## 19. Structured data cho website đa ngôn ngữ và nhiều thị trường

Website đa ngôn ngữ cần giữ ngữ nghĩa nhất quán nhưng giá trị văn bản, URL và thông tin thị trường có thể khác nhau.

### `inLanguage`

`inLanguage` có thể mô tả ngôn ngữ của website, trang hoặc nội dung phù hợp. Dùng mã ngôn ngữ đúng như `vi-VN` khi nội dung là tiếng Việt cho thị trường Việt Nam.

### URL theo locale

Nếu mỗi ngôn ngữ có URL riêng, `url`, `@id`, `mainEntityOfPage` và các liên kết cần trỏ đúng URL của phiên bản tương ứng. Không dùng URL tiếng Anh trong markup của trang tiếng Việt nếu nó mô tả một trang khác.

### Hreflang không được thay thế bởi schema

`inLanguage` mô tả ngôn ngữ của nội dung; hreflang thể hiện các phiên bản ngôn ngữ/khu vực tương đương cho công cụ tìm kiếm. Hai cơ chế có mục đích khác nhau và không thay thế nhau.

### Giá và tiền tệ theo thị trường

Product/Offer cần phản ánh giá, tiền tệ và khả năng cung cấp thực tế cho người dùng của trang. Nếu website phục vụ nhiều thị trường, không gắn cùng một giá VND vào trang EUR hoặc ngược lại. Cẩn trọng với giá phụ thuộc vị trí, đăng nhập hoặc lựa chọn biến thể.

### Thông tin địa phương

LocalBusiness cần dùng tên, địa chỉ, số điện thoại, giờ hoạt động và khu vực phục vụ đúng với cơ sở được mô tả. Không hợp nhất nhiều chi nhánh thành một địa chỉ nếu dữ liệu không phản ánh thực tế.

## 20. Quản trị structured data trên website lớn

Website có hàng nghìn hoặc hàng triệu URL cần quản trị schema theo template và nguồn dữ liệu. Việc triển khai thủ công từng URL dễ tạo sai lệch và khó cập nhật.

### Xây mapping theo template

| Template | Đối tượng chính | Type có thể phù hợp | Nguồn dữ liệu |
|---|---|---|---|
| Trang chủ | Website/tổ chức | WebSite, Organization | Cấu hình website và hồ sơ tổ chức. |
| Trang sản phẩm | Sản phẩm và offer | Product, Offer | PIM/CMS, giá, tồn kho và biến thể. |
| Bài viết | Nội dung biên tập | Article/BlogPosting, Person | CMS, tác giả, ngày và nội dung. |
| Trang danh mục | Trang danh sách | CollectionPage hoặc WebPage, BreadcrumbList | Taxonomy và điều hướng. |
| Trang địa điểm | Cơ sở kinh doanh | LocalBusiness phù hợp | Hệ thống địa điểm và thông tin vận hành. |
| Trang sự kiện | Sự kiện | Event | Hệ thống quản lý sự kiện. |

Đây là mapping gợi ý. Không phải template nào cũng cần mọi type; lựa chọn phụ thuộc nội dung và yêu cầu hỗ trợ.

### Kiểm thử dữ liệu biên

Kiểm tra:

- Sản phẩm không có giá.
- Sản phẩm hết hàng.
- Nhiều biến thể.
- Tên sản phẩm dài.
- Ảnh bị xóa hoặc URL ảnh đổi.
- Bài viết không có tác giả cá nhân.
- Ngày cập nhật chưa xác định.
- Ngôn ngữ hoặc tiền tệ khác.
- Chi nhánh tạm đóng cửa.

Schema phải xử lý trạng thái thiếu dữ liệu đúng cách, không tự điền giá trị giả.

### Monitoring theo template

Theo dõi lỗi theo loại schema, template, release và nguồn dữ liệu. Nếu hàng nghìn URL cùng lỗi sau một lần cập nhật plugin, xử lý generator/template thay vì sửa từng trang.

### Quy trình thay đổi dữ liệu

Khi cập nhật giá, tồn kho, tác giả, ngày hoặc địa chỉ:

1. Xác định nguồn dữ liệu chuẩn.
2. Cập nhật nội dung hiển thị.
3. Cập nhật JSON-LD từ cùng nguồn.
4. Kiểm tra URL mẫu và trường hợp biên.
5. Theo dõi lỗi sau phát hành.

## 21. Đo lường tác động và KPI

Không đánh giá structured data chỉ bằng số lượng schema được thêm hoặc số URL hợp lệ trong validator. Cần theo dõi tính chính xác, độ bao phủ và kết quả của tính năng tìm kiếm khi có dữ liệu.

### Chỉ số kỹ thuật

- Tỷ lệ JSON-LD parse thành công.
- Tỷ lệ URL có type đúng theo template.
- Số lỗi và cảnh báo theo loại schema.
- Số trang có property bắt buộc bị thiếu.
- Số trường dữ liệu không khớp nội dung hiển thị.
- Số ID trùng hoặc thực thể bị định danh không nhất quán.
- Số URL bị markup trùng từ nhiều plugin.

### Chỉ số rich result

- Số URL đủ điều kiện theo Rich Results Test cho tính năng tương ứng.
- Số lỗi trong enhancement report nếu Google cung cấp.
- Số URL được phát hiện/ghi nhận trong báo cáo liên quan.
- Impressions, clicks và CTR của loại kết quả khi Search Console có dữ liệu phù hợp.

Không phải mọi schema đều có rich result hoặc báo cáo riêng. Chỉ so sánh các nhóm có định nghĩa và dữ liệu tương ứng.

### Chỉ số kinh doanh

- Organic clicks đến trang sản phẩm/bài viết.
- CTR và chuyển đổi theo landing page.
- Tỷ lệ người dùng đến đúng sản phẩm/địa điểm/sự kiện.
- Doanh thu hoặc lead từ nhóm trang được triển khai.

Các chỉ số kinh doanh chịu ảnh hưởng của nhiều yếu tố. Không quy kết thay đổi traffic hoặc conversion cho schema nếu không có phân tích kiểm soát.

### KPI nội bộ tham khảo

```text
Tỷ lệ URL có structured data hợp lệ =
  Số URL mẫu có markup parse được và đúng type/property
  / Tổng URL mẫu được kiểm tra
  × 100%

Tỷ lệ dữ liệu khớp nội dung =
  Số URL có các trường schema khớp nội dung hiển thị
  / Tổng URL mẫu được kiểm tra
  × 100%

Tỷ lệ lỗi theo template =
  Số URL có lỗi structured data trong template
  / Tổng URL được kiểm tra trong template
  × 100%
```

Đây là KPI quản trị nội bộ, không phải tín hiệu xếp hạng. Định nghĩa mẫu kiểm tra, loại lỗi và tiêu chí hợp lệ trước khi theo dõi.

## 22. Ví dụ thực hành: triển khai schema cho website bán hàng

### Bối cảnh giả định

Một website bán thiết bị gia dụng có các loại trang:

| Template | Nội dung hiển thị | Dữ liệu nguồn |
|---|---|---|
| Trang chủ | Tên thương hiệu, logo, liên kết chính | Hồ sơ tổ chức và cấu hình website. |
| Trang sản phẩm | Tên, mô tả, ảnh, SKU, giá, tồn kho | PIM và hệ thống quản lý đơn hàng. |
| Bài hướng dẫn | Tiêu đề, tác giả, ngày xuất bản/cập nhật | CMS và hồ sơ tác giả. |
| Danh mục | Breadcrumb và danh sách sản phẩm | Taxonomy và catalog. |

Nhóm SEO muốn triển khai JSON-LD nhưng phát hiện:

- Một plugin đã tạo Organization và WebSite trên mọi trang.
- Theme tạo thêm Article trên trang sản phẩm.
- Giá sản phẩm trong JSON-LD được hardcode và khác giá hiển thị.
- Một số sản phẩm hết hàng vẫn được đánh dấu InStock.
- Bài viết có `dateModified` được cập nhật mỗi lần trang render.
- Tác giả dùng tên hiển thị nhưng không có hồ sơ tác giả thống nhất.
- Breadcrumb trong markup khác breadcrumb trên giao diện.

Đây là tình huống giả định. Cần kiểm tra HTML, dữ liệu CMS và cấu hình plugin trước khi sửa.

### Nhiệm vụ

1. Lập mapping type/property cho từng template.
2. Xác định markup nào trùng hoặc sai type.
3. Chọn nguồn dữ liệu chuẩn cho giá, tồn kho, tác giả và ngày cập nhật.
4. Thiết kế ID ổn định cho Organization, WebSite, WebPage, Article và Product.
5. Đề xuất cách sinh Product/Offer và Article JSON-LD.
6. Xác định cách biểu diễn sản phẩm hết hàng và trường hợp thiếu giá.
7. Sửa breadcrumb markup để khớp giao diện.
8. Lập kế hoạch kiểm tra bằng Schema Markup Validator, Rich Results Test và Search Console.
9. Đề xuất KPI theo template và quy trình giám sát sau deploy.

### Sản phẩm cần nộp

- Bảng mapping schema theo template.
- Bản JSON-LD mẫu cho Organization, Product/Offer, Article và BreadcrumbList.
- Quy tắc định danh `@id` và liên kết thực thể.
- Danh sách lỗi và cách khắc phục.
- Kế hoạch kiểm thử và KPI.

### Gợi ý tự đối chiếu

Một lời giải tốt cần giữ Organization/WebSite từ một nguồn duy nhất; loại Article sai khỏi trang sản phẩm; lấy giá và tồn kho từ nguồn dữ liệu sản phẩm; không cập nhật `dateModified` khi nội dung không thay đổi; dùng hồ sơ tác giả có thật; và bảo đảm breadcrumb markup phản ánh điều hướng hiển thị. Sau khi sửa, kiểm tra cả cú pháp, type/property, nội dung thực tế và điều kiện rich result.

## 23. Những sai lầm thường gặp

- **Cho rằng schema là yếu tố bảo đảm tăng hạng:** structured data không bảo đảm thứ hạng. Tập trung mô tả chính xác nội dung và trải nghiệm.
- **Đồng nhất schema hợp lệ với rich result:** hai điều kiện khác nhau. Kiểm tra yêu cầu của Google riêng.
- **Chọn type chỉ vì muốn có rich result:** dễ đánh dấu sai nội dung. Chọn type theo thực thể thực tế.
- **Markup thông tin không hiển thị:** có thể vi phạm chính sách hoặc gây hiểu nhầm. Đồng bộ với nội dung người dùng truy cập.
- **Dùng giá/tồn kho hardcode:** dữ liệu nhanh lỗi thời. Sinh từ nguồn dữ liệu chuẩn.
- **Tạo review hoặc rating giả:** dữ liệu sai và có thể vi phạm chính sách. Chỉ đánh dấu đánh giá thật và phù hợp.
- **Dùng `sameAs` tùy tiện:** có thể liên kết nhầm thực thể. Chỉ dùng hồ sơ nhận diện chính thức.
- **Tạo `@id` mới trên từng trang cho cùng tổ chức:** làm graph phân mảnh. Duy trì định danh ổn định.
- **Trộn nhiều plugin schema:** tạo node trùng hoặc giá trị mâu thuẫn. Chọn nguồn sinh markup rõ ràng.
- **Coi JSON parse được là schema đúng:** parser chỉ kiểm tra cú pháp. Dùng validator phù hợp.
- **Coi warning là lỗi bắt buộc phải lấp:** có thể dẫn đến dữ liệu giả. Chỉ thêm property có căn cứ.
- **Đưa mọi schema vào mọi URL:** làm markup không liên quan. Mapping theo template và nội dung.
- **Không kiểm tra mobile:** markup có thể thiếu ở phiên bản được dùng để index. Kiểm tra rendered mobile.
- **Không cập nhật schema sau khi nội dung thay đổi:** giá, ngày hoặc địa chỉ bị lệch. Tích hợp schema vào quy trình xuất bản.
- **Kỳ vọng Google luôn hiển thị rich result:** hiển thị phụ thuộc ngữ cảnh và quyết định của Google. Theo dõi thay vì cam kết.

## 24. Checklist triển khai structured data

### Mô hình nội dung

- [ ] Đã xác định đối tượng chính của URL.
- [ ] Type phù hợp với nội dung thật.
- [ ] Property có đúng kiểu dữ liệu và ý nghĩa.
- [ ] Quan hệ giữa author, publisher, product, offer và webpage được mô tả đúng.
- [ ] `@id` ổn định và không tạo node trùng.
- [ ] `sameAs` chỉ trỏ đến hồ sơ đúng thực thể.

### Chất lượng dữ liệu

- [ ] Tên, mô tả, hình ảnh và ngày khớp nội dung hiển thị.
- [ ] Giá, tiền tệ, tồn kho và biến thể chính xác.
- [ ] Tác giả, publisher và địa chỉ có thật.
- [ ] Không có placeholder, null hoặc dữ liệu giả.
- [ ] Không có review/rating không xác thực.
- [ ] Dữ liệu không chứa thông tin cá nhân không cần thiết.

### Kỹ thuật

- [ ] JSON-LD parse thành công.
- [ ] Không có markup trùng hoặc xung đột từ plugin.
- [ ] Markup có trong HTML/DOM mà crawler có thể đọc.
- [ ] URL, canonical, robots và status phù hợp.
- [ ] Mobile và desktop có dữ liệu tương đương.
- [ ] Các trường động được sinh từ nguồn dữ liệu chuẩn.

### Kiểm định và vận hành

- [ ] Đã dùng Schema Markup Validator.
- [ ] Đã dùng Rich Results Test cho tính năng Google tương ứng.
- [ ] Đã kiểm tra URL đại diện cho từng template.
- [ ] Đã theo dõi enhancement report khi có.
- [ ] Đã ghi nhận release, owner và nguồn dữ liệu.
- [ ] Có quy trình kiểm tra lại khi schema/policy thay đổi.

## 25. Tự kiểm tra kiến thức

1. Structured data và schema.org khác nhau như thế nào?
2. Type, property và relationship có vai trò gì?
3. Vì sao structured data không thay thế nội dung hiển thị?
4. JSON-LD khác Microdata và RDFa ở cách triển khai nào?
5. `@context`, `@type`, `@id` và `@graph` dùng để làm gì?
6. Vì sao nên duy trì ID ổn định cho Organization và WebSite?
7. Khi nào dùng Article, Product, Offer và BreadcrumbList?
8. Vì sao giá và tồn kho phải lấy từ nguồn dữ liệu thật?
9. Schema hợp lệ có bảo đảm Google hiển thị rich result không?
10. Rich Results Test và Schema Markup Validator khác nhau ra sao?
11. Làm thế nào phát hiện schema trùng từ nhiều plugin?
12. Vì sao structured data phải có trên phiên bản mobile được dùng để index?
13. `inLanguage` khác hreflang như thế nào?
14. Cần theo dõi những KPI nào sau triển khai?

Người học đạt yêu cầu khi có thể chọn đúng schema theo nội dung, mô tả quan hệ thực thể, tạo JSON-LD hợp lệ, kiểm tra tính nhất quán và giải thích rõ giới hạn của rich results.

## 26. Nguyên tắc áp dụng vào dữ liệu có cấu trúc

Hãy bắt đầu từ đối tượng chính mà URL mô tả. Chọn type và property theo ngữ nghĩa thực tế của schema.org, sau đó kiểm tra xem Google có hỗ trợ rich result tương ứng hay không. Dùng JSON-LD khi phù hợp, duy trì `@id` ổn định và liên kết Organization, WebSite, WebPage, Article, Product hoặc các thực thể khác bằng quan hệ rõ ràng.

Sinh dữ liệu từ cùng nguồn dùng để hiển thị nội dung. Giá, tồn kho, tác giả, ngày, hình ảnh và breadcrumb phải chính xác; không thêm thông tin ẩn, review giả hoặc placeholder. Kiểm tra cả cú pháp JSON, vocabulary schema.org, điều kiện rich result, HTML/DOM đã render và phiên bản mobile. Dùng Search Console để theo dõi các báo cáo có hỗ trợ, nhưng không coi việc markup hợp lệ là bảo đảm index, rich result hoặc thứ hạng.

Quản trị schema theo template và nguồn dữ liệu để tránh trùng lặp, sai lệch và lỗi hàng loạt. Khi nội dung hoặc chính sách thay đổi, cập nhật markup, kiểm tra URL mẫu và ghi nhận kết quả. Structured data có giá trị khi nó mô tả đúng website, giúp máy hiểu ngữ cảnh và duy trì được chất lượng dữ liệu lâu dài.

## 27. Tài liệu tham khảo

- Schema.org, [Getting Started](https://schema.org/docs/gs.html): giới thiệu vocabulary và cách sử dụng schema.org.
- Schema.org, [Full Hierarchy](https://schema.org/docs/full.html): danh sách type và cấu trúc phân cấp.
- Google Search Central, [Introduction to structured data markup in Google Search](https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data): vai trò, định dạng và nguyên tắc triển khai structured data.
- Google Search Central, [General structured data guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies): chính sách chung đối với structured data.
- Google Search Central, [Search Gallery](https://developers.google.com/search/docs/appearance/structured-data/search-gallery): các loại rich results và yêu cầu liên quan.
- Google, [Rich Results Test](https://search.google.com/test/rich-results): kiểm tra structured data cho các rich results được hỗ trợ.
- Schema.org, [Schema Markup Validator](https://validator.schema.org/): kiểm tra markup theo vocabulary schema.org.
- Google Search Central, [Understand how structured data works](https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data): giải thích cách Google xử lý structured data và giới hạn của rich results.
