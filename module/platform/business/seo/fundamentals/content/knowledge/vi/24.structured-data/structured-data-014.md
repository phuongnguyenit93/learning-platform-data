# Kiểm tra cú pháp, thuộc tính và chính sách dữ liệu có cấu trúc của từng tính năng

Dữ liệu có cấu trúc chỉ hữu ích khi được viết đúng cú pháp, dùng đúng loại thực thể và thuộc tính, mô tả chính xác nội dung trên trang, đồng thời đáp ứng yêu cầu của tính năng tìm kiếm mà website muốn hỗ trợ. Một đoạn JSON-LD có thể parse thành công nhưng vẫn sai `@type`, dùng property không phù hợp, thiếu trường bắt buộc hoặc vi phạm chính sách nội dung. Ngược lại, một trang có vocabulary hợp lệ theo Schema.org cũng chưa chắc đủ điều kiện cho rich result của Google.

Vì vậy, cần kiểm tra theo nhiều lớp: cú pháp của JSON-LD/Microdata/RDFa; ngữ nghĩa của type, property và giá trị; yêu cầu riêng của từng search feature; chính sách chung và chính sách theo tính năng; cuối cùng là trạng thái trên URL thực tế sau khi render và triển khai. Không nên dừng ở việc công cụ báo “valid” mà không xác định công cụ đó đã kiểm tra điều gì.

Bài học này hướng dẫn cách xây dựng quy trình kiểm tra có hệ thống, đọc yêu cầu bắt buộc và khuyến nghị, xác minh các nhóm Article, Product, Breadcrumb, Event, Recipe, JobPosting, Video và Organization/LocalBusiness, phát hiện lỗi thường gặp và theo dõi sau khi phát hành.

## 1. Bốn lớp kiểm tra dữ liệu có cấu trúc

Trước khi đánh giá một đoạn markup, hãy xác định nó đã vượt qua lớp kiểm tra nào. Bốn lớp dưới đây trả lời những câu hỏi khác nhau.

| Lớp | Câu hỏi cần trả lời | Ví dụ lỗi |
|---|---|---|
| 1. Cú pháp | Markup có parse được và đúng quy tắc của định dạng không? | JSON thiếu dấu ngoặc, Microdata sai phạm vi item, RDFa khai báo thuộc tính không đúng |
| 2. Vocabulary/ngữ nghĩa | Type, property, kiểu dữ liệu và quan hệ có hợp lệ, đúng ý nghĩa không? | Dùng `Product` cho trang danh mục, `datePublished` chứa chuỗi không phải ngày |
| 3. Yêu cầu tính năng | Có đủ thuộc tính bắt buộc và điều kiện riêng của search feature không? | Thiếu trường cần thiết cho một loại rich result, giá trị không đúng định dạng |
| 4. Chính sách và trang thực tế | Dữ liệu có chính xác, hiển thị phù hợp, không gây hiểu nhầm và trang có thể truy cập không? | Đánh dấu đánh giá giả, khai báo giá khác trang, markup cho nội dung không tồn tại |

### 1.1. Cú pháp hợp lệ không đồng nghĩa ngữ nghĩa đúng

Đoạn JSON sau có thể parse được:

```json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Máy lọc nước tốt nhất",
  "datePublished": "hôm qua"
}
```

Nhưng `datePublished` cần một giá trị ngày phù hợp với kiểu dữ liệu được mong đợi. Chuỗi “hôm qua” không phải cách biểu diễn ngày máy đọc ổn định. Một JSON parser không kiểm tra được ý nghĩa của property hoặc tính đúng đắn của nội dung.

### 1.2. Vocabulary hợp lệ không đồng nghĩa đủ điều kiện rich result

Schema.org có nhiều type và property hơn những loại hiển thị nâng cao mà Google hỗ trợ. Một `Thing` hoặc `Product` có thể được mô tả hợp lệ theo vocabulary nhưng không nhất thiết đủ điều kiện cho một tính năng cụ thể. Muốn xác định eligibility, phải kiểm tra tài liệu của chính tính năng đó.

### 1.3. Đủ trường bắt buộc không đồng nghĩa được hiển thị

Một trang có thể vượt qua Rich Results Test nhưng Google vẫn không hiển thị rich result. Việc hiển thị còn phụ thuộc điều kiện của tính năng, chính sách, chất lượng và nội dung trang, khả năng crawl/index, truy vấn, thiết bị và quyết định của hệ thống tìm kiếm.

## 2. Phân biệt required, recommended và optional

Tài liệu của từng tính năng thường chia thuộc tính thành các nhóm. Cần hiểu đúng ý nghĩa để ưu tiên triển khai.

### 2.1. Required properties

Required là những thuộc tính bắt buộc theo yêu cầu của tính năng cụ thể. Nếu thiếu hoặc sai, item có thể không đủ điều kiện cho rich result tương ứng.

Ví dụ, một tính năng có thể yêu cầu `name`, `image` hoặc `offers`; một tính năng khác lại yêu cầu `startDate` và `location`. Không có một danh sách required dùng chung cho mọi type.

### 2.2. Recommended properties

Recommended là các thuộc tính được khuyến nghị để mô tả nội dung đầy đủ hơn hoặc giúp tính năng có thêm thông tin. Thiếu trường recommended thường không giống lỗi thiếu trường required, nhưng việc cung cấp dữ liệu chính xác có thể làm kết quả hữu ích hơn.

Không nên bỏ qua tất cả recommended properties chỉ vì công cụ vẫn báo hợp lệ. Hãy xem trường nào thực sự có dữ liệu và có giá trị cho người dùng.

### 2.3. Optional properties

