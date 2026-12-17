# Khoanh vùng trang, truy vấn, thị trường, thiết bị và loại kết quả

Khi lưu lượng tìm kiếm giảm, số liệu tổng của toàn website chỉ cho biết có biến động, chưa cho biết biến động bắt đầu từ đâu. Mức giảm có thể tập trung ở một vài trang đích, một nhóm truy vấn, một quốc gia, một loại thiết bị hoặc một dạng kết quả tìm kiếm. Nếu chỉ nhìn tổng clicks hay sessions, đội SEO có thể bỏ sót nhóm đang mất hiệu suất hoặc nhầm một thay đổi về cơ cấu traffic với sự suy giảm trên toàn bộ website.

Khoanh vùng là bước phân đoạn dữ liệu có hệ thống để xác định **phần nào giảm, giảm từ khi nào, giảm theo chỉ số nào và nhóm nào đóng góp nhiều nhất vào biến động**. Trong SEO Fundamentals, nên bắt đầu bằng Google Search Console (GSC) để phân tích impressions, clicks, CTR, average position, queries, pages, countries, devices, search types và Search Appearance. Sau đó kết hợp GA4 để xem phiên truy cập và chuyển đổi theo landing page. Hai nguồn đo các phần khác nhau của hành trình tìm kiếm, vì vậy cần giữ đúng định nghĩa khi đối chiếu.

## 1. Vì sao cần phân đoạn trước khi tìm nguyên nhân?

Một website có thể giảm 20% clicks tổng nhưng nguyên nhân không nhất thiết nằm ở toàn website. Ví dụ:

- Một nhóm trang sản phẩm mất impressions sau khi bị canonical sang danh mục.
- Truy vấn thương hiệu ổn định nhưng nhóm truy vấn không thương hiệu giảm mạnh.
- Traffic từ desktop giữ nguyên trong khi mobile giảm do trải nghiệm hoặc thay đổi SERP.
- Một thị trường giảm do mùa vụ hoặc ngừng cung cấp dịch vụ, trong khi thị trường khác tăng.
- Web Search ổn định nhưng Image Search giảm do hình ảnh không còn xuất hiện.
- Một số truy vấn chuyển sang kết quả có tính năng mới khiến CTR thay đổi dù vị trí trung bình không giảm tương ứng.

Phân đoạn giúp trả lời ba câu hỏi:

1. **Where:** biến động nằm ở trang, truy vấn, thị trường, thiết bị hay loại kết quả nào?
2. **When:** nhóm đó bắt đầu giảm vào thời điểm nào, có trùng với thay đổi website hoặc sự kiện bên ngoài không?
3. **What changed:** impressions, clicks, CTR, position, sessions hay conversions thay đổi ra sao?

Không nên tìm nguyên nhân kỹ thuật hoặc biên tập trước khi biết nhóm dữ liệu nào thực sự bị ảnh hưởng. Một lỗi toàn site cần cách điều tra khác với việc một nhóm truy vấn mất nhu cầu tìm kiếm.

## 2. Xác nhận mức giảm và chọn baseline so sánh

Trước khi chia nhỏ dữ liệu, xác nhận biến động là thật và chọn khoảng thời gian phù hợp.

### Chọn khoảng thời gian

Có thể dùng các cách so sánh sau:

| Cách so sánh | Khi phù hợp | Điểm cần chú ý |
|---|---|---|
| Kỳ gần nhất với kỳ liền trước có cùng độ dài | Phát hiện biến động mới | Cố gắng so sánh cùng số ngày và cùng thứ trong tuần |
| Cùng kỳ năm trước | Website chịu mùa vụ rõ | Kiểm tra thay đổi về cấu trúc website, thị trường và tracking trong năm |
| Trước và sau mốc triển khai | Đánh giá nhóm URL liên quan một thay đổi | Không mặc định thay đổi là nguyên nhân; xem độ trễ crawl/index và các sự kiện đồng thời |
| Trung bình nhiều tuần | Giảm nhiễu từ ngày bất thường | Có thể che khuất một sự cố mới nếu cửa sổ quá dài |

Ví dụ, so sánh 28 ngày gần nhất với 28 ngày trước đó giúp xem xu hướng ngắn hạn, nhưng nếu hai giai đoạn rơi vào mùa khuyến mại khác nhau thì cần chú thích. Với doanh nghiệp có mùa vụ theo tháng hoặc sự kiện, so sánh cùng kỳ năm trước thường hữu ích hơn, nhưng cũng phải kiểm tra xem website có thay đổi quy mô hoặc phạm vi kinh doanh hay không.

### Chọn đúng loại dữ liệu và property

Trong GSC Performance, xác nhận:

- Đúng property: Domain property hoặc URL-prefix property có phạm vi phù hợp.
- Đúng Search type: Web, Image, Video, News hoặc loại báo cáo tương ứng.
- Đúng khoảng ngày và chế độ so sánh.
- Không vô tình giữ bộ lọc query, page, country, device hoặc Search Appearance từ lần phân tích trước.
- Đang xem dữ liệu theo ngày hay tổng hợp theo khoảng thời gian.

Trong GA4, xác nhận đúng property, múi giờ, channel group và landing page dimension. Nếu tag, consent, cross-domain hoặc định nghĩa key event thay đổi trong kỳ, ghi nhận trước khi so sánh sessions và conversions.

