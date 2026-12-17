# Đánh giá quảng cáo, consent overlay và hộp thoại làm che nội dung hoặc cản trở thao tác

Trên màn hình di động, diện tích hiển thị hạn chế khiến quảng cáo phủ, lớp yêu cầu đồng ý cookie (consent overlay) và hộp thoại có thể che phần lớn nội dung hoặc chiếm quyền thao tác. Một lớp phủ có thể cần thiết để xin lựa chọn riêng tư, xác nhận tuổi hoặc hoàn thành một hành động quan trọng. Tuy nhiên, nếu nó xuất hiện bất ngờ, không thể đóng, che nội dung chính hoặc khiến người dùng không thể tiếp tục, trải nghiệm sẽ bị gián đoạn.

Đánh giá các thành phần này trong SEO cần nhìn đồng thời ba khía cạnh: người dùng có tiếp cận nội dung chính không, họ có thể thao tác dễ dàng trên thiết bị di động không và công cụ tìm kiếm có nhận được một phiên bản trang phù hợp hay không. Một trang vẫn có thể trả HTML và được lập chỉ mục trong khi người dùng thực tế bị chặn bởi overlay; ngược lại, một hộp thoại hợp lệ không nhất thiết làm nội dung trang mất khả năng crawl.

Nguyên tắc thiết kế là chỉ che nội dung khi có lý do rõ ràng, giới hạn phạm vi và thời gian che, cung cấp lựa chọn dễ hiểu, bảo đảm thao tác đóng hoặc hoàn tất hoạt động tốt trên màn hình nhỏ và kiểm thử cả trạng thái có/không có consent. Với quảng cáo, cần tránh định dạng che khuất nội dung chính hoặc khiến người dùng nhấp nhầm. Với consent, phải tôn trọng lựa chọn của người dùng và yêu cầu pháp lý áp dụng, không biến việc đồng ý theo dõi thành điều kiện không cần thiết để đọc nội dung công khai.

## 1. Phân biệt quảng cáo phủ, consent overlay và hộp thoại

Các thành phần này có thể trông giống nhau nhưng mục đích, cách kích hoạt và cách xử lý khác nhau. Phân loại trước khi đánh giá giúp chọn giải pháp phù hợp.

### 1.1. Quảng cáo phủ (advertising overlay/interstitial)

Quảng cáo phủ là nội dung quảng cáo được đặt trên hoặc chen vào nội dung trang. Các dạng thường gặp:

- **Interstitial quảng cáo:** chiếm phần lớn hoặc toàn bộ viewport, thường xuất hiện khi mở trang, chuyển trang hoặc sau một khoảng thời gian.
- **Pop-up/popup:** cửa sổ hoặc lớp nội dung bật lên phía trên trang.
- **Sticky/floating ad:** quảng cáo cố định ở cạnh dưới, cạnh bên hoặc một vùng của viewport khi người dùng cuộn.
- **Expandable ad:** quảng cáo mở rộng sau khi người dùng chạm hoặc tương tác.
- **Video overlay:** video quảng cáo nổi trên nội dung hoặc tự động mở thành lớp phủ.
- **Ad wall:** yêu cầu người dùng xem, đóng hoặc tương tác với quảng cáo trước khi tiếp tục.

Quảng cáo có thể tạo doanh thu nhưng nếu chiếm quá nhiều không gian, che tiêu đề/nội dung, cản nút điều hướng hoặc xuất hiện liên tục, người dùng khó hoàn thành mục tiêu trên trang.

### 1.2. Consent overlay và cookie banner

Consent overlay là giao diện trình bày thông tin và thu thập lựa chọn của người dùng về cookie, công nghệ lưu trữ hoặc hoạt động xử lý dữ liệu. Có thể gồm:

- Hộp thoại toàn màn hình ở lần truy cập đầu.
- Banner nhỏ ở cuối hoặc đầu màn hình.
- Bảng tùy chọn chi tiết theo mục đích hoặc nhà cung cấp.
- Trung tâm cài đặt quyền riêng tư có thể mở lại từ footer.
- Lớp thông báo khi chính sách hoặc mục đích xử lý thay đổi.

Consent không phải quảng cáo. Người dùng cần hiểu họ đang lựa chọn điều gì, có thể từ chối những mục đích không thiết yếu và thay đổi lựa chọn sau đó theo cơ chế phù hợp. Giao diện cần phản ánh đúng hành vi xử lý dữ liệu phía sau; chỉ hiển thị nút “Từ chối” mà vẫn kích hoạt tracking là không nhất quán.

### 1.3. Hộp thoại chức năng (modal/dialog)

Hộp thoại là thành phần giao diện xuất hiện phía trên trang để hoàn thành một tác vụ hoặc đưa ra thông tin cần chú ý:

- Chọn bộ lọc hoặc cấu hình sản phẩm.
- Xác nhận xóa, thanh toán hoặc thay đổi quan trọng.
- Đăng nhập hoặc xác thực.
- Chọn địa chỉ, ngôn ngữ hoặc khu vực.
- Thông báo lỗi, cảnh báo hoặc hướng dẫn.
- Xác nhận tuổi hoặc điều kiện truy cập theo yêu cầu áp dụng.

