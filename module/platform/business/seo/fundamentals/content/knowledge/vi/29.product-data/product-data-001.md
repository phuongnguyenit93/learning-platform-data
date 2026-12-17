# Đồng bộ thông tin giá, tồn kho, structured data và nguồn cấp dữ liệu

Trong chương **Dữ liệu sản phẩm**, bài học này hướng dẫn thiết kế quy trình đồng bộ dữ liệu sản phẩm giữa hệ thống thương mại điện tử, trang chi tiết sản phẩm, dữ liệu có cấu trúc và nguồn cấp dữ liệu gửi đến Google Merchant Center. Trọng tâm là thông tin thay đổi thường xuyên như giá, giá khuyến mãi, tình trạng còn hàng, biến thể và URL đích.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Với SEO thương mại điện tử, dữ liệu sản phẩm phải nhất quán ở mọi nơi người mua và công cụ tìm kiếm nhìn thấy. Nếu trang hiển thị một mức giá, JSON-LD mô tả mức khác và Merchant Center nhận mức thứ ba, website có thể gây hiểu nhầm cho người mua, tạo lỗi dữ liệu và làm mất điều kiện hiển thị sản phẩm.

Sau bài học, bạn có thể:

- Xác định nguồn dữ liệu chuẩn và quyền sở hữu từng trường sản phẩm.
- Phân biệt product, variant, offer, SKU, GTIN và item group.
- Đồng bộ giá thường, giá khuyến mãi, tiền tệ và thời hạn ưu đãi.
- Chuyển tồn kho nội bộ thành trạng thái availability đúng với khả năng đặt mua.
- Ánh xạ dữ liệu sang Product/Offer structured data và Merchant Center feed.
- Chọn cách cập nhật bằng Merchant API, scheduled fetch, upload hoặc supplemental data source.
- Thiết kế pipeline có version, retry, idempotency và đối soát.
- Phát hiện sai lệch giữa feed, structured data, trang sản phẩm và checkout.
- Theo dõi lỗi xử lý nguồn dữ liệu, item disapproval, độ trễ và độ phủ sản phẩm.
- Xây dựng quy trình kiểm thử khi giá, tồn kho, biến thể hoặc thị trường thay đổi.

## 1. Vì sao đồng bộ dữ liệu sản phẩm quan trọng?

Một sản phẩm có thể được mô tả ở nhiều hệ thống:

- PIM hoặc catalog quản lý tên, mô tả, thương hiệu, thuộc tính và định danh.
- Pricing service quản lý giá bán, giá khuyến mãi và điều kiện áp dụng.
- Inventory/warehouse service quản lý số lượng tồn, hàng đã giữ chỗ và khả năng bán.
- Website render giá, tồn kho, hình ảnh và lựa chọn biến thể.
- JSON-LD mô tả Product và Offer trong HTML.
- Merchant Center nhận dữ liệu từ feed, API hoặc website crawl.
- Hệ thống thanh toán và checkout tính số tiền cuối cùng người mua phải trả.

Nếu các hệ thống cập nhật không đồng thời hoặc dùng quy tắc khác nhau, dữ liệu có thể lệch:

| Dấu hiệu | Nguyên nhân có thể | Hậu quả |
|---|---|---|
| Feed báo còn hàng, trang báo hết hàng | Inventory feed cũ | Quảng bá sản phẩm không thể mua |
| Feed có giá khuyến mãi nhưng trang đã hết ưu đãi | Sale schedule chưa đồng bộ | Sai giá và nguy cơ item disapproval |
| JSON-LD dùng giá thường, trang hiển thị giá sale | Markup không lấy cùng nguồn pricing | Google đọc sai giá đang áp dụng |
| Biến thể màu đen dùng SKU của màu trắng | Dùng chung ID cho variant | Google và hệ thống catalog nhầm sản phẩm |
| Checkout có giá khác trang sản phẩm | Phí/điều kiện được áp dụng muộn hoặc cache cũ | Mất niềm tin và giảm chuyển đổi |
| Feed không còn sản phẩm đã ngừng bán | Không có quy trình retire item | Sản phẩm cũ tiếp tục xuất hiện |

Mục tiêu là bảo đảm một trạng thái sản phẩm có thẩm quyền được chuyển nhất quán đến mọi kênh. Không nên sửa riêng feed để che lỗi dữ liệu trong website hoặc sửa markup bằng một mức giá hard-code.

## 2. Xây dựng nguồn dữ liệu chuẩn

### 2.1. Không có nghĩa mọi trường đều phải lấy từ một hệ thống

Một cửa hàng có thể dùng nhiều hệ thống chuyên biệt. Điều quan trọng là xác định rõ hệ thống nào có quyền quyết định cuối cùng cho từng thuộc tính.

| Nhóm dữ liệu | Nguồn có thẩm quyền thường gặp | Ví dụ trường |
|---|---|---|
| Thông tin catalog | PIM/product master | Tên, mô tả, thương hiệu, category, chất liệu |
| Định danh | ERP/PIM/product master | SKU, GTIN, MPN, variant ID |
| Giá | Pricing service/ERP | Giá thường, giá sale, currency, thời gian hiệu lực |
| Tồn kho | Inventory/OMS/WMS | On-hand, reserved, safety stock, available-to-sell |
| Nội dung trang | CMS/PIM | Title, description, thông số, nội dung biên tập |
| Hình ảnh | DAM/media service | Image URL, crop, alt text, bản quyền |
| Vận chuyển | Fulfillment/shipping service | Phí, vùng giao, thời gian xử lý/vận chuyển |
| Đổi trả | Policy/CMS | Thời hạn, điều kiện, phí và phương thức |

Ví dụ: PIM là nguồn chuẩn của tên sản phẩm, nhưng không phải nguồn chuẩn của giá bán trong ngày. Pricing service mới quyết định giá hiện hành. Inventory service mới quyết định sản phẩm có thể bán ngay hay phải đặt trước.

### 2.2. Lập data contract

Data contract xác định trường nào tồn tại, kiểu dữ liệu, đơn vị, quy tắc kiểm tra, nguồn sở hữu và cách xử lý khi thiếu.

Ví dụ một bản ghi variant:

~~~json
{
  "product_id": "AIRPURE-A300",
  "variant_id": "AIRPURE-A300-WHT",
  "item_group_id": "AIRPURE-A300",
  "sku": "AP-A300-WHT",
  "gtin": "8938501234567",
  "brand": "AirPure",
  "title": "Máy lọc không khí AirPure A300 màu trắng",
  "canonical_url": "https://shop.example.vn/may-loc-airpure-a300/trang/",
  "image_url": "https://cdn.example.vn/products/ap-a300-white.jpg",
  "currency": "VND",
  "price": 4490000,
  "sale_price": 3990000,
  "sale_start": "2026-12-01T00:00:00+07:00",
  "sale_end": "2026-12-31T23:59:59+07:00",
  "availability": "in_stock",
  "inventory_version": 1842,
  "updated_at": "2026-12-15T09:30:00+07:00"
}
~~~

Đây là ví dụ minh họa. Trong triển khai thực tế, cần xác định trường bắt buộc, nullability, timezone, precision và quy tắc version phù hợp với hệ thống.

### 2.3. Định nghĩa quyền sở hữu theo trường

Không để hai hệ thống cùng tự quyết định một trường mà không có quy tắc ưu tiên.

Ví dụ:

- PIM quản lý tên chuẩn và mô tả sản phẩm.
- Pricing service quản lý giá công khai và thời gian khuyến mãi.
- Inventory service quản lý available-to-sell.
- Website và feed chỉ tiêu thụ trạng thái đã được hợp nhất.
- Structured data được sinh từ cùng product view model với trang sản phẩm.

Nếu có dữ liệu bổ sung từ Merchant Center, cần biết đó là enrichment hay override. Không để supplemental source ghi đè giá hoặc availability nếu không có lý do nghiệp vụ rõ ràng.

### 2.4. Một ID ổn định cho từng mặt hàng được bán

Phân biệt:

- Product: dòng sản phẩm chung, ví dụ AirPure A300.
- Variant: phiên bản có thể mua cụ thể, ví dụ màu trắng hoặc màu đen.
- SKU: mã nội bộ của merchant cho một mặt hàng.
- GTIN: mã định danh thương mại toàn cầu do chủ thể có thẩm quyền cấp.
- MPN: mã sản phẩm của nhà sản xuất.
- Item group ID: mã nhóm dùng để liên kết các biến thể.

Mỗi variant cần một ID riêng trong feed. Các variant của cùng nhóm dùng chung item_group_id nhưng có id/SKU riêng. ID nên ổn định qua các lần cập nhật; không tạo ID mới mỗi lần thay đổi giá hoặc tồn kho.

Không tự tạo GTIN để lấp trường. Nếu sản phẩm thực sự không có định danh do nhà sản xuất cấp, hãy xử lý thuộc tính identifier_exists theo hướng dẫn Merchant Center thay vì bịa GTIN.

## 3. Mô hình dữ liệu giá

Giá cần được mô tả rõ theo thị trường, loại khách hàng và thời gian áp dụng.

### 3.1. Các loại giá

| Loại | Ý nghĩa | Nơi dùng |
|---|---|---|
| Regular/base price | Giá thường trước khuyến mãi | Giá gốc trong feed và trang |
| Active/current price | Giá người mua phải trả ở thời điểm hiện tại | Trang, Offer và feed |
| Sale price | Giá khuyến mãi công khai trong thời gian xác định | sale_price và structured data tương ứng |
| Member price | Giá dành cho một cấp thành viên | Loyalty program/member pricing |
| Unit price | Giá theo đơn vị đo, ví dụ giá mỗi kg/lít | Sản phẩm bán theo trọng lượng/thể tích |
| Checkout price | Giá cuối cùng sau khi áp dụng điều kiện mua, phí và thuế theo thị trường | Checkout/order summary |

Không đưa giá thành viên vào trường giá công khai nếu người mua thông thường không thể mua ở mức đó. Điều kiện hội viên phải hiển thị rõ và được mô tả bằng cơ chế phù hợp.

### 3.2. Định dạng giá trong feed

Merchant Center yêu cầu giá theo số và mã tiền tệ ISO 4217, ví dụ:

~~~text
4490000 VND
39.99 USD
129.90 EUR
~~~

Không dùng dấu phân cách hàng nghìn hoặc ký hiệu tiền tệ trong giá trị dữ liệu:

~~~text
Không nên: 4.490.000 ₫
Nên:      4490000 VND
~~~

Giá phải hợp lệ với currency và target country. Không làm tròn tùy tiện gây khác biệt so với giá người mua thực sự phải thanh toán.

### 3.3. Giá khuyến mãi

Khi có khuyến mãi, cần lưu:

- Giá thường.
- Giá khuyến mãi.
- Thời điểm bắt đầu.
- Thời điểm kết thúc.
- Thị trường và tiền tệ áp dụng.
- Điều kiện áp dụng, ví dụ công khai, mã coupon hoặc thành viên.

Ví dụ feed:

~~~text
id: AP-A300-WHT
price: 4490000 VND
sale_price: 3990000 VND
sale_price_effective_date: 2026-12-01T00:00+0700/2026-12-31T23:59+0700
~~~

sale_price_effective_date dùng khoảng thời gian theo ISO 8601, phân tách thời điểm bắt đầu và kết thúc bằng dấu gạch chéo. Nếu không cung cấp khoảng thời gian, sale_price có thể được xem là có hiệu lực trong suốt thời gian được gửi lên data source.

Khi khuyến mãi kết thúc:

1. Pricing service chuyển active price về giá thường.
2. Website bỏ giá sale và hiển thị giá hiện hành.
3. JSON-LD cập nhật active price và loại bỏ giá gạch ngang đã hết hạn.
4. Feed xóa sale_price và sale_price_effective_date khỏi bản ghi.
5. Cache trang sản phẩm và API được làm mới.
6. Kiểm tra Merchant Center đã nhận trạng thái mới.

Không giữ sale_price cũ sau ngày hết hạn chỉ vì job cập nhật bị lỗi.

### 3.4. Giá có điều kiện

Một số giá chỉ áp dụng khi:

- Có mã khuyến mãi.
- Đăng nhập tài khoản thành viên.
- Mua số lượng tối thiểu.
- Mua theo gói/subscription.
- Mua tại một thị trường hoặc kênh nhất định.

Không dùng sale_price như giá chung nếu khách hàng phải nhập mã hoặc đáp ứng điều kiện đặc biệt. Hãy dùng cơ chế promotion hoặc loyalty tương ứng và hiển thị điều kiện cho người dùng.

### 3.5. Giá theo thị trường và tiền tệ

Nếu một sản phẩm được bán bằng nhiều tiền tệ, cần quản lý riêng theo thị trường. Google khuyến nghị có URL riêng cho từng currency khi cung cấp sản phẩm với nhiều đơn vị tiền tệ.

Ví dụ:

~~~text
/en-us/products/airpure-a300/  -> 399.00 USD
/en-gb/products/airpure-a300/  -> 319.00 GBP
/vi-vn/products/airpure-a300/ -> 4.490.000 VND
~~~

Mỗi URL cần hiển thị đúng giá/tiền tệ cho người dùng và markup/feed của target market tương ứng. Không để cùng URL thay đổi giá chỉ dựa vào IP hoặc browser mà không có cơ chế rõ ràng; điều này gây khó khăn cho xác minh dữ liệu.

## 4. Mô hình tồn kho và availability

Inventory quantity trong kho không đồng nghĩa số lượng có thể bán ngay.

### 4.1. Tính available-to-sell

Một quy tắc nội bộ phổ biến:

~~~text
available_to_sell =
    max(0, on_hand - reserved - safety_stock)
~~~

Trong đó:

- on_hand: số lượng đang ghi nhận trong kho.
- reserved: số lượng đã giữ cho đơn hàng hoặc giao dịch đang xử lý.
- safety_stock: lượng dự phòng không muốn bán vượt quá.

Đây là mô hình ví dụ; doanh nghiệp cần tính thêm hàng đang chuyển kho, đơn chưa thanh toán, hàng lỗi, vị trí kho và quy tắc phân bổ theo thị trường.

Không gửi số lượng tồn thô cho Google nếu feed chỉ cần trạng thái availability. Quan trọng là sản phẩm có thể đặt mua theo điều kiện hiển thị hay không.

### 4.2. Ánh xạ trạng thái

