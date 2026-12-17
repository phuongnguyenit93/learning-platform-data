# Mô tả sản phẩm, ưu đãi, đánh giá, AggregateRating, biến thể và chính sách giao hàng, đổi trả

Trong chương **Dữ liệu có cấu trúc**, bài học này hướng dẫn mô tả thông tin thương mại của một sản phẩm bằng Schema.org và các thuộc tính Google Search hỗ trợ. Phạm vi gồm thông tin nhận diện sản phẩm, giá và ưu đãi, đánh giá cá nhân, điểm đánh giá tổng hợp, nhóm biến thể, chính sách vận chuyển và chính sách đổi trả. Các dữ liệu này giúp công cụ tìm kiếm hiểu rõ hơn nội dung trang và có thể đủ điều kiện cho một số trải nghiệm sản phẩm phong phú.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Vì vậy, dữ liệu có cấu trúc sản phẩm phải phản ánh chính xác trang mà người dùng và crawler truy cập: tên, hình ảnh, giá đang bán, tiền tệ, tồn kho, biến thể, đánh giá thật và điều kiện giao dịch. Dữ liệu sai hoặc cũ có thể làm người mua hiểu nhầm và khiến trang mất điều kiện hiển thị kết quả nâng cao.

Sau bài học, bạn có thể:

- Phân biệt Product snippet và Merchant listing của Google.
- Chọn đúng `Product`, `Offer`, `Review` và `AggregateRating` cho trang sản phẩm.
- Mô tả giá hiện hành, giá khuyến mãi, giá niêm yết, tiền tệ và thời hạn ưu đãi.
- Phân biệt `Offer` với `AggregateOffer` và biết khi nào không nên dùng `AggregateOffer`.
- Mô hình hóa biến thể bằng `ProductGroup`, `variesBy`, `hasVariant`, `isVariantOf` và mã nhóm sản phẩm.
- Gắn SKU hoặc GTIN riêng cho từng biến thể và tạo URL có thể truy cập trực tiếp.
- Khai báo chi phí vận chuyển, vùng giao hàng và thời gian giao dự kiến.
- Mô tả chính sách đổi trả chung ở cấp Organization và ngoại lệ ở cấp Offer.
- Đảm bảo review và AggregateRating là dữ liệu thật, hiển thị được và thuộc đúng sản phẩm.
- Kiểm tra JSON-LD bằng Rich Results Test, URL Inspection, Search Console và Merchant Center.

## 1. Dữ liệu có cấu trúc sản phẩm giải quyết vấn đề gì?

Một trang sản phẩm thường chứa nhiều loại thông tin: tên, thương hiệu, hình ảnh, mã SKU, giá, tình trạng hàng, lựa chọn màu/kích thước, đánh giá, chi phí giao hàng và điều kiện đổi trả. Người dùng có thể đọc các thông tin này trực quan, nhưng công cụ tìm kiếm cần cấu trúc nhất quán để xác định đâu là sản phẩm, đâu là giá, đâu là đánh giá và các biến thể liên quan thế nào.

Structured data cung cấp một cách chuẩn hóa để mô tả những thực thể và thuộc tính đó. Với sản phẩm, các kiểu thường gặp gồm:

| Kiểu | Vai trò |
|---|---|
| `Product` | Mô tả một sản phẩm hoặc một biến thể cụ thể |
| `ProductGroup` | Gom các sản phẩm cùng dòng chỉ khác nhau theo thuộc tính xác định như màu hoặc kích thước |
| `Offer` | Mô tả một đề nghị bán cụ thể, gồm giá và tình trạng bán |
| `AggregateOffer` | Mô tả tập hợp nhiều đề nghị bán, thường có khoảng giá và số lượng offer |
| `Review` | Mô tả một đánh giá cụ thể của một người hoặc tổ chức |
| `AggregateRating` | Mô tả điểm trung bình và số lượng đánh giá/điểm đánh giá |
| `OfferShippingDetails` | Mô tả chi phí và thời gian vận chuyển gắn với một offer |
| `ShippingService` | Mô tả chính sách vận chuyển tiêu chuẩn ở cấp doanh nghiệp |
| `MerchantReturnPolicy` | Mô tả điều kiện và thời hạn đổi trả |

### 1.1. Hai trải nghiệm sản phẩm cần phân biệt

Google Search hiện phân biệt hai nhóm chính:

| Trải nghiệm | Mục tiêu | Trang phù hợp |
|---|---|---|
| Product snippet | Hiển thị thêm thông tin như đánh giá, giá và tình trạng sản phẩm | Trang đánh giá biên tập hoặc trang sản phẩm có thông tin sản phẩm phù hợp |
| Merchant listing | Hiển thị thông tin giao dịch chi tiết hơn như giá, tình trạng hàng, giao hàng và đổi trả | Trang bán sản phẩm mà website thực sự là người bán |

Product snippet có thể sử dụng `Offer` hoặc `AggregateOffer` tùy trường hợp. Merchant listing yêu cầu `Offer`, vì người bán phải là bên thực sự bán sản phẩm. Không nên chọn kiểu dữ liệu chỉ vì nó tạo được nhiều trường hơn; hãy chọn theo nội dung và chức năng thật của trang.

### 1.2. Structured data không bảo đảm rich result

Đánh dấu đúng giúp trang đủ điều kiện tham gia một số trải nghiệm tìm kiếm, nhưng Google không cam kết sẽ hiển thị rich result. Việc hiển thị còn phụ thuộc vào nhiều yếu tố như truy vấn, thiết bị, vị trí, chất lượng dữ liệu và quyết định của hệ thống tìm kiếm.

Dữ liệu có cấu trúc cũng không phải cách khai báo để tự động tăng thứ hạng. Nó giúp mô tả nội dung và có thể làm kết quả hiển thị phong phú hơn nếu đủ điều kiện. Nếu trang không hữu ích, không được lập chỉ mục hoặc dữ liệu sai, chỉ thêm JSON-LD không giải quyết được vấn đề.

## 2. Nguyên tắc trước khi viết markup

Trước khi chọn thuộc tính, cần xác định trang thực sự mô tả sản phẩm nào, người bán nào và giao dịch nào.

### 2.1. Đánh dấu đúng nội dung người dùng nhìn thấy

Các giá trị trong JSON-LD phải là thông tin có thật và có thể kiểm tra trên trang:

- Tên và thương hiệu đúng với sản phẩm.
- Hình ảnh đại diện đúng sản phẩm hoặc biến thể.
- Giá là giá đang áp dụng, đúng tiền tệ và điều kiện mua.
- Tình trạng còn hàng phản ánh tồn kho thực tế.
- Đánh giá và điểm trung bình có thể xem trên trang.
- Thời hạn đổi trả và chi phí giao hàng khớp chính sách công bố.

Không khai báo giá thấp chỉ hiển thị cho một nhóm thành viên nếu người dùng thông thường không đủ điều kiện mua ở mức đó. Không đánh dấu sản phẩm còn hàng khi trang cho biết đã hết hàng. Không khai báo review hoặc chính sách mà người dùng không thể tìm thấy.

### 2.2. Trang phải tập trung vào một sản phẩm hoặc nhóm biến thể

Product rich results chủ yếu dành cho trang tập trung vào một sản phẩm cụ thể hoặc nhiều biến thể của cùng sản phẩm. Trang danh mục kiểu “Tất cả giày trong cửa hàng” không phải một sản phẩm đơn lẻ. Nên đặt Product markup trên trang chi tiết sản phẩm thay vì gắn một Product đại diện tùy tiện cho cả danh mục.

### 2.3. Dùng định danh ổn định

Các trường định danh giúp phân biệt sản phẩm:

- `sku`: mã hàng nội bộ do người bán quản lý.
- `gtin`: mã định danh thương mại toàn cầu, ví dụ GTIN-8, GTIN-12, GTIN-13 hoặc GTIN-14.
- `mpn`: mã sản phẩm do nhà sản xuất cấp.
- `brand`: thương hiệu của sản phẩm.
- `productGroupID`: mã nhóm cha của các biến thể.

