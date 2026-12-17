# Đánh giá dự án thương mại điện tử theo phễu xem sản phẩm, thêm giỏ, thanh toán và mua hàng

Một dự án SEO thương mại điện tử không thể được đánh giá chỉ bằng thứ hạng từ khóa, lượt nhấp hoặc số phiên truy cập. Người dùng có thể tìm thấy website, mở trang sản phẩm nhưng không thêm vào giỏ; có thể thêm giỏ nhưng rời đi ở bước thanh toán; hoặc hoàn tất đơn hàng nhưng đơn bị hủy, hoàn trả hay có biên lợi nhuận quá thấp. Vì vậy, đánh giá dự án cần nối hiệu suất tìm kiếm với toàn bộ hành trình mua hàng và kết quả kinh doanh.

Phễu cơ bản gồm bốn bước: **xem sản phẩm → thêm giỏ → bắt đầu thanh toán → mua hàng**. Mỗi bước cần định nghĩa rõ, có dữ liệu đáng tin cậy và được phân đoạn theo landing page, danh mục, sản phẩm, thiết bị, nhu cầu tìm kiếm và nguồn truy cập. Khi một tỷ lệ giảm, đội ngũ phải xác định chính xác người dùng rời đi ở đâu, nhóm nào bị ảnh hưởng và nguyên nhân thuộc SEO, nội dung sản phẩm, giá/tồn kho, trải nghiệm hay quy trình thanh toán.

Bài học thuộc chương **Dự án thương mại điện tử** của SEO Fundamentals. Trọng tâm là phương pháp đánh giá một dự án SEO ecommerce bằng dữ liệu Search Console, analytics, hệ thống đơn hàng và catalog; cách thiết kế event; cách tính tỷ lệ chuyển đổi theo cùng đơn vị; và cách chẩn đoán điểm nghẽn để ưu tiên cải tiến.

## 1. Mục tiêu đánh giá dự án ecommerce

### 1.1. Đánh giá cả hiệu suất tìm kiếm và giá trị sau lượt nhấp

Một dự án SEO ecommerce có ít nhất bốn nhóm mục tiêu:

1. **Khả năng được tìm thấy:** trang danh mục, trang sản phẩm và nội dung hỗ trợ có thể được crawl, index và xuất hiện cho truy vấn phù hợp.
2. **Khả năng thu hút đúng nhu cầu:** kết quả tìm kiếm đưa người dùng đến landing page phù hợp với ý định và sản phẩm họ cần.
3. **Khả năng chuyển đổi:** người dùng xem sản phẩm, thêm giỏ, thanh toán và hoàn tất đơn.
4. **Giá trị kinh doanh:** đơn hàng hợp lệ tạo doanh thu và lợi nhuận sau khi tính hủy, hoàn trả, giảm giá, chi phí và chất lượng khách hàng.

Các nhóm này có quan hệ với nhau nhưng không thay thế nhau. Organic clicks tăng không chứng minh doanh thu tăng; purchase event tăng cũng chưa chứng minh lợi nhuận tăng nếu giá trị đơn hoặc biên lợi nhuận giảm.

### 1.2. Phân biệt mục tiêu dự án, KPI và tín hiệu chẩn đoán

- **Mục tiêu dự án:** kết quả cần đạt trong một khoảng thời gian, ví dụ tăng doanh thu thuần từ organic hoặc tăng số đơn hàng hợp lệ từ nhóm danh mục chiến lược.
- **KPI:** chỉ số được dùng để đánh giá tiến độ mục tiêu, có công thức, phạm vi, nguồn dữ liệu và người chịu trách nhiệm.
- **Tín hiệu chẩn đoán:** chỉ số giúp giải thích thay đổi, ví dụ tỷ lệ trang sản phẩm hết hàng, lỗi checkout, tỷ lệ 5xx hoặc tỷ lệ add-to-cart trên mobile.

Không cần đưa mọi event vào KPI cấp quản lý. Một dashboard tốt chọn ít KPI đại diện cho kết quả và giữ các tín hiệu chi tiết ở lớp phân tích nguyên nhân.

### 1.3. Bắt đầu từ mô hình kinh doanh

Trước khi đo, xác định:

- Website bán hàng trực tiếp, marketplace nhiều người bán, mô hình đặt trước hay đăng ký định kỳ?
- Doanh nghiệp sở hữu tồn kho hay chỉ kết nối người mua với người bán?
- Doanh thu đến từ bán hàng, hoa hồng, phí dịch vụ, thuê bao hay kết hợp?
- Giá trị đơn hàng được ghi nhận lúc đặt, lúc thanh toán hay lúc giao thành công?
- Đơn hủy, đơn COD không nhận, hoàn tiền và đổi trả được xử lý thế nào?
- Sản phẩm có vòng đời ngắn, thay đổi biến thể thường xuyên hay theo mùa vụ?

Những câu trả lời này quyết định cách định nghĩa purchase, revenue, conversion window và nhóm sản phẩm đủ điều kiện index.

## 2. Hiểu phễu ecommerce

### 2.1. Bốn bước cốt lõi

```text
Organic search result
        |
        v
Landing page / product discovery
        |
        v
Product view
        |
        v
Add to cart
        |
        v
Begin checkout
        |
        v
Purchase
        |
        v
Fulfilment / delivery / retention
```

Trong phạm vi phễu cơ bản của bài, bốn bước cần đánh giá là:

| Bước | Ý nghĩa | Câu hỏi chính |
| --- | --- | --- |
| Xem sản phẩm | Người dùng mở trang chi tiết hoặc xem sản phẩm trong danh sách | Sản phẩm và trang đích có phù hợp nhu cầu không? |
| Thêm giỏ | Người dùng thể hiện ý định mua bằng cách thêm một hoặc nhiều sản phẩm | Giá, thông tin, biến thể, tồn kho và lời kêu gọi hành động có thuyết phục không? |
| Bắt đầu thanh toán | Người dùng chuyển sang quy trình checkout | Có trở ngại về phí, vận chuyển, đăng nhập hoặc biểu mẫu không? |
| Mua hàng | Hệ thống ghi nhận giao dịch thành công theo định nghĩa thống nhất | Đơn có hợp lệ, thanh toán được và tạo giá trị không? |

### 2.2. Phân biệt event, session và đơn hàng

Một người dùng có thể xem nhiều sản phẩm, thêm nhiều mặt hàng vào giỏ, mở checkout nhiều lần và chỉ mua một lần. Do đó:

- **Event count** đếm số lần một hành động được ghi nhận.
- **Users** đếm người dùng theo cơ chế nhận diện của nền tảng phân tích.
- **Sessions** đếm phiên truy cập theo quy tắc của công cụ analytics.
- **Transactions/orders** đếm giao dịch theo hệ thống thương mại điện tử.