Optional là thuộc tính có thể dùng khi phù hợp. Không cần tạo giá trị giả để lấp đầy schema. Nếu trang không có thông tin đáng tin cậy cho một property, hãy bỏ qua property đó thay vì điền placeholder hoặc suy đoán.

### 2.4. Required thay đổi theo tính năng và thời điểm

Một type Schema.org có thể được dùng trong nhiều tính năng tìm kiếm với bộ yêu cầu khác nhau. Google cũng có thể thay đổi cách hỗ trợ, điều kiện hiển thị hoặc yêu cầu theo thời gian. Vì vậy:

- Luôn mở tài liệu chính thức của đúng search feature.
- Kiểm tra mục Required và Recommended của tính năng đó.
- Xác minh loại trang và nội dung có thuộc phạm vi tính năng không.
- Ghi lại ngày kiểm tra tài liệu trong quy trình triển khai.
- Không sao chép danh sách property từ một bài hướng dẫn cũ mà không đối chiếu tài liệu hiện hành.

## 3. Kiểm tra cú pháp theo từng định dạng

### 3.1. JSON-LD

JSON-LD thường được đặt trong phần tử:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Hướng dẫn chọn máy lọc nước"
}
</script>
```

Kiểm tra các điểm sau:

- Khối JSON có dấu `{}` và `[]` cân bằng.
- Tên key và chuỗi dùng dấu nháy kép theo cú pháp JSON.
- Không có dấu phẩy thừa sau phần tử cuối.
- Giá trị đúng kiểu: string, number, boolean, object hoặc array.
- `@context` đúng và được viết nhất quán.
- `@type` dùng tên type hợp lệ.
- Object lồng nhau có cấu trúc hợp lệ.
- Không có comment JavaScript bên trong JSON.
- Không có hai key trùng tên trong cùng object gây kết quả phân tích không nhất quán.

Ví dụ lỗi cú pháp:

```json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Hướng dẫn chọn máy lọc nước",
}
```

Dấu phẩy sau `headline` không hợp lệ trong JSON chuẩn. Một số môi trường JavaScript có thể chấp nhận trailing comma trong object literal, nhưng JSON-LD phải là JSON hợp lệ.

### 3.2. Microdata

Kiểm tra:

- `itemscope` xác định đúng phạm vi thực thể.
- `itemtype` trỏ đến type phù hợp.
- `itemprop` nằm trong đúng item scope.
- Thực thể lồng nhau được đặt trong property thích hợp.
- Giá trị được trích xuất từ đúng thuộc tính HTML như `content`, `href`, `src` hoặc `datetime` khi cần.
- Không vô tình gắn property của item cha vào item con hoặc ngược lại.

Ví dụ:

```html
<article itemscope itemtype="https://schema.org/Article">
  <h1 itemprop="headline">Hướng dẫn chọn máy lọc nước</h1>
  <div itemprop="author" itemscope itemtype="https://schema.org/Person">
    <span itemprop="name">Nguyễn An</span>
  </div>
</article>
```

Nếu `author` bị đặt ngoài phạm vi Article, parser có thể không liên kết tác giả với bài viết như dự định. Cần kiểm tra item được trích xuất, không chỉ nhìn thấy các thuộc tính trong HTML.

### 3.3. RDFa

Kiểm tra:

- Vocabulary hoặc prefix được khai báo chính xác.
- `typeof` mô tả đúng loại node.
- `property` được gắn với subject phù hợp.
- `resource` hoặc `about` trỏ đến đúng URI.
- Các quan hệ resource có thể được giải thích nhất quán.
- Không nhầm giá trị text hiển thị với URI resource.

Ví dụ:

```html
<article vocab="https://schema.org/" typeof="Article">
  <h1 property="headline">Hướng dẫn chọn máy lọc nước</h1>
  <span property="author" typeof="Person">
    <span property="name">Nguyễn An</span>
  </span>
</article>
```

### 3.4. Kiểm tra markup sau khi render

Với website dùng JavaScript, dữ liệu có cấu trúc có thể được thêm hoặc thay đổi sau khi trang tải. Hãy kiểm tra:

1. HTML ban đầu từ server.
2. DOM sau khi JavaScript thực thi.
3. Nội dung mà công cụ kiểm tra URL có thể render.
4. Dữ liệu trong markup có khớp với nội dung cuối cùng không.
5. Không có nhiều khối schema bị thêm lặp sau hydration hoặc client navigation.

Không nên giả định code trong template chắc chắn tạo ra HTML đúng trên mọi URL. Dữ liệu rỗng, trạng thái sản phẩm và nhánh render có thể khiến markup thực tế khác nhau.

## 4. Kiểm tra vocabulary, type, property và giá trị

Sau khi xác nhận cú pháp, cần kiểm tra ngữ nghĩa theo Schema.org và tài liệu tính năng.

### 4.1. Type phải đúng bản chất nội dung

Ví dụ:

- Một bài viết nên được mô tả bằng type bài viết phù hợp, không phải `Product` chỉ vì bài viết nói về sản phẩm.
- Một trang sản phẩm cụ thể có thể dùng `Product`; trang danh mục chứa nhiều sản phẩm không tự động là một Product.
- Một sự kiện phải là một sự kiện có thời gian/địa điểm hoặc cách tham dự phù hợp, không phải trang quảng cáo chung.
- Một vị trí tuyển dụng phải đại diện cho công việc thực sự đang tuyển.

Chọn type tổng quát đúng bản chất tốt hơn type cụ thể nhưng sai.

### 4.2. Property phải có ý nghĩa phù hợp

Không phải property nào cũng có thể gắn tùy ý vào mọi type. Hãy kiểm tra domain, range và mô tả property trong Schema.org cũng như yêu cầu feature-specific.

Ví dụ:

- `headline` mô tả tiêu đề bài viết.
- `datePublished` mô tả ngày xuất bản.
- `price` là giá của một Offer, không phải chuỗi quảng cáo tùy ý.
- `availability` mô tả trạng thái cung cấp theo giá trị phù hợp.
- `startDate` mô tả thời điểm bắt đầu sự kiện.
- `jobLocation` mô tả địa điểm làm việc của tin tuyển dụng.

### 4.3. Kiểu dữ liệu và định dạng

Các lỗi phổ biến:

| Property | Kiểu/định dạng cần chú ý | Lỗi thường gặp |
|---|---|---|
| `datePublished`, `dateModified` | Ngày hoặc ngày giờ theo định dạng máy đọc phù hợp, thường ISO 8601 | Dùng “hôm qua”, ngày không hợp lệ hoặc múi giờ mơ hồ |
| `price` | Giá trị số hoặc dạng được tài liệu chấp nhận | Thêm ký hiệu tiền tệ vào trường chỉ nên chứa giá trị số |
| `priceCurrency` | Mã tiền tệ ISO 4217 | Ghi “đồng” thay vì mã `VND` |
| `availability` | URI enum phù hợp, ví dụ `https://schema.org/InStock` | Dùng chuỗi tự tạo như “Còn hàng ngay” |
| `position` | Số thứ tự | Ghi “thứ nhất” thay vì số |
| `image` / `thumbnailUrl` | URL tài nguyên ảnh truy cập được | URL tương đối sai, ảnh lỗi hoặc ảnh không liên quan |
| `startDate`, `endDate` | Ngày/giờ chính xác | Đảo ngày, bỏ thời gian hoặc khai báo sự kiện đã hủy như còn diễn ra |