Hộp thoại được mở sau thao tác có chủ đích thường dễ hiểu hơn hộp thoại tự xuất hiện ngay khi trang tải. Nếu nội dung trong hộp thoại là nội dung chính mà người dùng tìm kiếm, cần xem xét liệu nội dung đó có nên nằm trong trang thay vì bị giấu sau một tương tác.

### 1.4. Phân biệt mục đích và mức độ cần thiết

| Thành phần | Mục đích | Có thể chặn nội dung không? | Hướng đánh giá |
| --- | --- | --- | --- |
| Quảng cáo interstitial | Tạo doanh thu quảng cáo | Thường không nên chặn nội dung chính khi người dùng vừa vào trang | Kiểm tra mức che phủ, thời điểm, tần suất và khả năng đóng. |
| Sticky/floating ad | Quảng cáo trong khi đọc/cuộn | Không nên che nút, đoạn văn hoặc điều hướng quan trọng | Kiểm tra kích thước, vị trí và hành vi khi cuộn. |
| Consent dialog | Thu thập lựa chọn riêng tư | Có thể cần một giao diện lựa chọn, nhưng nên giảm mức cản trở và không yêu cầu đồng ý không thiết yếu để đọc nội dung công khai | Kiểm tra tính minh bạch, lựa chọn từ chối, lưu trạng thái và khả năng tiếp tục. |
| Modal do người dùng mở | Hoàn thành tác vụ | Có thể tạm che trang khi tác vụ cần tập trung | Kiểm tra focus, đóng, hoàn tất và quay lại vị trí trước đó. |
| Đăng nhập/xác thực | Bảo vệ nội dung riêng tư | Có thể chặn phần tài nguyên thực sự yêu cầu quyền | Kiểm tra trang có thực sự cần bảo vệ và không giả dạng landing page công khai. |
| Xác nhận tuổi/pháp lý | Đáp ứng yêu cầu áp dụng | Có thể yêu cầu xác nhận trước khi tiếp cận nội dung thuộc diện giới hạn | Kiểm tra đúng phạm vi, lựa chọn rõ ràng và không dùng rộng hơn yêu cầu. |

## 2. Tác động đến trải nghiệm mobile và SEO

### 2.1. Nội dung chính bị che khuất

Người dùng mở một trang từ kết quả tìm kiếm để đọc câu trả lời, xem sản phẩm hoặc tìm thông tin. Nếu một lớp phủ chiếm phần lớn màn hình, họ có thể không nhìn thấy:

- Tiêu đề và phần giới thiệu của trang.
- Nội dung trả lời truy vấn.
- Giá, thông tin sản phẩm hoặc điều kiện dịch vụ.
- Nút điều hướng và liên kết nội bộ.
- Nút gọi điện, đặt lịch, thêm vào giỏ hoặc liên hệ.

Trên mobile, một overlay không quá lớn theo pixel vẫn có thể che phần lớn viewport. Vì vậy, cần đánh giá theo tỷ lệ vùng nhìn thấy và khả năng tiếp cận nội dung, không chỉ theo kích thước tuyệt đối.

### 2.2. Cản trở thao tác và gây nhấp nhầm

Quảng cáo hoặc hộp thoại đặt gần nút điều hướng có thể khiến người dùng chạm nhầm. Các trường hợp thường gặp:

- Nút đóng nhỏ, nằm sát mép hoặc bị che bởi thanh trình duyệt.
- Nút quảng cáo đặt gần nút “Tiếp tục”, “Mua hàng” hoặc “Đọc tiếp”.
- Lớp phủ đóng lại ngay khi người dùng cố cuộn.
- Sticky ad che nút thanh toán hoặc thanh điều hướng cố định.
- Hộp thoại không cuộn được trên màn hình thấp.
- Nội dung phía sau vẫn nhận thao tác dù modal đang mở, hoặc ngược lại toàn trang bị khóa sau khi modal đóng.

Các lỗi này ảnh hưởng trực tiếp đến khả năng hoàn thành tác vụ và có thể làm giảm mức độ hài lòng, chuyển đổi hoặc lượt xem nội dung.

### 2.3. Tác động đến khả năng tiếp cận nội dung tìm kiếm

Google khuyến nghị tránh interstitial xâm lấn làm nội dung khó tiếp cận sau khi người dùng chuyển từ kết quả tìm kiếm trên mobile. Các giao diện cần thiết theo nghĩa vụ pháp lý, đăng nhập cho nội dung riêng tư hoặc banner chiếm diện tích hợp lý có thể là trường hợp khác; cần xem đúng mục đích và cách triển khai thay vì coi mọi overlay đều bị cấm.

Một số nguyên tắc thực tế:

- Không hiển thị quảng cáo toàn màn hình ngay lập tức để buộc người dùng đóng trước khi đọc nội dung chính.
- Ưu tiên banner nhỏ hoặc thành phần nội tuyến khi phù hợp.
- Nếu cần hiển thị dialog, làm rõ lý do và giữ lựa chọn dễ thao tác.
- Tránh chuỗi nhiều overlay nối tiếp nhau.
- Không tự mở lại quảng cáo sau khi người dùng vừa đóng, trừ khi có quy tắc tần suất hợp lý và mục đích rõ.