Không lấy tổng số event add_to_cart chia cho số session có purchase rồi gọi đó là tỷ lệ chuyển đổi theo người dùng nếu tử số và mẫu số khác đơn vị. Cần chọn một đơn vị xuyên suốt cho từng tỷ lệ, chẳng hạn session-level funnel hoặc user-level funnel.

### 2.3. Định nghĩa điểm bắt đầu và kết thúc của từng bước

Trước khi báo cáo, thống nhất:

- Product view xảy ra khi trang sản phẩm thực sự được hiển thị và event được gửi, không phải chỉ khi server render HTML.
- Add to cart xảy ra khi hệ thống chấp nhận thay đổi giỏ hàng, không phải khi người dùng chỉ nhấn nút nhưng request thất bại.
- Begin checkout xảy ra khi người dùng bắt đầu quy trình checkout có thể tiếp tục, không phải chỉ mở một modal chưa được ghi nhận.
- Purchase xảy ra khi đơn hàng được tạo thành công theo định nghĩa nghiệp vụ. Nếu hệ thống có nhiều trạng thái như pending, paid, confirmed, fulfilled, cần quy định trạng thái nào được dùng làm purchase chính và cách xử lý đơn thất bại/hủy.

Nên tách event bắt đầu với event hoàn tất. Ví dụ begin_checkout và purchase là hai bước khác nhau; không dùng một event “checkout” chung cho cả hai.

## 3. Xác định phạm vi SEO trong phễu

### 3.1. Search visibility

Google Search Console giúp đánh giá:

- Impressions, clicks, CTR và average position.
- Query và landing page nhận hiển thị.
- Quốc gia, thiết bị và search appearance.
- Xu hướng theo ngày/tuần và thay đổi trước/sau triển khai.

Phân tích riêng:

- Trang danh mục.
- Trang sản phẩm.
- Trang thương hiệu.
- Trang hướng dẫn, so sánh và nội dung hỗ trợ quyết định mua.
- Trang địa điểm hoặc bộ sưu tập nếu website có mô hình phù hợp.

Không gộp mọi loại trang thành một nhóm “organic traffic” vì mỗi nhóm phục vụ một giai đoạn khác nhau.

### 3.2. Landing page và product discovery

Người dùng có thể vào website từ trang danh mục, trang sản phẩm, bài tư vấn hoặc trang thương hiệu. Cần đo landing page ban đầu và chuỗi tương tác sau đó.

Ví dụ:

- Truy vấn “máy lọc không khí cho phòng 30m2” có thể phù hợp với trang danh mục đã lọc hoặc trang tư vấn kèm sản phẩm.
- Truy vấn tên model cụ thể thường phù hợp với trang sản phẩm có giá, tình trạng hàng, thông số và chính sách mua.
- Truy vấn so sánh có thể cần nội dung giải thích khác biệt giữa các model.

Nếu traffic tăng nhưng người dùng liên tục quay lại tìm kiếm, không mở sản phẩm hoặc rời khỏi trang ngay, cần kiểm tra độ phù hợp giữa truy vấn và landing page.

### 3.3. Từ product view đến purchase

SEO tác động trực tiếp đến khả năng thu hút và định tuyến nhu cầu; các yếu tố như giá, tồn kho, thông tin sản phẩm, phí vận chuyển, thanh toán và dịch vụ giao hàng cũng ảnh hưởng đến kết quả sau click. Khi tỷ lệ ở cuối phễu giảm, không nên mặc định nguyên nhân là SEO.

Để chẩn đoán đúng, kết hợp:

- Dữ liệu search và landing page.
- Event funnel trong analytics.
- Product catalog và tồn kho.
- Giá, khuyến mãi và phí vận chuyển.
- Checkout logs và lỗi thanh toán.
- Đơn hàng, trạng thái giao hàng, hủy và hoàn trả.

## 4. Định nghĩa từng bước trong phễu

### 4.1. Xem sản phẩm (product view)

Các tín hiệu:

- Số phiên có ít nhất một product detail view.
- Số người dùng xem sản phẩm.
- Số lượt xem sản phẩm theo item_id hoặc SKU.
- Tỷ lệ mở chi tiết từ danh sách sản phẩm.
- Tỷ lệ xem ảnh, chọn biến thể hoặc mở thông số nếu những hành động này có ý nghĩa.
- Tỷ trọng product views đến từ organic landing page.

Product view cần được xác định rõ theo hành vi. Nếu event được gửi khi component tải nhưng sản phẩm chưa thực sự hiển thị, số liệu có thể bị phồng. Cũng cần tránh gửi lặp khi người dùng chuyển tab hoặc component re-render.

### 4.2. Thêm giỏ (add to cart)

Add to cart cho thấy ý định mua mạnh hơn product view. Cần ghi nhận khi sản phẩm, số lượng và biến thể được chấp nhận vào giỏ.

Các tín hiệu:

- Sessions có ít nhất một add-to-cart.
- Users có ít nhất một add-to-cart.
- Số sản phẩm được thêm theo item.
- Tỷ lệ add-to-cart trên product-view sessions.
- Tỷ lệ thêm giỏ theo danh mục, thiết bị, giá và tồn kho.
- Số lần remove-from-cart hoặc thay đổi quantity.

Nên phân biệt:

- Nhấn nút thêm giỏ.
- Request thêm giỏ thành công.
- Sản phẩm thực sự xuất hiện trong giỏ.

Chỉ event phản ánh kết quả thành công mới nên dùng làm add-to-cart chính.

### 4.3. Bắt đầu thanh toán (begin checkout)

Begin checkout đánh dấu người dùng bắt đầu cung cấp thông tin hoặc lựa chọn cần thiết để hoàn tất đơn.

Các tín hiệu:

- Sessions bắt đầu checkout.
- Tỷ lệ từ add-to-cart sang begin checkout.
- Tỷ lệ checkout theo thiết bị.
- Tỷ lệ người dùng phải đăng nhập hoặc tạo tài khoản.
- Lỗi xác thực địa chỉ, tính phí giao hàng hoặc áp mã giảm giá.
- Tỷ lệ chọn phương thức vận chuyển và thanh toán.

Với checkout nhiều bước, có thể đo thêm:

- Add shipping info.
- Add payment info.
- Chọn phương thức giao hàng.
- Chọn phương thức thanh toán.
- Xác nhận đơn.

Đây là tín hiệu chi tiết để tìm điểm rơi; không nhất thiết phải biến mọi bước phụ thành KPI chính.

### 4.4. Mua hàng (purchase)

