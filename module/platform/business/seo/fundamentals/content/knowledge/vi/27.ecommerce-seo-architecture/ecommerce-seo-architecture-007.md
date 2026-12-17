# Xử lý sản phẩm hết hàng, ngừng bán và thay đổi danh mục

Trong website thương mại điện tử, danh mục và sản phẩm thay đổi liên tục. Một sản phẩm có thể tạm hết hàng, được nhận đặt trước, chuyển sang đặt hàng chờ, ngừng bán vĩnh viễn hoặc được thay thế bằng mẫu mới. Danh mục có thể hết sản phẩm theo mùa, được gộp, tách, đổi tên hoặc chuyển sang cấu trúc URL khác.

Những thay đổi này ảnh hưởng đồng thời đến người mua, hệ thống tồn kho, URL, liên kết nội bộ, dữ liệu có cấu trúc, nguồn dữ liệu Merchant Center và khả năng thu thập dữ liệu của Google. Nếu xử lý máy móc, website có thể xóa những trang vẫn có nhu cầu tìm kiếm, giữ thông tin tồn kho sai, tạo hàng loạt trang lỗi mềm hoặc làm mất các URL đã tích lũy liên kết và lịch sử tìm kiếm.

Nguyên tắc cốt lõi là **quản lý URL theo trạng thái kinh doanh thực tế và giá trị tiếp tục phục vụ người dùng**. Hết hàng tạm thời thường cần giữ trang sản phẩm và cập nhật availability. Sản phẩm ngừng bán cần được đánh giá xem có sản phẩm thay thế tương đương hay không. Danh mục thay đổi cần có bản đồ chuyển hướng và liên kết mới nhất. Mỗi quyết định phải nhất quán giữa nội dung hiển thị, HTTP status, canonical, sitemap, structured data và dữ liệu thương mại.

## 1. Vòng đời sản phẩm trong website thương mại điện tử

Một sản phẩm không chỉ có hai trạng thái “còn hàng” và “hết hàng”. Hệ thống cần phân biệt trạng thái bán hàng, trạng thái vòng đời và trạng thái URL.

| Trạng thái kinh doanh | Ý nghĩa | Hành động SEO thường gặp |
|---|---|---|
| Đang bán, còn hàng | Có thể đặt mua và giao theo cam kết | Giữ trang indexable, hiển thị giá và availability chính xác |
| Tạm hết hàng | Hiện không thể mua, dự kiến có hàng lại hoặc chưa rõ ngày | Thường giữ URL, thông báo hết hàng và gợi ý lựa chọn khác |
| Backorder | Chưa có hàng ngay nhưng vẫn nhận đơn và giao khi có hàng | Giữ URL, nêu thời gian giao dự kiến và cập nhật availability |
| Preorder | Sản phẩm mới chưa phát hành nhưng đã nhận đặt trước | Giữ URL, hiển thị ngày có hàng và điều kiện đặt trước |
| Chỉ còn một số biến thể | Một số màu, size hoặc cấu hình còn hàng | Giữ trang sản phẩm; cập nhật availability theo từng biến thể |
| Ngừng bán vĩnh viễn | Không còn nhận đơn và không có kế hoạch bán lại | Giữ trang lưu trữ, redirect hoặc trả 404/410 tùy giá trị và phương án thay thế |
| Được thay thế bằng mẫu mới | Sản phẩm cũ có mẫu kế nhiệm | Đánh giá mức tương đương trước khi redirect |
| Bị thu hồi hoặc không còn an toàn | Không nên tiếp tục bán hoặc khuyến nghị | Ngừng giao dịch, thông báo rõ và xử lý nội dung theo yêu cầu an toàn/pháp lý |

Không nên dùng một trường trạng thái duy nhất để đại diện cho mọi tình huống. Một sản phẩm có thể đang hoạt động trong catalog nhưng không có hàng; một sản phẩm có thể hết hàng nhưng vẫn có giá trị thông tin; một sản phẩm ngừng bán có thể vẫn cần trang lịch sử để hỗ trợ khách hàng.

### Tách trạng thái sản phẩm và trạng thái URL

- **Trạng thái sản phẩm** trả lời sản phẩm còn được kinh doanh hay không.
- **Trạng thái tồn kho** trả lời có thể đặt mua và giao hàng hay không.
- **Trạng thái URL** trả lời trang có còn tồn tại, có nội dung hữu ích và nên được index hay không.

Ví dụ, sản phẩm hết hàng trong hai tuần vẫn có thể giữ URL trả HTTP 200 và được index. Một sản phẩm đã ngừng bán nhiều năm, không có thay thế và trang không còn giá trị có thể cần trả 404 hoặc 410. Không nên tự động biến trạng thái tồn kho thành quyết định xóa URL.

## 2. Xây dựng ma trận quyết định cho sản phẩm

Trước khi thay đổi URL hoặc trạng thái index, hãy trả lời bốn câu hỏi:

1. Sản phẩm còn được bán hoặc có thể bán lại không?
2. Có chấp nhận đơn hàng trong thời gian chờ không?
3. Có sản phẩm thay thế thực sự tương đương không?
4. Trang cũ còn giá trị cho người dùng, tìm kiếm, hỗ trợ hoặc tài liệu kỹ thuật không?

| Tình huống | URL | Nội dung trang | Chỉ mục |
|---|---|---|---|
| Hết hàng tạm thời, dự kiến nhập lại | Giữ nguyên | Thông báo hết hàng, ngày dự kiến nếu đáng tin, lựa chọn thay thế | Thường tiếp tục index |
| Hết hàng tạm thời, chưa rõ ngày | Giữ nguyên | Nêu chưa có lịch nhập, cho phép đăng ký thông báo | Thường tiếp tục index nếu trang vẫn hữu ích |
| Backorder, vẫn nhận đơn | Giữ nguyên | Nêu rõ thời gian giao dự kiến và điều kiện | Tiếp tục index |
| Preorder sản phẩm mới | Giữ nguyên | Nêu ngày phát hành/giao dự kiến và điều kiện đặt trước | Tiếp tục index nếu trang có nội dung đầy đủ |
| Chỉ một biến thể hết hàng | Giữ URL sản phẩm/biến thể theo kiến trúc | Vô hiệu hóa lựa chọn không có hàng, hiển thị biến thể còn hàng | Không xóa toàn bộ trang |
| Ngừng bán nhưng có sản phẩm kế nhiệm tương đương | Có thể 301 đến sản phẩm thay thế | Nếu giữ trang cũ, thông báo mẫu đã thay thế | Tùy chiến lược URL và mức tương đương |
| Ngừng bán, không có sản phẩm thay thế, trang còn giá trị | Giữ nguyên | Ghi rõ ngừng bán, thông số và lựa chọn liên quan | Có thể tiếp tục index nếu nội dung hữu ích |
| Ngừng bán, không còn giá trị và không có thay thế | Xóa URL | Trang lỗi rõ ràng | 404 hoặc 410 |
| URL cũ đổi do tái cấu trúc nhưng nội dung vẫn tương đương | 301 đến URL mới | Nội dung mới tương ứng | Index URL mới sau khi xử lý |

Đây là khung quyết định, không phải quy tắc tự động. Hãy xem xét traffic, liên kết ngoài, truy vấn, doanh thu lịch sử, nhu cầu hỗ trợ và chi phí duy trì trang.

## 3. Xử lý sản phẩm hết hàng tạm thời

Hết hàng tạm thời là tình huống phổ biến nhất và thường không phải lý do để xóa trang.

Một trang sản phẩm có thể vẫn hữu ích khi người dùng tìm tên sản phẩm, thông số, hướng dẫn, phụ kiện hoặc đánh giá. URL cũng có thể đã tích lũy liên kết nội bộ và liên kết từ website khác. Xóa trang ngay khi tồn kho về 0 có thể làm mất khả năng truy cập những thông tin này.

### Cách xử lý khuyến nghị

