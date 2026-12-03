# Exposure frequency

## 1. Exposure frequency là gì?

**Exposure frequency (tần suất phơi nhiễm)** mô tả mức độ thường xuyên hoặc khoảng thời gian mà tài sản, hệ thống hay quy trình có cơ hội tiếp xúc với một nguồn đe dọa hoặc điều kiện có thể dẫn đến kịch bản rủi ro. Trong đánh giá khả năng xảy ra, thông tin này giúp trả lời câu hỏi: trong một khoảng thời gian xác định, tình huống có bao nhiêu cơ hội để khởi phát?

Ví dụ, một cổng quản trị được mở cho Internet liên tục có bề mặt phơi nhiễm thường trực. Một tài khoản nhà cung cấp chỉ được mở trong các cửa sổ bảo trì đã phê duyệt có thời gian phơi nhiễm giới hạn hơn. Một nhân viên thường xuyên nhận email từ bên ngoài có thể gặp nhiều cơ hội tiếp xúc với email lừa đảo hơn người chỉ xử lý thư nội bộ.

Tần suất phơi nhiễm là một đầu vào để đánh giá khả năng xảy ra. Nó không tự khẳng định sự cố chắc chắn xảy ra, cũng không tự cho biết mức độ thành công của một hành động gây hại. Một tài sản có thể thường xuyên tiếp xúc với mối đe dọa nhưng có kiểm soát tốt; ngược lại, một lần phơi nhiễm hiếm gặp vẫn có thể dẫn đến hậu quả nghiêm trọng nếu điều kiện bảo vệ yếu.

Trong module **SECURITY_GOVERNANCE_RISK**, exposure frequency giúp nhóm đánh giá liên hệ bối cảnh sử dụng tài sản với khả năng xảy ra của kịch bản, từ đó xem xét khẩu vị rủi ro, lựa chọn kiểm soát, giao trách nhiệm và lưu bằng chứng phục vụ quyết định cũng như kiểm toán.

## 2. Hiểu đúng đơn vị phơi nhiễm

Muốn đánh giá tần suất có ý nghĩa, trước hết phải xác định **một lần phơi nhiễm là gì** đối với kịch bản đang xét. Đơn vị này có thể là:

- Một lần đăng nhập hoặc một phiên truy cập.
- Một giao dịch, yêu cầu API hoặc kết nối từ bên ngoài.
- Một email hoặc tệp nhận từ nguồn không tin cậy.
- Một lần chia sẻ dữ liệu với đối tác.
- Một phiên hỗ trợ từ xa của nhà cung cấp.
- Một lần vận chuyển thiết bị hoặc bản sao lưu ra khỏi khu vực kiểm soát.
- Một khoảng thời gian mà dịch vụ có thể truy cập từ mạng công cộng.

Đơn vị phải gắn với cơ chế xảy ra của kịch bản. Nếu đang đánh giá nguy cơ chiếm quyền tài khoản qua email lừa đảo, số email từ nguồn bên ngoài hoặc số lần người dùng tương tác với nội dung đáng ngờ có thể hữu ích hơn số lần nhân viên mở ứng dụng nội bộ. Nếu đánh giá nguy cơ khai thác một dịch vụ Internet-facing, thời gian dịch vụ có thể truy cập và số yêu cầu tấn công quan sát được là hai dữ liệu khác nhau, cần ghi riêng.

Không có một đơn vị phơi nhiễm dùng chung cho mọi loại rủi ro. Tổ chức cần mô tả đơn vị, cách đếm, phạm vi tài sản và thời gian đo để người khác có thể hiểu và lặp lại phép đánh giá.

## 3. Phân biệt exposure frequency với các khái niệm liên quan

Các khái niệm sau có liên hệ nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Exposure frequency | Mức thường xuyên hoặc thời lượng tài sản ở trong điều kiện có cơ hội tiếp xúc với nguồn đe dọa | Cổng quản trị có thể truy cập từ Internet suốt ngày; phiên hỗ trợ từ xa diễn ra 4 lần mỗi tháng |
| Threat event frequency | Tần suất sự kiện đe dọa thực sự xảy ra hoặc được khởi phát theo cách định nghĩa của phương pháp | Có 300 lần dò quét hoặc thử đăng nhập trái phép trong một tháng |
| Vulnerability (điểm yếu) | Điều kiện khiến mối đe dọa có thể gây tác động hoặc làm tác động nặng hơn | Thiếu MFA, phần mềm chưa vá, quyền truy cập quá rộng |
| Probability of success | Khả năng một hành động gây hại thành công trong một lần tiếp xúc hoặc một nỗ lực | Một lần thử có thể chiếm quyền nếu mật khẩu yếu và không có MFA |
| Incident frequency | Tần suất sự cố thực tế đã xảy ra trong một khoảng thời gian | Có 2 sự cố truy cập trái phép được xác nhận trong năm |
| Likelihood | Nhận định tổng hợp về khả năng kịch bản rủi ro xảy ra trong thời hạn đánh giá | Khả năng lộ dữ liệu được xếp Cao trong 12 tháng |

