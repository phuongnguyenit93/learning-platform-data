# Phân biệt danh mục rỗng, sản phẩm hết hàng tạm thời và trang theo mùa sẽ sử dụng lại

Website thương mại điện tử thường có những URL thay đổi trạng thái theo tồn kho, mùa bán hàng và vòng đời sản phẩm. Một danh mục có thể chưa có sản phẩm, một sản phẩm có thể tạm hết hàng rồi nhập lại, và một landing page khuyến mãi có thể chỉ hoạt động mạnh trong một giai đoạn nhưng được sử dụng mỗi năm. Nếu xử lý tất cả các trường hợp bằng cách xóa trang, chuyển hướng hoặc để nguyên mà không cập nhật, website có thể làm mất giá trị tìm kiếm, tạo trang rỗng, gây nhầm lẫn cho khách hàng và làm công cụ tìm kiếm hiểu sai trạng thái nội dung.

Quyết định SEO cần dựa trên trạng thái thực tế và giá trị còn lại của URL. Cần phân biệt trang vẫn hữu ích nhưng tạm thời không có hàng, trang không còn nội dung hoặc sản phẩm đã ngừng kinh doanh, và trang theo mùa sẽ quay lại trong chu kỳ tiếp theo. Mỗi trường hợp có cách xử lý riêng đối với nội dung, HTTP status, indexability, canonical, internal links, sitemap và dữ liệu sản phẩm.

Google khuyến nghị tránh để các trang danh mục không có sản phẩm trở thành trang có thể lập chỉ mục mà không mang lại nội dung hữu ích; tùy cách website quản lý danh mục, có thể dùng `noindex` hoặc trả `404`. Với sản phẩm tạm hết hàng, Google khuyên tiếp tục cho phép trang sản phẩm tồn tại và thể hiện rõ trạng thái hết hàng thay vì gỡ trang khỏi Search. Với nội dung đã bị xóa vĩnh viễn, cần trả `404` hoặc `410` nếu không có trang thay thế tương đương; chỉ dùng `301` khi có đích thay thế thực sự phù hợp.

Trang theo mùa cần thêm một quyết định về thời gian: URL có được tái sử dụng cho mùa tiếp theo không, hay mỗi năm là một sự kiện có nội dung riêng cần lưu trữ? Một URL ổn định có thể tích lũy lịch sử, liên kết và mức độ nhận diện qua nhiều mùa, nhưng nội dung phải được cập nhật và không được trình bày ưu đãi đã hết hạn như đang còn hiệu lực.

Sau bài học, người học có thể:

- Phân loại danh mục rỗng, trang sản phẩm hết hàng tạm thời, sản phẩm ngừng kinh doanh và landing page theo mùa.
- Đánh giá giá trị tìm kiếm, người dùng, liên kết và vai trò kinh doanh còn lại của một URL.
- Chọn giữa giữ `200`, thêm `noindex`, chuyển hướng `301` hoặc trả `404`/`410`.
- Tránh soft 404 và chuyển hướng hàng loạt đến trang chủ hoặc danh mục không tương đương.
- Xử lý đúng canonical, internal links, sitemap và faceted navigation.
- Giữ trang sản phẩm tạm hết hàng có thông tin hữu ích và trạng thái tồn kho chính xác.
- Phân biệt cách xử lý trang sản phẩm với cách quản lý item trong Merchant Center.
- Thiết kế URL mùa vụ có thể tái sử dụng và trang archive theo từng năm.
- Lập quy trình trước mùa, trong mùa và sau mùa bán hàng.
- Theo dõi hiệu quả bằng dữ liệu Search Console, analytics, crawl và dữ liệu thương mại.

## 1. Bắt đầu bằng trạng thái và giá trị của URL

Không nên chọn HTTP status hoặc chỉ thị index chỉ dựa vào việc trang hiện có bao nhiêu sản phẩm. Trước hết cần trả lời URL đang đại diện cho điều gì và trạng thái đó là tạm thời hay vĩnh viễn.

### Bốn câu hỏi trước khi quyết định

1. **Nội dung còn tồn tại không?** Danh mục, sản phẩm hoặc sự kiện có còn là một thực thể mà website muốn cung cấp thông tin không?
2. **Trạng thái có tạm thời không?** Hàng có thể nhập lại, danh mục có thể có sản phẩm mới hoặc chương trình có lặp lại không?
3. **Người dùng còn nhận được giá trị không?** Trang còn thông tin, hướng dẫn, lịch sử, lựa chọn thay thế hoặc tác vụ hữu ích không?
4. **Có URL thay thế tương đương không?** Trang khác có đáp ứng gần như cùng nhu cầu và nội dung của URL cũ không?

### Phân biệt trạng thái kỹ thuật và trạng thái kinh doanh

Một sản phẩm hết hàng không đồng nghĩa URL đã biến mất. Một chương trình khuyến mãi kết thúc không đồng nghĩa landing page không còn giá trị. Một danh mục chưa có sản phẩm hôm nay có thể là danh mục mới đang chờ hàng hoặc một taxonomy không còn được sử dụng.

| Trạng thái kinh doanh | Trạng thái URL có thể phù hợp | Hướng xử lý ban đầu |
|---|---|---|
| Danh mục đang hoạt động nhưng chưa có hàng | URL vẫn tồn tại | Xem giá trị nội dung; cân nhắc `noindex` nếu không có sản phẩm và nội dung hữu ích. |
| Danh mục đã bị loại bỏ khỏi cấu trúc | Không còn nội dung hoặc mục tiêu tương đương | `404`/`410`, hoặc `301` nếu có danh mục thay thế thực sự tương đương. |
| Sản phẩm tạm hết hàng | Sản phẩm và thông tin vẫn tồn tại | Giữ `200`, thường tiếp tục index nếu trang còn hữu ích; hiển thị Out of stock. |
| Sản phẩm ngừng kinh doanh, có sản phẩm thay thế tương đương | Nội dung cũ đã được thay thế | Cân nhắc `301` đến sản phẩm thay thế gần nhất. |
| Sản phẩm ngừng kinh doanh, không có thay thế | Sản phẩm không còn được cung cấp | Giữ trang archive nếu còn giá trị độc lập; nếu không, `404`/`410`. |
| Trang khuyến mãi kết thúc nhưng sẽ quay lại | URL mùa vụ còn vai trò | Giữ URL ổn định, cập nhật nội dung ngoài mùa. |
| Trang sự kiện đã kết thúc và có giá trị lịch sử | Sự kiện cũ vẫn là nội dung tham khảo | Giữ trang archive có nội dung độc lập và liên kết đến kỳ mới. |

Đây là khung quyết định, không phải quy tắc tự động cho mọi website. Cần xét nhu cầu tìm kiếm, liên kết, traffic, nội dung và khả năng đáp ứng tác vụ.

## 2. Danh mục rỗng là gì?

Danh mục rỗng là trang taxonomy hoặc category không có sản phẩm phù hợp để hiển thị tại thời điểm truy cập. Tuy nhiên, “rỗng” có thể xuất phát từ nhiều nguyên nhân khác nhau.

### Danh mục chưa có sản phẩm khi mới mở

Ví dụ cửa hàng tạo danh mục “Máy lọc không khí” trước khi lô hàng đầu tiên được nhập. URL đã xuất hiện trong menu, nhưng chưa có sản phẩm.

Hãy kiểm tra:

- Danh mục có kế hoạch kinh doanh rõ và sẽ được bổ sung hàng không?
- Có nội dung giới thiệu, hướng dẫn chọn mua hoặc thông tin hữu ích không?
- Có thể đề xuất danh mục gần nhất mà không gây hiểu nhầm không?
- Có cần công khai URL ngay hay nên chờ đến khi nội dung sẵn sàng?

Không cần index một trang chỉ có heading và thông báo “Chưa có sản phẩm”. Nếu danh mục chưa sẵn sàng và không phục vụ nhu cầu hiện tại, có thể chưa liên kết rộng rãi hoặc đặt `noindex` trong giai đoạn chuẩn bị.

### Danh mục hết sản phẩm tạm thời

Danh mục có thể tạm rỗng vì toàn bộ sản phẩm hết hàng, nguồn cung gián đoạn hoặc một đợt bán hàng kết thúc. Nếu danh mục vẫn đại diện cho một nhu cầu tìm kiếm quan trọng và dự kiến có hàng lại, nên giữ URL hoạt động và cung cấp nội dung giúp người dùng hiểu tình trạng.

Ví dụ:

- Thông báo tất cả sản phẩm đang tạm hết hàng.
- Thời điểm dự kiến có hàng lại nếu đã xác nhận.
- Sản phẩm thay thế có chức năng tương tự.
- Hướng dẫn chọn sản phẩm hoặc bài tư vấn liên quan.
- Form nhận thông báo khi có hàng, nếu có giá trị thực.

Nếu trang vẫn có nội dung hữu ích, không nhất thiết phải xem nó như trang lỗi chỉ vì số lượng sản phẩm bằng 0.

### Danh mục bị xóa vĩnh viễn

Một danh mục có thể không còn phù hợp với catalog, thương hiệu hoặc chiến lược kinh doanh. Nếu website đã loại bỏ danh mục khỏi menu, browse và hệ thống tìm kiếm nội bộ, đồng thời không còn nội dung có giá trị hoặc trang thay thế tương đương, hãy xem xét trả `404` hoặc `410`.

Nếu danh mục được hợp nhất vào một danh mục khác có cùng mục đích và bao phủ phần lớn nội dung cũ, có thể dùng `301` đến trang mới. Không chuyển tất cả danh mục đã xóa về trang chủ hoặc một danh mục rộng chỉ để tránh mã lỗi.

### Danh mục rỗng do bộ lọc

Đây là trường hợp khác với category chính thức. Người dùng có thể chọn tổ hợp lọc không có kết quả, ví dụ:

`/may-loc-nuoc/?brand=abc&price=under-1000000`

Trang kết quả rỗng của bộ lọc không nhất thiết là một landing page cần index. Website cần kiểm soát faceted navigation để tránh tạo hàng loạt URL không có nhu cầu tìm kiếm hoặc nội dung độc lập.

Có thể dùng quy tắc canonical, `noindex`, kiểm soát liên kết nội bộ hoặc quản lý crawl theo kiến trúc URL. Không để mỗi tổ hợp filter tạo một trang indexable gần như giống nhau hoặc chỉ hiển thị “không tìm thấy sản phẩm”.

## 3. Khi nào danh mục rỗng nên tiếp tục trả 200?

HTTP `200 OK` phù hợp khi URL vẫn là một trang hợp lệ và nội dung thực sự được cung cấp. Nhưng mã `200` không tự động làm trang đủ chất lượng để index.

### Danh mục vẫn có nội dung độc lập

Một category có thể vẫn hữu ích dù không có sản phẩm nếu nó cung cấp nội dung như:

- Hướng dẫn chọn loại sản phẩm.
- Tiêu chí so sánh và thông số cần biết.
- Thông tin về thương hiệu hoặc dòng sản phẩm.
- Liên kết đến tài nguyên hỗ trợ.
- Lựa chọn thay thế phù hợp.
- Thông tin về thời điểm sản phẩm dự kiến trở lại.

Nội dung phải thực sự giúp người dùng. Không thêm một đoạn văn chung chung để làm trang dài hơn mà không giải quyết nhu cầu.

### Danh mục có thể sớm được bổ sung hàng

Nếu trang có vai trò rõ trong cấu trúc website và việc hết hàng chỉ là gián đoạn ngắn, giữ URL ổn định có thể tránh thay đổi không cần thiết. Tuy nhiên, nếu trang hoàn toàn không có sản phẩm, không có thông tin hữu ích và không có lý do để người dùng truy cập, cân nhắc `noindex` trong thời gian đó.

### Trang vẫn có traffic hoặc liên kết

Traffic và backlink là dữ liệu cần xem xét, nhưng không phải lý do duy nhất để giữ một trang rỗng. Hãy xác định người dùng đến từ truy vấn nào, họ cần gì và trang còn đáp ứng được không. Nếu trang chỉ nhận traffic không liên quan và không có giá trị, nên xử lý theo trạng thái nội dung thực tế.

### Tách nội dung hữu ích khỏi danh sách sản phẩm

Nếu danh mục có hướng dẫn hữu ích nhưng catalog chưa có hàng, có thể giữ nội dung đó ở một URL có mục đích phù hợp hoặc liên kết đến bài hướng dẫn liên quan. Không nhất thiết phải biến một trang category trống thành một bài viết dài nếu cấu trúc nội dung phù hợp hơn ở một trang riêng.

## 4. Khi nào danh mục rỗng nên noindex hoặc trả 404/410?

Google có hướng dẫn riêng cho URL danh mục không có sản phẩm: nếu category không có item, có thể dùng `noindex`; nếu website tự động loại bỏ category khỏi tìm kiếm nội bộ và browse khi nó trở nên rỗng, có thể cân nhắc `404`.

### Dùng noindex khi URL vẫn tồn tại nhưng không nên xuất hiện trên Search

`noindex` phù hợp khi:

- URL category vẫn là một phần hợp lệ của hệ thống.
- Website muốn giữ trang cho người dùng hoặc hệ thống nội bộ.
- Trang hiện chưa có đủ nội dung để xuất hiện trong kết quả tìm kiếm.
- Dự kiến có thể index lại khi sản phẩm hoặc nội dung hữu ích được bổ sung.

Ví dụ:

```html
<meta name="robots" content="noindex,follow">
```

Đây là ví dụ khai báo trên trang. Google cần crawl được URL để đọc `noindex`; không chặn URL đó trong `robots.txt` nếu mục tiêu là để công cụ tìm kiếm nhận biết chỉ thị này.

Khi danh mục có sản phẩm và nội dung hữu ích trở lại, gỡ `noindex`, kiểm tra canonical, internal links và sitemap để URL có thể được xem xét lập chỉ mục lại.

### Dùng 404 hoặc 410 khi trang thực sự không còn tồn tại

Trả `404 Not Found` hoặc `410 Gone` khi:

- Danh mục đã bị xóa vĩnh viễn.
- Không còn sản phẩm, nội dung hoặc mục đích sử dụng.
- Không có trang thay thế tương đương.
- Website không còn muốn duy trì URL như một tài nguyên hợp lệ.

Google xử lý `404` và `410` tương tự nhau về mục đích loại URL không còn tồn tại khỏi Search. Không nên chọn `410` với kỳ vọng chắc chắn được loại bỏ nhanh hơn trong mọi tình huống.

### Dùng 301 khi có thay thế thực sự tương đương

Nếu danh mục “Máy ảnh compact” được hợp nhất hoàn toàn vào danh mục mới “Máy ảnh du lịch” và trang mới đáp ứng cùng nhu cầu, có thể chuyển hướng `301` đến URL mới.

Không dùng 301 chỉ vì trang cũ rỗng. Một danh mục “Máy lọc nước” không nên tự động chuyển đến trang chủ hoặc danh mục “Đồ gia dụng” nếu trang đích quá rộng và không đáp ứng cùng mục đích.

### Tránh soft 404

Soft 404 có thể xảy ra khi URL trả `200 OK` nhưng nội dung cho biết trang không tồn tại, trang gần như trống hoặc không có nội dung chính. Ví dụ:

- Trang chỉ hiển thị “Không tìm thấy sản phẩm” và không có nội dung category.
- Backend lỗi khiến danh sách không tải, nhưng server vẫn trả 200.
- URL sản phẩm đã bị xóa nhưng template vẫn trả một trang placeholder.

Nếu nội dung thực sự không tồn tại, hãy trả status phù hợp. Nếu trang vẫn tồn tại nhưng tải lỗi, sửa lỗi render/API thay vì biến lỗi kỹ thuật thành trạng thái category rỗng.

## 5. Phân biệt danh mục chính với trang lọc không có kết quả

Danh mục chính thường là landing page có mục đích tìm kiếm và vai trò trong taxonomy. Trang lọc là biến thể được tạo từ lựa chọn thuộc tính như màu, kích cỡ, giá, thương hiệu hoặc tình trạng.

### Category chính

Ví dụ:

`/may-loc-nuoc/`

Trang này có thể nhắm đến nhu cầu tìm hiểu hoặc mua máy lọc nước. Nó có thể có tiêu đề, mô tả, sản phẩm, bộ lọc và nội dung hướng dẫn.

### Facet URL

Ví dụ:

`/may-loc-nuoc/?brand=minh-an&capacity=10l`

Đây là một tập con theo bộ lọc. Nếu có nhu cầu tìm kiếm độc lập và trang cung cấp nội dung riêng biệt, có thể cân nhắc tạo landing page được quản lý. Nếu chỉ là tổ hợp ngẫu nhiên, không nên để mọi URL filter được index.

### Facet không có kết quả

Khi filter không trả sản phẩm, cần xem:

- Người dùng có thể thay đổi hoặc xóa bộ lọc dễ dàng không?
- Có thể gợi ý bộ lọc gần nhất hoặc sản phẩm tương tự không?
- URL filter có nên được index không?
- Có tạo hàng loạt URL rỗng và duplicate không?
- Hệ thống có trả `200` cho một trang kết quả hợp lệ hay một trang lỗi giả?

