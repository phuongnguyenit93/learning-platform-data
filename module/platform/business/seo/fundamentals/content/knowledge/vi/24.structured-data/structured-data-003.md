# So sánh JSON-LD, Microdata và RDFa khi chọn cách biểu diễn dữ liệu có cấu trúc

Dữ liệu có cấu trúc (structured data) giúp mô tả rõ thực thể và quan hệ trên một trang web, chẳng hạn bài viết có tiêu đề, tác giả và ngày xuất bản; sản phẩm có tên, thương hiệu và tình trạng cung cấp; hoặc doanh nghiệp có tên, địa chỉ và thông tin liên hệ. Công cụ tìm kiếm có thể dùng dữ liệu này để hiểu nội dung và đánh giá khả năng hiển thị một số dạng kết quả tìm kiếm nâng cao khi trang đáp ứng yêu cầu tương ứng.

Schema.org cung cấp bộ từ vựng để mô tả các loại thực thể và thuộc tính. JSON-LD, Microdata và RDFa là ba cách biểu diễn bộ từ vựng đó trong tài liệu web. Chúng không phải ba bộ dữ liệu khác nhau: cùng một thực thể `Article` có thể được mô tả bằng cả ba cú pháp, nhưng cách đặt markup, liên kết thuộc tính với nội dung và cách bảo trì khác nhau.

Khi chọn định dạng, cần cân nhắc hệ thống CMS, kiến trúc render, khả năng kiểm soát dữ liệu, độ phức tạp của trang và quy trình bảo trì. JSON-LD thường thuận tiện vì tách dữ liệu khỏi HTML hiển thị; Microdata và RDFa gắn thuộc tính trực tiếp vào các phần tử HTML. Dù chọn cách nào, dữ liệu phải chính xác, phù hợp với nội dung người dùng nhìn thấy và được kiểm tra bằng công cụ phù hợp. Markup hợp lệ không bảo đảm trang sẽ có rich result hoặc tăng thứ hạng.

## 1. Structured data, Schema.org và cú pháp biểu diễn

### 1.1. Dữ liệu có cấu trúc là gì?

Dữ liệu có cấu trúc là cách biểu diễn thông tin theo một mô hình rõ ràng để phần mềm có thể nhận diện loại thực thể, thuộc tính và quan hệ. Thay vì chỉ đọc một đoạn văn và tự suy luận đâu là tác giả, ngày xuất bản hoặc tên sản phẩm, hệ thống có thể nhận được các trường được gắn nhãn.

Ví dụ, một bài viết có thể được mô tả bằng các thông tin:

- Loại thực thể: `Article`.
- Tiêu đề: `headline`.
- Tác giả: `author`.
- Ngày xuất bản: `datePublished`.
- Ngày cập nhật: `dateModified`.
- Hình ảnh: `image`.
- Nội dung chính: `articleBody`.

Thông tin này bổ sung ngữ nghĩa cho trang. Nó không thay thế nội dung hiển thị, cấu trúc heading, liên kết nội bộ hoặc các yếu tố kỹ thuật SEO khác.

### 1.2. Schema.org là bộ từ vựng, không phải một định dạng markup

Schema.org cung cấp từ vựng dùng để mô tả các loại thực thể và thuộc tính. Ví dụ:

- `Article`, `NewsArticle`, `BlogPosting` cho nội dung xuất bản.
- `Product`, `Offer`, `AggregateRating` cho sản phẩm và thông tin thương mại phù hợp.
- `Organization`, `LocalBusiness`, `Person` cho tổ chức, doanh nghiệp và con người.
- `BreadcrumbList` và `ListItem` cho cấu trúc breadcrumb.
- `Event`, `Recipe`, `JobPosting` cho những loại nội dung tương ứng.

Schema.org định nghĩa ý nghĩa của type và property. JSON-LD, Microdata và RDFa là các cú pháp dùng để đưa những thông tin đó vào trang.

### 1.3. Phân biệt vocabulary và syntax

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Vocabulary | Định nghĩa loại thực thể và thuộc tính | `Article`, `headline`, `author` |
| Syntax/format | Cách viết và gắn dữ liệu vào tài liệu | JSON-LD, Microdata, RDFa |
| Structured data | Dữ liệu cụ thể được tạo từ vocabulary bằng một syntax | Bài viết có tiêu đề, tác giả, ngày xuất bản |
| Search feature | Cách công cụ tìm kiếm có thể trình bày dữ liệu đủ điều kiện | Một dạng rich result được hỗ trợ |

Không nên nói JSON-LD là một schema thay thế Schema.org. JSON-LD là một cách tuần tự hóa dữ liệu liên kết; Schema.org là bộ từ vựng thường được sử dụng bên trong dữ liệu đó.

### 1.4. Một nội dung có thể được biểu diễn bằng nhiều cú pháp

Giả sử trang có một bài viết với tiêu đề “Cách chọn máy lọc nước cho gia đình”, tác giả “Nguyễn An”, ngày xuất bản và hình ảnh đại diện. Cùng một tập thông tin có thể được viết bằng JSON-LD, Microdata hoặc RDFa.

Điểm khác biệt chính nằm ở cách gắn dữ liệu:

- JSON-LD đặt một đối tượng JSON trong phần tử `<script type="application/ld+json">`.
- Microdata dùng các thuộc tính HTML như `itemscope`, `itemtype` và `itemprop`.
- RDFa dùng các thuộc tính như `vocab`, `typeof`, `property` và `resource`.

## 2. JSON-LD là gì?

JSON-LD (JSON for Linked Data) biểu diễn dữ liệu liên kết bằng cú pháp JSON. Trên website, dữ liệu thường được đặt trong phần tử script có type `application/ld+json`. Nội dung script không phải JavaScript để thực thi; nó là một khối dữ liệu có cấu trúc.