### Kiểm tra mức giảm bằng chỉ số phù hợp

| Chỉ số | Điều nó phản ánh | Câu hỏi chẩn đoán |
|---|---|---|
| Impressions | Số lần website xuất hiện trong kết quả tìm kiếm theo cách GSC ghi nhận | Website có ít cơ hội xuất hiện hơn không? |
| Clicks | Lượt nhấp từ kết quả tìm kiếm | Người tìm kiếm có nhấp vào website ít hơn không? |
| CTR | Clicks chia cho impressions | Tỷ lệ nhấp thay đổi dù cơ hội hiển thị còn hay không? |
| Average position | Vị trí trung bình theo cách GSC tính cho kết quả của website | Vị trí hiển thị có thay đổi không, và thay đổi ở nhóm truy vấn nào? |
| GA4 Organic Search sessions | Phiên được GA4 gán cho kênh tìm kiếm tự nhiên | Sau khi người dùng nhấp và vào website, phiên có được ghi nhận không? |
| Key events/conversions | Hành động quan trọng được ghi nhận | Traffic giảm có kéo theo kết quả kinh doanh giảm không? |

Nếu clicks giảm nhưng impressions ổn định, cần tập trung vào CTR, vị trí, truy vấn và bố cục SERP. Nếu impressions giảm rõ, xem độ phủ truy vấn, thứ hạng, nhu cầu tìm kiếm, trạng thái index và phạm vi thị trường. Nếu GSC clicks ổn định nhưng GA4 sessions giảm, kiểm tra tracking, consent, redirect, tốc độ tải và session attribution trước khi kết luận SEO giảm.

## 3. Phân đoạn theo trang (Pages)

Phân đoạn theo trang giúp xác định URL hoặc nhóm landing page nào đóng góp nhiều nhất vào mức giảm. Đây thường là điểm bắt đầu tốt vì mỗi trang có vai trò, template và mục tiêu kinh doanh cụ thể.

### Xem tab Pages trong GSC

Trong báo cáo Performance, mở tab **Pages** để xem clicks, impressions, CTR và average position theo URL. Dùng chế độ Compare để so sánh hai khoảng thời gian.

Quy trình:

1. Chọn Search type và khoảng thời gian.
2. Bật Compare với kỳ liền trước hoặc cùng kỳ năm trước.
3. Mở tab Pages.
4. Sắp xếp theo chênh lệch clicks hoặc impressions để tìm URL giảm nhiều.
5. Lọc theo thư mục hoặc mẫu URL nếu cần.
6. Mở một URL cụ thể để xem các truy vấn dẫn đến trang đó.
7. Ghi lại URL, template, thị trường, mức giảm tuyệt đối và mức giảm tương đối.

### Ưu tiên theo đóng góp vào mức giảm

Không nên chỉ xếp hạng URL theo phần trăm giảm. Một trang giảm 80% từ 10 clicks xuống 2 clicks chỉ mất 8 clicks; một trang giảm 15% từ 10.000 xuống 8.500 clicks mất 1.500 clicks.

Nên xem đồng thời:

- **Absolute change:** chênh lệch clicks hoặc impressions giữa hai kỳ.
- **Percentage change:** tỷ lệ thay đổi so với baseline.
- **Baseline volume:** quy mô trước khi giảm.
- **Business value:** giá trị của trang đối với doanh thu, lead hoặc nhiệm vụ người dùng.
- **Scope:** một URL hay cả template/thư mục.

Công thức:

\[
\text{Change} = \text{Current} - \text{Baseline}
\]

\[
\text{Percentage change} =
\frac{\text{Current} - \text{Baseline}}{\text{Baseline}} \times 100\%
\]

Nếu baseline bằng 0, không tính phần trăm theo công thức này; ghi rõ đây là URL mới, không có dữ liệu kỳ trước hoặc dữ liệu không đủ.

### Nhóm URL theo template và thư mục

Một URL giảm riêng lẻ có thể do nội dung hoặc truy vấn cụ thể. Nhiều URL cùng template giảm cùng thời điểm thường gợi ý một nguyên nhân có tính hệ thống hơn, ví dụ:

- Template tạo title, canonical hoặc robots sai.
- Thay đổi internal links làm nhóm trang khó được khám phá.
- Dữ liệu sản phẩm, tồn kho hoặc giá bị thiếu.
- Nội dung dùng chung bị rút gọn hoặc thay đổi trên toàn template.
- Một thư mục bị redirect hoặc noindex ngoài dự kiến.

Có thể nhóm URL theo quy tắc như `/san-pham/`, `/danh-muc/`, `/blog/` hoặc theo loại template trong CMS. Không giả định mọi URL trong một thư mục có cùng mục tiêu; kiểm tra mẫu và loại trừ trang thử nghiệm, URL tham số hoặc trang không cần index.

### Lưu ý khi phân tích URL

GSC thường gán dữ liệu cho URL chuẩn được Google chọn, nên URL người dùng nhập vào bộ lọc có thể không phải URL được ghi nhận trong bảng. URL Inspection giúp kiểm tra canonical Google chọn. Một số URL hoặc dữ liệu có thể không xuất hiện đầy đủ do giới hạn báo cáo và ẩn danh hóa.

