# Đo lượt khám phá sản phẩm từ kết quả web tự nhiên và các trang thông tin miễn phí trên Google

Sản phẩm có thể được người mua khám phá qua nhiều điểm chạm trên Google. Họ có thể thấy trang sản phẩm trong kết quả web tự nhiên, nhìn thấy giá và tình trạng hàng trong một kết quả merchant listing, hoặc nhấp vào một free listing được quản lý từ Google Merchant Center. Sau khi truy cập website, họ có thể xem thông tin, chọn biến thể, thêm vào giỏ và mua hàng.

Muốn đánh giá đúng hiệu quả, cần theo dõi riêng ba lớp dữ liệu:

1. **Hiệu suất tìm kiếm web tự nhiên:** Search Console cho biết trang web xuất hiện và nhận nhấp trong Google Search như thế nào. Có thể lọc Search appearance để xem merchant listings và product snippets khi website có dữ liệu.
2. **Hiệu suất Free Listings:** Merchant Center Analytics cho biết sản phẩm được hiển thị và nhận lượt truy cập từ các danh sách sản phẩm miễn phí ra sao. Trong báo cáo Merchant Center, free listings thuộc nhóm Organic traffic.
3. **Hành vi và kết quả sau truy cập:** Google Analytics 4 (GA4) hoặc hệ thống analytics khác cho biết người dùng tiếp tục xem sản phẩm, thêm giỏ, mua hàng và tạo doanh thu như thế nào.

Ba lớp này liên quan nhưng không phải ba bản sao của cùng một bộ số liệu. Chúng có phạm vi, cách ghi nhận và mô hình attribution khác nhau. Không cộng cơ học tất cả clicks hoặc impressions để tạo một con số tổng, vì có thể đếm trùng hoặc so sánh các sự kiện không cùng định nghĩa.

Bài học này hướng dẫn cách thiết lập báo cáo, hiểu các metric, phân tích theo sản phẩm và truy vấn, nối dữ liệu với hành vi mua hàng, chẩn đoán biến động và xây dựng dashboard theo dõi khả năng khám phá sản phẩm trên Google.

## 1. Phân biệt các nguồn khám phá sản phẩm

Trước khi lập báo cáo, cần hiểu nguồn nào đang đo hoạt động nào.

| Nguồn | Phạm vi chính | Câu hỏi trả lời |
|---|---|---|
| Search Console – Search results | Kết quả tìm kiếm Google trỏ đến website | Trang sản phẩm xuất hiện với truy vấn nào, có bao nhiêu impression và click? |
| Search Console – Search appearance | Kiểu kết quả cụ thể được hiển thị | Merchant listings hoặc product snippets có tạo hiển thị và click không? |
| Merchant Center – Product performance | Hiệu suất sản phẩm trên Google từ feed/listing | Sản phẩm nào được hiển thị, nhận click và tạo purchase từ traffic sản phẩm? |
| GA4 | Hành vi trên website/app sau khi truy cập | Người dùng có xem sản phẩm, thêm giỏ, mua hàng và tạo doanh thu không? |
| Hệ thống thương mại/ERP | Đơn hàng, hoàn tiền, tồn kho và biên lợi nhuận | Kết quả kinh doanh thực tế của sản phẩm là gì? |

### Kết quả web tự nhiên

Search Console Performance report ghi nhận các kết quả Google Search trỏ đến website. Trong Search type Web, phạm vi không chỉ gồm liên kết văn bản thông thường; còn có các kết quả hình ảnh, video và những trải nghiệm sản phẩm được hiển thị trong kết quả web nếu chúng trỏ đến property.

### Merchant listings

Merchant listings là các trải nghiệm tìm kiếm có thể hiển thị thông tin sản phẩm như giá, tình trạng hàng, vận chuyển và chính sách trả hàng. Search Console phân loại merchant listings trong Search appearance. Tính năng này bao gồm nhiều kiểu shopping result như Popular products và Shopping knowledge panel, ngoại trừ product snippets; dữ liệu có thể áp dụng cho kết quả Web và Google Images.

### Free Listings

Free Listings là các lượt hiển thị sản phẩm miễn phí được quản lý thông qua Google Merchant Center. Chúng được báo cáo trong Merchant Center Analytics dưới nhóm Organic traffic. Đây là nguồn cần dùng khi muốn đo riêng hiệu suất danh sách sản phẩm miễn phí được gửi hoặc quản lý trong Merchant Center.

### Product snippets

Product snippets là kết quả tìm kiếm được bổ sung thông tin sản phẩm như đánh giá, rating, giá và availability. Chúng thường phù hợp với trang đánh giá biên tập, trang so sánh hoặc trang tổng hợp sản phẩm không trực tiếp bán sản phẩm. Không nên xem Product snippets và Free Listings là cùng một chương trình.

## 2. Phân biệt Product snippets, Merchant listings và Free Listings

Ba thuật ngữ có liên quan nhưng mô tả những khái niệm khác nhau.

| Khái niệm | Bản chất | Nguồn/tín hiệu thường dùng | Mục đích |
|---|---|---|---|
| Product snippets | Kiểu hiển thị nâng cao trong Google Search | Product structured data phù hợp | Bổ sung review, rating, giá hoặc thông tin sản phẩm |
| Merchant listings | Trải nghiệm shopping trong Google Search | Product/Offer structured data và dữ liệu sản phẩm phù hợp | Hiển thị thông tin mua hàng chi tiết |
| Free Listings | Danh sách sản phẩm không trả phí từ Merchant Center | Product data trong Merchant Center và điều kiện chương trình | Giúp sản phẩm xuất hiện miễn phí trên các bề mặt Google |

Một website bán sản phẩm trực tiếp có thể triển khai Merchant Center feed và Product structured data. Trang đánh giá biên tập có thể dùng Product snippet markup nếu đáp ứng điều kiện. Một sản phẩm đủ điều kiện ở một lớp không đồng nghĩa chắc chắn xuất hiện ở mọi lớp.

### Không dùng một báo cáo thay cho báo cáo khác

- Search Console Performance dùng để đo hiệu suất kết quả tìm kiếm dẫn đến property.
- Search Console Merchant listings report dùng để theo dõi lỗi và cảnh báo structured data cho các trang bán sản phẩm.
- Merchant Center Analytics dùng để xem hiệu suất listing và traffic Organic/Ads.
- GA4 dùng để đo hành vi, key events và doanh thu sau khi truy cập.

Merchant listings report và Product snippets report là báo cáo kiểm tra tình trạng markup. Chúng không thay thế Performance report khi cần xem impressions và clicks thực tế.

## 3. Mô hình đo lường từ khám phá đến mua hàng

Có thể tổ chức hành trình đo lường thành năm giai đoạn:

1. **Sản phẩm đủ điều kiện:** sản phẩm có dữ liệu hợp lệ, được phê duyệt và có landing page truy cập được.
2. **Hiển thị:** sản phẩm hoặc trang sản phẩm xuất hiện trên Google.
3. **Nhấp và truy cập:** người dùng chọn kết quả và đi đến trang sản phẩm.
4. **Tương tác thương mại:** người dùng chọn biến thể, xem thông tin, thêm giỏ hoặc bắt đầu thanh toán.
5. **Mua hàng:** giao dịch hoàn tất và được xác nhận trong hệ thống.