Kiểm tra đúng kiểu theo property và feature docs. Không tự chuyển mọi giá trị thành string nếu vocabulary yêu cầu kiểu khác.

### 4.4. URL, hình ảnh và định danh

- Ưu tiên URL tuyệt đối, ổn định và có thể truy cập.
- Ảnh phải đại diện đúng nội dung, đủ chất lượng và không bị chặn crawler.
- `@id` nên ổn định cho cùng một thực thể.
- Không tạo ID ngẫu nhiên mỗi lần render.
- URL trong markup cần thống nhất với URL canonical và URL thực tế của trang khi có liên quan.
- Tránh link đến ảnh thumbnail quá nhỏ nếu tính năng yêu cầu hình ảnh có kích thước/chất lượng cụ thể.

### 4.5. Thuộc tính trùng và mâu thuẫn

Nếu cùng một trang có nhiều khối markup mô tả cùng thực thể, hãy kiểm tra chúng có cùng giá trị hay không. Ví dụ giá trong Product khác giá trong Offer, ngày cập nhật trong JSON-LD khác ngày trên trang, hoặc tên tổ chức không nhất quán.

Không phải mọi lần lặp property đều sai; một số property có thể nhận nhiều giá trị. Nhưng mỗi giá trị cần có ý nghĩa và quan hệ đúng, không tạo dữ liệu trùng gây hiểu nhầm.

## 5. Đọc chính sách chung của Google về structured data

Ngoài cú pháp và thuộc tính, trang cần tuân thủ các nguyên tắc chung của công cụ tìm kiếm.

### 5.1. Nội dung phải chính xác và đại diện cho trang

Markup phải mô tả nội dung chính mà người dùng có thể truy cập trên trang. Không khai báo thực thể, giá, đánh giá, thời gian, tác giả hoặc dịch vụ không tồn tại.

Ví dụ không phù hợp:

- Gắn Product với giá thấp hơn giá thực tế chỉ để thu hút click.
- Đánh dấu một bài viết là Recipe dù trang không có công thức.
- Khai báo Event đã hủy như một sự kiện sắp diễn ra.
- Đánh dấu tất cả sản phẩm bằng trạng thái InStock dù nhiều sản phẩm đã hết hàng.
- Tạo rating tổng hợp không đến từ đánh giá thực tế.

### 5.2. Không đánh dấu nội dung không liên quan hoặc gây hiểu nhầm

Không dùng structured data để mô tả nội dung không phải trọng tâm của trang hoặc cố tình làm sai lệch ý nghĩa. Type và property cần phù hợp với nội dung thực tế.

### 5.3. Nội dung được đánh dấu phải có thể truy cập với người dùng

Không tạo markup cho nội dung hoàn toàn không có trên trang hoặc bị giấu nhằm thao túng kết quả. Một số giao diện có nội dung trong tab, accordion hoặc thành phần mở rộng; cần bảo đảm nội dung thực sự có sẵn và người dùng có cách truy cập rõ ràng. Hãy theo đúng hướng dẫn hiển thị của từng tính năng.

### 5.4. Trang phải có thể truy cập và đủ điều kiện crawl/index

Kiểm tra:

- URL trả response phù hợp và không bị lỗi máy chủ.
- Googlebot có thể truy cập trang và tài nguyên cần thiết.
- Trang không bị chặn ngoài ý muốn bởi robots.txt.
- Không có `noindex` khi mục tiêu là để trang xuất hiện trong tìm kiếm.
- Nội dung chính và markup không yêu cầu tương tác không thể thực hiện để crawler mới thấy.
- URL canonical trỏ đúng trang đại diện.

Markup hợp lệ trên một URL không thể index hoặc không đủ điều kiện hiển thị sẽ không tạo ra kết quả mong muốn.

### 5.5. Không bảo đảm rich result hoặc thứ hạng