Không nên mô tả đây là một “hình phạt SEO tự động” cho mọi overlay. Vấn đề là nội dung trở nên khó truy cập, trải nghiệm mobile kém và có thể không đáp ứng hướng dẫn của Google về interstitials.

### 2.4. Khả năng crawl và render

Crawler có thể nhận HTML chứa nội dung phía sau overlay, nhưng điều đó không có nghĩa người dùng nhìn thấy nội dung hoặc có thể thao tác với nó. Ngược lại, nếu nội dung chính chỉ được tải sau khi đóng overlay, chấp nhận consent hoặc nhấn một nút mà crawler không thực hiện, phần nội dung có thể không được render như mong đợi.

Hãy kiểm tra:

- HTML ban đầu có chứa nội dung chính không.
- Nội dung có bị thay bằng trang quảng cáo hoặc consent wall không.
- JavaScript có chỉ tải bài viết sau một click không.
- Crawler có truy cập được tài nguyên công khai cần thiết không.
- Canonical, title, robots và structured data có nhất quán không.
- Nội dung được index có phải đúng nội dung người dùng có thể truy cập sau lựa chọn hợp lệ không.

Không cung cấp một phiên bản đầy đủ cho crawler nhưng cố ý che giấu nội dung đó với người dùng để thao túng tìm kiếm. Nếu cần giới hạn quyền truy cập, thực hiện nhất quán và có chủ đích.

### 2.5. Tác động đến Core Web Vitals

Overlay có thể ảnh hưởng đến các chỉ số trải nghiệm theo nhiều cách:

- **LCP:** quảng cáo, CMP hoặc script bên thứ ba tải nặng có thể cạnh tranh băng thông/CPU với nội dung chính. Nếu lớp phủ chiếm vùng hiển thị, phần tử LCP được quan sát cũng có thể là thành phần của overlay thay vì nội dung người dùng mong đợi.
- **INP:** script quảng cáo, CMP và event handler có thể làm main thread bận, khiến nút đóng hoặc thao tác trang phản hồi chậm.
- **CLS:** banner hoặc dialog chèn vào luồng tài liệu có thể đẩy nội dung xuống. Overlay cố định che nội dung không nhất thiết tạo layout shift, nhưng vẫn có thể gây cản trở dù CLS tốt.

Không suy luận rằng một overlay chắc chắn làm xấu cả ba chỉ số. Đo field data và kiểm tra nguyên nhân thực tế theo URL, thiết bị và trạng thái consent.

## 3. Đánh giá mức độ che phủ và thời điểm xuất hiện

### 3.1. Tỷ lệ viewport bị che

Một phép kiểm tra đơn giản là ước tính phần diện tích viewport bị overlay chiếm:

\[
\text{Tỷ lệ che phủ} =
\frac{\text{Diện tích vùng overlay che nội dung}}
{\text{Diện tích viewport}}\times 100\%
\]

Đây là chỉ số kiểm tra nội bộ, không phải ngưỡng chính thức của Google. Cần xem cả diện tích và vị trí: một banner nhỏ che nút thanh toán có thể gây hại hơn một vùng lớn nhưng nằm ngoài nội dung cần thao tác.

Ví dụ: viewport có kích thước 390 × 844 px, một overlay che vùng 390 × 500 px. Tỷ lệ hình học là khoảng 59%. Nếu nút đóng nằm ngoài vùng nhìn thấy hoặc nội dung bên dưới không cuộn được, mức cản trở còn cao hơn con số này thể hiện.

### 3.2. Thời điểm xuất hiện

Ghi rõ overlay xuất hiện:

- Ngay khi HTML được hiển thị.
- Sau khi JavaScript hoặc quảng cáo tải xong.
- Sau một khoảng thời gian.
- Khi người dùng cuộn đến một vị trí.
- Khi người dùng bấm một nút hoặc mở một chức năng.
- Khi người dùng chuyển sang trang tiếp theo hoặc quay lại.

Interstitial xuất hiện ngay sau khi người dùng vào từ kết quả tìm kiếm có rủi ro làm nội dung khó tiếp cận. Dialog do người dùng chủ động mở thường có ngữ cảnh rõ hơn. Dù kích hoạt theo cách nào, vẫn cần kiểm tra khả năng đóng và nội dung có bị che quá mức hay không.

### 3.3. Tần suất và điều kiện hiển thị

Theo dõi:

- Số lần hiển thị trên mỗi phiên hoặc mỗi người dùng theo cơ chế đo hợp lệ.
- Thời gian từ lúc vào trang đến lúc overlay xuất hiện.
- Overlay có xuất hiện lại sau khi đóng hoặc chuyển trang không.
- Có giới hạn tần suất (frequency capping) không.
- Người dùng đã lưu lựa chọn consent hay chưa.
- Trạng thái đăng nhập, locale và thiết bị có làm thay đổi giao diện không.

Không dùng fingerprinting hoặc theo dõi không cần thiết chỉ để quyết định tần suất quảng cáo. Việc lưu lựa chọn phải tuân theo chính sách riêng tư và cơ sở pháp lý áp dụng.

## 4. Thiết kế quảng cáo thân thiện với mobile

### 4.1. Ưu tiên định dạng không che nội dung