Trong một số phương pháp định lượng, thuật ngữ và cấu trúc mô hình có thể khác nhau. Có phương pháp xem số lần tác nhân tiếp xúc với tài sản là một thành phần của tần suất sự kiện đe dọa; phương pháp khác tách cơ hội phơi nhiễm, hành động của tác nhân và khả năng thành công thành các biến riêng. Vì vậy, cần dùng định nghĩa đã được tổ chức phê duyệt và tránh cộng hoặc nhân các đại lượng trùng ý nghĩa.

### 3.1. Phơi nhiễm không đồng nghĩa với sự cố

Một máy chủ có thể được mở truy cập từ Internet trong 365 ngày, nhưng điều đó không có nghĩa nó đã gặp 365 sự cố hoặc chắc chắn bị xâm nhập. Thời gian có thể truy cập mô tả điều kiện tiếp xúc; số yêu cầu độc hại mô tả hoạt động của nguồn đe dọa; số lần khai thác thành công mô tả kết quả. Ba thông tin này hỗ trợ các phần khác nhau của đánh giá.

Tương tự, một nhân viên nhận 100 email bên ngoài không đồng nghĩa có 100 email lừa đảo. Cần phân biệt tổng số lần tiếp xúc với số lần tiếp xúc có đặc điểm liên quan đến kịch bản, ví dụ email giả mạo, tệp đính kèm đáng ngờ hoặc liên kết độc hại.

### 3.2. Phơi nhiễm không tự nói lên mức độ dễ bị tổn thương

Tần suất cao không nhất thiết đồng nghĩa kiểm soát yếu. Một cổng dịch vụ có thể tiếp nhận hàng triệu yêu cầu hợp lệ nhưng được bảo vệ tốt. Một máy chủ ít được truy cập có thể vẫn dễ bị khai thác nếu tài khoản đặc quyền bị lộ. Đánh giá cần xem xét tần suất cùng điểm yếu, kiểm soát, năng lực của tác nhân và hậu quả.

## 4. Các dạng phơi nhiễm thường gặp trong an toàn thông tin

### 4.1. Phơi nhiễm do khả năng truy cập mạng

Tài sản có thể tiếp xúc với nguồn đe dọa thông qua Internet, mạng đối tác, mạng nội bộ, VPN, kết nối quản trị hoặc giao diện API. Cần xem xét:

- Dịch vụ có thể truy cập từ đâu và trong thời gian nào.
- Có bao nhiêu địa chỉ, cổng, API hoặc giao diện quản trị được công bố.
- Quyền truy cập được mở thường trực hay chỉ trong cửa sổ công việc.
- Dịch vụ có được phân đoạn và giới hạn theo danh tính, thiết bị hoặc địa chỉ mạng không.
- Có thay đổi cấu hình tạm thời nào khiến bề mặt phơi nhiễm tăng lên không.

Ví dụ: API đặt lịch trực tuyến công khai 24/7 có thời gian phơi nhiễm liên tục. Việc giới hạn tốc độ, xác thực, lọc lưu lượng và giám sát giúp giảm cơ hội khai thác thành công, nhưng không làm thay đổi thực tế rằng API vẫn có thể được tiếp cận từ Internet.

### 4.2. Phơi nhiễm qua người dùng và thông điệp

Người dùng có thể tiếp xúc với email, tin nhắn, cuộc gọi, tài liệu, thiết bị USB hoặc yêu cầu hỗ trợ từ nguồn bên ngoài. Tần suất có thể được ước lượng qua số thông điệp nhận được, số tương tác, số lần tải tệp hoặc số yêu cầu cần xác minh.

Ví dụ: bộ phận tài chính nhận nhiều hóa đơn và yêu cầu thanh toán mỗi ngày. Số lượng thông điệp từ bên ngoài tạo ra nhiều cơ hội để một yêu cầu giả mạo lọt vào quy trình. Kiểm soát xác minh người thụ hưởng, xác nhận thay đổi tài khoản ngân hàng qua kênh độc lập và lọc email tác động đến khả năng một lần phơi nhiễm dẫn đến thanh toán sai.

### 4.3. Phơi nhiễm qua bên thứ ba

Nhà cung cấp, đối tác và đơn vị hỗ trợ có thể truy cập dữ liệu hoặc hệ thống của tổ chức theo lịch bảo trì, yêu cầu hỗ trợ hoặc kết nối tích hợp. Cần ghi nhận số phiên, thời lượng, phạm vi quyền, thời điểm truy cập và điều kiện phê duyệt.

Ví dụ: nhà cung cấp phần mềm có quyền hỗ trợ từ xa bốn lần mỗi tháng, mỗi phiên kéo dài hai giờ. Đây là số phiên và thời lượng truy cập cần theo dõi. Nếu tài khoản hỗ trợ luôn tồn tại và có thể đăng nhập bất kỳ lúc nào, thời gian phơi nhiễm thực tế rộng hơn số phiên đã sử dụng.

### 4.4. Phơi nhiễm qua dữ liệu và hoạt động chia sẻ

Dữ liệu có thể được chia sẻ qua liên kết, API, thư điện tử, thiết bị di động, kho lưu trữ hoặc bản sao lưu. Tần suất có thể được đo theo số lần chia sẻ, số người nhận, số bản xuất hoặc thời gian liên kết có hiệu lực. Cần chú ý phân biệt số lần chia sẻ với số người có khả năng truy cập cùng một bản dữ liệu.

### 4.5. Phơi nhiễm vật lý và môi trường

