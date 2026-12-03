# Risk avoidance

Không phải mọi rủi ro đều có thể hoặc nên được xử lý bằng cách bổ sung thêm kiểm soát. Có những hoạt động tạo ra mức phơi nhiễm vượt quá khẩu vị rủi ro, không thể bảo vệ đủ an toàn trong điều kiện hiện tại, hoặc không còn cần thiết đối với mục tiêu kinh doanh. Trong trường hợp đó, tổ chức có thể quyết định không bắt đầu hoạt động, dừng hoạt động hoặc rút khỏi phần hoạt động làm phát sinh rủi ro. Cách xử lý này được gọi là **risk avoidance (né tránh rủi ro)**.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Risk avoidance là một lựa chọn xử lý rủi ro quan trọng khi tổ chức nhận thấy việc tiếp tục hoạt động không phù hợp với mục tiêu, nghĩa vụ hoặc mức rủi ro có thể chấp nhận. Quyết định cần dựa trên kịch bản rủi ro, tác động của việc dừng hoạt động, phương án thay thế, thẩm quyền phê duyệt và rủi ro phát sinh trong quá trình rút lui.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích risk avoidance và phân biệt với giảm thiểu, chuyển giao/chia sẻ và chấp nhận rủi ro.
- Xác định điều kiện phù hợp để cân nhắc né tránh một hoạt động hoặc nguồn rủi ro.
- Phân tích lợi ích, chi phí, hệ quả nghiệp vụ và rủi ro mới khi dừng hoặc thay đổi hoạt động.
- Lựa chọn giữa không khởi động, dừng, thu hẹp hoặc rút khỏi hoạt động có rủi ro.
- Lập kế hoạch triển khai quyết định né tránh với vai trò, mốc thời gian và kiểm soát chuyển tiếp.
- Đánh giá rủi ro còn lại và các rủi ro phát sinh sau khi hoạt động được dừng.
- Ghi nhận căn cứ, thẩm quyền, bằng chứng và điều kiện xem xét lại quyết định.

## 1. Risk avoidance là gì?

**Risk avoidance** là phương án xử lý rủi ro bằng cách không thực hiện, chấm dứt hoặc thay đổi hoạt động tạo ra mức phơi nhiễm không thể chấp nhận. Tổ chức tránh rủi ro bằng cách loại bỏ nguồn hoặc hoàn cảnh làm phát sinh kịch bản đó, thường thông qua việc từ chối một hoạt động, ngừng một dịch vụ, rút khỏi thị trường, không thu thập một loại dữ liệu hoặc thay đổi mô hình vận hành.

Ví dụ:

- Không triển khai một tính năng thu thập dữ liệu nhạy cảm khi tổ chức chưa có mục đích hợp lệ, cơ sở xử lý hoặc năng lực bảo vệ phù hợp.
- Dừng sử dụng một hệ thống không còn được hỗ trợ và không thể nâng cấp an toàn trong thời hạn cần thiết.
- Không kết nối mạng một thiết bị cũ với môi trường sản xuất nếu không thể kiểm soát rủi ro và hoạt động có thể được thực hiện bằng phương án khác.
- Ngừng cung cấp một dịch vụ trực tuyến có mức rủi ro gian lận hoặc xâm phạm dữ liệu vượt giới hạn tổ chức chấp nhận.
- Từ chối hợp tác với nhà cung cấp không đáp ứng yêu cầu bảo vệ bắt buộc và không có phương án thay thế kiểm soát được.

Né tránh có thể được thực hiện trước khi hoạt động bắt đầu hoặc sau khi hoạt động đã vận hành. Nếu tổ chức chưa triển khai một hoạt động, quyết định có thể là không khởi động. Nếu hoạt động đang diễn ra, tổ chức có thể dừng, rút khỏi hoặc thay thế bằng một phương thức khác.

### Né tránh không có nghĩa là mọi rủi ro biến mất

Việc dừng một hoạt động có thể loại bỏ hoặc giảm mạnh một kịch bản rủi ro cụ thể, nhưng quá trình dừng có thể tạo ra rủi ro khác. Ví dụ, ngừng một dịch vụ đám mây có thể giảm phơi nhiễm với nhà cung cấp hiện tại, nhưng việc di chuyển dữ liệu có thể gây mất dữ liệu, gián đoạn hoặc sai lệch. Tổ chức vẫn cần quản lý rủi ro chuyển đổi, lưu trữ, thu hồi quyền, hợp đồng và các phụ thuộc còn lại.

Do đó, cần phân biệt **rủi ro của hoạt động được né tránh** với **rủi ro của quá trình rút lui và phương án thay thế**. Quyết định chỉ có hiệu quả khi toàn bộ chuỗi chuyển tiếp được xem xét.

## 2. Phân biệt risk avoidance với các phương án xử lý khác

Risk avoidance là một trong các lựa chọn xử lý rủi ro. Tên gọi và cách nhóm có thể khác nhau giữa các khuôn khổ, nhưng về thực hành thường phân biệt các cách sau:

| Phương án | Cách tác động đến rủi ro | Ví dụ |
|---|---|---|
| Avoid – Né tránh | Không bắt đầu hoặc chấm dứt hoạt động tạo ra kịch bản rủi ro | Không thu thập dữ liệu nhạy cảm không cần thiết; ngừng hệ thống không thể bảo vệ |
| Mitigate / Modify – Giảm thiểu hoặc thay đổi | Thay đổi khả năng xảy ra hoặc mức tác động bằng kiểm soát | Bổ sung MFA, phân quyền tối thiểu, giám sát và sao lưu |
| Transfer / Share – Chuyển giao hoặc chia sẻ | Phân bổ một phần hậu quả hoặc trách nhiệm tài chính/hợp đồng cho bên khác | Bảo hiểm, điều khoản bồi thường, thuê dịch vụ có cam kết |
| Accept / Retain – Chấp nhận hoặc giữ lại | Có chủ ý tiếp tục chịu rủi ro còn lại trong giới hạn thẩm quyền | Chấp nhận rủi ro thấp với kiểm soát hiện có và theo dõi |

### Né tránh khác giảm thiểu