Các lựa chọn thường ít gây cản trở hơn:

- Quảng cáo nội tuyến giữa các phần nội dung, có phân biệt rõ với nội dung biên tập.
- Banner nhỏ nằm ngoài vùng thao tác chính.
- Quảng cáo được đặt ở vị trí có khoảng cách với nút điều hướng.
- Nội dung tài trợ được ghi nhãn rõ ràng.
- Video chỉ phát khi có hành động phù hợp hoặc theo cấu hình được người dùng hiểu rõ.

Không đặt quảng cáo làm người dùng nhầm với nút tải xuống, nút điều hướng hoặc nội dung biên tập. Không dùng nút đóng giả, vị trí đóng khó tìm hoặc bố cục dẫn đến click ngoài ý muốn.

### 4.2. Nếu cần dùng interstitial

Trước khi triển khai, trả lời:

1. Mục tiêu cụ thể của interstitial là gì?
2. Có thể đạt mục tiêu bằng banner hoặc nội dung nội tuyến không?
3. Người dùng có thể nhìn thấy nội dung chính trước khi overlay xuất hiện không?
4. Overlay có nút đóng rõ ràng và hoạt động trên mọi kích thước màn hình không?
5. Có giới hạn số lần xuất hiện và không lặp lại liên tục không?
6. Overlay có che các nút hoặc thông tin cần thiết không?
7. Người dùng có thể quay lại đọc mà không phải đóng thêm lớp khác không?

Nếu không có lý do quan trọng, không đặt quảng cáo toàn màn hình ngay lúc tải trang hoặc ngay sau khi người dùng theo liên kết từ kết quả tìm kiếm.

### 4.3. Kiểm soát sticky/floating ad

Sticky ad cần:

- Có chiều cao phù hợp với viewport nhỏ.
- Không che nội dung, nút CTA hoặc thanh điều hướng quan trọng.
- Có nút đóng dễ thấy và vùng chạm đủ lớn.
- Không thay đổi vị trí bất ngờ khi người dùng cuộn.
- Không che bàn phím ảo hoặc trường nhập liệu đang được sử dụng.
- Không mở rộng tự động thành interstitial ngoài dự kiến.

Kiểm tra cả màn hình ngang, màn hình thấp và thiết bị có thanh trình duyệt chiếm diện tích đáng kể.

### 4.4. Quản lý quảng cáo bên thứ ba

Script quảng cáo và tag manager có thể tải sau khi trang đã hiển thị. Cần kiểm soát:

- Script có chặn render hoặc chiếm main thread không.
- Ad slot có kích thước dự kiến để tránh CLS không.
- Quảng cáo tải muộn có đẩy nội dung xuống không.
- CMP có xung đột với ad tag hoặc consent state không.
- Có cơ chế fallback khi ad network không trả quảng cáo không.
- Quảng cáo có được phân biệt với nội dung biên tập và liên kết điều hướng không.

## 5. Thiết kế consent overlay minh bạch và dễ thao tác

Consent là quyết định của người dùng về những mục đích xử lý dữ liệu được trình bày. Thiết kế giao diện không nên dùng màu sắc, vị trí hoặc số bước để ép người dùng chọn “Đồng ý”.

### 5.1. Trình bày lựa chọn rõ ràng

Giao diện nên giải thích bằng ngôn ngữ dễ hiểu:

- Những công nghệ hoặc nhóm dữ liệu được sử dụng.
- Mục đích thiết yếu và không thiết yếu.
- Các bên nhận dữ liệu hoặc nhà cung cấp liên quan khi cần công bố.
- Hệ quả của việc đồng ý, từ chối hoặc tùy chỉnh.
- Cách xem lại hoặc thay đổi lựa chọn.
- Liên kết đến thông tin quyền riêng tư chi tiết.

Không dùng các cụm mơ hồ như “Tiếp tục” nếu hành động thực tế là đồng ý cho nhiều mục đích theo dõi. Nhãn nút cần nói đúng điều xảy ra.

### 5.2. Cân bằng lựa chọn chấp nhận và từ chối

Khi có lựa chọn từ chối consent không thiết yếu, không nên giấu lựa chọn đó sau nhiều màn hình trong khi nút chấp nhận chỉ cần một lần chạm. Mức độ dễ thấy và số bước nên cân bằng, phù hợp yêu cầu pháp lý và hướng dẫn áp dụng.

Ví dụ bố cục dễ hiểu:

- “Chấp nhận tất cả”.
- “Từ chối mục đích không thiết yếu”.
- “Tùy chỉnh lựa chọn”.

Không mặc định bật các mục đích không thiết yếu rồi coi im lặng hoặc tiếp tục cuộn là đồng ý, trừ khi cơ chế đó được pháp luật áp dụng cho phép và được trình bày đúng. Không coi thao tác đóng banner là consent nếu người dùng chưa được thông báo rõ.

### 5.3. Không buộc đồng ý theo dõi để đọc nội dung công khai

Nếu nội dung là công khai và không cần tài khoản, hãy cân nhắc cho phép người dùng tiếp cận nội dung trong khi các công nghệ không thiết yếu bị tắt cho đến khi có lựa chọn phù hợp. Không biến “đồng ý tất cả” thành cánh cửa duy nhất chỉ để đọc bài viết thông thường.