Thiết bị, giấy tờ, phương tiện lưu trữ hoặc phòng máy có thể tiếp xúc với nguy cơ mất cắp, hư hỏng, truy cập vật lý hoặc sự kiện môi trường. Đơn vị có thể là số lần vận chuyển, số lượt khách vào khu vực, số lần bảo trì hoặc số giờ thiết bị ở ngoài vùng kiểm soát.

## 5. Những yếu tố làm thay đổi tần suất phơi nhiễm

Tần suất phơi nhiễm chịu ảnh hưởng bởi cách tổ chức vận hành tài sản và cách nguồn đe dọa có thể tiếp cận tài sản. Một số yếu tố thường cần xem xét:

1. **Mức độ công khai:** dịch vụ mở cho Internet thường có điều kiện tiếp cận khác với hệ thống chỉ kết nối qua mạng riêng.
2. **Khối lượng hoạt động:** số giao dịch, người dùng, email, phiên kết nối hoặc lần chia sẻ có thể làm tăng số cơ hội.
3. **Thời gian hoạt động:** hệ thống chạy liên tục, theo ca hoặc chỉ trong cửa sổ bảo trì có thời lượng phơi nhiễm khác nhau.
4. **Số lượng điểm tiếp xúc:** nhiều API, tài khoản, nhà cung cấp hoặc kênh chia sẻ có thể mở rộng bề mặt tiếp xúc.
5. **Tính mùa vụ:** chiến dịch bán hàng, kỳ quyết toán, tuyển dụng hoặc thời điểm cao điểm có thể làm tăng khối lượng hoạt động.
6. **Thay đổi kiến trúc và cấu hình:** triển khai mới, mở cổng tạm thời, kết nối đối tác hoặc thay đổi quyền có thể làm mức phơi nhiễm tăng đột ngột.
7. **Mức độ kiểm soát tiếp cận:** xác thực, giới hạn mạng, phê duyệt phiên và phân đoạn có thể thu hẹp số cơ hội tiếp xúc hữu hiệu với một nguồn đe dọa cụ thể.
8. **Hành vi và năng lực của tác nhân:** một số nguồn đe dọa chủ động tìm kiếm mục tiêu liên tục; nguồn khác chỉ xuất hiện trong một số tình huống.

Không phải yếu tố nào cũng làm thay đổi số lần phơi nhiễm theo cùng cách. Ví dụ, MFA thường làm giảm khả năng đăng nhập trái phép sau khi có cơ hội tiếp xúc, nhưng không nhất thiết làm giảm số lần dịch vụ nhận yêu cầu từ Internet. Khi ghi nhận đánh giá, cần nói rõ yếu tố đang tác động đến tần suất, khả năng thành công hay mức độ ảnh hưởng.

## 6. Cách đo và ước lượng exposure frequency

### Bước 1. Xác định kịch bản và tài sản

Bắt đầu bằng một kịch bản cụ thể. Xác định tài sản, nguồn đe dọa, đường dẫn xảy ra và hậu quả. Một tài sản có thể có nhiều kiểu phơi nhiễm; cần đo theo kịch bản đang xét thay vì gán một tần suất chung cho toàn bộ tài sản.

### Bước 2. Chọn đơn vị phơi nhiễm

Chọn đơn vị phản ánh cơ hội tiếp xúc có ý nghĩa: phiên đăng nhập, email đáng ngờ, phiên hỗ trợ từ xa, yêu cầu API, lần chia sẻ hoặc giờ dịch vụ có thể truy cập. Ghi rõ cách đếm để tránh một nhóm tính theo phiên, nhóm khác tính theo ngày.

### Bước 3. Xác định phạm vi và thời gian đo

Nêu rõ hệ thống, môi trường, nhóm người dùng, địa điểm và thời gian. Ví dụ: “số phiên hỗ trợ từ xa trên môi trường production trong mỗi tháng” cụ thể hơn “nhà cung cấp thường xuyên truy cập”.

Nếu dữ liệu được thu thập trong 30 ngày nhưng cần đánh giá 12 tháng, cần xem xét mùa vụ, thay đổi tải, thời gian ngừng dịch vụ và mức đại diện của giai đoạn quan sát. Không nên nhân thẳng số liệu một tháng lên cả năm nếu hoạt động có tính mùa vụ hoặc xu hướng thay đổi.

### Bước 4. Thu thập dữ liệu

Nguồn dữ liệu có thể gồm:

- Log xác thực, VPN, firewall, proxy, API gateway và hệ thống quản lý danh tính.
- SIEM, hệ thống phát hiện xâm nhập, WAF và nền tảng giám sát lưu lượng.
- Nhật ký email, cổng thư, hệ thống chống lừa đảo và báo cáo người dùng.
- Hệ thống quản lý dịch vụ, lịch bảo trì, nhật ký hỗ trợ nhà cung cấp và phê duyệt truy cập.
- Nhật ký chia sẻ tệp, DLP, nền tảng cộng tác và hệ thống quản lý dữ liệu.
- Hồ sơ ra vào khu vực, vận chuyển thiết bị và quản lý tài sản vật lý.

Đánh giá chất lượng dữ liệu: phạm vi log, thời gian lưu, múi giờ, sự kiện trùng lặp, tài khoản dịch vụ, lưu lượng tự động, khoảng thời gian hệ thống ngừng ghi nhận và khả năng phân biệt hoạt động hợp lệ với đáng ngờ.