Không tự tạo GTIN giả hoặc dùng một SKU chung cho các biến thể khác nhau. Nếu không có một loại định danh, hãy bỏ thuộc tính đó thay vì bịa giá trị.

### 2.4. JSON-LD, Microdata và RDFa

Google hỗ trợ ba định dạng phổ biến:

- JSON-LD.
- Microdata.
- RDFa.

JSON-LD thường dễ triển khai và bảo trì vì dữ liệu được đặt trong một khối riêng, không cần gắn thuộc tính vào từng node HTML. Tuy vậy, cả ba định dạng đều có thể được xử lý nếu triển khai đúng.

Ví dụ cấu trúc JSON-LD:

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy lọc không khí AirPure A300"
}
</script>
```

Đoạn mã trên chỉ là khung tối giản. Để đủ điều kiện cho từng loại trải nghiệm, cần thêm các thuộc tính bắt buộc và khuyến nghị theo tài liệu tương ứng.

### 2.5. Quy tắc JSON cần tuân thủ

- Dùng dấu ngoặc kép cho tên thuộc tính và chuỗi.
- Không có dấu phẩy thừa sau phần tử cuối.
- Giá trị số không chứa ký hiệu tiền tệ hoặc dấu phân cách hàng nghìn.
- Ngày dùng định dạng ISO 8601 khi thuộc tính yêu cầu.
- URL phải đầy đủ và có thể truy cập.
- Không chèn comment vào JSON thực tế.
- Khi có nhiều thực thể liên quan, có thể dùng `@graph` và `@id` để nối quan hệ.

## 3. Product: mô tả sản phẩm

`Product` là thực thể trung tâm. Các thuộc tính nên được chọn theo thông tin thật và nhu cầu của trang.

### 3.1. Thuộc tính quan trọng

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `name` | Tên sản phẩm | `Máy lọc không khí AirPure A300` |
| `description` | Mô tả sản phẩm | `Máy lọc không khí dùng cho phòng gia đình` |
| `image` | URL ảnh đại diện | `https://example.vn/images/a300.jpg` |
| `sku` | Mã hàng của người bán | `AP-A300-WHT` |
| `gtin13` | Mã GTIN-13 hợp lệ | Giá trị thật từ nhà sản xuất |
| `mpn` | Mã sản phẩm của nhà sản xuất | `A300-WHT` |
| `brand` | Thương hiệu | `Brand` với `name` |
| `category` | Danh mục sản phẩm | `Thiết bị gia dụng` |
| `color` | Màu sắc | `Trắng` |
| `size` | Kích thước | `Large` |
| `material` | Chất liệu | `Nhựa ABS` |

### 3.2. Thuộc tính cần thiết theo loại rich result

Yêu cầu khác nhau giữa Product snippet và Merchant listing:

| Thuộc tính | Product snippet | Merchant listing |
|---|---|---|
| `name` | Bắt buộc | Bắt buộc |
| `image` | Được khuyến nghị | Bắt buộc |
| `review`, `aggregateRating` hoặc `offers` | Cần ít nhất một trong các loại này | Không thay thế yêu cầu Offer |
| `offers` | Có thể dùng Offer hoặc AggregateOffer | Bắt buộc dùng Offer |
| Giá hoạt động | Theo loại offer | Bắt buộc và lớn hơn 0 cho trải nghiệm Merchant listing |
| `priceCurrency` | Rất nên có | Bắt buộc cùng giá |

Không nên áp dụng một danh sách thuộc tính chung cho mọi tình huống. Luôn đối chiếu tài liệu Product snippet hoặc Merchant listing trước khi triển khai.

### 3.3. Ảnh sản phẩm

Ảnh cần:

- Thể hiện đúng sản phẩm được mô tả.
- Có thể crawl và lập chỉ mục.
- Không bị chặn bởi robots.txt, đăng nhập hoặc CDN rule.
- Dùng định dạng được Google Images hỗ trợ.
- Có độ phân giải đủ tốt và không phải ảnh giữ chỗ.

Google khuyến nghị cung cấp nhiều ảnh chất lượng cao theo các tỷ lệ như 1:1, 4:3 và 16:9 khi có thể. Với biến thể màu sắc, ảnh cần thể hiện đúng màu của biến thể tương ứng.

### 3.4. Thông tin thương hiệu và mã sản phẩm

Ví dụ:

```json
{
  "@type": "Product",
  "name": "Máy lọc không khí AirPure A300 màu trắng",
  "brand": {
    "@type": "Brand",
    "name": "AirPure"
  },
  "sku": "AP-A300-WHT",
  "mpn": "A300-WHT"
}
```

Định danh phải nhất quán với hệ thống quản lý sản phẩm (PIM), feed Merchant Center và dữ liệu hiển thị. Không dùng ID của một nhóm biến thể làm SKU của tất cả sản phẩm con.

## 4. Offer: giá, tình trạng và điều kiện bán

`Offer` mô tả đề nghị bán một sản phẩm. Đây là phần quan trọng trong Merchant listing vì nó xác định người bán đang bán gì, ở giá nào và trong tình trạng nào.

### 4.1. Giá và tiền tệ

Các thuộc tính cơ bản:

- `price`: giá hiện hành.
- `priceCurrency`: mã tiền tệ ba chữ cái theo ISO 4217.
- `availability`: tình trạng hàng.
- `itemCondition`: tình trạng sản phẩm mới, đã qua sử dụng hoặc tân trang.
- `url`: URL nơi người mua có thể mua sản phẩm.
- `priceValidUntil`: ngày hết hiệu lực giá nếu có.

Ví dụ:

```json
{
  "@type": "Offer",
  "url": "https://example.vn/san-pham/airpure-a300/",
  "price": 3990000,
  "priceCurrency": "VND",
  "availability": "https://schema.org/InStock",
  "itemCondition": "https://schema.org/NewCondition"
}
```

Giá là số thuần, không viết `3.990.000 ₫` trong giá trị JSON. Cách hiển thị cho người dùng có thể dùng định dạng địa phương, còn dữ liệu có cấu trúc dùng số và mã tiền tệ.

### 4.2. Tình trạng còn hàng

Một số giá trị Schema.org thường dùng:

| Giá trị | Ý nghĩa |
|---|---|
| `InStock` | Còn hàng |
| `OutOfStock` | Hết hàng |
| `BackOrder` | Có thể đặt trước khi hàng về |
| `PreOrder` | Cho phép đặt trước |
| `LimitedAvailability` | Còn số lượng hạn chế |
| `Discontinued` | Đã ngừng sản xuất |
| `OnlineOnly` | Chỉ bán trực tuyến |
| `InStoreOnly` | Chỉ bán tại cửa hàng |

Chỉ chọn trạng thái phù hợp với cách người dùng có thể đặt mua. Nếu hàng hết, không tiếp tục đánh dấu `InStock` chỉ vì trang vẫn còn hiển thị giá.

### 4.3. `Offer` và `AggregateOffer`

`Offer` mô tả một đề nghị bán cụ thể. `AggregateOffer` mô tả tổng hợp nhiều offer, ví dụ cùng một sản phẩm được nhiều người bán cung cấp với khoảng giá khác nhau.

| Tình huống | Cách mô tả phù hợp |
|---|---|
| Một cửa hàng bán một sản phẩm ở một giá | `Offer` |
| Một sản phẩm có nhiều người bán với các mức giá khác nhau | Có thể dùng `AggregateOffer` cho Product snippet |
| Một sản phẩm có nhiều biến thể màu/kích thước | Dùng `ProductGroup` và `Product` cho từng biến thể; không dùng AggregateOffer để thay thế mô hình biến thể |
| Trang Merchant listing của người bán | Dùng `Offer` |

Nếu muốn đủ điều kiện cho tính năng giá giảm (price drop enhancement), tài liệu Google yêu cầu dùng `Offer`, không dùng `AggregateOffer`.

### 4.4. Giá khuyến mãi và giá niêm yết

Khi có giá gốc và giá đang giảm, phải chỉ rõ đâu là giá thực sự áp dụng và đâu là giá gạch ngang.

Ví dụ:

```json
{
  "@type": "Offer",
  "price": 2990000,
  "priceCurrency": "VND",
  "priceSpecification": {
    "@type": "UnitPriceSpecification",
    "priceType": "https://schema.org/StrikethroughPrice",
    "price": 3490000,
    "priceCurrency": "VND"
  },
  "validFrom": "2026-12-01T00:00:00+07:00",
  "priceValidUntil": "2026-12-31T23:59:59+07:00"
}
```

Trong ví dụ, `price` là giá khuyến mãi đang áp dụng; `priceSpecification` với `StrikethroughPrice` là giá niêm yết. Không đánh dấu giá đang giảm bằng `StrikethroughPrice`.

Các lưu ý:

- Dùng ngày bắt đầu/kết thúc đúng thời hạn ưu đãi.
- Có thể dùng `validFrom` và `validThrough` hoặc `priceValidUntil` theo trường hợp được tài liệu hỗ trợ.
- Nên bao gồm giờ và múi giờ khi cần xác định chính xác thời điểm.
- Không để `priceValidUntil` nằm trong quá khứ nếu giá vẫn được quảng bá là hiện hành.
- Giá trong markup phải khớp với giá mà người dùng có thể mua ở cùng điều kiện.

### 4.5. Giá thành viên

Nếu cửa hàng có giá dành riêng cho thành viên, `validForMemberTier` có thể mô tả cấp hội viên áp dụng. Tuy nhiên, vẫn cần cung cấp giá thông thường và xác định rõ giá nào áp dụng cho khách hàng phổ thông.

Không khai báo giá hội viên như giá chung nếu người dùng chưa đăng nhập hoặc không đủ điều kiện vẫn nhìn thấy một mức giá khác. Điều kiện mua phải rõ ràng trên trang.

## 5. Review: đánh giá cá nhân

`Review` mô tả đánh giá của một người hoặc tổ chức về một sản phẩm cụ thể. Một đánh giá thường có tác giả, điểm đánh giá và nội dung nhận xét.

### 5.1. Thuộc tính chính

| Thuộc tính | Ý nghĩa |
|---|---|
| `author` | Người hoặc tổ chức viết đánh giá |
| `reviewRating` | Điểm đánh giá |
| `reviewBody` | Nội dung nhận xét |
| `datePublished` | Ngày đăng đánh giá |
| `name` | Tiêu đề đánh giá nếu có |
| `itemReviewed` | Sản phẩm được đánh giá nếu Review không được lồng trong Product |

Khi Review được lồng qua thuộc tính `review` bên trong Product, có thể không cần `itemReviewed` vì đối tượng được đánh giá đã là Product cha. Không khai báo hai cách chỉ định đối tượng gây mơ hồ.

### 5.2. Ví dụ Review lồng trong Product

```json
{
  "@type": "Review",
  "author": {
    "@type": "Person",
    "name": "Nguyễn Minh Anh"
  },
  "datePublished": "2026-10-02",
  "reviewBody": "Máy vận hành êm trong phòng ngủ và thao tác thay bộ lọc khá đơn giản.",
  "reviewRating": {
    "@type": "Rating",
    "ratingValue": 5,
    "bestRating": 5,
    "worstRating": 1
  }
}
```

Tên người đánh giá phải là tên hợp lệ, không dùng nội dung quảng cáo như “Giảm 50%” làm tên tác giả. Tên tác giả trong hướng dẫn Google phải ngắn hơn 100 ký tự để đủ điều kiện cho review snippet theo tác giả.

### 5.3. Review phải là nội dung thật và có thể xem

- Đánh giá phải dựa trên trải nghiệm thực tế.
- Nội dung và điểm đánh giá được đánh dấu phải hiển thị cho người dùng trên trang.
- Không tạo review giả hoặc tự bịa tác giả.
- Không dùng review được khuyến khích bằng tiền, voucher, giảm giá hoặc sản phẩm miễn phí mà không công bố rõ ràng và nổi bật.
- Không tổng hợp review/điểm đánh giá từ website khác để trình bày như đánh giá do website mình thu thập.
- Review phải nói về sản phẩm cụ thể, không phải điểm trung bình chung cho cả danh mục.

Nếu có nhiều review hiển thị trên trang, dữ liệu có cấu trúc cần phản ánh đầy đủ nội dung liên quan. Không chỉ đánh dấu những review tích cực rồi bỏ qua các review khác để làm điểm tổng hợp đẹp hơn.

### 5.4. Review sản phẩm và review doanh nghiệp không giống nhau

Google hỗ trợ review snippet cho Product. Tuy nhiên, với `LocalBusiness` hoặc `Organization`, trang của chính doanh nghiệp tự kiểm soát review về mình không đủ điều kiện cho tính năng sao đánh giá theo chính sách self-serving reviews. Không được suy rộng quy tắc này thành việc mọi review sản phẩm đều bị cấm; hãy đánh dấu đúng loại đối tượng và tuân thủ chính sách tương ứng.

Phần hiển thị pros/cons trong kết quả tìm kiếm chỉ dành cho trang đánh giá sản phẩm mang tính biên tập. Trang bán sản phẩm của merchant và review do khách hàng gửi không đủ điều kiện cho phần hiển thị này.

## 6. AggregateRating: điểm đánh giá tổng hợp

`AggregateRating` mô tả kết quả tổng hợp từ nhiều lượt đánh giá hoặc chấm điểm cho cùng một sản phẩm.

### 6.1. Thuộc tính chính

| Thuộc tính | Ý nghĩa |
|---|---|
| `ratingValue` | Điểm trung bình |
| `reviewCount` | Số người đã viết review, có hoặc không kèm điểm |
| `ratingCount` | Tổng số lượt chấm điểm |
| `bestRating` | Điểm cao nhất của thang điểm |
| `worstRating` | Điểm thấp nhất của thang điểm |

Google yêu cầu `ratingValue` và ít nhất một trong `ratingCount` hoặc `reviewCount` cho AggregateRating được hỗ trợ. Nếu dùng thang điểm khác 1–5, hãy khai báo `bestRating` và `worstRating` để tránh hiểu sai.

### 6.2. Ví dụ AggregateRating

```json
{
  "@type": "AggregateRating",
  "ratingValue": 4.6,
  "reviewCount": 127,
  "bestRating": 5,
  "worstRating": 1
}
```

Giá trị trên là ví dụ minh họa. Khi triển khai, điểm trung bình và số lượng phải được tính từ dữ liệu thật. Dùng dấu chấm cho số thập phân trong JSON-LD, ví dụ `4.6`, không dùng `4,6`.

### 6.3. Không nhầm số review và số rating

- `reviewCount`: số người viết nhận xét.
- `ratingCount`: số lượt chấm điểm.

Một hệ thống có thể cho phép người dùng chấm sao mà không viết nhận xét, vì vậy hai con số có thể khác nhau. Không sao chép một con số vào cả hai trường nếu dữ liệu thực tế không như vậy.

### 6.4. Tính điểm trung bình

Nếu có các điểm số cùng thang đo, trung bình cộng đơn giản được tính bằng:

\[
\text{ratingValue}=\frac{\sum_{i=1}^{n}r_i}{n}
\]

Trong đó `r_i` là điểm của từng lượt đánh giá hợp lệ và `n` là số lượt được đưa vào tổng hợp. Nếu hệ thống có trọng số, điểm đã xác minh, hoặc cách lọc theo phiên bản sản phẩm, phải bảo đảm phép tính được mô tả minh bạch và phản ánh đúng con số hiển thị.

Không cộng dồn đánh giá của nhiều sản phẩm không liên quan. Với các biến thể cùng nhóm, cần xác định điểm tổng hợp đang đại diện cho cả nhóm hay riêng từng biến thể và hiển thị rõ cho người dùng.

## 7. ProductGroup và mô hình biến thể

Nhiều sản phẩm có các biến thể khác nhau về màu, kích thước, chất liệu hoặc họa tiết. Ví dụ một mẫu áo có ba màu và hai kích thước. Nếu chỉ dùng một Product chung mà không chỉ ra biến thể, công cụ tìm kiếm khó xác định sản phẩm con nào có giá, ảnh và tồn kho cụ thể.