Một số dịch vụ có thể cần xác thực, xác nhận tuổi hoặc lựa chọn riêng tư theo yêu cầu pháp lý hay mô hình dịch vụ. Khi đó, phải xác định đúng phạm vi, giải thích rõ và chỉ giới hạn nội dung thực sự cần giới hạn. Câu hỏi pháp lý cụ thể cần được bộ phận có thẩm quyền đánh giá theo từng thị trường.

### 5.4. Lưu và áp dụng consent state đúng cách

Sau khi người dùng lựa chọn:

- Lưu trạng thái theo cơ chế phù hợp và thời hạn được công bố.
- Chỉ kích hoạt các tag tương ứng với lựa chọn hợp lệ.
- Không tải trước tracker không thiết yếu rồi mới xin consent.
- Cung cấp nơi mở lại cài đặt quyền riêng tư.
- Cho phép cập nhật lựa chọn khi mục đích hoặc nhà cung cấp thay đổi theo yêu cầu.
- Tránh hỏi lại liên tục nếu consent vẫn còn hiệu lực và không có thay đổi cần xin lại.

Consent state cần được xử lý nhất quán giữa các trang và subdomain theo thiết kế. Không dùng trạng thái giả định “đã đồng ý” cho crawler hoặc người dùng mới.

### 5.5. Xử lý lỗi CMP

Nếu nền tảng quản lý consent không tải được:

- Không tự động chuyển sang trạng thái đồng ý cho mọi mục đích.
- Áp dụng trạng thái an toàn theo chính sách và yêu cầu áp dụng.
- Không để một spinner che toàn bộ nội dung vô thời hạn nếu nội dung công khai vẫn có thể hiển thị.
- Cung cấp cách truy cập thông tin quyền riêng tư hoặc thử lại.
- Ghi log lỗi CMP và kiểm tra các tag có bị kích hoạt sai không.

## 6. Hộp thoại và modal có thể truy cập được

Một hộp thoại tốt giúp người dùng hoàn thành tác vụ mà không làm mất ngữ cảnh. Trên mobile, cần chú ý focus, bàn phím ảo, chiều cao viewport và khả năng cuộn.

### 6.1. Kích hoạt có ngữ cảnh

Ưu tiên mở modal sau một hành động rõ ràng như bấm “Chọn bộ lọc”, “Xác nhận xóa” hoặc “Xem chi tiết”. Tránh tự bật nhiều modal khi người dùng vừa vào trang mà không giải thích lý do.

Nếu dialog tự động xuất hiện vì một điều kiện bắt buộc, cần nói rõ điều kiện và cách hoàn tất hoặc thoát.

### 6.2. Có nút đóng và hành động rõ ràng

- Nút đóng phải nhìn thấy và có nhãn dễ hiểu.
- Nút chính và phụ không được gây nhầm lẫn.
- Không đặt nút đóng quá sát vùng tương tác khác.
- Hỗ trợ phím Escape khi phù hợp với chức năng và yêu cầu an toàn.
- Với tác vụ không thể bỏ qua như xác nhận giao dịch, giải thích rõ vì sao cần hoàn tất.

Không phải dialog nào cũng nên đóng khi chạm backdrop; với tác vụ quan trọng, hành vi đóng phải tránh làm mất dữ liệu hoặc xác nhận nhầm. Dù vậy, luôn cần một cách thoát hoặc hoàn tất có thể hiểu được.

### 6.3. Quản lý focus và hỗ trợ công nghệ trợ năng

Khi modal mở:

- Đưa focus vào vị trí phù hợp trong dialog.
- Giữ điều hướng bàn phím trong dialog khi nó là modal thực sự.
- Dùng tên và vai trò ngữ nghĩa phù hợp, chẳng hạn `dialog` và `aria-modal="true"` khi cần.
- Liên kết tiêu đề/mô tả với dialog để trình đọc màn hình hiểu ngữ cảnh.
- Khi đóng, đưa focus về phần tử đã mở dialog hoặc vị trí hợp lý.
- Không để phần nền tiếp tục nhận focus như thể dialog chưa mở.

Không thêm ARIA chỉ để trang trí. Nếu dùng phần tử HTML `dialog` hoặc thư viện modal, kiểm tra hành vi thực tế bằng bàn phím và screen reader.

### 6.4. Cuộn và bàn phím ảo trên mobile

Dialog cao hơn viewport cần có vùng nội dung cuộn riêng. Kiểm tra:

- Người dùng có cuộn đến nút xác nhận/đóng ở cuối không.
- Bàn phím ảo có che trường nhập hoặc nút submit không.
- Khi bàn phím mở, dialog có điều chỉnh chiều cao không.
- Khóa cuộn nền có được gỡ sau khi đóng không.
- Nội dung dài có bị cắt ở màn hình thấp hoặc khi phóng to không.

### 6.5. Tránh modal chồng modal

Không mở consent overlay, quảng cáo popup và hộp thoại chức năng chồng lên nhau. Nếu nhiều tác vụ cần xuất hiện, xác định thứ tự ưu tiên và chỉ trình bày một lớp tại một thời điểm. Người dùng cần biết họ đang tương tác với thành phần nào.