Purchase cần phản ánh một giao dịch được tạo thành công theo định nghĩa của doanh nghiệp. Cần thống nhất cách xử lý:

- Thanh toán trực tuyến thành công.
- Đơn COD được đặt nhưng chưa giao.
- Đơn pending chờ xác nhận.
- Đơn bị từ chối hoặc thanh toán thất bại.
- Đơn bị hủy sau khi đặt.
- Đơn hoàn trả hoặc hoàn tiền một phần/toàn phần.

Một báo cáo có thể cần hai góc nhìn:

1. **Đơn đặt thành công:** đơn được hệ thống tạo hợp lệ.
2. **Đơn hoàn tất kinh doanh:** đơn đã thanh toán/giao thành công sau khi trừ hủy và hoàn trả theo chính sách.

Không thay đổi định nghĩa purchase giữa các tháng nếu muốn so sánh xu hướng. Nếu buộc phải thay đổi, ghi chú ngày thay đổi và tính lại baseline khi có thể.

### 4.5. Sau mua hàng

Đánh giá dự án dài hạn nên theo dõi thêm:

- Refund và cancellation.
- Repeat purchase.
- Customer lifetime value (CLV/LTV) nếu có phương pháp tính phù hợp.
- Tỷ lệ khách hàng quay lại.
- Tỷ lệ đổi trả hoặc khiếu nại.
- Doanh thu thuần và lợi nhuận sau chi phí.

Các chỉ số này giúp tránh tối ưu traffic cho sản phẩm có nhiều đơn nhưng tỷ lệ hủy hoặc hoàn trả cao.

## 5. Thiết kế event ecommerce

### 5.1. Các event GA4 thường dùng

GA4 cung cấp nhóm event ecommerce được khuyến nghị. Một kế hoạch đo lường thường cân nhắc:

| Event | Khi nào gửi | Vai trò |
| --- | --- | --- |
| view_item_list | Người dùng xem danh sách sản phẩm | Đo product discovery |
| select_item | Người dùng chọn sản phẩm từ danh sách | Đo tương tác với thẻ sản phẩm |
| view_item | Người dùng xem trang chi tiết sản phẩm | Product view |
| add_to_cart | Sản phẩm được thêm thành công vào giỏ | Add to cart |
| remove_from_cart | Sản phẩm được bỏ khỏi giỏ | Chẩn đoán thay đổi ý định |
| view_cart | Người dùng xem giỏ hàng | Đo mức sử dụng giỏ |
| begin_checkout | Người dùng bắt đầu checkout | Checkout start |
| add_shipping_info | Người dùng gửi thông tin vận chuyển | Bước phụ checkout |
| add_payment_info | Người dùng gửi thông tin phương thức thanh toán | Bước phụ checkout |
| purchase | Giao dịch được ghi nhận thành công | Purchase |
| refund | Giao dịch được hoàn tiền | Đo chất lượng doanh thu |

Tên event cần tuân theo tài liệu GA4 hiện hành và được kiểm thử trong triển khai thực tế. Nếu nền tảng ecommerce đã có schema riêng, ánh xạ schema đó sang event chuẩn thay vì gửi event cùng nghĩa với nhiều tên khác nhau.

### 5.2. Parameters cho ecommerce event

Các event ecommerce thường cần thông tin mặt hàng trong items và các thông số giao dịch liên quan. Tùy event, có thể dùng:

- item_id: mã sản phẩm hoặc SKU ổn định.
- item_name: tên sản phẩm.
- item_brand: thương hiệu.
- item_category và các cấp category phù hợp.
- item_variant: màu, kích thước hoặc biến thể.
- price: giá của mặt hàng.
- quantity: số lượng.
- currency: mã tiền tệ theo chuẩn ISO 4217.
- value: giá trị hàng hóa theo quy ước của event.
- transaction_id: mã giao dịch duy nhất cho purchase.
- coupon, shipping, tax khi có và được định nghĩa đúng.

Ví dụ payload minh họa cho purchase:

```json
{
  "event": "purchase",
  "ecommerce": {
    "transaction_id": "ORD-2026-000123",
    "currency": "VND",
    "value": 1500000,
    "shipping": 30000,
    "tax": 0,
    "items": [
      {
        "item_id": "SKU-001",
        "item_name": "Máy lọc không khí A",
        "item_brand": "Brand A",
        "item_category": "Gia dụng",
        "item_variant": "Màu trắng",
        "price": 1500000,
        "quantity": 1
      }
    ]
  }
}
```

Đây là object minh họa theo cấu trúc ecommerce data layer thường dùng với Google Tag Manager; khi triển khai, object được đẩy vào dataLayer theo đúng hướng dẫn của GTM. Nếu gửi event bằng gtag hoặc Measurement Protocol, dùng schema tương ứng trong tài liệu GA4 thay vì sao chép nguyên object này. Bảo đảm transaction_id duy nhất, currency phù hợp khi gửi value, và items phản ánh đúng hàng hóa thực tế.

Với event purchase của GA4, value nên là tổng giá trị các mặt hàng được tính từ price nhân quantity; shipping và tax được gửi ở parameters riêng, không cộng vào value. Cần thống nhất cách xử lý discount để giá trị event khớp với quy tắc doanh thu mà doanh nghiệp chọn.

Không đưa tên, email, số điện thoại, địa chỉ hoặc dữ liệu cá nhân khác vào event parameters hay URL. Dùng mã định danh giao dịch/sản phẩm không chứa thông tin nhận dạng cá nhân.

### 5.3. Chống ghi nhận purchase trùng

Các nguyên nhân phổ biến:

- Trang xác nhận đơn được tải lại.
- Người dùng quay lại trang thank-you.
- Client gửi lại event khi retry mạng.
- Server và browser cùng gửi purchase mà không có cơ chế deduplication.
- Nhiều hệ thống thanh toán gửi callback lặp.

Biện pháp:

1. Dùng transaction ID duy nhất cho mỗi đơn.
2. Chỉ gửi purchase khi trạng thái đơn đạt điều kiện đã thống nhất.
3. Thiết kế cơ chế idempotency ở backend.
4. Nếu gửi event từ browser và server, thống nhất khóa deduplication theo hướng dẫn của nền tảng analytics.
5. Đối chiếu số purchase và doanh thu analytics với hệ thống đơn hàng.

Không chỉ dựa vào việc ẩn trang thank-you sau lần đầu; reload, callback và retry vẫn có thể tạo event trùng.

### 5.4. Kiểm thử event

Trước khi dùng số liệu để đánh giá:

- Dùng DebugView hoặc công cụ kiểm thử phù hợp để xác nhận event.
- Kiểm tra items, item_id, price, quantity, currency, value và transaction_id.
- Kiểm tra sản phẩm có biến thể, nhiều số lượng và coupon.
- Kiểm tra checkout thành công, thất bại, hủy và hoàn tiền.
- Kiểm tra desktop, mobile, app hoặc webview nếu thuộc phạm vi.
- Đối chiếu event với log đơn hàng ở backend.
- Kiểm tra consent và trạng thái tag.

## 6. Công thức đo từng bước

### 6.1. Quy tắc chọn mẫu số

Có hai cách phân tích phổ biến:

- **Session-level funnel:** mỗi session được tính tối đa một lần ở mỗi bước. Phù hợp để phân tích hành trình trong một phiên.
- **User-level funnel:** mỗi user được tính tối đa một lần ở mỗi bước trong cửa sổ thời gian đã định nghĩa. Phù hợp khi người dùng quay lại nhiều lần trước khi mua, nhưng phụ thuộc khả năng nhận diện người dùng và thiết lập consent.

Không trộn sessions ở mẫu số với event counts ở tử số. Nêu rõ phạm vi thời gian, timezone, channel attribution, bộ lọc bot/internal traffic và cách xử lý người dùng quay lại.

### 6.2. Tỷ lệ xem sản phẩm từ traffic organic

Nếu đo session-level:

$$
Product\ View\ Rate =
\frac{Organic\ Sessions\ with\ at\ least\ one\ Product\ View}
{Organic\ Landing\ Sessions} \times 100\%
$$

Chỉ số cho biết tỷ lệ phiên organic có xem ít nhất một sản phẩm. Nếu landing page chính là trang sản phẩm, tỷ lệ có thể cao; nếu landing page là bài tư vấn hoặc trang danh mục, cần đọc trong bối cảnh loại trang.

### 6.3. Tỷ lệ thêm giỏ

$$
Add\ to\ Cart\ Rate =
\frac{Sessions\ with\ at\ least\ one\ Successful\ Add\ to\ Cart}
{Sessions\ with\ at\ least\ one\ Product\ View} \times 100\%
$$

Đây là tỷ lệ session-level. Có thể tính riêng theo item hoặc category, nhưng phải xác định cách xử lý một session xem nhiều sản phẩm.

### 6.4. Tỷ lệ bắt đầu checkout từ giỏ

$$
Checkout\ Start\ Rate =
\frac{Sessions\ with\ Begin\ Checkout}
{Sessions\ with\ Successful\ Add\ to\ Cart} \times 100\%
$$

Nếu website cho phép mua trực tiếp mà không qua giỏ, tách luồng đó thành một funnel riêng.

### 6.5. Tỷ lệ mua từ checkout

$$
Checkout\ Completion\ Rate =
\frac{Sessions\ with\ Purchase}
{Sessions\ with\ Begin\ Checkout} \times 100\%
$$

Tỷ lệ này cần cửa sổ thời gian đủ để người dùng hoàn tất. Với checkout kéo dài hoặc thanh toán chuyển khoản, nên đo thêm theo order cohort và trạng thái đơn.

### 6.6. Tỷ lệ chuyển đổi từ xem sản phẩm đến mua

$$
Product\ to\ Purchase\ Rate =
\frac{Sessions\ with\ Purchase}
{Sessions\ with\ Product\ View} \times 100\%
$$

Đây là chỉ số tổng hợp của phần giữa và cuối phễu. Nó không thay thế việc xem từng bước, vì cùng một tỷ lệ tổng có thể đến từ nhiều kiểu điểm nghẽn khác nhau.

### 6.7. Giá trị đơn hàng và doanh thu

$$
AOV = \frac{Revenue}{Number\ of\ Orders}
$$

$$
Revenue\ per\ Organic\ Session =
\frac{Organic\ Attributed\ Revenue}{Organic\ Sessions}
$$

$$
Purchase\ Conversion\ Rate =
\frac{Organic\ Sessions\ with\ Purchase}
{Organic\ Sessions} \times 100\%
$$

Phải nêu rõ revenue là gross hay net, có bao gồm shipping/tax hay không, có trừ discount/refund/cancellation hay không và attribution model nào được sử dụng.

### 6.8. Hủy và hoàn trả

$$
Cancellation\ Rate =
\frac{Cancelled\ Orders}{Eligible\ Orders} \times 100\%
$$

$$
Refund\ Rate =
\frac{Orders\ with\ Refund}{Eligible\ Completed\ Orders} \times 100\%
$$

Định nghĩa mẫu số theo trạng thái đơn và kỳ tạo đơn. Không so sánh tỷ lệ hoàn trả của cohort chưa đủ thời gian phát sinh với cohort đã trưởng thành.

Khi mẫu số bằng 0 hoặc dữ liệu thiếu, hiển thị N/A thay vì gán 0%. Ghi rõ tỷ lệ tính theo session, user, item hay order.

## 7. Đánh giá SEO theo từng bước

### 7.1. Trước product view: search và landing page

Đo:

- GSC impressions/clicks theo query, page, device và country.
- CTR theo loại trang và nhóm intent.
- Organic landing sessions.
- Tỷ lệ landing page có product view.
- Tỷ lệ người dùng chuyển từ trang danh mục/bài tư vấn sang sản phẩm.

Chẩn đoán:

- Impressions thấp: nhu cầu, coverage danh mục, indexability, internal links hoặc mức độ phù hợp nội dung.
- Impressions cao nhưng CTR thấp: title/snippet, giá hoặc thông tin hiển thị, intent, SERP features và vị trí.
- Clicks tăng nhưng product view thấp: landing page sai intent, điều hướng khó, danh sách sản phẩm không phù hợp hoặc tracking product view lỗi.

### 7.2. Product view: chất lượng trang sản phẩm

Kiểm tra:

- Tên sản phẩm, mô tả, thông số, hình ảnh và video.
- Giá, khuyến mãi, availability và thời điểm cập nhật.
- Biến thể, kích thước, màu sắc và mã SKU.
- Review/ratings có thật và tuân thủ chính sách.
- Chính sách giao hàng, đổi trả, bảo hành và hỗ trợ.
- Internal links từ danh mục, thương hiệu, sản phẩm liên quan và nội dung tư vấn.
- Mobile UX, khả năng đọc và tốc độ tải.

Tín hiệu:

- Product-view sessions.
- Select-item rate từ danh sách.
- Tỷ lệ xem sản phẩm theo query/landing page.
- Tỷ lệ sản phẩm hết hàng trong nhóm có organic traffic.
- Add-to-cart rate theo sản phẩm và biến thể.

### 7.3. Add to cart: ý định mua

Nếu product view ổn nhưng add-to-cart giảm, kiểm tra:

- Giá có cạnh tranh và nhất quán không?
- Sản phẩm có còn hàng ở biến thể người dùng chọn không?
- Có thông tin về phí vận chuyển hoặc thời gian giao hàng không?
- CTA có dễ thấy và hoạt động trên mobile không?
- Lỗi chọn biến thể, số lượng hoặc giới hạn mua có xảy ra không?
- Review và nội dung có đủ trả lời câu hỏi trước mua không?
- Event add-to-cart có chỉ gửi khi server chấp nhận giỏ hàng không?

### 7.4. Begin checkout: ma sát trong giỏ hàng

Nếu add-to-cart tốt nhưng checkout start thấp, kiểm tra:

- Phí giao hàng xuất hiện muộn.
- Giá cuối cùng khác giá hiển thị.
- Coupon không hợp lệ hoặc khó áp dụng.
- Người dùng phải tạo tài khoản bắt buộc.
- Giỏ hàng mất dữ liệu khi đăng nhập hoặc chuyển thiết bị.
- Không có phương thức thanh toán/giao hàng phù hợp.
- CTA checkout không rõ hoặc có lỗi kỹ thuật.

Phân đoạn theo loại thiết bị, khu vực giao hàng, giá trị giỏ và nhóm khách hàng.

### 7.5. Purchase: hoàn tất thanh toán và đơn hàng

Nếu checkout start ổn nhưng purchase giảm:

- Kiểm tra lỗi payment gateway và callback.
- Kiểm tra form địa chỉ, xác thực OTP và lỗi validation.
- Kiểm tra phí phát sinh ở bước cuối.
- Kiểm tra phương thức thanh toán và độ tin cậy.
- Kiểm tra timeout, lỗi server và trạng thái đơn pending.
- Phân biệt payment success với order created và order fulfilled.
- Đối chiếu event với backend để phát hiện purchase thiếu hoặc trùng.

Không dùng SEO để giải thích một lỗi thanh toán đang xảy ra ở backend.

## 8. Vai trò của cấu trúc website và catalog

### 8.1. Trang danh mục

Trang danh mục thường phục vụ truy vấn rộng hoặc thương mại:

- Có nội dung giới thiệu và phân loại rõ ràng.
- Liên kết đến sản phẩm phù hợp.
- Có bộ lọc hữu ích nhưng không tạo vô hạn URL indexable.
- Canonical, robots và pagination nhất quán.
- Không để trang danh mục rỗng hoặc gần như trùng lặp.

### 8.2. Trang sản phẩm

Một trang sản phẩm nên có URL ổn định, nội dung riêng biệt và thông tin cập nhật. Tránh:

- Tạo URL riêng cho mọi trạng thái tracking hoặc sort không cần thiết.
- Tạo nhiều trang gần như giống nhau cho biến thể mà không có giá trị tìm kiếm riêng.
- Để trang hết hàng hiển thị giá/tồn kho sai.
- Đưa sản phẩm không còn kinh doanh vào sitemap mà không có chính sách vòng đời.
- Dùng nội dung mô tả sao chép từ nhà cung cấp cho hàng nghìn sản phẩm mà không bổ sung thông tin hữu ích.

### 8.3. Biến thể sản phẩm

Màu sắc, kích thước hoặc dung lượng có thể được biểu diễn bằng một trang sản phẩm với lựa chọn biến thể hoặc bằng URL riêng. Chọn kiến trúc dựa trên nhu cầu tìm kiếm và mức độ khác biệt thực tế:

- Nếu biến thể không có nhu cầu tìm kiếm độc lập và nội dung gần như giống nhau, tránh tạo nhiều URL cạnh tranh.
- Nếu biến thể có khác biệt đáng kể về thuộc tính, giá, availability hoặc nhu cầu, cần cân nhắc cách thể hiện và canonical phù hợp.
- Bảo đảm người dùng và crawler truy cập được biến thể cần thiết.
- Dữ liệu có cấu trúc phải khớp với nội dung nhìn thấy và trạng thái thực tế.

### 8.4. Sản phẩm hết hàng hoặc ngừng kinh doanh

Không có một hành động duy nhất phù hợp với mọi trường hợp:

- Hết hàng tạm thời nhưng sẽ nhập lại: giữ trang nếu còn giá trị, cập nhật availability và đề xuất lựa chọn thay thế.
- Ngừng bán nhưng có sản phẩm thay thế rõ ràng: cung cấp hướng dẫn và liên kết hữu ích; cân nhắc redirect khi thực sự tương đương.
- Sản phẩm đã kết thúc vòng đời, không có thay thế và không còn giá trị: dùng chính sách phù hợp với nội dung và nhu cầu, tránh redirect hàng loạt về trang chủ.

Theo dõi số trang hết hàng có organic clicks, số trang trả lỗi, số URL còn trong sitemap và tác động đến product-view/add-to-cart.

### 8.5. Faceted navigation và internal search

Bộ lọc theo giá, thương hiệu, màu, kích thước và thuộc tính có thể tạo số lượng URL rất lớn. Cần quyết định:

- Tổ hợp nào có nhu cầu tìm kiếm độc lập và xứng đáng có landing page?
- Tổ hợp nào chỉ phục vụ người dùng và nên kiểm soát crawl/index?
- URL parameter nào thay đổi nội dung thực, parameter nào chỉ thay đổi thứ tự hoặc tracking?
- Canonical và internal links có nhất quán không?
- Trang kết quả không có sản phẩm được xử lý ra sao?

Không đưa mọi URL tìm kiếm nội bộ vào index. Ưu tiên landing page danh mục/bộ sưu tập được tuyển chọn, có nguồn cung và nội dung đủ giá trị.

## 9. Dữ liệu có cấu trúc và thông tin sản phẩm

Structured data có thể giúp công cụ tìm kiếm hiểu thông tin sản phẩm và đủ điều kiện cho một số trải nghiệm hiển thị. Với ecommerce, thường xem xét:

- Product.
- Offer hoặc AggregateOffer khi phù hợp.
- Review/AggregateRating khi đánh giá hợp lệ và hiển thị trên trang.
- Availability.
- Price và currency.
- Product identifiers khi có.
- Variant information theo hướng dẫn hiện hành.

Dữ liệu có cấu trúc phải phản ánh chính xác nội dung người dùng nhìn thấy. Không khai báo giá, đánh giá, tồn kho hoặc ưu đãi không có thật. Structured data không bảo đảm rich result sẽ xuất hiện và không thay thế chất lượng nội dung, crawlability hay khả năng chuyển đổi.

Khi giá và tồn kho thay đổi thường xuyên, đồng bộ catalog, trang HTML, structured data và feed thương mại để tránh mâu thuẫn.