### 7.1. ProductGroup là gì?

`ProductGroup` đại diện cho nhóm sản phẩm chỉ khác nhau theo một số thuộc tính được mô tả rõ. Bản thân ProductGroup thường không phải một offer được bán trực tiếp; từng Product con mới có thể được bán.

Các thuộc tính chính:

- `productGroupID`: mã duy nhất của nhóm, còn gọi là parent SKU.
- `variesBy`: thuộc tính dùng để phân biệt biến thể, ví dụ size hoặc color.
- `hasVariant`: danh sách Product con thuộc nhóm.
- `isVariantOf`: Product con trỏ về ProductGroup cha.
- `inProductGroupWithID`: mã nhóm được tham chiếu từ Product con.

### 7.2. Mô hình một trang

Một URL gốc cho phép chọn biến thể mà không tải lại trang. URL có thể giữ query parameter để chọn trước màu và kích thước.

Ví dụ:

```text
/ao-khoac/
/ao-khoac/?color=green&size=small
/ao-khoac/?color=blue&size=large
```

Trong mô hình này, Google khuyến nghị có một canonical URL chung cho ProductGroup, thường là URL gốc chưa chọn trước biến thể. Mỗi biến thể vẫn cần có định danh và URL phù hợp trong markup.

### 7.3. Mô hình nhiều trang

Mỗi biến thể có một URL riêng:

```text
/ao-khoac/xanh-la-size-s/
/ao-khoac/xanh-la-size-m/
/ao-khoac/xanh-duong-size-l/
```

Mỗi trang phải có markup đầy đủ, tự chứa cho các thực thể được định nghĩa trên trang. Không yêu cầu Google phải đọc một trang khác mới hiểu được Product trên URL hiện tại.

### 7.4. Ví dụ ProductGroup có hai biến thể

Ví dụ dưới đây dùng cách lồng Product con trong `hasVariant`. Có thể dùng cách khác là khai báo Product con độc lập rồi nối về nhóm cha bằng `isVariantOf` và `@id`. Nên chọn một mô hình rõ ràng, tránh lặp quan hệ không cần thiết.

```json
{
  "@context": "https://schema.org",
  "@type": "ProductGroup",
  "@id": "https://example.vn/ao-khoac/#group",
  "name": "Áo khoác len mùa đông",
  "description": "Áo khoác len có nhiều lựa chọn màu và kích thước.",
  "productGroupID": "COAT-2026",
  "brand": {
    "@type": "Brand",
    "name": "North Example"
  },
  "variesBy": [
    "https://schema.org/color",
    "https://schema.org/size"
  ],
  "hasVariant": [
    {
      "@type": "Product",
      "name": "Áo khoác len mùa đông - xanh lá - size S",
      "sku": "COAT-GRN-S",
      "color": "Xanh lá",
      "size": "S",
      "image": "https://example.vn/images/coat-green-s.jpg",
      "offers": {
        "@type": "Offer",
        "url": "https://example.vn/ao-khoac/xanh-la-size-s/",
        "price": 890000,
        "priceCurrency": "VND",
        "availability": "https://schema.org/InStock"
      }
    },
    {
      "@type": "Product",
      "name": "Áo khoác len mùa đông - xanh dương - size L",
      "sku": "COAT-BLU-L",
      "color": "Xanh dương",
      "size": "L",
      "image": "https://example.vn/images/coat-blue-l.jpg",
      "offers": {
        "@type": "Offer",
        "url": "https://example.vn/ao-khoac/xanh-duong-size-l/",
        "price": 950000,
        "priceCurrency": "VND",
        "availability": "https://schema.org/OutOfStock"
      }
    }
  ]
}
```

Ví dụ minh họa cấu trúc quan hệ; dữ liệu sản phẩm và giá cần được thay bằng dữ liệu thật. Trong một triển khai thực tế, mỗi biến thể phải có mã duy nhất. Nếu có GTIN hợp lệ, thêm vào Product tương ứng.

### 7.5. Những điều kiện quan trọng với biến thể

- Mỗi variant cần ID riêng, ví dụ SKU hoặc GTIN.
- Mỗi ProductGroup cần ID riêng qua `productGroupID` hoặc `inProductGroupWithID`.
- `variesBy` phải chỉ ra đúng thuộc tính tạo nên khác biệt.
- Tên Product con nên cụ thể hơn tên nhóm.
- Mỗi URL variant phải mở trực tiếp được và chọn đúng ảnh, giá, tồn kho.
- Người dùng phải có thể thêm đúng biến thể vào giỏ hàng từ URL đó.
- Product markup cần đáp ứng yêu cầu Product snippet hoặc Merchant listing tương ứng.
- Không dùng `AggregateOffer` thay cho danh sách biến thể.

## 8. Chính sách giao hàng

Thông tin giao hàng có thể ảnh hưởng trực tiếp đến quyết định mua: phí vận chuyển, khu vực nhận hàng, thời gian xử lý và thời gian vận chuyển. Google hỗ trợ mô tả chính sách ở cấp doanh nghiệp và ngoại lệ ở cấp sản phẩm.

### 8.1. Chính sách chung ở cấp Organization

Nếu phần lớn sản phẩm dùng cùng chính sách vận chuyển, nên mô tả chính sách chung bằng `ShippingService` lồng trong `Organization` qua thuộc tính `hasShippingService`.

Các thành phần thường gặp:

- `shippingConditions`: các điều kiện áp dụng cho một dịch vụ vận chuyển.
- `shippingDestination`: quốc gia hoặc vùng nhận hàng.
- `shippingRate`: chi phí giao hàng.
- `handlingTime`: thời gian xử lý đơn tại kho.
- `transitTime`: thời gian hàng đang trên đường đến người nhận.
- `orderValue`: điều kiện theo giá trị đơn hàng nếu có.
- `doesNotShip`: chỉ ra vùng không phục vụ nếu có.

Ví dụ đơn giản:

```json
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "@id": "https://example.vn/#organization",
  "name": "Example Việt Nam",
  "url": "https://example.vn/",
  "hasShippingService": {
    "@type": "ShippingService",
    "@id": "https://example.vn/chinh-sach-van-chuyen/#standard",
    "name": "Giao hàng tiêu chuẩn",
    "shippingConditions": [
      {
        "@type": "ShippingConditions",
        "shippingDestination": {
          "@type": "DefinedRegion",
          "addressCountry": "VN"
        },
        "shippingRate": {
          "@type": "MonetaryAmount",
          "value": 30000,
          "currency": "VND"
        },
        "transitTime": {
          "@type": "ServicePeriod",
          "duration": {
            "@type": "QuantitativeValue",
            "minValue": 2,
            "maxValue": 5,
            "unitCode": "DAY"
          }
        }
      }
    ]
  }
}
```

Đây là ví dụ giả định cho một dịch vụ giao hàng. Không dùng phí hoặc thời gian này nếu chính sách thật khác. Các vùng cụ thể ngoài quốc gia có giới hạn hỗ trợ theo tài liệu Google; không giả định mọi mã tỉnh/thành đều được hỗ trợ như nhau.

### 8.2. Ngoại lệ giao hàng theo sản phẩm

Nếu một số sản phẩm có quy tắc riêng, ví dụ hàng cồng kềnh, giao lạnh hoặc chỉ giao ở một số vùng, có thể dùng `OfferShippingDetails` trong `Offer` qua thuộc tính `shippingDetails`.

Các thuộc tính quan trọng của `OfferShippingDetails`:

- `shippingDestination`: vùng giao hàng, cần `addressCountry`.
- `shippingRate`: phí giao hàng và tiền tệ.
- `deliveryTime`: tổng thời gian từ khi nhận đơn đến khi khách nhận hàng.
- `handlingTime`: thời gian xử lý tại kho.
- `transitTime`: thời gian vận chuyển.

Nếu có nhiều phương án giao hàng, có thể khai báo nhiều `shippingDetails` với các tổ hợp phí và thời gian khác nhau. `shippingRate.currency` phải cùng tiền tệ với Offer. Để chỉ ra giao hàng miễn phí, giá trị phí vận chuyển có thể là `0`.