## 7. Kiểm tra kỹ thuật và khả năng hiển thị nội dung

### 7.1. Kiểm tra HTML và DOM

Với URL quan trọng, xem:

- HTML ban đầu có nội dung chính không.
- Overlay được thêm vào lúc nào và bởi script nào.
- Nội dung phía sau có bị xóa khỏi DOM hay chỉ bị che bằng CSS.
- Khi đóng overlay, nội dung có hiển thị đúng không.
- Các liên kết và CTA có thể thao tác không.
- Có nhiều lớp phủ cùng lúc không.

DOM có chứa nội dung không đồng nghĩa người dùng có thể tiếp cận nó. Ngược lại, nội dung bị che bằng CSS vẫn có thể tồn tại trong DOM. Phải kiểm tra cả trải nghiệm thực tế lẫn HTML/rendered DOM.

### 7.2. Kiểm tra consent state

Thử ít nhất các trạng thái:

1. Người dùng mới, chưa có lựa chọn.
2. Chấp nhận tất cả.
3. Từ chối mục đích không thiết yếu.
4. Chỉ chấp nhận một số mục đích.
5. Mở lại trung tâm cài đặt và thay đổi lựa chọn.
6. CMP không tải được hoặc cookie lưu trạng thái lỗi.

Ở mỗi trạng thái, kiểm tra nội dung chính, script bên thứ ba, analytics/ads tag, điều hướng và khả năng đóng banner.

### 7.3. Kiểm tra mobile viewport

Thử nhiều kích thước, không chỉ một mẫu điện thoại:

- Viewport hẹp và thấp.
- Thiết bị có notch hoặc safe area.
- Màn hình ngang.
- Zoom chữ lớn hoặc cỡ chữ hệ thống lớn.
- Trình duyệt có thanh địa chỉ co giãn.
- Bàn phím ảo đang mở.

Không đặt nút đóng theo tọa độ cố định khiến nó nằm ngoài vùng nhìn thấy khi viewport thay đổi.

### 7.4. Kiểm tra hiệu năng

Đo field data và lab data theo trạng thái overlay:

- LCP khi CMP/ad script được tải.
- INP khi người dùng đóng overlay hoặc thay đổi lựa chọn.
- CLS khi banner hoặc quảng cáo xuất hiện.
- Long tasks và main-thread time từ script bên thứ ba.
- Tỷ lệ lỗi JavaScript, API và CMP.

So sánh cùng URL, thiết bị và điều kiện mạng. Không kết luận overlay gây ra metric xấu chỉ từ tương quan; dùng trace, waterfall và RUM để xác định nguyên nhân.

### 7.5. Kiểm tra crawler và Search Console

Đối với trang công khai:

- Dùng URL Inspection/Live Test khi cần kiểm tra khả năng truy cập và rendered content.
- Kiểm tra crawler có nhận trang challenge, blank state hoặc consent wall không.
- Xác nhận canonical, robots và nội dung chính nhất quán.
- Đảm bảo không dùng user-agent detection để cung cấp nội dung khác nhằm thao túng kết quả tìm kiếm.
- Kiểm tra nội dung mà người dùng có thể truy cập sau lựa chọn hợp lệ.

Không giả định Googlebot sẽ nhấn “Accept”, “Reject” hoặc đóng popup giống người dùng. Thiết kế trang không nên phụ thuộc vào hành động đó để mới tạo ra toàn bộ nội dung công khai.

## 8. Đo lường mức độ cản trở và hiệu quả

Để quyết định có nên giữ hoặc thay đổi overlay, kết hợp dữ liệu trải nghiệm, hành vi và mục tiêu kinh doanh.

### 8.1. Chỉ số hành vi

- Tỷ lệ hiển thị overlay trên tổng phiên đủ điều kiện.
- Tỷ lệ đóng overlay thành công.
- Tỷ lệ chấp nhận, từ chối và tùy chỉnh consent.
- Thời gian từ lúc hiển thị đến khi người dùng chọn.
- Tỷ lệ thoát sau khi overlay xuất hiện.
- Tỷ lệ tiếp tục đọc, cuộn hoặc chuyển trang sau khi đóng.
- Tỷ lệ nhấp nhầm hoặc click quảng cáo không chủ đích nếu đo được hợp lệ.
- Tỷ lệ hoàn thành CTA chính trước/sau khi thay đổi thiết kế.

### 8.2. Chỉ số kỹ thuật

- LCP, INP và CLS theo mobile/desktop.
- Tỷ lệ JavaScript error và CMP failure.
- Thời gian tải script quảng cáo và consent manager.
- Tỷ lệ nội dung chính có sẵn trong HTML ban đầu.
- Tỷ lệ overlay không thể đóng hoặc vượt viewport trong kiểm thử.
- Số lần overlay xuất hiện lại ngoài tần suất dự kiến.

### 8.3. Đọc dữ liệu có ngữ cảnh

So sánh theo:

- Người dùng mới và quay lại.
- Mobile và desktop.
- Nguồn traffic, đặc biệt landing từ tìm kiếm tự nhiên.
- Loại trang và template.
- Thị trường/ngôn ngữ.
- Trạng thái consent và loại overlay.

