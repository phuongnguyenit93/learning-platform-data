## Lấy mẫu theo template, loại trang và mức quan trọng

Một website có thể có hàng nghìn hoặc hàng triệu URL. Kiểm tra thủ công từng URL thường tốn thời gian, trong khi chỉ xem vài trang được chọn ngẫu nhiên lại dễ bỏ sót các mẫu lỗi quan trọng. Thiết kế mẫu audit giúp đội SEO kiểm tra có hệ thống, phát hiện vấn đề lặp lại theo template, đánh giá từng loại trang và dành đủ nguồn lực cho những URL có tác động kinh doanh lớn.

Mẫu audit tốt phải trả lời được ba câu hỏi: website có những nhóm trang nào, nhóm nào được tạo bởi cùng một template hoặc quy trình, và trang nào quan trọng hơn đối với người dùng cùng mục tiêu kinh doanh. Từ đó, đội ngũ có thể kết hợp kiểm tra toàn bộ trang trọng yếu với lấy mẫu đại diện cho phần còn lại. Kết quả cần ghi rõ phạm vi, cách chọn mẫu, số lượng đã kiểm tra và giới hạn suy rộng.

Bài học này hướng dẫn xác định tổng thể URL cần audit, phân biệt template với loại trang, phân tầng theo mức quan trọng, lựa chọn giữa kiểm tra toàn bộ và lấy mẫu, tính cỡ mẫu khi cần ước lượng tỷ lệ lỗi, chọn URL ngẫu nhiên có thể tái lập, phân bổ mẫu theo từng nhóm, kiểm tra các trường hợp rủi ro cao và đánh giá xem lỗi phát hiện ở một URL có thể áp dụng cho cả template hay không. Bài cũng cung cấp ví dụ thực hành, ma trận lấy mẫu, biểu mẫu ghi nhận và checklist để một nhóm có thể lặp lại quy trình qua các đợt audit.

## 1. Vì sao cần lấy mẫu khi audit SEO?

Một website thương mại điện tử có thể có hàng chục nghìn trang sản phẩm, hàng trăm trang danh mục, nhiều trang bộ lọc, bài hướng dẫn, trang thương hiệu, trang địa phương và các trang chức năng. Một website xuất bản có thể có nhiều bài viết, trang tác giả, chuyên mục, tag, trang tìm kiếm nội bộ và archive. Các trang này không có cùng cấu trúc, mục đích hay mức độ quan trọng.

Nếu chỉ audit trang chủ và một vài bài viết, đội ngũ chưa kiểm tra được:

- Template sản phẩm có canonical sai hay thiếu dữ liệu sản phẩm không.
- Trang danh mục có phân trang, liên kết nội bộ và nội dung giới thiệu hợp lý không.
- Trang lọc có tạo quá nhiều URL trùng lặp hoặc crawl traps không.
- Bài viết cũ có cấu trúc dữ liệu, ngày cập nhật hoặc liên kết nội bộ lỗi không.
- Trang chuyển đổi quan trọng có bị noindex hoặc chặn crawl ngoài ý muốn không.
- Một thay đổi template gần đây có ảnh hưởng đồng loạt đến hàng trăm URL không.

Lấy mẫu giúp kiểm tra một phần có thiết kế của tổng thể. Khi nhóm trang được xác định đúng và mẫu được chọn có chủ đích, đội ngũ có thể nhận ra vấn đề phổ biến mà không cần đọc thủ công từng URL.

Tuy nhiên, mẫu chỉ đại diện cho tổng thể trong phạm vi thiết kế lấy mẫu. Một mẫu nhỏ không chứng minh mọi URL đều sạch. Nếu lỗi rất hiếm, lỗi chỉ xuất hiện ở một locale hoặc trang có mức quan trọng cao, mẫu ngẫu nhiên chung có thể không bắt gặp. Vì vậy, audit SEO thường cần kết hợp lấy mẫu thống kê với kiểm tra theo rủi ro và kiểm tra toàn bộ một số nhóm quan trọng.

## 2. Ba chiều phân nhóm: template, loại trang và mức quan trọng

Ba chiều này trả lời ba câu hỏi khác nhau:

| Chiều phân nhóm | Câu hỏi | Ví dụ |
|---|---|---|
| Template | Trang được dựng bằng cấu trúc hoặc thành phần kỹ thuật nào? | Product detail template, category template |
| Page type | Trang phục vụ mục đích hoặc ý định nào? | Trang sản phẩm, danh mục, bài hướng dẫn |
| Importance | Nếu trang có lỗi, tác động đến người dùng hoặc kinh doanh lớn đến đâu? | Trang tạo doanh thu, landing page chiến dịch, trang chính sách |

Không nên dùng ba khái niệm thay thế cho nhau. Một trang sản phẩm là page type; nó có thể dùng một trong nhiều template khác nhau. Một template có thể phục vụ nhiều loại trang. Mức quan trọng là thuộc tính ưu tiên, không phải loại template.

### 2.1. Template

Template là cấu trúc hoặc bộ thành phần được dùng để tạo nhiều URL. Ví dụ:

- Product detail template.
- Category listing template.
- Article template.
- Author profile template.
- Location page template.
- Search results template.
- Faceted navigation template.

Một lỗi trong template dùng chung có thể ảnh hưởng nhiều URL. Vì vậy, cần chọn nhiều trang từ từng template, đồng thời kiểm tra template hoặc component ở cấp hệ thống nếu có quyền truy cập.

### 2.2. Loại trang

Page type mô tả chức năng của trang trong website và hành trình người dùng:

- Trang chủ.
- Trang danh mục hoặc hub.
- Trang sản phẩm hoặc dịch vụ.
- Trang bài viết hoặc hướng dẫn.
- Trang so sánh hoặc landing page.
- Trang tác giả hoặc chuyên gia.
- Trang địa điểm hoặc chi nhánh.
- Trang chính sách, hỗ trợ hoặc FAQ.
- Trang tìm kiếm nội bộ, lọc và phân trang.
- Trang chức năng như đăng nhập, giỏ hàng hoặc checkout.

Hai trang cùng template có thể khác nhau về mục đích. Ví dụ, trang sản phẩm chủ lực và trang sản phẩm sắp ngừng kinh doanh có thể cùng template nhưng khác mức quan trọng.

### 2.3. Mức quan trọng

Mức quan trọng thể hiện tác động nếu trang có vấn đề:

- Trang mang lại doanh thu hoặc lead lớn.
- Trang có lượng organic clicks hoặc impressions cao.
- Trang có nhiều backlink hoặc được trích dẫn.
- Trang là điểm vào quan trọng trong hành trình chuyển đổi.
- Trang đại diện cho thương hiệu, sản phẩm chủ lực hoặc thị trường chiến lược.
- Trang chứa thông tin pháp lý, hỗ trợ hoặc an toàn người dùng.

Một URL có thể quan trọng dù organic traffic hiện tại thấp. Ví dụ, trang thanh toán có thể không xuất hiện trên Google nhưng vẫn rất quan trọng với trải nghiệm và hoạt động kinh doanh. Không nên chỉ dùng traffic để xác định độ ưu tiên.