| Trạng thái nội bộ | Merchant Center availability | Schema.org availability | Điều kiện |
|---|---|---|---|
| Có thể giao/bán ngay | in_stock | InStock | Người mua có thể đặt hàng ở giá công khai |
| Không còn hàng và không nhận đơn | out_of_stock | OutOfStock | Không thể mua hoặc đặt hàng |
| Nhận đặt trước trước ngày phát hành | preorder | PreOrder | Cho phép đặt hàng trước và có thông tin ngày phát hành phù hợp |
| Hết hàng nhưng vẫn nhận đơn chờ hàng | backorder | BackOrder | Người mua có thể đặt hàng, có thời gian chờ |
| Ngừng kinh doanh | Tùy chính sách retire/remove item | Discontinued | Sản phẩm đã ngừng bán, không nhận đơn |

Không đánh dấu InStock chỉ vì hệ thống vẫn có một bản ghi SKU. Availability phải phản ánh khả năng đặt mua thực tế.

### 4.3. Phân biệt out of stock, preorder và backorder

- Out of stock: khách không thể đặt mua ở thời điểm hiện tại.
- Preorder: khách có thể đặt trước sản phẩm chưa phát hành hoặc chưa mở bán chính thức.
- Backorder: sản phẩm hiện không có sẵn nhưng người bán vẫn nhận đơn và giao sau khi có hàng.

Nếu website hiển thị “Hết hàng” và nút mua bị vô hiệu hóa, không khai báo preorder hoặc backorder. Nếu website vẫn nhận đơn, cần thể hiện rõ thời gian giao dự kiến và điều kiện.

### 4.4. Tồn kho theo variant

Không dùng một availability chung cho mọi biến thể nếu từng size/màu có tồn kho khác nhau.

Ví dụ:

| Variant | SKU | Available-to-sell | Availability |
|---|---|---:|---|
| Áo màu đen size S | COAT-BLK-S | 12 | InStock |
| Áo màu đen size M | COAT-BLK-M | 0 | OutOfStock |
| Áo màu xanh size S | COAT-BLU-S | 0, nhận đơn chờ | BackOrder |

Trang variant, Offer, feed item và checkout phải cùng xác định đúng biến thể. Không để trang cha hiển thị còn hàng trong khi mọi lựa chọn thực tế đều không thể mua.

### 4.5. Tồn kho nhiều kho và nhiều vùng giao hàng

Một sản phẩm có thể còn hàng tại kho A nhưng không thể giao đến vùng B. Availability cần dựa trên khả năng fulfillment của thị trường/địa chỉ mục tiêu, không chỉ tổng số lượng trong toàn hệ thống.

Nếu cùng một SKU có trạng thái khác nhau theo thị trường:

- Xác định target country và fulfillment region.
- Ánh xạ availability theo điều kiện người mua ở thị trường đó.
- Giữ giá, shipping và tồn kho cùng ngữ cảnh.
- Không phát một trạng thái “InStock” chung nếu nhiều khu vực mục tiêu không thể đặt mua.

## 5. Ánh xạ dữ liệu sang Product/Offer structured data

Structured data mô tả sản phẩm trực tiếp trên landing page. Feed là nguồn dữ liệu riêng được gửi đến Merchant Center. Hai nguồn có thể được Google dùng để kiểm tra chéo và cần nhất quán.

### 5.1. Mapping các trường cốt lõi

| Product data model | Schema.org | Merchant Center feed |
|---|---|---|
| variant_id | Product.@id hoặc định danh ứng dụng | id |
| item_group_id | ProductGroup.productGroupID | item_group_id |
| title | Product.name | title |
| description | Product.description | description |
| brand | Product.brand.name | brand |
| sku | Product.sku | Không có attribute sku riêng; thường dùng SKU ổn định làm id. Chỉ dùng mpn cho mã do nhà sản xuất cấp |
| gtin | Product.gtin8/gtin12/gtin13/gtin14 | gtin |
| canonical_url | Product.url/Offer.url | link |
| image_url | Product.image | image_link |
| active_price | Offer.price + priceCurrency | price |
| sale_price | Offer.price là giá sale đang áp dụng; priceSpecification có priceType=StrikethroughPrice mô tả giá thường bị gạch ngang | sale_price |
| availability | Offer.availability | availability |
| condition | Offer.itemCondition | condition |
| color/size | Product.color/Product.size | color/size |

Mapping cần được điều chỉnh theo yêu cầu cụ thể của loại sản phẩm và thị trường. Không giả định mọi trường trong PIM đều có thuộc tính feed hoặc schema tương đương một-một.

### 5.2. Ví dụ Product/Offer JSON-LD

~~~html
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@type": "Product",
  "@id": "https://shop.example.vn/may-loc-airpure-a300/trang/#product",
  "name": "Máy lọc không khí AirPure A300 màu trắng",
  "image": [
    "https://cdn.example.vn/products/ap-a300-white-front.jpg"
  ],
  "sku": "AP-A300-WHT",
  "gtin13": "8938501234567",
  "brand": {
    "@type": "Brand",
    "name": "AirPure"
  },
  "offers": {
    "@type": "Offer",
    "url": "https://shop.example.vn/may-loc-airpure-a300/trang/",
    "price": 3990000,
    "priceCurrency": "VND",
    "priceSpecification": {
      "@type": "UnitPriceSpecification",
      "priceType": "https://schema.org/StrikethroughPrice",
      "price": 4490000,
      "priceCurrency": "VND"
    },
    "availability": "https://schema.org/InStock",
    "itemCondition": "https://schema.org/NewCondition"
  }
}
</script>
~~~

Đây là ví dụ minh họa. Giá, SKU, GTIN, URL và availability phải lấy từ trạng thái sản phẩm thật. Không copy giá ví dụ vào trang thật.

### 5.3. Markup phải khớp giá người mua nhìn thấy

- Giá active trong Offer phải là giá hiện hành.
- Nếu có sale price, mô tả giá sale và giá gạch ngang đúng loại.
- Tiền tệ phải khớp với trang và thị trường.
- Availability phải khớp nút mua và điều kiện checkout.
- Structured data phải có trong HTML mà Google có thể đọc.
- Nếu có nhiều variant, mỗi variant phải có định danh và thông tin offer đúng.

Google khuyến nghị đặt Product structured data trong HTML ban đầu nếu merchant muốn tối ưu các trải nghiệm Shopping. Markup được tạo hoàn toàn bằng JavaScript có thể làm việc crawl Shopping kém thường xuyên và kém tin cậy hơn đối với dữ liệu thay đổi nhanh như giá và availability.

### 5.4. Một nguồn view model cho HTML và JSON-LD

Không nên có một logic tính giá trong template HTML và một logic khác trong script JSON-LD. Tạo một view model thống nhất:

~~~javascript
const offerView = {
  price: pricing.activePrice,
  currency: pricing.currency,
  availability: inventory.schemaAvailability,
  condition: product.condition,
  url: variant.canonicalUrl
};

renderProductPage(product, offerView);
renderProductJsonLd(product, offerView);
~~~

Đây là pseudo-code để minh họa nguyên tắc. Trong ứng dụng thực tế, cần serialize JSON an toàn, xử lý null và bảo đảm HTML/JSON-LD dùng cùng snapshot dữ liệu.

## 6. Ánh xạ dữ liệu sang Merchant Center product feed

Merchant Center có thể nhận dữ liệu qua file, Google Sheets, scheduled fetch, API hoặc các phương thức tích hợp khác. Feed cần tuân thủ Product data specification của Google và yêu cầu theo quốc gia, ngôn ngữ, loại sản phẩm và chương trình.

### 6.1. Trường feed thường gặp