Để đủ điều kiện cho phần hiển thị shipping details, `OfferShippingDetails` cần có `deliveryTime`, `shippingDestination` và `shippingRate` theo định nghĩa Google hỗ trợ. Nếu không có dữ liệu chính xác cho các trường này, không nên tạo giá trị ước đoán chỉ để vượt kiểm tra.

### 8.3. Phân biệt handling time và transit time

Ví dụ thời gian dự kiến từ lúc đặt hàng đến khi nhận hàng:

| Giai đoạn | Khoảng thời gian ví dụ |
|---|---:|
| Xử lý đơn tại kho | 0–1 ngày |
| Vận chuyển đến khách | 2–4 ngày |
| Tổng thời gian | Khoảng 2–5 ngày, tùy lịch làm việc và điều kiện |

Không cộng máy móc nếu lịch làm việc, ngày nghỉ, cutoff time hoặc khu vực giao hàng làm thay đổi thời gian thực tế. Chính sách công bố phải phản ánh cách doanh nghiệp vận hành.

## 9. Chính sách đổi trả

`MerchantReturnPolicy` mô tả nơi áp dụng chính sách, loại chính sách, thời hạn, phương thức và chi phí trả hàng.

### 9.1. Chính sách chung ở cấp Organization

Nếu cùng một chính sách áp dụng cho phần lớn hoặc tất cả sản phẩm, Google khuyến nghị khai báo `MerchantReturnPolicy` ở cấp `Organization`. Cách này giúp quản lý chính sách tập trung và tránh lặp lại markup trên mọi trang sản phẩm.

Ví dụ:

```json
{
  "@context": "https://schema.org",
  "@type": "Organization",
  "@id": "https://example.vn/#organization",
  "name": "Example Việt Nam",
  "url": "https://example.vn/",
  "hasMerchantReturnPolicy": {
    "@type": "MerchantReturnPolicy",
    "@id": "https://example.vn/chinh-sach-doi-tra/#policy",
    "applicableCountry": "VN",
    "returnPolicyCategory": "https://schema.org/MerchantReturnFiniteReturnWindow",
    "merchantReturnDays": 7,
    "returnMethod": "https://schema.org/ReturnByMail",
    "returnFees": "https://schema.org/FreeReturn"
  }
}
```

Đây chỉ là ví dụ chính sách giả định: áp dụng tại Việt Nam, cho phép trả hàng trong 7 ngày và miễn phí trả hàng. Doanh nghiệp phải dùng đúng thời hạn, phương thức và phí theo chính sách thực tế.

### 9.2. Các thuộc tính chính

| Thuộc tính | Ý nghĩa |
|---|---|
| `applicableCountry` | Mã quốc gia ISO 3166-1 alpha-2 áp dụng chính sách |
| `returnPolicyCategory` | Có thời hạn, không cho phép hoặc không giới hạn thời hạn trả |
| `merchantReturnDays` | Số ngày được trả, bắt buộc nếu dùng finite return window |
| `returnMethod` | Trả qua bưu điện, tại cửa hàng hoặc kiosk |
| `returnFees` | Miễn phí, khách tự chịu phí hoặc người bán tính phí vận chuyển trả hàng |
| `returnShippingFeesAmount` | Mức phí trả hàng nếu người bán thu khoản phí khác 0 |

Một số giá trị thường dùng:

- `MerchantReturnFiniteReturnWindow`: có số ngày trả hàng xác định.
- `MerchantReturnNotPermitted`: không chấp nhận trả hàng.
- `MerchantReturnUnlimitedWindow`: thời hạn trả không giới hạn.
- `FreeReturn`: người mua không mất phí trả hàng.
- `ReturnFeesCustomerResponsibility`: người mua tự xử lý và thanh toán phí vận chuyển trả hàng.
- `ReturnShippingFees`: người bán thu phí vận chuyển trả hàng; cần khai báo số tiền tương ứng.

Nếu `returnFees` là `FreeReturn` hoặc `ReturnFeesCustomerResponsibility`, không thêm `returnShippingFeesAmount`. Nếu người bán thu một khoản phí vận chuyển trả hàng khác 0, dùng `ReturnShippingFees` và khai báo số tiền.

### 9.3. Ngoại lệ theo sản phẩm

Chỉ dùng `hasMerchantReturnPolicy` ở cấp `Offer` khi một sản phẩm có chính sách khác chính sách chung hoặc doanh nghiệp không có chính sách tiêu chuẩn chung. Google lưu ý markup cấp sản phẩm hỗ trợ ít thuộc tính hơn cấp Organization.

Nếu khai báo cả chính sách cấp Organization và cấp Product, Google mặc định dùng chính sách ở cấp sản phẩm. Vì vậy, không nên lặp một chính sách chung lên mọi Offer nếu không có nhu cầu ghi đè.

## 10. Kết hợp Product, Offer, Review và chính sách trong JSON-LD

Một trang sản phẩm có thể chứa nhiều thực thể liên quan. `@graph` và `@id` giúp nối các thực thể bằng định danh ổn định.

### 10.1. Ví dụ Product đầy đủ

Đây là ví dụ minh họa một trang bán máy lọc không khí. Tên, SKU, giá, điểm đánh giá, số review, phí vận chuyển và chính sách đổi trả đều là dữ liệu giả định để minh họa cấu trúc.

```html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Product",
      "@id": "https://example.vn/san-pham/airpure-a300/#product",
      "name": "Máy lọc không khí AirPure A300",
      "description": "Máy lọc không khí dành cho không gian gia đình.",
      "image": [
        "https://example.vn/images/airpure-a300-front.jpg",
        "https://example.vn/images/airpure-a300-side.jpg"
      ],
      "sku": "AP-A300-WHT",
      "mpn": "A300-WHT",
      "brand": {
        "@type": "Brand",
        "name": "AirPure"
      },
      "review": {
        "@type": "Review",
        "author": {
          "@type": "Person",
          "name": "Nguyễn Minh Anh"
        },
        "datePublished": "2026-10-02",
        "reviewBody": "Máy vận hành êm trong phòng ngủ và thao tác thay bộ lọc khá đơn giản.",
        "reviewRating": {
          "@type": "Rating",
          "ratingValue": 5,
          "bestRating": 5,
          "worstRating": 1
        }
      },
      "aggregateRating": {
        "@type": "AggregateRating",
        "ratingValue": 4.6,
        "reviewCount": 127,
        "bestRating": 5,
        "worstRating": 1
      },
      "offers": {
        "@type": "Offer",
        "url": "https://example.vn/san-pham/airpure-a300/",
        "price": 3990000,
        "priceCurrency": "VND",
        "availability": "https://schema.org/InStock",
        "itemCondition": "https://schema.org/NewCondition",
        "shippingDetails": {
          "@type": "OfferShippingDetails",
          "shippingRate": {
            "@type": "MonetaryAmount",
            "value": 30000,
            "currency": "VND"
          },
          "shippingDestination": {
            "@type": "DefinedRegion",
            "addressCountry": "VN"
          },
          "deliveryTime": {
            "@type": "ShippingDeliveryTime",
            "handlingTime": {
              "@type": "QuantitativeValue",
              "minValue": 0,
              "maxValue": 1,
              "unitCode": "DAY"
            },
            "transitTime": {
              "@type": "QuantitativeValue",
              "minValue": 2,
              "maxValue": 4,
              "unitCode": "DAY"
            }
          }
        },
        "hasMerchantReturnPolicy": {
          "@id": "https://example.vn/chinh-sach-doi-tra/#policy"
        }
      }
    }
  ]
}
</script>
```

Trong ví dụ, `hasMerchantReturnPolicy` nằm trực tiếp trong `Offer`, ngang cấp với `shippingDetails`; nó tham chiếu đến node chính sách được khai báo ở trang chính sách đổi trả. Đây là cách dùng cho ngoại lệ ở cấp sản phẩm. Nếu chính sách áp dụng chung cho cửa hàng, nên khai báo `MerchantReturnPolicy` ở cấp `Organization` rồi tham chiếu bằng `@id` khi cần. Các con số và chính sách phải khớp với nội dung trang và dữ liệu vận hành.