Nếu URL đổi sau migration, tạo mapping URL cũ và mới để tránh đếm một trang như hai đối tượng độc lập. Kiểm tra redirect, canonical và ngày Google xử lý lại URL.

## 4. Phân đoạn theo truy vấn (Queries)

Phân đoạn theo truy vấn giúp xác định nhu cầu tìm kiếm hoặc nhóm từ khóa nào đang mất clicks, impressions hay vị trí.

### Xem tab Queries trong GSC

Trong Performance, mở tab **Queries** và so sánh hai kỳ. Tập trung vào:

- Truy vấn có mức giảm clicks tuyệt đối lớn.
- Truy vấn có impressions giảm nhưng vị trí tương đối ổn định.
- Truy vấn có impressions ổn định nhưng CTR giảm.
- Truy vấn có vị trí giảm rõ.
- Truy vấn mới xuất hiện hoặc biến mất khỏi báo cáo.

Một truy vấn đơn lẻ có thể có ít dữ liệu. Nên nhóm truy vấn theo ý định và chủ đề để tránh kết luận từ những từ khóa có volume thấp.

### Phân nhóm theo ý định tìm kiếm

Ví dụ nhóm ý định:

| Nhóm ý định | Mẫu truy vấn | Trang đích thường phù hợp |
|---|---|---|
| Informational | “cách”, “là gì”, “hướng dẫn”, “nguyên nhân” | Bài hướng dẫn, tài liệu giải thích, FAQ phù hợp |
| Commercial investigation | “tốt nhất”, “so sánh”, “đánh giá”, “nên chọn” | Trang so sánh, danh mục chọn lọc, bài đánh giá có căn cứ |
| Transactional | “mua”, “giá”, “đặt”, “dịch vụ”, “báo giá” | Trang sản phẩm, dịch vụ hoặc trang giao dịch |
| Navigational/brand | Tên thương hiệu, tên sản phẩm hoặc website | Trang thương hiệu, trang sản phẩm hoặc trang đích được tìm |
| Local | Dịch vụ + địa danh, “gần đây”, tên khu vực | Trang địa phương hoặc thông tin địa điểm phù hợp |

Đây là nhóm phân tích thực hành, không phải nhãn intent chính thức trong GSC. Một truy vấn có thể mang nhiều ý định tùy ngữ cảnh. Hãy kiểm tra SERP và trang đích trước khi phân loại.

### Phân biệt truy vấn thương hiệu và không thương hiệu

Tách nhóm brand và non-brand để xem biến động có đến từ nhu cầu thương hiệu hay khả năng thu hút người dùng mới.

- Nếu brand queries giảm nhưng non-brand ổn định, kiểm tra nhu cầu thương hiệu, chiến dịch marketing, truyền thông, mùa vụ và cách người dùng tìm tên doanh nghiệp.
- Nếu non-brand giảm nhưng brand ổn định, kiểm tra khả năng cạnh tranh cho chủ đề, nội dung, thứ hạng, SERP và độ phủ truy vấn không thương hiệu.
- Nếu cả hai giảm cùng lúc, mở rộng kiểm tra phạm vi kỹ thuật, thị trường, thiết bị và loại kết quả.

Tạo danh sách brand terms gồm tên thương hiệu, tên miền, tên sản phẩm độc quyền và biến thể chính tả. Tránh dùng bộ lọc chỉ tìm đúng một từ nếu người dùng có nhiều cách viết hoặc tên sản phẩm trùng với từ phổ thông.

### Giới hạn dữ liệu truy vấn

GSC không hiển thị mọi truy vấn. Một số truy vấn ít phổ biến hoặc nhạy cảm có thể bị ẩn vì quyền riêng tư; tổng số clicks trong biểu đồ có thể cao hơn tổng các dòng truy vấn hiển thị. Vì vậy:

- Không cộng các dòng query rồi coi đó là tổng traffic đầy đủ.
- Không kết luận một truy vấn không còn được tìm kiếm chỉ vì nó không xuất hiện trong bảng.
- Dùng nhóm truy vấn và dữ liệu tổng hợp để xem xu hướng.
- Ghi rõ bộ lọc và giới hạn khi xuất dữ liệu.

## 5. Kết hợp Pages và Queries để tìm đúng điểm giao

Chỉ xem Pages cho biết trang nào giảm; chỉ xem Queries cho biết truy vấn nào giảm. Kết hợp hai chiều giúp hiểu truy vấn nào trên trang nào đang gây ra biến động.

Quy trình:

1. Trong tab Pages, chọn URL có mức giảm đáng kể.
2. Nhấp URL để lọc dữ liệu cho trang đó.
3. Mở tab Queries để xem các truy vấn gắn với URL.
4. Bật Compare để tìm truy vấn giảm nhiều nhất.
5. Ghi nhận clicks, impressions, CTR và position của từng truy vấn.
6. Lặp lại với các URL quan trọng khác.

Có thể đi theo chiều ngược lại: chọn truy vấn trong tab Queries rồi mở Pages để xem URL nào nhận hoặc mất hiển thị cho truy vấn đó. Điều này đặc biệt hữu ích khi nhiều trang cùng cạnh tranh cho một nhóm truy vấn.