| Giai đoạn | Metric tiêu biểu | Nguồn chính |
|---|---|---|
| Đủ điều kiện | Approved products, disapproved products, item issues | Merchant Center |
| Hiển thị | Impressions | Search Console hoặc Merchant Center tùy bề mặt |
| Thu hút | Clicks, CTR, average position | Search Console và Merchant Center |
| Truy cập | Sessions, landing page views | GA4 |
| Tương tác | view_item, select_item, add_to_cart, begin_checkout | GA4 |
| Giao dịch | purchase, purchase rate, revenue, refund | GA4 và hệ thống thương mại |

Không phải mọi sản phẩm đã được phê duyệt đều có impression. Không phải mọi impression đều tạo click. Không phải mọi click đều tạo session được analytics ghi nhận. Và không phải mọi session đều tạo đơn hàng.

## 4. Thiết lập Search Console để đo kết quả web tự nhiên

Search Console là nguồn bắt đầu để phân tích cách trang sản phẩm xuất hiện trong Google Search.

### Các bước thiết lập

1. Mở Search Console và chọn đúng property.
2. Vào Performance → Search results.
3. Chọn Search type là Web.
4. Chọn khoảng thời gian phù hợp.
5. Bật Total clicks, Total impressions, Average CTR và Average position.
6. Mở tab Queries để xem truy vấn.
7. Mở tab Pages để xem URL landing page.
8. Mở tab Search appearance để phân đoạn kiểu kết quả khi website có dữ liệu.
9. Phân tích thêm Countries và Devices.
10. So sánh với kỳ trước hoặc cùng kỳ năm trước.

Search type Web là phạm vi tìm kiếm web thông thường. Khi mục tiêu là đo Google Images, cần chọn Search type Image riêng. Không gộp Image Search vào Web chỉ vì cả hai có thể dẫn đến cùng trang sản phẩm.

### Lọc Search appearance

Nếu website có impressions thuộc các kiểu kết quả được hỗ trợ, bộ lọc Search appearance có thể hiển thị:

- Merchant listings.
- Product snippets.
- Các loại Search appearance khác có dữ liệu trên property.

Khi lấy dữ liệu qua Search Console API hoặc bulk export, giá trị tương ứng được biểu diễn bằng các trường như MERCHANT_LISTINGS và PRODUCT_SNIPPETS. Dùng đúng giá trị dimension khi xây dựng báo cáo tự động để tránh phân loại nhầm.

Danh sách filter chỉ xuất hiện cho kiểu kết quả mà website đã ghi nhận impressions. Không thấy Merchant listings filter không tự động chứng minh markup sai; có thể website chưa có dữ liệu hoặc chưa được hiển thị theo kiểu đó.

### Merchant listings trong Search Console

Merchant listings appearance bao gồm các trải nghiệm shopping có thông tin như giá, availability và shipping/return. Nó áp dụng cho kết quả Web và Google Images. Đây là cách phân tích hiệu suất hiển thị của kiểu kết quả merchant listing trong Search Console.

### Product snippets trong Search Console

Product snippets appearance ghi nhận kiểu kết quả nâng cao cho sản phẩm, có thể gồm review, rating, giá và availability. Với website bán hàng, hãy xem Merchant listings; với trang đánh giá hoặc tổng hợp sản phẩm không trực tiếp bán, Product snippets có thể phù hợp hơn.

## 5. Hiểu đúng các chỉ số trong Search Console

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Impressions | Số lần trang hoặc kết quả của property được hiển thị theo quy tắc Search Console | Đánh giá phạm vi hiển thị |
| Clicks | Số lượt nhấp vào kết quả dẫn đến property | Đo traffic được tạo từ Search |
| CTR | Clicks chia cho impressions | Đánh giá khả năng thu hút nhấp chuột |
| Average position | Vị trí trung bình của kết quả theo quy tắc báo cáo | Theo dõi xu hướng hiển thị, không coi là thứ hạng cố định |

Công thức CTR:

\[
CTR = \frac{Clicks}{Impressions} \times 100\%
\]

Ví dụ: một trang sản phẩm có 25.000 impressions và 750 clicks:

\[
CTR = \frac{750}{25.000} \times 100\% = 3\%
\]

### Phân biệt tổng theo property và theo page

Search Console có thể tổng hợp dữ liệu theo property hoặc theo page. Khi nhiều URL cùng property xuất hiện cho một truy vấn, tổng theo property và bảng theo page có thể khác nhau:

- Tổng theo property có thể gộp nhiều kết quả cùng property thành một impression.
- Tổng theo page ghi nhận từng URL riêng biệt.
- Position theo property là vị trí cao nhất của property.
- Position theo page là vị trí của URL cụ thể.

Vì vậy, không so trực tiếp tổng biểu đồ theo property với tổng dòng trong bảng Pages mà không xem cách nhóm dữ liệu.

### Giới hạn truy vấn

Search Console có thể ẩn một số truy vấn để bảo vệ quyền riêng tư và chỉ lưu/hiển thị các dòng quan trọng nhất. Do đó, tổng impressions và clicks có thể lớn hơn tổng những truy vấn nhìn thấy trong bảng. Không nên xem bảng Queries là danh sách đầy đủ tuyệt đối của mọi truy vấn.

## 6. Phân tích Search appearance theo mục tiêu sản phẩm

Search appearance giúp trả lời kiểu kết quả nào đang tạo hiệu quả.

### Khi Merchant listings có impressions nhưng CTR thấp

Kiểm tra:

- Giá hiển thị có cạnh tranh không.
- Ảnh có rõ và đúng sản phẩm không.
- Tên sản phẩm có phản ánh đúng nhu cầu không.
- Availability có phù hợp với kỳ vọng không.
- Shipping và return information có đầy đủ không.
- Kết quả có xuất hiện cho truy vấn phù hợp không.

### Khi Product snippets có impressions nhưng ít clicks

Kiểm tra:

- Trang đánh giá có title phù hợp không.
- Rating và review có đáng tin, có ngữ cảnh không.
- Người dùng đang tìm đánh giá hay tìm nơi mua.
- Trang có đáp ứng ý định truy vấn tốt hơn kết quả cạnh tranh không.

### Không xem markup hợp lệ là thành công traffic

Merchant listings report và Product snippets report giúp phát hiện lỗi structured data. Performance report mới cho biết kết quả có thực sự nhận impressions/clicks. Google không bảo đảm một markup hợp lệ sẽ được hiển thị trong mọi truy vấn.

## 7. Thiết lập Merchant Center để đo Free Listings

Merchant Center Analytics là nguồn phù hợp để đo hiệu suất sản phẩm trong các danh sách miễn phí.

### Điều kiện ban đầu

Theo hướng dẫn Merchant Center:

- Online store cần được xác minh/claim phù hợp trong tài khoản.
- Cần có ít nhất một sản phẩm được phê duyệt để bắt đầu thu thập traffic.
- Dữ liệu sản phẩm phải đáp ứng chính sách và yêu cầu chương trình.
- Landing page phải hoạt động và cung cấp thông tin sản phẩm phù hợp.

Sản phẩm chưa được phê duyệt không nên được kỳ vọng có hiệu suất listing bình thường. Nếu impressions bằng 0, kiểm tra trạng thái sản phẩm và chờ dữ liệu được cập nhật; traffic thấp hoặc thiếu dữ liệu cũng có thể làm báo cáo chưa hiển thị số liệu.

### Các bước xem hiệu suất

1. Đăng nhập Google Merchant Center.
2. Mở Analytics.
3. Chọn Products.
4. Chọn khoảng thời gian.
5. Dùng bộ lọc Stores để chọn Online store nếu chỉ đo cửa hàng trực tuyến.
6. Dùng bộ lọc Traffic để chọn Organic khi muốn xem free listings.
7. Xem biểu đồ clicks, impressions và CTR.
8. Mở báo cáo sản phẩm để xem từng item, brand hoặc category.
9. Tải báo cáo khi cần phân tích sâu hơn.