## 3. Xác định mục tiêu của đợt audit trước khi lấy mẫu

Thiết kế mẫu phụ thuộc vào câu hỏi audit. Hãy xác định mục tiêu trước:

- Ước lượng tỷ lệ URL có lỗi kỹ thuật trong một nhóm.
- Tìm lỗi phổ biến do template hoặc component gây ra.
- Kiểm tra các trang quan trọng nhất trước khi phát hành.
- Điều tra nguyên nhân sụt giảm organic traffic.
- Đánh giá khả năng crawl và index của các loại trang.
- Kiểm tra chất lượng nội dung theo từng page type.
- Xác minh thay đổi sau migration hoặc redesign.
- Kiểm tra các trang được tạo bởi một CMS, locale hoặc nhóm biên tập cụ thể.

Nếu mục tiêu là tìm lỗi nghiêm trọng ở trang tạo doanh thu, cần kiểm tra toàn bộ tập trang quan trọng có thể xác định. Nếu mục tiêu là ước lượng tỷ lệ lỗi của hàng chục nghìn URL, cần một mẫu xác suất có định nghĩa rõ ràng. Nếu mục tiêu là tìm nguyên nhân của một sự cố vừa xảy ra, cần lấy mẫu tập trung vào các URL có cùng dấu hiệu và thay đổi liên quan.

Không dùng một mẫu duy nhất cho mọi câu hỏi. Một mẫu phù hợp để ước lượng tỷ lệ lỗi toàn site có thể không đủ để kiểm tra trang chiến lược hoặc một template mới.

## 4. Xác định tổng thể URL (population)

Population là toàn bộ đơn vị có thể được chọn vào mẫu trong phạm vi audit. Trước khi lấy mẫu, cần xác định:

- Domain, subdomain hoặc property nào nằm trong phạm vi.
- Có bao gồm HTTP/HTTPS, www/non-www hoặc các locale không.
- Khoảng thời gian dữ liệu được dùng để tạo danh sách.
- Chỉ lấy URL indexable hay cả URL bị noindex, redirect và lỗi.
- Có bao gồm URL parameter, trang lọc, phân trang và URL canonical trùng không.
- Có bao gồm trang chức năng không dành cho tìm kiếm không.
- Đơn vị lấy mẫu là URL, page entity, template instance hay nhóm nội dung.

Không xác định population rõ sẽ dẫn đến mẫu sai. Ví dụ, nếu chỉ lấy URL đang index từ Search Console, các trang bị noindex sai hoặc bị chặn crawl có thể không xuất hiện trong danh sách. Nếu audit khả năng crawl/index, population cần có nguồn dữ liệu rộng hơn một báo cáo chỉ chứa URL đã index.

### 4.1. Nguồn tạo inventory

Có thể kết hợp:

- Website crawl từ crawler SEO.
- XML sitemap.
- CMS hoặc database export.
- Product feed hoặc danh mục nội dung.
- Search Console Page indexing và URL Inspection.
- Analytics landing pages.
- Danh sách trang có chuyển đổi hoặc doanh thu.
- Danh sách URL quan trọng do product/content/business owner cung cấp.

Mỗi nguồn có độ bao phủ khác nhau. Sitemap có thể thiếu URL bị quên cập nhật; crawler không thể tìm URL mồ côi nếu không có nguồn khám phá; analytics chỉ chứa URL có lượt truy cập; Search Console không phải danh sách toàn bộ URL trên website.

### 4.2. Lưu snapshot inventory

Ghi ngày lấy dữ liệu, nguồn, bộ lọc, số URL trước và sau chuẩn hóa. Nếu audit lặp lại sau một tháng, snapshot giúp giải thích khác biệt do website thêm hoặc xóa URL thay vì nhầm thành thay đổi chất lượng.

## 5. Chuẩn hóa URL trước khi phân nhóm

Một trang có thể xuất hiện nhiều lần dưới các biến thể:

- HTTP và HTTPS.
- www và non-www.
- Chữ hoa và chữ thường.
- Có hoặc không có dấu gạch chéo cuối.
- Query parameter theo tracking hoặc bộ lọc.
- Fragment.
- URL redirect.
- URL có canonical sang URL khác.

Trước khi chọn mẫu, cần xác định quy tắc chuẩn hóa và giữ lại URL gốc để truy vết. Không xóa mọi query parameter một cách máy móc vì một số parameter có thể tạo nội dung hoặc trạng thái trang khác nhau.

### 5.1. Phân biệt URL với page entity

Một sản phẩm có thể có nhiều URL do màu sắc, kích cỡ hoặc bộ lọc. Nếu mục tiêu là audit template sản phẩm, đơn vị có thể là product page entity và một số URL đại diện cho biến thể. Nếu mục tiêu là audit crawl traps, từng URL parameter có thể là đơn vị cần kiểm tra riêng.

Ghi rõ đơn vị lấy mẫu để không đếm cùng một trang nhiều lần hoặc bỏ sót biến thể kỹ thuật quan trọng.

## 6. Lập bản đồ template và page type

Có thể tạo bảng phân loại như sau:

| Page type | Template | Ví dụ URL | Dấu hiệu nhận diện |
|---|---|---|---|
| Homepage | Home | / | Trang gốc |
| Category | Category listing | /category/.../ | Danh mục và danh sách sản phẩm |
| Product | Product detail | /product/.../ | SKU, giá, tồn kho, CTA |
| Article | Editorial article | /blog/.../ | Tác giả, ngày, nội dung |
| Guide hub | Content hub | /guides/.../ | Điều hướng đến nhiều bài |
| Location | Local landing | /locations/.../ | Địa chỉ, giờ, dịch vụ |
| Search/filter | Search or faceted | /search?... | Kết quả truy vấn và bộ lọc |
| Policy | Policy page | /policies/.../ | Điều khoản, đổi trả, quyền riêng tư |

Không suy ra template chỉ từ URL pattern. Cùng một pattern có thể được xử lý bởi các template khác nhau sau migration hoặc trong nhiều hệ thống CMS. Kiểm tra cấu trúc HTML, class/component, CMS type hoặc metadata nếu có.

### 6.1. Một URL có nhiều nhãn

Một trang sản phẩm tại thị trường Singapore có thể được gắn:

- Page type: Product.
- Template: Product detail v3.
- Locale: en-SG.
- Market: Singapore.
- Importance: High.
- Business unit: Appliances.

Các chiều này giúp lọc mẫu theo nhiều mục tiêu mà không cần tạo một loại trang mới cho từng kết hợp.

## 7. Xác định mức quan trọng của trang

Không có một công thức bắt buộc cho mọi website. Hãy chọn các tín hiệu phù hợp với mô hình kinh doanh và ghi rõ cách tính.

Các tín hiệu thường dùng:

| Tín hiệu | Ý nghĩa | Nguồn dữ liệu |
|---|---|---|
| Organic clicks | Mức sử dụng từ tìm kiếm | Search Console |
| Organic impressions | Mức độ xuất hiện trên SERP | Search Console |
| Conversions | Khả năng tạo hành động mục tiêu | Analytics/CRM |
| Revenue or margin | Đóng góp kinh doanh | Ecommerce/finance |
| Backlinks/referrals | Mức độ được tham chiếu | Link tools/analytics |
| Strategic role | Vai trò chiến lược | Business owner |
| User criticality | Tầm quan trọng với tác vụ người dùng | Product/support |
| Legal/safety role | Rủi ro nếu thông tin sai | Legal/compliance |

### 7.1. Chia mức quan trọng

Một cách phân loại dễ vận hành:

| Tier | Định nghĩa | Ví dụ |
|---|---|---|
| Critical | Lỗi có thể gây mất giao dịch, gây hại hoặc ảnh hưởng hệ thống cốt lõi | Checkout, đăng nhập, trang chính sách quan trọng |
| High | Trang có giá trị kinh doanh, traffic hoặc vai trò chiến lược cao | Trang sản phẩm chủ lực, category lớn |
| Medium | Trang có vai trò hỗ trợ đáng kể | Bài hướng dẫn có traffic ổn định |
| Low | Trang ít tác động hoặc nội dung dài hạn ít sử dụng | Trang archive cũ, tag ít truy cập |

Tier phải phản ánh mục tiêu audit. Một trang checkout có thể không được index và không cần đánh giá SEO on-page giống landing page, nhưng vẫn phải nằm trong phạm vi kiểm tra trải nghiệm và kỹ thuật nếu audit bao gồm hành trình chuyển đổi.

### 7.2. Dùng điểm số nếu cần

Có thể tạo điểm nội bộ từ các thành phần đã chuẩn hóa:

    Importance score =
      30% business value
      + 25% organic visibility
      + 20% conversion contribution
      + 15% strategic role
      + 10% user/legal criticality

Đây chỉ là ví dụ trọng số để bắt đầu. Không coi điểm số là sự thật khách quan hoặc chỉ số Google. Điều chỉnh trọng số theo mục tiêu, chuẩn hóa thang đo và ghi rõ phiên bản công thức. Nếu một trang có rủi ro an toàn hoặc pháp lý, có thể xếp Critical bất kể điểm tổng.

## 8. Đánh giá rủi ro của template và nhóm trang

Mức quan trọng của trang khác với xác suất template có lỗi. Một template mới vừa được phát hành có thể có rủi ro cao dù các URL trong đó chưa có traffic.

Các yếu tố rủi ro:

- Template hoặc component vừa thay đổi.
- CMS hoặc plugin vừa cập nhật.
- Nhóm trang có lỗi crawl/index trong quá khứ.
- Nhiều URL cùng trả status bất thường.
- Canonical, robots hoặc hreflang được sinh tự động.
- Nội dung được import từ nguồn ngoài.
- Nhóm trang có nhiều biến thể parameter.
- Locale hoặc market mới triển khai.
- Có sự sụt giảm clicks hoặc impressions bất thường.
- Có phản ánh của người dùng hoặc bộ phận hỗ trợ.

Có thể phân loại rủi ro Low/Medium/High/Critical để quyết định mức kiểm tra. Ghi lý do xếp loại, tránh dùng điểm rủi ro mà không giải thích.

## 9. Khi nào nên kiểm tra toàn bộ thay vì lấy mẫu?

Kiểm tra toàn bộ (census) phù hợp khi:

- Population nhỏ và có thể kiểm tra trong nguồn lực hiện có.
- Trang thuộc nhóm Critical hoặc có hậu quả lớn nếu bỏ sót.
- Có một tập URL đã biết cần xác minh 100%, ví dụ URL trong security incident.
- Kiểm tra sau migration đối với redirect mapping hoặc canonical quan trọng.
- Kiểm tra các trang pháp lý, giao dịch hoặc trang chính có yêu cầu rõ.
- Cần xác nhận một thay đổi áp dụng cho tất cả URL của nhóm.
- Hệ thống có thể kiểm tra tự động toàn bộ URL bằng crawl hoặc script an toàn.

Không nên lấy mẫu để bỏ qua các trang quan trọng đã xác định được. Nếu 20 URL tạo ra phần lớn doanh thu, có thể kiểm tra cả 20 trước rồi lấy mẫu ở nhóm còn lại.

## 10. Khi nào lấy mẫu là hợp lý?

Lấy mẫu phù hợp khi:

- Population lớn và có cấu trúc tương đối đồng nhất trong từng nhóm.
- Kiểm tra thủ công tốn nhiều thời gian.
- Mục tiêu là ước lượng tỷ lệ lỗi hoặc phát hiện mẫu vấn đề.
- Cần kiểm tra sâu nội dung, UX hoặc SERP intent thay vì chỉ chạy crawler.
- Có thể xác định và chọn URL đại diện theo quy tắc minh bạch.

Lấy mẫu không thay thế các kiểm tra tự động có thể chạy toàn bộ site. Ví dụ, có thể crawl tất cả URL để lấy status code, title, canonical và indexability, rồi lấy mẫu để đọc nội dung, kiểm tra trải nghiệm, tính hữu ích hoặc tính chính xác theo page type.

## 11. Các phương pháp lấy mẫu

| Phương pháp | Cách chọn | Phù hợp khi | Giới hạn |
|---|---|---|---|
| Simple random | Chọn ngẫu nhiên từ toàn bộ population | Nhóm tương đối đồng nhất | Có thể bỏ sót nhóm nhỏ |
| Stratified random | Chia tầng rồi chọn ngẫu nhiên trong từng tầng | Có nhiều template/page type | Cần phân loại chính xác |
| Proportionate stratified | Số mẫu mỗi tầng tỷ lệ với quy mô tầng | Ước lượng kết quả toàn population | Tầng nhỏ có thể có quá ít mẫu |
| Disproportionate stratified | Tăng mẫu cho tầng nhỏ hoặc rủi ro cao | Cần kiểm tra nhóm quan trọng | Khi tổng hợp phải cân trọng số |
| Systematic | Chọn mỗi k URL sau điểm bắt đầu ngẫu nhiên | Danh sách lớn đã được xáo trộn tốt | Có thể lệch nếu danh sách có chu kỳ |
| Cluster | Chọn một số cụm rồi kiểm tra đơn vị trong cụm | Website có vùng/chi nhánh/hệ thống tách biệt | Các URL trong cụm có thể giống nhau |
| Risk-based/purposive | Chọn trang có dấu hiệu hoặc rủi ro cao | Điều tra sự cố và trang quan trọng | Không đại diện để ước lượng tỷ lệ chung |
| Census | Kiểm tra toàn bộ | Nhóm nhỏ hoặc quan trọng | Tốn nguồn lực nếu population lớn |

Trong audit SEO, cách thực tế thường là kết hợp: census cho Critical, risk-based cho URL có dấu hiệu, stratified random cho phần còn lại.

## 12. Phân tầng theo template trước, sau đó theo page type

Stratification là chia population thành các nhóm riêng (strata) trước khi chọn mẫu. Mỗi URL nên thuộc một tầng xác định cho mục tiêu audit cụ thể.

Ví dụ:

1. Chia theo template: Product v2, Product v3, Category, Article, Location.
2. Trong mỗi template, chia theo page type hoặc đặc tính quan trọng: sản phẩm chủ lực, sản phẩm thường, danh mục lớn, bài mới, bài cũ.
3. Gắn locale hoặc market nếu có khác biệt về cấu trúc và nội dung.
4. Gắn importance tier và risk tier.

Không nhất thiết tạo mọi tổ hợp có thể có. Nếu chia quá nhiều chiều, nhiều tầng sẽ chỉ còn một hoặc hai URL, làm mẫu phức tạp mà không tăng khả năng phân tích. Chỉ tách một tầng khi có lý do: template khác, quy trình khác, rủi ro khác hoặc mục tiêu audit khác.

### 12.1. Tách nhóm khi có khác biệt thực chất

Nên tách Product v2 và Product v3 nếu HTML, schema, canonical hoặc cách render khác nhau. Không cần tách hai nhóm chỉ vì một nhóm có màu thương hiệu khác nếu cấu trúc và logic SEO giống nhau.

Nên tách en-SG và en-AU nếu mỗi thị trường có URL, nội dung, giá hoặc chính sách khác nhau. Nếu chỉ có một bản tiếng Anh chung và không có khác biệt thị trường, có thể audit chung.

## 13. Phân bổ mẫu theo quy mô tầng

Với lấy mẫu phân tầng tỷ lệ, số mẫu trong tầng h có thể tính:

\[
n_h = n \times \frac{N_h}{N}
\]

Trong đó:

- \(N_h\): số URL trong tầng h.
- \(N\): tổng URL của các tầng.
- \(n\): tổng số URL cần lấy mẫu.
- \(n_h\): số mẫu phân bổ cho tầng h.

Ví dụ population có 1.000 URL:

| Tầng | Số URL | Tỷ trọng | Mẫu nếu tổng n = 100 |
|---|---:|---:|---:|
| Product | 500 | 50% | 50 |
| Category | 200 | 20% | 20 |
| Article | 250 | 25% | 25 |
| Location | 50 | 5% | 5 |
| Tổng | 1.000 | 100% | 100 |

Phân bổ tỷ lệ phù hợp khi muốn ước lượng kết quả cho toàn bộ population. Nhưng nếu tầng Location có rủi ro cao hoặc chỉ có 50 URL và cần phân tích sâu, 5 mẫu có thể quá ít. Khi đó có thể tăng mẫu ở tầng này, đồng thời ghi nhận rằng mẫu không còn tỷ lệ và cần dùng trọng số khi tổng hợp ước lượng chung.

## 14. Cỡ mẫu để ước lượng tỷ lệ lỗi

Nếu mục tiêu là ước lượng tỷ lệ URL có một đặc điểm hoặc lỗi trong một population lớn, có thể dùng công thức cỡ mẫu cho tỷ lệ:

\[
n_0 = \frac{z^2 p(1-p)}{e^2}
\]

Trong đó:

- \(z\): hệ số theo mức tin cậy; khoảng 1,96 cho mức 95% trong điều kiện xấp xỉ chuẩn.
- \(p\): tỷ lệ dự kiến. Nếu chưa biết, dùng 0,5 để có cỡ mẫu bảo thủ lớn nhất.
- \(e\): sai số tuyệt đối mong muốn, ví dụ 0,10 tương đương 10 điểm phần trăm.

Khi population hữu hạn có quy mô N, có thể hiệu chỉnh:

\[
n = \frac{n_0}{1 + \frac{n_0 - 1}{N}}
\]

Ví dụ, muốn ước lượng tỷ lệ một loại lỗi trong 1.200 URL, với mức tin cậy 95%, p = 0,5 và sai số 10 điểm phần trăm:

\[
n_0 = \frac{1.96^2 \times 0.5 \times 0.5}{0.1^2}
\approx 96.04
\]

\[
n = \frac{96.04}{1 + \frac{95.04}{1200}}
\approx 88.9
\]

Có thể chọn khoảng 89 URL ngẫu nhiên nếu giả định lấy mẫu và cách ước lượng phù hợp. Con số này không phải số URL bắt buộc cho mọi SEO audit. Nếu muốn sai số nhỏ hơn, population phân tầng hoặc dữ liệu biến thiên mạnh, cần tính lại cỡ mẫu và phương pháp.

### 14.1. Giới hạn của công thức

- Công thức trên phục vụ ước lượng tỷ lệ, không tự động bảo đảm tìm được mọi lỗi.
- Mức tin cậy và sai số phụ thuộc thiết kế lấy mẫu.
- Nếu chọn mẫu có chủ đích, không thể diễn giải như mẫu xác suất.
- Nếu có nhiều tầng, cần tính và phân bổ mẫu theo từng tầng.
- Nếu các URL có tương quan mạnh do dùng chung template, các quan sát không hoàn toàn độc lập.
- Với lỗi hiếm hoặc lỗi nghiêm trọng, nên bổ sung kiểm tra theo rủi ro hoặc kiểm tra toàn bộ nhóm quan trọng.

## 15. Cỡ mẫu để có cơ hội phát hiện lỗi hiếm

Nếu một lỗi xuất hiện ở tỷ lệ q trong population và lấy mẫu ngẫu nhiên độc lập n URL, xác suất bắt gặp ít nhất một URL lỗi là:

\[
P(\text{phát hiện ít nhất một lỗi}) = 1 - (1-q)^n
\]

Ví dụ:

| Tỷ lệ lỗi giả định | Mẫu n | Xác suất bắt gặp ít nhất một lỗi |
|---:|---:|---:|
| 10% | 10 | 65,1% |
| 5% | 20 | 64,2% |
| 5% | 59 | Khoảng 95,2% |
| 1% | 100 | Khoảng 63,4% |
| 1% | 299 | Khoảng 95,0% |

Điều này cho thấy mẫu nhỏ có thể bỏ sót lỗi hiếm. Nếu lỗi chỉ xuất hiện ở một trang duy nhất hoặc một locale nhỏ, lấy mẫu toàn site càng dễ bỏ qua. Với lỗi có hậu quả lớn như trang checkout bị chặn hoặc trang chính sách bị thay nội dung, hãy xác định và kiểm tra trực tiếp tập URL liên quan thay vì trông chờ mẫu ngẫu nhiên.

## 16. Mẫu tỷ lệ và mẫu rủi ro phải được báo cáo riêng

Một mẫu có thể chứa:

- Nhóm A: mẫu ngẫu nhiên đại diện để ước lượng tỷ lệ lỗi.
- Nhóm B: URL quan trọng được kiểm tra toàn bộ.
- Nhóm C: URL có dấu hiệu bất thường được chọn có chủ đích.

Không cộng cả ba nhóm thành một tỷ lệ lỗi chung nếu không điều chỉnh thiết kế. URL rủi ro cao được chọn vì có khả năng lỗi lớn hơn; tỷ lệ lỗi trong nhóm đó không đại diện cho toàn bộ website.

Báo cáo nên ghi riêng:

| Nhóm | Cách chọn | Cách diễn giải |
|---|---|---|
| Representative sample | Random/stratified random | Có thể ước lượng trong phạm vi thiết kế |
| Critical census | Kiểm tra 100% tập critical | Báo cáo chính xác cho tập đã kiểm tra |
| Risk-based sample | Chọn theo tín hiệu rủi ro | Dùng để điều tra, không suy rộng tỷ lệ chung |

## 17. Chọn URL ngẫu nhiên có thể tái lập

Để một người khác có thể lặp lại audit:

1. Xuất danh sách URL đã chuẩn hóa.
2. Gắn ID ổn định cho từng URL hoặc page entity.
3. Lưu tiêu chí lọc và snapshot population.
4. Dùng phương pháp random có thể ghi lại seed hoặc quy tắc chọn.
5. Lưu danh sách URL được chọn và ngày lấy mẫu.
6. Không thay URL khó kiểm tra bằng URL thuận tiện hơn mà không ghi lý do.

Nếu thay một URL do lỗi truy cập, ghi lý do và cách thay. Nếu bỏ một URL sau khi chọn, cần lưu nó trong danh sách excluded thay vì xóa dấu vết.

### 17.1. Tránh chọn mẫu theo cảm tính

Nếu người audit tự chọn những trang trông đẹp hoặc dễ truy cập, mẫu có thể thiên lệch. Một mẫu có thể kiểm tra được và tái lập quan trọng hơn một danh sách URL được chọn vì “trông có vẻ đại diện”.

## 18. Lấy mẫu hệ thống và nguy cơ chu kỳ

Systematic sampling chọn mỗi k URL trong một danh sách sau một điểm bắt đầu ngẫu nhiên. Ví dụ population 1.000 URL, muốn chọn 100 mẫu thì khoảng cách k = 10.

Phương pháp này đơn giản nhưng có rủi ro nếu danh sách được sắp theo một chu kỳ có liên hệ với lỗi. Ví dụ cứ mỗi 10 URL lại có một nhóm locale hoặc một template riêng; chọn mỗi URL thứ 10 có thể chỉ rơi vào cùng một loại.

Trước khi dùng systematic sampling:

- Xáo trộn danh sách hoặc kiểm tra thứ tự.
- Chọn điểm bắt đầu ngẫu nhiên.
- Kiểm tra pattern theo category, ngày tạo, locale và ID.
- Ưu tiên stratified random nếu population có cấu trúc rõ.

## 19. Lấy mẫu theo mức quan trọng

Một chiến lược thường hữu ích:

**Critical:** kiểm tra 100% nếu tập nhỏ hoặc có rủi ro cao.

**High:** kiểm tra toàn bộ nếu số lượng có thể quản lý; nếu quá lớn, lấy mẫu phân tầng với cỡ mẫu lớn hơn nhóm Medium/Low.

**Medium:** lấy mẫu ngẫu nhiên theo template và page type.

**Low:** lấy mẫu đại diện nhỏ hơn hoặc kiểm tra tự động toàn bộ các thuộc tính có thể đo.

Không áp dụng tỷ lệ cố định như Critical 100%, High 50%, Medium 20%, Low 5% cho mọi website. Tỷ lệ phù hợp phụ thuộc population, mức đồng nhất, mục tiêu và hậu quả nếu bỏ sót.

### 19.1. Trang quan trọng không chỉ là trang có traffic cao

Hãy bổ sung trang có vai trò:

- Tạo lead hoặc doanh thu lớn dù traffic thấp.
- Là trang đích của chiến dịch đang chạy.
- Có backlink hoặc trích dẫn quan trọng.
- Đại diện cho sản phẩm hoặc thị trường chiến lược.
- Cung cấp thông tin về quyền lợi, an toàn hoặc chính sách.
- Nằm trong hành trình thanh toán hoặc đăng ký.

## 20. Lấy mẫu theo template mới hoặc vừa thay đổi

Template mới cần được kiểm tra sớm vì lỗi có thể lặp trên toàn bộ trang được tạo bằng template đó.

Khi phát hành template:

- Chọn ít nhất một URL cho mỗi biến thể dữ liệu quan trọng.
- Kiểm tra các trạng thái dữ liệu: đầy đủ, thiếu, hết hàng, ngừng bán, nội dung dài/ngắn.
- Kiểm tra locale và thiết bị nếu template có khác biệt.
- Kiểm tra HTML render, metadata, canonical, robots và structured data.
- Kiểm tra liên kết nội bộ và phân trang.
- Kiểm tra dữ liệu động sau khi API trả về.
- Kiểm tra lỗi fallback khi dữ liệu không có.

Với template thay đổi lớn, có thể tăng số mẫu hoặc chạy test tự động trên toàn bộ URL thuộc template trước khi rollout rộng.

## 21. Các chiều cần kiểm tra theo từng page type

Không dùng cùng một checklist chi tiết cho mọi loại trang. Một số chiều kiểm tra mẫu:

| Page type | Kiểm tra nội dung | Kiểm tra kỹ thuật | Kiểm tra hành trình |
|---|---|---|---|
| Homepage | Thông điệp, danh mục, nội dung nổi bật | Canonical, title, robots, structured data phù hợp | Điều hướng đến khu vực chính |
| Category | Mô tả, phân loại, khả năng khám phá | Pagination, canonical, faceted URLs | Lọc, sắp xếp, chọn sản phẩm |
| Product | Mô tả, giá, tồn kho, ảnh, thông tin hữu ích | Product structured data, canonical, availability | Chọn biến thể, thêm giỏ, mua |
| Article | Search intent, độ sâu, tác giả, cập nhật | Article data, canonical, hreflang, internal links | Đọc, tìm bài liên quan, CTA |
| Location | Địa chỉ, giờ, dịch vụ, tính chính xác | LocalBusiness data nếu phù hợp, canonical | Gọi, chỉ đường, đặt lịch |
| Policy/support | Rõ ràng, cập nhật, nhất quán | Indexability theo mục đích, liên kết | Tìm câu trả lời và liên hệ hỗ trợ |
| Search/filter | Hữu ích, không tạo trang rỗng | Crawl traps, parameters, canonical, robots | Lọc và quay lại danh sách |

Trang chức năng như đăng nhập, checkout hoặc giỏ hàng có thể không phải trang SEO mục tiêu. Vẫn cần xác định có nằm trong phạm vi audit trải nghiệm và kỹ thuật hay không.

## 22. Lấy mẫu theo locale và thị trường

Website đa ngôn ngữ hoặc đa quốc gia cần xem mỗi locale có cùng template và logic hay không.

Nên tách mẫu khi:

- Locale dùng CMS hoặc template khác.
- Nội dung và cấu trúc URL khác nhau.
- Giá, currency, sản phẩm hoặc chính sách khác nhau.
- Hreflang và canonical được sinh theo logic riêng.
- Một thị trường vừa được triển khai hoặc vừa migration.
- Có khác biệt crawl/index giữa các khu vực.

Nếu nhiều locale dùng chung template nhưng khác dữ liệu, chọn mẫu có đại diện cho từng locale và các trạng thái dữ liệu. Không chọn toàn bộ mẫu từ thị trường lớn nhất rồi kết luận cho tất cả.

## 23. Lấy mẫu theo trạng thái indexability

