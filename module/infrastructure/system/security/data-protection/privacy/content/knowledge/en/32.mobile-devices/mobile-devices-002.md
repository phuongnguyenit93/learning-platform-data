# Vị trí, camera, microphone và danh bạ: bảo vệ quyền riêng tư trên ứng dụng di động

> **Chương:** Ứng dụng di động và thiết bị  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và thực hiện quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **vị trí, hình ảnh/video từ camera, âm thanh từ microphone và danh bạ** là các nguồn dữ liệu cần được bảo vệ đặc biệt trong ứng dụng di động.
2. Phân biệt **quyền do hệ điều hành cấp (OS permission)** với mục đích xử lý, thông báo quyền riêng tư, lựa chọn hợp lệ của người dùng và nghĩa vụ của tổ chức đối với dữ liệu đã thu thập.
3. Thiết kế yêu cầu quyền **đúng thời điểm, đúng phạm vi và có phương án thay thế** khi người dùng từ chối hoặc chỉ cho phép một phần.
4. Lựa chọn cách thu thập ít dữ liệu hơn, như vị trí gần đúng, bộ chọn ảnh, bộ chọn liên hệ hoặc xử lý âm thanh trên thiết bị khi thích hợp.
5. Nhận diện đường rò rỉ qua SDK, metadata, log, cache, sao lưu và đối tác nhận dữ liệu; xây dựng kế hoạch lưu giữ, xóa và kiểm thử.
6. Áp dụng **Privacy by Design** vào sản phẩm thực tế và đánh giá tác động quyền riêng tư cho chức năng di động.

## 2. Vì sao bốn loại dữ liệu này cần được quản lý chặt chẽ?

Một ứng dụng di động có thể tiếp cận cảm biến và các tập dữ liệu phản ánh rất nhiều về đời sống của người dùng. Dữ liệu đôi khi liên quan đến **người khác**: người có mặt trong ảnh, người nói trong một bản ghi âm hoặc người được lưu trong danh bạ. Chỉ hỏi quyền của người cầm điện thoại chưa giải quyết được mọi vấn đề quyền riêng tư.

| Nguồn dữ liệu | Có thể tiết lộ gì? | Ví dụ rủi ro |
|---|---|---|
| **Vị trí** | Nơi ở, cơ quan, thói quen di chuyển, địa điểm nhạy cảm, thời gian gặp gỡ | Theo dõi hành trình chính xác trong thời gian dài dù tính năng chỉ cần tìm cửa hàng gần đây |
| **Camera / hình ảnh** | Khuôn mặt, giấy tờ, địa chỉ, thông tin trên màn hình, người ở hậu cảnh; metadata EXIF | Ảnh biên nhận còn tọa độ hoặc lộ tài liệu ở phía sau |
| **Microphone / âm thanh** | Giọng nói, nội dung trao đổi, tiếng nền, người tham gia, tín hiệu có thể dùng suy đoán | Ghi âm tiếp sau khi người dùng tưởng đã dừng, hoặc gửi file âm thanh thô đến bên thứ ba |
| **Danh bạ** | Tên, số điện thoại, email, quan hệ xã hội và thông tin của bên thứ ba | Tải toàn bộ danh bạ lên máy chủ chỉ để người dùng chọn một người nhận lời mời |

Bốn dữ liệu trên không đồng nhất về độ nhạy trong mọi trường hợp. **Mục đích, độ chi tiết, thời gian, ngữ cảnh, người nhận và khả năng liên kết** quyết định mức độ rủi ro. Một vị trí gần đúng để hiển thị dự báo thời tiết có thể cần xử lý khác với chuỗi tọa độ chính xác thu liên tục. Một ảnh phong cảnh cũng khác với ảnh hộ chiếu.

### 2.1. Quyền truy cập của hệ điều hành chưa phải toàn bộ việc quản trị quyền riêng tư

Cần tách ba lớp:

1. **Quyền kỹ thuật:** Android/iOS cho phép ứng dụng sử dụng API, cảm biến hoặc dữ liệu nào, trong phạm vi nào và vào thời điểm nào.
2. **Mục đích và căn cứ xử lý:** Tổ chức vì sao thu thập, dùng, chia sẻ và lưu dữ liệu; có cần sự đồng ý hay cơ sở pháp lý nào khác theo quy định áp dụng?
3. **Kiểm soát sau thu thập:** Dữ liệu được truyền cho ai, giữ bao lâu, ai có thể xem, có thể rút lại quyền/đổi lựa chọn và yêu cầu thực hiện quyền dữ liệu như thế nào?

Ví dụ, một người nhấn **“Cho phép truy cập vị trí khi dùng ứng dụng”** không tự động cho phép doanh nghiệp chia sẻ lịch sử di chuyển cho mục đích quảng cáo. Cũng vậy, việc thu hồi quyền camera ở Settings không tự xóa những bức ảnh đã tải lên máy chủ trước đó. Mỗi lớp cần thiết kế và kiểm thử riêng.

## 3. Nguyên tắc Privacy by Design cho dữ liệu cảm biến

Trước khi viết mã gọi API nhạy cảm, hãy trả lời:

- **Mục đích cụ thể:** Chức năng nào sẽ dùng dữ liệu? Người dùng có thể hiểu và dự đoán được không?
- **Tính cần thiết:** Có cách ít xâm phạm hơn để đạt cùng mục tiêu không?
- **Mức tối thiểu:** Cần một vị trí hay cả hành trình; một ảnh được chọn hay toàn thư viện; một liên hệ hay toàn danh bạ?
- **Thời điểm:** Chỉ thu khi người dùng thực hiện thao tác hay liên tục trong nền?
- **Nơi xử lý:** Có thể xử lý trên thiết bị, chỉ gửi kết quả hoặc phiên bản đã giảm chi tiết không?
- **Người nhận:** Có SDK phân tích, nhà cung cấp AI, bản đồ, nhận dạng giọng nói hoặc đối tác khác nhận dữ liệu không?
- **Thời hạn và xóa:** Cần giữ trong bao lâu, ai có quyền xóa, có bản sao, cache, bản sao lưu và file xuất không?
- **Quyền và minh bạch:** Nội dung giải thích và khả năng thay đổi lựa chọn có nhất quán với hành vi thực tế không?

### 3.1. Lựa chọn mức thu thập thấp nhất trước