## 10. Thiết lập baseline và mục tiêu

### 10.1. Chọn khoảng thời gian

Baseline nên đủ dài để bao quát biến động thông thường. Với ecommerce, cần cân nhắc:

- Mùa vụ và ngày lễ.
- Khuyến mãi lớn.
- Ngày trả lương hoặc chu kỳ mua sắm.
- Thay đổi giá và tồn kho.
- Thay đổi tracking hoặc consent.
- Thay đổi website, CMS, URL hoặc checkout.

So sánh cùng kỳ năm trước khi mùa vụ quan trọng; dùng tuần/tháng gần nhất để theo dõi vận hành; ghi chú campaign và thay đổi lớn.

### 10.2. Chốt định nghĩa dữ liệu trước khi đặt mục tiêu

Ghi lại:

- Timezone và ngày chốt báo cáo.
- Channel definition cho organic.
- Attribution model và lookback/conversion window.
- Đơn vị tính ở từng funnel step.
- Định nghĩa order, purchase, cancellation và refund.
- Cách xử lý bot, internal traffic và giao dịch test.
- Nguồn dữ liệu chuẩn cho doanh thu và đơn hàng.

Nếu định nghĩa thay đổi giữa kỳ, cần chú thích và tránh so sánh trực tiếp như thể không có thay đổi.

### 10.3. Đặt mục tiêu theo driver

Thay vì chỉ đặt “tăng organic revenue 20%”, chia thành các driver:

- Tăng clicks đến nhóm trang có nhu cầu phù hợp.
- Tăng tỷ lệ product view từ organic landing sessions.
- Cải thiện add-to-cart rate của nhóm sản phẩm chiến lược.
- Giảm checkout abandonment ở thiết bị có lỗi.
- Tăng tỷ lệ đơn hoàn tất và giảm hủy/hoàn.

Không giả định các tỷ lệ có thể nhân độc lập nếu các nhóm người dùng và sản phẩm khác nhau. Dùng baseline thực tế để lập kịch bản và theo dõi tác động.

## 11. Ví dụ thực hành: đánh giá phễu của một cửa hàng ecommerce

### 11.1. Bối cảnh và phạm vi

Một cửa hàng bán thiết bị gia dụng trực tuyến muốn đánh giá đóng góp của SEO trong một tháng. Đội dự án chọn session-level funnel cho phiên organic landing, và chỉ tính mỗi session một lần ở từng bước:

- Organic landing sessions: 100.000.
- Sessions có ít nhất một product view: 60.000.
- Sessions có add-to-cart thành công: 12.000.
- Sessions có begin checkout: 9.000.
- Sessions có purchase: 3.600.
- Doanh thu hàng hóa gắn với các purchase trong báo cáo, chưa gồm shipping/tax: 5.400.000.000 VND.

Các con số là dữ liệu giả định để minh họa phương pháp; khi áp dụng phải lấy từ hệ thống thực tế và thống nhất attribution.

### 11.2. Tính các tỷ lệ

**Tỷ lệ xem sản phẩm từ organic landing sessions**

$$
Product\ View\ Rate =
\frac{60.000}{100.000} \times 100\% = 60\%
$$

**Tỷ lệ thêm giỏ trên phiên xem sản phẩm**

$$
Add\ to\ Cart\ Rate =
\frac{12.000}{60.000} \times 100\% = 20\%
$$

**Tỷ lệ bắt đầu checkout trên phiên thêm giỏ**

$$
Checkout\ Start\ Rate =
\frac{9.000}{12.000} \times 100\% = 75\%
$$

**Tỷ lệ hoàn tất checkout**

$$
Checkout\ Completion\ Rate =
\frac{3.600}{9.000} \times 100\% = 40\%
$$

**Tỷ lệ mua trên phiên xem sản phẩm**

$$
Product\ to\ Purchase\ Rate =
\frac{3.600}{60.000} \times 100\% = 6\%
$$

**Tỷ lệ mua trên organic landing sessions**

$$
Organic\ Session\ Purchase\ Rate =
\frac{3.600}{100.000} \times 100\% = 3,6\%
$$

**Doanh thu trên organic landing session**

$$
Revenue\ per\ Organic\ Session =
\frac{5.400.000.000}{100.000} = 54.000\ VND
$$

**Giá trị đơn hàng trung bình (AOV)**

Nếu 3.600 purchase tương ứng 3.600 transaction ID duy nhất và doanh thu trong ví dụ là doanh thu của chính các đơn đó:

$$
AOV = \frac{5.400.000.000}{3.600} = 1.500.000\ VND
$$

### 11.3. Đọc kết quả

| Chỉ số | Kết quả | Câu hỏi tiếp theo |
| --- | ---: | --- |
| Product view rate | 60% | Landing page có đưa người dùng đến sản phẩm phù hợp? |
| Add-to-cart rate | 20% | Giá, tồn kho, biến thể và thông tin sản phẩm có thuyết phục? |
| Checkout start rate | 75% | Giỏ hàng và phí giao hàng có rõ ràng? |
| Checkout completion rate | 40% | Thanh toán, địa chỉ, OTP hoặc lỗi checkout có gây rơi rụng? |
| Product-to-purchase rate | 6% | Toàn bộ hành trình từ product view đến purchase đang hoạt động thế nào? |
| Purchase rate trên organic sessions | 3,6% | Organic đang tạo đơn ở mức nào theo định nghĩa đã chọn? |
| Revenue per organic session | 54.000 VND | Giá trị doanh thu trung bình gắn với một organic session là bao nhiêu? |
| AOV | 1.500.000 VND | Giá trị hàng hóa trung bình của một transaction duy nhất là bao nhiêu? |

Không nên kết luận 40% checkout completion là tốt hay xấu nếu chưa có baseline, benchmark phù hợp, cơ cấu thanh toán và loại sản phẩm. Dùng tỷ lệ này để so sánh cohort, thiết bị, phương thức thanh toán và trước/sau thay đổi.

### 11.4. Chẩn đoán theo từng kịch bản

**Kịch bản A: organic clicks tăng nhưng product view rate giảm**

- Phân đoạn landing page theo query và loại trang.
- Kiểm tra title/snippet có tạo kỳ vọng sai không.
- Kiểm tra danh mục có sản phẩm phù hợp và còn hàng không.
- Xem menu, bộ lọc và liên kết đến sản phẩm.
- Xác minh event view_item không bị mất hoặc đổi cách gửi.

**Kịch bản B: product view tăng nhưng add-to-cart rate giảm**