Structured data có thể giúp công cụ tìm kiếm hiểu nội dung và làm trang đủ điều kiện cho một số dạng hiển thị. Nó không bảo đảm rich result sẽ xuất hiện, không bảo đảm trang được index và không phải cam kết tăng thứ hạng.

## 6. Chính sách và thuộc tính theo từng tính năng

Mỗi loại rich result có tài liệu riêng. Bảng sau là bản đồ kiểm tra ở mức khái quát, không phải danh sách required hoàn chỉnh. Trước khi triển khai, phải đối chiếu tài liệu hiện hành của tính năng và loại trang cụ thể.

| Tính năng/loại nội dung | Type thường gặp | Thuộc tính cần rà soát | Chính sách/ngữ cảnh đặc thù |
|---|---|---|---|
| Article | `Article`, `NewsArticle`, `BlogPosting` | `headline`, `image`, `datePublished`, `dateModified`, `author`, `publisher` | Nội dung phải là bài viết thực; ngày và tác giả chính xác; ảnh đại diện phù hợp |
| Product | `Product`, `Offer`, có thể có `AggregateRating`/`Review` | `name`, `image`, `offers`, `price`, `priceCurrency`, `availability`, `sku`, `brand`, rating khi có thật | Phân biệt product snippet và merchant listing; giá, tình trạng và đánh giá phải khớp sản phẩm thực |
| Breadcrumb | `BreadcrumbList`, `ListItem` | `itemListElement`, `position`, `name`, `item` | Thứ tự phản ánh đường dẫn phân cấp thực tế; không nhồi từ khóa hoặc tạo breadcrumb giả |
| Event | `Event` và type con phù hợp | `name`, `startDate`, `endDate`, `location`, `eventStatus`, `offers` | Sự kiện phải có thật; ngày, địa điểm, tình trạng hủy/hoãn và vé phải chính xác |
| Recipe | `Recipe` | `name`, `image`, `recipeIngredient`, `recipeInstructions`, `author`, thời gian/nutrition khi phù hợp | Trang phải cung cấp công thức; nguyên liệu, bước làm và thời lượng phải phản ánh nội dung thực |
| Job posting | `JobPosting` | `title`, `description`, `datePosted`, `validThrough`, `hiringOrganization`, `jobLocation`, `employmentType` | Chỉ đánh dấu vị trí tuyển dụng đang có thật; gỡ/cập nhật tin hết hạn và không khai báo remote sai |
| Video | `VideoObject` | `name`, `thumbnailUrl`, `uploadDate`, `duration`, `contentUrl` hoặc `embedUrl` khi phù hợp | Video phải hiện diện và có thể truy cập; thumbnail và metadata phải đúng video |
| Organization/LocalBusiness | `Organization`, `LocalBusiness` hoặc subtype phù hợp | `name`, `url`, `logo`, `address`, `telephone`, `sameAs`, thông tin liên hệ | Thông tin tổ chức/địa điểm phải có thật; không tạo địa chỉ hoặc chi nhánh giả |

### 6.1. Article

Article markup thường dùng để mô tả bài viết và thông tin xuất bản. Kiểm tra:

- `headline` phản ánh tiêu đề thật của bài.
- `image` là ảnh phù hợp với bài viết và đáp ứng yêu cầu ảnh của tính năng.
- `datePublished` là ngày xuất bản thật.
- `dateModified` chỉ cập nhật khi nội dung thực sự được sửa đổi.
- `author` xác định đúng tác giả; không gán tác giả không liên quan.
- `publisher` mô tả đúng tổ chức xuất bản.

Ví dụ:

```json
{
  "@context": "https://schema.org",
  "@type": "Article",
  "headline": "Cách bảo trì máy lọc nước tại nhà",
  "image": [
    "https://www.example.com/images/bao-tri-may-loc-1x1.jpg",
    "https://www.example.com/images/bao-tri-may-loc-4x3.jpg",
    "https://www.example.com/images/bao-tri-may-loc-16x9.jpg"
  ],
  "datePublished": "2026-10-12T09:00:00+07:00",
  "dateModified": "2026-11-03T14:30:00+07:00",
  "author": {
    "@type": "Person",
    "name": "Nguyễn An"
  }
}
```

Đây là ví dụ minh họa. Hãy kiểm tra yêu cầu hiện hành của Article feature và không khai báo ngày cập nhật giả chỉ để tạo tín hiệu mới.

### 6.2. Product và Offer

Product cần mô tả đúng một sản phẩm cụ thể. Kiểm tra:

- Tên, ảnh, thương hiệu và mã sản phẩm có khớp trang không?
- `Offer` có đúng giá, mã tiền tệ và tình trạng cung cấp không?
- Giá là giá người dùng thực sự có thể mua theo điều kiện được mô tả không?
- Nếu có biến thể, dữ liệu có xác định đúng biến thể và thuộc tính tương ứng không?
- Rating/review có đến từ đánh giá thực và tuân thủ chính sách không?

Ví dụ:

```json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy lọc nước RO A100",
  "image": ["https://www.example.com/images/a100.jpg"],
  "sku": "A100",
  "brand": {
    "@type": "Brand",
    "name": "AquaHome"
  },
  "offers": {
    "@type": "Offer",
    "url": "https://www.example.com/san-pham/a100/",
    "priceCurrency": "VND",
    "price": "12900000",
    "availability": "https://schema.org/InStock"
  }
}
```

Không sao chép giá từ trang khác hoặc giữ giá cũ sau khi chương trình khuyến mãi kết thúc. Product snippet và merchant listing có thể có yêu cầu khác nhau; cần chọn đúng mục tiêu và đọc tài liệu riêng của tính năng.

### 6.3. Breadcrumb