| Nhu cầu của người dùng | Phương án dễ thu thập quá mức | Phương án nên cân nhắc trước |
|---|---|---|
| Xem cửa hàng gần mình | Theo dõi GPS chính xác mọi lúc | Người dùng chọn khu vực hoặc lấy **một vị trí gần đúng** khi họ bấm “Tìm gần đây” |
| Gửi ảnh hóa đơn | Đọc toàn bộ thư viện ảnh | Dùng **bộ chọn ảnh của hệ thống**, chỉ nhận ảnh người dùng chọn |
| Gửi ghi chú giọng nói | Microphone hoạt động liên tục trong nền | Ghi âm khi người dùng bấm bắt đầu, có hiển thị trạng thái và nút dừng |
| Mời một người bạn | Đồng bộ toàn bộ danh bạ lên server | Dùng **bộ chọn liên hệ**, nhập thủ công hoặc chia sẻ qua cơ chế của hệ điều hành |
| Xác minh đủ điều kiện tuổi | Lưu ảnh giấy tờ, ngày sinh đầy đủ | Cân nhắc xử lý xác minh rồi chỉ giữ **kết quả đủ điều kiện**, nếu quy trình cho phép |

Các phương án này là gợi ý thiết kế. Cần xem xét yêu cầu sản phẩm, khả năng hỗ trợ của phiên bản hệ điều hành và nghĩa vụ pháp lý trước khi chọn cách triển khai.

## 4. Dữ liệu vị trí: chính xác đến đâu, thường xuyên đến đâu?

Nguồn vị trí không chỉ là GPS: ứng dụng và nhà cung cấp vị trí có thể dựa trên Wi-Fi, mạng di động, Bluetooth, địa chỉ IP hoặc kết hợp các nguồn. Độ chính xác thực tế phụ thuộc thiết bị, môi trường, cài đặt và quyền được cấp.

### 4.1. Các cấp sử dụng vị trí

| Mức truy cập | Ví dụ tác vụ | Câu hỏi riêng tư |
|---|---|---|
| **Không dùng vị trí thiết bị** | Nhập quận/thành phố, chọn trên bản đồ | Có cần xin quyền vị trí không? Thường là không. |
| **Vị trí gần đúng / khu vực** | Xem dịch vụ trong thành phố, nội dung địa phương | Cần lưu tọa độ gốc hay chỉ mã khu vực? |
| **Vị trí chính xác tại một thời điểm** | Điều hướng hoặc gọi xe theo điểm đón | Có thật sự cần lưu lâu sau khi hoàn tất tác vụ? |
| **Cập nhật vị trí khi sử dụng** | Hiển thị tiến trình điều hướng đang diễn ra | Tần suất, độ chính xác và thời gian hoạt động được kiểm soát thế nào? |
| **Vị trí trong nền** | Theo dõi hành trình do người dùng chủ động bật | Có lý do rõ ràng, thông báo dễ hiểu và cơ chế dừng không? |

**Đừng bắt đầu bằng quyền rộng nhất.** Trên các phiên bản Android/iOS hiện đại, người dùng có thể được cung cấp lựa chọn vị trí gần đúng/chính xác, quyền dùng một lần, trong khi sử dụng hoặc phạm vi lâu dài; chi tiết khác nhau theo nền tảng và phiên bản. Ứng dụng cần đọc trạng thái quyền thực tế và hoạt động đúng khi chỉ nhận được vị trí gần đúng.

### 4.2. Phòng tránh việc theo dõi ngoài ý muốn

- Xin vị trí **khi người dùng gọi tính năng có liên quan**, tránh hỏi ngay màn hình chào mừng nếu chưa cần.
- Ưu tiên lấy một lần cho tác vụ một lần. Nếu cần cập nhật, đặt **chu kỳ, độ chính xác và điều kiện dừng** theo nhu cầu.
- Không ghi tọa độ chi tiết vào log, sự kiện analytics, URL hoặc message lỗi.
- Không gửi vị trí chính xác cho mọi SDK mặc định; truyền mã khu vực hoặc kết quả đã khái quát nếu đủ.
- Khi đi vào nền, dừng cập nhật nếu chức năng không đòi hỏi nền; nếu có dùng nền, phải tuân thủ yêu cầu kỹ thuật và công bố của nền tảng.
- Khi người dùng từ chối vị trí, cho nhập địa điểm hoặc chọn điểm trên bản đồ nếu chức năng cho phép.
- Không suy ra quyền theo vị trí từ việc ứng dụng **đang chạy ở foreground**; phải kiểm tra quyền thực tế và mục đích cụ thể.

### 4.3. Tọa độ đơn lẻ và chuỗi vị trí khác nhau

Một chuỗi điểm `(kinh độ, vĩ độ, thời gian)` có thể tiết lộ tuyến đi lại, giờ về nhà, nơi làm việc hoặc điểm dừng nhạy cảm. Ngay cả khi xóa tên tài khoản, tổ hợp địa điểm và thời điểm vẫn có thể cho phép liên kết tới cá nhân.

Nếu nghiệp vụ chỉ cần **khu vực giao hàng** hoặc **nhóm khoảng cách**, hãy chuyển tọa độ sang khu vực trên thiết bị khi hợp lý và chỉ gửi kết quả cần thiết. Cách làm thô tọa độ không tự động biến dữ liệu thành ẩn danh; cần đánh giá tổ hợp với lịch sử, thời gian và dữ liệu phụ trợ.

## 5. Camera và hình ảnh: chọn đúng tài nguyên cần sử dụng

Quyền camera thường được dùng để quét QR, chụp biên nhận, xác minh giấy tờ hoặc quay video. Tuy nhiên, **camera trực tiếp** và **chọn ảnh có sẵn** là hai nhu cầu khác nhau.

### 5.1. Cần chụp mới hay chỉ chọn ảnh?

- Nếu người dùng chỉ cần **đính kèm một ảnh đã có**, ưu tiên bộ chọn ảnh do hệ điều hành cung cấp, nơi người dùng chọn tài nguyên cụ thể. Không yêu cầu quyền đọc toàn bộ thư viện nếu nền tảng và tác vụ không cần.
- Nếu cần **chụp mới**, cân nhắc dùng camera của hệ thống qua luồng phù hợp; một số luồng chỉ cần người dùng thao tác trong ứng dụng camera hệ thống mà không đòi hỏi ứng dụng nhận quyền camera trực tiếp. Yêu cầu thực tế phụ thuộc API.
- Nếu ứng dụng cần **xử lý khung hình trực tiếp**, chẳng hạn quét QR trong giao diện của chính ứng dụng, quyền camera có thể cần thiết. Chỉ kích hoạt trong bước người dùng đã chọn.

Các hệ điều hành và phiên bản có cơ chế cấp quyền ảnh giới hạn hoặc bộ chọn ảnh riêng. Hãy kiểm tra API và hành vi theo phiên bản mục tiêu; **không mặc định người dùng phải cấp quyền toàn bộ album** để đính kèm một tệp.

### 5.2. Dữ liệu nhạy cảm có thể nằm ngoài vùng người dùng chú ý

Ảnh có thể chứa:

- Mặt người, biển số xe, địa chỉ, giấy tờ, màn hình máy tính và người đứng phía sau.
- Văn bản OCR trích từ ảnh: tên, số tài khoản, hóa đơn, bệnh án hoặc mã vận đơn.
- **Metadata** như EXIF: thời gian chụp, thông tin thiết bị và đôi khi tọa độ vị trí.
- Ảnh thu nhỏ, bản xem trước, ảnh trung gian hoặc bản copy đã nén còn tồn tại trong cache.

Nếu ảnh được đưa lên server để OCR, hãy đánh giá liệu **chỉ kết quả trích xuất cần thiết** có thể được giữ lại sau xử lý hay không; xóa ảnh gốc, file tạm và bản sao theo chính sách phù hợp. Không cho rằng việc đổi tên tệp hoặc giảm độ phân giải đã loại bỏ metadata và thông tin nhận diện.

### 5.3. Khi camera có quay video

Video có thể đồng thời ghi **hình ảnh và âm thanh**. Phải đánh giá quyền và mục đích microphone nếu có âm thanh; hiển thị rõ trạng thái ghi, cách dừng và đối tượng có thể xuất hiện. Không lặng lẽ quay video có tiếng chỉ vì người dùng đã cấp quyền camera.

## 6. Microphone và âm thanh: bảo vệ cả người nói và người ở gần

Microphone có thể phục vụ ghi chú giọng nói, nhập liệu bằng giọng nói, cuộc gọi, nhận diện lệnh hoặc chuyển giọng nói thành văn bản. Âm thanh thô chứa nhiều thông tin hơn văn bản kết quả, chẳng hạn giọng nói, tiếng nền và người thứ ba.

### 6.1. Thiết kế tương tác có thể dự đoán được

Một luồng ghi âm hợp lý thường có:

1. Người dùng bấm **“Bắt đầu ghi âm”** sau khi đã biết mục đích.
2. Ứng dụng kiểm tra và yêu cầu quyền microphone khi thực sự cần.
3. Màn hình hiển thị **đang ghi âm**, thời lượng và nút **“Dừng”/“Hủy”** rõ ràng.
4. Ứng dụng dừng thu âm đúng theo thao tác, thay đổi trạng thái và chính sách chạy nền.
5. Người dùng được xem/nghe lại, xóa hoặc xác nhận gửi, tùy mục đích.
6. File và dữ liệu phát sinh được lưu, truyền và xóa theo giới hạn đã xác định.

Đèn hoặc chỉ báo microphone của hệ điều hành là **tín hiệu bổ trợ**, không thay thế việc giải thích rõ trong giao diện ứng dụng. Khi người dùng từ chối quyền, chức năng có thể chuyển sang nhập văn bản hoặc phương án khác thay vì khóa toàn bộ ứng dụng.

### 6.2. Gửi âm thanh ra ngoài thiết bị cần một quyết định riêng

Nếu mục đích chỉ cần câu chữ được nhận diện, hãy cân nhắc xử lý trên thiết bị khi công nghệ và chất lượng cho phép; nếu dùng dịch vụ đám mây thì cần:

- Thông báo rõ **dữ liệu nào sẽ được gửi và tới bên nhận nào**.
- Xác định phương án tối thiểu hóa: gửi âm thanh thô, đoạn âm thanh hay văn bản kết quả.
- Kiểm soát quyền truy cập file ghi âm, bản chép lời, dữ liệu dùng để cải thiện mô hình và nhật ký kỹ thuật.
- Đặt thời hạn lưu và cơ chế xóa cho cả âm thanh lẫn bản chép lời.
- Đánh giá người thứ ba có thể xuất hiện trong âm thanh, đặc biệt ở môi trường công sở hoặc công cộng.

Không suy ra “được người dùng cấp quyền microphone” đồng nghĩa “được lưu giọng nói vô hạn để huấn luyện mô hình”.

### 6.3. Cẩn trọng với ghi âm nền

Thu âm tiếp tục khi màn hình tắt hoặc ứng dụng vào nền có thể gây bất ngờ và có yêu cầu kỹ thuật, chính sách nền tảng riêng. Chỉ triển khai khi là chức năng cốt lõi, người dùng hiểu rõ, có trạng thái hoạt động dễ nhận biết và có cơ chế dừng. Quyền đã từng được cấp không phải giấy phép thu âm liên tục.

## 7. Danh bạ: một lựa chọn của người dùng có thể tiết lộ dữ liệu của nhiều người

Danh bạ là một tập hợp quan hệ xã hội: số điện thoại, email, tên, biệt danh, ảnh, tên cơ quan, địa chỉ hoặc ghi chú. Người sở hữu điện thoại có thể đã lưu thông tin của nhiều cá nhân **không trực tiếp sử dụng ứng dụng**.

### 7.1. Từ một người nhận lời mời đến toàn bộ danh bạ là bước nhảy lớn

Giả sử chức năng “Gửi lời mời” chỉ cần một người nhận. Nếu ứng dụng yêu cầu truy cập toàn bộ danh bạ để tìm người, nó đã mở rộng phạm vi xử lý vượt nhu cầu ban đầu.

Ưu tiên theo thứ tự phù hợp:

1. **Nhập thủ công** số điện thoại/email khi đơn giản và không làm giảm trải nghiệm đáng kể.
2. **Bộ chọn liên hệ của hệ thống** để người dùng chủ động chọn một hoặc vài liên hệ; ứng dụng chỉ nhận dữ liệu được chọn theo hành vi API.
3. **Cơ chế chia sẻ của hệ điều hành** để người dùng tự gửi lời mời qua ứng dụng họ chọn.
4. Chỉ cân nhắc truy cập danh bạ rộng hơn nếu chức năng thật sự cần, có giải thích minh bạch, kiểm soát dữ liệu ở nơi nhận và thời hạn rõ ràng.

Một số nền tảng có cơ chế cấp quyền liên hệ giới hạn hoặc giao diện chọn từng liên hệ, tùy phiên bản. Ứng dụng cần hỗ trợ trạng thái đó thay vì coi nó là lỗi và yêu cầu quyền rộng hơn.

### 7.2. “Băm số điện thoại rồi tải lên” có thể vẫn tiết lộ danh tính

Số điện thoại hoặc email có cấu trúc và tập giá trị tương đối dễ đoán; băm trực tiếp bằng SHA-256 không bảo đảm ẩn danh. Dịch vụ có danh sách ứng viên có thể băm đối chiếu; mã băm ổn định còn liên kết dữ liệu qua nhiều lần đồng bộ.

Nếu cần tìm người quen cũng sử dụng dịch vụ, phải đánh giá giải pháp **đối sánh bảo vệ quyền riêng tư**, dữ liệu có thể suy ra từ kết quả, giới hạn truy vấn, khóa/bí mật, vai trò các bên và lựa chọn từ chối. Không trình bày việc băm đơn giản là giải pháp đủ để tự do đồng bộ tất cả danh bạ.