Trong giao diện Merchant Center hiện hành, Free Listings được báo cáo dưới Organic traffic. Khi có cửa hàng vật lý, cần tách Online store khỏi Physical stores để không trộn free listings trực tuyến với free local listings hoặc local inventory ads.

## 8. Các chỉ số trong Merchant Center Product performance

Merchant Center cung cấp các metric chính sau:

| Metric | Ý nghĩa |
|---|---|
| Impressions | Số lần sản phẩm được hiển thị trên Google |
| Clicks | Số lượt nhấp vào sản phẩm trên Google dẫn đến lượt truy cập trang chi tiết sản phẩm hoặc app |
| CTR | Clicks chia cho impressions |
| Purchases | Số giao dịch mua đến từ sản phẩm được hiển thị trên Google theo định nghĩa báo cáo |
| Purchase rate | Purchases chia cho số clicks dẫn đến lượt truy cập cửa hàng |

### Impressions

Merchant Center tính impression khi sản phẩm được hiển thị trên Google. Với báo cáo listing, impression được ghi nhận trong những trường hợp khách hàng có lựa chọn truy cập website. Một số ngưỡng dữ liệu tối thiểu có thể khiến impression thấp không xuất hiện trong báo cáo.

### Clicks

Merchant Center ghi nhận click khi hành động đó dẫn đến visit đến trang đích desktop, mobile hoặc app. Vì vậy, click của Merchant Center có định nghĩa gắn với lượt truy cập trang sản phẩm.

### Purchases

Purchase được ghi nhận khi khách hàng đã nhấp vào liên kết sản phẩm được hiển thị organic trên Google và hoàn tất quy trình mua trên website hoặc app. Chỉ xem ảnh sản phẩm hoặc nhấp vào liên kết đến trang sản phẩm không được tính là purchase.

### Purchase rate

\[
Purchase\ rate = \frac{Purchases}{Clicks\ dẫn\ đến\ visit} \times 100\%
\]

Ví dụ: sản phẩm có 400 clicks dẫn đến visit và 20 purchases:

\[
Purchase\ rate = \frac{20}{400} \times 100\% = 5\%
\]

Đây là tỷ lệ mua theo định nghĩa Merchant Center, không nhất thiết bằng GA4 session conversion rate vì hai hệ thống có cách ghi nhận và attribution khác nhau.

## 9. Phân biệt Organic, Ads và Free Listings

Trong Merchant Center, Traffic filter có thể tách Ads và Organic. Free Listings được báo cáo trong Organic traffic.

Không dùng số liệu Ads để đại diện cho free listings. Cũng không xem toàn bộ Organic traffic của website trong GA4 là Free Listings nếu không có dimension xác định nguồn phù hợp.

| Nguồn | Nơi xem | Cách hiểu |
|---|---|---|
| Free Listings | Merchant Center Analytics → Products → Traffic: Organic | Lượt hiển thị và nhấp miễn phí của sản phẩm |
| Shopping Ads | Merchant Center/Google Ads → Ads | Lượt hiển thị và nhấp trả phí |
| Local free listings | Merchant Center, Physical stores | Trải nghiệm miễn phí gắn với cửa hàng vật lý |
| Local inventory ads | Merchant Center/Google Ads, Physical stores | Trải nghiệm quảng cáo tồn kho địa phương |

Free Listings trực tuyến và free local listings không phải cùng một nguồn. Nếu website chỉ bán online, hãy tập trung vào Online store và Organic. Nếu có cửa hàng vật lý, tách nguồn online và local trong dashboard.

## 10. Kết nối Merchant Center với GA4

Kết nối Merchant Center và GA4 giúp nối dữ liệu listing với hành vi trên website.

Khi bật Merchant Center auto-tagging và liên kết GA4 phù hợp, traffic từ Free Listings có thể được phân loại trong GA4 như sau:

| Dimension | Giá trị |
|---|---|
| Source platform | Shopping Free Listings |
| Source | google |
| Medium | organic |
| Campaign | Shopping Free Listings |
| Default channel group | Organic Shopping |

Merchant Center có thể thêm tham số srsltid vào URL đích của lượt nhấp organic shopping. GA4 dùng thông tin này để phân loại traffic khi tích hợp và auto-tagging hoạt động đúng.

### Vì sao cần Source platform?

Source/medium google/organic có thể bao gồm nhiều nguồn truy cập tự nhiên từ Google. Source platform Shopping Free Listings giúp nhận diện traffic gắn với Merchant Center Free Listings rõ hơn trong GA4.

Nếu chỉ lọc source = google và medium = organic, có thể trộn:

- Kết quả web tự nhiên thông thường.
- Free Listings.
- Những nguồn organic Google khác.

Vì vậy, khi có auto-tagging, hãy dùng Source platform và campaign để phân đoạn Free Listings.

### Kiểm tra sau khi kết nối

- Merchant Center đã liên kết đúng GA4 property.
- Auto-tagging được bật theo cấu hình mong muốn.
- Landing page URL trong feed dùng đúng link/mobile_link.
- Redirect không làm mất tham số tracking.
- GA4 nhận được session với Source platform Shopping Free Listings.
- Event purchase gửi đúng currency, value, transaction_id và items.
- Không gửi purchase trùng từ nhiều nguồn tracking.

## 11. Đo hành vi sau khi người dùng vào trang sản phẩm

Sau click, cần đo người dùng có tiếp tục hành trình mua hay không.

### Các event thương mại điện tử trong GA4

| Event | Ý nghĩa |
|---|---|
| view_item_list | Người dùng xem danh sách sản phẩm |
| select_item | Người dùng chọn sản phẩm từ danh sách |
| view_item | Người dùng xem chi tiết sản phẩm |
| add_to_cart | Thêm sản phẩm vào giỏ |
| remove_from_cart | Xóa sản phẩm khỏi giỏ |
| begin_checkout | Bắt đầu thanh toán |
| add_shipping_info | Cung cấp thông tin giao hàng |
| add_payment_info | Cung cấp thông tin thanh toán |
| purchase | Hoàn tất mua hàng |
| refund | Hoàn tiền |

Không phải mọi website đều cần triển khai mọi event. Chọn event phù hợp với luồng mua hàng thực tế và đảm bảo item_id, item_name, item_brand, item_category, price, quantity và currency được gửi nhất quán.

### Những chỉ số downstream

- Sessions từ Shopping Free Listings.
- Product detail views.
- Add-to-cart sessions.
- Checkout starts.
- Purchases.
- Purchase revenue.
- Average order value.
- Refunds và cancellation nếu có dữ liệu.

Nếu người dùng nhấp listing nhưng trang tải lỗi hoặc analytics không chạy, Merchant Center clicks và GA4 sessions có thể khác nhau. Không yêu cầu hai số bằng nhau.

## 12. Liên kết key events và doanh thu

Khi Merchant Center và GA4 được liên kết, key events như purchase hoặc in-app purchase phát sinh từ organic-search clicks có thể được xuất từ GA4 sang Merchant Center reporting. Attribution của báo cáo key event trong Merchant Center dựa trên attribution model đã cấu hình trong GA4 property.

Điều này có nghĩa:

- Attribution model ảnh hưởng cách phân bổ credit cho purchase.
- Thay đổi attribution model có thể làm thay đổi số liệu được gán cho nguồn.
- Cửa sổ chuyển đổi ảnh hưởng khoảng thời gian ghi nhận.
- Purchase event cần gửi đúng transaction_id để hạn chế đếm trùng.
- Revenue cần dùng đúng currency và giá trị giao dịch.
- Refund và hủy đơn cần được xử lý trong báo cáo kinh doanh.

Không coi doanh thu được attribution cho Free Listings là doanh thu tăng thêm tuyệt đối do Free Listings tạo ra. Người dùng có thể đã tiếp xúc với các kênh khác trước khi mua. Attribution là cách phân bổ credit theo mô hình, không tự chứng minh quan hệ nhân quả.

## 13. Phân tích theo sản phẩm, thương hiệu và danh mục

Merchant Center cho phép xem hiệu suất theo sản phẩm và các nhóm như brand hoặc category trong báo cáo sản phẩm.

### Phân tích theo item

Tìm:

- Sản phẩm có impressions cao.
- Sản phẩm có clicks cao.
- Sản phẩm có CTR thấp.
- Sản phẩm có purchases hoặc purchase rate tốt.
- Sản phẩm có xu hướng tăng/giảm.
- Sản phẩm không có impression dù đã được phê duyệt.

### Phân tích theo brand

So sánh:

- Impressions theo thương hiệu.
- Clicks và CTR.
- Purchases và purchase rate.
- Số sản phẩm được phê duyệt.
- Tỷ lệ sản phẩm bị lỗi.
- Tình trạng tồn kho và giá.

Một thương hiệu có impressions cao nhưng purchase rate thấp có thể có traffic không phù hợp, giá chưa cạnh tranh hoặc trang đích chưa thuyết phục.

### Phân tích theo category

Category giúp nhìn ra nhóm sản phẩm đang có nhu cầu và nhóm đang mất hiệu suất. Tuy nhiên, category trong Merchant Center có thể theo taxonomy sản phẩm của Google hoặc taxonomy nội bộ tùy báo cáo. Hãy ghi rõ dimension đang sử dụng trước khi so sánh.

## 14. Phân tích theo truy vấn và nhu cầu thị trường

Search Console Queries cho biết truy vấn đã dẫn đến trang của website trong Google Search. Merchant Center Analytics Summary có các báo cáo Search topics/Search terms giúp quan sát xu hướng tìm kiếm và độ phổ biến tương đối.

Hai nguồn này không có cùng mục đích:

- Search Console Queries đo truy vấn đã tạo hiển thị cho property.
- Merchant Center Search topics/Search terms cung cấp góc nhìn về mức độ quan tâm và xu hướng tìm kiếm trên Google theo các bộ lọc thị trường/ngành hàng.
- Merchant Center Search trends không phải bảng đầy đủ truy vấn đã tạo impression cho từng item trong feed.

### Nhóm ý định tìm kiếm sản phẩm

Có thể phân nhóm:

- **Tên sản phẩm/model:** người dùng biết sản phẩm cụ thể.
- **Tên thương hiệu:** người dùng đang tìm một hãng.
- **Danh mục:** người dùng đang khám phá một nhóm sản phẩm.
- **Thuộc tính:** màu sắc, kích thước, công suất, dung lượng, chất liệu.
- **Nhu cầu/vấn đề:** người dùng tìm giải pháp trước khi biết tên sản phẩm.
- **So sánh:** tìm sản phẩm thay thế hoặc lựa chọn tốt hơn.
- **Giá và khuyến mại:** người dùng có ý định mua và quan tâm chi phí.

Phân nhóm này giúp kiểm tra tên sản phẩm, nội dung trang và feed có đáp ứng đúng ý định hay không.

### Cách kết hợp hai nguồn

1. Dùng Search Console để tìm truy vấn tạo impressions/clicks cho trang sản phẩm.
2. Dùng Merchant Center Search terms để quan sát nhu cầu và xu hướng thị trường.
3. Đối chiếu các chủ đề có liên quan với danh mục và sản phẩm đang bán.
4. Xác định sản phẩm có khả năng đáp ứng nhu cầu nhưng chưa được hiển thị tốt.
5. Kiểm tra title, hình ảnh, giá, availability và landing page.
6. Theo dõi thay đổi sau khi cập nhật.

Không gán một Search term trong báo cáo xu hướng của Merchant Center cho một sản phẩm cụ thể nếu báo cáo không cung cấp quan hệ đó.

## 15. Đánh giá cơ hội theo impressions, clicks và purchases

Có thể dùng ma trận sau để xác định hướng điều tra.

| Impressions | CTR/clicks | Purchase rate | Nhận định ban đầu |
|---|---|---|---|
| Cao | Cao | Cao | Sản phẩm đang được khám phá và chuyển đổi tốt |
| Cao | Thấp | Thấp hoặc chưa rõ | Kiểm tra mức phù hợp truy vấn, giá, ảnh và vị trí |
| Cao | Cao | Thấp | Trang đích, giá, tồn kho, phí giao hàng hoặc checkout có thể gây cản trở |
| Thấp | Cao | Cao | Sản phẩm có khả năng chuyển đổi tốt nhưng phạm vi khám phá còn nhỏ |
| Thấp | Thấp | Chưa đủ dữ liệu | Kiểm tra approval, feed, nhu cầu và khả năng hiển thị |
| Cao | Thấp | Cao trên nhóm nhỏ | Kiểm tra cơ cấu truy vấn và nhóm khách hàng; số tổng hợp có thể che khuất phân đoạn tốt |

Đây là khung đặt giả thuyết. Cần kiểm tra theo product, category, country, device và thời gian trước khi quyết định thay đổi.

## 16. Công thức đo lường chính

### CTR

\[
CTR = \frac{Clicks}{Impressions} \times 100\%
\]

### Purchase rate của Merchant Center

\[
Purchase\ rate = \frac{Purchases}{Clicks\ dẫn\ đến\ visit} \times 100\%
\]

### GA4 session conversion rate

\[
Session\ conversion\ rate =
\frac{Sessions\ có\ purchase}{Sessions} \times 100\%
\]

### Average order value

\[
AOV = \frac{Purchase\ revenue}{Number\ of\ transactions}
\]

### Revenue per session

\[
Revenue\ per\ session = \frac{Purchase\ revenue}{Sessions}
\]

### Product discovery value

Có thể theo dõi doanh thu hoặc lợi nhuận gộp được attribution cho nguồn Shopping Free Listings theo mô hình GA4 đã chọn. Nếu dùng lợi nhuận, cần lấy chi phí hàng hóa, giảm giá, vận chuyển, hoàn tiền và chi phí liên quan từ hệ thống thương mại.

Không so trực tiếp Purchase rate Merchant Center với Session conversion rate GA4 mà không xét mẫu số, cửa sổ attribution và phạm vi session.

## 17. Ví dụ thực hành: đo một sản phẩm qua ba hệ thống

Tình huống giả định trong một tháng:

**Search Console – Search type Web, URL sản phẩm**

| Metric | Giá trị |
|---|---:|
| Impressions | 40.000 |
| Clicks | 1.200 |
| CTR | 3,0% |
| Average position | 7,4 |

**Merchant Center – Online store, Organic traffic**

| Metric | Giá trị |
|---|---:|
| Impressions | 60.000 |
| Clicks | 1.800 |
| CTR | 3,0% |
| Purchases | 72 |
| Purchase rate | 4,0% |

**GA4 – Source platform Shopping Free Listings**