- Phân đoạn theo SKU, category, device và price band.
- Kiểm tra giá, availability, phí giao hàng và biến thể.
- Đánh giá ảnh, thông số, review và nội dung mô tả.
- Kiểm tra lỗi nút add-to-cart và request backend.
- So sánh sản phẩm hết hàng với sản phẩm còn hàng.

**Kịch bản C: add-to-cart tốt nhưng checkout start giảm**

- Kiểm tra phí vận chuyển và thuế hiển thị muộn.
- Kiểm tra giỏ hàng có bị mất khi đăng nhập không.
- Kiểm tra coupon, điều kiện khuyến mãi và ngưỡng giao hàng miễn phí.
- Kiểm tra CTA checkout trên mobile.
- Phân đoạn theo giá trị giỏ và khu vực giao hàng.

**Kịch bản D: checkout start tốt nhưng purchase thấp**

- Xem payment failure rate theo phương thức.
- Kiểm tra OTP, validation, timeout và lỗi server.
- Đối chiếu order status với event purchase.
- Kiểm tra purchase bị ghi thiếu hoặc trùng.
- Xem tỷ lệ người dùng rời đi khi biết tổng phí cuối cùng.

## 12. Phân đoạn để tìm nguyên nhân

### 12.1. Theo loại landing page

- Trang danh mục.
- Trang sản phẩm.
- Trang thương hiệu.
- Trang bộ sưu tập.
- Bài hướng dẫn/so sánh.
- Trang khuyến mãi.

So sánh product-view rate và purchase rate giữa các loại landing page để xác định trang nào thu hút đúng nhu cầu.

### 12.2. Theo query và search intent

- Brand vs non-brand.
- Truy vấn sản phẩm cụ thể.
- Truy vấn danh mục.
- Truy vấn so sánh/thông tin.
- Truy vấn giá, khuyến mãi hoặc availability.
- Truy vấn theo địa điểm nếu có cửa hàng.

Search Console không cung cấp dữ liệu nhận dạng người dùng để nối trực tiếp từng query với một đơn hàng cụ thể. Thực tế thường phân tích query ở cấp tổng hợp, sau đó dùng landing page và dữ liệu analytics để hiểu nhóm hành vi. Không tuyên bố một query cụ thể tạo ra một transaction cụ thể nếu dữ liệu không hỗ trợ kết luận đó.

### 12.3. Theo sản phẩm và catalog

- Category và subcategory.
- Brand.
- SKU/item ID.
- Price band.
- Margin band nếu doanh nghiệp cho phép dùng.
- In-stock/out-of-stock.
- Product age hoặc lifecycle.
- Có/không có review hợp lệ.
- Sản phẩm mới, bán chạy, sắp ngừng kinh doanh.

### 12.4. Theo thiết bị và địa lý

- Mobile, desktop, tablet.
- Quốc gia, tỉnh/thành hoặc khu vực giao hàng.
- New vs returning users.
- Logged-in vs guest nếu được đo hợp lệ.
- Phương thức giao hàng/thanh toán.

Nếu mobile có add-to-cart rate tốt nhưng checkout completion thấp, hãy kiểm tra form, bàn phím, OTP, ví điện tử và tốc độ phản hồi trên mobile trước khi thay đổi nội dung SEO.

### 12.5. Theo thời gian và cohort

- Ngày trong tuần và giờ trong ngày.
- Mùa vụ, campaign và kỳ khuyến mãi.
- Cohort theo ngày đầu tiên vào website.
- Cohort theo lần thêm giỏ.
- Cohort theo ngày tạo đơn.

Với giao dịch có độ trễ, so sánh cohort sau khi đã có cùng khoảng thời gian trưởng thành. Tránh so sánh cohort mới chỉ có vài ngày với cohort cũ đã có đủ thời gian mua và hoàn tất đơn.

## 13. Đánh giá tác động thay đổi SEO và website

### 13.1. Ghi nhận thay đổi

Mỗi thay đổi quan trọng nên có annotation:

- Ngày phát hành.
- URL/template/category bị ảnh hưởng.
- Loại thay đổi: title, content, internal links, schema, canonical, indexation, UX, checkout hoặc pricing.
- Nhóm đối chứng nếu có.
- Kết quả kỳ vọng.
- Chỉ số chính và guardrail.

### 13.2. Không quy mọi thay đổi doanh thu cho SEO

Doanh thu ecommerce còn chịu ảnh hưởng của:

- Giá và khuyến mãi.
- Tồn kho.
- Chi phí quảng cáo và campaign.
- Nhu cầu thị trường.
- Đối thủ.
- Phương thức giao hàng/thanh toán.
- Thay đổi consent, analytics và attribution.
- Tỷ lệ hủy, hoàn tiền và khả năng vận hành.

Khi đánh giá tác động SEO, cần kiểm tra những yếu tố này và dùng nhóm trang/sản phẩm đối chứng nếu khả thi.

### 13.3. Thiết kế thử nghiệm

Ví dụ thử nghiệm:

- Cải thiện nội dung và cấu trúc trang sản phẩm cho một nhóm SKU.
- Cải thiện internal links đến nhóm danh mục.
- Thay đổi title/meta description theo một nhóm truy vấn.
- Cải thiện hiển thị giá, availability và thông tin giao hàng.
- Đơn giản hóa checkout trên mobile.

Chọn metric chính trước khi thử nghiệm. Ví dụ, với thay đổi trang sản phẩm, metric chính có thể là add-to-cart rate của nhóm đủ điều kiện; guardrail gồm organic clicks, purchase rate, refund rate và lỗi trang. Không chọn metric sau khi đã thấy kết quả.

## 14. Dashboard đánh giá dự án

Một dashboard hữu ích có thể chia thành bốn lớp:

| Lớp | Chỉ số tiêu biểu | Người sử dụng |
| --- | --- | --- |
| Business outcome | Orders, net revenue, gross profit, AOV, cancellations/refunds | Quản lý kinh doanh |
| Ecommerce funnel | Product views, add-to-cart, checkout starts, purchases và conversion rates | Ecommerce/product team |
| SEO acquisition | GSC impressions/clicks/CTR, organic sessions, landing page và query groups | SEO/content team |
| Technical/data guardrails | Indexability, status, schema errors, stock sync, event QA, checkout errors | SEO/engineering/analytics |

Nên có:

- Bộ lọc theo ngày, channel, landing page, category, SKU, device và country.
- So sánh với baseline hoặc cùng kỳ.
- Annotation các lần release, campaign và thay đổi giá/tồn kho.
- Cảnh báo khi event mất đột ngột, purchase trùng hoặc checkout error tăng.
- Drill-down từ KPI tổng đến nhóm sản phẩm và URL.