### 2.1. Cấu trúc cơ bản

Ví dụ tối giản:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Cách chọn máy lọc nước cho gia đình",
  "author": {
    "@type": "Person",
    "name": "Nguyễn An"
  }
}
</script>
```

Các thành phần chính:

- `@context`: xác định ngữ cảnh và cách diễn giải các term; với Schema.org thường dùng `https://schema.org`.
- `@type`: xác định loại thực thể, ví dụ `Article`.
- `headline`: thuộc tính mô tả tiêu đề.
- `author`: thuộc tính có thể chứa một thực thể lồng nhau kiểu `Person`.
- `name`: tên của tác giả.

JSON-LD có thể được đặt trong `<head>` hoặc `<body>`. Nên sinh dữ liệu từ cùng nguồn dữ liệu CMS hoặc backend với nội dung trang để hạn chế sai khác.

### 2.2. Biểu diễn quan hệ lồng nhau

Một bài viết có tác giả và nhà xuất bản. JSON-LD cho phép biểu diễn các thực thể liên quan bên trong một đối tượng:

```json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Cách chọn máy lọc nước cho gia đình",
  "author": {
    "@type": "Person",
    "name": "Nguyễn An"
  },
  "publisher": {
    "@type": "Organization",
    "name": "Tạp chí Sống Khỏe"
  }
}
```

Quan hệ lồng nhau giúp mô tả thực thể rõ hơn mà không cần gắn thuộc tính vào từng node HTML hiển thị.

### 2.3. Dùng @id để định danh thực thể

`@id` cung cấp một định danh cho node trong đồ thị dữ liệu. Ví dụ:

```json
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "@id": "https://www.example.com/#organization",
  "name": "Example Việt Nam",
  "url": "https://www.example.com/"
}
```

Các node khác có thể tham chiếu cùng thực thể bằng `@id`, giúp tránh mô tả tổ chức như nhiều đối tượng không liên quan. Định danh nên ổn định và được dùng nhất quán trên những trang có cùng thực thể.

### 2.4. Dùng @graph cho nhiều thực thể trên một trang

Một trang có thể chứa nhiều thực thể liên quan, chẳng hạn `WebPage`, `Article`, `Person` và `Organization`. `@graph` cho phép đưa nhiều node vào một đồ thị:

```json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://www.example.com/#organization",
      "name": "Example Việt Nam",
      "url": "https://www.example.com/"
    },
    {
      "@type": "WebPage",
      "@id": "https://www.example.com/huong-dan/chon-may-loc/#webpage",
      "url": "https://www.example.com/huong-dan/chon-may-loc/"
    },
    {
      "@type": "Article",
      "@id": "https://www.example.com/huong-dan/chon-may-loc/#article",
      "headline": "Cách chọn máy lọc nước cho gia đình",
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

Ví dụ minh họa cách liên kết các node. Khi triển khai, chỉ khai báo những thực thể và thuộc tính có dữ liệu chính xác, phù hợp với trang.

### 2.5. Ưu điểm và hạn chế của JSON-LD

**Ưu điểm**

- Dữ liệu tách khỏi markup trình bày, dễ đọc và quản lý.
- Thuận tiện sinh tự động từ CMS, database hoặc template.
- Dễ biểu diễn các thực thể lồng nhau và quan hệ qua `@id`.
- Có thể đặt trong `<head>` mà không làm HTML hiển thị phức tạp hơn.
- Dễ kiểm tra, so sánh và quản lý bằng công cụ xử lý JSON.

**Hạn chế**

- Có thể bị lệch so với nội dung hiển thị nếu sinh từ nguồn dữ liệu khác.
- JSON sai cú pháp, dấu phẩy thừa hoặc kiểu dữ liệu sai có thể làm cả khối không được phân tích.
- Nếu chỉ được thêm bằng JavaScript sau khi tải, cần xác minh crawler có thể render và đọc được.
- Dữ liệu trong script không tự bảo đảm nội dung tương ứng tồn tại hoặc dễ thấy với người dùng.

## 3. Microdata là gì?

Microdata là cách nhúng dữ liệu có cấu trúc trực tiếp vào các phần tử HTML thông qua những thuộc tính chuyên dụng. Thay vì tạo một khối JSON riêng, người viết gắn loại thực thể và thuộc tính vào các node chứa nội dung.

### 3.1. Ba thuộc tính cốt lõi

- `itemscope`: đánh dấu phần tử bắt đầu một thực thể.
- `itemtype`: chỉ định loại thực thể, thường là URL type của Schema.org.
- `itemprop`: chỉ định thuộc tính của thực thể.

Ví dụ:

```html
<article itemscope itemtype="https://schema.org/Article">
  <h1 itemprop="headline">Cách chọn máy lọc nước cho gia đình</h1>
  <p>
    Tác giả:
    <span itemprop="author" itemscope itemtype="https://schema.org/Person">
      <span itemprop="name">Nguyễn An</span>
    </span>
  </p>
</article>
```

Phần tử `<article>` tạo một item kiểu `Article`. `headline` và `author` là các property của item đó. Phần tử `<span>` bên trong có `itemscope` tạo một thực thể `Person` lồng trong thuộc tính `author`.

### 3.2. Dùng itemprop với giá trị không phải text hiển thị

Microdata có quy tắc lấy giá trị tùy loại phần tử HTML. Ví dụ:

- `meta`: lấy từ thuộc tính `content`.
- `img`: lấy từ `src`.
- `a`, `area`, `link`: lấy từ `href`.
- `time`: có thể lấy giá trị máy đọc từ `datetime`.
- Nhiều phần tử văn bản khác: lấy nội dung text.

Ví dụ:

```html
<article itemscope itemtype="https://schema.org/Article">
  <h1 itemprop="headline">Cách chọn máy lọc nước cho gia đình</h1>
  <meta itemprop="datePublished" content="2026-10-12">
  <time itemprop="dateModified" datetime="2026-11-03">
    Cập nhật ngày 03/11/2026
  </time>
  <img
    itemprop="image"
    src="https://www.example.com/images/may-loc-nuoc.jpg"
    alt="Máy lọc nước đặt trong gian bếp"
  >