| Metric | Giá trị |
|---|---:|
| Sessions | 1.650 |
| View item events | 1.520 |
| Add to cart sessions | 210 |
| Purchase transactions | 68 |
| Purchase revenue | 102.000.000 VND |

Các số liệu trên là dữ liệu giả định nhằm minh họa cách đọc ba nguồn. Không cộng 1.200 Search Console clicks với 1.800 Merchant Center clicks thành 3.000 lượt truy cập. Hai báo cáo có thể khác phạm vi và định nghĩa. Cũng không yêu cầu 1.800 clicks của Merchant Center phải bằng 1.650 sessions GA4.

### Cách diễn giải

- Search Console cho thấy trang sản phẩm có hiển thị trong kết quả Web.
- Merchant Center cho thấy sản phẩm có thêm hiệu suất từ Organic product listings.
- GA4 ghi nhận traffic từ Shopping Free Listings và hành vi trên website.
- Merchant Center purchase rate là 72/1.800 = 4%.
- GA4 purchase/session rate là 68/1.650, xấp xỉ 4,12%.
- Hai tỷ lệ gần nhau trong ví dụ nhưng không nhất thiết phải bằng nhau trong thực tế.
- Revenue 102 triệu VND là giá trị được GA4 ghi nhận theo attribution đã cấu hình, không tự động đại diện cho doanh thu tăng thêm.

## 18. Phân biệt click, session và purchase

| Sự kiện | Hệ thống ghi nhận | Có thể không xuất hiện khi |
|---|---|---|
| Search Console click | Người dùng nhấp kết quả dẫn đến property theo quy tắc Search Console | Kết quả không dẫn đến property hiện tại hoặc hành động không được tính là click |
| Merchant Center click | Listing được nhấp và dẫn đến visit trang sản phẩm/app | Không có lượt truy cập đến landing page theo định nghĩa báo cáo |
| GA4 session | Analytics ghi nhận phiên truy cập | Trang không tải, tag không chạy, consent/ad blocker hoặc cấu hình tracking lỗi |
| GA4 purchase | Purchase event được gửi | Event bị thiếu, gửi trùng, sai transaction_id hoặc không được attribution |
| Merchant Center purchase | Purchase được attribution cho product link organic theo báo cáo | Người dùng chỉ xem ảnh hoặc mở trang mà không hoàn tất giao dịch |

Chênh lệch không nhất thiết là lỗi. Cần kiểm tra xem mỗi hệ thống đang đếm sự kiện gì, thời gian nào và theo cách attribution nào.

## 19. Phân tích theo quốc gia và thiết bị

Sản phẩm có thể có hiệu suất khác nhau giữa thị trường và thiết bị.

### Quốc gia

So sánh theo country:

- Impressions và clicks.
- CTR và purchase rate.
- Giá và currency.
- Shipping availability.
- Tồn kho theo vùng.
- Ngôn ngữ landing page.
- Nhu cầu theo mùa vụ.
- Approval và chính sách thị trường.

Không so sánh doanh thu giữa các quốc gia khi chưa quy đổi tiền tệ và chưa xét mức giá, chi phí giao hàng hoặc quy mô thị trường.

### Thiết bị

So sánh:

- Desktop, mobile và tablet.
- CTR và clicks.
- Landing page sessions.
- Tốc độ tải và Core Web Vitals.
- Tỷ lệ chọn biến thể.
- Add to cart và checkout completion.
- Lỗi thanh toán hoặc giao diện.

Một sản phẩm có CTR mobile tốt nhưng purchase rate thấp có thể gặp vấn đề ở trang đích hoặc checkout mobile. Cần kiểm tra trải nghiệm thực tế thay vì chỉ điều chỉnh feed.

## 20. Kiểm tra trạng thái phê duyệt và chất lượng dữ liệu sản phẩm

Không thể phân tích impressions hợp lý nếu không biết sản phẩm có đủ điều kiện hiển thị hay không.

### Các trường dữ liệu quan trọng

- ID ổn định.
- Title.
- Description.
- Link và mobile link.
- Image link.
- Price và currency.
- Availability.
- Brand.
- GTIN hoặc MPN khi có.
- Google product category.
- Product type nội bộ.
- Condition.
- Shipping và return information khi áp dụng.
- Variant attributes như size, color, material.

### Kiểm tra sản phẩm bị disapproved hoặc limited

Trong Merchant Center, xem:

- Item status.
- Diagnostics.
- Policy issues.
- Data quality issues.
- Landing page issues.
- Price mismatch.
- Availability mismatch.
- Image issues.
- Missing identifiers.
- Destination eligibility.

Sản phẩm bị disapproved không thể được kỳ vọng có hiệu suất free listing bình thường. Sản phẩm được phê duyệt nhưng impressions thấp có thể do nhu cầu, mức độ cạnh tranh, dữ liệu chưa đủ hoặc điều kiện hiển thị khác.

### Không kết luận từ số 0 ngay lập tức

Merchant Center ghi nhận có thể cần vài ngày để impressions xuất hiện sau khi sản phẩm được phê duyệt. Traffic thấp hoặc thiếu dữ liệu cũng có thể khiến báo cáo chưa hiển thị. Hãy kiểm tra approval, thời gian, lượng truy cập và ngưỡng báo cáo trước khi kết luận sản phẩm không được phân phối.

## 21. Kết hợp Product structured data và Merchant Center feed

Để cung cấp thông tin sản phẩm đầy đủ, doanh nghiệp có thể dùng:

- Merchant Center product feed hoặc API.
- Product/Offer structured data trên landing page.
- Nội dung hiển thị thực tế cho người dùng.

Ba nguồn cần nhất quán về:

- Tên sản phẩm.
- Mã định danh.
- Giá và currency.
- Availability.
- Hình ảnh.
- Biến thể.
- Shipping và return policy.
- URL landing page.

### Hai lớp dữ liệu hỗ trợ nhau

Merchant Center feed giúp Google nhận dữ liệu sản phẩm có cấu trúc cho các chương trình shopping, bao gồm Free Listings. Product structured data giúp Google hiểu thông tin sản phẩm trên trang và có thể hỗ trợ các merchant listing experiences trong Search.

Google khuyến nghị dùng feed và structured data cùng nhau khi phù hợp để giúp hệ thống xác minh và hiểu dữ liệu. Tuy nhiên, không phải cứ có cả hai là sản phẩm chắc chắn được hiển thị hoặc nhận traffic.

### Merchant listings và Product snippets

- Trang người bán cho phép mua trực tiếp: xem yêu cầu Merchant listings.
- Trang đánh giá biên tập hoặc tổng hợp sản phẩm: xem Product snippets.
- Không gắn Product markup cho trang danh mục chỉ để tạo rich result cho từng sản phẩm trong danh sách.
- Không đánh dấu giá, review hoặc availability không xuất hiện hoặc không đúng với nội dung thực.

## 22. Theo dõi Search Console Enhancement reports

Search Console có các báo cáo liên quan đến structured data:

- Merchant listings report: dành cho trang người dùng có thể mua sản phẩm.
- Product snippets report: dành cho các trang liên quan đến sản phẩm khác, chẳng hạn trang review hoặc aggregator.

Các báo cáo này giúp phát hiện lỗi và cảnh báo của markup. Chúng không phải báo cáo traffic thay thế cho Performance report.

### Quy trình theo dõi

1. Mở Search Console.
2. Xem Shopping → Merchant listings.
3. Kiểm tra valid items, invalid items và warnings.
4. Mở Product snippets report nếu website có trang review/aggregator phù hợp.
5. Sau khi sửa template, theo dõi số item hợp lệ và lỗi.
6. Dùng Rich Results Test và URL Inspection để kiểm tra URL mẫu.
7. Dùng Performance report để đo impressions và clicks của Search appearance.