| Attribute | Vai trò | Ví dụ |
|---|---|---|
| id | ID duy nhất của item trong nguồn | AP-A300-WHT |
| title | Tên sản phẩm | Máy lọc không khí AirPure A300 màu trắng |
| description | Mô tả | Máy lọc không khí cho phòng gia đình |
| link | URL landing page | https://shop.example.vn/... |
| image_link | Ảnh chính | https://cdn.example.vn/...jpg |
| availability | Tình trạng | in_stock |
| price | Giá hiện hành | 4490000 VND |
| sale_price | Giá khuyến mãi | 3990000 VND |
| sale_price_effective_date | Khoảng thời gian sale | ISO 8601 date range |
| brand | Thương hiệu | AirPure |
| gtin | Định danh toàn cầu | GTIN hợp lệ |
| mpn | Mã nhà sản xuất | A300-WHT |
| condition | Tình trạng sản phẩm | new |
| item_group_id | Nhóm biến thể | AIRPURE-A300 |
| color | Màu | White |
| size | Kích thước | M |
| google_product_category | Taxonomy Google | Danh mục phù hợp |
| product_type | Danh mục do merchant định nghĩa | Gia dụng > Thiết bị lọc không khí |

Danh sách trên là tập trường thường gặp, không phải toàn bộ yêu cầu bắt buộc cho mọi ngành hàng. Hãy tra Product data specification cho target country và chương trình đang dùng.

### 6.2. Ví dụ TSV đơn giản

~~~text
id	title	description	link	image_link	availability	price	sale_price	sale_price_effective_date	brand	gtin	item_group_id	color
AP-A300-WHT	Máy lọc không khí AirPure A300 màu trắng	Máy lọc không khí cho phòng gia đình	https://shop.example.vn/ap-a300/white/	https://cdn.example.vn/ap-a300-white.jpg	in_stock	4490000 VND	3990000 VND	2026-12-01T00:00+0700/2026-12-31T23:59+0700	AirPure	8938501234567	AIRPURE-A300	White
AP-A300-BLK	Máy lọc không khí AirPure A300 màu đen	Máy lọc không khí cho phòng gia đình	https://shop.example.vn/ap-a300/black/	https://cdn.example.vn/ap-a300-black.jpg	out_of_stock	4490000 VND			AirPure	8938501234574	AIRPURE-A300	Black
~~~

Trong TSV, mỗi dòng là một item/variant. Giá và availability được khai báo theo từng biến thể. Dòng màu đen không có sale_price nên để trống trường đó; không gửi chuỗi “0” để thay cho giá không có khuyến mãi.

### 6.3. ID và item_group_id

- id phải ổn định và duy nhất trong ngữ cảnh data source/target.
- Mỗi biến thể cần id riêng.
- Các biến thể cùng sản phẩm dùng chung item_group_id.
- Không thay item_group_id mỗi lần cập nhật giá.
- Không dùng chung id cho hai màu hoặc hai size có thể mua riêng.
- item_group_id không thay thế GTIN hoặc SKU.

### 6.4. Định danh sản phẩm

Khi có, cung cấp brand, GTIN và MPN chính xác. Google dùng định danh để hiểu sản phẩm và ghép với dữ liệu phù hợp.

Không:

- Tự tạo GTIN.
- Dùng mã vạch của bao bì khác cho sản phẩm.
- Gán cùng một GTIN cho các biến thể có GTIN riêng.
- Dùng SKU của merchant làm GTIN.
- Đặt identifier_exists=false chỉ để né cảnh báo khi sản phẩm thực sự có định danh.

Nếu sản phẩm không có định danh do nhà sản xuất cấp, làm theo hướng dẫn identifier_exists và loại sản phẩm tương ứng.

## 7. Primary data source và supplemental data source

### 7.1. Primary data source

Primary data source là nguồn chính Merchant Center dùng để thêm hoặc xóa sản phẩm và thiết lập ngôn ngữ/quốc gia mục tiêu. Nguồn này có thể là file, Google Sheets, scheduled fetch hoặc Merchant API.

Google khuyến nghị tổ chức catalog theo một primary source phù hợp, tránh gửi cùng một item qua nhiều primary sources mà không có kế hoạch ownership rõ ràng.

### 7.2. Supplemental data source

Supplemental data source dùng để bổ sung hoặc cập nhật thuộc tính cho các item đã có trong primary source. Nó không thể hoạt động độc lập để thêm hoặc xóa sản phẩm.

Ví dụ:

- Primary source chứa id, title, price, availability và link.
- Supplemental source bổ sung product_type, custom_label hoặc thông tin mô tả khác.

Nếu dùng supplemental source để cập nhật giá/tồn kho, phải bảo đảm khóa id khớp chính xác và quy tắc nguồn dữ liệu xác định rõ giá trị nào được giữ. Không để hai nguồn ghi đè lẫn nhau ngoài ý muốn.

### 7.3. Data source rules

Merchant Center có thể hỗ trợ attribute rules để ánh xạ, kết hợp hoặc chuẩn hóa dữ liệu từ các nguồn. Ví dụ:

- Ghép brand vào title khi nguồn đầu vào thiếu.
- Chuyển tên trạng thái nội bộ sang availability chuẩn.
- Lấy giá trị mới nhất từ một nguồn được chỉ định.
- Gán giá trị mặc định khi trường có quy tắc rõ.

Rule nên minh bạch và có thể kiểm thử. Không dùng giá trị mặc định để che dữ liệu thiếu hoặc sai từ hệ thống nguồn.

### 7.4. Tránh xung đột giữa nhiều nguồn

Nếu cùng một item được cập nhật qua nhiều nguồn, thứ tự cập nhật và ownership của item có thể ảnh hưởng nguồn nào đang kiểm soát bản ghi. Vì vậy:

- Chọn một nguồn có thẩm quyền cho price và availability.
- Không upload cùng item từ nhiều primary source nếu không cần.
- Dùng supplemental source có mục đích rõ ràng.
- Ghi lại nguồn, thời gian cập nhật và version.
- Kiểm tra kết quả sau khi thay đổi data source rules.

## 8. Chọn phương thức cập nhật phù hợp

Giá và tồn kho có tốc độ thay đổi khác nhau. Phương thức cập nhật cần phản ánh mức độ biến động và hậu quả nếu dữ liệu cũ.

### 8.1. Scheduled fetch

Scheduled fetch phù hợp khi:

- Catalog không thay đổi quá nhanh.
- Có thể tạo feed file ổn định theo lịch.
- Cửa hàng cập nhật sản phẩm theo batch.
- Mức độ trễ theo lịch là chấp nhận được.

Merchant Center hiện hỗ trợ lịch fetch theo ngày, tuần hoặc tháng đối với data source loại scheduled fetch. Nếu cần cập nhật nhiều lần trong ngày, scheduled fetch thông thường không phải lựa chọn phù hợp; có thể kích hoạt cập nhật thủ công, upload file mới hoặc dùng Merchant API.

Nên đặt lịch fetch sau thời điểm hệ thống website đã hoàn thành batch cập nhật để feed không phản ánh snapshot cũ hơn landing page.

### 8.2. Merchant API

Merchant API phù hợp khi cần gửi cập nhật cho từng sản phẩm gần thời gian thực, đặc biệt với giá và availability biến động thường xuyên.

Một quy trình điển hình:

1. Pricing hoặc inventory service ghi nhận thay đổi.
2. Product data service tạo trạng thái sản phẩm mới.
3. Website cập nhật trang/JSON-LD.
4. Integration gửi item update qua Merchant API.
5. Hệ thống lưu request ID, response và version đã gửi.
6. Worker retry lỗi tạm thời và đưa lỗi kéo dài vào hàng chờ xử lý.