</article>
```

Giá trị máy đọc cần chính xác và phù hợp với nội dung hiển thị. Ngày trong `content` hoặc `datetime` không được khác ngày mà trang tuyên bố.

### 3.3. Dùng itemid để định danh

Microdata có thuộc tính `itemid` để cung cấp định danh cho item, thường dùng cùng `itemscope` và `itemtype`:

```html
<div
  itemscope
  itemtype="https://schema.org/Organization"
  itemid="https://www.example.com/#organization"
>
  <span itemprop="name">Example Việt Nam</span>
  <a itemprop="url" href="https://www.example.com/">Website</a>
</div>
```

Định danh nên ổn định và thống nhất nếu cùng một tổ chức được mô tả trên nhiều trang.

### 3.4. Ưu điểm và hạn chế của Microdata

**Ưu điểm**

- Dữ liệu được gắn trực tiếp với nội dung HTML tương ứng.
- Có thể giúp người bảo trì nhìn thấy mối liên hệ giữa property và phần tử hiển thị.
- Phù hợp với website có template HTML ổn định và nội dung ít phức tạp.
- Không cần tạo thêm khối JSON riêng cho những cấu trúc đơn giản.

**Hạn chế**

- Làm markup HTML dài và nhiều thuộc tính hơn.
- Có thể khó bảo trì khi thực thể lồng nhau hoặc component được chia nhỏ.
- Thay đổi cấu trúc giao diện có thể vô tình làm mất hoặc gắn sai property.
- Dễ tạo phạm vi `itemscope` lồng nhau không đúng nếu template phức tạp.
- Có thể khó quản lý một đồ thị nhiều thực thể dùng chung trên nhiều trang.

## 4. RDFa là gì?

RDFa (Resource Description Framework in Attributes) là cách nhúng dữ liệu RDF vào HTML thông qua các thuộc tính. RDFa dùng các thuộc tính để mô tả vocabulary, loại thực thể, property, resource và quan hệ giữa các node.

### 4.1. Các thuộc tính thường gặp

- `vocab`: khai báo vocabulary mặc định, ví dụ `https://schema.org/`.
- `typeof`: chỉ định loại thực thể.
- `property`: gắn một giá trị hoặc quan hệ cho property.
- `resource`: chỉ định URI của resource được mô tả hoặc liên kết.
- `about`: xác định subject/resource mà các thuộc tính đang mô tả.
- `prefix`: khai báo các prefix vocabulary khi cần.
- `content`: cung cấp giá trị máy đọc trong một số trường hợp.

### 4.2. Ví dụ RDFa cơ bản

```html
<article vocab="https://schema.org/" typeof="Article">
  <h1 property="headline">Cách chọn máy lọc nước cho gia đình</h1>
  <p>
    Tác giả:
    <span property="author" typeof="Person">
      <span property="name">Nguyễn An</span>
    </span>
  </p>
  <meta property="datePublished" content="2026-10-12">
</article>
```

Ở đây:

- `vocab` khai báo vocabulary Schema.org mặc định.
- `typeof="Article"` xác định node hiện tại là một Article.
- `property="headline"` gắn tiêu đề với Article.
- `property="author" typeof="Person"` mô tả author là một thực thể Person lồng nhau.
- `property="name"` cung cấp tên tác giả.

### 4.3. Dùng resource để liên kết đến một thực thể

RDFa có thể liên kết một property đến resource đã định danh:

```html
<div vocab="https://schema.org/" typeof="Article">
  <h1 property="headline">Cách chọn máy lọc nước cho gia đình</h1>
  <span
    property="publisher"
    resource="https://www.example.com/#organization"
  ></span>
</div>
```

Đoạn này minh họa việc property `publisher` tham chiếu đến một resource. Để mô tả đầy đủ tổ chức, website cần cung cấp dữ liệu tương ứng ở vị trí phù hợp trong đồ thị hoặc trang.

### 4.4. Ưu điểm và hạn chế của RDFa

**Ưu điểm**

- Có khả năng biểu diễn quan hệ RDF và liên kết giữa các resource.
- Hỗ trợ vocabulary và prefix linh hoạt.
- Dữ liệu có thể gắn trực tiếp với nội dung HTML.
- Phù hợp với hệ thống đã sử dụng RDF hoặc có yêu cầu ngữ nghĩa liên kết rộng hơn.

**Hạn chế**

- Cú pháp và cách đọc có thể khó tiếp cận hơn với nhóm chỉ quen HTML cơ bản.
- Nhiều thuộc tính RDFa có thể làm template khó đọc.
- Cần hiểu rõ subject, predicate, object và resource để tránh mô tả quan hệ sai.
- Không phải nhóm phát triển website nào cũng có công cụ hoặc quy trình RDFa sẵn có.

## 5. So sánh trực tiếp JSON-LD, Microdata và RDFa

### 5.1. Cùng một nội dung, ba cách biểu diễn

Giả sử một trang bài viết có:

| Thuộc tính | Giá trị ví dụ |
|---|---|
| Loại | Article |
| Tiêu đề | Cách chọn máy lọc nước cho gia đình |
| Tác giả | Nguyễn An |
| Ngày xuất bản | 2026-10-12 |
| Ngày cập nhật | 2026-11-03 |
| Hình ảnh | `https://www.example.com/images/may-loc-nuoc.jpg` |