Không nên biến một tổ hợp filter rỗng thành một trang SEO độc lập chỉ vì URL có thể crawl.

### Quy tắc canonical và noindex cho filter

Không có một cấu hình duy nhất cho mọi hệ thống. Hãy xác định URL nào cần index và URL nào chỉ phục vụ trải nghiệm lọc. Dùng canonical khi các URL là biến thể trùng hoặc gần trùng và có một URL đại diện phù hợp. Dùng `noindex` khi trang cần truy cập nhưng không muốn index. Tránh xung đột giữa canonical, noindex và robots.txt.

## 6. Xử lý sản phẩm hết hàng tạm thời

Sản phẩm tạm hết hàng vẫn là một thực thể có thể có nhu cầu tìm kiếm, lịch sử đánh giá, thông số và liên kết. Nếu dự kiến nhập lại hoặc có thể nhận đơn sau, xóa URL thường làm mất thông tin hữu ích cho khách hàng.

### Giữ trang sản phẩm hoạt động

Trong đa số trường hợp hết hàng tạm thời:

- Giữ URL sản phẩm và trả `200 OK`.
- Duy trì nội dung mô tả, hình ảnh, thông số và hướng dẫn.
- Hiển thị rõ “Tạm hết hàng” hoặc “Hết hàng”.
- Không để nút mua hàng hoạt động nếu không thể đặt hàng.
- Cung cấp thời gian dự kiến có hàng nếu đã xác nhận.
- Cho phép nhận thông báo khi có hàng lại nếu hữu ích.
- Gợi ý sản phẩm thay thế phù hợp.

Trang cần giúp người dùng hiểu sản phẩm nào đang được nói đến và hiện có thể mua hay không.

### Không gỡ khỏi Google chỉ vì hết hàng

Google Search Central khuyên không dùng Removals Tool để xóa sản phẩm hết hàng tạm thời. Người dùng vẫn có thể cần xem thông tin, đánh giá, hướng dẫn hoặc so sánh sản phẩm. Nếu sản phẩm trở lại, URL có thể tiếp tục phục vụ nhu cầu mà không phải xây dựng lại trang mới.

### Giữ canonical ổn định

Nếu URL sản phẩm vẫn là URL chuẩn, tiếp tục dùng self-referencing canonical. Không canonical sản phẩm hết hàng sang một sản phẩm khác chỉ vì sản phẩm thay thế đang có hàng. Hai sản phẩm có thể khác model, thông số hoặc giá trị sử dụng.

### Hiển thị lựa chọn thay thế có liên quan

Trang có thể đề xuất:

- Model kế nhiệm.
- Sản phẩm có cùng công dụng và thông số gần nhất.
- Phiên bản khác màu/kích cỡ còn hàng.
- Danh mục sản phẩm tương đương.
- Trang hỗ trợ hoặc thông báo nhập hàng.

Đề xuất cần giải thích điểm khác biệt và không tự chuyển hướng người dùng khỏi sản phẩm họ đang tìm.

### Duy trì giá trị nội dung

Giữ các thông tin vẫn đúng như thông số, hướng dẫn, manual và đánh giá xác thực. Cập nhật các nội dung động như giá, tồn kho, thời gian giao và ưu đãi. Không hiển thị giá khuyến mãi cũ như giá hiện hành.

## 7. Structured data và Merchant Center cho sản phẩm hết hàng

Trang sản phẩm, Product structured data và nguồn dữ liệu Merchant Center cần thể hiện trạng thái nhất quán. Đây là ba bề mặt khác nhau nhưng cùng mô tả một offer.

### Offer.availability

Trong Schema.org, `Offer.availability` có thể dùng giá trị phù hợp như:

- `https://schema.org/InStock`
- `https://schema.org/OutOfStock`
- `https://schema.org/BackOrder`
- `https://schema.org/PreOrder`
- `https://schema.org/Discontinued`

Chọn theo trạng thái thực tế và loại giao dịch mà website hỗ trợ. Không để schema ghi `InStock` khi trang hoặc checkout báo hết hàng.

### Đồng bộ với Merchant Center

Merchant Center dùng các giá trị availability trong feed như `in_stock`, `out_of_stock`, `preorder` và `backorder`. Cần đối chiếu:

1. Trang sản phẩm.
2. Structured data trên trang.
3. Checkout.
4. Nguồn dữ liệu sản phẩm trong Merchant Center.

Google Merchant Center yêu cầu trạng thái availability khớp giữa dữ liệu gửi lên và landing page/checkout. Sự lệch nhau có thể khiến sản phẩm bị từ chối.

### Preorder và backorder

Nếu website nhận đặt trước hoặc nhận đơn chờ hàng, cần thể hiện rõ điều kiện và ngày giao dự kiến. Merchant Center yêu cầu availability date cho preorder/backorder theo quy định hiện hành và ngày đó cần hiển thị rõ trên landing page.

Không dùng `PreOrder` chỉ vì sản phẩm hết hàng. Preorder có nghĩa là nhận đặt trước theo một kế hoạch cung cấp trong tương lai; backorder là nhận đơn khi hàng chưa sẵn có theo chính sách cụ thể.

### Sản phẩm ngừng kinh doanh trong feed

Merchant Center hướng dẫn không dùng `out_of_stock` cho sản phẩm không còn bán nữa; sản phẩm đã discontinued cần được xóa khỏi nguồn dữ liệu sản phẩm. Điều này khác với một trang web có thể được giữ lại làm tài liệu tham khảo cho người dùng.

### Giá khi hết hàng

Nếu trang vẫn hiển thị giá tham khảo hoặc giá cuối cùng, cần làm rõ đó là giá hiện tại, giá gần nhất hay chỉ là thông tin lịch sử. Merchant Center có yêu cầu hiển thị giá rõ ràng cho một số tình huống sản phẩm hết hàng. Không dùng giá cũ như một offer có thể mua ngay.

## 8. Khi sản phẩm ngừng kinh doanh vĩnh viễn

Hết hàng tạm thời và discontinued là hai trạng thái khác nhau. Quyết định cho URL cần dựa trên việc nội dung có còn giá trị và có trang thay thế tương đương hay không.

### Có sản phẩm kế nhiệm hoặc thay thế gần nhất

Nếu sản phẩm A được thay bằng model A2 và A2 đáp ứng gần như cùng nhu cầu, có thể:

- Giữ trang A như trang archive và liên kết nổi bật đến A2 nếu thông tin model cũ vẫn có giá trị; hoặc
- Chuyển hướng `301` đến A2 nếu nội dung và mục đích URL cũ đã được thay thế thực sự.

Không có quy tắc buộc phải redirect mọi sản phẩm cũ sang sản phẩm mới. Nếu người dùng tìm model A để xem manual, phụ tùng hoặc thông tin tương thích, trang A có thể vẫn cần tồn tại.

### Không có sản phẩm thay thế và trang không còn giá trị

Nếu sản phẩm không còn được bán, không có thông tin tham khảo hữu ích và không có trang thay thế tương đương, trả `404` hoặc `410`. Gỡ URL khỏi sitemap và loại bỏ liên kết nội bộ đang trỏ đến trang đã xóa.

### Giữ trang archive khi còn nhu cầu thông tin

Có thể giữ trang `200` nếu người dùng vẫn cần:

- Thông số kỹ thuật của model cũ.
- Manual, firmware hoặc hướng dẫn sử dụng.
- Phụ tùng và phụ kiện tương thích.
- Thông tin bảo hành hoặc hỗ trợ.
- Lịch sử sản phẩm và đánh giá xác thực.
- So sánh model cũ với model kế nhiệm.

Trang archive cần nói rõ sản phẩm đã ngừng bán, không còn nhận đơn và chỉ ra lựa chọn hỗ trợ phù hợp. Có thể tiếp tục index nếu nội dung đủ hữu ích và có nhu cầu tìm kiếm; không giữ index chỉ để bảo toàn số lượng URL.

### Không redirect về trang chủ hoặc danh mục rộng

Redirect hàng loạt sản phẩm đã xóa về trang chủ hoặc category chung thường không đáp ứng kỳ vọng của người tìm model cụ thể. Google có thể xem các chuyển hướng không liên quan như soft 404. Chỉ chuyển đến trang thay thế thực sự phù hợp.

## 9. Quyết định trạng thái URL: 200, noindex, 301, 404 và 410

Các chỉ thị này giải quyết những vấn đề khác nhau. Không dùng chúng thay thế tùy tiện.