### 7.3. Kiểm soát cập nhật và xóa

Nếu danh bạ được đồng bộ, dữ liệu có thể thay đổi theo thời gian; cần xem xét hành vi khi:

- Người dùng xóa một liên hệ khỏi điện thoại.
- Người dùng thu hồi quyền hoặc ngắt đồng bộ.
- Người dùng yêu cầu xóa tài khoản hoặc dữ liệu liên quan.
- Người dùng không còn muốn ứng dụng gợi ý danh sách người quen.
- Danh bạ chứa thông tin của người không phải khách hàng.

Không coi việc thu hồi quyền đọc danh bạ trên điện thoại là bằng chứng dữ liệu đã đồng bộ ở backend được xóa. Quy trình xóa phải bao quát nơi nhận và dữ liệu phái sinh trong phạm vi nghĩa vụ áp dụng.

## 8. Yêu cầu quyền đúng thời điểm và xử lý từ chối

Một luồng tốt kết nối quyền với hành động mà người dùng **vừa chủ động chọn**. Yêu cầu tất cả quyền ngay khi mở ứng dụng thường làm người dùng khó hiểu vì chưa có ngữ cảnh.

### 8.1. Quy trình đề xuất

~~~mermaid
flowchart TD
    A["Người dùng chọn tính năng"] --> B{"Có phương án ít dữ liệu hơn?"}
    B -->|Có và đủ mục đích| C["Dùng nhập tay, picker hoặc xử lý tại chỗ"]
    B -->|Cần cảm biến hoặc dữ liệu được bảo vệ| D["Giải thích mục đích và dữ liệu tối thiểu"]
    D --> E{"Trạng thái quyền hệ điều hành?"}
    E -->|Đã cấp phù hợp| F["Thực hiện đúng phạm vi và thời lượng"]
    E -->|Chưa quyết định| G["Yêu cầu quyền theo API hệ điều hành"]
    G --> H{"Người dùng chọn"}
    H -->|Đồng ý đủ phạm vi| F
    H -->|Đồng ý giới hạn| I["Giảm độ chính xác / giới hạn tài nguyên"]
    H -->|Từ chối| J["Phương án thay thế hoặc giải thích tính năng bị hạn chế"]
    E -->|Đã từ chối hoặc bị thu hồi| J
    I --> F
    C --> K["Chỉ xử lý kết quả cần thiết"]
    F --> K
    K --> L["Bảo vệ khi truyền/lưu, dừng thu thập và xóa theo chính sách"]
~~~

Đây là sơ đồ nguyên tắc; trạng thái và tên lựa chọn cụ thể khác nhau theo hệ điều hành, API và phiên bản.

### 8.2. Nguyên tắc trải nghiệm người dùng

- **Giải thích trước, hỏi sau:** Dùng lời nói gắn với tác vụ: “Cho phép dùng vị trí khi tìm cửa hàng gần bạn”, thay vì “Ứng dụng cần mọi quyền để hoạt động”.
- **Đúng lúc:** Hỏi camera khi người dùng vào chức năng quét QR; hỏi microphone khi họ chuẩn bị ghi âm.
- **Từ chối vẫn có đường đi:** Nhập địa chỉ thủ công, tải tệp, gõ văn bản hoặc nhập liên hệ.
- **Không ép buộc không cần thiết:** Không khóa toàn bộ ứng dụng vì người dùng từ chối một quyền không thiết yếu.
- **Không hỏi lặp gây phiền:** Nếu người dùng đã từ chối nhiều lần hoặc hệ điều hành không hiển thị lời nhắc tiếp, chỉ dẫn họ đến Settings khi họ tự muốn bật tính năng.
- **Không biến quyền một lần thành kỳ vọng quyền mãi mãi:** Kiểm tra trạng thái mỗi khi thực hiện chức năng nhạy cảm và xử lý khi quyền thay đổi.
- **Không dùng màn hình giả giống hệ điều hành** để gây nhầm lẫn; hộp thoại hệ điều hành vẫn là nơi người dùng đưa ra quyết định cấp quyền kỹ thuật.

### 8.3. Quyền giới hạn là trạng thái hợp lệ

Ví dụ, người dùng chỉ cấp **vị trí gần đúng** cho chức năng cần vị trí. Ứng dụng nên vẫn cung cấp danh sách cửa hàng trong vùng rộng và chỉ giải thích nếu một bước cụ thể thật sự yêu cầu độ chính xác cao hơn. Tương tự, khi người dùng chỉ chọn một ảnh hoặc một liên hệ, ứng dụng cần xử lý đúng tài nguyên đó.

**Chú ý:** Quyền có thể bị tự động thu hồi hoặc giới hạn theo chính sách nền tảng; hành vi không đồng nhất giữa các phiên bản. Thiết kế không được dựa vào giả định “đã được cấp một lần thì luôn có”.

## 9. Mẫu triển khai trung lập nền tảng: thu dữ liệu đúng mục đích

Đoạn TypeScript sau là **mã giả minh họa kiến trúc** với adapter trừu tượng. Nó không phải API có thể gọi trực tiếp trên Android/iOS.

~~~ts
type LocationPermission = "granted_approximate" | "granted_precise" | "denied";

type AreaResult = { cityCode: string; nearbyStoreIds: string[] };

interface LocationPlatformAdapter {
  requestForegroundLocation(): Promise<LocationPermission>;
  getCurrentLocation(): Promise<{ latitude: number; longitude: number }>;
}

interface NearbyStoreService {
  // Thiết kế này chỉ chuyển mã vùng; không gửi tọa độ thô.
  findByArea(cityCode: string): Promise<string[]>;
}

interface LocalAreaResolver {
  toCityCode(lat: number, lon: number): string;
}

async function findNearbyStores(
  platform: LocationPlatformAdapter,
  resolver: LocalAreaResolver,
  stores: NearbyStoreService,
  openManualCityPicker: () => Promise<AreaResult>
): Promise<AreaResult> {
  // Chỉ gọi sau khi người dùng chủ động bấm "Tìm cửa hàng gần tôi"
  // và đã được giải thích mục đích dùng vị trí.
  const permission = await platform.requestForegroundLocation();

  if (permission === "denied") {
    return openManualCityPicker();
  }

  const position = await platform.getCurrentLocation();
  const cityCode = resolver.toCityCode(
    position.latitude,
    position.longitude
  );

  // Không log hoặc đưa lat/lon vào analytics; chỉ sử dụng kết quả cần thiết.
  const nearbyStoreIds = await stores.findByArea(cityCode);
  return { cityCode, nearbyStoreIds };
}
~~~

Các giới hạn cần hiểu:

- `getCurrentLocation()` có thể trả vị trí lỗi thời, không chính xác, hoặc thất bại dù quyền đã cấp; ứng dụng phải xử lý lỗi và timeout.
- `toCityCode()` vẫn là phép xử lý vị trí; mã thành phố có thể là dữ liệu cá nhân khi kết hợp với tài khoản hoặc thời gian.
- Ứng dụng cần tránh giữ `position` trong state lâu hơn cần thiết, cache, analytics hoặc log.
- Nếu chức năng yêu cầu tọa độ chính xác để điều hướng, phương án sử dụng khác và phải giải thích nhu cầu chính xác đó.
- Quyền hệ điều hành và căn cứ xử lý/đồng ý theo quy định pháp luật cần được đánh giá độc lập.

Trong thiết kế thật, nên dùng API chính thức của nền tảng, xử lý quyền một lần/quyền giới hạn, kiểm tra trạng thái khi quay lại app và làm rõ luồng lỗi mạng, pin yếu, chế độ máy bay.

## 10. Nguy cơ rò rỉ ngoài màn hình xin quyền

Hộp thoại hệ điều hành chỉ kiểm soát một phần đường truy cập cảm biến. Sau khi có dữ liệu, ứng dụng có thể làm lộ chúng ở nhiều nơi:

| Vị trí | Ví dụ sai sót | Cách giảm rủi ro |
|---|---|---|
| **Analytics/SDK** | Mặc định gắn tọa độ, tên liên hệ, transcript vào mọi sự kiện | Chỉ gửi sự kiện và thuộc tính đã kiểm kê; kiểm tra SDK trước phát hành |
| **Log/crash report** | Log latitude/longitude, đường dẫn ảnh, nội dung micro hoặc toàn bộ đối tượng liên hệ | Allowlist field, loại giá trị nhạy cảm từ source; kiểm tra SDK crash |
| **Upload/đám mây** | Ảnh gốc còn EXIF và ảnh hưởng của người ở hậu cảnh | Chỉ tải tài nguyên cần thiết; loại metadata thừa khi phù hợp; truyền an toàn |
| **Bộ nhớ đệm** | File âm thanh thô hoặc ảnh giấy tờ còn trong thư mục tạm sau khi hoàn tất | Xóa file tạm, áp dụng cơ chế dọn dẹp, hạn chế sao lưu |
| **Cơ sở dữ liệu thiết bị** | Lưu danh bạ hoặc lịch sử vị trí dài hạn không cần thiết | Giảm trường, thời gian lưu và quyền đọc; dùng bảo vệ lưu trữ phù hợp |
| **Thông báo/clipboard** | Nội dung transcript hoặc địa chỉ chi tiết xuất hiện trên màn hình khóa | Tối thiểu hóa nội dung thông báo; kiểm soát chia sẻ/sao chép |
| **Ảnh chụp màn hình** | Hiển thị ảnh giấy tờ hay danh sách liên hệ trong khu vực công cộng | Chỉ hiển thị đúng mục đích; cân nhắc kiểm soát hiển thị theo rủi ro |
| **Liên kết sâu và URL** | Tọa độ chính xác hoặc nội dung nhạy cảm nằm trên URL có thể bị log | Tránh truyền dữ liệu nhạy cảm qua query; dùng định danh ngắn hạn khi phù hợp |
| **Bên thứ ba** | SDK bản đồ hoặc nhận dạng giọng nói nhận nhiều dữ liệu hơn cần thiết | Kiểm kê bên nhận, mục đích, hợp đồng, kiểm soát chia sẻ và lưu giữ |
| **Bản sao lưu/bản xuất** | Đã xóa khỏi UI nhưng còn bản sao ở backup hoặc công cụ hỗ trợ | Thiết kế vòng đời xóa, ghi rõ giới hạn và kiểm tra việc thực thi |

Việc dùng TLS và mã hóa khi lưu trữ là quan trọng nhưng **không thay thế tối thiểu hóa dữ liệu**. Một bên nhận có quyền giải mã vẫn có thể có quá nhiều thông tin nếu thiết kế chia sẻ không đúng mục đích.

## 11. Quyền của chủ thể dữ liệu và dữ liệu của người thứ ba

Quyền truy cập hệ điều hành và các quyền đối với **dữ liệu cá nhân đã xử lý** hoạt động ở những lớp khác nhau.

Ví dụ:

- Người dùng thu hồi quyền vị trí: ứng dụng phải ngừng các thao tác không còn được cho phép trong phạm vi quyền; dữ liệu đã lưu cần xem xét theo chính sách lưu giữ, quyền xóa và cơ sở xử lý áp dụng.
- Người dùng xóa bản ghi âm: cần xác định bản gốc, transcript, bản sao phục vụ xử lý và dữ liệu đã gửi tới nhà cung cấp.
- Người dùng gỡ một ảnh: cần kiểm tra thumbnail, bản OCR, bản cache và ảnh gốc đã gửi cho hệ thống xử lý.
- Người dùng ngắt đồng bộ danh bạ: cần xác định dữ liệu của các liên hệ đã đưa lên server và điều kiện xóa hoặc giới hạn xử lý.

Cần có giao diện hoặc quy trình giúp người dùng **biết dữ liệu đang được sử dụng để làm gì**, quản lý tính năng, xem/cập nhật dữ liệu phù hợp và thực hiện quyền theo luật áp dụng. Không hứa xóa ngay mọi bản sao nếu hệ thống chưa thể thực hiện hoặc có nghĩa vụ lưu giữ khác; phải mô tả thực tế một cách minh bạch.

Dữ liệu của người khác trong ảnh, âm thanh hoặc danh bạ cần được đánh giá riêng theo ngữ cảnh. Việc chủ điện thoại cấp quyền đọc danh bạ **không tự động đồng nghĩa mọi liên hệ đã đồng ý nhận quảng cáo**.

## 12. Áp dụng nguyên tắc tối thiểu hóa theo từng giai đoạn