Để audit crawl/index, cần xem cả các nhóm:

- URL đang index.
- URL crawl được nhưng chưa index.
- URL noindex theo chủ đích.
- URL bị robots.txt chặn.
- URL canonical sang trang khác.
- URL redirect.
- URL trả lỗi 4xx hoặc 5xx.
- URL phát hiện qua sitemap nhưng không có internal links.

Mục tiêu không phải làm mọi URL được index. Cần xác định trạng thái mong muốn của từng page type. Ví dụ, trang tìm kiếm nội bộ hoặc một số URL filter có thể được chủ động noindex; trang sản phẩm còn kinh doanh có thể cần index.

### 23.1. Không chỉ lấy mẫu URL đang index

Nếu chỉ lấy từ kết quả Search Console đã index, mẫu sẽ loại bỏ chính những URL có thể đang gặp vấn đề. Dùng crawler, CMS inventory, sitemap và danh sách business-critical để tạo population rộng hơn.

## 24. Lấy mẫu theo độ mới và mùa vụ

Các trang mới xuất bản, mới cập nhật hoặc có tính mùa vụ có thể cần một tầng riêng:

- Trang mới chưa có đủ dữ liệu Search Console.
- Trang chiến dịch có thời gian hoạt động ngắn.
- Trang sản phẩm mùa vụ hoặc chương trình khuyến mãi.
- Trang tin tức cần cập nhật nhanh.
- Trang vừa đổi URL hoặc chuyển template.

Đừng loại trang mới chỉ vì traffic thấp. Nếu audit quy trình xuất bản, các trang mới là nhóm quan trọng để kiểm tra canonical, sitemap, internal links, indexability và nội dung ban đầu.

## 25. Thiết kế ma trận lấy mẫu

Ma trận có thể ghi population, mức quan trọng, rủi ro, phương pháp và cỡ mẫu:

| Template | Page type | Importance | Population | Method | Sample |
|---|---|---|---:|---|---:|
| Product v3 | Product | Critical | 20 | Census | 20 |
| Product v3 | Product | High | 180 | Stratified random | 40 |
| Product v3 | Product | Medium | 1.200 | Stratified random | 60 |
| Category v2 | Category | High | 80 | Census | 80 |
| Article v1 | Article | Medium | 900 | Stratified random | 60 |
| Faceted v1 | Filter | High risk | 2.000 | Risk-based + automated crawl | 50 manual cases |

Các số trên chỉ minh họa cách tổ chức, không phải tỷ lệ chuẩn. Nếu mục tiêu là ước lượng tỷ lệ lỗi, hãy tính cỡ mẫu phù hợp; nếu mục tiêu là kiểm tra các trường hợp rủi ro, ghi rõ phương pháp risk-based.

## 26. Ví dụ thực hành: audit website thương mại điện tử

Một website có population đã chuẩn hóa gồm 5.000 page entities:

| Nhóm | Số URL/page entity | Đặc điểm |
|---|---:|---|
| Trang chủ | 1 | Điểm điều hướng chính |
| Category | 120 | Danh mục và phân trang |
| Product | 3.500 | Nhiều SKU và biến thể |
| Article | 800 | Hướng dẫn và nội dung hỗ trợ |
| Location | 40 | Trang chi nhánh |
| Policy/support | 39 | Chính sách và trợ giúp |
| Tổng | 5.000 | |

Đội audit cũng xác định:

- 20 sản phẩm tạo phần lớn doanh thu.
- 10 category có organic clicks cao.
- 5 trang location có vai trò chiến lược.
- Product template vừa được thay đổi.
- Faceted navigation tạo nhiều URL parameter cần kiểm tra riêng.

### 26.1. Thiết kế mẫu

1. Kiểm tra toàn bộ 20 sản phẩm chủ lực.
2. Kiểm tra toàn bộ 10 category có traffic cao.
3. Kiểm tra 5 trang location chiến lược.
4. Chọn mẫu ngẫu nhiên theo product template cho nhóm sản phẩm còn lại.
5. Chọn mẫu theo article template, có cả bài mới và bài cũ.
6. Kiểm tra riêng các URL filter và parameter theo rủi ro.
7. Crawl tự động toàn bộ URL để lấy status, canonical, title và robots khi công cụ hỗ trợ.

### 26.2. Phân tích kết quả

Giả sử 40 sản phẩm High được chọn ngẫu nhiên, trong đó 8 URL có thiếu thông tin tồn kho trong structured data. Tỷ lệ trong mẫu là 20%. Đây là tín hiệu cần điều tra template và nguồn dữ liệu. Nếu các URL cùng dùng Product v3 và lỗi được tạo bởi một component chung, phạm vi có thể lớn hơn 8 URL. Cần xác minh bằng crawl hoặc kiểm tra toàn bộ Product v3 trước khi kết luận 20% của toàn bộ sản phẩm bị lỗi.

Nếu 8 URL thuộc 8 hệ thống dữ liệu khác nhau, không thể mặc định lỗi lan ra toàn bộ template. Cần phân nhóm theo nguồn dữ liệu hoặc điều kiện phát sinh.

## 27. Ví dụ thực hành: website xuất bản nội dung

Một nhà xuất bản có:

- 2.000 bài viết thường.
- 100 bài chuyên sâu có nhiều backlink.
- 80 trang tác giả.
- 50 trang chuyên mục.
- 300 trang tag/archive.
- 20 trang landing page sự kiện.

Một thiết kế phù hợp có thể:

- Kiểm tra toàn bộ 100 bài chuyên sâu có vai trò chiến lược.
- Chọn mẫu ngẫu nhiên từ bài thường theo template và độ tuổi.
- Chọn mẫu riêng cho trang tác giả và chuyên mục.
- Kiểm tra trang tag/archive theo quy tắc indexability.
- Kiểm tra toàn bộ landing page sự kiện đang hoạt động.

Không nên gộp tag/archive với bài viết vì mục tiêu, cấu trúc và kỳ vọng index khác nhau.

## 28. Kiểm tra mẫu ở cấp template và cấp URL

Một lỗi có thể thuộc một trong ba phạm vi:

1. **Lỗi template/component:** ảnh hưởng mọi URL hoặc một tập URL dùng chung component.
2. **Lỗi theo dữ liệu/điều kiện:** chỉ xảy ra khi một trường dữ liệu thiếu, trạng thái sản phẩm đặc biệt hoặc locale nhất định.
3. **Lỗi riêng URL:** nội dung, canonical, redirect hoặc metadata của một trang bị cấu hình sai riêng lẻ.

Khi phát hiện lỗi:

- So sánh các URL khác dùng cùng template.
- Kiểm tra điều kiện dữ liệu và component.
- Kiểm tra lịch sử triển khai.
- Xác định phạm vi có thể tái hiện.
- Dùng crawl hoặc truy vấn dữ liệu để kiểm tra toàn bộ phạm vi nếu có thể.

Không suy rộng một lỗi riêng URL thành lỗi toàn template. Cũng không kết luận lỗi chỉ có ở URL mẫu nếu cùng component được dùng rộng hơn mà chưa kiểm tra.