| Cơ chế | Ý nghĩa | Dùng khi | Lưu ý |
|---|---|---|---|
| `200 OK` | URL trả nội dung thành công | Trang vẫn tồn tại và có nội dung thực tế | Cần tránh trang gần như rỗng hoặc báo lỗi giả. |
| `noindex` | Không muốn trang được lập chỉ mục | Trang hợp lệ nhưng không có giá trị Search đủ hoặc chỉ phục vụ trải nghiệm nội bộ | Crawler phải truy cập được để đọc meta/HTTP header. |
| `301` | Chuyển hướng vĩnh viễn | URL đã chuyển sang trang thay thế tương đương | Cập nhật internal links, canonical và sitemap. |
| `404` | Không tìm thấy tài nguyên | URL không còn tồn tại hoặc không có nội dung | Trang lỗi tùy biến vẫn phải trả status 404. |
| `410` | Tài nguyên đã bị gỡ | Website muốn biểu thị nội dung đã bị xóa | Google xử lý tương tự 404 cho mục đích index trong nhiều trường hợp. |

### Noindex không giống robots.txt

Nếu robots.txt chặn crawler, Google có thể không đọc được meta `noindex`. Nếu muốn loại URL khỏi index bằng noindex, hãy để crawler truy cập URL và đọc chỉ thị. Robots.txt dùng để quản lý crawl tài nguyên/URL theo chiến lược khác, không phải thay thế cho noindex.

### Canonical không thay thế redirect hoặc noindex

Canonical là tín hiệu chọn URL đại diện trong nhóm nội dung trùng hoặc tương tự. Nó không biến một sản phẩm đã xóa thành trang thay thế và không phải công cụ xóa URL khỏi index một cách chắc chắn.

### 404/410 không phải lỗi cần sửa bằng mọi giá

URL đã xóa đúng cách có thể xuất hiện trong báo cáo Page Indexing dưới trạng thái Not found. Điều đó không tự động có nghĩa website bị phạt hoặc cần đưa trang trở lại. Cần phân biệt URL bị xóa có chủ đích với URL quan trọng bị lỗi ngoài ý muốn.

## 10. Trang theo mùa và nội dung có thể tái sử dụng

Trang theo mùa là landing page phục vụ một dịp, mùa mua sắm, chiến dịch hoặc sự kiện lặp lại. Ví dụ:

- Tết, Trung thu, Giáng sinh.
- Black Friday, Cyber Monday.
- Back to School.
- Mùa du lịch hè.
- Ngày hội thành viên hoặc sinh nhật thương hiệu.
- Sự kiện bán hàng định kỳ hằng năm.

Trang có thể chỉ có giao dịch trong vài tuần nhưng vẫn có giá trị trước và sau giai đoạn đó.

### Nhu cầu có tính lặp lại

Người dùng có thể tìm cùng chủ đề mỗi năm. Nếu website tạo URL mới cho từng mùa với nội dung gần như giống nhau, các trang có thể cạnh tranh với nhau và phân tán tín hiệu.

Ví dụ:

- `/khuyen-mai-tet-2025/`
- `/khuyen-mai-tet-2026/`
- `/khuyen-mai-tet-2027/`

Nếu các URL chỉ thay năm và nội dung giống nhau, hãy cân nhắc một URL ổn định có thể cập nhật cho các mùa tiếp theo.

### URL evergreen cho mùa lặp lại

Ví dụ:

- `/khuyen-mai-tet/`
- `/black-friday/`
- `/back-to-school/`

URL ổn định giúp website duy trì một điểm đến qua nhiều mùa. Khi đến mùa mới, cập nhật tiêu đề, nội dung, sản phẩm, giá, điều kiện và thời gian áp dụng. Sau mùa, chuyển trang sang trạng thái ngoài mùa thay vì xóa URL.

### Khi nào nên có URL riêng cho từng năm?

URL theo năm có thể phù hợp nếu mỗi kỳ là một nội dung độc lập có giá trị lịch sử hoặc nhu cầu tìm kiếm riêng, ví dụ:

- Lịch sự kiện và diễn giả của năm đó.
- Kết quả hoặc giải thưởng đã công bố.
- Bộ sưu tập hoặc sản phẩm chỉ có trong một năm.
- Báo cáo chiến dịch, chương trình và điều kiện không lặp lại.
- Người dùng thực sự tìm kiếm thông tin cụ thể của năm cũ.

Nếu tạo trang năm mới, hãy bảo đảm trang có nội dung khác biệt thực sự. Trang archive năm cũ có thể giữ `200` và được liên kết từ trang mùa hiện tại hoặc kho lưu trữ nếu nó vẫn hữu ích.

### Không dùng canonical để ép mọi năm về một URL nếu nội dung khác nhau

Nếu trang 2025 và 2026 mô tả hai sự kiện khác nhau, canonical giữa chúng có thể không phù hợp. Canonical chỉ nên dùng khi các trang trùng hoặc rất tương tự và có một phiên bản đại diện rõ. Nếu mỗi năm là một archive độc lập, self-canonical thường phù hợp hơn.

## 11. Quản lý URL mùa vụ trước, trong và sau chiến dịch

Một trang mùa vụ cần có vòng đời nội dung rõ ràng.

### Trước mùa

- Giữ URL ổn định từ mùa trước nếu trang sẽ được sử dụng lại.
- Cập nhật nội dung chuẩn bị, thời gian dự kiến hoặc thông tin đăng ký nhận tin.
- Không công bố giá/ưu đãi chưa được xác nhận.
- Kiểm tra trang, canonical, internal links và sitemap.
- Kiểm tra dữ liệu có cấu trúc và thông tin sản phẩm.
- Xác định thời điểm bắt đầu và kết thúc chiến dịch.

### Trong mùa

- Hiển thị ngày giờ áp dụng và điều kiện rõ ràng.
- Cập nhật sản phẩm, giá, tồn kho và ưu đãi.
- Kiểm tra link đến trang sản phẩm và checkout.
- Theo dõi Search Console, analytics và conversion.
- Gỡ các offer đã hết hạn hoặc hết hàng khỏi vị trí đang quảng bá.
- Giữ thông tin khuyến mãi đồng nhất giữa trang, schema, feed và quảng cáo.

### Sau mùa

- Gỡ thông điệp “đang diễn ra” và giá ưu đãi đã hết hạn.
- Giữ URL nếu sẽ tái sử dụng hoặc còn giá trị tham khảo.
- Hiển thị thông báo chương trình đã kết thúc.
- Cung cấp lựa chọn thay thế hoặc đăng ký nhận thông tin mùa tiếp theo.
- Lưu kết quả/ảnh/tài liệu nếu trang archive có giá trị.
- Cập nhật sitemap và internal links theo vai trò mới của trang.

### Khi mùa tiếp theo bắt đầu

Quay lại URL ổn định, cập nhật dữ liệu mới và kiểm tra rằng không còn nội dung năm trước bị sót. Không chỉ đổi năm trong title mà giữ nguyên giá, điều kiện hoặc ngày cũ.

## 12. Nội dung ngoài mùa: giữ trang hữu ích mà không giả vờ đang có khuyến mãi

Một URL mùa vụ có thể tiếp tục tồn tại quanh năm, nhưng trạng thái nội dung cần trung thực.

### Thông tin nên giữ

- Chủ đề và mục đích của chương trình.
- Thông tin về chu kỳ tổ chức nếu đã xác nhận.
- Hướng dẫn chuẩn bị cho mùa tiếp theo.
- Nội dung evergreen liên quan đến sản phẩm hoặc sự kiện.
- Tài liệu hoặc kết quả của mùa trước nếu có giá trị.
- Đăng ký nhận thông báo khi chương trình trở lại.

### Thông tin cần gỡ hoặc cập nhật

- Giá và mã giảm giá đã hết hạn.
- Nút mua hoặc CTA của chương trình cũ.
- Countdown đã kết thúc.
- Thông điệp “chỉ còn hôm nay” không còn đúng.
- Structured data Offer/Event phản ánh thời gian đã hết.
- Banner cũ khiến người dùng tưởng chương trình đang diễn ra.

### Trang ngoài mùa không nhất thiết phải dài

Nếu không có nội dung hữu ích ngoài mùa, có thể giữ trang với thông báo ngắn, đường dẫn đến sản phẩm/danh mục đang hoạt động và cách nhận thông tin kỳ tiếp theo. Nhưng nếu trang chỉ còn một thông báo hết hạn và không có giá trị tìm kiếm, hãy xem xét noindex hoặc một phương án khác theo vai trò URL.

### Tránh tạo soft 404 cho landing page mùa vụ