| Giai đoạn | Vị trí | Camera/hình ảnh | Microphone/âm thanh | Danh bạ |
|---|---|---|---|---|
| **Xác định mục đích** | Tìm địa điểm, điều hướng hay theo dõi hành trình? | Quét QR, OCR hay lưu ảnh? | Ghi chú, gọi điện hay chuyển giọng nói? | Chọn một liên hệ hay tìm người quen? |
| **Thu thập** | Ưu tiên nhập tay/gần đúng/lấy một lần | Ưu tiên picker hoặc chụp đúng một tài nguyên | Chỉ bắt đầu khi có thao tác rõ ràng | Ưu tiên picker thay vì đọc toàn bộ |
| **Xử lý** | Chuyển thành khu vực hoặc khoảng cách khi đủ | OCR/che chi tiết thừa trên thiết bị nếu có thể | Xử lý tại chỗ hoặc gửi đoạn cần thiết | Chỉ dùng trường được chọn cho tác vụ |
| **Chia sẻ** | Hạn chế đối tác có tọa độ chính xác | Loại metadata thừa trước khi gửi nếu phù hợp | Kiểm soát nhà cung cấp nhận dạng giọng nói | Không tự động upload sổ liên hệ |
| **Lưu giữ** | Không giữ lịch sử nếu không cần | Xóa file gốc/cache đúng chính sách | Đặt hạn cho âm thanh và bản chép | Giới hạn lưu người nhận và mục đích |
| **Xóa / quyền người dùng** | Xử lý lịch sử và bản sao ở server | Xử lý ảnh, metadata, OCR, bản sao | Xử lý âm thanh, transcript, nhà cung cấp | Xử lý dữ liệu đồng bộ và đối tác |
| **Đánh giá lại** | Khi thêm background tracking | Khi thêm AI/OCR hay lưu video | Khi đổi dịch vụ transcription | Khi chuyển sang đồng bộ toàn bộ |

Một thay đổi tưởng nhỏ, như chuyển từ chọn một liên hệ sang “đồng bộ danh bạ để gợi ý bạn bè”, có thể thay đổi lớn về đối tượng dữ liệu, quy mô và rủi ro. Đây là thời điểm cần đánh giá quyền riêng tư lại, không chỉ xin thêm một quyền từ hệ điều hành.

## 13. Tình huống thiết kế: ứng dụng giao hàng

Ứng dụng giao hàng giả định có các chức năng:

- **Tìm điểm nhận hàng gần tôi** bằng vị trí.
- **Chụp ảnh biên nhận** để xác nhận đơn.
- **Gửi ghi chú bằng giọng nói** cho nhân viên hỗ trợ.
- **Chọn một người nhận hàng** từ danh bạ.

### 13.1. Thiết kế ban đầu có rủi ro

Ứng dụng yêu cầu vị trí chính xác “luôn cho phép”, camera, microphone và toàn bộ danh bạ ngay lần mở đầu; sau đó gửi ảnh gốc có EXIF, âm thanh thô và toàn bộ liên hệ lên server để “thuận tiện”. Log ghi tọa độ và số điện thoại của người nhận.

Rủi ro gồm thu thập quá mức, xử lý thông tin người không sử dụng dịch vụ, không có điểm dừng rõ ràng, khó đáp ứng yêu cầu xóa và lộ thông tin qua nhật ký.

### 13.2. Thiết kế đề xuất

1. Khi mở ứng dụng lần đầu, chỉ giới thiệu chức năng, không yêu cầu bốn quyền chưa cần.
2. Khi người dùng bấm **“Tìm điểm gần tôi”**, cho lựa chọn nhập địa điểm hoặc vị trí gần đúng; chỉ xin quyền chính xác khi một tác vụ cụ thể thật sự cần.
3. Khi người dùng bấm **“Thêm biên nhận”**, cho chọn ảnh bằng picker hoặc chụp mới; chỉ xử lý tài nguyên được chọn, giảm metadata và xóa tệp tạm sau bước xử lý phù hợp.
4. Khi người dùng bấm **“Gửi ghi chú giọng nói”**, giải thích thu âm và nơi xử lý; hiển thị nút ghi/dừng, xem lại và xóa.
5. Khi người dùng bấm **“Chọn người nhận”**, dùng bộ chọn liên hệ và chỉ lấy trường cần thiết của liên hệ được chọn; có phương án nhập thủ công.
6. Tránh đưa vị trí, ảnh, âm thanh hoặc danh bạ vào log/analytics mặc định; chỉ chia sẻ với nhà cung cấp phục vụ đúng mục đích.
7. Trong phần quyền riêng tư, cho xem trạng thái tính năng và cung cấp quy trình thực hiện quyền, xử lý yêu cầu xóa theo chính sách.

### 13.3. Tiêu chí chấp nhận

**Vị trí:** Người dùng từ chối hoặc chỉ cấp gần đúng vẫn có thể tìm điểm nhận hàng ở mức phù hợp. Không phát sinh cập nhật nền nếu chức năng chỉ cần tìm một lần.

**Camera/ảnh:** Chọn một ảnh không khiến ứng dụng đọc toàn bộ thư viện. Dữ liệu EXIF và file tạm được xử lý theo chính sách.

**Microphone:** Không thu âm trước thao tác bắt đầu, trạng thái đang thu rõ ràng; dừng và hủy có hiệu lực.

**Danh bạ:** Không tải toàn bộ danh bạ lên server khi người dùng chỉ chọn một người nhận. Dữ liệu liên hệ khác không nằm trong request.

**Vòng đời:** Nhật ký và SDK chỉ chứa field được phê duyệt; dữ liệu có thể được xử lý theo thời hạn lưu, yêu cầu xóa và phạm vi chia sẻ.

## 14. Kiểm thử quyền và luồng dữ liệu trên Android/iOS

Kiểm thử không chỉ là nhìn hộp thoại có xuất hiện. Phải đối chiếu **quyền, hành vi API, dữ liệu tạo ra, request mạng và lưu trữ**.

### 14.1. Ma trận trạng thái bắt buộc

| Trạng thái/kịch bản | Điều cần kiểm tra |
|---|---|
| **Chưa từng hỏi quyền** | Không tự thu thập; chỉ yêu cầu khi kích hoạt tính năng có mục đích liên quan |
| **Người dùng từ chối** | Không gọi API bị chặn; có phương án thay thế hoặc thông điệp phù hợp |
| **Chỉ cấp quyền giới hạn** | Hỗ trợ vị trí gần đúng, ảnh/liên hệ được chọn nếu nền tảng hỗ trợ |
| **Chỉ cấp quyền một lần** | Không giả định quyền còn hiệu lực ở lần sử dụng sau |
| **Người dùng thu hồi trong Settings** | Ứng dụng nhận biết thay đổi, dừng chức năng tương ứng và không crash |
| **Ứng dụng vào nền / màn hình khóa** | Thu thập dừng hoặc tiếp tục đúng chức năng đã công bố và điều kiện nền tảng |
| **Đang thu thì bị gián đoạn** | Xử lý cuộc gọi, mất kết nối, bị hệ điều hành tạm dừng, ứng dụng bị kết thúc |
| **Đăng xuất / chuyển tài khoản** | Không hiển thị lại ảnh, transcript, danh bạ hoặc dữ liệu vị trí của tài khoản trước |
| **Mạng lỗi / retry** | Không tự upload lại dữ liệu đã bị hủy hoặc không còn được phép dùng |
| **Xóa và hết hạn lưu** | Đã dọn đúng dữ liệu gốc, file tạm, bản sao và dữ liệu đã chia sẻ theo chính sách |