### Phát hiện cannibalization hoặc thay đổi URL xếp hạng

Nếu một truy vấn giữ impressions nhưng URL hiển thị thay đổi liên tục, có thể có vấn đề về phân định chủ đề, canonical, internal links hoặc nhiều trang cùng đáp ứng một intent. Tuy nhiên, việc nhiều URL xuất hiện cho cùng truy vấn không tự động là cannibalization. Cần xem:

- Các URL có phục vụ cùng ý định tìm kiếm hay các intent khác nhau?
- URL nào có hiệu suất tốt hơn trước và sau?
- Google có chọn canonical khác dự kiến không?
- Có thay đổi title, nội dung, internal links hoặc cấu trúc URL gần thời điểm đó không?
- SERP có thay đổi loại trang hoặc dạng kết quả không?

Nếu một URL mất impressions nhưng URL khác cùng website tăng tương ứng, tổng hiệu suất chủ đề có thể ổn định. Không nên kết luận traffic toàn chủ đề mất đi chỉ từ một URL.

## 6. Phân đoạn theo thị trường và quốc gia

GSC cung cấp dimension Country để phân tích nơi người dùng thực hiện tìm kiếm. Đây là tín hiệu địa lý hữu ích nhưng không đồng nhất hoàn toàn với thị trường kinh doanh, ngôn ngữ hay vị trí giao hàng.

### Xem tab Countries

Trong Performance, mở tab **Countries** và so sánh hai kỳ. Tìm:

- Quốc gia đóng góp nhiều nhất vào mức giảm clicks tuyệt đối.
- Quốc gia có impressions giảm mạnh.
- Quốc gia có CTR hoặc average position thay đổi bất thường.
- Quốc gia mới tăng hoặc giảm do mở rộng/thu hẹp hoạt động.

Ví dụ, website có traffic tại Việt Nam, Singapore và Australia. Nếu tổng clicks giảm 15%, nhưng phần lớn mức giảm đến từ Australia trong khi Việt Nam ổn định, không nên triển khai một thay đổi nội dung toàn site trước khi hiểu sự khác biệt của thị trường đó.

### Phân biệt quốc gia với thị trường mục tiêu

Country trong GSC cho biết quốc gia liên quan đến tìm kiếm theo hệ thống của Google. Một thị trường kinh doanh còn có thể được xác định bằng:

- Ngôn ngữ và locale của trang.
- Currency, giá, thuế và phương thức thanh toán.
- Khu vực giao hàng hoặc phạm vi cung cấp dịch vụ.
- Hệ thống cửa hàng, chi nhánh hoặc đội ngũ hỗ trợ.
- Quy định pháp lý và thông tin bắt buộc theo địa phương.
- Domain, subdomain hoặc thư mục phục vụ thị trường.

Người ở một quốc gia có thể tìm nội dung của thị trường khác. Vì vậy, khi điều tra quốc gia giảm, kết hợp Country với URL/locale và dữ liệu GA4, đồng thời kiểm tra nội dung địa phương, hreflang và cấu trúc host.

### Khi một thị trường giảm

Kiểm tra theo thứ tự:

1. Quốc gia nào đóng góp nhiều nhất vào mức giảm tuyệt đối?
2. Nhóm truy vấn và URL nào trong quốc gia đó bị ảnh hưởng?
3. Có thay đổi về ngôn ngữ, hreflang, canonical hoặc redirect theo IP không?
4. Trang có còn đáp ứng giá, tồn kho, dịch vụ và thông tin địa phương không?
5. SERP và đối thủ trong thị trường có thay đổi không?
6. Nhu cầu tìm kiếm có biến động theo mùa hoặc sự kiện địa phương không?

Không tự động chuyển hướng người dùng theo IP chỉ vì một quốc gia giảm. Chuyển hướng địa lý không phù hợp có thể làm người dùng và crawler khó truy cập phiên bản mong muốn.

## 7. Phân đoạn theo thiết bị

Dimension Devices trong GSC thường phân chia Mobile, Desktop và Tablet. Đây là điểm bắt đầu để xác định mức giảm có tập trung ở một loại thiết bị hay không.

### So sánh theo thiết bị

Trong Performance, mở tab **Devices** và so sánh hai kỳ. Xem riêng clicks, impressions, CTR và position.

Các mẫu thường gặp:

- Mobile giảm, desktop ổn định: kiểm tra trải nghiệm mobile, Core Web Vitals, layout, menu, quảng cáo, interstitial, form và nội dung render.
- Desktop giảm, mobile ổn định: kiểm tra layout desktop, nội dung trên viewport, điều hướng, thay đổi SERP hoặc mức cạnh tranh trên desktop.
- Cả hai giảm tương tự: có thể là vấn đề nội dung, nhu cầu, kỹ thuật chung hoặc cập nhật SERP.
- Impressions ổn định nhưng CTR chỉ giảm trên mobile: xem bố cục kết quả mobile, snippet, tính năng SERP và vị trí theo thiết bị.

### Kết hợp thiết bị với trang và truy vấn