## 29. Đánh giá mức độ lan rộng của lỗi

Có thể phân loại:

| Phạm vi | Bằng chứng | Hành động |
|---|---|---|
| Single URL | Chỉ tái hiện trên một URL và dữ liệu riêng | Sửa URL, kiểm tra tương tự |
| Conditional | Tái hiện khi một điều kiện dữ liệu/locale/trạng thái xảy ra | Xác định điều kiện và tìm toàn bộ URL thỏa điều kiện |
| Template-wide | Nhiều URL cùng template có lỗi giống nhau | Kiểm tra toàn bộ template và component |
| Site-wide | Nhiều template hoặc toàn site bị ảnh hưởng | Ưu tiên xử lý ở cấp nền tảng |
| Unknown | Chưa đủ dữ liệu xác định | Mở rộng mẫu hoặc chạy kiểm tra tự động |

Ghi bằng chứng cho mỗi kết luận: URL tái hiện, template ID, điều kiện dữ liệu, thời điểm và số lượng đã kiểm tra.

## 30. Mẫu audit cần kiểm tra những gì?

Một URL được chọn cần được đánh giá theo checklist phù hợp page type:

### 30.1. Kỹ thuật

- HTTP status và redirect.
- Crawlability và robots directives.
- Canonical.
- Indexability theo mục đích.
- Title và meta description.
- H1 và heading hierarchy.
- Structured data phù hợp.
- Hreflang nếu có.
- Sitemap inclusion.
- Internal links và orphan status.
- Mobile rendering và nội dung JavaScript.

### 30.2. Nội dung

- Trang có đáp ứng ý định tìm kiếm không?
- Nội dung có đủ thông tin cho page type không?
- Có trùng lặp hoặc nội dung mỏng không?
- Thông tin có chính xác và cập nhật không?
- Tác giả, nguồn và bằng chứng có rõ khi cần không?
- CTA có phù hợp với mục đích trang không?

### 30.3. Trải nghiệm

- Nội dung chính có dễ tìm và đọc không?
- Trang có lỗi layout hoặc thành phần bị che không?
- Liên kết và nút có hoạt động không?
- Form hoặc hành động chuyển đổi có thể hoàn tất không?
- Trang có hiển thị phù hợp trên thiết bị di động không?

### 30.4. Hiệu suất và kết quả

- Organic clicks và impressions.
- Landing page sessions.
- Conversion hoặc lead.
- Revenue hoặc vai trò hỗ trợ chuyển đổi.
- Backlinks và referral.
- Xu hướng theo thời gian.

Không cần kiểm tra mọi chiều thủ công nếu đã có dữ liệu crawl toàn site. Hãy phân biệt trường nào được kiểm tra tự động trên toàn bộ population và trường nào cần audit sâu trên mẫu.

## 31. Ghi nhận kết quả audit theo URL

Mỗi URL mẫu nên có:

| Trường | Mục đích |
|---|---|
| Audit ID | Đợt audit |
| Sample ID | Định danh mẫu |
| URL original | URL được chọn |
| URL normalized | URL chuẩn hóa |
| Page entity ID | Định danh trang nếu có |
| Template ID/version | Template và phiên bản |
| Page type | Loại trang |
| Locale/market | Ngôn ngữ và thị trường |
| Importance tier | Critical/High/Medium/Low |
| Risk tier | Mức rủi ro |
| Selection method | Census/random/stratified/risk-based |
| Selection reason | Lý do được chọn |
| Checks performed | Các kiểm tra đã thực hiện |
| Findings | Vấn đề và bằng chứng |
| Severity | Mức độ tác động |
| Scope | URL, điều kiện hay template |
| Owner | Người xử lý |
| Next action/due date | Việc tiếp theo và hạn |

Ghi nhận cả URL không có lỗi. Nếu chỉ lưu trang lỗi, đội ngũ không biết mẫu đã kiểm tra bao nhiêu trang và tỷ lệ phát hiện được tính trên mẫu nào.

## 32. Ưu tiên lỗi sau khi lấy mẫu

Không phải mọi phát hiện đều có mức ưu tiên giống nhau. Có thể đánh giá theo:

- Mức tác động đến người dùng.
- Mức tác động đến crawl/index và organic visibility.
- Giá trị kinh doanh của trang.
- Số URL có thể bị ảnh hưởng.
- Mức chắc chắn của bằng chứng.
- Khả năng khắc phục và phụ thuộc kỹ thuật.

Ví dụ:

| Phát hiện | Tác động | Ưu tiên gợi ý |
|---|---|---|
| Product template canonical sai hàng loạt | Có thể ảnh hưởng nhiều URL quan trọng | Critical/High |
| Một bài cũ thiếu meta description | Tác động hạn chế | Low/Medium |
| Checkout lỗi trên mobile | Ảnh hưởng trực tiếp chuyển đổi | Critical |
| Trang tag noindex đúng chủ đích | Không phải lỗi | Không tạo issue |
| Trang chủ trả 5xx | Ảnh hưởng rộng | Critical |

Đừng đánh dấu một cấu hình là lỗi chỉ vì nó khác kỳ vọng SEO chung. Xác minh mục đích của page type trước khi tạo issue.

## 33. Tránh suy rộng sai từ mẫu

Các lỗi suy luận phổ biến:

- 5 trang lỗi trong 10 URL risk-based không có nghĩa 50% toàn site bị lỗi.
- Không thấy lỗi trong 20 URL không chứng minh population không có lỗi.
- 10 URL cùng template nhưng cùng một product feed có thể không đại diện cho mọi nguồn dữ liệu.
- Một mẫu toàn site có thể bỏ sót template nhỏ hoặc locale mới.
- Mẫu lấy từ analytics có thể bỏ qua URL chưa có traffic.
- Mẫu lấy từ sitemap có thể bỏ qua URL bị quên đưa vào sitemap.

Khi báo cáo, nêu rõ:

1. Population và ngày snapshot.
2. Các tầng và quy tắc phân nhóm.
3. Cỡ mẫu từng tầng.
4. Phương pháp chọn mẫu.
5. Số URL đã audit thực tế.
6. URL bị loại hoặc thay thế và lý do.
7. Giới hạn suy rộng.

## 34. Đánh giá độ bao phủ của mẫu

Coverage không chỉ là số URL được kiểm tra chia cho tổng URL. Cần xem có đủ đại diện các nhóm quan trọng không.

Ví dụ:

- Coverage theo template.
- Coverage theo page type.
- Coverage theo importance tier.
- Coverage theo locale/market.
- Coverage theo độ tuổi nội dung.
- Coverage theo trạng thái indexability.

Một audit kiểm tra 500 URL nhưng 450 URL là sản phẩm, không có trang địa điểm hoặc bài viết, có thể thiếu độ bao phủ dù sample size lớn.

### 34.1. Coverage matrix

| Nhóm | Population | Sample selected | Audited | Coverage of population | Findings |
|---|---:|---:|---:|---:|---:|
| Product | 3.500 | 100 | 96 | 2,7% | 12 |
| Category | 120 | 40 | 40 | 33,3% | 3 |
| Article | 800 | 60 | 58 | 7,3% | 5 |
| Location | 40 | 20 | 20 | 50% | 1 |