Không dùng một tỷ lệ thoát cao để kết luận overlay là nguyên nhân duy nhất. Có thể có yếu tố khác như nội dung không phù hợp, tốc độ tải, mùa vụ hoặc chất lượng traffic.

### 8.4. Thử nghiệm thay đổi

Khi thử nghiệm layout mới:

1. Xác định giả thuyết, ví dụ thay interstitial bằng banner nhỏ sẽ tăng tỷ lệ đọc nội dung.
2. Chọn nhóm URL và thiết bị phù hợp.
3. Giữ cách đo nhất quán và tôn trọng consent.
4. Theo dõi cả chỉ số trải nghiệm lẫn chỉ số kinh doanh.
5. Đảm bảo biến thể không tạo khác biệt nội dung mang tính cloaking.
6. Đánh giá đủ thời gian và cỡ mẫu trước khi kết luận.

Không thay đổi lựa chọn consent hoặc bật tracker không thiết yếu chỉ để đo A/B test nếu chưa có cơ sở phù hợp. Phương pháp thử nghiệm cần tuân theo yêu cầu quyền riêng tư áp dụng.

## 9. Ví dụ đánh giá

### 9.1. Quảng cáo toàn màn hình khi vào từ Google Search

**Hiện tượng:** người dùng chạm kết quả tìm kiếm trên mobile, trang tải xong nhưng một quảng cáo phủ gần toàn màn hình xuất hiện ngay. Nút đóng nhỏ ở góc trên và đôi khi nằm dưới thanh trình duyệt.

**Đánh giá:** quảng cáo xuất hiện trước khi người dùng tiếp cận nội dung chính, che phần lớn viewport và khó đóng. Đây là dạng interstitial gây cản trở.

**Hướng xử lý:** bỏ hiển thị tự động lúc vào trang; chuyển quảng cáo sang vị trí nội tuyến hoặc banner ít che khuất; nếu còn interstitial, giới hạn tần suất, làm nút đóng dễ thấy và kiểm tra mọi viewport. Đo lại tỷ lệ tiếp tục đọc, INP và CLS.

### 9.2. Consent dialog chỉ có nút “Chấp nhận tất cả”

**Hiện tượng:** lần đầu truy cập, người dùng phải chấp nhận mọi cookie mới đọc được bài viết. Không có lựa chọn từ chối hoặc tùy chỉnh ngay tại màn hình đầu.

**Đánh giá:** giao diện không cung cấp lựa chọn cân bằng và dùng việc đọc nội dung công khai làm điều kiện ép đồng ý. Cần rà soát theo yêu cầu quyền riêng tư của thị trường.

**Hướng xử lý:** trình bày mục đích rõ ràng; cung cấp lựa chọn chấp nhận, từ chối mục đích không thiết yếu và tùy chỉnh với mức độ dễ tiếp cận tương đương; chỉ kích hoạt tag phù hợp lựa chọn; cho phép mở lại cài đặt. Nội dung công khai có thể hiển thị trong khi chờ lựa chọn nếu không có lý do hợp lệ phải giới hạn.

### 9.3. Sticky ad che nút mua hàng

**Hiện tượng:** quảng cáo cố định ở đáy màn hình che nút “Thêm vào giỏ” khi người dùng cuộn đến phần giá.

**Đánh giá:** quảng cáo cản trở tác vụ chính và có thể gây nhấp nhầm.

**Hướng xử lý:** chuyển vị trí hoặc thu gọn banner; dành vùng an toàn cho CTA; bảo đảm nút đóng không bị bàn phím hoặc thanh trình duyệt che; kiểm tra lại trên viewport thấp và màn hình ngang.

### 9.4. Modal bộ lọc không cuộn được

**Hiện tượng:** người dùng mở bộ lọc sản phẩm. Dialog cao hơn viewport, nút “Áp dụng” nằm dưới màn hình và trang nền bị khóa cuộn.

**Đánh giá:** modal không hỗ trợ vùng cuộn nội bộ và không cho người dùng hoàn thành tác vụ.

**Hướng xử lý:** giới hạn chiều cao dialog theo viewport, cho phần nội dung cuộn riêng, giữ nút hành động trong vùng dễ tiếp cận, xử lý bàn phím ảo và khôi phục cuộn nền sau khi đóng.

### 9.5. CMP lỗi khiến trang chỉ hiển thị spinner

**Hiện tượng:** CMP không tải được do script bên thứ ba lỗi; lớp phủ “Đang tải tùy chọn” che toàn bộ bài viết vô thời hạn.

**Đánh giá:** lỗi của công cụ consent làm mất khả năng tiếp cận nội dung công khai và có thể làm crawler chỉ thấy trạng thái tạm.

**Hướng xử lý:** xác định trạng thái lỗi/fallback theo chính sách riêng tư, không mặc định consent; cho nội dung công khai hiển thị nếu được phép; cung cấp cách thử lại/mở cài đặt; ghi nhận lỗi CMP và xác minh tag không thiết yếu không chạy sai.

## 10. Những sai lầm thường gặp