### 10.2. Không khai báo thừa hoặc mâu thuẫn

Một trang có thể có nhiều node như Product, Organization, BreadcrumbList và Review. Cần đảm bảo:

- Các node liên quan được nối đúng bằng `@id`.
- Không tạo hai Product khác nhau cho cùng một sản phẩm mà không có lý do.
- Không khai báo hai giá hiện hành mâu thuẫn.
- Không để Product có một SKU trong khi biến thể hiển thị SKU khác.
- Không đánh dấu một review vừa thuộc sản phẩm A vừa thuộc sản phẩm B.
- Không khai báo chính sách đổi trả ở cấp sản phẩm khác với chính sách hiển thị nếu không có giải thích.

## 11. Đồng bộ dữ liệu từ hệ thống thương mại điện tử

Markup thường được tạo từ CMS, PIM, hệ thống kho, hệ thống đánh giá và dịch vụ vận chuyển. Nếu các nguồn không đồng bộ, JSON-LD nhanh chóng lỗi thời.

### 11.1. Nguồn dữ liệu đề xuất

| Trường markup | Nguồn dữ liệu nên lấy |
|---|---|
| Tên, mô tả, thương hiệu | PIM hoặc catalog sản phẩm |
| SKU, GTIN, MPN | Master product data |
| Hình ảnh | Media library hoặc CDN asset manager |
| Giá hiện hành, giá giảm | Pricing/promotion service |
| Availability | Inventory service |
| Review và rating | Review platform/database |
| Biến thể và ProductGroupID | Variant catalog/PIM |
| Phí giao và thời gian giao | Shipping rules/fulfillment service |
| Chính sách đổi trả | Policy management/CMS pháp lý |

### 11.2. Tạo JSON-LD từ một nguồn dữ liệu chuẩn

Không nên hard-code giá, tồn kho hoặc rating trực tiếp trong template nếu các giá trị thay đổi thường xuyên. Hãy tạo một view model có cấu trúc, sau đó serialize thành JSON-LD.

Pseudo-code:

```javascript
const productJsonLd = {
  "@context": "https://schema.org",
  "@type": "Product",
  name: product.name,
  image: product.images,
  sku: product.sku,
  brand: {
    "@type": "Brand",
    name: product.brandName
  },
  offers: {
    "@type": "Offer",
    url: product.canonicalUrl,
    price: pricing.currentPrice,
    priceCurrency: pricing.currency,
    availability: inventory.schemaAvailability
  }
};
```

Đây là minh họa logic, không phải đoạn triển khai hoàn chỉnh. Khi đưa dữ liệu vào script JSON-LD, phải serialize an toàn để tránh lỗi dấu ngoặc kép, ký tự đặc biệt hoặc chèn dữ liệu không tin cậy.

### 11.3. Cập nhật khi có thay đổi

Các sự kiện cần cập nhật markup:

- Giá thay đổi hoặc chương trình giảm giá bắt đầu/kết thúc.
- Hàng chuyển từ còn hàng sang hết hàng hoặc ngược lại.
- Biến thể được thêm, xóa hoặc đổi SKU.
- Sản phẩm thay ảnh, tên hoặc thương hiệu.
- Review mới làm thay đổi ratingValue/reviewCount.
- Chính sách vận chuyển hoặc đổi trả thay đổi.
- Sản phẩm ngừng kinh doanh hoặc URL được redirect.

### 11.4. Cache và dữ liệu thay đổi nhanh

Nếu HTML hoặc JSON-LD được cache ở CDN, giá và tồn kho có thể cũ hơn dữ liệu hệ thống. Cần có TTL phù hợp, purge khi cập nhật quan trọng hoặc cơ chế render động có kiểm soát. Google lưu ý Product markup tạo bằng JavaScript có thể khiến Shopping crawl ít thường xuyên và kém tin cậy hơn đối với dữ liệu thay đổi nhanh; nên đặt Product markup trong HTML ban đầu khi có thể.

## 12. Kiểm thử và triển khai

### 12.1. Rich Results Test

Dùng Rich Results Test để kiểm tra markup có lỗi cú pháp hoặc thiếu thuộc tính theo trải nghiệm mà Google hỗ trợ hay không. Công cụ có thể kiểm tra URL công khai hoặc đoạn code dán trực tiếp.

Khi kiểm tra:

1. Chọn một URL sản phẩm đại diện.
2. Chạy Product snippet hoặc Merchant listing test phù hợp.
3. Kiểm tra lỗi bắt buộc và cảnh báo khuyến nghị.
4. Mở các node Product, Offer, Review, AggregateRating và variant.
5. Sửa lỗi rồi chạy lại.

Không coi cảnh báo nào cũng là lỗi chặn. Phân biệt lỗi khiến trang không đủ điều kiện với thuộc tính khuyến nghị chưa có.

### 12.2. URL Inspection

Dùng URL Inspection trong Search Console để xác minh Google có thể truy cập trang và thấy nội dung được render:

- URL không bị robots.txt chặn.
- Không có `noindex` ngoài chủ đích.
- Trang không yêu cầu đăng nhập.
- JSON-LD có trong HTML hoặc rendered DOM mà Google đọc được.
- Hình ảnh sản phẩm có thể crawl.
- Canonical được chọn đúng.
- Nội dung giá, tồn kho và biến thể hiển thị đúng.

### 12.3. Search Console reports

Sau khi Google crawl và lập chỉ mục, theo dõi báo cáo Product snippets và Merchant listings nếu thuộc loại trải nghiệm tương ứng. Kiểm tra:

- Số mục hợp lệ và không hợp lệ.
- Lỗi tăng sau khi phát hành template mới.
- Trang mất dữ liệu có cấu trúc.
- Hiệu suất hiển thị và lượt nhấp từ rich result.
- Thay đổi theo nhóm URL hoặc template.

### 12.4. Merchant Center

Với website bán hàng, Merchant Center có thể là nơi quản lý feed, shipping settings, return policies và chẩn đoán dữ liệu sản phẩm. Structured data trên website và feed nên nhất quán về giá, availability, mã sản phẩm, hình ảnh và điều kiện bán.

### 12.5. Quy trình phát hành an toàn

1. Thử trên một số trang sản phẩm đại diện.
2. Kiểm tra sản phẩm có một offer, nhiều offer, biến thể và sản phẩm hết hàng.
3. Kiểm tra giá khuyến mãi và ngày hết hạn.
4. Kiểm tra review/rating hiển thị và dữ liệu tổng hợp.
5. Kiểm tra chính sách vận chuyển/đổi trả chung và ngoại lệ.
6. Chạy Rich Results Test và URL Inspection.
7. Mở rộng theo template sau khi mẫu thử đạt.
8. Theo dõi báo cáo Search Console và Merchant Center.

## 13. Các lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Merchant listing thiếu Offer | Dùng AggregateOffer hoặc không có Offer | Dùng Offer cho người bán trực tiếp và cung cấp giá hiện hành |
| Giá trong kết quả khác trang | JSON-LD cũ, cache hoặc giá member-only | Đồng bộ pricing, điều kiện mua và purge cache |
| Tiền tệ không rõ | Thiếu priceCurrency hoặc dùng mã sai | Dùng mã ISO 4217 ba chữ cái |
| Sản phẩm hết hàng vẫn báo InStock | Inventory chưa đồng bộ | Cập nhật availability từ nguồn tồn kho |
| Rating không hợp lệ | Thiếu ratingValue/count hoặc sai thang điểm | Kiểm tra AggregateRating và số liệu gốc |
| Review không hiển thị | Review không hiển thị cho người dùng hoặc không đúng sản phẩm | Đảm bảo review thật, cụ thể và nhìn thấy được |
| Biến thể bị gộp sai | SKU hoặc productGroupID trùng | Cấp ID duy nhất và khai báo variesBy chính xác |
| URL variant không chọn đúng biến thể | Query/path không preselect màu/kích thước | Làm URL mở trực tiếp với đúng ảnh, giá, tồn kho |
| Shipping details sai vùng | addressCountry hoặc cache region không đúng | Đối chiếu vùng giao hàng và cấu hình shipping |
| Đổi trả hiển thị sai | Product-level override không đúng chính sách chung | Kiểm tra Organization và Offer policy precedence |
| Rich result biến mất sau deploy | Template mới thiếu markup hoặc lỗi JSON | So sánh template cũ/mới, URL Inspection và report |
| Hình ảnh không xuất hiện | URL ảnh bị chặn hoặc không đại diện sản phẩm | Kiểm tra crawlability, status và ảnh theo biến thể |