Giảm thiểu giữ hoạt động nhưng thay đổi cách thực hiện hoặc bổ sung kiểm soát để giảm khả năng xảy ra hay hậu quả. Né tránh loại bỏ hoạt động hoặc điều kiện làm phát sinh kịch bản. Ví dụ, nếu một ứng dụng xử lý dữ liệu khách hàng có lỗ hổng, vá lỗi và tăng giám sát là giảm thiểu; ngừng thu thập và xử lý loại dữ liệu đó có thể là né tránh, nếu mục tiêu kinh doanh vẫn đạt được theo cách khác.

### Né tránh khác chuyển giao

Thuê ngoài một hoạt động không tự động là né tránh rủi ro. Nếu tổ chức vẫn phụ thuộc vào kết quả dịch vụ hoặc dữ liệu được xử lý, rủi ro có thể chuyển thành rủi ro bên thứ ba. Hợp đồng hoặc bảo hiểm có thể chia sẻ một phần tổn thất tài chính, nhưng không nhất thiết loại bỏ trách nhiệm pháp lý, tác động đến khách hàng hoặc nghĩa vụ giám sát.

### Né tránh khác chấp nhận

Chấp nhận rủi ro là quyết định tiếp tục hoạt động sau khi hiểu rủi ro còn lại và có thẩm quyền phù hợp. Né tránh là quyết định không thực hiện hoặc chấm dứt hoạt động tạo ra rủi ro. Việc không phản hồi, không có ngân sách hoặc trì hoãn hành động không được xem là quyết định chấp nhận hay né tránh hợp lệ.

### Có thể kết hợp nhiều phương án

Một kế hoạch xử lý có thể sử dụng nhiều phương án theo từng phần. Tổ chức có thể dừng một chức năng có rủi ro cao, giảm thiểu rủi ro ở phần dịch vụ còn lại và chuyển một số nghĩa vụ vận hành cho nhà cung cấp. Cần mô tả rõ kịch bản nào được né tránh, kịch bản nào được giảm thiểu và trách nhiệm nào vẫn thuộc tổ chức.

## 3. Khi nào nên cân nhắc risk avoidance?

Né tránh thường phù hợp khi lợi ích của việc tiếp tục hoạt động không đủ bù đắp rủi ro, hoặc không có phương án kiểm soát khả thi để đưa rủi ro về mức chấp nhận được.

### Rủi ro vượt khẩu vị hoặc giới hạn

Nếu mức rủi ro vượt khẩu vị, ngưỡng hoặc giới hạn đã được cấp có thẩm quyền phê duyệt, tổ chức cần lựa chọn biện pháp xử lý và có thể phải dừng hoạt động. Với rủi ro có khả năng gây hậu quả nghiêm trọng cho con người, dữ liệu trọng yếu hoặc dịch vụ thiết yếu, tổ chức có thể áp dụng ngưỡng thận trọng hơn theo yêu cầu chuyên ngành.

### Không thể đáp ứng nghĩa vụ bắt buộc

Nếu hoạt động không thể đáp ứng yêu cầu pháp lý, hợp đồng, giấy phép hoặc điều kiện bảo vệ bắt buộc, tổ chức có thể cần từ chối hoặc dừng hoạt động cho đến khi đáp ứng được. Không thể thay thế nghĩa vụ bắt buộc bằng phép tính lợi ích tài chính hoặc quyết định chấp nhận rủi ro nội bộ.

### Kiểm soát không khả thi hoặc không hiệu quả

Có thể không tồn tại biện pháp kỹ thuật hoặc vận hành đủ hiệu quả trong thời gian và nguồn lực cho phép. Một hệ thống đã hết hỗ trợ, không thể phân đoạn, không có bản vá và không thể thay thế linh kiện có thể tiếp tục tạo rủi ro lớn dù tổ chức đã áp dụng nhiều kiểm soát bù trừ.

### Chi phí kiểm soát không tương xứng với giá trị hoạt động

Nếu chi phí để giảm rủi ro xuống mức chấp nhận được lớn hơn giá trị của hoạt động, tổ chức có thể cân nhắc dừng hoặc thu hẹp hoạt động. Tuy nhiên, không nên chỉ so sánh chi phí kiểm soát với tổn thất kỳ vọng; cần xét nghĩa vụ, tác động phi tài chính, khả năng chịu đựng và chi phí rút lui.

### Hoạt động không còn cần thiết hoặc phù hợp chiến lược

Nếu một quy trình, loại dữ liệu, dịch vụ hoặc nhà cung cấp không còn đóng góp đáng kể cho mục tiêu, việc tiếp tục có thể tạo phơi nhiễm không cần thiết. Loại bỏ hoạt động có thể vừa giảm độ phức tạp vừa giảm bề mặt tấn công.

### Rủi ro không thể hiểu hoặc kiểm soát ở mức cần thiết

Thiếu thông tin không phải lý do để mặc định rủi ro thấp. Nếu tổ chức không thể xác minh cách dữ liệu được xử lý, không biết ai có quyền truy cập hoặc không thể giám sát nhà cung cấp, cần cân nhắc tạm dừng hoặc không bắt đầu hoạt động cho đến khi có đủ thông tin.

## 4. Các hình thức né tránh rủi ro

Né tránh không chỉ có nghĩa đóng toàn bộ doanh nghiệp hoặc dịch vụ. Có thể áp dụng ở nhiều cấp độ.

| Hình thức | Mô tả | Ví dụ |
|---|---|---|
| Không khởi động | Từ chối một sáng kiến hoặc tính năng trước khi triển khai | Không đưa vào sử dụng tính năng nhận dạng sinh trắc học khi chưa giải quyết được yêu cầu bảo vệ và quản trị |
| Dừng hoàn toàn | Chấm dứt hoạt động hoặc dịch vụ đang vận hành | Ngừng một ứng dụng cũ có lỗ hổng nghiêm trọng và không thể khắc phục |
| Rút khỏi phạm vi | Rời một thị trường, phân khúc hoặc quan hệ có rủi ro không thể quản lý | Không tiếp tục cung cấp dịch vụ tại khu vực không thể đáp ứng nghĩa vụ áp dụng |
| Loại bỏ chức năng | Tắt hoặc bỏ một tính năng cụ thể tạo ra rủi ro | Bỏ chức năng xuất hàng loạt dữ liệu không còn cần thiết |
| Thu hẹp hoạt động | Giảm đối tượng, dữ liệu, thời gian hoặc phạm vi xử lý | Chỉ xử lý dữ liệu tối thiểu cần cho giao dịch thay vì lưu toàn bộ lịch sử không cần thiết |
| Thay đổi mô hình | Chuyển sang cách cung cấp dịch vụ khác để loại bỏ nguồn rủi ro cụ thể | Thay xử lý dữ liệu nhạy cảm tại chỗ bằng mô hình không tiếp nhận dữ liệu đó |
| Tạm dừng có điều kiện | Dừng cho đến khi các điều kiện an toàn được xác minh | Tạm ngừng kết nối hệ thống cũ với mạng sản xuất trong khi đánh giá và lập phương án thay thế |