Không đưa toàn bộ query, SKU và event vào một biểu đồ tổng hợp. Dashboard cấp quản lý cần ít chỉ số; phân tích chi tiết cần báo cáo riêng.

## 15. Các sai lầm thường gặp

- **Đếm event thay vì phiên hoặc người dùng:** số event tăng do một người thao tác nhiều lần không đồng nghĩa conversion rate tăng.
- **Trộn đơn vị ở tử số và mẫu số:** event counts chia cho sessions có thể tạo tỷ lệ khó diễn giải.
- **Ghi add-to-cart khi chỉ nhấn nút:** request thất bại vẫn bị tính như ý định mua thành công.
- **Ghi purchase ở trang cảm ơn mỗi lần tải:** refresh tạo đơn trùng.
- **Không dùng transaction ID:** khó đối chiếu và khử trùng lặp.
- **Không nối catalog và tồn kho:** SEO đưa người dùng đến sản phẩm hết hàng.
- **Đánh giá mọi product page như nhau:** sản phẩm giá cao, cần tư vấn có hành trình khác sản phẩm mua nhanh.
- **Bỏ qua phí vận chuyển và tổng giá:** người dùng rời giỏ khi thấy chi phí cuối.
- **Chỉ xem purchase mà bỏ qua hủy/hoàn:** doanh thu báo cáo cao hơn giá trị thực.
- **So sánh mùa vụ không tương đồng:** thay đổi nhu cầu bị nhầm là tác động SEO.
- **Nhầm GSC clicks với GA4 sessions:** hai nguồn có định nghĩa và phạm vi khác nhau.
- **Nối query với đơn hàng ở cấp cá nhân khi không có dữ liệu:** suy luận vượt quá khả năng đo.
- **Đưa mọi URL lọc/biến thể vào index:** tạo nhiều trang trùng hoặc ít giá trị.
- **Dùng structured data sai giá/tồn kho:** thông tin tìm kiếm không khớp với trang.
- **Đặt mục tiêu chỉ bằng traffic:** không biết traffic có tạo đơn và lợi nhuận hay không.

## 16. Checklist đánh giá dự án ecommerce

### Phạm vi và mục tiêu

- [ ] Đã xác định mô hình kinh doanh và nguồn doanh thu.
- [ ] Đã xác định nhóm danh mục/SKU nằm trong phạm vi.
- [ ] Đã thống nhất định nghĩa order, purchase, cancellation và refund.
- [ ] Đã chọn KPI kết quả và guardrail.
- [ ] Đã chốt baseline, timezone và attribution.

### Search và landing page

- [ ] Đã phân đoạn GSC theo query, page, device và country.
- [ ] Đã phân loại landing page: category, product, brand, editorial.
- [ ] Đã kiểm tra indexability, canonical, robots và sitemap.
- [ ] Đã kiểm tra title, nội dung và intent.
- [ ] Đã kiểm tra internal links và điều hướng đến sản phẩm.

### Funnel và event

- [ ] Product view được ghi nhận đúng.
- [ ] Add-to-cart chỉ ghi khi thao tác thành công.
- [ ] Begin checkout có định nghĩa rõ.
- [ ] Purchase có transaction ID duy nhất.
- [ ] Các bước dùng cùng đơn vị ở từng công thức.
- [ ] Event không bị gửi trùng khi reload/retry.
- [ ] Đã kiểm thử các event ecommerce và parameters items.

### Catalog và trải nghiệm

- [ ] Giá, availability và biến thể chính xác.
- [ ] Trang sản phẩm có thông tin hữu ích và cập nhật.
- [ ] Hết hàng/ngừng bán có chính sách URL rõ ràng.
- [ ] Bộ lọc và URL parameters được kiểm soát.
- [ ] Structured data khớp nội dung hiển thị.
- [ ] Checkout hoạt động trên desktop và mobile.

### Kết quả và chẩn đoán

- [ ] Đã tính product view rate.
- [ ] Đã tính add-to-cart rate.
- [ ] Đã tính checkout start rate.
- [ ] Đã tính checkout completion rate.
- [ ] Đã tính product-to-purchase và purchase rate.
- [ ] Đã đối chiếu revenue với hệ thống đơn hàng.
- [ ] Đã phân tích hủy, hoàn trả và biên lợi nhuận khi có dữ liệu.
- [ ] Đã phân đoạn điểm rơi theo landing page, category, SKU và device.

## 17. Nguồn tham khảo chính thức

- [Google Analytics: Measure ecommerce](https://developers.google.com/analytics/devguides/collection/ga4/ecommerce): hướng dẫn đo lường ecommerce bằng GA4 và các event liên quan.
- [Google Analytics: Recommended events](https://developers.google.com/analytics/devguides/collection/ga4/reference/events): danh sách event được khuyến nghị và parameters.
- [Google Analytics Help: DebugView](https://support.google.com/analytics/answer/7201382): kiểm tra event trong quá trình triển khai.
- [Google Search Console Help: Performance report](https://support.google.com/webmasters/answer/7576553): phân tích impressions, clicks, CTR, position, query và page.
- [Google Search Central: Product structured data](https://developers.google.com/search/docs/appearance/structured-data/product): dữ liệu có cấu trúc cho trang sản phẩm.
- [Google Search Central: Merchant listing structured data](https://developers.google.com/search/docs/appearance/structured-data/merchant-listing): thông tin sản phẩm và ưu đãi cho merchant listing.
- [Google Search Central: Faceted navigation](https://developers.google.com/search/docs/crawling-indexing/crawling-managing-faceted-navigation): quản lý crawl với URL lọc và điều hướng theo facet.
- [Google Search Central: Core Web Vitals](https://developers.google.com/search/docs/appearance/core-web-vitals): các chỉ số trải nghiệm trang.

## Kết luận

Đánh giá dự án ecommerce bằng cách nối hiệu suất tìm kiếm với hành trình xem sản phẩm, thêm giỏ, bắt đầu checkout và mua hàng. Mỗi bước phải có định nghĩa event rõ ràng, đơn vị tính nhất quán và dữ liệu được kiểm thử. Search Console cho biết website được tìm thấy qua truy vấn và landing page nào; analytics cho biết hành vi trong phễu; catalog và hệ thống đơn hàng xác nhận sản phẩm, giao dịch, doanh thu, hủy và hoàn trả. Khi tỷ lệ giảm, phân đoạn theo landing page, danh mục, SKU, thiết bị và cohort để xác định điểm rơi trước khi chọn giải pháp. Một dự án SEO ecommerce chỉ được đánh giá đầy đủ khi tăng trưởng tìm kiếm dẫn đến đơn hàng hợp lệ và giá trị kinh doanh bền vững.