### 14.2. Công cụ và bằng chứng nên dùng

- **Android:** Kiểm tra quyền trong phần cài đặt ứng dụng, các luồng cấp quyền thực tế, log ứng dụng được kiểm soát, Network Inspector hoặc proxy thử nghiệm trong phạm vi được phép, storage sandbox và hành vi khi app vào nền.
- **iOS:** Kiểm tra quyền trong Settings và thông báo của hệ điều hành, debugger và công cụ quan sát mạng phù hợp, vòng đời ứng dụng, quyền giới hạn và luồng chọn tài nguyên.
- **Cả hai:** Dùng dữ liệu giả; kiểm tra request tới server và SDK; không đưa ảnh giấy tờ thật, âm thanh thật hoặc danh bạ cá nhân vào bằng chứng QA.

Ghi rõ **phiên bản hệ điều hành, phiên bản app, cấu hình build, trạng thái quyền, thao tác người dùng, dữ liệu giả và kết quả**. Chính sách và giao diện quyền thay đổi theo thời gian; một kết quả trên một phiên bản không đủ bao phủ mọi thiết bị.

### 14.3. Kiểm thử chống rò rỉ

Ví dụ đặt dữ liệu đánh dấu giả:

~~~text
Vị trí thử: tọa độ trong môi trường giả lập, không phải nhà riêng
Ảnh: TEST_IMAGE_ONLY_NO_REAL_PERSON.png
Âm thanh: TEST_AUDIO_SYNTHETIC_ONLY.wav
Liên hệ: TEST_CONTACT_NEVER_SYNC@example.invalid
~~~

Sau khi thực hiện tác vụ, kiểm tra **API payload, log, analytics, crash report, file tạm, cache, thông báo và endpoint bên thứ ba**. Nếu phát hiện dữ liệu không cần thiết, sửa tại nguồn thu hoặc nguồn xuất và bổ sung kiểm thử hồi quy. Các kết quả “không thấy request” chỉ đúng trong điều kiện đã quan sát; cần xem xét luồng gửi trễ, hàng đợi và xử lý phía server.

## 15. Đánh giá tác động quyền riêng tư khi mở rộng tính năng

Những thay đổi sau thường cần xem xét rủi ro kỹ hơn:

- Từ vị trí một lần sang lịch sử vị trí nhiều ngày hoặc theo dõi nền.
- Từ quét QR sang chụp giấy tờ và nhận diện khuôn mặt.
- Từ ghi chú âm thanh gửi một lần sang lưu kho giọng nói hoặc sử dụng để huấn luyện mô hình.
- Từ chọn một liên hệ sang tải toàn bộ danh bạ để tạo đồ thị quan hệ.
- Từ xử lý trên thiết bị sang dùng nhà cung cấp đám mây, nhất là khi có truyền dữ liệu qua biên giới.
- Từ chức năng có thể dùng không cần tài khoản sang liên kết dữ liệu cảm biến với định danh cá nhân lâu dài.

Khi đánh giá tác động, tài liệu hóa **mục đích, cơ sở xử lý, loại dữ liệu, quy mô, tần suất, nhóm chủ thể, bên nhận, thời gian lưu, khả năng tái nhận diện, nguy cơ truy cập trái phép và rủi ro còn lại**. Ghi rõ biện pháp giảm thiểu, người chịu trách nhiệm và thời điểm đánh giá lại.

Quy trình này còn liên quan tới thông báo minh bạch, quyền của chủ thể dữ liệu, quản lý nhà cung cấp và xóa dữ liệu. Việc hệ điều hành đã hiển thị hộp thoại quyền không thay thế những trách nhiệm đó.

## 16. Các sai lầm dễ gặp

- **“Đã có quyền OS nên được dùng cho mọi mục đích.”** Sai. Quyền kỹ thuật chỉ quyết định khả năng truy cập, không tự hợp thức hóa mọi cách xử lý/chia sẻ.
- **“Cần một ảnh nên phải xin đọc toàn bộ thư viện.”** Sai trong nhiều trường hợp; ưu tiên picker hoặc luồng chỉ nhận tài nguyên được chọn.
- **“Quyền vị trí một lần đủ để tiếp tục theo dõi mãi.”** Sai. Phải xử lý đúng phạm vi và thời điểm được cấp, cùng thay đổi trạng thái quyền.
- **“Có thể yêu cầu vị trí chính xác để chắc chắn, dù chỉ cần tên thành phố.”** Thu thập chi tiết quá mức cần thiết, làm tăng rủi ro.
- **“Người dùng cho truy cập danh bạ nghĩa là mọi người trong danh bạ đồng ý nhận tin.”** Sai. Quyền truy cập danh bạ không thay thế căn cứ xử lý và yêu cầu áp dụng với dữ liệu của bên thứ ba.
- **“Băm số điện thoại rồi upload là ẩn danh.”** Sai. Giá trị có thể bị đoán và liên kết; phải đánh giá khả năng tái nhận diện.
- **“Thu hồi quyền microphone thì các bản ghi âm đã gửi lên máy chủ tự biến mất.”** Sai. Phải quản lý dữ liệu đã thu thập theo vòng đời riêng.
- **“Chỉ cần mã hóa dữ liệu là bảo vệ đầy đủ quyền riêng tư.”** Sai. Mã hóa không giải quyết mục đích, dữ liệu thừa, quyền truy cập hợp lệ của đối tác và lưu giữ quá lâu.
- **“Không thấy dữ liệu trong giao diện thì không bị lộ.”** Sai. Log, cache, SDK, metadata và backend có thể giữ dữ liệu.
- **“Chức năng chạy trên một mẫu điện thoại thì quyền đã hoạt động đúng.”** Sai. Trạng thái giới hạn, một lần, thu hồi và phiên bản hệ điều hành cần được kiểm thử theo phạm vi hỗ trợ.

## 17. Bài tập áp dụng

### Bài tập A — Tìm cửa hàng gần nhất

Một ứng dụng bản đồ chỉ cần đưa ra danh sách cửa hàng trong thành phố nhưng muốn yêu cầu **vị trí chính xác liên tục trong nền** ngay khi cài đặt.

**Câu hỏi:** Mục đích, phạm vi quyền và hành vi thu thập có tương xứng không? Hãy đề xuất ít nhất ba thay đổi.

**Gợi ý:** Cho nhập thành phố; chỉ lấy một vị trí gần đúng lúc bấm tìm; tránh theo dõi nền; không lưu lịch sử tọa độ; kiểm tra các SDK nhận thông tin vị trí.

### Bài tập B — Quét giấy tờ và OCR