- Giữ URL sản phẩm ổn định.
- Trả HTTP 200 nếu trang vẫn hoạt động và có nội dung hữu ích.
- Hiển thị trạng thái “Tạm hết hàng” rõ ràng gần giá và nút mua.
- Vô hiệu hóa thao tác mua nếu không thể thực hiện đơn hàng.
- Hiển thị ngày nhập lại khi đã có thông tin đáng tin cậy.
- Cho phép đăng ký nhận thông báo khi có hàng.
- Gợi ý sản phẩm thay thế hoặc phụ kiện phù hợp.
- Giữ thông số, hình ảnh, hướng dẫn và nội dung đánh giá chính xác.
- Cập nhật dữ liệu có cấu trúc và Merchant Center theo trạng thái thực tế.

Không nên hiển thị “Còn hàng” chỉ để giữ kết quả mua sắm. Giá trị SEO không bù được trải nghiệm sai lệch và rủi ro dữ liệu sản phẩm không nhất quán.

### Khi chưa biết ngày nhập lại

Không tự đặt ngày dự kiến để tạo cảm giác chắc chắn. Có thể ghi “Chưa có lịch nhập hàng” và cung cấp lựa chọn thông báo. Nếu sản phẩm không thể đặt mua, trạng thái availability phải phản ánh điều đó.

### Khi hết hàng kéo dài

Không có một số ngày cố định mà sau đó mọi trang phải bị xóa. Hãy xem:

- Có kế hoạch nhập lại hay không.
- Sản phẩm còn được nhà sản xuất cung cấp không.
- Truy vấn tìm kiếm còn tồn tại không.
- Trang có thông tin hữu ích độc lập không.
- Có sản phẩm thay thế phù hợp không.
- Người dùng còn cần hướng dẫn, phụ kiện hoặc hỗ trợ cho sản phẩm cũ không.

Một sản phẩm hết hàng lâu nhưng có lượng tìm kiếm thương hiệu và nhu cầu hỗ trợ lớn vẫn có thể xứng đáng giữ trang.

## 4. Phân biệt Out of stock, Backorder và Preorder

Ba trạng thái này không thể dùng thay thế cho nhau.

| Trạng thái | Khi nào dùng | Có nhận đơn? | Thông tin ngày |
|---|---|---|---|
| Out of stock | Không có hàng và không nhận đơn tại thời điểm hiện tại | Không | Có thể nêu ngày nhập dự kiến trên trang nếu biết, nhưng không được thể hiện là đang nhận đơn |
| Backorder | Sản phẩm hiện không có hàng nhưng doanh nghiệp vẫn nhận đơn, giao khi có hàng | Có | Cần ngày dự kiến giao/có hàng theo yêu cầu dữ liệu của Merchant Center |
| Preorder | Sản phẩm mới chưa được phát hành nhưng đã nhận đặt trước | Có | Cần ngày sản phẩm có thể giao/được phát hành |