**JSON-LD:**

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Cách chọn máy lọc nước cho gia đình",
  "author": {
    "@type": "Person",
    "name": "Nguyễn An"
  },
  "datePublished": "2026-10-12",
  "dateModified": "2026-11-03",
  "image": "https://www.example.com/images/may-loc-nuoc.jpg"
}
</script>
```

**Microdata:**

```html
<article itemscope itemtype="https://schema.org/Article">
  <h1 itemprop="headline">Cách chọn máy lọc nước cho gia đình</h1>
  <span itemprop="author" itemscope itemtype="https://schema.org/Person">
    <span itemprop="name">Nguyễn An</span>
  </span>
  <meta itemprop="datePublished" content="2026-10-12">
  <meta itemprop="dateModified" content="2026-11-03">
  <img
    itemprop="image"
    src="https://www.example.com/images/may-loc-nuoc.jpg"
    alt="Máy lọc nước"
  >
</article>
```

**RDFa:**

```html
<article vocab="https://schema.org/" typeof="Article">
  <h1 property="headline">Cách chọn máy lọc nước cho gia đình</h1>
  <span property="author" typeof="Person">
    <span property="name">Nguyễn An</span>
  </span>
  <meta property="datePublished" content="2026-10-12">
  <meta property="dateModified" content="2026-11-03">
  <img
    property="image"
    src="https://www.example.com/images/may-loc-nuoc.jpg"
    alt="Máy lọc nước"
  >
</article>
```

Ba ví dụ mô tả cùng một nhóm thông tin. Cách triển khai thực tế có thể cần thêm thuộc tính hoặc node theo yêu cầu của loại dữ liệu và tính năng tìm kiếm mà website hướng đến.

### 5.2. Bảng so sánh tổng quát

| Tiêu chí | JSON-LD | Microdata | RDFa |
|---|---|---|---|
| Cách đặt dữ liệu | Khối JSON trong script | Thuộc tính trên HTML | Thuộc tính RDFa trên HTML |
| Gắn với nội dung hiển thị | Thông qua dữ liệu riêng, cần đồng bộ | Trực tiếp trên node HTML | Trực tiếp trên node HTML/resource |
| Độ tách biệt với giao diện | Cao | Thấp | Thấp đến vừa |
| Khả năng biểu diễn quan hệ | Tốt với object, `@id`, `@graph` | Qua item lồng nhau và itemid | Mạnh về quan hệ RDF/resource |
| Khả năng sinh từ CMS/API | Thuận tiện | Phụ thuộc template | Phụ thuộc template và cách tạo RDFa |
| Độ dễ đọc với người quen JSON | Cao | Trung bình | Thấp hơn nếu chưa quen RDFa |
| Rủi ro khi đổi HTML | Thường thấp hơn nếu dữ liệu độc lập | Có thể cao do property gắn vào node | Có thể cao do thuộc tính gắn vào node |
| Phù hợp với | Hầu hết website hiện đại cần dữ liệu có cấu trúc | Template HTML đơn giản, dữ liệu gắn sát nội dung | Hệ thống dùng RDF/vocabulary và quan hệ resource phức tạp |

### 5.3. Không có định dạng nào tự làm nội dung xếp hạng cao hơn

Google thường khuyến nghị dùng JSON-LD khi website có thể triển khai phù hợp vì dữ liệu dễ tách khỏi HTML và bảo trì. Google Search cũng có thể đọc Microdata và RDFa cho những loại dữ liệu/tính năng được hỗ trợ. Hãy kiểm tra tài liệu của từng tính năng để biết type, property và yêu cầu hiện hành; không giả định mọi vocabulary của Schema.org đều được dùng để tạo rich result.

Chỉ thay Microdata bằng JSON-LD hoặc RDFa không tự động cải thiện thứ hạng. Giá trị nằm ở việc mô tả chính xác nội dung, dùng đúng vocabulary và đáp ứng yêu cầu của tính năng tìm kiếm liên quan. Dữ liệu có cấu trúc giúp hệ thống hiểu nội dung và có thể làm trang đủ điều kiện cho một số dạng hiển thị nâng cao, nhưng không bảo đảm rich result sẽ xuất hiện.

## 6. Khi nào nên chọn JSON-LD?

JSON-LD thường là lựa chọn thuận tiện cho website mới hoặc hệ thống cần sinh dữ liệu có cấu trúc từ CMS, API hoặc backend.

### 6.1. Website dùng CMS hoặc framework component

Nếu dữ liệu bài viết, sản phẩm và tổ chức đã nằm trong database, hệ thống có thể tạo một object structured data rồi serialize thành JSON-LD. Điều này giảm việc gắn thuộc tính vào từng phần tử giao diện.

Ví dụ luồng dữ liệu:

```text
CMS / Database
      |
      v
  Article model
      |
      +------> HTML hiển thị
      |
      +------> JSON-LD