Không giữ `200` với trang gần như trống, thông báo “chương trình đã kết thúc” đơn độc và không có thông tin hữu ích. Nếu URL không còn vai trò, không có nội dung archive hoặc thay thế, hãy xử lý như nội dung đã hết vòng đời.

## 13. Chọn giữa URL ổn định và URL theo năm

Quyết định URL cần dựa trên bản chất nội dung và cách người dùng tìm kiếm.

| Tiêu chí | URL ổn định tái sử dụng | URL riêng từng năm |
|---|---|---|
| Nhu cầu | Chủ đề lặp lại, người dùng tìm trang hiện hành | Người dùng tìm nội dung cụ thể theo năm hoặc kỳ sự kiện |
| Nội dung | Cấu trúc chính tương tự, dữ liệu thay đổi mỗi mùa | Mỗi năm có thông tin, kết quả hoặc tài liệu riêng |
| SEO | Tập trung lịch sử và tín hiệu vào một URL | Mỗi archive có thể đáp ứng nhu cầu riêng |
| Vận hành | Cần cập nhật và kiểm tra kỹ trước mùa mới | Cần quản lý archive, liên kết và nội dung không trùng |
| Rủi ro | Quên xóa dữ liệu mùa cũ | Tạo nhiều trang mỏng/duplicate hoặc cannibalization |

### Ví dụ dùng URL ổn định

Website tổ chức chương trình “Ngày hội thành viên” hằng năm với cấu trúc ưu đãi tương tự. Người dùng chủ yếu tìm trang chương trình hiện tại. Dùng `/ngay-hoi-thanh-vien/`, cập nhật nội dung cho năm mới và giữ trang ngoài mùa với thông tin chuẩn bị hoặc đăng ký.

### Ví dụ dùng URL theo năm

Website tổ chức hội nghị mỗi năm với diễn giả, lịch trình, địa điểm và tài liệu khác nhau. Người dùng cần tìm lại chương trình của năm trước. Dùng `/hoi-nghi-2025/`, `/hoi-nghi-2026/` và liên kết các archive từ trang hub hội nghị.

### Mô hình kết hợp

Có thể có một hub evergreen như `/hoi-nghi/` liệt kê các kỳ, cùng các URL archive riêng cho từng năm. Hub giúp điều hướng; archive cung cấp thông tin chi tiết của từng sự kiện. Không để hub và archive sao chép toàn bộ nội dung của nhau.

## 14. Canonical, redirect và nội dung trùng lặp ở trang mùa vụ

Các trang mùa vụ thường có nguy cơ tạo URL trùng do tham số chiến dịch, năm, mã tracking hoặc phiên bản ngôn ngữ.

### Canonical cho URL ổn định

Trang evergreen có thể dùng self-referencing canonical đến URL chuẩn. Nếu các tham số tracking không làm thay đổi nội dung, canonical nên trỏ đến URL không có tham số tracking.

### Redirect khi hợp nhất trang năm cũ

Nếu trang năm cũ không có giá trị archive riêng và nội dung đã được thay thế hoàn toàn bởi trang evergreen hiện tại, có thể redirect `301` đến trang thay thế phù hợp. Không redirect khi trang cũ vẫn có lịch sử, kết quả hoặc thông tin người dùng muốn xem.

### Tránh canonical sai giữa các mùa

Không canonical trang chương trình 2025 sang 2026 nếu nội dung, điều kiện và kết quả khác nhau đáng kể. Điều đó có thể làm mất khả năng phân biệt nội dung lịch sử.

### Tham số chiến dịch

Các URL có `utm_source`, `utm_campaign` hoặc session parameter thường không nên trở thành nhiều URL indexable riêng nếu nội dung giống nhau. Dùng canonical phù hợp và liên kết nội bộ đến URL sạch.

### Sitemap

Chỉ đưa URL canonical, indexable và có giá trị vào XML sitemap. Khi trang archive bị xóa hoặc redirect, cập nhật sitemap. Không giữ URL đã 404/410 hoặc noindex trong sitemap như thể chúng vẫn là trang đích cần index.

## 15. Internal links và cấu trúc điều hướng khi URL đổi trạng thái

Một URL có thể thay đổi vai trò trong cấu trúc website. Liên kết nội bộ cần phản ánh trạng thái hiện tại.

### Danh mục rỗng

Nếu category vẫn tồn tại nhưng noindex, cân nhắc có nên giữ trong menu/browse hay không. Nếu category đã xóa, gỡ liên kết khỏi menu, category cha, bộ lọc và các bài viết liên quan. Nếu có trang thay thế, cập nhật anchor và URL đích.

### Sản phẩm hết hàng tạm thời

Giữ liên kết nội bộ đến sản phẩm nếu trang vẫn hữu ích và có thể nhập lại. Từ category, có thể gắn nhãn hết hàng hoặc sắp xếp các lựa chọn còn hàng hợp lý. Không ẩn hoàn toàn sản phẩm nếu người dùng cần so sánh hoặc nhận thông báo.

### Sản phẩm discontinued

Nếu giữ archive, liên kết từ bài hỗ trợ, trang phụ tùng hoặc sản phẩm kế nhiệm có thể tiếp tục hữu ích. Nếu xóa, gỡ liên kết nội bộ và chỉ redirect khi có thay thế tương đương.

### Trang mùa vụ

Trước mùa, đưa trang hiện hành vào vị trí điều hướng phù hợp. Sau mùa, chuyển từ CTA “Mua ngay” sang thông tin archive hoặc đăng ký nhận tin. Khi URL ổn định được tái sử dụng, cập nhật liên kết để không còn trỏ đến một trang năm cũ không cần thiết.

### Dùng liên kết HTML có thể crawl

Google khuyến nghị dùng liên kết `<a href>` để crawler có thể khám phá các trang trong kiến trúc ecommerce. Đừng phụ thuộc hoàn toàn vào ô tìm kiếm hoặc sự kiện JavaScript để Google tìm sản phẩm và danh mục.

## 16. Sitemap và quản lý vòng đời URL

Sitemap phản ánh các URL mà website muốn công cụ tìm kiếm khám phá. Nó cần nhất quán với trạng thái indexability và canonical.

### Danh mục rỗng

- Nếu vẫn indexable và có giá trị: có thể giữ trong sitemap.
- Nếu `noindex`: loại khỏi sitemap.
- Nếu 301: cập nhật sitemap sang URL đích.
- Nếu 404/410: loại URL đã xóa.

### Sản phẩm hết hàng tạm thời

Nếu trang vẫn tồn tại, indexable và hữu ích, có thể tiếp tục nằm trong sitemap. Không xóa URL khỏi sitemap chỉ vì hết hàng tạm thời. Cập nhật `lastmod` khi nội dung trang thực sự thay đổi đáng kể, không cập nhật theo mỗi lần kiểm tra tồn kho nếu nội dung không thay đổi theo cách có ý nghĩa.

### Sản phẩm ngừng kinh doanh

Nếu giữ trang archive indexable, giữ URL trong sitemap khi phù hợp. Nếu redirect hoặc xóa, cập nhật sitemap và internal links.

### Trang mùa vụ

URL evergreen được giữ trong sitemap khi còn indexable. URL archive theo năm cũng có thể nằm trong sitemap nếu nội dung có giá trị độc lập. Không đưa URL noindex, redirect hoặc trang lỗi vào sitemap như URL chuẩn.

### Không dùng sitemap để ép index

Có URL trong sitemap không bảo đảm được lập chỉ mục. Sitemap là tín hiệu khám phá, không thay thế nội dung hữu ích, liên kết nội bộ, canonical đúng và khả năng crawl.

## 17. Dữ liệu có cấu trúc cho các trạng thái thay đổi

Structured data cần phản ánh nội dung và trạng thái mà người dùng thấy. Đặc biệt với Product/Offer và Event, dữ liệu hết hạn có thể gây hiểu nhầm.

### Product hết hàng

Nếu trang sản phẩm còn tồn tại, Product markup có thể tiếp tục mô tả sản phẩm và Offer với availability phù hợp như `OutOfStock`, tùy cách trang thể hiện offer. Giá và thông tin offer cần phản ánh chính xác. Không khai báo `InStock` để giữ rich result.

### Product discontinued

Nếu trang được giữ như archive, mô tả rõ sản phẩm đã ngừng kinh doanh và không còn offer có thể mua. Chỉ dùng property/status phù hợp với vocabulary và chính sách hiện hành. Trong Merchant Center, sản phẩm ngừng bán cần được xóa khỏi nguồn dữ liệu sản phẩm thay vì tiếp tục gửi như một sản phẩm hết hàng tạm thời.

### Offer khuyến mãi hết hạn