Sau khi chọn Mobile hoặc Desktop, mở Pages hoặc Queries để tìm nhóm bị ảnh hưởng. Ví dụ, mobile giảm chỉ trên trang danh mục nhưng bài viết vẫn ổn định có thể gợi ý vấn đề template hoặc trải nghiệm điều hướng danh mục.

Trong GA4, thêm Device category vào báo cáo Landing page hoặc Traffic acquisition để xem sessions và key events theo thiết bị. GSC và GA4 có cách thu thập và phân loại khác nhau, nên dùng để đối chiếu xu hướng thay vì yêu cầu số liệu bằng nhau.

### Những kiểm tra thực tế trên thiết bị

- Nội dung chính có hiển thị đầy đủ và dễ đọc không?
- Menu, bộ lọc, tìm kiếm nội bộ và CTA có hoạt động không?
- Có lớp phủ, popup hoặc quảng cáo che nội dung không?
- Ảnh và font có tải đúng không?
- Form, checkout hoặc nút gọi điện có thao tác được không?
- Core Web Vitals field data có thay đổi trên nhóm thiết bị đó không?
- HTML và nội dung được render có khác đáng kể giữa thiết bị không?

Không kết luận rằng mobile giảm là do Core Web Vitals chỉ vì hai sự kiện xảy ra cùng thời điểm. Cần kiểm tra trang, dữ liệu field và các yếu tố SERP, intent, nội dung.

## 8. Phân đoạn theo loại tìm kiếm và loại kết quả

Trong GSC, Search type và Search Appearance là hai chiều khác nhau.

### Search type

Search type xác định loại tìm kiếm được báo cáo, thường gồm Web, Image, Video và News tùy property/báo cáo. Mỗi loại có thể có tập truy vấn, cách hiển thị và hành vi người dùng khác nhau.

Ví dụ:

- Web Search giảm: kiểm tra trang web, truy vấn, thứ hạng, SERP và index.
- Image Search giảm: kiểm tra khả năng crawl ảnh, URL ảnh, nội dung trang chứa ảnh, alt text, kích thước và thay đổi giao diện tìm kiếm ảnh.
- Video Search giảm: kiểm tra video có thể truy cập, thumbnail, metadata, trang xem video và điều kiện hiển thị video.
- News giảm: kiểm tra tính phù hợp của nội dung tin tức, thời điểm xuất bản, cấu trúc trang và điều kiện của trải nghiệm tin tức.

Không cộng clicks giữa các Search type một cách tùy tiện nếu cách báo cáo hoặc mục tiêu phân tích khác nhau. Chọn đúng loại tìm kiếm trước khi so sánh.

### Search Appearance

Search Appearance mô tả một số cách kết quả được hiển thị hoặc tính năng tìm kiếm đặc biệt mà GSC có thể báo cáo, chẳng hạn một số dạng rich result. Tập giá trị phụ thuộc loại dữ liệu, tính năng và báo cáo hiện có.

Nếu tổng clicks giảm, nhưng Search Appearance impressions/clicks của một loại rich result giảm mạnh, hãy kiểm tra:

- Structured data có còn hợp lệ và phù hợp chính sách không?
- Trang có còn được crawl và lập chỉ mục không?
- Nội dung hoặc thuộc tính cần thiết có bị thiếu không?
- Google có thay đổi cách hiển thị hoặc ngừng hỗ trợ một trải nghiệm cụ thể không?
- Tập truy vấn tạo ra Search Appearance đó có thay đổi không?

Không phải mọi kết quả có schema đều được hiển thị dưới dạng rich result, và không phải mọi loại rich result đều có dimension Search Appearance riêng. Nếu không thấy bộ lọc, không suy ra rằng website không có structured data.

### Phân biệt mất Web traffic với mất Image/Video traffic

Một website xuất bản nhiều hình ảnh hoặc video có thể nhận traffic từ nhiều Search type. Nếu chỉ theo dõi Web, nhóm có thể bỏ sót một biến động ở Image hoặc Video. Tuy nhiên, không phải mọi website đều cần theo dõi tất cả loại; chọn theo mục tiêu và cách nội dung được người dùng khám phá.

## 9. Tạo ma trận phân đoạn để tìm nhóm giảm chính

Khi cần phân tích nhiều chiều, lập ma trận để ghi lại mức giảm và hướng điều tra.

| Chiều phân đoạn | Cách nhóm | Dấu hiệu đáng chú ý | Bước tiếp theo |
|---|---|---|---|
| Trang | URL, thư mục, template, loại nội dung | Một template hoặc nhóm URL giảm cùng thời điểm | Kiểm tra crawl/index, canonical, nội dung và deploy |
| Truy vấn | Brand/non-brand, intent, chủ đề, nhóm từ khóa | Một nhóm intent hoặc chủ đề giảm mạnh | Kiểm tra SERP, nhu cầu, nội dung và đối thủ |
| Thị trường | Country, locale, host, ngôn ngữ | Một quốc gia giảm trong khi thị trường khác ổn định | Kiểm tra hreflang, nội dung địa phương, giá/dịch vụ và mùa vụ |
| Thiết bị | Mobile, desktop, tablet | Chênh lệch hiệu suất theo thiết bị | Kiểm tra UX, render, Core Web Vitals và SERP theo thiết bị |
| Search type | Web, Image, Video, News | Một loại tìm kiếm giảm riêng | Kiểm tra loại nội dung và điều kiện hiển thị tương ứng |
| Search Appearance | Rich result hoặc dạng hiển thị được báo cáo | Một tính năng hiển thị biến động | Kiểm tra eligibility, markup và thay đổi SERP |