Không dùng số valid items làm số sản phẩm đang có impression. Một item hợp lệ chỉ cho biết markup đáp ứng yêu cầu kiểm tra tương ứng, không chứng minh Google đã hiển thị nó.

## 23. Tối ưu tiêu đề sản phẩm để tăng khả năng khám phá

Title cần giúp người mua nhận ra sản phẩm và thuộc tính quan trọng.

Một cấu trúc có thể dùng:

**Thương hiệu + loại sản phẩm + model/dòng + thuộc tính phân biệt + biến thể**

Ví dụ:

- Example Máy lọc nước Model A 10 lõi, nóng lạnh.
- Example Tai nghe Bluetooth Model B, chống ồn, màu đen.
- Example Áo khoác nam chống nước, màu xanh, size L.

Không nhồi từ khóa hoặc thêm khuyến mại không có thật vào title. Title trong feed và nội dung trang cần nhất quán. Thứ tự thuộc tính có thể thay đổi theo ngành hàng và cách người mua tìm kiếm.

### Đánh giá title bằng dữ liệu

- Query nào tạo impressions?
- Product nào có CTR thấp?
- Người mua tìm brand hay model?
- Có thuộc tính nào thường xuất hiện trong truy vấn?
- Trang đích có thực sự có biến thể đó?
- Title có làm rõ model và thuộc tính phân biệt không?

Thử nghiệm thay đổi title trên một nhóm sản phẩm tương đồng và theo dõi trước/sau. Không thay toàn bộ catalog cùng lúc nếu chưa có baseline.

## 24. Tối ưu hình ảnh và thông tin sản phẩm

Hình ảnh là thành phần quan trọng trong trải nghiệm shopping.

Kiểm tra:

- Ảnh chính thể hiện đúng sản phẩm.
- Ảnh có độ phân giải và chất lượng phù hợp.
- Sản phẩm chiếm phần lớn khung hình.
- Không có watermark hoặc nội dung quảng cáo gây hiểu nhầm.
- Màu sắc và biến thể đúng với sản phẩm đang bán.
- URL ảnh ổn định và có thể truy cập.
- Không dùng ảnh placeholder.
- Ảnh trên landing page khớp ảnh trong feed.

Thông tin sản phẩm cần rõ ràng:

- Giá hiện hành.
- Availability.
- Chi phí và thời gian giao hàng.
- Chính sách đổi trả.
- Thông số và tính tương thích.
- Nội dung đánh giá có nguồn gốc.
- Lựa chọn biến thể.

Không tối ưu CTR bằng ảnh gây tò mò nhưng không đại diện đúng sản phẩm. Click không phù hợp có thể tạo traffic thấp chất lượng và giảm khả năng mua.

## 25. Tối ưu giá, shipping và trải nghiệm landing page

Người mua thường so sánh tổng chi phí và điều kiện giao dịch, không chỉ giá niêm yết.

Cần kiểm tra:

- Giá trên Google và landing page có giống nhau không.
- Currency đúng với thị trường.
- Giá sale có thời hạn và điều kiện rõ.
- Phí vận chuyển có được trình bày minh bạch.
- Thời gian giao hàng có thực tế.
- Chính sách trả hàng dễ tìm.
- Sản phẩm còn hàng ở khu vực người dùng.
- Checkout hoạt động trên thiết bị phổ biến.

Một listing có CTR tốt nhưng purchase rate thấp có thể không phải do title hoặc ảnh. Giá cuối cùng, phí vận chuyển, thời gian giao và độ tin cậy của trang đích có thể là nguyên nhân.

## 26. Phân tích sản phẩm có biến thể

Một sản phẩm có thể có nhiều biến thể về size, màu, dung lượng hoặc cấu hình. Cần bảo đảm dữ liệu và báo cáo phân biệt được item cha với biến thể.

### Trường cần quản lý

- Item ID riêng cho từng biến thể khi phù hợp.
- Item group ID để liên kết các biến thể.
- Color, size, material, pattern hoặc thuộc tính liên quan.
- Giá và availability riêng.
- Landing page đúng lựa chọn.
- Hình ảnh đại diện đúng biến thể.

### Phân tích hiệu suất

- Biến thể nào có impressions cao?
- Biến thể nào có CTR tốt?
- Biến thể nào bị từ chối?
- Biến thể nào hết hàng?
- Biến thể nào tạo purchase tốt?
- Có sự khác biệt giữa màu/size hoặc thị trường không?

Không gộp tất cả biến thể thành một kết quả nếu giá và availability khác nhau đáng kể. Ngược lại, không tạo nhiều URL biến thể chỉ để có thêm dòng báo cáo nếu chúng không có giá trị tìm kiếm riêng.

## 27. Phân tích theo danh mục và mức độ phổ biến

Merchant Center Analytics có thể cung cấp các card về sản phẩm, thương hiệu và danh mục phổ biến hoặc có xu hướng tăng/giảm. Summary cũng có thể cung cấp Search topics, Search terms và Popular products tùy dữ liệu tài khoản.

Dùng những thông tin này để:

- Phát hiện nhóm sản phẩm đang được quan tâm.
- Xem sản phẩm nào có xu hướng tăng.
- Tìm sản phẩm đối thủ hoặc thương hiệu đang được người dùng quan tâm.
- Đánh giá tồn kho cho sản phẩm có nhu cầu tăng.
- Xác định cơ hội mở rộng danh mục.
- Đối chiếu nhu cầu với danh mục sản phẩm hiện có.

### Phân biệt Popular products và product impressions

Popular products phản ánh mức độ phổ biến hoặc nhu cầu mua sắm theo dữ liệu Merchant Center. Nó không phải số impression của một listing cụ thể. Dùng Product performance để đo impressions/clicks của sản phẩm mình bán; dùng Popular products/Search trends để hiểu bối cảnh thị trường.

## 28. Chẩn đoán khi impressions thấp hoặc bằng 0

Không có impression có thể do nhiều nguyên nhân.

### Kiểm tra theo thứ tự

1. Sản phẩm đã được phê duyệt chưa?
2. Đã chọn đúng Online store và Organic traffic chưa?
3. Khoảng thời gian có đủ dài chưa?
4. Sản phẩm có nhu cầu tìm kiếm không?
5. Title và category có mô tả đúng sản phẩm không?
6. Giá, availability và landing page có hợp lệ không?
7. Có lỗi feed hoặc policy issue không?
8. URL có thể crawl và tải ổn định không?
9. Sản phẩm có bị giới hạn theo thị trường hoặc destination không?
10. Báo cáo có đủ dữ liệu để hiển thị không?

### Chẩn đoán theo nhóm

- Nếu toàn bộ sản phẩm giảm: kiểm tra feed, tài khoản, website, thị trường và thay đổi chính sách.
- Nếu một brand giảm: kiểm tra dữ liệu và danh mục của thương hiệu đó.
- Nếu một nhóm sản phẩm giảm: kiểm tra taxonomy, nhu cầu và mức cạnh tranh.
- Nếu một item giảm: kiểm tra title, ảnh, giá, availability và landing page.

Không kết luận sản phẩm bị phạt chỉ vì impressions bằng 0. Cần xem Diagnostics và điều kiện phân phối.

## 29. Chẩn đoán khi impressions tăng nhưng clicks không tăng

Trường hợp này thường biểu hiện CTR giảm.