Khi chiến dịch kết thúc, gỡ Offer/price validity hoặc thông tin khuyến mãi không còn đúng. Không để `priceValidUntil` hoặc giá sale cũ khiến người dùng tưởng offer còn hiệu lực. Nếu trang giữ lại lịch sử, phải phân biệt giá lịch sử với giá hiện tại.

### Event đã kết thúc

Nếu trang sự kiện lưu trữ thông tin lịch sử, ngày giờ cần phản ánh sự kiện đã diễn ra. Không thay ngày sự kiện cũ thành ngày năm mới chỉ để tái sử dụng markup. Nếu sự kiện mới là sự kiện khác, tạo hoặc cập nhật node và URL theo mô hình phù hợp.

### Kiểm tra dữ liệu trên feed

Đối chiếu landing page, Product structured data, checkout và Merchant Center. Khi sản phẩm tạm hết hàng, cập nhật `out_of_stock`; khi ngừng bán vĩnh viễn, loại khỏi feed theo hướng dẫn Merchant Center. Khi có hàng lại, đồng bộ trạng thái trước khi khôi phục quảng bá hoặc listing.

## 18. Các kịch bản quyết định thường gặp

### Kịch bản A: Category mới, chưa có sản phẩm

Danh mục đã được phê duyệt nhưng hàng chưa về. Nếu trang chưa có nội dung hữu ích và không cần xuất hiện trong Search, có thể giữ URL với `noindex` hoặc chưa đưa vào điều hướng chính. Khi sản phẩm và nội dung được bổ sung, gỡ noindex và kiểm tra indexability.

### Kịch bản B: Category đang hoạt động, toàn bộ hàng tạm hết

Giữ trang `200`, thông báo hết hàng, giữ nội dung category có ích, đề xuất lựa chọn thay thế và thời gian dự kiến nếu xác nhận. Nếu trang hoàn toàn rỗng và không có giá trị trong thời gian dài, đánh giá lại noindex và trải nghiệm browse.

### Kịch bản C: Category bị ngừng vĩnh viễn

Nếu có category thay thế bao phủ cùng nhu cầu, dùng 301 và cập nhật internal links. Nếu không có, trả 404/410, gỡ khỏi sitemap và điều hướng nội bộ.

### Kịch bản D: Sản phẩm hết hàng vài tuần

Giữ URL, `200`, canonical và nội dung. Hiển thị OutOfStock và các lựa chọn hỗ trợ. Không redirect sang model khác, không dùng Removals Tool.

### Kịch bản E: Sản phẩm discontinued nhưng có nhiều backlink và nhu cầu manual

Giữ trang archive nếu manual, thông số và thông tin tương thích vẫn hữu ích. Nêu rõ không còn bán và liên kết đến model kế nhiệm. Không gửi sản phẩm đã ngừng bán trong Merchant Center như một offer đang chờ hàng.

### Kịch bản F: Sản phẩm discontinued, không có giá trị tham khảo

Nếu không có trang thay thế tương đương, trả 404/410. Nếu có model thay thế trực tiếp và đáp ứng cùng nhu cầu, cân nhắc 301. Không redirect sang trang chủ.

### Kịch bản G: Trang Black Friday dùng lại mỗi năm

Giữ URL evergreen. Trước mùa cập nhật thông tin năm mới; trong mùa hiển thị ưu đãi thật; sau mùa gỡ giá và CTA đã hết hạn, thay bằng thông tin ngoài mùa hoặc đăng ký nhận tin. Giữ archive riêng nếu mỗi năm có kết quả cần tra cứu.

### Kịch bản H: Trang hội nghị mỗi năm có chương trình khác nhau

Dùng URL riêng cho từng năm nếu người dùng cần xem lịch trình, diễn giả và tài liệu của từng kỳ. Tạo hub liên kết các archive. Không canonical mọi năm về một trang hiện tại nếu nội dung thực sự khác nhau.

## 19. Ma trận quyết định cho trạng thái URL

| Loại trang | Tạm thời hay vĩnh viễn? | Giá trị còn lại | Trạng thái đề xuất | Indexability và liên kết |
|---|---|---|---|---|
| Category chưa có hàng | Tạm thời | Thấp | `200` | Cân nhắc noindex; giữ trong hệ thống nếu cần. |
| Category hết hàng nhưng còn hướng dẫn/alternatives | Tạm thời | Cao | `200` | Có thể index nếu nội dung đáp ứng intent. |
| Category đã xóa, có category tương đương | Vĩnh viễn | Đã chuyển | `301` | Cập nhật internal links và sitemap. |
| Category đã xóa, không có thay thế | Vĩnh viễn | Không còn | `404`/`410` | Gỡ khỏi sitemap và internal links. |
| Product hết hàng, dự kiến nhập lại | Tạm thời | Cao | `200` | Giữ index nếu trang hữu ích; availability OutOfStock. |
| Product hết hàng, có thể backorder | Tạm thời | Cao | `200` | Thể hiện backorder và ngày giao rõ. |
| Product discontinued, trang còn manual/reviews | Vĩnh viễn | Cao | `200` archive | Có thể index nếu có nhu cầu; liên kết model mới. |
| Product discontinued, thay thế tương đương | Vĩnh viễn | Đã thay thế | `301` hoặc archive | Chọn theo việc trang cũ còn giá trị độc lập hay không. |
| Product discontinued, không thay thế/giá trị | Vĩnh viễn | Không còn | `404`/`410` | Gỡ khỏi feed, sitemap và internal links. |
| Seasonal landing page tái sử dụng | Theo mùa | Cao | `200` quanh năm | Giữ URL, cập nhật nội dung theo mùa. |
| Seasonal archive theo năm | Sự kiện đã kết thúc | Có giá trị lịch sử | `200` | Index nếu nội dung độc lập và hữu ích. |
| Seasonal page hết vòng đời | Vĩnh viễn | Không còn | `301` nếu có tương đương, nếu không `404`/`410` | Dọn sitemap và liên kết. |

## 20. Quy trình vận hành vòng đời danh mục và sản phẩm

### Bước 1: Phát hiện thay đổi trạng thái

Nhận dữ liệu từ catalog, inventory, merchandising, lịch chiến dịch hoặc đội nội dung. Không dựa duy nhất vào một lần crawl để kết luận trạng thái.

### Bước 2: Xác minh tính tạm thời

Hỏi đội vận hành về thời gian nhập hàng, khả năng thay thế, kế hoạch tái sử dụng category và lịch chiến dịch. Ghi rõ mức độ chắc chắn của dự kiến.

### Bước 3: Đánh giá giá trị URL

Kiểm tra traffic, truy vấn, backlink, internal links, nội dung, đánh giá, manual, lịch sử chiến dịch và tác vụ người dùng. Giá trị URL không chỉ là số lượt truy cập.

### Bước 4: Chọn hành động

Chọn giữ 200, noindex, 301, 404 hoặc 410 theo trạng thái thực và giá trị. Nếu có trang thay thế, xác minh mức độ tương đương trước redirect.

### Bước 5: Cập nhật nội dung và dữ liệu

Sửa thông báo trạng thái, giá, availability, CTA, lựa chọn thay thế, canonical, structured data và thông tin mùa vụ.

### Bước 6: Cập nhật kiến trúc liên kết

Sửa menu, category cha, product listing, bài viết, sitemap, feed và các module gợi ý để trỏ đến URL đúng.

### Bước 7: Kiểm tra kỹ thuật

Kiểm tra HTTP status, redirect chain, canonical, robots meta, robots.txt, rendered content, structured data và mobile.

### Bước 8: Theo dõi sau thay đổi

Dùng Search Console, analytics, server logs và báo cáo Merchant Center nếu có. Theo dõi URL bị soft 404, lỗi index, availability mismatch và traffic bất thường.

### Bước 9: Khôi phục khi trạng thái thay đổi lại

Khi hàng về hoặc mùa mới bắt đầu, khôi phục nội dung, indexability, feed và liên kết theo checklist. Kiểm tra để không còn noindex hoặc dữ liệu mùa trước bị sót.

### Sơ đồ quy trình

```mermaid
flowchart TD
    A[Phát hiện category/product/season thay đổi] --> B[Xác minh tạm thời hay vĩnh viễn]
    B --> C[Đánh giá nhu cầu, nội dung, traffic và liên kết]
    C --> D{URL còn giá trị và sẽ tiếp tục tồn tại?}
    D -->|Có| E[Giữ 200 và cập nhật nội dung/trạng thái]
    E --> F{Có nên xuất hiện trên Search?}
    F -->|Có| G[Cho index, canonical và sitemap phù hợp]
    F -->|Chưa| H[Noindex, vẫn cho crawler truy cập]
    D -->|Không| I{Có trang thay thế tương đương?}
    I -->|Có| J[301 đến URL thay thế]
    I -->|Không| K[404 hoặc 410]
    G --> L[Cập nhật internal links, feed và structured data]
    H --> L
    J --> M[Dọn sitemap và liên kết cũ]
    K --> M
    L --> N[Theo dõi Search Console/Analytics/Merchant Center]
    M --> N
```