### 13.1. Lỗi sai dữ liệu khác lỗi cú pháp

Rich Results Test có thể xác nhận cấu trúc đọc được nhưng không thể bảo đảm giá, rating hoặc chính sách là đúng sự thật. Cần kiểm tra cả:

- Tính hợp lệ cú pháp JSON-LD.
- Đúng loại schema và thuộc tính.
- Giá trị khớp nội dung trang.
- Dữ liệu có nguồn gốc và được cập nhật.
- Nội dung không bị ẩn hoặc gây hiểu nhầm.

### 13.2. Manual action và ranking

Vi phạm chính sách structured data có thể khiến trang mất quyền hiển thị rich result hoặc nhận manual action liên quan dữ liệu có cấu trúc. Điều đó không đồng nghĩa mọi trang bị giảm thứ hạng web search. Cần xem Manual Actions report và xử lý đúng nguyên nhân.

## 14. Quy trình audit dữ liệu sản phẩm theo template

### Bước 1: Chọn nhóm trang

Chọn các template: sản phẩm đơn, sản phẩm có nhiều offer, sản phẩm có biến thể, trang đánh giá biên tập và trang sản phẩm hết hàng.

### Bước 2: Kiểm tra nội dung hiển thị

Ghi tên, ảnh, giá, tiền tệ, tồn kho, đánh giá, biến thể, phí vận chuyển và đổi trả. Xác định trường nào có nguồn dữ liệu và tần suất cập nhật.

### Bước 3: Kiểm tra graph và quan hệ

Kiểm tra `@type`, `@id`, `ProductGroup`, `hasVariant`, `isVariantOf`, `Offer`, `Review`, `AggregateRating` và các policy node.

### Bước 4: So sánh markup với hệ thống nguồn

Đối chiếu PIM, pricing, inventory, review database, shipping rules và return policy. Không chỉ so với HTML nếu HTML cũng được tạo từ nguồn sai.

### Bước 5: Kiểm tra các trạng thái biên

- Sản phẩm còn hàng và hết hàng.
- Giá thường và giá khuyến mãi.
- Giá thành viên và giá công khai.
- Biến thể có giá khác nhau.
- Biến thể không còn bán.
- Giao hàng miễn phí và có phí.
- Chính sách đổi trả chung và ngoại lệ.

### Bước 6: Kiểm thử bằng Google tools

Chạy Rich Results Test, URL Inspection, theo dõi báo cáo Search Console và Merchant Center diagnostics.

### Bước 7: Ưu tiên sửa lỗi

Ưu tiên sai giá, sai tồn kho, sai sản phẩm/biến thể, review giả hoặc chính sách giao dịch sai trước lỗi thuộc tính bổ sung ít ảnh hưởng.

### Bước 8: Theo dõi sau phát hành

Theo dõi valid items, invalid items, cảnh báo, hiển thị, lượt nhấp và độ nhất quán dữ liệu sau các lần cập nhật catalog.

## 15. Ví dụ thực tế: cửa hàng có sản phẩm nhiều màu và kích thước

Một cửa hàng bán áo khoác có ba màu: đen, xanh và xám; mỗi màu có các size S, M và L. Giá một số size khác nhau và tồn kho thay đổi theo từng màu/size. Website dùng một trang sản phẩm với bộ chọn biến thể và URL query để chọn trước.

**Yêu cầu phân tích:**

1. Xác định thực thể cha và các Product con.
2. Chọn thuộc tính `variesBy`.
3. Cấp ID nhóm và ID riêng từng biến thể.
4. Đảm bảo URL có thể chọn trước đúng biến thể.
5. Đặt giá và availability cho từng Offer.
6. Chọn canonical URL cho mô hình một trang.
7. Kiểm tra ảnh, rating và chính sách giao hàng/đổi trả.

**Gợi ý tự đối chiếu:**

- Dùng ProductGroup cho áo khoác chung.
- `variesBy` có thể gồm color và size.
- `productGroupID` là ID cha; mỗi Product con có SKU riêng.
- Mỗi URL variant cần mở trực tiếp và chọn đúng màu/size, ảnh, giá và tồn kho.
- Với một trang, canonical của ProductGroup thường là URL gốc chưa chọn variant.
- Giá và availability nằm ở Offer của từng variant khi chúng khác nhau.
- Review tổng hợp chỉ dùng nếu rating thực sự đại diện cho nhóm hoặc sản phẩm theo cách hiển thị rõ.
- Shipping/return chung có thể khai báo ở Organization; ngoại lệ từng variant/product dùng policy cấp Offer nếu cần.

## 16. Bài tập tự kiểm tra

Một cửa hàng trực tuyến có trang bán máy lọc không khí với dữ liệu sau:

| Trường | Dữ liệu hiển thị |
|---|---|
| Tên | AirPure A300 màu trắng |
| SKU | AP-A300-WHT |
| Giá niêm yết | 4.490.000 VND |
| Giá khuyến mãi | 3.990.000 VND |
| Thời hạn ưu đãi | 01/12/2026 đến 31/12/2026 |
| Availability | Còn hàng |
| Rating trung bình | 4,6/5 |
| Số review | 127 |
| Phí giao hàng tiêu chuẩn | 30.000 VND đến Việt Nam |
| Thời gian giao dự kiến | 2–5 ngày |
| Đổi trả | Trong 7 ngày, miễn phí trả hàng qua bưu điện |

Website có thêm một biến thể màu đen với SKU `AP-A300-BLK`, giá 4.090.000 VND và đang hết hàng. Hai màu được chọn trên cùng một URL gốc thông qua query parameter.

**Yêu cầu:**

1. Chọn Product snippet hay Merchant listing hoặc cả hai loại dữ liệu phù hợp.
2. Xác định ProductGroup, Product và Offer cho hai màu.
3. Mô tả giá giảm và giá niêm yết bằng cấu trúc phù hợp.
4. Xác định cách khai báo AggregateRating.
5. Chọn cách mô tả chính sách vận chuyển và đổi trả chung.
6. Nêu cách kiểm thử và các lỗi có thể xảy ra.

**Gợi ý tự đối chiếu:**

- Vì website trực tiếp bán sản phẩm, cần Product với Offer để đủ điều kiện Merchant listing; trang cũng có thể đủ điều kiện Product snippet nếu đáp ứng yêu cầu tương ứng.
- ProductGroup mô tả nhóm AirPure A300; `variesBy` dùng `color`; mỗi biến thể có SKU riêng và Offer riêng.
- Offer màu trắng có giá hiện hành 3.990.000 VND; giá 4.490.000 VND được mô tả là StrikethroughPrice, cùng thời hạn ưu đãi.
- Offer màu đen có giá 4.090.000 VND và availability OutOfStock.
- AggregateRating dùng ratingValue 4.6 và reviewCount 127 nếu đó là dữ liệu thật, hiển thị trên trang và thuộc đúng sản phẩm/nhóm.
- Chính sách giao hàng/đổi trả tiêu chuẩn có thể đặt ở Organization bằng ShippingService và MerchantReturnPolicy. Nếu sản phẩm có ngoại lệ, khai báo cấp Offer.
- URL có query phải preselect đúng màu, ảnh, giá và tồn kho. Với mô hình một trang, dùng canonical URL gốc cho ProductGroup.
- Kiểm tra Rich Results Test, URL Inspection, Search Console và Merchant Center; so sánh dữ liệu JSON-LD với nội dung và nguồn PIM/pricing/inventory.

### Câu hỏi củng cố

**Câu 1.** Product snippet và Merchant listing khác nhau ở điểm nào?