API không loại bỏ yêu cầu dữ liệu đúng. Gửi nhanh một giá sai vẫn là lỗi dữ liệu.

### 8.3. Upload file hoặc Google Sheets

Phù hợp cho catalog nhỏ, thử nghiệm, chiến dịch ngắn hoặc quy trình chưa tự động hóa. Cần có người chịu trách nhiệm và lịch kiểm tra rõ ràng.

Rủi ro:

- File bị quên cập nhật.
- File upload thiếu item do export lỗi.
- Cột bị đổi tên hoặc sai định dạng.
- Một bản file cũ được upload sau bản mới.
- Người chỉnh sửa sheet vô tình ghi đè dữ liệu.

### 8.4. Website crawl và automatic item updates

Structured data trên website có thể giúp Google đọc giá, availability và các thông tin sản phẩm. Merchant Center có thể dùng website data cho website crawl hoặc automatic item updates.

Automatic item updates giúp giảm một số trường hợp mismatch về price, sale price, availability hoặc condition bằng cách đối chiếu dữ liệu trên landing page. Đây là lớp hỗ trợ, không thay thế việc cập nhật regular product data source thường xuyên.

Nếu website markup sai, Google có thể đọc phải dữ liệu sai. Vì vậy, automatic item updates chỉ hữu ích khi trang và structured data là nguồn đáng tin cậy.

### 8.5. So sánh phương thức

| Phương thức | Độ trễ | Phù hợp | Lưu ý |
|---|---|---|---|
| Scheduled fetch | Theo lịch ngày/tuần/tháng | Catalog ổn định | Đồng bộ lịch với website |
| Upload file | Theo lần upload | Catalog nhỏ hoặc chiến dịch | Cần kiểm tra phiên bản file |
| Google Sheets | Theo lịch/refresh | Quản lý thủ công | Kiểm soát quyền và thay đổi sheet |
| Merchant API | Có thể cập nhật ngay sau sự kiện | Giá/tồn kho biến động | Cần xử lý retry, quota và response |
| Website crawl/automatic updates | Phụ thuộc crawl và phát hiện | Bổ trợ cập nhật từ landing page | Không thay feed/API có thẩm quyền |

## 9. Thiết kế pipeline đồng bộ

Một pipeline tốt cần bảo đảm mỗi thay đổi được phát hiện, chuyển đổi, gửi đi và đối soát được.

### 9.1. Kiến trúc tham khảo

~~~mermaid
flowchart LR
    PIM[PIM / Product master] --> M[Product data service]
    PRICE[Pricing service] --> M
    INV[Inventory / OMS] --> M
    DAM[Image / DAM] --> M
    M --> V[Canonical product view]
    V --> WEB[Website HTML + Product JSON-LD]
    V --> FEED[Merchant Center feed]
    V --> API[Merchant API updates]
    WEB --> CRAWL[Google crawl / verification]
    FEED --> GMC[Merchant Center]
    API --> GMC
    GMC --> DIAG[Diagnostics / item status]
    WEB --> RECON[Reconciliation]
    GMC --> RECON
~~~

### 9.2. Chuẩn hóa dữ liệu trước khi publish

Trước khi xuất HTML, JSON-LD hoặc feed, cần:

- Chuẩn hóa ID.
- Chuẩn hóa currency và precision.
- Tính active price.
- Xác định sale có đang trong thời gian hiệu lực không.
- Chuyển trạng thái inventory sang availability.
- Kiểm tra variant và item_group_id.
- Kiểm tra URL canonical và ảnh.
- Kiểm tra target country/language.

Không để mỗi output tự tính lại quy tắc nghiệp vụ.

### 9.3. Event-driven updates

Các sự kiện thường gặp:

~~~text
ProductCreated
ProductUpdated
VariantUpdated
PriceChanged
SaleStarted
SaleEnded
InventoryChanged
AvailabilityChanged
ProductDiscontinued
ImageUpdated
MarketOfferUpdated
~~~

Mỗi event nên chứa:

- Entity ID và variant ID.
- Version hoặc sequence number.
- Thời điểm phát sinh.
- Trường thay đổi hoặc snapshot cần thiết.
- Thị trường/locale nếu thay đổi có phạm vi.
- Correlation ID để truy vết.

### 9.4. Idempotency và thứ tự sự kiện

Một event có thể được gửi lại khi mạng lỗi hoặc worker retry. Consumer cần xử lý idempotent để không tạo item trùng hoặc đảo trạng thái.

Ví dụ:

- Inventory version 105 đã xử lý.
- Event version 104 đến muộn thì bỏ qua.
- Event version 106 được xử lý và publish.

Nếu không có version hoặc timestamp đáng tin cậy, một event cũ có thể ghi đè trạng thái mới.

### 9.5. Retry và dead-letter queue

- Retry lỗi mạng, timeout và lỗi 5xx theo exponential backoff.
- Không retry vô hạn lỗi dữ liệu như currency không hợp lệ hoặc thiếu ID.
- Ghi lỗi vào dead-letter queue để người vận hành xem và sửa nguồn.
- Lưu payload, version và response để có thể replay sau khi sửa.
- Giới hạn retry và cảnh báo khi queue tăng bất thường.

### 9.6. Snapshot và delta

Delta update gửi các item thay đổi, giúp giảm lượng dữ liệu và độ trễ. Full snapshot hữu ích để đối soát toàn bộ catalog.

Nên kết hợp:

- Delta/event updates cho thay đổi giá và tồn kho.
- Full reconciliation theo lịch để phát hiện item thiếu, trùng hoặc sai trạng thái.
- Atomic file generation cho scheduled feed: tạo file hoàn chỉnh rồi mới công bố URL.

Không ghi đè file feed đang được Google fetch giữa chừng. Nếu file bị truncate hoặc chỉ export một phần, Google có thể hiểu các item bị thiếu là đã bị loại khỏi nguồn dữ liệu.

## 10. Đồng bộ theo trình tự cập nhật website và feed

Điểm quan trọng là giảm khoảng thời gian website và Merchant Center phản ánh hai trạng thái khác nhau.

### 10.1. Quy trình cho thay đổi giá

1. Pricing service xác nhận giá mới và thời gian hiệu lực.
2. Product data service tạo snapshot/version mới.
3. Website và structured data chuyển sang giá mới.
4. Cache liên quan được purge hoặc cập nhật.
5. Feed/API gửi cùng snapshot/version đến Merchant Center.
6. Ghi nhận thời điểm publish thành công.
7. Đối soát landing page và item data.

Nếu dùng scheduled fetch, hãy tạo feed sau khi website đã hoàn thành batch cập nhật và đặt lịch fetch phù hợp.

### 10.2. Quy trình cho thay đổi tồn kho

Tồn kho thường biến động nhanh hơn nội dung catalog. Khi available-to-sell đổi từ 1 xuống 0:

- Cập nhật nút mua và thông báo hết hàng.
- Cập nhật Offer.availability.
- Cập nhật feed availability.
- Làm mới cache trang và API.
- Ghi lại version và thời điểm.
- Kiểm tra trạng thái item trong Merchant Center.

Không đợi đến lần export catalog hàng tuần nếu sản phẩm có lượng giao dịch cao và inventory thay đổi liên tục.

### 10.3. Tránh race condition

Ví dụ sale bắt đầu lúc 00:00:

- Website đã hiển thị giá sale.
- Feed vẫn còn giá thường.
- Google crawl trang giữa hai lần cập nhật và phát hiện mismatch.

Giảm rủi ro bằng cách:

- Lưu lịch khuyến mãi tập trung.
- Publish trang và feed theo cùng effective timestamp.
- Dùng event có thời gian bắt đầu/kết thúc.
- Precompute feed/markup cho trạng thái sắp có hiệu lực.
- Kiểm tra timezone và clock synchronization.
- Không để cache giữ HTML cũ sau khi giá đã đổi.

Không có bảo đảm mọi hệ thống bên ngoài cập nhật cùng mili giây. Hãy xác định độ trễ cho phép, ưu tiên các trường rủi ro cao và theo dõi mismatch.

## 11. Đối soát dữ liệu giữa các kênh

Đối soát là bước so sánh cùng một item/version ở các hệ thống để phát hiện sai lệch.

### 11.1. Các invariant cần giữ

| Trường | Quy tắc nhất quán |
|---|---|
| ID/SKU | Cùng variant phải giữ định danh ổn định |
| URL | Feed link và Offer URL dẫn đến đúng trang variant |
| Price | Feed price và Offer active price khớp giá công khai hiện hành |
| Sale price | Feed, trang và markup phản ánh cùng thời gian ưu đãi |
| Currency | Feed, trang và structured data cùng currency theo thị trường |
| Availability | Feed, Offer, nút mua và checkout phản ánh cùng khả năng mua |
| Image | Feed image_link và Product.image thể hiện đúng variant |
| Variant group | item_group_id và ProductGroup ID liên kết cùng nhóm |
| Condition | Feed condition và Offer.itemCondition cùng mô tả trạng thái hàng |

### 11.2. So sánh theo snapshot

Không nên so sánh feed lúc 09:00 với website lúc 10:30 nếu giá đã thay đổi ở giữa. Mỗi output cần lưu:

- Item ID.
- Data version.
- Source updated_at.
- Published_at.
- Target market.
- Price/currency.
- Availability.
- URL.

Đối soát theo version hoặc snapshot giúp phân biệt lỗi dữ liệu với khác biệt do thời điểm cập nhật.

### 11.3. Kiểm tra giá cuối cùng

Giá trên landing page phải rõ ràng và nhất quán với giá người mua phải trả. Nếu giá phụ thuộc lựa chọn biến thể, phải chọn đúng variant trước khi so sánh. Nếu có giá theo thành viên hoặc coupon, điều kiện cần được hiển thị minh bạch.

Google khuyến nghị cung cấp giá và availability trực tiếp trong HTTP response khi có thể để xác minh dữ liệu nhanh hơn; structured data phải phản ánh đúng thông tin khách hàng nhìn thấy. Tránh hiển thị một mức giá tạm thời trước khi JavaScript tải xong rồi mới đổi sang mức giá khác.

### 11.4. Kiểm tra trang bằng URL Inspection

Với một mẫu URL đại diện:

1. Mở URL Inspection trong Search Console.
2. Kiểm tra Google có thể crawl trang không.
3. Xem rendered page và nội dung Google đọc được.
4. Kiểm tra canonical.
5. Xác nhận Product/Offer markup chứa giá, tiền tệ và availability đúng.
6. Kiểm tra ảnh và URL variant có thể truy cập.

URL Inspection giúp xem Google đọc trang thế nào; nó không thay thế Merchant Center product diagnostics cho trạng thái feed/item.

## 12. Chẩn đoán lỗi Merchant Center

### 12.1. Product data source diagnostics

Theo dõi:

- Lần fetch/upload gần nhất.
- Trạng thái xử lý data source.
- Số item được nhận.
- Số item bị lỗi hoặc disapproved.
- Trường thiếu hoặc sai định dạng.
- Lỗi link, image crawl hoặc landing page.
- Price mismatch và availability mismatch.
- Lỗi định danh hoặc variant grouping.

### 12.2. Lỗi phổ biến

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Price mismatch | Feed, landing page và checkout không khớp | So sánh cùng variant/currency/version; sửa nguồn chuẩn |
| Availability mismatch | Inventory feed cũ hoặc status mapping sai | Tăng tần suất update; dùng event/API cho stock biến động |
| Missing value | Export bỏ trường bắt buộc | Sửa data contract và validate trước publish |
| Invalid price | Dấu phân cách hoặc currency sai | Dùng số hợp lệ và ISO 4217 |
| Sale price sai | Sale hết hạn nhưng vẫn còn trong feed | Đồng bộ job bắt đầu/kết thúc và timezone |
| Invalid identifier | GTIN sai hoặc gán nhầm variant | Đối chiếu nhà sản xuất và PIM |
| Duplicate ID | Hai variant dùng chung id | Cấp ID riêng và ổn định |
| Broken link | URL redirect, 404 hoặc cần đăng nhập | Sửa link và bảo đảm landing page crawlable |
| Image unavailable | CDN chặn crawler hoặc ảnh lỗi | Kiểm tra response, Content-Type và quyền truy cập |
| Variant grouping error | item_group_id không nhất quán | Dùng cùng group ID, ID riêng cho từng variant |
| Feed processing failure | File sai schema, encoding hoặc bị truncate | Validate file, atomic publish và kiểm tra log |

### 12.3. Automatic item updates không phải nguồn dữ liệu chuẩn

Google có thể dùng structured data và nguồn khác trên website để tự động điều chỉnh một số thuộc tính trong Merchant Center khi phát hiện mismatch. Tính năng này giúp giảm một số lỗi giá/tồn kho, nhưng không thay thế regular data source.

Nếu automatic update liên tục sửa sản phẩm, đó là tín hiệu cần điều tra:

- Feed có cập nhật quá chậm không?
- Trang có hiển thị giá khác checkout không?
- JSON-LD có được sinh từ dữ liệu cũ không?
- Cache có phục vụ phiên bản stale không?
- Website có hiển thị giá theo IP hoặc trạng thái người dùng không rõ ràng không?

### 12.4. Đừng chỉ nhìn số item approved

Một feed có nhiều item approved vẫn có thể có dữ liệu cũ. Cần theo dõi freshness, price mismatch, availability mismatch và độ phủ sản phẩm quan trọng, không chỉ tỷ lệ approved.

## 13. Giám sát chất lượng và độ trễ

### 13.1. Chỉ số pipeline

- Số event product/price/inventory nhận được.
- Số event publish thành công/thất bại.
- Độ trễ từ source update đến website publish.
- Độ trễ từ source update đến Merchant Center update.
- Số event retry và dead-letter.
- Số item bị bỏ qua vì version cũ.
- Thời gian tạo feed và kích thước file.

### 13.2. Chỉ số dữ liệu

- Tỷ lệ item thiếu ID/GTIN/brand khi thuộc trường hợp cần.
- Tỷ lệ item thiếu price/currency/availability.
- Tỷ lệ feed item có URL hợp lệ.
- Tỷ lệ image URL trả response thành công.
- Tỷ lệ variant có item_group_id và ID riêng.
- Số item có price mismatch.
- Số item có availability mismatch.
- Số item stale vượt ngưỡng cho phép.

### 13.3. Định nghĩa freshness

Freshness là thời gian từ lúc dữ liệu nguồn thay đổi đến lúc mọi kênh liên quan phản ánh thay đổi đó.

Ví dụ mục tiêu nội bộ (không phải tiêu chuẩn Google):