Google Merchant Center phân biệt preorder cho sản phẩm mới chưa phát hành và backorder cho sản phẩm hiện có nhưng tạm hết hàng, vẫn nhận đơn và giao sau. Với preorder hoặc backorder, availability date cần được cung cấp và hiển thị trên landing page. Nếu sản phẩm hết hàng và không nhận đơn, dùng out of stock. [Tài liệu Availability của Merchant Center](https://support.google.com/merchants/answer/6324448?hl=en).

Không biến một sản phẩm đang hết hàng thành preorder chỉ vì muốn tiếp tục nhận traffic. Trạng thái phải phản ánh mô hình giao dịch và cam kết thực tế.

## 5. Quản lý sản phẩm có nhiều biến thể

Một trang sản phẩm có thể có nhiều màu, kích cỡ, dung lượng hoặc cấu hình. Tình trạng tồn kho có thể khác nhau giữa các biến thể.

Ví dụ:

| Biến thể | Tồn kho | Trạng thái giao dịch |
|---|---:|---|
| Áo sơ mi trắng – size M | 12 | Có thể mua |
| Áo sơ mi trắng – size L | 0 | Tạm hết hàng |
| Áo sơ mi xanh – size M | 5 | Có thể mua |
| Áo sơ mi xanh – size L | 0 | Tạm hết hàng |

Không nên đánh dấu toàn bộ Product là OutOfStock nếu một số biến thể vẫn có thể mua. Ngược lại, không được đánh dấu một biến thể cụ thể là InStock khi nó đã hết hàng.

### Trải nghiệm trang

- Cho phép người dùng thấy rõ biến thể nào còn hàng.
- Không cho chọn hoặc đặt mua biến thể không thể giao.
- Cập nhật giá và availability theo biến thể đang chọn.
- Hiển thị thông tin giao hàng theo thị trường.
- Nếu có URL riêng cho biến thể, bảo đảm URL đó tải được trực tiếp và thể hiện đúng lựa chọn.

### Kiến trúc URL biến thể

Google khuyến nghị dùng URL riêng có thể xác định từng biến thể, chẳng hạn đường dẫn /ao-so-mi/xanh hoặc query parameter ?color=green. Nếu dùng query parameter tùy chọn để xác định biến thể, Google khuyến nghị URL không có tham số là canonical. Hãy áp dụng nhất quán giữa internal links, sitemap và canonical. [Hướng dẫn URL thương mại điện tử của Google](https://developers.google.com/search/docs/specialty/ecommerce/designing-a-url-structure-for-ecommerce-sites).

Không tạo hàng trăm URL biến thể chỉ vì mỗi lựa chọn có một tổ hợp filter nếu chúng không có nội dung hoặc giá trị tìm kiếm riêng.

## 6. Đồng bộ tồn kho trên trang, checkout và nguồn dữ liệu

Một lỗi nghiêm trọng là các hệ thống báo trạng thái khác nhau:

- Trang sản phẩm hiển thị còn hàng.
- Dữ liệu có cấu trúc ghi OutOfStock.
- Merchant Center feed ghi InStock.
- Checkout báo không thể giao.
- Hệ thống kho cho biết số lượng bằng 0.

Điều này gây nhầm lẫn cho người mua và có thể khiến sản phẩm bị từ chối trong Merchant Center.

### Nguồn dữ liệu chuẩn

Nên có một nguồn inventory có thẩm quyền để cung cấp trạng thái cho:

- Trang sản phẩm.
- Bộ chọn biến thể.
- Checkout.
- Product structured data.
- Merchant Center feed hoặc API.
- Ứng dụng bán hàng và hệ thống kho.

### Quy trình cập nhật

1. Inventory thay đổi.
2. Hệ thống tính availability theo SKU, biến thể, kho và khu vực giao hàng.
3. Trang sản phẩm cập nhật trạng thái.
4. Structured data cập nhật cùng trạng thái.
5. Merchant Center feed/API được đồng bộ.
6. Checkout kiểm tra lại tồn kho trước khi xác nhận đơn.
7. Hệ thống giám sát phát hiện sai lệch giữa các nguồn.

Google yêu cầu availability nhất quán giữa landing page, dữ liệu sản phẩm, structured data và checkout. Tài liệu Merchant Center cũng yêu cầu dữ liệu cập nhật khi giá và tồn kho thay đổi thường xuyên. [Yêu cầu availability](https://support.google.com/merchants/answer/6324448?hl=en) và [Product data specification](https://support.google.com/merchants/answer/7052112?hl=en).

### Tồn kho theo khu vực

Một sản phẩm có thể có hàng ở một số tỉnh/thành nhưng không giao đến các khu vực khác. Không nên chỉ hiển thị một trạng thái toàn quốc nếu khả năng giao hàng khác nhau.

Hãy xác định rõ:

- Sản phẩm có bán tại thị trường mục tiêu không.
- Có thể giao đến khu vực của người dùng không.
- Giá và thời gian giao có khác nhau không.
- Merchant Center có hỗ trợ regional availability and pricing cho thị trường đó không.
- Trang đích có giải thích hạn chế giao hàng không.

## 7. Product structured data cho trạng thái tồn kho

Với trang sản phẩm phù hợp, Schema.org Product và Offer có thể mô tả giá, tiền tệ và availability. Google hỗ trợ nhiều giá trị Offer.availability, trong đó có:

- https://schema.org/InStock
- https://schema.org/OutOfStock
- https://schema.org/BackOrder
- https://schema.org/PreOrder
- https://schema.org/Discontinued
- https://schema.org/SoldOut
- https://schema.org/LimitedAvailability

Chỉ chọn một trạng thái phù hợp cho mỗi Offer. Không khai báo nhiều giá trị availability cùng lúc. [Google Merchant listing structured data](https://developers.google.com/search/docs/appearance/structured-data/merchant-listing).

### Ví dụ sản phẩm tạm hết hàng

~~~json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy lọc nước Model A",
  "sku": "MODEL-A",
  "offers": {
    "@type": "Offer",
    "url": "https://example.com/san-pham/model-a/",
    "price": "5900000",
    "priceCurrency": "VND",
    "availability": "https://schema.org/OutOfStock"
  }
}
~~~

Ví dụ này giả định giá vẫn được công bố và sản phẩm không nhận đơn ở thời điểm hiện tại. Giá và availability phải khớp với trang. Merchant Center yêu cầu giá vẫn hiển thị rõ trên landing page khi sản phẩm hết hàng.

### Ví dụ sản phẩm backorder

~~~json
{
  "@context": "https://schema.org",
  "@type": "Product",
  "name": "Máy lọc nước Model A",
  "sku": "MODEL-A",
  "offers": {
    "@type": "Offer",
    "url": "https://example.com/san-pham/model-a/",
    "price": "5900000",
    "priceCurrency": "VND",
    "availability": "https://schema.org/BackOrder"
  }
}
~~~

Trang phải hiển thị rõ sản phẩm đang nhận đơn chờ và ngày giao dự kiến theo dữ liệu thực tế. Trong Merchant Center, availability date là thuộc tính riêng cần đồng bộ với landing page.

### Structured data không thay đổi trạng thái giao dịch

Nếu nút mua bị vô hiệu hóa và doanh nghiệp không nhận đơn, không được đánh dấu BackOrder chỉ vì muốn giữ Offer. Markup là bản mô tả dữ liệu thực tế, không phải công cụ điều khiển trạng thái bán hàng.

## 8. Khi sản phẩm ngừng bán vĩnh viễn

Ngừng bán vĩnh viễn khác với hết hàng tạm thời. Cần xác định sản phẩm có còn giá trị cho người tìm kiếm hay không và có một đích thay thế thực sự hay không.

### Trường hợp trang vẫn có giá trị

Có thể giữ URL nếu người dùng vẫn cần:

- Thông số kỹ thuật.
- Hướng dẫn sử dụng.
- Driver, firmware hoặc tài liệu.
- Thông tin bảo hành và sửa chữa.
- Phụ kiện tương thích.
- Đánh giá và câu hỏi thường gặp.
- Thông tin lịch sử sản phẩm.
- Hướng dẫn chuyển sang model mới.

Trang cần thông báo rõ sản phẩm đã ngừng bán, không hiển thị nút mua hoạt động và gợi ý lựa chọn thay thế khi phù hợp. Nếu có Offer, availability phải phản ánh trạng thái Discontinued hoặc trạng thái phù hợp với dữ liệu thực tế. Không giả vờ sản phẩm vẫn đang được bán.

### Trường hợp không còn giá trị

Nếu sản phẩm đã bị loại bỏ, không có nội dung hữu ích, không có tài liệu cần duy trì và không có sản phẩm thay thế tương đương, có thể xóa URL và trả 404 hoặc 410.

Không cần giữ một trang mỏng chỉ có dòng “Sản phẩm không tồn tại” với status 200. Đây là một dạng soft 404.

### Không tự động xóa sản phẩm theo tồn kho

Quy trình xóa hàng loạt khi inventory bằng 0 dễ xóa nhầm sản phẩm chỉ đang chờ nhập. Cần có trạng thái lifecycle riêng như temporarily_unavailable, backorder, discontinued và retired, cùng điều kiện duyệt xóa.

## 9. Khi nào nên giữ trang sản phẩm đã ngừng bán?

Một trang ngừng bán vẫn có thể phục vụ người dùng và hệ thống tìm kiếm nếu nội dung có ích độc lập với khả năng mua.

Các dấu hiệu nên cân nhắc giữ:

- Có lượng truy cập tìm kiếm ổn định.
- Có liên kết ngoài chất lượng.
- Có người dùng tìm mã sản phẩm hoặc model cụ thể.
- Có tài liệu hỗ trợ, phụ kiện hoặc hướng dẫn.
- Có nhu cầu so sánh model cũ với model mới.
- Sản phẩm vẫn được dùng trên thị trường thứ cấp.
- Trang có đánh giá và thông tin lịch sử có giá trị.

Nếu giữ trang:

1. Giữ URL ổn định.
2. Nêu rõ trạng thái ngừng bán.
3. Loại bỏ CTA mua hàng không còn hoạt động.
4. Giữ nội dung kỹ thuật chính xác.
5. Đưa ra sản phẩm kế nhiệm hoặc lựa chọn tương đương.
6. Cập nhật Offer/availability nếu markup vẫn được dùng.
7. Kiểm tra không còn feed hoặc quảng cáo mô tả sản phẩm là có thể mua.

Không giữ trang chỉ để bảo toàn traffic nếu thông tin gây hiểu nhầm hoặc có rủi ro cho người dùng.

## 10. Chọn sản phẩm thay thế và quyết định redirect

Một sản phẩm mới không phải lúc nào cũng là thay thế tương đương cho sản phẩm cũ.

Trước khi redirect, so sánh:

- Chức năng chính.
- Đối tượng sử dụng.
- Kích thước, công suất hoặc cấu hình.
- Khả năng tương thích.
- Mức giá và phân khúc.
- Thương hiệu hoặc dòng sản phẩm.
- Ý định truy vấn mà trang cũ phục vụ.
- Nội dung và mục đích của landing page mới.

| Quan hệ sản phẩm cũ và mới | Hành động phù hợp |
|---|---|
| Model mới thay thế trực tiếp, cùng chức năng và nhu cầu | Có thể 301 URL cũ sang model mới |
| Model mới chỉ gần giống, khác đáng kể | Giữ trang cũ và giới thiệu model mới |
| Có nhiều lựa chọn thay thế | Giữ trang lưu trữ hoặc chuyển đến trang so sánh phù hợp |
| Không có sản phẩm thay thế | Giữ trang hữu ích hoặc trả 404/410 |
| Sản phẩm cũ bị thu hồi vì an toàn | Thông báo rõ, hướng dẫn người dùng và xử lý theo yêu cầu pháp lý/an toàn |

Không redirect mọi sản phẩm hết hàng sang trang chủ hoặc danh mục rộng. Nếu trang đích không tương đương, Google có thể xem chuyển hướng đó là soft 404 và người dùng không tìm thấy điều họ cần. Google khuyến nghị dùng 301 khi trang hoặc nội dung có một nơi thay thế rõ ràng; nếu không còn thay thế, trả 404 hoặc 410. [Troubleshoot Google Search crawling errors](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors).

## 11. Phân biệt 301, 404 và 410

HTTP status code là tín hiệu quan trọng khi sản phẩm hoặc danh mục bị loại bỏ.

| Status | Ý nghĩa | Dùng khi |
|---|---|---|
| 200 OK | Trang tồn tại và hoạt động | Trang sản phẩm hết hàng nhưng vẫn hữu ích; trang lưu trữ |
| 301 Moved Permanently | URL đã chuyển vĩnh viễn | Có URL thay thế tương đương |
| 302/307 | Chuyển hướng tạm thời | Thay đổi tạm thời, URL cũ vẫn là đích chính về lâu dài |
| 404 Not Found | Không tìm thấy tài nguyên | URL không còn tồn tại và không có thay thế |
| 410 Gone | Tài nguyên đã bị gỡ bỏ có chủ đích | URL bị xóa vĩnh viễn, không có thay thế |

Google xử lý 404 và 410 tương tự về việc loại URL khỏi chỉ mục. 410 có thể khiến URL được crawl lại ít thường xuyên hơn, nhưng không cần chọn 410 chỉ để “xóa nhanh”. 404 là phản hồi bình thường cho URL không tồn tại.

### Tránh soft 404

Soft 404 xảy ra khi URL hiển thị thông báo không tồn tại hoặc gần như không có nội dung nhưng server vẫn trả 200. Một số ví dụ:

- Trang sản phẩm chỉ còn dòng “Không tìm thấy sản phẩm” nhưng trả 200.
- Trang danh mục rỗng không có nội dung hữu ích.
- URL bị xóa nhưng CMS render trang lỗi với status 200.
- Redirect mọi sản phẩm cũ về trang chủ.

Nếu trang không còn tồn tại và không có nội dung thay thế, hãy trả 404 hoặc 410 thực sự. Không chặn URL lỗi bằng robots.txt vì Google cần crawl để thấy status code và xử lý URL. [Google hướng dẫn xử lý soft 404 và URL đã xóa](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors).

## 12. Xử lý danh mục tạm thời không có sản phẩm

Danh mục có thể rỗng do tồn kho, mùa vụ, bộ lọc, thay đổi nguồn hàng hoặc sản phẩm đang được chuyển giữa các kho.

Không nên tự động xóa danh mục mỗi khi số sản phẩm bằng 0.

### Danh mục rỗng tạm thời

Nếu danh mục sẽ có sản phẩm trở lại:

- Giữ URL nếu đây vẫn là danh mục quan trọng.
- Giữ nội dung giới thiệu và thông tin hữu ích.
- Nêu rõ hiện chưa có sản phẩm.
- Gợi ý danh mục gần nhất hoặc lựa chọn thay thế.
- Cung cấp thông báo khi có sản phẩm mới nếu có chức năng.
- Tránh hiển thị các bộ lọc tạo trang rỗng vô nghĩa.
- Theo dõi thời gian và số lần danh mục rơi vào trạng thái rỗng.

Nếu trang vẫn có nội dung độc lập và đáp ứng nhu cầu người dùng, có thể tiếp tục index. Nếu không còn sản phẩm và nội dung gần như trống, hãy cân nhắc noindex cho đến khi trang có giá trị trở lại.

### Danh mục rỗng vĩnh viễn

Nếu doanh nghiệp đã ngừng kinh doanh loại sản phẩm đó và danh mục bị xóa khỏi điều hướng, có thể trả 404. Nếu có danh mục mới thay thế với cùng nhu cầu và nội dung phù hợp, có thể 301 sang danh mục mới.

Google khuyến nghị không liên kết hoặc index các danh mục không có nội dung hữu ích; danh mục không có sản phẩm có thể dùng noindex, hoặc trả 404 nếu website loại bỏ hẳn danh mục khỏi tìm kiếm và điều hướng. [Hướng dẫn URL thương mại điện tử](https://developers.google.com/search/docs/specialty/ecommerce/designing-a-url-structure-for-ecommerce-sites).

## 13. Quản lý danh mục theo mùa vụ

Danh mục mùa vụ như đồ Tết, trang phục mùa đông, quà Giáng sinh hoặc thiết bị du lịch có thể có nhu cầu theo chu kỳ.

Không nên xóa URL sau mỗi mùa nếu danh mục sẽ quay lại.

### Cách quản lý

- Duy trì URL ổn định qua các mùa.
- Cập nhật nội dung, sản phẩm và hình ảnh theo mùa hiện tại.
- Khi hết mùa, có thể giữ trang với nội dung hữu ích hoặc sản phẩm liên quan.
- Không để trang hiển thị sản phẩm hết hàng như thể có thể mua.
- Cập nhật liên kết từ trang chủ và các chiến dịch khi mùa mới bắt đầu.
- Không tạo một URL mới cho mỗi năm nếu nội dung có thể cập nhật trên URL hiện tại.
- Nếu có trang lưu trữ theo năm vì nhu cầu thực tế, phân biệt rõ trang hiện hành và trang lịch sử.

### Ví dụ

Một danh mục /qua-tet/ có thể giữ nguyên qua nhiều năm. Khi hết mùa, trang có thể hiển thị nội dung về bộ sưu tập năm trước, thông báo thời điểm cập nhật tiếp theo và liên kết đến các nhóm quà tặng đang bán. Khi mùa mới đến, cập nhật danh mục trên cùng URL.

Cách này giữ tính liên tục cho người dùng và tránh tạo nhiều URL cạnh tranh với cùng ý định tìm kiếm.

## 14. Thay đổi tên hoặc slug danh mục

Đổi tên danh mục không nhất thiết yêu cầu đổi URL. Hãy tách thay đổi nhãn điều hướng khỏi thay đổi đường dẫn.

### Khi chỉ đổi tên hiển thị

Ví dụ:

- Tên cũ: “Thiết bị gia dụng”.
- Tên mới: “Điện gia dụng”.

Nếu URL hiện tại vẫn rõ ràng và phù hợp, có thể giữ nguyên URL, chỉ cập nhật:

- H1 và title.
- Nội dung giới thiệu.
- Breadcrumb.
- Menu và liên kết nội bộ.
- Structured data phù hợp.
- Anchor text từ các trang liên quan.

### Khi cần đổi slug

1. Lập mapping URL cũ → URL mới.
2. Tạo 301 trực tiếp từ URL cũ sang URL mới.
3. Cập nhật internal links.
4. Cập nhật canonical.
5. Cập nhật sitemap.
6. Cập nhật feed hoặc hệ thống tích hợp có sử dụng URL.
7. Kiểm tra không có redirect chain hoặc vòng lặp.
8. Theo dõi crawl, index và traffic sau chuyển đổi.

Không đổi slug chỉ để thêm từ khóa nếu URL hiện tại đã hoạt động tốt và không có lý do kiến trúc rõ ràng.

## 15. Gộp nhiều danh mục thành một

Một website có thể có các danh mục chồng lấn hoặc quá nhỏ. Ví dụ “Máy lọc nước gia đình” và “Máy lọc nước căn hộ” có thể được gộp nếu cùng phục vụ một nhu cầu và sản phẩm không còn đủ khác biệt.

### Trước khi gộp

- So sánh ý định tìm kiếm của từng danh mục.
- Xem truy vấn và landing page traffic.
- Kiểm tra sản phẩm và thuộc tính phân loại.
- Xem liên kết nội bộ và liên kết ngoài.
- Xác định nội dung nào cần chuyển sang trang mới.
- Đánh giá danh mục có thể tiếp tục tồn tại như filter hay không.

### Khi gộp

- Chọn URL đích phù hợp nhất.
- Hợp nhất nội dung hữu ích.
- Chuyển sản phẩm và breadcrumb.
- Redirect 301 các URL cũ nếu nội dung thực sự tương đương.
- Cập nhật menu, internal links và sitemap.
- Kiểm tra canonical và pagination.
- Theo dõi các query cũ và mới.

Không gộp hai danh mục chỉ vì tên gần giống nhau. Nếu ý định khác nhau, việc gộp có thể làm trang mới mất tính liên quan.

## 16. Tách một danh mục thành nhiều danh mục

Tách danh mục có thể cần thiết khi lượng sản phẩm tăng hoặc người dùng có các nhu cầu khác nhau.

Ví dụ danh mục “Laptop” có thể được chia thành:

- Laptop văn phòng.
- Laptop gaming.
- Laptop đồ họa.
- Laptop học tập.

### Cấu trúc sau khi tách

- Trang cha vẫn tồn tại và giới thiệu các nhóm.
- Mỗi danh mục con có URL ổn định.
- Sản phẩm được liên kết từ danh mục phù hợp.
- Breadcrumb phản ánh quan hệ điều hướng.
- Menu và internal links được cập nhật.
- Sitemap chỉ chứa các URL chuẩn, có giá trị.
- Không tạo danh mục con quá mỏng hoặc chỉ có một sản phẩm nếu không có lý do người dùng.

Nếu URL danh mục cha thay đổi hoặc bị loại bỏ, cần đánh giá riêng. Không redirect trang cha sang một danh mục con khi nội dung đích chỉ đại diện một phần nhu cầu cũ. Có thể giữ trang cha làm trang tổng hợp nếu nó vẫn hữu ích.

## 17. Quản lý URL sản phẩm không phụ thuộc danh mục

Một lỗi kiến trúc thường gặp là URL sản phẩm chứa đường dẫn đầy đủ của danh mục:

- /dien-gia-dung/may-loc-nuoc/model-a/
- /do-gia-dung/loc-nuoc/model-a/

Khi sản phẩm chuyển danh mục, URL có thể phải thay đổi dù bản thân sản phẩm không thay đổi.

### Thiết kế ổn định hơn

Có thể dùng URL sản phẩm độc lập với cây danh mục:

- /san-pham/model-a/
- /product/model-a/

Danh mục trở thành quan hệ điều hướng và phân loại trong hệ thống nội dung. Một sản phẩm có thể xuất hiện ở nhiều danh mục mà không cần tạo nhiều URL cho cùng một nội dung.

### Lợi ích

- Chuyển sản phẩm giữa các danh mục không bắt buộc đổi URL.
- Giảm redirect khi taxonomy thay đổi.
- Tránh nhiều URL sản phẩm trùng nội dung.
- Dễ quản lý canonical và structured data.
- Duy trì liên kết ngoài và lịch sử tìm kiếm.

Không cần di chuyển URL cũ chỉ để đạt cấu trúc lý tưởng nếu website hiện tại đã ổn định. Thay đổi lớn chỉ nên thực hiện khi lợi ích kiến trúc đủ rõ và có kế hoạch migration.

## 18. Sản phẩm xuất hiện trong nhiều danh mục

Một sản phẩm có thể thuộc nhiều danh mục, chẳng hạn máy pha cà phê xuất hiện trong “Máy pha cà phê”, “Thiết bị nhà bếp” và “Quà tặng”.

Không tạo một URL sản phẩm riêng cho mỗi danh mục nếu nội dung giống nhau.

### Cách triển khai

- Dùng một URL sản phẩm chính.
- Cho phép nhiều danh mục liên kết đến cùng URL.
- Chọn breadcrumb đại diện hợp lý theo quy tắc điều hướng.
- Dùng canonical tự tham chiếu cho URL sản phẩm chính.
- Đảm bảo internal links trỏ đến URL chuẩn.
- Nếu trang có các tham số hoặc path khác nhau chỉ để thay đổi ngữ cảnh danh mục, hợp nhất hoặc canonical hóa nhất quán.

Không nên dùng canonical để ép mọi trang có nội dung khác nhau về cùng một URL. Canonical dành cho các URL trùng lặp hoặc rất tương đồng, không phải công cụ thay thế thiết kế thông tin.

## 19. Breadcrumb và cấu trúc liên kết sau khi thay đổi danh mục

Google phân tích mối quan hệ giữa các trang thông qua liên kết. Menu, breadcrumb và liên kết giữa danh mục/sản phẩm giúp công cụ hiểu cấu trúc website và mức độ quan trọng tương đối của trang.

Sau khi đổi danh mục:

- Cập nhật breadcrumb trên trang sản phẩm.
- Cập nhật đường dẫn từ menu đến danh mục mới.
- Cập nhật liên kết từ danh mục cha đến danh mục con.
- Đảm bảo sản phẩm quan trọng có thể được tìm thấy qua các liên kết chuẩn.
- Không để sản phẩm chỉ có thể tìm thấy qua ô tìm kiếm nội bộ.
- Dùng thẻ anchor có href cho liên kết điều hướng.
- Loại bỏ liên kết nội bộ trỏ đến URL 301 hoặc 404 khi có thể.

Google khuyến nghị điều hướng theo chuỗi menu → danh mục → danh mục con → sản phẩm và liên kết crawlable để khám phá sản phẩm. [Help Google understand your ecommerce website structure](https://developers.google.com/search/docs/specialty/ecommerce/help-google-understand-your-ecommerce-site-structure).

### Breadcrumb không nhất thiết phải sao chép đường dẫn URL

URL sản phẩm có thể độc lập với danh mục. Breadcrumb vẫn thể hiện ngữ cảnh điều hướng mà người dùng đang sử dụng. Điều quan trọng là cấu trúc hiển thị và dữ liệu có cấu trúc phải nhất quán, không tạo ra các đường dẫn giả hoặc mâu thuẫn.

## 20. Quản lý bộ lọc và trang danh mục phát sinh từ query parameters

Bộ lọc thương mại điện tử có thể tạo ra rất nhiều URL:

- /ao-thun?color=black
- /ao-thun?size=m
- /ao-thun?color=black&size=m
- /ao-thun?sort=price-asc
- /ao-thun?page=2

Không phải mọi tổ hợp đều có giá trị tìm kiếm riêng.

| Loại URL | Giá trị có thể có | Hướng xử lý |
|---|---|---|
| Filter có nhu cầu tìm kiếm rõ và sản phẩm riêng | Có thể cao | Cân nhắc landing page indexable riêng |
| Filter kết hợp nhiều thuộc tính nhỏ | Thường thấp | Tránh tạo quá nhiều URL crawl/index |
| Sort order | Thường không tạo nội dung mới | Canonical hoặc kiểm soát theo kiến trúc |
| Session/tracking parameter | Không có giá trị nội dung | Không đưa vào internal links |
| Pagination | Có danh sách nội dung khác | Mỗi trang cần URL riêng và liên kết crawlable |

### Nguyên tắc

- Chỉ index các trang lọc có nhu cầu và nội dung hữu ích.
- Không để crawler khám phá vô hạn tổ hợp filter.
- Dùng URL parameter rõ ràng.
- Giữ canonical, sitemap và internal links nhất quán.
- Không chặn tài nguyên quan trọng hoặc trang cần đọc noindex bằng robots.txt.
- Theo dõi crawl stats và số URL phát sinh.

Google có tài liệu riêng về quản lý crawl faceted navigation. Hãy chọn chiến lược theo mức độ giá trị tìm kiếm của từng filter, không dùng một quy tắc cho toàn bộ filter.

## 21. Sitemap khi sản phẩm và danh mục thay đổi

Sitemap cần phản ánh những URL chuẩn mà website muốn Google khám phá.

### Khi sản phẩm hết hàng tạm thời

Nếu trang vẫn indexable và hữu ích, tiếp tục giữ URL trong sitemap. Không xóa URL chỉ vì tồn kho về 0.

### Khi sản phẩm ngừng bán

- Nếu giữ trang indexable: giữ URL trong sitemap.
- Nếu redirect: bỏ URL cũ, đưa URL mới vào sitemap.
- Nếu trả 404/410: bỏ URL đã xóa khỏi sitemap.
- Nếu noindex: không đưa URL đó vào sitemap.

### Khi danh mục thay đổi

- Cập nhật URL mới và loại URL cũ đã chuyển hướng.
- Đảm bảo sitemap không chứa URL redirect hoặc canonical sang URL khác.
- Cập nhật lastmod khi nội dung thực sự thay đổi.
- Không tăng lastmod chỉ vì chạy một job đồng bộ tồn kho không làm thay đổi nội dung có ý nghĩa.
- Không gửi lại cùng sitemap không thay đổi liên tục với kỳ vọng ép Google crawl ngay.

Sitemap là tín hiệu khám phá, không phải lệnh buộc Google lập chỉ mục. Google có thể mất thời gian để crawl và xử lý các thay đổi.

## 22. Internal links và sản phẩm thay thế

Khi sản phẩm hết hàng hoặc ngừng bán, cần giúp người dùng tiếp tục hành trình.

Các lựa chọn có thể gồm:

- Sản phẩm cùng dòng còn hàng.
- Model kế nhiệm.
- Sản phẩm có chức năng tương đương.
- Danh mục liên quan.
- Phụ kiện tương thích.
- Bài hướng dẫn hoặc bảng so sánh.
- Form thông báo khi có hàng.

### Đề xuất thay thế phải có căn cứ

Không gợi ý sản phẩm chỉ vì nó có cùng danh mục. Hãy so sánh các thuộc tính quan trọng như kích thước, công suất, hệ điều hành, khả năng tương thích, phân khúc và giá.

Nếu sản phẩm cũ ngừng bán do lỗi an toàn, không đề xuất model mới như thể mọi tính năng và rủi ro đều giống nhau. Trang cần thông báo và hướng dẫn phù hợp.

### Liên kết nội bộ sau khi xóa

- Cập nhật card sản phẩm trong danh mục.
- Cập nhật bài viết và hướng dẫn liên quan.
- Cập nhật trang so sánh.
- Cập nhật bộ lọc và menu.
- Loại bỏ liên kết đến URL 404/410.
- Dùng liên kết trực tiếp đến URL mới thay vì qua redirect.

## 23. Điều chỉnh nội dung trang sản phẩm khi hết hàng

Một trang hết hàng nên trả lời được những câu hỏi thực tế của người mua:

- Sản phẩm có còn bán không?
- Khi nào có hàng lại?
- Có thể đặt trước hoặc đặt hàng chờ không?
- Có phiên bản khác không?
- Có sản phẩm tương đương không?
- Có thể đăng ký nhận thông báo không?
- Tài liệu hoặc bảo hành của sản phẩm còn hiệu lực không?

### Nội dung nên giữ

- Tên và mã sản phẩm.
- Mô tả và thông số.
- Hình ảnh thật.
- Hướng dẫn và tài liệu.
- Đánh giá thực tế.
- Thông tin bảo hành.
- Phụ kiện tương thích.

### Nội dung cần cập nhật

- Availability.
- Giá và khuyến mại.
- CTA mua hàng.
- Thời gian giao.
- Banner hết hàng.
- Lựa chọn thay thế.
- Trạng thái biến thể.
- Dữ liệu có cấu trúc và feed.

Không giữ giá khuyến mại đã hết hạn hoặc thông tin giao hàng cũ. Nếu giá không còn được áp dụng, cập nhật hoặc bỏ phần giá khỏi giao diện theo chính sách bán hàng.

## 24. Quản lý đánh giá và câu hỏi khi sản phẩm ngừng bán

Đánh giá và câu hỏi của khách hàng có thể vẫn hữu ích cho người tìm kiếm sản phẩm cũ. Không nên xóa tự động chỉ vì sản phẩm không còn được bán.

Tuy nhiên, cần:

- Giữ đánh giá gắn đúng sản phẩm và biến thể.
- Không chuyển review của model cũ sang model mới nếu sản phẩm khác biệt.
- Ghi rõ sản phẩm đã ngừng bán.
- Không hiển thị review của phiên bản khác như review của sản phẩm hiện tại.
- Duy trì câu trả lời hỗ trợ nếu vẫn có người dùng sản phẩm.
- Ẩn hoặc xử lý nội dung vi phạm theo chính sách.
- Không tạo AggregateRating giả hoặc tổng hợp đánh giá giữa các model khác nhau.

Nếu chuyển trang cũ sang model mới, cần bảo đảm nội dung đánh giá không bị gán sai thực thể.

## 25. Quản lý dữ liệu Merchant Center khi hết hàng và ngừng bán

Nếu doanh nghiệp sử dụng Merchant Center, cần đồng bộ dữ liệu sản phẩm giữa feed/API và landing page.

| Merchant Center | Ý nghĩa | Giá trị Schema.org tương ứng |
|---|---|---|
| in_stock | Có thể đặt mua và giao | InStock |
| out_of_stock | Không nhận đơn hoặc không có hàng | OutOfStock, SoldOut hoặc Discontinued tùy ngữ cảnh |
| preorder | Sản phẩm mới chưa phát hành nhưng nhận đặt trước | PreOrder hoặc PreSale |
| backorder | Sản phẩm hiện không có hàng nhưng vẫn nhận đơn | BackOrder |

build_to_order là giá trị dành cho Vehicle ads theo tài liệu Merchant Center, không nên dùng như một trạng thái chung cho mọi loại sản phẩm.

### Khi tạm dừng hiển thị sản phẩm

Nếu sản phẩm vẫn còn bán nhưng doanh nghiệp chỉ muốn tạm ngừng một destination quảng cáo hoặc listing, hãy sử dụng thuộc tính pause hoặc excluded destination phù hợp. Không dùng out_of_stock như một cách ẩn sản phẩm khi sản phẩm vẫn có thể mua.

Google cũng lưu ý không nên xóa item khỏi Merchant Center chỉ vì tạm ngừng nhận đơn hoặc tạm thời không muốn hiển thị. Có thể dùng pause; nếu sản phẩm thực sự không nhận đơn và không có hàng, cập nhật availability thành out of stock. [Merchant Center Availability](https://support.google.com/merchants/answer/6324448?hl=en).

### Khi sản phẩm ngừng bán

- Cập nhật availability phù hợp.
- Không tiếp tục gửi giá hoặc tồn kho sai.
- Nếu item không còn được bán và không có offer, đánh giá việc dừng hoặc xóa item khỏi feed theo hướng dẫn Merchant Center.
- Nếu trang được giữ để hỗ trợ người dùng, bảo đảm nội dung và trạng thái trang không gây hiểu nhầm.
- Nếu có sản phẩm thay thế, tạo item và URL mới riêng, không tái sử dụng sai mã sản phẩm cũ.

## 26. Theo dõi biến động bằng Search Console và analytics

Sau khi thay đổi trạng thái sản phẩm hoặc danh mục, cần theo dõi cả dữ liệu tìm kiếm và hành vi kinh doanh.

### Search Console

Theo dõi:

- Clicks và impressions theo URL sản phẩm.
- Query liên quan đến model và mã sản phẩm.
- Pages có giảm traffic sau redirect.
- Trạng thái Page Indexing.
- Soft 404 và Not found.
- Canonical được Google chọn.
- Các URL mới có được crawl hay không.

### Analytics và hệ thống thương mại

Theo dõi:

- Sessions trên trang sản phẩm.
- Add to cart và purchase.
- Click thông báo khi có hàng.
- Click vào sản phẩm thay thế.
- Search nội bộ sau khi người dùng vào trang hết hàng.
- Tỷ lệ thoát hoặc engagement.
- Revenue và conversion theo sản phẩm/danh mục.
- Tỷ lệ hủy đơn do sai tồn kho.

### Đọc dữ liệu theo nhóm

Không chỉ xem toàn website. Tạo nhóm:

- Hết hàng tạm thời.
- Backorder/preorder.
- Ngừng bán có thay thế.
- Ngừng bán không thay thế.
- Danh mục rỗng tạm thời.
- Danh mục được gộp/tách.
- URL đã redirect.
- URL trả 404/410.

So sánh theo khoảng thời gian tương đương và ghi nhận mùa vụ, giá, khuyến mại, tồn kho và chiến dịch.

## 27. Quy trình migration khi thay đổi cấu trúc danh mục

Thay đổi taxonomy lớn có thể ảnh hưởng hàng trăm hoặc hàng nghìn URL. Cần có bản đồ chuyển đổi trước khi triển khai.

### Giai đoạn chuẩn bị

1. Xuất danh sách URL danh mục và sản phẩm hiện tại.
2. Thu thập clicks, impressions, traffic, conversion và liên kết ngoài.
3. Xác định URL giữ nguyên, đổi, gộp, tách hoặc xóa.
4. Thiết kế taxonomy và URL mới.
5. Lập mapping một-một hoặc nhiều-một có căn cứ.
6. Kiểm tra nội dung trang đích mới.
7. Chuẩn bị redirect rules và phương án rollback.
8. Kiểm tra canonical, breadcrumb, sitemap và internal links.

### Khi triển khai

1. Publish danh mục và sản phẩm mới.
2. Cấu hình 301 cho URL có thay thế tương đương.
3. Trả 404/410 cho URL không còn tồn tại và không có thay thế.
4. Cập nhật internal links.
5. Cập nhật canonical.
6. Cập nhật sitemap.
7. Cập nhật Merchant Center feed và các tích hợp.
8. Kiểm tra status code và redirect chain.

### Sau triển khai

- Crawl lại danh sách URL cũ và mới.
- Kiểm tra các redirect và vòng lặp.
- Dùng URL Inspection cho URL quan trọng.
- Theo dõi Page Indexing và soft 404.
- Theo dõi traffic ở URL cũ và mới.
- Kiểm tra conversion và lỗi checkout.
- Sửa liên kết nội bộ còn trỏ URL cũ.
- Giữ redirect trong thời gian dài, không xóa ngay sau khi Google bắt đầu index URL mới.

Google khuyến nghị lập URL mapping, cập nhật internal links, canonical và sitemap khi chuyển URL. Các thay đổi lớn có thể gây biến động tạm thời trong Search trong khi Google crawl và xử lý lại URL. [Site moves and URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes).

## 28. Ví dụ thực hành: sản phẩm tạm hết hàng trong ba tuần

Tình huống giả định:

Một cửa hàng có trang máy lọc nước Model A. Sản phẩm bán tốt, URL có traffic tìm kiếm ổn định và được nhiều bài hướng dẫn liên kết đến. Kho hiện có 0 sản phẩm, dự kiến nhập lại sau ba tuần. Doanh nghiệp không nhận đơn trong thời gian này.

### Cách xử lý

1. Giữ nguyên URL sản phẩm.
2. Giữ HTTP 200 vì trang vẫn hữu ích.
3. Hiển thị “Tạm hết hàng” và ngày dự kiến nhập nếu đã xác nhận.
4. Vô hiệu hóa nút mua.
5. Cung cấp đăng ký nhận thông báo.
6. Gợi ý Model B nếu thật sự phù hợp.
7. Cập nhật Offer availability thành OutOfStock.
8. Đồng bộ Merchant Center availability thành out_of_stock.
9. Giữ trang trong sitemap nếu vẫn indexable.
10. Theo dõi trạng thái và chuyển lại InStock khi hàng đã sẵn sàng bán.

### Tiêu chí hoàn tất

- Người dùng không thể đặt mua nhầm.
- Tồn kho trên trang, structured data, feed và checkout nhất quán.
- URL không bị xóa hoặc redirect không cần thiết.
- Khi có hàng, trạng thái được cập nhật đồng bộ.
- Không còn ngày nhập dự kiến cũ sau khi lịch thay đổi.

## 29. Ví dụ thực hành: sản phẩm ngừng bán và có model kế nhiệm

Tình huống giả định:

Model A đã ngừng sản xuất. Model B thay thế, nhưng có một số khác biệt về kích thước và tính năng. Trang Model A có nhiều liên kết từ bài hướng dẫn và vẫn nhận truy vấn theo tên model cũ.

### Phân tích

Model B có liên quan nhưng không hoàn toàn giống Model A. Redirect trực tiếp có thể khiến người dùng tìm thông số cũ bị đưa đến trang không đáp ứng nhu cầu.

### Cách xử lý

1. Giữ trang Model A.
2. Ghi rõ model đã ngừng bán.
3. Giữ thông số và hướng dẫn chính xác.
4. Thêm phần so sánh Model A và Model B.
5. Nêu rõ điểm khác biệt và khả năng tương thích.
6. Loại bỏ CTA mua Model A.
7. Liên kết sang Model B với nhãn “Model kế nhiệm”.
8. Cập nhật Offer/availability theo trạng thái thực tế nếu còn markup.
9. Theo dõi truy vấn model cũ và lượt click sang Model B.

### Tiêu chí hoàn tất

- Trang cũ vẫn trả lời được nhu cầu về Model A.
- Người dùng hiểu rõ Model A không còn bán.
- Model B không bị mô tả sai là sản phẩm giống hệt.
- Không chuyển hướng gây mất ngữ cảnh.
- Hành trình hỗ trợ và phụ kiện vẫn hoạt động.

## 30. Ví dụ thực hành: gộp danh mục và đổi URL

Tình huống giả định:

Website có hai danh mục /may-pha-ca-phe-gia-dinh/ và /may-pha-ca-phe-mini/. Phân tích nội dung cho thấy danh mục mini là một nhóm sản phẩm thuộc danh mục gia đình và không còn khác biệt đủ lớn để duy trì trang riêng. Doanh nghiệp quyết định gộp danh mục mini vào danh mục gia đình.

### Cách xử lý

1. Đánh giá truy vấn và traffic của cả hai trang.
2. Hợp nhất nội dung hữu ích vào trang danh mục chính.
3. Chuyển các sản phẩm phù hợp sang danh mục chính.
4. Redirect 301 URL mini sang URL gia đình nếu trang đích đáp ứng cùng nhu cầu.
5. Cập nhật menu, breadcrumb và internal links.
6. Xóa URL cũ khỏi sitemap.
7. Giữ URL mới trong sitemap.
8. Kiểm tra không có redirect chain.
9. Theo dõi clicks, impressions, query và conversion của URL mới.

### Tiêu chí hoàn tất

- URL cũ chuyển trực tiếp đến URL tương đương.
- Danh mục mới có nội dung đủ rõ.
- Không còn internal link đến URL cũ.
- Canonical và sitemap nhất quán.
- Không xuất hiện soft 404 hoặc vòng lặp redirect.

## 31. Ưu tiên công việc khi có nhiều URL thay đổi

Với website lớn, không thể xử lý mọi URL theo cùng mức ưu tiên. Hãy xếp hạng theo rủi ro và giá trị.

| Nhóm URL | Tín hiệu cần xem | Ưu tiên |
|---|---|---|
| Sản phẩm bán tốt vừa hết hàng | Traffic, revenue, nhu cầu tìm kiếm, thời gian nhập lại | Cao |
| Sản phẩm ngừng bán có nhiều backlink | Liên kết ngoài, traffic thương hiệu, nội dung hỗ trợ | Cao |
| Danh mục chính được gộp hoặc đổi URL | Traffic, số sản phẩm, internal links, truy vấn | Rất cao |
| Sản phẩm hết hàng lâu, ít traffic | Nhu cầu còn lại, có thay thế hay không | Theo giá trị |
| URL filter rỗng hàng loạt | Số lượng URL, crawl và index bloat | Theo phạm vi |
| Trang sản phẩm cũ không có nội dung và không có thay thế | Lỗi crawl và liên kết nội bộ | Có thể xử lý theo lô |

Một cách chấm điểm nội bộ có thể kết hợp mức độ quan trọng kinh doanh, lượng traffic và impression, số lượng liên kết nội bộ/ngoài, giá trị nội dung còn lại, mức độ tương đương của URL thay thế, rủi ro cho người mua nếu dữ liệu sai, công sức triển khai và kiểm thử.

Không dùng một điểm tổng hợp để thay thế quyết định thủ công đối với sản phẩm có yêu cầu pháp lý, an toàn hoặc cam kết giao hàng đặc biệt.

## 32. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Xóa URL ngay khi tồn kho bằng 0 | Mất trang có giá trị và tạo 404 không cần thiết | Phân biệt hết hàng tạm thời với ngừng bán |
| Hiển thị InStock khi không thể giao | Người dùng bị đánh lừa, dữ liệu sản phẩm sai | Đồng bộ inventory và availability |
| Dùng PreOrder cho sản phẩm cũ đang hết hàng | Sai ý nghĩa trạng thái | Dùng BackOrder nếu vẫn nhận đơn chờ |
| Dùng BackOrder nhưng không nêu ngày giao | Thiếu thông tin cam kết | Hiển thị availability date rõ ràng |
| Đánh dấu toàn bộ sản phẩm hết hàng khi chỉ một size hết | Mất cơ hội bán biến thể còn hàng | Quản lý availability theo biến thể |
| Redirect sản phẩm cũ về trang chủ | Không đáp ứng nhu cầu và có thể thành soft 404 | Chỉ redirect đến nội dung tương đương |
| Redirect mọi model cũ sang model mới | Mất khác biệt về thông số và nhu cầu | Đánh giá mức tương đương |
| Giữ trang rỗng trả 200 | Soft 404 và trải nghiệm kém | Bổ sung giá trị, noindex hoặc 404 |
| Xóa danh mục theo mùa mỗi năm | URL và tín hiệu tìm kiếm không ổn định | Duy trì URL theo mùa nếu còn nhu cầu |
| Đổi slug không mapping | Mất liên kết và phát sinh lỗi | Lập URL mapping và 301 |
| Chỉ cập nhật trang, quên feed | Merchant Center nhận dữ liệu không nhất quán | Đồng bộ trang, checkout, structured data và feed |
| Đưa URL redirect vào sitemap | Lãng phí tín hiệu khám phá | Chỉ đưa URL chuẩn indexable |
| Để internal links trỏ qua redirect | Tạo đường đi dài và khó bảo trì | Cập nhật liên kết đến URL cuối |
| Xóa review của sản phẩm cũ | Mất thông tin hữu ích | Giữ đánh giá gắn đúng model khi phù hợp |
| Dùng canonical để gộp trang khác ý định | Google có thể bỏ qua tín hiệu hoặc chọn URL khác | Chỉ canonical nội dung trùng/tương đồng |
| Dùng robots.txt để xử lý URL đã xóa | Google không đọc được 404/410 | Cho phép crawl để thấy status code |
| Không kiểm tra soft 404 | URL lỗi vẫn trả 200 | Kiểm tra response và nội dung render |
| Không theo dõi sau migration | Không phát hiện traffic và conversion giảm | Theo dõi Search Console, analytics và server logs |

## 33. Checklist xử lý vòng đời sản phẩm

### Hết hàng tạm thời

- [ ] Đã xác nhận sản phẩm sẽ nhập lại hay chưa.
- [ ] Đã xác định có nhận đơn chờ hay không.
- [ ] URL sản phẩm vẫn hoạt động nếu trang còn hữu ích.
- [ ] Trạng thái hết hàng hiển thị rõ.
- [ ] Nút mua phản ánh đúng khả năng đặt hàng.
- [ ] Ngày dự kiến chỉ hiển thị khi có căn cứ.
- [ ] Biến thể còn hàng và hết hàng được phân biệt.
- [ ] Structured data và Merchant Center được cập nhật.
- [ ] Checkout kiểm tra lại tồn kho.

### Ngừng bán

- [ ] Đã xác nhận ngừng bán vĩnh viễn.
- [ ] Đã tìm sản phẩm thay thế tương đương.
- [ ] Đã đánh giá traffic, backlink và giá trị hỗ trợ.
- [ ] Đã quyết định giữ trang, redirect hay 404/410.
- [ ] Nếu giữ trang, trạng thái ngừng bán được hiển thị rõ.
- [ ] Không còn CTA hoặc dữ liệu bán hàng sai.
- [ ] Review và thông số vẫn gắn đúng model.
- [ ] Feed và structured data phản ánh trạng thái thực.

### Thay đổi danh mục

- [ ] Đã xác định URL giữ nguyên, đổi, gộp, tách hoặc xóa.
- [ ] Đã phân tích truy vấn và giá trị của danh mục cũ.
- [ ] Đã có URL mapping.
- [ ] Redirect chỉ trỏ đến trang tương đương.
- [ ] Breadcrumb, menu và internal links được cập nhật.
- [ ] Canonical và sitemap nhất quán.
- [ ] Không còn liên kết nội bộ đến URL lỗi.
- [ ] Đã kiểm tra redirect chain và soft 404.

### Theo dõi sau triển khai

- [ ] Đã kiểm tra status code và rendered content.
- [ ] Đã kiểm tra URL quan trọng bằng Search Console.
- [ ] Đã theo dõi Page Indexing và canonical.
- [ ] Đã kiểm tra Merchant Center diagnostics.
- [ ] Đã so sánh traffic, conversion và revenue.
- [ ] Đã kiểm tra lỗi checkout và sai tồn kho.
- [ ] Đã lưu mapping, thời điểm deploy và owner.

## 34. Kết luận

Quản lý sản phẩm hết hàng, ngừng bán và thay đổi danh mục là bài toán vòng đời URL, dữ liệu thương mại và trải nghiệm người dùng. Sản phẩm hết hàng tạm thời thường nên giữ trang nếu còn giá trị, đồng thời cập nhật availability và lựa chọn thay thế. Backorder và preorder phải phản ánh đúng việc nhận đơn cùng ngày giao dự kiến. Sản phẩm ngừng bán cần được đánh giá theo giá trị còn lại và mức độ tương đương của sản phẩm thay thế; chỉ redirect khi có đích phù hợp, còn URL không có nội dung hoặc thay thế cần trả 404/410 thực sự. Danh mục rỗng, đổi tên, gộp hoặc tách phải được xử lý theo nhu cầu tìm kiếm và cấu trúc điều hướng. Cuối cùng, đồng bộ trang, checkout, structured data, Merchant Center, canonical, internal links và sitemap; sau triển khai theo dõi cả index, traffic và chuyển đổi. Cách tiếp cận theo vòng đời giúp giữ lại những URL có ích, loại bỏ URL không còn giá trị và tránh làm sai lệch thông tin bán hàng.

## Tài liệu tham khảo chính thức

- [Google Search Central – Merchant listing structured data](https://developers.google.com/search/docs/appearance/structured-data/merchant-listing): Product, Offer và các giá trị availability được hỗ trợ.
- [Google Merchant Center Help – Availability](https://support.google.com/merchants/answer/6324448?hl=en): phân biệt in stock, out of stock, preorder, backorder và yêu cầu đồng bộ landing page.
- [Google Merchant Center Help – Product data specification](https://support.google.com/merchants/answer/7052112?hl=en): yêu cầu dữ liệu giá và tồn kho.
- [Google Search Central – Designing a URL structure for ecommerce websites](https://developers.google.com/search/docs/specialty/ecommerce/designing-a-url-structure-for-ecommerce-sites): URL sản phẩm, biến thể, canonical và danh mục rỗng.
- [Google Search Central – Help Google understand your ecommerce website structure](https://developers.google.com/search/docs/specialty/ecommerce/help-google-understand-your-ecommerce-site-structure): menu, danh mục, liên kết sản phẩm và điều hướng crawlable.
- [Google Search Central – Troubleshoot Google Search crawling errors](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors): soft 404, 404/410 và redirect đến nội dung thay thế.
- [Google Search Central – Site moves and URL changes](https://developers.google.com/search/docs/crawling-indexing/site-move-with-url-changes): mapping, redirect, cập nhật canonical, internal links và sitemap.

*Các hướng dẫn về availability và URL được đối chiếu với tài liệu Google hiện hành ngày 15/12/2026. Hãy kiểm tra lại tài liệu Merchant Center và Search Central tại thời điểm triển khai vì yêu cầu sản phẩm và tính năng có thể thay đổi.*