Breadcrumb mô tả vị trí của trang trong cấu trúc website. Kiểm tra:

- Các cấp phản ánh đường dẫn thực tế.
- `position` tăng tuần tự.
- `name` dễ hiểu và phù hợp nhãn điều hướng.
- `item` trỏ đến URL đúng cho các cấp có trang đích.
- Breadcrumb không chỉ là danh sách từ khóa.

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
      "name": "Máy lọc nước",
      "item": "https://www.example.com/may-loc-nuoc/"
    },
    {
      "@type": "ListItem",
      "position": 3,
      "name": "Máy lọc nước RO A100"
    }
  ]
}
```

Markup và breadcrumb hiển thị cần thống nhất về thứ tự và tên cấp.

### 6.4. Event

Event markup cần mô tả sự kiện thật, với thời gian và địa điểm hoặc cách tham dự phù hợp. Kiểm tra:

- Tên sự kiện không phải nội dung quảng cáo chung.
- `startDate` và `endDate` đúng múi giờ.
- `location` phản ánh địa điểm thực tế hoặc venue trực tuyến phù hợp.
- `eventStatus` được cập nhật khi sự kiện bị hoãn hoặc hủy.
- Thông tin vé và giá trong `offers` còn hiệu lực.
- Trang cung cấp thông tin tham dự cần thiết.

Không tạo Event markup cho các chương trình không có thời gian/sự kiện cụ thể hoặc dùng một URL chung để mô tả nhiều sự kiện không phân biệt.

### 6.5. Recipe

Recipe phải là nội dung công thức nấu ăn thực sự. Kiểm tra:

- Tên và ảnh đúng món ăn.
- Nguyên liệu và hướng dẫn có trên trang.
- Thời gian chuẩn bị/nấu ăn không mâu thuẫn với hướng dẫn.
- Thông tin dinh dưỡng và khẩu phần có căn cứ.
- Rating/review, nếu có, phản ánh đánh giá thật và đúng đối tượng.

Không đánh dấu bài giới thiệu nhà hàng hoặc bài viết về món ăn như Recipe nếu không có công thức phù hợp.

### 6.6. JobPosting

JobPosting chỉ dành cho vị trí tuyển dụng thực tế. Kiểm tra:

- `title` là chức danh công việc, không chèn nội dung quảng cáo.
- `description` mô tả công việc và điều kiện thật.
- `datePosted` đúng ngày đăng.
- `validThrough` phản ánh hạn tuyển nếu có.
- `hiringOrganization` là đơn vị tuyển dụng thực.
- `jobLocation` và thông tin remote/hybrid chính xác.
- Trang có cách ứng tuyển rõ ràng.
- Tin đã hết hạn hoặc tuyển xong được cập nhật/gỡ markup phù hợp.

Không đăng một tin giả hoặc dùng JobPosting cho trang danh sách việc làm chung. Tin đã hết hạn nhưng vẫn được đánh dấu như đang tuyển có thể vi phạm yêu cầu của tính năng và gây trải nghiệm xấu.

### 6.7. VideoObject

Video markup cần mô tả video thực sự có trên trang. Kiểm tra:

- `name` và `thumbnailUrl` đúng video.
- `uploadDate` phản ánh ngày đăng.
- `duration` đúng thời lượng nếu khai báo.
- `contentUrl` hoặc `embedUrl` truy cập được và trỏ đến đúng video.
- Video có thể phát hoặc truy cập theo cách người dùng mong đợi.
- Thumbnail không bị chặn hoặc hết hạn.

Không đánh dấu một video không tồn tại hoặc video không liên quan đến nội dung trang.

### 6.8. Organization và LocalBusiness

Kiểm tra:

- Tên pháp lý/thương hiệu và URL chính xác.
- Logo thuộc tổ chức và có thể truy cập.
- Địa chỉ, điện thoại và giờ hoạt động phản ánh thực tế nếu khai báo.
- `sameAs` trỏ đến hồ sơ chính thức của cùng tổ chức.
- LocalBusiness chỉ mô tả doanh nghiệp/địa điểm thực, không tạo địa chỉ giả.
- Các chi nhánh có thông tin riêng biệt và nhất quán.

Đánh giá về chính tổ chức/doanh nghiệp không tự động đủ điều kiện cho review snippet. Google có các hạn chế riêng với review tự phục vụ cho `Organization` và `LocalBusiness`; cần đọc chính sách review snippet trước khi triển khai.

## 7. Chính sách đặc thù cần kiểm tra kỹ

### 7.1. Review và AggregateRating

Đánh dấu rating/review cần bảo đảm:

- Đánh giá đến từ người dùng thật và liên quan đúng thực thể.
- Điểm tổng hợp được tính từ dữ liệu đánh giá thực.
- Số lượng review và giá trị rating không bị thổi phồng.
- Người dùng có thể xem nội dung đánh giá trên trang theo yêu cầu của tính năng.
- Không dùng rating của sản phẩm để mô tả rating của người bán hoặc ngược lại.
- Tuân thủ hạn chế review tự phục vụ đối với loại thực thể không đủ điều kiện.

Không tự tạo rating 5 sao hoặc nhập điểm từ nguồn không thể xác minh chỉ để kích hoạt sao đánh giá.

### 7.2. Giá, tình trạng hàng và ưu đãi

Với dữ liệu thương mại:

- Giá phải khớp giá thực tế và điều kiện mua.
- Mã tiền tệ phải đúng.
- Tình trạng còn hàng/hết hàng phải cập nhật.
- Giá khuyến mãi phải có thời hạn và điều kiện rõ ràng nếu được mô tả.
- Không dùng giá của một biến thể cho tất cả biến thể.
- Không khai báo Offer hết hạn như ưu đãi hiện hành.

### 7.3. Ngày giờ và múi giờ

Event, Article, JobPosting và các loại nội dung có thời gian cần giá trị ngày/giờ chính xác. Dùng định dạng máy đọc phù hợp, nhất quán múi giờ và kiểm tra các tình huống qua ngày, giờ mùa hè nếu thị trường liên quan.

### 7.4. Nội dung FAQ/HowTo và tính năng thay đổi

Một số loại dữ liệu hoặc rich result có thể thay đổi phạm vi hỗ trợ theo thời gian, thị trường hoặc loại website. Không nên xây dựng FAQ/HowTo markup chỉ dựa trên hướng dẫn cũ hoặc kỳ vọng chắc chắn có phần hiển thị mở rộng. Hãy xác minh Google hiện còn hỗ trợ tính năng đó, website có đủ điều kiện và nội dung đáp ứng đúng chính sách hay không.

### 7.5. Chính sách có thể khác giữa Schema.org và Google Search

Schema.org mô tả vocabulary và quan hệ ngữ nghĩa. Google Search đặt thêm yêu cầu cho từng tính năng hiển thị. Một property hợp lệ theo Schema.org có thể không được Google dùng cho rich result; một type Schema.org có thể không có tính năng rich result tương ứng.

Luôn tách hai câu hỏi:

1. Dữ liệu có hợp lệ theo vocabulary không?
2. Dữ liệu có đáp ứng điều kiện của tính năng Google cụ thể không?

## 8. Công cụ kiểm tra và ý nghĩa kết quả

Mỗi công cụ có phạm vi kiểm tra riêng. Dùng đúng công cụ cho đúng câu hỏi.

| Công cụ | Kiểm tra tốt điều gì? | Không nên kết luận điều gì? |
|---|---|---|
| JSON parser/linter | Cú pháp JSON | Không xác nhận type/property hợp lệ theo Schema.org |
| Schema.org Validator | Vocabulary và dữ liệu theo Schema.org | Không bảo đảm Google rich result eligibility |
| Google Rich Results Test | Các tính năng rich result Google hỗ trợ và lỗi liên quan | Không bảo đảm rich result sẽ hiển thị hoặc thứ hạng tăng |
| URL Inspection trong Search Console | Khả năng truy cập/index và thông tin URL được Google ghi nhận | Không thay thế kiểm tra toàn bộ template hoặc mọi URL |
| Search Console enhancement reports | Lỗi và trạng thái theo các loại enhancement được hỗ trợ | Không có báo cáo không đồng nghĩa mọi structured data đều hoàn hảo |
| Crawl audit | Quy mô markup, mẫu lỗi và khác biệt theo template | Không tự đánh giá đầy đủ chính sách nếu chưa cấu hình quy tắc |

### 8.1. JSON parser/linter

Dùng để bắt lỗi cú pháp JSON-LD như dấu phẩy thừa, dấu nháy sai, ngoặc thiếu hoặc kiểu dữ liệu không hợp lệ. Đây là bước đầu, không phải bước kết thúc.

### 8.2. Schema.org Validator

Dùng để xem công cụ trích xuất type/property và kiểm tra vocabulary. Đọc cảnh báo theo ngữ cảnh: một số cảnh báo là property tùy chọn hoặc thông tin chưa đầy đủ, không nhất thiết là lỗi cú pháp.

### 8.3. Google Rich Results Test

Dùng khi muốn kiểm tra một URL hoặc đoạn code có đáp ứng yêu cầu của các rich result mà Google hỗ trợ hay không. Đọc riêng:

- Item hợp lệ.
- Lỗi khiến item không đủ điều kiện.
- Cảnh báo hoặc trường khuyến nghị còn thiếu.
- Tính năng mà công cụ thực sự nhận diện.

Đừng nhầm “valid item” với cam kết hiển thị. Google vẫn có quyền quyết định kết quả cuối cùng.

### 8.4. Search Console

Sau khi triển khai, theo dõi báo cáo enhancement nếu có, URL lỗi, thời điểm lỗi bắt đầu và phạm vi template. Dùng URL Inspection để kiểm tra trang cụ thể, trạng thái crawl/index và phiên bản Google nhìn thấy khi dữ liệu có sẵn.

## 9. Quy trình kiểm tra trước và sau khi triển khai

1. **Xác định tính năng:** Article, Product, Breadcrumb, Event, Recipe, JobPosting, Video hay loại khác.
2. **Đọc tài liệu chính thức:** ghi lại yêu cầu chung, yêu cầu riêng, required, recommended và chính sách.
3. **Xác nhận điều kiện trang:** loại nội dung, quốc gia/ngôn ngữ, trạng thái truy cập và mục tiêu hiển thị.
4. **Kiểm tra nguồn dữ liệu:** đối chiếu CMS/API/database với nội dung trên trang.
5. **Kiểm tra cú pháp:** parse JSON-LD hoặc trích xuất Microdata/RDFa.
6. **Kiểm tra ngữ nghĩa:** type, property, datatype, enum, URL, ID và quan hệ.
7. **Kiểm tra feature eligibility:** dùng Rich Results Test và đúng tài liệu tính năng.
8. **Kiểm tra chính sách:** nội dung thật, không gây hiểu nhầm, không đánh dấu thông tin không hiển thị hoặc không liên quan.
9. **Kiểm tra URL thực tế:** HTML gốc, DOM sau render, robots, canonical, status code và tài nguyên.
10. **Triển khai theo mẫu:** thử trên một nhóm URL đại diện trước khi áp dụng toàn site.
11. **Theo dõi sau deploy:** Search Console, crawl audit và log lỗi theo template.
12. **Cập nhật khi dữ liệu thay đổi:** giá, tồn kho, lịch sự kiện, hạn tuyển, ngày bài viết và nội dung video.

```mermaid
flowchart TD
    A[Chọn search feature] --> B[Đọc yêu cầu và chính sách hiện hành]
    B --> C[Kiểm tra loại trang và nguồn dữ liệu]
    C --> D[Parse cú pháp JSON-LD/Microdata/RDFa]
    D --> E[Kiểm tra type, property, datatype và quan hệ]
    E --> F[Kiểm tra feature eligibility]
    F --> G[Đối chiếu nội dung và chính sách]
    G --> H[Kiểm tra URL production sau render]
    H --> I{Có lỗi hoặc mâu thuẫn?}
    I -- Có --> J[Sửa nguồn dữ liệu hoặc template]
    J --> D
    I -- Không --> K[Deploy và theo dõi Search Console]