| Trường | Mục tiêu minh họa |
|---|---|
| Giá khuyến mãi bắt đầu/kết thúc | Website và feed/API cập nhật trong vài phút |
| Tồn kho SKU bán nhanh | Cập nhật gần thời gian thực |
| Tên/mô tả sản phẩm | Theo batch sau khi nội dung được duyệt |
| Hình ảnh mới | Sau khi asset được xử lý và publish |
| Chính sách vận chuyển | Sau khi policy được phê duyệt |

Mỗi doanh nghiệp cần đặt ngưỡng theo tốc độ biến động và mức độ rủi ro. Không áp dụng một SLA chung cho mọi trường.

### 13.4. Cảnh báo

Tạo cảnh báo khi:

- Feed fetch thất bại hoặc không cập nhật đúng lịch.
- Số item giảm đột ngột ngoài kế hoạch.
- Tỷ lệ price/availability mismatch tăng.
- Queue event hoặc dead-letter tăng bất thường.
- Website và feed có version lệch quá ngưỡng.
- Tỷ lệ URL/image lỗi tăng.
- Sale price còn tồn tại sau khi promotion kết thúc.

## 14. Quy trình triển khai theo từng giai đoạn

### Giai đoạn 1: Audit hiện trạng

1. Liệt kê hệ thống chứa dữ liệu sản phẩm.
2. Xác định owner cho từng trường.
3. Chọn một nhóm sản phẩm và variant đại diện.
4. So sánh website, JSON-LD, feed và checkout.
5. Ghi nhận mismatch, độ trễ và lỗi Merchant Center.

### Giai đoạn 2: Chuẩn hóa model

1. Chuẩn hóa ID và variant group.
2. Chuẩn hóa price/currency/timezone.
3. Định nghĩa available-to-sell và availability mapping.
4. Định nghĩa field mapping cho structured data và feed.
5. Tạo validation rules và data contract.

### Giai đoạn 3: Tạo pipeline

1. Xây product view model.
2. Sinh HTML/JSON-LD từ cùng snapshot.
3. Sinh feed hoặc API payload từ cùng snapshot.
4. Thêm version, idempotency và event trace.
5. Thêm retry, dead-letter và logging.
6. Tạo full snapshot và delta updates.

### Giai đoạn 4: Thử nghiệm

Chọn một tập nhỏ gồm:

- Sản phẩm còn hàng.
- Sản phẩm hết hàng.
- Sản phẩm preorder/backorder.
- Sản phẩm có giá khuyến mãi.
- Sản phẩm có nhiều biến thể.
- Sản phẩm bán ở nhiều thị trường.

Kiểm tra dữ liệu trên website, JSON-LD, feed, Merchant Center và checkout.

### Giai đoạn 5: Mở rộng

- Mở rộng theo category hoặc brand.
- Theo dõi item status và mismatch.
- Chạy reconciliation định kỳ.
- Thiết lập cảnh báo và dashboard.
- Rà soát khi thay CMS, PIM, pricing, inventory hoặc integration.

## 15. Ví dụ thực tế: giá và tồn kho của hai biến thể

Một cửa hàng bán máy lọc không khí AirPure A300 với hai màu trắng và đen:

| Thuộc tính | Màu trắng | Màu đen |
|---|---|---|
| SKU | AP-A300-WHT | AP-A300-BLK |
| Item group ID | AIRPURE-A300 | AIRPURE-A300 |
| Giá thường | 4.490.000 VND | 4.490.000 VND |
| Giá khuyến mãi | 3.990.000 VND | Không có |
| Tồn có thể bán | 8 | 0 |
| Availability | in_stock | out_of_stock |
| URL | /ap-a300/white/ | /ap-a300/black/ |

Khuyến mãi màu trắng có hiệu lực từ 1 đến 31/12/2026. Màu đen hết hàng và không nhận backorder.

### 15.1. Trạng thái cần publish

- Màu trắng: price 4.490.000 VND, sale_price 3.990.000 VND, in_stock.
- Màu đen: price 4.490.000 VND, không có sale_price, out_of_stock.
- Cả hai dùng cùng item_group_id.
- Mỗi variant có id/SKU và URL riêng.
- JSON-LD của mỗi URL mô tả đúng variant đang hiển thị.

### 15.2. Khi sale kết thúc

Pricing service phát SaleEnded cho variant màu trắng:

1. Active price trở lại 4.490.000 VND.
2. Website bỏ nhãn giá khuyến mãi.
3. JSON-LD bỏ giá gạch ngang và cập nhật active price.
4. Feed bỏ sale_price và sale_price_effective_date.
5. Merchant API hoặc data source nhận update.
6. Reconciliation xác nhận các output cùng version.

### 15.3. Khi màu đen nhập hàng

Inventory service cập nhật available-to-sell từ 0 lên 5:

1. Availability đổi từ out_of_stock sang in_stock.
2. Website bật nút mua.
3. Offer.availability đổi thành InStock.
4. Feed availability đổi thành in_stock.
5. Cache được làm mới.
6. Hệ thống ghi nhận thời điểm website và Merchant Center đồng bộ.

### 15.4. Tiêu chí nghiệm thu

- Không dùng chung SKU hoặc id giữa hai màu.
- item_group_id giống nhau.
- Giá và currency đúng ở mọi kênh.
- Màu trắng chỉ có sale trong khoảng hiệu lực.
- Màu đen không báo còn hàng trước khi có thể mua.
- URL mở đúng variant và ảnh tương ứng.
- Structured data và feed khớp website.
- Không còn event cũ ghi đè version mới.

## 16. Checklist đồng bộ dữ liệu sản phẩm

### Nguồn dữ liệu và định danh

- [ ] Có owner rõ ràng cho catalog, giá, tồn kho, ảnh và policy.
- [ ] Data contract định nghĩa kiểu dữ liệu, đơn vị và nullability.
- [ ] Mỗi variant có ID ổn định.
- [ ] SKU/GTIN/MPN được xác minh.
- [ ] item_group_id nhất quán giữa các variant.
- [ ] Không tạo GTIN giả hoặc dùng chung ID sai.

### Giá và thị trường

- [ ] Price là giá hiện hành.
- [ ] Currency theo ISO 4217.
- [ ] Sale price có điều kiện và thời gian hiệu lực rõ.
- [ ] Sale price khớp landing page và checkout.
- [ ] Promotion code/member price không bị trình bày như giá công khai.
- [ ] URL/offer tách theo currency/market khi cần.
- [ ] Timezone và effective date được kiểm tra.

### Tồn kho

- [ ] Availability dựa trên available-to-sell.
- [ ] Out of stock, preorder và backorder được phân biệt.
- [ ] Tồn kho theo variant và thị trường.
- [ ] Website, Offer, feed và checkout cùng trạng thái.
- [ ] Hàng ngừng kinh doanh có quy trình retire/remove.

### Structured data và feed

- [ ] Product/Offer lấy từ cùng canonical view model.
- [ ] JSON-LD khớp nội dung hiển thị.
- [ ] Merchant feed có id, title, description, link, image_link, price và availability theo yêu cầu.
- [ ] Feed có định danh và variant grouping đúng.
- [ ] Primary/supplemental source có vai trò rõ.
- [ ] Không có item trùng hoặc xung đột nguồn.

### Pipeline và giám sát