Các giả thuyết:

- Listing xuất hiện cho truy vấn rộng hoặc ít liên quan.
- Ảnh không nổi bật hoặc không đúng biến thể.
- Title thiếu thuộc tính người dùng quan tâm.
- Giá hoặc shipping kém cạnh tranh.
- Sản phẩm hết hàng hoặc hạn chế giao hàng.
- Kết quả hiển thị ở vị trí ít nổi bật.
- Người dùng có thể so sánh sản phẩm ngay trên Google mà chưa cần click.

### Hướng xử lý

1. Phân đoạn theo product, brand, category và country.
2. Xác định nhóm impressions tăng nhưng CTR giảm.
3. Kiểm tra title, image, price và availability.
4. Xem landing page có đúng với truy vấn và biến thể không.
5. So sánh với sản phẩm cạnh tranh.
6. Thử thay đổi có kiểm soát.
7. Theo dõi CTR và purchase rate sau cập nhật.

CTR thấp không phải lúc nào cũng có nghĩa listing kém. Có thể sản phẩm đang mở rộng sang nhóm truy vấn mới; cần xem chất lượng traffic và purchase.

## 30. Chẩn đoán khi clicks tăng nhưng purchases thấp

Nếu click tăng mà purchase rate giảm, kiểm tra cả sản phẩm lẫn trải nghiệm mua hàng.

### Khả năng từ listing

- Giá hiển thị chưa gồm phí quan trọng.
- Title hoặc ảnh tạo kỳ vọng sai.
- Availability không chính xác.
- Sản phẩm không giao đến khu vực người dùng.
- Biến thể người dùng chọn đã hết hàng.

### Khả năng từ landing page

- Trang tải chậm hoặc lỗi.
- Thông tin sản phẩm thiếu.
- Giá trên trang khác với listing.
- Phí vận chuyển xuất hiện muộn.
- Chính sách trả hàng không rõ.
- CTA khó tìm.
- Checkout có lỗi.
- Phương thức thanh toán không phù hợp.

### Hướng xử lý

- Đối chiếu Merchant Center clicks với GA4 sessions.
- Kiểm tra landing page theo device và country.
- Theo dõi view_item, add_to_cart, begin_checkout và purchase.
- Kiểm tra lỗi checkout và tồn kho.
- Đo lại purchase rate sau khi sửa.

Không tăng ngân sách hoặc mở rộng listing chỉ dựa trên clicks nếu chất lượng sau truy cập đang giảm.

## 31. Chẩn đoán khi Search Console và Merchant Center khác nhau

Hai hệ thống có thể cho số clicks và impressions khác nhau vì chúng đo các phạm vi khác nhau.

| Nguyên nhân | Ảnh hưởng |
|---|---|
| Phạm vi kết quả khác nhau | Search Console đo kết quả Search trỏ đến property; Merchant Center đo product listings theo chương trình |
| Quy tắc ghi nhận click khác nhau | Merchant Center gắn click với visit trang sản phẩm/app |
| Cách tổng hợp khác nhau | Search Console có property/page aggregation và canonical URL |
| Thời gian xử lý khác nhau | Dữ liệu có thể cập nhật ở thời điểm khác nhau |
| Ngưỡng hiển thị báo cáo | Merchant Center có thể không hiển thị dữ liệu rất thấp |
| Nhiều bề mặt Google | Sản phẩm có thể xuất hiện ở nhiều shopping surfaces |
| Tracking và redirect | GA4 hoặc các hệ thống khác có thể mất hoặc phân loại khác nguồn |
| Consent/ad blocker | GA4 có thể thiếu session hoặc event dù click được ghi nhận ở nguồn khác |

### Quy trình đối chiếu

1. Chọn cùng khoảng thời gian và timezone.
2. Chọn đúng Search Console property.
3. Trong Search Console, chọn Search type Web và Search appearance phù hợp.
4. Trong Merchant Center, chọn Online store và Organic.
5. So sánh các URL hoặc item có quan hệ rõ ràng.
6. Kiểm tra canonical URL và link/mobile_link trong feed.
7. Đối chiếu GA4 bằng Source platform Shopping Free Listings.
8. Ghi rõ các metric không cùng định nghĩa.
9. Không cộng hai nguồn thành một tổng clicks nếu chưa chứng minh chúng không chồng lấn.

Mục tiêu là hiểu xu hướng và tìm sai lệch, không ép ba công cụ có cùng một con số.

## 32. Xây dựng dashboard theo ba lớp

Một dashboard nên tách acquisition, listing performance và downstream business value.

### Bảng tổng quan

| Lớp | Metric | Nguồn |
|---|---|---|
| Organic web | Web impressions, clicks, CTR, position | Search Console |
| Merchant listing | Merchant listings impressions/clicks | Search Console Search appearance |
| Product snippets | Product snippets impressions/clicks | Search Console Search appearance |
| Free Listings | Organic impressions, clicks, CTR | Merchant Center |
| Chuyển đổi listing | Purchases, purchase rate | Merchant Center |
| Downstream | Sessions, view_item, add_to_cart, purchase | GA4 |
| Giá trị | Revenue, refunds, gross margin nếu có | GA4/ERP |

### Bộ lọc nên có

- Date.
- Product ID.
- Brand.
- Category.
- Country.
- Device.
- Availability.
- Search appearance.
- Traffic source.
- Product status.

### Ghi chú trong dashboard

- Định nghĩa từng metric.
- Nguồn dữ liệu.
- Timezone.
- Attribution model.
- Ngày cập nhật gần nhất.
- Cảnh báo về dữ liệu thiếu.
- Ghi rõ không cộng các click khác nguồn khi chưa đối chiếu.

## 33. Thiết kế quy trình thử nghiệm cải thiện khám phá sản phẩm

Trước khi thay đổi, hãy lưu baseline.

### Baseline

- GSC Web impressions/clicks/CTR.
- GSC Merchant listings và Product snippets appearance nếu có.
- Merchant Center Organic impressions/clicks/CTR/purchases.
- GA4 Shopping Free Listings sessions/key events/revenue.
- Approval status và số sản phẩm đủ điều kiện.
- Giá, availability, shipping và campaign thay đổi trong kỳ.

### Thử nghiệm

Có thể chọn một nhóm sản phẩm để cải thiện:

- Title.
- Ảnh chính.
- GTIN/brand/MPN.
- Category mapping.
- Availability và price consistency.
- Shipping/return information.
- Landing page content.
- Mobile performance.
- Product structured data.

Không thay tất cả yếu tố cùng lúc nếu cần biết nguyên nhân tác động. Nếu nhiều yếu tố buộc phải thay đồng thời, ghi rõ giới hạn của kết luận.

### Đánh giá sau thay đổi

1. Kiểm tra sản phẩm vẫn được approved.
2. Kiểm tra feed và structured data.
3. Kiểm tra landing page.
4. Theo dõi impressions/clicks/CTR.
5. Theo dõi GA4 session và purchase.
6. So sánh với nhóm sản phẩm tương đồng hoặc kỳ tương đương.
7. Kiểm soát mùa vụ, giá, tồn kho và khuyến mại.
8. Ghi kết quả và quyết định mở rộng.

Không có thời gian chờ cố định cho mọi sản phẩm. Cần đủ thời gian để dữ liệu phân phối và hành vi ổn định.