Thu hẹp hoặc thay đổi mô hình chỉ được xem là né tránh đối với phần kịch bản đã thực sự bị loại bỏ. Nếu rủi ro vẫn tồn tại ở quy mô nhỏ hơn hoặc chuyển sang hệ thống khác, cần ghi nhận phần rủi ro còn lại.

## 5. Quy trình quyết định né tránh rủi ro

Một quyết định né tránh cần được xây dựng từ hồ sơ rủi ro và phân tích tác động, không chỉ từ phản ứng trước một sự cố riêng lẻ.

### Bước 1: Xác định kịch bản và mục tiêu bị ảnh hưởng

Mô tả nguyên nhân hoặc điều kiện, sự kiện rủi ro, hậu quả, tài sản, quy trình và bên liên quan. Xác định mục tiêu kinh doanh hoặc nghĩa vụ mà hoạt động đang hỗ trợ. Kiểm tra risk statement có đủ rõ để các bên đánh giá cùng một tình huống.

### Bước 2: Xác định mức rủi ro và giới hạn

Đánh giá khả năng xảy ra, tác động, kiểm soát hiện có và rủi ro còn lại theo phương pháp của tổ chức. Đối chiếu với khẩu vị rủi ro, ngưỡng, giới hạn hợp đồng và nghĩa vụ bắt buộc. Ghi rõ yếu tố nào khiến rủi ro không thể tiếp tục được chấp nhận.

### Bước 3: Xem xét các lựa chọn

So sánh ít nhất các hướng: tiếp tục với kiểm soát bổ sung, thay đổi phạm vi, thay thế công nghệ hoặc nhà cung cấp, chuyển giao một phần, tạm dừng và chấm dứt. Không nên mặc định né tránh là lựa chọn duy nhất trước khi hiểu tác động và phương án thay thế.

### Bước 4: Đánh giá hệ quả của việc dừng

Phân tích ảnh hưởng đến khách hàng, nhân viên, nhà cung cấp, doanh thu, dịch vụ, dữ liệu, hợp đồng, hồ sơ, nghĩa vụ lưu giữ và hoạt động phụ thuộc. Xác định chi phí chấm dứt, thời gian chuyển đổi, khả năng gián đoạn và rủi ro mới do rút lui.

### Bước 5: Chọn phương án và xác định phạm vi

Xác định chính xác hoạt động, chức năng, dữ liệu, kết nối, tài khoản hoặc quan hệ nào sẽ được dừng. Nêu rõ điều kiện, mốc thời gian, ngoại lệ tạm thời và cách xử lý các phụ thuộc. Nếu chỉ né tránh một phần kịch bản, ghi rõ phần rủi ro còn lại.

### Bước 6: Xác định thẩm quyền và phê duyệt

Đối chiếu ma trận ủy quyền, quyền quyết định ngân sách, quyền chấm dứt hợp đồng và trách nhiệm của lãnh đạo. Việc dừng một dịch vụ trọng yếu hoặc rút khỏi một thị trường có thể vượt thẩm quyền của risk owner. Cần trình đúng cấp và ghi nhận điều kiện phê duyệt.

### Bước 7: Lập kế hoạch triển khai và chuyển tiếp

Chỉ định người phụ trách, nguồn lực, thời hạn, mốc kiểm soát, thông báo, di chuyển dữ liệu, thu hồi quyền và tiêu hủy tài sản. Xác định cách duy trì dịch vụ thiết yếu trong giai đoạn chuyển đổi và tiêu chí hoàn thành.

### Bước 8: Thực hiện và xác minh

Thực hiện việc dừng theo kế hoạch, ghi lại phê duyệt và bằng chứng. Xác minh hoạt động thực sự kết thúc: tài khoản bị thu hồi, kết nối bị đóng, dữ liệu được chuyển hoặc xử lý đúng quy định, bản sao được quản lý và hợp đồng được kết thúc theo điều kiện.

### Bước 9: Đánh giá rủi ro còn lại và rủi ro mới

Kiểm tra kịch bản ban đầu còn có thể xảy ra qua đường khác không; xem xét rủi ro chuyển đổi, hệ thống thay thế, nhà cung cấp mới và nghĩa vụ còn tồn tại. Cập nhật hồ sơ rủi ro và risk owner.

### Bước 10: Theo dõi sau quyết định

Theo dõi các hành động còn mở, nghĩa vụ sau chấm dứt, bản sao dữ liệu, tài khoản tồn tại và hiệu quả của phương án thay thế. Xác định điều kiện kích hoạt rà soát lại nếu hoạt động được khởi động lại hoặc bối cảnh thay đổi.

## 6. Đánh giá phương án né tránh và tác động kinh doanh

Né tránh có thể làm giảm rủi ro an toàn thông tin nhưng cũng có thể làm mất giá trị hoặc tạo rủi ro vận hành. Cần đánh giá cả hai phía trước khi quyết định.

### Giá trị và mục tiêu của hoạt động

Xác định hoạt động có tạo doanh thu, hỗ trợ khách hàng, đáp ứng nghĩa vụ hoặc là điều kiện cần cho dịch vụ khác không. Nếu hoạt động không còn cần thiết, việc dừng có thể đơn giản. Nếu hoạt động thiết yếu, cần có phương án thay thế hoặc kế hoạch duy trì liên tục.

### Tác động đến khách hàng và các bên liên quan

Đánh giá khả năng mất dịch vụ, chậm xử lý, thay đổi điều khoản, mất quyền truy cập dữ liệu hoặc cần khách hàng thực hiện thao tác bổ sung. Cần xem xét nhóm khách hàng dễ bị ảnh hưởng và yêu cầu thông báo.