### Bước 5. Tính tần suất theo đơn vị đã chọn

Với sự kiện rời rạc, có thể tính:

\[
\text{Exposure frequency} = \frac{\text{Số lần phơi nhiễm trong kỳ}}{\text{Độ dài kỳ quan sát}}
\]

Ví dụ: có 48 phiên hỗ trợ từ xa trong 12 tháng, tần suất quan sát là 4 phiên mỗi tháng. Nếu mỗi phiên kéo dài trung bình 90 phút, tổng thời lượng phiên truy cập là 72 giờ trong năm. Cần ghi cả số phiên và thời lượng vì chúng phản ánh hai khía cạnh khác nhau.

Với trạng thái phơi nhiễm liên tục, có thể ghi tỷ lệ thời gian tài sản ở trạng thái có thể tiếp cận:

\[
\text{Exposure time ratio} = \frac{\text{Thời gian ở trạng thái phơi nhiễm}}{\text{Tổng thời gian trong kỳ}} \times 100\%
\]

Ví dụ: một dịch vụ có thể truy cập từ Internet trong 8.400 giờ của một năm 8.760 giờ, tỷ lệ thời gian phơi nhiễm xấp xỉ 95,9%. Chỉ số này mô tả khả năng tiếp cận theo thời gian; nó không có nghĩa có 8.400 lần tấn công độc lập.

### Bước 6. Phân tích xu hướng và ngoại lệ

So sánh theo ngày, tuần, tháng, mùa vụ, môi trường và nhóm tài sản. Tìm các đợt tăng bất thường, tài khoản hoặc nhà cung cấp mới, cửa sổ truy cập kéo dài và thay đổi cấu hình. Nếu số liệu thay đổi mạnh, cần xác định đó là thay đổi hoạt động thực, lỗi thu thập hay một dấu hiệu rủi ro.

### Bước 7. Diễn giải cùng các yếu tố khác

Đặt tần suất cạnh điểm yếu, khả năng thành công của tác nhân, kiểm soát và tác động. Ghi rõ yếu tố nào làm khả năng xảy ra tăng hoặc giảm. Không dùng riêng exposure frequency để kết luận mức rủi ro tổng thể.

## 7. Thang phân loại định tính cho tần suất phơi nhiễm

Khi dữ liệu không đủ để dùng số liệu chi tiết hoặc cần trao đổi với nhiều đơn vị, tổ chức có thể dùng thang định tính. Bảng dưới đây là ví dụ cho tần suất sự kiện phơi nhiễm rời rạc trong một tháng; cần điều chỉnh theo loại tài sản và đơn vị đo.

| Mức | Nhãn | Mô tả minh họa |
|---|---|---|
| 1 | Rất thấp | Không ghi nhận hoặc chỉ có một cơ hội phơi nhiễm hiếm gặp trong kỳ; cần điều kiện đặc biệt mới xuất hiện |
| 2 | Thấp | Có một vài cơ hội phơi nhiễm trong kỳ; hoạt động không diễn ra thường xuyên |
| 3 | Trung bình | Cơ hội phơi nhiễm xuất hiện định kỳ hoặc hàng tuần; có thể dự đoán theo hoạt động |
| 4 | Cao | Cơ hội phơi nhiễm xuất hiện hầu hết các ngày hoặc nhiều lần mỗi ngày |
| 5 | Rất cao | Phơi nhiễm liên tục hoặc có rất nhiều cơ hội mỗi ngày trong phần lớn thời gian |

Các mô tả này không phải ngưỡng phổ quát. Một phiên truy cập quản trị vào hệ thống trọng yếu có thể quan trọng hơn hàng nghìn yêu cầu công khai bị WAF chặn. Vì vậy, thang tần suất cần đi kèm mức độ trọng yếu của đơn vị phơi nhiễm và kịch bản cụ thể.

Đối với phơi nhiễm liên tục, tổ chức nên dùng thang thời lượng hoặc tỷ lệ thời gian thay vì cố quy đổi mỗi phút thành một lần. Ví dụ, “liên tục có thể truy cập” là trạng thái thời gian; “số lần thử đăng nhập trái phép mỗi ngày” là tần suất hoạt động của nguồn đe dọa. Hai chỉ số này cần được báo cáo riêng.

## 8. Kết hợp exposure frequency với khả năng xảy ra

Tần suất phơi nhiễm giúp mô tả số cơ hội, nhưng khả năng một cơ hội dẫn đến sự kiện có hại còn phụ thuộc vào các điều kiện khác:

- Nguồn đe dọa có thực sự xuất hiện trong cơ hội đó không?
- Tác nhân có động cơ, năng lực và quyền tiếp cận phù hợp không?
- Điểm yếu có tồn tại và có thể bị khai thác không?
- Kiểm soát phòng ngừa có chặn được hành động không?
- Kiểm soát phát hiện và ứng phó có làm giảm khả năng hậu quả phát triển không?

Ví dụ, một API công khai có thể nhận hàng triệu yêu cầu hợp lệ mỗi tháng. Con số lớn không tự động chứng minh có hàng triệu cơ hội khai thác thành công. Cần tách lưu lượng bình thường, yêu cầu đáng ngờ, nỗ lực tấn công, lỗ hổng có thể khai thác và số lần sự kiện được xác nhận.