### Bảng đóng góp vào mức giảm

Có thể dùng bảng sau để tránh ưu tiên theo cảm tính:

| Segment | Baseline clicks | Current clicks | Chênh lệch | % thay đổi | Tỷ trọng mức giảm |
|---|---:|---:|---:|---:|---:|
| Danh mục sản phẩm | 20.000 | 15.000 | -5.000 | -25% | 50% |
| Bài hướng dẫn | 12.000 | 10.000 | -2.000 | -16,7% | 20% |
| Trang dịch vụ | 8.000 | 7.000 | -1.000 | -12,5% | 10% |
| Thị trường khác | 10.000 | 8.000 | -2.000 | -20% | 20% |
| **Tổng** | **50.000** | **40.000** | **-10.000** | **-20%** | **100%** |

Đây là dữ liệu giả định. Tỷ trọng mức giảm được tính bằng phần giảm tuyệt đối của segment chia cho tổng mức giảm tuyệt đối. Nếu một segment tăng trong khi tổng giảm, ghi nhận đóng góp dương/âm rõ ràng thay vì ép các tỷ trọng thành 100% theo cách gây hiểu nhầm.

Không cộng chồng các bảng phân đoạn khác nhau. Một URL có thể đồng thời thuộc thị trường Việt Nam, thiết bị mobile và Web Search; nếu cộng các bảng đó với nhau sẽ đếm lặp cùng một biến động. Mỗi bảng cần được hiểu là một lát cắt riêng.

## 10. Phân tích tương tác nhiều chiều

Sau khi tìm được chiều có biến động, tiếp tục kết hợp hai hoặc ba chiều để khoanh vùng sâu hơn. Không nên lập bảng với quá nhiều dimension ngay từ đầu vì dữ liệu bị phân mảnh và khó đọc.

### Ví dụ phân tích theo trang × truy vấn

Giả sử thư mục `/danh-muc/` giảm clicks. Chọn một URL danh mục giảm mạnh rồi mở truy vấn:

- Nếu nhóm truy vấn transactional giảm position, kiểm tra trang đích, đối thủ và SERP.
- Nếu impressions giảm nhưng position ổn định, kiểm tra nhu cầu tìm kiếm, mùa vụ hoặc thay đổi truy vấn.
- Nếu impressions ổn định nhưng CTR giảm, kiểm tra title/snippet, vị trí và tính năng SERP.
- Nếu truy vấn chuyển sang URL khác trên cùng website, kiểm tra intent, cấu trúc nội dung và canonical.

### Ví dụ phân tích theo quốc gia × thiết bị

Nếu Việt Nam giảm chủ yếu trên mobile nhưng Singapore ổn định trên mobile, vấn đề có thể không phải lỗi mobile toàn site. Kiểm tra:

- Template hoặc CDN theo thị trường Việt Nam.
- Nội dung/giá/tồn kho và trang địa phương.
- Mạng di động, trải nghiệm hoặc script chỉ tải ở một khu vực.
- Thay đổi SERP hoặc nhu cầu tại Việt Nam.

### Ví dụ phân tích theo Search type × trang

Nếu Image Search giảm ở nhóm bài hướng dẫn, nhưng Web Search ổn định:

- Xem URL ảnh và phản hồi máy chủ.
- Kiểm tra ảnh có bị lazy-load sai, chặn crawl hoặc thay URL không.
- Xem thay đổi alt text, caption, nội dung quanh ảnh và sitemap ảnh nếu có.
- Kiểm tra giao diện Image Search hoặc tập truy vấn hình ảnh.

Kết luận cần dựa trên tín hiệu phù hợp với loại tìm kiếm, không dùng biến động Web để giải thích trực tiếp Image Search.

## 11. Kết hợp GSC với GA4 để kiểm tra landing page và chuyển đổi

GSC giúp xác định người dùng tìm kiếm gì và website xuất hiện/nhận clicks như thế nào trên Google. GA4 giúp xem phiên sau khi người dùng đến website và hành động được ghi nhận.

### Phân tích landing page trong GA4

Trong GA4, dùng Landing page report hoặc Exploration với:

- `Landing page` hoặc `Landing page + query string`.
- `Session default channel group = Organic Search`.
- Hoặc `Session source / medium = google / organic` nếu chỉ phân tích Google.
- Metrics: Sessions, Engaged sessions, Engagement rate, Key events, Session key event rate và revenue nếu phù hợp.

Không dùng `First user source / medium` để thay thế nguồn phiên khi câu hỏi là hiệu suất từng phiên organic. Cũng không coi GA4 landing page sessions là số clicks GSC.

### Đọc các mẫu chênh lệch