### Chi phí trực tiếp và gián tiếp

Chi phí có thể gồm phí chấm dứt, phạt hợp đồng, di chuyển dữ liệu, thay thế hệ thống, đào tạo, thời gian ngừng dịch vụ, hỗ trợ khách hàng, lưu trữ hồ sơ và chi phí cơ hội. Cần tránh chỉ tính chi phí triển khai phương án thay thế mà bỏ qua chi phí kết thúc hoạt động cũ.

### Rủi ro pháp lý và hợp đồng

Việc dừng có thể làm phát sinh nghĩa vụ thông báo, thời hạn lưu giữ, hoàn trả dữ liệu, hỗ trợ chuyển đổi, xử lý dữ liệu cá nhân, lưu hồ sơ hoặc điều khoản chấm dứt. Pháp chế và các chức năng liên quan cần xác minh yêu cầu trước khi triển khai.

### Phụ thuộc và khả năng thay thế

Một hoạt động có thể được nhiều quy trình khác sử dụng. Trước khi dừng, cần xác định hệ thống, dữ liệu, API, báo cáo, người dùng và nhà cung cấp phụ thuộc. Nếu thay thế, phải kiểm thử khả năng tương thích, tính toàn vẹn dữ liệu, năng lực, bảo mật và khả năng phục hồi.

### So sánh có cấu trúc

| Tiêu chí | Tiếp tục và giảm thiểu | Né tránh hoặc dừng hoạt động |
|---|---|---|
| Rủi ro ban đầu | Giảm bằng kiểm soát bổ sung nếu kiểm soát hiệu quả | Kịch bản gắn với hoạt động có thể được loại bỏ |
| Giá trị nghiệp vụ | Duy trì giá trị và chức năng | Có thể mất giá trị, cần phương án thay thế |
| Chi phí | Chi phí triển khai và vận hành kiểm soát | Chi phí chuyển đổi, chấm dứt và duy trì thay thế |
| Thời gian | Có thể triển khai theo từng giai đoạn | Có thể cần thời gian di chuyển và chuyển tiếp |
| Rủi ro mới | Rủi ro do kiểm soát không hiệu quả hoặc tác động phụ | Rủi ro rút lui, dữ liệu, hợp đồng và hệ thống thay thế |
| Nghĩa vụ | Tiếp tục đáp ứng yêu cầu trong quá trình vận hành | Cần xử lý nghĩa vụ còn tồn tại sau khi dừng |
| Rủi ro còn lại | Vẫn tồn tại trong hoạt động tiếp tục | Có thể còn tồn tại ở dữ liệu lưu, bản sao, phụ thuộc hoặc quá trình kết thúc |

Không nên chọn phương án chỉ dựa trên một phép tính chi phí – lợi ích. Nghĩa vụ bắt buộc, tác động đến con người, khẩu vị rủi ro và khả năng chịu đựng có thể là điều kiện quyết định.

## 7. Né tránh ở các giai đoạn vòng đời hoạt động

### Trước khi đầu tư hoặc triển khai

Đây thường là thời điểm ít tốn kém nhất để né tránh. Tổ chức có thể không phê duyệt một dự án, tính năng, luồng dữ liệu hoặc nhà cung cấp nếu đánh giá cho thấy rủi ro không thể quản lý. Cần ghi rõ lý do và điều kiện để đề xuất có thể được xem xét lại trong tương lai.

### Trong thiết kế

Tổ chức có thể chọn kiến trúc hoặc mô hình xử lý khác để loại bỏ nhu cầu tạo ra rủi ro. Ví dụ, không lưu dữ liệu nhạy cảm nếu có thể xử lý giao dịch bằng token hoặc tham chiếu; không mở giao diện quản trị ra Internet nếu quản trị có thể thực hiện qua kênh riêng được kiểm soát.

### Trong vận hành

Nếu rủi ro mới xuất hiện hoặc kiểm soát mất hiệu lực, tổ chức có thể tạm dừng chức năng, ngắt kết nối hoặc ngừng dịch vụ cho đến khi có phương án phù hợp. Tạm dừng khẩn cấp cần theo quy trình và thẩm quyền được quy định.

### Khi thay đổi hoặc kết thúc

Khi hệ thống hết hỗ trợ, nhà cung cấp thay đổi điều kiện hoặc hoạt động không còn cần thiết, tổ chức có thể lập kế hoạch ngừng sử dụng. Phải quản lý dữ liệu, bản sao, khóa, tài khoản, nhật ký, hợp đồng và phụ thuộc đến khi kết thúc đầy đủ.

## 8. Các lĩnh vực có thể áp dụng risk avoidance

### Thu thập và xử lý dữ liệu

Không thu thập dữ liệu không cần thiết, không lưu dữ liệu quá thời hạn hoặc không sử dụng dữ liệu cho mục đích chưa được xác định phù hợp. Giảm lượng dữ liệu có thể loại bỏ một phần rủi ro tiết lộ và giảm nghĩa vụ quản trị. Nếu dữ liệu vẫn cần thiết cho mục đích hợp lệ, cần chọn phương án bảo vệ và lưu giữ phù hợp thay vì dừng tùy tiện.

### Hệ thống cũ và công nghệ không được hỗ trợ

Nếu một hệ thống không còn bản vá, không thể phân đoạn hoặc không có phương án kiểm soát bù trừ đáng tin cậy, tổ chức có thể ngừng hệ thống và chuyển chức năng sang nền tảng được hỗ trợ. Kế hoạch cần xử lý tương thích, di chuyển dữ liệu, lưu hồ sơ, quyền truy cập và khả năng quay lui khi chuyển đổi thất bại.

### Dịch vụ bên thứ ba

Nếu nhà cung cấp không minh bạch về xử lý dữ liệu, không đáp ứng yêu cầu bảo mật hoặc không cho phép kiểm tra cần thiết, tổ chức có thể từ chối hợp tác hoặc chấm dứt hợp đồng. Cần xác định khả năng thay thế, quyền nhận lại dữ liệu, nhà thầu phụ, thời gian chuyển tiếp và trách nhiệm khi kết thúc.

### Truy cập từ xa và bề mặt phơi nhiễm