### 8.1. Mô hình minh họa với các cơ hội rời rạc

Nếu một kịch bản có \(n\) cơ hội phơi nhiễm tương tự trong một kỳ, và xác suất xảy ra sự kiện có hại trong mỗi cơ hội là \(p\), có thể minh họa khả năng xảy ra ít nhất một sự kiện bằng:

\[
P(\text{ít nhất một sự kiện}) = 1 - (1-p)^n
\]

Ví dụ, giả sử có 20 phiên truy cập trong một kỳ và xác suất một phiên dẫn đến sự kiện có hại là 1%, khả năng có ít nhất một sự kiện theo mô hình độc lập là:

\[
1-(1-0{,}01)^{20} \approx 18{,}2\%
\]

Đây chỉ là ví dụ toán học. Công thức giả định các cơ hội độc lập, có cùng xác suất và được định nghĩa nhất quán. Trong thực tế, các phiên có thể phụ thuộc lẫn nhau, cùng chịu một điểm yếu, hoặc xác suất thay đổi theo thời gian. Nếu không có dữ liệu để ước lượng \(p\), không được tự đặt con số rồi coi kết quả là xác suất thực tế. Có thể sử dụng quan hệ này để hiểu rằng nhiều cơ hội hơn có thể làm tăng khả năng tích lũy, sau đó vẫn xếp mức định tính dựa trên bằng chứng.

### 8.2. Phơi nhiễm liên tục và mô hình tần suất

Với tài sản luôn có thể tiếp cận, không nên chia thời gian thành hàng nghìn đơn vị giả định rồi coi mỗi đơn vị là một cơ hội độc lập. Có thể mô tả riêng thời gian phơi nhiễm, số lần nguồn đe dọa tiếp xúc hoặc thử hành động, và tỷ lệ thành công của kiểm soát. Các mô hình định lượng theo tốc độ sự kiện chỉ nên dùng khi giả định thống kê và dữ liệu phù hợp.

## 9. Ví dụ thực tế

### 9.1. Phiên hỗ trợ từ xa của nhà cung cấp

**Bối cảnh:** Một nhà cung cấp phần mềm được cấp quyền hỗ trợ từ xa cho hệ thống xử lý đơn hàng. Mỗi phiên phải có phiếu yêu cầu, người nội bộ phê duyệt và tài khoản có MFA. Tuy nhiên, tài khoản hỗ trợ vẫn được bật ngoài thời gian bảo trì.

**Kịch bản:** Nếu tài khoản hỗ trợ bị lộ hoặc bị sử dụng sai mục đích, người không có thẩm quyền có thể truy cập máy chủ, xem dữ liệu hoặc làm gián đoạn dịch vụ.

**Dữ liệu quan sát trong 6 tháng:**

| Chỉ số | Giá trị minh họa |
|---|---:|
| Số phiên hỗ trợ được ghi nhận | 30 phiên |
| Số phiên trung bình mỗi tháng | 5 phiên |
| Thời lượng trung bình mỗi phiên | 2 giờ |
| Tổng thời lượng phiên | 60 giờ |
| Tài khoản hỗ trợ có thể đăng nhập ngoài phiên | Có |

Tần suất sử dụng hỗ trợ là 5 phiên mỗi tháng, nhưng thời gian phơi nhiễm thực tế rộng hơn vì tài khoản vẫn có thể đăng nhập ngoài các phiên được phê duyệt. Nhóm đánh giá cần kiểm tra trạng thái bật/tắt tài khoản, log đăng nhập, thời gian hiệu lực của quyền, nguồn kết nối và quy trình thu hồi quyền. Biện pháp phù hợp có thể gồm cấp quyền đúng thời gian, phê duyệt từng phiên, ghi hình hoặc ghi log hoạt động đặc quyền và cảnh báo đăng nhập ngoài cửa sổ.

### 9.2. Email lừa đảo nhắm đến bộ phận tài chính

**Bối cảnh:** Bộ phận tài chính nhận trung bình 1.200 email từ bên ngoài mỗi tháng, trong đó hệ thống lọc đã đánh dấu 36 email có dấu hiệu lừa đảo. Có 8 email được người dùng báo cáo và 2 trường hợp người dùng đã nhấp vào liên kết, nhưng chưa ghi nhận thanh toán sai.

Đối với kịch bản “nhân viên bị lừa cung cấp thông tin đăng nhập qua email giả mạo”, số email bên ngoài là tổng cơ hội tiếp xúc rộng; 36 email đáng ngờ là nhóm có liên quan trực tiếp hơn; 2 lần nhấp liên kết là hành vi tương tác cần điều tra. Không được dùng 1.200 email làm số lần tấn công hoặc coi 2 lần nhấp là 2 sự cố chiếm quyền.

Nhóm cần kiểm tra log xác thực, kết quả phân tích URL, việc nhập thông tin xác thực, hiệu lực MFA, quy trình báo cáo và cách xử lý email. Tần suất phơi nhiễm cao có thể được kiểm soát bằng lọc thư, xác minh giao dịch qua kênh độc lập, MFA, đào tạo và cơ chế báo cáo nhanh.