```

Hai đầu ra nên lấy từ cùng một model để tiêu đề, tác giả, ngày và hình ảnh không bị lệch.

### 6.2. Trang có nhiều thực thể liên quan

Với trang sản phẩm, có thể cần mô tả `Product`, `Brand`, `Offer`, `Organization` và `WebPage`. JSON-LD giúp tách node, liên kết bằng `@id` và tổ chức bằng `@graph`.

Không nên tạo một đồ thị lớn chỉ để đưa mọi thực thể của website vào mỗi trang. Chỉ mô tả những thực thể có liên quan rõ ràng đến nội dung trang.

### 6.3. Tách dữ liệu SEO khỏi component giao diện

Một component sản phẩm có thể thay đổi cách trình bày mà cấu trúc dữ liệu không cần thay đổi. Với JSON-LD, nhóm phát triển có thể quản lý schema trong lớp dữ liệu hoặc template riêng, giúp giảm phụ thuộc vào markup trình bày.

Tuy nhiên, nếu component bị ẩn hoặc dữ liệu sản phẩm thay đổi, JSON-LD vẫn phải được cập nhật tương ứng. Tách khỏi HTML không có nghĩa được phép khai báo dữ liệu không hiển thị hoặc không chính xác.

## 7. Khi nào nên chọn Microdata?

Microdata có thể phù hợp với website đã có template HTML ổn định và dữ liệu đơn giản.

### 7.1. Nội dung và dữ liệu nằm cùng một vùng HTML

Ví dụ, một trang sự kiện nhỏ có tên, thời gian, địa điểm và mô tả. Nếu template đơn giản, việc gắn `itemprop` vào các trường hiển thị có thể dễ hiểu với nhóm phát triển.

### 7.2. Hệ thống hiện tại đã dùng Microdata

Nếu website đã triển khai Microdata chính xác và có quy trình kiểm tra ổn định, không cần chuyển đổi chỉ vì một định dạng khác đang phổ biến hơn. Cần cân nhắc chi phí, nguy cơ lỗi và lợi ích thực tế.

### 7.3. Rủi ro khi giao diện thay đổi

Nếu nhóm thiết kế thường xuyên thay đổi cấu trúc HTML, property có thể bị đặt nhầm node, bị xóa hoặc phạm vi item bị thay đổi. Cần đưa kiểm tra structured data vào quy trình thay đổi template.

## 8. Khi nào nên chọn RDFa?

RDFa phù hợp khi hệ thống đã dùng RDF, cần mô tả quan hệ resource hoặc có quy trình quản trị vocabulary rõ ràng.

### 8.1. Dự án cần biểu diễn quan hệ resource

RDFa có thể hữu ích trong hệ thống xuất bản dữ liệu liên kết, cổng thông tin hoặc nền tảng cần kết nối nhiều resource theo mô hình RDF. Các thuộc tính như `about`, `resource`, `typeof` và `property` cho phép mô tả subject và quan hệ.

### 8.2. Hệ thống có đội ngũ hiểu RDF

RDFa đòi hỏi người bảo trì hiểu cách vocabulary, resource và property liên kết. Nếu đội ngũ chỉ cần khai báo schema phổ biến cho công cụ tìm kiếm và không có hạ tầng RDF, chi phí học và bảo trì có thể không cần thiết.

### 8.3. Không chọn RDFa chỉ vì cần markup phong phú

RDFa không tự động cung cấp rich result nhiều hơn JSON-LD hoặc Microdata. Hãy chọn vì nhu cầu mô hình hóa dữ liệu và khả năng duy trì, không phải vì tên định dạng hoặc giả định về lợi thế xếp hạng.

## 9. Cách chọn định dạng theo kiến trúc website

### 9.1. Ma trận quyết định

| Bối cảnh | Lựa chọn thường hợp lý | Lý do |
|---|---|---|
| Website mới, CMS hiện đại | JSON-LD | Dễ sinh từ model và tách khỏi markup |
| Website dùng SSR hoặc SSG | JSON-LD hoặc Microdata | Cả hai có thể được xuất ổn định trong HTML; chọn theo template và quy trình |
| Website CSR | JSON-LD có thể được render cùng nội dung; cần kiểm tra crawler đọc được | Phải đồng bộ dữ liệu sau render và nội dung hiển thị |
| Template HTML đơn giản, ít thay đổi | Microdata | Property gắn trực tiếp vào phần tử nội dung |
| Nền tảng RDF/linked data | RDFa hoặc JSON-LD | Phụ thuộc hệ sinh thái RDF và pipeline hiện có |
| Nhiều thực thể liên kết và định danh dùng chung | JSON-LD thường thuận tiện | Dễ tổ chức node và tham chiếu bằng `@id` |
| Website đang dùng Microdata/RDFa tốt | Giữ định dạng hiện tại nếu đáp ứng mục tiêu | Tránh chuyển đổi không có lợi ích rõ |

### 9.2. Câu hỏi trước khi quyết định

1. Dữ liệu nguồn nằm ở đâu: CMS, database, API hay HTML thủ công?
2. Ai chịu trách nhiệm cập nhật schema khi nội dung thay đổi?
3. Trang có một thực thể đơn giản hay nhiều thực thể liên kết?
4. Giao diện có thường xuyên thay đổi cấu trúc HTML không?
5. Dữ liệu có thể được render ổn định ở server hoặc trong HTML cuối cùng không?
6. Công cụ tìm kiếm mục tiêu có hỗ trợ loại structured data và cú pháp đó không?
7. Nhóm có công cụ validate và quy trình kiểm tra sau deploy không?
8. Có nguy cơ cùng một thông tin được khai báo hai lần nhưng khác giá trị không?

### 9.3. Ưu tiên tính nhất quán và khả năng bảo trì

Định dạng dễ bảo trì nhất là định dạng mà hệ thống có thể sinh chính xác từ nguồn dữ liệu đáng tin cậy, kiểm tra được và cập nhật đồng bộ với nội dung. Không nên chọn JSON-LD chỉ vì phổ biến nếu pipeline đang có Microdata rất ổn định; cũng không nên giữ một định dạng phức tạp nếu nhóm không còn hiểu hoặc kiểm soát được nó.

## 10. Nguyên tắc chất lượng khi triển khai structured data

### 10.1. Dữ liệu phải khớp với nội dung người dùng nhìn thấy

Structured data cần mô tả nội dung chính xác trên trang. Không khai báo:

- Tác giả không liên quan đến bài viết.
- Giá hoặc tình trạng hàng không còn đúng.
- Đánh giá không có thật hoặc không hiển thị cho người dùng.
- Ngày xuất bản/cập nhật không phản ánh nội dung.
- Sự kiện, sản phẩm hoặc dịch vụ không tồn tại.

Không dùng dữ liệu có cấu trúc để quảng cáo nội dung mà trang không cung cấp. Một số thuộc tính kỹ thuật có thể nằm trong metadata thay vì phần text trực tiếp, nhưng thông tin phải có căn cứ và tuân thủ hướng dẫn của vocabulary/công cụ tìm kiếm.

### 10.2. Chọn type cụ thể và đúng ngữ cảnh

Nếu nội dung là bài viết tin tức, có thể cân nhắc type phù hợp như `NewsArticle` khi thực sự là tin tức. Nếu là bài blog, `BlogPosting` có thể phù hợp. Không dùng một type chỉ vì nghĩ rằng nó có rich result hấp dẫn hơn.

Khi không chắc type chuyên biệt có phù hợp, chọn type tổng quát đúng bản chất tốt hơn việc khai báo sai một type chi tiết.

### 10.3. Chỉ khai báo property có dữ liệu

Không điền giá trị giả, placeholder hoặc chuỗi rỗng cho những trường không có. Một property tùy chọn không cần xuất hiện nếu website không có dữ liệu chính xác.

### 10.4. Dùng URL tuyệt đối và định danh ổn định khi cần

URL trong `image`, `url`, `sameAs` hoặc `@id` nên được chuẩn hóa, truy cập được và trỏ đúng tài nguyên. Tránh tạo nhiều cách viết cho cùng một định danh.

### 10.5. Không nhồi từ khóa

Structured data là mô tả thực thể, không phải nơi lặp từ khóa SEO. Giá trị phải tự nhiên, đúng ngữ cảnh và phản ánh thông tin thực.

### 10.6. Không khai báo dữ liệu ẩn hoặc gây hiểu nhầm

Không đánh dấu nội dung không liên quan hoặc cố tình cung cấp thông tin khác với nội dung người dùng thấy. Nếu một phần nội dung nằm trong accordion hoặc tab, hãy bảo đảm nó thực sự có sẵn và có thể truy cập theo cách hợp lệ; không tạo dữ liệu giả chỉ dành cho crawler.

## 11. Có nên dùng nhiều định dạng trên cùng một trang?

Về mặt kỹ thuật, một trang có thể chứa nhiều loại markup, nhưng dùng JSON-LD, Microdata và RDFa cùng lúc để mô tả cùng một thực thể thường làm tăng nguy cơ trùng lặp và mâu thuẫn.

### 11.1. Rủi ro khi khai báo trùng

- JSON-LD ghi ngày cập nhật là 03/11 nhưng Microdata ghi 02/11.
- Một định dạng khai báo tác giả là Person, định dạng khác lại gắn author vào Organization không đúng.
- Một khối Product ghi giá khác với nội dung hiển thị.
- Các node cùng thực thể không có định danh hoặc quan hệ nhất quán.
- Công cụ kiểm tra báo nhiều item gần giống nhau và khó xác định nguồn dữ liệu chính.

### 11.2. Khi nào nhiều định dạng có thể tồn tại?

Một website có thể có một số markup khác nhau do plugin, template cũ hoặc hệ thống nhúng. Cũng có trường hợp các định dạng mô tả những thực thể khác nhau. Nếu giữ nhiều định dạng, cần bảo đảm:

- Mỗi định dạng mô tả đúng thực thể và cùng một sự thật.
- Không tạo các node trùng lặp không cần thiết.
- Quan hệ và định danh nhất quán.
- Không có thuộc tính mâu thuẫn.
- Có thể xác định và kiểm soát nguồn sinh từng khối.

Nếu đang chuyển đổi định dạng, nên có kế hoạch loại bỏ markup cũ sau khi xác nhận markup mới hoạt động, thay vì để hai hệ thống sinh dữ liệu độc lập vô thời hạn.

## 12. Kiểm tra và xác thực dữ liệu có cấu trúc

Một đoạn markup có thể hợp lệ về cú pháp nhưng vẫn sai ngữ nghĩa hoặc không đủ điều kiện cho tính năng tìm kiếm. Cần phân biệt các lớp kiểm tra.

### 12.1. Kiểm tra cú pháp

- JSON-LD: JSON phải parse được, dấu ngoặc, dấu phẩy và kiểu dữ liệu đúng.
- Microdata: `itemscope`, `itemtype`, `itemprop` và phạm vi item phải hợp lệ.
- RDFa: vocabulary, `typeof`, `property`, `resource` và quan hệ phải được khai báo đúng.

### 12.2. Kiểm tra vocabulary và ngữ nghĩa

Xác nhận:

- Type có tồn tại trong Schema.org và đúng bản chất thực thể không?
- Property có hợp lệ cho type đó hoặc có quan hệ ngữ nghĩa phù hợp không?
- Giá trị có đúng kiểu dữ liệu không?
- Node lồng nhau có đúng vai trò không?
- URL và định danh có nhất quán không?

Schema.org Validator hữu ích để kiểm tra vocabulary và cấu trúc dữ liệu theo Schema.org. Công cụ này không đồng nghĩa với việc trang chắc chắn đủ điều kiện cho một rich result cụ thể của Google.

### 12.3. Kiểm tra điều kiện rich result

Google Rich Results Test kiểm tra những loại dữ liệu mà Google hỗ trợ cho rich result và phát hiện lỗi/cảnh báo liên quan. Không phải mọi type/property của Schema.org đều tạo rich result.

Kết quả hợp lệ chỉ cho biết markup đáp ứng những kiểm tra mà công cụ thực hiện. Việc hiển thị cuối cùng còn phụ thuộc chính sách, chất lượng trang, loại tính năng, thiết bị, truy vấn và quyết định của hệ thống tìm kiếm.

### 12.4. Kiểm tra URL thực tế và HTML đã render

Với website dùng JavaScript:

1. Kiểm tra HTML ban đầu từ server.
2. Kiểm tra DOM sau khi JavaScript render.
3. Xác nhận JSON-LD hoặc markup xuất hiện đúng trong phiên bản crawler có thể truy cập.
4. Kiểm tra nội dung structured data khớp nội dung hiển thị.
5. Dùng công cụ kiểm tra URL trực tiếp hoặc live test khi phù hợp.

Không chỉ kiểm tra một file template hoặc một đoạn code mẫu; cần kiểm tra URL production thực tế sau khi render.

### 12.5. Theo dõi Search Console sau triển khai

Nếu loại dữ liệu được Google hỗ trợ và website đủ điều kiện, Search Console có thể hiển thị báo cáo enhancement tương ứng. Theo dõi:

- Lỗi bắt buộc và cảnh báo tùy chọn.
- Số URL hợp lệ và URL có vấn đề.
- Thời điểm phát sinh lỗi sau deploy.
- Mẫu URL hoặc template bị ảnh hưởng.
- Kết quả xác thực sau khi sửa.

Không phải mọi structured data đều có báo cáo enhancement riêng. Nếu không có báo cáo, vẫn có thể kiểm tra bằng validator, Rich Results Test và crawl audit phù hợp.

## 13. Quy trình chọn và triển khai định dạng

1. **Xác định thực thể:** bài viết, sản phẩm, tổ chức, breadcrumb hay loại nội dung khác.
2. **Xác định mục tiêu:** mô tả ngữ nghĩa, hỗ trợ hiểu nội dung hoặc đáp ứng một tính năng rich result được hỗ trợ.
3. **Kiểm kê nguồn dữ liệu:** CMS, API, database và trường hiển thị.
4. **Chọn vocabulary:** xác định type và property phù hợp trong Schema.org.
5. **Chọn syntax:** JSON-LD, Microdata hoặc RDFa theo kiến trúc và năng lực bảo trì.
6. **Tạo markup:** sinh từ nguồn dữ liệu chính, không nhập lặp thủ công nếu có thể.
7. **Đồng bộ nội dung:** bảo đảm giá trị markup khớp trang hiển thị.
8. **Validate:** kiểm tra cú pháp, vocabulary và điều kiện rich result.
9. **Kiểm tra URL production:** xem HTML gốc, DOM sau render và response thực tế.
10. **Triển khai theo template:** thử trên nhóm URL đại diện trước khi áp dụng rộng.
11. **Theo dõi:** xem Search Console, lỗi sau deploy và thay đổi dữ liệu nguồn.
12. **Bảo trì:** cập nhật khi schema, chính sách rich result hoặc nội dung website thay đổi.

```mermaid
flowchart TD
    A[Xác định nội dung và thực thể] --> B[Chọn type/property trong Schema.org]
    B --> C{Kiến trúc và quy trình hiện tại?}
    C --> D[JSON-LD: dữ liệu tách khỏi HTML]
    C --> E[Microdata: thuộc tính gắn vào HTML]
    C --> F[RDFa: mô tả resource và quan hệ RDF]
    D --> G[Sinh từ nguồn dữ liệu chính]
    E --> G
    F --> G
    G --> H[Đối chiếu với nội dung hiển thị]
    H --> I[Validate cú pháp và vocabulary]
    I --> J[Kiểm tra Rich Results Test nếu có tính năng phù hợp]
    J --> K[Kiểm tra URL production và theo dõi Search Console]