Một chức năng truy cập từ xa không cần thiết có thể bị loại bỏ để giảm bề mặt tấn công. Nếu hoạt động từ xa vẫn cần thiết, tổ chức có thể giữ chức năng nhưng tăng xác thực, giới hạn thiết bị, phân vùng và giám sát; đó là giảm thiểu.

### Sản phẩm và tính năng mới

Một tính năng có thể tạo ra rủi ro mới về quyền riêng tư, gian lận hoặc an toàn. Tổ chức có thể không triển khai tính năng, loại bỏ phần thu thập dữ liệu không cần thiết hoặc giới hạn đối tượng sử dụng. Quyết định cần được xem xét cùng mục tiêu sản phẩm và nghĩa vụ liên quan.

### Thị trường và quan hệ kinh doanh

Nếu tổ chức không thể đáp ứng nghĩa vụ hoặc kiểm soát rủi ro tại một khu vực, phân khúc hay quan hệ kinh doanh, có thể quyết định không tham gia hoặc rút khỏi. Việc rút lui cần được đánh giá về khách hàng, nhân viên, hợp đồng, dữ liệu và nghĩa vụ đang tồn tại.

## 9. Kế hoạch triển khai quyết định né tránh

Một quyết định được phê duyệt chưa có nghĩa rủi ro đã được loại bỏ. Cần có kế hoạch triển khai để bảo đảm hoạt động thực sự dừng và các tài sản liên quan được xử lý an toàn.

### Xác định phạm vi dừng

Ghi rõ dịch vụ, quy trình, tính năng, loại dữ liệu, kết nối, tài khoản, địa điểm hoặc quan hệ nào bị chấm dứt. Xác định các thành phần tiếp tục hoạt động và lý do chúng không thuộc phạm vi né tránh.

### Lập mốc chuyển tiếp

Kế hoạch nên có ngày quyết định, ngày dừng tiếp nhận mới, ngày chuyển dữ liệu, thời điểm ngừng truy cập, ngày kết thúc hợp đồng và thời hạn hoàn tất nghĩa vụ. Mỗi mốc cần owner, tiêu chí hoàn thành và điều kiện chuyển bước.

### Bảo vệ dữ liệu trong quá trình rút lui

Trước khi xóa hoặc chuyển dữ liệu, xác định mục đích, tính toàn vẹn, định dạng, quyền truy cập, khóa mã hóa, bản sao, lịch lưu giữ và nghĩa vụ pháp lý. Dữ liệu cần được chuyển qua kênh được phê duyệt và xác minh sau khi nhập vào hệ thống thay thế. Việc tiêu hủy phải có căn cứ, thẩm quyền và bằng chứng.

### Thu hồi quyền và kết nối

Khi hoạt động kết thúc, thu hồi tài khoản nhân viên và nhà cung cấp, khóa API, chứng thư, token, khóa truy cập, kết nối mạng, tài khoản dịch vụ và quyền hỗ trợ. Cần kiểm tra các tài khoản không hoạt động, bản sao thông tin xác thực và tích hợp còn sót lại.

### Quản lý hợp đồng và nhà cung cấp

Thực hiện điều khoản thông báo và chấm dứt; thu hồi thiết bị hoặc tài sản; xác nhận trả lại hoặc xóa dữ liệu; đóng tài khoản; xử lý hóa đơn và quyền truy cập của nhà thầu phụ. Cần có xác nhận bằng văn bản khi hợp đồng yêu cầu.

### Duy trì hoạt động thiết yếu

Nếu dịch vụ đang hỗ trợ hoạt động trọng yếu, cần kế hoạch liên tục kinh doanh và phương án thay thế. Xác định thời gian gián đoạn có thể chấp nhận, quy trình thủ công, kênh liên lạc và tiêu chí đưa dịch vụ thay thế vào vận hành.

### Xác minh hoàn tất

Không chỉ dựa vào thông báo “đã ngừng”. Cần kiểm tra hệ thống không còn nhận giao dịch, kết nối bị đóng, quyền bị thu hồi, dữ liệu được xử lý theo kế hoạch và phụ thuộc đã được cập nhật. Bằng chứng có thể là nhật ký, kết quả quét, biên bản xác nhận, báo cáo chuyển dữ liệu và xác nhận của nhà cung cấp.

## 10. Rủi ro phát sinh khi né tránh

Né tránh có thể loại bỏ kịch bản ban đầu nhưng tạo ra rủi ro mới. Cần lập danh sách riêng để không nhầm việc dừng hoạt động với việc rủi ro đã kết thúc.

| Rủi ro phát sinh | Ví dụ | Biện pháp cần xem xét |
|---|---|---|
| Gián đoạn dịch vụ | Dừng hệ thống trước khi hệ thống thay thế sẵn sàng | Kế hoạch chuyển tiếp, chạy song song có kiểm soát, tiêu chí quay lui |
| Mất hoặc sai lệch dữ liệu | Di chuyển dữ liệu không đầy đủ hoặc sai định dạng | Sao lưu, đối chiếu, kiểm tra tính toàn vẹn và xác nhận nghiệp vụ |
| Lưu giữ không phù hợp | Xóa hồ sơ phải lưu hoặc giữ dữ liệu quá lâu | Rà soát lịch lưu giữ, legal hold và phê duyệt tiêu hủy |
| Quyền truy cập còn tồn tại | Tài khoản nhà cung cấp hoặc khóa API chưa bị thu hồi | Danh sách đầy đủ danh tính, kiểm tra quyền và xác minh sau dừng |
| Vi phạm hợp đồng | Chấm dứt không đúng thời hạn hoặc không hoàn thành hỗ trợ chuyển đổi | Pháp chế rà soát điều khoản, thông báo và bằng chứng |
| Phụ thuộc thay thế | Hệ thống mới dùng cùng một nhà cung cấp hoặc điểm lỗi | Phân tích kiến trúc, tập trung phụ thuộc và kiểm thử dự phòng |
| Mất năng lực nghiệp vụ | Nhân viên mất công cụ hoặc tri thức cần thiết | Đào tạo, tài liệu hóa, phương án vận hành thay thế |
| Tổn thất tài chính | Phí chấm dứt, chi phí chuyển đổi và mất doanh thu | Ước tính tổng chi phí và phê duyệt ngân sách |
| Rủi ro bảo mật trong di chuyển | Dữ liệu tạm thời bị sao chép hoặc gửi qua kênh không an toàn | Mã hóa, giới hạn quyền, giám sát và xóa bản tạm |