## 21. Đo lường và giám sát

Quản lý vòng đời URL cần kết hợp dữ liệu SEO, kỹ thuật và vận hành thương mại.

### Search Console

Theo dõi:

- Page Indexing: URL indexable, noindex, not found và soft 404.
- URL Inspection: response, canonical được khai báo/chọn và nội dung đã render.
- Performance: impressions, clicks và truy vấn theo nhóm URL.
- Sitemaps: trạng thái sitemap và URL được gửi.
- Enhancement reports: lỗi structured data khi có báo cáo phù hợp.

Search Console có độ trễ và không phải hệ thống giám sát trạng thái tồn kho thời gian thực. Kết hợp với dữ liệu catalog và crawl nội bộ.

### Analytics

Phân tích:

- Organic landing sessions cho category/product/seasonal pages.
- Conversion và doanh thu theo trạng thái tồn kho.
- Click vào lựa chọn thay thế hoặc thông báo nhập hàng.
- Tỷ lệ thoát hoặc tương tác của trang hết hàng.
- Hiệu suất trước, trong và sau mùa.
- Traffic đến archive sản phẩm hoặc sự kiện cũ.

### Crawl và log

Kiểm tra:

- URL nào trả 200 nhưng nội dung rỗng.
- URL nào có noindex nhưng vẫn nằm trong sitemap.
- Redirect chain và redirect đến trang không tương đương.
- Internal links đến URL 404/410.
- Product pages không thể crawl hoặc render.
- Faceted URLs phát sinh quá nhiều biến thể.

### Merchant Center

Theo dõi trạng thái sản phẩm, availability mismatch, landing page không truy cập được và dữ liệu discontinued. Feed phải phản ánh trạng thái hiện tại của offer và khớp landing page/checkout.

### KPI nội bộ tham khảo

```text
Tỷ lệ URL có trạng thái phù hợp =
  Số URL có status/indexability đúng theo vòng đời
  / Tổng URL được kiểm tra
  × 100%

Tỷ lệ availability khớp =
  Số sản phẩm có trạng thái giống nhau ở UI, schema, checkout và feed
  / Tổng sản phẩm được kiểm tra
  × 100%

Tỷ lệ liên kết nội bộ lỗi =
  Số internal links trỏ đến URL không còn hợp lệ
  / Tổng internal links được kiểm tra
  × 100%

Tỷ lệ trang mùa vụ được cập nhật đúng hạn =
  Số landing page hoàn tất checklist trước mốc chiến dịch
  / Tổng landing page mùa vụ cần cập nhật
  × 100%
```

Đây là KPI vận hành nội bộ, không phải chỉ số xếp hạng của Google. Định nghĩa phạm vi mẫu, thời điểm và tiêu chí pass trước khi báo cáo.

## 22. Ví dụ thực hành: cửa hàng có danh mục, sản phẩm và chiến dịch theo mùa

### Bối cảnh giả định

Một cửa hàng thiết bị gia dụng có các URL sau:

| URL | Trạng thái hiện tại | Dữ liệu bổ sung |
|---|---|---|
| `/may-loc-khong-khi/` | Danh mục có 0 sản phẩm | Dự kiến nhập hàng sau 3 tuần; trang hiện chỉ có heading và thông báo rỗng. |
| `/may-loc-nuoc-a/` | Sản phẩm tạm hết hàng | Dự kiến nhập lại sau 10 ngày; có 250 đánh giá, manual và backlink. |
| `/may-loc-nuoc-b/` | Ngừng kinh doanh | Có model B2 thay thế với thông số và công dụng gần tương đương. |
| `/may-loc-nuoc-c/` | Ngừng kinh doanh | Không có sản phẩm thay thế; trang có manual kỹ thuật vẫn được tìm kiếm. |
| `/khuyen-mai-tet/` | Chương trình năm trước đã kết thúc | URL được dùng 3 năm, có backlink và nhu cầu lặp lại mỗi dịp Tết. |
| `/hoi-nghi-ban-le-2025/` | Sự kiện đã kết thúc | Có diễn giả, lịch trình và tài liệu riêng của năm 2025. |

Đây là tình huống giả định để thực hành. Các số liệu không đại diện cho website hoặc sản phẩm có thật.

### Nhiệm vụ

1. Chọn trạng thái HTTP và indexability cho từng URL.
2. Xác định nội dung cần bổ sung cho danh mục chưa có sản phẩm.
3. Đề xuất cách hiển thị và cập nhật structured data cho sản phẩm A.
4. Quyết định giữa archive và 301 cho sản phẩm B.
5. Xác định liệu trang C nên giữ làm archive hay trả 404/410.
6. Thiết kế vòng đời cho URL khuyến mãi Tết.
7. Quyết định cách liên kết và lưu trữ trang hội nghị 2025.
8. Lập danh sách cập nhật cho canonical, internal links, sitemap và feed.
9. Đề xuất KPI để kiểm tra sau khi triển khai.

### Sản phẩm cần nộp

- Bảng quyết định URL theo trạng thái.
- Bản đề xuất nội dung và CTA cho từng trang.
- Quy tắc HTTP/indexability/canonical.
- Kế hoạch cập nhật structured data, sitemap và Merchant Center.
- Checklist trước/sau thay đổi và KPI.

### Gợi ý tự đối chiếu

Danh mục máy lọc không khí có thể giữ URL `200` nhưng tạm noindex nếu hiện chỉ có heading và thông báo rỗng; khi hàng về và trang có nội dung hữu ích, gỡ noindex. Sản phẩm A nên giữ `200`, thông báo hết hàng, duy trì manual/reviews và dùng availability phù hợp. Sản phẩm B có thể 301 đến B2 nếu B2 thực sự thay thế nhu cầu của B; nếu trang B vẫn có giá trị độc lập, có thể giữ archive. Trang C có manual được tìm kiếm nên có thể giữ archive hữu ích và nói rõ đã ngừng bán. Trang Tết nên tái sử dụng URL evergreen và cập nhật trước mùa mới. Hội nghị 2025 có nội dung lịch sử riêng nên có thể giữ archive và liên kết từ hub hội nghị.

## 23. Những sai lầm thường gặp

- **Xóa category ngay khi số sản phẩm bằng 0:** có thể là tình trạng tạm thời. Xác minh kế hoạch hàng và giá trị trang trước.
- **Giữ category rỗng indexable chỉ với thông báo “không có sản phẩm”:** có thể trở thành trang mỏng hoặc soft 404. Bổ sung nội dung hữu ích hoặc dùng noindex/404 phù hợp.
- **Noindex nhưng chặn robots.txt:** crawler không đọc được chỉ thị noindex. Cho phép crawl URL cần xử lý noindex.
- **Redirect category rỗng về trang chủ:** đích không tương đương và gây trải nghiệm kém. Chỉ redirect đến trang thay thế phù hợp.
- **Xóa sản phẩm chỉ vì hết hàng vài ngày:** làm mất thông tin và khả năng khám phá. Giữ trang nếu sản phẩm có thể quay lại.
- **Để sản phẩm hết hàng hiển thị InStock:** gây sai lệch cho người dùng và dữ liệu thương mại. Đồng bộ availability.
- **Dùng Removals Tool cho hết hàng tạm thời:** có thể loại bỏ thông tin hữu ích. Giữ trang và thể hiện trạng thái.
- **Redirect mọi sản phẩm discontinued sang sản phẩm mới:** model mới có thể không tương đương. Xem xét nhu cầu manual, phụ tùng và thông tin lịch sử.
- **Giữ trang archive chỉ có tên sản phẩm:** không đủ giá trị. Bổ sung thông số, manual, trạng thái và lựa chọn thay thế nếu có.
- **Gửi sản phẩm ngừng bán trong Merchant Center như out_of_stock:** Merchant Center hướng dẫn xóa item discontinued khỏi nguồn dữ liệu. Phân biệt feed với trang archive trên website.
- **Tạo URL mới mỗi năm nhưng nội dung giống nhau:** dễ tạo duplicate và phân tán tín hiệu. Dùng URL ổn định nếu nhu cầu lặp lại.
- **Giữ ưu đãi cũ sau mùa:** gây hiểu nhầm và dữ liệu offer lỗi thời. Gỡ giá/CTA hết hạn.
- **Canonical tất cả trang năm cũ về năm hiện tại:** làm mất nội dung archive khác biệt. Chỉ canonical khi nội dung thực sự trùng hoặc rất tương tự.
- **Xóa trang sự kiện ngay sau khi kết thúc:** có thể làm mất lịch sử, tài liệu và nhu cầu tham khảo. Giữ archive nếu có giá trị.
- **Để URL 200 nhưng nội dung lỗi:** có thể tạo soft 404. Sửa lỗi render hoặc trả status phù hợp.
- **Quên sitemap và internal links:** crawler tiếp tục tìm URL cũ hoặc không khám phá URL mới. Cập nhật toàn bộ điểm liên kết.
- **Dùng `lastmod` sai:** cập nhật theo cron hoặc crawl thay vì thay đổi nội dung có ý nghĩa. Chỉ phản ánh lần sửa thực chất.