```

## 10. Ví dụ thực hành: kiểm tra trang sản phẩm

Một trang bán máy lọc nước RO A100 có tên, ảnh, mã SKU, thương hiệu, giá hiện tại và trạng thái còn hàng. Trang cũng có phần đánh giá của khách hàng.

### 10.1. Dữ liệu trang

| Trường | Giá trị hiển thị |
|---|---|
| Tên | Máy lọc nước RO A100 |
| SKU | A100 |
| Thương hiệu | AquaHome |
| Giá | 12.900.000 VND |
| Tình trạng | Còn hàng |
| Đánh giá | Chỉ có nếu website hiển thị đánh giá thật |

### 10.2. Markup minh họa

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy lọc nước RO A100",
  "image": ["https://www.example.com/images/a100.jpg"],
  "sku": "A100",
  "brand": {
    "@type": "Brand",
    "name": "AquaHome"
  },
  "offers": {
    "@type": "Offer",
    "url": "https://www.example.com/san-pham/a100/",
    "priceCurrency": "VND",
    "price": "12900000",
    "availability": "https://schema.org/InStock"
  }
}
</script>
```

### 10.3. Các lớp kiểm tra

| Lớp | Kiểm tra | Kết quả giả định |
|---|---|---|
| Cú pháp | JSON parse được, không có dấu phẩy thừa | PASS |
| Vocabulary | `Product`, `Brand`, `Offer` và property phù hợp | PASS |
| Kiểu dữ liệu | Giá, tiền tệ, URL, enum availability hợp lệ | PASS |
| Feature-specific | Đối chiếu yêu cầu product snippet hoặc merchant listing mà website nhắm đến | Cần kiểm tra tài liệu từng tính năng |
| Chính sách | Giá, ảnh, tồn kho và tên khớp trang; không có rating giả | PASS nếu dữ liệu nguồn xác nhận |
| URL thực tế | Trang trả 200, crawl được, canonical đúng, markup có trong HTML render | Cần kiểm tra trên URL production |