Rủi ro phát sinh cần có owner, đánh giá, hành động và thời hạn như các rủi ro khác. Nếu chúng vượt khẩu vị hoặc ngưỡng, cần xử lý hoặc leo thang trước khi chuyển bước.

## 11. Quyền quyết định và trách nhiệm

Quyết định né tránh có thể ảnh hưởng đến chiến lược, doanh thu, khách hàng, nhân viên và hợp đồng. Cần xác định ai đề xuất, ai đánh giá, ai phê duyệt và ai thực hiện.

| Vai trò | Trách nhiệm |
|---|---|
| Risk owner | Mô tả kịch bản, đánh giá rủi ro, đề xuất phương án và theo dõi rủi ro còn lại |
| Business / Process owner | Đánh giá giá trị hoạt động, tác động đến quy trình, khách hàng và phương án thay thế |
| Information / Data owner | Xác định dữ liệu cần chuyển, lưu giữ, hạn chế hoặc tiêu hủy |
| System owner / IT | Lập kế hoạch kỹ thuật, dừng hệ thống, di chuyển dữ liệu, thu hồi quyền và xác minh |
| Information security / Risk | Tư vấn kiểm soát, đánh giá rủi ro chuyển tiếp và theo dõi hành động |
| Legal / Compliance / Privacy | Xác minh nghĩa vụ, hợp đồng, quyền riêng tư và điều kiện chấm dứt |
| Procurement / Vendor manager | Điều phối nhà cung cấp, hợp đồng, tài sản và nghĩa vụ thoát dịch vụ |
| Finance | Ước tính chi phí, ngân sách, tổn thất và tác động tài chính |
| Business continuity / Operations | Bảo đảm phương án thay thế và khả năng duy trì hoạt động |
| Lãnh đạo / Risk committee | Phê duyệt theo thẩm quyền, giải quyết đánh đổi và quyết định leo thang |

### Nguyên tắc phê duyệt

- Người đề xuất cần cung cấp căn cứ và tác động của cả việc tiếp tục lẫn việc dừng.
- Người phê duyệt phải có quyền đối với hoạt động, ngân sách, hợp đồng và rủi ro liên quan.
- Rủi ro vượt khẩu vị hoặc tác động nghiêm trọng phải được chuyển đúng cấp.
- Chức năng chuyên môn cần tham gia khi có nghĩa vụ pháp lý, dữ liệu cá nhân, an toàn con người hoặc hệ thống trọng yếu.
- Quyết định cần ghi rõ phạm vi, điều kiện, thời hạn, người chịu trách nhiệm và bằng chứng hoàn thành.

Risk owner không mặc nhiên có quyền đóng một dịch vụ hoặc chấm dứt hợp đồng. Tương tự, nhóm IT có thể thực hiện thao tác kỹ thuật nhưng không tự quyết định dừng một hoạt động kinh doanh nếu không được ủy quyền.

## 12. Ghi nhận quyết định và bằng chứng

Hồ sơ quyết định né tránh cần đủ để người khác hiểu vì sao tổ chức chọn dừng hoạt động, ai đã phê duyệt và bằng chứng nào cho thấy quyết định đã được thực hiện.

Một bộ hồ sơ có thể gồm:

- Risk statement, tài sản, mục tiêu và risk owner.
- Đánh giá khả năng xảy ra, tác động, kiểm soát và mức rủi ro so với khẩu vị.
- Các lựa chọn đã xem xét và lý do không chọn phương án khác.
- Phân tích tác động nghiệp vụ, khách hàng, nhân viên, tài chính và hợp đồng.
- Đánh giá pháp lý, quyền riêng tư, lưu giữ và nghĩa vụ sau chấm dứt.
- Quyết định phê duyệt, cấp phê duyệt, điều kiện và ngày hiệu lực.
- Kế hoạch dừng, chuyển tiếp, truyền thông và duy trì hoạt động.
- Danh sách dữ liệu, hệ thống, tài khoản, kết nối và nhà cung cấp bị ảnh hưởng.
- Bằng chứng chuyển dữ liệu, thu hồi quyền, chấm dứt hợp đồng và tiêu hủy.
- Rủi ro phát sinh, rủi ro còn lại, hành động và xác nhận hoàn tất.

### Mẫu ghi nhận quyết định

| Trường | Nội dung cần ghi |
|---|---|
| Mã và tên rủi ro | Mã hồ sơ, risk statement và phạm vi |
| Hoạt động được né tránh | Dịch vụ, tính năng, dữ liệu hoặc quan hệ bị dừng |
| Lý do | Vượt khẩu vị, nghĩa vụ không đáp ứng, kiểm soát không khả thi hoặc hoạt động không còn cần thiết |
| Phương án đã cân nhắc | Giảm thiểu, thay thế, chuyển giao, thu hẹp hoặc tiếp tục |
| Tác động của việc dừng | Khách hàng, vận hành, nhân viên, tài chính, hợp đồng và nghĩa vụ |
| Quyết định và thẩm quyền | Người/cơ quan phê duyệt, ngày, điều kiện và phạm vi |
| Kế hoạch triển khai | Mốc thời gian, owner, nguồn lực và tiêu chí hoàn thành |
| Rủi ro chuyển tiếp | Rủi ro dữ liệu, gián đoạn, quyền truy cập và nhà cung cấp |
| Bằng chứng | Hồ sơ dừng, nhật ký, xác nhận và kết quả kiểm tra |
| Kết quả cuối | Rủi ro ban đầu, rủi ro còn lại và rủi ro mới |
| Rà soát lại | Điều kiện xem xét lại hoặc tái khởi động hoạt động |

## 13. Chỉ số theo dõi hiệu quả né tránh

Chỉ số cần cho biết hoạt động có thực sự được dừng, kịch bản rủi ro có được loại bỏ và rủi ro chuyển tiếp có được kiểm soát hay không.