### 9.3. API công khai của dịch vụ đặt lịch

**Bối cảnh:** API của dịch vụ đặt lịch trực tuyến luôn sẵn sàng qua Internet. Trong 30 ngày, hệ thống ghi nhận 9 triệu yêu cầu hợp lệ, 45.000 yêu cầu bị WAF chặn và 600 lần thử truy cập điểm cuối quản trị từ nguồn không được phép.

Ba số liệu mô tả ba loại hoạt động khác nhau. 9 triệu yêu cầu hợp lệ phản ánh khối lượng sử dụng; 45.000 yêu cầu bị chặn phản ánh hoạt động bị bộ lọc từ chối; 600 lần thử truy cập điểm cuối quản trị là tín hiệu liên quan trực tiếp hơn đến kịch bản truy cập trái phép. Cần phân tích nguồn, thời gian, tài khoản, dấu hiệu tự động hóa, khả năng vượt kiểm soát và log ứng dụng để đánh giá khả năng xảy ra.

API công khai có tỷ lệ thời gian phơi nhiễm gần như 100% nếu hoạt động liên tục. Tỷ lệ này không thay thế việc đo số nỗ lực tấn công hoặc xác suất khai thác thành công.

## 10. Kiểm soát có thể tác động đến phơi nhiễm

Kiểm soát có thể làm giảm số cơ hội tiếp xúc, thu hẹp thời gian phơi nhiễm hoặc giảm khả năng một cơ hội dẫn đến sự kiện. Cần phân biệt mục tiêu của từng biện pháp:

| Nhóm kiểm soát | Tác động có thể có | Bằng chứng cần xem xét |
|---|---|---|
| Giới hạn truy cập mạng, allowlist, VPN và phân đoạn | Thu hẹp nguồn có thể tiếp cận tài sản | Quy tắc firewall, sơ đồ mạng, kết quả kiểm tra từ các vùng mạng |
| Cấp quyền đúng thời gian (just-in-time access) | Giảm thời gian tài khoản hoặc phiên có quyền truy cập | Nhật ký cấp/thu hồi quyền, thời hạn phê duyệt, log phiên |
| MFA và xác thực mạnh | Giảm khả năng chiếm quyền khi có cơ hội đăng nhập | Chính sách MFA, báo cáo bao phủ, log xác thực và ngoại lệ |
| WAF, rate limiting và lọc lưu lượng | Chặn hoặc giảm một số yêu cầu độc hại; có thể giới hạn tốc độ tiếp xúc | Cấu hình, log chặn, cảnh báo và kết quả kiểm thử |
| Quy trình xác minh người nhận và yêu cầu thanh toán | Giảm khả năng email giả mạo dẫn đến hành động gây hại | Hồ sơ phê duyệt, cuộc gọi xác minh, nhật ký giao dịch |
| Giới hạn chia sẻ và thời hạn liên kết | Giảm số người có thể truy cập và thời gian dữ liệu bị phơi lộ | Cấu hình chia sẻ, danh sách liên kết, log truy cập và rà soát |
| Giám sát và cảnh báo | Tăng khả năng phát hiện, không nhất thiết giảm số cơ hội ban đầu | Quy tắc cảnh báo, thời gian xử lý, hồ sơ sự kiện |

Một kiểm soát phát hiện có thể không làm giảm exposure frequency, nhưng có thể giảm thời gian kẻ tấn công hoạt động hoặc giảm hậu quả. Khi đánh giá lại, cần xác định kiểm soát tác động đến biến nào và có bằng chứng cho thấy hiệu lực.

## 11. Theo dõi thay đổi và chỉ số cảnh báo

Tần suất phơi nhiễm có thể thay đổi khi tổ chức mở rộng dịch vụ, tăng số người dùng, kết nối thêm đối tác hoặc thay đổi cấu hình. Nên theo dõi các chỉ số phù hợp với kịch bản, ví dụ:

- Số phiên truy cập từ bên thứ ba theo tháng và tỷ lệ phiên ngoài lịch phê duyệt.
- Số tài khoản đặc quyền có thể đăng nhập thường trực.
- Số API hoặc dịch vụ trọng yếu công khai trên Internet.
- Tỷ lệ thời gian dịch vụ trọng yếu có thể truy cập từ mạng công cộng.
- Số email đáng ngờ và số lần người dùng tương tác với nội dung đáng ngờ.
- Số liên kết chia sẻ dữ liệu còn hiệu lực và thời gian tồn tại trung bình.
- Số lần vận chuyển thiết bị hoặc bản sao lưu ra ngoài vùng kiểm soát.

Mỗi chỉ số cần có định nghĩa, chủ sở hữu, nguồn dữ liệu, tần suất cập nhật, phạm vi và ngưỡng cảnh báo. Ngưỡng phải dựa trên đường cơ sở, mức trọng yếu và khẩu vị rủi ro; không nên lấy một con số chung áp dụng cho mọi hệ thống.

Khi chỉ số vượt ngưỡng, cần kiểm tra nguyên nhân và quyết định hành động. Ví dụ, số phiên hỗ trợ tăng có thể do đợt nâng cấp đã được phê duyệt; cũng có thể do nhà cung cấp truy cập bất thường. Số lượng đơn thuần không giải thích được bối cảnh.

## 12. Vai trò và trách nhiệm