```

## 14. Ví dụ thực hành: chọn định dạng cho website thương mại điện tử

Một website bán máy lọc nước có các loại trang:

- Trang sản phẩm với tên, ảnh, thương hiệu, mã sản phẩm, giá và tình trạng hàng.
- Trang hướng dẫn với tiêu đề, tác giả, ngày xuất bản và ngày cập nhật.
- Trang doanh nghiệp với tên tổ chức, website và thông tin liên hệ.
- Breadcrumb giúp người dùng và công cụ tìm kiếm hiểu vị trí trang.

### 14.1. Đánh giá kiến trúc

Giả sử website dùng CMS và backend API làm nguồn dữ liệu. Các template được render phía server và một số thành phần được hydration bằng JavaScript. Nhóm kỹ thuật có thể sinh object dữ liệu từ model sản phẩm/bài viết trước khi render HTML.

Trong bối cảnh này, JSON-LD thường thuận tiện vì:

- Dữ liệu có thể sinh từ model mà không gắn nhiều thuộc tính vào component.
- Các thực thể Product, Offer, Brand và Organization có thể được liên kết bằng `@id`.
- Nhóm SEO có thể kiểm tra output JSON riêng.
- Giao diện có thể thay đổi mà cấu trúc dữ liệu ít phụ thuộc hơn.

Đây là lựa chọn dựa trên kiến trúc giả định, không phải kết luận JSON-LD luôn tốt hơn hai định dạng còn lại.

### 14.2. Khi Microdata vẫn hợp lý

Nếu một template bài viết HTML đơn giản đã dùng Microdata chính xác, nội dung và markup gắn sát nhau, nhóm có thể giữ nguyên. Không cần chuyển đổi chỉ để đồng nhất với trang khác nếu chi phí chuyển đổi lớn và không tạo lợi ích vận hành.

### 14.3. Khi RDFa có lý do riêng

Nếu doanh nghiệp có một cổng dữ liệu liên kết dùng RDF để mô tả sản phẩm, nhà cung cấp, địa điểm và quan hệ giữa các resource, RDFa có thể phù hợp với hệ thống hiện hữu. Tuy nhiên, nếu mục tiêu chỉ là markup SEO phổ biến và nhóm không có quy trình RDF, JSON-LD có thể dễ duy trì hơn.

### 14.4. Quyết định và cách triển khai

Nhóm chọn JSON-LD làm định dạng mặc định cho các template mới vì nguồn dữ liệu đã có sẵn ở backend. Các template cũ dùng Microdata chỉ được chuyển đổi khi có kế hoạch cập nhật hoặc có lỗi cần sửa. Không triển khai thêm RDFa nếu không có nhu cầu linked data cụ thể.

Quy trình:

1. Tạo schema model từ dữ liệu CMS/backend.
2. Sinh JSON-LD cho từng loại trang.
3. Dùng `@id` ổn định cho Organization và các thực thể dùng chung.
4. Kiểm tra Product/Article/Breadcrumb theo đúng nội dung trang.
5. Validate output trên URL staging.
6. Kiểm tra URL production sau deploy.
7. Theo dõi Search Console và sửa lỗi khi dữ liệu nguồn thay đổi.

### 14.5. Tiêu chí đạt

- Type và property mô tả đúng thực thể.
- Giá trị lấy từ nguồn dữ liệu chính xác.
- Markup khớp nội dung hiển thị.
- Không có nhiều khối mô tả cùng thực thể với giá trị mâu thuẫn.
- JSON-LD parse được hoặc Microdata/RDFa được trích xuất đúng.
- Các URL và `@id` ổn định.
- Trang production được kiểm tra sau render.
- Nhóm có owner và quy trình cập nhật markup.

## 15. Những lỗi thường gặp

- **Nhầm Schema.org với JSON-LD:** Schema.org là vocabulary, JSON-LD là syntax.
- **Chọn type chỉ vì muốn có rich result:** type phải phản ánh đúng nội dung thực tế.
- **Dữ liệu không khớp trang:** giá, tác giả, ngày hoặc đánh giá khác nội dung người dùng thấy.
- **JSON-LD sai cú pháp:** dấu phẩy, ngoặc hoặc kiểu dữ liệu không hợp lệ.
- **Microdata sai phạm vi:** `itemprop` gắn nhầm item hoặc `itemscope` lồng không đúng.
- **RDFa sai quan hệ:** nhầm `typeof`, `property`, `resource` hoặc vocabulary.
- **Khai báo quá nhiều property:** điền dữ liệu giả hoặc placeholder cho trường không có.
- **Tạo nhiều node trùng:** cùng một tổ chức hoặc sản phẩm bị mô tả như các thực thể không liên quan.
- **Định danh không nhất quán:** `@id` thay đổi giữa các trang dù cùng thực thể.
- **Dùng nhiều định dạng mâu thuẫn:** JSON-LD và Microdata đưa ra giá trị khác nhau.
- **Chỉ kiểm tra source code:** bỏ qua markup sau khi JavaScript render.
- **Cho rằng markup hợp lệ bảo đảm rich result:** eligibility không đồng nghĩa hiển thị.
- **Coi structured data là yếu tố tăng hạng trực tiếp:** dữ liệu có cấu trúc không bảo đảm thứ hạng cao hơn.
- **Không cập nhật khi dữ liệu đổi:** giá, tình trạng hàng, ngày hoặc tác giả bị cũ.
- **Không theo dõi sau deploy:** template mới có thể làm mất hoặc sai markup trên hàng loạt URL.

## 16. Checklist chọn và kiểm tra JSON-LD, Microdata hoặc RDFa

### Chọn định dạng

- [ ] Đã xác định loại thực thể và mục tiêu sử dụng structured data.
- [ ] Đã phân biệt vocabulary Schema.org với syntax biểu diễn.
- [ ] Đã đánh giá CMS, backend, SSR/CSR và quy trình bảo trì.
- [ ] Đã chọn định dạng phù hợp với năng lực đội ngũ và kiến trúc.
- [ ] Đã cân nhắc mức độ lồng nhau và quan hệ giữa các thực thể.

### Chất lượng dữ liệu

- [ ] Type và property phù hợp với nội dung thực tế.
- [ ] Dữ liệu lấy từ nguồn chính xác và được cập nhật.
- [ ] Structured data khớp nội dung người dùng nhìn thấy.
- [ ] Không có giá trị giả, placeholder hoặc thông tin gây hiểu nhầm.
- [ ] URL, image và `@id` hợp lệ, ổn định.
- [ ] Không có node trùng hoặc thuộc tính mâu thuẫn giữa các định dạng.

### Kiểm tra và bảo trì

- [ ] JSON-LD parse được hoặc Microdata/RDFa được trích xuất đúng.
- [ ] Đã kiểm tra vocabulary bằng công cụ phù hợp.
- [ ] Đã kiểm tra Rich Results Test nếu nhắm đến tính năng được hỗ trợ.
- [ ] Đã kiểm tra HTML gốc và DOM sau render.
- [ ] Đã kiểm tra URL production sau triển khai.
- [ ] Đã theo dõi Search Console khi có báo cáo enhancement tương ứng.
- [ ] Có quy trình cập nhật và owner khi template hoặc dữ liệu thay đổi.

## Kết luận

JSON-LD, Microdata và RDFa đều có thể biểu diễn dữ liệu theo vocabulary Schema.org, nhưng khác nhau ở cách tổ chức và gắn dữ liệu vào trang. JSON-LD tách dữ liệu khỏi HTML và thường thuận tiện cho CMS, API cùng các đồ thị nhiều thực thể. Microdata gắn property trực tiếp vào phần tử HTML, phù hợp với template đơn giản và ổn định. RDFa hỗ trợ mô tả resource và quan hệ RDF, hữu ích khi hệ thống có nhu cầu linked data rõ ràng. Hãy chọn theo kiến trúc, nguồn dữ liệu và khả năng bảo trì; bảo đảm markup chính xác, khớp nội dung hiển thị và được kiểm tra trên URL thực tế. Không định dạng nào tự bảo đảm rich result hoặc thứ hạng, vì vậy cần xem structured data là một phần của nền tảng kỹ thuật và ngữ nghĩa của website.