| Khía cạnh | Chỉ số tham khảo | Ý nghĩa |
|---|---|---|
| Thực hiện quyết định | Tỷ lệ mốc dừng hoàn thành đúng hạn | Theo dõi tiến độ triển khai |
| Loại bỏ phơi nhiễm | Số kết nối, tài khoản hoặc chức năng thuộc phạm vi còn hoạt động sau ngày dừng | Phát hiện phần hoạt động chưa được kết thúc |
| Quản lý dữ liệu | Tỷ lệ dữ liệu được chuyển, lưu hoặc tiêu hủy có xác nhận | Bảo đảm dữ liệu được xử lý đúng kế hoạch |
| Thu hồi quyền | Tỷ lệ tài khoản, khóa và quyền truy cập được thu hồi, xác minh | Giảm nguy cơ truy cập tồn dư |
| Nghĩa vụ hợp đồng | Tỷ lệ nghĩa vụ kết thúc được xác nhận đúng hạn | Theo dõi rủi ro pháp lý và nhà cung cấp |
| Rủi ro chuyển tiếp | Số sự cố hoặc hành động quá hạn trong giai đoạn chuyển đổi | Đánh giá chất lượng quá trình rút lui |
| Hiệu quả thay thế | Mức sẵn sàng, độ chính xác và kết quả kiểm thử của phương án thay thế | Bảo đảm hoạt động tiếp tục đạt mục tiêu |
| Rủi ro còn lại | Số kịch bản ban đầu hoặc phụ thuộc vẫn còn sau khi dừng | Xác định phần rủi ro chưa được loại bỏ |

Mỗi chỉ số cần định nghĩa phạm vi, nguồn dữ liệu, tần suất, owner và ngưỡng leo thang. Ví dụ, số tài khoản bị thu hồi cần đối chiếu với danh sách đầy đủ từ hệ thống, nhà cung cấp và tài khoản dịch vụ; chỉ dựa vào danh sách nhân viên nội bộ có thể bỏ sót quyền bên ngoài.

## 14. Tình huống thực hành: dừng một ứng dụng xử lý dữ liệu nhạy cảm

Một doanh nghiệp đang sử dụng một ứng dụng cũ để thu thập và lưu hồ sơ khách hàng. Ứng dụng không còn được nhà cung cấp hỗ trợ, không có bản vá bảo mật mới, cơ chế xác thực yếu và không hỗ trợ đầy đủ nhật ký truy cập. Dữ liệu trong ứng dụng vẫn được một số bộ phận sử dụng để tra cứu. Tổ chức đã xem xét các kiểm soát bù trừ nhưng không thể giảm rủi ro xuống mức chấp nhận được trong thời hạn cần thiết.

### Xác định căn cứ né tránh

Risk statement có thể là:

> Do ứng dụng xử lý hồ sơ khách hàng đã hết hỗ trợ, không thể triển khai bản vá và thiếu cơ chế xác thực, giám sát phù hợp, kẻ tấn công hoặc người có quyền truy cập không phù hợp có thể truy cập hoặc sửa đổi dữ liệu, dẫn đến tiết lộ thông tin khách hàng, sai lệch hồ sơ và ảnh hưởng đến nghĩa vụ của tổ chức.

Tổ chức đánh giá rủi ro còn lại sau kiểm soát, đối chiếu với khẩu vị và xác định việc tiếp tục sử dụng không còn phù hợp. Các phương án đã cân nhắc gồm nâng cấp, cô lập, thuê hỗ trợ mở rộng, chuyển sang ứng dụng mới và dừng ứng dụng. Phân tích cho thấy nâng cấp không khả thi; phương án cô lập chỉ giảm một phần rủi ro và không giải quyết được vấn đề toàn vẹn, nhật ký.

### Phân tích tác động của việc dừng

Ứng dụng đang hỗ trợ tra cứu lịch sử khách hàng, nên dừng ngay có thể ảnh hưởng đến xử lý khiếu nại. Dữ liệu cũng có thể thuộc lịch lưu giữ hồ sơ. Nhóm dự án cần xác định hệ thống thay thế, dữ liệu cần chuyển, các bản sao, người dùng, tích hợp và thời gian chuyển đổi. Pháp chế và quyền riêng tư xác minh nghĩa vụ lưu giữ, mục đích xử lý và điều kiện xóa.

### Quyết định và kế hoạch

Người có thẩm quyền phê duyệt dừng ứng dụng theo mốc thời gian, yêu cầu chuyển dữ liệu sang hệ thống mới và đặt điều kiện không tiếp tục nhập hồ sơ mới sau ngày xác định. Kế hoạch gồm:

1. Đóng băng thay đổi và xác nhận danh sách dữ liệu, người dùng, tích hợp.
2. Sao lưu và kiểm tra tính toàn vẹn của dữ liệu theo quy trình được phê duyệt.
3. Chuyển dữ liệu sang nền tảng mới, đối chiếu số lượng và mẫu hồ sơ.
4. Cho người dùng xác nhận khả năng tra cứu và xử lý nghiệp vụ.
5. Thu hồi tài khoản, khóa, kết nối và quyền hỗ trợ của nhà cung cấp.
6. Xử lý dữ liệu còn phải lưu theo lịch lưu giữ; tiêu hủy bản sao không còn căn cứ.
7. Dừng hạ tầng và cập nhật danh mục tài sản, hồ sơ rủi ro, hợp đồng.

### Xác minh và theo dõi

Nhóm IT xác minh ứng dụng không còn truy cập được từ mạng và tài khoản đã bị thu hồi. Data owner xác nhận dữ liệu chuyển đầy đủ và có thể sử dụng; records manager xác nhận hồ sơ cần lưu được quản lý đúng; pháp chế xác minh nghĩa vụ hợp đồng; an toàn thông tin kiểm tra nhật ký và các kết nối tồn dư.

Rủi ro ban đầu được cập nhật trạng thái đã né tránh sau khi xác minh ứng dụng và đường truy cập liên quan đã kết thúc. Rủi ro của hệ thống thay thế, quá trình chuyển đổi và dữ liệu lưu trữ tiếp tục được quản lý trong các hồ sơ phù hợp. Không đóng toàn bộ vấn đề chỉ vì máy chủ cũ đã tắt.

## 15. Tình huống thực hành: từ chối một nhà cung cấp không đáp ứng yêu cầu