## 24. Checklist quản lý danh mục rỗng, sản phẩm hết hàng và trang mùa vụ

### Danh mục rỗng

- [ ] Đã xác minh danh mục tạm thời hay bị xóa vĩnh viễn.
- [ ] Đã kiểm tra nguyên nhân không có sản phẩm.
- [ ] Trang có nội dung hữu ích ngoài danh sách sản phẩm hay không?
- [ ] Đã chọn 200, noindex, 301 hoặc 404/410 đúng trạng thái.
- [ ] Nếu noindex, URL không bị chặn robots.txt.
- [ ] Đã kiểm tra soft 404 và nội dung render.
- [ ] Đã kiểm soát URL filter không có kết quả.

### Sản phẩm hết hàng/discontinued

- [ ] Đã xác minh thời gian và khả năng nhập lại.
- [ ] Sản phẩm tạm hết hàng vẫn giữ URL phù hợp.
- [ ] Trạng thái hết hàng hiển thị rõ trên trang.
- [ ] Giá, availability, checkout và feed nhất quán.
- [ ] Backorder/preorder có điều kiện và ngày dự kiến rõ.
- [ ] Có lựa chọn thay thế hoặc thông báo nhập hàng khi hữu ích.
- [ ] Sản phẩm discontinued được đánh giá giữa archive, 301 và 404/410.
- [ ] Không redirect hàng loạt đến trang chủ hoặc category không tương đương.
- [ ] Merchant Center đã loại item ngừng bán vĩnh viễn khỏi nguồn dữ liệu.

### Trang mùa vụ

- [ ] Đã quyết định URL evergreen hay URL riêng theo năm.
- [ ] Nội dung mỗi archive có giá trị riêng nếu giữ URL năm cũ.
- [ ] Canonical đúng và không gộp nhầm các sự kiện khác nhau.
- [ ] Trước mùa đã cập nhật ngày, sản phẩm, giá và điều kiện.
- [ ] Trong mùa đã kiểm tra offer, tồn kho và checkout.
- [ ] Sau mùa đã gỡ thông tin ưu đãi hết hạn.
- [ ] Trang ngoài mùa còn nội dung hữu ích hoặc đã xử lý indexability phù hợp.
- [ ] Sitemap và internal links phản ánh URL hiện hành.

### Theo dõi kỹ thuật

- [ ] HTTP status và redirect chain chính xác.
- [ ] Canonical, robots meta và robots.txt không xung đột.
- [ ] Sitemap chỉ chứa URL canonical/indexable phù hợp.
- [ ] Không có internal links đến URL đã xóa hoặc redirect không cần thiết.
- [ ] Structured data phản ánh đúng trạng thái hiện tại.
- [ ] Search Console, analytics và Merchant Center được theo dõi sau triển khai.

## 25. Tự kiểm tra kiến thức

1. Vì sao danh mục có 0 sản phẩm không phải lúc nào cũng nên trả 404?
2. Khi nào category rỗng nên dùng noindex?
3. Khi nào nên trả 404/410 cho category?
4. Soft 404 khác với một trang category hợp lệ nhưng tạm thời không có hàng như thế nào?
5. Vì sao Google khuyên giữ trang sản phẩm hết hàng tạm thời?
6. Khi nào sản phẩm discontinued nên giữ archive, redirect hoặc trả 404/410?
7. Vì sao không nên redirect mọi sản phẩm cũ về trang chủ?
8. Structured data và Merchant Center cần thể hiện trạng thái availability như thế nào?
9. Vì sao item discontinued trong Merchant Center cần được xử lý khác với trang archive trên website?
10. Khi nào nên tái sử dụng URL mùa vụ và khi nào nên tạo URL theo năm?
11. Vì sao canonical giữa hai trang sự kiện khác năm có thể sai?
12. Sau mùa khuyến mãi cần gỡ hoặc cập nhật những thông tin nào?
13. Khi nào một trang archive sự kiện nên tiếp tục index?
14. Sitemap và internal links cần thay đổi ra sao khi URL bị noindex, redirect hoặc xóa?
15. Những KPI nào giúp đánh giá quản lý vòng đời URL?

Người học đạt yêu cầu khi có thể phân loại đúng trạng thái URL, chọn hành động kỹ thuật phù hợp và giải thích tác động đến người dùng, crawl, index, dữ liệu sản phẩm và giá trị tìm kiếm.

## 26. Nguyên tắc áp dụng vào kiến trúc SEO thương mại điện tử

Đừng quyết định trạng thái URL chỉ từ số lượng sản phẩm hiện có. Xác minh danh mục hoặc sản phẩm còn tồn tại không, tình trạng là tạm thời hay vĩnh viễn, người dùng còn nhận được giá trị gì và có trang thay thế tương đương hay không. Danh mục hợp lệ nhưng tạm rỗng có thể giữ `200` và được noindex nếu chưa đủ nội dung; danh mục đã bị xóa có thể trả `404`/`410`; chỉ redirect khi có đích tương đương.

Sản phẩm tạm hết hàng thường nên giữ URL, nội dung và canonical, đồng thời hiển thị OutOfStock và các lựa chọn hữu ích. Đồng bộ availability giữa trang, structured data, checkout và Merchant Center. Khi sản phẩm ngừng bán vĩnh viễn, đánh giá archive, redirect hoặc xóa URL theo giá trị còn lại; đồng thời loại item discontinued khỏi feed Merchant Center theo hướng dẫn.

Với trang mùa vụ, chọn URL ổn định nếu nội dung và nhu cầu lặp lại qua các năm; dùng URL riêng khi mỗi kỳ có nội dung lịch sử độc lập. Trước, trong và sau mùa đều cần cập nhật nội dung, offer, structured data, liên kết và sitemap. Không để ưu đãi hết hạn hoặc trang rỗng giả dạng trang đang hoạt động. Theo dõi Search Console, analytics, crawl và Merchant Center để xác nhận trạng thái URL luôn khớp với thực tế kinh doanh.

## 27. Tài liệu tham khảo

- Google Search Central, [Designing a URL structure for ecommerce websites](https://developers.google.com/search/docs/specialty/ecommerce/designing-a-url-structure-for-ecommerce-sites): cấu trúc URL, canonical và khuyến nghị với category không có sản phẩm.
- Google Search Central, [Help Google understand your ecommerce website structure](https://developers.google.com/search/docs/specialty/ecommerce/help-google-understand-your-ecommerce-site-structure): liên kết điều hướng, danh mục và khả năng khám phá sản phẩm.
- Google Search Central, [Temporarily pause or disable your website](https://developers.google.com/search/docs/crawling-indexing/pause-online-business): cách giữ hiện diện Search khi hoạt động thương mại tạm dừng và cách xử lý sản phẩm hết hàng.
- Google Search Central, [Troubleshoot crawling errors](https://developers.google.com/search/docs/crawling-indexing/troubleshoot-crawling-errors): soft 404, 404/410, redirect và cách xử lý URL không còn tồn tại.
- Google Search Central, [Manage your sitemaps](https://developers.google.com/search/docs/crawling-indexing/sitemaps/overview): vai trò và cách quản lý sitemap.
- Google Search Central, [Consolidate duplicate URLs](https://developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls): canonical và hợp nhất URL trùng lặp.
- Google Merchant Center Help, [Availability](https://support.google.com/merchants/answer/6324448): trạng thái in stock, out of stock, preorder, backorder và sản phẩm discontinued.
- Google Merchant Center Help, [About landing page requirements](https://support.google.com/merchants/answer/4752265): tính nhất quán giá, tiền tệ, availability và trải nghiệm landing page.
- Google Merchant Center Help, [Product data specification](https://support.google.com/merchants/answer/7052112): yêu cầu về availability, availability date và dữ liệu sản phẩm.