- **Risk owner:** xác định kịch bản, phạm vi và đơn vị phơi nhiễm phù hợp; xem xét kết quả và quyết định xử lý trong phạm vi thẩm quyền.
- **Chủ sở hữu tài sản hoặc dịch vụ:** cung cấp thông tin về cách tài sản được sử dụng, thời gian hoạt động, kênh truy cập và mức độ trọng yếu.
- **Nhóm vận hành và quản trị nền tảng:** cung cấp log, cấu hình, số liệu truy cập và thông tin thay đổi.
- **Nhóm an toàn thông tin:** phân tích nguồn đe dọa, hoạt động đáng ngờ, điểm yếu và hiệu lực kiểm soát.
- **Chủ sở hữu nhà cung cấp hoặc quy trình:** cung cấp lịch hỗ trợ, hồ sơ phê duyệt, hợp đồng và điều kiện truy cập của bên thứ ba.
- **Control owner:** xác nhận biện pháp được triển khai, vận hành và có bằng chứng.
- **Bộ phận quản trị rủi ro:** duy trì định nghĩa, hướng dẫn đo, thang phân loại và cách tổng hợp.

Risk owner chịu trách nhiệm về kết luận rủi ro; nhóm vận hành hoặc control owner chịu trách nhiệm về tính chính xác của dữ liệu và kiểm soát thuộc phạm vi quản lý. Cần ghi nhận người cung cấp số liệu và người xác nhận khi kết quả được dùng cho quyết định quan trọng.

## 13. Ghi nhận exposure frequency trong hồ sơ rủi ro

Một bản ghi nên lưu đủ thông tin để người khác hiểu tần suất được đo như thế nào, trong phạm vi nào và có giới hạn gì. Có thể dùng cấu trúc minh họa sau:

```yaml
risk_id: RSK-THIRD-PARTY-ACCESS-01
scenario: Truy cập trái phép qua tài khoản hỗ trợ từ xa của nhà cung cấp
asset: Máy chủ xử lý đơn hàng
exposure_source: Kết nối hỗ trợ từ xa của nhà cung cấp
exposure_unit: Phiên hỗ trợ được mở hoặc có thể được mở
observation_period: 6 tháng
observed_exposures:
  approved_sessions: 30
  average_sessions_per_month: 5
  average_session_duration_hours: 2
  total_session_duration_hours: 60
continuous_access_condition: Tài khoản hỗ trợ vẫn bật ngoài phiên được phê duyệt
data_sources:
  - Nhật ký VPN
  - Nhật ký hệ thống quản lý truy cập đặc quyền
  - Phiếu yêu cầu hỗ trợ
exposure_frequency_rating: Trung bình
rating_basis: 5 phiên hỗ trợ mỗi tháng; cần đánh giá riêng thời gian tài khoản có thể đăng nhập
related_factors:
  - Tài khoản hỗ trợ có MFA
  - Phiên truy cập cần phê duyệt
  - Quyền truy cập chưa tự động hết hạn ngoài phiên
data_quality: Trung bình
assumptions:
  - Log VPN bao phủ toàn bộ kết nối hỗ trợ
  - Các phiên trùng lặp đã được loại bỏ
limitations:
  - Chưa xác định đầy đủ thời gian tài khoản có thể đăng nhập ngoài phiên
risk_owner: Chủ sở hữu dịch vụ xử lý đơn hàng
control_owners:
  - Nhóm quản trị truy cập đặc quyền
  - Đầu mối quản lý nhà cung cấp
review_trigger:
  - Thay đổi quyền hỗ trợ từ xa
  - Tăng đột biến số phiên
  - Phát hiện đăng nhập ngoài cửa sổ được phê duyệt
```

Mức “Trung bình” trong ví dụ chỉ minh họa cách ghi nhận, không phải kết luận cho mọi dịch vụ. Khi áp dụng, tổ chức phải dùng thang đo đã phê duyệt, dữ liệu thực tế và xác nhận phạm vi của log.

## 14. Lỗi thường gặp khi đánh giá exposure frequency

| Lỗi | Vì sao gây sai lệch | Cách khắc phục |
|---|---|---|
| Không xác định đơn vị phơi nhiễm | Các nhóm đếm những thứ khác nhau | Định nghĩa một lần phơi nhiễm và cách đếm theo kịch bản |
| Nhầm lưu lượng hợp lệ với nỗ lực tấn công | Đánh giá quá cao hoặc sai bản chất số cơ hội đe dọa | Phân loại yêu cầu hợp lệ, đáng ngờ, bị chặn và đã xác nhận |
| Coi dịch vụ luôn mở là sự cố liên tục | Nhầm điều kiện phơi nhiễm với sự kiện rủi ro | Ghi thời gian có thể truy cập riêng với số lần thử và sự cố |
| Dùng số liệu ngắn hạn đại diện cho cả năm | Bỏ qua mùa vụ và thay đổi hoạt động | Kiểm tra tính đại diện và ghi rõ giả định ngoại suy |
| Coi số phiên đã phê duyệt là toàn bộ thời gian có thể truy cập | Bỏ qua tài khoản hoặc quyền còn hiệu lực ngoài phiên | Đo cả số phiên thực tế và thời gian quyền có thể được sử dụng |
| Dùng số lần phơi nhiễm thay cho xác suất thành công | Đánh đồng cơ hội với kết quả | Đánh giá riêng điểm yếu, kiểm soát và xác suất thành công |
| Không loại bỏ sự kiện trùng lặp | Đếm một sự kiện nhiều lần qua nhiều nguồn log | Chuẩn hóa mã sự kiện, dấu thời gian và quy tắc hợp nhất |
| Bỏ qua khoảng trống log | Kết luận thấp vì hệ thống không ghi nhận được | Ghi độ bao phủ, thời gian lưu và mức độ tin cậy dữ liệu |
| Không cập nhật sau thay đổi | Dùng tần suất cũ cho kiến trúc hoặc quy trình mới | Rà soát khi thêm tài sản, kênh truy cập, nhà cung cấp hoặc thay đổi cấu hình |