### 10.4. Lỗi được phát hiện trong một lần audit giả định

Giả sử sau deploy, nhóm phát hiện:

- Giá trên JSON-LD vẫn là 11.900.000 VND trong khi trang hiển thị 12.900.000 VND.
- `availability` vẫn là `InStock` dù kho đã hết.
- Plugin thêm một khối Product thứ hai với SKU khác.
- Phần rating khai báo 5.0 nhưng trang không có đánh giá tương ứng.

Các lỗi này không chỉ là lỗi cú pháp. Chúng là lỗi đồng bộ dữ liệu và chính sách. Cách sửa là lấy markup từ cùng nguồn dữ liệu với giao diện, loại bỏ node trùng, cập nhật tồn kho và chỉ khai báo rating khi dữ liệu thật đáp ứng điều kiện.

### 10.5. Tiêu chí đạt

- Product mô tả đúng một sản phẩm cụ thể.
- Offer khớp giá, tiền tệ và tình trạng hàng.
- Ảnh và URL truy cập được.
- Không có markup trùng hoặc giá trị mâu thuẫn.
- Đã kiểm tra đúng feature docs cho mục tiêu hiển thị.
- Rich Results Test không còn lỗi eligibility liên quan.
- Trang production có thể crawl và dữ liệu khớp nội dung.
- Có quy trình cập nhật khi giá hoặc tồn kho thay đổi.

## 11. Quản trị chính sách và thay đổi theo thời gian

Structured data không phải cấu hình “viết một lần rồi quên”. Dữ liệu nguồn, loại tính năng và chính sách có thể thay đổi.

### 11.1. Lưu hồ sơ quyết định

Với mỗi template hoặc tính năng, nên lưu:

- Loại structured data và search feature mục tiêu.
- URL tài liệu chính thức đã dùng.
- Ngày kiểm tra tài liệu.
- Danh sách required/recommended đã áp dụng.
- Nguồn dữ liệu và người chịu trách nhiệm.
- Công cụ và kết quả validation.
- Các trường hợp ngoại lệ của template.

### 11.2. Theo dõi thay đổi schema và chính sách

Khi Google cập nhật tài liệu hoặc loại bỏ một tính năng:

- Xác định URL/template nào bị ảnh hưởng.
- Kiểm tra markup hiện tại có còn hợp lệ và hữu ích không.
- Cập nhật hoặc loại bỏ phần markup không còn cần thiết.
- Không giữ markup cũ chỉ vì trước đây từng có rich result.
- Kiểm tra báo cáo Search Console sau thay đổi.

### 11.3. Đưa validation vào quy trình phát triển

Với website có nhiều URL, nên tự động kiểm tra ở cấp template hoặc build:

- JSON-LD parse được.
- Required fields theo schema nội bộ có dữ liệu.
- Giá trị không rỗng hoặc placeholder.
- URL và enum thuộc danh sách hợp lệ.
- Markup không bị lặp ngoài dự kiến.
- Các trường quan trọng khớp model dữ liệu.

Kiểm thử tự động không thay thế Rich Results Test và đánh giá chính sách, nhưng giúp bắt lỗi dữ liệu lặp lại trước khi deploy.

## 12. Những lỗi thường gặp

- **Chỉ kiểm tra JSON parse:** bỏ qua type, property, datatype và chính sách.
- **Nhầm Schema.org với Google feature docs:** vocabulary hợp lệ không bảo đảm rich result eligibility.
- **Dùng required của tính năng này cho tính năng khác:** mỗi feature có bộ yêu cầu riêng.
- **Không phân biệt required và recommended:** hiểu nhầm cảnh báo thành lỗi bắt buộc hoặc bỏ qua trường có giá trị.
- **Dùng type sai:** Product cho trang danh mục, Recipe cho bài giới thiệu món ăn hoặc Event cho trang quảng cáo chung.
- **Sai định dạng ngày giờ:** chuỗi ngày tự do, thiếu múi giờ hoặc thời điểm không thực tế.
- **Sai giá và tiền tệ:** giá trong markup không khớp trang hoặc mã tiền tệ không hợp lệ.
- **Sai availability:** trạng thái hàng không được cập nhật.
- **Đánh giá giả:** tạo rating hoặc review không có thật.
- **JobPosting hết hạn:** vẫn đánh dấu vị trí không còn tuyển.
- **Event bị hủy nhưng markup không cập nhật:** thông tin gây hiểu nhầm.
- **Markup cho nội dung không hiển thị:** khai báo thông tin không có hoặc không thể truy cập với người dùng.
- **Dùng ảnh lỗi hoặc không liên quan:** URL không truy cập được hoặc không đại diện thực thể.
- **Markup bị thêm lặp:** plugin và template cùng sinh Product/Article độc lập.
- **Không kiểm tra DOM sau JavaScript:** HTML cuối khác với source ban đầu.
- **Coi valid là chắc chắn hiển thị:** rich result vẫn do Google quyết định.
- **Không kiểm tra sau deploy:** dữ liệu động có thể làm schema sai dù template đúng.
- **Dựa vào bài hướng dẫn cũ:** yêu cầu và phạm vi hỗ trợ tính năng có thể thay đổi.

## 13. Checklist kiểm tra cú pháp, thuộc tính và chính sách

### Cú pháp và vocabulary

- [ ] JSON-LD parse được hoặc Microdata/RDFa được trích xuất đúng.
- [ ] `@context`, `@type`, `itemscope`, `itemtype`, `typeof`, `property` và resource được khai báo phù hợp.
- [ ] Type phản ánh đúng thực thể trên trang.
- [ ] Property thuộc đúng type và có ý nghĩa phù hợp.
- [ ] Giá trị đúng kiểu dữ liệu, định dạng ngày giờ, enum và URL.
- [ ] Không có ID, property hoặc node trùng gây mâu thuẫn.

### Yêu cầu theo tính năng

- [ ] Đã xác định chính xác search feature mục tiêu.
- [ ] Đã đọc tài liệu chính thức hiện hành của feature.
- [ ] Đã kiểm tra Required và Recommended riêng cho feature.
- [ ] Đã xác nhận loại trang và nội dung thuộc phạm vi được hỗ trợ.
- [ ] Đã dùng Rich Results Test khi tính năng được công cụ hỗ trợ.

### Chính sách và nội dung

- [ ] Markup mô tả chính xác nội dung người dùng có thể truy cập.
- [ ] Không có giá, đánh giá, ngày, địa điểm hoặc thông tin tuyển dụng giả.
- [ ] Nội dung không bị đánh dấu sai type hoặc không liên quan.
- [ ] Review/rating đáp ứng chính sách của loại thực thể.
- [ ] Nội dung, ảnh và tài nguyên cần thiết có thể truy cập.
- [ ] URL không bị chặn crawl hoặc noindex ngoài ý muốn.

### Triển khai và theo dõi

- [ ] Đã kiểm tra HTML ban đầu và DOM sau render.
- [ ] Đã kiểm tra URL production và canonical.
- [ ] Dữ liệu lấy từ nguồn chính xác và cập nhật.
- [ ] Không có markup trùng do plugin/template.
- [ ] Có kiểm thử tự động cho dữ liệu quan trọng.
- [ ] Đã theo dõi Search Console sau deploy khi có báo cáo phù hợp.
- [ ] Có owner và quy trình rà soát khi tài liệu/chính sách thay đổi.

## Kết luận

Kiểm tra structured data cần đi qua bốn lớp: cú pháp, vocabulary/ngữ nghĩa, yêu cầu của tính năng và chính sách trên trang thực tế. JSON parse thành công chỉ chứng minh cú pháp; Schema.org Validator kiểm tra vocabulary; Rich Results Test đánh giá các tính năng Google hỗ trợ; Search Console và URL Inspection giúp theo dõi trạng thái sau triển khai. Mỗi tính năng như Article, Product, Breadcrumb, Event, Recipe, JobPosting, Video hoặc Organization có thuộc tính và chính sách riêng. Hãy xác định đúng mục tiêu, đọc tài liệu chính thức hiện hành, phân biệt required với recommended, đồng bộ dữ liệu với nội dung người dùng nhìn thấy và kiểm tra lại trên URL production. Markup hợp lệ có thể giúp trang đủ điều kiện cho một số dạng hiển thị, nhưng không bảo đảm rich result hoặc thứ hạng.