**Gợi ý trả lời:** Product snippet có thể hiển thị giá, đánh giá và availability cho trang sản phẩm/đánh giá phù hợp. Merchant listing tập trung thông tin giao dịch và yêu cầu người bán trực tiếp với Offer, giá và các thuộc tính liên quan.

**Câu 2.** Có thể dùng AggregateOffer cho Merchant listing của cửa hàng không?

**Gợi ý trả lời:** Không. Merchant listing yêu cầu Offer vì người bán phải là bên trực tiếp bán sản phẩm. AggregateOffer có thể phù hợp với Product snippet trong trường hợp tổng hợp nhiều offer.

**Câu 3.** AggregateRating cần những dữ liệu chính nào?

**Gợi ý trả lời:** ratingValue và ít nhất một trong ratingCount hoặc reviewCount. Nếu dùng thang điểm không phải mặc định 1–5, cần chỉ rõ bestRating và worstRating.

**Câu 4.** Vì sao không nên đặt chính sách vận chuyển chung trong từng Offer?

**Gợi ý trả lời:** Chính sách tiêu chuẩn nên được mô tả tập trung ở Organization bằng ShippingService. OfferShippingDetails dành cho ngoại lệ theo sản phẩm hoặc khi không có chính sách chung.

**Câu 5.** Vì sao một ProductGroup cần ID riêng và mỗi variant cũng cần ID riêng?

**Gợi ý trả lời:** ID nhóm giúp xác định quan hệ cha; SKU/GTIN riêng giúp phân biệt từng biến thể để giá, ảnh, tồn kho và URL không bị gán nhầm.

**Câu 6.** Rich Results Test báo hợp lệ có bảo đảm Google hiển thị sao và giá không?

**Gợi ý trả lời:** Không. Test chỉ xác nhận một số yêu cầu kỹ thuật và eligibility. Google vẫn quyết định hiển thị theo truy vấn, vị trí, thiết bị, chính sách và chất lượng nội dung.

## 17. Checklist triển khai

### Product và Offer

- [ ] Trang tập trung vào một sản phẩm hoặc nhóm biến thể rõ ràng.
- [ ] `name` và `image` chính xác.
- [ ] SKU/GTIN/MPN là định danh thật và nhất quán.
- [ ] Offer dùng giá đang áp dụng và đúng tiền tệ.
- [ ] Availability phản ánh tồn kho hiện tại.
- [ ] ItemCondition đúng tình trạng sản phẩm.
- [ ] Giá khuyến mãi và giá gạch ngang được đánh dấu đúng.
- [ ] Thời hạn ưu đãi không nằm trong quá khứ.
- [ ] Merchant listing dùng Offer, không dùng AggregateOffer.

### Review và AggregateRating

- [ ] Review gắn với sản phẩm cụ thể.
- [ ] Tác giả có tên hợp lệ.
- [ ] Review và rating hiển thị cho người dùng.
- [ ] RatingValue và số lượng review/rating đúng dữ liệu nguồn.
- [ ] Thang điểm được mô tả chính xác.
- [ ] Không tổng hợp rating từ website khác.
- [ ] Không có review giả hoặc review khuyến khích không công bố.
- [ ] Không dùng rating của cửa hàng để giả làm rating sản phẩm.

### ProductGroup và biến thể

- [ ] ProductGroup có productGroupID duy nhất.
- [ ] `variesBy` mô tả đúng thuộc tính khác nhau.
- [ ] Mỗi variant có SKU/GTIN riêng.
- [ ] Mỗi variant có tên, ảnh, giá và availability đúng.
- [ ] URL có thể preselect biến thể trực tiếp.
- [ ] Canonical đúng với mô hình một trang hoặc nhiều trang.
- [ ] Markup mỗi trang variant đủ thông tin cần thiết.

### Giao hàng và đổi trả

- [ ] Chính sách giao hàng chung nằm ở Organization khi áp dụng toàn doanh nghiệp.
- [ ] OfferShippingDetails chỉ dùng cho ngoại lệ hoặc trường hợp phù hợp.
- [ ] Vùng giao hàng và phí vận chuyển chính xác.
- [ ] Handling time và transit time không bị nhầm.
- [ ] Chính sách đổi trả chung nằm ở Organization khi áp dụng toàn doanh nghiệp.
- [ ] MerchantReturnPolicy cấp Offer chỉ dùng để ghi đè khi có ngoại lệ.
- [ ] Số ngày, phương thức và phí trả hàng khớp chính sách công bố.

### Kiểm thử và bảo trì

- [ ] JSON-LD hợp lệ và không có lỗi cú pháp.
- [ ] Rich Results Test không có lỗi bắt buộc.
- [ ] URL Inspection xác nhận Google truy cập được nội dung.
- [ ] Giá, rating, stock và policy khớp trang hiển thị.
- [ ] Search Console được theo dõi sau khi lập chỉ mục.
- [ ] Merchant Center feed và website đồng bộ.
- [ ] Có quy trình cập nhật markup khi dữ liệu sản phẩm thay đổi.

## 18. Nguồn tham khảo

- **Google Search Central – Product snippets:** https://developers.google.com/search/docs/appearance/structured-data/product-snippet — thuộc tính Product, Offer, Review và AggregateRating cho Product snippets.
- **Google Search Central – Merchant listings:** https://developers.google.com/search/docs/appearance/structured-data/merchant-listing — yêu cầu Product, Offer, giá, availability, shipping và return information cho Merchant listings.
- **Google Search Central – Product variants:** https://developers.google.com/search/docs/appearance/structured-data/product-variants — ProductGroup, hasVariant, variesBy, productGroupID và URL biến thể.
- **Google Search Central – Review snippets:** https://developers.google.com/search/docs/appearance/structured-data/review-snippet — Review, AggregateRating và chính sách review.
- **Google Search Central – Merchant shipping policy:** https://developers.google.com/search/docs/appearance/structured-data/shipping-policy — ShippingService ở cấp Organization và ngoại lệ OfferShippingDetails.
- **Google Search Central – Organization structured data:** https://developers.google.com/search/docs/appearance/structured-data/organization — thông tin doanh nghiệp và chính sách giao hàng/đổi trả ở cấp Organization.
- **Google Search Central – General structured data guidelines:** https://developers.google.com/search/docs/appearance/structured-data/sd-policies — yêu cầu chung về tính chính xác, nội dung hiển thị, tính liên quan và truy cập.
- **Schema.org – Product:** https://schema.org/Product — định nghĩa kiểu Product và các thuộc tính.
- **Schema.org – ProductGroup:** https://schema.org/ProductGroup — định nghĩa nhóm sản phẩm và quan hệ biến thể.
- **Schema.org – Offer:** https://schema.org/Offer — định nghĩa đề nghị bán.
- **Google Search Central – Structured data documentation updates:** https://developers.google.com/search/updates — theo dõi thay đổi về thuộc tính và điều kiện rich results.

Tài liệu Google Search Central xác định các yêu cầu để đủ điều kiện cho trải nghiệm tìm kiếm của Google; Schema.org mô tả từ vựng dữ liệu có cấu trúc rộng hơn. Không phải mọi thuộc tính Schema.org đều được Google dùng cho rich results. Hãy ưu tiên tài liệu của đúng tính năng và kiểm tra lại khi Google cập nhật yêu cầu.

## Kết luận

Dữ liệu có cấu trúc sản phẩm cần mô tả đúng thực thể, giao dịch và điều kiện mà người mua nhìn thấy. Product và Offer mô tả sản phẩm cùng giá/tồn kho; Review và AggregateRating mô tả đánh giá thật; ProductGroup gom các biến thể có định danh và URL rõ; ShippingService và MerchantReturnPolicy mô tả chính sách chung ở cấp Organization, còn OfferShippingDetails hoặc chính sách cấp Offer dùng cho ngoại lệ theo sản phẩm. Hãy đồng bộ dữ liệu từ PIM, pricing, inventory, review và policy systems, kiểm tra bằng Rich Results Test và URL Inspection, rồi theo dõi Search Console/Merchant Center sau phát hành. Markup hợp lệ giúp trang đủ điều kiện cho một số trải nghiệm phong phú, nhưng không bảo đảm Google sẽ hiển thị chúng.