## 15. Bài tập thực hành

Một công ty thương mại điện tử sử dụng nhà cung cấp bên ngoài để vận hành nền tảng chăm sóc khách hàng. Trong ba tháng gần nhất:

- Nhóm hỗ trợ của nhà cung cấp mở 18 phiên truy cập từ xa đã được phê duyệt.
- Mỗi phiên kéo dài trung bình 90 phút.
- Tài khoản hỗ trợ vẫn có thể đăng nhập ngoài các phiên đã phê duyệt.
- Log VPN ghi nhận thêm 4 lần đăng nhập ngoài lịch, trong đó 2 lần bị từ chối và 2 lần cần điều tra thêm.
- Tài khoản có MFA nhưng quyền truy cập chưa tự động hết hạn.

Hãy thực hiện các yêu cầu:

1. Xác định kịch bản rủi ro và đơn vị phơi nhiễm phù hợp.
2. Tính số phiên trung bình mỗi tháng và tổng thời lượng phiên truy cập trong ba tháng.
3. Giải thích vì sao số phiên được phê duyệt chưa phản ánh đầy đủ thời gian phơi nhiễm.
4. Phân biệt 4 lần đăng nhập ngoài lịch với số sự cố truy cập trái phép đã xác nhận.
5. Đề xuất dữ liệu bổ sung để đánh giá tần suất và độ tin cậy.
6. Đề xuất kiểm soát, người chịu trách nhiệm và chỉ số cảnh báo cần theo dõi.

**Gợi ý phân tích:** Có 6 phiên được phê duyệt trung bình mỗi tháng. Tổng thời lượng phiên là 18 × 1,5 = 27 giờ trong ba tháng. Tuy nhiên, tài khoản còn có thể đăng nhập ngoài phiên nên cần đo thời gian quyền tồn tại, log xác thực và các kết nối bị từ chối hoặc chưa rõ kết quả. Bốn lần đăng nhập ngoài lịch là bốn sự kiện xác thực cần phân tích; hai lần bị từ chối không phải truy cập thành công. Hai lần còn lại cần điều tra trước khi kết luận. Kiểm soát có thể gồm cấp quyền đúng thời gian, thu hồi tự động sau phiên, phê duyệt theo yêu cầu, giám sát đăng nhập ngoài lịch và rà soát quyền định kỳ. Risk owner là chủ sở hữu dịch vụ; control owner có thể là nhóm quản trị truy cập đặc quyền và đầu mối quản lý nhà cung cấp.

## 16. Checklist trước khi sử dụng số liệu phơi nhiễm

- [ ] Kịch bản rủi ro và tài sản liên quan đã được xác định.
- [ ] Đơn vị phơi nhiễm có ý nghĩa với cơ chế xảy ra của kịch bản.
- [ ] Phạm vi và khoảng thời gian đo được ghi rõ.
- [ ] Phân biệt số cơ hội, thời lượng phơi nhiễm, nỗ lực của tác nhân và sự cố thực tế.
- [ ] Nguồn dữ liệu, độ bao phủ và khoảng trống log đã được kiểm tra.
- [ ] Sự kiện trùng lặp và lưu lượng không liên quan đã được xử lý.
- [ ] Mùa vụ và thay đổi hoạt động đã được xem xét.
- [ ] Tần suất được diễn giải cùng điểm yếu, kiểm soát và khả năng thành công.
- [ ] Giả định, giới hạn và độ tin cậy được ghi lại.
- [ ] Risk owner và control owner đã xác nhận thông tin thuộc trách nhiệm của mình.
- [ ] Có ngưỡng theo dõi và điều kiện rà soát lại khi phơi nhiễm thay đổi.

## 17. Kết luận

Exposure frequency mô tả mức thường xuyên hoặc thời lượng tài sản ở trong điều kiện có cơ hội tiếp xúc với nguồn đe dọa. Để sử dụng đúng, tổ chức cần xác định kịch bản, đơn vị phơi nhiễm, phạm vi và thời gian đo; thu thập dữ liệu có thể kiểm chứng; phân biệt cơ hội tiếp xúc với nỗ lực tấn công và sự cố; sau đó diễn giải cùng điểm yếu, kiểm soát và khả năng thành công. Khi tần suất được ghi nhận nhất quán, có người chịu trách nhiệm và có bằng chứng hỗ trợ, kết quả giúp đánh giá likelihood có cơ sở hơn, xác định biện pháp ứng phó và theo dõi thay đổi trong hồ sơ quản trị rủi ro.