| GSC | GA4 | Hướng điều tra |
|---|---|---|
| Clicks giảm | Organic sessions giảm tương ứng | Có thể traffic tìm kiếm thực sự giảm; tiếp tục khoanh vùng trang/truy vấn/thị trường |
| Clicks ổn định | Organic sessions giảm | Kiểm tra tag, consent, redirect, page_view, tải trang và attribution |
| Clicks giảm | Sessions ổn định | Kiểm tra thời gian ghi nhận, nguồn organic khác, định nghĩa channel và các phiên không được GSC bao phủ |
| Sessions ổn định | Key events giảm | Kiểm tra conversion tracking, form, CTA, giá/tồn kho và chất lượng landing page |
| Clicks tăng | Sessions không tăng | Kiểm tra tracking, tốc độ, lỗi trang đích và khác biệt giữa clicks với sessions |

Các mẫu trên là hướng điều tra, không phải kết luận tự động. Đối chiếu cùng khoảng thời gian, trang đích, thị trường và thiết bị khi có thể.

## 12. Ví dụ thực tế: traffic giảm 20% nhưng nguyên nhân tập trung ở một nhóm

Một website thương mại điện tử có dữ liệu giả định như sau khi so sánh hai khoảng thời gian cùng độ dài:

| Chỉ số | Baseline | Current | Thay đổi |
|---|---:|---:|---:|
| GSC clicks | 50.000 | 40.000 | -20% |
| GSC impressions | 1.000.000 | 920.000 | -8% |
| CTR | 5,0% | 4,35% | -0,65 điểm % |
| GA4 Organic Search sessions | 42.000 | 34.000 | -19,0% |

Nhóm bắt đầu phân đoạn:

### Theo trang

Trang danh mục sản phẩm giảm 5.000 clicks, chiếm một nửa tổng mức giảm 10.000 clicks. Bài hướng dẫn giảm 2.000 clicks; trang dịch vụ giảm 1.000 clicks; phần còn lại đến từ các nhóm khác.

### Theo truy vấn

Trong nhóm danh mục, truy vấn transactional không thương hiệu giảm impressions và position. Truy vấn thương hiệu gần như ổn định. Điều này cho thấy vấn đề tập trung ở khả năng cạnh tranh cho truy vấn không thương hiệu hơn là nhu cầu thương hiệu.

### Theo thị trường

Việt Nam đóng góp phần lớn mức giảm; Singapore ổn định. Các URL bị ảnh hưởng đều thuộc locale Việt Nam.

### Theo thiết bị

Mobile giảm mạnh hơn desktop. Nhóm URL danh mục trên mobile có thêm một lớp script lọc sản phẩm và thời gian tải tương tác tăng sau lần deploy gần nhất.

### Theo loại kết quả

Web Search giảm; Image Search ổn định. Không có bằng chứng cho thấy vấn đề chính nằm ở ảnh sản phẩm.

### Giả thuyết và bước tiếp theo

Tập hợp tín hiệu gợi ý cần điều tra template danh mục tiếng Việt trên mobile, đặc biệt script lọc, khả năng render nội dung, internal links và các truy vấn transactional. Nhóm kiểm tra HTML, URL Inspection, log, Core Web Vitals field data và lịch sử deploy. Đây vẫn là giả thuyết; cần xác minh kỹ thuật và so sánh SERP trước khi kết luận nguyên nhân.

Ví dụ cho thấy tổng traffic giảm 20% không đồng nghĩa mọi trang hoặc mọi thị trường đều giảm 20%. Việc xác định phần đóng góp lớn giúp đội ngũ tập trung điều tra đúng nhóm.

## 13. Mẫu worksheet khoanh vùng sụt giảm

Có thể dùng mẫu sau cho mỗi lần chẩn đoán:

```text
PROPERTY / WEBSITE:
NGÀY PHÂN TÍCH:
NGƯỜI PHỤ TRÁCH:

1. PHẠM VI SO SÁNH
- Search type:
- Baseline period:
- Current period:
- Compare mode:
- Property / timezone:
- Filters đang áp dụng:

2. TỔNG QUAN
- Clicks baseline/current/change:
- Impressions baseline/current/change:
- CTR baseline/current/change:
- Average position baseline/current/change:
- GA4 Organic sessions baseline/current/change:
- Key events/conversions baseline/current/change:

3. PHÂN ĐOẠN THEO TRANG
- URL/template giảm nhiều nhất:
- Clicks/impressions đóng góp vào mức giảm:
- Canonical/indexability/HTTP status:
- Deploy hoặc content change liên quan:

4. PHÂN ĐOẠN THEO TRUY VẤN
- Brand/non-brand:
- Intent/topic:
- Query giảm nhiều nhất:
- Position/CTR/impressions thay đổi:
- URL nhận truy vấn trước và sau:

5. PHÂN ĐOẠN THEO THỊ TRƯỜNG/THIẾT BỊ
- Country/locale ảnh hưởng:
- Mobile/desktop/tablet:
- Khác biệt nội dung, UX, hreflang hoặc SERP:

6. PHÂN ĐOẠN THEO LOẠI KẾT QUẢ
- Web/Image/Video/News:
- Search Appearance:
- Loại rich result hoặc tính năng thay đổi:

7. GIẢ THUYẾT VÀ BẰNG CHỨNG
- Giả thuyết:
- Bằng chứng ủng hộ:
- Bằng chứng chưa phù hợp:
- Dữ liệu còn thiếu:
- Mức độ tin cậy:

8. HÀNH ĐỘNG TIẾP THEO
- Kiểm tra cần thực hiện:
- Owner:
- Deadline:
- Metric theo dõi:
- Ngày đánh giá lại:
```