Bảng này chỉ minh họa coverage. Tỷ lệ coverage cao không tự động chứng minh mẫu đại diện; cần xem phương pháp chọn mẫu và mục tiêu audit.

## 35. Theo dõi mẫu qua các đợt audit

Để so sánh theo thời gian:

- Giữ lại một panel URL cố định cho nhóm trang quan trọng.
- Bổ sung mẫu ngẫu nhiên mới ở mỗi đợt để phản ánh population hiện tại.
- Lưu phiên bản template và ngày triển khai.
- Ghi các URL đã xóa, redirect hoặc thay đổi loại trang.
- Dùng cùng định nghĩa issue và severity khi so sánh.

Panel cố định giúp quan sát thay đổi trên cùng URL. Mẫu mới giúp tránh việc chỉ theo dõi một tập trang cũ và bỏ qua URL mới xuất hiện. Hai nhóm cần được báo cáo riêng.

## 36. Mẫu kế hoạch lấy mẫu

| Trường | Nội dung |
|---|---|
| Audit objective | Câu hỏi cần trả lời |
| Scope | Domain, locale, market, page type |
| Population source | Crawl, CMS, sitemap, GSC, analytics |
| Snapshot date | Ngày đóng băng inventory |
| Unit of analysis | URL, page entity hoặc template instance |
| Stratification | Template, page type, importance, risk |
| Census groups | Nhóm được kiểm tra toàn bộ |
| Sampling method | Random, stratified, systematic, risk-based |
| Sample size | Tổng và theo từng tầng |
| Randomization record | Seed hoặc quy tắc chọn |
| Exclusion rules | Điều kiện loại URL |
| Audit checks | Các kiểm tra tự động và thủ công |
| Reporting method | Cách tính và giới hạn suy rộng |
| Owners | Người chọn mẫu, audit và xử lý |

## 37. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Chỉ audit trang chủ | Bỏ sót lỗi template và page type | Lập inventory và phân tầng |
| Gộp mọi URL thành một population | Mẫu có thể nghiêng về nhóm lớn | Chia tầng theo template/page type |
| Chỉ lấy URL có traffic | Bỏ qua trang mới hoặc URL không được index | Kết hợp crawl, CMS, sitemap và business list |
| Chọn URL dễ kiểm tra | Mẫu thiên lệch | Dùng quy tắc random có thể tái lập |
| Dùng tỷ lệ cố định cho mọi nhóm | Mẫu có thể quá nhỏ hoặc lãng phí | Tính theo mục tiêu và rủi ro |
| Bỏ qua nhóm nhỏ | Mất lỗi ở locale hoặc template ít URL | Tăng mẫu hoặc census nhóm quan trọng |
| Chỉ dùng random toàn site | Có thể bỏ sót trang Critical | Kết hợp census và risk-based |
| Dùng công thức cỡ mẫu như quy tắc SEO | Hiểu sai mục tiêu thống kê | Nêu rõ population, confidence, margin và thiết kế |
| Không lưu URL đã chọn | Không thể tái lập | Lưu snapshot, seed và sample list |
| Suy rộng lỗi một URL cho toàn template | Ưu tiên sai và tốn công sửa | Xác minh component và điều kiện dữ liệu |
| Coi không phát hiện lỗi là không có lỗi | Bỏ qua lỗi hiếm | Xem xác suất phát hiện và giới hạn mẫu |
| Chỉ ghi URL có lỗi | Không biết mẫu số và coverage | Ghi mọi URL đã audit |
| Dùng một checklist cho mọi page type | Bỏ qua yêu cầu đặc thù | Tạo checklist theo loại trang |
| Không tách locale/market | Bỏ sót khác biệt triển khai | Tách tầng khi cấu trúc hoặc nội dung khác |

## 38. Checklist trước khi chốt mẫu audit

- [ ] Đã xác định mục tiêu audit và câu hỏi cần trả lời.
- [ ] Đã định nghĩa population, phạm vi và ngày snapshot.
- [ ] Đã chọn đơn vị lấy mẫu: URL, page entity hay template instance.
- [ ] Đã chuẩn hóa URL và xử lý duplicate/redirect theo quy tắc.
- [ ] Đã lập bản đồ template và page type.
- [ ] Đã gắn locale/market khi có khác biệt.
- [ ] Đã xác định importance tier và risk tier.
- [ ] Đã chọn nhóm cần census.
- [ ] Đã chọn phương pháp lấy mẫu cho từng tầng.
- [ ] Đã tính cỡ mẫu nếu cần ước lượng tỷ lệ.
- [ ] Đã xem xét khả năng bỏ sót lỗi hiếm.
- [ ] Đã chọn mẫu ngẫu nhiên có thể tái lập.
- [ ] Đã ghi URL được chọn, loại trừ và thay thế.
- [ ] Đã bảo đảm mẫu bao phủ các nhóm quan trọng.
- [ ] Đã có checklist phù hợp từng page type.
- [ ] Đã phân biệt kiểm tra tự động toàn site và audit thủ công trên mẫu.
- [ ] Đã quy định cách suy rộng kết quả và giới hạn.
- [ ] Đã có owner, severity và next action cho từng phát hiện.

## 39. Kết luận

Lấy mẫu audit SEO cần bắt đầu từ một population được định nghĩa rõ và bản đồ phân nhóm đáng tin cậy. Template cho biết cấu trúc kỹ thuật dùng chung, page type cho biết mục đích của trang, còn mức quan trọng cho biết hậu quả nếu trang có lỗi. Hãy kiểm tra toàn bộ nhóm Critical hoặc tập URL nhỏ có rủi ro cao, sau đó dùng lấy mẫu phân tầng và ngẫu nhiên cho các nhóm còn lại. Công thức thống kê có thể hỗ trợ ước lượng tỷ lệ lỗi, nhưng không thay thế việc kiểm tra theo rủi ro và không bảo đảm phát hiện lỗi hiếm. Ghi lại snapshot, quy tắc chọn, cỡ mẫu, URL đã audit và giới hạn suy rộng. Khi phát hiện lỗi, xác minh nó thuộc một URL, một điều kiện dữ liệu, một template hay toàn site trước khi ước lượng phạm vi và ưu tiên sửa. Một mẫu tốt không chỉ tiết kiệm thời gian; nó giúp kết luận audit có căn cứ, có thể tái lập và dẫn đến hành động phù hợp với giá trị thực của từng nhóm trang.

## 40. Tài liệu tham khảo

- Google Search Central — SEO Starter Guide: https://developers.google.com/search/docs/fundamentals/seo-starter-guide
- Google Search Central — Build and submit a sitemap: https://developers.google.com/search/docs/crawling-indexing/sitemaps/build-sitemap
- Google Search Console Help — Page indexing report: https://support.google.com/webmasters/answer/7440203
- Google Search Console Help — URL Inspection tool: https://support.google.com/webmasters/answer/9012289
- NIST/SEMATECH — e-Handbook of Statistical Methods, Measurement Process Characterization and Sampling: https://www.itl.nist.gov/div898/handbook/