## 34. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Coi Search Console Web và Merchant Center Organic là cùng một báo cáo | So sánh sai phạm vi | Ghi rõ định nghĩa và nguồn |
| Cộng clicks của GSC và Merchant Center | Có nguy cơ đếm trùng | Báo cáo riêng và đối chiếu |
| Coi Free Listings là quảng cáo | Gán sai nguồn và chi phí | Phân loại Organic trong Merchant Center |
| Coi Merchant listings report là báo cáo traffic | Nhầm kiểm tra markup với hiệu suất | Dùng Performance report cho impressions/clicks |
| Coi Product snippets là Free Listings | Trộn kiểu rich result và chương trình listing | Phân biệt theo nguồn và tính năng |
| Chỉ nhìn impressions | Không biết listing có tạo truy cập và mua hàng không | Đọc cùng clicks, CTR và purchases |
| Chỉ nhìn clicks | Không biết chất lượng traffic | Đo purchase rate và revenue |
| So purchase rate MC với GA4 session CVR trực tiếp | Mẫu số và attribution khác nhau | Ghi rõ định nghĩa từng tỷ lệ |
| Không lọc Online store và Physical stores | Trộn traffic online và local | Chọn đúng Stores filter |
| Quên lọc Organic trong Merchant Center | Trộn Ads với Free Listings | Chọn Traffic = Organic |
| Nghĩ mọi sản phẩm approved đều phải có impressions ngay | Kết luận quá sớm | Kiểm tra thời gian và ngưỡng dữ liệu |
| Coi Search terms trong Summary là truy vấn của từng item | Gán sai quan hệ dữ liệu | Dùng Search Console Queries cho URL và Search trends cho nhu cầu |
| Không bật Merchant Center auto-tagging | Khó tách Free Listings trong GA4 | Bật và kiểm tra Source platform |
| Chỉ dùng google/organic trong GA4 | Trộn nhiều nguồn Google organic | Dùng Shopping Free Listings dimension |
| Không kiểm tra feed/landing page mismatch | Sản phẩm có thể bị từ chối hoặc giảm hiển thị | Đồng bộ price, availability và URL |
| Dùng Product markup trên trang danh mục để tạo rich result cho từng item | Sai loại trang và kỳ vọng | Dùng markup phù hợp với trang sản phẩm |
| Coi markup hợp lệ là bảo đảm hiển thị | Kỳ vọng sai | Theo dõi actual performance |
| Thay title/ảnh toàn catalog cùng lúc | Khó xác định nguyên nhân | Thử nghiệm theo nhóm |
| Bỏ qua hoàn tiền và hủy đơn | Doanh thu báo cáo có thể quá cao | Đối chiếu dữ liệu thương mại |

## 35. Checklist đo lường định kỳ

### Search Console

- [ ] Đã chọn đúng property.
- [ ] Đã chọn Search type Web.
- [ ] Đã bật clicks, impressions, CTR và position.
- [ ] Đã lọc Search appearance Merchant listings/Product snippets khi có dữ liệu.
- [ ] Đã xem Queries, Pages, Countries và Devices.
- [ ] Đã so sánh kỳ tương đương.
- [ ] Đã hiểu canonical và property/page aggregation.
- [ ] Đã ghi nhận giới hạn query bị ẩn hoặc bảng dữ liệu bị cắt.

### Merchant Center

- [ ] Online store đã được xác minh.
- [ ] Sản phẩm quan trọng được approved.
- [ ] Đã chọn Stores = Online store.
- [ ] Đã chọn Traffic = Organic khi đo Free Listings.
- [ ] Đã xem impressions, clicks và CTR.
- [ ] Đã xem purchases và purchase rate khi có dữ liệu.
- [ ] Đã phân tích theo product, brand và category.
- [ ] Đã kiểm tra Diagnostics và item issues.
- [ ] Đã phân biệt online free listings với free local listings.

### GA4 và hệ thống thương mại

- [ ] Merchant Center đã liên kết đúng GA4 property.
- [ ] Auto-tagging hoạt động.
- [ ] Source platform Shopping Free Listings xuất hiện.
- [ ] Event thương mại điện tử được gửi chính xác.
- [ ] Purchase có transaction_id, currency và value.
- [ ] Không gửi purchase trùng.
- [ ] Attribution model được ghi rõ.
- [ ] Revenue và refunds được đối chiếu với hệ thống đơn hàng.

### Phân tích và hành động

- [ ] Đã xác định sản phẩm có impressions cao nhưng CTR thấp.
- [ ] Đã xác định sản phẩm có clicks cao nhưng purchase rate thấp.
- [ ] Đã kiểm tra giá, ảnh, title, availability và shipping.
- [ ] Đã phân đoạn theo country và device.
- [ ] Đã ghi baseline và ngày triển khai.
- [ ] Đã đo lại sau thay đổi.
- [ ] Không cộng clicks giữa các nguồn chưa đối chiếu.

## 36. Kết luận

Đo lượt khám phá sản phẩm từ kết quả web tự nhiên và Free Listings cần kết hợp Search Console, Merchant Center và GA4 theo đúng vai trò. Search Console cho biết trang sản phẩm xuất hiện và nhận click trong kết quả Web, đồng thời có thể phân đoạn Search appearance Merchant listings và Product snippets. Merchant Center Analytics đo hiệu suất sản phẩm từ Free Listings dưới Organic traffic với impressions, clicks, CTR, purchases và purchase rate. GA4 bổ sung sessions, hành vi thương mại, key events và doanh thu; khi liên kết Merchant Center và bật auto-tagging, traffic Free Listings có thể được nhận diện bằng Source platform Shopping Free Listings. Các báo cáo không có cùng định nghĩa nên không cộng clicks hoặc so sánh tỷ lệ mà không kiểm tra mẫu số và attribution. Hãy phân tích theo item, brand, category, query, country và device; kiểm tra approval, feed, structured data, giá, tồn kho và landing page; sau đó đo cả lượt khám phá lẫn kết quả mua hàng. Dashboard tốt phải cho biết sản phẩm được tìm thấy ở đâu, người dùng có nhấp không, và lượt truy cập đó có tạo giá trị thực tế hay không.

## Tài liệu tham khảo chính thức

- [Google Search Console Help – How are you performing on Google?](https://support.google.com/webmasters/answer/10268906): Performance report, Search type Web và cách đọc các tab.
- [Google Search Console Help – Search results dimensions and data groupings](https://support.google.com/webmasters/answer/17011259): Queries, Pages, Search appearance và định nghĩa Merchant listings/Product snippets.
- [Google Merchant Center Help – Track your product performance](https://support.google.com/merchants/answer/12159540): impressions, clicks, CTR, purchases, purchase rate và bộ lọc online/local, ads/organic.
- [Google Merchant Center Help – Track your product performance](https://support.google.com/merchants/answer/15114528): Free Listings được báo cáo dưới Organic traffic và cách theo dõi.
- [Google Analytics Help – Connect Google Merchant Center to Google Analytics](https://support.google.com/analytics/answer/11479699): auto-tagging, Shopping Free Listings source platform và xuất key events.
- [Google Search Central – Introduction to Product structured data](https://developers.google.com/search/docs/appearance/structured-data/product): phân biệt Product snippets và Merchant listings.
- [Google Search Central – Merchant listing structured data](https://developers.google.com/search/docs/appearance/structured-data/merchant-listing): yêu cầu Product/Offer và trải nghiệm merchant listing.

*Các hướng dẫn và tên dimension được đối chiếu với tài liệu Google hiện hành ngày 15/12/2026. Giao diện Merchant Center và các báo cáo có thể thay đổi theo tài khoản, quốc gia và lượng dữ liệu; hãy kiểm tra lại tài liệu chính thức khi triển khai.*