- **Coi mọi overlay đều bị cấm:** cần phân biệt quảng cáo, consent, đăng nhập, xác nhận tuổi và dialog do người dùng mở.
- **Coi mọi overlay là vô hại nếu crawler vẫn đọc HTML:** bỏ qua việc người dùng không tiếp cận được nội dung.
- **Hiển thị interstitial ngay khi vào từ tìm kiếm:** làm nội dung chính khó tiếp cận trên mobile.
- **Chỉ nhìn kích thước pixel:** không xét tỷ lệ viewport, vị trí và nút bị che.
- **Nút đóng quá nhỏ hoặc khó thấy:** làm người dùng mắc kẹt trong quảng cáo/dialog.
- **Consent chỉ có nút chấp nhận:** làm lựa chọn không cân bằng và có thể không đáp ứng yêu cầu áp dụng.
- **Mặc định bật tracker trước consent:** trạng thái giao diện không khớp hoạt động thực tế.
- **Cho rằng đóng banner đồng nghĩa đồng ý:** hành động không được giải thích rõ.
- **Để CMP lỗi che nội dung vô hạn:** không có fallback có kiểm soát.
- **Modal không quản lý focus:** người dùng bàn phím/screen reader bị lạc khỏi dialog.
- **Khóa cuộn nền nhưng không cho cuộn dialog:** người dùng không tới được nút hoàn tất.
- **Đặt sticky ad che CTA:** giảm khả năng hoàn thành tác vụ.
- **Đo CWV nhưng bỏ qua trạng thái overlay:** không xác định được script nào gây LCP/INP/CLS.
- **Dùng dữ liệu thoát trang để kết luận một chiều:** bỏ qua nguồn traffic, loại trang và các yếu tố khác.
- **Phục vụ nội dung khác cho crawler:** tạo rủi ro cloaking thay vì giải quyết UX.

## 11. Checklist nghiệm thu quảng cáo, consent và dialog

### Quảng cáo

- [ ] Quảng cáo được phân biệt rõ với nội dung biên tập và nút chức năng.
- [ ] Không có interstitial tự động che nội dung chính ngay khi vào từ kết quả tìm kiếm nếu không có lý do phù hợp.
- [ ] Sticky/floating ad không che CTA, điều hướng, trường nhập hoặc bàn phím ảo.
- [ ] Nút đóng dễ thấy, đủ vùng chạm và hoạt động trên mọi viewport.
- [ ] Có giới hạn tần suất và không lặp lại liên tục sau khi đóng.
- [ ] Quảng cáo bên thứ ba không tạo lỗi render hoặc layout shift ngoài kiểm soát.

### Consent overlay

- [ ] Mục đích và loại dữ liệu được giải thích dễ hiểu.
- [ ] Lựa chọn chấp nhận, từ chối và tùy chỉnh được trình bày rõ theo yêu cầu áp dụng.
- [ ] Không kích hoạt tag không thiết yếu trước lựa chọn hợp lệ.
- [ ] Nội dung công khai không bị khóa chỉ để ép đồng ý nếu không có lý do hợp lệ.
- [ ] Lựa chọn được lưu và áp dụng nhất quán.
- [ ] Người dùng có thể mở lại và thay đổi cài đặt.
- [ ] Có fallback khi CMP không tải được.

### Hộp thoại

- [ ] Có ngữ cảnh kích hoạt và mục đích rõ.
- [ ] Tiêu đề, nút đóng và hành động chính/phụ dễ hiểu.
- [ ] Focus được đưa vào dialog và khôi phục khi đóng.
- [ ] Hỗ trợ bàn phím và screen reader phù hợp.
- [ ] Nội dung dialog cuộn được trên màn hình thấp.
- [ ] Bàn phím ảo không che trường nhập hoặc nút submit.
- [ ] Không có nhiều modal chồng nhau ngoài chủ đích.

### SEO và kiểm thử

- [ ] HTML/DOM chứa nội dung chính và nội dung không phụ thuộc vào click đóng overlay.
- [ ] Crawler không nhận challenge hoặc spinner thay cho nội dung công khai.
- [ ] Canonical, robots, title và structured data nhất quán.
- [ ] Kiểm tra trên nhiều viewport, orientation và trạng thái consent.
- [ ] Đo LCP, INP, CLS và hành vi theo trạng thái overlay.
- [ ] Theo dõi nguồn traffic tìm kiếm, tỷ lệ đóng/thoát và hoàn thành CTA.
- [ ] Không dùng user-agent detection để cung cấp nội dung khác cho crawler.

## Kết luận

Quảng cáo phủ, consent overlay và hộp thoại có thể phục vụ mục tiêu kinh doanh, quyền riêng tư hoặc chức năng, nhưng cần được đánh giá theo mức độ che nội dung và khả năng thao tác thực tế trên mobile. Phân biệt đúng loại overlay, kiểm tra thời điểm xuất hiện, tỷ lệ viewport bị che, nút đóng, focus, cuộn và consent state. Ưu tiên để nội dung công khai dễ tiếp cận, cung cấp lựa chọn consent minh bạch, tránh quảng cáo che CTA và bảo đảm modal hỗ trợ bàn phím/trình đọc màn hình. Kết hợp kiểm tra HTML/rendered DOM, Search Console, Core Web Vitals và dữ liệu hành vi để xác định tác động thực tế thay vì chỉ dựa vào việc crawler có thể đọc HTML.