## 14. Sai lầm thường gặp khi khoanh vùng

**Chỉ nhìn tổng clicks hoặc sessions.** Tổng số che giấu nhóm trang và truy vấn giảm. Phân đoạn theo nhiều chiều có kiểm soát.

**Chọn nhóm chỉ vì phần trăm giảm lớn.** Một URL có baseline nhỏ có thể giảm phần trăm rất cao nhưng đóng góp ít vào mức giảm tổng. Xem cả chênh lệch tuyệt đối và giá trị kinh doanh.

**Coi quốc gia là thị trường kinh doanh.** Country trong GSC không đồng nghĩa locale, ngôn ngữ, khu vực giao hàng hoặc thị trường mục tiêu. Kết hợp URL và dữ liệu vận hành.

**Gộp mọi thiết bị.** Mobile và desktop có thể có SERP, UX và hiệu suất khác nhau. Kiểm tra riêng khi có tín hiệu bất thường.

**Gộp mọi loại tìm kiếm.** Web, Image, Video và News có cơ chế hiển thị khác nhau. Chọn đúng Search type cho mục tiêu.

**Coi Search Appearance là toàn bộ rich result.** Báo cáo chỉ thể hiện các loại được GSC hỗ trợ và có dữ liệu. Không có bộ lọc không chứng minh markup không tồn tại.

**Coi truy vấn không xuất hiện là không còn nhu cầu.** GSC có thể ẩn một số truy vấn ít phổ biến hoặc nhạy cảm. Dùng dữ liệu tổng hợp và nhóm chủ đề.

**Coi average position là thứ hạng cố định.** Đây là chỉ số trung bình bị ảnh hưởng bởi truy vấn, URL, thiết bị, quốc gia và cách tổng hợp. Xem theo phân đoạn.

**Cộng chồng các chiều phân đoạn.** Một URL thuộc nhiều nhóm cùng lúc. Không cộng các bảng trang, thiết bị và quốc gia như những tập loại trừ nhau.

**Kết luận nguyên nhân từ tương quan.** Một nhóm giảm sau deploy chưa chứng minh deploy gây ra giảm. Cần xác minh trạng thái trang, crawl/index, SERP và các yếu tố gây nhiễu.

## 15. Checklist trước khi chuyển sang điều tra nguyên nhân

**Xác nhận dữ liệu**

- [ ] Đã chọn đúng property, Search type và khoảng thời gian.
- [ ] Đã so sánh các kỳ có độ dài và tính mùa vụ phù hợp.
- [ ] Đã kiểm tra bộ lọc hiện tại và ghi nhận baseline.
- [ ] Đã phân biệt GSC clicks với GA4 sessions.

**Khoanh vùng trang và truy vấn**

- [ ] Đã xác định URL/template đóng góp nhiều nhất vào mức giảm tuyệt đối.
- [ ] Đã xem đồng thời baseline volume và percentage change.
- [ ] Đã phân tích truy vấn theo brand/non-brand, intent và chủ đề.
- [ ] Đã kết hợp Pages với Queries để tìm điểm giao.
- [ ] Đã kiểm tra khả năng thay đổi URL xếp hạng hoặc cannibalization khi có dấu hiệu.

**Khoanh vùng thị trường và thiết bị**

- [ ] Đã xem Country và phân biệt với locale/thị trường kinh doanh.
- [ ] Đã so sánh mobile, desktop và tablet.
- [ ] Đã kiểm tra trải nghiệm, render và hiệu năng trên thiết bị bị ảnh hưởng.

**Khoanh vùng loại kết quả**

- [ ] Đã chọn đúng Web, Image, Video, News hoặc Search type phù hợp.
- [ ] Đã kiểm tra Search Appearance khi có dữ liệu liên quan.
- [ ] Đã tránh kết luận từ một tính năng không có báo cáo riêng.

**Kết luận và bàn giao**

- [ ] Đã ghi nhóm bị ảnh hưởng, thời điểm bắt đầu và chỉ số thay đổi.
- [ ] Có giả thuyết cùng bằng chứng và phần chưa xác minh.
- [ ] Có bước điều tra tiếp theo, owner và ngày đánh giá lại.
- [ ] Chưa quy nguyên nhân khi chỉ mới có tương quan.

## Kết luận

Khoanh vùng sụt giảm bằng cách phân đoạn theo trang, truy vấn, thị trường, thiết bị và loại kết quả giúp chuyển một biến động tổng thể thành những nhóm có thể điều tra. Bắt đầu bằng xác nhận baseline và Search type, tìm URL cùng truy vấn đóng góp lớn nhất vào mức giảm, sau đó kiểm tra quốc gia, thiết bị và Search Appearance. Kết hợp GSC với GA4 để nối dữ liệu tìm kiếm với phiên và chuyển đổi, nhưng giữ rõ khác biệt giữa clicks và sessions. Khi đã xác định nhóm bị ảnh hưởng và mốc thời gian, đội SEO mới nên chuyển sang kiểm tra kỹ thuật, nội dung, SERP hoặc nhu cầu thị trường để tìm nguyên nhân gốc.