- [ ] Chọn update method theo tốc độ biến động.
- [ ] Scheduled fetch đồng bộ với lịch website.
- [ ] Event có version và idempotency.
- [ ] Retry, dead-letter và replay có kiểm soát.
- [ ] Full snapshot được tạo atomic.
- [ ] Có reconciliation giữa source, website, feed và Merchant Center.
- [ ] Theo dõi độ trễ, stale items, mismatch và disapproval.

## 17. Bài tập tự kiểm tra

Một cửa hàng có một mẫu áo khoác với hai biến thể màu đen và xanh. Dữ liệu giả định:

| Trường | Màu đen | Màu xanh |
|---|---|---|
| SKU | JKT-BLK-M | JKT-BLU-M |
| item_group_id | JACKET-01 | JACKET-01 |
| Giá thường | 1.200.000 VND | 1.200.000 VND |
| Giá sale | 990.000 VND | Không có |
| Available-to-sell | 4 | 0 |
| Có nhận backorder? | Không | Có |
| URL | /jacket/black-m/ | /jacket/blue-m/ |

Sale màu đen có hiệu lực từ 10/12/2026 đến 20/12/2026. Màu xanh hết hàng nhưng cửa hàng vẫn nhận đơn và giao sau 7 ngày.

**Yêu cầu:**

1. Xác định price, sale_price và availability cho từng variant trong feed.
2. Xác định availability trong Offer structured data.
3. Nêu cách dùng id và item_group_id.
4. Mô tả sự kiện cần phát khi sale kết thúc và khi màu xanh nhập hàng.
5. Nêu cách kiểm tra feed, landing page và checkout có cùng giá/trạng thái.
6. Đề xuất phương thức cập nhật nếu tồn kho thay đổi nhiều lần mỗi giờ.

**Gợi ý tự đối chiếu:**

- Cả hai variant có price 1.200.000 VND.
- Màu đen có sale_price 990.000 VND và sale_price_effective_date theo khoảng thời gian đã cho; availability in_stock.
- Màu xanh không có sale_price; vì vẫn nhận đơn chờ hàng nên availability backorder và Offer.availability là BackOrder. Thông tin giao sau 7 ngày cần được thể hiện rõ trên trang.
- id/SKU riêng cho từng variant; item_group_id cùng là JACKET-01.
- Khi sale kết thúc, xóa sale_price/effective date và cập nhật active price trên trang, JSON-LD, feed.
- Khi màu xanh có hàng, phát InventoryChanged/AvailabilityChanged, cập nhật trang, Offer và feed sang in_stock.
- Dùng Merchant API hoặc cơ chế event update phù hợp cho tồn kho biến động nhiều lần mỗi giờ; scheduled fetch ngày/tuần không đủ nhanh.
- Đối soát theo cùng variant, market, currency và version; kiểm tra cả checkout.

### Câu hỏi củng cố

**Câu 1.** Vì sao cần một nguồn dữ liệu chuẩn cho giá?

**Gợi ý trả lời:** Để website, JSON-LD, feed và checkout không tự tính giá theo các quy tắc khác nhau, giảm mismatch và sai thông tin người mua.

**Câu 2.** item_group_id khác id ở điểm nào?

**Gợi ý trả lời:** id định danh một item/variant cụ thể; item_group_id gom các variant thuộc cùng nhóm sản phẩm.

**Câu 3.** Khi nào dùng backorder thay vì out_of_stock?

**Gợi ý trả lời:** Khi hiện không có hàng nhưng merchant vẫn nhận đơn và sẽ giao sau. Nếu không nhận đơn, dùng out_of_stock.

**Câu 4.** Automatic item updates có thay thế feed thường xuyên không?

**Gợi ý trả lời:** Không. Đây là lớp hỗ trợ giảm một số mismatch bằng dữ liệu website, không thay thế regular product data source chính xác và cập nhật kịp thời.

**Câu 5.** Vì sao không nên tạo Product JSON-LD riêng với logic giá khác trang?

**Gợi ý trả lời:** Vì Google và người dùng có thể nhận các giá khác nhau; markup phải phản ánh nội dung hiển thị và nên được sinh từ cùng snapshot.

**Câu 6.** Khi tồn kho thay đổi nhiều lần trong ngày, scheduled fetch có phù hợp không?

**Gợi ý trả lời:** Lịch fetch ngày/tuần/tháng có thể quá chậm; dùng Merchant API hoặc cơ chế update theo event để gửi thay đổi sớm.

## 18. Nguồn tham khảo

- **Google Merchant Center – Product data specification:** https://support.google.com/merchants/answer/7052112 — các thuộc tính id, price, sale_price, availability, identifiers, variants và yêu cầu theo thị trường.
- **Google Merchant Center – Provide high-quality data:** https://support.google.com/merchants/answer/188489 — đồng bộ website/feed, dữ liệu xác minh, automatic item updates và cập nhật giá/tồn kho.
- **Google Merchant Center – Structured data markup:** https://support.google.com/merchants/answer/6069143 — cách Merchant Center đọc Product structured data, automatic item updates và website crawl.
- **Google Merchant Center – Allow automatic product updates:** https://support.google.com/merchants/answer/12157888 — cập nhật giá, availability và condition từ dữ liệu landing page.
- **Google Merchant Center – Update your product data source on a schedule:** https://support.google.com/merchants/answer/14991445 — scheduled fetch, lịch cập nhật và giới hạn phương thức.
- **Google Merchant Center – Create a product data source:** https://support.google.com/merchants/answer/14990942 — primary data source, supplemental data source và phương thức upload.
- **Google Merchant Center – Set up attribute rules:** https://support.google.com/merchants/answer/14994083 — quy tắc ánh xạ và kết hợp dữ liệu nguồn.
- **Google Search Central – Merchant listing structured data:** https://developers.google.com/search/docs/appearance/structured-data/merchant-listing — Product/Offer, giá, availability và yêu cầu dữ liệu có cấu trúc.
- **Google Search Central – Product variants structured data:** https://developers.google.com/search/docs/appearance/structured-data/product-variants — ProductGroup, biến thể và định danh nhóm.
- **Google Merchant Center – Sale price:** https://support.google.com/merchants/answer/6324471 — giá sale, giá gốc và yêu cầu khớp landing page.
- **Google Merchant Center – Sale price effective date:** https://support.google.com/merchants/answer/6324460 — khoảng thời gian sale theo ISO 8601.

Tài liệu Merchant Center xác định định dạng feed, phương thức cập nhật và các yêu cầu dữ liệu theo chương trình; Google Search Central xác định cách mô tả Product/Offer trên landing page. Các yêu cầu có thể khác theo quốc gia, ngành hàng và loại listing, vì vậy cần kiểm tra specification hiện hành trước khi phát hành feed.

## Kết luận

Đồng bộ dữ liệu sản phẩm cần một nguồn có thẩm quyền cho từng trường và một mô hình chuẩn để xuất ra website, Product/Offer structured data và Merchant Center feed. Giá phải đúng currency, thời gian và điều kiện; availability phải phản ánh khả năng đặt mua của từng variant; ID và item_group_id phải ổn định. Chọn scheduled fetch cho dữ liệu ít biến động và API/event updates cho giá hoặc tồn kho thay đổi nhanh. Dùng version, idempotency, retry và reconciliation để tránh event cũ ghi đè trạng thái mới, feed bị thiếu item hoặc markup lệch trang. Automatic item updates hỗ trợ phát hiện mismatch nhưng không thay regular product data source. Cuối cùng, theo dõi freshness, item diagnostics và sự nhất quán giữa landing page, feed, structured data và checkout.