Một ứng dụng chụp ảnh giấy tờ, gửi nguyên ảnh lên dịch vụ OCR và giữ bản ảnh gốc vô hạn để “debug”. File ảnh có metadata và một người khác xuất hiện ở hậu cảnh.

**Câu hỏi:** Những dữ liệu nào có thể bị tiết lộ? Làm sao tối thiểu hóa ở cả giai đoạn xử lý, lưu giữ và chia sẻ?

**Gợi ý:** Giới hạn vùng chụp, cân nhắc loại metadata và che hậu cảnh; chỉ giữ kết quả cần thiết; giới hạn thời hạn ảnh thô/file tạm; xem xét điều kiện chia sẻ cho vendor OCR; có cơ chế yêu cầu xóa phù hợp.

### Bài tập C — Mời bạn bè

Ứng dụng “Mời một người bạn” đòi quyền đọc toàn bộ danh bạ và gửi SHA-256 của mọi số điện thoại lên server.

**Câu hỏi:** Tại sao đây vẫn có thể là dữ liệu có thể liên kết tới cá nhân? Thiết kế nào ít thu thập hơn?

**Gợi ý:** Dùng nhập tay, picker hoặc chia sẻ qua ứng dụng khác; hạn chế dữ liệu của người không tham gia; không coi băm trực tiếp là ẩn danh; chỉ thu thập nếu có mục đích, căn cứ và kiểm soát phù hợp.

### Bài tập D — Thu hồi quyền trong khi đang ghi âm

Người dùng đang ghi âm thì chuyển ứng dụng xuống nền, sau đó thu hồi quyền trong Settings. Ứng dụng quay lại foreground.

**Câu hỏi:** Ứng dụng cần kiểm tra những gì trước khi cho ghi âm tiếp? Điều gì xảy ra với file ghi dang dở?

**Gợi ý:** Kiểm tra trạng thái quyền, vòng đời ứng dụng và tình trạng phiên ghi; ngừng truy cập không còn được phép, thông báo cho người dùng, xử lý file tạm theo lựa chọn và chính sách lưu giữ; không tự gửi hoặc tiếp tục thu âm ngoài dự kiến.

## 18. Checklist trước khi phát hành

- [ ] Mỗi quyền có **mục đích rõ ràng**, được giải thích đúng lúc.
- [ ] Không yêu cầu cảm biến hoặc dữ liệu rộng hơn nhu cầu của chức năng.
- [ ] Có phương án nhập tay/picker/xử lý trên thiết bị khi khả thi.
- [ ] Hỗ trợ từ chối, quyền giới hạn, quyền một lần, thu hồi và lỗi truy cập.
- [ ] Vị trí có độ chính xác, tần suất, thời gian dùng và chế độ nền phù hợp.
- [ ] Camera/ảnh chỉ truy cập tài nguyên cần thiết; metadata và file tạm được kiểm soát.
- [ ] Microphone có thao tác bắt đầu/dừng rõ ràng, không thu âm ngoài dự kiến.
- [ ] Danh bạ ưu tiên người dùng chọn liên hệ; không mặc định đồng bộ toàn bộ.
- [ ] Dữ liệu về người thứ ba trong ảnh, âm thanh hoặc danh bạ được đưa vào đánh giá rủi ro.
- [ ] API và SDK không nhận thông tin nhạy cảm ngoài mục đích đã duyệt.
- [ ] Không lộ dữ liệu gốc qua log, analytics, crash report, cache, URL hay thông báo.
- [ ] Có kiểm soát lưu trữ và truyền dữ liệu, phân quyền truy cập phù hợp.
- [ ] Có thời hạn lưu, quy trình xóa cho cả bản gốc, bản sao, dữ liệu phái sinh và bên nhận.
- [ ] Có thông báo minh bạch và quy trình thực hiện quyền của chủ thể dữ liệu.
- [ ] Đã kiểm thử Android/iOS trên các phiên bản và trạng thái quyền được hỗ trợ.
- [ ] Đã cập nhật đánh giá tác động khi mở rộng từ dữ liệu đơn lẻ sang thu thập liên tục, diện rộng hoặc chia sẻ bên thứ ba.

## 19. Ghi nhớ

**Xin ít quyền hơn, thu ít dữ liệu hơn và chỉ xử lý trong đúng mục đích** là nền tảng để bảo vệ quyền riêng tư trên thiết bị di động. Với vị trí, hãy giảm độ chính xác, tần suất và thời gian theo nhu cầu. Với camera, ưu tiên chỉ truy cập ảnh được chọn và kiểm soát metadata. Với microphone, để người dùng chủ động bắt đầu/dừng và biết dữ liệu được gửi đi đâu. Với danh bạ, ghi nhớ thông tin của nhiều người khác có thể bị tiết lộ từ một lần cấp quyền.

Quyền hệ điều hành là một lớp kiểm soát quan trọng nhưng không thay thế Privacy by Design, chính sách chia sẻ, thời hạn lưu, xóa dữ liệu và đánh giá tác động quyền riêng tư trong toàn bộ vòng đời.

### Tài liệu tham khảo định hướng

- **Android Developers — App permissions best practices:** nguyên tắc yêu cầu quyền theo tính năng và giải thích ngữ cảnh. https://developer.android.com/training/permissions/usage-notes
- **Android Developers — Request runtime permissions:** luồng kiểm tra và yêu cầu quyền runtime. https://developer.android.com/training/permissions/requesting
- **Android Developers — Photo picker:** chọn ảnh/video cụ thể thay vì cấp phạm vi đọc thư viện rộng. https://developer.android.com/training/data-storage/shared/photopicker
- **Apple Developer — Human Interface Guidelines, Privacy:** hướng dẫn về quyền riêng tư và trải nghiệm yêu cầu quyền. https://developer.apple.com/design/human-interface-guidelines/privacy
- **Apple Developer — Core Location:** API vị trí và cơ chế cấp quyền theo nền tảng. https://developer.apple.com/documentation/corelocation
- **Apple Developer — Contacts UI:** các giao diện chọn liên hệ. https://developer.apple.com/documentation/contactsui
- **OWASP MASVS:** các nhóm yêu cầu bảo mật ứng dụng di động, trong đó có quyền riêng tư. https://mas.owasp.org/MASVS/
- **GDPR, Điều 5, 25 và 32:** nguyên tắc xử lý, bảo vệ dữ liệu theo thiết kế và bảo mật xử lý trong phạm vi áp dụng. https://eur-lex.europa.eu/eli/reg/2016/679/oj

Các tài liệu tham khảo cung cấp hướng dẫn kỹ thuật và nguyên tắc chung. Tên quyền, giao diện, API và các nghĩa vụ cụ thể có thể thay đổi theo phiên bản hệ điều hành, khu vực, ngành và quy định hiện hành; cần đối chiếu tài liệu chính thức khi triển khai.