Một đơn vị nghiệp vụ đề xuất sử dụng nền tảng SaaS để lưu tài liệu hợp đồng và hồ sơ khách hàng. Qua thẩm định, nhà cung cấp không cung cấp được thông tin đủ tin cậy về vị trí xử lý dữ liệu, quyền truy cập của nhân viên hỗ trợ, nhà thầu phụ và quy trình xóa dữ liệu khi kết thúc dịch vụ. Hợp đồng mẫu cũng không có cam kết cần thiết về thông báo sự cố và hỗ trợ điều tra.

Tổ chức xác định các khoảng trống này ảnh hưởng đến yêu cầu bảo vệ và nghĩa vụ áp dụng. Các phương án gồm yêu cầu nhà cung cấp bổ sung bằng chứng và điều khoản, giới hạn dữ liệu, chọn nhà cung cấp khác hoặc không triển khai. Nếu nhà cung cấp không thể đáp ứng các điều kiện bắt buộc trong thời hạn cần thiết, tổ chức có thể từ chối triển khai. Đây là né tránh rủi ro từ quan hệ dịch vụ được đề xuất.

Quyết định cần ghi rõ tiêu chí không đáp ứng, tài liệu thẩm định, ý kiến pháp chế và quyền riêng tư, người phê duyệt, thông báo cho đơn vị đề xuất và điều kiện để nhà cung cấp được xem xét lại. Nếu đơn vị chọn nhà cung cấp khác, tổ chức vẫn cần thực hiện thẩm định và quản lý rủi ro bên thứ ba đối với phương án mới.

## 16. Những sai lầm thường gặp

**Cho rằng thuê ngoài là né tránh rủi ro.** Hoạt động có thể được chuyển cho nhà cung cấp nhưng tổ chức vẫn chịu rủi ro về dữ liệu, dịch vụ, hợp đồng và giám sát. Cần phân biệt chuyển giao với né tránh.

**Dừng hoạt động mà không đánh giá tác động.** Việc dừng có thể gây gián đoạn, mất dữ liệu, vi phạm nghĩa vụ hoặc ảnh hưởng khách hàng. Cần lập kế hoạch chuyển tiếp và phương án thay thế.

**Chỉ dừng hệ thống mà không thu hồi quyền.** Tài khoản, khóa API, kết nối, bản sao và quyền nhà cung cấp có thể còn tồn tại. Cần xác minh toàn bộ phạm vi truy cập.

**Xóa dữ liệu ngay khi dừng.** Dữ liệu có thể phải lưu theo pháp luật, hợp đồng, kiểm toán hoặc legal hold. Cần xác minh nghĩa vụ và phê duyệt trước khi tiêu hủy.

**Né tránh quá rộng.** Đóng toàn bộ dịch vụ khi chỉ một tính năng tạo ra rủi ro có thể gây chi phí không cần thiết. Cần xác định liệu có thể loại bỏ hoặc thu hẹp phần rủi ro cụ thể.

**Né tránh quá hẹp.** Tắt một giao diện nhưng giữ tài khoản, bản sao dữ liệu hoặc kết nối khác có thể khiến kịch bản ban đầu vẫn xảy ra. Cần kiểm tra đường rủi ro còn lại.

**Không đánh giá phương án thay thế.** Hệ thống hoặc nhà cung cấp mới có thể tạo rủi ro tương tự hoặc rủi ro tập trung mới. Cần đánh giá trước khi chuyển đổi.

**Không có thẩm quyền rõ ràng.** Risk owner hoặc nhóm kỹ thuật có thể không có quyền chấm dứt hợp đồng hay dừng dịch vụ trọng yếu. Cần trình đúng cấp và lưu quyết định.

**Coi quyết định được phê duyệt là đã hoàn thành.** Rủi ro chỉ được cập nhật sau khi có bằng chứng thực hiện và xác minh phạm vi dừng. Cần theo dõi đến khi các điều kiện hoàn tất.

**Không cập nhật hồ sơ rủi ro.** Sau khi dừng, kịch bản ban đầu có thể được đóng hoặc điều chỉnh, nhưng rủi ro chuyển tiếp và rủi ro thay thế cần được ghi nhận riêng.

## 17. Câu hỏi tự kiểm tra

1. Risk avoidance là gì và khác risk mitigation như thế nào?
2. Vì sao thuê ngoài một dịch vụ không đồng nghĩa với việc tổ chức đã né tránh rủi ro?
3. Nêu bốn điều kiện có thể khiến tổ chức cân nhắc không bắt đầu hoặc dừng một hoạt động.
4. Một quyết định dừng hệ thống cũ cần đánh giá những tác động nghiệp vụ, dữ liệu và hợp đồng nào?
5. Vì sao phải quản lý rủi ro chuyển tiếp khi di chuyển dữ liệu sang hệ thống thay thế?
6. Những bằng chứng nào cho thấy một hoạt động đã thực sự được dừng?
7. Khi nào cần tạm dừng có điều kiện thay vì chấm dứt hoàn toàn?
8. Ai có thể phê duyệt quyết định né tránh và vì sao risk owner không mặc nhiên có toàn quyền?
9. Sau khi né tránh, những loại rủi ro nào vẫn có thể còn tồn tại?
10. Hãy đề xuất một tình huống trong tổ chức mà loại bỏ một chức năng có thể phù hợp hơn tiếp tục đầu tư kiểm soát.

## Kết luận

Risk avoidance là lựa chọn xử lý rủi ro bằng cách không khởi động, dừng hoặc rút khỏi hoạt động tạo ra mức phơi nhiễm không thể chấp nhận hoặc không còn cần thiết. Quyết định phù hợp khi rủi ro vượt khẩu vị, nghĩa vụ không thể đáp ứng, kiểm soát không khả thi hoặc giá trị hoạt động không còn tương xứng. Tuy nhiên, dừng hoạt động có thể tạo ra rủi ro chuyển tiếp về dịch vụ, dữ liệu, hợp đồng và phụ thuộc. Vì vậy, tổ chức cần đánh giá cả lợi ích và hệ quả của việc dừng, phê duyệt đúng thẩm quyền, lập kế hoạch chuyển tiếp, xác minh việc thu hồi quyền và xử lý dữ liệu, rồi cập nhật rủi ro còn lại cùng bằng chứng. Né tránh chỉ được xem là hoàn tất khi phạm vi rủi ro dự kiến đã thực sự được loại bỏ và các rủi ro phát sinh được quản lý.
